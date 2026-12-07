# TLS and Client-Side Authentication When Scraping Targets

An SRE team wants Prometheus to scrape the endpoint <code>https://payments-metrics.monitoring.svc:9443/metrics</code> inside an internal Kubernetes network. The endpoint requires TLS signed by a private CA, allows only Prometheus instances with a valid client certificate, and also checks a Bearer token for metric access policy. From an admin workstation, <code>curl -k</code> returns HTTP 200, yet on Prometheus the target shows <code>up=0</code> with the message <code>x509: certificate signed by unknown authority</code>. The team plans to set <code>insecure_skip_verify: true</code> to get metrics quickly.

That is handling **the wrong trust boundary**. TLS is not a single configuration flag; the system must know **who authenticates whom**, **which CA signed the certificate**, **which DNS name is certified**, **where client credentials live**, **whether TLS terminates at the application or proxy**, and **how to verify without exposing secrets**. An endpoint returning HTTP 200 does not prove that every authentication step is securely configured.

This lesson belongs to the **Security** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, covering Prometheus operations from scraping/discovery/relabeling, PromQL querying, recording/alerting rules, and TSDB to Grafana and performance/cardinality issues. The focus is on **TLS and authentication on the Prometheus side, acting as an HTTP client scraping targets** — distinct from HTTPS configuration for Prometheus's own web UI and distinct from authentication for Remote Write.

> **Overarching safety rule:** all domain names, secret paths, and endpoints in this lesson are illustrative fixtures; there are no real private keys, Bearer tokens, or passwords. Verification commands use authorized resources and never send credentials to untrusted hosts. Never disable TLS validation to turn an authentication failure into a target UP in production.

## 1. Learning Objectives

After studying this lesson, you can:

1. Distinguish TLS encryption, **server authentication**, **mTLS client-certificate authentication**, HTTP Basic, Bearer, and OAuth2.
2. Understand Prometheus's role as an **HTTP client** and the exporter/proxy's role as an **HTTPS server** during a scrape.
3. Explain CA trust, certificate chains, SANs, DNS/SNI, expiration, EKUs, and why <code>insecure_skip_verify</code> is dangerous.
4. Configure <code>scheme: https</code>, <code>tls_config.ca_file</code>, <code>server_name</code>, <code>cert_file</code>, and <code>key_file</code> in a scrape job.
5. Know when only server TLS is needed, when mTLS is needed, and when an HTTP authorization layer is also required.
6. Use <code>basic_auth.password_file</code>, <code>authorization.credentials_file</code>, or <code>oauth2.client_secret_file</code> in the proper locations.
7. Distinguish target scrape credentials from credentials for Kubernetes service discovery, proxies, Alertmanager, Remote Write, or the Prometheus UI.
8. Trace TLS paths across Services, Ingresses, sidecars, reverse proxies, and service meshes to identify TLS termination points.
9. Verify file read permissions, full certificate chains, cert/key matching, DNS SAN accuracy, and certificate rotation.
10. Diagnose handshake failures, x509 errors, HTTP 401/403/404/5xx, timeouts, and stale targets.
11. Know what <code>promtool check config</code> validates and what it **cannot** validate.
12. Monitor <code>up</code>, <code>scrape_duration_seconds</code>, <code>scrape_samples_scraped</code>, <code>lastError</code>, certificate expiry, and security incidents.
13. Write a read-only lab procedure, canary, rollback, and secret management process following least privilege.

## 2. Three Layers to Separate When Speaking of "Secure Prometheus Scraping"

~~~mermaid
flowchart LR
    P["Prometheus<br/>HTTP client"] -->|"1. TLS handshake<br/>verify server CA + SAN"| S["Target HTTPS endpoint"]
    P -->|"2. Client cert (if mTLS)<br/>server verifies client CA"| S
    P -->|"3. HTTP GET /metrics<br/>Bearer/Basic (if required)"| S
    S -->|"4. HTTP 200<br/>metrics exposition"| P
    P --> TSDB["Prometheus TSDB / PromQL"]
~~~

Three protection layers are often confused:

| Layer | What Does That Party Prove? | Tools/Configuration |
|---|---|---|
| **Server TLS** | The endpoint truly owns the DNS identity in a certificate signed by a trusted CA; connection is encrypted | <code>scheme: https</code>, <code>tls_config.ca_file</code>, hostname/SAN |
| **mTLS** | Prometheus presents a client certificate and the target accepts that client identity | <code>tls_config.cert_file</code> and <code>key_file</code>, target trust store/policy |
| **HTTP authentication/authorization** | Scrape request carries a Basic/Bearer/OAuth2 token matching metrics read permission | <code>basic_auth</code>, <code>authorization</code>, <code>oauth2</code> |

**TLS encryption does not prove the client is permitted to scrape.** An endpoint with a valid server certificate that requires no client identity may still let anyone on the network access <code>/metrics</code>. Conversely, a valid client cert may only authenticate Prometheus without granting read permission to a tenant/namespace if policy enforces a separate authorization layer.

## 3. Scrape Data Flow and Common Misconfiguration Points

~~~text
Prometheus scraper
  ├── Service discovery: discovers target addresses/labels
  ├── Target relabeling: modifies __address__, __scheme__, __metrics_path__
  ├── HTTP client: TLS trust, client cert, HTTP credentials
  ├── HTTPS/TCP to target or reverse proxy/mesh gateway
  ├── Server: TLS handshake + authentication + authorization
  ├── GET /metrics (HTTP 2xx + exposition)
  ├── Metric relabeling, append samples to TSDB
  └── Scrape health: up, lastError, duration, sample counts
~~~

A single mismatch in <code>__address__</code>, <code>server_name</code>, Service port, CA bundle, or Authorization header causes scraping to fail. Although Prometheus can still query older samples in the TSDB, the current job reports <code>up=0</code> and series may become stale.

**Do not confuse three TLS directions:**

- **Outbound scrape:** Prometheus is the client; configured in <code>scrape_configs[].tls_config</code>.
- **Inbound Prometheus web/API:** Prometheus is the server; uses <code>--web.config.file</code> and <code>tls_server_config</code>/<code>basic_auth_users</code> if deployed.
- **Outbound Remote Write:** Prometheus is the client sending data to a remote backend; security config lives in <code>remote_write[].tls_config</code> with separate auth.

A CA file for inbound web is not automatically used as a trust store for scrape jobs, and a client certificate for scraping targets does not authenticate Grafana viewers.

## 4. One-Way HTTPS: Prometheus Must Verify the Server

For scrape target <code>metrics.example.internal:9443</code>, the exporter or reverse proxy presents a server certificate. Prometheus must verify:

1. The certificate is within its validity period and not rejected by applicable policy.
2. The certificate chain leads to a CA in a trusted trust store.
3. The accessed DNS hostname matches a **Subject Alternative Name (SAN)** in the certificate.
4. Both sides support the TLS version and algorithms.
5. If the server selects a certificate via SNI, the client sends the right **server name**.

**A valid CA with a mismatched SAN must still be rejected.** TLS trust must not rely on Common Name (CN) as a substitute for SANs on modern clients.

~~~yaml
# prometheus.yml, example HTTPS scrape job.
scrape_configs:
  - job_name: "payments-metrics-tls"
    scheme: https
    metrics_path: /metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets:
          - "payments-metrics.monitoring.svc:9443"
    tls_config:
      ca_file: /etc/prometheus/certs/payments-root-ca.pem
      min_version: TLS12
~~~

<code>ca_file</code> is a path **visible from the Prometheus process**, not from the operator's laptop. In Docker/Kubernetes, mount the file into the container, grant the process read permissions, and ensure the CA matches the server chain.

## 5. <code>scheme: https</code> Is Not the Same as <code>server_name</code>

| Setting | Meaning |
|---|---|
| <code>scheme: https</code> | Use HTTPS when connecting; does not replace DNS/SAN/CA trust |
| <code>static_configs.targets</code> | Actual `hostname:port` to connect to after relabeling |
| <code>tls_config.ca_file</code> | Trust bundle to verify the server certificate |
| <code>tls_config.server_name</code> | Server name used for TLS verification/SNI when overriding is needed |
| <code>metrics_path</code> | HTTP GET path; does not affect certificate SAN |
| <code>relabel_configs</code> setting <code>__scheme__</code> | Can switch HTTPS/HTTP per target in one job; inspect to prevent downgrades |

Example scraping an authorized IP address while the certificate was issued for DNS:

~~~yaml
scrape_configs:
  - job_name: "metrics-ip-with-dns-cert"
    scheme: https
    static_configs:
      - targets: ["10.30.40.50:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
      server_name: "metrics-node-01.example.internal"
~~~

Condition: <code>metrics-node-01.example.internal</code> must be in the **SAN** of the presented server cert; the connected IP must be an endpoint you manage. Never set an arbitrary <code>server_name</code> just to "make TLS pass." If targets need different SNIs, note that <code>tls_config.server_name</code> is a **scrape-job-level setting**, not a target label that varies dynamically per series; you may need to split jobs, switch addresses to proper DNS, or use a properly designed gateway.

## 6. Client-Side <code>tls_config</code> Options

Prometheus configuration documentation defines common fields:

~~~yaml
tls_config:
  ca_file: /etc/prometheus/certs/trust-bundle.pem
  cert_file: /etc/prometheus/certs/prometheus-client.crt
  key_file: /etc/prometheus/secrets/prometheus-client.key
  server_name: payments-metrics.example.internal
  min_version: TLS12
  # max_version: TLS13   # only needed for an explicit compatibility reason
  insecure_skip_verify: false
~~~

| Property | When to Set? |
|---|---|
| <code>ca_file</code> | Target uses an internal CA or needs an explicit trust bundle |
| <code>cert_file</code> | Server requires **client certificate authentication (mTLS)** |
| <code>key_file</code> | Private key matching client certificate; manage as a secret |
| <code>server_name</code> | Need to intentionally override TLS name to match SAN/SNI |
| <code>min_version</code> | Enforce TLS policy; prefer TLS12/TLS13 depending on endpoint |
| <code>max_version</code> | Mainly for special compatibility; avoid unnecessary downgrades |
| <code>insecure_skip_verify</code> | **Keep false**: skipping server validation poses an MITM risk |

Some releases also allow inline <code>ca</code>, <code>cert</code>, and <code>key</code> fields instead of files; **do not combine them simultaneously with <code>ca_file</code>/<code>cert_file</code>/<code>key_file</code> pairs**. Organizations with secret stores generally prefer file mounts or managed configuration over embedding PEM private keys in Git.

## 7. How One-Way TLS and mTLS Differ

### One-Way TLS

~~~text
Prometheus -- ClientHello --> HTTPS exporter
Prometheus <-- ServerCertificate -- HTTPS exporter
Prometheus validates server CA/SAN; HTTP GET /metrics
~~~

Only the server proves identity with a certificate. The client may still authenticate via Bearer/Basic or need no separate identity, depending on policy.

### Mutual TLS (mTLS)

~~~text
Prometheus -- ClientHello --> HTTPS exporter
Exporter <-- ServerCertificate -- proves server identity
Exporter -- CertificateRequest --> Prometheus
Prometheus -- ClientCertificate + proof of private key --> Exporter
Exporter validates client CA/identity/policy
After TLS handshake: HTTP GET /metrics
~~~

On the Prometheus side:

~~~yaml
scrape_configs:
  - job_name: "payments-mtls"
    scheme: https
    static_configs:
      - targets: ["payments-metrics.example.internal:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/target-server-ca.pem
      cert_file: /etc/prometheus/certs/scraper-client.pem
      key_file: /etc/prometheus/secrets/scraper-client.key
      server_name: payments-metrics.example.internal
      min_version: TLS12
~~~

On the **target HTTPS server/proxy side**, administrators must configure a **trusted client CA**, require/verify client certificates, and enforce policies allowing Prometheus's identity. Setting <code>cert_file/key_file</code> on Prometheus alone **does not force the server to authenticate the client**; the target must require and enforce mTLS.

## 8. mTLS Does Not Automatically Equal Authorization

A server may accept any certificate signed by an internal CA, even though only one specific service account is allowed to read <code>/metrics</code>. That is the difference between:

- **Authentication:** "Does the client hold the right private key and a trusted certificate?"
- **Authorization:** "Is this client identity **permitted to read metrics of this workload/tenant**?"

Policies should be defined at the proxy/exporter:

~~~text
Client cert Subject/SAN or SPIFFE identity
          ↓
Trusted client CA?
          ↓
Identity belongs to group authorized to scrape target X?
          ↓
GET /metrics -> 200, otherwise -> deny
~~~

Some environments **combine mTLS and Bearer tokens**: the client must hold a valid cert *and* a valid token. These are two distinct layers that can coexist when the server is configured accordingly. Do not replace them with one shared secret across all exporters if you need to limit blast radius.

## 9. TLS Boundaries at Exporters, Reverse Proxies, and Service Meshes

Common patterns:

| Pattern | Who Terminates TLS? | Who Does Prometheus Verify? |
|---|---|---|
| Exporter supports HTTPS natively | Exporter | Exporter certificate |
| Nginx/Envoy proxy in front of HTTP exporter | Proxy | Proxy certificate; proxy protects upstream |
| Service mesh mTLS | Sidecars/gateways per mesh policy | May verify mesh endpoint/identity depending on datapath |
| Ingress HTTPS → HTTP backend | Ingress | Ingress certificate; backend hop needs its own trust boundary |
| Prometheus → authenticated API-server proxy → kubelet | API Server/proxy per topology | API Server identity, bearer/RBAC for proxy path |

**HTTPS at Ingress does not automatically encrypt the hop from Ingress to the exporter.** If the backend is HTTP, apply network/policy restrictions; if end-to-end encryption is required, consider re-encryption or adding an mTLS hop.

When client certs are issued by a service mesh, you may not be able to put that PEM directly into <code>tls_config</code>: some meshes attach credentials to sidecars/agents via their own mechanisms. Verify the trust design and actual TLS termination points before declaring duplicate settings.

## 10. Do Not Confuse Client Credentials with Prometheus's Own HTTPS Config

~~~text
Prometheus scraping targets:
  prometheus.yml → scrape_configs[].scheme/tls_config/basic_auth/authorization

Users accessing Prometheus web/API:
  --web.config.file → tls_server_config/basic_auth_users

Prometheus sending Remote Write data:
  prometheus.yml → remote_write[].tls_config/authorization/...

Alertmanager notifications / webhooks:
  alertmanager.yml → HTTP client config in corresponding receiver
~~~

A common mistake: configuring <code>--web.config.file</code> to protect the Prometheus UI and then assuming outbound scrapes already use HTTPS. **Incorrect**: these are two different connection directions.

## 11. HTTP Basic Authentication When Scraping

Some exporters or proxies require Basic credentials on <code>/metrics</code>. In Prometheus, use <code>basic_auth</code>:

~~~yaml
scrape_configs:
  - job_name: "legacy-exporter-basic"
    scheme: https
    metrics_path: /metrics
    static_configs:
      - targets: ["legacy-metrics.example.internal:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
      server_name: legacy-metrics.example.internal
    basic_auth:
      username: prometheus-scraper
      password_file: /etc/prometheus/secrets/legacy-exporter-password
~~~

HTTP Basic sends username/password in a Base64 header, **not secret encryption**. Without HTTPS, anyone reading traffic in transit can recover credentials. Only use Basic **with verified TLS**, scope the account to metrics-read-only, and rotate credentials per policy.

**Do not put passwords directly into committed YAML.** When a password file changes, confirm how the running Prometheus version reloads credentials (per HTTP client/file reload semantics), then verify a scrape cycle authenticates successfully; never assume all secrets reload at the same cadence.

## 12. HTTP Bearer Token: <code>authorization</code> Instead of Legacy Fields

A proxy or Kubernetes API Server commonly requires a Bearer token:

~~~yaml
scrape_configs:
  - job_name: "metrics-bearer"
    scheme: https
    metrics_path: /metrics
    static_configs:
      - targets: ["metrics-gateway.example.internal:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/gateway-ca.pem
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/metrics-scrape-token
~~~

Prometheus sends the HTTP header meaning:

~~~http
Authorization: Bearer <REDACTED_TOKEN>
~~~

In modern Prometheus configs, prefer <code>authorization.type: Bearer</code> and <code>credentials_file</code>. Older releases had <code>bearer_token</code>/<code>bearer_token_file</code>, which have been marked deprecated in many versions. **Check the schema for your exact release**; do not mix old and new auth mechanisms in the same scrape job.

**A Bearer token is an access credential, not a TLS certificate.** The token can be sent to an impersonating server if server certificate verification is skipped or untrusted redirects/proxies are allowed; always verify TLS and restrict tokens by audience, scope, and expiry if the issuer supports it.

## 13. OAuth2 Client Credentials: Scraping Gateways Protected by an IdP

In some architectures, Prometheus obtains an OAuth2 token from an authorization server and uses it to call the target:

~~~yaml
scrape_configs:
  - job_name: "service-metrics-oauth2"
    scheme: https
    static_configs:
      - targets: ["metrics-api.example.internal:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/metrics-api-ca.pem
      server_name: metrics-api.example.internal
    oauth2:
      client_id: "prometheus-metrics-readonly"
      client_secret_file: /etc/prometheus/secrets/oauth-client-secret
      token_url: "https://identity.example.internal/oauth2/token"
      scopes:
        - metrics.read
      tls_config:
        ca_file: /etc/prometheus/certs/identity-ca.pem
~~~

There are **two independent HTTPS transactions**:

1. Prometheus → OAuth2 token endpoint, using <code>oauth2.tls_config</code> if the IdP uses its own CA.
2. Prometheus → metrics target, using <code>scrape_config.tls_config</code> and the received Access Token.

Thus, x509 errors can occur at either the **token endpoint** or the **target endpoint**. Do not change only the target CA if the error actually happens when obtaining the token. Some Prometheus releases support additional OAuth2 grant types; this example uses the common **client credentials** flow and should be checked against your release schema.

## 14. Basic, Bearer, and OAuth2 Must Not Overlap

Mechanisms that generate the HTTP <code>Authorization</code> header such as:

~~~text
basic_auth
authorization
oauth2
~~~

are treated by Prometheus as **mutually exclusive options within one HTTP client config**. Placing both <code>basic_auth</code> and <code>authorization</code> in the same job is a misconfiguration, not "2x better security."

However, you can simultaneously use:

~~~text
mTLS client certificate
    +
Authorization: Bearer ...
~~~

because **certificates operate at the TLS layer** and **Bearer operates at the HTTP layer**. The target system must actually require both for dual protection to be meaningful; a token does not automatically enable mTLS and vice versa.

### Option Selection Table

| Target Requirement | Prometheus Side |
|---|---|
| HTTPS only, publicly trusted server CA | <code>scheme: https</code>, verify hostname/SAN |
| HTTPS with internal CA | Add <code>tls_config.ca_file</code> |
| HTTPS + client certificate | Add <code>tls_config.cert_file/key_file</code> |
| HTTPS + username/password | Add <code>basic_auth</code> with password file |
| HTTPS + static/service token | Add <code>authorization.credentials_file</code> |
| HTTPS + dynamic OAuth2 token | Add <code>oauth2</code> per IdP |
| HTTPS + mTLS + token | Both <code>tls_config.cert_file/key_file</code> and one permitted HTTP auth type |

**Do not choose based on "which option gets UP=1 easiest."** The method must match endpoint policy, be approved by the security owner, and support rotation/incident handling.

## 15. Kubernetes: ServiceAccount Token for Kubelet or API Server Proxy

When Prometheus runs in Kubernetes, a ServiceAccount can mount a token and CA to call the API Server:

~~~yaml
# Snippet scraping via Kubernetes API Server proxy; requires separate RBAC.
scrape_configs:
  - job_name: "kubelet-secure"
    scheme: https
    kubernetes_sd_configs:
      - role: node
    tls_config:
      ca_file: /var/run/secrets/kubernetes.io/serviceaccount/ca.crt
    authorization:
      type: Bearer
      credentials_file: /var/run/secrets/kubernetes.io/serviceaccount/token
    relabel_configs:
      - source_labels: [__meta_kubernetes_node_name]
        target_label: node
      - target_label: __address__
        replacement: kubernetes.default.svc:443
      - source_labels: [__meta_kubernetes_node_name]
        target_label: __metrics_path__
        regex: (.+)
        replacement: /api/v1/nodes/$1/proxy/metrics
~~~

In this example, Prometheus verifies the **API Server certificate** and sends a Bearer token so the API Server authorizes **nodes/proxy**. It is **not** a direct mTLS connection to the kubelet node. If scraping kubelet HTTPS directly, target addresses, CA/hostnames, and kubelet authn/authz permissions may differ.

**RBAC note:** <code>nodes/proxy</code> is a sensitive permission granting access to many kubelet paths; do not grant it broadly just to test metrics. Use a dedicated ServiceAccount, minimal Kubernetes RBAC per cluster design, and scrape paths approved by the security team.

## 16. Private Keys and Tokens Must Be Secrets, Not Labels or URLs

Never place credentials into scrape addresses, target labels, HTTP parameters, or committed YAML. The following **UNSAFE** examples are strictly anti-patterns for identification:

~~~text
# BAD: URL containing password can leak into logs/target pages.
https://user:password@metrics.example.internal/metrics

# BAD: promoting a secret into a Prometheus label queryable via HTTP API.
target_label: client_secret
replacement: REAL_SECRET

# BAD: committing real token/password into YAML.
basic_auth:
  password: REAL_PASSWORD
~~~

Risks:

- URLs/labels can enter logs, TSDB, metrics APIs, support bundles, or traces.
- Plaintext secrets in Git persist in Git history, backups, and CI artifacts even if edited later.
- Anyone permitted to read runtime config, process environment, container volumes, or dumps can still extract sensitive values; "putting it in a file" is insufficient without restricting filesystem permissions.

Prefer a governed Secret Store/Kubernetes Secret, CSI Secret Store, or secret agent; mount **only** into authorized Pods and never print secret contents to CI logs.

## 17. File Read Permissions and Secret Volumes

Common file types:

| File in Container | Contents | Protection Level |
|---|---|---|
| <code>/etc/prometheus/certs/target-ca.pem</code> | CA bundle to trust servers | Not secret, but integrity must be protected |
| <code>/etc/prometheus/certs/scraper-client.pem</code> | Public client certificate | Protect identity and integrity |
| <code>/etc/prometheus/secrets/scraper-client.key</code> | **mTLS private key** | Critical secret, minimal read permissions |
| <code>/etc/prometheus/secrets/metrics-token</code> | Bearer token | Secret and usually time-limited |
| <code>/etc/prometheus/secrets/legacy-password</code> | Basic password | Secret; avoid sharing across jobs |

Common policies include: mounting Secret volumes only into needed Pods, `readOnly: true` where feasible, valid read permissions for Prometheus's process UID/GID, never using `chmod 777`, and avoiding `cat private.key` for checks.

Illustrative Kubernetes Pod manifest **fragment**:

~~~yaml
volumeMounts:
  - name: prometheus-scrape-tls
    mountPath: /etc/prometheus/scrape-tls
    readOnly: true
volumes:
  - name: prometheus-scrape-tls
    secret:
      secretName: prometheus-scrape-client-tls
~~~

This snippet is **not** a complete Prometheus CRD. With Prometheus Operator, declare secret mounting according to the corresponding API/CRD version; do not arbitrarily insert `volumes` anywhere in `spec`.

## 18. Certificate Chains, SANs, EKUs, and Private Keys

In mTLS, both sides verify different artifacts:

| Component | Server Certificate | Prometheus Client Certificate |
|---|---|---|
| Chain | Leaf + intermediates to root trusted by Prometheus | Leaf + intermediates to root trusted by target |
| SAN | Endpoint DNS/IP checked by Prometheus | Client identity per server policy (DNS/URI/SPIFFE ID...) |
| EKU | <code>serverAuth</code> when profile applies | <code>clientAuth</code> when profile applies |
| Private key | Held by server/proxy | Held only by Prometheus/secret agent |
| Revocation/expiry | Managed by target/server CA | Managed by client CA/identity issuer |

**The two certificates do not have to share the same CA.** Prometheus's <code>tls_config.ca_file</code> is the trust bundle for the **server certificate**; Prometheus's client certificate is checked by the target/proxy against the **server's client trust policy**, which may be an entirely different CA.

A valid CA bundle with a wrong server SAN still fails. A valid non-expired client certificate lacking <code>clientAuth</code> or an unpermitted identity can still be rejected by the server.

## 19. Certificate and Token Rotation Must Be Planned

~~~mermaid
flowchart LR
    ISSUE["Issue CA/cert/token"] --> MOUNT["Mount Secret, restrict permissions"]
    MOUNT --> TEST["Canary: verify trust, SAN, identity"]
    TEST --> SCRAPE["Scrape + monitor errors/expiry"]
    SCRAPE --> RENEW["Renew before expiry"]
    RENEW --> RECHECK["Verify new credential loaded"]
    RECHECK --> REVOKE["Revoke old credential when safe"]
    REVOKE --> SCRAPE
~~~

Mandatory questions for a rotation procedure:

1. Who owns the server CA, client CA, certificates, tokens, and passwords?
2. What are the expiry dates and renewal SLOs?
3. During CA transitions, do trust bundles have **overlapping trust** throughout rollout?
4. Do Secret mounts update to new versions, or does a `subPath` mount freeze stale files?
5. Do Prometheus and exporter/proxy versions auto-reload cert files or require reload/restart?
6. How do you prove the scraper is using the **new credential** without exposing private keys?
7. If the new cert/token is rejected, is there a safe rollback?
8. When a credential leak is detected, how fast can access be revoked?

Do not guess certificate rotation schedules from scrape intervals. Test each component because Go TLS clients, reverse proxies, mesh agents, and Kubernetes Secret volumes have different reload mechanisms.

## 20. Do Not Use <code>insecure_skip_verify: true</code> to Mask Errors

~~~yaml
tls_config:
  insecure_skip_verify: true   # BAD: skips server certificate verification
~~~

This setting makes Prometheus skip verifying the server certificate, including trust chain/hostname. An attacker hijacking DNS/network/proxy can spoof the endpoint, read data, and potentially receive HTTP credentials after the handshake. Getting `up=1` by disabling verification **does not prove security**.

| Error Message | Safe Remediation |
|---|---|
| Unknown authority | Mount the right CA bundle, inspect root/intermediate chain |
| Certificate expired/not yet valid | Renew cert, synchronize clocks, check NotBefore/NotAfter |
| Accessed DNS missing from SAN | Use the right DNS or issue a cert with proper SAN; `server_name` if intentional |
| Server uses overly old TLS | Upgrade exporter/proxy; do not weaken global policy indiscriminately |
| Certificate required/rejected | Check client cert/key, `clientAuth` EKU, client CA, and server allowlist |
| HTTP 401/403 | Supply right credential/scope/role; TLS handshake may already be succeeding |

In a lab exercise, you may explain why skipping verification makes an error disappear, **but never use `-k`/`--insecure` as acceptance criteria**.

## 21. SNI, SAN, and Scraping via IP/Service DNS

An exporter might have a certificate:

~~~text
DNS SAN: metrics-api.monitoring.svc.cluster.local
DNS SAN: metrics-api.example.internal
IP SAN:  (none)
~~~

If Prometheus scrapes:

~~~yaml
static_configs:
  - targets: ["10.20.30.40:9443"]
~~~

the certificate will not match the **IP**. There are two proper fixes depending on the network:

- Scrape using a DNS name present in the SAN, e.g. <code>metrics-api.monitoring.svc.cluster.local:9443</code>.
- If the IP is a permitted stable address and the certificate was issued for that DNS name, set <code>tls_config.server_name</code> to the verified DNS SAN and check proxy routing/SNI alignment.

In a scrape job targeting multiple IPs with **different DNS identities**, a single fixed <code>server_name</code> will be wrong for the other targets. Do not assume relabeling `instance` also changes the TLS verification name; TLS config belongs to the job-level HTTP client.

### Server Name in a Mesh

If Envoy/a gateway performs TLS origination and authenticates upstream itself, Prometheus sees only the **gateway's certificate**, not the exporter's certificate directly. Explicitly document the trust boundary, identity mapping, and authorization enforcement point rather than assuming end-to-end mTLS.

## 22. Distinguish TLS Handshake, HTTP Status, and Exposition Parsing

A scrape can fail at multiple points:

~~~mermaid
flowchart TD
    DNS["Resolve DNS / connect TCP"] --> TLS{"TLS handshake + server verification"}
    TLS -->|Error| X509["x509 / handshake errors, no HTTP response"]
    TLS -->|Pass| AUTH{"HTTP authentication/authorization"}
    AUTH -->|401/403| DENY["Wrong credential/scope/policy"]
    AUTH -->|Pass| GET["GET /metrics"]
    GET -->|404/5xx| HTTP["Wrong path or server error"]
    GET -->|200| BODY{"Metrics body parseable?"}
    BODY -->|No| PARSE["Unsupported Content-Type / invalid metrics"]
    BODY -->|Yes| APPEND["Append samples, up=1"]
~~~

**x509 errors happen before sending HTTP GET** to the target application handler; if the server returns HTTP 401, the TLS handshake usually succeeded and you should inspect HTTP auth. Behind a TLS-terminating reverse proxy, 401/403 may come from the proxy rather than the exporter. With OAuth2, errors can occur when Prometheus calls the **token endpoint**, even before connecting to the target.

## 23. Catalog of Common Errors and Their Meanings

| Symptom from Target / Logs | Possible Explanation | First Checks |
|---|---|---|
| <code>x509: certificate signed by unknown authority</code> | Root/intermediate CA untrusted | <code>ca_file</code>, server certificate chain |
| <code>x509: certificate is valid for X, not Y</code> | SAN/hostname mismatch | Target address, <code>server_name</code>, cert SAN |
| <code>certificate has expired</code> | Server leaf or intermediate expired | Certificate dates and full chain |
| <code>remote error: tls: bad certificate</code> | Server may have rejected client cert or TLS policy | Server-side logs/client cert chain/EKU |
| <code>tls: certificate required</code> | Server requires client cert but Prometheus presented none | <code>cert_file/key_file</code>, target CA |
| <code>tls: handshake failure</code> | Protocol/cipher/cert/SNI mismatch | Client and server TLS settings |
| <code>server gave HTTP response to HTTPS client</code> | Sending HTTPS to a plain HTTP endpoint | <code>scheme</code>, port, proxy termination |
| HTTP 401 | Missing/wrong/expired authentication credential | Basic/Bearer/OAuth2, target auth logs |
| HTTP 403 | Authentication may have passed, insufficient permission | Scope/role/tenant policy, RBAC |
| HTTP 404 | Wrong <code>metrics_path</code>/Ingress routing | Target URL, rewrite rules |
| HTTP 429 | Quota/rate limit at proxy/exporter | Scrape fanout, limits, tenancy |
| HTTP 5xx | Server/proxy/backend error | Backend logs, resource pressure |
| HTTP 200 yet scrape FAILS | Not valid Prometheus exposition | Content-Type, format, parse error |
| <code>context deadline exceeded</code> | Connect/TLS/HTTP/body too slow | Timeout, DNS, CPU, proxy delays |

**Do not apply a single fix to every error.** Your key evidence is `lastError`, the target's actual URL, HTTP status (if any), and logs on both sides, while keeping secret fields out of logs.

## 24. What Does <code>promtool check config</code> Validate?

Before using a configuration:

~~~bash
# In build/staging with promtool matching the Prometheus release:
promtool check config /etc/prometheus/prometheus.yml
~~~

<code>promtool</code> checks YAML/syntax/rules and certain schema constraints for that version. It **does not prove**:

- Whether the private CA actually matches the target's chain.
- Whether DNS SAN/SNI matches the endpoint during a runtime handshake.
- Whether client cert/key are accepted by the target server's policy.
- Whether the token has the right scope/audience and has not expired.
- Whether Secret volumes are mounted and readable by the container's process UID.
- Whether a proxy/Ingress redirects requests to an unexpected host.
- Whether the target returns parseable Prometheus metrics with the expected series count.

**Acceptance** requires config checks, end-to-end canary checks from Prometheus's network namespace, and Prometheus Targets API readback.

## 25. Certificate Inspection Tools That Do Not Expose Private Keys

In a sandbox or authorized machine, you can inspect **public certificate** metadata:

~~~bash
# READ-ONLY: public certificate metadata, does not print private key.
openssl x509 -in /etc/prometheus/certs/scraper-client.pem \
  -noout -subject -issuer -dates -ext subjectAltName -ext extendedKeyUsage

# READ-ONLY: inspect published CA certificate.
openssl x509 -in /etc/prometheus/certs/target-ca.pem \
  -noout -subject -issuer -dates
~~~

Note that OpenSSL versions vary in handling multiple <code>-ext</code> options; run a separate <code>-ext subjectAltName</code> if your version does not print both. Never run commands that print private keys to stdout or send them to observability tools/AI chats.

Inspect certificates over the network **without sending client credentials**:

~~~bash
# READ-ONLY to an authorized endpoint.
openssl s_client \
  -connect metrics-api.example.internal:9443 \
  -servername metrics-api.example.internal \
  -CAfile /etc/prometheus/certs/target-ca.pem \
  -verify_return_error </dev/null
~~~

Passing server TLS verification does not prove mTLS is complete, because the target may **require a client certificate** and reject before or after requesting one. To test mTLS, use an **authorized canary identity**, never copying production private keys onto a laptop or writing them to logs.

## 26. <code>curl</code> with TLS Verification: Read-Only Patterns

Testing HTTPS GET in a sandbox with a provisioned CA:

~~~bash
# READ-ONLY: do not skip verify, do not dump credentials to logs.
curl --fail --silent --show-error \
  --cacert /etc/prometheus/certs/target-ca.pem \
  'https://metrics-api.example.internal:9443/metrics'
~~~

If a client cert is needed:

~~~bash
curl --fail --silent --show-error \
  --cacert /etc/prometheus/certs/target-ca.pem \
  --cert /etc/prometheus/certs/canary-client.pem \
  --key /etc/prometheus/secrets/canary-client.key \
  'https://metrics-api.example.internal:9443/metrics'
~~~

These commands **do not pass passwords/tokens in command-line arguments**, though they may print metrics exposition to the terminal—and metrics themselves sometimes contain sensitive labels/hostnames. Redirect output to an authorized internal filter tool; never send bodies to public services. When using Bearer auth, avoid <code>curl --verbose</code> as it can expose Authorization headers, and keep real tokens out of shell history.

## 27. Target State: <code>up=0</code> Is a Result, Not a Root Cause

From Prometheus:

~~~promql
# Current scrape status of target.
up{job="payments-mtls"}

# Duration of most recent scrape.
scrape_duration_seconds{job="payments-mtls"}

# Samples received by scraper.
scrape_samples_scraped{job="payments-mtls"}

# Samples remaining after metric relabeling.
scrape_samples_post_metric_relabeling{job="payments-mtls"}
~~~

API to inspect specific errors:

~~~bash
# READ-ONLY: view health/lastError/lastScrape/scrapeUrl per target.
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

<code>up=0</code> can stem from TLS, auth, port, timeout, HTTP response, or parse errors. **<code>up</code> alone does not distinguish these causes.** <code>up=1</code> only indicates scraping succeeded; it does not mean the target is safe from public exposure or that HTTP auth obeys least privilege.

## 28. Certificate Expiry Monitoring Cannot Rely Solely on <code>up</code>

If an exporter's certificate expires in 7 days, the job may stay `up=1` right up until expiration. You must measure and alert **before** that point. Possible sources:

- Certificate monitoring exporter/blackbox module supporting expiry checks during handshakes.
- CA/secret management systems exporting credential lifetime metrics.
- Internal tools periodically checking certificates on authorized endpoints.

Example when blackbox exporter is properly configured and emits:

~~~promql
# Unix timestamp when TLS certificate expires, in seconds.
probe_ssl_earliest_cert_expiry

# Days remaining for the probed endpoint.
(probe_ssl_earliest_cert_expiry - time()) / 86400
~~~

**Caveat:** Metrics may not exist if the blackbox module/protocol does not probe TLS or the intended certificate path. Check exporter version/module/labels, and never assume it automatically monitors **Prometheus's own client certificate**. Target certificates and client certificates must be tracked **separately**.

## 29. Prometheus Operator <code>ServiceMonitor</code>: TLS and HTTP Auth

With Prometheus Operator, rather than editing `prometheus.yml` directly, you usually declare TLS/auth on the **ServiceMonitor endpoint**. Example:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: payments-secure
  namespace: monitoring
  labels:
    release: production-monitoring
spec:
  namespaceSelector:
    matchNames:
      - payments
  selector:
    matchLabels:
      app: payments-metrics
  endpoints:
    - port: https-metrics
      scheme: https
      path: /metrics
      interval: 30s
      scrapeTimeout: 10s
      tlsConfig:
        serverName: payments-metrics.payments.svc
        ca:
          secret:
            name: payments-metrics-trust
            key: ca.crt
        cert:
          secret:
            name: payments-scrape-client
            key: tls.crt
        keySecret:
          name: payments-scrape-client
          key: tls.key
      authorization:
        type: Bearer
        credentials:
          name: payments-scrape-token
          key: token
~~~

This is a **CRD example following Operator API concepts**: `tlsConfig.ca`/`cert` are SecretOrConfigMap selectors, `keySecret` is a SecretKeySelector, and `authorization.credentials` references a Secret. **Field names, Secret reference permissions, namespace scopes, and version support must be verified against the installed Operator CRD**. Never paste the manifest directly into production or assume these illustrative Secrets already exist.

### Points to Check

- <code>spec.selector.matchLabels</code> matches **Service labels** (not Pod labels); <code>port</code> is a named Service port.
- Prometheus CR <code>serviceMonitorSelector</code> and <code>serviceMonitorNamespaceSelector</code> select the ServiceMonitor.
- Secrets/certificates live in the right namespace per CRD rules, and Prometheus Operator has permission to read them and generate config.
- <code>serverName</code> matches the SAN of the **actual TLS endpoint connected to**, which may be a Service, proxy, or gateway.
- Bearer + mTLS work together only when the server truly demands both; if both are not needed, shrink the secret surface.
- Inspect the generated scrape config and Targets API; `kubectl apply` succeeding does not prove the TLS handshake works.

## 30. ServiceMonitor Existing Does Not Mean Prometheus Uses the Secret

A ServiceMonitor may exist with zero targets due to wrong selectors/namespaces/ports. In that case, **no TLS scrape calls** hit the target to test the certificate.

Verification steps:

1. Did the Prometheus CR select the ServiceMonitor?
2. Does the Service have the named port and matching Endpoints/EndpointSlices?
3. Did the Operator reconcile/reload the config without error?
4. In the Prometheus Targets API, does the scrape URL show the right host, port, scheme, and path?
5. Does the target show <code>health="up"</code>? If down, does <code>lastError</code> indicate TLS or auth?
6. Was the Secret materialized into files/secret config at runtime per version and RBAC?

Do not grant read permission across all Secrets in the cluster just to make one ServiceMonitor "work." Design scopes aligned with the Prometheus Operator security model.

## 31. Service Discovery and Relabeling Can Alter Trusted Endpoints

A scrape job may use Kubernetes SD or file SD and then relabel:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_service_annotation_prometheus_io_scheme]
    target_label: __scheme__
  - source_labels: [__meta_kubernetes_service_annotation_prometheus_io_path]
    target_label: __metrics_path__
~~~

This is an **anti-pattern if annotations can be edited by untrusted actors**: anyone able to edit annotations can downgrade `https` to `http` or point scrapes at sensitive paths. Prometheus Security Model emphasizes that SD + relabeling can hand partial control over target selection to whoever modifies metadata.

To reduce risk:

- Pin <code>scheme: https</code> on jobs requiring TLS; do not trust uncontrolled annotations to downgrade it.
- Restrict SD to governed namespaces/labels/selectors and target allowlists.
- Do not let a job carrying Bearer credentials access arbitrary targets controlled by another tenant.
- Inspect <code>__address__</code>, <code>__scheme__</code>, and <code>__metrics_path__</code> after relabeling, not just before discovery.
- Place separate boundaries around exporters like Blackbox/SNMP that can reach hosts specified via HTTP query parameters.

## 32. Redirects and Proxies: Credential Paths Can Shift

<code>follow_redirects</code> in HTTP client config typically defaults to <code>true</code>. If the initial endpoint returns 302/307 to another hostname, Prometheus/the HTTP client may issue a new request depending on the Go/Prometheus version's redirect and auth header forwarding policy.

Do not rely on vague assumptions that credentials are **always forwarded** or **never forwarded** to arbitrary hosts. Actual behavior depends on HTTP client code, origins, and header types. For metrics endpoints carrying sensitive tokens, consider:

~~~yaml
scrape_configs:
  - job_name: "sensitive-metrics-no-redirect"
    scheme: https
    follow_redirects: false
    static_configs:
      - targets: ["metrics-secure.example.internal:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/target-ca.pem
    authorization:
      credentials_file: /etc/prometheus/secrets/metrics-token
~~~

If a target returns 301/302, fix the URL/path/proxy route to the **canonical destination** rather than permitting unrestricted redirects. Enabling outbound proxies or <code>proxy_from_environment</code> also changes the network trust boundary: HTTP proxy CONNECT, CA trust, and DNS at the proxy must undergo security review.

## 33. TLS Does Not Replace NetworkPolicy, Firewalls, and Quotas

HTTPS/mTLS protects identity and traffic, but it is not enough by itself:

- `/metrics` endpoints can expose topology, IDs, error labels, client names, and hostnames; do not treat metrics as inherently controlled confidential data.
- Exporter ports should not be open to the public Internet without justification; restrict ingress with network policies/firewalls.
- An authenticated client can still scrape too frequently, causing CPU/memory pressure or Denial-of-Service (DoS).
- Heavy TLS traffic and serialization can drive up exporter/sidecar/Prometheus CPU usage.
- Multi-tenant organizations need per-tenant identities and permissions, not just one shared CA.
- If a target is compromised, metric data can be spoofed; authentication partially verifies provenance, not instrumentation truthfulness.

Prometheus Security Model treats protecting runtime configuration, networks, and service discovery as the operator's responsibility. **A successful mTLS scrape does not mean an endpoint is safe from all threats.**

## 34. Lab A — Read-Only Verification of CA, SAN, and HTTPS

**Prerequisites:** an authorized HTTPS metrics sandbox with a public certificate and managed CA bundle. Do not enable <code>insecure_skip_verify</code>; never use production credentials on unfamiliar machines.

### Step 1 — Confirm Server Identity

Record:

~~~text
Expected URL: https://metrics-lab.example.internal:9443/metrics
Expected server DNS SAN: metrics-lab.example.internal
Trusted CA file: /etc/prometheus/certs/lab-ca.pem
TLS min policy: TLS 1.2 or higher
~~~

### Step 2 — Check Chain via OpenSSL

~~~bash
# READ-ONLY against authorized sandbox endpoint.
openssl s_client \
  -connect metrics-lab.example.internal:9443 \
  -servername metrics-lab.example.internal \
  -CAfile /etc/prometheus/certs/lab-ca.pem \
  -verify_return_error </dev/null
~~~

Inspect verification result, certificate chain, SANs, and dates. Do not treat a successful TCP connection as sufficient.

### Step 3 — GET with curl Keeping Verification Enabled

~~~bash
curl --fail --silent --show-error \
  --cacert /etc/prometheus/certs/lab-ca.pem \
  'https://metrics-lab.example.internal:9443/metrics'
~~~

If the target requires mTLS/HTTP auth, this request may not return 200 even though **server TLS verification succeeded**. Record the exact failure boundary rather than lumping it into "TLS is broken."

### Step 4 — Acceptance

**Lab A PASSES** when the learner explains CA vs. SAN vs. SNI, understands why the TLS handshake can pass yet yield HTTP 401, and does not use <code>-k</code> as a success criterion.

## 35. Lab B — mTLS Client Certificate and Private Key

Use a **dedicated canary/sandbox client identity** issued by the issuer. Never copy production private keys onto a laptop or write them into documents.

### Step 1 — Inspect Public Client Certificate

~~~bash
openssl x509 \
  -in /etc/prometheus/certs/lab-client.pem \
  -noout -subject -issuer -dates -ext extendedKeyUsage
~~~

Ensure the certificate matches the <code>clientAuth</code> profile and validity period.

### Step 2 — GET Using Valid Certificate

~~~bash
curl --fail --silent --show-error \
  --cacert /etc/prometheus/certs/lab-server-ca.pem \
  --cert /etc/prometheus/certs/lab-client.pem \
  --key /etc/prometheus/secrets/lab-client.key \
  'https://metrics-lab.example.internal:9443/metrics'
~~~

In server logs/telemetry, check the accepted identity and scrape authorization policy. If HTTP 403 occurs after the handshake, the target may have accepted the client certificate yet denied metrics read permission.

### Step 3 — Distinguish Three Failure Modes

| Hypothetical Error | Suspected Boundary |
|---|---|
| Client does not trust server certificate | Server CA/SAN trust |
| Server reports client cert required / bad certificate | Client cert/key/EKU/trusted client CA |
| Handshake succeeds yet HTTP 403 | Target authorization policy |

**Lab B PASS:** demonstrate **mutual** certificate verification, conclude based on logs/handshake/HTTP status, keep verification enabled, and never print private keys.

## 36. Lab C — Bearer Token + TLS on a Canary Target

### Step 1 — Provision Token via Secret Mechanism

The token must hold **metrics.read** (or equivalent scope) for the right audience/tenant. The secret file is mounted in the canary container with minimal permissions.

### Step 2 — Sandbox Scrape Configuration

~~~yaml
scrape_configs:
  - job_name: "metrics-bearer-canary"
    scheme: https
    metrics_path: /metrics
    scrape_interval: 30s
    scrape_timeout: 10s
    static_configs:
      - targets: ["metrics-lab.example.internal:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/lab-ca.pem
      min_version: TLS12
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/lab-metrics-token
~~~

### Step 3 — Check YAML and Runtime

~~~bash
# SANDBOX ONLY: validate config with matching promtool version.
promtool check config /etc/prometheus/prometheus.yml

# READ-ONLY once sandbox has config:
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

In the Targets API, check scrape URL, status, and `lastError`. If the Bearer token is missing/wrong, the target may return 401/403; if the CA is wrong, the handshake fails before HTTP. **Never print tokens or put tokens into labels.**

**Lab C PASS:** canary ingests in-scope samples with TLS verification still enabled; learner separates x509 errors from unauthorized errors.

## 37. Lab D — Classifying Failures Using the Targets API

**Goal:** identify which layer caused a scrape failure. Use a sandbox to simulate scenarios without touching production. Without a sandbox, analyze the fixture table instead of inducing real outages.

~~~bash
# READ-ONLY: target details including scrapeUrl, health, lastError.
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=active'

# READ-ONLY: which Prometheus version is running.
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/buildinfo'
~~~

Hypothetical fixtures:

| Target | lastError / Status | Primary Cause to Classify |
|---|---|---|
| A | <code>x509: unknown authority</code> | Prometheus does not trust server CA |
| B | <code>x509: valid for api.internal, not 10.1.0.4</code> | SAN/DNS mismatch |
| C | <code>remote error: tls: certificate required</code> | Client mTLS certificate missing/invalid |
| D | <code>server returned HTTP status 401</code> | HTTP credentials missing/wrong/expired |
| E | <code>server returned HTTP status 404</code> | Wrong <code>metrics_path</code> or route |
| F | <code>context deadline exceeded</code> | Connect/TLS/HTTP/body exceeded timeout |
| G | HTTP 200 yet parse error | Response is not valid metrics exposition |

Identify three evidence layers for each row: Prometheus client error, exporter/proxy logs, and loaded configuration. **Never raise scrape timeout to fix 401** and never swap the CA to fix 404.

**Lab D PASS:** locate the exact network/TLS/HTTP/parse boundary, choose the next read-only check, and avoid exposing credentials.

## 38. Lab E — Testing SNI and SAN with an IP Endpoint

An HTTPS sandbox listens on <code>10.30.40.50:9443</code>, while its certificate only has DNS SAN <code>metrics-node.example.internal</code>.

### Attempt 1: Connect via IP with the Proper TLS Name

~~~yaml
scrape_configs:
  - job_name: ip-canary
    scheme: https
    static_configs:
      - targets: ["10.30.40.50:9443"]
    tls_config:
      ca_file: /etc/prometheus/certs/lab-ca.pem
      server_name: metrics-node.example.internal
~~~

**Requirement:** the server certificate is signed by a trusted CA and includes the matching DNS SAN. If the server also demands a matching HTTP Host header, prefer scraping via real DNS rather than masking routing issues with <code>server_name</code>.

### Attempt 2: Connect via Valid DNS

~~~yaml
static_configs:
  - targets: ["metrics-node.example.internal:9443"]
~~~

In Attempt 2, overriding `server_name` is unnecessary if DNS resolution and the certificate match. This avoids shared-SNI pitfalls when a job has multiple targets.

**Lab E PASS:** demonstrate that <code>scheme: https</code>, DNS lookup, `server_name`/SNI, and SAN are distinct concepts; do not conclude that scraping an IP requires <code>insecure_skip_verify: true</code>.

## 39. Lab F — Canary Rotation of CA/Client Certificate

**Execute only in a PKI sandbox** or authorized test environment. Never alter production trust roots or client certificates without a change plan.

### Phase 1: Baseline

Record:

~~~text
Root CA current: CA-v1
Exporter cert:    leaf-v1
Scraper client:   scraper-v1
Scrape interval:  30s
Expected up:      1
~~~

### Phase 2: Trust Overlap

Distribute **CA-v2** into the appropriate trust bundles on both server and client (if both issuers change), while CA-v1 remains accepted per policy. Canary checks:

- Server certificate with the new chain is verified by Prometheus.
- New client certificate is accepted by the target with the right identity/scope.
- Bearer token (if any) stays valid; do not change multiple variables simultaneously.
- Prometheus reads the new files without retaining stale cached config/Secrets.

### Phase 3: Switch and Revoke

After monitoring across sufficient scrape cycles and confirming the canary, replace old certs/tokens and revoke CA-v1 per approved plan. On failure, roll back using the **still-valid credential** and managed trust bundle; never set <code>insecure_skip_verify: true</code>.

**Lab F PASS:** document cutover timestamps, cert expiry/identity checks, scrape health, rollback procedure, and zero secret exposure.

## 40. Case Study A — Self-Signed Cert Causes x509 Failure, Team Wants to Disable Verification

A team deploys an exporter behind a TLS proxy with a certificate signed by an internal CA. Prometheus target goes DOWN:

~~~text
up{job="payments-mtls"} = 0
lastError = x509: certificate signed by unknown authority
~~~

**Cause:** the target uses HTTPS, yet Prometheus does not trust that CA or the chain is incomplete. This does not necessarily mean a "leaf self-signed cert" with no issuer; missing intermediates produce the same message.

### Resolution

1. Verify the target has the right hostname/port/proxy and server certificate SAN.
2. Obtain the **public CA bundle** through a trusted PKI channel, not from the unverified endpoint itself.
3. Mount it into the Prometheus container via managed secret/config distribution.
4. Set <code>tls_config.ca_file</code> in the matching scrape job.
5. Verify file read permissions, run `promtool check config`, and canary via GET/Targets API.
6. Once `up=1`, verify certificate verification remains enabled and target data is valid.

**Never** use `insecure_skip_verify` as a final solution. It removes the very server verification required to trust the endpoint.

## 41. Case Study B — mTLS Succeeds, Yet Target Returns 403

A target Envoy requires a client certificate issued by the workload identity CA. Prometheus holds a valid cert/key, the TLS handshake completes, yet the metrics path returns 403:

~~~text
TLS: success
HTTP: 403 Forbidden
Identity (proxy log): spiffe://prod/monitoring/prometheus
Requested path: /metrics
~~~

This means the client was authenticated, yet **is not in the scrape authorization allowlist** or policy restricts access to a subset of resources. Steps:

1. Verify which identity the proxy received and authenticated.
2. Check the `AuthorizationPolicy` on the server/proxy and path/port.
3. Match service account/tenant/namespace for read-only `/metrics` permission.
4. Grant proper permission via GitOps/security review, never using a shared CA to admit all clients.
5. Re-verify 403→200 without weakening TLS and confirm the metrics body parses.

**Lesson:** mTLS proves identity; it does not grant all HTTP permissions. Widening permissions excessively to clear a 403 is an operational vulnerability.

## 42. Case Study C — Secret Rotation Breaks Half of Scrape Jobs

After updating a Kubernetes Secret, some Prometheus pods scrape cleanly while others repeatedly hit 401 or TLS `bad certificate`. Possible causes:

- Secret mounted via `subPath` does not receive automatic updates like normal directory Secret volumes.
- Different replicas hold different credential revisions due to staggered rollouts/reloads.
- The server proxy does not yet trust the new CA on all nodes.
- The issuer generated the new cert with a different SAN/EKU/policy.
- The Prometheus version/client transport does not reload the cert or token as expected.

### Verification in Order

1. Record the Secret/issuer revision **without printing contents**.
2. Compare **public certificate metadata** and dates across Prometheus replicas in an authorized way.
3. Check secret volume mounts, pod UIDs/restart times, agent logs, and target `lastError`.
4. Check which **CA/client identity** the target proxy currently accepts.
5. Before revoking the old credential, maintain trust overlap per runbook and run a canary.
6. Document missing sample windows and effects on recording/alerting rules during the outage.

**Lesson:** `kubectl get secret` succeeding does not prove every HTTP client is using the new credential; measure **end-to-end scrapes**.

## 43. Case Study D — Metrics Endpoint Redirects to Another Domain

A metrics endpoint starts returning HTTP 302 to `https://metrics-new.example.net/metrics` after an Ingress change. Meanwhile, a ServiceAccount token permitted to read Kubernetes object labels is attached to the scrape job.

**Risk:** requests leaving the intended domain may cross trust/authorization boundaries; how clients forward Authorization headers across hostnames varies by HTTP stack and should not rely on unverified behavior. Handling:

1. Stop assuming "redirects are harmless": verify the destination domain is under management and has a valid CA/SAN.
2. Consider setting `follow_redirects: false` on sensitive jobs and updating the config URL to the approved canonical endpoint.
3. Verify SD/relabeling cannot be modified by an untrusted tenant to alter hostnames.
4. Test a canary with a low-privilege credential and watch redacted proxy/security logs.
5. Allow redirects only with clear justification and policies for cross-host identity/headers/TLS validation.

**Lesson:** TLS verification on the initial hostname does not authorize arbitrary redirect targets to receive the same credentials.

## 44. Runbook for Scrape Target DOWN with TLS/Auth Enabled

Keep to the principle: **classify first, fix one cause at a time, verify end-to-end**.

### Step 1 — Identify Target and Timestamp

Record:

~~~text
Job: payments-mtls
Expected scrape scheme: https
Expected endpoint: payments-metrics.example.internal:9443/metrics
First failed scrape UTC: ...
Prometheus version: ...
Target server/proxy version: ...
lastError: ...
Previous successful timestamp: ...
~~~

Never put tokens/passwords/private keys into incident tickets. If `scrapeUrl` contains credentials from a legacy config, redact before saving.

### Step 2 — Read Errors from Prometheus, Do Not Guess from `up`

~~~bash
# READ-ONLY against authorized API.
curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=active'

curl --fail --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/config'
~~~

The config API may mask some secret fields yet still expose sensitive topology and filenames; never share output publicly. Check the runtime scrape URL and see whether relabeling changed `__scheme__`, `__address__`, or `__metrics_path__`.

### Step 3 — Pinpoint the Failing Boundary

| Boundary | Symptom |
|---|---|
| DNS/TCP | Fails to resolve, no route, connection refused, timeout |
| TLS server verification | x509 unknown authority, SAN mismatch, expired |
| mTLS client authentication | client cert required/bad cert/handshake reject |
| HTTP auth | 401/403, wrong token, scope, RBAC |
| HTTP routing | 301/302 redirect, 404, wrong path |
| Metrics exposition | 200 yet Prometheus parse failure |
| Append/time series | Sample/label collision or out-of-order per logs/version |

If the error is clearly `x509`, **do not edit Alertmanager or PromQL**; they sit downstream of scraping and cannot fix handshakes. If the error is 401, **do not raise timeouts**.

### Step 4 — Compare Trust Material and Endpoint

Gather public certificate metadata, CA issuer, SAN, EKU, expiry, and server-side logs. Inspect the **exact file** mounted inside the **failing Prometheus Pod**, not just an admin workstation. For mTLS, inspect both the client cert chain/trusted client CA and target identity policies.

### Step 5 — Test HTTPS Canary from an Equivalent Network Path

The canary must run in an authorized environment with:

- Network policy/routing/DNS matching Prometheus.
- Same CA trust as Prometheus, or intentionally mirrored.
- Dedicated canary credentials (if mTLS/Bearer) so production credentials stay unexposed.
- No `--insecure` and no unrestricted redirects.

If curl succeeds on a laptop while Prometheus fails, the cause may be a **different filesystem mount, Service DNS, proxy, token audience, or CA** between the two environments. Record this in evidence.

### Step 6 — Fix in GitOps/Operator and Validate

Apply the right fix:

- CA/SAN → issuer/certificate/trust bundle/hostname.
- mTLS client → client cert/key/trust/identity.
- Authorization → token/password/permission.
- Routing → scrape URL, proxy rule/ServiceMonitor port/path.
- Timeout → only after proving latency is the real cause.

Run `promtool check config` for your version; with Operator, verify CRD manifests/selectors and generated scrape configs. **Never edit production filesystems directly** when infrastructure is GitOps-managed; changes will be overwritten on reconciliation and harm auditability.

### Step 7 — Verify After Rollout

Wait several scrape cycles:

~~~promql
up{job="payments-mtls"}
scrape_duration_seconds{job="payments-mtls"}
scrape_samples_scraped{job="payments-mtls"}
~~~

Check that `lastError` is empty, scrapes succeed, sample counts look reasonable, cardinality did not spike abnormally, and recording/alerting rules receive data again. With multiple HA replicas, inspect **each scraper individually** rather than a deduplicated global query.

### Step 8 — Close with Security Evidence

An incident is closed only when:

1. Server TLS verification remains enabled.
2. Cert chain/SAN/expiry match policy.
3. mTLS or HTTP authorization matches identity/permissions.
4. No credentials leaked into logs/tickets.
5. Scrape data and alerts work across deployed versions.
6. Owners and rotation/rollback plans exist.

## 45. Quick Lookup Table: Errors, Hypotheses, and Prohibited Actions

| Situation | Hypothesis to Check | Do Not Do |
|---|---|---|
| x509 unknown authority | Wrong root/intermediate CA | Enable `insecure_skip_verify` |
| x509 mismatch | Wrong DNS/SAN/SNI | Arbitrarily change `server_name` without checking cert |
| Cert expired | Issuer/renewal job failed | Turn back process/server clocks |
| mTLS certificate required | Missing client cert/key | Use Bearer instead of mTLS if server demands cert |
| mTLS bad cert | Client trust/EKU/chain/policy | Import every CA indiscriminately |
| 401 after TLS | Wrong or unsent token/password | Open metrics endpoint publicly |
| 403 after TLS | Auth may pass, wrong role/scope | Grant `cluster-admin` |
| 404 path | Wrong `metrics_path`/rewrite | Disable authentication |
| 302 to another domain | Canonical URL/proxy redirect changed | Trust every redirect target with the same credential |
| Timeout | Slow connection/handshake/body | Raise timeout indefinitely |
| UP=1 yet KSM/metrics incomplete | Exporter emits few metrics or role lacks permissions | Treat `up` as sufficient |
| OAuth token URL x509 | IdP TLS CA/SAN wrong | Edit only target TLS CA |
| New secret not picked up | `subPath` mount/cache/reload behavior | Print token/key to logs to compare |
| One replica UP, one DOWN | Different secret revisions or node networks | Conclude whole HA pair is healthy from aggregate query |
| Job has both `basic_auth` and `authorization` | HTTP config conflict | Keep both to "increase security" |
| Job reads scheme from untrusted annotation | SD/relabel trust boundary | Let tenants pick arbitrary HTTPS/HTTP URLs |
| Cert nearing expiry yet up=1 | Not expired yet | Wait until cert expires to act |
| Metrics endpoint HTTPS yet returns sensitive labels | Missing authorization/network policy | Treat TLS as complete data security |

## 46. Self-Assessment Questions with Answers

**1. When scraping an HTTPS target, does Prometheus act as an HTTP client or server?**

**Answer:** HTTP **client**. The exporter or proxy in front of it is the HTTPS server.

**2. Does `scheme: https` guarantee client certificate authentication?**

**Answer:** No. It uses HTTPS; mTLS requires a client certificate/key on Prometheus and the target must require/verify that certificate.

**3. What is `ca_file` used for on Prometheus?**

**Answer:** It holds the CA trust bundle helping Prometheus verify the **target server's** certificate.

**4. What are `cert_file` and `key_file` used for in scrape TLS config?**

**Answer:** Prometheus's **client** certificate and private key when the target requires mTLS.

**5. If a server certificate is signed by the right CA yet has a mismatched SAN, will the connection be accepted?**

**Answer:** No, under normal TLS verification. Both chain and hostname/SAN must match.

**6. How does SNI differ from SAN?**

**Answer:** SNI is the name sent by the client during the TLS handshake so the server selects a certificate/virtual host; SAN is the set of identities certified inside the certificate and checked by the client.

**7. When scraping by IP while the cert only has a DNS SAN, must verification be disabled?**

**Answer:** No. Prefer DNS matching the SAN, or set a verified `server_name` for an endpoint you control.

**8. Is `server_name` configured separately per discovered target?**

**Answer:** Not automatically; it belongs to the job-level HTTP client TLS config, requiring separate jobs/naming if targets need distinct SNIs.

**9. Does HTTPS mean any client on the network is authenticated?**

**Answer:** No. Server TLS authenticates the server and encrypts the channel; clients need Basic/Bearer/mTLS or another mechanism if policy requires it.

**10. Does mTLS mean the client is authorized to read all metrics?**

**Answer:** No. The server still needs authorization policies by client identity, tenant, and path.

**11. Can both mTLS and a Bearer token be used together?**

**Answer:** Yes, if the target requires it: TLS client cert and HTTP Authorization are two independent layers.

**12. Should `basic_auth`, `authorization`, and `oauth2` be configured together?**

**Answer:** No; these HTTP auth configurations are mutually exclusive within a single HTTP client config.

**13. Does Basic Authentication encrypt usernames/passwords by itself?**

**Answer:** No. Basic only Base64-encodes the header; TLS is needed to protect it in transit.

**14. Where is a Bearer token configured in Prometheus?**

**Answer:** Prefer `authorization.type: Bearer` and `authorization.credentials_file` in the corresponding scrape job.

**15. Should `bearer_token_file` be used in all new Prometheus releases?**

**Answer:** Not by default; many releases treat it as legacy/deprecated. Check your version schema and prefer `authorization`.

**16. How many endpoints might an OAuth2 scrape job need TLS for?**

**Answer:** Potentially at least **two**: the token URL and the metrics target, each with its own CA/SAN.

**17. Can an x509 error while fetching an OAuth token be fixed using target `tls_config.ca_file`?**

**Answer:** Not necessarily. Inspect `oauth2.tls_config` for the IdP/token endpoint.

**18. Why should secrets live in `credentials_file` rather than plaintext `credentials`?**

**Answer:** To avoid committing or leaking secrets in configuration; file permissions and runtime rotation must still be managed.

**19. Should a token be placed into a Prometheus label `token=...`?**

**Answer:** No. Labels enter the TSDB and can be queried via API; doing so turns a secret into telemetry.

**20. Why is `insecure_skip_verify: true` the wrong fix for x509 errors?**

**Answer:** It skips server verification, creating MITM/spoofing risks and leaking HTTP credentials.

**21. What should you inspect first for `unknown authority`?**

**Answer:** CA trust bundle, root/intermediate certificate chain, and container file mounts in Prometheus.

**22. What should you inspect first for `certificate is valid for X, not Y`?**

**Answer:** DNS/SAN, target address after relabeling, `server_name`, and the actual certificate returned by the proxy.

**23. Does HTTP 401 prove the CA is wrong?**

**Answer:** No. HTTP 401 usually occurs **after** TLS is established; check HTTP credentials, expiry, and target auth.

**24. What might HTTP 403 after successful mTLS indicate?**

**Answer:** The target authenticated the client identity yet denied permission, tenant/scope/path, or RBAC.

**25. Should you fix the CA first on a 404 metrics path error?**

**Answer:** No. Inspect `metrics_path`, proxy/Ingress rewrites, and URL.

**26. Does `promtool check config` verify a target's server certificate over the network?**

**Answer:** No. It mainly validates config syntax/schema; you need canary handshakes and Targets API readback.

**27. Does `--web.config.file` configure TLS for outbound scrapes?**

**Answer:** No. That is HTTPS/auth for **inbound** Prometheus web/API connections.

**28. Whenever a Kubernetes Secret cert changes, do all Prometheus Pods immediately use the new cert?**

**Answer:** Not guaranteed. It depends on mount updates, `subPath`, file reading/caching, and version/rollout; check every replica.

**29. Must the server certificate CA and client certificate CA be identical?**

**Answer:** No. Each verification direction has its own trust store/issuer.

**30. Which EKU does a client certificate need if the TLS profile enforces EKUs?**

**Answer:** `clientAuth`; server certificates normally need `serverAuth`.

**31. Does `up=1` on a scrape target prove the endpoint is free from public exposure?**

**Answer:** No. Scrape success does not reflect NetworkPolicy/firewalls or Internet reachability.

**32. Does `up=0` itself state whether the error is TLS or OAuth?**

**Answer:** No. Inspect `lastError`, logs, and URL/response to classify.

**33. How does `scrape_samples_scraped` help after fixing TLS?**

**Answer:** It verifies data is actually read, not merely that a connection succeeded, alongside duration and `lastError`.

**34. If an exporter sits behind a TLS proxy with an HTTP backend, is TLS end-to-end to the exporter?**

**Answer:** No. TLS ends at the terminating proxy; the backend hop needs network policy or additional TLS.

**35. When a target redirects to a new hostname, should all redirects with Bearer tokens be allowed?**

**Answer:** No. Verify trust boundaries/headers and canonical targets; `follow_redirects: false` may fit sensitive jobs.

**36. Why can service discovery/relabeling be a security risk?**

**Answer:** Metadata editors can indirectly change target address, scheme, and path; a job carrying credentials could be steered toward the wrong endpoint.

**37. What must be monitored when a certificate approaches expiry while scrapes remain UP?**

**Answer:** Expiry alerts from PKI, blackbox probes, or certificate exporters; do not wait for targets to reject certs before rotating.

**38. Does `probe_ssl_earliest_cert_expiry` necessarily track Prometheus's client certificate?**

**Answer:** No. It typically reflects the probed server TLS chain per module; client certs must be tracked separately.

**39. If one replica is UP and another DOWN after secret rotation while global queries still return data, is the incident over?**

**Answer:** No. Check each scraper/cert version individually because HA deduplication can hide a down replica.

**40. What are the core pieces of evidence to accept secure scraping?**

**Answer:** Right endpoint, verified TLS CA/SAN/SNI, right mTLS/HTTP auth identity/scope, secret protection/rotation, target scrape health + samples, security controls, and clear rollback.

## 47. Acceptance Checklist for Secure Scrape Targets

| Phase | Item | PASS Criterion |
|---|---|---|
| **Scope** | Prometheus identified as HTTP client | Not confused with inbound web API TLS/Remote Write |
| Scope | Exporter/proxy owner and access rights exist | Target lies within approved trust/network boundary |
| **Identity** | Server certificate chain | Trusted CA, complete intermediates |
| Identity | Server hostname | SAN matches DNS/IP and `server_name` if overridden |
| Identity | SNI/proxy | TLS termination and identity match proxy/endpoint |
| Identity | TLS versions | Minimum version matches policy (TLS12/TLS13 if supported) |
| Identity | `insecure_skip_verify` | **false/omitted**; never used as workaround |
| Identity | mTLS required? | Client cert/key match profile and server requires/verifies |
| Identity | Client CA/authorization | Server trusts client CA and checks identity/scope |
| **HTTP auth** | Basic/Bearer/OAuth2 | Exactly **one** HTTP auth type configured when needed |
| HTTP auth | OAuth2 token URL | Dedicated TLS CA/SAN for IdP and token permissions match audience |
| HTTP auth | Least privilege | Credential only holds read access for right tenant/path |
| **Secrets** | Distribution of CA/cert/key/token | Managed secret manager/volumes |
| Secrets | File permissions | Readable by process; keys/tokens not cluster-wide readable/public |
| Secrets | Logs/config/UI | No password/token/private key leaked in logs, labels, Git, URLs |
| Secrets | Rotation/expiry | Has owner, threshold, trust overlap, revocation workflow |
| Secrets | Rollback | Old credential still valid during safe window and recovery plan exists |
| **Discovery** | Target after relabeling | `__scheme__`, `__address__`, `__metrics_path__` accurate |
| Discovery | Tenant/namespace scope | SD selectors/NetworkPolicy prevent scraping arbitrary hosts |
| Discovery | Redirects/proxies | Redirect policy controlled; tokens never sent to unknown hosts |
| **Operator** | ServiceMonitor selection | Selectors/namespaces/Service ports accurate |
| Operator | Secret selectors | CA/cert/key/token match CRD version, namespace, RBAC |
| **Network** | Port exposure | No unjustified public exposure of metrics/debug endpoints |
| Network | TLS termination hops | Ingress/mesh/backend hops all have appropriate trust policies |
| **Validation** | `promtool check config` | Configuration valid for running Prometheus release |
| Validation | Canary GET | TLS verification enabled, right credentials and identity |
| Validation | Targets API | Empty `lastError`, health UP, right `scrapeUrl` |
| Validation | Samples | `scrape_samples_scraped` and expected metrics present |
| Validation | Alerting | No-data/target-down/expiry alerts function properly |
| Validation | HA replicas | All scraper replicas receive proper Secrets and scrape cleanly |
| Validation | Audit | GitOps change, evidence, owner, expiry date, and rollback trigger recorded |

Without evidence that **the server was verified via proper CA/SAN**, a rollout cannot be considered secure just because the target is UP.

## 48. References and Version Notes

The following documents help cross-check **exact configuration for your running Prometheus and Operator releases**:

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `scheme`, `tls_config`, `ca_file`, `cert_file`, `key_file`, `server_name`, `insecure_skip_verify`, `min_version`, `basic_auth`, `authorization`, `oauth2`, proxies, and redirects.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): trust assumptions, metrics/endpoint exposure risks, service discovery/relabeling impacts, HTTP Basic, TLS, credentials, and runtime security.
- [Prometheus — HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/): HTTPS configuration for **Prometheus's web endpoint**; use to distinguish inbound vs. outbound.
- [Prometheus — Securing API and UI endpoints](https://prometheus.io/docs/guides/tls-encryption/): illustrates server-side TLS, emphasizing that outbound scrape target TLS is separate.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `up`, `scrape_duration_seconds`, scrape-generated labels, and metrics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/targets`, `/api/v1/status/config`, `/api/v1/status/buildinfo` for read-only diagnostics.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): checking configs/rules before running scrapers; does not replace network TLS handshakes.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): ServiceMonitor endpoint `tlsConfig`, `authorization`, Secret selectors, and CRD-based scrape job management.
- [Prometheus Operator — Getting Started](https://prometheus-operator.dev/docs/getting-started/introduction/): how Operator generates Prometheus configs from ServiceMonitor/PodMonitor and organizational policies.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): distributing Secret volumes, usage, permissions, and secret lifecycles.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): identity, token semantics, and permissions when scraping the Kubernetes API.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): restricting permissions for service identities.
- [OpenSSL — s_client](https://docs.openssl.org/master/man1/openssl-s_client/): inspecting public TLS certificate chains/SNI on authorized endpoints.
- [Blackbox Exporter — README](https://github.com/prometheus/blackbox_exporter/blob/master/README.md): probing TLS/HTTP, per-module expiry metrics, and limitations when not probing client certificates.

Do not copy examples from `latest` to different Prometheus 2.x/3.x or Prometheus Operator CRD versions without validation/canary testing. Pay special attention to schema changes in OAuth2, HTTP auth, secret refs, and TLS file hot-reload behavior across releases.

**All `*.example.internal` hostnames, IP addresses, CA paths, namespaces, token placeholders, and incident scenarios are fixtures.** This document contains no real credentials, and no production connections or configuration changes were executed while writing it.

## 49. Conclusion

When **Prometheus scrapes a target over HTTPS**, it is an **HTTP client**. The primary goal of TLS is to verify the server using a **CA chain and DNS/IP SAN** (plus SNI when needed), protect transport confidentiality/integrity, and avoid sending credentials to a spoofed server. If the target requires **mTLS**, Prometheus must also present a client certificate + private key, and the target must actually verify that certificate against a **trusted client CA and authorization policy**. Basic, Bearer, or OAuth2 layers are separate **HTTP authentication**, not replacements for server TLS verification.

In direct Prometheus configuration, key fields live inside `scrape_configs`: `scheme: https`, `tls_config.ca_file/cert_file/key_file/server_name`, plus **one** suitable HTTP auth method. With Prometheus Operator, ServiceMonitor/PodMonitor merely declare equivalent options via CRDs and Secrets; verify mounting, RBAC, named Service ports, generated configuration, and target readback. TLS for the Prometheus web/API UI and TLS for Remote Write are **separate connections** and must not be confused with outbound scrapes.

A secure system must govern **secret lifecycles, SAN/EKU, expiry, and rotation**, keep tokens/keys out of logs/labels/URLs, prevent SD/relabeling or redirects from bypassing trust boundaries, and never use `insecure_skip_verify: true` to force a target UP. When failures occur, pinpoint the boundary across **DNS/TCP → TLS handshake → HTTP auth → metrics parse → TSDB append**, fix the real cause, validate config with promtool, and verify a canary with TLS verification active. Accept a rollout only when **identity, permissions, and data are all verified**, rather than relying on a single HTTP 200 or `up=1`.
