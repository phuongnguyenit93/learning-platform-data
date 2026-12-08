# Verifying the Origin Is Not Unintentionally Exposed

## 1. What Is an Origin Server and Why Must It Be Protected?

In an API architecture behind a CDN, WAF, or API gateway, the **origin server** is the backend-facing system receiving requests from the edge layer and processing the application: a load balancer, reverse proxy, or backend API. Normal clients should access the system solely through the public hostname and edge designed to enforce TLS policies, WAF rules, gateway authentication, rate limiting, bot protection, routing, and logging.

If the origin can be reached directly from the Internet, callers can bypass part or all of the edge controls. For instance, the WAF may block a malicious request at the CDN, but an attacker discovers the origin IP and sends the same request straight to the load balancer. If the origin trusts that "requests arriving from the Internet are already vetted," CDN policies cease to be an effective security boundary.

The objective is not necessarily keeping the origin IP address an absolute secret. Historical DNS, certificate transparency, misconfigurations, or operational data can leak addresses. The goal is guaranteeing that **knowing the origin address still does not allow bypassing the edge**: network policies accept traffic only from authorized connection paths, the origin authenticates callers at the connection/application layer, and the backend continues enforcing authentication and authorization as usual.

In this lesson, "origin" refers to the origin server/upstream API in deployment/runtime architecture. It differs from the browser HTTP `Origin` request header used in CORS. CORS governs whether a browser may read a cross-origin response; it does not stop a client from connecting directly to an origin IP.

## 2. Threat Model: What Happens When an Origin Is Exposed?

When an origin has a direct access path, common risks include:

- **WAF bypass:** requests skip rules detecting injections, exploit patterns, bots, or anomalous payloads.
- **Rate limit/bot control bypass:** attackers send traffic straight to the origin, exhausting connections, threads, CPU, or downstream budgets.
- **Gateway authentication/routing bypass:** routes meant to be exposed only behind the gateway can be invoked directly if the backend does not authenticate identities itself.
- **Internal endpoint exposure:** health, debug, actuator, admin, or legacy routes may be exposed on the origin listener.
- **Host/SNI confusion:** the origin accepts arbitrary hostnames, routing to unintended virtual hosts or serving the wrong application.
- **Header spoofing:** the origin trusts caller-supplied `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Authenticated-User`, or tenant headers.
- **Direct-to-origin denial of service:** the edge is no longer the sole traffic absorber; the origin takes load directly.
- **Logging and audit gaps:** edge-bypassing requests may lack standardized request IDs, client identities, or security telemetry.

Assessments must identify actual ingress paths: IPv4, IPv6, public/private load balancers, secondary DNS names, alternate ports, Kubernetes ingresses, cloud service endpoints, and management paths. Having one hostname proxied through a CDN does not prove all origin addresses are protected.

## 3. Diagramming Request Paths and Trust Boundaries

Before testing, document the valid request path:

```mermaid
flowchart LR
    C[Internet Client] --> E[CDN / WAF / API Gateway]
    E -->|Private link, tunnel or authenticated TLS| O[Origin Load Balancer]
    O --> R[Reverse Proxy / Ingress]
    R --> A[API Service]
    A --> D[(Database / Internal Services)]
    X[Direct Internet Client] -. should be blocked .-> O
```

For every hop, specify:

| Hop | Permitted caller | Required controls |
|---|---|---|
| Client → edge | Internet clients or published consumers. | HTTPS, edge policies, authentication per API contract, rate limits. |
| Edge → origin | Approved edge/CDN/gateway only. | Private connectivity or source ACLs combined with mTLS/origin authentication. |
| Origin LB → ingress | Load balancer/ingress within the trust boundary. | Security groups/network policies, TLS/mTLS where appropriate, minimal listeners. |
| Ingress → service | Identified workloads. | Workload identity, mTLS/service authorization, route policies. |
| Service → data/dependencies | Services with business need. | Least privilege, private networking, secret management, and authorization. |

Do not treat one authenticated hop as proof that subsequent hops are safe. The backend must still verify tokens/delegations or workload identities per architecture and check object/tenant permissions. The edge is a control layer, never an excuse to omit authorization in services.

## 4. Inventorying All Origin Ingress Points

Build an inventory before concluding an origin is not exposed. Inspect authorized assets within scope:

- Public IPv4 and IPv6 addresses of load balancers, VMs, reverse proxies, or Kubernetes ingresses.
- DNS `A`/`AAAA`/`CNAME` records of primary and known secondary hostnames.
- Legacy, staging, test, or organization-managed vendor DNS records.
- Public listeners/ports: HTTPS, HTTP redirects, alternate TLS ports, and management ports.
- Dedicated origin hostnames configured in CDN/gateways.
- Public cloud load balancers, public IPs, NAT mappings, firewalls/security groups, and network ACLs.
- Kubernetes `Service` objects of type `LoadBalancer`/`NodePort`, ingress controllers, and services exposed through another gateway.
- Admin consoles, actuators, metrics, health/debug endpoints, and diagnostic ports.
- IPv6 listeners or network paths missing policies applied to IPv4.

Only test assets owned by the organization and within assessment scope. Never scan CDN/cloud provider IP ranges or third-party addresses merely because they appear in DNS/history. Whenever ownership is uncertain, confirm with the infrastructure owner before sending test traffic.

## 5. DNS and Footprints That Expose Origins

Several sources can disclose origin addresses:

- `A`/`AAAA` DNS records pointing straight to the origin rather than the edge.
- Legacy subdomains or unused staging hostnames still pointing to the same load balancer.
- DNS-only records for mail, FTP, status pages, or other services sharing an IP with the API origin.
- Certificate transparency logs containing secondary hostnames or origin names.
- Public docs, source maps, error pages, repositories, tickets, or sample configs inadvertently containing IPs/hostnames.
- Response headers, redirects, error messages, or email alerts leaking internal hostnames.
- Historical DNS or passive DNS records published by external services.

Authorized DNS enumeration uncovers forgotten assets, yet finding an origin IP does not by itself prove a vulnerability. Verify via connection and policy checks: does that address accept requests from arbitrary Internet sources, or only authorized edge traffic?

Never rely on "hiding the IP" as the sole defense. Even if an origin IP is known, firewalls/security groups and origin authentication must still block direct access. Conversely, if an origin relies purely on obscurity, a single auxiliary DNS record or misconfiguration nullifies the entire defense.

## 6. Network Restrictions: Accepting Traffic Only from the Edge

A strong measure is placing the origin on a private network and allowing the edge to connect only via private links, VPNs/tunnels, peering, or controlled dedicated connections. If a public origin is unavoidable, restrict inbound sources in firewalls/security groups/network ACLs to the official IP ranges of the CDN/gateway.

Example policy logic:

```text
Inbound to origin HTTPS listener:
  ALLOW source = approved CDN/gateway egress ranges
  ALLOW source = explicitly approved health-check ranges (if required)
  DENY  source = all other Internet addresses

Management listeners:
  ALLOW source = admin VPN / bastion / private management network
  DENY  source = public Internet
```

When using CDN/provider IP ranges:

- Pull lists from the provider's official channels/documentation, never copy from blogs or stale IP lists.
- Automate security group/firewall updates when providers update ranges; monitor for update failures.
- Restrict exact ports and protocols; never open an entire subnet if only HTTPS is needed.
- Inspect IPv4 and IPv6 separately; never leave IPv6 wide open while IPv4 is allowlisted.
- Verify which health-check sources are genuinely needed and restrict them separately.
- Never allow an entire cloud provider CIDR when only edge egress ranges are required.

IP allowlists are a network control layer, not a replacement for mTLS or origin authentication. If the provider supports private origin connectivity, prefer it when compatible with architecture and operations.

## 7. Authenticating Edge-to-Origin Connections

Combine network restrictions with caller proof at the TLS or application layer. Options include:

### Mutual TLS (mTLS)

The origin requires a client certificate from the approved CDN/gateway or reverse proxy. The origin validates the certificate chain, trust anchor, validity, Extended Key Usage, and identity/SAN per policy. Only certificates from trusted clients may connect to the listener.

- Maintain a dedicated CA/trust store for origin authentication.
- Enforce rotation and bounded overlap windows when replacing certificates.
- Revoke certificates when an integration is disabled or keys are compromised.
- Do not merely check for a valid chain; map the identity to the exact edge/gateway.
- Test missing certificates, wrong-CA certificates, expired certificates, and certificates belonging to other workloads.

### Origin authentication headers or signed requests

Some platforms offer secret headers, signed requests, or origin-pull authentication mechanisms. If using a shared secret header:

- The edge must strip any client-sent header of the same name before injecting the edge-managed value.
- The origin performs constant-time/safe secret comparison and never logs the value.
- The secret is stored in a secret manager with rotation, scoping, and revocation procedures.
- Headers serve as a supplementary layer; requests must still traverse permitted network paths.
- Never use a single static secret without a rotation plan across all environments.

If the provider supports request signatures with timestamps/nonces, verify signatures and replay windows per contract. Ensure body canonicalization and key rotation follow provider standards.

Never use `User-Agent`, `Referer`, hostnames, or any header an Internet client can set itself as proof that an origin request came from the CDN.

## 8. TLS, SNI, and Host Validation at the Origin

The origin must verify expected hostnames and TLS connections:

- Enable only necessary HTTPS listeners; if keeping HTTP for redirects, restrict access paths and avoid letting direct origin HTTP serve sensitive APIs.
- Use certificates matching the origin/upstream hostname with monitored automated renewal.
- The edge must verify the origin certificate; never disable certificate validation to "fix" TLS errors.
- Configure SNI and upstream `Host` explicitly; never accept arbitrary `Host` headers and route on unchecked values.
- Reject `Host` values not on an allowlist or not mapping to a valid virtual host.
- Avoid fallback virtual hosts serving admin/default sites on unrecognized `Host` values.
- Keep TLS version/cipher policies aligned with organizational and provider baselines.

Host validation stops direct or proxied requests from routing to unintended virtual hosts. However, a valid `Host` header does not prove the caller is the edge; attackers can supply matching `Host` headers themselves. Combine it with network restrictions and origin authentication.

## 9. Never Trust Arbitrary Forwarded Headers from Callers

Headers such as `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`, `Forwarded`, `X-Authenticated-User`, `X-Client-ID`, and `X-Tenant-ID` can distort logging, redirects, rate limits, or authorization if trusted by the backend.

Edge/origin proxies must:

1. Strip or overwrite same-named forwarding/identity headers sent by Internet clients.
2. Add only values verified from connection context.
3. Explicitly specify which proxy hops are trusted and parse chains only from those hops.
4. Backends accept identity headers only from proxies/workloads authenticated over private networks or mTLS.
5. Never use a client-selected `X-Tenant-ID` as tenant authorization context.
6. Never use an arbitrary `X-Forwarded-For` as the sole basis for rate limits or security decisions.

If an attacker reaches the origin directly and sends `X-Forwarded-For: 127.0.0.1` or `X-Authenticated-User: admin`, the origin must never trust those values. Test spoofed headers across both the edge and direct-origin paths.

## 10. Separating Public, Private, and Management Listeners

Do not share one listener/interface across all traffic types. Separate clearly:

- Public edge-facing origin listener: accepts edge/gateway traffic only.
- Internal service listener: accepts approved internal workloads or networks only.
- Management listener: accessible only via VPN/bastion/private management network with privileged identities.
- Health/metrics listener: restricted to required orchestrator/monitoring systems.

Actuators, metrics, heap dumps, debug consoles, admin endpoints, JMX, and database ports must not be public merely because the API origin accepts HTTPS. With Spring Boot Actuator, expose the minimum required endpoints and protect them at both network and Spring Security layers. Public health checks, if genuinely needed, should return minimal status without leaking dependency details, environment info, build metadata, or secrets.

In Kubernetes, review `Service` types, ingress classes, annotations, `hostNetwork`, `NodePort`, `LoadBalancer`, network policies, and service mesh gateways. A service lacking a public Ingress can still be exposed via another load balancer or an open node port in cloud firewalls.

## 11. Example Cloud Firewall Configuration

Example logic policy for an origin security group:

```text
Security Group: api-origin

Inbound:
  TCP 443 from approved-edge-egress-cidrs
  TCP 8443 from private-monitoring-cidr (only if required)
  no other inbound rules

Outbound:
  only required application dependencies and approved telemetry
```

CIDR group names above are placeholders, not real IP blocks. In real cloud setups, use managed prefix lists or automated syncing of official provider ranges where available. Check load balancer security groups, network ACLs, host firewalls, and subnet firewalls; one overly permissive layer can negate the others.

If the origin uses a public load balancer, confirm no auxiliary listeners or legacy load balancers target the same target group. If using a private load balancer, verify DNS, routing, and peering do not accidentally open paths from untrusted networks.

## 12. Example Configuration for an Nginx Origin

Example illustrating an origin accepting only source IPs in organization-synced edge ranges along with a valid `Host`. The IP block below is a documentation address, never to be used directly in production:

```nginx
server {
    listen 443 ssl;
    server_name api-origin.example.internal;

    ssl_certificate     /etc/nginx/tls/origin.crt;
    ssl_certificate_key /etc/nginx/tls/origin.key;

    # Placeholder documentation range only.
    allow 192.0.2.0/24;
    deny all;

    if ($host != "api-origin.example.internal") {
        return 421;
    }

    location / {
        proxy_set_header Host api.internal.service;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://api_backend;
    }
}
```

This is a conceptual configuration. Production requires official edge CIDR lists, IPv6 handling, full TLS settings, and verifying `$host`/`server_name` behavior for the exact Nginx version. Nginx `allow`/`deny` checks the peer address seen by Nginx; if another proxy sits in front, determine the true source address and trusted proxy settings. Never enable real-IP rewriting from arbitrary headers before verifying the proxy source.

If the provider supports mTLS, configure `ssl_verify_client`/trusted CAs to match the client certificate model and test certificate rotation. Never copy examples directly into production without adapting listeners, upstreams, certificates, and network ranges.

## 13. Example Configuration for Kubernetes

Key principles for Kubernetes deployments:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: api-origin
spec:
  type: ClusterIP
  selector:
    app: api-origin
  ports:
    - name: https
      port: 443
      targetPort: 8443
```

`ClusterIP` creates an internal cluster service only; it does not automatically guarantee all external access paths are blocked. Inspect ingress controllers, gateways, node ports, cloud load balancers, host networking, and network policies. Example network policy must match CNI support and actual labels:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-edge-ingress-only
spec:
  podSelector:
    matchLabels:
      app: api-origin
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              name: edge-system
          podSelector:
            matchLabels:
              app: approved-ingress
      ports:
        - protocol: TCP
          port: 8443
```

`NetworkPolicy` takes effect only if the cluster CNI enforces it and selectors match actual workloads. If the CDN sits outside the cluster, an ingress controller or private load balancer usually receives edge traffic; pod selectors cannot allowlist an external CDN directly. Place network ACLs at the cloud boundary and enforce mTLS across hops per architecture.

## 14. Checking IPv4, IPv6, and Auxiliary Ports

A firewall config may lock down IPv4 while leaving IPv6 open to the public. Inspect both protocol families across:

- Public IPs/interfaces of origin load balancers and VMs.
- DNS `A` and `AAAA` records.
- Security group/firewall inbound rules.
- HTTP/HTTPS listeners and alternate ports.
- Kubernetes node/public service exposures.
- Management, metrics, and health ports.

Never assume port 443 is the only path. Review the approved listener inventory and ensure no legacy services run on other ports. Avoid scanning large ranges or out-of-scope port ranges; review cloud inventories, load balancer configs, and firewall rules first, then perform targeted connectivity checks against organization-owned assets.

## 15. Controlled Direct-Origin Testing Procedure

Testing should answer: from an Internet source outside the edge allowlist, can a connection be established and responses received from the origin? Perform this only against organization-owned IPs/hostnames during approved windows.

1. Confirm the origin IP/hostname from inventory or infrastructure owners.
2. Document the edge hostname, origin listener, port, protocol, and expected network policy.
3. From a test host outside the edge network, attempt a direct connection to the origin with the matching hostname/SNI.
4. Test both IPv4 and IPv6 if configured.
5. Test valid and invalid `Host` headers to verify virtual host behavior.
6. Test requests without client certificates/origin credentials and requests with invalid test credentials.
7. Verify direct requests are blocked at the network/TLS/origin-auth layer before reaching the application.
8. Through the edge, verify valid requests still succeed and requests blocked by WAF/rate limits cannot bypass via the direct path.
9. Check logs/metrics to distinguish edge traffic from direct-origin denials.
10. Save redacted evidence and coordinate with owners if firewall/listener changes are needed.

Example using `curl --resolve` to connect to an in-scope confirmed IP while preserving the hostname in the URL, keeping the `Host` header and TLS SNI aligned:

```bash
curl -v --resolve api.example.com:443:203.0.113.10 \
  https://api.example.com/health
```

`203.0.113.10` belongs to a documentation range and is a placeholder only. Replace it with the origin IP assigned for the assessment. If network policy is correct, a test host outside the edge typically cannot complete a connection or is rejected before the application. Do not pass `-k` to bypass certificate errors in standard TLS tests; if diagnosing certificate details, note it separately because `-k` hides verification failures.

Never send exploit payloads, brute-force traffic, or high load to "prove" a bypass. A single benign request with a correlation ID and logs showing an out-of-policy direct connection was accepted is sufficient to confirm exposure.

## 16. Verifying Edge Controls Cannot Be Bypassed

A core goal is proving edge controls are truly mandatory:

| Edge control | Safe verification method |
|---|---|
| WAF rules | Use benign test signatures/payloads provided by the WAF vendor or a staging test endpoint; confirm direct origin is blocked by network/auth. |
| Rate limits | Send approved test requests within limits via edge; verify origin accepts no direct traffic from non-allowlisted sources. Do not generate floods. |
| Authentication gateway | Call routes with valid/missing/invalid test tokens; verify direct origin cannot bypass identity enforcement. |
| Bot policy | Use test clients/synthetic signals per provider docs; do not simulate bot floods. |
| Geo/IP policy | Use organization-controlled test regions/egress or policy simulation. |
| Request normalization | Compare `Host`, path, and headers behind the edge; origin trusts only canonical forms from authenticated proxies. |
| Logging/correlation | Confirm request IDs, client IPs, and edge metadata cannot be spoofed by direct callers. |

If the origin also implements a policy mirroring the edge, that is sound defense-in-depth when intentional. Never assume edge rules automatically apply to direct-origin requests.

## 17. Testing Header and Identity Spoofing

Test in staging with headers commonly added by proxies:

```http
GET /api/me HTTP/1.1
Host: api.example.com
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Authenticated-User: admin
X-Tenant-ID: tenant-victim
```

Expected behavior:

- Direct callers cannot forge an authenticated principal via headers.
- The origin does not treat `127.0.0.1` as the client IP when supplied only by an untrusted header.
- Tenant context is derived from verified identity/policy.
- Edge-managed headers are stripped/overwritten and accepted only from trusted hops.
- Rejected requests produce no side effects.

Also test requests passing through the edge: if a client sends spoofed headers, the edge must strip/overwrite them before forwarding. Then the backend trusts headers only from authenticated edge connections. Never record raw `Authorization`/cookies or secret headers in evidence.

## 18. Checking Health, Admin, and Debug Endpoints

An origin may block primary API routes while inadvertently exposing management endpoints on the same IP or another port. Inventory and test policies for:

- Spring Boot Actuator: `/actuator`, `/actuator/env`, `/actuator/configprops`, `/actuator/heapdump`, `/actuator/loggers`, `/actuator/mappings`.
- Metrics/Prometheus endpoints and profiling/debug ports.
- Admin UIs, Swagger/OpenAPI docs, API explorers, and internal diagnostics.
- Container management, JMX, SSH, databases, message brokers, and orchestration APIs.
- Whether health/readiness/liveness endpoints return dependency details or environment metadata.

These paths are examples for configuration review, not a list for blind scanning on external systems. Expose only necessary endpoints; management interfaces should reside on private management networks with strong authentication and auditing. Public health endpoints, if truly required, should return minimal status without disclosing hostnames, detailed versions, credentials, or dependency topologies.

## 19. Logging and Monitoring Direct-Origin Attempts

The origin must distinguish trusted edge traffic from direct requests or requests carrying anomalous identities/headers. Record:

- Source IP/socket peer and trusted proxy identity.
- TLS client certificate identity or origin-auth outcome.
- Listener/port, `Host`/SNI, and route template.
- Verified edge request ID/correlation ID.
- Network/origin policy decision: allow/deny and policy version.
- Application authentication/authorization outcome.
- Request size, rate-limit decision, and response status at appropriate detail.

Never log secret headers, bearer tokens, cookies, private keys, or full request bodies. Alert when sources outside edge ranges touch the origin, mTLS failures spike, unfamiliar `Host` values arrive, management ports are probed, or requests lack trusted edge metadata.

Correlate logs across edge, firewall/load balancer, and application to pinpoint where requests are blocked. If application logs show requests from unauthorized sources, network ACLs may be misattached, proxy chains misunderstood, or an auxiliary listener left open.

## 20. Common Anti-Patterns

| Anti-pattern | Risk | Remediation |
|---|---|---|
| Only hiding the origin IP | DNS/history or other configs can leak the address; direct access stays open. | Network restrictions and origin authentication. |
| IP allowlist without updating provider ranges | Edge IP changes cause outages or lead to overly broad rules. | Sync official ranges, alert, and automate reviews. |
| Protecting IPv4 only | IPv6 remains directly reachable. | Enforce policies and test both IPv4/IPv6. |
| Trusting all `X-Forwarded-For` headers | Callers spoof IPs to evade policies or corrupt logs. | Trust authenticated proxy hops only. |
| Trusting request-supplied `X-Authenticated-User` | Spoofs principals or tenants. | Strip/overwrite headers and authenticate origin connections. |
| Public management ports sharing the origin | Exposes actuator, metrics, debug, or admin interfaces. | Separate management networks/listeners with least privilege. |
| Arbitrary `Host` headers | Virtual host confusion, redirects, or misrouting. | `Host`/SNI allowlist and default deny. |
| Disabling TLS verification between edge and origin | Enables MITM or connecting to wrong upstreams. | Valid certificates, trust stores, and rotation. |
| Relying solely on WAF | Direct origin bypasses WAF. | Edge-only ingress plus origin auth; services still authorize. |
| Relying on a static secret header as the sole layer | Secrets can leak in config/logs or be replayed. | mTLS/network controls, secret rotation, and redaction. |
| Locking down origin while leaving legacy load balancers open | Alternate ingress paths bypass the edge. | Inventory listeners/LBs/DNS and test all paths. |
| Not auditing direct-origin denials | Scans or rule drift go undetected. | Log policy decisions and alert against baselines. |

## 21. Testing and Evidence Collection

A thorough assessment needs a reproducible test matrix and evidence:

| Test case | Action | Expected outcome |
|---|---|---|
| Public origin IPv4 | Connect from non-edge test host to origin IP. | Rejected by network policy before application. |
| Public origin IPv6 | Repeat against `AAAA`/IPv6 listener. | Same policy as IPv4; no bypass path. |
| Direct origin by hostname | Resolve origin hostname and call directly. | Blocked or requires valid origin authentication. |
| Origin mTLS | No cert, wrong-CA cert, expired cert, and valid cert. | Only approved identity connects. |
| Origin auth header | Missing/invalid secret and client-sent spoofed header. | Rejected; edge overwrites client headers. |
| Host/SNI | Unknown `Host`, mismatched SNI, and default host. | Never routes to unintended applications. |
| Forwarded header spoofing | Send fake IP/user/tenant via edge and direct paths. | Untrusted values stripped/overwritten/ignored. |
| Alternate listeners | Check secondary ports/LBs/hostnames from inventory. | No unintended public ingress. |
| Management endpoints | Probe actuator/metrics/admin from public network. | Blocked or requires private access and authentication. |
| Edge WAF/rate limit | Send safe test requests via edge. | Edge policies work; direct origin cannot bypass. |
| Health check | Requests from valid health checkers and other sources. | Only required sources/paths permitted; minimal response. |
| Logging | Trigger direct-origin deny with correlation ID. | Firewall/origin logs record source, decision, and listener; no secrets leaked. |
| Firewall range rotation | Simulate provider range update in staging. | Automation updates accurately without widening CIDRs. |

Evidence should record the owner-confirmed asset/hostname/IP, timestamp, source test host, protocol/port, redacted request, connect/TLS/HTTP outcome, firewall/security group rule, origin-auth decision, and correlation ID. Never store private keys, secret headers, or tokens. Do not publish origin IPs in broadly readable tickets unnecessarily; use asset IDs or masked IP segments per policy.

## 22. Responding When Origin Exposure Is Found

When direct-origin requests are accepted outside policy:

1. Identify affected listeners, hostnames/IPs, protocols, ports, and routes.
2. Determine which WAF rules, authentication gateways, rate limits, or logging controls could be bypassed.
3. Coordinate with infrastructure owners to apply proper firewalls/security groups or private connectivity; never alter broad CIDRs without understanding health checks and edge ranges.
4. Enable origin authentication/mTLS where architecture supports it with a rotation plan.
5. Close unneeded auxiliary listeners/hostnames, management ports, or legacy load balancers.
6. Inspect logs to identify prior direct-origin access within available retention.
7. Rotate secrets/certificates if origin credentials may have been exposed; revoke untrusted credentials.
8. Retest from outside the edge and through the edge; verify legitimate requests still succeed.
9. Record change/audit logs, owners, policy versions, and completion timestamps.

Never merely change DNS to hide the origin. DNS changes may not affect callers that already know the IP, cached records, or legacy hostnames. Remediation must occur at the network/origin listener and connection authentication layers.

## 23. Operational Checklist

- [ ] Request paths and trust boundaries from clients to origin/services are diagrammed?
- [ ] Inventory covers IPv4, IPv6, DNS, load balancers, listeners, ports, and secondary hostnames?
- [ ] Origin resides on a private network or accepts inbound traffic solely from approved edge ranges?
- [ ] Provider IP ranges are pulled from official sources and updated automatically with monitoring?
- [ ] mTLS/origin authentication reinforces network ACLs where appropriate?
- [ ] Edge strips/overwrites client-supplied origin-auth and forwarded headers?
- [ ] Origin validates `Host`/SNI and rejects invalid virtual hosts?
- [ ] Edge-to-origin TLS verifies certificates; verification is never disabled?
- [ ] Management, actuator, metrics, debug, and health listeners are isolated and restricted?
- [ ] Kubernetes/cloud firewalls have no forgotten LBs, NodePorts, IPv6 paths, or legacy listeners?
- [ ] Backend still verifies principals/workloads and enforces object/tenant authorization?
- [ ] Direct-origin tests run from outside the edge across IPv4/IPv6 and required ports?
- [ ] Tests cover header spoofing, `Host`/SNI, mTLS failures, and alternate ingresses?
- [ ] Logs/alerts capture direct-origin attempts, origin-auth failures, and policy drift?
- [ ] Procedures exist for exposure handling, credential rotation, and post-change retesting?

Origin servers should accept traffic solely over designed and authenticated connection paths. Hiding hostnames/IPs reduces discoverability but is never a security boundary. Combine private connectivity or network allowlists, mTLS/origin authentication, `Host`/SNI validation, forwarded-header hygiene, management-plane isolation, and controlled direct-origin testing. Finally, services must still enforce authentication and authorization per endpoint, object, and tenant so a mistake at the edge never becomes unauthorized data access.
