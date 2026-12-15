# Operations API

## Learning Objectives

After this lesson, you will be able to:

- Explain Operations APIs and distinguish operational/administrative APIs from user-facing business APIs.
- Inventory endpoints, principals, resources, and privileged actions within the control plane.
- Design authentication and authorization for human operators, service accounts, and automation.
- Apply RBAC/ABAC, object-level authorization, separation of duties, and least privilege.
- Protect high-impact operations such as restart, deploy, credential rotation, policy changes, export, and delete.
- Design secure approval workflows, break-glass access, job execution, and idempotency.
- Reduce risks from network exposure, secret handling, API abuse, misconfigurations, and automation tokens.
- Build audit trails, monitoring, alerting, and incident response for administrative activities.
- Test Operations APIs within approved scope and verify controls prior to release.

## 1. What is an Operations API?

An **Operations API** is a programmatic interface that allows operators, automation systems, or administrative services to observe and modify the state of applications, infrastructure, and platforms. The API may provide capabilities to deploy, restart, scale, drain, rotate credentials, update configuration, manage users/roles, run jobs, export data, backup/restore, or handle incidents.

Operations APIs typically hold broader privileges than standard business APIs. A single administrative endpoint may alter the state of multiple services or resources, create credentials, open network access, or delete data. If accessed without authorization, the impact can extend beyond a single user account and affect an entire environment.

Operations APIs are part of the **admin and operations attack surface**. The scope to manage includes endpoints, gateways, identities, policies, automation tokens, approval workflows, job runners, audit logs, dashboards, and direct access paths to the control plane.

### 1.1. How Operations APIs differ from business APIs

| Aspect | Business API | Operations API |
|---|---|---|
| Callers | Users, customers, partners, apps | Operators, SREs, admins, automation |
| Purpose | Perform business functions | Manage, operate, and modify systems |
| Privileges | Usually scoped per user/object/tenant | Can affect multiple resources or environments |
| Impact | Specific data/business logic | Availability, configuration, identity, infrastructure |
| Additional controls | User authorization, rate limiting | MFA, privileged access, approval, audit, break-glass |

An endpoint does not become an Operations API merely because its URL contains `/admin`. Classification must be based on actual actions, callers, privilege scope, and real impact.

### 1.2. Examples of operational functions

- Reading service, deployment, queue, and health status.
- Creating, stopping, or rolling back deployments.
- Changing replica counts, feature flags, or runtime configurations.
- Restarting or draining workloads.
- Issuing, revoking, or rotating credentials.
- Managing roles, permissions, and service accounts.
- Running backup, restore, migration, or maintenance jobs.
- Exporting logs, reports, or investigative data.
- Managing firewalls, routes, gateways, or allowlists.
- Creating incident actions or triggering recovery procedures.

Each function needs an owner, authorization policy, impact scope, and audit evidence.

## 2. Operations API attack surface and trust boundaries

Administrative flows typically involve multiple components:

~~~text
Operator / Automation
        |
        v
Identity provider / workload identity
        |
        v
Admin gateway / private access
        |
        v
Operations API
        |
        +------> Authorization / approval
        |
        v
Job runner / controller
        |
        +------> Cloud / cluster control plane
        |
        +------> Database / storage / queue
        |
        v
Audit / logs / monitoring
~~~

### 2.1. Boundaries to identify

- Human operators and identity providers.
- Automation runners and token/credential providers.
- Internet/VPN/zero-trust access to the admin gateway.
- Gateway to Operations API.
- Operations API to authorization/approval services.
- API to job runners, controllers, or message queues.
- Runners to cloud, cluster, database, and storage control planes.
- Audit pipeline and log storage.
- Production, staging, development, and tenant boundaries.

### 2.2. Threat modeling

For each endpoint, answer:

- Who can call the endpoint?
- Does the endpoint read state or modify resources?
- Which resources is the principal allowed to operate on?
- Can target IDs, tenants, regions, or environments be passed from the client?
- How many services or users can the action affect?
- Does it require second-person approval or a change window?
- Can the request be replayed to repeat side effects?
- Is there a direct access path bypassing the gateway?
- Do logs record the actor, target, action, and outcome?
- When dependencies or policy services fail, does the API fail-open or fail-closed?

### 2.3. Assets to protect

- The control plane and Operations APIs.
- Admin identities, service accounts, and automation tokens.
- Signing keys, deployment credentials, and cloud roles.
- Runtime configurations, secrets, and policies.
- Deployment artifacts, container images, and migration scripts.
- Backups, snapshots, exports, and investigative data.
- Audit trails, approval records, and incident evidence.
- Availability and integrity of production workloads.

## 3. Endpoint inventory and action classification

Operations APIs cannot be protected if endpoints are only tracked informally in code or runbooks.

### 3.1. Endpoint categories

| Category | Examples | Impacts to assess |
|---|---|---|
| Read-only status | Health, metrics, deployment status | Topology or internal information disclosure |
| Configuration | Update config, feature flags | Changes to application behavior |
| Deployment | Deploy, rollback, restart, scale | Availability and integrity |
| Identity | Create users, roles, service accounts | System access privileges |
| Secret/certificate | Rotate, revoke, issue | Credentials and trust |
| Data operations | Export, backup, restore, purge | Confidentiality and data integrity |
| Network | Firewall, route, ingress, allowlist | Public exposure and lateral access |
| Job execution | Run tasks, migrations, maintenance | Privileged task execution |
| Incident response | Isolate, disable, recover | Broad impact during emergency situations |

### 3.2. Minimum endpoint inventory

Record for each endpoint:

- HTTP method, path, protocol, and API version.
- Technical owner and business owner.
- Environment and resource scope.
- Permitted human/service principals.
- Authentication and authorization mechanisms.
- Action and impact level.
- Inputs affecting target, command, or config.
- Approval, change ticket, and break-glass requirements.
- Idempotency/retry behavior.
- Rate limits, timeouts, and concurrency.
- Audit events and retention.
- Network exposure and bypass paths.

### 3.3. Classification by impact level

Actions can be classified as:

- **Read:** reading status or metadata.
- **Low-impact write:** reversible configuration changes with small scope.
- **Privileged change:** deployments, permission changes, network policies, or credentials.
- **Destructive/irreversible:** purges, deletes, overwriting restores, or changing trust roots.
- **Emergency action:** emergency operations with narrow scope and separate controls.

This classification helps determine appropriate authentication, approval, logging, and verification requirements.

## 4. Authentication for human operators

Operations APIs must verify the operator's identity before executing operations.

### 4.1. Central identity provider

Prefer integrating a centralized identity provider using organization-approved protocols and mechanisms, such as OIDC or SAML for human access. Avoid building separate password systems for individual admin endpoints unless necessary.

### 4.2. MFA and phishing-resistant authentication

For administrative privileges, require MFA commensurate with the risk level. For production operations or high privileges, prefer phishing-resistant methods such as passkeys/security keys where organizationally supported.

MFA does not replace authorization. A strongly authenticated operator is still only permitted to perform actions within their role and scope.

### 4.3. Session security

- Access tokens have appropriate lifetimes.
- Refresh tokens are protected and rotated per policy.
- Sessions enforce idle timeouts and absolute timeouts.
- Revoke sessions when accounts are locked or suspected of compromise.
- Validate token audience, issuer, signature, and expiration.
- Do not accept tokens from other environments or tenants.
- Protect cookies with `Secure`, `HttpOnly`, and `SameSite` when using browser sessions.

### 4.4. Step-up authentication

Certain actions may require re-authentication or step-up MFA, such as deleting backups, changing a CA, granting admin roles, or opening broad network rules. Step-up must be bound to the action and session context, be short-lived, and be audited.

## 5. Service identities and automation authentication

Automation typically runs non-interactively. Its credentials must be managed as privileged identities.

### 5.1. Dedicated task-based identities

- Each pipeline/job/service has its own identity.
- Do not use personal admin tokens in CI/CD.
- Separate build, deploy, read-status, and secret-rotation identities.
- Bind identities to specific repositories, branches, environments, or workloads.
- Use specific audiences and scopes.
- Revoke identities when jobs or services are decommissioned.

### 5.2. Short-lived credentials and federation

Prefer workload identity or federation to obtain short-lived credentials instead of storing static access keys. Trust policies must restrict subject, issuer, audience, environment, and workload source.

### 5.3. Token scope

A token should only hold permissions needed for specific APIs and resources. Avoid tokens with wildcard, admin, or unnecessary multi-audience permissions. If the API supports delegated scopes, enforce both scope checks and resource-level authorization.

### 5.4. Secret storage

Do not place tokens in source code, images, command lines, shell history, or logs. Use a secret manager and protect runners. Log masking does not guarantee that every transformation or encoding of a secret will be redacted.

## 6. Authorization: RBAC, ABAC, and resource scope

Authentication answers "who is calling"; authorization answers "what are they allowed to do on which resources".

### 6.1. RBAC

Role-Based Access Control assigns permissions by role such as viewer, operator, deployer, security admin, or platform admin. Roles must be defined by actual actions, not merely job titles.

### 6.2. ABAC

Attribute-Based Access Control can use attributes such as:

- Environment: production, staging, development.
- Resource owner/team.
- Service or resource type.
- Data classification.
- Change window or ticket state.
- Device/session trust.
- Region/account/project.
- Risk level of the action.

ABAC helps constrain roles contextually, but policies must be clear, tested, and avoid overly broad conditions.

### 6.3. Resource-level authorization

Do not check only generic roles. Verify the principal has permission on the specific resource, tenant, cluster, namespace, region, or service. Do not trust resource IDs sent by the client without checking corresponding permissions.

### 6.4. Deny by default

New endpoints or new resources should not be automatically allowed simply because the caller holds a general role. Deny by default and grant permissions explicitly per required action/resource.

### 6.5. Policy consistency

Use a centralized policy layer or testable authorization library applied consistently. Avoid each controller interpreting roles differently. Maintain regression tests for allow/deny permissions and monitor policy drift.

## 7. Privileged workflows and separation of duties

High-impact operations should be executed through controlled workflows.

### 7.1. Separating requester and approver

For high-risk actions, the person creating the request should not approve their own request. Approvals should bind to:

- Requesting actor.
- Specific action and resource.
- Environment and scope.
- Justification and change/incident ticket.
- Approval expiration window.
- Approver and timestamp.
- Execution outcome.

### 7.2. Approvals are not permanent tokens

An approval should only be valid for the approved action, target, parameters, and time window. If the target or parameters change, re-evaluation/re-approval is required.

### 7.3. Change windows

Production changes may require maintenance windows, freeze periods, or change advisory processes. The API must verify active policies server-side, rather than trusting an `approved=true` flag sent by the client.

### 7.4. Dual control

Some actions—such as deleting backups, changing root trust, revoking identities at scale, or exporting sensitive data—may require two people or two independent principals. Design so that a single compromised account cannot execute the entire sequence alone.

## 8. Break-glass access

Break-glass is emergency access when normal processes cannot handle an incident. It is an exceptional mechanism, not a routine shortcut.

### 8.1. Principles

- Use only for defined emergency scenarios.
- Use dedicated identities with the minimum required privileges.
- Require strong authentication.
- Short-lived with automatic expiration.
- Record justification, incident ID, and accountable person.
- Trigger immediate alerts when activated.
- Conduct post-event reviews and revoke/rotate credentials.
- Do not share break-glass accounts across multiple people.

### 8.2. Do not skip auditing during emergencies

If the primary audit system fails, provide a protected alternate logging channel and synchronize later. Do not allow break-glass to delete logs or disable alerts without independent controls.

### 8.3. Periodic testing

Rehearse break-glass procedures in controlled environments to verify authorized personnel, access paths, provisioning times, alerts, and revocation. Untested emergency credentials may fail when needed or remain overly broad.

## 9. Input controls and dangerous operations

Operations APIs often accept targets, parameters, configurations, or job specifications. Inputs can affect privileged resources.

### 9.1. Schema validation

- Validate types, ranges, formats, and enums.
- Limit payload lengths and sizes.
- Reject unsupported fields if the contract requires strict schemas.
- Do not bind requests directly into internal models containing privileged fields.
- Use dedicated DTOs/commands for each action.

### 9.2. Target and operation allowlists

If the API allows selecting a service, cluster, namespace, or action, use a server-side resource registry/allowlist and verify permissions per target. Never concatenate inputs directly into shell commands or queries.

### 9.3. Command execution

If the Operations API launches commands or jobs, use fixed executables and arguments following approved templates. Never interpolate strings into a shell. Execute inside a sandbox/runner with a dedicated identity and restricted filesystem and network access.

### 9.4. Destructive actions

Actions such as delete, purge, reset, restore-overwrite, and revoke must verify target, scope, impact, and approval. Use confirmation tokens or step-up flows bound to the specific payload; do not rely on a UI confirmation button as an authorization control.

### 9.5. Safe defaults

If parameters are missing or invalid, never default to the broadest scope. Use safe defaults or reject the request.

## 10. Asynchronous jobs and idempotency

Operations APIs often create asynchronous jobs because deployments, backups, migrations, or exports can take a long time.

### 10.1. Job lifecycle

A job should include:

- Server-generated Job ID.
- Verified actor and principal.
- Canonicalized action, target, and parameters.
- Approval/change reference.
- Status: queued/running/succeeded/failed/cancelled.
- Creation, start, and end timestamps.
- Output reference and audit correlation.
- Timeout, retry, and cancellation policies.

### 10.2. Idempotency

Clients may retry on timeouts or lost responses. For actions creating resources or changing state, use idempotency keys and store results scoped by principal/action/scope. Prevent retries from accidentally creating duplicate deployments, users, backups, or destructive jobs.

### 10.3. State transitions

The server must check the current state before accepting an action. For example, do not run a rollback concurrently with a migration or delete a resource whose ownership has been transferred. Never trust statuses sent by the client.

### 10.4. Job ownership

Only permitted actors or roles may view output, cancel, or retry a job. Job outputs may contain secrets, hostnames, queries, or internal data; apply the same authorization and redaction as the main API.

### 10.5. Retries and cancellation

Define retryable errors, retry budgets, and timeouts. For jobs with side effects, cancellation does not equal rollback. The API must report accurate status and provide reconciliation when outcomes are uncertain.

## 11. Network exposure and admin gateways

Operations APIs should have well-defined network boundaries. Many administrative APIs only need access from private networks, VPNs, zero-trust access, or controlled automation runners.

### 11.1. Private-by-default

- Do not expose admin APIs directly to the Internet unless necessary.
- Use private endpoints or admin gateways.
- Restrict source networks and workload identities.
- Separate admin listeners from public application listeners.
- Do not rely on IP allowlists as the sole authentication mechanism.
- Protect DNS, TLS certificates, and gateway configurations.

### 11.2. Gateways and proxies

Gateways must verify identities, tokens, rates, and routes. Do not trust headers such as `X-User`, `X-Role`, or `X-Forwarded-For` if clients can send them directly. Proxies must strip or overwrite untrusted identity headers and only accept forwarded metadata from authenticated proxies.

### 11.3. Direct access and bypass

Check service ports, debug endpoints, alternate hostnames, internal load balancers, and node ports. Ensure no direct path to the Operations API bypasses the gateway, MFA, or auditing.

### 11.4. Network segmentation

Segment the control plane, management subnets, application networks, and data plane architecturally. Restrict egress from job runners and admin services to unnecessary destinations.

## 12. Secrets and sensitive data

Operations APIs may read, create, or rotate secrets. This is a privileged function requiring dedicated controls.

### 12.1. Do not return secret values unnecessarily

Secret management APIs should prefer returning metadata such as ID, version, owner, expiry, and status. If a feature must display a secret once, enforce a dedicated policy, step-up authentication, `no-store` caching, and auditing; avoid storing it in browser history or logs.

### 12.2. Secret input

- Transmit over TLS.
- Never place secrets in URLs/query strings.
- Never echo secrets in responses or validation errors.
- Redact request bodies at the gateway, APM, and logs.
- Restrict read permissions after creation.
- Use a secret manager and managed encryption keys.
- Enforce rotation/revocation and ownership.

### 12.3. Credential rotation

Rotation endpoints must verify permissions on both credentials and consumers, support staged rollouts where appropriate, and verify old credentials are revoked. Never log new private keys or tokens in audit logs.

### 12.4. Exports and backups

Data exports or backups may contain PII, secrets, and sensitive configurations. Enforce scoping, approval, encryption, destination allowlists, retention, and auditing. Never allow the API to export arbitrarily to a caller-supplied URL.

## 13. Audit trails and non-repudiation

Auditing is an essential component of an Operations API because administrative operations can alter system state.

### 13.1. Fields to record

- Actor/principal and authentication context.
- Used role/scope.
- Action, endpoint, and API version.
- Resource ID, environment, and tenant.
- Request/correlation/job ID.
- Approval/change/incident reference.
- Redacted or canonicalized parameters.
- Request, approval, and execution timestamps.
- Outcome, error category, and final status.
- Source network/device context per policy.

### 13.2. Protecting audit logs

- Separate log-writing permissions from log-modifying/deleting permissions.
- Send logs to centralized systems or immutable storage where appropriate.
- Protect integrity, retention, and access controls.
- Synchronize clocks for investigation.
- Do not log raw tokens, passwords, private keys, or sensitive payloads.
- Alert when the audit pipeline is interrupted.

### 13.3. Correlation

Link API requests with approvals, job runners, cloud audit events, and resource changes. This enables tracing from the requester to the actual executed action. Correlation IDs are not secrets and must not be used as access credentials.

### 13.4. Auditing read-only actions

Read-only actions can still disclose topology, secret metadata, or sensitive data. Log access to sensitive endpoints, exports, and admin queries according to policy.

## 14. Rate limiting, abuse, and availability

Operations APIs can be abused to spawn jobs, trigger restart loops, run massive exports, or continuously mutate configurations.

### 14.1. Rate and concurrency

Limit by principal, role, action, resource, and tenant. For heavy jobs, limit concurrency and queue capacity. Do not rate limit solely by IP, as multiple operators may share a gateway or an attacker may distribute sources.

### 14.2. Action-specific quotas

Examples:

- Number of deployments within a window.
- Number of concurrent export jobs.
- Frequency of credential rotations.
- Number of resources modifiable in a single batch.
- Number of restarts or scaling operations within a time period.

Quotas must allow emergency operations through a separate workflow while preserving auditing.

### 14.3. Idempotency and retry budgets

Combine idempotency keys, exponential backoff, jitter, and retry budgets. Do not automatically retry non-idempotent actions when execution state is uncertain.

### 14.4. Abuse detection

Monitor deviations from baselines such as repeated reads of secret metadata, role creation, data exports, firewall changes, or jobs run by previously unseen identities. Alert by action and impact, not merely request count.

## 15. Error handling and API contracts

Operations APIs should not leak internal details via error responses.

### 15.1. Error responses

- Use stable error codes and appropriate messages.
- Never return stack traces, raw commands, tokens, or connection strings.
- Do not reveal whether a resource exists if the caller is not authorized to know.
- Provide a correlation ID for support lookups.
- Distinguish validation, authentication, authorization, conflict, rate limit, and internal errors.

### 15.2. Fail closed

If authorization, approval, or policy engines are unavailable, privileged actions should be denied or placed into a safe pending state. Never allow actions automatically because a policy service timed out.

### 15.3. Versioning and compatibility

Administrative API versions require deprecation policies and compatibility testing. Changing action semantics can disrupt active automation. Do not leave overly permissive legacy endpoints running merely because old clients have not migrated; use a time-bound migration plan.

### 15.4. Schemas and mass assignment

Do not bind JSON requests directly into internal objects containing fields such as `isAdmin`, `owner`, `approved`, `environment`, or `permissions` if the client is not authorized to modify them. Use explicit command models and specify allowed fields.

## 16. Configuration changes and policy integrity

Operations APIs can often modify runtime configuration or security policies. These changes must be managed like code impacting production.

### 16.1. Change validation

- Validate schemas and values.
- Check for policy conflicts and dependencies.
- Determine blast radius.
- Compare before/after diffs.
- Require impact-based approval.
- Use canary or staged rollouts where appropriate.
- Perform post-change health checks.
- Maintain rollback or forward-fix capabilities.

### 16.2. Configuration provenance

Record the change source: Git commit, pipeline, operator, or automation. Compare desired state against runtime state to detect drift. Do not allow APIs to mutate production configs directly without updating the official source of truth.

### 16.3. Guardrails

Use policies to block dangerous configurations such as opening admin ports to the Internet, disabling auditing, granting wildcard roles, or removing backup protections. Exceptions require approval, scope, and expiration.

### 16.4. Preview and dry run

For high-risk changes, provide previews/diffs and bounded dry runs. Dry runs should execute the same validation and policy path as actual execution, though they should not be treated as absolute guarantees if resource state changes before execution.

## 17. Logging, monitoring, and incident response

### 17.1. Events to monitor

- Logins, MFA challenges, token issuance/revocation, and session elevations.
- Role, permission, service account, and policy changes.
- Deployments, rollbacks, restarts, scaling, and config updates.
- Secret/certificate creation, reads, rotations, and revocations.
- Exports, backups, restores, purges, and deletes.
- Break-glass activations and expirations.
- Approval requests, approvals, rejections, and executions.
- Job creation, cancellations, retries, and state transitions.
- Gateway, firewall, route, and network allowlist changes.
- Audit pipeline failures and policy engine outages.

### 17.2. Warning signs

- Admin actions outside change windows.
- Principals executing actions they have never used before.
- A single token calling multiple privileged endpoints.
- Sudden expansion of roles or permissions.
- Unusual spikes in exports/downloads.
- Break-glass activated outside a recorded incident.
- Rapid successive restarts/deployments/rollbacks.
- Audit logging disabled or showing gaps.
- APIs called from networks/devices outside baselines.
- Automation tokens still used after jobs or repositories are retired.

### 17.3. Incident response

1. Identify affected actors, tokens/sessions, endpoints, actions, and resources.
2. Revoke sessions/tokens or disable identities suspected of compromise.
3. Pause automation/jobs that could continue making changes.
4. Preserve audit logs, approval records, redacted job outputs, and cloud events.
5. Assess modified configurations, roles, secrets, and resources.
6. Restore policies/configurations from trusted sources.
7. Rotate credentials and verify consumers.
8. Check for persistence, new accounts, new keys, or new routes.
9. Verify the audit pipeline and alerts are operational.
10. Review scope, update guardrails, and re-test.

## 18. Scoped Operations API testing

Testing must define the API, environment, roles, resources, actions, and time window. Use test resources and principals without production privileges; do not execute deletes, purges, or broad changes outside an approved plan.

| Category | Scenarios to verify | Expected outcome |
|---|---|---|
| Authentication | Requests missing/invalid tokens or wrong audience | Denied |
| MFA/step-up | Privileged action without valid step-up | Denied or prompts re-authentication |
| RBAC | Role lacks action permission | Denied |
| Resource scope | Valid role but out-of-scope target | Denied |
| Tenant/environment | Altering tenant or environment in request | Boundary enforced |
| Mass assignment | Submitting privileged fields outside schema | Stripped or rejected |
| Approval | Caller self-approves action requiring separation | Blocked |
| Approval binding | Target/parameters altered after approval | Approval invalidated |
| Break-glass | Activation, expiry, and revocation | Alerted, audited, and auto-expires |
| Automation | Another job's token calls endpoint | Denied |
| Command/job | Input affecting command or target | Only template/allowlist accepted |
| Idempotency | Retrying identical request | No duplicate side effects |
| Rate/concurrency | Creating jobs/actions exceeding quota | Throttled |
| Network | Direct access bypassing gateway | Blocked |
| Secret | Tokens/passwords appearing in URLs/logs/errors | Not exposed |
| Audit | Executing privileged action | Actor, scope, approval, and outcome logged |
| Error | Internal API error | No stack trace or secrets exposed |
| Fail closed | Policy/approval service unavailable | Privileged actions safely denied |
| Configuration | Dangerous policy change | Blocked by guardrail or requires exception |
| Incident | Revoke compromised automation token | Old token stops working |

### 18.1. Post-change testing

Re-evaluate when:

- Adding privileged endpoints or actions.
- Changing identity providers, MFA, or token validation.
- Changing RBAC/ABAC, role mappings, or resource scopes.
- Adding automation, CI/CD runners, or service accounts.
- Changing approval, break-glass, or change workflows.
- Changing gateways, DNS, network access, or admin listeners.
- Adding job runners, command templates, or export functions.
- Changing audit, retention, alerting, or policy engines.
- Changing API versions, schemas, or retry/idempotency behavior.

Every finding must be linked to its endpoint, principal, action, resource, environment, policy, evidence, and re-verification result.

## 19. Example: Operations API for production deployment

A platform provides an API to deploy services to production Kubernetes. SREs can request deployments, check status, and roll back. CI/CD automation is also permitted to deploy from approved release pipelines.

### 19.1. Risky design

- A single admin token shared between humans and pipelines.
- Endpoint accepts arbitrary cluster, namespace, and image URLs.
- API only checks the `operator` role without checking service scope.
- Request creators can self-approve.
- Request retries can create multiple deployments.
- Job runner holds `cluster-admin` privileges.
- Debug endpoint is public and auditing only logs status.
- Images do not have verified provenance.

### 19.2. Safer design

- Human SREs use SSO and phishing-resistant MFA.
- CI/CD uses dedicated workload identities bound to protected release pipelines.
- Roles can only deploy assigned services/namespaces.
- Images must come from approved registries and digests.
- Production changes are tied to approvals and change windows.
- API generates job IDs and idempotency keys.
- Runners use service accounts scoped strictly to required namespaces and actions.
- Private gateway with no direct bypass.
- Audit logs record actor, artifact digest, target, approval, job ID, and outcome.
- Rollbacks use known releases with health checks and policies.

### 19.3. Reference flow

~~~text
Release pipeline / SRE
          |
          v
Strong authentication
          |
          v
Authorize service + environment
          |
          v
Validate image digest + change
          |
          v
Approval (if required)
          |
          v
Create idempotent deployment job
          |
          v
Scoped deployment runner
          |
          v
Kubernetes namespace/service
          |
          v
Health check + audit + alert
~~~

### 19.4. Layered controls

| Layer | Controls |
|---|---|
| Human identity | SSO, MFA, step-up |
| Automation | Workload identity and short-lived tokens |
| Authorization | Role + resource/environment scope |
| Change | Approval, change window, and separation |
| Artifact | Registry allowlist, digest, and provenance |
| Execution | Dedicated runner, namespace-scoped permissions |
| Network | Private gateway with no bypass |
| Operations | Idempotency, health checks, audit, and rollback |

## 20. Common mistakes

- **Treating admin APIs as internal so no authentication is needed:** internal networks do not prove callers are trustworthy.
- **Using a shared admin token:** makes attribution and per-consumer revocation difficult.
- **Checking only roles:** ignores resource, tenant, environment, and action scopes.
- **Trusting client-sent target IDs:** callers can select out-of-scope resources.
- **Allowing callers to self-approve:** breaks separation of duties.
- **Approvals not bound to parameters:** targets can be swapped after approval.
- **Using long-lived tokens in CI:** increases exposure window and abuse scope.
- **Granting runners `cluster-admin`:** a compromised pipeline can take over the whole cluster.
- **Concatenating inputs into shell commands:** creates command injection risks.
- **Lacking idempotency:** retries can repeat deployments or destructive actions.
- **Exposing debug/admin endpoints:** discloses configuration and creates bypass paths.
- **Logging raw requests:** can store tokens, secrets, and sensitive data.
- **Treating dry runs as approvals:** previews do not replace authorization and review.
- **Not monitoring break-glass:** emergency privileges may persist long-term.
- **Failing open when policy services err:** privileged actions may execute without controls.
- **Not checking retired automation:** old tokens may continue working.

## 21. Operations API review checklist

- [ ] All Operations APIs, admin endpoints, job runners, and gateways are inventoried.
- [ ] Endpoints are classified by read, write, privileged, and destructive actions.
- [ ] Each endpoint has an owner, resource scope, and data classification.
- [ ] Human operators use a centralized identity provider and appropriate MFA.
- [ ] Tokens are verified for issuer, audience, signature, expiry, and scope.
- [ ] Automation uses dedicated identities and short-lived credentials/federation.
- [ ] RBAC/ABAC enforces least privilege and deny-by-default.
- [ ] Authorization checks action, resource, tenant, and environment.
- [ ] Target IDs and parameters are verified server-side.
- [ ] Privileged actions have step-up, approval, or dual control where needed.
- [ ] Approvals are bound to actor, action, target, parameters, and duration.
- [ ] Break-glass has dedicated identities, expiry, alerts, auditing, and post-reviews.
- [ ] Strict input schemas; no mass assignment or shell interpolation.
- [ ] Job runners have appropriate sandboxing, identities, and network scopes.
- [ ] Async jobs enforce ownership, state transitions, idempotency, and retry budgets.
- [ ] Admin APIs are private-by-default with no direct bypass.
- [ ] Secrets do not appear in URLs, logs, images, errors, or shell history.
- [ ] Exports/backups enforce scoping, approval, encryption, and retention.
- [ ] Audits record actor, action, resource, approval, job, and outcome.
- [ ] Audit logs enforce integrity, retention, and separation of permissions.
- [ ] Rate limits, concurrency, and action-specific quotas are configured.
- [ ] Error responses do not leak stack traces, secrets, or sensitive topology.
- [ ] Policy engine/approval outages fail-closed for privileged actions.
- [ ] Alerts exist for privileged changes, break-glass, token abuse, and audit gaps.
- [ ] Procedures exist to revoke identities, stop jobs, restore configs, and investigate.
- [ ] Testing is executed within approved scope and after changes.

## Conclusion

Operations APIs can modify configurations, identities, data, and infrastructure with high privileges, so they must be managed as a privileged control plane. Protecting the API requires strong authentication for humans and automation, authorization by action/resource/environment, least privilege, approvals for high-risk changes, and time-bound break-glass access. Job runners, secrets, network paths, and audit trails must also belong to the same threat model. When every operation has a traceable actor, target, scope, approval, and outcome, organizations can operate systems more safely and limit impact when an account or pipeline is compromised.
