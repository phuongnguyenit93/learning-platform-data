# TLS, Certificates, Proxies, and Network Access Restrictions

> **Chapter:** Security  
> **Scope:** InfluxDB OSS 1.x, OSS 2.x, InfluxDB 3 Core, and deployments behind reverse proxies or Cloud services. This lesson focuses on protecting HTTP API transit and administrative interfaces: TLS, certificate chains, SANs, trust stores, TLS termination, proxy upstreams, bind addresses, firewalls, Docker port publishing, and client-side verification. Configuration flags vary across InfluxDB generations; always verify against the exact binary running.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain how TLS protects data in transit and the role of server identity authentication.
2. Distinguish TLS transport encryption from authentication, authorization, and encryption at rest on disk.
3. Choose CA-signed, internal CA, wildcard, or self-signed certificates based on the environment.
4. Inspect certificate chains, Subject Alternative Names (SANs), hostnames, validity periods, and private keys.
5. Configure HTTPS directly on InfluxDB 1.x, 2.x, and 3 Core using each generation's exact parameters.
6. Design a reverse proxy with TLS termination, HTTP loopback upstream, or HTTPS upstream with certificate verification.
7. Configure Telegraf and Java applications to trust a CA; understand when client certificates/mTLS are needed.
8. Restrict ports, bind addresses, subnets, and management traffic with firewalls/security groups.
9. Recognize the risks when Docker publishes ports on all interfaces or when InfluxDB is exposed directly to the Internet.
10. Test TLS handshakes, diagnose SAN/CA/expiry errors, and plan certificate rotation.
11. Distinguish operator-managed TLS in OSS from provider-managed TLS in InfluxDB Cloud.

## 2. Why Must Data in Transit Be Protected?

InfluxDB commonly receives metrics and readings from Telegraf, gateways, Java applications, agents, and dashboards. The HTTP API carries measurement data, queries, metadata, tokens, or authentication credentials. If requests cross an untrusted network over plain HTTP, anyone able to observe traffic on the wire can read or alter data and capture credentials sent in requests.

TLS (Transport Layer Security) addresses three goals:

- **Confidentiality:** encrypts data exchanged between both ends of the connection, preventing intermediaries from reading payloads.
- **Integrity:** detects whether data was modified during transmission.
- **Server authentication:** when a client verifies the certificate chain and hostname, the client has proof the remote peer holds the private key corresponding to a trusted certificate.

When client certificates are required, TLS can also authenticate the client at the connection layer; this mechanism is called mutual TLS (mTLS).

TLS alone does not solve every security problem:

| Mechanism | What Does It Protect? | Does Not Replace |
|---|---|---|
| TLS/HTTPS | Data between client and server/proxy | API tokens, user authentication |
| Certificate validation | Server identity against CA and hostname | Bucket/database read/write permissions |
| mTLS | Client identity at the TLS layer | Per-bucket/database authorization |
| InfluxDB token/user | API authentication and permissions | Transport encryption |
| Firewall/security group | Which hosts/subnets can open connections | TLS and API permissions |
| Disk encryption | Data stored on physical/virtual media | TLS over the network |

A secure system requires combining these layers. Enabling HTTPS while leaving API authentication disabled can still allow any reachable client to connect and call any API the server permits.

## 3. Identifying TLS Termination Points in the Architecture

Before generating certificates, determine where TLS terminates. There are three common patterns:

### 3.1. Direct TLS on InfluxDB

Clients connect over HTTPS directly to InfluxDB. InfluxDB holds the server certificate and private key, performs the TLS handshake, and decrypts requests.

~~~mermaid
flowchart LR
    A["Telegraf / Java / CLI"] -->|"HTTPS + verify server cert"| B["InfluxDB HTTPS listener"]
    B --> C["Bucket / Database"]
~~~

This pattern fits when client count is small, networking is simple, or you want to remove an intermediate component. Certificates must be managed on every InfluxDB node and the HTTPS port opened to allowed subnets.

### 3.2. TLS Termination at a Reverse Proxy

Clients connect over HTTPS to NGINX, Caddy, or a load balancer. The proxy holds the client-facing certificate; it decrypts requests and forwards them to InfluxDB.

~~~mermaid
flowchart LR
    A["Client"] -->|"HTTPS"| B["Reverse proxy :443"]
    B -->|"HTTP over loopback"| C["InfluxDB :8086"]
~~~

This pattern fits when you need a unified entry point, IP allowlists, an authentication gateway, rate limiting, or centralized certificate management. If the proxy and InfluxDB run on the same host, loopback can be used for HTTP upstream. If upstream crosses a network or different host, do not send sensitive data over plain HTTP on an untrusted segment.

### 3.3. TLS on Both Legs

The proxy accepts HTTPS from clients and also uses HTTPS to reach InfluxDB. This combines edge TLS termination with dedicated TLS on the upstream leg:

~~~mermaid
flowchart LR
    A["Client"] -->|"TLS session 1"| B["Reverse proxy"]
    B -->|"TLS session 2 + verify backend"| C["InfluxDB HTTPS listener"]
~~~

The two TLS sessions have independent certificates and trust relationships. Clients verify the proxy's certificate; the proxy must verify the backend InfluxDB certificate. Never disable upstream certificate verification just to bypass certificate errors.

### 3.4. TLS Termination Is Not End-to-End Encryption

When a proxy terminates TLS and forwards HTTP, the proxy → InfluxDB leg is unencrypted. That can be acceptable when upstream only traverses loopback on the same host, but should not be assumed safe when proxy and database sit on separate hosts or subnets.

The proxy becomes a trust boundary: it can read request bodies, `Authorization` headers, and tokens after decryption. Restrict access to the proxy host, protect logs, never log `Authorization` headers, and never enable debug body logging in production.

## 4. Choosing the Right Certificate

### 4.1. Public CA-Signed Certificates

Certificates signed by a public CA fit endpoints with publicly resolvable DNS hostnames where clients use standard trust stores. Clients already trust the required root CAs; operations must provide the leaf certificate and intermediate chain.

Advantages:

- Clients do not need an internal CA installed separately.
- Fits HTTPS endpoints accessed across multiple networks.
- Renewal can be automated with ACME/Certbot if the environment supports it.

Public CAs generally do not issue certificates for internal hostnames or private IPs. Do not use a certificate for hostname A and configure clients to connect via IP B unless IP B is in the SAN.

### 4.2. Internal CA for Enterprise Networks

An internal CA fits endpoints like `influxdb.prod.internal`. The organization manages the root/intermediate CA and distributes the root/intermediate certificates to Telegraf, JVMs, CLIs, proxies, and administrative workstations.

Advantages:

- No need to expose internal hostnames or database endpoints to the Internet.
- Can issue certificates for many internal services.
- The organization controls lifecycle, issuance policies, and revocation.

Constraint: every client must trust the corresponding CA. Install the CA properly into the OS or runtime trust store; merely dropping the CA file in an application directory without configuring the client to use it will not fix trust errors.

### 4.3. Wildcard Certificates

A wildcard like `*.metrics.example.internal` can cover multiple hostnames at the same domain level. It reduces the number of certificates to manage, but the private key has a broader blast radius. If the key leaks, multiple services can be impersonated.

Use wildcards only when proper key storage, distribution, access control, and rotation procedures exist. Never use a wildcard to paper over mismatched SANs against actual hostnames.

### 4.4. Self-Signed Certificates

A self-signed certificate is created by the service or operations team without a signature from a CA already trusted by clients. It is useful for labs or isolated environments, but clients must be explicitly configured to trust it.

Do not equate self-signed with disabling certificate verification:

- **Verifiable:** install the self-signed certificate as a trust anchor or pin it properly; the client still validates hostname and signature.
- **Unverified:** setting `insecure_skip_verify=true`, `curl -k`, or `--tls-no-verify`; the client accepts certificates without verifying chain/hostname, exposing connections to machine-in-the-middle attacks.

In production, prefer certificates signed by an internal CA with distributed CA trust. If forced to use self-signed certificates, distribute them through a trusted administrative channel, verify fingerprints, and plan replacement.

## 5. Reading Certificates: SAN, Chain, Validity, and Private Key

### 5.1. Subject Alternative Name Matters More Than Common Name Alone

Modern clients validate hostnames against Subject Alternative Names (SANs). A certificate for `influxdb.prod.internal` must include the matching DNS SAN. If clients connect by IP address, the certificate needs an IP SAN for that exact address.

Example certificate supporting both access methods:

~~~text
DNS:influxdb.prod.internal
DNS:influxdb
IP:10.20.4.15
~~~

Include only `influxdb.prod.internal` in SAN if every client uses that hostname. If one Telegraf agent uses `https://10.20.4.15:8086`, the client can reject the certificate for lacking an IP SAN.

### 5.2. Certificate Chain

Servers generally need to send the leaf/server certificate plus any intermediate certificates required for the client to build a chain back to a trusted root CA. A `fullchain.pem` file typically holds the leaf certificate followed by the intermediate chain; the private key resides in a separate file.

The root CA is normally installed in the client's trust store and does not need to be sent as part of the server chain. Never accidentally concatenate the private key into a public chain file or share the private key with clients.

### 5.3. Validity and Key Usage

Verify:

- `Not Before` and `Not After`: the certificate is active and not expired.
- SAN: contains the hostname/IP used by clients.
- Extended Key Usage: server certificates include `serverAuth`.
- Key Usage and algorithms: compatible with the running TLS stack.
- Issuer and chain: CA/intermediates are trusted by clients.

Expired certificates, not-yet-valid certificates, missing SANs, or missing intermediates will all cause TLS handshakes to fail.

### 5.4. Private Key

The private key must match the certificate and be readable only by the required process. On Linux, common permissions allow the service account to read the certificate while restricting the private key strictly to the owner/service account (`0600` or equivalent minimal group permission).

Never commit private keys to Git, bake them into container images, send them over email/chat, or print key contents to logs. Use a secret manager or managed volume mounts to supply keys at runtime.

### 5.5. Inspecting Certificate Details

~~~bash
openssl x509 -in /etc/ssl/influxdb/server.crt -noout \
  -subject -issuer -dates -ext subjectAltName
~~~

Verify that the certificate and private key share the same public key:

~~~bash
openssl x509 -in /etc/ssl/influxdb/server.crt -pubkey -noout \
  | openssl pkey -pubin -outform DER \
  | openssl dgst -sha256

openssl pkey -in /etc/ssl/influxdb/server.key -pubout -outform DER \
  | openssl dgst -sha256
~~~

Both digests must match. This public-key comparison works across common key types; modulus comparison works only for RSA.

## 6. TLS Versions and Configuration Principles

TLS 1.0 and TLS 1.1 are deprecated. For new systems, set minimum TLS to 1.2; if all clients and proxies support it, require TLS 1.3. Do not enable legacy versions just for one unpatched client without a risk assessment and remediation plan.

| Component | TLS Configuration | Version Notes |
|---|---|---|
| InfluxDB OSS 1.x | `[http]` enables HTTPS/certificate; `[tls]` sets `min-version` and `max-version` | Current OSS v1 docs state default min `tls1.0`, max `tls1.3`; explicitly set min 1.2 or 1.3 |
| InfluxDB OSS 2.x | `--tls-cert`, `--tls-key`, `--tls-min-version` | OSS 2.x docs list 1.0/1.1/1.2/1.3; 1.2 or 1.3 recommended; default 1.2 |
| InfluxDB 3 Core | `--tls-cert`, `--tls-key`, `--tls-minimum-version` | Accepts `tls-1.2` or `tls-1.3`; default `tls-1.2` |
| Telegraf v1 | `tls_ca`, `tls_cert`, `tls_key`, `tls_min_version` per plugin | Default client minimum TLS is TLS 1.2 in standard configurations |
| Reverse proxy | Configure protocols/ciphers separately on edge listener and upstream | Must align with both client and backend policies |

Do not choose cipher suites simply by copying a list from an old blog post. Check the OpenSSL/Go/runtime version, active clients, and organizational security policy. Test changes in staging first to avoid breaking connectivity.

## 7. Configuring HTTPS on InfluxDB OSS 1.x

InfluxDB OSS 1.x uses `influxdb.conf` or environment variables. The HTTP API defaults to port `8086`; HTTPS is not enabled until configured.

Example server running behind a same-host reverse proxy:

~~~toml
[http]
  bind-address = "127.0.0.1:8086"
  auth-enabled = true
  https-enabled = true
  https-certificate = "/etc/ssl/influxdb/fullchain.pem"
  https-private-key = "/etc/ssl/influxdb/privkey.pem"
~~~

Meaning:

- `bind-address`: listens only on loopback in this same-host proxy example. If clients connect directly, pick the appropriate private interface and restrict sources with a firewall.
- `auth-enabled`: enables authentication for the HTTP/HTTPS API. TLS does not automatically enable authentication.
- `https-enabled`: enables the HTTPS listener.
- `https-certificate`: path to the certificate/PEM bundle.
- `https-private-key`: path to a separate private key if not bundled with the certificate.

If using a combined certificate-and-key PEM file, configure it in the format supported by your InfluxDB version and keep key permissions restricted. Do not set `https-insecure-certificate=true` simply to bypass permission checks without understanding the consequences.

### 7.1. Setting the Minimum TLS Version for InfluxDB 1.x

In OSS v1 releases supporting the global `[tls]` section, protocol versions can be constrained:

~~~toml
[tls]
  min-version = "tls1.2"
  max-version = "tls1.3"
~~~

Current OSS v1 configuration docs note default `min-version` is `tls1.0` and `max-version` is `tls1.3`. Do not rely on this default in production; set minimum 1.2 or 1.3 after verifying all Telegraf agents, clients, proxies, and the Go TLS runtime of your InfluxDB build. Corresponding environment variables are `INFLUXDB_TLS_MIN_VERSION` and `INFLUXDB_TLS_MAX_VERSION`.

### 7.2. Corresponding Environment Variables

HTTP settings can be passed via environment variables, for example:

~~~bash
export INFLUXDB_HTTP_BIND_ADDRESS="127.0.0.1:8086"
export INFLUXDB_HTTP_AUTH_ENABLED="true"
export INFLUXDB_HTTP_HTTPS_ENABLED="true"
export INFLUXDB_HTTP_HTTPS_CERTIFICATE="/etc/ssl/influxdb/fullchain.pem"
export INFLUXDB_HTTP_HTTPS_PRIVATE_KEY="/etc/ssl/influxdb/privkey.pem"
~~~

Corresponding environment variables take precedence over config file values. Do not leave conflicting settings across two sources assuming the config file wins; verify the actual service environment and command-line flags.

### 7.3. Verifying InfluxDB 1.x

After restarting the service per operational procedures, test:

~~~bash
curl --cacert /etc/ssl/influxdb/internal-ca.pem \
  https://influxdb.prod.internal:8086/ping
~~~

If authentication is enabled, protected endpoints still require valid credentials. Ping/health endpoints may behave differently depending on settings; a successful HTTPS response verifies only the TLS path, not that query/write permissions are configured properly.

### 7.4. InfluxDB 1.x Backup/Restore Port

InfluxDB OSS 1.x uses port `8088` for remote backup and restore. Do not open this port to the entire application network or the Internet. If remote backup is needed, allow access only from dedicated backup hosts or administrative subnets per approved procedure.

Do not assume all internal ports of InfluxDB Enterprise match OSS 1.x. Enterprise clusters have dedicated node-to-node/meta traffic flows; firewall rules must match the exact Enterprise topology and version running.

## 8. Configuring HTTPS on InfluxDB OSS 2.x

InfluxDB OSS 2.x uses `influxd` flags, environment variables, or a config file. The HTTP API defaults to `:8086`. OSS 2.x TLS docs guide using `--tls-cert` and `--tls-key`.

Example running directly behind a same-host reverse proxy:

~~~bash
influxd \
  --http-bind-address="127.0.0.1:8086" \
  --tls-cert="/etc/ssl/influxdb/server.crt" \
  --tls-key="/etc/ssl/influxdb/server.key" \
  --tls-min-version="1.2"
~~~

`--tls-min-version` can be set to `1.2`, or `1.3` if clients support it. With direct HTTPS, clients connect to `https://influxdb.prod.internal:8086`; if a reverse proxy terminates TLS at the edge with HTTP loopback upstream, a TLS listener on that upstream is unnecessary, provided it binds only to loopback and is never exposed to the network.

### 8.1. Using a Config File or Environment Variables

InfluxDB OSS 2.x options also have environment variable equivalents, for example:

~~~bash
export INFLUXD_HTTP_BIND_ADDRESS="127.0.0.1:8086"
export INFLUXD_TLS_CERT="/etc/ssl/influxdb/server.crt"
export INFLUXD_TLS_KEY="/etc/ssl/influxdb/server.key"
export INFLUXD_TLS_MIN_VERSION="1.2"
~~~

Option names must match the running release. Check `influxd --help` and the configuration options page for your exact version, especially when launched via systemd or containers.

### 8.2. Verifying HTTPS and Tokens

~~~bash
curl --cacert /etc/ssl/influxdb/internal-ca.pem \
  https://influxdb.prod.internal:8086/api/v2/ping
~~~

If the client does not trust the CA, cURL reports a certificate verification error. Never make `-k` a production workaround; install the proper CA or fix the chain/SAN.

### 8.3. Token Hashing Note in OSS 2.9+

InfluxDB OSS 2.9.0 enables on-disk token hashing by default. When upgrading from older versions, existing tokens are hashed on startup and original token strings cannot be recovered from the database file. Before upgrading, securely save tokens clients still need and prepare secret updates in Telegraf/applications per rotation procedures.

Token hashing protects stored tokens if database files are copied; it does not replace HTTPS, token scoping, or network access control.

## 9. Configuring TLS on InfluxDB 3 Core

InfluxDB 3 Core uses `influxdb3 serve` and serve options. TLS is enabled when both certificate and key are provided:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3/data \
  --http-bind 127.0.0.1:8181 \
  --tls-cert /etc/ssl/influxdb/server.crt \
  --tls-key /etc/ssl/influxdb/server.key \
  --tls-minimum-version tls-1.2
~~~

Key options to understand:

- `--tls-cert`: path to the server's PEM certificate.
- `--tls-key`: path to the corresponding private key.
- `--tls-minimum-version`: accepts only `tls-1.2` or `tls-1.3`; default is `tls-1.2`.
- `--http-bind`: HTTP API listener address; this example uses loopback for a same-host reverse proxy.
- `--without-auth`: disables authentication for all server actions/APIs; never enable in production.

According to InfluxDB 3 Core documentation, `--http-bind` defaults to `0.0.0.0:8181`. That means the service can listen on all interfaces if no bind address is specified. If accessed only through a same-host reverse proxy, set loopback as shown; if clients connect directly, bind to a private interface and enforce a firewall allowlist.

### 9.1. Token Recovery Endpoint

InfluxDB 3 Core has `--admin-token-recovery-http-bind` to enable a separate HTTP server for recovering the admin token. This endpoint requires no authentication and binds to loopback `127.0.0.1:8182` by default when enabled.

Enable it only when admin token access is genuinely lost, keep the endpoint on loopback or an isolated management network, perform the recovery, and turn the option off. Never publish the recovery port to the Internet or application subnets.

### 9.2. Create the Admin Token Before Allowing Remote Access

When InfluxDB 3 Core first starts and no initial admin token exists yet, the `/api/v3/configure/token/admin` endpoint accepts unauthenticated requests. Because the default listener binds `0.0.0.0:8181`, anyone able to reach the port during bootstrap can create the operator token, gain admin privileges, and use the Processing Engine to execute code on the host.

Do not open the server port to user networks before creating the admin token. Choose a bootstrap method:

- **Native execution:** bind `--http-bind 127.0.0.1:8181`, create the token locally via `influxdb3 create token --admin`, save the token securely, and only then restart with the required private bind address/HTTPS endpoint.
- **Docker execution:** keep `0.0.0.0:8181` inside the container, but publish the host port only on loopback with `--publish 127.0.0.1:8181:8181`. Create the token via `docker exec` or `docker compose exec`; update the host mapping for remote access only after the admin token exists.
- **Using a firewall:** block the port from all external sources while creating the token; open allowed CIDRs only after verifying authentication.
- **Production automation:** preconfigure the admin token using the token-file mechanism supported by InfluxDB 3 Core docs so the bootstrap endpoint has no open window.

Once the first admin token is created, authorization is required for subsequent requests. InfluxDB displays the token only upon creation; store it in a secret manager and do not expect to read it back from the database.

### 9.3. InfluxDB 3 Explorer

InfluxDB 3 Explorer is a standalone or integrated UI depending on the Enterprise version. When running the standalone Explorer container, Docker port publishing without a host IP binds on all interfaces by default. Safe example for local use:

~~~bash
docker run --detach \
  --name influxdb3-explorer \
  --publish 127.0.0.1:8888:8080 \
  influxdata/influxdb3-ui:1.12.0
~~~

Explorer stores connection details and configured tokens in the UI. Anyone who can access Explorer can use the InfluxDB connection with that token's permissions. If remote access is required, bind Explorer to loopback and place an authenticating TLS reverse proxy in front; use least-privilege tokens.

With InfluxDB 3 Enterprise supporting user sign-in, use user authentication/RBAC whenever possible. When browsers access Explorer through an HTTPS-terminating proxy, enable Secure cookies via the release's `--webui-cookie-secure` option so session cookies are sent only over HTTPS.

## 10. InfluxDB Cloud and InfluxDB Enterprise

### 10.1. InfluxDB Cloud

With InfluxDB Cloud services, the provider manages TLS certificates and HTTPS endpoints. Users do not install server certificates into InfluxDB Cloud infrastructure. On the client side, you must still:

- Use the provider-supplied HTTPS URL.
- Keep certificate chain and hostname verification enabled.
- Protect tokens and limit token permissions.
- Control outbound egress from Telegraf/applications to Cloud endpoints.
- Never pass tokens in URL query strings or logs.

If your company uses an outbound proxy or TLS inspection, verify CA and hostname policies with the network/security team. Never disable certificate verification to bypass inspection-proxy errors.

### 10.2. InfluxDB Enterprise 1.x

InfluxDB OSS 1.13.1 and later support mTLS for the HTTP API, OpenTSDB, and subscriber services. InfluxDB Enterprise 1.13.1 also supports mTLS for data/meta node communication. HTTP API certificates and cluster traffic certificates are two separate scopes; enabling HTTPS on the API does not mean all internal cluster traffic is encrypted.

### 10.3. InfluxDB 3 Enterprise

InfluxDB 3 Enterprise has server TLS certificate/key options and optional user authentication/RBAC depending on version. Check the exact release, especially when using integrated Explorer, OAuth callback URLs, Secure cookies, and reverse proxies. Do not copy OSS 2.x flags verbatim to v3 Enterprise.

## 11. Configuring Telegraf to Trust InfluxDB HTTPS

Telegraf has standard TLS settings shared across many plugins. For the InfluxDB v2 output, the URL must use `https://` and the client must trust the CA that signed the server certificate.

Example:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["https://influxdb.prod.internal:8086"]
  token = "token-from-secret-store"
  organization = "factory-ops"
  bucket = "factory-raw"

  ## Root CA used to verify the server certificate.
  tls_ca = "/etc/telegraf/pki/internal-root-ca.pem"

  ## Only needed if the proxy/server requires a client certificate (mTLS).
  # tls_cert = "/etc/telegraf/pki/telegraf-client.crt"
  # tls_key = "/etc/telegraf/pki/telegraf-client.key"

  ## Keep false to verify chain and hostname.
  insecure_skip_verify = false
~~~

`token-from-secret-store` is an illustrative placeholder; inject real tokens via a secret store or platform secret injection mechanism.

Meaning:

- `tls_ca`: PEM root CA or CA bundle Telegraf uses to verify the server.
- `tls_cert` and `tls_key`: client certificate/private key when the server or proxy requires mTLS.
- `insecure_skip_verify`: disables chain and hostname verification; keep `false` in production.

If the certificate SAN uses a hostname while the URL uses an IP, fix the URL/DNS or issue a certificate with an IP SAN. Some plugins support `tls_server_name` to send a specific SNI/hostname; use it only when you understand which hostname the proxy/server expects to verify and configure the plugin correctly.

### 11.1. Telegraf with InfluxDB 1.x

With the InfluxDB v1 output plugin, URLs must also switch to HTTPS and the plugin must trust the CA. The plugin's TLS options share the same semantics: `tls_ca` for server trust; `tls_cert`/`tls_key` for client certificates under mTLS. Do not mix `outputs.influxdb` and `outputs.influxdb_v2` in the same configuration unless you intentionally write to both APIs.

### 11.2. Never Use `insecure_skip_verify` as a Permanent Setting

Setting `insecure_skip_verify=true` stops the client from verifying the server's chain and hostname. An active attacker can spoof the endpoint and capture tokens/data. In a lab, if temporarily used to confirm whether an error stems from certificate validation, explicitly note it as a short-lived diagnostic test; once confirmed, install the proper CA and re-enable verification.

## 12. Configuring Java Applications and the CLI

### 12.1. Java Client

A Java client connects to HTTPS URLs using the JVM's TLS stack. If the certificate is signed by a public CA already in the JVM trust store, extra configuration is usually unnecessary. When using an internal CA, install the CA into the JVM trust store or create an application-specific trust store.

Example launching a JVM with a PKCS#12 trust store:

~~~bash
java \
  -Djavax.net.ssl.trustStore=/etc/myapp/pki/influx-truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -jar sensor-ingest.jar
~~~

Fetch the trust store password from a secret manager or secure runtime mechanism; do not put it directly on the command line if the OS allows other users to inspect process arguments.

In the Java client, the URL must be `https://influxdb.prod.internal:8086`. If the certificate is valid only for the hostname while the application connects by IP, the handshake still fails even with the CA installed.

### 12.2. InfluxDB CLI and cURL

For the InfluxDB 2.x API, verify TLS without disabling checks:

~~~bash
curl --cacert /etc/ssl/influxdb/internal-root-ca.pem \
  --verbose \
  https://influxdb.prod.internal:8086/api/v2/ping
~~~

For the InfluxDB 3 CLI, `--tls-ca` specifies a custom CA when using a self-signed/internal CA. `--tls-no-verify` disables verification and must not be used in production:

~~~bash
influxdb3 show databases \
  --host https://influxdb3.prod.internal:8181 \
  --tls-ca /etc/ssl/influxdb/internal-root-ca.pem \
  --token "$INFLUXDB3_AUTH_TOKEN"
~~~

This command illustrates client trust; actual permissions depend on the token. Avoid printing tokens in shell history or CI logs; prefer protected environment secrets or secret injection.

## 13. Reverse Proxy: Design and Mandatory Requirements

A reverse proxy can provide a stable public/internal endpoint, centralized TLS certificates, IP allowlists, an authentication gateway, and access logging. However, the proxy must faithfully forward InfluxDB's HTTP API.

Principles:

1. Preserve API paths such as `/api/v2/write`, `/api/v2/query`, `/health`, and endpoints clients require. Do not rewrite or strip paths arbitrarily.
2. Preserve HTTP methods and query strings.
3. Forward Host/forwarded headers appropriately; never trust spoofed client IP headers from untrusted sources.
4. Raise request body limits enough for real write batches; too small a proxy limit returns 413 even when InfluxDB allows the request.
5. Set read timeouts appropriate for long-running queries or response streaming.
6. Do not log `Authorization` headers, tokens, passwords, or sensitive payloads.
7. Keep InfluxDB authentication enabled even when the proxy enforces access controls, unless a dedicated identity gateway architecture is explicitly designed and tested.
8. Block direct access to upstream InfluxDB from unnecessary networks; if the proxy is the sole gateway, firewalls must prevent proxy bypass.

### 13.1. TLS Termination with Loopback HTTP Upstream

If NGINX and InfluxDB run on the same host, the HTTP upstream can use loopback:

~~~nginx
upstream influxdb_backend {
    server 127.0.0.1:8086;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name influxdb.example.internal;

    ssl_certificate     /etc/nginx/pki/fullchain.pem;
    ssl_certificate_key /etc/nginx/pki/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://influxdb_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;

        client_max_body_size 50m;
        proxy_read_timeout 300s;
    }
}
~~~

In this example, InfluxDB must bind to `127.0.0.1:8086`; if it still binds `0.0.0.0:8086`, clients can bypass the proxy by connecting directly to host/port if the firewall allows it. Tune `client_max_body_size` for actual write batches and request-size policy, and `proxy_read_timeout` for permitted query duration.

### 13.2. TLS on Both Edge and Upstream

If InfluxDB runs on a separate host or upstream traverses a network, use HTTPS upstream and verify the backend certificate:

~~~nginx
upstream influxdb_backend {
    server influxdb01.prod.internal:8086;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name influxdb.example.internal;

    ssl_certificate     /etc/nginx/pki/fullchain.pem;
    ssl_certificate_key /etc/nginx/pki/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_pass https://influxdb_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;

        proxy_ssl_server_name on;
        proxy_ssl_name influxdb01.prod.internal;
        proxy_ssl_trusted_certificate /etc/nginx/pki/internal-root-ca.pem;
        proxy_ssl_verify on;
        proxy_ssl_verify_depth 3;

        client_max_body_size 50m;
        proxy_read_timeout 300s;
    }
}
~~~

The backend InfluxDB certificate must have a SAN matching `influxdb01.prod.internal`. `proxy_ssl_name` selects the name used for verification/SNI; `proxy_ssl_trusted_certificate` supplies the trusted CA; `proxy_ssl_verify on` enforces backend certificate verification. Never leave `proxy_ssl_verify off` to work around chain or hostname errors.

This is a skeleton configuration. Before production, verify NGINX version, HTTP streaming, write body sizes, timeouts, load balancer health checks, header policies, and all endpoints actually used by clients.

## 14. Mutual TLS and Client Certificates

mTLS requires both sides to present certificates during the TLS handshake:

- The server presents its server certificate so the client verifies the identity of InfluxDB/proxy.
- The client presents its client certificate so the server/proxy verifies the identity of the client.

mTLS is useful when you want to restrict connections so only Telegraf agents or workloads holding certificates issued by an internal CA can connect to the endpoint. It adds a device/service authentication layer before API tokens are processed.

### 14.1. mTLS at the Reverse Proxy

Example NGINX configuration requiring a client certificate:

~~~nginx
server {
    listen 443 ssl;
    server_name influxdb.example.internal;

    ssl_certificate     /etc/nginx/pki/fullchain.pem;
    ssl_certificate_key /etc/nginx/pki/privkey.pem;

    ssl_client_certificate /etc/nginx/pki/telegraf-client-ca.pem;
    ssl_verify_client on;
    ssl_verify_depth 2;

    location / {
        proxy_pass http://127.0.0.1:8086;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
    }
}
~~~

The proxy accepts only client certificates chaining to a CA trusted in `ssl_client_certificate`. Telegraf must have a matching client certificate and private key. When using mTLS, manage the server-issuing CA and client-issuing CA separately so trust scopes can be isolated when needed.

### 14.2. mTLS Does Not Automatically Grant InfluxDB Permissions

A client certificate authenticates the workload at the TLS layer. It does not automatically grant read/write permissions to databases, buckets, or organizations inside InfluxDB. If the API requires tokens, the client still needs an appropriate token. Never share one broad admin token across all agents just because mTLS is enabled.

### 14.3. Direct mTLS on InfluxDB OSS 1.13.1+

Starting in InfluxDB OSS 1.13.1, the HTTP service can request and verify client certificates. Example configuration in `influxdb.conf`:

~~~toml
[http]
  bind-address = "127.0.0.1:8086"
  auth-enabled = true
  https-enabled = true
  https-certificate = "/etc/ssl/influxdb/server-fullchain.pem"
  https-private-key = "/etc/ssl/influxdb/server.key"
  https-client-auth-type = "RequireAndVerifyClientCert"
  https-client-ca = { paths = ["/etc/ssl/influxdb/telegraf-client-ca.pem"], include-system = false }
~~~

`https-client-auth-type` supports modes such as `NoClientCert`, `RequestClientCert`, `RequireAnyClientCert`, `VerifyClientCertIfGiven`, and `RequireAndVerifyClientCert`. Production normally uses the mode that requires and verifies client certificates. `https-client-ca` specifies the CA pool allowed to sign client certificates.

Apply these options only on OSS 1.13.1+; do not copy them into older 1.x configs where the release does not support them. InfluxDB OSS 2.x and InfluxDB 3 Core have their own server TLS certificate/key settings, without the same set of HTTP listener mTLS options in current OSS docs. For those two generations, implement mTLS at a reverse proxy/load balancer if client certificates must be enforced.

### 14.4. InfluxDB Enterprise Node-to-Node mTLS

In Enterprise 1.x, configure meta/data TLS separately per cluster flow. Data nodes have options such as `meta-client-certificate`, `meta-root-ca`, `https-client-certificate`, `https-client-auth-type`, and `https-client-ca` according to connection role. Consult the exact meta/data node configuration docs for your release; never use Telegraf client certificates in place of cluster node certificates.

If a proxy forwards client certificate identity in an HTTP header for backend consumption, trust that header only when:

- The proxy strips any client-supplied header of the same name before setting the internal header.
- The backend cannot be reached directly from the client network.
- The proxy is the sole source allowed to send requests to the backend.
- The identity → permission mapping is explicit, tested, and securely logged.

Do not assume InfluxDB OSS 2.x or InfluxDB 3 Core offers the same native HTTP listener client-certificate enforcement options as NGINX. Verify docs for the exact release; if mTLS is required at the edge, deploy it on a reverse proxy/load balancer. InfluxDB Enterprise 1.x provides separate mTLS features for node-to-node communication.

## 15. Network Access Restrictions and Bind Addresses

TLS protects the content of permitted connections; firewalls and bind addresses determine who can open connections in the first place. Never replace a firewall with certificates, and never replace tokens with an IP allowlist.

### 15.1. Bind Only to Necessary Interfaces

| Generation | Default/Common Listener | Suggestion with Same-Host Proxy |
|---|---|---|
| InfluxDB OSS 1.x | HTTP API `:8086` | `127.0.0.1:8086` |
| InfluxDB OSS 2.x | HTTP API `:8086` | `127.0.0.1:8086` |
| InfluxDB 3 Core | `--http-bind` defaults to `0.0.0.0:8181` | `--http-bind 127.0.0.1:8181` |
| InfluxDB 3 Explorer container | Container-internal HTTP, typically `8080` | Publish host `127.0.0.1:8888:8080` |

If clients on other hosts connect directly, bind to the appropriate private IP and use a firewall allowing only necessary CIDRs. Binding `0.0.0.0` means the listener accepts connections on every interface; while it does not by itself open a firewall, it increases exposure risk if another rule permits access.

### 15.2. Network Flow Matrix

| Source | Destination | Port/Service | Policy |
|---|---|---|---|
| Telegraf subnet | InfluxDB HTTPS or proxy | `443` or `8086` HTTPS | Allow only agent subnets that need to write |
| Java applications | InfluxDB HTTPS or proxy | `443` or `8086` HTTPS | Allow only application subnets |
| Admin workstation/VPN | Admin proxy/UI/API | `443` | Allow only VPN or management network |
| Reverse proxy | InfluxDB upstream | `8086` (v1/v2) or `8181` (v3) | Allow only the proxy's IP/interface |
| Backup host | InfluxDB 1.x remote backup/restore | `8088` | Allow only the backup host if genuinely needed |
| Local Explorer | InfluxDB 3 Core | `8181` | Prefer private Docker network or loopback |
| Operator | InfluxDB 3 token recovery | `8182` when enabled | Loopback/temporary management network, never public |

Ports in the table reflect defaults/common values per product, not an exhaustive list for every Enterprise cluster. Map all API, replication, meta/data, backup, monitoring, and object-store flows for your topology before writing firewall rules.

### 15.3. Segmenting Subnets by Role

A typical deployment can separate:

- **Ingest subnet:** Telegraf, collectors, and gateways allowed only to write to ingest endpoints.
- **Application subnet:** Java services and API consumers allowed only to reach needed endpoints.
- **Database subnet:** InfluxDB nodes, accepting no direct connections from the Internet.
- **Management subnet:** bastions, admin workstations, backup hosts, and monitoring.
- **Proxy/DMZ subnet:** reverse proxies/load balancers accepting HTTPS from permitted clients.

Default policy is deny, then allow only exact required sources/destinations/ports. Do not open the entire database subnet to every internal subnet merely because the network is called "private".

### 15.4. Restricting Outbound/Egress Traffic

InfluxDB and supporting components may require outbound connections to notification endpoints, object storage, identity providers, or configured URLs. Allow only required hostnames/CIDRs/ports. Egress firewalls reduce the chance that a query/template/notification configuration is abused to reach unrelated internal services.

InfluxDB OSS 2.10 and later include hardening options; private IP validation blocks certain HTTP requests triggered by Flux functions, template fetching, and notification endpoints if the URL resolves to a private IP. This reduces the risk of accidental or malicious calls to internal services. If the system requires legitimate requests to private IPs, carefully read the hardening option's impact and consider egress firewalls to restrict destination hosts rather than opening unconstrained outbound access.

## 16. Docker, Kubernetes, and Cloud Networking

### 16.1. Docker Port Publishing

When publishing a container port without specifying a host IP, Docker can bind the port on every interface. Example:

~~~bash
# Unconstrained host interface: can publish on all interfaces.
docker run -p 8181:8181 influxdb:3-core influxdb3 serve \
  --node-id node0 --object-store file --data-dir /var/lib/influxdb3/data
~~~

This only illustrates publishing on all interfaces; it is not a safe production bootstrap command. In InfluxDB 3 Core, before creating the first admin token, the token bootstrap endpoint requires no authentication; never run this wide mapping on a network-reachable host.

If access is needed only from the host:

~~~bash
docker run --name influxdb3-core -p 127.0.0.1:8181:8181 influxdb:3-core influxdb3 serve \
  --node-id node0 --object-store file --data-dir /var/lib/influxdb3/data
~~~

Create the admin token via `docker exec -it influxdb3-core influxdb3 create token --admin` while the container runs. Change the host mapping for remote access only after the token is created and securely saved.

If the reverse proxy and InfluxDB share a Docker network, it is better for the proxy to reach the container by service/container name without publishing the database port to the host at all. When publishing is mandatory, bind to a specific interface and verify the firewall.

### 16.2. Illustrative Docker Compose

~~~yaml
services:
  influxdb3:
    image: influxdb:3-core
    command:
      - influxdb3
      - serve
      - --node-id
      - node0
      - --object-store
      - file
      - --data-dir
      - /var/lib/influxdb3/data
      - --http-bind
      - 0.0.0.0:8181
      - --tls-cert
      - /run/secrets/influxdb_cert
      - --tls-key
      - /run/secrets/influxdb_key
    expose:
      - "8181"
    networks:
      - telemetry_private
    secrets:
      - influxdb_cert
      - influxdb_key
    volumes:
      - ./data:/var/lib/influxdb3/data

  proxy:
    image: nginx:stable
    ports:
      - "127.0.0.1:443:443"
    networks:
      - telemetry_private
      - proxy_edge

networks:
  telemetry_private:
    internal: true
  proxy_edge:
    driver: bridge

secrets:
  influxdb_cert:
    file: ./pki/server.crt
  influxdb_key:
    file: ./pki/server.key
~~~

This is a structural example illustrating network isolation and secret mounts, not a complete production file. Because InfluxDB 3 Core enables TLS in this example, NGINX must use an HTTPS upstream following Section 13.2, with the backend SAN matching the service hostname and the backend CA trusted. Proxy NGINX configuration and certificate/key mounts must be added for your specific environment. The example publishes the proxy only on loopback; if users on other hosts need access, bind the proxy to a specific interface and restrict with a firewall. The private network lets the proxy talk to the database without publishing the database port to the host.

The InfluxDB 3 Core Docker image runs as a non-root user. With bind-mounted data, prepare the host directory with write permissions for UID/GID 1500 per the installation instructions for your release. In this example, create the data directory before startup and grant minimal permissions to the container user.

### 16.3. Kubernetes

In Kubernetes:

- Use `ClusterIP` for internal InfluxDB services.
- Use `LoadBalancer`/`Ingress` only when external network access is required; configure TLS and authentication at the ingress or InfluxDB.
- Use `NetworkPolicy` to restrict which pods can access InfluxDB ports.
- Mount certificates/private keys from `Secret`; restrict RBAC on who can read Secrets.
- Never place tokens or private keys in a `ConfigMap`.
- If TLS terminates at the ingress, explicitly define whether ingress → pod uses TLS or HTTP and secure that network segment accordingly.

### 16.4. Cloud Security Groups and Private Endpoints

For cloud VMs/containers, use security groups/firewall rules restricting sources by subnet or security group identity. Prefer private endpoints/private networks for the database and expose only reverse proxies/load balancers to user networks.

With InfluxDB Cloud, HTTPS endpoints are managed by the provider; the organization must still control outbound policies, secrets/tokens, client trust, and access policies. Never open inbound database ports unless required by the Cloud service.

### 16.5. Explorer and Preconfigured Tokens

If Explorer has a preconfigured token, access to Explorer can effectively equate to exercising that token's permissions. Use least-privilege tokens, require sign-in if the product supports it, bind locally/privately, and place an authenticating proxy in front for remote access. Never expose Explorer publicly just because the main InfluxDB API is protected.

## 17. Testing TLS from Clients and Real Networks

Do not test only by hitting `localhost` on the server itself. Production clients may encounter different DNS, proxies, routes, CA stores, and firewalls. Test from at least one host in each group: Telegraf, applications, admin, and proxy.

### 17.1. Verifying Chain and Hostname with OpenSSL

~~~bash
openssl s_client \
  -connect influxdb.prod.internal:8086 \
  -servername influxdb.prod.internal \
  -CAfile /etc/ssl/influxdb/internal-root-ca.pem \
  -verify_return_error \
  -verify_hostname influxdb.prod.internal \
  </dev/null
~~~

Successful verification typically reports `verify return code: 0 (ok)`. Check the negotiated TLS version and certificate chain in the output. If using a proxy, run separate checks against the proxy endpoint and against the upstream endpoint from the proxy host.

### 17.2. Verifying the HTTP API over HTTPS

For InfluxDB 2.x:

~~~bash
curl --cacert /etc/ssl/influxdb/internal-root-ca.pem \
  --verbose \
  https://influxdb.prod.internal:8086/api/v2/ping
~~~

When testing a proxy endpoint:

~~~bash
curl --cacert /etc/ssl/influxdb/internal-root-ca.pem \
  --verbose \
  https://influxdb.example.internal/api/v2/ping
~~~

A successful TLS handshake followed by HTTP 401/403 can still confirm the TLS path works; check token/authorization separately. Conversely, HTTP 200 from an endpoint does not prove the client properly verified the certificate if the command disabled verification.

### 17.3. Checking Listeners and Firewalls

On Linux, verify the process is listening on the expected interface/port:

~~~bash
sudo ss -lntp
~~~

Check from a client machine:

~~~powershell
Test-NetConnection influxdb.example.internal -Port 443
Test-NetConnection influxdb.prod.internal -Port 8086
~~~

TCP reachability only confirms the network path/open port; it does not verify TLS certificates or API authorization. Follow up with OpenSSL/cURL using CA trust and test the API.

### 17.4. Testing from an Actual Telegraf Instance

After configuring `tls_ca`, start Telegraf in staging under its real service account and inspect output plugin logs to verify connectivity to the endpoint. If Telegraf runs under a service account, confirm that account can read the CA/client key files. Verify DNS resolution and hostname SAN from inside the Telegraf container/host itself, not just from an admin workstation.

## 18. Rotating and Operating Certificates

Certificates are lifecycle-managed assets. Never wait until a certificate expires to replace it.

### 18.1. Server Certificate Rotation Procedure

1. Check expiration date, SANs, issuer, chain, and algorithm of the current certificate.
2. Generate a new CSR/certificate with SANs matching the exact hostnames/IPs clients actually use.
3. If changing CAs, distribute the new CA to proxy, Telegraf, JVM, CLI, and monitoring trust stores **before** switching the server certificate.
4. Place the new certificate chain and private key into the secret store/volume mount with minimal permissions.
5. Update the InfluxDB or reverse proxy configuration depending on where TLS terminates.
6. Restart/reload as required by the version/service. Do not assume every InfluxDB version automatically reloads certificates when files change.
   InfluxDB OSS 1.x supports reloading TLS certificates via `SIGHUP` starting in v1.12.3; verify the exact release and service manager before relying on it. NGINX can reload after `nginx -t` succeeds.
7. Verify from the proxy and each client type using OpenSSL/cURL/Telegraf.
8. Once all clients trust the new chain, revoke/remove the old certificate and old CA per policy.

### 18.2. Client Certificate Rotation with mTLS

Issue new client certificates before revoking old ones. If the proxy trusts a client CA, you can establish an overlap window trusting both old and new CAs, update Telegraf agents, verify connections, and then narrow the trust list. Do not share one client private key across the entire fleet when individual identities can be issued per agent or agent group.

### 18.3. Monitoring Expiry and Changes

Monitor:

- Days remaining until certificate expiry.
- Which certificates are nearing expiry on each hostname.
- Which CA/intermediate certificates are nearing expiry.
- Which clients still rely on an old CA/certificate.
- TLS handshake results after every deployment/rotation.

Set expiry alerts early enough to reissue and update clients across all networks. Maintain audit records for certificate issuance, replacement, and revocation; never store private keys in audit logs.

## 19. Diagnosing TLS, Proxy, and Network Errors

| Symptom | Common Cause | Where to Check |
|---|---|---|
| `certificate signed by unknown authority` | Client does not trust root/intermediate CA | Install proper CA bundle in OS/JVM/Telegraf/proxy |
| `certificate is valid for X, not Y` | URL hostname/IP does not match SAN | Use a hostname in SAN or issue a certificate with the right SAN |
| `certificate has expired` | Certificate expired | Issue a new certificate; check clocks and renewal process |
| `certificate is not yet valid` | Client/server clock skew or `Not Before` in the future | Check NTP/time sync and certificate validity dates |
| `bad certificate` in TLS handshake | Client certificate untrusted or wrong EKU/chain | Check mTLS CA, client cert, and key |
| `no shared cipher` or protocol version alert | TLS min version/cipher sets do not overlap | Compare client, proxy, and InfluxDB policies |
| `connection refused` | Service not listening on IP/port or service stopped | Check bind address, process, and port |
| TCP timeout | Firewall, route, security group, or DNS | Test from client host, proxy, and network ACLs |
| NGINX `502 Bad Gateway` | Upstream unreachable, wrong scheme/port, or backend cert error | Check `proxy_pass`, upstream listener, CA, and SAN |
| HTTP `413 Request Entity Too Large` | Proxy request body limit too small | Adjust `client_max_body_size` for valid batch sizes |
| HTTP `504 Gateway Timeout` | Proxy timeout lower than query/write duration | Tune bounded timeout; investigate query/server latency |
| Works on `localhost` but fails from other hosts | Bound to loopback or firewall blocks remote traffic | Check listener IP, firewall, and routing |
| Container reachable locally, yet external hosts can also connect | Docker published port on `0.0.0.0` or different firewall rule | Check port mappings and test firewall from an external host |
| TLS succeeds, yet API returns 401/403 | Wrong token/user or API permissions | Check auth/token scope separately from TLS |
| Only one Telegraf agent fails | CA file permissions, DNS/SAN, or local client clock | Check from that exact host/container and service account |

### 19.1. SAN Errors When Connecting by IP

A common mistake is a certificate having only a DNS SAN while Telegraf or a scraper connects by IP. For example:

~~~text
URL: https://10.20.4.15:8086
Certificate SAN: DNS:influxdb.prod.internal
~~~

The client cannot infer that the IP corresponds to the hostname in the SAN. Change the URL to the matching DNS name or issue a new certificate with an IP SAN; never bypass verification to hide a configuration mistake.

### 19.2. Distinguishing TLS Errors from HTTP Errors

- TLS handshake failure: check chain, SAN, key, protocol/cipher, SNI, and validity dates.
- TLS succeeds, HTTP 401/403: check tokens, users, and authorization.
- HTTP 413: check proxy/server body size limits.
- HTTP 429/5xx: check rate limits, capacity, and backend health.
- HTTP 502/504: check upstream connectivity, scheme, timeouts, and proxy logs.

Never change TLS, tokens, firewalls, and proxy settings simultaneously in one debugging step. Change one layer at a time, preserving logs and repeatable tests.

## 20. Hands-On Exercise: Protecting InfluxDB 2.x Behind a Reverse Proxy

Goal: Telegraf and applications access only the HTTPS endpoint on the proxy; InfluxDB OSS 2.x listens only on loopback.

### Step 1 — Prepare the Certificate

Generate or obtain a certificate from an appropriate CA for hostname `influxdb.example.internal`. The certificate must include this DNS SAN; prepare the full chain and separate private key. Install the root CA into the trust stores of Telegraf and application hosts.

### Step 2 — Bind InfluxDB to Loopback

Start InfluxDB 2.x with a loopback HTTP bind address:

~~~bash
influxd --http-bind-address="127.0.0.1:8086"
~~~

In this example, TLS terminates at NGINX. Do not publish `8086` to the network; firewalls must also block connections from client subnets to the upstream port.

### Step 3 — Configure NGINX

Create the HTTPS virtual host per Section 13.1, using the certificate for `influxdb.example.internal`, proxying to `127.0.0.1:8086` with appropriate request body limits/timeouts.

Check syntax before reloading:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

### Step 4 — Test from a Client

~~~bash
curl --cacert /etc/ssl/certs/company-root-ca.pem \
  https://influxdb.example.internal/api/v2/ping
~~~

Confirm hostname, chain, and TLS handshake succeed. If the API requires tokens, run authenticated requests to verify read/write permissions.

### Step 5 — Configure Telegraf

Set the output URL to `https://influxdb.example.internal`, configure a token with write permission on the right bucket, and set `tls_ca` pointing to the CA bundle. Keep `insecure_skip_verify=false`. Restart/reload Telegraf per procedure and inspect logs.

### Step 6 — Verify Network Restrictions

- From the Telegraf host: HTTPS access to proxy port 443 succeeds.
- From the Telegraf host: direct access to `influxdb-host:8086` fails.
- From the admin subnet: proxy access succeeds per allowlist.
- From unauthorized subnets: proxy/database ports are unreachable.
- On the InfluxDB host: the upstream listener binds only to loopback.

### Step 7 — Test Rotation on Staging

Replace the proxy certificate with a new certificate from the same CA, reload NGINX, and verify clients succeed without disabling verification. If changing CAs, distribute the new CA to clients before swapping the server certificate.

## 21. Self-Assessment Questions

1. Which connection properties does TLS protect?  
   **Answer:** Confidentiality and integrity; when the client verifies the certificate, TLS also authenticates server identity.

2. Why must a certificate have a SAN matching the hostname?  
   **Answer:** Modern clients verify hostname/IP against Subject Alternative Names; certificates without a matching SAN are rejected.

3. Does TLS termination at a reverse proxy encrypt the proxy-to-InfluxDB segment?  
   **Answer:** Not if the proxy uses an HTTP upstream. To encrypt that segment, use an HTTPS upstream and verify the backend certificate.

4. What is `tls_ca` used for in Telegraf?  
   **Answer:** Supplies the CA bundle so Telegraf can verify the server certificate.

5. When does Telegraf need `tls_cert` and `tls_key`?  
   **Answer:** When the server/proxy requires a client certificate, such as with mTLS.

6. Why is `insecure_skip_verify=true` unsuitable for production?  
   **Answer:** The client skips chain/hostname verification, losing server authentication and exposing traffic to machine-in-the-middle attacks.

7. When must port 8088 be restricted?  
   **Answer:** InfluxDB OSS 1.x remote backup/restore; open it only to designated backup hosts or administrative subnets.

8. What is the default `--http-bind` of InfluxDB 3 Core?  
   **Answer:** `0.0.0.0:8181`; specify an explicit interface if you do not want the listener accepting connections on all interfaces.

9. Does mTLS replace InfluxDB tokens/authorization?  
   **Answer:** No. mTLS authenticates the client at the connection layer; API authorization still determines data permissions.

10. Why must Docker port publishing be tested from another host?  
    **Answer:** Docker can add its own firewall/NAT rules and publish ports across all interfaces even when the host firewall appears restrictive.

## 22. Pre-Production Endpoint Checklist

- [ ] Identified the exact InfluxDB version and TLS termination point.
- [ ] Enabled HTTPS for all client traffic traversing untrusted networks.
- [ ] Certificate SANs match the hostnames/IPs clients actually use.
- [ ] Certificate chain is complete and clients trust the right CA.
- [ ] Private keys are stored in a secret store/volume with minimal read permissions.
- [ ] Minimum TLS version is 1.2 or 1.3 per tested compatibility.
- [ ] InfluxDB authentication remains enabled; tokens/users have least privilege.
- [ ] Reverse proxy preserves API paths/methods/query strings.
- [ ] If upstream crosses a network, proxy verifies the backend certificate over HTTPS.
- [ ] `Authorization` headers, tokens, or sensitive payloads are not logged.
- [ ] Proxy body size limits and timeouts match valid batches/queries.
- [ ] Database listener binds only to required interfaces, not all interfaces unnecessarily.
- [ ] Firewalls/security groups allow only required sources/subnets.
- [ ] Backup/restore and token recovery ports are open only to required admin flows.
- [ ] Docker/Kubernetes port publishing and `NetworkPolicy` have been verified.
- [ ] Telegraf/JVM/CLI trust stores have the needed CA; verification is not disabled.
- [ ] If using mTLS, client CAs, client certs/keys, and rotation are managed separately.
- [ ] Certificate expiry alerts and a rotation schedule are in place.
- [ ] Tested from real client hosts, not only from `localhost`.
- [ ] Distinguished TLS errors from HTTP authentication, proxy, and firewall errors.

## 23. Official References

1. [Enable TLS encryption — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/admin/security/enable-tls/).
2. [InfluxDB OSS v2 configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/).
3. [Enable security and hardening features — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/admin/security/enable-hardening/).
4. [Manage security and authorization — InfluxDB OSS v2](https://docs.influxdata.com/influxdb/v2/admin/security/).
5. [Configure InfluxDB OSS — InfluxDB 1.x](https://docs.influxdata.com/influxdb/v1/administration/config/).
6. [Enable HTTPS with InfluxDB — InfluxDB OSS v1](https://docs.influxdata.com/influxdb/v1/administration/https_setup/).
7. [Manage InfluxDB security — InfluxDB OSS v1](https://docs.influxdata.com/influxdb/v1/administration/security/).
8. [InfluxDB 3 Core configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
9. [Set up InfluxDB 3 Core and Docker network publishing](https://docs.influxdata.com/influxdb3/core/get-started/setup/).
10. [Network exposure and access control — InfluxDB 3 Explorer](https://docs.influxdata.com/influxdb3/explorer/install/docker/).
11. [Configure TLS for Telegraf plugins](https://docs.influxdata.com/telegraf/v1/configuration/tls/).
12. [Telegraf InfluxDB v2 output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/).
13. [InfluxDB 3 CLI show databases and TLS options](https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/show/databases/).
14. [InfluxDB 1.x CLI TLS options](https://docs.influxdata.com/influxdb/v1/tools/shell/).
15. [InfluxDB OSS v1 release notes — mTLS support in v1.13.1](https://docs.influxdata.com/influxdb/v1/about_the_project/releasenotes-changelog/).
16. [InfluxDB Enterprise v1 data node TLS and mTLS configuration](https://docs.influxdata.com/enterprise_influxdb/v1/administration/configure/config-data-nodes/).
17. [NGINX proxy module — upstream TLS verification](https://nginx.org/en/docs/http/ngx_http_proxy_module.html).

**Closing note:** Securing InfluxDB requires simultaneously verifying certificates, encrypting every network hop, restricting interfaces/ports, and keeping authentication/authorization active. When using a reverse proxy, clearly define TLS termination and the upstream scheme; for Telegraf/Java, install the CA into the trust store and keep verification enabled. Bind the database to private interfaces, open only required endpoints to exact subnets, and verify connectivity from real clients after every certificate or firewall change.
