# Designing Defense in Depth for Application Access Paths on Alibaba Cloud

## 1. Objectives and Context

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud across accounts, access control, VPC, ECS, OSS, RDS, containers, serverless, and event integrations. The **Infrastructure and Application Protection** chapter focuses on minimizing the attack surface and limiting blast radius if a single barrier is breached. The lesson **Designing Defense in Depth for Application Access Paths** guides an end-to-end design from the Internet down to business logic and data.

After this lesson, learners will be able to:

1. Map application access flows and identify **trust boundaries** at every hop.
2. Distinguish the functions of Anti-DDoS, Web Application Firewall (WAF), Application Load Balancer (ALB), Cloud Firewall, VPC, security groups, RAM, and in-application controls.
3. Choose the right WAF 3.0 connectivity model: **cloud-native ALB integration** or **CNAME routing**.
4. Protect Internet-to-app traffic (**ingress**), app-to-external connections (**egress**), east–west inter-service flows, and data access.
5. Design authentication, authorization, TLS, secret management, logging, alerting, and response controls.
6. Author a least-privilege access matrix, run safe verification tests, and explain residual limitations.

**Running context:** an online store with a website and API `api.shop.example`, a Java Spring Boot app on ECS or ACK, RDS MySQL storing orders, OSS storing files, an event system, and payment provider integrations. End users connect from the Internet, partners use dedicated APIs, and administrators require an isolated operations channel. This guide focuses on public HTTP(S) paths; branches for API Gateway, private services, and ACK are noted where they differ.

## 2. What Is Defense in Depth?

**Defense in depth** means designing multiple independent yet complementary safeguards so that one bug, misconfiguration, or bypassed control **does not automatically lead to full-system compromise**. Each layer must serve a clear purpose:

- **Prevent:** reject invalid access at the Internet edge, network, and application.
- **Detect:** log suspicious events, configuration changes, intrusions, and anomalous behavior.
- **Contain blast radius:** segment subnets, accounts, and permissions to limit what data and connections a compromised component can reach.
- **Recover:** detect quickly, isolate, rotate credentials, restore services and data, and re-verify controls.

Never measure security by how many security products were purchased. If multiple layers share one flawed assumption (for example, *any request carrying an `X-Forwarded-For` header came from WAF*), the system can still fail.

### 2.1. Core Trust Boundaries

| Boundary | Assets to Protect | Security Assumptions to Prove |
| --- | --- | --- |
| Internet → public entry | DNS, TLS, endpoint availability | Volumetric attack defenses exist; endpoint accepts only required protocols/ports |
| Public entry → edge/L7 | HTTP requests, hostname, URL, body | WAF inspects intended traffic with anti-bypass policies active |
| Edge → ALB / backend | Source identity, TLS, forwarded headers | Only controlled tiers can forward requests to backends |
| ALB → ECS/Pod | Service ports and internal network | Backends expose only needed ports to trusted sources |
| API → business logic | Caller identity, object permissions | Every action and object is authenticated/authorized inside the app |
| App → RDS/OSS/other APIs | Machine credentials, connections, data | Workloads use least privilege and exact network destinations |
| Operations → resources | Console, SSH, Kubernetes API, secrets | Admin access uses strong auth, authorization, auditing, and revocability |

**Key questions at every boundary:** Who may cross? Over what protocol? Where is the rule enforced? What evidence proves enforcement works? If one layer is bypassed, does the next layer still contain impact?

## 3. Threat Model for an Access Path

Before picking Alibaba Cloud services, list assets and attacker paths. A minimal threat table:

| Scenario | Attacker Goal | Primary Mitigation Layers | Limitations to Understand |
| --- | --- | --- | --- |
| Volumetric DDoS (SYN/UDP flood) | Exhaust connections or saturate bandwidth | Anti-DDoS capacity matching risk and plan | HTTP WAF does not replace L3/L4 volumetric defense |
| HTTP flood or bot abuse | Exhaust app resources, scrape data | WAF bot/rate limits, application quotas | IP-based rate limits can hurt users behind NAT |
| SQL injection / XSS / path traversal | Exploit untrusted input | WAF rules + validation/encoding/parameterized queries | WAF has false negatives and false positives |
| Calling origin directly | Bypass WAF, hit backend | Close direct paths, security groups/allowlists matching model | Misconfigured rules can block health checks and cause outages |
| IDOR / broken object authorization | Read another user's orders | **Per-object** permission checks in business logic | A valid JWT does not grant access to every order |
| SSRF from URL-fetch endpoint | Reach metadata or internal systems | Validate URLs/targets, egress controls, ECS IMDS hardening | WAF cannot guarantee catching all SSRF payloads |
| Leaked secret / token / broad RAM rights | Access cloud APIs and data | Least-privilege RAM, Secrets Manager/KMS, rotation, audit | Private subnets do not stop API calls using stolen keys |
| Compromised Pod/ECS | Move laterally, reach RDS or OSS | SGs, NetworkPolicies, VPC segmentation, minimal workload rights | Network isolation does not fix bugs inside the same Pod |
| Out-of-process rule or config changes | Open ports, disable WAF, expose public endpoints | IaC, Cloud Config, action audits, change reviews | Audits must be monitored with assigned owners |

Prioritize by *likelihood × impact*, assigning high priority to public APIs handling sensitive data or transactions. Attackers can traverse normal paths while sending abusive business requests; application security is always mandatory.

## 4. Reference Architecture: User-to-Data Path

### 4.1. Public ALB and WAF 3.0 Cloud-Native Model

```mermaid
flowchart TB
  Client["Customers / mobile apps"] --> DNS["DNS: api.shop.example"]
  DNS --> Edge["Internet-facing ALB (HTTPS 443)"]
  Edge <-->|"SDK request inspection"| WAF["WAF 3.0 cloud-native"]
  DDoS["Anti-DDoS as required"] -.-> Edge
  Edge --> API["Spring Boot API on ECS/ACK<br/>private vSwitch / private IP"]
  API --> RDS[("RDS MySQL<br/>private endpoint")]
  API --> OSS["OSS private bucket<br/>RAM role / proper endpoint"]
  API --> Third["External services / payment API"]
  FW["SG / Network ACL / Cloud Firewall / egress policy"] -. enforces .-> API
  RAM["RAM + Secrets Manager / KMS"] -. identity and secrets .-> API
  O["WAF/ALB access logs, Cloud Firewall logs,<br/>SLS, CloudMonitor/ARMS, ActionTrail"] -. observes .-> Edge
  O -. observes .-> API
```

**Important distinction:** in **WAF 3.0 cloud-native integration with ALB**, WAF uses an SDK embedded inside ALB to inspect requests before ALB forwards them to backends. **WAF is not a separate HTTP gateway sitting in front of ALB on the forwarding path.** Drawing WAF as an upstream reverse proxy in front of ALB in this mode leads to wrong decisions on DNS, certificates, and access limits. Alibaba Cloud documentation updated October 2026 describes this SDK mechanism along with ALB version/region eligibility; see [Enable WAF protection for an ALB instance](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/access-overview).

Target traffic matrix:

```text
Internet: 443/TCP -> ALB public listener
ALB:             -> order-service private-IP:8080 (via server group)
order-service:   -> RDS private endpoint:3306
order-service:   -> inventory-service private endpoint
order-service:   -> external payment per destination/port allowlist
SSH, DB, actuator admin ports: not publicly exposed
```

This design works on standalone ECS, Auto Scaling ECS, or ACK with ALB Ingress; backends hold private IPs. A *private subnet* does not automatically mean zero egress or guaranteed safety: inspect route tables, EIPs, SNAT, security groups, ACLs, and actual endpoints.

### 4.2. WAF CNAME Entry Point Model

When cloud-native integration is unavailable (e.g., unsupported asset/region), WAF 3.0 provides **CNAME record mode**:

```mermaid
flowchart LR
  C[Clients] --> DNS["DNS api.shop.example<br/>CNAME to WAF"]
  DNS --> WAF["WAF 3.0 proxy"]
  WAF --> Origin["Origin: ALB / web server<br/>public reachability per docs"]
  Origin --> App["Private application"]
  App --> DB[("Private RDS")]
```

In CNAME mode, WAF **receives and forwards** valid requests to the origin. Official docs instruct allowlisting **WAF back-to-origin CIDRs** on the origin's security group/firewall and restricting the origin to accept traffic only from those ranges. IP lists can change, so sync them per console guidance rather than hardcoding static samples. If the origin still accepts traffic from all Internet IPs, pointing DNS to WAF does not stop bypasses.

**The two modes do not share interchangeable configurations.** Cloud-native ALB does not switch DNS to a WAF CNAME. CNAME mode requires DNS pointing to WAF plus a valid back-to-origin path. Never enable both modes on the same domain/ALB without a cutover plan, as routing conflicts can drop protection.

Sources: [WAF 3.0 connection methods](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/access-management), [Add a domain to WAF via CNAME](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/add-a-domain-name-to-waf-in-cname-record-mode).

### 4.3. When to Include CDN / ESA / API Gateway in the Path

- **CDN or ESA** can serve as an edge entry point for caching, acceleration, and plan-specific security. When an L7 proxy sits ahead of WAF, configure real client IP trust chains and verify WAF sees accurate IPs. Never assume `CDN → WAF → ALB` ordering applies universally across all modes.
- **API Gateway / APIG** suits publishing APIs needing auth, quotas, routing, and lifecycle governance; never use gateway quotas to replace per-user and per-object authorization in the application.
- **ALB** suits HTTP(S) load balancing, host/path routing, TLS, and health checks; **NLB** suits TCP/UDP/TCPSSL. Choose the right protocol tier before assuming WAF inspects all traffic.
- **PrivateLink / VPC private endpoints** provide private connectivity to supported services, reducing the need for public ingress on internal-only services.

**Design principle:** map the actual forwarding path first, then annotate controls. Owning a product in your account does not mean live traffic passes through or is protected by it.

## 5. Layer 1 – Availability at the Internet Edge

### 5.1. Anti-DDoS and Managing Public Endpoints

Alibaba Cloud provides DDoS protection options by product and tier (such as basic capacity or advanced Anti-DDoS packages). Distinguish:

- **Volumetric/network DDoS:** traffic floods, SYN/UDP floods saturating bandwidth and network tables.
- **Application-layer floods:** syntactically valid HTTP requests exhausting CPU/DB; mitigate via URL limits, behavioral rules, account quotas, and cost controls.
- **Application resilience:** WAF and Anti-DDoS reduce attack volume, yet queues, circuit breakers, bounded autoscaling, and caching prevent cascading business-tier collapse.

During planning, document baseline QPS/bandwidth, acceptable outage thresholds (resilience RTO/RPO), alert targets, and diversion/recovery workflows. Never claim every Anti-DDoS tier defends equally against all HTTP flood patterns.

### 5.2. Minimizing Attack Surface

Publish only endpoints that require external access. Never expose SSH `22`, MySQL `3306`, Redis `6379`, Spring Boot admin Actuator endpoints, Kubernetes API, or internal admin consoles for "testing convenience."

Isolate administrative interfaces behind VPN, Bastionhost, or strong authentication; avoid relying on IP allowlists alone for sensitive data. On ALB, audit listeners, domains, and public endpoints; on ECS/ACK, audit EIPs and any `LoadBalancer` Services outside the primary ingress path.

## 6. Layer 2 – TLS and HTTP Protection at WAF/ALB

### 6.1. TLS as the Transport Barrier

On public listeners:

1. Enforce HTTPS 443 with valid domain certificates; manage certificates in Certificate Management Service and monitor expirations.
2. Select TLS security policies favoring TLS 1.2/1.3 and strong cipher suites matching client compatibility.
3. Redirect HTTP 80 to HTTPS if serving browsers; reject plaintext downgrade on APIs.
4. Evaluate mTLS for partner APIs or sensitive channels when supported by ALB/listener and clients.
5. Decide explicitly whether ALB → backend uses HTTPS; if enabled, verify backend certificate/identity validation settings. **Client → ALB TLS does not automatically encrypt ALB → backend.**

ALB supports TLS security policies and mTLS on eligible editions/listeners; see [TLS security policy](https://www.alibabacloud.com/help/en/slb/application-load-balancer/tls-security-policies) and [Manage certificates](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-certificates).

### 6.2. WAF 3.0 and Rule Groups

For HTTP(S) sites and APIs, layer controls sequentially:

| Rule / Signal | Purpose | What to Tune |
| --- | --- | --- |
| Core protection (SQLi, XSS, common exploits) | Block malicious payloads | Watch for false positives on valid APIs |
| HTTP flood protection / rate limiting | Cap excessive request rates | Scope rules by endpoint, method, user/IP |
| Bot management | Curb automated scraping/abuse | Avoid blocking valid API clients by default |
| IP/geolocation access policy | Limit public reachability | Account for mobile carriers, VPNs, customer regions |
| Custom rules for `/admin/*`, `/login`, `/checkout` | Harden sensitive endpoints | Preserve health checks and third-party webhooks |
| Log/attack analytics | Analyze patterns and tune rules | Redact tokens and unnecessary PII |

**Example:** `POST /orders` averages 50 real RPS, then receives 500 RPS from unknown clients. Start with behavioral rate limiting tied to verified identity, path, and time window in monitor/count mode if supported, switching to block after checking false positives. A rigid "100 req/IP/min" cap without accounting for shared NAT can lock out valid shoppers.

WAF is an L7 defense layer; it does not replace prepared statements, CSP/output encoding, contextual CSRF checks, authentication, authorization, or library patching.

### 6.3. Preventing WAF Bypasses

**With cloud-native ALB:** confirm ALB is added to WAF and shows protected status in the proper edition, region, and account. Because WAF integrates into ALB, requests hitting that ALB listener are inspected. Still, ensure **no secondary public ECS, NLB, Ingress, or subdomain** routes directly to the same app without that protection.

**With CNAME:** point the domain to WAF's CNAME; lock down the origin to accept only WAF back-to-origin IPs/approved paths. Track IP list updates while preserving dedicated health checks and admin access. Switching DNS while leaving the origin open to `0.0.0.0/0` leaves WAF bypassable.

**In all models:** never blindly trust client-sent `X-Forwarded-For` headers—attackers can forge them. Trust only managed proxy chains, configuring trusted proxies / real-IP extraction at the ingress tier; the application must know exactly which proxies may set the value. ALB has a separate setting for `X-Forwarded-Proto`; documentation notes enabling it manually when backends must detect original HTTPS. Misconfiguration causes redirect loops or scheme spoofing.

## 7. Layer 3 – Network Segmentation and Private Backend Access

### 7.1. VPC, vSwitch, Security Group, Network ACL

Minimal design across two Availability Zones:

```text
VPC shop-prod (illustrative CIDR: 10.20.0.0/16)
  public edge: internet-facing ALB, 2 zones
  private-app-a: 10.20.10.0/24  [ECS/pods]
  private-app-b: 10.20.11.0/24  [ECS/pods]
  private-db-a:  10.20.20.0/24  [RDS access]
  private-db-b:  10.20.21.0/24  [DB topology per service]

Internet -> 443 ALB -> app:8080 -> RDS:3306
                    \-> inventory private service
```

CIDRs, subnets, and zone layouts here are **design illustrations**, not instructions to manually create RDS infra. RDS is managed; network placement and multi-zone capability depend on edition/configuration.

- **Security groups (SG):** filter traffic to/from ECS/ENIs; open backend ports only to ALB or valid callers per supported rule/resource types. Never open the entire VPC when one service needs access.
- **Network ACLs (NACL):** stateless vSwitch/subnet filtering; account for return traffic and ephemeral ports. Use where clear segmentation adds value without creating unmaintainable rule sprawl.
- **Cloud Firewall:** centralizes visibility/enforcement at Internet/VPC/NAT boundaries for traversing traffic. Buying Cloud Firewall does not automatically inspect intra-subnet traffic or every packet.
- **ACK NetworkPolicy:** segments Pod-to-Pod flows when supported and enforced by the CNI; node/ENI SGs cannot substitute for all intra-cluster Pod rules.

### 7.2. Least-Privilege Access Matrix

| Source | Destination | Port / Protocol | Decision |
| --- | --- | --- | --- |
| Internet | Public ALB | TCP 443 | **Allow** via listener with WAF protection |
| Internet | Private app ECS/Pod IP | TCP 8080 | **Deny** (no public route) |
| Internet | RDS/Redis/SSH | 3306/6379/22 | **Deny** |
| ALB backend traffic | API service | TCP 8080 or backend HTTPS port | **Allow** from actual ALB backend sources |
| API service | Inventory private service | Internal API port | **Allow** with service-to-service auth |
| API service | RDS MySQL | TCP 3306 | **Allow** scoped to resource and limited DB account |
| API service | Payment provider | TCP 443 | **Allow** per maintained egress policy |
| API service | Rest of Internet | All | **Deny** by policy with listed required exceptions |
| Bastion/VPN admin | Admin channel | Admin port only | **Allow** for authorized principals |

This is a **logical matrix**; during implementation, map each row into SGs, NACLs, Cloud Firewall, routes, NetworkPolicies, and DB allowlists where each control enforces. For ALB, actual backend source IPs and SG bindings depend on ALB type and architecture; follow documentation and test health checks plus valid requests. Never copy unverified IPs into production SGs.

### 7.3. Passing Network Checks Does Not Grant Business Privileges

Suppose an attacker compromises a Pod in the application vSwitch. SGs might still let that Pod call `inventory-service` or RDS if overly broad. Therefore:

- Enforce service identities or scoped short-lived tokens and service-to-service auth (mTLS where appropriate).
- Grant least-privilege DB users (e.g., the order service user has no `DROP TABLE` rights).
- Scope namespaces/Pods/workloads and compute limits via policies; drop OS/container privileges.
- Isolate highly sensitive data/workloads into separate networks/accounts when risk requires it.

## 8. Layer 4 – Authentication, Authorization, and Business Security

### 8.1. Authentication and Authorization Are Separate Steps

**Authentication (AuthN):** who is calling? E.g., an OAuth2/OIDC token valid in signature, issuer, audience, and expiry.  
**Authorization (AuthZ):** is this caller allowed to perform this action **on this specific object**?

A valid JWT for `user-A` must never read `/orders/123` if order 123 belongs to `user-B`. WAF cannot infer order ownership stored in your database.

Recommended application rules:

1. Rely on trusted identity providers; validate tokens at the API gateway (if present) and re-verify inside services when trust boundaries require it.
2. Enforce scopes/roles and object ownership (tenant ID / owner ID) in the service executing business logic.
3. Deny by default on unconfigured endpoints; never treat hiding UI buttons as security.
4. Rate-limit by authenticated principal, tenant, API key, and endpoint; enforce contractual quotas at the gateway if needed.
5. Prevent replay on sensitive operations using nonces/idempotency keys, TTLs, or transaction state machines.
6. Use parameterized queries, validation, and output encoding in code; WAF does not fix these logic flaws.

### 8.2. Spring Boot Resource Server Example

The configuration below illustrates an **in-application** defense layer. It assumes Spring Security OAuth2 Resource Server dependencies, a real identity provider, and verified issuer/audience validation. Domain values are placeholders:

```yaml
# application.yml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.org/realms/shop
```

```java
package com.example.shop.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/info").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt());
        return http.build();
    }
}
```

In controllers/services, verify scopes and then enforce domain ownership:

```java
@PreAuthorize("hasAuthority('SCOPE_orders.read')")
public OrderDto getOrder(String orderId, String principalId) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow(() -> new NotFoundException("Order not found"));

    if (!order.getOwnerId().equals(principalId)) {
        // Avoid leaking details of another user's order.
        throw new AccessDeniedException("Not permitted");
    }
    return OrderDto.from(order);
}
```

This is **conceptual code** for method-level authorization; `OrderDto`, `orderRepository`, `NotFoundException`, principal extraction, and error mapping are omitted, so it is not a standalone compilable project. In real apps, **extract `principalId` from `SecurityContext`/verified token**, never from client-supplied body/query parameters. Always verify **audience**, issuer, expiry, and signature per your IdP. CSRF design depends on whether the API uses Bearer tokens in `Authorization` headers or cookie-based sessions; never disable CSRF blindly across web apps.

## 9. Layer 5 – Outbound Connections, SSRF, and Cloud Permissions

### 9.1. Egress Is Also a Security Boundary

An API offering "import image from URL" can be abused to call internal endpoints, metadata services, or payment backends. Strong ingress controls do not stop requests **initiated outbound by the server** after parsing input.

Practical controls:

- Allow imports only from approved hosts/schemes; resolve DNS and re-check target IPs even after redirects to defeat DNS rebinding and SSRF.
- Reject link-local, loopback, private, and metadata IPs unless strictly required; check both IPv4 and IPv6.
- Use Cloud Firewall NAT Firewall, egress gateways, routes/ACLs/NetworkPolicies matching architecture to govern outbound paths. A NAT Gateway itself primarily performs address translation and does not replace security policies.
- Never forward internal credentials, cookies, or `Authorization` headers to client-supplied hosts.
- Enforce tight timeouts, max response sizes, redirect limits, and allowed URI schemes on outbound HTTP clients.

Attack flow to block:

```mermaid
sequenceDiagram
  participant U as Attacker
  participant A as /import?url=...
  participant M as ECS Metadata service
  participant P as Alibaba Cloud API
  U->>A: URL pointing to metadata endpoint
  Note over A: URL/IP check, egress policy, IMDS hardening
  A--xM: Reject unapproved destination request
  Note over M,P: If metadata leaks and RAM role is too broad,<br/>credentials can be abused
```

### 9.2. ECS Instance Metadata Service (IMDS) and RAM

ECS documentation recommends **Security Hardening Mode**, requiring a session token to query metadata (IMDSv2) to mitigate SSRF stealing temporary credentials. On new ECS instances, enable hardened metadata access; on existing workloads, verify SDKs/agents/clients support IMDSv2 before enforcing token-only mode across all nodes. ACK imposes specific cluster/component version requirements for hardened-only mode.

Assign RAM roles to ECS/workloads instead of storing long-lived AccessKeys in files. Roles must still follow **least privilege**: a role reading one OSS prefix must never have `oss:*` across all buckets, and an order service must never manage IAM/RAM.

Sources: [ECS metadata security hardening](https://www.alibabacloud.com/help/en/ecs/user-guide/access-instance-metadata-using-hardened-only-mode), [ACK hardened IMDS](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/secure-access-to-ecs-instance-metadata).

### 9.3. Data, Secrets, and Storage

| Asset | Minimum Controls |
| --- | --- |
| Payment secrets and API keys | Secrets Manager, KMS encryption where appropriate, scoped read access, and rotation |
| RDS | Private access, restricted IPs/DB accounts, TLS as required, backups/PITR and restore tests |
| OSS | Private buckets, prefix/action-scoped policies/roles; short-lived presigned URLs for direct downloads |
| Logs and traces | Mask tokens/passwords/PII, minimal retention, RBAC access, query auditing |
| Backups | Encryption, privilege separation so app accounts cannot delete all backups |
| Container images | Private registry, image scanning, base image control, signing where appropriate |

**Never place secrets into diagrams, logs, URL query strings, ECS user-data, or repositories.** If a token leaks, deleting it from Git is insufficient: revoke/rotate it and audit usage logs.

## 10. Layer 6 – Observability, Auditing, and Response

Defense in depth must tell you *how many requests each layer blocked, whether valid users were harmed, and how bypasses are detected*.

| Telemetry Source | Investigative Question | Correlation Example |
| --- | --- | --- |
| WAF Security Report / logs | Which requests were blocked, by which rule, from where? | One IP firing thousands of requests at `/login` |
| ALB access logs / health checks | HTTP status, request time, target health? | 5xx surge right after a rule or listener change |
| Cloud Firewall / NAT Firewall | Any anomalous outbound connections? | ECS calling hosts outside the payment provider list |
| Security Center / Cloud Config | Vulnerabilities, widened cloud configs, host anomalies? | Security Group opened `0.0.0.0/0` on port 3306 |
| ActionTrail | Which user/role modified cloud service configs? | API altering ACL/WAF/SG outside maintenance window |
| SLS / Application logs | Auth failures, AuthZ denials, business anomalies? | Sequential `403`s across many `orderId`s |
| ARMS APM / CloudMonitor | Latency, error rate, saturation, availability? | `/checkout` slow despite normal CPU |

Standardize safe labels like service, environment, region, deployment version, request ID, and trace ID for correlation. Never place full access tokens, emails, card numbers, or order payloads into metric labels or logs.

### 10.1. Alerts Across the Defense Chain

Sample alert set (tune to baseline):

- **WAF block rate** spikes sharply, especially on `/login` or `/checkout`: distinguish bots from false positives.
- **ALB 4xx/5xx** spikes after rule/listener rollout: isolate whether WAF, ALB, or app generated the status.
- **App AuthZ denials** spike for one principal/tenant: investigate enumeration/IDOR.
- **Cloud Firewall egress denials** spike: legitimate dependency change or exfiltration attempt?
- **ActionTrail** records SG opening to Internet or WAF disabled: trigger immediate review.
- **Unexpected DB access** from an unapproved workload: verify roles/accounts and segmentation.

Never measure security merely by "WAF blocked many requests." One bypassed request leaking all data is far worse than millions of blocked probes.

### 10.2. Runbook Template When a Bypass Is Detected

1. Identify the actual entry point: domain, public IP, ALB/CLB/NLB, ECS EIP, `LoadBalancer` Service, port.
2. Compare WAF logs with ALB and backend logs over the same window; if the backend saw requests absent from WAF logs, check alternate paths or sampling/retention gaps.
3. Inspect SGs, listeners, ACLs, WAF onboarding, and DNS. Snapshot configurations before editing.
4. Close the unauthorized path at the proper layer while preserving health checks and admin paths.
5. Audit app logs, cloud audit logs, and credentials/tokens used during the exposure window.
6. Confirm valid requests continue working, then add automated checks to prevent recurrence.

## 11. Sequenced Implementation and Layer-by-Layer Verification

Recommended sequence for a public Java app on ECS/ACK:

**Step 1 – Identify assets.** Inventory domains, public IPs, source code, backend ports, RDS/OSS, workload identities, customer/partner traffic types, and RTO/SLO.

**Step 2 – Map the access path.** Choose a single primary WAF model: cloud-native WAF 3.0 on ALB **or** WAF CNAME. Define TLS termination, health checks, and real client IP extraction.

**Step 3 – Harden networking.** Place app and DB in private networks, build SG allowlists, restrict egress, and verify private endpoint settings. On ACK, add NetworkPolicies where supported.

**Step 4 – Enable TLS and identity.** Configure ALB HTTPS listeners/certificates/TLS security policies, OAuth2/OIDC or suitable auth, API authorization, and object ownership checks.

**Step 5 – Activate WAF and Anti-DDoS.** Onboard ALB or DNS CNAME; test safe rules in staging, tune from logs; select Anti-DDoS tiers aligned with traffic risk.

**Step 6 – Enforce cloud permissions.** Separate RAM admin/operator/workload roles, use Secrets Manager/KMS, close public DBs, and enable IMDS hardening once workloads are ready.

**Step 7 – Enable telemetry.** Collect access logs, security/audit logs, app metrics, and alerts; define alert owners and retention.

**Step 8 – Controlled testing.** Test valid requests, missing tokens, cross-object access, out-of-path origin calls, direct DB probes, HTTPS redirects, health-check failures, and disallowed egress.

**Step 9 – Rollout and rollback.** Manage via peer-reviewed IaC, roll out incrementally, and monitor errors; on WAF, keep a controlled procedure to disable false-positive rules while preserving remaining protection.

### 11.1. Non-Intrusive Test Suite to Prove Architecture

Run against an authorized staging environment using placeholder domain `api.shop.example`:

```bash
# 1) Valid HTTPS to edge (replace with real domain and endpoint).
curl -I https://api.shop.example/public/info

# 2) Protected API must reject missing credentials.
curl -i https://api.shop.example/orders

# 3) Check nonexistent route error handling.
curl -i https://api.shop.example/route-does-not-exist

# 4) Verify HTTP -> HTTPS redirect if HTTP listener exists.
curl -I http://api.shop.example/public/info
```

Never run attack scripts, stress floods, or vulnerability scanners on production just to prove WAF works. In staging, use test requests aligned with official WAF guidance or agreed application test cases, backed by log/report evidence.

Expected outcomes tailored to your API:

| Check | Expected Result | If Failed, Inspect |
| --- | --- | --- |
| Valid HTTPS | Succeeds with matching domain certificate | DNS, listener, certificate, health check |
| Auth-required route without token | `401` or proper rejection | Spring Security / auth gateway |
| Valid token without order ownership | `403`/`404` per disclosure policy | Object-level authorization |
| Direct call to private ECS/RDS from Internet | Connection cannot be established | EIP, SG, public endpoint, routes |
| WAF-protected path | Valid traffic logged; rule test case blocked as configured | WAF onboarding, mode, rules, logs |
| API outbound call to disallowed host | Rejected by app or egress policy | SSRF validation, Cloud Firewall/routes |
| Misconfigured new WAF rule | Specific rule rolled back; app recovers | Audited changes, staged rollout |

**Note:** `401`/`403`/`404` codes vary by app policy. HTTP 403 alone does not prove WAF blocked the request; verify which layer emitted the response via logs/correlation. For WAF 3.0 with ALB, Alibaba Cloud uses distinct block statuses in official test cases; never infer WAF health from a single arbitrary probe.

## 12. Common Design Mistakes

### 12.1. "WAF Is Enabled, So App Security Isn't Needed"

False: WAF lacks business-authorization context and cannot catch every payload. AuthN/AuthZ, input validation, parameterized queries, secret hygiene, and patching remain mandatory.

### 12.2. "DNS Points Through WAF, So Nobody Can Reach the Origin"

False in **CNAME** mode if the origin remains directly reachable. Allowlist WAF back-to-origin CIDRs and track IP changes. In **cloud-native ALB** mode, the analogous mistake is leaving secondary origins/ports/services exposed outside the protected ALB.

### 12.3. "Enabling TLS on ALB Equals End-to-End Encryption"

That only guarantees TLS on client → ALB. ALB → backend depends on server group protocols and certificate validation. VPC SGs protect network reachability, not encryption behind ALB.

### 12.4. "Every `X-Forwarded-For` Holds the Real Client IP"

Clients can spoof headers. Trust only managed proxies along your actual path and configure CDN/ESA (if present), WAF, ALB, and app consistently. Never rely on unverified IP headers alone to grant access or bypass auth.

### 12.5. "Private Subnets Guarantee Zero Outbound Data Leakage"

If NAT, proxies, or Internet routes exist, workloads still have egress. Govern destinations, DNS, protocols, and audits. Cloud Firewall / NAT Firewall only enforce policies on traffic crossing managed boundaries.

### 12.6. "Passing Health Checks Means the Network Is Secure"

Health checks only prove targets answer the probe source; they do not prove SGs block other paths, DBs are private, or AuthZ works. Equally, avoid blocking health-check sources while locking down SGs or ALB will drop all backends.

## 13. Hands-On Exercise: Designing and Protecting an Order System Access Path

**Requirement:** design the access path for a Java Spring Boot order API on Alibaba Cloud across 2 AZs, exposing one HTTPS domain with private RDS MySQL. Example endpoints:

- `GET /public/info`: public non-sensitive info.
- `POST /orders`: requires scope `orders.write`.
- `GET /orders/{id}`: requires scope `orders.read` and ownership check.
- `POST /webhooks/payment`: accepts only validly signed partner requests; validates payload and prevents replay.
- `/actuator/health`: serves health checks over controlled networks; never expose extra actuator endpoints publicly.

### 13.1. Deliverables

1. **Path diagram:** explicitly show cloud-native WAF on ALB or CNAME; mark TLS termination, backend routing, RDS, and egress.
2. **Trust boundary table:** at least 5 boundaries specifying source/destination, allow conditions, and observability.
3. **Network rule matrix:** source–destination ports, allowed flows, and denied flows.
4. **Application controls:** authentication, scopes, ownership checks, and webhook verification.
5. **Test scenarios:** at least one valid request, missing token, cross-object attempt, direct Internet DB probe, and authorized origin-bypass check.
6. **Runbook:** detecting a WAF false positive and an unprotected entry point.
7. **Cost assessment:** itemize ALB, WAF, advanced Anti-DDoS (if needed), Cloud Firewall, logs/telemetry, and ops impact.

### 13.2. Example Proposed Policy Table

| Endpoint / Resource | Valid Source | Mandatory Controls | Deny |
| --- | --- | --- | --- |
| `GET /public/info` | Public via WAF + ALB | HTTPS, WAF policy, rate limit | Origin bypass |
| `POST /orders` | Valid end user | HTTPS, JWT/OIDC, scope, validation | Anonymous or wrong scope |
| `GET /orders/{id}` | Order owner / authorized staff | Scope + ownership/tenant check | Valid token lacking object ownership |
| `POST /webhooks/payment` | Payment provider | HTTPS, signature + timestamp/nonce + idempotency | Invalid signature, replay |
| Detailed Spring Boot actuator | Operator on private channel | RBAC and network controls | Public Internet |
| RDS MySQL | Authorized API workload | Private endpoint, DB privileges, TLS if required | Direct Internet |
| OSS invoice bucket | Scoped order service role | RAM policy / object access policy | Public list/write |

### 13.3. Evaluation Criteria

Work passes when it demonstrates **three independent scenarios**: (1) edge DDoS/HTTP flood does not expose the DB; (2) bypassing WAF via an unintended path still hits network blocks and app defenses; (3) user A's valid token cannot access user B's order. Tests require evidence such as policy configs, access logs, or staging measurements; a screenshot saying "WAF enabled" is insufficient.

### 13.4. Self-Check Questions

1. Why should cloud-native WAF 3.0 on ALB not be drawn as a standalone reverse proxy ahead of ALB?
2. With WAF CNAME mode, how can switching DNS without restricting origin IPs be bypassed?
3. Why can `X-Forwarded-For` not be blindly trusted?
4. How do IAM/RAM policies and database access policies govern two different permission domains?
5. A request carries a valid signed JWT yet reads someone else's order—which defense layer failed?
6. Which layer reduces blast radius if a compromised ECS attempts outbound cloud API calls?
7. Why must ALB health checks be re-verified after tightening security groups?
8. How do you prove WAF blocked a request via a specific rule rather than confusing it with an app-returned 403?
9. What indicates a defensive layer exists on a diagram yet sits off the live traffic path?
10. When preparing to scale, what trade-offs balance log sampling/retention, cost, investigative depth, and data compliance?

## 14. Operations and Policy Maintenance Guide

Secure architectures require ongoing maintenance:

- **Manage via IaC:** peer-review changes to SGs, listeners, WAF policies, firewalls, IAM/RAM, and DNS; separate staging from production.
- **Detect configuration drift:** use Cloud Config where suitable, checking ALB WAF coverage and public exposure; review before auto-remediating to avoid availability impact.
- **Periodic bypass and recovery drills:** within authorized staging scope, verify no new public endpoints appeared, health checks stay healthy, and egress rules hold.
- **Control costs:** multiple layers bill by instance, bandwidth, requests, rules, and log volume; check regional/edition pricing and track budgets.
- **Incident operations:** maintain owners, maintenance windows, runbooks, log correlation, temporary mitigations, and postmortems.
- **Do not expect one rule to solve everything:** tune WAF false positives; test AuthZ across roles and objects; verify firewalls inbound and outbound.

For WAF-enabled ALB, upgrading ALB edition may incur extra ALB fees alongside WAF's product billing. Check pricing before enabling broadly, especially in multi-instance lab environments.

## 15. Official Alibaba Cloud References

Use these docs to check region, edition, and version prerequisites before deployment:

1. [WAF 3.0 – Enable WAF protection for an ALB instance](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/access-overview): SDK/cloud-native mechanics, eligibility, and cost notes.
2. [WAF 3.0 – Connection methods](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/access-management): comparing cloud-native vs. CNAME.
3. [WAF 3.0 – Add a domain name in CNAME record mode](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/add-a-domain-name-to-waf-in-cname-record-mode): DNS, back-to-origin CIDRs, and anti-bypass.
4. [ALB – Enable WAF protection](https://www.alibabacloud.com/help/en/slb/application-load-balancer/enable-waf-protection-for-alb): WAF-enabled edition, ALB prerequisites, and headers.
5. [ALB – TLS security policies](https://www.alibabacloud.com/help/en/slb/application-load-balancer/tls-security-policies): selecting TLS versions and cipher suites.
6. [ALB – Manage certificates](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-certificates): HTTPS certs and mTLS by edition.
7. [Cloud Firewall – What is Cloud Firewall](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/product-overview/what-is-cloud-firewall): Internet/VPC/NAT boundaries and differences among WAF, CFW, Anti-DDoS.
8. [Cloud Firewall – NAT Firewall](https://www.alibabacloud.com/help/en/cloud-firewall/cloudfirewall/nat-firewalls): governing egress via NAT Gateways.
9. [ECS – Security best practices](https://www.alibabacloud.com/help/en/ecs/user-guide/best-security-practices): VPC segmentation, security groups, and defense selection.
10. [ECS – Hardened-only instance metadata access](https://www.alibabacloud.com/help/en/ecs/user-guide/access-instance-metadata-using-hardened-only-mode): anti-SSRF and IMDSv2 configuration.
11. [ACK – Secure access to ECS instance metadata](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/security-and-compliance/secure-access-to-ecs-instance-metadata): hardened mode prerequisites on ACK nodes.
12. [Cloud Config – ALB WAF rule](https://www.alibabacloud.com/help/en/cloud-config/latest/enable-web-application-firewall-protection-for-alb-instances): drift checks for ALB without WAF enabled.

**Practical takeaway:** a secure application path requires **the right routing** (no bypasses), **the right permissions** (network, workload, and business logic), **visibility** (logs and alerts), and **recoverability**. Every barrier must be verified through real behavior rather than console toggle status.
