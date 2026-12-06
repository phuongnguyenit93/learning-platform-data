# Verifying Firewalls, Proxies, and Outbound Connection Limits

A service may run cleanly inside a cluster yet fail critical functions because it cannot reach external systems. APIs may fail to call payment gateways, workers may fail to deliver notifications, apps may fail to fetch secrets, or agents may fail to push telemetry to observability platforms. Such failures commonly stem from firewall rules, proxies, DNS, routing, NAT, connection limits, or provider quotas.

In **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, operational readiness covers ownership, SLIs/SLOs, capacity, alerting, runbooks, and incident response. Verifying outbound connectivity is part of proving a service can communicate reliably and securely with required dependencies. Teams need to know which connections are allowed, which components they traverse, how they are bounded, who manages them, and how to detect when connectivity stops working.

This lesson explains how to catalog egress, inspect firewalls and network policies, verify proxies and TLS, assess DNS/routing/NAT, manage connection limits and quotas, and collect evidence for Operational Readiness Review (ORR). Addresses, commands, and diagrams herein are illustrative; replace them with endpoints and policies approved for your real environment.

## 1. Scope of Outbound Connectivity

Outbound (egress) connectivity is traffic initiated from a workload or component inside the service boundary toward another destination. That destination may reside on an internal network, another cloud network, a partner network, or the public internet.

Common examples:

- APIs calling payment providers, identity providers, or fraud-detection services.
- Workers sending email, SMS, push notifications, or webhooks.
- Applications querying configuration services, secrets managers, or key management.
- Workloads pulling artifacts, images, packages, or reference data.
- Agents shipping logs, metrics, and traces to observability platforms.
- Services calling internal APIs located in another VPC, subnet, cluster, or account.
- Processes renewing certificates, checking licenses, or synchronizing time.

Do not equate all outbound traffic with internet traffic. Calling a private endpoint or internal service is still egress from the workload's perspective and may be subject to network policies, firewalls, or dedicated routes.

### Distinguishing Control Layers

| Layer | Role | Examples |
|---|---|---|
| Application | Determines which destination and protocol the app calls | Configured endpoints, timeouts, proxy client |
| DNS | Resolves names to target addresses | Internal resolvers, private DNS, DNS policies |
| Routing | Selects packet paths | Route tables, VPC peering, transit gateways |
| Firewall/security policy | Allows or blocks flows by address, port, protocol, identity, or rule | Security groups, network ACLs, host firewalls |
| Network policy | Controls communication between workloads or namespaces | Kubernetes NetworkPolicy, CNI policies |
| Proxy/egress gateway | Mediates, authenticates, filters, or logs connections | HTTP CONNECT proxies, service mesh egress gateways |
| NAT | Translates source/destination addresses across network boundaries | NAT gateways, SNAT, cloud egress |
| Remote service | Enforces quotas, rate limits, and connection caps at the destination | API provider quotas, concurrent request caps |

A successful connection requires every relevant layer to allow it. A firewall permitting TCP/443 does not guarantee DNS resolves properly, routes exist, proxies accept CONNECT, TLS validates the certificate, or the application holds permission to invoke the API.

## 2. Cataloging Egress by Function

Before inspecting rules, identify which functions require connections to which destinations. Start from architecture and critical processing flows, then reconcile against live configurations, logs, and network flows.

### Fields to Document

| Field | Content |
|---|---|
| Source workload | Service, worker, job, namespace, account/project, and environment |
| Function | Business or operational reason for the connection |
| Destination | Verified FQDN, service name, private endpoint, or IP/CIDR |
| Protocol | TCP, UDP, HTTP, HTTPS, gRPC, or specialized protocol |
| Port | Destination port and source port if required |
| DNS | Resolver, zone, and name to resolve |
| Path | Route, NAT, proxy, egress gateway, or peering |
| Firewall policy | Rule/Policy ID, management source, and owner |
| Proxy policy | Proxy used, auth mechanism, and approved bypasses |
| TLS | SNI, hostname verification, CA trust, and certificate requirements |
| Limits | Timeouts, connection pools, concurrency, rate limits, quotas |
| Observability | Relevant logs, metrics, flow logs, and alerts |
| Owners | Internal owner, dependency owner, and support contact |
| Evidence | Test results, rule references, provider confirmations, and verification date |

Do not record a broad IP range just because it is a quick way to make a connection work. Prefer FQDNs or stable endpoints when the platform supports name-based policies; if CIDRs are required, verify published sources, scope, and update procedures when addresses change.

### Classifying by Necessity

- **Critical egress:** required for essential capabilities or service recovery, such as database proxies, identity, payments, or KMS.
- **Operational egress:** required for operations, such as logs, metrics, alerts, artifact registries, or configuration management.
- **Optional egress:** supports secondary features that can be deferred or disabled temporarily.
- **Administrative egress:** used for controlled administration, usually needing distinct identities and time-limited access.

Classification must match function. A notification endpoint might be optional after an order is recorded, whereas a transaction verification endpoint may be critical to checkout.

## 3. Verifying Firewalls and Network Policies

A firewall is a rule set controlling traffic across a network boundary or on a host. When verifying, check both outbound rules and return-traffic conditions, and understand whether the firewall is stateful or stateless.

### Where Rules May Be Enforced

- Cloud security groups or network security groups attached to interfaces/workloads.
- Network ACLs or subnet/VPC-level firewalls.
- Physical or virtual firewalls at enterprise network perimeters.
- Host firewalls on VMs or nodes.
- Kubernetes NetworkPolicies or CNI/service mesh policies.
- Egress gateways, web application proxies, or centralized firewalls.
- Firewalls or allowlists managed by the destination system.

A workload may be subject to multiple rule layers simultaneously. Checking only cloud security groups is insufficient if Kubernetes NetworkPolicy blocks egress or a mandatory proxy is unconfigured.

### Defining Required Rules

For each approved flow, specify:

1. Exact source: workload, subnet, security identity, or namespace.
2. Destination: endpoint, FQDN, IP/CIDR, or service identity.
3. Required protocol and port.
4. Connection direction and return-traffic handling.
5. Enforcement layer and rule precedence order.
6. Owner, justification, expiration, and change process.
7. Logs or metrics proving the rule is enforced.

Follow least privilege: open only the exact sources, destinations, protocols, and ports needed. Avoid rules permitting any source to any destination on any port as a shortcut for troubleshooting.

### Stateful and Stateless Firewalls

Stateful firewalls track connection state and typically permit return packets belonging to an established valid session automatically. Stateless firewalls evaluate every packet against separate rules; ephemeral source ports for return traffic must be accounted for.

Never assume every firewall layer behaves identically. When connections fail in one direction or stall after exchanging initial packets, inspect return rules, state tables, network ACLs, and source/destination ports.

### Kubernetes NetworkPolicy

In Kubernetes, egress policies can restrict namespaces or pods to calling only specific destinations. If applying default-deny egress, explicitly permit essential flows like DNS and approved dependencies. Actual enforcement also depends on whether the CNI supports NetworkPolicy and where policies execute.

Illustrative policy example allowing pods labeled `app=order-api` to send TCP to database pods in the same namespace:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: order-api-egress
  namespace: production
spec:
  podSelector:
    matchLabels:
      app: order-api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: order-database
      ports:
        - protocol: TCP
          port: 5432
~~~

This only illustrates policy structure. Production policies must consider `namespaceSelector`, destination addresses, DNS, CNI behavior, service routing, and other dependencies. Do not apply directly without verifying topology and connectivity requirements.

### Inspecting Rules and Logs

Reconcile declared rules against live enforcement. Check:

- Are rules attached to the right workloads, interfaces, subnets, or namespaces?
- Are rules overridden by higher-precedence rules or blocked by another policy layer?
- Do destination endpoints change addresses or use multiple IPs?
- Do firewall, CNI, proxy, or network flow logs show denies/drops?
- Do rules have owners, justifications, change tickets, and review dates?
- Can stale or overly broad rules be narrowed or removed?

Do not rely solely on console UIs or IaC files. Confirm policies are deployed and observe actual traffic behavior.

## 4. Verifying Proxies and Egress Gateways

A proxy is an intermediary receiving client connections and forwarding them to destinations. Proxies may be configured explicitly in the app, via environment variables, HTTP libraries, service meshes, or applied transparently at the network layer.

### Common Proxy Types

- **Forward HTTP proxy:** client sends requests to the proxy; the proxy connects to target servers.
- **HTTPS CONNECT proxy:** client asks the proxy to create a TCP tunnel to the target; TLS typically runs inside the tunnel.
- **TLS inspection proxy:** proxy terminates and re-establishes TLS to inspect content per policy; clients must trust the proxy's CA.
- **Transparent proxy:** traffic routes through the proxy without explicit configuration in the application.
- **Egress gateway/service mesh:** centralizes outbound paths, policies, identity, telemetry, and destination control.
- **SOCKS proxy:** forwards connections below HTTP, supporting multiple protocols depending on configuration.

### Checking Proxy Configuration

Inspect configuration sources:

- Environment variables `HTTP_PROXY`, `HTTPS_PROXY`, and `NO_PROXY`.
- Runtime-specific or HTTP client proxy settings.
- Proxy sidecars, service meshes, and egress gateways.
- Node, container image, or OS proxy settings.
- Proxy authentication mechanisms and credential issuance.
- Bypass policies for localhost, private endpoints, or directly reachable destinations.

Runtimes can handle environment variable casing differently. Verify per actual runtime. `NO_PROXY` matching for domains, suffixes, IPs, and ports can also vary; never assume all clients interpret it identically.

Never record proxy usernames/passwords, tokens, or credentials in documentation or logs. Document only secret references and issuance mechanisms.

### Verifying HTTPS Through a Proxy

For HTTPS CONNECT, verify:

1. Can the client resolve the destination hostname (or does the proxy handle resolution)?
2. Can the client reach the proxy?
3. Does the proxy allow `CONNECT` to the target hostname and port?
4. Does the TLS handshake complete?
5. Is the certificate chain validated against a trusted CA?
6. Do hostname/SNI match the certificate and intended endpoint?
7. Does the application send requests and receive protocol-compliant responses?

If TLS inspection is active, verify certificate policies, installed CAs, decryption scope, data access controls, and certificate pinning handling. Never disable certificate verification to make connections succeed; fix trust chains or configs per policy.

### Proxy Bypasses

Bypasses may be necessary for certain private endpoints or internal services, yet overly broad bypass lists circumvent egress controls, logging, and filtering. Every exception needs:

- Specific destination and business reason.
- Scope by workload/environment.
- Owner and review period.
- Evidence of actual traffic path.
- Confirmation the bypass does not expose unintended access paths.

Do not place entire internal domains or all private IPs in bypass lists without understanding the full scope.

## 5. Verifying DNS, Routing, and NAT

Even when firewalls allow traffic, connections fail if DNS, routes, or NAT are misconfigured.

### DNS

Verify:

- Which resolver the workload uses.
- Whether FQDNs resolve to expected addresses per environment.
- Whether private DNS zones and public DNS return differing results.
- Whether TTLs and caching affect IP updates.
- Whether DNS queries are blocked by network policies or firewalls.
- Whether search domains or resolver configs alter target names.

When dependencies use multiple IPs or CDNs, do not allowlist a single IP unless the provider guarantees static addresses. Prefer endpoints or egress policies aligned with how the provider manages addresses.

### Routing

Check route tables, peering, transit gateways, VPNs, private links, and default routes. Ensure packets pass through intended firewalls/proxies/NAT rather than looping or traversing unmonitored paths.

A route existing in a table does not prove destination reachability. Check return routes, next hops, network segmentation, and destination-side policies.

### NAT and SNAT

NAT gateways or SNAT translate source addresses so workloads reach other networks. Across multiple workloads, many connections may share one or a small pool of public IPs.

Risks to review:

- Ephemeral or SNAT port exhaustion under high concurrent connections to one destination.
- High connection churn from applications not reusing connections.
- NAT gateway hitting throughput or connection tracking limits.
- Egress IP changes invalidating partner-side allowlists.
- Backup routes lacking equivalent NAT or firewall policies.
- A single NAT gateway acting as a single point of failure across workloads.

Record egress IP counts, allocation mechanisms, verified limits, port/connection metrics, and failure contingencies.

## 6. Evaluating Outbound Connection Limits

Outbound connections hit limits at multiple tiers. Distinguish local resource limits, network limits, and target service limits.

### Common Limits

| Tier | Limits | Potential symptoms |
|---|---|---|
| Application | Connection pools, max sockets, threads, concurrency | Waiting for connections, internal timeouts, growing queues |
| Operating system | File descriptors, ephemeral ports, socket backlogs | Socket creation failures, bind/connect errors |
| Kernel/network | Conntrack table, TCP states, retransmissions | Packet drops, hung or reset connections |
| Container/node | Network bandwidth, pod density, resource limits | Rising latency, packet drops, inability to schedule workloads |
| NAT/egress gateway | SNAT ports, throughput, connection counts | Sporadic connection failures at high load |
| Firewall/proxy | Concurrent sessions, request rates, policy quotas | Connection denied, proxy 429/503, or timeouts |
| Remote provider | API quotas, rate limits, concurrent requests, connection caps | HTTP 429, throttling, connection resets |
| DNS | Query rates, resolver capacity, caching behavior | DNS timeouts or SERVFAIL |

Do not blame every timeout on firewalls. An exhausted pool can stop the app from even attempting connections; NAT port exhaustion may strike only at peak load; provider rate limits may return HTTP 429 even while TCP/TLS succeeds.

### Connection Pools and Connection Reuse

Applications should reuse connections when protocols and clients allow. Opening a fresh TCP/TLS connection per request adds handshake overhead, ephemeral port churn, and load on proxies/remote services.

For each client, document:

- Total and per-host max connections.
- Min/max idle connections and idle retention time.
- Connection acquisition timeout.
- Connect timeout, TLS handshake timeout, and response/read timeout.
- Keep-alive behavior and idle connection eviction.
- Max concurrent requests/streams.
- Retry policy and how retries factor into total load.

Too small a connection pool causes queuing; too large a pool can exceed proxy or provider quotas. Size pools alongside maximum replica counts and aggregate concurrency.

### Ephemeral Ports and SNAT Capacity

Outbound TCP connections typically consume an ephemeral source port. When workloads open many short-lived connections to the same destination, available ports, `TIME_WAIT` states, and NAT port allocation can become bottlenecks.

Mitigations include:

- Reusing connections and enabling keep-alive.
- Limiting concurrency and connection creation rates.
- Sizing connection pools appropriately.
- Monitoring port allocation, connection states, and NAT metrics.
- Scaling egress/NAT capacity or allocating addresses per approved architecture.
- Curb retry storms and avoid hammering broken dependencies with continuous reconnects.

Do not tune ephemeral port ranges or TCP settings based on guesswork. Gather metrics proving the limit and evaluate system-wide impact.

### Destination Rate Limits and Quotas

Remote providers may limit requests/sec, requests/min, concurrent requests, daily transactions, or connections. Document:

- Quotas per account, API key, tenant, region, or endpoint.
- Normal usage versus projected peak.
- How the provider signals quota exhaustion, e.g., HTTP 429 or `Retry-After` headers.
- Retry/backoff behavior and retry caps.
- Quota increase procedure and contact owner.
- Fallbacks, queuing, or degraded modes when quotas exhaust.

If multiple replicas share one quota, autoscaling can push aggregate requests over the limit even while individual replicas stay below local thresholds.

## 7. Layer-by-Layer Connectivity Testing

An ordered testing sequence isolates the failing layer accurately. Test from source to destination and record timestamp, environment, workload, DNS answers, proxy path, and results.

### Step 1: Confirm Endpoint and Expectations

Verify hostname, port, protocol, environment, owner, and connection purpose. Check that the endpoint matches provider docs or the service catalog. Never test a similar-looking hostname and assume the real dependency works.

### Step 2: Check DNS

Examples using tools available on the host or container:

~~~bash
nslookup api.partner.example
~~~

Or:

~~~bash
dig +short api.partner.example
~~~

Compare outputs against approved resolvers and endpoints. Run multiple queries if DNS returns multiple records or load balances.

### Step 3: Check TCP to Host/Port

~~~bash
nc -vz -w 3 api.partner.example 443
~~~

Or on Windows:

~~~powershell
Test-NetConnection api.partner.example -Port 443
~~~

A successful TCP check proves only that a TCP connection opens under test conditions. It does not prove proxies, TLS, authentication, or business APIs work.

### Step 4: Check TLS and Hostname

~~~bash
openssl s_client -connect api.partner.example:443 -servername api.partner.example -brief
~~~

Inspect the certificate chain, validity dates, hostname, and CA trust. If traffic must pass through a proxy, use the configured proxy testing method instead of bypassing it.

### Step 5: Check HTTP Over the Real Path

~~~bash
curl -v --connect-timeout 3 --max-time 10 https://api.partner.example/health
~~~

Run inside the real container, VM, or workload identity preserving the app's proxy environment. Never pass secret tokens or sensitive headers on command lines or in logs. If no health path exists, send a provider-approved test request.

### Step 6: Check the Proxy

Confirm the client selects the expected proxy, the proxy resolves and connects to the destination, `CONNECT` is allowed, and certificates validate. Cross-check proxy access logs with timestamps and request IDs if available.

### Step 7: Check Policies and Flow Logs

Inspect firewall denies/drops, network policies, security groups, routes, NAT, and flow logs. Match source/destination tuples, protocols, ports, timestamps, and workload identities against declared rules.

### Step 8: Test Under Load

Observe connection pool waits, connect errors, TLS handshakes, timeouts, retries, HTTP 429/5xx, NAT port consumption, and provider quotas. A single successful `curl` does not prove sufficient connection capacity at peak hours.

Never run heavy load tests or wide network scans without explicit approval and test scope. Use targeted, rate-limited checks against permitted endpoints.

## 8. Interpreting Failures by Layer

| Symptom | Possible layers involved | Next check |
|---|---|---|
| DNS NXDOMAIN | Wrong name, zone/resolver, or record | Verify FQDN, resolver, and private/public DNS |
| DNS timeout/SERVFAIL | DNS egress, overloaded resolver, or upstream | Check UDP/TCP 53 per architecture, resolver logs, and network policy |
| Connection refused | Destination not listening, firewall reject, or wrong endpoint | Verify port, listener, service, and destination policy |
| Connection timeout | Route, firewall drop, NAT, proxy, or unresponsive target | Check flow logs, routes, NAT metrics, and packet path |
| TLS certificate error | CA trust, hostname/SNI, cert expiry, or TLS inspection | Check chain, SNI, CA bundle, and proxy behavior |
| HTTP 407 | Proxy requires or rejects authentication | Check proxy auth and secret references |
| HTTP 403 from proxy | Proxy policy blocks destination or `CONNECT` | Check allowlist and proxy access logs |
| HTTP 429 | Proxy or provider rate limit/quota | Check quotas, `Retry-After`, and aggregate concurrency |
| HTTP 502/503 | Proxy/egress gateway or upstream error | Check proxy upstream, health, and dependency |
| Errors only under high load | Pools, ephemeral ports, SNAT, conntrack, quotas, or bandwidth | Correlate metrics over time, replica counts, and concurrency |
| Errors after target IP changes | Stale IP/CIDR allowlist or DNS cache | Check DNS answers, provider IP ranges, and update process |

A single error code can have multiple causes. Connection timeouts might stem from firewall drops, bad routes, NAT port exhaustion, or an overloaded target. Correlate app symptoms with network telemetry and intermediate layer logs before concluding.

## 9. Security Controls for Outbound Traffic

Egress is not purely an availability concern. Outbound connections can create data-exfiltration paths or reach untrusted endpoints. Policies must balance communication needs with data protection and least privilege.

### Control Principles

- Default-deny undeclared flows where the network model supports it.
- Permit only necessary destinations, protocols, and ports.
- Prefer centralized egress proxies/gateways for workloads needing uniform control.
- Use service identities and strong auth rather than relying solely on source IPs.
- Encrypt in transit and validate hostnames/certificates.
- Never bypass TLS verification to resolve connectivity errors.
- Restrict access to secrets and proxy credentials.
- Log enough for investigations while avoiding tokens, sensitive data, or unnecessary payloads.
- Periodically review rules, bypasses, and retired endpoints.

### Preventing Unintended Destination Access

For workloads processing user-supplied URLs, assess Server-Side Request Forgery (SSRF) risks. Simple string-based hostname filtering may fail against DNS rebinding, redirects, alternate IP encodings, or IPv6 reaching unintended targets.

Controls should include:

- Business allowlists of permitted targets wherever feasible.
- Blocking access to metadata endpoints and sensitive internal ranges per platform policy.
- Validating resolved IP addresses after DNS lookup and after redirects.
- Restricting permitted protocols and ports.
- Preventing users from controlling proxy choices or bypassing policies.
- Combining network egress policies with application-layer validation.

Do not rely solely on firewalls to mitigate SSRF; validate URLs and redirect handling inside the application as well.

### Managing Exceptions

Every firewall/proxy exception must document:

- Business justification and related dependency.
- Source/destination, port, protocol, and environment.
- Requesting owner and approving owner.
- Applicability scope and expiration if temporary.
- Risks, compensating controls, and test evidence.
- Review date or automatic expiration condition.

Temporary exceptions must be tracked to closure. Never leave emergency rules open indefinitely without an owner.

## 10. Designing Egress Observability and Alerting

To detect issues before users report failures, monitor from application to network layers.

### Useful Metrics

- Active outbound connections and new connections per second.
- Connection pool active, idle, pending, and acquisition timeouts.
- Connect timeouts, TLS handshake failures, resets, and retransmissions.
- HTTP statuses per dependency, especially 407, 429, and 5xx.
- Latency per dependency and per connection phase.
- Proxy request/`CONNECT` successes, denies, auth failures, and upstream errors.
- Firewall deny/drop counts and network flow statuses.
- NAT/SNAT port allocation, connection counts, and gateway throughput.
- DNS query latency, failure rates, and caching behavior.
- Provider quota usage, rate-limit responses, and `Retry-After` events.
- Retry counts, retry amplification, and circuit breaker states.

### Logs and Traces

Logs should capture dependency name, workload identity, environment, request/correlation ID, layered error, and timestamp. Traces should show dependency spans, connection wait times, DNS/TLS durations where instrumentation supports it, and response statuses.

Never log access tokens, proxy passwords, private keys, or sensitive payloads. Apply masking/redaction and proper retention policies.

### Actionable Alerts

Example alerts:

- Error rate connecting to a critical dependency exceeds threshold over a defined window.
- Connection pool pending requests or acquisition timeouts rise persistently.
- NAT/SNAT port utilization nears verified limits.
- HTTP 429 rises or provider quota nears exhaustion.
- Unusual proxy denies or expiring certificates.
- Rising DNS failures in an environment or region.
- Egress gateway unavailability or flow logs showing rising drops.

Every alert needs an owner, severity, closure criteria, and runbook. Alerting purely on raw firewall deny counts can be noisy unless expected denies are separated from blocked critical flows.

## 11. Outbound Connectivity Incident Runbook

Runbooks must help on-call engineers isolate faults by layer and mitigate impact safely.

### Reference Procedure

1. Identify affected capabilities and users; check relevant SLIs/SLOs.
2. Identify source workload, environment, region, and target dependency.
3. Check DNS resolution and current endpoints.
4. Check TCP connect to the right port from the actual workload.
5. Check proxy selection, authentication, and policies.
6. Check TLS handshake, SNI, certificate chain, and CA trust.
7. Cross-check firewalls/network policies, routes, NAT, and flow logs.
8. Check connection pools, sockets, ephemeral ports, conntrack, and quotas.
9. Review timeouts/retries to prevent piling load onto a failing dependency.
10. Apply approved mitigations such as lowering concurrency, queuing work, tripping circuit breakers, or failing over to backup endpoints.
11. Confirm connectivity and business functionality recovered via end-to-end tests.
12. Document root cause, changes, evidence, and preventive actions.

### Actions Requiring Caution

- Never open wide firewalls or disable proxies as a quick production test.
- Never disable TLS verification.
- Never raise retries indefinitely on timeouts or HTTP 429.
- Never alter routes/NAT or allowlists without scoping blast radius.
- Never replay transactions with unknown outcomes before reconciling state.
- Never purge logs or flow evidence before investigating the incident.

If an emergency exception is required, document approver, scope, duration, extra monitoring, and rollback plan.

## 12. Example: Worker Fails to Send Payment Requests

Suppose a production payment worker begins logging connection timeouts to the payment provider. The API still accepts orders and records `PENDING` status, yet pending orders pile up.

The team investigates step by step:

1. SLIs show order confirmation rate dropping and queue age rising.
2. DNS still resolves the provider hostname to valid addresses.
3. TCP checks from the worker pod to the proxy succeed.
4. Proxy logs show several `CONNECT` requests rejected because a new hostname is missing from the allowlist.
5. The provider recently shifted part of its traffic to a new endpoint; the egress catalog had not been updated.
6. The team verifies the new endpoint through the provider's channel, updates the rule via change management, and verifies TLS hostname matching.
7. Once connectivity recovers, worker concurrency ramps up gradually within quota limits; the queue drains with idempotency and reconciliation for uncertain transactions.
8. The team updates the inventory, endpoint-change alerts, owner records, and runbook.

This incident shows TCP success to the proxy does not prove end-to-end connectivity to the provider. Inspect the whole path, including proxy policies, live endpoints, TLS, and destination limits.

## 13. Evidence Required in Operational Readiness Review

ORR should verify both declared configurations and observed runtime behavior.

| Evidence | What to confirm |
|---|---|
| Egress inventory | Workloads, functions, destinations, ports, protocols, owners, and criticality |
| Firewalls/network policies | Applied rules, scope, direction, logs, and owners |
| Proxy configuration | Proxy path, auth method, bypasses, `CONNECT` policy, and CA trust |
| DNS/routing/NAT map | Resolvers, routes, egress IPs, NAT capacity, and dependencies |
| Connection limits | Pools, sockets, ephemeral ports, conntrack, concurrency, and quotas |
| Connectivity tests | DNS/TCP/TLS/HTTP results from real workloads |
| Load tests | Egress behavior under peak load, connection churn, and quotas |
| Monitoring/alerts | Metrics, thresholds, routing, and alert recipients |
| Runbook | Diagnostics, mitigation, recovery, and escalation procedures |
| Change records | Owners, approvers, exceptions, expirations, and review schedules |

### ORR Questions

- Are all critical egress flows listed with owners?
- Do firewall rules follow least privilege and undergo checks at every layer?
- Are proxies, bypasses, and authentication configured cleanly per workload?
- Do DNS, routes, NAT, and egress IPs match real endpoints?
- Are connections, SNAT ports, throughput, and quotas sufficient at peak load?
- Can connection pools and retries trigger retry storms or exceed quotas?
- Is TLS fully verified and do certificates have renewal procedures?
- Do metrics/alerts catch denies, timeouts, 429s, NAT exhaustion, and DNS failures?
- Can on-call engineers test from real workloads and follow runbooks?
- Do exceptions have owners, justifications, expirations, and revocation plans?

If a critical dependency lacks a verified connectivity path or mitigation plan when egress fails, that is a gap to address before approving go-live.

## 14. Pre-Handoff Checklist

Before certifying outbound connectivity readiness, verify:

- [ ] Egress inventory covers critical functions and dependencies.
- [ ] Every flow lists source, destination, protocol, port, environment, and owner.
- [ ] Firewalls, security groups, network ACLs, host firewalls, and network policies are reviewed.
- [ ] Rules follow least privilege with enforcement logs/evidence.
- [ ] Proxy paths, auth, `CONNECT`, bypasses, and TLS trust are verified.
- [ ] DNS, routing, NAT/SNAT, and egress IPs are checked.
- [ ] Connection pools, sockets, ephemeral ports, conntrack, and provider quotas have clear limits.
- [ ] Retries, timeouts, backoff, concurrency, and circuit breakers are configured properly.
- [ ] Connectivity tests run from real workloads along the actual path.
- [ ] Load tests or capacity evidence cover peak traffic and critical dependencies.
- [ ] Metrics, alerts, and dashboards detect egress faults per layer.
- [ ] Runbooks guide troubleshooting firewalls, proxies, DNS, NAT, TLS, and quotas.
- [ ] Exceptions have owners, approvers, deadlines, and revocation plans.
- [ ] Records carry verification dates and evidence sources.

## Conclusion

Verifying firewalls, proxies, and outbound connection limits requires examining the full path from workload to dependency. Firewalls and network policies govern which flows are allowed; proxies and egress gateways control intermediate paths; DNS, routing, and NAT determine how connections establish; connection pools, sockets, SNAT, and quotas decide whether the system sustains traffic as load grows.

When each flow has an owner, justification, rules, bounds, telemetry, and test results from actual workloads, teams can catch connectivity bugs early, troubleshoot incidents layer by layer, and prove dependency communication readiness in Operational Readiness Reviews. Keep documentation updated whenever endpoints, network policies, proxies, quotas, or egress architectures change.
