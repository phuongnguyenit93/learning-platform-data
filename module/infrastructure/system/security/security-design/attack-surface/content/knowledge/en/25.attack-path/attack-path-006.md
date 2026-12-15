# Control plane path

A control plane path is a path through administrative and control components that govern how a system is created, configured, authorized, routed, deployed, and operated. This path can start from a user account, CI/CD pipeline, management API, identity provider, service account, or automation system; traverse IAM, policy engines, orchestrators, cloud management APIs, registries, secret managers, DNS, and network controllers; and ultimately impact workloads or data.

In attack path analysis, the control plane typically carries greater impact than an individual workload because it can modify many resources, grant identities, expand permissions, alter policies, or deploy code. An attacker does not necessarily have to exploit a production server directly; they can compromise a pipeline, a role authorized to assign roles, an admin account, or a configuration management API, and follow the privilege chain to control infrastructure.

The goal is to identify nodes, edges, trust boundaries, and conditions enabling a principal to influence the control plane; find paths from compromisable entry points to high-value targets; and then reduce lateral movement, privilege escalation, and persistence capabilities. Analysis must cover human, workload, automation, federation, emergency administration, and intermediate service paths.

## 1. What is the control plane?

The control plane is the management and orchestration layer governing the desired state of a system. It provides APIs, controllers, policies, and workflows to create, update, delete, authorize, or orchestrate resources. The data plane executes user-facing operations or processes data according to configurations managed by the control plane.

Examples:

- Cloud management APIs creating VMs, networks, storage, databases, and IAM roles.
- Kubernetes API server managing Pods, Deployments, Secrets, RBAC, and admission policies.
- IAM/IdP managing users, groups, roles, federation, and sessions.
- CI/CD control plane managing workflows, runners, artifacts, and deployments.
- Network controllers managing routes, firewalls, load balancers, and DNS.
- Secret managers managing secrets, keys, certificates, and access policies.
- SaaS admin consoles managing tenants, integrations, users, and data exports.

The control plane can span multiple accounts, clusters, SaaS platforms, and internal systems. Identify where state is stored, where policies are enforced, management APIs, and which identities can modify them.

## 2. Control plane vs. data plane

| Aspect | Control plane | Data plane |
|---|---|---|
| Role | Manages configuration and state | Processes traffic or workloads |
| Examples | IAM API, Kubernetes API, deployment controller | Applications, Pods, database queries |
| Typical permissions | Create, update, delete, assign, configure | Application-level read, write, execute |
| Impact | Can affect multiple resources | Typically affects specific resources or requests |
| Risk | Privilege escalation, policy tampering, persistence | Data theft, code execution, service abuse |

This boundary is not always cleanly separated. An API might both manage configurations and process data; a controller running inside a cluster might hold permissions to call cloud management APIs. When diagramming, classify by actual function and permissions, not just product name.

## 3. What is a control plane path in an attack path?

A control plane path is a sequence of steps a principal can traverse to impact the control plane or use the control plane to alter other resources. Each step requires a capability, such as:

- Authenticating or compromising a principal's session.
- Calling an API or executing a workflow.
- Reading a secret or assuming another identity.
- Modifying group memberships, role assignments, or policies.
- Creating workloads, modifying images, or altering deployment configurations.
- Changing routes, DNS, firewalls, or trust relationships.
- Reading data or controlling target workloads.

A path can span multiple systems. For instance, permission to edit a workflow can lead to code execution in a runner; the runner has federation trust with the cloud; the cloud role has permission to update deployments; the new deployment can run under a powerful service identity. Analysis must spell out each condition instead of broadly concluding that the pipeline "has cloud access."

## 4. Components and nodes in a control plane graph

Common nodes:

| Node group | Examples | Role in attack path |
|---|---|---|
| Principal | User, group, service account, workload identity | Source or intermediary of privileges |
| Identity system | IdP, federation broker, token service | Authentication and token issuance |
| Authorization | IAM, RBAC, policy engine | Access decisions |
| Management API | Cloud API, Kubernetes API, SaaS admin API | State modifications |
| Automation | CI/CD, IaC runner, operator | Executes changes |
| Artifact | Source repo, package registry, container registry | Source of code/configs |
| Secret/key service | Vault, KMS, CA | Supplies credentials or keys |
| Network control | DNS, route, firewall, gateway | Alters access paths |
| Target resource | Cluster, database, storage, production workload | Impacted target |
| Evidence system | Audit logs, SIEM, policy monitor | Detection and investigation |

Each node needs an owner, environment, trust domain, privilege level, exposure, and configuration evidence. Do not omit intermediate nodes such as runners, connectors, identity proxies, or policy deployment jobs.

## 5. Edges and privilege relationships

Edges represent relationships enabling one node to impact another. Examples of edges:

- Principal is a member of a group.
- Group is assigned a role on a scope.
- Role has permission to call a management API.
- Workflow can assume a workload identity.
- Service account has permission to read secrets.
- Controller has permission to create resources.
- Repository can publish artifacts.
- Artifact is trusted by a deployment controller.
- Admin API can modify policies or trusts.

Edges must describe action, scope, condition, lifetime, privilege grant source, and verification method. A path exists only when all relevant edges and conditions hold simultaneously. If an edge requires MFA, approval, or a protected branch, explicitly record that condition in the graph.

## 6. Trust boundaries in the control plane

A trust boundary is where administrative privileges, identity, data, or trust levels change. Critical boundaries:

- Corporate identity to cloud tenant.
- Developer workstation to source repository.
- Repository to CI runner.
- CI runner to cloud federation.
- One cloud account to another account.
- Kubernetes namespace to cluster scope.
- Workload identity to secret manager.
- SaaS tenant to third-party integration.
- Production control plane to support/vendor access.
- Management network to data plane.

At each boundary, define who controls it, what is authenticated, which policies are enforced, what data crosses, and where auditing lives. Do not treat two components in the same VPC, cluster, or organization as sharing a trust domain if administrative privileges differ.

## 7. Entry points and initial access

A control plane path often starts from a compromisable or abusable entry point:

- Phishing or session theft from an employee account.
- Exposed API keys or refresh tokens.
- Compromised repositories, packages, or dependencies.
- CI workflows executing untrusted code.
- Public admin endpoints or webhook misconfigurations.
- Overly broad external federation trust.
- Service account credentials exposed in images/logs.
- Vendor/support accounts with administrative privileges.
- Laptops or runners authorized to call management APIs.

Entry point inventories must record exposure, authentication, owner, protections, rate limits, logging, and token/session issuance capability. Distinguish verified vulnerabilities from threat-model assumptions.

## 8. Identity paths and token exchange

An identity path describes how a principal obtains an identity or transitions to another identity. A path can span user login, IdP, token brokers, federation, role assumption, and downstream service identities.

Review:

- Are issuer, subject, audience, and trust domain constrained?
- Do tokens have short lifetimes and appropriate scopes?
- Which principals can impersonate or assume roles?
- Do federation conditions bind repository, branch, workload, tenant, or audience?
- Can token exchange expand scopes or alter subjects?
- Are refresh tokens/sessions revoked when accounts are disabled?
- Can new credentials be created for stronger principals?

Do not infer identity merely from a service account name or client-asserted claims. Verify token source, signature, audience, conditions, and mapping to actual principals.

## 9. IAM paths and privilege-management rights

IAM administrative privileges often carry the ability to create or expand permissions for other principals. Sensitive actions include:

- Creating, editing, and deleting role assignments.
- Modifying role definitions, permission sets, or policies.
- Managing group memberships and nested groups.
- Creating service accounts, access keys, or client credentials.
- Modifying federation trusts or identity providers.
- Impersonating/assuming other principals.
- Altering permission boundaries, deny policies, or conditions.
- Disabling or altering audit logging.

Analysis should not only search for principals currently holding admin roles. Find principals able to reach admin via intermediate actions, even if each individual permission appears limited.

## 10. Cloud management API paths

Cloud control planes typically provide APIs managing resources across organization, folder, account/subscription, project, and resource scopes. Assignments at parent scopes can affect many child resources.

Review:

- Which management APIs are public or reachable from runners/workloads?
- Which roles have create/update/delete resource permissions?
- Who can assign roles or pass/assume roles?
- Are there cross-account trusts and delegated administrators?
- Do policy conditions and permission boundaries constrain scope?
- Can network, logging, key, or backup policies be modified?
- What can IaC state and deployment pipelines alter?

Separate provisioning privileges from runtime. An application workload generally does not need permission to manage IAM, networks, or audits simply because it runs in a cloud account.

## 11. Kubernetes control plane paths

The Kubernetes control plane includes the API server, authentication/authorization, admission, scheduler, controllers, and etcd. Kubernetes privileges can lead to access over workloads, Secrets, nodes, or cloud identities attached to the cluster.

Paths to check:

- Does a principal have permission to create Pods in sensitive namespaces?
- Can they mount Secrets or host paths?
- Do they have `exec`, `attach`, `port-forward`, or sensitive log-read permissions?
- Can they create/modify RoleBindings or ClusterRoleBindings?
- Do they have `bind`, `escalate`, or `impersonate` permissions?
- Can workloads access node identities or the metadata service?
- Can admission policies and image policies be modified?
- Do controllers/operators hold cluster-wide or cloud-wide permissions?

Pod creation permissions can become a path to credentials if a namespace allows mounting Secrets or a workload identity has broad privileges. Analyze combined permissions and cluster-enforced policies.

## 12. CI/CD and software delivery control plane

CI/CD is a control plane because it determines what code is built, signed, published, and deployed. Workflows, runners, artifact registries, environment approvals, and deployment identities are all nodes in the graph.

Review:

- Who can modify workflows or pipeline templates?
- Do pull requests from forks run on runners holding secrets?
- Do runners have access to cloud metadata or management APIs?
- Does token federation restrict repository, branch, workflow, and audience?
- Who can approve production deployments?
- Are artifacts signed and provenance-verified?
- Which artifact sources do deployment controllers trust?
- Can runner images, actions, plugins, or dependencies be swapped?

Separate untrusted build/test from publish/sign/deploy. Never let a single pipeline identity both modify policies protecting the pipeline and self-approve its own changes.

## 13. Repositories, artifact registries, and deployment trust

Source repositories and artifact registries are sources trusted by control planes to deploy code. If an attacker controls source, dependencies, or artifacts, they can use the deployment path to run code under the workload's identity.

Controls:

- Protected branches, code owners, and independent reviews.
- Commit/tag signing where appropriate.
- Dependency pinning and provenance verification.
- Per-project/environment registry ACLs.
- Immutable or digest-pinned artifacts.
- Scanning and policy gates before publish/deploy.
- Deployments accept artifacts only from approved sources.
- Audit changes to registries, signing keys, and deployment sources.

A validly signed artifact still requires verifying who signed it, the build source, and release policy. Signatures do not replace provenance or review.

## 14. Secret manager, KMS, and certificate authority paths

Secret managers, KMS, and CAs are control planes capable of issuing credentials, signing tokens, decrypting data, or issuing certificates. Policy or key administration rights can open paths to many systems.

Review:

- Who can read, export, rotate, disable, or destroy keys?
- Who can modify key policies or secret access policies?
- Which workload identities are permitted to invoke cryptographic operations?
- Can certificates be issued for out-of-scope hostnames/workloads?
- Can secret references be altered to point to different secrets?
- How are key service backups, replicas, and audits protected?
- Are key custodian, operator, and application consumer roles separated?

Prefer non-exportable keys and operation-scoped key permissions where appropriate. Separate secret read access from policy management and key deletion rights.

## 15. Network, DNS, and routing control plane

The network control plane governs how traffic flows between clients, services, and management endpoints. Changes to routes, firewalls, DNS, gateways, or load balancers can open new access paths or redirect traffic to forged endpoints.

Review:

- Who can modify route tables, security groups, firewalls, and peering?
- Do DNS zones and records have owners, approvals, and auditing?
- Can public listeners be created or management ports opened?
- Can load balancer backends point to targets outside the trust domain?
- Can network policies be bypassed via host networking or alternate interfaces?
- Can private endpoints or proxy configurations be modified?
- Do egress policies restrict metadata services and external destinations?

Network changes must be treated as access-control changes. A new route can make a management API or data store reachable from a previously unauthorized workload.

## 16. SaaS admin and integration control plane

SaaS admin consoles, SCIM provisioning, SSO configurations, OAuth apps, webhooks, marketplace integrations, and data exports can all govern identity or data.

Review:

- Who can create OAuth apps or integrations?
- Which scopes are integrations granted?
- How can SCIM create, disable, or change group memberships?
- Who can modify SSO/SAML/OIDC trusts?
- Can admin roles export all tenant data?
- What access paths and durations does vendor support hold?
- How are webhook destinations and signing secrets managed?

External integrations need owners, purposes, scopes, expiries, reviews, and revocation plans. Do not allow legacy apps to retain tenant read/write access after projects conclude.

## 17. Policy engines and admission control

Policy engines decide which changes may enter a system. Examples include cloud policies, Kubernetes admission controllers, CI policy gates, and IaC policy checks.

Review:

- Who can modify policies or exceptions?
- Do policies fail open when the service is unavailable?
- Can gates be bypassed via another API, console, or deployment path?
- Do policies check principal, resource, environment, and data classification?
- Do exceptions have owners, expiries, and auditing?
- Are policy bundles signed or version-controlled?
- Are policy changes tested prior to rollout?

Policies are effective only if every change path passes through an enforcement point or bypasses are detected. Identify both primary control paths and emergency paths.

## 18. Controllers, operators, and automation identities

Controllers/operators typically run continuously to reconcile desired state. They often carry broad privileges to modify resources when drift is detected.

Controls:

- Dedicated service identity per controller.
- Permissions cover only required resources and namespaces.
- Avoid cluster-admin or cloud-admin by default.
- Protect config sources and controller images.
- Rate-limit and audit reconciliation loops.
- Appropriate TTL/rotation for controller secrets and tokens.
- Operators must not be permitted to alter policies protecting themselves without independent controls.

A compromised controller can establish persistence because it continually reapplies attacker-controlled desired state. Investigation must inspect desired state, controller permissions, and actual resources.

## 19. Cross-account and delegated administration

Delegation lets a principal or service administer resources in another account/tenant. It helps platform teams and vendors, yet expands the trust graph.

Review:

- Who are the source principal and target account?
- Do role assumptions have proper conditions and external IDs/audiences?
- Are there wildcard principals or overly broad trusts?
- Can delegated admins grant further privileges to other principals?
- Are permissions constrained by resource, action, and time?
- Who approves and reviews delegations?
- When an integration ends, how are trusts and assignments revoked?

Trace multi-hop delegation chains. A principal might lack direct production permissions yet assume roles through a broker or intermediate account.

## 20. Control plane persistence

Persistence is the ability to retain control after initial access is detected or initial credentials are revoked. In the control plane, persistence can take the form of:

- New users, group memberships, or role assignments.
- Service accounts, API keys, OAuth clients, or federation trusts.
- Modified CI workflows, runner registrations, or deployment tokens.
- Modified admission policies, controllers, or scheduled automation.
- New DNS records, routes, webhooks, or connectors.
- Newly created secrets, certificates, or signing keys.
- Disabled audit rules or alerts.

Incident response requires baseline inventories and change history to detect persistence. Simply resetting passwords or deleting one role assignment may not suffice if an attacker created another identity or privilege-granting path.

## 21. Attack path graphs and attack trees

Graphs illustrate concrete nodes and edges; attack trees represent goals and the conditions needed to reach them. Both can be combined.

Graph example:

```mermaid
flowchart TD
    A[Compromised developer account] --> B[Modify pipeline]
    B --> C[Trusted CI runner]
    C --> D[Federated workload identity]
    D --> E[Cloud deploy role]
    E --> F[Update production workload]
    F --> G[Workload identity access]
    G --> H[Sensitive data resource]
    I[Protected branch review] -. blocks .-> B
    J[Restricted federation claims] -. blocks .-> D
    K[Deployment approval] -. constrains .-> F
```

For each edge, document preconditions, evidence, owner, permissions, likelihood, and controls. Do not conclude a path is feasible merely because nodes exist; verify that the principal can perform the action and conditions can be satisfied.

## 22. Preconditions and evidence

A control plane path must be evaluated using concrete evidence:

- Actual IAM policies or role bindings.
- Group memberships and inheritance.
- Trust/federation configurations.
- API permissions and scopes.
- Pipeline workflows, runner permissions, and environment rules.
- Network routes, endpoints, and firewall policies.
- Secret access policies and key permissions.
- Audit events, deployment records, and resource state.

Classify each edge as confirmed, inferred, or unknown. Record observation date, evidence source, environment, and verification method. Never turn assumptions into definitive conclusions.

## 23. Evaluating blast radius and shortest paths

The shortest path is not always the most dangerous. A path with more steps yet few independent controls may be easier to exploit than a short path guarded by MFA, approvals, and reliable logging.

Evaluate:

- Highest reachable privilege.
- Number of affected resources/tenants.
- Ability to read or alter data.
- Ability to create principals or persistence.
- Time and number of conditions to bypass.
- Independence of controls across steps.
- Detection and revocation capability.
- Evidence confidence.

Prioritize paths granting control over identity, signing keys, production deployments, audits, backups, or critical data—especially when one principal can control multiple control planes simultaneously.

## 24. Least privilege and privilege separation

Reduce attack paths by constraining each principal to required duties, resources, and durations.

Principles:

- Separate runtime roles, deployment roles, and IAM administration roles.
- Separate build, test, publish, sign, and deploy identities.
- Separate role assignment creation from approval rights.
- Scope permissions to required resources or namespaces.
- Use JIT/PIM for sensitive privileges.
- Avoid wildcard permissions and broad trusts.
- Separate break-glass from routine operations.
- Revoke roles, keys, and federation when workloads retire.

Least privilege must consider indirect permissions. A role lacking secret-read permissions that can create Pods in a namespace mounting Secrets still has a path to credentials.

## 25. Control plane isolation and management access

Management endpoints require dedicated protection separated from ordinary application traffic.

Measures:

- Restrict management APIs via private endpoints, VPNs, or identity-aware proxies where appropriate.
- Require strong authentication and MFA for admins.
- Separate management networks from workload networks.
- Use privileged workstations or hardened admin devices for critical operations.
- Restrict source IP/device/session per policy.
- Block routine workloads from accessing unnecessary metadata/control endpoints.
- Maintain a separately audited and tested break-glass path.
- Monitor access from anomalous locations or principals.

Network isolation does not replace IAM. A principal with valid credentials can still cause harm if permissions are overly broad; conversely, strong IAM still needs endpoint protection against unnecessary exposure.

## 26. Change management and approvals

Control plane changes require an owner, purpose, scope, impact analysis, approval, and rollback.

A change record should include:

- Principal/automation initiating the change.
- Affected resources, roles, policies, or topology.
- Before/after state and expected effect.
- Ticket, justification, and approver.
- Environment, scope, and effective timeframe.
- Test evidence and rollout result.
- Rollback or recovery plan.
- Monitoring and accountable owner.

Changes to IAM, federation, CI/CD trusts, network routes, audits, key policies, and admission controls require risk-based review. Prevent change authors from self-approving sensitive changes.

## 27. Auditing and tamper resistance

Audits must record who modified the control plane, via which API, on which resource, from where, and with what result.

Monitor:

- Logins, MFA, token issuance, and role assumptions.
- Role/group/policy/trust changes.
- Management API create/update/delete calls.
- CI workflow, runner, artifact, and deployment changes.
- Secret/key/CA policies and access events.
- DNS, route, firewall, gateway, and connector changes.
- Kubernetes RBAC, admission, controller, and workload spec changes.
- Audit configuration, retention, and export changes.

Ship logs to an independent system that administrative principals cannot arbitrarily delete. Alert when logging is disabled, sinks change, or audit access permissions expand.

## 28. Configuration drift and desired state

Configuration drift occurs when actual state diverges from approved or declared state. Drift can stem from operational errors or indicate an attacker altered the control plane.

Controls:

- Manage configuration via IaC/version control where appropriate.
- Compare runtime state against desired state.
- Detect new roles, trusts, routes, listeners, policies, and controllers.
- Record out-of-band changes outside standard pipelines.
- Maintain owners and expiries for exceptions.
- Reconcile only after verifying unauthorized changes are not active.
- Retain history for investigation and rollback.

Do not blindly overwrite all drift without evaluating it. If an attacker controls the source of truth or pipeline, blind reconciliation can repeatedly reapply malicious configuration.

## 29. Detection engineering for control plane paths

Detection should focus on privilege expansion or trust modification behaviors:

- Standard user creating admin roles or modifying IAM policies.
- Workload creating credentials or assuming roles outside its duties.
- Pipeline from an unprotected branch receiving a production identity.
- External principal added to a trust policy.
- Controller or service account receiving cluster-wide permissions.
- Management API called from unexpected runners/workloads.
- Audit logging disabled or sink destination changed.
- DNS/routes/firewalls modified outside change windows.
- Unusual changes to secret/key policies or signing keys.

Detection requires baselines by principal, environment, and deployment schedule. Avoid alerting solely on role names; combine actor, action, scope, source, and change records.

## 30. Attack path reviews and threat modeling

A review session can follow this sequence:

1. Select a target to protect, such as a production cluster or signing key.
2. Identify the control planes and data planes managing the target.
3. List entry points, principals, and external trusts.
4. Build a node/edge graph from entry points to the target.
5. Record permissions, scopes, conditions, and evidence for each edge.
6. Identify paths capable of privilege escalation, tenant crossing, or persistence.
7. Assess blast radius, detectability, and revocability.
8. Select controls severing paths or reducing permissions across multiple steps.
9. Assign owners, deadlines, and remediation evidence.
10. Retest in a sandbox or approved scope.

Reviews should include platform, IAM, security, application, cloud, CI/CD, and data owners. Any single team typically lacks visibility across the entire delegation chain.

## 31. Scoped testing of control plane paths

Testing must explicitly define accounts, tenants, clusters, repositories, principals, APIs, and permitted actions. Prefer read-only inspection, policy simulation, and sandboxes.

Plans should record:

- Targets and trust domains in scope.
- Entry principals and target resources.
- Edges to verify.
- Permissions or policies checked.
- Whether read-only or changes in a sandbox.
- Prohibition on creating admin assignments, credentials, or persistence in production.
- Prohibition on disabling audits, policy gates, or security controls.
- Rate, time, and impact limits.
- Stop conditions, owners, rollback, and contacts.
- Evidence stores policy/config metadata, never secrets.

Safe verification steps:

1. Gather role, group, federation, pipeline, and management API configurations in scope.
2. Compute effective access and delegated permissions.
3. Use policy simulators or canary principals to verify allow/deny.
4. Verify protected branches, runner trust, and deployment approvals.
5. Check service account/controller scopes and secret access.
6. Inspect network paths to management endpoints and metadata services.
7. Verify audits capture actor, action, resource, and outcome.
8. Test path-severing controls in a sandbox, then confirm the target is no longer reachable via that path.
9. After remediation, repeat checks and update the graph.

Do not perform real privilege escalation on production tenants/clusters without explicit authorization. Use test identities, dry runs, and isolated environments.

## 32. Responding when a control plane is compromised

When a compromised principal or automation is detected, determine the full scope of privileges held and every change executed through the control plane.

Workflow:

1. Identify compromised principal, session/token, entry point, and time of compromise.
2. Preserve IAM, management API, CI/CD, network, and audit logs.
3. Revoke affected sessions, tokens, keys, or federation trusts.
4. Disable or isolate compromised runners, integrations, controllers, or principals.
5. Determine which roles/policies/groups/resources/routes/secrets were altered.
6. Hunt for persistence such as new users, keys, OAuth apps, workflows, connectors, or DNS records.
7. Identify accessed workloads and data or deployed code.
8. Restore policies/configs from verified sources with independent review.
9. Rotate credentials/keys and confirm all consumers switched over.
10. Check audit integrity and whether attackers disabled detection.
11. Inspect downstream resources and previously issued sessions.
12. Update graphs, detections, policies, and access reviews.

Do not just reset the password of the initial principal. The attacker may have created new identities, changed trust policies, or left pipelines/controllers continuing to grant privileges.

## 33. Risk prioritization and management metrics

Prioritize by likelihood of moving from entry points to critical control planes, gained privileges, affected resource counts, and independence of controls along the path.

| Factor | Assessment question |
|---|---|
| Initial access | Is the entry point public, exposed, or easy to compromise? |
| Identity | Are principals and tokens bound to the right trust domain? |
| Privilege | Can new roles, credentials, or policies be created? |
| Scope | Are permissions at resource, project, account, or organization level? |
| Delegation | Can other principals be assumed/impersonated? |
| Automation | Do pipelines/controllers have privileges exceeding duties? |
| Persistence | Can new identities, keys, workflows, or trusts be created? |
| Impact | Can workloads, networks, keys, audits, or data be altered? |
| Detection | Are changes logged and alerted? |
| Recovery | Can revocation, rollback, and state verification be executed? |

High-priority paths:

- Developers or CI runners able to reach production deploy identities without independent approval.
- Principals able to edit trust/federation and assign roles across broad scopes.
- Workloads able to read secrets and assume stronger identities.
- Kubernetes workloads with paths to node/cloud identities or cluster-admin.
- Connectors able to copy data to unintended tenants/accounts.
- Control plane admins able to disable audits or change log destinations.
- Vendor/external principals holding non-expiring administrative privileges.

Trackable metrics:

| Metric | Meaning |
|---|---|
| Active control plane principals with admin rights | Measures privileged footprint |
| Percentage of management access using MFA/JIT | Measures access control |
| Principals able to assign roles or edit trust | Tracks escalation-capable privileges |
| Percentage of pipelines with federation conditions and approvals | Measures CI trust |
| Paths to production lacking independent controls | Measures exposure |
| Percentage of control plane changes with actor/ticket/audit | Measures traceability |
| Drift or out-of-workflow changes | Detects tampering |
| Time to revoke identity and restore policy | Measures containment |
| Expired external delegations | Tracks trust lifecycle |
| Percentage of graph edges with evidence and owner | Measures attack path inventory quality |

Define scope, denominator, data source, and cadence for every metric. Do not count only current admins; identify which principals can become admins via indirect paths.

## 34. Practical example: from pipeline to production cluster

A development team uses a repository to build containers and deploy to production Kubernetes. The pipeline obtains cloud tokens via OIDC federation. The token permits assuming a deployment role; that role can update deployments and modify certain cluster resources. Runners can execute workflows from pull requests.

A review discovers workflows from unprotected branches can execute on runners holding production privileges. Federation conditions check only the repository, not the branch or workflow. The deployment role also has permission to read Secrets in the application namespace.

| Observation | Risk | Remediation direction |
|---|---|---|
| Pull requests run on trusted runners | Untrusted code can obtain tokens | Separate runners and untrusted workflows |
| Federation scoped only to repository | Unintended workflows/branches can assume role | Bind subject, branch, workflow, and audience |
| Deployment role reads Secrets | Pipeline compromise yields runtime credentials | Separate deploy permissions from secret reads |
| Role updates production workloads | Malicious image or command can be deployed | Protected environments and independent approvals |
| Audits stored in same account | Compromised admin can destroy evidence | Ship logs to an independent system |

The team separates CI testing from deployment workflows, restricts federation to protected branches and specific workflows, switches deployment to a role that updates only required resources, removes Secret read access, and requires production approvals. Audits are shipped to an independent system. Sandbox testing confirms workflows from untrusted branches cannot obtain production tokens and the deploy identity cannot read Secrets.

This example demonstrates how a control plane path can run from source code to workload identity and onward to cluster resources. Severing one or more edges with trust conditions, permission separation, and approvals substantially reduces escalation likelihood.

## 35. Common mistakes

- **Protecting only the data plane:** overlooking IAM, CI/CD, policies, and management APIs.
- **Treating internal control planes as trusted:** management endpoints still require identity and authorization.
- **Inspecting only current roles:** missing permissions to create new roles, groups, or trusts.
- **Ignoring indirect permissions:** overlooking nested groups, federation, and delegated admins.
- **Sharing automation identities:** one runner or controller can impact multiple domains.
- **Letting pipelines self-approve changes:** missing separation of duties.
- **Granting cluster/account-wide rights to controllers:** blast radius exceeds duties.
- **Failing to control sources of truth:** attackers can edit IaC and let reconciliation apply it.
- **Auditing only logins:** missing changes to policies, routes, roles, workflows, and keys.
- **Overlooking DLQs/connectors/replays:** missing secondary data-copy and control paths.
- **Assuming MFA is enough:** stolen sessions/tokens remain usable within their permission scope.
- **Not inventorying external trusts:** vendors and SaaS integrations can retain long-term access.
- **Recovering via blind rollback:** may reapply malicious configurations from a compromised source.

## 36. Control plane path management checklist

- [ ] Control plane and data plane are distinguished by actual function.
- [ ] Principals, IdPs, IAM, management APIs, automation, and target resources are inventoried.
- [ ] Every node/edge has an owner, scope, conditions, and evidence.
- [ ] Entry points and initial access assumptions are clearly documented.
- [ ] Trust boundaries across users, cloud, clusters, CI/CD, SaaS, and vendors are identified.
- [ ] Effective permissions include groups, inheritance, federation, and delegation.
- [ ] Permissions to create roles, credentials, trusts, and policies are restricted.
- [ ] Runtime, deployment, and IAM administration identities are separated.
- [ ] CI/CD runners, repositories, artifacts, and deployment trust are controlled.
- [ ] Kubernetes controllers, service accounts, RBAC, and admission policies are reviewed.
- [ ] Secret manager, KMS, and CA policies enforce separation of duties.
- [ ] Networks, DNS, routes, firewalls, and management endpoints have owners/approvals.
- [ ] External delegations and SaaS integrations have scopes, expiries, and reviews.
- [ ] Policy engines control bypasses, exceptions, and failure behavior.
- [ ] Privileged management access uses MFA/JIT and audited break-glass.
- [ ] Control plane changes record actor, action, resource, ticket, and outcome.
- [ ] Audit logs are protected from administrative principals.
- [ ] Configuration drift and out-of-workflow changes are detected.
- [ ] Attack path graph distinguishes confirmed, inferred, and unknown edges.
- [ ] Blast radius and persistence potential are evaluated.
- [ ] Testing uses sandboxes/canaries without out-of-scope production escalation.
- [ ] Incident response includes revoking identities, hunting persistence, and restoring the control plane.
- [ ] Inventories track evidence, review dates, exceptions, and lifecycle status.

A control plane path describes how a principal or automated system can traverse identity, permission, API, and configuration relationships to modify critical resources. When organizations maintain evidence-backed graphs, constrain delegation, separate administrative duties, protect pipelines and management endpoints, monitor changes, and inspect for persistence, paths from initial access to production control become harder to execute and easier to detect and revoke.
