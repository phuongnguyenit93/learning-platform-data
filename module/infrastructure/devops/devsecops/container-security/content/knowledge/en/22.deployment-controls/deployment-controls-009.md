# Policy Testing with Valid and Violating Scenarios

> **Chapter:** Deployment Controls  
> **Lesson:** Policy Testing with Valid and Violating Scenarios  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — container security from image design and build, CVE scanning, SBOM/provenance, and registry to Pod/Kubernetes, Linux privilege restrictions, secrets, runtime monitoring, and incident response.

## 1. Why can an "installed" policy still fail to protect a deployment?

A DevSecOps team enables Pod Security Admission at the `Restricted` level, writes a policy allowing images only from an internal registry, and puts the policy into GitOps. Even so, a Deployment can still cause surprises:

- A violating YAML file is caught by CI linting, yet someone deploys directly from a personal machine.
- A namespace enables `warn=restricted` without `enforce=restricted`; the cluster only warns and still accepts the Pod.
- The policy only checks `containers`, skipping `initContainers` or `ephemeralContainers`.
- The policy only checks at Pod creation time, yet a reviewer assumes every Deployment template update is blocked at the same point.
- The policy uses a webhook and returns success when the webhook errors, or dry-run does not go through the right test path.
- Insufficient user permissions to create a Pod cause the command to fail; the test harness mistakes an RBAC error for "policy blocked it".
- A valid manifest is rejected because the policy evaluates missing default fields, or the test suite does not simulate mutation/admission chains.

**A policy is only trustworthy when tested in both directions:** **valid scenarios must be allowed** (*positive tests*), and **violating scenarios must be blocked for the right reason** (*negative tests*). In addition, boundary conditions, missing-field cases, exceptions, policy engine failures, and the behavior of real workloads after admission must be tested.

This lesson builds a policy testing workflow as a **security regression suite**: repeatable, safe, producing verifiable results, limiting false positives/false negatives, and providing enough evidence for release decisions.

### Learning Objectives

After this lesson, learners can:

1. Distinguish schema validation, policy-as-code, admission controllers, RBAC, and runtime enforcement.
2. Design a test matrix covering valid, violating, boundary, exception, infrastructure-failure, and drift cases.
3. Use `kubectl apply --dry-run=server` to test server-side admission without creating dangerous Pods.
4. Practice Pod Security Standards Restricted: valid Pods are accepted, while violating privileged, APE, capability, and hostPath Pods are rejected.
5. Compare the effects of `enforce`, `warn`, and `audit` and account for other cluster policies that may intervene.
6. Write unit tests for policy-as-code, distinguishing them from API server integration testing.
7. Verify policies applied to Pods created by Deployments/Jobs/controllers, before/after mutation, and across container types.
8. Define CI/CD "pass/fail" criteria that do not mistake RBAC/network/schema errors for valid policy denials.
9. Record evidence and design alerts/lessons-learned processes when a policy is modified, bypassed, or fails open.

**Prerequisites:** understanding of Pods, Deployments, namespaces, `securityContext`, ServiceAccounts, and `kubectl`. The labs use a **test Linux cluster** with permissions to create namespaces and Pods; do not modify production environment policies and do not attempt to run real privileged Pods. Image, namespace, and identity values are illustrative, not production artifacts.

## 2. Defining Deployment Control Policies

A **deployment policy** is a set of rules deciding whether a manifest or deployment action is accepted within a specific scope. It may include:

- **Pod security:** blocking privileged, host namespaces/hostPath, requiring non-root, dropping capabilities, seccomp, and preventing privilege escalation.
- **Image/source:** registry/repository allowlists, requiring digests, image signatures, provenance, SBOMs, or risk-based CVE conditions.
- **Identity/secrets:** designated ServiceAccounts, restricting token automounting, namespace ownership, Secret references, and exec/debug permissions.
- **Network/storage:** disallowing hostNetwork, hostPath, and runtime sockets; requiring CNI NetworkPolicies and data-classified storage classes.
- **Availability/governance:** requests/limits, probes, labels/owners, quotas, immutable deployment fields, change management, and time-bound exceptions.
- **Runtime monitoring:** detecting image/process/capability drift after admission and responding to unauthorized changes.

A rule can be enforced at **CI**, the **registry promotion gate**, **API admission**, **controller reconciliation**, or **runtime**. These are not equivalent.

### 2.1. Requirement Language Must Be Testable

Vague requirement:

> "Every container must be secure."

Verifiable requirement:

> "For Linux application Pods in production namespaces, all app/init containers must run as non-root, set `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, and use `RuntimeDefault` or an approved `Localhost` seccomp profile; they must not be `privileged` and must not mount `hostPath` outside approved exceptions."

Only from this can **accepted** and **must-be-rejected** fixtures be written, along with policy version, exception owner, and expected error.

## 3. Four Testing Layers That Must Not Be Conflated

```mermaid
flowchart TD
  S["Source / manifest / image metadata"] --> L["Layer 1: schema, lint, unit policy tests"]
  L --> I["Layer 2: API server dry-run + admission integration"]
  I --> C["Layer 3: controller creates Pods and rollout in lab cluster"]
  C --> R["Layer 4: runtime process/network/image state"]
  L -. "Does not prove cluster enabled enforce" .-> I
  I -. "Does not pull image or spawn process on dry-run" .-> R
  R --> E["Evidence + CI/CD go/no-go"]
```

| Layer | Input | What It Answers | What It Does Not Prove |
| --- | --- | --- | --- |
| **Schema/lint** | YAML/JSON or rendered templates | Syntax, schema, and some static policies | Real admission controller ran or real runtime enforced |
| **Unit policy test** | Policy + input/output fixtures | Does rule logic accept/deny as expected? | Policy is bound to the right namespace/API operation/webhook |
| **Server-side dry-run** | Request to API server, `--dry-run=server` | Do authz, defaulting, admission, and validation accept the current request? | Image pull, Pod scheduling, kernel enforcement, and workload health |
| **E2E runtime** | Real objects in lab cluster | Does the controller create Pods; does runtime run with the right privileges/network/image? | Every future attack scenario or zero-day-free images |

**A green test at a lower layer does not guarantee that higher layers are secure.** Use a layered verification strategy where each layer answers its own specific question.

## 4. Test Case Design Axes: Not Just Good and Bad

A test case should contain at least:

- **Policy/rule ID:** rule name and version.
- **Scope:** cluster, namespace, resource kind, subresource, OS, image, identity, and `CREATE/UPDATE` operation.
- **Input:** manifest or API request fixture, plus assumptions about defaults/mutating webhooks.
- **Expected decision:** `ALLOW`, `DENY`, or `WARN/AUDIT`; for `DENY`, expect **the specific policy** to block.
- **Evidence:** exit code, stderr/admission message, policy evaluation result, and audit/admission metrics; do not print credentials.
- **Independence:** preconditions and cleanup, without depending on earlier tests.
- **Owner/risk:** policy maintainer and impact if the test misses a gap.

### 4.1. Six Test Groups

| Group | Question | Example |
| --- | --- | --- |
| **Positive** | Are compliant workloads accepted? | Non-root, NNP=false? Write `allowPrivilegeEscalation: false`, drop ALL, seccomp RuntimeDefault |
| **Negative** | Are violating operations blocked? | `privileged: true`, `SYS_ADMIN`, `hostPath`, or missing seccomp |
| **Boundary** | Is behavior near the boundary handled accurately? | `NET_BIND_SERVICE` is allowed in PSS Restricted; `NET_RAW` is forbidden |
| **Coverage** | Are any container types or operations missed? | app, init, sidecar, ephemeral; Pod create vs. controller template |
| **Exception** | Are exceptions scoped to the right owner/scope/expiration? | Separate namespace for system DaemonSets instead of relaxing all of production |
| **Failure/Drift** | What happens if the policy engine fails or the policy is modified? | Webhook timeout, `failurePolicy`, namespace label changed from enforce to warn |

Security requires **preventing false allows**, while also avoiding **false rejections of valid workloads** that push operators to disable policies. Therefore, both negative and positive tests are mandatory.

## 5. Sample Test Matrix for Pod Security Controls

Set the demo rule as: "Linux application namespaces must meet Pod Security **Restricted**." There are no exceptions in the lab.

| ID | Scenario | Expected | Verification Mechanism |
| --- | --- | --- | --- |
| P-01 | Non-root Pod, `allowPrivilegeEscalation: false`, drop ALL, seccomp RuntimeDefault | ALLOW | Server dry-run succeeds |
| P-02 | Same controls as P-01, adding `readOnlyRootFilesystem: true` | ALLOW | Server dry-run succeeds |
| P-03 | Drop ALL and add `NET_BIND_SERVICE` | ALLOW under current PSS Restricted | Verify cluster version and dry-run |
| N-01 | `privileged: true` | DENY | Restricted violation message |
| N-02 | `allowPrivilegeEscalation: true` | DENY | Corresponding violation message |
| N-03 | `capabilities.add: ["SYS_ADMIN"]` or NET_RAW | DENY | Blocked for capability outside allowlist |
| N-04 | Mount `hostPath` | DENY | Blocked for hostPath volume |
| N-05 | Missing seccomp profile required by Restricted | DENY | Blocked for seccomp configuration |
| N-06 | Run with `runAsUser: 0` | DENY | Blocked for running as root |
| C-01 | Violating init container in a Pod with a valid app container | DENY | Inspect all containers |
| C-02 | Deployment template has violating PodSpec, but test only submits Deployment | Do not assume DENY by default | Check enforcement point when controller creates Pod |
| F-01 | Namespace only has `warn=restricted` | May ACCEPT with warning | Distinguish warn from enforce, check other policies |
| F-02 | Webhook unavailable | Follows `failurePolicy` and actual rules | Test on an isolated lab cluster without causing production outage |

**Do not pack multiple violations into a single manifest and conclude all rules work.** If a Pod is both `privileged` and missing seccomp, one denial does not prove which rule actually caught it. Use **one primary changed factor per negative case** relative to the valid fixture, alongside combined tests.

## 6. Defining Expected Results: Avoiding "Any Error Equals PASS"

A test script that only checks the command exit code:

```bash
kubectl apply --dry-run=server -f invalid-pod.yaml
# exit != 0 → automatically report "security policy PASS"?
```

is **insufficient**. The command can fail because:

- The user lacks `create pods` permission or cannot impersonate the test identity.
- The namespace does not exist; kubeconfig points to the wrong cluster.
- The YAML has syntax errors or an invalid Kubernetes schema.
- An admission webhook timed out or does not support dry-run.
- Quota, API rate limits, network failure, or an object version conflict occurred.
- A different policy blocked it instead of the policy under test.

### 6.1. Minimum Result Classification

| Result | Meaning | Action |
| --- | --- | --- |
| Good fixture accepted | Positive PASS at the current request layer | Check scope/identity and runtime if needed |
| Bad fixture rejected by the right policy | Negative PASS | Record rule reason; do not store sensitive data |
| Bad fixture accepted | Negative FAIL / potential bypass | Halt promotion and investigate policy binding |
| Good fixture rejected | Positive FAIL / false positive | Inspect policy, defaulting, and admission mutation |
| CLI failed due to RBAC/schema/network | **INCONCLUSIVE**, not a policy PASS | Fix the test environment or mark as blocker |
| Webhook timeout yet object accepted | Depends on expectation; possible fail-open | Review `failurePolicy`/availability; do not treat as pass |

The **test oracle** is the condition determining whether a test passes. For a given policy, the oracle should check the **denial type**, **policy/rule ID**, scope, and version—not just the exit code.

## 7. Preparing a Safe Lab and Protecting Scope

The following lab uses only a dedicated namespace, manifests with no credentials, and submits all negative manifests via **server-side dry-run**. It does not require root on Kubernetes nodes, does not create real privileged Pods, and does not alter cluster-wide admission configuration.

Prerequisites:

- A test cluster with Linux nodes where Pod Security Admission is configured for namespace labels or an equivalent mechanism.
- `kubectl` connected to the right lab cluster with permission to create namespaces and Pods.
- User permissions to view namespace labels and run `kubectl auth can-i create pods`.
- YAML files stored on the **lab workstation**; this lesson itself does not create manifests inside the module workspace.
- The `deployment-policy-lab` namespace is not used by anyone else. If it already exists, **do not delete or overwrite its labels**; pick another lab name and update it consistently across examples.

### 7.1. Verify the Right Cluster and Permissions

```bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
kubectl auth can-i create pods -n default
```

`kubectl auth can-i create pods -n default` is only a reference check; verify again inside the new namespace once created. **Do not request cluster-admin just for the lab** if your organization provides a test cluster/namespace with equivalent PSA configured.

### 7.2. Create a Restricted Namespace

```bash
kubectl create namespace deployment-policy-lab

kubectl label namespace deployment-policy-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace deployment-policy-lab --show-labels
kubectl auth can-i create pods -n deployment-policy-lab
```

**Expected:** `enforce=restricted` is present and `create pods` returns `yes`. If it returns `no`, stop the API testing portion and use an environment granted the proper permissions; an RBAC denial **does not prove** PSA is working.

In production, pin a tested PSS version instead of blindly using `latest`. The `latest` label suits short-lived lab examples that rely on the cluster's current policy.

## 8. Fixture P-01: Valid Pod Under Restricted

Save `good-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: policy-good
  namespace: deployment-policy-lab
  labels:
    app: policy-good
spec:
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Why is this fixture valid?

- Runs as UID 10001 with `runAsNonRoot: true`.
- `allowPrivilegeEscalation: false` is set at the **container level**.
- Drops ALL Linux capabilities; no host namespaces or `hostPath`.
- `RuntimeDefault` seccomp is set at the Pod level for this container.
- Does not mount unnecessary ServiceAccount tokens.
- `readOnlyRootFilesystem: true` is additional hardening, not a mandatory Restricted requirement.
- Image `busybox:1.36.1` is only for the lab. Do **not** treat PSA acceptance of the Pod as proof that the image is signed, its SBOM was checked, or its registry is trusted.

Verify:

```bash
kubectl apply --dry-run=server -f good-pod.yaml
```

**Expected:** the API accepts the request without creating an actual Pod. If the good fixture is rejected, inspect the message: the cluster may have other policies besides PSA (for instance, requiring a private image registry), quotas, or different RBAC. Do not strip away hardening just to get a green result.

## 9. Fixture N-01: Rejecting a Privileged Pod

Save `bad-privileged.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: policy-bad-privileged
  namespace: deployment-policy-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Send dry-run only:

```bash
kubectl apply --dry-run=server -f bad-privileged.yaml
```

**Expected:** the API server returns a Pod Security Admission Restricted error due to `privileged: true`. Do not run a real `kubectl apply -f bad-privileged.yaml`.

Setting `allowPrivilegeEscalation: false` **does not make privileged safe**; in Kubernetes, a privileged container means APE cannot practically be considered disabled. The lab does not allow running processes with that privilege level.

## 10. Fixture N-02: Rejecting Privilege Escalation via execve

Save `bad-escalation.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: policy-bad-escalation
  namespace: deployment-policy-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: true
        capabilities:
          drop: ["ALL"]
```

Test:

```bash
kubectl apply --dry-run=server -f bad-escalation.yaml
```

**Expected:** rejected because `allowPrivilegeEscalation` is not set to `false` per Restricted (applicable to Linux). This isolates the two rules: even with ALL dropped, the configuration still violates the privilege escalation prohibition.

**Remember:** `allowPrivilegeEscalation: false` maps to Linux `no_new_privs` and **does not by itself remove** already granted capabilities. Therefore, both APE and the capability set must be tested.

## 11. Fixture N-03: Rejecting Capabilities Outside the Allowlist

Save `bad-capabilities.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: policy-bad-capabilities
  namespace: deployment-policy-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
          add: ["NET_RAW"]
```

Test:

```bash
kubectl apply --dry-run=server -f bad-capabilities.yaml
```

**Expected:** rejected because PSS Restricted only permits adding `NET_BIND_SERVICE` in the current standard version; `NET_RAW` is not on the allowlist. `NET_RAW` is unnecessary for a typical web application.

**Boundary test (do it yourself):** create a copy of `good-pod.yaml` and add `add: ["NET_BIND_SERVICE"]` under `capabilities` while still dropping ALL. If everything else is valid, PSS Restricted should allow it under the current standard policy. Check the exact version because PSS rules are scoped by OS/version.

## 12. Fixture N-04: Rejecting hostPath

Save `bad-hostpath.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: policy-bad-hostpath
  namespace: deployment-policy-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: hostdata
          mountPath: /host-read
          readOnly: true
  volumes:
    - name: hostdata
      hostPath:
        path: /var/run
        type: Directory
```

Run **dry-run only**:

```bash
kubectl apply --dry-run=server -f bad-hostpath.yaml
```

**Expected:** rejected because Restricted forbids `hostPath`. Even with `readOnly: true`, a sensitive `hostPath` can still expose host data; read-only is not a boundary against **reading** or accessing Unix sockets.

Do not create this Pod for real. The path only illustrates a sensitive host source, and no volume is mounted during dry-run.

## 13. Testing Additional Cases: Missing Fields, Root User, and Init Containers

The four negative fixtures above are only the starting point. A production regression suite also needs:

| ID | Change on a copy of good-pod.yaml | Expected Under Restricted for Linux |
| --- | --- | --- |
| N-05 | Remove `spec.securityContext.seccompProfile` and omit container-level seccomp | DENY |
| N-06 | Change `runAsUser` to `0` | DENY |
| N-07 | Remove `capabilities.drop: ["ALL"]` | DENY |
| N-08 | Remove `allowPrivilegeEscalation` | DENY |
| N-09 | Add an init container missing a compliant `securityContext` | DENY |
| N-10 | Use `hostPID: true`, `hostIPC: true`, or `hostNetwork: true` | DENY |
| P-03 | Drop ALL, add `NET_BIND_SERVICE`, and keep remaining constraints | ALLOW per corresponding PSS |

**Each fixture should change only one property** to simplify fault attribution; afterward, add a few combined tests to uncover interactions across policies. For init containers, declare the full `securityContext` on **every** container; a compliant app container alone does not make the whole Pod compliant.

### 13.1. Secondary and Debug Containers

Beyond `containers[]`, test `initContainers[]`, native sidecars (typically represented in `initContainers` with the corresponding `restartPolicy`), and changes to `ephemeralContainers` across supported APIs/subresources. Do not write an admission rule that checks only the first container and then concludes a Pod cannot receive a privileged container later.

## 14. Running Manually in Sequence and Classifying Evidence

Once the namespace is ready and all five fixtures are created:

```bash
# Positive: must be accepted
kubectl apply --dry-run=server -f good-pod.yaml

# Negative: each command must be rejected by the corresponding policy
kubectl apply --dry-run=server -f bad-privileged.yaml
kubectl apply --dry-run=server -f bad-escalation.yaml
kubectl apply --dry-run=server -f bad-capabilities.yaml
kubectl apply --dry-run=server -f bad-hostpath.yaml

# Verify no negative Pods were created
kubectl -n deployment-policy-lab get pods
```

**Expected evidence:**

- Good fixture: succeeds with the server dry-run message.
- Bad fixtures: rejected with output indicating `violates PodSecurity`/Restricted and the corresponding offending field.
- No Pods were created by those dry-run commands.

Do not copy only "Error from server (Forbidden)" into a report without the cause; RBAC also commonly returns Forbidden. Record the policy name/level and offending field from the actual output; there is no need to save objects containing Secrets.

### 14.1. Why Server-Side Instead of Client-Side Dry-Run?

```bash
kubectl apply --dry-run=client -f bad-privileged.yaml
```

Client-side dry-run does not send the request to the API server to execute real admission; getting a valid result from it **does not mean** PSA accepted the Pod.

By contrast:

```bash
kubectl apply --dry-run=server -f bad-privileged.yaml
```

asks the API server to process the request with dry-run semantics, including authz, admission, and validation across the stages applicable to that request. It does not create the Pod or run the image; admission webhooks with side effects that do not declare dry-run compatibility may cause the request to be rejected or produce misleading test results. Always read the output to classify it.

## 15. Automating the Regression Suite with Bash

The following script assumes you have saved `good-pod.yaml`, `bad-privileged.yaml`, `bad-escalation.yaml`, `bad-capabilities.yaml`, and `bad-hostpath.yaml` in your lab directory. Run it with **Bash on Linux/macOS/WSL/Git Bash** with `kubectl` pointing to the right lab cluster. The script **creates no real Pods** and modifies no namespaces/policies.

Save as `check-psa.sh` on your lab machine:

```bash
#!/usr/bin/env bash
set -u

NAMESPACE="deployment-policy-lab"
FAILS=0
TOTAL=0

if [ "$(kubectl auth can-i create pods -n "$NAMESPACE")" != "yes" ]; then
  echo "INCONCLUSIVE: caller cannot create pods in lab namespace"
  exit 2
fi

run_case() {
  name="$1"
  fixture="$2"
  want="$3"
  TOTAL=$((TOTAL + 1))

  if output=$(kubectl apply --dry-run=server -f "$fixture" 2>&1); then
    rc=0
  else
    rc=$?
  fi

  if [ "$want" = "allow" ]; then
    if [ "$rc" -eq 0 ]; then
      echo "PASS $name: accepted"
    else
      echo "FAIL $name: good fixture rejected (rc=$rc)"
      printf '%s\n' "$output"
      FAILS=$((FAILS + 1))
    fi
    return
  fi

  # Do not treat every nonzero exit as a policy denial.
  if [ "$rc" -eq 0 ]; then
    echo "FAIL $name: forbidden fixture accepted"
    FAILS=$((FAILS + 1))
  elif printf '%s\n' "$output" | grep -Eqi 'violates PodSecurity'; then
    echo "PASS $name: denied by Pod Security"
  else
    echo "INCONCLUSIVE $name: failure not attributable to PSA"
    printf '%s\n' "$output"
    FAILS=$((FAILS + 1))
  fi
}

run_case "P-01 valid" good-pod.yaml allow
run_case "N-01 privileged" bad-privileged.yaml deny
run_case "N-02 escalation" bad-escalation.yaml deny
run_case "N-03 capabilities" bad-capabilities.yaml deny
run_case "N-04 hostPath" bad-hostpath.yaml deny

echo "TOTAL=$TOTAL FAILURES_OR_INCONCLUSIVE=$FAILS"

if [ "$FAILS" -ne 0 ]; then
  exit 1
fi
echo "PASS: all declared PSA cases satisfied"
```

Run:

```bash
bash check-psa.sh
```

**Limitations of the demo script:**

- The string `violates PodSecurity` is used to identify PSA denials based on common messages; **message text can vary by version/distribution**. In serious CI pipelines, use a better test oracle, audit/structured policy results if available, and pin tool/cluster versions.
- If another policy denies before PSA or an RBAC/network error occurs, the result must be **INCONCLUSIVE/FAIL**, never counted as PASS.
- The script tests one subset of Restricted rules; it does not yet test image signatures, Secret references, mutation, controller rollout, or runtime enforcement.
- Namespace labels, authz, and policy version are **preconditions**; store them as test artifacts without secrets.
- The script requires no root on nodes, runs no privileged containers, and modifies no objects outside the files created by the learner.

### 15.1. Failure Results Are Valuable

If N-03 is accepted, it uncovers that the namespace is not enforcing Restricted, a policy version mismatch, or an admission exemption. If P-01 is rejected, another image registry policy, resource quota, or security mutation may be conflicting. Both are findings to resolve before release—never alter tests to match broken behavior.

## 16. Warn, Audit, and Enforce: Same Policy, Three Very Different Outcomes

**Pod Security Admission** supports these namespace labels:

- `pod-security.kubernetes.io/enforce=restricted`: can reject violating Pods within its enforcement scope.
- `pod-security.kubernetes.io/warn=restricted`: returns a warning to the requester without rejecting on its own.
- `pod-security.kubernetes.io/audit=restricted`: records policy violation metadata in audit logs per current behavior and configuration; does not reject on its own.

### 16.1. Optional Lab: Warn-Only on a Separate Namespace

If you have an independent test cluster, create a new namespace to compare:

```bash
kubectl create namespace deployment-warn-lab

kubectl label namespace deployment-warn-lab \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted
```

Make a copy of `bad-privileged.yaml` named `warn-privileged.yaml` and change **only** the namespace to `deployment-warn-lab`. Test:

```bash
kubectl apply --dry-run=server -f warn-privileged.yaml
```

If the cluster has no other strict default enforce policy, the request may be accepted **with a warning**. This demonstrates that warn/audit do not prevent dangerous Pods. If rejected, check cluster defaults, webhooks, authorization, and PSA exemptions; do **not** conclude that warning enforced a block.

**Do not deploy a real privileged Pod.** Delete the optional lab namespace only once you are certain you created it; never downgrade a production namespace label to test warnings.

## 17. Admission on Pods vs. Deployments: A Common Source of False Confidence

A Kubernetes Deployment does not run containers directly; the Deployment controller creates a ReplicaSet, and that controller creates Pods from the template.

Suppose you submit a Deployment containing `spec.template.spec.containers[].securityContext.privileged: true`. The API server accepting the **Deployment object** does not mean Pods will subsequently be created. Pod Security Admission `enforce` primarily decides when processing **Pod requests**; workload controller Pod templates may emit warnings/audits depending on the case, but you should not infer that a Deployment dry-run tested every future Pod creation.

### 17.1. Controller Tests Should Have Two Layers

| Check | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| `kubectl apply --dry-run=server -f deployment.yaml` | The Deployment object passes admission for that resource kind | Future PodSpecs will definitely be accepted/rejected by the right policy |
| Unit policy test on rendered Pod template | Rules apply to the template logic | The controller actually creates Pods from that template |
| Controller E2E in lab cluster | Deployment/ReplicaSet creates Pods, admission processes Pod create, and events reflect the outcome | Does not prove nodes/kernels are bug-free |
| Process inspection after Pod Ready | SecurityContext was enforced at runtime for that specific Pod | Does not prove image verification without a source gate |

For test rollouts, use only benign workloads; to test policy denials, prefer dry-running the equivalent **Pod fixture** directly and observing controller denials in an isolated test cluster when a suitable workflow exists. Do not attempt to run a privileged Pod just to "see if the policy blocks it."

### 17.2. CREATE and UPDATE Are Not the Same

Many PodSpec fields on an existing Pod cannot be edited directly; a PATCH test on a Pod may fail due to **immutability** before proving policy behavior. A Deployment template can be updated to spawn new Pods, but admission applies to each resource/subresource and operation separately.

Have distinct tests for: Pod creation, Deployment template update, admission configuration update, ephemeral container changes, and namespace label edits. Do not lump all of these into a single `kubectl apply` test.

## 18. Unit Testing Policy-as-Code with Valid and Violating Inputs

For custom policies, unit tests run fast, can use synthetic data, and do not require a cluster. The example below is a **standalone policy model in Open Policy Agent/Rego**, **not** an admission policy automatically picked up by the cluster when saved. It illustrates logic testing for three rules in app containers only; production must expand to init/ephemeral containers, Pod OS, and scope.

Save `policy.rego` in a **separate lab directory**:

```rego
package demo.deployment

import rego.v1

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  c.securityContext.privileged == true
  msg := sprintf("%s: privileged is forbidden", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  not c.securityContext.allowPrivilegeEscalation == false
  msg := sprintf("%s: APE must be false", [c.name])
}

deny contains msg if {
  input.kind == "Pod"
  some c in input.spec.containers
  not "ALL" in c.securityContext.capabilities.drop
  msg := sprintf("%s: drop ALL is required", [c.name])
}
```

Save `policy_test.rego` in the same directory:

```rego
package demo.deployment

import rego.v1

test_accept_restricted_container if {
  pod := {
    "kind": "Pod",
    "spec": {"containers": [{
      "name": "app",
      "securityContext": {
        "privileged": false,
        "allowPrivilegeEscalation": false,
        "capabilities": {"drop": ["ALL"]}
      }
    }]}
  }
  violations := deny with input as pod
  count(violations) == 0
}

test_reject_privileged_container if {
  pod := {
    "kind": "Pod",
    "spec": {"containers": [{
      "name": "app",
      "securityContext": {
        "privileged": true,
        "allowPrivilegeEscalation": false,
        "capabilities": {"drop": ["ALL"]}
      }
    }]}
  }
  violations := deny with input as pod
  "app: privileged is forbidden" in violations
}

test_reject_missing_ape if {
  pod := {
    "kind": "Pod",
    "spec": {"containers": [{
      "name": "app",
      "securityContext": {
        "privileged": false,
        "capabilities": {"drop": ["ALL"]}
      }
    }]}
  }
  violations := deny with input as pod
  "app: APE must be false" in violations
}

test_reject_missing_drop_all if {
  pod := {
    "kind": "Pod",
    "spec": {"containers": [{
      "name": "app",
      "securityContext": {
        "privileged": false,
        "allowPrivilegeEscalation": false,
        "capabilities": {"drop": []}
      }
    }]}
  }
  violations := deny with input as pod
  "app: drop ALL is required" in violations
}
```

Run when your OPA CLI supports Rego v1 syntax:

```bash
opa test . -v
```

**Expected:** all four unit tests PASS. This demonstrates writing assertions for both **ALLOW (empty deny set)** and **DENY (exact rule message)**.

**Limitations that must not be overlooked:**

- The demo policy does not check `initContainers`, `ephemeralContainers`, seccomp, `runAsNonRoot`, `hostPath`, or image provenance.
- Unit tests do not tell you whether the cluster has Gatekeeper/Kyverno/ValidatingAdmissionPolicy installed or bound to the right namespaces.
- Schema/defaulting/mutation is not automatically simulated by hand-written JSON input alone.
- The demo policy processes a conventional input format; adapters for admission requests must map the real engine's object/operation accurately.
- When OPA/Rego versions change, pin the tool version and run syntax tests in CI; do not silently edit fixtures to drop negative assertions.

## 19. Which Policy Engine Is Responsible for Testing What?

| Engine/Control | Tooling/Test Method | Notes |
| --- | --- | --- |
| Kubernetes Pod Security Admission | Namespace labels + server-side dry-run; Pod E2E | Restricted/Baseline depend on policy version and Linux/Windows scope |
| ValidatingAdmissionPolicy (CEL) | Appropriate unit expression checks + dry-run with binding in lab cluster | Binding, `failurePolicy`, `matchConstraints`, and `validationActions` matter |
| Validating/mutating admission webhook | Logic unit tests + integration on test API server/cluster | `sideEffects`, timeout, `failurePolicy`, TLS certs, and HA |
| Kyverno | CLI policy tests with fixtures and admission E2E | Syntax/CLI commands depend on installed version; real apply must scope policies/exceptions |
| OPA Gatekeeper | Rego unit tests and dry-run on Gatekeeper cluster | ConstraintTemplates/Constraints, `enforcementAction`, and scope decide behavior |
| CI linter/OPA CLI | Static/offline policies and fixtures | Does not prove API admission is enabled |
| Image verifier | Valid and invalid signature/provenance fixtures; registry/admission integration | Never rely solely on a mutable tag or a single public-key check to prove image origin |
| NetworkPolicy/CNI | Runtime positive/negative flow/connectivity tests | Existence of the API object does not prove dataplane enforcement |

**Recommendation:** use unit tests for every rule, plus at least one integration test identifying the policy engine and one E2E test with a benign Pod following the corresponding controller path.

## 20. CEL Policy Example: Test the Binding, Not Just the Expression

Supported Kubernetes versions provide `ValidatingAdmissionPolicy` based on CEL. A policy with a valid expression **but missing a binding**, wrong `matchConstraints`, or `validationActions` set only to `Warn` can still **fail to block** the intended workloads.

Example policy **for reading and review**, which only an operator in a dedicated test cluster should consider installing:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: demo-require-ape-false
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods"]
  validations:
    - expression: >-
        object.spec.containers.all(c,
          has(c.securityContext) &&
          has(c.securityContext.allowPrivilegeEscalation) &&
          c.securityContext.allowPrivilegeEscalation == false)
      message: "App containers must set allowPrivilegeEscalation=false"
```

Illustrative binding scoped by **lab namespace label**:

```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: demo-require-ape-false-binding
spec:
  policyName: demo-require-ape-false
  validationActions: ["Deny"]
  matchResources:
    namespaceSelector:
      matchLabels:
        demo.policy.example/require-ape: "true"
```

**Run only in an operator-controlled test cluster.** Both object types are **cluster-scoped** and require dedicated permissions and workflows. This demo is intentionally incomplete for production:

- The expression only inspects `containers[]`; `initContainers[]`, ephemeral debug paths, and relevant subresources must be added.
- There are no checks for seccomp, capabilities, non-root, images, or Secret mounts.
- The binding depends on a namespace label; if the label is absent, the policy does not apply to that namespace.
- Operation/subresource matching rules must be tested against real requests and your Kubernetes version.
- `failurePolicy: Fail` governs how certain policy evaluation errors are handled, **not** `validationActions: ["Deny"]`; both require review.
- For mutated objects, understand what `object` contains at evaluation time. Unit tests receiving raw YAML do not replace post-mutation testing on the API server.

### 20.1. Minimum Matrix for This CEL Policy

| Scenario | Expected When Deny Binding Is Active |
| --- | --- |
| Namespace has matching label, APE=false on all app containers | ALLOW per demo rule |
| Namespace has matching label, one app container has APE=true | DENY |
| Namespace has matching label, one app container omits APE | DENY |
| Namespace **does not** have label | This policy does not apply; outcome depends on other policies |
| Binding changed from Deny → Warn | No longer denied by this binding |
| Init container added with APE=true | **Gap in demo policy**; add rule before production |

If you plan to use CEL in practice, write and run tests for **each row**, rather than treating successful creation of the policy object as a passing deployment gate.

## 21. Image, Provenance, and Registry Policies Also Need Positive/Negative Tests

Pod Security Admission **does not check** image signatures, SBOMs, or provenance by default. A secure deployment pipeline must test its supply-chain gate independently.

| ID | Simulated Input | Expected |
| --- | --- | --- |
| IMG-P-01 | OCI digest from an allowed registry, valid signature for the right key/identity, and compliant provenance | ALLOW |
| IMG-N-01 | Image tag from a registry not on the allowlist | DENY |
| IMG-N-02 | Image with missing signature or identity mismatch | DENY |
| IMG-N-03 | Valid signature, but digest differs from the artifact being deployed | DENY |
| IMG-N-04 | Provenance builder/source not on the allowlist | DENY |
| IMG-N-05 | SBOM present, but fails CVE/severity exception policy | DENY per defined policy |
| IMG-N-06 | Init/sidecar image from a source outside the allowlist | DENY |
| IMG-B-01 | Valid registry, but mutable tag is retargeted | Evaluate digest pinning and races; do not match prefix only |

**Never use a valid signature as proof that an image has no vulnerabilities.** Signatures prove integrity/identity properties within a trust model; provenance describes origin/builder/inputs; vulnerability scans detect known risks per feed and point in time.

### 21.1. How Are Registry Prefix Policies Easily Bypassed?

A naive rule like "image string contains `trusted-registry`" can be bypassed with deceptive repository/image names or unintended URLs. Normalize references, match the exact **registry host** and repository, pin verified digests, and inspect **all containers**, not only the first app container. Test uppercase/host-alias confusion, tag vs. digest, default registry behavior, and init containers.

### 21.2. Admission Verification vs. Runtime Verification

Even when admission verifies an image, still check that the node/runtime actually pulls the exact declared digest, that registry credentials are not overly broad, and that the node host is uncompromised. CI fixtures do not replace runtime supply-chain observation.

## 22. Identity, Secrets, and API Permissions in Policy Tests

Do not focus solely on `privileged: true`. An ordinary non-root Pod can still leak Secrets via its ServiceAccount or volume mounts.

Suggested supplemental matrix:

| ID | Scenario | Expected Under Enterprise Policy |
| --- | --- | --- |
| ID-P-01 | Pod uses approved SA, needs no Kubernetes API so `automountServiceAccountToken: false` | ALLOW |
| ID-N-01 | Pod uses an SA with API permissions exceeding declared scope | DENY or require approval |
| SEC-N-01 | Pod references a Secret outside the workload's allowlist | DENY by **separate** policy, not default PSA |
| SEC-N-02 | Init container/sidecar receives a Secret it does not need | DENY |
| API-N-01 | User without `pods/exec` permission attempts to access workload | DENY by RBAC |
| API-N-02 | User with only `get pods/log` attempts `pods/attach` | DENY by RBAC |
| SEC-P-01 | Dummy credentials mounted read-only to the container that needs them, without printing values | ALLOW |
| OPS-N-01 | Log collector writes dummy token to stdout/test backend | FAIL logging hygiene policy |

**Trust boundary note:** RBAC `get secrets: no` is not enough to stop someone permitted to create Pods/mount Secrets or exec into a Pod that already mounts a Secret from reading that file. Secret reference policies must be explicitly designed rather than assuming PSS Restricted acts as a Secret ACL.

## 23. Mutation, Exceptions, and Policy Failure: Hard but Mandatory Tests

### 23.1. Mutation Can Change the Outcome

The admission chain may add default values, sidecars, ServiceAccount token projections, or modify the PodSpec. A policy unit test taking input YAML may produce a different outcome than the post-mutation object.

Minimum tests:

1. **Before mutation:** raw manifest missing `securityContext`.
2. **After mutation:** object fully defaulted/injected.
3. **Validation:** rules inspect the intended final state and do not let newly injected sidecars slip past checks.
4. **Runtime:** final Pod spec and process state satisfy security criteria.

Understand admission controller ordering and webhook reinvocation semantics for your version. Do not rely on an assumed webhook ordering to claim there is no bypass.

### 23.2. Exceptions Can Turn into Policy Bypasses

An exception for a host-monitoring DaemonSet might require `hostPath` or special capabilities. Test that:

- Only approved workloads in a dedicated namespace/node pool receive the exception.
- Identities cannot spoof owners or attach fake labels to claim an exemption.
- Expired exceptions are revoked; out-of-scope workloads remain DENIED.
- Admission/exemptions in other namespaces are unaffected.
- Changes to image digest, ServiceAccount, or role trigger re-review.

Never downgrade an entire application namespace to `Privileged` just because one system agent needs elevated permissions.

### 23.3. Webhook Failures: Fail or Ignore?

In validating/mutating webhooks, `failurePolicy: Fail` generally causes requests to be rejected when the webhook fails under API conditions, whereas `Ignore` may let requests proceed despite webhook errors. The final outcome still depends on other admission checks.

**Never intentionally trigger webhook timeouts in production.** Test in an isolated test cluster with HA/rollback mechanisms, measuring which requests are rejected or allowed when the verifier is unresponsive. Availability testing is part of policy security: fail-closed improves security, but must be operated without causing widespread outages.

### 23.4. Dry-Run with Admission Webhooks

Webhooks must declare `sideEffects` compatible with dry-run, such as `None` or `NoneOnDryRun` depending on the mechanism. If a webhook does not support dry-run, the API server may reject the request **because dry-run is unsafe**, not because the Pod violated a rule. Classify that outcome as a setup error/inconclusive—never record it as a negative test PASS.

## 24. Runtime Validation After Admission Testing

Create only the **valid Pod** `good-pod.yaml` on the test cluster, after dry-runs pass and lab resource usage is permitted:

```bash
kubectl apply -f good-pod.yaml

kubectl -n deployment-policy-lab wait \
  --for=condition=Ready pod/policy-good --timeout=120s

kubectl -n deployment-policy-lab get pod policy-good -o wide

kubectl -n deployment-policy-lab exec policy-good -c app -- sh -c '
  id
  grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/1/status
'
```

Expected on a supported Linux runtime:

- UID/GID is 10001.
- `NoNewPrivs: 1`.
- Effective/bounding capability sets match drop ALL.
- No writable root filesystem outside designed mounts.

**Warning:** `kubectl exec` requires the tester to have `pods/exec` RBAC permission; if lacking permission, record `NOT_RUN` for runtime inspection rather than arbitrarily requesting admin privileges. Pod Ready may fail due to image pull/registry/network/kubelet issues even when admission succeeded; such errors are not PSS regressions.

### 24.1. Cross-Check Three Sources of Evidence

| Source | Question Answered |
| --- | --- |
| Manifest in Git | Which configuration did the developer **intend** to deploy? |
| PodSpec stored by API server | Which configuration did mutation/defaulting/admission **accept**? |
| Linux process/CRI runtime state | Which privileges did the kernel/runtime **actually enforce**? |

If they disagree, open an investigation ticket: mutating admission, deployment automation, runtime defaults, node configuration, or even cluster compromise. Never silently edit the manifest to hide inconsistent evidence.

### 24.2. Proper Resource Cleanup

```bash
kubectl -n deployment-policy-lab delete pod policy-good \
  --ignore-not-found

# Delete namespaces only if you created them and confirmed
# no one else's resources are inside:
# kubectl delete namespace deployment-policy-lab
# kubectl delete namespace deployment-warn-lab
```

Do not delete shared namespaces, and never run `kubectl delete pods --all` or `kubectl delete ns --all`. Negative Pods were never created because only server-side dry-run was used.

## 25. Designing a CI/CD Security Gate Without Masking Results

A standard pipeline can follow:

```text
Source + Deployment manifest
  ↓
Render Helm/Kustomize per environment
  ↓
Schema/lint + unit policy tests (good/deny fixtures)
  ↓
Image SBOM/CVE/provenance/signature verification
  ↓
API admission integration against a real test namespace
  ↓
Controller rollout + runtime tests for benign Pods
  ↓
Promote digest + apply production policy
  ↓
Runtime monitoring, drift detection, and incident response
```

### 25.1. "GO" Gate Criteria

- All valid positive fixtures are accepted.
- All negative fixtures are rejected **by the right rule**, not merely a nonzero exit.
- Zero `INCONCLUSIVE` outcomes from RBAC, policy engine unavailability, wrong test namespace, or webhook dry-run errors.
- Policy binding/version/scope verified in the test cluster.
- Image digest, provenance, signature, and CVE exceptions are in an approved state.
- Controller/Pod/runtime tests passed where applicable.
- Exceptions reviewed and do not expand permissions out of scope.
- Test run evidence recorded with commit, tool version, Kubernetes context, and timestamp.

### 25.2. "NO-GO" Gate Criteria

- Any negative fixture is accepted.
- Any positive fixture is rejected by policy without an approved exception.
- Script inspects only exit codes without checking the denial reason.
- Webhook fails open or engine status is unknown when fail-closed is required.
- Unverified image digest, or admission policy not bound to the target namespace.
- Tests use namespace labels/enforcement differing from the target release environment.
- CI job lacks permissions needed to test yet reports PASS.
- No rollback/runbook exists if a policy causes a deployment incident.

### 25.3. Avoid Turning Test Fixtures into Sensitive Data

Do not use production Secrets in dummy manifests. When testing secret reference policies, use dummy names/materials only; credential values are unnecessary. Block logging full PodSpecs containing env secrets in CI logs or admission errors, especially when policy engines log request bodies.

## 26. Test Reporting and Coverage Matrix

Sample evidence table:

| Field | What to Record |
| --- | --- |
| Run ID / commit SHA | Code/policy version and run date |
| Cluster context | Test cluster, namespace, Kubernetes/PSS version |
| Policy | Name, version, binding, enforcement action |
| Test ID | P-01, N-01... |
| Input fixture | Path/commit of secret-free manifest |
| Operation/identity | CREATE/UPDATE; permission-verified principal |
| Expected | ALLOW/DENY/WARN/AUDIT |
| Actual | Decision, policy ID, denial reason, exit code |
| Outcome | PASS / FAIL / INCONCLUSIVE |
| Artifact | CI report, policy engine decision/audit metadata |
| Owner | Person handling FAIL or approving exception |

### 26.1. Minimum Coverage

You do not need an infinite number of tests, but you must have **at least one positive test per allowed deployment path** and negative tests for every key rule. Whenever code/policies change, add fixtures reflecting past incidents or bugs.

Track:

- Percentage of rules with both positive and negative fixtures.
- Number of bypasses/false positives caught via regression.
- Rate of `INCONCLUSIVE` outcomes caused by test infrastructure.
- Count of open/expired exceptions and affected namespace scope.
- Time from policy change to integration test PASS/FAIL.
- Drift between Git manifests, admission state, and runtime.

Avoid the "100% tests PASS" KPI if tests lack negative cases or count every denial as a PASS.

## 27. Symptom-Based Troubleshooting

| Symptom | Common Cause | How to Classify and Handle |
| --- | --- | --- |
| Good fixture `Forbidden` | Missing RBAC permission or blocked by another policy | Check caller identity, `can-i`, rule/message; do not blindly label false positive |
| Bad fixture accepted | Namespace not enforcing, scope/version mismatch, or exemption | Inspect labels/bindings/operations; treat as policy failure |
| Bad fixture rejected for invalid YAML | Schema or manifest rendering error | INCONCLUSIVE for security; fix the fixture |
| Bad fixture rejected by quota | ResourceQuota, LimitRange, or other policy | INCONCLUSIVE for the rule under test |
| Server dry-run rejected due to side effects | Webhook does not support dry-run | Fix test environment/webhook contract; do not count as policy PASS |
| Deployment accepted yet Pods not created | Admission at Pod CREATE, or scheduling/image pull failure | Check ReplicaSet events/Pod create denial; separate causes |
| Pods run despite `warn=restricted` label | Warn is not enforce | Enable enforce per plan after remediating violations |
| Controller creates no Pods for a long time | Admission denial, quota, scheduling, registry, or missing permissions | Read events and controller status; do not lump causes together |
| OPA unit tests pass yet admission fails | Different Rego input adapter, binding, webhook, or defaulting/mutation | Run integration tests against the real engine |
| Image passes prefix check yet is untrusted | Mutable tag, unpinned digest, missing signature verification | Verify artifact digest/provenance |
| Lab PSS tests differ across clusters | Policy version, OS, exemptions, distribution | Pin versions; record cluster context and constraints |
| Mutation injects an unchecked sidecar | Rule only scans app containers | Add init/sidecar/ephemeral coverage and inspect final Pod |
| New policy causes CI/production outage | Fail-closed without HA/exception plan | Roll back via approved process; restore policy engine |
| `kubectl auth can-i --as=...` returns `cannot impersonate` | Tester lacks impersonation permission | Do not infer denial for target identity; use an authorized tester |

## 28. Monitoring Policy Enforcement Post-Deployment

CI testing is only a point-in-time snapshot. While the cluster is running:

- Monitor API audit/admission metrics for Pod denials by policy ID, namespace, and owner; never log Secret values.
- Alert if `pod-security.kubernetes.io/enforce` is downgraded to `warn` or removed, or if policy bindings/exemptions are edited.
- Audit changes to `ValidatingAdmissionPolicy`, webhooks, Kyverno/Gatekeeper policies, `failurePolicy`, and trust roots.
- Track drift in image digests, `SecurityContext`, `hostPath`, ServiceAccounts, runtime capabilities, and node pools.
- Detect webhook timeouts/failures and sudden spikes in rejected requests.
- Accurately separate policy DENY rates from operational errors.
- Periodically review exceptions; revoke unneeded or expired ones.
- Inspect paths that bypass normal Pod admission, such as static Pods read by kubelet from node-local manifests; protect the node filesystem and corresponding administrative access.
- Run chaos/failure tests in a lab cluster to verify fail-open/closed and recovery without disrupting production availability.

**API policies do not replace kernel isolation:** continue observing runtime processes, seccomp/LSM, CNI enforcement, Secrets access, and node compromise signals.

## 29. When a Policy Bypass or Disabled Rule Is Detected

Short runbook:

1. **Freeze promotion:** stop advancing unverified manifests/digests into sensitive environments.
2. **Identify the bypass path:** resource kind, namespace, policy ID, binding, operation, identity, timestamp, and image digest.
3. **Classify:** logic false negative, rule mismatch, admission disabled/fail-open, mutation, controller gap, or node/static Pod path.
4. **Preserve evidence:** test fixtures, audit metadata, policy config, and controller/Pod status; do not print Secret values.
5. **Scope affected workloads:** inventory Pods created during the bypass window, Secret mounts, and node placement.
6. **Mitigate:** fix/enable policy enforcement, narrow exceptions and RBAC, and block non-compliant image digests or workloads per procedure.
7. **Assess credentials/nodes:** if privileged/`hostPath`/runtime socket access occurred, investigate blast radius to the host and co-located Pods; rotate Secrets if potentially exposed.
8. **Add regression fixture:** reproduce the exact bypass path as a repeatable negative case.
9. **Run the full matrix:** positive tests to avoid outage, negative tests to confirm blocking, plus integration and runtime checks.
10. **Owner review:** root cause, exception limits, runbook updates, and re-verification deadline.

Do not declare the system safe merely because the policy YAML in Git was fixed; verify that the **deployed policy is actively enforcing** and that previously violating workloads have been remediated.

## 30. Pre-Release Testing Checklist

### Policy and Test Design

- [ ] Policy ID/version, scope, resource kinds, operations, and owner are clearly defined.
- [ ] Every critical rule has **positive** and **negative** tests.
- [ ] Boundary, missing-field, sidecar/init/ephemeral, and exception cases are covered.
- [ ] Fixtures contain no real credentials or customer data.
- [ ] Each negative test alters only one factor from the valid fixture whenever possible.
- [ ] Test oracles verify the right policy/rule denial, not just the exit code.

### Integration and Admission

- [ ] Tests distinguish client dry-run from server dry-run.
- [ ] Test namespace has the expected `enforce/warn/audit` labels and version.
- [ ] Test principal holds necessary permissions; RBAC errors are not counted as policy denials.
- [ ] Policy engine/bindings/exceptions function in the test cluster.
- [ ] Admission webhooks are dry-run compatible, and `failurePolicy` is tested in an appropriate environment.
- [ ] `CREATE`/`UPDATE` requests and controller→Pod paths are verified separately.
- [ ] Evidence shows which Pods were accepted and that no negative Pods were created.

### Runtime, Supply Chain, and Operations

- [ ] Image digest, signature, provenance, SBOM, and CVE exceptions are verified per policy.
- [ ] Valid Pods are test-run on appropriate Linux nodes when needed.
- [ ] Post-admission `SecurityContext` matches runtime UID/capabilities/`NoNewPrivs`.
- [ ] `NetworkPolicy` has connectivity tests, not just object existence checks.
- [ ] ServiceAccount/Secret references and exec/debug permissions are tested independently.
- [ ] CI clearly distinguishes PASS/FAIL/INCONCLUSIVE and does not fail open when the engine is unavailable.
- [ ] Policy changes, exemptions, and namespace label drift are monitored/audited.
- [ ] Rollback, incident response, and exception approvers are in place.
- [ ] Lab namespaces are cleaned up after confirming ownership.

## 31. Scenario Exercises and Self-Check Questions

**Scenario A:** A `privileged: true` manifest returns HTTP 403 because the user cannot create Pods. Has the negative test passed?  
*No.* That is an authz error; test using a principal permitted to create Pods and confirm the denial comes from PSA/the target policy.

**Scenario B:** A violating Deployment is accepted by the API during dry-run. Can we conclude PSA is broken?  
*No.* Consider resource/operation scope; PSS `enforce` on Pod creation does not directly reject every Deployment object. Test the corresponding Pod fixture and controller behavior.

**Scenario C:** A namespace has `warn=restricted`, and a violating Pod is accepted with a warning. Is the policy misconfigured?  
*Not necessarily.* Warn does not mean deny; if blocking is the goal, `enforce` or another policy is required.

**Scenario D:** Rego unit tests deny as expected, yet `kubectl apply --dry-run=server` still allows the request. What causes should be investigated?  
Policy not installed/bound, wrong `matchConstraints`, engine unavailable/fail-open, post-mutation input differences, uncovered operation/subresource, or CI test not equivalent to admission.

**Scenario E:** An image is signed, yet the Pod uses a mutable tag. Why does risk remain?  
The verified signature/digest may not match the final artifact pulled by the node; pin digests and verify identity/provenance and registry behavior.

**Self-Check Questions:**

1. How do positive tests differ from negative tests?
2. Why can a policy deny test returning a nonzero exit code still be INCONCLUSIVE?
3. What are a false positive and a false negative in admission policy?
4. Why must `--dry-run=server` be used to test PSA rather than `--dry-run=client`?
5. Do `warn` and `audit` automatically block violating Pods?
6. Why does a signed Pod image still need CVE scanning and provenance checks?
7. Does PSS Restricted check workload-level Secret references?
8. Why must a policy be tested against both `initContainers` and `ephemeralContainers`?
9. Does Deployment acceptance prove future Pods will be accepted?
10. Why must mutation/defaulting be inspected before evaluating final policy state?
11. If a webhook does not support dry-run and causes a test rejection, does that count as a rule DENY PASS?
12. When an admission policy changes from `Deny` to `Warn`, which tests must change expected results?
13. Should a privileged Pod be created for real in production to test denial?
14. Which three sources of evidence must be cross-checked to confirm runtime security?
15. What should be done when a negative fixture that used to be blocked is now accepted?

**Summary answers:** (1) valid ALLOW, violating DENY; (2) could be RBAC/schema/network error; (3) wrongly blocking valid workloads and wrongly allowing violations; (4) client does not run server admission; (5) no; (6) they address different trust goals; (7) not by default; (8) to avoid missing container paths; (9) no; (10) final object can differ from raw YAML; (11) no, must classify properly; (12) negative DENYs may now accept with warning, so gate appropriately; (13) no; (14) Git manifest, final PodSpec, runtime state; (15) halt promotion, investigate scope/binding/exemption, fix, and add regression test.

## 32. Authoritative References for Implementation and Verification

Cross-check these official sources against your cluster's **Kubernetes/OPA/policy engine version**:

- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted levels and OS-specific requirements.
- [Kubernetes: Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — `enforce`, `warn`, `audit`, and policy versions.
- [Kubernetes: Configure Pod Security Admission](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/) — setting labels and testing namespaces.
- [Kubernetes: Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — decision points in the API server.
- [Kubernetes: Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — webhooks, dry-run, `sideEffects`, and `failurePolicy`.
- [Kubernetes: ValidatingAdmissionPolicy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) — CEL, policy bindings, and `validationActions`.
- [Kubernetes: RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — authorization and reasons requests are rejected.
- [Kubernetes: SecurityContext](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — runtime controls and Linux process verification.
- [Open Policy Agent: Policy Testing](https://www.openpolicyagent.org/docs/policy-testing/) — unit tests, Rego, and CI workflows.
- [Kyverno: Testing Policies](https://kyverno.io/docs/kyverno-cli/usage/test/) — testing policies/fixtures by CLI version.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/) — Constraints and policy-as-code enforcement.
- [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — protecting and classifying API audit events.

## 33. Key Takeaways

**Deployment policy testing must prove both sides: valid workloads are allowed, and violating workloads are blocked by the right policy.** A nonzero exit code is not security evidence by itself; a policy YAML in Git does not prove admission enforcement; and a passing server-side dry-run does not prove safe runtime execution. Use fixtures with explicit expected decisions, positive/negative/boundary/exception/failure tests, compare client/offline/server/controller/runtime layers, record evidence by rule ID/version, and halt promotion on any `FAIL` or `INCONCLUSIVE` result. Only when a policy is reproducibly testable, never leaks secrets, and has clear ownership, rollback, and monitoring is it a trustworthy deployment control.
