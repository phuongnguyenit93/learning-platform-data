# Testing Minimal RBAC and Observing Errors When Each Permission Is Removed

In the **Comprehensive Hands-On Project** section of **SPRING_CLOUD_KUBERNETES**, this lesson builds a controlled RBAC experiment: grant exact permissions for an operation, verify using the Pod's identity, and then remove each permission individually to observe failures. Afterward, apply this methodology to a Spring application reading ConfigMaps and using DiscoveryClient.

The goal is not a copy-paste Role for every project. You should be able to explain **which subject performs which verb on which resource, in which API group and namespace**, backed by evidence for the minimal permission set of the feature in use.

The manifests, scripts, and commands below are for a dedicated lab. Illustrative status codes and messages are expected outcomes under the stated conditions, not measurements taken on your cluster.

## 1. Defining the Unit of a Permission

An authorization decision can be represented by the tuple:

```text
subject + verb + apiGroup + resource + namespace + resourceName
```

Example:

```text
system:serviceaccount:sck-rbac-lab:rbac-demo
get
""
configmaps
sck-rbac-lab
rbac-demo
```

| HTTP Request to Kubernetes API | RBAC Verb to Check |
| --- | --- |
| GET `/api/v1/namespaces/sck-rbac-lab/configmaps/rbac-demo` | `get` a ConfigMap |
| GET `/api/v1/namespaces/sck-rbac-lab/configmaps` | `list` ConfigMaps |
| GET the same collection with `?watch=1` | `watch` ConfigMaps |

All three use HTTP GET, yet they do not carry the same authorization semantics. An empty list with HTTP `200` differs from being denied with `403`. [Kubernetes Authorization documentation](https://kubernetes.io/docs/reference/access-authn-authz/authorization/).

Distinguish three identities:

- The operator using kubeconfig on their workstation to create resources and run `kubectl exec`.
- The probe Pod's ServiceAccount using the in-Pod token to send test requests.
- The Spring application's ServiceAccount; in this lab, the application and probe intentionally share `rbac-demo` to compare permissions.

Permissions of the user running `kubectl` do not become the application's permissions. Conversely, the application does not need Pod creation permissions merely because the operator needed them to deploy it.

### RBAC Permissions Are Additive

RBAC grants permissions from Roles/ClusterRoles bound to a subject or its groups; there are no deny rules to subtract permissions. Removing `watch` from one Role has no effect if another binding still grants it. A Role is namespaced, whereas a ClusterRole can be bound at different scopes. [Kubernetes RBAC documentation](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Therefore, only conclude a missing-permission test is valid when a fresh request is genuinely denied under the measured identity.

## 2. Preparing the Environment and Test Resources

Use a lab cluster with RBAC and the EndpointSlice API. The example selects kind with context `kind-sck-lab`; you can create it via `kind create cluster --name sck-lab` if it does not exist. Do not alter permissions on user-facing workloads.

You need `kubectl`, PowerShell, and lab namespace admin permissions to create Roles/RoleBindings, Pods, and Deployments. The subsequent Spring application section requires JDK 21, Maven, and Linux containers with Docker. Create the illustrative files in a dedicated lab directory and run commands from that directory's root.

```powershell
kubectl --context kind-sck-lab cluster-info
kubectl --context kind-sck-lab api-resources --api-group=discovery.k8s.io
```

### 2.1. Namespace, ServiceAccount, and ConfigMaps

Save as `00-fixtures.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-rbac-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: rbac-demo
  namespace: sck-rbac-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: rbac-demo
  namespace: sck-rbac-lab
data:
  application.yaml: |-
    demo:
      revision: "rbac-v1"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: other-config
  namespace: sck-rbac-lab
data:
  marker: "Dummy data for name-based permission testing"
```

No RoleBinding is created yet. A new ServiceAccount is not granted permission to read application resources simply by existing. A Pod uses that identity when `spec.serviceAccountName` is properly specified. [ServiceAccount documentation](https://kubernetes.io/docs/concepts/security/service-accounts/).

### 2.2. Probe Sending Requests with a Real In-Pod Token

Save `01-probe.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: api-probe-script
  namespace: sck-rbac-lab
data:
  probe.sh: |-
    #!/bin/sh
    set -eu
    umask 077
    sa_dir=/var/run/secrets/kubernetes.io/serviceaccount
    api=https://kubernetes.default.svc
    path=${1:?Provide a Kubernetes resource path}
    auth_file=$(mktemp)
    body_file=$(mktemp)
    cleanup() {
      rm -f "$auth_file" "$body_file"
    }
    trap cleanup EXIT HUP INT TERM
    printf 'Authorization: Bearer %s\n' "$(cat "$sa_dir/token")" > "$auth_file"
    set +e
    status=$(curl --silent --show-error \
      --cacert "$sa_dir/ca.crt" \
      --header "@$auth_file" \
      --connect-timeout 3 --max-time 8 \
      --output "$body_file" --write-out '%{http_code}' \
      "$api$path")
    curl_exit=$?
    set -e
    printf 'http=%s curl_exit=%s body_bytes=%s\n' \
      "$status" "$curl_exit" "$(wc -c < "$body_file")"
    case "$status" in
      2??) ;;
      *) cat "$body_file"; printf '\n' ;;
    esac
    exit "$curl_exit"
---
apiVersion: v1
kind: Pod
metadata:
  name: sa-probe
  namespace: sck-rbac-lab
spec:
  serviceAccountName: rbac-demo
  automountServiceAccountToken: true
  restartPolicy: Never
  containers:
    - name: curl
      image: curlimages/curl:8.17.0
      command: ["sh", "-c", "sleep 86400"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: script
          mountPath: /scripts
          readOnly: true
  volumes:
    - name: script
      configMap:
        name: api-probe-script
```

The script uses the mounted CA and ServiceAccount token; it does not disable TLS verification and never prints the Authorization header. Successful response bodies are suppressed so the script can be reused when testing dummy Secrets. For API errors, the Status body identifies the denied subject and verb. Accessing the API from a Pod is documented in [Accessing the Kubernetes API from a Pod](https://kubernetes.io/docs/tasks/run-application/access-api-from-pod/).

The probe uses the curl image from the [curl-container project](https://github.com/curl/curl-container). If your environment requires mirrored images, update the reference per your environment's process while keeping `sh`, `curl`, `mktemp`, `cat`, and `wc`.

Initialize:

```powershell
kubectl --context kind-sck-lab apply -f 00-fixtures.yaml
kubectl --context kind-sck-lab -n sck-rbac-lab apply -f 01-probe.yaml
kubectl --context kind-sck-lab -n sck-rbac-lab wait --for=condition=Ready pod/sa-probe --timeout=120s
kubectl --context kind-sck-lab -n sck-rbac-lab get pod sa-probe -o jsonpath='{.spec.serviceAccountName}'
```

Successfully mounting the script ConfigMap does not prove the ServiceAccount can GET ConfigMaps via the API. Volume mounting and application-initiated API requests are two distinct paths.

Define a helper function in your active PowerShell terminal:

```powershell
function Invoke-LabProbe {
    param([Parameter(Mandatory)][string]$Path)
    kubectl --context kind-sck-lab -n sck-rbac-lab exec sa-probe -- sh /scripts/probe.sh $Path
}
```

Every call to the function opens a new request using the token read inside the Pod. `curl_exit=0` only proves curl completed communication; because the script omits `--fail`, HTTP `403` still produces exit code `0`. Use the `http` field to evaluate authorization.

## 3. Testing Without Application Permissions

```powershell
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/configmaps/rbac-demo'
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/configmaps'
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/configmaps?watch=1&timeoutSeconds=3'
```

Without additional bindings granting access to this resource, all three return HTTP `403`. Abbreviated example body:

```json
{
  "kind": "Status",
  "status": "Failure",
  "reason": "Forbidden",
  "message": "configmaps is forbidden: User \"system:serviceaccount:sck-rbac-lab:rbac-demo\" cannot list resource \"configmaps\" in API group \"\" in the namespace \"sck-rbac-lab\"",
  "code": 403
}
```

Read the user, verb, resource, group, and namespace in full. If the user is `system:anonymous`, investigate token/authentication first; do not treat that as a permission failure for `rbac-demo`.

If a request already returns `200`, do not proceed assuming the identity has no permissions. Use operator privileges to inspect RoleBindings in the namespace, relevant ClusterRoleBindings, and bindings to ServiceAccount groups. A shared cluster may have granted extra permissions outside the lab.

## 4. Starting with Minimal Permissions for Exactly One Operation

### 4.1. Fixed-Scope Grant Helper Function

The function below only creates/updates the lab's Role and RoleBinding, with one named pair per resource. Run the definition in the same terminal as `Invoke-LabProbe`:

```powershell
function Set-LabGrant {
    param(
        [Parameter(Mandatory)]
        [ValidateSet('configmaps','services','pods','endpointslices','secrets')]
        [string]$Resource,
        [Parameter(Mandatory)]
        [ValidateSet('get','list','watch')]
        [string[]]$Verbs,
        [string[]]$ResourceNames = @()
    )
    $group = if ($Resource -eq 'endpointslices') { 'discovery.k8s.io' } else { '' }
    $roleName = "lab-$Resource-reader"
    $rule = @{
        apiGroups = @($group)
        resources = @($Resource)
        verbs = @($Verbs)
    }
    if ($ResourceNames.Count -gt 0) {
        $rule['resourceNames'] = @($ResourceNames)
    }
    $role = @{
        apiVersion = 'rbac.authorization.k8s.io/v1'
        kind = 'Role'
        metadata = @{ name = $roleName; namespace = 'sck-rbac-lab' }
        rules = @($rule)
    }
    $binding = @{
        apiVersion = 'rbac.authorization.k8s.io/v1'
        kind = 'RoleBinding'
        metadata = @{ name = $roleName; namespace = 'sck-rbac-lab' }
        subjects = @(@{
            kind = 'ServiceAccount'
            name = 'rbac-demo'
            namespace = 'sck-rbac-lab'
        })
        roleRef = @{
            apiGroup = 'rbac.authorization.k8s.io'
            kind = 'Role'
            name = $roleName
        }
    }
    @{
        apiVersion = 'v1'
        kind = 'List'
        items = @($role, $binding)
    } | ConvertTo-Json -Depth 12 | kubectl --context kind-sck-lab -n sck-rbac-lab apply -f -
    if ($LASTEXITCODE -ne 0) {
        throw 'Apply RBAC lab failed; inspect the error before continuing'
    }
}
```

The function replaces the verb set of exactly one resource, helping avoid accidentally dropping multiple permissions at once. Repeated calls do not accumulate extra Roles for the same resource. Inspect the actual state after applying:

```powershell
Set-LabGrant -Resource configmaps -Verbs @('get') -ResourceNames @('rbac-demo')
kubectl --context kind-sck-lab -n sck-rbac-lab get role lab-configmaps-reader -o yaml
kubectl --context kind-sck-lab -n sck-rbac-lab get rolebinding lab-configmaps-reader -o yaml
```

The core rule will look like:

```yaml
apiGroups: [""]
resources: ["configmaps"]
resourceNames: ["rbac-demo"]
verbs: ["get"]
```

### 4.2. Proving Permission Scope

Re-run the three probes from Section 3 and add a GET for the remaining ConfigMap:

```powershell
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/configmaps/other-config'
```

| Request | Expected Result with This Exact Grant |
| --- | --- |
| GET ConfigMap `rbac-demo` | `200` |
| GET ConfigMap `other-config` | `403` |
| LIST ConfigMaps in namespace | `403` |
| WATCH ConfigMaps in namespace | `403` |

This is the minimal permission for **GET on a single ConfigMap** in this experiment. You cannot yet assert it suffices for Spring's config starter, because the SDK might LIST a collection and then filter by name.

## 5. Removing Each Verb Individually and Recording a Control Table

### 5.1. Creating the Control Permission Set for Three Tests

```powershell
Set-LabGrant -Resource configmaps -Verbs @('get','list','watch')
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/configmaps/rbac-demo'
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/configmaps'
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/configmaps?watch=1&timeoutSeconds=3'
```

Calling without `ResourceNames` removes the name restriction from the previous phase. Inspect the Role to confirm. All three fresh requests should be allowed when connectivity and resources are intact.

Watch is bounded by `timeoutSeconds=3`; curl allows up to eight seconds to finish. You may receive `200` with no events if nothing changed. If curl times out, record both HTTP status and exit code; a timeout alone does not prove missing permissions. [Kubernetes API list/watch documentation](https://kubernetes.io/docs/reference/using-api/api-concepts/).

### 5.2. Missing One Verb at a Time

Execute each case, re-running all three requests after each change. Restore the control set before starting the next case:

```powershell
# Missing GET
Set-LabGrant -Resource configmaps -Verbs @('list','watch')
# Re-run all three probes, record results
Set-LabGrant -Resource configmaps -Verbs @('get','list','watch')

# Missing LIST
Set-LabGrant -Resource configmaps -Verbs @('get','watch')
# Re-run all three probes, record results
Set-LabGrant -Resource configmaps -Verbs @('get','list','watch')

# Missing WATCH
Set-LabGrant -Resource configmaps -Verbs @('get','list')
# Re-run all three probes, record results
Set-LabGrant -Resource configmaps -Verbs @('get','list','watch')
```

The comments mark where you execute the probes, not automated checks.

| Verb Set | GET by Name | LIST | New WATCH |
| --- | --- | --- | --- |
| `get,list,watch` | `200` | `200` | `200` |
| `list,watch` | `403` | `200` | `200` |
| `get,watch` | `200` | `403` | `200` |
| `get,list` | `200` | `200` | `403` |

This table applies to **the direct requests listed**, and does not mean an informer can operate with only `watch`. Informers typically need to fetch initial state and watch changes; actual implementation requirements must be verified separately.

After each Role change, wait for authorization decisions on new requests to reflect the new state before measuring application impact. If results do not match, check additive bindings and propagation timing; do not record conclusions from an indeterminate state.

## 6. Bringing a Spring Application into the Same Experiment

This section uses a small application to separate three observations: loaded configuration, service list, and instances of a service. No other business system is needed to test RBAC.

The example pins Java 21, Spring Boot `3.5.16`, and Spring Cloud BOM `2025.0.3`; this BOM manages Spring Cloud Kubernetes `3.3.3`. When using a different generation, verify the exact API calls and settings of that generation. [Spring Cloud BOM 2025.0.3](https://github.com/spring-cloud/spring-cloud-release/blob/v2025.0.3/spring-cloud-dependencies/pom.xml).

### 6.1. Minimal Project

Create this structure in the lab directory:

```text
pom.xml
Dockerfile
src/main/java/vn/example/rbac/RbacApplication.java
src/main/resources/application.yaml
02-spring.yaml
```

Keep the fixture/probe files from earlier sections in the same directory.

Contents of `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.16</version>
        <relativePath/>
    </parent>
    <groupId>vn.example</groupId>
    <artifactId>rbac-demo</artifactId>
    <version>1.0.0</version>
    <properties>
        <java.version>21</java.version>
        <spring-cloud.version>2025.0.3</spring-cloud.version>
    </properties>
    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.cloud</groupId>
                <artifactId>spring-cloud-dependencies</artifactId>
                <version>${spring-cloud.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-kubernetes-fabric8</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

Do not add the Kubernetes Java Client starter alongside Fabric8, and do not add LoadBalancer when only measuring DiscoveryClient.

Contents of `RbacApplication.java`:

```java
package vn.example.rbac;

import java.util.List;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@RestController
public class RbacApplication {
    private final DiscoveryClient discoveryClient;
    private final String revision;
    private final String podName;

    public RbacApplication(
            DiscoveryClient discoveryClient,
            @Value("${demo.revision}") String revision,
            @Value("${POD_NAME:local}") String podName) {
        this.discoveryClient = discoveryClient;
        this.revision = revision;
        this.podName = podName;
    }

    public static void main(String[] args) {
        SpringApplication.run(RbacApplication.class, args);
    }

    @GetMapping("/config")
    public ConfigView config() {
        return new ConfigView(podName, revision);
    }

    @GetMapping("/services")
    public List<String> services() {
        return discoveryClient.getServices();
    }

    @GetMapping("/instances")
    public List<Endpoint> instances() {
        return discoveryClient.getInstances("catalog-api").stream()
                .map(instance -> new Endpoint(instance.getHost(), instance.getPort()))
                .toList();
    }

    public record ConfigView(String podName, String revision) {
    }

    public record Endpoint(String host, int port) {
    }
}
```

The API only exposes a non-sensitive revision and internal addresses for the lab. Do not expose diagnostic endpoints to external networks in a real deployment without appropriate access policies.

Contents of `src/main/resources/application.yaml`:

```yaml
spring:
  application:
    name: rbac-demo
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      client:
        namespace: ${POD_NAMESPACE}
      config:
        namespace: ${POD_NAMESPACE}
        sources:
          - name: rbac-demo
        include-profile-specific-sources: false
        fail-fast: true
      secrets:
        enabled: false
      discovery:
        all-namespaces: false
        namespaces:
          - ${POD_NAMESPACE}
        use-endpoint-slices: true
        primary-port-name: http
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
```

Config Data `kubernetes:` is the selected loading path; do not enable legacy bootstrap simultaneously. [Kubernetes PropertySource documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html). Disable Secret sources and omit Configuration Watcher in the sample application so no extra permission requirements outside the test are introduced.

### 6.2. Image and Deployment for Fresh Startup Tests

Contents of `Dockerfile`:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/*.jar app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Build and load into kind:

```powershell
mvn -B package
docker build -t rbac-demo:lab-001 .
kind load docker-image rbac-demo:lab-001 --name sck-lab
```

Contents of `02-spring.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rbac-demo
  namespace: sck-rbac-lab
spec:
  replicas: 1
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: rbac-demo
  template:
    metadata:
      labels:
        app: rbac-demo
    spec:
      serviceAccountName: rbac-demo
      automountServiceAccountToken: true
      containers:
        - name: app
          image: rbac-demo:lab-001
          imagePullPolicy: IfNotPresent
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
          resources:
            requests:
              cpu: 100m
              memory: 192Mi
            limits:
              cpu: 500m
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: sck-rbac-lab
spec:
  selector:
    app: rbac-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

In this lab, the `catalog-api` Service intentionally points to the sample application's own replica to create a real endpoint for discovery. It does not represent a separate business catalog system.

The `Recreate` strategy cleanly restarts the test instance and prevents old Pods from continuing to serve previously loaded data. It causes intentional downtime in the lab and is not a recommendation for continuously serving production workloads.

### 6.3. Control Permission Set for the Application

Create each grant separately, continuing to use the same ServiceAccount from the probe section:

```powershell
Set-LabGrant -Resource configmaps -Verbs @('get','list','watch')
Set-LabGrant -Resource services -Verbs @('get','list','watch')
Set-LabGrant -Resource pods -Verbs @('get','list','watch')
Set-LabGrant -Resource endpointslices -Verbs @('get','list','watch')
kubectl --context kind-sck-lab -n sck-rbac-lab apply -f 02-spring.yaml
kubectl --context kind-sck-lab -n sck-rbac-lab rollout status deployment/rbac-demo --timeout=240s
```

This is an **intentional control permission set**, not yet called minimal for the application. EndpointSlice-based configuration uses resources in `discovery.k8s.io`; swapping `endpointslices` for `endpoints` is not equivalent. [DiscoveryClient documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

Open port-forward in a separate terminal:

```powershell
kubectl --context kind-sck-lab -n sck-rbac-lab port-forward deployment/rbac-demo 18080:8080
```

In another terminal:

```powershell
curl.exe --fail-with-body -sS http://127.0.0.1:18080/config
curl.exe --fail-with-body -sS http://127.0.0.1:18080/services
curl.exe --fail-with-body -sS http://127.0.0.1:18080/instances
```

Expect revision `rbac-v1`, a services list containing `catalog-api`, and an instance pointing to the ready sample Pod. If this fails with the control set, fix loading paths, images, selectors, and connectivity before removing permissions.

## 7. Testing Missing ConfigMap Permissions and Observing Spring

For each case in Section 5's matrix:

1. Reset the control ConfigMap permission set and verify the application starts.
2. Remove a single verb on `configmaps`.
3. Run a fresh probe to confirm that verb is actually denied.
4. Start a fresh application process and inspect logs.
5. Record results and restore permissions before the next case.

Command to restart the test instance:

```powershell
kubectl --context kind-sck-lab -n sck-rbac-lab rollout restart deployment/rbac-demo
kubectl --context kind-sck-lab -n sck-rbac-lab rollout status deployment/rbac-demo --timeout=180s
kubectl --context kind-sck-lab -n sck-rbac-lab get pods -l app=rbac-demo
kubectl --context kind-sck-lab -n sck-rbac-lab logs deployment/rbac-demo --tail=100
```

A rollout timeout or unready Pod is an observation to record, not a reason to grant all permissions and retry. If a container restarted, also inspect `--previous` logs on that exact Pod. Reopen port-forward after the Pod is replaced.

### Why Can't Missing GET Be Equated with Failing to Read Configuration?

In Spring Cloud Kubernetes `v3.3.3`'s Fabric8 code, the named-source path retrieves data from a namespace-scoped cache and then filters by name. Declaring `sources.name` does not prove the HTTP request is a single-object GET. [Fabric8ConfigUtils source code](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-config/src/main/java/org/springframework/cloud/kubernetes/fabric8/config/Fabric8ConfigUtils.java).

Therefore:

- A GET probe returning `403` while Spring still starts is a valid outcome if the actual loading path uses LIST.
- GET being allowed while Spring reports it cannot LIST is also valid; the minimal grant in Section 4 only covered the single request defined there.
- Missing WATCH may not affect an application that only loads configuration at startup and does not watch for changes.

Enabling `fail-fast` and omitting a default revision helps avoid confusing a fallback startup with a successful Kubernetes read. Cross-check logs, sources, and revision; do not look only at HTTP health. [ConfigMap PropertySource documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

If logs or audit show no request for a removed verb, the proper conclusion is **the verb was not observed in the executed scenario**. Test all relevant lifecycle phases before excluding a permission from operational policy.

## 8. Extending the Test to Each Discovery Resource

### 8.1. Missing GET on Services

Keep other grants in their control state:

```powershell
Set-LabGrant -Resource services -Verbs @('list','watch')
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/services/catalog-api'
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/services'
```

Expect the GET probe to return `403` and LIST to return `200`. Call `/services` and `/instances` to see if the two application paths behave differently; one operation might list services while failing when reading details or metadata.

Record results and restore:

```powershell
Set-LabGrant -Resource services -Verbs @('get','list','watch')
```

### 8.2. Missing LIST on Services

```powershell
Set-LabGrant -Resource services -Verbs @('get','watch')
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/services/catalog-api'
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/services'
```

GET may return `200` while LIST returns `403`. Measure `/services`, `/instances`, fresh startup status, and client logs. Do not assume every discovery operation must fail just because one listing path failed.

Restore `get,list,watch` on `services` before the next step.

### 8.3. Missing WATCH on EndpointSlices

```powershell
Set-LabGrant -Resource endpointslices -Verbs @('get','list')
Invoke-LabProbe '/apis/discovery.k8s.io/v1/namespaces/sck-rbac-lab/endpointslices'
Invoke-LabProbe '/apis/discovery.k8s.io/v1/namespaces/sck-rbac-lab/endpointslices?watch=1&timeoutSeconds=3'
```

The LIST probe should be allowed, and only WATCH denied. Restart the application under this grant to test fresh startup; then, if the application runs, scale from one to two replicas:

```powershell
kubectl --context kind-sck-lab -n sck-rbac-lab scale deployment/rbac-demo --replicas=2
kubectl --context kind-sck-lab -n sck-rbac-lab rollout status deployment/rbac-demo --timeout=240s
kubectl --context kind-sck-lab -n sck-rbac-lab get endpointslices -l kubernetes.io/service-name=catalog-api -o yaml
```

Call `/instances` over time on each replica and compare against actual EndpointSlice state. If the client re-queries via LIST/GET, results may still update without WATCH. If the feature uses an informer/watch, you may see watch errors or stale results. Use logs/audit and the implementation name to explain behavior; do not assume one mechanism across all clients/releases.

Restore WATCH, return replicas to `1`, restart the test instance, and re-verify the control set:

```powershell
Set-LabGrant -Resource endpointslices -Verbs @('get','list','watch')
kubectl --context kind-sck-lab -n sck-rbac-lab scale deployment/rbac-demo --replicas=1
kubectl --context kind-sck-lab -n sck-rbac-lab rollout restart deployment/rbac-demo
kubectl --context kind-sck-lab -n sck-rbac-lab rollout status deployment/rbac-demo --timeout=240s
```

### 8.4. Removing Pod Read Permissions

To isolate removing the Pod grant, delete the lab's corresponding RoleBinding:

```powershell
kubectl --context kind-sck-lab -n sck-rbac-lab delete rolebinding lab-pods-reader
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/pods'
```

Without additional grants, a fresh Pod LIST returns `403`. Check discovery, required metadata, and logs. An application receiving its Pod name from the Downward API does not mean it needs GET Pod permissions just to read that environment variable.

When restoring:

```powershell
Set-LabGrant -Resource pods -Verbs @('get','list','watch')
```

For other resources, repeat the same GET/LIST/WATCH matrix as ConfigMap while keeping the exact API group and path. To test GET on an EndpointSlice, retrieve a real slice name using operator permissions and point the probe at that exact object. Never use a fake name that makes a `404` error look like part of an authorization test.

## 9. Testing Wrong API Group, Namespace, and Name Restrictions

### 9.1. Right Resource but Wrong API Group

Use operator privileges to edit the lab Role:

```powershell
kubectl --context kind-sck-lab -n sck-rbac-lab edit role lab-endpointslices-reader
```

In the `endpointslices` rule, temporarily change `apiGroups: ["discovery.k8s.io"]` to `apiGroups: [""]`, keeping verbs intact. Then run:

```powershell
Invoke-LabProbe '/apis/discovery.k8s.io/v1/namespaces/sck-rbac-lab/endpointslices'
```

Without other compensating permissions, the fresh request returns `403`. The API group in a Role is `discovery.k8s.io`, not `discovery.k8s.io/v1`; the version belongs in the API path, not in `apiGroups`.

Restore immediately after recording:

```powershell
Set-LabGrant -Resource endpointslices -Verbs @('get','list','watch')
```

Do not change `resources` to `*` just to make the error disappear; that erases the information needed to fix the rule properly.

### 9.2. Target Namespace Outside Grant Scope

```powershell
Invoke-LabProbe '/api/v1/namespaces/default/configmaps/rbac-demo'
```

Grants in `sck-rbac-lab` do not permit reading objects in `default`. With the proper lab permission set, expect `403`, regardless of whether a same-named ConfigMap exists in the target namespace. Appropriate permissions are required before a `404` can be interpreted as the object not existing.

Distinguish the RoleBinding's namespace from the namespace inside the ServiceAccount subject. A RoleBinding in namespace B may intentionally reference a ServiceAccount in namespace A to grant permissions inside B. `subjects[].namespace` identifies the ServiceAccount; it does not shift the granted resource scope to A.

If a subject name or namespace is misspelled, the Role and RoleBinding can still exist while the intended application identity receives no grant. Inspect all three objects rather than only checking the Role name:

```powershell
kubectl --context kind-sck-lab -n sck-rbac-lab get serviceaccount rbac-demo -o yaml
kubectl --context kind-sck-lab -n sck-rbac-lab get role lab-configmaps-reader -o yaml
kubectl --context kind-sck-lab -n sck-rbac-lab get rolebinding lab-configmaps-reader -o yaml
```

### 9.3. `resourceNames` Is Not Automatic Client-Side Filtering

Restrict ConfigMaps by name again, this time across all three verbs:

```powershell
Set-LabGrant -Resource configmaps -Verbs @('get','list','watch') -ResourceNames @('rbac-demo')
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/configmaps'
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/configmaps?fieldSelector=metadata.name%3Drbac-demo'
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/configmaps?watch=1&timeoutSeconds=3&fieldSelector=metadata.name%3Drbac-demo'
```

With this rule and no other grants:

| Request | Expected Result |
| --- | --- |
| LIST without name selector | `403` |
| LIST with `metadata.name=rbac-demo` | `200` |
| New WATCH with name selector matching grant | `200` |

When restricting LIST/WATCH with `resourceNames`, the client must send a matching `metadata.name` field selector. Kubernetes does not automatically filter a broad LIST request down to allowed items. [RBAC documentation on referring to resources by name](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#referring-to-resources).

Application label selectors also do not satisfy this requirement. If an SDK LISTs the entire namespace and filters in-process, you must change the access pattern, config distribution architecture, or namespace scoping; merely adding `resourceNames` to the Role can break the feature.

Restore the control permission set before continuing:

```powershell
Set-LabGrant -Resource configmaps -Verbs @('get','list','watch')
```

## 10. Testing Secrets Without Exposing Data

This extension uses only a dummy Secret and does not change the sample application's Spring configuration. Create with operator privileges:

```powershell
kubectl --context kind-sck-lab -n sck-rbac-lab create secret generic lab-only-secret --from-literal=token=not-a-real-secret --dry-run=client -o yaml | kubectl --context kind-sck-lab -n sck-rbac-lab apply -f -
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/secrets/lab-only-secret'
```

Before granting Secret permissions, expect `403`. Grant GET for that exact dummy object:

```powershell
Set-LabGrant -Resource secrets -Verbs @('get') -ResourceNames @('lab-only-secret')
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/secrets/lab-only-secret'
Invoke-LabProbe '/api/v1/namespaces/sck-rbac-lab/secrets'
```

GET on that specific Secret is allowed, while LIST remains denied. The script prints only HTTP status and byte count on success, never the Secret payload. LIST Secrets is not a harmless name-only permission; the response can include Secret data, so grant it only when genuinely required.

End the extension by removing the lab's Secret grant:

```powershell
kubectl --context kind-sck-lab -n sck-rbac-lab delete rolebinding lab-secrets-reader
kubectl --context kind-sck-lab -n sck-rbac-lab delete role lab-secrets-reader
kubectl --context kind-sck-lab -n sck-rbac-lab delete secret lab-only-secret
```

If a real application receives Secrets via volumes or env, kubelet delivering that data does not mean the application needs Secret API read permissions. Evaluate the delivery path and update lifecycle properly, avoiding API grants merely because you see a `secretKeyRef` in a Deployment.

## 11. Using `kubectl auth can-i` in Its Proper Role

`can-i` tests an authorization decision, but does not replace real requests covering TLS, tokens, networking, and SDK behavior.

Example including ServiceAccount groups when the operator is permitted to impersonate the user and corresponding groups:

```powershell
kubectl --context kind-sck-lab auth can-i list configmaps --as=system:serviceaccount:sck-rbac-lab:rbac-demo --as-group=system:serviceaccounts --as-group=system:serviceaccounts:sck-rbac-lab --as-group=system:authenticated -n sck-rbac-lab
```

If using `--as` alone, note that permissions granted through groups may not be fully simulated depending on how impersonation is invoked. In this lesson, the probe using the real token inside the Pod is direct evidence for the runtime identity.

Cases not to confuse:

| Symptom | Meaning to Check |
| --- | --- |
| `can-i` under admin kubeconfig returns `yes` | Reflects only the administrator unless impersonating the exact subject |
| Error saying user/group cannot be impersonated | Tester's own permission, not a result for the target ServiceAccount |
| `kubectl exec` returns Forbidden | Operator's permission on the relevant subresource, not the application's ConfigMap grant |
| `kubectl logs` returns Forbidden | Operator's log-reading permission; check `pods/log` separately |
| HTTP Actuator returns `401/403` | Application's HTTP security policy; does not automatically imply missing Kubernetes API RBAC |

If you have audit log access, filter by the ServiceAccount username and test timestamp. Useful fields include verb, request URI, objectRef, namespace, and response status. There is no need to log Secret bodies or Authorization headers to find a missing permission. [Kubernetes Auditing documentation](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

## 12. Ruling Out Caches, Stale Watch Streams, and Additive Permissions

```mermaid
flowchart TD
    A[Remove a permission] --> B[Re-read Role and RoleBinding]
    B --> C[Send new request using Pod token]
    C --> D{Is request actually denied?}
    D -->|No| E[Check other grants, subject, groups, and propagation timing]
    D -->|Yes| F[Observe running process]
    F --> G[Start a new process if measuring startup or cache]
    G --> H[Modify data or endpoints if measuring updates]
    H --> I[Record evidence and restore permission]
```

### 12.1. Revoking Permissions Does Not Erase Already-Read Data

An application can continue returning an old revision from beans or caches after an API permission is removed. That does not prove the permission is still active, nor that the application can read the next revision.

To distinguish, confirm a fresh probe is denied and then test a new startup or a new read path. To test updates, introduce a change with a distinct revision. Never add permissions to fix a bean holding a snapshot when the data source was already read successfully.

### 12.2. Already-Open Watch Connections Are a Separate Variable

Do not assume modifying a Role immediately terminates all already-accepted watch streams. Test a new watch and, when necessary, restart the watcher/client to test from scratch. For features recovering from disruption, also test the reconnect path; a currently open stream does not prove permissions suffice for the next LIST/WATCH.

Design tests around end state and convergence time rather than requiring exactly one callback per edit when a feature only guarantees eventual convergence. [Watch mechanisms in the Kubernetes API](https://kubernetes.io/docs/reference/using-api/api-concepts/).

### 12.3. Change Only One Factor per Case

Do not simultaneously remove LIST, switch namespaces, swap clients, and disable token mounting. A `403` or startup failure will no longer isolate the root cause.

Keep a restorable control table and capture timestamped logs. If a test stops the application from starting, restore permissions first and wait for the baseline to recover before running another case.

## 13. Relation to Configuration Watcher and LoadBalancer

Configuration Watcher is a separate component. It has its own identity and resource read/watch needs; applications receiving refresh calls may use a different identity to re-read configuration. Test missing permissions on the exact ServiceAccount of the component actually sending the API requests. [Configuration Watcher documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

| Execution Path | Permission or Boundary to Inspect |
| --- | --- |
| Application reads ConfigMaps via API | Actual requests from config client at startup/refresh |
| Watcher monitors changes | LIST/WATCH on watched resources and namespaces |
| Watcher locates target apps | Discovery resources and corresponding namespace scope |
| Watcher calls HTTP refresh | Networking and application HTTP auth, separate from Kubernetes RBAC |
| Spring Cloud LoadBalancer uses discovery | Permissions of whichever discovery path is selected |
| Calling standard Service DNS | Does not by itself require Kubernetes API Service read permissions just for DNS/HTTP |

If you only load configuration at startup and update via rollout, the application may not need watch permissions on ConfigMaps. If you switch to an informer-based client or add Watcher, required permissions can change. Re-evaluate whenever changing features or versions instead of reusing a minimal set measured on a different flow.

Spring Cloud Kubernetes security documentation lists resource groups commonly involved in discovery and config. Use that to form test hypotheses, then narrow down based on enabled features and observed requests rather than granting the entire group to every application. [Spring Cloud Kubernetes security documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/security-service-accounts.html).

## 14. Classifying Errors Before Editing a Role

| Evidence | Investigation Direction |
| --- | --- |
| HTTP `403`, right username, message `cannot list/watch/get` | Verb/resource/group/namespace/name and active bindings |
| HTTP `401` | Token, audience, expiration, or authentication path |
| HTTP `403` but user is anonymous or another user | Request-sending identity does not match assumption |
| HTTP `404` after confirming permissions | Resource/name/API path, version, or object was replaced |
| `http=000`, curl exit `6` | DNS resolution |
| Curl exit `60` | Check CA/certificate/hostname |
| Curl exit `28` | Timeout/connection or watch deadline, not yet RBAC evidence |
| Spring endpoint returns `500` | Check Kubernetes errors in logs; external HTTP code is not the API server code |
| Pod `Ready`, stale config/discovery | Probe does not test business flow; cache or bean still holds snapshot |
| Result unchanged after editing Role | Stale request, another binding, wrong subject, or new decision not yet observed |

Increasing retries does not make a missing permission allowed. Disabling TLS checks does not fix authorization errors. Read evidence at the right layer and make a targeted rule change.

## 15. Concluding the Minimal Permission Set from Test Data

For each retained feature, document the exact scope of evidence:

| Item | Information to Record |
| --- | --- |
| Version matrix | Boot, Cloud BOM, Spring Cloud Kubernetes, client family, cluster |
| Feature configuration | Config Data, namespace, profiles, Endpoints/EndpointSlices, watcher/reload if any |
| Subject | Full ServiceAccount and Pods actually using it |
| Control permission set | Re-read Role/RoleBindings and excluded additional grants |
| Missing-permission case | Single changed verb/resource or scope condition |
| Verification request | Method, path, status, verb reported by API server |
| Application impact | Startup, config revision, services/instances, updates, or recovery |
| Restoration | Permission restored and baseline verified running again |
| Retained permissions | Specific reason along with lifecycle phase requiring them |
| Limitations | Untested features, credential rotation, reconnects, or other versions |

Single-row result template to populate with real measurements:

```text
CA=CM_NO_LIST
SUBJECT=system:serviceaccount:sck-rbac-lab:rbac-demo
CHANGE=configmaps: get,list,watch -> get,watch
PROBE=list configmaps -> 403
SPRING_STARTUP=<observed result>
API_EVIDENCE=<verb, path, timestamp/logs>
RESTORE=<result after restore>
DECISION=<keep or drop permission, with scope explanation>
```

Only call a permission set minimal **for the verified contract** when every retained permission has a documented reason, removed permissions were tested across the required phases, and no other grants masked the results. If a permission required by the SDK cannot be removed, consider reducing features, switching config delivery mechanisms, or isolating namespaces/identities to narrow access scope.

Do not grant write verbs `create`, `update`, `patch`, `delete` merely because an application uses discovery or ConfigMap reads. Permissions to create Services/Deployments belong to deployment workflows in the lab, not automatically to the runtime workload.

## 16. Restoring and Cleaning Up the Lab

Before finishing, restore the control set if keeping the environment for further study:

```powershell
Set-LabGrant -Resource configmaps -Verbs @('get','list','watch')
Set-LabGrant -Resource services -Verbs @('get','list','watch')
Set-LabGrant -Resource pods -Verbs @('get','list','watch')
Set-LabGrant -Resource endpointslices -Verbs @('get','list','watch')
kubectl --context kind-sck-lab -n sck-rbac-lab rollout restart deployment/rbac-demo
kubectl --context kind-sck-lab -n sck-rbac-lab rollout status deployment/rbac-demo --timeout=240s
```

The control set only verifies the environment recovered; the minimal policy chosen for a real application must come from your test report rather than keeping the entire control set by default.

Once evidence is saved and the environment is no longer needed, stop port-forwards, verify the exact namespace, and delete it:

```powershell
kubectl --context kind-sck-lab get namespace sck-rbac-lab
kubectl --context kind-sck-lab -n sck-rbac-lab get deployments,pods,roles,rolebindings
kubectl --context kind-sck-lab delete namespace sck-rbac-lab
```

The final command deletes resources in the lab namespace. Run it only against a dedicated lab environment; never delete shared Roles/ClusterRoleBindings just to make a measurement convenient.
