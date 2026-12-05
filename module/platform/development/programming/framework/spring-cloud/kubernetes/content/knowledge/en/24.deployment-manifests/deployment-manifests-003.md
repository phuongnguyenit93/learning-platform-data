# Declaring ConfigMap, Secret, volume, and volumeMount

## Lesson Objectives

In the **Deployment Manifests** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson connects Kubernetes configuration to the actual files read by a Spring application. You will declare data sources, select keys to provide to a Pod, specify container paths, and configure Spring to load the right format.

After this lesson, you will be able to:

- Write ConfigMaps and Secrets with the proper structure and namespace.
- Distinguish resource name, volume name, key name, and mount path.
- Declare `volumes` at the Pod level and `volumeMounts` at the container level.
- Choose file permissions suitable for non-root processes.
- Load YAML and Secrets into Spring Boot and verify references without printing sensitive data.
- Understand data update limits and when Spring Cloud Kubernetes or Configuration Watcher is needed.

The manifests use the lab namespace `manifest-lab` and the `catalog-service` application. The token `lab-only-token` is dummy data with no access to any real system. All file paths in the lab instructions are examples for learners to create in the lab environment.

## 1. Four components and three mappings

A ConfigMap/Secret is the resource holding data. A Volume describes the data source provided to a Pod. A VolumeMount describes where a container sees that volume.

```text
ConfigMap or Secret
  metadata.name + data key
            |
            | volumes[].configMap.name / volumes[].secret.secretName
            v
Volume in Pod
  volumes[].name + items[].key → items[].path
            |
            | volumeMounts[].name matches volumes[].name
            v
Path in container
  volumeMounts[].mountPath + items[].path
            |
            | application must be configured to read this path
            v
Spring application properties
```

Example:

```text
Resource:     catalog-partner-v1
Key:          partner.api-token
Volume name:  partner-secret
Mount path:   /etc/catalog/secrets
Relative path of key: partner.api-token

File seen by container:
  /etc/catalog/secrets/partner.api-token
```

The names above serve different roles. The volume name does not have to match the Secret name. The filename can also differ from the key name if you change `items[].path`.

| Field | Which scope does it belong to? | Where does it reference? |
| --- | --- | --- |
| `metadata.name` of ConfigMap/Secret | Namespace | Kubernetes resource identity |
| `volumes[].name` | One Pod | Internal name for containers to select the volume |
| `configMap.name` | Volume source | ConfigMap in the Pod's namespace |
| `secret.secretName` | Volume source | Secret in the Pod's namespace |
| `items[].key` | Source data | An existing key |
| `items[].path` | Inside the volume | Filename or relative path |
| `volumeMounts[].name` | One container | Volume declared in the Pod |
| `mountPath` | Container filesystem | Absolute mount path |

Reading manifests along this reference chain makes troubleshooting easier than looking only at the application name.

## 2. Declaring a ConfigMap: non-sensitive data

### 2.1. A YAML configuration file is a string value

Save the example as `catalog-config.yml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config-v1
  namespace: manifest-lab
immutable: true
data:
  application.yml: |
    partner:
      base-url: https://partner.sandbox.example
      timeout: 3s
  release-label: "catalog-v1"
```

There are two Kubernetes keys:

- `application.yml`: the value is an entire YAML document.
- `release-label`: the value is a short string.

`partner`, `base-url`, and `timeout` live inside the `application.yml` string, not as three separate keys in `ConfigMap.data`.

This directly affects `items`. If you write `key: partner.timeout`, kubelet will look for a top-level key with that name and will not find it in this example.

The `example` domain is an illustrative address. Before practicing partner calls, replace it with a test endpoint under your control.

### 2.2. Data structure details to watch

`data` is meant for string values. If you want a flat key holding a boolean or number, represent the value as a string:

```yaml
data:
  feature-enabled: "true"
  retry-count: "3"
```

`binaryData` is for binary data represented in Base64. Do not declare the same key in both `data` and `binaryData`. A ConfigMap is not a large configuration store; a ConfigMap's data is limited to 1 MiB. See [ConfigMap concept](https://kubernetes.io/docs/concepts/configuration/configmap/).

Valid Kubernetes YAML does not guarantee the embedded YAML string is valid for Spring. The API server may accept `application.yml` as plain text even if it has bad indentation or wrong application property names inside.

Do not put tokens, passwords, or private keys in a ConfigMap. Having the word `secret` in a key name does not make the data confidential.

## 3. Declaring a Secret: distinguishing data and stringData

### 3.1. Lab manifest with stringData

Save as `catalog-secret-lab.yml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-partner-v1
  namespace: manifest-lab
type: Opaque
immutable: true
stringData:
  partner.api-token: "lab-only-token"
```

`type: Opaque` suits arbitrary application key/value pairs. `stringData` lets you enter strings without pre-encoding them. The API server converts this data into the Secret's storage format.

The value in the example is for lab use only. For real Secrets, an authorized secrets management system or pipeline should supply the data; do not commit manifests containing plaintext secrets into Git.

### 3.2. Representing the same data with data

An alternative declaration for the same dummy token:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-partner-v1
  namespace: manifest-lab
type: Opaque
immutable: true
data:
  partner.api-token: bGFiLW9ubHktdG9rZW4=
```

Choose only one way to create this resource. Do not apply both versions as two independent resources.

The Base64 above represents the string `lab-only-token`; it is not a security encryption mechanism. When the Secret is mounted, the file contains the Base64-decoded data, not the Base64 string from the manifest.

If the same key appears in both `data` and `stringData`, `stringData` takes precedence. Avoid duplicate declarations so readers do not have to guess the final value. Documentation also notes that `stringData` does not work well with server-side apply. See [Secret structure and constraints](https://kubernetes.io/docs/concepts/configuration/secret/#constraints-on-secret-names-and-data).

### 3.3. Provisioning a real Secret from a file

An alternative outside plaintext manifests:

```bash
kubectl -n manifest-lab create secret generic catalog-partner-v1 \
  --from-file=partner.api-token=/secure/runtime/partner-token
```

`/secure/runtime/partner-token` is a file supplied by a secrets management mechanism, outside the repository and build context. Its content must match the token format, without unintended trailing newlines.

This command is an alternative to creating the lab Secret and requires the resource name not to exist yet. Do not run it after already creating `catalog-partner-v1` via a manifest and expect the value to be replaced automatically.

Do not pass real tokens into `--from-literal=...` on a terminal or in a pipeline that logs commands. Nor should you export Secrets as YAML to pass through logs. Repository access, APIs, backups, and pipeline runners still need to be protected.

## 4. Placing volumes and volumeMounts at the right level

In a Deployment, the Pod content sits under `spec.template`:

```yaml
spec:
  template:
    spec:
      containers:
        - name: app
          image: example-placeholder
          volumeMounts:
            - name: app-config
              mountPath: /etc/catalog/config
              readOnly: true
      volumes:
        - name: app-config
          configMap:
            name: catalog-config-v1
```

This is a structural snippet, not a complete manifest ready to apply.

Schema paths to remember:

```text
Deployment:
  spec.template.spec.volumes
  spec.template.spec.containers[].volumeMounts

Direct Pod:
  spec.volumes
  spec.containers[].volumeMounts
```

Putting `volumes` inside a container is the wrong level. Putting `volumeMounts` alongside `containers` is also the wrong level.

Volumes are declared for the Pod, but only containers with a matching mount see them at that path. If you add a sidecar solely for shipping logs, do not mount the Secret into the sidecar when it does not need it.

Do not declare two `volumeMounts` keys inside the same container to “add another mount”. All mounts must be elements in a single list; parsers or the API may reject or lose data when duplicate YAML keys exist.

## 5. items: selecting keys and naming files

### 5.1. Expose only needed keys in a volume

```yaml
volumes:
  - name: app-config
    configMap:
      name: catalog-config-v1
      items:
        - key: application.yml
          path: application.yml
```

The ConfigMap has two keys, but the volume receives only `application.yml`. `release-label` does not appear as a file in this volume.

If you omit `items`, the source's keys are projected as corresponding files. Use `items` to explicitly express the dataset granted to the container. See [Using ConfigMaps as files from a Pod](https://kubernetes.io/docs/concepts/configuration/configmap/#using-configmaps-as-files-from-a-pod).

### 5.2. Changing path without changing key

```yaml
volumes:
  - name: app-config
    configMap:
      name: catalog-config-v1
      items:
        - key: application.yml
          path: runtime/settings.yml
```

If mounted at `/etc/catalog`, the file will be at:

```text
/etc/catalog/runtime/settings.yml
```

`path` is a relative path inside the volume. Do not use absolute paths or `..` segments to escape the volume.

Changing `path` alone does not make Spring discover the new location automatically. You must update the import path or the application's file-reading configuration at the same time.

### 5.3. Required sources and keys

When the optional flag is not enabled:

- The referenced ConfigMap/Secret must exist in the Pod's namespace.
- The keys listed in `items` must exist.
- If volume preparation fails, the container may not start at all, so there will be no Spring logs to inspect.

You can use `optional: true` on the source when data is genuinely optional. Example of an extra ConfigMap:

```yaml
volumes:
  - name: optional-overrides
    configMap:
      name: catalog-optional-overrides
      optional: true
```

This is a separate example and does not need to be added to the main manifest.

`optional` only adjusts Kubernetes behavior when provisioning data. If Spring still imports a required file that does not exist, Spring can still fail. Conversely, `optional:` in Spring Config Data does not create a missing ConfigMap for Kubernetes.

## 6. Complete Deployment manifest

### 6.1. Application image prerequisites

The example assumes your image:

- Runs with UID/GID `10001` on Linux.
- Contains a Spring Boot application supporting Config Data and `configtree:`, available since Spring Boot 2.4.
- Includes Web starter and Actuator, listening on port `8080`.
- Uses the properties `partner.base-url`, `partner.timeout`, and `partner.api-token`.
- Validates the required token value at startup without logging the token.
- Does not enable Kubernetes API integrations in this minimal volume lab.

Safe Actuator configuration can be packaged inside the application:

```yaml
spring:
  application:
    name: catalog-service

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
```

No default token is packaged inside the JAR. The URL and timeout are received from the external ConfigMap.

### 6.2. Creating a dedicated namespace

Save as `namespace.yml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: manifest-lab
```

The ConfigMap, Secret, ServiceAccount, and Deployment below must belong to the same namespace. Volume sources have no field to point to a Secret in another namespace.

### 6.3. Deployment with two data volumes

Save as `catalog-deployment.yml`. Before applying, replace the image placeholder with an image digest built and pushed in your environment:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-runtime
  namespace: manifest-lab
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
  namespace: manifest-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-service
  template:
    metadata:
      labels:
        app: catalog-service
      annotations:
        example.com/config-version: "v1"
        example.com/secret-version: "v1"
    spec:
      serviceAccountName: catalog-runtime
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.com/catalog-service@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_IMPORT
              value: "file:/etc/catalog/config/application.yml,configtree:/etc/catalog/secrets/"
          volumeMounts:
            - name: app-config
              mountPath: /etc/catalog/config
              readOnly: true
            - name: partner-secret
              mountPath: /etc/catalog/secrets
              readOnly: true
            - name: app-tmp
              mountPath: /tmp
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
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
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              memory: 512Mi
      volumes:
        - name: app-config
          configMap:
            name: catalog-config-v1
            defaultMode: 0444
            items:
              - key: application.yml
                path: application.yml
        - name: partner-secret
          secret:
            secretName: catalog-partner-v1
            defaultMode: 0440
            items:
              - key: partner.api-token
                path: partner.api-token
        - name: app-tmp
          emptyDir:
            sizeLimit: 128Mi
```

The resource levels are starting points for the lab and must be measured before using for real workloads. Private registries may require `imagePullSecrets`; image pull credentials are a separate concern from mounted runtime Secrets.

The `app-tmp` volume does not hold configuration. It provides temporary writable space when the root filesystem is read-only and loses data when the Pod is deleted.

No PersistentVolumeClaim is needed to mount these ConfigMap/Secret sources. Configuration data is not written back to the source resource by editing files inside the container.

### 6.4. Mapping result

```text
/etc/catalog/
├── config/
│   └── application.yml
└── secrets/
    └── partner.api-token

/tmp/
└── application temporary writable area
```

| Source resource | Key | Volume | Final file |
| --- | --- | --- | --- |
| `catalog-config-v1` | `application.yml` | `app-config` | `/etc/catalog/config/application.yml` |
| `catalog-partner-v1` | `partner.api-token` | `partner-secret` | `/etc/catalog/secrets/partner.api-token` |

The `release-label` key is not mounted because it is not listed in `items`.

## 7. Spring must know how to read mounted files

The Deployment passes:

```text
SPRING_CONFIG_IMPORT=file:/etc/catalog/config/application.yml,configtree:/etc/catalog/secrets/
```

The two prefixes have different functions:

- `file:` reads YAML content as a set of properties.
- `configtree:` reads a directory tree of files, where filenames/paths form property names and contents form values.

With the main directory tree:

```text
application.yml:
  partner.base-url and partner.timeout

partner.api-token:
  value of partner.api-token
```

Keep the trailing `/` on the configuration tree path. The example does not use `optional:` because required configuration must be supplied. See [Configuration Trees in Spring Boot](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.files.configtree).

If you rename the Secret file to `token` while still importing the same directory, the resulting property will be `token` instead of `partner.api-token`. You can keep the dotted filename as in the main manifest to avoid adding another mapping layer.

Mounting files does not automatically invoke `DiscoveryClient`, create a LoadBalancer, or trigger Configuration Watcher. Nor does it require a Spring Cloud Kubernetes starter for Spring Boot to read local files.

If a property has an unexpected value, check override sources such as environment variables, command-line arguments, and other imports. Do not dump the entire Spring Environment to hunt down an active token.

## 8. File read permissions and mount boundaries

### 8.1. Reading defaultMode as POSIX permissions

The main example uses:

```text
ConfigMap: 0444 = read for owner, group, others
Secret:    0440 = read for owner and group
```

`defaultMode` belongs under the volume source, not inside `volumeMount`. You can use `items[].mode` to adjust individual files.

In YAML, the example uses octal numbers; do not wrap them in quotes as strings. If represented in JSON, use the corresponding decimal number:

| Octal | Decimal | Read permission |
| --- | --- | --- |
| `0400` | `256` | Owner |
| `0440` | `288` | Owner and group |
| `0444` | `292` | Owner, group, and others |

The [Distribute Credentials Securely Using Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/#set-posix-permissions-for-secret-keys) guide explains `defaultMode` and YAML/JSON differences.

The UID `10001` process needs to read the Secret file. `fsGroup: 10001` at the Pod level helps set group access permissions for volumes supporting that mechanism. Verify actual permissions on the volume type and platform in use, especially when switching to CSI.

Do not change `0440` to `0777` to fix a `Permission denied` error. Check UID/GID, directory traversal permissions, and volume type instead.

### 8.2. readOnly is not a data-hiding mechanism

`readOnly: true` means the container cannot modify data through that mount. It does not prevent the authorized process itself from reading the token, and does not replace RBAC, exec controls, or workload creation permissions.

Mount Secrets only for the exact container that needs them. A sidecar that does not need the token should not have the corresponding mount.

### 8.3. Mounting a whole directory can shadow existing content

If you mount a volume at `/app`, image files originally under `/app` may be obscured from the container's view. This is why the example uses a dedicated directory under `/etc/catalog`.

Do not stack mounts from different sources onto the same path without clearly determining the outcome. If you need to combine data, use a projected volume with an explicit path structure.

Volume and container filesystem mechanics are described in [Kubernetes Volumes](https://kubernetes.io/docs/concepts/storage/volumes/).

## 9. Projected volume: combining multiple sources into one directory tree

When you want a single mount for both ConfigMap and Secret, you can use a projected volume.

The snippet below is an **alternative** to `app-config` and `partner-secret` in the main manifest. Keep `app-tmp`, and replace the two data mounts with:

```yaml
volumeMounts:
  - name: runtime-settings
    mountPath: /etc/catalog
    readOnly: true
  - name: app-tmp
    mountPath: /tmp
```

The corresponding `volumes` section:

```yaml
volumes:
  - name: runtime-settings
    projected:
      defaultMode: 0440
      sources:
        - configMap:
            name: catalog-config-v1
            items:
              - key: application.yml
                path: config/application.yml
                mode: 0444
        - secret:
            name: catalog-partner-v1
            items:
              - key: partner.api-token
                path: secrets/partner.api-token
  - name: app-tmp
    emptyDir:
      sizeLimit: 128Mi
```

The final paths remain identical to the two-volume example, so `SPRING_CONFIG_IMPORT` does not change.

Three common pitfalls:

1. In `projected.sources[].secret`, the reference field is `name`, not `secretName`.
2. `defaultMode` sits at the `projected` level, not separately under each source.
3. Use distinct `path` values so two sources do not write to the same location.

A projected volume is a way of presenting multiple sources in a single file tree. It does not turn independent ConfigMap and Secret edits into an atomic business transaction. For configurations that must travel together, use compatible versioned resource sets and controlled rollouts.

See [Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/). Choose two separate volumes when you want clearer data boundaries; choose a projected volume when a unified mount structure benefits the application.

## 10. If using environment variables instead of files

For a few keys, `valueFrom` can be simpler. Example replacing the token volume with an environment variable:

```yaml
env:
  - name: SPRING_CONFIG_IMPORT
    value: "file:/etc/catalog/config/application.yml"
  - name: PARTNER_APITOKEN
    valueFrom:
      secretKeyRef:
        name: catalog-partner-v1
        key: partner.api-token
  - name: APP_RELEASE
    valueFrom:
      configMapKeyRef:
        name: catalog-config-v1
        key: release-label
```

Under Spring Boot's environment variable binding rules, `partner.api-token` maps to `PARTNER_APITOKEN`: dots become underscores and hyphens are removed.

This is an alternative: remove the `partner-secret` mount/volume if nothing else uses it, and remove the configuration tree import as shown above. Do not keep both token sources without deciding which one takes precedence.

Key differences:

| Provisioning method | What does the application receive? | After the source changes |
| --- | --- | --- |
| `secretKeyRef`/`configMapKeyRef` | Environment variable value at container creation | Requires a new container to receive the new value |
| Whole-directory volume | Files | Can update via sync mechanism if the source is not immutable |
| Volume with `subPath` | A single mounted file or subpath | Does not receive automatic updates like a whole-directory mount |
| Reading API from application | Kubernetes API responses | Follows the client's read/cache/watch logic |

Environment variables are not an unconditionally safe place for Secrets. Avoid dumping the environment, arguments, or diagnostic data that could expose tokens.

## 11. Data updates, subPath, and Spring reloading

### 11.1. Do not confuse a changed file with the application using the new value

For mutable sources, volume data is synchronized after a delay. The application may need to reopen the file; a previously held file descriptor does not necessarily reflect new data.

Even when a file has changed, Spring beans bound at startup and clients that copied the token may still hold the old value. You need a designed refresh mechanism or a new Pod.

Secrets mounted with `subPath` do not receive automatic updates. See [Using Secrets as files from a Pod](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod).

A common `subPath` example:

```yaml
volumeMounts:
  - name: app-config
    mountPath: /etc/catalog/single-application.yml
    subPath: application.yml
    readOnly: true
```

This snippet only illustrates mounting a single file and is not added to the main manifest. If used, you must adjust the import path and choose a Pod-replacement mechanism when configuration changes.

### 11.2. The main example uses immutable resources

Both ConfigMap and Secret v1 have `immutable: true`. Therefore, do not edit v1 data directly; create newly named resources:

```text
catalog-config-v2
catalog-partner-v2
```

Then:

1. Create new resources with the same keys expected by the application.
2. Update the referenced names in the Pod template's `volumes`.
3. Update the version annotations for easier tracking.
4. Apply the Deployment and wait for rollout.
5. Verify health along with integration behavior, keeping old resources for the rollback window.

Changing volume references in the Pod template triggers a rollout. The annotations in the example are merely version markers; they do not automatically compute checksums or watch source changes.

If you only change the values of same-named resources in a mutable design, the Deployment will not automatically roll out just because that data changed. You need refresh or deliberate Pod replacement per procedure.

### 11.3. When to add Configuration Watcher?

Configuration Watcher can send refresh signals to Spring Cloud applications. It requires configuration, watch permissions, and an appropriate refresh path; it does not guarantee every property or client can update dynamically.

See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html). For this lesson, versioning and rollouts provide a simple verification approach; only add Watcher when dynamic update requirements exist and application refresh behavior has been verified.

## 12. Volume mounts and RBAC are two distinct access paths

In the main manifest, `catalog-runtime` has no Role/RoleBinding and does not mount a ServiceAccount token. The application reads files prepared by kubelet rather than calling the API to fetch Secrets.

Therefore, do not grant `get/list/watch secrets` to the application just because it has a Secret volume.

If you choose Spring Cloud Kubernetes Secrets PropertySource over the API, you must re-evaluate authentication, namespaces, and RBAC. The documentation recommends volumes and scoping permissions tightly when Secrets must be read via the API. See [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html).

Operational permissions still matter: an account able to create Pods or execute commands inside containers can access data granted to that workload. Evaluate both workload-creation permissions and Secret-reading permissions, not just the Java process's Role. See [Secrets Good Practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

DiscoveryClient and Spring Cloud LoadBalancer can solve an application's service discovery and instance selection needs. Those needs do not change mount syntax, though they may require a ServiceAccount token and different API permissions. Do not copy the minimal volume manifest to an application using those API clients while skipping the authorization design.

## 13. Applying and verifying without printing tokens

### 13.1. Validating structure and creating resources in clear order

The commands below assume you saved the lab manifests and replaced the image placeholder. They are hands-on steps for learners:

```bash
kubectl apply -f namespace.yml

kubectl apply --dry-run=server -f catalog-config.yml
kubectl apply --dry-run=server -f catalog-secret-lab.yml
kubectl apply --dry-run=server -f catalog-deployment.yml

kubectl apply -f catalog-config.yml
kubectl apply -f catalog-secret-lab.yml
kubectl apply -f catalog-deployment.yml

kubectl -n manifest-lab rollout status deployment/catalog-service --timeout=180s
```

The namespace is created first to run server-side checks for namespaced resources. Do not add `-o yaml` for real Secrets in pipelines that capture logs.

Server dry-run validates schema and admission of the request; it does not prove the image can be pulled, all referenced keys exist, the process can read the file, or Spring can parse the YAML inside the ConfigMap. Those must be checked once the Pod runs.

### 13.2. Checking source identities and status

```bash
kubectl -n manifest-lab get configmap catalog-config-v1 \
  -o custom-columns=NAME:.metadata.name,IMMUTABLE:.immutable

kubectl -n manifest-lab get secret catalog-partner-v1 \
  -o custom-columns=NAME:.metadata.name,TYPE:.type,IMMUTABLE:.immutable

kubectl -n manifest-lab get deployment catalog-service \
  -o jsonpath='{.spec.template.spec.volumes[?(@.name=="partner-secret")].secret.secretName}{"\n"}'

kubectl -n manifest-lab get pods -l app=catalog-service
```

These commands do not print the token value. Do not run `kubectl get secret -o yaml`, Base64-decode it, and paste it into a ticket or chat to prove a Secret exists.

### 13.3. Checking readability without printing to screen

If the lab image includes the `test` command, you can check as the container's actual user:

```bash
kubectl -n manifest-lab get pods -l app=catalog-service

POD=catalog-service-REPLACE_WITH_POD_NAME

kubectl -n manifest-lab exec "$POD" -c app -- \
  test -r /etc/catalog/config/application.yml

kubectl -n manifest-lab exec "$POD" -c app -- \
  test -r /etc/catalog/secrets/partner.api-token

kubectl -n manifest-lab exec "$POD" -c app -- \
  test -s /etc/catalog/secrets/partner.api-token
```

A successful exit code confirms the file is readable or non-empty according to the respective command; it does not confirm the token is valid with the partner system.

Minimal images may lack `test` or a shell. A missing-executable error does not prove configuration files are missing. In that case, use the application's own startup validation or diagnostic tools permitted by the platform.

Health endpoints only confirm the health status reported by the application. Controlled integration tests confirm that endpoints, tokens, and networking all work together.

## 14. Troubleshooting by failure layer

| Symptom | Where to check | How to fix |
| --- | --- | --- |
| API reports invalid field | Nesting level of `volumes`/`volumeMounts`, source field names | Cross-check against Pod template schema |
| VolumeMount cannot find volume | `volumeMounts[].name` and `volumes[].name` | Match the internal names |
| Pod stuck waiting on mount, no Spring logs | Source name, namespace, `items[].key` | Create the right source/key before debugging the app |
| File has unexpected name | `items[].path`, `mountPath` | Recompute the absolute path and import |
| `Permission denied` | UID/GID, mode, directory permissions, volume type | Fix narrow permissions and verify actual user |
| Spring fails to parse configuration | Content of `application.yml` string | Fix YAML or property values inside |
| Missing `partner.api-token` | Configuration tree filename and import | Use exact key/path, do not add a default token |
| Editing v1 data rejected | `immutable: true` | Create a new version and update references |
| File changed but bean keeps old value | Spring/client reload mechanism | Verified rollout or refresh |
| No updates seen after mounting one file | Whether `subPath` is used | Replace Pod or switch to directory mount |
| Enabled API loader then got 403 | ServiceAccount, RBAC, and token | Pick volume/API path clearly and grant minimal permissions |

When you need to inspect events:

```bash
kubectl -n manifest-lab get events \
  --field-selector involvedObject.name="$POD" \
  --sort-by=.metadata.creationTimestamp
```

Do not fix a volume-layer error by disabling Spring validation, and do not fix a YAML syntax error by granting extra Secret permissions.

## 15. Reinforcement lab

In the lab namespace and using dummy data only:

1. Apply the main ConfigMap, Secret, and Deployment set; record the two final file paths.
2. Explain why `release-label` exists in the ConfigMap yet does not appear in the mounted directory.
3. Change the ConfigMap's `items[].path` to `runtime/settings.yml` and adjust the import accordingly; describe the new path before applying.
4. Try a nonexistent key name in `items`; observe Pod events and confirm the failure occurs before Spring starts.
5. Restore the correct key, then verify the non-root process can read the Secret without printing the token.
6. Replace the two volumes with a projected volume; keep the same paths and show that Spring configuration does not need to change.
7. Try the `secretKeyRef` token approach in a separate run; remove the old token source to avoid confusing overrides.
8. Create v2 configuration and update references in the Pod template; observe the rollout without changing the image digest.
9. Explain why editing the contents of a mounted file is not enough to conclude that Spring beans have changed.

Your lab work meets the standard when you can trace every reference from Kubernetes resources to files and Spring properties, choose appropriate access permissions, and pinpoint the exact layer to fix when configuration does not reach the application.
