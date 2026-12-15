# Lateral movement path: identifying and reducing lateral movement paths in a system

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain lateral movement and distinguish it from initial access, privilege escalation, and data exfiltration.
- Model movement paths across hosts, accounts, services, tenants, networks, and cloud environments.
- Identify trust relationships, shared credentials, and remote access permissions that can act as connectors in an attack path.
- Analyze paths from a compromised asset to more critical assets using evidence of identities, permissions, and connectivity.
- Prioritize segmentation, identity management, least privilege, credential protection, and monitoring to sever lateral movement paths.
- Verify control effectiveness through scoped simulation and telemetry data.

## 2. What is lateral movement?

**Lateral movement** is activity in which an actor who already holds a foothold in an environment uses existing permissions, identities, connections, or trust relationships to reach additional systems, accounts, services, or network zones. The goal may be to locate data, gain broader control, reach critical systems, or establish persistence.

Lateral movement typically occurs after an attacker gains initial access, though it does not necessarily follow a linear chain. One compromised account can branch out to many different systems. A compromised application server can be the starting point for reaching databases, administrative systems, secret stores, or deployment platforms.

In secure design, lateral movement should be viewed as a **path through trust relationships**. This path can traverse networks, identities, permissions, administrative protocols, APIs, cloud federation mechanisms, or operational tooling. A path only exists when the necessary conditions converge, for example:

- An account or workload can authenticate to the target system.
- That identity has permission to perform a useful action at the destination.
- A network connection or API route allows requests to reach the destination.
- The target system trusts the presented identity, device, certificate, or token.
- No additional control blocks the action or detects it early enough.

Therefore, examining firewalls or account lists in isolation will not reveal the full movement path.

### 2.1. Distinguishing related phases

| Concept | Meaning | Security question |
|---|---|---|
| Initial access | Gaining first entry into the environment | Which entry point was exploited or misused? |
| Lateral movement | Using an existing position or permission to reach other assets | Which assets can be reached from this asset? |
| Privilege escalation | Obtaining higher privileges within the same system or scope | How can the identity elevate privileges? |
| Persistence | Maintaining access over time or across restarts | Which access can persist long-term? |
| Collection and exfiltration | Gathering and transferring data elsewhere | Which data can be read, staged, or sent out? |

Activities can overlap. For example, a service account with administrative rights across multiple servers can enable lateral movement while also creating privilege escalation opportunities. Distinguishing these concepts helps security teams select the right controls at each point.

### 2.2. Lateral movement paths and attack paths

A **lateral movement path** is a sequence of steps or relationships enabling movement from a starting point to a target asset via existing permissions and connections. A simple model can be represented as:

**Compromised asset → Usable identity → Intermediate system → Critical asset**

Each arrow must be backed by concrete evidence. For example, an application server may use a workload identity to read a secret from a secret manager; that secret allows calling the management API of a deployment platform; the deployment platform has permission to update workloads in production. This chain shows that a seemingly low-criticality server can become a path to a critical environment.

An edge in the graph can represent:

- Allowed network connectivity between two zones.
- Login or administrative permission from an identity to a server.
- Permission to call an API, read a secret, or assume a role.
- Trust relationships between domains, tenants, accounts, or organizations.
- Ability to deploy software or change configuration from an intermediate system.

## 3. Why does lateral movement increase incident impact?

A system may protect its entry points well yet still carry major risk if a compromised account or server can reach too many assets. In that case, a localized incident can spread across multiple domains.

Common causes include:

1. **Shared accounts:** an administrative or service account used across multiple hosts increases the number of reachable targets if credentials are exposed.
2. **Overly broad permissions:** service accounts, workload identities, or admin groups with permissions exceeding actual duties.
3. **Flat networks:** many systems can connect directly to each other without business need.
4. **Credentials residing on hosts:** passwords, SSH keys, tokens, or secrets stored in config files, environment variables, caches, or process memory.
5. **Unreviewed trust relationships:** domain trusts, federation, role assumptions, peering, or partner connections kept active long after their original purpose ended.
6. **Broad-scope management tools:** remote management systems, CI/CD, hypervisors, backups, or endpoint management platforms capable of controlling many assets.
7. **Lack of cross-domain visibility:** identity, network, endpoint, and cloud logs live in separate places, making it hard to link events into an attack path.

Impact is not just the number of affected hosts. Lateral movement can grant access to identity systems, key stores, backup servers, build systems, or control planes. These assets typically hold authority over many other components.

## 4. Relationships that commonly create lateral movement paths

### 4.1. Identities and credentials

Identity is one of the most important bridges between assets. Inventory:

- User accounts with remote login rights to servers or other devices.
- Local administrator accounts, domain accounts, and privileged groups.
- Service accounts running applications, background tasks, or integration services.
- Workload identities, managed identities, service principals, and assumable roles.
- SSH keys, machine certificates, API tokens, refresh tokens, and credentials in secret managers.
- Emergency accounts, vendor support accounts, and identities used in CI/CD.

For each identity, determine owner, purpose, asset scope, effective permissions, provisioning method, lifetime, rotation method, and revocation process. Accounts with no clear owner or unclear usage history should be prioritized for review.

An easily overlooked aspect is **transitive privilege**. An identity might not directly administer a target server yet have permission to read a secret, call a management service, or assume another role. When mapping attack paths, follow these indirect permissions.

### 4.2. Remote management protocols and services

Legitimate administrative protocols can become movement paths if usage scope is too broad or identities are unconstrained:

| Technology or service | Relationships to inspect |
|---|---|
| RDP | Who can log in remotely, from which network zones, and to which servers? |
| SSH | Which keys are trusted, which accounts can log in, and what are post-login permissions? |
| SMB | Which machines can access shares, remote administration, or configuration data? |
| WinRM / PowerShell Remoting | Which identities may execute remote operations and on which host groups? |
| WMI / endpoint management tools | Who has permission to query or execute remote administrative actions? |
| VPN and remote access gateways | Which zones can users or devices reach after connecting? |
| Kubernetes API | Which permissions do service accounts or users have over namespaces, clusters, or workloads? |
| Cloud management API | Which principals can read secrets, modify roles, deploy, or control resources? |

Do not conclude that an open port automatically equals a feasible attack path. Also verify accepted identities, effective permissions, device conditions, access policies, and observability.

### 4.3. Networks, segmentation, and cross-zone connectivity

Movement paths can form via:

- Flat internal networks or subnets with overly broad connectivity permissions.
- Connections between production, staging, development, and test environments.
- Site-to-site VPNs, network peering, transit gateways, or partner links.
- Bastion hosts, jump servers, admin proxies, and support systems.
- Connections from workloads to databases, message brokers, storage, or control planes.
- Management paths from user devices to servers and cloud platforms.

Network maps should show source, destination, protocol, port, connection direction, owner, and business justification. Broad allow rules such as permitting an entire subnet to reach all services create many unnecessary edges in the attack graph.

### 4.4. Trust relationships across platforms and organizations

In modern environments, movement paths can cross beyond a single network or data center:

- Domain trusts and federation across identity realms.
- Cross-account or cross-project role assumption in the cloud.
- Cross-tenant resource sharing permissions.
- Administrative permissions from SaaS platforms or support tools.
- Connections among CI/CD systems, registries, artifact stores, and production.
- Vendor or external operations team privileges.
- Access to backups, recovery systems, and endpoint management platforms.

Each relationship needs owners on both sides, purpose, allowed data or actions, authentication conditions, lifetime, and a revocation mechanism. If a trust relationship has no owner or is no longer needed, evaluate removing it.

## 5. Building a lateral movement path map

The goal of the map is to answer: if a starting point is controlled, which assets can be reached next and which conditions make the path feasible?

### 5.1. Choosing scope and starting points

Select a clearly bounded scope, such as:

- A web application and its dependent services.
- A group of servers in a network zone.
- A cloud tenant or a group of accounts.
- A Kubernetes cluster and services authorized to access it.
- An identity system and its dependent platforms.

A starting point can be a user endpoint, workstation, application server, service account, or cloud workload. Explicitly state assumptions about initial privilege level. Do not lump all scenarios into an assumption that the attacker already holds environment-wide admin privileges.

### 5.2. Cataloging nodes and edges

In the graph:

- **Nodes** are assets, identities, permission groups, services, tenants, or network zones.
- **Edges** are connectivity, authentication, authorization, trust, or deployment relationships.
- **Edge attributes** describe protocol, permissions, conditions, evidence source, and confidence level.
- **Target assets** are systems or data needing protection, such as an identity provider, sensitive database, backup system, or control plane.

Each edge should answer four questions:

1. Which identity or component initiates the action?
2. Which action or permission is accepted at the destination?
3. Which conditions allow the action to occur, such as network, MFA, device, or policy?
4. What evidence proves this relationship currently exists?

### 5.3. Simple graph example

A compromised application server can use its workload identity to read a secret. The secret enables calling a deployment API. The deployment API has permission to update a workload in a critical environment.

```mermaid
flowchart LR
    A[Application server] -->|Workload identity| S[Secret manager]
    S -->|Deployment credential| C[CI/CD control plane]
    C -->|Deploy permission| P[Production workload]
    P -->|Data access role| D[(Sensitive database)]
    A -.->|Network path| N[Egress / internal gateway]
    N -.-> S
    subgraph Lower[Workload zone]
      A
    end
    subgraph Control[Management zone]
      S
      C
    end
    subgraph Critical[Critical production zone]
      P
      D
    end
```

This diagram illustrates relationships to verify, not a claim that every system shares this path. During real investigation, verify each principal's permissions, secret scope, API policies, deployment capability, and data access permissions at the final step.

### 5.4. Path documentation template

| Field | Example content |
|---|---|
| Path ID | PATH-APP-TO-PROD-01 |
| Starting point | Application server in the workload zone |
| Intermediate identity | Application workload identity |
| First relationship | Reads a specific secret in the secret manager |
| Second relationship | Secret is used by a pipeline principal |
| Critical target | Production workload and database |
| Required conditions | Network allowed, secret read permission, deploy permission, and data permission |
| Evidence | IAM policy, secret ACL, audit log, deployment permissions, and network flows |
| Existing controls | Workload identity, MFA for admin operations, egress policy |
| Gaps | Credential can be used outside the pipeline; overly broad deployment permissions |
| Priority actions | Restrict secret, separate identities, scope deployment permissions, and monitor usage |

Mark each relationship as **verified**, **inferred needing validation**, or **no longer active**. Separating factual evidence from hypotheses avoids creating graphs that look precise while containing nonexistent edges.

### 5.5. Identifying critical paths

Not every path carries the same risk. Prioritize paths that:

- Start from assets with high compromise likelihood or weak protections.
- Traverse identities with broad permissions or shared credentials.
- Require few steps to reach critical assets.
- Pass through management systems, identity providers, CI/CD, backups, or secret stores.
- Cross production, tenant, or organizational boundaries.
- Lack MFA, device verification, approvals, or adequate monitoring.
- Branch out to many other assets from an intermediate node.

Paths can be ranked by target impact, starting-point exploitability, number of conditions to bypass, evidence confidence, and effectiveness of existing controls. Short hop count is a useful signal, though it should not be the sole criterion.

## 6. Reducing lateral movement capability

Effective controls should reduce unnecessary relationships and limit the fallout if an identity or workload is compromised.

### 6.1. Need-based network segmentation

- Segment zones by function and sensitivity: users, applications, data, management, backups, and development environments.
- Apply a default-deny policy for unnecessary connections, then open only flows with a defined purpose and owner.
- Restrict administrative paths through monitored bastions or access gateways.
- Separate administrative traffic from application and user traffic.
- Control connectivity between production and non-production; do not leave default admin routes from test environments to production.
- Restrict access to metadata services, control planes, and management interfaces.
- Review IPv4, IPv6, VPNs, peering, route tables, security groups, firewalls, and network policies.

Segmentation should be based on identity and intent whenever possible. Dividing subnets while still allowing all hosts across subnets to communicate freely does not significantly reduce movement paths.

### 6.2. Least privilege and identity separation

- Use separate accounts for administration, routine operations, and application tasks.
- Create dedicated service accounts or workload identities per application or function.
- Avoid reusing one credential across multiple hosts or multiple environments.
- Grant permissions strictly for required resources and actions; enforce time bounds when appropriate.
- Use just-in-time privileges and approvals for sensitive operations.
- Protect administrative accounts with phishing-resistant MFA, managed devices, and conditional access policies.
- Review inherited permissions, nested groups, role assumptions, and cross-account permissions.
- Disable or revoke unused accounts; maintain owners and periodic review workflows.

Do not inspect only directly assigned roles. Account for permissions inherited from groups, policies, role assumptions, token scopes, secret access, and the ability to modify intermediate service configurations.

### 6.3. Protecting credentials

- Never store passwords, private keys, long-lived tokens, or secrets in source code, images, logs, or unprotected config files.
- Use a secret manager or dynamic credential issuance where supported by the platform.
- Limit token scope and lifetime; prefer short-lived credentials and specific audiences.
- Rotate keys, certificates, and secrets per policy; revoke immediately upon signs of exposure.
- Protect memory, caches, filesystems, and pipelines against retaining credentials beyond need.
- Separate secret read permissions from deployment and infrastructure administration permissions.
- Monitor anomalous secret reads, access from unexpected workloads, or use outside registered purposes.

An exposed credential does not automatically mean every system is accessible. Blast radius depends on audience, scope, lifetime, network conditions, accepted identities, and permissions at the destination. That is why every edge attribute must be documented.

### 6.4. Protecting administrative systems and intermediate platforms

Systems such as identity providers, jump servers, CI/CD, registries, backups, hypervisors, endpoint management, and secret managers can control numerous assets. You should:

- Place them in a dedicated management zone and restrict source access.
- Use dedicated administrative identities, MFA, and approvals for wide-impact changes.
- Separate pipeline authors, approvers, and production deployment identities.
- Sign and verify artifacts; control pipeline sources, runners, and registry write access.
- Scope endpoint and backup management permissions by asset group.
- Audit changes to roles, policies, trusts, pipelines, keys, and network configs.
- Verify independent recovery capability if primary admin accounts are compromised.

An administrative platform with broad authority must be protected proportionally to the number of assets it can affect. If a tool can deploy or execute commands across hundreds of hosts, it is a high-impact node in the attack graph.

### 6.5. Restricting remote access

- Require MFA and device verification for administrative access.
- Use VPNs or zero-trust access gateways with policies based on identity, device, and context.
- Allow only specific user groups to reach the exact hosts and services required.
- Limit administrative sessions and log actor, time, destination, and actions.
- Never expose sensitive administrative interfaces broadly on user networks or the Internet.
- Revoke sessions and credentials when account, device, or personnel status changes.

## 7. Detecting and investigating lateral movement

An isolated remote administrative action can be entirely legitimate. Effective detection requires combining identity, source device, target asset, timestamp, action, and change context.

### 7.1. Telemetry sources to collect

| Source | Valuable events |
|---|---|
| Identity provider / directory | Logins, MFA, group changes, token issuance, role assumption, federation, and trust changes |
| Endpoint detection | Remote admin processes, new logins, credential usage, and security config changes |
| Windows / Linux audit | Login sessions, SSH/RDP activity, sudo, PowerShell, account and service changes |
| Network / firewall | Inter-zone connections, source hosts, target hosts, ports, traffic volume, and new connections |
| Cloud audit | Management API calls, secret reads, IAM changes, role sessions, and security policy changes |
| Kubernetes audit | API server access, workload creation, RBAC changes, secret reads, and exec actions |
| CI/CD and registry | Pipeline, runner, artifact, deploy permission, and release identity changes |
| Backup and storage | Policy changes, unusual access, exports, and delete or restore actions |

Time synchronization across sources is critical. If endpoint, directory, and cloud audit clocks drift or lack common identifiers, correlating event chains becomes difficult.

### 7.2. Signals to investigate

- An account logs into multiple new hosts or network zones in a short span.
- A service account is used from a host outside the expected workload list.
- Administrative logins occur outside operational schedules or from unfamiliar devices.
- An application server accesses management, backup, or identity provider systems without prior need.
- Privileged group, role, trust, SSH key, or access policy changes occur immediately before multiple new login sessions.
- New accounts, services, scheduled tasks, or workloads are created across multiple assets.
- Spikes in secret access or reads by a principal that has never used that secret.
- Connections from lower-trust zones to administrative ports or control planes.
- New pipelines or runners executing deployments outside approved release workflows.

Some signals may stem from legitimate maintenance, deployments, or incident handling. Cross-reference with tickets, change calendars, actor identities, and asset owners before concluding an attack occurred.

### 7.3. Correlating events along a path

Example event sequence to investigate:

1. An application server sees an unusual administrative login.
2. An identity used on that server reads secrets outside its normal activity pattern.
3. The related principal calls a deployment platform management API.
4. The deployment pipeline modifies a workload in production.
5. The new workload accesses a sensitive database or data store.

Each event individually might have a benign explanation. When they occur sequentially along a verifiable permission and connectivity path, investigation priority rises sharply.

A conceptual analytical query can group events by principal, source asset, destination asset, and time window:

```sql
SELECT
    principal_id,
    source_asset,
    destination_asset,
    action,
    event_time,
    correlation_id
FROM security_events
WHERE event_time >= :window_start
  AND event_time < :window_end
  AND action IN (
      'remote_login',
      'secret_read',
      'role_assumption',
      'admin_api_call',
      'deployment_change'
  )
ORDER BY principal_id, event_time;
```

This is an illustrative query; table names, fields, and event values must be mapped to the actual log platform schema. A query only aggregates data for analysis—it does not by itself prove intrusion.

### 7.4. Controlled investigation

When a suspicious movement path is detected:

1. Identify the starting point, identity, device, and target asset.
2. Gather evidence on connections, login sessions, effective permissions, and actual actions.
3. Reconstruct edges along the path and mark which edges are proven.
4. Identify which assets could be reached next, especially identity providers, secret managers, CI/CD, backups, and critical data.
5. Cross-check against change calendars and legitimate activities.
6. Record detection time, blast radius, and containment decisions.

Preserve raw logs, timestamps, correlation IDs, and collection sources for investigation. Do not perform exploratory tests on production systems without proper scope and approval.

## 8. Responding when a lateral movement path is detected

The response goal is to prevent the path from expanding further, protect critical assets, and preserve evidence.

### 8.1. Containment by identity and asset

- Revoke or temporarily lock credentials showing signs of abuse.
- Invalidate related tokens, sessions, keys, or role-assumption privileges.
- Isolate suspected endpoints or workloads following incident response procedures.
- Block inter-zone connectivity or access to management services when justified.
- Pause pipelines, jobs, or integrations capable of propagating changes further.
- Increase monitoring on assets sharing the same identity or trust relationships.

Prioritize containment according to effective privilege scope. A shared credential can affect multiple systems, so identify every place it is used before restoring services.

### 8.2. Preservation and scoping

- Preserve audit logs, network flows, endpoint telemetry, directory logs, and cloud control-plane events.
- Identify open sessions, issued tokens, read secrets, and executed actions.
- Inspect target assets, data copies, pipelines, and configurations that may have been altered.
- Locate identities or network connections linked to the starting point.
- Determine whether access reached backups, identity systems, or control planes.

### 8.3. Safe recovery

- Rotate credentials and keys across the verified scope.
- Restore IAM configurations, network policies, and trust relationships from a trusted state.
- Rebuild affected workloads from verified artifacts when needed.
- Re-verify permissions and connectivity paths before returning assets to service.
- Maintain heightened monitoring on identities and systems that lay along the path.
- Update the attack graph, asset inventory, and response runbooks based on findings.

Do not simply delete one account or block one IP and conclude the path is severed. The attacker may have created another identity, retained an active session, or pivoted to a different trust path.

## 9. Practical example: from application server to management system

An enterprise operates an internal application on a group of servers. The servers use a service account to read configuration from a secret manager. That account has permission to read more secrets than the application needs. An old secret is reused by a deployment pipeline, and the pipeline has permission to update multiple production workloads.

While mapping, the security team discovers the relationship chain:

- The application server can query the secret manager using its workload identity.
- The workload identity can also read deployment secrets.
- The deployment secret is accepted by the pipeline.
- The pipeline has permission to release to multiple critical workloads.

This path can cause high impact even though the application server has no direct production admin permissions.

Proposed remediations:

1. Separate application secrets from pipeline credentials.
2. Provision dedicated workload identities allowed to read only application-specific secrets.
3. Scope deployment principals by environment and service group.
4. Require independent approvals for wide-impact production changes.
5. Protect runners, artifacts, and pipelines with dedicated identities, least privilege, and auditing.
6. Monitor secret reads, role assumptions, and deployment API calls by principal and caller source.
7. Audit legacy secrets, revoke unused credentials, and check where they were previously granted.

After adjustments, the security team verifies by reviewing effective policies, confirming the application can read only necessary secrets, confirming the pipeline deploys only within its assigned scope, and checking logs to verify denied operations are recorded. Results must feed back into the attack graph to confirm risky edges were removed or constrained.

## 10. Verifying and maintaining the map

Lateral movement paths evolve with new accounts, applications, network configurations, and integrations. The map must be maintained as part of change management and attack surface governance.

### 10.1. Verification via configuration and effective permissions

- Reconcile network policies against actual traffic.
- Inspect effective permissions after accounting for roles, groups, policies, and inherited trust.
- Verify secret ACLs, token scopes, service accounts, and workload identities.
- Inspect management scope of CI/CD, backups, endpoint management, and cloud control planes.
- Cross-check the path catalog against login, API, network flow, and audit logs.
- Confirm old accounts, keys, and trust relationships have been revoked.

### 10.2. Defensive testing within authorized scope

Safe verification activities may include:

- Simulating logins with test accounts into approved host groups to confirm access limits.
- Testing that workloads cannot read out-of-scope secrets.
- Testing policies that deny connections between two zones without business need.
- Verifying MFA, managed device requirements, and conditional access enforcement for admin actions.
- Using synthetic accounts to test alerting on logins from anomalous sources or targets.
- Drilling token revocation, workload isolation, and privilege restoration procedures.

Each test must define assets, test accounts, timing, permitted actions, observers, and stop criteria. Document test results so they are not mistaken for real intrusion activity.

### 10.3. Tracking metrics

| Metric | Meaning |
|---|---|
| Number of paths to critical assets | Indicates how many identified paths reach critical assets |
| Number of edges based on broad permissions | Measures relationships with privileges exceeding need |
| Percentage of service accounts with owners | Assesses governance over non-human identities |
| Number of shared credentials | Indicates potential blast radius if a credential leaks |
| Number of ownerless cross-zone connections | Finds network paths without clear purpose |
| Credential revocation time | Measures speed of severing an identity-based path |
| Percentage of verified paths | Distinguishes inferred models from evidence-backed relationships |
| Number of legacy permissions or trusts removed | Tracks elimination of unneeded relationships |

Do not optimize metrics by deleting edges from diagrams. Every change must be verified in configurations, effective permissions, and runtime behavior.

## 11. Lateral movement path review checklist

- [ ] Defined scope, starting points, and initial privilege assumptions.
- [ ] Inventoried user identities, service accounts, workload identities, and admin accounts.
- [ ] Reviewed inherited permissions, role assumptions, federation, and trust relationships.
- [ ] Mapped remote management protocols and target assets.
- [ ] Identified connections among production, non-production, backup, and management zones.
- [ ] Every edge in the attack graph has an owner, conditions, and evidence.
- [ ] Checked for shared credentials, legacy secrets, and long-lived tokens.
- [ ] Segmented networks and restricted permissions according to need.
- [ ] Protected identity providers, secret managers, CI/CD, and control planes.
- [ ] Collected telemetry across identity, endpoints, network, cloud, and deployment platforms.
- [ ] Established procedures for investigation, session revocation, credential rotation, and asset isolation.
- [ ] Verified controls using approved test accounts and test environments.
- [ ] Updated the map when permissions, assets, connections, or vendors changed.

## 12. Self-check exercises

**Exercise 1 — Identifying trust edges**

An application server can read secrets from a secret manager and call the API of a deployment platform. List the nodes and edges to include in an attack graph. For each edge, write the required conditions and evidence to collect.

**Hint:** check workload identity, secret read permissions, credential scope, deployment API permissions, environment scope, and audit logs. If evidence is insufficient, mark the relationship as needing verification.

**Exercise 2 — Analyzing shared accounts**

An administrative account is used across 40 servers spanning two environments. Analyze why this is a risky movement path and propose how to separate permissions, identities, administrative connectivity, and monitoring.

**Hint:** consider blast radius if credentials leak, inherited permissions, login history, network segmentation, dedicated admin accounts, and time-bound privilege elevation.

**Exercise 3 — Severing a path to critical assets**

A hypothesized path goes from a user workstation through an application server, secret manager, and CI/CD to a production workload. Propose at least three points where the path can be severed or constrained. Explain what evidence proves each measure is effective.

**Hint:** you can restrict workstation access to servers, separate workload identities, narrow secret ACLs, scope pipeline permissions by environment, and require deployment approvals. Verify both effective permissions and denial logs.

## 13. Conclusion

Lateral movement paths emerge when identities, permissions, connectivity, and trust relationships allow a compromised point to reach other assets. To reduce propagation risk, model these relationships as an evidence-backed attack graph; prioritize paths leading to identity systems, secret stores, CI/CD, backups, and critical data; restrict permissions, segment networks, protect credentials, and monitor across domains. A verified map updated alongside changes enables security teams to see an incident's blast radius and pinpoint where to sever lateral movement paths.
