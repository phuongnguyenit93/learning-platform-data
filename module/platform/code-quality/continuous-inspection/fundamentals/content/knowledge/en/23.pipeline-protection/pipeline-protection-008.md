# Handling Certificates, Proxies, and Connections to the Analysis Server

In CI pipelines, scanners or build plugins must connect to the quality analysis server to download configurations, submit reports, and receive processing status. Connections may traverse corporate proxies, firewalls, or TLS inspection layers. If certificates are untrusted, proxies are misconfigured, or runners cannot reach the endpoint, analysis can halt before generating a report.

Connection errors must be distinguished from code quality failures. DNS failures, timeouts, proxy authentication errors, or TLS handshake errors do not mean source code passed or failed a quality gate; they represent an incomplete analysis state. Pipelines must surface accurate statuses and retain sufficient logs for investigation.

This lesson covers verifying the connection path from runner to analysis server, validating TLS certificates, configuring proxies for Java/Gradle/Maven, handling mutual TLS (mTLS), and protecting credentials in CI.

## 1. Understanding the Connection Path

An analysis run typically involves the following components:

- CI runner or agent executing builds and scanners.
- DNS resolving the analysis server hostname to an IP address.
- Firewalls and routing permitting the runner to reach the required port.
- HTTP/HTTPS proxy forwarding outbound or internal-network connections.
- TLS securing the connection and verifying server identity.
- Analysis server receiving reports, processing data, and returning status.
- Analysis token or other authentication mechanism determining scanner permissions.

~~~mermaid
flowchart LR
    A[CI runner] --> B[DNS]
    B --> C{Proxy present?}
    C -->|Yes| D[HTTP/HTTPS proxy]
    C -->|No| E[Firewall and routing]
    D --> E
    E --> F[TLS handshake]
    F --> G[Analysis server]
    G --> H[Receive report and return result]
~~~

The diagram depicts layers to inspect, not the topology of any specific organization. Before changing configurations, identify the hostname and port, runner type, whether the scanner runs on host or container, proxy path, trust store used, and whether the server requires a client certificate.

Proxy settings on a host do not mean containers automatically inherit the same configuration. Likewise, the OS trust store is not necessarily the trust store used by the JVM or scanner.

## 2. Distinguishing Server Certificates and Client Certificates

TLS uses digital certificates to verify identity and establish encrypted connections. In CI, distinguish two roles.

### Server Certificates

The analysis server sends its certificate chain during the TLS handshake. The runner verifies:

- The certificate is valid and not expired.
- The URL hostname matches Subject Alternative Name (SAN).
- The certificate is signed by a CA trusted by the trust store.
- Required intermediate certificates are in the chain or properly supplied.
- TLS version and ciphers are supported by the client.

If the server uses an internal CA, the runner must trust that CA. If a corporate proxy performs TLS inspection, the runner may receive a certificate signed by the proxy's CA instead of the server's original certificate. In that case, install only the official CA supplied by the network/security team and verify its fingerprint through a trusted channel.

### Client Certificates

Some servers require mutual TLS (mTLS): in addition to the runner verifying the server certificate, the runner must present a client certificate and prove possession of the corresponding private key. Client certificates are typically provisioned for CI workloads or service identities.

Client certificates differ from analysis tokens:

- Client certificates authenticate identity at the TLS layer.
- Application tokens govern permissions to upload or read data on the analysis service.
- A system may require both, or only one of the two.

Do not grant private keys to jobs that do not need mTLS, and never commit keystores containing private keys into repositories.

## 3. Trust Chains and TLS Verification Errors

A trust chain links a server certificate up to a root Certificate Authority (CA) already trusted by the client. A chain typically comprises a server certificate, intermediate CA, and root CA.

If a server omits required intermediate certificates, clients may fail to build a trust path even if the root CA is in the trust store. Expired certificates, hostname mismatches, or untrusted CAs also cause TLS handshakes to fail.

| Message or symptom | Possible cause | Verification direction |
|---|---|---|
| `PKIX path building failed` | Java cannot construct a trusted certificate chain | Check CA, intermediate chain, and JVM trust store |
| `unable to find valid certification path` | JVM does not trust the CA signing the server certificate | Identify the trust store the Java process actually uses |
| `certificate has expired` | Server certificate or CA has expired | Check validity dates and certificate renewal schedule |
| `hostname verification failed` | URL hostname mismatches SAN | Use the hostname matching the certificate |
| `unable to get local issuer certificate` | Missing CA or intermediate | Check chain sent by server/proxy |
| `handshake_failure` | TLS/cipher mismatch or client certificate required | Inspect TLS logs on both sides |
| `connection reset during handshake` | Proxy, firewall, or server closed the connection | Check network and server logs |

Never resolve errors by disabling certificate validation or accepting all certificates. Doing so removes server identity verification and can allow analysis tokens to be sent to spoofed endpoints.

## 4. Testing Connectivity from the Exact Runner

A URL opening on a laptop does not prove a CI runner can reach it. Runners may sit in different subnets, use different DNS, lack proxies, or run inside containers with separate trust stores. Test from the exact environment running the scanner.

### DNS and TCP

~~~bash
nslookup analysis.example.internal
~~~

On Linux you can use:

~~~bash
getent hosts analysis.example.internal
nc -vz analysis.example.internal 443
~~~

Replace sample hostnames with real hostnames. A successful TCP check only proves a connection can open; it does not prove TLS or application authentication works.

### HTTP and TLS

~~~bash
curl -v https://analysis.example.internal/
~~~

A `401` or `403` response can still show that DNS, TCP, and TLS succeeded; in that case inspect application authentication and permissions. Never put tokens in URLs or enable verbose logging if commands might print headers containing credentials.

### Inspecting the Certificate Chain

~~~bash
openssl s_client -connect analysis.example.internal:443 -servername analysis.example.internal -showcerts
~~~

The `-servername` SNI parameter matters when servers use virtual hosting or multiple certificates on the same IP. Inspect the returned subject/SAN, issuer, validity period, and chain.

If the scanner runs in a container, run checks inside that container or a diagnostic container sharing the same network, DNS, proxy, and trust configuration. Results from the host are insufficient to conclude the container is properly configured.

## 5. Configuring Proxies for Runners and Scanners

Proxies can be configured at the runner, container, JVM, build tool, or scanner level. These layers do not automatically inherit one another's settings.

### Proxy Environment Variables

Many CLI tools recognize common environment variables:

~~~bash
HTTPS_PROXY=http://proxy.example.internal:8080
HTTP_PROXY=http://proxy.example.internal:8080
NO_PROXY=localhost,127.0.0.1,.example.internal
~~~

Variable names and casing depend on tools or runtimes. Check documentation for your runner, container image, and scanner. `NO_PROXY` lists internal hostnames or domains accessed directly; supported syntax varies across HTTP libraries.

Never embed usernames/passwords directly inside proxy values if there is risk of logging or process metadata exposure. Use organization- and tool-supported proxy authentication mechanisms, provisioning credentials through secret stores.

### HTTP CONNECT

When accessing HTTPS through an HTTP proxy, clients typically send a `CONNECT` request to establish a TCP tunnel to the target hostname and port. Once the proxy approves, the TLS handshake proceeds through that tunnel.

- Cannot reach proxy: check DNS, routing, or firewall to the proxy.
- Proxy returns `407`: check proxy authentication.
- `CONNECT` denied: check proxy policy and hostname/port allowlist.
- `CONNECT` succeeds but TLS fails: check trust chain, TLS inspection, hostname, and certificate.
- TLS succeeds but returns `401`/`403`: check authentication or authorization on the analysis server.

Distinguishing these stages prevents changing trust stores when the actual problem is the proxy rejecting `CONNECT`.

## 6. Configuring Proxies for Java, Gradle, and Maven

Java build tools generally run inside a JVM. Thus, shell-level proxy settings may not suffice if the JVM or HTTP library ignores environment variables.

### JVM System Properties

Java supports proxy properties such as:

~~~text
-Dhttp.proxyHost=proxy.example.internal
-Dhttp.proxyPort=8080
-Dhttps.proxyHost=proxy.example.internal
-Dhttps.proxyPort=8080
-Dhttp.nonProxyHosts=localhost|127.*|*.example.internal
~~~

Properties can be passed via `JAVA_TOOL_OPTIONS` or runner JVM options, yet verify the actual process receives them. `http.nonProxyHosts` uses `|` as a separator per Java convention; it does not necessarily match `NO_PROXY` syntax.

Do not store proxy passwords in committed configuration files. If the proxy requires authentication, use separately managed credentials and check which HTTP library the scanner uses.

### Gradle

Gradle can accept JVM system properties in `gradle.properties` or via JVM options. Example configuration containing no secrets:

~~~properties
systemProp.http.proxyHost=proxy.example.internal
systemProp.http.proxyPort=8080
systemProp.https.proxyHost=proxy.example.internal
systemProp.https.proxyPort=8080
systemProp.http.nonProxyHosts=localhost|127.*|*.example.internal
~~~

If placed in the repository, store only approved hostnames, ports, and non-sensitive values. You can place separate settings in the runner's user home or inject via CI environment so every developer machine is not forced onto the same proxy.

Gradle daemons can retain JVMs and settings across builds. When changing JVM options or proxy settings, restarting the daemon may be necessary:

~~~bash
./gradlew --stop
./gradlew help
~~~

Stop only daemons belonging to the appropriate workspace/job; do not stop shared runner processes if it affects other jobs.

### Maven

Maven typically configures proxies in `settings.xml`, not the project POM:

~~~xml
<settings>
  <proxies>
    <proxy>
      <id>corp-proxy</id>
      <active>true</active>
      <protocol>http</protocol>
      <host>proxy.example.internal</host>
      <port>8080</port>
      <nonProxyHosts>localhost|127.*|*.example.internal</nonProxyHosts>
    </proxy>
  </proxies>
</settings>
~~~

If the proxy requires a username/password, do not put credentials in committed settings files. Use a dedicated settings file generated in a protected workspace or an organization-approved secret injection mechanism; restrict file read permissions and delete it once the job finishes.

The example above illustrates an HTTP proxy used to tunnel HTTPS. Some environments require configuring additional protocols, repository mirrors, or custom authentication. Check effective settings and secret-redacted logs.

## 7. Configuring the Trust Store for the JVM

The JVM validates certificates against the trust store used by the runtime. Default trust stores can differ across JDK distributions, container images, or Java versions. If an internal CA is absent from that trust store, scanners can throw PKIX errors.

Obtain CA certificates from official sources provided by infrastructure/security teams. Verify fingerprints via an independent trusted channel. Never download an arbitrary certificate from a failing endpoint and blindly trust it.

### Creating a Dedicated Trust Store

You can create a dedicated trust store for the scanner or job rather than modifying a shared system trust store:

~~~bash
keytool -importcert \
  -alias corp-analysis-ca \
  -file corp-root-ca.pem \
  -keystore ci-truststore.p12 \
  -storetype PKCS12
~~~

The command prompts for a password if none is supplied via parameters. In CI, retrieve passwords from a secret store and avoid exposing them in command lines or logs. Even though trust stores hold public CA certificates, file integrity and modification permissions must still be controlled.

List entries:

~~~bash
keytool -list -keystore ci-truststore.p12 -storetype PKCS12
~~~

### Directing the JVM to Use a Custom Trust Store

~~~text
-Djavax.net.ssl.trustStore=/secure/path/ci-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

Trust store passwords must be passed via a secure mechanism supported by the runner/JVM; never commit them to repositories. Some scanners or HTTP libraries maintain separate trust configurations and ignore the default JSSE trust store. Check product documentation and startup logs.

### Installing CAs into the OS Trust Store

If a container or runner uses the OS trust store, install the internal CA at the proper location and update the trust database per the base image's instructions. Methods vary across Debian/Ubuntu, Alpine, RHEL, and minimal images. Build managed images or install CAs in a controlled setup step.

Do not import a server leaf certificate as a long-term trusted CA if policy mandates trusting the CA. Leaf certificate pinning suits only specific designs and demands a clear rotation process.

## 8. Proxies with TLS Inspection

Some corporate proxies decrypt and inspect HTTPS traffic by generating a new certificate for the target hostname signed by the proxy's internal CA. This is TLS inspection.

Common symptoms:

- The certificate issuer inside the runner differs from the issuer seen on direct access.
- A browser on a corporate laptop connects while a CI container reports PKIX errors.
- `curl` on the host works while a JVM inside a container fails.
- The scanner reports certificate path errors even though the server certificate is valid outside the proxy network.

Handling:

1. Confirm the organization runs TLS inspection for that endpoint.
2. Obtain the official root/intermediate CA from the network/security team.
3. Verify the fingerprint and trust scope.
4. Install the CA into the trust store actually used by the scanner.
5. Retest TLS from the exact runner/container.
6. Confirm the proxy does not alter or block required scanner requests.

Do not add proxy CAs to every environment if only one runner needs connectivity. Never disable TLS inspection or bypass proxies without approval from networking and security teams. If an internal endpoint needs a bypass, document hostname, reason, and scope per policy.

## 9. Connections Requiring Mutual TLS (mTLS)

Some internal analysis services require a client certificate to authenticate the runner. The runner needs a keystore holding the client certificate and matching private key; the trust store still needs the CA to verify the server certificate.

| Component | Contents | Used for |
|---|---|---|
| Trust store | Trusted root/intermediate CAs | Verifying the server |
| Key store | Client certificate and private key | Proving runner identity |
| Analysis token | Application-layer credential if required by the service | Granting upload or read permissions |

Certificates and private keys should be issued by the organization's PKI and stored in a secret manager or secure credential vault. If generating a PKCS12 file inside a job is necessary, decode it from the secret store into a temporary directory with restricted permissions—never write it to a workspace uploaded as an artifact.

The JVM can accept the keystore path via properties:

~~~text
-Djavax.net.ssl.keyStore=/secure/path/ci-client.p12
-Djavax.net.ssl.keyStoreType=PKCS12
~~~

Keystore passwords must be passed via secure mechanisms supported by the JVM and runner. Never write passwords in committed build files or logs. Delete temporary files once the scanner finishes and ensure the runner is wiped clean.

Enable mTLS only when required by the endpoint. When enabled, confirm the certificate has valid client-auth usage, is not expired, chains to a server-trusted CA, and hostname/SNI remains valid. Client certificate failures can manifest as handshake failures or server-closed connections; cross-check client and server logs.

## 10. Checking Endpoints and HTTP Responses

Scanners may require a base URL, project key, and specific API endpoints. Wrong URL paths or pointing at the wrong environment can lead to `404`, redirects, or authenticating against another server.

Before running analysis, confirm:

- Correct scheme, normally HTTPS in environments holding source code or credentials.
- Hostname matches certificate SAN and DNS.
- Port matches the published listener.
- Base path is correct if the server is deployed under a context path.
- Runner is allowed to reach the endpoint across firewalls/proxies.
- Scanner uses the exact URL for development, staging, or production.
- Redirects do not unexpectedly forward tokens to other hosts.

Do not place tokens in URLs. Query strings can be logged in proxy logs, access logs, or diagnostic history. Use headers or authentication mechanisms supported by the scanner.

| Code or status | Common meaning | Handling |
|---|---|---|
| 200/204 | Endpoint responded successfully | Verify this is the right endpoint for the scanner |
| 301/302 | Redirect | Check target URL, HTTPS, and credential forwarding policy |
| 400 | Invalid request | Check endpoint, parameters, and API version |
| 401 | Unauthenticated or invalid credential | Check token/certificate and how the scanner passes credentials |
| 403 | Identified but insufficient permission or policy-blocked | Check scopes, project permissions, and proxy policies |
| 404 | Wrong path, project, or nonexistent endpoint | Check base URL, context path, and project key |
| 407 | Proxy requires authentication | Check proxy credentials from secret store |
| 429 | Rate-limited or quota reached | Check quota, retry policy, and concurrency |
| 5xx | Server or proxy error | Check health, server logs, and proxy logs |
| Timeout | No response within time limit | Check DNS, routing, firewall, proxy, and system load |

HTTP codes are only initial signals; products may use custom codes or response bodies. Do not print response bodies that might contain sensitive data to public logs.

## 11. Layer-by-Layer Diagnostic Workflow

When a scanner cannot connect to the server, investigate from lower layers upward. Do not simultaneously alter proxy, trust store, and token, as doing so obscures the root cause.

1. **Verify target configuration:** are hostname, port, scheme, base path, and environment correct?
2. **Test DNS:** does the runner resolve the hostname to the expected address?
3. **Test TCP:** can the runner open a connection to the proxy or server?
4. **Check proxy:** are JVM properties picked up by the scanner process? Does the proxy permit `CONNECT` to host/port?
5. **Check TLS:** are certificate chain, SAN, expiry, SNI, and trust store valid?
6. **Check mTLS:** if required, are client certificate and private key valid?
7. **Check application authentication:** is the token passed correctly and still valid?
8. **Check authorization:** does the scanner identity have permissions on the target project?
9. **Check service health:** is the server up, within quota, and accepting requests?
10. **Rerun scanner:** only after fixing the root cause, rerun on the same recorded commit and configuration.

~~~mermaid
flowchart TD
    A[Scanner cannot connect] --> B{DNS resolves?}
    B -->|No| C[Check DNS and hostname]
    B -->|Yes| D{TCP to proxy/server succeeds?}
    D -->|No| E[Check routing, firewall, and port]
    D -->|Yes| F{Proxy CONNECT succeeds?}
    F -->|No| G[Check proxy auth and allowlist]
    F -->|Yes| H{TLS handshake succeeds?}
    H -->|No| I[Check chain, trust store, SAN, and mTLS]
    H -->|Yes| J{HTTP auth succeeds?}
    J -->|No| K[Check token, scope, and project permission]
    J -->|Yes| L{Server processes report?}
    L -->|No| M[Check API, quota, and server health]
    L -->|Yes| N[Read analysis results and quality gate]
~~~

## 12. Keeping Secrets and Certificates Safe in CI

Public CA certificates are not secrets, yet private keys and keystore passwords are authentication data requiring protection. Proxy credentials and analysis tokens must likewise be managed as secrets.

- Store tokens, proxy passwords, private keys, and keystore passwords in a secret store.
- Grant secrets only to jobs that genuinely need to connect.
- Never commit keystores containing private keys or config files containing passwords.
- Never upload secrets, temporary keystores, or credential files into artifacts/caches.
- Do not enable shell tracing or debug logging when secrets are passed.
- Create temporary files with restricted read permissions and delete them after use.
- Use isolated runners or clean workspaces for jobs handling sensitive credentials.
- Do not grant secrets to jobs executing PR code from forks or untrusted sources.
- Monitor expiration dates for certificates, tokens, and proxy credentials.
- Record audit metadata like credential ID, owner, and expiry; never log secret values.

If a client certificate's private key is exposed, revoke the certificate and issue a new one per PKI procedures. If an analysis token leaks, revoke/rotate the token; deleting files from the working tree is insufficient if credentials appeared in Git history or logs.

## 13. Tracking Certificate Expiration and Rotation

Certificates expire. Without tracking, pipelines can suddenly break when certificates expire or CAs are replaced.

Maintain an inventory containing:

| Field | Contents |
|---|---|
| Certificate ID | Certificate identifier or alias |
| Owner | PKI or endpoint management team |
| Hostname/identity | Server hostname or client identity |
| Issuer | Issuing CA |
| Not Before / Not After | Start and expiration timestamps |
| Fingerprint | Fingerprint for cross-verification |
| Trust/key store location | Where the certificate is configured |
| Environment | Runners, containers, or services using it |
| Rotation plan | Assignee, timing, and verification method |
| Status | Active, renewal pending, revoked, or expired |

### Server Certificate Replacement Process

1. The endpoint management team announces the new certificate and required chain.
2. Verify issuer, SAN, fingerprint, and validity dates over a trusted channel.
3. If the CA changed, update runner/container trust stores per procedure.
4. Test connectivity from a representative CI environment.
5. Run a test analysis and confirm upload succeeds.
6. Monitor runners still using old trust stores before removing obsolete CAs.

Do not delete an old CA too early if valid endpoints or runners still depend on it. Conversely, do not keep a revoked or untrusted CA merely to avoid pipeline disruption.

### Client Certificate Replacement Process

Issue a new certificate, update the secret store, test mTLS on a safe job, then revoke the old certificate once cutover finishes. If an old certificate is compromised, revoke it immediately and restore connectivity using new credentials per incident response procedures.

## 14. Distinguishing Connection Errors from Quality Gate Outcomes

Pipelines need clear statuses so infrastructure incidents are not confused with code quality results.

| Status | Meaning | Reporting approach |
|---|---|---|
| Connection failed | Endpoint unreachable or TLS failed | Analysis failed/incomplete; no gate conclusion |
| Authentication/authorization failed | Server reachable but credentials invalid or insufficient permissions | Halt upload/analysis step and request permission fix |
| Analysis incomplete | Scanner did not finish or failed to send full data | Never treat as passed |
| Analysis completed, gate failed | Server finished processing but quality conditions unmet | Display gate conditions and findings |
| Analysis completed, gate passed | Analysis finished and all configured gate conditions passed | Proceed per review/merge workflow |
| Report upload uncertain | Client timed out after sending, unsure if server received | Check run/project on server before resending |

If a scanner times out after sending a request, the server may have received the report even though the client got no response. Before retrying, check the CI run or task ID on the service if available to prevent duplicate submissions.

For required checks, connection failures or incomplete analyses must not be interpreted as quality gate passed. Fail-open/fail-closed policies should be decided by the organization based on risk level and availability requirements.

## 15. Certificate, Proxy, and Connectivity Checklist

- [ ] Hostname, port, base path, and environment of the analysis server are identified.
- [ ] Whether the scanner runs on host or inside a container is confirmed.
- [ ] DNS and TCP are tested from the exact runner.
- [ ] Whether the runner goes through a proxy is verified.
- [ ] Proxy `CONNECT`, allowlist, and proxy authentication are checked separately.
- [ ] Server certificate is valid and SAN matches hostname.
- [ ] Certificate chain includes all required intermediates and a trusted root CA.
- [ ] The actual trust store used by the JVM/scanner/container is identified.
- [ ] Internal CAs or TLS inspection CAs are installed only from official sources with verified fingerprints.
- [ ] Certificate validation or hostname verification is never disabled to bypass errors.
- [ ] If using mTLS, client certificates and private keys are securely stored, valid, and fit for purpose.
- [ ] Proxies, tokens, and keystore passwords are absent from source, logs, artifacts, and caches.
- [ ] JVM, Gradle, or Maven proxy configurations are verified in the actual running process.
- [ ] Analysis tokens have permissions scoped to the exact project without excessive admin rights.
- [ ] Certificates, tokens, and proxy credentials have owners, expirations, and rotation plans.
- [ ] Pipelines distinguish connection failures, incomplete analysis, and failed quality gates.
- [ ] Results after fixing connectivity are confirmed on the exact commit and CI run.

Handling certificates, proxies, and analysis server connectivity should be done layer by layer: DNS and networking, proxy, TLS trust, client authentication, application authorization, and service status. When trust stores are properly configured, proxies are declared for the exact processes, and credentials are protected, scanners submit reports reliably. More importantly, pipelines separate infrastructure errors from quality outcomes, helping teams make decisions grounded in valid evidence.
