# Distinguishing Client Tool TLS from Upstream TLS

## 1. Two Connection Directions, Two Trust Scopes

In a **Sonatype Nexus Repository** system, TLS appears in two connection directions:

- **Inbound TLS (client → Nexus):** browsers, Maven, Gradle, npm, Docker, NuGet, or REST clients connecting to Nexus to authenticate, download, or publish artifacts.
- **Outbound TLS (Nexus → upstream):** Nexus connecting to remote repositories over HTTPS, LDAP/LDAPS, or other external services. For proxy repositories, Nexus acts as the upstream's HTTP client.

Both directions may use HTTPS yet rely on different certificates, trust stores, DNS, proxies, and diagnostic workflows. A build machine trusting Nexus's certificate does not mean Nexus trusts an upstream's certificate. Conversely, adding an upstream CA to Nexus's JVM trust store does not make browsers or Docker clients trust Nexus's inbound certificate.

This lesson belongs to the **Networking and TLS** chapter in the Sonatype Nexus Repository operations module for managing, distributing, and controlling artifacts across build/release pipelines. It helps operators identify TLS flows accurately, configure trust, and diagnose incidents without disabling certificate validation.

### Learning Objectives

After this lesson, learners will be able to:

1. Identify inbound and outbound TLS flows in a Nexus architecture.
2. Determine which party presents the certificate and which party must validate the chain and hostname.
3. Configure TLS termination at Nexus or at a reverse proxy in front of it.
4. Trust upstream certificates via the Nexus Repository truststore or JVM truststore when appropriate.
5. Use `openssl`, `curl`, `keytool`, and logs to distinguish chain, hostname, SNI, proxy, and protocol errors.
6. Separately test client downloads/publishes and Nexus upstream fetches without disabling certificate validation.

> **Scope:** This lesson uses Nexus Repository 3 self-hosted. UI locations and truststore features may vary by version/edition. Starting with Nexus Repository 3.81, Nexus uses Jetty 12; this change may require updates when Nexus serves HTTPS directly. Cross-check documentation for your exact running release.

## 2. Overall Connection Model

~~~mermaid
flowchart LR
    subgraph IN["Inbound TLS: client → Nexus"]
      BROWSER["Browser / REST client"]
      BUILD["Maven / npm / Docker / NuGet"]
      EDGE["Reverse proxy / load balancer"]
      NEXUS["Nexus Repository"]
      BROWSER -->|"HTTPS"| EDGE
      BUILD -->|"HTTPS"| EDGE
      EDGE -->|"Internal HTTP or HTTPS"| NEXUS
    end
    subgraph OUT["Outbound TLS: Nexus → upstream"]
      NEXUS2["Nexus Repository"]
      PROXY["Corporate HTTP proxy"]
      UPSTREAM["Remote repository / LDAP / HTTPS service"]
      NEXUS2 -->|"HTTPS / CONNECT"| PROXY
      PROXY -->|"HTTPS tunnel or TLS interception"| UPSTREAM
    end
~~~

Inbound flows can terminate TLS directly at Jetty/Nexus or at a reverse proxy. Outbound flows are initiated by the Nexus/JVM process when fetching remote content or calling external systems. Configuring one flow does not automatically configure the other.

### 2.1. Comparison Matrix

| Attribute | Client → Nexus (inbound) | Nexus → upstream (outbound) |
|---|---|---|
| TLS client | Browser, Maven, Docker, REST tools | Nexus/JVM process |
| TLS server | Nexus Jetty or reverse proxy | Remote repository, LDAP/LDAPS, or HTTPS service |
| Server certificate | Public/internal certificate for the Nexus hostname | Upstream certificate or CA issued by corporate proxy |
| Where server certificate is installed | Reverse proxy/Jetty keystore | Upstream server; operators usually do not install it on Nexus |
| Where trust is checked | Client/runner machine | Nexus Repository truststore or JVM truststore |
| Common errors | Browser/client reports unknown CA, hostname mismatch, expired | Proxy blocked, `PKIX path building failed`, `SSLHandshakeException` |
| Testing | `curl`/`openssl` from client machine | `curl`/`openssl` from Nexus host and testing proxy repository |

**First question when an error occurs:** which request failed and which process is opening the TLS connection? If Maven reports untrusted certificate errors when calling the Nexus hostname, that is inbound. If Nexus reports it cannot build a certificate path when proxying to `nuget.org`, that is outbound.

## 3. Essential Certificate and TLS Fundamentals

### 3.1. Certificate Chain

A server certificate is typically signed by an intermediate CA, and the intermediate CA is signed by a root CA:

~~~text
Server certificate: nexus.example.com
       │ signed by
       ▼
Intermediate CA
       │ signed by
       ▼
Root CA
       │
       ▼
Client trust store
~~~

The server should send both the leaf certificate and any required intermediate certificates. Clients usually already have the root CA in their trust store. If the server omits the intermediate, some clients might still build the chain via cache/AIA while others fail; do not rely on that behavior.

### 3.2. Trust Store and Key Store

| Component | Contains | When used |
|---|---|---|
| Trust store | CA/server certificates that the application trusts | Verifying peer server certificates |
| Key store | Private key and identity certificate of the server/client itself | Server presenting inbound certificate; mTLS if supported |
| Server certificate chain | Leaf and intermediate certificates | Providing the chain for client verification |

Do not import Nexus's private key into a trust store. A trust store holds trusted CAs/certificates; private keys must remain protected inside a keystore/key manager or TLS termination system.

### 3.3. Hostname Verification and SAN

The certificate must include a Subject Alternative Name (SAN) matching the hostname the client uses. For example, a certificate for `nexus.example.com` needs a matching DNS SAN. A certificate with a valid signature that is issued only for `nexus.internal` will fail when clients access `nexus.example.com`.

Hostname verification and chain validation are two separate checks:

- Chain validation: the certificate is signed by a trusted CA and is currently valid.
- Hostname verification: the certificate is issued for the exact hostname/SAN the client requested.

Do not resolve hostname mismatches by disabling hostname verification. Issue a certificate with the right SAN and ensure URLs/DNS/reverse proxies use matching names.

### 3.4. SNI and Virtual Hosts

A server can serve multiple certificates on the same IP/port. Clients send Server Name Indication (SNI) during the TLS handshake so the server selects the certificate matching the hostname. If a proxy/load balancer fails to forward SNI properly or has misconfigured virtual hosts, clients may receive a certificate for a different hostname.

### 3.5. TLS Versions and Ciphers

Use TLS 1.2 or TLS 1.3 according to client, server, JDK, and organizational security policy capabilities. Do not enable TLS 1.0/1.1 or weak ciphers just to accommodate a very old client; upgrade the client/JDK or provide a compatible endpoint through an approved process.

## 4. Inbound TLS: Clients Connecting to Nexus

### 4.1. Two Deployment Models

**Model A — Nexus terminates HTTPS directly**

- Clients connect via HTTPS to Jetty/Nexus.
- Nexus listens on an HTTPS connector.
- The private key and certificate chain are configured in Jetty per exact version documentation.
- Client machines must trust the CA that signed the certificate.

**Model B — Reverse proxy terminates HTTPS**

- Clients connect via HTTPS to Nginx/Apache/load balancer.
- The reverse proxy presents a public or private CA certificate.
- The proxy forwards requests to Nexus over the internal network; this can use HTTP or HTTPS depending on architecture.
- Inbound certificates are managed at the reverse proxy.

Sonatype widely recommends placing a reverse proxy in front of Nexus for TLS termination, routing, protection, and centralized certificate management. Under this model, the certificate clients must trust is the one presented by the proxy, not necessarily an internal Jetty certificate.

### 4.2. DNS, URL, and Certificate Must Be Consistent

Suppose clients use:

~~~text
https://nexus.example.com/
~~~

Ensure:

- DNS `nexus.example.com` resolves to the reverse proxy/load balancer, or directly to Nexus per the architecture.
- The certificate has DNS SAN `nexus.example.com`.
- The reverse proxy selects the correct virtual host and certificate via SNI.
- The proxy forwards the correct `Host` and scheme to Nexus.
- Repository URLs in client tools use the same published hostname/path.
- No unexpected redirects occur to internal hostnames or HTTP.

If Nexus runs under a context path, the proxy must preserve the path or configure the base URL accordingly. Path mismatches can cause 404s or broken redirects even after a successful TLS handshake.

### 4.3. Headers Behind a Reverse Proxy

Reverse proxies commonly forward:

~~~text
Host
X-Forwarded-Host
X-Forwarded-Proto
X-Forwarded-For
~~~

Nexus needs to recognize the public host/scheme to generate valid links and redirects. If the client connects over HTTPS while Nexus thinks the request arrived over HTTP, responses/redirects may emit HTTP URLs, internal hostnames, or wrong ports.

Trust forwarded headers only from controlled reverse proxies; prevent external clients from spoofing forwarding header values. Configure both the proxy and Nexus per Sonatype's guidance for your current deployment model.

### 4.4. Nginx TLS Termination Example

The snippet below must be adapted to your environment's DNS, ports, TLS policy, and context path:

~~~nginx
server {
    listen 443 ssl;
    server_name nexus.example.com;

    ssl_certificate     /etc/nginx/tls/nexus-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/nexus-private-key.pem;

    location / {
        proxy_pass http://nexus.internal:8081;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_http_version 1.1;
        client_max_body_size 0;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
    }
}
~~~

Key considerations:

- The certificate file should contain the leaf and intermediate chain as required by Nginx.
- The private key must have restricted filesystem permissions and never be committed to Git.
- Artifact/image uploads can be large; body limits and timeouts must suit your formats/workloads.
- The proxy must support large requests/responses and streaming if required by clients.
- HTTP between the proxy and Nexus should only be used on a controlled internal network. If internal HTTPS is required, configure trust and verify the Nexus backend certificate on the proxy.
- Do not copy examples verbatim into production without adding TLS policies, header trust, access logs, and upload settings.

### 4.5. HSTS

HTTP Strict Transport Security (HSTS) instructs browsers that have received the policy to only use HTTPS for that hostname for a specified duration. When Nexus terminates HTTPS directly via Jetty, HSTS is enabled by default in Sonatype's published configuration. If HTTPS terminates at a reverse proxy, the proxy must configure an appropriate HSTS header.

HSTS primarily protects browsers; not all build tools handle HSTS like browsers do. HSTS does not replace certificate validation, fix certificate chains, or turn internal HTTP into HTTPS.

Do not set `includeSubDomains` or `preload` until you have verified that all related subdomains reliably serve HTTPS.

## 5. Outbound TLS: Nexus Connecting to Upstreams

### 5.1. Use Cases

Nexus initiates outbound HTTPS connections when:

- A proxy repository fetches metadata/packages from HTTPS remote storage.
- Nexus connects to LDAP over LDAPS.
- Plugins/capabilities or integrations call external HTTPS services.
- Nexus reaches the Internet through a corporate HTTP/HTTPS proxy.

In these flows, **Nexus is the TLS client**. It must validate the target server's certificate chain and hostname. The inbound certificate for `nexus.example.com` is irrelevant to this trust decision.

### 5.2. Nexus Truststore

In Nexus Repository 3, remote SSL certificate trust can be managed centrally at **Settings → SSL Certificates**. For HTTPS proxy repositories, repository settings include **Use the Nexus Repository truststore** and **View certificate** options (exact labels may vary by release).

Typical workflow:

1. Verify the exact remote URL and upstream hostname.
2. From the Nexus UI, view the remote repository's SSL certificate.
3. Inspect subject/SAN, issuer, validity, and chain.
4. Compare the fingerprint/chain against a trusted source if it is an internal CA or private certificate.
5. Only after confirming identity, add the CA/certificate to the Nexus Repository truststore.
6. Enable Use the Nexus Repository truststore on the proxy repository if that field is present in your version.
7. Attempt to fetch metadata/packages through the proxy and check repository status.

Do not add a certificate simply because a browser warns or because the Add certificate button is available. First verify that the certificate belongs to the endpoint/upstream your organization intends to trust.

### 5.3. When Is the JVM Truststore Needed?

If you need to trust a shared CA across multiple outbound connections, or if an integration flow cannot use the dedicated Nexus Repository truststore, you may need to configure the JVM truststore per Sonatype's instructions.

Example custom truststore configuration:

~~~text
-Djavax.net.ssl.trustStore=/absolute/path/nexus-custom-truststore.jks
-Djavax.net.ssl.trustStorePassword=<secret-from-secure-config>
~~~

Parameters can be placed in `nexus.vmoptions` in the documented manner for your running version. A custom JVM `trustStore` configuration replaces the default JVM `cacerts` rather than automatically appending to it. If the custom truststore contains only an internal CA and lacks public root CAs, connections to hosts using public CAs may fail.

Before applying:

- Copy the default truststore used by Nexus's JDK and import the required CA into it, or build a complete truststore per policy.
- Ensure the Nexus process user has read permissions on the file.
- Protect the truststore password and write permissions.
- Record the JDK/JRE and Nexus versions.
- Execute within a change window and restart if required by the configuration method.
- Test multiple remote repositories, not just one host.

Do not edit the `cacerts` of a different JDK than the one actually running Nexus. Identify the running process, service environment, and `java.home` before modifying any trust store.

### 5.4. Corporate HTTP Proxies with TLS Interception

Some enterprises use HTTP proxies to inspect/intercept TLS traffic. In such setups, the proxy may dynamically issue a new certificate for `nuget.org` or other remote hosts signed by an **internal corporate CA**.

~~~text
Nexus ──TLS──> Corporate proxy ──TLS──> Upstream
       certificate signed by corporate CA
~~~

Nexus receives the certificate issued by the proxy instead of the original upstream chain. The default JVM may not trust the corporate CA, resulting in:

~~~text
PKIX path building failed
SunCertPathBuilderException:
unable to find valid certification path to requested target
~~~

The proper solution is to obtain the corporate proxy's root/intermediate CA from the network/security team, verify its fingerprint via a trusted channel, and install the CA in the appropriate trust store. Do not just import random leaf certificates, as the proxy may reissue leaf certificates frequently.

If the proxy only uses an HTTP `CONNECT` tunnel and does not decrypt TLS, Nexus typically sees the original upstream certificate. If the proxy performs TLS interception, the chain Nexus sees is signed by the corporate CA. You must determine the proxy's operating mode before taking action.

Source: [Sonatype Support – Trust the SSL certificate issued by the HTTP proxy](https://support.sonatype.com/hc/en-us/articles/23899141705363-Repository-How-to-trust-the-SSL-certificate-issued-by-the-HTTP-proxy-server-in-Nexus-Repository-3).

## 6. Configuring the Outbound HTTP Proxy and Remote Repositories

### 6.1. HTTP Proxy Settings

If the Nexus server is not permitted direct Internet access, configure the proxy under **Settings → HTTP** per network policy:

- Proxy host and port.
- HTTP proxy or HTTPS proxy depending on the environment.
- Authentication if required by the proxy.
- Non-proxy hosts for internal domains that should connect directly if approved.
- Timeouts/retries suitable for remote repositories and artifact sizes.

This is Nexus's outbound configuration. It does not alter proxy settings for Maven/Gradle/Docker running on developer machines.

### 6.2. Remote Storage URL

In a proxy repository, the remote storage URL must use the upstream's exact protocol and endpoint. Example:

~~~text
https://repo.example.org/maven2/
~~~

Nexus can route through the global HTTP proxy to reach remote storage. Verify DNS resolution from the Nexus host, routing/firewalls, proxy allowlists, and TLS trust. Being able to open the upstream in a browser on your laptop does not prove the Nexus server has the same network path.

### 6.3. Auto-Blocking

A proxy repository can automatically block its remote when the upstream becomes unavailable. When remote TLS trust fails or connections fail, the status may show **Remote Automatically Blocked and Unavailable**. Local cache may still serve already-downloaded components, while new components cannot be retrieved.

Before unblocking:

1. Check the underlying error logs.
2. Verify DNS/TCP/proxy and certificate chain.
3. Fix the trust or network issue.
4. Test the remote URL with a client from the Nexus host.
5. Only then unblock/test the proxy repository per procedure.

Unblocking while the certificate is still invalid only causes the failure to repeat; it is not a trust fix.

### 6.4. Timeouts and Retries

Short timeouts can cause remote requests to fail when upstreams are slow or files are large. Excessively high timeouts can hold connections/workers open too long and strain resources. Sonatype provides HTTP connection/socket timeout and retry settings for outbound requests; tune them based on latency, artifact size, and resource limits—do not raise them arbitrarily to mask routing or TLS handshake errors.

Source: [Sonatype – HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html), [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

## 7. Tools for Checking TLS from Both Sides

### 7.1. Checking Inbound from a Client Machine

From a build/developer machine:

~~~bash
curl --verbose --fail \
  https://nexus.example.com/service/rest/v1/status
~~~

If the status endpoint is blocked by permissions/reverse proxy, use an appropriate public GET endpoint or read-only repository URL. The goal of this step is to observe the handshake and certificate, not necessarily to receive HTTP 200 from this endpoint.

Inspect the chain and SAN:

~~~bash
openssl s_client \
  -connect nexus.example.com:443 \
  -servername nexus.example.com \
  -showcerts \
  -verify_return_error </dev/null
~~~

View subject, issuer, and SAN:

~~~bash
openssl s_client -connect nexus.example.com:443 \
  -servername nexus.example.com -showcerts </dev/null 2>/dev/null |
  openssl x509 -noout -subject -issuer -dates -ext subjectAltName
~~~

If using a connector port other than 443, substitute the actual public port. Use the right SNI; check `Verify return code: 0 (ok)` and confirm the SAN matches the hostname.

### 7.2. Checking from the Nexus Host to Upstream

Run on the Nexus host or inside the corresponding container/network namespace:

~~~bash
curl --verbose --fail \
  https://repo.example.org/maven2/
~~~

If Nexus uses an HTTP proxy, you must test along the same proxy path the Nexus process uses. A plain `curl` from the shell may not use Nexus's internal proxy settings; compare proxy environment variables with Settings → HTTP.

Check the upstream certificate:

~~~bash
openssl s_client \
  -connect repo.example.org:443 \
  -servername repo.example.org \
  -showcerts \
  -verify_return_error </dev/null
~~~

If outbound traffic goes through an HTTP proxy, use the `openssl` proxy option supported by your version or test `curl` against the configured proxy endpoint. Direct connection results do not represent the TLS chain after interception.

### 7.3. Inspecting the Truststore with keytool

List certificates in the truststore:

~~~bash
keytool -list -keystore nexus-custom-truststore.jks
~~~

Import a CA after verifying its fingerprint:

~~~bash
keytool -importcert \
  -alias corporate-proxy-root \
  -file corporate-proxy-root-ca.pem \
  -keystore nexus-custom-truststore.jks
~~~

Do not import leaf certificates of unknown origin. Do not accept a certificate merely because a connection is failing; verify the fingerprint/issuer through an independent channel first.

### 7.4. Testing with Real Clients

Once the handshake works:

- Inbound: use Maven/Gradle/npm/Docker/NuGet clients against Nexus to perform a restore/pull and publish in a test repository.
- Outbound: use a proxy repository to fetch an uncached package/version from upstream; check Browse, proxy status, and remote request logs.

A successful TLS handshake only verifies transport. It does not prove client auth, repository privileges, format metadata, or artifact integrity are all working.

## 8. Certificate Error Resolution Workflow

### 8.1. Inbound: Browser/Build Tool Does Not Trust Nexus

Common symptoms:

- `unable to find valid certification path`
- `PKIX path building failed` from Java clients.
- `certificate verify failed` from curl/Python.
- Browser warns of an untrusted certificate.
- `hostname mismatch` or `certificate is not valid for requested name`.

Sequence:

1. Identify the exact hostname/port the client is calling.
2. Verify DNS points to the right reverse proxy/Nexus.
3. Run `openssl` with SNI to inspect the certificate and full chain.
4. Check that the SAN includes the public hostname.
5. Check certificate validity dates and the client's system clock.
6. Check the intermediate chain and CAs in the client's trust store.
7. Verify whether TLS termination is at the proxy or Jetty.
8. Update the certificate/chain at the right endpoint; then re-test with a real client.

If only one machine fails, inspect that machine's trust store/JDK. If all clients fail simultaneously, inspect the certificate/chain on the reverse proxy or Nexus.

### 8.2. Outbound: Nexus Does Not Trust Remote

Symptoms:

- Proxy repository enters `Remote Automatically Blocked and Unavailable`.
- Logs show `SSLHandshakeException`.
- Logs show `PKIX path building failed` or `SunCertPathBuilderException`.
- Only remotes routed through the corporate proxy fail; other public remotes work.

Sequence:

1. Retrieve the remote URL from the proxy repository.
2. Check host/port/DNS and proxy routing from the Nexus server.
3. Determine whether the certificate is the original remote certificate or one issued by corporate TLS interception.
4. Check chain, SAN, issuer, validity, and fingerprint.
5. Update the Nexus Repository truststore or JVM truststore within the proper scope.
6. Attempt to fetch metadata/components through the proxy.
7. Confirm the status is no longer auto-blocked and check fresh fetch logs.

If an older JDK lacks modern public root CAs, upgrade to a JDK supported by your Nexus version before manually importing individual public certificates. Outdated trust stores can break connections to many different upstreams.

### 8.3. Quick Differentiation Table

| Symptom | Likely cause | Where to fix |
|---|---|---|
| Browser reports `nexus.example.com` certificate error | Inbound chain/SAN/expiry | Reverse proxy or Jetty keystore |
| Maven reports PKIX when calling Nexus | Inbound trust in runner's JDK | CA/JDK truststore on the runner |
| Nexus proxy logs PKIX when calling `nuget.org` | Outbound trust of Nexus/JVM | Nexus Repository truststore/JVM truststore |
| Fails only when routed via corporate proxy | Proxy TLS interception CA untrusted | Nexus outbound truststore |
| Certificate valid but hostname mismatch | Wrong SAN or URL/DNS | Certificate/SAN or public URL |
| Only one upstream fails | Specific remote certificate/chain | Trust that remote after verification |
| All HTTPS upstreams fail together | JVM truststore/JDK/proxy config | JDK, custom truststore, or proxy |
| TLS handshake succeeds but HTTP 403 | Authorization/policy | Nexus roles/privileges; do not alter certificates |

### 8.4. Do Not Disable TLS Verification

Never use workarounds such as:

- `curl -k` or `--insecure` in pipelines.
- `pip --trusted-host` to skip TLS checks instead of handling the CA.
- JVM trust-all, permissive hostname verifiers, or custom bypass trust managers.
- Turning off Docker/registry SSL verification.
- Accepting every certificate into the trust store.

These shortcuts mask errors and allow intermediaries to spoof endpoints, steal credentials, or tamper with artifacts. Fix the root cause with a valid certificate chain, matching hostname, and verified trust anchors.

## 9. TLS and Commonly Confused Network Factors

### 9.1. DNS and Routing

TLS cannot start if DNS fails to resolve or TCP fails to connect. Check:

~~~bash
nslookup nexus.example.com
nslookup repo.example.org
curl --connect-timeout 5 -v https://repo.example.org/
~~~

If the error is timeout/refused/no route, fix firewalls, routing, proxies, or service listeners before touching any truststore.

### 9.2. Firewalls and Outbound Allowlists

The Nexus host may only be allowed to reach upstreams via a corporate proxy. Open only required outbound destinations/ports; do not grant unrestricted Internet access if the architecture demands egress control. On the proxy server, allowlist upstream hosts/ports and the `CONNECT` endpoint if using HTTPS tunneling.

### 9.3. SNI, Host, and Reverse Proxy Paths

SNI is sent during the TLS handshake; the `Host` header is sent in HTTP after the handshake. Wrong SNI can return the wrong certificate. Wrong `Host`/path can hit the wrong virtual host, redirect, or repository. Never alter the `Host` header to mask a certificate SAN mismatch.

### 9.4. System Clock

Certificate validation depends on the current time. Clock skew can make certificates appear not yet valid or already expired. Synchronize NTP across the Nexus host, reverse proxy, runners, and client machines before rotating certificates.

### 9.5. TLS Does Not Replace Repository Authentication

HTTPS secures the channel and verifies server identity. Nexus still enforces Basic/Bearer tokens, anonymous access, users/roles, and repository privileges afterward. A valid TLS connection can still return 401/403 if credentials/authorization are wrong.

Mutual TLS (mTLS) requires clients to present an identity certificate and the server to validate it. Do not assume enabling inbound HTTPS means Nexus has enabled client certificate authentication; that is a separate authentication mechanism requiring version/architecture support checks and configuration.

## 10. Impact of Nexus Version and Deployment Type

### 10.1. Nexus 3.81+ and Jetty 12

Sonatype notes that Nexus Repository 3.81 and later use Jetty 12. If Nexus terminates HTTPS directly, Jetty changes may require updating keystore/connector/protocol configurations compared to legacy guides. Do not copy Jetty configs verbatim from Nexus 3.7x or Nexus 2 onto newer releases.

Before making changes:

1. Identify the supported Nexus and JDK versions.
2. Determine whether TLS terminates at the reverse proxy or Jetty.
3. Cross-check official documentation for the exact release.
4. Back up configuration files and certificates/keystores safely.
5. Test on staging; verify ports, chain, protocols, and clients.
6. Schedule a restart/change window if needed.

### 10.2. Self-Hosted and Cloud

In self-hosted deployments, operators typically manage the reverse proxy, Jetty, JDK truststore, and network egress. With Sonatype-managed cloud services, users do not directly manage Jetty keystores or JVM truststores as in self-hosted setups; follow cloud documentation and support escalation paths.

### 10.3. TLS Certificate Lifecycle

Both inbound certificates and outbound CAs have lifecycles:

- Owner and hostname/upstream.
- Issuer/CA and fingerprint.
- Not Before/Not After.
- Installation location and scope.
- Renewal/rotation date.
- Verifier and rollback plan.

Renew certificates ahead of expiry and test chains from clients and upstreams after changes. If a certificate is reissued with a different chain, update valid trust anchors before the remote endpoint switches certificates.

## 11. Lab: Testing Inbound and Outbound Separately

### Prerequisites

- A staging/self-hosted Nexus or authorized lab environment.
- A test public hostname and valid certificate chain.
- An HTTPS proxy repository pointing to a test upstream.
- Permissions to view SSL Certificates, repository status, and logs.
- Test hosts/clients with `openssl`, `curl`, and `keytool`.

### Step 1 — Test Inbound

From the client machine, run `openssl s_client` with the correct hostname/SNI and public port. Record SAN, issuer, validity, and verify return code. Use `curl` or a package client to GET a repository/index and download a test artifact.

Expected result: valid chain, matching hostname, no TLS verification bypass needed by the client.

### Step 2 — Test Outbound

From Nexus, verify the remote URL and proxy route. In the Nexus UI, open the remote HTTPS repository's certificate; inspect issuer/SAN/validity. If a private CA is needed, verify the fingerprint with network/security, add it to the Nexus truststore, and enable the truststore option on the proxy repository.

Expected result: Nexus fetches uncached metadata and packages from upstream.

### Step 3 — Practice Error Classification (in Staging)

Create controlled test cases:

- Client does not trust the inbound CA.
- Certificate hostname does not match the test hostname.
- Nexus does not trust the test upstream's CA.
- Outbound traffic blocked by firewall/proxy.

Observe logs and assign each error to the correct flow. Do not induce errors in production or alter production truststores for testing.

### Step 4 — Verify After Remediation

- Inbound client GET/restore/pull succeeds.
- Outbound proxy fetches metadata/components successfully.
- Corresponding PKIX/hostname/handshake errors are gone.
- Proxy repository is no longer auto-blocked due to TLS.
- Any HTTP 401/403 is investigated separately at the authentication/authorization layer.

### Recording Template

| Field | Inbound | Outbound |
|---|---|---|
| TLS client | Maven/Browser/REST | Nexus/JVM |
| TLS server | Reverse proxy/Jetty | Upstream/proxy |
| Hostname | nexus.example.com | repo.example.org |
| Certificate issuer | Nexus endpoint's CA | Upstream/proxy's CA |
| Trust location | Client's OS/JDK truststore | Nexus truststore/JVM truststore |
| TLS protocol | | |
| Chain/SAN | | |
| Verification result | | |
| HTTP/client result | | |
| Corrective action | | |

## 12. Troubleshooting Checklist

### Client Cannot Reach Nexus Over HTTPS

- [ ] DNS and public TCP port are reachable.
- [ ] TLS terminates at the intended place (reverse proxy or Nexus).
- [ ] Certificate is valid (not expired) and SAN matches hostname.
- [ ] Server sends the full intermediate chain.
- [ ] SNI/virtual host selects the right certificate.
- [ ] JDK/OS truststore on the runner contains required CAs.
- [ ] Proxy forwards `Host`/`X-Forwarded-Proto` properly.
- [ ] Redirects do not send clients to HTTP or internal hostnames.
- [ ] Tested with real package clients after `curl`/`openssl`.

### Nexus Cannot Fetch HTTPS Upstreams

- [ ] Remote URL and hostname are correct.
- [ ] Nexus host resolves DNS and has a route to upstream/proxy.
- [ ] Corporate proxy mode (CONNECT vs. TLS interception) is identified.
- [ ] Certificate issuer/chain/SAN/validity are inspected.
- [ ] Required CA is in the right Nexus truststore/JVM truststore.
- [ ] Custom JVM truststore has not inadvertently dropped public CAs.
- [ ] Nexus version/JDK are compatible and root CAs are up to date.
- [ ] Auto-blocking/remote status checked after remediation.
- [ ] Uncached package fetch succeeds.

### Avoid Dangerous Actions

- [ ] Do not use `curl -k`, trust-all, or disable hostname verification in CI.
- [ ] Do not import certificates without verifying fingerprints.
- [ ] Do not modify the truststore of a JDK that does not run Nexus.
- [ ] Do not modify legacy Jetty configs on Nexus 3.81+ without reading release docs.
- [ ] Do not restart Nexus or swap production certificates without a rollback plan.

## 13. Self-Check Questions

**Q1.** Maven reports an untrusted certificate when downloading dependencies from `nexus.example.com`. Which truststore should you inspect first?

*Hint:* The truststore of the machine/JDK running Maven, because the client is validating Nexus's or the reverse proxy's inbound certificate.

**Q2.** A Nexus proxy reports `PKIX path building failed` when fetching packages from an HTTPS upstream. Which flow does this belong to?

*Hint:* Outbound TLS; the Nexus/JVM process cannot build a chain to the upstream or corporate proxy CA.

**Q3.** You added the upstream CA to the Nexus truststore, yet the browser still warns about Nexus's certificate. Why?

*Hint:* You updated Nexus's outbound trust; browsers use the client's truststore and validate the inbound certificate presented by the reverse proxy/Jetty.

**Q4.** A corporate proxy decrypts HTTPS and issues a new certificate for the upstream. Which certificate must Nexus trust?

*Hint:* Trust the internal root/intermediate CA used to sign certificates issued by the proxy; verify the fingerprint via an independent channel.

**Q5.** The certificate chain is valid, yet the client reports a hostname mismatch. What needs to change?

*Hint:* Fix the SAN or URL/DNS so the hostname the client calls matches the SAN. Never disable hostname verification.

**Q6.** The HTTPS handshake succeeds, but package upload returns 403. Should you change the truststore?

*Hint:* No. TLS transport already passed; check Nexus authentication, roles, repository privileges, deployment policy, and endpoint.

**Q7.** Why shouldn't you follow legacy Jetty guides unchanged when upgrading Nexus to 3.81 or newer?

*Hint:* Nexus 3.81+ uses Jetty 12 and introduces configuration changes for cases where HTTPS is terminated directly at Nexus.

### Lesson Takeaway

Always identify **who is initiating the TLS connection and who is presenting the certificate** before making fixes. Client → Nexus is inbound: the certificate is presented by Jetty or the reverse proxy and trusted on the client machine. Nexus → upstream is outbound: the certificate is presented by the remote/proxy and trusted in the Nexus Repository or JVM truststore. Inspect chains, SANs, SNI, validity, DNS, proxy routes, and TLS versions; verify CAs before importing; and test with real clients. Never disable certificate/hostname validation to bypass errors, and do not confuse TLS errors with 401/403 authentication/authorization failures.

## 14. References

1. [Sonatype – Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html): inbound/outbound SSL, Nexus Repository truststore, and JVM truststore.
2. [Sonatype – Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html): TLS termination, reverse proxies, and forwarded headers.
3. [Sonatype – Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): HTTPS proxy repository certificate trust and auto-blocking.
4. [Sonatype – HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): outbound HTTP/HTTPS proxy, timeouts, and retries.
5. [Sonatype Support – Trust SSL certificate issued by HTTP proxy](https://support.sonatype.com/hc/en-us/articles/23899141705363-Repository-How-to-trust-the-SSL-certificate-issued-by-the-HTTP-proxy-server-in-Nexus-Repository-3): corporate proxy TLS interception.
6. [Sonatype Support – Troubleshooting PKIX path building failed](https://support.sonatype.com/hc/en-us/articles/23781539530387-Repository-Troubleshooting-PKIX-path-building-failed-from-proxy-repository-remote-with-https): outbound trust errors from proxy repositories.
7. [Sonatype – Securing Nexus Repository](https://help.sonatype.com/en/securing-nexus-repository-manager.html): securing configuration, networks, and connections.
8. [Sonatype Support – HTTPS Protocols Used by Nexus Repository](https://support.sonatype.com/hc/en-us/articles/213465098-How-to-Configure-HTTPS-Protocols-Used-By-Nexus-Repository): TLS protocols and ciphers.
9. [Sonatype Support – HSTS in Nexus Repository 3](https://support.sonatype.com/hc/en-us/articles/39045726831507-HTTP-Strict-Transport-Security-HSTS-in-Nexus-Repository-3): HSTS with direct TLS termination or via a reverse proxy.