# Testing in Ephemeral Clusters and Cleaning Up Resources After Runs

## 1. Objectives and Scope

In the **Automated Testing** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson explains how to test a Spring application against real yet short-lived Kubernetes: create a cluster, deploy fixtures, run tests, save evidence, and delete the run's resources.

After this lesson, you will be able to:

- Choose between a dedicated namespace and a dedicated cluster based on the needed isolation level.
- Test DiscoveryClient with the application's own ServiceAccount and RBAC.
- Verify ConfigMaps load into Spring, Secrets reach the container, and Pods report valid readiness.
- Distinguish testing config updates via restart from testing refresh via Configuration Watcher.
- Clean up resources on success, failure, or cancellation signals while preserving meaningful exit codes.
- Identify areas requiring additional verification on the real deployment platform.

The main flow uses **kind**, an isolated namespace per run, an `sck-probe` application, and test Jobs executing inside the cluster. kind runs Kubernetes nodes in containers, making it well suited for integration tests on Docker-equipped runners. [kind documentation](https://kind.sigs.k8s.io/docs/user/quick-start/)

## 2. What Does an Ephemeral Cluster Solve?

A test that only mocks the Kubernetes API can verify response-handling logic, but cannot prove the ServiceAccount is attached properly, the RoleBinding targets the right namespace, the Service selects the right Pods, or the image actually starts.

Conversely, merely succeeding at calling `http://sck-probe:8080` proves only that DNS and the Service route work. It does not prove Spring Cloud Kubernetes DiscoveryClient has permission to read resources or returns the right instances.

This lab requires two independent groups of assertions:

| Group | Required Evidence |
| --- | --- |
| Kubernetes runtime | Deployment is ready, Service reaches the app, probes succeed |
| Spring integration | Bean reads ConfigMap values; application code calls DiscoveryClient and returns exact Pod addresses |

### 2.1. Choosing the Isolation Boundary

| Option | Best Fit | Cleanup Responsibility |
| --- | --- | --- |
| New namespace on a shared cluster | Tests creating only namespaced resources | Delete namespace; track cluster-scoped resources if any |
| Fresh kind cluster per run | Testing RBAC, discovery, configuration; independent parallel runs | Delete exact cluster name, temp kubeconfig, and sidecar processes |
| Ephemeral cluster on a cloud platform | Verifying ingress, cloud load balancers, CSI, or real cloud integrations | Delete both cluster and provisioned cloud resources |

Namespaces cover only namespaced resources. ClusterRoles, ClusterRoleBindings, CRDs, and PersistentVolumes are cluster-scoped; deleting a namespace does not prove those objects were cleaned up. [Kubernetes Namespace Scope](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/)

The example below creates no CRDs, ClusterRoles, or storage volumes. Using a dedicated cluster limits the blast radius of an RBAC misconfiguration or an aborted run.

### 2.2. Lifecycle to Manage

```mermaid
flowchart TD
    A[Create run ID and isolated kubeconfig] --> B[Register cleanup]
    B --> C[Create kind cluster]
    C --> D[Create namespace and deploy app]
    D --> E[Wait for rollout and readiness]
    E --> F[Run test Job v1]
    F --> G[Patch ConfigMap]
    G --> H[Check before and after restart]
    H --> I[Collect evidence]
    C -. error or cancel .-> I
    D -. error or cancel .-> I
    E -. error or cancel .-> I
    F -. error or cancel .-> I
    G -. error or cancel .-> I
    I --> J[Delete namespace then delete cluster]
    J --> K[Verify cluster gone and return exit code]
```

Cleanup must be registered **before the cluster creation command**. Cluster creation can fail after creating part of the node containers.

## 3. Preparing the Spring Fixture

### 3.1. Practice Prerequisites

The files `ci/app-it.yaml`, `ci/smoke-job.yaml`, and `ci/cluster-it.sh` below are files you create in the lab project. All required contents are provided in this lesson.

Script execution environment:

- Linux runner or WSL with Bash; the script does not use PowerShell syntax.
- Dedicated Docker daemon for testing, `kind`, `kubectl`, GNU `timeout`, `envsubst`, `mktemp`, `od`, `tr`, and `grep`.
- Permission to create and delete kind clusters on that daemon.
- A built application image and an image containing `/bin/sh` and `curl`, both available in local Docker.
- Spring Boot, Spring Cloud BOM, Spring Cloud Kubernetes, `kind`, and Kubernetes node image versions pinned in CI config.

Use releases compatible with your project; do not upgrade all dependencies to latest simultaneously. Properties and permissions below should be cross-checked against docs for your **pinned version**, especially when switching between Endpoints and EndpointSlice reading.

Three required script variables:

| Variable | Content |
| --- | --- |
| `APP_IMAGE` | Dedicated tag of the built fixture image, e.g., `sck-probe:it-a1b2c3` |
| `CURL_IMAGE` | Tag of a locally available test image with shell and curl |
| `KIND_NODE_IMAGE` | Node image released for the chosen kind version; preferably pinned with digest |

For the two images loaded via `kind load docker-image`, use local tags pointing to content verified during image preparation. Record image IDs for traceability; even a versioned tag in a registry can be overwritten.

The script uses `imagePullPolicy: Never` for both fixture and test runner: images must be loaded onto nodes before deployment. This also catches image-loading errors immediately. [Loading an Image Into kind](https://kind.sigs.k8s.io/docs/user/quick-start/#loading-an-image-into-your-cluster)

### 3.2. Dependencies and Minimal Application

The app needs the following components with versions managed by your pinned dependency set:

- Spring Boot web starter and Actuator.
- `org.springframework.cloud:spring-cloud-starter-kubernetes-fabric8` for DiscoveryClient.
- `org.springframework.cloud:spring-cloud-starter-kubernetes-fabric8-config` for ConfigMap PropertySource.

Do not add both Fabric8 and the Kubernetes Java Client to the same fixture. This lesson selects Fabric8 and calls `DiscoveryClient` directly from the application without HTTP Discovery Server.

Place the following class in `src/main/java/example/clusterit/LabApplication.java`:

```java
package example.clusterit;

import java.util.stream.Collectors;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;
import org.springframework.context.annotation.Profile;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@EnableDiscoveryClient
public class LabApplication {

    public static void main(String[] args) {
        SpringApplication.run(LabApplication.class, args);
    }

    @RestController
    @Profile("cluster-it")
    @RequestMapping(value = "/it", produces = MediaType.TEXT_PLAIN_VALUE)
    static class ProbeController {

        private final DiscoveryClient discoveryClient;
        private final String revision;
        private final String token;
        private final String podName;

        ProbeController(
                DiscoveryClient discoveryClient,
                @Value("${lab.revision}") String revision,
                @Value("${lab.token:}") String token,
                @Value("${POD_NAME:unknown}") String podName) {
            this.discoveryClient = discoveryClient;
            this.revision = revision;
            this.token = token;
            this.podName = podName;
        }

        @GetMapping("/config")
        String config() {
            return revision;
        }

        @GetMapping("/secret-ready")
        String secretReady() {
            return token.isBlank() ? "missing" : "present";
        }

        @GetMapping("/pod")
        String pod() {
            return podName;
        }

        @GetMapping("/discovery")
        String discovery() {
            return discoveryClient.getInstances("sck-probe").stream()
                    .map(instance -> instance.getServiceId()
                            + "@" + instance.getHost()
                            + ":" + instance.getPort())
                    .sorted()
                    .collect(Collectors.joining("\n"));
        }
    }
}
```

The discovery endpoint genuinely calls `getInstances("sck-probe")`. Tests compare the output against the Kubernetes-assigned Pod IP and port `8080`. Do not declare static instances or mock `DiscoveryClient` in this profile. Discovery starters and APIs are documented in [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

The `/it/*` endpoints serve only fixtures in an isolated test environment. If the project includes Spring Security, configure access permissions for the test runner and probes accordingly; the example assumes no HTTP authentication layer on the fixture.

The `/it/secret-ready` endpoint only verifies the application received a non-empty value. It does not prove the token works against an external system. If business requirements involve authenticating to another service, add a call to a stub or test service capable of validating credentials.

### 3.3. Configuration Profile

Place the following in `src/main/resources/application-cluster-it.properties`:

```properties
spring.application.name=sck-probe
spring.config.import=kubernetes:

spring.cloud.kubernetes.config.name=sck-probe
spring.cloud.kubernetes.config.fail-fast=true
spring.cloud.kubernetes.config.retry.enabled=false
spring.cloud.kubernetes.config.include-profile-specific-sources=false

spring.cloud.kubernetes.secrets.enabled=false
spring.cloud.kubernetes.reload.enabled=false

spring.cloud.kubernetes.discovery.all-namespaces=false
spring.cloud.kubernetes.discovery.use-endpoint-slices=true
spring.cloud.kubernetes.discovery.include-not-ready-addresses=false

management.endpoints.web.exposure.include=health
management.endpoint.health.probes.enabled=true
```

`spring.config.import=kubernetes:` enables the Config Data path; do not enable legacy bootstrap alongside it. Application name and ConfigMap name are set explicitly to avoid accidentally reading another ConfigMap. [Kubernetes PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html), [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html)

The application reads ConfigMaps through the Kubernetes API while receiving its Secret via `secretKeyRef` into environment variable `LAB_TOKEN`. Disabling Secrets PropertySource does not prevent kubelet from injecting the Secret value into the container. It spares the fixture from needing API permissions to list Secrets. [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html)

The main flow does not deploy Configuration Watcher. Legacy reload is explicitly disabled; in-app PropertySource Reload has been marked deprecated, and Spring docs point to Configuration Watcher when dynamic reload is needed. [PropertySource Reload](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/propertysource-reload.html)

## 4. Application Manifest and RBAC

Save the following as `ci/app-it.yaml`. The script substitutes only `APP_IMAGE` and `NS` via `envsubst`.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: sck-probe
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: sck-probe-reader
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "configmaps"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: sck-probe-reader
subjects:
  - kind: ServiceAccount
    name: sck-probe
    namespace: ${NS}
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: sck-probe-reader
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: sck-probe
data:
  lab.revision: "v1"
---
apiVersion: v1
kind: Secret
metadata:
  name: sck-probe-token
type: Opaque
stringData:
  token: "it-only-not-a-real-credential"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: sck-probe
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: sck-probe
  template:
    metadata:
      labels:
        app: sck-probe
    spec:
      serviceAccountName: sck-probe
      automountServiceAccountToken: true
      terminationGracePeriodSeconds: 10
      containers:
        - name: app
          image: ${APP_IMAGE}
          imagePullPolicy: Never
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: cluster-it
            - name: SPRING_CLOUD_KUBERNETES_CLIENT_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: LAB_TOKEN
              valueFrom:
                secretKeyRef:
                  name: sck-probe-token
                  key: token
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 60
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
  name: sck-probe
spec:
  selector:
    app: sck-probe
  ports:
    - name: http
      port: 8080
      targetPort: http
```

Resources omitting `metadata.namespace` are applied by the script with `-n "$NS"`. The RoleBinding still names the ServiceAccount's namespace in `subjects`.

Choices to understand:

- The Role grants read permissions strictly inside the test namespace. The app cannot modify Deployments or list Secrets.
- EndpointSlice permission belongs to API group `discovery.k8s.io`, matching `use-endpoint-slices`. If your version needs Endpoints instead of EndpointSlice, switch both configuration and RBAC consistently.
- The namespace comes from the Downward API and is passed to Spring Cloud Kubernetes rather than relying on a developer machine's namespace.
- `Recreate` with a single replica ensures the fixture has one exact instance when comparing discovery outputs. This choice serves the test; rollout strategies for real apps must be designed separately.

Client read permissions and namespace resolution are covered in [Security Configurations Inside Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html) and [Namespace resolution](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/namespace-resolution.html).

The startup probe gives the JVM time to boot before liveness starts evaluating. Readiness gates inclusion of the Pod in serving endpoints; Pod `Running` phase alone is insufficient. Exposing Actuator endpoints on the same application port lets the test observe the exact HTTP server serving traffic. [Kubernetes probes in Spring Boot](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes), [Kubernetes probe mechanics](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)

## 5. Test Job Inside the Cluster

Save as `ci/smoke-job.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: ${JOB_NAME}
  labels:
    ci.example.com/test: "true"
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  ttlSecondsAfterFinished: 600
  template:
    metadata:
      labels:
        ci.example.com/test: "true"
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: test
          image: ${CURL_IMAGE}
          imagePullPolicy: Never
          env:
            - name: BASE
              value: "http://sck-probe:8080"
            - name: EXPECTED_REVISION
              value: "${EXPECTED_REVISION}"
            - name: EXPECTED_DISCOVERY
              value: "${EXPECTED_DISCOVERY}"
            - name: EXPECTED_POD
              value: "${EXPECTED_POD}"
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 64Mi
          command: ["/bin/sh", "-ec"]
          args:
            - |
              assert_value() {
                path="$1"
                expected="$2"
                attempt=0
                while [ "$attempt" -lt 8 ]; do
                  if actual="$(curl --fail --silent --show-error \
                    --connect-timeout 1 --max-time 2 "$BASE$path")"; then
                    if [ "$actual" = "$expected" ]; then
                      printf 'PASS %s\n' "$path"
                      return 0
                    fi
                  fi
                  attempt=$((attempt + 1))
                  sleep 1
                done
                printf 'FAIL %s\n' "$path" >&2
                return 1
              }

              curl --fail --silent --show-error \
                --connect-timeout 1 --max-time 2 \
                "$BASE/actuator/health/readiness" >/dev/null

              assert_value /it/config "$EXPECTED_REVISION"
              assert_value /it/secret-ready present
              assert_value /it/discovery "$EXPECTED_DISCOVERY"
              assert_value /it/pod "$EXPECTED_POD"
```

This Job does not call the Kubernetes API, so it does not mount a ServiceAccount token. Discovery runs inside the application under the `sck-probe` identity; the test runner only makes HTTP calls.

The limits serve distinct purposes:

| Field or Mechanism | Purpose |
| --- | --- |
| `curl --max-time` | Prevents a single HTTP request from hanging |
| Loop capped at 8 iterations | Allows bounded waiting for convergence |
| `activeDeadlineSeconds` | Bounds total Job runtime, including stalled states |
| `backoffLimit: 0` | Prevents spawning retry Pods that mask test failures |
| `ttlSecondsAfterFinished` | Cleans up finished Jobs after an evidence-retention window |

Kubernetes manages Job runtime limits and states per [Jobs documentation](https://kubernetes.io/docs/concepts/workloads/controllers/job/). TTL begins only once the Job reaches a terminal `Complete` or `Failed` state; it does not clean up hanging Jobs, Deployments, Services, namespaces, or clusters. [TTL for Finished Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/)

An HTTP `500` does not count as success thanks to `curl --fail`. Exact body comparison also prevents an HTTP `200` error page from passing as valid output. None of the checks print Secret values to logs.

## 6. Lifecycle Orchestration Script

Save as `ci/cluster-it.sh`. Run from the lab project root containing the two manifests created above.

```bash
#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

for tool in docker kind kubectl timeout envsubst mktemp od tr grep date; do
  command -v "$tool" >/dev/null || {
    printf 'Missing tool: %s\n' "$tool" >&2
    exit 2
  }
done

: "${APP_IMAGE:?Set APP_IMAGE to the local fixture image tag}"
: "${CURL_IMAGE:?Set CURL_IMAGE to the local curl image tag}"
: "${KIND_NODE_IMAGE:?Set KIND_NODE_IMAGE to a pinned kind node image}"

for image in "$APP_IMAGE" "$CURL_IMAGE" "$KIND_NODE_IMAGE"; do
  [[ "$image" =~ ^[a-zA-Z0-9][a-zA-Z0-9._/:@-]*$ ]] || {
    echo "Invalid image reference" >&2
    exit 2
  }
done

# kind load uses local tagged images in this example.
[[ "$APP_IMAGE" != *@* && "$CURL_IMAGE" != *@* ]]
[[ "${APP_IMAGE##*/}" == *:* && "${CURL_IMAGE##*/}" == *:* ]]
[[ "$APP_IMAGE" != *:latest && "$CURL_IMAGE" != *:latest ]]
[[ -f ci/app-it.yaml && -f ci/smoke-job.yaml ]]

export KIND_EXPERIMENTAL_PROVIDER=docker
RUN_ID="$(date -u +%Y%m%d%H%M%S)-$(od -An -N4 -tx1 /dev/urandom | tr -d ' \n')"
CLUSTER="sck-it-$RUN_ID"
CTX="kind-$CLUSTER"
export NS="sck-it-$RUN_ID"

artifact_root="${ARTIFACT_ROOT:-$PWD/it-artifacts}"
mkdir -p -- "$artifact_root"
artifact_dir="$(mktemp -d "$artifact_root/run.XXXXXXXX")"
work_dir="$(mktemp -d "${TMPDIR:-/tmp}/sck-it.XXXXXXXX")"
export KUBECONFIG="$work_dir/kubeconfig"

cluster_claimed=0
namespace_uid=""

k() {
  timeout 180s kubectl \
    --kubeconfig "$KUBECONFIG" --context "$CTX" \
    --request-timeout=170s "$@"
}

kd() {
  timeout 12s kubectl \
    --kubeconfig "$KUBECONFIG" --context "$CTX" \
    --request-timeout=10s "$@"
}

collect_diagnostics() {
  kd -n "$NS" get deployments,pods,services,jobs -o wide \
    >"$artifact_dir/resources.txt" 2>&1 || true
  kd -n "$NS" get endpointslices -o yaml \
    >"$artifact_dir/endpointslices.yaml" 2>&1 || true
  kd -n "$NS" get events --sort-by=.metadata.creationTimestamp \
    >"$artifact_dir/events.txt" 2>&1 || true
  kd -n "$NS" logs -l app=sck-probe \
    --all-containers=true --prefix=true --tail=200 \
    >"$artifact_dir/app.log" 2>&1 || true
  kd -n "$NS" logs -l app=sck-probe \
    --all-containers=true --prefix=true --previous --tail=200 \
    >"$artifact_dir/app-previous.log" 2>&1 || true
}

finish() {
  local test_rc="$1"
  local cleanup_rc=0
  local namespace_result="NOT_ATTEMPTED"
  local current_uid="" current_owner="" remaining="" containers=""
  trap - EXIT INT TERM
  set +e

  if (( cluster_claimed == 1 )); then
    if [[ -s "$KUBECONFIG" ]] && \
      [[ "$(timeout 5s kubectl --kubeconfig "$KUBECONFIG" \
        config current-context 2>/dev/null)" == "$CTX" ]]; then

      collect_diagnostics

      current_uid="$(kd get namespace "$NS" \
        -o jsonpath='{.metadata.uid}' 2>/dev/null)"
      current_owner="$(kd get namespace "$NS" \
        -o go-template='{{index .metadata.labels "ci.example.com/run-id"}}' \
        2>/dev/null)"

      if [[ -n "$namespace_uid" && "$current_uid" == "$namespace_uid" \
        && "$current_owner" == "$RUN_ID" ]]; then
        if kd delete namespace "$NS" --wait=false \
          >"$artifact_dir/namespace-delete.log" 2>&1; then
          if timeout 70s kubectl --kubeconfig "$KUBECONFIG" \
            --context "$CTX" --request-timeout=65s \
            wait --for=delete "namespace/$NS" --timeout=60s \
            >>"$artifact_dir/namespace-delete.log" 2>&1; then
            namespace_result="DELETED"
          else
            namespace_result="WAIT_FAILED"
          fi
        else
          namespace_result="DELETE_FAILED"
        fi
      else
        namespace_result="SKIPPED_OWNERSHIP_NOT_CONFIRMED"
      fi
    else
      namespace_result="SKIPPED_NO_VERIFIED_CONTEXT"
    fi

    # Always try deleting our dedicated cluster, including partial creation.
    if ! timeout 90s kind delete cluster \
      --name "$CLUSTER" --kubeconfig "$KUBECONFIG" \
      >"$artifact_dir/cluster-delete.log" 2>&1; then
      cleanup_rc=1
    fi

    if remaining="$(timeout 15s kind get clusters \
      2>"$artifact_dir/cluster-list.err")"; then
      if grep -Fxq -- "$CLUSTER" <<<"$remaining"; then
        cleanup_rc=1
      fi
    else
      cleanup_rc=1
    fi

    if containers="$(timeout 15s docker ps -aq \
      --filter "label=io.x-k8s.kind.cluster=$CLUSTER" \
      2>"$artifact_dir/docker-list.err")"; then
      [[ -z "$containers" ]] || cleanup_rc=1
    else
      cleanup_rc=1
    fi
  fi

  # Remove only exact temporary files created by this script.
  rm -f -- "$KUBECONFIG" "$work_dir/app.yaml" "$work_dir/job.yaml" \
    || cleanup_rc=1
  rmdir -- "$work_dir" || cleanup_rc=1

  printf 'test_exit=%s\ncleanup_exit=%s\nnamespace_cleanup=%s\n' \
    "$test_rc" "$cleanup_rc" "$namespace_result" \
    >"$artifact_dir/result.txt" || cleanup_rc=1

  printf 'Artifacts: %s\n' "$artifact_dir"
  printf 'test_exit=%s cleanup_exit=%s\n' "$test_rc" "$cleanup_rc"

  if (( test_rc == 0 && cleanup_rc != 0 )); then
    test_rc=1
  fi
  exit "$test_rc"
}

trap 'finish "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

printf 'run_id=%s\ncluster=%s\nnamespace=%s\napp_image=%s\ncurl_image=%s\nnode_image=%s\n' \
  "$RUN_ID" "$CLUSTER" "$NS" "$APP_IMAGE" "$CURL_IMAGE" "$KIND_NODE_IMAGE" \
  >"$artifact_dir/run.txt"

timeout 15s docker image inspect --format '{{.Id}}' \
  "$APP_IMAGE" "$CURL_IMAGE" >"$artifact_dir/image-ids.txt"

# Refuse a name collision; do not adopt an existing cluster.
existing="$(timeout 15s kind get clusters)"
if grep -Fxq -- "$CLUSTER" <<<"$existing"; then
  echo "Cluster name already exists" >&2
  exit 2
fi

# Set ownership before creation so partial creation is also cleaned.
cluster_claimed=1
timeout 240s kind create cluster \
  --name "$CLUSTER" --image "$KIND_NODE_IMAGE" \
  --kubeconfig "$KUBECONFIG" --wait 120s

[[ "$(timeout 5s kubectl --kubeconfig "$KUBECONFIG" \
  config current-context)" == "$CTX" ]]

timeout 120s kind load docker-image \
  "$APP_IMAGE" "$CURL_IMAGE" --name "$CLUSTER"

k create namespace "$NS"
k label namespace "$NS" "ci.example.com/run-id=$RUN_ID"
namespace_uid="$(k get namespace "$NS" -o jsonpath='{.metadata.uid}')"
[[ -n "$namespace_uid" ]]

envsubst '${APP_IMAGE} ${NS}' \
  <ci/app-it.yaml >"$work_dir/app.yaml"
k -n "$NS" apply -f "$work_dir/app.yaml"

subject="system:serviceaccount:$NS:sck-probe"
[[ "$(k -n "$NS" auth can-i list endpointslices.discovery.k8s.io \
  --as="$subject")" == "yes" ]]
[[ "$(k -n "$NS" auth can-i list configmaps \
  --as="$subject")" == "yes" ]]

expect_denied() {
  local answer="" auth_rc=0
  if answer="$(k "$@")"; then
    echo "Unexpected RBAC permission" >&2
    return 1
  else
    auth_rc=$?
    [[ "$auth_rc" -eq 1 && "$answer" == "no" ]]
  fi
}

expect_denied -n "$NS" auth can-i list secrets --as="$subject"
expect_denied -n kube-system auth can-i list services --as="$subject"

k -n "$NS" rollout status deployment/sck-probe --timeout=150s
k -n "$NS" wait --for=condition=Ready pod \
  -l app=sck-probe --timeout=60s

pod_uid() {
  k -n "$NS" get pods -l app=sck-probe \
    --field-selector=status.phase=Running \
    -o jsonpath='{.items[0].metadata.uid}'
}

run_test_job() {
  export JOB_NAME="$1" EXPECTED_REVISION="$2"
  local pod_ip="" conditions="" deadline=0

  EXPECTED_POD="$(k -n "$NS" get pods -l app=sck-probe \
    --field-selector=status.phase=Running \
    -o jsonpath='{.items[0].metadata.name}')"
  pod_ip="$(k -n "$NS" get "pod/$EXPECTED_POD" \
    -o jsonpath='{.status.podIP}')"
  [[ -n "$EXPECTED_POD" && -n "$pod_ip" ]]
  export EXPECTED_POD
  export EXPECTED_DISCOVERY="sck-probe@$pod_ip:8080"

  envsubst '${JOB_NAME} ${CURL_IMAGE} ${EXPECTED_REVISION} ${EXPECTED_DISCOVERY} ${EXPECTED_POD}' \
    <ci/smoke-job.yaml >"$work_dir/job.yaml"
  k -n "$NS" create -f "$work_dir/job.yaml"

  deadline=$((SECONDS + 150))
  while (( SECONDS < deadline )); do
    conditions="$(k -n "$NS" get "job/$JOB_NAME" \
      --request-timeout=5s \
      -o jsonpath='{range .status.conditions[*]}{.type}={.status}{"\n"}{end}')"

    if grep -q '^Failed=True$' <<<"$conditions"; then
      kd -n "$NS" logs "job/$JOB_NAME" --tail=200 \
        >"$artifact_dir/$JOB_NAME.log" 2>&1 || true
      echo "Test Job failed: $JOB_NAME" >&2
      return 1
    fi

    if grep -q '^Complete=True$' <<<"$conditions"; then
      kd -n "$NS" logs "job/$JOB_NAME" --tail=200 \
        >"$artifact_dir/$JOB_NAME.log" 2>&1
      return 0
    fi
    sleep 2
  done

  kd -n "$NS" logs "job/$JOB_NAME" --tail=200 \
    >"$artifact_dir/$JOB_NAME.log" 2>&1 || true
  echo "Timed out waiting for Test Job: $JOB_NAME" >&2
  return 1
}

before_uid="$(pod_uid)"
[[ -n "$before_uid" ]]
run_test_job smoke-v1 v1

k -n "$NS" patch configmap sck-probe --type=merge \
  -p '{"data":{"lab.revision":"v2"}}'

# Without a refresh mechanism, the existing bean must still expose v1.
run_test_job before-restart v1
[[ "$(pod_uid)" == "$before_uid" ]]

k -n "$NS" rollout restart deployment/sck-probe
k -n "$NS" rollout status deployment/sck-probe --timeout=150s
k -n "$NS" wait --for=condition=Ready pod \
  -l app=sck-probe --timeout=60s

after_uid="$(pod_uid)"
[[ -n "$after_uid" && "$after_uid" != "$before_uid" ]]
run_test_job after-restart v2

printf 'before_uid=%s\nafter_uid=%s\n' \
  "$before_uid" "$after_uid" >"$artifact_dir/pod-uids.txt"
echo "All cluster integration assertions passed"
```

### 6.1. How to Run

After preparing the two local images and selecting a node image compatible with your kind version:

```bash
export APP_IMAGE='sck-probe:it-a1b2c3'

# Replace with the local tag of your verified curl image.
export CURL_IMAGE='curl-it:approved'

# Supply the actual node image pinned in CI.
export KIND_NODE_IMAGE="$PINNED_KIND_NODE_IMAGE"

bash ci/cluster-it.sh
```

`PINNED_KIND_NODE_IMAGE` is a value you supply from CI config, not a built-in kind variable. Do not run the example verbatim without assigning it.

Artifact layout created per run:

```text
it-artifacts/run.<random>/
  run.txt
  image-ids.txt
  smoke-v1.log
  before-restart.log
  after-restart.log
  pod-uids.txt
  resources.txt
  endpointslices.yaml
  events.txt
  app.log
  app-previous.log
  namespace-delete.log
  cluster-delete.log
  result.txt
```

Some files may not appear if a failure occurs before the corresponding step. `result.txt` records test and cleanup outcomes separately.

### 6.2. Why Does the Script Keep Other Runs Safe?

Each run gets its own cluster name, namespace, kubeconfig, and artifact directory. The script refuses to adopt an existing cluster with the same name and claims ownership before calling `kind create`. Timestamped names with random suffixes prevent parallel jobs from sharing resources.

`--kubeconfig` and `--context` are passed explicitly to `kubectl`. `kind` also receives its own kubeconfig; the script never switches the current context in a personal kubeconfig. [How kind uses kubeconfig](https://kind.sigs.k8s.io/docs/user/quick-start/#interacting-with-your-cluster)

Before requesting namespace deletion, cleanup checks both the UID and the run's label. If ownership cannot be confirmed, it skips namespace deletion and moves on to deleting the dedicated cluster it claimed. That fallback must not be copied as-is to a shared cluster, where no whole-cluster delete exists as a backstop.

The script never calls `docker system prune`, never deletes by shared prefix, and never deletes resources on a default context.

### 6.3. Why Wait for States Instead of Fixed Sleeps?

`rollout status` and `kubectl wait` observe real conditions with deadlines. The `sleep 2` inside the Job loop is merely a polling interval; success is still determined by `Complete=True`.

The script also checks `Failed=True` to fail fast. If you wait only for `Complete`, a failed Job can keep the runner waiting until timeout. [kubectl wait](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_wait/)

Never increase full-suite retries to mask a deterministic failure. Only wait for asynchronous state transitions within a defined time budget. Authorization errors, wrong expected values, or missing images must surface as investigable test failures.

## 7. Reading Configuration Update Results Correctly

The main flow performs three checks:

| Point in Time | ConfigMap Value in API | Value Bean Must Return | Pod Evidence |
| --- | --- | --- | --- |
| After initial deploy | `v1` | `v1` | Initial Pod is Ready |
| After patch, before restart | `v2` | `v1` | UID remains the original UID |
| After rollout restart | `v2` | `v2` | New UID differs from original UID |

Why does the middle step still expect `v1`? The fixture loaded configuration at startup and holds the value inside the bean. No watcher or refresh action was deployed. The test will catch if the environment accidentally enables an update mechanism outside the design.

At the final step, a successful Deployment rollout is not enough: the Job must read `v2` from the app. Conversely, seeing `v2` alone does not prove restart; comparing UIDs adds proof that a new Pod ran.

### 7.1. Different Configuration Delivery Paths Do Not Behave Identically

| Configuration Path | When Kubernetes Object Changes | What to Test |
| --- | --- | --- |
| `env` from ConfigMap or Secret | Running container environment keeps initial value | Recreate Pod and verify application behavior |
| Regular ConfigMap volume | File content may update after propagation delay | Wait for file update, then check if app re-reads it |
| ConfigMap PropertySource loaded at startup | Existing bean does not update just because API changed | Verify restart or chosen refresh mechanism |
| Configuration Watcher and refreshable beans | Adds detection, notification, and reload chain | Test entire chain and final state of every instance |

Kubernetes does not automatically update environment variables of running containers when a ConfigMap changes. Mounting with `subPath` also does not receive ConfigMap updates like a regular volume mount. [Updating ConfigMaps in Pods](https://kubernetes.io/docs/concepts/configuration/configmap/)

Do not add `LAB_REVISION=v1` to the Deployment expecting a ConfigMap to override it: environment variables outrank imported configuration. Tests can fail precisely because the config source is shadowed even when Kubernetes permissions are fine.

### 7.2. If the Application Genuinely Needs Configuration Watcher

Extend the fixture into **a separate scenario** with different expectations rather than silently altering the restart flow's assertions.

Chain to verify:

1. Deploy Configuration Watcher at a compatible version, with target watch namespace and its own ServiceAccount.
2. Grant watcher permissions to observe the scenario's required resources; the app keeps its own config-read permissions.
3. Add label `spring.cloud.kubernetes.config: "true"` to ConfigMap `sck-probe`.
4. Permit watcher to call `/actuator/refresh` via the configured access mechanism.
5. Put the mutable configuration into a refresh-capable bean, such as one annotated with `@RefreshScope`.
6. Patch the ConfigMap, wait for the new value to appear in the app, and verify the Pod UID stays unchanged.

In HTTP mode, watcher discovers instances and sends refresh requests. When ConfigMap name matches application name, target selection in the fixture is straightforward. [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html)

For `ProbeController` in the example itself, to test refresh you must add `@RefreshScope` and matching imports, then expose the refresh endpoint in the test profile. Do not widen exposure to `*` just to run one test. Watcher, application, and test runner may need distinct HTTP credentials depending on endpoint security.

Key assertions for the watcher scenario:

| Assertion | Bug It Can Catch |
| --- | --- |
| Value flips from `v1` to `v2` within deadline | Watcher missed the ConfigMap or failed to call the app |
| Pod UID stays unchanged | New value came from an unintended restart |
| Every replica returns `v2` | One instance was missed during refresh delivery |
| Unwatched ConfigMap does not change app behavior | Watch scope or selector is too broad |

When multiple replicas exist, list Ready Pods and check each Pod individually; calling the Service repeatedly does not guarantee hitting every instance.

Changing a Secret injected via environment variables still requires handling container lifecycles properly. A Spring refresh will not mutate an existing process environment variable to a new Secret value. Rotation tests must follow the exact Secret consumption path the application uses.

### 7.3. If the Application Uses Spring Cloud LoadBalancer

The main flow does not build an `@LoadBalanced` HTTP client. Discovery returning the right instances and calling a Service successfully are not enough to conclude a Spring Cloud LoadBalancer client works properly.

If the application needs client-side load balancing, extend the fixture with at least two backend instances returning their Pod identifiers, then make real calls through the LoadBalancer-integrated HTTP client. Spring Cloud LoadBalancer can obtain instances from a `ServiceInstanceListSupplier` backed by DiscoveryClient. [Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html)

Tests should assert responses arrive from valid instances, observe convergence when one instance loses readiness, and configure caller timeouts. Do not demand an exact 50/50 split across a tiny number of requests unless that is a contract of the active algorithm and configuration.

If the application only needs to call one stable Service name, Kubernetes DNS and Services may already suffice. Only add DiscoveryClient, LoadBalancer, or Watcher when deployment needs require those behaviors, and then test those exact behaviors.

## 8. Cleanup Is Part of the Test Result

### 8.1. Preserve Original Exit Codes and Record Cleanup Failures Separately

The `finish` function captures the exit code as soon as the trap fires. It saves that code before collecting logs or deleting resources.

| Test Outcome | Cluster Cleanup Outcome | Final Script Exit Code |
| --- | --- | --- |
| Passed | Passed | `0` |
| Failed | Passed | Test exit code |
| Passed | Failed | Non-`0` |
| Failed | Failed | Preserves test exit code; also logs cleanup error |

That way, a successful delete command never masks an earlier assertion failure. If tests passed yet the cluster remained behind, the pipeline must also not report a completely green run.

The `|| true` guards in the example apply only to collecting diagnostics where data might be missing. They never wrap test execution, cluster creation, or verifying the cluster was deleted.

`namespace_cleanup=WAIT_FAILED` does not automatically mean resources leaked: the script still deletes the entire dedicated cluster. Final cleanup is verified by checking that both the cluster and node containers are gone. Preserving the separate namespace status helps operators see which step failed.

### 8.2. Namespaces Stuck in Terminating

A namespace can remain in `Terminating` when inner objects still hold finalizers or a controller fails to finish cleanup. A successful delete request does not mean objects vanish immediately.

Finalizers complete pre-deletion work. Do not force-strip finalizers as a default step in test scripts; inspect waiting resources and controllers. [Finalizers in Kubernetes](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/)

In this lesson's dedicated kind cluster, namespace deletion timeouts do not block forever: the script proceeds to delete the cluster. On shared clusters, record UIDs, labels, and object states and hand leftover resources to a suitably privileged cleanup process.

If the lab extends to PVCs or cloud services, verify resources outside the namespace lifecycle. For example, a PersistentVolume reclaim policy may retain storage assets after the claim is deleted. [PersistentVolumes and Reclaim Policies](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)

### 8.3. Traps Cannot Handle Every Interruption Type

Bash runs traps on `INT`, `TERM`, or normal exit. However, `SIGKILL`, runner termination, VM loss, or losing the Docker daemon connection can prevent cleanup from completing.

Three layers are needed:

| Layer | Responsibility |
| --- | --- |
| In-script cleanup | Handles most success, failure, and normal cancellation paths |
| CI `finally`/`always` step | Attempts cleanup after the main process ends while the runner is still alive |
| Stale-resource reaper | Cleans orphaned runs when neither of the first two layers ran |

The `finally`/`always` step must use **the run's exact name and identifiers**, never a broad environment-wide prefix delete. `kind` allows deleting a non-existent cluster without error, making idempotent cleanup easy to design. [Deleting a kind Cluster](https://kind.sigs.k8s.io/docs/user/quick-start/#deleting-a-cluster)

A stale-resource reaper needs owner, creation timestamp, max TTL, and job status. Clean up only expired resources within the managed test scope; never rely on age alone if a valid job is still running.

With kind, node resources live on the Docker daemon that created the cluster. A fresh runner connected to a different daemon cannot delete an old cluster by name alone. Use single-use runners or a reaper operating on the exact host/daemon holding orphaned resources.

### 8.4. Time Budgets

Timeouts must be layered:

- Each HTTP call has a short timeout and bounded poll count.
- Each Job has a deadline larger than valid assertion execution time.
- The driver waits long enough for the Job to reach a terminal state.
- The overall test step leaves room for diagnostics and cleanup.
- CI has a hard outer timeout to prevent a run from tying up runners indefinitely.

In the example, each assertion takes at most ~24 seconds given HTTP timeouts and wait intervals; four assertions plus readiness checks fit within the 120-second deadline on normal runners. The driver waits up to 150 seconds for Job status, and `kubectl` commands carry process-level timeouts as well.

Give CI budgets a few extra minutes for log collection and cluster deletion; never set the CI job timeout equal to expected assertion runtime alone. When you must increase timeouts, use step-level timings to tune the exact slow layer.

## 9. Evidence to Retain and How to Diagnose

Store minimal yet reproducible evidence:

- Run ID, cluster name, namespace, tool versions, and image IDs or digests used.
- Test logs of each Job as soon as the Job finishes.
- Status of Deployment, Pod, Service, EndpointSlice, and events.
- Application logs, including previous container logs on restarts.
- Pod UIDs before and after update operations.
- Test exit code and cleanup results.

The script already saves most of this evidence. When integrating into CI, add tool versions and pinned dependency set info to build metadata.

Never bundle temporary kubeconfigs into artifacts. Avoid dumping entire Secrets, container environments, or whole namespaces; base64 inside a Secret does not make it safe to publish. Application logs and events must also follow project sensitive-data masking policies.

| Symptom | Check First | Appropriate Fix |
| --- | --- | --- |
| Pod reports `ErrImageNeverPull` | Local image IDs, manifest tags, and `kind load` step | Load the right image into the right cluster |
| Pod `Running` yet not Ready | Events and readiness endpoint response | Fix probe config or why the app is not ready |
| App fails with `403 Forbidden` | Actual ServiceAccount, RoleBinding, and API group | Grant exact resource permissions; never give app `cluster-admin` |
| Service reachable yet discovery empty | Client config, namespace, EndpointSlice, and readiness | Debug discovery path separately from DNS path |
| API has `v2` yet app stays `v1` | Config loading path and restart/refresh step | Execute the chosen update mechanism properly |
| Watcher calls refresh yet bean unchanged | Bean supports refresh, config source shadowed by env | Fix bean lifecycle or precedence |
| Job stays `Pending` | Scheduling, node resources, image, and quotas | Debug infrastructure failure; do not just bump HTTP retries |
| Namespace remains after delete | Finalizers and involved controllers | Capture evidence; use ownership-scoped cleanup |
| Error occurred yet CI is green | Exit codes, pipeline shell, and `finally` step | Propagate exit code; never let cleanup overwrite test result |
| Cluster lingers after hard cancel | Runner state and host Docker daemon | Use stale-resource reaper or destroy ephemeral runner |

Successful probes do not prove all business logic or external dependencies work. The assertions in this lesson also do not intentionally fail readiness to verify endpoint removal; add that scenario if your application relies on that behavior.

## 10. Exercises and Completion Criteria

### 10.1. Testing Controlled Failure Branches

Execute only on the run's dedicated cluster:

1. Change the first expected revision to an incorrect value. Confirm the Job fails, logs are saved, and the cluster is still deleted.
2. Remove EndpointSlice read permission. Confirm RBAC checks or discovery fail; runner privileges must not mask missing app permissions.
3. Specify a non-existent local app tag. Confirm preflight stops without leaving a cluster behind.
4. Run two concurrent invocations with prepared images. Confirm cluster names, namespaces, kubeconfigs, and artifact directories stay distinct.
5. Send `TERM` to a running test invocation on a test runner. Observe exit code and confirm the cluster is gone once the trap finishes.
6. In an environment testing orphan cleanup, hard-kill the runner and verify the `finally` step or stale reaper cleans up leftovers.
7. With an added watcher fixture, verify config updates while Pod UID stays unchanged; then test a ConfigMap lacking the watch label.

Each exercise must record both **application outcome** and **post-run resource state**. A message saying “delete command sent” is not proof cleanup finished.

### 10.2. Self-Check Questions

**Why doesn't the test runner need Service list permissions in the example?**  
It makes HTTP calls to the application. The application itself uses its own ServiceAccount to run DiscoveryClient.

**Why doesn't `kubectl auth can-i` replace real discovery calls?**  
It checks permissions, whereas discovery can still fail due to wrong namespaces, misconfiguration, or unready endpoints.

**Why not use TTL as the entire cleanup strategy?**  
Job TTL does not delete application deployments, namespaces, or clusters, and only starts after the Job finishes.

**Why compare UIDs in refresh tests?**  
If the Pod was recreated, the new value could come from startup rather than the refresh mechanism under test.

**What does a kind cluster test compared to real environments?**  
It provides kind's Kubernetes API, controllers, RBAC, and networking. Results must be supplemented on target infrastructure if the application relies on CNI specifics, NetworkPolicy enforcement, ingress, cloud load balancers, CSI, or cloud identity integration.

### 10.3. Exercise Completion Criteria

A practice run passes when all of this evidence is present:

- Application uses the right ServiceAccount, holds discovery and ConfigMap rights in its assigned namespace, and lacks Secret API read permissions.
- Job calls the Service and DiscoveryClient output matches the real Pod IP and port.
- Bean reads `v1` initially, retains `v1` before restart, and reads `v2` after restart with a new UID.
- Application receives the Secret without writing its value to logs or test endpoints.
- Test failure exit codes retain their meaning after diagnostics and cleanup.
- The run's cluster and node containers are gone; the temporary kubeconfig is deleted.
- Hard-cancellation cases have an orphan-reaping layer suited to the runner.
- Untested scope—such as Configuration Watcher or LoadBalancer in the baseline fixture—is stated explicitly in CI reports.

This evidence turns ephemeral clusters into a repeatable integration test step while keeping every run's resource lifecycle under control.
