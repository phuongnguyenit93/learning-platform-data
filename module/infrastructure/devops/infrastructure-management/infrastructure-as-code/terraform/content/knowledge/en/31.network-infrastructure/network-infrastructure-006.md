# Distinguishing Network Resource Management from Actual Connectivity Verification

Terraform describes and manages the desired state of network infrastructure: VPCs/VNets, subnets, route tables, gateways, firewall rules, load balancers, DNS, and the links between them. When `terraform plan` and `terraform apply` succeed, Terraform confirms that resource management operations were performed according to the provider and state. That outcome does not prove that applications can actually connect from source to destination.

Actual connectivity depends simultaneously on network configuration, resource status, bidirectional routing, firewalls at every layer, DNS, listening addresses and ports, TLS, the operating system, the application, and where probes are run. A route can exist while its next hop is unhealthy; a security group can allow traffic while the target process is not listening; DNS can return a stale IP; a test from a runner outside the VPC can fail even when internal workloads connect normally.

Therefore, separate the two responsibilities: Terraform manages resources and dependency relationships; a connectivity verification system measures connection behavior from the right vantage point and over the actual protocol. Both parts must be linked in pipelines and observability so behavior can be traced from HCL to workload experience.

## 1. Two Different Questions: Are Resources Correct and Does Connectivity Work?

Network resource management answers questions such as:

- Were the VPC/VNet and subnets created with the right CIDRs?
- Does the route table contain routes to the target gateway or network?
- Do firewall rules specify the right source, destination, protocol, and port?
- Have peering, VPN, transit gateway, or private endpoints been configured?
- Do DNS records and load balancers point to the right targets?
- Are resources tracked in state with the desired attributes?

Actual connectivity verification answers different questions:

- Can the source host resolve the right hostname?
- Can a TCP connection be established to the target address and port?
- Are the TLS handshake and certificate valid?
- Does an HTTP request receive the expected response?
- Does connectivity work in both directions and traverse the intended path?
- Do latency, packet loss, throughput, and availability meet SLOs?

Terraform can confirm that route or firewall configurations were sent to the provider. Only a probe from a real workload shows whether traffic traverses the entire path and is processed by the target service.

## 2. Multi-Layer Model of a Connection

A connection between two workloads typically passes through multiple layers:

~~~text
Application / client
        |
        v
DNS resolution
        |
        v
Source host / subnet
        |
        v
Source route table
        |
        v
Firewall / security policy
        |
        v
Gateway / peering / VPN / transit
        |
        v
Destination route table
        |
        v
Destination firewall
        |
        v
Host firewall / listener
        |
        v
Application response
~~~

A request succeeds only when every required layer allows it. For TCP, both the forward path and return path must work; for UDP, the application must handle datagrams and reply according to protocol; for HTTPS, DNS, TCP, and TLS must all succeed before an application-layer response can be checked.

Not every environment has the exact same components. Cloud providers may use security groups, network security groups, network ACLs, route tables, firewall appliances, service endpoints, or different policies. Identify the layers applicable to your specific topology rather than assuming a single model.

## 3. What Does the Terraform Resource Graph Describe?

Terraform builds a dependency graph from references across resources, data sources, modules, and expressions. For example, a subnet references a VPC ID, a route references a route table ID and gateway ID, and a security group rule references a security group ID.

Illustrative HCL example on AWS:

~~~hcl
resource "aws_vpc" "app" {
  cidr_block           = "10.40.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = "app-vpc"
  }
}

resource "aws_subnet" "private_a" {
  vpc_id            = aws_vpc.app.id
  cidr_block        = "10.40.10.0/24"
  availability_zone = "ap-southeast-1a"
}

resource "aws_route_table" "private" {
  vpc_id = aws_vpc.app.id
}

resource "aws_route_table_association" "private_a" {
  subnet_id      = aws_subnet.private_a.id
  route_table_id = aws_route_table.private.id
}
~~~

Terraform understands the subnet requires the VPC and the association requires both the subnet and route table. The dependency graph determines execution order and helps Terraform know which resources to update when inputs change.

This graph is a resource-management graph. It is not a full packet-forwarding map and does not model runtime conditions such as host firewalls, listening processes, actual DNS resolvers, intermediate device policies, or physical link state.

## 4. A Route Table Existing Does Not Prove the Path Works

A route table may hold routes to an internet gateway, NAT gateway, virtual appliance, peering connection, or transit gateway. Terraform can manage routes and associations, yet connectivity can still fail because:

- The gateway is not attached or not yet in an active state.
- The return-direction route is missing.
- The destination network lacks a route back to the source CIDR.
- A firewall or network ACL blocks the traffic.
- The next hop does not forward the required protocol/port.
- Overlapping CIDRs cause routes to pick the wrong path.
- A BGP session or VPN tunnel is down.
- Route propagation has not converged.

Check both directions. With TCP, SYN may reach the destination while SYN-ACK never returns if the return route or return firewall rule is missing. A route in the source table alone is insufficient to conclude the end-to-end path is valid.

## 5. Firewall Rules Are Permission Conditions, Not Connectivity Tests

Security groups, network security groups, network ACLs, and firewall policies describe which traffic is allowed based on attributes such as:

- Source/destination CIDR or security identity.
- Protocol: TCP, UDP, ICMP, or specific protocol.
- Destination port or port range.
- Ingress/egress direction.
- Stateful or stateless behavior.
- Rule priority and evaluation order.

Example security group allowing HTTPS to a workload:

~~~hcl
resource "aws_security_group" "web" {
  name        = "web-ingress"
  description = "Allow HTTPS from approved clients"
  vpc_id      = aws_vpc.app.id

  ingress {
    description = "HTTPS from corporate network"
    protocol    = "tcp"
    from_port   = 443
    to_port     = 443
    cidr_blocks = ["198.51.100.0/24"]
  }

  egress {
    description = "Outbound traffic"
    protocol    = "-1"
    from_port   = 0
    to_port     = 0
    cidr_blocks = ["0.0.0.0/0"]
  }
}
~~~

The CIDR in the example uses a documentation TEST-NET range, not an operational network address. This rule only expresses intent to permit traffic; it does not confirm that clients in that range have a route to the workload or that the application is listening on port 443.

With stateful firewalls, response traffic is typically allowed based on connection state. With stateless ACLs, separate rules for ephemeral return ports may be necessary. Understand the provider and device semantics before concluding rules are missing or redundant.

## 6. DNS Is an Independent Layer

DNS can be managed with Terraform via zones, records, resolver rules, private hosted zones, or forwarding configurations. However, creating a record successfully does not prove clients are querying the right resolver or receiving the expected answer.

Common causes:

- Clients use a different resolver than configured.
- A private zone is not associated with the source VPC/VNet.
- A resolver forwarding rule does not apply to that subnet or network.
- DNS caches hold stale records.
- TTL delays visibility of changes across clients.
- Split-horizon DNS returns different answers depending on query location.
- DNSSEC issues, search suffixes, or wrong hostnames.

Test from the right workload using `dig` or `nslookup`:

~~~bash
dig app.internal.example
nslookup app.internal.example
~~~

Record the resolver used, CNAME chain, record type, TTL, and returned addresses. Compare results from the source network and an external network if the system uses multiple DNS views.

## 7. Load Balancers and Health Checks

Terraform can manage listeners, target groups/backend pools, health checks, certificates, and routing rules. Successful resource creation does not prove targets are healthy or the application is receiving traffic.

Check each layer:

1. Does the listener use the right port and protocol?
2. Are the certificate and TLS policy valid?
3. Are backends/targets registered properly?
4. Do health check path, port, protocol, and expected status match the application?
5. Do firewalls allow the load balancer to reach backends?
6. Do backends respond to health checks from the load balancer's actual source addresses?
7. Do clients resolve the right endpoint and connect to the listener?

A health check can succeed from the load balancer while client requests still fail due to upstream DNS, routing, or firewalls. Conversely, clients may reach the listener while all backends are unhealthy and return 5xx errors.

## 8. Peering, VPN, and Transit Networks

For cross-network connectivity, Terraform can manage peering connections, VPN gateways, customer gateways, transit gateways, route propagation, and attachments. Connectivity works only when both sides have matching configurations and proper control-plane/data-plane states.

Basic checklist:

- CIDRs on both sides do not overlap per service restrictions.
- Peering/attachments/tunnels are in an active state.
- Routes to the peer CIDR exist on both sides.
- Security groups, ACLs, and firewall appliances permit traffic.
- BGP peers and prefix advertisements are right if using dynamic routing.
- Cross-network DNS resolution is configured if needed.
- Return paths are not asymmetric or blocked by policy.

For VPNs, an `UP` tunnel status does not prove all prefixes and ports pass. For BGP, an established session does not guarantee desired routes are advertised and selected as best paths. Verify actual route tables and run end-to-end probes.

## 9. What Do Terraform Plan and Apply Confirm?

`terraform plan` shows what Terraform intends to create, modify, replace, or destroy based on configuration, state, and data read from the provider. `terraform apply` executes approved actions and updates state based on provider responses.

They are useful for verifying:

- Resources and attributes are declared properly.
- ID references and dependencies are wired together.
- Changes to routes, firewalls, DNS, or load balancers appear in the plan.
- Provider operations completed according to returned responses.
- State reflects Terraform-managed resources.

They do not verify on their own:

- Which route or resolver a client actually uses.
- Whether packets reach the target host.
- Whether the host firewall permits traffic.
- Whether a process is listening on the expected port.
- Whether clients trust the TLS chain.
- Whether the application returns the right response and meets latency/SLO targets.

After apply, a plan with no changes indicates Terraform configuration has converged with state. It is not proof that the application works end-to-end.

## 10. Designing a Connectivity Matrix

Before writing probes, clearly document the flows to verify. A connectivity matrix might contain:

| Source | Destination | Protocol/port | Expected behavior | Probe location |
|---|---|---|---|---|
| App subnet | Database endpoint | TCP/5432 | TCP handshake succeeds | Agent inside app VPC |
| Corporate client | Public HTTPS endpoint | TCP/443 + TLS | Valid certificate, HTTP 200/3xx per design | Corporate network |
| Private workload | Internal DNS resolver | UDP/TCP 53 | Returns expected private record | Workload subnet |
| Monitoring subnet | Metrics endpoint | TCP/9100 | Endpoint reachable and authenticated | Monitoring VPC |
| VPC A | Service in VPC B | TCP/8443 | Connects via peering/transit | VPC A workload |

The matrix should state source identity, destination hostname/IP, protocol, port, expected status, timeout, frequency, and owner. Do not use a single probe from a laptop or public runner to represent every source network.

## 11. Choosing the Right Probe Location

Probe placement determines whether results are meaningful. Probes must run from a network vantage point matching the real workload:

- Private subnet: use an agent, runner, or ephemeral test host inside that subnet.
- On-premises: run from the corporate network or VPN/Direct Connect/ExpressRoute termination point.
- Cross-region: probe from the actual source region.
- Public endpoint: test from an Internet vantage point matching users.
- Service-to-service: probe from the namespace, node, or network identity the application uses.

If a probe runner sits outside the VPC, it may lack routes to private IPs. If it runs in the same subnet as the server, it may bypass firewalls or gateways that real clients must traverse. Pick locations based on the flow being verified, not CI convenience.

## 12. Layer-by-Layer Protocol Testing

A verification sequence should progress from network layers up to the application layer:

| Layer | Tool or check | What is verified |
|---|---|---|
| DNS | `dig`, `nslookup` | Hostname resolves correctly |
| IP reachability | `ping` when ICMP is allowed | ICMP reply received from target |
| TCP | `nc -vz host port`, TCP connect probe | TCP connection can be established |
| TLS | `openssl s_client`, HTTPS client | Handshake, certificate, and SNI |
| HTTP | `curl -v`, health endpoint | Status code, headers, and response |
| Application | Synthetic transaction | Core business flow operates |

Not every service allows ICMP. A failed ping does not prove TCP/HTTPS is broken; a successful ping does not prove the application port is open. Select probes matching the protocol the workload actually uses.

## 13. TCP and HTTPS Probe Examples

From a Linux runner inside the source network:

~~~bash
nc -vz db.internal.example 5432
curl --connect-timeout 5 --max-time 15 \
  --fail --show-error https://api.internal.example/health
~~~

A TCP probe only confirms a connection to the port can be established. It does not validate database credentials, queries, or permissions. Health endpoints should be designed to reflect appropriate dependencies and should not return success when essential components have failed.

To check TLS:

~~~bash
openssl s_client \
  -connect api.internal.example:443 \
  -servername api.internal.example \
  -verify_return_error
~~~

The command should run from an environment with the proper CA trust store. Output should be inspected for hostname/SNI, certificate chain, expiration, and trust; a successful TCP connect alone is not enough.

## 14. Checking Actual Routes and Paths

When a probe fails, verify routes at both source and destination:

- Route table attached to the actual subnet/interface.
- Next hop selected for the destination prefix.
- Route propagation and dynamic route status.
- Network appliance or firewall routes.
- Return route from destination back to source.
- NAT translation and post-NAT source IP, if applicable.
- Asymmetric routing and policy-based routing.

Commands such as `ip route`, `ip route get`, `traceroute`, or `tracepath` help on Linux. In the cloud, use provider path analysis tools and flow logs when available. Traceroute may be blocked by firewalls or show incomplete hops; do not treat unresponsive hops as absolute proof of a break point.

## 15. Inspecting Firewalls and Flow Logs

When routes appear right but connections fail, inspect firewalls on both sides:

- Cloud security groups/NSGs.
- Network ACLs or stateless firewalls.
- Host firewalls such as `nftables`, `iptables`, or Windows Firewall.
- Firewall appliances, WAFs, and service mesh policies.
- Workload egress policies or Kubernetes network policies.

Flow logs can show accepted/rejected traffic, source/destination addresses, ports, protocols, and interfaces depending on the platform. Flow logs alone often do not explain the full reason an application fails to respond; combine them with host logs, firewall logs, and packet captures where permitted.

If a Terraform-managed rule exists yet flow logs show rejections, check rule priority, post-NAT source IP, ephemeral ports, protocol, and the rules actually attached to the interface. Never add a broad rule for an entire CIDR just to make a probe pass.

## 16. Verifying DNS from the Right Resolver

To verify private DNS:

1. Run queries from a workload or agent inside the target network.
2. Record the resolver IP and search domains.
3. Inspect A/AAAA/CNAME/PTR records as appropriate.
4. Compare answers against managed records and zones.
5. Check TTL, caching, and update timing.
6. Check forwarding, delegation, and private zone associations.

If DNS returns the right IP but a TCP probe fails, shift focus to routes/firewalls/listeners. If TCP to the IP succeeds while the hostname fails, focus on resolvers, records, TLS SNI, and certificate hostnames.

## 17. Checking the Application and Port Listener

Even when the network path is clear, a service may not be listening or processing requests:

- Process has not started or is in a crash loop.
- Service is bound only to `127.0.0.1` instead of the appropriate interface.
- Actual port differs from the port in security rules.
- Application protocol does not match the listener.
- TLS certificate or SNI is incorrect.
- Authentication/authorization rejects requests.
- Dependencies such as databases or caches are unreachable.

On Linux, `ss -lntup` shows which processes are listening on which addresses and ports. Check service logs and health endpoints to separate network issues from application issues.

## 18. Using Terraform Outputs to Feed Probes

Modules can export endpoints or IDs needed by verification steps:

~~~hcl
output "private_api_endpoint" {
  value       = aws_lb.internal.dns_name
  description = "DNS name of the internal API load balancer"
}
~~~

A pipeline can read the output:

~~~bash
terraform output -raw private_api_endpoint
~~~

The output only provides a value Terraform knows. It does not run probes and does not prove the endpoint is reachable. Avoid outputs containing secrets; do not place sensitive values into public artifacts or logs. Across multiple environments, verify working directory/backend/workspace before reading outputs to avoid targeting the wrong endpoint.

## 19. Organizing Probes in CI/CD

A network deployment pipeline can split into stages:

~~~text
Validate HCL and policy
          |
          v
Create and review Terraform plan
          |
          v
Approved Terraform apply
          |
          v
Wait for control-plane convergence
          |
          v
Run probes from source network
          |
          v
Verify DNS, TCP, TLS and application
          |
          v
Publish evidence and deployment result
~~~

Probes should run after provider operations finish and services have had reasonable time to converge. For DNS, route propagation, or load balancer target registration, bounded retries with backoff may be needed. Retries should tolerate only transient errors within a defined window; do not mask persistent misconfigurations.

If a mandatory probe fails, the pipeline should mark the deployment as failed and raise an alert. Do not automatically roll back all network resources, as rollback can also sever administrative access or disrupt running workloads. Rollback decisions should follow blast-radius assessment and runbooks.

## 20. Convergence Checks and Bounded Retries

Some cloud services require convergence time after creating or updating resources. Probes should:

- Have clear connect timeouts and total timeouts.
- Retry with exponential backoff and jitter.
- Enforce an overall deadline so jobs do not hang indefinitely.
- Distinguish DNS failure, connection refused, timeout, TLS failure, and HTTP errors.
- Record attempt counts and success timestamps.
- Stop retrying immediately when an error is clearly a bad configuration or invalid certificate.

Example pseudocode:

~~~text
deadline = now + 3 minutes
delay = 2 seconds
while now < deadline:
    run DNS and TCP probe
    if expected result:
        mark connectivity passed
        stop
    if failure is non-retryable:
        stop with diagnostic
    sleep(delay + jitter)
    delay = min(delay * 2, 20 seconds)
~~~

Retries do not replace verification. Recording convergence duration helps separate slow provisioning from misconfiguration and informs sensible pipeline timeouts.

## 21. Post-Deployment Observability

CI probes are point-in-time checks. After deployment, maintain continuous observability:

- Synthetic monitoring from multiple network vantage points.
- DNS query success, latency, and answer changes.
- TCP connection success rates and connect latency.
- TLS certificate expiration and handshake errors.
- Load balancer target health and response codes.
- VPC/VNet flow logs and firewall deny counters.
- VPN tunnel/BGP status and route counts.
- Application health, error rates, and latency.

Combine control-plane state with data-plane metrics. Terraform state tells you how resources are managed; flow logs, synthetic probes, and application telemetry show how traffic actually flows.

## 22. Triaging Failures by Symptom

| Symptom | First layer to inspect | Evidence to gather |
|---|---|---|
| Hostname does not resolve | DNS | Resolver, record, TTL, forwarding |
| Resolves correctly but TCP times out | Route/firewall/return path | Route tables, flow logs, probe location |
| TCP connection refused | Host/listener | Port bind, process, host firewall |
| TCP succeeds but TLS fails | TLS/certificate/SNI | Certificate chain, hostname, trust store |
| TLS succeeds but HTTP 5xx | Load balancer/application | Target health, application logs, dependencies |
| Only one subnet fails | Subnet route/ACL/association | Route table association, NACL, source IP |
| Only one direction fails | Return route/stateful policy | Bidirectional routes, NAT, firewall state |
| Intermittent connectivity | Capacity/convergence/packet loss | Metrics, flow logs, route changes, saturation |
| CI probe fails while app works | Probe vantage point | Runner route, DNS view, source identity |

Symptom-based triage narrows the investigation before editing Terraform. Every infrastructure change should have a corresponding plan and review; do not modify routes or firewalls by guesswork.

## 23. Limits of Terraform Checks and Tests

Terraform offers features such as variable validation, preconditions, postconditions, `check` blocks, and `terraform test`. They are useful for validating data conditions, relationships, and module behavior within what Terraform and providers can evaluate.

- Variable validation checks input values against expressions.
- Preconditions/postconditions check conditions attached to resources or data sources and can fail operations when unmet.
- `check` blocks evaluate assertions and emit warnings when assertions fail; they should not serve as the sole blocking gate for all requirements.
- `terraform test` executes test configurations and assertions defined in test files; tests can use mock providers or real resources as designed.

These mechanisms do not generate probes from every network source. An expression comparing ports or CIDRs does not prove packets reach the destination. Runtime probes must execute from an agent/runner with the appropriate path and identity, or use dedicated cloud network reachability tools.

Do not embed environment-dependent network connection commands in provisioners just to turn `terraform apply` into a connectivity check. Doing so mixes resource lifecycle with service verification and makes retries and destroys unpredictable. Run probes as a separate post-apply step and store results as deployment evidence.

## 24. Example Verification Matrix for a Private API

Suppose an internal API sits behind an internal load balancer and should only be accessed by workloads in two application subnets:

| Source | Destination | Probe | Pass criteria |
|---|---|---|---|
| App subnet A | `api.internal.example:443` | DNS + TCP + TLS + HTTPS | Expected private IP, valid certificate, health response passes |
| App subnet B | `api.internal.example:443` | DNS + TCP + TLS + HTTPS | Same behavior as subnet A |
| Bastion subnet | `api.internal.example:443` | TCP + TLS | Permitted per administrative permissions |
| Public Internet | `api.internal.example` | DNS/public probe | No unintended public route/endpoint |

A probe from subnet A does not represent subnet B if the two subnets have different route tables or network policies. A public probe failing to resolve private DNS may be the right behavior; evaluate against security requirements rather than treating every failure as a bug.

## 25. Pre-Apply Network Change Review Checklist

Before approving the plan:

- [ ] VPC/VNet, subnets, and CIDRs have no unintended overlaps.
- [ ] Route table associations match the intended subnets.
- [ ] Bidirectional routes and next hops have been reviewed.
- [ ] Gateways, peering, VPN, or transit attachments are in appropriate states.
- [ ] Firewall rules restrict source, destination, protocol, and port accurately.
- [ ] Stateful/stateless behavior and ephemeral return ports are accounted for.
- [ ] DNS zones, resolvers, forwarding, and private links have the right scope.
- [ ] Load balancer listeners, targets, health checks, and certificates match requirements.
- [ ] No unintended public exposure exists.
- [ ] The change has a post-apply verification plan and failure-handling approach.

## 26. Post-Apply Connectivity Verification Checklist

After `terraform apply` completes:

- [ ] Verify the right account, region, backend, and workspace.
- [ ] Wait for control-plane and route/DNS propagation to converge within the defined window.
- [ ] Run probes from the right source network/vantage point.
- [ ] Verify DNS resolution and returned records.
- [ ] Verify TCP connectivity to the right destination port.
- [ ] Verify TLS, hostname, certificate chain, and SNI when using HTTPS.
- [ ] Verify HTTP/application responses and essential dependencies.
- [ ] Cross-check flow logs, firewall logs, and load balancer health if probes fail.
- [ ] Record timestamp, source, destination, protocol, result, and latency.
- [ ] Mark the deployment successful only when both resource checks and mandatory connectivity criteria pass.

## 27. Best Practices

Use Terraform to manage network resources, attributes, and dependencies. Use plan review to understand how routes, firewalls, DNS, gateways, and load balancers will change. After applying, verify from the right network vantage point using layered probes across DNS, TCP, TLS, and application layers; combine flow logs, route diagnostics, and telemetry to pinpoint failures.

Keep the connectivity matrix and expected behaviors alongside the deployment workflow. Never infer working connectivity solely from resource existence or an empty plan diff. Never widen firewalls to force a probe to pass, and never auto-rollback networks without understanding impact. Retain verification evidence so future deployments can compare and investigate regressions.

Network resource management and connectivity verification complement one another. Terraform produces manageable, repeatable infrastructure configurations; real probes prove workloads can actually use those paths to meet service requirements.
