# Troubleshooting Certificate, Redirect, and Authentication Errors Behind a Reverse Proxy

Sonatype Nexus Repository is commonly placed behind a reverse proxy to provide a stable HTTPS hostname for the admin UI, Maven, npm, Docker, and CI/CD pipelines. The reverse proxy can terminate TLS, forward requests to Nexus, normalize hostname/port, and integrate with centralized authentication. When settings diverge, clients may hit certificate errors, get redirected to HTTP or an internal port, fall into login loops, receive `401 Unauthorized`/`403 Forbidden`, or experience artifact upload timeouts.

These issues usually relate to one of three distinct paths: TLS from client to reverse proxy, request/response between reverse proxy and Nexus, and outbound TLS from Nexus to remote repositories or identity providers. A valid certificate on the reverse proxy does not mean Nexus trusts upstream certificates; a request reaching Nexus does not mean Nexus knows the public URL clients are using.

After this lesson, learners can:

- Distinguish TLS termination, TLS re-encryption, and direct HTTPS on Nexus.
- Inspect certificate chains, hostname/SAN, SNI, and trust stores along the right connection direction.
- Configure forwarded headers, hostname, port, and context path to prevent wrong redirects or redirect loops.
- Diagnose authentication failures when a reverse proxy forwards Basic/Bearer tokens, cookies, or SSO identities.
- Protect Remote User Token (RUT) against spoofed headers and restrict direct backend access.
- Handle format-specific quirks with npm scoped packages, Docker registries, large uploads, and Nexus version changes.

## 1. Request Flow and TLS Layers

A typical deployment has a reverse proxy listening on HTTPS port 443 and forwarding requests to Nexus on internal HTTP port 8081.

```mermaid
flowchart LR
  C[Developer / CI/CD client]
  RP[Reverse proxy\nTLS certificate + routing + auth]
  N[Nexus Repository\nHTTP 8081 or HTTPS backend]
  U[Remote repositories\nHTTPS]
  IDP[Identity Provider / LDAP / SSO]
  C -->|HTTPS :443| RP
  RP -->|Internal HTTP or HTTPS| N
  N -->|HTTPS outbound| U
  RP -. user authentication .-> IDP
  N -. LDAP / OIDC / SAML per config .-> IDP
```

| Connection Path | Where Certificates Are Verified | Configuration to Check |
|---|---|---|
| Client → reverse proxy | Browser, Maven/JVM, npm/Node.js, Docker daemon, or client OS verifies the public endpoint certificate | Proxy certificate/key, full chain, SAN, SNI, DNS, and client trust store |
| Reverse proxy → Nexus | Proxy verifies backend certificate if using HTTPS; if using HTTP, TLS does not protect this hop | Backend protocol/port, proxy trust CA, firewall, and network boundary |
| Nexus → remote repository | Nexus JVM/runtime verifies remote or TLS-intercepting proxy certificate | Settings → SSL Certificates, outbound HTTP/HTTPS proxy, DNS, and certificate chain |
| Reverse proxy/Nexus → identity provider | Whichever component initiates HTTPS verifies the IdP certificate | That component's trust store, redirect URI, DNS, and SSO configuration |

Do not lump all of these under "Nexus SSL error." Before changing certificates, identify which client reports the error, which hostname is being verified, and which connection hop fails.

## 2. Choosing an HTTPS Deployment Model

### 2.1. TLS Termination at the Reverse Proxy

With TLS termination, the reverse proxy accepts HTTPS from clients, decrypts the request, and forwards it to Nexus. Nexus can listen over HTTP on its default internal port 8081. Responses return from Nexus over internal HTTP, and the proxy re-encrypts them to HTTPS for the client.

Sonatype recommends placing a reverse proxy in front of Nexus in many self-hosted deployments. The proxy manages certificates, exposes standard port 443, shields Nexus from direct access, and distributes requests in HA topologies. It also centralizes certificate renewals in one place instead of maintaining keystores on every Nexus instance.

If the proxy and Nexus reside on the same host or within a tightly controlled private network, internal HTTP may be acceptable under your organization's threat model. If traffic traverses untrusted networks, shared segments, or separate data centers, consider TLS re-encryption from proxy to Nexus. Either way, firewall rules must restrict the backend port so only the reverse proxy or load balancer can connect.

### 2.2. TLS Re-Encryption

With TLS re-encryption, clients connect via HTTPS to the reverse proxy, and the proxy establishes a separate HTTPS connection to Nexus. The two hops can use different certificates. The proxy must trust the CA signing the backend certificate and verify the backend hostname per configuration. Disabling certificate or hostname verification on the proxy just to "make errors go away" removes server authentication on the internal hop.

### 2.3. Direct HTTPS on Nexus

Nexus can also serve HTTPS directly via Jetty using a keystore and HTTPS connector. This differs from TLS termination at a reverse proxy. Sonatype notes that starting with Nexus Repository 3.81.0, the product migrated from Jetty 9 to Jetty 12; deployments with Jetty customizations or direct HTTPS must follow upgrade instructions for their exact version. For production environments already standardized on reverse proxies, keep certificates at the proxy layer if that is the chosen, supported architecture.

## 3. Configuring a Reverse Proxy for an HTTPS Hostname

Before configuring, agree on one public URL, e.g., `https://repo.example.com`. DNS must point to the reverse proxy/load balancer. Nexus can continue listening on `http://127.0.0.1:8081` or a backend address reachable only from the proxy.

### 3.1. NGINX Root-Path Example

The example below illustrates TLS termination on NGINX forwarding to Nexus on port 8081. Replace hostname, certificate paths, and backend address for your environment.

```nginx
server {
    listen 80;
    server_name repo.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name repo.example.com;

    ssl_certificate     /etc/nginx/tls/repo-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/repo.key;

    # Artifacts can be large; tune according to organizational upload limits.
    client_max_body_size 1g;
    proxy_read_timeout 300s;
    proxy_send_timeout 300s;
    proxy_request_buffering off;
    proxy_buffering off;

    location / {
        proxy_pass http://127.0.0.1:8081;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;
    }
}
```

Key settings to understand:

- `Host` preserves the hostname used by the client.
- `X-Forwarded-Host`, `X-Forwarded-Proto`, and `X-Forwarded-Port` describe the external URL where the reverse proxy received the request.
- `X-Forwarded-For` helps the backend record the client address chain through proxies; trust only hops belonging to trusted proxies.
- `client_max_body_size`, `proxy_read_timeout`, and `proxy_send_timeout` must accommodate large artifacts and upload/download durations.
- `proxy_request_buffering off` and `proxy_buffering off` can help with large file streaming; verify resource impact and operational requirements before broad rollout.

Never trust `X-Forwarded-*` headers supplied by external clients verbatim. The reverse proxy at the trust boundary must overwrite or normalize these headers based on the actual connection; otherwise, clients can spoof the hostname, scheme, or IP recorded by the backend.

### 3.2. Apache HTTP Server Example

Basic example for TLS termination on Apache:

```apache
ProxyRequests Off
ProxyPreserveHost On

<VirtualHost *:443>
    ServerName repo.example.com

    SSLEngine on
    SSLCertificateFile /etc/pki/tls/certs/repo-fullchain.pem
    SSLCertificateKeyFile /etc/pki/tls/private/repo.key

    AllowEncodedSlashes NoDecode
    ProxyTimeout 300

    ProxyPass / http://127.0.0.1:8081/ nocanon
    ProxyPassReverse / http://127.0.0.1:8081/

    RequestHeader set X-Forwarded-Proto "https"
    RequestHeader set X-Forwarded-Port "443"
</VirtualHost>
```

`AllowEncodedSlashes NoDecode` and `nocanon` are especially important for npm scoped packages because scoped package URLs contain encoded slashes. If Apache rejects or prematurely decodes encoded slashes, npm requests can fail with 400/404 even though the package exists.

This is a minimal sample, not a complete production config. Enable required Apache modules and configure access/error logging, connection limits, TLS policy, proxy headers, health checks, and firewalls for your environment. Never enable `ProxyRequests On`, as that can turn Apache into an unintended open forward proxy.

### 3.3. Checking Forwarded Headers in Nexus

When Nexus runs behind a reverse proxy, the **HTTP Forwarded Headers capability must be enabled** so Nexus uses origin details forwarded by the proxy. If the capability is disabled, Nexus may construct URLs using the internal HTTP connection/port rather than the public HTTPS URL.

Check in the admin UI according to your version. After changing forwarded headers, inspect `Location` in redirect responses, generated links, and URLs returned to clients. Do not work around this by rewriting URLs on every client when the root cause is the origin metadata sent by the proxy.

## 4. Troubleshooting TLS Certificate Errors

### 4.1. Invalid Certificate on the Reverse Proxy

Common client-side errors include:

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `NET::ERR_CERT_AUTHORITY_INVALID` or `unable to get local issuer certificate` | Client does not trust the root/intermediate CA or proxy sends only the leaf certificate | Check full chain, CA trust on client, and certificate chain presented by server |
| Hostname mismatch | SAN omits the client's hostname; accessed by IP or another alias | Check SAN and DNS; connect using a hostname covered by the certificate |
| Certificate expired / not yet valid | Expired certificate or clock skew | Check `Not Before`, `Not After`, NTP, and renewal schedule |
| Wrong certificate served in multi-host setup | Misconfigured SNI, virtual host, or default certificate | Check `server_name`, SNI, and certificate returned per hostname |
| One client trusts the cert while another does not | Different trust stores across OS, JVM, Node.js, Docker daemon, or containers | Check the trust store of the exact process downloading artifacts |

Public certificates need a Subject Alternative Name (SAN) matching the hostname. Reverse proxies should serve the complete intermediate chain required by clients. Never use TLS-verification bypasses such as `curl -k`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, or Maven trust-all flags in production. You may use skip-verify flags in a single controlled diagnostic probe to confirm whether the issue lies in the trust chain, but always restore verification afterward.

Inspect the certificate actually presented by the server:

```bash
openssl s_client \
  -connect repo.example.com:443 \
  -servername repo.example.com \
  -showcerts </dev/null
```

Examine issuer, subject, validity dates, and certificate chain. The `-servername` option sends SNI; omitting SNI can cause the server to return the default certificate of a different virtual host.

### 4.2. Nexus Does Not Trust a Remote HTTPS Repository's Certificate

This is an outbound TLS failure. For instance, a proxy repository accesses `https://packages.example.net`, where upstream uses a certificate issued by an internal CA. The certificate on Nexus's reverse proxy has nothing to do with this trust decision: Nexus's own JVM/runtime must trust the CA that signed the upstream certificate.

In Nexus Repository, go to **Settings → SSL Certificates** and add the certificate by loading it from the server or supplying PEM. Carefully inspect Subject, Issuer, and certificate chain before adding. The operator needs appropriate privileges to manage the trust store. Afterward, retry the request via the proxy repository and check outbound logs.

If your organization uses a TLS-intercepting proxy, Nexus may see a certificate generated by that proxy's CA instead of the remote's original certificate. In that case, configure the outbound HTTP/HTTPS proxy under **Settings → HTTP** and trust the proxy's CA in Nexus's trust store. Adding a leaf certificate temporarily can cause recurring outages when certificates rotate; prefer trusting the appropriate internal CA per security policy.

### 4.3. Impact of Nexus Upgrades

Starting with Nexus Repository 3.87.0, the product uses a bundled Java 21 runtime, and custom trust stores from an older Java runtime are not automatically carried over. If your environment previously imported CAs into the Java trust store for remote repositories, LDAP, or SAML, ensure those CAs are reconfigured for the new runtime. Likewise, from 3.81.0, Jetty 12 changes can affect direct HTTPS deployments or custom Jetty configs. Before upgrading, inventory all certificates and test both inbound and outbound TLS in staging.

## 5. Handling Wrong Redirects and Redirect Loops

A reverse proxy terminates HTTPS and forwards HTTP to Nexus. If Nexus does not receive metadata indicating the original request was HTTPS, the application may generate redirects to an HTTP URL or internal hostname/port. The proxy then redirects HTTP back to HTTPS, creating a loop:

```mermaid
sequenceDiagram
  participant C as Client
  participant P as Reverse proxy
  participant N as Nexus
  C->>P: HTTPS GET /repository/maven-public
  P->>N: HTTP GET (original scheme not forwarded properly)
  N-->>P: 302 Location: http://repo.example.com/...
  P-->>C: Redirect to HTTP
  C->>P: HTTP GET
  P-->>C: 301 Redirect to HTTPS
  Note over C,N: Client repeats the loop
```

Inspect the `Location` response header and answer these questions:

1. Is the scheme in `Location` `https` or `http`?
2. Is the hostname `repo.example.com`, or does it leak `localhost`, a backend hostname, or an internal IP?
3. Is the port 443, or does it leak 8081/8443 or another backend port?
4. Is the path duplicated (`/nexus/nexus`), missing `/nexus`, or missing `/repository/...`?
5. Is the HTTP Forwarded Headers capability enabled in Nexus?
6. Does the reverse proxy overwrite `Host`, `X-Forwarded-Host`, `X-Forwarded-Proto`, and `X-Forwarded-Port` to match the public URL?

### 5.1. Distinguish Base URL and Context Path

Two settings are frequently confused:

- **Base URL capability** defines the address Nexus uses when constructing absolute URLs in email notifications. It is not a general-purpose fix for all redirects or a substitute for forwarded headers.
- **Application context path** is the URL path after the hostname. By default Nexus runs at root `/`. If the public URL should be `https://repo.example.com/nexus/`, set `nexus-context-path=/nexus` in `$data-dir/etc/nexus.properties` and configure the reverse proxy to forward the same `/nexus` path to the backend.

If the reverse proxy exposes Nexus under a custom context path, do not just rewrite the path at the proxy while forgetting to set Nexus's context path. Both layers must agree on the same path. For SSO, Sonatype also requires the context path on the reverse proxy and Nexus to match so host headers are accepted during login flows.

### 5.2. Checking HTTP and HTTPS Redirects

Perform HTTP→HTTPS redirects only at the edge reverse proxy or load balancer. Backend Nexus can simply listen on internal HTTP. Do not configure an additional HTTPS redirect at the backend without ensuring forwarded schemes are recognized; otherwise, proxy and backend can bounce redirects back and forth.

When chaining multiple proxies (e.g., CDN → load balancer → NGINX → Nexus), determine which layer terminates TLS and which layer sets forwarded headers. Do not let each hop append conflicting values or trust client-supplied headers. Normalize headers at the trust boundary, then preserve them across internal hops.

## 6. Handling Authentication Errors Behind a Reverse Proxy

### 6.1. Nexus Authenticates Users Directly

This is the standard model: the reverse proxy simply forwards requests, while Nexus handles authentication using local users, LDAP, SAML, OIDC, user tokens, or configured realms. The proxy must preserve HTTP method, path, query string, request body, and required auth headers.

When encountering `401 Unauthorized`, check:

- Is the `Authorization` header forwarded to Nexus; does the proxy strip or alter Basic/Bearer tokens?
- Does the `WWW-Authenticate` response header reach the client so it knows how to authenticate?
- Are `Set-Cookie` headers from Nexus returned to the browser; do domain, path, Secure, and SameSite match the public URL?
- Are `Host` and forwarded headers consistent with the public endpoint?
- Is the client using the right credentials/token for the repository URL; Maven, npm, and Docker store credentials separately.
- Is the required authentication realm enabled in Nexus, and is realm ordering appropriate?

Do not accidentally enable Basic Authentication on the reverse proxy if Nexus also issues challenges. Two authentication layers can produce double challenges or cause clients to send credentials to the wrong endpoint. If the architecture intentionally uses proxy auth, clearly define which component authenticates and what identity Nexus receives.

### 6.2. Remote User Token (RUT) via HTTP Header

Remote User Token Authentication lets an external auth system identify the user and pass the username to Nexus via an HTTP header. A common example is a reverse proxy authenticating client certificates or SSO sessions and then injecting a header such as `X-SSO-USER`.

To enable RUT Auth per Sonatype documentation:

1. Log in to Nexus with an administrator account.
2. Go to **Settings → Capabilities** and create the **Rut Auth** capability.
3. Set HTTP Header name to match the header sent by the reverse proxy, e.g., `X-SSO-USER`.
4. Go to **Settings → Security → Realms** and ensure Rut Auth Realm is in the Active list and appropriately ordered (typically placed first per docs).
5. Confirm the corresponding user exists internally or in LDAP and holds the right roles/privileges.

The RUT header supplies identity only. It does not grant repository permissions; permissions still come from the user/roles Nexus resolves. Thus, a valid username can log in successfully yet still receive 403 if lacking privileges.

**Critical security risk:** if Nexus is reachable directly from outside the proxy, a client can send `X-SSO-USER: admin` itself and spoof that identity. The reverse proxy must strip any client-supplied identity header, authenticate the actual user, and inject the header solely from verified auth results. Firewalls/security groups must permit only trusted proxies to connect to the Nexus backend. If using TLS between proxy and Nexus, validate the backend certificate and further restrict access.

Do not enable RUT Auth just to forward an arbitrary header. Use this pattern only when the reverse proxy or auth gateway is a governed trust authority with audit logs, identity revocation workflows, and protected backend connectivity.

### 6.3. SSO and Identity Provider Redirects

For SAML/OIDC or SSO, the redirect URI must match the public scheme, hostname, port, and context path. Common failures include the IdP sending callbacks to `http://nexus-internal:8081/...`, callback paths missing `/nexus`, or the registered redirect URI at the IdP differing from the URL used in the browser.

Check the following:

- The external URL visited by the browser and the redirect URI registered at the IdP must match identically.
- Proxy and Nexus must use the same context path; forwarded host/scheme must not be mutated between hops.
- Cookies carry `Secure` over HTTPS and have matching path/domain.
- The IdP's certificate is trusted by Nexus's runtime when Nexus calls HTTPS endpoints on the IdP.
- Clocks across Nexus, proxy, and IdP are synchronized so tokens/assertions are not treated as expired or not-yet-valid.
- Role mapping/LDAP groups are configured separately; successful authentication does not imply repository read/write permissions.

## 7. Format-Specific Issues: Maven, npm, and Docker

### 7.1. Maven

Maven commonly reports errors like `PKIX path building failed`, `SSLHandshakeException`, `Received fatal alert: certificate_unknown`, `401`, or `403`.

- If Maven reports PKIX when connecting to the public Nexus URL, inspect the trust store of the JVM running Maven/Gradle and the certificate chain served by the reverse proxy.
- If a Nexus proxy repository reports SSL handshake failure with upstream, inspect Nexus's trust store at Settings → SSL Certificates. The Maven client's trust store does not fix Nexus outbound TLS.
- If Maven hits repeated 302/301 responses, inspect `Location`, `X-Forwarded-Proto`, host, and context path.
- If Maven gets 401, verify `settings.xml` binds server credentials to the right repository/mirror ID; the proxy must not strip `Authorization` or `WWW-Authenticate`.

Example endpoint check from a build environment:

```bash
curl -v https://repo.example.com/repository/maven-public/
mvn -X -U dependency:get \
  -Dartifact=org.example:sample:1.2.3 \
  -DremoteRepositories=https://repo.example.com/repository/maven-public/
```

`mvn -X` can print extensive config details; review logs before sharing to strip tokens, passwords, and sensitive internal URLs.

### 7.2. npm

For npm, errors such as `UNABLE_TO_VERIFY_LEAF_SIGNATURE`, `SELF_SIGNED_CERT_IN_CHAIN`, 401, or 404 can stem from the Node.js trust store, proxy path, or encoded slashes. Inspect registry in `.npmrc`, package scope, certificate chain, and actual metadata/tarball URLs.

When using Apache, npm scoped packages require passing encoded slashes without premature decoding. Sonatype provides the example `AllowEncodedSlashes NoDecode` and `ProxyPass ... nocanon`. Verify the request path preserves `%2F` intact through the proxy. Never set `strict-ssl=false` as a production workaround; install the internal CA into the appropriate Node.js/client trust store.

### 7.3. Docker Registry

Docker requires consistent registry hostnames, TLS certificates, and repository paths. Verify that the Docker daemon itself (not just the shell user) trusts the CA; if Docker runs inside a separate VM or build runner, the host/container trust store may differ from an admin workstation.

Nexus supports Docker routing strategies behind a reverse proxy such as port mapping and host/subdomain mapping. Path-based routing was added in Nexus Repository 3.83.0. Whichever strategy is chosen, keep hostname/port/path consistent across `docker login`, `docker pull`, and `docker push`. When using multiple hostnames, wildcard or SAN certificates must cover every active hostname.

For `docker login` redirecting to the wrong port, check whether `X-Forwarded-Host` duplicates a port or contains a backend port. Sonatype fixed a Docker auth redirect issue behind reverse proxies when `X-Forwarded-Host` included a port in the 3.83.0 release line; if running an older version with these symptoms, check release notes and upgrade plans.

## 8. Quick Diagnostic Reference Table

| Symptom | Priority Check | Remediation |
|---|---|---|
| Browser reports certificate invalid | SAN, issuer chain, expiry, SNI, DNS, and client trust store | Install full chain on proxy; issue cert matching hostname; update client CA trust |
| `curl` to public URL works while Maven/Docker fails TLS | JVM/Node/Docker daemon trust store and proxy certificate chain | Install CA in the exact runtime's trust store; verify proxy beyond just a laptop |
| Nexus proxy repository fails SSL fetching upstream | Nexus Settings → SSL Certificates, outbound proxy, and JVM logs | Trust the remote CA or TLS-intercepting proxy CA in Nexus trust store |
| Redirects to `http://` or port 8081 | `Location`, `X-Forwarded-Proto`, Host/Port, and HTTP Forwarded Headers capability | Set forwarded headers accurately; enable capability; redirect HTTP→HTTPS only at edge |
| Redirect loop between HTTP and HTTPS | TLS termination and scheme observed by backend | Normalize `X-Forwarded-Proto=https`; remove duplicate redirects across backend/proxy |
| URL leaks internal hostname or wrong context path | Host header, context path, and Base URL capability | Preserve public hostname; align `/nexus` if using custom context path; use Base URL only for email links |
| Browser keeps bouncing back to login page | Cookies, `Set-Cookie`, `Location`, `Authorization`, SSO callback | Forward cookies/headers intact; check HTTPS, domain/path, and redirect URI |
| RUT Auth maps wrong user or is spoofable | Client-supplied header, proxy-injected header, direct backend exposure | Strip incoming header, inject only after auth; lock backend down from non-proxy clients |
| 401 even though user logged in via IdP | RUT Auth Realm, user mapping, and `Authorization`/headers | Verify realm, username, and role mapping; separate authentication from authorization |
| npm scoped package gets 400/404 via Apache | Encoded slashes and URL normalization | Use `AllowEncodedSlashes NoDecode` and `nocanon`; confirm path stays intact |
| Docker login redirects to wrong port | `X-Forwarded-Host`, host/port mapping, and Nexus version | Send accurate external host/port; check version bugs and routing strategy |
| Large uploads fail with 413/408/504 | Body size limit, proxy timeout, buffering, idle timeout, and upstream health | Tune limits/timeouts to artifact sizes and actual transfer durations |
| Proxy returns 502/503 | Proxy upstream address/port, Nexus process, firewall, and health checks | Test backend directly from proxy, check logs and Nexus state; fix target/port or restore service |

## 9. Layered Investigation Workflow

When receiving a ticket that "Nexus has SSL/redirect/login errors," collect the full URL, timestamp, client/tool, and request path. Never ask users to send passwords or tokens. Then proceed in order:

1. **Check DNS and connectivity:** confirm the hostname resolves to the right proxy; port 443 is open; backend 8081 is reachable only from authorized networks.
2. **Check public certificate:** use a browser or `openssl s_client` with SNI; verify SAN, issuer chain, expiry, and actual returned certificate.
3. **Check HTTP response:** probe the status endpoint and a repository URL; record status code, `Location`, `WWW-Authenticate`, `Set-Cookie`, and related headers.
4. **Check proxy → Nexus:** call the backend directly from the proxy host; verify scheme, port, path, and response. Correlate proxy access/error logs with Nexus request logs by timestamp.
5. **Check forwarded headers:** verify Host, X-Forwarded-Host, X-Forwarded-Proto, X-Forwarded-Port, and HTTP Forwarded Headers capability.
6. **Check authentication:** determine whether Nexus or the proxy authenticates; verify forwarded headers/cookies, RUT Auth Realm, user mapping, and roles.
7. **Check outbound TLS separately:** if only remote proxy repositories fail, inspect Nexus trust store and outbound HTTP/HTTPS proxy.
8. **Check format and version:** for npm/Docker, inspect path routing; check release notes if failures began after an upgrade.
9. **Retest through the public endpoint:** run sample downloads and uploads with actual production clients, then verify artifacts and checksums.

### 9.1. Useful Diagnostic Commands

```bash
# Inspect the certificate chain returned by the public endpoint
openssl s_client -connect repo.example.com:443 \
  -servername repo.example.com -showcerts </dev/null

# Inspect status and response headers of the public endpoint
curl -sS -D - -o /dev/null \
  https://repo.example.com/service/rest/v1/status

# Probe backend directly from the reverse proxy host
curl -sS -D - -o /dev/null \
  http://127.0.0.1:8081/service/rest/v1/status

# Probe a repository URL through the public endpoint
curl -sS -D - -o /dev/null \
  https://repo.example.com/repository/maven-public/
```

If an endpoint returns a redirect, inspect `Location` rather than automatically following redirects at first. When inspecting the full chain, use `curl -v -L` only after checking each hop. Never share output containing Authorization headers, cookies, or URLs with credentials.

## 10. Pre-Production Checklist

- Expose only HTTPS hostnames; redirect HTTP at the edge per agreed policy.
- Certificates have matching SANs, full chains, expiry monitoring, and tested renewal workflows.
- Inbound and outbound TLS are configured separately; internal CAs are added to the right trust stores on the right components.
- Nexus backend is not directly exposed publicly; firewalls allow only trusted proxies/load balancers.
- Forwarded headers are overwritten/normalized by the proxy; HTTP Forwarded Headers capability is enabled in Nexus.
- Hostname, scheme, port, and context path are consistent across client, proxy, Nexus, and IdP.
- Proxy forwards method, body, Authorization, WWW-Authenticate, and cookies per auth design.
- If using RUT Auth, client-supplied identity headers are stripped and injected only after proxy auth; backend access is restricted.
- Timeouts and body-size limits suffice for large Maven packages, npm tarballs, and Docker layers.
- npm encoded slashes and Docker routing are verified with real clients.
- Tested browser login, Maven resolve/deploy, npm install/publish, Docker login/pull/push, and REST API through the same public endpoint.
- Alerts cover expiring certificates, TLS handshake errors, 401/403 spikes, unexpected redirects, and 502/503 responses.
- After Nexus upgrades, re-verify trust stores, custom Jetty/HTTPS settings, and reverse proxy behavior per release notes.

## 11. Principles to Remember

The reverse proxy is a critical boundary between clients and Nexus. Public certificates must match the hostname clients use; forwarded headers must accurately reflect the external URL; the backend must be access-restricted; and authentication must have a single clear identity authority. TLS termination handles client-to-proxy connections, whereas remote repository certificates must be trusted independently by Nexus. When facing redirect loops, inspect `Location` and forwarded headers. When facing 401/403, identify which component authenticates, which headers/cookies are forwarded, and what permissions the user holds. When only one format fails, check that format's path encoding and routing before altering the entire proxy.

## References

- [Sonatype - Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html): TLS termination, forwarded headers, hostname, context path, and Apache/NGINX examples.
- [Sonatype - Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html): inbound HTTPS, reverse proxies, and outbound certificate trust.
- [Sonatype - Base URL Capability](https://help.sonatype.com/en/base-url-capability.html): purpose and configuration of Base URL.
- [Sonatype - Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): application port and `nexus-context-path`.
- [Sonatype - Authentication via Remote User Token](https://help.sonatype.com/en/authentication-via-remote-user-token.html): RUT Auth, HTTP headers, realm, and permission mapping.
- [Sonatype - Authentication](https://help.sonatype.com/en/authentication.html): local authentication, external realms, and user tokens.
- [Sonatype - Docker Reverse Proxy Strategies](https://help.sonatype.com/en/docker-repository-reverse-proxy-strategies.html): Docker port/host mapping and header configuration.
- [Sonatype - Docker Registry](https://help.sonatype.com/en/docker-registry.html): path-based routing, port connectors, and routing methods.
- [Sonatype - HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): outbound HTTP/HTTPS proxy and timeouts.
- [Sonatype - Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): Jetty 12 and Java 21 trust store changes by version milestone.
- [Sonatype - Nexus Repository 3.83.0–3.83.3 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-83-0-release-notes.html): fix for Docker login redirect through reverse proxies with ports in `X-Forwarded-Host`.
