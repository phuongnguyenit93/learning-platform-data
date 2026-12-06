# Updating a Version and Practicing Rollback When Checks Fail

## Exercise Objectives

In this hands-on exercise, you will deploy a web application to Kubernetes, update its image to a new version, intentionally cause the readiness check to fail, and then roll the workload back to the stable version. You will observe Deployment, ReplicaSet, Pod, Service, and Events to understand how Kubernetes handles an unsatisfactory rollout.

After this exercise, you will be able to:

- Create a Deployment and Service in a dedicated namespace.
- Verify the running version and inspect Service endpoints.
- Update the Pod template to produce a new Deployment revision.
- Recognize Pods that are Running yet not Ready and understand the impact on rollout.
- Read Events, Deployment conditions, and ReplicaSets to identify root causes.
- Use **kubectl rollout undo** to return to a prior revision.
- Verify the old version is serving again and understand rollback limitations.

The lab uses NGINX as the sample application. The new version configures a readiness probe targeting a nonexistent path to simulate a post-update check failure. This is an intentional lab fault; never use this broken probe configuration in real environments.

Specific image tags make the lab easier to follow. For production releases, use verified image digests to pin artifact contents.

## 1. Preparing a Safe Environment

You need:

- A test Kubernetes cluster with at least one Ready node.
- **kubectl** installed with permissions to create Namespaces, Deployments, Services, and Pods.
- Nodes able to pull images from public registries.
- Stable connectivity to the Kubernetes API.

Run this exercise only on a lab cluster or an authorized test namespace. Never run cleanup commands against production or namespaces holding real workloads.

Check your context and cluster before creating resources:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes
~~~

Carefully verify the current context to ensure you are operating on the right cluster. If multiple contexts exist, select the assigned lab context:

~~~bash
kubectl config use-context <lab-context>
kubectl config current-context
~~~

Create a dedicated namespace for the exercise:

~~~bash
kubectl create namespace release-lab
kubectl get namespace release-lab
~~~

All manifests in this exercise use the **release-lab** namespace. If the namespace already exists from a previous session, inspect its contents before continuing.

## 2. Deploying the Initial Version

Create a three-replica Deployment. The **maxUnavailable: 0** strategy keeps serving replicas running until replacement Pods become Ready; **maxSurge: 1** permits creating at most one extra Pod during the update.

Save the following manifest as **web-v1.yaml**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: release-lab
  labels:
    app: web
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 5
  progressDeadlineSeconds: 90
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
        app.kubernetes.io/version: "1.27.5"
    spec:
      terminationGracePeriodSeconds: 20
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: release-lab
spec:
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
~~~

Apply the manifest and wait for the Deployment to become ready:

~~~bash
kubectl apply -f web-v1.yaml
kubectl rollout status deployment/web -n release-lab --timeout=120s
kubectl get deployment,replicaset,pods -n release-lab -l app=web -o wide
~~~

Expected result:

- Deployment shows `READY` 3/3.
- Three Pods are Running and Ready.
- The initial version's ReplicaSet has all three replicas.
- No prolonged readiness errors occur.

If the rollout does not complete, use **kubectl describe deployment web -n release-lab** and **kubectl get events -n release-lab** to check image pulls, scheduling, resources, or probes.

## 3. Creating a Service Test Path

Service **web** selects Pods using label **app: web**. In this lab, the selector is not tied to version, so the Service continues pointing to Ready Pods of the workload throughout the update.

Create a temporary test Pod with **curl**:

~~~bash
kubectl run curl-check -n release-lab \
  --image=curlimages/curl:8.12.1 \
  --restart=Never \
  --command -- sleep 3600

kubectl wait --for=condition=Ready pod/curl-check -n release-lab --timeout=60s
~~~

Call the Service via internal DNS:

~~~bash
kubectl exec -n release-lab curl-check -- curl -fsS http://web/
~~~

Expected output is the default NGINX welcome page. Verify the running image version:

~~~bash
kubectl exec -n release-lab deployment/web -- nginx -v
kubectl get endpointslices -n release-lab \
  -l kubernetes.io/service-name=web
~~~

**nginx -v** displays the NGINX version in the selected container. EndpointSlice shows the Service endpoints; in steady state, you will see three Ready endpoints.

## 4. Preparing an Update with Failing Checks

Now update the image from **nginx:1.27.5** to **nginx:1.28.0**. At the same time, the new manifest configures the readiness probe to call **/healthz-not-found**. Default NGINX lacks this path and returns HTTP 404; kubelet will mark the probe failed and the Pod will not become Ready.

Save the following manifest as **web-v2-fail.yaml**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: release-lab
  labels:
    app: web
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 5
  progressDeadlineSeconds: 90
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
        app.kubernetes.io/version: "1.28.0"
    spec:
      terminationGracePeriodSeconds: 20
      containers:
        - name: web
          image: nginx:1.28.0
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /healthz-not-found
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Note: the liveness probe still calls **/**, so the container keeps running. The readiness probe calls the wrong path, so the Pod can stay Running while `READY` is 0/1. This is a key point of the exercise: a live container does not mean the application is ready to accept traffic.

## 5. Applying the New Version and Observing the Rollout

Apply the intentionally broken manifest:

~~~bash
kubectl apply -f web-v2-fail.yaml
kubectl get deployment web -n release-lab
kubectl get replicasets -n release-lab -l app=web
kubectl get pods -n release-lab -l app=web -o wide
~~~

With **maxUnavailable: 0**, the Deployment keeps old Ready Pods running while waiting for the new Pod to become ready. Because the new Pod fails the readiness probe, the rollout cannot replace old replicas.

Wait for the Deployment to report an incomplete rollout:

~~~bash
kubectl rollout status deployment/web -n release-lab --timeout=120s
~~~

<text color="secondary" size="sm">Expected result:</text> the command may exit with a message that the Deployment exceeded its progress deadline or timed out. In this lab, that is the intentional failure outcome so you can practice rollback.

Check Deployment status:

~~~bash
kubectl describe deployment web -n release-lab
kubectl get deployment web -n release-lab -o yaml
kubectl get replicasets -n release-lab -l app=web
kubectl get pods -n release-lab -l app=web -o wide
kubectl get events -n release-lab --sort-by=.metadata.creationTimestamp
~~~

Look for these indicators:

- `Progressing` may transition to `False` with reason **ProgressDeadlineExceeded**.
- The new ReplicaSet has an unready Pod.
- The new Pod is in `Running` state yet its `READY` column shows `0/1`.
- Events include **Readiness probe failed** with HTTP status 404.
- The old ReplicaSet continues maintaining Ready Pods due to **maxUnavailable: 0**.

**progressDeadlineSeconds** only causes the Deployment to report a failed progress condition when the rollout makes no progress within the configured window; the Kubernetes Deployment controller does not automatically roll back. An operator or a progressive-delivery controller must decide and perform the rollback step.

Pick the new Pod from **kubectl get pods** output and describe it in detail:

~~~bash
kubectl describe pod <new-pod-name> -n release-lab
kubectl logs <new-pod-name> -n release-lab -c web
~~~

In the Pod's Events section, confirm kubelet did not receive a successful response from the readiness endpoint. NGINX logs may show requests hitting the wrong probe path, while Events and probe status serve as primary evidence.

## 6. Verifying the Old Service Still Serves Traffic

While the rollout is blocked, the Service should still have Ready endpoints from the old Pods. Call the Service again:

~~~bash
kubectl exec -n release-lab curl-check -- curl -fsS http://web/
kubectl get endpointslices -n release-lab \
  -l kubernetes.io/service-name=web
~~~

Expected result:

- Requests to the Service still receive HTTP responses.
- EndpointSlice still lists Ready endpoints from the old Pods.
- The new unready Pod is not included in the standard serving endpoints.
- The Deployment has not completed the rollout.

This demonstrates how readiness probes protect traffic. Kubernetes does not delete all old Pods simply because the new image was pulled; the controller must see new Pods achieve readiness before continuing replacement under the configured strategy.

## 7. Reviewing Revision History

Deployments store Pod template change history through ReplicaSets. Check revisions:

~~~bash
kubectl rollout history deployment/web -n release-lab
kubectl rollout history deployment/web -n release-lab --revision=1
kubectl rollout history deployment/web -n release-lab --revision=2
~~~

The first revision contains the initial version configuration. The next revision contains the new image and broken readiness path. Actual revision numbers may differ if you edited the Deployment additional times; inspect history contents rather than assuming fixed numbers.

The **revisionHistoryLimit: 5** field retains prior ReplicaSets to support rollback. If history has been pruned or prior ReplicaSets no longer exist, **rollout undo** may be unable to revert to the desired revision.

## 8. Rolling Back to the Stable Revision

Once you confirm the fault lies in the new update and the previous revision still exists, revert the Deployment to the previous revision:

~~~bash
kubectl rollout undo deployment/web -n release-lab
kubectl rollout status deployment/web -n release-lab --timeout=120s
~~~

**rollout undo** restores the Pod template from the previous revision. The Deployment controller then creates/adjusts ReplicaSets to restore the desired replica count. Performing a rollback also creates a new revision in history.

Verify the image and status again:

~~~bash
kubectl get deployment web -n release-lab
kubectl get replicasets -n release-lab -l app=web
kubectl get pods -n release-lab -l app=web -o wide
kubectl exec -n release-lab deployment/web -- nginx -v
kubectl exec -n release-lab curl-check -- curl -fsS http://web/
kubectl get endpointslices -n release-lab \
  -l kubernetes.io/service-name=web
~~~

Expected result:

- Deployment reaches `READY` 3/3 and rollout completes.
- Ready Pods run image **nginx:1.27.5**.
- Readiness probe returns to path **/**.
- Service returns successful responses.
- EndpointSlice has full Ready endpoints.

If the rollback does not finish, continue inspecting Events, Deployment conditions, and ReplicaSet status. Do not look solely at image tags; confirm new Pods are genuinely Ready and the Service has endpoints.

## 9. Fixing the Error and Deploying the New Version Successfully

After a successful rollback, you can retry the update with a valid readiness probe. Use manifest **web-v2-fixed.yaml**, identical to **web-v2-fail.yaml** except:

- Keep image **nginx:1.28.0**.
- Keep **app.kubernetes.io/version** set to **"1.28.0"**.
- Change readiness probe path from **/healthz-not-found** to **/**.
- Keep liveness probe path **/**.

Apply the fixed manifest:

~~~bash
kubectl apply -f web-v2-fixed.yaml
kubectl rollout status deployment/web -n release-lab --timeout=120s
kubectl get deployment,replicaset,pods -n release-lab -l app=web -o wide
kubectl exec -n release-lab deployment/web -- nginx -v
kubectl exec -n release-lab curl-check -- curl -fsS http://web/
~~~

This time new Pods pass the readiness probe. The Deployment incrementally scales up new replicas and scales down the old ReplicaSet until the new version reaches three Ready replicas.

If you want to practice rollback again, you can reapply **web-v2-fail.yaml** in the lab namespace, verify the failure, and run **kubectl rollout undo**. Record the revision and outcome on each iteration for comparison.

## 10. Handling Unexpected Outcomes

| Symptom | Causes to Check | Resolution |
|---|---|---|
| Pod in ImagePullBackOff | Unreachable registry, wrong tag, or missing pull permissions | Check Events, image name, registry access |
| Pod in Pending | Insufficient CPU/memory, taints, quotas, or no matching node | `kubectl describe pod`, inspect nodes and requests |
| Pod Running but 0/1 Ready | Wrong readiness probe path/port or app not ready | Read Events, check probe endpoint |
| Pod restarts continuously | Liveness probe, process exit, or OOMKilled | Inspect lastState, `kubectl logs --previous`, resources |
| Service has no endpoints | Selector mismatch or Pods not Ready | Check Service selector, Pod labels, and EndpointSlice |
| Rollout advances despite probe error | Manifest not applied properly, different strategy, or some new Pods Ready | Check Pod template, ReplicaSet, and Deployment conditions |
| Rollback cannot find prior revision | ReplicaSet history pruned or revision missing | Check rollout history; restore from saved manifest/release |
| Service still responds with unexpected version | Service may still have endpoints from old Pods | Check image per Pod, ReplicaSet, and EndpointSlice |

Combined diagnostic commands:

~~~bash
kubectl describe deployment web -n release-lab
kubectl describe pod <pod-name> -n release-lab
kubectl get events -n release-lab --sort-by=.metadata.creationTimestamp
kubectl get rs -n release-lab -l app=web
kubectl get pods -n release-lab -l app=web --show-labels
kubectl get endpointslices -n release-lab \
  -l kubernetes.io/service-name=web
~~~

## 11. When Workloads Are Managed by GitOps

The lab above uses **kubectl apply** directly so learners can observe Deployment revisions and **kubectl rollout undo**. In a GitOps-managed cluster, the repository is the source of desired state. Running **kubectl rollout undo** directly may cause the GitOps controller to detect drift and revert configuration back to what is in Git.

With GitOps, the rollback workflow should be:

1. Identify the configuration commit/release that introduced the faulty image or probe into the environment.
2. Revert that commit or create a new commit pointing back to the stable image digest/configuration.
3. Review and merge according to the environment's process.
4. Wait for the GitOps controller to sync desired state.
5. Verify Deployment rollout, Ready Pods, Service endpoints, and SLIs.

**kubectl rollout undo** can still be useful for testing or temporary mitigation when permitted, but it does not replace updating the Git source if GitOps owns the resource.

## 12. Limitations of Rollback

Deployment rollback only restores the Pod template, such as image, command, environment variables, and probes. It does not automatically:

- Undo database schemas or written data.
- Recall emitted messages or reverse side effects such as payments or sent emails.
- Restore Secrets/ConfigMaps if managed independently and modified.
- Reverse network, storage, or IAM changes at the platform layer.
- Guarantee the old version is compatible with data created by the new version.

Before a release involving database migrations, use an expand/contract strategy so old and new versions can coexist during the transition window. For stateful workloads, separate backup/restore procedures and data integrity checks are required.

In this NGINX lab, only the image and readiness probe changed, with no database or business side effects. Therefore **rollout undo** is sufficient to rehearse workload recovery.

## 13. Cleaning Up Lab Resources

After finishing and saving necessary results, delete the lab namespace:

~~~bash
kubectl delete namespace release-lab
~~~

This deletes the Deployment, ReplicaSets, Pods, Service, and test Pod in the **release-lab** namespace. Run only when sure this namespace is dedicated to the exercise and holds no resources that need to be kept.

## 14. Result Recording Table

Fill in actual outcomes upon completion:

| Milestone | Status to Record |
|---|---|
| Initial context/cluster | Context and cluster name |
| Initial version | Image and Ready Pod count |
| Initial Service check | HTTP response and Ready endpoint count |
| Updated version | New image and revision |
| Fault detected | Readiness failure reason/status code |
| Failed rollout status | Deployment condition and ReplicaSet |
| Rollback | Restored revision and completion time |
| Post-rollback verification | Image, Ready Pods, Service response, and endpoints |
| Lessons learned | Root cause, detection signals, and process improvements |

Do not mark `PASS` merely because **kubectl apply** returned successfully. A manifest accepted by the API server does not prove the rollout succeeded or the application is serving properly.

## 15. Self-Check Questions

1. Why can a new Pod be Running yet not Ready? **The container process is running, but the readiness probe has not succeeded, so the Pod is not yet eligible to receive traffic through a standard Service.**
2. What does `maxUnavailable: 0` do in this lab? **Keeps available Pods from dropping below the desired count during a RollingUpdate; new Pods must become Ready before old Pods are replaced.**
3. Why did the Deployment stall when the readiness path returned HTTP 404? **Kubelet keeps checking the wrong endpoint, Pods never become Ready, and the Deployment cannot complete the rollout.**
4. Which Events help identify the fault? **Unhealthy/Readiness probe failed events attached to the Pod, typically including the HTTP status code.**
5. What does `kubectl rollout undo` restore? **Restores the Pod template from a prior revision; it does not automatically undo data or changes in external systems.**
6. Why should an appropriate `revisionHistoryLimit` be retained? **Old ReplicaSets store the data Deployment uses for history inspection and rollback; if pruned, prior revisions may no longer exist.**
7. When should rollback happen via Git instead of `kubectl rollout undo`? **When GitOps manages desired state; the Git source must be updated so the controller does not overwrite direct changes.**
8. Why inspect the Service and EndpointSlice after a rollback? **To confirm requests actually reach Ready Pods and the stable version is serving again.**

Practicing version updates and rollbacks highlights the relationship between Pod readiness, ReplicaSets, Deployment revisions, and Service endpoints. When checks fail, halt the rollout, inspect Events and workload status for root causes, return traffic to the stable version, and verify with real requests. In GitOps environments or systems with persistent data, perform rollbacks through the proper source of truth and separately assess data impact before closing out the release.
