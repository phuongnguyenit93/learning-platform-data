# Credentials for Service Discovery, remote_write, and remote_read

A team deploys Prometheus to monitor applications in Kubernetes and push data to a centralized metrics store. They see scrape targets turn `DOWN`, the remote write backlog grow, and when enabling `remote_read`, queries for historical data return no results. They try using **one shared API token** across all configurations, thinking "Prometheus only needs to log in once." Not only does this fail to fix the root cause, it creates risk: the token may be granted excessive privileges, leaked via URLs/logs, or accidentally sent to another service.

To handle this properly, you must identify **who calls which API, via which protocol/method, using which identity, and with what permissions**. Prometheus may access a **service discovery API** to learn targets, call **each target's metrics endpoint** to scrape, then **POST samples** to a remote-write receiver or **read data** from a remote-read service. These four network relationships can use **four separate credentials and four separate authorization mechanisms**.

This lesson belongs to the **Security** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module: operating Prometheus from time-series metrics, scraping, discovery, and relabeling to PromQL, rules, TSDB, Grafana, performance, and cardinality. The focus is strictly on **credentials for service discovery, `remote_write`, and `remote_read`**; web UI security is mentioned only to distinguish client/server roles, not to replace the topic.

**Core rule:** **authentication** establishes *who you are*; **authorization** restricts *what you may do*; **TLS** protects the channel and verifies server identity (optionally adding a client certificate); **tenant/label scope** determines *which data is accessible*. HTTP 200 or `up=1` on one hop **does not prove** the other hops are properly authorized.

## 1. Learning Objectives

After studying this lesson, you can:

1. Trace credential paths and distinguish the **service-discovery API**, **scrape target**, `remote_write`, and `remote_read`.
2. Select and configure **Basic Auth**, **Bearer token/Authorization header**, **OAuth2 client credentials**, and **TLS/mTLS** where supported by endpoints.
3. Use `credentials_file`, `password_file`, `client_secret_file`, `ca_file`, `cert_file`, and `key_file` safely.
4. Assign Kubernetes ServiceAccount/RBAC permissions properly for service discovery, avoiding `cluster-admin` for Prometheus.
5. Distinguish cloud discovery credentials (e.g., AWS IAM role) from credentials signing **SigV4 `remote_write`**.
6. Design separate **write-only** and **read-only** permissions for remote storage along with tenant scope.
7. Explain why `required_matchers`, `filter_external_labels`, relabeling, and `honor_labels` **are not security barriers replacing RBAC/tenant auth**.
8. Plan provisioning, mounting, reloading, rotation, revocation, access checks, and auditing of credentials without exposing values.
9. Diagnose 401, 403, TLS x509 errors, timeouts, 404/405, OAuth2 failures, remote-write backlogs, and empty `remote_read` queries.
10. Build a verified deployment runbook, rollback plan, and alerts for all three access paths.

## 2. Four Different "HTTP Clients" Inside One Prometheus

```mermaid
flowchart TB
    P["Prometheus Server / Agent"] -->|"① GET/list/watch with SD identity"| SD["Service discovery API"]
    SD -->|"Returns target metadata and addresses"| P
    P -->|"② GET /metrics with scrape identity"| EX["Application/exporter"]
    EX -->|"Exposition response"| P
    P -->|"③ POST PRW with write identity"| WR["Remote-write ingest endpoint"]
    P -->|"④ POST remote-read with read identity"| RD["Remote-read query endpoint"]
    P --> TSDB["Local TSDB/WAL (Server mode)"]
```

In practice, `remote_write` reads samples from the local WAL/queue stream, while `remote_read` is invoked based on query demand and configuration; the two requests go to **two API endpoints** that may belong to the same provider yet have **different access permissions**.

| Hop | HTTP Caller | Auth Source | Least Privilege |
|---|---|---|---|
| ① SD | Prometheus → Kubernetes/HTTP SD/cloud API | ServiceAccount token, HTTP token/OAuth, IAM role... | **Read/list/watch** metadata needed for discovery |
| ② Scrape | Prometheus → target `/metrics` | Basic/Bearer/mTLS per job | Read metrics only on permitted endpoints |
| ③ Remote write | Prometheus → receiver | Bearer/OAuth2/Basic/SigV4/identity provider | **Ingest/write** into the right workspace/tenant |
| ④ Remote read | Prometheus → read endpoint | Bearer/OAuth2/Basic/mTLS per service | **Query/read** matching tenant/series policy |

**Common mistake:** a valid token for reading the Kubernetes API does not mean an exporter at `https://service:9443/metrics` accepts that token. Conversely, a bearer token for reading `/metrics` does not grant permission to list pods via `kubernetes_sd_configs`.

### 2.1. The Inbound Direction Also Needs Security, But Is a Different Problem

Prometheus has an **HTTP server** serving the UI, `/api/v1/query`, `/metrics`, and optionally ingest endpoints depending on flags. To protect **users or Grafana accessing Prometheus**, configure `--web.config.file` with TLS/Basic Auth or use a reverse proxy/SSO. This configuration **does not supply credentials for outgoing `remote_write`/`remote_read`**. Client and server roles are not interchangeable. Both sides must be secured for production deployments.

### 2.2. "Remote" Has Two Data Directions

```text
remote_write:
  local samples ──POST WriteRequest──► remote ingest

remote_read:
  PromQL query engine ──POST ReadRequest──► remote read backend
                                    ◄── ReadResponse
```

`remote_read` **is not** a remote Prometheus `/api/v1/query` and is not a Grafana datasource URL. It uses the **Prometheus Remote Read protocol** (in supported configs/backends). Do not set `remote_read.url: https://prometheus-b/api/v1/query`, as the two endpoints do not exchange the same payload.

## 3. Authentication ≠ Authorization ≠ Transport Protection

| Concept | Question | Examples |
|---|---|---|
| Authentication | Which identity is the client? | Bearer token, OAuth2 access token, mTLS client certificate |
| Authorization | What is this identity allowed to do? | Kubernetes `get/list/watch pods`; backend ingest-only/read-only |
| TLS server verification | Are we really talking to the authorized server? | TLS CA, hostname/SAN, and `server_name` |
| mTLS client verification | Does the server verify the client via certificate? | `cert_file` + `key_file` and server trust store |
| Network policy | Where are connections allowed to go? | Egress only to SD APIs, exporters, and storage endpoints |
| Tenant isolation | Which workspace/tenant does the data belong to? | Tenant-bound API key, proxy checking tenant header, backend RBAC |
| Audit | Who accessed or was denied, and when? | Auth logs, SD failures, remote write/read request logs |

### 3.1. Basic Auth Is Only Safe with TLS

HTTP Basic Auth transmits credentials as **Base64 in the Authorization header**, which is not password encryption. Over HTTP without TLS, any component observing traffic in transit can recover credentials. **Never use Basic Auth over plaintext HTTP on untrusted networks.**

### 3.2. A Bearer Token Is Power in the Hands of Whoever Holds It

`Authorization: Bearer TOKEN` grants permissions matching the token's scope; anyone holding the token can impersonate the client until it expires or is revoked. Tokens **do not belong in metric labels, URL query strings, or logs**. Issue **distinct tokens per environment/function** with short TTLs where possible.

### 3.3. mTLS Can Replace or Supplement Tokens

mTLS uses a client certificate/key for the server to authenticate the caller while TLS authenticates the server. mTLS proves the client holds a valid private key, yet **authorization is still enforced by the server**: a valid certificate does not automatically grant access to every tenant. Evaluate certificate SAN/subject mapping, CA trust, expiry, revocation, and rotation.

## 4. HTTP Authentication Fields in Prometheus

Prometheus reuses HTTP client configuration across multiple sections, including scrape jobs, certain service discovery integrations, `remote_write`, and `remote_read`.

| Mechanism | Main YAML | When Used |
|---|---|---|
| Basic | `basic_auth.username`, `password_file` | Endpoint uses username/password |
| Bearer/Authorization | `authorization.type`, `credentials_file` | API token/Bearer, or occasionally custom Authorization types |
| OAuth2 | `oauth2.client_id`, `client_secret_file`, `token_url`, `scopes` | Client dynamically fetches access tokens via client credentials |
| TLS trust | `tls_config.ca_file`, `server_name` | Server uses an internal CA or custom hostname |
| mTLS | `tls_config.cert_file`, `key_file` | Server requires a client certificate |
| Cloud IAM | `sigv4` (remote write if supported), cloud SD credentials | Cloud endpoint uses request signing/identity |

### 4.1. `basic_auth` Uses a File Instead of an Inline Password

```yaml
# Valid HTTP client config snippet when endpoint requires Basic.
basic_auth:
  username: prom-reader
  password_file: /etc/prometheus/secrets/discovery-basic-password
```

Do not write:

```yaml
# ANTI-EXAMPLE ONLY: never commit secrets in YAML.
basic_auth:
  username: prom-reader
  password: super-secret-password
```

`password` and `password_file` are **mutually exclusive**; in versions supporting `username_file`, `username` and `username_file` are also mutually exclusive. The file must be readable by the Prometheus process (not merely mounted in Pod YAML).

### 4.2. `authorization.credentials_file` for Bearer

```yaml
authorization:
  type: Bearer
  credentials_file: /etc/prometheus/secrets/storage-write-token
```

The file should contain **only the raw token value**, without the `Bearer ` prefix. Prometheus constructs the Authorization header according to `type`. Putting `Bearer xxx` inside the file can yield `Authorization: Bearer Bearer xxx`, which the server rejects.

### 4.3. `oauth2`: Fetching Tokens Instead of Holding a Static Bearer

```yaml
oauth2:
  client_id: prometheus-sd
  client_secret_file: /etc/prometheus/secrets/sd-oauth-client-secret
  token_url: https://idp.example.internal/oauth2/token
  scopes:
    - discover.read
```

Prometheus requests a token using a version-supported OAuth2 flow and sends the access token on requests. **The token URL and service API URL are two separate endpoints**; the client needs network/TLS trust to **both**. If the OAuth token carries the wrong audience/scope, token acquisition may succeed while the API returns 403.

### 4.4. Do Not Mix Multiple Auth Methods on One Client

`basic_auth`, `authorization`, and `oauth2` are subject to mutual-exclusion rules in the current Prometheus schema; do not enable all three to "try which one works." For `remote_write`, `sigv4`/`azuread` carry similar constraints; check **exact version documentation** and `promtool check config`. If an endpoint requires two distinct layers (e.g., proxy mTLS + backend token), that is a deliberate design configured explicitly in both places.

### 4.5. Fields Change Across Versions

Older Prometheus releases used `bearer_token_file` or cloud-specific fields; newer releases prefer `authorization.credentials_file` inside `http_config`. **Never copy modern YAML onto an older binary assuming validity.** Always run `prometheus --version`, `promtool --version`, and validate with a compatible binary.

## 5. TLS Client Config: Three Distinct Goals

```yaml
# TLS client settings inside an HTTP client config.
tls_config:
  ca_file: /etc/prometheus/certs/internal-root-ca.pem
  cert_file: /etc/prometheus/certs/prometheus-client.pem
  key_file: /etc/prometheus/secrets/prometheus-client.key
  server_name: sd-api.example.internal
  min_version: TLS12
```

- `ca_file` is the trusted CA to **verify the server's certificate**.
- `cert_file` + `key_file` are **client credentials** for mTLS, needed only when the server requires them.
- `server_name` specifies the hostname for verification/SNI when the target address differs from the certificate name; it does not fix expired certs or wrong CAs.
- `min_version` and cipher/TLS policies must align with server capabilities; never lower to insecure TLS versions to bypass errors.

**Never use `insecure_skip_verify: true` in production** to "fix" x509 errors. Doing so skips server identity verification and risks sending API tokens or sensitive metrics to a spoofed endpoint.

### 5.1. Common Name, SAN, and Endpoint DNS

If the URL is `https://10.1.2.3:8443` while the certificate only has SAN `sd-api.example.internal`, TLS verification fails. Fix this by using DNS recognized by the certificate, issuing a certificate with the right SAN, or setting an intentional `server_name` when design permits; **never disable certificate verification**.

### 5.2. TLS Does Not Solve Tenant Authorization

You can establish a valid TLS connection to a receiver yet get 403 because a write-only token lacks scope, a workspace header is missing, or the OAuth audience is wrong. Conversely, HTTP 200 succeeding because the server accepts an overly broad token is still a security issue requiring remediation.

## 6. Secret Material: Why Use Files Instead of Plaintext

A secret can leak in:

- Unencrypted Git repositories/Helm values.
- Inline Prometheus configs and their backups.
- PodSpec environment variables and process debug dumps.
- URLs with `?token=...` in configs/API logs/proxy access logs.
- Shell history if running `curl -H 'Authorization: Bearer ...'`.
- `kubectl describe`/CI logs or accidentally printing files in test outputs.
- Kubernetes Secret objects with overly broad RBAC read permissions.

**Prefer** a secrets manager/identity provider or Secrets mounted as **read-only files** with tight permissions, avoiding raw values in args or labels. Do not assume "Prometheus masks secret fields in status/config" means every placement is safe: only **fields defined as secret** receive masking. Service discovery metadata and series labels are never safe places for secrets.

### 6.1. Name Files by Permission, Not by Person

```text
/etc/prometheus/secrets/
├── sd-http-bearer-token        # discover.read
├── sd-oauth-client-secret      # discover.read
├── scrape-exporter-token       # metrics.read
├── remote-write-token          # metrics.ingest
└── remote-read-token           # metrics.query
```

These paths illustrate **file naming**, not a requirement to create five secrets for every deployment. Pick only what endpoints actually need. **Never reuse a remote-write token as a remote-read token** merely because the receiver shares the same domain.

### 6.2. Linux File Permissions Are a Defense Layer

Example policy:

```text
Owner/group: service identity running Prometheus
Read access: only the authorized process
Writable: do not let Prometheus modify secrets at runtime
Mount: read-only, restricted to required Pod/container
Backups: encrypted with access controls
```

In Kubernetes, file permissions also depend on `securityContext`, projected Secret volumes, filesystem groups, and CSI driver mount behavior. **Never recommend `chmod -R 777`** when encountering permission denied.

## 7. Least-Privilege Matrix for the Three Integrations

| Integration | Example Identity | Permitted | Should Not Have |
|---|---|---|---|
| Kubernetes SD | SA `prom-discovery` | `get/list/watch` required Pods/Services/EndpointSlices | `create/update/delete` Secrets/Pods, `cluster-admin` |
| HTTP SD | Token `sd-reader` | GET endpoint returning target list | Modify/delete targets or admin API |
| EC2 SD | IAM role `prom-ec2-discovery` | `DescribeInstances` and minimal metadata reads | EC2 stop/start/modify, S3 write |
| Exporter scrape | `scrape-reader` | GET `/metrics` on permitted instances | Modify exporter config/admin endpoints |
| Remote write | Token `metrics-ingestor` | POST write samples to the right tenant | Query/read other tenants, delete series |
| Remote read | Token `metrics-querier` | Read series under tenant/series policy | Ingest/write, administration |

**Specificity depends on the backend.** A product might offer only a single shared read/write token by design; when so, document the limitation, minimize network exposure, isolate tenants, and avoid promising read/write isolation the backend lacks. With Kubernetes RBAC, Roles/ClusterRoles must match **the discovery role and namespace scope**.

## 8. Kubernetes Service Discovery: Use a ServiceAccount Instead of an Admin Token

When Prometheus runs **inside Kubernetes** and `kubernetes_sd_configs` omits an explicit API server, Prometheus can use in-cluster config: the API server from Pod environment, CA, and ServiceAccount token mounted at `/var/run/secrets/kubernetes.io/serviceaccount/`. The Kubernetes API authenticates the token and enforces RBAC.

```mermaid
flowchart LR
    POD["Prometheus Pod\nServiceAccount: prom-discovery"] -->|"Bearer SA token + TLS"| API["Kubernetes API server"]
    API -->|"RBAC get/list/watch: Pods in namespace shop"| RES["Pod metadata / target list"]
    POD -->|"GET /metrics per scrape job"| APP["Application Pods"]
```

**These are two separate permissions:** the SA token accesses the **Kubernetes API**, while scraping `/metrics` uses the **scrape job's** HTTP client config. If exporters guard `/metrics` with separate mTLS/tokens, configure that on the job as well.

### 8.1. Dedicated ServiceAccount

```yaml
# Namespace monitoring (created by platform team).
apiVersion: v1
kind: ServiceAccount
metadata:
  name: prom-discovery
  namespace: monitoring
automountServiceAccountToken: true
```

Prometheus Pod usage:

```yaml
# Pod spec excerpt only.
spec:
  serviceAccountName: prom-discovery
  automountServiceAccountToken: true
```

Modern Kubernetes typically issues **projected, bound, short-lived ServiceAccount tokens** that rotate automatically (via TokenRequest). Avoid creating static long-lived SA token Secrets or copying admin tokens from a workstation. If Pod/ServiceAccount sets `automountServiceAccountToken: false` without mounting an alternate projected token, in-cluster discovery can fail.

### 8.2. Read-Only RBAC for Pods in a Specific Namespace

Example where Prometheus runs in `monitoring` and discovers only **Pods in namespace `shop`**:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prom-discover-pods
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: prom-discover-pods-binding
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: prom-discovery
    namespace: monitoring
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: prom-discover-pods
```

Do not grant `secrets`, `create`, `update`, `delete`, or `*` when only pod metadata reads are needed. If using `role: endpointslice` or `role: service`, add the matching resource and `apiGroup`; **a Pods-only Role is not enough** to discover EndpointSlices.

### 8.3. Prometheus Config for Kubernetes Pod SD

```yaml
scrape_configs:
  - job_name: shop-pods
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: [shop]
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep
```

This config selects Pods with the scrape annotation; it **does not authenticate exporters**. Moreover, namespaces/annotations are editable by users permitted by the Kubernetes API; if an actor can edit Pod annotations or target addresses, they can **steer Prometheus scrapes to another target** within network reach.

**Therefore:** govern who can create/modify Pods, namespaces, annotations, and relabeling, paired with egress firewalls/NetworkPolicies. Never trust SD metadata as secret-bearing routing input.

### 8.4. Verify RBAC (Without Printing Tokens)

```bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:monitoring:prom-discovery \
  -n shop

kubectl auth can-i watch pods \
  --as=system:serviceaccount:monitoring:prom-discovery \
  -n shop

kubectl auth can-i get secrets \
  --as=system:serviceaccount:monitoring:prom-discovery \
  -n shop
```

Expect **yes** for list/watch pods, **no** for get secrets with the sample Role (unless another role grants it). `--as` works only if the caller has **impersonate** permission; a `Forbidden` error from lacking impersonation **does not prove the SA lacks permission**. Supplement with integration tests/in-cluster status under proper privileges.

### 8.5. Single-Namespace RBAC vs. Cluster-Wide Permissions

If Prometheus must discover Pods across **all namespaces**, you need RoleBindings in multiple namespaces or a ClusterRole/ClusterRoleBinding; that widens readable metadata. Prefer a namespace allowlist when business needs allow. For `endpointslice`, you need `discovery.k8s.io` and `endpointslices`; for `nodes`, cluster-scoped permissions are needed.

## 9. Kubernetes API 401/403 Is Not Exporter `up=0`

In normal operation:

1. The Prometheus SD watcher sends a request to the Kubernetes API.
2. The API authenticates the SA token.
3. RBAC allows or denies list/watch.
4. Prometheus receives targets and scrapes each exporter.

If the token is missing/expired, the API may return **401 Unauthorized**; if the SA is recognized yet RBAC denies it, usually **403 Forbidden**. The target list may become incomplete or stale. `up==0` **is not guaranteed** for targets that SD stops returning; some series simply drop out of discovery/go stale.

### 9.1. Ordered Diagnosis

```text
Kubernetes SD missing new targets
  ↓
Check Service Discovery status/logs (do not print token)
  ↓
Check which SA the Pod uses, is projected volume mounted?
  ↓
Check CA/API server DNS/network
  ↓
401? -> token/issuer/audience/expiry
403? -> RBAC verbs/resources/namespaces
  ↓
If targets exist, inspect relabeling / scrape auth separately
```

When the Kubernetes watcher fails due to RBAC, scrapes against **previously discovered** targets may still look fine for a while depending on lifecycle. Thus, monitor **SD refresh/watch errors and expected target inventory**, not only `up`.

## 10. HTTP Service Discovery: Authenticate Right at `http_sd_configs`

Prometheus supports HTTP SD: periodically issuing GET to an endpoint returning a JSON target list. Do not use the HTTP SD token as the credential for the targets themselves without a clear reason.

```yaml
scrape_configs:
  - job_name: inventory-node-exporters
    http_sd_configs:
      - url: https://sd-api.example.internal/prometheus/targets
        refresh_interval: 1m
        authorization:
          type: Bearer
          credentials_file: /etc/prometheus/secrets/sd-http-bearer-token
        tls_config:
          ca_file: /etc/prometheus/certs/sd-root-ca.pem
          server_name: sd-api.example.internal

    # These HTTP settings apply to exporter targets, NOT the HTTP SD API.
    scheme: https
    metrics_path: /metrics
    tls_config:
      ca_file: /etc/prometheus/certs/exporter-root-ca.pem
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/scrape-exporter-token
```

**The two `authorization` blocks serve two different purposes:**

- Inside `http_sd_configs`, the token reads **the list of targets**.
- At the `scrape_configs` level, the token reads **`/metrics` from each target**.

The SD endpoint might return JSON:

```json
[
  {
    "targets": ["node-a.example.internal:9100", "node-b.example.internal:9100"],
    "labels": { "environment": "production", "service": "nodes" }
  }
]
```

This is valid HTTP SD JSON format. **Never embed tokens in JSON/labels** and never use URLs containing `?api_key=...`. HTTP SD GET expects HTTP 200, `Content-Type: application/json`, and proper JSON structure; passing auth with an invalid schema still prevents SD from updating targets.

### 10.1. OAuth2 for HTTP SD

If the SD API uses OAuth2 client credentials:

```yaml
http_sd_configs:
  - url: https://inventory.example.internal/api/prometheus
    refresh_interval: 1m
    oauth2:
      client_id: prom-inventory-reader
      client_secret_file: /etc/prometheus/secrets/sd-oauth-client-secret
      token_url: https://idp.example.internal/oauth2/token
      scopes: [inventory.read]
    tls_config:
      ca_file: /etc/prometheus/certs/inventory-root-ca.pem
```

This is only a `scrape_config` snippet; `oauth2` inside **HTTP SD** does not turn exporter scraping into an OAuth client. When token requests fail, check HTTPS to the IdP, client secret, scopes/audience, and clock skew before changing relabeling.

### 10.2. File-Based SD Does Not Use HTTP Credentials

`file_sd_configs` reads targets from local files and makes no HTTP requests itself. Therefore, do not put `authorization` inside `file_sd_configs` to "protect the file"; use filesystem ownership/permissions and govern the component writing the file. If an untrusted actor can edit the target list file, they can point Prometheus at arbitrary endpoints; treat it as a **scrape control source**, not harmless data.

## 11. Cloud Service Discovery: Identity per Provider API

There is no single token across all `*_sd_configs`:

| SD Backend | Typical Mechanism | Required Permissions |
|---|---|---|
| AWS EC2 SD | IAM instance role, IRSA/workload identity, profile/SDK credential chain | `ec2:DescribeInstances` and minimal metadata/region reads |
| Kubernetes SD | ServiceAccount token + API RBAC | `get/list/watch` on resources matching role |
| HTTP SD | Basic, Bearer, OAuth2, mTLS | GET read-only discovery endpoint |
| Consul/Nomad SD | API token/ACL per integration | Read services/targets within scope |
| File SD | Local file/volume permissions | Read target list, no write |
| DNS SD | DNS resolver/network trust | No default API bearer credential for DNS lookups |

### 11.1. IAM Role Instead of Static Access Keys in EC2 Discovery

```yaml
scrape_configs:
  - job_name: aws-ec2-exporters
    ec2_sd_configs:
      - region: eu-west-1
        port: 9100
        filters:
          - name: tag:PrometheusScrape
            values: ["true"]
    relabel_configs:
      - source_labels: [__meta_ec2_private_ip]
        action: replace
        target_label: instance_ip
```

With an AWS role/identity supplied to the process, `ec2_sd_configs` uses the AWS credential chain without writing access keys into YAML. An EC2 metadata filter **does not replace IAM permissions**. Separate the IAM role for SD `DescribeInstances` from the **`remote_write` SigV4 signer** if your organization separates permissions; the same role may be used if architecture dictates, provided you understand the blast radius.

### 11.2. Do Not Copy Cloud API Tokens into Labels

Prometheus **does not treat service discovery metadata as secret**; it can appear in status APIs, targets UI, and logs. Never use an `api_key` discovery tag or custom label to "attach a token" for exporters. Supply tokens via `authorization`/`basic_auth`/`oauth2` fields or dedicated credential providers, never via `relabel_configs` creating labels.

## 12. Remote Write: Permission to **Write Samples** and Receiver Quotas

`remote_write` sends samples from Prometheus to a remote backend; **outbound client authentication** must be configured on **each remote write destination**.

```yaml
global:
  external_labels:
    cluster: prod-eu-1
    replica: a

remote_write:
  - name: central-metrics
    url: https://metrics-write.example.internal/api/v1/write
    remote_timeout: 30s
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    tls_config:
      ca_file: /etc/prometheus/certs/remote-storage-root-ca.pem
      server_name: metrics-write.example.internal
    queue_config:
      capacity: 10000
      max_shards: 10
```

**Permission goal:** the token should only ingest/append metrics into workspace/tenant **prod-eu-1**, with no permission to delete or query full histories. `queue_config` handles buffering/throttling, **not access control**.

### 12.1. Remote Write Receiver Is POST, Not `/api/v1/query`

```text
Prometheus sender
  -> HTTP POST Remote Write protobuf + compression
  -> remote backend write endpoint
  -> receives samples, validates tenant, rate limits/quotas, returns status
```

Backend URLs/paths vary by product (e.g., `/api/v1/write`, `/api/v1/push`, or vendor-specific endpoints). Never copy a Prometheus receiver path to Mimir/Cortex/Thanos Receive/managed services without checking docs. HTTP 200 on `/api/v1/query` does not prove permission to write samples.

### 12.2. Bearer Auth Is Not SigV4

A remote backend may require **AWS SigV4** and reject static Bearer tokens. In that case configure `sigv4` **instead of** `authorization`, never both:

```yaml
# Example for a remote-write backend using AWS SigV4/APS;
# addresses and IAM permissions depend on actual account/workspace.
remote_write:
  - name: aws-aps
    url: https://aps-workspaces.eu-west-1.amazonaws.com/workspaces/ws-EXAMPLE/api/v1/remote_write
    sigv4:
      region: eu-west-1
      service_name: aps
```

**Never put AWS access keys/secret keys directly in YAML.** Prefer IAM roles/workload identities/temporary credentials via the AWS SDK chain. The IAM policy for Managed Service for Prometheus needs matching write permission (e.g., `aps:RemoteWrite`) scoped to the right workspace resource; EC2 Describe permission for SD **does not grant** this automatically.

### 12.3. Multiple Write Endpoints Need Separate Credentials

```yaml
remote_write:
  - name: tenant-a
    url: https://rw-a.example.internal/api/v1/write
    authorization:
      credentials_file: /etc/prometheus/secrets/tenant-a-write-token

  - name: tenant-b
    url: https://rw-b.example.internal/api/v1/write
    authorization:
      credentials_file: /etc/prometheus/secrets/tenant-b-write-token
```

**Do not allow a tenant A token to work on tenant B** if the backend supports isolation. If a proxy requires a tenant header like `X-Scope-OrgID`, the header **is not authentication by itself**: only the server/proxy decides whether to trust client-sent headers. Tenant security cannot exist merely by setting an arbitrary header in YAML without receiver-side authz verification.

## 13. Remote Write with OAuth2 Client Credentials

If the central receiver only accepts OAuth2 access tokens, configure it on the **specific destination**:

```yaml
remote_write:
  - name: metrics-production
    url: https://ingest.example.internal/prometheus/write
    oauth2:
      client_id: prom-writer-prod
      client_secret_file: /etc/prometheus/secrets/remote-write-oauth-secret
      token_url: https://idp.example.internal/oauth2/token
      scopes: [metrics.write]
    tls_config:
      ca_file: /etc/prometheus/certs/central-root-ca.pem
```

This flow involves **at least two HTTP destinations**: the IdP issuing tokens and the receiver ingesting samples. Check:

1. Can the client reach both **`token_url` and `url`** over the network?
2. Does the IdP recognize `client_id` and a non-expired secret?
3. Does the access token carry the **audience, scope, and tenant** allowed by the backend?
4. Are server TLS certs/hostnames valid at both endpoints?
5. Do token refreshes happen on time and emit warnings on failure?

**Do not mix `oauth2` with `authorization` in the same remote write config.** An HTTP 200 token response does not prove the ingest backend accepts that token; inspect queue metrics and backend sample readback.

### 13.1. OAuth Client Secret Is Not the Final Token

`client_secret_file` stores the **client credential** used to request tokens; `authorization.credentials_file` stores the **direct credential value** placed in the HTTP Authorization header. These are **two distinct management models**. Never point both at the same file expecting the application to guess its contents.

### 13.2. HTTP Redirects When Sending Auth

If `remote_write.url` or `http_sd_configs.url` redirects to another domain, inspect proxy policies for forwarding Authorization headers, TLS/SNI, and backend identity. For endpoints carrying credentials, prefer the **canonical final URL** and consider `follow_redirects: false` to catch unintended routing changes:

```yaml
remote_write:
  - name: strict-ingest
    url: https://ingest.example.internal/api/v1/write
    follow_redirects: false
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-write-token
```

Do not treat a redirect as "auth success" just because HTTP 302 was returned. Require **evidence that samples were ingested** at the final destination. Some setups legitimately require redirects; design the trust boundary explicitly rather than blocking blindly.

## 14. Remote Read: Permission to **Query Data**, Not Permission to Scrape

`remote_read` lets Prometheus Server fetch samples from remote storage for queries/intervals requested by the query engine. It does not run `GET /metrics`, does not use `scrape_configs` bearer tokens, and **does not use the `/api/v1/query` URL**.

```yaml
remote_read:
  - name: historical-store
    url: https://metrics-read.example.internal/api/v1/read
    remote_timeout: 1m
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-read-token
    tls_config:
      ca_file: /etc/prometheus/certs/remote-storage-root-ca.pem
      server_name: metrics-read.example.internal
    read_recent: false
```

**Token permission:** read metric series for authorized users within a specific tenant; **do not** grant ingest/delete/admin unless needed. If Grafana connects to this Prometheus, users allowed to query Prometheus can **indirectly trigger `remote_read`**. Thus, a broad `remote_read` token combined with an open Prometheus HTTP query endpoint significantly expands blast radius.

### 14.1. `read_recent` and `remote_timeout` Are Not Authorization

- `read_recent: false` by default restricts remote reads to ranges outside recent windows assumed covered by local TSDB; it is a **routing/query-coverage decision**.
- `remote_timeout: 1m` caps request duration, not read permissions.
- `filter_external_labels` and `required_matchers` adjust query routing to the remote backend, **not backend authorization**.

Do not treat `read_recent: false` as a "sensitive-data barrier," since users can still query time ranges routed remotely.

### 14.2. `required_matchers` Does Not Replace RBAC or Tenant Isolation

```yaml
remote_read:
  - url: https://metrics-read.example.internal/api/v1/read
    required_matchers:
      environment: production
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-read-prod-token
```

`required_matchers` causes Prometheus to route to the remote read endpoint only when selectors satisfy the required matchers, per config semantics. It **does not** make the backend reject users attempting to query another tenant via another path. Permission to **read the right tenant** must be authenticated and enforced **on the receiver/proxy side**. Likewise, `filter_external_labels` is not a tenant ACL.

### 14.3. Remote Read Can Trigger Expensive and Broad Queries

Prometheus Security Model warns that queries via `remote_read` can force a remote backend to execute complex queries, even when backed by another database. If many Grafana/PromQL users can query a Prometheus whose `remote_read` token is overly privileged, they can read excess data or generate heavy load.

**Mitigation:** protect Prometheus's query API with proper authentication/authorization (usually a reverse proxy/tenant isolation), issue minimal `remote_read` tokens, cap backend query concurrency/timeouts, and apply quotas and audits. Grafana dashboard permissions **do not equal data source permissions by default**.

### 14.4. The Remote Read Receiver Must Support the Right Protocol

```text
Prometheus remote_read:
  -> Remote Read request/response protobuf protocol
  -> backend supporting Remote Read

Not equivalent to:
  -> GET /api/v1/query_range?query=...
```

HTTP 404/405 may indicate the URL is not a Remote Read endpoint rather than a bad token. A REST query endpoint returning 200 on GET is not guaranteed to return a Remote Read protobuf response on POST.

## 15. Remote Write and Remote Read Sharing a Domain With Different Tokens

Example:

```yaml
remote_write:
  - name: central-writes
    url: https://metrics.example.internal/api/v1/write
    authorization:
      credentials_file: /etc/prometheus/secrets/central-write-only-token

remote_read:
  - name: central-history
    url: https://metrics.example.internal/api/v1/read
    authorization:
      credentials_file: /etc/prometheus/secrets/central-read-only-token
```

**This is the desired authorization pattern** when the backend supports separate write-only/read-only credentials. Sharing a hostname does not mean endpoints share the same ACL. Verify both operate on the **right tenant**, with expected source labels and timestamps.

### 15.1. HA Replicas Need Clear Permissions and Identities

Two Prometheus HA replicas may both remote-write to a backend; if the backend performs HA dedup/tracking, both streams normally share the same `cluster` and differ in `replica`. Even when sharing **the same write tenant**, verify each process uses the proper identity and secret scope. An API token may be bound to a **single team/tenant**; never reuse cluster A's write token for cluster B unless policy permits.

**Warning:** using `write_relabel_configs` to drop samples/labels to reduce data is a **data transformation**, not an authorization firewall. If the backend only validates the token without controlling tenant/labels, an actor could spoof tenant labels in payloads; the receiver must enforce isolation independently.

### 15.2. Read Permission Differs from Write Permission in IAM

A cloud service may define:

```text
Role A: discovery reader   -> Describe/List targets
Role B: ingest writer      -> Push/RemoteWrite metrics
Role C: query reader       -> Query/RemoteRead metrics
```

These are **three logical roles**. Exact IAM action names, endpoint paths, and `remote_read` support vary by cloud provider; do not assume every provider exposes these exact three roles/capabilities. Verify product APIs, tenant models, service principals/workload identities, and cloud audit logs.

## 16. OAuth2, API Keys, and mTLS: Choosing by Trust Boundary

| Mechanism | Advantages | Limitations/Mandatory Process |
|---|---|---|
| Static Bearer token in Secret file | Simple, widely supported by backends | Rotation/revocation/TTL, avoid reuse |
| Basic Auth over HTTPS | Compatible with many legacy systems | Long-lived passwords, limited read/write ACLs |
| OAuth2 client credentials | Access tokens with TTL/scope, IdP rotation | IdP `token_url` availability, client secret/audience |
| mTLS client certificate | Mutual authentication, private key never sent | CA/SAN/expiry/renewal, server ACL mapping |
| AWS SigV4 with workload role | Avoids static AWS keys, signed requests | IAM role/policy/region/service/clock skew |
| Cloud workload identity | Short-lived workload-bound credentials | OIDC audience/trust policy, provider-specific setup |

**Prefer short-lived identities and least privilege** where supported by the platform. Do not treat mTLS as a substitute for tenant authorization, OAuth2 as a fix for missing network policies, or signed AWS requests as a guarantee the receiver allows every resource/tenant.

### 16.1. When Can a Shared Token Not Be Used?

If service discovery uses an OAuth2 token scoped to `targets.read` while the metrics backend uses `samples.write` and `samples.read`, a single token cannot hold all three scopes safely without expanding blast radius. Configure three client identities, or at least three scoped access tokens with independent auditing.

### 16.2. Default Deny Principle

For SD/control plane, allow reading only required object types and namespaces; for exporters, allow only GET `/metrics` to approved addresses; for remote backends, grant exact ingest/query APIs and tenants. **Block outbound traffic** to unapproved endpoints rather than relying solely on auth headers.

## 17. Secret Lifecycle: Provision → Store → Mount → Rotate → Revoke

```mermaid
flowchart LR
    ISSUE["Provision identity + least privilege"] --> STORE["Secret manager / encrypted secret"]
    STORE --> MOUNT["Read-only file projection"]
    MOUNT --> USE["Prometheus HTTP client"]
    USE --> ROT["Rotate with overlap/verification"]
    ROT --> REVOKE["Revoke old credential + audit"]
```

Every credential should have:

| Operational Field | Example |
|---|---|
| Owner | Platform Observability |
| Scope | `remote_write` production tenant A |
| Secret location | Secret manager path/Secret reference, never raw value |
| Storage policy | Read-only mount, accessible only to Prometheus |
| TTL/expiry | Per issuer policy, with pre-expiry alerts |
| Rotation trigger | Periodic schedule, offboarding, suspected leak |
| Verification | Target discovery, writer queue, reader query, tenant scope |
| Revocation | Revoke old credential after verifying the new one |
| Audit | Auth failures, anomalous source access, policy changes |

### 17.1. Why "Updating the Secret" Might Not Be Enough

A Kubernetes Secret mounted volume updates after a delay. Moreover, the client may **cache tokens/HTTP transport**, the path might be mounted via **`subPath`** preventing automatic rotation updates, or Prometheus might read certain settings only on **reload**. Therefore:

1. Ensure Secret projection updates inside the Pod/container.
2. Verify the **file exists and is readable** by the process identity without dumping its contents.
3. Determine the reread/reload behavior of the **exact Prometheus version/field**.
4. Perform a **controlled reload/rolling restart** if required, with fallback.
5. Revoke the old token only after live requests switch to the new credential.

Do not promise that every `*_file` is reread instantaneously in every version; check docs and test rotation in staging.

### 17.2. Atomic Rotation Without Leaving an Empty Token Window

Updating a secret file via **truncate → write** can cause a request to read a momentarily empty file. Use a secret manager/CSI/projected volume or supported atomic replacement; provision the new credential in parallel briefly, verify, and then revoke the old credential. Avoid restarting **all HA replicas simultaneously** when rotating tokens.

### 17.3. A Secret Leak Is an Incident, Not Just a Config Typo

If a token enters Git/CI logs/Prometheus labels:

1. Identify the credential, its scopes, and reachable endpoints.
2. Revoke/rotate the token immediately per security incident process.
3. Remove the secret from sources/logs/labels; remember deleting the latest commit does not purge Git history.
4. Check audit logs for unauthorized access.
5. Issue new narrower-scoped credentials and monitor post-rotation.

Never reprint the token in postmortems, diffs, tickets, or dashboard screenshots.

## 18. Do Not Let Credentials Pass Through Relabeling, Metadata, or Metrics

The following **are not secret stores**:

- `__meta_*` and service discovery metadata.
- `relabel_configs.target_label` and `metric_relabel_configs`.
- Prometheus metric labels, `external_labels`, and recording rule labels.
- `http_sd_configs.url` or `remote_write.url` with query parameters containing API keys.
- `scrape_configs.params` containing bearer tokens.
- Plaintext `headers` when secret-aware fields exist.

Prometheus Security Model treats service discovery metadata and metrics as readable by anyone permitted to read Prometheus. Putting an `Authorization` token into a label exposes it to every metrics-reading client. Use dedicated auth fields or secret-file references for HTTP headers, and restrict who can modify service-discovery metadata and routes.

### 18.1. Egress and SSRF from Service Discovery

An untrusted discovery source can supply attacker-controlled targets. If a `scrape_configs` job has `authorization.credentials_file` and Prometheus is allowed to scrape arbitrary targets, it risks sending exporter credentials to an attacker's host during scrapes. Therefore:

- Do not allow untrusted actors to write arbitrary SD targets/relabeling rules.
- Pin allowed domains/ports/network ranges where possible; enforce firewalls/NetworkPolicies.
- Separate jobs by trust domain and issue **distinct tokens** per group.
- Never place a cluster-wide bearer token on a job discovering targets across multiple tenants.
- Review `follow_redirects`; avoid forwarding credentials outside trusted boundaries.

### 18.2. `honor_labels` Is Not Authentication

`honor_labels: true` lets labels from an exporter override colliding scrape target labels. With untrusted exporters, this allows one target to **spoof another target's labels**, misrouting alerts. Protect with job/relabel config, exporter change controls, and query policies; **never** treat `honor_labels` as an ACL.

## 19. Kubernetes Secret Mount: Example Deployment Pattern

Production setups mount secret files separately rather than embedding values in Prometheus YAML:

```yaml
# Illustrative Pod spec excerpt; Secret name and container must exist.
spec:
  serviceAccountName: prom-discovery
  securityContext:
    runAsNonRoot: true
  containers:
    - name: prometheus
      image: prom/prometheus:v3.0.0
      volumeMounts:
        - name: remote-write-secret
          mountPath: /etc/prometheus/secrets
          readOnly: true
  volumes:
    - name: remote-write-secret
      secret:
        secretName: prom-remote-write-auth
        defaultMode: 0400
        items:
          - key: token
            path: remote-write-token
```

**Illustrative example, not a complete runnable manifest:** image/version must be chosen for your system; config volume, TSDB volume, ports, service selectors, and scheduling are omitted. If the container runs as a UID different from the `0400` file owner, it **cannot read the secret**. Check effective UID/GID, projected secret ownership, and `fsGroup`/modes per Kubernetes security policy; adjust to **least-privilege permissions** rather than `0777`.

### 19.1. Why Avoid `subPath` for Rotatable Secrets?

Kubernetes Secret volume projections periodically update mounted contents when changed. However, when mounting **a single secret file via `subPath`**, the Pod typically **does not receive automatic updates** through that `subPath`. Thus, for dynamic token rotation, prefer mounting the **entire secret volume** or a supported CSI driver, verify version/driver behavior, and pair with reload if Prometheus needs it.

### 19.2. A Secret Name Is Not the Token Value

Kubernetes Secret objects are base64-encoded, **not encrypted merely by being Secrets**. Kubernetes Secret RBAC, etcd encryption at rest, namespace isolation, secrets manager integration, and audit logging must be implemented independently. Never treat "the file is inside the Pod" as proof of security.

### 19.3. Do Not Accidentally Pass Secrets in PodSpec Args

Avoid:

```text
--config.file=/etc/prometheus/prometheus.yml?token=abc...
--remote-write-token=some-long-secret
```

These are pseudo-args (**not valid flags**) illustrating the danger of putting credentials on the command line. Process command lines, deployment specs, and debug dumps may be readable by principals who should not see secrets.

## 20. Complete Role-Separated Secure Configuration

This full model example uses **separate credential files** for the three core relationships. DNS names and certs are placeholders requiring live services to run:

```yaml
global:
  scrape_interval: 15s
  external_labels:
    environment: production
    cluster: prod-eu-1

scrape_configs:
  - job_name: external-nodes
    metrics_path: /metrics
    scheme: https
    http_sd_configs:
      - url: https://inventory.example.internal/prometheus/targets
        refresh_interval: 1m
        authorization:
          credentials_file: /etc/prometheus/secrets/sd-http-bearer-token
        tls_config:
          ca_file: /etc/prometheus/certs/inventory-root-ca.pem

    # Credential for exporter scraping, NOT the inventory API.
    authorization:
      credentials_file: /etc/prometheus/secrets/scrape-exporter-token
    tls_config:
      ca_file: /etc/prometheus/certs/exporter-root-ca.pem

remote_write:
  - name: cluster-ingest
    url: https://metrics-write.example.internal/api/v1/write
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-write-token
    tls_config:
      ca_file: /etc/prometheus/certs/remote-storage-root-ca.pem

remote_read:
  - name: cluster-history
    url: https://metrics-read.example.internal/api/v1/read
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-read-token
    tls_config:
      ca_file: /etc/prometheus/certs/remote-storage-root-ca.pem
```

### 20.1. Why Are There Four Secret Files When the Topic Lists Three Items?

`http_sd_configs` calls an API to fetch the target list, **and then** the scrape job calls exporters. Therefore **service discovery** and **scrape authentication** are usually two separate trust boundaries. Remote storage adds two more: write and read. This is a reference layout, not a requirement to force four tokens if an endpoint needs no auth or uses mTLS/workload identity instead.

### 20.2. Supply Real Secrets Only via Trusted Managers

The template above contains **no** real passwords/tokens. In production, secret files must be provisioned via organizational governance, mounted into the right container, access-restricted, rotated, and revocable. Never paste real secrets into config snippets for quick testing.

## 21. Validation: Syntax, File Permissions, and Connectivity Are Three Distinct Steps

```bash
prometheus --version
promtool --version
promtool check config /etc/prometheus/prometheus.yml
```

**Config validation PASSING** only indicates syntax/schema and static checks passed for that tool version. It **does not** prove:

- The ServiceAccount token is still valid.
- The Kubernetes API or HTTP SD server accepts the token.
- The CA certificate is trusted by the API server/remote backend.
- The IAM role holds `aps:RemoteWrite` permission.
- The remote-write backend stored an actual sample.
- The remote-read endpoint returns the right tenant/time window.

### 21.1. Reading Config Status Safely

```bash
# Run in an authorized administrative environment.
curl --fail --silent --show-error \
  http://127.0.0.1:9090/api/v1/status/config
```

Prometheus intends to mask fields marked secret in the schema, yet still displays **non-secret metadata, URLs, hostnames, file paths, and labels**. Never post raw responses into chat, tickets, CI logs, or repos if they expose sensitive infrastructure details. **Never put tokens into URLs/query strings**, as URLs are not treated as secret fields.

### 21.2. Config Errors Are Not HTTP 401 Requests

`promtool` reporting "field not found" indicates a version schema mismatch, **not** a rejected token. Conversely, `promtool check config` passing while the API returns 403 points to IAM/RBAC policy; do not tweak YAML syntax to fix missing permissions.

### 21.3. Secret File Validation Must Never Print the Secret

When checking file mounts:

```bash
# Verify existence/readability only; do not print contents.
test -r /etc/prometheus/secrets/remote-write-token
```

Running `test -r` as another shell user only verifies **that user's** read access, not whether Prometheus's service identity can read it. Never run `cat`/`head` on secret files and save stdout into logs; debug from Prometheus's own container/user checking **only boolean readability** and permissions metadata.

## 22. TLS Troubleshooting Without Exposing Tokens

| Sample Error | Common Meaning | Safe Check |
|---|---|---|
| `x509: certificate signed by unknown authority` | CA bundle does not trust server chain | `ca_file`, issuer/intermediate, trust mount |
| `x509: certificate is valid for ..., not ...` | Hostname/SAN mismatch | URL DNS and `server_name` |
| `certificate has expired or is not yet valid` | Clock skew or expired certificate | Cert validity, UTC clock, rotation |
| `remote error: tls: bad certificate` | Server rejected client cert | Client `cert_file`/`key_file`, server CA trust |
| `tls: handshake failure` | Mismatched TLS version/ciphers/client policy | Server/client logs and TLS config |
| TCP timeout/connection refused | Endpoint unreachable or listener down | DNS/NetworkPolicy/Service/port |
| 401 after TLS OK | Missing/wrong/expired authentication | Token/IdP/Authorization type |
| 403 after TLS OK | Identity valid yet wrong scope/tenant/RBAC | ACL/RBAC/workspace, audit |

### 22.1. Separate TLS Checks from Credential Checks

Testing a **TLS connection** without sending an Authorization header:

```bash
# In a lab with OpenSSL and an approved CA.
openssl s_client \
  -connect metrics-write.example.internal:443 \
  -servername metrics-write.example.internal \
  -CAfile /etc/prometheus/certs/remote-storage-root-ca.pem \
  -verify_return_error
```

This **does not** test the remote-write protocol or authorization. A passing TLS handshake only proves **transport identity/trust** at test time; the app may still return HTTP 401/403 or reject Remote Write. The command prints certificate metadata; do not enter tokens.

### 22.2. Why Not Use `-k` or `insecure_skip_verify`?

`curl -k`/`tls_config.insecure_skip_verify: true` disables certificate verification. With bearer tokens present, this risks sending tokens to an impersonating server. Never use it as a permanent fix for CA mismatches. If evaluating an error in an **isolated lab**, document the risk and restore proper trust chains afterward.

## 23. HTTP 401, 403, 404, 429, and 5xx Are Different Failure Classes

| HTTP Status | Possible Causes | Remediation |
|---|---|---|
| 200/2xx | Endpoint accepted HTTP request | Verify payload/samples/tenant and query readback |
| 301/302/307/308 | Endpoint redirect/rewrite | Check final URL, Authorization forwarding, TLS |
| 400 | Invalid body/scope/header/schema | Inspect redacted error class; verify protocol |
| 401 | Missing or invalid/expired credential | Check token type, TTL, audience, mounted secret |
| 403 | Authenticated yet denied permission | Check RBAC/IAM/scope/tenant policy |
| 404 | Wrong path/route or backend hiding resource | Verify exact endpoint, ingress rewrites |
| 405 | Wrong HTTP method | Distinguish GET SD/scrape vs. POST remote protocol |
| 413 | Payload too large | Tune batch/receiver limits, not permissions |
| 415 | Unsupported Content-Type/encoding | PRW protobuf/Snappy vs. JSON/OTLP |
| 429 | Quota/rate limit | Check backend capacity/tenant throttling, retry policy |
| 5xx | Backend/proxy error or overload | Watch retries, queue lag, capacity/availability |

**Do not increase retries or queues indefinitely to fix 401/403**, because wrong tokens/permissions do not heal over time. Classify **permanent** vs. **temporary errors** based on backend/Prometheus version and actual messages, then fix the root cause.

### 23.1. 401 on HTTP SD vs. 401 on Remote Write

```text
HTTP SD API 401
  -> Prometheus lacks reliable updated target lists.

Remote write 401
  -> Prometheus can still scrape and store local samples,
     but sender fails to upload to backend.

Remote read 401
  -> Queries needing remote historical samples fail;
     local scraping/TSDB are not necessarily broken.
```

These are three distinct failure modes requiring separate dashboards/alerts.

### 23.2. 403 Does Not Mean Only "Missing Token"

If the Kubernetes API returns 403, inspect verbs `list/watch`, resources `pods/services/endpointslices`, and namespace scope. If AWS SigV4 remote write returns 403, check IAM permissions/workspace ARN, AWS region/signing service, and STS identity. If `remote_read` returns 403, check whether the token grants query access and whether the tenant header is right.

### 23.3. Clock Skew Makes OAuth/IAM Hard to Diagnose

JWT access tokens and signed cloud requests depend on time. Significant clock drift on processes/nodes causes "not yet valid," expired, or signature-mismatch errors. Check NTP/UTC/timezones and logs; never bypass timestamp validation on the server.

## 24. Metrics for Monitoring Service Discovery Auth

HTTP SD exposes a Counter:

```promql
rate(prometheus_sd_http_failures_total[5m])
```

This metric detects spikes in HTTP SD refresh failures (verify exact names/labels against `/metrics` on your running version). **It does not carry the underlying HTTP status code in all versions**; pair with logs/SD status, HTTP proxy/backend audits, and expected inventory.

### 24.1. Why Is `up` Not Enough?

Auth failures in Kubernetes SD or HTTP SD can cause targets **not to be discovered** or prevent stale lists from updating. `up==0` applies only to targets Prometheus is still scraping. Therefore, beyond scrape status, monitor:

- Watch/refresh errors from SD clients.
- Expected vs. discovered target counts per job/namespace.
- Target count shifts after rotating SA tokens/HTTP SD tokens.
- Auth/access-denied events from the API server and identity provider.
- Presence of critical services against an independent inventory source.

**Never build a "100% targets healthy" dashboard when the target list is empty**: a zero denominator or empty vector does not equal 100% availability.

### 24.2. Where to Track Kubernetes RBAC Denials?

Kubernetes audit logs/Events show which caller ServiceAccount, verb/resource/namespace was denied. Avoid logging raw tokens. Prometheus logs report watch/list errors; correlate Secret/RoleBinding change timestamps with those events. Audit log availability and redaction vary by cluster policy.

## 25. Metrics for Monitoring `remote_write` Authentication

On the Prometheus sender, common metric names (may differ across versions):

| Metric | Type | Purpose |
|---|---|---|
| `prometheus_remote_storage_samples_pending` | Gauge | Queued backlog waiting to send |
| `prometheus_remote_storage_samples_total` | Counter | Samples sender reports successfully sent |
| `prometheus_remote_storage_samples_failed_total` | Counter | Permanent send failures per backend/version |
| `prometheus_remote_storage_samples_retried_total` | Counter | Retries on temporary errors |
| `prometheus_remote_storage_samples_dropped_total` | Counter | Dropped samples |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Gauge | Progress of sent sample timestamps |

Example queries:

```promql
prometheus_remote_storage_samples_pending{remote_name="central-metrics"}
```

```promql
rate(
  prometheus_remote_storage_samples_failed_total{
    remote_name="central-metrics"
  }[5m]
)
```

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds{
  remote_name="central-metrics"
}
```

**Self-metric names/labels carry no strict compatibility guarantee like config APIs.** Inspect `/metrics` on the actual process and use real labels. Timestamp lag is meaningful only when active timestamped data is flowing and the metric exists; never treat an empty vector as 0s lag. A job with legitimately zero traffic might emit no new samples; design alerts with dedicated heartbeat/sample liveness checks.

### 25.1. 401/403 Can Grow Queues/Backlogs

If a remote write token expires while Prometheus scrapes 20,000 samples/s:

```text
Upload outage: 15 minutes = 900s.
Samples not yet delivered: ~20,000 × 900 = 18,000,000.
```

This is a logical count of sample events to buffer/retry, **not 18 MB**. WAL truncation, queue capacity, backoff, receiver errors, and outage duration determine actual loss. If auth is broken persistently, raising `max_shards` will not help; **rotate/fix scope** and watch catch-up drainage.

### 25.2. 2xx Still Requires Receiver Readback

Remote write HTTP success confirms the receiver accepted the batch over the protocol, yet validating permissions + tenant routing requires **querying canary samples in the backend under the right workspace/tenant**. If the backend has eventual consistency or ingestion lag, check against defined freshness SLOs rather than demanding instant visibility in every setup.

## 26. Metrics and Logs for `remote_read` Failures

Remote read is usually triggered by PromQL queries, not a standalone scrape loop. Credential errors often surface only when dashboards query history or when the query engine needs data older than local retention.

**Check:**

1. `remote_read.name` to distinguish destinations in logs/metrics.
2. Which query actually triggered `remote_read` (time range, matchers, local coverage)?
3. Does the remote read endpoint support the Remote Read protocol?
4. Did the backend return 401/403 or timeout for that exact tenant?
5. Did the query result include partial data/warnings/errors?
6. Did backend query latency and resource load exceed budgets?

Prometheus versions/exporters expose **different `remote_read` self-metrics**; search `prometheus_remote_storage_*read*` via `/metrics` metadata rather than hardcoding an unverified metric name.

### 26.1. Recent Queries May Not Exercise Remote Read

With `read_recent: false` (default), a query covering only recent data can be answered solely from local TSDB, **sending zero `remote_read` requests**. Hence "querying current `up` PASSES" does not prove the `remote_read` token is valid.

To test `remote_read`, choose a **historical window known to live only in the remote backend** and matched by routing config, and verify server-side read request logs/metrics. Never query sensitive intervals or other tenants' data beyond your authorized scope.

### 26.2. Query Errors Must Be Correlated Hop-by-Hop

```text
Grafana query → Prometheus API → PromQL planner →
  remote_read authorization → backend remote read →
  returned samples → PromQL result
```

A 403 error can arise at **Grafana→Prometheus** or **Prometheus→remote backend**. From a browser HTTP status alone, you **cannot tell** which hop denied it. Use non-secret request/correlation IDs, redacted access logs, and appropriate tenant/source labels.

## 27. Threat Model for the Three Access Paths

An authentication design is incomplete if it stops at "create a token and put it in config." Define **assets to protect, untrusted actors, permissions, and anomalous behavior to detect**.

| Asset | Actor/Risk | Impact | Mitigation |
|---|---|---|---|
| Kubernetes SD token | Actor reading Secret volume/Pod | Reads multi-namespace metadata | Least-privilege RBAC, short-lived SA token, Pod isolation |
| HTTP SD endpoint | Actor modifying target list | Redirects scrapes to other hosts/SSRF | TLS/auth, change controls, egress allowlist |
| Scrape exporter token | Attacker controlling target/redirect | Captures Bearer credential | Trusted discovery/relabeling, host boundaries, unique job secrets |
| Remote-write token | Leaked from YAML/Git/logs | Writes fake data into tenant, quota exhaustion | Write-only scope, secure mount, rotation/revocation |
| Remote-read token | Leaked or user running broad queries | Queries/exfiltrates tenant metrics | Read-only scope, query API authz, audit, quotas |
| mTLS private key | File read illicitly | Impersonates client to API | Key file permissions, cert expiry/revocation |
| OAuth client secret | CI/log leak | Requests new access tokens until secret expires | Vault file, scope, secret rotation, IdP audit |
| Cloud IAM role | Workload compromise | Cloud API access beyond monitoring | Scoped role policy, workload identity, egress/STS audit |
| Tenant header | Client forging arbitrary tenant | Cross-tenant read/write if proxy trusts header | Derive tenant from server-verified identity |
| Prometheus query API | Client querying arbitrary ranges | Heavy `remote_read` load/data exfil | Proxy/SSO/RBAC, query budgets, tenant isolation |

### 27.1. Confidentiality and Integrity Differ from Availability

- **Confidentiality:** unauthorized users cannot read metrics/secrets.
- **Integrity:** attackers cannot write fake samples or alter scrape targets to corrupt alerts.
- **Availability:** OAuth IdP/secret rotation/backend outages do not halt monitoring beyond SLOs.

Scoping IAM roles limits confidentiality/integrity blast radius. Still, if a shared OAuth token issuer goes down, all clients relying on that IdP can fail together; plan **redundancy, TTL/caching policies, and alerts**.

### 27.2. Metrics Can Be Visible Without Exposing Secrets

Prometheus Security Model assumes users accessing the Prometheus HTTP endpoint can read **time series and operational metadata**, while schema-marked secret fields in config are masked. Thus, **forbid storing secrets in metric labels**, and protect the query endpoint according to the sensitivity of stored data; never treat the TSDB as public if labels expose infrastructure/user identities.

## 28. Zero-Downtime Credential Rotation Runbook

Example rotating a **remote write token** for an HA pair A/B:

### Pre-Change

1. Confirm identity `metrics-ingestor`, tenant/workspace, and expiration timestamp.
2. Confirm the backend can issue a new token **concurrently** with the old token.
3. Capture baselines for sender `samples_pending`, `samples_failed_total`, lag, and receiver query freshness.
4. Check Prometheus version, file-reading/reload semantics, and Secret projection behavior.
5. Ensure **A and B will not restart simultaneously** if a rollout is needed.

### Per-Replica Rollout

1. Issuer creates the new token with **equal or narrower** write permissions, scoped to the approved tenant only.
2. Secret manager updates projection for replica A (or canary).
3. Verify file readability **without printing contents**.
4. Reload/rolling-restart A if required by client version, confirming the new credential is active.
5. Check sender queue/HTTP errors and query canary samples on the receiver.
6. Once A PASSES, move to replica B and repeat.
7. Once both are healthy and the old token sees zero requests, **revoke the old token**.
8. Log the change record: **credential ID**, timestamp, permissions, outcome—never the secret value.

### Post-Change

| Evidence | What to Observe |
|---|---|
| Sender auth errors | No new 401/403s from rotation |
| Samples sent | Successful sends continue |
| Queue pending | No sustained growth |
| Receiver query | New canary series present in right tenant |
| Old token | Revoked, zero remaining traffic |
| Target/other paths | SD and `remote_read` unaffected |

**If an active sender token is leaked:** prioritize immediate revocation per incident process; you may accept a brief ingest interruption rather than zero-downtime overlap, relying on queues/WAL to limit sample loss. Decide based on risk level and SLA.

## 29. Practice Exercise A — Selecting the Right Credential per Request

A Prometheus instance needs to:

```text
1. List Pods from the Kubernetes API.
2. Scrape HTTPS /metrics from an application.
3. POST samples to central Remote Write.
4. Remote Read historical queries from central storage.
```

Available identities:

| Credential | Permissions |
|---|---|
| `sa-prom-discovery` | Kubernetes `get/list/watch pods` in namespace `shop` |
| `exporter-read` | GET `/metrics` of `shop` applications |
| `central-ingest` | Write tenant `shop-prod` |
| `central-query` | Read tenant `shop-prod` |

**Task:** map credentials to hops, outline minimal config blocks, and explain why not to reuse them:

**Answer:**

1. `kubernetes_sd_configs` uses ServiceAccount `sa-prom-discovery` via in-cluster config; **never** use `exporter-read` token to list Pods.
2. `scrape_configs.authorization.credentials_file` holds `exporter-read`; **never** grant Pod modification rights.
3. `remote_write.authorization.credentials_file` holds `central-ingest`; **never** use for querying data.
4. `remote_read.authorization.credentials_file` holds `central-query`; **never** use for writing series.

**Challenge:** if only one username/password exists with full tenant read/write, it may work technically yet **fails least privilege**. Propose IAM/proxy/backend policy changes to separate rights, or document residual risk and compensating controls if the product lacks separation.

## 30. Practice Exercise B — RBAC 403 with `role: endpointslice`

**Context:** Prometheus uses:

```yaml
kubernetes_sd_configs:
  - role: endpointslice
    namespaces:
      names: [shop]
```

However, the ServiceAccount only has a Role:

```yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

The Kubernetes API returns `Forbidden: cannot list endpointslices.discovery.k8s.io`.

### 30.1. Identify the Fault

The SA token is **valid and unexpired**, yet lacks the **RBAC resource + apiGroup**. Do not add `cluster-admin` or insert a human admin token as a "quick fix."

### 30.2. Grant Targeted Permission

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: prom-discover-endpointslices
  namespace: shop
rules:
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

The Role needs a proper **RoleBinding** to SA `prom-discovery` in namespace `monitoring`, per Section 8. If Prometheus discovers Pods/Services/Nodes in other jobs, grant exact permissions per resource rather than assuming one new Role covers everything.

### 30.3. Verify and Recover

```bash
kubectl auth can-i list endpointslices.discovery.k8s.io \
  --as=system:serviceaccount:monitoring:prom-discovery \
  -n shop
```

Once RBAC passes, verify SD refresh/targets, scrape health, and expected inventory. **RBAC passing alone does not guarantee metrics**: EndpointSlice selectors, relabeling, scheme, port, and exporter auth could still fail.

## 31. Practice Exercise C — Separating Remote Write and Remote Read

**Prompt:** the backend issues two tokens:

```text
WRITE_ONLY: scope metrics.ingest into tenant=production
READ_ONLY:  scope metrics.query  into tenant=production
```

Prometheus configuration:

```yaml
remote_write:
  - url: https://central.example.internal/api/v1/write
    authorization:
      credentials_file: /secrets/WRITE_ONLY

remote_read:
  - url: https://central.example.internal/api/v1/read
    authorization:
      credentials_file: /secrets/READ_ONLY
```

**Questions:**

1. If the two files are swapped, what happens? **The backend may return 403** for both read and write due to missing scopes, even though both tokens are valid.
2. What if the backend returns 401? **Possibly** bad token format/expiry/signer, not necessarily missing scope.
3. If `remote_write` returns 2xx yet `remote_read` queries return empty? Check **tenant/workspace, ingestion delay, matchers/time range, read endpoint protocol**, and data visibility.
4. If `remote_read` works while `remote_write` backlog grows? Only the write path may be broken; read success does not prove write authorization.
5. Can `required_matchers` replace `READ_ONLY` tenant scope? **No**; it is routing/filtering, not backend authorization.

**Safety note:** negative tests intentionally using wrong-permission tokens must run only in an **authorized lab or staging**, never against real tenant data without approval.

## 32. Practice Exercise D — Distinguishing TLS, 401, and 403

Requests to an HTTPS remote-write endpoint yield these errors:

| Observation | First Diagnosis | Do Not Do |
|---|---|---|
| `x509: unknown authority` | Missing/wrong CA trust | Disable certificate verification |
| `certificate valid for storage.local, not storage.example.internal` | Hostname/SAN mismatch | Remove TLS entirely |
| `401 Unauthorized` | Missing/expired/invalid-audience token | Increase queue shards |
| `403 Forbidden` | Valid token yet wrong scope/tenant/resource | Use a permanent admin token |
| `429 Too Many Requests` | Tenant quota/rate limit | Grant `cluster-admin` |
| `503 Service Unavailable` | Backend/proxy unavailable | Copy token into logs for debugging |

### 32.1. Ordered Checks

1. Are DNS/route/port reachable to the endpoint?
2. Are TLS hostname/CA/server cert valid?
3. Does the client auth method match the expected type?
4. Do token audience/scope/expiry and server-side ACLs match?
5. Do protocol path/content-type match PRW/RemoteRead/SD?
6. Is there quota pressure or backend lag?
7. Do samples/queries actually land in the right tenant?

**Do not mix layers:** fixing CA trust does not grant write permission; fixing a token does not tell the client the right Remote Write HTTP endpoint.

## 33. Practice Exercise E — Classifying a Token Leak via Discovery Metadata

An HTTP SD server returns:

```json
[
  {
    "targets": ["untrusted.example.invalid:9443"],
    "labels": {
      "environment": "production",
      "api_token": "MY-SECRET-TOKEN"
    }
  }
]
```

This is an **anti-example with a fake string**, containing no real token.

**Questions:**

1. Is it safe because the token is only in label metadata? **No**; discovery metadata and metric labels appear in UI/API/logs.
2. Is it safe if Prometheus uses `authorization.credentials_file` while an attacker controls the target address? **No**; Prometheus risks sending the token to an untrusted host during scrapes/redirects.
3. Where must it be fixed? **At the SD source** and permission model: never return secrets, restrict who can edit targets, separate jobs/credentials, and enforce network egress allowlists.
4. Is using `labeldrop` to remove `api_token` enough? **No**; the secret already traversed APIs, logs, and responses; rotate/revoke the exposed token and audit.
5. Should `honor_labels: true` be enabled across untrusted exporters? **No**; it enables label spoofing.

### 33.1. Risk of Users Editing ServiceMonitor/Pod Labels

If a tenant can create Pod annotations or ServiceMonitor objects and a platform Prometheus scrapes them automatically, they can point Prometheus at an exporter they control. Never attach a **cluster-wide bearer token** to all discovered targets in a shared job. Separate selectors/namespaces/NetworkPolicies/credentials by trust group and restrict who can modify scrape definitions.

## 34. Runbook A — Service Discovery Not Updating Targets

**Symptoms:** a job has zero targets, target count drops suddenly, or targets fail to reflect new Pods/instances.

### 34.1. Classify the SD Source

| Source | Primary Checks |
|---|---|
| Kubernetes SD | ServiceAccount token, API server TLS, RBAC verbs/resources/namespace |
| HTTP SD | URL, Bearer/OAuth/Basic, TLS, response JSON schema |
| Cloud SD | IAM role/policy, region, metadata service, expired credentials |
| File SD | File existence, valid content, permissions, writer process |
| DNS SD | Resolver, nameserver, DNS records/TTL, network |

### 34.2. Detailed Procedure

1. Check Prometheus `/service-discovery` and targets status (if authorized).
2. Inspect config for the **exact job** to verify SD type; never copy sample config from another Pod.
3. Check for **401/403/TLS/timeout** request errors without logging raw credentials.
4. Verify ServiceAccount/cloud role, credentials file, and permissions for target resources.
5. If HTTP SD returned HTTP 200, inspect JSON shape/Content-Type and target addresses/labels.
6. Check whether relabeling dropped all targets; rule out filtering before blaming auth.
7. After fixing, wait at least one refresh/list/watch cycle and measure expected target count.
8. Separately check `/metrics` scrapes and `up`: SD passing does not guarantee exporter auth passes.

### 34.3. Do Not Fix 403 by Enabling Insecure

If the API returns 403 due to RBAC, disabling TLS verification **does not** grant permission. If HTTP SD returns 401 due to an expired token, tweaking `relabel_configs` **will not** fix it. Fix at the right layer.

## 35. Runbook B — Remote Write 401/403/Backlog After Rotation

**Symptoms:** samples fail to reach the central backend, queues grow, and sender logs show HTTP 401 or 403 after changing tokens.

### 35.1. Chain-of-Events Investigation

```text
Local scrape/TSDB has samples?
  ↓ Yes
remote_write endpoint right path/method/protobuf?
  ↓
DNS/TLS/mTLS OK?
  ↓
Authorization token/SigV4/OAuth client right type?
  ↓
Credential unexpired, IAM scopes/tenant match?
  ↓
Receiver accepts batch?
  ↓
Backend query shows canary series in right tenant/timestamp?
```

1. Identify `remote_write.name` and the exact failing destination rather than guessing from a combined queue.
2. Check write credential mount path/mode/file readability **without printing the token**.
3. Check Cloud/IAM principal or OAuth scopes/audience via authorized audit/metadata.
4. Inspect remote write sender errors/pending/samples sent/lag and backend audit logs.
5. With HA replicas, check both A and B and verify the receiver is not dropping samples due to wrong HA identity.
6. After fixing, monitor backlog drainage and data freshness back to normal.
7. Account for any data lost past WAL retention or dropped; never claim "zero data loss" without verification.

### 35.2. When to Roll Back?

If the new token is rejected and the old token remains valid, roll back following change-window/least-privilege procedures—**never** disable receiver auth or swap in a broad administrator token. If the old token was revoked due to an incident, **never** restore the compromised credential; fix with a valid new token and restore the pipeline safely.

### 35.3. Causal Question

**Does local `up=1` guarantee `remote_write` succeeds?** No. Local Prometheus scraping/storage and remote sending via queue/WAL are two independent stages. If the receiver is down, `up` can remain 1 while remote backend queries return empty.

## 36. Runbook C — Remote Read Denied or Returning Wrong Data

**Symptoms:** historical Grafana queries return HTTP errors, partial data, or no-data after changing `remote_read` credentials.

1. Confirm which **Prometheus query endpoint** Grafana queries; did the error originate at a front proxy?
2. Determine whether the query time range/selector actually requires `remote_read`.
3. Verify `remote_read.url` points to a **Remote Read protocol endpoint**, not the PromQL REST API.
4. Check TLS trust, token scope (read-only), tenant/workspace, and backend ACLs.
5. Check whether `required_matchers` and `filter_external_labels` prevented expected query routing.
6. Check remote query timeouts, backend query quotas, and query workload.
7. Compare backend data readback for that tenant/timestamps; do not assume the remote backend holds all local data.
8. For audits, log redacted **request ID, status, tenant ID, and principal ID**; never log tokens or full queries containing sensitive labels.

### 36.1. Recent Query Success Is Not Remote-Read Proof

Because local TSDB normally serves recent data, querying `up` or a current Counter can PASS even when the `remote_read` token is revoked. A valid test requires a **series/time range known to be remote-only** per storage retention/topology, or confirming backend read request logs. Never force `read_recent: true` in production just to test credentials without understanding load impact.

### 36.2. Do Not Widen Read Permissions to Match Grafana Users

If all Grafana users can query the entire Prometheus datasource while the `remote_read` token has organization-wide permissions, access scope widens unintentionally. Enforce authz/routing at the **Prometheus API gateway or remote query backend**, not merely by hiding dashboard panels.

## 37. Protecting Endpoints Receiving `remote_write`/`remote_read`

The receiving service must protect itself:

| Input | Server-Side Controls |
|---|---|
| Remote Write ingest | Client auth, tenant binding, allowed write scope, rate/quotas, validation |
| Remote Read | Client auth, tenant read permissions, query budgets/timeouts |
| HTTP SD | Authenticated GET, rate limiting, schema validation, trusted target lists |
| Kubernetes API | SA issuer/audience, RBAC, auditing, admission control |
| Exporter `/metrics` | TLS/Basic/Bearer/mTLS, network allowlist if sensitive contents exist |

When using Prometheus Server as a Remote Write receiver, **`--web.enable-remote-write-receiver`** opens the ingest endpoint; **`--web.enable-otlp-receiver`** opens a separate OTLP HTTP metrics endpoint. Flags enabling features **do not create a multi-tenant authorization system**. Secure them with TLS, network policies, proxies/auth, or dedicated receiver architectures.

### 37.1. Be Careful with Prometheus Web Config Basic Auth

`--web.config.file` applies to **inbound connections to the Prometheus HTTP server**, configuring TLS/`basic_auth_users`. It is not where outbound `remote_write` Bearer tokens go:

```yaml
# web-config.yml excerpt — protecting incoming Prometheus UI/API (example).
tls_server_config:
  cert_file: /etc/prometheus/certs/prom-web.crt
  key_file: /etc/prometheus/secrets/prom-web.key
basic_auth_users:
  observability_viewer: "$2y$...bcrypt-hash-placeholder..."
```

**Use real, securely generated bcrypt hashes**, never the placeholder string above in production. For multiple users/tenants needing fine-grained authorization, use a reverse proxy/SSO and external permission model. **Web Basic Auth does not enforce granular per-metric-label permissions.**

### 37.2. Separate Management Networks from Data Ingest/Read Paths

Unnecessarily enabling Prometheus's Admin API or lifecycle endpoints widens the attack surface. Never enable `--web.enable-admin-api` or `--web.enable-lifecycle` just because `remote_write`/`remote_read` failed; they are unrelated. Secure API exposure, firewalls, RBAC/SSO, and TLS before permitting mutable configuration.

## 38. Common Misconceptions

| Misconception | Operational Reality |
|---|---|
| "One token suffices for every Prometheus integration." | SD, scrape, write, and read are distinct trust boundaries |
| "Kubernetes SD token is accepted by exporters too." | Not automatically; exporters have independent auth |
| "Putting a Bearer token in a label is convenient and safe." | Metrics/metadata are not secret stores |
| "Basic Auth encrypts passwords using Base64." | Base64 is representational encoding only; TLS is required |
| "Valid TLS CA means query/write is permitted." | TLS and authorization are two separate checks |
| "Valid mTLS cert means any tenant can be read." | The server must still enforce ACLs |
| "HTTP SD returning 200 means exporters can be scraped." | Must check JSON and scrape auth separately |
| "401 is RBAC, 403 is broken network." | 401 is typically authn; 403 is typically authz, though server semantics can vary |
| "Zero `up=0` targets means discovery is healthy." | Targets may have vanished from inventory |
| "`write_relabel_configs` replaces IAM tenant isolation." | Relabeling transforms data; it is not an ACL |
| "`required_matchers` restricts `remote_read` permissions." | It is a routing selector, not backend authorization |
| "Remote Read is another Prometheus's `/api/v1/query`." | Different protocol requiring a Remote Read receiver |
| "`read_recent: false` protects recent data." | Controls routing, not access rights |
| "SigV4 and Bearer can be enabled together for extra security." | Both auth schemes are typically mutually exclusive on one client config |
| "AWS EC2 discovery role automatically grants `aps:RemoteWrite`." | Separate IAM policies; `aps:RemoteWrite` must be granted explicitly |
| "Prometheus 3.x rereads every secret file instantaneously." | Reload/reread depends on field/version/mount; must be tested |
| "Kubernetes Secrets are encrypted in Pods because of base64." | Base64 is not encryption; RBAC/etcd encryption are required |
| "Mounting a Secret via `subPath` auto-rotates." | Do not assume this; updates typically do not propagate |
| "Increasing shards fixes `remote_write` 401s." | Authentication failures are not fixed by throughput |
| "Remote write 2xx means any tenant query sees the data." | Requires matching tenant/query path and ingestion consistency |
| "PromQL `up=1` proves `remote_read`/`remote_write` tokens are valid." | `up` checks scrape endpoints, not remote storage |
| "Grafana dashboard permissions restrict all datasource queries." | Not necessarily; protect the query API and backend |
| "You can print tokens to logs and delete them later." | Logs can be stored/forwarded long-term; treat as a secret incident |
| "`insecure_skip_verify: true` just silences a harmless warning." | Disables identity verification, risking credential leaks |
| "HTTP redirects carrying tokens have no security impact." | Can alter trust boundaries/headers; inspect destinations |

## 39. Self-Check Questions

1. **What permissions does service discovery need?** Read/list/watch metadata on the proper source.
2. **Do service discovery and scrape targets always share the same token?** No.
3. **Does `remote_write` use read or write permission?** Write/ingest.
4. **Does `remote_read` use read or write permission?** Query/read.
5. **Does `remote_read.url` point to `/api/v1/query`?** No, if the backend uses the Remote Read protocol.
6. **Is Basic Auth over plaintext HTTP safe?** No, TLS is required on untrusted networks.
7. **Should a Bearer token be stored in a label?** No.
8. **What does `authorization.credentials_file` usually contain?** Raw token/credential without adding a `Bearer` prefix.
9. **Can `password_file` and `password` be used simultaneously?** No.
10. **Are `basic_auth` and `oauth2` valid together on the same HTTP client?** No, under mutual-exclusion schemas.
11. **Does an mTLS client certificate replace backend tenant ACLs?** No.
12. **What is `tls_config.ca_file` used for?** Verifying the server trust chain.
13. **When are `tls_config.cert_file`/`key_file` used?** Client authentication via mTLS.
14. **Should `insecure_skip_verify` be used to fix x509 errors in production?** No.
15. **What identity can in-cluster Kubernetes SD use?** The Pod's ServiceAccount.
16. **Does an SA need `cluster-admin` to list Pods?** No, scoped read-only Role/RoleBinding suffices.
17. **Does a Pods RBAC role automatically allow listing EndpointSlices?** No.
18. **How do Kubernetes 401 and 403 differ?** Typically authentication vs. authorization.
19. **Should an HTTP SD URL contain `?api_key=...`?** No.
20. **What format must an HTTP SD response return?** Target-group JSON per schema, HTTP 200, and matching Content-Type.
21. **Does `file_sd_configs` have its own HTTP bearer token?** No; it relies on local file permissions.
22. **Does an EC2 SD IAM role automatically grant `aps:RemoteWrite`?** No.
23. **Should AWS SigV4 `remote_write` embed inline access keys?** No; use roles/credential chains.
24. **Does `required_matchers` replace tenant isolation?** No.
25. **Is `filter_external_labels` an ACL?** No.
26. **Does `read_recent: false` remove the need to test the `remote_read` token?** No.
27. **Is `write_relabel_configs` a security boundary?** No.
28. **Should two write endpoints for different tenants share a credential?** No, separate identities whenever possible.
29. **Are tokens inside HTTP SD labels treated as secrets by Prometheus?** No.
30. **If `up=1` while `remote_write` returns 403, is scraping necessarily broken?** No.
31. **Should you increase shards to fix `remote_write` 401s?** No.
32. **If a recent `remote_read` query PASSES, is the `remote_read` token proven healthy?** Not yet; local TSDB may have served it.
33. **Is HTTP 302 from an endpoint receiving a Bearer token proof of ingest success?** No.
34. **Are Kubernetes Secrets encrypted because they use base64?** No.
35. **Do `subPath` volume mounts receive automatic Secret rotation updates?** Usually not.
36. **Is it safe to print a token into CI logs and delete the log afterward?** Unsafe; treat as an incident.
37. **Is a client-supplied backend tenant header authentication?** No; server-side verification is required.
38. **Does Prometheus `--web.config.file` protect outbound `remote_write`?** No; it applies to inbound UI/API.
39. **Does a service discovery auth failure always produce `up=0`?** No; targets may simply disappear.
40. **After rotating `remote_write`, what must be checked?** Queue, errors, sample freshness, receiver query readback, and revoking the old token.

## 40. Production Acceptance Checklist for Credentials

| Item | Pass Criterion |
|---|---|
| Integration identity | Separate `service discovery`, `scrape`, `remote_write`, `remote_read` |
| API contract | Exact URL, HTTP method, protocol, tenant, and header requirements |
| Identity owner | Each token/role/SA has an owner and expiry/rotation policy |
| Privilege | Discovery read-only, scrape metrics-read, write-only, read-only where backend supports |
| K8s SA | Dedicated SA, projected token, never an admin token |
| K8s RBAC | Only `get/list/watch` on resources/namespaces required for the role |
| HTTP SD | GET 200, schema-valid JSON, HTTPS/auth, and target provenance |
| Cloud SD | Workload identity/role, no hardcoded access keys |
| Remote write | Right receiver API, write scope/tenant, sample queue/backlog monitored |
| Remote read | Right Remote Read protocol, read scope/tenant, query budgets |
| OAuth2 | `token_url`, audience/scope, client secret file, IdP reachability |
| Cloud SigV4 | Accurate IAM role/region/service name and receiver workspace |
| TLS | CA trust, hostname/SAN, expiry, and mTLS if required by server |
| Plaintext | Zero tokens in URLs, Pod args, labels, logs, or repos |
| Secret storage | Encrypted secret manager/Secret RBAC, read-only files |
| File permissions | Readable by actual process UID/GID only for needed files |
| Rotation | Overlap and test executed; `subPath` behavior verified |
| Revocation | Old token revoked; audit retained without exposing values |
| Proxy/redirect | Egress allowlist, trusted domains, `follow_redirects` policy |
| Relabeling | No secret propagation via metadata, no target redirection to untrusted hosts |
| Cross-tenant | Backend enforces tenant via identity, not client header alone |
| Inbound web API | `--web.config.file`/proxy/SSO restricts users/query access |
| Query access | Grafana datasource/query gateway enforces real permissions, not just dashboards |
| Validation | `promtool check config` matches binary/version |
| SD readback | Target count and status match after authentication |
| Scrape readback | `/metrics` targets succeed with right labels |
| Write readback | Backend holds new canary sample in the right tenant |
| Read readback | Remote-only historical query actually hits the read service |
| Error monitoring | SD failures, RW failed/retried/pending, RR query failures |
| Incident | Runbooks for 401/403/TLS, token leakage, and rollback |
| HA rollout | Rotate one replica at a time without simultaneous credential outage |
| Change record | Record credential ID, role/scope, timestamp, outcome; never record secret |

## 41. Verification and Operations Handover Record Template

When handing over from security to observability, record **evidence**, never tokens:

```text
Deployment: prometheus-prod-eu
Version: <verified binary/version>
Environment: production

SERVICE DISCOVERY
  Backend: Kubernetes API / HTTP SD
  Identity: <ServiceAccount or OAuth client ID>
  Scope: <namespaces/resources or SD endpoint>
  RBAC validation: PASS / FAIL / NOT_RUN
  Target readback: <count expected/observed>

SCRAPE
  Identity: <exporter read principal>
  Endpoint allowlist: <trusted DNS/port group>
  TLS server validation: PASS / FAIL / NOT_RUN
  up/target coverage: <total targets/healthy count>

REMOTE WRITE
  Destination: <URL without credentials>
  Identity: <write-only principal>
  Tenant: <approved tenant ID>
  Failed/retried/pending samples: <actually measured metrics>
  Receiver readback: PASS / FAIL / NOT_RUN

REMOTE READ
  Destination: <remote read URL>
  Identity: <read-only principal>
  Tenant: <approved tenant ID>
  Remote-only query readback: PASS / FAIL / NOT_RUN

SECURITY & RECOVERY
  Secret storage: <secret manager or Kubernetes Secret mount>
  Rotation/expiry: <mechanism and schedule>
  Audit log owner: <team>
  Access review: PASS / FAIL / NOT_RUN
  Rollback contact: <team/on-call role>
  Blockers: <specify or NONE>
```

**Never accept "PASS" solely because the Pod is Ready.** Each hop must have a test tied to the **exact principal and endpoint**. If a backend lacks separate write/read credentials, document it as **residual risk** with compensating controls rather than faking nonexistent permissions.

### 41.1. What Is Permitted Only in Authorized Environments?

Do not brute-force credentials, send tokens to unauthorized tenants, simulate SSRF against production, or lock IAM roles on live systems. **Negative tests** (401/403/role denial) must run in lab/staging with approved test accounts without affecting real data.

### 41.2. Definition of Done

An integration is complete only when **all four** conditions hold:

1. **Config contract valid:** schema, binary version, endpoints, and protocols.
2. **Security contract valid:** identity, secret handling, TLS, and permissions/tenancy.
3. **Functional proof valid:** targets appear, samples are written, and remote historical queries return real data.
4. **Operational proof valid:** failure monitoring, rotation, backup/rollback, and auditing are verified.

## 42. Official References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `http_config`, `basic_auth`, `authorization`, `oauth2`, `tls_config`, `http_sd_configs`, `kubernetes_sd_configs`, `ec2_sd_configs`, `remote_write`, `remote_read`, and SigV4.
- [Prometheus — Writing HTTP Service Discovery](https://prometheus.io/docs/prometheus/latest/http_sd/): HTTP SD GET, JSON responses, refresh interval, TLS/Basic/Bearer/OAuth, and URL non-secret warning.
- [Prometheus — Security Model](https://prometheus.io/docs/operating/security/): metadata/metrics not treated as secrets, query access, `remote_read` risks, untrusted SD targets, and `honor_labels`.
- [Prometheus — HTTPS and Authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/): incoming web TLS/Basic Auth separate from outgoing HTTP client credentials.
- [Prometheus — Securing Prometheus API and UI Endpoints](https://prometheus.io/docs/guides/basic-auth/): `--web.config.file`, bcrypt passwords, and testing incoming auth.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/config`, query endpoints, and inspecting API status.
- [Prometheus — Remote Write Specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): HTTP POST, payload/content type/compression, distinct from PromQL REST API.
- [Prometheus — Remote Write 2.0 Specification](https://prometheus.io/docs/specs/remote_write_spec_2_0/): message types/headers and negotiation by receiver version.
- [Prometheus — Remote Write Tuning](https://prometheus.io/docs/practices/remote_write/): WAL/queues/shards/backoff and buffering during backend failures.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config` and validation tools.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/RoleBinding/ClusterRole and ServiceAccount permission principles.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): Pod identity, projected short-lived tokens, and token lifecycles.
- [Kubernetes — ServiceAccount Administration](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/): automounting and managing SA credentials.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret volumes, rotation, `subPath` caveat, and security controls.
- [Kubernetes — Encrypting Secret Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/): protecting data inside etcd.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): restricting egress/ingress of collector/Prometheus Pods.
- [AWS — Amazon Managed Service for Prometheus IAM permissions](https://docs.aws.amazon.com/prometheus/latest/userguide/AMP-and-IAM.html): IAM roles/policies and `aps:RemoteWrite` action for managed ingest.
- [AWS — Prometheus remote write to AMP](https://docs.aws.amazon.com/prometheus/latest/userguide/AMP-onboard-ingest-metrics-remote-write.html): SigV4 signing, workspace endpoints, and environment credential providers.

**Key takeaway:** Auth for **service discovery** only lets Prometheus discover targets; auth for **scraping** protects access to exporters; **`remote_write`** needs an identity permitted to **ingest**, while **`remote_read`** needs an identity permitted to **query** historical data. Sharing a hostname, CA, or Prometheus process **does not imply sharing permissions**. Prefer ServiceAccounts/IAM roles or short-lived credentials, read-only mounted secret files, full TLS verification, and **least privilege per API/tenant**. Never store tokens in labels, URLs, logs, or discovery metadata; never treat `required_matchers`/`write_relabel_configs` as ACLs. Acceptance must verify **discovery targets → exporter scrape → remote-write receiver readback → remote-read query readback**, while testing rotation/revocation, auth failures, and recovery procedures.
