# Managing Secret Files, Certificates, and Credential Rotation

## 1. Production Scenario: Token Rotated Yet Scrapes Still Return 401

An operations team runs Prometheus scraping Java Spring Boot applications over HTTPS, sending `remote_write` to a central metrics store, and forwarding alerts to Alertmanager. Exporter tokens have a 90-day lifetime. Security issued a new token in a Kubernetes Secret and revoked the old token; shortly afterward, Grafana dashboards developed gaps and `up=0` appeared with HTTP 401 errors. Several other targets returned `x509: certificate signed by unknown authority` after the system switched CAs.

Hypotheses to distinguish:

1. The Secret is **right**, yet mounted with the wrong namespace/key/path.
2. The Secret changed, yet kubelet **has not updated the volume** or the Pod uses `subPath`.
3. The file updated on disk, yet the Prometheus client/reloader **has not picked up** the new contents.
4. The server dropped the old credential **before** all scrapers switched to the new credential.
5. The server certificate changed, yet the CA trust bundle was not distributed.
6. The certificate SAN does not match the hostname Prometheus connects to.
7. The network/ingress/proxy or backend actually returned 403/404/429 rather than a credential error.
8. Prometheus Operator selected a different ServiceMonitor, or `SecretKeySelector` sits in the wrong namespace.

This lesson belongs to the **Security** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. It applies across scraping, service discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana, and performance/cardinality. The scope focuses on **secret files, TLS certificates, and credential rotation** for Prometheus Server/Agent, exporters, remote storage, Alertmanager, and Kubernetes Operator.

### Learning Objectives

After this lesson, you will be able to:

1. List where Prometheus **reads** secrets: scrape targets, remote write/read, OAuth2, Alertmanager, and the Web UI.
2. Distinguish **TLS for outbound client connections** from **TLS for the Prometheus Web server receiving connections**.
3. Use `password_file`, `authorization.credentials_file`, `client_secret_file`, `ca_file`, `cert_file`, and `key_file` in the proper context.
4. Design secret file ownership, permissions, RBAC, Secret mounts, and leak prevention across Git/logs/metrics.
5. Distinguish Kubernetes Secret volumes (eventual updates), env vars (no auto-update), and `subPath` (no auto-update).
6. Safely configure `ServiceMonitor`/`PodMonitor` using `SecretKeySelector` and `SafeTLSConfig`.
7. Establish an **issue first – accept concurrently – switch clients – verify – revoke old** workflow with rollback.
8. Rotate CAs, server leaf certificates, mTLS client certs, and bearer tokens without accidentally severing scrape/remote pipelines.
9. Measure auth error rates, certificate age, scrape/remote lag, and sample-loss impact.
10. Practice read-only TLS/secret checks and write production runbooks and checklists.

## 2. Trust Architecture: Every Connection Has a Presenter and a Verifier

~~~mermaid
flowchart LR
    P["Prometheus server / Agent"] -->|"HTTPS scrape, token or mTLS"| E["Exporter / App"]
    P -->|"remote_write HTTPS + auth"| R["Remote receiver"]
    P -->|"HTTP API HTTPS/mTLS"| A["Alertmanager"]
    G["Grafana / API clients"] -->|"HTTPS + auth"| P
    O["Operator / K8s Secrets"] -->|"references / mounted files"| P
    CA["Trust authority / cert manager"] -->|"CA + leaf/client certs"| E
    CA --> R
    CA --> P
    CA --> A
~~~

For each HTTPS path, answer:

- **Who is the TLS server?** The receiver presenting the leaf certificate and corresponding private key.
- **Who is the TLS client?** The initiator verifying the server certificate via CA/SAN.
- **Is there client authentication?** Bearer token, Basic, OAuth2, or mTLS may be used depending on the endpoint.
- **Who issues and revokes?** PKI/CA or identity provider managing lifecycles, with an auditable owner.
- **Where do secrets live?** Host files, Secret volumes, External Secrets/CSI/Vault, or other secret systems.
- **Can transitions happen safely?** An overlap window is needed so old and new credentials both work during rotation.

Examples:

| Connection Path | Client | Server | Client Secrets/Trust Needed | Server Secrets Needed |
| --- | --- | --- | --- | --- |
| Prometheus scraping exporter | Prometheus | Spring Boot exporter/ingress | CA, optionally bearer/basic/client cert-key | TLS server cert-key; ACL |
| Remote write | Prometheus | Remote receiver | CA, auth token or OAuth2; mTLS if used | TLS server cert-key; receiver auth |
| Remote read | Prometheus | Remote read endpoint | CA, token, client cert-key | TLS server cert-key |
| Prometheus sending alerts | Prometheus | Alertmanager | CA, basic/bearer/mTLS if configured | Alertmanager HTTPS config |
| Grafana querying Prometheus | Grafana | Prometheus Web/API | CA, credentials / client cert if used | Prometheus Web TLS + verifier |
| Alertmanager webhook | Alertmanager | Webhook receiver | HTTP client config / credentials | Server cert; receiver ACL |

**Client-side secrets and server-side secrets must not be swapped.** A CA certificate is usually trust material that can be distributed; private keys and bearer tokens are secrets whose readability must be restricted. Never put private keys into a `ConfigMap` or source control.

## 3. Classifying Secrets, Paths, and Risks

| Material | Common Format | Who Needs Read Access? | Risk if Exposed |
| --- | --- | --- | --- |
| API Bearer token | String in file | Prometheus HTTP client | Attacker calls API with scraper privileges |
| Basic-auth password | Text file | Client | Impersonates scrape/remote account |
| OAuth2 client secret | Text file | Token-fetching client | Obtains access tokens as client identity |
| TLS CA bundle | PEM cert(s) | Client verifier | Wrong CA trust enables MITM |
| TLS server leaf certificate | PEM cert | Server, partially public | Non-private, yet expiry/SAN matter |
| TLS server private key | PEM private key | TLS server | Impersonates server while still trusted |
| mTLS client certificate | PEM cert | Prometheus client | Identity presented to server |
| mTLS client private key | PEM private key | Prometheus client | Impersonates Prometheus client |
| Web Basic Auth bcrypt hash | Hash in `web.yml` | Prometheus HTTP server | Password verifier can be brute-forced offline |
| Kubernetes Secret object | API object; base64 data in YAML export | Authorized controllers/Pods | Credentials exposed via API/audit/backups |

### 3.1. Base64 Is Not Cryptographic Encryption

The `data` field in a Kubernetes Secret is base64-encoded, **not self-protecting ciphertext**. Anyone permitted to read Secret data can decode it. Configure least-privilege RBAC, etcd encryption at rest, auditing, and backup policies. KMS/External Secrets/secret stores are part of the solution; every distribution and mount hop still needs protection.

### 3.2. Why Are Files Usually Safer Than Inline Secrets in Prometheus YAML?

Compare:

~~~yaml
# NOT recommended: real value can be committed/logged/leaked in config.
authorization:
  type: Bearer
  credentials: "DO_NOT_PUT_REAL_TOKEN_HERE"
~~~

with:

~~~yaml
# Preferred when workload and version support it:
authorization:
  type: Bearer
  credentials_file: /etc/prometheus/credentials/exporter.token
~~~

File-based secrets avoid storing secrets directly inside config files and support rotation patterns without rewriting entire YAMLs. **File paths do not protect data on their own**: processes, other containers, host admins, or actors with mount/read permissions can still read them. Enforce read permissions, mount only into necessary containers, and monitor changes.

### 3.3. Potential Leak Vectors

- Git/Helm values or rendered manifests containing tokens or keys.
- Command-line flags and process arguments with literal credentials.
- Environment variables appearing in debug dumps or crash reports.
- CI/CD logs printing `kubectl get secret -o yaml` or `helm get values`.
- Kubernetes API logs, audit policies, backup volumes, etcd snapshots.
- Exporter metrics containing sensitive tokens/usernames/hostnames in labels.
- HTTP query strings containing credentials logged in access logs.
- Tickets, screenshots, clipboards, terminal scrollback, and public chats.
- Prometheus/Alertmanager config outputs if secret masking/redaction is incomplete.

Always use **dummy values**, never copying real secret contents into exercises, bug reports, or annotations. Minimize namespace privileges and restrict Secret API queries.

## 4. HTTP Client Declarations in Prometheus

Prometheus configures scrape, remote write/read, or Alertmanager requests through corresponding HTTP client structures. Per [Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/), certain options **conflict**, and only one authentication method may be chosen per endpoint.

### 4.1. Basic Authentication

~~~yaml
scrape_configs:
  - job_name: app-basic
    scheme: https
    static_configs:
      - targets: [metrics.example.internal:9443]
    basic_auth:
      username: metrics-reader
      password_file: /etc/prometheus/credentials/metrics-reader.password
    tls_config:
      ca_file: /etc/prometheus/certs/metrics-ca.crt
      server_name: metrics.example.internal
      min_version: TLS12
~~~

This is a **Prometheus scrape** config. In the HTTP client, `basic_auth.username_file` is also supported by current documentation. `username`/`username_file` are mutually exclusive, as are `password`/`password_file`.

Do not mix `basic_auth` with `authorization` or `oauth2` on the same scrape request; verify support/exclusions against your current version.

### 4.2. Bearer Token with `authorization.credentials_file`

~~~yaml
scrape_configs:
  - job_name: app-bearer
    scheme: https
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: [checkout.metrics.svc:8443]
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/credentials/checkout.token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca-bundle.pem
      server_name: checkout.metrics.svc
~~~

`credentials_file` must contain the **token value** without a `Bearer ` prefix; the client adds the auth type per `type: Bearer`. File-based config differs from inline literal tokens in YAML. `credentials` and `credentials_file` are **mutually exclusive**. Legacy `bearer_token_file` in older configs is deprecated; prefer `authorization` and verify your version.

### 4.3. OAuth2 Client Credentials

~~~yaml
remote_write:
  - name: primary
    url: https://metrics.example.internal/api/v1/push
    oauth2:
      client_id: prometheus-production
      client_secret_file: /etc/prometheus/credentials/remote-oauth-client-secret
      token_url: https://identity.example.internal/oauth2/token
      scopes:
        - metrics.write
    tls_config:
      ca_file: /etc/prometheus/certs/platform-ca.pem
      min_version: TLS12
~~~

Prometheus fetches access tokens from the identity provider as configured, saving operators from manually managing **short-lived access tokens** in static files. Still, client secrets, trust to the token URL, egress, scopes, and TTLs must all be operated.

`oauth2.client_secret_file` excludes `client_secret`; `oauth2` cannot be combined with `basic_auth`/`authorization` on the same HTTP endpoint. Note that TLS for the **token endpoint** has its own TLS config inside the `oauth2` block in newer versions; never assume the CA for a remote receiver automatically trusts a different-CA identity provider.

### 4.4. TLS Client: Server Verification and mTLS

~~~yaml
remote_write:
  - name: primary-mtls
    url: https://metrics.example.internal/api/v1/push
    tls_config:
      ca_file: /etc/prometheus/certs/receiver-ca.pem
      cert_file: /etc/prometheus/credentials/prom-client.crt
      key_file: /etc/prometheus/credentials/prom-client.key
      server_name: metrics.example.internal
      insecure_skip_verify: false
      min_version: TLS12
~~~

- `ca_file` holds trust anchors to verify the **server certificate**.
- `server_name` verifies the server's DNS/SAN identity and is typically used in the handshake.
- `cert_file` + `key_file` provide the **client certificate identity** when the receiver requires mTLS.
- `insecure_skip_verify: false` keeps server verification active. Never set `true` to bypass certificate errors in production.
- `cert_file` and `key_file` must be a matching pair; the private key should be readable only by the process owner.

Do not put a CA trust bundle into `tls_config.cert_file`; that is the **client certificate**. Conversely, `ca_file` is not a private key.

### 4.5. Comparing Secret File Types

| Field | File Contains | When Used | Common Conflicts |
| --- | --- | --- | --- |
| `basic_auth.password_file` | Basic password | Endpoint uses Basic | Never combine with `basic_auth.password` |
| `authorization.credentials_file` | Bearer/token string | Endpoint uses Authorization header | Never combine with `authorization.credentials` |
| `oauth2.client_secret_file` | OAuth client secret | Token endpoint client credentials | Never combine with literal `client_secret` |
| `tls_config.ca_file` | PEM CA/bundle | Trusting server certificate | Never combine with inline `ca` |
| `tls_config.cert_file` | PEM client certificate | mTLS | Never combine with inline `cert` |
| `tls_config.key_file` | PEM client private key | mTLS | Never combine with inline `key` |
| `http_headers.*.files` | Custom HTTP header value | Only when endpoint genuinely requires it | Do not override Prometheus-managed headers |

**Right file + right auth method + right endpoint** matters more than turning on many authentication mechanisms. A valid token attached to the wrong host or tenant still returns 401/403.

### 4.6. Each `remote_write` Can Have Its Own Identity

~~~yaml
remote_write:
  - name: primary
    url: https://metrics-primary.example.internal/api/v1/push
    authorization:
      credentials_file: /etc/prometheus/credentials/primary.token
  - name: disaster-recovery
    url: https://metrics-dr.example.internal/api/v1/push
    authorization:
      credentials_file: /etc/prometheus/credentials/dr.token
~~~

Each receiver should hold a least-privilege credential scoped to the proper tenant and write permissions. Never use a single token with full admin rights across all `remote_write` destinations. If one receiver's token is revoked, avoid knocking out the other endpoint through unnecessary shared identity.

## 5. Protecting the Prometheus Web/API

Prometheus exposes an HTTP API and Web UI; never open these endpoints to the Internet without TLS, authentication, and network limits. Administrative endpoints mutate state and require separate control.

### 5.1. Server-Side TLS and Basic Auth

A `/etc/prometheus/web/web.yml` file for the Prometheus Web server:

~~~yaml
tls_server_config:
  cert_file: /etc/prometheus/web/tls.crt
  key_file: /etc/prometheus/web/tls.key
  min_version: TLS12

basic_auth_users:
  metrics_viewer: "$2b$12$REPLACE_WITH_REAL_BCRYPT_HASH"
~~~

The bcrypt value is a **placeholder**. `basic_auth_users` stores **bcrypt hashes**, not plaintext; this is not a granular RBAC mechanism for individual PromQL queries.

Example launch once files are mounted:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.config.file=/etc/prometheus/web/web.yml \
  --web.listen-address=0.0.0.0:9090
~~~

With a reverse proxy/Ingress/service mesh, verify where TLS terminates and the proxy → Prometheus hop. Never use Basic Auth over plaintext HTTP on untrusted networks.

### 5.2. Checking Web Config and Authenticated Requests

~~~bash
promtool check web-config /etc/prometheus/web/web.yml
~~~

`promtool check web-config` validates format, not trust chains or client login ability. Check HTTP status **without sending credentials**:

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out '%{http_code}\n' \
  --cacert /etc/monitoring/ca.crt \
  https://prometheus.example.internal/api/v1/status/buildinfo
~~~

HTTP 401 is expected when Web Basic Auth is enabled and the client sends no credentials. Test with a password prompt on an authorized host:

~~~bash
curl --cacert /etc/monitoring/ca.crt \
  --user metrics_viewer \
  https://prometheus.example.internal/api/v1/status/buildinfo
~~~

Never put the password directly after `--user` in command history. Never use `curl -k` to skip TLS verification. If the endpoint requires mTLS, supply `--cert`/`--key` and protect the private key.

### 5.3. Web Config Differs from Scrape Config

[HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/) states that `--web.config.file` is read on **every HTTP request**, so cert/config updates can take effect without reloading scrape config. Still, projection delays, connection reuse, proxies, and client caching exist; always verify a fresh handshake.

**Do not extrapolate Web config behavior to `scrape_configs`, `remote_write`, or `alerting`.** Reload paths differ by type, version, and Operator.

### 5.4. Administrative Endpoints

- `--web.enable-lifecycle` permits HTTP reload/quit; strictly limit callers.
- `--web.enable-admin-api` exposes data-mutating admin APIs; never enable just for rotation convenience.
- Protect query/metadata, `/metrics`, reload, and UI per threat model.
- If multiple roles are needed, place SSO/OIDC/access proxies at the proper layer rather than assuming Web Basic Auth provides row-level authorization.
- Never log Authorization headers, credentials, or bearer tokens in URL query strings.

## 6. Secret File Permissions on VMs/Containers

### 6.1. Directory Separation

~~~text
/etc/prometheus/
  prometheus.yml                YAML containing no literal secrets
  credentials/
    checkout.token              readable only by Prometheus process
    remote.token                readable only by Prometheus process
    oauth-client-secret         readable only by Prometheus process
    prometheus-client.key       client private key
  certs/
    platform-ca-bundle.pem      trust anchors
    prometheus-client.crt       public client cert
  web/
    web.yml                     bcrypt hash + TLS paths
    tls.crt                     public server cert
    tls.key                     server private key
~~~

File permissions must match effective UID/GID, SELinux/AppArmor, and volume ownership. Avoid running as root or using `chmod 777` to bypass permission errors.

Example of an admin creating **empty directories** on a lab host:

~~~bash
sudo install -d -m 0700 -o prometheus -g prometheus \
  /etc/prometheus/credentials
sudo install -d -m 0700 -o prometheus -g prometheus \
  /etc/prometheus/web
~~~

Never use `echo REAL_TOKEN > file`; secrets can end up in shell history/logs. Provision via a secret manager and approved ACLs.

### 6.2. Inspecting Metadata Without Printing Tokens

~~~bash
id prometheus
namei -l /etc/prometheus/credentials/checkout.token
stat -c '%a %U %G %n' \
  /etc/prometheus/credentials/checkout.token
stat -c '%a %U %G %n' \
  /etc/prometheus/credentials/prometheus-client.key
~~~

Check parent directory traversal permissions, file owner, group, mode, and symlink targets. A `0400` file owned by `root` cannot be read by user `prometheus`. Never fix this by making files world-readable.

### 6.3. Updating Multiple Files Requires Revision Synchronization

~~~text
Fetch new credential revision -> write to secure staging area
-> validate format and owner/mode
-> atomic replacement or supported revision directory switch
-> trigger reload/refresh if needed
-> verify client authenticates using new revision
-> revoke old credential on schedule
~~~

Swapping `cert_file` before `key_file` creates a mismatch window. Atomically renaming **one file** does not guarantee cert/key pair synchronization. An application holding open file descriptors or pooled TLS connections may keep using old material; verify **new connections**, not just file timestamps.

## 7. Kubernetes Secrets: Mounts, Projection, Env Vars, and Read Permissions

### 7.1. A Secret Is Not Encrypted Merely Because of Base64

Example **for lab use only**:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: checkout-scrape-auth
  namespace: apps
type: Opaque
stringData:
  token: PLACEHOLDER_LAB_ONLY
~~~

Never commit real tokens into YAML. `stringData` is converted by Kubernetes into `data` in the Secret API; `data` is base64-encoded, **not secure ciphertext**. Enforce least-privilege RBAC, etcd encryption at rest, audit/backups, and policy-compliant secret managers/GitOps.

### 7.2. Mounting Files via Secret Volume

Example **self-managed lab** Pod (do not patch Prometheus Operator's StatefulSet):

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-secret-consumer
  namespace: apps
spec:
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: credentials
          mountPath: /var/run/credentials
          readOnly: true
  volumes:
    - name: credentials
      secret:
        secretName: checkout-scrape-auth
        defaultMode: 0400
~~~

Secret and Pod share a namespace. `defaultMode: 0400` is an example Unix permission; file ownership, UID/`fsGroup`, and `securityContext` must still allow the process to read it.

### 7.3. Secret Volumes Update Eventually Consistently

Kubelet updates Secret-mounted volumes after a delay depending on kubelet sync period, cache/watch, and node state. Five distinct milestones:

~~~text
T0  Secret API object changed
T1  New file appears in Pod projected volume
T2  Controller/reloader/app notices change
T3  Runtime actually uses new credential
T4  New connection/HTTP request authenticates successfully
~~~

**T0 does not mean T4.** Verify file projection/reloader/application behavior or synthetic requests without leaking secrets.

### 7.4. `subPath` Does Not Hot-Update

A Kubernetes Secret volume mounted via `subPath` **does not receive automatic updates**:

~~~yaml
volumeMounts:
  - name: credentials
    mountPath: /etc/prometheus/checkout.token
    subPath: token
~~~

If hot rotation is needed, mount the entire Secret/projected directory and avoid `subPath`, or plan authorized Pod rolling restarts/recreations. Do not wait indefinitely for a `subPath` file to change.

### 7.5. Environment Variables Do Not Hot-Update

~~~yaml
env:
  - name: SCRAPE_TOKEN
    valueFrom:
      secretKeyRef:
        name: checkout-scrape-auth
        key: token
~~~

Values injected into a container **do not change** when the Secret's data changes. You must restart/recreate the Pod or use a separate dynamic refresh mechanism. Do not assume Prometheus YAML expands environment variables across every config field.

### 7.6. Do Not Delete Secrets Still Referenced

A Secret with `immutable: true` cannot be modified in place; create a new revision name and update references. With mutable Secrets, deleting and recreating the same name creates a missing-window or mount error. Keep the old revision during the overlap period and never delete it until all consumers are verified on the new one.

## 8. Prometheus Operator: Secret References vs. Raw File Mounts

### 8.1. ServiceMonitor Using `SecretKeySelector`

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout-secure
  namespace: apps
  labels:
    monitoring: enabled
spec:
  selector:
    matchLabels:
      app: checkout
  namespaceSelector:
    matchNames: [apps]
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      scheme: https
      authorization:
        type: Bearer
        credentials:
          name: checkout-scrape-auth
          key: token
      tlsConfig:
        ca:
          configMap:
            name: checkout-metrics-ca
            key: ca.crt
        serverName: checkout.apps.svc
        insecureSkipVerify: false
~~~

Notes:

- `Prometheus.spec.serviceMonitorSelector` and `serviceMonitorNamespaceSelector` must match this ServiceMonitor CR.
- `ServiceMonitor.spec.selector` matches **Service labels**, not Pod labels.
- `endpoints.port` is the **Service port name**.
- Secret `checkout-scrape-auth` resides in the **same `apps` namespace as the ServiceMonitor**, must have key `token`, and must be readable by Operator.
- The CA ConfigMap reference resides in the proper namespace per the CR API reference.
- `authorization`, `basicAuth`, `bearerTokenSecret`, and `oauth2` cannot be combined on one endpoint.
- The real exporter must serve HTTPS with a server certificate matching `serverName` and the trusted CA.

This is an illustrative manifest with no real Service, CA, or Secret included. Do not deploy to production without verifying Operator/CRD version and tenancy policies.

### 8.2. ServiceMonitor Using mTLS with Secret References

~~~yaml
spec:
  endpoints:
    - port: metrics
      scheme: https
      tlsConfig:
        ca:
          secret:
            name: metrics-ca
            key: ca.crt
        cert:
          secret:
            name: prometheus-client-tls
            key: tls.crt
        keySecret:
          name: prometheus-client-tls
          key: tls.key
        serverName: checkout.apps.svc
        insecureSkipVerify: false
~~~

`SafeTLSConfig` accepts CA and client cert via Secret/ConfigMap, and private key via `keySecret`. Cert and key must match. The server must trust the client CA and authorize the identity; successful mTLS **does not automatically prove scrape permission**.

### 8.3. `Prometheus.spec.secrets` Mounts Files for Prometheus

If an HTTP client config specifies explicit `credentials_file` or `key_file`, the Operator API accepts a list of Secrets **in the same namespace as the Prometheus CR**:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: k8s
  namespace: monitoring
spec:
  secrets:
    - remote-write-credentials
    - scrape-client-certs
~~~

Operator mounts these Secrets into the Prometheus Pod at the documented paths:

~~~text
/etc/prometheus/secrets/remote-write-credentials/...
/etc/prometheus/secrets/scrape-client-certs/...
~~~

Example Secret `remote-write-credentials` containing key `token`:

~~~yaml
remote_write:
  - name: primary
    url: https://metrics.example.internal/api/v1/push
    authorization:
      credentials_file: /etc/prometheus/secrets/remote-write-credentials/token
~~~

**Distinguishing the two mechanisms:**

| Mechanism | Which Namespace Holds the Secret? | Who Handles It? |
| --- | --- | --- |
| `ServiceMonitor.authorization.credentials` | Namespace containing the ServiceMonitor | Operator resolves references during config generation |
| `ServiceMonitor.tlsConfig.keySecret` | Namespace containing the ServiceMonitor | Operator translates TLS references |
| `Prometheus.spec.secrets` | Namespace of the Prometheus CR | Operator mounts Secret volume; Prometheus reads via path |
| Pod manually mounting Secret | Pod's namespace | Workload/secret controller manages directly |

Never manually edit Operator-generated StatefulSets/Secrets; modify the proper CR, source Secret, or Helm values under owner authority.

### 8.4. Diagnosing Secret References Without Printing Values

~~~bash
kubectl -n apps get servicemonitor checkout-secure -o yaml
kubectl -n apps get secret checkout-scrape-auth \
  -o jsonpath='{.metadata.name} {.metadata.resourceVersion}'
kubectl -n apps get secret checkout-scrape-auth -o json \
  | jq -r '.data | keys[]'

kubectl -n monitoring get prometheus k8s -o yaml
kubectl -n monitoring get secret remote-write-credentials \
  -o jsonpath='{.metadata.name} {.metadata.resourceVersion}'
~~~

These commands inspect metadata/keys without printing values. Never run `kubectl get secret -o yaml` and paste full output into tickets. A changed `resourceVersion` only proves T0—not file projection, reload, or HTTP 2xx.

### 8.5. Do Not Assume Secret Changes Always Auto-Reload

A `SecretKeySelector` may require Operator to reconcile generated config when data/references change; raw file mounts rely on kubelet projection updates. The Prometheus runtime/HTTP client picks up new credentials per version/implementation semantics.

Verification sequence:

1. Secret is in the right namespace/key, with valid format and owner.
2. Operator watch/reconciliation Events/logs report no errors.
3. Generated config has accurate jobs/references and mounted paths.
4. Config-reloader/Prometheus reloads cleanly **if that config path requires reload**.
5. HTTP scrapes or `remote_write` return 2xx using the new credential.
6. Check every replica/shard, not just a single Pod.

**Never manually edit Operator-generated `prometheus-NAME` Secrets**; reconciliation will overwrite them and cause config drift.

## 9. Rotation: Designing Around Lifecycle Rather Than Swapping One File

### 9.1. Why One "Change Token" Action Is Insufficient

Multiple Prometheus instances, ServiceMonitors, Alertmanagers, and `remote_write` senders may consume **the same secret revision** at different times. When the source secret changes, each consumer has different reconcile latency, volume propagation, caching, and reload behavior.

A safe mental model:

~~~mermaid
flowchart LR
    A["Issue new revision"] --> B["Server accepts both old + new"]
    B --> C["Distribute to clients / Pods / Operator"]
    C --> D["Verify file, reload, 2xx, throughput"]
    D --> E{"All consumers migrated?"}
    E -->|"No"| F["Maintain overlap / rollback"]
    F --> C
    E -->|"Yes"| G["Revoke old"]
    G --> H["Audit + verify old rejected"]
~~~

Steps:

1. **Inventory:** list all consumers, namespaces, tenants, paths, and owners.
2. **Issue:** issue a new least-privilege credential with appropriate expiry.
3. **Prepare acceptance:** server/identity provider/receiver **accepts old and new concurrently** if supported.
4. **Distribute:** update Secrets/files via secret manager; never paste in chat/CI.
5. **Activate:** trigger reload or rolling restart **only where required** per config and Pod semantics.
6. **Verify:** check new HTTP requests, target `up`, `remote_write`, alerts, lag, and queried data.
7. **Revoke:** revoke old only after every consumer has migrated, except during emergency leak rotation.
8. **Post-check:** verify the old credential is rejected in authorized tests, with zero stale credentials or unexpected gaps.

If the server allows only **one credential at a time**, prepare a coordinated cutover and brief maintenance/rollback window; **never pretend dual-token overlap exists when the backend lacks support**.

### 9.2. Change-Order Matrix

| Artifact to Rotate | Before Switching Clients | Which Side Switches First? | Risk if Done Backward |
| --- | --- | --- | --- |
| Bearer/API token | Server/IdP accepts new token | Switch clients, verify, then revoke old | 401, lost scrapes/remote writes |
| Basic password | Backend supports dual users/passwords or staging route | Provision new user/pass, switch, revoke old | 401 on target/receiver |
| OAuth client secret | IdP allows multiple client secrets during overlap | Update client secret file + test token acquisition | Unable to fetch new tokens once cache expires |
| Server leaf certificate | Current client trust chain already validates new cert | Server swaps matching cert/key pair atomically | x509 unknown CA/SAN mismatch |
| CA rotation | Clients trust **old + new** during overlap | Distribute trust before server switches leaf | All scrapers reject TLS |
| mTLS client cert/key | Receiver trusts/allows new identity first | Client swaps cert/key, verify mTLS, revoke old | TLS handshake rejected |
| Prometheus Web bcrypt password | Web server holds old+new accounts or cutover plan | Distribute client credentials, update `web.yml` | Grafana/API queries 401 |
| Alertmanager webhook token | Webhook receiver accepts new | Alertmanager updates config, verify notifications | Alerts firing without notifying |

### 9.3. Token TTL and When to Start Rotation

Suppose a token expires in 90 days, with secret propagation and change windows taking up to 2 days. Do not wait until day 89. Determine **rotation lead time** from:

~~~text
Lead time >=
  issuance time
+ approval/deployment time
+ observation time across all consumers
+ rollback time
+ buffer for holidays/IdP outages
~~~

No single day count fits every organization; token TTL, security policy, business criticality, and release cadence dictate it.

### 9.4. Emergency Rotation Differs from Scheduled Rotation

When a credential is suspected leaked, security may have to revoke immediately and **cannot maintain overlap**, accepting a controlled interruption. The runbook needs:

- Containment of compromised access.
- Revocation/isolation of the leaked identity.
- Issuance and distribution of new credentials over a secure channel.
- Monitoring of data gaps and backlogs.
- Investigation of logs/audits/scope of the leaked credential.
- Notification to owners, SLA/RPO tracking, and potentially affected systems.

Never copy the new token into public incident pages; record **non-sensitive IDs/versions/fingerprints** for evidence.

## 10. Runbook: Rotating a Bearer Token for an HTTPS Target

Assume an exporter at `https://checkout.apps.svc:8443/actuator/prometheus` is scraped by two Prometheus replicas sharing a Secret referenced by a ServiceMonitor. Never run the commands below against production without authorization/a change plan.

### Step 1 — Map the Scope

Record:

~~~text
Target ServiceMonitor: apps/checkout-secure
Secret: apps/checkout-scrape-auth, key token
Exporter authentication authority:
Prometheus CRs selecting monitor:
Prometheus Pods/replicas/shards:
Current token ID and expiry:
New token ID and expiry:
Acceptance overlap:
Rollback owner:
Last known successful scrape:
~~~

Never record the **token value** in the inventory.

### Step 2 — Check Baseline

On the Prometheus query backend:

~~~promql
up{job=~".*checkout.*"}
~~~

~~~promql
scrape_duration_seconds{job=~".*checkout.*"}
~~~

~~~promql
scrape_samples_scraped{job=~".*checkout.*"}
~~~

`job` labels generated from a ServiceMonitor may take a different form; never copy regexes into production alerts without inspecting actual target labels.

Check the Targets UI for HTTP errors and generated config version, without exposing a public UI for debugging.

### Step 3 — Ensure the Server Accepts the New Token

The IdP/exporter/gateway must accept the new token (concurrently with the old one if supported). Test one fresh request **from an authorized environment** using credentials provisioned via secret manager file, without printing the token:

~~~bash
curl --fail --silent --show-error \
  --cacert /secure/ca.pem \
  --config /secure/curl-credentials.conf \
  https://checkout.apps.svc:8443/actuator/prometheus \
  --output /dev/null
~~~

**Warning:** `/secure/curl-credentials.conf` must be provisioned by a secret manager on a lab/trusted client host using proper curl config syntax for bearer authentication (such as `oauth2-bearer`), restricted read permissions, and kept out of Git/logs. Using `--config` keeps the token out of command-line arguments. End-to-end testing via a Prometheus canary scraper referencing the Secret is generally preferable on multi-user hosts.

### Step 4 — Switch One Replica/Canary First

In Kubernetes, if replicas A/B share the same ServiceMonitor CR and are reconciled by the Operator, updating the Secret can affect **both simultaneously**. True canarying requires **two monitors, two secret references, or partitioned replica ownership** by design—never assume patching a shared Secret updates only one Pod.

- Prepare the new Secret via controller/KMS/ExternalSecret.
- If rolling out by revision name, update the reference in the ServiceMonitor.
- Watch Operator reconciliation and mounted/generated configs.
- Watch target scrapes and metrics from each replica.
- Proceed to remaining consumers once the canary is healthy.

### Step 5 — Verify End-to-End

Conclude the cutover succeeded only when:

- HTTP 2xx is observed on every required target (or sustained `up=1` per SLO).
- Zero 401/403 errors occur across new scrape cycles.
- `scrape_samples_scraped` and a business metric continue ingesting.
- For HTTPS scrapes, TLS chain and SAN are valid.
- No targets/labels were unintentionally dropped by relabeling.
- All Prometheus replicas/shards updated, not just one.
- Old token was not revoked prior to full verification.

### Step 6 — Revoke Old and Monitor

Once all consumers have migrated, revoke the old token in the IdP/exporter under proper authority. Verify the old credential **no longer works** via a controlled check without printing the token. Monitor 401 errors, missing scrapes, and downstream Grafana/alerts post-cutover. Record token ID, actor, timestamp, and confirm zero sample loss.

## 11. Rotating `remote_write` and OAuth2 Tokens

### 11.1. Why Is Remote Write Harder to Detect Than Target Scrapes?

A target showing `up=1` only proves Prometheus **scraped successfully**. It does not prove the remote receiver ingested data. When a `remote_write` token expires, Prometheus can keep scraping and writing local TSDB while the receiver returns 401/403 and samples may not be resent if treated as non-recoverable errors.

### 11.2. Metrics to Watch

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_samples_retried_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

~~~promql
rate(prometheus_remote_storage_samples_dropped_total[5m])
~~~

~~~promql
time() -
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Names and labels vary across Prometheus versions and sample types; inspect `/metrics` on the live process. `samples_pending` tracks queue memory samples, **not the full WAL backlog**. Timestamp lag can also rise when no new input samples arrive; view it alongside append rate/receiver ingest.

### 11.3. Remote Token Cutover

1. Issue a new token for the right tenant with **metrics write** permission only.
2. Receiver accepts both old/new (if supported); never temporarily elevate the token to admin.
3. Update Secret/file on sender, trigger reload/refresh per runtime.
4. Check **successful send throughput** and timestamps on the receiver.
5. Confirm backlog drains and permanent failures cease.
6. With HA systems, monitor each replica, `remote_name`, and HA tracker if present.
7. Revoke old once data arrives in the right tenant and remote queries show fresh samples.
8. Reconcile the cutover window if any failures/drops occurred.

**Important:** HTTP 401/403 usually does not auto-retry like 5xx. Fixing credentials does not recover **already dropped** samples; inspect the WAL window and backfill separately if supported by the backend.

### 11.4. OAuth2: Access Token Cache and Client-Secret Rotation

With `oauth2.client_secret_file`, the client fetches access tokens from `token_url`. When rotating the client secret:

- Ensure the IdP still accepts the old secret until consumers migrate (if policy allows).
- Verify the client fetches a **new token** using the new secret, rather than merely continuing on an unexpired cached access token.
- Monitor token-endpoint errors separately from receiver HTTP auth errors.
- Verify CA and TLS to the token endpoint, proxies, and DNS.
- Check scopes/tenant identity; 2xx from the token endpoint does not guarantee the receiver allows writing to the right tenant.
- Do not confuse the OAuth client secret with the access token; they have different TTLs/rotations.

If a client failed to reread the new file, a cached token can mask the rotation failure until the access token expires. Maintain overlap and monitor for at least one meaningful token-refresh cycle per policy.

### 11.5. Remote Write Can Have Multiple Destinations

With primary and DR endpoints, do not use a single `sum(samples_failed_total)` dropping `remote_name` during investigation. One healthy receiver can hide 401s on the other.

Each endpoint must have its own identity, Secret path, expiry alert, and receiver-side validation; never revoke a shared credential across both destinations when separate scoped identities can be used.

## 12. Rotating TLS Certificates: Server Leaf, CA Bundle, and Client mTLS

### 12.1. The Trio to Understand Clearly

| Component | Used To | Distributed To |
| --- | --- | --- |
| Server leaf cert + server private key | Server proves hostname and key possession | Exporter, ingress, receiver, Prometheus Web, Alertmanager server |
| Trust CA bundle | Client decides whether server cert is trusted | Prometheus/Grafana/Alertmanager/clients |
| Client leaf cert + client private key | Client proves identity to mTLS server | Prometheus outbound or Grafana/other clients |
| Client CA/trust + authorization policy | Server verifies and **permits** client identity | Exporter/receiver/Prometheus Web if mTLS |

A chain may contain leaf + intermediate CAs; do not confuse intermediate chains with root trust. The server leaf's SAN (Subject Alternative Name) must match the DNS/IP the client connects to or the configured `server_name`. Common Name is not a reliable substitute for SAN in modern TLS.

### 12.2. Replacing a Server Leaf Cert While Keeping the Same CA

When the new cert is issued by the **same CA already trusted by clients** and SAN/identity stay unchanged:

1. Issue the new certificate with valid SAN, `serverAuth` EKU, and validity window.
2. Distribute matching cert + private key **as a pair** at the same revision.
3. Ensure the server TLS handler loads the new revision (hot-read, reload, or rolling restart).
4. Test a **fresh** TLS handshake from a client vantage matching Prometheus.
5. Confirm uninterrupted `up=1`/`remote_write` 2xx.
6. Revoke/delete the old key per PKI policy after verification; if the old key leaked, security incident procedures take priority.

If the server terminates TLS at a reverse proxy/service mesh, update the cert at the **actual TLS termination point**, not only a Secret inside an application Pod.

### 12.3. Rotating a CA Must Distribute Trust Before Swapping the Leaf

This scenario easily causes widespread outages:

~~~mermaid
flowchart TD
    C1["Client trusts old CA"] --> C2["Distribute CA bundle: old + new"]
    C2 --> C3["Verify all Prometheus replicas trust both"]
    C3 --> S1["Server switches to cert signed by new CA"]
    S1 --> V["Check TLS/SAN/mTLS + 2xx"]
    V --> R["Remove old CA from client trust after overlap"]
~~~

**Safe order:** new trust is deployed to clients **before** servers use leaves signed by the new CA. If the server switches CAs first, Prometheus immediately reports `x509: certificate signed by unknown authority` across all targets or remote endpoints.

With combined CA bundles, monitor size, `ca_file` paths, read permissions, and whether apps reloaded the new bundle. Never leave the old CA trusted indefinitely once it should be retired.

### 12.4. Rotating mTLS Client Cert/Key

The order differs from server CA rotation:

1. Receiver/exporter adds trust for the **new client CA** and authorization policy permitting the new client identity.
2. Client issues/installs the matching `cert_file`/`key_file` pair atomically.
3. Verify TLS handshake + authorization layer/business endpoint returning 2xx.
4. Once all scrapers/replicas have migrated, stop accepting the old cert/identity.
5. Update CA trust/CRL/OCSP if supported by PKI policy and verify revocation.

A successful mTLS handshake **does not prove** the client is allowed to read metrics. The server may require a specific SAN/SPIFFE identity, service account mapping, or ACL.

### 12.5. Commands to Check PEMs and Expiry Without Printing Private Keys

Inspect a public certificate file in an authorized environment:

~~~bash
openssl x509 -in /secure/certs/metrics-server.crt \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

Check that the certificate remains valid long enough, e.g., over 30 days:

~~~bash
openssl x509 -in /secure/certs/metrics-server.crt \
  -checkend 2592000 -noout
~~~

`2592000` seconds = 30 days. A non-zero exit status means the cert expires before the threshold or a file/format error occurred; check stderr to distinguish. Inspect only the certificate file (never the private key). Never paste PEM keys or print `openssl pkey -text` into logs.

Verify chain/hostname against an approved CA:

~~~bash
openssl verify \
  -CAfile /secure/certs/platform-ca.pem \
  -verify_hostname metrics.example.internal \
  /secure/certs/metrics-server.crt
~~~

This is a file check: if the server must send intermediate certs while the file holds only the leaf, ensure the proper chain per your OpenSSL/PKI environment. Live handshake verification still requires a network test.

### 12.6. Checking the Handshake from Client Vantage

~~~bash
openssl s_client \
  -connect metrics.example.internal:443 \
  -servername metrics.example.internal \
  -CAfile /secure/certs/platform-ca.pem \
  -verify_return_error </dev/null
~~~

This displays the public certificate chain and verification status **without needing a private key** when the server does not require mTLS. If mTLS is mandatory, test with a lab-issued test client cert/key protecting file permissions. Never use `-verify 0` or `insecure_skip_verify: true` as a production fix.

Note that `s_client` can succeed at TCP/TLS while the HTTP API still returns 401/403 due to application-level authorization. Test both layers.

### 12.7. Typical Certificate Errors

| Error | Common Cause | Resolution |
| --- | --- | --- |
| `certificate signed by unknown authority` | Client lacks trust for issuing CA/intermediate | Distribute proper CA bundle and reload |
| `certificate is valid for X, not Y` | SAN/host/server_name mismatch | Issue cert with right SAN; fix endpoint identity |
| `certificate has expired or is not yet valid` | Expired cert or clock skew | Issue new cert; verify NTP |
| `tls: bad certificate` | Cert/key mismatch or untrusted client cert | Check both sides, CA, and EKU |
| `remote error: tls: handshake failure` | Incompatible TLS version/ciphers/mTLS policy | Compare min/max versions and policies |
| TLS handshake OK, HTTP 403 | Identity verified yet lacks permission | Fix ACL/tenant/token/role; keep TLS verify enabled |
| One replica OK, one replica FAIL | Different Secret projection/reload/config revision | Inspect each Pod, mounted paths, and cert fingerprints |

## 13. Alertmanager and Notification Secrets

### 13.1. Two Connection Paths to Protect Separately

~~~text
Prometheus -> Alertmanager HTTPS API
Alertmanager -> Email/Slack/PagerDuty/Webhook endpoint
~~~

Prometheus has authentication/TLS config when sending alerts to Alertmanager. Alertmanager has its own credentials when sending notifications. A system can evaluate alerts as **Firing** normally yet fail to deliver notifications because a webhook token expired.

### 13.2. Prometheus Sending Alerts Over HTTPS to Alertmanager

Prometheus example:

~~~yaml
alerting:
  alertmanagers:
    - scheme: https
      static_configs:
        - targets:
            - alertmanager-1.internal:9093
            - alertmanager-2.internal:9093
      tls_config:
        ca_file: /etc/prometheus/certs/alertmanager-ca.pem
        server_name: alertmanager.internal
      basic_auth:
        username: prometheus-alert-sender
        password_file: /etc/prometheus/credentials/alertmanager.password
~~~

This is an example; verify the server cert SAN matches `server_name` and check actual ports/paths. In Alertmanager HA with multiple peers, Prometheus should send to **all instances** per HA guidance rather than through an LB picking one peer at random.

### 13.3. Notification Receiver Credentials Differ from Scrape Credentials

Alertmanager configuration supports HTTP client auth and TLS across many notification integrations (such as webhooks). Fields like `basic_auth.password_file` and `authorization.credentials_file` apply depending on integration/version; not every receiver shares the exact same structure.

Example webhook receiver config **for lab use only**:

~~~yaml
route:
  receiver: lab-webhook

receivers:
  - name: lab-webhook
    webhook_configs:
      - url: https://alerts.example.internal/receive
        http_config:
          authorization:
            type: Bearer
            credentials_file: /etc/alertmanager/secrets/webhook.token
          tls_config:
            ca_file: /etc/alertmanager/certs/platform-ca.pem
~~~

Avoid embedding tokens inside webhook URL paths/query strings, as URLs appear in logs or screenshots. Use Secret files with clear lifecycles/ownership and verify how your Alertmanager version/manager reads new files after rotation.

### 13.4. Alertmanager HA: Rotation Must Reach All Peers

With three Alertmanager replicas:

- Each peer needs valid TLS/server identity matching its hostname.
- Route/receiver credentials must be updated on **all peers**.
- Rotation must ensure no peer keeps using the old token after the receiver revokes it.
- Network partitions can cause duplicate notifications; do not confuse them with credential errors.
- Separate failures on Prometheus → Alertmanager from Alertmanager → downstream; check logs and metrics on both legs.

### 13.5. Validate and Reload

~~~bash
amtool check-config /etc/alertmanager/alertmanager.yml
~~~

Use `amtool` matching your Alertmanager version. This validates configuration syntax, not whether every peer has loaded new Secret file contents or whether webhooks return 2xx. Alertmanager has its own reload semantics (SIGHUP/configured lifecycle) and Web TLS reload mechanisms; do not blindly assume Prometheus scrape rules apply.

## 14. Monitoring Secret Lifecycles, Certificates, and Failure Rates

### 14.1. Monitor Outcomes Rather Than Just File Edits

End-to-end signals:

| Axis | Metrics/Sources | Post-Rotation Signals |
| --- | --- | --- |
| HTTP scrape | `up`, Targets Last Error, `scrape_samples_scraped` | 401/403/x509/timeout; missing data |
| Remote write | pending/retried/failed/dropped, highest sent timestamp | Failures or lag increasing |
| Rule evaluation | rule evaluation failures and active rules | Rules fail to load or data sources absent |
| Alert delivery | Alertmanager notifications failed counters/logs | Alerts firing without notifying |
| TLS certificate expiry | Probe/cert-exporter metric deployed by team | Cert near expiry, SAN/chain error |
| Secret propagation | Kubernetes Secret `resourceVersion`, mount/rollout state | API updated yet Pod still uses old |
| Prometheus reload | `prometheus_config_last_reload_successful` | Reload failure, stale config active |
| Operator reconcile | Operator Events/logs/reconcile metrics | `SecretKeySelector` missing key or permission |

Some metric names depend on version. Verify against live `/metrics` before creating production alerts.

### 14.2. PromQL to Detect Scrape Failures and Missing Targets

~~~promql
up{job="checkout"} == 0
~~~

~~~promql
absent_over_time(up{job="checkout",instance="checkout-a:8443"}[5m])
~~~

`up=0` only indicates an **active target scrape failed**; if a monitor is dropped from discovery or all target labels change, the expression may yield **no series**. `absent_over_time` checks whether a specific selector is missing across a window and does not replace system-wide expected-target inventory.

### 14.3. PromQL for Remote Write Lag and Permanent Errors

~~~promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

~~~promql
sum by(remote_name) (
  increase(prometheus_remote_storage_samples_failed_total[10m])
)
~~~

~~~promql
sum by(remote_name) (
  rate(prometheus_remote_storage_samples_retried_total[5m])
)
~~~

If `remote_name` does not exist in your version, group by actual labels; never write a query yielding empty output and mistake it for zero errors. Lag can climb when sources produce no new samples; pair with append rate/incoming samples.

### 14.4. Expiry Alerts Using a Trusted Source Metric

An operations-deployed cert-monitor/exporter might emit:

~~~text
monitoring_tls_certificate_not_after_timestamp_seconds{
  endpoint="metrics.example.internal:443"
} 1790000000
~~~

This is a **custom illustrative metric name, not a built-in Prometheus metric**, and the timestamp is likewise illustrative.

Alert when under 14 days remain:

~~~promql
monitoring_tls_certificate_not_after_timestamp_seconds - time()
  < 14 * 24 * 3600
~~~

If the exporter/metric vanishes, the expression stops firing; add missing-inventory and probe-health alerts. With certificates across many endpoints, ensure labels match expected services/tenants and never put tokens/private keys into labels.

### 14.5. Rotation SLOs

A rotation program should track:

- % of credentials rotated ahead of expiry with sufficient buffer.
- % of endpoints/replicas using the new revision prior to revoking the old one.
- Count of scrape failures and failed `remote_write` samples caused by rotation.
- Time from Secret API update to validated HTTP 2xx at the final consumer.
- Count of certs under the expiry threshold and count of x509 failures.
- Notification delivery success during Alertmanager credential cutovers.
- Presence of audit/rollback plans and revocation evidence per credential.

Rotation succeeds when the **protected function remains operational**, not merely when the Secret API `resourceVersion` increments.

## 15. Runbook: Targets DOWN or Remote Write Errors After Rotating Secrets/Certs

### 15.1. Record Scope Without Exposing Secrets During Investigation

Start an incident sheet:

~~~text
Incident start:
Affected Prometheus replica/shard:
Scrape job / remote endpoint / Alertmanager route:
Kubernetes cluster, namespace, Secret name + key (NO value):
Secret revision / non-sensitive credential ID:
Certificate serial / issuer / notAfter (no private key):
Change/rotation timestamp:
Observed HTTP status or TLS error:
Last successful scrape / remote send / alert delivery:
Expected overlap old/new:
Rollback owner and procedure:
~~~

Never paste raw `kubectl get secret -o yaml`, bearer tokens, passwords, private keys, or full env dumps into incident channels. Use correlation IDs, non-sensitive fingerprints/serials, and metadata instead.

### 15.2. Step 1 — Isolate Error to Scrape, Remote, Web, or Notification

| Evidence | First Suspect | Do Not Do |
| --- | --- | --- |
| Target `up=0` and HTTP 401 | Wrong Bearer/basic credential or auth realm | Enable `insecure_skip_verify` |
| Target `up=0` and HTTP 403 | Valid identity lacking permission/tenant, or server denial | Grant broader admin privileges |
| `x509 unknown authority` | Wrong or unreloaded CA/intermediate bundle | Skip TLS verification |
| `x509 valid for X not Y` | Server SAN/hostname mismatch | Arbitrarily set `server_name` to bypass |
| TLS bad certificate | mTLS cert/key, server trust, or EKU | Create unmanaged keys |
| `up=1` yet `remote_write` failed rising | Remote receiver credentials/tenant | Edit only ServiceMonitor token |
| Prometheus Web/UI returns 401 | Web Basic Auth/proxy credentials | Open unauthenticated public port |
| Alert firing without notification | Alertmanager → webhook token/network | Edit unrelated PromQL |
| One Pod OK, one Pod fails | Uneven Secret projection/reloader/rollout | Revoke old before both Pods update |
| Nothing changed after Secret update | Env var, `subPath`, mounted path, or consumer did not reload | Wait forever without measuring T0–T4 |

HTTP 429/5xx are a separate class: receiver quotas or transient outages, not necessarily bad tokens. Inspect redacted response/headers/logs.

### 15.3. Step 2 — Secret Object and Where Consumers Point

In Kubernetes, read-only:

~~~bash
kubectl -n apps get secret checkout-scrape-auth \
  -o jsonpath='{.metadata.name} {.metadata.resourceVersion}'
kubectl -n apps get secret checkout-scrape-auth -o json \
  | jq -r '.data | keys[]'
kubectl -n apps get servicemonitor checkout-secure -o yaml
kubectl -n monitoring get prometheus k8s -o yaml
~~~

Check:

- Is `SecretKeySelector`'s namespace right?
- Does the Secret contain keys `token`, `tls.crt`, `tls.key`, or `ca.crt` matching references?
- Is the monitor CR selected by Prometheus?
- If using `spec.secrets`, is the mount path accurate?
- Are `subPath`, env vars, or `immutable` Secrets blocking updates?
- Does Operator have permission to read the Secret and reconcile?

Checking Secret names/keys does not prove payload validity; verify contents using a non-printing checker inside a **trusted container/environment**, or compare approved fingerprints/serials. Never build a debug endpoint that echoes tokens.

### 15.4. Step 3 — Compare Generated Config and Runtime

With Prometheus Operator, Secret `prometheus-NAME` normally holds the generated config under `prometheus.yaml.gz`. Compare **job names and file paths** without copying secret values into tickets. Check Operator Events/logs for invalid Secret references, then config-reloader/reload metrics.

In Prometheus:

~~~promql
prometheus_config_last_reload_successful
~~~

And via the protected Web API:

~~~text
GET /api/v1/status/config
GET /api/v1/targets
GET /api/v1/rules
~~~

`status/config` may mask secrets, yet operators must still **treat config output as controlled metadata** and never publish it. A successful reload does not prove targets authenticate cleanly; verify HTTP 2xx and real metric data.

### 15.5. Step 4 — Check TLS Without Disabling Verification

From the right client network vantage:

~~~bash
openssl s_client \
  -connect metrics.example.internal:443 \
  -servername metrics.example.internal \
  -CAfile /secure/ca/receiver-bundle.pem \
  -verify_return_error </dev/null
~~~

If verification fails, check cert chain, SAN, issuer, validity/NTP, and trust path. Behind ingress/service mesh, inspect the hostname/port **actually** called by Prometheus, not just the application Pod's cert.

If TLS succeeds yet HTTP returns 401/403, move on to auth/tenant/RBAC. Stop altering CAs.

### 15.6. Step 5 — Remediate by Failure Class

| Scenario | Recommended Action |
| --- | --- |
| Old token revoked too early | Temporarily re-enable old acceptance if security policy allows; or accelerate cutover to new across all consumers |
| New token has wrong scope | Issue least-privilege identity/scope; verify tenant |
| Kubelet has not updated volume | Check T1, kubelet health; ensure mount avoids `subPath` |
| Env var holds old token | Rolling restart/recreate affected workloads per change procedure |
| Config-reloader malfunctioning | Check logs/volume/reload status; fix controller instead of patching generated config |
| OAuth2 token acquisition fails | Check IdP availability, client secret, scopes, token URL TLS |
| Server leaf changed CA before client | Restore old+new trust, then rotate leaf in proper order |
| mTLS cert/key mismatch | Reissue matched-revision pair and update atomically |
| Remote 401 dropped samples | Reconcile WAL/failed/drop counts, consider supported backfill if needed |
| Web/API lost access | Use approved break-glass channel; never open unauthenticated public endpoints |
| Alertmanager webhook 403 | Fix notification credential/receiver ACL; check all Alertmanager peers |

### 15.7. Step 6 — Reconcile Data Loss and RPO

Once services return 2xx:

1. Watch scrape targets sustain `up=1` over multiple consecutive intervals.
2. Confirm business metrics resume ingesting, not only internal `up`.
3. For `remote_write`, inspect highest sent timestamps, failed/dropped samples, and backlog.
4. Query the receiver before/during/after rotation for the right tenant/labels.
5. Separate **scrape gaps** (samples never collected) from **transport gaps** (samples scraped locally yet undelivered remotely).
6. If WAL aged out or samples suffered non-recoverable drops, never claim automatic backfill.
7. For alerting, verify an end-to-end notification test on the approved route.

A working new credential cannot recover samples **never scraped** during an auth outage. That is why rotations need canaries and overlap.

### 15.8. Step 7 — Close the Change/Incident

Close only when:

- Every required replica/shard/receiver/alert peer runs the right credential revision.
- HTTP 2xx/TLS trust and SAN are proven on **fresh connections**.
- No unexpected new 401/403/x509 errors occur.
- `remote_write`/alerting workflows are verified.
- Old secret is revoked per policy with ID/timestamp evidence saved.
- Zero real credentials exist in Git, logs, tickets, or metric labels.
- Missing data/outage duration is quantified against SLOs.
- Rollback plan, owner, and audit trail are saved.

## 16. Controlled Lab Practice

Labs use **dummy or lab-IdP-issued credentials only**, never production secrets/PKI. Never intentionally break production receivers, Alertmanagers, or CAs.

### Lab A — File-Based Basic and Bearer

1. Spin up a lab test exporter with HTTPS and Basic Auth.
2. Configure Prometheus `basic_auth.password_file` without inline plaintext in scrape YAML.
3. Verify before/after rotating the test password: HTTP 2xx, `up`, Last Error.
4. Repeat with a bearer token via `authorization.credentials_file`.
5. Verify file permissions prevent out-of-scope Pods/containers from reading.
6. Record timestamps for Secret update, projection, reload, and successful scrape.

**Pass criterion:** learner explains why updating a file does not guarantee runtime adoption and proves cutover via metrics/Last Error.

### Lab B — Kubernetes Secret Volume vs. `subPath`

1. Create two test Pods: one mounting the entire Secret directory, one mounting a key via `subPath`.
2. Update the **test** Secret (no real tokens).
3. Observe how long the directory-mounted volume takes to update.
4. Confirm the `subPath` file does not auto-update.
5. Compare a Pod injecting the Secret as an env var, confirming old env persists until restart.
6. Clean up lab Pods and Secrets under proper ownership.

**Pass criterion:** distinguish Kubernetes projection mechanics from application file rereading; know when rolling restarts are required.

### Lab C — CA Overlap and Server Certificate

1. Create an old CA and new CA in a test PKI.
2. Start the lab server with a cert signed by the old CA.
3. Have Prometheus client trust the old CA and verify HTTPS scrapes.
4. Distribute the old+new CA bundle to the client and verify reload/refresh.
5. Switch the server leaf to a cert signed by the new CA with a matching SAN.
6. Verify fresh TLS handshakes, `up`, and app samples.
7. Remove the old CA from client trust after the overlap window.
8. Reverse the order in a **separate lab** to observe `x509 unknown authority`.

**Pass criterion:** learner explains why new trust must be distributed before changing server certs without disabling verification.

### Lab D — mTLS Client Identity

1. Stand up a lab receiver requiring a client cert from a trusted CA.
2. Configure Prometheus with `ca_file`/`cert_file`/`key_file`.
3. Verify TLS handshake and HTTP 2xx.
4. Issue a new client cert from the same or different CA per migration policy.
5. Configure the receiver to trust/allow the new identity, then switch Prometheus.
6. Revoke the old identity once all consumers migrate.
7. Observe errors on cert/key mismatch **in the lab only**.

**Pass criterion:** distinguish server CA verification from server-side authorization of mTLS clients.

### Lab E — Remote Write Token

1. Use a test remote write receiver with a fake token and tenant.
2. Record baseline ingest and remote write counters.
3. Add a new token on the server with dual-acceptance (if supported).
4. Distribute the new Secret to the sender and confirm send throughput and timestamps.
5. Revoke the old token.
6. Intentionally supply an invalid token in the lab to observe 401, failed samples/gaps.
7. Determine whether dropped data auto-resends under your version/receiver.

**Pass criterion:** learner avoids confusing `up=1` with `remote_write` acceptance by the receiver.

### Lab F — Web TLS and Alertmanager Webhook

1. Run lab Prometheus with `--web.config.file` and a test bcrypt hash.
2. Verify unauthenticated requests return 401 and authenticated requests succeed over HTTPS.
3. Rotate the test Web cert and verify a fresh handshake.
4. Configure a lab Alertmanager webhook taking a test bearer token from file.
5. Rotate the token and verify notification delivery after reload.
6. Never expose admin API/lifecycle externally just to simplify the lab.

**Pass criterion:** prove Web server TLS rotation **differs from** scrape/`remote_write` client credential rotation and Alertmanager uses its own delivery path.

## 17. Self-Assessment Questions with Answers

### Question 1 — File or Literal?

A Prometheus scrape config has `authorization.credentials: "secret123"`. How can you reduce the risk of storing tokens in Git/config?

**Answer:** Use `authorization.credentials_file` pointing to a secure path, or Prometheus Operator's `SecretKeySelector`. Files/Secrets still require RBAC, read permissions, and rotation procedures.

### Question 2 — Token in a Secret

`Secret.data.token` exports in YAML as base64. Is it encrypted so someone permitted to read the Secret cannot obtain the token?

**Answer:** No. Base64 is encoding only; encryption at rest, RBAC, and secret management are required.

### Question 3 — `authorization.credentials_file`

A file contains `Bearer abcdef` and `authorization.type=Bearer`. Should the `Bearer` prefix be included in the file?

**Answer:** No. `credentials_file` should supply the **token value**; the client sets the Authorization type per config. Verify exact version/receiver behavior.

### Question 4 — Basic Auth Password

Which field supplies Basic Auth passwords in a Prometheus HTTP client without inlining?

**Answer:** `basic_auth.password_file`, paired with `username` or `username_file` depending on version.

### Question 5 — OAuth2 Client Secret

Can OAuth2 `remote_write` use `client_secret_file` alongside `client_secret`?

**Answer:** No. Both fields are mutually exclusive; file config separates the client secret from main config.

### Question 6 — OAuth2 Cache

After updating `client_secret_file`, `remote_write` still returns 2xx thanks to a cached access token. Can the old secret be revoked immediately?

**Answer:** Not enough evidence yet. Verify at least one **new access token** acquisition using the new client secret and maintain an appropriate overlap period.

### Question 7 — TLS `ca_file`

Does `ca_file` on a Prometheus client present Prometheus's identity to the server?

**Answer:** No. It holds CA trust for Prometheus to **verify the server**. Client identity for mTLS uses `cert_file` + `key_file`.

### Question 8 — TLS `cert_file`/`key_file`

A Prometheus scraper hits an mTLS target. Which files present client identity?

**Answer:** `tls_config.cert_file` and `tls_config.key_file`; the server must trust and authorize the client identity. `ca_file` still verifies the server.

### Question 9 — SAN Mismatch

The CA is right, yet `certificate is valid for X, not Y` occurs. Should `insecure_skip_verify: true` be set?

**Answer:** No. Check DNS/SAN, endpoint hostname, `server_name`, and issue a certificate with the right identity.

### Question 10 — Changing CA

Servers use old CA and need to migrate to new CA. Which order minimizes outages?

**Answer:** Distribute the **old + new** client trust bundle first and verify clients loaded it; switch server leaves to the new CA; verify 2xx/TLS; finally remove the old CA.

### Question 11 — Cert/Key Mismatch

You replace `tls.crt` first and `tls.key` a few minutes later. What is the risk?

**Answer:** Server/client can load a mismatched cert-key pair, causing TLS handshake failures. Use synchronized revisions and atomic swaps or planned reloads.

### Question 12 — Server vs. Client TLS

Prometheus Web/API accepts TLS connections. Can it use `scrape_configs[].tls_config.cert_file` to present the server certificate?

**Answer:** No. Web server TLS is configured via `--web.config.file` and `tls_server_config.cert_file`/`key_file`. Scrape TLS config is for **outbound clients**.

### Question 13 — Web Basic Auth

Can plaintext passwords be put in `web.yml`/`basic_auth_users`?

**Answer:** No. Bcrypt hashes are required, and the file still needs protection. Web Basic Auth users do not have granular Prometheus query-level RBAC.

### Question 14 — Web Hot Reload

Does documentation state Prometheus Web config is reread on every HTTP request?

**Answer:** Yes. Still, file updates must reach the Pod/container; persistent connections/proxies can delay effects, so test fresh requests/handshakes.

### Question 15 — Does Scrape Config Hot-Reload Like Web Config?

Does frequent rereading of Web config mean every `credentials_file` in scrape/remote configs updates instantaneously too?

**Answer:** Never infer that. Check implementation/version behavior, mount propagation, reloaders, and endpoint 2xx responses.

### Question 16 — `subPath`

A Kubernetes Secret is mounted via `subPath` onto a file and the Secret API data changes. Does the container automatically see the new contents?

**Answer:** No. Kubernetes does not auto-update Secrets mounted via `subPath`; change the mount strategy or recreate the Pod.

### Question 17 — Env Var

A Secret is injected as an environment variable. After the Secret object updates, does the env inside the running container update?

**Answer:** No. You must recreate/restart the container or use another dynamic secret-loading mechanism.

### Question 18 — Secret Volume

Kubelet projection has updated the Secret volume. Is Prometheus guaranteed to be using the new token?

**Answer:** Not guaranteed. The runtime may cache/not reread the file, or the reloader may not have triggered. Verify 2xx and live metrics.

### Question 19 — Operator `SecretKeySelector` Namespace

A ServiceMonitor in `apps` references Secret `checkout-auth` in namespace `monitoring` using a key-only selector. Is this valid under standard semantics?

**Answer:** No. A ServiceMonitor's `SecretKeySelector` references a Secret **in the same namespace as the monitor itself**; place/sync a valid Secret there with Operator RBAC.

### Question 20 — `Prometheus.spec.secrets`

A Prometheus CR in `monitoring` sets `spec.secrets: [remote-write-credentials]`. Where must the Secret live and where is it normally mounted?

**Answer:** In namespace `monitoring`, mounted by Operator under `/etc/prometheus/secrets/remote-write-credentials/` inside the Prometheus container per the API reference.

### Question 21 — `SecretKeySelector` vs. File Path

A ServiceMonitor uses `authorization.credentials.name/key`, yet you manually edit the file inside the generated Prometheus Secret. Is this standard management?

**Answer:** No. Update the Operator-managed source Secret/reference; generated configs get overwritten during reconciliation.

### Question 22 — Lost Remote Write Token

Prometheus reports `up=1` on targets while the receiver returns 401 and `samples_failed_total` climbs. Has the data reached remote storage?

**Answer:** Unlikely/not guaranteed; local scraping stays healthy while `remote_write` suffers permanent failures. Check receiver ingestion and reconcile gaps.

### Question 23 — Retries

After fixing a `remote_write` token, are samples dropped due to 401 automatically resent from 15 days of TSDB?

**Answer:** Not by default. WAL-based `remote_write` has limits; backfills must follow backend-supported procedures.

### Question 24 — One Replica Failing

Replica A uses the new token, B still uses the old one, and the server is about to revoke the old token. Can rotation be marked PASS?

**Answer:** No. Verify every HA replica/shard/receiver; otherwise B will hit 401 after revocation.

### Question 25 — Alert Firing Without Notification

Prometheus alert is Firing, and Alertmanager fails sending to a webhook with 401. Should you edit Prometheus scrape selectors?

**Answer:** No. The error is in Alertmanager → webhook credentials/authorization; inspect the receiver route and its separate token.

### Question 26 — HTTP 401 vs. 403

Do 401 and 403 always mean the same expired-token issue?

**Answer:** No. 401 usually means missing/wrong authentication, while 403 usually means an authenticated identity denied permission or tenant policy; final semantics depend on the endpoint. Read redacted responses/logs.

### Question 27 — HTTP 429

`remote_write` returns 429 after rotation. Did the TLS certificate expire?

**Answer:** Not by default. 429 typically indicates rate limits/quotas/backpressure; do not swap CAs/tokens without checking receiver behavior.

### Question 28 — Certificate Expiry

You need an alert when certificates have under 14 days left. Can you rely on a nonexistent built-in Prometheus metric?

**Answer:** You must deploy a cert exporter/probe or organization-defined metric. `monitoring_tls_certificate_not_after_timestamp_seconds` in this lesson is an **illustrative placeholder**, not a built-in Prometheus metric.

### Question 29 — Expiry Alert When Metric Disappears

An alert uses only `cert_not_after - time() < 14d`, and the cert exporter dies. Will the alert fire?

**Answer:** No, if the series disappears; add `up`/inventory/`absent` guards to detect lost monitoring.

### Question 30 — Secret Inspection Command

Is it safe to paste the raw output of `kubectl get secret checkout-auth -o yaml` into a ticket?

**Answer:** No. Output contains base64-encoded credentials; inspect only metadata/key names with redaction and controlled access.

### Question 31 — RPO During Rotation

After one hour of 401 scrape failures, a new token restores `up=1`. Can metrics that were never scraped during that hour be recovered?

**Answer:** No. Samples never scraped by Prometheus do not exist in local WAL/TSDB; successful rotation does not recreate the past.

### Question 32 — Compromised Credential

A token is suspected stolen, while standard policy expects a 24h overlap. Must old/new overlap be preserved for "zero downtime"?

**Answer:** Not rigidly. Incident response may mandate immediate revocation to stop abuse; coordinate urgently with owners and document the availability/RPO tradeoff.

### Question 33 — Post-Rotation Audit

The Secret has a new `resourceVersion`, and one Prometheus returned 2xx. Is that enough evidence to close the change?

**Answer:** No. Check all consumers, replicas/shards, downstream data/alerts, old-token revocation, and verify zero leaked secrets.

### Question 34 — PKI Trust

The server switches to a cert signed by the new CA, yet only one of three Prometheus replicas has the new CA. What happens?

**Answer:** The other two replicas can throw x509 errors and lose data. Distribute trust to **all clients before** changing leaves.

### Question 35 — HTTP 200 Is Not Enough

A Web Basic Auth test returns 200 while `remote_write` returns 401. Is the entire authentication system healthy?

**Answer:** No. Web server, scrape targets, remote receivers, and Alertmanager use separate credentials/paths. Test each path end-to-end.

## 18. Checklist for Productionizing Secrets and Certificate Rotation

### Architecture and Ownership

- [ ] Identified all scrape, `remote_write`/read, Prometheus Web/API, Alertmanager, and downstream webhook flows.
- [ ] Maintained an inventory of Secret name/namespace/key, file paths, credential IDs, owners, expiries, tenants, and consumers.
- [ ] Zero tokens, Basic passwords, OAuth client secrets, or TLS private keys stored in plaintext in Git/Helm values.
- [ ] Recognized Kubernetes Secret base64 **is not encryption**; enabled encryption at rest and proper RBAC.
- [ ] Provisioning/revocation integrates with IdP, KMS, PKI, ExternalSecrets/Vault/CSI, or an approved system.
- [ ] Credentials separated per remote receiver, environment, and tenant following least privilege.
- [ ] Zero credentials placed into URLs, logs, metric labels, annotations, or public tickets.
- [ ] Verified read permissions on host/volumes for Prometheus's process UID/GID.
- [ ] Never granted `cluster-admin` for a scrape job or remote writer.
- [ ] Break-glass access and secret exposures maintain audit trails.

### Prometheus/Operator Configuration

- [ ] Used `basic_auth.password_file` or schema-valid `SecretKeySelector` for Basic Auth.
- [ ] Used `authorization.credentials_file`/Secret references matching schema for Bearer.
- [ ] Used `oauth2.client_secret_file` where OAuth2 client credentials apply.
- [ ] No mutually exclusive auth methods declared on the same HTTP endpoint.
- [ ] Token files have clean formatting without accidentally including a `Bearer` prefix.
- [ ] `tls_config.ca_file` holds the right trust bundle; `cert_file`/`key_file` provide matching client identity.
- [ ] TLS verification enabled; `insecure_skip_verify: true` never used as a production shortcut.
- [ ] Hostnames/SANs, roots/intermediates, EKUs, and minimum TLS versions verified.
- [ ] Web TLS/Basic Auth configured via `--web.config.file`, distinct from outbound scrape config.
- [ ] Web users use bcrypt hashes, never plaintext passwords.
- [ ] Admin/lifecycle endpoints restricted by network and caller permissions.
- [ ] ServiceMonitor `SecretKeySelector`s reference Secrets in the same namespace as the CR with existing keys.
- [ ] Operator has RBAC to read Secrets, Prometheus CR selects monitors, and generated config reconciles cleanly.
- [ ] `Prometheus.spec.secrets` lists only Secrets in the Prometheus CR's namespace.
- [ ] File paths in config match actual mounted paths inside the Prometheus Pod.
- [ ] Never manually edit generated `prometheus-NAME` Secrets or Operator-owned StatefulSets.

### Updates and Verification

- [ ] Understand Secret volumes update eventually; API updates do not equal instant runtime hot reload.
- [ ] Secret files not mounted via `subPath` when hot rotation is needed.
- [ ] Env vars not used for credentials needing rapid refresh without a restart plan.
- [ ] Immutable Secrets use new revision names and migration plans.
- [ ] Synchronized revision mechanisms prevent mismatched cert/key updates.
- [ ] Understand separate refresh behaviors for Web config, main config, remote HTTP clients, and Alertmanager.
- [ ] `promtool check config` run on Prometheus YAML where applicable.
- [ ] `promtool check web-config` run on Web TLS/Basic Auth.
- [ ] `amtool check-config` run on Alertmanager config.
- [ ] Verified config-reloader/reload metrics and Operator Events for CRDs.
- [ ] Verified synthetic requests/targets `up=1`/remote send success prove the new credential works.
- [ ] Checked **all replicas/shards/tenants**, not just one Pod.
- [ ] Verified data at receivers and notifications at final endpoints.
- [ ] Never treated HTTP 200 on Prometheus Web as proof that `remote_write` or alerting is healthy.

### Rotation, PKI, and Zero-Downtime Practices

- [ ] Rotation schedule provides buffer ahead of expiry for deployment, canary, and rollback.
- [ ] New credentials issued **before** revoking old ones during scheduled rotation when backends support overlap.
- [ ] Server/IdP configured to accept the new credential while clients transition.
- [ ] Controlled cutover strategy exists for backends accepting only one credential at a time.
- [ ] Emergency immediate-revocation path exists for compromised credentials.
- [ ] For OAuth2, verified fresh token acquisition after client secret rotation.
- [ ] For CA rotation, distributed old+new trust **before** changing server leaves.
- [ ] For server leaf rotation, cert/key share the same revision with valid SAN.
- [ ] For mTLS client rotation, receiver trusts and authorizes new identity before client cutover.
- [ ] Old CAs/identities are not left trusted indefinitely after overlap.
- [ ] Monitored expiry, trust chains, and certificates across all critical endpoints/peers.
- [ ] Private keys never stored in ConfigMaps or pasted into terminals/tickets.
- [ ] Revocation deadlines, approvers, and rollback conditions defined.

### Monitoring, Incidents, and Post-Checks

- [ ] Alerts configured for scrape failures, especially 401/403/x509 on critical targets.
- [ ] Inventory guards detect targets disappearing from discovery (beyond `up==0`).
- [ ] Monitored `remote_write` permanent failures, dropped samples, backlog, and last sent timestamps.
- [ ] Distinguished `remote_write` auth failures from receiver 429/5xx and handled appropriately.
- [ ] Monitored both Prometheus→Alertmanager and Alertmanager→notification receivers.
- [ ] Independent monitoring exists in case remote observability paths fail.
- [ ] Quantified RPO/scrape gaps/transport gaps during failed cutovers.
- [ ] Never claim automatic backfill of unscraped or WAL-truncated samples.
- [ ] Rehearsed token rotation, CA overlap, mTLS, Secret `subPath`/env vars, and Alertmanager webhooks in lab.
- [ ] Closed changes only when all consumers use the new revision, endpoints return 2xx, data/alerts are complete, and old credentials are revoked.
- [ ] Saved secret-free evidence and audit trails covering timestamps, actors, credential IDs, and business impact.

**Conclusion:** Managing secret files and certificates in Prometheus goes far beyond storing tokens in a Kubernetes Secret or swapping a PEM file. Systems involve **multiple consumers, caches, reloaders, TLS handshakes, target selectors, remote receivers, and notification endpoints**. Safe rotation requires preparing new trust/credentials, enabling concurrent acceptance where possible, migrating consumer groups carefully, verifying **both connectivity and live data**, and then revoking old material. A file updating on disk does not mean Prometheus uses it; `up=1` does not mean `remote_write` succeeds; a Firing alert does not mean a notification arrived. Follow data-path-specific runbooks and never sacrifice TLS verification or least privilege to mask rotation issues.

## References

- [Prometheus — Configuration: HTTP basic_auth, authorization, oauth2, tls_config, remote_write](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — HTTPS and authentication: web.yml, TLS server, and bcrypt users](https://prometheus.io/docs/prometheus/latest/configuration/https/)
- [Prometheus — Guide: Securing Prometheus API and UI with Basic Auth](https://prometheus.io/docs/guides/basic-auth/)
- [Prometheus — promtool check config / web-config](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — HTTP config for promtool (TLS/auth to Prometheus)](https://prometheus.io/docs/prometheus/latest/configuration/promtool/)
- [Prometheus — Remote write tuning and WAL/backpressure](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus Operator — API Reference: SafeAuthorization, BasicAuth, SafeTLSConfig, Prometheus.spec.secrets](https://prometheus-operator.dev/docs/api-reference/api/)
- [Prometheus Operator — Troubleshooting: generated Secret, ServiceMonitor, Operator events](https://prometheus-operator.dev/docs/platform/troubleshooting/)
- [Prometheus Operator — RBAC requirements](https://prometheus-operator.dev/docs/platform/rbac/)
- [kube-prometheus-stack — Upgrade guide: authorization/tlsConfig and chart defaults](https://github.com/prometheus-community/helm-charts/blob/main/charts/kube-prometheus-stack/UPGRADE.md)
- [Alertmanager — Configuration: http_config, webhook_configs, auth, and TLS](https://prometheus.io/docs/alerting/latest/configuration/)
- [Alertmanager — HTTPS and authentication](https://prometheus.io/docs/alerting/latest/https/)
- [Alertmanager — amtool reference](https://prometheus.io/docs/alerting/latest/management_api/)
- [Kubernetes — Secrets: volumes, eventual updates, subPath caveat, and RBAC](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Kubernetes — Distribute credentials securely with Secrets](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/)
- [Kubernetes — Encryption at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/)
- [Kubernetes — Role-Based Access Control](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [OpenSSL — Verification and X.509 command documentation](https://docs.openssl.org/master/man1/openssl-verify/)
