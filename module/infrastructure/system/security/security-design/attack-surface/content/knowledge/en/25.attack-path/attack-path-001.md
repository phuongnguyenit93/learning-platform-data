# Entry point to asset

## Lesson Objectives

After this lesson, you will be able to trace the relationship from an entry point to the asset it can impact; build an inventory of external and internal entry points; identify assets, owners, data, permissions, and trust boundaries at each hop; model an attack path from an initial request or identity to a valuable asset; evaluate reachability and exploitation conditions; and prioritize remediation based on impact, reachability, and blast radius. You will also know how to maintain an entry point-to-asset map as the system evolves and test paths within an approved scope.

## 1. Entry points and assets in an attack path

An **entry point** is where an actor, request, data, or control flow can enter a system or trust domain. An entry point may be public on the Internet, open only on an internal network, exposed to a partner, or callable only by another workload.

An **asset** is anything an organization needs to protect or maintain. An asset can be data, an identity, a service, a workload, an API, a database, a storage bucket, a secret, a control plane, a pipeline, or a business capability.

An attack path describes the steps and conditions that allow an attacker to move from a starting point to an asset or security impact. The entry point-to-asset relationship helps answer:

- Where can an attacker start?
- Which entry point receives data or identity from that actor?
- Which gateways, services, queues, or trust boundaries does the request cross?
- Which components process or store the data?
- Which assets can be read, modified, deleted, or used as a pivot step?
- Which conditions prevent or enable that path?
- Who is responsible for controlling each component?

For example, a public upload API might accept a file, store it in object storage, emit an event to a queue, invoke an analysis worker, and write results to a database. The initial entry point is the upload API; the related assets include the original file, bucket, queue, worker identity, parser, and database. A parser vulnerability could allow moving from the input file to code execution in the worker, and then accessing secrets or data that the worker is permitted to read.

Not every connection is an exploitable attack path. The map must show conditions, permissions, trust boundaries, and evidence to distinguish real paths from hypotheses.

## 2. Why connect entry points to assets?

An entry point inventory alone shows where the system receives requests, but not which assets are affected. An asset inventory alone shows what needs protection, but not how an attacker could reach it.

When connecting both views, security and operations teams can:

- Find sensitive assets that have a reachability path from the Internet or a partner network.
- Detect an entry point with overly broad access to multiple assets.
- Identify assets that lack an owner or lack corresponding protective controls.
- Prioritize vulnerabilities by target asset and feasible path.
- Assess the impact of changes to routes, firewalls, IAM, deployments, or integrations.
- Find pivot points from a compromised service to databases, cloud control planes, or CI/CD.
- Determine where to place logging, segmentation, authentication, and authorization.
- Support incident response by tracing back potentially affected paths.

A public entry point may be low risk if it only serves isolated static content. An internal endpoint may be high risk if it is called by a workload with permission to read customer data and administrative secrets. Exposure is an important attribute, but not the only factor.

## 3. Distinguishing entry point, attack surface, attack vector, and attack path

| Concept | Meaning | Example |
|---|---|---|
| Entry point | Location where a request, identity, or data enters | API gateway, VPN, webhook, CI trigger |
| Attack surface | Set of points and components that can be targeted or impacted | Public API, admin console, cloud IAM, registry |
| Attack vector | Technique or method of exploitation | Injection, stolen token, SSRF, phishing |
| Attack path | Sequence of steps connecting a source to an asset/impact | Web input → worker → metadata service → cloud secret |
| Asset | Resource that needs protection | Customer DB, signing key, source repository |
| Trust boundary | Boundary where assumptions about actor/data/permissions change | Internet-to-gateway, tenant-to-platform, CI-to-production |

One vector can be used across multiple entry points; one entry point can lead to multiple attack paths; one attack path can have multiple alternative vectors. Keep these concepts distinct to avoid counting a single endpoint as multiple vulnerabilities or missing paths through intermediate components.

## 4. Defining scope and actors

Before mapping paths, define the system, environment, timeframe, and actors under consideration.

Actors may include:

- Anonymous Internet user.
- Authenticated user or tenant member.
- Tenant administrator or platform operator.
- Partner calling an API/webhook.
- Service identity or workload inside a cluster.
- Developer, build runner, or release automation.
- Operator with cloud, network, or database privileges.
- Attacker who has already compromised an endpoint or credential.
- Insider or misprovisioned identity.

Define a concrete attacker starting position. For example, "an attacker can send unauthenticated Internet requests" differs from "an attacker has compromised a pod in an application namespace" or "an attacker has contributor access in a repository." The starting position determines the initial entry points and permissions.

The scope should clearly state:

- Production, staging, development, or lab.
- Cloud account/subscription/project and region.
- Network/VPC/VNet, cluster, and namespace.
- Domain, API version, and partner integrations.
- Tenant/data classifications considered.
- Inventory time window and data sources.
- Components out of scope or lacking evidence.

Do not extend conclusions to untested environments. If an asset is only observed in staging, do not infer that production has the same configuration.

## 5. Entry point inventory

Entry points must be discovered from multiple sources because an endpoint may be exposed by a gateway, ingress, load balancer, service mesh, serverless trigger, or runtime configuration.

| Entry point group | Examples | Data/evidence to collect |
|---|---|---|
| Web/API | Domain, route, GraphQL, gRPC | Host, method, path, auth, audience, owner |
| Network | Public IP, port, VPN, peering | Listener, protocol, source range, firewall rule |
| Identity | SSO, OAuth callback, federation | Issuer, redirect URI, client, MFA, trust mapping |
| File/data | Upload, import, export, signed URL | Format, size, parser, storage destination |
| Integration | Webhook, partner API, SaaS connector | Producer identity, signature, scope, retry behavior |
| Messaging | Queue, topic, event subscription | Producer, consumer, schema, tenant context |
| Operations | Admin console, SSH, bastion, support tool | Access group, MFA, approval, audit |
| Development | Git, CI trigger, package registry | Actor, branch/ref, token scope, runner trust |
| Cloud control plane | Management API, metadata endpoint | Principal, role, network path, resource scope |
| Device/edge | IoT gateway, agent, management channel | Device identity, enrollment, update channel |

Each entry point needs a stable identifier and an owner. Do not store only the hostname; record the route, method, listener, account/project, environment, and destination service so it can be linked to the asset inventory.

### 5.1. Discovery sources

Combine:

- DNS zones, internal certificate transparency, and authorized domain inventories.
- Cloud asset inventory, load balancer, API gateway, and firewall configurations.
- Kubernetes ingress/service, service mesh, and workload manifests.
- API specifications, route registries, and application source code.
- Identity provider applications, OAuth clients, and SSO configurations.
- CI/CD pipelines, repository webhooks, and package registries.
- Queue/topic subscriptions, event schemas, and integration catalogs.
- Runtime flow logs, access logs, WAF logs, and service telemetry.
- CMDB, architecture diagrams, owner catalogs, and change records.

Network scanning sources are only part of the picture. They may miss routes requiring authentication, serverless endpoints, queue consumers, or paths that only appear during a specific workflow.

### 5.2. Checking currency

Record the timestamp, source, and confidence for every observation. Stale DNS records, ephemeral IPs, or historical logs can cause an inventory to mistake retired endpoints for running ones. Verify current status using authoritative configurations or approved checks.

## 6. Asset inventory and value to protect

An asset inventory should reflect both technical assets and information assets.

Asset groups:

- **Data:** customer records, PII, payment data, source code, audit logs, backups.
- **Identity:** user accounts, service accounts, workload identities, signing keys, sessions.
- **Application:** web services, APIs, workers, serverless functions, admin consoles.
- **Infrastructure:** VMs, containers, clusters, networks, load balancers, DNS.
- **Storage:** databases, object buckets, file shares, search indexes, caches.
- **Control plane:** cloud IAM, Kubernetes API, secret managers, deployment controllers.
- **Supply chain:** repositories, build runners, artifacts, registries, dependency mirrors.
- **Business capability:** payments, identity lifecycle, tenant provisioning, production deployment.

An asset record should include:

| Field | Purpose |
|---|---|
| Asset ID/name | Stable identifier |
| Asset type | Data, identity, service, infrastructure, or capability |
| Environment/location | Production, region, account, cluster, namespace |
| Owner/custodian | Responsible person or team |
| Business purpose | Function and primary dependencies |
| Data classification | Public, internal, confidential, restricted |
| Criticality | Impact upon loss of confidentiality, integrity, or availability |
| Identity/permissions | Principal, role, credential, and privileges |
| Network exposure | Public, private, partner, isolated |
| Dependencies | Services, queues, databases, APIs, and third parties |
| Security controls | Auth, segmentation, encryption, monitoring, backup |
| Lifecycle | Active, planned, deprecated, retired |
| Evidence/last verified | Source and verification timestamp |

Do not assign criticality solely based on system name. Consider the data, potential impact on business operations, regulatory obligations, and recoverability.

## 7. Identifying owners and responsibilities

A path is only actionable if you know who can verify configurations and remediate risks at each hop.

Distinguish:

- **Business owner:** responsible for purpose, data, and business impact.
- **Technical owner:** manages the service, configuration, and changes.
- **Data owner/steward:** classifies data and approves usage.
- **Platform owner:** manages gateways, clusters, cloud accounts, or shared services.
- **Security control owner:** operates a specific policy, detection, or control.
- **Third-party owner:** manages relationships and commitments with vendors/partners.

An asset may have multiple owner roles. Clearly record who is responsible for addressing findings, who approves exceptions, and who verifies remediation. An ownerless asset indicates a governance gap and can slow down response when an attack path is discovered.

## 8. Connecting entry points to assets

The basic relationship can be represented as a graph:

```mermaid
flowchart LR
    A[External actor] --> E[Entry point: public API]
    E --> G[Gateway / authentication]
    G --> S[Application service]
    S --> Q[Message queue]
    Q --> W[Worker identity]
    W --> D[(Customer database)]
    W --> K[Secret manager]
    D --> X[Customer data asset]
    K --> Y[Service credential asset]
```

The graph can use nodes for actors, entry points, components, identities, trust boundaries, and assets; edges represent requests, data flows, control flows, authentication, authorization, or privilege assumptions.

For each edge, record:

- Source and destination.
- Protocol or transmission mechanism.
- Direction and trigger.
- Principal/caller identity.
- Credential or trust relationship.
- Data type/classification.
- Required permissions.
- Security controls at the transition point.
- Evidence and confidence.

Do not connect two nodes simply because they appear in the same architecture diagram. Require configuration evidence, code, flow logs, or owner confirmation to prove the relationship.

## 9. Trust boundaries at each hop

A trust boundary appears when a request or data crosses between two domains with different security assumptions.

Examples:

- Internet client → public gateway.
- Gateway → private application service.
- Application namespace → data namespace.
- Tenant A context → shared platform service.
- SaaS vendor → internal integration.
- Developer-controlled repository → protected build pipeline.
- Build runner → artifact registry.
- Workload identity → cloud control plane.
- Production service → third-party API.

At each boundary, check:

- By what mechanism is the caller authenticated?
- How is identity propagated and verified?
- Does the request have resource/action-level authorization?
- Is data validated, normalized, and classified?
- Does the transport channel have appropriate integrity/confidentiality?
- Do network policies restrict source and destination?
- Are secrets scoped and time-bounded appropriately?
- Is logging sufficient for investigation without exposing credentials?
- Does failure fail closed or enter a controlled degraded mode?

A private network does not automatically create trust. An internal pod can be compromised; a partner service can be misconfigured; a runner can execute code from an untrusted pull request.

## 10. Reachability: is the asset actually reachable?

Reachability describes the ability of an actor to reach an asset through existing network, application, identity, and policy paths.

Reachability assessment should distinguish:

- **Network reachability:** do routes, DNS, ports, firewalls, and listeners allow the connection?
- **Application reachability:** does the request match a route and get processed?
- **Identity reachability:** can the actor obtain the required credential or identity?
- **Authorization reachability:** does the principal have the required permissions?
- **Data reachability:** can the operation read/write the asset, or only access metadata?
- **Execution reachability:** does input data reach a dangerous processing component such as a parser, template engine, or command runner?

A non-public database can still be reachable through an API service with broad permissions. A metadata endpoint may not be exposed to the Internet, but may be reachable from a workload vulnerable to SSRF. A secret manager may only be accessible using a workload identity; if an attacker compromises the pod and obtains that identity, a path may emerge.

Record each prerequisite condition separately. Do not mark something "unreachable" just because it lacks a public IP; likewise, do not mark it "reachable" just because two services share the same VPC.

## 11. From entry point to asset: building an attack path

An attack path typically consists of:

1. Starting position or actor.
2. Entry point receiving the request, credential, or data.
3. Vulnerability, misconfiguration, or trust assumption that can be abused.
4. Intermediate component processing the request or issuing an identity.
5. Transferred privilege/identity.
6. Target asset or security impact.

General example:

```text
Anonymous client
  -> Public image-import API
  -> File parser processes attacker-controlled archive
  -> Worker execution context is compromised
  -> Worker service identity can read shared secret
  -> Secret enables access to customer database
  -> Confidentiality impact across multiple tenants
```

This is an attack path hypothesis. You must verify parser exposure, execution capability, actual worker permissions, secret scope, and database policy. If one condition does not exist, the path must be corrected or marked infeasible.

### 11.1. Conditional attack paths

Some paths require multiple combined conditions, for example an attacker needing a valid partner account, permission to invoke a webhook, and control over the payload. Document each condition, its evidence source, and its achievability. Do not collapse assumptions into a single phrase like "the attacker can access it."

### 11.2. Alternative paths

An asset can have multiple entry paths: API, background worker, admin console, database integration, or cloud control plane. Record separate paths and identify shared controls. If multiple paths rely on the same broad service identity, that identity may be a concentration of risk.

## 12. Entry point categories and typical paths

### 12.1. Web and API

The path may be browser/mobile → CDN/WAF → API gateway → application route → service → database. Check routes, methods, authentication, object authorization, request validation, rate limits, and cache behavior.

Easily overlooked points include legacy API versions, debug routes, GraphQL resolvers, file uploads, WebSockets, health/admin endpoints, and direct backend access bypassing the gateway.

### 12.2. Network and remote access

The path may be Internet/VPN → bastion/remote access gateway → management network → host/cluster control plane. Check source ranges, MFA, device posture, just-in-time access, session recording, and post-connection permissions.

A firewall rule allowing connectivity only proves a network path; you still need to determine identities and permissions on the host or control plane.

### 12.3. Identity and federation

The path may be user → IdP login/callback → token issuance → API resource server → privileged operation. Check redirect URIs, issuers, audiences, signing keys, MFA, token lifetimes, group/role mappings, and revocation.

### 12.4. File and data import

The path may be upload endpoint → object storage → event → parser/worker → database/search. Check actual file types, decompression, archive traversal, parser versions, resource limits, malware scanning, worker identity, and quarantine.

### 12.5. Messaging and webhooks

The path may be partner webhook → signature validation → queue → consumer → business service. Check producer authentication, replay protection, schema, tenant context, idempotency, retries, and dead-letter handling.

### 12.6. CI/CD and software supply chain

The path may be pull request → workflow trigger → runner → secret/token → artifact → registry → deployment identity → production workload. Check branch/ref trust, approvals, runner isolation, token permissions, artifact provenance, and deploy gates.

### 12.7. Cloud control plane

The path may be compromised workload → workload identity → cloud API → secret/storage/IAM resource. Check role assignments, token audiences, metadata access, permission scopes, network boundaries, and auditing.

## 13. Identity and privilege along the attack path

An attack path is not just network connectivity. Identity and privilege often determine what an attacker can do after entering a component.

For each hop, record:

- Current principal and identity issuer.
- Credential type, scope, and lifetime.
- Is there impersonation, delegation, or token exchange?
- Which roles/permissions are used?
- Is there permission to read secrets, databases, artifacts, or cloud APIs?
- Are permissions tenant/resource-scoped or wildcarded?
- How is the identity rotated/revoked?
- Are auditing and detection in place for sensitive actions?

A service may not be public, yet have permission to read multiple buckets and call IAM APIs. If an attacker compromises that service, the workload's privileges can extend the attack path to other assets. Therefore, consider the privileges of intermediate components, not just those of the initial actor.

## 14. Data flow and asset sensitivity

As a request moves through the system, data may be copied, transformed, temporarily stored, or logged. Connecting entry points to assets requires tracking the data flow as well.

Record:

- Input data and origin.
- Validation, parsing, transformation, and enrichment.
- Data classification and tenant ownership.
- Temporary storage, caches, queues, and backups.
- Data exports, replication, and third-party transfers.
- Encryption in transit/at rest and key ownership.
- Retention/deletion policies.
- Logging/redaction and telemetry sinks.

An endpoint returning low-sensitivity data might trigger an export job containing restricted data. The target asset must be evaluated by its final content and actual permissions, not just the initial response.

## 15. Distinguishing technical paths and business paths

A technical path describes requests, protocols, processes, identities, and storage. A business path describes functions and impacts such as payments, provisioning, refunds, exports, or configuration changes.

Both views must be linked:

- The `POST /refund` API is a technical entry point.
- The refund workflow is a business capability.
- The payment ledger and customer balance are assets.
- The payment service identity and approval workflow are trust/authorization controls.

An attack path might not read data, yet still alter business state. Thus, assets are not only databases; business capabilities and transaction integrity must also be protected.

## 16. Attack graphs and data representation

An attack graph helps describe nodes, edges, and conditions for moving from a starting point to an asset. You can use simple diagrams, a graph database, or an attack-path management tool.

A node may have the following attributes:

- ID, node type, and name.
- Environment/account/region.
- Owner and criticality.
- Exposure and trust zone.
- Identity/privileges.
- Related vulnerabilities/misconfigurations.
- Evidence, timestamp, and confidence.

An edge may have:

- Source/destination nodes.
- Relationship: connects-to, invokes, authenticates-to, assumes-role, reads, writes, publishes-to, or deploys-to.
- Protocol/trigger.
- Principal and permissions.
- Data classification.
- Guard/control at the boundary.
- Evidence and exploitation conditions.

Do not let the diagram turn into a list of every connection. Focus on relationships affecting reachability, privilege, data flow, and asset impact.

## 17. Evaluating exposure and attack path priority

Do not prioritize solely by entry point count or the CVSS score of a single component. Examine the entire path.

Prioritization factors:

- Entry point exposure: public, partner, internal, privileged.
- Ease of reachability and conditions required for exploitation.
- Authentication/authorization strength.
- Number of trust boundaries crossed.
- Privileges of intermediate components.
- Asset criticality and data classification.
- Confidentiality, integrity, and availability impact.
- Blast radius: number of tenants, services, accounts, or workloads.
- Exploit maturity and signs of active exploitation.
- Detection and recovery capabilities.
- Owner and time needed for remediation.

An entry point with many CVEs but no path to critical assets may rank lower than a short path from a public API to an administrative secret. Conversely, a multi-step path relying on unproven assumptions should not be ranked like a confirmed exploit.

### 17.1. Explainable scoring

An internal scale can be used for exposure, exploitability, privilege, asset criticality, and blast radius. Document weights and rationale clearly. Do not present the aggregate score as objective truth; it is a sorting tool for reviewers to understand and adjust.

### 17.2. Confidence

Assign a confidence level to each edge/path:

- **Confirmed:** proven by config, code, flow, or authorized testing.
- **Strongly supported:** supported by multiple independent sources, though full runtime verification is incomplete.
- **Hypothesis:** technically plausible, but assumptions remain.
- **Disproved:** evidence of a control or architecture makes the path infeasible in the current scope.

Confidence does not replace severity. A path with very high impact but low confidence should be verified quickly; a confirmed path with low impact still needs management according to policy.

## 18. Common attack path patterns

| Starting point | Intermediate path | Possible asset/impact |
|---|---|---|
| Public upload API | Parser → worker identity | Files, secrets, database |
| Public web route | App vulnerability → service role | Customer data, internal API |
| Stolen user session | Admin route → privilege escalation | IAM, tenant configuration |
| Compromised pod | Workload identity → cloud API | Secret store, object storage |
| Malicious pull request | CI workflow → runner token | Source repository, artifact registry |
| Partner webhook | Queue → privileged consumer | Business records, payment workflow |
| VPN account | Bastion → management network | Hosts, cluster control plane |
| DNS/domain control | Traffic redirection → credential capture | User sessions, service integrations |
| Exposed search endpoint | Query/aggregation → index | Customer metadata and records |
| Misconfigured backup share | Storage access → restore credentials | Backup data and recovery systems |

These patterns are discovery prompts, not claims that a specific system is vulnerable. Verify each component and permission.

## 19. Controls to sever attack paths

Risk can be reduced by removing entry points, reducing privileges, adding boundary enforcement, or lowering the value of reachable assets.

### 19.1. Reducing exposure

- Close listeners, routes, or integrations that are no longer needed.
- Restrict source networks and protocols.
- Separate the management plane from the public application plane.
- Place APIs behind an appropriate gateway/WAF.
- Remove debug/admin endpoints from the production public surface.

### 19.2. Authentication and authorization

- Authenticate callers at each appropriate service boundary.
- Use workload identities and short-lived credentials.
- Apply least privilege to service accounts.
- Enforce authorization per object, action, and tenant.
- Restrict token audience, scope, and delegation.

### 19.3. Segmentation and egress control

- Restrict east-west traffic according to service dependencies.
- Block workloads from accessing unnecessary metadata/control plane endpoints.
- Apply egress allowlists for third-party integrations.
- Separate build runners, production workloads, and management networks.
- Reduce pivot paths between namespaces/accounts.

### 19.4. Data and secret protection

- Classify data and restrict exports.
- Encrypt data and manage keys separately.
- Do not store secrets in images, logs, or unprotected artifacts.
- Isolate buckets/indexes/caches by tenant or access scope.
- Restrict backup access and verify restore paths.

### 19.5. Detection and recovery

- Log audits for identity, permission, and data access.
- Monitor anomalous flows and privilege escalation.
- Alert on new public exposure and ownerless assets.
- Maintain revoke, isolate, rotate, and restore runbooks.
- Retest the attack path after remediation.

A control only counts as severing a path when it is enforced on the right edge and backed by evidence. For example, adding a WAF rule does not sever a direct backend call path if the backend remains public.

## 20. Attack paths in cloud and containers

Cloud and container environments have many control planes, identities, and dynamic endpoints. A path may start in an application and pivot through a workload identity.

Check:

- Public load balancers, ingresses, API gateways, and serverless triggers.
- Security groups, firewalls, route tables, and private endpoints.
- Instance metadata services and workload identity federation.
- Kubernetes API, service accounts, RBAC, admission controllers, and node access.
- Secret managers, KMS, object storage, and database IAM.
- CI/CD deployment identities and artifact registries.
- Cross-account role assumptions and trust policies.
- Control-plane audit logs and network flow logs.

Do not simply write "pod has cloud access." Record the service account, federated subject, role, audience, specific permissions, and resource scope. Determine under what conditions an attacker can control the pod, call the metadata endpoint, or obtain the token.

## 21. Attack paths through CI/CD and supply chain

A pipeline can be an entry point into production even without a public runtime API. A pull request or package release can trigger a workflow and produce a trusted artifact.

Sample path:

```text
Untrusted contribution
  -> CI workflow trigger
  -> Runner executes build steps
  -> Token or secret becomes accessible
  -> Artifact is produced and published
  -> Deployment pipeline trusts the artifact
  -> Production workload receives the change
```

Check:

- Who can trigger workflows and from which branches/refs?
- Do workflows run untrusted code with secrets or write tokens?
- Do runners have appropriate ephemerality/isolation?
- Are actions/dependencies pinned and verified?
- Do artifacts have provenance, signatures, and digests?
- Does promotion/deployment have approvals and environment protections?
- Do build identities have permissions beyond the needed repository/environment?

## 22. Attack paths through third parties and partners

Partner APIs, webhooks, and SaaS connectors open a trust relationship outside the organization.

Record:

- Partner identity and internal owner.
- Credentials, certificates, webhook signing keys, and rotation.
- IP/network dependencies, if any.
- Permitted data scope and operations.
- Request validation, replay/idempotency, and rate limits.
- Queue/worker consumers and downstream assets.
- Data residency, retention, and deletion obligations.
- Incident notification and revocation processes.

Do not treat an IP allowlist as complete authentication; partner networks can change or be compromised. Verify signatures, identities, and permissions for each operation.

## 23. Asset dependencies and blast radius

An asset may be shared by many entry points and services. For example, a secret manager, identity provider, DNS, package registry, or central database can sit on many attack paths.

Evaluate blast radius by:

- Number of services/workloads depending on the asset.
- Number of tenants/customers with data in the asset.
- Number of credentials or keys accessible from the asset.
- Number of accounts/regions/environments with trust relationships.
- Level of privilege the asset can grant or represent.
- Potential for propagation from one component to others.

Shared services can be concentrations of risk. Prioritize segmentation, scoped identities, per-tenant controls, rate limits, and recovery plans for assets with high dependency fan-out.

## 24. Evidence and data quality

Attack paths require traceable evidence. Each relationship should point to a source, timestamp, and verifier.

Examples of evidence:

- Gateway route config proving hostname/method/path.
- IAM policy proving a principal has a permission.
- Firewall/security group proving a network path.
- Service manifest proving workload identity and dependencies.
- Database query/config proving tenant/data scope.
- Flow logs proving observed connections over a time window.
- Access logs proving requests occurred.
- Test reports proving a condition was checked in scope.
- Owner confirmation explaining a business dependency.

Distinguish permissive configuration from observed connectivity. Seeing no traffic in logs does not prove a path does not exist; traffic may not have occurred yet, or logging may lack coverage. Similarly, an open firewall configuration does not prove an application listener exists or that requests are authorized.

Record evidence IDs or reference paths in an appropriate management system; do not copy secrets, tokens, or customer data into diagrams.

## 25. Process for building an entry point-to-asset map

1. **Lock scope:** define environment, accounts, networks, applications, tenants, and actors.
2. **Collect entry points:** gather routes, listeners, identity entries, integrations, queue triggers, and CI triggers from authoritative sources.
3. **Collect assets:** inventory data, identities, services, infrastructure, control planes, and supply chain.
4. **Confirm owners:** assign business/technical/data owners to each asset and entry point.
5. **Identify trust boundaries:** mark everywhere identity, network zone, or data classification changes.
6. **Map dependencies:** use configs, code, API contracts, flow logs, and owner confirmations to create edges.
7. **Attach identity and permissions:** record principals, credentials, roles, scopes, and privileges on each edge.
8. **Trace data flows:** identify input data, transformations, storage, exports, and retention.
9. **Construct attack paths:** select a starting position and trace to assets/impacts under explicit conditions.
10. **Assess reachability:** verify network, application, identity, authorization, and data reachability.
11. **Assess confidence:** classify as confirmed, supported, hypothesis, or disproved.
12. **Prioritize:** consider exposure, exploitability, asset criticality, privileges, and blast radius.
13. **Select controls:** sever edges, reduce privileges, close entry points, or improve detection.
14. **Assign remediation owners:** set due dates and completion evidence.
15. **Retest and update:** verify the path is severed or risk is reduced; update the graph/inventory.

## 26. Controlled attack path testing

Testing requires approved scope, starting position, assets, identities, and allowed side effects. Do not arbitrarily pivot into production, extract real secrets, or access out-of-scope tenant data.

Reference workflow:

1. Confirm the entry point, target asset, environment, owner, and testing window.
2. Use a test identity or sandbox matching the starting position.
3. Verify network/application reachability using approved methods.
4. Check authentication and authorization at each boundary.
5. Use synthetic resources/data to verify object/tenant isolation.
6. Check intermediate service permissions via policy review or test identities.
7. Test queues, workers, storage, and downstream calls with test events.
8. Do not retrieve real secrets; use canary secrets or markers without real privileges.
9. Record logs, traces, and evidence IDs.
10. Verify that controls severing the path operate on the right edge.
11. Evaluate false positives/false negatives in detection.
12. Clean up test artifacts, revoke test credentials, and confirm environment state.

If a path could lead to severe impact, verify each condition via config review or isolated tests rather than executing the full exploit chain in production.

## 27. Recording findings and remediation plans

An attack path finding should include:

- Path ID and recognizable name.
- Starting actor/position.
- Entry point and exposure.
- Ordered nodes/edges.
- Target asset and classification/criticality.
- Identity/permissions at each hop.
- Vulnerability, misconfiguration, or trust assumption.
- Exploitation conditions and confidence.
- CIA impact and blast radius.
- Evidence source/timestamp.
- Existing controls and gaps.
- Owner, remediation action, and due date.
- Retest result and path status.

| Gap | Impact | Remediation direction |
|---|---|---|
| Ownerless entry point | No one accountable for remediation | Assign owner and lifecycle |
| Public route goes directly to backend | Bypasses gateway controls | Private backend path and service-level auth |
| Service identity has wildcard permissions | Pivot to multiple assets | Least privilege and scoped roles |
| Queue worker trusts tenant from payload | Cross-tenant side effects | Producer validation and ownership checks |
| Build runner has production secrets | PR compromise leads to production | Runner isolation and short-lived identities |
| Shared cache/storage lacks tenant scope | Cross-tenant data leakage | Tenant-aware keys/policies |
| Missing evidence for dependencies | Incorrect reachability assessment | Collect configs/flows and owner confirmation |
| Critical asset lacks monitoring | Delayed detection | Auditing, alerting, and response runbooks |

Remediation can sever a path at multiple points. Prioritize durable controls that reduce blast radius; do not patch only a single node if other entry points still lead to the same asset.

## 28. Tracking changes and attack-path drift

An entry point-to-asset map quickly becomes outdated if not updated alongside system changes.

Monitor:

- New domains, DNS records, certificates, public IPs, and listeners.
- Changes to API routes, methods, versions, and gateway backends.
- Firewalls, route tables, peering, VPNs, and ingress policies.
- IAM roles, trust policies, service accounts, and token audiences.
- Databases, buckets, caches, search indexes, and data classifications.
- Queues/topics, producers, consumers, and event schemas.
- CI triggers, runners, secret scopes, artifacts, and deployment identities.
- Third-party integrations, webhooks, and partner permissions.
- Asset owners, lifecycles, tenant mappings, and business criticality.
- Vulnerabilities/advisories and exploit status affecting path nodes.
- Controls modified, disabled, or expired.

Change events can be generated automatically when new public routes, new IAM wildcards, or ownerless assets are detected. However, review them to eliminate false positives and link changes to deployment/change tickets.

Set review cadences based on criticality and rate of change. Public-facing services, cloud control planes, and CI/CD should be updated more frequently than less volatile assets.

## 29. Management metrics

Useful metrics include:

- Percentage of entry points with an owner, access class, and last-verified date.
- Percentage of critical assets with an owner and classification.
- Number of confirmed attack paths to critical assets.
- Number of paths starting from the Internet or partners.
- Number of paths relying on overly broad service identities.
- Number of critical assets lacking monitoring or a recovery owner.
- Time from exposure change to inventory update.
- Time from path discovery to remediation and retest.
- Percentage of edges with documented evidence and confidence.
- Number of paths severed by verified remediation.
- Number of active exceptions and expiration dates.

Do not game metrics by deleting paths from the graph or downgrading criticality. Metrics must reflect real state and preserve change history.

## 30. Common misconceptions

- **"Entry points are only public ports."** Webhooks, queues, identity federation, CI triggers, and admin tools are also entry points.
- **"Assets are only servers/databases."** Identities, secrets, data, pipelines, and business capabilities are also assets.
- **"No public IP means unreachable."** Paths may exist through APIs, workers, VPNs, or workload identities.
- **"Connectivity means permission."** Network reachability does not prove authorization.
- **"No observed traffic means no path."** Logging may be incomplete or the workflow may not have run yet.
- **"One vulnerability equals one attack path."** A path requires a starting position, steps, and conditions to reach an asset.
- **"Architecture diagrams are runtime evidence."** Verify against configs, code, telemetry, and owners.
- **"WAF blocks every entry path."** Direct backend access or queue/worker paths can bypass the WAF.
- **"Internal services are trustworthy."** Internal workloads can be compromised or abuse excessive permissions.
- **"Highest CVSS score is always top priority."** Target asset, exposure, privilege, and blast radius determine context.
- **"One scan is enough for inventory."** Endpoints and dependencies change continuously.
- **"Patching the first node eliminates the path."** Alternative paths to the same asset may still exist.

## 31. Entry point-to-asset review checklist

- [ ] Are scope, environment, actors, and starting positions clearly defined?
- [ ] Are web/API, network, identity, file, messaging, operations, CI/CD, and cloud entry points inventoried?
- [ ] Do entry points have IDs, owners, exposure, routes/listeners, and last-verified evidence?
- [ ] Does the asset inventory cover data, identity, services, infrastructure, control planes, and supply chain?
- [ ] Do assets have owners, classifications, criticality, lifecycles, and dependencies?
- [ ] Are external IDs, principals, credentials, and permissions recorded at each hop?
- [ ] Are trust boundaries and controls at each boundary marked?
- [ ] Are network, application, identity, authorization, and data reachability distinguished?
- [ ] Do attack paths have clear starting points, edges, conditions, and target assets?
- [ ] Do edges have evidence, timestamps, and confidence?
- [ ] Have alternative paths and shared dependencies been reviewed?
- [ ] Can target assets be read, modified, deleted, or used as pivots under actual permissions?
- [ ] Does prioritization consider exposure, exploitability, asset criticality, and blast radius?
- [ ] Do remediation controls sever the right edge without leaving backend/alternate bypass paths?
- [ ] Does testing use synthetic identities/data within an approved scope?
- [ ] Are detection, auditing, incident response, and recovery tied to assets?
- [ ] Does change monitoring update route, IAM, network, data, and owner drift?
- [ ] Do findings have owners, due dates, evidence, and retest results?

## Conclusion

Connecting entry points to assets turns fragmented inventories into a map of paths an attacker could use. The map is valuable when it clearly identifies the initial actor, entry point, trust boundaries, identities, permissions, data flows, intermediate components, and target assets, while attaching evidence and confidence to each relationship. By prioritizing based on reachability, asset criticality, and blast radius, organizations can select controls that sever the right attack paths, reduce intermediate component privileges, and keep the map aligned with real changes.
