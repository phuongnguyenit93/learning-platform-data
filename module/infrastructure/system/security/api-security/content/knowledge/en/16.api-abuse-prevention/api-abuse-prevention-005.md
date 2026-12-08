# Avoiding Blocking All Legitimate Users Behind NAT

An IP address does not equal one user. In home networks, offices, schools, mobile networks, and many VPNs, dozens or thousands of people can share a single public IP to reach the Internet. Carrier-Grade NAT (CGNAT) operated by ISPs can concentrate traffic from many subscribers onto a small pool of public IPs. If an API sets a low per-IP request threshold and blocks the entire IP when exceeded, one person's behavior can disrupt service for countless innocent users.

This is a critical problem in API abuse prevention: the system must detect and mitigate abusive behavior while preserving access for legitimate users sharing a network address. An IP is a useful signal about connection origin, but is insufficient to represent the identity, permissions, or trustworthiness of individual callers.

Within `SECURITY_API_SECURITY`, anti-abuse decisions should combine verified identity, API key/client, tenant, session, endpoint, behavior, request cost, and network signals. Responses should target the risky actor or action when sufficient evidence exists; IP-based limits primarily support edge protection and detecting broad traffic anomalies.

## 1. Why Do Multiple Users Share One IP?

### 1.1. NAT in Home and Corporate Networks

Network Address Translation (NAT) allows multiple devices to use private IP addresses internally while sharing one or a few public IPs on the Internet. Office routers, schools, hotels, or cafés commonly operate this way.

For example, an office with 300 employees might share just two public IPs. If each IP is capped at 100 requests/minute, peak hours could throttle the entire office even while every employee uses the API normally.

### 1.2. Carrier-Grade NAT (CGNAT)

Mobile carriers or ISPs can use CGNAT to share a single public IPv4 address across many subscribers. Users have no control over whom they are grouped with. A single abusive subscriber can drive up traffic on the shared IP and impact others if the API enforces rigid IP blocks.

### 1.3. VPNs, Proxies, and Centralized Networks

Corporate VPNs, secure web gateways, university proxies, and commercial VPN services funnel many users through a handful of egress IPs. That IP reflects the organization's or provider's exit point, not an individual device or user.

### 1.4. IPv6 Also Has Shared Structures

IPv6 reduces the need for NAT in many networks, yet does not eliminate all forms of address sharing or proxying. A single device can use multiple temporary addresses; a network shares a prefix; proxies or gateways can still aggregate many clients. Rate limiting by individual IPv6 address can be bypassed by rotating addresses within the same prefix, whereas blocking an overly broad prefix can impact many people.

Therefore, never assume one IP equals one user, nor assume one prefix equals one organization or one actor.

## 2. Risks of Using IP as the Sole Identifier Key

A simplistic design typically creates buckets by IP:

```text
rate_limit_key = client_ip
if requests_from_ip > threshold:
    block(client_ip)
```

This approach easily causes false positives:

- One high-volume user pushes the entire group sharing that IP over the threshold.
- One malicious user can exhaust the shared quota of an office or mobile network.
- Concurrent legitimate requests during peak hours get mistaken for an attack.
- A VPN or proxy IP with poor reputation causes new users to be rejected even when their accounts and behavior are normal.
- When IPs change or attackers use a botnet, IP blocking still fails to stop the actual actor.

The consequence harms availability and creates an indirect DoS vector: an attacker only needs to share a network with victims and generate enough requests to trigger the block. This is collateral damage caused by the anti-abuse mechanism itself.

IPs remain useful for coarse pre-authentication throttling, burst detection, spotting multiple accounts from one origin, and protecting infrastructure. However, blocking an IP requires appropriate thresholds, expiration, endpoint scope, and evidentiary standards.

## 3. Identifying Actors Across Multiple Dimensions

Instead of relying on IP as the sole identifier, build limit keys across multiple dimensions with varying trust levels.

| Signal | Represents | Appropriate Usage |
|---|---|---|
| Authenticated User ID | User account | Primary per-user quotas and rate limits |
| API key/client ID | Integration or workload | Dedicated limits for calling applications |
| Tenant/account ID | Customer or organization | Aggregate quotas preventing key/user splitting to bypass caps |
| Session ID | Specific login session | Restricting bursts and behavior within one session |
| Device/app instance ID | App installation or registered device | Supplementary signal, not absolute identity proof |
| IP address | Observed network egress point | Coarse limits, risk signals, and burst detection |
| IP prefix/ASN | Address block or provider network | Aggregate traffic analysis; exercise caution when blocking |
| Endpoint/action | Function being invoked | Tailored thresholds by cost and risk |
| Destination/resource | Target email, phone number, or object | Preventing spam and abuse targeting a specific resource |

An authenticated request can be constrained using a combination:

```text
user:U123 + endpoint:search
tenant:T15 + endpoint:export
api_key:K88 + endpoint:orders-write
session:S456 + action:send-otp
ip:203.0.113.10 + endpoint:login
```

These buckets serve distinct goals. The user bucket protects an account; the tenant bucket protects total customer quota; the IP bucket detects bursts at a network origin. Avoid collapsing everything into one point and blocking all dimensions when a single bucket hits its threshold.

### 3.1. Prioritizing Authenticated Principals

After authentication, user ID, client ID, or API key ID is typically a better key for business quotas. A user sharing an IP with 200 others still has their own quota. If that user abuses the export endpoint, the system can throttle that user's exports without blocking routine read access for the entire office.

For anonymous endpoints like login, signup, or password reset, no trusted principal exists yet. Combine IP, destination, temporary session/cookies, challenges, and behavioral signals. Once a user logs in successfully, transition to account/session/client buckets as appropriate.

### 3.2. Tenant Quotas Against Identity Splitting

If quotas attach solely to users or API keys, an organization could create multiple accounts/keys to bypass caps. For customer-metered resources, enforce an aggregate quota at the tenant or account level. Tenant ID must come from the verified security context or server-side mapping, never from client-declared headers/bodies.

### 3.3. Device ID as a Secondary Signal

An app may have an installation ID or device registration ID, but these values can be reset, copied, or spoofed. Device ID does not replace authentication and should not be the sole reason to block. Avoid excessive fingerprinting or collecting unnecessary device attributes; device identification data must have a clear purpose, retention limit, and access control.

## 4. Designing Layered Rate Limits to Minimize Collateral Damage

Effective rate limiting typically uses multiple tiers:

1. **Global/edge limit:** protects the gateway, TLS termination, and infrastructure from volumetric traffic.
2. **IP/network limit:** detects bursts or abnormal automation from a single source; thresholds must account for shared networks.
3. **Principal limit:** enforces quotas by user, API key, client, or session.
4. **Tenant limit:** controls total resources per organization.
5. **Endpoint/action limit:** enforces limits tailored to cost and sensitivity.
6. **Resource/destination limit:** caps repeated actions targeting the same email, phone number, object, or resource.

For instance, an OTP sending endpoint can enforce a per-phone cooldown, per-account cap, IP burst cap, and aggregate tenant quota. If a shared IP sends many OTPs because hundreds of employees are legitimately logging in, destination/account buckets distinguish individual requests; the IP bucket can alert or apply selective challenges instead of locking everyone out.

### 4.1. IP Limits Should Be Broader Than Principal Limits

For potentially shared networks, IP thresholds generally need to be higher than user/session thresholds. A token bucket can be used for IPs to permit short bursts during peak hours while capping long-term average rates. Specific thresholds must derive from real traffic and load testing rather than one default number across all endpoints.

IP limits can vary by endpoint: login and token-issuance endpoints require pre-authentication protection; export endpoints can prioritize account/tenant quotas since costs tie to authenticated callers.

### 4.2. Preventing One User from Exhausting a Shared IP Quota

With only an IP bucket, one bursty client can drain the shared quota. Combine:

- Per-user/session buckets to constrain authenticated actors.
- An IP aggregate bucket with sufficient capacity to absorb legitimate shared-network traffic.
- Per-IP concurrency caps to curb abnormal simultaneous connections, sized appropriately for large proxies/NATs.
- Fair scheduling or quota reservations so one principal cannot monopolize worker/connection pools.
- Risk-based throttling focused on principals showing anomalous behavior.

Absolute fairness cannot be guaranteed by a single IP counter. High-traffic systems must also control concurrency and admission at the principal/tenant level.

## 5. Distinguishing Volumetric Abuse from Account-Level Abuse

The two situations require different responses.

| Situation | Indicators | Appropriate Response |
|---|---|---|
| Volumetric traffic from one source | Total traffic surges, many principal-less requests, or abnormal connections | Edge throttling, connection caps, challenges, or temporary source block with clear evidence |
| One user abusing the API | One account excessively calling export/search/OTP | Throttle or temporarily restrict that user's action |
| One API key generating abnormal load | One integration shows a sudden request rate/cost spike | Limit key/client, notify owner, revoke if compromised |
| Multiple legitimate users on one IP | Many independent principals, diverse behavior, workday traffic rise | Preserve access; raise IP threshold, enforce principal quotas, monitor |
| Many fake accounts from one network | New accounts, identical request patterns, repeated destinations, or automation | Risk scoring, account/session challenges, signup/destination limits |
| One actor distributed across many IPs | Same account/key/session or business pattern appearing across sources | Limit by principal/resource regardless of IP |

High aggregate IP traffic alone does not prove every user behind that IP is malicious. Examine distinct principal counts, activity history, endpoints, destinations, frequency, cost, and authentication outcomes before acting.

## 6. Risk Scoring and Progressive Response

Rather than jumping directly from "normal" to "block IP," build a risk score from multiple signals. For example:

- Request rate significantly elevated above the principal's baseline.
- Repeated failed credential attempts on the same account or session.
- Many new accounts created from one source in a short time.
- One destination receiving excessive OTPs/emails.
- One client repeating identical requests or creating unused objects.
- High-cost requests, unusual payloads, or automated patterns.
- IP belonging to a risky hosting/proxy network reputation, treated solely as a secondary signal.
- Multiple independent principals on the same IP with long histories and normal behavior, which can indicate a shared network.

Risk scores should attach to principals or actions whenever possible. When only an IP is available, confidence is lower and responses should be lighter unless clear volumetric attack evidence exists.

### 6.1. Response Tiers

| Tier | Response | When Appropriate |
|---|---|---|
| 0 – Normal | Allow, record metrics | Behavior within baseline |
| 1 – Observe | Increase logging/telemetry, no access change | Mildly unusual signals or insufficient evidence |
| 2 – Soft throttle | Slow down or limit specific endpoint/action | Principal bursting above baseline |
| 3 – Challenge | Require additional verification, step-up, or appropriate proof-of-work | Medium risk needing to distinguish automation from humans |
| 4 – Temporary restriction | Temporarily restrict principal, API key, or destination | Clear evidence of abuse with well-defined scope |
| 5 – Network-level block | Time-bound, narrowly scoped IP/prefix block | Clear volumetric attack, negligible legitimate traffic on source, or emergency measure |

This is a reference model. Not every request needs a challenge. CAPTCHAs or other challenges can hurt accessibility, mobile clients, and legitimate automation; use them only when risk signals justify it and provide handling for users unable to complete challenges.

### 6.2. Limiting by Endpoint Instead of Locking Entire Accounts

If a user abuses the OTP sending endpoint, apply a cooldown solely to OTP sending while still allowing profile reads or order status checks. If an API key is suspected compromised, throttle or revoke that key rather than blocking the integration provider's shared IP. The closer the response scope stays to the risky actor/action, the lower the collateral damage.

### 6.3. Expiration and Automatic Lifting of Restrictions

Temporary restrictions must have TTLs, renewal conditions, and automatic expiration when time runs out without new evidence. Avoid indefinite blocks based on a single threshold breach. For network-level blocks, log the reason, decision maker (human/system), expiration time, and affected endpoint scope.

## 7. Multi-Bucket Design Example

Suppose an API exposes three endpoints:

- `GET /api/orders`: read order list, low cost.
- `POST /api/reports/export`: generate reports, high cost.
- `POST /api/otp/send`: send OTP, incurs cost and spam risk.

An illustrative policy:

| Endpoint | IP Bucket | Principal Bucket | Tenant/Destination Bucket | Action on Exceed |
|---|---|---|---|---|
| Orders read | Broad threshold, burst protection | Per-user rate | Total tenant quota | `429` for the exceeding principal or tenant |
| Export | Coarse limit only | Per-user concurrency and quota | Per-tenant job quota | Reject new jobs; do not block shared IP |
| OTP send | IP burst signal | Per-user/session cooldown | Per-destination and tenant cost quota | Destination/account cooldown, risk-based challenge |

Exact numerical values must come from load testing and service contracts. This table demonstrates that each endpoint needs tailored limit keys; no single IP threshold applies uniformly to every request type.

Illustrative pseudocode:

```java
Decision evaluate(RequestContext ctx) {
    // Edge bucket protects the service from raw bursts.
    if (!globalLimiter.allow(ctx.route(), ctx.cost())) {
        return Decision.serviceBusy();
    }

    // IP is an aggregate signal, especially for shared networks.
    IpSignal ipSignal = ipLimiter.observe(
        ctx.trustedClientIp(), ctx.route(), ctx.cost());

    if (ctx.isAuthenticated()) {
        if (!principalLimiter.allow(
                ctx.principalId(), ctx.route(), ctx.cost())) {
            return Decision.throttlePrincipal();
        }

        if (!tenantLimiter.allow(
                ctx.tenantId(), ctx.route(), ctx.cost())) {
            return Decision.tenantQuotaExceeded();
        }
    }

    if (ipSignal.isHighRisk() && ctx.isAnonymous()) {
        return Decision.requireChallenge();
    }

    return Decision.allow();
}
```

This is only an outline. In real implementations, limiters must update state atomically, handle concurrency, distinguish principal `429` from system `503`, and never derive `trustedClientIp()` from unverified headers. `observe()` must not silently block all callers on an IP merely due to high aggregate traffic.

## 8. Proxy Handling and Determining Trusted Client IPs

Observed IPs may belong to a CDN, load balancer, or reverse proxy. If the application resolves the IP incorrectly, both rate limits and risk scores can be manipulated.

Principles:

- Trust forwarding headers only from proxies listed in the trust configuration.
- Edge proxies must strip client-supplied `Forwarded`/`X-Forwarded-For` headers and rewrite them with observed values.
- Clearly define hop order and which proxies are authorized to append values.
- Never blindly take the first IP in the header chain.
- If the proxy chain cannot be verified, use the direct peer socket address or mark the IP as uncertain.
- Retain `peer_ip` and `client_ip_observed` separately if proxy path investigation is needed.

For example, if requests arrive through a CDN, the application socket address will always be the CDN's IP. Use the client IP header only when connections originate from the authenticated CDN and headers are overwritten per contract. Never allow clients to reach the origin directly and self-declare `X-Forwarded-For`.

## 9. IPv4, IPv6, and Prefix-Based Controls

Blocking one IPv4 address can impact an entire NAT/CGNAT network. Blocking a broad IPv6 prefix can affect many devices or an entire organization. Conversely, limiting IPv6 by single address can be evaded via privacy address rotation.

When prefix-based analysis is needed:

- Choose prefix lengths based on network architecture and traffic data; never assume one prefix represents one user.
- Separate prefix telemetry from blocking decisions.
- Set short TTLs and specific endpoint scopes for network-level restrictions.
- Monitor legitimate principal counts and traffic history within the prefix before applying broad blocks.
- Allow controlled exceptions for partner/enterprise egress IPs when ownership is proven, while still enforcing principal/tenant quotas.

Do not use ASN or geolocation as sole proof to block. Many legitimate mobile networks, cloud egresses, or VPNs share ASNs/geographies with risky traffic.

## 10. Challenging Without Burdening Legitimate Users

Challenges help raise confidence when risk is high, but poorly applied challenges harm legitimate users:

- Constant CAPTCHAs degrade accessibility and mobile experiences.
- Challenging every request on a shared IP can force an entire office to verify repeatedly.
- OTP challenges can incur costs and invite abuse against the OTP-sending endpoint itself.
- Overly difficult challenges can lock out users relying on assistive technology or weak connections.

Apply challenges at the session/account or suspicious-action level whenever possible. Allow verified sessions to retain status for a reasonable duration; escalate verification when new behaviors or sensitive actions appear. Provide support paths for users unable to complete challenges and avoid disclosing too much about anti-abuse thresholds.

## 11. Observability, Explainability, and False-Positive Handling

An anti-abuse system must log decision reasons so operations teams know why requests were throttled or blocked. Metrics should distinguish:

- `rate_limited_by_ip` – limited by IP bucket.
- `rate_limited_by_user` – limited by user.
- `rate_limited_by_api_key` – limited by integration.
- `quota_exceeded_by_tenant` – customer quota exceeded.
- `destination_cooldown` – destination currently in cooldown.
- `challenge_required` – additional verification needed.
- `network_block_applied` – network-level restriction active.

Additionally track:

- Distinct principals per IP/prefix.
- Ratio of authenticated users to anonymous requests.
- Traffic by endpoint/action and cost estimates.
- Rate of rejected requests later confirmed legitimate by support.
- Challenge pass/fail rates and abandonment rates.
- Block durations, renewals, and estimated affected user counts.
- Support tickets or complaints linked to shared IP/VPN/CGNAT.

Do not put raw IPs, device fingerprints, or user identifiers into high-cardinality metric labels unless the metrics system is built for it. Use controlled logs/audits or pseudonymized identifiers for investigation; enforce appropriate retention and access controls.

### 11.1. False-Positive Handling Workflow

When a user reports being blocked:

1. Look up the decision using the request/correlation ID and timestamp, without asking them to send tokens or secrets.
2. Identify which bucket triggered: IP, principal, tenant, destination, or endpoint.
3. Check whether the IP belongs to a shared NAT, CGNAT, VPN, or proxy.
4. Count legitimate principals and behavior distribution on that IP.
5. If the IP block is overly broad, lift or narrow its scope/TTL; keep restrictions on the abusive actor.
6. Document the cause and tune thresholds/models to reduce recurrence.

This workflow needs clear owners, resolution SLAs, and audits on allowlist/blocklist changes. Avoid creating permanent per-user IP exemptions, which can become bypass paths.

## 12. Testing NAT and Shared IP Scenarios

Anti-abuse tests must simulate multiple legitimate users sharing an IP, rather than running load tests solely from distinct IPs.

| Scenario | Expected Result |
|---|---|
| 100 legitimate users on same IP reading API at peak hours | Do not block the whole IP merely for high aggregate traffic; user/tenant quotas apply |
| One user in the group sends an abnormal burst | Only that user/session/action is throttled if identifiable |
| One API key abuses from an office IP | Limit that key/client; other users continue accessing normally |
| Many CGNAT subscribers call login simultaneously | IP signal does not automatically lock out all subscribers |
| Attacker creates multiple accounts from one IP | Account/destination/signup risk controls detect pattern; does not rely solely on IP |
| One account distributes requests across multiple IPs | Principal bucket still detects and limits |
| Client forges `X-Forwarded-For` | Does not alter trusted IP or limit bucket |
| VPN IP has poor reputation but long-standing legitimate user | Does not block solely on reputation; applies appropriate risk response |
| IPv6 privacy address rotates | Principal/account controls remain effective |
| Emergency IP block applied | Has TTL, endpoint scope, reason, and review mechanism |
| Limiter store fails | Fallback follows policy; does not accidentally grant infinite quota |
| User mistakenly throttled | Request ID, reason code, and unblocking workflow exist |

### 12.1. Simulating Shared NAT

In integration/load tests, create multiple distinct principals configured with the same `client_ip`. Have one principal send bursts exceeding its individual limit while other principals send normal traffic. Verify:

1. The bursty actor's bucket triggers.
2. Other principals on the same IP remain served within their quotas.
3. IP aggregate metrics increase without automatically blocking the entire IP.
4. Tenant quotas still prevent one organization from exceeding its total budget.
5. If global capacity is threatened, the edge can apply broad policy throttling with monitored responses and scope.

Repeat across anonymous login/signup, multiple API keys, proxy chains, IPv6, and multiple tenants to test different paths.

## 13. Common Design Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Equating one IP to one user | NAT/CGNAT causes many users to be blocked together | Separate IP from principal |
| Blocking IP immediately on a low threshold | One user can DoS others sharing the network | Use IP as a signal, wide thresholds, and progressive responses |
| Limiting solely by user | Multiple fake accounts bypass aggregate caps | Add tenant, destination, and network signals |
| Limiting solely by IP | Misses actors distributed across multiple IPs | Per-user/key/session controls |
| Hard-blocking ASNs/geolocations by static list | Blocks many legitimate networks | Use as risk signals, not sole proof |
| Challenging everyone on a risky IP | Legitimate users face repeated verifications | Challenge by session/principal/action |
| Blocks lacking TTL | False positives persist indefinitely | Temporary restrictions and review |
| Trusting client-sent forwarding headers | Attackers swap IP buckets | Trusted proxy configuration |
| Not tracking principal diversity | Fails to recognize shared IPs | Metrics on principal counts and activity history |
| Permanent allowlist exemptions | Creates quota bypass paths | Exceptions with owner, scope, expiry, and audit |

## 14. Anti-Abuse Review Checklist for NAT Networks

- [ ] IP is treated as a network signal, not the sole user identifier.
- [ ] Quotas exist by user, API key/client, session, tenant, endpoint, and destination where appropriate.
- [ ] IP buckets are sized to tolerate legitimate traffic from NAT/CGNAT/proxies.
- [ ] One principal exceeding quota does not exhaust the shared IP's entire allowance.
- [ ] Global/edge protection handles volumetric traffic separately from business quotas.
- [ ] Anonymous and authenticated endpoints have distinct policies.
- [ ] Tenant IDs and principals derive from trusted sources, never arbitrary headers/bodies.
- [ ] Forwarding headers are trusted only from configured proxies and overwritten at the edge.
- [ ] Risk scoring combines multiple signals and distinguishes principal from network.
- [ ] Progressive responses: observe, soft throttle, challenge, temporary restriction, network block.
- [ ] Network blocks have reason, scope, TTL, owner, and review/removal mechanisms.
- [ ] CAPTCHAs/challenges consider accessibility and are not applied indiscriminately.
- [ ] IPv4, IPv6, prefixes, ASNs, VPNs, and CGNAT are accounted for in the threat model.
- [ ] Dashboards distinguish limits by IP, user, API key, tenant, and destination.
- [ ] False-positive handling procedures and multi-user shared-IP tests exist.
- [ ] Tests cover actors distributed across multiple IPs and attackers creating multiple accounts.

Effective abuse prevention does not mean locking down every request arriving from a high-traffic IP. When IPs serve as aggregate signals, business quotas bind to principals/tenants/actions, and responses target the smallest scope supported by evidence, the system protects infrastructure against bursts while avoiding turning NAT, CGNAT, VPNs, or shared proxies into reasons to deny service to crowds of legitimate users.
