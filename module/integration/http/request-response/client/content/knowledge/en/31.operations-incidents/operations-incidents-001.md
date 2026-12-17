# Host Resolution Failure or Connecting to the Wrong Endpoint

## 1. Opening Incident: Same URL Works on Developer Machine, Calls the Wrong Place in Production

The `OrderIntegration` service has an outbound HTTP client calling a partner API using a configured URL:

```text
https://api.billing.partner.example.invalid/v1/invoices
```

After a deployment, users report that invoices are not syncing. Two symptoms appear in the logs:

```text
java.net.UnknownHostException: api.billing.partner.example.invalid
```

and on several other Pods:

```text
HTTP 404 for GET https://api.billing.partner.example.invalid/v1/invoices
X-Upstream-Cluster: sandbox
```

If both are labeled “DNS error” and retries are increased, the operations team may prolong the incident. **UnknownHostException** indicates that one call path did not receive an address from the resolver; **HTTP 404 with a sandbox indicator** means the HTTP request reached **an endpoint** — but possibly the **wrong environment, wrong origin, wrong route, or wrong service**. The remediation is completely different.

An investigation might uncover:

- The `PARTNER_BASE_URL` configuration in one deployment has a misspelled hostname.
- Another Pod's ConfigMap contains the sandbox URL instead of production.
- DNS returns an unexpected address due to split-horizon DNS or a stale record.
- The JVM still uses a DNS cached address even though the new DNS record has been deployed.
- A proxy or service mesh routes traffic to the wrong backend.
- RestClient `baseUrl(...)` is overridden by an absolute request URI.
- The URL has the right hostname, but HTTP `Host`, TLS SNI, or a redirect leads to a different virtual host.

**Lesson:** “Host cannot be resolved” and “connected to the wrong endpoint” must be separated right at the **error identification** step, then verified against the **actual URL, configuration source, runtime resolver, connected address, TLS identity, proxy/route, and server response**. Do not fix by adding random `/etc/hosts` entries or disabling TLS hostname verification.

This document belongs to the **Operations and Incidents** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module — designing reliable HTTP clients for service integration from URIs, headers, methods, and responses to authentication, timeouts, retries, connections, and observability; practicing Java JDK HttpClient, Spring RestClient/WebClient, and testing abnormal network conditions. The direct topic is **“Host resolution failure or connecting to the wrong endpoint”**, from a safe diagnostic and operational perspective.

### Learning Objectives

After this lesson, learners can:

1. Distinguish DNS resolution failure from connect timeout, TLS failure, HTTP error, and successful connection to the wrong destination.
2. Trace a URL from configuration to `URI`, hostname, DNS search suffix, A/AAAA/CNAME, address selection, proxy, and actual remote endpoint.
3. Understand Java `InetAddress` DNS caching and Reactor Netty's dedicated DNS resolver, avoiding changing TTL at the wrong scope.
4. Diagnose `UnknownHostException` in JDK HttpClient/Spring RestClient and resolver errors in WebClient.
5. Inspect split-horizon DNS, Kubernetes Service DNS, CoreDNS, IPv4/IPv6, and Pod-specific `resolv.conf`.
6. Keep host/TLS SNI/SAN/`Host` consistent when checking endpoints without bypassing certificate validation.
7. Separate URL/route/redirect/proxy errors from DNS, and protect credentials, tenant boundaries, and defend against SSRF.
8. Design error-appropriate retries, low-cardinality observability, emergency runbooks, and deterministic tests for wrong hostname/wrong endpoint.
9. Verify remediation with **evidence**: canonical URL, DNS answer, actual socket/peer, server identity, route contract, and positive/negative tests.

**Illustrative environment:** Java 17, Spring Framework 6.2, Spring Boot 3.x, Reactor Netty 1.2.x, Kubernetes (CoreDNS), and JUnit 5. APIs depend on library version/backend. The domain `example.invalid` and IPs `192.0.2.0/24` and `203.0.113.0/24` in examples are documentation addresses and must **not** be treated as real reachable endpoints.

## 2. Path Map: A URL Does Not Guarantee One Socket to the Right Service

```mermaid
flowchart TD
  A["Application operation"] --> B["Endpoint config / baseUrl / URI template"]
  B --> C["URI parsing + HTTP scheme/port"]
  C --> D{"Proxy / service mesh?"}
  D -->|Direct| E["DNS resolver: host → A/AAAA / CNAME"]
  D -->|HTTP proxy| P["Resolve/connect proxy, CONNECT or forwarding"]
  E --> F["Address selection IPv4/IPv6"]
  F --> G["TCP connect or pooled connection"]
  P --> G
  G --> H["TLS handshake, SNI, cert SAN"]
  H --> I["HTTP Host/:authority, path, redirects"]
  I --> J["Load balancer / ingress / API gateway"]
  J --> K["Actual upstream app / tenant / environment"]
  K --> L["HTTP status + business response"]
```

Points where things can go wrong:

| Layer | Example cause | Symptom |
|---|---|---|
| Config | Sandbox base URL in production | HTTP 200/404 but wrong data |
| URI | Wrong host due to string concatenation | `IllegalArgumentException` or DNS for strange host |
| Local name service | `hosts` file overrides internal mapping | DNS tools and Java may differ |
| DNS resolver | NXDOMAIN/SERVFAIL/timeout | `UnknownHostException` or resolver-specific exception |
| DNS cache | Stale positive/negative cached answer | Only old Pods/JVMs affected |
| IPv4/IPv6 | AAAA returns unreachable IP | `ConnectException`/timeout despite DNS success |
| Proxy | Proxy resolves DNS instead of client DNS | Local `nslookup` does not match actual route |
| TCP | Firewall/routing or closed port | `Connection refused`/timeout |
| TLS | SNI/hostname/SAN/trust mismatch | `SSLHandshakeException` |
| HTTP redirect | `Location` points to another host | Wrong endpoint or auth leak if policy is weak |
| Gateway | Wrong host routing/default vhost | HTTP 404/421/502 or wrong service response |
| Pool/session | Old connection still points to pre-migration IP | Some calls “go to the old place” |
| Business contract | Same host, wrong path/version/tenant | HTTP 200 but wrong result or 404 |

**Layering principle:** DNS answers “which IPs belong to which hostname according to this resolver at this time”; it does **not** answer “whether the business API is the right one.” TLS proves that a server holds a valid certificate for a hostname; it does **not** prove the account, environment, or API route is correct.

## 3. Classify Errors Before Touching DNS

| Observed error/response | Phase | Is there an HTTP response? | First step |
|---|---|---|---|
| `UnknownHostException` | Name resolution | No | Read exact hostname, resolver/search domain |
| Netty `UnknownHostException` or DNS resolve timeout | Async resolver | No | Check Reactor Netty DNS config and Pod resolver |
| `UnresolvedAddressException` | Unresolved address at socket layer | No | Check URI/InetSocketAddress/resolver |
| DNS NXDOMAIN | DNS server reports name does not exist | No | Check FQDN/suffix/record |
| DNS SERVFAIL | Resolver failed to complete query | No | Check authoritative/forwarder/CoreDNS |
| DNS query timeout | No answer received within deadline | No | Check UDP/TCP 53, DNS service latency/network |
| `ConnectException: Connection refused` | IP/port may resolve; connect refused | No | Check port/service listener |
| `SocketTimeoutException` connect | Connection not established in time | No | Check route/firewall/IPv6 |
| `SSLHandshakeException` | TLS peer/trust/SNI | Not an HTTP response | Check SAN, issuer, scheme, server cert |
| HTTP `421 Misdirected Request` | HTTP/TLS virtual host/routing | Yes | Check `Host`/`:authority`, SNI, pool reuse |
| HTTP `301/302/307/308` | Server requests redirect | Yes | Check Location target and redirect policy |
| HTTP `404/401/403` | HTTP application/gateway | Yes | Check correct endpoint/env/path/auth |
| HTTP `502/503/504` | Gateway/upstream failure | Yes | Check ingress/upstream routing/capacity |
| HTTP `200`, wrong data returned | Wrong environment/tenant/service | Yes | Check contract, endpoint identity, and auth scope |

**Do not convert `UnknownHostException` into “HTTP 503” in metrics** if there was no response. Use `status=none`/`error_type=dns_resolution` on the HTTP attempt, and final operation outcome per contract.

### 3.1. DNS Failure Differs from HTTP Status Error

DNS failure occurs **before** a request is sent to the origin. Therefore, Spring `RestClient.retrieve().onStatus(...)` or `WebClient.retrieve().onStatus(...)` is **not invoked**. You must handle the I/O/client request exception and preserve the cause chain, rather than asserting a fake HTTP status.

### 3.2. “Connecting to the Wrong Endpoint” Can Still Pass TLS

If both `api.prod.example.invalid` and `api.sandbox.example.invalid` have valid certificates, calling sandbox by mistake still passes TLS. Network tests must verify **target environment, allowed hostname, API response markers, business contract, and data isolation**, not just the truststore.

## 4. DNS Concepts to Distinguish During an Incident

| Term | Meaning | Caveat |
|---|---|---|
| **A** | Hostname → IPv4 | One name can have multiple A records |
| **AAAA** | Hostname → IPv6 | IPv6 may not be reachable |
| **CNAME** | Alias → canonical name | Must follow the final chain to know the IP |
| **SRV** | Service discovery name/port/priority | HTTP client URLs usually do not query SRV automatically |
| **TTL** | Duration a DNS answer can be cached | OS/JVM/Netty caches have separate policies |
| **NXDOMAIN** | DNS name does not exist in that query | Search suffix may cause another name to still resolve |
| **NOERROR/NODATA** | Name exists but lacks the queried record type | For example, no AAAA record |
| **SERVFAIL** | DNS server failed to process the query | Does not mean the name does not exist |
| **REFUSED** | DNS server refused the query | Check ACL/policy/view |
| **Timeout** | No answer received in time | Network/forwarder/server load |
| **Recursive resolver** | Resolver handling queries on behalf of client | Cache or split DNS view |
| **Authoritative DNS** | Source publishing original zone records | May be updated while caches are not yet |
| **Split-horizon DNS** | Internal and external networks return different answers | Do not assume public DNS is the Pod's “truth” |
| **Search domain** | Suffix applied to non-absolute names | Can resolve to the wrong Service namespace |
| **FQDN** | Fully qualified domain name | Trailing dot may bypass search suffixes depending on resolver |
| **Negative caching** | Caching failed lookups | Errors may persist after fixing the DNS record |
| **DNS rebinding** | Name changes answer between check and connect | Security/SSRF risk if trusting hostname alone |

### 4.1. A Successful `nslookup` Does Not Prove Java HTTP Used the Same Resolver

For example, in a running container:
- `nslookup` queries the configured DNS nameserver.
- `getent hosts` goes through libc/NSS (which may consult `/etc/hosts`).
- JDK `InetAddress` uses JVM and OS name service logic/caching.
- Reactor Netty defaults to a **dedicated Netty asynchronous DNS resolver**.
- A proxy may resolve the destination itself on the other side of the tunnel.

Therefore, you must identify the **actual runtime process, client library, resolver, and network namespace**, rather than drawing conclusions from a laptop or a different debug Pod.

## 5. URI Before DNS: Verify Actual Scheme, Host, Port, and Path

With `java.net.URI`, a URL has these components:
- `scheme`: `http` or `https`.
- `host`: hostname used to resolve when connecting directly.
- `port`: `-1` if unspecified; HTTPS typically defaults to 443, HTTP to 80.
- `rawPath`: raw encoded path.
- `rawQuery`: query string that may contain tokens/PII.
- `fragment`: not sent in the HTTP request target.
- `userinfo`: should not be allowed on outbound integration endpoints.

A wrong character, misplaced `/` or `@`, port in the wrong position, or passing a path containing `https://...` can produce a different host than expected.

### 5.1. Java Validation Before Creating an HTTP Client

```java
import java.net.URI;
import java.util.Locale;
import java.util.Set;

public final class PartnerEndpoints {
    private static final Set<String> ALLOWED_HOSTS =
        Set.of("api.billing.partner.example.invalid");

    public static URI validatedBaseUrl(String value) {
        URI uri = URI.create(value);

        String scheme = uri.getScheme();
        String host = uri.getHost();

        if (!"https".equalsIgnoreCase(scheme)
                || host == null
                || uri.getUserInfo() != null
                || uri.getFragment() != null
                || uri.getRawQuery() != null) {
            throw new IllegalArgumentException(
                "Invalid partner base URL");
        }

        int port = uri.getPort();
        if (port != -1 && port != 443) {
            throw new IllegalArgumentException(
                "Unexpected HTTPS port");
        }

        String canonicalHost =
            host.toLowerCase(Locale.ROOT);

        if (!ALLOWED_HOSTS.contains(canonicalHost)) {
            throw new IllegalArgumentException(
                "Unapproved partner destination");
        }

        return uri;
    }
}
```

This is a **fixed whitelist example for one partner**; production may require Internationalized Domain Names/canonicalization, trailing-dot policy, IPv6 literals, approved port/path rules, and proxy/redirect/DNS/IP checks. Do not include raw `value` containing credentials in exceptions/logs. Validate the exact URI after building the request, not just the initial configuration string.

### 5.2. A URL With the Right Host but Wrong Port Is a Connection Error, Not DNS

```text
https://api.billing.partner.example.invalid:8444/v1/invoices
```

DNS can still return a valid IP, while port 8444 is not listening and returns `Connection refused`. Do not open `/etc/hosts` or change DNS when the real cause is port/backend routing.

## 6. Typical Table: Hostname in URL and Actual Host Used Can Differ

| Config/request | Host/endpoint to investigate |
|---|---|
| `baseUrl=https://api.prod.example.invalid` + relative path | Production hostname (if builder is correct) |
| `baseUrl=prod` + **absolute sandbox request URI** | Sandbox: baseUrl may be ignored |
| `HTTP_PROXY=http://proxy.internal:8080` | Client TCP goes to proxy; target may be resolved by proxy |
| `GET https://alias.example.invalid` (CNAME) | Alias → canonical → A/AAAA; TLS still verifies alias URL |
| `GET https://api.example.invalid` → 302 to `login.example.invalid` | Redirect creates a **second endpoint** |
| `/etc/hosts` maps alias → old IP | Resolver may pick hosts file before DNS |
| Kubernetes `http://inventory` | Service in current namespace if search path matches |
| Kubernetes `http://inventory.prod.svc.cluster.local` | Service `inventory` in namespace `prod` (per cluster domain) |
| DNS A has multiple IPs | Client may pick another IP after cache/round robin |
| IPv6 AAAA present | Client may prefer IPv6 depending on OS/provider/client |
| HTTP/2 pooled connection | Multiple requests reuse old socket/TLS session |

**Do not manually set the `Host` HTTP header to “fix DNS”** while the URL/connector still points elsewhere. That creates a mismatch between the DNS target, TLS SNI/certificate, and HTTP virtual hosting.

## 7. Configuration Sources: Find the Final Endpoint Before Checking Infrastructure

A Spring Boot application can receive endpoints from application YAML/properties, active profiles, environment variables, system properties, CLI args, config server, secrets, or runtime discovery. Precedence depends on Boot version and configuration sources; **do not guess** from an arbitrary `application.yml` file.

### 7.1. Use Typed Configuration Properties

```java
import java.net.URI;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "partner.billing")
public record BillingEndpointProperties(
        URI baseUrl,
        String environment) {

    public BillingEndpointProperties {
        if (baseUrl == null) {
            throw new IllegalArgumentException(
                "partner.billing.base-url is required");
        }

        PartnerEndpoints.validatedBaseUrl(
            baseUrl.toString());

        if (!"production".equals(environment)) {
            throw new IllegalArgumentException(
                "Unexpected partner environment");
        }
    }
}
```

This is an **illustrative fixed-production policy sample**; test/staging environments need separate validators/allowed hosts rather than letting callers arbitrarily choose the environment. `@ConfigurationProperties` must be registered via `@EnableConfigurationProperties` or appropriate scanning. Use constructor validation/bean startup to **fail fast** before issuing requests.

### 7.2. Configuration Source Checklist During an Incident

- Which application version/build and active profile are running?
- What are the final host/port/scheme of `partner.billing.base-url` (log only sanitized form)?
- Do environment variables have newline characters or trailing spaces?
- Did new Pods pick up the ConfigMap/Secret after rollout? Did old Pods reload?
- Are there multiple RestClient/WebClient beans for the same partner?
- Does any request method pass an absolute URI that bypasses base URL?
- Was the URL concatenated with extra protocol, double slashes, `:`, literal placeholder `{HOST}`, or wrong port?
- Is there a default proxy/redirect/client-specific URI factory?
- Could outbound credentials be attached to an unapproved URI?

**Record the sanitized canonical target by partner alias**, avoiding logging raw URL queries, bearer tokens, or user identifiers.

## 8. Java InetAddress DNS Cache: Positive TTL and Negative TTL

Java `InetAddress` caches both successful and unsuccessful hostname resolutions. Per the Java 17 API, two **security properties** apply:

- `networkaddress.cache.ttl`: positive lookup cache TTL (seconds); default may depend on implementation/security manager/runtime.
- `networkaddress.cache.negative.ttl`: negative lookup TTL; Java 17 default is typically **10 seconds**, unless configured by runtime.
- A value of `0` means no caching; `-1` caches forever per property semantics.

**Key note:** these are **Java security properties**, not regular system properties. `-Dnetworkaddress.cache.ttl=30` is **not a supported way to set this security property**. Use `java.security`/an additional security properties file or `Security.setProperty` **very early before the first DNS lookup**. See [Java SE 17 InetAddress](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/InetAddress.html) and [AWS JVM DNS TTL guidance](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/jvm-ttl-dns.html).

### 8.1. Reading Security Properties (Without Modifying the Entire JVM in Normal Tests)

```java
import java.security.Security;

String positiveTtl =
    Security.getProperty("networkaddress.cache.ttl");
String negativeTtl =
    Security.getProperty("networkaddress.cache.negative.ttl");

System.out.println(
    "positiveTTL=" + positiveTtl);
System.out.println(
    "negativeTTL=" + negativeTtl);
```

If the property is `null`, do not infer TTL=0; the JDK uses default semantics. Do not print raw target URLs/credentials in debug output.

### 8.2. Why Does Java Still Call the Old IP After Changing the DNS Record?

```text
t0       DNS A for partner = old IP
t1       JVM resolves and caches old IP
t2       authoritative DNS changed to new IP
t3       nslookup sees new IP
t4       HTTP client may reuse old DNS cache or pooled connection
t5       new connection after cache/connection refresh reaches new IP
```

If the JVM positive cache TTL is still active or an old socket is still alive, `nslookup` at t3 does not prove the **process** has switched to the new endpoint. Note clearly: DNS caching and HTTP connection pooling are **two independent mechanisms**.

### 8.3. Why Does Negative Caching Prolong Incidents?

At `t0` there is an NXDOMAIN because the record is not deployed yet, and the JVM caches the failure. At `t1` the record appears, but Java continues using the negative cached answer until TTL expires. Start by checking timing, resolver, and TTL; do not restart the entire cluster simultaneously, as that can cause a thundering herd and obscure the root cause.

## 9. Java Diagnostic: Using InetAddress.getAllByName in the Right Runtime

```java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.Arrays;

String approvedHost =
    "api.billing.partner.example.invalid";

try {
    InetAddress[] addresses =
        InetAddress.getAllByName(approvedHost);

    System.out.println(
        "addresses=" +
        Arrays.stream(addresses)
            .map(InetAddress::getHostAddress)
            .toList());

} catch (UnknownHostException e) {
    System.err.println("dns_resolution_failed");
}
```

Run in the **same JVM/container/network namespace** when comparing with actual RestClient transport. Do not expose raw resolved private IPs to public logs if that is topology-sensitive information; use privileged diagnostics.

**Important:** The result of `InetAddress.getAllByName` does not necessarily match the Netty async resolver in WebClient, nor does it necessarily match proxy resolution. This is a **diagnostic for the JVM resolver**, not proof for every transport.

### 9.1. UnknownHostException Is a Symptom Group, Not Sole Proof of NXDOMAIN

The JDK may map multiple resolution failure causes to `UnknownHostException`, depending on resolver/OS/provider. Do not infer “NXDOMAIN” solely from the Java exception. To distinguish NXDOMAIN/SERVFAIL/timeout/NODATA, you need DNS query logs/traces or appropriate resolver tools in the same environment.

## 10. First 5-Minute Triage Procedure: Lock Down Evidence, Avoid Blind Guessing

### 10.1. Five Opening Questions

1. What is the exact requested host after URI building? Which scheme/port/path?
2. Is the failure DNS, TCP, TLS, HTTP, or **wrong business response**?
3. Does it happen only on one Pod/namespace/node/AZ or on all replicas?
4. Is this an incident after a rollout/config/DNS/ingress/certificate/proxy change?
5. Are there secrets/tokens/PII in headers/queries that must be restricted when collecting logs?

### 10.2. Safe Information Collection Before Making Changes

- UTC timestamp, request correlation ID, partner alias, app version, Pod/node/namespace (within authorized internal systems).
- Canonical hostname/scheme/port, without raw URL query if it contains secrets.
- **Sanitized** exception class and cause chain, DNS phase duration if available.
- Resolver configuration and A/AAAA results from the **failing Pod**.
- Whether a proxy or service mesh exists and outbound destination.
- TLS certificate SAN/issuer/fingerprint metadata if handshake reached the peer.
- HTTP response status + permitted server/gateway identification headers.
- Last DNS/config/deployment changes and rollout progression.

Do **not** issue test requests to production payments/POST endpoints just to verify DNS; prefer an authorized read-only health endpoint/GET, and do not push secrets into verbose curl logs.

## 11. Linux: Query DNS, System Name Service, and HTTPS Separately

To reproduce the issue, run tools **in the exact failing container/network namespace**. Hosts/IPs in commands are non-existent examples; replace them with endpoints approved by the network team when practicing.

### 11.1. Comparing DNS with System Name Service

```bash
cat /etc/resolv.conf
getent ahosts api.billing.partner.example.invalid

dig api.billing.partner.example.invalid A
dig api.billing.partner.example.invalid AAAA
dig api.billing.partner.example.invalid CNAME

# Use only authorized DNS servers; 192.0.2.53 is a placeholder.
dig @192.0.2.53 api.billing.partner.example.invalid A
```

`getent` goes through libc/NSS and may read `/etc/hosts`, whereas `dig` performs DNS queries using its own logic. **Results may differ from Java `InetAddress` and the Netty async DNS resolver**. Avoid using public DNS (e.g., 8.8.8.8) as the source of truth for corporate private/split-horizon DNS.

### 11.2. Separating DNS/HTTP with curl

```bash
curl --fail-with-body --silent --show-error \
  --connect-timeout 3 --max-time 8 \
  "https://api.billing.partner.example.invalid/health"

curl --head --max-time 8 \
  "https://api.billing.partner.example.invalid/health"
```

`--head` sends HEAD; some APIs do not support HEAD and return 405 even when the endpoint is right. `--fail-with-body` may print response content containing sensitive data; use only approved health/read-only endpoints and do not upload raw payloads to incident tickets. Do not use `-k`/`--insecure` to skip TLS validation.

### 11.3. Pinning an IP to Isolate DNS with curl --resolve

If you have a **network-team-verified IP** and want to see whether hostname resolution is wrong or the target is broken:

```bash
curl --resolve "api.billing.partner.example.invalid:443:203.0.113.10" \
  --connect-timeout 3 --max-time 8 \
  "https://api.billing.partner.example.invalid/health"
```

`203.0.113.10` is a TEST-NET documentation IP. `curl --resolve` maps hostname:port→IP in curl's local DNS cache while keeping the original hostname in the HTTPS URL; normally preserving HTTP Host, TLS SNI, and hostname certificate verification. Changing the URL directly to `https://203.0.113.10` can cause certificate mismatch/wrong virtual host and is **not** an equivalent test. Use only with approved destinations, and never bypass egress security controls.

## 12. Windows PowerShell: Checking DNS and Connection Separately

A Windows desktop may have different DNS/VPN than WSL/Docker/Kubernetes. Illustrative commands:

```powershell
Resolve-DnsName api.billing.partner.example.invalid -Type A
Resolve-DnsName api.billing.partner.example.invalid -Type AAAA
Get-DnsClientServerAddress

# Verifies TCP connect only; does not check TLS/HTTP identity:
Test-NetConnection api.billing.partner.example.invalid -Port 443

# Use curl.exe so it is not confused with the Invoke-WebRequest alias:
curl.exe --connect-timeout 3 --max-time 8 "https://api.billing.partner.example.invalid/health"
```

A successful `Test-NetConnection` does not prove the right SAN, tenant, path, or API version. `Resolve-DnsName` also does not reflect Java/Netty DNS cache as-is. Do not post all environment variables because they may contain tokens, proxy passwords, and internal information.

### 12.1. When Only Windows CI Fails

Compare:
- Active DNS interface/VPN and search suffix.
- Proxy configuration in the user session and JVM process.
- `hosts` file, `Get-DnsClientServerAddress`, IPv4/IPv6 routes.
- Containerized runtime vs host OS.
- Domain/port configuration selected by the app after property precedence.
- Results inside the **actual Java process** and actual client backend.

## 13. Kubernetes: Short Service Names Depend on Namespace

In Kubernetes, the name `inventory` in a Pod in namespace `orders` is typically tried as `inventory.orders.svc.cluster.local`, whereas Service `inventory` in namespace `prod` must be called explicitly as `inventory.prod.svc.cluster.local` (assuming cluster domain `cluster.local`). A Pod in another namespace can resolve the **same short name to a different Service**.

### 13.1. Example resolv.conf

```text
nameserver 10.96.0.10
search orders.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

`ndots:5` causes resolvers to typically try search suffixes first for hostnames with fewer than 5 dots. An external hostname with 4 dots can trigger multiple DNS queries trying suffixes; exact behavior depends on resolver/client. A trailing dot on a DNS FQDN can change search logic, but **do not arbitrarily modify production HTTPS URLs** because TLS/Host/SNI may be affected.

### 13.2. Check from the Failing Pod, Not from a Laptop

```bash
kubectl exec -n orders POD_NAME -- cat /etc/resolv.conf
kubectl exec -n orders POD_NAME -- nslookup inventory.prod.svc.cluster.local
kubectl exec -n orders POD_NAME -- nslookup api.billing.partner.example.invalid

kubectl get svc -n prod inventory -o wide
kubectl get endpointslice -n prod -l kubernetes.io/service-name=inventory
```

Not every production image includes `nslookup`; use an approved ephemeral debug container with the same DNS/network assumptions. Check `EndpointSlice`/Service selector/port mapping: DNS returning the right **ClusterIP** while the Service selects the wrong Pods is still a **wrong endpoint**.

### 13.3. DNS Policy Differs Per Pod

`ClusterFirst` typically queries cluster DNS, `Default` may inherit the node resolver, and `hostNetwork` Pods may need `ClusterFirstWithHostNet`. Do not copy Linux workarounds onto Windows nodes; service DNS/search handling differs. Reference: [Kubernetes DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

## 14. Kubernetes CoreDNS: Runbook Without Guessing Cluster Edits

When multiple Pods fail to resolve Service names or external FQDNs, investigate CoreDNS:

```bash
kubectl get svc -n kube-system kube-dns -o wide
kubectl get pods -n kube-system -l k8s-app=kube-dns -o wide
kubectl logs -n kube-system -l k8s-app=kube-dns --tail=100
kubectl get configmap -n kube-system coredns -o yaml
```

These commands may require RBAC and expose topology config; use least privilege. Check:
- CoreDNS Pods ready/restarts, `kube-dns` endpoints.
- `kubernetes` plugin, `forward` rules, stub domains, cache, loop detection.
- Upstream DNS availability and forwarding loops.
- UDP/TCP port 53 network policies, overloaded resolvers.
- Pod `dnsPolicy`, `dnsConfig`, `resolv.conf`/`ndots`.
- Whether only one AZ/node/namespace sees SERVFAIL.
- Timing if config/zone/forwarder was recently changed.

If CoreDNS appears healthy while only Java WebClient fails, check Netty resolver cache/search settings and the actual HTTP proxy before restarting cluster DNS. Reference: [Kubernetes Debugging DNS Resolution](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/).

### 14.1. Do Not Restart CoreDNS as a First “Trial” Step

Restarting the entire DNS service can raise cluster-wide latency, drop caches, cause a thundering herd, or hide the root cause. Any remediation modifying the Corefile or restarting must follow change/incident ownership, have a rollback, and verify blast radius.

## 15. Split-Horizon DNS: Same Hostname, Different IP Per Network

Examples use **documentation addresses**, not real systems:

```text
Public recursive DNS:
  api.billing.partner.example.invalid → 203.0.113.10

Private VPC DNS:
  api.billing.partner.example.invalid → 192.0.2.25

VPN DNS:
  api.billing.partner.example.invalid → 192.0.2.30
```

Split DNS can be intentional by design: public services and private endpoints serve different networks. A different IP is not automatically an error. Compare against the **expected DNS view** by region/VPC/namespace/cluster/network policy:

1. Which network/namespace does the Pod belong to?
2. Which nameserver returned the answer?
3. Did the query pass through a forwarder, node-local DNS cache, or proxy DNS capture?
4. What were the timestamp and TTL of the answer?
5. Does the returned IP belong to the registered target service/VIP/pool?
6. Do the HTTPS certificate and authenticated service identity match?
7. Does the business response confirm the expected environment/tenant?

### 15.1. HTTP 200 from the Wrong Environment Is More Dangerous Than a DNS Failure

A request to sandbox with a valid certificate returning 200 can still write **wrong data**. Define an approved environment→endpoint map, proper token audience/client registration, and verify business object scope and service identity after routing. Do not rely solely on a success status or TLS PASS.

## 16. IPv4/IPv6: Having a DNS Answer Can Still Fail Connection

One name can return both A and AAAA:

```text
api.billing.partner.example.invalid A    192.0.2.40
api.billing.partner.example.invalid AAAA 2001:db8::40
```

These IPs are documentation ranges. If IPv6 routing/firewall is broken while the client prefers AAAA, you get `ConnectException`/timeout even though the resolver returned a valid address. If port 443 is not listening, `Connection refused` is also not a DNS lookup failure.

### 16.1. Address Family Analysis

```bash
dig api.billing.partner.example.invalid A
dig api.billing.partner.example.invalid AAAA

# Only with approved health/read-only URLs:
curl -4 --connect-timeout 3 --max-time 8 https://api.billing.partner.example.invalid/health
curl -6 --connect-timeout 3 --max-time 8 https://api.billing.partner.example.invalid/health
```

`curl -4/-6` is a diagnostic tool and does not prove JDK/Netty selects the same IP/route/proxy. Actual transport logs/peer address are needed when authorized.

### 16.2. When Not to Enable preferIPv4Stack

The JDK provides `java.net.preferIPv4Stack`/`java.net.preferIPv6Addresses`, but they are JVM-wide knobs and can affect all clients, breaking IPv6-only endpoints. Do not use `-Djava.net.preferIPv4Stack=true` as a default “DNS fix”; only change it when an IPv6-layer fault is confirmed and tested on the real JDK/runtime.

### 16.3. A New DNS Record Does Not Disconnect Old Pooled Sockets

If an HTTP/2 connection is already open over IPv4, new DNS returning IPv6 does not mean the next request will use IPv6. When verifying record migration/failover, create a new connection in tests, measure the remote peer, and do not rely on a single HTTP 200 over a pooled socket.

## 17. JDK HttpClient: Proxy, Redirects, and Actual Resolver Path

Java 17 `java.net.http.HttpClient` supports `ProxySelector`, `connectTimeout`, `followRedirects`, `sslContext`, `send`/`sendAsync`, but does not have a builder-level general DNS resolver hook like Reactor Netty.

### 17.1. A Client with Redirects Disabled

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create(
            "https://api.billing.partner.example.invalid/health"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

HttpResponse<String> result = client.send(
    request, HttpResponse.BodyHandlers.ofString());
```

Not calling `proxy(...)` **does not guarantee direct connection**: HttpClient may use the JVM's default `ProxySelector`. Check the **actual process's** proxy settings, not just local terminal `HTTP_PROXY`/`HTTPS_PROXY` variables (Java does not necessarily use env variables the same way curl does).

### 17.2. Explicit Proxy Example

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;

HttpClient viaProxy = HttpClient.newBuilder()
    .proxy(ProxySelector.of(
        new InetSocketAddress(
            "proxy.corp.example.invalid", 8080)))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
```

With HTTPS via CONNECT, the **proxy** may resolve the destination while the JVM only resolves the proxy hostname. Thus `InetAddress.getAllByName(destination)` succeeding or failing is insufficient to prove whether a proxied request works.

### 17.3. A Redirect Is a New Origin

If `followRedirects(ALWAYS)` is enabled, the server can return `Location: https://other.example.invalid/...`. One logical call can become two network requests to two origins. Do not send partner A's bearer token/cookies across an unallowlisted redirect; for troubleshooting, disable auto redirects and inspect a sanitized `Location`.

## 18. Spring RestClient: baseUrl Is Ignored by an Absolute URI

[Spring Framework 6.2 RestClient.Builder](https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/web/client/RestClient.Builder.html) states clearly: if the request URI is an **absolute URL**, the builder `baseUrl` **is ignored**.

### 18.1. Example of Wrong Endpoint Not Caused by DNS

```java
RestClient partner = RestClient.builder()
    .baseUrl("https://api.prod.partner.example.invalid")
    .build();

// Absolute URI causes the client to call sandbox:
String body = partner.get()
    .uri("https://api.sandbox.partner.example.invalid/v1/prices")
    .retrieve()
    .body(String.class);
```

The bean configuration is properly production, yet the actual call goes to sandbox. Fix at the gateway by **using relative paths only** and fixing the approved endpoint per partner, without letting callers supply arbitrary absolute URIs.

### 18.2. Better: URI Template

```java
String body = partner.get()
    .uri("/v1/prices/{id}", productId)
    .retrieve()
    .body(String.class);
```

`productId` is validated/encoded via the URI template rather than raw string concatenation from untrusted input. Check any custom `uriBuilderFactory`: it can override `baseUrl` per builder contract.

### 18.3. ResourceAccessException Is Not Only DNS

Spring RestClient may wrap `UnknownHostException`, `ConnectException`, and `SSLHandshakeException` inside `ResourceAccessException` depending on `ClientHttpRequestFactory`. Classify by walking the cause chain; `retrieve().onStatus(...)` runs only when there is an HTTP response. If the REST client factory is swapped when configuring SSL/proxy, DNS/connect/pool behavior may also change.

## 19. Spring WebClient: Reactive Subscription, URI, and Dedicated Resolver

`WebClient` typically returns a cold publisher: before subscribing, no outbound request occurs. Netty DNS errors can surface as `WebClientRequestException` with cause `UnknownHostException` or a Netty resolver-specific exception, not a `WebClientResponseException` carrying an HTTP status.

### 19.1. Fix Base URL and Use Relative Paths

```java
WebClient catalog = WebClient.builder()
    .baseUrl("https://api.prod.partner.example.invalid")
    .build();

Mono<String> response = catalog.get()
    .uri("/v1/prices/{id}", productId)
    .retrieve()
    .bodyToMono(String.class);
```

WebClient also has URI builder semantics for absolute URLs: do not attach a global default bearer token if call sites can change the origin. Check redirect policies and credential scope per approved partner.

### 19.2. A Guard Filter Is One Layer, Not a Complete SSRF Solution

```java
ExchangeFilterFunction guard = (request, next) -> {
    URI target = request.url();

    if (!destinationPolicy.isApproved(target)) {
        return Mono.error(new SecurityException(
            "Blocked outbound destination"));
    }

    return next.exchange(request);
};
```

`destinationPolicy` is an application-implemented service checking scheme/host/port. Checking only the hostname in a filter **does not prevent all DNS rebinding or redirect/proxy routing**: egress/IP controls at connect time and per-hop validation are needed. Do not put raw target query/tokens into metric labels.

### 19.3. Java InetAddress Diagnostic Does Not Prove Netty DNS

By default, Reactor Netty uses the **asynchronous Netty DNS resolver**, which does not necessarily share caching or name-service behavior with `InetAddress`. A successful `getAllByName` while WebClient still throws `UnknownHost` can be caused by differing resolver search/negative cache/config. Separate the actual connector in use during investigation.

## 20. Reactor Netty: DNS Query Timeout and Cache Are Separate Policies

Per [Reactor Netty HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html), the HttpClient DNS resolver supports query timeout, cache TTL, search domains, ndots, and address types.

### 20.1. Example Per-Client Resolver Settings

```java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
    .resolver(spec -> spec
        .queryTimeout(Duration.ofSeconds(2))
        .cacheMaxTimeToLive(Duration.ofSeconds(30))
        .cacheNegativeTimeToLive(Duration.ofSeconds(2)))
    .responseTimeout(Duration.ofSeconds(5));

WebClient web = WebClient.builder()
    .clientConnector(new ReactorClientHttpConnector(netty))
    .baseUrl("https://api.prod.partner.example.invalid")
    .build();
```

The values 2s/30s/2s/5s are illustrative only. `queryTimeout` limits **each DNS query**, not the overall operation deadline. `responseTimeout` does not automatically cover pool acquire, retries, DNS search iterations, backoff, and business validation. These Netty cache options do not alter the JVM's `networkaddress.cache.ttl`.

### 20.2. Check ndots/searchDomains/maxQueriesPerResolve

The resolver has `ndots`, `searchDomains`, `resolvedAddressTypes`, `maxQueriesPerResolve`, `roundRobinSelection`, `cacheMinTimeToLive`, and `cacheNegativeTimeToLive`. OS search domains can generate multiple lookups for one external name inside a Pod. Increasing `maxQueriesPerResolve` or disabling caching can cause a DNS query storm when upstream is slow. Instrument DNS query latency/count before changing settings.

### 20.3. Using the JVM Resolver for Comparison in a Controlled Test

```java
import io.netty.resolver.DefaultAddressResolverGroup;

HttpClient comparison = HttpClient.create()
    .resolver(DefaultAddressResolverGroup.INSTANCE);
```

This is an alternate resolver path with different blocking/caching semantics and is **not** a default production fix. If this custom resolver makes the error disappear, examine differences in DNS policy/cache/search rather than concluding Netty is “broken.”

### 20.4. Proxy Changes Who Is Responsible for Resolving the Destination

When Reactor Netty is configured with a proxy without a custom resolver, it may use `NoopAddressResolverGroup` to delegate target host DNS resolution to the proxy. Adding an explicit resolver can force the client to resolve the target **client-side**, turning a working proxy setup into an `UnknownHostException`. Test the actual version/network path rather than inferring from local `nslookup`. See [Proxy Support](https://projectreactor.io/docs/netty/release/reference/http-client.html#proxy-support).

## 21. Proxy: TCP Peer and Upstream Origin Are Not Necessarily the Same

With an HTTP proxy, an HTTPS request may follow this path:

```text
Application
  → TCP connect to proxy.corp.example.invalid:8080
  → HTTP CONNECT api.billing.partner.example.invalid:443
  → Proxy resolves target and opens upstream connection
  → TLS handshake through tunnel to target
  → HTTPS GET /health
```

In that case:
- DNS resolution **on the client** may occur only for `proxy.corp.example.invalid`.
- DNS resolution **on the proxy** determines the destination IP.
- `curl --noproxy`, `nslookup target`, and JDK `InetAddress` on the client may not match the actual request path.
- Network egress policy to the **proxy** differs from proxy→origin policy.
- The proxy may return `407 Proxy Authentication Required`/`502 Bad Gateway`; do not automatically assume client-side DNS failure.

### 21.1. Diagnostic Decision Tree for Proxies

```mermaid
flowchart TD
  A["HTTP client fails"] --> B{"Proxy configured?"}
  B -->|No| C["Resolve destination + connect directly"]
  B -->|Yes| D{"Can resolve/connect proxy?"}
  D -->|No| E["Proxy DNS/TCP incident"]
  D -->|Yes| F{"CONNECT accepted?"}
  F -->|407| G["Proxy authentication"]
  F -->|No / 502| H["Proxy policy / target DNS / upstream routing"]
  F -->|Yes| I{"TLS handshake to expected hostname?"}
  I -->|No| J["SNI / certificate / interception / wrong endpoint"]
  I -->|Yes| K["HTTP route/business response"]
```

Proxy `CONNECT` does not automatically mean the TLS peer is the proxy. With organization-approved **TLS inspection**, the proxy may terminate and re-originate TLS, presenting a certificate signed by a corporate CA for the hostname. In that case, verify corporate trust policy, proxy identity, and data handling — do not “fix” with trust-all.

### 21.2. HTTP_PROXY/HTTPS_PROXY Are Not Consistent Across Libraries

`curl`, the Java HTTP stack, Netty, and Apache/OkHttp read environment variables, default proxy selectors, system properties, and client-specific proxy settings **differently**. `HTTPS_PROXY` existing in a Pod does not guarantee WebClient/HttpClient uses it; conversely, JDK `ProxySelector.getDefault()` may pick up a proxy even if an engineer does not see an env variable. Conclude only after inspecting **actual client configuration**.

### 21.3. Proxy NO_PROXY and Private Addresses

`NO_PROXY`/`http.nonProxyHosts`/`nonProxyHosts` have different syntax and semantics across clients. Local `127.0.0.1` needs a direct route in tests, yet an app might still route through a proxy. A proxy required for outbound partners must not be bypassed by untrusted destination input. Egress/proxy policies must be defined per trust boundary with integration tests.

## 22. TLS SNI, Certificate SAN, and HTTP Host Are Three Identity Layers

When an HTTPS client calls:

```text
https://api.billing.partner.example.invalid/v1/invoices
```

Typically:
- **DNS target name**: `api.billing.partner.example.invalid`.
- **TLS SNI**: hostname used by the server to choose the certificate/vhost (when SNI is present).
- **TLS hostname verification**: certificate must be trusted and have a **SAN** matching the URL hostname.
- **HTTP/1.1 Host** or **HTTP/2 :authority**: basis for HTTP virtual host/API gateway routing.
- **Path**: `/v1/invoices` after routing.
- **Upstream cluster/service**: backend selected by ingress/gateway.

### 22.1. Example of Wrong Vhost Despite Right IP

```text
DNS api.billing.partner.example.invalid → 192.0.2.45

Listener 192.0.2.45:443:
    SNI/Host api.billing.partner.example.invalid → billing prod
    SNI/Host sandbox.partner.example.invalid → sandbox
    other/missing Host                        → default backend 404
```

DNS returns the right listener IP, but an app manually setting `Host: sandbox.partner.example.invalid` can make the gateway choose sandbox while TLS SNI remains prod, creating a conflict. Do not override Host/SNI to “hit the right API”; fix origin/hostname/path and gateway/ingress configuration per contract.

### 22.2. TLS Hostname Mismatch Is Not a DNS Error

The client receives `SSLHandshakeException` or `SSLPeerUnverifiedException` when cert SAN/trust fails; DNS may have succeeded and TCP connect already occurred. Do not disable hostname verification or use `InsecureTrustManagerFactory` to make tests/production pass. Check:
- Correct URL host, not an IP literal missing from SAN.
- Certificate chain/truststore belongs to the partner/environment.
- Whether SNI lets the server pick the right vhost.
- Approved TLS interception proxy and correct truststore.
- Server time/expiry/certificate rotation.
- Retry policy not blindly repeating a handshake config error.

### 22.3. HTTP 421 Misdirected Request

HTTP `421` indicates the request was directed at a server unable or unwilling to produce a response for the target authority, e.g., HTTP/2 connection coalescing/misrouting and virtual host mismatch. It **has an HTTP response**, unlike a DNS failure. Check `:authority`, connection reuse, proxy, SNI, and gateway routes; do not forge `Host` to bypass virtual-host checks.

## 23. Redirect to Another Endpoint: Reaching the Wrong Place After a Valid First Step

A request initially sent to the right host can still be diverted to another origin:

```mermaid
sequenceDiagram
  participant C as HTTP client
  participant A as Approved API origin
  participant B as Other origin
  C->>A: GET /v1/prices
  A-->>C: 302 Location https://other.example.invalid/login
  Note over C: Client redirect policy?
  alt Auto-follow allowed
      C->>B: GET /login
      B-->>C: 200 page/JSON
  else Redirect disabled
      C-->>C: Expose 302 + sanitized Location
  end
```

If logging records only the **final HTTP 200**, operators may think API A is working normally while the real request actually called B. Clues:
- Response `Content-Type=text/html` instead of JSON.
- Different server headers/trace identifiers.
- OAuth token audience mismatch.
- Wrong response shape despite HTTP status 200.
- Lost or leaked cookies across the redirect.
- Different DNS answers between the first and redirected hosts.

### 23.1. Redirect Security Policy

- For server-to-server partner APIs, prefer `Redirect.NEVER` or an explicit per-hop allowlist.
- If the contract requires redirects, validate HTTPS scheme, approved host/port, DNS/IP/egress, and credential scope **on every hop**.
- Never auto-forward `Authorization` or `Cookie` cross-origin.
- Method semantics of 301/302/303/307/308 can vary by client/version; in particular, POST uploads cannot be safely auto-replayed.
- Bound the number of redirects and overall deadline; avoid A↔B loops.
- Log target alias/redirect count, **not raw Location query** as it may contain secrets.
- Test adversarial Location values like `http://127.0.0.1/...` or `https://metadata...` and verify they are rejected by egress policy.

### 23.2. Do Not Let Absolute Redirects Cross Trust Boundaries

An initially allowlisted hostname **does not make every `Location` returned by that server allowlisted**. Validate the new target at both application and transport/egress layers. Redirects to URLs containing userinfo, fragments, non-HTTPS schemes, or private metadata addresses must be handled per outbound security policy.

## 24. Wrong Endpoint on the Same Host: Path, Version, and Routing

Even when DNS, TCP, and TLS are all correct, HTTP can still go to the wrong place:

| Situation | Symptom | What to check |
|---|---|---|
| `baseUrl=/v1` and request path `/v1/items` | `/v1/v1/items` | URI joining semantics |
| Version `/v2` instead of `/v1` | 404/422 or different schema | Endpoint contract |
| Gateway wrong stripPrefix | 404 at downstream | Ingress rewrite/path routing |
| Service selector selects old app | HTTP 200 old schema | Kubernetes labels/EndpointSlices |
| Canary traffic split differs from policy | A fraction of requests fail/wrong | Weights/canary deployment |
| Out-of-sync blue/green switch | Old and new Pods both serving | DNS TTL + gateway + pool |
| Wrong tenant routing header | 200 but another tenant's data | Auth scope, tenant validation |
| Wrong HTTP method | 405 or different side effect | Method + request body |
| Trailing slash/URL encoding | 404/redirect | URI builder rules |
| Proxy path rewrite | Origin receives different path | Reverse proxy rules |

### 24.1. Do Not Compare Host Strings Alone

One approved host can serve **multiple API contracts**, including sandbox and production via paths or credentials. Outbound request identity should include:
- Approved environment.
- Host/port/scheme.
- Exact API path template/version/method.
- OAuth2 client registration/audience/scope.
- Expected service identity and response schema.
- Business object/tenant validation.

When incident response sees HTTP 200 from the expected host, still verify **contract markers**. Do not print raw response data containing PII “just to take a look.”

### 24.2. HTTP 404 Is Not Proof of Wrong DNS

If a request has HTTP status 404, DNS resolution/TCP/TLS on at least one network path succeeded enough to reach an HTTP server (or a proxy/gateway returned 404). What needs investigation is **which server returned 404**, Host/authority/path, and routing — not tweaking JVM DNS cache first.

## 25. DNS Cache and Connection Reuse Are Two Independent Layers

Suppose a service's DNS switches from IP A to B:

```text
t0: Resolver returns A, JVM/Netty caches A
t1: Pool opens TCP/TLS connection to A
t2: Authoritative DNS changes A → B
t3: New dig/nslookup queries DNS and gets B
t4: Client may still:
    - pick A from resolver cache
    - reuse existing pooled connection to A (no DNS)
t5: After TTL/pool drain/new connection, client can reach B
```

Do **not** check DNS TTL alone. Check:
- Effective positive/negative TTL in the right resolver.
- DNS record TTL, resolver-side cache, node-local/CoreDNS cache.
- Number of pooled active/idle connections, lifetime, pending acquisitions.
- HTTP/2 streams on one connection.
- TLS session reuse/connection reestablishment.
- Gateway/LB IPs may stay stable even when backend Pods change.
- Graceful connection draining/termination timing during rollout.

### 25.1. Beware of “Setting TTL=0 as a Fix”

Disabling caching can significantly increase DNS queries/latency, creating a bottleneck or retry storm. Some providers still cache at the DNS server, OS, or proxy; TTL=0 in the JVM does not make every layer “live.” Design TTL around DNS failover strategy, workload QPS, latency, and provider/SLO, then test.

### 25.2. Overly Long TTL Can Pin the Old Endpoint

If a failover DNS record has a 30s TTL but the JVM positive cache lasts longer, clients may keep dialing the old IP after record update. If the pool still holds connections to the old IP, even resolver TTL expiration does not guarantee cutover. Runbooks should measure **peer routing** and plan connection draining.

### 25.3. Negative Caching Also Affects New Rollouts

When a Service/record does not exist yet during app startup, Java/Netty may negatively cache the query. After the record appears, a few Pods may continue failing for the TTL duration. Do not mass-restart just because one Pod still sees `UnknownHost`; measure TTL, cache, and retry budget.

## 26. DNS Rebinding and SSRF: Wrong Endpoint Connection Is a Security Issue

An attacker can craft a URL that initially resolves to a “safe” public IP, then switch the DNS answer to an internal/metadata IP when the HTTP client actually connects. If a gateway checks only the **hostname string** or resolves once upfront while the transport re-resolves separately, there is a `check-time vs connect-time` race. In addition, user-provided absolute URLs can bypass RestClient/WebClient `baseUrl`.

### 26.1. Destination Policy Must Be Multi-Layered

1. Do not allow callers to specify arbitrary outbound URLs when partner endpoints are fixed.
2. Accept only `https`, approved hosts/ports, and valid URI syntax.
3. Block userinfo, ambiguous encodings, unexpected redirects, and nonstandard schemes.
4. Define approved IP/CIDR ranges **per trust boundary**, enforcing at connect/egress where possible.
5. Never send tokens/cookies to unverified origins.
6. Fix proxy/egress routes and protect metadata/internal services with network ACLs.
7. Keep TLS hostname verification and proper truststores, never trust-all.
8. Validate `Location` per redirect and address changes per new connection.
9. Audit bounded partner alias/error class, not raw dangerous URLs.
10. Test SSRF and DNS rebinding in controlled test infrastructure.

### 26.2. Do Not Blindly Block All Private IPs

Some legitimate integrations use **private endpoints inside a VPC/Kubernetes**. Policies must distinguish **approved internal CIDRs** from prohibited IP ranges, rather than writing a generic “all RFC1918 is bad” or “all RFC1918 is allowed” rule. Combine host allowlists, IP/port policies, network egress, and service auth. [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

### 26.3. DNS Rebinding Cannot Be “Fixed” by Setting the Host Header

Overriding Host changes HTTP routing; it neither locks the actual IP nor proves TLS service identity. Fix the approved origin and enforce connection-time destination policy rather than switching from DNS validation to “trusting a client-supplied Host header.”

## 27. Timeouts: DNS, Connect, Handshake, and HTTP Response Have Different Scopes

An HTTP operation can span these stages:

```text
logical operation start
  → rate limiter / bulkhead queue
  → resolver DNS queries
  → pool acquire
  → TCP connect
  → TLS handshake
  → request headers/body sent
  → response headers
  → response body
  → DTO validation
  → logical operation end
```

The order of pool acquire and DNS can vary by backend/reuse; when a pooled connection exists, some phases do not run. Do not configure `responseTimeout` and assume it covers DNS and connect.

### 27.1. Two-Tier Time Budget

| Budget | Used for | Example |
|---|---|---|
| DNS query timeout | One resolver query | 2s per query |
| Connect timeout | TCP connection setup | 2s |
| TLS handshake timeout | TLS negotiation | 3s |
| Response timeout | Waiting/reading response per backend semantics | 5s |
| Pool acquire timeout | Waiting for connection capacity | 500ms |
| **Operation deadline** | Entire business operation + retries/backoff | 8s |
| Retry backoff/quota | Wait interval before next attempt | 100ms → 200ms → jitter |

Numbers are examples only. If a client has DNS search suffixes, multiple queries, and retries, 2s per query can consume far more than 2s. Check the **total deadline** and remaining budget before the next attempt.

### 27.2. Do Not Retry All DNS Failures Infinitely

- `NXDOMAIN` for a fixed misspelled hostname is a misconfiguration; retrying repeatedly will not fix it.
- `SERVFAIL`/DNS timeout can be transient, but during a cluster DNS outage, a retry storm overloads CoreDNS further.
- IPv6 connect timeout needs network remediation/fallback policy, not blind retries on the same path.
- `SSLHandshakeException` due to wrong SAN/trust should fail fast, not retry like HTTP 503.
- `HTTP 404` from the wrong environment should not be retried with the same URL.
- Any side-effecting POST needs idempotency/reconciliation if the request may have been sent.

### 27.3. DNS Failure Before Body Send Differs from Unknown-Outcome POST

If resolution definitely failed **before network send**, no remote side effect occurred on that attempt. If a `read timeout` occurs after a POST body was sent, the remote side may have committed — **unknown outcome**. Classifiers should rely on phase evidence rather than grouping every `ResourceAccessException` into “safe retry.”

## 28. Configure Retries, Rate Limits, and Circuit Breakers per Error Type

A runbook for read-only GETs might do:

| Error | Retry? | Reason |
|---|---|---|
| Confirmed hostname typo/NXDOMAIN | No, until config fixed | Not transient |
| DNS timeout/temporary SERVFAIL | Possible, tightly bounded | Avoid overloading DNS |
| Connect refused on right IP | Depends on deployment/health contract | Might be a service restart |
| Connect timeout on broken IPv6 route | Depends on fallback/route | Do not loop uselessly on same IP |
| TLS SAN/trust mismatch | No | Security/config error |
| HTTP 401/403 | No by default | Auth/scope policy |
| HTTP 404 from wrong endpoint | No | URL/route issue |
| HTTP 429 with Retry-After | Conditional | Quota/deadline/idempotency |
| HTTP 503/502/504 | Conditional | Retry budget, backoff, load |
| Body decode/schema mismatch after 200 | No by default | Contract change |
| POST timeout after body send | No by default | Unknown remote outcome |

### 28.1. Retries Must Not Skew Metrics

One operation might take 3 attempts (2 DNS failures + HTTP 200), yet the final business outcome is **one success**. Metrics must separate:
- `integration.operation.total` final outcomes.
- `http.client.requests`/HTTP attempt metrics for network-phase errors.
- `dns.lookup.duration`/`dns.lookup.failures` if available.
- `integration.retry.executed` additional attempts.
- `origin.requests` (if proxy/server has separate metrics).

**Pre-network errors produce no HTTP response**, so status metrics must use `none`/error_type rather than a fake 500.

### 28.2. Circuit Breakers Should Avoid Calling Local DNS Failure a Partner Outage

If the failure is local Pod DNS config (affecting only one replica), a service/partner-wide breaker can trip and block healthy replicas if using shared breaker state. Scope and alert local resolver errors separately from upstream 5xx; measure failures by Pod/node/region in logs/traces while keeping metric labels bounded in cardinality.

## 29. Observability: Measure the Right Address and Scope Without Leaking Secrets

Target three layers:
1. **Logical operation**: order/createInvoice succeeded/failed/timed_out.
2. **HTTP attempt**: DNS/connect/TLS/HTTP status/body failure.
3. **Network/route**: resolver answer, proxy/gateway route, peer connection/ingress.

| Signal | Recommended low-cardinality fields | Fields to keep out of metric labels |
|---|---|---|
| Business operation | partner enum, operation enum, outcome enum | customer ID, invoice ID |
| HTTP attempt | method, URI template, status class, error_type enum | Raw URL/query, bearer token |
| DNS failures | resolver type, known partner name, failure category | Arbitrary attacker hostname |
| Pool/connect | named pool, transport, phase | Per-client/node IP causing high metric cardinality |
| Proxy | proxy alias, approved route group | Proxy auth secret |
| Redirect | count, approved/rejected outcome | Raw Location query |
| TLS | handshake error category, transport | Certificate private key, token |
| Routing | service alias, env enum | Full identity data/PII |

### 29.1. OpenTelemetry: DNS Exception Has No HTTP Status

[OpenTelemetry HTTP span conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/) illustrate an HTTP client span with `server.address` set to the target hostname and `error.type=java.net.UnknownHostException` on DNS failure, **without `http.response.status_code`**. Be careful with `url.full` since it may carry signed queries. An HTTP span at a facade may not see every transport redirect/proxy retry; instrument the right layer.

### 29.2. Do Not Arbitrarily Log Full java.net.UnknownHostException Messages

Exception messages often contain the hostname; in services accepting user-supplied URLs, hostnames can be PII/exfiltration text or arbitrary unique values. Internal logs may need a sanitized target for investigation, but do not create a Prometheus label `host=<raw input>`. Use a fixed partner alias and `error_type=dns_unknown_host`, along with a correlation ID in access-controlled traces/logs when needed.

### 29.3. Limitations of Spring Micrometer Client Observation

Spring RestClient/WebClient emit the `http.client.requests` Observation when `ObservationRegistry` is configured, but this metric represents the client exchange per instrumentation — **not necessarily one DNS lookup, one TCP connection, or one origin request**. To know DNS query latency, you need transport resolver hooks/monitoring (Reactor Netty DNS resolver metrics or DNS server metrics); do not assume total HTTP duration equals DNS latency.

## 30. Step-by-Step Incident Decision Runbook

```mermaid
flowchart TD
  A["Alert: HTTP client failure / wrong data"] --> B["Capture sanitized URI & error class"]
  B --> C{"Has HTTP response?"}
  C -->|No| D{"DNS or name resolver cause?"}
  C -->|Yes| E{"Expected origin + route + business contract?"}
  D -->|Yes| F["Same runtime resolver / Pod / search / TTL"]
  D -->|No| G["TCP / proxy / TLS / timeout phase"]
  F --> H{"Expected address/view?"}
  H -->|No| I["Config / DNS / CoreDNS / cache remediation"]
  H -->|Yes| G
  E -->|No| J["Config / redirect / gateway / vhost / tenant routing"]
  E -->|Yes| K["Partner HTTP error / business contract"]
  G --> L["Phase-specific remediation"]
  I --> M["Validate positive + negative tests"]
  J --> M
  K --> M
  L --> M
  M --> N["Observe success/error/latency and close incident"]
```

### 30.1. On-Call Operating Procedure

1. **Scope blast radius:** which callers, operations, replicas/namespaces/nodes/AZs are affected; prioritize protecting side effects.
2. **Read effective app config:** endpoint alias, scheme/host/port/path/active profile, and actual HTTP client backend.
3. **Classify error:** UnknownHost/DNS timeout vs TCP/TLS vs HTTP status vs wrong business response.
4. **Inspect in the same runtime:** Pod `resolv.conf`, DNS A/AAAA/CNAME/TTL/rcode, resolver cache, and DNS view.
5. **Verify DNS→route:** whether IP is approved, IPv4/IPv6 reachable, and whether proxy/mesh is used.
6. **Verify TLS/HTTP identity:** SNI, SAN/issuer, Host/:authority, gateway service/version, and redirect chain.
7. **Inspect cache/connections:** old JVM/Netty cache, negative caching, HTTP pool reuse, rollout.
8. **Mitigate risk:** bounded retries, rate limit, circuit/bulkhead; no duplicate POSTs, no token leaks.
9. **Assign owner fix:** config rollback/DNS record/forwarder/gateway route/secret update via change process.
10. **Verify:** actual URI, fresh resolve/connection, GET health + expected service identity, negative tests, stable metrics.
11. **Post-fix monitoring:** 5xx/UnknownHost/latency/attempt amplification per partner and affected AZ; reconcile business outcomes.
12. **Record postmortem:** timeline, root cause, detection gap, blast radius, rollback, and prevention tests.

### 30.2. Do Not Bypass Safety During Emergencies

Do not:
- Disable TLS cert validation/hostname verification.
- Import unverified CAs or edit `/etc/hosts` across the cluster.
- Put production bearer tokens in `curl -v`/public tickets.
- Open all destination IPs/ports in the firewall just to test.
- Enable retries for POSTs without idempotency.
- Restart CoreDNS cluster-wide before knowing the scope.
- Mark solved simply because one `nslookup` passed.

## 31. Incident Case A: Kubernetes Short Service Name Resolves to Wrong Namespace

**Symptom:** `POST /v1/reservations` to `http://inventory` worked fine in namespace `orders`, but after moving a scheduler job to namespace `staging`, it returned 200 with a reservation ID belonging to sandbox.

**Illustrative timeline:**

```text
08:55 UTC: scheduler pod moved from namespace orders to staging
09:00 UTC: order integration succeeds at HTTP layer
09:03 UTC: business validation sees unexpected environment marker
09:05 UTC: on-call checks http://inventory target
09:08 UTC: inventory.staging.svc.cluster.local exists!
09:12 UTC: correct target should be inventory.prod.svc.cluster.local
09:20 UTC: config corrected and affected operations reconciled
```

**Root cause:** The short name `inventory` was expanded differently by DNS search suffixes when the namespace changed. DNS was not “broken”: it resolved the name properly for the **current namespace**, violating the **business endpoint contract**.

**How to detect:**
- Read Pod `/etc/resolv.conf` and actual namespace.
- Query `inventory` and `inventory.prod.svc.cluster.local` from the same Pod.
- Check `kubectl get svc/endpointslice` in both staging and prod.
- Verify approved service/environment identity and token audience.
- Inspect business outcomes written to the DB; not just HTTP status.
- Audit affected requests since rollout time without erasing trails.

**Remediation:** use an FQDN/explicit Service namespace and validated environment-scoped configuration, verify data isolation, and reconcile miscreated reservations. Do **not** fix by adding `/etc/hosts` into individual Pods.

**Prevention:** regression test “same short name in two namespaces” must fail policy, smoke test approved service ID, config review on namespace changes, service mesh routing/namespace labels with clear owners.

## 32. Incident Case B: Authoritative DNS Changed, Yet JVM/HTTP Pool Still Hits Old IP

**Symptom:** `dig` in a Pod returns the new IP, yet a subset of Java replicas still send HTTPS to the old IP or see connection failures. Restarting a canary replica makes the error disappear.

**Do not jump to conclusions:** “DNS on the node is broken.” There are at least two caches/lifecycles:
1. JVM `InetAddress` or Netty DNS positive cache still holds the old answer.
2. The pool holds sockets/TLS sessions opened before the record changed.

### 32.1. How to Investigate

- Verify new authoritative/recursive DNS records and TTL.
- Compare same-Pod `dig`, same-JVM `InetAddress`, and actual Reactor Netty resolver if using WebClient.
- Record JVM process uptime, security DNS TTL, and connector lifetime.
- Check old/new peer IPs in transport metrics/privileged logs (do not expose IP topology on public dashboards).
- Distinguish new connections from pool reuse; HTTP/2 may multiplex many requests.
- Use canary config/bounded connection pool draining instead of restarting the fleet simultaneously.
- Check service readiness/drain grace period during DNS cutover.

### 32.2. Safe Remediation

- Tune DNS TTL/caching per SLO while avoiding disabling caching indefinitely.
- During changes/failovers, coordinate DNS cutover with connection draining/keepalive max lifetime.
- For client-specific Netty resolvers, change Netty's own policy rather than only JVM security properties.
- Check both positive and negative TTLs.
- Do not degrade availability by killing all connections before capacity exists at the new target.
- After remediation, verify **fresh connections** reach the approved destination with no wrong side effects.

## 33. Incident Case C: Works Through Proxy, Throws UnknownHost When Custom Resolver Enabled

**Symptom:** WebClient previously called a private partner host through a corporate proxy successfully, but after adding `.resolver(spec -> spec.queryTimeout(...))`, all requests throw `UnknownHostException` at the Pod.

**Likely cause:** With default Netty proxy configuration letting the proxy perform target DNS, the Pod does not need to resolve the internal partner host. A custom resolver causes the client to attempt hostname resolution at the Pod (which lacks the private zone), causing failure.

### 33.1. Signals to Check

- Which proxy was the client using before the change?
- Does the proxy's nameserver resolve the internal partner host?
- What does `nslookup target` on the Pod say, and is it even meaningful when proxy DNS is source-of-truth?
- What are the Reactor Netty version and effective `resolver(...)`/`proxy(...)` config?
- Do outbound traces stop before CONNECT, or did the proxy receive CONNECT?
- Do Java's default ProxySelector and Netty proxy configuration share the same policy?

### 33.2. Remediation

Restore the verified resolver/proxy behavior, or configure client-side DNS appropriately if that is a new architectural requirement. Do **not** add private partner CAs/trust-all to the client to fix DNS, as the problem is pre-connect. Test with a proxy stub + local DNS control rather than taking a failing `nslookup` as proof the API origin is down.

## 34. Incident Case D: Host/SNI or Redirect Sends Request to Wrong Virtual Host

An ingress hosts multiple virtual hosts on the same IP. The app configures the right URL, yet an old filter sets `Host: api.sandbox.example.invalid` while TLS SNI remains `api.prod.example.invalid`.

**Symptoms:**
- 200 but the response carries a sandbox API marker.
- 404 default ingress backend.
- `421 Misdirected Request` on an HTTP/2 connection.
- TLS certificate mismatch when SNI/hostname is wrong.
- Unexpected 302 redirect to a login gateway.

**Analysis:** DNS returning the ingress IP does not guarantee Host/authority routing is right. Compare request URL, TLS SNI/SAN, Host/:authority, redirect chain, and ingress backend rules. Remove Host overrides in filters unless backed by a business contract and security review.

**Rollback:** disable an approved recent redirect/host rewrite rule or restore the approved URL. Do not change DNS records to fix wrong HTTP virtual-host mapping when the network target is already right. Check OAuth credential isolation and audit requests sent to the wrong environment.

## 35. Java: Cause-Chain Exception Classification Without Guessing by Message

A RestClient `ResourceAccessException` or WebClient `WebClientRequestException` can wrap many root causes. A classifier should **walk the cause chain** and maintain low-cardinality categories:

```java
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;
import javax.net.ssl.SSLException;

public final class TransportErrors {
    private TransportErrors() {}

    static boolean hasCause(
            Throwable error,
            Class<? extends Throwable> type) {

        Throwable current = error;
        int depth = 0;

        // Bound depth to guard against unusual cause chains.
        while (current != null && depth++ < 32) {
            if (type.isInstance(current)) {
                return true;
            }
            Throwable next = current.getCause();
            if (next == current) {
                break;
            }
            current = next;
        }
        return false;
    }

    static String lowCardinalityCategory(Throwable e) {
        if (hasCause(e, UnknownHostException.class)) {
            return "dns_resolution";
        }
        if (hasCause(e, SSLException.class)) {
            return "tls";
        }
        if (hasCause(e, ConnectException.class)) {
            return "tcp_connect";
        }
        if (hasCause(e, SocketTimeoutException.class)) {
            return "socket_timeout";
        }
        return "other_transport";
    }
}
```

**Limitations:** Reactor Netty's DNS resolver can throw specialized exception classes, and `SocketTimeoutException` can occur during either connect or read phase. Extend the classifier with typed exceptions/transport phase signals per exact library version. Never make `e.getMessage()` or a raw untrusted hostname a metric label. Never report `http.status=503` when a DNS exception produced no response.

### 35.1. Retry Predicates Should Be Narrower Than Metric Classifiers

`dns_resolution` is a good category for observability, but **insufficient for automatic retry**: an NXDOMAIN from a typo differs from a transient timeout. Retry policy must incorporate partner contract, retry budget, phase evidence, operation idempotency, and status/response classification.

### 35.2. Handling Cancellation in Reactive Flows

A `WebClient` operation can be canceled when the caller times out/disconnects. `doFinally(CANCEL)` should record a distinct final operation outcome, not attach a fake HTTP status 500. A scheduled retry might not yet have executed. Do not use `onErrorResume` to turn all DNS/TLS/403 errors into fake 200 fallbacks.

## 36. Runbook Table: Which Evidence Confirms or Refutes a Hypothesis?

| Hypothesis | Supporting evidence | Refuting or additional evidence needed |
|---|---|---|
| Host misspelled | Sanitized URI host differs from approved config | URI builder/rewrite code could still alter it |
| DNS NXDOMAIN | DNS rcode at real resolver is NXDOMAIN | Java UnknownHostException alone is insufficient |
| DNS SERVFAIL | Resolver response rcode SERVFAIL/forwarder error | Not authoritative nonexistence |
| DNS query timeout | Query latency/errors from same resolver | Proxy may perform DNS elsewhere |
| Wrong search suffix | Pod resolv.conf + query expanded to different namespace | Exact FQDN resolves expected service |
| JVM caches old IP | Java process resolves old, dig resolves new | Connection pool may also hold old peer |
| Netty DNS cache | WebClient fails, JVM getAllByName succeeds | Check actual connector/proxy |
| IPv6 path broken | AAAA exists, IPv6 connect timeout, IPv4 passes | Curl and HTTP client may pick different families |
| Proxy target DNS error | Proxy CONNECT/upstream logs report resolve failure | Client local DNS check is insufficient |
| Wrong TLS SNI/SAN | Certificate/vhost selection mismatch | TLS PASS with wrong business env is still possible |
| Redirect wrong host | Recorded 302 Location differs from approved | Ingress rewrite may not redirect |
| Wrong ingress selector | Service endpoints route to wrong Pods | Correct DNS ClusterIP does not prove backend |
| BaseURL overridden | Spring absolute URI request | Valid bean baseUrl does not rule out override |
| Service rollout/canary drift | Mixed HTTP versions/responses across Pod sets | Check ingress weights/service selectors |
| SSRF/DNS rebinding | Answer/peer changes outside approved CIDR | Hostname string check alone is insufficient |

### 36.1. Collect Evidence Over Time

Record timestamps, correlated operation IDs, and DNS/connect/TLS/request events before editing config. When applying a change, record **before/after**: error rates, IP family, DNS answer view, successful TLS identity, HTTP service marker, and business outcome. One passing `nslookup` after a fix does not show whether clients stopped calling the old endpoint.

## 37. Test 1: Two Local HTTP Servers Proving RestClient Calls Wrong Absolute URI

To test **baseUrl/URI routing** without relying on public DNS, use two local `MockWebServer`/WireMock test servers, each returning a different marker. This is an **HTTP routing** test, not a TLS certificate test.

```java
@Test
void absoluteRequestUriOverridesRestClientBaseUrl()
        throws Exception {

    try (MockWebServer prod = new MockWebServer();
         MockWebServer sandbox = new MockWebServer()) {

        prod.enqueue(new MockResponse().setBody("PROD"));
        sandbox.enqueue(
            new MockResponse().setBody("SANDBOX"));

        prod.start();
        sandbox.start();

        RestClient client = RestClient.builder()
            .baseUrl(prod.url("/").toString())
            .build();

        // Relative request: uses baseUrl = prod.
        String expected = client.get()
            .uri("/health")
            .retrieve()
            .body(String.class);

        // Negative case: absolute request URI goes to sandbox.
        String wrong = client.get()
            .uri(sandbox.url("/health").toString())
            .retrieve()
            .body(String.class);

        assertEquals("PROD", expected);
        assertEquals("SANDBOX", wrong);
        assertEquals(1, prod.getRequestCount());
        assertEquals(1, sandbox.getRequestCount());
    }
}
```

This is a **negative behavior demonstration**, not a recommendation to allow absolute URLs in production. The snippet is for JUnit 5 + MockWebServer (API/imports depend on version); the proof lies in server request counts rather than just the two response strings.

### 37.1. Testing Policy Rejection of Absolute Sandbox Requests

If the application implements a `DestinationPolicy`/gateway guard, assert that an absolute sandbox request is rejected **before the network**, `sandbox.getRequestCount() == 0`, and no production bearer token is attached to the test request. Test through the actual RestClient/WebClient/HTTP interface proxy path rather than calling a policy checker method with mocks.

### 37.2. Testing Same Host with Wrong Path/API Version

One MockWebServer accepts `/v1/health` and `/v2/health`, returning different markers. Assert the gateway produces the right path after builder URI joining; if `baseUrl` ends with `/v1` and the method appends `/v1/health` creating a double prefix, the test must fail. Do not infer the right path solely from the `baseUrl` string.

## 38. Test 2: Testing DNS Mapping with an OkHttp Dns Test Fixture

A test simulating `UnknownHostException` **repeatably** should not depend on real public DNS or modify global `/etc/hosts`. OkHttp allows injecting `okhttp3.Dns` **per client instance**, ideal for controlled unit/integration tests.

### 38.1. Local HTTP Test with a Synthetic Hostname

```java
@Test
void scriptedDnsMapsOnlyApprovedHost() throws Exception {

    try (MockWebServer server = new MockWebServer()) {
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("PARTNER_OK"));

        // Start local IPv4 listener on random port.
        server.start(
            InetAddress.getByName("127.0.0.1"), 0);

        Dns scriptedDns = hostname -> {
            if ("partner.test".equals(hostname)) {
                return List.of(
                    InetAddress.getByName("127.0.0.1"));
            }

            throw new UnknownHostException(hostname);
        };

        OkHttpClient http = new OkHttpClient.Builder()
            .dns(scriptedDns)
            .proxy(Proxy.NO_PROXY) // Test only: do not use proxy.
            .build();

        String url = "http://partner.test:"
            + server.getPort() + "/health";

        Request valid = new Request.Builder()
            .url(url)
            .get()
            .build();

        try (Response response =
                http.newCall(valid).execute()) {
            assertEquals(200, response.code());
            assertEquals("PARTNER_OK",
                response.body().string());
        }

        Request invalid = new Request.Builder()
            .url("http://unmapped.test:"
                + server.getPort() + "/health")
            .get()
            .build();

        IOException error = assertThrows(
            IOException.class,
            () -> {
                try (Response ignored =
                        http.newCall(invalid).execute()) {
                    // Do not consume: expected to fail before HTTP.
                }
            });

        assertTrue(error instanceof UnknownHostException
            || TransportErrors.hasCause(
                error, UnknownHostException.class));

        assertEquals(1, server.getRequestCount());
    }
}
```

The illustration uses JUnit 5, OkHttp 4.x `okhttp3.Dns`, and MockWebServer 4.x (imports required). `.test` is reserved for testing, and `127.0.0.1` listens locally only. `Proxy.NO_PROXY` applies **for the test client** to ensure lookup happens on the client; production proxy policy must not be altered for tests. The test verifies:
- Host `partner.test` maps to the local stub.
- Other hosts are rejected by the DNS resolver before the network.
- The local HTTP server receives only **one** request.
- No global DNS/hosts state is modified.

### 38.2. Mock HTTP Tests Do Not Verify TLS

The snippet above uses HTTP to test routing/resolver. To extend to HTTPS:
1. MockWebServer listens on TLS with a certificate having **SAN=DNS:partner.test**.
2. The test client trusts only that certificate/test CA.
3. Use the same `Dns` mapping `partner.test` to loopback.
4. The client calls `https://partner.test:port`; enforce certificate/SNI verification.
5. Negative tests use a wrong-SAN cert or untrusted CA → **TLS failure**.
6. Never use `hostnameVerifier((h,s)->true)` or `InsecureTrustManagerFactory`.

Separating these two concerns ensures DNS is never “fixed” by disabling TLS. If using OkHttp 5, check the corresponding `mockwebserver3`/`okhttp-tls` module API.

### 38.3. JDK HttpClient Has No Equivalent Dns Hook

Java 17 JDK HttpClient has no builder-level `Dns` injection like OkHttp. To test deterministic DNS failures on JDK transport, use controlled local DNS test infrastructure/network namespaces, or test `InetAddress`/gateway config separately; **never mutate JVM-global DNS in parallel JUnit tests**. A test that merely mocks `HttpClient.send` does not prove resolver behavior.

## 39. Test Matrix for Network Incidents and Wrong Endpoints

| ID | Scenario | Expected classification | Evidence |
|---|---|---|---|
| DNS-01 | Valid approved host, valid A record | HTTP success | Server stub sees request |
| DNS-02 | Nonexistent host per test resolver | dns_resolution | No HTTP server request |
| DNS-03 | DNS SERVFAIL in controlled resolver | dns_temp_failure | Error before connect |
| DNS-04 | DNS query timeout | dns_timeout | Query deadline, bounded operation |
| DNS-05 | A-only host | IPv4 direct works | Correct socket peer |
| DNS-06 | AAAA-only host | IPv6 works/fails per test network | Explicit family assertion |
| DNS-07 | A+AAAA, IPv6 broken | connect failure/fallback | No false NXDOMAIN classification |
| DNS-08 | Negative cache after record fix | stale negative | Test TTL behavior |
| DNS-09 | Positive cache old IP | stale positive | Old peer on fresh connection |
| DNS-10 | DNS after JVM restart vs in-process | cache-lifecycle | Different resolver snapshots |
| DNS-11 | Netty resolver vs JDK InetAddress | backend-specific | Different cache/query traces |
| DNS-12 | Search suffix expands service in wrong namespace | wrong_endpoint | Service marker/record path |
| DNS-13 | Missing Kubernetes Service | dns_resolution | Correct FQDN query fails |
| DNS-14 | Valid Service DNS, wrong selector | wrong_backend | EndpointSlices/recorded response |
| DNS-15 | CoreDNS forwarder SERVFAIL | dns_temp_failure | CoreDNS logs/metrics |
| DNS-16 | Proxy owns target DNS | proxy_route | CONNECT and proxy evidence |
| DNS-17 | Custom resolver forces client DNS | dns_resolution | Network behavior changes |
| DNS-18 | Local hosts file overrides DNS | wrong_target | NSS/hosts vs dig |
| URL-01 | RestClient relative URI | correct_origin | Prod stub receives 1 |
| URL-02 | RestClient absolute sandbox URI | wrong_origin | Sandbox stub receives 1 |
| URL-03 | WebClient absolute URL bypass policy | rejected before network | No request at sandbox |
| URL-04 | Scheme http instead of https | blocked_policy | No insecure downgrade |
| URL-05 | Port typo | tcp_connect | DNS still valid |
| URL-06 | Double API path/prefix | wrong_route | Actual path differs |
| URL-07 | Untrusted redirect | blocked_policy | No auth leaked |
| URL-08 | Redirect loop | redirect_limit | Finite attempts/deadline |
| URL-09 | IP literal instead of DNS hostname | TLS SAN mismatch | Certificate validation |
| TLS-01 | Correct DNS, wrong SAN | tls_hostname | No HTTP handler response |
| TLS-02 | Correct DNS, unknown CA | tls_trust | No HTTP handler response |
| TLS-03 | SNI/Host virtual host mismatch | wrong_vhost | 421/404/marker mismatch |
| HTTP-01 | HTTP 404 wrong API version | wrong_route | HTTP response exists |
| HTTP-02 | HTTP 200 sandbox data | wrong_environment | Data contract validation |
| HTTP-03 | HTTP 401/403 partner | auth/authorization | TLS completed |
| POOL-01 | DNS record changed; connection reused | old_connection | Same socket before pool drain |
| POOL-02 | DNS TTL expired; new TCP connection | fresh_target | Correct peer address |
| SEC-01 | DNS rebinding public→private | blocked_egress | No metadata/private disallowed connect |
| SEC-02 | Unexpected Host override | blocked_policy/wrong_vhost | Cannot bypass allowed origin |
| LOAD-01 | 100 concurrent DNS timeouts | bounded_dependency_failure | No DNS retry storm |
| LOAD-02 | Caller cancels during backoff | cancelled | No extra network request |
| LOAD-03 | POST read timeout after send | unknown_outcome | No blind duplicate creation |

### 39.1. Do Not Assert Exception Text Alone

Different Java providers/HTTP backends have different cause wrappers. Test:
- Correct **phase** classification and typed cause.
- Request count verification on the HTTP server/proxy/test DNS server.
- Ensuring no HTTP response is reported for pre-request DNS/TLS errors.
- Correct URI host/port/route and caller identity.
- Asserting bounded timeouts so tests never hang.
- No leaked sockets, connections, or buffers after cancellation.

### 39.2. CI Can Use Kind/Minikube for Namespace DNS

A dedicated Kubernetes DNS integration test can create two Services with the same short name in different namespaces and verify the client enforces the approved FQDN. This is a cluster-level test that does not need to run on every PR unit test; it can run nightly/in CI with clear timeouts and ownership. Do not test split DNS solely by mocking `InetAddress.getAllByName` on a developer laptop.

### 39.3. Testing TLS Requires a Real HTTPS Server

MockWebServer/Java HttpsServer with an appropriate test CA/SAN can prove TLS identity, Host/:authority, and redirects. Fully mocked Java method calls do not execute DNS/TCP/TLS even if the URL string says `https://...`. Always use the **actual deployed transport backend** when the goal is security/network confidence.

## 40. Common Misconceptions When Handling Host/DNS/Endpoint Issues

1. **“UnknownHostException always means the DNS server returned NXDOMAIN.”** It can reflect many resolver failure modes depending on provider; inspect rcode/traces.
2. **“If I can ping the hostname, the HTTP client will definitely work.”** ICMP differs from TCP/443, TLS, and HTTP.
3. **“nslookup succeeding on a laptop proves the Pod will resolve.”** A laptop has a different resolver/VPN/network view.
4. **“dig and Java InetAddress always give the same result.”** Hosts/NSS, JVM caching, and resolvers differ.
5. **“Netty WebClient always uses JVM DNS TTL.”** By default, Reactor Netty has its own async resolver.
6. **“Setting networkaddress.cache.ttl via -D is enough.”** It is a Java security property.
7. **“DNS negative cache is negligible.”** It can keep failures alive after the record is fixed.
8. **“Once TTL expires, the next request definitely connects to the new IP.”** The pool may hold an existing connection.
9. **“Every HTTP request performs a DNS query.”** Caches/pooled connections can avoid lookups.
10. **“HTTP/2 opens a new TCP connection per stream.”** Streams multiplex over the same connection.
11. **“Having an A record in DNS means TCP port 443 is open.”** DNS does not check service listeners.
12. **“Having an AAAA record means the IPv6 route is healthy.”** That address family may be unreachable.
13. **“Connect timeout equals UnknownHost.”** Different phases.
14. **“TLS handshake error means DNS is failing.”** The host may resolve and then fail SAN/trust.
15. **“HTTP 404 is a DNS failure.”** There is an HTTP response; investigate route/backend.
16. **“HTTP 200 proves the right production endpoint was called.”** Sandbox/wrong tenant can also return 200.
17. **“Kubernetes short name inventory always points to one Service.”** Namespace/search suffix decides.
18. **“Service ClusterIP resolving properly means right Pods.”** Selectors/EndpointSlices can still be wrong.
19. **“Pod dnsPolicy Default is equivalent to ClusterFirst.”** No.
20. **“ndots only affects performance, not which name gets resolved.”** Search domains can resolve a different name.
21. **“Adding a trailing dot to a hostname in an HTTPS URL is always harmless.”** SNI/Host/SAN semantics must be checked.
22. **“Public DNS is always the truth for private zones.”** Split-horizon views are a common design.
23. **“CoreDNS Pod Running means all DNS queries succeed.”** Forwarders/cache/network can still fail.
24. **“Restarting CoreDNS should be the first action.”** It can increase blast radius.
25. **“Editing /etc/hosts in one Pod fixes production DNS.”** Hides root cause and is hard to manage.
26. **“RestClient baseUrl forces every request to use that host.”** Absolute URIs can bypass it.
27. **“WebClient baseUrl prevents callers from specifying an absolute URL.”** It is not a security boundary.
28. **“An endpointGuard filter alone prevents SSRF.”** DNS rebinding/redirects/egress still matter.
29. **“The HTTP Host header determines the IP to connect to.”** Socket destination is decided by URI/proxy/resolver.
30. **“Overriding Host manually fixes SNI mismatch.”** Usually introduces a new mismatch.
31. **“SNI and SAN are the same thing.”** SNI selects the certificate; SAN verifies service identity.
32. **“Valid TLS cert for the host proves we called the right API environment.”** Service routing/tenant/path can be wrong.
33. **“HTTP 421 is a DNS error.”** It is an HTTP response regarding target authority/connection routing.
34. **“If redirects are not followed, Location doesn't matter.”** You still need to know why the server redirected.
35. **“Auto-following redirects is always safe for Authorization.”** Per-hop origin/credential checks are needed.
36. **“Redirect after POST always replays body safely.”** Idempotency/body semantics differ.
37. **“A proxy always uses the same DNS as the app Pod.”** Proxies may resolve targets independently.
38. **“Adding a Netty resolver to a proxied client only changes timeouts.”** It can change which side performs DNS.
39. **“HTTPS_PROXY guarantees every Java HTTP backend picks it up.”** Implementations/configs differ.
40. **“NO_PROXY has identical syntax for curl, JDK, and Netty.”** Not by default.
41. **“JDK HttpClient skips proxies if the builder doesn't call proxy().”** It may use the default ProxySelector.
42. **“Checking url.getHost alone stops DNS rebinding.”** Need connect-time IP/egress policy.
43. **“Every private IP must be blocked.”** Approved internal services can be legitimate.
44. **“Every private IP is safe if returned by internal DNS.”** Metadata/internal SSRF remains dangerous.
45. **“Retry UnknownHost as much as possible.”** Can trigger a DNS retry storm on misconfiguration.
46. **“A DNS error guarantees a remote POST wasn't processed.”** Only if the attempt never sent; read timeouts differ.
47. **“Every ResourceAccessException is DNS.”** It wraps connect/TLS/read errors too.
48. **“Spring onStatus can catch UnknownHost.”** There is no HTTP response.
49. **“Using raw exception.message as a Prometheus error tag is fine.”** Can introduce PII/high cardinality.
50. **“HTTP 5xx + DNS failures can share one HTTP status counter.”** DNS has no HTTP status.
51. **“The http.client.requests metric equals DNS query count.”** No.
52. **“A user seeing a sandbox response means the DNS record is wrong.”** Could be app config/path/Host/redirect.
53. **“Connection refused proves the hostname doesn't exist.”** DNS may have succeeded.
54. **“Seeing 200 with curl -k means it's fixed.”** It bypassed TLS verification and could hit the wrong server.
55. **“Curling an IP literal tests identically to a URL hostname.”** Host/SNI/SAN differ.
56. **“Swapping TLS truststores fixes DNS NXDOMAIN.”** Different layers.
57. **“Disabling DNS caching means zero caching anywhere.”** OS/proxy/CoreDNS/pools still exist.
58. **“One passing nslookup is enough to close an incident.”** Actual HTTP/identity/business contract verification is needed.
59. **“Mocking a RestClient/WebClient method to return 200 proves DNS/HTTPS work.”** No real network is involved.
60. **“Changing hosts during an incident doesn't require checking OAuth token audience.”** Can leak credentials or cause wrong side effects.

## 41. Operations and Production Incident Prevention Checklist

### 41.1. Endpoint/Configuration Policy

- [ ] Canonical approved endpoint exists per partner/environment.
- [ ] Endpoint specifies HTTPS scheme, hostname, port, and clear API path/version.
- [ ] URL is validated at app startup, failing fast on invalid config.
- [ ] Gateway uses relative URI templates only when partner host is fixed.
- [ ] Untrusted callers cannot supply arbitrary absolute URLs.
- [ ] `RestClient.Builder.uriBuilderFactory` overrides are reviewed.
- [ ] WebClient filters/RestClient interceptors do not rewrite Host/URI outside contract.
- [ ] Approved environment/service ID is verified in integration tests.
- [ ] OAuth2 audience/client registration/tokens are not reused cross-origin.
- [ ] ConfigMap/Secret/active profile/proxy properties have provenance and change owners.
- [ ] Config rollouts have rollback plans instead of relying on rebooting all Pods.

### 41.2. DNS Resolution and Kubernetes

- [ ] Know each client's actual resolver: JVM/Netty/OkHttp/proxy.
- [ ] JVM DNS security TTL is chosen intentionally, not set via `-D`.
- [ ] Netty DNS queryTimeout/negative TTL/search domains match SLO.
- [ ] DNS TTL/bounds/phases do not cause query storms.
- [ ] A/AAAA records have corresponding IPv4/IPv6 connectivity.
- [ ] Split-horizon DNS views are documented per environment/network.
- [ ] Kubernetes DNS policy/namespace/cluster domain are verified.
- [ ] Do not rely on short Service names across namespaces.
- [ ] CoreDNS cache/forwarder/loop behavior is monitored.
- [ ] Pod resolver config collection is included in runbooks.
- [ ] Negative caching after record creation is accounted for.
- [ ] DNS changes have audit/TTL/failover playbooks.
- [ ] Cloud private zones/conditional forwarders have owners.
- [ ] Never add test CAs/hosts/global DNS overrides to production as a “quick fix.”

### 41.3. Network/Proxy/TLS and Routing

- [ ] HTTP client proxy selection is verified at actual runtime.
- [ ] Where the proxy performs destination DNS is confirmed.
- [ ] NO_PROXY/nonProxyHosts semantics are tested per backend.
- [ ] Egress allowlist covers scheme/host/port/CIDR per trust boundary.
- [ ] DNS rebinding and per-hop redirects are mitigated at connect/egress controls.
- [ ] Credentials are never sent to unapproved redirect origins.
- [ ] TLS hostname verification and certificate chain validation remain enabled.
- [ ] SNI, SAN, Host/:authority are verified in server/gateway integration tests.
- [ ] Gateway/ingress host/path/rewrite/selector/weights are tested.
- [ ] Kubernetes Service/EndpointSlices do not point to wrong Pods.
- [ ] HTTP/2 connection coalescing/reuse is understood when 421 occurs.
- [ ] Pool connection max lifetime/drain plan aligns with DNS failover.
- [ ] Do not allow arbitrary HTTP→HTTPS downgrades or vice versa.
- [ ] API path/method/version/schema and tenant scope are part of the contract.

### 41.4. Resilience and Telemetry

- [ ] DNS/Connect/TLS/HTTP errors have typed classifiers by phase.
- [ ] Never record fake HTTP 500/503 when DNS yields no response.
- [ ] Overall operation deadline covers pool wait/DNS/connect/backoff.
- [ ] Max retries/RateLimiter/Bulkhead do not amplify DNS outages.
- [ ] POST has idempotency/reconciliation when network outcome is unknown.
- [ ] HTTP attempt counts are separated from business operation outcome counts.
- [ ] Logs/traces retain only permitted sanitized hostname/partner aliases.
- [ ] Metric tags are low-cardinality; no raw URLs, private IPs, or auth tokens.
- [ ] DNS latency/errors, pool acquire, TCP/TLS phases, and HTTP outcomes are monitored.
- [ ] Alerts are scoped by region/namespace/client backend and business impact.
- [ ] Trace sampling is never used as the sole source of SLO accuracy.
- [ ] PII/credentials do not appear in curl debug/incident attachments.
- [ ] Runbook exists with decision tree, blast radius, safe rollback, and business reconciliation.

### 41.5. Automated Tests and Release Safeguards

- [ ] Unit tests cover URL validation with scheme/host/port/userinfo/fragment/path.
- [ ] Test verifies absolute URI bypass is blocked by gateway policy.
- [ ] Two local HTTP stubs prove requests go to the approved origin.
- [ ] DNS failures are tested via a test resolver without requiring public DNS.
- [ ] Test verifies unknown host fails before HTTP handler without fake 5xx.
- [ ] Test A/AAAA and IPv6 route issues when platform supports them.
- [ ] Test Kubernetes short name vs FQDN namespace.
- [ ] Test CoreDNS/SERVFAIL/timeout using controlled infrastructure.
- [ ] Test split DNS/proxy target resolution paths.
- [ ] Test cross-origin redirects are blocked or validated per hop.
- [ ] Test valid TLS identity and invalid SAN/certificate separately.
- [ ] Test connection pooling/DNS cutover with fresh connections.
- [ ] Test no hidden transport retries/redirects outside budget.
- [ ] Test 404/421/wrong response marker with real HTTP responses.
- [ ] Test rate limiter/timeout/cancel during DNS outage.
- [ ] Test that unauthorized metadata/internal destinations cannot be reached.
- [ ] Test no token/cookie leak when URI is wrong.
- [ ] Test newly rolled-out application reaches expected Service/environment.
- [ ] Regression tests cover Spring builder/request factory/connector changes.
- [ ] Resolved incidents have postmortems and prevention checks.

## 42. Self-Check Questions and Case Exercises

1. Distinguish `UnknownHostException` from `ConnectException`, `SSLHandshakeException`, and HTTP 404.
2. Why can an HTTP 200 be considered a **wrong endpoint incident**?
3. When `getAllByName` returns an IP but WebClient still throws UnknownHost, what should you check?
4. What cache TTL security properties does Java 17 `InetAddress` have?
5. Why is `-Dnetworkaddress.cache.ttl=30` not the standard way to set TTL?
6. How do positive vs negative DNS caching differ?
7. Why do `dig` and `getent ahosts` results differ?
8. Why does a successful DNS query not guarantee TCP connect to port 443?
9. How do NXDOMAIN, NODATA, SERVFAIL, and timeout differ in meaning?
10. Why is `UnknownHostException` insufficient to determine the DNS rcode?
11. How does a CNAME affect the A/AAAA resolution chain?
12. When a hostname has multiple A records, why can Pods call different IPs?
13. Why does the existence of an AAAA record not mean IPv6 is reachable?
14. What hypothesis does `curl -4/-6` test? Does it prove the JDK behaves like curl?
15. How does `curl --resolve` differ from calling an IP literal directly in HTTPS?
16. Why not use `curl -k` as a certificate workaround while investigating DNS?
17. How do TLS SNI, SAN, and HTTP Host/:authority differ?
18. Why does a valid certificate still not guarantee the right business endpoint?
19. When does HTTP 421 occur and how does it differ from a DNS failure?
20. How can a redirect cause a token to be sent to the wrong host?
21. Why does `RestClient.Builder.baseUrl` not prevent absolute URI bypass?
22. When using a custom `uriBuilderFactory`, what must be checked regarding baseUrl?
23. How should a RestClient gateway be designed to reject arbitrary absolute URLs?
24. Does an unsubscribed WebClient `Mono` trigger a DNS request?
25. Why does `WebClient.retrieve().onStatus(...)` not catch TLS/DNS failures?
26. Should Spring `ResourceAccessException` be mapped to DNS error by default?
27. If JDK `HttpClient` does not call `proxy()`, is a direct connect guaranteed?
28. When a request goes through an HTTP CONNECT proxy, who can perform target DNS resolution?
29. Why can adding a custom Netty resolver break a working proxied setup?
30. Does `HTTP_PROXY` in a Pod guarantee Java/Netty uses it?
31. How does a Kubernetes Service short name depend on namespace?
32. When calling `inventory` from namespace `staging`, what name can be resolved?
33. How can `ndots:5`/search domains trigger extra DNS queries?
34. Why should you not arbitrarily append a trailing dot to an HTTPS application URL?
35. How does `dnsPolicy: Default` differ from `ClusterFirst`?
36. When Service DNS returns the right ClusterIP but reaches the wrong backend, what do you inspect?
37. How do CoreDNS forwarder loops and DNS caching impact an incident?
38. Why should restarting CoreDNS not be the first step?
39. How does split-horizon DNS give the same hostname different IPs per VPC?
40. Is a public resolver always the source of truth for private partner DNS?
41. When an A record just changed but Java still calls the old IP, which mechanisms could be responsible?
42. Why does DNS TTL=0 not guarantee requests always go to the new IP?
43. How does HTTP/2 pooling affect DNS query counts and TCP connections?
44. How should DNS cutover be tested requiring new sockets instead of reusing existing connections?
45. What is DNS rebinding and why is checking the hostname string alone insufficient?
46. Why can blocking all private IPs break legitimate internal services?
47. How do you protect OAuth2 tokens when a URL redirects to another origin?
48. When should DNS timeouts be retried and when should they not?
49. Why does retrying an NXDOMAIN typo increase DNS load uselessly?
50. Distinguish a timeout **before network send** from a read timeout after a POST body is sent.
51. Why can a CircuitBreaker tripping on a local Pod DNS error create a false dependency outage?
52. Is the `http.client.requests` metric equal to wire sends/origin requests?
53. When DNS fails, what should be recorded for HTTP status?
54. Why should raw hostnames/URLs/exception messages not be attached as Prometheus labels?
55. Choose three metrics that give early warning of a DNS retry storm.
56. Describe a test using two MockWebServers proving an absolute URI goes to the wrong origin.
57. How does OkHttp `Dns` enable deterministic lookup testing without editing the hosts file?
58. Does a mock HTTPS test without a real TLS handshake prove hostname verification?
59. Why does a negative hostname test need a trusted certificate chain to isolate SAN failure?
60. After fixing an incident, what evidence is required before closing it beyond a passing `nslookup`?

### 42.1. Exercise A — Classify a Log Record

Five events are provided:

```text
A: java.net.UnknownHostException: billing.partner.example.invalid
B: java.net.ConnectException: Connection refused: 192.0.2.40:443
C: javax.net.ssl.SSLHandshakeException: No subject alternative DNS name matching ...
D: HTTP 404 + X-Service-Id: billing-sandbox
E: HTTP 421 Misdirected Request
```

**Requirements:**
- Classify the phase of A–E.
- Indicate which events have an HTTP response.
- List at least two evidence sources for each event.
- Distinguish DNS resolution, TCP listener, TLS identity, HTTP route, and wrong environment.
- Propose one change **without weakening TLS/egress security** for each root cause.
- Create low-cardinality `error_type` tags; do not put raw private hostnames in labels.

### 42.2. Exercise B — Two Pods, Same URL, Different Results

```text
Pod orders-1 (namespace orders):
  GET http://inventory/health → 200 {environment:"production"}

Pod staging-1 (namespace staging):
  GET http://inventory/health → 200 {environment:"staging"}
```

**Investigation hints:**
1. Read each Pod's namespace and `/etc/resolv.conf`.
2. Resolve the short name `inventory` and the expected FQDN.
3. Compare Service selectors/EndpointSlices.
4. Set an approved FQDN/URI; never assemble namespaces from user input.
5. Test response markers/tenant scope and network egress.
6. Audit requests already sent to the wrong environment.

**Criteria:** state clearly “DNS worked, but resolved via search path to the wrong business target”; do not report NXDOMAIN as the cause.

### 42.3. Exercise C — DNS Cutover With Stale Connections Remaining

```text
t0 DNS partner = IP A
t1 client opens HTTP/2 connection to A
t2 DNS partner changes to IP B, TTL 30s
t3 dig in Pod returns B
t4 some requests still served by A
```

Draw a timeline including authoritative DNS TTL, JVM/Netty cache, pool reuse, and new connection. Write a test plan:
- Capture actual resolved addresses/peer on an approved transport.
- Run with and without pool reuse.
- Create a new client/connection per trust policy.
- Assert service identity/environment/version and HTTP status.
- Do not mass-restart the entire cluster as the sole verification method.
- Bound rollout/rollback and monitor errors/latency.

### 42.4. Exercise D — Proxy DNS and Custom Reactor Netty Resolver

Assume target `partner.private.example.invalid` is only resolvable by the corporate network proxy. WebClient succeeds via the HTTP proxy. After adding `.resolver(spec -> spec.queryTimeout(...))`, requests start throwing UnknownHost.

Do the following:
- Identify who is responsible for target resolution before and after the change.
- Write a proxy CONNECT test controlling target DNS.
- Distinguish proxy hostname errors from target hostname errors.
- Propose a revert/config change with rollback.
- Verify TLS certificate SAN/hostname on the final HTTPS path.
- Do not use trust-all or raw IP URLs to bypass proxy validation.

### 42.5. Exercise E — SSRF and URL Allowlist

An HTTP gateway is configured with `https://api.prod.example.invalid` yet still accepts `uri(URI)` from callers. An attacker passes internal absolute URLs:

```text
http://127.0.0.1:8080/admin
http://169.254.169.254/...
https://other.example.invalid/collect?token=...
```

These URLs are **attack samples**; do not call real endpoints when testing. Design guards and egress controls such that:
- URLs outside the partner contract are rejected **before the network**.
- Authorization/Cookies are never sent to other endpoints.
- Redirects are also checked on every hop.
- DNS rebinding/private/link-local addresses are checked at the connect/egress boundary.
- Only approved internal CIDRs are permitted when business truly requires them.
- Metrics contain no raw attack URLs in labels.

### 42.6. Exercise F — Write a First 15-Minute Runbook

For the first 15 minutes of a production incident, build a table containing **time, owner, observation, hypothesis, action, expected evidence, rollback**. At minimum:
- 0–3 min: identify business impact and protected writes.
- 3–5 min: normalize URL/config/error phase.
- 5–8 min: check resolver/proxy, IP families, Pod/CoreDNS.
- 8–10 min: check TLS/Host/redirect/gateway route.
- 10–13 min: apply canary mitigation, rollback if wrong.
- 13–15 min: verify requests hit the right endpoint, SLO/attempts/side effects, notify stakeholders.

Minute markers are an **exercise framework**, not a guarantee every incident can be resolved in 15 minutes. In high-risk situations, prioritize isolating side effects and coordinating with the incident commander over hasty actions.

## 43. Official References and Further Reading

### 43.1. Java, HTTP Clients, and Caching

- **Oracle Java SE 17 — InetAddress:** `getAllByName`, name service, positive/negative DNS cache, and security properties. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/InetAddress.html
- **Oracle Java SE 17 — Networking Properties:** DNS cache configuration and proxy options. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/doc-files/net-properties.html
- **Oracle Java SE 17 — HttpClient:** default proxy selector, redirect, SSL, and send semantics. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Oracle Java SE 17 — HttpClient.Builder:** `connectTimeout`, `followRedirects`, `proxy`, and `sslContext`. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.Builder.html
- **Oracle Java SE 17 — ProxySelector:** default proxy routing and `select(URI)`. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/ProxySelector.html
- **AWS SDK for Java 2.x — DNS TTL guidance:** `networkaddress.cache.ttl` is a Java security property, not a -D system property. https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/jvm-ttl-dns.html

### 43.2. Spring, Reactor Netty, and OkHttp

- **Spring Framework 6.2 — RestClient.Builder:** `baseUrl`, absolute URI override, and `uriBuilderFactory`. https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/web/client/RestClient.Builder.html
- **Spring Framework — REST Clients:** blocking HTTP client, request factories, handling exceptions. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** URI configuration, filters, reactive HTTP error handling. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Spring Framework — WebClient Builder:** `baseUrl`/`uriBuilderFactory` and `clientConnector`. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html
- **Reactor Netty — HTTP Client Reference:** Host Name Resolution (`resolver`, TTL, `ndots`, `searchDomains`, query timeout), proxy, and connection pool behavior. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **OkHttp — Dns interface:** injectable hostname lookup in tests and application clients. https://square.github.io/okhttp/4.x/okhttp/okhttp3/-dns/
- **OkHttp — MockWebServer:** deterministic network test server and `RecordedRequest`. https://square.github.io/okhttp/
- **OpenTelemetry — HTTP Spans Semantic Conventions:** `server.address`, `error.type`, and no HTTP status for DNS failure. https://opentelemetry.io/docs/specs/semconv/http/http-spans/

### 43.3. Kubernetes, DNS Standards, and Diagnostics

- **Kubernetes — Debugging DNS Resolution:** Pod `resolv.conf`, CoreDNS service, logs, and common issues. https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/
- **Kubernetes — DNS for Services and Pods:** Service names, namespaces, `ClusterFirst`/`Default` policies. https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/
- **Kubernetes — CoreDNS Configuration:** CoreDNS add-on deployment/customization. https://kubernetes.io/docs/tasks/administer-cluster/dns-custom-nameservers/
- **RFC 1034 — Domain Names: Concepts and Facilities:** DNS labels, authoritative/recursive concepts. https://www.rfc-editor.org/rfc/rfc1034
- **RFC 1035 — Domain Names: Implementation and Specification:** DNS record types, messages. https://www.rfc-editor.org/rfc/rfc1035
- **RFC 2308 — Negative Caching of DNS Queries:** caching NXDOMAIN/NODATA responses. https://www.rfc-editor.org/rfc/rfc2308
- **RFC 6761 — Special-Use Domain Names:** reserved names for testing/documentation. https://www.rfc-editor.org/rfc/rfc6761
- **RFC 9110 — HTTP Semantics:** Host/authority, status codes, 421, and redirects. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9525 — Service Identity in TLS:** certificate hostname verification. https://www.rfc-editor.org/rfc/rfc9525
- **curl manpage — --resolve:** host:port→IP mapping while requesting a hostname URL. https://curl.se/docs/manpage.html#--resolve

### 43.4. Outbound Security and Telemetry

- **OWASP — SSRF Prevention Cheat Sheet:** host allowlisting, DNS rebinding, redirect/IP/egress security. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- **OWASP — Logging Cheat Sheet:** log injection, sensitive data masking/redaction. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- **W3C Trace Context:** `traceparent`/`tracestate` across outbound requests. https://www.w3.org/TR/trace-context/
- **Micrometer — Observation Introduction:** distinguishing HTTP exchange observations and business operation metrics. https://docs.micrometer.io/micrometer/reference/observation/introduction.html

## 44. Conclusion: DNS, Destination, and Business Endpoint Must Be Confirmed Separately

When an HTTP client cannot reach a partner or returns results from the wrong place, always ask in order:

1. **What URI did the application actually build?** Check scheme, canonical hostname, port, relative/absolute URI, config precedence, and redirect targets.
2. **Who is the actual resolver?** JVM `InetAddress`, Reactor Netty, libc/OS, Kubernetes CoreDNS, node-local DNS cache, or proxy. Check DNS view, A/AAAA, search suffixes, TTL, and negative caching.
3. **Where do the address and socket actually go?** Check selected IP family, proxy CONNECT, route/firewall/port, and connection pool reuse.
4. **Do TLS and HTTP validate the right service?** Check SNI, certificate SAN/trust, Host/:authority, gateway/ingress selectors, path/version, token audience, and business response markers.
5. **Is the remediation safe?** Never disable TLS verification, never blindly retry side-effecting POSTs, never trust arbitrary DNS/redirect targets, and never leak credentials.
6. **Is closure evidence sufficient?** Fresh connection to the approved target, HTTP route/response matching contract, error/latency metrics stabilized, affected operations reconciled, and regression tests preventing recurrence.

**Remember:** `UnknownHostException` **is not HTTP 503**, `HTTP 404` **is not a DNS error**, and `HTTP 200` **does not prove the right endpoint**. The same hostname can resolve differently by namespace/VPC/proxy; the same DNS answer can lead to a different virtual host or tenant. Diagnosis must walk **URI → resolver → address/route → TLS identity → HTTP authority/route → business contract**, always grounded in evidence from the **actual runtime HTTP client**. That is how to fix the true root cause without weakening security or amplifying incidents with retries.
