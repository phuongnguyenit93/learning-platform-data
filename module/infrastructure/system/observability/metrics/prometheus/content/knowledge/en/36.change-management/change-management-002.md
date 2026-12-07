# Separating Environment Values and Secrets from Shared Configuration

## Lesson Objectives and Scope

When using the **same Prometheus configuration set** for development, staging, and production, metric collection logic, recording/alerting rules, relabeling, and naming contracts should be reused. However, each environment has distinct values: targets, cluster/region, Alertmanager/remote-write endpoints, resource limits, credentials, and TLS certificates. Copying `prometheus.yml` verbatim and editing it manually causes **configuration drift**; committing tokens/passwords into shared Git expands the risk of exposing production privileges.

This lesson belongs to the **Change Management** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module: operating Prometheus from time series, scraping, discovery/relabeling, and PromQL to recording/alerting rules, TSDB, Grafana, performance, and cardinality. The topic focuses on **separating environment values and secrets from shared content**, with practical examples and runtime verification.

After completing this lesson, you will be able to:

1. Classify **shared configuration**, **environment-specific values**, **secret values**, and sensitive metadata.
2. Design the flow `source template → environment overlay → secret references → rendered config → runtime`, knowing who owns each value.
3. Explain why **Prometheus does not automatically expand arbitrary `${ENV_VAR}` in YAML**; rendering must happen via Helm/Kustomize/config management before Prometheus loads it.
4. Use `authorization.credentials_file`, `basic_auth.password_file`, `oauth2.client_secret_file`, and `tls_config.key_file` instead of hardcoding credentials.
5. Distinguish `ConfigMap`, `Secret`, and external secret stores, and recognize that base64 **is not encryption**.
6. Organize target discovery, `external_labels`, remote write, and rules per environment while preserving unified metric contracts.
7. Configure Prometheus Operator `ServiceMonitor`/`PodMonitor` using Secret references rather than letting Monitors read arbitrary secret files.
8. Understand ConfigMap/Secret updates via mounted volumes, env vars, `subPath`, and reload/restart mechanics.
9. Keep secrets out of rendered manifests, CI logs/artifacts, Helm values/history, Git history, and dashboards.
10. Structure CI validation, canary rollouts, secret rotation, auditing, and rollback across clusters/HA replicas.
11. Diagnose 401/403 scrape errors, TLS errors, remote write wrong-tenant issues, missing targets, and label drift post-deployment.
12. Complete the lab and apply the production checklist.

**Principle:** Secrets do not stay inside the trust boundary just because they are absent from the source file. Verify the entire chain **Git → rendered artifact → runtime file/Secret → HTTP request/remote storage**.

## 1. Three Data Layers: Shared, Environment, and Secrets

### 1.1. Shared — Common Logic

- Scrape job definitions and measurement intent.
- PromQL, recording/alerting rules, and rule unit tests.
- Metric names, types, labels, and unit contracts.
- Relabeling that preserves series/target identity; naming conventions and cardinality policies.
- Config structure and stable secret file **references**.
- Validation/deployment workflows, alert ownership, and runbooks.

An expression like `sum by(service)(rate(http_requests_total[5m]))` can be shared if all environments emit the same metric contract. It should never contain prod hostnames or bearer tokens.

### 1.2. Environment — Values Varying by Environment

- `environment`, `cluster`, `region`, `replica`, `external_labels`.
- Exporter Service DNS, ports, namespace selectors, scrape intervals.
- `remote_write.url`, tenant ID/header routing per backend.
- Alertmanager addresses, routing labels, `external_url`.
- Retention/resource requests/PVC class/replicas.
- Feature flags, trusted CA path, endpoint locations.

**Not being a password** does not mean it can be public: network topology, cluster identifiers, tenant IDs, or backend URLs can be operationally sensitive.

### 1.3. Secret — Data Requiring Dedicated Access Control

- Bearer tokens, API keys, HTTP Basic Auth passwords.
- OAuth client secrets, cloud discovery credentials, kubeconfig/ServiceAccount tokens.
- TLS private keys, webhook signing secrets, remote write credentials.
- URLs with embedded credentials, any authentication header containing a secret.
- Encrypted secrets (ciphertext still requires key-access and metadata management).

Do not place secret values in shared `prometheus.yml`, public Helm `values.yaml`, ConfigMaps, metric labels, Grafana dashboards, alert annotations, or GitOps logs.

### 1.4. Classification and Risk Matrix

| Field | Appropriate Layer | If Placed Incorrectly |
|---|---|---|
| HTTP error ratio rule | Shared | Environments drift and alerts change meaning |
| `external_labels.cluster` | Environment | Mixes time series across clusters |
| `remote_write.url` | Environment (restrict read access as needed) | Sends data to wrong tenant/region |
| `authorization.credentials_file` | Shared reference / runtime path | Replacing with inline token exposes secret |
| Token file content | Secret manager/mount | Leaks via Git/rendered manifest |
| `retention.time`/PVC size | Environment capacity policy | Prod loses data or dev fills disk |
| `job`/metric names | Shared contract | Dashboards/rules diverge |
| Public CA cert | Trust material, policy-managed | Wrong trust chain causes TLS failures |
| Client TLS private key | Secret | Enables workload impersonation |
| `replica` label | Per-replica environment identity | HA dedup mismerges series |
| `sample_limit` | Shared policy + environment capacity | OOM or targets `up=0` |

### 1.5. Recommended Architecture

~~~mermaid
flowchart LR
  G["Git: shared config/rules"] --> R["Render + validate"]
  E["Environment values<br/>no secrets"] --> R
  R --> A["Rendered config<br/>references only"]
  A --> D["CD/GitOps approval"]
  S["Secret manager + RBAC"] --> M["Runtime secret projection"]
  D --> P["Prometheus loaded config"]
  M --> P
  P --> Q["Scrape/TSDB/remote write"]
  Q --> V["Canary + runtime audit"]
~~~

If the generated artifact **contains plaintext secrets**, CI caches, container images, Helm release history, backups, and logs must all be treated as secret-bearing stores. Good design renders **references** and delivers actual secret values only into the required runtime.

### 1.6. Shared Does Not Mean All Environments Are Identical

Staging may have fewer replicas, lower sample limits, and no prod paging; production has more targets, longer retention, and isolated credentials. What must be identical is the schema/contract and change-control process. Overrides are normal when backed by an owner, approval, tests, and provenance.

## 2. Prometheus Reads Static YAML, Not a Template Engine

### 2.1. No General `${ENV_VAR}` Interpolation

Prometheus reads YAML via the startup flag:

~~~bash
prometheus --config.file=/etc/prometheus/prometheus.yml
~~~

For example:

~~~yaml
global:
  external_labels:
    environment: "${DEPLOY_ENV}"
~~~

does not automatically turn into `production` just because the process has `DEPLOY_ENV=production` in its environment. Prometheus **does not provide general template interpolation** for all config fields. A few fields, such as the HTTP client's `proxy_from_environment`, have specific environment-variable semantics, not a general exception that expands every YAML string.

### 2.2. Render Before Loading

Options:

- Helm templates using `.Values` and per-environment values files.
- Kustomize bases/overlays and generators.
- GitOps controller/CD rendering + deploying from a protected repository.
- Host/VM configuration management (Ansible, template generation).
- Custom renderers like `envsubst` with an allowlist, required-field validation, and tests.

Be careful with `envsubst` on files containing `$` for Prometheus relabel replacements or query strings. If a variable is missing and renders to an empty string, YAML may remain **syntactically valid while pointing to the wrong target or environment**. Always fail closed when required values are missing.

### 2.3. Three Versions of a Configuration

~~~text
Git source template
  + environment overlay
  → rendered YAML/CRD
  → synced/mounted file
  → Prometheus loaded configuration
  → observed targets/rules/remote traffic
~~~

A merged PR does not prove the Pod has the new config; an updated ConfigMap does not prove the process reloaded. Reconcile artifact revision, runtime loaded config, flags, and scrape results.

### 2.4. Reloading Does Not Happen Automatically in Every Deployment

Prometheus supports reloading config/rule files via **SIGHUP**, or private `POST/PUT /-/reload` when `--web.enable-lifecycle` is enabled; some versions support `--config.auto-reload`. Changing startup flags usually requires a process restart.

`--web.config.file` for **Prometheus web UI/API** TLS/Basic Auth follows a different update path: the docs state web configuration is read on every HTTP request. Do not treat all secret rotations identically or assume one reload takes effect everywhere.

### 2.5. File Paths Are a Runtime Contract

~~~yaml
authorization:
  credentials_file: /etc/prometheus/secrets/exporter-token
~~~

The path can be shared across dev/staging/prod, while **different file contents** are mounted from tightly scoped Secrets at runtime. If mount paths differ, render only the **path** from environment values—never put the token into YAML.

### 2.6. The Loaded Config API Can Be Sensitive

`/api/v1/status/config` returns the loaded YAML for verifying changes; `/api/v1/status/flags` shows flags. Some secret fields may be redacted, yet URLs/paths/target topology remain sensitive. Restrict access, avoid pasting full output into public tickets, and do not assume perfect redaction.

## 3. Shared Pattern and Environment Overlays

### 3.1. Reference Repository Layout

~~~text
monitoring/
  base/
    prometheus.yaml.template
    rules/
      recording.yml
      alerts.yml
  environments/
    dev.values.yaml
    staging.values.yaml
    prod.values.yaml
  policy/
    render-contract.json
    endpoint-allowlist.yml
  tests/
    rule-tests.yml
~~~

This is a **design pattern**, not a mandate to create these exact files. Real secrets do not live in the repo; if encrypted GitOps manifests are used, enforce key policies and ensure plaintext never enters Git history.

### 3.2. An Environment Values Set Without Tokens

~~~yaml
environment: staging
cluster: obs-stg-01
region: ap-southeast-1
scrape_interval: 30s
scrape_timeout: 10s
checkout_exporter: checkout-exporter.staging.svc:9102
remote_write_url: https://metrics-staging.example.invalid/api/v1/write
tenant_id: staging-observability
~~~

`example.invalid` and DNS/service names are examples. `tenant_id` can be sensitive metadata; configure tenant-specific HTTP headers only as documented by the real backend.

### 3.3. Rendered Artifact Has Real Values but No Secrets

~~~yaml
global:
  scrape_interval: 30s
  external_labels:
    environment: staging
    cluster: obs-stg-01
    region: ap-southeast-1

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: checkout-api
    scrape_timeout: 10s
    static_configs:
      - targets:
          - checkout-exporter.staging.svc:9102
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/checkout-token

remote_write:
  - url: https://metrics-staging.example.invalid/api/v1/write
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
~~~

This config only works when the real secret files and targets exist. A file reference **is not an encryption mechanism**: protection comes from the Secret provider, volume permissions, and token scope.

### 3.4. `external_labels` Are a Critical Identity

A staging Prometheus accidentally using `environment: production` can:

- Send metrics into remote storage with prod labels.
- Corrupt Alertmanager routing/dedup.
- Cause Grafana global selectors to merge or drop data.
- Trigger wrong remote-write retention/tenant policies.

With HA replicas, `replica` must distinguish each collector per the backend dedup contract; `cluster` must be identical within an HA group and distinct across clusters. Test label identity before rollout.

**Do not assume external labels appear on all local PromQL series.** They are attached on external communication paths such as remote write/alerts when applicable, not automatically on every local TSDB series.

### 3.5. Recording/Alerting Rules Should Keep a Shared Contract

Example:

~~~yaml
groups:
  - name: checkout-throughput
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))
~~~

This is reusable when metric names/labels align. However, a multi-cluster backend query may require `sum by (job,cluster,environment)` instead of `sum by(job)`. Test against the actual data source and avoid hardcoding `cluster="prod"` into a rule pack shared with staging.

### 3.6. Never Copy Production Verbatim to Staging

A direct copy can carry prod remote URLs, prod external labels, prod credentials, prod alert pagers, overly broad namespace selectors, and capacity-mismatched sample/retention limits. Consequences include leaked tokens, skewed SLOs, false pages, and wrong-tenant cost/data. Build staging artifacts from base + staging overrides, with tests asserting no cross-write/cross-alert.


## 4. Use File References Instead of Inline Secrets in Prometheus

### 4.1. Fields Supporting Secret Files

Per the Prometheus configuration reference, HTTP clients offer these choices:

| Purpose | Inline Field to Avoid in Shared Source | File Reference to Use |
|---|---|---|
| Bearer/Authorization | `authorization.credentials` | `authorization.credentials_file` |
| Basic Auth password | `basic_auth.password` | `basic_auth.password_file` |
| Basic Auth username (if sensitive) | `basic_auth.username` | `basic_auth.username_file` |
| OAuth2 client secret | `oauth2.client_secret` | `oauth2.client_secret_file` |
| TLS client private key | `tls_config.key` | `tls_config.key_file` |
| TLS client certificate | `tls_config.cert` | `tls_config.cert_file` |
| Trusted CA file | `tls_config.ca` | `tls_config.ca_file` |
| Custom HTTP header values (if supported) | `http_headers.*.secrets` | `http_headers.*.files` |

Corresponding inline/file pairs are typically **mutually exclusive** by schema. Do not set both `credentials` and `credentials_file` assuming the file takes precedence; validation may fail. Check your specific Prometheus version when adopting a field.

### 4.2. Bearer Token for Scraping an Exporter

~~~yaml
scrape_configs:
  - job_name: secure-exporter
    scheme: https
    static_configs:
      - targets: ["secure-exporter.internal:9443"]
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/exporter-token
    tls_config:
      ca_file: /etc/prometheus/tls/internal-ca.crt
~~~

The file path must be valid inside the **Prometheus process filesystem**, not on the laptop running Helm. The token file holds the credential in the format expected by `authorization`; Prometheus builds the `Authorization: Bearer ...` header. Do not allow untrusted tenants to freely alter target URLs when Prometheus attaches this credential.

### 4.3. HTTP Basic Auth Password File

~~~yaml
scrape_configs:
  - job_name: legacy-internal
    static_configs:
      - targets: ["legacy-exporter.internal:9102"]
    basic_auth:
      username: metrics-reader
      password_file: /etc/prometheus/secrets/legacy-password
~~~

Basic Auth over plaintext HTTP exposes credentials in transit; enforce appropriate TLS/identity/network policy. If the username is also sensitive, use `username_file` if supported by your version. Never pass passwords via Helm `--set`, Pod args, or debug logs.

### 4.4. OAuth2 Client Secret File

~~~yaml
scrape_configs:
  - job_name: oauth2-exporter
    scheme: https
    static_configs:
      - targets: ["oauth2-exporter.internal:9443"]
    oauth2:
      client_id: prometheus-staging-reader
      client_secret_file: /etc/prometheus/secrets/oauth2-client-secret
      token_url: https://identity.example.invalid/oauth2/token
      scopes: ["metrics.read"]
    tls_config:
      ca_file: /etc/prometheus/tls/internal-ca.crt
~~~

`token_url` is a controlled IdP endpoint; ensure staging uses staging identity and production uses production identity. Even with secrets in files, verify token audience/scopes and TLS hostname/certificate.

### 4.5. Keep TLS Private Keys Separate from CAs

~~~yaml
tls_config:
  ca_file: /etc/prometheus/tls/ca.crt
  cert_file: /etc/prometheus/tls/client.crt
  key_file: /etc/prometheus/secrets/client.key
  server_name: metrics.internal.example
~~~

`ca.crt` is trust material; `client.crt` generally does not need the same strict secrecy as `client.key` though it still needs integrity/expiry checks. The private key is a **strict secret**. Never set `insecure_skip_verify: true` in production to bypass CA rotation errors; fix the CA chain/SAN/cert and route properly.

### 4.6. Remote Write Is a Potential Data-Exfiltration Path

~~~yaml
remote_write:
  - url: https://metrics-prod.example.invalid/api/v1/write
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
~~~

Keep **scrape read credentials** separate from **remote-write credentials**. `remote_write.url` must be validated against an allowlist, match the right tenant/region, and contain no embedded userinfo or query-parameter tokens.

A config PR might change the URL without changing the token: that can still **send both tokens and metrics to an unauthorized destination**. Review URL, proxy settings, credential file scope, and egress policy together.

### 4.7. Alertmanager Also Needs Environment Partitioning

Example Prometheus configuration selecting Alertmanager:

~~~yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager.monitoring.svc:9093
~~~

The target name is environment-specific, even if rules/labels are shared. If a staging Prometheus sends alerts to production Alertmanager, false paging occurs even when every token is completely secure.

Alertmanager **has its own configuration** for receivers/notification endpoints, often containing webhook tokens, SMTP passwords, or chat credentials. Separating `prometheus.yml` secrets does not protect alerting pipeline secrets. Review Alertmanager config, secret references, and notification destinations as well.

### 4.8. `--web.config.file` Is an Independent Configuration

Prometheus web UI/API can use:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.config.file=/etc/prometheus/web.yml
~~~

A `web.yml` with TLS and a bcrypt password hash:

~~~yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/server.crt
  key_file: /etc/prometheus/secrets/server.key

basic_auth_users:
  ops: "<bcrypt-hash-from-approved-secret-source>"
~~~

The angle-bracket string is a **placeholder, not a valid bcrypt hash**—do not copy it to production. A bcrypt hash is a verifier whose integrity and read access must be protected; do not treat it as role-based authorization. Native Basic Auth on the web server **does not enforce per-path roles (query-only vs. lifecycle/admin)**. Use a proxy/AuthZ per route and block direct backend access if roles differ.

### 4.9. Having the Right Path Does Not Guarantee Reading the Secret

Common failures:

- File not mounted into Pod/VM, wrong path.
- Process runs under a UID/GID different from file owner, overly restrictive permissions/wrong group.
- Symlink updated, but application only reads content at startup or caches the client.
- Secret contains unexpected trailing newlines/formatting.
- Secret is empty or key name differs; Kubernetes projection lacks the file.
- Certificate does not match private key; CA rotation out of sync.
- Wrong token audience/scope, resulting in HTTP 401/403.
- Remote backend tenant mapping mismatches URL/credential.

**Do not fix this with `chmod 777`.** Design proper file ownership, read-only mounts, and identity, then test under the process's actual permissions.

## 5. Helm, Kustomize, and GitOps: Separating Config Without Turning CI into a Secret Vault

### 5.1. Helm Values Are Input Data, Not Cryptography

Example shared `values.yaml`:

~~~yaml
prometheus:
  scrapeInterval: 30s
  externalLabels:
    environment: dev
  remoteWrite:
    credentialsFile: /etc/prometheus/secrets/remote-write-token
~~~

`values-prod.yaml` can override environment/remote URL/retention while **containing no actual tokens**. Template:

~~~yaml
global:
  scrape_interval: {{ .Values.prometheus.scrapeInterval | quote }}
  external_labels:
    environment: {{ .Values.prometheus.externalLabels.environment | quote }}
~~~

This snippet is a **Helm template**, not directly loadable Prometheus YAML. Render it with Helm in CI/deploy before running Prometheus.

### 5.2. Validate the Rendered Artifact

Conceptual validation flow:

~~~bash
helm template obs ./chart -f values-staging.yaml \
  > rendered-staging.yaml
~~~

Then test manifest schema/Secret references/allowlists and extracted Prometheus config. Never print `helm template --debug` output containing secrets into logs. For Secrets generated inside Helm, **release state/history** may retain data even after removing passwords from chart sources; prefer rendering **Secret name references** and letting a separate controller create the Secret.

Commands here are lab/CI examples and were not executed in authoring this lesson.

### 5.3. `--set password=...` Is an Anti-Pattern

A command like:

~~~bash
# ANTI-PATTERN - DO NOT RUN
helm upgrade obs ./chart --set remoteWrite.password=ACTUAL_SECRET
~~~

can leak into terminal history, process arguments, CI logs, and Helm release state. Use a secret manager/CSI/External Secrets or a mechanism designed to avoid writing plaintext to rendered manifests and history.

Even if runners mask secrets in logs, do not treat masking as sufficient: values can be encoded, split, or printed unredacted in YAML/debug output.

### 5.4. Kustomize Base and Overlays

Design pattern:

~~~text
base:
  Prometheus / ServiceMonitor / PrometheusRule common structure
overlays/dev:
  namespace, replica limits, dev exporters/remote endpoints
overlays/staging:
  staging target selectors, tenant, Alertmanager
overlays/prod:
  prod target selectors, HA, retention, remote write
secret provider:
  per-environment Secret resources, no plaintext in Git
~~~

Kustomize generators/patches help consolidate source logic, **but do not solve secret management by themselves**. If `secretGenerator` reads a plaintext file inside the source tree and that file is committed, generating a Kubernetes Secret still leaks the credential. Use protected pipeline inputs or an encrypted secret workflow with key management.

### 5.5. External Secrets/CSI Are Only Part of the Trust Model

Architecture example:

~~~mermaid
flowchart TD
  Git["Git: Secret name/key reference"] --> CD["GitOps controller"]
  SM["External secret manager"] --> ESC["External Secrets/CSI provider"]
  CD --> K["Kubernetes manifests"]
  ESC --> S["Kubernetes Secret or CSI volume"]
  K --> P["Prometheus Pod"]
  S --> P
  P --> R["HTTPS scrape/remote write"]
~~~

Tools like External Secrets Operator or Secrets Store CSI Driver are **separate controllers**, not native capabilities of `prometheus.yml`. Manage external store read permissions, bound identities, Secret update semantics, and controller logs/audits.

### 5.6. Render Matrix and Deny Rules in CI

CI can render at least dev/staging/prod and verify:

- `external_labels.environment` matches the environment.
- Remote write URLs belong to the environment's allowlist.
- Job targets contain no production DNS in staging.
- No inline `credentials`/`password`/`client_secret` when policy requires file refs.
- No Ingress/Service broadly exposing Prometheus admin/lifecycle endpoints.
- Rules/PromQL expressions parse and naming contracts hold.
- Secret references satisfy schema while **CI does not need real secret values** to render.
- Artifact hash/tag is recorded in deployment metadata.
- Generated YAML contains **no** unrendered `${VAR}` expressions or empty strings in required fields.

### 5.7. Helm/Templates Do Not Mean Every Field Templates Safely

Careless templating might replace:

~~~yaml
relabel_configs:
  - target_label: cluster
    replacement: "${CLUSTER_NAME}"
~~~

with a cluster value from an untrusted source, altering series identity. With Helm `{{ }}`, escaping/quoting must be exact; values with special YAML characters must be quoted.

Avoid unrestricted `envsubst` across the entire config because `replacement: $1` in relabel rules and strings with `$` can be unintentionally rewritten. Use a variable allowlist, validate expected output, and diff rendered artifacts.

### 5.8. Shared Rules Do Not Mean Shared Alert Destinations

A staging alert may fire with `severity=page` yet must route to a **staging notification channel**, not the production pager. `environment`, `team`, tenant, and receiver configs require explicit mapping; changing an environment value is a **behavioral change** requiring review.

### 5.9. Do Not Commit Encrypted Secrets and Ignore Decryption Rights

SOPS/Sealed Secrets/encrypted GitOps manifests can help, but:

- Holders of the decryption key/cluster controller possess very high privilege.
- Metadata, paths/URLs, and Secret names may still be visible.
- Key rotation/revocation requires a runbook.
- Git history retains ciphertext; if a key leaks, past commits remain exposed.
- Decrypted secrets must never appear in logs/artifacts.
- Rollbacks must account for secret versions and credential expiry.

These tools manage **encryption and distribution**, not a reason to skip RBAC and auditing.

## 6. Kubernetes ConfigMap and Secret: Permission Scope and Lifecycle

### 6.1. ConfigMap for Regular Config, Secret for Sensitive Data

| Kubernetes Object | Should Contain | Should Not Contain |
|---|---|---|
| `ConfigMap` | Nonsecret config/rules, endpoints, label mappings | Plaintext tokens/private keys/passwords |
| `Secret` | Credentials, TLS keys, tokens (with RBAC/encryption) | Non-sensitive general config |
| Pod `env` | Nonsecret values, or SecretKeyRef only when unavoidable | Plaintext tokens hardcoded in Pod spec |
| Projected volume | Config/Secret files read by the exact process | All namespace secrets exposed to all sidecars |
| External secret store | Source secret values + versioning/audit | Does not replace access/tenant scope policies |

Kubernetes Secret `data` is base64-encoded in YAML; **base64 is not encryption**. Per Kubernetes docs, Secrets may be stored **unencrypted at rest in etcd** if encryption at rest is not enabled, and overly broad Pod creation or Secret read permissions can expose them. Use encryption at rest, RBAC, auditing, and a secrets manager/CSI where appropriate.

### 6.2. Do Not Commit Raw Secret Manifests Just Because `data` Is Base64

~~~yaml
# EXAMPLE NOT TO BE COMMITTED WITH REAL DATA
apiVersion: v1
kind: Secret
metadata:
  name: remote-write-auth
type: Opaque
data:
  token: <base64-encoded-real-token>
~~~

This is a cautionary example, **not a runnable manifest**. Using `stringData` is also unsafe in Git: it is plaintext before Kubernetes stores it. Keep secret values in an authorized system and only references in shared manifests.

### 6.3. Mounting a Secret into a Prometheus Pod

**Illustrative** Pod spec snippet (relevant fields only):

~~~yaml
spec:
  containers:
    - name: prometheus
      image: prom/prometheus:v3.0.0
      volumeMounts:
        - name: remote-write-secret
          mountPath: /etc/prometheus/secrets/remote-write
          readOnly: true
  volumes:
    - name: remote-write-secret
      secret:
        secretName: remote-write-auth
        items:
          - key: token
            path: token
~~~

Here the file exists at `/etc/prometheus/secrets/remote-write/token`, so config must point to **that exact path**, not `remote-write-token` from another example. This illustration is not a complete Pod/StatefulSet manifest, and `v3.0.0` is a sample version for readability; production should pin an approved image digest/version.

### 6.4. Secret Volume Update Does Not Mean Process Uses the New Value

Kubernetes updates Secret-mounted volumes via **eventually-consistent propagation**. Latency depends on kubelet sync/caching. Moreover, Prometheus HTTP clients may cache or reopen credential files depending on implementation: check actual Prometheus version/config reload behavior instead of claiming file edits always update tokens immediately.

Even once the file updates, the target/remote backend may return 401 if the old credential is revoked too soon. Use a rotation window/canary/observability.

### 6.5. `subPath` Does Not Receive Automatic Updates

A volume mount:

~~~yaml
volumeMounts:
  - name: remote-write-secret
    mountPath: /etc/prometheus/secrets/token
    subPath: token
    readOnly: true
~~~

does not receive Secret updates via automatic projection like a normal directory mount. A Pod rollout/restart may be needed to pick up the new value. The same applies to ConfigMap `subPath`. Avoid `subPath` when hot rotation is needed and architecture allows.

### 6.6. Env Vars Also Do Not Update Mid-Process Lifecycle

~~~yaml
env:
  - name: REMOTE_WRITE_TOKEN
    valueFrom:
      secretKeyRef:
        name: remote-write-auth
        key: token
~~~

Kubernetes injects env var values at container creation. Changing the Secret does not update env vars inside a running process; a rollout restart is normally needed. Furthermore, Prometheus **does not automatically use `REMOTE_WRITE_TOKEN` for `authorization.credentials`** without a custom renderer/wrapper.

Env vars can also leak through process introspection/debugging; ACL-protected file mounts are preferable for Prometheus credentials whenever `*_file` fields are supported.

### 6.7. Pod/ServiceAccount Ownership and Scopes

A team with `get secrets` in a namespace can read many credentials. Someone allowed to create/patch Pods can mount Secrets into another container unless blocked by policy. Therefore:

- Prometheus ServiceAccount needs only appropriate SD/Secret permissions, not `cluster-admin`.
- Operator/controller gets Secret-reference read access only as required for reconciliation; do not open the entire cluster.
- Restrict `pods/exec`, `pods/portforward`, and ephemeral containers.
- Do not mount the same secret into untrusted sidecars.
- Enforce PodSecurity/admission/network policies to prevent escalation.
- Secret managers log principal access and rotations.

### 6.8. ConfigMap Updates and Reloaders

ConfigMap directory mounts also update with eventual consistency. However, `prometheus.yml` is not reloaded merely because the volume changed unless `SIGHUP`, a lifecycle reloader, or properly configured auto-reload runs.

With Prometheus Operator, a config-reloader sidecar/controller typically updates generated configs. Check actual Pod args, reloader logs, and loaded config instead of assuming CR sync implies reload success.

### 6.9. Secret Missing Key vs. Wrong Token

| Condition | Observable Symptom |
|---|---|
| Kubernetes Secret missing | Pod Pending / CreateContainerConfigError / MountVolume error |
| Secret exists but lacks `token` key | Projected file absent / Pod fails to start depending on optional flags |
| File exists with wrong permissions | Prometheus reports file read/reload error |
| File readable but token wrong | Scrape/remote write HTTP 401/403 |
| Token valid but server CA wrong | TLS certificate/hostname validation failure |
| URL/tenant changed unintentionally | Wrong remote destination / authorization mismatch |
| Token rotated on `subPath` | Runtime still uses old value |
| ConfigMap updated but not reloaded | Loaded config remains old version |

Do not debug all of these by altering exporter metric formats. Isolate the exact layer: K8s projection → file → process → HTTP backend.

## 7. Prometheus Operator: Use Secret Selectors Instead of Arbitrary File Paths

### 7.1. Monitors Control Scrape Privileges

A `ServiceMonitor`/`PodMonitor` can specify URL paths, ports, relabeling, HTTP auth, and TLS. Someone authorized to edit a Monitor **need not** have edit access to `prometheus.yml` yet can still alter target/credential references in generated config.

Prometheus Operator API offers Secret references such as `authorization.credentials`, `basicAuth`, and `tlsConfig.keySecret` depending on CRD/version. Prefer them over `bearerTokenFile` pointing to an arbitrary file that might hold Prometheus's own Secret.

### 7.2. ServiceMonitor with Secret-Backed Authorization

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: secure-exporter
  namespace: monitoring
spec:
  selector:
    matchLabels:
      app: secure-exporter
  endpoints:
    - port: metrics
      path: /metrics
      scheme: https
      authorization:
        type: Bearer
        credentials:
          name: secure-exporter-token
          key: token
~~~

Illustrative manifest; the Service must have matching labels/port, namespace selector must match, Prometheus CR must select the Monitor, and the Secret must exist **in the namespace required by the CRD**. Verify the actual CRD version before applying. Do not commit placeholder Secrets containing real tokens in Git.

### 7.3. Arbitrary Credential File Paths from Untrusted Tenants Are a Risk

If a tenant creates a Monitor containing:

~~~yaml
bearerTokenFile: /var/run/secrets/kubernetes.io/serviceaccount/token
~~~

Prometheus could read its own ServiceAccount token and send it to a tenant-controlled target. The Operator API documents this risk and provides a guard:

~~~yaml
spec:
  arbitraryFSAccessThroughSMs:
    deny: true
~~~

This field belongs in the Prometheus CR per schema/version. **Test impact**, as the guard can block legacy Monitors relying on arbitrary file references. Migrate them to policy-compliant Secret references rather than disabling the guard just to "make the target UP."

### 7.4. Namespace Scoping of Secrets

Per the Operator API, certain `SecretKeySelector` fields require the Secret to reside in the **same namespace as the custom resource**. Do not assume a Monitor in `team-a` can reference a Secret in `monitoring` solely by name/key. Handle this safely through clear namespace ownership/reconciliation rather than copying prod tokens into every namespace.

### 7.5. Prometheus CR and Rendered Config Are Three Distinct Layers

~~~text
Git Helm values / ServiceMonitor YAML
   → Operator-selected CRDs
   → Operator generated scrape configuration + Secret projection
   → Prometheus runtime loaded config
   → HTTP scrape with credentials
~~~

If a Monitor changes yet targets do not update, check selectors, Operator status, generated config, and reload. If targets are UP yet return HTTP 401, check Secret projection/credential scope. Conclude root cause only with evidence from loaded config and responses.

### 7.6. Protecting Who Can Edit Prometheus/Monitor CRs

Enforce RBAC/admission policies:

- Who can create/edit `ServiceMonitor`/`PodMonitor`?
- Who can patch Prometheus CR selectors and `additionalScrapeConfigs` Secrets?
- Who can read/write credential Secrets?
- Who can modify `external_labels`/`remote_write` destinations?
- Who can edit Operator Helm charts/reloader flags?
- Can a tenant select arbitrary internal network exporter targets?
- Are allowed namespaces/ports and file references enforced?

`SecretKeySelector` alone does not enforce least privilege if a Monitor author can pick **any Secret readable by the Operator**. Protect selectors, namespaces, controller permissions, and network egress together.


## 8. Deploying on VMs/systemd: Secrets Must Still Be Separated Without Kubernetes Secrets

### 8.1. Same Principles, Different Distribution Mechanism

Prometheus on a VM typically receives config from Ansible, Puppet, cloud-init, or an artifact deployer. Even without ConfigMaps/Secrets, maintain:

~~~text
/etc/prometheus/prometheus.yml        rendered shared template, no tokens
/etc/prometheus/rules/*.yml           validated shared rules
/etc/prometheus/secrets/*             supplied by secret manager/controller
/etc/prometheus/tls/*                 CA/cert/key with appropriate ownership
/var/lib/prometheus                   writable TSDB, separate from config/secret volumes
~~~

This layout is illustrative; directory permissions/UIDs depend on OS packaging and security policy. Do not give web frontends or arbitrary developer users write access to Prometheus files.

### 8.2. Check File Permissions Against the Process User

Example permission plan:

| File Type | Prometheus Process | Config Deployer | Dashboard Viewer |
|---|---|---|---|
| `prometheus.yml` | Read | Controlled write | No OS write |
| Rules | Read | Controlled write | No OS write |
| Token/password file | Read required file only | Secret controller | No read |
| TLS private key | Read required file only | Secret controller | No read |
| TSDB data directory | Read/write | Backup/DB admin per policy | No filesystem access |
| Audit/change records | No write/delete needed | Restricted append | Read if granted |

Simply running `chmod 600` owned by root does not allow a non-root Prometheus process to read the file. Verify UID/GID, ACLs, and SELinux/AppArmor if active. Never "fix" permission denied with `chmod -R 777 /etc/prometheus`.

### 8.3. systemd EnvironmentFile Is Not Universal Templating

A unit may declare:

~~~ini
[Service]
User=prometheus
EnvironmentFile=/etc/prometheus/prometheus.env
ExecStart=/usr/local/bin/prometheus --config.file=/etc/prometheus/prometheus.yml
~~~

`EnvironmentFile` passes variables to the **process**, not expanding arbitrary `${CLUSTER}` strings in `prometheus.yml`. If template expansion is required, the deployer must render the file before startup or use a reviewed wrapper.

Never put bearer tokens in `ExecStart=... --token SECRET` or public systemd units, because command args and diagnostic outputs can expose them.

### 8.4. Atomic Update Mechanism

For host config management:

1. Render config to a staging file with tight permissions.
2. Run a validator matching the target Prometheus version.
3. Write the destination via **atomic rename** or an intentional release directory/symlink.
4. Reload via SIGHUP/private controller if supported; restart when flags require it.
5. Read back loaded config and targets/rules/remote traffic.
6. Retain the last-known-good artifact for rollback.

If `prometheus.yml` is overwritten line-by-line while a reloader reads mid-write, the process can encounter a malformed file. If a secret writer atomically swaps a symlink, verify how the actual client re-reads the file.

### 8.5. Syncing Both Config and Secrets Without Mixing Responsibilities

A config deployer permitted to write configs/rules should not automatically read plaintext secrets. A secret controller/manager that provisions token files should not arbitrarily alter scrape targets/remote-write URLs. Separation of duties limits the risk of one actor simultaneously redirecting destinations and stealing credentials.

## 9. Secret Rotation: Updating Tokens Without Dropping Metrics

### 9.1. Rotation Is Not Just Replacing a String

A token Prometheus uses for HTTP scraping/remote write has **two ends**:

- **Producer/secret manager/IdP** issues or manages credential versions.
- **Consumer** is the Prometheus process reading the secret file and sending HTTP requests to targets/receivers.

Updating the source Secret in Vault/Kubernetes while runtime still uses the old token—or before the remote backend accepts the new token—causes HTTP 401/403. Revoking the old token before the new credential works creates scrape/remote-write gaps.

### 9.2. Safe Overlap Rotation Workflow

~~~mermaid
flowchart TD
  A["Current credential v1 healthy"] --> B["Issue v2 with minimal scope"]
  B --> C["Backend accepts v1 and v2"]
  C --> D["Project/mount v2 into runtime"]
  D --> E["Reload or rollout as implementation requires"]
  E --> F["Canary scrape/remote write with v2"]
  F --> G{"All consumers healthy?"}
  G -- "No" --> H["Rollback reference/rotation; diagnose"]
  G -- "Yes" --> I["Revoke v1 after overlap"]
  I --> J["Audit and verify no old use"]
~~~

The overlap window must obey security policy; never leave two credentials valid indefinitely. If a backend cannot accept two tokens simultaneously, plan maintenance/HA capacity accordingly and assess the telemetry gap risk.

### 9.3. Practical Steps

1. **Inventory consumers:** How many Prometheus replicas, agents, exporters/jobs, and remote-write queues use this credential?
2. **Inventory paths:** Is the token mounted via directory, `subPath`, or env var? Is there a sidecar reloader/auto-reload?
3. **Issue v2:** Appropriate scope/tenant/audience/expiry; avoid production admin tokens.
4. **Allow overlap:** Backend accepts both v1 and v2 when permitted.
5. **Update source Secret:** Via secret manager/controller, never committing raw values to Git.
6. **Verify runtime file projection:** Process can read the new value (do not print plaintext).
7. **Trigger reload/restart if needed:** Depends on field, Prometheus version, and rotation mechanism.
8. **Canary:** Check targets `up`, HTTP 401/403, remote-write queue/failed samples, and query freshness.
9. **Expand across HA replicas sequentially:** Avoid disconnecting all consumers at once.
10. **Revoke v1:** After all consumers are confirmed on v2.
11. **Audit:** Record credential version IDs, approvals, UTC timeline, affected jobs, and evidence.
12. **Cleanup:** Purge old secrets/backups per retention and confirm Git/CI hold no plaintext.

### 9.4. Never Put Raw Secrets in Rotation Evidence

Records should log:

~~~text
Secret reference/name: remote-write-auth
Old version ID: v1 (not value)
New version ID: v2 (not value)
Consumers: prometheus-a, prometheus-b
Backend tenant/destination:
Approved change ID:
Projection method: directory volume / subPath / env / external CSI
Reload mechanism:
Health check:
Revoke time (UTC):
Rollback conditions:
~~~

Do not log HTTP `Authorization` headers, Base64 tokens, bcrypt input passwords, or private keys in tickets. Even token hashes/fingerprints for evidence need policy review, as fingerprints of low-entropy secrets can be guessed.

### 9.5. Rotating TLS Certificates/Keys

TLS client cert/key must belong to a matching key pair. Server certs need valid hostnames/SANs, CA trust chains, and validity periods. Typical order:

- Distribute the new CA trust bundle **before** backends switch certs to the new CA.
- Backends temporarily trust both old and new CAs if policy permits.
- Update cert/key atomically or via Secret revision.
- Reload/rollout clients to read the new CA/key.
- Test full TLS handshake with hostname verification.
- Retire old CA/certs once all peers have migrated.

Do not set `insecure_skip_verify: true` or disable mTLS as a default workaround.

### 9.6. Rotating OAuth2 Client Secrets

An IdP may accept the new client secret while the process still caches an unexpired OAuth access token. Scraping can **stay UP for minutes** before failing at token refresh time.

Canary tests must run across a full refresh window or use an authorized re-authentication test in staging. A single `up=1` right after mounting does not prove long-term rotation success.

### 9.7. Remote Write Queues Can Mask Credential Errors Briefly

When remote write receives HTTP 401/403, local scraping/TSDB may stay healthy; dashboards querying local Prometheus show no issue. The remote write queue may retry and build a backlog; over longer windows this impacts WAL retention/unsent remote samples.

Monitor **remote-write metrics/queues/failed samples and backend arrival/freshness**, not just exporter `up`. Never assume infinite retry/backfill capacity—it depends on WAL and version configuration.

### 9.8. Rollback Must Account for Old Credential Validity

If token v1 has been revoked, "rolling back file v2 → v1" **will fail** even if the Secret is technically restored. A sound rollback strategy determines:

- Is v1 still valid within an overlap window or already revoked?
- Can v3 be issued quickly?
- Are secret manager audit and on-call approvers available?
- Can the environment temporarily run read-only/without remote-write while retaining local data?
- What is the remote backend data gap/RPO?

Never promise post-rotation rollback automatically restores immediate data flow.

### 9.9. Self-Metrics to Verify Reload and Scrape

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

~~~promql
up{job="secure-exporter"}
~~~

~~~promql
scrape_samples_scraped{job="secure-exporter"}
~~~

Reload success only confirms the **new config was valid and loaded** per the metric; it does not prove credential scope/TLS/backend tenant are right. Verify metric names on your Prometheus version and cross-check the UTC deployment window.

## 10. Access Control: Config Editors Differ from Secret Readers

### 10.1. Separating Three Operational Roles

**Config authors** modify jobs/rules/targets/labels; **secret owners** issue/rotate/revoke credentials; **deployers/controllers** sync manifests and maintain runtime. In serious production setups, these roles should not share one sweeping admin privilege across all environments without justification.

Someone editing `remote_write.url` can redirect metrics and credentials; if they can also read secret files, the risk multiplies. Conversely, a secret owner creating tokens should not unilaterally open a public Ingress/port for Prometheus.

### 10.2. Least-Privilege Matrix

| Role | Shared Config Git | Env Override | Secret Plaintext | Deploy | Reload / HTTP Admin |
|---|---|---|---|---|---|
| Instrumentation developer | PR/code review, owned rules | Read dev/staging as needed | Never read prod | Dev/test per policy | Never prod |
| SRE config owner | PR/review, CI | Write via PR/approval | References + metadata, no need to read secrets | Via controller | Reload per process |
| Secret administrator | Read references as needed | Typically no target edits | Create/rotate/revoke within scope | Secret controller | No admin exposure |
| CI validator | Read config/tests | Read nonsecret values | No prod secrets needed | No production write | None |
| GitOps deployer | Read approved artifacts | Apply allowed resources | Only projection/controller permissions | Write bounded resources | Private reloader if needed |
| Grafana/viewer | None | None | None | None | Query gateway only |
| Incident break-glass | Elevated time-limited | Audited | Only if approved | Controlled | Controlled, expiring |

This is a **policy design**, not native Prometheus RBAC. Kubernetes RBAC, Git permissions, secret manager ACLs, and gateway AuthZ must enforce it concretely.

### 10.3. Secrets in Metrics/Labels Are Also Leakage

Never add labels like:

~~~text
api_requests_total{api_key="...",customer_email="...",session_id="..."} 1
~~~

Credentials/PII in labels enter TSDB, remote write, query APIs, snapshots, and dashboards. Dynamic IDs also explode cardinality. Securing config files will not help if instrumentation embeds secrets in metric values/labels. Use properly access-controlled traces/logs for correlation IDs—never put raw tokens into any telemetry channel.

### 10.4. Remote Destinations Are a Security Boundary

A config PR changing `remote_write.url` from private backend A to host B can exfiltrate **all metrics** without ever reading the secret value. Validate remote URL/tenant mappings, proxy settings, and HTTPS against an allowlist. Network egress filtering reduces secret/metric exfiltration if a config author account is compromised.

### 10.5. Monitor/SD Writers Can Also Alter Endpoints

Anyone editing `file_sd_configs` target files, Kubernetes Service labels, or ServiceMonitors can alter scrape destinations without touching main `prometheus.yml`. When Prometheus attaches Authorization credentials to scrapes, restrict who can add targets and enforce target/namespace allowlists.

A secret reference is not "harmless" when an untrusted tenant chooses the target URL; the credential can still be sent to a rogue destination.

### 10.6. Audit Secrets Without Plaintext

Audit logs should record **who, when, Secret name/version, namespace/tenant, and outcome**, never raw content. Do not allow a single identity to both modify config/secrets and delete Git/Kubernetes/secret-manager audit logs without independent controls.

### 10.7. Why Kubernetes Secrets Still Need Encryption at Rest

Kubernetes docs warn that Secrets in etcd are stored unencrypted by default unless encryption at rest is configured; anyone with appropriate API/etcd access can decode plaintext. Therefore:

- Enable EncryptionConfiguration or managed-cluster equivalents.
- Restrict `get/list/watch secrets`.
- Restrict Pod creation and secret mounts via admission/RBAC.
- Review managed-secret storage, snapshot, and backup protections.
- Audit access/rotation/revocation.
- Consider external secret stores/CSI where they better match the trust model.

### 10.8. Broad Read Access to Shared Repos Still Requires Protecting Rendered Artifacts

A repo of secret-free templates may be readable by many teams. However, **rendered artifacts** can reveal sensitive URLs/namespaces/labels; effective configs/target inventories may need narrower read permissions. Classify metadata by security policy rather than labeling it "public" merely because it is not a password.

## 11. Gated GitOps Change Workflow

### 11.1. State Machine of a Change

~~~mermaid
flowchart LR
  PR["PR: shared rules + env override"] --> V["Render all envs + lint"]
  V --> S["Secret/reference policy scan"]
  S --> R["SRE/security review"]
  R --> C["Canary staging"]
  C --> A["Approved merge"]
  A --> D["CD/GitOps deploy"]
  D --> L["Reload/rollout per replica"]
  L --> O["Runtime verify, audit"]
~~~

A PR changing only `region` might switch a cluster's remote endpoint; therefore, environment override changes must be reviewed as **production data-routing changes**, not "just editing YAML."

### 11.2. CI Should Render **All Environments**, Not Only the Edited One

Adding a field to a shared template can break staging/prod differently. Render dev/staging/prod in CI to catch:

- Missing required variables.
- Invalid YAML after quoting.
- Unknown values/undefined references.
- Unsupported Prometheus flags/fields for the target version.
- Empty or wildcard target selectors violating policy.
- Wrong remote tenant/Alertmanager destination.
- Data contract changes.
- Secret values embedded in rendered artifacts.

Use the right template engine; do not expect `promtool` to interpret Helm syntax or `${ENV_VAR}`.

### 11.3. Syntax and Rule Validation Gates

After rendering the **actual Prometheus config** for each environment:

~~~bash
promtool check config /path/to/rendered/prometheus.yml
promtool check rules /path/to/rendered/rules/recording.yml
promtool test rules /path/to/rendered/tests/rule-tests.yml
~~~

`promtool check config` may require referenced files (rules, TLS, credentials) and valid paths to exist. In CI, provision a test environment with properly scoped mock secret files or validate in a matching container layout; **never use production secrets** to satisfy path checks. Do not skip validation entirely just because CI paths are not yet set up.

Rule tests check expressions, not whether a remote-write tenant is correct or a token has valid permissions.

### 11.4. Tests Checking Environment Isolation

A policy test can assert:

~~~text
staging.external_labels.environment == "staging"
staging.remote_write.url in APPROVED_STAGING_ENDPOINTS
production.remote_write.url in APPROVED_PROD_ENDPOINTS
staging.scrape.targets != PRODUCTION_ONLY_TARGETS
staging.alertmanager.targets != PRODUCTION_PAGER_DIRECT
no rendered config contains plaintext Authorization/BasicAuth password
no unresolved template token / empty mandatory host
every secret reference resolves to permitted namespace/name/key
~~~

These are **team-implemented pseudo-assertions**, not `promtool` syntax. Compare domains/tenant labels against approved allowlists rather than hardcoding a naive `"contains prod"` regex.

### 11.5. Secret Scanning and Git History

Block token patterns/private keys and accidental `stringData` secrets before merge using secret scanners. Scanners do not replace code review: random passwords or split/encoded tokens can evade detection.

If a secret was committed to Git, deleting it in a new commit **is insufficient**: old copies remain in history/clones/caches. Prioritize revoking/rotating the token, assessing exposure scope, and following incident response; history rewrites require a dedicated plan and never replace revocation.

### 11.6. Least-Privilege CD Identity

- CI only tests/scans; no prod tokens.
- GitOps controller only patches required resources in assigned namespaces.
- Secret controller identity fetches only permitted secrets, never default cluster-admin.
- Prometheus Server SA holds only needed SD/credential permissions.
- Alertmanager routing/remote-write edits require approval from the proper owner.
- Enforce repo branch protection, CODEOWNERS, and two-person approval for sensitive changes.
- Break-glass access has a TTL, audit log, and reconciliation back to source of truth.

### 11.7. Preventing Drift Across HA Replicas

In HA, replicas may load config at slightly different times. If replica A switches remote URL/credential before B, metrics may split across two destinations; if external labels diverge, dedup fails.

Roll out sequentially and verify **per replica**: desired revision, loaded config, secret projection, target health, remote write success, alerts. Maintain N-1 capacity and avoid restarting both replicas simultaneously whenever possible.

### 11.8. Artifact Rollback Does Not Mean Secret Rollback

Configs/rules can roll back to a prior commit, but secret rotations have an independent lifecycle. If the old key was revoked, rolling back a manifest referencing the old version will not restore access. Coordinate secret versions/approvals or issue a newly scoped credential.

Never store plaintext Secrets in Git for rollback purposes. Keep **reference/version identifiers** and credential re-issuance runbooks, not old token copies in the source repo.

## 12. Post-Deploy Verification: Right Environment, Right Secrets, Right Data

### 12.1. Five Distinct States

~~~text
1. PR + CI approved
2. Config/Secret references rendered correctly
3. ConfigMap/Secret/volume reached Pod/VM
4. Prometheus loaded config, credentials active
5. Scrape, rules, remote write, Grafana/alerts working properly
~~~

Step 1 does not imply Step 3. Step 3 does not imply Step 4. Step 4 does not imply Step 5. Collect evidence at each layer, especially given Kubernetes Secret mount propagation delays or `subPath`/env var configurations.

### 12.2. Checking Loaded Config State

Read-only APIs (with proper credentials/viewer policy):

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
~~~

**Never paste full output into public tickets.** Inspect nonsecret values: cluster/environment labels, remote URLs, scrape jobs, and revision. For secret fields, verify only the file reference and runtime usage via health/logs—never dump content.

### 12.3. Checking Target Health and Schema

~~~bash
curl -fsS \
  'http://127.0.0.1:9090/api/v1/targets?state=any'
~~~

~~~promql
up{job="secure-exporter"}
~~~

~~~promql
scrape_samples_scraped{job="secure-exporter"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="secure-exporter"}
~~~

When `up=0`, inspect `lastError` to distinguish TLS/auth/timeout/parse/limit errors. When `up=1` yet business metrics are empty, check relabeling, namespace selectors, metric names, and query contracts. A new credential might scrape successfully yet lack access to critical metric groups if the server filters by role.

### 12.4. Testing HTTP Auth Without Printing Tokens

When debugging, read HTTP statuses and metadata from **redacted** logs/gateways, avoiding `curl -v` that prints Authorization headers into artifacts. For Basic Auth with valid permissions, an interactive prompt can be used in lab:

~~~bash
curl --fail --silent --show-error \
  --user metrics-reader \
  'https://exporter.example.invalid/metrics'
~~~

Never run `curl -u user:actual-password` in shell history. HTTP 401/403 after rotation does not distinguish an invalid token from a namespace policy mismatch without checking audience/scopes/tenant.

### 12.5. Do Not Judge Remote Write by `up` Alone

Local `up=1` and fresh TSDB series do not guarantee the remote backend received data. Inspect version-specific remote-write metrics, queue backlogs/retries/failed samples, and **query the destination backend** for fresh data with expected labels/tenant.

A wrong remote URL may still return HTTP 2xx if the token happens to be valid at another destination; checking 2xx alone misses **cross-environment routing**. Verify allowlisted endpoints/tenants + observed series labels.

### 12.6. Checking Alerts and Routing

After modifying environment labels/Alertmanager endpoints, use an approved **staging synthetic alert** to verify routes do not hit the prod pager. Never intentionally fire production pagers or disable alerts to test.

Verify loaded rules, rule evaluation errors, Alertmanager connectivity, and active notification receivers per environment. Local recording rule queries may lack `external_labels`; verify routing at receivers/remote backends.

### 12.7. Detecting HA Version Skew

A Grafana query through a load balancer can hide config differences between instances A and B. Record per instance:

~~~text
Instance:
Desired commit/artifact:
Loaded config revision:
Secret version reference:
Config reload timestamp:
Target count / up:
Remote write destination/tenant:
Alertmanager target:
Observation UTC:
~~~

If A uses `env=staging` and B uses `env=prod`, do not mark the rollout PASS based on one healthy instance.

### 12.8. Deployment Acceptance Criteria

A change passes when:

- Required secrets exist in the right locations without plaintext exposure.
- Loaded config matches the approved artifact revision.
- External/target labels reflect the right environment/cluster/replica.
- Targets/metrics/rules produce expected data.
- Remote write/backend arrival matches the right tenant and freshness.
- Alerts route to the right people/teams.
- No abnormal 401/403/TLS errors or queue growth occur.
- Audit trail and rollback plan are ready, with no significant outstanding `UNKNOWN` items.

**Syntactically valid YAML does not guarantee secure data routing and accurate observability.**


## 13. Diagnosing Incidents Caused by Mis-Separated Environment Values or Secrets

### 13.1. A — Post-Deploy Exporter `up=0` and HTTP 401

Possible causes:

- Secret file not mounted or mounted at the wrong path.
- Token file holds stale content due to `subPath` or stale env var.
- New token issued but target does not yet accept it (missing rotation overlap).
- Token audience/scopes/tenant belong to a different environment.
- `authorization` accidentally switched to `basic_auth`.
- Exporter/Ingress routed to a different endpoint with different auth requirements.

**Check:** Target `lastError`/`scrapeUrl`, loaded config auth reference, Secret name/key/version, projection status, IdP/target audit logs. Never print tokens or switch to plaintext HTTP for a "quick test."

### 13.2. B — `up=0`, TLS Cert Verify Failure After CA Rotation

Causes may include wrong `ca_file`, certificate SAN mismatching `server_name`, CA not propagated to all Pods, mismatched cert/key pair, or a backend replica still serving the old CA.

**Check:** Certificate chain, expiry, SNI/hostname, Secret versions across all replicas, and TLS handshake results in an authorized diagnostic context. Fix rotation order/trust bundles; do not default to `insecure_skip_verify: true`.

### 13.3. C — `prometheus.yml` Changed, but Targets Stay the Same

Check:

1. Was the generated YAML deployed?
2. Did the ConfigMap volume update? Is `subPath` used?
3. Was Prometheus signaled via SIGHUP/reload/auto-reload or rolled out?
4. Check `prometheus_config_last_reload_successful` and its timestamp.
5. Does `/api/v1/status/config` match the expected artifact?
6. Did the Operator select the new ServiceMonitor/PodMonitor?
7. Was the new config invalid, causing reload to retain the previous version?

**Do not** rush to restart all HA replicas; an invalid file on disk can prevent startup, whereas the running process is still healthy on the old config.

### 13.4. D — Staging Metrics Appear in Production Dashboards

Possible causes: wrong `remote_write.url`, wrong tenant header mapping, hardcoded `external_labels.environment: production`, Grafana datasource pointing to a shared backend, or backend lacking tenant isolation.

**Check:** Desired/rendered/loaded env values, remote URL allowlist, receiver tenant, series labels, query tenant scope. Do not check only remote HTTP 2xx—the wrong backend can still accept data.

**Mitigation:** Isolate the misrouted sender, fix mapping, assess data governance/retention, and notify affected downstream owners. Never bulk-delete series/TSDB via Admin API without backup/approval/runbook.

### 13.5. E — Remote Write Backlog Grows After Token Rotation

Local exporters remain `up=1` because scraping does not depend on the remote-write token. Meanwhile the backend returns 401/403, growing retries/backoff/backlog.

**Check:** Remote-write errors/queue, token version, tenant scope, backend receiver logs, and WAL/queue limits. If the old token was revoked, issue v3 or coordinate with the IdP rather than merely reverting the Secret reference to v1.

### 13.6. F — Prod Still Uses Old Token Despite Updated Kubernetes Secret

Inspect:

- Is the token injected via `SecretKeyRef` env? Env vars are read only at Pod creation.
- Does the Secret mount use `subPath`? It does not auto-update.
- Has the projected Secret directory synced to kubelet/Pod?
- When does the Prometheus HTTP client re-read the credential file per implementation?
- Is a reload/rollout controller required? Is the reconciler healthy?
- Are some replicas out of sync?

Never infer runtime state solely from `kubectl apply secret` timestamp; verify runtime version and backend access.

### 13.7. G — Helm Deploy "PASS", Yet Password Leaks in History

A CI job used `--set remoteWrite.password=...`, the chart rendered a plaintext/base64 Secret object, and Helm saved the release record. Even though `prometheus.yml` only mounts `credentials_file`, the password persists in deploy artifacts.

**Fix:** Revoke/rotate, restrict read access to Helm release storage, purge/protect artifacts per incident policy, and refactor the chart to reference externally provisioned Secrets. Simply removing the password from values in the next commit is insufficient.

### 13.8. H — Team A Creates a ServiceMonitor Pointing to Another Team's Secret

If the Operator can read many Secrets and the Monitor spec allows freely specifying `authorization.credentials.name`, a user could abuse credentials/targets. Depending on namespace/CRD rules, this may be rejected or risk unauthorized secret use.

**Fix:** Enforce RBAC/admission/namespace/Secret ownership, restrict Monitor writers and target endpoints, and enable `arbitraryFSAccessThroughSMs.deny` where supported. Never share one cluster-wide credential across all namespaces.

### 13.9. I — Metrics Disappear After Changing the `cluster` Label

If dashboards/rules filter `{cluster="prod-a"}` but deployment changed it to `cluster="production-a"`, queries return empty even while scraping stays healthy.

**Fix:** Govern `external_labels`/target label migrations with contracts and query compatibility; test Grafana/remote backends. Never blindly zero-fill to hide missing series.

### 13.10. J — Secret Changed, but Target Only Fails One Hour Later

If a new OAuth2 client secret is only used when the access token refreshes, targets may remain `up=1` right after rotation. Once the token expires, the IdP rejects client auth.

**Fix:** Test across a full token-refresh cycle in staging or add appropriate health checks; verify `client_id`/`client_secret_file`/`token_url`/scopes and IdP policy. One successful initial scrape does not prove rotation is complete.

### 13.11. Symptom → Fault Layer Table

| Symptom | Suspected Layer | What to Inspect |
|---|---|---|
| Pod fails to start: missing Secret/key | Kubernetes projection | Events/Secret ref/key, RBAC |
| Prometheus config reload fails: permission denied | Filesystem/Secret mounts | Process UID/GID, path, logs |
| `up=0`, HTTP 401/403 | Credential/scope/backend auth | Target `lastError`, IdP audit |
| `up=0`, TLS verify error | CA/cert/SNI/trust | TLS chain/Secret version |
| `up=1` but business metric empty | Labels/relabeling/query | Raw vs. ingested series |
| Local data present, remote backend No Data | Remote write | URL/tenant/queue/auth |
| Env override updated in Git, runtime still old | Render/sync/reload | Generated/loaded config |
| One HA replica uses different Secret | Projection/rollout drift | Per-Pod version/effective config |
| Staging alert pages prod | External labels/Alertmanager env | Routing/receiver config |
| Secret value appears in logs | CI/deployer/HTTP debug leakage | Logs, revocation/incident |
| Config inside image holds prod token | Supply-chain artifact | Image/build context/history |
| `external_labels` mixed up | Env values/render policy | Remote labels/dedup |
| New target sends credential to rogue host | Service discovery/Monitor abuse | Target URL, auth refs, egress |
| `promtool` PASSES but API returns 401 | Runtime secret, not config syntax | HTTP auth/Secret projection |
| Reload succeeds but Grafana shows wrong cluster | Data contract/routing | Series labels/datasource |

### 13.12. Eight Questions to Start an Incident Triage

1. Which environment/cluster/replicas are affected?
2. Was the latest change to templates, environment values, Secret versions, or binary/Operator?
3. What are the actual values in **rendered/loaded config**?
4. How is the Secret distributed: volume, `subPath`, env, or external provider?
5. Is only scraping failing, or are remote write/alerts affected too?
6. Which layer do HTTP status/TLS/IdP/error logs implicate?
7. Is there suspected cross-environment data or credential exposure?
8. Does rolling back the artifact require re-issuing credentials?

If evidence is missing, mark `UNKNOWN` instead of guessing from HTTP 200 or Kubernetes Secret update timestamps.

## 14. Phased Migration from Hardcoded Secrets to References

### 14.1. Do Not Just Update YAML and Forget Exposed Credentials

Old anti-pattern (illustrative only):

~~~yaml
remote_write:
  - url: https://metrics-prod.example.invalid/api/v1/write
    authorization:
      credentials: "PLACEHOLDER_SECRET_NEVER_USE"
~~~

Even if the string above is a placeholder, the **inline credential** pattern is hazardous whenever a repo/artifact holds a real token. In a real project, assume any committed/CI-exposed credential is compromised, assess blast radius, and **rotate/revoke the old token** per security procedure.

### 14.2. Target State of the Migration

After migration:

~~~yaml
remote_write:
  - url: https://metrics-prod.example.invalid/api/v1/write
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-write-token
~~~

The real token is supplied by a tightly scoped secret manager/controller. The remote URL is an environment value. Never put credentials into chart values or ConfigMaps.

### 14.3. Recommended Phases

**Phase 0 — Inventory:** Locate all copies of secrets in Git, Git history, CI logs/artifacts, Helm releases, images, host files, backups, wikis/docs, and Alertmanager configs. Never print tokens in the report.

**Phase 1 — Design:** Assign Secret owners, ACLs, per-environment token scopes/expiry, runtime paths, and update mechanics. Assign fallback/incident owners.

**Phase 2 — Create New Credential:** Issue a narrowly scoped v2, enable backend overlap if permitted, and keep v1 active to prevent gaps.

**Phase 3 — Update Config References:** Replace inline credentials with `*_file` in shared templates, render accurate per-env paths, and canary in staging.

**Phase 4 — Apply Secret Projection:** Mount v2 at the right container/path, verify permissions and config parser, and execute controlled reload/rollout.

**Phase 5 — Canary Data:** Verify targets, remote queues, backend arrival/tenant, and Grafana/alerts.

**Phase 6 — Revoke Old:** Once all consumers use v2, revoke v1, remediate leaked artifacts, and record the security audit.

**Phase 7 — Harden:** Enable CI secret scanning, forbid inline fields, enforce branch protection, network endpoint allowlists, and regression tests.

### 14.4. Separate Schema Rollout from Revocation When Possible

If you switch all jobs from inline tokens to files and immediately revoke v1 before Pods load v2, the entire monitoring cluster can lose scraping. Split into two linked, rollback-capable change windows:

- Change A: File mounted + config references, v2 accepted by backend, canary PASS.
- Change B: Revoke v1, tighten roles, audit zero remaining old usage.

During a security incident where v1 is suspected compromised, immediate revocation may override overlap; explicitly document the data-gap trade-off and incident priority instead of insisting on "zero downtime" at the expense of security.

### 14.5. Independent Rollback Plan

| Object | Possible to Roll Back? | Condition |
|---|---|---|
| Shared config template | Restore previous commit | Does not contain compromised secrets |
| Environment values | Restore previous values | Old remote destination/tenant still valid |
| Secret projection path | Restore mount/ref | File/Secret version still exists |
| Credential v1 | Possibly not | Once revoked, cannot be reused |
| CA certificate | Conditional | Backend/clients still trust old CA |
| Helm/Operator version | Conditional | CRD/API compatibility and data state |
| Missing scrape samples | Does not self-heal | Backfill only if a separate authorized pipeline exists |

### 14.6. Sample Migration Change Ticket

~~~text
Change ID and owner:
Affected environments/jobs/remote destinations:
Old inline credential locations (no raw values):
New Secret name/key/path:
Old/new credential version IDs:
Backend overlap policy:
Render/CI validation:
Per-replica deployment order:
Target and remote-write canary:
Revoke time and security evidence:
Rollback plan excluding compromised credentials:
Data/alert impact and follow-ups:
~~~

## 15. Read-Only Lab: Evaluating Layer Separation in a Hypothetical Deployment

### 15.1. Lab Scope

Assume test artifacts and a lab Prometheus for `dev`/`staging`, without touching production. Learners verify logic and references, **without needing to view real plaintext tokens**. If no cluster is available, use the tables and examples in this lesson to answer instead of running commands.

### 15.2. Prompt: Evaluate Pre-Migration Config

~~~yaml
global:
  external_labels:
    environment: production
    cluster: prod-eu-01
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout.prod.internal:9102"]
    authorization:
      credentials: "DEMO_NOT_REAL_TOKEN"
remote_write:
  - url: https://metrics-prod.example.invalid/api/v1/write
    authorization:
      credentials: "DEMO_NOT_REAL_TOKEN"
~~~

This is a **learning anti-pattern** containing no real tokens. Identify everything wrong if copied verbatim to staging.

**Reference Answer:** Staging inherits production `environment`/`cluster`/target/remote endpoint, shares the same inline credential between scraping and remote-write, and lacks secret ownership/canary/tenant isolation. Changing only `environment=staging` fails to resolve the remaining risks.

### 15.3. Design a Safe Replacement

Requirements:

1. Shared source retains job `checkout` and authentication **file references**.
2. Staging overlay provides `environment=staging`, `cluster=stg-eu-01`, staging targets, and staging remote URL.
3. Two distinct credential paths: `checkout-token` and `remote-write-token`.
4. Secret provider supplies actual values per namespace/tenant outside Git.
5. CI renders both staging/prod and validates endpoint allowlists.
6. Lab Prometheus reloads, verifies Targets `up`, and runs a remote-write arrival canary.

Nonsecret output example:

~~~yaml
global:
  external_labels:
    environment: staging
    cluster: stg-eu-01
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["checkout.staging.internal:9102"]
    authorization:
      credentials_file: /etc/prometheus/secrets/checkout-token
remote_write:
  - url: https://metrics-staging.example.invalid/api/v1/write
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-write-token
~~~

### 15.4. Testing Environment Values via Table

| Assertion | Staging | Production |
|---|---|---|
| `external_labels.environment` | staging | production |
| `cluster` | stg-eu-01 | prod-eu-01 |
| Checkout target | staging-only | prod-only |
| Remote URL | staging backend | prod backend |
| Secret names | staging scoped | prod scoped |
| Credential contents in Git | No | No |
| Pager destination | staging channel | prod on-call |
| Owner and approvals | Staging owner | Prod owner |

If an assertion lacks evidence, mark `UNKNOWN`; do not treat differing filenames alone as proof that data differs.

### 15.5. Inspecting Lab Prometheus (Read-Only)

In a lab with read permissions:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

~~~promql
up{job="checkout"}
~~~

~~~promql
scrape_samples_scraped{job="checkout"}
~~~

Never paste raw loaded configs into public docs as they may contain sensitive topology, paths, or fields; extract only needed details. Never dump Secret content with `kubectl get secret -o yaml` in labs.

### 15.6. Checking Permissions with `kubectl auth can-i` When a Cluster Exists

Read-only permission query (non-mutating):

~~~bash
kubectl auth can-i get secrets -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-viewer

kubectl auth can-i patch prometheuses.monitoring.coreos.com -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-deployer

kubectl auth can-i create pods/portforward -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-viewer
~~~

`--as` requires impersonation rights; if denied with Forbidden due to lack of impersonation, **do not conclude** the target service account lacks or holds permission. Consult the cluster owner to review policies; never attempt privilege escalation.

### 15.7. Simulating Non-Disruptive Secret Rotation

In an isolated staging environment or tabletop simulation:

- Credential v1 active, backend accepts both v1/v2 during overlap.
- Secret provider issues v2 and directory mount updates.
- Controller reloads/rolls out per actual mechanics.
- Run canary queries for scraping and remote write.
- Revoke v1 once all replicas confirm v2.
- Verify zero remaining v1 usage and no tokens in logs.

If the architecture uses `subPath` or env vars, the plan must include a **Pod restart/rollout** instead of assuming hot updates.

### 15.8. Lab Report Template

~~~text
Environment/UTC:
Source template revision:
Environment overlay revision:
Rendered config file/hash:
Secret refs/name/key/path (no values):
Secret projection method:
Prometheus/Operator/Helm versions:
Effective external labels and remote endpoint:
Targets/rules/local queries:
Remote write arrival/tenant evidence:
RBAC/AuthZ findings:
Rotation/canary/rollback plan:
PASS / FAIL / UNKNOWN:
~~~

A lab passes only when it clearly states **where each secret lives**, **who supplies each environment value**, **who is authorized to make changes**, and **whether runtime actually loaded the right version**.

## 16. Runbook for Environment/Secret Change Incidents

### 16.1. Incident Response Goals

When a credential/config change drops metrics or routes data to the wrong place:

1. Keep at least one Prometheus replica running if HA is present.
2. Block unauthorized actions/access without needlessly blinding alerting.
3. Preserve logs/change versions/Secret metadata (never raw secrets).
4. Pinpoint the exact fault layer: render, projection, reload, auth, TLS, routing, TSDB.
5. Recover using an approved valid artifact/credential.
6. Assess data gaps and cross-tenant exposure.
7. Update CI/admission policies to prevent recurrence.

### 16.2. Step 1 — Freeze Change Scope

Record:

~~~text
Affected environment/namespace/Prometheus instances:
UTC timeline and first bad deployment:
Shared template and overlay revisions:
Secret version IDs and projection method:
Backend/target endpoints and tenants:
Change owner/reviewer/CI job:
Target health/remote write/alerts:
Untrusted access or exposure suspected?:
~~~

Do not share credential contents; store evidence in an appropriately access-controlled system.

### 16.3. Step 2 — Compare Desired, Rendered, and Loaded

- Is the source Git template right?
- Does the env overlay point to the exact remote backend/tenant?
- Does the rendered artifact contain unresolved `${...}` or empty required fields?
- Were the generated ConfigMap/Operator CR applied at the right revision?
- Is the Secret projection path accurate?
- Did Prometheus reload/roll out? Check last reload metrics/loaded config.
- Does every HA replica share the same config policy and Secret version?

If Prometheus is running a valid old config while the new file on disk is malformed, **do not restart hastily**, as the process may fail to start.

### 16.4. Step 3 — Separate Auth/TLS from Label/Metric Bugs

| Observation | Priority Check |
|---|---|
| `up=0` + permission denied on file | Mount, UID/GID, ACL |
| `up=0` + HTTP 401/403 | Token scope/expiry/backend audience |
| `up=0` + TLS verify failure | CA, cert, SAN, SNI, clock |
| `up=1` but missing metric | Relabel/metric naming/query |
| Local TSDB OK, remote lag | Remote queue/auth/URL |
| Data reaches wrong tenant | Env values/`external_labels`/backend mapping |
| Alert pages wrong environment | Labels/Alertmanager route/receiver |
| Reload successful but new commit absent | Deployment controller/revision mismatch |

### 16.5. Step 4 — Mitigation and Rollback

- For failed token rotation, verify v1 is still active before rolling back; if revoked, issue v3 per incident runbook.
- For wrong URL/tenant, restrict egress to unauthorized destinations and restore a reviewed allowlisted URL.
- For TLS trust-chain mismatch, deploy CA overlap/valid certificates; never disable verification globally.
- For stale ConfigMap/Secret mounts, follow actual update mechanics via rollout/reloader.
- For wrong `external_labels`, fix the source of truth and verify remote data identity.
- For Operator selection issues, check namespace/label selectors and Secret namespace ownership.

Never delete TSDB/remote data without approval/evidence when data leakage is suspected; coordinate with security and data-governance owners.

### 16.6. Step 5 — Verify Incident Closure

An incident closes only when:

- Config/references are loaded properly across all replicas.
- Tokens/certs are accepted by backends with no unauthorized usage.
- Targets/alerts/rules show expected freshness and semantics.
- Remote samples arrive at the right tenant/region with normal backlogs.
- All compromised credentials have been revoked/rotated.
- Audit timeline, approvals, and CI gates are updated.
- Data gaps and downstream contamination are documented.

### 16.7. Post-Incident Template

~~~text
Incident ID, severity, UTC start/end:
Impacted environments, Prometheus instances:
Change type: shared/env/secret/flag/controller:
Secret refs/version IDs, never plaintext:
Wrong destination/tenant or exposure:
Render/deploy/reload timeline:
What monitoring/alerts were lost:
Data gap/backlog/remote storage impact:
Root cause and contributing permission/policy gaps:
Restoration and credential revocation evidence:
Regression test, owner, deadlines:
~~~

**Conclusion:** Secret incident response does not end at "scraping works again"; it also requires ensuring the right identity, right tenant, right storage destination, and zero remaining exposed credentials.


## 17. Operational Scenarios: Same "Successful Deploy," Different Consequences

### 17.1. Scenario A — One Shared Token for Staging and Production

**Current state:** Both environments share `remote-write-token` for operational convenience with identical backend write privileges.

**Risk:** A compromised staging workload can write metrics under prod identity if tenant isolation/labels are only enforced by convention. Rotating staging forces a prod rollout.

**Redesign:** Distinct tokens per environment/tenant, write permissions limited to the required destination, remote URL allowlists, backend-enforced labels/tenancy, and independent rotation. Do not just rename tokens while keeping global admin scope.

### 17.2. Scenario B — A Chart Using `--set password=...`

**Current state:** CI does not commit tokens to Git, yet passes plaintext on the command line and `helm upgrade` succeeds.

**Risk:** Process args/command logs/Helm release history can retain the credential. Log masking does not guarantee clean artifacts.

**Fix:** Chart references pre-existing Secrets; a separate controller fetches secrets from an external store; restrict read permissions on Helm release storage; rotate any inline-passed token and audit history.

### 17.3. Scenario C — ConfigMap Updated, Prometheus Still Uses Old Config

**Current state:** GitOps shows Synced; the new exporter is missing from Targets.

**Possibilities:** ConfigMap projection delay, `subPath`, Prometheus not reloaded, Operator did not select the Monitor, or invalid new config caused reload to fail silently.

**Fix:** Compare source → rendered → mounted → loaded config → Targets. Do not restart all HA instances before confirming the file on disk is valid.

### 17.4. Scenario D — Secret Updated, but Remote Write Still Uses v1

**Current state:** Source Secret v2 is correct; remote backend sees v1 and returns 401 after revocation.

**Possibilities:** Token passed via env var so Pod was not restarted; `subPath` did not update; client caching; one HA replica not rolled out.

**Fix:** Inspect per-Pod projection mechanics and reload/rollout; issue a new valid credential with approval. Never print tokens to diff directly; rely on version IDs/audit logs.

### 17.5. Scenario E — Staging Triggers Production Paging

**Current state:** Alert rules are shared, but staging has `external_labels.environment=production` or Alertmanager target points to the production receiver.

**Cause:** Environment values lacked cross-route guardrails. Rule syntax is fine, yet notification behavior is broken.

**Fix:** Enforce CI assertions on labels/Alertmanager per environment, run synthetic alert tests in staging, roll back mapping, and document false alerts and on-call impact.

### 17.6. Scenario F — Prometheus Server SA Can Read All Secrets

**Current state:** SRE granted cluster-wide ClusterRole `get/list secrets` to "simplify Monitor auth."

**Risk:** Compromising the process or target selection can expose numerous credentials; Monitor writers can exploit arbitrary file references.

**Fix:** Restrict Secret ownership/namespaces/roles; Operator uses `authorization.credentials` Secret selectors; evaluate `arbitraryFSAccessThroughSMs.deny` and appropriate policies. Never apply a cluster-admin token across all targets.

### 17.7. Scenario G — Changing `remote_write.url` Without Changing Credentials

**Current state:** A PR only changes the URL from the staging backend to an unknown host while leaving the token file untouched.

**Risk:** Metrics plus the Authorization header can be sent outside the trust boundary if egress allows. The absence of a token in the diff **does not make the change safe**.

**Fix:** Validate endpoint allowlist/tenant/TLS, review network egress and author permissions, audit outbound requests, and consider rotating the credential if exposure is suspected.

### 17.8. Scenario H — CA Change Makes Only Some Targets Go DOWN

**Current state:** The Secret holding the new CA bundle updated on some nodes while backend rollout was asynchronous.

**Cause:** Rotation order/volume propagation lag or server certificate SAN mismatch—not a PromQL bug.

**Fix:** Use dual-trust CA migration where appropriate, verify Pod-specific projections and TLS handshakes, and halt rollout if canary fails; never disable server verification.

### 17.9. Scenario I — Operator Monitor Rejected Due to Secret Namespace

**Current state:** A `ServiceMonitor` in `team-a` references a Secret placed in `monitoring` by name/key alone. The Operator cannot resolve it.

**Cause:** Secret selectors are namespace-scoped per CRD/API with no automatic cross-namespace lookup.

**Fix:** Design Secret ownership and synchronization aligned with namespace/CRD rules; never scatter copies of prod secrets indiscriminately. Check Operator reconcile logs and rendered config before concluding.

### 17.10. Scenario J — Revoked Old Key Breaks Rollback

**Current state:** After v2 rotation fails, CI rolls back to manifest v1, but token v1 has already been revoked.

**Cause:** Rolling back configuration does not roll back external credential state. An old commit cannot resurrect a revoked secret.

**Fix:** Issue v3 or execute backend-approved recovery; design overlap/rollback boundaries and coordinate with the secret owner in the change ticket.

### 17.11. Scenario K — No Secret in Git, Yet the Container Image Contains It

**Current state:** `docker build` ran `COPY credentials.json /etc/prometheus/secrets/` and deleted it in a later layer, pushing the image to a registry.

**Risk:** The secret may persist in image layers/history/build cache. Absence from the final filesystem is insufficient.

**Fix:** Remove from build context, use runtime mounts/secret managers, rotate the compromised credential, and audit registry/cache/access. Never supply prod secrets to CI jobs just building a Prometheus image.

### 17.12. Scenario L — `envsubst` Breaks Relabel Replacements

**Current state:** A deployer renders all Prometheus YAML with `envsubst`. A rule uses `replacement: "$1"` to copy a regex capture group. Post-render, the string is altered or emptied by shell environment expansion.

**Consequence:** Wrong target labels, potentially merging series identities or dropping targets despite valid YAML.

**Fix:** Use schema-aware Helm/Kustomize renderers or a variable allowlist; escape `$` in rules, snapshot-test generated config, and compare to expected output.

### 17.13. Scenario M — Reusing Metric Rules Without Accounting for Multi-Cluster Remote Queries

**Current state:** Recording rule `sum by(job)(rate(...))` works on a single local Prometheus, yet on a multi-cluster global backend rates/traffic merge erroneously.

**Cause:** Inconsistent environment/cluster labels and query aggregation contracts; `external_labels` propagation differs between local and global planes.

**Fix:** Define the query plane, preserve namespace/cluster identity, and test rules/SLIs on the remote backend. Do not just tweak a regex in source config without a migration plan.

### 17.14. Scenario N — A User Reads `status/config` and Exposes Topology

**Current state:** A viewer with status API access pastes full YAML into a public issue. Secrets may be redacted, yet target URLs, remote endpoints, tenant labels, and file paths leak.

**Fix:** Tighten gateway/AuthZ and artifact-sharing policies; redact metadata before filing issues; never assume native secret redaction covers every sensitive field.

### 17.15. Scenario O — Scrape OK, Remote Write Fails Only at OAuth Refresh

**Current state:** For the first 30 minutes after rotation, local dashboards stay healthy. Once the access token expires, the remote sender tries fetching a new token using a bad client secret and fails.

**Fix:** Test OAuth token refresh in staging and observe remote backend ingestion/queues across the refresh window; never declare PASS on the first request alone.

### 17.16. Quick Diagnostic Table

| Observation | Read First | Avoid Doing Hastily |
|---|---|---|
| `up=0`, 401/403 | Target `lastError`, Secret version/scope | Turning off auth |
| `up=0`, TLS verify fail | CA bundle, cert SAN, projection | Setting `insecure_skip_verify` |
| ConfigMap changed, no new target | Render, selected Monitor, reload state | Restarting all replicas |
| Helm Success but token passed inline | Helm history/logs and secret incident | Only removing token from current values |
| Remote write No Data, local UP | URL, tenant, queue, credential scope | Arbitrarily editing PromQL |
| Staging metrics in prod | External labels/remote URL/backend tenant | Setting dashboard zero-fill |
| Alert routes to wrong environment | External labels, Alertmanager endpoints | Disabling all alerts |
| Secret mount path missing | Pod volumes/Secret key/namespace | `chmod 777` |
| v1 revoked, rollback fails | Credential lifecycle/IdP | Retrying old token endlessly |
| Prometheus SA reads Secrets too broadly | RBAC/Operator/Monitor policy | Adding another admin token |
| Generated YAML still contains `${VAR}` | Template render/required-value checks | Disabling validation |
| Two HA replicas have differing labels | Per-replica artifacts/projection | Assuming one replica is enough |
| Metric label contains `api_key` | Instrumentation/TSDB/remote data leak | Only removing config secret |

### 17.17. Writing Evidence-Based Incident Conclusions

A strong postmortem clearly separates:

- **Origin:** shared template, env override, Secret source, controller, runtime process, or backend.
- **Evidence:** commit/revision, exact Secret reference/version (no values), loaded config, UTC timestamps, HTTP status/target labels.
- **Impact:** scrape gaps, remote write backlog, wrong tenant, alert routing, credential exposure.
- **New controls:** policy tests, admission, RBAC, secret rotation schedules, canaries, rollback.
- **Uncertainties:** record `UNKNOWN` with an owner/due date for follow-up rather than turning missing data into PASS.

**Never treat a green pipeline badge as proof that data reached the right environment.** Runtime verification at the actual query/ingestion destination is mandatory.


## 18. Exercises with Answers (24 Questions)

### Exercise A — Classifying Values

Should `cluster=prod-eu-1`, `remote_write.url`, and a bearer token live in the same shared file?

**Answer:** No. `cluster` and the remote-write URL are **environment values** (which may still require restricted read access due to topology); the token is a **secret**. The shared template should contain only logic and Secret references/paths.

### Exercise B — Does `${DEPLOY_ENV}` Auto-Expand?

Prometheus runs with `DEPLOY_ENV=staging` and `external_labels.environment: "${DEPLOY_ENV}"` in YAML. Will it automatically set the label to `staging`?

**Answer:** Not by default. Prometheus has no general template interpolation for YAML fields. A renderer/deployer must produce the effective config with `staging` before Prometheus loads and validates it.

### Exercise C — What Is the Risk of `envsubst`?

A relabel rule uses `replacement: "$1"`. Why is running `envsubst` unconditionally across the whole YAML dangerous?

**Answer:** `$1`/`${...}` can be expanded unexpectedly by the renderer, corrupting label identity despite valid YAML. Use a variable allowlist, an appropriate renderer, and golden diff tests.

### Exercise D — Password File Instead of Inline Password

An exporter requires a Basic Auth password. What Prometheus field avoids writing plaintext in shared config?

**Answer:** `basic_auth.password_file`. Its value is a path readable by the Prometheus process; the secret content must come from a secret manager/mount with proper TLS and scope. Do not specify both `password` and `password_file`.

### Exercise E — Bearer Token for Remote Write

Can `authorization.credentials_file` be used for remote write? Why separate it from scrape tokens?

**Answer:** Yes. Remote write grants **write access to a receiver/tenant**, whereas scrape tokens grant read access to exporters. Separate scoped credentials reduce blast radius and allow independent rotation.

### Exercise F — OAuth2 Client Secret

`oauth2.client_id` is in YAML; which field loads the client secret from a file?

**Answer:** `oauth2.client_secret_file` per supported schema/version. `client_id` is typically nonsecret yet still environment-managed; never use a production OAuth client in staging, and verify token URL/audience/scopes.

### Exercise G — What Layer Does a TLS Private Key Belong To?

Can a CA bundle and client private key both be committed to Git because both are `.pem` files?

**Answer:** No. A CA may be public trust material with integrity controls; a private key is a **secret** distributed via protected storage/mounts. File extensions do not dictate sensitivity.

### Exercise H — Is Base64 Encryption?

A Kubernetes Secret's `data.token` is a base64 string. Is it safe to commit encoded real tokens to a public repo?

**Answer:** No. Base64 is reversible encoding, not encryption. Kubernetes Secrets also need encryption at rest, RBAC/Pod controls, and key/backup management.

### Exercise I — ConfigMap for Tokens?

Why avoid putting a token in a ConfigMap and mounting it into Prometheus for convenience?

**Answer:** ConfigMaps are for nonsecret config and may be readable by many users/controllers. Secrets need dedicated access controls; use a secret store/Secret object with RBAC, encryption, and tight scopes instead of placing passwords in ConfigMaps.

### Exercise J — Updating a Secret Volume

A directory-mounted Secret updated in Kubernetes. Does the process immediately use the new token?

**Answer:** No. Propagation is eventually consistent, and the Prometheus client may have its own read/cache/reload semantics. Check runtime version and backend acceptance rather than relying on the API timestamp alone.

### Exercise K — `subPath`

If a Secret is mounted using `subPath`, does it receive automatic updates like a normal directory mount?

**Answer:** No, per Kubernetes docs. `subPath` Secret/ConfigMap mounts do not receive updated content automatically; a rollout/Pod replacement or different design is typically required.

### Exercise L — `SecretKeyRef` Env Var

A token is injected via a container env var. Does updating the Secret update the running process's environment variable?

**Answer:** No. Environment variables are fixed at Pod/container startup; container recreation/rollout is required for new values. Nor does Prometheus automatically use an env var for `authorization.credentials` without a custom renderer/wrapper.

### Exercise M — Prometheus Config Reload

The ConfigMap updated and `gitops sync=success`. Can we conclude Prometheus is running the new config?

**Answer:** No. Check volume projection/reloader/restart, `/api/v1/status/config`, and reload metrics. If the new config is invalid, the process may continue running the old one.

### Exercise N — Is `--web.config.file` Different from Main Config?

A TLS certificate/private key for the Prometheus UI/API changes. Can we assume identical update mechanics to `prometheus.yml`?

**Answer:** No. Web config is documented as read on each HTTP request; main config/rules follow different reload semantics. Check files/mounts/cert chains/client behavior on your exact version.

### Exercise O — Alertmanager and Environments

Staging uses shared recording/alert rules, but the Alertmanager target points to the prod pager. Is this a secret-separation bug or an environment-value bug?

**Answer:** Primarily an **environment routing values**/configuration bug. It remains severe even with zero leaked tokens. CI should assert staging receivers never page prod, backed by canary notification tests.

### Exercise P — Wrong `external_labels`

Staging has `external_labels.environment=production`, yet local `up` is 1. Is that enough to PASS deployment?

**Answer:** No. External labels affect remote write/alerts and remote query/HA dedup; local `up` does not validate external labels. Inspect remote/backend series identity and routing.

### Exercise Q — Wrong Remote Write URL

The credential file is unchanged, yet a PR points `remote_write.url` to an unapproved host. What is the risk?

**Answer:** Metrics and the Authorization header could be transmitted to an untrusted endpoint. Review URL/tenant/TLS/egress together with credential scope; never assume a PR is safe just because the token did not change.

### Exercise R — Helm `--set password`

A team avoids committing secrets to Git but runs `helm upgrade --set password=...`. Where can the secret persist?

**Answer:** Shell/process args, CI logs, Helm release state/history, rendered resources, and backups. Use pre-existing Secret references with a separate controller, and rotate exposed credentials.

### Exercise S — Operator Secret Selector

In a ServiceMonitor, which is preferable: `authorization.credentials` `SecretKeySelector` or `bearerTokenFile` pointing to an arbitrary Prometheus container path?

**Answer:** Use `SecretKeySelector` per CRD/namespace policy alongside RBAC/admission. Arbitrary file paths risk leaking the ServiceAccount token to untrusted targets; evaluate `arbitraryFSAccessThroughSMs.deny` where supported.

### Exercise T — Rollback After Revocation

Token v1 was revoked, and v2 deployment fails. Will reverting the Git commit to v1 restore authentication?

**Answer:** Not if credential v1 is no longer valid. The secret owner must issue a new valid credential or run backend recovery/overlap procedures; artifact rollback and credential lifecycle are independent.

### Exercise U — Remote Write Queue After Rotation

Exporters are all `up=1`, yet the remote receiver shows no fresh samples. What should you check first?

**Answer:** Remote write URL/tenant/headers/credential version, backend HTTP status, and queue/backlog/failed samples. `up` reflects local scraping only, not remote write success.

### Exercise V — ConfigMap and Secrets Access

A user can create arbitrary Pods in a namespace without direct `get secrets` rights. Can we assume they cannot access Secrets?

**Answer:** No. Kubernetes docs warn that anyone permitted to create Pods can mount Secrets into a Pod and read them indirectly depending on policy. Enforce RBAC, admission, PodSecurity, namespace isolation, and secret provider controls.

### Exercise W — Rendering All Environments

Why must shared template edits render dev, staging, and prod in CI even when a PR says "dev fix only"?

**Answer:** Shared template edits can break other overlays via missing required variables, invalid YAML/targets, altered auth fields/remote endpoints, or unparseable rules. A render/test matrix catches regressions before rollout.

### Exercise X — Choosing the Right Action After Secret Rotation

Staging just rotated its remote-write token: source Secret shows v2, `up=1`, but remote backend returns 401. Person 1 wants to edit PromQL, Person 2 wants to dump the token to logs, Person 3 wants to inspect projection/loaded auth reference, backend tenant/scope, and remote-write queue. Who is right?

**Answer:** Person 3. `up=1` only covers local scraping, not remote write; inspect Secret mount/env/`subPath`, token version, backend authorization, and queue. Never print credentials, arbitrarily edit PromQL, or roll back to a revoked v1.


## 19. Production Checklist: Environment Separation, Secret Protection, Change Control

### 19.1. Source of Truth and Layering

- [ ] Clear source of truth exists for shared Prometheus configs/rules.
- [ ] Environment overrides managed per dev/staging/prod without whole-file copy-pasting.
- [ ] Every environment value has an owner, allowed range, and reviewer.
- [ ] Secret values never appear in shared source or nonsecret values files.
- [ ] Potentially sensitive hostname/tenant/cluster metadata classified even if not passwords.
- [ ] Metric names/labels/units/rules adhere to a shared versioned contract.
- [ ] `external_labels.environment`/`cluster`/`replica` follow an explicit identity policy.
- [ ] Local PromQL and global remote queries do not blindly assume identical external labels.
- [ ] Differences in retention/capacity/alert receivers have documented rationale and policy.
- [ ] No production targets/tenants/credentials copied into staging.
- [ ] Zero unresolved `${VAR}` or empty required values post-render.

### 19.2. Prometheus Secret References and Runtime Files

- [ ] Scrape Bearer uses `authorization.credentials_file` instead of plaintext `credentials`.
- [ ] Basic Auth uses `password_file` instead of inline passwords where supported.
- [ ] OAuth2 uses `client_secret_file` instead of inline secrets.
- [ ] TLS private keys mounted via `key_file`, never stored in ConfigMaps/Git.
- [ ] Scrape credentials and remote-write credentials have distinct scopes/tokens.
- [ ] `insecure_skip_verify` is not enabled to avoid proper CA/cert rotation.
- [ ] `*_file` paths match the container/VM runtime filesystem.
- [ ] Prometheus UID/GID/ACLs grant read access only to required secrets.
- [ ] All namespace secrets are not indiscriminately mounted into the Pod/sidecar.
- [ ] Secrets do not exist in image layers/build contexts or `ExecStart` flags.
- [ ] Web UI/API `--web.config.file` and Alertmanager secrets assessed separately.
- [ ] HTTP status/config/debug logs are not treated as public-safe solely due to secret redaction.

### 19.3. Kubernetes and Operator

- [ ] Kubernetes Secrets use tight RBAC and encryption at rest enabled/evaluated.
- [ ] Base64 encoding is not mistaken for encryption.
- [ ] Plaintext Secret manifests are never committed to Git or images.
- [ ] ConfigMaps hold nonsecret config; Secrets hold keys/tokens/passwords.
- [ ] Directory Secret volumes used for hot rotation where appropriate, avoiding stale `subPath`.
- [ ] If env vars hold secrets, a rollout plan exists for secret changes.
- [ ] Kubelet projection delay/Secret refresh semantics documented in runbooks.
- [ ] Operator/Prometheus/ServiceMonitor CRD versions and generated config verified.
- [ ] `ServiceMonitor`/`PodMonitor` use supported `SecretKeySelectors`, not arbitrary file refs.
- [ ] `arbitraryFSAccessThroughSMs.deny` evaluated/enabled where appropriate for workloads.
- [ ] Namespace/Secret ownership and RBAC for Monitor authors restricted.
- [ ] Prometheus Server SA, Operator SA, and GitOps SA have distinct duties/permissions.
- [ ] `pods/exec`/`pods/portforward` do not open bypass paths to secrets or admin HTTP.
- [ ] NetworkPolicies/egress restrict which destinations can receive metrics/tokens.

### 19.4. CI/CD/GitOps

- [ ] CI renders all environments from base + overlays, not a single values file.
- [ ] `promtool check config` and `check rules` run on rendered artifacts using the matching tool version.
- [ ] Rule unit tests updated whenever metric contracts change.
- [ ] CI validates config/Secret references via schema/policy without needing real prod secrets.
- [ ] Per-environment tests exist for remote URLs/tenants/alert receivers.
- [ ] Secret scanner blocks tokens/private keys/accidental `stringData` commits.
- [ ] Secrets are never passed via Helm `--set`/CLI args or dumped via `helm template --debug`.
- [ ] Helm release history/Secret resources/CI artifacts have access/retention controls.
- [ ] Container builds do not copy secrets into layers/caches.
- [ ] PR branch protection/CODEOWNERS/security approvals enforced for sensitive changes.
- [ ] GitOps/CD identity patches only designated resources/namespaces.
- [ ] Generated config/CRD revisions/hashes traceable to change tickets.
- [ ] Config files update atomically; deployment logs leak no credentials.
- [ ] Canary/reload/rollback plan ready before merging production changes.

### 19.5. Rotation, Availability, and Data Consistency

- [ ] Complete secret inventory: source, consumers, auth scope, version, expiry.
- [ ] Token/CA rotations plan overlap when backends support it.
- [ ] Old credentials not revoked before canary/new consumers PASS unless urgent security incident.
- [ ] Secret mounts/reloads/rollouts match actual mechanics without assuming hot-reload everywhere.
- [ ] OAuth2 rotations tested across a full token-refresh window.
- [ ] TLS cert/key pairs and CA chains verified for SAN/expiry/hostname.
- [ ] Per-replica HA rollouts verify Secret versions/config revisions.
- [ ] `up`/scrape samples/`lastError` return to baseline.
- [ ] Remote-write queues/failed samples/backend arrival match the right tenant.
- [ ] Alertmanager routing and notification receivers match the environment.
- [ ] Local `up=1` is never cited as proof of remote write success.
- [ ] If old token is revoked, rollback plans issue a new credential rather than restoring the old token.
- [ ] Data gaps/alert gaps are never assumed automatically backfilled after rollback.

### 19.6. Data Security and Auditing

- [ ] No passwords/tokens/PII in metric labels, exemplars, logs, or dashboards.
- [ ] `remote_write.url`/proxy/tenant governed by allowlist/egress policies.
- [ ] Permissions to edit Monitors/file SD/target selectors restricted.
- [ ] URL editors cannot read raw credentials unless explicitly approved.
- [ ] Secret manager/IdP/Kubernetes audit logs capture principal/version/timestamp without plaintext.
- [ ] Audit/config/Helm history protected against deletion by actors who can edit evidence.
- [ ] Incident records never attach `kubectl get secret -o yaml` or full sensitive configs.
- [ ] If a secret ever touched Git/history/CI, revocation/rotation and security incident assessment performed.
- [ ] Backups/snapshots/remote copies follow data-governance policies.
- [ ] Rollbacks preserve token revocation and destination/tenant integrity.
- [ ] Prod changes include approver/owner and UTC closeout evidence.
- [ ] Synthetic/out-of-band monitoring detects if Prometheus itself goes down.

### 19.7. Quick Decision Matrix

| Situation | First Thing to Verify | Contraindication |
|---|---|---|
| `${CLUSTER}` remains in loaded config | Render source/overlay + validation | Manual runtime edit bypassing Git |
| ConfigMap changed but loaded config is old | Reconcile/mount/reload/`subPath` | Restarting all HA replicas |
| Secret changed but token stays old | Projection method, client reload | Printing token to logs |
| `up=0` HTTP 401/403 | Credential version/scope/target | Disabling auth |
| TLS verify failure | CA/cert/SAN/Secret rotation | Disabling TLS verification |
| Staging data in prod backend | URL/tenant/external labels | Coloring dashboard zero |
| Remote queue grows while local UP | Remote auth/endpoint/queue | Baselessly changing recording rules |
| Helm history contains token | Rotate/incident + storage ACL | Deleting only from current values |
| Operator Monitor uses arbitrary token file | Secret selectors/RBAC/admission | Broadening SA permissions |
| Rollback references revoked secret | Reissue/IdP recovery | Retrying old token endlessly |
| Alert pages wrong team | Alertmanager receiver/env labels | Disabling all alerting |
| Counter/SLI wrong after label migration | Metric contract/query layer | Immediately blaming tokens |
| File permissions error | UID/GID/ACL/mount | `chmod 777` |
| One HA replica sends to wrong tenant | Per-replica loaded config | Checking Grafana via LB only |

**Summary:** Shared templates reduce drift, provided **environment values** come from controlled sources and **secret values** stay out of repos and rendered artifacts. The right workflow is **validated rendering → Secret projection → reload/rollout → verification of Targets/rules/remote destinations → audit/rollback**. Never treat valid YAML, Pod Ready, or `up=1` as proof that credentials are safe and data reaches the right tenant.

## 20. References and Version Scope

The following sources are official documentation or specifications for the platforms discussed. When implementing, verify against your **actual Prometheus/Operator/Kubernetes/Helm versions** and enterprise security policies.

1. [Prometheus — Configuration: `scrape_configs`, `remote_write`, HTTP auth fields, and file references](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
2. [Prometheus — Command-line flags: `config.file`, `web.config.file`, lifecycle, and reload](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
3. [Prometheus — Management API: health, ready, reload](https://prometheus.io/docs/prometheus/latest/management_api/)
4. [Prometheus — HTTPS and authentication: `web.config.file`, TLS, bcrypt hashes](https://prometheus.io/docs/prometheus/latest/configuration/https/)
5. [Prometheus — Basic Auth guide](https://prometheus.io/docs/guides/basic-auth/)
6. [Prometheus — Getting Started: configuration reload](https://prometheus.io/docs/prometheus/latest/getting_started/)
7. [Prometheus — Configuring recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
8. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
9. [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/)
10. [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
11. [Prometheus — HTTP API targets, config, query](https://prometheus.io/docs/prometheus/latest/querying/api/)
12. [Prometheus — Data model, labels, and series identity](https://prometheus.io/docs/concepts/data_model/)
13. [Prometheus — Naming best practices and cardinality](https://prometheus.io/docs/practices/naming/)
14. [Prometheus — Remote Write tuning and performance](https://prometheus.io/docs/practices/remote_write/)
15. [Prometheus — Security model](https://prometheus.io/docs/operating/security/)
16. [Prometheus Operator — API reference (Secret selectors, ServiceMonitor, `arbitraryFSAccessThroughSMs`)](https://prometheus-operator.dev/docs/api-reference/api/)
17. [Prometheus Operator — RBAC](https://prometheus-operator.dev/docs/platform/rbac/)
18. [Prometheus Operator — Troubleshooting](https://prometheus-operator.dev/docs/platform/troubleshooting/)
19. [Kubernetes — Secrets: security practices, volumes, env vars, update limitations](https://kubernetes.io/docs/concepts/configuration/secret/)
20. [Kubernetes — ConfigMaps: updates, environment variables, `subPath`](https://kubernetes.io/docs/concepts/configuration/configmap/)
21. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
22. [Kubernetes — Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/)
23. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
24. [Helm — Values Files and Template Rendering](https://helm.sh/docs/chart_template_guide/values_files/)
25. [Kubernetes — Kustomize declarative resource management](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/)
26. [Secrets Store CSI Driver — Documentation](https://secrets-store-csi-driver.sigs.k8s.io/)
27. [External Secrets Operator — Documentation](https://external-secrets.io/latest/)
28. [SOPS — Encrypted file editing and GitOps workflow](https://getsops.io/)

**Version Note (2026-12-06):** Prometheus HTTP configuration fields, startup flags, Operator Secret selectors/CRD behavior, and Kubernetes Secret refresh semantics may vary by version. Do not assume raw `${ENV_VAR}` in `prometheus.yml` expands automatically. Web config is documented as read on each HTTP request, while main config and secret-backed outbound clients have separate reload/caching behaviors; verify in your target environment. All YAML, `example.invalid` domains, paths, `kubectl` commands, Helm snippets, and API calls in this lesson are **instructional examples**, contain no real credentials, and were not executed against production Prometheus/Kubernetes systems while authoring this lesson.
