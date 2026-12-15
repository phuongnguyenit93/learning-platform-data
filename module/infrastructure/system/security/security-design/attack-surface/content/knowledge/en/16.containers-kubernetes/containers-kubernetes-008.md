# ConfigMap

A ConfigMap is a Kubernetes resource used to store non-confidential configuration as key-value pairs or files and provide that configuration to containers. Applications can receive ConfigMap values via environment variables, command/argument parameters, volume mounts, or projected volumes. This decouples configuration from container images, enabling the same image to deploy across multiple environments with different configuration values.

In container and Kubernetes attack surface management, a ConfigMap is part of the configuration path from the control plane to workloads. Modifying a value can change endpoints, feature flags, proxies, logging, TLS behavior, file paths, or application startup behavior. A ConfigMap is not a secret store: anyone with permission to read the object, create workloads that can mount it, or access related nodes/backups can access the configuration data. Therefore, clearly separate public configuration data from credentials, restrict read and write permissions, control deployment sources, monitor changes, and verify how applications consume values.

The goal is to inventory ConfigMaps by namespace and workload, classify contents, identify consumers and mount methods, apply RBAC least privilege, manage lifecycle and update semantics, protect GitOps/CI/CD, prevent config injection, and detect out-of-process changes. Inventory should link ConfigMaps to owners, namespaces, applications, keys, data classification, Pod/Deployment consumers, service accounts, source repositories, policies, and verification evidence.

## 1. What is a ConfigMap?

A ConfigMap is a namespaced Kubernetes API object designed to hold non-sensitive configuration data. It allows containers to read configuration values without baking them into images.

Application configuration example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-config
  namespace: production
data:
  APP_MODE: "production"
  LOG_LEVEL: "info"
  FEATURE_NEW_CHECKOUT: "false"
  config.yaml: |
    server:
      port: 8080
    database:
      host: orders-db.internal
      port: 5432
```

A ConfigMap can store:

- Simple configuration values such as log levels, ports, feature flags, and environment names.
- Configuration files such as YAML, JSON, INI, or web server configurations.
- Non-credential service endpoints or hostnames.
- Non-secret application parameters and defaults.
- Binary contents suitable for the `binaryData` field, if genuinely needed as a ConfigMap.

Never use ConfigMaps to store passwords, access tokens, private keys, database connection strings containing credentials, signing keys, or other confidential data. Use Kubernetes Secrets or an appropriate secret manager, and configure encryption at rest and access controls for Secrets as required.

## 2. Where does ConfigMap sit in the Kubernetes attack surface?

ConfigMaps traverse multiple control-plane and data-plane components:

| Component | Role | Risks to consider |
|---|---|---|
| Kubernetes API server | Receives, authenticates, and authorizes ConfigMap operations | Overly broad RBAC, unauthorized API access |
| etcd | Stores cluster state | Backups or etcd access exposing configuration |
| Git repository | Declarative configuration source | Unauthorized changes, data leaks, supply-chain compromise |
| CI/CD or GitOps controller | Renders and applies manifests | Over-privileged pipeline identity, drift, or mis-deployment |
| Admission controller | Validates objects before persistence | Missing or bypassed policies |
| kubelet | Fetches ConfigMaps and provides them to Pods | Node compromise, caches, and node permissions |
| Pod/Container | Reads env, arguments, or mounted files | Config exposure, config poisoning, altered app behavior |
| Service account | Workload identity when calling the Kubernetes API | Unnecessary read/list/watch ConfigMap permissions |
| Operator/controller | Creates or updates ConfigMaps automatically | Controller compromise or unintended reconciliation |
| Audit/logging | Records changes and accesses | Missing evidence or logs containing sensitive data |

A small change in a ConfigMap can affect multiple Pods if the object is shared. Identify all consumers, including Jobs, CronJobs, StatefulSets, DaemonSets, init containers, sidecars, and operators.

## 3. Data structure: data, binaryData, and limits

ConfigMaps have two primary data fields:

- `data`: map of keys and UTF-8 string values.
- `binaryData`: map of keys and binary contents represented as base64 in API serialization.

Keys must follow Kubernetes naming rules, and a single key cannot appear in both `data` and `binaryData`. The total size of a ConfigMap is limited to roughly 1 MiB. For large configurations, split by domain or use an appropriate configuration distribution mechanism instead of creating oversized objects.

Example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: report-renderer-config
  namespace: reporting
data:
  FORMAT: "pdf"
  LOG_LEVEL: "warn"
binaryData:
  public-profile.bin: "AAECAwQ="
```

Base64 in `binaryData` is a binary encoding representation, not security encryption. Anyone permitted to read the object can decode its contents. Never use base64 to hide secrets.

## 4. How ConfigMaps differ from Secrets

| Criterion | ConfigMap | Secret |
|---|---|---|
| Purpose | Non-secret configuration | Credentials and sensitive data |
| API contents | Strings or binary | Sensitive values, typically base64-represented |
| Confidentiality defaults | No dedicated content confidentiality mechanism | Also requires RBAC and encryption at rest; base64 is not encryption |
| RBAC | Must restrict `get`/`list`/`watch`/`create`/`update`/`patch`/`delete` | Must restrict even more tightly due to sensitive data |
| Usage in Pod | `env`, `args`, `volume`, projected volume | `env`, `volume`, projected volume |
| Off-cluster management | GitOps/config repositories often fit non-secret data | Should use a secret manager or appropriate encrypted/sealed workflow |

Never move secrets into ConfigMaps just for templating or GitOps convenience. If a configuration file contains both ordinary values and credentials, separate non-secret parts into a ConfigMap and secrets into a Secret/secret manager; have the application combine them at runtime through a controlled mechanism.

## 5. How Pods consume ConfigMaps

Pods can consume ConfigMaps in several ways. Each method has different update behavior and exposure surfaces.

| Usage method | How it works | Points to note |
|---|---|---|
| `env` with `configMapKeyRef` | Injects one key as an environment variable | Value fixed when container starts |
| `envFrom` | Injects multiple keys as environment variables | Can pass more configuration than the app needs |
| `command`/`args` | Uses values as process arguments | Never interpret data as shell/code |
| Volume mount | Exposes keys as files | Volume updates gradually when the object changes |
| Projected volume | Combines ConfigMap with other volume sources | Must identify all data sources and permissions |
| Init container/sidecar | Reads or transforms config before/alongside the app | Can create extra copies and access paths |

Example injecting a single key into an environment variable:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
  namespace: production
spec:
  containers:
    - name: api
      image: registry.example.test/orders-api:v2
      env:
        - name: LOG_LEVEL
          valueFrom:
            configMapKeyRef:
              name: orders-api-config
              key: LOG_LEVEL
```

Example mounting configuration files:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-renderer
  namespace: reporting
spec:
  containers:
    - name: renderer
      image: registry.example.test/report-renderer:v4
      volumeMounts:
        - name: app-config
          mountPath: /etc/report-renderer
          readOnly: true
  volumes:
    - name: app-config
      configMap:
        name: report-renderer-config
        items:
          - key: LOG_LEVEL
            path: log-level
          - key: renderer.yaml
            path: renderer.yaml
```

Mount only the keys the application requires. Do not mount an entire ConfigMap into every container if only one container needs a single file.

## 6. ConfigMaps are configuration data, not trusted code

ConfigMap values often influence application behavior. Some applications read configuration and use it as command-line arguments, shell variables, templates, policies, URLs, or proxy/web server snippets. If modified by an unauthorized principal, the impact can go far beyond changing a display value.

Examples of controllable configuration:

- API or database endpoints.
- Proxies, DNS resolvers, or upstream services.
- Feature flags and business logic paths.
- CORS origins, redirect URLs, or callback hosts.
- Logging destinations and log levels.
- TLS modes, CA bundles, or hostname validation.
- Plugins, modules, script paths, or loaded files.
- Commands/arguments used by the entrypoint.

Classify individual keys by impact. A `LOG_LEVEL` key may be low risk; an `UPSTREAM_URL`, `AUTH_MODE`, `PLUGIN_PATH`, or `STARTUP_COMMAND` key can alter data paths, trust boundaries, or execution behavior.

Never assume in-cluster configuration is trustworthy solely because it does not come directly from an HTTP request. Configuration sources can be affected by Git accounts, CI/CD tokens, controllers, operators, cluster admins, or users permitted to modify objects.

## 7. Config injection and config poisoning

Config injection occurs when configuration data is interpreted in a context with special syntax or privileges. Config poisoning is altering configuration to make an application malfunction, send data to unintended destinations, or bypass controls.

Risk examples:

- Changing an upstream URL to divert traffic to an attacker-controlled endpoint.
- Editing CORS allowlists or redirect hosts to expand trusted origins.
- Disabling TLS verification or swapping CA references.
- Enabling debug mode and exposing stack traces or sensitive data.
- Changing log destinations or telemetry endpoints to exfiltrate data.
- Editing proxy config files to open internal routes.
- Passing configuration strings into shell scripts using unsafe `eval` or command substitution.
- Changing plugin/module paths so the application loads unexpected components.

Measures:

- Allow only designated owners and controllers to modify ConfigMaps.
- Review changes by individual key risk, not just high-level diffs.
- Validate schemas, data types, enums, URL schemes/hosts, and ranges.
- Never execute or evaluate ConfigMap contents as code.
- Use safe API/argument binding instead of string concatenation into shell commands.
- Restrict endpoints by allowlist and verify TLS.
- Separate sensitive operational configuration from ordinary application config.
- Monitor anomalous changes and maintain rollback procedures.

## 8. RBAC: read and write permissions on ConfigMaps

ConfigMaps are protected by Kubernetes RBAC. Relevant verbs include `get`, `list`, `watch`, `create`, `update`, `patch`, and `delete`.

Risks of individual verbs:

- `get`: reads a specific ConfigMap.
- `list`: enumerates objects and can retrieve contents of multiple ConfigMaps within granted scope.
- `watch`: receives continuous object updates; can observe configuration changes.
- `create`: creates new objects that other workloads may reference if name/namespace matches.
- `update`/`patch`: changes behavior of workloads using the object.
- `delete`: prevents workloads from starting or reloading configuration, causing outages.

Least privilege principles:

- Grant read permissions only to service accounts that genuinely need to call the Kubernetes API.
- Do not grant namespace-wide `list` or `watch` if the app only needs one specific object.
- Separate ConfigMap read permissions from create/modify/delete permissions.
- Scope `Role`/`RoleBinding` to the required namespace.
- Use explicit resource names in `resourceNames` where appropriate; note `resourceNames` limitations for collection operations like `list`/`watch` depending on request construction.
- Do not grant ConfigMap management rights to all developers or all workloads.
- Periodically review `ClusterRoleBinding` and `RoleBinding`.
- Remove bindings and service accounts that no longer have an owner.

Example `Role` permitting reads on only one specific ConfigMap:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-config-reader
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-api-config"]
    verbs: ["get"]
```

This example illustrates API read permission only. Pods consuming a ConfigMap via `env` or `volume` do not necessarily need a service account with `get` permission on ConfigMaps; kubelet fetches the object for the Pod. Never grant API permissions to a workload solely because its Pod references a ConfigMap.

## 9. Pod creation as an indirect ConfigMap access path

Checking only who can `get configmaps` is insufficient. A principal may lack direct ConfigMap read permission yet have permission to create arbitrary Pods, Deployments, Jobs, or workloads in the namespace. If that principal can specify the image/command and reference the ConfigMap, their workload can read values via environment variables or volumes and exfiltrate them.

This indirect access path must be included in the threat model:

1. A principal has permission to create workloads in a namespace.
2. The principal creates a Pod referencing a ConfigMap usable by workloads.
3. The container reads configuration via `env` or mounted files.
4. If the workload is arbitrarily controlled and has network egress, data can be exfiltrated.

Controls:

- Restrict Pod/Deployment/Job creation permissions in namespaces holding sensitive configurations.
- Admission policies restrict image registries, commands, `hostPath`, privileged mode, and baseline egress.
- Separate namespaces by trust boundary and application; avoid placing broad ConfigMaps in shared namespaces.
- Control `pods/exec`, ephemeral containers, and debug access.
- Restrict workload egress and govern service accounts.
- Never store sensitive data in ConfigMaps even if the namespace is considered private.

Namespaces are organizational and RBAC boundaries, not absolute isolation boundaries. Workload creation rights, node privileges, and `cluster-admin` permissions can cross namespace data access assumptions.

## 10. Namespaces and reference scope

ConfigMaps are namespaced resources. Pods reference ConfigMaps in the Pod's own namespace; a Pod spec cannot directly reference a ConfigMap in another namespace by specifying a namespace name.

This separates configuration by application and environment, but does not replace RBAC or network isolation.

Practices:

- Create ConfigMaps in the namespace of the consuming workload.
- Use separate namespaces for production, staging, and development when clear boundaries are needed.
- Do not bundle configurations of multiple applications with different trust levels into one shared object.
- Apply labels/annotations identifying owner, app, environment, and source.
- Restrict cross-namespace controllers or automation with bulk read/write privileges.
- Control Pod creation and `RoleBinding` permissions in namespaces.
- Use network policies to limit workload connectivity; a namespace alone does not block network traffic.

If the same configuration must be shared across namespaces, distribute it via a pipeline/controller with a dedicated identity, inspect contents, and track each copy. Never grant a `ClusterRole` reading all ConfigMaps just to avoid managing copies.

## 11. Environment variables and config exposure risks

ConfigMaps can inject values into environment variables via `env` or `envFrom`. This is convenient for applications, but makes values part of the container process environment.

Risks:

- Environment variables can appear in diagnostic outputs, crash dumps, or debug tools.
- Applications may inadvertently print the entire environment to logs.
- Some libraries display configuration at startup or on error.
- `exec` or debug permissions into a container can allow reading the environment.
- `envFrom` can inject many unnecessary keys into the container.
- Key collisions or invalid names can cause unpredictable behavior between application and runtime.

Principles:

- Map only required keys instead of importing an entire ConfigMap whenever possible.
- Never place secrets in environment variables sourced from ConfigMaps.
- Never log the entire environment or dump full configurations.
- Restrict `pods/exec`, debug endpoints, and process metadata read access.
- Use prefixes to avoid naming collisions where appropriate.
- Validate key names and values before injecting into the environment.
- Document precedence across env from image, Pod spec, and ConfigMap.

Environment variables are read when the container starts. Updating a ConfigMap does not automatically update the environment of running processes; new Pods or a rollout are required.

## 12. Volume mounts and file permissions

When a ConfigMap is mounted as a volume, Kubernetes exposes keys as files inside the container. ConfigMap volumes are mounted read-only; however, processes can still read contents and applications can copy files elsewhere if permitted.

Review:

- Mount only needed keys via `items`.
- Choose a `mountPath` that does not overwrite directories containing critical image files.
- Set an appropriate `defaultMode` and verify process UID/GID can read the file.
- Do not mount the entire ConfigMap into every container in a Pod.
- Avoid mounting sensitive configuration into sidecars that do not need the data.
- Check whether init containers copy files into shared volumes.
- Do not let applications write back to ConfigMap sources; use dedicated writable volumes for runtime state.
- Do not use `hostPath` to share configuration files between workloads without clear requirements.

ConfigMap volumes are not secret storage. Files can be read by container processes and principals with appropriate debug or node-level access.

## 13. Projected volumes, init containers, and sidecars

Projected volumes can combine ConfigMaps with Secrets, Downward API, or service account tokens. This is convenient, but each data source and mounted container must be checked.

Questions:

- Does the volume contain both ConfigMaps and Secrets?
- Which containers mount the volume and do they truly need all files?
- Do init containers copy or transform configs into an `emptyDir`?
- Can a sidecar read the main application's configuration?
- Can merged output files contain secrets while sitting on a shared volume?
- Are service account tokens mounted into containers that do not need API access?

Do not merge confidential and non-confidential data into a single file if doing so forces multiple containers to read both. Separate mounts by container and path, supplying only required data sources.

## 14. ConfigMap updates and rollout behavior

When a ConfigMap changes, how workloads receive new values depends on the consumption method:

| Consumption method | Behavior when ConfigMap changes |
|---|---|
| Environment variables | Not automatically updated in running containers; requires new container/Pod |
| `command`/`args` | Values resolved at Pod creation; requires rollout to take effect |
| ConfigMap volume | Kubelet updates contents after a propagation delay via sync/cache |
| Volume mount via `subPath` | Does not receive automatic ConfigMap updates |
| App reads file once at startup | File may update, but app continues using old values |
| App watches file and reloads | Can apply changes after volume updates and app handles reload cleanly |

Updating a ConfigMap does not automatically trigger a Deployment rollout. If the application uses environment variables or reads files only at startup, trigger a rollout. A common pattern adds a hash/checksum of ConfigMap contents into Pod template annotations so configuration changes create a new ReplicaSet.

Do not assume all Pods switch configuration simultaneously. During a rollout, old and new Pods can coexist; ensure both versions remain compatible with backends and schemas across the transition.

## 15. Immutable ConfigMaps and versioned configuration

ConfigMaps support `immutable: true`. When set to immutable, the object's data cannot be modified; changing contents requires creating a new object and updating workload references. This reduces unintended modifications and provides immutability across the deployment lifecycle.

Example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-api-config-v3
  namespace: production
immutable: true
data:
  LOG_LEVEL: "info"
  FEATURE_NEW_CHECKOUT: "false"
```

Practices:

- Use versioned names or content hashes to distinguish configuration revisions.
- Set `immutable` when the deployment model allows.
- Update the Pod template to reference the new ConfigMap version.
- Retain old versions for the approved rollback window.
- Delete old versions after confirming no workloads reference them.
- Do not repeatedly delete and recreate a fixed-name object if versioned names can be used.

Immutability does not stop someone with permissions from deleting the object, creating another object, or editing the Deployment to point to a different configuration. RBAC and admission policies remain essential.

## 16. ConfigMap update races and consistency

If multiple Pods share a mutable ConfigMap, Pods may observe new values at different times. Applications may read files mid-update or reload multiple keys out of sync with business logic.

Risks:

- Part of the new configuration takes effect while the rest remains old.
- Pods within the same Deployment process requests with different config versions.
- Backend or schema has changed while some Pods still use old configuration.
- Controllers update objects multiple times in quick succession.
- Application reloads are non-atomic or retain stale in-memory state.

Controls:

- Prefer immutable ConfigMaps and versioned rollouts for critical changes.
- Group keys requiring consistency into one versioned file/config.
- Applications validate the entire config before reloading.
- Use atomic reloads or controlled restarts.
- Log config version/hash in logs and metrics without logging full values.
- Perform rollouts with readiness checks and rollback capability.
- Avoid updating multiple coupled objects without transaction or orchestration.

## 17. ConfigMaps and commands, shells, templates

Some images use entrypoint scripts that read environment variables or config files to assemble commands. If scripts interpret values as shell code, ConfigMap contents become an injection vector.

Risky design example:

```sh
# Do not interpret untrusted configuration data as shell code.
eval "$APP_EXTRA_OPTIONS"
```

Prefer passing parameters via arrays or structured APIs, validate values against an allowlist, and never call `eval`. Never concatenate configuration strings into shell commands, SQL, template engines, or expression languages without proper parsers/encoders.

For Nginx, Envoy, application server, or agent config files, check whether configuration can define routes, listeners, upstreams, plugins, or extension commands. Manage ConfigMaps like code: review diffs, validate with official parsers, test in staging, and approve before production.

## 18. ConfigMaps and network/security policies

Certain configuration keys can directly affect the network attack surface:

- Upstream hosts/ports and service discovery.
- Proxy URLs, egress destinations, or webhook targets.
- CORS allowed origins and redirect URIs.
- TLS modes, certificate paths, CA bundles, and hostname validation.
- Bind addresses, listener ports, and debug interfaces.
- DNS resolvers and proxy bypass lists.
- Authentication modes or access-control feature flags.

Review these keys like network/security policy changes. Use hostname/IP allowlists as required, enforce TLS verification, avoid unintended wildcards, and check whether changes could cause workloads to send data to external endpoints.

Never allow a ConfigMap to disable certificate checks, open debug/admin endpoints, or weaken authentication without an approved, time-bound exception.

## 19. GitOps, Helm, Kustomize, and configuration sources

ConfigMaps are commonly generated from manifests, Helm charts, Kustomize generators, GitOps controllers, or CI/CD pipelines. Protecting configuration sources and rendering pipelines is therefore just as important as protecting objects in the cluster.

Review:

- Does the repository have owners, branch protection, reviews, and audits?
- Who can merge or tag production configuration releases?
- In which namespaces can pipeline identities edit ConfigMaps?
- Do Helm values or Kustomize overlays contain sensitive data?
- Can templates accidentally render secrets into ConfigMaps or logs?
- Are rendered manifests inspected rather than checking only source templates?
- Does the GitOps controller hold excessive cluster-wide permissions?
- Is drift between Git and runtime detected and resolved?
- Can rollbacks identify the exact previous config version?

Never commit secrets to Git just because the repository is private. Git history, artifacts, pull requests, and build logs can persist for a long time or be accessible to many users. Use a secret manager and controlled integration for confidential data.

## 20. Admission policies and validation

Admission controllers can inspect ConfigMaps and workloads before persistence in the API server. This is an effective place to enforce baselines and block dangerous configurations upfront.

Policies can check:

- Required namespace and owner/environment labels.
- ConfigMap naming and prefix conventions.
- Disallowing key names suggesting credentials or secrets if required by organizational policy.
- Object size and count limits.
- Preventing workloads from referencing ConfigMaps outside the namespace/team allowlist where appropriate.
- Disallowing containers from running arbitrary commands/entrypoints sourced from ConfigMaps in sensitive workloads.
- Requiring approved image registries, `securityContext`, and egress policies for workloads reading sensitive configs.
- Enforcing immutability, versioning, and checksum annotations.

Key-name policies are only a supporting check; regexes or keywords cannot catch every secret. Combine with secret scanning and data classification in pipelines. Test admission policies to avoid blocking legitimate rollouts or leaving bypasses through other controllers.

## 21. Encryption at rest, etcd, and backups

ConfigMaps are stored in Kubernetes API storage, usually etcd managed by the control plane. ConfigMap contents have no inherent confidentiality. If the cluster enables encryption at rest for relevant resources, stored data can be protected at the storage layer; scope and configuration depend on cluster/provider.

Review:

- Is encryption at rest for API data/etcd enabled per baseline?
- Does encryption configuration cover required resource types?
- Are KMS keys and decrypt permissions restricted and audited?
- Where are etcd/cluster state backups stored, are they encrypted, and who can download them?
- Are snapshots or backups copied to other accounts/projects/regions?
- Do restore procedures preserve appropriate policies and permissions?
- What configuration data can node/control-plane privileges access?

Encryption at rest does not replace RBAC. Anyone authorized to read a ConfigMap via the API still receives decrypted contents. Never store secrets in ConfigMaps assuming etcd encryption turns them into Secrets.

## 22. Service accounts, kubelet, and node-level access

Kubelet is responsible for delivering ConfigMaps to Pods per the Pod specification. Node compromise or node administrative access can expose data mounted for workloads on that node.

Points to consider:

- Which nodes do Pods run on and what configuration data is mounted?
- Can node admins, SSH access, or debug agents read volume/runtime data?
- Are kubelet credentials and API permissions protected?
- Does the workload need a service account token to call the Kubernetes API?
- Can `automountServiceAccountToken` be disabled for Pods not needing tokens?
- Does the service account have unnecessary `RoleBinding`s reading ConfigMaps?
- Can ephemeral containers or `pods/exec` read configuration files?
- Can node logs, diagnostic bundles, and crash dumps contain configs?

Do not grant API read permissions on ConfigMaps to applications just to fetch already mounted configuration. If an application needs to watch ConfigMaps via API to reload, create a scoped service account and Role limited to the exact namespace/object, and verify how the client handles `watch`/`list` under policy.

## 23. ConfigMaps in sidecars, operators, and controllers

Sidecars or operators can read ConfigMaps to drive proxies, agents, service meshes, logging, or certificate reloads. A controller with read permissions across many namespaces can become a centralized access point to many configurations.

Review:

- Which controller creates/modifies the ConfigMap and what is the desired-state source?
- Does the controller's service account have cluster-wide `list`/`watch` permissions?
- Does the sidecar genuinely need every key in the object?
- By which mechanism are ConfigMaps synced across namespaces or clusters?
- Does the controller authenticate sources and handle conflicts?
- Are operator changes audited and tied to an owner?
- If the controller is compromised, what scope of ConfigMaps can be read/modified?

Isolate controllers by domain or namespace where appropriate. Avoid granting broad `ClusterRole`s to a controller merely for deployment convenience; if broad access is necessary, document justification, reduce capabilities, and monitor.

## 24. Logging, auditing, and monitoring

ConfigMaps hold configuration that can disclose topology, endpoints, feature flags, and operational details. Logging changes is valuable, but avoid logging full values if data exposure is a risk.

Events to monitor:

- ConfigMap `create`, `update`, `patch`, and `delete`.
- Principal, user agent, source identity, and namespace.
- Resource name, labels, annotations, timestamp, and request ID.
- Workload rollouts or restarts following changes.
- Which controller/CI identity created the ConfigMap.
- RBAC `Role`/`RoleBinding` changes related to ConfigMaps.
- New Pods/Deployments referencing sensitive ConfigMaps.
- Service accounts granted broader `get`, `list`, or `watch`.
- ConfigMaps deleted while workloads still reference them.
- GitOps drift or objects modified outside the source of truth.

Do not log secrets or full object contents by default. Use audit policies that capture necessary metadata and restrict log read access. For high-risk keys, store checksums/versions and references to diffs in controlled repositories rather than broadcasting values in alerts.

Alerts should focus on anomalous changes: production ConfigMaps modified by unfamiliar identities, keys controlling endpoints/TLS/auth changing, objects created by non-owners, or new Pods mounting sensitive ConfigMaps.

## 25. Designing an inventory for ConfigMaps

Inventory must describe both the object and how workloads consume it. Listing ConfigMap names alone does not show who can read them, where values are used, or what impact changes could cause.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Identification | ConfigMap name, namespace, cluster ID | Identify the object |
| Ownership | Business owner, application owner, platform owner | Assign accountability |
| Context | Environment, application, data classification | Determine criticality |
| Content | Key names, value types, size, `binaryData` presence | Classify configuration |
| Sensitivity | Secret scan result, sensitive-key review | Detect misplaced data |
| Consumers | Pod, Deployment, StatefulSet, Job, CronJob, sidecar | Identify dependent workloads |
| Consumption | `env`, `envFrom`, `args`, `volume`, projected volume | Identify delivery paths |
| Access | RBAC `get`/`list`/`watch`/`create`/`update`/`patch`/`delete` | Identify accessing principals |
| Source | Git repo, Helm/Kustomize, controller, manual | Trace change origins |
| Lifecycle | `immutable`, version/hash, created/updated, expiry | Manage updates and cleanup |
| Policy | Admission result, namespace policy, egress impact | Record controls |
| Evidence | Audit reference, test date, `observed_at` | Traceability and freshness |

Record example:

```yaml
configmap_id: orders-api-config-v3
cluster: production-cluster
namespace: production
application: orders-api
owner: commerce-platform
classification: internal_configuration
content:
  keys:
    - LOG_LEVEL
    - UPSTREAM_HOST
    - FEATURE_NEW_CHECKOUT
  secret_scan: passed
  contains_credentials: false
consumers:
  - workload: orders-api
    kind: Deployment
    method: env_and_volume
access:
  reader: orders-api-config-reader
  writers:
    - production-config-gitops
source:
  type: gitops
  repository_ref: approved-config-repository
lifecycle:
  immutable: true
  version: v3
  rollout_hash: tracked
review:
  date: recorded-in-evidence
  audit_reference: recorded-in-evidence
```

Values are illustrative only. Never copy sensitive configuration contents or credentials into inventory. Store key names, classification, and references to appropriately access-controlled sources.

## 26. Scoped ConfigMap testing

Testing must define cluster, namespace, ConfigMap, workload, principals, and permitted actions. Never read or export configurations from out-of-scope namespaces/applications.

The plan should record:

- Cluster ID, namespace, and environment.
- ConfigMap name/version and owner.
- Workload consumers and mount methods.
- Test users/service accounts and RBAC permissions.
- Keys permitted for observation; excluded sensitive keys.
- Scope across control plane, data plane, or GitOps pipeline.
- Limits on `create`/`update`/`delete` and rollout actions.
- Stop conditions, contacts, and rollback methods.
- Audit references, config hashes, and evidence storage.

Safe verification steps:

1. Reconcile ConfigMap inventory against runtime objects and GitOps sources.
2. Verify namespace, owner, labels, and classification.
3. Check contents for misplaced credentials or sensitive data; use only approved scanners.
4. Verify `Role`/`RoleBinding` for `get`, `list`, `watch`, `create`, `update`, `patch`, and `delete`.
5. Check Pod/Deployment/Job creation rights and indirect ConfigMap mount paths.
6. Verify workloads receive only needed keys via `env` or `volume`.
7. Inspect mount paths, modes, `subPath`, and which containers can read files.
8. Verify update behavior: `env`, `volume`, reloads, and rollouts.
9. Test immutability/versioning and rollback in staging.
10. Reconcile audit logs against GitOps/CI identities.
11. Check admission policies and drift detection.
12. After remediation, re-test and update inventory.

Do not modify production ConfigMaps or delete objects in active use during routine tests. Use test namespaces, synthetic values, and disposable workloads; if testing updates/rollouts, obtain owner approval and have a rollback plan.

## 27. Remediation and response to unauthorized ConfigMap changes

When a ConfigMap is found altered, unexpectedly read, or holding credentials, determine scope from configuration source to every workload consumer.

Handling procedure:

1. Identify cluster, namespace, ConfigMap, resource version, timestamp, and acting principal.
2. Preserve audit events, Git commits, pipeline runs, and controller logs.
3. Identify consuming Pods/Deployments/Jobs/sidecars and when they received the configuration.
4. Compare the runtime object against desired state and approved versions.
5. If configuration could divert traffic or disable controls, execute rollback/containment under the emergency change procedure.
6. Revoke permissions or tokens of suspected principals/controllers.
7. If credentials are found in a ConfigMap, treat them as exposed: migrate to a secret manager, rotate/revoke, and purge accessible copies.
8. Inspect logs, egress, DNS, proxies, and applications for behavior triggered by the altered configuration.
9. Create a new ConfigMap version or restore the verified version; roll out workloads and verify behavior.
10. Update RBAC, admission policies, inventory, and alerts to prevent recurrence.

Do not fix only the in-cluster object if Git or a controller still holds the wrong value; reconciliation may overwrite it. Address the desired-state source, pipeline identities, and any copies in other namespaces.

## 28. Risk prioritization and management metrics

Prioritize based on read/write reachability, individual key impact, number of consuming workloads, and privileges of principals able to alter configuration.

| Factor | Evaluation question |
|---|---|
| Sensitivity | Does the ConfigMap contain credentials or sensitive data? |
| Exposure | Who has `get`, `list`, `watch`, or workload creation rights in the namespace? |
| Integrity | Who has `create`, `update`, `patch`, or GitOps source edit rights? |
| Consumer scope | How many Pods/services depend on the object? |
| Behavior impact | Do keys control endpoints, TLS, auth, proxies, commands, or features? |
| Delivery | Is configuration delivered via `env`, `volume`, projected volume, sidecar, or controller? |
| Update semantics | Do changes auto-reload, require restarts, or risk mixed versions? |
| Supply chain | Are Git, CI/CD, Helm, Kustomize, and controllers protected? |
| Runtime access | Can nodes, kubelet, `exec`, and debug principals read the files? |
| Confidence | Have runtime objects and consumers been reconciled against desired state? |

Cases typically needing high priority:

- ConfigMap contains passwords, tokens, private keys, or connection strings with credentials.
- Production ConfigMap can be edited by many principals outside the owner.
- Service account holds unnecessary namespace- or cluster-wide `list`/`watch` on ConfigMaps.
- Principals can create arbitrary workloads in namespaces holding sensitive configuration.
- ConfigMap controls upstreams, TLS verification, auth modes, or startup commands.
- GitOps/CI identity has cluster-wide privileges while secrets sit in the repository.
- A mutable ConfigMap is shared by multiple critical workloads without clear rollout/rollback.
- Audit logs fail to capture changes or cannot identify the modifier.

Trackable metrics:

| Metric | Meaning |
|---|---|
| Percentage of ConfigMaps with owner, namespace, and consumer inventory | Measures asset coverage |
| Percentage of ConfigMaps passing secret scanning | Detects misplaced sensitive data |
| Count of principals with broad `list`/`watch` rights | Measures API exposure |
| Count of workloads able to create Pods in sensitive namespaces | Tracks indirect access paths |
| Percentage of production ConfigMaps immutable/versioned | Measures change control |
| Percentage of objects managed via reviewed sources | Measures supply-chain governance |
| Count of runtime changes mismatched with desired state | Detects drift |
| Percentage of ConfigMaps with audit coverage | Measures traceability |
| Count of ConfigMaps containing secrets or sensitive keys | Tracks misconfiguration |
| Time to rollback/rotate after unauthorized changes | Measures response effectiveness |

Each metric needs a clear scope, denominator, data source, and cadence. Do not measure security solely by the number of immutable ConfigMaps; examine write permissions, workload creation rights, and consumer impact.

## 29. Practical example: production API upstream configuration

An `orders-api` Deployment reads `UPSTREAM_HOST`, `LOG_LEVEL`, and `FEATURE_NEW_CHECKOUT` from a ConfigMap. The object is managed via GitOps. During review, the team finds that a developer can directly patch production ConfigMaps, a helper tool's service account has `list` across all ConfigMaps in the namespace, and the Pod mounts the entire object despite needing only two keys.

| Observation | Risk | Remediation direction |
|---|---|---|
| Developer has direct patch rights | Alter endpoints or features bypassing review | Move write rights to GitOps identity; developers read-only as needed |
| Service account has namespace-wide `list` | Can read configurations of other applications | Narrow Role and remove `list` if unneeded |
| Pod receives entire ConfigMap | Exposes extra unneeded keys | Use `configMapKeyRef` or `items` for specific keys |
| Mutable ConfigMap without rollout hash | Pods may run inconsistent config versions | Use immutable/versioned names and checksum rollouts |
| Audits not tied to Git commit | Hard to trace origin of change | Correlate audit events with pipeline identity and commit |

The team creates a new ConfigMap version with `immutable: true`, restricts mounted keys, updates the Pod template with a checksum, narrows the Role, and removes direct patch permissions. CI runs schema checks and secret scanning; the GitOps controller applies reviewed changes. Staging tests confirm the rollout creates new Pods, rollback to the prior version works, and audit events trace back to the commit.

This example demonstrates that a ConfigMap without passwords can still carry high impact if it controls upstreams or feature behavior. Protecting confidentiality, integrity, and configuration provisioning sources is essential.

## 30. Common mistakes

- **Using ConfigMaps for secrets because of base64 or private repositories:** data can still be read via API, Pods, or backups.
- **Restricting only `get`:** overlooks `list`, `watch`, workload creation rights, and node access.
- **Letting every workload read the whole namespace:** widens configuration exposure.
- **Assuming a Pod referencing a ConfigMap needs RBAC `get`:** kubelet supplies the object; grant API permissions only when the app actually calls the API.
- **Using `envFrom` for everything:** injects unneeded keys into container environments.
- **Believing ConfigMap updates automatically restart apps:** environment variables do not update automatically and apps may not reload files.
- **Using `subPath` and expecting automatic file updates:** this mount style does not receive automatic updates.
- **Sharing ConfigMaps across multiple applications:** one change can affect unknown consumers.
- **Treating namespaces as absolute boundaries:** Pod creation, `cluster-admin`, and node access can bypass assumptions.
- **Passing values into shells with `eval`:** turns configuration into executable code.
- **Managing via console outside GitOps:** causes drift and breaks traceability.
- **Auditing only API objects without inventorying consumers:** cannot tell which Pods received altered configuration.
- **Not versioning or supporting rollback:** slows recovery of good configurations after incidents.
- **Assuming `immutable` prevents all changes:** objects can still be deleted or workloads pointed to different objects.

## 31. ConfigMap management checklist

- [ ] Inventoried ConfigMaps by cluster, namespace, owner, and workload consumers.
- [ ] Contents include only non-secret configuration; credentials moved to Secrets/secret managers.
- [ ] `data` and `binaryData` used appropriately; base64 not treated as encryption.
- [ ] Object sizes and ConfigMap counts appropriately bounded.
- [ ] Each workload receives only needed keys via `env`, `args`, or `volume`.
- [ ] Volume mounts have proper paths, modes, and container scope; no unnecessary writable mounts.
- [ ] RBAC for `get`/`list`/`watch`/`create`/`update`/`patch`/`delete` scoped by namespace and resource.
- [ ] Pod/Deployment/Job creation, `exec`, and ephemeral container permissions accounted for as indirect access paths.
- [ ] Service accounts lack API ConfigMap read rights unless needed.
- [ ] Namespaces and network policies reflect trust boundaries.
- [ ] ConfigMaps controlling endpoints, TLS, auth, proxies, or commands have validation/allowlists.
- [ ] ConfigMaps are never interpreted as shell code, template code, or SQL.
- [ ] Update semantics for `env`, `volume`, and `subPath` understood and tested.
- [ ] Critical production configs use immutable/versioned rollouts where appropriate.
- [ ] GitOps/CI/CD sources have branch protection, reviews, least privilege, and audits.
- [ ] Admission policies validate metadata, workloads, and critical configurations.
- [ ] etcd/backups have encryption at rest and appropriate access controls.
- [ ] Nodes/kubelet, debugging, and logs do not expose configurations unnecessarily.
- [ ] Audits record who created/modified/deleted objects and which workloads are affected.
- [ ] Rollback, credential rotation, and config poisoning response procedures exist.
- [ ] Inventory includes evidence, review dates, exceptions, and lifecycle status.

ConfigMaps are a convenient configuration delivery mechanism, yet also a control path over workload behavior. When contents are properly classified, read/write and Pod creation rights are restricted, GitOps sources are protected, updates are versioned, and consumers are inventoried, organizations reduce the risk of configuration leaks, config poisoning, and unauthorized changes in Kubernetes.
