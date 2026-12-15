# Instance Metadata Service

## Learning Objectives

After this lesson, you will be able to:

- Explain the Instance Metadata Service (IMDS) and identify the role of metadata endpoints in cloud infrastructure.
- Distinguish between instance metadata, instance identity, user data, and credentials used by workloads.
- Describe common metadata service implementations in AWS, Google Cloud, and Microsoft Azure.
- Identify risks when metadata endpoints can be accessed by unauthorized applications, containers, or workloads.
- Analyze how SSRF, process compromise, and weak network configurations can lead to credential or infrastructure information exposure.
- Design IAM least privilege, workload identity, and network controls to reduce impact upon unauthorized metadata access.
- Protect user data, tokens, logs, and sensitive configuration information.
- Test metadata reachability within approved scope and establish monitoring and incident response procedures.

## 1. What is the Instance Metadata Service?

The **Instance Metadata Service (IMDS)** is an interface provided by a cloud platform for a virtual machine or workload to query information about its running environment. Information may include instance ID, deployment zone, network interfaces, IP addresses, image, machine configuration, startup data, and workload identity.

Some cloud providers also deliver short-lived credentials via the metadata endpoint for instances or workloads assigned an identity. Applications can use these credentials to call cloud services without embedding long-lived access keys in source code or images.

IMDS is typically accessed via a link-local address or internal hostname meaningful only within the cloud environment. Therefore, this endpoint may not appear as a public Internet service, yet it still resides within the network attack surface of the instance, containers, and applications running on it.

Metadata endpoints must be treated as a security boundary. If an application has an SSRF vulnerability or a compromised process can access IMDS, an attacker can read configuration information or credentials that the workload is permitted to retrieve. Subsequent impact depends on that identity's permissions.

### 1.1. What types of data does IMDS provide?

Information is typically categorized into:

- **Instance metadata:** ID, machine type, availability zone, region, network interfaces, and configuration details.
- **Instance identity:** evidence or attributes identifying the instance/workload in the cloud.
- **User data / startup data:** data provided by the deployer to initialize the instance or configure applications.
- **Workload credentials:** temporary tokens or credentials bound to an instance role, managed identity, or service account.
- **Platform metadata:** provider-managed information supporting agents and applications.

Not every provider or workload type exposes the same data. Paths, headers, API versions, and authentication mechanisms differ by platform.

### 1.2. Why does IMDS belong to the attack surface?

IMDS can expose:

- Topology, network interfaces, private IPs, and resource location info.
- Role names, service accounts, or identities attached to the workload.
- Temporary credentials to call cloud APIs.
- User data that may hold sensitive configurations if poorly designed.
- Information useful for fingerprinting and selecting subsequent attack paths.

A temporary credential is still a valuable credential. If granted broad permissions, with sufficient remaining lifetime or continuous refresh while the attacker retains access, it can create a movement path from an application to other cloud resources.

## 2. Metadata, user data, and workload identity

These three concepts are often used together but have distinct meanings.

| Concept | Purpose | Examples | Risk to manage |
|---|---|---|---|
| Instance metadata | Describes the instance environment | ID, region, network interface | Exposure of topology and infrastructure details |
| User data | Passes initialization data provided by operators | Startup scripts, bootstrap config | Exposure of secrets or sensitive commands |
| Workload identity | Identifies the workload when calling cloud services | Instance role, managed identity, service account | Credentials abused beyond intended privilege |

### 2.1. Instance metadata is not a secret store

Individual metadata fields might seem benign in isolation, but when combined can reveal topology or help attackers select targets. The metadata endpoint must not be used to store passwords, API keys, or arbitrary secrets.

If secrets are needed, use a secret manager with appropriate identities and policies. Do not treat the metadata service as a general-purpose secret repository.

### 2.2. User data should not contain secrets

User data is frequently used to pass initialization configurations. Its contents can be stored, retrieved, or surfaced in logs and management tools depending on the platform. Do not place private keys, passwords, access tokens, or long-lived credentials in startup scripts.

Use a secret manager or secure bootstrap mechanisms to fetch secrets when the workload needs them. Restrict who can read user data and review legacy images/templates.

### 2.3. Workload identity instead of static credentials

Rather than placing long-lived access keys in configuration files, workloads can obtain short-lived credentials through an identity attached to the instance or service account. This reduces the risk of long-lived secret leakage, though the credential-issuing endpoint still requires protection and the identity's permissions must be minimal.

## 3. Metadata endpoint addresses and behavior

Metadata services are typically served over link-local addresses or internal hostnames. Addresses and protocols depend on the provider.

| Provider | Common endpoint/characteristics | Notable protection mechanisms |
|---|---|---|
| AWS EC2 | IPv4 link-local `169.254.169.254`; IPv6 `fd00:ec2::254` when enabled and supported | IMDSv2 session token, metadata options, hop limit |
| Google Cloud | `metadata.google.internal` and link-local address `169.254.169.254` | `Metadata-Flavor: Google` header, service account scopes, and IAM |
| Microsoft Azure | `169.254.169.254` with IMDS path and API version | `Metadata: true` header, managed identity, and API version |
| Other platforms | May use dedicated endpoints or agents | Verify specific provider documentation and configurations |

Do not assume all cloud providers share the same endpoints, headers, or token mechanisms. Confirm the provider, compute service type, API version, and actual configuration before designing policies.

### 3.1. Link-local addresses

Link-local addresses operate within the local network scope of the host or network environment. They are not routed like regular Internet addresses, yet processes on the instance can reach them if routes and policies allow.

Consequently, perimeter firewalls do not necessarily block IMDS access from the instance itself. Controls are needed at the host, network namespace, container runtime, proxy, and application layers.

### 3.2. Metadata hostnames

Some providers publish internal hostnames pointing to the metadata service. DNS resolution can depend on the resolver and environment. Do not block only a hostname while ignoring the corresponding link-local address or IPv6 path if supported by the provider.

### 3.3. Do not guess from addresses

A link-local address may be used by multiple infrastructure services. Verify endpoints according to the provider and workload type. Do not blindly apply blocking or allowlist rules that disrupt other system services.

## 4. AWS EC2 Instance Metadata Service

AWS EC2 provides IMDS for instances to fetch metadata and instance profile credentials when an IAM role is attached.

### 4.1. IMDSv1 and IMDSv2

- **IMDSv1** uses direct requests to the metadata endpoint without requiring a session token.
- **IMDSv2** uses session-oriented requests: the client first requests a token via a PUT method, then sends that token in a header when reading metadata.

IMDSv2 adds a useful barrier against certain simple SSRF and request forgery patterns because attackers need the capability to craft requests with the required method and header. However, IMDSv2 is not a standalone control. If an SSRF vulnerability allows attackers to control methods and headers or flexibly proxy requests, the token requirement may not stop every case.

### 4.2. Metadata options

When configuring EC2, manage metadata options such as:

- Whether the endpoint is enabled.
- Whether IMDSv2 tokens are required.
- Hop limit for token responses.
- IPv6 support if needed.
- Default configurations at the account, launch template, and instance levels.

Prefer requiring IMDSv2 and disabling IMDSv1 if workloads are compatible. Check for drift between account defaults, launch templates, and running instances.

### 4.3. Instance profiles and IAM roles

Credentials fetched from IMDS can represent the IAM role attached to the instance. The role's permissions determine which cloud resources the credentials can access.

Do not attach a broad administrative role to an instance just because an application needs to read one bucket or write logs. Separate roles by workload, environment, and duty; constrain resources/actions and access conditions.

### 4.4. Hop limits and containers

The hop limit affects how many network hops an IMDS response can traverse. A low value can reduce the ability of some containers to receive responses across network namespaces, but it must be tested against actual CNI/container architectures. Do not treat hop limits as a complete control to prevent all containers from accessing metadata.

For containers needing separate cloud identities, prefer dedicated workload identity mechanisms instead of granting access to a shared instance role.

## 5. Google Cloud metadata server

Google Cloud provides a metadata server for VMs and supported workloads. The metadata server can return instance info, project info, and credentials for the service account attached to the workload.

### 5.1. Request header

Requests to the metadata server typically require the header:

~~~http
Metadata-Flavor: Google
~~~

This header helps distinguish intentional requests to the metadata server and reduces certain accidental accesses. It does not replace IAM, workload isolation, or SSRF controls. If an SSRF primitive allows sending arbitrary headers, an attacker can attempt to satisfy the header requirement.

### 5.2. Service account credentials

VMs can use an attached service account to retrieve access tokens. Both scopes and IAM roles affect service access capabilities. Scopes should not be treated as a replacement for IAM policies; configure both according to platform requirements.

### 5.3. Workload identity for Kubernetes

For workloads on Google Kubernetes Engine, Workload Identity Federation for GKE binds Kubernetes service accounts to Google Cloud identities per policy, reducing the need to use node credentials across all pods.

Each workload needs a dedicated identity and should only impersonate appropriate service accounts. Do not grant broad cloud permissions to node service accounts if pods do not need them.

## 6. Microsoft Azure Instance Metadata Service

Azure IMDS provides VM information and supports fetching tokens for Managed Identities when configured.

### 6.1. Header and API version

Requests to Azure IMDS typically require the header:

~~~http
Metadata: true
~~~

The endpoint uses an API version in the query per provider contract. Applications must use supported versions and handle responses/errors per relevant documentation. Do not send requests to arbitrary user-supplied metadata endpoints.

### 6.2. Managed identities

Managed Identity allows workloads to obtain tokens to call Azure resources without storing client secrets in applications. Identities can be system-assigned or user-assigned.

- Attach identities according to workload needs.
- Grant only necessary roles on specific resources.
- When multiple user-assigned identities exist, select identities via controlled server-side configuration.
- Revoke role assignments and identities when workloads are no longer needed.
- Monitor abnormal token acquisition.

### 6.3. Containers and Azure Workload Identity

For Kubernetes, Azure Workload Identity can link Kubernetes service accounts to Microsoft Entra identities via federation. This separates pod identities from shared node identities when supported by the architecture.

Do not assume every pod needs access to Azure IMDS. Explicitly identify which pods use managed identities and block unnecessary access paths per platform capabilities.

## 7. Credential exposure and blast radius

If IMDS returns workload credentials, unauthorized access can translate into cloud API access.

### 7.1. Typical attack path

~~~text
Untrusted request
       |
       v
Application endpoint
       |
       | SSRF / unsafe proxy / compromised process
       v
Instance metadata endpoint
       |
       v
Temporary workload credential
       |
       v
Cloud API using workload identity
       |
       v
Resources allowed by IAM policy
~~~

This is a conceptual risk model. Exploitability depends on how the application makes requests, metadata protections, network isolation, and IAM.

### 7.2. Credential permissions determine impact

Credentials can only perform actions permitted to the identity, barring other bugs or misconfigurations. Thus, least privilege is a critical mitigation even if the metadata endpoint is accessed.

Evaluate:

- Permitted actions.
- Resource ARNs/IDs and scope.
- Conditions by tag, network, account, or principal.
- Ability to assume roles or impersonate other identities.
- Permissions to read secrets, snapshots, object storage, or the control plane.
- Ability to modify security groups, firewalls, policies, or compute resources.

### 7.3. Temporary credentials still require protection

Short-lived credentials reduce usage windows upon exposure, but do not eliminate risk. Attackers can use them immediately while valid or maintain a foothold to continuously fetch new credentials.

Do not place tokens in URLs, logs, error responses, telemetry, or unprotected temporary files.

## 8. SSRF and metadata access

Server-Side Request Forgery (SSRF) occurs when a server sends requests to destinations influenced by an attacker. If the server can reach the metadata endpoint, SSRF can become a path to read instance info or credentials.

### 8.1. Features prone to SSRF

- URL previews or link unfurling.
- Importing data from URLs.
- Webhook testers or callback validators.
- PDF/image renderers loading remote resources.
- Proxy or fetch endpoints.
- Avatar, feed, or document converter integrations.
- Plugins with HTTP calling permissions.

### 8.2. Application controls

- Do not accept arbitrary URLs if functionality can use destination keys or provider allowlists.
- Parse URLs with standard libraries.
- Allow only required schemes and hosts.
- Resolve DNS and check destination addresses against policies.
- Block link-local, loopback, private, and reserved addresses when there is no valid use case.
- Re-validate after redirects; limit redirect counts.
- Handle IPv4, IPv6, and canonical address formats.
- Do not forward credentials, cookies, or Authorization headers to external destinations.
- Cap timeouts, response sizes, and concurrency.

### 8.3. Network and runtime controls

- Block egress from workloads to metadata endpoints if workloads do not need them.
- Use host firewalls, network namespaces, or appropriate CNI policies.
- Protect proxies and service fetchers against network control bypasses.
- Separate workloads needing metadata from those that do not.
- Do not rely solely on WAFs or regexes blocking IP strings.
- Test both direct access paths and paths via proxies.

### 8.4. IMDSv2 and header requirements do not replace SSRF fixes

Requiring tokens or special headers can stop some simple forged requests. If an application allows attackers to control methods, headers, URLs, and redirects, this barrier may be insufficient. Fixing the root SSRF and constraining IAM permissions remain the primary controls.

## 9. Containers, Kubernetes, and metadata isolation

Containers often share kernels and network paths with nodes depending on platform configuration. If a container can reach the node's IMDS, it can obtain credentials bound to the node or instance.

### 9.1. Risk of node credential inheritance

If multiple pods share a node role or instance identity, one compromised pod gains broader permissions than its function requires. This is an identity separation and blast radius problem.

### 9.2. Isolation principles

- Use dedicated workload identities for pods or services where supported by the provider.
- Restrict node role permissions; grant only needed platform permissions.
- Block pods not needing identities from accessing metadata endpoints.
- Control `hostNetwork`, privileged containers, and host namespaces.
- Use appropriate network policies or host-level enforcement.
- Inspect the CNI and actual packet paths.
- Monitor new pods, new service accounts, and identity bindings.
- Do not allow debug containers or sidecars to open access paths outside policy.

### 9.3. Kubernetes on AWS

For EKS, consider IAM Roles for Service Accounts (IRSA) or EKS Pod Identity to grant dedicated permissions to workloads. Restrict node instance profile permissions and configure IMDS so unnecessary pods do not obtain node credentials. Hop limits can be part of the design, but must be tested alongside the CNI and deployment mode.

### 9.4. Kubernetes on Google Cloud and Azure

GKE Workload Identity Federation and Azure Workload Identity allow binding cloud identities to Kubernetes service accounts via federation. Inspect trust conditions, namespaces, service accounts, audiences, and impersonation permissions. Do not allow all service accounts in a cluster to share a broadly privileged cloud identity.

## 10. Network controls and metadata access policies

Metadata endpoints are typically accessed from hosts or workloads via internal network paths. Controls must be designed around where enforcement actually happens.

### 10.1. Host-level controls

Host firewalls or network filtering mechanisms can limit which processes/users are allowed to reach metadata. Policies must accommodate system agents and provider integrations that require metadata.

Avoid blanket rules that break legitimate cloud agents, monitoring, or credential providers. Test on specific images and instance types before rollout.

### 10.2. Container-level controls

Determine whether policies apply at the node, pod, network namespace, or eBPF/CNI level. Standard Kubernetes network policies do not always govern all link-local paths or host-level traffic identically; verify CNI and platform behavior.

### 10.3. Proxies and NO_PROXY

Some applications use HTTP proxies for outbound traffic and configure `NO_PROXY` to bypass proxies for internal addresses. If the metadata address is in the bypass list, requests can go straight to the endpoint. Conversely, proxies may be configured to allow metadata access.

Review proxy environments, transparent proxies, service mesh egress, and routes to know which paths metadata requests take.

### 10.4. IPv4 and IPv6

If a provider supports metadata over IPv6, blocking only IPv4 is insufficient. Inventory routes, firewalls, and policies for every enabled protocol/address family. Do not assume provider IPv6 addresses without verifying configurations.

## 11. IAM least privilege and workload identity

Even if a metadata endpoint is reached, credential permissions must constrain the impact.

### 11.1. Separating roles by workload

Do not share one instance role across multiple unrelated applications. Separate identities by service, environment, and duty. Workloads should receive permissions only to required resources.

### 11.2. Least privilege

- Constrain specific actions rather than wildcards.
- Constrain specific resources.
- Use conditions by principal, tag, account, or network where appropriate.
- Do not grant administrative permissions merely to solve a minor read/write operation.
- Restrict assume-role/impersonation chains.
- Review policies periodically and when services change.

### 11.3. Credential lifetime and rotation

Use short-lived credentials and provider-managed rotation mechanisms. Monitor token acquisition and abnormal refreshes. Do not save long-term copies of credentials in caches or files.

### 11.4. Identity federation

When workloads run outside VMs or inside Kubernetes, use federation/workload identity instead of static keys whenever possible. Bind trust by subject, namespace, service account, audience, and environment. Avoid overly broad trust conditions.

## 12. User data, startup scripts, and bootstrapping

User data typically assists instance initialization using scripts or configurations. This data can affect boot-time behavior and may be readable by components with appropriate permissions.

### 12.1. Do not store secrets in user data

Do not put passwords, API keys, private keys, tokens, or long-lived secrets in user data. Startup scripts can surface in logs, image pipelines, snapshots, or management tools depending on the environment.

Use a secret manager with minimal identity to fetch secrets at runtime; limit script output and remove temporary data when no longer needed.

### 12.2. Protecting bootstrapping

- Verify sources of startup configurations.
- Review launch template/image changes.
- Restrict permissions to modify user data and instance metadata options.
- Audit bootstrap configurations.
- Avoid running scripts that download and execute unverified content.
- Pin artifacts and verify checksums/signatures via pipelines.
- Separate bootstrap identity from runtime identity if needed.

### 12.3. Metadata options drift

An instance may be created from an old launch template or an overridden configuration. Verify actual metadata endpoints, token requirements, and hop limits on running instances, not just default settings.

## 13. Monitoring and auditing

### 13.1. Events to monitor

- Changes to metadata options or endpoint configurations.
- Changes to instance profiles, roles, service accounts, or managed identities.
- Abnormal credential issuance or token acquisition.
- Changes to IAM policies, role bindings, or federation trusts.
- Metadata access from workloads outside baseline.
- Changes to host firewalls, network policies, or egress rules.
- New privileged pods, `hostNetwork` pods, or service accounts.
- Changes to startup scripts/user data.
- SSRF findings or outbound requests to link-local destinations.

Not every provider logs individual IMDS requests. It may be necessary to combine control plane audits, host telemetry, eBPF/network flows, and application logs.

### 13.2. Signals requiring alerts

- Workloads that do not need cloud APIs starting to retrieve credentials.
- A role used from an unusual workload or network zone.
- Sudden spikes in token acquisition count.
- Instance roles gaining new permissions or wildcard permissions.
- Metadata options downgraded to a weaker mode.
- Containers accessing link-local metadata outside policy.
- User data containing secret-like strings or download-and-execute commands.
- SSRF endpoints making requests to link-local/reserved addresses.

### 13.3. Do not log credentials

Do not record token responses, access keys, session tokens, secrets, or full metadata payloads in logs. When correlation is required, log identity, resource, timestamp, request ID, and policy decision in a manner that does not expose credentials.

## 14. Scoped IMDS testing

Testing must identify the cloud account/project/subscription, instance or cluster, workload, role, environment, and approver. Use test workloads and least-privilege test identities; do not extract or store production credentials to demonstrate risk.

| Group | Case to verify | Expected outcome |
|---|---|---|
| Inventory | List instances/workloads with metadata endpoints | Clear owners and access needs |
| Endpoint configuration | IMDS enabled/disabled and token requirements | Matches provider baseline |
| AWS protocol | Whether instances require IMDSv2 | IMDSv1 disabled if workloads are compatible |
| GCP requests | Metadata access requires appropriate header | Only intended workloads access |
| Azure requests | Metadata access uses valid header and API version | Only intended workloads access |
| IAM | Role/service account permissions beyond need | Permissions reduced to least privilege |
| SSRF | URL-fetch endpoint attempts to reach link-local | Request blocked per policy |
| Redirect | External URL redirects to metadata address | Redirect re-validated and blocked |
| Container isolation | Pod not needing identity attempts metadata access | Does not receive node credentials |
| Workload identity | Pod/service uses dedicated identity | Does not inherit shared role unintentionally |
| Network | IPv4/IPv6, proxies, and direct routes | No policy bypass paths |
| User data | Startup data containing secrets or credentials | Secrets moved to secret manager |
| Monitoring | Role changes, metadata options, and anomalous access | Appropriate audits/alerts generated |
| Logging | Metadata response containing tokens | Raw credentials not logged |
| Incident response | Suspected identity exposure | Revoke/rotate and investigation procedures exist |

### 14.1. Post-change testing

Re-evaluate when:

- Adding instance types, node pools, or container runtimes.
- Enabling/disabling IMDS or changing metadata protocols.
- Changing IMDSv2 requirements, hop limits, or IPv6.
- Changing instance profiles, managed identities, or service accounts.
- Changing IAM policies or federation trusts.
- Adding SSRF-capable features, URL fetchers, or document renderers.
- Changing CNI, host firewalls, proxies, or egress policies.
- Changing startup scripts, launch templates, or machine images.

Every finding must link to the instance/workload, provider, identity, endpoint, policy, evidence, and re-verification results.

## 15. Example: protecting an image processing workload on VMs and Kubernetes

A platform accepts user images and generates thumbnails. The service runs on VMs or Kubernetes and needs to write outputs to object storage.

### 15.1. Risky design

- VMs use a role with account-wide administrative permissions.
- The image processor has a feature to fetch URLs to pull external images.
- Containers are allowed to access the node's metadata endpoint.
- User data contains long-lived credentials.
- Processes write full metadata responses to debug logs.
- No alerts exist when roles or metadata options change.

If the image processor is exploited via SSRF or a parser vulnerability, an attacker can attempt to access metadata and use the workload's credentials.

### 15.2. Safer design

- Separate role/identity for the image processor, allowing writes only to the required bucket/prefix.
- Use dedicated workload identity for pods if supported by the platform.
- Block metadata access for workloads that do not need it; constrain node roles.
- Enforce secure metadata protocols per provider.
- URL fetcher uses an allowlist and blocks link-local/private destinations.
- Parser runs in a sandbox with no unnecessary egress.
- User data contains only bootstrap config without secrets.
- Log identities and processing outcomes without logging tokens.
- Monitor IAM changes, metadata options, and requests to link-local addresses.

### 15.3. Layered controls

| Layer | Control |
|---|---|
| Cloud configuration | Metadata options and instance identity baseline |
| Network | Link-local/egress controls, IPv4/IPv6, and proxy policies |
| Workload | Dedicated service account, container isolation |
| IAM | Minimal role, resource scope, and short-lived credentials |
| Application | SSRF prevention and URL allowlist |
| File processing | Parser sandbox and resource limits |
| Secrets | Secret manager; never use user data as a secret store |
| Operations | Audit, alerting, credential rotation, and incident response |

## 16. Common mistakes

- **Treating metadata as harmless data:** credentials and topology can reside on the same interface.
- **Putting secrets in user data:** startup configurations can be read or persisted in multiple places.
- **Enabling IMDSv2 and ignoring SSRF:** flexible requests may still satisfy methods/headers in certain scenarios.
- **Using overly broad instance roles:** one compromised workload can impact many resources.
- **Letting all pods use the node identity:** eliminates privilege separation across workloads.
- **Blocking only IPv4:** misses IPv6 endpoints if supported by the provider.
- **Blocking only hostnames:** requests can use link-local addresses directly.
- **Relying only on network perimeters:** metadata is reachable from internal host/container paths.
- **Assuming CNI network policies always block link-local:** behavior depends on the CNI and host networking.
- **Failing to re-check redirects in URL fetchers:** destinations can change after initial validation.
- **Logging metadata tokens:** creates extra copies of credentials in observability systems.
- **Not checking actual instance configurations:** launch templates and instance overrides can differ.
- **Assuming short-lived credentials need no protection:** attackers can still use them within their validity window.
- **Lacking a revoke/rotate process:** metadata exposure incidents can persist.
- **Confusing instance identity with user identity:** workload authentication does not prove end-user permissions.

## 17. Instance metadata service review checklist

- [ ] All instances, nodes, containers, and workloads capable of reaching metadata are inventoried.
- [ ] Provider, endpoint, protocol, and API version are accurately identified.
- [ ] Metadata is enabled only for workloads with a legitimate need.
- [ ] User data contains no passwords, tokens, private keys, or long-lived secrets.
- [ ] Workload identities are separated by service, tenant, and environment.
- [ ] Instance roles/node roles have minimal permissions and clear resource scopes.
- [ ] AWS IMDSv2 is required where workloads are compatible; IMDSv1 is disabled per baseline.
- [ ] GCP metadata access and service account IAM/scopes are properly configured.
- [ ] Azure IMDS/Managed Identity uses appropriate headers, API versions, and role assignments.
- [ ] Containers/pods not needing identities are blocked from the metadata endpoint.
- [ ] Kubernetes workload identity is preferred over shared node credentials.
- [ ] Host firewalls, CNI, network namespaces, and egress policies are tested.
- [ ] Both IPv4 and IPv6 metadata paths are reviewed.
- [ ] SSRF controls block link-local/private/reserved destinations and validate redirects.
- [ ] Proxies, `NO_PROXY`, and direct routes create no out-of-policy bypass paths.
- [ ] Metadata options, role assignments, and bootstrap configurations are audited.
- [ ] Short-lived credentials are not recorded in logs, URLs, files, or telemetry.
- [ ] Alerts exist for abnormal metadata access, role changes, and token acquisition spikes.
- [ ] Procedures exist to revoke/rotate credentials and investigate compromised workloads.
- [ ] Testing is executed within approved scope and after changes.

## Conclusion

The Instance Metadata Service is a useful yet sensitive cloud infrastructure interface because it can supply instance information and workload credentials. If unnecessary applications, containers, or processes can reach the endpoint, SSRF flaws or local compromise can become a path to acquire cloud identities. Protecting IMDS requires configuring provider-appropriate protocols, dedicated workload identities, IAM least privilege, metadata access isolation, SSRF controls, and user data protection. When endpoints, roles, network paths, and credential lifecycles are inventoried, monitored, and tested, organizations can reduce the risk of an application bug turning into unauthorized access to cloud resources.
