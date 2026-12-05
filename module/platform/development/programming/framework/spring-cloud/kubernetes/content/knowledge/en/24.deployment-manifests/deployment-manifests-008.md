# Kustomize or Helm for Managing Environment Differences

In the **Deployment Manifests** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson presents two ways to manage manifests when the same Spring application runs across dev, staging, and production: **Kustomize** with bases and overlays, or **Helm** with charts and values.

The goal is to keep a verifiable deployment structure while clearly declaring differences in namespace, replicas, resources, and configuration. With Spring Cloud Kubernetes, you must also keep Service names, ConfigMap or Secret sources, discovery scope, ServiceAccounts, and Configuration Watcher aligned when moving across environments.

## 1. Objectives and principles

After this lesson, you will be able to:

- Choose Kustomize or Helm based on actual reuse requirements.
- Separate the shared workload definition from differences between dev and production.
- Render manifests before deployment and verify links between resources.
- Explain when changing a ConfigMap triggers a rollout and when the application keeps old values.
- Manage Spring Cloud Kubernetes features along with RBAC permissions per environment.

Three guiding principles:

1. **Promote the same artifact:** an image verified in dev can be promoted to production using the exact same digest.
2. **Declare differences deliberately:** raising replicas or changing timeouts is an operational choice, not a byproduct of copying an old directory.
3. **Inspect rendered manifests:** Kubernetes receives rendered resources, not the intent inside an overlay or an unused values key ignored by templates.

The snippets below are examples for learners to create in a practice project, not statements that they already exist or are deployed in this module. The two approaches are **alternatives**, not meant to manage the same Deployment and Service simultaneously.

## 2. Identify differences before choosing a tool

Suppose the application is named `orders-service`, serves HTTP on `8080`, and is exposed in-cluster via Service port `80`.

| Item | Dev | Production | Appropriate place to manage |
| --- | --- | --- | --- |
| Release image | Verified digest | Same digest upon promotion | Release overlay or values |
| Namespace | `training-dev` | `training-prod` | Deployment target |
| Replicas | 1 | 3 | Environment overlay or values |
| Requests and limits | Trial levels | Levels measured for real load | Workload manifest |
| Illustrative greeting | `Dev` | `Production` | ConfigMap |
| Illustrative timeout | 3000 ms | 1500 ms | ConfigMap and business verification |
| Credentials | Dev-specific Secret | Production-specific Secret | Secrets management system and Secret references |
| Discovery via API | Enabled only when needed | Enabled only when needed | App config and corresponding RBAC |

Do not treat this table as optimal settings for every application. In particular, production does not automatically need a shorter timeout than dev; the numbers simply illustrate where differences are declared.

Separating namespaces lets you reuse Service names across environments in the same cluster. A namespace does not by itself provide full network or access isolation; those policies must still be designed separately.

## 3. Where do Kustomize and Helm differ?

| Criterion | Kustomize | Helm |
| --- | --- | --- |
| How shared parts are represented | Standard Kubernetes manifests | Templates combined with values |
| How differences are represented | Overlays, patches, generators, transformers | Values and template logic |
| Best suited when | Environments share closely aligned resource structures | A deployable package with a configurable interface for multiple teams is needed |
| Degree of programming | Typically less resource-generation logic | Conditionals, loops, and helpers inside templates |
| Output inspection | `kubectl kustomize` or `kustomize build` | `helm template`, `helm lint` |
| Deployment version management | Usually relies on Git and orchestration tools | Has chart version and release revision concepts when Helm manages releases |
| Common risks | Patch targeting wrong object, unintended selector change, untransformed name references | Unused values, wrong YAML types, hard-to-read templates, unclear config overrides |

Kustomize is not a global YAML string find-and-replace. Nor does Helm automatically infer that a key named `production` means raising security or granting the right RBAC.

A pragmatic choice:

- Use Kustomize when your team wants manifests close to plain Kubernetes YAML with a few clear differences across environments.
- Use Helm when you need to distribute a resource bundle as a package, publish a parameter interface, and manage package releases.
- Combine both tools only when boundaries and ownership for each render step are clear; do not add extra layers just because both tools are available.

## 4. Preparing a shared application for both approaches

Illustrative assumptions:

- A Spring Boot web application with Actuator, listening on `0.0.0.0:8080`.
- Health probes use `/actuator/health/liveness` and `/actuator/health/readiness`.
- The application reads `demo.greeting` and `demo.request-timeout-ms` via Spring Boot externalized configuration.
- `DEMO_GREETING` and `DEMO_REQUEST_TIMEOUT_MS` map to those properties.
- In the baseline example, the application is configured and tested to run without calling the Kubernetes API directly.

Health properties in the example match the Spring Boot `3.5.x` line. Projects must pin compatible Spring Boot, Spring Cloud, and Spring Cloud Kubernetes versions rather than inferring them from manifest tool versions.

The baseline example injects a ConfigMap via `envFrom` and calls services via DNS. Thus Pods do not need a ServiceAccount token or API permissions to read ConfigMaps. If the image already contains integrations that require API calls, configure them appropriately upfront; manifests do not strip dependencies out of an image.

Replace `REPLACE_WITH_VERIFIED_DIGEST` with an actual `sha256:` digest followed by 64 hex characters. Also replace `registry.example.com` with a real registry. The `training-dev` and `training-prod` namespaces must be prepared in the target cluster.

## 5. Approach A: Kustomize with base and overlays

### 5.1. Practice directory structure

```text
deploy/
  base/
    kustomization.yaml
    deployment.yaml
    service.yaml
  overlays/
    dev/
      kustomization.yaml
    prod/
      kustomization.yaml
      resources.yaml
```

Base holds the shared application structure. Overlays describe environment differences without duplicating the entire Deployment.

### 5.2. Shared Deployment

Contents of `deploy/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-service
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-service
      app.kubernetes.io/instance: orders
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-service
        app.kubernetes.io/instance: orders
    spec:
      automountServiceAccountToken: false
      containers:
        - name: orders
          image: orders-image:placeholder
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_APPLICATION_NAME
              value: orders-service
            - name: SERVER_PORT
              value: "8080"
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
          envFrom:
            - configMapRef:
                name: orders-config
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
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
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

`orders-image:placeholder` is an input name for overlays to replace; do not deploy this base directly as a release. Resource values and probe timings must be measured against the real application.

### 5.3. Shared Service

Contents of `deploy/base/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-service
  labels:
    purpose: business
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: orders-service
    app.kubernetes.io/instance: orders
  ports:
    - name: http
      port: 80
      targetPort: http
```

The selector matches labels in the Pod template. It excludes environment or image version; this identity stays stable within each namespace.

### 5.4. Base kustomization

Contents of `deploy/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
configMapGenerator:
  - name: orders-config
    literals:
      - DEMO_GREETING=Hello
      - DEMO_REQUEST_TIMEOUT_MS=2000
```

Kustomize generates the ConfigMap from literals and appends a content-based hash suffix by default. Known `configMapRef.name` references recognized by the tool are updated to the generated name.

This is a structured transformation; do not assume every occurrence of the string `orders-config` anywhere gets updated. See [Kubernetes: Declarative Management Using Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

### 5.5. Dev overlay

Contents of `deploy/overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: training-dev
resources:
  - ../../base
images:
  - name: orders-image
    newName: registry.example.com/training/orders-service
    digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
replicas:
  - name: orders-service
    count: 1
configMapGenerator:
  - name: orders-config
    behavior: merge
    literals:
      - DEMO_GREETING=Dev
      - DEMO_REQUEST_TIMEOUT_MS=3000
```

`behavior: merge` intentionally updates the generator defined in base. Creating a duplicate name without choosing an explicit behavior can fail the build rather than silently overriding.

`namespace` sets the namespace on relevant resources; it does not create the Namespace object itself.

### 5.6. Production overlay

Contents of `deploy/overlays/prod/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: training-prod
resources:
  - ../../base
images:
  - name: orders-image
    newName: registry.example.com/training/orders-service
    digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
replicas:
  - name: orders-service
    count: 3
configMapGenerator:
  - name: orders-config
    behavior: merge
    literals:
      - DEMO_GREETING=Production
      - DEMO_REQUEST_TIMEOUT_MS=1500
patches:
  - target:
      group: apps
      version: v1
      kind: Deployment
      name: orders-service
    path: resources.yaml
```

Contents of `deploy/overlays/prod/resources.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-service
spec:
  template:
    spec:
      containers:
        - name: orders
          resources:
            requests:
              cpu: 500m
              memory: 768Mi
            limits:
              cpu: "2"
              memory: 1536Mi
```

The patch targets the Deployment and container `orders` precisely. For this standard Kubernetes resource, strategic/structural merge keeps the image, probes, and unchanged fields intact. Do not assume every list in every CRD follows the same merge rules.

The production digest must be an approved promotion digest. While dev tests a new release and production keeps the older release, the two overlays may intentionally differ in digest temporarily.

### 5.7. Rendering and verification

From the directory containing `deploy`:

```shell
kubectl kustomize deploy/overlays/dev
kubectl kustomize deploy/overlays/prod
kubectl apply --dry-run=server -k deploy/overlays/dev
kubectl diff -k deploy/overlays/prod
```

Check the output before deploying:

- Right namespace and image digest.
- Deployment and Service selectors still match.
- Right replicas, resources, and probe paths.
- ConfigMap has expected data, and `configMapRef` points to the hashed name.
- No ServiceAccount token or RBAC appears beyond what the example needs.

Once you select the right practice context and namespace, the deploy command is:

```shell
kubectl apply -k deploy/overlays/dev
kubectl -n training-dev rollout status deployment/orders-service
```

The Kustomize built into `kubectl` may differ in version from standalone `kustomize`. CI should pin the tool used; do not render with one version and assume another produces identical output.

## 6. What does the ConfigMap hash suffix do?

Suppose the ConfigMap changes from `orders-config-OLD_HASH` to `orders-config-NEW_HASH`. Kustomize updates the name in the Pod template's `envFrom`. When the Deployment sees a new template, it triggers a rollout; new Pods read the new environment variables.

That differs from editing the contents of a stably named ConfigMap while the Pod template stays unchanged.

| How config is supplied | When source data changes | What to clarify |
| --- | --- | --- |
| Hashed ConfigMap; reference name in Pod template changes | Deployment gets a new template on apply | Monitor rollout and readiness |
| Stably named ConfigMap via `envFrom` | Running process keeps old environment variables | Needs new Pods to pick up new values |
| ConfigMap mounted as files | Files may update via Kubernetes sync | Does the app re-read and apply them? |
| Spring Cloud Kubernetes reading via API | Depends on config source, version, and reload mechanism | Needs API permissions and appropriate refresh or restart strategy |

Do not set `disableNameSuffixHash: true` just to shorten names while ignoring how new configuration reaches the process. If you choose stable names for API reading or Watcher requirements, design the corresponding update strategy.

When using hashes, old ConfigMaps may remain after `kubectl apply -k`. You need a cleanup policy aligned with your deployment tool and rollback window; deleting old ConfigMaps too soon can prevent an older Pod template revision from starting. Do not apply broad pruning without establishing resource ownership.

## 7. Approach B: Helm with chart and values

### 7.1. Practice directory structure

```text
chart/
  Chart.yaml
  values.yaml
  templates/
    deployment.yaml
    service.yaml
    configmap.yaml
environments/
  values-dev.yaml
  values-prod.yaml
```

The CLI examples below use Helm 3 invocations. When using another major version, verify the release management flags of that version. `apiVersion: v2` in `Chart.yaml` is the chart format version, not Helm CLI 2 or the Deployment's Kubernetes API version.

Contents of `chart/Chart.yaml`:

```yaml
apiVersion: v2
name: orders
description: Environment-specific deployment for orders-service
type: application
version: 0.1.0
appVersion: "1.0.0"
```

`version` identifies the chart package. `appVersion` is metadata about the application; it does not select an image unless templates reference it. The image digest is still declared explicitly in values.

### 7.2. Default values

Contents of `chart/values.yaml`:

```yaml
replicaCount: 1

image:
  reference: "registry.example.com/training/orders-service@sha256:REPLACE_WITH_VERIFIED_DIGEST"

service:
  port: 80

config:
  greeting: Hello
  requestTimeoutMs: 2000

resources:
  requests:
    cpu: 100m
    memory: 256Mi
  limits:
    cpu: "1"
    memory: 1Gi
```

Keeping the entire image reference as a single value avoids accidentally mixing repository, tag, and digest across override sources. Placeholder values must be replaced before release.

### 7.3. ConfigMap template

Contents of `chart/templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-config
  namespace: {{ .Release.Namespace }}
data:
  DEMO_GREETING: {{ .Values.config.greeting | quote }}
  DEMO_REQUEST_TIMEOUT_MS: {{ .Values.config.requestTimeoutMs | quote }}
```

In the Helm approach, the ConfigMap is named after the release. Values in `data` must be strings, so the template uses `quote`, even though the timeout represents a number.

### 7.4. Deployment template

Contents of `chart/templates/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}
  namespace: {{ .Release.Namespace }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app.kubernetes.io/name: {{ .Chart.Name | quote }}
      app.kubernetes.io/instance: {{ .Release.Name | quote }}
  template:
    metadata:
      labels:
        app.kubernetes.io/name: {{ .Chart.Name | quote }}
        app.kubernetes.io/instance: {{ .Release.Name | quote }}
      annotations:
        checksum/config: {{ include (print $.Template.BasePath "/configmap.yaml") . | sha256sum }}
    spec:
      automountServiceAccountToken: false
      containers:
        - name: orders
          image: {{ required "image.reference is required" .Values.image.reference | quote }}
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_APPLICATION_NAME
              value: {{ .Release.Name | quote }}
            - name: SERVER_PORT
              value: "8080"
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
          envFrom:
            - configMapRef:
                name: {{ .Release.Name }}-config
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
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
{{ toYaml .Values.resources | indent 12 }}
```

Key details explained:

- The release name is used consistently for the Deployment, ConfigMap, Service, and application name.
- Chart name and release name form a stable selector pair; do not include chart version or image version in the management selector.
- `required` only catches empty values; it does not verify that the registry holds that image or that the digest is valid.
- `checksum/config` sits in the Pod template. When the rendered ConfigMap content changes, the checksum changes and the Deployment gets a new template to roll out.
- `resources` is converted to YAML with exact indentation. Even a single whitespace error in a template can break the rendered output.

A checksum is not a direct refresh mechanism inside the JVM. Nor does it automatically detect an external Secret outside the chart whose content changed. See [Helm: Chart Development Tips and Tricks](https://helm.sh/docs/v3/howto/charts_tips_and_tricks/).

### 7.5. Service template

Contents of `chart/templates/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: {{ .Release.Name }}
  namespace: {{ .Release.Namespace }}
  labels:
    purpose: business
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: {{ .Chart.Name | quote }}
    app.kubernetes.io/instance: {{ .Release.Name | quote }}
  ports:
    - name: http
      port: {{ .Values.service.port }}
      targetPort: http
```

`port` and `replicas` must be numbers in the rendered manifest; environment variable values must be strings. Do not add `quote` to everything just to make templates render.

If you rename the chart in an existing release, selectors using `.Chart.Name` can change too. Because Deployment selectors are immutable, treat this as a planned identity change rather than a routine cosmetic label edit.

### 7.6. Dev and production values

Contents of `environments/values-dev.yaml`:

```yaml
replicaCount: 1
config:
  greeting: Dev
  requestTimeoutMs: 3000
```

Contents of `environments/values-prod.yaml`:

```yaml
replicaCount: 3
config:
  greeting: Production
  requestTimeoutMs: 1500
resources:
  requests:
    cpu: 500m
    memory: 768Mi
  limits:
    cpu: "2"
    memory: 1536Mi
```

In this example, the image stays in the chart's shared release configuration, so both environments share the same image reference. With independent promotion pipelines, you can split image reference into a separately managed release values file and pass files in explicit order.

There is no need to put namespace in values just to repeat the `--namespace` flag. The templates use `.Release.Namespace`, keeping a single source of truth for the deployment target.

### 7.7. Override order must be explainable

With the standard invocation in the example:

```text
chart default values
    -> first -f file
    -> second -f file if present
    -> relevant --set flags
```

Later sources take higher precedence for matching keys. Maps are merged structurally, whereas lists should not be assumed to append automatically. For example, a file overriding a list like `extraEnv` can replace the entire previous list.

A key present in values but unused by templates does not alter any resource. For instance, adding `discovery.enabled: true` to a file does not automatically install starters or grant API permissions. See [Helm: Values Files](https://helm.sh/docs/v3/chart_template_guide/values_files/).

When sharing charts across teams, add `values.schema.json` to enforce data types, value ranges, and required fields. A chart schema validates values data; it does not replace validating manifests against the Kubernetes API. See [Helm: Charts and Schema Files](https://helm.sh/docs/topics/charts/).

### 7.8. Render, lint, and deploy

Validate each environment:

```shell
helm lint ./chart -f environments/values-dev.yaml
helm lint ./chart -f environments/values-prod.yaml
helm template orders-service ./chart --namespace training-dev -f environments/values-dev.yaml
helm template orders-service ./chart --namespace training-prod -f environments/values-prod.yaml
```

You can pipe rendered manifests through server dry-run:

```shell
helm template orders-service ./chart --namespace training-dev -f environments/values-dev.yaml | kubectl apply --dry-run=server -f -
```

The pipeline command above uses kubectl's context. If Helm and kubectl point to different contexts, the validation result does not represent the release target.

When deploying with Helm into a prepared namespace:

```shell
helm upgrade --install orders-service ./chart --namespace training-dev -f environments/values-dev.yaml --wait --timeout 5m
helm status orders-service --namespace training-dev
```

`--wait` waits for the resource conditions Helm checks; it does not run business tests or verify that application beans use every config value properly.

If you need to simulate an upgrade with Helm 3:

```shell
helm upgrade --install orders-service ./chart --namespace training-prod -f environments/values-prod.yaml --dry-run=server --hide-secret
```

Dry-run may still print sensitive config data in other locations; `--hide-secret` does not mask arbitrary secrets across manifests. Manage logs and render inputs according to the data they actually contain. See [Helm 3: helm upgrade](https://helm.sh/docs/v3/helm/helm_upgrade/).

## 8. Spring Cloud Kubernetes links that must stay intact

### 8.1. Service name and application name

If you use `namePrefix` or release name to rename a Service, check other components relying on that name:

- Clients calling DNS or service names in DiscoveryClient.
- `spring.application.name` when components need to identify the local service instance.
- ConfigMap source names chosen by convention around the application.
- Annotations or target configuration of Configuration Watcher.

Kustomize does not automatically replace strings inside `application.yaml` payloads, and Helm only substitutes locations that are actually templated. A renamed Service does not mean all reference strings inside the application changed with it.

The Kustomize example keeps the same name `orders-service` in both namespaces to minimize links that need updating. The Helm example uses release name `orders-service` consistently across namespaces.

### 8.2. ConfigMap via env or volume differs from reading via API

Both approaches in this lesson rely on Kubernetes injecting the ConfigMap into environment variables. The JVM does not need to call the API to do so.

If switching to Spring Cloud Kubernetes Config reading via the API, declare or agree on the exact source name. A Kustomize ConfigMap name with a hash suffix does not automatically match the name the application searches for via `spring.cloud.kubernetes.config.name` or `config.sources`.

You can choose stable names with a suitable refresh strategy, or pass transformed references via an explicit mechanism. Do not rely on `configMapRef` being updated to assume name strings inside Spring configuration were updated too. See [Spring Cloud Kubernetes: ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

### 8.3. Enabling features must come with identity and permissions

When an environment genuinely needs DiscoveryClient calling the Kubernetes API or reading config sources via the API, add in sync:

1. Dependencies and feature configuration in the application.
2. A dedicated ServiceAccount for the workload.
3. Token or identity configuration suitable for the client.
4. Role and RoleBinding scoped to the needed resources and namespaces.
5. API request verification using the application's exact identity.

The baseline example sets `automountServiceAccountToken: false` and creates no RBAC resources. Flipping that boolean to `true` alone does not make a feature work; granting permissions to a namespace's `default` ServiceAccount is also no substitute for dedicated identity design.

If creating a RoleBinding, verify both the RoleBinding's namespace and the subject ServiceAccount's namespace after rendering. Deployer permissions differ from Pod runtime permissions.

### 8.4. Configuration Watcher is a separate update option

Renaming a ConfigMap by hash to trigger a rollout and Watcher calling refresh on instances are two strategies with different behaviors.

If using Watcher, verify watched config labels, namespaces, RBAC, instance discovery, management port, and permission to call refresh endpoints. Changing a values key named `watcherEnabled` does not wire up those links automatically.

The baseline example does not deploy Watcher because it loads env vars at Pod startup and rolls out when configuration changes. When in-place refresh is required, verify both bean types and supported config sources, not just ConfigMap change events. See [Spring Cloud Kubernetes: Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

## 9. Managing Secrets across environments

Do not put production passwords in `values-prod.yaml` or `secretGenerator` literals inside regular Git repositories. Base64 in Secret manifests is not encryption.

A sound structure lets a secrets management system create Secrets per namespace, while application manifests reference only the name and key. Example container env entry:

```yaml
env:
  - name: SPRING_DATASOURCE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-db
        key: password
```

The `orders-db` Secret can exist in both dev and production with different contents. In another setup, the Secret name may be an environment parameter; confirm it resides in the same namespace as the referencing Pod.

If secrets are placed directly into values and rendered into Secrets, they can leak into CI inputs, render outputs, or Helm release data. `quote`, `b64enc`, and hash suffixes do not make that information safe to expose.

An external Secret outside the chart changing content also does not alter the ConfigMap checksum in the example. For secrets passed as environment variables, you need a verified mechanism to roll out new Pods or a proven rotation strategy. See [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

## 10. Successful rendering is not enough to release

The workflow can be divided into layers:

```mermaid
flowchart LR
    A[Base or chart and locked inputs] --> B[Render each environment]
    B --> C[Review diff and verify links]
    C --> D[Validate against Kubernetes API]
    D --> E[Deploy by resource owner]
    E --> F[Rollout and readiness]
    F --> G[Smoke test and needed Spring features]
```

| Verification layer | Example issues caught | What is not yet guaranteed |
| --- | --- | --- |
| Render | Patch fails to match target or template syntax error | That resources can run |
| Lint or values schema | Missing values or wrong types per chart constraints | That all Kubernetes fields are valid |
| Server dry-run | API rejects resources or admission policy denies | That image pulls, endpoints, or business logic work |
| Diff | Unintended changes to selector, permissions, or image | That the update is definitely safe at runtime |
| Rollout and readiness | New Pods fail to start or stay unready | That clients receive accurate business results |
| Smoke test | Critical call paths and config are actually used | That every load and failure case has been tested |

On rendered manifests from either approach, check at minimum:

- Service selector matches Pod template in the right namespace.
- Named `targetPort` and probes point to the right listener.
- Immutable Deployment selector did not change due to an environment or version label.
- Replicas, resources, and image reference match locked inputs.
- Referenced ConfigMap, Secret, and ServiceAccount names exist or will be created by a designated owner.
- Cluster-wide namespace discovery or excess RBAC is not opened unnecessarily.
- Dev and production do not accidentally point to the same database or secret source.

If HPA manages replicas, avoid having multiple actors repeatedly overwrite `spec.replicas`. The overlay or chart interface must make clear who owns workload scale.

## 11. Resource ownership and rollback

### 11.1. Pick one owner for desired state

If a Deployment is managed by a Helm release, do not run `kubectl apply -k` to update that same Deployment with a different definition. If using GitOps, changes must flow through the state source watched by the controller.

`helm template` only renders the chart; applying its output with `kubectl` does not create a Helm release for future Helm history or rollbacks. Using a chart as a renderer and using Helm for release management are two different operating models.

### 11.2. Rollback must include both artifacts and required configuration

With Kustomize, you typically revert to an approved commit or input set, re-render, and deploy through the owning workflow. The tool does not maintain release history like Helm.

With a Helm release, you can inspect history and pick a revision:

```shell
helm history orders-service --namespace training-dev
helm rollback orders-service REVISION --namespace training-dev --wait --timeout 5m
```

Replace `REVISION` with an inspected revision number. Chart version, release revision, and image digest are three distinct identifiers.

Rollback does not automatically revert database data, external system changes, or externally managed Secrets. `kubectl rollout undo` also does not restore the entire Service, RBAC, and every ConfigMap from a release. Retain release inputs and required dependencies for the chosen rollback window.

### 11.3. Record release evidence

A release can be described by:

```text
application source commit
+ image digest
+ manifest commit or chart version
+ environment inputs and override order
+ render tool version
+ target cluster/namespace
+ rollout and business check results
```

Do not include secret contents in this record. Record identifiers or versions of secret sources as permitted by environment policies.

## 12. Common errors and investigation guide

| Symptom | What to inspect | Cause-based fix |
| --- | --- | --- |
| Edited overlay yet output unchanged | Right overlay path? Does patch target right kind/name/container? | Render the right target and fix patch selector |
| Service loses backends after adding env label | How did transformer or template alter selector? | Compare selector against Pod labels in rendered output |
| App still uses old timeout | Is actual source env, file, or API; were Pods replaced? | Verify loading strategy and rollout/refresh |
| ConfigMap exists yet Spring fails via API | Hashed name, namespace, and Spring source name | Unify naming and referencing mechanism |
| Helm accepts key yet resources unchanged | Do templates actually use the key? | Fix chart interface or remove misleading parameter |
| Values right in dev yet wrong in prod | File order and CLI flags | Explicitly record the final rendered input set |
| API rejects replicas or `env.value` | Wrong number/string type or indentation | Read rendered YAML, not only templates |
| Discovery returns `403` after env switch | ServiceAccount, token, RoleBinding, and namespace | Fix runtime permissions per real requirements |
| Rolled back image yet app still has config error | Do old ConfigMap/Secret still exist; is config compatible? | Restore the full required release set, not just the image |
| Helm upgrade and GitOps overwrite each other | Multiple owners managing the same resource | Unify on one desired-state owner |
| Prod runs different image despite same tag | Was the tag overwritten? | Compare and promote by approved digest |

If manifest checks pass yet Pods still fail, move on to logs, events, readiness, EndpointSlices, and requests from a real client. Do not keep piling on patches to fix an issue that actually lives in the application or a dependent system.

## 13. Practice and self-assessment

Choose **one** approach, prepare test namespaces, and replace all placeholders:

1. Render dev and production; list differences matching the table in section 2.
2. Confirm the same release uses the exact same image digest upon promotion.
3. Deploy dev and verify the Service has ready backends.
4. Change only `greeting` or timeout. Re-render and pinpoint which change in the Pod template causes a rollout.
5. Confirm the application actually reads the new value, not just that the ConfigMap holds new data.
6. If enabling a Spring Cloud Kubernetes API feature, add dedicated identity and permissions and verify with live requests.
7. Rehearse reverting to a prior input set and note which components are not automatically restored.

You have mastered the lesson when you can answer:

- Why does copying the entire dev directory to production easily introduce unintended differences?
- When is a simple overlay clearer than a chart full of conditionals?
- What effect does a values key unused by templates have?
- Why can Kustomize update `configMapRef` yet fail to update a ConfigMap name inside Spring configuration data?
- Why does a stably named ConfigMap need an extra update strategy for Pods using `envFrom`?
- What does a checksum in the Pod template do, and what does it fail to do for external Secrets?
- Why must enabling discovery consider dependencies, namespaces, tokens, and RBAC together?
- When using Helm solely to render and applying via another tool, who owns release history?

The required outcome is a manifest set reproducible from explicit inputs, accurately expressing environment differences while keeping Spring application links operational. The chosen tool should help the team read, verify, and maintain those differences throughout the release lifecycle.
