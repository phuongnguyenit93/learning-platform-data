# Separating Test Networks from Management Systems and Production Environments

In `DEVSECOPS_PIPELINE_SECURITY`, test jobs typically execute code and dependencies that have not been fully verified. If test runners can connect directly to management systems or production, a flaw in a test, build script, or dependency can become a lateral movement path to critical assets. Separating the test network from management networks and production environments limits the blast radius if a job or runner is compromised.

Network segmentation must be enforced at the network layer and target systems, not solely through workflow conditions. Test runners must lack routes, firewall permissions, or credentials enabling access to production. Necessary flows such as fetching dependencies, shipping logs, or coordinating jobs must traverse clearly defined endpoints and policies. Production deployments should operate inside a dedicated execution domain with separate identities, approvals, and restricted network paths.

## 1. Why Separate the Test Network?

Test jobs can execute code from pull requests, contributor-edited scripts, package hooks, or external tooling. These components can open network connections, inspect environment details, or probe services reachable by the runner. If the same network lets test runners connect to the control plane, secret manager, hypervisors, management registries, or production databases, a compromised job can reach assets far outside testing scope.

Key risks include:

- **Lateral movement:** test runners use routes or credentials to reach management hosts, other runners, or internal services.
- **Credential exposure:** job code reaches metadata services, secret endpoints, or management APIs accessible to the runner.
- **Unauthorized production access:** test scripts connect to production databases, clusters, queues, or APIs due to overly permissive network policies.
- **Control plane impact:** compromised runners attempt to reach CI management APIs, cloud, virtualization, or configuration systems.
- **Exfiltration:** source code, artifacts, test data, or secrets are transmitted to unintended endpoints.
- **Cross-environment attacks:** jobs in the test network affect staging/production due to peering, routes, or accidentally broadened firewall rules.

Network separation does not replace application-level authorization. Production APIs still require authentication and authorization even when reachable solely from the deploy network. Conversely, strong credentials are never a reason to open broad network access to runners.

## 2. Defining Network Zones and Trust Boundaries

Before writing firewall rules, map network zones, components, and data flows. A reference model includes:

| Zone | Typical Components | Purpose and Trust Level |
|---|---|---|
| Management network | Bastions, runner management systems, hypervisors/control planes, cloud configuration, directory services, network management | Reserved strictly for controlled administrative accounts and systems. Accepts no arbitrary connections from test jobs. |
| CI control plane network | Orchestrators, schedulers, webhook receivers, artifact metadata services | Coordinates workflows and manages state; communicates with runners over authenticated channels. |
| Test runner network | Runners handling pull requests, builds, and tests | Domain capable of executing untrusted code; reaches only services needed for testing. |
| Dependency/mirror network | Package mirrors, source caches, container registry read endpoints | Supplies dependencies and images read-only; not a bridge to production. |
| Artifact/release network | Artifact stores, signing services, release registries | Accepts verified artifacts and grants write permissions strictly to dedicated publish jobs. |
| Staging/test environment network | Staging applications, test databases, mock services | Used for integration testing; data and credentials separated from production. |
| Production network | Live workloads, databases, APIs, clusters, and services | Accepts traffic strictly from approved deployment/operations sources. |
| Monitoring/logging network | SIEM, log collectors, metrics, and audit storage | Receives telemetry in a controlled direction; jobs cannot alter or delete evidence. |

Zones may be distinct VPCs/VNets, subnets, VLANs, security zones, namespaces with network policies, or layered combinations. Zone names provide no isolation if they share routes, firewall rules, or credentials. Document which boundaries are enforced by routers, firewalls, security groups, network policies, proxies, and target systems.

## 3. Secure Network Flow Model

The diagram below illustrates how test runners reach required services without direct paths to management or production. Publish and deploy jobs run in separate domains.

```mermaid
flowchart TD
    subgraph TEST[Testing network - low trust]
        PR[Pull request / source] --> TR[Runner test]
        TR -->|Read only| MIRROR[Dependency mirror]
        TR -->|Upload candidate| ART[Artifact staging]
        TR -->|Telemetry| LOG[Central log collector]
    end
    subgraph CONTROL[CI control plane]
        ORCH[Orchestrator / scheduler]
    end
    subgraph MGMT[Management network - restricted]
        ADMIN[Admin bastion / management APIs]
        RUNNERCTL[Runner management]
    end
    subgraph RELEASE[Release network]
        VERIFY[Artifact verification]
        PUB[Publish runner]
        REG[Release registry]
    end
    subgraph PROD[Production network]
        DEPLOY[Dedicated deploy runner]
        TARGET[Production services]
    end
    ORCH <-->|Authenticated control channel| TR
    ORCH --> RUNNERCTL
    ART --> VERIFY --> PUB --> REG --> DEPLOY --> TARGET
    ADMIN --> RUNNERCTL
    LOG -.-> ORCH
```

In real deployments, artifact stores and log collectors may sit in dedicated zones or managed services. What matters is that test runners possess only essential paths; they have no route to management subnets or production resources. The orchestrator may coordinate runners via authenticated outbound connections or dedicated agent channels, but jobs must not be allowed to abuse management channels for arbitrary commands.

## 4. Building Ingress and Egress Policies

### Ingress to Runner Networks

Test runners generally need no inbound connections from the Internet or user networks. Prefer runners initiating outbound connections to the control plane over TLS with workload/agent authentication. If inbound administrative access is required, allow it solely from approved management networks or bastions, never open to broad ranges.

Required controls:

- No public IPs on test runners unless necessary.
- Default-deny inbound; open only needed administrative endpoints from specific management sources.
- Prevent test runners from connecting directly to management ports of hypervisors, cloud control planes, or other runner pools.
- Separate agent management channels from job channels; authenticate and authorize per protocol.
- Log denied connections and firewall/security group modifications.

### Egress from Test Runner Networks

Egress is critical because malicious code typically needs outbound connections to fetch payloads or exfiltrate data. Deny unapproved connections by default, then open explicit endpoints as required.

| Destination | Recommended Permissions for Test Runners | Notes |
|---|---|---|
| Source control | HTTPS read/clone to permitted repositories | Do not grant branch-write tokens; constrain repositories and events. |
| Dependency mirror | Read-only to managed mirrors | Prefer internal mirrors; do not open package managers to arbitrary Internet hosts. |
| Container registry | Pull images within permitted namespaces | Do not grant release push rights from test runners. |
| CI orchestrator | Required agent/control channel connections | TLS auth, short-lived agent tokens, restricted protocols. |
| Artifact staging | Upload candidates scoped by run/repository | Write only to temporary staging; never write official release stores. |
| Log/metrics collector | Emit telemetry to approved endpoints and protocols | Prevent jobs from editing or querying sensitive logs. |
| Secret manager | Default no access to production secrets | If test secrets are needed, read test paths only under a separate workload identity. |
| Management subnet | Denied | Administered via bastions/separate channels. |
| Production subnet/APIs | Denied | Reachable only from approved deploy runners. |
| Arbitrary Internet | Blocked or routed through policy proxy | Open only via reviewed, time-bounded requests. |

### Avoiding Overly Broad Allowlists

Permitting entire cloud IP ranges, the full Internet, or all outbound ports undermines segmentation. Use endpoint/domain allowlists via proxies or private endpoints wherever possible. For services with changing IPs, source lists officially and update through controlled workflows. Never automatically add new destinations to allowlists simply because a job failed to connect.

## 5. Separating Test Networks from the Management Plane

The management plane controls runners, VMs, clusters, networking, identities, and pipeline configurations. It is a high-trust asset. Test jobs should have no direct access to administrative APIs or control interfaces.

Measures:

- Place management APIs inside dedicated subnets/VPCs/VNets with no routes from test runners.
- Permit administration exclusively via bastions, VPNs, or admin workstations with strong authentication and auditing.
- Separate administrative identities from runner/job service accounts.
- Never supply admin tokens, long-lived registration tokens, or cloud admin credentials to jobs.
- Protect metadata services and credential-issuing endpoints; block access from test runners when unneeded.
- Separate runner management endpoints from job endpoints; jobs must not modify runner groups, registrations, or policies.
- Audit IPv4, IPv6, DNS, proxies, and secondary routes to prevent unintended paths.

Do not assume separate subnets suffice. Peering, transit gateways, VPNs, route propagation, NAT, and stateful firewalls can create paths absent from diagrams. Verify actual routes from runners to each management zone and execute negative connectivity tests.

## 6. Separating Test Networks from Production

Test runners must not reach production databases, cluster APIs, message brokers, secret endpoints, or management services. Test environments need dedicated data, credentials, and endpoints. If integration testing must mirror production, use staging/test environments with equivalent configuration without sharing privileges or sensitive data.

Principles:

- Establish no routes from test subnets to production subnets; never rely on jobs "not knowing addresses" for protection.
- Production security groups/firewalls accept connections solely from approved deploy/operations sources.
- Separate DNS zones and service discovery; test runners must not resolve or reach production internal names unless required.
- Never use production credentials in tests; provision separate identities and secrets for staging.
- Never use real production data without formal approval and data safeguards; prefer synthetic or anonymized data.
- Separate registry read/write permissions and package namespaces; tests cannot overwrite production artifacts.
- Never share caches, volumes, or file shares between test and production runners.
- Any temporary diagnostic connection requires a ticket, owner, source/destination, expiration, and automatic closure when complete.

### Controlled Production Deployment Flow

When pipelines deploy to production, never open production routes to test runners. Use a separate deploy job on runners/pools with dedicated network paths and identities. Deploy jobs consume artifacts by digest after security gates, provenance, and approvals pass. Target systems authenticate the deploy identity and restrict permissions to exact services.

## 7. Segmenting Across Infrastructure Layers

Systems typically need multiple simultaneous control layers:

| Layer | Mechanism | What to Verify |
|---|---|---|
| Cloud network | VPC/VNet, subnets, route tables, peering, NAT, security groups/NSGs | No routes or rules from test to management/production; egress constrained. |
| Firewall | Network firewalls, host firewalls, ACLs | Default deny; rules carry owner, purpose, source/destination, and expiration. |
| Kubernetes | Namespaces, NetworkPolicy, CNI policies, service accounts | Runner Pods reach only required endpoints; no `cluster-admin` or host network. |
| DNS | Private zones, resolver policies, filtering | Isolate internal domains; log queries; block DNS tunneling if policy requires. |
| Proxy | Egress proxy, authentication, destination allowlists | Runners cannot bypass proxy via alternate routes; logs omit secrets. |
| Identity | OIDC, IAM roles, service accounts, mTLS | Credentials issued strictly to authorized jobs/pools; networking never replaces authorization. |
| Target systems | Application firewalls, API authn/authz, admission policies | Accept only authorized identities and actions even over internal networks. |

### Kubernetes NetworkPolicy Example

The following YAML illustrates default-deny egress for a runner namespace, opening only DNS and specific services. Replace CIDRs, labels, ports, and endpoints per actual cluster; supported syntax depends on the CNI and network policies in use.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: runner-test-egress
  namespace: ci-test
spec:
  podSelector:
    matchLabels:
      role: test-runner
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              name: dns-system
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - ipBlock:
            cidr: 10.40.12.0/24
      ports:
        - protocol: TCP
          port: 443
```

The example illustrates allowlisting at the Kubernetes layer. It does not prove the endpoint within the CIDR is solely a dependency mirror, nor does it replace cloud firewalls, route tables, or target system policies. Verify that the CNI enforces `NetworkPolicy`, namespace labels are protected, and no `hostNetwork`/privileged Pods bypass boundaries.

## 8. DNS, Proxies, and External Service Connections

DNS can reveal destinations reached by runners, yet can also be abused for data exfiltration. Use managed resolvers, log query metadata, and restrict access to external DNS resolvers where architecture allows. For untrusted runners, consider blocking unapproved DNS-over-HTTPS or DNS-over-TLS endpoints to prevent egress policy bypass.

Egress proxies can enforce hostname allowlists, authenticate workloads, and log request metadata. However:

- Runners must lack direct Internet routes capable of bypassing the proxy.
- Proxies must not log `Authorization` headers, cookies, tokens, or sensitive request bodies.
- Use TLS inspection only when legally/policy authorized, approved, and without exposing signing secrets or credentials.
- Manage certificate trust and protect proxy private keys.
- Direct-IP connections, alternate DNS, and IPv6 must also be governed.

For necessary services with dynamic endpoints, use private endpoints, service tags, or provider-maintained allowlists where available. Periodically review list sources and scope changes.

## 9. Separating Network Permissions from Identity Permissions

Network segmentation limits where runners can connect; IAM and application authorization limit what actions an identity can perform. Both are required. A test runner may lack production routes yet carry a production token in its environment; that token could be replayed from another machine if stolen. Conversely, a runner with production routes but no credentials can still exploit weak endpoints or unauthenticated services.

Combined requirements:

- Test runners lack routes to production and receive no production credentials.
- Secret managers reject test workloads requesting production secrets.
- Production APIs verify workload identity, audience, subject, and role; never trust based solely on internal source IP.
- Deploy runners receive credentials only after gates and environment approvals succeed.
- Registries restrict read/write permissions per package; tests hold no release publishing permissions.
- Audits log both network and IAM decisions to trace access paths.

## 10. Testing Network Segmentation

Do not rely solely on firewall configs on paper. Test from the actual runner, namespace, subnet, and user context to verify policy enforcement.

| Test Case | Expected Result |
|---|---|
| Test runner reaches permitted dependency mirror | Succeeds via configured endpoint/proxy. |
| Test runner reaches source control read endpoint | Succeeds with required read permissions. |
| Test runner accesses management subnet | Denied at network layer. |
| Test runner accesses production database/API/cluster | Denied at network layer; target still requires independent auth. |
| Test runner accesses cloud metadata service | Blocked unless explicitly approved. |
| Test runner accesses release write registry | Denied by both network path and matching IAM policy. |
| Test runner connects to arbitrary Internet | Blocked or permitted only through proxy allowlist. |
| Deploy runner accesses exact production endpoint | Succeeds with valid identity and approvals. |
| Deploy runner accesses unrelated management API | Denied. |
| IPv6 or direct IP bypasses proxy | Blocked by corresponding policy. |
| DNS query to external resolver | Blocked or logged per DNS policy. |

Run both negative and positive tests. If every connection fails, networking may be over-locked and jobs cannot execute their tasks. If a production connection succeeds from a test runner, treat it as a segmentation defect requiring remediation before running untrusted code on that runner.

## 11. Monitoring and Auditing Network Flows

Network logs must correlate source runners, destinations, process/job context, and firewall/proxy decisions. Fields to collect:

- Runner ID, host identity, pool, subnet/VPC/VNet, and image digest.
- Repository, workflow, event, ref, commit SHA, run ID, and job ID.
- Source/destination IP, port, protocol, and hostname/SNI where legally observable.
- DNS queries, proxy request IDs, firewall allow/deny decisions, and byte counts.
- Process ID, executable path, and user if supported by host telemetry.
- Environment/trust tier, policy version, and owner of permitted endpoints.
- Start/end timestamps, correlation ID, and job status.

Do not store tokens, sensitive headers, or full payloads merely for egress monitoring. Ship logs to a centralized system outside runner write permissions. Alert when test runners connect to production/management, hit metadata services, open connections after job completion, or transfer anomalous data volumes to unapproved destinations.

## 12. Responding to Unauthorized Connections

When a test runner initiates connections to management or production, treat it as a security event until a legitimate cause is proven.

1. **Isolate the source:** stop dispatching new jobs, apply network quarantine, or remove the runner from the pool per response procedures.
2. **Identify context:** capture runner ID, run/job ID, repository, workflow, event, ref, commit, and timestamps.
3. **Preserve evidence:** gather firewall/flow, DNS, proxy, host process, agent logs, and policy snapshots; never rely solely on job console output.
4. **Assess potentially impacted data and permissions:** check secrets, tokens, metadata services, production APIs, and resources reachable by the source runner.
5. **Revoke credentials:** revoke at-risk tokens/leases; inspect registry/cloud audits and actions performed.
6. **Remediate network paths:** remove unnecessary routes/peering/rules; update network policies, proxies, and security groups through review.
7. **Rebuild runners:** if host compromise is suspected, destroy instances and rebuild from verified images.
8. **Verify:** rerun negative tests from test runners and positive tests from deploy runners; store evidence before reopening pools.

If production data or workloads may have been accessed, expand investigation to target systems and their environment response procedures. Closing network connections alone does not undo actions already taken.

## 13. Managing Connection Exceptions

An integration test job may require access to a specialized service. Exceptions must follow least-privilege principles:

- Specify repository, workflow, runner pool, source/destination, port, protocol, and justification.
- Use staging/test endpoints instead of production whenever possible.
- If read-only production is needed for a special test, require data assessment, dedicated credentials, an owner, and independent approval; prefer synthetic data or protected replicas.
- Limit duration, IP/endpoint scope, and applicable jobs.
- Audit requester, approver, policy version, and automatic expiration timestamp.
- Revalidate after architectural changes or once the need ends.

Never open a broad route for an entire runner pool to satisfy one job. Provision a dedicated runner pool or network policy for the exception, then revoke it when finished.

## 14. Implementation Checklist

- [ ] Mapped management, CI control plane, test runner, dependency, artifact, staging, production, and logging zones.
- [ ] Test runners have no routes or firewall permissions to management subnets and production resources.
- [ ] Runner ingress is denied by default; administration occurs solely via approved networks/bastions.
- [ ] Test runner egress reaches only required source control, mirrors, orchestrator, artifact staging, and log endpoints.
- [ ] Test runners cannot reach cloud metadata services or control planes without approved justification.
- [ ] DNS, proxies, IPv4, IPv6, and direct IP connections create no policy bypass paths.
- [ ] Test runners hold no production credentials; secret managers deny mismatched environment/workload requests.
- [ ] Production accepts connections only from approved deploy paths and still verifies identity at the application layer.
- [ ] Registries separate dependency read permissions, candidate artifact writes, and release publishing.
- [ ] NetworkPolicies/security groups/firewalls are tested from actual runner contexts.
- [ ] Network logs link runners, jobs, processes, destinations, and allow/deny decisions without exposing secrets/sensitive payloads.
- [ ] Alerts and isolation workflows exist when test runners hit management/production or non-baseline endpoints.
- [ ] Network exceptions include owner, purpose, scope, expiration, and auditing.

Separating test networks from management systems and production establishes a critical boundary between potentially untrusted code and operational assets. When routes, ingress, egress, DNS, proxies, and identities are constrained by role, test runners can perform their work without becoming default stepping stones into higher-privilege systems.
