# Collecting Evidence to Assess Readiness, Security, and Resilience

## Exercise Objectives

A Kubernetes cluster may show Ready nodes and Running Pods yet still not be qualified to host critical workloads. Readiness probes may be misconfigured; a Service may lack serving endpoints; workloads may run with overly broad privileges; NetworkPolicies may not be enforced by the CNI; or losing a Pod/node may disrupt service longer than targeted.

This hands-on exercise guides you through building an evidence pack to assess three pillars:

- **Readiness:** the workload starts up, passes health checks, is routed by its Service, and has sufficient resources to serve.
- **Security:** the workload runs with least privilege, complies with Pod Security, enforces tightly scoped RBAC, and has enforced NetworkPolicies.
- **Resilience:** the workload self-heals upon losing a replica, PDBs govern voluntary disruptions, and node drain procedures do not drop service below acceptable thresholds.

Learners deploy a test HTTP application in a dedicated namespace, capture state before and after controlled fault injection, and conclude `PASS`, `FAIL`, or `INCONCLUSIVE` based on evidence. The output is a report that someone else can reproduce and verify.

## Scenario and Scope

Assume the platform team is preparing to onboard a stateless HTTP service onto the cluster. The service has three replicas, is accessed via a ClusterIP Service, and must:

1. Receive traffic only when the application is genuinely ready.
2. Run non-root, require no extra Linux capabilities, and need no Kubernetes API token.
3. Accept traffic only from authorized test workloads.
4. Tolerate losing one Pod while keeping serving endpoints available.
5. Withstand maintenance on one test node when sufficient capacity remains.

We use the following names in this exercise:

| Component | Value |
|---|---|
| Application namespace | `lab-evidence` |
| Allowed client namespace | `lab-probe` |
| Denied client namespace | `lab-denied` |
| Deployment | `readiness-demo` |
| Service | `readiness-demo` |
| Replica count | `3` |
| Container port | `8080` |
| PDB | `readiness-demo-pdb` |
| Application ServiceAccount | `app-runtime` |
| Observer ServiceAccount | `observer` |

This is a lab in a dev/staging cluster with permissions to create namespaces and workloads. Never run Pod deletion, node drain, or fault injection against production merely to complete an exercise. In a shared cluster, perform the node drain portion only when a dedicated test node is available and other workloads are confirmed unaffected.

## Evidence to Collect

A solid evidence pack must show **what was tested, where, when, with which command, what was expected, and what was actually observed**. Capturing only a screenshot of the final state is rarely enough to verify the recovery process.

| Category | Key Evidence |
|---|---|
| Context and inventory | Cluster context, Kubernetes version, node versions/conditions, namespace, and collection timestamps |
| Readiness | Probe configuration, Ready Pods, Deployment Available, EndpointSlice, successful HTTP requests, resource usage |
| Security | Pod Security Admission labels, `securityContext`, service account token settings, RBAC allow/deny, NetworkPolicy allow/deny, image identity |
| Resilience | Replica counts before/after Pod deletion, replacement replica creation time, PDB status, node drain test results |
| Observability | Events, logs, metrics, timestamps, errors, and recovery duration |
| Conclusion | `PASS`/`FAIL`/`INCONCLUSIVE` per criterion, exceptions, residual risks, and reviewer sign-off |

Never include Secret data, tokens, kubeconfigs, private keys, customer data, or sensitive payloads in an evidence pack. Redact internal addresses, account IDs, and resource names if the report is shared beyond authorized teams.

## Prerequisites and Safety Boundaries

Before starting, verify:

- Access to a dev/staging cluster with the correct context.
- Permissions to create namespaces, Deployments, Services, PDBs, NetworkPolicies, Roles, and RoleBindings within the lab scope.
- At least two eligible worker nodes if performing node drain; three nodes help illustrate replica distribution more clearly.
- Cluster CNI supports NetworkPolicy. If unsupported, allow/deny network tests must be recorded as `INCONCLUSIVE`.
- Metrics Server or an equivalent metrics source is ready if collecting `kubectl top`.
- A test HTTP image permitted in your organization's registry.
- Supervision when running drain and familiarity with uncordoning nodes.

In the illustrative manifest, the image is `nginxinc/nginx-unprivileged:1.27-alpine` so the lab can start an HTTP server on port 8080. When assessing production readiness, substitute an organization-approved image pinned by digest and retain evidence of scans and signatures/provenance. An illustrative tag alone does not prove image integrity.

Never use `--force`, `--disable-eviction`, delete PVCs, or modify cluster-scoped resources to force past a blocked test. When safety conditions are not met, stop and document the limitation.

## Step 1: Verify Cluster and Create the Evidence Directory

Verify context before any write operations:

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl version
kubectl get nodes -o wide
kubectl auth can-i create namespaces
~~~

If the context does not point to the lab cluster, stop. Record the timestamp and initial inventory:

~~~bash
EVIDENCE_DIR="evidence-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$EVIDENCE_DIR"

{
  date -u
  kubectl config current-context
  kubectl version
  kubectl get nodes -o wide
} > "$EVIDENCE_DIR/00-context-and-nodes.txt" 2>&1

kubectl get events -A --sort-by=.metadata.creationTimestamp > "$EVIDENCE_DIR/01-events-before.txt"
~~~

Keep the same Bash session for steps referencing `EVIDENCE_DIR`. If opening a new terminal, set `EVIDENCE_DIR` back to the created evidence directory.

Inspect Ready node counts, taints, allocatable CPU/memory, and topology labels. If nodes are NotReady or the cluster already shows critical alerts, do not inject new faults until the baseline is understood and accepted.

## Step 2: Deploy a Test Workload with Health Checks and Security Context

Create `lab-evidence.yaml` on your workstation with the following contents. The manifest includes a namespace enforcing Pod Security Admission at `restricted` level, a ServiceAccount disabling token automount, a three-replica Deployment, Service, PDB, NetworkPolicies, and namespace-scoped read-only RBAC.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lab-evidence
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-runtime
  namespace: lab-evidence
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: readiness-demo
  namespace: lab-evidence
spec:
  replicas: 3
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: readiness-demo
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app: readiness-demo
    spec:
      serviceAccountName: app-runtime
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 101
        runAsGroup: 101
        seccompProfile:
          type: RuntimeDefault
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: readiness-demo
      containers:
        - name: web
          image: nginxinc/nginx-unprivileged:1.27-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: tmp
              mountPath: /tmp
            - name: cache
              mountPath: /var/cache/nginx
      volumes:
        - name: tmp
          emptyDir: {}
        - name: cache
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: readiness-demo
  namespace: lab-evidence
spec:
  selector:
    app: readiness-demo
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: readiness-demo-pdb
  namespace: lab-evidence
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: readiness-demo
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: lab-evidence
spec:
  podSelector: {}
  policyTypes:
    - Ingress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-probe-client
  namespace: lab-evidence
spec:
  podSelector:
    matchLabels:
      app: readiness-demo
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              lab-access: probe
          podSelector:
            matchLabels:
              app: probe-client
      ports:
        - protocol: TCP
          port: 8080
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: observer
  namespace: lab-evidence
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: observer
  namespace: lab-evidence
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: observer
  namespace: lab-evidence
subjects:
  - kind: ServiceAccount
    name: observer
    namespace: lab-evidence
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: observer
~~~

The manifest sets the root filesystem to read-only and grants `emptyDir` only for Nginx's temp/cache directories. The requests/limits are initial lab values; tune them for real workloads. The PDB requires at least two Available Pods under the Eviction API. NetworkPolicies deny ingress by default to Pods in the namespace and allow only Pods labeled `app=probe-client` from namespaces labeled `lab-access=probe`.

Apply the manifest:

~~~bash
kubectl apply -f lab-evidence.yaml
kubectl create namespace lab-probe
kubectl create namespace lab-denied
kubectl label namespace lab-probe lab-access=probe
~~~

If namespaces already exist, inspect them before labeling or reusing; do not delete shared namespaces. Ensure label `lab-access=probe` is applied only to the authorized namespace.

## Step 3: Assess Readiness and the Serving Path

Wait for the Deployment to become Available:

~~~bash
kubectl rollout status deployment/readiness-demo -n lab-evidence --timeout=120s
kubectl wait --for=condition=available deployment/readiness-demo -n lab-evidence --timeout=120s
kubectl get deployment readiness-demo -n lab-evidence
kubectl get pods -n lab-evidence -l app=readiness-demo -o wide
kubectl get endpointslice -n lab-evidence -l kubernetes.io/service-name=readiness-demo
kubectl describe pdb readiness-demo-pdb -n lab-evidence
~~~

Expected result:

- Deployment has 3 desired, updated, and available replicas.
- All three Pods have condition Ready without abnormal restart loops.
- EndpointSlice has Ready endpoints pointing to the application Pods.
- PDB shows `minAvailable: 2` and when all three replicas are healthy, `disruptionsAllowed` is typically 1.
- Startup probe gives the app initialization time; readiness governs traffic acceptance; liveness restarts containers only when the process becomes unhealthy per probe definition.

An HTTP `/` probe is only suitable for a demo image. Real applications need health endpoints with clear semantics. Readiness should not cascade-fail over a transient dependency if the app can still serve core functionality or fall back; liveness should not restart every replica simply because an external database is degraded.

Create a test client in the permitted namespace:

~~~bash
kubectl run probe-client -n lab-probe --image=busybox:1.36 --labels=app=probe-client --restart=Never --command -- sh -c "sleep 3600"
kubectl wait --for=jsonpath='{.status.phase}'=Running pod/probe-client -n lab-probe --timeout=60s
kubectl exec -n lab-probe probe-client -- wget -qO- -T 3 http://readiness-demo.lab-evidence.svc.cluster.local/
~~~

A successful HTTP response proves the path from an authorized client through DNS, Service, EndpointSlice, NetworkPolicy, and Pod during that check. It does not by itself prove every zone or network path works.

Collect metrics if Metrics Server is available:

~~~bash
kubectl top nodes
kubectl top pods -n lab-evidence
kubectl get events -n lab-evidence --sort-by=.metadata.creationTimestamp
~~~

If `kubectl top` fails because the Metrics API is not installed or ready, record the metrics source limitation instead of concluding the workload uses zero CPU/memory.

## Step 4: Assess Security Posture

### Pod Security and `securityContext`

Check namespace labels and Pod configuration:

~~~bash
kubectl get namespace lab-evidence --show-labels
kubectl get deployment readiness-demo -n lab-evidence -o yaml
kubectl get pods -n lab-evidence -l app=readiness-demo
~~~

Verify these controls:

| Control | Expected Evidence |
|---|---|
| Pod Security Admission | Namespace enforces `restricted` level; no admission warnings on Pod creation |
| Non-root | `runAsNonRoot: true`, non-zero UID |
| Privilege escalation | `allowPrivilegeEscalation: false` |
| Linux capabilities | Drop `ALL`; add capabilities only with justification and approval |
| Seccomp | `RuntimeDefault` or an organization-managed profile |
| Root filesystem | `readOnlyRootFilesystem: true` when supported by the app |
| Host access | No `hostNetwork`, `hostPID`, `hostIPC`, or `hostPath` in the lab |
| API token | `automountServiceAccountToken: false` for apps not calling the Kubernetes API |

If a Pod is rejected by Pod Security Admission, read the event/response for the offending field. Do not downgrade the namespace to `privileged` just to get the manifest accepted; fix the Pod config to comply with policy or document an exception for review.

### RBAC Least Privilege

The `observer` ServiceAccount may only read Pods, Services, Endpoints, and EndpointSlices in the `lab-evidence` namespace. Verify permissions using impersonation:

~~~bash
kubectl auth can-i list pods --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
kubectl auth can-i get services --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
kubectl auth can-i create deployments --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
kubectl auth can-i get secrets --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
~~~

Expected answers are `yes`, `yes`, `no`, and `no` respectively. The operator running the command needs permission to impersonate ServiceAccounts; if denied at the impersonation step, ask an administrator or authorized person to run the check and save the output. Do not grant broad impersonation permissions just to finish the lab.

The application uses ServiceAccount `app-runtime` with token automount disabled and no RoleBinding. This reduces the risk of extracting a token from the container to call the Kubernetes API when the app needs no such access.

### NetworkPolicy

Create a client in the unauthorized namespace:

~~~bash
kubectl label namespace lab-denied lab-access=denied
kubectl run denied-client -n lab-denied --image=busybox:1.36 --labels=app=probe-client --restart=Never --command -- sh -c "sleep 3600"
kubectl wait --for=jsonpath='{.status.phase}'=Running pod/denied-client -n lab-denied --timeout=60s
~~~

Test requests:

~~~bash
# From allowed namespace: expected to succeed
kubectl exec -n lab-probe probe-client -- wget -qO- -T 3 http://readiness-demo.lab-evidence.svc.cluster.local/ > "$EVIDENCE_DIR/11-allowed-network-test.txt" 2>&1

# From denied namespace: expected to time out or be blocked
if kubectl exec -n lab-denied denied-client -- wget -qO- -T 3 http://readiness-demo.lab-evidence.svc.cluster.local/ > "$EVIDENCE_DIR/12-denied-network-test.txt" 2>&1; then
  echo "UNEXPECTED: request from denied namespace succeeded" >> "$EVIDENCE_DIR/12-denied-network-test.txt"
else
  echo "Request failed; verify the allowed request succeeded and confirm CNI policy enforcement" >> "$EVIDENCE_DIR/12-denied-network-test.txt"
fi

# Inspect created policies
kubectl get networkpolicy -n lab-evidence
kubectl describe networkpolicy allow-probe-client -n lab-evidence
~~~

If requests from `lab-denied` still succeed, NetworkPolicy may not be enforced by the CNI, the policy/selector may be wrong, or traffic may bypass the dataplane controlled by policy. Mark `FAIL` or `INCONCLUSIVE`, check the CNI's NetworkPolicy support, and repeat with a known source/destination. The mere existence of a NetworkPolicy object does not prove policy enforcement.

NetworkPolicy is a network-layer control for Pods; it does not replace Kubernetes RBAC or application-level authorization. Ingress policies are additive: traffic permitted by any applicable policy is allowed. In production assessments, inspect all policy selectors in the namespace, not only the two lab policies.

### Image Identity and Supply Chain

Record the image reference and runtime-reported `imageID`:

~~~bash
kubectl get pods -n lab-evidence -l app=readiness-demo -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[0].image}{" "}{.status.containerStatuses[0].imageID}{" "}{end}'
~~~

For production workloads, evidence should include immutable image digests, trusted registry provenance, vulnerability scan results, signatures/provenance per organizational policy, and an image update process. A tag can be repointed to different content; a tag alone is insufficient as immutable identity evidence.

## Step 5: Test Self-Healing When One Replica Is Lost

Record Pod and endpoint lists before testing. Pick exactly one Pod in the lab namespace:

~~~bash
{
  date -u
  kubectl get deployment readiness-demo -n lab-evidence
  kubectl get pods -n lab-evidence -l app=readiness-demo -o wide
  kubectl get endpointslice -n lab-evidence -l kubernetes.io/service-name=readiness-demo
} | tee -a "$EVIDENCE_DIR/13-replica-recovery.txt"

kubectl get pods -n lab-evidence -l app=readiness-demo -o wide
kubectl get endpointslice -n lab-evidence -l kubernetes.io/service-name=readiness-demo
~~~

In Bash:

~~~bash
POD=$(kubectl get pods -n lab-evidence -l app=readiness-demo -o jsonpath='{.items[0].metadata.name}')
date -u
kubectl delete pod "$POD" -n lab-evidence
kubectl get pods -n lab-evidence -l app=readiness-demo -w
~~~

Stop watching with Ctrl+C once the replacement Pod appears. Then verify:

~~~bash
kubectl wait --for=condition=available deployment/readiness-demo -n lab-evidence --timeout=120s
kubectl get deployment readiness-demo -n lab-evidence
kubectl get pods -n lab-evidence -l app=readiness-demo -o wide
kubectl get endpointslice -n lab-evidence -l kubernetes.io/service-name=readiness-demo
kubectl describe pdb readiness-demo-pdb -n lab-evidence
{
  date -u
  kubectl get deployment readiness-demo -n lab-evidence
  kubectl get pods -n lab-evidence -l app=readiness-demo -o wide
  kubectl get endpointslice -n lab-evidence -l kubernetes.io/service-name=readiness-demo
} | tee -a "$EVIDENCE_DIR/13-replica-recovery.txt"
~~~

Record the Pod deletion timestamp, replacement Pod Ready timestamp, Ready endpoint count, and observed errors/latency. Deployment/ReplicaSet restores replicas to desired state; the Service should route traffic only to endpoints passing readiness.

Directly deleting a Pod tests controller self-healing, not the PDB. PDBs protect voluntary evictions via the Eviction API; direct Pod deletion cannot be used to conclude that a PDB works.

Suggested pass criteria:

- Deployment returns to 3/3 Available within the defined recovery objective.
- At least two Ready endpoints remain throughout the test.
- Requests from allowed clients continue succeeding or errors stay within agreed thresholds.
- No lost or duplicated data/side effects beyond application semantics.
- No restart loops or abnormal saturation on remaining replicas.

## Step 6: Test PDB and Node Drain in a Dedicated Environment

PDBs limit how many Pods can be disrupted by voluntary eviction. With three replicas and `minAvailable: 2`, eviction is normally permitted only while keeping at least two Pods Available.

Before draining:

1. Confirm the cluster has at least two eligible worker nodes.
2. Select a test node; inspect all Pods on that node and their owners.
3. Confirm other workloads on the node have already been moved or have separate plans.
4. Confirm data in the lab's `emptyDir` is strictly disposable cache/tmp data.
5. Check PDB, Available replicas, capacity, and EndpointSlice.

After finishing the network test, delete the two standalone client Pods before draining. They were created directly with `kubectl run` without a Deployment/Job; if left on the target node, drain may halt on unmanaged Pods.

~~~bash
kubectl delete pod probe-client -n lab-probe --ignore-not-found
kubectl delete pod denied-client -n lab-denied --ignore-not-found
~~~

~~~bash
kubectl get pods -A -o wide --field-selector spec.nodeName=<test-node>
kubectl get pdb -n lab-evidence
kubectl describe pdb readiness-demo-pdb -n lab-evidence
kubectl get nodes
{
  date -u
  kubectl get node <test-node> -o wide
  kubectl get pods -A -o wide --field-selector spec.nodeName=<test-node>
  kubectl describe pdb readiness-demo-pdb -n lab-evidence
} | tee -a "$EVIDENCE_DIR/14-node-drain.txt"
~~~

Run only on the dedicated lab node:

~~~bash
kubectl cordon <test-node>
kubectl drain <test-node> --ignore-daemonsets --delete-emptydir-data --timeout=120s 2>&1 | tee -a "$EVIDENCE_DIR/14-node-drain.txt"
kubectl get pods -n lab-evidence -l app=readiness-demo -o wide
kubectl get pdb readiness-demo-pdb -n lab-evidence
kubectl uncordon <test-node>
{
  date -u
  kubectl get node <test-node> -o wide
  kubectl get pods -A -o wide --field-selector spec.nodeName=<test-node>
  kubectl get pods -n lab-evidence -l app=readiness-demo -o wide
  kubectl describe pdb readiness-demo-pdb -n lab-evidence
} | tee -a "$EVIDENCE_DIR/14-node-drain.txt"
~~~

`--delete-emptydir-data` allows drain to delete Pods using `emptyDir`; data in those ephemeral volumes will be lost. Use it only once confirmed all data on the target node is disposable and the node serves only this lab. If you cannot verify that, skip node drain and document the reason.

If drain is blocked by a PDB, insufficient capacity, unmanaged Pods, or another condition, do not add `--force` or `--disable-eviction`. Capture events and PDB status, then uncordon the node at the end of the test. If drain fails after cordon, the node may remain in `SchedulingDisabled` state; verify and uncordon per plan.

Expected outcomes for a successful drain:

- Pods are evicted via the Eviction API without violating the PDB.
- Replacement Pods are placed onto remaining nodes by the scheduler.
- Deployment maintains at least two Available Pods.
- EndpointSlice continues serving endpoints.
- Test node is uncordoned once testing concludes.

PDBs do not protect against node crashes or network partitions. Drain tests only voluntary disruption. Rehearsing sudden node loss requires an isolated environment and infrastructure fault-injection tools; never power off a shared node.

## Step 7: Collect Post-Test Evidence

Save outputs by category with timestamps. For example:

~~~bash
kubectl get deployment,service,pdb,networkpolicy,serviceaccount,role,rolebinding -n lab-evidence -o yaml > "$EVIDENCE_DIR/02-workload-security.yaml"
kubectl get pods -n lab-evidence -o wide > "$EVIDENCE_DIR/03-pods-after.txt"
kubectl get endpointslice -n lab-evidence -o wide > "$EVIDENCE_DIR/04-endpoints-after.txt"
kubectl get events -n lab-evidence --sort-by=.metadata.creationTimestamp > "$EVIDENCE_DIR/05-events-after.txt"
kubectl get nodes -o wide > "$EVIDENCE_DIR/06-nodes-after.txt"
kubectl describe pdb readiness-demo-pdb -n lab-evidence > "$EVIDENCE_DIR/07-pdb.txt"
kubectl get networkpolicy -n lab-evidence -o yaml > "$EVIDENCE_DIR/08-network-policy.yaml"
kubectl top pods -n lab-evidence > "$EVIDENCE_DIR/09-resource-usage.txt" 2>&1

{
  date -u
  kubectl auth can-i list pods --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
  kubectl auth can-i get services --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
  kubectl auth can-i create deployments --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
  kubectl auth can-i get secrets --as=system:serviceaccount:lab-evidence:observer -n lab-evidence
} > "$EVIDENCE_DIR/10-rbac-checks.txt" 2>&1

~~~

YAML export commands may expose sensitive configuration in real workloads. Before saving or sharing, review and redact literal env values, sensitive Secret references, internal annotations, hostnames/IPs, and unnecessary metadata. Never run `kubectl get secrets -o yaml` to generate evidence.

A minimal evidence pack can be structured as:

~~~text
evidence-<timestamp>/
  00-context-and-nodes.txt
  01-events-before.txt
  02-workload-security.yaml
  03-pods-after.txt
  04-endpoints-after.txt
  05-events-after.txt
  06-nodes-after.txt
  07-pdb.txt
  08-network-policy.yaml
  09-resource-usage.txt
  10-rbac-checks.txt
  11-allowed-network-test.txt
  12-denied-network-test.txt
  13-replica-recovery.txt
  14-node-drain.txt
  15-assessment.md
~~~

You do not need every file if a test was not performed; clearly mark `NOT RUN` and the reason rather than fabricating output. The commands in Step 5 and Step 6 append timestamps and before/after state to `13-replica-recovery.txt` and `14-node-drain.txt`; record conclusions immediately when a test finishes instead of reconstructing timings from memory.

## Step 8: Evaluate Against PASS / FAIL / INCONCLUSIVE Criteria

Do not collapse all results into a single "cluster healthy" label. Grade each category separately so any missing evidence is explicit.

| Category | PASS When | FAIL When | INCONCLUSIVE When |
|---|---|---|---|
| Readiness | 3/3 replicas Available; probes pass; endpoints Ready; test request succeeds; resources within thresholds | Pods not Ready, Service lacks endpoints, or request error rate exceeds threshold | Metrics missing or test client cannot run |
| Security: Pod | `restricted` policy enforced; non-root; no privilege escalation; capabilities dropped; seccomp valid | Pods exceed allowed privileges or admission policy was relaxed to bypass errors | Cluster lacks Pod Security Admission and equivalent controls |
| Security: RBAC | `observer` reads required resources yet cannot create Deployments/Pods or read Secrets | Permissions exceed required scope | Lacking impersonation permission to test |
| Security: Network | Allowed source succeeds; denied source blocked; CNI enforcement confirmed | Unauthorized source still connects when policy should block | CNI does not support NetworkPolicy or test path indeterminate |
| Security: image | Image digest and provenance/scans meet policy | Untrusted image or policy violation | Lab uses only an illustrative tag without digest/provenance evidence |
| Resilience: replica | Replacement Pod Ready within recovery objective; endpoints and SLIs stay within bounds | Fails to recover, endpoints lost, or SLIs breach threshold | Timestamps/metrics unavailable to determine recovery duration |
| Resilience: node | Drain honors PDB, workload reschedules, and node is uncordoned | PDB violated or workload fails to recover | No dedicated test node or insufficient capacity to run drain |

An `INCONCLUSIVE` criterion must never be counted as `PASS`. The report should state what evidence is missing and the next steps to complete the assessment.

## Step 9: Result Recording Template

Fill out the table below with actual data from your run:

| Field | Value |
|---|---|
| Cluster/context | |
| Namespace | |
| Kubernetes version | |
| UTC Date/Time | |
| Operator | |
| Image digest | |
| Desired/Available replicas before test | |
| Pod deletion timestamp | |
| Replacement Pod Ready timestamp | |
| Recovery time | |
| Lowest Ready endpoint count | |
| PDB disruptionsAllowed before/after | |
| NetworkPolicy allow test | |
| NetworkPolicy deny test | |
| RBAC positive/negative checks | |
| Node drain executed? | |
| Any SLI/metrics breached threshold? | |
| Conclusion and action items | |

Example report structure:

~~~text
Test ID: RES-01
Hypothesis: One replica can be removed without losing the minimum serving endpoints.
Scope: lab-evidence/readiness-demo, staging cluster
Fault: Delete one Deployment-managed Pod
Expected: At least two Ready endpoints; replacement Ready within agreed RTO
Observed: <record actual timestamps, endpoint count and request result>
Evidence: <file names in evidence directory>
Result: PASS | FAIL | INCONCLUSIVE
Follow-up: <owner, action and due date>
~~~

Never enter fabricated values into the report. If recovery time could not be measured, state that timestamps are missing rather than estimating.

## Step 10: Handling Unsatisfactory Outcomes

| Finding | Next Investigation Direction |
|---|---|
| Deployment Available yet EndpointSlice empty | Compare Service selector with Pod labels, port/targetPort, and readiness conditions |
| Pod Ready yet HTTP request fails | Check DNS, Service port, EndpointSlice, NetworkPolicy, and app logs |
| Pod rejected by Pod Security Admission | Read specific field error; fix `securityContext`/image instead of relaxing policy |
| RBAC positive check returns `no` | Check Role/RoleBinding, namespace, subject, and operator's impersonation permissions |
| RBAC negative check returns `yes` | Search for ClusterRoleBindings or other RoleBindings granting broad access |
| Request from denied namespace still succeeds | Check CNI enforcement, selectors, additive policies, and actual traffic path |
| Replacement Pod Pending | Check node capacity, taints, affinity, image pull, and events |
| Replacement Pod slow to become Ready | Check startup/readiness probes, image pull, init containers, and dependency startup |
| PDB blocks drain | Check `disruptionsAllowed`, Available replicas, PDB selector, and capacity; do not bypass eviction |
| Node drain completes yet Pod fails to recover | Check scheduler events, node conditions, volume topology, and resource requests |

After fixing an issue, rerun the corresponding test with the same hypothesis and criteria. Changing configuration and only checking final status without repeating the original test does not prove the defect was resolved.

## Step 11: Clean Up the Lab

Before deleting, save evidence and confirm no data needs to be kept. If a node was cordoned, verify it has been uncordoned:

~~~bash
kubectl get nodes
kubectl delete pod probe-client -n lab-probe --ignore-not-found
kubectl delete pod denied-client -n lab-denied --ignore-not-found
kubectl delete namespace lab-evidence lab-probe lab-denied
~~~

Namespace deletion removes lab resources across all three namespaces. Do not run this command if any namespace is shared or contains resources outside this exercise.

## Common Misconceptions

- **Pod Running means the app is ready:** only readiness and request testing show a Pod can accept traffic per service contract.
- **Liveness and readiness are the same:** readiness controls traffic eligibility; liveness can trigger container restarts.
- **Having a NetworkPolicy object means traffic is blocked:** the CNI must support and enforce policies; test from both allowed and denied sources.
- **PDBs protect against every kind of node failure:** PDBs govern voluntary evictions via the Eviction API, not node crashes.
- **Deleting a Pod tests the PDB:** directly deleting a Pod is not equivalent to an eviction guarded by a PDB.
- **Read-only RBAC can read Secrets:** `get`/`list` permissions on Secrets must be granted explicitly; they are not implied by Pod read permissions.
- **Image tags are immutable proof:** production should pin digests and verify provenance/signatures.
- **Zero alerts means the system is healthy:** telemetry may be unconfigured or the observability pipeline may be failing.
- **One passing test proves all failure modes:** a lab test proves only the tested hypotheses and scope.

## Self-Check Questions

- What evidence shows a Pod actually receives traffic through a Service?
- How do startup, readiness, and liveness probes differ?
- Why should workloads that do not call the Kubernetes API disable token automounting?
- Which permissions are allowed and denied to `observer` in the sample Role?
- How do you prove NetworkPolicy is enforced by the CNI?
- How does PDB `minAvailable: 2` behave when a Deployment has three replicas?
- Why does directly deleting a Pod not test a PDB?
- What conditions must be met before draining a test node?
- Which fields must be recorded to compute replica recovery time?
- When must a result be marked `INCONCLUSIVE` rather than `PASS`?
- What types of data must be redacted from an evidence pack before sharing?

## Deliverables

Complete the exercise with an evidence pack and report covering readiness, security, and resilience. The report must document cluster/context, timestamps, verification commands, actual results, `PASS`/`FAIL`/`INCONCLUSIVE` ratings, exceptions, and action items. Another reviewer must have enough information to understand test scope, safely reproduce steps, and re-verify conclusions.

Collecting evidence to assess readiness, security, and resilience is a repeatable process. Health checks and EndpointSlices verify the serving path; `securityContext`, RBAC, and NetworkPolicies verify privilege boundaries; replica-loss tests, PDBs, and node drains verify recovery behavior within tested bounds. Only when evidence carries clear timestamps, sources, outcomes, and limitations does the platform team have a sound basis to decide whether a workload is ready for the next deployment stage.
