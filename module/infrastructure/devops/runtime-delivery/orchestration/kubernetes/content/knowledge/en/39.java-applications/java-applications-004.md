# Separating Application Configuration and Secrets with ConfigMap and Secret

## 1. Why Must Java Applications on Kubernetes Separate Configuration from the Image?

Suppose a Java `checkout` service runs the exact same build in both staging and production. The application code and JAR do not change, yet the payment service URL, timeouts, log level, and database credentials differ. If all of those values were baked into `application.yml` inside the image, every endpoint change or password rotation would force an image rebuild. Worse still, passwords could leak into Git, container images, pipeline logs, or release documentation.

Kubernetes provides two core objects to decouple operational values from images:

- **ConfigMap:** stores non-sensitive configuration such as internal endpoints, feature flags, timeouts, and log levels.
- **Secret:** stores data requiring stricter access control, such as passwords, access tokens, private keys, or certificates.

Applications can receive these values via **environment variables** or **mounted files inside the container**. Update behavior depends on the delivery method: environment variable values do not change inside a running process, whereas files from a ConfigMap/Secret volume can be updated over time by kubelet, though a Java application **will not reload them automatically** unless explicitly designed to do so.

In the **Java Applications** chapter of the Kubernetes module, the focus is deploying, updating, and operating applications according to **desired state**: images are reused across environments, Deployments declare required configuration, controllers create matching Pods, and changes must remain observable and safely recoverable.

**After this lesson, you will be able to:**

1. Classify which values belong in a ConfigMap, Secret, or external secret management system.
2. Write ConfigMap, Secret, and Deployment manifests for a Java/Spring Boot service.
3. Use `env`, `envFrom`, `configMapKeyRef`, `secretKeyRef`, and volume mounts appropriately.
4. Understand `SPRING_CONFIG_IMPORT=configtree:...` so Spring Boot reads Secrets as file-based properties.
5. Verify configuration changes, perform rolling updates, and rotate credentials safely.
6. Diagnose missing keys, wrong namespaces, file permissions, non-reloading configs, and secret exposure.

## 2. Choosing the Right Place for Each Value

| Data Type | Example | Appropriate Location | Reason |
| --- | --- | --- | --- |
| Service URL without credentials | `https://payments.internal.example.test` | ConfigMap | Varies per environment but is not a password |
| Timeout, retry, log level | `2s`, `INFO` | ConfigMap | Tunable for performance and operations |
| Non-sensitive feature flag | `CHECKOUT_NEW_FLOW=false` | ConfigMap | Externalized from image and easy to version-control |
| Database password | DB password | Secret or integrated secret manager | Requires restricted read access, auditing, and rotation |
| API token, private key | Request signing token, TLS key | Secret or secret manager | Values grant permissions or decrypt data |
| User data | Names, orders, transactions | Database/storage with data policies | Never use ConfigMaps/Secrets as an application data store |
| Large binaries or documents | Large files | Appropriate PV/object storage | ConfigMaps/Secrets are not meant for bulk data storage |

**Do not confuse "non-secret ConfigMap" with "safe to make public".** Internal endpoints, topology, and feature flags can still be restricted under company policy. However, anything capable of authenticating or authorizing access to resources must be managed as a Secret, never placed in a ConfigMap out of convenience.

### 2.1. How ConfigMaps and Secrets Are Similar and Different

| Attribute | ConfigMap | Secret |
| --- | --- | --- |
| API | `v1/ConfigMap` | `v1/Secret` |
| Common data fields | `data`, `binaryData` | `data`, `stringData` |
| Pod injection | Env key/value, `envFrom`, volume | Env key/value, `envFrom`, volume |
| Namespace | Namespaced; Pods generally reference objects in the same namespace | Namespaced; Pods generally reference objects in the same namespace |
| Sensitive data | Unsuitable for credentials | Designed for sensitive data, though still relies on cluster protections |
| Size limit | Up to 1 MiB per ConfigMap | 1 MiB limit per Secret |
| Immutability | Supports `immutable: true` | Supports `immutable: true` |
| Updating env in running Pod | Does not auto-update | Does not auto-update |
| Updating projected volume | Kubelet may update after a delay | Kubelet may update after a delay |

**Base64 is not encryption.** In a Secret, the `data` field encodes values in Base64 to transport binary payloads; anyone permitted to read the Secret can decode them. True security relies on RBAC, etcd protection, encryption at rest, TLS, key management, auditing, and workload permissions.

## 3. Configuration Flow from Git to the Java Process

```mermaid
flowchart TD
    APP["Java source code + JAR<br/>immutable image"] --> DEP["Deployment / Pod template"]
    CM["ConfigMap<br/>non-sensitive config"] --> DEP
    SEC["Secret / external secret manager<br/>credentials, private keys"] --> DEP
    DEP --> ENV["Environment variables<br/>snapshotted at container start"]
    DEP --> VOL["Mounted files in container<br/>may be updated by kubelet"]
    ENV --> JVM["JVM / Spring Boot<br/>configuration binding"]
    VOL --> JVM
    JVM --> PROBE["Health / readiness<br/>logs and SLIs"]
```

**Separation of responsibilities:**

- **Developers** define property names, data types, safe defaults, and validation logic.
- **Operations/GitOps teams** define Deployments along with ConfigMap/Secret references, resources, probes, and rollout strategies.
- **Secret delivery systems** or authorized personnel provision credentials via secure pipelines, secret managers, or dedicated operators.
- **Kubernetes** injects configuration into Pods per spec and maintains desired state; Kubernetes does not verify whether a database password is still valid.
- **Monitoring** confirms the application actually read the config, became Ready, and serves requests; a successful `kubectl apply` alone is insufficient proof.

Because ConfigMaps and Secrets are namespaced, deploying across environments can reuse the exact same image digest while creating environment-specific config resources. Ensure Pod template references point to the right namespace and deployed config version.

## 4. Building a Spring Boot App Using External Configuration

Assume a Spring Boot 3 application on modern Java with Spring Boot Actuator and JDBC. Goals:

- Payment gateway URL and timeout come from a **ConfigMap**.
- JDBC URL comes from a **ConfigMap**, without embedding username/password in the URL string.
- JDBC username/password come from a **Secret**.
- If required properties are missing, the application does not fall back to unsafe default credentials.

### 4.1. Typed Configuration with `@ConfigurationProperties`

```java
package example.checkout;

import java.net.URI;
import java.time.Duration;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "checkout.payment")
public record PaymentProperties(
        @NotNull URI endpoint,
        @NotNull Duration timeout
) {
    public PaymentProperties {
        if (timeout != null &&
                (timeout.isZero() || timeout.isNegative())) {
            throw new IllegalArgumentException(
                    "checkout.payment.timeout must be positive"
            );
        }
    }
}
```

Enable scanning for configuration properties:

```java
package example.checkout;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class CheckoutApplication {
    public static void main(String[] args) {
        SpringApplication.run(CheckoutApplication.class, args);
    }
}
```

**Example scope:** using `@Validated` and Jakarta Validation requires an appropriate dependency (such as Spring Boot validation starter) and a Java/Spring Boot version supporting records and constructor binding. Spring Boot 3 binds single-constructor records without needing `@ConstructorBinding` in this example.

Corresponding properties:

```properties
checkout.payment.endpoint=https://payments.internal.example.test
checkout.payment.timeout=2s
```

When provided via environment variables, Spring Boot supports relaxed binding; the explicit variable names are:

```text
CHECKOUT_PAYMENT_ENDPOINT=https://payments.internal.example.test
CHECKOUT_PAYMENT_TIMEOUT=2s
```

**Naming note:** relaxed binding for environment variables typically converts dots to underscores, drops dashes within segments, and uppercases names. Always test binding with actual property names rather than assuming every underscore convention behaves identically.

### 4.2. Never Log Secrets at Startup

An anti-pattern:

```java
// DO NOT DO THIS:
System.out.println("Database password = " +
        System.getenv("SPRING_DATASOURCE_PASSWORD"));
System.out.println("All environment = " + System.getenv());
```

Log **configuration version identifiers, environment names, and validation status** without printing sensitive values. Even logging a `@ConfigurationProperties` object can leak credentials if `toString()` prints fields. On error, emit messages such as `Missing required database credential` rather than dumping the entire configuration.

### 4.3. Do Not Supply Defaults for Sensitive Credentials

For non-sensitive properties, sensible defaults can live in `application.yml`:

```yaml
checkout:
  payment:
    timeout: ${CHECKOUT_PAYMENT_TIMEOUT:2s}
    endpoint: ${CHECKOUT_PAYMENT_ENDPOINT}
```

This is **Spring Boot `application.yml`**, not a Kubernetes resource. `${...}` tokens are Spring placeholders and must remain intact inside the application file.

For passwords, never set `${DB_PASSWORD:admin123}` or guessable fallbacks. If a Secret is missing, fail fast with an operational message sufficient for diagnosis without revealing credentials.

## 5. ConfigMap: Environment-Specific Non-Sensitive Config

Example in the `shop-test` staging namespace:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-config
  namespace: shop-test
  labels:
    app.kubernetes.io/name: checkout
data:
  SPRING_PROFILES_ACTIVE: "staging"
  CHECKOUT_PAYMENT_ENDPOINT: "https://payments.sandbox.example.test"
  CHECKOUT_PAYMENT_TIMEOUT: "2s"
  SPRING_DATASOURCE_URL: "jdbc:postgresql://postgres.shop-test.svc.cluster.local:5432/checkout"
  MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED: "true"
  LOGGING_LEVEL_ROOT: "INFO"
```

Points to note:

- `data` is a **string -> string** mapping; durations and numbers should also be written as strings in ConfigMaps.
- The illustrative JDBC URL **omits passwords**; database username/password come from a Secret.
- `SPRING_PROFILES_ACTIVE` selects the Spring Boot profile, though it does not guarantee the matching profile file was packaged in the image.
- `MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED` requires Spring Boot Actuator and compatible configuration to expose Actuator health probes.
- A ConfigMap grants neither API access nor database privileges; those are controlled by ServiceAccount/RBAC and the database itself.

Inspecting the ConfigMap in a lab environment:

```bash
kubectl --context staging -n shop-test get configmap checkout-config
kubectl --context staging -n shop-test describe configmap checkout-config
```

ConfigMaps may still contain internal infrastructure addresses, so restrict visibility when pasting outputs into tickets or CI logs.

### 5.1. Injecting All Keys as Environment Variables via `envFrom`

The following sits inside `containers[]` of a Pod template:

```yaml
envFrom:
  - configMapRef:
      name: checkout-config
```

Kubernetes attempts to create env vars for all valid keys. Keys invalid as environment variable names may be skipped and generate an Event; the application can miss configuration even though the ConfigMap exists. Use `envFrom` when keys already follow clean env naming rules and you want to inject the full config set.

**Risk:** `envFrom` injects *every* key in the resource into the container. If unrelated keys are later added to the ConfigMap, they still enter the container environment. For strict control, select individual keys via `configMapKeyRef`.

### 5.2. Injecting Individual Keys via `configMapKeyRef`

```yaml
env:
  - name: CHECKOUT_PAYMENT_TIMEOUT
    valueFrom:
      configMapKeyRef:
        name: checkout-config
        key: CHECKOUT_PAYMENT_TIMEOUT
```

When `optional` is omitted, both the ConfigMap and key must exist for the Pod to start. Only set `optional: true` when the application safely handles missing values; never use it to mask a required configuration.

## 6. Secret: Providing Credentials Without Baking Them into Images

### 6.1. Representing a Secret in YAML

Manifest **only for explaining syntax in a lab environment**, using a fake password:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: checkout-db
  namespace: shop-test
type: Opaque
stringData:
  spring.datasource.username: "lab_checkout"
  spring.datasource.password: "DEMO_ONLY_NOT_A_REAL_PASSWORD"
```

`stringData` lets you supply plaintext strings, which the API server converts into `data` upon storage. Exporting the Secret displays `data` in Base64, **not** encrypted data. `stringData` is write-only and has caveats with **server-side apply**, so consider how your real Secret management workflow operates.

**Never commit manifests containing real credentials into Git, chat, PRs, CI artifacts, or images.** The value shown here is a dummy placeholder and must never be used as a real password. In production, provision Secrets via an approved secret delivery system, secret-manager operator, or audited secure workflow.

### 6.2. Secrets Have Different Types

`Opaque` suits arbitrary application data. Kubernetes also defines types such as `kubernetes.io/tls` for TLS certificates and private keys, or `kubernetes.io/dockerconfigjson` for image pull credentials. Each type enforces structure and semantics; do not pick the wrong Secret type just to bypass a validation tool.

Secrets are **namespaced** resources. A Pod in `shop-test` cannot use `secretKeyRef.name: checkout-db` to reference a Secret that only exists in `shop-prod`. Provision separate Secrets per environment or integrate a secret manager—never copy production credentials into staging.

## 7. Two Ways to Inject Secrets into Java: Env vs. File

### 7.1. Approach A — `secretKeyRef` as Environment Variables

In the container spec:

```yaml
env:
  - name: SPRING_DATASOURCE_USERNAME
    valueFrom:
      secretKeyRef:
        name: checkout-db
        key: spring.datasource.username
  - name: SPRING_DATASOURCE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: checkout-db
        key: spring.datasource.password
```

Spring Boot automatically maps these env vars to `spring.datasource.username` and `spring.datasource.password` when DataSource auto-configuration and a JDBC driver are present. This is straightforward for existing apps and needs no file-reading code changes.

**Key limitation:** Environment variable values are snapshotted when the container starts. When the Secret changes, a running Java process **never receives the new values** from env vars; Pods/containers must be recreated via a rollout to pick up updated env vars.

Env vars can appear in process inspection, diagnostic dumps, environment logs, or debugging tools for users with sufficient privileges. Never treat env injection as hiding a Secret from the process itself or from admins with node/container access.

### 7.2. Approach B — Mounting a Secret as Files

In `spec.volumes`:

```yaml
volumes:
  - name: db-credentials
    secret:
      secretName: checkout-db
      defaultMode: 0440
```

In the container spec:

```yaml
volumeMounts:
  - name: db-credentials
    mountPath: /run/secrets/checkout
    readOnly: true
```

Kubernetes populates files corresponding to the Secret keys:

```text
/run/secrets/checkout/spring.datasource.username
/run/secrets/checkout/spring.datasource.password
```

`defaultMode: 0440` illustrates owner/group read permissions on mounted files. In JSON-serialized YAML, the equivalent decimal is `288`; check how your YAML parser/tooling handles octal literals and verify effective permissions. Actual access also depends on UID/GID, `fsGroup`, volume implementation, and security policies.

Secret volumes are **read-only** and managed by kubelet via appropriate mount mechanisms. Never bake password files into images or copy Secrets onto a writable container layer "for easier reading".

### 7.3. Spring Boot Reading `configtree`

Spring Boot 2.4+ supports importing config data from a directory tree:

```text
SPRING_CONFIG_IMPORT=configtree:/run/secrets/checkout/
```

With the mount above, filenames `spring.datasource.username` and `spring.datasource.password` become property keys, and file contents become their values. `SPRING_CONFIG_IMPORT` can be set in Deployment `env` or in `application.yml`.

If **required**, use `configtree:/run/secrets/checkout/` so startup fails when the config source is missing per Spring's config import behavior. Only use the `optional:` prefix when running without the Secret is genuinely valid. An unmounted Secret volume can also block Pod initialization before the JVM even starts.

For Spring Boot to configure JDBC automatically, the app needs DataSource/JDBC driver dependencies and compatible properties. `configtree` only supplies **properties**—it does not create databases or verify credentials.

### 7.4. Comparing the Two Approaches

| Criterion | Secret as env | Secret mounted as file |
| --- | --- | --- |
| Ease of adoption for legacy apps | Usually easy, supported via `System.getenv`/Spring env | May require config import or file-reading code |
| Value updates when Secret changes | Does not update in the running process | Projected files can update after a sync delay |
| Does Java auto-reload? | No | **Not by default**; requires refresh logic or restart |
| Exposure vectors | Env dumps, process inspection, diagnostics | File permissions/mount visibility, debug/file copy |
| Access governance | Kubernetes Secret read permissions and process inspection access | Kubernetes Secret read permissions and mount/file mode |
| When appropriate | Apps configured once at startup | Frameworks supporting file trees, certs/keys, planned rotation |

Neither approach is "immune" to an attacker with root on the Node or control of the application process. Choose based on system lifecycle and risk profile.

## 8. Complete Deployment Manifest for the Spring Boot Example

The example below uses a **ConfigMap via `envFrom`** and a **Secret via a `configtree` volume**. It assumes namespace `shop-test`, ConfigMap `checkout-config`, and Secret `checkout-db` exist with the earlier keys, along with a tested Spring Boot 3 image.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: shop-test
  labels:
    app.kubernetes.io/name: checkout
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app.kubernetes.io/name: checkout
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
      containers:
        - name: checkout
          image: registry.example.test/checkout:replace-with-tested-image
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: checkout-config
          env:
            - name: SPRING_CONFIG_IMPORT
              value: "configtree:/run/secrets/checkout/"
          resources:
            requests:
              cpu: 200m
              memory: 384Mi
            limits:
              cpu: "1"
              memory: 768Mi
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
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: db-credentials
              mountPath: /run/secrets/checkout
              readOnly: true
            - name: temp-files
              mountPath: /tmp
      volumes:
        - name: db-credentials
          secret:
            secretName: checkout-db
            defaultMode: 0440
        - name: temp-files
          emptyDir:
            sizeLimit: 128Mi
```

**This is a learning manifest, not ready for direct production use.**

- `registry.example.test/...` is a placeholder; substitute a real image, preferring an immutable digest per supply chain policy.
- Actuator starter and health paths must exist and match context path/port; some apps need extra settings to expose probes.
- In Spring Boot, `/actuator/health/liveness` reflects the configured liveness health group, not all external dependencies. Readiness can be customized to reflect traffic-serving readiness, while avoiding tying liveness to external dependencies that could trigger cascading Pod restarts.
- `runAsUser: 10001` is valid only when the image and app directories allow it; `readOnlyRootFilesystem` requires dedicated writable volumes for temp directories if needed by the runtime/framework.
- `fsGroup` can affect permissions on supported volumes; effective file readability depends on mount implementation and policy. Do not treat `fsGroup` as a universal fix for every filesystem/PVC.
- `emptyDir` is non-persistent; it only holds temporary files and is deleted when the Pod is deleted.
- `maxUnavailable: 0` helps prevent replica drops during rollouts, yet **does not guarantee zero downtime** under insufficient cluster capacity, misconfigured probes, Pod crashes, node failures, or Service routing gaps.

### 8.1. Why Keep Passwords Out of ConfigMaps?

The Deployment only holds a **reference** to the Secret; password values never appear in the Deployment definition. Secret management workflows can rotate credentials independently of source code and images, coordinating rollouts or reloads as compatible with the application. Nevertheless, anyone permitted to read Secrets or exec into privileged containers can still inspect values, so RBAC and platform security remain essential.

## 9. Spring Boot Configuration: Precedence and Environment Variables

Spring Boot aggregates multiple property sources: packaged `application.yml`, profile-specific configs, OS environment variables, system properties, command-line arguments, and config data imports. **Exact precedence order** depends on the version and import style; do not guess solely from source names.

Example:

```text
Inside JAR:
  checkout.payment.timeout=5s

From ConfigMap / env:
  CHECKOUT_PAYMENT_TIMEOUT=2s

Expected result:
  Checkout PaymentProperties.timeout = 2s
```

In typical Spring Boot setups, environment variables take higher precedence than packaged `application.yml` values. However, mixing environment variables, command-line flags, external profile files, and configtree for the same key invites unintended overrides.

**Rule of thumb:** each configuration group should have one clear **source of truth**. For instance:

- Operational non-secrets: ConfigMap managed via GitOps/config repo.
- Credentials: secret manager or dedicated Secret workflow.
- Safe defaults: packaged `application.yml` for non-mandatory values.
- Emergency overrides: require a change record, then reconcile back to the canonical source after the incident.

Avoid defining the same key simultaneously in a ConfigMap, inline `env.value`, CLI `--spring.datasource.password=...`, and configtree. Trying to trace "which value wins" can even leak secrets through logs or process arguments.

### 9.1. Distinguishing Environment Variables from `application.yml` Files

With `envFrom`, keys must be valid env var names and are bound by Spring Boot's env binding rules. When mounting a ConfigMap containing `application.yml` as a file, Spring Boot must be told where to load it (`spring.config.import`, external config location, or equivalent). **Simply mounting a file into an arbitrary directory does not make Spring Boot read it.**

## 10. Mounting a ConfigMap as a File Instead of Env

A ConfigMap can hold `application.yaml` as a single key:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-spring-config
  namespace: shop-test
data:
  application.yaml: |
    checkout:
      payment:
        endpoint: https://payments.sandbox.example.test
        timeout: 2s
    logging:
      level:
        root: INFO
```

Mount it into the container:

```yaml
# Pod spec snippet; not a complete manifest.
containers:
  - name: checkout
    image: registry.example.test/checkout:replace-with-tested-image
    volumeMounts:
      - name: spring-settings
        mountPath: /etc/checkout-config
        readOnly: true
    env:
      - name: SPRING_CONFIG_ADDITIONAL_LOCATION
        value: "file:/etc/checkout-config/"
volumes:
  - name: spring-settings
    configMap:
      name: checkout-spring-config
```

`/etc/checkout-config/application.yaml` can then be loaded as external config by Spring Boot. Verify your Spring Boot version and property source precedence, as additional file locations behave differently from `configtree` in the Secret example.

If you only need specific keys, use `items` to restrict which files are projected:

```yaml
volumes:
  - name: spring-settings
    configMap:
      name: checkout-spring-config
      items:
        - key: application.yaml
          path: application.yaml
```

**Warning:** mounting a volume over a directory hides any existing files in the image at that path; pick a dedicated config mount path. Conversely, if you use `subPath` to mount a single file into an existing directory, updates made to the ConfigMap/Secret **are not automatically propagated** into that mount.

## 11. Does Updating a ConfigMap/Secret Give Java the New Values?

### 11.1. Configuration Lifecycle Table

| Delivery method | Does value update after editing ConfigMap/Secret? | Does JVM/Spring Boot automatically use the new value? |
| --- | --- | --- |
| `env` with `configMapKeyRef`/`secretKeyRef` | **No** in running containers | No; requires Pod restart/recreation |
| `envFrom` | **No** in running containers | No; requires Pod restart/recreation |
| Standard ConfigMap/Secret volume | Kubelet may update files after a sync delay | Not by default; must reload or restart |
| Volume with `subPath` | Does not receive source updates | No; requires mount/Pod recreation |
| External secret provider/CSI | Depends on driver/config and rotation support | Still depends on whether app re-reads or restarts |

For standard ConfigMap/Secret volumes, kubelet updates files according to its Node sync/cache interval. Updates are neither instantaneous nor governed by a cluster-wide SLA. Projected volume files swap atomically via symlinks, so an app holding an open file descriptor or failing to reopen files will not see new data.

**Crucial for Java:** Spring Boot typically binds startup values into objects/beans once. Seeing a mounted file change **does not prove** the DataSource, HTTP client, or `PaymentProperties` bean updated. Unless safe dynamic reload logic is built in, perform a controlled rolling restart.

### 11.2. Rollout Restart After Env or Secret Changes

Example **workload-mutating** operation—run only under an approved deployment workflow:

```bash
# Inspect objects first:
kubectl --context staging -n shop-test get deployment checkout
kubectl --context staging -n shop-test get configmap checkout-config
kubectl --context staging -n shop-test get secret checkout-db

# After updating and confirming change policy:
kubectl --context staging -n shop-test rollout restart deployment/checkout
kubectl --context staging -n shop-test rollout status deployment/checkout
```

`kubectl rollout restart` updates a Pod template annotation so the controller creates new Pods. It is not read-only: it replaces replicas, affects active connections, and can trigger startup delays or resource spikes. Before rolling out, check requests/limits, probes, PDBs, spare capacity, and dependency health.

In GitOps workflows, imperative restarts can be reverted by reconciliation or create drift. Prefer config-driven rollout triggers such as:

- Using versioned ConfigMap/Secret names and updating references in the Pod template via PR.
- Updating a non-sensitive Pod template annotation derived from config state to create a new revision.
- Using a dedicated reloader controller if your organization has tested, authorized, and monitored it.

Never put a hash of a weak password into a public annotation to trigger rollouts: low-entropy secret digests invite offline guessing. Rollout triggers must never leak sensitive content.

### 11.3. Database Credential Rotation Requires Two-Sided Coordination

A real-world rotation workflow typically includes:

1. Provision the new credential in the database/identity provider, verifying permissions and overlap window.
2. Push the new credential into the managed Secret with an audit trail and rollback path per policy.
3. Trigger a rollout/reload within acceptable disruption bounds; verify new Pods authenticate without logging values.
4. Monitor JDBC connections, connection pools, error rates, p95/p99 latency, and readiness.
5. Only after all workloads/replicas use the new credential and no old connections remain needed, revoke the old credential.

If a database allows only one shared password without dual credentials, plan a proper cutover window to minimize downtime and handle reconnects. Never overwrite a Secret and immediately revoke the old password while running Pods still hold it in env vars or connection pools.

## 12. Immutable ConfigMaps/Secrets and Versioned Configuration

Kubernetes supports:

```yaml
immutable: true
```

on ConfigMaps and Secrets. When marked immutable, `data`/`binaryData` cannot be edited in place on the same object; this reduces accidental edits and lowers API server watch load in large clusters.

Release-based naming example:

```text
checkout-config-v14
checkout-db-v8
```

The Deployment template references the explicit versioned name; on config changes, create a new versioned object and update the template to trigger a rolling update. This makes it easy to trace **which release used which config**.

**Points to note:**

- You cannot edit an immutable resource's data in place; changes require a new object or delete/recreate under evaluated policy and impact.
- Deleting and recreating under the same name can disrupt running Pods/volumes; versioned names + controlled rollouts are far more predictable.
- Delete older versioned resources only once no active workloads or rollbacks depend on them.
- Immutability prevents in-place mutation of an object, not unauthorized reads—it does not replace RBAC, encryption, auditing, or backups.

If using tooling like Kustomize `configMapGenerator`, understand how hashed names are generated and references rewritten. When generating Secrets, protect sensitive inputs and rendered manifests carefully; Base64-encoded YAML is not protected.

## 13. Protecting Secrets in a Kubernetes Cluster

### 13.1. RBAC and Namespace Scope

Never grant broad Secret read access to all developers, CI runners, or apps. Anyone with `get/list/watch` on Secrets in a scope can access credentials belonging to other workloads.

Example permission checks **without printing values**:

```bash
kubectl --context staging auth can-i get secrets -n shop-test
kubectl --context staging auth can-i list secrets -n shop-test
kubectl --context staging -n shop-test get secret checkout-db
kubectl --context staging -n shop-test describe secret checkout-db
```

`kubectl describe secret` normally displays metadata and key byte sizes, **not values**. Still, key names and metadata can themselves be sensitive. Avoid `kubectl get secret checkout-db -o yaml`, `jsonpath='{.data...}'`, or decoding secrets when you only need to confirm existence.

**Common misconception:** a Pod's ServiceAccount does not automatically need RBAC `get secrets` just so kubelet can mount a Secret referenced in the Pod spec. Kubelet fetches Secrets via Node/Kubernetes mechanisms and permissions. Do not grant `get/list secrets` to an application unless the application directly queries the Kubernetes API for Secrets.

### 13.2. Additional Protection Layers

- **Encryption at rest:** configure Secret encryption in etcd/KMS where supported; define key ownership, rotation, and restore procedures.
- **API TLS:** verify CA certificates; never use `insecure-skip-tls-verify` to bypass certificate errors.
- **Audit logs:** record Secret reads/writes per policy without logging secret payloads.
- **Namespace isolation + workload security:** restrict Pod and host privileges, avoiding unnecessary privileged containers.
- **CI/Git security:** enforce secret scanning, never commit plaintext or rendered Secrets, and limit CI artifact retention.
- **External secret stores:** integrate cloud secret managers, Vault, or dedicated operators when rotation, auditing, and central governance are needed; assess risks of workload identity, CSI drivers, and webhooks.
- **Recovery policies:** ensure backups of Secrets, KMS keys, and cluster/app state stay consistent; backups themselves can contain credentials.

**A Secret object is not a complete security boundary on its own.** Credentials can still leak via Pod processes, logs, `exec`, backups, or overly broad accounts.

### 13.3. Avoid Viewing or Copying Values During Troubleshooting

When a Pod fails to start, engineers usually only need to verify the **Secret name, key list, namespace, mount events, and file permissions**. Printing passwords to a terminal is unnecessary to confirm a key exists.

If verifying credentials is unavoidable, use a controlled app/business test or dedicated validation mechanism; avoid leaving credentials in shell history or CI logs. For suspected Secret leaks, follow your runbook to rotate/revoke and audit access.

## 14. Pre-Cluster Manifest Checks

For the example Java app, check **three objects together**: ConfigMap, Secret references, and Deployment.

| Check | Reason |
| --- | --- |
| All three in the same namespace | Env/volume references cannot resolve ConfigMaps/Secrets across namespaces |
| Exact key spelling | Spring Boot binding depends on exact property/env names |
| No credentials in ConfigMap | Prevents secret leakage in Git/CLI/CI artifacts |
| Secret has all required keys | Missing keys can block container creation |
| `SPRING_CONFIG_IMPORT` and mount path match | Gives Spring Boot the right path to read files |
| Valid file permissions and UID/GID | Prevents `AccessDeniedException` |
| Right image and dependencies | Config cannot fix a JAR missing a JDBC driver or Actuator |
| Accurate probes/ports | Prevents Pods staying Running while NotReady |
| Sensible resource requests/limits | Prevents `Pending` or JVM OOM |
| Rollout plan and SLIs | New config can break requests even when Pods are Ready |

### 14.1. Validating Against the Kubernetes API in Staging

Assuming non-secret manifests reside in prepared files on an admin/CI workstation:

```bash
kubectl --context staging -n shop-test \
  apply --dry-run=server --validate=strict -f configmap-lab.yaml

kubectl --context staging -n shop-test \
  apply --dry-run=server --validate=strict -f deployment-lab.yaml

kubectl --context staging -n shop-test \
  diff -f deployment-lab.yaml
```

`configmap-lab.yaml` and `deployment-lab.yaml` are example filenames; prepare real files before running. **Never feed a plaintext Secret manifest containing production credentials into a pipeline** just to dry-run. Manage real Secrets via your approved secret management tooling.

`--dry-run=server` does not persist objects, so if a Deployment references a ConfigMap/Secret not yet created in staging, dry-run may accept the Pod spec without proving runtime mounts will succeed. `kubectl diff` returns exit code 1 when *differences exist*, which is not inherently an error; review the diff output carefully.

### 14.2. Deploying and Verifying in Staging

Only after operational approval:

```bash
# Cluster-mutating commands: run only with verified lab manifests.
kubectl --context staging -n shop-test apply -f configmap-lab.yaml
kubectl --context staging -n shop-test apply -f deployment-lab.yaml

kubectl --context staging -n shop-test rollout status deployment/checkout
kubectl --context staging -n shop-test get pods -l app.kubernetes.io/name=checkout -o wide
kubectl --context staging -n shop-test get events \
  --sort-by=.metadata.creationTimestamp
```

Secret `checkout-db` is provisioned beforehand through a secure process, not created with real values by this illustrative script. Once Pods are Ready, run a test request and verify sandbox database connectivity rather than stopping at `rollout status`.

## 15. Troubleshooting Configuration Issues in Java/Kubernetes

### 15.1. Symptom Table

| Symptom | Possible Cause | Evidence to Inspect |
| --- | --- | --- |
| `CreateContainerConfigError` | Missing ConfigMap/Secret key used by env, or invalid container config | `kubectl describe pod`, Events, names/keys/namespace |
| `FailedMount`, Pod stuck in `ContainerCreating` | Secret/ConfigMap volume missing or mount failure | Pod Events, volume spec, node/kubelet |
| Java startup fails on missing property | Wrong env name, wrong `SPRING_CONFIG_IMPORT` path, source not loaded | Spring Boot logs **without printing secrets**, config binding/validation |
| `AccessDeniedException` reading file | UID/GID, `defaultMode`, mount policy, image file path | `id`, `stat`, securityContext, and mount |
| Pod `Running` yet `NotReady` | Wrong probe path/port or dependency unavailable | Pod Events, Actuator status, app logs |
| ConfigMap edited but app uses old values | Env did not change or Java did not reload beans | Pod creationTimestamp, env injection method, rollout history |
| Mounted Secret file updated yet JDBC uses old password | Connection pool/bean retained startup value | App version, pool metrics, rollout/rotation timeline |
| DB returns `authentication failed` | Invalid credentials, wrong DB target, account privileges | Redacted error code logs, sandbox DB audit logs |
| `Secret not found` | Wrong namespace/name or external secret not synced yet | Resource metadata, operator status, Events |
| Some env keys were not created | `envFrom` contains keys invalid as env var names | Pod Events, ConfigMap key list |
| Pod `OOMKilled` after rollout | Heap/native memory vs. memory limits mismatch | Last State, exit reason, memory usage, JVM flags |

**Investigation order:** Pod Events -> Pod spec (references) -> ConfigMap/Secret state **without reading values** -> timestamped Java logs -> rollout/change timeline -> appropriate connectivity/probe tests.

### 15.2. Appropriate Read-Only Commands

```bash
kubectl --context staging -n shop-test get deployment checkout -o wide
kubectl --context staging -n shop-test get pods -l app.kubernetes.io/name=checkout -o wide
kubectl --context staging -n shop-test describe pod <pod-name>
kubectl --context staging -n shop-test logs <pod-name> -c checkout \
  --timestamps --tail=200
kubectl --context staging -n shop-test get configmap checkout-config
kubectl --context staging -n shop-test describe secret checkout-db
kubectl --context staging -n shop-test rollout history deployment/checkout
```

Do not run `kubectl exec ... env` or `printenv` on Pods holding Secrets when you only need metadata diagnostics: those commands can expose passwords/tokens. Never paste entire Secret objects into tickets.

### 15.3. File Updates and Disappearing Files While JVM Holds Handles

With projected Secret/ConfigMap volumes, kubelet switches symlinks atomically to the new file generation. Java code calling `Files.readString(path)` on each read can pick up updated files, whereas code holding an old `InputStream` or beans bound at startup will not see changes. Design dynamic reload to be **thread-safe**, validating new values before atomically swapping in-memory config; without such a design, prefer a controlled restart.

## 16. Case Study: Password Rotation Leaves Some Pods Failing JDBC

**Illustrative scenario:** `checkout` runs three replicas. Security rotates the database password in Secret `checkout-db`. Two new Pods created during rollout work normally, while one remaining old Pod keeps throwing authentication errors when opening new connections.

**Example timeline:**

```text
10:00 UTC  New account/credential provisioned in database
10:03 UTC  checkout-db updated in shop-prod
10:04 UTC  Two new Pods start up, datasource connects cleanly
10:05 UTC  One old Pod not yet replaced because rollout stalled
10:06 UTC  Old credential revoked prematurely
10:07 UTC  Old Pod opens a new connection: authentication failed
```

This is a hypothetical example, not real incident data.

**Analysis:** If the old Pod received its password via `secretKeyRef` env vars, updating the Secret **did not change its env**. Even with `configtree` files, Spring Boot/DataSource does not rebuild connection pools automatically on file change. Revoking the old credential before all Pods switched caused partial failures.

**Safe procedure:**

1. Record Pod UIDs, image digests, Pod creation times, and Secret change timestamps **without reading passwords**.
2. Check Deployment desired/available replicas, Events, `rollout status`, and DB errors per Pod/version.
3. Determine which Pods use env injection versus volume/configtree and verify actual app reload behavior.
4. In staging, rehearse credential overlap and full-replica rollout; if production is already broken, recover per the approved DB/Secret runbook.
5. Only after every Pod serves cleanly on the new credential and no connections use the old one, revoke the old credential.
6. Verify JDBC error rate, readiness, and request success rate after rotation.

**Lesson:** updating a Secret is a configuration-management event; switching the credential **actively used** by the application is a rollout/refresh process that must be verified via business signals.

## 17. Controlled Lab Practice

**Prerequisites:** A staging/lab namespace, a Spring Boot image with test endpoints, and a sandbox/mock database; an account authorized for lab resources. Never use production Secrets or databases.

### Exercise A — Change a ConfigMap Without Rebuilding the Image

1. Create a ConfigMap with `CHECKOUT_PAYMENT_TIMEOUT=2s` and a sandbox endpoint.
2. Deploy a two-replica Deployment using `envFrom` and observe the app reading config at startup.
3. Update the timeout in the test ConfigMap to `4s`; observe that the running Java processes **do not pick up the new env automatically**.
4. Perform an approved lab rollout restart, wait for `rollout status`, and verify the new timeout.
5. Confirm the image digest before and after **did not change**; only the Pod template/revision and configuration changed.

### Exercise B — Secret Env vs. Secret Volume

1. Create a Secret with **dummy values** in the lab namespace via an approved workflow.
2. Run two sample Pods: one using `secretKeyRef` env vars, one using a `configtree` volume.
3. Verify both start without printing credentials; check only success/authentication status against the sandbox DB.
4. Rotate the dummy value in the test Secret and track timestamps. Verify env vars do not change; volume files update after a sync delay.
5. Check whether Spring Boot/DataSource actually switches to the new credential. If not, perform a policy-compliant rollout.

### Exercise C — Missing Key or Wrong Mount Path

1. In staging, change a referenced key to a non-existent name in `secretKeyRef`.
2. Inspect Pod Events and identify `CreateContainerConfigError` or the corresponding error; do not try to print Secret contents.
3. Restore the valid key and confirm the Pod starts.
4. Test a `configtree` variant with an incorrect mount path, inspect startup logs, and distinguish **Secret volume not mounted** from **Spring failing to import the right path**.

### Exercise D — Preventing Secret Exposure

1. Verify the application ServiceAccount lacks `list secrets` permission unless required.
2. Verify CI pipelines do not print env/passwords and do not retain plaintext Secrets in artifacts.
3. Using a test account only, verify Secret RBAC permissions; log allow/deny and audit results without recording values.
4. Draft a credential rotation/revocation checklist and designate an approver.

**Completion criteria:** the same Java image deploys cleanly across different environment configs; no secrets live in images or Git repositories; the learner can explain why env and volume delivery differ on updates; Pods reach Ready and business tests pass without exposing credentials.

## 18. Pre-Production Checklist

| Question | Expected Result |
| --- | --- |
| Which configs are non-sensitive vs. secret? | Clear classification and ownership |
| Is the Java image environment-agnostic? | Reusable image digest, no hardcoded endpoints/passwords |
| Are ConfigMap namespace, name, and keys right? | Match `envFrom`/`configMapKeyRef`/volume specs |
| Are Secrets provisioned safely? | No plaintext production secrets in Git/CI/Containerfiles |
| Are Secret keys and mount paths right? | `secretKeyRef`/configtree files map cleanly to the app |
| Does Spring Boot bind properties properly? | Typed config/validation, startup verified in staging |
| Is property source precedence understood? | No unintended overrides |
| Can UID/GID read Secret files? | Matching mount/file mode and `securityContext` |
| Are probes and app ports right? | Readiness/liveness/startup truly verified |
| Are Secrets protected in API/etcd/KMS? | RBAC, encryption at rest, audit, and TLS per policy |
| Is the update/rollout mechanism clear? | Env restart; volume refresh + Java reload or restart |
| Does rotation allow safe credential overlap? | No premature revocation; connection pools accounted for |
| Is there per-Pod/version observability? | Logs/metrics/SLIs, rollout status, Events |
| Is there a config rollback plan? | Versioned config/Secret or valid restore procedure |
| Is `subPath` avoided if auto-update is needed? | `subPath` limitations evaluated |
| Tested with missing ConfigMap/Secret? | Intentional fail-fast or deliberate optional handling |
| Does GitOps manage changes and drift? | PRs, approvals, field ownership, release audit |

## 19. Summary

Running Java applications safely on Kubernetes requires more than a Deployment running a JAR. **ConfigMaps** supply environment-specific non-sensitive settings; **Secrets** provide controlled delivery for sensitive data, yet still rely on RBAC, encryption, auditing, and key management for real protection. Kubernetes injects both via env vars or files, and that choice determines how configuration refreshes behave.

In Spring Boot, `@ConfigurationProperties` binds and validates operational data, while `configtree:` reads file-mounted credentials. When a ConfigMap or Secret changes, **never assume the JVM or connection pools reload automatically**: design safe refresh handling or roll out new Pods tied to the config version. Always verify startup, readiness, Service traffic, and downstream connections rather than trusting a successful `kubectl apply`.

Separating configuration sources, secret sources, and rollout lifecycles lets you reuse immutable images across staging and production, lowers credential-leak risk, improves traceability, and allows Kubernetes controllers to converge smoothly on desired state without unintended downtime.
