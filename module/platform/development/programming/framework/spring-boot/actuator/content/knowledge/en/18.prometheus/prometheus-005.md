# Configuring scrape targets, paths, ports, and scrape auth

A Prometheus endpoint working on a development machine is not enough for the monitoring system to collect data. Prometheus must know exactly **which host to call, which port, which path, over which protocol, and with what credentials**. Even one wrong piece can prevent the entire target from being scraped.

In the **Prometheus Integration** chapter of Spring Boot Actuator, this lesson focuses on Prometheus-side configuration and how to align it with the application's management endpoint. Spring Boot property examples reference version 3.5; consult the matching version documentation when applying to another project.

## 1. Anatomy of a single scrape

With a typical static configuration, the URL is formed from:

```text
scheme://host:port/metrics_path
```

Example:

```text
https://orders-1.internal.example:8443/actuator/prometheus
```

Parts to determine:

| Part | Example | Question to answer |
|---|---|---|
| Scheme | `https` | Does the endpoint use TLS or not? |
| Host | `orders-1.internal.example` | Does this name resolve from Prometheus? |
| Port | `8443` | Is this the exact management port listening? |
| Path | `/actuator/prometheus` | Is there a context path, custom base path, or proxy rewrite? |
| Authentication | Basic, Bearer, mTLS | Which identity does the server accept? |
| Authorization | Metrics read privilege | Is that identity allowed to read the endpoint? |

```mermaid
flowchart LR
    P[Prometheus] --> D[Resolve name and connect to port]
    D --> T[Negotiate TLS if HTTPS]
    T --> A[Send identity and verify permissions]
    A --> E[GET exact Actuator endpoint]
    E --> M[Read and parse metrics]
    M --> S[Store time-series samples]
```

These layers occur in sequence. Do not investigate HTTP permissions before fixing a TCP connection failure; do not assume success just because the server returned status 200 if the body is an HTML login page.

## 2. Requirements on the Spring Boot Actuator side

The application needs:

1. Spring Boot Actuator.
2. `micrometer-registry-prometheus` compatible with the Boot version.
3. The registry not disabled by configuration.
4. The `prometheus` endpoint enabled and exposed over HTTP.
5. Web server, network, and security rules allowing Prometheus access.

Basic hands-on configuration:

```yaml
server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

If there is no context path or other path customization, the endpoint is:

```text
http://host:8080/actuator/prometheus
```

`prometheus` in exposure is an endpoint ID. It is not a meter name or job name. Enabling exposure also does not bypass Spring Security, firewalls, or reverse proxies. In versions with Actuator access properties, the endpoint must also be permitted by the access policy. See [Spring Boot Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

The Spring Boot snippets in this lesson are options to merge into a well-structured YAML tree; do not paste duplicate `management` keys at the same level of a file.

## 3. Minimal, explicit scrape configuration

Suppose Prometheus and the application run directly on the same machine:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: spring-boot-orders
    scheme: http
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - localhost:8080
        labels:
          deployment_environment: local
```

Meaning:

- `job_name` names the target group.
- `targets` holds `host:port` addresses.
- `metrics_path` holds only the path portion.
- `scheme` determines HTTP or HTTPS.
- `labels` attaches target labels to distinguish environments or deployment groups.
- `scrape_interval` is the collection interval.
- `scrape_timeout` caps how long a single scrape may take and must not exceed the interval.

Do not place the full URL into `targets`:

```yaml
# Wrong: targets is not a field for full URLs
targets:
  - https://orders-1.internal.example:8443/actuator/prometheus
```

Change it to:

```yaml
scheme: https
metrics_path: /actuator/prometheus
static_configs:
  - targets:
      - orders-1.internal.example:8443
```

The official schema is in [Prometheus configuration: scrape_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#scrape_config). Each `job_name` must be unique within `scrape_configs`.

### Choosing interval and timeout

A 15-second interval and 10-second timeout are merely starting points for examples. Real-world choices depend on target count, metrics generation cost, required resolution, and storage resources.

An endpoint taking several seconds to respond should be investigated. Raising timeout can mitigate a specific case, yet does not explain what caused the slowdown. Never make scrape endpoints run heavy business queries.

Rule evaluation interval, scrape interval, and PromQL range selectors are three distinct settings. Changing `scrape_interval` does not automatically alter every dashboard's query window.

## 4. Setting scrape targets based on where Prometheus runs

Hostnames are resolved from Prometheus's runtime environment, not from the author's workstation.

| Where is Prometheus? | Where is the application? | Appropriate address |
|---|---|---|
| Directly on machine A | Same machine A | `localhost:8080` |
| Container | Container on same network, service named `orders` | `orders:8080` |
| Machine B | Machine A | DNS/IP of A reachable from B |
| Pod in cluster | Application pod | Address supplied by discovery mechanism |

If Prometheus runs inside a container, `localhost` is the Prometheus container itself. A request succeeding from the host does not prove the container can reach the same address.

When the app runs on the host while Prometheus runs in a container, pick a host-access method suited to your Docker platform and actual network policy. Do not assume a Docker Desktop convenience hostname exists on every Linux server.

### Scraping each instance rather than a load balancer address

Two replicas should be two distinct targets:

```yaml
scrape_configs:
  - job_name: spring-boot-orders
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - orders-1.internal.example:8080
          - orders-2.internal.example:8080
```

Scraping a load balancer that round-robins across replicas causes the same series to alternate counters from two different processes. That breaks reset detection and rate calculations.

Prometheus uses `job` to group instances serving the same purpose; the default `instance` label derives from the scraped `host:port`. See [Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/).

In environments where pods churn frequently, use an appropriate service discovery mechanism. Static configs work well for small systems and labs, but do not replace discovery in all deployment models.

### Target labels vs. application-exported labels

Never add usernames, tokens, or passwords as labels. Labels appear in queryable data and may flow to downstream storage systems.

Also avoid accidentally using the same label name from two sources with different meanings. For example, the app already exports `application`, while the target also attaches `application` with another value. Prometheus handles conflicts via `honor_labels`; designing clear label ownership is easier to control than toggling flags to mask symptoms.

## 5. Matching the exact Actuator path

### 5.1. Shared port, no context path

```yaml
server:
  port: 8080

management:
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,prometheus
```

Result:

```text
http://host:8080/actuator/prometheus
```

### 5.2. Shared port with servlet context path

Spring MVC application:

```yaml
server:
  port: 8080
  servlet:
    context-path: /orders

management:
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,prometheus
```

The path is:

```text
http://host:8080/orders/actuator/prometheus
```

On the Prometheus side:

```yaml
metrics_path: /orders/actuator/prometheus
```

Do not keep querying `/actuator/prometheus` assuming exposure is broken. With WebFlux, check `spring.webflux.base-path` instead of the servlet context-path property.

### 5.3. Dedicated management server

```yaml
server:
  port: 8080
  servlet:
    context-path: /orders

management:
  server:
    port: 8081
    base-path: /ops
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,prometheus
```

Under this option, the management path uses the management server's base path:

```text
http://host:8081/ops/actuator/prometheus
```

Do not prepend `/orders` to the URL above. The target must use port 8081 and `metrics_path` must be `/ops/actuator/prometheus`.

Rules for base paths, ports, and context paths are described in [Spring Boot: Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html).

### 5.4. Customizing the endpoint's own path segment

To change the final segment to `scrape`:

```yaml
management:
  endpoints:
    web:
      base-path: /manage
      path-mapping:
        prometheus: scrape
      exposure:
        include: health,prometheus
```

Without another prefix, the path becomes `/manage/scrape`. The endpoint ID in `exposure` remains `prometheus`.

Be careful not to map two endpoints to the same path. Verify paths against effective runtime configuration, not just values in a single profile file.

## 6. Choosing the right port and bind address

Separating the management port allows dedicated network policies:

```yaml
server:
  port: 8080

management:
  server:
    port: 8081
```

That does not automatically make port 8081 reachable from everywhere. Check that:

- A listener is actually open.
- The bind address accepts connections from the monitoring network.
- Firewalls permit Prometheus sources to that exact port.
- Containers or Kubernetes Services map the management port properly.
- Any ingress or proxy routes that endpoint.

If configured as:

```yaml
management:
  server:
    port: 8081
    address: 127.0.0.1
```

The endpoint accepts connections only on the application environment's loopback interface. Prometheus from another host cannot connect directly. Binding loopback can fit when a scraper shares the same host/network namespace, but does not fit every container topology.

Do not switch to binding all interfaces just for a quick test and forget to revert it. Identify the operational network address needed and protect that path.

## 7. Separating encryption, authentication, and authorization

Three mechanisms answer three questions:

| Mechanism | Question |
|---|---|
| TLS | Is the transport encrypted and is the server identity valid? |
| Authentication | Who is the client? |
| Authorization | What is that client allowed to do? |

HTTPS does not automatically grant permission to read metrics. Basic authentication does not automatically encrypt traffic. An accepted client certificate is still insufficient if the app requires a specific HTTP authority.

Before configuring Prometheus, determine what the server expects:

- Basic authentication with a machine account.
- Bearer token verified by a resource server or proxy.
- OAuth2 client credentials to fetch access tokens automatically.
- mTLS with a client certificate.
- A controlled internal network without HTTP auth, if permitted by architecture.

Prometheus-side configuration does not create users or roles in Spring Security. An account can authenticate successfully yet still get 403 because it lacks permission to read the endpoint.

The metrics read path should use least privilege. Do not reuse an admin account allowed to alter log levels or shut down the application merely because it already exists.

## 8. Basic authentication with password from a file

Suppose the application or proxy serves HTTPS and accepts a `metrics-reader` account:

```yaml
scrape_configs:
  - job_name: spring-boot-orders
    scheme: https
    metrics_path: /actuator/prometheus
    basic_auth:
      username: metrics-reader
      password_file: /run/secrets/orders_metrics_password
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.crt
    static_configs:
      - targets:
          - orders-1.internal.example:8443
          - orders-2.internal.example:8443
```

Prerequisites for this configuration to work:

1. The server actually serves HTTPS on 8443.
2. The server certificate is valid for the target hostname.
3. Prometheus trusts the CA that signed the certificate.
4. Username and password are recognized by the server.
5. The account has permission to read the endpoint.
6. The Prometheus process can read the password file.

`password_file` points to a file inside Prometheus's runtime environment. A file sitting on your workstation that has not been mounted into the container will not satisfy this requirement.

Never specify both `password` and `password_file` together. Never copy real passwords into repositories, labels, URLs, or config screenshots.

Paths like `/run/secrets` and `/etc/prometheus` illustrate one deployment environment; Windows or other setups require matching local paths.

## 9. Bearer token as another option

If the endpoint is protected by a Bearer token:

```yaml
scrape_configs:
  - job_name: spring-boot-orders
    scheme: https
    metrics_path: /actuator/prometheus
    authorization:
      type: Bearer
      credentials_file: /run/secrets/orders_metrics_token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.crt
    static_configs:
      - targets:
          - orders-1.internal.example:8443
```

The credentials file holds the raw token expected by this field; do not prepend the word `Bearer` inside the token file. Prometheus builds the `Authorization` header according to the declared `type`.

This is an alternative to Basic auth from the previous example. Do not configure `basic_auth`, `authorization`, and `oauth2` simultaneously in the same HTTP config block.

A static token in a file does not automatically refresh when it expires. The system needs a provisioning, rotation, and expiration-tracking workflow. If your architecture uses OAuth2 client credentials, look into the `oauth2` block instead of manually pasting short-lived tokens.

The application or gateway must validate issuer, audience, signature, and permissions per system design. Dropping an arbitrary token into Prometheus will not make the application accept it.

HTTP authentication fields are defined in [Prometheus HTTP configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#http_config).

## 10. TLS and mTLS

### 10.1. Trusting the server certificate

For HTTPS using an internal CA:

```yaml
tls_config:
  ca_file: /etc/prometheus/certs/internal-ca.crt
```

The CA file lets Prometheus verify the certificate chain. The target hostname must also match the certificate. Connecting by IP when the certificate only covers DNS names causes hostname verification errors even with the right CA.

Do not leave `insecure_skip_verify` as a default operational setting. When hitting certificate errors, inspect the CA, hostname, expiration, system clock, and the certificate chain sent by the server.

### 10.2. Authenticating the client with a certificate

If the server requires mTLS:

```yaml
scrape_configs:
  - job_name: spring-boot-orders-mtls
    scheme: https
    metrics_path: /actuator/prometheus
    tls_config:
      ca_file: /etc/prometheus/certs/server-ca.crt
      cert_file: /etc/prometheus/certs/prometheus-client.crt
      key_file: /run/secrets/prometheus-client.key
    static_configs:
      - targets:
          - orders-1.internal.example:8443
```

Distinctions:

- `ca_file` verifies the server.
- `cert_file` is Prometheus's client certificate identity.
- `key_file` is the private key matching the client certificate.

The server or proxy must trust the CA issuing the client certificate and verify identity per policy. Private keys must be protected and rotated. Never reuse a server certificate as a client certificate merely because both end in `.crt`.

mTLS can coexist with an HTTP authorization mechanism if required by architecture, provided both sides are configured consistently. See [Prometheus TLS configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#tls_config).

### TLS termination at a proxy

If Prometheus calls an HTTPS proxy and the proxy calls the application over HTTP, Prometheus's `scheme` remains `https`. `metrics_path` is the path seen by the proxy; the proxy may rewrite it to another path on the application.

Inspect both connection hops and identity-forwarding policies. Do not infer an endpoint is fully protected simply because the outer URL uses `https`.

## 11. Targets with different paths or credentials

A single job shares one HTTP configuration across its targets. When two groups use different paths, schemes, or credentials, splitting into separate jobs is straightforward to inspect.

```yaml
scrape_configs:
  - job_name: orders-main-management
    scheme: http
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - orders-1.internal.example:8081

  - job_name: orders-proxy-management
    scheme: https
    metrics_path: /internal/metrics
    authorization:
      type: Bearer
      credentials_file: /run/secrets/orders_proxy_token
    tls_config:
      ca_file: /etc/prometheus/certs/proxy-ca.crt
    static_configs:
      - targets:
          - orders-metrics.internal.example:443
```

These two jobs illustrate two different collection paths, not a recommendation to scrape the same process twice. Avoid accidentally collecting duplicate metrics across multiple paths and summing them together.

Discovery systems can use relabeling to adjust addresses or paths. Use that only when managing dynamic target sets; always verify the final scrape URL on the Targets page.

## 12. Saving configuration, validating, and reloading

A safe change cycle looks like this:

1. Edit configuration and prepare secrets/certificates in the target environment.
2. Validate syntax using `promtool` matching your running Prometheus version.
3. Reload configuration via the mechanism managed by your system.
4. Inspect logs or reload status.
5. Verify target URL, labels, last error, and fresh data.

Validation example on Windows:

```powershell
.\promtool.exe check config .\prometheus.yml
```

Syntax validation does not prove the endpoint will allow access. Valid YAML can still contain a wrong DNS name or an under-privileged account. See [promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/).

Prometheus supports reloading via `SIGHUP` or `POST` to `/-/reload` when the appropriate lifecycle flag is enabled. Only use an enabled, protected mechanism; do not expose the reload endpoint publicly just to update scrapes. If the new config is invalid, Prometheus keeps running with the previous valid config. See [Managing Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).

A frequent mistake is checking one copy of `prometheus.yml` while the process reads another path via `--config.file`. Also verify mount paths and file read permissions inside containers.

Do not assume Prometheus automatically substitutes environment variables across arbitrary YAML strings. Use templating/secret tooling provided by your deployment platform and inspect the final config file actually read by the process.

## 13. Verifying from the Prometheus side

### 13.1. Check layer by layer

From the scraper's host or network environment:

1. Resolve DNS.
2. Connect to the exact TCP port.
3. Verify TLS if enabled.
4. Send credentials via the configured mechanism.
5. Inspect status code, `Content-Type`, and body.
6. Confirm Prometheus itself scrapes successfully with the same settings.

Simple TCP check from PowerShell:

```powershell
Test-NetConnection -ComputerName orders-1.internal.example -Port 8443
```

This command does not verify HTTP permissions, certificates, or metric format. It only isolates port connectivity from where the command runs.

Do not use a browser session's password as proof that a machine account is configured properly. Never pass secrets as command-line arguments when protected files or stdin mechanisms are available.

### 13.2. Inspect target URLs and errors

In the Prometheus UI, check the job's targets. You can query the API:

```powershell
$targets = Invoke-RestMethod -Uri 'http://localhost:9090/api/v1/targets?state=active'
$targets.data.activeTargets |
    Select-Object scrapeUrl, health, lastError, lastScrape, scrapeDuration
```

This example assumes the local Prometheus API requires no authentication; if it does, use the credentials provided by your environment.

Compare `scrapeUrl` against the expected URL instead of looking only at `job_name`. The API exposes fields showing target health and the latest error. See [Prometheus HTTP API: Targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets).

### 13.3. Inspect scrape operational metrics

```promql
up{job="spring-boot-orders"}
```

`up = 1` means the scrape succeeded; it does not guarantee the application meets business SLOs. If a target was removed from discovery, the active `up` series may disappear rather than staying at 0 forever.

Helpful supporting queries:

```promql
scrape_duration_seconds{job="spring-boot-orders"}
```

```promql
scrape_samples_scraped{job="spring-boot-orders"}
```

```promql
scrape_samples_post_metric_relabeling{job="spring-boot-orders"}
```

Scrape durations approaching the timeout warrant investigation. A sharp drop in sample count can indicate instrumentation, filter, or relabeling changes even while the target stays healthy. Next, query a concrete business or JVM metric to confirm needed data is present.

## 14. Troubleshooting table

| Symptom | Suspected layer | What to check |
|---|---|---|
| No such host | DNS | Does the target name resolve from the scraper? |
| Connection refused | Listener/port | Is a process listening on the exact port and bind address? |
| I/O timeout | Network or response | Firewalls, routing, proxies, and response generation time |
| X509 unknown authority | TLS | CA file and certificate chain |
| Certificate name mismatch | TLS | Is the target hostname covered by the certificate? |
| TLS handshake failure | TLS/mTLS | Protocol, client cert, key, and server-side trusted CA |
| 401 | Authentication | Are credentials/tokens valid and sent in the right format? |
| 403 | Authorization | Endpoint read privilege, proxy or app policy |
| 404 | Route/endpoint | Path, context path, management port, exposure, and access |
| 301/302 to login page | Authentication/route | Is a machine auth method configured? |
| 200 but parse error | Payload content | Did a proxy return HTML/JSON instead of formatted metrics? |
| Reachable directly, scrape fails | Environment mismatch | DNS, trust store, credentials, mounts, and network namespace |
| `up` succeeds yet metric missing | Instrumentation/filter | Was the meter recorded and is any filter dropping it? |

Never treat every error by raising timeouts, disabling TLS verification, or opening all endpoints. Every fix must address the actual failing layer.

## 15. Hands-on exercise

Using a Spring Boot application with the `prometheus` endpoint in a test environment:

1. Scrape over HTTP on port 8080 at the default path.
2. Switch the management port to 8081 and update the target.
3. Change the base path to `/manage` and update `metrics_path`.
4. Deliberately set a wrong path, observe the target error, then restore it.
5. Enable an authentication model supported by your environment and configure Prometheus to match.
6. Test credentials lacking read permission to distinguish 401 from 403 per server behavior.
7. With HTTPS, confirm trust using the proper CA and hostname.
8. If running two replicas, verify each process gets its own target and `instance` label.

After the exercise, make sure you can answer:

- Why should `host:port` in `targets` omit scheme and path?
- When separating the management port, how does the API's context path affect the management URL?
- Why can `password_file` exist on the host yet remain unreadable to Prometheus inside a container?
- Why does a successful TLS handshake not prove the account has permission to read metrics?
- Why is succeeding in a browser insufficient proof that the scraper works?
- Why should you avoid scraping replicas behind a round-robin load balancer?

A reliable scrape configuration ties URL, identity, access permissions, and network environment into one verified collection path. That forms the foundation for Spring Boot Actuator metrics to power operational monitoring and diagnostics.
