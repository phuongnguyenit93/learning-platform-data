# Configuring Proxies and Network Paths to Vault

## 1. Identify the Network Path Before Configuring Spring Vault

Java applications using **Spring Vault** call the **HashiCorp Vault** HTTP API via `VaultTemplate` to perform workload login, read KV secrets, manage tokens/leases, invoke Transit encryption, or call PKI. All those operations require a network path from the application to the **Vault API endpoint**. When that path passes through a forward proxy, ingress, load balancer, or service mesh, a seemingly valid URL can still fail due to DNS, routing, firewall, TLS, or forwarding rules.

Distinguish three concepts:

| Component | Where Does It Sit? | Primary Responsibility | Who Configures It? |
| --- | --- | --- | --- |
| **Direct connection** | Java → Vault API endpoint | Java opens a connection directly to the target host/port. | Application endpoint and network config. |
| **Forward proxy (outbound proxy)** | Java → proxy → Vault | Forwards outbound connections from the application; often enforces egress policies. | Java-side HTTP client and egress proxy. |
| **Reverse proxy / ingress / load balancer** | Java → entry point → Vault | Exposes hostname, TLS, load balancing, and routing to Vault. | Infrastructure team; Java calls the published hostname. |

A forward proxy and a reverse proxy can both exist on the same path; they are not two names for the same setting.

```text
Direct:
Java ───────────── HTTPS ───────────────────► Vault API :8200

Via forward proxy:
Java ──► Egress proxy ── HTTPS tunnel ──────► Vault API :8200

Via reverse proxy/ingress:
Java ─────── HTTPS ──► Ingress/LB ──► Vault API :8200

Combined:
Java ──► Egress proxy ──► Ingress/LB ──► Vault API :8200
```

The address configured in Spring Vault is the **logical address of the Vault API the application needs to reach** (for example, `https://vault.example.internal:8200` or `https://vault.example.com`). The **forward proxy** address is configured **separately in the HTTP transport**; never replace `spring.cloud.vault.uri` with the proxy URL.

## 2. What Layers Make Up the Network Path?

A request can pass sequentially through multiple layers:

```text
VaultTemplate
    │
    ▼
Spring HTTP transport
    │
    ├── DNS / service name
    ├── Choose direct or forward proxy
    ├── TCP / NAT / firewall / network policy
    ├── TLS handshake and hostname verification
    ├── HTTP request: /v1/...
    ▼
Ingress / LB / Vault listener
    │
    ▼
Vault API: authentication → policy → KV / Transit / PKI / token-lease
```

These are **distinct** layers:

- **DNS:** does the hostname in the URL resolve from the Java runtime environment?
- **Network path:** is the Pod, VM, or container allowed to connect to the exact target address and port?
- **Transport:** does the HTTP client actually use or bypass the proxy as intended?
- **TLS:** does the endpoint present a certificate from a trusted CA with a SAN matching the URI host?
- **HTTP/Vault:** does the request hit the right `/v1/...`, auth method, mount, and policy?

For example, a TLS certificate error and a Vault `403` error can occur on the exact same URL but must be resolved at completely different layers. Changing a policy will not fix DNS; changing a proxy will not grant token permissions.

## 3. Direct Access to the Vault API

When the Java application and Vault live in the same routable network zone, the simplest approach is calling the Vault API endpoint directly:

```text
Java Pod ──► Service/DNS: vault.vault.svc.cluster.local:8200
                     └──► Vault API listener
```

Example internal Vault endpoint:

```text
https://vault.example.internal:8200
```

Before deploying, verify:

1. **Scheme** `https` matches the actual listener or TLS endpoint; an HTTP dev server on the same host is strictly an isolated test case.
2. **Host** resolves from the actual workload; `localhost` inside a Pod/container points to its own local network namespace, not an arbitrary Vault Pod.
3. **Port** is the entry point's HTTP API port, typically `8200` when the Vault listener is exposed directly or `443` with an HTTPS ingress; `8201` is typically the cluster communication port, not the HTTP API port for Java.
4. **Firewall / NetworkPolicy / routes** permit traffic from the workload to the endpoint, including return traffic over established connections.
5. **TLS trust** is valid for the host Java actually calls.

Do not use `0.0.0.0` as a client target: that address is normally used to **bind a server-side listener**. For Vault HA, use an endpoint capable of adapting when nodes change rather than hardcoding a single Pod IP.

## 4. Forward Proxy: Application Traffic Leaving Through an Egress Proxy

A forward proxy sits on the application's **outbound path**. It typically enforces allowed/disallowed destination rules or requires proxy authentication.

### 4.1. HTTPS Through an HTTP Forward Proxy and the CONNECT Method

When Java calls `https://vault.example.internal:8200` through an HTTP forward proxy at `proxy.example.internal:3128`, the typical flow is:

```text
Java ── TCP ──► proxy.example.internal:3128
                 │
                 │ CONNECT vault.example.internal:8200
                 ▼
           Proxy opens TCP to Vault
                 │
Java ═════════ TLS to vault.example.internal ═══════► Vault
                 │
            HTTP request /v1/... travels inside TLS tunnel
```

In a **CONNECT tunnel** without TLS decryption, the proxy sees the destination and some network metadata but cannot read Vault tokens or secret bodies inside HTTPS. **Java must still verify Vault's CA and hostname/SAN** at the far end of the tunnel. Proxy configuration must never be used to bypass TLS verification.

If an organization uses **TLS inspection** at the proxy, that is a different model: the proxy actively terminates TLS and issues a substitute certificate configured as trusted by Java. The proxy then becomes a point capable of inspecting HTTP contents and Vault secrets; this requires architectural approval, data-protection policies, and proper CA setup. For Vault, an uninspected TLS tunnel usually keeps trust boundaries simpler.

### 4.2. A Proxy URL Is Not a Vault URL

| Property | Example | Role |
| --- | --- | --- |
| Vault URI | `https://vault.example.internal:8200` | Hostname used for the Vault API, HTTP Host, and TLS verification. |
| Forward proxy | `proxy.example.internal:3128` | Where the HTTP client makes its initial network connection. |
| API path | `/v1/auth/kubernetes/login` | Vault operation constructed by the client for the auth method. |

When enabling a forward proxy, do not turn the Vault URI into `http://proxy.example.internal:3128/v1/...`. The proxy is a **transport-routing** setting in the HTTP client, not a Vault mount or API endpoint.

### 4.3. `HTTPS_PROXY`, `NO_PROXY`, and Java

Many command-line tools like `curl` understand proxy environment variables:

```bash
export HTTPS_PROXY="http://proxy.example.internal:3128"
export NO_PROXY="localhost,127.0.0.1,vault.vault.svc.cluster.local"
```

These illustrate **environment configuration for tools that support them**. Java/Spring Vault HTTP clients are **not guaranteed** to read `HTTPS_PROXY` or `NO_PROXY` automatically; behavior depends on the HTTP implementation, JVM properties, and customizers. Therefore, when `curl` succeeds through a proxy while `VaultTemplate` bypasses it (or vice versa), inspect the application's actual transport.

**Proxy bypass** rules also matter: a Pod may need to call Vault directly via Kubernetes Service DNS, while off-cluster endpoints go through an egress proxy. `NO_PROXY` rules only take effect if the client in use actually supports and applies that syntax.

## 5. Configuring a Forward Proxy Directly in Spring Vault

When manually constructing `VaultTemplate`, you can configure a proxy on the `ClientHttpRequestFactory`. The example below uses `SimpleClientHttpRequestFactory` (Spring Web, backed by the JDK HTTP stack) and **an HTTP forward proxy**:

```java
import java.net.InetSocketAddress;
import java.net.Proxy;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration(proxyBeanMethods = false)
class VaultNetworkConfig {
    @Bean
    VaultTemplate vaultTemplate(ClientAuthentication authentication) {
        VaultEndpoint endpoint = new VaultEndpoint();
        endpoint.setScheme("https");
        endpoint.setHost("vault.example.internal");
        endpoint.setPort(8200);

        SimpleClientHttpRequestFactory transport =
                new SimpleClientHttpRequestFactory();
        transport.setProxy(new Proxy(
                Proxy.Type.HTTP,
                new InetSocketAddress("proxy.example.internal", 3128)));
        transport.setConnectTimeout(3_000);
        transport.setReadTimeout(10_000);

        return new VaultTemplate(endpoint, authentication, transport);
    }
}
```

This example assumes the application already defines a valid `ClientAuthentication` bean, such as Kubernetes or AppRole workload login. This configures only transport/endpoint; the authentication bean, truststore, and dependencies must be provided separately.

**Limitations and notes:**

- `setProxy` applies only to **that specific request factory**. It does not automatically enable the proxy for other HTTP clients in the application, such as a login/session manager client or token/lease renewal client if configured separately.
- If the proxy requires **proxy authentication** (often returning HTTP `407 Proxy Authentication Required`), provide credentials securely per your HTTP client's mechanism. Never embed proxy usernames/passwords in the Vault URI, logs, or Java source.
- Requirements like connection pooling, complex proxy authentication, custom TLS, or multi-route bypass rules may fit Apache HttpClient better. Check the exact APIs of your Spring Framework and Apache HttpClient versions rather than assuming proxy code looks identical across major versions.
- Connect timeout bounds only the connection phase controlled by the HTTP client; if the proxy accepts CONNECT and the upstream hop stalls, distinguish proxy timeout, TLS timeout, read timeout, and business deadline.

### 5.1. JVM Proxy Properties: When to Use Them?

With the JDK's default HTTP stack, you may encounter JVM system properties:

```text
-Dhttps.proxyHost=proxy.example.internal
-Dhttps.proxyPort=3128
-Dhttp.nonProxyHosts=localhost|127.*|*.svc.cluster.local
```

`https.proxyHost`/`https.proxyPort` select the HTTPS forward proxy for HTTP clients that **honor the JVM's default proxy mechanism**. `http.nonProxyHosts` is a bypass pattern commonly used by JDK `URLConnection` for HTTPS as well; verify with your actual HTTP client/version. These settings are **JVM-wide** and can affect non-Vault HTTP requests too.

If you explicitly pass a `Proxy` to the request factory as in the earlier example, do not assume JVM properties override it. Pick **one clear source of transport configuration**, verify requests take the right route, and avoid conflicts between global proxy settings and Vault-specific proxy settings.

## 6. Spring Cloud Vault: Distinguishing Bootstrap from HTTP Transport

In projects using **Spring Cloud Vault**, the Vault URI can be declared as:

```yaml
spring:
  cloud:
    vault:
      uri: "https://vault.example.internal:8200"
      connection-timeout: 3000
      read-timeout: 10000
```

These properties describe the **Vault endpoint** and wait limits on Spring Cloud Vault's HTTP client when supported by your version. They **do not declare a forward proxy**. Never invent property names like `spring.cloud.vault.proxy-host` assuming Spring Cloud Vault will honor them without verifying your deployed version's docs and customizer support.

Especially when using Config Data import:

```yaml
spring:
  config:
    import: "vault://"
```

Vault can be contacted **very early during application startup**, before regular application-defined `VaultTemplate` beans are created. Configuring a proxy on a post-startup `VaultTemplate` **will not necessarily** let Spring Cloud Vault Config Data fetch configuration from Vault during bootstrap.

When using Spring Cloud Vault, determine precisely:

1. Which component makes the HTTP call to Vault during **bootstrap/config import**?
2. Does the HTTP request factory/client used by that component receive **proxy, CA/truststore, timeout**, and bypass rules via configuration mechanisms supported by your version?
3. Do the HTTP clients used for **workload login, token/lease renewal, and business `VaultTemplate` calls** share the same route/proxy?

If a proxy is needed during bootstrap, use HTTP client customization or JVM proxy configuration **supported and verified for your exact Spring Cloud Vault version**. Never infer that Java is ready simply because `curl` works with `HTTPS_PROXY`.

## 7. Reverse Proxies, Ingresses, and Load Balancers

Unlike a forward proxy, a **reverse proxy** is an **entry point** to the Vault service. Java does not necessarily know which backend node the proxy routes to internally.

### 7.1. TLS Termination or TLS Passthrough?

Two common deployment models:

```text
TLS termination at ingress:
Java ── HTTPS ──► Ingress (ingress certificate)
                            └── HTTP or separate HTTPS ──► Vault

TLS passthrough:
Java ══════════ TLS tunnel via L4 LB ═══════════════► Vault listener
                   (Vault presents TLS certificate)
```

**TLS termination** creates two separate network hops: Java → ingress and ingress → Vault. The Java application validates only the certificate chain/SAN at the TLS endpoint it sees (the ingress); if the backend hop uses HTTPS, the ingress must validate the backend certificate per its own policy.

**TLS passthrough** lets the Vault listener terminate TLS directly, which is useful when Vault needs to inspect the TLS client certificate directly for **Vault cert authentication**. If the ingress terminates mTLS, the Vault backend normally **cannot automatically see** Java's client certificate; never blindly substitute an arbitrary HTTP header for it.

When configuring the URI for Java, choose the **hostname and port published to clients**:

```yaml
spring:
  cloud:
    vault:
      uri: "https://vault.example.com" # HTTPS ingress on port 443
```

Do not use backend port `:8200` if clients are only allowed to reach the ingress on port 443. When an ingress serves multiple hostnames, the server certificate must include a SAN matching **the hostname in Java's URI**.

### 7.2. API Paths, Rewrites, and Host Headers

The Vault HTTP API uses the `/v1` prefix; mounts like `secret`, `transit`, and `pki` are part of the **API path**, not part of the Vault endpoint:

```text
https://vault.example.com/v1/sys/health
https://vault.example.com/v1/secret/data/app/config
https://vault.example.com/v1/transit/encrypt/payment-key
```

To avoid path-prefix confusion, the easiest option to manage is exposing Vault on a **dedicated hostname at the URL root** and forwarding `/v1/*` intact to Vault. If a gateway must publish `https://gateway.example.com/vault`, it may need to rewrite `/vault/v1/*` to `/v1/*`, and the HTTP client/Spring Vault must support that base path. **Do not assume** merely appending `/vault` to `spring.cloud.vault.uri` makes every client version build valid URLs.

A reverse proxy must also handle `Host`, SNI, redirect addresses, and timeouts properly. Headers like `X-Forwarded-For` or `X-Forwarded-Proto` are meaningful only when set by a **trusted proxy**; never use client-supplied values from untrusted callers as a basis for Vault authorization.

### 7.3. Vault HA, Health Checks, and Redirects

A Vault HA cluster can contain active, standby, and other node states. A load balancer must design health checks to match how the system intends to route requests. Vault exposes `/v1/sys/health`, which can return HTTP statuses other than `200` when a node is standby, sealed, or uninitialized; health-check query parameters can be configured according to check goals.

For example:

```bash
curl --include --cacert vault-ca.pem \
  "https://vault.example.internal:8200/v1/sys/health"
```

If a proxy/LB treats every non-`200` status as unhealthy, it may drop standby nodes even when standbys have proper request-forwarding/handling mechanics. Conversely, accepting every response as healthy can route traffic to sealed or uninitialized nodes. Health-check rules must match your topology, Vault HA behavior, and failover policy.

Vault uses `api_addr` to advertise its API address in scenarios such as redirects. When a client receives a redirect to an address unresolvable from the Java Pod, a hostname valid only on the node network, or an endpoint whose certificate fails SAN matching, requests can fail even though the initial LB URL was completely valid.

Check **advertised addresses, reachability of redirect targets, and TLS verification at every step**; never work around failures by disabling hostname verification or blindly following redirects to untrusted hosts.

## 8. Kubernetes and Service Mesh: Who Goes Through a Proxy?

In Kubernetes, the path to Vault may involve DNS, `Service`, CNI/network policies, egress gateways, and sidecars:

```text
App Pod ─► DNS vault.vault.svc.cluster.local
   │
   ├── direct via ClusterIP Service ───────────► Vault Pods
   └── via sidecar/egress gateway (if present) ─► Vault/Ingress
```

Common points of confusion:

- **Pod DNS:** `vault.vault.svc.cluster.local` is only valid when the namespace and Service actually have those names. A Pod in another namespace does not share `localhost` with Vault.
- **NetworkPolicy:** permit the right outbound TCP traffic to the Vault API or egress gateway; if using a forward proxy, allow traffic to the **proxy**, and ensure the proxy is permitted to reach Vault.
- **Service mesh sidecar:** can intercept and route traffic transparently at the Pod level. Do not infer that the Java HTTP client selected an explicit forward proxy just because mesh routing is working.
- **mTLS inside the mesh:** mTLS on the sidecar ↔ sidecar/gateway hop is the mesh's transport layer; it **does not automatically become Vault cert auth** or issue Vault tokens to workloads.
- **DNS and SNI:** the host used by the application must match the SAN at the TLS termination point; Service DNS and ingress DNS may require different certificates.

If Vault sits **outside** the cluster, verify egress NAT, proxies, firewalls, and DNS from inside the application Pod itself; testing from an administrator's laptop does not represent the Pod's real network.

## 9. Timeouts, Connection Pools, and Retries Across Multiple Hops

A multi-hop network path introduces multiple wait limits:

```text
App ──(pool wait)──► Forward proxy ──(connect upstream)──► Ingress
  └───────── client read timeout ──────────────────────────► Vault response
```

| Limit | Where Applied | Symptom When Misconfigured |
| --- | --- | --- |
| Pool-acquire timeout | Client with a connection pool | Request times out waiting for a connection before hitting the network. |
| Connect timeout | Client opening a connection along transport/proxy route | Cannot open connection within time budget. |
| Proxy CONNECT/upstream timeout | Forward proxy | Proxy cannot open tunnel or returns a gateway error code. |
| Read/response timeout | HTTP client | Waiting too long for data from Vault or the network path. |
| Idle timeout | Proxy, ingress, LB, client pool | Keep-alive connection closed; error when reusing socket. |
| Overall deadline | Business layer if deadline control exists | Caps total time budget, including retries/backoff. |

`connectTimeout=3000` and `readTimeout=10000` **do not add up to a hard 13-second deadline**. DNS, pool wait, proxy setup, TLS, multiple reads, and retries can extend total duration beyond that.

On timeout, never assume a POST was not processed by Vault. Especially for PKI certificate issuance, dynamic secret generation, or write operations, uncontrolled retries can create unintended resources. Distinguish idempotent operations, bound retries/backoff, and monitor load on both proxies and Vault. For token/lease renewal, total wait time must be short enough not to miss the renewal window.

## 10. Hop-by-Hop Diagnostics

### 10.1. Verifying DNS and Paths from Where the Application Runs

The commands below illustrate how to observe behavior in a Linux/shell environment with standard tools; run them in an authorized environment **on the same network zone as the application**:

```bash
# Resolve the host the application actually uses
getent hosts vault.example.internal

# Test direct connection, enforcing TLS verification with a trusted CA
curl --verbose --noproxy '*' \
  --cacert vault-ca.pem \
  "https://vault.example.internal:8200/v1/sys/health"

# Test via an egress forward proxy
curl --verbose \
  --proxy "http://proxy.example.internal:3128" \
  --noproxy "" \
  --cacert vault-ca.pem \
  "https://vault.example.internal:8200/v1/sys/health"
```

`--noproxy '*'` forces a direct attempt in curl; `--noproxy ""` clears proxy exceptions for that illustrative call. These flags control **curl** only and do not change Spring Vault's HTTP client settings. `--cacert` is the CA curl uses; Java may be using a different truststore.

If proxies are blocked, direct paths are blocked, or the endpoint permits only one path, **run only the check permitted by your topology**. Do not treat a direct failure as a bug when the architecture mandates an egress proxy.

### 10.2. Checking TLS/SNI at the Entry Point

```bash
openssl s_client \
  -connect vault.example.internal:8200 \
  -servername vault.example.internal \
  -verify_hostname vault.example.internal \
  -CAfile vault-ca.pem \
  -verify_return_error
```

This tests a **direct connection** to the endpoint when the network permits; it does not pass through Java's configured explicit forward proxy. Where a proxy is mandatory, use a tool supporting proxy tunneling or test with the actual HTTP client itself.

When analyzing failures, inspect **the certificate of the endpoint actually terminating TLS**, SANs/CAs, SNI, target port, and any `Location` header if redirects occur.

### 10.3. Common Failure Classification

| Symptom | Likely Layer | Recommended Action |
| --- | --- | --- |
| `UnknownHostException` | Client-side DNS (when path requires client resolution) | Check DNS and host from Java runtime; distinguish whether client or proxy resolves target. |
| `Connection refused` or connect timeout | TCP/network policy/listener | Verify host, port, route, and which target the client connects to directly (proxy or Vault). |
| HTTP `407 Proxy Authentication Required` | Forward proxy | Configure proxy credentials on the transport; do not edit Vault policies. |
| HTTP `502/503/504` returned by gateway | Reverse proxy/egress proxy/backend | Check proxy logs, upstream reachability, health checks, and timeouts. |
| `PKIX path building failed` | Java TLS trust | Check CA/truststore of the Java HTTP client and chain on the real TLS endpoint. |
| Hostname/SAN mismatch | TLS hostname verification | Check URI host, SNI, and SANs on the server/ingress certificate. |
| HTTP `404` | Gateway path rewrite or Vault API/mount | Check `/v1`, mount path, KV version, and rewrite rules. |
| Redirect to unreachable host | HA, `api_addr`, proxy | Check `Location`, DNS, routing, and TLS for the advertised host. |
| HTTP `403` from Vault | AuthN/AuthZ | Check token, policy, namespace, and permissions per API path. |
| Fails only under high load | Pool, LB, timeouts, Vault latency | Measure pending/leased, p95/p99, per-hop timeouts, and retry rates. |

HTTP `503` can also come from Vault's own state (such as a sealed node) on health/API endpoints. Inspect **who generated the response**, the path, and the response body before assuming every `503` comes from a proxy.

Never log full `X-Vault-Token` values, proxy credentials, Vault AppRole secret IDs, JWTs, private keys, or sensitive KV/Transit/PKI payloads. When analyzing HTTP requests, logging **operation type**, hostname/route (without secrets), error code, latency, and root cause is sufficient for most investigations.

## 11. Integration Testing Matching the Real Topology

For Spring Vault, **tests must exercise the actual HTTP transport and authentication setup**, because a standalone `curl` command does not prove `VaultTemplate`, session managers, or Spring Cloud Vault bootstrap use the right proxy.

| Scenario | Expected Result |
| --- | --- |
| Direct from the actual Pod/VM | DNS, TCP, and TLS succeed when permitted by network; Vault returns expected health/API response. |
| Mandatory forward proxy | Java connects to proxy, proxy opens CONNECT tunnel, TLS verifies Vault/termination endpoint properly. |
| `NO_PROXY`/bypass route | Traffic to internal Vault goes direct when supported by Java config and required by architecture. |
| Proxy requiring authentication | Wrong/missing credentials produce a distinct proxy error; not confused with Vault `403`. |
| Reverse proxy adding a path prefix | `/v1/*` requests are forwarded accurately; neither `/v1` nor `/vault` is duplicated. |
| Ingress TLS termination or passthrough | CA/SAN matches the right endpoint; if using cert auth, Vault receives the required client identity. |
| HA failover/redirect | Application can reach redirect targets if issued; no redirect loops or TLS errors. |
| Proxy/LB closes idle connection | Connection pool recovers cleanly without infinite retries or missed token/lease renewals. |
| Vault 403/404/5xx | Separates policy/mount/backend errors from DNS, TCP, proxy, and TLS failures. |

When testing KV, Transit, or PKI, use only test data and authorized roles/keys. Retry tests for side-effecting APIs should reconcile created resources, especially if the client timed out while Vault may have succeeded.

## 12. Four Reasoning Scenarios

**Scenario A — Curl works through the proxy, Java times out:** the shell sets `HTTPS_PROXY`, but `SimpleClientHttpRequestFactory` in Spring Vault has no proxy configured and the JVM is not configured accordingly. Inspect the actual HTTP route and configure the proxy on the request factory or via a version-supported JVM/client mechanism; never replace the Vault URI with the proxy URL.

**Scenario B — Pod reads internal Vault yet always goes through the egress proxy:** the Vault Service has DNS `vault.vault.svc.cluster.local`, while Java has a global proxy configured. If the architecture expects direct traffic, verify bypass patterns **compatible with the Java HTTP client**, network policies, and DNS. Setting `NO_PROXY` in a shell does not prove Java applies it.

**Scenario C — Ingress returns 404 when reading KV v2:** the external URL is `https://gateway.example.com/vault`, and the gateway rewrite fails to strip `/vault`; Vault receives `/vault/v1/secret/data/...` instead of `/v1/secret/data/...`. Fix the routing contract and verify client base-path support rather than editing policies to fix a rewrite bug.

**Scenario D — Vault HA sends a redirect to an internal hostname after failover:** the initial call to `https://vault.example.com` succeeds, but a redirect points to `https://vault-node-2.internal:8200`, which the Java Pod cannot resolve or whose certificate fails matching. Check `api_addr`, LB policies, DNS, and certificates for the address the client actually sees.

### Key Takeaway

For Spring Vault to connect reliably, separate the **Vault endpoint** from any **forward proxy**, know **where TLS actually terminates**, and verify **DNS, TCP/port, network policies, `/v1` API paths, auth, and Vault policies** hop by hop. When deploying across Kubernetes, ingresses, or Vault HA, test redirects, proxy bypass rules, bootstrap clients, timeouts/pools, and all `VaultTemplate`, workload login, token/lease, KV, Transit, and PKI flows using **the exact transport the application runs**.
