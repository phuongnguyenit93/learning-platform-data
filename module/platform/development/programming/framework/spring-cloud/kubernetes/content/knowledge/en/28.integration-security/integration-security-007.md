# Pod Security Policies and Read-Only Root Filesystem

## 1. Objectives and Scope

In the **Integration Security** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you on running Spring applications on Kubernetes with restricted privileges, a read-only root filesystem, and explicitly declared writable areas.

After this lesson, you will be able to:

- Distinguish Pod Security Standards, Pod Security Admission, security context, and RBAC.
- Run containers as a non-root user, disallow privilege escalation, and drop unnecessary capabilities.
- Enable `readOnlyRootFilesystem` while still satisfying JVM temporary file needs.
- Read ConfigMaps, Secrets, and Kubernetes credentials without opening write access across the entire container.
- Verify both admission policies and actual runtime behavior when the application runs.

The examples apply to **Linux containers**. UID/GID, paths, sizes, and resources are illustrative choices and must match your actual image and workload. Do not extrapolate a Linux configuration onto Windows containers.

Ongoing scenario: `orders-api` runs Spring Boot, may use DiscoveryClient and Spring Cloud LoadBalancer, reads ConfigMaps/Secrets, and receives refreshes from Configuration Watcher. The deployment team wants to reduce the ability to modify application files after the container starts.

## 2. Distinguishing Control Layers

| Layer | Question Solved | Example |
| --- | --- | --- |
| Pod Security Standards, abbreviated PSS | Which security characteristics are Pods permitted to have? | Levels `privileged`, `baseline`, `restricted` |
| Pod Security Admission, abbreviated PSA | When a Pod violates a standard, should it warn, audit, or deny? | Namespace label `enforce: restricted` |
| Security context | How is the container actually configured to run? | UID, seccomp, capabilities, read-only root filesystem |
| File and volume permissions | Which process may read/write which paths? | Read-only Secret, writable scratch area |
| RBAC | Which operations may an identity perform on the Kubernetes API? | Read Services without reading Secrets via API |
| Network policy and HTTP authentication | Which connections are allowed and who is the caller? | Restricting callers of `/actuator/refresh` |

A Pod with very narrow RBAC can still run as root if security context and admission allow it. Conversely, a non-root container can still use an over-privileged token to call the Kubernetes API.

### 2.1. "Pod Security Policy" Is Not the Legacy PodSecurityPolicy API

`PodSecurityPolicy` is an API removed in Kubernetes 1.25. On modern clusters, use PSA/PSS and suitable supplemental admission mechanisms instead of creating `kind: PodSecurityPolicy` manifests. See [Pod Security Policies](https://kubernetes.io/docs/concepts/security/pod-security-policy/).

### 2.2. Restricted Does Not Automatically Enforce a Read-Only Root Filesystem

PSS `restricted` enforces stricter rules around non-root users, privilege escalation, seccomp, and capabilities. However, `readOnlyRootFilesystem` is not a mandatory requirement of this standard. The official mapping table shows the standard places no constraint on that field. See [PSS mapping](https://kubernetes.io/docs/reference/access-authn-authz/psp-to-pod-security-standards/).

Therefore, keep the two decisions separate:

~~~text
Pod satisfies restricted
        +
Every container must enable readOnlyRootFilesystem
        +
Open only genuinely required writable areas
~~~

PSA does not automatically populate missing fields to secure a Pod. To enforce a read-only root filesystem across every workload in a scope, add a policy checking that field.

## 3. Designing the Security Context

### 3.1. Fields to Understand Accurately

| Field | Location in Example | Purpose |
| --- | --- | --- |
| `runAsNonRoot: true` | Pod security context | Requires processes not to run with UID 0 |
| `runAsUser: 10001` | Pod security context | Selects a numeric UID verified with the image |
| `runAsGroup: 10001` | Pod security context | Selects primary group |
| `fsGroup: 10001` | Pod security context | Supports group ownership on compatible volumes |
| `seccompProfile.type: RuntimeDefault` | Pod security context | Uses the runtime's default seccomp profile |
| `allowPrivilegeEscalation: false` | Each container's security context | Prevents processes from gaining privileges via that mechanism |
| `capabilities.drop: [ALL]` | Each container's security context | Drops default Linux capabilities |
| `readOnlyRootFilesystem: true` | Each container's security context | Mounts the container's root filesystem in read-only mode |

Pod and container security contexts have different scopes. Fields such as `readOnlyRootFilesystem`, `allowPrivilegeEscalation`, and `capabilities` must be placed at the container level, not mistakenly under `spec.securityContext`. See [Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/).

Common configuration snippet:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: orders-api
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

This snippet is meant to be merged into a PodSpec containing the image and remaining fields.

Under PSS restricted Linux controls, every container must meet the corresponding criteria; regular containers, init containers, and ephemeral containers must all be evaluated. Capabilities allowed to be added back are tightly limited. See [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/).

### 3.2. Non-Root Does Not Substitute for Read-Only

A non-root user can still write to files or directories it owns if the mount allows writes. If the application owns all of `/app`, setting `runAsNonRoot` alone does not prevent modifying files there.

Conversely, a read-only root filesystem does not automatically remove network permissions, secret read permissions, or capabilities. Controls must be combined according to their individual effects.

The image must support the chosen UID:

- The JRE, JARs, and libraries must be readable by the corresponding UID/GID.
- The entrypoint must not rely on installing packages, editing `/etc`, or running `chown` on image files at startup.
- The process does not need to own the JAR files; appropriate read permissions suffice.
- If the image follows a platform convention for arbitrary UIDs, follow that convention rather than forcing UID 10001 mechanically.

`fsGroup` does not alter permissions across the entire image filesystem. It serves volumes that support group-permission mechanisms; verify the actual volume/driver behavior.

## 4. Read-Only Root Filesystem and Writable Exceptions

### 4.1. Scope of readOnlyRootFilesystem

`readOnlyRootFilesystem: true` affects the container's root filesystem. Volume mounts have their own mechanisms and access permissions.

~~~mermaid
flowchart TD
    P["Spring/JVM process, non-root UID"]
    ROOT["Root filesystem: /app, JRE, libraries — read-only"]
    TMP["emptyDir at /tmp — writable"]
    CFG["ConfigMap at /etc/orders/config — read-only"]
    SEC["Secret at /etc/orders/secret — read-only"]
    TOK["Projected token if API needed — app read-only"]
    P --> ROOT
    P --> TMP
    P --> CFG
    P --> SEC
    P --> TOK
~~~

A writable volume does not automatically become read-only just because the root filesystem is locked. Evaluate each mount separately and set `volumeMounts[].readOnly` when writes are unnecessary. See [Volumes](https://kubernetes.io/docs/concepts/storage/volumes/).

### 4.2. Path Mapping

| Path/Requirement | Recommended Policy for Example | Reason |
| --- | --- | --- |
| `/app`, JARs, JRE, packaged libraries | Read-only | Prevent modifying code and runtime at startup |
| `/tmp` | Writable `emptyDir`, budgeted | Temporary files allowed to be created/deleted |
| `/etc/orders/config` | ConfigMap, container read-only | Application consumes configuration |
| `/etc/orders/secret` | Secret, read-only, restricted file mode | Prevent application from modifying secret source |
| ServiceAccount token/CA if needed | Kubernetes-managed mount, app read-only | Do not copy tokens onto the root filesystem |
| Application logs | stdout/stderr | No writable log directory needed inside image |
| Heap dump/JFR if required | Dedicated volume with explicit size and permissions | Large data that may contain secrets |
| Business data needing persistence | Purpose-built persistent storage | Do not use scratch space as a database |

Do not mount an `emptyDir` over all of `/app` to fix a temp-file creation error. Such a mount can shadow the JAR inside the image and open too wide a writable area.

Do not mount a volume over all of `/etc` or credential trees merely to let a library create a cache. Repoint the cache location or prepare required files during image build.

### 4.3. Scratch Areas Also Need Resource Limits

`emptyDir` fits temporary data scoped to the Pod lifecycle. Container restarts within the same Pod and Pod replacement are two different situations; do not rely on `emptyDir` to preserve data across Pod replacements.

There are two options to weigh:

| Scratch Volume Type | Considerations |
| --- | --- |
| `emptyDir` backed by node storage | Ephemeral storage budget, node capacity, and monitoring/eviction behavior |
| `emptyDir.medium: Memory` | tmpfs data consumes memory; must be budgeted alongside JVM needs and memory limits |

Kubernetes tracks tmpfs against memory rather than local ephemeral storage. Therefore, moving `/tmp` into RAM does not eliminate resource costs. See [Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

`sizeLimit` does not turn every `emptyDir` type into a pre-allocated partition with identical instant quota enforcement. Check the volume type's behavior, node resource accounting, and eviction policies. Specifically, do not choose a small scratch space and expect it to hold a large heap dump.

## 5. Deployment Example: Configuration and Secrets via Volumes

This example chooses a simple profile: `orders-api` calls Services via known DNS, reads config/Secrets from files, and enables no features requiring the Kubernetes API inside the process. A later section covers the variant needing direct DiscoveryClient.

The manifests are templates for practicing in a dedicated namespace. The image `registry.example.com/training/orders-api:readonly-lab` is an **illustrative address**; replace it with your own image verified to run as UID/GID 10001 on port 8080 with Actuator probes. Secret contents are dummy lab data.

### 5.1. Namespace with Version-Pinned Policy

The example pins PSS at `v1.35`, assuming the cluster supports that policy version. This is an illustrative version so the exercise has deterministic rules, not an assertion about your cluster's version.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: pod-security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.35
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.35
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.35
    security.example.com/rootfs-profile: readonly
~~~

In PSA, `enforce` rejects violating Pods; `warn` emits warnings and `audit` adds audit annotations. Enforce checks Pods actually created, not directly as a complete validation of Deployments. See [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/).

The label `security.example.com/rootfs-profile` is a custom label chosen by this example to scope the supplemental policy in Section 8. Without that policy and binding installed, this label **does not enforce readonly on its own**.

Whoever creates/updates namespace labels and admission policies is an authorized administrative principal, not the application's runtime ServiceAccount.

### 5.2. Configuration Sources and ServiceAccount

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-runtime
  namespace: pod-security-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-settings
  namespace: pod-security-lab
data:
  app.message: "Configuration version 1"
---
apiVersion: v1
kind: Secret
metadata:
  name: orders-db
  namespace: pod-security-lab
type: Opaque
stringData:
  db.username: "lab-user"
  db.password: "lab-only-not-a-real-password"
~~~

An application reading mounted sources does not need GET Secret permission just to read files inside the container. If another feature calls the API, evaluate it separately; do not infer from this example that no Spring Cloud Kubernetes application ever needs a token.

### 5.3. Deployment with Read-Only Root Filesystem

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: pod-security-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      os:
        name: linux
      serviceAccountName: orders-runtime
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: orders-api
          image: registry.example.com/training/orders-api:readonly-lab
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-Djava.io.tmpdir=/tmp"
            - name: TMPDIR
              value: "/tmp"
            - name: SPRING_CONFIG_IMPORT
              value: "configtree:/etc/orders/config/,configtree:/etc/orders/secret/"
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_CONFIG_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED
              value: "false"
            - name: MANAGEMENT_HEALTH_KUBERNETES_ENABLED
              value: "false"
            - name: MANAGEMENT_INFO_KUBERNETES_ENABLED
              value: "false"
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "256Mi"
              ephemeral-storage: "128Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
              ephemeral-storage: "512Mi"
          volumeMounts:
            - name: tmp
              mountPath: /tmp
            - name: config
              mountPath: /etc/orders/config
              readOnly: true
            - name: secret
              mountPath: /etc/orders/secret
              readOnly: true
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: "64Mi"
        - name: config
          configMap:
            name: orders-settings
            defaultMode: 0444
        - name: secret
          secret:
            secretName: orders-db
            defaultMode: 0440
~~~

Key details to note:

- `readOnlyRootFilesystem` belongs on the container; `fsGroup` and shared seccomp belong on the Pod.
- `/tmp` is the writable exception, backed by node default storage in this sample without `medium: Memory`.
- `JAVA_TOOL_OPTIONS` sets the temporary directory for the JVM; `TMPDIR` serves tools honoring that variable. Neither forces every library to use the same location.
- Spring Cloud Kubernetes API config loading is disabled in this profile; `configtree:` remains Spring Boot's file-reading mechanism.
- `0440` is YAML octal notation. In JSON, the equivalent integer value is 288.
- Group permissions on Secrets must be tested against actual UID/GID and volume behavior. Do not fix read errors using `chmod 777`.
- The image's health endpoints and authentication policy must allow kubelet to execute probes as intended. Probe thresholds and resource figures are lab values, not production sizing results.

Spring Boot supports importing configuration trees, where filenames become configuration keys. Thus `db.username` and `db.password` are read under those respective keys. See [Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.files.configtree).

The sample omits `optional:` because these sources are considered mandatory. If making them optional, ensure defaults align safely with business semantics.

## 6. Preserving Expected Spring Cloud Kubernetes Behavior

### 6.1. Read-Only ConfigMaps/Secrets Can Still Be Updated by Kubernetes

"Read-only from the container" does not forbid kubelet from updating the source contents projected into the volume. Those are two different actors.

Standard ConfigMap volumes can be updated after a sync delay; mounts via `subPath` do not receive automatic updates, and environment variables do not update automatically when a ConfigMap changes. See [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically).

Secret volumes also use an eventually consistent update mechanism. When diagnosing, distinguish file read permissions from the Kubernetes update path. See [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod).

Flow to observe:

~~~text
Source changes in API
  -> kubelet projects new content into volume
  -> process reloads source
  -> Spring applies updates to appropriate objects
~~~

Updated files do not mean every bean has updated. In the `configtree:` example, contents are loaded into Spring when reading configuration sources; do not assume volume updates automatically refresh the entire application.

Do not copy files from the mount to `/app/application.yaml` to bypass this. Copying requires writing into the image filesystem and breaks the update relationship with the mounted source.

### 6.2. When Direct DiscoveryClient Is Needed

If switching the example to Fabric8 or Kubernetes Java Client for discovery, update the identity profile:

1. Use a dedicated ServiceAccount granted read permissions on discovery resources strictly within the required scope.
2. Enable supplying appropriate credentials, such as an automounted projected token.
3. Re-enable DiscoveryClient and configure target namespaces.
4. Keep root filesystem, capability, and user restrictions intact.
5. Verify the client reads the token/CA and continues working after token rotation.

Guiding PodSpec snippet:

~~~yaml
serviceAccountName: orders-api-reader
automountServiceAccountToken: true
~~~

`orders-api-reader` must be created and bound to the corresponding Role beforehand. Do not merely swap the ServiceAccount name and assume permissions exist.

Env entries replacing the disabled discovery settings from the previous example:

~~~yaml
- name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ENABLED
  value: "true"
- name: SPRING_CLOUD_KUBERNETES_DISCOVERY_NAMESPACES_0
  valueFrom:
    fieldRef:
      fieldPath: metadata.namespace
~~~

Do not append duplicate env entries alongside the old false values; replace the exact entries. ConfigMap/Secret can continue using volumes as before, so there is no need to enable API paths for those two features just because discovery is enabled.

Resource permissions depend on client type, metadata features, and whether Endpoints or EndpointSlices are used. See [DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html) and [ServiceAccount Configuration for Spring Cloud Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html).

DiscoveryClient and LoadBalancer do not need permission to edit JARs to locate or pick an instance. If your image or custom library uses a disk-backed cache, evaluate that cache path separately; do not assume all clients share the same filesystem needs.

### 6.3. Token Rotation Does Not Require the Application to Write Token Files

Kubelet manages projected tokens and rotates them; the application/client is responsible for reloading credentials when they change. See [ServiceAccount token projection](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/#serviceaccount-token-volume-projection).

A read-only root filesystem does not block kubelet-managed volume updates. What must be verified is:

- The process can read the token and CA under the chosen UID/GID.
- Nothing mounts over the credential directory tree.
- Nothing copies the token to another file and keeps using the stale copy forever.
- The client version has a working token-reload mechanism.
- Tokens are never printed into logs or diagnostic responses.

If the token cannot be read, fix permissions or credential delivery. If the token is readable yet the API returns 403, investigate authorization; do not open the root filesystem to fix RBAC.

### 6.4. Configuration Watcher and DiscoveryServer Are Also Workloads to Harden

If deploying Watcher or DiscoveryServer as separate Pods, verify the security context for their own containers. `orders-api` settings do not automatically carry over to supporting controllers.

Watcher can emit refresh notifications via HTTP or Bus. That mechanism does not require applications to overwrite JARs or enable a writable root filesystem. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

However, do not blindly apply the example's UID or temp directory to a prebuilt image without checking its entrypoint and file permissions. An image running a script to build a truststore has different needs than an image shipped with a complete truststore.

Watcher's RBAC permissions to read configuration and HTTP authorization to call `/actuator/refresh` remain two separate layers. A read-only root filesystem does not authenticate refresh callers.

## 7. Where the JVM and Libraries May Need Write Access

An application that logs strictly to stdout can still create temporary files.

| Potential Write Source | Example | Design Approach |
| --- | --- | --- |
| Java temporary files | Files created via temp-file APIs | Point `java.io.tmpdir` to a writable volume |
| Web server or multipart | Upload data, working directories | Limit sizes and point to proper scratch area |
| Native libraries/agents | Extracting native libraries or caches | Pre-package or use a dedicated verified area |
| Library caches | Writing under user home | Configure explicit cache paths; avoid opening all of home needlessly |
| Entrypoint | Writing config/truststores at startup | Prepare at build time or output to a narrow volume |
| JVM diagnostics | Heap dumps, fatal error logs, JFR | Choose write target, budget, retention, and read permissions |
| Build tools | Maven/Gradle caches | Complete builds before runtime execution |

Java uses the `java.io.tmpdir` property for the default temp directory of corresponding APIs. This is not a guarantee every library honors that property. See [Java File API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/File.html#createTempFile(java.lang.String,java.lang.String)).

### 7.1. Logs and Diagnostics

Prefer stdout/stderr for operational logs. If configuring `logging.file.name` or file appenders, provision a volume for that exact path and manage capacity; a read-only root filesystem does not automatically convert file logging to console logging.

If dumps are needed, locations can be configured via JVM options such as:

~~~text
-XX:ErrorFile=/diagnostics/hs_err_pid%p.log
-XX:HeapDumpPath=/diagnostics
~~~

These paths are useful only when `/diagnostics` actually exists, is writable, and has sufficient space. `HeapDumpPath` alone does not enable heap dump generation; choose the appropriate trigger flags. See [java command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html).

Do not treat the 64Mi `/tmp` capacity in the sample as sufficient to hold a heap dump for a 512Mi JVM. Do not store dumps containing passwords/tokens in uncontrolled shared volumes.

### 7.2. Do Not Fix Errors with Overly Broad Permissions

| Common Workaround | Problem | Properly Scoped Fix |
| --- | --- | --- |
| Disabling readonly due to temp file errors | Reopens the entire root filesystem | Mount a scratch volume and redirect temp file path |
| Running as root because Secret is unreadable | Unnecessary process privilege escalation | Check file mode, UID/GID, and volume settings |
| Using `chmod 777` across a volume | Grants broader permissions than required | Choose appropriate group and file mode |
| Adding `SYS_ADMIN` so a library works | Major escalation in container capabilities | Inspect the library, runtime, and mount design |
| Adding a root init container just to patch image | Conflicts with restricted goals | Fix permissions at build time or design supporting volumes |
| Downloading dependencies on Pod startup | Adds network, cache, and mutation vectors | Package dependencies into the runtime image |

Container hardening often requires adjusting packaging and path configuration. Do not merely tack a few YAML fields onto an image that still expects to write across the filesystem.

## 8. Enforcing Read-Only with a Supplemental Admission Policy

If your organization requires every container in a namespace to enable readonly, you can use ValidatingAdmissionPolicy or another suitable admission mechanism. ValidatingAdmissionPolicy with v1 API is stable since Kubernetes 1.30; verify your cluster provides this feature. See [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/).

The template below targets a Linux lab namespace labeled `security.example.com/rootfs-profile: readonly`. The policy checks standard Pods and ephemeral container addition requests; it does not replace all of PSS.

~~~yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicy
metadata:
  name: require-readonly-rootfs.example.com
spec:
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: ["v1"]
        operations: ["CREATE", "UPDATE"]
        resources: ["pods", "pods/ephemeralcontainers"]
  validations:
    - expression: >-
        object.spec.containers.all(c,
          has(c.securityContext) &&
          has(c.securityContext.readOnlyRootFilesystem) &&
          c.securityContext.readOnlyRootFilesystem)
        &&
        (!has(object.spec.initContainers) ||
          object.spec.initContainers.all(c,
            has(c.securityContext) &&
            has(c.securityContext.readOnlyRootFilesystem) &&
            c.securityContext.readOnlyRootFilesystem))
        &&
        (!has(object.spec.ephemeralContainers) ||
          object.spec.ephemeralContainers.all(c,
            has(c.securityContext) &&
            has(c.securityContext.readOnlyRootFilesystem) &&
            c.securityContext.readOnlyRootFilesystem))
      message: "Every container must set readOnlyRootFilesystem to true."
---
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionPolicyBinding
metadata:
  name: require-readonly-rootfs-lab.example.com
spec:
  policyName: require-readonly-rootfs.example.com
  validationActions: ["Deny"]
  matchResources:
    namespaceSelector:
      matchLabels:
        security.example.com/rootfs-profile: readonly
~~~

Points to understand before using:

- The policy and binding are cluster-administrative resources; do not grant management rights over them to the application ServiceAccount.
- The binding selects namespaces using the example's label; do not apply it indiscriminately to all namespaces.
- The expression requires true on **every container**, including init and ephemeral containers.
- The template does not verify whether writable mounts match actual needs. A Pod can still attach writable volumes.
- The template does not verify whether the image starts cleanly or protects secrets properly.
- If a workload has injected sidecars, post-mutation sidecars must also satisfy the condition.
- The policy targets Pods; a Deployment may be saved while its controller fails to create violating Pods. Inspect ReplicaSet Events.
- When adding the policy to an environment with non-compliant existing Pods, assess the impact on matching UPDATE requests as well.

During evaluation, you can use `validationActions: ["Warn", "Audit"]` and switch to `Deny` once verified. Do not combine `Deny` and `Warn` in the same binding.

Adding a policy is an administrative decision with wider scope than editing a Deployment. The example only illustrates the mechanism; this lesson does not automatically install policies onto your cluster.

## 9. Practice: Testing Admission and Runtime Behavior

The steps below are for a dedicated lab environment. They are testing instructions, not a claim that this lesson has executed commands on a real cluster.

### 9.1. Preparation

1. Check Kubernetes version and availability of PSA, policy versions, and supplemental admission policies.
2. Use your Spring image with confirmed UID/GID, entrypoint, HTTP port, and probe endpoints.
3. Prepare the namespace, configuration sources, and ServiceAccount as shown in the example.
4. Apply the Deployment via an authorized deployment channel.
5. If testing the readonly policy, install the policy/binding via a separate administrative channel.
6. Document which paths the application must read, must write, and must not write.

Do not attach a new `enforce` label to a shared namespace without assessing workloads inside it. You can test a prospective label change with server dry-run in the lab namespace:

~~~powershell
kubectl label namespace pod-security-lab --dry-run=server --overwrite pod-security.kubernetes.io/enforce=restricted pod-security.kubernetes.io/enforce-version=v1.35
~~~

Using dry-run to evaluate policy labels is documented by Kubernetes at [Enforce Standards with Namespace Labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/).

### 9.2. Observing Rollout and Pod Creation Errors

~~~powershell
kubectl -n pod-security-lab rollout status deployment/orders-api --timeout=180s
kubectl -n pod-security-lab get pods -l app=orders-api
kubectl -n pod-security-lab get replicasets
kubectl -n pod-security-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n pod-security-lab logs deployment/orders-api --since=5m
~~~

If the Deployment exists yet no Pod appears, inspect ReplicaSet/controller Events. Do not infer from "Deployment apply succeeded" that PSA and the readonly policy allowed the Pod through.

If the Pod exists but container creation fails, inspect Pod details, image user, file permissions, and runtime. If Java starts and then exits, check application logs and filesystem errors.

### 9.3. Testing Pod Admission via Direct Request

You can construct a Pod object **strictly in PowerShell memory** from the lab Deployment template for server dry-run. This tests Pod admission rather than only checking the Deployment object:

~~~powershell
$labDeployment = kubectl -n pod-security-lab get deployment orders-api -o json | ConvertFrom-Json

$podCandidate = [ordered]@{
  apiVersion = 'v1'
  kind = 'Pod'
  metadata = @{
    name = 'orders-api-admission-check'
    namespace = 'pod-security-lab'
  }
  spec = $labDeployment.spec.template.spec
}

$podCandidate | ConvertTo-Json -Depth 100 | kubectl create --dry-run=server -f -
~~~

With a compliant template and admission configured as intended, this request must pass the admission phase; it does not pull images, schedule, or start the JVM.

Next, test a non-readonly candidate:

~~~powershell
$podCandidate.spec.containers[0].securityContext.readOnlyRootFilesystem = $false

$podCandidate | ConvertTo-Json -Depth 100 | kubectl create --dry-run=server -f -
~~~

Results to distinguish:

| Active Policies | Expectation with readonly false, Other Fields Valid |
| --- | --- |
| PSS restricted only | Not rejected merely because readonly is false |
| Readonly policy/binding in Deny mode selecting the namespace | Rejected by the supplemental policy |
| Policy in Warn/Audit mode | May be accepted, accompanied by corresponding evaluation signals |

These commands create no Pods because they use server dry-run, and they do not modify the source Deployment. If other admission controls exist, read the response reason to determine which policy decided the outcome.

You can build separate candidates to test omitting `allowPrivilegeEscalation: false`, running as UID 0, or removing `drop: [ALL]`. Keep each test independent so you know which condition was rejected; do not alter multiple fields at once and guess the cause.

### 9.4. Checking Writable Areas and User Permissions

With a lab image containing the relevant tools, an operator with diagnostic permissions can run:

~~~powershell
kubectl -n pod-security-lab exec deployment/orders-api -- id
kubectl -n pod-security-lab exec deployment/orders-api -- cat /proc/self/mountinfo
kubectl -n pod-security-lab exec deployment/orders-api -- touch /tmp/rootfs-lab-probe
kubectl -n pod-security-lab exec deployment/orders-api -- rm /tmp/rootfs-lab-probe
kubectl -n pod-security-lab exec deployment/orders-api -- touch /app/rootfs-lab-probe
~~~

Expectations:

- UID is not 0.
- Mount info shows the root filesystem is read-only.
- Creating/deleting a small file in `/tmp` succeeds.
- Writing to a path on the root filesystem is rejected.

If the final test unexpectedly creates a file, clean up that exact probe file in the lab and investigate actual mounts/configuration. Never test by overwriting JARs, system files, or Secrets.

`Permission denied` errors can stem from file mode or ownership. Observing a single failed write alone does not prove a read-only mount; cross-check runtime configuration and mount flags. A `Read-only file system` error indicates a different cause than missing Unix permissions.

Minimal images may lack `id`, `cat`, `touch`, or a shell. In that case, use prepared observability tooling or a Java diagnostic mode inside the lab image. Do not install packages into running containers, enable privileged mode, or disable policies just to get a shell.

Exec permission for testing belongs to the operational channel. Do not grant `pods/exec` to the application's runtime ServiceAccount just because this exercise contains exec commands.

### 9.5. Testing Spring Functionality Instead of Only Container Liveness

| Flow | What to Confirm |
| --- | --- |
| Startup | No file-creation errors in locked-down paths |
| ConfigMap/Secret | Required sources readable by actual UID, without printing secret values |
| ConfigMap update | Newly projected files and effective configuration verified separately |
| Discovery if enabled | Completes initialization, targets right namespace, and recovers watch |
| Token rotation if using API | Client continues authenticating after token changes |
| LoadBalancer | Requests to target service still match the chosen discovery source |
| Watcher if used | Notifications reach right target; refresh succeeds per configured mechanism |
| Probes | Endpoints return expected status; no restart loops from an external dependency fault |
| Resources | Scratch areas do not fill up; no unexpected OOMs or evictions |

In the baseline profile from Section 5, no automatic Watcher/refresh is installed solely by the shown manifests. To test refresh, add that mechanism and configure the application for the exact version.

Do not tie API server disconnection into liveness just to test integration. Spring Boot recommends liveness not depend on external systems; readiness should be chosen based on actual ability to serve traffic. See [Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

## 10. Diagnosing by Symptom

| Symptom | Cause to Examine | Direction to Fix |
| --- | --- | --- |
| ReplicaSet reports restricted violation | Missing security field, capability, or violating side container | Fix the Pod template or injection configuration |
| Rejected by readonly policy | One container does not set true | Check regular, init, and ephemeral containers |
| Container fails to start due to image user | Incompatible UID or non-root indeterminable | Fix image/choose a supported numeric UID |
| Java cannot create temp files | Temp dir is on rootfs or lacks write permission | Mount scratch space, check `java.io.tmpdir` and actual path |
| Reading Secret gets Permission denied | Incompatible mode, group, or mount setup | Check file permissions against actual UID/GID |
| Entrypoint fails editing config | Script runs `sed`, copy, or chown on image | Move operation to build time or a narrow output volume |
| API returns 401 | Credential missing, expired, wrong audience, or not reloaded | Check credential mechanism; do not open rootfs |
| API returns 403 | Identity lacks permissions for request | Check RBAC and actual requests |
| ConfigMap changed but beans unchanged | No matching refresh path configured | Check file read chain, refresh, and updated beans |
| OOM after using tmpfs | JVM and RAM-backed files exceed budget | Recalculate memory and choose scratch volume type |
| Pod evicted or scratch area full | Volume usage, logs, or ephemeral storage exceeds budget | Bound inputs, clean temp files, and adjust sizing |
| Files vanish after Pod replacement | Treating scratch storage as persistent storage | Move data needing retention to appropriate persistent storage |

Do not fix credential/RBAC column errors by increasing Linux privileges. Do not fix mount/file permission errors by granting namespace-wide Secret permissions.

## 11. Gradual Rollout and Exception Management

A suitable sequence for existing workloads:

1. List write paths at startup and infrequent paths such as uploads, JVM crashes, refreshes, or agent initialization.
2. Prepare images supporting non-root execution and required files from build time.
3. Declare exact dedicated writable areas, group permissions, and resource budgets.
4. Enable the security context in a test environment.
5. Observe PSS and the readonly policy in warn/audit mode where appropriate.
6. Verify initialization, configuration updates, token rotation, recovery, and required diagnostic flows.
7. Switch to enforce/Deny within the validated scope.
8. Roll out via deployment procedures and monitor Pod creation errors, restarts, OOMs, and scratch usage.

Pinning PSS versions enables controlled evaluation of changes; re-evaluate when upgrading clusters or changing policy levels. Choosing `latest` means accepting rule changes as your cluster upgrades.

If an image is not yet compliant, document what is missing and the remediation plan. Exceptions must target the exact managed workload/requirement; do not lower policy for every application just because one auxiliary component writes to the wrong path.

When sidecars or init containers exist, evaluate each component's image and write paths. An init container needing to write to a shared volume does not mean it needs a writable root filesystem; those two filesystem areas can be designed separately.

## 12. Remaining Limitations and Deliverables to Hand Over

A read-only root filesystem helps restrict changes to the locked filesystem tree. It does not guarantee the application cannot be exploited:

- The process can still modify data in RAM.
- Writable areas can still hold unintended files if the application is compromised.
- Secrets readable by the process can still be leaked.
- API permissions and network reachability still depend on separate policies.
- Configuration does not automatically update or roll back properly just because a volume is read-only.
- An overly broad writable mount can substantially diminish the intended benefit.

Therefore, deployment deliverables to hand over include:

| Evidence | Details to Make Clear |
| --- | --- |
| Pod policy | PSS level, pinned version, namespace scope, and any exceptions |
| Readonly policy | Enforcement mechanism, selection scope, and checked container types |
| Runtime identity | UID/GID, ServiceAccount, and rationale for mounting/not mounting token |
| Filesystem map | Read-only tree, each writable exception, and its purpose |
| Configuration source permissions | ConfigMap/Secret reading method, file modes, update path |
| Resource budget | Scratch capacity, memory/ephemeral storage, and behavior when full |
| Verification | Admission allows/denies, startup, Spring functionality, and update phases |
| Operations | Logs, probes, diagnostics, and controlled collection of sensitive data |

The design meets its goal when the Spring application still performs its required integrations reliably without writing into the code/runtime tree and without receiving extra privileges merely to mask a path or file-permission mistake.
