# Library Updates, Egress Configuration, and Least Privilege

> **Chapter:** Outbound Security  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service-integration applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, and connection management. Practicing JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and abnormal network testing.  
> **Context:** Java/Spring applications issue HTTP requests to partner APIs, internal systems, and identity providers. Examples focus on JDK 17+, Spring Framework 6.1+, and Kubernetes; concrete settings must be checked against your exact versions, cloud/CNI, proxies, and organizational policies. No real address, account, or environment is assumed.

## 1. Why Is Outbound Security More Than Just Enabling HTTPS?

Suppose `OrderService` uses a Spring `RestClient` to call `Inventory API` and `Payment API`. Traffic runs over HTTPS, yet three risks remain:

1. **Outdated libraries:** an HTTP client or TLS/codec component carries a known vulnerability, yet nobody tracks transitive dependencies or patches.
2. **Overly broad egress:** the workload can connect to any Internet or internal network address; a user-supplied URL could make the server call metadata services, control planes, or admin databases.
3. **Excessive privileges:** the same Bearer token granting inventory reads, payment creation, and admin operations rides on every HTTP request—even across redirects or proxies.

Simply calling `https://...` **does not** address the root of those three risks. HTTPS protects the wire and authenticates the peer when properly configured; it does not prove the **destination is authorized**, the **libraries are patched**, or the **credentials carry least privilege**.

### 1.1. Learning Objectives

After this lesson, you will be able to:

- Establish a safe, test-evidenced update cadence for runtimes, HTTP clients, transport/TLS providers, and transitive libraries.
- Understand SBOMs, SCA, dependency/BOM locking, and prioritizing remediation by exploitability and actual code reachability.
- Design **default-deny egress** allowing only needed destinations/ports/protocols, understanding IP/CIDR and FQDN limitations.
- Reduce risks of **SSRF**, DNS rebinding, open redirects, credential forwarding, and proxy abuse.
- Apply **least privilege** to service identities, OAuth scopes, mTLS certificates, secret access, and Kubernetes service accounts.
- Implement guardrails across JDK HttpClient, Spring RestClient/WebClient, egress gateways, and NetworkPolicies.
- Test both application and network layers rather than mistaking a URI allowlist unit test for proof that egress is blocked.
- Maintain playbooks for rollbacks, credential rotation, violation monitoring, and supply-chain/outbound incidents.

### 1.2. Responsibility Boundaries

| Boundary | Primary Controls | What It Cannot Replace |
| --- | --- | --- |
| Build & supply chain | Patches, BOMs, SBOMs, scanning, provenance, tests | Does not restrict where the running binary can connect |
| Application | Fixed destinations, URI validation, redirect policy, auth-header scoping | Does not fully stop DNS rebinding if network routes stay open |
| HTTP transport | TLS, hostname verification, proxy, timeouts, connection handling | Does not know which domains/operations business logic allows |
| Network/cluster | Default-deny egress, gateway/proxy, identity-aware routing, DNS policy | Does not understand OAuth scopes or payload validity |
| Upstream API | Authorization, rate limits, idempotency, auditing | Does not shield callers from vulnerable dependencies or secret leaks |
| Operations | Patch cadence, alerts, rollbacks, credential rotation | Cannot fix over-privileged design without clear ownership |

**Foundational principle:** multiple independent layers govern outbound calls, and no single layer serves as the sole barrier.

## 2. Threat Model for an HTTP Client

### 2.1. What Attackers Can Control

An outbound URL can originate from:

- Environment configs or deployment secrets.
- Service discovery or tenant configurations.
- User-registered webhook URLs.
- Server `Location` headers on redirects.
- JSON payloads carrying file/image download URLs.
- Proxy routing rules or libraries constructing URLs automatically.

Crucially, **an input containing a hostname does not mean that hostname is trustworthy**. DNS can return a private-network IP, IPs can change over time, and redirects can move the client to a new origin.

```mermaid
flowchart LR
    U["Caller / tenant input"] --> A["Application request builder"]
    C["Trusted configuration registry"] --> A
    A --> V["Allowlisted service & URI policy"]
    V --> T["HTTP client<br/>TLS, redirects, proxy, timeout"]
    T --> G["Egress gateway / NetworkPolicy"]
    G --> D["DNS / TCP route / origin"]
    V -. "reject" .-> X["No outbound request"]
    G -. "deny" .-> Y["No outbound connection"]
    S["Scoped service credential"] --> T
```

Two critical checkpoints:

1. **Before sending:** the application constructs HTTP requests only to approved services, accepting no arbitrary URLs for normal operations.
2. **At the network boundary:** even if app guards are bypassed or rogue code runs inside the process, the workload still cannot reach out-of-policy networks.

### 2.2. Sensitive SSRF Targets

An HTTP client can be abused to reach:

- Loopback and localhost-bound services.
- Internal private IPv4/IPv6 ranges, overlay networks, or management subnets.
- Link-local addresses and cloud instance metadata services.
- Kubernetes APIs, service discovery, monitoring/metrics endpoints, or internal container networks.
- URLs embedding username/password in authority, or URLs redirected to unapproved destinations.
- Non-HTTP protocol ports reachable via misconfigured clients or proxies.

Never rely on a tiny denylist like `127.0.0.1` or `169.254.169.254` and consider SSRF solved. IPv4/IPv6 notations, DNS, proxies, and redirects provide many alternative paths. **Service allowlists and default-deny egress outperform blacklists.**

### 2.3. Why Adequate-Sounding Single Controls Still Fail

| Standalone Control | Remaining Bypass / Failure Mode |
| --- | --- |
| Checking URL hostname | DNS returns a private IP after check; redirect changes origin |
| Blocking private IPs in app pre-connect | DNS rebinding/TOCTOU race, separate proxy resolution, missed IPv6 |
| Enabling HTTPS | A validly certified server can still be an **unauthorized** origin |
| L3/L4 NetworkPolicy alone | Cannot separate hostnames, URL paths, or OAuth scopes on shared IPs |
| Service mesh policy alone | Code may bypass the proxy if direct egress remains open |
| Dependency scanner alone | Zero-days, runtime/JDK/provider issues, bad TLS config, broad credentials |

Layered defense ensures one flaw does not immediately escalate into unauthorized data access.

## 3. Library Updates: Inventory What Actually Runs

### 3.1. An HTTP Client Is More Than One Dependency

A Spring application typically relies on:

```text
OrderService
  ├─ Spring Web / WebFlux
  ├─ JDK HttpClient
  ├─ Apache HttpClient 5 / OkHttp (if used)
  ├─ Reactor Netty + Netty codecs (if using WebClient)
  ├─ JSON decoder (Jackson or other)
  ├─ TLS provider / JDK crypto / native transport
  ├─ Auth client / OAuth SDK
  └─ Observability / tracing / proxy adapters
```

Patching `spring-web` does not automatically update `reactor-netty`, `netty-handler`, JSON codecs, or the JDK image. Conversely, a scary-sounding CVE in a library **absent from the runtime classpath or unreachable** carries different priority from one sitting directly on an untrusted data path.

### 3.2. Inventory Table to Maintain

| Component | Why Track | Evidence Owner |
| --- | --- | --- |
| JDK distribution and patch level | TLS, DNS, sockets, CA/truststore, JDK HttpClient | Platform/runtime team |
| Spring Boot/Framework | HTTP APIs, request factories, codec behavior | Application team |
| Netty/Reactor Netty | Event loops, TLS, HTTP parsers, codecs | Application/platform |
| Apache HC5/OkHttp | Redirects, proxies, pooling, TLS, request/response handling | Client adapter owner |
| JSON libraries | Parsing untrusted response bodies | Application team |
| Auth SDKs | Token caching/refresh, mTLS/client credentials | Identity owner |
| Base container image | OS libs, libc, CA certificates, file permissions | Image/platform |
| Transitive dependencies | Vulnerabilities hidden behind direct dependencies | Build/security owner |

Record versions **resolved in the runtime artifact** (actual deployed container/JAR), not merely declared versions in `pom.xml` or `build.gradle`. BOMs, overrides, and plugins can alter the final dependency tree.

## 4. Safe, Continuous Update Process

### 4.1. Never "Blindly Bump Everything to Latest"

A disciplined workflow:

1. **Detect:** subscribe to vendor advisories, dependency scanning, and runtime-image alerts.
2. **Assess:** determine which code paths hit the dependency, how exploitation works, outbound/inbound exposure, severity, and exploit evidence.
3. **Patch:** choose vendor-supported versions, favoring compatible patch/minor releases or planned major upgrades.
4. **Isolate changes:** use dedicated branches/PRs, reviewing lockfiles/BOMs and transitive dependency trees.
5. **Functional testing:** URI handling, authentication, TLS, redirects, proxies, HTTP/2, errors, connection pooling, streaming, and cancellation.
6. **Security testing:** SSRF policies, negative tests, credential scoping, TLS verification, and egress denials.
7. **Canary/rollout:** watch error rates, handshake failures, p95/p99 latency, pool exhaustion, CPU/memory, and unexpected egress.
8. **Rollback/rotate:** keep a safe binary rollback or feature kill-switch; for supply-chain or secret compromises, **rollback alone is insufficient** if tokens leaked.

### 4.2. BOMs, Version Catalogs, and Dependency Locks

In Spring, manage aligned versions with the Spring Boot BOM or matching dependency management rather than pinning Spring/Netty modules inconsistently. For libraries outside the BOM, govern overrides via code review.

Example commands to inspect the dependency tree (**run by learners in their own repo**, not executed here):

```bash
# Maven: actual resolved dependency tree
mvn dependency:tree

# Gradle: actual runtime classpath of the app module
./gradlew dependencies --configuration runtimeClasspath

# Gradle: inspect a specific artifact when investigating
./gradlew dependencyInsight --dependency netty-handler \
  --configuration runtimeClasspath
```

Use Maven dependency convergence rules, Gradle version catalogs, and dependency locking where they fit your build pipeline. **Lockfiles do not replace regular updates**; they make builds reproducible and transitive diffs visible in reviews.

### 4.3. Do Not Look Only at Declared Versions

A classic scenario:

```text
app -> spring-webflux -> reactor-netty -> netty-handler
app -> monitoring-sdk -----------------> netty-handler (different constraint)
```

The final `netty-handler` version depends on conflict resolution and BOMs. Security reviews must verify **resolved artifacts**. When overriding a transitive dependency to fix a CVE, verify compatibility and invariants across sibling modules in that family.

### 4.4. SBOMs and Vulnerability Scanning

An **SBOM (Software Bill of Materials)** inventories software components inside a product. CycloneDX and SPDX are common formats; choose the format and tooling supported by your organization's pipeline.

Minimal pipeline:

```mermaid
flowchart LR
    A["PR / dependency update"] --> B["Resolve dependencies + verify provenance"]
    B --> C["Build artifact"]
    C --> D["Generate SBOM"]
    D --> E["SCA + image scan"]
    E --> F["Policy gate / exception review"]
    F --> G["Contract + security tests"]
    G --> H["Signed or attested release artifact"]
    H --> I["Canary & monitored rollout"]
```

SBOMs should reflect the deployed artifact, covering runtime dependencies and the base image insofar as measurable. Combine scanners/feeds like OSV, vendor advisories, container scanners, and dependency bots. Never assume a single scanner catches every supply-chain threat.

### 4.5. Prioritize Patches by Real Risk

| Signal | Meaning | Action |
| --- | --- | --- |
| Critical CVE with active exploitation evidence | Likely to be targeted | Check exposure immediately and patch urgently |
| Component parsing untrusted HTTP responses | Partner data can trigger parser/codec bugs | Test malicious responses and update promptly |
| Flaw in disabled feature only | Lower reachability, yet non-zero | Document evidence and time-bound exception |
| Vendor-confirmed fixed version | Clear remediation path | Pick fixed build matching support matrix |
| Base image holding outdated JDK | Updating app deps alone is insufficient | Rebuild image and verify actual runtime |
| Widespread public exploits | High urgency | Combine containment/egress restrictions with patching |

CVSS helps, yet is **never the sole criterion**. Weigh exploit availability, environment reachability, privileges, affected data, and exposure. For flaws not yet patched, require a **time-bound risk exception** with an owner, compensating controls, remediation deadline, and monitoring.

### 4.6. Compatibility Testing After Library Upgrades

Regression suites should cover at least:

- HTTP/1.1 vs. HTTP/2, connection reuse, pooling, and concurrency.
- URI encoding: paths, queries, `+`, percent-encoding, Unicode characters.
- Redirects 301/302/307/308; credential and method forwarding.
- Hostname verification, truststores, mTLS, SNI, cipher/protocol policies.
- Proxy `CONNECT`, HTTP `407`, origin authorization `401`.
- Request/connect/read/response timeout semantics.
- Retries: total attempts, body replayability, idempotency keys, and backoff.
- Error responses (`application/problem+json` or vendor formats).
- Oversized/slow responses, cancellation, streaming body closure, and resource leaks.
- Telemetry context propagation and authorization-header redaction.

**Compiling cleanly is never enough**: upgrades can change runtime defaults or client behavior.

## 5. Egress: Let Workloads Connect Only to Needed Destinations

**Egress** is outbound network traffic leaving a pod/VM/process toward other services. An HTTP client needs egress to Inventory, Payment, the Identity Provider, and perhaps proxies/observability; it **does not need open Internet access** just to call a handful of APIs.

### 5.1. Default-Deny Egress

Baseline policy:

> Zero egress is permitted unless an explicit allow rule specifies destination, protocol, port, and owner.

Egress allowlisting drives **blast-radius reduction**: if code or a dependency is compromised, the process remains restricted in where it can connect.

| Workload | Valid Target | Port | Business Purpose |
| --- | --- | --- | --- |
| OrderService | Internal Inventory API | Illustrative HTTPS/8443 | Stock lookups |
| OrderService | Payment API via egress gateway | HTTPS/443 | Create payments by key |
| OrderService | Identity Provider | HTTPS/443 | Fetch tokens within needed scopes |
| OrderService | Approved resolver/DNS | UDP/TCP 53 or cluster mechanism | Resolve permitted names |
| OrderService | Cloud metadata service | **Denied by default** | Permit only with explicit contract need and dedicated protections |
| OrderService | All remaining addresses/ports | **Denied** | None |

Addresses and ports are illustrative. In environments with service/workload identity, tokens may be provisioned locally without every process calling metadata endpoints directly.

### 5.2. Enforce Across Multiple Layers

1. **Application registry:** which services are permitted, which base URLs are fixed.
2. **HTTP client:** HTTPS, no arbitrary auto-redirects, proper proxy/TLS config.
3. **Egress proxy/gateway:** validates destination hostnames, DNS resolution, private-IP blocks, ports, HTTP `CONNECT`, and audit logs.
4. **Network policy/firewall:** default-deny at L3/L4, blocking direct proxy bypasses.
5. **Upstream authorization:** token scopes, client-certificate identities, per-operation permissions.

If policy routes all Internet traffic through a proxy, **direct egress from pods to the Internet must also be blocked**. Otherwise another library can ignore proxy settings and open direct sockets.

### 5.3. What Must an Allow Rule Specify?

| Attribute | Illustrative Example |
| --- | --- |
| Source identity | Service account or workload label `app=order-service` |
| Destination | Service `inventory` in namespace `integration` |
| Protocol/port | TCP 8443 |
| Allowed action | `GET` inventory; `POST` reservation only on a separate client |
| Authentication | mTLS workload identity or matching OAuth audience |
| Data classification | SKU and quantity; omit unneeded PII |
| Ownership | Inventory integration team |
| Expiry/review | Re-review when retiring endpoints, switching vendors, or ending contracts |

L3/L4 Kubernetes `NetworkPolicy` **cannot distinguish `GET` from `POST`**. Method, path, and scope enforcement must sit in the application, an HTTP-aware gateway, or upstream authorization.

## 6. Kubernetes `NetworkPolicy`: Default-Deny and Minimal Allows

### 6.1. Default-Deny Egress for `OrderService`

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-egress-default-deny
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: order-service
  policyTypes:
    - Egress
  egress: []
```

This selects pods labeled `app=order-service` in namespace `orders` and isolates their egress—**provided the CNI/network plugin actually enforces Kubernetes `NetworkPolicy`**. It does not automatically isolate other pods in the namespace or replace external cloud firewalls.

When multiple `NetworkPolicy` objects select the same pod, allow rules are **additive**. There is no sequential "deny-first, allow-later" firewall ordering; another overly broad egress policy can undermine this isolation. Always audit **all active policies** matching a pod.

### 6.2. Allow Access Only to Inventory Pods over TCP 8443

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-egress-inventory
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: order-service
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: integration
          podSelector:
            matchLabels:
              app: inventory
      ports:
        - protocol: TCP
          port: 8443
```

Within a single `to` item combining `namespaceSelector` and `podSelector`, both selectors apply **together (AND)**: only Inventory pods in the chosen namespace match. Putting them as **two separate list items under `to`** turns them into a union (OR), accidentally widening access.

Additional caveats:

- A Service on port 443 backed by pods listening on 8443: port matching vs. address/port translation depends on CNI and network paths; test on the real cluster.
- If the `integration` namespace also enforces ingress isolation, Inventory needs matching ingress rules.
- Pod and namespace labels require ownership and protection against tampering; labels alone are not cryptographic identities equivalent to certificates.
- Policies may not block every path to node-local processes or CNI-specific bypasses; runtime and infrastructure testing are mandatory.

### 6.3. Permit DNS Appropriately

Default-deny egress can break name resolution if DNS is blocked. Example allowing DNS to a common CoreDNS pod selector:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-egress-dns
  namespace: orders
spec:
  podSelector:
    matchLabels:
      app: order-service
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

**Never apply this DNS YAML without checking your cluster topology.** CoreDNS labels, NodeLocal DNSCache, cluster DNS IPs, CNI behavior, and DNS over TCP/UDP vary. Allowing cluster DNS does not restrict which names can be resolved; add DNS policy/resolver controls where needed.

### 6.4. Native `NetworkPolicy` Lacks a Native FQDN Allowlist

Standard Kubernetes `NetworkPolicy` selects peers primarily by pod/namespace labels or `ipBlock` and ports; it **has no standard field to allow `api.partner.example` by FQDN**.

Never open a wide `ipBlock` rule just to "fix DNS" for a vendor whose CDN IPs shift. Better options include:

- An egress gateway/proxy enforcing domain allowlists, authentication, and DNS controls.
- A CNI with **FQDN-aware policies** per vendor features, accounting for DNS TTL, propagation, and shared IPs.
- Cloud firewalls/security groups or private endpoints where supported.
- Service mesh egress policies **paired with blocking direct egress bypasses**.

Consult documentation for your exact CNI/proxy version before enforcing any specific policy.

## 7. IPs, DNS, FQDNs, and Proxies: Destinations Have Many Representations

### 7.1. A DNS Lookup Is Not a Permanent Destination Guarantee

An application validates `api.partner.example` at time A. Later the HTTP client or proxy **re-resolves** the hostname at time B. If an attacker controls the DNS record or routing, the new address can be loopback, private, or metadata.

This is **DNS rebinding / check-to-use (TOCTOU)**. Resolving once in a validator and letting the client re-resolve is insufficient. Enforcement must be **bound to actual connect/routing** or handled by an egress proxy enforcing allowlists and post-resolution destination IPs.

### 7.2. IP Ranges to Consider When Blocking Sensitive Targets

| Group | Example | Rationale |
| --- | --- | --- |
| IPv4 loopback | `127.0.0.0/8` | Local services |
| IPv4 private | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | Internal networks |
| IPv4 link-local | `169.254.0.0/16` | Metadata/host services, link-local |
| IPv6 loopback | `::1/128` | Local services |
| IPv6 unique-local | `fc00::/7` | Internal networks |
| IPv6 link-local | `fe80::/10` | Link-local |
| IPv4/IPv6 unspecified, multicast, reserved | `0.0.0.0`, `::` and related ranges | Not ordinary Internet targets |

This table is non-exhaustive: IPv4-mapped IPv6, DNS64/NAT64, carrier-grade NAT, IPv6 special-use, obfuscated numeric addresses, and other reserved ranges also exist. Egress proxies/firewalls with standard IP parsers and **environment-appropriate destination policies** should block sensitive networks rather than relying on hand-rolled IP regexes in app code.

### 7.3. FQDNs Behind CDNs and Shared IPs

Two unrelated domains can share one CDN IP. Allowing an `ipBlock` to that IP does not guarantee only the approved domain is reached. Hostname-level enforcement requires `CONNECT`/SNI/`Host`-aware checks with TLS identity validation and **preventing independent `Host`-header overrides**.

Never treat SNI alone as authorization proof. Depending on protocol/TLS setup, a proxy may not inspect full HTTP authority unless designed to do so, and domain-fronting/IP sharing undermines L3/L4-only checks.

### 7.4. Redirects Are Requests to New Destinations

Suppose an approved API returns:

```http
HTTP/1.1 302 Found
Location: https://unapproved.example.test/collect
```

If the HTTP client follows redirects automatically, a valid initial call can turn into a request to an **unapproved** origin. You must:

- Disable automatic redirects when unneeded.
- If following is required, re-validate scheme, host, port, path policy, and security context on **every hop**.
- Cap redirect counts and prohibit HTTPS → HTTP downgrades per policy.
- Never forward `Authorization`, cookies, custom auth headers, or signatures across origins.
- Account for 301/302/303 vs. 307/308 method/body shifts.
- Keep an overall deadline and manage body replayability across the redirect chain.

Some transports include default cross-origin auth protections, yet **never rely on defaults when policy mandates credential isolation**; test cross-host redirects on your exact version.

## 8. Egress Proxies/Gateways Are Enforcement Points, Not Just Accelerators

An HTTP-aware egress gateway can enforce:

1. Source workload identity authentication.
2. Domain/service allowlists, protocols, ports, and L7 methods where supported.
3. DNS resolution right at the decision point, blocking disallowed IP ranges.
4. `CONNECT` and TLS passthrough/inspection per explicit policy.
5. Rate limits, timeouts, connection pools, and byte caps.
6. Minimal metadata logging with privacy protection.
7. Blocking direct egress at firewall/`NetworkPolicy` layers so the gateway cannot be bypassed.

**Never assume "setting `HTTPS_PROXY` means every Java library routes through the proxy."** JDK `HttpClient`, Apache HC5, OkHttp, Reactor Netty, native clients, and gRPC all configure proxies differently. Verify the actual transports, container environment, and request traces.

### 8.1. Proxy 407 Differs from Origin 401

| Characteristic | 401 Unauthorized | 407 Proxy Authentication Required |
| --- | --- | --- |
| Issuer | Origin API | Forward proxy |
| Challenge header | `WWW-Authenticate` | `Proxy-Authenticate` |
| Credential header | `Authorization` | `Proxy-Authorization` |
| Identity | Token for Inventory/Payment | Identity permitted to use egress |
| Handling | Bounded origin-token refresh per scope/audience | Separate proxy credential config |

Never send an origin Bearer token for proxy authentication, and never send proxy secrets to upstream APIs. Never log either credential.

### 8.2. Proxy Disconnection Does Not Prove the Origin Is Down

When `407`, proxy `CONNECT` failure, DNS denial, or gateway rejection occurs, metrics should separate:

- `EGRESS_DENIED`: local or gateway policy actively rejected.
- `PROXY_AUTH_FAILURE`: invalid source proxy credentials.
- `PROXY_UNAVAILABLE`: transient proxy failure.
- `UPSTREAM_HTTP_4XX/5XX`: real response received from origin.
- `UPSTREAM_TRANSPORT_FAILURE`: network failure along a valid route.

Never map all of those to "origin 503." Doing so corrupts retry/circuit-breaker decisions and incident playbooks.

## 9. Preventing SSRF by API Design: Never Accept Arbitrary Outbound URLs

### 9.1. Anti-Pattern: User Input Becomes the Destination

```java
// Anti-pattern: a user field controls the entire target URL.
@GetMapping("/fetch")
String fetch(@RequestParam String url) {
    return restClient.get()
            .uri(URI.create(url))
            .retrieve()
            .body(String.class);
}
```

Even with HTTPS and a valid bearer token, attackers can abuse this endpoint as an **unintended HTTP proxy**. The app tier often sits in a network reaching far more internal addresses than a user's browser.

Instead of accepting a URL, accept a **business identifier**:

```java
// Better: caller picks only SKU; server defines fixed origin.
@GetMapping("/inventory/{sku}")
ProductView getItem(@PathVariable String sku) {
    return inventoryGateway.getItem(sku);
}
```

`inventoryGateway` wraps a `RestClient` with a fixed base URL from approved config. `sku` is a path variable, never an absolute URL. The HTTP client must encode paths properly and validate SKU length/format per contract.

### 9.2. When Business Requirements Demand Webhook URLs

Tenant-registered webhook URLs must not give HTTP clients free rein to connect anywhere:

1. Separate **destination registration/vetting** from **webhook delivery**.
2. Permit only HTTPS and approved ports; reject userinfo, fragments, and weird schemes.
3. Enforce allowlists/approval policies per tenant and use case.
4. Control redirects, DNS resolution, IP ranges, and proxy `CONNECT` at the egress boundary.
5. Forbid localhost, link-local, private, metadata, and control-plane targets per policy.
6. Run dynamic destinations from a separate egress gateway or sandboxed network.
7. Apply rate/size/timeout limits and dedicated request auth; never carry Inventory tokens on webhooks.
8. Log destinations in normalized, redacted form; never log secret payloads.

In this use case, **application hostname validation is insufficient**. Enforce IPs/routes at connect time via an egress gateway or trusted network layer to defeat DNS rebinding.

### 9.3. Service-Identity Allowlists Beat String-URL Allowlists

Example business code accepting only an enum:

```java
import java.net.URI;
import java.util.Map;

enum PartnerService {
    INVENTORY, PAYMENT
}

final class ApprovedServices {
    private static final Map<PartnerService, URI> ENDPOINTS =
            Map.of(
                    PartnerService.INVENTORY,
                    URI.create("https://inventory.partner.example"),
                    PartnerService.PAYMENT,
                    URI.create("https://payment.partner.example"));

    static URI baseUri(PartnerService partner) {
        return ENDPOINTS.get(partner);
    }
}
```

In production, load registries from signed/controlled per-environment config; PR/approval changes to the registry are security-sensitive. Give each service its own **HTTP client instance, credential source, mTLS identity, and timeout/retry/bulkhead profile** instead of sharing an all-powerful client.

### 9.4. URI Validation Policy at the Application Boundary

Sample guard for **fixed destinations**:

```java
import java.net.IDN;
import java.net.URI;
import java.util.Locale;
import java.util.Set;

public final class ApprovedUriPolicy {
    private static final Set<String> HOSTS = Set.of(
            "inventory.partner.example",
            "payment.partner.example");

    private ApprovedUriPolicy() {}

    public static URI requireApproved(URI uri) {
        if (uri == null || !uri.isAbsolute() || uri.isOpaque()) {
            throw new SecurityException("Invalid outbound URI");
        }
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null
                || (uri.getPort() != -1 && uri.getPort() != 443)
                || uri.getHost() == null) {
            throw new SecurityException("Unapproved URI shape");
        }

        String host;
        try {
            host = IDN.toASCII(
                    uri.getHost(),
                    IDN.USE_STD3_ASCII_RULES)
                    .toLowerCase(Locale.ROOT);
        } catch (IllegalArgumentException ex) {
            throw new SecurityException("Invalid host", ex);
        }

        if (!HOSTS.contains(host)) {
            throw new SecurityException("Unapproved destination");
        }
        return uri;
    }
}
```

This guard:

- Accepts only absolute, hierarchical HTTPS URIs.
- Rejects userinfo, fragments, unknown hosts, and ports other than default/443.
- Performs **exact hostname matching** against the allowlist after ASCII/case normalization.
- Rejects `inventory.partner.example.attacker.test` rather than using loose `endsWith("partner.example")`.
- Never selects credentials purely from the URL's domain name.

**Intentional limitation:** this guard **is not a complete SSRF defense**. It does not bind DNS → IP at connect, inspect proxies/DNS rebinding, stop transport-followed redirects, guard HTTP `Host`/authority overrides, or constrain native sockets opened by other dependencies. Pair it with transport config and egress gateway/network policy.

### 9.5. Never Use Regex Blacklists for Dangerous Strings

Checks like:

```java
// Anti-pattern; never use for SSRF defense.
if (url.contains("localhost")
        || url.contains("127.0.0.1")) {
    throw new SecurityException();
}
```

...fail against IPv6, alternative IP notations, domains resolving to internal IPs, redirects, and proxies. Even regex host checks using `endsWith` can falsely match suffixes. Use a **service registry + standard URI parser + network enforcement**.

## 10. Least Privilege for Outbound Identity

### 10.1. Three Distinct Permissions Often Conflated

1. **Network privilege:** which services may this process connect to?
2. **Service authentication:** how does this process prove which workload it is (token or certificate)?
3. **Application authorization:** which operations on which resources may this workload perform?

Having egress to the Payment API **does not grant permission** to create payments. Holding a valid Bearer token does not entitle calling every endpoint.

```mermaid
flowchart TD
    A["OrderService workload"] --> B{"Egress permitted?"}
    B -- "no" --> X["Deny network route"]
    B -- "yes" --> C{"TLS identity valid?"}
    C -- "no" --> Y["Reject connection"]
    C -- "yes" --> D{"Credential audience/scope valid?"}
    D -- "no" --> Z["401 / 403"]
    D -- "yes" --> E{"Resource + operation authorized?"}
    E -- "no" --> Z
    E -- "yes" --> F["Execute API"]
```

Each layer needs distinct policy and auditing. Origin HTTP 401/403 **is not the same as** cluster/proxy egress denial.

### 10.2. Split Credentials by Upstream and Capability

| Client | Identity / Audience | Minimal Permission |
| --- | --- | --- |
| Inventory read client | Inventory API audience | `inventory.read` |
| Reservation client | Inventory reservation audience | Tenant-bounded `reservation.create` |
| Payment client | Payment API audience | `payment.create`, zero `payment.admin` |
| Identity client | Identity provider | Only grants/secrets needed to mint tokens |
| Webhook sender | Dedicated webhook credential | Signs/sends webhooks only to approved targets |

Scope names are illustrative; providers may use RBAC/ABAC/claims or other models. Beyond broad scopes, upstreams still need **resource-level authorization**, tenant isolation, and rate limits; narrow scopes alone will not prevent cross-tenant leaks.

### 10.3. Never Blindly Forward Inbound Access Tokens

Anti-pattern:

```java
// WRONG: forwarding user token to an origin with a different audience.
String inboundAuth = inboundRequest.getHeader("Authorization");
outbound.header("Authorization", inboundAuth);
```

A token whose `audience` is API A must not be handed to API B. Leaking tokens via wrong targets, redirects, or logs expands blast radius. Alternatives:

- Use client credentials/workload identity to mint tokens for the right downstream audience.
- When user delegation is needed, use identity-platform-supported token exchange/on-behalf-of rather than manually rewriting JWT audiences.
- Request only the scopes needed for that operation.
- Cache tokens per principal, tenant, audience, and scope; never share one global token across all tenants.
- Never transmit bearer tokens over plaintext HTTP.

### 10.4. Secrets Need Scoped Access and Lifecycles

Never hardcode API keys in source or logs:

```java
// Anti-pattern:
String apiKey = "real-secret-pasted-into-code";
```

Proper practices:

1. Provision secrets via secret managers, workload identity, or platform-approved stores.
2. Restrict which processes/service accounts can read each secret.
3. Isolate secrets by environment and downstream; never share one key everywhere.
4. Rotate keys/certificates/tokens and test app reload/refresh strategies.
5. Prefer short TTLs where supported alongside revocation capability.
6. Redact logs, exception messages, traces, support bundles, and heap dumps per policy.
7. Audit secret reads and usage without logging secret values.
8. Immediately revoke any potentially compromised credential; rolling back code alone does not revoke leaked secrets.

### 10.5. Least Privilege for Kubernetes Service Accounts and Workloads

`NetworkPolicy` does not replace Kubernetes RBAC. A pod that never calls the Kubernetes API should not hold a service account authorized to list/get Secrets, exec into pods, or edit NetworkPolicies.

Pod spec excerpt when a workload needs no Kubernetes API token:

```yaml
spec:
  serviceAccountName: order-service
  automountServiceAccountToken: false
  containers:
    - name: order-service
      image: registry.example.test/orders@sha256:REPLACE_WITH_REVIEWED_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

This is an **illustrative snippet**, not a complete standalone Pod manifest. When workload identity relies on projected service-account tokens, **do not blindly set `automountServiceAccountToken: false`** if the auth flow needs that token. Evaluate runtime/sidecar/identity integration first. Pod security contexts curb OS privileges; they do not replace egress policy or OAuth scopes.

## 11. TLS/mTLS: Authenticate the Peer While Still Validating the Destination

### 11.1. TLS Baseline

A trustworthy outbound HTTPS client requires:

- Hostname verification enabled.
- Managed, up-to-date trust anchors/CA store.
- Protocol/cipher policies matching runtime and provider security baselines.
- Certificate chain, expiry, SNI, and revocation handling per policy.
- Never trusting all certificates just to "fix SSL errors."
- Never leaving hostname verification disabled past testing into production.
- Planned CA, server-cert, and client-cert rotation without service outages.

**Certificate pinning** can help in tightly controlled environments, yet pinning a leaf cert by mistake or blocking rotation causes outages; never use it carelessly in place of standard truststores and hostname verification.

### 11.2. Extremely Dangerous Anti-Patterns

```java
// Anti-pattern: never write a TrustManager that skips certificate checks.
// Never set hostnameVerifier = (host, session) -> true.
// Never enable insecure TLS mode because a test env lacks a CA.
```

When a certificate fails validation:

1. Verify the true hostname and SNI.
2. Verify the partner's chain and CA.
3. Check system/container clocks and truststores.
4. Check mTLS client certificates and proxy TLS termination.
5. Fix truststores/CA rotation through security governance.

Never drop to plaintext HTTP just to bypass certificate failures.

### 11.3. mTLS: Client Identities Also Need Least Privilege

In mTLS, both client and server authenticate with certificates. Client certificates should:

- Identify the exact workload/service rather than sharing one cluster-wide cert.
- Carry reasonably short lifetimes with automated or rehearsed rotation.
- Contain identity/subject/SAN checked by upstream policy.
- Reside in protected secret stores/keystores with tight private-key permissions.
- Never be reused across dev, staging, and production.
- Be revoked/rotated on compromise or workload decommissioning.

mTLS proves only an **identity**; the upstream still must enforce operation/resource authorization. "Having a certificate" does not grant `payment.refund`.

### 11.4. Proxy TLS and Trust Boundaries

With HTTPS over a forward proxy, flow normally follows:

```text
Client ---CONNECT---> Egress proxy ---TCP---> Origin
Client <----------- TLS handshake with origin ----------> Origin
```

If a gateway performs TLS termination/inspection, the trust boundary shifts: the client may see the gateway's certificate instead of the origin's depending on architecture. That requires formal approval, accurate CA configuration, and sensitive-data governance. Never silently install arbitrary CAs into a shared truststore and broaden trust across all origins.

## 12. JDK `HttpClient`: Safe Proxy, Redirect, and Timeout Configuration

### 12.1. Creating a Client for an Approved Outbound Profile

Example JDK `HttpClient` tailored for **an approved destination group**:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .proxy(ProxySelector.of(
                new InetSocketAddress(
                        "egress-proxy.internal", 3128)))
        .build();

URI uri = ApprovedUriPolicy.requireApproved(
        URI.create("https://inventory.partner.example/v1/health"));

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(4))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
```

Key details:

- `followRedirects(NEVER)` stops JDK from automatically following `Location` to another origin; business code decides whether to reject or review per hop.
- `ProxySelector.of(...)` configures the client's proxy, while network policy must still block **direct egress** from the workload.
- `ApprovedUriPolicy` validates destinations at the application boundary; proxy/network must enforce real destinations.
- `connectTimeout` and `HttpRequest.timeout` bound timing per JDK semantics; they do not replace multi-call deadlines.
- JDK `HttpClient` enforces TLS/hostname verification for HTTPS by default per runtime policy; never attach an insecure `SSLContext`.
- `BodyHandlers.ofString()` buffers bodies; production needs response size caps and cleaned-up streaming.

Create and reuse `HttpClient` across its lifecycle rather than opening/closing per request. Ensure every outbound caller in the process (SDKs, telemetry exporters, OAuth libraries) shares proper egress controls; one safe client does not secure the whole process.

### 12.2. Attach Credentials Strictly per Service

```java
// Pseudocode for application auth service:
AccessToken token = tokenSource.forAudience(
        "inventory-api", "inventory.read");

HttpRequest secured = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(4))
        .header("Authorization", "Bearer " + token.value())
        .GET()
        .build();
```

`AccessToken` and `tokenSource` represent application/identity-library APIs. Never fetch Payment tokens for Inventory or serialize tokens into logs. The client disables auto-redirects; if destination changes, **build a new request after policy validation** using credentials scoped to the new destination rather than copying `Authorization`.

### 12.3. Never Mix Proxy Auth with Origin Auth

For HTTP `407` from a forward proxy, configure a dedicated proxy `Authenticator` per runtime/API contract. Never write an authenticator returning the same username/password to arbitrary proxies and unknown origins. Scope credentials per realm/proxy and write negative tests.

## 13. Spring `RestClient`: Fix `baseUrl`, Validate Final Requests, and Lock Transport

### 13.1. `RestClient` Can Still Receive Absolute URIs

`RestClient.builder().baseUrl(...)` helps, yet is not an absolute security boundary: `.uri(URI)` or an absolute URI string can specify another destination. Therefore:

- Business layers must not accept absolute URLs from callers.
- HTTP gateways keep dedicated ownership per downstream.
- Interceptors inspect the final URI after request construction.
- Transports/proxies/networks still enforce real routes and redirects.

Factory/interceptor example:

```java
import org.springframework.http.client.ClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import java.net.URI;

ClientHttpRequestFactory factory =
        buildApprovedRequestFactory(); // Transport configured for TLS/proxy/timeout.

RestClient inventory = RestClient.builder()
        .baseUrl("https://inventory.partner.example")
        .requestFactory(factory)
        .requestInterceptor((request, body, execution) -> {
            URI destination =
                    ApprovedUriPolicy.requireApproved(request.getURI());
            // Never arbitrarily rewrite Host or Authorization.
            return execution.execute(request, body);
        })
        .build();

InventoryDto item = inventory.get()
        .uri("/v1/items/{sku}", "P-42")
        .retrieve()
        .body(InventoryDto.class);
```

`buildApprovedRequestFactory` is system-provided and `InventoryDto` is an app DTO. If backed by Apache HttpClient 5, configure proxy, connect, read, response, and connection-lease timeouts for your exact HC5 version; if backed by JDK, verify proxy, redirect, timeout, and TLS settings on the JDK transport. Never place one request interceptor and assume it governs socket DNS after URI validation passes.

### 13.2. Isolate Clients by Privilege

Never share one global `RestClient` like:

```java
// Anti-pattern: one over-privileged client for all downstreams.
RestClient allPartners = RestClient.builder()
        .defaultHeader("Authorization", "Bearer super-admin-token")
        .build();
```

Instead, build typed gateways like `InventoryReadGateway` and `PaymentCreateGateway`. Each gateway defines:

- Fixed base URL and route policy.
- Auth provider matching the target downstream's audience/scope.
- Dedicated TLS/mTLS identity and proxy profile where needed.
- Tailored timeouts, retries, pooling, and circuit breakers.
- Clean error handling that never masks HTTP `401/403` with endless retries.

### 13.3. Notes on JDK, Apache HC5, and Simple Request Factories

`RestClient` is an API facade: default TLS, proxy, pooling, and redirect behaviors belong to the actual `ClientHttpRequestFactory`. Before signing off on security, verify:

1. Which factory is injected.
2. Which HTTP client/connection manager owns sockets.
3. Whether redirects are enabled or cross-host-restricted.
4. Whether proxy routing forces traffic through the egress gateway.
5. Where hostname verification, mTLS, and truststores are configured.
6. Timeouts, pool leases, response body cleanup, and request URI encoding.

No wrapper or annotation fixes a misconfigured underlying transport.

## 14. Spring `WebClient`/Reactor Netty: Guarding URIs and Network Paths

### 14.1. Filter Validating URLs Before HTTP Exchange

```java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import java.time.Duration;

HttpClient nettyTransport = HttpClient.create()
        .followRedirect(false)
        .responseTimeout(Duration.ofSeconds(4));

WebClient inventoryWebClient = WebClient.builder()
        .baseUrl("https://inventory.partner.example")
        .clientConnector(
                new ReactorClientHttpConnector(nettyTransport))
        .filter((request, next) -> {
            ApprovedUriPolicy.requireApproved(request.url());
            return next.exchange(request);
        })
        .build();
```

`WebClient` executes the HTTP exchange upon subscription. This filter checks the request URI, yet:

- Does not configure an HTTPS proxy itself; `HttpClient.create()` is illustrative and must include proxy settings per platform policy.
- Must retain `followRedirect(false)` unless a safe per-hop redirect policy is built.
- Provides no network-level guarantee against DNS rebinding.
- Still requires proper connect timeouts, TLS/truststores, and connection pools.
- Cancellation/timeouts do not prove remote side effects did not occur.

### 14.2. Reactor Context Does Not Replace Token Scoping

WebFlux often carries auth/tracing context inside Reactor Context. Never grab a Bearer token from a `ThreadLocal` lacking propagation guarantees and attach it to every request. Acquire tokens using accurate context, principal, tenant, and audience so concurrent subscriptions never mix credentials.

### 14.3. Reactive Body Sources and Redirects/Retries

Streaming request bodies may be single-subscription only. Auto-retries or 307/308 redirects can require replaying the body. If a body is non-replayable, never blindly retry or follow redirects. On side-effecting POSTs, use server-supported idempotency keys and reconcile unknown outcomes.

### 14.4. Never Block the Event Loop During Authentication or Policy Checks

Never invoke blocking DNS resolvers, synchronous secret-store clients, or `Mono.block()` inside a `WebClient` filter running on Reactor Netty's event loop. Perform external IdP token lookups via non-blocking clients or bounded offloads with timeouts and appropriate caching.

When forced to call a blocking SDK, wrap an explicit execution boundary and guard worker pools/bulkheads; never assume `subscribeOn(boundedElastic())` makes an HTTP SDK non-blocking.

## 15. Protecting Requests, Responses, and Sensitive Data at Outbound Boundaries

### 15.1. Least Privilege Applies Beyond Tokens

An HTTP request often transmits more data than the operation requires:

| Data | Risk When Oversharing | Mitigation |
| --- | --- | --- |
| `Authorization` | Token leaked/forwarded to wrong destination | Per-audience tokens, no free auto-redirects |
| `Cookie` | Session cookie leaks across subdomains or proxies | Never share one cookie jar across multiple partners |
| `Proxy-Authorization` | Proxy credentials exposed | Scope to proxy; never attach as origin header |
| `X-Api-Key` | Overly broad API key permissions | Per-partner keys, rotation, redaction |
| `X-Forwarded-For` or client IP | Exposes network/identity metadata | Send only if required by contract |
| Raw user/customer IDs | Personal data exposure | Pseudonymize/minimize per contract |
| Error bodies | Can contain provider secrets or sensitive data | Bound size, sanitize before logging |
| Query strings | Can carry tokens/secrets into URLs/logs/traces | Move credentials to standard headers, not queries |
| Tracing baggage | Can accidentally carry PII across many services | Allowlist keys/values, TTL/cardinality bounds |

Outbound gateways should define the **minimal data schema** each operation may emit. HTTPS does not replace data minimization.

### 15.2. Request Signing and Canonicalization

Some partners require HMAC signatures over method, path, query, headers, and body. Ensure you:

1. Use the exact canonical representation specified in partner docs.
2. Encode URIs consistently before signing.
3. Never auto-change host/path/query via redirects after signing.
4. Keep signing keys in a secret store; never log raw canonical strings containing sensitive data.
5. Enforce timestamps/nonces inside the contract's replay window.
6. Preserve idempotency keys when retrying the same logical operation even though a new signature is computed for a fresh timestamp.

Never infer from a valid request signature that the request may connect to arbitrary hosts. **Signatures verify message integrity/identity per contract; egress policy governs allowed destinations.**

### 15.3. Bounding Size, Time, and Concurrency

An approved origin can still respond with huge bodies, endless streams, or 500s carrying abnormal payloads. To protect callers:

- Configure transport connect, read, response, and call timeouts.
- Maintain an overall deadline covering token refreshes, proxies, retries, and body consumption.
- Cap response bodies and error bodies in bytes.
- Enforce limits on JSON/XML/other decoders (depth, number sizes, stream lifetimes).
- Cap connection pools and per-route concurrency.
- Keep bulkheads/circuit breakers/retry policies from retrying auth/config errors.
- Close/clean up response streams on completion, error, and cancellation.

Resource limits are part of **operational least privilege**: no single downstream should be able to monopolize all application threads or connections.

### 15.4. Protecting Telemetry

Traces and logs frequently record full outbound URLs; query params sometimes carry API keys or sensitive identifiers. Safe observability record:

```json
{
  "operation": "inventory.read",
  "target_alias": "inventory-partner",
  "http_method": "GET",
  "http_status": 200,
  "elapsed_ms": 74,
  "egress_policy": "allowed",
  "credential_audience": "inventory-api",
  "tls_peer_verified": true,
  "retry_attempt": 1
}
```

Never store raw bearer tokens, passwords, keys, signed URLs, secret queries, or response bodies in logs. When using `target_alias` as a metric label, keep it a fixed/low-cardinality set rather than arbitrary tenant-supplied hostnames.

## 16. Testing Policy at the Application Boundary

### 16.1. Unit Testing Hostname, Scheme, Port, and Userinfo

The first step is proving unapproved URLs are **rejected before any HTTP exchange**. Example using JUnit 5 and `ApprovedUriPolicy` defined earlier:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.util.List;
import org.junit.jupiter.api.Test;

class ApprovedUriPolicyTest {

    @Test
    void acceptsOnlyExactApprovedHttpsOrigin() {
        URI approved = URI.create(
                "https://inventory.partner.example/v1/items/P-42");
        assertEquals(approved,
                ApprovedUriPolicy.requireApproved(approved));

        URI upperCaseHost = URI.create(
                "https://INVENTORY.PARTNER.EXAMPLE:443/v1/items");
        assertDoesNotThrow(() ->
                ApprovedUriPolicy.requireApproved(upperCaseHost));
    }

    @Test
    void rejectsUnapprovedSchemeHostAndAuthority() {
        List<String> forbidden = List.of(
                "http://inventory.partner.example/v1/items",
                "https://inventory.partner.example.evil.test/x",
                "https://user:pass@inventory.partner.example/x",
                "https://inventory.partner.example:8443/x",
                "https://inventory.partner.example/x#fragment",
                "https://127.0.0.1/v1/items",
                "https://[::1]/v1/items",
                "file:///etc/passwd",
                "https://metadata.invalid.example/x");

        for (String raw : forbidden) {
            assertThrows(SecurityException.class,
                    () -> ApprovedUriPolicy.requireApproved(
                            URI.create(raw)),
                    "Unexpected allow: " + raw);
        }
    }
}
```

This tests **URI shape and exact allowlisting** only. It proves nothing about actual connected socket IPs, proxy rules, or redirects—verify those at transport/egress layers.

### 16.2. Negative Cases to Include

| Input | Expected | Why |
| --- | --- | --- |
| Exact approved HTTPS host | Allow | Valid service |
| `http://inventory.partner.example` | Deny | Scheme downgrade |
| `inventory.partner.example.evil.test` | Deny | Suffix attack |
| `user:pass@inventory.partner.example` | Deny | Unneeded URL userinfo |
| `inventory.partner.example:8443` | Deny if port unapproved | Unexpected port |
| IPv4/IPv6 literal | Deny if out of policy | Avoid arbitrary internal routing |
| `#fragment` | Deny per sample guard | Fragments unnecessary for outbound HTTP |
| Unicode/punycode hostname | Normalize and allow only exact match | Prevent identity confusion |
| Malformed URI | Deny | Parser fails closed |
| Whitelisted URL returning cross-host redirect | Deny / no auto-follow | Next destination unapproved |
| Approved hostname whose DNS resolves to private IP | Egress gateway denies if policy forbids | Prevents DNS rebinding |
| Proxy returns 407 | Proxy-auth error, no origin token sent | Credential isolation |

Testing "lookalike" hostnames is vital. Never rely on loose suffix matching or regex blacklists and assume coverage.

### 16.3. Testing No Auto-Redirects in JDK `HttpClient`

Complete example using local `com.sun.net.httpserver.HttpServer` to verify **`followRedirects(NEVER)`**. This test intentionally uses loopback as a mock server; it **does not pass through the production target allowlist**.

```java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class NoRedirectTransportTest {

    @Test
    void stopsAtFirstRedirect() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        AtomicInteger targetHits = new AtomicInteger();

        server.createContext("/start", exchange -> {
            try {
                exchange.getResponseHeaders()
                        .add("Location", "/target");
                exchange.sendResponseHeaders(302, -1);
            } finally {
                exchange.close();
            }
        });
        server.createContext("/target", exchange -> {
            try {
                targetHits.incrementAndGet();
                exchange.sendResponseHeaders(204, -1);
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .connectTimeout(Duration.ofSeconds(1))
                    .build();

            URI uri = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort()
                    + "/start");

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(2))
                    .GET()
                    .build();
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());

            assertEquals(302, response.statusCode());
            assertEquals(0, targetHits.get());
        } finally {
            server.stop(0);
        }
    }
}
```

The expected result is HTTP 302 returned to the caller while `/target` receives zero hits. This verifies transport redirect settings; it **does not prove** proxies/firewalls block cross-origin redirects if another HTTP SDK auto-follows.

### 16.4. Verify Tokens Never Leak to Another Origin

An integration test can run two local `MockWebServer`s (approved and unapproved):

1. Server A receives a request with a synthetic token and returns `302 Location` to Server B.
2. HTTP client is configured not to auto-follow redirects.
3. Assert B receives **0 requests**.
4. If the app supports manual redirects, follow only when B passes policy approval and **never copy A's token**.
5. Repeat with `307` and a side-effecting body to verify method/body are not unexpectedly replayed.

Use only synthetic tokens. Never hit real credentials or the public Internet during tests. To test approved hostnames routed to loopback in integration tests, use a **test-specific destination policy/proxy fixture** rather than altering production allowlists to trust localhost.

## 17. Testing Real Egress at Cluster/Proxy Layers

Unit tests verify only application code decisions. Security regression suites must prove **network policies actually enforce**:

```mermaid
flowchart LR
    A["Test pod with order-service SA"] --> B["Approved Inventory mock"]
    A --> C["Denied test endpoint"]
    A --> D["Configured egress gateway"]
    B --> E["Allowed + authenticated"]
    C --> F["Network connection denied"]
    D --> G["Allowed destinations only"]
```

### 17.1. Testing in an Isolated Test Namespace

Provision an environment holding zero production secrets:

- A test pod bearing the **exact same labels, service account, and network policies** as `OrderService`.
- One HTTP mock service permitted under the intended Inventory rule.
- Another HTTP mock service in the test cluster **outside** the allowlist.
- A DNS resolver/proxy test fixture logging policy decisions.

Expectations:

| Probe | Expected |
| --- | --- |
| `OrderService` → approved Inventory pod:8443 | Connects when target and ingress policy match |
| `OrderService` → `test-denied` pod:8443 | Connection denied |
| `OrderService` → arbitrary external hostname | Denied unless routed via approved gateway |
| `OrderService` → approved proxy | Allowed, with proxy enforcing destination policy |
| `OrderService` → direct public IP bypassing proxy | Denied |
| `OrderService` → approved DNS service | Resolves |
| `OrderService` → unapproved resolver | Denied if policy requires |
| `OrderService` → internal test admin endpoint | Denied unless explicitly approved |
| Change pod label / source service account | Policy accurately reflects source identity |
| Change Inventory namespace/port | Denied when outside approved rule |

Never probe real metadata addresses or production admin systems to "prove policy" without explicit authorization. Use **dedicated negative-test endpoints** authorized inside a test cluster.

### 17.2. Controlled DNS Rebinding Scenario

A well-designed test can:

1. Use a test-only domain and custom resolver.
2. Return the approved mock's IP on the first query.
3. Return the **denied test endpoint's** IP on the subsequent query.
4. When transport/proxy connects, policy must evaluate the live address against rules.
5. Verify the denied endpoint receives zero requests.

Do not just assert that the Java validator resolved correctly upfront. Verify the real router/proxy/connector closes the check-to-use gap. Test DNS TTLs, CNI FQDN caches, and proxy resolution on your exact deployed versions.

### 17.3. `NetworkPolicy` Cannot Be Tested by Reading a Single Pod Manifest

Kubernetes `NetworkPolicy` is additive and CNI-dependent. A YAML parser unit test does not prove:

- The network plugin enforces policies.
- All policies selecting the pod combine as expected.
- Service NAT, DNS, and node-local routes behave as intended.
- Sidecars, `hostNetwork`, or privileged pods create no bypasses.
- Proxy traffic vs. direct traffic is properly distinguished.

Combine **policy-as-code checks with integration tests in a production-equivalent cluster**.

## 18. Post-Dependency-Upgrade Testing: Security Regression Matrix

Whenever upgrading JDK, Apache HC5, OkHttp, Reactor Netty, or Spring, re-run this matrix:

| Test Case | How Simulated | Expected |
| --- | --- | --- |
| Valid TLS | Valid CA and hostname | Succeeds |
| Untrusted CA | Untrusted self-signed test cert | Handshake fails |
| Hostname mismatch | Test cert mismatching host | Handshake fails |
| Wrong mTLS identity | Client cert lacking privileges | Upstream/gateway rejects |
| Certificate rotation | Trust old/new per approved schedule | Zero unexpected outages |
| Cross-host redirect | 302/307 to unapproved host | No auto-follow, zero token leaks |
| HTTPS → HTTP redirect | Origin returns plaintext `Location` | Denied |
| Proxy 407 | Proxy demands authentication | Origin Bearer token not sent |
| Auth 401 | Expired token | Bounded refresh with right audience |
| Auth 403 | Insufficient scope | No infinite retries |
| Rate limit 429 | `Retry-After` | Waits properly without breaking deadline |
| Connection pool contention | Exhaust connections to max | Lease timeout/bulkhead triggers properly |
| Slow response | Delayed headers/body | Response/deadline timeout triggers properly |
| Large error payload | Origin sends oversized body | Error-body cap and redaction work |
| DNS resolves denied test IP | Resolver fixture | Gateway/network blocks |
| Direct bypass attempt | Test pod opens socket skipping proxy | Denied |
| Response body cancellation | Client cancels mid-stream | Clean resource release |
| Unknown POST outcome | Mock server commits then resets | No blind retry; same idempotency key |
| Unsupported TLS version | Mock server outside baseline | Fails closed, zero auto-downgrade |

### 18.1. Distinguish Post-Upgrade Config Regressions from Upstream Faults

A client upgrade can suddenly trigger:

- TLS verification failures due to truststore/CA changes.
- Proxy 407 due to new `Authenticator` or forwarding defaults.
- HTTP 404 due to base URL/URI encoding changes.
- Timeouts due to altered pool/connection negotiation defaults.
- 401 due to audience/scope mismatches or modified headers.

Never "fix" them by disabling TLS checks, opening `0.0.0.0/0` egress, or attaching admin tokens globally. Inspect transport, config, and policy regressions first.

### 18.2. Canary Rollouts Must Monitor Both Availability and Security

Rollout signals:

- HTTP client error rates and p95/p99 latency per downstream.
- TLS handshake failures, cert expirations, and proxy errors.
- Egress allow/deny counts and newly observed destinations.
- 401/403/407 counts, rate limits, and retry amplification.
- Connection pools, pending leases, cancellations, and memory buffers.
- Actual SBOM and resolved dependency versions inside the canary image.
- Count of secrets mounted/provisioned onto new pods.

A rollout with rising HTTP 200s alongside rising unexpected egress **cannot be declared a security success**.

## 19. Handling Outbound and Supply-Chain Incidents

### 19.1. When a CVE Hits an HTTP Client Dependency

Recommended workflow:

1. **Verify:** affected and fixed versions from authoritative/vendor advisories; avoid guessing from CVE headlines alone.
2. **Determine reachability:** is the library in the runtime image and along untrusted data paths?
3. **Assess exposure:** Internet destinations, proxies, parsing, mTLS/CAs, tenant data, egress breadth.
4. **Immediate mitigation:** narrow destinations/protocols, disable risky features, block malicious sources where applicable.
5. **Patch:** update BOM/dependencies/JDK/container image, sign, and scan artifacts.
6. **Test:** run the Section 18 compatibility/security suite.
7. **Roll out:** canary, monitor, and roll back on regressions.
8. **Document:** record deployed versions, owners, change/ticket IDs, and test evidence.

If a flaw involves supply-chain compromise or leaked secrets, rotate credentials and run forensic reviews; rolling back packages alone never revokes exercised privileges.

### 19.2. When Unexpected Outbound Traffic Is Detected

```mermaid
flowchart TD
    A["Unexpected egress detected"] --> B{"Violates allowlist?"}
    B -- "No, overly broad allow rule" --> C["Narrow policy/owner review"]
    B -- "Yes" --> D["Contain source workload"]
    C --> E["Audit app/SDK/proxy route"]
    D --> E
    E --> F["Inspect deployment image/SBOM/config/redirects"]
    F --> G{"Credentials potentially exposed?"}
    G -- "Yes" --> H["Rotate/revoke, investigate"]
    G -- "No" --> I["Fix, regression test"]
    H --> I
    I --> J["Rollout + monitor"]
```

Never log raw tokens to "investigate faster." Capture needed metadata—source workload, approved alias, destination, port, policy decision, response status, and request trace ID—under privacy policy.

### 19.3. When Emergency Egress Exceptions Are Requested

Any temporary Internet egress exception during an outage requires:

- Workflow owner plus security/network approvers.
- Exact destination, port, protocol, and exception TTL.
- Which data/credentials will cross the connection.
- Lower-privilege alternatives (proxy allowing one domain, private endpoint, service-specific rule).
- Verification plan and automatic expiry/review.
- Audit trail of the broadened access and closure post-incident.

Never leave `0.0.0.0/0` or `::/0` open long-term just because a vendor rotates IPs frequently; enforce FQDN policy at an egress gateway/proxy or capable CNI instead.

## 20. Scenario Exercises and Solutions

### Case A — `spring-web` Updated, Yet Scanner Still Flags Netty

The app uses `WebClient`; Spring was patched, yet runtime still ships an older Netty module pulled in transitively by a monitoring SDK.

**Guidance:** Inspect the resolved runtime dependency tree and BOM/dependency constraints. Update the aligned library family rather than a single artifact. Regenerate the SBOM from the deployed artifact and re-run SCA/contract tests.

### Case B — URL Passed Allowlist, Yet Still Connected to a Private IP

The validator accepted an approved hostname. The DNS record flipped between validation and HTTP client connect, hitting a private test endpoint.

**Guidance:** This is DNS rebinding/TOCTOU. App-level hostname validation alone is insufficient. Enforce IP/destination policy at an egress gateway or transport route bound to actual resolution, denying private targets unless approved. Test with a resolver fixture.

### Case C — Default-Deny `NetworkPolicy` Applied, Yet Pod Still Reaches Internet

A default-deny policy was added, yet the pod still calls public APIs successfully.

**Guidance:** Check CNI enforcement, all additive policies selecting the pod, labels/`podSelector`, `hostNetwork`/sidecars, namespaces, and node-local routing. Another allow rule may be opening broad egress. Never assume enforcement merely because YAML applied.

### Case D — One Service Account Can Read All Secrets

`OrderService` only needs a token for Inventory, yet its Kubernetes service account holds cluster-wide Secrets read permissions.

**Guidance:** Tighten RBAC, consider workload identity, restrict secret mounts and `automountServiceAccountToken`, and narrow OAuth scopes/audiences and egress. `NetworkPolicy` does not replace RBAC.

### Case E — Valid HTTPS, Yet Token Sent to Another Host

Client calls Inventory validly. Inventory returns a 302 redirect to an unknown domain; the SDK auto-follows and keeps the custom `Authorization` header.

**Guidance:** Disable auto-redirects or re-validate every hop; never copy credentials cross-origin. Add a two-server integration test proving host B receives 0 requests/tokens. Add proxy/network denies to block bypass paths.

### Case F — App Passes SCA Yet Uses Trust-All SSL

Zero known CVEs, yet the app installs a `TrustManager` accepting all certificates to work around a staging CA error.

**Guidance:** This is a configuration vulnerability invisible to dependency-version scanning alone. Use valid CAs/truststores and hostname verification, backed by negative tests for untrusted certificates and hostname mismatches.

### Case G — Provider Uses a CDN Whose IPs Change Constantly

A team wants to open `0.0.0.0/0:443` because provider IPs shift over time.

**Guidance:** Broad CIDRs destroy least privilege. Use an egress gateway/proxy enforcing approved FQDNs or a tested FQDN-aware CNI policy; bind routes, DNS, and TLS identity while blocking direct bypasses. Account for shared-CDN-IP caveats.

### Case H — 401 Authorization Mistaken for a Proxy Error

The client receives `401` from the origin due to an expired token, yet code keeps rotating the proxy password.

**Guidance:** `401`/`WWW-Authenticate` is origin authentication; `407`/`Proxy-Authenticate` is proxy authentication. Classify properly, perform bounded origin-token refreshes scoped to the right audience, and never loop endlessly or log credentials.

### Case I — Slower Requests and Growing Pool Pending After Upgrade

A minor HTTP transport upgrade alters response-streaming handling. Memory, pending pool acquires, and latency rise.

**Guidance:** Inspect the actual factory/connector, body consumption/closure, response error mapping, redirect/retry defaults, and connection-manager lifecycle. Compare canary metrics to baseline rather than blindly raising timeouts/pool sizes.

### Case J — Webhook Sender Uses the Payment Token

A webhook sender POSTs to tenant-registered URLs carrying the Payment API Bearer token because it shares a common client configuration.

**Guidance:** Severe credential-leak hazard. Separate typed clients and credential stores; never attach Payment tokens to webhooks. Authenticate webhooks with dedicated signatures/credentials using a dynamic-egress sandbox/gateway and approval policy.

### Case K — Vulnerable Library Rolled Back, Yet Credentials May Have Leaked

A release carrying a compromised dependency was detected and rolled back. The team thinks no further action is needed.

**Guidance:** Rollback does not revoke leaked API keys. Scope exposure, rotate/revoke credentials, audit access, inspect egress logs, and rebuild artifacts from trusted sources; document incident evidence.

### Case L — Internal Private Outbound Access Needed

`InventoryService` runs inside the cluster, so blocking all private IPs breaks `OrderService` calls to it.

**Guidance:** Never enforce "all private IPs are forbidden" blindly. Permit **only the exact approved internal service/pod/port** while blocking other private endpoints. The distinction rests on explicit source/destination identity and narrow rules rather than raw public vs. private checks.

## 21. Outbound Security Implementation and Review Checklist

### Supply Chain and Updates

- [ ] Inventoried JDK distribution, HTTP clients, TLS providers, Spring, Netty, and codecs.
- [ ] Tracked **resolved runtime dependencies**, not only direct declarations.
- [ ] Used reviewed BOMs/constraints/dependency locking for reproducible builds.
- [ ] Generated SBOMs from deployed artifacts/containers.
- [ ] Integrated pipeline SCA/image scanning and CVE triage based on exploitability/reachability.
- [ ] Assigned owners, deadlines, and compensating controls to security exceptions.
- [ ] Updated CAs/truststores/base images/JDKs alongside Java libraries.
- [ ] Maintained canary and regression tests for TLS, proxies, redirects, URI encoding, auth, timeouts, retries, and stream cleanup.
- [ ] Prepared rollbacks plus credential-rotation plans for secret-exposing supply-chain incidents.

### Egress Policy

- [ ] Workloads lack open Internet egress by default.
- [ ] Every destination/port/protocol has a clear purpose and owner.
- [ ] Native Kubernetes `NetworkPolicy` is verified to be enforced by the active CNI.
- [ ] Reviewed all additive policies matching the same pod.
- [ ] Permitted DNS strictly matching cluster topology without over-exposing internal names.
- [ ] Never placed FQDNs under `ipBlock` assuming standard Kubernetes `NetworkPolicy` support.
- [ ] Proxies/gateways validate hostnames, DNS/IP routes, ports, and `CONNECT`.
- [ ] Direct app-to-Internet sockets blocked whenever proxy routing is mandatory.
- [ ] Internal allow rules permit only specific approved services rather than blindly blocking or opening all private networks.
- [ ] Tested positive and negative cases at network boundaries rather than merely reviewing YAML.

### SSRF and URIs

- [ ] Business layer accepts service/operation IDs rather than arbitrary absolute URLs for standard requests.
- [ ] Dynamic webhook URLs enforce registration approval and dedicated constrained egress.
- [ ] URI guards use standard parsers, exact hostname matching, HTTPS-only, and approved ports.
- [ ] Userinfo, fragments, malformed URLs, and odd schemes/authorities rejected per policy.
- [ ] Automatic redirects disabled or re-validated on every hop.
- [ ] `Authorization`, cookies, and proxy credentials never forwarded cross-origin.
- [ ] DNS rebinding mitigated at route/connect enforcement, not pre-connect lookups alone.
- [ ] Tested IPv4/IPv6, punycode/Unicode, suffix tricks, and approved-host → denied-IP resolution.

### Identity, TLS, and Least Privilege

- [ ] Separated clients, tokens, and certificates per downstream and operation.
- [ ] Tokens scoped to minimal audience and scopes; inbound tokens never blindly forwarded.
- [ ] Upstreams enforce resource/tenant-level authorization beyond coarse scopes.
- [ ] Distinguished 401 origin, 403 authorization, and 407 proxy authentication.
- [ ] Zero hardcoded tokens/API keys or secrets in logs.
- [ ] Secrets access-restricted, rotatable, and revocable.
- [ ] TLS hostname verification and trust chains always enabled.
- [ ] Zero trust-all `TrustManager`s or error-ignoring hostname verifiers.
- [ ] mTLS certificates enforce proper identities, TTLs, rotation, and private-key protection.
- [ ] Kubernetes RBAC/pod privileges and service-account token automounting minimized.

### Operations and Testing

- [ ] Timeouts, retries, bulkheads, and pool limits match SLAs without causing retry storms.
- [ ] Response bodies, error bodies, and streams enforce size caps and cleanup.
- [ ] Metrics separate egress denies, proxy errors, origin errors, and client timeouts.
- [ ] Alerts watch unusual destinations, certificate expiry, and outbound policy violations.
- [ ] Full URLs, PII, and tokens kept out of metric tags and logs.
- [ ] Incident runbooks cover compromised dependencies, leaked secrets, and unexpected egress.
- [ ] Temporary broad egress never left open indefinitely.
- [ ] Production-equivalent environment tests prove policies are enforced.

## 22. Capstone Exercise: Auditing an Outbound Inventory Client

A system exhibits these traits:

```text
Service: OrderService (Java/Spring)
Outbound:
  - Inventory read: HTTPS + OAuth token
  - Payment create: HTTPS + separate client credential
  - Identity provider: token acquisition
Platform:
  - Kubernetes, HTTP egress proxy, NetworkPolicy
Symptoms:
  - One HTTP dependency recently flagged vulnerable
  - Redirects enabled by default on one transport
  - Pod can connect to arbitrary external destinations
  - Shared token injected as default Authorization header
```

### 22.1. Redesign Requirements

Redesign step by step:

1. Inventory the actual runtime dependency tree, select compatible fixed versions, and update the SBOM.
2. Separate Inventory, Payment, and Identity clients with fixed base URLs, per-audience credentials, and tailored timeouts/pools.
3. Disable auto-redirects or re-validate every hop; lock down token forwarding.
4. Configure default-deny egress allowing only DNS and approved services/proxies; block bypasses.
5. Test negative URL policies, DNS-to-denied-test-IP, proxy 407, negative TLS cases, and redirects.
6. Roll out via canary monitoring error metrics, p99, egress decisions, unexpected destinations, and token scopes.
7. Document rollback, credential rotation, and security exception procedures.

### 22.2. Completion Criteria

| Criterion | Acceptance Evidence |
| --- | --- |
| Libraries updated | Resolved dependency tree, SBOM, scan reports with zero untriaged findings |
| Minimal egress | Network tests allow approved / deny test destinations and direct bypasses |
| No SSRF via URL injection | Unit URI guard + egress-gateway/DNS tests |
| Safe redirects | Cross-host redirects emit zero credentials and zero auto-requests |
| Valid TLS | Untrusted CA/hostname mismatch tests fail closed; valid mTLS passes |
| Scopes isolated | Inventory token cannot call Payment API; Payment key never sent to webhooks |
| Resilient operations | Timers/pool/stream cleanup, dashboards, alerts, and canary rollback ready |

### 22.3. Final Self-Check Questions

- If an approved hostname returns a DNS record in a private test network, **which layer blocks the request at connect time**?
- If an SDK turns redirects on by default, **do you have a test proving tokens are never sent to another host**?
- When a scanner flags a CVE in a transitive dependency, **is the actually deployed JAR/container running the patched version**?
- If a service account is compromised, **which secrets can it read and which APIs can it call**?
- When a proxy is mandatory yet a library opens a direct socket, **do `NetworkPolicy`/firewalls block it**?
- On a release rollback, **were any exposed credentials rotated/revoked**?

**Conclusion:** Reliable HTTP clients need more than proper timeouts and retries. The three pillars of outbound security are **verified library and runtime updates**, **default-deny egress with approved destinations**, and **least privilege across workloads, credentials, and operations**. Applications must prevent URI/redirect misuse; transports must enforce TLS and resource limits; proxies and network policies must block out-of-allowlist connections—even when application code has bugs. Prove posture across dependency trees/SBOMs, unit tests, cluster/network tests, and canary telemetry; never treat a single isolated control as complete security proof.
