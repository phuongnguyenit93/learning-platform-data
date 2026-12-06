# Understanding the Role of Agents in Private Network Connectivity

## 1. The private networking challenge when running Terraform

Many infrastructure systems have no public endpoints. Management APIs may be reachable only from a VPC, internal network, private endpoint, or the organization's data center. For example:

- Kubernetes API exposed only on a private network.
- Internal databases and services with no public addresses.
- Cloud APIs accessed through private endpoints.
- Internal DNS resolving only inside the corporate network.
- Virtualization systems or network appliances permitting connections only from management subnets.
- Internal registries, module sources, or APIs requiring private routes and certificates.

HCP Terraform provides the control plane to manage workspaces, state, run queues, policies, approvals, and history. However, if Terraform runs in an environment lacking network paths to those private systems, providers and data sources cannot reach them.

**HCP Terraform agents** solve this by running Terraform inside an organization-controlled environment that already has network connectivity to the systems being managed. The agent initiates outbound connections to HCP Terraform to pick up work and send back status, while Terraform commands run from inside the agent's private network environment.

This approach keeps the control plane in HCP Terraform while placing the execution environment close to private resources.

## 2. What is an agent and what does it do?

An agent is a process running within the organization's infrastructure. It authenticates with HCP Terraform using an agent token, joins an agent pool, and picks up runs assigned to that pool.

In agent execution mode:

- HCP Terraform continues managing workspaces, state, run lifecycle, permissions, and approvals.
- The agent receives configurations and execution jobs from HCP Terraform.
- Terraform CLI executes inside the agent's environment.
- Providers and data sources call APIs from the network reachable by the agent.
- The agent streams logs, status, and results back to HCP Terraform.
- State continues to be managed under HCP Terraform's remote state model.

An agent is an execution bridge between the control plane and a private network. It is not a VPN server, does not create routes into a VPC on its own, and does not automatically make all internal systems reachable.

## 3. Distinguishing control plane and execution environment

Two components must be understood separately:

| Component | Responsibility | Location |
|---|---|---|
| HCP Terraform control plane | Workspaces, state, run queue, policies, approvals, RBAC, and history | HCP Terraform service |
| Agent | Receive runs, launch Terraform, and stream logs/status | VM, container, or compute inside the organization's network |
| Provider | Call APIs to read/create/update/delete resources | Runs inside the agent's execution environment |
| Private services | Internal APIs, clusters, databases, or endpoints managed by Terraform | Organization's private network |

When using standard remote execution, Terraform runs in an execution environment provided by HCP Terraform. When using agent execution, Terraform runs on an agent inside a network managed by the organization.

Agents do not move the entire control plane into the VPC. HCP Terraform still orchestrates runs and stores state; the agent simply provides an execution site with appropriate network reachability.

## 4. Agent connection flow

The agent initiates outbound connections to HCP Terraform. This model usually avoids requiring HCP Terraform to open direct inbound connections into the organization's VPC.

High-level flow:

~~~mermaid
flowchart LR
    subgraph HCP["HCP Terraform control plane"]
      W["Workspace / Run queue"]
      S["Remote state / Policy / Approval"]
    end

    subgraph PRIVATE["Organization private network"]
      A["HCP Terraform agent"]
      T["Terraform CLI"]
      P["Provider / Data source"]
      R["Private API / Cluster / Database"]
      A --> T --> P --> R
    end

    A -- "Outbound TLS connection" --> W
    W -- "Run assignment / configuration" --> A
    A -- "Logs / status / result" --> W
    T -. "State operations through HCP run context" .-> S
~~~

Depending on deployment and enabled services, the agent must reach HCP Terraform endpoints and required dependency sources. The network path from the agent to provider APIs or private services stays on the organization's own network.

Do not read the diagram as the agent building a bidirectional tunnel allowing HCP Terraform to reach arbitrary private addresses directly. The agent pulls work over connections it initiates itself; providers running from the agent are what call internal APIs.

## 5. Why is no inbound access from the Internet into the VPC required?

In the agent model, the agent process initiates TLS connections outbound to HCP Terraform. The agent maintains a connection or service-supported communication channel to receive runs and return results.

As a result, organizations can typically:

- Keep private APIs without public ingress.
- Avoid opening management ports from the Internet into the VPC just for HCP Terraform to call providers.
- Use egress firewall policies to control connection destinations.
- Place agents inside dedicated management subnets or network segments.
- Use private DNS and internal routes for provider endpoints.

This does not mean the agent's network needs no firewall. The agent still requires outbound access to HCP Terraform, provider registries or mirrors, module sources, and services required by configurations.

If the environment requires an outbound proxy, TLS inspection, or egress allowlist, configure them according to organizational network standards and documentation for the agent version running.

## 6. What is an agent pool?

An agent pool is a logical group containing agents registered within an HCP Terraform organization. A workspace is configured to use a specific pool when its execution mode is set to Agent.

A pool can contain multiple agents to increase concurrent run capacity. Each agent executes one job at a time; when no agents are available, runs wait until capacity frees up.

Pools can be separated along boundaries such as:

- Production vs. non-production networks.
- Cloud accounts or subscriptions.
- Geographic regions or data centers.
- Operational teams or application domains.
- Workload sensitivity and access levels.
- Networks with distinct private endpoints or proxies.

Example:

~~~text
Organization
├── agent-pool-dev
│   ├── agent-dev-01
│   └── agent-dev-02
├── agent-pool-staging
│   └── agent-staging-01
└── agent-pool-production
    ├── agent-prod-01
    └── agent-prod-02
~~~

Each workspace should be attached to a pool with matching network access and permissions. Never attach a production workspace to a pool that only has routes to dev, or vice versa.

## 7. Agent tokens and agent authentication

When creating an agent pool, HCP Terraform provides a mechanism to generate tokens for agents to register and authenticate with the pool. This token is an operational secret and must be protected like a credential.

Distinguish clearly:

- **Agent token:** authenticates the agent process with HCP Terraform and the pool.
- **Cloud credential:** authenticates providers with AWS, Azure, Google Cloud, or other APIs.
- **Backend credential:** authenticates to a state backend if the architecture uses a separate backend.
- **Application secret:** secrets used by deployed workloads.

An agent token does not grant permission to create EC2 instances, update Kubernetes, or read databases. Those permissions come from the credentials and policies Terraform/providers use in the execution environment.

A leaked agent token could allow another process to join the pool. Therefore:

- Never commit tokens to Git.
- Never bake tokens into Dockerfiles or image layers.
- Never print tokens in logs or debug outputs.
- Use a secret store or the secret injection mechanism of the platform running the agent.
- Restrict secret read access to the exact service identity.
- Revoke or regenerate tokens if exposure is suspected.
- Never share tokens across organizations or environments with different trust boundaries.

## 8. Where should agents be placed in a private network?

An agent must run somewhere with sufficient routes and access to both the control plane and target resources.

Common placement options:

| Location | When suitable | Considerations |
|---|---|---|
| VM in a private subnet | Need a stable, straightforward environment to manage | Manage OS, patching, disk, and service lifecycle |
| Container on a VM | Want packaged runtime and dependencies | Manage images, volumes, secrets, and updates |
| Kubernetes in a management cluster | Organization already operates orchestration | Restrict service accounts, namespaces, and egress |
| Compute in a data center | Managing on-premises systems | Needs routes to HCP Terraform through firewalls/proxies |
| Dedicated management network | Resources with sensitive access requirements | Separate pools and policies by trust boundary |

Placing agents near managed systems reduces reliance on public ingress or manual jump hosts. However, do not place agents inside subnets with broader reachability than necessary.

## 9. Network flows to verify

Before registering an agent, map out the connection flows explicitly:

| Source | Destination | Purpose |
|---|---|---|
| Agent | HCP Terraform service | Pick up runs, stream logs, and send status |
| Agent | Provider APIs/private endpoints | Terraform manages cloud resources or internal systems |
| Agent | Provider registry or mirror | Download provider plugins during init |
| Agent | Module registry/Git sources | Fetch module dependencies during execution |
| Agent | Internal DNS | Resolve private hostnames |
| Agent | Proxy or certificate service | Comply with organizational outbound policies |
| Agent | Secret manager | Fetch credentials if needed and authorized by modules/providers |

Exact hostnames and endpoints depend on HCP Terraform region, services, registries, VCS sources, and network setup. Use connectivity documentation for your deployed platform to build an accurate allowlist.

Do not open unrestricted outbound Internet access just to get an agent running. Identify truly required destinations and inspect firewall/DNS logs when troubleshooting failures.

## 10. Distinguishing the control path from the data path

There are two main connection groups:

- **Control channel:** the agent communicates with HCP Terraform to pick up jobs and report status.
- **Execution/data path:** Terraform CLI and providers access APIs, registries, module sources, DNS, and internal services.

These two paths can have different network policies. An agent may successfully register with HCP Terraform while plans still fail because it cannot reach the Kubernetes API or internal DNS.

Conversely, an agent may reach provider APIs yet receive no runs if a firewall blocks connections to HCP Terraform.

When troubleshooting, test each path separately rather than relying on a single ping or single HTTPS check.

## 11. Configuring a workspace to use an agent pool

Once the pool and agents are ready, configure the workspace to use Agent execution mode and select the appropriate pool.

General steps:

1. Create an agent pool in the organization.
2. Create a token for the pool.
3. Deploy one or more agents inside the appropriate network.
4. Confirm agents appear ready/online in the pool.
5. Open the workspace that needs to run Terraform.
6. Set execution mode to Agent.
7. Assign the workspace to the created agent pool.
8. Run a test plan.
9. Verify logs, provider connectivity, and state behavior.
10. Expand to additional workspaces after verification.

A workspace using an agent pool requires an active pool with sufficient capacity. If the pool has no available agents, runs may queue or remain unprocessed.

Settings menu names may vary across HCP Terraform and Terraform Enterprise UIs. Consult current product guides when configuring organizations/workspaces.

## 12. Running Terraform inside a private network

When assigned a run, the agent pulls configuration and launches Terraform in its execution environment. Providers and data sources initiate connections from the agent machine.

Example Kubernetes provider configuration:

~~~hcl
provider "kubernetes" {
  host                   = var.kubernetes_api_endpoint
  cluster_ca_certificate = base64decode(var.kubernetes_cluster_ca)
  token                  = var.kubernetes_token
}
~~~

If the API endpoint only resolves and accepts traffic from a private network, the agent must have:

- A route to the subnet or private endpoint.
- A DNS resolver with appropriate internal records.
- Firewall rules allowing traffic to the API port.
- A trusted certificate chain.
- Credentials with required permissions.
- A provider version compatible with the API.

This example illustrates network requirements only. Avoid passing static Kubernetes tokens via variables when workload identity or suitable short-lived credential mechanisms can be used.

## 13. Agents do not replace provider credentials

An agent token only authenticates the agent to HCP Terraform. It does not represent the cloud permissions Terraform needs.

Provider credentials can come from:

- Workload identity or OIDC federation.
- An IAM role attached to the VM/compute identity.
- A service account or managed identity.
- The SDK's credential chain.
- A protected secret store.
- A provider's internal authentication mechanism.

For example, the AWS provider can use the SDK's credential chain:

~~~hcl
provider "aws" {
  region = var.aws_region
}
~~~

If the agent runs on compute holding an appropriate IAM role, the AWS SDK can obtain credentials from that environment per configuration. Ensure the role holds permissions only for the intended resources and account.

Never embed static cloud access keys in agent images or Terraform code. Because a single agent can serve multiple workspaces, carefully scrutinize default permissions on the machine identity.

## 14. Separating agent pools by trust boundary

An agent may have network routes to multiple systems. Sharing one pool across workspaces with different trust levels risks an untrusted configuration exploiting network access or credentials reachable from the agent host.

Separate pools by boundaries such as:

- Production vs. non-production.
- Tenant or business unit.
- Account/subscription.
- Management networks vs. application networks.
- Workloads authorized to read secrets vs. workloads that are not.
- Systems with differing compliance requirements.

For instance, a production agent pool should only have routes to the production endpoints it needs to manage, and only approved workspaces should be assigned to that pool.

Do not treat agent pools solely as a way to add concurrency. A pool is also an execution and network trust boundary.

## 15. Least privilege for the agent host

An agent host needs permissions to:

- Run the agent process.
- Read the agent token from secret injection.
- Download required configurations and dependencies.
- Execute Terraform CLI and provider plugins.
- Connect to permitted endpoints.
- Write logs and temporary data within needed paths.

Agents should not run as root unless necessary. On VMs or containers, use a dedicated user, narrow filesystem permissions, restrict capabilities, and avoid mounting the Docker socket or sensitive host paths without clear justification.

Also control what workloads can run on agents. Provider plugins, modules, provisioners, and external data sources can execute code in the agent's context. Anyone authorized to change configurations executed on a pool can effectively act inside the execution environment and networks that pool reaches.

## 16. Running agents in containers

Containers standardize environments and simplify version management. You can run agents using HashiCorp's official image, pinning versions per organizational policy.

Illustrative example:

~~~bash
docker run -d \
  --name tfc-agent \
  --restart unless-stopped \
  --env TFC_AGENT_TOKEN \
  hashicorp/tfc-agent:<pinned-version>
~~~

In this example, the `TFC_AGENT_TOKEN` environment variable is passed securely to the Docker daemon. Never replace placeholders with real tokens in documentation or commit files containing secrets.

Points to watch:

- Pin the agent image version or digest instead of using mutable tags.
- Supply tokens from a secret manager or secret injection.
- Restrict container privileges.
- Use ephemeral filesystems or protected volumes.
- Limit CPU/memory to prevent affecting adjacent workloads.
- Configure restart policies and health monitoring.
- Collect logs without exposing tokens.
- Update agents through a tested rollout process.

Never bake tokens into images via `ENV` or `ARG` in a Dockerfile, as tokens remain inside image metadata or layers.

## 17. Deploying multiple agents for higher capacity

One agent processes one run at a time. When multiple workspaces submit runs to a pool concurrently, the number of available agents directly affects wait time.

Example:

~~~text
agent-pool-production
  agent-prod-01  -> running run A
  agent-prod-02  -> running run B
  agent-prod-03  -> idle and ready for run C
~~~

When a pool has multiple agents, HCP Terraform can distribute work to idle agents. This increases parallelism across workspaces, though it does not mean a single workspace automatically runs multiple concurrent applies against the same state.

Size capacity based on:

- Number of active workspaces with frequent runs.
- Average plan/apply duration.
- Frequency of VCS-triggered runs.
- Peak hours.
- CPU, RAM, and network resources of agent hosts.
- API quotas and internal service limits.
- Environment isolation requirements.

Do not scale agents based on workspace count alone. Monitor queue times, agent utilization, run durations, and provider errors.

## 18. Availability and operating an agent pool

Agents sit directly in the execution path. If every agent in a pool stops, runs will wait even when the HCP Terraform control plane is healthy.

Practices:

- Run multiple agents when workloads require high availability or concurrency.
- Place agents across distinct hosts or failure domains.
- Monitor agent and process health.
- Use a process supervisor or orchestration restart policy.
- Monitor disk, memory, CPU, and networking.
- Maintain procedures to replace failed agents.
- Keep agent versions compatible with the platform.
- Verify tokens and connectivity after restarts.

Multiple agents on the same host do not protect against host failure. To tolerate machine or zone outages, place agents across distinct failure domains.

## 19. Agents and private DNS

Private APIs typically use hostnames resolving only inside internal networks. Agents need the environment's proper DNS resolvers and search domains.

Common issues:

- Agent uses public DNS and cannot resolve private hostnames.
- Split-horizon DNS returns an address different from the expected environment.
- Resolver lacks routes to internal DNS servers.
- Certificate hostname mismatches the accessed name.
- DNS TTL or caching causes the agent to use stale addresses.
- Containers fail to inherit host DNS settings.

When testing, run diagnostics from inside the agent's exact execution environment. Resolving a hostname on a developer laptop does not prove the agent container/VM can resolve it.

Never hard-code provider endpoints to static IPs merely to bypass DNS issues if the architecture relies on hostnames and TLS validation.

## 20. Proxies, firewalls, and TLS

Enterprise environments often require agents to traverse outbound proxies or egress firewalls.

Verify:

- Can the agent establish TLS connections to HCP Terraform endpoints?
- Does the proxy support the connection types the agent requires?
- Is the proxy's certificate chain trusted inside the agent runtime?
- Do firewalls block provider APIs/private endpoints?
- Does DNS resolve accurately when traversing the proxy?
- Do provider plugins need access to a registry or mirror?
- Do internal APIs require client certificates or custom CAs?

Never disable TLS verification to work around certificate errors. Install the appropriate CA certificates and configure the runtime/provider trust store.

If TLS inspection is enabled, verify the agent and all tools running inside it can validate proxy-issued certificate chains. Never embed CA private keys inside shared images.

## 21. Agent access to provider registries and module sources

Agents run Terraform CLI, so the execution environment needs required dependencies:

- Accurate Terraform CLI version.
- Provider plugins per `.terraform.lock.hcl`.
- Module sources per configuration.
- Private registry credentials if needed.
- Network access to registries or mirrors.
- Appropriate CA/proxy settings.

If private networks block public registries, organizations can use a provider mirror or internal registry under a supported architecture.

Example configuring a provider installation mirror in CLI configuration:

~~~hcl
provider_installation {
  filesystem_mirror {
    path    = "/opt/terraform/provider-mirror"
    include = ["registry.terraform.io/*/*"]
  }

  direct {
    exclude = ["registry.terraform.io/*/*"]
  }
}
~~~

This CLI configuration file belongs to the agent environment, not Terraform module HCL. Ensure the mirror contains all required provider versions and checksums matching the lock file.

Module sources must also be reachable from the agent or supplied via an appropriate mechanism. Never assume an agent automatically has permission to read every private Git repository simply because it is registered with HCP Terraform.

## 22. Agents do not automatically solve private VCS connectivity

Distinguish configuration sources from the execution network.

HCP Terraform can integrate with VCS to receive repository changes and trigger runs. Agents let Terraform execute inside a private network, yet do not assume having an agent automatically resolves every connectivity issue between the HCP Terraform control plane and a private VCS server.

If a VCS server is reachable only internally, check supported VCS integration methods, network connectivity requirements, and how configuration versions are delivered. Agent execution and private VCS integration are related but distinct architectural concerns.

For private module sources or provider mirrors that Terraform CLI fetches during runs, verify connectivity from the agent to those sources.

## 23. Agents and remote state

When a workspace uses HCP Terraform as remote state, HCP Terraform continues managing state versions and locking within the run context. The agent executes Terraform inside the private network without turning state into persistent local state on the agent host.

Benefits include:

- State and run history stay centralized in the control plane.
- Workspace and state access follow HCP Terraform RBAC.
- Agents do not become long-term state storage locations.
- Multiple agents in a pool can execute runs under HCP Terraform coordination.

Nevertheless, the execution environment temporarily processes sensitive data from configurations, providers, or plans. Protect filesystems, logs, caches, and host lifecycles.

If configurations use a backend other than HCP Terraform, design that backend's credentials and network requirements separately. Agents do not confer backend permissions on their own.

## 24. Cloud permissions and private service access

An agent host having a network route does not mean Terraform holds API permissions. All of the following must hold simultaneously:

1. Valid routes and firewall paths.
2. Proper DNS resolution.
3. Verified TLS certificates.
4. Valid credentials.
5. IAM/RBAC allowing the action.
6. Matching provider endpoints and versions.

For instance, an agent can reach the Kubernetes API yet the provider fails because its token lacks permission to read a namespace. Or credentials may hold full permissions while a firewall blocks routes to the private endpoint.

Classify errors by network, DNS, TLS, authentication, authorization, and provider schema to pinpoint root causes.

## 25. Observing agents and runs

Monitor both agent status and run status:

**Agent health**

- Is the agent online/ready?
- Is the agent version appropriate?
- Is the agent maintaining stable connectivity to HCP Terraform?
- Does the host have sufficient CPU, RAM, and disk?
- Was the token revoked or misconfigured?
- Are there DNS, proxy, or TLS errors?

**Run health**

- Is the run entering the queue?
- Does the pool have an available agent?
- Does `terraform init` download providers/modules?
- Can providers connect to private endpoints?
- Is plan/apply rejected due to IAM/RBAC?
- Are state locks acquired and released properly?
- Do logs point to control-channel or execution-path errors?

Do not rely solely on an "agent online" indicator. An online agent proves control-plane communication works as needed; it does not prove every private API is reachable.

## 26. Layered troubleshooting

| Symptom | Layer to inspect | Troubleshooting direction |
|---|---|---|
| Agent missing from pool | Token/control channel | Check token, organization/pool, and outbound TLS |
| Agent online but runs wait long | Pool capacity/queue | Check agent count, run queue, and workspace assignment |
| Agent picks up run but init fails | Registry/module dependencies | Check DNS, proxy, mirrors, lock file, and credentials |
| Provider timeouts | Network path | Check routes, firewalls, private endpoints, and DNS |
| TLS handshake failure | Certificates/proxy | Check CA trust, hostnames, and TLS inspection |
| API returns 401 | Authentication | Check tokens or cloud credentials |
| API returns 403 | Authorization | Check IAM/RBAC and resource scope |
| Private hostname does not resolve | DNS | Check resolver from inside the agent runtime |
| Agent stops mid-run | Host/runtime | Check OOM, disk, process supervisor, and host events |
| Run locked or stale | State/run lifecycle | Check workspace queue, state locks, and previous runs |

When troubleshooting, record the run ID, workspace, agent name, timestamp, and failure layer. Never post agent tokens, cloud credentials, or raw state into public tickets/logs.

## 27. Limitations to understand

Agents bring execution into private networks, yet they do not solve every connectivity or security challenge:

- Do not automatically create VPNs or routes into private subnets.
- Do not automatically provision provider credentials.
- Do not replace IAM/RBAC.
- Do not allow the HCP Terraform control plane direct access to arbitrary private endpoints.
- Do not automatically solve private VCS integration.
- Do not eliminate the need to access registries/module sources.
- Do not replace state locking or workspace access controls.
- Do not make provider plugins or configuration code inherently trustworthy.
- Do not ensure high availability with only a single agent/host.
- Do not protect temporary data if the agent host and filesystem are unsecured.

Design networking, identity, execution, and state as independent yet coordinated layers.

## 28. Checklist for deploying agents in private networks

**Architecture**

- Have all APIs/private endpoints Terraform needs to reach been identified?
- Are agents placed in appropriate subnets or network segments?
- Are control plane and execution paths clearly distinguished?
- Are workspaces assigned to the right agent pools?
- Are pools separated by production/non-production and trust boundaries?

**Connectivity**

- Do agents have outbound TLS to HCP Terraform?
- Are DNS, proxies, and CA trust configured accurately?
- Are routes open to provider APIs/private endpoints?
- Are provider registries, module sources, or mirrors reachable?
- Has VCS connectivity been evaluated separately?

**Identity and permissions**

- Are agent tokens stored securely with revocation procedures?
- Are cloud credentials separated from agent tokens?
- Do agent hosts and provider roles follow least privilege?
- Are workspaces allowed to use the pool strictly controlled?
- Is untrusted code prevented from running on production pools?

**Operations**

- Do agents have monitoring and restart policies?
- Does capacity match concurrent run volume?
- Are multiple agents spread across failure domains when HA is needed?
- Are agent versions managed and updated?
- Are logs and runbooks in place for networking, DNS, TLS, IAM, and cleanup?

## 29. Key takeaways

HCP Terraform agents let Terraform execute inside an organization-controlled private network while HCP Terraform continues managing workspaces, run lifecycles, policies, approvals, and remote state. Agents initiate outbound connections to the control plane, pull runs, and stream logs/status; Terraform CLI and providers run from the agent environment so they can reach private APIs, DNS, and endpoints allowed by the agent's network.

An agent pool is an execution grouping and capacity boundary. Assign workspaces to matching pools, separate pools by trust boundaries, protect agent tokens, issue separate least-privilege cloud credentials, and control outbound networking. An online agent does not prove provider APIs are reachable; separately verify the control channel, registry/module sources, DNS, routes, TLS, authentication, and authorization.

Agents are not VPNs, do not grant provider permissions automatically, and do not give the HCP Terraform control plane direct access into internal networks. Good designs combine agent placement, egress policies, identity federation, state/RBAC controls, monitoring, and operational procedures to deploy private infrastructure under control.
