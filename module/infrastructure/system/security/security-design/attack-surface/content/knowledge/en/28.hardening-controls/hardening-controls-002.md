# Deny by Default

## Lesson Objectives

After this lesson, you can explain the deny by default principle; identify where default-deny controls should be applied across network, identity, application, data, cloud, and container layers; design allow rules with clear scope; manage exceptions with owners and expiration dates; and deploy policies safely through testing, staged rollout, and monitoring. You will also know how to avoid common mistakes such as wildcard allows, implicit trust, policy shadowing, fail-open behavior, and indefinite exceptions.

## 1. What Is Deny by Default?

**Deny by default** is a design principle in which a request, connection, action, or access attempt is denied unless an explicit rule permits it.

Instead of assuming everything is permitted unless blocked, the system starts from a state of zero permissions. An action is executed only when policy confirms that the actor, resource, operation, and context satisfy the conditions.

Examples:

- Firewalls block all inbound traffic, then open only required listeners.
- Services allow only specific workload identities to call APIs.
- API routes require explicit authentication and authorization.
- Database queries return only rows belonging to a verified tenant.
- Kubernetes NetworkPolicies block traffic between pods except for declared flows.
- Cloud IAM grants only required actions on specific resources.
- Object storage is not public except for approved objects or access paths.
- CI/CD pipelines allow deployments only from branches, artifacts, and identities that meet policy.

Deny by default does not mean blocking all activity unconditionally. It requires every opened permission to have a purpose, scope, owner, and verification evidence.

## 2. Why Is Deny by Default Needed?

Systems change continuously: new routes, new services, new tenants, new ports, new plugins, or new identities can appear. If the default is allow, each new component may automatically open additional access paths without review.

Deny by default helps:

- Reduce accidental access caused by missing or misconfigured settings.
- Prevent new routes, ports, API methods, or resources from being unintentionally exposed.
- Limit lateral movement when a workload is compromised.
- Reduce the blast radius of exposed credentials or service identities.
- Protect tenant boundaries and object ownership.
- Clarify legitimate communication flows between services.
- Discover new dependencies when traffic is denied.
- Produce policies that are easier to audit and review per change.

An explicit allow rule helps answer who can call what, on which resource, from where, during what timeframe, and for what reason. If the system cannot determine this, the request should be denied or routed through an exception process.

## 3. Deny by Default and Least Privilege

The two principles complement each other:

- **Deny by default:** no permission unless explicitly granted.
- **Least privilege:** when granting permission, grant only the minimum necessary.

For example, a worker needs to read objects in the current tenant's import bucket. Deny by default blocks all undeclared bucket access; least privilege restricts the worker to the required prefix, actions, and tenant. Enabling a `storage:*` rule for the entire account would not satisfy least privilege even though the policy is explicit.

For identity, network, and data access, define scope by:

- Principal or source identity.
- Target resource/service.
- Action or protocol.
- Tenant/environment/account.
- Context such as MFA, network zone, or time.
- Expiration and revocation conditions.

## 4. Scope of Application

Deny by default must be applied across multiple layers, because any single layer can be bypassed or misconfigured.

| Layer | Default Deny | Example Allow Rule |
|---|---|---|
| Network ingress | Accept no new connections | HTTPS from approved load balancer |
| Network egress | Do not call arbitrary destinations | Required DNS, IdP, and partner APIs |
| Identity/IAM | No permissions | Role reading a specific bucket or queue |
| Application route | Protected routes deny anonymous requests | User with scope calling a specific operation |
| Object/data | Do not read/modify out-of-scope objects | Owner/member accessing resource in the right tenant |
| Storage | No public access | Service identity reading a specific prefix |
| Container/cluster | Pods do not freely communicate across all namespaces | Service A calling Service B on required port |
| CI/CD | Do not deploy from untrusted sources | Protected branch and verified artifact |
| Admin/operations | No standing privileged sessions | JIT access with approval and expiry |

Do not apply this only at the perimeter. A request that passes through a gateway still needs authorization at the receiving service and data layer.

## 5. Deny by Default in Networking

Network policies control who can connect to listeners and services.

### 5.1. Inbound

Block new inbound connections by default, then open only the required listeners:

- Specific source ranges or security groups.
- Specific destination IP/service and port.
- Required protocol.
- Appropriate environment and trust zone.
- Stateful return traffic according to firewall semantics.

Do not open `0.0.0.0/0` or an entire internal CIDR simply because a service is not working. Identify required flows from dependency inventories and logs, then create narrow rules.

### 5.2. Outbound

Egress is often left open because applications call many dependencies. However, unrestricted egress can allow a compromised workload to reach command-and-control servers, metadata services, or exfiltrate data.

Identify:

- DNS resolvers and time services.
- Identity provider/token endpoints.
- Databases, queues, object storage, and internal APIs.
- Third-party APIs and vendor endpoints.
- Package/artifact registries in build environments.
- Telemetry/monitoring collectors.

Allow only required destinations, ports, and protocols. For domain-based allowlists, evaluate DNS rebinding, wildcard domains, proxy bypasses, and changing destination IPs.

### 5.3. Rule ordering and implicit allow

A firewall may have rule priorities, default actions, or stateful behavior. Review the entire effective policy to detect broad allow rules shadowing deny rules or new rules that never apply. Verify security groups, network ACLs, route tables, load balancers, and host firewalls alike.

## 6. Deny by Default in Identity and IAM

Identity policies must deny actions not explicitly granted.

Principles:

- Do not grant permissions solely because a principal is inside an internal network.
- Separate human identities, workload identities, and service identities.
- Grant permissions by specific resource/action rather than broad wildcards.
- Use task-based and time-bound roles.
- Restrict assume-role/delegation and cross-account trusts.
- Separate read, write, delete, export, admin, and deploy permissions.
- Require MFA/step-up for privileged actions.
- Revoke permissions when a user, service, or tenant no longer needs them.

### 6.1. Policy evaluation

Understand the policy engine's semantics: explicit deny, explicit allow, implicit deny, inheritance, resource policies, and organization-level guardrails. An explicit allow in one policy can be overridden by an explicit deny in another; ordering and precedence must be verified per platform.

Do not assume all policy engines process deny/allow identically. Use test cases and the platform's policy simulator if available.

### 6.2. Wildcards and privilege expansion

Patterns like `*`, `resource=*`, `principal=*`, or broad action groups can expand permissions unintentionally. If wildcards are needed, constrain them by resource prefix, conditions, account, tenant, or tag; record the justification and owner.

### 6.3. Break-glass

Emergency access is a controlled exception, not an indefinite bypass. Require approval or an incident process, MFA, short duration, independent auditing, and post-incident review. Break-glass credentials must be stored securely and tested periodically.

## 7. Deny by Default in Applications and APIs

New routes should be denied until an access class and policy are declared.

Design:

- Protected router groups require authentication middleware.
- Public routes are explicitly declared in an allowlist.
- Routes lacking policy or with invalid metadata are rejected.
- Authorization checks action, object, field, and tenant.
- Unsupported HTTP methods are rejected.
- Fallback routes must not turn unknown requests into public handlers.
- Internal APIs also require workload identity and permissions.
- Debug/admin endpoints have separate policies.

Do not check login alone. An authenticated principal still requires permission on the specific resource.

### 7.1. Fail closed

If the authentication service, policy engine, or a required dependency is unavailable, sensitive routes must not automatically allow requests through. Return a temporary error or fail over to a verified backup policy service. Never turn an error into an anonymous allow.

### 7.2. Public endpoints

Public endpoints need clear justification, minimal data scope, rate limits, and an owner. Public health checks should return only necessary status information. Public does not mean no input validation or abuse controls are needed.

## 8. Deny by Default in Data Access

The data layer must restrict records, fields, and operations according to the verified principal.

Controls:

- Queries include tenant predicates or appropriate row-level security.
- Object IDs do not replace ownership checks.
- DTO/field allowlists for updates.
- Export and bulk operations have separate permissions.
- Cache keys are partitioned by tenant/principal/access scope.
- File/object storage allows only necessary identities and prefixes.
- Search queries, aggregations, and reports enforce tenant filters server-side.
- Backups and restores have separate roles.

Do not use UI filters or client-supplied tenant IDs as security boundaries. Data access must be enforced at the server/database/storage layer.

## 9. Deny by Default in Kubernetes and Containers

Kubernetes has multiple policy layers:

- NetworkPolicy for ingress/egress between pods.
- RBAC for API resources/verbs/namespaces.
- Pod Security Standards/admission policies for workload configuration.
- Service accounts and workload identities.
- Admission control for image registries, signatures, privileges, and `securityContext`.
- Secret access and volume mount policies.

Measures:

- Namespaces have no default traffic beyond required flows when the CNI supports NetworkPolicy.
- Dedicated service accounts per workload; avoid token automounting if unneeded.
- RBAC grants only specific verbs/resources.
- Do not grant all developers `pods/exec`, `secrets`, `roles`, or `cluster-admin`.
- Block privileged containers, `hostPath`, `hostNetwork`, and `hostPID` outside exceptions.
- Allow only images from approved registries with appropriate digests/signatures.
- Admission policies reject manifests lacking mandatory security contexts.

Note: NetworkPolicy semantics depend on the CNI and default behavior. Verify actual enforcement; the existence of a policy object does not prove traffic is blocked.

## 10. Deny by Default in Cloud Resources

Cloud environments contain multiple control planes and resource policies.

Controls:

- Public access blocks for storage/databases/services when public exposure is not needed.
- IAM permission boundaries and organization policies.
- Security groups/firewalls blocking unnecessary ingress/egress by default.
- Private endpoints and service identities instead of broad static keys.
- Resource policies trusting only required principals/accounts.
- KMS key policies separating encrypt/decrypt/admin permissions.
- Secret manager policies restricting reads and rotation.
- Cross-account trusts including audience/conditions and external IDs when appropriate.
- Auditing for policy changes and public exposure.

Do not rely on a single "private" setting. Public access can emerge through resource policies, CDNs, signed URLs, service endpoints, or role assumption.

## 11. Deny by Default in CI/CD and Supply Chain

Pipelines must reject sources, artifacts, and deployments that do not satisfy trust policies.

- Trigger privileged workflows only from allowed protected branches/refs.
- Forks/untrusted pull requests receive neither secrets nor write tokens.
- Runners have only required permissions and are isolated.
- Dependencies/actions/images must come from approved sources and pin versions/digests.
- Artifacts require provenance/signatures per policy.
- Deployments accept only verified artifacts and appropriate environment approvals.
- Production credentials are issued only to authorized deploy identities.
- Do not allow developers or build jobs to arbitrarily assume production admin roles.

A workflow without an explicit allow condition must be blocked before accessing secrets or production environments.

## 12. Policy-as-Code and Rule Design

Policy-as-code enables reviewing and testing default-deny behavior in version control.

A policy rule should describe:

- Subject/principal.
- Action/operation.
- Resource and scope.
- Context/conditions.
- Default decision.
- Owner, purpose, and expiry if it is an exception.
- Allow and deny test cases.

Conceptual logic example:

```text
default decision = DENY

ALLOW only when:
  principal is an approved service identity
  AND action is "orders:read"
  AND resource.tenant_id matches verified tenant context
  AND environment is production
```

This is illustrative pseudocode, not the syntax of a specific policy engine. Verify actual semantics and ensure default deny is enforced at the enforcement point.

### 12.1. Explicit deny and implicit deny

Implicit deny occurs when no allow rule matches. Explicit deny is an explicit refusal rule. Some platforms give explicit deny higher precedence than allow; others have distinct semantics. Document precedence, inheritance, and policy combination to avoid unexpected outcomes.

### 12.2. Rule scope

Overly broad rules defeat default deny. Use specific resource tags/ARNs/paths, namespaces, tenants, actions, and conditions. Avoid `allow all` exceptions to resolve a narrow integration issue.

## 13. Exceptions and Allowlists

Some flows require special permissions. Exceptions must be controlled and revocable.

An exception record should include:

- Owner and approver.
- Business/technical purpose.
- Principal, source, destination, action, and resource.
- Environment/tenant scope.
- Compensating controls.
- Start date and expiry.
- Required logging/monitoring.
- Plan for removal or re-review.

Principles:

- Do not create wildcard exceptions if they can be scoped.
- Do not use shared credentials without an owner.
- Auto-expire whenever possible.
- Review exceptions periodically.
- Log audit events when exceptions are created, modified, or renewed.
- Deny requests if an exception has expired or lacks an identifiable owner.

## 14. Safe Rollout and Avoiding Disruption

Transitioning to default deny can disrupt legitimate dependencies if the inventory is incomplete.

Rollout process:

1. Inventory flows and owners.
2. Collect baseline telemetry over a representative period.
3. Build an initial allowlist from verified dependencies.
4. Run policies in audit/shadow mode if supported by the platform.
5. Compare denied candidates against business flows and confirm with owners.
6. Roll out as a canary by service/namespace/account.
7. Monitor errors, latency, queue backlogs, and business metrics.
8. Expand gradually after tests pass.
9. Maintain a rollback plan and accountable owner.
10. Switch to full enforcement and continue reviewing exceptions.

Do not let shadow mode become a permanent state. Set a deadline, metrics, and owner for turning on enforcement.

## 15. Dependency Discovery Before Denying

Data sources for identifying legitimate flows:

- Application traces and service maps.
- Network flow logs and firewall logs.
- DNS query logs and egress telemetry.
- API gateway/access logs.
- IAM access analyzers or policy simulation.
- Kubernetes service graphs and CNI telemetry.
- Queue/topic producer-consumer inventories.
- CI/CD workflows, artifact registries, and deployment records.
- Owner confirmations and architecture decision records.

Telemetry may miss rare flows, scheduled batch jobs, DR, or incident workflows. Combine logs with config/code and owner reviews; do not automatically allow every flow ever observed.

## 16. Failure Modes and Fail-Open Risks

Scenarios to verify:

- Policy service timeout causes the application to skip authorization.
- Firewall/controller loses connection and retains overly broad allow rules.
- Empty allowlist is interpreted as "allow all."
- Policy parse error leaves rules unloaded while the service keeps running.
- Stale cached policies continue to be used after revocation.
- Default routes or fallback handlers bypass enforcement.
- NetworkPolicy is unsupported by the CNI or uses wrong selectors.
- Emergency overrides do not auto-expire.
- Deployment rollback restores old debug/allow configurations.

Design sensitive operations to fail closed. If availability requires a degraded mode, explicitly define which endpoints/actions are permitted and restrict data/permissions; do not use a single catch-all fallback for every route.

## 17. Deny by Default and Service Discovery

Service discovery helps workloads locate dynamic endpoints, but it should not automatically grant communication permissions.

- Registration in a service catalog does not mean callers are permitted to invoke it.
- DNS resolution does not authenticate service identity.
- Service meshes need authorization policies in addition to mTLS when operation-level control is required.
- New services need an owner, identity, and explicit communication rules.
- Endpoint IP changes must not break identity/policy bindings.
- Stale service records need expiration and cleanup.

## 18. Monitoring and Auditing

Monitor:

- Denied requests by source, destination, principal, action, and reason.
- Spikes in denies after deployments or policy changes.
- New explicit allows, wildcards, and created/renewed exceptions.
- New public listeners, routes, or storage policies.
- IAM permission expansions and cross-account trust changes.
- NetworkPolicy/firewall rules deleted or changed to broad allows.
- Policy engine errors, fallbacks, and stale cache usage.
- Kubernetes exec/RBAC and admission policy violations.
- CI/CD deployment attempts from unauthorized sources/artifacts.

Logs need enough context for investigation without storing tokens, secrets, or sensitive payloads. Distinguish expected denied requests from policy breakage using owner, route, and release context.

## 19. Controlled Testing of Deny by Default

Testing must specify the environment, policy layer, principal, source/destination, action, and side effects. Use test identities and synthetic resources; avoid modifying production firewalls/IAM outside the change process.

Reference procedure:

1. **Confirm scope:** list network, IAM, API, database, cluster, cloud, and CI/CD policies.
2. **Verify baseline:** determine actual default actions and precedence.
3. **Test no-rule case:** requests without an allow rule must be denied.
4. **Test explicit allow:** approved flows operate within their scope.
5. **Test overbroad rules:** wildcards, wide source ranges, and out-of-allowlist actions are detected.
6. **Test identity:** wrong principals or missing permissions are denied.
7. **Test resource/tenant:** permissions in tenant A do not allow access to tenant B.
8. **Test fail closed:** policy service/agent failures in test do not let sensitive requests pass.
9. **Test exceptions:** expiry, owner, approval, and auditing are enforced.
10. **Test rollback:** configuration rollback does not reopen revoked rules.
11. **Test observability:** denied decisions and reason codes are logged safely.
12. **Retest:** verify enforcement across all relevant layers after rollout.

Do not use destructive commands or block all production traffic to prove default deny. Use canary services, test namespaces, policy simulators, and staged rollouts.

## 20. Recording Findings and Prioritizing Remediation

A finding should document the policy layer, default action, principal, resource, action, exception, evidence, owner, and impact.

| Finding | Potential Impact | Remediation |
|---|---|---|
| Default network allow | New services may receive unintended traffic | Inbound/egress deny and flow allowlists |
| API route missing auth metadata | New route becomes public | Protected default router and explicit public list |
| IAM wildcard | Privilege expansion and lateral movement | Scope actions/resources and review roles |
| Database query missing tenant scope | Cross-tenant data access | Server-side tenant context/RLS |
| Kubernetes namespace allow all | Pod pivoting between workloads | Default-deny NetworkPolicy and narrow RBAC |
| Cache/policy outage fails open | Authorization bypass during dependency failure | Fail closed or controlled fallback PDP |
| Non-expiring exception | Temporary access becomes permanent | Owner, approval, TTL, and auto-revoke |
| CI deploy from untrusted ref | Untrusted artifacts reach production | Protected refs, provenance, and deploy gates |

Prioritize based on exposure, privileges, assets, tenant scope, and pivot potential. A broad allow on a shared identity or network control plane can impact many services and requires early remediation.

## 21. Example: Default-Deny for a SaaS Platform

A SaaS platform has a public API gateway, multiple services in Kubernetes, a shared database, and queue workers. Previously, new namespaces could call many internal services by default; new API routes became accessible simply upon registration; and some service accounts had broad permissions.

The team implements:

- The application router requires authentication by default; public routes are declared separately.
- Dedicated service identities per workload; permissions are tied to operations and resources.
- Default-deny ingress/egress NetworkPolicies per namespace, then opening required flows.
- Database repositories always receive server-side tenant context and enforce tenant predicates.
- Queue producers/consumers have dedicated identities and topic permissions.
- CI/CD deploys only artifacts with provenance from protected pipelines.
- Support/incident exceptions require a ticket, approval, expiry, and audit.
- Policy tests check both no-rule cases and explicit allows.
- Staged rollout per namespace, monitoring denied flows before enforcement.

During rollout, the team discovers a worker needs DNS, queue, and object storage, but the initial allowlist omitted DNS egress. They confirm the dependency via flow logs and the owner, add a narrow rule, and continue the canary. Another service queries the database directly without going through the repository tenant filter; the team fixes data access before opening the flow. After rollout, requests lacking a rule are denied while legitimate flows continue operating.

## 22. Common Misconceptions

- **"Deny by default means blocking everything."** It requires explicit allows for legitimate flows.
- **"Firewall deny is enough."** IAM, APIs, data, and workload identities still require their own policies.
- **"Internal traffic is trusted."** Internal workloads can be compromised or misuse privileges.
- **"Logged-in users can call any route."** Authentication does not replace authorization.
- **"Wildcards save time."** Wildcards expand the blast radius and complicate auditing.
- **"No logs means the flow isn't needed."** Batch/DR/rare flows may not appear during the observation window.
- **"Shadow mode can stay forever."** Set a deadline and transition to enforcement.
- **"Fail open helps availability."** It can turn an outage into an authorization bypass.
- **"A NetworkPolicy object means traffic is blocked."** CNI enforcement and runtime tests are required.
- **"Exceptions can be left after an incident."** Exceptions need expirations and owners.
- **"Deny or policy caches are always fresh."** Invalidation/versioning and stale windows are needed.
- **"Default deny doesn't need monitoring."** Denied flows help uncover new dependencies and policy breakage.

## 23. Deny-by-Default Review Checklist

- [ ] Does each layer have an explicit default action verified at runtime?
- [ ] Are new rules/routes/roles prevented from automatically being allowed when policy is missing?
- [ ] Do inbound and outbound network flows have allowlists by source/destination/port?
- [ ] Do IAM/service identities enforce least privilege with no wildcards outside exceptions?
- [ ] Are application routes protected by default, with public routes explicitly declared?
- [ ] Is object/field/tenant authorization enforced at the data layer?
- [ ] Are storage, caches, queues, search, and exports clearly scoped?
- [ ] Do Kubernetes NetworkPolicy, RBAC, and admission control apply appropriate default-deny?
- [ ] Do cloud resource policies block unintended public/cross-account access?
- [ ] Does CI/CD reject untrusted sources/artifacts and require provenance/approvals?
- [ ] Are policy precedence, inheritance, and explicit/implicit deny clearly understood?
- [ ] Do exceptions have an owner, reason, approval, scope, compensating controls, and expiry?
- [ ] Does policy rollout include inventory, shadow/audit mode, canary, and a rollback plan?
- [ ] Is fail-closed applied to sensitive operations when policy dependencies fail?
- [ ] Are denied requests, policy changes, and wildcards audited/monitored?
- [ ] Do tests cover no-rule, explicit allow, wrong identity, cross-tenant, and outage cases?
- [ ] Does drift detection catch new allow rules or altered default actions?

## Conclusion

Deny by default establishes a safe baseline when the system lacks sufficient information to permit an action. This principle must be applied across networking, identity, APIs, data, cloud, containers, and CI/CD; every allow rule must have an explicit principal, action, resource, context, and owner. Combined with least privilege, time-bound exceptions, controlled rollouts, fail-closed behavior, and monitoring, organizations can reduce unintended access paths while maintaining required business workflows.
