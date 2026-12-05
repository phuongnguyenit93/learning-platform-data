# Rolling Updates and Compatibility Across Application Versions

In the **Pod Lifecycle** chapter of **SPRING_CLOUD_KUBERNETES**, a rolling update is how an application's Pods are gradually replaced with Pods carrying a new deployment configuration. For a period of time, old and new versions coexist, are discovered together, and can receive traffic simultaneously.

Kubernetes orchestrates Pod counts and lifecycles. The application must ensure coexisting versions still understand each other's APIs, data, messages, and configuration. A rollout where every Pod is Ready can still break business logic if the new version writes data the old version cannot read.

This lesson uses a three-replica `order-service`. Version v2 adds currency information to the response while maintaining the old contract during the transition window. The illustrative application configuration uses Java 17 and Spring Boot 3.5.x; Spring Cloud Kubernetes features are related through discovery, load balancing, and configuration updates, rather than being prerequisites for Deployment rolling updates.

## 1. Rolling Updates Create a Multi-Version System

When a Deployment's `spec.template` changes, the Deployment controller manages a new ReplicaSet and gradually replaces Pods belonging to the old ReplicaSet. Changing the image, environment variables, or the name of a ConfigMap referenced in the Pod template can all trigger a rollout. [Kubernetes: Updating a Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#updating-a-deployment).

In a typical scenario:

~~~mermaid
flowchart LR
    Client[Old or new client] --> Service[Service order-service]
    Service --> OldA[Pod v1]
    Service --> OldB[Pod v1]
    Service --> NewA[Pod v2]
    OldA --> DB[(Shared data)]
    OldB --> DB
    NewA --> DB
    OldA --> Queue[Queues and caches]
    NewA --> Queue
~~~

A Service uses a stable application selector, so it does not classify requests by API version. Two consecutive requests from the same client can hit two different versions. A long-lived connection can also keep a client pinned to an old Pod longer than expected.

Therefore, a deployment rollout must solve four concerns together:

- **Serving capacity:** enough Ready Pods and resources remain during replacement.
- **Contract compatibility:** old and new clients can call the coexisting servers.
- **State compatibility:** versions understand shared data, sessions, caches, and messages.
- **Rollback capability:** the version chosen for rollback still works with state that has already changed.

Zero v1 Pods left in the Deployment does not guarantee zero old components remain across the system. A worker in another Deployment, an unupgraded client, or messages sitting in a queue may still rely on the old contract.

## 2. Which Parameters Control Pod Replacement Pace?

Example:

~~~yaml
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
~~~

### maxUnavailable and maxSurge

| Parameter | Meaning in the Example |
| --- | --- |
| `replicas: 3` | Desired steady-state replica count is three |
| `maxUnavailable: 0` | Controller does not intentionally drop available Pods below three during a normal rollout |
| `maxSurge: 1` | One extra replica may be created to replace Pods gradually |
| `minReadySeconds: 10` | A new Pod must stay Ready long enough before the Deployment counts it as available |
| `progressDeadlineSeconds: 300` | Reports rollout stalled after the configured interval |

Both rolling update values can be absolute numbers or percentages. When using percentages, `maxUnavailable` rounds down and `maxSurge` rounds up. Both cannot be 0 simultaneously. [Kubernetes Rolling Update Guide](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/).

With three replicas, `25%` corresponds to 0 unavailable and 1 surge. In the lab, absolute numbers are used to make intent obvious.

An illustrative progression:

| Phase | Pod v1 | Pod v2 | What to Observe |
| --- | --- | --- | --- |
| Before update | 3 | 0 | Three old replicas serving |
| New Pod starting | 3 | 1 not Ready | Do not remove old Pod just because new Pod is Running |
| New Pod Ready, not long enough yet | 3 | 1 Ready | New Pod may already receive traffic |
| New Pod counted available | Decreasing | Increasing | Controller continues batch by batch |
| Complete | 0 | 3 available | All desired replicas run the new template |

This illustrates rollout intent, not a fixed-timing sequence. Terminating Pods can still consume resources, causing total existing Pods and resource usage to temporarily exceed three plus one. [Deployment and Terminating Pods](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-update-deployment).

### Ready Differs from Deployment Available

`minReadySeconds` lets the Deployment judge whether a Pod is stable enough to continue the rollout. It **does not delay the Service from sending traffic for an extra 10 seconds after the Pod becomes Ready**.

Readiness must reflect that the instance is already able to accept requests. Never use `minReadySeconds` to compensate for a readiness probe that succeeds too early. [Deployment API: minReadySeconds](https://kubernetes.io/docs/reference/kubernetes-api/apps/deployment-v1/).

### Progress Deadline Is Not an Automatic Rollback Command

When a rollout fails to make progress on time, Kubernetes publishes a condition with reason `ProgressDeadlineExceeded`; the controller may still keep reconciling. This field does not automatically pick a prior revision and roll back for you.

Similarly, `kubectl rollout status --timeout=...` caps how long the CLI waits for a result, not a timeout imposed on in-app work. [Deployment API: progressDeadlineSeconds](https://kubernetes.io/docs/reference/kubernetes-api/apps/deployment-v1/).

If new Pods cannot be scheduled due to insufficient CPU, quota, or surge capacity, the rollout can stall even while old Pods remain healthy. `maxUnavailable: 0` is not an absolute guarantee against request errors when nodes fail or the application has bugs.

## 3. Identifying Contracts That Must Remain Compatible

A release must account for more contracts than HTTP response JSON:

| Contract | Example Change | What Can Break While Coexisting |
| --- | --- | --- |
| HTTP request | Adding a required field, changing number types | Old clients cannot send required data |
| HTTP response | Removing a field, adding a new enum value | Old clients fail to deserialize or misprocess |
| Database | Renaming a column, adding a constraint | Old Pods' reads/writes become invalid |
| Messages | Changing schema or event semantics | Old consumers cannot understand new events |
| Cache/session | Changing Redis storage format | v1 Pods cannot read data written by v2 |
| Configuration | Renaming a key or changing units | Two versions interpret the same value differently |
| Credentials | Revoking old credentials too early | Living Pods or old clients lose access |
| Business behavior | Changing fee calculation rules | Same request yields different results depending on Pod |

Backward compatibility is one direction: new servers still support old clients or old data. In a rolling update you must check the other direction too: do new clients or data produced by the new version break still-living old versions?

### Minimum HTTP Matrix

| Client | Server v1 | Server v2 |
| --- | --- | --- |
| Client v1 | Existing baseline behavior | Must keep the old contract during the support window |
| Client v2 in transition mode | Must accept old responses and send v1-compatible requests | Works with extensions |
| Client v2 with v2-only features enabled | May not work | Enable only once targets are guaranteed compatible |

Do not test only the "new client calls new server" combination. New clients calling old servers are a common source of failures during transition windows.

If a new client starts calling `/api/v2/orders` while the Service still has v1 Pods lacking that route, some requests may return 404. Creating a new path does not automatically route requests only to the matching server version.

## 4. Order API Expansion Example

v1 response:

~~~json
{
  "orderId": "O-1001",
  "amount": 150000.00,
  "status": "CREATED"
}
~~~

v2 response during the compatibility window:

~~~json
{
  "orderId": "O-1001",
  "amount": 150000.00,
  "status": "CREATED",
  "currency": "VND"
}
~~~

In the example, sample orders use VND in both versions. v2 preserves the names, types, and semantics of the three old fields while adding `currency`.

Conditions for a safe transition:

- Client v1 is verified to tolerate unknown JSON fields.
- Client v2 does not require `currency` in responses while v1 servers still exist.
- Defaulting to VND is valid only because the example's legacy data contract guaranteed all such orders used VND.
- New requests sent to v1 servers still conform to the contract v1 understands.

Do not assume "adding a field is always safe." Clients with strict schema validation, payload signatures, or full-JSON comparisons may reject the extension.

### Changes That Look Small Yet Break Contracts

| Change | Risk |
| --- | --- |
| Changing `amount` from number to string | Old clients may fail deserialization |
| Changing units from VND to thousands of VND | Data type still matches yet monetary amounts are wrong |
| Adding status `PENDING_REVIEW` | Clients with closed enums may fail |
| Making an optional field required | Old requests get rejected |
| Changing how `null` or empty strings are handled | Business outcomes may diverge |
| Returning a different HTTP status for the same condition | Client retries or error handling change |

If an incompatible change is needed, create a versioned contract and an explicit client migration plan. You can use a separate Service/route for the new version, but you still must handle compatibility for the database and shared components.

### Separate Deployment from Feature Activation

A practical sequence:

~~~text
1. Deploy servers capable of understanding both old and new contracts.
2. Keep behavior that emits new requests/events turned off.
3. Confirm all required servers and consumers support the new format.
4. Enable the feature in controlled scopes.
5. Monitor business errors, data integrity, and rollback readiness.
6. Remove the old contract only after the support window closes.
~~~

Feature flags must have clear semantics in every version. Never introduce a new config key that v1 ignores while v2 uses it to write data v1 cannot read, and treat "v1 did not error when reading config" as sufficient.

## 5. Databases: Multi-Stage Changes

A shared database can be read from and written to by v1 and v2 Pods at the same time. Renaming or dropping a column as soon as v2 starts immediately breaks serving v1 Pods.

Example: renaming `customer_name` to `display_name` with the same business meaning.

### 5.1. Expand: Widen the Schema First

PostgreSQL SQL example:

~~~sql
ALTER TABLE customer
ADD COLUMN display_name TEXT;
~~~

Adding a nullable column lets old code keep writing without knowing about the new column. Avoid adding `NOT NULL` immediately if old writers have no way to supply a value. DDL statements altering schemas, constraints, and data have specific locking and cost behaviors; plan according to your actual database. [PostgreSQL: Altering Tables](https://www.postgresql.org/docs/current/ddl-alter.html).

Do not rename or drop `customer_name` in this phase.

### 5.2. Transition Release: Define One Authoritative Read Source

An easy design mistake:

~~~text
v2 reads display_name if present, otherwise falls back to customer_name.
v2 writes both columns.
v1 updates customer_name without knowing about display_name.
v2 keeps reading the stale display_name and returns an outdated name.
~~~

Merely adding a fallback fails when old writers remain active.

In the illustrative plan, transition release B does:

~~~text
Read: customer_name remains the authoritative source.
Write: update both customer_name and display_name in the same transaction.
~~~

When v1 updates the old column, release B still reads the right primary source. The new column may not be fully synchronized yet; never treat it as authoritative just because it is non-null.

### 5.3. Backfill and Switch the Read Source Once Conditions Are Met

A complete sequence can look like:

| Phase | Supported Code | Authoritative Read Source | Write Behavior |
| --- | --- | --- | --- |
| A | v1 | Old column | Old column |
| Expand | v1 | Old column | Old column; schema now has new column |
| B transition | v1 and B during rollout | Old column | v1 writes old; B writes both |
| B complete, close v1 rollback | Only B or more compatible versions | Old column | All writers write both |
| Backfill and verify | B | Old column | Controlled synchronization of new data |
| C switch read source | B and C | B reads old; C reads new | Both continue writing both |
| D stop using old column | C and D during rollout | New column | C writes both; D may write new only |
| Contract | Only D and versions not using old column | New column | Old column can be dropped after closing rollback to C |

At step C, rolling back to B is still safe because both B and C write both columns. However, v1 must never return as a single-column writer after switching the read source, unless an equivalent synchronization mechanism exists.

At step D, old-column data may become incomplete because D only writes the new column. Thus rolling back to B is no longer a default option. Before dropping the old column, remove any C instances that may still write to it.

This is an illustrative plan; if you need to keep v1 rollback open longer, keep the old source authoritative longer or design database-level synchronization.

### 5.4. Backfill Is Not Just a Single UPDATE

A backfill must consider:

- Batching work so transactions or locks are not held too long.
- Avoiding overwriting newer data with stale snapshots while the application keeps updating rows.
- Checkpointing and safe re-runnability.
- Verifying completeness, consistency, and semantic correctness.
- Accounting for non-HTTP writers: batch jobs, consumers, admin tools, and workers in other Deployments.

Never let every new Pod execute a compatibility-breaking migration simultaneously at startup. Choose controlled migration orchestration and know which steps run once versus which steps are safely repeatable.

A `rollout undo` only restores the Pod template. It does not automatically reverse migrations, written data, or executed backfills.

## 6. Messages, Caches, and Sessions Also Span Multiple Versions

### Messages Must Remain Compatible with Surviving Consumers

If v2 starts emitting an event that v1 consumers do not understand, failures can appear after the HTTP rollout already finished. Queues retain events and consumers may be rolled back independently.

Verify both directions:

~~~text
Producer v1 -> Consumer v2: new consumer can read old events.
Producer v2 -> Consumer v1: new events are still emitted in a form v1 understands.
~~~

One transition pattern is deploying consumers capable of reading both old and new schemas first, and only then letting producers emit the new schema. If no compatible payload shape exists, use a versioned event type or topic and a consumer migration plan.

Keep field semantics, units, timestamp formats, and enum values clear. Adding a new enum value can break consumers even if JSON parses cleanly.

When a consumer or HTTP handler retries after a Pod terminates, idempotency keys must stay stable for the same business operation. Rolling updates and graceful shutdown do not automatically guarantee exactly-once processing.

### Caches and Sessions Need Explicit Read/Write Policies

For example, v2 changes a Redis value's serialization format while writing to the same key v1 reads. A subsequent request hitting v1 can fail even with no database change.

Options include:

- Maintaining a common serialization format during the coexistence window.
- Embedding a format version in the payload and supporting reading all active formats.
- Using versioned key namespaces when caches can be rebuilt and transition cost is acceptable.
- Moving sessions to a shared store with a compatible format instead of keeping essential state only in Pod memory.

Sticky sessions can make failures appear less frequently without proving compatibility. Old Pods will still be replaced or connections can shift to another replica.

Compatibility windows can therefore outlast the rollout itself: account for unupgraded clients, event retention, session/cache TTLs, still-valid credentials, and rollback windows.

## 7. Configuration and Permissions Are Part of the Release

A release should be described by more than just an image:

~~~text
Image or digest
+ configuration revision
+ supported data schema
+ feature flag state
+ accepted credential versions or key sets.
~~~

### 7.1. Use Stable Configuration per Release

If v1 and v2 Pods reference the same mutable ConfigMap being edited in place, both can see new config at different times depending on consumption mode.

For environment variables sourced from a ConfigMap, updating the ConfigMap does not automatically update the environment of running containers. For standard volumes, projected files update eventually; whether the application reloads those values is a separate question. [Kubernetes ConfigMap: usage patterns](https://kubernetes.io/docs/concepts/configuration/configmap/).

A traceable pattern is creating revisioned ConfigMaps such as `orders-config-r1` and `orders-config-r2`, and updating the reference in the Pod template alongside the image. Old Pods keep using r1; new Pods use r2.

With `immutable: true`, object contents cannot be updated in place. Create a new revision instead of editing the old object. Keep old objects around as long as rollbacks still reference them.

Editing the contents of an identically named ConfigMap does not automatically create a new Deployment revision. A checksum annotation on the Pod template can be used by deployment tooling to trigger a rollout when config changes, but that must be designed into your tooling rather than assumed from Deployment itself.

### 7.2. Configuration Watcher Is Not a Rolling Update Mechanism

Spring Cloud Kubernetes Configuration Watcher can send refresh requests or Bus events so instances reload configuration; it also has shutdown strategies depending on configuration. [Spring Cloud Kubernetes Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Refreshing multiple instances is not a cluster-wide atomic transaction. During refresh, both "old binary with new config" and "new binary with old config" combinations can exist simultaneously.

If an external mechanism invokes shutdown on multiple instances, you cannot rely on a Deployment rollout's `maxUnavailable` to guarantee only one instance is affected. That setting governs replica replacement managed by Deployment; it does not cover every cause of application shutdown or readiness loss.

Choose one explicit workflow per change type:

| Configuration Type | Suitable Deployment Approach |
| --- | --- |
| Compatible tuning parameter, verified refresh-safe | Monitored refresh |
| Change coupled to binary code | Config revision and image together in Pod template |
| Feature enabled only after all components support it | Flip flag after capability deployment phase |
| Change requiring restart to take effect | Controlled rollout with proper readiness |

Do not simultaneously use a ConfigMap change to refresh all old Pods and deploy a new image unless every combination has been validated.

### 7.3. Secret Rotation Needs an Overlap Window

An old Pod may still hold old credentials in its environment or connection pools. Creating a new Secret does not mean existing connections have switched credentials.

The sequence typically needs a window where target systems accept both old and new credentials, instances roll over to the new credentials, usage is verified, and only then are old credentials revoked. For tokens or signing keys, also consider previously issued tokens and their lifetimes.

Kubernetes has distinct Secret update behaviors by consumption method: volumes, environment variables, or API access. Do not assume all methods update identically. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

In release logs, log only revision identifiers or key versions; never log Secret values.

### 7.4. Grant Required Permissions Before New Pods Need Them

For example, a new client version switches from Endpoints to EndpointSlices. The client's ServiceAccount must have permission to read the new API resource before deploying that client; old permissions must also stay in place while old Pods still use them.

Spring Cloud Kubernetes has an option to use EndpointSlices and requires corresponding RBAC for `endpointslices` in the `discovery.k8s.io` group. [DiscoveryClient 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

This is an expand-permissions-first, contract-later change. A server that only serves HTTP and gets probed by the kubelet does not need Kubernetes API read permissions just to participate in a rollout.

## 8. Sample Application Observing v1 and v2 Contracts

The sample project needs `spring-boot-starter-web` and `spring-boot-starter-actuator`, with versions managed by a compatible Spring Boot parent/BOM.

File and image names in the practice section are instructions for preparing the sample project. They do not represent pre-built images. Replace example images with actual artifacts from your practice environment and keep them immutable via fixed tags or verified digests.

### 8.1. Java Code

Main application:

~~~java
package example.rollout;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrderApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
~~~

Illustrative controller using release configuration to toggle the added response field:

~~~java
package example.rollout;

import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    private final String release;
    private final String podName;
    private final boolean currencyEnabled;

    public OrderController(
            @Value("${release.version:local}") String release,
            @Value("${POD_NAME:local}") String podName,
            @Value("${release.currency:false}") boolean currencyEnabled) {
        this.release = release;
        this.podName = podName;
        this.currencyEnabled = currencyEnabled;
    }

    @GetMapping("/api/orders/{id}")
    public ResponseEntity<Map<String, Object>> getOrder(
            @PathVariable("id") String id) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("orderId", id);
        body.put("amount", new BigDecimal("150000.00"));
        body.put("status", "CREATED");

        if (currencyEnabled) {
            body.put("currency", "VND");
        }

        return ResponseEntity.ok()
                .header("X-App-Version", release)
                .header("X-Pod-Name", podName)
                .body(body);
    }
}
~~~

Place both classes in separate Java files within the `example.rollout` package. The response returns fixed sample data; it verifies routing and the JSON contract rather than implementing real order persistence.

Both practice images can use this controller skeleton while the release revision decides whether to emit `currency`. In a real project, run the compatibility matrix against the actual v1 and v2 binaries, because their code may differ much more than this illustration.

`application.yml` configuration:

~~~yaml
spring:
  application:
    name: order-service
  lifecycle:
    timeout-per-shutdown-phase: 20s

server:
  port: 8080
  shutdown: graceful

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
~~~

Graceful shutdown gives the web server time to finish in-flight requests when the application context closes. How new requests are rejected depends on the web server and persistent connection usage. `timeout-per-shutdown-phase` is a per-phase timeout, not a maximum combined shutdown limit across all components. [Spring Boot 3.5: graceful shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html).

The image must deliver stop signals properly to the Java process, such as running Java with an exec-form entrypoint instead of wrapping it in a shell that does not forward signals.

### 8.2. Initial Deployment Manifest

Example `orders-v1.yaml`:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: rollout-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config-r1
  namespace: rollout-lab
immutable: true
data:
  RELEASE_VERSION: "v1"
  RELEASE_CURRENCY: "false"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config-r2
  namespace: rollout-lab
immutable: true
data:
  RELEASE_VERSION: "v2"
  RELEASE_CURRENCY: "true"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: rollout-lab
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
        release: v1
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 45
      containers:
        - name: app
          image: example/order-service:1.0.0
          envFrom:
            - configMapRef:
                name: orders-config-r1
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 45
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: order-service
  namespace: rollout-lab
spec:
  type: ClusterIP
  selector:
    app: order-service
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

The Service selects `app: order-service`, so both release v1 and v2 can serve. The `release` label is for observation and is not part of the Deployment's immutable selector.

Resource requests/limits are starting lab values and should be measured for your application. The cluster also needs enough capacity for surge Pods and terminating old Pods.

`terminationGracePeriodSeconds: 45` sets the Pod's termination budget. If using `preStop`, hook time counts against that budget; shutdown phases and background work also count. When the budget expires, a still-running process can be forcibly terminated. [Kubernetes: Pod termination flow](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination-flow).

The sample does not add a fixed sleep to `preStop`. In real deployments, endpoint updates and web server shutdown proceed through coordination paths with latency; verify draining and real connections rather than treating a sleep number as a guarantee of zero dropped requests.

## 9. Practicing a Rollout and Observing Two Versions

The commands below target the lab namespace once images and sample files are prepared. This is a procedure for the learner to run, not pre-captured output.

### 9.1. Bring v1 to a Stable Baseline

~~~powershell
kubectl apply -f orders-v1.yaml
kubectl rollout status deployment/order-service -n rollout-lab --timeout=360s
kubectl rollout history deployment/order-service -n rollout-lab
~~~

Record the revision, image, and ConfigMap matching the verified baseline. Revision 1 applies only if this really is the Deployment's first rollout in the lab.

Open observation windows:

~~~powershell
kubectl get pods -n rollout-lab -l app=order-service -L release,pod-template-hash -w
~~~

~~~powershell
kubectl get replicasets -n rollout-lab -l app=order-service -w
~~~

Inspect endpoint state when needed:

~~~powershell
kubectl get endpointslices -n rollout-lab -l kubernetes.io/service-name=order-service -o yaml
~~~

### 9.2. Call via the Service from Inside the Cluster

Start a tool Pod with curl. The example uses `curlimages/curl`; substitute a tool image provided by your lab registry if needed:

~~~powershell
kubectl run rollout-caller -n rollout-lab --image=curlimages/curl --restart=Never --rm -it --command -- sh
~~~

Inside the tool Pod's shell, invoke multiple times:

~~~sh
curl -i --http1.1 -H 'Connection: close' --max-time 3 http://order-service/api/orders/O-1001
~~~

Record `X-App-Version`, `X-Pod-Name`, HTTP status code, and JSON body. Opening a new connection on each call avoids pinning the test to one existing connection.

While on v1, the three fields `orderId`, `amount`, and `status` must match their defined semantics. In real systems, use the actual client or maintained contract test suite to verify, rather than just eyeballing JSON in a terminal.

### 9.3. Update Both Image and Config Reference in One Update

Prepare `orders-v2.patch.json`:

~~~json
{
  "spec": {
    "template": {
      "metadata": {
        "labels": {
          "release": "v2"
        }
      },
      "spec": {
        "containers": [
          {
            "name": "app",
            "image": "example/order-service:1.1.0",
            "envFrom": [
              {
                "configMapRef": {
                  "name": "orders-config-r2"
                }
              }
            ]
          }
        ]
      }
    }
  }
}
~~~

After replacing the image with your real artifact, apply:

~~~powershell
kubectl patch deployment order-service -n rollout-lab --type=strategic --patch-file orders-v2.patch.json
kubectl rollout status deployment/order-service -n rollout-lab --timeout=360s
~~~

Strategic merge updates the container named `app` while keeping untouched fields such as probes, ports, and resources; the example's `envFrom` list is switched to ConfigMap r2.

Combining both changes in a single update avoids accidentally creating an intermediate revision with "new image, old config" from split deploy steps. Even so, verify every combination that could still occur from refreshes or other config sources if your system uses them.

In a GitOps environment, update the declarative source so the reconciler does not revert the Deployment to the old template. The patch commands here are for direct lab practice.

### 9.4. What to Observe During the Rollout

While continuing to call via the Service:

- There is a window where endpoints for both v1 and v2 are simultaneously eligible to serve.
- `X-App-Version` and Pod name identify which version handled each request.
- Both responses still contain `orderId`, `amount`, and `status` with the same types and semantics.
- v2 responses add `currency`; clients in transition mode must accept both shapes.
- The new ReplicaSet scales up gradually while the old ReplicaSet scales down.
- Old Pods should terminate gracefully; do not look only at total Ready Pods.

Do not expect responses to alternate strictly v1/v2, and do not assume `maxSurge: 1` equates to a fixed traffic percentage. RollingUpdate manages replicas, not weighted traffic splitting.

After the rollout completes, continue monitoring business behavior for an appropriate period. A successful `rollout status` reports Deployment progress; it does not replace verifying data and behavior.

## 10. Verifying Compatibility Before Full Release

The HTTP lab illustrates only a small slice of a release. A meaningful verification suite focuses on the boundaries between versions.

| Scenario | Result to Confirm |
| --- | --- |
| Client v1 calls server v2 | Deserializes cleanly and preserves supported behavior |
| Transitional client v2 calls server v1 | Handles missing fields validly; avoids v2-only features |
| v1 writes, v2 reads | New version understands data created under the old contract |
| v2 writes, v1 reads | Old version does not fail on new data created during support window |
| Both versions update concurrently | No divergence between two data sources or lost updates |
| New producer, old consumer | Never emits schemas that living consumers cannot understand |
| New consumer reads old backlog | Old events are still processed with correct semantics |
| Rollback after v2 has written | Old binary still runs cleanly against current state |
| Pod terminated mid-processing | Retries and checkpoints cause no unexpected duplicate side effects |
| Pods with old and new config coexist | Every permitted combination has well-defined behavior |

Use real data fixtures and actual client binaries from the old version. A fresh test rewritten from the new version's perspective can overlook the old version's exact constraints.

With v2 adding `currency`, beyond VND also test what happens when another currency appears. If v1 can only understand VND, do not enable creating non-VND orders while v1 is still allowed to read those orders. Unchanged JSON structure does not guarantee compatible data semantics.

### Version-Segmented Observability

Useful signals include:

- HTTP error rates, timeouts, and parse errors segmented by release.
- p95/p99 latency, in-flight requests, and active connections.
- Constraint violations, schema read errors, or data discrepancies.
- Consumer lag, retries, dead-letter counts, and event deserialization errors.
- Restarts, readiness flapping, and startup durations.
- Operations deduplicated by idempotency or recovered from checkpoints.

Tag logs and metrics with image/release and config revision to correlate changes with symptoms. An aggregate error rate can mask a new v2 canary receiving only a small share of traffic; inspect each version cohort specifically.

Business bugs may not return 5xx. For instance, an `amount` that remains a number yet shifts units will pass health checks and many generic HTTP metrics.

## 11. Rollback Is Another Transition

A rollback also creates a coexistence window. When bringing v1 back, v2 Pods may still be serving or finishing in-flight work; new data already exists and new events may still sit in queues.

Before rolling back, answer:

1. Which revision was actually verified healthy?
2. Do the image and ConfigMap/Secret referenced by that revision still exist?
3. Does the current schema still support that version?
4. Can that version understand data and events already produced by v2?
5. Do feature flags or new credentials need adjustment as part of recovery?

### Practicing Restoring a Known Pod Template

View history:

~~~powershell
kubectl rollout history deployment/order-service -n rollout-lab
~~~

Pick the genuinely appropriate baseline revision; in a freshly created lab, that may be 1:

~~~powershell
$goodRevision = 1
kubectl rollout history deployment/order-service -n rollout-lab --revision=$goodRevision
~~~

After inspecting the template, run:

~~~powershell
kubectl rollout undo deployment/order-service -n rollout-lab --to-revision=$goodRevision
kubectl rollout status deployment/order-service -n rollout-lab --timeout=360s
~~~

In the sample, template r1 holds both image v1 and the `orders-config-r1` reference. Because ConfigMap r1 was preserved intact, Pods return to that exact configuration. If you kept Deployment history while deleting ConfigMap r1 or mutating an identically named ConfigMap, recoverability is no longer equivalent.

Deployment revisions are stored via retained ReplicaSets. `revisionHistoryLimit` must match your rollback plan and artifact retention. [Deployment: revision history](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#revision-history-limit).

### When a Rollout Is Paused

You can pause to investigate or batch changes, but pausing does not pull healthy v2 Pods out of endpoints and does not undo data they already wrote.

Kubernetes does not allow rolling back a paused Deployment until it is resumed. If in this state, plan template fixes or resume and then perform the proper rollback; never treat pause as automatic traffic isolation. [Deployment: pausing and resuming](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#pausing-and-resuming-a-rollout-of-a-deployment).

### When Binary Rollback Is No Longer Safe

For example, a column v1 needs has already been dropped, or v2 has already written an enum state v1 cannot parse. At that point, a control-plane undo succeeding can still reintroduce failures.

Recovery options include disabling the offending feature flag, rolling forward with a compatible fix, restoring schema support, or executing a prepared data-recovery procedure. Never assume running a downward migration is safe, especially when it could destroy valid newly generated data.

Close a version's rollback window only once you know for certain when that code is no longer permitted to run.

## 12. Relationship to DiscoveryClient and Spring Cloud LoadBalancer

During a rollout, a stable Service name normally points to endpoints of both old and new Pods that are Ready. DiscoveryClient discovering instances does not itself prove those instances share the same business contract.

If Spring Cloud LoadBalancer selects Pods directly, instance-list caches and connection pools can keep a client using stale targets for some time. When calling via a Service, cluster networking manages backends. Both paths require the application to tolerate transition windows.

Principles to apply:

- Use readiness to keep half-initialized Pods out of regular serving targets.
- Do not enable fetching not-ready addresses for business clients merely to see new Pods sooner.
- Keep Services and namespaces strictly scoped to avoid mixing application groups.
- If routing by version labels, use a filter or dedicated Service/route that actually honors those labels.
- Maintain appropriate RBAC permissions for clients across both versions during the transition.

A dedicated v2 Service with selector `release: v2` can establish a separate call path for a new API. Yet if it shares a database, events, or caches with v1, state compatibility still has to be solved.

When you need traffic percentage splitting, evaluate canary or weighted routing via your deployment infrastructure. Never treat surge replica count as a substitute for traffic control.

## 13. Diagnosing Rollout Failures by Symptom

| Symptom | Possibility to Check | Investigation Path |
| --- | --- | --- |
| New Pod Pending while old Pods remain | Insufficient surge resources, quota, or scheduling constraints | Events, requests/limits, quotas, and cluster capacity |
| New Pod Running yet not available | Readiness, startup, or minReadySeconds | Probe outcomes, startup logs, Deployment conditions |
| Rollout completes yet a client cohort errors | Broken response/request contract | Client version, strict schemas, enums, and data types |
| Database errors occur only in v1 | Migration broke the old schema | Columns, constraints, and queries of the old binary |
| Data flips between right and wrong by Pod | Two divergent data sources or business rules | Old writers, dual writes, and authoritative read source |
| Config revision out of sync with image | Split template updates or unplanned refresh | Pod spec, env sources, watchers, and declarative source |
| v2 healthy yet v1 loses dependency access | Old credentials revoked or RBAC narrowed too early | Accepted credential set and per-client permissions |
| HTTP healthy yet consumer lag climbs | New events unsupported by surviving consumers | Producer/consumer schemas, retries, and backlogs |
| Undo finished yet system still fails | Shared state already moved past old version's capability | Schema, data, config, keys, and emitted events |

A release can be considered ready to proceed when the new version honors contracts during coexistence, version-segmented signals stay stable, and recovery paths have been verified against actual post-transition state. Removing old API fields, database columns, permissions, or credentials should be a separate follow-up step once all remaining dependents have passed their support window.
