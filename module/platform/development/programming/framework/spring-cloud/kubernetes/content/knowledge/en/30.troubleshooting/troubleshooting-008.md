# Secret Is Not Read Due to Configuration, Mount, or Permissions

In the **Troubleshooting** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you through finding why a Spring application lacks credentials, a Pod fails to start, or the application keeps using an old Secret after an update.

The goal is to pinpoint where data delivery breaks down: the Secret object, Pod configuration, files or environment variables inside the container, the Kubernetes API, or Spring property loading. After this lesson, you can fix the right failing layer, verify the result, and choose only the parts of Spring Cloud Kubernetes you actually need.

Examples use the `learning` namespace, the `orders-api` application, the `orders-db` Secret, and two properties `db.username` and `db.password`. API integration uses **Spring Cloud Kubernetes 3.3.x with Fabric8** as the baseline; manage dependencies with a Spring Cloud BOM compatible with your Spring Boot version. For other versions, consult documentation for that exact branch before applying property names or defaults. [3.3 Properties list](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html)

## 1. Identify the Secret Delivery Path Before Making Changes

A Secret existing in the cluster does not prove the application received it. There are three common delivery paths:

| Delivery method | Component placing data into the app | How Spring consumes it | Does app ServiceAccount need API read permission for Secrets? |
| --- | --- | --- | --- |
| Secret volume | Kubelet projects the Secret as files inside the container | Reads files or imports `configtree:` | No, if the app only reads the volume |
| `secretKeyRef` in `env` | Kubernetes sets environment variables when the container starts | Spring reads environment variables | No, if the app only reads environment variables |
| Spring Cloud Kubernetes calls API | Kubernetes client inside the JVM | Secret becomes a `PropertySource` | Yes |

The first two rows still depend on Kubernetes infrastructure permissions and accessibility, but do not use the JVM's API identity to fetch the Secret. Granting an extra Role to the application will not fix a wrong mount path. Conversely, a successful mount does not prove the JVM client has API permissions.

```mermaid
flowchart TD
    S["Secret in target namespace"] --> K["Kubelet"]
    K --> F["Files in container"]
    K --> E["Container environment variables"]
    F --> C["Spring Boot configtree or file-reading code"]
    E --> P["Spring Environment"]
    C --> P
    S --> A["Kubernetes API"]
    A --> J["Client in JVM: identity and RBAC"]
    J --> P
    P --> B["Bean or client using credentials"]
```

Document the intended path for each property. If `db.password` arrives simultaneously from a volume, an environment variable, and the API, identifying which source takes effect becomes harder.

## 2. Classify Symptoms Using Evidence

| Observed evidence | Layer to check first | Next action |
| --- | --- | --- |
| `FailedMount` event, message that Secret is not found | Secret or volume configuration | Compare namespace, `secretName`, `items[].key` |
| `CreateContainerConfigError`, missing referenced key | Container configuration | Check `secretKeyRef.name`, `key`, and target Secret |
| File exists, yet `Permission denied` | OS permissions | Check UID, GID, mode, and directory traversal permissions |
| JVM client receives HTTP 403 `Forbidden` | API authorization | Read identity, verb, resource, and namespace in the error |
| JVM client receives HTTP 401 `Unauthorized` | API authentication | Check token source, expiration, audience, and client config |
| `Could not resolve placeholder` | Spring lacks the property | Check imports, profiles, key names, and property sources |
| Application starts, yet database login fails | Effective value or target system | Check overriding sources, trailing characters, and DB-side account |
| Secret updated, yet app still uses old value | Update chain | Distinguish file updates, Spring Environment, and open resources |

This table helps choose a starting point; a single symptom can have multiple causes. Read the exact message before changing configuration. Kubernetes records an Event when a required Secret cannot be fetched; a missing required Secret or key can prevent container startup. [Constraints on using Secrets](https://kubernetes.io/docs/concepts/configuration/secret/#using-a-secret)

## 3. Collect Information Without Printing Secret Values

The `bash` commands in this lesson use Bash, such as WSL or a Linux admin machine; commands run inside containers assume a Linux container with appropriate tools.

### 3.1. Confirm the Failing Cluster, Namespace, and Pod

```bash
kubectl config current-context
kubectl get pods -n learning -l app=orders-api
```

Pick the right Pod from the output, then substitute the placeholder name below:

```bash
POD=orders-api-xxxxxxxxxx-yyyyy

kubectl describe pod "$POD" -n learning
kubectl logs "$POD" -n learning -c app --tail=100
kubectl logs "$POD" -n learning -c app --previous --tail=100
```

`--previous` is only useful when a container ran and exited earlier. If the error occurred before the Java process started, Events are usually more informative than application logs. When sharing evidence, scrub sensitive details from logs or inline environment variables.

### 3.2. Inspect the Secret Without Outputting the `data` Field

```bash
kubectl get secret orders-db -n learning -o custom-columns=NAME:.metadata.name,NAMESPACE:.metadata.namespace,TYPE:.type,VERSION:.metadata.resourceVersion

kubectl get secret orders-db -n learning -o go-template='{{range $key, $value := .data}}{{printf "%s\n" $key}}{{end}}'
```

The second command prints only key names; expect `db.username` and `db.password`. This shows the object and keys exist; it does not prove the values are right or that the app can read them.

Never use `kubectl get secret ... -o yaml`, `cat` on a Secret file, or a full `printenv` to paste evidence into tickets. Base64 in `data` can be decoded; it is not a security boundary. [Secrets Good Practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/)

### 3.3. Inspect the Live Pod

```bash
kubectl get pod "$POD" -n learning -o jsonpath='{.metadata.namespace}{"\n"}{.spec.serviceAccountName}{"\n"}'

kubectl get pod "$POD" -n learning -o jsonpath='{range .spec.containers[*]}{.name}{" => "}{range .volumeMounts[*]}{.name}{": "}{.mountPath}{"; "}{end}{"\n"}{end}'
```

Inspect the `app` container specifically, not just a sidecar. An older Pod may not reflect the latest Deployment template; an admission controller may also inject configuration. Record the Pod name and start time so you do not inspect the wrong revision.

## 4. Mount Branch: Trace from Secret to File and Spring

### 4.1. Sample Data Used in the Lab

The values below are synthetic data for a learning environment. Assume namespace `learning` already exists.

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db
  namespace: learning
type: Opaque
stringData:
  db.username: lesson-user
  db.password: lesson-password-v1
```

`stringData` accepts strings and the API server converts them into Secret data; if using `data`, values must be Base64-encoded. Avoid double-encoding or creating source files with unintended trailing newlines. Either mistake can produce format-valid data that still holds the wrong credentials.

### 4.2. Deployment Reading the Volume via `configtree`

The example below is an independent alternative to the API-calling approach in section 6. Replace the sample image with your application image. The image must have Spring Boot supporting Config Data and code consuming both `db.*` properties.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: learning
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: learning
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
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
      containers:
        - name: app
          image: registry.example.com/learning/orders-api:1.0.0
          env:
            - name: SPRING_CONFIG_IMPORT
              value: "configtree:/etc/orders-secrets/"
            - name: SPRING_CLOUD_KUBERNETES_CONFIG_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ENABLED
              value: "false"
          volumeMounts:
            - name: database-credentials
              mountPath: /etc/orders-secrets
              readOnly: true
      volumes:
        - name: database-credentials
          secret:
            secretName: orders-db
            optional: false
            defaultMode: 0440
            items:
              - key: db.username
                path: db.username
              - key: db.password
                path: db.password
```

In this approach, Spring Boot loads `configtree:`; Spring Cloud Kubernetes's Secret PropertySource is disabled. For an application needing only volumes, the Spring Cloud Kubernetes dependency itself may not even be necessary.

Each file under the import directory becomes one property: file `db.password` supplies `db.password`. If `items[].path: password` is used, the resulting property name is `password`. A file containing an entire YAML document needs file import mechanisms; it does not automatically become multiple properties just from using `configtree:`. [Spring Boot Configuration Trees](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.files.configtree)

Do not add `optional:` to hide missing mandatory configuration. An existing import directory also does not prove every business key is present; the application must still validate inputs.

### 4.3. Check Permissions and Readability Inside the Container

```bash
kubectl exec "$POD" -n learning -c app -- id

kubectl exec "$POD" -n learning -c app -- sh -c 'for key in db.username db.password; do if [ -r "/etc/orders-secrets/$key" ] && [ -s "/etc/orders-secrets/$key" ]; then printf "%s: READABLE_NONEMPTY\n" "$key"; else printf "%s: MISSING_UNREADABLE_OR_EMPTY\n" "$key"; fi; done'
```

Expected output is two `READABLE_NONEMPTY` lines. If the image lacks a shell, use a supported inspection mechanism or verify from application code; lacking `sh` is not proof that the mount failed.

When permission errors occur:

- Verify the Java process UID/GID and which group can read the files.
- Check `defaultMode`, target file permissions, and traversal permissions on parent directories.
- For standard Secret volumes, use Pod `fsGroup` when group read access is needed; for CSI, verify driver capabilities.
- Never use running as root or `chmod 777` as a default fix.

`0440` in YAML is octal notation, equivalent to decimal `288` in JSON. [Secret file permissions](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/#set-posix-permissions-for-secret-keys)

`fsGroup` is configured at the Pod level. Note that `fsGroupChangePolicy` has no effect on `secret`, `configMap`, and `emptyDir` volumes; do not rely on that field to fix permission issues on standard Secrets. [Security context and volume permissions](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/#configure-volume-permission-and-ownership-change-policy-for-pods)

## 5. Environment Variable Branch: Right Key, Wrong Mapping

If using environment variables, map each key explicitly instead of assuming a Secret key name automatically becomes the expected Spring property name. The snippet below goes inside the `app` container:

```yaml
env:
  - name: DB_USERNAME
    valueFrom:
      secretKeyRef:
        name: orders-db
        key: db.username
        optional: false
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-db
        key: db.password
        optional: false
```

Spring can resolve `db.username` and `db.password` from the matching variables. If the application uses `spring.datasource.password`, map to `SPRING_DATASOURCE_PASSWORD` or declare the corresponding property mapping.

Commonly overlooked issues include placing `secretKeyRef` in the wrong container, the Pod being in the wrong namespace, or using a variable name the app does not read. When switching to this method, remove the `configtree:` import if the volume is no longer used.

Environment variables sourced from Secrets are populated when the container starts; editing the Secret does not update environment variables in a running process. Recreate the container/Pod through an appropriate rollout process. [Secrets in environment variables](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/#define-container-environment-variables-using-secret-data)

## 6. API Branch: Configure Spring Cloud Kubernetes

### 6.1. Include Dependencies and Enable Property Loading

For the Fabric8 3.3.x example, use the config starter managed by the project BOM:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>
```

A DiscoveryClient starter does not replace a config starter. Pick one client family; never mix Fabric8 and Kubernetes Java Client starters in the same application. [Spring Cloud Kubernetes starters](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/getting-started.html)

Place the following startup config in `application.yaml` of the API-using app:

```yaml
spring:
  application:
    name: orders-api
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: false
      secrets:
        enabled: true
        enable-api: true
        name: orders-db
        namespace: learning
        fail-fast: true
        retry:
          enabled: false
```

This snippet enables only Secret sources to narrow troubleshooting scope; ConfigMap and DiscoveryClient are disabled. Spring Cloud LoadBalancer does not need to be enabled to read Secrets.

`spring.config.import: "kubernetes:"` uses the Config Data mechanism. With this branch, do not combine legacy bootstrap via `spring-cloud-starter-bootstrap` or `spring.cloud.bootstrap.enabled=true`. Source-selection settings must exist before reading the source; they cannot live solely inside the very Secret being looked up. [Kubernetes PropertySource and bootstrap](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html)

### 6.2. Check Every Secret PropertySource Condition

| Setting in 3.3.x example | What to verify |
| --- | --- |
| `secrets.enabled: true` | Secret PropertySource is enabled |
| `secrets.enable-api: true` | Allows reading Secrets via API; in 3.3.x this defaults to `false` |
| `secrets.name: orders-db` | Secret name differs from app name, so it is explicitly declared |
| `secrets.namespace: learning` | Exact namespace storing the Secret |
| `secrets.sources`, if present | No stale entries pointing to a different source |
| `secrets.fail-fast: true` | Source-loading errors surface early |
| `secrets.retry.enabled: false` | Retries disabled in example to observe errors directly |

When no custom name is specified, Secret resolution can fall back to `spring.application.name`; do not assume `orders-api` will automatically find `orders-db`. `fail-fast` handles source-loading failures and does not replace validating every required key or testing target-system login. Legacy properties such as `secrets.paths` must be checked against your exact version; the mount example in this lesson uses `configtree:`. [Secret PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html)

Declaring the namespace explicitly eliminates one variable. When omitted, Spring Cloud Kubernetes resolves it via client configuration and ServiceAccount namespace files; do not assume the result is always the namespace currently selected in your terminal. [Namespace resolution](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/namespace-resolution.html)

### 6.3. Ensure the Pod No Longer Retains Mount-Method Config

When switching from section 4 to API mode, update the Pod template accordingly:

- Use `serviceAccountName: orders-api` and allow token mounting, such as `automountServiceAccountToken: true`.
- Remove `SPRING_CONFIG_IMPORT=configtree:...` so the application's `kubernetes:` setting takes effect.
- Remove the mount approach's `SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED=false` variable.
- Remove unused volumes and volumeMounts, then roll out to get a new Pod.

If automatic token mounting is disabled, another authentication mechanism must be explicitly configured. Never copy an admin token from a personal laptop into an image. In-cluster setups typically use the ServiceAccount token projected into the Pod; the identity running `kubectl` on a personal machine is a different identity. [ServiceAccounts in Kubernetes](https://kubernetes.io/docs/concepts/security/service-accounts/)

## 7. Check RBAC Using the Application's Real Identity

### 7.1. Check `get` and `list` Independently

Suppose the live Pod runs with ServiceAccount `orders-api` in namespace `learning`:

```bash
kubectl auth can-i get secrets/orders-db -n learning --as=system:serviceaccount:learning:orders-api

kubectl auth can-i list secrets -n learning --as=system:serviceaccount:learning:orders-api
```

The caller needs impersonation permissions to use `--as`. If impersonation itself is denied, the output says nothing about the application's Secret read permissions. In systems granting permissions via ServiceAccount groups, also test with the corresponding group context or ask an administrator for full verification. [kubectl auth can-i command](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/)

A `get` returning `yes` does not prove `list` is permitted. Rely on the verb shown in errors and your version's client behavior. Only check `watch` if the component actually watches changes; do not confuse Configuration Watcher errors with the app JVM's permissions.

### 7.2. Namespace-Scoped Permission Example for the API Approach

The ServiceAccount from section 4 can be reused. The example Role below permits reading Secrets with `get` and `list`, suitable for a client performing both operations in the lab namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-secret-reader
  namespace: learning
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-secret-reader-binding
  namespace: learning
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: learning
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-secret-reader
```

This grants Secret read access across the **entire namespace**, not just `orders-db`. `list` can return Secret payloads; application-side label filtering is not a security boundary.

If the client only performs named `get` calls, you can restrict it with `resourceNames: ["orders-db"]` and keep only `get`. Do not apply that blindly to a client that also calls `list` or `watch`: `resourceNames` imposes specific requirements on those queries. RoleBindings must reside in the target resource's namespace; the ServiceAccount subject must carry that account's own namespace. [RBAC semantics and resourceNames](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#referring-to-resources)

Never grant `cluster-admin` to solve a config-reading error. If a client's pattern forces broader reads than your organization allows, consider using volumes instead of the API. Permissions for ConfigMaps, Secrets, and DiscoveryClient resources depend on which features are actually enabled. [Permissions per Spring Cloud Kubernetes component](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/security-service-accounts.html)

### 7.3. Do Not Confuse Authentication Errors with Connection Errors

For 401, inspect credential sources and client configuration. For 403, take the identity and verb from the response to check authorization. For timeouts, DNS, or TLS errors, check the network path to the API server and CA before modifying Roles.

`kubectl auth can-i` run on an admin workstation verifies only one authorization rule; it does not validate the network path, token, or truststore used by the JVM inside the Pod. Similarly, a client configured to hit the wrong cluster can look up the wrong Secret even when namespace and name match.

## 8. Files or API Are Right, Yet Spring Still Lacks the Property

### 8.1. Compare the Property Naming Contract

Write out a trace line for each property:

```text
Application needs: db.password

Volume:
Secret key db.password
  -> items.path db.password
  -> /etc/orders-secrets/db.password
  -> import configtree:/etc/orders-secrets/
  -> Spring property db.password

API:
Secret orders-db / namespace learning
  -> data key db.password
  -> Secret PropertySource
  -> Spring property db.password
```

If code reads `spring.datasource.password` while the source provides `db.password`, declare an explicit mapping. Do not alter the password value to fix a property-name mismatch.

### 8.2. Look for Overriding Sources

In Config Data, an environment variable, Java system property, or CLI argument can override imported sources. Check especially `DB_PASSWORD`, `SPRING_CONFIG_IMPORT`, profile-specific configs, and startup arguments.

For example: the Secret API loaded fine, yet the Pod still carries `DB_PASSWORD` from a prior deployment. Editing the Secret will not change which source wins. Identify **source name and key name** rather than printing values to compare. [Spring Boot PropertySource order](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config)

If using Actuator to inspect sources, restrict access and keep values sanitized. Never expose `env` or `configprops` publicly or enable full raw value display just to debug. [Actuator and sensitive data](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.sanitization)

### 8.3. Validate Required Properties Without Logging Contents

You can add a startup check to an existing Spring configuration class. The snippet below reports only missing key names and works for all three delivery paths:

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.Environment;
import org.springframework.util.StringUtils;

@Bean
ApplicationRunner requireDatabaseCredentials(Environment environment) {
    return args -> {
        for (String key : new String[] {"db.username", "db.password"}) {
            if (!StringUtils.hasText(environment.getProperty(key))) {
                throw new IllegalStateException(
                    "Missing required property: " + key
                );
            }
        }
    };
}
```

Place the bean in a `@Configuration` class or application class scanned by Spring. This check catches missing/blank properties at startup; it does not test whether the password logs in and does not automatically re-run after every refresh.

For validated `@ConfigurationProperties` bindings, review error messages to avoid logging rejected values. When confirming a source, emit only the PropertySource name, present/absent status, and non-sensitive revision markers.

## 9. Secret Updated, but Application Still Uses Old Data

Separate three milestones:

1. The Secret on the API server has a new revision.
2. Data visible to the process has changed.
3. Beans, connection pools, or clients have switched to the new data.

A changed `resourceVersion` confirms only the first milestone. Standard Secret volumes update under eventual consistency; allow propagation time. Mounts using `subPath` do not receive automatic Secret updates. [Secret volume updates](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod)

Do not assume Spring Boot will re-bind beans automatically just because files under `configtree:` changed. Connection pools can also hold old credentials or existing connections after `Environment` updates.

In the lab, an easy-to-verify option is a rollout after updating the Secret:

```bash
kubectl rollout restart deployment/orders-api -n learning
kubectl rollout status deployment/orders-api -n learning
kubectl get pods -n learning -l app=orders-api
```

Then inspect the new Pod, required properties, and a real authentication operation. In production, plan overlap windows between old and new credentials to avoid premature revocation while old Pods or connections remain active.

### When Configuration Watcher Is Present

Troubleshoot Watcher as a separate component: watched namespaces, Watcher's ServiceAccount, read/watch permissions, and the notification path to the application.

On the 3.3 branch, check the `spring.cloud.kubernetes.secret: "true"` label. If the Secret is named `orders-db` while the application is `orders-api`, check target-mapping annotations such as `spring.cloud.kubernetes.secret.apps: "orders-api"`. Verify the HTTP refresh target or Spring Cloud Bus actually receives events. With volumes, refresh timing must also account for projection latency. [Configuration Watcher settings and routing](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html)

Receiving a refresh notification still does not prove beans or pools can swap credentials safely. The in-app `spring.cloud.kubernetes.reload.*` mechanism is deprecated; avoid using it as a default for new designs. [PropertySource Reload status](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/propertysource-reload.html)

## 10. Hands-On Exercise: Induce Each Fault and Record Evidence

Use dummy data in the learning namespace. Pick either the mount or API approach, verify a working baseline first, and change only one condition per run. The scenarios below are planned exercises, not pre-run outputs.

| Trial | Intentional change | Expected evidence | Recovery step |
| --- | --- | --- | --- |
| 1 | In volume, change `secretName` to a nonexistent name | Mount failure event; no useful Java logs yet | Restore exact Secret name |
| 2 | Change `items[].key` to a nonexistent key | Event indicates missing required key | Restore exact key |
| 3 | Mount valid, remove `configtree:` import | File readable; property check reports missing | Restore import |
| 4 | With 3.3.x API, set `enable-api: false` | No properties loaded from Secret API | Re-enable API reading |
| 5 | With API, remove the lesson's RoleBinding | 403 log naming identity and denied operation | Restore RoleBinding |
| 6 | Add `DB_PASSWORD` with other dummy data | Effective source is environment | Remove overriding source |
| 7 | Update Secret when using env vars | Existing Pod does not pick up new variable | Roll out and check new Pod |

After each run, record: symptom, hypothesis, pre-fix evidence, change made, and post-fix evidence. Never record Secret values. If multiple layers were edited together, restore the working state and re-test one change at a time to establish causality.

## 11. Criteria to Confirm Resolution

A single successful `kubectl get secret` is not enough to close the incident. Confirm completion only when:

- The Secret delivery path and exact Pod/container under inspection are identified.
- Secret, namespace, and keys match consuming configuration.
- For mounts: the app process reads the files; for API: identity, permissions, and connectivity are right.
- Spring has all required properties with no unintended overrides.
- The application executes the credential-dependent operation; readiness reflects serving capability per design.
- The update workflow is verified on new Pods or the real refresh mechanism.
- Temporary debug settings and unneeded permissions are removed.

Document the root cause along a concrete chain, for example: "Deployment configured configtree import, but `items.path` created file `password`; application code requires `db.password`; fixing the filename and rolling out verified startup and successful login." This helps future responders reproduce the issue and know exact verification criteria.
