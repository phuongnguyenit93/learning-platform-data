# Auth Files, Certificates, and Dependent Configuration Paths

## 1. Why Does Prometheus Configuration Involve More Than One YAML File?

A Prometheus configuration can look simple when scraping only a public HTTP endpoint. Real-world operational environments, however, typically require:

- Authentication when Prometheus **accesses an exporter** over HTTPS.
- Verifying the CA, DNS name, and sometimes presenting a **client certificate** to scrape targets using mutual TLS (mTLS).
- Protecting **Prometheus's own UI and HTTP API** with HTTPS and HTTP Basic Authentication.
- Reading **rule files**, **file-based service discovery** files, and credential files for `remote_write`.
- Granting read permissions on those files to the **exact process** inside a container or Kubernetes without leaking secrets into Git, logs, or dashboards.

This lesson belongs to the **Configuration** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module and focuses on **auth files, certificates, and dependent configuration paths**. These decisions directly affect scraping, discovery/relabeling, PromQL, recording/alerting rules, TSDB, and Grafana integration: even a single unreadable CA file or expired token can break the metrics pipeline, causing missing-data alerts and blank dashboards.

After this lesson, you will be able to:

1. Distinguish **outbound** authentication (Prometheus as client) from **inbound** authentication (Prometheus as server).
2. Identify the proper roles of `ca_file`, `cert_file`, `key_file`, `password_file`, `credentials_file`, and `--web.config.file`.
3. Organize absolute paths, file mounts, and appropriate access permissions for containers/Kubernetes.
4. Understand how certificate DNS names, CA chains, and certificate lifecycles affect `UP/DOWN` status.
5. Inspect configs, certificates, and secret paths without printing secrets to terminals or logs.
6. Resolve `permission denied`, `no such file`, `x509`, `401/403`, `No data`, and rule/discovery loading errors.

> Scope: design and hands-on guidance. Configurations in this lesson use illustrative paths/domains and placeholders. Never copy real credentials or private keys directly into documentation. Keys, passwords, and tokens must be provisioned by your organization's secrets management system.

## 2. File Map and Trust Boundaries

~~~mermaid
flowchart LR
    C["prometheus.yml"] --> P["Prometheus"]
    P -->|"HTTPS scrape / Basic, Bearer, mTLS"| E["Exporter / Application"]
    P -->|"HTTPS remote_write"| RW["Remote metrics backend"]
    G["Grafana / API client"] -->|"HTTPS + auth"| W["Prometheus web server"]
    W --> P
    SC["CA, client cert/key, token/password files"] -.->|"Read by Prometheus process"| P
    WC["web.yml + server cert/key"] -.->|"Configures inbound HTTPS and Basic Auth"| W
    RF["rules/*.yml"] -->|"Recording / alerting"| P
    FD["discovery/*.json"] -->|"Dynamic targets"| P
    P --> TS[("TSDB: samples, labels, WAL/blocks")]
    P -->|"Firing alerts"| AM["Alertmanager"]
~~~

**Two important connection directions:**

| Direction | What Role Does Prometheus Play? | Where Is Security Configured? |
| --- | --- | --- |
| Prometheus → HTTPS exporter | **Client** calling `/metrics` | Under `scrape_configs`: `scheme`, `tls_config`, `basic_auth`, or `authorization` |
| Prometheus → remote write endpoint | **Client** sending samples | Under `remote_write`: authentication, `tls_config`, and corresponding send options |
| Browser/Grafana → Prometheus UI/API | **Server** receiving HTTP requests | `--web.config.file` flag pointing to web config file (server HTTPS and Basic Auth), or reverse proxy layer |
| Prometheus → Alertmanager | **Client** sending alerts | Under `alerting.alertmanagers`, appropriate auth/TLS options |
| Prometheus → rule/discovery files | **Process reading local files** | `rule_files` and `file_sd_configs.files`, plus filesystem mounts/permissions |

In this context, a **CA certificate** is the certificate/trust chain used to verify peers; **server certificate + private key** are used by a web server to prove its identity; **client certificate + private key** are used when an exporter requires mTLS. A `.pem` file extension alone does not reveal its role: check its contents, ownership, and matching key pair.

### 2.1. Which Files Should Be Treated as Secrets?

| File | Example | Sensitivity Level |
| --- | --- | --- |
| CA certificate | `ca.crt` | Usually not secret, though trust source and integrity still require control |
| Server/client certificate (public portion) | `server.crt`, `client.crt` | Often shareable with relevant parties; contains domain names and org info |
| **Private key** | `server.key`, `client.key` | **Strict secret**; never put in Git/logs/screenshots |
| Scrape password / bearer token | `scrape-password.txt`, `remote-write-token` | **Secret**, can grant access or allow sending data |
| Bcrypt password hash for web Basic Auth | `basic_auth_users` field in `web.yml` | Not a plaintext password, yet still authentication material needing access control and audit trail |
| Scrape/rule/discovery configs | `prometheus.yml`, `alerts.yml`, `targets.json` | May expose endpoints, topology, and labels; never embed secrets here |

TLS does not replace authorization. For example, a metrics endpoint with valid HTTPS that **requires no authentication** still exposes topology details to any client allowed to connect.

## 3. Directory Layout and Dependent Paths

A reference directory layout **inside the Prometheus container**:

~~~text
/etc/prometheus/
├── prometheus.yml
├── web.yml
├── rules/
│   ├── recording.yml
│   └── alerts.yml
├── discovery/
│   └── checkout-targets.json
├── pki/
│   ├── ca.crt
│   ├── client.crt
│   ├── client.key
│   ├── server.crt
│   └── server.key
└── secrets/
    ├── scrape-password.txt
    └── remote-write-token
~~~

This is an **illustrative layout**, not a list of files Prometheus creates automatically. In practice, most `pki` and `secrets` files are mounted via a secrets manager rather than living in the same Git repository as committable configs.

### 3.1. The "Right" Path Is the Path the Process Actually Sees

Suppose an operator has a file on the host machine:

~~~text
./secrets/scrape-password.txt
~~~

And the container mounts it at:

~~~text
/etc/prometheus/secrets/scrape-password.txt
~~~

In Prometheus configuration, **you must reference the path inside the container**:

~~~yaml
basic_auth:
  username: "metrics_reader"
  password_file: /etc/prometheus/secrets/scrape-password.txt
~~~

Do not use the host path `./secrets/...` if the process runs inside a container and that directory is not mounted at that exact path. The same principle applies to Kubernetes: `mountPath` in the Pod is where Prometheus reads, not the path on the cluster operator's laptop.

**Recommendation:** use **absolute paths** for critical file paths such as `rule_files`, `file_sd_configs.files`, TLS certificates, and password/token files. When using relative paths, check the exact resolution rules for the **configuration option, process, and deployment environment in use**; never assume every file resolves relative to `prometheus.yml`'s directory.

### 3.2. "Dependent" Files Are Not Only Secrets

`prometheus.yml` may contain references such as:

~~~yaml
rule_files:
  - /etc/prometheus/rules/recording.yml
  - /etc/prometheus/rules/alerts.yml

scrape_configs:
  - job_name: checkout
    file_sd_configs:
      - files:
          - /etc/prometheus/discovery/checkout-targets.json
        refresh_interval: 1m
~~~

If `alerts.yml` does not exist, has invalid YAML, or is unreadable, loading config/rules may fail. If `checkout-targets.json` does not exist, is malformed, or is empty, the job may have **no valid targets**. Distinguish **config load** failures from **HTTP scrape** failures after targets are populated.

Example file-based discovery JSON format:

~~~json
[
  {
    "targets": ["checkout-exporter.internal.example:9443"],
    "labels": {
      "service": "checkout",
      "environment": "staging"
    }
  }
]
~~~

This file lists **targets and labels**, not a place to store passwords/tokens. Sensitive info and customer-identifying labels should not be placed here either.

## 4. Prometheus as Client: Authenticating Scrapes Over HTTPS

An internal exporter may require HTTPS and HTTP Basic Authentication. Sample configuration:

~~~yaml
scrape_configs:
  - job_name: "checkout-secure"
    scheme: https
    metrics_path: /metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - "checkout-exporter.internal.example:9443"
        labels:
          service: checkout
          environment: staging

    basic_auth:
      username: metrics_reader
      password_file: /etc/prometheus/secrets/scrape-password.txt

    tls_config:
      ca_file: /etc/prometheus/pki/ca.crt
      server_name: checkout-exporter.internal.example
      insecure_skip_verify: false
~~~

**Verification flow:** Prometheus reads the password file on the running host/container; sends an HTTPS request to the exporter; verifies the certificate chain using `ca.crt` and hostname in the certificate; adds the HTTP Basic Auth header; and if the endpoint accepts it, receives the `/metrics` payload.

| Field | Role | Common Mistake |
| --- | --- | --- |
| `scheme: https` | Uses TLS when calling the exporter | Mixing up HTTP/HTTPS causes connection failure |
| `metrics_path` | HTTP path serving metrics | `404` or not an exposition endpoint |
| `basic_auth.username` | Username accepted by exporter | Wrong username → `401` |
| `basic_auth.password_file` | Reads password from file, avoiding plaintext in YAML | File unmounted/unreadable; rotated password |
| `tls_config.ca_file` | CA/trust anchor verifying server certificate | Untrusted CA → `x509` error |
| `tls_config.server_name` | Expected hostname during TLS/SNI verification | Mismatches certificate DNS SAN |
| `insecure_skip_verify: false` | Does not skip TLS verification | Setting `true` as a "quick fix" creates MITM risk |

**Note:** `password_file` contains a **client password readable as text**, making it a secret. It is **not** a bcrypt hash file as used in `basic_auth_users` on the web server side. The two locations serve completely different roles.

### 4.1. HTTP Bearer Token and `credentials_file`

If the exporter uses an `Authorization: Bearer ...` header, the config might look like:

~~~yaml
scrape_configs:
  - job_name: "checkout-bearer"
    scheme: https
    static_configs:
      - targets: ["checkout-exporter.internal.example:9443"]
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/scrape-bearer-token
    tls_config:
      ca_file: /etc/prometheus/pki/ca.crt
      server_name: checkout-exporter.internal.example
~~~

`credentials_file` holds the token for Prometheus to read. Do not configure **conflicting ways of generating an Authorization header simultaneously** in the same job, such as both `basic_auth` and `authorization`. Choose the exact mechanism required by the target and verify behavior on your deployed Prometheus version.

Some exporters may require OAuth 2.0 or another mechanism. In that case, use the corresponding config block and handle client secrets/CAs in the right places; do not assume every HTTPS endpoint uses Bearer tokens.

### 4.2. mTLS: Exporter Requires Prometheus to Present a Client Certificate

With mTLS, **both sides verify each other's identity**. Prometheus still verifies the exporter's server certificate; in addition, the exporter requires Prometheus to present a client certificate accepted by its CA.

~~~yaml
scrape_configs:
  - job_name: "checkout-mtls"
    scheme: https
    static_configs:
      - targets: ["checkout-exporter.internal.example:9443"]

    tls_config:
      ca_file: /etc/prometheus/pki/exporter-ca.crt
      cert_file: /etc/prometheus/pki/client.crt
      key_file: /etc/prometheus/pki/client.key
      server_name: checkout-exporter.internal.example
      insecure_skip_verify: false
~~~

- `ca_file`: verifies the exporter's **server certificate**.
- `cert_file` and `key_file`: certificate and private key for **Prometheus to prove its client identity** to the exporter.
- `server_name`: expected name in the exporter certificate's DNS SAN.

Never swap `server.crt`/`server.key` with `client.crt`/`client.key`. The private key must match the public key in its own certificate, and the client certificate must satisfy the exporter's policy (e.g., client authentication EKU).

If the name in `targets` is an IP or alias not present in the DNS SAN, TLS verification may fail. You can use `server_name` matching the issued certificate, but only when that is genuinely the valid identity of the target service; **never** work around it by disabling TLS verification.

### 4.3. Prometheus Self-Scraping When Web Server Enables HTTPS

In a simple HTTP lab, Prometheus can self-scrape `http://localhost:9090/metrics`. **Once HTTPS/Basic Auth is enabled on the Prometheus web listener**, the self-scrape target must also follow those same security requirements, or `up{job="prometheus"}` can drop from `1` to `0`.

Example illustrating only the relationship, assuming the server certificate contains DNS SAN `prometheus.internal.example`:

~~~yaml
scrape_configs:
  - job_name: "prometheus"
    scheme: https
    static_configs:
      - targets: ["localhost:9090"]
    basic_auth:
      username: monitoring
      password_file: /etc/prometheus/secrets/web-client-password.txt
    tls_config:
      ca_file: /etc/prometheus/pki/web-ca.crt
      server_name: prometheus.internal.example
      insecure_skip_verify: false
~~~

`localhost:9090` is the connection address from the process itself, while `server_name` is the expected TLS identity. The two values may differ intentionally, provided the certificate is valid and the web server enforces that authentication mechanism. Never set an arbitrary `server_name` just to bypass TLS warnings.

## 5. Prometheus as Server: HTTPS and Basic Auth for UI/API

`tls_config` fields inside `scrape_configs` **do not** automatically enable HTTPS on Prometheus's UI. To protect Prometheus's own HTTP listener, configure a **web config** file and pass its path via the startup flag:

~~~text
--web.config.file=/etc/prometheus/web.yml
~~~

Example `web.yml`:

~~~yaml
tls_server_config:
  cert_file: /etc/prometheus/pki/server.crt
  key_file: /etc/prometheus/pki/server.key

basic_auth_users:
  monitoring: "REPLACE_WITH_VALID_BCRYPT_PASSWORD_HASH"
~~~

**The placeholder will not work for real authentication.** Replace it with a valid bcrypt hash generated by an organization-approved tool; **never** put plaintext passwords into `web.yml`. The example above enables TLS and Basic Auth directly on the Prometheus web server. For TLS client authentication, web config may need a client CA and verification policy depending on requirements.

Distinguish credential directions:

| Connection | What Does the Server Use? | What Does the Client Use? |
| --- | --- | --- |
| Browser/Grafana → Prometheus | `server.crt` + `server.key`, `basic_auth_users` | Trusts web server CA, sends valid user/password |
| Prometheus → HTTPS exporter | Exporter's own server certificate/key | `ca_file` to verify exporter, `basic_auth.password_file` or Bearer token if needed |
| Prometheus → mTLS exporter | Exporter verifies client certificate | Prometheus uses `client.crt` + `client.key`, while verifying exporter |

### 5.1. Web Server Startup Example

When running Prometheus directly:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.config.file=/etc/prometheus/web.yml \
  --storage.tsdb.path=/prometheus
~~~

In Compose/Kubernetes, pass the corresponding three arguments to the container process. Mount `prometheus.yml`, `web.yml`, and the certificate/key files at the exact paths inside the **same Prometheus container**. For instance, if you bind-mounted `web.yml` to `/etc/prometheus/web.yml` without passing `--web.config.file` in the command, the web config will not take effect automatically just because the file exists.

### 5.2. Generating a Bcrypt Hash Without Exposing Passwords

You can use a bcrypt-capable tool (such as `htpasswd` in interactive mode) to generate the hash; example syntax on an environment with `htpasswd` installed:

~~~bash
# The tool prompts for the password interactively instead of passing it on the command line.
htpasswd -nBC 12 monitoring
~~~

The command prints a line `monitoring:<bcrypt-hash>`. Copy **only the hash portion** into `basic_auth_users.monitoring`; never store plaintext, and never paste the output into public tickets/chats. Verify bcrypt format compatibility between your tool and your deployed Prometheus web config version.

### 5.3. Reverse Proxies Are Also a Security Boundary

Instead of enabling TLS directly in Prometheus, many organizations deploy a reverse proxy or ingress for TLS termination and edge authentication. In that setup, verify clearly:

1. Clients/Grafana connect to the **proxy** over HTTPS, never directly to an exposed Prometheus port.
2. The proxy enforces authentication, authorization, safe logging, and route/API restrictions.
3. The **proxy → Prometheus** connection remains protected appropriately for the network model.
4. If authentication is configured on both the proxy and directly on Prometheus, the client/proxy must satisfy both layers or delegate properly; avoid `401` errors caused by unaligned designs.

Do not assume Grafana can use `http://localhost:9090` when Prometheus runs in another container. Data source URL and CA/auth must be configured from the **environment executing queries**, usually the Grafana server.

## 6. Read Permissions and Safe Deployment in Containers/Kubernetes

### 6.1. Least-Privilege Permissions

Principles:

- Private keys and secret files should be readable only by the **account running Prometheus** (or an authorized group).
- Never use `chmod 777`, and do not set `0644` on private keys or tokens in multi-user environments where unrelated users could read them.
- When using `0400`, ensure the **UID of the Prometheus process** is the owner with read permission. Setting `0400` owned by root while running Prometheus as a non-root user causes `permission denied`.
- Mount files **read-only** when the process does not need to modify them; manage versions/updates via your secrets delivery system.
- Never put private keys, tokens, or passwords into repositories, Docker image layers, command-line arguments, metric labels, docs, or dashboards.

A filesystem checklist in Linux:

~~~bash
# Check metadata only; never print secret contents.
ls -l /etc/prometheus/prometheus.yml
ls -l /etc/prometheus/web.yml
ls -l /etc/prometheus/pki/
ls -l /etc/prometheus/secrets/

# Check current user account per available OS tools.
id
~~~

`id` in an interactive shell **only** shows that shell's current UID. To confirm Prometheus has read access, verify the **actual UID/GID of the Prometheus process** and permissions on every parent directory and file. Traverse (`x`) permissions on parent directories must also allow access.

### 6.2. Docker Compose: Host Path and Container Path Are Two Separate Concepts

Condensed example illustrating mounts:

~~~yaml
services:
  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --web.config.file=/etc/prometheus/web.yml
      - --storage.tsdb.path=/prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./web.yml:/etc/prometheus/web.yml:ro
      - ./rules:/etc/prometheus/rules:ro
      - ./discovery:/etc/prometheus/discovery:ro
      - ./pki:/etc/prometheus/pki:ro
      - ./secrets:/etc/prometheus/secrets:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"

volumes:
  prometheus-data:
~~~

For **local labs only**. When HTTPS/Basic Auth is enabled as in `web.yml` above, access URLs must use `https://...` with a matching certificate and client authentication. Host `./pki` and `./secrets` folders are examples only; production must provision secrets securely rather than committing them with the project.

`:ro` makes a mount read-only from inside the container; it **does not replace file permissions** and does not prevent authorized host users from reading data. Also, do not set `read_only: true` for the entire container without providing writable storage for TSDB/WAL: Prometheus needs writable storage.

### 6.3. Kubernetes: Separating ConfigMaps and Secrets by Content

In Kubernetes:

- **ConfigMap** can hold non-secret configs: `prometheus.yml`, rules, and suitable discovery files.
- **Secret** (or a secrets manager integration) holds tokens, passwords, private keys, and protected certificates.
- Volumes are mounted at the `mountPath`s written in Prometheus config.
- `defaultMode`, `fsGroup`, `runAsUser`, and relevant security policies determine whether the process can read the files.
- Updating a Secret in Kubernetes does not mean every client in the system **immediately** uses the new credential. Verify volume update behavior and component reload mechanisms.

Never store Secret manifests with base64-encoded data in Git and treat them as encrypted. Base64 is merely encoding; it provides **no** confidentiality.

## 7. TLS Certificates: Verifying the Right CA, Name, and Validity Period

### 7.1. Verification Mechanism

When Prometheus scrapes an HTTPS target, the client must:

1. Connect to the target address and perform the TLS handshake.
2. Verify the server certificate is issued by a trusted CA chain per trust config.
3. Verify the service's DNS/IP name (typically via certificate SAN) matches the expected name.
4. Check validity dates and other constraints; if the endpoint requires mTLS, present the client certificate and private key.
5. Only after TLS succeeds, complete the HTTP request, authenticate, and fetch `/metrics`.

A target can be **application-healthy** yet show `DOWN` in Prometheus due to a certificate error. Never "fix" `x509` errors in `lastError` by disabling TLS verification.

### 7.2. Safe Certificate Inspection Commands

In a lab environment with OpenSSL:

~~~bash
# Read public certificate metadata only.
openssl x509 -in /etc/prometheus/pki/ca.crt -noout -subject -issuer -dates
openssl x509 -in /etc/prometheus/pki/server.crt -noout -subject -issuer -dates -ext subjectAltName

# Verify certificate against trusted CA.
openssl verify -CAfile /etc/prometheus/pki/ca.crt /etc/prometheus/pki/server.crt

# Test TLS endpoint from an environment that can reach host/port.
openssl s_client \
  -connect checkout-exporter.internal.example:9443 \
  -servername checkout-exporter.internal.example \
  -CAfile /etc/prometheus/pki/ca.crt
~~~

These commands use **illustrative paths and domains**. `openssl verify` on a file is only one layer of certificate checking; it does not replace verifying the TLS handshake, endpoint hostname, and required client authentication. To test mTLS, supply the client cert/key pair in an **authorized environment** without printing key contents.

### 7.3. TLS Symptom Table

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `x509: certificate signed by unknown authority` | Missing CA, wrong CA, or incomplete chain | Supply correct CA chain, check `ca_file` and target certificate |
| `x509: certificate is valid for ..., not ...` | DNS SAN does not match target/server name | Use valid hostname / reissue cert, check `server_name` |
| `certificate has expired` | Expired certificate | Issue/deploy new certificate per rotation process |
| `tls: bad certificate` or handshake failure | Mismatched cert/key pair, rejected client auth, or wrong trust policy | Check both sides of mTLS and key read permissions |
| `permission denied` opening key | Wrong UID/GID and permissions/mount | Fix owner/permissions and verify actual running process user |
| TLS connects yet HTTP `401` | Missing or wrong credentials | Check Basic/Bearer token without logging secrets |
| HTTP `403` | Authenticated but lacking permission or denied by policy | Review exporter/proxy policy and account permissions |
| `connection refused` / timeout | Endpoint/port/firewall/network unreachable | Check DNS, service, and network before blaming TLS |

### 7.4. Rotation: Replacing Secrets and Certificates Without Interrupting Monitoring

Recommended workflow:

1. Inventory endpoints, certificate owners, expiration dates, CA trust, and clients needing updates.
2. Issue new credentials/certificates with accurate identities; avoid writing secrets to logs or commits.
3. Plan an **overlap** window where supported so client/server accept both old and new credentials during transition.
4. Update the secret source and ensure container/Pod mounts reflect the new contents.
5. Apply the reload/restart mechanism appropriate to **each file type and Prometheus/exporter version**; do not assume every secret file is automatically re-read on disk changes.
6. Verify `/-/ready`, `/targets`, `up`, `lastError`, and sample queries before revoking old credentials completely.
7. Complete revocation/rotation while monitoring `401`, `x509`, and sample drops.

Key point: **a certificate existing on disk** does not prove the running process uses it; **replacing a file** does not prove new connections succeed. Verify via handshake, scrape status, and query results.

## 8. Validating Configuration and Dependent Paths

### 8.1. Syntax Checking Before Applying

Prometheus provides `promtool` to validate main configuration and rule files.

~~~bash
promtool check config /etc/prometheus/prometheus.yml
promtool check rules /etc/prometheus/rules/alerts.yml
promtool check rules /etc/prometheus/rules/recording.yml
~~~

Run these commands only in an **environment that has Prometheus/promtool and the matching file paths**. With Docker:

~~~bash
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

**Limitations:** valid syntax does not prove exporters are reachable, certificates are trusted, tokens are valid, or Grafana has access. Dependent files must **actually exist and be readable in the environment where the check command runs**. With relative paths in config, working-directory differences can cause check results to differ from runtime.

Never `cat` entire password/token/private key files to debug. In rule files, avoid placing sensitive data in annotations; alert messages can leave the system through many receivers.

### 8.2. Checking Which Paths the Process Actually Sees

In a lab container, check only file existence and metadata:

~~~bash
docker compose exec prometheus \
  ls -l /etc/prometheus/prometheus.yml
docker compose exec prometheus \
  ls -l /etc/prometheus/pki/
docker compose exec prometheus \
  ls -l /etc/prometheus/secrets/
~~~

**Not every** image provides a shell or `ls`. When unavailable, use platform mount/permission inspection tools and Prometheus logs; never swap a production image just to run debug utilities. What matters is verifying the **exact container, UID, filesystem path, and read permission**.

### 8.3. Checking Queries/Targets After Changes

Once configuration is applied successfully, open:

~~~text
https://prometheus.internal.example/targets
~~~

Or use the HTTP API over the appropriate address/TLS/auth. In a lab without TLS on the Prometheus server, visit `http://127.0.0.1:9090/targets`. Do not assume the HTTPS URL above works before DNS, certs, and access permissions are provisioned.

PromQL proves metrics are being ingested:

~~~promql
# Whether the secure target is scraping successfully.
up{job="checkout-secure"}

# Timestamp (Unix seconds) of the latest selected up sample.
timestamp(up{job="checkout-secure"})

# Whether samples exist in the last 5 minutes.
count_over_time(up{job="checkout-secure"}[5m])

# Sign of unusually slow scrapes.
scrape_duration_seconds{job="checkout-secure"}

# Number of samples returned by the target on scrape.
scrape_samples_scraped{job="checkout-secure"}
~~~

For a monitored target:

- `up = 1` means the scrape succeeded.
- `up = 0` means the scrape failed; inspect Targets `lastError` to find the cause.
- **No `up` series** may mean the job was not loaded, the target was dropped by discovery/relabeling, or label selectors do not match.

One `up = 1` check does not confirm sensitive data in labels is safe or dashboards compute SLIs accurately. After verifying connectivity, review metric schemas, relabeling, recording/alerting rules, and data source permissions.

## 9. Guided Lab: Verifying Three Security Layers

This lab is a **conditional verification procedure**; no extra services beyond lesson scope are needed if your learning environment already has an HTTPS exporter and Prometheus. Never create real private keys by copying from documentation.

### Step A — HTTP Self-Scrape and Non-Sensitive Dependent Files

Start with a job scraping Prometheus itself to verify installation and TSDB:

~~~yaml
global:
  scrape_interval: 15s

rule_files:
  - /etc/prometheus/rules/alerts.yml

scrape_configs:
  - job_name: "prometheus"
    static_configs:
      - targets: ["localhost:9090"]
~~~

Example rule file:

~~~yaml
groups:
  - name: prometheus-selfcheck
    rules:
      - alert: PrometheusSelfScrapeFailed
        expr: up{job="prometheus"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus self-scrape failed"
~~~

This alert works only while the server can still evaluate rules; **a completely dead Prometheus cannot fire alerts about its own outage**. Production needs external monitoring/HA to check availability from outside.

Test in order: `promtool check config`, `/-/ready`, `/targets`, and `up{job="prometheus"}`. If the rule file does not exist at the specified path, provide it before starting (or omit `rule_files` from a lab config before learning rules).

### Step B — Add an HTTPS Exporter With Basic Auth

When a test exporter provisioned with HTTPS and its own user/password is ready, add the `checkout-secure` job as in Section 4. Remember to mount `ca.crt` and `scrape-password.txt`, check Prometheus's UID, and keep `insecure_skip_verify: false`. Open Targets and observe:

1. Target appears in the list → discovery and job config loaded.
2. Target is `UP` → latest scrape succeeded.
3. `up{job="checkout-secure"} == 1` returns results → target samples are queryable.
4. Application metrics have expected labels → data ingested; no tokens/passwords in labels.

If `UP` yet application metrics are missing, check endpoint exposition, `metric_relabel_configs`, metric names, labels, and query time ranges.

### Step C — Protect UI/API and Test Client Access

When deploying `web.yml` and `--web.config.file`, connect via an HTTPS URL matching the certificate name. Verify HTTP status using a tool supporting CA trust and Basic Authentication; for example:

~~~bash
# On a machine with the CA trust file and proper network reachability.
# curl -u prompts for the password interactively when no password is in the argument.
curl --cacert /path/to/web-ca.crt \
  --user monitoring \
  https://prometheus.internal.example/-/ready
~~~

**Never pass passwords/tokens in URLs or on the command line** (e.g., `--user user:plaintext`) because shell history and process inspection expose them. When operating via a reverse proxy/Grafana, configure CA/auth on that client and ensure no unprotected HTTP path bypasses security.

### Step D — Induce a Controlled Failure

In an **isolated lab**, point `ca_file` on the test job to an untrusted CA and reload config per your test procedure. Expect the target to switch to `DOWN` with a TLS verification message (`x509` or handshake error). Restore the right CA, re-apply config, and confirm `UP`. Never run this test in production.

To test a path failure, point `password_file` to a nonexistent file **in a lab only**. Observe the config load or scrape error message; restore immediately. Never create an empty password file and use it in a real system.

## 10. Incident Classification and Troubleshooting Table

| Symptom | Suspected Stage | What to Check |
| --- | --- | --- |
| Prometheus fails to start/load config | YAML, rule files, web config, filesystem | `promtool check config`, logs, paths/permissions |
| `open ...: no such file or directory` | Wrong mount or host path used inside container | Compare `mountPath` and path seen by Prometheus |
| `permission denied` on key/token | UID/GID/permissions | Check owner, mode, parent directory traverse permissions, and process user |
| `x509: certificate signed by unknown authority` | TLS trust | Check CA chain, `ca_file`, server cert |
| Certificate mismatches DNS | TLS hostname | Certificate SAN, `server_name`, and target name |
| `401 Unauthorized` | Basic/Bearer auth | Check user, credential file, rotation window, and auth server |
| `403 Forbidden` | Endpoint access rights | Check exporter/proxy/backend policy |
| HTTPS web UI works yet self-scrape is `DOWN` | Loopback scrape not updated to HTTPS/auth | Fix `scheme`, CA, password, and hostname for self-target |
| `rule_files` generates no alerts | Rule file unreadable or not loaded | Config path, `promtool check rules`, Rules/Alerts pages |
| File SD has no targets | Discovery file/JSON/path or relabeling | JSON schema, `file_sd_configs.files`, Targets/Service Discovery |
| Targets `UP` yet Grafana shows `No data` | Query, labels, time range, data source | Run query in Prometheus first; check Grafana URL/auth |
| Remote write suddenly fails auth | Remote backend token/cert | Check remote write logs/metrics, write permissions, CA, rotation |
| Prometheus CPU/TSDB spikes | Labels/cardinality or scrape frequency | Check `prometheus_tsdb_head_series` and metric schema; never disable TLS as a fix |

**Investigate in order:** is the path right and readable → did Prometheus load the config → is DNS/network reachable → is the TLS chain/hostname valid → are credentials valid/authorized → does `up` have samples → are PromQL/Grafana filtering wrong labels/time ranges.

### 10.1. Data That Must Never Be Exposed While Debugging

Never paste into tickets, screenshots, console logs, or shared docs:

- Contents of `client.key`, `server.key`, tokens, password files, cookies.
- Authorization headers or URLs containing secret query parameters.
- Configs populated with plaintext passwords in `basic_auth.password` or `authorization.credentials`.
- Discovery files/target labels containing customer names, PII, or sensitive network details not meant for disclosure.

When providing evidence, share **HTTP status**, config key names, redacted paths, TLS error category, incident timestamp, and safe aggregated labels; never print full payloads containing secrets.

## 11. Pre-Production Checklists

### 11.1. Configuration and Filesystem Checks

- [ ] `prometheus.yml` is mounted properly; the path in `--config.file` is valid.
- [ ] `--web.config.file` is specified if using web config directly; file content/format is valid.
- [ ] Paths in `rule_files` and `file_sd_configs.files` point to resources that actually exist.
- [ ] CA, public certificates, and private keys are in place; paths in config match paths seen by Prometheus at runtime.
- [ ] Process UID/GID has read permission on needed files and write permission on TSDB.
- [ ] Tokens/passwords/private keys are absent from Git, image layers, logs, dashboards, and metric labels.

### 11.2. Authentication and Operations Checks

- [ ] Identified whether Prometheus acts as **client** or **server** on every connection.
- [ ] HTTPS exporters verify CA chain and hostname; `insecure_skip_verify` is not enabled in production.
- [ ] Basic Auth or Bearer token matches target server; no conflicting Authorization mechanisms configured.
- [ ] mTLS client cert/key pair matches and trust policy tested where targets require it.
- [ ] After enabling TLS/auth on Prometheus web UI, self-scrape and Grafana also connect with proper HTTPS/CA/auth.
- [ ] Rule/discovery files and credentials have owners, rotation schedules, expiration tracking, and tested reload mechanisms.
- [ ] `promtool check config` PASSES; runtime is ready; expected targets are `UP`; PromQL `up` and key metrics have samples.
- [ ] Monitoring `401/403`, `x509`, scrape durations, series counts, and remote write/alerting errors.

## 12. Self-Check Questions

1. Why does `tls_config.ca_file` inside `scrape_configs` not automatically protect Prometheus's UI with HTTPS?
2. After enabling `--web.config.file` and HTTPS on Prometheus, why might self-scraping `localhost:9090` suddenly report `DOWN`?
3. Distinguish `basic_auth.password_file` from the bcrypt hash value in `basic_auth_users`.
4. A path `./secrets/token` exists on the host machine, yet Prometheus in a container reports `no such file`. What must you investigate?
5. If an exporter requires mTLS, what roles do `ca_file`, `cert_file`, and `key_file` serve on Prometheus?
6. Why should `insecure_skip_verify: true` not be used to resolve hostname mismatch certificate errors in production?
7. Why must discovery files and rule files have read permission even though they do not directly contain credentials?
8. Why can mounting the right CA still leave a process unable to read a `0400` private key owned by root?
9. If `metric_relabel_configs` is used to drop a metric containing a secret, does that erase all previously stored or remote-written copies?
10. When `promtool check config` PASSES yet `up{job="checkout-secure"} == 0`, what do you check next?
11. A client certificate is rotated and the mounted file updated, yet the target still returns `401`. What non-TLS causes are possible?
12. Grafana accesses Prometheus over HTTPS and reports a certificate trust error. Which side needs the CA file?
13. When changing `web.yml` or a Secret in Kubernetes, why must you verify the process's reload/restart mechanism?
14. Why does `sum by (service)(rate(metric[5m]))` hide a label in **query results** without scrubbing sensitive data already ingested?

**Comparison hints:** (1) Scrape TLS is outbound; web TLS is inbound. (2) Self-scrape must update scheme/CA/auth. (3) Password file is a client secret; web auth uses a bcrypt hash stored server-side. (4) Container path and mounts. (5) CA verifies server; cert/key prove client. (6) Loses TLS identity verification. (7) Prometheus must read dependent configs on load/update. (8) Process UID lacks permission to read root-owned file. (9) No, only affects new streams at the filter point. (10) Network, TLS, auth, target `lastError`, secret version. (11) Token/Basic policy, auth proxy, account permissions. (12) Grafana client or proxy validating the server certificate. (13) A new file does not guarantee the process is using it. (14) Aggregation only computes result series.

## 13. Official References

- [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — syntax for `scrape_configs`, `tls_config`, `basic_auth`, `authorization`, `rule_files`, `file_sd_configs`, and `remote_write`.
- [Prometheus HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/) — `--web.config.file`, server HTTPS, and Basic Authentication for web UI/API.
- [Prometheus basic auth guide](https://prometheus.io/docs/guides/basic-auth/) — configuring bcrypt hashes and direct Prometheus authentication.
- [Prometheus recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — configuring and evaluating recording rules.
- [Prometheus alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — rules and alert lifecycles before reaching Alertmanager.

**Learning conclusion:** Prometheus security and reliability depend on both **configuration contents** and **the files the process can actually read**. Distinguish inbound/outbound authentication, enforce proper CA and hostname verification, mount secrets at runtime paths, grant least-privilege permissions, validate before applying, and verify outcomes via Targets/PromQL. A "valid YAML" configuration file is only the first step; the system is ready only when collection, storage, alerting, and querying work as intended.
