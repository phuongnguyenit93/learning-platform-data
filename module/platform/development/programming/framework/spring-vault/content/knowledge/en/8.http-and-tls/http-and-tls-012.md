# Diagnosing DNS, TLS Handshake, and Connection Refused Errors in Spring Vault

When a Java application uses **Spring Vault** (typically via `VaultTemplate`) to read secrets, encrypt with Transit, or request certificates from PKI, a connection error to **HashiCorp Vault** can occur even before authentication. The three most commonly confused categories are **DNS resolution failure**, **failure to establish a TCP connection**, and **TLS handshake failure**. How to fix it depends on *which layer* failed; editing tokens, policies, or KV paths cannot resolve errors occurring before HTTP.

This article focuses on tracing root causes from Java error messages, testing from the actual workload runtime environment, cross-checking HTTP/TLS settings, and verifying connectivity before proceeding to workload authentication, tokens, leases, or Vault business logic.

## 1. Identify the Broken Layer Before Changing Configuration

A typical `VaultTemplate` call to `https://vault.example.internal:8200` passes through these stages:

~~~mermaid
flowchart TD
    A["Java Application / VaultTemplate"] --> B["DNS: hostname → IP"]
    B --> C["TCP: connect IP:8200"]
    C --> D["TLS: SNI, certificate, trust, protocol version"]
    D --> E["HTTP: /v1/... and status code"]
    E --> F["Vault: authentication, policy, secret engine, lease"]
    B -- "UnknownHostException" --> X["Fix DNS / hostname"]
    C -- "ConnectException / timeout" --> Y["Check port, route, Service, firewall"]
    D -- "SSLHandshakeException" --> Z["Check CA, SAN, mTLS, protocol"]
    E -- "401 / 403 / 429 / 5xx..." --> W["Read HTTP response and Vault state"]
~~~

| Application Symptom | Suspected Layer | Initial Interpretation |
| --- | --- | --- |
| `java.net.UnknownHostException`, `Name or service not known` | DNS | Hostname cannot resolve from the environment running Java. |
| `java.net.ConnectException: Connection refused` | TCP | Target or intermediary rejected the connection to IP/port; TLS never started. |
| `java.net.SocketTimeoutException: connect timed out` | TCP/network | Connection did not complete within the timeout; differs from immediate refusal. |
| `javax.net.ssl.SSLHandshakeException`, `PKIX path building failed` | TLS | Usually unable to build a trust chain for the server certificate. |
| `No subject alternative DNS name matching ...` | TLS | Target hostname is absent from the presented certificate's SANs. |
| `Received fatal alert: bad_certificate`, `certificate_required` | TLS/mTLS | One side requires or rejected the client certificate; inspect logs on both ends. |
| Received `401` or `403` from Vault | HTTP/Vault | Network and TLS succeeded enough to get a response; check authentication or policy. |
| `200`, `429`, `472`, `473`, `501`, or `503` from `/v1/sys/health` | HTTP/Vault state | HTTP communication succeeded; interpret Vault role/state rather than blaming DNS/TLS. |

**Important distinction:** `Connection refused` typically receives a fast TCP RST; `connect timed out` usually indicates routing issues, firewall drops, or an unresponsive address. `read timed out` occurs later after connecting while waiting for data. A `ResourceAccessException` or `VaultException` at the Spring layer may just be a wrapper; inspect the deepest **root cause** down the `Caused by:` chain.

## 2. Gather Evidence Inside the Actual Runtime

Before diagnosing, record the **actual Vault URI used by the application**, hostname, port, `http`/`https` scheme, workload location (personal machine, VM, container, Kubernetes), namespace name, timestamp, and error type. If a proxy or load balancer sits in the path, document the route through it. Never collect or paste tokens, private keys, secret contents, or `X-Vault-Token` headers into logs or screenshots.

The commands below use an illustrative hostname and port. Run them **from where the application executes** or from an environment sharing the same DNS, routes, network policies, and trust. Results on a laptop can differ drastically from inside a Pod.

~~~bash
export VAULT_HOST="vault.example.internal"
export VAULT_PORT="8200"
export VAULT_CA="/etc/vault/tls/ca.pem"

# 1. DNS
getent ahosts "$VAULT_HOST"
# You can use dig or nslookup if available in the environment:
dig +short "$VAULT_HOST"

# 2. TCP: connect to the Vault API port
nc -vz -w 3 "$VAULT_HOST" "$VAULT_PORT"

# 3. TLS: send the right SNI and verify hostname/certificate against a trusted CA
openssl s_client \
  -connect "$VAULT_HOST:$VAULT_PORT" \
  -servername "$VAULT_HOST" \
  -verify_hostname "$VAULT_HOST" \
  -CAfile "$VAULT_CA" \
  -verify_return_error < /dev/null

# 4. HTTP: Vault status check endpoint, no token needed
curl -sS -v --connect-timeout 5 --max-time 10 \
  --cacert "$VAULT_CA" \
  "https://$VAULT_HOST:$VAULT_PORT/v1/sys/health" \
  -o /dev/null
~~~

Set `VAULT_CA` to the actual CA path trusted by your organization; `-CAfile` and `--cacert` specify trust for **OpenSSL/curl** and **do not automatically configure JVM trust**. If `getent`, `dig`, `nc`, or `openssl` is missing from the application image, run from an authorized debug container in the same network/namespace and compare against the application Pod's path.

On Windows, verify DNS and TCP with PowerShell:

~~~powershell
Resolve-DnsName vault.example.internal
Test-NetConnection vault.example.internal -Port 8200
~~~

With `curl -v`, lines such as `Could not resolve host`, `Failed to connect`, `SSL certificate problem`, or `HTTP/1.1 403` help pinpoint the failing layer. Seeing an HTTP code proves the request cleared DNS/TCP/TLS to reach an HTTP endpoint, though you must verify that endpoint is actually Vault rather than a proxy error page.

## 3. DNS Errors: `UnknownHostException`

### Symptom

Example root of the stack trace:

~~~text
org.springframework.web.client.ResourceAccessException:
  I/O error on GET request for "https://vault.vault.svc.cluster.local:8200/..."
Caused by: java.net.UnknownHostException: vault.vault.svc.cluster.local
~~~

The JVM did not obtain a usable IP address for the hostname. Causes include a wrong Service name, wrong namespace, missing DNS record, unreachable resolver, internal DNS scoped to another network zone, or stale DNS cache entries.

### Verification Steps

1. Compare the **hostname in application configuration** against the hostname in the stack trace. The right name is the one *visible to the workload*, not necessarily the name on a developer workstation.
2. Run `getent ahosts`, `nslookup`, or `dig` directly inside the application Pod/VM. If there is no answer or the wrong address returns, check resolvers, search domains, A/AAAA/CNAME records, and DNS policies.
3. On Kubernetes, verify the Service and namespace using the full `<service>.<namespace>.svc.cluster.local` pattern. A short `vault` name resolves only via the Pod's search domains; `localhost` inside a container points to that container itself.
4. If DNS returns multiple addresses, check both IPv4/IPv6 and routing to those returned IPs. DNS *success* does not guarantee TCP/TLS *success*.
5. After fixing DNS, retest from the Java process. The JVM may cache DNS lookups per `networkaddress.cache.ttl` and `networkaddress.cache.negative.ttl`; an already-running process may not see updates immediately.

Kubernetes example:

~~~bash
# Check from a Pod in the application namespace (adjust deployment/namespace names)
kubectl -n payments exec deploy/orders-api -- \
  nslookup vault.vault.svc.cluster.local

# Check the Vault Service and EndpointSlice in the Vault namespace
kubectl -n vault get svc vault -o wide
kubectl -n vault get endpointslice \
  -l kubernetes.io/service-name=vault
~~~

`exec` requires `nslookup` inside the container; when minimal images lack tools, use an appropriately authorized debug Pod/container. If the Service exists with no ready endpoints, DNS usually still resolves the ClusterIP, yet connections fail at the TCP step.

### When DNS Resolves to the Wrong IP

When multiple internal networks or split-horizon DNS exist, compare the returned IP against the expected Service/LB IP. To test one specific IP with curl **while preserving hostname/SNI**, run:

~~~bash
curl -v --cacert "$VAULT_CA" \
  --resolve "vault.example.internal:8200:10.20.30.40" \
  "https://vault.example.internal:8200/v1/sys/health" \
  -o /dev/null
~~~

`10.20.30.40` is an illustrative address only—replace it with a verified IP. `--resolve` is useful to prove DNS points to the wrong target; it is not a durable configuration fix and should never be used to ignore DNS issues in production.

## 4. TCP Errors: `Connection refused` and `connect timed out`

DNS works, yet the client cannot open a TCP socket to Vault's API port (commonly **8200** by default). Do not confuse port **8201**, typically used for cluster communication, with the HTTP API port. After `ConnectException: Connection refused`, no HTTP request or Vault token was sent to the endpoint over that connection.

**Causes to rule out in order:**

- URI uses the wrong scheme/port or the hostname points to a different host; Vault/the listener is not running or bound only to `127.0.0.1` instead of the required interface.
- Vault container/Pod is not ready, Kubernetes Service selects the wrong labels/`targetPort`, EndpointSlice has no backends, or a load balancer routes traffic to a non-listening backend/port.
- Firewall, Kubernetes NetworkPolicy, security group, service mesh, or proxy blocks the path. Depending on configuration, this surfaces as *refused*, *timeout*, or a proxy error.
- Vault is restarting, undergoing a rollout, failing over leaders, or an individual backend is unhealthy.

Diagnose by combining **client-side** and **server-side** checks:

~~~bash
# Client side: confirm whether TCP can open
nc -vz -w 3 vault.example.internal 8200

# On the Vault host (if authorized): where is the process listening?
ss -ltnp

# On Kubernetes: port mapping, selector, endpoints
kubectl -n vault describe svc vault
kubectl -n vault get endpointslice \
  -l kubernetes.io/service-name=vault
kubectl -n vault get pods -o wide
~~~

If `nc` reports *succeeded* while `curl https://...` fails, inspect TLS/HTTP next. If connecting from inside the Vault namespace succeeds while the application namespace fails, focus on NetworkPolicies, routes, mesh, and LBs between them. If every client is refused, inspect the listener, readiness, and Service backends.

**Do not lump timeouts together:** `connect timed out` indicates the TCP handshake did not finish; `Read timed out` usually occurs after the socket is established when the server/proxy fails to return data in time. Temporarily raising timeouts helps measure latency, yet cannot fix a wrong host, wrong port, or a Service without backends.

## 5. TLS Handshake Errors: Certificates, Hostnames, Protocols, and mTLS

Production Vault should be accessed over HTTPS. The TLS handshake happens **after TCP** and **before HTTP**. The client checks the certificate chain to a trusted CA, validity dates, server name in SANs, and supported algorithms and protocols; if the listener requires mutual TLS, the server also verifies the client certificate.

### 5.1. `PKIX path building failed` or `unable to find valid certification path`

Example:

~~~text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed: sun.security.provider.certpath.SunCertPathBuilderException:
  unable to find valid certification path to requested target
~~~

The JVM cannot build a trust path from the server certificate to a trust anchor in its active truststore. Common causes include Vault using an internal CA, a missing intermediate certificate, the app running on a JRE image with a different truststore, or TLS terminating at a proxy/LB serving a different certificate.

Check these points:

1. Run `openssl s_client -showcerts -servername ...` to inspect the **actual certificate chain sent by the server**; check leaf, intermediate, and issuer certificates.
2. Run `openssl s_client ... -CAfile ... -verify_return_error` with an authorized CA to see whether OpenSSL can verify it.
3. Inspect the **truststore actually used by the JVM/Spring Vault HTTP client**. OS trust, curl trust, and JVM trust can differ.
4. Import the CA/intermediate into the truststore or client configuration through proper certificate governance; re-verify with the JVM. Keep strict access controls on any files containing private keys (if applicable).

You can list aliases without printing private keys:

~~~bash
keytool -list -v \
  -keystore /etc/vault/tls/vault-truststore.p12 \
  -storetype PKCS12
~~~

This command may prompt for a password. Never pass passwords on the command line or commit them to repositories.

### 5.2. Hostname Mismatch in SAN

An error like:

~~~text
javax.net.ssl.SSLHandshakeException:
  No subject alternative DNS name matching vault.example.internal found.
~~~

The client accesses `vault.example.internal` while the certificate lacks that name in **Subject Alternative Name (SAN)**, or the client connects directly by IP while the certificate only contains DNS SANs. CN is not a safe substitute for SANs.

Fix this by using the DNS name present in the certificate or reissuing a certificate containing valid DNS/IP SANs for the path through Vault, ingress, or load balancer. With `openssl s_client`, pass `-servername` to test SNI and `-verify_hostname` to verify SANs; completing a handshake alone does not prove hostname validity.

### 5.3. `handshake_failure`, `protocol_version`, `bad_certificate`

| Symptom | Likely Causes | Appropriate Check |
| --- | --- | --- |
| `handshake_failure`, `protocol_version` | JDK, Vault, or proxy share no compatible TLS version/cipher suite. | Compare TLS policies on both sides, test supported TLS 1.2/1.3, inspect JSSE debug. |
| `bad_certificate`, `certificate_required` | Listener/mesh requires a client certificate or rejected the cert chain, EKU, or validity dates. | Confirm the client actually sends an eligible cert/key and the server trusts the client's CA. |
| `wrong version number`, `Not an SSL/TLS record` | Sending HTTPS to a plain HTTP port or through the wrong proxy/route. | Compare scheme/port, listener TLS termination, and LB routing. |
| `Remote host terminated the handshake`, `EOFException` | Endpoint/proxy closed the connection mid-handshake; alone this does not prove the CA is wrong. | Inspect listener, ingress, service mesh logs, and actual handshake captures. |

**mTLS at the transport layer does not mean the Vault `cert` auth method.** A Vault listener/sidecar/LB can require a client certificate during the handshake while the application still authenticates via Kubernetes, AppRole, or another method. Conversely, Vault auth configuration does not automatically fix an untrusted server certificate error.

Never treat `curl -k`, a trust-all `TrustManager`, disabling hostname verification, or falling back to plaintext HTTP as permanent fixes: they mask root causes and strip away server verification.

## 6. Java/Spring Vault Configuration: Why Does `curl` Succeed While the App Still Fails?

A `curl` command succeeding with `--cacert` only confirms curl trusts that specified CA. The JVM may use a different truststore. Moreover, a single program may run multiple HTTP clients with different proxy, timeout, truststore, and SNI settings.

For applications using **Spring Cloud Vault** to configure Spring Vault, reference configuration:

~~~yaml
spring:
  cloud:
    vault:
      uri: https://vault.vault.svc.cluster.local:8200
      authentication: KUBERNETES
      kubernetes:
        role: orders-api
      ssl:
        trust-store: file:/etc/vault/tls/vault-truststore.p12
        trust-store-type: PKCS12
        trust-store-password: ${VAULT_TRUSTSTORE_PASSWORD}
~~~

Apply these properties only when your project actually uses **Spring Cloud Vault** and your version supports them. Standalone `spring-vault-core`/`VaultTemplate` can be built with a `VaultEndpoint`, `ClientAuthentication`, and a separately configured HTTP client; `spring.cloud.vault.*` properties do not automatically configure every manually instantiated `VaultTemplate`. Always verify the URI and truststore of the **client actually issuing the failing request**.

If Java TLS inspection is required, you can enable JSSE debugging **temporarily** in a controlled environment:

~~~text
-Djavax.net.debug=ssl,handshake,trustmanager
-Djavax.net.ssl.trustStore=/etc/vault/tls/vault-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

JSSE truststore flags apply to connections relying on the JVM's default trust setup; an HTTP client building its own `SSLContext` may ignore them. Supply the truststore password via your environment's secret-management mechanism rather than passing it in public command-line arguments. JSSE logs can be huge and carry sensitive connection/certificate metadata: enable only when needed, restrict access, and turn off after diagnosis.

To locate the root cause when Spring logs only `ResourceAccessException`, you can log the **exception class name** without printing tokens or payloads:

~~~java
import org.springframework.vault.core.VaultTemplate;

public final class VaultConnectivityProbe {
    private final VaultTemplate vaultTemplate;

    public VaultConnectivityProbe(VaultTemplate vaultTemplate) {
        this.vaultTemplate = vaultTemplate;
    }

    public void verify() {
        try {
            vaultTemplate.opsForSys().health();
            System.out.println("Vault health endpoint responded successfully");
        } catch (RuntimeException error) {
            Throwable root = error;
            while (root.getCause() != null && root.getCause() != root) {
                root = root.getCause();
            }
            System.err.println("Vault probe failed: "
                    + root.getClass().getName());
            // Log a filtered stack trace to internal logging if truly necessary.
        }
    }
}
~~~

This is a diagnostic probe, **not** a public user-facing health endpoint. `/v1/sys/health` can return non-200 HTTP codes when Vault is standby, sealed, or uninitialized; depending on the HTTP client, those status codes may throw an exception even though DNS/TCP/TLS all succeeded. Therefore, when the probe reports an error, check *the HTTP status and response* rather than stopping at the word “failed”.

## 7. Reading `/v1/sys/health` and Separating Connectivity Errors from Vault State

Test an HTTP GET to:

~~~text
GET https://vault.example.internal:8200/v1/sys/health
~~~

Under Vault's typical behavior (which can vary with endpoint query parameters and configuration):

| HTTP Status | Typical Meaning | Next Action |
| --- | --- | --- |
| `200` | Instance active/unsealed | Inspect workload authentication and secrets/policies if the app still fails. |
| `429` | Standby | Check routing/LB and standby handling policy. |
| `472` | DR secondary | Check cluster role and target endpoint. |
| `473` | Performance standby | Check LB traffic distribution and client support. |
| `501` | Vault uninitialized | Escalate to Vault initialization/operations checks. |
| `503` | Vault sealed | Check seal status and authorized unseal/auto-unseal procedures. |

These statuses confirm an **HTTP response was received** (assuming they actually came from Vault). They are not `UnknownHostException`, `Connection refused`, or `SSLHandshakeException`. Default status codes can also be customized via health-endpoint query parameters. When an ingress/proxy is present, distinguish codes returned by Vault from codes generated by the proxy itself.

To measure each phase's timing with curl:

~~~bash
curl -sS --connect-timeout 5 --max-time 15 \
  --cacert "$VAULT_CA" \
  -o /dev/null \
  -w 'dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s status=%{http_code}\n' \
  "https://$VAULT_HOST:$VAULT_PORT/v1/sys/health"
~~~

`time_namelookup`, `time_connect`, and `time_appconnect` are **cumulative timestamps from the start of the request**; the approximate duration of the TLS handshake alone is `time_appconnect - time_connect`. If the HTTP status is `000`, read curl's error message as well. These timings assist localization and do not replace packet captures or server-side logs behind complex proxies/LBs.

## 8. Three Practical Scenarios

### Scenario A: Pod Cannot Resolve Vault

The application reports `UnknownHostException: vault.svc.cluster.local`, yet `kubectl -n vault get svc vault` shows the Service exists. The name `vault.svc.cluster.local` is missing the namespace segment in Kubernetes FQDN syntax. If Vault resides in namespace `vault`, test from the application Pod:

~~~bash
nslookup vault.vault.svc.cluster.local
~~~

Then update the URI to `https://vault.vault.svc.cluster.local:8200` if that is the provisioned address covered by the TLS certificate. Finally verify TCP/TLS/HTTP; DNS succeeding is only step one.

### Scenario B: `curl` Succeeds, JVM Reports `PKIX path building failed`

`curl --cacert /etc/vault/tls/ca.pem` receives an HTTP status, while `VaultTemplate` fails to connect. That indicates curl was given the CA, whereas Java's truststore may still lack it. Check the truststore used by the Spring Vault HTTP client, the server cert chain, and hostname SANs; configure the CA/truststore properly and retest with Java. If the app goes through a different HTTPS proxy, compare the actual certificates on both paths.

### Scenario C: DNS Is Right, Port 8200 Is Refused

From the application Pod, `getent ahosts` returns an IP, yet `nc -vz ... 8200` reports `Connection refused`. In the Vault namespace, the Service has a selector, yet EndpointSlice shows no ready backends, or `targetPort` points to the wrong port. Inspect Pod readiness, the Service, and the Vault listener, then retest TCP. Changing Kubernetes tokens or Vault policies makes no sense yet because HTTP login has not even occurred.

### Scenario D: Returns `403 permission denied`

`curl` or Java received a genuine HTTP `403` from Vault. DNS, TCP, and TLS already succeeded enough for HTTP to flow. Now shift to checking workload identity, secrets engine paths (especially KV v1 vs. v2), policy capabilities, or token/lease state; continuing to tweak CAs or ports usually will not resolve it.

## 9. Operations, Monitoring, and Safe Error Handling

- **Observe by layer:** track DNS failures, connect refused/timeouts, TLS handshake failures, HTTP 4xx/5xx, and latency separately. Tag with logical hostname, environment, service, and correlation ID; strip tokens, ciphertext/secret payloads, private keys, and sensitive headers.
- **Set bounded timeouts:** align HTTP client connect and read timeouts with SLOs; distinguish transient network glitches from misconfiguration. Retry with backoff/jitter only for recoverable errors. Never blindly retry `PKIX`, SAN mismatch, or `403` failures indefinitely.
- **Run periodic checks:** monitor DNS resolution, TCP reachability, certificate expiry/chains, Vault health, LB/Pod readiness, and timeout trends. For HA Vault, monitor active, standby, and failover behavior separately.
- **Separate connectivity from Vault permissions:** only after an HTTP response arrives should you debug Kubernetes/AppRole auth, least-privilege policies, token/lease lifecycles, and KV/Transit/PKI. Never broaden policies just to work around a connection error.
- **Keep TLS strict:** never disable hostname/certificate verification in production; use trusted CAs, tested certificate rotation, and stable DNS names in SANs. Where a service mesh/proxy exists, identify the exact TLS termination point.

## 10. Repeatable Diagnostic Checklist

1. **Capture the root cause:** `UnknownHostException`, `ConnectException`, timeout, `SSLHandshakeException`, or an HTTP status code?
2. **Run from the real runtime:** same Pod/VM, DNS search domains, network policies, proxies, and trust as the Java client.
3. **Check DNS:** hostname, FQDN, A/AAAA records, returned IPs, and JVM DNS caching.
4. **Check TCP:** IP:8200, listener, Service/EndpointSlice, LB, firewall; distinguish refused from timeout.
5. **Check TLS:** SNI, SAN, certificate chain, JVM truststore, protocol/ciphers, and mTLS if enabled.
6. **Check HTTP:** GET `/v1/sys/health` with CA verification; distinguish responses from Vault vs. proxy.
7. **Check Spring Vault:** actual URI, HTTP client config, timeouts, proxies, and workload auth source; only then verify tokens, policies, and KV/Transit/PKI.
8. **Verify after fixing:** repeat checks from DNS through the Java call, confirm logs expose no secrets, and document reproduction and remediation steps.

**Expected outcome:** operators can pinpoint whether a request stopped at DNS, TCP, TLS, or HTTP; apply a fix matching the true root cause; and confirm `VaultTemplate` communicates with Vault over a trusted configuration with proper access control.
