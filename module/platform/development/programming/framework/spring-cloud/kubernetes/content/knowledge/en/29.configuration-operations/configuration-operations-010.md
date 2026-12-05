# Criteria for Confirming a Change Is Effective Across All Replicas

## 1. Context and Objectives

A ConfigMap change has been accepted by Kubernetes, Configuration Watcher has sent a notification, and a request through the Service succeeded. Those three signals are still insufficient to conclude that every Spring application replica is using the new configuration.

In the **SPRING_CLOUD_KUBERNETES** module, this lesson belongs to the **Configuration Operations** chapter. It focuses on defining the replica scope, collecting evidence from actual running processes, and reaching a verifiable conclusion when changing a ConfigMap or Secret.

After this lesson, you will be able to:

- Distinguish between data stored, loaded, and active inside clients.
- Build a complete inventory of replicas requiring confirmation.
- Design configuration identifiers and confirmation responses per process.
- Handle replicas that fail to respond, restart, or appear during autoscaling.
- Confirm effectiveness via behavior and service quality.

Concluding "all replicas" must always be tied to scope, observation time, and evidence freshness. It is not a guarantee that a Pod created in the future has already been verified.

## 2. Distinguishing Evidence Levels

A change passes through multiple layers:

~~~text
Managed configuration source
    -> ConfigMap/Secret in API
    -> file or data received by client
    -> Environment and bound configuration
    -> HTTP client / SDK / pool / consuming bean
    -> actual requests or jobs
~~~

| Signal | What it can prove | What it cannot prove |
| --- | --- | --- |
| API write to ConfigMap succeeds | Object was persisted | Pods received the data |
| File inside one Pod changed | Data reached that Pod's filesystem | Client re-read and reapplied it |
| Refresh notification sent | Notification path ran up to a point | Every target received it and every bean applied it |
| Environment holds new value | Effective property source changed | Objects holding copies of values updated |
| Deployment rollout complete | Replacement by Pod template reached state | Dynamic configuration inside clients took effect |
| Readiness or health UP | Configured health checks pass | Specific timeout, token, or feature flag change works |
| One request via Service succeeds | One call path succeeded | All replicas were reached |
| Each process has fresh confirmation and matching check | Evidence exists per replica in scope | Components outside scope also transitioned |

ConfigMap volumes update via eventual consistency; environment variables do not auto-update inside running processes; and `subPath` mounts do not receive automatic updates. [ConfigMap update mechanics](https://kubernetes.io/docs/concepts/configuration/configmap/).

These differences determine whether to wait for files, execute a refresh, or create new processes. Never use the same single signal to represent every configuration-loading method.

## 3. Defining "All Replicas" Before Computing Ratios

### 3.1. Scope by Managing Owner

For example, suppose the target is Deployment `orders` in namespace `config-confirmation-lab`. Identify the exact Deployment, related ReplicaSets, and the Pods belonging to them.

The `app: orders` label helps initial lookup, but is not a unique ownership identifier. A canary, Job, or another Deployment might share the same label.

The verification scope should explicitly state:

| Item | Example to specify |
| --- | --- |
| Environment | Cluster and namespace |
| Workload | Resource kind, name, and UID |
| Container | Container actually reading and using the config |
| Target members | Pods part of the change and desired serving capacity |
| Members still on old version | Draining Pods or in-progress jobs |
| Non-Service consumers | Workers, Jobs, or other apps sharing the source |
| Template for future runs | References on CronJobs or workloads spawning new Pods |

If you only checked a canary, report "canary passed." Never extrapolate the conclusion to "the entire system passed."

### 3.2. Do Not Use Only the Ready List as Your Denominator

Suppose a Deployment requires four replicas:

~~~text
Pod A: using new config
Pod B: using new config
Pod C: using new config
Pod D: Pending or unconfirmed
~~~

If you count only the three responding Pods, the ratio looks like 3/3. Yet the four-replica target is still unmet. The accurate result is three passed, one lacking evidence or not yet running.

Check separately:

- Desired replica count under current desired state.
- Actual Pod set within scope.
- Processes that have supplied valid evidence.
- Old Pods that may still be serving or finishing work.

Never omit failing Pods from the report just to achieve a 100% rate.

### 3.3. Service and DiscoveryClient Provide Different Perspectives

EndpointSlices track `ready`, `serving`, and `terminating` conditions for routing decisions. They do not contain evidence that clients inside Pods are using the target configuration. [EndpointSlice conditions](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

DiscoveryClient also has configured namespace scope and Service filters. Its returned list is not automatically a catalog of every consumer of a ConfigMap or Secret. [DiscoveryClient scope](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Reconcile:

~~~text
Workload scope to update
    + targets still able to receive traffic
    + consumers not routed through a Service
    + state of routing systems
~~~

Spring Cloud LoadBalancer, proxies, or clients may still hold instance lists in cache. A draining old Pod or a worker without an HTTP endpoint must still be handled according to the chosen scope.

## 4. Target Identification: Know Exactly What Must Take Effect

### 4.1. Separate the Change Attempt from Configuration Content

You can use two identifiers:

~~~json
{
  "changeId": "orders-change-042",
  "targetConfigRevision": "runtime-r42"
}
~~~

`changeId` identifies the orchestration attempt. `targetConfigRevision` identifies the desired content or configuration set. During a rollback, a new `changeId` can point back to `runtime-r41` content; target content does not always have to be numerically higher.

This is an application and operations metadata design, not a required built-in field of Spring Cloud Kubernetes.

Never use `resourceVersion`, Deployment revision numbers, and business version names interchangeably. They serve distinct mechanisms.

### 4.2. Markers Must Be Tied to Actually Used Data

If you only add `ops.config-revision: runtime-r42` while forgetting to change the timeout, the new marker does not prove new behavior.

A target requires all of:

- Desired artifact or data source.
- Properties and constraints that must actually change.
- Consuming objects that must be updated.
- Behavioral checks able to distinguish old from new versions.

Example:

~~~text
Target runtime-r42:
  orders.remote.timeout = 750 ms
  orders.remote.max-attempts = 1
  inventory client constructed with these two values
  controlled timeout test matching that configuration
~~~

Keys in this example are application-defined contracts. They do not automatically configure every HTTP client merely by appearing in a ConfigMap.

### 4.3. Same Version Does Not Mean Every Value Is Identical

Two replicas can validly share a configuration release while differing in regional, profile, or shard endpoints. Criteria must specify expected values per group rather than demanding every field always match verbatim.

Conversely, having the same `runtime-r42` marker while one Pod has its timeout overridden to 2 s by an environment variable fails the target.

Spring Boot defines precedence among configuration sources; environment variables or command-line arguments can override values imported from files. [Configuration source precedence](https://docs.spring.io/spring-boot/reference/features/external-config.html).

If using fingerprints, compute them only over normalized non-sensitive configuration sets. Never expose password or token hashes as a safe substitute for version identifiers.

## 5. Per-Process Confirmation Contract

### 5.1. Identify by Pod UID and Process Run

Pod names can be reused when another Pod replaces an old one. Containers can also restart inside the same Pod. Therefore, evidence should bind to both Pod identity and application run. [Pod and container lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

A practical composite key can include:

~~~text
namespace
+ verified workload UID
+ Pod UID
+ container name
+ process instance ID
~~~

The `process instance ID` is generated by the application on each startup, or is a trustworthy run identifier from the environment. Never use a response from a dead process to confirm a new process.

Pod fields can be supplied via the Downward API:

~~~yaml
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
~~~

These fields can be provided without forcing the application to call the Kubernetes API solely to learn Pod identity. [Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/).

Reported identities must still be reconciled against inventory and controlled collection paths; never trust a self-reported UID payload without verifying the source.

### 5.2. Represent Distinct Application Levels

A status record may include:

| Field | Semantics that must be implemented |
| --- | --- |
| `loadedRevision` | Configuration snapshot successfully read and parsed |
| `activeRevision` | Snapshot currently driving the live client or executor |
| `verifiedRevision` | Snapshot that passed an appropriate test on the active object |
| `processInstanceId` | Process run that produced the evidence |
| `result` | `PASS`, `REJECTED`, `APPLYING`, or status with clear semantics |
| `verificationId` | Which check produced the result |
| `verifiedAt` or reception timestamp | Checks evidence freshness |

Example custom internal interface:

~~~json
{
  "podUid": "pod-uid-example-a",
  "container": "app",
  "processInstanceId": "process-example-9",
  "changeId": "orders-change-042",
  "loadedRevision": "runtime-r42",
  "activeRevision": "runtime-r42",
  "verifiedRevision": "runtime-r42",
  "verificationId": "inventory-timeout-check-v1",
  "result": "PASS",
  "verifiedAt": "2026-11-25T03:15:00Z"
}
~~~

This is an illustrative contract, not a built-in endpoint or metric in Spring.

`loadedRevision` is published only after reading valid data. `activeRevision` changes only when the corresponding client is actually placed into service. `verifiedRevision` changes only after a successful test of that exact client.

### 5.3. Do Not Confirm Solely from Refresh Events

Refresh Scope uses proxies and lazy initialization. A bean may only be recreated on its next invocation, so a refresh event or HTTP success response does not prove initialization succeeded. [Refresh Scope lifecycle](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html).

A sound recording sequence:

~~~text
Receive change signal
    -> read and validate target snapshot
    -> update or replace consuming object
    -> mark active once transition completes
    -> execute safe verification check
    -> mark verified for that exact snapshot and process
~~~

If a candidate is rejected or creating the new client fails, the response must show failure or in-progress status. Never update `activeRevision` simply because Environment contains the new marker.

### 5.4. Evidence Must Be Fresh and Non-Leaking

An old `PASS` is no longer sufficient if the client changed again or the process just restarted. Enforce freshness limits and re-collect whenever run identity changes.

If nodes experience clock skew, do not rely solely on subtracting Pod-sent timestamps. Record reception timestamps at the aggregator, combined with fresh check IDs and inventory observation timestamps.

Expose only necessary fields: revisions, status, timestamps, and sanitized errors. Never return the full Environment, Secret values, Authorization headers, or client configs containing credentials.

## 6. Criteria to Decide a Change Is Complete

### 6.1. Per-Replica Conditions

A process within scope passes only when all hold simultaneously:

1. Its identity matches a member currently needing confirmation.
2. `loadedRevision` matches the target content for its cohort.
3. `activeRevision` proves the live object uses that version.
4. An appropriate check yields `verifiedRevision` matching target.
5. Results are sufficiently fresh and belong to the current run.
6. No apply errors or constraint violations remain.

Not every application must store these exact field names. Ensure equivalent evidence exists with unambiguous semantics.

### 6.2. Scope-Wide Conditions

This can be expressed as:

~~~text
Complete
    = full target member set is known
      AND desired capacity/replica count is satisfied
      AND every mandatory member has valid evidence
      AND no old versions remain serving outside transition policy
      AND behavior and service quality meet requirements
      AND state remains stable across the chosen observation window
~~~

Reference ratio:

~~~text
coverage = count of current process IDs with passing evidence
           / count of actual mandatory members requiring confirmation
~~~

`coverage = 100%` is meaningful only after verifying the denominator. Still check desired capacity and unscheduled Pods; do not let a shrunk actual member set hide a missing replica.

If a workload currently has zero replicas, never infer all processes applied the change merely because zero violations occurred. You can confirm templates for future runs, while marking runtime effective state unverified or not-applicable per explicit policy.

### 6.3. Separate Operational Outcomes

| Outcome | When used |
| --- | --- |
| `PENDING` | Distribution, apply, or evidence collection still in progress within deadline |
| `FAILED` | Unacceptable error occurred or deadline passed without meeting criteria |
| `SUCCEEDED` | All conditions in scope satisfied at the evaluation checkpoint |
| `SUPERSEDED` | Another change replaced the target before conclusion |

Never use "no errors seen" as a substitute for `SUCCEEDED`. An unresponsive replica must be recorded as missing evidence, never assumed passed.

## 7. Example: Confirming a New Timeout Across Three Replicas

### 7.1. Change Target

Suppose Deployment `orders` has three replicas in `config-confirmation-lab`. Version `runtime-r41` uses a 2 s timeout. Version `runtime-r42` must use a 750 ms timeout and at most one call to `inventory`.

The application has a custom client supporting snapshot application and a safe verification check. That is a prerequisite of the practice environment; merely adding properties to a ConfigMap does not create that capability.

Illustrative target ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime
  namespace: config-confirmation-lab
  labels:
    spring.cloud.kubernetes.config: "true"
  annotations:
    spring.cloud.kubernetes.configmap.apps: "orders"
data:
  application.yaml: |
    ops:
      change-id: orders-change-042
      config-revision: runtime-r42
    orders:
      remote:
        timeout: 750ms
        max-attempts: 1
~~~

In the volume approach, the application can import the file from the mounted directory. The snippet below merges into an existing container and PodSpec; it is not a complete Deployment:

~~~yaml
containers:
  - name: app
    env:
      - name: SPRING_CONFIG_IMPORT
        value: "file:/etc/orders/application.yaml"
      - name: POD_UID
        valueFrom:
          fieldRef:
            fieldPath: metadata.uid
      - name: POD_NAME
        valueFrom:
          fieldRef:
            fieldPath: metadata.name
      - name: POD_NAMESPACE
        valueFrom:
          fieldRef:
            fieldPath: metadata.namespace
    volumeMounts:
      - name: runtime-config
        mountPath: /etc/orders
        readOnly: true
volumes:
  - name: runtime-config
    configMap:
      name: orders-runtime
~~~

Do not use `subPath` for this example's file-update path. With API loading, replace file inspection with evidence that the API source was read and applied properly.

### 7.2. Status After Sending Notifications

Suppose the collector receives:

| Current Pod | Loaded | Active client | Verified | Per-Pod conclusion |
| --- | --- | --- | --- | --- |
| A | r42 | r42 | r42, PASS | Passed |
| B | r42 | r41 | None yet | Not passed |
| C | r41 | r41 | None yet | Not passed |

All three Pods may still be Ready. A normal request through the Service may also succeed on all three because `inventory` responds faster than both timeouts.

The conclusion at this moment is one out of three replicas has sufficient evidence. Never conclude three out of three simply because Watcher sent three notifications.

Pod B needs investigation at the client-swap step. Pod C needs investigation at the distribution or source-reading step.

### 7.3. Checks Must Distinguish `r41` from `r42`

In the test environment, you can use a safe read API on an inventory simulator configured with a response latency between 750 ms and 2 s.

Under controlled call conditions:

- An `r41` client can receive a response before the 2 s timeout.
- An `r42` client must exhibit a timeout matching the 750 ms policy.
- Call count at the simulator must match `max-attempts` equal to 1.

Do not demand an exact 750 ms wall-clock measurement. Define tolerances and test conditions upfront, as scheduling, networking, handshakes, and client budget handling all affect timings.

The check must pass through each process's active client. Calling the simulator directly with `curl` only proves the simulator is reachable; it does not test `orders`'s client timeout.

Never inject this latency fault into side-effecting flows or disrupt real services. Pick a simulator or test route designed for verification.

### 7.4. Once All Three Pass

After B and C apply successfully, collect fresh evidence:

~~~text
A, UID A, current process: loaded r42, active r42, verified r42
B, UID B, current process: loaded r42, active r42, verified r42
C, UID C, current process: loaded r42, active r42, verified r42
~~~

Then re-read inventory, reconcile serving capacity, and observe the stability window. If no membership changes occurred and remaining criteria pass, you can conclude the evaluated scope converged at that milestone.

If HPA just created Pod D, the old three-replica set is no longer sufficient to conclude for a four-replica target. D must be added to the confirmation scope.

## 8. Collecting Evidence from Kubernetes and the Application

### 8.1. Reading Deployment Status and Ownership

The commands below are guides for a test environment, not outputs from a live run:

~~~bash
kubectl get deployment orders -n config-confirmation-lab -o 'custom-columns=NAME:.metadata.name,UID:.metadata.uid,GENERATION:.metadata.generation,OBSERVED:.status.observedGeneration,DESIRED:.spec.replicas,UPDATED:.status.updatedReplicas,READY:.status.readyReplicas,AVAILABLE:.status.availableReplicas'
kubectl get replicasets -n config-confirmation-lab -l app=orders -o json
kubectl get pods -n config-confirmation-lab -l app=orders -o 'custom-columns=NAME:.metadata.name,UID:.metadata.uid,OWNER_UID:.metadata.ownerReferences[*].uid,PHASE:.status.phase,RESTARTS:.status.containerStatuses[*].restartCount'
~~~

Check the Deployment's actual selector. Follow `ownerReferences` to trace the owning controller and the Pod → ReplicaSet → Deployment chain. Do not merely count every resource sharing a label.

`observedGeneration`, `updatedReplicas`, `readyReplicas`, and `availableReplicas` describe controller and Pod template status with distinct meanings. [DeploymentStatus](https://kubernetes.io/docs/reference/kubernetes-api/apps/deployment-v1/).

Confirm the controller observed the relevant generation and desired capacity matches. However, editing a same-named ConfigMap does not turn `updatedReplicas` into a counter of clients that received configuration.

### 8.2. Using `rollout status` Within Its Proper Scope

~~~bash
kubectl rollout status deployment/orders -n config-confirmation-lab --timeout=300s
~~~

This command is useful when changes roll out via a new Pod template. A Deployment completing rollout is not a semantic test of timeouts or tokens inside the application. [Deployment rollout status](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

When refreshing a mutable ConfigMap, the Pod template may remain unchanged. In that case, `rollout status` may reflect only a prior rollout and provide zero evidence for the current refresh.

Deployment revision numbers or `pod-template-hash` also do not replace `loadedRevision`, `activeRevision`, and behavioral checks.

### 8.3. Reconciling Serving Paths

~~~bash
kubectl get service orders -n config-confirmation-lab -o yaml
kubectl get endpointslices -n config-confirmation-lab -l kubernetes.io/service-name=orders -o yaml
~~~

Match endpoints whose `targetRef` is a Pod against UIDs in inventory. Never count endpoint addresses mechanically as process counts: there can be multiple slices, ports, or address families.

Also check live call paths through Services, DiscoveryClient, Spring Cloud LoadBalancer, or proxies. An endpoint removed from the list does not prove in-flight requests or stale caches are no longer using it.

### 8.4. Querying Specific Targets and Verifying Response Origin

The collector can call each Pod's internal status endpoint or receive confirmations from the application via a managed channel. Every approach must enforce authentication, timeouts, freshness, and mapping to process identity.

During manual diagnostics, you can open a path to a specific Pod:

~~~bash
kubectl port-forward -n config-confirmation-lab pod/orders-example-a 19090:9090
~~~

Substitute Pod name, port, and management path for your environment. Then use a management client configured with authentication to read the application's custom status interface.

Port-forwarding to a Pod targets that exact instance. It does not prove the network path from Configuration Watcher to the Pod works. Test the actual refresh path separately.

If the endpoint sits behind proxies or caches, prevent returning stale status snapshots. Verify Pod UID, process instance ID, and evidence generation timestamp in the response.

Actuator provides health and diagnostic tools, but requires controlling exposure and access permissions; never turn on full configuration display in place of a minimal status contract. [Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

## 9. Handling Membership Changes During Verification

### 9.1. Autoscaling and New Pods

HPA can alter replica counts while configuration is being applied. The verification mechanism must re-read desired state and inventory before concluding.

An evaluation loop might look like:

~~~text
Read target and inventory
    -> collect per-process status
    -> verify per-Pod conditions
    -> re-read target and inventory
    -> if new Pods or new runs appeared: add checks
    -> if target changed: evaluate against new change
    -> if criteria pass across observation window: conclude
~~~

This is an illustrative orchestration algorithm, not a built-in fleet-confirmation feature in Watcher.

You do not need to disable HPA by default for every change. You need a verification policy resilient to membership churn with clear deadlines.

### 9.2. Container Restarts

Suppose Pod B passed with `process-1`, then its container restarted into `process-2`. The Pod UID may stay identical, yet `process-1`'s confirmation no longer attests to `process-2`'s state.

Re-collect `loaded`, `active`, and `verified` for the new run. `restartCount` can aid detection, but should not serve as the sole run identifier in the application contract.

Similarly, never keep an indefinite `PASS` record in the aggregator after the corresponding Pod has been deleted.

### 9.3. Draining Old Pods

Depending on the goal, requests already started on old configuration may be allowed to finish. Document the transition rules explicitly:

- Can old Pods still receive new work?
- Which clients or connections still retain old configuration?
- When is draining considered finished?
- What are the deadline and completion evidence?

"All new replicas passed" and "no behavior still uses old configuration" are two distinct statements. Pick the right statement for the change type.

If a configuration fixes a security bug or miscalculation, continuing to use the old version on in-flight requests requires an intentional decision rather than applying the same policy blindly to every change.

### 9.4. Workers, Jobs, and Future Runs

Workers without HTTP endpoints still need an appropriate observation contract, such as reporting status to an aggregator or running a safe work check.

For running Jobs, determine which configuration was loaded and the impact of continuing execution. For CronJobs with no current Pods, you can confirm the template references the right source, while recognizing you cannot confirm behavior of a process that has not yet launched.

Reports should separate "verified running runtime" from "updated template for next run." If runtime evidence is required before closing, execute a controlled test run suited to the job.

## 10. Configuration Watcher Is a Change Transport, Not a Global Receipt

Configuration Watcher can locate instances via DiscoveryClient and send HTTP refreshes or use Spring Cloud Bus. Mounted file updates and Spring applying configuration are separate steps. [Configuration Watcher mechanics](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Observe these milestones:

~~~text
Watcher sees change
    -> resolves target set
    -> sends notification to each target
    -> application processes signal
    -> application loads right snapshot
    -> client applies it
    -> behavioral check succeeds
~~~

The count of sent refreshes, discovered targets, or HTTP 2xx responses does not replace per-process confirmation.

Causes of missing targets or missing evidence include:

| Checkpoint | Example issue |
| --- | --- |
| Source scope | Watcher does not monitor the target namespace or Secrets |
| App selection | Name, annotation, or label mismatch |
| Discovery | Filters, caches, or endpoint status miss targets |
| Management connectivity | Wrong port, NetworkPolicy, TLS, or authentication |
| Data source | File had not updated when refresh arrived |
| Application | Bean/client did not refresh or candidate was rejected |
| Verification | Post-apply check missing or lazy bean not yet initialized |

A Pod absent from Watcher's target list does not disappear from the scope requiring confirmation.

With volumes, refresh delay reduces the chance notifications arrive before files, yet a fixed delay is not a global synchronization barrier. Observe the version each application actually loaded.

If the refresh path does not fit the consuming object, switch to rollout or a supported client-replacement mechanism. Never raise refresh retries indefinitely instead of fixing root causes.

## 11. Tracking Progress and Handling Non-Converged Cases

### 11.1. Dashboards Must Show What Is Missing

An aggregate report should include:

| Metric | Interpretation |
| --- | --- |
| Desired capacity | Current desired capacity/replica count |
| Required members | Members requiring evidence within scope |
| Verified members | Current identities meeting all criteria |
| Missing members | Have not yet returned required evidence |
| Stale evidence | Only outdated evidence or from a prior run |
| Rejected/apply failed | Known failure to apply in application |
| Old serving/draining members | Old versions still needing handling per policy |
| Change age and deadline | Elapsed time compared against budget |

Never use a cumulative counter of successful refreshes as the number of converged replicas. One Pod can receive multiple events and increment the counter multiple times.

If emitting per-Pod metrics, watch cardinality and series lifecycles. The aggregator must reconcile against live inventory rather than counting series from dead Pods. Store detailed fields and errors in an appropriate store instead of stuffing everything into metric labels.

### 11.2. Defining Deadlines by Application Path

Budgeting model:

~~~text
T_confirm ≈ T_distribute
          + T_apply
          + T_initialize
          + T_verify
          + T_observe
          + T_margin
~~~

Phases can overlap. Use measurements from your environment to pick deadlines, freshness thresholds, and stability windows; never treat a fixed number of seconds as a law of Kubernetes.

When the deadline expires with replicas still lacking evidence, the change has not met criteria. Report clearly which Pod, run, and layer is blocked.

### 11.3. Distinguish "Not Yet Effective" from "Not Ready"

A Pod can reject `r42`, retain its `r41` client, and keep serving stably. The service may be Ready, yet the `r42` change has not succeeded.

Conversely, all clients may adopt `r42` while the new configuration spikes business errors. Technical effectiveness occurred, yet service quality failed; do not declare the operational change successful.

Separate two axes in reporting:

~~~text
Configuration application coverage
    +
Post-application service quality
~~~

### 11.4. Action by Root Cause

| Observation | Investigation direction |
| --- | --- |
| `loaded` still old | File distribution, namespace, API source, or import path |
| `loaded` new, `active` old | Bean/client lifecycle, candidate state, override sources |
| `active` new, `verified` missing | Check has not run, lazy object, or broken test path |
| `verified` belongs to old process | Restarts and evidence lifecycle management |
| Only Service test succeeded | Likely tested only a subset of targets |
| Newly spawned Pod not `PASS` | Add member and re-collect |
| All applied but errors increased | Evaluate config content and decide on recovery |
| Evidence mismatches inventory | Bad mapping, stale data, or untrustworthy collection path |

If choosing rollback, establish an explicit recovery target and re-confirm with the same principles. A successful undo command does not prove every client returned to the good version.

## 12. Hands-On Practice and Conclusion Template

### 12.1. Execute in a Test Environment

Prepare three `orders` replicas, the inventory simulator, an apply mechanism, and an observability interface matching this lesson's contract.

1. Record inventory by UID and process instance ID while still running `r41`.
2. Set target `runtime-r42` with a check capable of distinguishing timeouts.
3. Publish configuration via the chosen mechanism.
4. Collect `loaded`, `active`, and `verified` per process.
5. Intentionally stage a case where the file arrives without swapping the client.
6. Test restarting one container or adding a replica within permitted scope.
7. Re-read inventory, discard stale evidence, and verify the new member.
8. Conclude only when both effectiveness and service quality criteria pass.

This is a guided scenario, not a test run already executed on a specific cluster.

### 12.2. Cases the Verification System Must Catch

| Scenario | Expected result |
| --- | --- |
| Three Pods, only two have valid confirmations | `PENDING` or `FAILED` depending on deadline |
| Three responses came from the exact same Pod | Do not count as three replicas |
| New Pod reuses name of deleted Pod | Do not reuse `PASS` from old UID |
| Container restarts inside same Pod | Require evidence from new process |
| `r42` marker present while client still uses `r41` timeout | Fails active/behavior criteria |
| HPA scales from three to four | Check new member and new capacity |
| All Ready but zero config checks run | Insufficient evidence |
| Endpoint returns cached response | Do not accept as fresh evidence |
| All Pods apply `r42` while errors spike | Fails operational quality criteria |
| Workload scaled to zero replicas | Do not auto-conclude runtime is verified |
| A newer change supersedes `r42` before completion | Mark old target `SUPERSEDED` per policy |

### 12.3. Completion Statement Template

A verifiable statement must include:

~~~text
Scope: Deployment orders in namespace config-confirmation-lab
Content target: runtime-r42
Change ID: orders-change-042
Evaluation timestamp: timestamp recorded by aggregator
Members: reconciled list of live UIDs and current runs
Evidence: loaded, active, and verified passed for all mandatory members
Capacity: meets target desired state
Old versions: no longer serving outside accepted transition rules
Quality: checks and operational metrics within observation window passed
Result: SUCCEEDED within the scope and evaluation timestamp above
~~~

These fields must be populated with real operational evidence. They are not a pre-run certification included with this lesson.

Trustworthy completion criteria connect desired state to each live process using the configuration and to real behavior. When a replica or an evidence layer is missing, the conclusion must accurately reflect what remains unknown.
