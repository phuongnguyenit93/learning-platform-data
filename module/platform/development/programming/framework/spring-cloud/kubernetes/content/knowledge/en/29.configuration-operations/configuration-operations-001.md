# Managing ConfigMap and Secret Changes via GitOps Workflows

In the **Configuration Operations** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson builds a workflow to take configuration changes from Git to the live serving state of a Spring application. The workflow must answer four questions: who made the change, which version the system applied, what values the application is actually using, and how to return to a safe state.

Spring Cloud Kubernetes supports reading configuration and receiving change notifications; GitOps provides the mechanism for managing desired state and synchronizing resources. These two mechanisms must be connected through an explicit operational policy, rather than assuming that merging a pull request means every Pod has loaded the new configuration.

## 1. Scenario and Target Outcomes

Suppose the `orders` service runs three replicas in the `payments` namespace. The current release uses ConfigMap `orders-config-r41`, Secret `orders-db-cred-r11`, and a verified application image.

The operations team wants to:

- Change the `inventory` call timeout from two seconds down to 1,500 milliseconds.
- Keep the page size limit at 100 items.
- Switch to database credential version `cred-r12`.
- Test in staging before promoting to production.
- Have evidence that each replica has transitioned and preserve a rollback path for a defined period.

The change will create ConfigMap `orders-config-r42` and Secret `orders-db-cred-r12`, then switch the Deployment references. Real credentials do not appear in the lesson text or plaintext example manifests.

After this lesson, you will be able to design a configuration pull request, protect Secrets in Git, choose between rollout or refresh, track convergence stages, and handle rollbacks without letting the controller overwrite emergency hotfixes.

## 2. Which State Does GitOps Manage?

OpenGitOps describes the principles: desired state is declarative, versioned and immutable, pulled automatically by agents, and continuously reconciled against actual state. [OpenGitOps: GitOps Principles](https://opengitops.dev/).

A typical configuration delivery flow:

```mermaid
flowchart LR
    A[Pull request] --> B[Checks and review]
    B --> C[Approved Git revision]
    C --> D[GitOps controller]
    D --> E[ConfigMap, Secret, Deployment]
    E --> F[Rollout or refresh]
    F --> G[Effective configuration]
    G --> H[Observation and verification]
```

There are at least three state layers that must be tracked separately:

| Layer | Example in scenario | Required evidence |
| --- | --- | --- |
| Declarative state | Git revision containing `cfg-r42` configuration | Commit, review, and selected rendered artifacts |
| Resource state | ConfigMap/Secret exist; Deployment references the new version | Reconcile status, objects, and Pod template |
| Application state | Process uses 1,500 ms timeout and new credentials | Non-sensitive configuration observation, functional checks, and new connections |

A controller reporting a successful sync does not by itself prove that a connection pool has swapped credentials or that all beans have been recreated. Conversely, a Pod reporting Ready does not by itself prove it is using the intended configuration source if an old environment variable still overrides the desired value.

### Responsibilities of Each Actor

| Actor | Responsibility in the workflow |
| --- | --- |
| Configuration author | State the purpose, blast radius, verification method, and rollback path |
| Reviewer | Verify the configuration contract, compatibility, permissions, and rollout plan |
| CI | Validate syntax, rendering, policies, secret leaks, and automatable conditions |
| GitOps controller | Fetch the authorized revision, decrypt or orchestrate secret sources per design, apply and reconcile resources |
| Application/refresh controller | Load configuration, validate it, and transition to a usable state |
| Operator | Monitor convergence, halt release when criteria fail, and execute recovery procedures |

Do not let a CI pipeline, a GitOps controller, and another management tool write to the same configuration fields of an object without a clear ownership contract. Every resource needs a clear managing actor; a controller creating Secrets from an external store is also an actor in this chain.

## 3. Classifying ConfigMaps, Secrets, and Data Stored in Git

ConfigMaps are suited for non-secret configuration data. Secrets are intended for sensitive data, though base64 in the `data` field is only an encoding representation, not cryptographic encryption. [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/), [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

Classification example for `orders`:

| Information | Where declared in design |
| --- | --- |
| Timeout, page limit, schema version | Reviewed ConfigMap in Git |
| Database username/password | Encrypted Secret or reference to a secret store |
| Pod's ConfigMap/Secret references | Deployment in Git |
| Private key for decrypting Secrets | Secure provisioning/bootstrap mechanism outside plaintext Git |
| Credential version and revocation decision | Operational metadata and history in an authoritative system |
| Effective configuration values per replica | Appropriate observability data; do not expose credentials |

Do not place credentials inside datasource URLs, change-description annotations, or pull request content. Also inspect CI logs, rendered artifacts, temporary files, and tool caches, as these channels can leak data even when the final file in Git is encrypted.

### Two Main Options for Secrets

| Option | What does Git contain? | Components that must be protected |
| --- | --- | --- |
| SOPS-encrypted Secret | Manifest with encrypted sensitive fields and SOPS metadata | Keys/KMS, decryption permissions, controller, and plaintext handling paths |
| Secret fetched from external store | Source declaration, version, and sync target | Provider/controller identity, external store permissions, and target Secret lifecycle |

Flux supports decrypting SOPS manifests during reconciliation. The decryption key must be provisioned to the deployment environment via an appropriate mechanism; never commit the private key alongside the ciphertext. [Flux: Manage Kubernetes secrets with SOPS](https://fluxcd.io/flux/guides/mozilla-sops/).

With External Secrets Operator, an `ExternalSecret` declaration describes fetching data from a provider and creating the target Secret. Refresh policies and version references affect when the data changes. [External Secrets Operator: ExternalSecret](https://external-secrets.io/latest/api/externalsecret/).

If an external source points to a mutable "latest" value, the same Git commit may not reproduce the same credentials over time. For full traceability, record the actual source version and use pinned version references when the provider and business requirements allow.

Do not let GitOps directly manage the `data` field of a target Secret while another operator overwrites those same fields. When using an external store, GitOps typically manages the source declaration; the operator is responsible for creating/updating the target Secret according to the chosen contract.

## 4. Choosing the Application Strategy Before Opening a Pull Request

Two patterns are commonly used:

| Pattern | How it is applied | Trade-offs |
| --- | --- | --- |
| Versioned resources, loaded at startup | Create a new name and update the Pod template to roll out | Easy to identify configuration set per Pod; requires managing rollout time and retaining old versions |
| Stable-name resources, dynamic updates | Modify data then trigger a verified refresh mechanism | Can update quickly; requires managing latency, reloaded beans, and heterogeneous state |

The primary lab chooses the first pattern. Do not enable refresh simply because Spring Cloud Kubernetes is on the classpath.

Kubernetes only initiates a Deployment rollout when the Pod template changes. Modifying the data of a ConfigMap referenced by its existing name does not automatically change the Pod template. Changing `configMap.name`, `secret.secretName`, or an annotation under `spec.template.metadata` are ways to mutate the template. [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

An annotation in the Deployment's `metadata.annotations`, outside `spec.template`, does not have the same effect. For checksums, the checksum value must be computed by tooling from the relevant content and placed in the Pod template; Kubernetes does not automatically interpret an arbitrary annotation as a request to watch a ConfigMap.

If computing a checksum from a Secret, review the risk of information leakage through digests of low-entropy data and through render logs. In this example, use a credential version name/label that contains no secret values.

## 5. Designing a Rollback-Capable Configuration Set

Do not assign only a single version number for the application. Identify the full release bundle:

```text
image:               verified orders 1.4.2
config revision:     cfg-r42
ConfigMap:           payments/orders-config-r42
credential revision: cred-r12
Secret:              payments/orders-db-cred-r12
Git revision:        commit observed by the controller
config schema:       version 1
```

`cfg-r42` and `cred-r12` are version labels defined by the application team, not values auto-generated by Kubernetes. Kubernetes `resourceVersion` also does not replace a release version or Git commit.

Keep configuration and credential versions separate so rollback can be evaluated independently. When only the timeout has an issue, you can revert the configuration to the previous version while keeping the newly rotated credentials that succeeded.

### Keeping Old Versions as Part of Desired State

If pruning is enabled, removing an old manifest from the rendered resource set can cause the controller to delete that resource. Keeping history in Git does not mean the old resource still exists in the cluster for a rollback Pod to use. [Flux: Kustomization, prune](https://fluxcd.io/flux/components/kustomize/kustomizations/#prune).

The transition workflow is divided into three phases:

1. **Prepare:** add the new ConfigMap/Secret and keep the old versions in desired state; confirm the new resources are ready.
2. **Switch references:** update the Deployment to the selected set; monitor the rollout and functionality.
3. **Clean up:** remove old versions only after the rollback window has closed, no relevant consumers remain, and the credential policy permits it.

These three phases can be represented as separate pull requests/sync batches. If using a single automated release pipeline, equivalent wait steps and checks must exist. A single commit containing multiple objects does not create an atomic transaction across the cluster.

## 6. Rollout Example with Versioned ConfigMap and Secret

The example uses Spring Boot Config Data and a Secret volume. The application calls services via Service DNS; unnecessary Kubernetes API access features are disabled in the baseline template. The image already includes Actuator, an appropriate datasource, and supports running with the selected UID/GID. Replace the illustrative image with a verified build; in real release pipelines, prefer referencing images by managed digest.

### 6.1. New ConfigMap

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-config-r42
  namespace: payments
  labels:
    app.kubernetes.io/name: orders
  annotations:
    learning.example/config-revision: cfg-r42
immutable: true
data:
  application.yaml: |
    orders:
      schema-version: 1
      config-revision: cfg-r42
      inventory-timeout: 1500ms
      max-page-size: 100
    spring:
      datasource:
        url: jdbc:postgresql://orders-db.payments.svc.cluster.local:5432/orders
      cloud:
        kubernetes:
          config:
            enabled: false
          secrets:
            enabled: false
          discovery:
            enabled: false
```

`immutable: true` prevents modifying this object's data content after creation; to change configuration, create a new versioned name and update the reference. Do not enable forced replacement just to overwrite data on a name declared immutable. [Kubernetes: Immutable ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/#immutable-configmaps).

The `orders.*` properties are a contract defined by this lesson's application. They are not built-in properties of Spring Cloud Kubernetes.

### 6.2. New Secret and Deployment References

The encrypted Secret file is generated using the operations team's tooling. Before the encryption step, the target structure is Secret `orders-db-cred-r12` in `payments`, type `Opaque`, with `immutable: true` and two keys `username`, `password` in `data`. Never commit plaintext or unencrypted base64 to Git.

Illustrative ServiceAccount and Deployment:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-runtime
  namespace: payments
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: payments
spec:
  replicas: 3
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
      annotations:
        learning.example/config-revision: cfg-r42
        learning.example/credential-revision: cred-r12
    spec:
      serviceAccountName: orders-runtime
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 2000
        fsGroup: 2000
      containers:
        - name: app
          image: registry.example.internal/orders:1.4.2
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_IMPORT
              value: "file:/etc/order-config/application.yaml,configtree:/etc/order-secrets/"
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: application-config
              mountPath: /etc/order-config
              readOnly: true
            - name: database-credentials
              mountPath: /etc/order-secrets
              readOnly: true
      volumes:
        - name: application-config
          configMap:
            name: orders-config-r42
        - name: database-credentials
          secret:
            secretName: orders-db-cred-r12
            defaultMode: 0440
            items:
              - key: username
                path: spring.datasource.username
              - key: password
                path: spring.datasource.password
```

The Secret is projected into two files named after the datasource properties. `configtree:` maps files to properties; importing a YAML file and importing a directory tree are two distinct Spring Boot mechanisms. Do not use `optional:` here because configuration and credentials are required inputs. [Spring Boot: Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

Volume group permissions and the ability to run with the UID/GID inside the image must be verified. `0440` is an octal number in YAML. The template does not use `subPath`, and the ServiceAccount does not need GET Secret permission merely for the process to read mounted files.

`maxUnavailable: 0` is not a guarantee of zero downtime in every scenario. A rollout also requires cluster resources for surge Pods, reliable readiness probes, backward compatibility, and proper graceful request termination in the application. `revisionHistoryLimit` retains ReplicaSet history; it does not preserve ConfigMaps/Secrets that have been pruned.

If the application uses DiscoveryClient or Spring Cloud LoadBalancer with a supplier requiring the Kubernetes API, keep the needed features enabled and grant the corresponding token/RBAC. Receiving configuration via volumes does not force disabling discovery; the template disables it because the baseline scenario does not need that feature.

## 7. Integrating Encrypted Secrets into the Reconcile Chain

The example uses Flux with SOPS. Other mechanisms must be configured according to the chosen controller; do not let two GitOps controllers simultaneously manage the illustrative resources.

### 7.1. Illustrative Repository Structure

```text
.sops.yaml
clusters/
  staging/
    orders/
      kustomization.yaml
      serviceaccount.yaml
      deployment.yaml
      orders-config-r41.yaml
      orders-config-r42.yaml
      orders-db-cred-r11.secret.yaml
      orders-db-cred-r12.secret.yaml
```

The `r41` and `cred-r11` files are manifests retained from the previous release. Both Secrets in this tree are encrypted files. Production has its own directory/overlay and key policy appropriate for the environment; do not copy staging credentials to production just to keep diffs similar.

The application's Kustomize file:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - serviceaccount.yaml
  - orders-config-r41.yaml
  - orders-config-r42.yaml
  - orders-db-cred-r11.secret.yaml
  - orders-db-cred-r12.secret.yaml
  - deployment.yaml
```

This is a Kustomize rendering configuration, distinct from the Flux `Kustomization` custom resource shown later. Keep these two API names distinct when reading errors and during CI checks.

### 7.2. Encryption Policy

An illustrative `.sops.yaml`:

```yaml
creation_rules:
  - path_regex: '.*\.secret\.yaml$'
    encrypted_regex: '^(data|stringData)$'
    age: '<ENVIRONMENT_AGE_PUBLIC_RECIPIENT>'
```

Replace the placeholder with the actual public recipient of the environment before use. Private keys do not belong in this file. Metadata and key names may remain visible; avoid placing sensitive information in names, annotations, or fields not protected by the encryption policy.

The Secret creation workflow must encrypt data before committing changes, and verify that SOPS metadata is present and sensitive fields are encrypted. Never fabricate an `ENC[...]` string by hand. An encrypted manifest is input to the decryption pipeline, not a Secret manifest that can be applied directly via `kubectl apply`. [Flux: SOPS workflow](https://fluxcd.io/flux/guides/mozilla-sops/).

Do not let a rendering/decryption pipeline print plaintext manifests to logs or shared artifacts. Masking output only at the final step does not fix data already printed by an earlier tool.

### 7.3. Flux Kustomization

Assume Flux is bootstrapped, a `GitRepository` named `platform-config` exists, and the age key is securely provisioned via Secret `sops-age` in `flux-system`. The `payments` namespace and controller permission scope have been prepared by administrators.

```yaml
apiVersion: kustomize.toolkit.fluxcd.io/v1
kind: Kustomization
metadata:
  name: orders-staging
  namespace: flux-system
spec:
  interval: 1m
  path: ./clusters/staging/orders
  sourceRef:
    kind: GitRepository
    name: platform-config
  targetNamespace: payments
  prune: true
  wait: true
  timeout: 5m
  decryption:
    provider: sops
    secretRef:
      name: sops-age
```

This Flux declaration belongs to the platform management layer, not in the self-managed resource list of the application directory above. The key in `sops-age` must be managed and recovered through an independent bootstrap procedure; do not make key recovery depend on the very manifest that can only be read with that key.

Flux can wait for the health of reconciled resources; `wait` and `timeout` do not replace business-level verification. When splitting into multiple Kustomizations, design dependencies and version checks for those dependencies; seeing a dependency Ready from a previous reconciliation does not prove it is already at the version being released. [Flux: Kustomization](https://fluxcd.io/flux/components/kustomize/kustomizations/).

In Argo CD, sync phases/waves are a separate mechanism for ordering synchronization. The `argocd.argoproj.io/sync-wave` annotation has no equivalent effect in Flux. Apply order also does not by itself prove an operator has finished creating a Secret or that credentials in an external system are usable. [Argo CD: Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

## 8. Validating the Configuration Contract Before Serving Traffic

A small contract for the example:

| Property | Acceptance condition defined by the application |
| --- | --- |
| `orders.schema-version` | Equals 1 for the image being released |
| `orders.config-revision` | Non-blank value for traceability |
| `orders.max-page-size` | Between 1 and 200 |
| `orders.inventory-timeout` | Between 100 ms and 5 seconds |
| Datasource credentials | Present and valid for required runtime permissions |

Binding/validation example for non-sensitive properties using Jakarta Validation and a record:

```java
import java.time.Duration;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "orders")
public record OrdersSettings(
        @Min(1) @Max(1) int schemaVersion,
        @NotBlank String configRevision,
        @Min(1) @Max(200) int maxPageSize,
        @NotNull Duration inventoryTimeout) {

    @AssertTrue(message = "orders.inventory-timeout is outside policy")
    public boolean isTimeoutWithinPolicy() {
        return inventoryTimeout != null
                && inventoryTimeout.compareTo(Duration.ofMillis(100)) >= 0
                && inventoryTimeout.compareTo(Duration.ofSeconds(5)) <= 0;
    }
}
```

Register this type using `@EnableConfigurationProperties(OrdersSettings.class)` on a scanned configuration class, or use the project's configuration properties scan mechanism. Ensure the validation dependency and JDK match the chosen BOM.

This is a load-time check for the rollout example, not a mechanism for auto-updating a record upon refresh. Never expose credentials in validation error messages. A configuration record containing a password could also leak values via `toString()` if logged improperly.

The contract must also consider relationships between properties: dependency call timeouts versus total request budgets, pool sizes versus connection limits, or configuration schema versus image capabilities. Syntactically valid YAML can still produce an unusable configuration.

## 9. Pull Requests, CI, and Promotion Across Environments

### 9.1. Contents of a Configuration Pull Request

A pull request for `cfg-r42` should describe:

- **Purpose:** reduce the inventory call timeout per the analyzed request budget.
- **Scope:** `orders` in staging; compatible image and schema versions.
- **Changed values:** state only non-sensitive values; for Secrets, state the version and rotation purpose.
- **Application method:** create new resources, wait until ready, then switch references to roll out.
- **Acceptance criteria:** all replicas use the desired version, functionality passes, and latency/errors are within chosen thresholds.
- **Rollback:** can revert to `cfg-r41` while keeping `cred-r12` if the new credential is already accepted or the old credential has been revoked.
- **Cleanup:** when old resources will be removed and who is responsible for confirming.

Do not force reviewers to infer the recovery plan from filenames. For encrypted Secrets, ciphertext diffs do not reveal semantic changes; provide evidence regarding source, version, and permission scope without putting values into public review comments.

### 9.2. Appropriate CI Verification Layers

| Verification layer | What it should detect |
| --- | --- |
| Kubernetes syntax and schema | Invalid YAML, malformed resource structure, missing namespace or name |
| Helm/Kustomize rendering | Overlays produce expected resources, target environment, references, and no unintended deletions |
| Configuration policy | Out-of-range values, missing required properties, incompatible schema |
| Secret policy | Plaintext/unencrypted base64 data, private keys, unnecessary keys, or out-of-scope external sources |
| Application behavior | Binding/validation and configuration consumption paths meet requirements |
| Change plan | Intentional rollout/refresh, preserved rollback resources, and no unnecessary permission expansion |

For YAML embedded inside `ConfigMap.data.application.yaml`, Kubernetes schema checks on the ConfigMap do not validate the Spring contract inside that string. Parse and validate the application configuration layer separately.

Run rendering with pinned/managed tool and dependency versions. Avoid letting the same commit produce different outputs simply because a chart, image tag, or external reference drifted to a newer version.

If the rendered output still contains SOPS-encrypted data, do not send it straight to the API server as a decrypted Secret for validation. Validate encryption structure at the appropriate layer; steps requiring plaintext must run in an authorized environment without leaking plaintext to outputs or artifacts. CI does not necessarily need production decryption keys just to validate non-sensitive ConfigMap changes.

### 9.3. Promotion Means Moving a Verified Change

After staging meets criteria, open a change for production following the repository structure and organizational release policy. Clearly record which revision/artifact was verified and what differs between environments.

Do not equate promotion with copying the entire set of staging manifests. Endpoints, namespaces, permissions, decryption keys, credential sources, and resource limits may differ. These differences must be expressed intentionally in overlays or reviewed parameters.

Do not use Secret aliases that can change silently without recording the source version. If operations chooses automated rotation independent of Git, treat it as a separate change stream with its own observability and ownership, rather than assuming every runtime change originates from a new commit.

## 10. When Choosing Dynamic Updates with Spring Cloud Kubernetes

The stable-name pattern can fit configurations designed to change while the application is running. The following entire chain must be addressed:

```text
New data is applied by the controller
  → change detection component receives the right event
  → configuration source can read the new version
  → related bindings/beans are updated according to supported capabilities
  → application behavior transitions safely
  → all replicas are confirmed to have converged
```

Spring Cloud Kubernetes can load property sources via `spring.config.import: "kubernetes:"`. This mechanism should be chosen explicitly rather than accidentally mixed with mounted files and old environment variables. When multiple sources set the same property, verify the actual precedence order. [Spring Cloud Kubernetes: PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

Configuration Watcher monitors changes and coordinates refreshes over HTTP or Spring Cloud Bus; files on a volume updated by Kubernetes do not automatically ensure Spring has reloaded configuration. With mounted sources, also account for propagation delay from API change to Pod file update and the reload behavior of the chosen configuration path. [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Checks required before using refresh in production:

| Question | Operational significance |
| --- | --- |
| Which beans actually receive the new value? | A changed value in Environment does not prove the live object using it has changed |
| Are any values read only at initialization? | Requires recreating components or choosing a rollout |
| Does changing multiple fields create intermediate states? | Requires valid snapshots, compatibility, and safe transition handling |
| If binding/initialization fails, which version is kept? | Do not assume refresh is transactional with automatic rollback |
| How fast do replicas converge? | Must measure data freshness and handle temporary mixed versions |
| Can refreshes burst when GitOps modifies multiple objects? | Requires load throttling and avoiding multiple triggers firing together |

Spring Cloud has specific rules for `@RefreshScope` and beans that do not support refresh; the documentation notes that `HikariDataSource` belongs to the group not refreshed by that mechanism. Do not promise that a POST refresh will swap every connection pool or credentials of open connections. [Spring Cloud Context: Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html#refresh-scope).

For mutable volumes, file updates have propagation delay; ConfigMaps injected as environment variables require a restart to pick up changes, and `subPath` mounts do not receive ConfigMap updates via standard volume synchronization. [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

In this lesson's rollout example, no additional watcher is deployed for the same configuration set. If there is a separate need for refresh, explicitly classify property groups, data sources, watcher permissions, and verification paths; secure management endpoints, brokers, and Secret data within their proper scope.

## 11. Verification from Git Revision to Effective Configuration

### 11.1. Observing Controllers and Resources

Illustrative read-only commands for a Flux-managed environment:

```powershell
flux get sources git -n flux-system
flux get kustomizations -n flux-system
kubectl get kustomizations.kustomize.toolkit.fluxcd.io orders-staging -n flux-system -o jsonpath='{.status.lastAppliedRevision}'
kubectl get configmap orders-config-r42 -n payments
kubectl get secret orders-db-cred-r12 -n payments
kubectl get deployment orders -n payments -o jsonpath='{.spec.template.spec.volumes[*].configMap.name}'
kubectl get deployment orders -n payments -o jsonpath='{.spec.template.spec.volumes[*].secret.secretName}'
kubectl rollout status deployment/orders -n payments --timeout=5m
kubectl get pods -n payments -l app=orders
```

The operator running these needs appropriate observation permissions. The tabular Secret listing command above does not request printing Secret contents to the screen, but GET Secret permission still allows reading values; do not grant that permission broadly to everyone just to monitor rollouts.

Verify the revision applied by the controller, error states, and actual references in the Pod template. Do not conclude merely from a webhook being sent or a pipeline finishing that the controller has definitely reconciled the new revision.

### 11.2. Evidence at the Application Layer

The application can emit a non-sensitive configuration event such as:

```text
config_effective pod=orders-example-abc
config_revision=cfg-r42 schema_version=1
inventory_timeout_ms=1500 max_page_size=100
credential_revision=cred-r12
```

This event is an observability interface designed by the application, not a default log guaranteed by Spring Cloud Kubernetes. Non-sensitive values must be read from the object actually in use, not merely copied from intended deployment annotations.

`credential_revision=cred-r12` is a traceability label, not the sole proof that every connection is using the new password. Verify new connections and transition status at the database using permitted observability data, without logging passwords or password hashes.

Avoid exposing `/actuator/env`, `/configprops`, or a custom endpoint returning the entire configuration just to check versions. Use a non-sensitive subset, restrict viewers, and never put Secrets into metric labels.

### 11.3. Post-Rollout Acceptance Criteria

A set of acceptance criteria for the example:

1. The controller observed and applied the correct Git revision.
2. The Deployment/Pods reference the correct ConfigMap and Secret versions; old versions remain present during the rollback window.
3. All three new replicas reach readiness and report effective configuration `cfg-r42`.
4. Functional requests pass with the new timeout and page limit.
5. New connections use credential `cred-r12` with proper runtime permissions.
6. Error rates, latency, restart counts, and database load are within accepted thresholds.
7. No unexpected replicas continue serving with old configuration when the transition is declared complete.

During a rolling update, multiple configuration sets may coexist. Changes must be compatible during this window or require a different deployment strategy. Readiness must reflect the ability to serve safely, not merely that the process has opened an HTTP port.

## 12. Rollback and Handling Out-of-Band Changes

### 12.1. Rollback by Failed Component

| Incident | Recovery direction to evaluate |
| --- | --- |
| New timeout is too low | Create a Git change reverting the reference to `orders-config-r41`, potentially keeping `cred-r12` |
| Configuration schema incompatible with image | Restore a verified compatible image/configuration pair |
| New credential rejected by target system | Fix credential source and valid version; only use old version if still permitted |
| Decryption permission lost | Restore permissions/keys via bootstrap workflow; never commit plaintext to bypass the error |
| Old resource already pruned | Restore the required resource from an authorized source before switching Pod references |
| Refresh succeeded on only some replicas | Do not declare completion; recover or roll out to a chosen consistent set |

Bring the desired recovery state into Git via a pull request following the release process. You can use a revert operation or a new change, but inspect the full diff, especially when a commit combines Secret rotation and configuration edits.

`kubectl rollout undo` only reverts the Pod template in Deployment history; it does not automatically restore modified or deleted ConfigMap/Secret data. If the desired state in Git still holds the new references, the next reconcile can revert the workload back to the new set. Do not rely on a standalone Deployment rollback command to declare a configuration rollback complete.

### 12.2. Revoked Credentials Are Not a Valid Rollback Option

Keeping old ciphertext and the decryption key does not make a password revoked at the database usable again. During an incident, you may need to keep the new credentials and only roll back business configuration, or issue another new credential with the proper permission scope.

When deciding the overlap window for two credentials, balance recovery requirements against risk exposure at the target system. Deleting a Kubernetes Secret also does not automatically revoke credentials in the database.

If a decryption key is compromised, re-encrypting the current file does not remove historical ciphertexts from Git history. Handle compromised credentials and key lifecycles per the incident response plan, rather than treating a re-encryption commit as having revoked all old data.

### 12.3. Hotfixes Must Be Brought Back Under Management

Direct changes via `kubectl edit`, patch, or console may be overwritten on the next sync, depending on the controller and reconcile/self-heal configuration. With Argo CD, automated sync, self-heal, and prune are options that must be understood separately. [Argo CD: Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

When an incident playbook permits out-of-band intervention, identify the exact application/controller scope, coordinate pausing or restricting reconciliation appropriately, record the change, and bring the retained state back into Git before restoring normal management. Never disable GitOps across the entire cluster just to fix one property of one application.

## 13. Controlled Practice and Troubleshooting

Practice in staging/lab using dummy credentials or restricted test accounts. Manifests and commands in this lesson are for educational guidance; do not apply them to production without preparing the corresponding images, Git sources, keys, permissions, and environment policies.

### 13.1. Practice Sequence

1. Deploy the baseline `cfg-r41` and `cred-r11`, recording functional evidence alongside effective configuration.
2. Open a pull request preparing `orders-config-r42` and encrypted Secret `cred-r12`; keep the old versions in desired state.
3. Check CI, review, and wait for the controller to create new resources; verify the new credential source at the target system.
4. Open a change switching the Deployment to the new references, monitoring rollout and configuration on each replica.
5. Test business requests, new connections, latency, and errors; record the timestamp when all replicas converge.
6. Create an out-of-contract configuration change, such as `max-page-size: 0`, to verify that CI/validation blocks it or new Pods do not receive traffic.
7. Create a Git change restoring valid configuration; verify the controller, Pod template, and effective values.
8. Practice rolling back configuration only while keeping the new credentials, then verify revoked old credentials cannot be reused.
9. After the chosen rollback window, open a cleanup change for old versions and verify prune deletes only the intended resources.

Do not attempt to edit the `data` of an immutable ConfigMap to simulate a new version. Create a new versioned object and change the reference exactly as taught in the workflow.

### 13.2. Troubleshooting by Chain Breakpoint

| Symptom | First check | Resolution |
| --- | --- | --- |
| Merge completed but applied revision did not change | Source, branch/path, reconcile status, and Git read permissions | Fix desired state fetching path or controller error |
| Secret failed to be created | Key/recipient, KMS permissions, SOPS syntax, and apply permissions | Restore the proper decryption/provisioning path |
| Apply reports immutable data cannot be modified | Is an old name being reused for new content? | Create a new versioned name and update references |
| New ConfigMap exists but Pods do not change | Did the Pod template change? | Update references or chosen rollout mechanism |
| New Pods stuck waiting on mount | Name, namespace, keys, and Secret creation status | Fix dependencies/references; do not add Secret API permissions if only using volumes |
| Pod Ready but old values are still used | Source precedence order and the object actually holding configuration | Remove unexpected overrides or fix loading path |
| Refresh invoked but pool did not change credentials | Bean refresh capability and open connections | Choose an appropriate transition/rollout mechanism |
| Rollback points to a missing object | Current desired state, inventory, and prune policy | Restore valid resources before switching references |
| Hotfix got overwritten | Desired state and application reconcile policy | Bring retained decisions back to Git and complete the incident playbook |

A configuration change is only considered operationally complete when desired state, cluster resources, and application behavior match the selected version set; functionality meets requirements; Secrets remain protected; and the retention/revocation plan for old versions has been executed on schedule.
