# Configuring HTTPS, Certificates, and Chain of Trust

> **Chapter:** Networking and TLS  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Scope:** Securing inbound and outbound connections of Sonatype Nexus Repository with HTTPS/TLS; managing certificates, private keys, CAs, truststores, reverse proxies, outbound proxies, client trust, renewal, and TLS troubleshooting. Hostnames, IPs, ports, and certificates in examples are illustrative.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between inbound TLS (clients connecting to Nexus) and outbound TLS (Nexus connecting to upstreams).
2. Describe certificates, private keys, CAs, root/intermediate chains, SANs, and truststores.
3. Choose between TLS termination at a reverse proxy or a direct HTTPS connector on Nexus.
4. Configure a reverse proxy with the correct Host, scheme, context path, and upload/timeout limits.
5. Enable direct HTTPS on Nexus when required by the architecture.
6. Install trust for upstream HTTPS, LDAP/LDAPS, and HTTPS proxies performing TLS inspection.
7. Configure Maven, npm, Docker, Helm, curl, and CI runners to trust Nexus's CA.
8. Inspect certificate chains, hostnames, validity periods, and connections using OpenSSL, curl, and keytool.
9. Plan certificate renewal, rotation, backup, and rollback.
10. Troubleshoot handshake errors, hostname mismatches, unknown CAs, incomplete chains, 502/504 errors, and reverse proxy issues.

**Principle:** HTTPS must be verified in both directions. Clients must trust Nexus's certificate; Nexus must trust remote upstream certificates. Installing a certificate on one side does not automatically fix trust on the other.

## 2. What Does TLS Protect?

TLS creates an encrypted channel between two endpoints, authenticates the server via its certificate, and protects data integrity during the session. For Nexus, distinguish between:

- **Inbound TLS:** browsers, Maven, npm, Docker, Helm, scripts, or REST clients connecting to Nexus.
- **Outbound TLS:** Nexus proxy fetching artifacts from HTTPS upstreams, connecting to LDAPS, OIDC, or other HTTPS services.
- **Reverse-proxy TLS:** clients encrypt traffic to the reverse proxy; the proxy may forward HTTP or HTTPS to Nexus.
- **End-to-end TLS:** clients encrypt traffic to the reverse proxy, and the proxy re-encrypts the connection to Nexus.

```mermaid
flowchart LR
  C["Maven / npm / Docker / Browser"] -->|"Inbound HTTPS"| RP["Reverse proxy / TLS terminator"]
  RP -->|"Internal HTTP or HTTPS"| N["Nexus Repository"]
  N -->|"Outbound HTTPS"| U["Upstream repositories"]
  N -->|"LDAPS / HTTPS"| I["LDAP / Identity / Other services"]
```

TLS does not replace authentication and authorization. A valid HTTPS connection does not prove a user has permission to publish; it only secures the channel to an endpoint whose certificate the client trusts.

## 3. Certificate and Chain of Trust Fundamentals

### 3.1. Components

| Component | Meaning |
|---|---|
| Server certificate | X.509 certificate containing the public key and server identity |
| Private key | Secret key paired with the public key; must be protected |
| Root CA | Top-level CA trusted by the truststore |
| Intermediate CA | Intermediate CA that signs server certificates or subordinate CAs |
| Certificate chain | Server certificate and intermediate(s) leading to a trusted root |
| SAN | Subject Alternative Name; holds the DNS/IP identities clients verify |
| Keystore | Store holding the private key and certificate chain for inbound TLS |
| Truststore | Store of CAs/certificates used by a TLS client to decide which servers to trust |

Servers typically send the leaf/server certificate and necessary intermediate certificates. Root CAs are usually already in the client's truststore and do not necessarily need to be sent during the handshake.

### 3.2. SAN and Hostname

The certificate must validate the exact hostname the client accesses:
- If clients call `repo.example.com`, the SAN must include DNS `repo.example.com`.
- If clients call `nexus.internal.example`, the certificate must include that DNS name.
- Accessing by IP requires a matching IP Address SAN; a DNS SAN does not substitute for an IP SAN.
- Wildcards match only according to wildcard certificate rules; do not assume `*.example.com` matches multiple levels like `a.b.example.com`.

Do not rely on the legacy Common Name as a substitute for SAN. URLs, DNS, and certificate configurations must align.

### 3.3. Certificate Chain and Trust

Example:

```text
Root CA: Example Corporate Root CA
  └── Intermediate CA: Example TLS Issuing CA
        └── Server certificate: repo.example.com
              SAN: DNS:repo.example.com
```

Clients verify:
1. The certificate is within its Not Before/Not After validity window.
2. The hostname in the URL matches a SAN.
3. The certificate signature chains up to a trusted CA.
4. Certificate usage/EKU is valid for TLS server authentication.
5. The certificate chain has not been revoked under applicable PKI policy.

If an intermediate certificate is missing, some clients might fetch it via AIA or have it cached, while other clients will fail. Servers/reverse proxies should serve the full chain according to CA guidance.

### 3.4. Keystores and Truststores Are Not the Same

| Store | Contains | Used by |
|---|---|---|
| Inbound keystore | Private key + server certificate chain | Nexus Jetty or reverse proxy |
| Outbound truststore | Trusted CA/certificates | Nexus when connecting to remote TLS |
| Client truststore | CA/certificates trusted by the client | Maven/Java, OS, Docker, Node, or specific processes |

Never copy the server's private key into a client truststore. Never distribute private keys to developers/runners; distribute only public CA certificates when internal trust is needed.

## 4. Choosing Inbound HTTPS Architecture

Sonatype describes two main options: a reverse proxy in front of Nexus handling HTTPS, or configuring Nexus/Jetty to serve HTTPS directly. A reverse proxy is the common, recommended approach for many production deployments. [Sonatype — Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html)

| Criterion | Reverse proxy TLS termination | Direct HTTPS on Nexus |
|---|---|---|
| Where certificate/private key reside | Reverse proxy/load balancer | Nexus keystore/Jetty |
| Certificate management | Centralized at the edge tier | Managed in Nexus/Jetty config |
| TLS to Nexus | Can be internal HTTP or HTTPS | HTTPS from client to Nexus |
| Best suited for | Infrastructure with standard ingress/load balancers | Simple setups without an edge proxy |
| Risks to manage | Header forwarding, backend network, timeouts | Keystore, Jetty version/configuration, restarts |

### 4.1. Reverse Proxy Model

Recommendations:
- Expose only the reverse proxy to client networks.
- Restrict the Nexus HTTP backend to a private network/interface; do not leave the backend port publicly open.
- Have the proxy preserve `Host` and forward scheme/IP headers as configured.
- If end-to-end encryption is required, use HTTPS between the proxy and Nexus as well and verify the backend certificate.
- Configure upload body sizes/timeouts large enough for big artifacts.
- Trust forwarded headers only from controlled proxies; do not let external clients spoof headers directly.
- Use stable DNS hostnames and certificates with matching SANs.

### 4.2. Direct HTTPS Model

Use when Nexus must serve HTTPS directly:
- Generate a private key and CSR through an approved PKI workflow.
- Obtain the server certificate and intermediate chain from the CA, then package them into a keystore containing the private key and certificate chain.
- Configure the Jetty HTTPS connector according to the Nexus version.
- Choose the HTTPS port and update firewall rules.
- Set the Base URL to HTTPS.
- Test browser, Maven/npm/Docker, and REST clients after restarting.
- If using SNI/multiple certificates, follow Jetty/Nexus guidance for your exact version.

**Version note:** Nexus Repository 3.81 and later use Jetty 12. Legacy direct HTTPS configurations may require updates. Do not copy Jetty XML files from older versions to newer ones without checking release/configuration documentation. [Sonatype — Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html)

## 5. Configuring a Reverse Proxy with Nginx

Illustrative example of Nginx TLS termination at `repo.example.com`, forwarding to internal Nexus listening on HTTP port 8081. Depending on your deployment, ports/context paths may differ.

```nginx
server {
    listen 443 ssl;
    server_name repo.example.com;

    ssl_certificate     /etc/nginx/tls/repo-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/repo-private.key;

    # Maximum upload size must accommodate large artifacts.
    client_max_body_size 1g;

    proxy_send_timeout 120s;
    proxy_read_timeout 300s;
    proxy_request_buffering off;
    proxy_buffering off;

    location / {
        proxy_pass http://127.0.0.1:8081/;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;

        proxy_pass_header Server;
    }
}
```

Points to verify before use:
- `repo-fullchain.pem` contains the server certificate and intermediate chain in the format Nginx expects.
- The private key matches the public key in the certificate.
- Nginx is built with the SSL module and uses protocols/ciphers aligned with current organizational security baselines.
- The Nexus backend port is accessible only to the reverse proxy and necessary internal hosts.
- `client_max_body_size` and timeouts are sufficient for large images/layers/archives.
- Do not introduce slashes/context paths that conflict with Nexus's URI mapping.
- If deploying under a subpath like `/nexus`, `proxy_pass` and the Nexus context path must match.
- Test the Nginx configuration with `nginx -t` before reloading.

Sonatype provides Nginx/Apache reverse proxy examples covering `Host`, `X-Forwarded-For`, `X-Forwarded-Proto`, timeouts, and large uploads. Real configurations must match the running topology and version. [Sonatype — Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html)

### 5.1. Why Are Forwarded Headers Needed?

When TLS terminates at the proxy, the Nexus backend may only see HTTP. The `X-Forwarded-Proto` header indicates the client originally used HTTPS; `Host` preserves the public hostname; `X-Forwarded-For` records the client address across proxy hops.

Incorrect headers or Base URL can cause:
- UI links generated with the `http` scheme.
- Redirects to incorrect URLs.
- Wrong hostnames in callbacks/REST endpoints.
- Broken cookies or authentication redirects.
- Some clients receiving inconsistent artifact download URLs.

Nexus must trust forwarded headers only from trusted reverse proxies. Backend firewalls and proxy configs must prevent external clients from sending forged headers directly.

### 5.2. Base URL

Once the public endpoint is working:
1. Open the Base URL setting according to your UI/version.
2. Enter the full public URL, e.g., `https://repo.example.com`.
3. If using a context path, reflect the actual path.
4. Check UI links, redirects, email links, and repository URLs.
5. Test Maven/npm/Docker/Helm endpoints from the consumer network.

Base URL does not replace reverse proxy routing; both must agree.

## 6. Direct HTTPS with Nexus/Jetty

Use direct HTTPS when there is no reverse proxy or the architecture requires Nexus to terminate TLS.

General workflow:
1. Create a private key and CSR through an approved PKI process.
2. Obtain the server certificate and intermediate chain from the CA.
3. Package the private key and chain into a keystore format supported by Nexus/Jetty.
4. Place the file in a protected location; grant read permission only to the Nexus service user.
5. Configure the HTTPS connector per documentation for the exact Nexus release.
6. Select the HTTPS port and update firewall rules.
7. Restart during a change window.
8. Set the Base URL to HTTPS.
9. Test the handshake, hostname, chain, browser, and repository clients.
10. Schedule renewal ahead of expiration.

Example of inspecting a Java keystore:

```bash
keytool -list -v \
  -keystore /path/to/nexus-inbound-keystore.p12 \
  -storetype PKCS12
```

This command only reads keystore contents; never pass passwords directly into shell history or command logs. Verify the private key alias, chain length, and validity dates.

Sonatype documents direct Jetty HTTPS using a keystore and SSL connector configuration in Nexus properties/Jetty. Specific parameters depend on version; from Nexus 3.81 onward, Jetty 12 introduces changes compared to legacy Jetty configs. [Sonatype — Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html)

## 7. Outbound TLS: Helping Nexus Trust Upstreams

Inbound certificates help clients trust Nexus. Outbound trust helps Nexus trust remote HTTPS servers when proxies fetch artifacts, connect to LDAPS, authentication realms, or other HTTPS services.

### 7.1. Truststore in the Nexus UI

Sonatype supports centralized management of remote SSL certificates:
1. Open **Settings → SSL Certificates**.
2. The account requires the `nx-ssl-truststore` privilege.
3. Click **Add Certificate**.
4. Use **Load from server** with the remote HTTPS URL or **Paste PEM** per your PKI process.
5. Inspect Subject, Issuer, and certificate details.
6. Verify the certificate/CA with the owner or an independent PKI channel.
7. Only after verification, click Add Certificate.
8. Test the proxy request or outbound connection and monitor logs.

Nexus can load certificates directly from a remote server and uses HTTP proxy settings if configured. With TLS inspection, corporate proxies often re-sign certificates using an internal CA; trust the inspection CA according to policy. [Sonatype — Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html)

### 7.2. Trust the CA or Trust the Leaf Certificate?

Prefer trusting a managed internal CA that has a rotation process if the PKI model allows it. Trusting individual leaf/server certificates can force truststore updates every time a certificate renews. Do not import a root CA broader than needed; an overly broad trust anchor increases blast radius if that CA is compromised.

Do not import a certificate just because a browser displays a warning or because downloading the certificate succeeded. Before trusting, verify its fingerprint and issuer via an independent channel.

### 7.3. Custom Java Truststore

Managing trust via `keytool`/JVM properties is an advanced option. Example of importing a CA into a truststore:

```bash
keytool -importcert \
  -alias internal-upstream-ca \
  -file internal-upstream-ca.pem \
  -keystore /data/nexus/custom-truststore.p12 \
  -storetype PKCS12
```

After creating it:
- Protect the file and password.
- Configure JVM `trustStore`/`trustStorePassword` per Nexus/runtime documentation.
- Ensure the Nexus process has read access.
- Restart if JVM startup property changes require it.
- Test the remote proxy repository.
- Document the alias, fingerprint, CA owner, and expiration date.

Do not set an empty custom truststore that replaces the default truststore and accidentally drops public CAs needed by other upstreams. Understand how the runtime merges or replaces trust anchors before overriding JVM defaults.

## 8. Outbound HTTP/HTTPS Proxy

Many environments block direct Internet access. Nexus needs a proxy server to fetch from Maven Central, the npm registry, Docker Hub, or other upstreams.

Configure via **Settings → HTTP** according to your UI/version:
- Enable HTTP Proxy or HTTPS Proxy as appropriate.
- Enter the hostname/IP and port; the host field does not take a full URL.
- If the proxy requires authentication, configure valid credentials.
- Declare Hosts to Exclude for upstreams that must connect directly.
- Set connection/socket timeouts according to latency.
- Test each proxy repository from the Nexus server.

Nexus uses outbound HTTP(S) for remote repositories; Settings → HTTP manages global proxies, timeouts, retries, and user-agent customization. Users modifying these settings require the `nx-settings` privilege. [Sonatype — HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html)

### 8.1. TLS-Intercepting Proxy

Some proxies decrypt and re-encrypt HTTPS using a certificate issued by a corporate CA. Flow:

```mermaid
flowchart LR
  N["Nexus outbound client"] -->|"TLS to corporate proxy"| P["TLS inspection proxy"]
  P -->|"TLS with upstream"| U["Public upstream"]
  CA["Corporate inspection CA"] -. "must be trusted by Nexus" .-> N
```

Nexus must trust the CA used to re-sign certificates. If you configure only the HTTP proxy without trusting the CA, you may hit `PKIX path building`/`unknown CA` errors or `SSLHandshakeException`.

Do not disable certificate verification to bypass errors. Obtain the CA from the network/PKI team, verify its fingerprint, import it into the Nexus truststore, and test the remote repository.

### 8.2. Auto-Blocking Proxy Repositories

Nexus can automatically block a proxy repository when the remote is unavailable if Auto Blocking Enabled is turned on. When blocked, cached content may still be served, but Nexus will not query the remote for new components. After fixing network issues, inspect the Blocked/Auto Blocking status and remote status. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html)

## 9. Client Trust: Maven, npm, Docker, Helm, and curl

Nexus's certificate must be trusted by clients. Trust configured inside the Nexus server does not automatically install CAs onto developer laptops or CI runners.

### 9.1. Maven/Java

Maven typically runs on a Java runtime. If Nexus uses an internal CA:
- Install the corporate CA into the OS/JVM truststore per policy.
- Or configure a dedicated truststore via JVM options for the Maven process.
- Verify which JDK Maven is using; do not assume the shell's JDK matches the runner's runtime.
- Keep `settings.xml`/server credentials separate from the truststore.

Verification:

```bash
keytool -printcert -sslserver repo.example.com:443
mvn -U dependency:get -Dartifact=org.example:demo:1.0.0
```

Maven debug mode may print URLs or sensitive configs; enable it only in controlled labs/logs and redact credentials before saving.

### 9.2. npm/Node.js

Node.js may use a trust store different from the OS depending on the build/runtime and configuration. Install the internal CA on runners per the active Node/OS policy; verify the exact Node version and certificate behavior. Never use `strict-ssl=false` or disable TLS verification to work around CA errors.

Test from the exact environment running npm:

```bash
npm config get registry
npm ping --registry=https://nexus.example.com/repository/npm-group/
```

If using scoped registries, verify the URL host/path and credentials. TLS trust and npm authentication are separate layers.

### 9.3. Docker/OCI

The Docker client/daemon must trust the registry endpoint's CA:
- Install the CA into the trust location supported by the Docker Engine/daemon on that OS.
- Restart/reload the daemon per platform instructions.
- If the registry uses a dedicated port or subdomain, the SAN must match the hostname the client uses.
- With TLS termination at a reverse proxy, the certificate must match the registry hostname and Docker routing.
- Do not use an insecure registry as a production workaround.

Verify login/pull from the target host:

```bash
docker login repo.example.com
docker pull repo.example.com/docker-group/library/alpine:3.20
```

The Docker daemon may run on a different host than the Docker CLI; trust certificates must be installed on the daemon host according to the platform.

### 9.4. Helm OCI

Helm OCI uses the registry host and HTTP(S) trust of its runtime/client. Verify the CA in the trust store of the environment running Helm and test login/pull from the actual runner.

```bash
helm registry login repo.example.com \
  --username "$NEXUS_USER" \
  --password "$NEXUS_TOKEN"
```

Do not confuse certificate errors with 401/403. If the TLS handshake fails, Nexus has not yet evaluated repository-level authorization.

### 9.5. curl

```bash
curl --fail --show-error \
  --cacert ./corporate-root-ca.pem \
  https://repo.example.com/
```

The `--cacert` flag applies only to that curl command. With public CAs already trusted by the OS, no extra flag is required. Avoid `-k`/`--insecure` because it disables certificate and hostname verification.

## 10. Inspecting Certificates and Handshakes

### 10.1. Checking from the Client

```bash
openssl s_client \
  -connect repo.example.com:443 \
  -servername repo.example.com \
  -showcerts \
  -verify_return_error
```

- `-connect`: TCP address and port.
- `-servername`: sends SNI; critical when a reverse proxy hosts multiple hostnames/certificates.
- `-showcerts`: displays the certificate chain sent by the server.
- `-verify_return_error`: fails the test if verification produces an error.

Inspect the leaf subject/SAN, issuer, validity, chain, and verify return code. Seeing `CONNECTED` alone is not enough to conclude a certificate is valid.

### 10.2. Inspecting a Certificate File

```bash
openssl x509 -in repo-server.pem -noout \
  -subject -issuer -dates -ext subjectAltName

openssl x509 -in repo-server.pem -noout -fingerprint -sha256
```

Cross-check the fingerprint with the value provided by the CA/PKI owner through an independent channel.

### 10.3. Checking Java Trust

```bash
keytool -list -v \
  -keystore /path/to/truststore.p12 \
  -storetype PKCS12
```

Confirm the alias, owner/issuer, validity, and fingerprint. Do not assume trust is right merely because an alias exists; the alias might hold the wrong certificate or an expired one.

### 10.4. Checking HTTP After TLS

```bash
curl -sS -D - -o /dev/null https://repo.example.com/
curl -sS -D - -o /dev/null \
  https://repo.example.com/repository/maven-public/
```

TLS may succeed while HTTP still returns 401/403/404 due to authentication, authorization, or repository paths. Separate handshake results from HTTP responses.

## 11. Certificate Lifecycle Management

### 11.1. Before Deployment

Verify:
- SAN includes every hostname clients use.
- Not Before/Not After dates are valid.
- Key algorithm/size and signature algorithm meet the PKI baseline.
- Server Authentication EKU is present.
- Private key has restricted file permissions and is never sent over chat/email.
- Intermediate chain is complete.
- Fingerprint is verified.
- DNS/load balancers point to the right endpoint.
- Certificate store format/alias is correct.

### 11.2. Renewal and Rotation

1. Monitor expiration dates automatically.
2. Request new certificates ahead of expiry per PKI SLA.
3. Verify SAN, issuer, chain, and fingerprint.
4. Update the certificate/keystore on the reverse proxy or Nexus.
5. Verify private key match and file permissions.
6. Test config (e.g., `nginx -t`) before reloading.
7. Reload/restart using supported methods.
8. Test across multiple client types and runners.
9. Monitor for handshake/HTTP errors.
10. Revoke or retire the old certificate per policy after the transition stabilizes.

If using a multi-node load balancer, update every necessary listener/backend and check each endpoint individually. A new certificate on one node does not mean the entire cluster is updated.

### 11.3. Backup and Secret Handling

- Back up keystores/private keys in encrypted, access-controlled storage.
- Store CA chains/public certificates and renewal details.
- Back up modified reverse proxy configs and Nexus properties.
- Store keystore passwords in a secret manager, separate from backup files.
- Test restores.
- Maintain an audit record of who changed certificates and when.

Never share private keys for debugging. If a certificate/key is compromised, revoke/rotate and investigate under incident procedures.

### 11.4. Upgrading Nexus and Java

Nexus 3.87.x and later move to bundled Java 21; default Java truststores from previous installations are not automatically reused. If you added CAs to Java `cacerts` for proxy repositories, LDAP, or SAML, you must reconfigure certificate trust using the supported method for the new release. Nexus 3.81+ uses Jetty 12, so direct HTTPS connectors must be reviewed during upgrades. [Sonatype — Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html) [Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html)

Do not assume upgrades preserve custom JVM truststores or Jetty XML files. Include certificate/trust configuration in the upgrade runbook and test both inbound and outbound TLS afterward.

## 12. Diagnosing HTTPS/TLS Errors

| Error/symptom | Possible cause | Check |
|---|---|---|
| `PKIX path building failed` | Client/Nexus does not trust CA chain | Issuer, chain, process truststore |
| `unable to find valid certification path` | Missing CA/intermediate or wrong truststore | Full chain and alias |
| `certificate_unknown` / `unknown_ca` | Peer does not trust certificate | Determine whether error is client-side or Nexus outbound |
| `hostname mismatch` | SAN does not match URL hostname | URL, DNS, SAN, and SNI |
| `certificate has expired` | Leaf/intermediate/root expired | Check each certificate |
| `handshake_failure` | TLS protocol/cipher/SNI/client cert mismatch | OpenSSL, proxy/server logs, client version |
| Browser works, Maven fails | JVM truststore differs from OS/browser | `JAVA_HOME`/process runtime |
| Maven works, Docker fails | Docker daemon trust differs from JVM | Install CA on daemon host |
| TLS inspection proxy fails | Nexus does not trust inspection CA | Settings → SSL Certificates |
| UI returns `http` URLs after HTTPS | Wrong forwarded proto/Base URL | Proxy headers and Base URL |
| Large artifact upload returns 413 | Reverse proxy body limit too low | Nginx `client_max_body_size`/load balancer |
| Upload timeout | Proxy timeout/buffering/connection limit | `proxy_send`/`read` timeout and Nexus logs |
| Reverse proxy 502 | Backend down, wrong port/context, or upstream TLS error | Curl from proxy to Nexus, proxy logs |
| 404 after TLS succeeds | Wrong repository path/base path | HTTP route and repo URL |
| Remote proxy blocked | Auto-blocking after remote outage | Proxy status, remote health, cache |
| Outbound TLS breaks after upgrade | Java runtime/truststore changed | Reconfigure CA and test remote |
| New certificate works intermittently | Nodes/replicas out of sync | Check each IP/backend |

### 12.1. Diagnostic Tree

```mermaid
flowchart TD
  A["Client request to Nexus"] --> B{"TCP connects?"}
  B -->|No| C["DNS, route, firewall, listener, port"]
  B -->|Yes| D{"TLS handshake succeeds?"}
  D -->|No| E["SAN, SNI, chain, expiry, truststore, protocol"]
  D -->|Yes| F{"HTTP status?"}
  F -->|401/403| G["Credentials, realm, privileges"]
  F -->|404| H["Repository path, routing, context path"]
  F -->|413/502/504| I["Proxy body limit, backend, timeout"]
  F -->|2xx| J["Verify artifact/hash and client workflow"]
```

For outbound proxies:
1. Verify Nexus can reach the proxy host/port.
2. Check proxy authentication.
3. Check the TLS inspection CA in the Nexus truststore.
4. Check remote repository status and Auto Blocking.
5. Check upstream certificate hostname/SNI, chain, and validity.
6. Test requests directly from the Nexus host/network path.

Do not use insecure curl flags, disable hostname verification, or turn off TLS validation as a long-term fix.

## 13. Production Checklist

### Inbound
- [ ] Public hostname has stable DNS.
- [ ] Certificate SAN matches the hostname/port clients use.
- [ ] Full chain is configured.
- [ ] Private key is protected.
- [ ] TLS protocols/ciphers match organizational baseline.
- [ ] Nexus backend is not publicly accessible bypassing the reverse proxy.
- [ ] `Host`/`X-Forwarded-Proto`/`X-Forwarded-For` are accurate.
- [ ] Base URL and context path match.
- [ ] Body limit/timeouts are adequate for large artifacts.
- [ ] HTTP redirect/disable policy is verified.
- [ ] Maven/npm/Docker/Helm/REST clients are tested.

### Outbound
- [ ] Nexus reaches remotes via network/proxy.
- [ ] Remote certificate chain is trusted.
- [ ] TLS inspection CA is verified before import.
- [ ] Proxy credentials are stored securely.
- [ ] Auto Blocking and cache behavior are understood.
- [ ] LDAPS/OIDC/remote repositories are tested.
- [ ] Java/Nexus upgrades include a truststore migration step.

### Lifecycle
- [ ] Certificate owner and expiry monitoring are assigned.
- [ ] Renewal/rotation schedule exists.
- [ ] Keystore/private key backups are encrypted.
- [ ] Certificate/config rollback plan exists.
- [ ] Logs/audits and incident runbooks are in place.
- [ ] New certificates are tested from multiple clients.

## 14. Lab: HTTPS for Nexus via Nginx

**Objective:** clients access Nexus over HTTPS; the Nexus backend is reachable only from the proxy; clients trust the CA; outbound proxy remotes also work.

### Part A — Prepare Certificates

1. Create a lab CA and server certificate for DNS `repo.lab.example`.
2. Ensure the SAN contains the exact hostname.
3. Provide the intermediate chain if the CA uses an intermediate.
4. Save the private key with restricted permissions.
5. Verify subject, issuer, SAN, dates, and SHA-256 fingerprint.

### Part B — Nginx Termination

1. Install the full chain and private key into Nginx.
2. Create an HTTPS server block proxying to the Nexus backend.
3. Forward `Host`, `X-Real-IP`, `X-Forwarded-For`, and `X-Forwarded-Proto`.
4. Set appropriate upload sizes/timeouts.
5. Run `nginx -t`, then reload.
6. Block direct backend access from client networks.

### Part C — Client Trust

1. Install the lab CA into the test runner's trust store.
2. Use `openssl s_client` to verify chain/SNI.
3. Use `curl --cacert` to GET the UI and repository URLs.
4. Test Maven/npm/Docker clients in the lab environment.
5. Confirm clients do not need to bypass certificate verification.

### Part D — Outbound Trust

1. Create a Raw/Maven proxy pointing to a lab HTTPS upstream with an internal CA.
2. Attempt a request and record the error before Nexus trusts the CA.
3. Add the CA via Settings → SSL Certificates after verifying its fingerprint.
4. Re-request the artifact.
5. Check remote status/logs and perform a download readback.

### Part E — Rotation

1. Issue a new certificate with the same endpoint SAN.
2. Update the reverse proxy.
3. Reload and verify the new chain/fingerprint.
4. Test browser, Java/Maven, and Docker clients.
5. Revoke the old certificate per policy.
6. Record the change, expiry, and rollback steps.

## 15. Self-Check Questions

1. How do inbound TLS and outbound TLS differ in terms of endpoints?
2. Why does trusting a CA in Nexus not automatically make a laptop trust Nexus?
3. How does SAN differ from Common Name?
4. How do a leaf certificate, intermediate, and root CA link together?
5. How does a keystore differ from a truststore in data and purpose?
6. Why is reverse proxy TLS termination commonly placed in front of Nexus?
7. What does the `X-Forwarded-Proto` header tell Nexus?
8. Why is it necessary to preserve the `Host` header and keep Base URL consistent?
9. What file/key types are needed for direct HTTPS via Jetty?
10. What Jetty change in Nexus 3.81+ should be noted?
11. Where in the UI does Nexus manage outbound trusted certificates?
12. When do you need to trust a TLS inspection proxy's CA?
13. Why should you never import a certificate without checking its fingerprint?
14. Where can Maven's truststore differ from the browser/OS?
15. How can the Docker CLI and daemon use different trust contexts?
16. Why is `curl -k` not a production fix?
17. How does a 401/403 after handshake differ from a PKIX failure?
18. When should you inspect Nginx 413, 502, and 504 errors?
19. How does upgrading to Nexus 3.87+ affect custom Java truststores?
20. What checklist items must be completed before rotating a certificate?

## 16. Official Documentation

1. [Sonatype – Configuring SSL](https://help.sonatype.com/en/configuring-ssl.html) — inbound/outbound TLS, trusting remote certificates, direct HTTPS, and reverse proxies.
2. [Sonatype – Run Behind a Reverse Proxy](https://help.sonatype.com/en/run-behind-a-reverse-proxy.html) — Nginx/Apache, TLS termination, forwarded headers, upload/timeout, and context paths.
3. [Sonatype – HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html) — outbound HTTP/HTTPS proxy, timeouts, and authentication.
4. [Sonatype – Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — HTTPS proxy truststore, blocked, and auto-blocking.
5. [Sonatype – Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html) — Java runtime/truststore and HTTPS configuration during upgrades.
6. [Sonatype – Docker Registry](https://help.sonatype.com/en/docker-registry.html) — Docker port connectors and reverse proxy SSL.
7. [OpenSSL — s_client](https://docs.openssl.org/master/man1/openssl-s_client/) — inspecting TLS handshakes and certificate chains.
8. [Java keytool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/keytool.html) — viewing/importing certificates and managing keystores/truststores.
9. [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — TLS 1.3 protocol specification.

> **Completion criteria:** clients connect via HTTPS to the right hostname and verify the full chain; reverse proxy or Jetty is properly configured; Nexus trusts HTTPS upstreams; Maven/npm/Docker/Helm/REST clients operate without disabling verification; certificates have owners, expiry monitoring, rotation, backup, and rollback; TLS errors are cleanly distinguished from HTTP/auth/repository errors.