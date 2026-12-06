# Identifying Network Changes That Can Sever Terraform Process Access

Terraform requires network connectivity throughout its execution. The Terraform process must read and write state via the backend, call cloud provider APIs, download providers/modules during initialization, and sometimes connect directly to target machines via provisioners or verification tools. If a network change breaks any of these connections, `plan` or `apply` can fail midway. Cloud resources may even have already changed while state has not been fully updated.

In module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, network changes can affect the very runner executing Terraform. This lesson helps identify connections that must be protected, spot risks from routes, NAT, firewalls, security groups, DNS, proxies, and private endpoints, and design a deployment sequence so the Terraform process maintains access to provider APIs and the backend until completion.

## Objectives

After this lesson, learners can:

- List the systems a Terraform process needs to access during a run.
- Distinguish connections to the backend/state, provider APIs, VCS/registries, and target hosts.
- Identify whether a runner executes locally, remotely, or via an agent, and understand network path differences.
- Analyze the impact of route tables, NAT, firewalls, security groups, DNS, proxies, and private endpoints.
- Recognize when a network change can sever connectivity between `plan`, `apply`, and writing state.
- Explain why Terraform's dependency graph does not automatically guarantee the runner keeps network access.
- Design phased deployments with backup management paths and connectivity checks.
- Recover safely when a provider operation changed resources but the process lost connectivity.
- Build a pre-apply review checklist for network changes.

## 1. Which Connections Does Terraform Need?

A single Terraform run can rely on multiple independent network paths. When assessing risk, do not look only at the network of the workload being provisioned; identify the network of the Terraform process itself and the services it depends on.

| Connection target | Purpose | Examples |
| --- | --- | --- |
| State backend | Read/write state, acquire and release locks | HCP Terraform, S3, Azure Storage, GCS, or other backends |
| Provider API | Read status and create/update/delete resources | AWS EC2 API, Azure Resource Manager, Google Cloud APIs |
| VCS | Check out source or fetch config when a pipeline starts | GitHub, GitLab, Bitbucket |
| Provider/module registry | Download provider plugins and module sources during `init` | Terraform Registry or private registry |
| HCP Terraform/TFE control plane | Receive runs, report status, and communicate with agents | HCP Terraform API and agent service |
| Target host/service | Execute remote provisioners or direct checks | SSH, WinRM, HTTP health endpoint |
| DNS/NTP/identity | Name resolution, authentication, or time sync | DNS resolver, OIDC endpoint, identity service |

A network change may affect only a subset of paths in this table. For example, blocking outbound access to a provider API can break provider calls even while the backend stays reachable. Conversely, the runner might call cloud APIs successfully but fail to save state because the path to the backend was lost.

## 2. Map the Runner's Network Path Before Making Changes

Determine the execution location before assessing impact. A local pipeline on an admin workstation, a remote run in HCP Terraform, and an agent placed inside a private subnet all have different network paths.

```mermaid
flowchart LR
    R[Terraform runner] -->|HTTPS| B[State backend]
    R -->|HTTPS| P[Cloud provider API]
    R -->|HTTPS| V[VCS / module registry]
    R -->|DNS / identity| D[DNS and identity services]
    R -->|SSH / WinRM / HTTP, if used| T[Target hosts]
    C[CI or HCP control plane] --> R
```

Before modifying routes, firewalls, or endpoints, answer:

- Which subnet, VPC/VNet, project, or network segment is the runner in?
- Which NAT, internet gateway, VPN, transit gateway, or firewall does the current default route traverse?
- Is the backend endpoint accessed via a public endpoint or a private endpoint?
- Does the provider API endpoint use public DNS, private DNS, or a proxy?
- Does the runner need to download modules/providers from a registry or VCS during this run?
- Are there remote provisioners or health checks that must connect to workloads?
- Are there shared DNS resolvers, identity endpoints, or proxies?
- Which backup path remains operational if the primary route changes?

Do not infer runner placement from the placement of deployed resources. The runner may live in a separate CI network, an agent network, or on an admin machine outside the cloud account being managed.

## 3. Distinguishing the Runner Network from the Workload Network

This is the most important distinction when reviewing network changes:

- **Runner network:** the network the Terraform process uses to reach the backend, provider APIs, registries, and target hosts.
- **Workload network:** the network that newly created applications, databases, VMs, or containers will use.

For instance, a Terraform runner sits in a management subnet with outbound access to AWS APIs via NAT. It is creating a new VPC with private subnets that have no Internet route. The workload private subnets having no Internet access does not necessarily affect the runner. However, if the same `apply` modifies the route of the management subnet hosting the runner, the process can lose access to APIs or the backend.

Some architectures place the runner inside the very network Terraform manages. In that setup, a network change can affect its own control path. Treat this as a self-management risk requiring a dedicated safe rollout plan.

## 4. Local, Remote, and Agent Execution

### Local Execution

Terraform CLI runs on an operator's workstation or an organization-managed runner. Connections to the backend, provider APIs, registries, and targets originate from that machine or its network namespace.

Common risks:

- VPN drops when changing routes or firewalls.
- Runner machine loses its default route or DNS.
- Proxy environment settings change.
- Outbound firewall blocks provider/backend endpoints.
- Runner changes subnet or security group mid-apply.

### Remote Execution

With remote execution on HCP Terraform/Terraform Enterprise, Terraform commands run inside a platform-managed execution environment. The local machine mainly submits configuration/run requests and views results. Route changes on the local machine usually do not directly break the remote runner's provider API path, though they can cause the operator to lose UI or control-plane access.

### Agent Execution

Agents run inside an organization-managed network, often placed close to private resources or private API endpoints. The agent needs outbound access to the HCP Terraform/TFE control plane as required by the platform, plus access to the backend and provider APIs.

If Terraform runs via an agent in a private subnet, changing that subnet's routes, NAT, DNS, or firewall can break both agent control-plane connectivity and provider/backend connectivity. Inspect the agent's network path separately, not just the path from a laptop to HCP Terraform.

## 5. High-Risk Network Changes

The following changes require special scrutiny when the runner depends on the same network:

- Deleting or replacing default routes `0.0.0.0/0` or `::/0`.
- Changing a NAT gateway, NAT instance, or egress firewall.
- Changing routes to a transit gateway, VPN gateway, peering, or private WAN.
- Changing the runner's security group or network security group.
- Changing network ACLs or outbound firewall rules.
- Disabling a private endpoint or modifying a private DNS zone.
- Changing DNS resolvers, DNS forwarders, or DNS search domains.
- Changing HTTP/HTTPS proxies or certificate inspection.
- Moving the subnet of the runner, agent, or CI worker.
- Changing IP allowlists on the backend, registry, or provider API proxy.
- Removing routes to identity endpoints or authentication services.

Risk severity depends on the actual network path. Removing an Internet gateway route might not affect a runner that exclusively uses private endpoints, whereas changing a NAT route can strip all outbound HTTPS if no alternate path exists.

## 6. Default Routes and NAT Gateways

Runners in private subnets often use a NAT gateway or egress firewall to reach public endpoints. Pointing the default route to an unhealthy target can cut off runner access to provider APIs, registries, or public backends.

Example AWS route table:

```hcl
resource "aws_route" "private_default" {
  route_table_id         = aws_route_table.private.id
  destination_cidr_block = "0.0.0.0/0"
  nat_gateway_id         = aws_nat_gateway.egress.id
}
```

Changing `nat_gateway_id`, deleting the route, or altering the route table association changes outbound paths for every instance in that subnet, including the runner if it resides there.

Before applying, check:

- Is the runner in a subnet using this route table?
- Is the new NAT gateway already in an `available` state?
- Does the new NAT gateway have a public subnet, Elastic IP, and valid routes?
- Do security groups/NACLs allow outbound and return traffic?
- Does DNS resolve required endpoints?
- Is there an alternative private endpoint for the provider/backend?
- Can egress from the runner be tested before removing the old path?

Do not delete an old NAT in the same step that creates a new NAT without verifying the new path works and the runner no longer depends on the old path.

## 7. Routes to Provider APIs and the State Backend

Provider APIs and the state backend may live in different networks or services. Verify both.

Example:

```text
Terraform runner
  ├── HTTPS -> AWS API endpoint
  ├── HTTPS -> S3 state bucket endpoint
  └── HTTPS -> lock service (if backend uses a separate one)
```

If the runner loses access to the provider API before a resource operation finishes, provider calls may time out or error. If the runner loses access to the backend while writing state, cloud resources may already be changed while state fails to update as expected.

State backends may use public endpoints, private endpoints, service endpoints, or private networks depending on architecture. Some backends use a separate locking service or co-located storage locking. Inspect all backend dependencies, not just the state storage URL.

## 8. Security Groups, Firewalls, and Network ACLs

Firewall rules can break Terraform even when route tables are right.

Common mistakes:

- Outbound TCP 443 blocked.
- DNS UDP/TCP 53 to the resolver blocked.
- Return traffic blocked by NACLs due to ephemeral ports.
- Endpoint security group does not allow the runner as a source.
- Firewall allowlists only the old NAT or proxy IP.
- TLS inspection replaces certificates so the client/provider does not trust the CA.
- New rules allow traffic in only one direction.

Example egress security group rule:

```hcl
resource "aws_vpc_security_group_egress_rule" "https" {
  security_group_id = aws_security_group.runner.id
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = "0.0.0.0/0"
  description       = "HTTPS egress for runner dependencies"
}
```

This is an illustrative example only. In production, you may need to restrict destinations using prefix lists, private endpoints, or an egress proxy rather than opening HTTPS to the entire Internet.

Do not remove old rules before verifying new rules let the runner reach all required endpoints. With stateless NACLs, check both outbound and return directions; stateful security groups behave differently.

## 9. DNS and Private Endpoints

A route may exist while Terraform still fails to connect if DNS resolves incorrectly or private DNS is misconfigured.

Risky changes:

- Changing the VPC/VNet resolver.
- Deleting a private hosted zone or private DNS zone.
- Disabling private DNS on an interface endpoint.
- Changing conditional forwarders or DNS peering.
- Changing search suffixes so internal endpoints resolve differently.
- Changing CNAME/A records while the provider/backend is being accessed.

For private endpoints, verify:

- The endpoint exists and is healthy/available.
- DNS records point to the expected private IPs.
- The runner has routes to the endpoint subnets.
- Security groups/firewalls permit traffic.
- The private DNS zone is associated with the right VPC/VNet.
- TLS certificates and hostnames still match.

Do not test solely with `ping`. Many API endpoints do not respond to ICMP. Test DNS resolution and TCP/TLS connectivity to the exact hostname/port used by the backend or provider.

## 10. Proxies and TLS Inspection

Some runners must reach the Internet through an HTTP/HTTPS proxy. Terraform CLI and provider SDKs can honor environment variables such as `HTTP_PROXY`, `HTTPS_PROXY`, and `NO_PROXY` depending on runtime.

Changing proxies or certificate inspection can cause:

- Inability to reach registries or provider APIs.
- Backend requests routed through a proxy not on the allowlist.
- Private endpoints mistakenly routed through the proxy because `NO_PROXY` omits their hostnames.
- TLS handshake failures due to a missing or wrong CA bundle.
- Credentials or request metadata logged in proxy logs.

When changing proxies, check both the runner service environment variables and the agent/CI executor configuration. A working interactive terminal does not prove the runner service shares the same environment.

## 11. The Dependency Graph Does Not Protect Network Paths

Terraform's dependency graph orders resource operations based on references and `depends_on`. It does not model every network path the Terraform process itself needs to keep calling providers or writing state.

For example, if one `apply` creates a new NAT gateway and deletes an old NAT gateway, Terraform can order creation before deletion given suitable dependencies. However, the graph does not prove:

- The new NAT already lets the runner reach provider APIs.
- DNS has updated and resolver caches have refreshed.
- Firewalls allow all required endpoints.
- The state backend stays reachable after routes change.
- The agent/control plane remains online.

`depends_on` only orders operations in the graph; it is not a health check. When correctness depends on live connectivity, add an independent verification step and a separate deployment phase.

## 12. Risk of Losing Connectivity Mid-Apply

An `apply` may perform multiple sequential provider operations. If the network drops midway:

1. Some resource operations may have already succeeded.
2. A subsequent provider call may time out or fail to receive a response.
3. Terraform may not know whether the remote API processed the request.
4. Writing state or releasing the lock may fail if the backend is unreachable.
5. Downstream dependent resources may not be executed.

Terraform does not automatically roll back cloud changes already applied before a failure. Nor does a request timeout guarantee the cloud API never applied the change; inspect actual state before retrying.

If a backend lock remains held after a runner loses connectivity, do not force-unlock immediately. First confirm the old process has terminated and no operation is still running.

## 13. The State Backend Is an Independent Control Path

To apply safely, the runner must keep connectivity to the backend whenever Terraform reads/writes state and manages locks. Provider APIs and backends may have distinct endpoints, DNS, IAM, and network policies.

Example failure modes:

| Failure | Possible impact |
| --- | --- |
| Lost provider API path | Resource read/create/update/delete times out or errors |
| Lost backend read path | Cannot read state or start operations |
| Lost backend write path after provider change | Remote resource may have changed while state update fails |
| Lost lock service path | Cannot acquire or release locks per backend mechanism |
| Lost DNS for backend | Backend hostname fails to resolve even though routes remain |

Before network changes, inspect the backend path separately and check whether the backend supports versioning/backups for recovery if a state update fails.

## 14. Self-Management: Terraform Modifying the Runner's Own Network

The highest risk occurs when Terraform manages the network the runner itself uses. For example:

- The runner runs in a private subnet of a VPC managed by Terraform.
- Terraform updates the route table of that same subnet.
- Apply deletes the NAT route the runner uses to call APIs.
- The process then loses connectivity to finish remaining operations or save state.

This is a circular dependency on the control infrastructure itself. A mistake in the network change can destroy the very tool needed to fix it.

Mitigate risk by:

- Running the runner or agent in a management network independent of the network being changed.
- Maintaining a controlled out-of-band management path.
- Separating state for runner foundation from state for workload networks.
- Never letting a single `apply` modify the control path it depends on to complete.
- Having a recovery workflow via console/API or a backup runner.

## 15. Phased Network Changes

When replacing NAT, firewalls, VPNs, or private endpoints, roll out by creating the new path, verifying it, shifting traffic, and only then removing the old path.

```mermaid
flowchart TD
    A[Inventory runner dependencies] --> B[Create new route / NAT / endpoint]
    B --> C[Verify DNS, TCP/TLS and API access]
    C --> D{Runner and backend reachable?}
    D -->|No| E[Keep old path and remediate]
    D -->|Yes| F[Switch route or association]
    F --> G[Run a small plan and verify state access]
    G --> H{Stable?}
    H -->|No| I[Restore previous path]
    H -->|Yes| J[Remove old path in a later change]
```

Example NAT cutover:

1. Create the new NAT gateway and required routes.
2. Verify provider/backend endpoints from the runner over the new path.
3. Update the route table association or route target.
4. Run a non-mutating operation to confirm the runner remains operational.
5. Monitor agent, DNS, proxy, and backend health.
6. Remove the old NAT only after confirming no subnets or runners still depend on it.

Do not combine all steps into a single `apply` if the transition step could break the network path required by subsequent steps.

## 16. State Separation and Governance Boundaries

Separating state can limit blast radius, though it does not automatically make network changes safe. A common layout:

| State/root module | Responsibility |
| --- | --- |
| `runner-foundation` | Subnets, routes, NAT, DNS, and endpoints for CI/agents |
| `shared-network` | VPC/VNet, transit, firewalls, and shared connectivity |
| `workload-network` | Application-specific subnets and routing |
| `application` | Compute, databases, and services |

The `runner-foundation` state should have its own owner and change process. If the workload network is modified by the runner itself, ensure the runner does not depend on the routes being edited.

Do not let two states manage the same remote resource. If the network foundation is managed by one state, the workload state should consume needed outputs/contracts through a clear interface rather than importing the same route table or NAT gateway.

## 17. Pre- and Post-Change Connectivity Checks

A verification plan should cover every endpoint the run must reach.

| Check | Goal | How to verify |
| --- | --- | --- |
| DNS | Hostname resolves to expected IP | `Resolve-DnsName`, `nslookup`, or resolver diagnostics |
| TCP | Connection can open to required port | `Test-NetConnection -Port 443` or equivalent |
| TLS/HTTPS | TLS handshake and HTTP requests succeed | Health endpoint or safe endpoint request |
| Backend | Runner can read/write state and locks | Verify backend health/permissions safely |
| Provider API | Identity and endpoint work | Provider-specific read-only call or safe plan |
| Agent/control plane | Agent is online and picks up runs | Agent status and heartbeat on platform |
| Target host | Provisioners/health checks reachable | SSH/WinRM/HTTP test from the runner context |

Example TCP check in PowerShell:

```powershell
Resolve-DnsName "api.example.internal"
Test-NetConnection "api.example.internal" -Port 443
```

The domain is illustrative only. Checks must run from the runner/agent network context itself, not just an operator's laptop.

Do not place credentials in check commands or logs. For authenticated endpoints, use read-only methods and least-privilege identities.

## 18. Reviewing Plans Involving Network Changes

Before applying, review the plan against the network path inventory:

- Which route tables change?
- Which subnets use those route tables?
- Are runners/agents in affected subnets?
- Which NATs, VPNs, transit gateways, or endpoints are replaced/deleted?
- Do security groups/NACLs/firewalls change outbound or return paths?
- Do DNS zones, records, or resolvers change?
- Which backend/provider/VCS/registry endpoints rely on this path?
- Are any active network resources being destroyed or replaced?
- Can the new path be created and verified before removing the old path?
- Is there a rollback path and responsible owner?

Pay special attention to `delete` or `replace` actions on route tables, NAT gateways, firewalls, endpoints, and network interfaces. A seemingly small change to a route association can impact multiple subnets.

## 19. Does `create_before_destroy` Prevent Lost Connectivity?

`create_before_destroy` can help Terraform create a replacement before deleting an old object in certain cases:

```hcl
resource "example_network_component" "egress" {
  # Network component attributes

  lifecycle {
    create_before_destroy = true
  }
}
```

This is not a universal solution for network cutovers:

- The resource type may not allow two objects to coexist.
- Two objects may require the same unique name, IP, or association.
- Creating a replacement does not automatically shift traffic to the new path.
- Terraform may create the new object before routes/DNS/firewalls are ready.
- `create_before_destroy` does not verify that the runner can still reach provider/backend endpoints.

Use lifecycle rules when provider and resource semantics support them, paired with separate cutover and connectivity validation steps.

## 20. `depends_on` Does Not Replace Health Checks

`depends_on` can force one resource to wait for another:

```hcl
resource "example_runner_route_association" "runner" {
  # Route association attributes

  depends_on = [example_nat_gateway.egress]
}
```

This only expresses a dependency in the Terraform graph. It does not prove:

- Routes have propagated to every network hop.
- DNS resolvers have updated.
- Endpoints are accepting traffic.
- Firewalls have synchronized policies.
- The runner can reach the backend and provider APIs.

If an operation needs to wait for service readiness, use a health check or dedicated workflow stage with explicit pass/fail criteria. Never treat resource existence as proof that a network path works.

## 21. Incident Response When Connectivity Drops Mid-Apply

When Terraform reports a connectivity failure during apply:

1. Stop launching additional applies against the same state.
2. Record the run ID, commit, workspace, state identity, and failure timestamp.
3. Determine whether the runner is still running or the process has terminated.
4. Check backend and lock status; do not force-unlock before verifying.
5. Restore network connectivity to the backend and provider API from the management network or a backup runner.
6. Inspect actual resources via the cloud control plane or an independent API.
7. Compare remote state against current Terraform state.
8. Generate a new plan to assess drift and unrecorded changes.
9. If needed, use a refresh-only plan to review syncing state with remote objects.
10. Resume applying only after confirming which changes succeeded, failed, or remain uncertain.

Do not immediately re-run the same command just because the previous one timed out. If the API processed the request while the response was lost, a retry may introduce extra changes or conflicts.

## 22. Refresh-Only and State Reconciliation

When you suspect remote resources changed while state was not fully updated, run a refresh-only plan to see how Terraform would reconcile state:

```bash
terraform plan -refresh-only
```

Read the plan and verify remote objects before applying a refresh-only plan. This updates state based on provider-read information; it does not repair network resources or undo cloud changes.

If a resource exists remotely without being tracked in state, evaluate importing or appropriate recovery steps. Do not delete state, edit the state file manually, or force-unlock just to silence errors.

## 23. Provider Timeouts and Retries

Providers may support timeouts for certain resource operations. Retries can help with transient errors, but they cannot fix a route or firewall rule that completely blocks an endpoint.

Distinguish between:

- **Temporary service error:** API endpoint is reachable but returns a transient error.
- **Network timeout:** request receives no response within the timeout window.
- **DNS failure:** hostname fails to resolve.
- **TLS failure:** connection reaches the endpoint, but handshake or trust chain fails.
- **Authorization failure:** network works, but the identity lacks permissions.
- **Backend failure:** provider call may succeed, but the state/lock path fails.

Do not increase timeouts indefinitely to mask network errors. Restore connectivity first, then use sensible timeouts/retries for remaining transient faults.

## 24. Remote Provisioners and Target Connectivity

Remote provisioners such as SSH or WinRM use a different network path than provider APIs. The runner must reach the target machine's address, typically over VPN, bastion, peering, or private routing.

An `apply` can call the provider API successfully to create a VM yet fail when a provisioner cannot reach the VM. In that case, the resource may already exist and state may be partially updated.

If network changes affect paths to targets:

- Check routes from the runner to target subnets.
- Check security groups/firewalls on both ends.
- Verify target DNS or IPs after creation.
- Check any required bastion, proxy, or agent.
- Consider replacing provisioners with cloud-init, image builds, or dedicated configuration management where appropriate.

Do not confuse provider API reachability with the runner's ability to SSH/WinRM into workloads.

## 25. Changes to VPNs, Peering, and Transit Gateways

VPNs, peering, and transit gateways carry traffic between network segments. Modifying route propagation, attachments, or tunnels can disrupt the runner even when subnet route tables are not directly deleted.

Before changing:

- Identify dynamically learned routes vs. static routes.
- Check route propagation and associations.
- Verify CIDRs do not overlap.
- Verify both directions and return paths.
- Check tunnel health and failover behavior.
- Determine whether runner/backend/provider endpoints traverse this path.
- Roll out changes in phases where possible.

Do not assume an `UP` tunnel means all required prefixes are advertised and routed properly.

## 26. Backup Runners and Out-of-Band Recovery

For critical network foundations, maintain an independent operational path to recover if the primary runner loses connectivity.

Examples:

- A second agent in another subnet or network segment.
- A management runner outside the VPC/VNet being modified.
- Console/API access with MFA and least-privilege permissions.
- A backup private endpoint or secondary egress path.
- An audited, time-bounded break-glass procedure.

Backup runners must be tested before an incident occurs. If a secondary runner shares the same NAT, DNS resolver, or firewall policy as the primary runner, it may lose connectivity during the same event.

Do not leave broad administrative credentials permanently on every runner just for backup. Use short-lived identities and grant break-glass access according to policy.

## 27. Protecting Pipelines During Network Changes

A safe pipeline should have distinct stages:

1. Inventory runner/backend/provider paths.
2. `fmt`, `validate`, tests, and plan review.
3. Policy checks for sensitive routes/firewalls/endpoints.
4. Provision the new network path.
5. Run connectivity checks from the real runner/agent.
6. Switch traffic or associations.
7. Run a verification plan/apply in the appropriate state.
8. Delete the old path only in a later change window.
9. Record audit trails and update network path diagrams.

Pipelines targeting the same state must coordinate using state locking and concurrency controls. However, state locks only protect state; they do not keep the runner's network path alive.

## 28. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Provider API timeout after editing routes | Runner lost egress or route to endpoint | Restore route/NAT/firewall from management network, then inspect remote resources. |
| `terraform init` cannot download providers | Registry/VCS/proxy/DNS unreachable | Check DNS, TCP/TLS, proxy, and permitted plugin caches. |
| Cannot read/write state | Backend endpoint or lock service blocked | Check backend path, private endpoint, DNS, and IAM. |
| Agent offline after editing firewall | Agent lost control-plane or required endpoint connectivity | Restore outbound paths required by the agent service. |
| Apply failed yet resource exists | Provider operation succeeded while response/state update was interrupted | Inspect cloud object and state; create a new plan before retrying apply. |
| Remote provisioner cannot connect | Target path differs from provider API path | Check VPN, bastion, routes, and firewalls to the target. |
| DNS returns stale IP | Resolver cache or private zone out of sync | Check authoritative records, resolver, and TTL; do not delete routes to fix DNS. |
| TLS handshake error after proxy change | CA trust or proxy interception changed | Check certificate chain, `NO_PROXY`, and proxy config. |
| Lock remains after runner network drop | Process still running or backend missed release | Verify process/job owner and lock metadata before force-unlock. |
| `depends_on` passed yet runner lost network | Dependency graph does not check connectivity | Add runner health checks and split cutover into separate stages. |

## 29. Pre-Apply Checklist for Network Changes

Before changing routes, NAT, firewalls, DNS, VPNs, or endpoints, confirm:

- Runner/agent location and subnet are identified.
- Backend/state and lock endpoints are listed.
- Provider API endpoints are listed.
- VCS, registry, identity, and DNS dependencies are reviewed.
- Remote provisioner/target paths are evaluated separately.
- Affected route tables and subnet associations are identified.
- Outbound, return paths, ephemeral ports, and TLS are checked.
- Backup private endpoints or egress paths exist if needed.
- New paths are created and tested before removing old paths.
- Runner retains access to backend and provider APIs after cutover.
- Independent runner/out-of-band recovery exists.
- State locking and pipeline concurrency are configured.
- Plan is reviewed for destroys/replacements and blast radius.
- Owner, change window, rollback plan, and audit evidence are ready.
- Do not automatically force-unlock or retry apply without investigating.

## 30. Practice Exercise

Suppose a Terraform agent runs in private subnet `runner-subnet`. The subnet uses a route table with a default route through NAT gateway `nat-old`. The team wants to switch to NAT gateway `nat-new` and replace the DNS resolver. The state backend sits on an object storage private endpoint; provider APIs are reached through the current NAT.

Initial topology:

```mermaid
flowchart LR
    A[Terraform agent subnet] --> B[Route table]
    B --> C[NAT old]
    C --> D[Provider API]
    A --> E[Private backend endpoint]
    A --> F[DNS resolver old]
```

Target state after change:

```mermaid
flowchart LR
    A[Terraform agent subnet] --> B[Updated route table]
    B --> C[NAT new]
    C --> D[Provider API]
    A --> E[Private backend endpoint]
    A --> F[DNS resolver new]
```

Tasks:

1. List the hostnames/IPs and ports needed for provider APIs, backend, lock service, HCP Terraform control plane, and registry.
2. Identify which endpoints traverse NAT and which traverse the private endpoint.
3. Map current routes, security groups, NACLs, and DNS paths.
4. Create the new NAT and a test route without deleting the old NAT.
5. Test DNS, TCP 443, and TLS from the actual agent subnet.
6. Verify the backend read/lock path and a read-only provider API path.
7. Switch the route association in a separate change stage.
8. Run a safe plan operation to confirm the agent continues operating.
9. Describe how to recover if the provider API path drops after one resource has already changed.
10. Define the criteria required before deleting the old NAT and how to roll back if health checks fail.

No real cloud resources are needed to complete the design portion. You may use diagrams, endpoint tables, and checklists. If practicing in a lab environment, use a separate state and never alter production networks.

## Self-Check

- Which connections does a Terraform runner need during a run?
- How does the runner network differ from the workload network?
- Why do losing the provider API path and losing the backend path cause two different failure modes?
- How can changing a default route or NAT gateway affect the Terraform process?
- In what ways can security groups, NACLs, and DNS interrupt connectivity?
- How do network paths differ across local, remote, and agent execution?
- Why does `depends_on` not prove the runner still has API access?
- What can happen if a provider operation succeeds while writing state fails?
- When should a refresh-only plan be used to reconcile state?
- Why should you not force-unlock immediately after a runner loses connectivity?
- How do you deploy a new NAT/private endpoint while keeping the old path for rollback?
- What must be checked from the runner itself before deleting old routes or firewall rules?

## References

- Terraform backends: https://developer.hashicorp.com/terraform/language/backend
- Terraform state locking: https://developer.hashicorp.com/terraform/language/state/locking
- Terraform plan: https://developer.hashicorp.com/terraform/cli/commands/plan
- HCP Terraform agents: https://developer.hashicorp.com/terraform/cloud-docs/agents
- AWS VPC route tables: https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Route_Tables.html
- AWS NAT gateways: https://docs.aws.amazon.com/vpc/latest/userguide/vpc-nat-gateway.html
