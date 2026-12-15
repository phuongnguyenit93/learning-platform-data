# Deploying Behind a Reverse Proxy with TLS and Monitoring

This hands-on lab deploys Keycloak behind Nginx, terminates TLS at the reverse proxy, connects PostgreSQL, and scrapes metrics with Prometheus. You will verify the public hostname, forwarded-header trust boundaries, administrative paths, and operational signals when a component fails.

The goal is a working HTTPS login path with a consistent issuer and an observability stack capable of distinguishing proxy failures, Keycloak failures, database failures, and authentication failures. Examples are independent of Java and Spring Security.

## 1. Lab Architecture and Boundaries

```mermaid
flowchart LR
    U[Browser] -->|HTTPS 443| N[Nginx]
    N -->|Internal HTTP 8080| K[Keycloak]
    K -->|Internal DB connection| D[PostgreSQL]
    P[Prometheus] -->|Internal HTTP 9000 /metrics| K
    T[Internal diagnostic tool] -->|9000 /health/ready| K
```

Conventions:

| Component | Address or Role |
|---|---|
| Login hostname | `sso.lab.example` |
| Public URL | `https://sso.lab.example` |
| Test realm | `ops-lab` |
| Keycloak HTTP | Container network only, port 8080 |
| Management interface | Monitoring network only, port 9000 |
| Prometheus UI | `http://127.0.0.1:9090` on lab machine |
| Database | No ports published to host |

This is a single-node lab on a personal machine. It provides neither high availability nor a replacement for production backup, key management, or operational design. TLS protects only the segment from browser to Nginx; the proxy-to-Keycloak hop uses HTTP inside the lab network. If an internal network fails trust requirements, design TLS for that hop too rather than calling this end-to-end encryption.

## 2. What Must Stay Consistent

### 2.1. Hostname and Issuer

Keycloak must know the exact URL used by users and applications. In this lab, the realm issuer is:

```text
https://sso.lab.example/realms/ops-lab
```

It must never turn into `http://keycloak:8080/...`, switch to `localhost`, or depend on an arbitrary `Host` header from callers. Applications enforce exact issuer matching, so unplanned hostname drift can cause all tokens to be rejected.

### 2.2. Forwarded Headers Have a Trust Boundary

The proxy must inform Keycloak that the user arrived over HTTPS even though the backend receives HTTP. Yet headers like `X-Forwarded-Proto` and `X-Forwarded-For` can also be forged by callers.

The lab applies three layers of control:

1. Nginx overwrites relevant forwarded headers from its own configuration.
2. Keycloak trusts forwarded headers strictly from the designated proxy IP address.
3. Neither Keycloak's HTTP port nor its management port is published to the host.

Do not use `$proxy_add_x_forwarded_for` blindly in a single-proxy setup if untrusted upstream chains are unhandled. Here, Nginx replaces the value with the source address it directly observes.

### 2.3. Management Interface Is Not the Admin Console

Admin Console and Admin REST API belong to Keycloak's administrative application path. The management interface serves operational endpoints like health and metrics per version configuration. Never assume opening port 9000 creates a secure admin login path.

Never publish management endpoints to the Internet. Health and metrics payloads can expose internal state, architecture, and operational activity.

## 3. Preparing Versions, Domain Name, and Directory Structure

You need Docker with Compose, OpenSSL, a browser, and HTTP tooling. Pin specific version tags for every image, verify Keycloak-PostgreSQL compatibility, and record all used versions.

The sample config below assumes your Keycloak version supports:

- Full URL hostname configuration.
- `proxy-headers` and `proxy-trusted-addresses` restrictions.
- Health and metrics on management interface port 9000.
- Matching bootstrap admin environment variables.

If your selected version uses different options, consult documentation for that exact release before running. Never work around an unrecognized flag by dropping trust boundaries or guessing legacy proxy variables.

Project structure:

```text
keycloak-proxy-lab/
  compose.yml
  .env
  proxy/
    nginx.conf
  tls/
    lab-ca.crt
    lab-ca.key
    sso.crt
    sso.key
    sso.csr
    sso.ext
  monitoring/
    prometheus.yml
    alerts.yml
```

Never commit `.env` or private keys to source repositories. When saving example configs, store only variable names and placeholders.

On the lab machine, resolve `sso.lab.example` to `127.0.0.1`, e.g., via the OS hosts file. Add only lab-scoped entries; never alter production DNS or hosts configs.

The Docker subnet in the example is `172.30.101.0/24`. Verify it does not collide with VPNs, corporate networks, or existing Docker networks. If changing the subnet, update the proxy IP and trusted addresses configuration synchronously.

## 4. Generating the Lab CA and Test Certificate

This lab uses a short-lived private lab CA. In real environments, use an organization-managed certificate issuance and renewal service.

Create the `tls` directory, then run OpenSSL. The single-line commands below run in environments with compatible OpenSSL.

Create the CA; the command prompts for a passphrase protecting the CA private key:

```text
openssl req -x509 -newkey rsa:3072 -sha256 -days 14 -keyout tls/lab-ca.key -out tls/lab-ca.crt -subj "/CN=Keycloak Lab CA" -addext "basicConstraints=critical,CA:TRUE,pathlen:0" -addext "keyUsage=critical,keyCertSign,cRLSign"
```

Create the private key and CSR for the proxy:

```text
openssl req -new -newkey rsa:3072 -nodes -keyout tls/sso.key -out tls/sso.csr -subj "/CN=sso.lab.example"
```

Create `tls/sso.ext`:

```ini
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:sso.lab.example
```

Sign the certificate:

```text
openssl x509 -req -in tls/sso.csr -CA tls/lab-ca.crt -CAkey tls/lab-ca.key -CAcreateserial -days 7 -sha256 -extfile tls/sso.ext -out tls/sso.crt
```

Only the proxy may read `sso.key`. Never mount the CA private key into any container. Set appropriate file permissions or ACLs on the lab host; read-only bind mounts prevent container writes but do not replace host access controls.

For browsers to validate HTTPS without bypassing warnings, import the lab CA into an appropriate trust store per lab machine policy. Document adding and removing the CA when finished. With curl, the lab uses `--cacert` rather than skipping certificate verification.

## 5. Configuring Nginx

Create `proxy/nginx.conf`:

```nginx
events {}

http {
    server_tokens off;

    # Never log query strings in access logs: callbacks may contain codes.
    log_format lab '$remote_addr [$time_local] '
                   '"$request_method $uri $server_protocol" '
                   '$status $body_bytes_sent $request_time';
    access_log /var/log/nginx/access.log lab;
    error_log /var/log/nginx/error.log warn;

    upstream keycloak_backend {
        server keycloak:8080;
        keepalive 16;
    }

    server {
        listen 80 default_server;
        server_name _;
        return 444;
    }

    server {
        listen 80;
        server_name sso.lab.example;
        return 308 https://sso.lab.example$request_uri;
    }

    server {
        listen 443 ssl default_server;
        server_name _;
        ssl_reject_handshake on;
    }

    server {
        listen 443 ssl;
        server_name sso.lab.example;

        ssl_certificate /etc/nginx/tls/sso.crt;
        ssl_certificate_key /etc/nginx/tls/sso.key;
        ssl_protocols TLSv1.2 TLSv1.3;

        # Short max-age for lab; do not enable preload/includeSubDomains automatically.
        add_header Strict-Transport-Security "max-age=300" always;

        location = /metrics {
            return 404;
        }
        location ^~ /health {
            return 404;
        }

        location / {
            proxy_pass http://keycloak_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host sso.lab.example;
            proxy_set_header X-Forwarded-Host sso.lab.example;
            proxy_set_header X-Forwarded-Proto https;
            proxy_set_header X-Forwarded-Port 443;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Real-IP $remote_addr;

            # Lab uses xforwarded only, not prefix or Forwarded.
            proxy_set_header Forwarded "";
            proxy_set_header X-Forwarded-Prefix "";

            proxy_connect_timeout 5s;
            proxy_read_timeout 60s;
        }
    }
}
```

This example assumes Nginx supports `ssl_reject_handshake`. Pinning a fixed hostname prevents redirects to arbitrary `Host` headers. If placing an additional load balancer in front of Nginx later, redesign trusted IP sources and proxy chains rather than blindly trusting a header any client can spoof.

The log format strips query strings from access logs, yet error logs and other observability layers can still capture URLs or sensitive details on failure. Apply filtering, access controls, retention limits, and content checks before sharing.

Nginx in this example resolves upstream names when loading config. If the Keycloak container is recreated with a new IP, reload the proxy or implement a tested dynamic resolution strategy. Never confuse stale upstream DNS errors with Keycloak issuer hostname misconfiguration.

## 6. Configuring Compose

Create `.env`, replacing all placeholders before running:

```dotenv
KEYCLOAK_VERSION=SPECIFIC_TESTED_TAG
POSTGRES_VERSION=COMPATIBLE_SPECIFIC_TAG
NGINX_VERSION=SPECIFIC_TESTED_TAG
PROMETHEUS_VERSION=SPECIFIC_TESTED_TAG
CURL_VERSION=SPECIFIC_TESTED_TAG
KEYCLOAK_DB_PASSWORD=RANDOM_DB_PASSWORD
KEYCLOAK_BOOTSTRAP_PASSWORD=RANDOM_LAB_ADMIN_PASSWORD
```

Create `compose.yml`:

```yaml
services:
  database:
    image: postgres:${POSTGRES_VERSION:?must_set_version}
    environment:
      POSTGRES_DB: keycloak
      POSTGRES_USER: keycloak
      POSTGRES_PASSWORD: ${KEYCLOAK_DB_PASSWORD:?must_set_db_password}
      PGDATA: /var/lib/postgresql/lab-data
    volumes:
      - database-data:/var/lib/postgresql
    networks:
      - data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$${POSTGRES_USER}\" -d \"$${POSTGRES_DB}\""]
      interval: 5s
      timeout: 3s
      retries: 20

  keycloak:
    image: quay.io/keycloak/keycloak:${KEYCLOAK_VERSION:?must_set_version}
    command: ["start"]
    environment:
      KC_DB: postgres
      KC_DB_URL: jdbc:postgresql://database:5432/keycloak
      KC_DB_USERNAME: keycloak
      KC_DB_PASSWORD: ${KEYCLOAK_DB_PASSWORD:?must_set_db_password}
      KC_BOOTSTRAP_ADMIN_USERNAME: lab-admin
      KC_BOOTSTRAP_ADMIN_PASSWORD: ${KEYCLOAK_BOOTSTRAP_PASSWORD:?must_set_admin_password}
      KC_HOSTNAME: https://sso.lab.example
      KC_HTTP_ENABLED: "true"
      KC_PROXY_HEADERS: xforwarded
      KC_PROXY_TRUSTED_ADDRESSES: 172.30.101.10
      KC_HEALTH_ENABLED: "true"
      KC_METRICS_ENABLED: "true"
    depends_on:
      database:
        condition: service_healthy
    networks:
      - app
      - data
      - monitoring

  proxy:
    image: nginx:${NGINX_VERSION:?must_set_version}
    ports:
      - "127.0.0.1:80:80"
      - "127.0.0.1:443:443"
    volumes:
      - ./proxy/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./tls/sso.crt:/etc/nginx/tls/sso.crt:ro
      - ./tls/sso.key:/etc/nginx/tls/sso.key:ro
    depends_on:
      - keycloak
    networks:
      edge:
      app:
        ipv4_address: 172.30.101.10

  prometheus:
    image: prom/prometheus:${PROMETHEUS_VERSION:?must_set_version}
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./monitoring/alerts.yml:/etc/prometheus/alerts.yml:ro
      - prometheus-data:/prometheus
    networks:
      - monitoring

  diagnostic:
    image: curlimages/curl:${CURL_VERSION:?must_set_version}
    profiles: ["tools"]
    entrypoint: ["curl"]
    networks:
      - monitoring

networks:
  edge:
  app:
    internal: true
    ipam:
      config:
        - subnet: 172.30.101.0/24
  data:
    internal: true
  monitoring:
    internal: true

volumes:
  database-data:
  prometheus-data:
```

`PGDATA` is set explicitly so it does not depend on default paths across major PostgreSQL image releases. Still verify volume permissions and initialization behavior for your selected image before storing valuable data.

Keycloak uses `start` without `--optimized` in this lab. Certain settings like health or metrics have build-time requirements in distributed builds; when building an optimized production image, bake them into the build step and re-verify. Never assume adding runtime variables alters options baked at image build time.

Compose networks provide basic connectivity boundaries, not per-port firewalls. Containers sharing a network with Keycloak can reach listening ports unless restricted further. `proxy-trusted-addresses` constrains trusted header sources, whereas restricting port-level access in production requires network policies or firewalls.

Never run `docker compose config` and share raw output, as environment variables may interpolate into secrets. Redact sensitive information before collecting evidence.

## 7. Configuring Prometheus and Alerts

Create `monitoring/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/alerts.yml

scrape_configs:
  - job_name: keycloak
    metrics_path: /metrics
    scrape_timeout: 5s
    static_configs:
      - targets:
          - keycloak:9000
```

Create `monitoring/alerts.yml`:

```yaml
groups:
  - name: keycloak-lab
    rules:
      - alert: KeycloakMetricsTargetDown
        expr: up{job="keycloak"} == 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus cannot scrape Keycloak"
          description: "Check process, DNS, network, and management endpoint."
```

This alert means the metrics endpoint could not be scraped; it does not prove Keycloak has stopped. Nor does `up = 1` prove logins are working.

In the lab, inspect alert state inside Prometheus. This config connects neither Alertmanager nor receivers, so firing alerts do not send emails or chat messages automatically.

## 8. Starting Up and Verifying HTTPS

From the project directory:

```powershell
docker compose up -d
docker compose ps
```

On first startup, the database and Keycloak require initialization time. Distinguish a brief `502` while the upstream initializes from a persistent misconfiguration.

Validate Nginx syntax:

```powershell
docker compose exec proxy nginx -t
```

After editing and validating config, reload:

```powershell
docker compose exec proxy nginx -s reload
```

Verify the certificate against the lab CA:

```powershell
curl.exe --cacert .\tls\lab-ca.crt -I https://sso.lab.example/
```

Open `https://sso.lab.example` in a browser trusting the CA. Sign in to the Admin Console with the bootstrap account, create realm `ops-lab`, and create a test user. Bootstrap variables are not a password-reset mechanism for a database that already contains an administrator.

Create a test application client with Authorization Code + PKCE, exact redirect URI, and web origin. Execute login, code exchange, representative API call, and logout over the configured HTTPS hostname. Do not treat opening the homepage as proof the OIDC flow completed.

## 9. Verifying Discovery, Redirects, and Forwarded Headers

### 9.1. Discovery

```powershell
curl.exe --cacert .\tls\lab-ca.crt https://sso.lab.example/realms/ops-lab/.well-known/openid-configuration
```

Confirm `issuer` and all protocol endpoints use the expected hostname and scheme. Neither container names nor backend ports may leak into URLs consumed by applications.

### 9.2. Testing Spoofed Headers

```powershell
curl.exe --cacert .\tls\lab-ca.crt -H "X-Forwarded-Proto: http" -H "X-Forwarded-Host: attacker.example" -H "X-Forwarded-For: 203.0.113.77" https://sso.lab.example/realms/ops-lab/.well-known/openid-configuration
```

The output must still report issuer `https://sso.lab.example/realms/ops-lab`. With a lab login flow emitting appropriate events, inspect the recorded source IP to prove spoofed values are never accepted as trusted client IPs.

In desktop Docker environments, the source address seen by Nginx may be a NAT or gateway address rather than the literal browser IP. What matters is verifying caller-supplied headers cannot alter trusted sources, and that real architectures accurately propagate IPs from trusted proxies.

### 9.3. Paths That Must Not Be Exposed Publicly

```powershell
curl.exe --cacert .\tls\lab-ca.crt -i https://sso.lab.example/metrics
curl.exe --cacert .\tls\lab-ca.crt -i https://sso.lab.example/health/ready
```

Expected proxy response is `404`. Confirm further that Compose does not publish ports 8080, 9000, or database ports. This does not replace firewall testing from a separate host when deploying to shared infrastructure.

The lab binds host ports to `127.0.0.1`, keeping the Admin Console local. When deploying for remote users, design dedicated `/admin` access controls, VPN or admin ingress, and Admin REST API restrictions rather than changing bind addresses to all interfaces while keeping lab assumptions.

## 10. Checking Health and Metrics Internally

Keycloak images do not necessarily ship curl or full shells. Use the separate diagnostic service rather than installing tools inside authentication containers.

Check readiness:

```powershell
docker compose --profile tools run --rm --no-deps diagnostic --fail --silent --show-error http://keycloak:9000/health/ready
```

Check metrics:

```powershell
docker compose --profile tools run --rm --no-deps diagnostic --fail --silent --show-error http://keycloak:9000/metrics
```

These paths and schemes assume the lab's HTTP management interface. If enabling HTTPS on management or changing relative paths, update probes and scrape configs to match.

Distinguishing signals:

| Signal | What It Tells You | What It Does Not Prove |
|---|---|---|
| Process/container running | Process has not exited | Service is ready to serve logins |
| Liveness | Process responds to liveness check | Database and external IdPs are healthy |
| Readiness | Readiness conditions currently checked pass | All user flows succeed |
| Metrics `up = 1` | Prometheus scraped the endpoint | Logins through Nginx succeed |
| HTTPS discovery succeeds | TLS path and discovery endpoint work | Credentials, MFA, federation, or app callbacks work |
| End-to-end OIDC test | One representative app flow works | Every tenant, IdP, and client works |

When using liveness for restarts, avoid turning transient dependency glitches into cascading restart loops. Readiness normally controls whether a node receives traffic; align specific thresholds with deployment requirements.

## 11. Observing with PromQL

Open `http://127.0.0.1:9090`, view Targets, and run:

```promql
up{job="keycloak"}
```

Expected value is `1` while the metrics endpoint scrapes cleanly.

Prometheus-generated series help verify the scrape pipeline itself:

```promql
scrape_duration_seconds{job="keycloak"}
```

```promql
scrape_samples_scraped{job="keycloak"}
```

Next, inspect actual metrics emitted by your Keycloak version. Verify metric names, labels, and units before building dashboards for HTTP, database pools, memory, or login events. Never copy a metric expression from another release and assume an empty chart means "zero errors."

For example, only after confirming the histogram `http_server_requests_seconds_bucket` and its labels exist should you run expressions such as:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{job="keycloak"}[5m])
  )
)
```

If the histogram does not exist or is disabled, the expression yields no valid latency. Also check sample counts and split by route when interpreting specific login flows.

Never add usernames, emails, tokens, or session IDs as metric labels. Such labels expose PII and create high-cardinality time series explosions. Use properly access-controlled event logs and tracing when investigating specific identities.

## 12. Fault Injection to Verify Monitoring Works

Execute each experiment strictly on the lab, recording timestamps, expected impact, and recovery steps.

### 12.1. Stopping Keycloak

```powershell
docker compose stop keycloak
```

Observations:

- Application path via Nginx fails to complete, typically returning an upstream error.
- Internal readiness probe fails.
- After one or more scrape intervals, `up{job="keycloak"}` drops to `0`.
- Alert transitions to pending and then firing after the `for` window and evaluation interval.

Restart:

```powershell
docker compose start keycloak
```

Wait for readiness, target returning to `up = 1`, alert clearing, and re-test login. Container status `running` alone does not conclude recovery.

### 12.2. Stopping the Database

```powershell
docker compose stop database
```

Inspect readiness, connection error logs, and login flows requiring database state. When configured with matching database health checks, readiness must reflect unavailability per real driver and timeout settings.

Discovery or metrics endpoints may continue returning success during parts of an outage. This illustrates why scrape alerts do not replace readiness probes and synthetic business tests.

Recover:

```powershell
docker compose start database
```

Track connection recovery time, readiness, and a fresh login. Never re-initialize the database volume to work around a transient connection failure.

### 12.3. Stopping the Proxy

```powershell
docker compose stop proxy
```

Browsers lose HTTPS access, while Prometheus may continue scraping Keycloak uninterrupted. This demonstrates the need for user-perspective checks, such as a synthetic HTTPS probe configured with the right CA checking expected content.

Restart the proxy and verify TLS, discovery, and login. A synthetic probe co-located next to containers checks only that local path; to monitor Internet or VPN paths, place probes in matching vantage points.

## 13. Certificate Renewal and Change Control

Lab certificates are short-lived so expiration management stays top of mind. When rotating certificates:

1. Verify SANs, validity period, trust chain, and matching private key.
2. Replace files through a controlled workflow preserving permissions.
3. Run `nginx -t` before reloading.
4. Reload and test from clients using the intended trust store.
5. Verify an OIDC flow and update expiration monitoring.

Certificate renewal is no reason to alter hostnames or issuers. If actually changing hostnames, plan coordinated updates across clients, redirect URIs, trust configs, and token verifiers.

For Keycloak images and config changes, test pinned releases carefully. Re-verify build options, management endpoints, forwarded headers, and metrics after upgrades; never assume a booting container preserved identical security behavior.

## 14. Completion Evidence

| Item | Required Evidence |
|---|---|
| TLS | Client validates successfully against proper CA without disabling checks |
| Hostname | Issuer and endpoints consistently use `https://sso.lab.example` |
| Headers | Spoofed headers do not change scheme/host or trusted IP sources |
| Network | Backend HTTP, management, and database ports remain unpublished |
| Login | A real OIDC flow completes through the proxy |
| Readiness | Internal probe reflects verified readiness state |
| Metrics | Prometheus scrapes cleanly and series semantics are understood |
| Alerts | Stopping Keycloak transitions the alert properly |
| Dependencies | Database outage and proxy outage observed independently |
| Secrets | Passwords, private keys, and tokens excluded from reports |

Record versions, secret-redacted configs, actual per-case outcomes, and deviations from expectations. This is the operator's verification checklist; tables in this lesson describe target outcomes rather than confirming your environment has been tested.

Conclude the lab by shutting down the stack:

```powershell
docker compose down
```

Do not add volume-removal flags if retaining databases and metrics for inspection. Remove the lab CA from trust stores when no longer used, and store or dispose of private keys per test environment policy.

A reverse-proxy deployment is proven by working login paths, explicit header trust boundaries, and meaningful operational signals. A browser padlock icon or a single `up = 1` chart is insufficient to describe total system health.