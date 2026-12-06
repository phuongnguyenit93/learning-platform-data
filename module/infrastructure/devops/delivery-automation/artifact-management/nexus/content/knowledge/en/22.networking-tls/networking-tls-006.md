# Configuring an HTTP Proxy for Outbound Connections

## Lesson Objectives

Nexus Repository frequently runs on corporate networks that prohibit direct Internet access. When developers download dependencies from Maven Central, the npm registry, or PyPI via a Nexus proxy/group repository, the upstream requests are made by the **Nexus server**. If the firewall only allows Internet access through a centralized proxy, Nexus must be configured with an outbound HTTP/HTTPS proxy to fetch metadata and artifacts from remote repositories.

Proper configuration lets Nexus reach upstreams in compliance with network policy, authenticate to the proxy when required, bypass the proxy for internal hosts, trust TLS certificates from an inspection proxy, and emit logs for troubleshooting. Misconfiguration commonly surfaces as timeouts, `407 Proxy Authentication Required`, `403`, DNS failures, or `PKIX` certificate errors.

This lesson belongs to the **Networking and TLS** chapter of the Sonatype Nexus Repository operations module for managing and distributing artifacts in build/release pipelines. After this lesson, you will be able to:

- Distinguish Nexus's outbound proxy from a reverse proxy in front of Nexus, Maven/npm client proxies, and OS-level proxies.
- Trace request flows from consumers through Nexus group/proxy repositories to upstreams.
- Separately configure HTTP proxy, HTTPS proxy, host/port, and proxy authentication in the Nexus UI.
- Declare proxy-bypass hosts and understand wildcard risks.
- Use the HTTP Configuration REST API to read/update outbound settings on supported self-hosted editions.
- Configure proxies with TLS inspection and add the proxy CA to the appropriate trust store.
- Verify DNS, routing, firewalls, `CONNECT`, authentication, timeouts, and redirect allowlists.
- Use `outbound-request.log` and diagnostic loggers to pinpoint failing remote requests.
- Test proxy settings using real proxy repositories and build operational/rollback runbooks.
- Prevent proxy credential leaks and apply least privilege for settings administrators.

> **Scope:** Sonatype Nexus Repository 3.x self-hosted. Menus, REST APIs, security realms, and proxy authentication details depend on version/edition. Per current Sonatype documentation, outbound HTTP settings are under Settings → HTTP; the HTTP Configuration REST API applies to Self-Hosted. Hostnames, accounts, and addresses in examples are illustrative. Never store real credentials in lessons, Git, or logs.

## 1. Distinguishing Proxy Types in the Architecture

The word "proxy" is used in multiple places. Identify the exact component initiating the connection before modifying settings.

| Proxy type | Location | Used by | Purpose |
|---|---|---|---|
| **Nexus outbound HTTP/HTTPS proxy** | Between Nexus server and Internet/upstreams | Nexus process | Enables Nexus to reach remote repositories through controlled egress |
| **Reverse proxy** | In front of Nexus (Nginx, Apache, load balancer) | Developers/CI accessing Nexus | Publishes URLs, inbound TLS, routing, load balancing |
| **Client proxy** | On developer machines or CI runners | Maven, Gradle, npm, pip, Docker clients | Lets clients reach Nexus or the Internet |
| **OS/JVM proxy** | Server/container environment | Applications or libraries depending on config | Proxies certain processes; does not automatically replace Nexus HTTP settings |

**This lesson configures the outbound proxy used by Nexus.** Configuring an inbound reverse proxy does not change Nexus's outbound route. Setting `HTTP_PROXY` on a laptop also does not prove the Nexus process uses a proxy.

### 1.1. Request Flow Through Nexus

~~~mermaid
flowchart LR
    Client["Maven / npm / pip client"] -->|"GET repository URL"| Nexus["Nexus group"]
    Nexus --> Hosted["Hosted member"]
    Nexus --> ProxyRepo["Nexus proxy repository"]
    ProxyRepo -->|"HTTP/HTTPS via outbound proxy"| Egress["Enterprise HTTP proxy"]
    Egress -->|"Allowed upstream traffic"| Remote["Maven Central / npm / PyPI"]
    Remote --> Egress
    Egress --> ProxyRepo
    ProxyRepo --> Nexus
    Nexus --> Client
~~~

When an artifact is already cached, Nexus can serve consumers without fetching upstream for that request. Only on a cache miss or metadata refresh does a Nexus proxy repository go outbound. A successful `curl` from a laptop does not prove the Nexus server shares the same route, credentials, DNS, or CA trust.

### 1.2. Network Example

~~~text
Developer / CI
    |
    | HTTPS: https://nexus.example.org/
    v
Reverse proxy / Load balancer
    |
    | Internal HTTP/TLS
    v
Nexus Repository :8081
    |
    | Outbound HTTP/HTTPS
    v
Enterprise proxy: proxy.corp.example.org:8080
    |
    | Allowlisted destinations
    v
Remote repositories
    - repo.maven.apache.org
    - registry.npmjs.org
    - pypi.org / index.crates.io
~~~

Upstream hosts are illustrative. The firewall/network team must provide actual domains, ports, DNS resolvers, and proxy methods. Never infer production allowlists from examples.

## 2. Gathering Information Before Configuration

Collect the following details from the network/security team:

| Item | Illustrative example | What to verify |
|---|---|---|
| Proxy hostname | `proxy.corp.example.org` | DNS resolution from the Nexus host/container |
| Proxy port | `8080` | TCP listener and firewall |
| Proxy protocol | HTTP or HTTPS proxy | Which protocol the proxy endpoint supports |
| Authentication | None, Basic, or NTLM | Scheme, username, domain/host |
| Non-proxy hosts | `nexus.internal.example.org`, `*.corp.example.org` | Hosts that genuinely require direct connections |
| Upstream destinations | Maven Central, npm, PyPI | FQDNs, ports, redirects/CDNs |
| TLS inspection | Yes or No | CA chain requiring trust |
| CONNECT policy | Tunnel to 443 | Whether the proxy supports HTTPS tunneling |
| Logging/retention | Proxy access log, Nexus outbound log | Owner and retention period |

### 2.1. Defining Proxy Host and Port

Nexus's Host field accepts a hostname or IP address, not a full URL:

~~~text
Host: proxy.corp.example.org
Port: 8080
~~~

Do not enter `http://proxy.corp.example.org:8080/` into the Host field if the UI expects only a host. Protocol and port are configured separately.

Do not use `localhost` unless the proxy actually runs in the same network namespace as Nexus. In containers/Kubernetes, `localhost` usually refers to the Nexus container/pod itself.

### 2.2. Administrative Permissions

Sonatype documentation states users need the `nx-settings` privilege to view/edit HTTP settings. The REST API has dedicated permissions `nexus:settings:read` and `nexus:settings:update`. Prepare a least-privilege admin account and record current settings in a change record before altering egress routes. (Sonatype: https://help.sonatype.com/en/http-request-and-proxy-settings.html; https://help.sonatype.com/en/http-configuration-api.html)

## 3. Configuring the Outbound Proxy in the Nexus UI

### 3.1. Opening HTTP Settings

1. Log in with an account holding `nx-settings`.
2. Open **Settings → HTTP** (some UIs/versions place this under Server Administration/System).
3. Review the **Proxy Settings** section.
4. Record the current status and values before making edits.
5. Configure HTTP, HTTPS, authentication, and bypass hosts per network team inputs.
6. Save and test with a proxy repository.

Field names/groupings may vary between Nexus One UI and Classic UI; consult documentation for your exact installed version.

### 3.2. Configuring the HTTP Proxy

Under HTTP Configuration:

- Check **Enable HTTP Proxy**.
- Enter the IP or DNS name in **HTTP Proxy Host** (not a URL).
- Enter **HTTP Proxy Port**.
- If the proxy requires authentication, enable **Enable HTTP Authentication** and supply credentials.

Example:

| Field | Illustrative value |
|---|---|
| Enable HTTP Proxy | Enabled |
| HTTP Proxy Host | `proxy.corp.example.org` |
| HTTP Proxy Port | `8080` |
| Enable HTTP Authentication | Per policy |
| Username / Password | Retrieved from secret vault |
| NTLM Host / Domain | Only if the proxy requires NTLM |

An HTTP proxy typically handles plain HTTP requests directly and can handle HTTPS via a `CONNECT` tunnel. Exact capabilities depend on the proxy server and corporate policy.

### 3.3. Configuring the HTTPS Proxy

If your environment provides a dedicated HTTPS proxy endpoint:

- Check **Enable HTTPS Proxy**.
- Enter the HTTPS Proxy Host and port.
- If the endpoint requires auth, enable Enable HTTPS Authentication and enter details.
- Verify the proxy endpoint has a valid TLS certificate and Nexus trusts the issuing CA.

HTTP proxy and HTTPS proxy can be two different servers/ports. Sonatype allows configuring them independently; the Host field takes an IP/DNS name, not a URL. (https://help.sonatype.com/en/http-request-and-proxy-settings.html)

### 3.4. Proxy Authentication

Depending on the proxy and Nexus version, Sonatype documents authentication via username/password or NTLM hostname/domain. Do not assume all proxies support the same mechanism:

- **No authentication:** use only if the network team confirms the proxy allows Nexus's source IP.
- **Basic:** uses username/password; protect credentials with TLS over untrusted networks.
- **NTLM:** requires exact username, host, and domain.
- **IP-based proxy policy:** may not require app credentials, but requires allowlisting Nexus's egress IP.

Do not use personal accounts as proxy credentials for long-running servers. Provision a service identity with an owner, least privilege, expiry/rotation, and auditing.

## 4. Configuring Proxy-Bypass Hosts

### 4.1. Non-Proxy Hosts

The **Hosts to exclude from HTTP/HTTPS Proxy** field lets Nexus connect directly to declared hosts. Those requests bypass the proxy.

Example:

~~~text
nexus-metadata.internal.example.org
*.corp.example.org
mirror.infra.example.net
~~~

Sonatype supports adding hostnames and using the `*` wildcard, such as `*.example.com`. Verify exact matching behavior on your running version and test both apex hostnames and subdomains. (https://help.sonatype.com/en/http-request-and-proxy-settings.html)

### 4.2. When Should You Bypass?

You may bypass for internal mirrors, internal management hosts, or approved monitoring endpoints. Never bypass public hosts simply as a "quick fix" for proxy errors.

Adding `*` or overly broad suffixes to the non-proxy list allows requests to evade egress controls and firewall logging. Keep a small allowlist with an owner and periodic reviews.

### 4.3. Verifying Bypass Hosts

| Host | Expectation | Evidence |
|---|---|---|
| `repo.maven.apache.org` | Via proxy | Request appears in proxy access logs |
| `registry.npmjs.org` | Via proxy | Request appears in proxy access logs |
| `mirror.infra.example.net` | Direct if approved | Nexus outbound log and network flow |
| `unknown-public.example` | Per default route/policy | Never add ad-hoc bypasses |

A successful request absent from proxy logs could be due to a cache hit, a non-proxy rule, or an alternate route. Correlate `outbound-request.log` and proxy access logs by timestamp to tell them apart.

## 5. Timeouts, Retries, and User-Agent

Beyond proxies, HTTP settings govern requests to remote repositories. Per Sonatype's current HTTP settings UI documentation, defaults are:

| Setting | Default value in UI docs | Meaning |
|---|---:|---|
| Connection/Socket Retry Attempts | 2 | Number of times Nexus retries failed requests |
| Connection/Socket Timeout | 20 seconds | Wait time to establish initial connection |
| Request Timeout | 20 seconds | Wait time for a response after connecting |
| Keep Alive Duration | 30 seconds | Duration to keep idle connections for reuse |
| Buffer Size | 8 KB | Read/write buffer size |

Current HTTP Configuration API docs may list different default connection/socket timeouts than the UI page; read your instance's effective settings rather than hardcoding documented numbers. (https://help.sonatype.com/en/http-request-and-proxy-settings.html; https://help.sonatype.com/en/http-configuration-api.html)

### 5.1. Timeouts Do Not Fix Firewall Denies

Raising timeouts helps only when a remote/proxy is reachable yet slow to respond. If DNS is wrong, the proxy port is closed, no route exists, or a firewall drops packets, raising timeouts merely delays the failure.

### 5.2. Retries Do Not Replace Error Handling

Nexus automatically retries certain I/O errors. Errors like `UnknownHostException`, `ConnectException`, `SSLException`, or `NoRouteToHostException` may not be retried under the same mechanism. Check logs before raising retry counts; retrying repeatedly against fixed misconfigurations only creates extra traffic and wait time.

### 5.3. User-Agent Customization

Some firewalls/proxies require or classify requests by `User-Agent`. Nexus includes a setting to append a custom string to `User-Agent`. Use a short value without secrets, control characters, or sensitive metadata. Coordinate with the network team before changing it.

## 6. HTTP Configuration REST API

For Nexus Repository **Self-Hosted**, Sonatype provides the HTTP Configuration API to manage outbound HTTP settings. This is an outbound configuration API, not a repository component API.

### 6.1. Reading Current Configuration

Endpoint:

~~~http
GET /service/rest/v1/http
~~~

Requires the `nexus:settings:read` privilege. Example:

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_ADMIN_USER:$NEXUS_ADMIN_PASSWORD" \
  -H "Accept: application/json" \
  "https://nexus.example.org/service/rest/v1/http"
~~~

Password fields in the response are redacted. Never treat redacted placeholders as actual credentials to submit back; manage secrets via a vault and your instance schema.

### 6.2. Updating Configuration

Endpoint:

~~~http
PUT /service/rest/v1/http
Content-Type: application/json
~~~

Requires `nexus:settings:update`. The API body contains `nonProxyHosts`, `userAgent`, `timeout`, `retries`, `httpProxy`, and `httpsProxy`. Illustrative payload:

~~~json
{
  "nonProxyHosts": [
    "nexus-metadata.internal.example.org",
    "*.corp.example.org"
  ],
  "userAgent": "nexus-egress-prod",
  "timeout": 30,
  "retries": 2,
  "httpProxy": {
    "enabled": true,
    "host": "proxy.corp.example.org",
    "port": "8080",
    "authInfo": {
      "enabled": true,
      "username": "<PROXY_SERVICE_USER>",
      "password": "<INJECT_FROM_SECRET_STORE>",
      "ntlmHost": "",
      "ntlmDomain": ""
    }
  },
  "httpsProxy": {
    "enabled": true,
    "host": "proxy.corp.example.org",
    "port": "8080",
    "authInfo": {
      "enabled": true,
      "username": "<PROXY_SERVICE_USER>",
      "password": "<INJECT_FROM_SECRET_STORE>",
      "ntlmHost": "",
      "ntlmDomain": ""
    }
  }
}
~~~

This is an illustrative payload based on documented schemas; confirm required fields, empty/null handling, and credentials against your instance's OpenAPI spec. Before sending `PUT`:

1. `GET` the current configuration.
2. Save the redacted configuration in the change record.
3. Prepare the full payload matching the schema.
4. Confirm existing timeout/retry/non-proxy values that must be preserved.
5. Inject passwords from a secret manager in a secure automation environment.
6. Execute `PUT` inside a change window, then `GET` again to verify.
7. Test an outbound request and record results.

Do not `PUT` a partial payload if the API expects the full model; doing so can wipe out existing non-proxy hosts, timeouts, or `User-Agent` values. Never commit payloads containing passwords to Git, tickets, or logs.

### 6.3. Deleting HTTP Settings

The API documentation includes a `DELETE` endpoint to clear outbound HTTP settings, requiring `nexus:settings:update`. This stops Nexus from routing through the proxy; do not use it as a casual production reset test. For rollback, restore the previous configuration from the change record and verify upstream connectivity. (Sonatype: https://help.sonatype.com/en/http-configuration-api.html)

## 7. TLS Inspection and Proxy Certificate Trust

### 7.1. Why Do HTTPS Requests Fail with PKIX After Enabling a Proxy?

Some enterprise proxies perform TLS inspection: the proxy terminates TLS toward the client and re-issues a certificate for the upstream hostname signed by an internal CA. Nexus sees the proxy-signed certificate rather than the remote host's original public chain.

By default, Nexus Repository trusts CAs in JVM `cacerts`; if the proxy CA is absent from the trust store Nexus uses, requests can fail with:

~~~text
PKIX path building failed
SunCertPathBuilderException:
unable to find valid certification path to requested target
~~~

Sonatype Support updated guidance for this case on 2026-03-24, recommending trusting the proxy's CA via the trust store rather than repeatedly adding individual upstream leaf certificates. (https://support.sonatype.com/hc/en-us/articles/23899141705363-Repository-How-to-trust-the-SSL-certificate-issued-by-the-HTTP-proxy-server-in-Nexus-Repository-3)

### 7.2. Obtaining and Verifying the CA Certificate

The network/security team must supply the TLS inspection proxy's official CA certificate through an authenticated channel. Never grab an arbitrary certificate off a failing connection and trust it without verifying issuer/fingerprint.

Sonatype's guide demonstrates using `keytool` via the proxy to print the certificate chain:

~~~bash
keytool \
  -J-Dhttps.proxyHost=proxy.corp.example.org \
  -J-Dhttps.proxyPort=8080 \
  -printcert -rfc \
  -sslserver repo.maven.apache.org:443
~~~

The output may contain multiple certificates. Verify the proxy CA certificate with the network/security team, matching fingerprint and issuer before importing. Distinguish the proxy CA from the leaf certificate of `repo.maven.apache.org`.

### 7.3. Adding the CA to the Nexus Trust Store

Per Sonatype guidance:

1. Open **Server Administration → Security → SSL Certificates**.
2. Click **Add Certificate**.
3. Choose **Paste PEM** or your version's import action.
4. Paste the verified PEM certificate.
5. Click **Load Certificate**.
6. Review Issuer/Subject and details.
7. Only when confirmed as the approved CA, click **Add Certificate to Truststore**.
8. Re-test the HTTPS proxy repository.

Never import a certificate simply copied from an error log; this modifies a trust boundary. If the enterprise rotates CAs periodically, maintain a rotation schedule, overlap period, audit trail, and old CA removal procedure.

### 7.4. If the Proxy Does Not Perform TLS Inspection

When a proxy only tunnels HTTPS via `CONNECT`, Nexus validates the upstream certificate through its normal trust chain. You do not need to import a proxy CA simply because an HTTP proxy is in use. Determine whether the proxy tunnels or terminates/re-signs TLS before modifying the trust store.

Never disable SSL validation or switch remote URLs to HTTP to work around PKIX errors.

## 8. DNS, Firewalls, and CONNECT

### 8.1. Checking from the Exact Network Namespace

Test from the actual machine/container/pod running Nexus, not solely from a laptop:

- DNS resolves the proxy hostname.
- TCP connects to the proxy host/port.
- Routing to the proxy and upstreams is permitted by policy.
- Outbound firewall rules for Nexus's subnet/NAT IP are open.
- The proxy permits Nexus's source and required destination FQDNs.
- HTTPS proxying supports `CONNECT` to port 443 if tunneling is used.

Linux example:

~~~bash
getent hosts proxy.corp.example.org
nc -vz proxy.corp.example.org 8080
~~~

Test HTTP proxy connectivity with `curl`:

~~~bash
curl -I \
  --proxy http://proxy.corp.example.org:8080 \
  https://repo.maven.apache.org/maven2/
~~~

If the proxy requires authentication, supply authorized test credentials securely. Never pass `-k` to skip certificate validation.

### 8.2. CONNECT and Allowlists

When a client accesses HTTPS via an HTTP proxy, it typically issues `CONNECT` to establish a tunnel. Proxies/firewalls must permit the destination `host:port`. Repositories can redirect to CDNs or secondary hostnames; inspect outbound request logs and proxy logs to allowlist the exact destinations needed.

Do not allowlist only the initial hostname if redirects lead elsewhere. Conversely, do not open `*.com` or `*` to handle redirects; ask the network team to approve observed FQDNs.

### 8.3. Checking Proxy Policy and Egress IP

If the proxy allowlists by source IP, verify the actual egress IP Nexus uses, including NAT gateways and node failover paths. In HA/Kubernetes, individual nodes/pods may traverse different routes/NATs. Success from one node does not guarantee all nodes share the same egress policy.

## 9. End-to-End Testing with a Nexus Proxy Repository

Verification does not stop at UI Save. You must trigger live requests through the proxy.

### 9.1. Preparing a Test Proxy Repository

Use a proxy repository with a valid remote URL for its format, such as a Maven Central proxy. Confirm the repository is online, the remote URL is exact, per-repository HTTP request settings do not unexpectedly override globals, the test cache can trigger a cache miss, and the tester role has read access.

### 9.2. Cache Miss Testing

Pick an artifact/version absent from the proxy cache or use a dedicated test coordinate. Fetch through Nexus from a client:

~~~bash
mvn -U dependency:get \
  -Dartifact=org.apache.commons:commons-lang3:3.17.0 \
  -DremoteRepositories=nexus-test::default::https://nexus.example.org/repository/maven-central-proxy/
~~~

Coordinates and commands are illustrative; adapt repository IDs/URLs to your environment. Correlate:

1. Client request arrives at Nexus.
2. Nexus `outbound-request.log` logs the upstream URL.
3. Enterprise proxy access log records the request from Nexus's egress IP.
4. Nexus returns the artifact to the client.
5. A second fetch may be a cache hit and emit no outbound request.

Cached artifacts can make tests pass even when outbound proxying is broken. Always confirm a genuine cache miss and inspect outbound logs.

### 9.3. Testing HTTPS and Authentication

Test upstream HTTP, upstream HTTPS, proxy auth, bypass hosts, redirects/CDNs, and TLS inspection/CA trust separately. Record status, latency, bytes, request/thread IDs, and timestamps for log correlation.

## 10. Diagnosing Outbound Requests

### 10.1. outbound-request.log

Sonatype documents that starting in Nexus Repository **3.59.0**, `outbound-request.log` tracks outbound HTTP requests. It logs method, URL, status code, bytes sent/received, response time, and thread context. Per Sonatype guidance, the log rotates daily and retains 90 days of compressed logs by default. This is the primary log for linking inbound requests to proxy repository outbound requests. (https://support.sonatype.com/hc/en-us/articles/115015441707-How-to-Debug-Outbound-HTTP-Requests-in-Repository-3)

Sample entries:

~~~text
[time] - "GET https://repo.maven.apache.org/maven2/... HTTP/1.1" 200 ...
[time] - "GET https://repo.maven.apache.org/maven2/... HTTP/1.1" 407 ...
~~~

`407` usually signals proxy authentication issues. `3xx` indicates redirects; `403` can come from proxy policy or upstream. Check proxy access logs to see which hop generated the response.

### 10.2. Detailed Outbound Logger

You can set the `org.sonatype.nexus.httpclient.outbound` logger to `DEBUG` via Logging Configuration to inspect request/response summaries. Sonatype documentation from 3.59.0 onward favors `outbound-request.log` for basic tracing; enable `DEBUG` only briefly when deeper detail is needed.

If enabling detailed header logging, evaluate the risk of logging sensitive headers such as `Authorization`/cookies/proxy auth. Restrict duration, log read permissions, and retention. Return the logger to `INFO` after troubleshooting. (Sonatype: https://support.sonatype.com/hc/en-us/articles/115015441707-How-to-Debug-Outbound-HTTP-Requests-in-Repository-3)

### 10.3. Correlating Inbound and Outbound

Use timestamps/thread IDs/URLs to link `request.log` or inbound logs, `outbound-request.log`, proxy access logs, firewall/NAT flow logs, and upstream responses. If an inbound group GET produces no outbound request, the artifact may have been served from hosted/cache or rejected prior to fetching. If an outbound URL appears in Nexus logs yet is absent from proxy logs, check non-proxy hosts, routing, and node egress.

## 11. Common Errors and Resolutions

| Symptom | Possible cause | Check |
|---|---|---|
| `407 Proxy Authentication Required` | Wrong credentials/NTLM or proxy requires another auth scheme | Verify secret, domain/host, and auth scheme |
| `403` from proxy | User/IP/URL not allowlisted, policy blocks `CONNECT` | Inspect proxy access/security logs |
| `UnknownHostException` for proxy | DNS failed to resolve proxy hostname | Check DNS from Nexus container/pod |
| `Connection refused` | Wrong port, proxy listener down, or firewall reject | Check TCP host/port |
| `Connect timed out` | Firewall drop, routing/NAT, or overloaded proxy | Check routing, firewall flows, proxy load |
| `NoRouteToHostException` | Network lacks route or router/firewall blocks | Check subnet, gateway, egress |
| `PKIX path building failed` | Nexus does not trust TLS inspection/upstream CA | Verify CA and import into truststore |
| `HTTP 502/504` | Proxy cannot reach upstream or timed out | Check DNS, routing, proxy health |
| `3xx` redirect then failure | Redirect/CDN host not allowlisted or different TLS | Inspect outbound URL chain |
| Maven proxy fails download while UI shows online | Cache hit, per-repo HTTP override, or upstream path | Run cache miss test and check outbound log |
| Some nodes fail, others succeed | Divergent egress IP, DNS, CA trust, or configs | Compare nodes/pods and proxy/firewall logs |
| Bypass host still hits proxy | Pattern mismatch or URL uses an alias | Check actual hostname in outbound log |
| Slow request then timeout | Low socket/request timeout or slow proxy/upstream | Separate connect time from response time |

### 11.1. Distinguishing 407, 403, and 502

- **407:** proxy requires authentication or credentials are invalid.
- **403:** proxy or upstream denies based on policy/identity. Inspect response headers/body and logs to see where it originated.
- **502/504:** proxy gateway could not get a valid upstream response or exceeded timeout.

Never treat all three by blindly raising timeouts or opening firewalls broadly. First pinpoint whether the proxy or upstream generated the response.

### 11.2. PKIX and Certificate Chains

When TLS inspection is present, verify the proxy CA. Without inspection, check the upstream certificate chain, hostname/SAN, expiry, and JVM trust store. Never import arbitrary leaf certificates or disable trust validation.

### 11.3. Proxy Works Yet Repository Stays Offline

The remote repository may be blocked, the remote URL wrong, or the failure caused by remote credentials/format-specific HTTP settings rather than the global proxy. Check proxy repository status, URL, outbound blocking options, remote authentication, and `outbound-request.log`.

## 12. Safe Operations and Change Management

### 12.1. Protecting Proxy Credentials

- Use a dedicated service account for the Nexus outbound proxy.
- Store passwords/tokens in a secret manager or protected config mechanism.
- Never commit JSON payloads containing passwords to Git.
- Never log `Authorization`/proxy credentials.
- Grant HTTP settings edit permissions only to platform/network admins.
- Rotate credentials on schedule and after incidents.
- Test new credentials before revoking old ones when zero-downtime cutover is needed.

### 12.2. Least Privilege for Egress

An outbound proxy centralizes Nexus's path to the Internet; proxy policies should restrict source IP/NAT identity, upstream FQDNs/ports, `CONNECT` destinations, allowed users/services, TLS inspection/CAs, and logging/alerting. Never open the entire Internet simply because Nexus fetches dependencies; construct allowlists around formats and upstreams actually in use.

### 12.3. Rollback

1. Halt further changes and preserve logs.
2. Identify which requests fail, from which node, and whether responses originate at the proxy or upstream.
3. If needed, restore the pre-change outbound settings.
4. Verify DNS/firewalls/auth/CA before retrying.
5. Run a cache-miss test and verify proxy/outbound logs.
6. Document root cause, scope, remediation, and owner.

Never wipe caches or blob stores to fix network failures. Cache hits can temporarily mask issues; always verify with a cache miss after rollback.

## 13. Hands-On Exercises

### Exercise 1 — Configure an Outbound HTTP Proxy

The network team provides `proxy.corp.example.org:8080` requiring Basic authentication:

1. Confirm DNS/TCP from the Nexus host/pod.
2. Configure the HTTP Proxy under Settings → HTTP.
3. Populate service account credentials from the secret store.
4. Save and verify settings.
5. Perform a cache-miss fetch against a Maven proxy and inspect outbound/proxy logs.

**Outcome:** Nexus routes requests through the proxy, authenticates successfully, and serves the artifact via the repository URL.

### Exercise 2 — Configure an HTTPS Proxy and Non-Proxy Host

Configure a separate HTTPS proxy and add `mirror.infra.example.net` to the bypass list. Test one public host through the proxy and one internal host directly. Save network/proxy log evidence.

### Exercise 3 — Fix a 407 Error

A Maven proxy returns 407 after enabling the outbound proxy. Determine whether credentials are missing/wrong or an NTLM domain is misconfigured. Distinguish proxy authentication from remote repository HTTP authentication.

### Exercise 4 — Fix PKIX Caused by TLS Inspection

The proxy performs TLS inspection and Nexus fails with `PKIX path building failed`. Establish a procedure to obtain the CA from security, verify fingerprint/issuer, import into the Nexus SSL Truststore, and verify HTTPS. Explain why `curl -k` or disabling certificate validation is unacceptable.

### Exercise 5 — Investigate a 302 Redirect

Proxy logs show Nexus reaching `repo.maven.apache.org`, receiving a redirect to a CDN, and then getting `403`. Use `outbound-request.log` to identify the redirect URL, coordinate allowlisting, re-test, and archive evidence.

### Exercise 6 — HTTP Configuration API

Use `GET /service/rest/v1/http` to capture current settings; draft a `PUT` payload with proxy, timeout, retries, and `nonProxyHosts`; verify password redaction; apply in staging; `GET` again and test. State the risk of omitting existing fields in a `PUT` payload.

## 14. Acceptance Checklist

- [ ] Distinguished outbound proxy, reverse proxy, and client proxy.
- [ ] Proxy hostname/port and protocol confirmed by the network team.
- [ ] DNS/TCP/routing/firewall verified from the actual Nexus node/pod.
- [ ] HTTP and HTTPS proxies configured per actual architecture.
- [ ] Proxy authentication uses service credentials/NTLM as required.
- [ ] Non-proxy hosts form a minimal allowlist with an owner and review cycle.
- [ ] Overly broad wildcard bypasses are avoided.
- [ ] Timeouts/retries are appropriate; timeouts are not used to mask firewall denies.
- [ ] `User-Agent` customized only when required by firewall/proxy.
- [ ] REST API `GET`/`PUT` uses proper settings privileges and complete payloads.
- [ ] Passwords are absent from Git/tickets/logs and redacted on read-back.
- [ ] TLS inspection CA received via trusted channel and fingerprint/issuer verified before import.
- [ ] Certificate validation is never disabled and remote URLs are not downgraded to HTTP.
- [ ] Cache-miss test proves traffic actually traverses the proxy.
- [ ] `outbound-request.log` and proxy access logs are correlated.
- [ ] Redirect/CDN hosts checked and allowlisted under change control.
- [ ] Runbook covers 407/403/502/504, DNS, routing, PKIX, and node-specific failures.
- [ ] Rollback, credential rotation, and clear ownership are defined.

## Official References

1. [Sonatype — HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html): HTTP/HTTPS proxies, authentication, bypass hosts, timeouts/retries, and User-Agent.
2. [Sonatype — HTTP Configuration API](https://help.sonatype.com/en/http-configuration-api.html): `GET`/`PUT`/`DELETE` outbound settings and `nexus:settings:read`/`update` permissions.
3. [Sonatype Support — Trust the SSL certificate issued by the HTTP proxy server](https://support.sonatype.com/hc/en-us/articles/23899141705363-Repository-How-to-trust-the-SSL-certificate-issued-by-the-HTTP-proxy-server-in-Nexus-Repository-3): TLS inspection CAs and SSL trust store.
4. [Sonatype Support — Debug outbound HTTP requests in Repository 3](https://support.sonatype.com/hc/en-us/articles/115015441707-How-to-Debug-Outbound-HTTP-Requests-in-Repository-3): `outbound-request.log`, loggers, and redirect tracing.
5. [Sonatype Support — NXRM 3 in restricted/firewalled networks](https://support.sonatype.com/hc/en-us/articles/360049884673-Considerations-For-NXRM-3-Inside-Air-Gapped-Restricted-Firewalled-and-DMZ-Networks): egress/network considerations.
6. [Sonatype — Install Self-Hosted Nexus Repository](https://help.sonatype.com/en/install-nexus-repository.html): initial setup including outbound HTTP/HTTPS proxy.