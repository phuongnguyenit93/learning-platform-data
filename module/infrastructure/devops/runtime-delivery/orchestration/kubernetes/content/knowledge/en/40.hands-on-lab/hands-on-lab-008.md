# Performing Rolling Updates, Monitoring Rollouts, and Handling Faulty Releases

## 1. Objectives and Target Outcomes

Kubernetes Deployments manage Pods through ReplicaSets to drive workloads toward **desired state**. When the Pod template changes — typically the application image — a Deployment can perform a **RollingUpdate**: bringing up new-version Pods, waiting until they are eligible to serve, and gradually scaling down old-version Pods. However, rollouts can stall due to capacity shortages, bad images, readiness probes, configuration errors, or broken dependencies. When that happens, operators must interpret the signals, contain the blast radius, and return the workload to a safe version.

In this hands-on lab, you will:

1. Create a Deployment with **4 replicas** and a Service in an isolated namespace.
2. Configure `maxSurge: 1`, `maxUnavailable: 0`, readiness probes, and a deadline to detect stalled rollouts.
3. Deploy an initial NGINX image, observing ReplicaSets, Pods, EndpointSlices, and availability status.
4. Perform a successful image update using `kubectl set image`, watching the transition between old and new ReplicaSets.
5. Intentionally deploy a non-existent image tag, observing `ImagePullBackOff` or `ErrImagePull` and a blocked rollout.
6. Investigate root cause via `describe`, events, ReplicaSet details, and `rollout status`.
7. Use `kubectl rollout undo` to revert to the latest good template, verify the live result, and clean up the lab.

**Expected outcome:** beyond merely seeing `rollout status` report success, you will be able to explain why Pod counts fluctuate, how readiness gates when new Pods serve traffic, why rolling update settings do not auto-rollback, and how to verify recovery afterward.

This lab uses public NGINX images so you do not need to build a Java application first. For real Java/Spring Boot workloads, the same principles hold; simply substitute your application image, port, and health endpoints.

## 2. Scope, Prerequisites, and Lab Safety

**Run this only on a lab cluster or a namespace you are permitted to modify.** For example, create namespace `rollout-lab` and delete it at the end. Never run bad-image tests, rollbacks, or namespace deletions on a production cluster.

Minimum prerequisites:

| Requirement | How to verify | Meaning |
| --- | --- | --- |
| `kubectl` can reach API server | `kubectl version` and `kubectl cluster-info` | Client and server communicate cleanly. |
| Permission to create a namespace or assigned lab namespace | `kubectl auth can-i create namespaces` | Do not ask for `cluster-admin` if lacking rights. |
| Permission to manage Deployments/Services in lab namespace | `kubectl auth can-i create deployments.apps -n rollout-lab` | Write commands require matching RBAC. |
| Nodes can pull images from registry | Verify network/registry access per lab rules | If the baseline image cannot pull, lab faults and env faults blur together. |
| Headroom to run an extra Pod during rolling update | `kubectl get nodes -o wide`, real capacity | `maxSurge: 1` needs room for a new Pod before removing an old one. |
| Shell supporting sample commands | Bash, zsh, or equivalent shell | Commands use Unix-like shell syntax. |

Check context and cluster health **before any write operation**:

~~~bash
kubectl config current-context
kubectl version
kubectl cluster-info
kubectl get nodes -o wide
kubectl auth can-i create namespaces
~~~

If your kubeconfig holds multiple contexts, double-check the context and API endpoint against your approved lab environment. On managed clusters or pre-provisioned namespaces, skip namespace creation and replace `rollout-lab` throughout the lab with your assigned namespace.

**Key assumption:** the cluster allows running NGINX with the specified images. If Pod Security Admission or another admission policy rejects the manifest, adapt the image and `securityContext` to comply with organizational policy rather than disabling security policies to finish the lab.

### 2.1. Expected Resource Allocation

The Deployment sets `replicas: 4`, CPU request `50m`, and memory request `64Mi` per Pod.

| Stage | Max expected NGINX Pods in normal rollout | Total CPU requests | Total memory requests |
| --- | ---: | ---: | ---: |
| Steady state | 4 | 200m | 256Mi |
| With `maxSurge: 1` | 5 | 250m | 320Mi |

These cover **only the NGINX containers**, excluding `kube-system`, DaemonSets, node overhead, ResourceQuotas, or `Terminating` Pods. If the cluster lacks headroom for the fifth Pod, the rollout may stall in `Pending` even when images and probes are completely valid.

## 3. How Does RollingUpdate Work?

A Deployment creates a ReplicaSet per **Pod template** revision. When the template changes, the controller scales up the new ReplicaSet and scales down the old ReplicaSet according to its rollout strategy.

~~~mermaid
flowchart LR
    A["Deployment: desired 4"] --> B["ReplicaSet v1: old Pods"]
    A --> C["ReplicaSet v2: new Pods"]
    C --> D["Startup/readiness probes"]
    D -->|"Ready and minReadySeconds met"| E["Pod counted as Available"]
    E --> F["Controller scales down old replicas"]
    B --> G["Service Endpoints"]
    C --> G
~~~

Key fields:

| Field | Role in this lab | Boundary |
| --- | --- | --- |
| `replicas: 4` | Desires 4 copies in steady state. | HPA may mutate `spec.replicas` if configured; this lab does not use HPA. |
| `maxSurge: 1` | Allows creating up to 1 extra Pod above desired replicas during rollout. | Needs node capacity; terminating Pods may temporarily still consume resources. |
| `maxUnavailable: 0` | Prohibits intentionally reducing Available Pods below desired count via rollout strategy. | Does not guarantee zero downtime if a node dies, old Pods crash, or external dependencies fail. |
| `minReadySeconds: 5` | New Pods must stay continuously ready for at least 5 seconds before counting as Available. | Readiness must genuinely reflect ability to serve requests. |
| `progressDeadlineSeconds: 120` | If the Deployment makes no progress within the window, `Progressing` becomes `False` with reason `ProgressDeadlineExceeded`. | **Does not auto-rollback** or halt background reconciliation. |
| `revisionHistoryLimit: 5` | Retains older ReplicaSets to inspect history/rollback. | If a needed revision was pruned, you cannot `undo` back to it. |

Typical progression with 4 replicas:

1. Before upgrade: **4 v1 Pods** available.
2. Create **1 v2 Pod**; while v2 is not yet Ready, **4 v1 Pods** continue serving.
3. v2 Pod becomes Ready and satisfies `minReadySeconds`; controller scales down **1 v1 Pod**.
4. Repeat in waves until **4 v2 Pods** are available and the old ReplicaSet reaches 0.

Never assume you will observe exactly five Pods at every moment. Controllers, scheduler, kubelet, readiness checks, Pod termination, and events run asynchronously. Instantaneous Pod counts vary; track **desired / updated / ready / available**, plus failure reasons if progress stalls.

## 4. Creating the Initial Deployment and Service

### 4.1. Create an Isolated Namespace

~~~bash
kubectl create namespace rollout-lab
kubectl get namespace rollout-lab
kubectl -n rollout-lab auth can-i create deployments.apps
kubectl -n rollout-lab auth can-i create services
kubectl -n rollout-lab auth can-i patch deployments.apps
kubectl -n rollout-lab auth can-i get deployments.apps
~~~

If the namespace already exists, **do not delete or reuse it** unless you know who owns it. For a fresh lab, pick another namespace name and update all manifests and commands consistently. `auth can-i` returns `yes/no`; required write permissions must pass before proceeding.

### 4.2. Save the Manifest

Save the entire YAML below to **`rollout-demo.yaml` on your workstation**. This lab expects you to create the file locally rather than cloning a sample repo.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rollout-demo
  namespace: rollout-lab
  labels:
    app: rollout-demo
  annotations:
    kubernetes.io/change-cause: "baseline nginx:1.27.5-alpine"
spec:
  replicas: 4
  revisionHistoryLimit: 5
  minReadySeconds: 5
  progressDeadlineSeconds: 120
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: rollout-demo
  template:
    metadata:
      labels:
        app: rollout-demo
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: web
          image: nginx:1.27.5-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 80
              name: http
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            failureThreshold: 15
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: rollout-demo
  namespace: rollout-lab
  labels:
    app: rollout-demo
spec:
  type: ClusterIP
  selector:
    app: rollout-demo
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

**Manifest notes:**

- `Deployment.spec.selector.matchLabels` matches `spec.template.metadata.labels`, so the controller owns its Pods properly.
- `Service.spec.selector` selects Pods labeled `app: rollout-demo`, regardless of whether they belong to ReplicaSet v1 or v2. Readiness decides whether a Pod counts as an eligible Ready endpoint.
- `startupProbe` gives the container startup time; `readinessProbe` decides whether the Pod receives Service traffic; `livenessProbe` lets kubelet detect containers needing restart.
- `minReadySeconds` prevents newly started Pods from instantly counting as Available upon passing readiness once. In real Java apps, use a proper health path such as Spring Boot Actuator readiness and adequate warm-up time.
- `kubernetes.io/change-cause` is an annotation aiding rollout history readability; it is not required by the rollout algorithm.

The tags `nginx:1.27.5-alpine` and `nginx:1.28.0-alpine` are **lab examples**, not production recommendations. In environments with private registries, mirrors, or Docker Hub rate limits, replace them with **two verified, valid images/digests** and track them consistently. Never run images with known vulnerabilities in real applications simply to mirror a lab example.

### 4.3. Apply and Confirm Initial State

~~~bash
kubectl apply --dry-run=server -f rollout-demo.yaml
kubectl apply -f rollout-demo.yaml

kubectl -n rollout-lab rollout status \
  deployment/rollout-demo --timeout=180s

kubectl -n rollout-lab get deployments,replicasets,pods -o wide
kubectl -n rollout-lab get service rollout-demo
kubectl -n rollout-lab get endpointslices \
  -l kubernetes.io/service-name=rollout-demo
~~~

**Expected result:** Deployment shows `READY 4/4` and `AVAILABLE 4`; one active ReplicaSet manages four v1 Pods; Service exists and populates Ready endpoints.

Inspect key metrics:

~~~bash
kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='desired={.spec.replicas} updated={.status.updatedReplicas} ready={.status.readyReplicas} available={.status.availableReplicas}{"\n"}'

kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'

kubectl -n rollout-lab rollout history deployment/rollout-demo
~~~

If the initial rollout **has not completed**, do not proceed to injecting faults. Inspect Pods and events:

~~~bash
kubectl -n rollout-lab describe deployment rollout-demo
kubectl -n rollout-lab get pods -l app=rollout-demo -o wide
kubectl -n rollout-lab get events --sort-by=.lastTimestamp
~~~

Possible causes include unreachable registries, security policies blocking Pods, low quotas, or insufficient CPU/memory. Fix baseline environment issues before attempting upgrades.

## 5. Verifying the Service Path Before Rollout

Open a second terminal and run:

~~~bash
kubectl -n rollout-lab port-forward \
  service/rollout-demo 8080:80
~~~

From another terminal:

~~~bash
curl -fsS http://127.0.0.1:8080/
~~~

You should receive the default NGINX HTML page if the chosen Pod is healthy. Leave port-forward open to test during the upgrade; you may need to reconnect if the Pod backing the tunnel gets replaced.

**Test limitation:** `kubectl port-forward service/...` picks one backing Pod for a debug tunnel; **it does not test load balancing or real user traffic**. For production availability evaluation, test from an in-cluster client or Ingress/Gateway while monitoring error rates, latency, EndpointSlices, and retries across Pod replacements.

Record baseline:

| Metric | Initial expected value |
| --- | --- |
| Deployment desired | 4 |
| Deployment updated | 4 |
| Deployment available | 4 |
| Image | `nginx:1.27.5-alpine` (or your chosen v1) |
| Rollout revision | Typically revision 1 on initial creation |
| Service | ClusterIP with Ready Pod endpoints |
| HTTP | Returns NGINX welcome HTML via port-forward |

## 6. Performing a Successful Rolling Update

### 6.1. Open Monitoring Terminals

In a dedicated terminal, watch continuously (press `Ctrl+C` to stop):

~~~bash
kubectl -n rollout-lab get pods \
  -l app=rollout-demo -w
~~~

Or watch ReplicaSets:

~~~bash
kubectl -n rollout-lab get replicasets \
  -l app=rollout-demo -w
~~~

Also watch the Deployment:

~~~bash
kubectl -n rollout-lab get deployment rollout-demo -w
~~~

### 6.2. Release Valid Image v2

In your control terminal, record the release cause and update the `web` container image:

~~~bash
kubectl -n rollout-lab annotate deployment/rollout-demo \
  kubernetes.io/change-cause="release-v2 nginx:1.28.0-alpine" \
  --overwrite

kubectl -n rollout-lab set image deployment/rollout-demo \
  web=nginx:1.28.0-alpine

kubectl -n rollout-lab rollout status \
  deployment/rollout-demo --timeout=180s
~~~

If using an internal registry/image, substitute a valid pullable v2 tag. `annotate` modifies **Deployment metadata** and does not trigger a rollout; `set image` updates the **Pod template**, creating a new revision and ReplicaSet.

**Expected observations:**

1. ReplicaSet v2 appears and starts creating new Pods.
2. v2 Pods progress through Pending → ContainerCreating → Running; after passing startup/readiness, Pods become Ready and after `minReadySeconds` count as Available.
3. ReplicaSet v1 scales down while v2 scales up.
4. Deployment reaches `UPDATED 4` and `AVAILABLE 4`; `rollout status` exits cleanly.

Capture a post-rollout snapshot:

~~~bash
kubectl -n rollout-lab get deployment rollout-demo -o wide
kubectl -n rollout-lab get replicasets -l app=rollout-demo
kubectl -n rollout-lab get pods -l app=rollout-demo -o wide
kubectl -n rollout-lab rollout history deployment/rollout-demo
kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'
~~~

The image field must show the newly released v2. Seeing the same default NGINX HTML as v1 **is not an observation failure**: default welcome pages across versions may look identical. Use image tags/digests in Deployment/Pod/ReplicaSet specs and version info in real app logs or metrics to confirm the running version.

### 6.3. Inspect Deployment Conditions

~~~bash
kubectl -n rollout-lab describe deployment rollout-demo

kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" reason="}{.reason}{" message="}{.message}{"\n"}{end}'
~~~

Common conditions:

- `Available=True`: Deployment meets its availability threshold per strategy, not automatic proof all business functionality is healthy.
- `Progressing=True` with reason like `NewReplicaSetAvailable`: the new ReplicaSet is available or the rollout is making progress.
- `ReplicaFailure=True` when Pod creation fails: check events for details.

Never conclude a new Deployment succeeded just because **one** v2 Pod is Running. Completion requires matching updated/available replica counts, Ready Pods, and working real requests.

## 7. Intentionally Injecting a Faulty Release to Observe Behavior

This is a **lab-only fault injection** step. Assume the Deployment is healthy on v2.

### 7.1. Switch to a Non-Existent Image Tag

~~~bash
kubectl -n rollout-lab annotate deployment/rollout-demo \
  kubernetes.io/change-cause="fault-injection invalid-image" \
  --overwrite

kubectl -n rollout-lab set image deployment/rollout-demo \
  web=nginx:rollout-lab-image-does-not-exist-9999

kubectl -n rollout-lab rollout status \
  deployment/rollout-demo --timeout=180s
~~~

The tag `nginx:rollout-lab-image-does-not-exist-9999` is chosen to simulate a missing image; the absence of a valid image at this tag is a **premise of the experiment**. If your environment uses a special registry mirror, pick a tag guaranteed not to exist in your test registry.

**Expected result:** `set image` succeeds because the API server accepted the updated Pod template. However, kubelet fails to pull the image, leaving new Pods in `ErrImagePull` and then `ImagePullBackOff`. Because `maxUnavailable: 0`, the Deployment keeps the 4 older v2 Pods available while the v3 Pods fail to become Ready. Ultimately the rollout stalls; `kubectl rollout status` either reports `ProgressDeadlineExceeded` once the deadline expires or exits via command timeout.

**Critical takeaway:** API acceptance of a Deployment **does not mean** the image exists or Pods can run. `progressDeadlineSeconds` only flags a stalled rollout—it **does not auto-rollback**. Four older Pods may keep serving, yet never claim guaranteed zero downtime: nodes, workloads, routing, or external dependencies can still fail independently.

### 7.2. Investigate Like an On-Call Engineer

Follow this sequence, starting with read-only checks:

~~~bash
kubectl -n rollout-lab get deployment rollout-demo -o wide

kubectl -n rollout-lab get replicasets \
  -l app=rollout-demo -o wide

kubectl -n rollout-lab get pods \
  -l app=rollout-demo -o wide

kubectl -n rollout-lab describe deployment rollout-demo

kubectl -n rollout-lab get events --sort-by=.lastTimestamp
~~~

Select one failing new Pod (substitute real name):

~~~bash
kubectl -n rollout-lab describe pod <failing-pod-name>
~~~

Note: when an image **has not been pulled**, the container has never started, so `kubectl logs` yields no useful app logs. `describe pod` and kubelet events carry the actionable evidence, such as `Failed to pull image` or `manifest unknown`.

Inspect conditions and generation:

~~~bash
kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='generation={.metadata.generation} observed={.status.observedGeneration} updated={.status.updatedReplicas} available={.status.availableReplicas}{"\n"}'

kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" reason="}{.reason}{"\n"}{end}'
~~~

If `metadata.generation` exceeds `status.observedGeneration`, the Deployment controller has not finished processing the latest spec yet; wait before blaming the image. `Progressing=False` with `ProgressDeadlineExceeded` means the rollout failed to progress within the configured window—**it does not mean Kubernetes reverted to the old version**.

### 7.3. Failure Differentiation Matrix

| Symptom | Likely layer | Evidence to look for | Remediation path |
| --- | --- | --- | --- |
| `ErrImagePull` / `ImagePullBackOff` | Image registry, tag/digest, auth, or network | Pod events and image reference | Restore valid image, registry credentials, or connectivity as needed. |
| `Pending`, `FailedScheduling` | Insufficient CPU/memory, taints, affinity, quota | `describe pod`, scheduler events, node capacity | Add capacity or adjust requests/constraints appropriately. |
| Container Running yet `0/1 Ready` | Readiness/startup, port, health path, dependency | Pod conditions/probe events/logs | Fix probe or app; never blindly remove probes. |
| `CrashLoopBackOff` | App crash, config/Secret/runtime error | `kubectl logs --previous`, exit code, events | Investigate crash and new version's config. |
| `ProgressDeadlineExceeded` | Rollout stalled without progress | Deployment conditions and Pod/ReplicaSet events | Identify **root cause**, choose fix-forward vs. rollback. |
| v2/v3 Pods Ready yet real HTTP errors | Application, Service selector, Ingress, dependency | EndpointSlice, request tests, 5xx/latency | Halt rollout; check routing and SLOs. |

**Never try to "fix" this by manually deleting all old Pods.** Under `maxUnavailable: 0`, those older Pods are what maintain availability while the new release is unready. Deleting them causes unnecessary outages.

## 8. Rolling Back to the Latest Good Version

After capturing logs/events and confirming v3 failed due to a bad tag, execute:

~~~bash
kubectl -n rollout-lab rollout history \
  deployment/rollout-demo

kubectl -n rollout-lab rollout undo \
  deployment/rollout-demo

kubectl -n rollout-lab rollout status \
  deployment/rollout-demo --timeout=180s
~~~

Following our sequence:

- **Initial revision**: v1 image.
- **Next successful revision**: v2 image.
- **Faulty revision**: non-existent v3 image.
- `rollout undo` reverts to the **previous revision's Pod template** (v2 here), and Kubernetes records a new revision number for the rollback action.

Verify with evidence rather than trusting the `rolled back` message alone:

~~~bash
kubectl -n rollout-lab get deployment rollout-demo -o wide

kubectl -n rollout-lab get deployment rollout-demo \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'

kubectl -n rollout-lab get replicasets \
  -l app=rollout-demo

kubectl -n rollout-lab get pods \
  -l app=rollout-demo -o wide

kubectl -n rollout-lab rollout history deployment/rollout-demo

kubectl -n rollout-lab get endpointslices \
  -l kubernetes.io/service-name=rollout-demo
~~~

Expect the image to be `nginx:1.28.0-alpine` (or your chosen valid v2). Once stabilized, the Deployment shows `READY 4/4` and `AVAILABLE 4`, with zero desired Pods remaining on the broken image's ReplicaSet.

**If multiple revisions existed prior to the fault**, never assume `undo` automatically targets the release you want. Inspect `rollout history` and release manifests/tags first. You can run `kubectl rollout undo deployment/rollout-demo --to-revision=<revision-number>` when history retains that revision and you verified it is safe.

### 8.1. When to Fix-Forward Instead of Rolling Back?

| Scenario | Typical sound choice | Consideration |
| --- | --- | --- |
| Image tag typo when valid digest is known | Patch to valid digest or undo. | Maintain auditable history and verify new Pods. |
| ConfigMap/Secret causes new Pods to crash | Restore config or roll back Pod template per runbook. | Deployment rollback does not revert ConfigMaps/Secrets edited outside the Pod template. |
| Readiness endpoint changed in new version | Align probe with new API or roll back. | Never disable readiness just to turn Pods green if unready to serve. |
| Schema migration ran and broke backward compatibility | Requires planned release strategy, possibly fix-forward. | `rollout undo` **does not revert database schemas or data**. |
| GitOps still points to broken v3 | Fix/revert revision in Git and let controller sync. | Manual rollbacks can be overwritten on the next GitOps reconcile. |

**Rule:** a rollback must return the workload to a state **safe and compatible with current data, config, Services, and dependencies**—not merely swap back an image label.

## 9. Extension Experiment: Readiness Failure Instead of Image Pull Error

To see why a `Running` Pod is not automatically `Available`, try this **once v2 is healthy after rollback**. No new image is needed: simply patch the NGINX container's readiness probe to a path returning HTTP 404.

~~~bash
kubectl -n rollout-lab annotate deployment/rollout-demo \
  kubernetes.io/change-cause="fault-injection readiness-404" \
  --overwrite

kubectl -n rollout-lab patch deployment rollout-demo \
  --type=strategic \
  -p '{"spec":{"template":{"spec":{"containers":[{"name":"web","readinessProbe":{"httpGet":{"path":"/not-found-lab","port":"http"},"periodSeconds":3,"failureThreshold":2}}]}}}}'

kubectl -n rollout-lab rollout status \
  deployment/rollout-demo --timeout=180s
~~~

**Expected:** the image pulls cleanly and the NGINX container runs, yet the readiness probe gets 404 so new Pods stay unready. The new ReplicaSet never meets its availability target and the rollout stalls. This illustrates why checking `status.phase=Running` alone is insufficient.

Investigate:

~~~bash
kubectl -n rollout-lab get pods -l app=rollout-demo
kubectl -n rollout-lab describe deployment rollout-demo
kubectl -n rollout-lab get events --sort-by=.lastTimestamp
~~~

Pick one Pod from the faulty readiness revision and run `describe pod` to observe `Readiness probe failed`. End the experiment with:

~~~bash
kubectl -n rollout-lab rollout undo deployment/rollout-demo
kubectl -n rollout-lab rollout status \
  deployment/rollout-demo --timeout=180s
~~~

**Never** apply a broken probe path via `kubectl patch` in other environments. If shared configuration or Service selectors were also altered, rolling back the image/Pod template alone may be insufficient; verify the exact root cause.

## 10. Applying This to Spring Boot or Real Java Services

For Java applications, the rolling update lifecycle is similar, with added factors like longer startup, JIT warm-up, connection pools, and dependencies such as databases or message brokers. Real-world Deployments should consider:

- **Startup probe:** prevents liveness from killing the container prematurely during JVM startup.
- **Readiness probe:** returns Ready only when the instance can serve requests; avoid overly broad checks where a brief dependency hiccup ejects all instances from the Service simultaneously.
- **Liveness probe:** detects an unrecoverable app process; avoid abusing liveness as an external dependency check.
- **`minReadySeconds`:** reduces the chance of marking a Pod Available prematurely right after opening its HTTP port.
- **SIGTERM / graceful shutdown:** stop accepting new requests, finish in-flight work, and close connections cleanly; align `terminationGracePeriodSeconds` with proxy/Ingress draining and real request durations.
- **Resource requests/limits:** size for JVM heap, non-heap, native memory, sidecars, and surge capacity to avoid OOMKilled mid-rollout.
- **Schema compatibility:** if migrations ran, confirm the old version stays compatible before running `undo`. Rolling updates run old and new versions side by side.
- **PDB and disruptions:** PodDisruptionBudgets govern certain voluntary evictions via the Eviction API; they do **not** replace `maxUnavailable` in Deployment rolling updates.

Example probes when a Spring Boot app properly enables Actuator readiness/liveness endpoints:

~~~yaml
startupProbe:
  httpGet:
    path: /actuator/health/liveness
    port: http
  periodSeconds: 5
  failureThreshold: 24
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: http
  periodSeconds: 5
  failureThreshold: 2
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: http
  periodSeconds: 10
  failureThreshold: 3
~~~

These URLs depend on **Spring Boot Actuator and its exposure/probe configuration**. Never copy them verbatim without verifying ports, HTTP statuses, endpoint security, and health indicator logic.

## 11. Rollout Checklist in CI/CD Pipelines

A sound deployment pipeline proceeds in stages:

~~~mermaid
flowchart TD
    A["Build/test and pin image digest"] --> B["Validate manifests + deploy permissions"]
    B --> C["Server dry-run / diff"]
    C --> D["Apply new release"]
    D --> E["Monitor rollout and metrics"]
    E --> F{"Pods Ready, Available, and smoke tests pass?"}
    F -->|"Pass"| G["Record release: commit, digest, revision"]
    F -->|"Fail"| H["Collect events/logs + identify root cause"]
    H --> I{"Rollback safe and compatible?"}
    I -->|"Yes"| J["Undo or revert source revision"]
    I -->|"No"| K["Halt and fix-forward per runbook"]
~~~

Core verification gates:

| Stage | Evidence |
| --- | --- |
| Pre-rollout | Right context/namespace, least-privilege RBAC, image/digest available, surge headroom. |
| Apply | API accepts manifest, new revision created, no admission errors. |
| Mid-rollout | Old/new ReplicaSets transition properly, v2 Pods Ready, no persistent error events. |
| Completion | `updatedReplicas=4`, `availableReplicas=4`, `rollout status` exits 0, smoke tests/metrics pass. |
| On failure | Job/pipeline halts, saves events/conditions/logs, chooses fix-forward vs. rollback. |
| Post-recovery | Image/config on safe revision, real requests succeed, GitOps/source of truth synced. |

**Note:** `kubectl apply` or `kubectl set image` returning exit code 0 only means the API **accepted the change**, not that the rollout succeeded. `kubectl rollout status` waits on Deployment conditions, yet you still need smoke tests, HTTP error checks, latency monitoring, and business data validation.

## 12. Quick On-Call Troubleshooting Table

| Symptom | First command to run | Question to answer |
| --- | --- | --- |
| Rollout stuck, new Pods Pending | `kubectl describe pod` | Missing capacity, quota, or placement constraint? |
| New Pods fail to pull image | `kubectl describe pod`, events | Bad tag/digest, registry, credentials, or network? |
| Pods Running yet not Ready | `kubectl describe pod`, `kubectl logs` | Misconfigured probe or unhealthy app/dependency? |
| Deployment `Progressing=False` | `kubectl describe deployment` | What root error prevents controller progress? |
| Old ReplicaSet still holds Pods | `kubectl get rs` and `get pods` | Is the controller protecting availability per `maxUnavailable`? |
| Service has no Ready endpoints | `kubectl get endpointslices` | Broken selector, readiness, or Pod networking? |
| Faulty release returns after undo | Inspect GitOps revision and audit | Is another controller/pipeline syncing the bad revision? |
| App still broken after undo | App logs, ConfigMap/Secret, DB schema | Is the rolled-back template incompatible with remaining dependencies? |

During production incidents, always record **timestamps, deployment revision, image digest, replica counts, and events** before mutating state. Avoid reflexive `kubectl delete pod --all` or scaling replicas to 0, which can destroy availability of the remaining healthy version.

## 13. Post-Lab Self-Check Questions

1. With `replicas=4`, `maxSurge=1`, and `maxUnavailable=0`, why can a Deployment create a fifth Pod during an update?
2. If a new Pod is `Running` yet readiness returns 404, can the Deployment count it as `Available`? Why or why not?
3. When image tag v3 does not exist, why does `kubectl set image` still return success?
4. Does `ProgressDeadlineExceeded` trigger an automatic rollback? How do you verify the revision actually returned to a healthy image?
5. Why can downtime still happen even with `maxUnavailable=0`?
6. If the Deployment looks healthy after rollback yet the Java app fails with schema errors, what components outside the Deployment need checking?
7. How do symptoms differ when the cluster lacks surge capacity vs. when an image pull fails?
8. When GitOps manages a Deployment, why is `kubectl rollout undo` alone insufficient for durable recovery?

**Brief answer hints:** (1) The surge Pod maintains available replicas while introducing the new version; (2) no, readiness and `minReadySeconds` govern availability; (3) the API only stores the Pod template while kubelet pulls the image later; (4) no, you must undo/revert and verify image/revision/status; (5) node/app/network failures and Pod termination happen independently of rollout math; (6) schemas, migrations, Secrets/ConfigMaps, and dependencies; (7) `FailedScheduling/Pending` vs. `ErrImagePull/ImagePullBackOff`; (8) GitOps will re-apply the revision from Git unless the source repo is reverted.

## 14. Environment Cleanup and Lab Acceptance

Delete the namespace only when **certain you created it specifically for this lab and it contains no one else's resources**:

~~~bash
kubectl get namespace rollout-lab
kubectl -n rollout-lab get all
kubectl delete namespace rollout-lab
~~~

If using a shared/provided namespace, **do not delete the namespace**; delete only your lab's Deployment and Service per approved procedures:

~~~bash
kubectl -n rollout-lab delete deployment rollout-demo
kubectl -n rollout-lab delete service rollout-demo
~~~

`delete` commands are destructive write operations; verify context and namespace before running them. Close any port-forward terminal with `Ctrl+C`.

The lab meets acceptance criteria when you have evidence for all items below:

- [ ] Initial Deployment reached `4/4` Ready and Service had matching endpoints.
- [ ] Observed the new ReplicaSet scale up while the old ReplicaSet scaled down during v1 → v2.
- [ ] Inspected desired/updated/available counts, events, and Deployment conditions.
- [ ] Reproduced an image pull failure on a new Pod and distinguished it from `Pending` or readiness failures.
- [ ] Observed `rollout status` failing and confirmed `progressDeadlineSeconds` does not auto-rollback.
- [ ] Ran `rollout undo`, verified the v2 image returned, Pods became available, Service served traffic, and rollout history made sense.
- [ ] If completing the extension, reproduced a 404 readiness failure and recovered via rollback.
- [ ] Articulated rolling update limits: capacity, dependencies, schema migrations, GitOps, and external impacts.
- [ ] Cleaned up safely without deleting resources outside the lab scope.

**Remember:** a rolling update is not a one-shot image swap, but a coordination loop across Deployment, ReplicaSet, Pod readiness, and Service. Always **monitor progression, pinpoint root causes when rollouts stall, protect the healthy old version, and roll back only when compatibility is confirmed**. Success is confirmed by **available replicas and working real application traffic**, not merely API acceptance of a manifest.
