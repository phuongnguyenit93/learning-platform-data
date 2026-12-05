# Observing Logs, Events, and Rollout Status

## 1. Three Sources of Evidence Answering Three Different Questions

In the **Local Development** chapter of the **SPRING_CLOUD_KUBERNETES** module, observability helps determine whether an issue lives in the JVM, in Kubernetes, or in the integration layer between them. When an application fails to read a ConfigMap, `DiscoveryClient` finds no instances, or a new release is not serving traffic yet, a single log line is rarely enough to draw a conclusion.

This lesson walks through a workflow applicable to kind, minikube, or an equivalent development cluster: identify the right workload, inspect status, gather events and logs, and re-verify both the rollout and application behavior.

| Source | Primary question | Example evidence |
| --- | --- | --- |
| Container logs | What did the process do and what error did it encounter? | Spring failed to create a bean, client received HTTP 403, request failed |
| Kubernetes Events | What did Kubernetes components observe or do? | Unable to schedule Pod, image pull failed, probe failed |
| Resource and rollout status | How far has actual state progressed toward desired state? | New ReplicaSet lacks available Pods, rollout not yet complete |

A refresh message inside Spring is an application event; it does not automatically become a Kubernetes Event. Likewise, Kubernetes can report a running container without knowing that the application is using stale or wrong configuration values.

~~~mermaid
flowchart TD
    S["Symptom: new release not serving"] --> D["Identify context, Deployment, and revision"]
    D --> R["Read Deployment → ReplicaSet → Pod"]
    R --> E["Read Events of related resources"]
    R --> L["Read logs for exact Pod, container, and run"]
    E --> T["Build timeline and test hypothesis"]
    L --> T
    T --> V["Fix root cause and confirm rollout + behavior"]
~~~

The goal is not to collect as much data as possible. The goal is to link **which change → which object → which symptom → which evidence**.

## 2. Preparing the Observation Scope

### 2.1. Contract of the Practice Workload

The commands below use a Spring application deployed in a lab cluster with these values:

| Information | Illustrative value |
| --- | --- |
| Namespace | `sck-lab` |
| Deployment | `sck-demo` |
| Pod label | `app=sck-demo` |
| Application container | `app` |
| HTTP port | 8080, named `http` |
| Readiness endpoint | `/actuator/health/readiness` |
| Service, if created | `sck-demo` |

You can use your own application; substitute values matching your actual manifest. Specific business Java code is not required to learn how to observe workloads.

The fault-injection exercise near the end of this lesson requires the application to have Spring Boot Actuator with health probes enabled and running on port 8080:

~~~properties
management.endpoints.web.exposure.include=health,info
management.endpoint.health.probes.enabled=true
~~~

The path `/__lab_readiness_missing__` must be unhandled by the application and return HTTP 404. The cluster needs enough resources for two steady-state Pods plus one surge Pod during a rolling update. Run the fault-injection exercise only on a dedicated lab workload.

### 2.2. Setting Variables and Confirming the Right Cluster

The examples use PowerShell:

~~~powershell
$KubeContext = 'kind-sck-local'
$LabNamespace = 'sck-lab'
$DeploymentName = 'sck-demo'
$Selector = 'app=sck-demo'
$ContainerName = 'app'
~~~

If using minikube, replace `$KubeContext` with your profile's context name, such as `sck-local`. When opening a new terminal, set these variables again.

Verify:

~~~powershell
kubectl config get-contexts
kubectl --context $KubeContext -n $LabNamespace get deployment $DeploymentName
kubectl --context $KubeContext -n $LabNamespace get pods -l $Selector -o wide --show-labels
(Get-Date).ToUniversalTime().ToString('o')
~~~

Record the start time in UTC to correlate with log timestamps. Context and namespace should appear in your investigation notes; a "Pod not found" error can simply mean looking at the wrong cluster.

### 2.3. Separating Observer Permissions from Application Permissions

Check relevant permissions for the identity running `kubectl`:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace auth can-i get deployments.apps
kubectl --context $KubeContext -n $LabNamespace auth can-i list pods
kubectl --context $KubeContext -n $LabNamespace auth can-i get pods --subresource=log
kubectl --context $KubeContext -n $LabNamespace auth can-i list events
~~~

Reading logs requires permission on the `pods/log` subresource. Watching resources can additionally require `watch`; viewing events also depends on the event API used by the client.

These permissions belong to the human observer. The application's permissions to read ConfigMaps, Secrets, Services, or EndpointSlices belong to the Pod's ServiceAccount and must be checked separately. Do not grant cluster admin privileges to the application just to make diagnostics easier.

## 3. Capturing State Before Changing the System

### 3.1. Walking Down from Deployment to the Exact Pod

Start with a high-level snapshot:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace get deployment $DeploymentName -o wide
kubectl --context $KubeContext -n $LabNamespace get replicasets -l $Selector -o wide
kubectl --context $KubeContext -n $LabNamespace get pods -l $Selector -o wide
kubectl --context $KubeContext -n $LabNamespace describe deployment $DeploymentName
~~~

A Deployment manages ReplicaSets; a ReplicaSet manages Pods. During a rolling update, Pods from both the old and new revisions can exist concurrently. Application labels typically match both sets, whereas `pod-template-hash` distinguishes templates.

From the Pod list, pick the exact Pod to investigate:

~~~powershell
$PodName = 'sck-demo-<replicaset-hash>-<pod-suffix>'
kubectl --context $KubeContext -n $LabNamespace get pod $PodName -o jsonpath='{.spec.containers[*].name}'
kubectl --context $KubeContext -n $LabNamespace describe pod $PodName
~~~

Replace the placeholder string with the real name. Do not blindly grab the first item in the list, as it may be a healthy old Pod.

Inspect identity and image details without dumping the entire manifest:

~~~powershell
$PodState = kubectl --context $KubeContext -n $LabNamespace get pod $PodName -o json | ConvertFrom-Json
$PodState.metadata | Select-Object name, uid, creationTimestamp
$PodState.metadata.ownerReferences | Select-Object kind, name, uid
$PodState.spec.containers | Select-Object name, image
$PodState.status.containerStatuses | Select-Object name, imageID, ready, restartCount
~~~

`image` is the desired configuration; `imageID` reveals the image identifier recorded by the runtime. Tags can be reused, so seeing the same tag alone does not prove two Pods are running identical contents.

### 3.2. Reading Container Status Instead of Just the STATUS Column

~~~powershell
$PodState.status.containerStatuses | Select-Object name, state, lastState, restartCount | ConvertTo-Json -Depth 8
~~~

| Signal | What can be concluded | What cannot yet be concluded |
| --- | --- | --- |
| Pod phase `Running` | Pod is bound to a node and has a container running or starting/restarting | Application is ready to serve traffic |
| `Ready=false` | Readiness conditions are not met | JVM is definitely dead |
| `CrashLoopBackOff` | A container is backing off between retries after repeated failures | What the root cause is |
| `restartCount` increasing | A container inside that Pod has restarted | This is a new rollout |
| `lastState.terminated.reason=OOMKilled` | Runtime recorded the previous termination as OOM-related | Simply increasing heap will fix it |
| `exitCode=137` | Process exited with that code | Definitely OOM without other evidence |

Kubernetes separates Pod phase, container state, and conditions; `kubectl`'s `STATUS` column is a convenience summary, not a single field replacing all of those details. See [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

Do not immediately restart or delete a Pod when an error appears. Doing so swaps out the object under investigation and can lose logs not yet shipped to centralized logging.

## 4. Reading Logs from the Right Source and Time Window

### 4.1. One Pod and One Container

~~~powershell
kubectl --context $KubeContext -n $LabNamespace logs $PodName -c $ContainerName --tail=200 --since=15m --timestamps=true
~~~

Specify the container explicitly when a Pod has sidecars. A healthy proxy container does not prove the JVM is healthy, and init container logs do not appear in the application container's logs.

Stream continuously:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace logs $PodName -c $ContainerName --follow --tail=100 --timestamps=true
~~~

Stop with `Ctrl+C`. This stops the terminal's log stream, not the application.

If the container just restarted:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace logs $PodName -c $ContainerName --previous --tail=200 --timestamps=true
~~~

`--previous` reads logs from the previously terminated container instance in the **same Pod**, if still retained. It does not search logs from deleted Pods of an older revision. If no previous instance existed or logs were purged, the returned error is itself a fact to note.

### 4.2. Multiple Replicas and Multiple Revisions

~~~powershell
kubectl --context $KubeContext -n $LabNamespace logs -l $Selector -c $ContainerName --since=10m --tail=200 --timestamps=true --prefix=true --max-log-requests=10
~~~

Prefixing identifies the Pod/container on every line. Specify `--tail` explicitly because selector queries have a different default line limit than single-Pod queries.

To follow Pods matched at the moment the command starts:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace logs -l $Selector -c $ContainerName --follow --tail=100 --timestamps=true --prefix=true --max-log-requests=10
~~~

Do not assume a single `--follow` session automatically attaches to every new Pod spawned throughout a rollout. Recheck the Pod list and rerun the command as targets change. Merged output from multiple streams is also not a globally ordered timeline.

Log flags and behavior are documented at [kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/).

### 4.3. Init Containers, Sidecars, and Log Gaps

List init containers if any exist:

~~~powershell
$PodState.spec.initContainers | Select-Object name, image
$PodState.status.initContainerStatuses | ConvertTo-Json -Depth 8
~~~

Then pass the exact name to `kubectl logs <pod-name> -c <init-container-name>`, along with the context and namespace as before.

Having no application logs can be an accurate observation: the image hasn't been pulled, a volume hasn't mounted, or an init container hasn't finished yet, so the JVM hasn't started. In that case, pivot to status and events before tweaking logging configuration.

Standard container logs go through stdout/stderr. Log files written internally inside the container do not automatically appear in `kubectl logs`. Local node logs are also subject to rotation and Pod/node lifecycles; if you need durable storage or long-term history, use an appropriate log aggregation system. See [Kubernetes Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/).

## 5. Reading Events to Know What Kubernetes Is Doing

### 5.1. Inspecting the Namespace Then Narrowing Down

~~~powershell
kubectl --context $KubeContext -n $LabNamespace get events --sort-by=.metadata.creationTimestamp
kubectl --context $KubeContext -n $LabNamespace events --types=Warning
kubectl --context $KubeContext -n $LabNamespace events --for "pod/$PodName"
~~~

To watch while reproducing:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace events --for "pod/$PodName" --watch
~~~

If your `kubectl` version lacks the `events` subcommand, use `get events` and `describe`. Verify your client's options with `kubectl events --help`.

Filtering by Deployment only shows events attached directly to that Deployment; it does not recursively collect every ReplicaSet and Pod event. That is why you follow the ownership chain identified earlier. Refer to [kubectl events](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_events/).

When tying strictly to one Pod incarnation, filter by UID:

~~~powershell
$PodUid = $PodState.metadata.uid
kubectl --context $KubeContext -n $LabNamespace get events --field-selector "involvedObject.uid=$PodUid" --sort-by=.metadata.creationTimestamp
~~~

This command queries Event fields supported by `kubectl get events`. The UID distinguishes objects that were deleted and recreated with the same name.

### 5.2. Interpreting Reason Together with Message and Involved Object

| Common event reason | What to check |
| --- | --- |
| `FailedScheduling` | Requests, node capacity, taints, affinity, and scheduling constraints |
| `FailedCreate` on ReplicaSet | Quotas, policies, or permissions preventing Pod creation |
| `FailedMount` | Volumes, ConfigMap/Secret names, storage sources, and detailed message |
| `Failed` or `BackOff` for image pull | Image/tag, registry, auth, and connectivity from the node |
| `Unhealthy` | Probe type, URL, port, and probe failure message |
| `BackOff` on container restart | Last State and `--previous` logs |
| `ScalingReplicaSet` | Which ReplicaSet the controller is scaling |

The reason alone is not enough to identify an error. Two events with reason `BackOff` might refer to image pulling or container restarts depending on the message. An earlier `Warning` event may also have resolved by now; cross-check against current status.

`Normal` events are not useless. The schedule → pull → create → start sequence shows how far Kubernetes progressed before an application error occurred.

### 5.3. Events Are Not a Complete System Log

A single event record can aggregate multiple occurrences. Read the count, first/last timestamps, or series fields when provided by the API. Sorting by `metadata.creationTimestamp` only sorts record creation time and does not split repeated occurrences into separate lines.

Events are retained for a finite TTL configured by the cluster. An absence of events does not prove an error never happened, and Events do not replace audit logs or business logs.

When assembling a timeline, distinguish three timestamps: when the app logged an entry, when a Kubernetes component observed an error, and when you fetched the data. With multi-Pod logs, preserve both timestamps and source identifiers instead of inferring chronological order from terminal line positions.

## 6. Understanding Rollout Status Before Declaring Success

### 6.1. Reading Counters and Conditions

~~~powershell
$DeploymentState = kubectl --context $KubeContext -n $LabNamespace get deployment $DeploymentName -o json | ConvertFrom-Json
$DeploymentState.metadata | Select-Object name, generation
$DeploymentState.spec | Select-Object replicas, minReadySeconds, progressDeadlineSeconds
$DeploymentState.status | Select-Object observedGeneration, replicas, updatedReplicas, readyReplicas, availableReplicas, unavailableReplicas
$DeploymentState.status.conditions | Format-Table type, status, reason, message -Wrap
~~~

| Field | How to read it |
| --- | --- |
| `spec.replicas` | Desired replica count |
| `status.updatedReplicas` | Replicas running the current Pod template |
| `status.readyReplicas` | Ready replicas, which may include the old revision |
| `status.availableReplicas` | Replicas meeting availability conditions, factoring in `minReadySeconds` |
| `metadata.generation` | Desired configuration generation of the Deployment |
| `status.observedGeneration` | Generation last observed by the controller when updating status |

If `observedGeneration` is still lower than `generation`, do not use stale status to draw conclusions about a change you just submitted. Revision, generation, and image tag are three distinct concepts; scaling replica counts can bump `generation` without creating a new Pod template revision.

A Deployment with `Available=True` may still be serving via old Pods while new Pods fail. `Progressing=True` must also be read alongside its `reason` to distinguish actively progressing from already completed.

Abbreviated condition example:

~~~text
TYPE          STATUS   REASON
Available     True     MinimumReplicasAvailable
Progressing   False    ProgressDeadlineExceeded
~~~

Interpretation: the workload still meets minimum availability, yet the rollout failed to progress within the deadline. You cannot conclude the new release rolled out successfully. See [Deployment Status and Conditions](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

### 6.2. Waiting on a Rollout with Explicit Timeouts

~~~powershell
kubectl --context $KubeContext -n $LabNamespace rollout status "deployment/$DeploymentName" --timeout=180s
$RolloutExitCode = $LASTEXITCODE
$RolloutExitCode
~~~

Check the exit code immediately after the command. If non-zero, return to `describe`, Pods, events, and logs; do not continue the workflow as if the rollout succeeded.

Distinguish:

| Limit | Used by | Meaning |
| --- | --- | --- |
| `--timeout=180s` | `kubectl` process | Client stops waiting after this duration if not complete yet |
| `spec.progressDeadlineSeconds` | Deployment controller | Time allowed without progress before marking rollout stalled |
| `spec.minReadySeconds` | Deployment controller | Duration a Pod must stay Ready before counting as available |

A client timeout does not cancel the rollout. Exceeding the progress deadline does not trigger an automatic rollback; the controller can keep reconciling and the rollout can recover once the underlying cause is fixed. The deadline tracks progress and should not be mistaken for a hard total-time limit on every rollout. See [Deployment API](https://kubernetes.io/docs/reference/kubernetes-api/apps/deployment-v1/).

### 6.3. Tying Results to the Exact Revision

~~~powershell
kubectl --context $KubeContext -n $LabNamespace rollout history "deployment/$DeploymentName"
~~~

Read the revision processed by the Deployment controller:

~~~powershell
$DeploymentState = kubectl --context $KubeContext -n $LabNamespace get deployment $DeploymentName -o json | ConvertFrom-Json
$DeploymentState.metadata.annotations.'deployment.kubernetes.io/revision'
~~~

If you need to watch a specific revision, such as revision 3:

~~~powershell
$Revision = 3
kubectl --context $KubeContext -n $LabNamespace rollout status "deployment/$DeploymentName" --revision=$Revision --timeout=180s
~~~

Replace 3 with the actual revision. By default, `rollout status` tracks the latest rollout and may switch to a newer revision if another change occurs. `--revision` detects when the revision you were tracking gets superseded. Refer to [kubectl rollout status](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_status/).

Right after a change, the revision annotation may lag slightly before updating. Cross-check `generation`, `observedGeneration`, and ReplicaSets instead of immediately reading an old annotation value and attributing it to the new rollout.

## 7. Observing Spring Cloud Kubernetes Integration Failures

### 7.1. Failure to Read ConfigMaps or Secrets

An illustrative evidence chain might be:

~~~text
Event: container was created and started running
App log: ConfigMap read request returned HTTP 403
App log: Spring context initialization failed
Pod: restartCount incremented
Deployment: updated replica not yet available
~~~

This is an illustrative scenario, not a verbatim log sequence across every version.

Check the identity and requested resources:

~~~powershell
$PodState.spec.serviceAccountName
kubectl --context $KubeContext -n $LabNamespace get rolebindings
~~~

If impersonation is permitted, check the permissions of the identified ServiceAccount:

~~~powershell
$ServiceAccountName = $PodState.spec.serviceAccountName
kubectl --context $KubeContext -n $LabNamespace auth can-i get configmaps --as="system:serviceaccount:$($LabNamespace):$($ServiceAccountName)"
kubectl --context $KubeContext -n $LabNamespace auth can-i list configmaps --as="system:serviceaccount:$($LabNamespace):$($ServiceAccountName)"
~~~

Match the verb to the failing request; `get` permission does not guarantee `list` or `watch`. If the observer lacks impersonation permission, an error from this command does not settle what permissions the app actually has. Check [Spring Cloud Kubernetes ServiceAccount permissions](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html).

Some configuration loading modes let the application continue with other sources if a ConfigMap fails to load. In that case, a successful rollout still does not prove Kubernetes configuration was used. Verify source name, namespace, fail-fast policy, and a non-sensitive configuration marker per [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

Do not dump Secrets, ServiceAccount tokens, or the entire `Environment` to prove configuration loaded. Instead, observe the presence of non-sensitive configuration markers intentionally exposed by the application.

### 7.2. DiscoveryClient Returns No Instances or Calls Fail

First establish whether the caller runs in the IDE or inside a Pod. Successfully reaching the API server does not prove the caller has a route to Pod IPs returned by discovery.

Check the Kubernetes layer:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace get service sck-demo
kubectl --context $KubeContext -n $LabNamespace get pods -l $Selector --show-labels
kubectl --context $KubeContext -n $LabNamespace get endpointslices -l kubernetes.io/service-name=sck-demo -o yaml
~~~

Inspect selectors, ports, backend addresses, and the `ready` condition inside the EndpointSlice; see [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Next inspect the namespace, service filters, resource read permissions, and endpoint mode `DiscoveryClient` uses. A client using `Endpoints` and one with `EndpointSlice` enabled have different API/RBAC requirements; see [DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

If Spring Cloud LoadBalancer reports no instances, treat it as a client-side symptom: verify discovery input data and service ID selection before swapping load-balancing algorithms. Do not conclude from load-balancer logs alone that the backend Deployment is broken.

### 7.3. Configuration Watcher Logs Activity, Yet Application Config Unchanged

Trace the sequence:

1. The targeted ConfigMap/Secret actually changed.
2. The watcher watches the right namespace and matches that source.
3. The watcher discovers the right instances to notify.
4. Refresh notifications reach every instance.
5. The application reloads the matching source and behavior changes as expected.

If a watcher is deployed, get its exact Deployment name and selector from its manifest and read logs using the multi-replica workflow in Section 4. Compare watcher log timestamps against the logs of **each** application instance.

Configuration Watcher's HTTP mode uses discovery to send refresh requests to matching instances. Source selection rules and configuration options must be checked against your exact version at [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Changing ConfigMap data normally does not change the Pod template, so a new Deployment revision is not necessarily created. A new `resourceVersion` only proves the Kubernetes object changed, not that beans received the updated configuration.

If the application gets configuration from container environment variables, editing the ConfigMap never updates a running process's environment. Containers must be recreated via an appropriate workflow; see [ConfigMap usage modes](https://kubernetes.io/docs/concepts/configuration/configmap/). Never treat an unchanged rollout as proof that a refresh succeeded.

## 8. Hands-On: Rollout Stuck While Healthy Pods Still Serve

This exercise induces a readiness failure to observe an easily overlooked scenario: the new JVM still starts, startup logs look fine, yet Kubernetes never marks the new Pod ready.

### 8.1. Establishing a Baseline on the Lab Workload

Before making changes, record the current replica count, strategy, deadline, and readiness setup. If the workload is reconciled by GitOps or another controller, run this exercise on a lab copy so changes are not overwritten mid-test.

Create `observation-policy-patch.yaml`:

~~~yaml
spec:
  replicas: 2
  minReadySeconds: 5
  progressDeadlineSeconds: 120
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~

Apply:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace patch deployment $DeploymentName --type=merge --patch-file=observation-policy-patch.yaml
kubectl --context $KubeContext -n $LabNamespace rollout status "deployment/$DeploymentName" --timeout=180s
~~~

Continue only when the baseline is healthy, two replicas are available, and readiness points to the right endpoint. If this step fails, troubleshoot the baseline first.

Record the revision with the healthy Pod template:

~~~powershell
$BaselineDeployment = kubectl --context $KubeContext -n $LabNamespace get deployment $DeploymentName -o json | ConvertFrom-Json
$HealthyRevision = [int]($BaselineDeployment.metadata.annotations.'deployment.kubernetes.io/revision')
$HealthyRevision
kubectl --context $KubeContext -n $LabNamespace rollout history "deployment/$DeploymentName" --revision=$HealthyRevision
~~~

This revision will be your recovery target. Ensure no other person or automation updates the Deployment during this exercise.

### 8.2. Opening Observation Windows

In the first terminal:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace get pods -l $Selector -w -o wide
~~~

In the second terminal:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace events --watch
~~~

Set the variables again in each terminal. Use a third terminal to apply changes and capture state snapshots. Streaming watch sessions do not replace final snapshots when drawing conclusions.

### 8.3. Pointing Readiness to a Nonexistent Path

Create `bad-readiness-patch.yaml`:

~~~yaml
spec:
  template:
    spec:
      containers:
        - name: app
          readinessProbe:
            httpGet:
              path: /__lab_readiness_missing__
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
~~~

In this lesson's baseline, readiness uses HTTP GET and the container is named `app`. If your workload uses a different probe setup, adapt a copy before applying the patch.

~~~powershell
kubectl --context $KubeContext -n $LabNamespace patch deployment $DeploymentName --type=strategic --patch-file=bad-readiness-patch.yaml
kubectl --context $KubeContext -n $LabNamespace rollout status "deployment/$DeploymentName" --timeout=30s
~~~

Strategic merge matches container entries by `name`, updating the `app` container while keeping others intact. Using a patch file also avoids JSON string-escaping issues across shells; see [kubectl patch](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_patch/).

The 30-second wait is solely for the client; it is not long enough to assume the controller's 120-second deadline has elapsed.

### 8.4. Correlating the Evidence Sources

Fetch the new state:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace get replicasets -l $Selector -o wide
kubectl --context $KubeContext -n $LabNamespace get pods -l $Selector -o wide
kubectl --context $KubeContext -n $LabNamespace describe deployment $DeploymentName
~~~

Pick the Pod from the new ReplicaSet, update `$PodName`, and read:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace describe pod $PodName
kubectl --context $KubeContext -n $LabNamespace logs $PodName -c $ContainerName --tail=100 --timestamps=true
kubectl --context $KubeContext -n $LabNamespace events --for "pod/$PodName"
~~~

Assuming no other baseline errors, you should see:

| Source | Expected evidence |
| --- | --- |
| Old Pods | Two Pods remain Ready |
| New Pod | Container runs, but readiness fails |
| Spring logs of new Pod | Application starts cleanly; not necessarily any stack trace |
| Events of new Pod | Readiness probe receives HTTP 404 |
| ReplicaSets | Both old and new groups present |
| Rollout | Waiting for new Pod to become available; incomplete |

With two desired replicas, `maxSurge=1`, and `maxUnavailable=0`, a snapshot may show three Pods: two old available Pods and one new unready Pod. Illustrative numbers:

~~~text
spec.replicas:             2
status.replicas:           3
status.updatedReplicas:    1
status.readyReplicas:      2
status.availableReplicas:  2
~~~

This is a point-in-time snapshot; not every run displays identical numbers every second. It demonstrates why "two Pods are still Ready" does not prove the new rollout finished.

Readiness failure alone does not cause kubelet to restart the container. As long as liveness and startup stay healthy, `restartCount` can remain unchanged. Startup/liveness failures have different consequences; see [probe types](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

After enough time passes without progress, inspect conditions again:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace rollout status "deployment/$DeploymentName" --timeout=180s
kubectl --context $KubeContext -n $LabNamespace describe deployment $DeploymentName
~~~

You can observe `Progressing=False` with reason `ProgressDeadlineExceeded` while `Available=True` persists thanks to the old Pods. Do not delete old Pods to "force" the new release to take traffic; fix the readiness probe.

### 8.5. Recovering and Confirming

After gathering evidence, restore the recorded Pod template:

~~~powershell
kubectl --context $KubeContext -n $LabNamespace rollout undo "deployment/$DeploymentName" --to-revision=$HealthyRevision
kubectl --context $KubeContext -n $LabNamespace rollout status "deployment/$DeploymentName" --timeout=180s
kubectl --context $KubeContext -n $LabNamespace get pods -l $Selector -o wide
~~~

`rollout undo` depends on retained revision history; see [kubectl rollout undo](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_undo/).

Undo restores the Pod template; it does not revert all Deployment fields and does not revert external ConfigMap/Secret contents. Replica counts, observation policies, or configuration data changed separately must be restored separately if needed. Do not assume the restored revision keeps the old revision number.

Verify readiness is accurate and test a business endpoint. If the Service was only serving old Pods earlier, checking HTTP success during a stalled rollout would miss the failure; after recovery, confirm both the running revision/template and behavior.

At the end of the exercise, stop the watch terminals with `Ctrl+C`, return the workload configuration to the documented baseline state, and remove the fault-inducing patches from regular apply workflows.

## 9. Writing Spring Logs Sufficient to Link Evidence

### 9.1. Logging Identity Information Deliberately

A useful diagnostic log line should convey:

- Application name and running build.
- Pod, namespace, or enough fields to link back to Kubernetes metadata.
- Subsystem involved: config, discovery, refresh, or business logic.
- Outcome and correlation ID when available.
- A diagnostic error message stripped of sensitive data.

Metadata can be passed into the Pod via the Downward API:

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
  - name: APP_BUILD
    value: "dev-002"
~~~

This snippet sits under a container in the manifest, not as a standalone resource. `APP_BUILD` must be set accurately by the build/deploy pipeline; a self-declared value does not replace an image digest.

Example Java class added to your Spring Boot application's package:

~~~java
package com.example.sckdemo;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class ObservationConfiguration {

    private static final Logger log =
        LoggerFactory.getLogger(ObservationConfiguration.class);

    @Bean
    ApplicationRunner logRuntimeIdentity(Environment environment) {
        return args -> log.info(
            "runtime_identity app={} build={} pod={} namespace={}",
            environment.getProperty("spring.application.name", "unknown"),
            environment.getProperty("APP_BUILD", "unknown"),
            environment.getProperty("POD_NAME", "local"),
            environment.getProperty("POD_NAMESPACE", "local")
        );
    }
}
~~~

This line helps link a JVM run to its workload. It does not prove Kubernetes configuration sources were read or that the application is ready to serve; those checks need separate evidence.

### 9.2. Enabling Scoped Log Levels

Starter configuration:

~~~properties
logging.level.root=INFO
logging.level.org.springframework.cloud.kubernetes=DEBUG
~~~

Enable DEBUG on the relevant package only while reproducing an issue. Verify logger names in your active version and revert to normal levels once evidence is collected. Adding logging configuration to the Pod template triggers a new rollout of its own; note that change in your timeline.

Spring Boot supports per-logger level configuration and enables console logging by default; see [Spring Boot Logging](https://docs.spring.io/spring-boot/reference/features/logging.html).

Do not turn on full HTTP client TRACE logging or dump request headers to hunt down a 403 error; that can leak tokens, cookies, or Secrets into logs. Usually method, resource, namespace, status code, and workload identity are plenty to begin permission checks.

## 10. Diagnostic Workflow for the Development Loop

### 10.1. Inspection Order When a New Release Is Not Serving

1. **Lock scope:** context, namespace, Deployment, timestamp, and most recent change.
2. **Lock target objects:** revision/template, ReplicaSet, Pod UID, container, and `imageID`.
3. **Read status:** scheduling, container state, `restartCount`, readiness, and Deployment conditions.
4. **Read events:** start with the failing object, expand up to ReplicaSet/Deployment as needed.
5. **Read logs:** current container; add `--previous` if the container restarted.
6. **Form a hypothesis:** which resource, request, or probe is failing.
7. **Make a targeted change:** fix one evidence-backed cause and record the timestamp.
8. **Verify:** rollout completes on the right revision, Pod is healthy, and business/integration behavior is correct.

If no Pod has been created yet, focus on the Deployment/ReplicaSet and events; do not keep running `logs` against a nonexistent Pod name. If the JVM has not started, image/volume/init-container events are far more informative than tuning Spring log levels.

### 10.2. Quick Triage Table

| Symptom | First evidence to check | Next step |
| --- | --- | --- |
| No new Pod created | Deployment conditions and ReplicaSet describe | Quotas, policies, controller status |
| Pod Pending | Pod describe and `FailedScheduling` | Requests, nodes, affinity/taints |
| Image fails to run | Waiting reason and pull events | Tag, registry, pull credentials, image loaded onto node |
| Container restarts | Last State and `--previous` logs | Startup errors, OOM, probes, or process exit |
| JVM running, Pod not Ready | Probe events and readiness config | Port, URL, endpoint security, and app state |
| Client receives 403 calling API | Logs showing verb/resource/namespace | ServiceAccount and corresponding permissions |
| Discovery returns empty | Caller logs and backend status | Service selector, namespace, filters, and API permissions |
| Refresh affects only one replica | Watcher logs and per-Pod logs | Instance list, connectivity, and config sources |
| Rollout reports success, values still wrong | Config markers and app behavior | Config sources, precedence, and update mechanics |
| Watch/logs yield no data | Command, selector, and observer permissions | Exact context, Pod/container, retained history |

If you suspect CPU or memory exhaustion, `kubectl top pods` is only useful when the cluster has an active metrics API. Lacking metrics does not diminish the value of Events, Last State, and manifest resource limits.

### 10.3. Investigation Summary Template

~~~text
Context / namespace:
Deployment / revision / generation:
Most recent change and UTC timestamp:
Pod name / UID / container:
Image / imageID:

Symptom:
Related events, count, and timestamps:
Current / previous container state:
Related logs, source, and timestamp:

Hypothesis:
Supporting evidence:
Missing evidence:
Change applied:

Confirmed rollout and revision result:
Health result:
Business / config / discovery / refresh behavior result:
Limits of conclusion:
~~~

This template lets others review your reasoning without reading your entire terminal scrollback. Attach only relevant log snippets stripped of sensitive data; if sharing manifest exports, also scrub inline environment variable values.

## 11. Completion Criteria

You have completed this lesson when you can perform the following on your lab workload:

- [ ] Point to the exact context, namespace, Deployment, and Pod to observe.
- [ ] Distinguish revision, ReplicaSet, Pod UID, and container incarnation.
- [ ] Read timestamped logs and identify sources across multiple replicas.
- [ ] Use `--previous` and explain cases where no prior logs exist.
- [ ] Locate events for a failing Pod and know when to inspect the ReplicaSet as well.
- [ ] Distinguish `Running`, `Ready`, `Available`, and a completed rollout.
- [ ] Explain how a client timeout differs from `progressDeadlineSeconds`.
- [ ] Reproduce a readiness failure, proving old Pods stay healthy while the new revision is not available.
- [ ] Restore a healthy Pod template and re-verify both rollout and application behavior.
- [ ] Separate workload RBAC errors from `kubectl` observer permission errors.
- [ ] Recognize that watcher logs or a successful rollout alone do not prove configuration refresh.
- [ ] Retain sufficient logs and evidence without exposing Secrets.

A solid conclusion reads: "The new revision starts the JVM but never becomes available because readiness receives HTTP 404; two old Pods continue serving. After restoring the probe path, the rollout completes and business endpoints work." That conclusion states the target object, root cause, evidence, and verification outcome clearly.
