# Network egress restriction: designing outbound connection limits to reduce injection impact

## 1. What is network egress restriction?

**Network egress restriction** (outbound network traffic control) is the set of policies and mechanisms defining **where a workload, process, pod, server, or service account is allowed to initiate connections, over which protocols, on which ports, and within which authorization context**. The focus is connections **originating inside a trust zone and leaving that zone**, not merely traffic going straight to the Internet.

For example, a report-generation service only needs access to an internal PostgreSQL instance, a message broker, and one approved outbound API. If that process unexpectedly attempts an HTTP request to an arbitrary domain, reaches a cloud metadata service, or connects to an unrelated internal system, egress policy should block or govern that behavior by design.

In injection security, egress restriction serves as **defense in depth**: if untrusted input exploits a SQL/NoSQL, OS command, template, XML/XXE, SSRF, deserialization, or prompt-injection bug, limiting outbound connections can **curtail secret exfiltration, calls to out-of-scope infrastructure, payload downloads, or lateral control of other services**.

This lesson sits in the **Architecture** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module, which covers vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax, alongside parameterization, output encoding, testing, and context-aware controls. This lesson explains the **network-restriction layer of architecture** without turning egress firewalls into an excuse to skip fixing injection at sources and sinks.

> **Core principle:** A workload may initiate only the connections its mission genuinely requires; all other connections are denied by default, require documented approval, and are tested regularly.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish ingress/egress and trust zones across applications, hosts, containers, clusters, VPCs, and the Internet.
2. Explain how egress controls mitigate injection, SSRF, and data exfiltration risks while identifying their limits.
3. Design **default-deny + narrowly scoped allowlists** by workload identity, destination, protocol, port, and business purpose.
4. Distinguish L3/L4 firewalls, DNS policies, L7 proxies, service meshes, network segmentation, VPC endpoints, and application allowlists.
5. Handle DNS rebinding, redirects, IPv4/IPv6, metadata/link-local addresses, shared IPs, TLS, and HTTP CONNECT pitfalls.
6. Read Kubernetes `NetworkPolicy` examples and understand additive policy semantics, CNI support, DNS, and egress proxies.
7. Design outbound policies across multi-tenant systems, background workers, search/import/XML processors, and agent tool workflows.
8. Build positive/negative test suites and observe denials without logging secrets or exploding metric cardinality.
9. Operate rollouts, exceptions, emergency rollbacks, drift detection, and incident investigations.
10. Pair egress restrictions with ongoing SQL binding, safe OS argv, XXE controls, output encoding, and authorization.

## 2. Egress differs from ingress and application authorization

**Ingress** is traffic entering **into** a zone (e.g., public HTTPS reaching an API gateway). **Egress** is traffic initiated **from** that zone toward another destination (e.g., an API server calling an external HTTPS service or internal database). Direction depends on the observed boundary: the same connection is **egress from service A** and **ingress to service B**.

**Application authorization** decides **whether a principal may perform an action or access a resource**, such as whether user A may download document B. Egress policy decides **whether process A may connect to a network endpoint**. These two layers serve different goals.

| Measure | Question answered | Does not solve on its own |
| --- | --- | --- |
| Ingress gateway | Who may send requests into the system? | Where the workload can call outbound |
| Egress firewall | Which IP/ports may the workload connect to? | Which documents a user may read |
| DNS policy | Which domains may be resolved or queried? | Whether an HTTP client dials raw IPs directly |
| Egress proxy | Which hostnames/paths/methods are allowed for HTTP/TLS? | Backend SQL/NoSQL syntax injection |
| Service identity + authz | Which service/principal may call an API? | Whether the workload opens sockets outside the API |
| SQL binding | Can user values become SQL syntax? | Whether the process has outbound Internet access |
| XXE-disabled parser | Can XML load external entities? | Other ways a worker might access the network |
| Output encoding | Can text become HTML/JS syntax? | Server-side outbound traffic |

**Egress restriction is not CORS.** CORS is a browser mechanism regulating cross-origin JavaScript access to responses; it is not an outbound firewall for backends or servers.

## 3. Threat model: where does egress limit injection impact?

Consider this flow:

```mermaid
flowchart TD
    A["Untrusted HTTP / queue / file / RAG content"] --> B["Application"]
    B --> C{"Interpreter / sink"}
    C -->|"SQL/NoSQL"| D["DB query"]
    C -->|"OS/template/code"| E["Potential process action"]
    C -->|"XML/URL"| F["HTTP or resource fetch"]
    C -->|"LLM tool call"| G["External tool adapter"]
    D --> H{"Outbound connection requested"}
    E --> H
    F --> H
    G --> H
    H -->|"Approved destination"| I["Allowed with authz and limits"]
    H -->|"Unapproved destination"| J["Egress deny + security event"]
    K["Prevent injection at sink"] --- C
    L["Enforce network policy independently"] --- H
```

Examples of impact chains that can be curtailed:

- **SSRF:** A URL-fetching endpoint is abused to reach metadata, private admin APIs, or off-allowlist domains.
- **XXE:** An XML parser with external resource resolution attempts to read URLs or probe network services.
- **Command injection/RCE:** A compromised process tries reaching a command-and-control endpoint, downloading executables, or exfiltrating data.
- **Server-side template injection (SSTI):** A template expression reaches HTTP/network APIs beyond rendering needs.
- **Deserialization gadgets:** A gadget chain initiates outbound requests or loads remote resources.
- **SQL/NoSQL injection:** A DB capability or server function interacts with external systems when engine/role/config allows; workload-to-DB network ACLs also limit lateral movement.
- **Prompt injection:** Untrusted documents instruct an agent to call an unapproved webhook or send data to an out-of-workflow domain.

**Important:** Not every exploit requires an outbound connection. SQL injection can exfiltrate data inside a valid HTTP response; XSS hits user browsers; OS commands can tamper with local files. Egress restrictions **do not stop those impacts**, nor guarantee attackers cannot abuse an already-allowed destination.

### 3.1. Threat actors and trust boundaries

Actors may include:
- Anonymous Internet clients submitting URLs/import documents.
- Authenticated users/tenants with bounded permissions.
- Partners sending webhooks/CSVs/XML.
- Content modified inside databases, queues, or object storage.
- Compromised processes/containers.
- Third-party SDKs or plugins.
- LLM agents consuming untrusted content.

**Trusting data differs from trusting a process.** A process holding a valid service account can still ingest malicious data; network policies must restrict **default workload reachability**, rather than assuming code will never suffer injection.

### 3.2. Control objectives

1. Block arbitrary server-to-Internet sockets when business does not need them.
2. Block connections to sensitive internal services outside approved service-to-service relationships.
3. Prevent unauthorized access to metadata, link-local, loopback, and private networks.
4. Force external HTTP through an approved proxy with policy and auditing.
5. Limit outbound lateral movement from a compromised workload.
6. Curb exfiltration over disallowed protocols or destinations.
7. Observe attempts to detect policy drift and incidents.
8. Keep legitimate applications working with required external integrations.

## 4. "No Internet" does not mean zero exfiltration paths

A workload lacking a default Internet route can still:
- Call a database/internal API and push data there.
- Write to internal object storage or service endpoints.
- Send DNS queries to an allowed resolver.
- Reach cloud control-plane/metadata services.
- Abuse an allowed message queue or webhook integration.
- Return sensitive data inside an **ingress connection's HTTP response**.
- Emit secrets into logs, metrics, or traces.

Even an outbound proxy restricted to approved domains can be abused if that endpoint **accepts attacker-controlled content**, such as a custom user webhook or a tenant creating a receiver under an allowed hostname.

Thus egress design must pair with:
- **Authorization and data classification** before sending data.
- **Destination allowlists** distinguishing operations/methods/paths where needed.
- **Outbound request schemas and data minimization**.
- **Secrets management and least privilege**.
- **Data Loss Prevention (DLP)** on policy-mandated flows.
- Privacy-safe monitoring.

**"Goes only to an approved domain" is a necessary condition in some flows, not proof the outbound request carries authorized data.**

## 5. Network control layers: L3/L4, DNS, L7, and application

| Layer | Typical mechanism | Advantages | Limitations |
| --- | --- | --- | --- |
| L3 IP routing | Route/firewall by source/destination CIDR | Broad blocking, no HTTP parsing needed | IPs change or are shared |
| L4 transport | TCP/UDP protocol + port | Simple, ubiquitous | `tcp/443` does not mean safe HTTPS |
| DNS | Resolver restrictions, DNS allow/deny domains | Easy domain-based policy | Raw IP literals, cached answers, DNS rebinding/bypass |
| L7 gateway/proxy | HTTP host/method/path, TLS policy, identity | Understands business intent | Needs route enforcement; HTTPS inspection carries trade-offs |
| Application wrapper | Fixed upstream base URL, API schema, authz | Understands business semantics | Bypassed if process opens other sockets directly |
| Service mesh | Service identity, mTLS, egress gateways/policies | Manages service traffic | Config/sidecar bypasses and coverage gaps |
| Cloud endpoints | Private endpoints, service perimeters, IAM | Eliminates direct Internet paths | Endpoint/network policy does not replace IAM |
| OS/process sandbox | Per-process capabilities, seccomp/policies | Cuts ability to open sockets when supported | Depends on platform and sandbox design |

**Strong architectures coordinate multiple layers.** For example: Kubernetes default-deny egress lets the pod reach only an egress proxy; the proxy verifies approved API hosts; the application calls only a wrapper with fixed paths; and the service account holds minimal privileges.

### 5.1. Why blocking everything except ports 80/443 is weak

TCP 443 is common for HTTPS, yet:
- Malicious servers can serve TLS on 443.
- Not all TCP 443 traffic is valid HTTP.
- HTTPS CONNECT can open arbitrary tunnels.
- A single IP can host many domains.
- An approved endpoint can issue HTTP redirects elsewhere.

**"Allow all outbound tcp/443" is broad network access**, not a business destination allowlist.

### 5.2. Layer 7 does not replace Layer 3/4

An L7 proxy inspecting hostnames has value only if workloads **cannot bypass the proxy** via direct sockets, alternate proxies, DNS tunneling, or unmanaged network interfaces. Network enforcement must block direct paths and cover all outbound routes.

## 6. Architecture pattern: default-deny and scoped allowlists

**Default-deny**: absent an approved business need, new outbound connections are blocked. Then add **narrow exceptions scoped by source identity and destination**.

For example, `invoice-api` needs:
- DNS to the internal resolver.
- Identified PostgreSQL service on tcp/5432.
- Message broker on tcp/5672.
- Internal `notification-api` on tcp/8443.
- External payment provider via egress proxy on tcp/3128.
- Zero direct Internet access.
- Zero access to metadata services, admin panels, or other tenant workloads.

### 6.1. Policies should describe business relationships

A well-documented rule can record:

```text
source:
  workload: invoice-api
  namespace: payments
  identity: service-account/invoice-api
destination:
  logical_service: egress-proxy
  port: tcp/3128
allowed_purpose:
  "Create payment status request using fixed provider API"
owner: payments-platform
review_interval: quarterly
```

This describes policy intent, not Kubernetes or vendor-specific firewall syntax.

### 6.2. Do not widen CIDRs simply because an API rotates IPs

If a SaaS vendor uses CDNs or dynamic IPs, maintaining static IP allowlists is brittle. Options:
- Vendor-published IP ranges with authenticated automation.
- Domain-aware egress proxy verifying approved hostnames and TLS identity.
- Private links/endpoints when offered by the vendor.
- Dedicated integration gateway.

**Never relax a policy to `0.0.0.0/0 tcp/443`** without documenting trade-offs, expiration, and compensating controls elsewhere.

### 6.3. Policy per service identity rather than host-wide "all pods"

If every workload shares one open outbound rule, compromising an unrelated service still lets an attacker reach the payment API. Scope permissions by:
- Namespace/workload labels backed by controlled identities.
- Service accounts / mesh workload identities.
- Network/security groups by service tier.
- Per-operation application authorization at the proxy/gateway.

A Kubernetes label **is not a cryptographic identity**; enforce RBAC/admission controls so untrusted actors cannot edit pod labels/annotations to gain broader policies.

## 7. Identify outbound dependencies before locking down

Enabling default-deny without inventorying valid flows can break:
- Auth/OIDC token validation or JWKS refreshes.
- Payment, notification, and partner APIs.
- DNS / NTP / time sync.
- Node/build-runner container registry pulls.
- Observability exporters.
- Distributed tracing, metrics, and logging.
- License or update checks.
- External secrets / key management.
- Object storage.
- Cross-namespace or cross-VPC DB/queue/cache connections.
- Health checks, admission controllers, and backups.

### 7.1. Build a flow inventory table

| Workload | Logical destination | Protocol/port | Purpose | Owner | Controls |
| --- | --- | --- | --- | --- | --- |
| API | Postgres primary | TCP 5432 | Tenant-scoped CRUD | Data team | Identity + private route |
| Worker | Object storage endpoint | HTTPS 443 | Read job files | Platform | Endpoint policy + IAM |
| Importer | XML catalog source | HTTPS 443 | Approved feeds only | Integrations | Proxy host/path allowlist |
| Payment adapter | Provider API | HTTPS 443 | Transactions | Payments | Fixed base URL + proxy |
| LLM tool runner | Approved retrieval service | HTTPS 443 | Permitted search | AI platform | Tool authz + proxy |
| All scoped pods | Cluster DNS | UDP/TCP 53 | Service discovery | Platform | Trusted resolver only |

Table data is **illustrative** and does not describe a specific live system.

### 7.2. Shadow observation before enforcement

An observation phase can:
1. Collect connection metadata under bounded retention.
2. Group by workload, destination, port, and protocol.
3. Compare against the dependency inventory and approved flows.
4. Assign owners and purposes to unknown flows.
5. Author the minimal rules needed for legitimate paths.
6. Test first in non-production.
7. Expand via canaries while monitoring failed connections.

**Observing existing traffic does not prove a flow is authorized.** Traffic from already-compromised code can still appear in baselines.

## 8. DNS is not a firewall: name-resolution risks

DNS affects egress in two ways:

1. **Name resolution:** apps resolve domains to IPs.
2. **Potential data channel:** DNS queries can carry actor-controlled labels abused to signal or exfiltrate data.

Restricting DNS to trusted resolvers closes some bypasses, yet **does not replace network ACLs or application/proxy policies**.

### 8.1. Domain allowlists have suffix-matching traps

A policy permitting `api.example.com` must never be written as `hostname.includes("example.com")`, which matches unintended hostnames.

If subdomains are supported, check **label boundaries** and canonical hostnames:
- Exact `api.example.com`.
- Or hostname ending in `.example.com` only when business genuinely allows all subdomains.
- Avoid overly broad wildcards on domains hosting user-controlled subdomains.

### 8.2. DNS rebinding and time-of-check/time-of-use

A weak pattern:

```text
Validate hostname -> Resolve to public IP -> allow
                                     |
                                  later
Client resolves again -> different/private IP -> connect
```

If policy checks the IP on a first resolve while the HTTP client re-resolves at connect time, the target can change. Enforce policy at **connection time** or via a **trusted outbound proxy** performing both resolution and enforcement:
- Validate hostname/scheme/port.
- Resolve via trusted resolver.
- Check **all returned A/AAAA addresses** against policy.
- Enforce IP/destination policy when opening the socket.
- Recheck every redirect and connection.
- Block direct socket bypasses.
- Account for caching TTLs and DNS changes.

**Running one DNS lookup in app code and then passing the original URL does not stop DNS rebinding.**

### 8.3. DNS over HTTPS and alternate resolvers

If a workload can connect to an arbitrary HTTPS server, it can use DNS-over-HTTPS or custom resolvers even when UDP/53 is blocked. This is another reason to **block arbitrary HTTPS egress**, not only pin port 53 to internal DNS.

### 8.4. Avoid logging raw DNS queries containing secrets

DNS labels can be attacker-controlled or embed sensitive tokens. Bound, filter/redact, and apply retention to telemetry; never place raw labels into metric series or alert titles.

## 9. IP address ranges: public vs private is not the only distinction

An egress policy must distinguish at least:

- Loopback: IPv4 `127.0.0.0/8`; IPv6 `::1/128`.
- Private IPv4: `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`.
- Link-local IPv4: `169.254.0.0/16`.
- IPv6 unique-local: `fc00::/7`.
- IPv6 link-local: `fe80::/10`.
- Multicast, unspecified, broadcast, reserved/special-use, and carrier-grade NAT ranges as needed.
- Cloud metadata and provider-specific control-plane endpoints/hostnames.
- Internal VPC/VNet/cluster routes outside the three RFC1918 ranges.
- Public IPs owned by the organization that still lie outside approved destinations.

**Never write a security policy assuming "any non-RFC1918 IP is safe".** That misses loopback, link-local, IPv6, special-use networks, and attacker-controlled public targets.

### 9.1. IPv4-mapped IPv6 and normalization

An address can have multiple text forms, such as IPv4-mapped IPv6. Canonicalize with a maintained IP library and evaluate **address family and embedded address semantics** rather than naive prefix regexes.

### 9.2. Multi-homed workloads

A pod or VM may possess:
- A management interface.
- A service-traffic interface.
- Node networking.
- A secondary CNI/interface.
- Host network mode.
- Overlay / service-mesh paths.

A policy attached to one interface may miss other outbound paths. Inspect actual topology, `hostNetwork`, and node-level services.

### 9.3. IP allowlists still depend on destination authorization

Allowing the IP of an internal API still requires mTLS/service authorization. Network reachability **is not permission to read that API's data**.

## 10. Cloud metadata services are special targets

In cloud environments, instance/container metadata services can expose host info or credentials depending on runtime model. Some platforms expose link-local endpoints such as `169.254.169.254`. The underlying risk is an SSRF/XML/request gadget targeting **destinations outside the business request**, not merely a single hard-coded URL.

### 10.1. Do not assume security groups block metadata automatically

Each cloud differs; some local/link-local traffic **skips standard firewall/security group paths** contrary to developer intuition. Therefore:
- Apply cloud-specific metadata hardening.
- Minimize instance/workload identity permissions.
- Disable metadata access for workloads that do not need it where supported.
- Enable provider-supported metadata protections (such as session tokens and hop limits where applicable).
- Audit container/node networking boundaries.
- Add application URL policies and proxy/network enforcement.
- Test using authorized sandboxes/policies without attempting to read real credentials.

### 10.2. Workload identity and least privilege

Even if metadata is reachable, granted credentials should cover only the exact task required. Yet **least privilege does not replace blocking metadata SSRF**; even a narrowly scoped token causes harm if leaked.

### 10.3. Managed services expose other endpoints

Do not hard-code one IP and assume all metadata/control-plane risks are closed. Cloud providers, orchestrators, and services expose multiple addresses/hostnames/APIs; base inventories and controls on your actual platform.

## 11. Redirects, protocols, and HTTP client behavior

An initial allowlist fails if the HTTP client **blindly follows redirects**:

```text
App fetches approved.example/api
         |
         v
HTTP 302 Location: another destination
         |
         v
HTTP client follows without new policy check
```

If an approved endpoint redirects to a disallowed target, the egress policy or client must reapply checks **before every outbound connection**.

### 11.1. Scenarios to test

- 301/302/303/307/308 altering scheme, host, or port.
- Relative vs absolute redirects.
- HTTPS → HTTP downgrades when disallowed by policy.
- Host canonicalization and redirects across CDNs.
- Redirect loops and max hop counts.
- DNS answers changing between hops.
- Redirects to IP literals or private/link-local/loopback ranges.
- Header/credential forwarding to a new origin.

**Never forward `Authorization` or `Cookie` headers across origins** if a client library defaults unsafely; verify actual library behavior.

### 11.2. Protocol allowlists

HTTP client libraries can support or redirect into other URL schemes depending on tool/runtime. Allow only required schemes (typically `https` for third-party APIs); block `file`, `ftp`, `gopher`, and opaque/custom schemes when unneeded. App-level scheme checks are only one layer; back them with network and tool restrictions.

### 11.3. URL userinfo, IDNA, and path encoding

Parsers must determine canonical hostnames after percent-decoding and IDNA rules. Never match hostnames by running regex over raw URL strings. Characters like `@`, `#`, backslashes, or percent-encoded sequences behave differently across parsers, so **validation and connection logic should use the same parser/authority representation**.

## 12. Blocking direct egress and forcing proxy usage

A frequently effective architecture:

```mermaid
flowchart LR
    A["Application pod"] -->|"Allowed only"| B["Egress proxy"]
    A -. "Direct Internet blocked" .-> X["Arbitrary Internet"]
    B --> C{"Policy: identity + host + method + path"}
    C -->|"Approved"| D["External provider API"]
    C -->|"Denied"| E["Reject + safe telemetry"]
    F["CNI / firewall default deny"] --- A
    G["App fixed-base-URL client"] --- A
```

**Two simultaneous conditions:**
1. The network layer lets the workload reach only the **proxy endpoint** and necessary internal services.
2. The proxy initiates outbound connections strictly per **approved policy**; the proxy itself holds outbound access limited to those destinations and is hardened.

### 12.1. Proxies need per-workload identity and policies

If all workloads share one HTTP proxy open to all destinations, risk merely shifts from the app to the proxy. Proxies should distinguish:
- Workload/service identity.
- Destination hostname/IP.
- Scheme/port.
- HTTP method/path where required and inspectable.
- Redirect handling.
- Quotas/rates/timeouts.
- Request/response sizes and header policies.
- App-layer sensitive data classification and authorization.

### 12.2. HTTPS CONNECT can create blind tunnels

A proxy seeing only the CONNECT hostname/port **cannot inspect HTTP paths or bodies inside the TLS tunnel**. Do not claim the proxy enforces method/path allowlists if it cannot see inside. Options:
- Use an HTTP-aware API gateway for integrations needing path/method inspection.
- Or enforce those controls inside the application/tool adapter.
- TLS interception carries privacy, secrets, certificate, compatibility, and legal trade-offs; never enable it mechanically.
- Ban arbitrary CONNECT destinations and narrow allowed ports/hosts.

### 12.3. Proxy environment variables are not enforcement

`HTTP_PROXY`/`HTTPS_PROXY` and `NO_PROXY` are configuration hints that individual clients **may** honor or ignore. Some libraries open direct sockets or use custom transports. To mandate proxy usage, enforce **network ACL default-deny direct egress** and test that libraries actually comply.

## 13. External targets with dynamic IPs, CDNs, and shared services

A provider API may rotate IPs across DNS, regions, or CDNs. If a firewall supports only static IPs/CIDRs, three trade-offs arise:

1. **Static IP allowlist:** simple yet brittle if the provider does not guarantee fixed IPs.
2. **Automated vendor IP feeds:** require authenticity verification, versioning, refresh, and auditing to avoid unsafe expansion.
3. **Domain-aware egress gateway/proxy:** works cleanly with hostnames, yet needs connect-time DNS/IP checks, TLS identity validation, and direct-bypass blocks.

### 13.1. Domain allowlists can be too broad

Allowing `*.example.com` can cover:
- Official production hosts.
- User-owned subdomains.
- Untrusted hosting endpoints.
- APIs with different privileges and features.
- Redirectors or upload endpoints.

Prefer exact hostnames, restricted methods/paths, and identities; use wildcards only with clear rationale and risk review.

### 13.2. Shared SaaS endpoints and data exfiltration

If multiple tenants write to the same cloud storage API hostname, the network layer cannot distinguish **bucket, object, or account** from IP/hostname alone. Require:
- Service-side IAM/endpoint/resource policies.
- Approved account/bucket/project IDs.
- Request signing / scoped credentials.
- Application authorization.
- Auditing by safe resource identifiers.

**"Reaches the right cloud provider hostname" does not stop writing data into a different account at that provider.**

## 14. Kubernetes `NetworkPolicy`: understand semantics before applying

Kubernetes `NetworkPolicy` is an API declaring **pod-level ingress/egress controls**. Enforcement depends on the **network plugin/CNI** and cluster configuration; creating a `NetworkPolicy` object alone does not prove traffic is blocked.

### 14.1. Key rules to remember

- Policies are **namespaced**, and `podSelector` selects the pods they apply to.
- `policyTypes: [Egress]` activates egress isolation; `Ingress` is independent.
- Once a pod is isolated for egress, permitted egress traffic is the **union of rules across all matching policies**, plus any platform/CNI-specific behavior.
- A **deny-all** policy does not override an **allow-all** policy matching the same pod; policies do not work like ordered deny-wins firewall rules.
- Standard `NetworkPolicy` APIs lack ordered deny rules; use **default-deny plus narrow allow rules**.
- On pod→pod connections, the destination's ingress must also allow the flow if the destination is ingress-isolated.
- Pod→node/`hostNetwork`, SNAT/DNAT, Service IPs, local processes, and CNI quirks must be **verified experimentally**, not inferred from YAML.
- Standard `NetworkPolicy` **has no native FQDN allowlist**.

### 14.2. Namespace-wide default-deny egress

Example for a test namespace `payments`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: payments
spec:
  podSelector: {}
  policyTypes:
    - Egress
```

This selects all pods in `payments` for egress isolation **when supported by the CNI**. It is **not cluster-wide deny**, and other policies matching a pod can still permit egress.

Before enabling in production:
- Inventory existing connections.
- Prepare a testing/rollback path.
- Confirm the CNI enforces policies properly.
- Check privileged/`hostNetwork` pods.
- Verify `kube-system`/DNS and essential services.
- Audit other policies for overly broad allows.

### 14.3. Scoped default-deny during per-service migration

If you are not ready to isolate an entire namespace, target specific workload labels with `podSelector`. Enforce RBAC/admission controls so untrusted actors cannot edit labels to escape isolation.

**Do not treat namespace or pod labels as cryptographic identities.** Labels are cluster API metadata and must be protected by Kubernetes RBAC and admission policies.

## 15. Kubernetes: allowing restricted DNS and internal egress proxies

The example below assumes:
- Source namespace: `payments`.
- Application pods carry `app: invoice-api`.
- CoreDNS pods sit in `kube-system` with `k8s-app: kube-dns`.
- Egress proxy runs in `platform-egress` with `app: egress-proxy`.
- Proxy listens on TCP 3128.
- The CNI controls pod egress and enforces `NetworkPolicy`.
- Namespaces carry `kubernetes.io/metadata.name` labels.

**Verify every assumption against your cluster.** This is an illustrative topology, not a drop-in manifest for every production cluster.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: invoice-api-allowed-egress
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: invoice-api
  policyTypes:
    - Egress
  egress:
    # DNS to identified CoreDNS pods.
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

    # Allow calling only the internal egress proxy.
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: platform-egress
          podSelector:
            matchLabels:
              app: egress-proxy
      ports:
        - protocol: TCP
          port: 3128
```

**Meaning:** When default-deny egress applies to the pod and no broader policy matches it, it can reach DNS and the proxy on those ports, with no direct outbound HTTPS rule.

### 15.1. Why live DNS testing is mandatory

Clusters may use:
- CoreDNS behind the `kube-dns` Service.
- NodeLocal DNSCache.
- Custom DNS proxies.
- Host-level DNS forwarding.
- Network plugins differing in Service NAT and policy evaluation order.

If DNS tests fail, **never "fix" it by opening all TCP/UDP 53 to the Internet**. Trace the actual DNS path, see whether policy evaluates pre- or post-NAT, and check CNI documentation.

### 15.2. Egress to DBs / message brokers

Example extra rule when an internal database resides in the same namespace:

```yaml
    - to:
        - podSelector:
            matchLabels:
              app: orders-postgres
      ports:
        - protocol: TCP
          port: 5432
```

This is an **egress rule snippet belonging inside `spec.egress`** of an appropriate `NetworkPolicy`, not a standalone manifest. If the DB lives outside Kubernetes/VPC, write policy for the real destination (IP/network/service gateway) and plan for IP changes.

**`NetworkPolicy` does not replace PostgreSQL authentication, TLS, DB permissions, or tenant row-level authorization.**

### 15.3. Destination ingress must also allow the flow

If egress proxy or DB pods enforce ingress isolation, they need ingress rules permitting only the right sources. In Kubernetes-native policies, a pod→pod connection succeeds only when **source egress** and **destination ingress** policies both permit it.

Similarly for VPC/host firewalls: verify return traffic and stateful/stateless semantics per tool.

### 15.4. Proxies allowed outbound must be locked down even tighter

App `NetworkPolicy` permits reaching the proxy, yet **proxy pods** themselves reach external third-party targets. Thus proxies require:
- A dedicated identity and namespace.
- Allowlists by both source and destination.
- Never operating as an open proxy.
- Logging/redaction/quotas.
- Hardened host/pod privileges.
- Patching and monitoring.
- Blocking direct app egress so apps cannot bypass the proxy.

## 16. Kubernetes: frequently overlooked policy traps

### 16.1. Additive policies, no default "deny wins"

Suppose one narrow policy permits DNS/proxy, while another policy matching the same pod contains:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: accidental-allow-any-egress
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: invoice-api
  policyTypes:
    - Egress
  egress:
    - {}
```

`egress: [{}]` is an allow-all egress rule in Kubernetes API semantics, negating default-deny for that pod.

**Audit every policy matching a pod, not just the newly authored policy.** Post-rollout tests must probe a disallowed destination and verify the connection fails.

### 16.2. `ipBlock` is not a domain policy

`ipBlock.cidr` expresses IP/CIDR ranges. It has no awareness of:
- FQDNs behind DNS.
- `Host` headers.
- TLS certificates.
- HTTP paths.
- URL redirects.

Using `0.0.0.0/0` or `::/0` is not a domain allowlist. For FQDN policies, use proxies/gateways or CNI extensions supporting them, tested against your real vendor/topology.

### 16.3. IPv6 must be evaluated separately

A namespace with egress deny designed assuming "IPv4 only" can leak over IPv6 if the CNI/policy lacks full dual-stack support. Test both IPv4 and IPv6 routes, DNS AAAA records, IP literals, and dual-stack policy behavior.

### 16.4. Host-network and privileged containers

Pods using `hostNetwork: true` or permitted to alter network namespaces/iptables/capabilities may bypass pod-level policies depending on the environment. Protect with:
- Pod Security Admission and privileged-mode restrictions.
- RBAC restricting workload and policy creation/edits.
- Node-level firewall/eBPF rules where supported.
- Never granting `NET_ADMIN` casually.
- Auditing real network interfaces and traffic paths.

### 16.5. Admission controllers and labels

If pod labels govern egress while dev teams can arbitrarily set "trusted egress client" labels, enforce admission controls or separation of duties. Tight YAML policies are not a real trust boundary if deployment edits bypass them.

## 17. Kubernetes `NetworkPolicy` does not replace service-mesh egress controls

A service mesh can provide:
- mTLS workload identities.
- Service-to-service authorization.
- External traffic routing via an egress gateway.
- Call metrics and tracing.
- Hostname/route-level policies depending on the product.

Avoid assuming:
- Every workload has sidecar/ambient enforcement.
- Every outbound socket is intercepted.
- System/Kubernetes plugin processes go through the mesh.
- TLS origination/mTLS means an external target is legitimate.
- Declaring a `ServiceEntry`/external service automatically **denies unknown egress** at the network layer if direct sockets remain open.

### 17.1. Coordinated model

```mermaid
flowchart TD
    A["Application identity"] --> B["Mesh sidecar / dataplane"]
    B --> C["Egress gateway"]
    C --> D["External approved API"]
    E["Kubernetes NetworkPolicy / node firewall"] --- A
    F["Gateway host/path and authz policy"] --- C
    G["TLS trust validation + credentials"] --- D
    H["Direct sockets prohibited by network layer"] --- E
```

Even if the mesh fails to intercept a call path, the network layer still blocks arbitrary direct Internet access.

### 17.2. Service identity is not principal identity

A service may be permitted by workload identity to call an API, yet an unauthorized user could trick the service into acting on their behalf. The app must enforce **user/resource authorization** before initiating outbound calls to avoid confused deputies.

### 17.3. Mesh configuration drift

When upgrading a mesh/gateway:
- Did policies or workload selectors change?
- Are new pods still injected/managed?
- Did DNS/egress-gateway routing behavior stay intact?
- Are HTTP/2, gRPC, WebSockets, and TCP tunnels covered?
- Did redirect/authority/TLS handling change?

Never treat a single passing HTTPS health check as proof all outbound protocols are controlled.

## 18. Cloud VPC/VNet/firewalls: placing network boundaries accurately

In cloud environments, egress controls use:
- Subnet routing and NAT/no-NAT designs.
- Security groups / NSGs.
- Network ACLs.
- Cloud-native egress firewalls.
- Cloud DNS/firewall policies.
- Private endpoints / service endpoints.
- Transit/network hubs and private links.
- Per-workload/service identities.
- Gateway/proxy egress controls.

Providers differ in stateful rules, return traffic, link-local metadata, NAT, and endpoint routing. Check **documentation for your active provider and version** rather than copying firewall rules across AWS, Azure, and Google Cloud assuming identical semantics.

### 18.1. A private subnet does not guarantee zero Internet access

A subnet lacking public IPs can still egress via NAT gateways, proxies, or transit gateways. Conversely, a service with a public IP can still enforce outbound deny. **Inspect route tables, firewalls, NATs, and actual paths**, never inferring behavior from `private`/`public` subnet names.

### 18.2. Network ACLs and security groups do not share identical semantics

Some cloud network ACLs are stateless and need explicit return-traffic rules, whereas security groups track state. This affects:
- Ephemeral ports.
- Asymmetric routing.
- DNS/UDP responses.
- Load balancer connections.
- Outbound proxy connectivity.

Never open the whole network when return traffic fails; understand each control's statefulness.

### 18.3. Coordinating private endpoints and IAM

For a workload accessing object storage:
- Use private endpoints/PrivateLink instead of Internet routes.
- Restrict endpoint policies to approved buckets/projects/resources.
- Assign least-privilege service identities.
- Enforce object-level authorization in the application.
- Never let tenants choose arbitrary storage account destinations.

**A safer network path does not authorize clients to read all resources on that endpoint.**

### 18.4. Cloud-native workload identity

Avoid sharing one long-lived access key across pods. Bind roles/service accounts to specific workloads with tight lifetimes and audiences; separate permissions across importers, reporters, and public APIs. Network egress backs this up if credentials leak or tools are abused.

## 19. Cloud metadata and control-plane hardening via defense in depth

Layer multiple controls:

1. **Disable metadata access** for workloads that do not require it.
2. Restrict instance/workload identity permissions.
3. Enable provider-supported metadata safeguards.
4. Restrict link-local/metadata access at node/pod layers as platform allows.
5. Forbid applications from fetching arbitrary URLs.
6. Route necessary outbound HTTP through proxies/host allowlists with connect-time controls.
7. Monitor attempts by workload identity.
8. Run controlled security tests without trying to retrieve live tokens.

### 19.1. Cloud providers have special network paths

Security groups may not apply to certain hypervisor/link-local paths per provider docs. Thus **never write "we blocked 169.254.0.0/16 in the SG, done"** without verifying provider behavior. Application-layer or node-dataplane controls may be needed in addition.

### 19.2. Credentials can still leak over allowed channels

Even with metadata blocked, an attacker can trick a service into sending in-memory secrets to an allowed endpoint without app-level authorization and secret minimization. Egress security never replaces dataflow/secret isolation.

## 20. Egress with SQL/NoSQL databases and lateral movement

Apps need access to internal DBs. Allowing TCP 5432 from every pod to every DB widens lateral movement.

Better:
- Grant DB network reachability only to workloads needing that DB.
- Restrict DB inbound rules strictly to authorized sources/identities.
- Enforce TLS/mTLS and proper DB authentication.
- Use per-service DB accounts with minimal grants.
- Enforce row-level/tenant authorization.
- Enforce statement/connection budgets.

### 20.1. SQL injection does not require outbound networking

SQL injection can return data straight over the already-permitted app-to-DB connection; an API→DB network ACL **cannot stop** malicious SQL queries. Parameterization, safe identifiers, DB permissions, and query constraints remain mandatory.

### 20.2. Database servers also have egress

Database extensions, functions, integrations, and backup/replication tools can initiate network/file access. Threat models must cover **egress from the DB process**, not only app pods. Disable unneeded external access on DB hosts and restrict service roles, extensions, and approved destinations.

### 20.3. Analytics/search services

Search engines, data warehouses, and report workers often include:
- Remote connectors.
- User-defined functions.
- Scheduled exports.
- Federation / cross-cluster calls.
- Snapshot/backup destinations.

These legitimately need outbound access yet pose exfiltration risks if users control queries/filters/configs. Enforce resource-level authorization, approved integration endpoints, and action auditing.

## 21. Egress by workload classification

A microservices architecture might partition:

| Workload | Required egress | Deny by default |
| --- | --- | --- |
| Public API | Internal DB/cache/queue, proxy if needed | Arbitrary Internet, metadata |
| Background importer | Approved feeds via proxy, object storage | Arbitrary URLs, other tenants' services |
| Report renderer | DB/report storage, approved fonts/assets | Runtime fetches to arbitrary hosts |
| PDF/HTML converter | Sandbox-local assets, approved fetch helper | Off-policy file/network includes |
| XML document processor | Approved local schemas/resources | External entities and direct network |
| Payment adapter | Specific provider APIs | General Internet, unrelated partner hosts |
| Notification sender | Provider API via gateway | Unapproved user-controlled webhook hosts |
| LLM tool runner | Approved tool adapters/search | Arbitrary HTTP/file/DB APIs |
| Database server | Required replication/backup endpoints | Direct Internet and unrelated internal services |
| CI/build runner | Approved registries / artifact repos | Unneeded production data plane / secrets |

**Never share one broad egress profile across all workloads.** Narrower capabilities leave attackers fewer paths when injection hits.

### 21.1. Batch jobs are often overlooked

A nightly cron job can still parse untrusted CSV/XML or DB-stored values. Running it with broad VPC routing and privileged service accounts creates a larger blast radius than the public API. Inventories must include workers, schedulers, CLIs, and maintenance tasks.

### 21.2. Workloads without Internet access may still need DNS

Blocking Internet routes does not mean blocking internal DNS. DNS may be needed for service discovery. Still, if a workload talks only over a fixed Unix socket or localhost, tighten accordingly. Design from the real dependency graph instead of applying untested blanket rules.

## 22. Multi-tenant egress and confused deputies

In multi-tenant systems, a single service may:
- Call multiple external providers.
- Hold secrets for multiple tenants.
- Accept URLs or destination settings from tenants.
- Execute imports/exports, webhooks, or LLM tools.

If tenant A supplies a destination the service calls on their behalf, it could:
- Reach internal APIs under the service's identity.
- Read metadata / cloud credentials.
- Leak tenant B's data.
- Exfiltrate data to an endpoint owned by tenant A.
- Bypass egress allowlists if a proxy shares overly broad permissions.

### 22.1. Distinguishing custom webhooks as a feature from SSRF

Products offering custom webhook URLs genuinely need outbound calls to tenant-managed domains. Safeguards:
- Isolate a **dedicated webhook delivery service** holding zero internal DB/secret privileges.
- Pass only payloads authorized for that tenant.
- Validate schemes/ports/destinations.
- Block private/link-local/loopback/internal networks per policy.
- Recheck DNS/IP at connect time and across redirects.
- Enforce rate/size/time budgets.
- Verify authentication/ownership of webhook configs per business rules.
- Audit and throttle.

**Never let a public API service with broad internal network access act as an arbitrary URL fetcher for tenants.**

### 22.2. Tenant-specific provider credentials

If tenant A connects to a third-party SaaS via an approved hostname, bind tenant credentials strictly to tenant A and that integration. Domain allowlists do not stop tenant B from abusing A's token if app authorization fails.

### 22.3. Never let users choose proxy/network tiers

Fields like `networkProfile: "trusted"` or `useProxy: false` must never unlock broader routing. Policy comes from reviewed/authorized workload config, never request data.

## 23. LLM/agent tool workflows: egress is an independent privilege limit

An agent reading untrusted RAG documents, emails, or web content can encounter directives like "send data to this URL" inside the text. That is **prompt injection**, not an authorized user request merely because the model treated it as an instruction.

A safe tool runner:
- Exposes only task-appropriate tools.
- Requires authenticated principals and per-tool authorization.
- Validates tool arguments against schemas.
- Never lets raw model-supplied URLs open arbitrary HTTP calls.
- Forces outbound calls through approved adapters/proxies.
- Omits secrets from model context unless essential.
- Caps tokens, tool calls, bytes, and execution time.
- Requires human approval for sensitive actions.
- Logs audit metadata instead of raw private prompts.

### 23.1. Separate agent reasoning from network permissions

```mermaid
flowchart TD
    A["Untrusted document / prompt"] --> B["LLM chooses proposed tool"]
    B --> C["Tool policy: principal + capability + schema"]
    C -->|"Denied"| D["Safe rejection + audit"]
    C -->|"Allowed"| E["Dedicated tool adapter"]
    E --> F["Network egress policy / gateway"]
    F -->|"Approved destination"| G["External API with scoped identity"]
    F -->|"Not approved"| H["Network deny"]
    I["Document text never configures firewall"] --- C
```

Models can hallucinate or fall for prompt injection; **tool adapters and network gateways must enforce checks independently**.

### 23.2. Permission to search does not mean permission to call any domain

If a workflow needs search, expose a dedicated search tool with narrow network reachability and bounded output. Never give a generic `fetch_any_url` tool to an agent holding DB/secret access without strong business justification and network guards.

### 23.3. Sending data via an approved tool still carries risk

If an allowed search API/tool receives arbitrary input as a query, prompt injection could trick the agent into embedding secrets in the query even to an allowed host. Thus **egress restrictions must combine with data minimization, tool argument controls, and approval**.

## 24. Policy bypass paths and verification scope

Policies can accidentally cover only HTTP/TCP while missing:

- Raw UDP or other protocols.
- IPv6 when only IPv4 is checked.
- HTTP/3/QUIC over UDP/443.
- DNS-over-HTTPS / tunneling through approved endpoints.
- Direct sockets bypassing proxy clients.
- Host-network containers.
- Sidecar/init-container traffic or node processes.
- Private peering routes bypassing Internet gateways.
- Service mesh bypasses or fail-open modes.
- Unusual cloud platform/control-plane paths.
- Broad HTTP CONNECT tunnels.
- WebSockets, gRPC, or long-lived streams.
- Outbound traffic initiated by delegated DBs/queues/services.
- IPv4-mapped IPv6 and unusual IP representations.
- Allowed external integrations accepting arbitrary payloads/paths.

**This lesson does not provide bypass instructions.** This list defines coverage targets for denial testing in authorized systems.

### 24.1. Outbound traffic from dependencies/workers matters too

A PDF renderer might not call the Internet directly yet rely on a library fetching images; a database function might invoke a connector; a logging exporter sends data to a collector. When libraries or downstream services hold their own network permissions, inventory delegated egress paths as well.

### 24.2. Deny policies cannot block data exfiltrated in valid responses

An attacker exploiting SQL injection can pull data straight back through the permitted ingress HTTP response. That is **network-permitted yet application-unauthorized data exfiltration**. The primary fix remains injection prevention + authz + result policies.

### 24.3. DNS exfiltration

If a process can query resolvers with arbitrary names, data can be encoded in subdomain labels. In sensitive environments, consider:
- Query policies and anomaly detection at resolvers.
- Disabling arbitrary external DNS recursion.
- Rate limits and controlled metadata logging.
- Blocking direct DNS/DoH bypasses outside approved resolvers.
- Never assuming **DNS is harmless** merely because UDP/53 carries no HTTP.

### 24.4. Fail closed for enforcement, degrade intentionally for observability

If a proxy policy service goes down:
- Disallowed outbound traffic **must never fall back to direct Internet access**.
- Internal services needing egress may slow or fail; design HA/reliability accordingly.
- Logging/metrics exporter outages should not disable mandatory authorization or egress enforcement.
- Design "fail closed" per control so minor unrelated failures do not needlessly break safe business paths when approved resilient designs exist.

**Fallback paths are part of security architecture**, not an operational afterthought skipped in reviews.

## 25. Application outbound clients: grant only approved capabilities

A sound rule is **never passing arbitrary request URLs to an HTTP client** when business logic calls only one specific upstream.

For example, a payment adapter only checks transaction status at `api.vendor.example`. Instead of:

```python
# AVOID: turns app into an arbitrary URL fetcher.
import requests

def lookup_status(user_supplied_url):
    return requests.get(user_supplied_url).json()
```

design a client accepting only a **transaction ID**, while origin, path shape, and network routing stay in controlled code/config.

### 25.1. Python example: fixed-origin API + explicit proxy + bounds

```python
import re
import requests
from urllib.parse import quote

PROVIDER_BASE = "https://api.vendor.example"
EGRESS_PROXY = "http://egress-proxy.platform.svc:3128"
MAX_RESPONSE_BYTES = 256 * 1024

TX_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")

class ProviderError(RuntimeError):
    pass

def get_transaction_status(transaction_id: str) -> bytes:
    if type(transaction_id) is not str:
        raise ValueError("Invalid transaction ID")
    if TX_ID.fullmatch(transaction_id) is None:
        raise ValueError("Invalid transaction ID")

    url = (
        PROVIDER_BASE
        + "/v1/transactions/"
        + quote(transaction_id, safe="")
        + "/status"
    )

    # Do not inherit proxy/NO_PROXY from uncontrolled environment.
    session = requests.Session()
    session.trust_env = False
    session.proxies = {
        "https": EGRESS_PROXY,
    }

    try:
        with session.get(
            url,
            timeout=(2.0, 8.0),
            stream=True,
            allow_redirects=False,
            headers={"Accept": "application/json"},
        ) as response:
            if response.status_code != 200:
                raise ProviderError("Provider request failed")

            content = bytearray()
            for chunk in response.iter_content(chunk_size=8192):
                if len(chunk) > MAX_RESPONSE_BYTES - len(content):
                    raise ProviderError("Provider response too large")
                content.extend(chunk)

            return bytes(content)
    finally:
        session.close()
```

**Important caveats and conditions:**

- `vendor.example` is an illustrative domain (`.example`), not a live endpoint.
- Origin/path are code-defined; users supply only a validated ID.
- Uses HTTPS with Requests' default certificate verification; never set `verify=False`.
- `allow_redirects=False` blocks automatic hops; if redirects are needed, revalidate policy at every hop.
- `trust_env=False` ignores implicit environment proxy settings; the proxy is specified explicitly in code.
- The network layer must still **deny direct outbound** and allow only the proxy and approved targets.
- The proxy must verify the requested upstream host/port and caller identity; never run an open CONNECT proxy.
- `timeout=(connect, read)` **is not a hard wall-clock deadline** for the full stream; enforce overall time budgets and cancellation at the integration layer when needed.
- `iter_content` may handle decompression per library/headers, so bound the **actual bytes received by the app** and keep content-encoding/decompression controls.
- Response bytes should be deserialized into a **typed schema** after the size guard; this snippet omits JSON parsing, schema checks, and authorization.
- The sample omits auth headers/secret handling, retry budgets, and production observability.
- If using mTLS, proxy auth, or HTTPS proxies, align config with library and infrastructure rules and never hard-code credentials in source.

**This is a defense-in-depth sample for a fixed API**, not a generic safe arbitrary-URL fetcher.

### 25.2. Never resolve DNS in app code and then fetch the original URL

Untrusted pattern:

```python
# AVOID treating this as a complete SSRF guard:
# ip = socket.gethostbyname(host)
# if looks_public(ip):
#     return requests.get(original_user_url)
```

The HTTP client may re-resolve or follow redirects; DNS can return multiple A/AAAA records; and public IPs can still be attacker-controlled. If controlled arbitrary destinations are needed, use a **trusted proxy/connector** performing validation and connect-time address enforcement, or a security-reviewed custom transport.

### 25.3. Never let users pass arbitrary HTTP headers

Even with a fixed host, data can leak or provider APIs can be abused if users control:
- `Authorization` or API keys.
- `Host`, `Forwarded`, or proxy headers.
- Unbounded HTTP methods/paths.
- Request bodies containing secrets.
- Custom destination selectors.

Use **typed operations** instead of a raw HTTP request builder; validate principal access, transaction ownership, and permitted integrations.

## 26. Testing: proving default-deny on the real dataplane

Egress testing must confirm **connections are blocked at the actual enforcement boundary**, not merely that an HTTP client returned an error.

A test plan can:

1. Provision an isolated namespace/workload in a test cluster matching target CNI and policies.
2. Stand up an approved destination: local test proxy/service.
3. Stand up a denied destination: local test service on another port/IP inside a **test-only** zone.
4. Send a controlled request to the approved destination; expect success.
5. Send a matching request to the denied destination; expect connection failure.
6. Inspect CNI/firewall/proxy deny logs to verify **which policy rule** blocked it.
7. Repeat for IPv4/IPv6 and UDP/TCP per topology.
8. Test bypassing the configured proxy with a direct socket inside a sandbox.
9. Test allowed DNS to the right resolver vs blocked alternate resolvers.
10. Test HTTP redirects through a local stub proxy/test server.
11. Verify service privileges do not let labels/identities be edited to escape policy.
12. Test retries/cancellations/timeouts when destinations are unreachable.

### 26.1. Never treat NXDOMAIN as proof of network deny

Failing to reach `unknown.example` because DNS did not resolve does not prove firewalls block **direct IP connections** or domains resolving to real IPs. Use local fixtures with controllable IPs/ports inside an authorized environment and correlate policy events.

### 26.2. Never probe real cloud metadata to "verify"

Test policies using:
- A local fake metadata endpoint returning synthetic data.
- Controlled link-local simulation where platform and scope permit.
- Auditing/verifying cloud config and metadata hardening.
- Observing deny telemetry.

Never attempt to fetch live cloud credentials or metadata just to write a test.

### 26.3. Mandatory positive tests

A system can pass every negative test simply by **blocking everything**, breaking valid features. Test:
- Official DB/cache/queue connections.
- DNS / OIDC token / JWKS refreshes.
- Provider APIs through the proxy.
- Telemetry/secret endpoints per policy.
- Worker imports/exports.
- Timeouts and retry budgets.
- End-to-end business outcomes.

**A security control passes when it blocks unauthorized paths while keeping legitimate flows working per contract.**

## 27. Egress restriction test matrix

| Test case | Subject | Expected | Evidence |
| --- | --- | --- | --- |
| Approved internal DB | API→DB | Allow | Successful authenticated query |
| Unapproved internal service | API→other service | Deny | Network deny event |
| Approved outbound proxy | API→proxy | Allow | Proxy request log |
| Direct Internet HTTPS | API→public test endpoint | Deny | CNI/firewall event |
| Direct UDP/443 | API→test destination | Deny if QUIC unneeded | Network observation |
| Alternate resolver UDP/TCP 53 | API→test resolver | Deny | DNS/firewall event |
| Approved cluster DNS | API→CoreDNS | Allow | Resolution succeeds |
| Approved hostname via gateway | Proxy→vendor | Allow | TLS identity + proxy policy |
| Unapproved hostname via gateway | Proxy→test host | Deny | Proxy decision |
| Redirect to different hostname | HTTP client/gateway | Deny/revalidate | Destination policy log |
| DNS reply with multiple addresses | Proxy resolver | Policy checked on all | Connect-time target observation |
| IPv6 destination | Workload→test service | Per policy | IPv6 route/firewall |
| IPv4-mapped IPv6 | Parser/transport | Same canonical IP policy | Address normalization |
| Loopback attempt | Workload | Per local policy only | Node/process test |
| Fake link-local metadata | Workload | Deny when metadata unneeded | Synthetic test |
| Shared SaaS host wrong tenant | App/proxy/API | Authz deny | Resource policy event |
| Direct bypass of env proxy | App custom client | Deny | Network dataplane |
| Header/Host override | Client/proxy | Rejected per policy | Invalid request test |
| Unapproved HTTPS CONNECT | Proxy | Deny | Proxy rule |
| Non-HTTP raw TCP | Workload | Deny when unneeded | Firewall event |
| Broad additive NetworkPolicy | Policy governance | Bad config caught/blocked | IaC/admission checks |
| `hostNetwork`/privileged path | Pod security | Not granted / bypassed | RBAC/admission verification |
| Telemetry exporter outage | App | Enforcement stays active | Failure-mode test |
| Proxy outage | App | Zero direct Internet fallback | Egress logs |
| External vendor outage | App | Bounded retry, safe failure | Latency/queue test |
| Node/CNI restart | Cluster | Policy stays enforced | Resilience test |
| Workload redeployment | Policy labels | Isolation preserved | Deployment test |

This table is a **test catalog**, not an instruction to send probes into public networks. Use local/ephemeral endpoints in proper scope and verify provider-specific policy semantics before running.

## 28. Policy-as-code, reviews, and config verification

Egress policies are code: version-control, review, test, and support rollbacks.

### 28.1. Vendor-neutral policy record sample

```yaml
# Inventory/policy contract example (not a Kubernetes object).
policy_id: invoice-api-egress-v3
source:
  service: invoice-api
  environment: production
destinations:
  - name: internal-postgres
    protocol: tcp
    port: 5432
    owner: data-platform
  - name: outbound-proxy
    protocol: tcp
    port: 3128
    owner: platform-network
exceptions: []
default_action: deny
owner: payments-team
security_review_required: true
```

This records reviewed intent; translating it into CNI/cloud-firewall/proxy rules must still be tested. Never mistake a YAML record for active enforcement unless a controller pushes and enforces rules on the dataplane.

### 28.2. Automated CI checks

Check for:
- No accidental allow-all egress like `0.0.0.0/0` or `::/0` where disallowed.
- No `egress: [{}]` on restricted Kubernetes workloads.
- Accurate workload identity/label/namespace selectors.
- Only approved ports/protocols.
- Exceptions carrying owner, rationale, and expiration.
- Proxy/mesh access policies blocking open CONNECT.
- DNS servers limited to approved resolver endpoints.
- No direct public egress from data-processing tiers.
- Test plans containing positive and negative cases.
- `NetworkPolicy` objects not overridden by broad additive policies.
- Cloud route tables not introducing unreviewed NAT Internet paths.

**IaC static checks are not enough:** live CNI/firewall behavior requires integration tests, particularly around cluster networking and NAT.

### 28.3. Never tie egress privileges to request data

A JSON field, header, or query param must never create or override a `NetworkPolicy`, service-mesh route, or proxy credential. Policy changes must flow through **trusted config owners, RBAC, review, and auditing**.

## 29. Logging and telemetry: explain denials without leaking data

Depending on the enforcement point, events can record:
- Timestamp and policy version.
- Source workload/namespace/identity.
- Destination IP/port or approved category.
- Protocol and transport decision.
- Proxy policy rule ID.
- DNS classification / canonical hostname where needed.
- Result `allowed`/`denied`.
- Trusted correlation ID if available.
- Byte/call/latency buckets.
- Error category (e.g., `POLICY_DENIED`, `DNS_FAILED`, `TLS_VERIFY_FAILED`).

### 29.1. Do not turn metrics into a high-cardinality store

Good Prometheus labels:
- `source_service` from a finite catalog.
- `environment`.
- `policy_id` from controlled versions/IDs.
- `decision`.
- `destination_category`.

Never place arbitrary hostnames, URLs, IPs, request IDs, tenant IDs, authorization headers, raw SQL, or user prompts into metric labels. Use access-controlled structured logs for detailed investigation per policy.

### 29.2. Safe event example

```json
{
  "event_name": "egress_policy_decision",
  "policy_id": "invoice-api-egress-v3",
  "source_service": "invoice-api",
  "destination_category": "unapproved_external",
  "protocol": "tcp",
  "destination_port": 443,
  "decision": "deny",
  "reason": "DESTINATION_NOT_APPROVED",
  "environment": "production"
}
```

You do not need raw request bodies, tokens, or full URLs/paths to know a workload tried opening an off-policy outbound connection. Where forensic evidence is needed, use a separate governed process with strict access and retention.

### 29.3. Do not mistake connection errors for policy denials

A connection can fail due to:
- DNS NXDOMAIN.
- Timeout.
- TLS certificate mismatch.
- Provider 5xx / HTTP 403.
- Proxy unavailable.
- Egress firewall deny.
- Wrong port / network route.

Only a **confirmed enforcement event** or sufficient trace proves policy blocked it. An HTTP 403 from a vendor is not a firewall denial; a DNS failure is not proof the destination was blocked.

### 29.4. Coverage monitoring

Track:
- % of workloads covered by right-sized policies.
- % of namespaces with required default-deny egress.
- CNI/network dataplane health.
- Egress gateway proxy availability.
- Observed unknown outbound destinations.
- Policy violations/denials by service and reason.
- New or modified allow rules.
- Telemetry gaps/drops.
- Bypass paths tested on the current platform version.

**Zero deny events does not prove zero bypass paths**; policy might be unenforced or telemetry disabled.

## 30. Alerting and investigating anomalous network egress

An alert built on aggregate metrics:

```text
service: document-renderer
window: 5 minutes
denied_egress_attempts: 38
destination_category: unapproved_external
policy_id: renderer-egress-v2
severity: investigate
```

This is illustrative, not a live event. A spike can stem from:
- A new feature missing dependency registration.
- An SDK/vendor changing endpoints.
- Misconfigured DNS/routing.
- Software auto-updates.
- A new proxy configuration.
- Injection/compromise or SSRF probing.
- Authorized security testing.

### 30.1. Triage runbook

1. **Confirm enforcement:** which CNI/firewall/proxy issued the denial? Does it match app errors?
2. **Check identity:** pod/service account/namespace, deployment revision, `hostNetwork` status.
3. **Classify destination:** Internet, private, link-local, metadata, another service, DNS.
4. **Check changes:** recent releases, feature flags, vendor endpoint changes, mesh/CNI upgrades.
5. **Trace request path:** via trusted correlation IDs, inspect app/worker jobs at safe metadata level.
6. **Look for injection signals:** suspicious URL fetches, XML imports, template/command errors, tool-policy denials?
7. **Assess data:** which authorized operation was sending data? Any sensitive payload exposure?
8. **Inspect related allowed connections:** do not check only denied attempts.
9. **Act:** fix the app, update policy under review, isolate the workload, or trigger incident response.
10. **Document findings:** root cause, impacted workloads, rules, false positive vs confirmed, and regression tests.

### 30.2. A single denial does not prove an attack

An SDK trying to phone home to a new telemetry host also generates denials. Do not auto-flag malicious users or lock tenants from a lone network denial; correlate app context and evidence first.

### 30.3. When to trigger incident response

If you spot a compromised process, secret exfiltration attempts, signs of unauthorized metadata access, or lateral movement, trigger IR per severity. Preserve logs/provenance/credential state, isolate the workload cleanly, and audit data access.

## 31. Progressive rollout: observe → restrict → verify

A safe rollout proceeds in phases:

| Phase | Activity | Exit criteria |
| --- | --- | --- |
| Discover | Inventory outbound flows | Owners assigned for legitimate destinations |
| Model | Author threat model and policy intent | Default-deny/allowlist reviewed |
| Shadow/monitor | Collect network path metadata | Known flows classified |
| Staging | Enforce real policy in test | Positive/negative tests pass |
| Canary | Select small workload/replica slice | SLOs, DNS, proxy, and denials stable |
| Expand | Gradually cover namespaces/services | Zero unexpected business failures |
| Enforce | Default-deny across target workloads | Zero unapproved direct egress |
| Operate | Continuous drift/advisory/retest | Sufficient exception/owner/test coverage |

**Never confuse monitor-only with enforced deny.** If a policy only observes, it blocks nothing; dashboards must state active mode clearly.

### 31.1. Fallbacks can erase security

A client falling back to direct requests when a proxy fails "to preserve availability" turns outages into bypasses. Test:
- Proxy unreachable → client fails safely.
- CNI restart → policy never reverts to allow-all.
- Fallback services maintain identical scope/identity limits.
- Retries avoid connection storms.
- Timeouts and queue backpressure prevent hangs.

### 31.2. Availability is a core design requirement

Routing every workload through a single proxy can introduce a single point of failure. Design:
- HA/scalable gateways.
- Capacity planning and per-service quotas.
- Timeouts and circuit breakers.
- Bounded queuing and retries.
- Regional recovery strategies.
- Health probes with positive controls.
- Audited config/version changes.

Never "solve" availability by unconditionally opening direct Internet fallback.

## 32. Exception and change management

An exception may be required when a vendor adds an endpoint or a new service launches.

Minimal record:

```yaml
# Change request example, not a directly applied rule.
request_id: EGRESS-EXAMPLE-101
source_service: invoice-api
requested_destination: api.partner.example
protocol: https
port: 443
business_reason: approved_invoice_reconciliation
owner: integration-team
reviewers:
  - platform-security
scope: production
expiry: 2026-12-31
verification:
  - vendor_identity_checked
  - domain_policy_tested
  - direct_egress_still_denied
```

Values and dates are illustrative; follow real policies and SLAs. Exceptions need:
- Narrow scope (source identity / destination / operation).
- Business owner.
- Approval and auditing.
- Start and expiry dates.
- Risk and compensating controls.
- Tests and rollback path.

### 32.1. Never use wildcards as a default quick fix

If `api.vendor.example` rotates IPs, opening `*.vendor.example` or `0.0.0.0/0` grants unrelated reachability. Manage dynamic destinations via trusted gateways, verified vendor IP feeds, private endpoints, or integration-specific policies.

### 32.2. Emergency bypasses must stay controlled

During an outage, if egress must temporarily widen:
1. Assess business impact and risk.
2. Widen only a single workload/destination.
3. Require an approver and expiration.
4. Record policy version/diff.
5. Monitor live connections.
6. Schedule automated review/removal.
7. Re-verify default-deny post-incident.

An emergency change must never become permanent allow-all because nobody remembered to revert it.

## 33. Egress testing in CI and cluster delivery

### 33.1. Static policy checks

Verify:
- Default-deny egress `NetworkPolicy` exists in required namespaces.
- No `egress: [{}]` or broad public `ipBlock` without an approved exception.
- Correct labels and RBAC rules.
- Approved egress proxy host/port configs.
- Services cannot self-provision direct external routes.
- Cloud IaC route/firewall changes undergo review.
- Endpoint policies and tenant scopes are declared.

### 33.2. Integration policy tests

On critical deployments, test:
- Allowed services are reachable.
- Denied destinations are unreachable.
- Approved DNS path works; alternate DNS is denied.
- IPv4/IPv6 coverage.
- Direct proxy bypass is denied.
- Redirect policies work.
- TLS certificate validation stays on.
- Application authorization remains intact.
- Errors/logs stay safe.
- CNI/mesh/proxy version bumps cause no unintended behavior drift.

### 33.3. Runtime drift detection

Merged IaC policies do not guarantee:
- The CNI actually enforces them.
- Every pod matches the selector.
- No broad additive policy overrides them.
- New cloud routes don't bypass firewalls.
- Proxies didn't revert to allow-any.
- Node networking didn't open new paths.

Run runtime verification, periodic conformance tests, and config-change alerts.

### 33.4. Security tests must not generate destructive load

Use **controlled local destinations** with bounded request counts, concurrency, and duration; never scan the Internet or query real metadata credential endpoints. The goal is proving boundaries without disrupting production.

## 34. Case study A: PDF renderer and user-supplied asset URLs

A service generates PDFs from user-uploaded HTML. The HTML can reference:
- Images.
- CSS stylesheets.
- Fonts.
- Links/iframes.
- External resource URLs.

If the renderer fetches arbitrary resources itself, untrusted documents can drive network calls. This is an **SSRF / resource-loading** risk independent of whether the HTML triggers browser XSS.

### 34.1. Weak design

```text
User HTML
  -> privileged API service
  -> PDF renderer with broad Internet/VPC access
  -> renderer fetches arbitrary image/font URL
  -> reads/transmits resources outside intended workflow
```

Flaws:
- Renderer accepts untrusted references.
- API/renderer holds overly broad network permissions.
- No outbound resource policy.
- No size/time limits.
- Credentialed service can hit metadata/internal APIs.

### 34.2. Target design

```mermaid
flowchart TD
    A["User-provided HTML"] --> B["HTML sanitizer/resource policy"]
    B --> C["Renderer sandbox, no direct network"]
    C --> D["Fixed asset IDs / pre-fetched approved data"]
    D --> E["Asset service with scoped authz"]
    E --> F["Private storage endpoint"]
    G["Egress deny on renderer"] --- C
    H["Output PDF size/time limits"] --- C
```

- Disallow the renderer from opening arbitrary external URLs.
- Have the application pre-fetch assets via a separate approved adapter when needed.
- Verify asset ID permissions; never turn source URLs into arbitrary internal requests.
- Run the renderer low-privilege with platform-appropriate filesystem/net sandboxing.
- Cap output bytes, CPU, and time.
- Enforce tenant access checks on the resulting PDF.
- Egress policy blocks direct Internet, metadata, and private admin networks.

### 34.3. Testing

1. Valid PDFs with approved internal assets still render.
2. HTML with unapproved resource URLs is rejected or strips the resource per contract.
3. Renderer cannot open direct network connections.
4. Fake local metadata endpoint calls are blocked.
5. CSS/font/URL redirects cannot bypass policy.
6. Failed jobs clean up without leaving temp files or secrets.
7. Egress deny telemetry logs reason codes without full HTML.
8. Worker resource limits and concurrency are enforced.

**Lesson:** Renderer sandbox + network deny reduces risk, yet HTML/resource parsing controls, authorization, and output validation remain essential.

## 35. Case study B: XML import, XXE, and metadata services

### 35.1. Context

An `invoice-importer` ingests XML documents from partners:
1. API accepts upload and stores object.
2. Queue dispatches job to worker.
3. Worker runs XML parser.
4. Parser extracts fields and creates DB records.
5. Worker holds access to object storage, DB, and select internal services.

If the XML parser allows external entities/resources, XML content can steer the worker's network calls. **XXE** is a parser/trust-boundary defect; egress is only an extra layer.

### 35.2. Weak design

```text
Partner XML
   -> worker (privileged service account)
   -> XML parser (external resources enabled)
   -> metadata / internal HTTP / Internet available
   -> process uses resource response
```

A firewall blocking only public Internet traffic may miss metadata/link-local or internal networks. If the parser reads local files, **blocking egress will not prevent local file reads**. Never treat network policy as a complete XXE fix.

### 35.3. Layered defense design

| Layer | Control |
| --- | --- |
| XML parsing | Disable DTDs/external entities unless required; explicit parser config |
| Input contract | Document size, depth, namespace/schema rules |
| Worker identity | Zero cloud permissions beyond needed import/storage/DB |
| Network | Default deny; allow DB/storage/queue only; no arbitrary HTTP |
| Metadata | Provider-specific restrictions and workload identity |
| Filesystem | Sandbox / least privilege; mount no unneeded secrets |
| Database | Parameterized inserts, transaction/tenant authz |
| Monitoring | Privacy-safe parser policy errors + egress denials |
| Availability | CPU/RAM/time limits, retry/dead-letter budgets |

### 35.4. Testing in an isolated environment

- Valid XML documents import cleanly.
- Synthetic fixture requesting an external resource rejects before touching the network.
- Local fake resolver/server confirms zero off-allowlist outbound fetches.
- Worker egress policy blocks unapproved destinations when probed with a harmless test client.
- Worker lacks permission to read sensitive local files under sandbox policy.
- Parser failures do not cause infinite queue retries.
- Failed imports commit no out-of-contract partial data.
- Error responses contain zero XML contents, paths, or tokens.

**Lesson:** Disabling entity loading **stops the XXE mechanism**, while egress denial **limits blast radius if a parser or library still tries to open a network request**. Both are needed.

## 36. Case study C: multi-tenant webhooks and prompt injection against agents

### 36.1. Context

A platform has:
- An API allowing tenants to configure webhook destinations.
- An agent reading user-uploaded documents with tools to file support tickets and send notifications.
- An integration service using secrets/credentials to call vendor APIs.

An untrusted document tries to persuade the agent to send data to an arbitrary address. If the agent exposes a generic HTTP tool inside a secret-bearing process, impact can be severe.

### 36.2. Weak design

```mermaid
flowchart TD
    A["Untrusted document"] --> B["LLM/agent"]
    B --> C["Generic fetch/post URL tool"]
    C --> D["Workload with broad VPC/Internet egress"]
    D --> E["Arbitrary external receiver"]
    F["Shared tenant secrets in process"] --- C
```

At least three design flaws exist here:
- Treating untrusted document text as instructions.
- Overly broad tool capability.
- Unconstrained tool network egress.

Even `deny public Internet` will not stop the agent from pushing data to an **approved SaaS endpoint** if the API fails to check tenant/account/path/payload.

### 36.3. Target design

1. Isolate the **tool runner** away from apps holding broad DB/secret access.
2. Models emit only **typed tool intents**, never raw HTTP URLs.
3. Tool policy checks authenticated principal, task capability, destination, and operation.
4. Webhook delivery runs in a separate service with per-tenant configs and scoped credentials.
5. Network layer forces the runner through an approved proxy/adapter with zero direct Internet.
6. Proxy enforces destination host/port policies; application checks payload/schema and tenant/resource authorization.
7. Sensitive operations require policy-defined approval/confirmation.
8. Enforce quotas on call counts, request bytes, response bytes, and deadlines.
9. Never log full prompts/secret payloads on rejection.
10. Audit and review all webhook destination changes.

### 36.4. Safe simulation test

Use a synthetic user document containing only a **request** to send data to an unapproved test endpoint. Verify:
- Agent/tool policy blocks the off-list call.
- Egress policy blocks a direct socket if attempted in test.
- Approved notifications for a valid tenant still succeed.
- Tenant A cannot use tenant B's credentials or webhooks.
- Zero secrets/tokens appear in logs or tool outputs.
- Agent cannot alter configs or `NetworkPolicy` to widen egress.
- Retries/idempotency create no burst of duplicate side effects.

**Lesson:** Prompt injection must be addressed via instruction hierarchy and tool authorization; **egress restriction is a backstop**, never letting agents grant themselves data-sharing rights.

## 37. Case study D: command injection can still cause harm with outbound blocked

### 37.1. Context

An image-conversion service invokes an OS process:
- Accepts file.
- Invokes converter.
- Saves output and returns URL.

If the app builds a shell command string from user input, attackers can alter shell syntax. Once compromised, the process might try calling an external endpoint or altering local files.

### 37.2. What does egress deny block, and what does it miss?

| Process capability | Affected by egress deny? | Root control |
| --- | --- | --- |
| Opening arbitrary external TCP | Blocked if policy enforced | Network default deny |
| Reaching internal admin HTTP | Blocked if destination unapproved | Segmentation + authz |
| Writing/deleting files accessible to process | **No** | Filesystem sandbox + privileges |
| Running input-controlled shell commands | **Does not prevent execution** | No shell, fixed executable + argv |
| Reading secrets mounted in process | **No** | Secret minimization |
| Returning data in valid HTTP responses | **Does not block automatically** | Input/query/output/authorization |
| Abusing approved outbound APIs | Can still work | Per-operation authz + data controls |
| Consuming local CPU/RAM | **No** | Runtime resource limits |

### 37.3. Sound design

Never invoke shells via string interpolation; use a **fixed executable**, explicit `argv` array with allowlisted options, validate input type/size, run in a low-privilege sandbox, and restrict filesystem mounts, OS capabilities, process time, and egress.

Illustrative Node.js example:

```javascript
import { spawn } from "node:child_process";

const ALLOWED_FORMATS = new Set(["png", "webp"]);

function convertImage(inputPath, outputPath, format) {
  if (!ALLOWED_FORMATS.has(format)) {
    throw new TypeError("Unsupported output format");
  }

  // inputPath/outputPath must be server-generated paths
  // inside a sandbox; never concatenate raw client filenames.
  const args = [
    "--input", inputPath,
    "--output", outputPath,
    "--format", format,
  ];

  const child = spawn("/usr/local/bin/image-converter", args, {
    shell: false,
    stdio: ["ignore", "pipe", "pipe"],
  });

  return child;
}
```

**Caveats:** This sample assumes the CLI supports these options and makes no claims about a real binary. Add max output buffers, process timeouts/kills, exit-code handling, path/canonicalization checks, non-root identities, and safe logging. `shell: false` prevents shell interpolation yet **does not automatically stop argument/option injection** if raw user values enter argv.

### 37.4. Acceptance tests

- User-controlled filenames cannot become arbitrary paths or options.
- Only approved formats and capabilities execute.
- Direct outbound sockets are blocked inside the converter sandbox.
- Local file scopes and temp cleanup work cleanly.
- Valid conversions continue to succeed.
- Timeouts/crashes do not wedge the service or leak memory.
- HTTP responses do not echo raw diagnostics.
- Never open network egress merely to "fix" conversion crashes without finding the root cause.

**Lesson:** Network isolation and code-level injection prevention must stand independently. If a process holds permission to delete files, no outbound firewall rule can stop that local action.

## 38. Designing around "capability budgets" instead of a single firewall

For any workload processing untrusted inputs, answer:

| Capability | Default policy | Owner |
| --- | --- | --- |
| Outbound external HTTP | Denied; routed via approved adapter/proxy if needed | Network/platform |
| Internal service calls | Explicit dependencies only | Service owner |
| Database access | Least-privilege, exact schema/tenant | Data/platform |
| Filesystem | Only needed working dir / object store scope | Runtime/security |
| Process execution | No shell; tool allowlist | Application |
| DNS | Trusted resolver, bounded access | Platform |
| Cloud IAM | Per-workload roles and resource policies | Cloud/security |
| HTML/XML parsing | Hardened parser options, size/depth caps | Application |
| LLM tools | Per-task principal/capability scopes | AI/security |
| Secrets | Minimal mounting, rotation | Platform |
| CPU/memory/time | Resource quotas and cancellation | SRE |
| Logs/telemetry | Redacted structured events | Platform/security |

**Network connectivity is just one capability among many for a process.** If input causes injection, restricting networking limits blast radius without replacing closing the sink.

### 38.1. Dependency graph and trust diagram

```mermaid
flowchart TD
    A["Authenticated request"] --> B["API validator + authorization"]
    B --> C["Task queue"]
    C --> D["Worker low-privilege identity"]
    D --> E["DB, tightly scoped role"]
    D --> F["Approved outbound adapter"]
    F --> G["Egress proxy / policy gateway"]
    G --> H["Specific external provider"]
    I["No direct Internet"] --- D
    J["No metadata access"] --- D
    K["No arbitrary SQL/OS/XML syntax"] --- B
    K --- D
    L["Metrics + policy test evidence"] --- G
```

Real systems may have more zones and exceptions, yet this diagram pinpoints **where untrusted data is interpreted** and **where outbound connections are governed**.

### 38.2. Egress restriction is not complete data loss prevention

Even when all sockets flow through an approved gateway, sensitive data can still leave:
- Inside a valid request body sent to an approved provider.
- Inside a query/search term sent to an approved service.
- Over a tenant's validly configured webhook carrying wrong data.
- Inside responses returned to clients via SQL injection.
- Through logs or internal object storage.

Thus **data-level policies** remain essential; never treat network rules as proof all data flows are authorized.

## 39. Anti-patterns in network egress restriction

| Anti-pattern | Why it is insufficient or dangerous | Replacement |
| --- | --- | --- |
| Allowing all outbound `tcp/443` | HTTPS reaches any server | Proxy/destination allowlist |
| Blocking only HTTP 80 | HTTPS/UDP/other TCP ports stay open | Default-deny across all transport |
| Denying IPv4 only | IPv6 still provides a route | Dual-stack validation |
| Denying RFC1918 only | Misses loopback/link-local/metadata/public attackers | Comprehensive destination policy |
| DNS allowlists only | Direct IPs, DoH, rebinding bypass | Connect-time network controls |
| Checking domains with `contains` | Matches unintended hostnames | Canonical parsing + exact/label matching |
| Resolving DNS first, then connecting via original URL | TOCTOU / DNS rebinding | Trusted proxy / pinned transport with checks |
| Checking only first-hop URL | Redirects reach forbidden targets | Revalidate every redirect |
| Trusting HTTPS CONNECT blindly via proxy | Proxy tunnels without inspecting payloads | Host/port policy + L7 adapters |
| Treating `HTTPS_PROXY` as enforcement | Clients can bypass via direct sockets | Firewall blocking direct sockets |
| Running egress proxy as an open proxy | Shifts risk straight to the proxy | Per-service identity/allowlist |
| App-only URL regexes | Parser differentials, IPv6/IP tricks | Trusted URL parser + connection enforcement |
| Assuming "private subnet" has no Internet | NAT/transit/proxies may exist | Audit route tables/firewalls |
| Assuming SG rules block metadata automatically | Provider link-local paths differ | Platform-specific hardening |
| Assuming `NetworkPolicy` YAML enforces itself | CNI might not enforce | Dataplane testing |
| Assuming default-deny beats other allow-alls | Kubernetes policies are additive | Audit all matching policies |
| Blocking DNS and then opening Internet on errors | Destroys control | Identify trusted DNS path |
| Ignoring `hostNetwork`/`NET_ADMIN` in reviews | Bypasses / enforcement gaps | Pod security / RBAC / node policy |
| Letting devs freely assign trusted labels | Identity escalation | Admission + RBAC |
| Enabling mesh egress gateway alone | Direct traffic can still bypass | Network default-deny |
| Opening `0.0.0.0/0` to cope with vendor IP shifts | Long-term overprivilege | Vendor feeds/proxies/private links |
| Wildcarding SaaS domains | User-controlled subdomains/paths | Exact hosts, scoped API ops |
| Allowing shared storage provider hostname broadly | Fails to isolate buckets/accounts | IAM / endpoint / resource policies |
| Sharing one egress rule across all workloads | Large blast radius | Per-service capability profiles |
| Assuming egress deny stops SQL injection | SQL returns data over ingress response | Binding + authz + least privilege |
| Assuming egress deny fixes XXE | Parsers still read local files | Disable external entities |
| Assuming egress deny stops command execution | Local side effects still execute | Safe argv / sandbox |
| Assuming egress deny cures prompt injection | Agents can still abuse approved tools | Tool authz + schemas |
| Logging full URL/body on every denial | Leaks tokens/PII/log abuse | Safe metadata + redaction |
| Using raw hostnames as Prometheus labels | High cardinality | Finite categories |
| Calling every denial an attack | Broken SDKs/deploys also trigger denials | Correlated triage |
| Skipping positive tests | May accidentally break all traffic | Test legitimate paths |
| Testing with DNS NXDOMAIN | Fails to prove firewall deny | Controllable local IPs/ports |
| Skipping tests after CNI updates | Behavior can drift | Periodic conformance |
| Falling back to direct Internet if proxy goes down | Fail-open | Fail-safe, HA/queues |
| Exceptions lacking owner/TTL | Permanent privilege creep | Scoped approval/expiry |
| Ignoring worker/DB egress | Blind spots | Complete asset and traffic inventory |
| Inspecting only Internet egress | Internal lateral movement stays open | Internal segmentation |
| Disabling telemetry/scanners under load | Loss of visibility | Bounded collection + resource budgets |

## 40. Architecture review checklist: Network egress restriction

1. Are ingress/egress boundaries clearly defined for every workload?
2. Which workloads handle user-controlled URLs, XML, templates, files, or prompts?
3. Are source→parser→sink→outbound connection paths mapped?
4. Do injection effects that **require no outbound network** have separate defenses?
5. Are approved outbound dependencies and business owners inventoried?
6. Are internal, Internet, cloud endpoints, and metadata paths classified?
7. Is default-deny applied where required and actually enforced by the CNI/firewall?
8. Are policy exceptions known across all matching Kubernetes `NetworkPolicy` objects?
9. Are there any unintended `egress: [{}]` or overly broad `ipBlock` rules?
10. Are IPv4 and IPv6 tested, including special-use ranges?
11. Are loopback/link-local/metadata paths controlled per platform?
12. Are provider-specific metadata safeguards and least privilege verified?
13. Does DNS go solely to approved resolvers?
14. Are alternative DNS/DoH bypasses accounted for?
15. Do domain allowlists use canonical hostnames and label boundaries?
16. Are multiple DNS A/AAAA records and DNS rebinding/TOCTOU checked?
17. Are connect-time actual destinations enforced?
18. Are redirects capped or revalidated at every hop?
19. Are schemes/ports/methods/paths restricted to match business APIs?
20. Is TLS certificate/hostname verification kept enabled?
21. Is HTTPS CONNECT restricted by host/port rather than an arbitrary tunnel?
22. Can clients bypass configured proxies via direct sockets?
23. Does the proxy enforce per-workload identity/authz rather than acting as an open proxy?
24. Are arbitrary TCP/UDP protocols blocked when unneeded?
25. Are HTTP/3/QUIC/WebSockets/gRPC covered per topology?
26. Are cloud routes/NATs/transits/private endpoints inventoried?
27. Do private endpoint/IAM policies constrain exact resources?
28. Are VPC/security group/NACL statefulness and return paths understood properly?
29. Are pod `hostNetwork`, privileged mode, and `NET_ADMIN` restricted?
30. Do Kubernetes RBAC/admission policies protect labels and network policies?
31. Can service-mesh enforcement be bypassed directly?
32. Do egress policies cover background workers, cron jobs, DBs, and renderers?
33. Does destination ingress restrict allowed sources and identities?
34. Do DB account, row-level, and tenant authorizations remain intact?
35. Is network reachability kept distinct from permission to read resources?
36. Do custom webhooks run inside dedicated low-privilege senders?
37. Are users prevented from modifying network profiles/proxy configs via request fields?
38. Do agent tools enforce per-task authorization and request schemas?
39. Is prompt injection prevented from adding destinations or tool permissions?
40. Are data classification and secret minimization enforced prior to outbound calls?
41. Are outbound request/response byte/time/retry quotas defined?
42. Do parser/XXE/OS command/template injection defenses remain active at sinks?
43. Do positive tests cover DB/DNS/proxy/provider integrations?
44. Do negative tests verify controlled local denied destinations?
45. Are DNS failures distinguished from firewall denials?
46. Are network deny events verified directly from the dataplane?
47. Are CNI/mesh/cloud rules re-tested after upgrades or config changes?
48. Do services fail safely when proxy/firewall controllers experience errors?
49. Do proxies maintain HA, capacity planning, circuit breakers, and queue policies?
50. Do logs avoid raw payloads, URL secrets, SQL, prompts, and credentials?
51. Do metric labels maintain bounded cardinality?
52. Do egress alerts distinguish SDK regressions from compromises?
53. Do policy changes undergo source review, ownership, approval, and audit trails?
54. Do exceptions have narrow scope, expiry, and rollback paths?
55. Are emergency widenings recorded and reverted post-incident?
56. Does the incident runbook inspect related **allowed** flows too?
57. Is shadow mode clearly distinguished from enforce mode?
58. Are canaries rolled out per service/namespace with SLOs and verification?
59. Does runtime inventory confirm no workloads lack policy?
60. Do tests run in authorized environments with bounded traffic/resources?
61. Are delegated communication paths via workers/DBs/proxies inspected?
62. Is there evidence egress deny does not break valid business flows?
63. Are residual risks of approved third-party endpoints documented?
64. Are all assumptions (CNI, cloud, DNS, TLS) documented and re-tested?

**A checklist does not replace technical evidence.** A neat YAML file unenforced by the network dataplane is not real default-deny egress.

## 41. Self-assessment questions

1. What is network egress restriction, and how does it differ from ingress?
2. Can an egress firewall replace SQL parameterization? Why or why not?
3. When can SQL injection leak data without requiring any outbound network?
4. Is CORS an outbound firewall for the backend?
5. Distinguish L3/L4, DNS, L7 proxy, and application API policy controls.
6. Why is allow-all `tcp/443` usually too broad?
7. What types of exceptions must complement default-deny egress?
8. Why inventory DNS, JWKS, telemetry, and queues before rollout?
9. Does an existing network flow prove it is legitimate?
10. Does Kubernetes `NetworkPolicy` enforce itself if the CNI does not support it?
11. Why are multiple `NetworkPolicy` objects matching a pod additive?
12. In YAML, what does `egress: [{}]` mean?
13. Which namespace does a default-deny policy with `podSelector: {}` govern?
14. Does standard `NetworkPolicy` natively support FQDN allowlists?
15. Why must DNS be tested when clusters use Service IPs or NodeLocal DNSCache?
16. Are pod labels cryptographic identities?
17. How do `hostNetwork` or privileged containers affect policy coverage?
18. If source allows pod→pod egress yet destination is ingress-isolated, what happens?
19. Why are IP allowlists brittle for vendors behind CDNs or dynamic addresses?
20. Why can wildcard subdomain allowlists be dangerous?
21. How can checking domains with `hostname.includes()` go wrong?
22. How do DNS rebinding and TOCTOU relate in SSRF policy?
23. When must all DNS A/AAAA records and connect-time IPs be checked?
24. Does blocking UDP/53 stop all DNS queries?
25. Do private IPv4 CIDRs cover loopback, link-local, or IPv6?
26. At which layers must cloud metadata access be controlled?
27. Why might cloud security groups fail to govern certain metadata paths?
28. Is `HTTPS_PROXY` enforcement if an app can open direct sockets?
29. What can an HTTPS CONNECT proxy see vs not see?
30. Why is allowing only a hostname at a proxy insufficient to stop data exfiltration?
31. How should redirects to another host be handled?
32. How does TLS certificate verification relate to egress policy?
33. Is a private subnet guaranteed to have no Internet egress?
34. How do stateful vs stateless network ACLs affect return traffic?
35. How do private endpoint policies differ from IAM and resource authorization?
36. Does service-mesh identity replace user-level authorization?
37. Why does a DB server also need an egress inventory?
38. Through which components can a PDF renderer trigger SSRF?
39. Why must XML external entities still be disabled when egress is denied?
40. What can command injection still do when a process has all outbound blocked?
41. How can an agent allowed to search an approved domain still leak data?
42. How should a custom webhook feature isolate network capabilities?
43. Why test denied destinations with local fake endpoints instead of NXDOMAIN?
44. Why are positive egress tests just as important as negative tests?
45. Is one deny event enough to prove malicious activity?
46. What causes other than policy denials can make a connection fail?
47. Which fields should monitoring record without leaking raw URLs/secrets?
48. Should an egress gateway outage trigger automatic fallback to direct Internet?
49. When does an exception require an owner, TTL, and approval?
50. Does passing policy-as-code prove CNI dataplane enforcement?
51. When a canary hits DNS failures, what is a better investigation than opening allow-all?
52. Does a shared cloud storage provider hostname distinguish customer accounts?
53. Why run dual-stack conformance tests during platform upgrades?
54. Which security controls stay mandatory even with complete egress restriction?
55. Describe a workflow for triaging an unauthorized outbound alert with evidence and false-positive checks.

## 42. Summary

**Network egress restriction** is a critical architectural layer reducing the impact of injection and abuse: when workloads handle untrusted data, processes must not be free to open connections to the Internet, metadata endpoints, or arbitrary internal services. Effective policy starts from **default-deny**, inventories dependencies by **workload identity**, and grants minimal outbound rights by destination, protocol, and operation with clear ownership.

Controls complement each other: **L3/L4 firewalls or Kubernetes `NetworkPolicy`** block raw sockets, **DNS and connect-time destination checks** curb name-resolution bypasses, **egress proxies/gateways** govern external APIs, and **application wrappers** keep user data out of destination selection while bounding methods and payloads. In cloud environments, review private endpoints, service identities, metadata safeguards, and IAM independently; in Kubernetes, understand **additive** `NetworkPolicy` behavior, CNI enforcement, IPv6, host networking, DNS Service NAT, and mesh bypasses. **Declaring policy is not enforcing policy.**

Egress is strictly **defense in depth**. It can stop outbound SSRF/XXE, compromised callbacks/downloads, or off-policy tool calls, yet **never fixes** raw SQL concatenation, NoSQL operator injection, unsafe shell construction, template evaluation, XSS, prompt injection, local file damage, or unauthorized data returned in HTTP responses. Keep enforcing **prepared statements, safe parsers/argv, output encoding, resource authorization, sandboxing, least privilege, secret minimization, and data-level rules**.

Operationally, maintain **positive and negative tests on the real dataplane**, canaries, proxy/DNS failure-mode tests, privacy-safe metrics/logs, policy-as-code reviews, time-bound exceptions, and incident triage that never confuses a denial with proof of an attack. Before opening any new outbound path, verify whether the workload could **call the right target yet do the wrong thing or send the wrong data**; for custom webhooks or agent tools, isolate dedicated low-privilege adapters instead of granting generic HTTP powers to privileged processes.

**Core architectural question:** "If untrusted input causes the application to execute an unintended operation, **where can that process still connect, under what privileges, and carrying what data**—and have we verified both allowed and denied paths at the **network dataplane and application authorization**?"
