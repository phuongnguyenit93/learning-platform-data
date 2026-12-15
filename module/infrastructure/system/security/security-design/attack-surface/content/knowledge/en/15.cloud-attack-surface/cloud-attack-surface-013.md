# Cloud Control Plane: Protecting the Cloud Management and Control Plane

The cloud control plane is the collection of interfaces, APIs, services, and administrative mechanisms used to create, configure, authorize, monitor, and delete cloud resources. When an administrator creates a VM, changes a firewall, assigns an IAM role, enables an API, configures a bucket, or deploys a workload, that operation typically traverses the control plane. Workloads subsequently handle requests and data on the **data plane**. The two planes are tightly linked: the control plane determines which resources exist, who can access them, and which policies apply; the data plane executes service operations according to received configurations.

The control plane is a high-value part of the **cloud attack surface**. If an administrative account, service principal, CI/CD identity, or API credential with control permissions is compromised, an attacker can spin up new resources, alter networks, grant additional privileges, read secrets, modify log sinks, or disrupt services. A mistake in the control plane can simultaneously affect multiple workloads, projects, accounts, or subscriptions, so the blast radius is generally broader than that of an individual application endpoint.

Within the `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE` module, inventory the control plane as a set of assets and access paths capable of altering cloud state. Identify who can sign in, which APIs can be called, which identities hold special privileges, which changes require approval, which logs prove activity occurred, and how to recover when configurations are altered without authorization. The objective is to protect administrative identities, constrain modification permissions, preserve configuration integrity, and detect abnormal control activities early.

## 1. What is the control plane?

The control plane is the state and configuration management layer of a cloud platform. It provides interfaces for humans, automated systems, and platform services to create, update, read, or delete resources. Depending on the provider, the control plane may comprise the web console, CLI, SDK, REST/gRPC APIs, identity service, resource manager, policy engine, deployment service, and product-specific management APIs.

Examples of control plane operations:

- Creating or deleting projects, accounts, subscriptions, folders, resource groups, or networks.
- Creating VMs, clusters, buckets, databases, functions, or load balancers.
- Modifying IAM policies, service accounts, role assignments, or trust relationships.
- Editing firewall rules, routes, DNS, public endpoints, or egress policies.
- Enabling/disabling APIs, services, features, or regions.
- Creating, rotating, disabling, or modifying permissions of secrets and encryption keys.
- Configuring backups, retention, logging, alerts, caches, or security policies.
- Deploying workloads via IaC, pipelines, or managed deployment services.
- Changing billing, quotas, budgets, organization policies, and guardrails.

The control plane typically manages **desired state**: the resource state operators want the platform to maintain. Some services run controllers that continuously reconcile actual state against desired state and automatically correct drift. Consequently, a control plane change can take effect immediately, synchronize asynchronously, or trigger an automated cascade across multiple components.

## 2. Distinguishing the control plane and data plane

The data plane is the layer processing actual service traffic or data. For instance, the control plane creates a bucket and sets permissions; the data plane handles object read/write operations. The control plane creates a load balancer and listener; the data plane forwards requests. The control plane configures a database instance; the data plane processes queries.

| Criterion | Control plane | Data plane |
|---|---|---|
| Purpose | Manages resources, configurations, permissions, and policies | Processes requests, connections, data, and workloads |
| Interfaces | Console, CLI, SDK, management APIs, IaC, and policy engines | Application endpoints, database protocols, object APIs, network listeners |
| Typical identities | Admins, operators, automation identities, service principals | End users, application identities, workload identities, database users |
| Typical impact | Resource creation/deletion, IAM/route/firewall/key/logging changes | Reading/writing data, calling APIs, processing transactions, serving content |
| Risks | Administrative takeover, policy tampering, privilege escalation, resource hijacking | Data exposure, injection, abuse, service disruption, and unauthorized access |
| Evidence | Audit events, configuration history, deployment records, IAM changes | Access logs, application logs, data access events, flow logs |

This boundary is functional; not every provider runs the two planes on physically separate infrastructure. A single API may both read management state and perform data-related actions. A workload can also call control-plane APIs to adjust its own configuration. When designing security, classify by permission and operational impact rather than relying solely on API names.

### 2.1. Example of an operation spanning both planes

When a team deploys an application:

1. The pipeline authenticates to the cloud control plane using a workload identity or service principal.
2. The pipeline calls APIs to create or update clusters, services, IAM bindings, and network rules.
3. The control plane persists desired state and orchestrates underlying resources.
4. The workload launches and obtains a runtime identity.
5. Clients call the application endpoint on the data plane.
6. The application reads/writes databases and object storage under runtime permissions.

If the pipeline identity is compromised, an attacker can alter step 2 to launch malicious workloads or grant broad permissions. If the workload identity is compromised, an attacker can exploit data plane permissions and, if granted administrative permissions, pivot into calling control-plane APIs. Therefore, separate deployment identities from runtime identities and restrict any identity from crossing from the data plane to the control plane.

## 3. Components forming the control plane attack surface

The control plane is not just an admin web page. It encompasses components and connections supporting management operations.

| Component | Examples | Security questions |
|---|---|---|
| Management console | Provider web portal | How are MFA, sessions, device policies, phishing resistance, and admin roles controlled? |
| Management APIs | Resource, IAM, network, storage, and key APIs | Which APIs are callable? Do tokens have right audiences/scopes? Is auditing enabled? |
| CLI/SDK | Operations and automation tools | Where are credentials stored? Are profiles/credential caches shared? |
| Identity provider | Cloud IAM, SSO, federation, directory | Who can provision identities, edit groups, trusts, or MFA policies? |
| Policy engine | IAM evaluation, organization policies, SCPs, Azure Policy | Which policies are inherited? Who can edit or create exceptions? |
| Resource manager | Project/account/subscription/folder APIs | Who can create, move, suspend, or delete management units? |
| Deployment service | IaC runners, template engines, managed deployments | What permissions do pipelines hold and are artifacts verified? |
| Secrets/key management | Secret managers, KMS, certificate managers | Who can read secrets, use keys, or alter key policies? |
| Audit/config history | Admin activity, activity logs, configuration history | Are logs complete, independent, and tamper/deletion-resistant? |
| Admin network/access gateway | VPNs, bastions, identity-aware proxies | Are administrative access paths public or shared? |
| Billing/quotas | Billing APIs, budgets, quota controls | Who can incur large costs or disable alerts? |

Some cloud services are fully operated by the provider; customers cannot access underlying control plane servers. Even so, customers still manage identities, policies, APIs, configurations, and access rights to provider-exposed interfaces. Inventories should focus on points customers can configure, call, or authorize.

## 4. Control plane across providers

Terminology and governance structures differ across platforms. The concepts below serve as an orientation map; check provider documentation and actual configurations.

| Platform | Selected administrative components | Scope to review |
|---|---|---|
| Google Cloud | Cloud Console, `gcloud`, Google Cloud APIs, Cloud Resource Manager, IAM, Organization Policy, Cloud Audit Logs | Organization/folder/project, service accounts, IAM policies, API enablement, service agents, and audit configs |
| AWS | AWS Management Console, CLI/SDK, AWS APIs, IAM, Organizations, Control Tower, and service control policies | Organization/OU/account, role trusts, permission policies, access keys, CloudTrail, and service control policies |
| Microsoft Azure | Azure Portal, CLI/PowerShell, Resource Manager APIs, Microsoft Entra ID, management groups, Azure Policy, and Activity Log | Tenant, management groups, subscriptions, resource groups, role assignments, service principals, and diagnostic settings |

Do not treat roles, policies, or hierarchies across providers as one-to-one equivalents. For example, an AWS account is a critical administrative boundary; Google Cloud projects and Azure subscriptions have their own mechanics. During multi-cloud reviews, standardize around questions: which principal can do what, on which resources, via which APIs, under which conditions, and where are those events recorded?

## 5. Identities with cloud control permissions

The control plane is typically protected by IAM. An identity may be a human, group, service account, managed identity, service principal, federated workload, or service agent. Risk depends on effective permissions, credential issuance, and the scope of reachable resources.

### 5.1. Identity classification

- **Human administrator:** administrators signing in via SSO or direct cloud accounts.
- **Operator:** operators permitted to deploy, inspect logs, restart workloads, or make bounded configuration changes.
- **Security auditor:** readers of policies, logs, and findings without modification permissions.
- **CI/CD identity:** pipelines creating or updating infrastructure and applications.
- **Workload identity:** cloud-hosted applications or services calling management APIs.
- **External/federated identity:** principals from IdPs, partners, or external systems trusted via federation.
- **Service agent:** platform-created identities enabling managed services to execute tasks.
- **Break-glass identity:** emergency accounts used when SSO or normal administration paths fail.

Do not lump everyone into one "admin" group. Each category needs its own purpose, owner, credential, scope, lifetime, and review process.

### 5.2. Least privilege for the control plane

Administrative privileges must be separated by action and scope. A developer may need to deploy one service without needing to alter organization policies, project-wide IAM, or billing. A security auditor needs to read logs without deleting log sinks. A pipeline may need to update a specific resource group without creating new principals or granting itself privileges.

Principles:

- Use roles narrowly scoped by duty and resource.
- Separate permissions for reading, deploying, IAM administration, network administration, key administration, and audit administration.
- Avoid account/project-wide Owner/Administrator privileges for daily work.
- Restrict permissions to create roles, edit policies, mint tokens, and impersonate identities.
- Use managed groups instead of unowned direct permission grants.
- Review permissions inherited from organizations, folders, OUs, management groups, or subscriptions.
- Use time-bound or just-in-time access for privileged roles where supported by the platform.
- Revoke permissions immediately when assignments, contracts, or workload lifecycles end.

### 5.3. MFA and phishing-resistant authentication

Accounts with cloud control privileges require MFA. For high privileges, prioritize phishing-resistant methods such as security keys or passkeys managed under organizational policy. SMS OTPs or one-time codes reduce risk relative to passwords alone, yet remain vulnerable to phishing or real-time relay.

MFA does not replace session security, device posture, risk-based sign-in, or least privilege. Protect MFA recovery workflows, new device enrollment, authentication method changes, and helpdesk resets because these can serve as bypass paths into administrative accounts.

### 5.4. Break-glass accounts

Break-glass identities must exist to restore administration if SSO/IdP fails, yet must never be used for routine work. Protect them with securely stored credentials, strong MFA, minimum required privileges, alerts on every use, and post-event review workflows. Periodically test accessibility without allowing credentials to circulate broadly.

## 6. Credentials and tokens for management APIs

Consoles, CLIs, SDKs, and automation commonly use access tokens, refresh tokens, client secrets, certificates, or keys to call management APIs. Tokens are credentials capable of carrying significant privilege; protect them as secrets.

### 6.1. Prefer short-lived credentials

Prefer SSO, workload identity federation, managed identities, or short-lived token issuance mechanisms over long-lived access keys. Short-lived credentials limit how long a leaked secret can be abused, though scope, audience, issuer, subject, and permissions still require tight verification.

For workload federation:

- Trust only verified issuers.
- Constrain subject/repository/branch/environment or workload attributes to match purpose.
- Validate audience and token lifetime.
- Never let all workloads share one broad trust condition.
- Review who can modify federation configurations or identity providers.
- Audit trust relationship changes.

### 6.2. Long-lived API keys and access keys

If a platform or integration forces static keys:

- Bind the key to one specific identity and workload.
- Store in a secret manager; never commit to repositories or images.
- Constrain permissions and API scopes.
- Maintain owner, creation date, review date, and rotation/revocation processes.
- Monitor `last-used`, usage sources, and anomalous activities.
- Never leak tokens/keys into shell history, debug output, or CI logs.
- Revoke old keys after confirming clients migrated to new credentials.

Never record credential values inside cloud inventories or audit reports. Use key IDs, fingerprints, secret references, and statuses.

### 6.3. Token scope and audience

A token valid in signature or issuer is not necessarily valid for the API being called. Resource servers must check issuer, audience, expiry, not-before, signature/key rotation, and permissions/scopes. A token issued for one API must not be accepted by another API merely because the same identity provider issued both.

For JWTs, never merely decode payloads and trust claims. Verify signatures with trusted keys and validate claims per contract. For opaque tokens, use introspection or provider-prescribed verification mechanisms. Avoid accepting tokens lacking explicit audiences or scopes when the system expects them.

## 7. Protecting management APIs and administrative interfaces

Management APIs can create or alter resources, IAM, networks, secrets, and logging. APIs require multi-layered protection:

- Strong authentication and complete token verification.
- Authorization by action, resource, scope, and conditions.
- Administrative access source controls where supported by the platform, without substituting IP allowlists for identity.
- TLS and certificate validation.
- Appropriate API rate limits, quotas, request sizes, and timeouts.
- Audit events for critical successes and failures.
- Rejecting invalid requests, legacy API versions, or unsupported management fields.
- Separating public workload APIs from management APIs when products offer that choice.
- Protecting metadata, discovery, and debug endpoints against unnecessary information disclosure.

Not all management APIs can be restricted behind private networks; many control plane APIs are public provider services protected by IAM/tokens. In such cases, safeguard identities, access conditions, device posture, federation trusts, and auditing. Where private endpoints or private service access exist, evaluate corresponding DNS, routes, and network access permissions.

### 7.1. Consoles and administrative sessions

Consoles typically rely on session cookies and browser sessions. Enforce MFA, appropriate session timeouts, re-authentication for sensitive actions, device policies, secure cookies, and hardened administrative browsers. Avoid using administrative browser profiles for general web browsing or installing unapproved extensions.

Session management must cover sign-out, session revocation upon staff departure, anomalous sign-in detection, and protecting account recovery flows. An active administrative session may suffice to invoke numerous APIs without re-entering passwords.

## 8. Policies, guardrails, and protective configurations

Cloud control planes enable defining policies across multiple levels. Policies can block public IP creation, restrict regions, forbid service account keys, mandate encryption, limit external sharing, or govern resource creation.

Example guardrails:

- Allow deployments only into approved regions.
- Block public access on buckets containing internal data.
- Restrict creation of long-lived service account keys.
- Mandate audit enablement or log exports.
- Restrict public IPs and management ports.
- Enforce standard encryption keys or TLS profiles.
- Restrict external principals outside the organization.
- Prevent deleting or altering log sinks and critical security controls.
- Mandate labels/owners on new projects or resources.

### 8.1. Policy inheritance and exceptions

Policies can apply at organization, folder, account, subscription, project, or resource levels. Understand inheritance rules, deny/allow precedence, conditions, and exceptions for each provider. Lower-level policies cannot necessarily relax higher-level policies.

Exceptions need an owner, rationale, resource scope, expiration date, and compensating controls. Never create broad exceptions merely to unblock one workload; prefer resource- or service-specific exceptions.

### 8.2. Policy drift

Drift occurs when actual configurations diverge from baselines or IaC. Drift can stem from console edits, external automation, emergency changes, or provider default changes. Periodically compare effective policies against desired state, classify changes, and remediate by risk level.

Do not automatically revert all drift without verifying root causes; a change might be a valid emergency fix. However, drift in IAM, public exposure, logging, or key policies must be detected rapidly and audited.

## 9. Control plane change management

Control plane modifications can create wide impact, so change workflows must differentiate routine, privileged, and destructive operations.

A change management workflow:

1. Define purpose, target resources, and impact scope.
2. Check dependencies, trust relationships, and related data.
3. Generate reviewable plans/diffs before applying.
4. Assess required permissions and use a dedicated identity for changes.
5. Require approvals or separation of duties for high-risk changes.
6. Execute during appropriate change windows with rollback or recovery plans.
7. Verify post-change state and confirm security controls remain active.
8. Record audits, tickets, approvers, and outcomes.
9. Update inventories, diagrams, and IaC to reflect the new state.

High-risk changes typically include: granting Owner/Admin rights, modifying trust policies, altering public exposure, disabling logging, changing KMS key policies, deleting backups, altering routes/eBGP/VPNs, editing production DNS, or deleting critical resources. These require impact analysis and approval per organizational policy.

## 10. IaC and automation as part of the control plane

Infrastructure as Code (IaC) and automated pipelines call control-plane APIs to create or edit resources. They form a control path capable of extending permissions across multiple environments. If runners, state files, provider credentials, or shared modules are compromised, attackers can execute large-scale modifications.

Controls:

- Use dedicated identities per pipeline, repository, and environment.
- Prefer OIDC/workload federation or short-lived credentials.
- Constrain permissions by resource and action; separate plan, apply, IAM admin, and production deployment.
- Review plans/diffs before applying sensitive changes.
- Enforce branch protections, code reviews, and mandatory approvals for production.
- Pin provider/module versions and verify module sources.
- Protect IaC state backends with IAM, encryption, versioning, and auditing.
- Never store secrets in plaintext variables or state when appropriate secret references exist.
- Use policy-as-code to block public exposure, broad permissions, and non-compliant settings.
- Detect drift between live cloud and IaC.
- Record commits, pipeline run IDs, identities, approvals, and deployment outcomes.

Do not assume all changes flow through IaC by default. Consoles, service APIs, auto-remediation, and managed services can alter state. Reconcile inventories from the cloud control plane against repositories.

## 11. Service agents and automated platform permissions

Managed services may create service agents or service principals to execute tasks on users' behalf, such as reading artifacts, writing logs, managing networks, or accessing storage. These identities sometimes carry broad permissions by service design.

When reviewing:

- Identify which service agents exist and which service owns them.
- Inspect automatically granted permissions and resource scopes.
- Never delete or strip service agent permissions based solely on unfamiliar names; verify dependencies first.
- Check who can impersonate or alter permissions of service agents.
- Review service agents belonging to unused APIs and deleted resources.
- Capture service agent activities in audit logs when supported by the platform.
- Separate service agents per project/account if architecture permits.

An over-privileged service agent or one subject to unintended impersonation can become a privilege expansion path. Still, certain platform permissions are essential for managed services to function; rely on provider documentation and usage evidence.

## 12. Protecting audit logs and configuration history

The control plane must leave evidence of who performed which operation, when, on which resource, and with what result. If attackers can alter or erase logs alongside configurations, investigations become far harder.

### 12.1. Event types to capture

- Sign-ins, MFA, session changes, and administrative auth method changes.
- Creating, deleting, moving, or suspending projects/accounts/subscriptions/resources.
- Adding/removing IAM bindings, roles, groups, service accounts, federation trusts, and credentials.
- Changing firewalls, routes, DNS, load balancers, public endpoints, and egress policies.
- Enabling/disabling APIs, services, features, and regions.
- Reading/writing secrets and using/rotating/disabling/destroying KMS keys per service audit capabilities.
- Modifying bucket/database policies, backups, snapshots, exports, and retention.
- Changing logging, alerts, security posture, and policy exceptions.
- Changing billing, quotas, budgets, and resource limits.
- Operations from CLI/SDK, IaC pipelines, console, and automation services.

### 12.2. Protecting log integrity

- Ship critical audit logs to a dedicated security/logging account or project.
- Separate permissions for generating logs, reading logs, changing sinks, altering retention, and deleting logs.
- Use storage retention locks/immutability where appropriate for legal and operational requirements.
- Monitor changes to log configurations and export destinations.
- Synchronize clocks and record principal, source, request ID, resource ID, and result.
- Restrict admin permissions capable of deleting both resources and evidence.
- Verify log coverage per service; data access logs may require explicit enablement.
- Protect log exports, SIEM connectors, and integration credentials.

Not every service logs every operation or data read by default. Verify audit log types, activation state, retention, costs, and limits for each service. Never log secret values, private keys, tokens, or sensitive request bodies without explicit requirements and special controls.

## 13. Detecting anomalous control plane activity

A single event may be legitimate operational work. Correlate principal, time, source, operation type, resource, change schedule, and prior behavior to identify anomalies.

Signals to monitor:

- Admin accounts signing in from unseen devices, locations, or auth methods.
- MFA disabled, reset, bypassed, or unusual new methods enrolled.
- New access keys, service account keys, or federation trusts created.
- Admin roles, wildcard permissions, or impersonation rights granted.
- New projects/accounts/subscriptions, public endpoints, or workloads created out of process.
- Firewalls/routes/DNS edited to expose internal services.
- Audits disabled, sinks deleted, retention lowered, or alerts altered.
- KMS policies modified, keys disabled, or key destruction scheduled.
- Snapshots/exports created or data copied to other regions.
- Resources created in unused regions or abnormal quota increases.
- Pipelines deploying from out-of-baseline branches, runners, identities, or artifacts.
- Organization policies, SCPs, management group policies, or guardrails altered.
- High bursts of admin API calls or authorization errors.

Maintain baselines per identity and workload type. For instance, a deployment pipeline typically updates one group of resources during release windows; if the pipeline begins granting IAM roles or creating access keys, that behavioral shift warrants investigation.

## 14. Common control plane attack paths

### 14.1. Phished admin account

An attacker steals an administrator's session or credentials, then uses the console/API to create new identities, grant permissions, and alter logging. If the admin holds organization-wide rights without just-in-time access, impact can span multiple projects or accounts.

Mitigate using phishing-resistant MFA, device posture, session protection, temporary admin privileges, approvals for sensitive changes, independent auditing, and rapid session revocation workflows.

### 14.2. Over-privileged CI/CD identity

A pipeline uses one service principal with admin permissions across both development and production. An attacker alters a workflow or compromises a runner to call management APIs, spin up workloads, and exfiltrate data.

Mitigate using separate identities per repository/environment, short-lived federation tokens, branch protection, plan approvals, resource/action restrictions, and separating deployment from IAM administration.

### 14.3. Runtime workload with control plane access

An exploited application retrieves tokens from a managed identity or metadata service. If the runtime identity holds permissions to edit firewalls, assign roles, or mint credentials, an attacker turns a data plane bug into control plane compromise.

Mitigate by separating runtime identities from deployment identities, never granting admin privileges to applications, constraining token audiences/scopes, and monitoring management API calls originating from workloads.

### 14.4. Disabled policies or audits

A high-privilege principal alters organization policies, disables auditing, or deletes log sinks before creating public resources. If logs and policies sit inside an admin scope controllable by that principal, the attacker can conceal actions.

Mitigate by separating security/logging accounts, enforcing high-level deny/guardrails, restricting audit modification rights, alerting out-of-band, and reviewing all policy/logging changes.

### 14.5. Overly broad federation trust

A trust policy accepting tokens from an overly broad issuer or repository can let unintended workloads obtain cloud credentials. If that identity holds administrative rights, a change in an external CI system becomes an entry path into the control plane.

Mitigate by constraining issuer, subject, audience, branch, environment, and claims; protecting federation configs; and inspecting token exchange events.

## 15. Control plane incident response

When control plane compromise is suspected, prioritize stopping unauthorized changes and preserving evidence.

Response workflow:

1. Identify suspected principals, tokens/sessions, APIs, resources, and timeframe.
2. Gather audit logs, identity logs, pipeline logs, configuration history, and network telemetry from independent storage.
3. Revoke affected sessions/tokens/keys; disable identities or trust relationships per procedure as needed.
4. Block or restrict suspicious administrative privileges in coordination with owners to avoid breaking services.
5. Inspect changes to IAM, service accounts, federation, firewalls, routes, public exposure, secrets, KMS, backups, and logging.
6. Identify newly created resources, accessed/exported data, and access paths persisting after credential revocation.
7. Restore configurations from verified sources, IaC, or clean backups; never blindly apply unverified state.
8. Inspect workloads, images, pipelines, and runtime identities for implants or tampering.
9. Verify audits, alerts, and guardrails are active again.
10. Update inventories, attack paths, owners, and preventive controls.

Revoking one key is insufficient if the attacker created secondary identities, added new credentials, or altered trust policies. Hunt for persistence mechanisms and permissions granted during the compromise window.

## 16. Cloud control plane inventory

A control plane inventory must link identities, APIs, policies, resources, and audit evidence:

| Field | Content to record |
|---|---|
| Control plane ID | Platform/tenant/organization/account/project identifier |
| Provider and hierarchy | Provider, organization, OU, folder, subscription, and related projects |
| Management endpoints | Console, API endpoints, CLI/SDK paths, and private/public access models |
| Identity provider | SSO, IdP, federation issuers, and trust configurations |
| Privileged principals | Admins, operators, service principals, service accounts, service agents, and break-glass |
| Roles/permissions | Roles, scopes, conditions, inherited bindings, and special privileges |
| Credential model | MFA, sessions, token lifetimes, federation, key IDs, and secret references |
| API/service inventory | Enabled APIs, service agents, versions, and owners |
| Policy/guardrails | IAM, organization policies, SCPs, Azure Policy, exceptions, and inheritance |
| Change paths | Console, CLI, IaC, CI/CD, automation, and approval workflows |
| Critical resources | IAM, networking, KMS, secrets, logging, backups, billing, and public endpoints |
| Audit coverage | Admin events, data access, identity events, log sinks, retention, and access controls |
| Network boundary | Admin access paths, private endpoints, egress, and direct access constraints |
| Recovery | Break-glass, rollbacks, backups, key recovery, and incident owners |
| Evidence/review | Config references, audit samples, test results, owners, and review dates |

The inventory never stores tokens, private keys, or secret values. Use identity IDs, key fingerprints, secret references, policy versions, and links to authoritative management systems.

## 17. Control plane protection baseline

Baselines should match the provider and sensitivity level, starting from these domains:

| Domain | Recommended baseline |
|---|---|
| Human access | SSO, phishing-resistant MFA for admins, device policies, and session timeouts |
| Privileged access | Least privilege, JIT/PIM where available, approvals, and separation of duties |
| Break-glass | Independently protected credentials, bounded rights, alerts, and periodic tests |
| Automation | Dedicated identities per pipeline/workload, federation, and short-lived tokens |
| Management APIs | Token validation, scopes/audiences, TLS, authorization, and auditing |
| Policies | High-level guardrails, time-bounded exceptions, and policy drift detection |
| Change management | Plans/diffs, reviews, approvals, rollbacks, and evidence |
| Secrets/keys | Secret managers, separated key admins, rotation, and access auditing |
| Logging | Independent audit exports, retention, restricted delete rights, and out-of-band alerts |
| Networking | Restricted admin paths, private endpoints where appropriate, egress controls, and origin constraints |
| IaC/CI/CD | Branch protections, artifact provenance, state protection, and bounded identities |
| Monitoring | Alerts for IAM, logging, keys, networks, public exposure, and resource creation |
| Recovery | Credential revocation, policy restoration, and persistence verification procedures |

Baselines should be deployed via policy-as-code, configuration management, or automated workflows. Exceptions require an owner, rationale, scope, expiration date, and compensating controls.

## 18. Controlled control plane review process

A review can follow these steps:

1. **Confirm scope:** identify tenants/organizations/accounts/subscriptions/projects, control APIs, consoles, identity providers, and environments.
2. **Map governance:** connect admins, IdPs, management APIs, automation, policy engines, resource managers, and audit sinks.
3. **Inventory principals:** users, groups, service identities, federation, service agents, and break-glass accounts.
4. **Assess effective permissions:** inspect direct roles, inherited permissions, resource policies, impersonation, and token scopes.
5. **Inspect credentials:** MFA, sessions, static keys, federation claims, token lifetimes, secret storage, and rotation.
6. **Inspect API exposure:** management endpoints, network paths, TLS, private access, and authorization.
7. **Inspect guardrails:** high-level policies, exceptions, deny/allow behavior, and drift.
8. **Inspect change paths:** console, CLI, IaC, pipelines, approvals, and runner permissions.
9. **Inspect audit integrity:** coverage, sinks, retention, access, exports, and detection of log disabling.
10. **Model attack paths:** credential → management API → IAM/policy → resources/networks/data/logs.
11. **Prioritize remediation:** address privileged identities, broad federation, audit tampering, runtime-to-control-plane paths, and public management paths.
12. **Re-verify:** check effective access and resource states post-change; update inventories and evidence.

Prioritize metadata-reading operations, policy analyzers, and audit reviews. Perform active test changes only in authorized environments; never self-grant privileges, spin up resources, disable logs, or edit production policies without approval and a rollback plan.

## 19. Example: separating deployment privileges from runtime privileges

A team runs an application in the cloud. Initially, the same service account is used in the deployment pipeline and attached to production workloads. The service account holds permissions to create VMs, edit IAM, read secrets, and access databases so the pipeline can complete every step automatically.

A review shows that if the runtime app is exploited, an attacker can use that same identity to call control-plane APIs to alter IAM or create new resources. If the pipeline is compromised, an attacker can also access production data using runtime permissions.

Improved design:

- Create a dedicated deployment identity for the pipeline and a dedicated runtime identity for the application.
- Deployment identity holds permissions only to update the required resource group; privileged IAM or network changes require separate approvals.
- Use CI provider federation conditioned on specific repository, branch, and environment; tokens have short lifetimes.
- Runtime identity holds read/write permissions only for application data needed, with zero permissions to create resources or modify policies.
- Separate secrets for deployment and runtime; never share credentials across the two planes.
- Enable auditing for management APIs and data access; ship critical logs to a dedicated security project.
- Alert when the runtime identity calls management APIs or the pipeline identity accesses application data outside baseline.
- Periodically review effective permissions and remove unneeded identities/permissions.

After separation, runtime compromise no longer implicitly grants infrastructure deployment rights. Pipeline compromise remains a significant risk, yet permission scopes and direct data access are far more tightly bounded.

## 20. Testing and verification checklist

Execute in a test tenant/project or via approved read operations:

| Case | Expected outcome |
|---|---|
| Admin signs in without policy-required MFA | Prompted for MFA or blocked |
| Operator needs to deploy a service | Lacks rights to alter org policies or full IAM |
| Runtime identity calls resource creation API | Denied if outside permitted functionality |
| Pipeline identity accesses production data | Denied if unneeded for deployment |
| Federation token from out-of-allowlist branch/repo | Cannot exchange for cloud credentials |
| Token with wrong audience/scope | Management API rejects |
| Principal attempts to impersonate admin identity | Denied with audit event generated |
| IAM/public exposure/log sink modifications | Trigger approvals/audits/alerts per policy |
| Disabling auditing or reducing retention | Prevented or triggers independent alert |
| Policy drift relative to baseline | Detected and assigned to owner for remediation |
| Direct management endpoint access from unauthorized network | Blocked per access model |
| Break-glass identity exercised | Alerted, audited, and reviewed post-event |
| Static key lacking owner/`last-used` | Detected and handled per lifecycle |
| New resource created outside IaC | Detected via cloud inventory/audits |
| Logs containing credentials or secrets | Never logged; redaction verified |
| Recovery after credential compromise | Sessions/keys/trusts and persistence fully reviewed |

Record principal ID, API/action, resource ID, policy version, request ID, timestamp, and outcome. Never store tokens, private keys, or sensitive data in reports. Test legitimate operations too so guardrails do not block required business workflows.

## 21. Common mistakes

- **Treating the control plane as only the web console:** CLI, SDK, APIs, IaC, federation, and service agents can all modify resources.
- **Sharing one identity for deployment and runtime:** turns compromise in one plane into permissions in the other.
- **Granting broad admin rights to automation:** a single compromised pipeline can affect multiple projects/accounts.
- **Requiring MFA only for normal users:** admins and break-glass accounts also need strong auth and secure recovery workflows.
- **Trusting tokens solely by valid signature:** must still check issuer, audience, expiry, scopes, and permissions.
- **Assuming private networks are enough:** many management APIs are public services protected by IAM; internal workloads can also be compromised.
- **Overlooking inherited permissions:** organization/folder/OU policies can grant broader permissions than expected.
- **Leaving federation trusts uncontrolled:** overly broad issuers/subjects can let unintended workloads mint credentials.
- **Granting runtime identities IAM or firewall modification rights:** opens paths from app bugs to control plane takeover.
- **Letting the same admin alter both resources and audits:** attackers can erase traces after modifying configurations.
- **Treating IaC as the sole state source:** consoles and external automation create drift.
- **Not monitoring service agents:** automated managed-service permissions can be altered or abused.
- **Revoking one key while missing persistence:** attackers may have created new identities, tokens, or trusts.
- **Applying guardrails without managing exceptions:** exceptions linger indefinitely and erode baselines.
- **Never testing recovery:** break-glass or rollback procedures may fail during real incidents.

## 22. Self-check

1. How does the control plane differ from the data plane in purpose and impact?
2. Why can the control plane create a larger blast radius than a single application endpoint?
3. Which identities can invoke management APIs and why must they be classified?
4. Why should deployment identities be separated from runtime identities?
5. Which claims and permissions still require verification on a token with a valid signature?
6. How can policy inheritance and exceptions weaken guardrails?
7. How do IaC/CI/CD become control paths and which components require protection?
8. Why must audit logs be shipped to an independent administrative scope?
9. When control plane compromise is suspected, why is revoking a single credential insufficient?
10. Which entities must a control plane inventory connect to map attack paths from identity to resources?

When you can answer these questions, you can inventory the control plane from console, APIs, and identities through policies, automation, and audits; distinguish control permissions from data-processing permissions; constrain privileged rights; and detect changes capable of expanding breach scope. Protecting the cloud control plane requires managing identities, credentials, policies, changes, and evidence across the entire lifecycle of every cloud resource.
