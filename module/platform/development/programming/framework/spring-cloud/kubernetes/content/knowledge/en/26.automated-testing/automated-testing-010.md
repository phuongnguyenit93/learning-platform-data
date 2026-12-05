# Testing Leader Failover and Duplicate Task Execution

## 1. Objectives and Practice Scenario

A Spring Boot service runs three replicas on Kubernetes. The service scans due invoices; only the replica holding the `billing-scheduler` role may trigger a processing cycle. When that replica stops, another replica must take over. However, an in-flight task on the old leader may not have finished yet while the new leader starts retrying the same invoice.

This lesson belongs to the **Automated Testing** chapter of the **SPRING_CLOUD_KUBERNETES** module. The goal is to verify both failover capability and business outcomes rather than inferring correctness from replica counts or a “became leader” log line.

After this lesson, you will be able to:

- Distinguish leader-record state, in-process execution authority, and committed effects in the target system.
- Design tests for concurrent startup, graceful handoff, abrupt termination, API disconnection, and lingering old tasks.
- Build measurements that detect both duplicate processing and missed work.
- Use idempotency and transactions to preserve exact outcomes when a job is attempted multiple times.
- Separate application-logic tests from RBAC, readiness, and concurrency tests on real Kubernetes.

Within the module, DiscoveryClient and Spring Cloud LoadBalancer serve service lookup and target selection; ConfigMaps and Secrets provide configuration; Configuration Watcher helps react to configuration changes. Those components do not by themselves decide which replica executes a background task. Only enable the components needed for the test so discovery or config-loading errors do not mask leader-coordination bugs.

## 2. Specify the Leader Election Mechanism Before Writing Tests

### 2.1. Example Branch Used in This Lesson

The configuration and Java snippets below use **Spring Cloud Kubernetes 3.3.x's Fabric8 ConfigMap mechanism**, using 3.3.3 as the API reference baseline. This mechanism emits Spring Integration `OnGrantedEvent` and `OnRevokedEvent`. The corresponding dependency is `spring-cloud-kubernetes-fabric8-leader`. [Leader Election 3.3 documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/leader-election.html)

Assume an existing Spring Boot application and Spring Cloud BOM compatible with the chosen branch. Do not manually pin separate versions for Fabric8, Spring Integration, and Spring Cloud Kubernetes.

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-kubernetes-fabric8-leader</artifactId>
</dependency>
~~~

The examples also use Spring Boot Actuator, Spring JDBC, PostgreSQL, JUnit Jupiter, and Awaitility at their respective layers. Illustrative code shows components to assemble into a test application; it is not a pre-packaged project.

Docs in newer branches may describe Lease-based election modes and different event sets. When switching modes, replace configuration, listeners, RBAC, record inspection, and timeout calculations together. Do not paste `leaseDuration` or `renewDeadline` into this ConfigMap example expecting them to govern failover. [Leader Election modes documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/leader-election.html)

### 2.2. What Needs to Be Observed?

There are three distinct layers of information:

| Layer | Example Evidence | What Remains Unproven |
| --- | --- | --- |
| Coordination record | ConfigMap names Pod A for the role under test | Process B stopped all old tasks |
| Local state | A received granted, B received revoked | Whether an in-flight write already sent by B was cancelled |
| Target system | Invoice X has exactly one committed effect | Only one attempt processed X |

For the same role, replicas must share the same namespace and ConfigMap name. If each replica points to a different ConfigMap, they join separate elections and can all become leaders.

In the chosen implementation, checking Pod Ready status participates in keeping or claiming leadership. Readiness state and Pod get/watch permissions are therefore within test scope. This is implementation-specific behavior, not a universal rule that every leader-election mechanism relies on readiness. [Fabric8LeadershipController 3.3.3 source](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeadershipController.java)

### 2.3. Leader Election Does Not Guarantee Exactly-Once Execution

A classic failure window:

~~~mermaid
sequenceDiagram
    participant A as Pod A - old leader
    participant K as Kubernetes API
    participant B as Pod B
    participant D as Database
    A->>D: Prepare to process invoice X
    Note over A: Long pause or lost connectivity
    B->>K: Recognized as new leader
    B->>D: Attempt to write result for X
    Note over A: Old task resumes running
    A->>D: Also attempts to write result for X
    Note over D: Must recognize identical business key
~~~

The diagram illustrates a scenario to test, not an assertion that any network loss causes the ConfigMap implementation to immediately elect a new leader.

An election controller does not automatically block every request from a former leader at the data store. Kubernetes's own leader-election library docs also note fencing limitations. For our Java app, this is why testing directly where side effects occur is necessary—not evidence that the app uses that Go library. [Fencing limitations in client-go](https://pkg.go.dev/k8s.io/client-go/tools/leaderelection)

## 3. Define Pass Criteria Before Inducing Failures

### 3.1. Safety, Liveness, and Completeness

Let `k` be a valid work key, such as `invoice:INV-042:2026-11`.

- **Safety:** committed effects for `k` never exceed one.
- **Liveness:** as long as a healthy candidate exists with sufficient permissions and API reachability, the system keeps processing within the defined deadline.
- **Completeness:** at the end of the test, every input key has its single expected outcome.

We can express this as:

~~~text
While running:     committed_effects(k) <= 1
Upon completion:   committed_effects(k) == 1, for every k in the input set
After fault:       evidence of forward progress before the test deadline
~~~

`attempts(k) > 1` can be a valid outcome of a retry test. Report attempt counts, duplicate rejections, and successful effects separately.

### 3.2. Measuring Two Failover Timings

Use the test runner's monotonic clock to measure:

~~~text
T_election = time granted is observed on new candidate - time fault was injected
T_progress = time new result appears at target - time fault was injected
~~~

The two numbers answer different questions: has a new leader emerged, and has business work resumed? If the new leader cannot reach the database, `T_election` can look good while `T_progress` fails.

With the ConfigMap approach in this lesson, the time budget must account for Pod failure/unready detection, watches or next poll interval, API latency, and task scheduling intervals. With a Lease mechanism, also include its expiration and renewal rules. Never apply one short timeout to every failure type.

For example, a team might set a lab target of leader convergence within 60 seconds and completing 20 work keys within 90 seconds on an already-started cluster. Those are team-chosen test thresholds, not guarantees of Spring Cloud Kubernetes.

## 4. Building an Environment Where Failures Are Reproducible

### 4.1. Test Application Configuration

The following values are for the test environment:

~~~yaml
spring:
  application:
    name: billing-worker
  cloud:
    kubernetes:
      config:
        enabled: false
      secrets:
        enabled: false
      discovery:
        enabled: false
      leader:
        enabled: true
        role: billing-scheduler
        namespace: ${POD_NAMESPACE}
        config-map-name: billing-leader
        create-config-map: false
        update-period: 2s

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info
~~~

`update-period: 2s` shortens the check cycle in the lab; measure API load and stability before applying in deployed environments. This property is the status-check period in the ConfigMap branch, not a Lease duration. [LeaderProperties 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderProperties.java)

The disable flags above apply to Kubernetes API config loaders. If JDBC configuration is injected into Pods via environment variables from a Secret, Kubernetes can still do that. The app does not need to call the API to read Secrets for that delivery style.

Do not add DiscoveryClient, LoadBalancer, or deploy Configuration Watcher into the fixture just to test leader election. If the real application uses those features, add them back in separate tests after the baseline leader suite works.

### 4.2. Namespace, ServiceAccount, and Application Permissions

Each integration test run creates a dedicated namespace, e.g. `leader-it-<run-id>`. Manifests below use `leader-it-demo` for readability; the harness must substitute **every** occurrence of this namespace when running concurrently.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: leader-it-demo
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: billing-worker
  namespace: leader-it-demo
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: billing-leader
  namespace: leader-it-demo
data: {}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: billing-leader
  namespace: leader-it-demo
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["billing-leader"]
    verbs: ["get", "update"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: billing-leader
  namespace: leader-it-demo
subjects:
  - kind: ServiceAccount
    name: billing-worker
    namespace: leader-it-demo
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: billing-leader
~~~

The test runner creates the ConfigMap before starting the application; hence the app uses `create-config-map: false` and has no ConfigMap creation rights. You cannot use `resourceNames` to restrict a top-level resource creation request by name. Grant Pod read/watch in the test namespace for checking candidate states. [Kubernetes RBAC resourceNames rules](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)

The test runner's identity and the application's ServiceAccount must stay separate. The runner has permissions to set up fixtures, read evidence, inject faults, and clean up the namespace; the app has only the operational permissions shown. Tests running under an admin kubeconfig can mask RBAC errors if the app accidentally uses that identity.

Do not share the leader-lock ConfigMap with business configuration ConfigMaps. Never attach configuration-watch labels to the lock if the system's Configuration Watcher might react to its updates.

### 4.3. Three Replicas and Identities for Cross-Checking

The Pod template should include:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-worker
  namespace: leader-it-demo
spec:
  replicas: 3
  selector:
    matchLabels:
      app: billing-worker
  template:
    metadata:
      labels:
        app: billing-worker
    spec:
      serviceAccountName: billing-worker
      terminationGracePeriodSeconds: 20
      containers:
        - name: app
          image: YOUR_REGISTRY/billing-worker:leader-it
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: POD_UID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.uid
            - name: SPRING_DATASOURCE_URL
              valueFrom:
                secretKeyRef:
                  name: billing-db
                  key: url
            - name: SPRING_DATASOURCE_USERNAME
              valueFrom:
                secretKeyRef:
                  name: billing-db
                  key: username
            - name: SPRING_DATASOURCE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: billing-db
                  key: password
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 2
            failureThreshold: 60
~~~

Replace the image with one built from the test application. Before applying the Deployment, the fixture must provision PostgreSQL, schema, and Secret `billing-db` with the three matching keys; the database must be reachable from all three Pods. These manifest snippets do not create the database or image themselves.

Readiness here reflects process serving health, independent of whether a Pod is follower or leader. If followers report NotReady solely for not being leader, an implementation requiring Ready Pods to compete may end up with zero eligible candidates. Liveness must also never fail just because a replica does not hold leadership.

Record Pod name, UID, and a `process_id` generated at application startup. UID distinguishes replaced Pods; `process_id` distinguishes two JVM restarts inside the same Pod. A container restart can preserve the Pod UID. [Pod Lifecycle and Identity](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)

## 5. In-Application Task Gate

### 5.1. Authorizing via a Local Generation

A boolean `isLeader` has an easy-to-miss flaw: a task reads `true`, the replica loses leadership and regains it; the stale task sees `true` again and keeps running. Use a local generation to distinguish two terms:

~~~java
import java.util.Optional;

public final class LeadershipGate {

    public record Permit(long generation) {}

    private long generation;
    private boolean leading;

    public synchronized void grant() {
        if (!leading) {
            generation++;
            leading = true;
        }
    }

    public synchronized void revoke() {
        leading = false;
        generation++;
    }

    public synchronized Optional<Permit> acquire() {
        return leading
                ? Optional.of(new Permit(generation))
                : Optional.empty();
    }

    public synchronized boolean accepts(Permit permit) {
        return permit != null
                && leading
                && permit.generation() == generation;
    }
}
~~~

`generation` has meaning only within a single process. It is not a cluster-wide fencing token, does not order leaders across Pods, and must not be used as a business deduplication key.

### 5.2. Wiring Spring Events into the Gate

Register `LeadershipGate` as a singleton bean. The listener below uses the exact event set of the chosen branch:

~~~java
import org.springframework.context.event.ContextClosedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.integration.leader.event.OnGrantedEvent;
import org.springframework.integration.leader.event.OnRevokedEvent;
import org.springframework.stereotype.Component;

@Component
public class BillingLeadershipEvents {

    private static final String ROLE = "billing-scheduler";
    private final LeadershipGate gate;

    public BillingLeadershipEvents(LeadershipGate gate) {
        this.gate = gate;
    }

    @EventListener
    public void onGranted(OnGrantedEvent event) {
        if (ROLE.equals(event.getRole())) {
            gate.grant();
        }
    }

    @EventListener
    public void onRevoked(OnRevokedEvent event) {
        if (ROLE.equals(event.getRole())) {
            gate.revoke();
        }
    }

    @EventListener
    public void onClosed(ContextClosedEvent event) {
        gate.revoke();
    }
}
~~~

Listeners perform only brief state updates. Never run long batch loops inside callbacks, and never add `@Async` in a way that reorders granted/revoked handling. If the app customizes an asynchronous event multicaster, test and redesign serialization of state transitions.

Before picking up new work and before each write boundary, the task checks its acquired permit. After losing leadership, stop pulling new work, request cancellation of queued tasks, and enforce finite I/O timeouts. Cancelling a `Future` or interrupting a thread does not guarantee a write already sent to the target is rolled back.

Even `if (gate.accepts(permit)) { write(); }` has a race window between check and write. The gate cuts down wasted work; the protection layer at the target system handles duplicate requests that still slip through.

## 6. Protecting Outcomes with Business Keys and Transactions

### 6.1. Data Fixture

Use one real PostgreSQL instance across all replicas in integration tests. Each run gets its own `run_id` to isolate test data:

~~~sql
CREATE TABLE expected_task (
    run_id UUID NOT NULL,
    task_key TEXT NOT NULL,
    PRIMARY KEY (run_id, task_key)
);

CREATE TABLE execution_ledger (
    run_id UUID NOT NULL,
    task_key TEXT NOT NULL,
    pod_uid TEXT NOT NULL,
    committed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (run_id, task_key)
);

CREATE TABLE billing_effect (
    effect_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id UUID NOT NULL,
    task_key TEXT NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
~~~

The harness populates `expected_task`—for example, 20 invoices—before letting the scheduler process them. Workers re-scan incomplete keys; if a JVM crashes mid-run, pending work remains in the database. Never keep the work list solely in the leader's RAM.

In this fixture, `billing_effect` intentionally omits a unique constraint on `task_key` so tests catch bugs if code bypasses the ledger. This is an effect model for testing; real systems should also enforce appropriate business constraints on target tables.

`run_id` provides test isolation. In real systems, idempotency keys must persist across deployments and retries—typically combining invoice ID, billing period, and operation type. Never generate new keys per Pod, grant event, or HTTP call.

### 6.2. Claiming Write Authority and Creating the Effect in One Transaction

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BillingWriter {

    private final JdbcTemplate jdbc;

    public BillingWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean applyOnce(UUID runId, String taskKey,
                             String podUid, BigDecimal amount) {
        int inserted = jdbc.update("""
                INSERT INTO execution_ledger(run_id, task_key, pod_uid)
                VALUES (?, ?, ?)
                ON CONFLICT (run_id, task_key) DO NOTHING
                """, runId, taskKey, podUid);

        if (inserted == 0) {
            return false;
        }

        jdbc.update("""
                INSERT INTO billing_effect(run_id, task_key, amount)
                VALUES (?, ?, ?)
                """, runId, taskKey, amount);

        return true;
    }
}
~~~

Callers invoke `BillingWriter` via the Spring-managed bean; never instantiate with `new` or rely on self-invocation for transactions. Both statements share the same datasource, transaction manager, and transaction.

With the ledger's unique key, two concurrent transactions competing for the same key cannot both obtain write authority. If writing the effect fails, the exception must propagate so the transaction rolls back the ledger entry too. `ON CONFLICT DO NOTHING` is PostgreSQL syntax for handling conflicts on this insert. [PostgreSQL INSERT](https://www.postgresql.org/docs/current/sql-insert.html)

Never catch the exception and return success. Never commit the ledger first and write the effect in a second transaction: the process could crash in between, causing retries to believe the job finished without any effect.

The pattern above only protects effects inside **the same database transaction**. If the effect sends an email, calls a payment gateway, or publishes to another system, you need receiver-side idempotency or an outbox design with proper deduplication. Writing a ledger row does not make an out-of-transaction HTTP call exactly-once.

## 7. Fast Tests Before Deploying to a Cluster

### 7.1. Testing the Gate Without Kubernetes

The tests below use JUnit Jupiter to verify the contract the scheduler relies on:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class LeadershipGateTest {

    @Test
    void followerCannotAcquireWork() {
        var gate = new LeadershipGate();

        assertTrue(gate.acquire().isEmpty());
    }

    @Test
    void revocationInvalidatesAnExistingPermit() {
        var gate = new LeadershipGate();
        gate.grant();
        var permit = gate.acquire().orElseThrow();

        gate.revoke();

        assertFalse(gate.accepts(permit));
        assertTrue(gate.acquire().isEmpty());
    }

    @Test
    void aNewTermDoesNotReviveAnOldTask() {
        var gate = new LeadershipGate();
        gate.grant();
        var oldPermit = gate.acquire().orElseThrow();

        gate.revoke();
        gate.grant();
        var newPermit = gate.acquire().orElseThrow();

        assertFalse(gate.accepts(oldPermit));
        assertTrue(gate.accepts(newPermit));
    }
}
~~~

Add tests for the event adapter: granted for the right role opens the gate, revoked for the right role closes it, and events for other roles leave state untouched. These tests catch application wiring bugs, though they do not prove real election, RBAC, or failover.

To test an in-flight task, place a barrier after acquiring the permit, fire revoked, and only then release the task. Confirm it pulls no further work and skips the write boundary when re-checking its permit. This establishes deterministic execution ordering instead of hoping an arbitrary `sleep` lands in the race window.

### 7.2. Having Two Callers Compete to Write the Same Job

Place the following test in an integration test class injected with `BillingWriter writer` and `JdbcTemplate jdbc`, initializing the schema on real PostgreSQL. You can use PostgreSQL from the CI fixture or a dedicated container for the test class.

Do not annotate the entire test method with `@Transactional`: both threads must observe committed data, and each service call needs its own transaction. The connection pool must accommodate two concurrent calls.

~~~java
@Test
void twoAttemptsCommitOnlyOneEffect() throws Exception {
    UUID runId = UUID.randomUUID();
    String key = "invoice:INV-042:2026-11";

    jdbc.update("""
            INSERT INTO expected_task(run_id, task_key) VALUES (?, ?)
            """, runId, key);

    var ready = new java.util.concurrent.CountDownLatch(2);
    var start = new java.util.concurrent.CountDownLatch(1);
    var pool = java.util.concurrent.Executors.newFixedThreadPool(2);

    try {
        java.util.concurrent.Callable<Boolean> attempt = () -> {
            ready.countDown();
            if (!start.await(10, java.util.concurrent.TimeUnit.SECONDS)) {
                throw new IllegalStateException("Start signal was not received");
            }
            return writer.applyOnce(
                    runId, key, "pod-test",
                    new java.math.BigDecimal("100.00"));
        };

        var first = pool.submit(attempt);
        var second = pool.submit(attempt);

        assertTrue(ready.await(10, java.util.concurrent.TimeUnit.SECONDS));
        start.countDown();

        var outcomes = java.util.List.of(
                first.get(20, java.util.concurrent.TimeUnit.SECONDS),
                second.get(20, java.util.concurrent.TimeUnit.SECONDS));

        assertEquals(1L, outcomes.stream().filter(Boolean::booleanValue).count());
        assertEquals(Integer.valueOf(1), jdbc.queryForObject("""
                SELECT count(*)::integer FROM billing_effect
                WHERE run_id = ? AND task_key = ?
                """, Integer.class, runId, key));
    }
    finally {
        start.countDown();
        pool.shutdownNow();
        assertTrue(pool.awaitTermination(
                10, java.util.concurrent.TimeUnit.SECONDS));
    }
}
~~~

Add a test where the transaction fails after inserting the ledger: use a test-only hook to throw an exception before writing the effect; then verify neither ledger nor effect committed. Remove the hook and retry the same key—it must produce exactly one effect.

The database concurrency test deliberately calls the writer from two sides, bypassing the gate. It verifies the last line of defense when the “only the leader calls the writer” assumption breaks.

## 8. Building a Test Harness on Real Kubernetes

### 8.1. Observation Contract

The harness can use the Kubernetes client or `kubectl` and call each Pod directly via port-forward. Never read leader status via a single request through a Service, DiscoveryClient, or LoadBalancer: that output reflects only whichever replica served that request.

Each Pod should expose diagnostic evidence via a test profile or equivalent observation channel:

| Field | Purpose |
| --- | --- |
| `namespace`, `pod_name`, `pod_uid`, `process_id` | Identify the exact process |
| `role`, `leading`, `local_generation` | Verify local execution authority |
| `granted_count`, `revoked_count` | Trace role transition sequences |
| `run_id`, `task_key`, `attempt_id` | Tie attempts to jobs |
| `outcome` | Distinguish `committed`, `duplicate_rejected`, `failed`, `cancelled` |

You can use the library branch's Actuator info to assist cross-checking, yet gate state and business outcomes must still be observed directly. The fields in the table above are a contract built by the test application; not all of them come out of the box in Spring Cloud Kubernetes endpoints.

If you create endpoints to control barriers or inject faults, enable them solely in the test profile and restrict access. Never ship those endpoints in normal release images.

The runner maintains a timeline of fault injection, per-Pod states, application events, and committed effects. Use ordering/barriers and the runner's monotonic clock for measurements; never deduce strict cross-machine ordering solely from log timestamps.

### 8.2. Single-Run Workflow

1. Generate `run_id`, namespace, and a fixed set of business keys.
2. Provision the database fixture or isolated schema/data slice and connection config.
3. Create ServiceAccount, Role, RoleBinding, and the lock ConfigMap.
4. Start three replicas; wait until they are Ready and reachable from the runner.
5. Wait for convergence to a single leader; cross-check the ConfigMap against real Pod identities.
6. Release the work batch and place a barrier at the fault-injection point.
7. Inject one exact failure, verify the fault took effect, then observe recovery.
8. Wait for input completion, run data verification queries, and monitor for an extra stability window.
9. Collect evidence before cleaning up the run's resources.

Never run RBAC-mutation, readiness-flip, and Pod-deletion cases concurrently in the same namespace. They alter conditions another case is measuring.

### 8.3. Waiting Conditionally and Over Observation Windows

Awaitility examples for final conditions:

~~~java
await().atMost(java.time.Duration.ofSeconds(60))
       .pollInterval(java.time.Duration.ofMillis(250))
       .untilAsserted(() -> {
           var states = fixture.readAllPodStates();
           assertEquals(3, states.size());
           assertEquals(1L,
                   states.stream().filter(PodState::leading).count());
       });

await().atMost(java.time.Duration.ofSeconds(90))
       .pollInterval(java.time.Duration.ofMillis(500))
       .untilAsserted(() -> {
           assertEquals(0, fixture.countMissingOrDuplicateEffects(runId));
       });
~~~

This is **illustrative orchestration code**: `fixture`, `PodState`, and reader methods are test-harness adapters you implement, not built-in Spring Cloud Kubernetes APIs. When reading Pods, the adapter must verify the expected Pod list and fail if any existing Pod is unreachable; never silently skip an unresponsive replica.

Reading “one leader” once does not prove steady state. After convergence, keep sampling over a window—say 10 seconds in the lab—while observing attempts and effects. Sampling three Pods is not atomic and can still miss brief overlaps. That is why checking target-store data is mandatory.

Never run `Thread.sleep(5000)` followed by a single assertion. That both slows tests when the system is already ready and causes false failures when CI is slow. Polling needs deadlines, contextual failure messages, and must never swallow authentication errors as “no leader yet”.

## 9. Scenarios That Must Be Tested

| Scenario | How to Induce | Key Evidence |
| --- | --- | --- |
| Three replicas start concurrently | Same namespace, role, coordination lock | Converges; inputs finish; zero duplicate effects |
| Graceful handoff | Stop leader through normal shutdown flow | Stops accepting new work; another candidate takes over |
| Abrupt stop | Kill JVM without shutdown callbacks | Progress resumes; retries neither miss nor duplicate |
| Leader temporarily Not-Ready | Fail test probe | Election and gate behavior match design |
| Kubernetes API disconnect | Cut exact path from Pod to API | Proves network fault; observes real behavior |
| Old leader resumes task | Barrier, handoff, then release old task | Two attempts for same key yet at most one effect |
| Missing RBAC permission | Remove lock `update` permission | Error visible; app does not self-grant authority |
| Rolling update | Old and new Pods coexist | Share election domain; data stays accurate |

### 9.1. Concurrent Startup

Let three replicas compete for the same role before opening the work batch. Verify:

- Three distinct lock names or namespaces are not used due to config interpolation errors.
- The observed leader belongs to the current Pod set.
- Followers do not run extra scheduler loops due to a wrong default flag.
- After processing, each input key has one effect and accurate business values.

Re-running with a different ConfigMap name on one replica serves as a **negative control**: the test suite must detect split election domains or multiple self-proclaimed leaders. Do not rely solely on duplicate effects to catch this, since an idempotent writer can still keep effects accurate despite split-brain election config.

### 9.2. Graceful Handoff

Identify the leader by inspecting each Pod, record Pod name, UID, and `process_id`, then delete the Pod with a normal grace period:

~~~powershell
$testNamespace = 'leader-it-demo'
$leaderPodName = '<verified-leader-pod-name>'
kubectl delete pod $leaderPodName -n $testNamespace --wait=false
~~~

Verification sequence required:

1. Old leader begins shutdown and stops pulling new work.
2. In-flight task finishes or cancels per application policy.
3. Another process receives leadership and finishes remaining work.
4. Keys completed before handoff produce no second effect.

`OnRevokedEvent` is not guaranteed to appear in every process shutdown path. The app can also close the gate on context-close events; the core behavior to verify is stopping work intake and preserving result accuracy.

If you merely yield while the old process stays a healthy candidate, it may re-win leadership. Cases requiring “another Pod takes over” should remove the old candidate from the election rather than treating re-election of the same Pod as a library bug.

### 9.3. Abrupt Termination

Place a barrier after the leader claims a key but before commit. Kill the JVM via the cluster test's fault-injection mechanism; confirm the process actually stopped. Then wait for a live candidate to take over and retry that key.

Never treat `kubectl delete pod --force --grace-period=0` as sufficient proof that the process on the node died. Force-deleting the API object and confirming process termination are distinct steps, especially when a node loses connectivity. When using that operation in a lab, the harness must still verify runtime status. [Pod Termination Process](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)

Distinguish two recovery types:

- A container restart inside the same Pod can retain the Pod UID and candidate identity by Pod name.
- A Deployment replacing the Pod generates a new UID.

If the test requires a different Pod to take over, ensure the fixture keeps the old process from re-entering the election before the successor is observed. If testing container restart only, a valid criterion is the new process resuming work; do not force a different Pod UID.

Here, missing the revoked callback is normal. If safety only holds when callbacks always fire, the design is not crash-safe.

### 9.4. Kubernetes API Disconnection

Sever the path from the **selected Pod** to the Kubernetes API while keeping connectivity from that Pod to PostgreSQL and required observation channels. Use fault-injection tools, proxies, or network mechanisms verified in your test environment.

NetworkPolicy works only if your CNI supports it and allows modeling the exact path to block. If the fixture cannot produce the described network fault, report the case as blocked; never mark pass merely because a policy manifest was applied.

Before evaluating the application, prove:

- API requests from that exact Pod fail or time out.
- Requests from remaining candidates continue working.
- The isolated Pod keeps running and can still reach the target store if that is the scenario's premise.
- The runner did not accidentally sever its own observation channel.

With the 3.3.x ConfigMap mechanism in this lesson, **there is no Lease TTL to rely on**. A Pod disconnected from the API yet still Ready from other candidates' perspective may not be replaced automatically. Never assert “a new leader definitely appears after 15 seconds”. Document the operational contract your team wants and observe whether the implementation meets it.

If deployment requirements demand halting writes when leadership cannot be confirmed, implement and test a fail-closed design or pick a more suitable coordination mechanism. The gate in section 5 reacts only to local events; by itself it has no API-disconnection detector.

A follow-up case can flip the old leader to NotReady via a test probe so healthy candidates have grounds to transfer leadership under the chosen implementation. Explicitly document this as **two fault events**, never presenting it as if network loss alone triggered failover.

### 9.5. Letting the Old Leader's Task Resume After Handoff

This is the crucial case separating election tests from business-safety tests:

1. Pod A as leader claims key `k`.
2. A test hook pauses A's task at a barrier right before the writer call, after the final permit check.
3. Make A no longer a valid candidate per the chosen scenario; wait for B to be recognized as leader.
4. B attempts to process `k`. Keep the input batch fixed so both sides can target the same key.
5. Release A's barrier while A is still alive.
6. Wait for both calls to finish, then assert exactly one effect for `k`.

Placing the barrier after the permit check is intentional: it simulates the race window the gate cannot eliminate by itself. Either A or B may write first; do not require a specific Pod to win. You must observe at least two attempts on the same key and exactly one committed effect.

If you induce the race by invoking the writer directly from two Pods, label that as a write-boundary deduplication test. It does not substitute for a full handoff scenario.

If the fault merely stops A and then B runs, you tested crash recovery; you have not yet tested old and new tasks having concurrent write opportunities.

### 9.6. RBAC and Missing Lock Resource

With `create-config-map: false`, run a case without pre-creating the ConfigMap. Expect zero valid grants and zero effects; evidence must clearly reflect the missing coordination lock.

Another case keeps read permissions while dropping `update` on `billing-leader`. Candidates must not self-open the gate merely because they can read the ConfigMap or the Pod is Ready. Capture evidence of rejected requests and confirm zero business effects.

Pre-check permissions using the application's identity:

~~~powershell
$testNamespace = 'leader-it-demo'
$subjectName = "system:serviceaccount:${testNamespace}:billing-worker"

kubectl auth can-i get configmap/billing-leader -n $testNamespace --as=$subjectName
kubectl auth can-i update configmap/billing-leader -n $testNamespace --as=$subjectName
kubectl auth can-i watch pods -n $testNamespace --as=$subjectName
kubectl auth can-i list secrets -n $testNamespace --as=$subjectName
~~~

In this fixture, the first three checks must be allowed and listing Secrets must be denied. The runner needs impersonate permissions to run `--as`; if unavailable, verify via an actual request executed by the Pod's ServiceAccount. Never mistake a runner impersonation error for an application RBAC error.

When restoring permissions, verify whether the app recovers via its chosen retry/reconnect mechanism or requires a restart. Never assume recovery behaves identically across all clients and failure types.

### 9.7. Rolling Updates and Configuration Changes

Let a rollout create a period where old and new Pods coexist. All must share the same namespace, role, and lock name, plus the same idempotency rules.

If a ConfigMap/Secret change or Configuration Watcher triggers an app restart, run an additional case where the restart happens mid-batch. If only business parameters change, determine clearly whether in-flight work uses old or new configuration; record the config version in diagnostics.

Never rename the election lock mid-rollout expecting old and new groups to coordinate. Never derive idempotency keys from config versions or startup runs unless the business genuinely treats them as distinct jobs.

Routine property refresh also does not automatically rebuild the leader initiator with a new lock name. Coordination infrastructure changes need dedicated deployment and testing paths.

## 10. Queries to Catch Duplicates, Gaps, and Out-of-Input Effects

After all calls finish or the deadline expires, check for missing keys or multiple effects. Example using `:run_id` as a bind parameter in your SQL tool or test harness:

~~~sql
SELECT e.task_key, count(b.effect_id) AS effect_count
FROM expected_task e
LEFT JOIN billing_effect b
    ON b.run_id = e.run_id
   AND b.task_key = e.task_key
WHERE e.run_id = :run_id
GROUP BY e.task_key
HAVING count(b.effect_id) <> 1;
~~~

The result must be empty. `LEFT JOIN` from the input set surfaces keys with zero effects; grouping only the output table misses skipped work.

Check for effects outside the input set:

~~~sql
SELECT b.task_key, count(*) AS effect_count
FROM billing_effect b
LEFT JOIN expected_task e
    ON e.run_id = b.run_id
   AND e.task_key = b.task_key
WHERE b.run_id = :run_id
  AND e.task_key IS NULL
GROUP BY b.task_key;
~~~

Check consistency between ledger and effects:

~~~sql
SELECT l.task_key
FROM execution_ledger l
LEFT JOIN billing_effect b
    ON b.run_id = l.run_id
   AND b.task_key = l.task_key
WHERE l.run_id = :run_id
  AND b.effect_id IS NULL;
~~~

These three queries still do not check business content. Also verify amounts, invoice IDs, billing periods, and expected totals; a single effect with the wrong amount is still a bug.

For off-database side effects, replace table counts with target-system evidence or a durable test double recording every request alongside its idempotency key and processing outcome. Counting outbox rows only proves intent to emit a message; it does not prove the receiver applied it only once.

## 11. Fencing and Long-Running Work

Idempotency handles retries of **the same business key**. It does not prevent an old leader from writing a different untouched job or overwriting state with stale data.

If you need to reject every write from an old term, design fencing at the target resource:

~~~text
Target resource stores current_epoch = 42
New leader writes with epoch = 42
Old task writes with epoch = 41 -> rejected
~~~

Conditions for this mechanism to hold:

- Epochs are issued by a shared source with reliable monotonic ordering.
- Updating the current epoch and checking write authority have the necessary atomicity at the target.
- An old task cannot fetch a new epoch and keep acting as part of the new term.
- Every protected write path is checked, including background tasks and retries.

Each JVM's `local_generation` counter does not meet these conditions. `metadata.resourceVersion` is an object version in the Kubernetes API protocol. Even when cluster versions support ordering comparisons on these values, they do not automatically establish a fencing contract at your database. Using them in a concrete design still requires proving atomic authority issuance and write rejection at the target. [resourceVersion semantics](https://kubernetes.io/docs/reference/using-api/api-concepts/#resource-versions)

To test an implemented fencing mechanism, pause an old task after it receives its token, issue a new token and commit a change from the new leader, then release the old task's write. Tests must observe the stale write rejected at the target and the new state left uncorrupted. This complements idempotency because the two mechanisms protect different properties.

## 12. Reducing Flakiness and Pinpointing Failure Layers

| Symptom | Possibilities to Inspect | Evidence to Collect |
| --- | --- | --- |
| No leader | Wrong namespace, missing ConfigMap, missing permissions, Pod Not-Ready | Effective config, API responses, Pod conditions |
| Multiple Pods report leading persistently | Different lock/role, stale state, event-adapter bug | Per-process state, lock record, event sequence |
| Leader changes yet work stalls | Executor stopped, database error, work not re-scanned | Queues, scheduler loop, JDBC errors |
| Two effects for one key | Key mutates on retry, write outside transaction, bypassed ledger | Input keys, transaction boundaries, target data |
| Ledger exists without effect | Split commits, swallowed exceptions, or off-DB effect | Transaction boundary, error logs, matching records |
| Fails only on slow CI | Bad deadline, resource starvation, unready image | Startup timestamps, API latency, node resources |
| Test always passes suspiciously fast | Fault never triggered or no real work ran | Fault verification and pre/post-fault attempt counts |

Each test should retain at minimum:

- Spring Boot, Spring Cloud BOM, Spring Cloud Kubernetes, Kubernetes client versions, image digest, and cluster version.
- Namespace, role, lock name, and effective config scrubbed of sensitive data.
- Pod name/UID/`process_id`, Ready state, restart count, and rollout results.
- Lock ConfigMap before and after fault, granted/revoked events, and relevant Pod logs.
- Fault injection timestamp, evidence the fault took effect, and handoff/progress timings.
- Input set, attempt counts, duplicate rejections, successful effects, and anomaly queries.

On test failure, collect evidence before deleting the namespace. Restore network faults in `finally`; if restoration fails or needed data could not be gathered, report that clearly rather than masking the root cause with a cleanup exception.

The test suite should include a sensitivity check in an isolated fixture: disable the deduplication layer and force two writes for the same key. Effect-count queries must catch the failure. Never ship this variant in regular images. Its goal is proving the test actually observes the property it guards.

## 13. Exercise and Completion Criteria

Execute on a test cluster with three replicas and 20 fixed input keys:

1. Run the concurrent-startup case, record the leader, and prove all 20 effects exist.
2. Gracefully stop the leader mid-batch; measure election time and progress time separately.
3. Crash-stop before commit; prove incomplete work gets retried.
4. Use a barrier so old and new tasks both try writing one key; prove two attempts produce one effect.
5. Remove lock `update` permission; prove tests distinguish coordination errors from business errors.
6. If the environment supports it, isolate one Pod's API access, confirm the fault, and document real behavior.
7. Gather evidence, verify duplicates, gaps, and result contents, then clean up run resources.

A run passes when there is proof the fault occurred, the system recovered per the scenario's contract, every valid key produced one accurate outcome, and no untracked tasks remain afterward. Any case unable to inject its fault or lacking observability must be reported separately.

When picking a production architecture, use leader election only if a single coordinator process across replicas is genuinely needed. For scheduled jobs, consider [Kubernetes CronJobs](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/); for independently partitionable work, consider queues and database claim patterns. CronJobs still require tasks to tolerate duplicate runs. Whichever design you pick, define retries, business keys, and target-side verification.

The core principle throughout is: **getting a new leader is not enough; you must prove work continues with accurate results while old and new attempts can overlap**.

## Reference Documentation

- [Spring Cloud Kubernetes 3.3 — Leader Election](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/leader-election.html): event APIs and dependencies for the example branch.
- [Spring Cloud Kubernetes — Leader Election modes](https://docs.spring.io/spring-cloud-kubernetes/reference/leader-election.html): spotting differences when picking another mode.
- [Spring Integration — Leadership Event Handling](https://docs.spring.io/spring-integration/reference/leadership-event-handling.html): role of granted/revoked events and `Context`.
- [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): resource/namespace permissions and `resourceNames` limits.
- [Kubernetes Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): readiness, restarts, and Pod identity.
- [PostgreSQL INSERT](https://www.postgresql.org/docs/current/sql-insert.html): conflict-handling syntax in the deduplication example.
