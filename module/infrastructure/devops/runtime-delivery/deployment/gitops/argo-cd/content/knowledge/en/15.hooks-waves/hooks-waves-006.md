# Designing Pre- and Post-Deployment Check Jobs

## 1. A Check Job Must Answer a Specific Question

A Job that only runs `echo passed` and exits successfully can illustrate a hook phase, but it does not prove a release works. A deployment check must clearly define what system it observes, from where, and what result is acceptable.

For example, after rollout, a Job calls an internal Service, requires HTTP 200, and checks that a release marker matches the newly deployed version. This check is stronger than merely seeing a Pod Ready, yet it still does not verify external access through an Ingress or all user business flows.

Before deployment, a Job can verify an existing dependency or a compatibility condition. It cannot by default check a Service that is only created at a later stage of the very first install.

This lesson guides designing Job contracts, time limits, permissions, and evidence. The lab builds an internal HTTP Service, runs a PostSync smoke test, and then adds a PreSync check for an upgrade run.

## 2. Write the Contract Before Writing the Manifest

| Design question | Example contract for the lab |
|---|---|
| What is checked? | Internal HTTP Service of the lab application |
| Called from where? | Job Pod in the same namespace |
| Which method? | Non-mutating GET |
| When does it succeed? | HTTP 200 and body contains the exact expected marker per chosen rule |
| How many attempts? | At most 6 requests at the script layer |
| How long does each request wait? | 2-second connect timeout, 5-second total transfer limit |
| On failure? | Log error code/category then exit non-zero |
| Does it mutate data? | No |
| Where is evidence stored? | Job/Pod status, logs, and operation details |

For real systems, add test data, tenant/account details, API version, idempotency, and cleanup procedures if there are write effects. Do not use real user accounts to perform transactions indistinguishable from real business activity.

Avoid vague contracts like "endpoint responds." A redirect to a login page may prove networking works without proving the business API works. An HTTP 200 from an old release does not prove the new release is being served either.

Criteria must be clear enough for an operator to explain why the Job succeeded or failed without guessing from script internals.

## 3. Choose PreSync or PostSync Based on Real Dependencies

| Need | Phase consideration |
|---|---|
| Verify an existing dependency before rollout | PreSync may fit |
| Check a new Service created only on initial install | Do not call it from PreSync by default |
| Verify the newly rolled-out release via Service | PostSync may fit |
| Need a gate inside the deployment stage | Consider Sync hooks and waves in required order |
| Collect info when an operation fails | Dedicated role of SyncFail or observability systems |

PostSync is processed after Sync succeeds and corresponding health conditions are met. A PreSync failure can block applying the main manifests. Hook phases and mechanics are described in [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Both Job types still have their own dependencies: namespace, image, DNS, network policies, ServiceAccount, Secrets, or CAs if used. Things needed by PreSync must be ready beforehand per bootstrap design.

A precheck may be valid on an upgrade yet invalid on a fresh install. Express those two flows explicitly instead of returning a fake success when the Service does not exist yet just to get the first install through.

## 4. Readiness and Smoke Tests Cover Different Layers

A readiness probe helps Kubernetes determine whether a Pod is ready to receive traffic per the configured check. A post-deployment check Job can additionally observe the path through DNS, Service, routing, or an application function.

For example, readiness returning 200 on localhost shows the process serves that endpoint inside the Pod. A Job calling the Service name also exercises internal routing. Still, it does not replace external checks from outside the cluster through load balancers, TLS, and user authentication layers.

| Check source | What it can prove by design |
|---|---|
| Deployment/Pod status | Rollout progress and controller state |
| Readiness probe | Traffic-receiving readiness of each Pod |
| Job calling Service | An internal access path from the Job's location |
| External check outside cluster | Corresponding user access path |
| Data/business check | Correctness of chosen tasks and data states |

Do not overload readiness probes by running a full integration test suite on every probe. Conversely, a post-rollout smoke test should not merely repeat the exact same check the probe already runs if the goal is additional evidence.

Read how readiness affects Services in [Kubernetes probes documentation](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/). For custom Argo CD health checks, identify the contract the health script actually reflects.

## 5. Design Timeouts and Retries Across Multiple Layers

A hanging request can keep a Job running far longer than expected if you only set a retry count without bounding each request. Conversely, a Job deadline that is too short may expire before the image is pulled and the Pod gets a chance to run.

| Limit layer | Example in this lesson |
|---|---|
| HTTP request | Connect timeout 2s, max time 5s |
| Script loop | Up to 6 attempts, 3s wait between attempts |
| Job | `activeDeadlineSeconds` 120, `backoffLimit` 0 |
| Argo CD operation | No automatic retry in the lab run |
| Client | CLI wait timeout, tracked separately |

With the lab script limits, the request and sleep portions have their own calculation budget; the Job deadline also accounts for other operational factors under Kubernetes mechanics. Do not use a simple addition as a guarantee of when the operation finishes.

`activeDeadlineSeconds` sits in the Job `spec` and bounds Job activity. `backoffLimit` controls Pod retries by the Job controller, separate from Argo CD's retry. See [Kubernetes Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

If the script, curl, Job, and Argo CD all retry multiple times, the total number of requests can exceed expectations. Choose the retry layer intentionally and document the others. Retries only fit tasks that are repeatable by contract; they do not fix a wrong expected value.

## 6. Job Permissions Matching the Work Needed

A Job that only calls an HTTP Service does not need a Kubernetes API token to do so. You can set `automountServiceAccountToken: false` on the Pod template. If the Job genuinely needs the API, use a dedicated ServiceAccount with permissions scoped to the required verbs, resources, and namespace.

Do not grant `cluster-admin` to a smoke test just because the script uses `kubectl` or runs under Argo CD. Permissions Argo CD uses to create the Job and permissions the program inside the Job uses are two separate layers. Kubernetes describes how to disable automatic API credential mounting at [Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

For authenticated endpoints, use Secrets or the environment's credential mechanism, scoping permissions and lifetimes. Do not place tokens in URLs, Git, or logs. A script with shell tracing enabled can accidentally print sensitive values.

Network policies must also be reviewed for required flows: DNS and the check target. A Job without an API token can still make network requests per namespace policies. Do not infer a single security field restricts all forms of access.

The lab uses non-root execution, a read-only root filesystem, and an emptyDir volume for responses. These fit the sample script, though compatibility with cluster images and policies still needs checking.

## 7. Choose Non-Sensitive Endpoints and Evidence

For a namespaced Service, Pod DNS names and search paths depend on the namespace and cluster DNS configuration. The lab uses `check-demo.check-lab.svc` from a Pod inside the cluster; do not treat `cluster.local` as a hard-coded domain across all environments. See [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

If HTTP redirects, proxies, or caches are present, decide explicitly whether they belong in the check path. The lab script does not follow redirects and requires HTTP 200. It bypasses environment proxies for internal requests to avoid testing the wrong path accidentally.

Logs should include attempt number, error category, HTTP status code, and contract conclusion. There is no need to print the entire response body or headers to prove a mismatch, especially when real data may be sensitive.

A Job using GET must also confirm that the target endpoint truly has no side effects in the application. Do not rely solely on HTTP method names if an API is unusually designed.

A release marker is useful evidence for a test exercise, not an artifact signature or an identifier of all dependencies. For real applications, choose a version signal with a clear contract and avoid exposing unnecessary details.

## 8. Lab Environment and Operation Policy

Use an existing `check-lab` Application pointing to the Git directory `labs/deployment-check`, with destination namespace `check-lab` already created. The Application uses manual sync, has no other hooks, and has no external automation modifying the same resources.

During this learning run, disable automatic operation retries:

```yaml
spec:
  syncPolicy:
    retry:
      limit: 0
```

This is a config snippet; keep existing source/destination and other fields. If the Application is managed via Git/ApplicationSet, update the authoritative source and verify the live spec.

The contexts `lab-argocd` and `lab-cluster` are illustrative names to replace with real values. Sync commands in this lesson create a Deployment, Service, and Jobs in your lab cluster when executed.

The example uses `hashicorp/http-echo:1.0.0` as a simple server and `curlimages/curl:8.12.1` as the check tool. These are versioned illustrative inputs, not a claim that they are the newest choices for your environment. Prepare mirrors/digests or cluster-approved images before testing; the check image needs `/bin/sh`, `curl`, `cat`, and `sleep`.

Refer to how the server accepts `-listen` and `-text` in [HashiCorp's http-echo](https://github.com/hashicorp/http-echo), and the container source at [curl-container](https://github.com/curl/curl-container). Do not install packages from the Internet every time a hook runs to compensate for an image missing required tools.

## 9. Create the Lab Deployment and Service

Create `workload.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: check-demo
  namespace: check-lab
spec:
  replicas: 1
  progressDeadlineSeconds: 120
  selector:
    matchLabels:
      app: check-demo
  template:
    metadata:
      labels:
        app: check-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: server
          image: hashicorp/http-echo:1.0.0
          args:
            - -listen=:8080
            - -text=release-a
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 1
            periodSeconds: 2
            timeoutSeconds: 1
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 32Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: v1
kind: Service
metadata:
  name: check-demo
  namespace: check-lab
spec:
  selector:
    app: check-demo
  ports:
    - name: http
      port: 8080
      targetPort: http
```

The server simply replies with the marker string over HTTP. Changing `-text` in the Pod template in a later run creates a clear workload change, rather than expecting a modified ConfigMap to reload the process automatically.

The Service is internal only; the lab creates no Ingress or LoadBalancer. Readiness uses the same server endpoint to decide whether the Pod is ready for traffic per probe, while the Job additionally verifies the exact marker through the Service.

Ensure selectors/labels match. If the server is not ready yet, PostSync not running yet can be the right behavior; investigate the workload before editing the hook.

## 10. PostSync Job with Clear Contract and Bounds

Create `post-check.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: release-postcheck
  namespace: check-lab
  annotations:
    argocd.argoproj.io/hook: PostSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    metadata:
      labels:
        app: release-check
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        fsGroup: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: check
          image: curlimages/curl:8.12.1
          command: ["/bin/sh", "-c"]
          env:
            - name: CHECK_URL
              value: http://check-demo.check-lab.svc:8080/
            - name: CHECK_MODE
              value: release
            - name: EXPECTED_MARKER
              value: release-a
          args:
            - |
              set -u
              : "${CHECK_URL:?CHECK_URL is required}"
              : "${CHECK_MODE:?CHECK_MODE is required}"
              case "$CHECK_MODE" in
                availability) ;;
                release) : "${EXPECTED_MARKER:?EXPECTED_MARKER is required}" ;;
                *) echo "invalid CHECK_MODE"; exit 2 ;;
              esac

              body_file=/work/response-body
              attempt=1
              while [ "$attempt" -le 6 ]; do
                if http_code="$(curl -q \
                  --silent --show-error --fail \
                  --noproxy '*' \
                  --connect-timeout 2 --max-time 5 --retry 0 \
                  --output "$body_file" --write-out '%{http_code}' \
                  "$CHECK_URL")"; then
                  if [ "$http_code" = "200" ]; then
                    if actual="$(cat "$body_file")"; then
                      if [ "$CHECK_MODE" = "availability" ]; then
                        if [ -n "$actual" ]; then
                          echo "check passed: HTTP 200 with nonempty body"
                          exit 0
                        fi
                      elif [ "$actual" = "$EXPECTED_MARKER" ]; then
                        echo "check passed: expected release marker"
                        exit 0
                      fi
                      echo "attempt=$attempt result=content-contract-mismatch"
                    else
                      echo "attempt=$attempt result=response-read-error"
                    fi
                  else
                    echo "attempt=$attempt result=unexpected-http-code code=$http_code"
                  fi
                else
                  curl_rc=$?
                  echo "attempt=$attempt result=request-error curl_exit=$curl_rc"
                fi
                if [ "$attempt" -lt 6 ]; then
                  sleep 3
                fi
                attempt=$((attempt + 1))
              done
              echo "check failed: bounded attempts exhausted"
              exit 1
          resources:
            requests:
              cpu: 10m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: work
              mountPath: /work
      volumes:
        - name: work
          emptyDir:
            sizeLimit: 1Mi
```

The script checks both the HTTP status code and the content per mode. In `release` mode, the body after shell command substitution must equal the marker; trailing newlines are stripped by shell rules. This rule suffices for the lab echo server, not as a general parser for JSON or binary data.

`--fail` makes HTTP errors of 400 and above exit non-zero, yet the script still checks for `200` so redirects are not mistakenly accepted. Curl does not retry on its own here; the script loop controls the six requests. `--connect-timeout` and `--max-time` have distinct roles per [curl man page](https://curl.se/docs/manpage.html).

The response file is saved to the temporary volume and read upon a successful request; the script does not print the body to logs. The read-only root filesystem still works because writable space is provided at `/work`. Do not append `|| true` at the end to hide failure results.

The hook uses a fixed name and `BeforeHookCreation` so it re-runs via Argo CD lifecycle. Do not add TTL on the first run because you need to keep the Job/Pod/logs for observation before the next creation.

## 11. Run A: Rollout and Verify the Right Marker

Commit/push both `workload.yaml` and the PostSync Job, and record revision A. Before syncing, review target manifests, destination, and operation policy:

```sh
argocd app get check-lab --argocd-context lab-argocd --refresh
argocd app manifests check-lab --argocd-context lab-argocd
argocd app diff check-lab --argocd-context lab-argocd
argocd app sync check-lab --argocd-context lab-argocd
argocd app get check-lab --argocd-context lab-argocd --show-operation
```

After the operation runs, inspect the workload and hook:

```sh
kubectl --context lab-cluster -n check-lab get deployments,services,jobs,pods
kubectl --context lab-cluster -n check-lab get job release-postcheck -o yaml
kubectl --context lab-cluster -n check-lab logs job/release-postcheck
```

Expect the Deployment to roll out properly, the Service to have ready backends, the PostSync Job to be Complete, and logs to confirm the marker. If the Job has not been created yet, inspect health/operation to see what the earlier stage is waiting on.

If the Job is Pending or the container fails to start, there is no evidence the HTTP script ran yet. If logs report `request-error`, distinguish DNS, connectivity, timeout, or HTTP errors using curl messages and underlying infrastructure state.

Success on this run only proves an internal path returns marker A under test conditions. The lab does not cover external user paths, authentication, or databases.

## 12. Run B: Verify That Wrong Markers Are Detected

Keep the server at `release-a`, and change only `EXPECTED_MARKER` on the PostSync Job to `release-does-not-exist`. Commit/push B, verify the rendered output reflects only that change, then sync the full Application.

Expect the script to get HTTP 200, fail the content contract, try a bounded number of times, and exit non-zero. Inspect the operation and new Job logs:

```sh
argocd app get check-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n check-lab get job release-postcheck -o yaml
kubectl --context lab-cluster -n check-lab logs job/release-postcheck
kubectl --context lab-cluster -n check-lab get deployment check-demo -o yaml
```

Results must distinguish a healthy workload from a failed smoke test. The operation can fail in PostSync while the Deployment continues serving A; there is no mechanism that automatically changes the workload to a different revision simply because the expected marker was wrong.

An intentional negative test confirms the check actually catches contract errors. If it still reports success, check the revision, Job UID, rendered script, and expected value instead of assuming the test is strong enough.

Save logs before the next sync because the old hook may be deleted by lifecycle. Then change expected back to `release-a`, commit/push C, and sync again to re-verify the success path before adding a precheck.

## 13. Adding a PreSync Check for an Upgrade Run

Add PreSync only after the baseline Service exists and run C is stable. The goal here is to confirm the existing Service is reachable from a Job before rolling out the new version, not to check the new release that has not been deployed yet.

Copy the entire `post-check.yaml` Job manifest to `pre-check.yaml` in the source. Keep the script, limits, and security context, and change only these exact fields:

| Field | Value for new Job |
|---|---|
| `metadata.name` | `release-precheck` |
| `metadata.annotations.argocd.argoproj.io/hook` | `PreSync` |
| Env `CHECK_MODE` | `availability` |
| Env `CHECK_URL` | Same existing internal Service |

In `availability` mode, the script requires HTTP 200 and a non-empty body, without requiring the upcoming release's marker. `EXPECTED_MARKER` can remain in the copy but is unused in this mode; when organizing real manifests, omit unneeded fields to keep the contract readable.

Change the server args in the Deployment to `-text=release-b`. At the same time, change the **PostSync** Job's expected value to `release-b`; keep PostSync mode as `release`. Commit/push D, and inspect manifests to confirm two Jobs with different names and phases exist.

Sync the full Application. Expect PreSync to call the existing Service, then the Deployment to roll out marker B, and then PostSync to verify B. Inspect operation, Job UIDs/status, and individual logs of each Job.

```sh
argocd app get check-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n check-lab logs job/release-precheck
kubectl --context lab-cluster -n check-lab logs job/release-postcheck
```

Do not hardcode expected marker A in the precheck for all future runs: once the system is at B, a repeated operation would be blocked because the old contract no longer holds. Choose criteria suited to upgrade intent and safe re-execution rather than forcing operators to disable checks to proceed.

If you use this manifest set including PreSync for a fresh install into a namespace without the Service yet, the precheck will fail by design. You need a separate bootstrap flow or should enable that check only in upgrade flows where the foundational dependency exists; do not return a fake exit 0 when the Service is missing.

## 14. Maintaining Observability and Handling Failures

| Symptom | Root-cause category to check |
|---|---|
| Job not created yet | Previous phase not finished, operation not running hooks, or target missing Job |
| Pod Pending | Resource quota, scheduling, admission, or volumes |
| ImagePullBackOff | Image/mirror/credentials/CPU architecture |
| DNS error on request | Service name, namespace, DNS, and NetworkPolicy |
| Connection/timeout | Backend, port, Service selector, policy, or dependency |
| Wrong HTTP code | Routing, authentication, redirect, or application error |
| HTTP 200 but wrong marker | Old release, wrong expected value, cache, or unexpected rollout/routing |
| Script passes yet business logic fails | Check contract does not cover that issue |

When details are needed, inspect Pod events/describe along with container logs. Do not confuse check-runner failures with application failures: an unexecutable binary or unwritable filesystem is a Job error to fix before evaluating the endpoint.

Selective sync does not run hooks per Argo CD mechanics. If an operator selects only a Deployment, the result must not be treated as having passed the workflow's precheck/postcheck. See [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

Do not keep an operation waiting forever with an unbounded loop. When a check fails, collect evidence, identify the source of failure, and choose either fix-forward or recovery procedures. A failed PostSync does not automatically undo a rollout or data.

If you decide to fix the Job and re-run, verify the actual revision and repeatable side effects. Do not patch the live Job directly and record that Git already reflects the new criteria.

## 15. Readiness Checklist Before Production Use

A check Job can be considered for real use when operations understands:

1. The exact question and pass/fail criteria the script actually verifies.
2. Appropriate phase behavior for both initial install and upgrades.
3. Environment-accurate endpoints, DNS, network paths, TLS, and credentials.
4. Timeouts, retries at each layer, and impact if the task is re-run.
5. Pod/ServiceAccount permissions and what data may appear in logs.
6. Hook lifecycle, log retention, and how to identify the specific run.
7. Remediation procedures if the workload rolls out but post-deployment checks fail.

A smoke test does not need to replace the entire integration test suite. It needs a valuable contract, execution within the release budget, and evidence an on-call engineer can act upon.

A brief record should note revision, phase, Job/Pod UID, endpoint or contract name, HTTP/error category outcome, timestamp, and configured bounds. With real data, store diagnostic info within appropriate access controls instead of dumping full responses into shared logs.

The lab does not require deleting the namespace or Application. Clean up objects via the managed lifecycle and keep needed evidence before deleting hooks from older runs.

## 16. Self-Check Questions

1. Why is HTTP 200 insufficient to prove which release is currently being served?
2. What dependency problem does a PreSync calling a Service created only in the Sync phase hit on initial install?
3. What distinct evidence do a readiness probe and a Job calling a Service provide?
4. Which layers do connect timeout, max-time, `backoffLimit`, and operation retry control?
5. Why does an HTTP smoke test not need a Kubernetes API token by default?
6. Why do logs not need to print the entire response to prove a mismatch?
7. In run B, does a failed PostSync operation automatically revert the Deployment to the previous revision?
8. Why can a precheck hardcoding marker A fail when repeating an operation after reaching B?
9. What aspects of user paths and real business logic does the lab not verify?

A good check Job has a narrow yet valuable contract, clear deadlines, and traceable outcomes. Choosing the right phase and verifying both success and failure paths makes it a reliable part of the deployment process.
