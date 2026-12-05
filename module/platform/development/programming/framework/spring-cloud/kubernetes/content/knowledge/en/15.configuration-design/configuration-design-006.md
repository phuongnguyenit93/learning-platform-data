# Versioning ConfigMaps and Secrets Together with Deployment Manifests

## Design Goals

In the **SPRING_CLOUD_KUBERNETES** module, application configuration must be managed alongside how the application is deployed. A release should be able to answer: which image is running, which ConfigMap is being read, which credential version is in use, and how can that combination be rolled back?

After this lesson, you will be able to:

- Construct a release with a consistent image, ConfigMap, Secret reference, and Pod template.
- Choose between versioned names, hash suffixes, and checksums in the Pod template.
- Deploy configuration changes, observe Pods, and roll back conditionally.
- Distinguish updating Kubernetes resources from updating values inside Spring.
- Choose the proper role for Spring Cloud Kubernetes Config, Configuration Watcher, and RBAC.

This lesson belongs to the **Configuration Design** chapter. Examples use the ordering service `orders` in the `shop` namespace. This design follows **configuration fixed for a Pod's lifetime; configuration changes via rollout**, suited for cases requiring clear traceability and rollback.

## 1. The Release Unit Is a Combination

If a Deployment uses fixed names `orders-config` and `orders-db`, editing the data of those two resources changes the meaning of the exact same manifest. An older commit only records the reference names and may not recover the old data.

Treat a release as a combination:

```text
Release =
  identified image
  + non-sensitive configuration version
  + secret version/reference
  + Pod template
  + namespace and profile
  + compatibility conditions with external systems
```

Design example:

| Release | Illustrative Image | ConfigMap | Secret | Purpose |
|---|---|---|---|---|
| R1 | orders:1.8.0 | orders-config-r1 | orders-db-v1 | Initial baseline |
| R2 | orders:1.8.0 | orders-config-r2 | orders-db-v1 | Business configuration change only |
| R3 | orders:1.8.1 | orders-config-r3 | orders-db-v2 | Application and credentials change |

Images in the table are readable labels. In environments requiring exact reproducibility, manifests should pin images by digest `registry/path@sha256:...`; tags can be reassigned if the registry does not block retagging.

You do not need to create a new Secret for every timeout tweak. Create a new Secret version only when secret contents or the contract using them changes. Release ledgers store **version identifiers**, not passwords.

A useful rule is: **a released configuration name has only one content payload for as long as it is retained**. Suffixed names make identification visible; workflows and protection policies are what enforce the rule.

## 2. Changing Data Does Not Mean the Application Changed Configuration

| How the Application Receives Data | What Happens When Editing a Same-Named Resource | How It Is Controlled in This Lesson |
|---|---|---|
| `env`, `envFrom`, `secretKeyRef` | Environment variables inside a running container are not updated | Create new Pods |
| ConfigMap/Secret mounted as a volume | Files projected into the volume may update after a delay | Use versioned resource names and read at startup |
| Volume mount via `subPath` | Does not receive automatic ConfigMap/Secret updates | Do not use to demonstrate live updates |
| Spring reads config file at startup | File changes do not automatically make all beans re-read values | Rollout or dedicated refresh design |
| Spring Cloud Kubernetes reads via API | Outcome also depends on configured sources and refresh mechanism | Explicitly specify source names and access permissions |

Kubernetes separately documents the update behavior of environment variables, volumes, and `subPath` in [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/) and [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

There is no atomic transaction spanning ConfigMap, Secret, Deployment, and JVM state. Therefore, the release process must create dependencies first, switch references in the Pod template next, and then verify the application actually serves requests.

## 3. Choosing a Versioning Strategy

| Approach | What Triggers a Pod Template Change | What Must Be Managed |
|---|---|---|
| Manual naming, such as `orders-config-r2` | Reference in volume or environment variable | Never reuse a name with different content |
| Kustomize generated hash suffix | Generated names and references are rewritten | Inspect rendered manifests, retain older versions |
| Keep fixed name, add checksum annotation | Annotation inside `spec.template.metadata` | Keep a separate copy of older data to enable rollback |

Checksums should only be computed deterministically from defined inputs, rather than entered as symbolic manual values. If an annotation sits on the Deployment's `metadata.annotations` instead of under `spec.template`, changing that annotation does not trigger a rollout.

A Deployment triggers a rollout when its Pod template changes; editing a same-named ConfigMap or Secret alone does not create a new Deployment revision. See [Deployment update mechanism](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#updating-a-deployment).

**Choice for the main example:** versioned names with `immutable: true`. For immutable ConfigMaps/Secrets, data cannot be modified or switched back to mutable; a new resource must be created. This flag does not forbid deleting the resource, so you must still control delete permissions and avoid deleting and recreating under the same name. See [immutable configuration](https://kubernetes.io/docs/tutorials/configuration/updating-configuration-via-a-configmap/).

## 4. Example R1: Matching Configuration, Secrets, and Deployment

### 4.1. Practice Prerequisites

The example assumes:

- Namespace `shop` already exists and you are using the right Kubernetes context.
- A Spring Boot `orders` application image exists supporting externalized configuration, Spring Boot Actuator, JDBC, and the PostgreSQL driver.
- Database Service `orders-db` in that namespace is running; the account and password are actually provisioned in PostgreSQL.
- The application listens on port `8080`; health paths do not require login for internal probes. All Spring Security and network policies must be configured appropriately.
- The application does not need to call the Kubernetes API in this illustrative variant; do not enable `kubernetes:` sources or API-reading bootstrap.

The image names and passwords below are **sample values**, not pre-provisioned resources. Replace them with a real image and lab credentials matching your database before deploying. Filenames in the example reflect how deployment artifacts are organized for learners.

### 4.2. ConfigMap Containing Public Configuration

Illustrative contents of `configmap-r1.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config-r1
  namespace: shop
  labels:
    app.kubernetes.io/name: orders
    app.kubernetes.io/part-of: shop-platform
immutable: true
data:
  application.yaml: |
    spring:
      application:
        name: orders
      datasource:
        url: jdbc:postgresql://orders-db:5432/orders
    server:
      port: 8080
    app:
      release-id: r1
      credential-version: db-v1
      checkout:
        timeout: 2s
    management:
      endpoints:
        web:
          exposure:
            include: health
      endpoint:
        health:
          probes:
            enabled: true
          group:
            readiness:
              include: readinessState,db
```

`app.checkout.timeout` is an application-defined property: business code must bind and use it. Adding a key to a ConfigMap does not create timeout behavior on its own.

`app.credential-version` is a non-sensitive tracing label. This value helps cross-check releases, though it does not prove the password has been accepted by the backend.

Readiness intentionally includes `db` here because the service is assumed unable to serve when the database is unreachable. For systems capable of partial service during a DB outage, revisit that choice.

### 4.3. Dedicated Secret Using Fake Lab Data

Illustrative contents of `secret-r1.yaml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db-v1
  namespace: shop
  labels:
    app.kubernetes.io/name: orders
type: Opaque
immutable: true
stringData:
  username: orders_v1
  password: LAB_ONLY_REPLACE_WITH_MATCHING_DB_PASSWORD
```

`stringData` makes the example readable; this document contains no real secrets. Never put manifests with real credentials into public Git or pipeline logs. Base64 data in `data` is not security encryption either. In real environments, use a protected secret-provisioning flow, least privilege, and encryption at rest. See [Secret management practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

Setting `immutable: true` does not create the PostgreSQL account, change the password in the DB, or guarantee the backend still accepts the older version.

### 4.4. Pod Template Referencing the Exact Two Versions

Illustrative contents of `deployment-r1.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: shop
  annotations:
    kubernetes.io/change-cause: "release r1; config r1; credentials db-v1"
spec:
  replicas: 2
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: orders
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders
      annotations:
        learning.example.com/release-id: r1
    spec:
      automountServiceAccountToken: false
      containers:
        - name: orders
          image: registry.example.com/shop/orders:1.8.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: "file:/etc/orders-config/"
            - name: SPRING_DATASOURCE_USERNAME
              valueFrom:
                secretKeyRef:
                  name: orders-db-v1
                  key: username
            - name: SPRING_DATASOURCE_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-v1
                  key: password
          volumeMounts:
            - name: app-config
              mountPath: /etc/orders-config
              readOnly: true
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 200m
              memory: 512Mi
            limits:
              memory: 1Gi
      volumes:
        - name: app-config
          configMap:
            name: orders-config-r1
```

Key bindings:

- `application.yaml` is mounted as `/etc/orders-config/application.yaml`.
- `SPRING_CONFIG_ADDITIONAL_LOCATION` adds the external config directory while keeping Spring Boot's default locations. `optional:` is omitted because this config set is a mandatory dependency.
- Username and password come explicitly from `orders-db-v1`. Environment variables can override same-named properties in Config Data, so both `env` and `envFrom` must be controlled.
- The release annotation lives on the Pod template so each Pod carries the release marker.
- The Deployment selector remains stable across releases.

Configuration location rules and precedence are described in [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

`maxUnavailable: 0` keeps old Pods running while waiting for new Pods to become ready, though it is not a zero-downtime guarantee under all circumstances. The cluster must have capacity for surge Pods, and old/new application and configuration versions must be able to run concurrently.

## 5. Deploying R1 and Verifying the Right Layers

Apply in sequence so dependencies exist before Pods are created:

```bash
kubectl config current-context

kubectl apply -f configmap-r1.yaml
kubectl apply -f secret-r1.yaml
kubectl apply -f deployment-r1.yaml

kubectl rollout status deployment/orders -n shop --timeout=300s
kubectl get pods -n shop -l app.kubernetes.io/name=orders
```

The Secret apply command above is for a lab with protected manifests. In production, replace that step with your deployment system's secret provisioning mechanism.

Do not check only that `apply` succeeded. Verify three layers:

| Layer | Evidence Needed |
|---|---|
| Kubernetes | Deployment converged; new Pods are Ready |
| Release identity | Pods reference the expected ConfigMap/Secret versions |
| Business behavior | Test transaction succeeds with the new configuration and credentials |

The following commands read only reference names and do not print Secret contents:

```bash
kubectl get deployment orders -n shop -o jsonpath='{.spec.template.spec.volumes[0].configMap.name}'
kubectl get deployment orders -n shop -o jsonpath='{.spec.template.spec.containers[0].env[1].valueFrom.secretKeyRef.name}'
kubectl get pods -n shop -l app.kubernetes.io/name=orders -o custom-columns='NAME:.metadata.name,RELEASE:.metadata.annotations.learning\.example\.com/release-id,CONFIG:.spec.volumes[0].configMap.name'
```

Indices `[0]` and `[1]` assume the example manifest layout. When adding volumes, containers, or environment variables, update the queries or select by name.

The application should log `app.release-id` and `app.credential-version` once at startup, alongside a DB connectivity test or synthetic transaction. Never log username/password, Secret contents, or the full Spring `Environment`.

The startup probe gives the application time to boot before the remaining probes activate. Readiness determines whether the Pod is ready to receive traffic; liveness handles process states requiring restart. See [Kubernetes probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Spring Boot does not include DB checks in readiness by default; the example added it intentionally. Do not put DB checks into liveness because a DB outage could trigger mass restarts across instances. See [checking external systems with Spring Boot probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes.external-state).

## 6. Releasing R2 with Only Configuration Changes

Suppose you need to raise `app.checkout.timeout` from `2s` to `3s` without changing credentials.

1. Create `orders-config-r2` with the complete approved configuration: `release-id: r2`, timeout `3s`, and still `credential-version: db-v1`.
2. Keep `orders-config-r1` intact.
3. Create the R2 Deployment manifest from R1's combination, changing the volume's ConfigMap name to `orders-config-r2` and the Pod annotation to `r2`.
4. Update `kubernetes.io/change-cause` to describe R2; keep Secret `orders-db-v1` and the existing image.
5. Create the new ConfigMap first, then apply Deployment R2.

```bash
kubectl apply -f configmap-r2.yaml
kubectl apply -f deployment-r2.yaml
kubectl rollout status deployment/orders -n shop --timeout=300s
kubectl rollout history deployment/orders -n shop
```

Changing the volume reference inside `spec.template` alters the Pod template. R1 Pods continue reading R1 configuration; R2 Pods start up with R2 configuration.

During the rolling update, both timeout values can coexist. Choose changes compatible with that overlap window. If business logic requires switching all users at a single point in time, design traffic shifting and state management appropriately rather than assuming a rolling update satisfies it.

With the Pod-immutable configuration model, do not edit R1 in place and run `rollout restart` as a substitute for a versioned configuration release. A restart creates new Pods, yet by itself preserves no copy of the old configuration data.

## 7. Rollback: Restoring the Right Combination

### 7.1. Rolling Back R2 to R1

If R2 only changed the timeout and `orders-config-r1` still exists, you can redeploy the approved R1 manifest. This is clean when operations treat Git or an artifact repository as the desired state source.

During an emergency with `kubectl`, inspect history and pick the corresponding revision:

```bash
kubectl rollout history deployment/orders -n shop
kubectl rollout history deployment/orders -n shop --revision=1

kubectl rollout undo deployment/orders -n shop --to-revision=1
kubectl rollout status deployment/orders -n shop --timeout=300s
```

`1` is only an example revision number; check actual rollout history. Team-assigned release `R1` does not always match Kubernetes revision `1`.

`rollout undo` reverts the Pod template; it does not restore ConfigMap, Secret, or DB data. Because the R1 template references a dedicated name that was retained, new Pods can read R1 configuration again. See [Deployment rollback scope](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-back-a-deployment).

If a GitOps controller still expects R2, an ad-hoc `undo` may be reconciled back to R2. You must update the desired-state source through your team's workflow and verify the final state.

### 7.2. Conditions That Make Rollback Unsafe

- The old ConfigMap/Secret was deleted or the old name was recreated with different data.
- The old credential still sits in the Secret but has been revoked by the DB.
- The image uses an old tag whose tag target changed or is no longer pullable.
- The newer application ran migrations making data unreadable by the older version.
- R1 configuration depends on an endpoint, certificate, or policy that is no longer valid.

Keeping old ReplicaSets via `revisionHistoryLimit` supports Deployment history, but does not automatically retain independent configuration resources or back up external state.

## 8. Secret Rotation Requires Coordination with the Backend

When releasing R3 with `orders-db-v2`, creating a new Kubernetes Secret alone is not enough. A rollback-capable sequence is:

1. Issue V2 credentials at the backend; determine whether V1 and V2 can both be valid during a transition period.
2. Store V2 in the protected secret vault and create `orders-db-v2` from that exact version.
3. Verify V2 usability via a process that does not expose the value.
4. Create ConfigMap R3 with trace marker `credential-version: db-v2` and Deployment R3 referencing V2.
5. Roll out, check new Pods and a real transaction; monitor authentication and connection errors.
6. Retain V1 through the defined rollback window; revoke V1 once closing conditions are met.
7. Update the recoverable baseline and resource cleanup plan.

If the backend supports only one active password per account, changing the password can prevent old Pods from opening new connections. Options include using two transition accounts, backend multi-key support, or a planned maintenance window.

That is a system architecture choice, not a Kubernetes guarantee. Once V1 is revoked, rolling back the image and ConfigMap may still require keeping V2 credentials if the older app is compatible; do not assume restoring Secret V1 verbatim will suffice.

With external secret sync controllers, a stable Secret name does not necessarily imply fixed contents. To preserve release semantics, pin the source version or provision a distinct target name according to the tool's capabilities.

## 9. Automatic Name Generation with Kustomize

As version counts grow, you can let Kustomize generate hash suffixes. This example is an **alternative** to manual `r1/r2` naming.

Suppose `deployment-base.yaml` has the same Deployment structure above, but references base names `orders-config` and `orders-db`. File `application.yaml` holds non-sensitive config. Two files in `.runtime-secrets` are supplied by the pipeline inside a protected workspace.

Illustrative `kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization

namespace: shop

resources:
  - deployment-base.yaml

configMapGenerator:
  - name: orders-config
    files:
      - application.yaml=application.yaml

secretGenerator:
  - name: orders-db
    type: Opaque
    files:
      - username=.runtime-secrets/username
      - password=.runtime-secrets/password

generatorOptions:
  disableNameSuffixHash: false
```

Kustomize appends content-based suffixes and updates supported Kubernetes reference fields, such as ConfigMap names in volumes and Secret names in `secretKeyRef`. Data changes alter the referenced names in the Pod template, triggering a rollout. See [managing configuration with Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

```bash
kubectl apply -k .
kubectl rollout status deployment/orders -n shop --timeout=300s
```

Constraints to build into your workflow:

- Secret source files and rendered manifests still contain secrets; never commit them, store them in public artifacts, or print full build outputs into logs.
- Control trailing newlines in password files because they can become part of the value.
- Keeping hash suffixes identifies changes; it does not automatically enable `immutable: true` or prevent authorized users from modifying generated resources.
- Do not assume Kustomize rewrites every string containing a ConfigMap name. Strings inside `application.yaml` or arbitrary environment variables must be handled and verified separately.
- Retaining or deleting old resources depends on deployment tooling and prune policies; design the rollback window explicitly.

In particular, if Spring Cloud Kubernetes reads via API, a source name inside `spring.cloud.kubernetes.config.sources` is not automatically rewritten like `volumes[].configMap.name`.

## 10. Choosing the Right Role for Spring Cloud Kubernetes

### 10.1. Reading Files or Environment Variables at Startup

The main example uses Kubernetes volume/env mounting and Spring Boot externalized configuration reading. It does not need Spring Cloud Kubernetes Config to call the API for the same data source.

`automountServiceAccountToken: false` matches the assumption that nothing in the Pod needs the Kubernetes API. If the application uses DiscoveryClient, API-based config sources, or other components requiring a token, redesign identity provisioning and RBAC before using this manifest.

Spring Cloud LoadBalancer and DiscoveryClient handle service discovery and target instance selection. They do not tie ConfigMap/Secret versions to releases and do not restore credentials.

### 10.2. Reading Named ConfigMaps via API

If choosing Spring Cloud Kubernetes Config, configure the source name to match the deployed version rather than relying on a default name inferred from `spring.application.name`. Source-selection configuration must be available before that source load executes.

Conceptual example for an explicitly named source:

```yaml
spring:
  application:
    name: orders
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        sources:
          - name: orders-config-r2
            namespace: shop
        include-profile-specific-sources: false
```

This is an **API approach** configuration; do not paste it verbatim into the file-reading example. You need dependencies matching your Spring Cloud release train, an API-calling identity, RBAC, and a missing-source handling strategy. If profile-specific sources are genuinely needed, manage them as part of the release combination instead of disabling them.

Source selection and profiles are described in [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html); the import mechanism is described in [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

### 10.3. Configuration Watcher Is for Refresh Policies

Watcher is useful when a team intentionally wants to change configuration without rolling out every Pod. It sends refresh notifications; correctness still depends on loaded sources, notification delivery paths, and beans supporting refresh.

Creating `orders-config-r2` does not automatically switch Pods mounting `orders-config-r1` to read R2. Nor does a refresh notification alter references in the Pod spec. If resource names carry suffixes differing from the application name, you must also configure target-app notification mappings.

If choosing the refresh model, control management endpoints, watcher permissions, volume update propagation delay, and the window where instances read different values. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

For the release-pinned immutable configuration model practiced here, rollout is the primary change-application mechanism. There is no need to enable Watcher merely because the application runs on Kubernetes.

## 11. RBAC and Resource Lifecycle Ownership

Separate responsibilities across components:

| Component | Responsibility | Permissions to Review |
|---|---|---|
| Deployment pipeline | Create configs, apply Deployments | Write permissions scoped by namespace and resource type |
| Secret provisioning mechanism | Supply exact Secret from protected version | Permissions matching secret store and target Secret |
| Application reading files/env | Read data injected into container | No `get secrets` API permission needed solely for volume/env intake |
| Application reading API | Query selected configuration sources | Role/RoleBinding matching library and query mode |
| Watcher | Watch changes and send refresh | Watch/list permissions plus required management-endpoint connectivity |
| Cleanup job | Delete versions past retention | Delete permissions separated from application read permissions |

Never grant `cluster-admin` to work around an error reading a ConfigMap. Also, do not assume `resourceNames` restrictions always work with every API read mode: list-based query implementations require different permissions. Check your library version's read mode and test actual permissions.

Anyone permitted to create Pods in a namespace can create a Pod referencing Secrets in that namespace. Therefore, protecting secrets is not just blocking `get secret`; you must also control who can deploy workloads. Kubernetes highlights these permission relationships in [Secret security recommendations](https://kubernetes.io/docs/concepts/configuration/secret/#information-security-for-secrets).

## 12. Cleaning Up While Preserving Recoverability

Do not delete every ConfigMap/Secret "no longer pointed to by the current Deployment." An older version may still be needed by terminating Pods, Jobs, another Deployment, or a rollback-eligible release.

Cleanup processes should rely on:

1. The list of releases still supported for rollback.
2. References from existing workloads and Pods.
3. Expiration of the rollback window.
4. Whether credentials remain active or have been revoked.
5. Policies protecting artifacts, secret data, and audit history.

Deleting a Kubernetes Secret does not mean the password has been revoked on the backend. Keeping a Kubernetes Secret also does not mean the password is still valid.

For exposed Secrets, prioritize revocation under incident response; do not keep compromised credentials around merely to preserve as-is rollback capability. Afterward, re-establish a safe release combination.

## 13. Practice Scenarios and Diagnostics

Execute in a lab environment using dummy data:

| Scenario | Expected Observation | Resolution Path |
|---|---|---|
| R1 → R2 changing only timeout and ConfigMap name | Rollout occurs, new Pods reference R2 | Check values used by app and sample transaction |
| Deployment R2 points to non-existent Secret | New Pods fail container config setup; rollout stalls | Create missing dependency or restore reference |
| Edit immutable ConfigMap R1 data | API rejects data mutation | Create a new versioned name |
| Edit annotation outside Pod template | No rollout triggered merely by changing that annotation | Move rollout-triggering marker into `spec.template.metadata` |
| DB revoked V1 then undo to template using V1 | Pods may start but DB connection fails or fails Readiness | Choose valid, compatible credentials |
| Delete ConfigMap R1 then roll back to R1 | New Pods cannot mount required configuration | Restore exact resource from protected source |

When a rollout fails, start with the new Pod and its events:

```bash
kubectl get pods -n shop -l app.kubernetes.io/name=orders
kubectl describe pod NEW_POD_NAME -n shop
kubectl rollout status deployment/orders -n shop --timeout=60s
```

Replace `NEW_POD_NAME` with the actual Pod name. Distinguish missing ConfigMap/Secret, missing keys, image pull failure, application startup failure, and readiness failure. Read logs in line with your system's secret-masking policy; avoid dumping full Secrets for diagnosis.

## 14. Criteria for a Production-Ready Release

Before considering a release complete, verify:

- Image, ConfigMap, Secret, namespace, and profile have consistent identifiers.
- Non-sensitive configuration is versioned; secrets are referenced only through protected workflows.
- The Pod template changes when a rollout is needed; mandatory configuration sources already exist.
- New Pods are Ready and test transactions demonstrate expected behavior.
- The overlap window with old and new Pods running concurrently has been accounted for.
- The rollback plan names which resources must be retained and which credentials remain valid.
- Roles for Spring Cloud Kubernetes Config, DiscoveryClient, LoadBalancer, and Watcher are chosen based on real needs.
- Deployment, API read, watch, and cleanup permissions are clearly assigned.

The target outcome is knowing precisely **which application is running which configuration and secret version**, and being able to deploy or roll back a known combination without depending on data silently edited under the same name.
