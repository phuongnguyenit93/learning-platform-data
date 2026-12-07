# Protecting the Web UI and API with TLS, Authentication, or a Reverse Proxy

## Objectives and Scope

In the **Security** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus does not only scrape metrics: it also serves a **web UI**, an **HTTP API for PromQL and metadata**, a `/metrics` endpoint, flag-controlled administrative/lifecycle APIs, and integrations with Grafana, Alertmanager, and many automated tools. If this port is exposed to an untrusted network without controls, others can read service names, labels, target addresses, metric values, and configuration, as well as issue heavy queries or invoke state-changing APIs if enabled.

The practical question is: **how do we encrypt transport, verify who is accessing, restrict which actions are permitted, and prevent paths that bypass a reverse proxy**, while keeping scrapers, Grafana, liveness/readiness probes, and automation working?

This lesson presents three complementary defense layers: **TLS**, **authentication**, and **authorization/access-boundary governance (authorization + network isolation)**. Examples use Prometheus Server on Linux/containers and Kubernetes in an illustrative environment; no real certificates, keys, or passwords are exposed. The term "Prometheus" primarily refers to the server binary; Agent mode and Alertmanager have their own web endpoints, requiring consistent policies without assuming a shared configuration file.

After this lesson, learners can:

1. Draw a client–proxy–Prometheus diagram and identify the trust boundaries.
2. List endpoints prone to exposing metadata, PromQL results, and administrative actions.
3. Choose **direct TLS via `--web.config.file`** or **TLS termination at a reverse proxy** based on transport requirements.
4. Create a `web.yml` document with a TLS server certificate, bcrypt-based Basic Auth, and optional mTLS client authentication.
5. Use `promtool check web-config` to validate the proper file type; distinguish it from `promtool check config`.
6. Understand that **Prometheus Basic Auth does not support per-user/per-group RBAC**; all users authenticated through it receive web/API access according to enabled flags.
7. Place a reverse proxy combined with SSO/OIDC/OAuth2 Proxy, group-based authorization, and method/URL restrictions.
8. Prevent direct bypasses via localhost binding, firewalls, Kubernetes Services/NetworkPolicies, and internal-only ingress.
9. Govern `--web.enable-admin-api`, `--web.enable-lifecycle`, and remote write/OTLP receiver flags following the principle of least privilege.
10. Distinguish protecting **web/API ingress** from protecting **scrape requests**, `remote_write`, **Alertmanager**, and **Grafana datasources**.
11. Choose auth models for browsers, machine clients, federation, and Prometheus self-scrape without printing secrets in logs.
12. Handle TLS certificate rotation, clock skew, SNI/SAN, mTLS client CA, and trusted proxy headers.
13. Practice read-only verification in staging, build a 401/403/200 matrix, and detect route bypasses.
14. Troubleshoot issues such as Grafana 401s, redirect loops, liveness failures, TLS verification failures, and UI login succeeding while API returns 403.
15. Apply runbooks, exercises with answers, and checklists before permitting production access.

**Technical scope:** Examples and guidance reflect Prometheus and exporter-toolkit documentation, which notes that web auth/TLS features carry **experimental** caveats; verify binary, CLI, controller, and OpenID Connect provider versions in your actual deployment environment. Do not treat an illustrative YAML snippet as an executed command. Only apply real changes in staging/production with proper authorization and corresponding rollout/rollback procedures.

## 1. Threat Model: Why the Prometheus Web/API Needs Protection

### 1.1. What Surfaces Does Prometheus Expose?

```mermaid
flowchart LR
  U["Operator / browser"] --> I["Reverse proxy / TLS / SSO"]
  G["Grafana datasource"] --> I
  C["Automation / promtool / curl"] --> I
  I --> P["Prometheus web listener :9090"]
  P --> Q["PromQL + metadata APIs"]
  P --> T["Targets / config / service discovery"]
  P --> M["/metrics, /federate"]
  P --> A["Lifecycle/admin APIs if enabled"]
  S["Application exporters"] --> P
  P --> W["remote_write / Alertmanager"]
```

It is not only HTML UI pages that contain data. Anyone with API access can query:
- `/api/v1/query` and `/api/v1/query_range`: metric values, infrastructure fluctuations, system names.
- `/api/v1/series`, `/api/v1/labels`, `/api/v1/label/{name}/values`: metadata, label values, deployment structure.
- `/api/v1/targets` and service discovery: internal targets and connection errors; do not treat target URLs as public data.
- `/api/v1/status/config`: running configuration; secret redaction may exist, but do not rely on it to waive access controls.
- `/metrics`: self-metrics about Prometheus health, `remote_write`, and operational paths.
- `/federate`: exporting metrics to other systems when used.
- Endpoints capable of modifying the system if administrative features are enabled.

**Principle:** You must protect the **entire listener/API**, not just `/graph` or the root `/` route.

### 1.2. Specific Security Objectives

| Property | Risk | Primary Control |
| --- | --- | --- |
| Confidentiality | Exposure of hostnames, jobs, labels, metric values | TLS, auth, network isolation, data minimization |
| Integrity | Admin API modifying/deleting series, stopping/reloading | Keep admin/lifecycle disabled, RBAC at proxy, mTLS |
| Availability | CPU/RAM-heavy queries, excessive requests | Query limits, rate limits, proxy timeouts, quotas, and SLOs |
| Identity | Who accessed the system? | SSO/OIDC, machine credentials, auditing at proxy |
| Authorization | Viewing permissions vs. administrative permissions differ | Identity-aware proxy/gateway, network separation; not Basic Auth alone |
| Change control | Certs/Secrets replaced wrongly or expired | Rotation, renewal alerts, canary, rollback |
| Data governance | Labels containing tokens/PII | Eliminate secrets from labels at source, retention, and access scope |

**TLS does not replace authentication**, and **authentication does not replace authorization**. A valid Basic Auth user can read many APIs with sensitive data because the application does not restrict them per team.

### 1.3. Example Attack Path from Misconfigured Deployment

1. A team adds OIDC login at `https://metrics.example.org`.
2. Ingress forwards to Service `prometheus:9090`.
3. The Service still has a public `type: LoadBalancer` or a node port/firewall allowing external networks.
4. Someone calls `http://service-ip:9090/api/v1/query` directly, bypassing the SSO proxy.

Result: The proxy may work perfectly, yet **fails to protect the remaining path**. Check every path to the process: Pod IP, Service, NodePort, LB, `hostNetwork`, port-forward permissions, and VPN/peering routes.

### 1.4. Assumptions Not to Apply

- "Prometheus is internal-only so it needs no auth": internal networks can still have compromised accounts or Pods in different trust domains on the same cluster.
- "The UI requires login, while the API can stay hidden": the PromQL API can expose more than the UI.
- "TLS ingress is enough": Ingress→Pod may still be plain HTTP, and other network/NodePort paths can bypass it.
- "Having Grafana login means the Prometheus API is automatically protected": Grafana only controls access through Grafana itself, not via Prometheus's direct URL.
- "Prometheus web Basic Auth is a read-only role": **There is no per-user RBAC** in built-in Basic Auth.
- "Hiding the Admin button in the UI disables the API": you must check **server flags** and proxy enforcement.

## 2. Three Deployment Patterns and Trust Boundaries

### 2.1. Pattern A — Direct TLS/Basic Auth on Prometheus

```mermaid
flowchart LR
  U["Admin / Grafana / machine client"] -->|HTTPS 9090| P["Prometheus --web.config.file"]
  P --> T["TLS server cert + bcrypt users"]
  P --> Q["API / Web UI"]
```

Advantages:
- Fewer operational components.
- TLS is handled directly by the process.
- Can use `basic_auth_users` or mTLS client certificates via web toolkit.
- Easy to test on a single host or small cluster.

Limitations:
- Server Basic Auth grants **full web access after authentication**, with no fine-grained per-team permissions.
- Managing many users/provisioning/SSO/MFA is difficult.
- When a password is used across many automations, rotation can be disruptive.
- Opening the HTTPS listener to a wide network requires firewalls, auditing, rate limiting, and query protections.

### 2.2. Pattern B — Reverse Proxy HTTPS + Edge SSO/OIDC

```mermaid
flowchart LR
  B["Browser"] -->|HTTPS 443| R["Nginx / Gateway / Ingress"]
  R -->|auth_request| O["OAuth2 Proxy + OIDC IdP"]
  O -->|202 allow / 401 reject| R
  R -->|restricted internal HTTP/TLS| P["Prometheus :9090"]
  M["Automation"] -->|bearer/mTLS + policy| R
```

Advantages:
- Centralizes SSO/MFA/sessions, user groups, and auth logs.
- Can separate browser paths and API/machine client paths.
- The reverse proxy enforces route/method allowlists and per-group policies.
- Exposes only the ingress, not the Pod/Service directly.

Limitations:
- Plain HTTP backend is acceptable **only when** the internal trust boundary permits it; otherwise, use TLS/mTLS to upstream.
- Must protect `X-Forwarded-*`, `X-Auth-Request-*`, and how identity is propagated.
- The proxy/IdP becomes a new failure domain; their HA and readiness are required.
- OAuth2/OIDC is not a feature toggled by a simple field inside Prometheus's `web.yml`.

### 2.3. Pattern C — Internal, Minimal Privilege, and No Public Exposure

```text
Prometheus:
  listen 127.0.0.1:9090 (single host)
  or ClusterIP + NetworkPolicy (Kubernetes)

Trusted access:
  VPN / SSH tunnel / access gateway / in-cluster probe
  with separated identity and logging

No public NodePort or public LoadBalancer.
```

This is still an access-controlled model, not "internal = completely safe." Only suitable when network isolation is genuinely proven and every client path is accounted for.

### 2.4. Choosing Based on Requirements

| Requirement | First Choice | Reason |
| --- | --- | --- |
| A few machine clients on a trusted network | TLS + Basic Auth or mTLS | Low operational overhead, provides identity |
| Enterprise with many employees/teams | Reverse proxy + SSO/OIDC | Centralizes MFA, group-based policy, auditing |
| Need to separate read-only queries and admin controls | Gateway path/method policy + server flags | Built-in Basic Auth has no RBAC |
| Compliance requires encrypting the internal hop as well | TLS/mTLS for proxy→Prometheus too | TLS termination at ingress alone is insufficient |
| Prometheus has no external access need | Private bind/ClusterIP/NetworkPolicy | Reduces attack surface |
| Multi-cluster/tenant isolation | Separate backends or authz gateway with proper policy/tenancy | Prometheus local API does not enforce tenant RBAC |

**Do not** pick "direct TLS" or "reverse proxy" based on personal preference; choose based on trust boundaries, users, machine integrations, and authorization requirements.

## 3. Distinguishing Web Server Config from Scrape Config

### 3.1. Two YAML Files with Different Functions

Prometheus has **two types of configuration** to distinguish:

| File/Flag | What Does It Manage? | Example Fields |
| --- | --- | --- |
| `prometheus.yml` via `--config.file` | Global scrape, SD, rules, Alertmanager, `remote_write`, client HTTP when scraping | `scrape_configs`, `rule_files`, `remote_write` |
| `web.yml` via `--web.config.file` | **HTTP server** serving Web UI/API | `tls_server_config`, `basic_auth_users`, `http_server_config` |
| Client HTTP config for promtool | Credentials of the **client sending requests** to Prometheus | `basic_auth`, `authorization`, `tls_config` |
| Reverse proxy config | HTTPS listener, SSO/authz, route/method policies | Nginx `auth_request`, `proxy_pass`, ingress TLS |

Do not add `tls_server_config` into `prometheus.yml` expecting the UI to switch to HTTPS. Likewise, do not put `scrape_configs` into `web.yml` to configure exporter authentication.

### 3.2. Both Server-Side and Client-Side Must Be Configured

If Prometheus enables HTTPS + Basic Auth on its listener:
- Browsers must connect via `https://...` and supply corresponding credentials/SSO.
- Grafana datasources must know the HTTPS URL, CA trust, and auth mode/credentials.
- Prometheus self-scrape of `/metrics` may need `scheme: https`, `tls_config`, and `basic_auth`; otherwise, the self-monitoring target can go `DOWN` due to `401`/TLS errors.
- Kubernetes probes calling endpoints may need adjustment so they are not blocked by auth/HTTPS.
- Automations using `promtool`/`curl` need explicit client configuration.

A web authentication change that succeeds yet breaks `prometheus` self-scraping and loses monitoring alerts **cannot be considered a PASS**.

## 4. Protecting Data Before Adding TLS

### 4.1. Metrics Can Contain Sensitive Data Even When the API Is Not Public

Examples of labels that should not exist:
- API keys, bearer tokens, session IDs, passwords.
- Emails/phone numbers or stable user IDs unless genuinely required and governed by data policy.
- Raw JWT strings, raw Authorization headers.
- Full URLs containing query parameters with secrets.
- Cross-boundary tenant identifiers that API users are not permitted to see.

Because Prometheus indexes labels and exposes them via `/api/v1/labels`, `series`, Grafana, and `remote_write`, **TLS only protects transit**; it does not remove sensitive data from the TSDB/history/backups.

### 4.2. Data Minimization Is the First Layer of Security

- Design labels with bounded cardinality; use route templates instead of raw URLs.
- Do not instrument raw credentials/PII.
- Control `metric_relabel_configs` and `write_relabel_configs` accurately, avoiding accidental cross-tenant data transmission.
- Design retention, backups, cloud storage RBAC, and auditing per policy.
- Restrict who can query metadata and federation.
- Be cautious with `/api/v1/status/config`, logs, and rule annotations containing internal URLs.

**Key point:** Not emitting unnecessary secret data in metrics is far better than merely hiding the API behind a password.

## 5. Direct TLS for Web UI/API Using `--web.config.file`

### 5.1. Path of an HTTPS Connection

A client connects to `https://metrics.example.internal:9090` and performs a TLS handshake:
1. Prometheus sends the server certificate with a SAN matching the accessed DNS name.
2. The client verifies the CA chain, hostname, certificate validity period, and TLS policy.
3. If TLS is valid, request/response data is encrypted in transit.
4. If Basic Auth or mTLS is also enabled, authentication must pass.
5. Once valid, Prometheus processes the HTTP request according to the permissions the web server actually provides.

**TLS only proves server identity and encrypts the channel**; without client authentication or an auth proxy, anyone with a network path can use the UI/API after the TLS handshake succeeds.

### 5.2. Example `web.yml` Enabling TLS Only

```yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/tls.crt
  key_file: /etc/prometheus/tls/tls.key
  min_version: TLS12
```

This is a **web server config**, loaded via `--web.config.file`, not `prometheus.yml`. Paths assume files are mounted into the container with proper read permissions and that the certificate has a SAN matching the actual hostname. `TLS12` is the example minimum; apply your organization's current policy and verify against crypto libraries/clients.

Illustrative command:

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.config.file=/etc/prometheus/web.yml \
  --web.listen-address=127.0.0.1:9090
```

`127.0.0.1` is appropriate when the client/proxy runs on the same host. If using a Kubernetes Service to access the Pod directly, the listen address may need `0.0.0.0:9090`, but you **must** restrict ingress via Service, NetworkPolicy, and firewalls. Do not copy binding all interfaces without the policies.
By default in current Prometheus CLI releases, `--web.listen-address` may be `0.0.0.0:9090`; **do not** assume the HTTP API listens only on localhost. When accessing via FQDN from another host, a routable network address and corresponding firewall/auth are required; the localhost bind example above is for a co-located client/proxy/tunnel.

### 5.3. Checking Web Config Before Restarting

```bash
promtool check web-config /etc/prometheus/web.yml
```

Official `promtool` documentation includes `check web-config` for web TLS/auth YAML. A config passing syntax checks **does not prove** that the CA is trusted, DNS SAN is accurate, key files are readable in the Pod, security policies are satisfied, or the listener cannot be bypassed.

```bash
curl -vI \
  --cacert /etc/monitoring/trust/prometheus-ca.crt \
  https://metrics.example.internal:9090/-/ready
```

This is a check **when the endpoint is permitted for access**. `--cacert` points to a valid test/enterprise CA; if the certificate is from an already trusted public CA, a custom CA flag is unnecessary. Never use `curl -k`/`--insecure` to declare TLS protection satisfactory.

### 5.4. Per-Request File Reading and Certificate Replacement

Prometheus/exporter-toolkit web config guidance states that `web.yml` is **read on each incoming request**, allowing certificate/key replacement without requiring a restart in supported setups. In practice, however, you should:
- Use atomic secret rotation/mount updates, ensuring certificate and key **match as a pair**.
- Verify the process retains read permissions after rotation.
- Check cert chain, SAN, expiration, and handshake via a real client.
- Watch for a burst of client failures during updates; avoid empty or half-written key files.
- Test in staging for your specific Prometheus/exporter-toolkit version, as Kubernetes secret projection/caching behaviors have limits.

**Do not** assume changes to `prometheus.yml` are also applied per HTTP request. Web config and scrape config have different reload mechanisms.

### 5.5. TLS Policy: More Than Just Enabling HTTPS

Verify:
- `min_version` is at least TLS 1.2 per policy; TLS 1.3 if both clients and server support it.
- Certificate has appropriate DNS/IP SANs, a valid chain, and has not expired.
- Private key is kept in a Secret/secret store, never committed to Git or logged.
- Do not force weak legacy cipher suites; rely on Go crypto/TLS defaults where appropriate.
- Clients do not enable `insecure_skip_verify`.
- Avoid unwanted mixed-content/HTTP redirects; enable HSTS on the right domain after testing.
- If using a proxy, verify TLS from **browser→proxy** and **proxy→backend** per policy.

Do not equate "HTTPS shows a green padlock in the browser" with all internal hops being encrypted.

## 6. Built-in Basic Auth: Bcrypt Hashing and Permission Limits

### 6.1. Mechanism

Prometheus web auth supports:

```yaml
basic_auth_users:
  observer: '<PASTE_BCRYPT_HASH_FROM_APPROVED_GENERATOR>'
```

The value in angle brackets is an **intentionally invalid placeholder**, not a usable password or hash. Prometheus requires a **bcrypt hash** in `basic_auth_users`; plaintext passwords must not be written.

In the web toolkit, users authenticated via Basic Auth receive **access to the entire web server**; built-in Basic Auth **does not distinguish read-only vs. admin per user**. If multiple roles/groups are needed, implement authorization at a reverse proxy/gateway or separate backends/tenants.

### 6.2. Generating a Bcrypt Hash Safely

A bcrypt hash can be generated using `htpasswd` in an authorized terminal:

```bash
htpasswd -nBC 12 observer
```

The command prompts interactively for the password; output looks like:

```text
observer:$2y$12$...bcrypt-hash-generated-at-runtime...
```

Take **only the string after the colon** for `basic_auth_users.observer`; never write plaintext into YAML or commit real-environment hashes/policies into a tutorial. Bcrypt hashes do not decrypt directly back to plaintext, but can still be offline-bruteforced if the file leaks; enforce strong passwords, secret storage, and rotation.

Across some versions/tools, the bcrypt prefix may be `$2a$`/`$2b$`/`$2y$`. Check your Prometheus/toolkit version and run `promtool check web-config`. Never use `htpasswd -b` with the password on the command line, as shell history/process lists can expose it.

### 6.3. Illustrative TLS + Basic Auth File

```yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/tls.crt
  key_file: /etc/prometheus/tls/tls.key
  min_version: TLS12

basic_auth_users:
  observer: '<REPLACE_WITH_VALID_BCRYPT_HASH>'
  automation: '<REPLACE_WITH_ANOTHER_VALID_BCRYPT_HASH>'
```

This is a **non-runnable template as-is**; placeholders must be replaced with real bcrypt hashes in a secret-managed file in staging, keeping secrets out of Git. Two users are only two identities; they **do not** automatically receive different permissions.

### 6.4. Testing HTTP 401 and Success

```bash
# Without password: expect 401 (not 200)
curl -i \
  --cacert /etc/monitoring/trust/prometheus-ca.crt \
  https://metrics.example.internal:9090/api/v1/query?query=up

# With permitted account: curl prompts for password, keeping it out of URL/CLI
curl -u observer \
  --cacert /etc/monitoring/trust/prometheus-ca.crt \
  -G 'https://metrics.example.internal:9090/api/v1/query' \
  --data-urlencode 'query=up'
```

The password is entered interactively; be mindful of shell/session recording and machine clients. Never put credentials in `https://user:pass@host/` inside Grafana/dashboards/chat or query strings.

### 6.5. Basic Auth Over Plaintext HTTP Is Insufficient

Basic Auth sends an `Authorization: Basic <base64>` header; Base64 is **representational encoding**, not cryptographic encryption. Over plaintext HTTP between client→Prometheus, any network observer can read the credentials. **TLS or a protected transport tunnel is mandatory**; putting Basic Auth directly on a public HTTP endpoint is wrong.

### 6.6. Bcrypt Cost and CPU Load

Higher bcrypt cost consumes more CPU, affecting request latency. The web toolkit recommends Basic Auth for **a small number of clients**; for many users/automations, consider mTLS or a reverse proxy with dedicated identity management.

Do not copy an extremely high cost factor thinking "more secure at zero cost." Set it per security policy, benchmark authentication throughput, and rate-limit login attempts/connection rates at the edge.

### 6.7. Rotating Passwords and Protecting the File

When changing a user/password:
1. Prepare the new secret in a secret manager/Kubernetes Secret.
2. Confirm `web.yml` is updated atomically and remains readable.
3. Run `promtool check web-config` against the new file and TLS paths.
4. Verify the new user logs in and the old user loses access per policy.
5. Update Grafana/automation clients during the planned rotation window.
6. Monitor `401`/authentication failure rates and probe health.
7. Do not leave duplicate/unnecessary passwords active indefinitely.

Basic Auth limitations: no MFA, no group-managed login sessions, and no native read-only roles. Use SSO/proxy when needs grow beyond a few clients.

## 7. mTLS: When Clients Must Also Present Certificates

### 7.1. Server TLS vs. Client Authentication

- **TLS server authentication**: the client verifies Prometheus's certificate.
- **mTLS**: Prometheus additionally requires the client to present an X.509 certificate issued by a trusted CA.
- mTLS helps identify **machine/service clients**, but **does not grant per-route/per-metric RBAC** unless a proxy/service implements authorization logic based on certificate identity.

### 7.2. `web.yml` Requiring Client Certificates

```yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/server.crt
  key_file: /etc/prometheus/tls/server.key
  min_version: TLS12
  client_ca_file: /etc/prometheus/tls/approved-client-ca.crt
  client_auth_type: RequireAndVerifyClientCert
```

**`RequireAndVerifyClientCert`** is necessary if policy truly requires clients to present a valid certificate. Values like `NoClientCert` or `RequestClientCert` do not enforce the same mandatory verification.

The client CA used to verify callers **need not be the same** as the CA that issued the server certificate. Restrict client SANs/issuance per policy and verify in staging. Having a client cert signed by an allowed CA does not mean a single team may query all data; protect certificate issuance/delegation permissions.

### 7.3. mTLS Curl Client

```bash
curl --cacert /etc/trust/prometheus-root-ca.crt \
  --cert /etc/client/certs/reader.crt \
  --key /etc/client/certs/reader.key \
  -G 'https://metrics.example.internal:9090/api/v1/query' \
  --data-urlencode 'query=up'
```

Paths are illustrative. If Basic Auth is also enabled in `web.yml`, clients must satisfy **both** layers as enforced by the web handler. Where browser users cannot easily obtain client certs, split the browser path through an SSO proxy and the machine path through an mTLS gateway rather than forcing every user to install certs unnecessarily.

### 7.4. Limitations of Direct mTLS on Prometheus

- Revocation/certificate lifecycle must be handled by the CA/PKI/gateway.
- If multiple client certificates are valid, Prometheus does not automatically assign read-only query permissions per certificate group.
- A lost cert grants valid client access until rejected by policy or expired.
- Client cert private keys need separate permissions/rotation and must never be embedded in public files.
- Self-scrape and probes may need client certs or a controlled check path.

**mTLS is very useful for workload identity**, but it is not a complete authorization engine.

## 8. Client Config: Prometheus Self-Scrape, Grafana, and promtool

### 8.1. Self-Scrape After Enabling Web HTTPS/Basic Auth

A job in `prometheus.yml` can use:

```yaml
scrape_configs:
  - job_name: prometheus-self
    scheme: https
    static_configs:
      - targets:
          - metrics.example.internal:9090
    tls_config:
      ca_file: /etc/prometheus/trust/approved-ca.crt
      server_name: metrics.example.internal
    basic_auth:
      username: observer
      password_file: /etc/prometheus/secrets/self-scrape-password
```

This configuration is **HTTP client** config because Prometheus calls its own `/metrics` endpoint. With Basic Auth, `password_file` contains the **plaintext password** for client login; mount it as a secret with minimal file permissions and never paste it into Git or logs. It is **different** from `web.yml`, which holds the bcrypt hash.

Conditions:
- `metrics.example.internal` must resolve from the Pod/host and match the certificate SAN.
- Do not target `127.0.0.1` if the certificate only has DNS SAN `metrics.example.internal`, unless a valid `server_name` is configured and supported properly by the TLS client.
- `password_file` must be readable and rotated in sync with the web server user.
- If mTLS is enabled, add appropriate `tls_config.cert_file` and `key_file`.

### 8.2. Do Not Enable `insecure_skip_verify` to "Fix" TLS

```yaml
# Do not use as a production configuration:
tls_config:
  insecure_skip_verify: true
```

Depending on schema, this disables server cert verification, allowing a client to connect to an impersonating endpoint and send passwords/bearer tokens. Fix handshake errors by correcting SANs, CA chains, trust bundles, clocks, `server_name`, or reverse proxy configuration.

### 8.3. Promtool Has Its Own Client Config

```yaml
# /etc/promtool/http-client.yml (template)
basic_auth:
  username: observer
  password_file: /etc/promtool/secrets/password
tls_config:
  ca_file: /etc/promtool/trust/prometheus-ca.crt
```

Read-only examples:

```bash
promtool check healthy \
  --url=https://metrics.example.internal:9090 \
  --http.config.file=/etc/promtool/http-client.yml

promtool check ready \
  --url=https://metrics.example.internal:9090 \
  --http.config.file=/etc/promtool/http-client.yml
```

`--http.config.file` configures the **client sending HTTP requests**, not `--web.config.file` of the Prometheus server. Check CLI options for your binary version and do not confuse the two flags.

### 8.4. Grafana Datasource Also Needs Independent Credentials

For Grafana using Prometheus as a datasource:
- Set the URL to `https://metrics.example.internal:9090` or a private reverse-proxy endpoint.
- Configure certificate trust (CA) and Basic Auth/SSO/service credentials per Grafana datasource and organizational guidelines.
- Never embed credentials in dashboard JSON/URL queries.
- Never enable "Skip TLS verification" permanently to bypass CA errors.
- Use a dedicated Grafana service identity rather than reusing a human admin account.
- Test both Explore/Panel queries and service-account permissions/SSO flows.

A valid Grafana login **does not guarantee** the Prometheus backend has TLS/auth or lacks API bypass paths.

### 8.5. Distinguishing Health Endpoints from Data Queries

`/-/healthy` and `/-/ready` only check lifecycle status. Even if they return `200`, authenticated clients querying `/api/v1/query` may still fail due to TSDB/query load. Conversely, when Basic Auth is enabled, an unauthenticated probe may receive `401`; do not immediately conclude Prometheus is dead.

In Kubernetes, probe strategy must check proper transport/auth **along the Pod path being monitored**, not open an unauthenticated Internet route just so probes succeed.

## 9. Reverse Proxy: Protecting Both UI and API with One Policy

### 9.1. A Proxy Is More Than a TLS Terminator

A reverse proxy in front of Prometheus can:
- Terminate HTTPS at the edge and serve certificates from PKI/cert-manager.
- Call an OIDC/OAuth2 authorization service to authenticate browsers.
- Enforce allow/deny rules by group, path, and HTTP method.
- Write audit logs (redacted), rate-limit, and cap max request/body sizes and timeouts.
- Restrict source networks via VPN/private networks/IP allowlists where needed.
- Forward traffic to Prometheus over a private upstream or TLS/mTLS.

**Default should be deny** if authentication fails; never configure "ignore auth errors" to avoid breaking dashboards.

### 9.2. At Which Layer Does SSO/OIDC Operate?

Prometheus Server itself **does not have enterprise OIDC login/consent/session/RBAC built into `web.yml`**. A common pattern:

```mermaid
sequenceDiagram
  participant Browser
  participant Proxy as Nginx/Gateway
  participant Auth as OAuth2 Proxy
  participant IdP as OIDC Provider
  participant P as Prometheus
  Browser->>Proxy: GET /graph (HTTPS)
  Proxy->>Auth: auth_request /oauth2/auth
  alt Session not yet authenticated
    Auth-->>Proxy: 401
    Proxy-->>Browser: 302 /oauth2/start
    Browser->>Auth: OIDC login flow
    Auth->>IdP: Authorization Code / PKCE per config
    IdP-->>Auth: Identity claims
    Auth-->>Browser: Session cookie + redirect
  else Valid session
    Auth-->>Proxy: 202 allowed
    Proxy->>P: GET /graph (private upstream)
    P-->>Proxy: UI content
    Proxy-->>Browser: 200
  end
```

This diagram is conceptual. Actual configuration depends on OAuth2 Proxy/IdP release, cookie domain/SameSite/CSRF, callback URLs, user/group claims, and proxy security policy. Never write the IdP client secret into public Nginx/Ingress YAML.

### 9.3. Nginx Fragment with `auth_request`

Suppose Nginx and OAuth2 Proxy run on the **same host** as Prometheus, Nginx listens on HTTPS `443`, and Prometheus listens only on `127.0.0.1:9090`. This is an **illustrative sample**, lacking full OIDC provider setup and production governance policies:

```nginx
server {
    listen 443 ssl;
    server_name metrics.example.internal;

    ssl_certificate     /etc/nginx/tls/metrics.crt;
    ssl_certificate_key /etc/nginx/tls/metrics.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    # OAuth2 Proxy handles login/callback at /oauth2/.
    location /oauth2/ {
        proxy_pass http://127.0.0.1:4180;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
    }

    # Internal auth subrequest. Do not make this route public.
    location = /oauth2/auth {
        internal;
        proxy_pass http://127.0.0.1:4180/oauth2/auth;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Uri $request_uri;
    }

    # Defense-in-depth: block mutating paths at the edge.
    location ^~ /api/v1/admin/ {
        return 403;
    }
    location = /-/reload { return 403; }
    location = /-/quit   { return 403; }

    # API: fail with HTTP 401/403, not an HTML login redirect.
    location /api/ {
        auth_request /oauth2/auth;
        proxy_pass http://127.0.0.1:9090;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header Authorization "";
    }

    # Browser UI and other endpoints still require auth.
    location / {
        auth_request /oauth2/auth;
        error_page 401 = @oauth2_signin;
        proxy_pass http://127.0.0.1:9090;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header Authorization "";
    }

    location @oauth2_signin {
        return 302 /oauth2/start?rd=$scheme://$host$request_uri;
    }
}
```

**Mandatory review before production:**
- `127.0.0.1` is valid only when processes share the same network namespace/host; in Kubernetes, sidecars can use `localhost`, whereas Nginx and Prometheus in separate Pods must use internal Service DNS plus NetworkPolicy/upstream TLS.
- Configure OAuth2 Proxy fully with `--reverse-proxy`, `--trusted-proxy-ip`, `--oidc-issuer-url`, `--client-id`, and callbacks/sessions/claims outside this Nginx snippet; never infer "`auth_request=202` means every group has view permission."
- With `location /oauth2/`, ensure this route serves only the locked-down OAuth2 Proxy ingress/session; never let it proxy freely to arbitrary URLs.
- Test Nginx location precedence, URL normalization, path encodings, and Ingress rewrites to avoid path-policy bypasses.
- `Host` and `X-Forwarded-*` must be set by **trusted ingress**; restrict virtual hosts/catch-all servers and do not trust client-supplied headers.
- `proxy_set_header Authorization ""` prevents accidentally forwarding browser tokens to an HTTP upstream. If the upstream also requires Basic Auth/mTLS, configure controlled technical credentials at the right layer so required credentials are not stripped by mistake.
- The `/api/` block only checks authentication; **to achieve read-only RBAC**, add **real authorization policy** (OIDC group claims/token scopes, gateway ACLs) instead of treating the example as role-separated.
- Add rate limiting/request limits and upstream TLS/HA per deployment profile.

### 9.4. Why Should APIs Return 401 Instead of Redirecting to a Login Page?

A browser calling `/graph` without a session may expect a `302` to `/oauth2/start`. However, Grafana/`promtool`/curl calling `/api/v1/query` expect:
- `401 Unauthorized` when credentials are missing/invalid.
- `403 Forbidden` when recognized but **lacking permission**.
- `200` when the request is valid and the query succeeds.

If a proxy returns a `302` HTML login page to a JSON API client, Grafana may fail parsing JSON/HTML, or automation may loop on redirects without knowing why. Separate **browser** and **API machine client** logic and test each path.

### 9.5. HTTP API and Web UI Can Use Two Separate Vhosts

A stronger architecture:
- `metrics-ui.example.internal`: browser SSO, permitted user groups, UI.
- `metrics-api.example.internal`: mTLS or bearer machine identity, allowing only required GET/POST query routes, no login redirects.
- Both route upstream to the same private Prometheus, with **no other direct paths**.
- Group/route permissions and auditing differ by use case.

This is an **architectural pattern**, not a mandate for two hostnames in every cluster. When two vhosts share an upstream, ensure the API vhost does not accidentally open routes that the UI vhost blocks.

### 9.6. RBAC: Asking What a Valid User *Is Allowed to Do*

Example table:

| Group/Role | UI/Query | Targets/Status/Config | Federation | Admin/Lifecycle |
| --- | --- | --- | --- | --- |
| Viewer | Yes, if permitted | Can be restricted by policy | No by default | No |
| Operator | Query + view targets | Yes, need-to-know | Allowed for service identity | Not via public ingress |
| Automation | Specific APIs per action/scope | By allowlist | When verified need exists | No |
| Break-glass admin | Per policy and audit | Yes | As needed | Isolated admin path only; prefer CLI/ops control |

Prometheus local Basic Auth **does not enforce this table**. You must use gateway/SSO group authorization, network-level separation, or an appropriate data isolation architecture. If the proxy only checks "logged in," every authenticated group can still access every proxied API.

## 10. Paths and URLs Behind a Reverse Proxy: `external-url` and `route-prefix`

### 10.1. The Subpath Problem

If users access Prometheus at:

```text
https://monitor.example.internal/prometheus/
```

while the process listens on `http://127.0.0.1:9090`, links/callbacks/redirects need to know the base URL. Prometheus has flags:
- `--web.external-url`: public URL of Prometheus, used to generate links and optionally containing a path prefix.
- `--web.route-prefix`: prefix for internal HTTP routes, defaulting to the path of `--web.external-url`.

### 10.2. Keep-Prefix Pattern

Example:

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.external-url=https://monitor.example.internal/prometheus/ \
  --web.route-prefix=/prometheus
```

The proxy forwards the path keeping `/prometheus/...` to Prometheus (no stripping). Test carefully because proxy rewrite semantics vary with `proxy_pass` trailing slashes/Nginx locations.

### 10.3. Proxy-Strip-Prefix Pattern

If the proxy receives `/prometheus/...` and strips the prefix before forwarding `/...` upstream:

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.external-url=https://monitor.example.internal/prometheus/ \
  --web.route-prefix=/
```

Correspondingly, the proxy must rewrite URLs accurately and **apply auth/routing policies both before and after rewriting**. Do not copy these flags verbatim and assume APIs align if proxy path mapping differs.

### 10.4. Common Errors

- Web page loads, JS/CSS return 404: mismatched route prefix/rewrite.
- Query API returns 404 under subpath: client calls `/api/v1/query` instead of `/prometheus/api/v1/query`, or proxy strips improperly.
- `http↔https` redirect loops: misaligned `external-url`/`X-Forwarded-Proto`/TLS termination.
- Grafana datasource URL has wrong subpath or auth cookie `Path` is wrong.
- A `location /api/` rule fails to protect `/prometheus/api/` rewritten differently.

**Important security note:** Never conclude "the `/api/v1/admin/` route is denied" before testing with prefixes/encodings/URL normalization and alternate ingress routes.

## 11. Protecting Admin and Lifecycle APIs: Disable at Source Before Filtering at Proxy

### 11.1. Default Flags

In Prometheus Server:
- `--web.enable-admin-api`: enables HTTP APIs for administrative actions, **disabled by default**.
- `--web.enable-lifecycle`: enables `/-/reload` and `/-/quit` over HTTP, **disabled by default**.
- `--web.enable-remote-write-receiver` and `--web.enable-otlp-receiver`: data ingestion endpoints, **should not be enabled unless genuinely needed**.

Enable them only when architecture requires it and corresponding network/auth/authorization controls exist. Disabling a flag **at the process** is stronger than hiding UI buttons or denying certain routes at a proxy.

### 11.2. Admin APIs Can Affect Data

Example administrative APIs (described only, **do not** run) include:
- Deleting time series by selectors.
- Cleaning tombstones.
- Snapshotting the TSDB via API.

Never expose `/api/v1/admin/tsdb/...` to the Internet or to viewers. These operations impact data/IO and may not be easily reversible. This lesson **provides no write commands** to test against a live server.

### 11.3. Reload and Quit Differ from Readiness

`/-/reload` and `/-/quit` are enabled only with `--web.enable-lifecycle`. If someone can call them:
- `/-/reload` can apply new config/rules.
- `/-/quit` can request process shutdown.
- An uncontrolled API client or CSRF-like misuse can cause availability loss if the route is exposed.

Prometheus can reload configuration via signal or an Operator config-reloader internally without needing public lifecycle HTTP access. In an Operator model, allow the operator/reloader to reload over a private channel while ingress denies lifecycle routes; test that the reloader still works.

### 11.4. Blocking Across Multiple Layers

Defense in depth:
1. Keep sensitive flags **disabled** when not needed.
2. Have ingress/proxy allowlist specific machine identities and routes.
3. NetworkPolicy/firewalls allow only necessary clients to reach the backend.
4. Keep Services off public `NodePort`/`LoadBalancer` when unneeded.
5. Maintain audit logs, change approvals, and egress/ingress metrics.
6. Test 403/404 responses for denied paths from external clients.
7. Test that direct backend addresses are unreachable from external networks.

**Do not rely solely on a regex deny for `/admin/` in Nginx** when another path to the same process remains open.

### 11.5. GET Routes Also Affect Availability

Even with all mutating APIs disabled, an authorized query user can still generate high load:
- Overly wide range queries with many points.
- Broad regex label matchers scanning high cardinality.
- High concurrency from automation.
- Metadata APIs enumerating vast numbers of series.

Combine Prometheus query limits/timeouts/concurrency, gateway rate limiting, and per-user/per-client quota policies where available. Basic Auth does not automatically create per-username resource quotas.

## 12. Trusted Headers and Reverse Proxy Bypass Vectors

### 12.1. Which Source Headers Can Be Trusted?

Headers such as `X-Forwarded-For`, `X-Real-IP`, `X-Forwarded-Proto`, `X-Forwarded-User`, or `X-Auth-Request-Email` can be **forged by clients** if a proxy forwards them verbatim without overwriting/validating.

Principles:
- Only trust headers from a **trusted proxy hop** over a restricted network path.
- Nginx/Ingress must overwrite identity/client-address headers from external sources.
- OAuth2 Proxy `--reverse-proxy` needs an accurate `--trusted-proxy-ip`; do not trust all sources.
- Never use `X-Forwarded-User` for admin decisions unless verified as **signed/guaranteed** by the auth gateway.
- Prevent clients from calling OAuth2 Proxy `/auth` directly as an open authentication oracle, and prevent direct calls to Prometheus.

### 12.2. Two Cases Not to Mix

**Case A:** The proxy authenticates browsers via OIDC and sends plain HTTP to a private Prometheus. Valid when the trust boundary accepts a plain internal hop and NetworkPolicy/localhost protects the path. However, any client reaching Prometheus directly bypasses SSO.

**Case B:** Prometheus also enables upstream mTLS/Basic Auth. Then the reverse proxy must act as an **authorized client**, presenting technical certs/credentials to upstream and protecting that Secret. If Nginx strips `Authorization` as in Section 9's example, do not expect Prometheus Basic Auth to succeed on its own. Define a clear responsibility model and validate end-to-end.

### 12.3. Path Normalization and Method Policies

A proxy rule `location /api/v1/admin/` might not cover all variants:
- Encoded slashes/dot segments and URL normalization.
- URLs with path prefixes from `external-url`/`route-prefix`.
- HTTP methods other than GET/POST or altered forwarded headers.
- A second Ingress pointing to the same Service.
- RBAC-permitted `kubectl port-forward` or a public NodePort.

A good policy uses an **allowlist** of endpoints required by viewers/automation, enforces allowed methods, and disables admin/lifecycle flags at the source. Do not instruct learners to test bypasses on unauthorized networks; labs only inspect authorized staging paths.

### 12.4. Browser Sessions, Cookies, and CSRF

SSO proxies typically set session cookies:
- Require `Secure` on HTTPS, `HttpOnly`, and appropriate `SameSite`.
- Allowlist callback/redirect URLs to prevent open redirects.
- Never store the OAuth2 Proxy session secret in a public ConfigMap.
- Enforce session revocation/logout, IdP group membership, MFA, token expiry, and rotation per policy.
- Configure CSRF protections at the OAuth2 Proxy/IdP; never assume every reverse proxy enables them automatically.

**Correct AuthN with broken redirects/sessions can cause login loops or session hijacking**; this is part of UI protection, not just Prometheus config.

### 12.5. Availability of IdP and Proxy

When the IdP/OAuth2 Proxy goes down:
- Browsers may be unable to establish new logins.
- Existing sessions may continue or expire depending on session cache settings.
- API clients depending on bearer token issuance may fail.
- Internal Prometheus scraping/alerting should not stop merely because the UI proxy is down, provided they do not share that critical auth path.

Design HA/redundancy for proxies and auth services per RTO, and monitor 401/403/5xx/redirect loops. Never enable fail-open when the IdP is down unless governed by an explicit, controlled, risk-accepted policy.

## 13. Kubernetes: Ingress TLS, Private Services, and NetworkPolicy

### 13.1. Three Access Paths Can Coexist

In Kubernetes, a Prometheus instance is often accessed via:
- **Ingress/Gateway**: URL for external browsers/Grafana.
- **ClusterIP Service → Pod**: in-cluster clients such as Grafana, Alertmanager, sidecars, self-scrape, or automation.
- **Kubernetes API port-forward/exec**: administrative paths permitted via RBAC that do not go through Ingress.

```mermaid
flowchart TD
  INTERNET["User/VPN / outside cluster"] --> IN["Ingress TLS + SSO"]
  IN --> SVC["Private ClusterIP Service"]
  GRAF["Grafana / internal service"] --> SVC
  SVC --> POD["Prometheus Pod :9090"]
  K8S["Kubernetes API + RBAC"] --> PF["kubectl port-forward permissions"]
  PF --> POD
  NPC["NetworkPolicy/CNI enforcement"] -.-> POD
```

When securing it, define **who has permission on each path**. NetworkPolicy takes effect when supported by the CNI; it does not replace Kubernetes RBAC for `pods/portforward` or cloud load balancer configuration.

### 13.2. Ingress TLS May Only Encrypt Browser → Ingress

Conceptual `Ingress` example:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: prometheus-ui
  namespace: monitoring
spec:
  ingressClassName: internal-nginx
  tls:
    - hosts:
        - metrics.example.internal
      secretName: prometheus-ingress-tls
  rules:
    - host: metrics.example.internal
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: prometheus-web
                port:
                  number: 9090
```

**Note:** This is a skeleton **without SSO/auth**; `internal-nginx`, `prometheus-web`, and `prometheus-ingress-tls` are names to verify and may not exist in your cluster. Do not apply this manifest alone and claim the UI is secure.

With common Ingress TLS termination:
- Client → Ingress: **HTTPS**.
- Ingress → backend Service/Pod: **may be plain HTTP** unless controller/backend protocol/mTLS is configured separately.
- Ingress class, load balancer network exposure, and auth annotations depend on the controller.

If policy requires encrypting east-west traffic, enable TLS/mTLS upstream or via an appropriate service mesh/gateway and verify both hops.

### 13.3. SSO at Ingress Is Controller-Specific

With **ingress-nginx** and a deployed OAuth2 Proxy, external auth uses annotations like:

```yaml
metadata:
  annotations:
    nginx.ingress.kubernetes.io/auth-url: "https://auth.example.internal/oauth2/auth"
    nginx.ingress.kubernetes.io/auth-signin: "https://auth.example.internal/oauth2/start?rd=$escaped_request_uri"
```

This is an **illustrative fragment for ingress-nginx**, not a universal property across all Gateway API/Ingress controllers. Do not deploy placeholder URLs; verify OAuth2 Proxy session policies, auth service reachability, group-level authorization, trusted ingress headers, and fail-closed behavior.

**Warning:** `auth-signin` may redirect `/api/` requests to an HTML login page. For machine APIs, use a separate route/Ingress or controller policy returning 401/403 instead of 302; never assume the annotation handles it automatically.

### 13.4. NetworkPolicy Allowing Only the Ingress Controller to Touch the Prometheus Web Port

Sample policy restricting **ingress** to Prometheus Pods, using hypothetical labels:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: prometheus-web-ingress
  namespace: monitoring
spec:
  podSelector:
    matchLabels:
      operator.prometheus.io/name: platform
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-internal
          podSelector:
            matchLabels:
              app.kubernetes.io/name: ingress-nginx
      ports:
        - protocol: TCP
          port: 9090
```

**This sample policy is insufficient as-is for every deployment.** Applied verbatim:
- Only Pods/Namespaces matching the labels are allowed ingress to port 9090 under this policy; direct self-scrape, in-cluster Grafana, other Prometheus replicas, kubelet probes, or Operator config-reloader may be impacted depending on paths/CNI.
- If `podSelector` fails to match the real Prometheus Pod, the policy **protects zero Pods**.
- If the CNI does not enforce NetworkPolicy, the object exists without blocking traffic.
- Traffic from nodes/kubelet, `hostNetwork`, external LoadBalancers, and port-forwarding has CNI/Kubernetes-specific exceptions/semantics; never assume they are blocked automatically.
- Policies are **additive**: another NetworkPolicy can allow additional sources; inspect all policies selecting the Pod.
- Specifying only `Ingress` does not restrict egress from Prometheus to exporters/Alertmanager/`remote_write`. If default-deny egress exists, allow needed destinations separately.

**Proper process:** Inspect real labels, establish reviewed default-deny/allowlists, and test **allowed/denied** paths in staging with representative Pods from each trust domain.

### 13.5. Do Not Leave the API Open via Another Service

A cluster may simultaneously contain:
- Service `prometheus-operated` created by the Operator.
- Service `prometheus-web` for Ingress.
- Legacy `prometheus-public` Service from an old chart.
- Unused `NodePort` or public `LoadBalancer`.
- Direct Pod IPs on the overlay network.
- `kubectl port-forward` from users with RBAC.

**Do not check only the Ingress.** Inventory Services/types/external IPs, network rules, routes, and `pods/portforward` RBAC. Users with `port-forward` to Prometheus do not go through Ingress SSO; treat this permission as a privileged path requiring audit.

### 13.6. Probes When Migrating from HTTP to HTTPS+Auth

Kubelet commonly uses `httpGet` with `scheme: HTTP/HTTPS`, while Basic Auth/mTLS introduces extra requirements:
- HTTPS probes must use `scheme: HTTPS` and an appropriate endpoint; **per Kubernetes documentation, kubelet HTTPS HTTP probes skip server certificate verification**. Therefore, a passing probe does not prove CA/SAN validity; use an independent client with verification enabled to test TLS.
- Basic Auth requires credentials; never hardcode plaintext Basic headers in committed manifests.
- Some images lack shell/curl for `exec` probes.
- Operator may manage probes automatically; manually patching Operator-managed StatefulSets gets reconciled away.
- If TLS proxy sits at Ingress while the Pod remains private HTTP, internal liveness/readiness can stay HTTP; **valid only when direct Pod access is locked down at the trust boundary**, never exposed to the Internet.

**Never fix `401` readiness failures by making all of `/-/ready`/`/metrics` public without authentication.** Pick a reliable dedicated probe path or managed client credential mechanism per product/Operator release, and verify probes after rollout.

## 14. Secrets, TLS Lifecycle, and Permission Partitioning

### 14.1. Kubernetes Secrets Are Not Complete Encryption-at-Rest by Themselves

Secret objects in Kubernetes hold base64-encoded data; **base64 is not encryption**. Ensure:
- Least-privilege `get/list/watch secrets` RBAC.
- Encryption at rest for etcd per cluster policy.
- Secret manager/ExternalSecrets/CSI integration where used.
- ServiceAccount tokens with appropriate scopes, audiences, and expiries.
- CI/GitOps logs do not print payloads; never commit TLS private keys or passwords.
- Proper Pod volume mount permissions and protection for backups/snapshots.

Do not put bcrypt hashes, plaintext client passwords, or bearer tokens into wikis/changelogs/public Git thinking they are "already encrypted."

### 14.2. Protecting the Server Requires at Least Three Groups of Secrets

| Secret | Used By | Handling |
| --- | --- | --- |
| TLS server cert/private key | Prometheus or Ingress/Gateway | PKI/cert-manager/Secret; rotate, never log private key |
| Bcrypt hash in `web.yml` | Prometheus web authentication | Secret-managed file; raw password never committed |
| Plaintext client password/mTLS client key | Grafana, promtool, Prometheus self-scrape | Secret file/credential store; separate rotation and scope |
| OAuth2/OIDC client secret/session secret | OAuth2 Proxy | IdP secret manager; never inline publicly |
| Remote-write/scrape bearer token | Prometheus outbound HTTP clients | Different trust boundary; do not reuse Web UI auth |

You may also need CA bundles, JWT signing keys, proxy service certificates, and Alertmanager cluster keys; they have distinct lifecycles and should not be collapsed into "one monitoring secret."

### 14.3. Certificate Renewal Checklist

1. Confirm issuer/CA and SANs for hostnames real clients call.
2. Check expiration dates and alert ahead of expiry per policy.
3. Issue the new cert/key pair and verify they match.
4. Publish via atomic file/Secret update, avoiding mismatched new cert/old key states.
5. Ensure the Pod/container UID/GID can still read the files after mount updates.
6. With cert-manager/Kubernetes projected Secrets, verify app/proxy rollout/reload semantics.
7. Test one client with the valid CA, one with a wrong CA, and the mTLS client cert case.
8. Check response codes, handshake latency, self-scrape, Grafana datasource, and liveness.
9. After rotation, revoke the old cert/key if supported by policy/PKI; keep audit and rollback plans.
10. Do not swap tokens/certs across all components at once without mapping dependencies.

### 14.4. HSTS and Response Headers

Exporter-toolkit web configuration supports `http_server_config.headers` for security headers. Example:

```yaml
http_server_config:
  headers:
    X-Frame-Options: deny
    X-Content-Type-Options: nosniff
    Strict-Transport-Security: max-age=31536000
```

**Enable HSTS only after verifying all required hostnames/subdomains support HTTPS** and checking preload/`includeSubDomains` requirements if applicable. A misconfigured HSTS header can force browsers onto HTTPS for unready domains/subdomains. Headers may be set at the reverse proxy instead of Prometheus, avoiding conflicting/duplicate headers. `Content-Security-Policy` must match UI/script assets of your Prometheus version; do not apply an overly strict CSP that breaks the UI.

### 14.5. Auditing and Limiting Sensitive Data Storage

The proxy can log:
- Timestamp, verified user/service identity.
- Request path/method, response status, latency, source network context.
- Request ID/correlation ID, route/policy decision.
- Aggregated rate-limit/auth failures.

**Do not log**:
- `Authorization` headers, cookies, bearer tokens, OAuth codes.
- TLS client private keys, basic passwords.
- Full query strings if PromQL contains sensitive labels/values; prefer redacting/truncating per policy.
- `/api/v1/query` response bodies or raw labels in unnecessary logs.

Store logs with proper retention/access controls so audit logs do not become another metrics leak vector.

## 15. Availability and DoS Once the API Is Authenticated

### 15.1. Auth Does Not Block Resource-Intensive Queries

Even a validly SSO-logged-in user can trigger:
- Very long `query_range` requests with tiny steps.
- Broad regex matchers joining many series.
- Hundreds of concurrent requests from dashboard refreshes.
- Automation calling `/api/v1/series` with overly broad selectors.

Set:
- Prometheus `--query.timeout`, `--query.max-samples`, and `--query.max-concurrency` per workload/version.
- Web server `--web.max-connections` and request timeouts where appropriate.
- Rate limits/token buckets at the reverse proxy/gateway by authenticated identity/IP.
- Query caching/rulers/recording rules for hot dashboard paths where appropriate.
- Resource limits (CPU/memory) and alerts on query/TSDB health, cardinality, and error rates.

Limits must be **principled**: stopping abuse without breaking critical dashboards/alerting rules during legitimate traffic bursts.

### 15.2. A Timeout Policy Needs Three Sides

1. Client/Grafana timeout.
2. Reverse proxy request/read timeout.
3. Prometheus `--query.timeout` and server timeouts.

If the proxy times out at 10s while Prometheus query timeout is 2m, a valid 30s query yields 504 even while Prometheus continues executing it. Do not "fix" this by raising all timeouts indefinitely. Measure p95/p99 and design recording rules/caching/limits.

### 15.3. Bcrypt Basic Auth Can Bottleneck CPU Under Many Clients

Bcrypt verification is CPU-intensive; exporter-toolkit implements caching, yet you still need rate limiting and brute-force protection at the proxy when serving many users. For thousands of users/requests, an OIDC proxy/mTLS gateway is usually far better suited than simple server Basic Auth.

### 15.4. Dashboard Connections Must Not Disrupt Alert Rules

Query bursts on a single Prometheus instance can impact rule evaluation and scrapes by competing for CPU/memory/TSDB. Design options:
- Separate query-serving replicas or use Thanos/Mimir query frontends for large workloads.
- Limit Grafana query concurrency/refresh rates and avoid expensive regex panels.
- Prioritize the alerting critical path with HA and resource headroom.
- Monitor `prometheus_rule_group_iterations_missed_total`, query duration, and CPU throttling.

**A secure HTTPS/SSO setup that slows Prometheus down or drops alerts fails operational requirements.**

## 16. Safe Rollout: Moving from Open HTTP to HTTPS + Auth

### 16.1. Inventory Consumers Before Enabling Auth

List all consumers:
- Browser UI users and Grafana datasources.
- Prometheus self-scrape, `/federate` federation, and independent monitoring.
- `promtool`/curl/automation/API jobs.
- Alertmanager, exporter targets, `remote_write` clients, and receiving webhooks (distinguish outbound).
- Kubernetes probes, reverse proxy readiness/metrics.
- Operator config-reloader and lifecycle HTTP if enabled.
- Internal services/query frontends calling port 9090 directly.
- Network exposures: Ingress, Services, NodePorts, LBs, Pod access, port-forward RBAC.

Without knowing whether a critical client relies on anonymous HTTP API calls, an abrupt cutover can break dashboards/alerts. Use proxy metrics/logs and service inventories to identify them.

### 16.2. 12-Step Canary Roadmap

1. **Design review:** Lock in trust boundaries, authn/authz/RBAC, data sensitivity, and threat model.
2. **Select pattern:** Direct TLS + Basic Auth/mTLS or OIDC reverse proxy; confirm upstream encryption policy.
3. **Create secrets:** CA, server cert/key, bcrypt hashes, scoped/rotatable machine credentials.
4. **Validate configs:** `promtool check web-config`, proxy config lint/test, Kubernetes manifests/CRD schemas.
5. **Enable in staging:** Separate listener/host or test environment; never expose 9090 publicly.
6. **Test anonymous denied:** UI, PromQL API, metadata, federation, `/metrics` per policy.
7. **Test valid viewer:** Allowed queries succeed, forbidden routes blocked, browser login/redirect works.
8. **Test machine integrations:** Grafana, promtool, self-scrape, monitoring probes, and federation if present.
9. **Test certificate cases:** Trusted/untrusted CA, hostname mismatch, expired cert (test fixture), valid/invalid client mTLS.
10. **Test bypasses:** External Service IP/NodePort/direct Pod routes/port-forward permissions within authorized scope, alternate proxy vhosts, and headers.
11. **Measure impact:** 401/403/5xx, login p95, Grafana query errors, scrape `up`, Prometheus rule health, `remote_write`.
12. **Staged deployment:** Canary, observation window, deliberate rollback readiness, secret rotation runbook, owner/on-call, and audit evidence.

### 16.3. Rollback Must Not Open a Public API

If Grafana suffers widespread 401s after enabling SSO, safe rollback means:
- Restoring a **controlled** route/credential or switching to the previous known-good proxy config.
- Temporarily using an approved access gateway/VPN for investigating operators.
- Restoring the Grafana datasource service identity.
- Keeping admin/lifecycle flags disabled.
- Never changing Service from ClusterIP to public LoadBalancer and never disabling all auth just to "clear 401s."

### 16.4. Identifying Owners

Sample ownership table:

| Item | Responsible Owner |
| --- | --- |
| PKI/cert rotation | Security/Platform |
| OAuth2 Proxy/IdP/roles | Identity/SSO team |
| Ingress/Gateway/NetworkPolicy | Platform/Kubernetes |
| Prometheus web config/flags | Observability |
| Grafana datasource machine identity | Grafana/Observability |
| Secrets at rest/backups | Security/Cloud |
| Auth/TLS/availability alerts | On-call Observability |
| Audit review | Security/Compliance |

Deployments often fail not from bad YAML, but because **nobody owns credential lifecycles** or new users lack an access-provisioning workflow.

## 17. Read-Only Lab: Testing TLS, Authentication, APIs, and Bypass Paths

### 17.1. Environment Preparation

The following steps are **hands-on exercises for learners to run in an authorized staging environment**, not claims of execution during authoring. Required:
- Test Prometheus and an authorized HTTPS URL.
- Organization-approved TLS CA/trust bundle.
- A test user or machine identity with its own secret.
- Reverse proxy/OAuth2 Proxy (if present) with read-only config visibility.
- Test Grafana datasource with staging metrics/alerts read access.
- One **unauthorized** client and one **authorized** client to compare policies.
- Kubernetes cluster only if deploying on Kubernetes; no need to provision a new cluster.

**Do not** attempt network scanning, password guessing, authentication bypassing, or triggering admin APIs on unauthorized systems. Never paste credentials, cookies, TLS private keys, or raw sensitive query results into submissions.

### 17.2. Step 1 — Identify Exact Listener and Mode

```bash
prometheus --version

prometheus --help | grep -E \
  -- '--web.config.file|--web.listen-address|--web.external-url|--web.route-prefix|--web.enable-admin-api|--web.enable-lifecycle'
```

Flags may differ across releases. Record:
- Prometheus binary version.
- Public UI/API hostname, scheme, port, path prefix.
- Private Prometheus listener path (if any) and reverse proxy.
- Applied auth pattern: direct TLS+Basic Auth, mTLS, or proxy SSO.
- Whether admin/lifecycle flags are enabled or disabled.
- Permitted human and machine clients.

### 17.3. Step 2 — Validate Existing `web.yml`

```bash
promtool check web-config /etc/prometheus/web.yml
```

Use the real path provided by your organization; **do not overwrite** files in the lab. This checks web server config schema, not full certificate chain/hostname validity or network exposure. For Nginx/Ingress, run the proxy/controller's own validation and inspect generated configuration.

### 17.4. Step 3 — Check TLS Chain/Hostname/Expiry

```bash
openssl s_client \
  -connect metrics.example.internal:9090 \
  -servername metrics.example.internal \
  -verify_return_error </dev/null
```

If the endpoint uses a private enterprise CA, supply the trust store/CA file per your OpenSSL version; do not interpret a `verify error` from a machine lacking the CA as proof the server cert is wrong. Verify:
- Subject Alternative Names (SAN) include the accessed hostname.
- Certificate validity period.
- Chain to trusted CA.
- Negotiated TLS version and policy.
- Whether client cert is requested.

Never print private keys; inspect only public certificates or handshake metadata.

### 17.5. Step 4 — Verify Anonymous UI/API Access Is Blocked

```bash
curl -sS -o /dev/null -w '%{http_code}\n' \
  --cacert /etc/monitoring/trust/prometheus-ca.crt \
  'https://metrics.example.internal:9090/'

curl -sS -o /dev/null -w '%{http_code}\n' \
  --cacert /etc/monitoring/trust/prometheus-ca.crt \
  'https://metrics.example.internal:9090/api/v1/query?query=up'

curl -sS -o /dev/null -w '%{http_code}\n' \
  --cacert /etc/monitoring/trust/prometheus-ca.crt \
  'https://metrics.example.internal:9090/metrics'
```

Expected by mode:
- Direct Basic Auth: anonymous typically `401`.
- SSO browser route: may `302` to sign-in.
- API route: typically `401`/`403`, **never returning successful query JSON to anonymous callers**.
- If `/metrics` is intentionally allowed only inside a private network, explain the trust boundary rather than treating a public endpoint as "normal."

Adjust paths if the real URL has a path prefix. If the SSL cert is untrusted, the tool fails TLS **before receiving an HTTP status**; do not assume every failure is 401.

### 17.6. Step 5 — Verify Authorized Client

```bash
curl --cacert /etc/monitoring/trust/prometheus-ca.crt \
  --user observer \
  --get 'https://metrics.example.internal:9090/api/v1/query' \
  --data-urlencode 'query=up'
```

`curl --user observer` prompts interactively for the password; keep passwords out of shell history. For SSO APIs/OAuth2 Proxy, use a machine token or client cert issued by the identity team and permitted by policy; this Basic Auth snippet does not apply directly to all OIDC proxies.

Inspect JSON to verify:
- `status: success` per Prometheus query API when valid.
- Metric results do not exceed the client's permitted data scope.
- No redirect loop or HTML login page in the API response.
- Latency meets dashboard/SLO requirements.

### 17.7. Step 6 — Verify Insufficiently Privileged Client Gets 403

Using an authenticated identity **not permitted** to call administrative routes or out-of-scope data:
- Call a **read-only test endpoint** denied by policy (e.g., `/api/v1/status/config` if blocked by policy).
- Expect `403` or the gateway contract's denial code.
- **Do not call** mutating admin APIs, `/-/quit`, or `/-/reload` just to "test roles."

If the gateway currently performs authentication **without authorization policy**, it may still return 200 for valid users; mark that as **NEEDS_FIX** when role separation is required.

### 17.8. Step 7 — Verify UI and API Traverse the Same Protected Boundary

If two separate paths exist:
- Browser `https://metrics-ui.example.internal`, OIDC login with an authorized user.
- Automation `https://metrics-api.example.internal/api/v1/query` with an issued machine identity.

Verify:
- Cookies use `Secure/HttpOnly/SameSite` per policy.
- API does not redirect to HTML login on authentication failure.
- No alternate host/path or URL prefix allows API bypass.
- `X-Forwarded-*`/identity headers are overwritten at the trusted proxy.
- Group-based policies are enforced, not just OIDC login.

### 17.9. Step 8 — Inspect Kubernetes Resources If Deployed via Operator

```bash
kubectl -n monitoring get ingress
kubectl -n monitoring get services -o wide
kubectl -n monitoring get networkpolicy
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get prometheus
kubectl -n monitoring get secrets
```

These are `get` commands and **do not read secret contents**. Never run `kubectl get secrets -o yaml` to paste credentials into logs/lab reports. Check:
- Does Ingress have TLS and proper auth middleware/controller?
- Is any public `NodePort`/`LoadBalancer` Service pointing to Prometheus?
- Do NetworkPolicy `podSelector`/source selectors match real labels?
- Does the Prometheus Pod have web config mounted and proper flags?
- Does an internal Service bypass the SSO route?
- Are `pods/portforward` permissions overly broad?

If Operator is not used, `kubectl get prometheus` will not exist; do not treat that as a security failure on self-managed StatefulSet deployments.

### 17.10. Step 9 — Check Port-Forward RBAC Within Authorized Scope

```bash
kubectl auth can-i create pods/portforward \
  -n monitoring
```

This checks the **current identity's permission** without performing a port-forward. To audit other users'/groups' RBAC, use `--as`/`--as-group` only if granted impersonation permission per policy.

**Important:** Someone permitted to port-forward to Prometheus can reach the Pod via the Kubernetes API without passing through Ingress SSO. Treat this as a privileged operational permission requiring separate monitoring/auditing.

### 17.11. Step 10 — Verify Self-Scrape, Grafana, and Readiness

After enabling TLS/auth:
- `up{job="prometheus-self"}` remains successful in the query engine or independent monitoring.
- Grafana datasource `Save & test` and a simple query succeed.
- `/-/ready` and `/-/healthy` continue serving probes over the designed transport/auth.
- Alertmanager/notification paths are unaffected by missing credentials.
- Operator Prometheus config reload flow still works even though public lifecycle endpoints are denied.
- No sudden spike in 401/403 errors from legitimate machine clients.

The goal is to avoid securing the API by breaking the observability system itself.

### 17.12. Step 11 — Cross-Check Certificate Rotation in Staging

If an authorized test-cert rotation environment is available:
1. Inspect the current **public** certificate fingerprint/expiry.
2. Rotate the test Secret via the approved pipeline (not manual commands in the exercise).
3. Observe Prometheus/proxy picking up the new certificate.
4. Check CA trust, SAN, Grafana, and self-scrape.
5. Block the old certificate per revocation policy.
6. Record the tested rollback.

If no environment is available, record `NOT_RUN`; never fabricate a PASS.

### 17.13. Step 12 — Results Matrix

| Check | Expected | Result to Record |
| --- | --- | --- |
| Anonymous browser UI | 401 or 302 login, per policy | HTTP code, URL |
| Anonymous query API | 401/403, no data returned | HTTP code |
| Valid viewer query | 200 + JSON success | Non-sensitive query result |
| Viewer on forbidden route | 403 per gateway policy | Identity/route |
| Admin/lifecycle API | Disabled in Prometheus + denied at proxy | Config flags, policy |
| Direct backend outside trust boundary | Unreachable/unauthorized | Network test within scope |
| Grafana datasource | Accessible using dedicated service identity | Test query |
| Prometheus self-scrape | `up=1` when target has data | Target health |
| TLS wrong CA/hostname | Handshake fails | Error code, verify kept enabled |
| mTLS missing client certificate | Handshake/auth fails | Only when mTLS is enabled |
| Cert rotation | No prolonged API unavailability | Timestamps, rollback |
| Kubelet probes | Pod avoids 401/restart loops after migration | Pod events |
| SSO IdP down | Fails closed per policy | `NOT_RUN` if no staging |
| Query/rate abuse | Limits meet SLO | Policy test, never flood production |

### 17.14. Lab Worksheet Template

```text
TEST_DATE_UTC:
PROMETHEUS_VERSION:
AUTH_MODEL: DIRECT_TLS_BASIC | DIRECT_MTLS | PROXY_SSO | INTERNAL_ONLY
PROMETHEUS_WEB_FLAGS:
PUBLIC_URL_AND_PATH_PREFIX:
REVERSE_PROXY_VERSION/INGRESS_CLASS:
OIDC_PROXY/IDP (names only, no credentials):
TRUST_BOUNDARIES:
SERVER_CERT_ISSUER/SAN/EXPIRY (public metadata):
VALID_USER_BROWSER_RESULT:
VALID_MACHINE_CLIENT_RESULT:
ANONYMOUS_UI_RESULT:
ANONYMOUS_API_RESULT:
FORBIDDEN_API_RESULT:
DIRECT_BACKEND_ACCESS_RESULT:
GRAFANA_DATASOURCE_RESULT:
PROMETHEUS_SELF_SCRAPE_RESULT:
K8S_PROBE_RESULT:
ADMIN/LIFECYCLE_FLAGS:
MISSING_OR_UNRUN_TESTS:
SECURITY_ISSUES:
MITIGATION/ROLLBACK_OWNER:
VERDICT: PASS | NEEDS_FIX | INSUFFICIENT_DATA
```

**PASS must be based on observed results**, not merely seeing `https` in a URL or an Ingress annotation. Never include real credentials, usernames, or sensitive metric data in public reports.

## 18. Runbook for Troubleshooting TLS/Auth/Proxy Without Exposing the API

### 18.1. 12-Step Framework

1. **Scope:** Is the error browser-only or also API/Grafana? One user/team or all clients?
2. **Record status:** TLS handshake error, 401, 403, 302 loop, 404, 429, 502/503/504?
3. **Locate failure layer:** Client → ingress/LB → auth proxy/IdP → Prometheus listener → query engine.
4. **Check certs:** SAN/CA/expiry/client cert, clock skew, secret mount.
5. **Check identity:** User/group claims, session cookie, service account/machine token.
6. **Check authz:** Proxy allowlist policy, group mapping, route/method restrictions.
7. **Check URLs:** `external-url`, `route-prefix`, ingress rewrites, and browser redirects.
8. **Check network:** Direct Service/NodePort/LB paths, NetworkPolicy, proxy→backend connectivity.
9. **Check web config:** `--web.config.file`, file readability, `promtool check web-config`, startup logs.
10. **Check consumers:** Grafana, Prometheus self-scrape, kubelet probes, automation, reload mechanisms.
11. **Minimal recovery:** Rotate credential/cert, fix policy or upstream route with canary/rollback.
12. **Verify:** Anonymous still denied; valid clients still have access; admin/lifecycle disabled; dashboards/alerts work.

### 18.2. HTTP 401 Unauthorized

**Symptoms:** Grafana or `curl` receives 401; browsers return to the login screen.

**Diagnosis:** Missing/wrong Basic credentials, expired OIDC session/token, proxy `auth_request` rejecting, client sending token with wrong issuer/audience, or `web.yml` rotated user while client still holds old credentials.

**Action:** Identify caller identity, check secret **references** (never print contents), inspect redacted auth proxy logs, clocks, and token expiry. Test with a valid test service credential. Never turn off Basic Auth in production to bring Grafana back.

### 18.3. HTTP 403 Forbidden

**Symptoms:** User passes SSO login but query/route is denied.

**Diagnosis:** Insufficient group/role, gateway policy denies route, wrong namespace/tenant scope, disallowed HTTP method.

**Action:** Compare IdP group claims, matched gateway rule, service account/client identity, and approved access requests. If policy is working as intended, 403 is **expected**, not a Prometheus bug.

### 18.4. HTTP 302 Login Loop / CSRF Cookie Issue

**Symptoms:** Browser finishes login and bounces back to login; Grafana API client receives HTML/302.

**Diagnosis:** Wrong redirect URI/Host/`X-Forwarded-Proto`, cookie domain/path/SameSite/Secure mismatch, clock skew, OAuth2 Proxy session secret rotation, `external-url`, or route prefix mismatch.

**Action:** Inspect redacted browser redirect chain/headers and IdP callback allowlist; API routes must return 401/403 rather than browser redirects. Never disable cookie security flags just to "get login working" before identifying the root cause.

### 18.5. TLS Verify / Hostname Mismatch

**Symptoms:** `x509: certificate signed by unknown authority`, hostname SAN mismatch, or expired cert.

**Diagnosis:** Missing CA trust bundle, server sending incomplete chain, client calling host/IP absent from SAN, desynchronized cert-manager rotation, wrong `server_name`.

**Action:** Inspect public cert/CA/SAN, DNS, and Secret mounts; fix trust/certificates rather than enabling `insecure_skip_verify` or `curl -k` as a permanent workaround.

### 18.6. mTLS Client Certificate Rejected

**Symptoms:** TLS handshake alert `bad certificate`/`certificate required` or connection reset when client lacks a cert.

**Diagnosis:** `client_auth_type=RequireAndVerifyClientCert`, wrong client CA, expired client cert, SAN/client identity policy mismatch.

**Action:** Rotate/issue the right client cert, check client CA/permissions/PKI policy. Never temporarily remove `RequireAndVerifyClientCert` from production just to admit an invalid client.

### 18.7. HTTP 404 or Broken Static Assets Behind Reverse Proxy

**Symptoms:** Base UI page renders, yet JS/CSS/`/api/v1/query` return 404.

**Diagnosis:** `--web.external-url`, `--web.route-prefix`, and proxy strip/keep prefix are misaligned; Ingress rewrite rules are wrong.

**Action:** Trace request paths and upstream URIs in staging; align base URL and route prefix; confirm auth policies still cover all variants/prefixes. Avoid creating unprotected alternate locations to fix 404s.

### 18.8. HTTP 502/503/504

**Symptoms:** Proxy reports 502/504, OAuth2 Proxy 503, Prometheus API timeout.

**Diagnosis:** IdP/auth service down, proxy-to-backend network unreachable, Prometheus NotReady/WAL replay, upstream TLS error, overly slow query.

**Action:** Triage proxy/auth/backend error logs, check readiness/CPU/TSDB/WAL, query timeouts, and networking. Never enable **fail-open authentication** when the IdP is down just to reduce 503s; if break-glass is needed, use an approved access gateway/procedure.

### 18.9. Pod CrashLoop After Enabling Basic Auth/TLS

**Symptoms:** Prometheus fails to start; kubelet liveness/reload fails.

**Diagnosis:** Invalid `web.yml` syntax/paths, certificate/key mismatch, unreadable Secret permissions, HTTP probe hitting HTTPS, or 401 due to missing client credentials.

**Action:** Run `promtool check web-config`, check Pod/Operator logs, Secret projection/permissions, and rendered Pod probes; fix transport/auth or roll back web config securely, never deleting WAL or TSDB.

### 18.10. Prometheus Self-Scrape `up=0` After HTTPS

**Symptoms:** All other targets healthy, `job="prometheus-self"` down, logs show `401`/`x509`.

**Diagnosis:** `scrape_configs` still uses plain HTTP instead of `scheme: https`, lacks `basic_auth` client `password_file`/CA, or SAN differs from hostname.

**Action:** Fix client scrape config and secrets while keeping the web server protected; never make `/metrics` public as an easy way out.

### 18.11. SSO Protects UI While API Remains Public

**Symptoms:** Anonymous UI redirects to login, yet a direct Pod/NodePort/LoadBalancer URL returns query JSON.

**Diagnosis:** **Critical bypass**—the proxy is not the sole entry path.

**Action:** Immediately isolate network/Service/Ingress/NodePort exposures, audit Kubernetes port-forward RBAC and routes; audit access logs and rotate credentials if exposure occurred. Never wait for a data breach to fix it.

### 18.12. Valid Queries Causing Overload

**Symptoms:** Valid authenticated user runs huge `query_range`, HTTP 504s, high CPU, missed rule evaluations.

**Diagnosis:** Auth works, but quotas/timeouts/query limits or optimized recording rules are missing.

**Action:** Apply per-client rate limits and Prometheus query/`max-samples`/concurrency limits, review dashboard selectors, and scale capacity per benchmarks. Do not shut down the whole API because of one expensive expression.

### 18.13. Incident Ticket Template

```text
INCIDENT_UTC:
ENVIRONMENT:
PROMETHEUS_VERSION:
PUBLIC_URL / REQUEST_PATH (redacted):
CLIENT_TYPE: browser | Grafana | automation | probe
TLS_HANDSHAKE_RESULT / SERVER_SAN / CA:
HTTP_STATUS_AND_REDIRECT_CHAIN:
AUTH_MODEL / IDP / GATEWAY_VERSION:
IDENTITY_TYPE (no token):
MATCHED_AUTHZ_POLICY:
DIRECT_BACKEND_BYPASS_CHECK:
PROMETHEUS_WEB_FLAGS:
PROMETHEUS_SELF_SCRAPE / HEALTH:
GRAFANA_QUERY_RESULT:
K8S_INGRESS / SERVICE / NETWORKPOLICY:
CLIENT_OR_PROXY_LOG_EXCERPT (redacted):
SUSPECTED_ROOT_CAUSE:
RISK_LEVEL:
AUTHORIZED_FIX_AND_ROLLBACK:
POST_FIX_ANONYMOUS_DENY:
POST_FIX_VALID_CLIENT_ACCESS:
OWNER_AND_FOLLOW_UP:
```

## 19. Scenario Exercises with Answers

All scenarios below are **hypothetical** for learning architectural choices, not production data or executed test results.

### Exercise 1 — HTTPS Without Login

Prometheus exposes `https://metrics.example.internal` with a valid certificate. Any employee on the VPN can call `/api/v1/query`. Has TLS satisfied authentication?

**Answer:** No. TLS server authentication and encryption do not prove a client is authorized to access the endpoint. You need Basic Auth, mTLS, or SSO/gateway, plus network isolation and policy-based authorization.

### Exercise 2 — Basic Auth Over Plaintext HTTP

A system enables only `basic_auth_users` on `http://prometheus:9090` over a shared network.

**Answer:** Insufficient. Basic credentials travel Base64-encoded and can be intercepted in plaintext. Enable TLS/mTLS or a trusted encrypted private tunnel, not just longer passwords.

### Exercise 3 — Password Written Directly in `web.yml`

`basic_auth_users: {operator: "SuperSecret123"}`. Is this valid?

**Answer:** No. Prometheus web config requires a bcrypt hash, not plaintext. Generate a compatible hash via `htpasswd` and manage `web.yml` in a Secret with minimal permissions; never commit plaintext.

### Exercise 4 — Is a Bcrypt Hash RBAC?

Two accounts `viewer` and `operator` exist in `basic_auth_users`. Is `viewer` automatically restricted to read-only API calls?

**Answer:** No. Built-in Basic Auth grants valid users equal web/API access. RBAC must be enforced at a proxy/gateway or through data isolation architecture, not by username.

### Exercise 5 — Locking Down Only `/graph`

Nginx requires SSO for `/graph`, while `/api/v1/labels` and `/api/v1/query` are forwarded anonymously.

**Answer:** Vulnerability. Read APIs still expose metadata/samples even though the UI is locked. Enforce authentication/authorization on every applicable path, prefer allowlists, and test direct bypasses.

### Exercise 6 — Grafana Login Works, Prometheus API Is Public

Users access Grafana via SSO, while `http://prometheus-public:9090/api/v1/query` requires no auth.

**Answer:** Grafana SSO does not protect Prometheus directly. Restrict network/Service/NodePort exposure and secure the listener with TLS/auth or a private proxy; verify no bypass paths remain.

### Exercise 7 — TLS at Ingress

Ingress has `tls.secretName`, client→Ingress is HTTPS, and the backend Pod remains HTTP. Can this be called "end-to-end mTLS"?

**Answer:** No. That is typically TLS termination at Ingress. Encrypting/authenticating the Ingress→Pod hop requires backend TLS/mTLS or an appropriate service mesh policy.

### Exercise 8 — Cert DNS SAN Differs from IP

A client calls `https://10.1.2.3:9090`, while the certificate only has SAN `metrics.example.internal`, causing TLS to fail. Should `insecure_skip_verify: true` be used?

**Answer:** No. Use the hostname present in the cert or issue a cert with the right SAN, configuring CA/`server_name` safely. Never disable verification to mask DNS/cert mismatches.

### Exercise 9 — mTLS Missing Client Cert

The server sets `client_auth_type: RequireAndVerifyClientCert`, while Grafana lacks `cert_file/key_file`. Connections fail during the TLS handshake.

**Answer:** Expected under mTLS policy. Issue a machine certificate for Grafana or route via an authenticated gateway; never turn off client cert verification in production.

### Exercise 10 — `web.yml` Is Not `prometheus.yml`

A team puts `tls_server_config` in `prometheus.yml` and wonders why the Web UI remains HTTP.

**Answer:** Wrong file. The HTTPS web listener uses `--web.config.file` pointing to `web.yml`. `prometheus.yml` is for scraping/rules/`remote_write`. Validate with `promtool check web-config`.

### Exercise 11 — Self-Scrape Breaks After Enabling TLS

Previously `scrape_configs` called `http://localhost:9090/metrics`; after enabling TLS/Basic Auth, `up{job="prometheus-self"}=0`.

**Answer:** Update the client job with `scheme: https`, CA/SAN, `basic_auth.username`, and `password_file` (or matching mTLS). Never make `/metrics` public to fix self-scraping.

### Exercise 12 — Liveness 401

The Prometheus Pod enters CrashLoop because kubelet's HTTP `/-/ready` probe returns 401 after enabling web Basic Auth.

**Answer:** Probe transport/auth mismatches the design. Inspect Operator/Pod-rendered probes and define a trusted probe channel or appropriate credentials; never disable all auth or delete TSDB/WAL.

### Exercise 13 — OIDC Login Without Group Separation

OAuth2 Proxy lets every IdP user access `/api/v1/status/config`. Has enterprise RBAC been achieved?

**Answer:** Not yet. Authentication only verifies a valid user; authorization must check groups/scopes and route permissions at the gateway. Define clear read-only/machine/admin policies.

### Exercise 14 — API Returns HTML Login

`promtool` calls `/api/v1/query` and gets a 302 to the OIDC page. Why is this unsuitable?

**Answer:** Machine clients expect 401/403 or a JSON API response, not an HTML login redirect. Separate API routes from browser routes and authenticate automation with machine credentials.

### Exercise 15 — User Spoofs Identity Header

A client sends `X-Forwarded-User: admin` through a proxy; the proxy forwards it verbatim and the backend trusts it.

**Answer:** Spoofing risk. The gateway must strip/overwrite identity headers, accept them only from trusted proxies, and enforce authz in the policy engine rather than trusting client-supplied headers.

### Exercise 16 — Auth on Ingress, Public Service Remains

An old `LoadBalancer` points directly to the Prometheus Pod on `9090`, bypassing Ingress SSO.

**Answer:** Remove or restrict direct paths via cloud firewalls/Services/NetworkPolicies and protect the listener. SSO on a single path is not enough; inventory all exposures.

### Exercise 17 — User Has `pods/portforward`

With Kubernetes `create pods/portforward` permission, a user connects to Prometheus without logging into SSO.

**Answer:** Port-forward is privileged access via the Kubernetes API that bypasses Ingress SSO. Audit RBAC/impersonation/audit logs; never assume NetworkPolicy/Ingress protects every path.

### Exercise 18 — Proxy Protects Reads While HTTP Admin API Is Enabled

`--web.enable-admin-api` and `--web.enable-lifecycle` were turned on for debugging convenience; an authenticated viewer can reach mutating routes.

**Answer:** Keep these flags disabled by default unless genuinely required. If needed, isolate admin permissions, deny public routes at the gateway, and test method-specific controls rather than only hiding UI buttons.

### Exercise 19 — Reverse Proxy Has SSO and `rate_limit`, Yet Queries Still Overload

An authorized user runs a very wide `query_range`, slowing down Prometheus.

**Answer:** Auth does not replace resource governance. Apply query timeout/`max-samples`/`max-concurrency`, rate quotas, PromQL/recording-rule optimization, and monitoring. Never raise all timeouts indefinitely.

### Exercise 20 — 404 Under `/prometheus/`

`/prometheus/` opens, yet `/prometheus/api/v1/query` returns 404.

**Answer:** Check `--web.external-url`/`--web.route-prefix` and proxy strip/keep path rewrites, plus Nginx auth locations. Never open an unprotected `/api/` route as a workaround.

### Exercise 21 — Certificate Rotation

After cert-manager rotates a cert, Prometheus returns TLS handshake errors; `tls.crt` is new while `tls.key` is old.

**Answer:** Cert/key pair mismatch or non-atomic Secret projection update. Check cert/key metadata, projected mount/permissions, and versioned rollouts; never disable TLS to fix it.

### Exercise 22 — Is a Base64-Encoded Secret Secure Enough?

A team commits a Kubernetes Secret YAML containing a base64-encoded password to public Git thinking it is encrypted.

**Answer:** No. Base64 decodes trivially; use a secret manager/encryption at rest/RBAC, avoid committing plaintext or encoded secrets, and rotate immediately if leaked.

### Exercise 23 — Admin via an SSO-Only Path

A valid SSO viewer attempts to call the series-deletion API while the admin API is enabled on the server. Should you expect Prometheus to check the viewer role?

**Answer:** No. Basic/OIDC proxy identification does not translate into native Prometheus RBAC. Disable the admin API unless required, enforce authorization at the gateway, and block bypass paths.

### Exercise 24 — A Metric Source Disappears After Hardening

`/metrics` begins requiring Basic Auth, while an exporter/federation client still uses anonymous HTTP, causing data gaps.

**Answer:** Inventory clients before cutover. Update clients with proper TLS trust and Basic Auth/mTLS machine credentials; keep upstream access restricted and verify alerting/scrape health in canary.

### Exercise 25 — 401 or 403?

A user omits credentials vs. an authenticated user is forbidden from viewing a route. What should be expected?

**Answer:** Usually 401 for unauthenticated, 403 for authenticated but unauthorized. Browser SSO proxies may return 302 to login; verify per-route/IdP contracts without forcing all client types into one response.

### Exercise 26 — "PASS" Without Checking Bypasses

Staging confirmed anonymous UI 302 login and viewer query 200, but NodePort/LB/direct Pod access was never checked and `--web.enable-admin-api` is unknown.

**Answer:** Not PASS. Record `INSUFFICIENT_DATA`, inventory exposures and flags, and run authorized negative tests. Securing one URL does not prove the entire API is safe.

## 20. Acceptance Checklist for TLS, Authentication, and Reverse Proxy

### 20.1. Authentication and Identity

- [ ] UI, API, federation, metrics, lifecycle, and admin endpoints within the protection scope are identified.
- [ ] Anonymous callers cannot read PromQL/metadata beyond approved policy.
- [ ] TLS certificate SAN/CA/expiry are valid; clients do not require `insecure_skip_verify`.
- [ ] `--web.config.file` points to the right server TLS/Basic Auth file; `promtool check web-config` passes.
- [ ] `basic_auth_users` stores **bcrypt hashes**, with no plaintext passwords.
- [ ] Basic Auth **is not treated as RBAC**; all authenticated users may share full web/API access.
- [ ] If using mTLS, `RequireAndVerifyClientCert` and client CA/identity policies actively enforce access.
- [ ] With SSO, OIDC authentication pairs with **group/scope authorization** at the gateway, not login success alone.
- [ ] Browser logins redirect properly; machine APIs receive 401/403 instead of HTML login pages.
- [ ] `X-Forwarded-*`/identity headers are overwritten/validated at trusted proxies.
- [ ] Cookies/redirects/CSRF/MFA/session secrets comply with security policy.

### 20.2. Network, API, and Consumer Paths

- [ ] HTTPS termination is verified for both client→proxy and proxy→backend per policy.
- [ ] No alternate Service/NodePort/LoadBalancer/PodIP paths bypass SSO.
- [ ] Kubernetes NetworkPolicy selectors/CNI enforcement are tested with allow/deny checks.
- [ ] `pods/portforward` permissions are audited; Kubernetes RBAC is not confused with Ingress auth.
- [ ] `--web.external-url` and `--web.route-prefix` align with reverse proxy rewrites with no unprotected subpaths.
- [ ] `--web.enable-admin-api` and `--web.enable-lifecycle` are **disabled** when not needed.
- [ ] Remote write/OTLP receivers are not enabled or exposed publicly without reason.
- [ ] Grafana datasource, self-scrape, federation, promtool, and automation have dedicated machine credentials.
- [ ] Readiness/liveness/startup probes do not fail due to HTTP↔HTTPS/401 after migration.
- [ ] TLS/SSO does not degrade rule evaluation, scrape health, or Alertmanager delivery.
- [ ] Query limits/rate limits/timeouts are benchmarked to prevent authenticated DoS.

### 20.3. Secure Operations

- [ ] Private keys, bcrypt hashes, client plaintext passwords, and OIDC secrets have owners and rotation policies.
- [ ] Kubernetes Secrets are not treated as encryption merely for using Base64.
- [ ] Alerts exist for certificate expiry, 401/403/5xx spikes, Grafana errors, and proxy/IdP health.
- [ ] Audit logs redact Authorization, Cookies, tokens, raw sensitive query strings, and PII.
- [ ] Staging canary, negative tests, network-bypass tests, rollback, and owners are in place.
- [ ] Public APIs are never opened to fix 401s, nor TLS verification disabled to fix SAN mismatches.
- [ ] Secrets/keys or sensitive API results are never published in tickets/lab reports.
- [ ] Unauthorized or unexecuted tests are recorded as **NOT_RUN / INSUFFICIENT_DATA**, never marked PASS.
- [ ] Final verdict **PASS / NEEDS_FIX / INSUFFICIENT_DATA** includes version, route matrix, identity, and proper evidence.

## 21. Official Reference Documentation

The following sources describe schemas, flags, and security boundaries for the **deployed version**. Prometheus/exporter-toolkit documentation still warns that web TLS/Basic Auth details can change across releases; verify `prometheus --version` and matching documentation.

- [Prometheus — HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/): `--web.config.file`, `tls_server_config`, `basic_auth_users`, mTLS, and web headers.
- [Prometheus — Securing API and UI using Basic Auth](https://prometheus.io/docs/guides/basic-auth/): generating bcrypt hashes with htpasswd, requiring HTTP 401 when unauthenticated.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): trust boundaries, TLS, Basic Auth, admin/lifecycle APIs, and read-access risks.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--web.listen-address`, `external-url`, `route-prefix`, admin/lifecycle, query, and web limits.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): `/-/healthy`, `/-/ready`, `/-/reload`, and `/-/quit`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range queries, targets, labels, series, and status endpoints.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check web-config`, `check healthy`, and `check ready`.
- [Prometheus — promtool HTTP client configuration](https://prometheus.io/docs/prometheus/latest/configuration/promtool/): `--http.config.file`, Basic Auth, OAuth2, and TLS client settings.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs` outbound Basic Auth/TLS, `remote_write`, and outbound HTTP client semantics.
- [Exporter Toolkit — Web configuration](https://github.com/prometheus/exporter-toolkit/blob/master/docs/web-configuration.md): web YAML schema, bcrypt, certificate reload behavior, and Basic Auth cost caveats.
- [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/): TLS termination, Secrets, and backend routing.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): CNI enforcement, selectors, ingress/egress allowlists.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): base64 encoding, RBAC, and secret protection.
- [Kubernetes — Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): transport and readiness/liveness/startup implications.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): `PrometheusWebSpec`, TLS web configuration, and versioned CRD capabilities.
- [OAuth2 Proxy — Nginx integration](https://oauth2-proxy.github.io/oauth2-proxy/configuration/integrations/nginx/): `auth_request`, login redirects, API 401/403 patterns, and cookies; consult versioned docs.
- [OAuth2 Proxy — Configuration](https://oauth2-proxy.github.io/oauth2-proxy/configuration/overview/): `--reverse-proxy`, `--trusted-proxy-ip`, session cookies, OIDC settings, and auth headers.
