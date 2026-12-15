# What Is Zero Trust?

## 1. Zero Trust: changing how systems decide access

In a traditional enterprise network, users connected via VPN or entering the internal network may be treated as more trustworthy than users on the Internet. That model often relies on the assumption that **inside the network is safe**, while perimeter firewalls block most external threats. When enterprises use cloud, SaaS, personal devices, remote personnel, APIs, and distributed workloads, this assumption is no longer reliable enough. Attackers can steal accounts, compromise devices, breach an internal server, or abuse service account privileges and then move laterally inside the network.

**Zero Trust (ZT)** is a security architecture and operational approach in which **no implicit trust is granted solely because a user, device, or workload is located in a particular network, office, or infrastructure zone**. Every access request to a resource needs to be verified and decided based on identity, device/workload state, target resource, action, context, and current policy. Access is limited to the required level, time-bounded appropriately, and can be re-evaluated or revoked when risk changes.

In other words, Zero Trust shifts the focus from **"has this subject entered the network?"** to **"is this subject, on this device or workload, permitted to perform this specific action on this specific resource at this moment?"**. Protection boundaries are placed close to resources and data flows, rather than relying solely on network location.

In the **Zero Trust assurance** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the lesson focuses on Zero Trust foundations and how to prove that the implemented model is effective. The module's objective is to build an evidence-based assessment approach showing that the system meets security objectives—from risk analysis, requirements, and security controls to testing, auditing, finding remediation, and continuous assurance operations.

### Learning Outcomes

After this lesson, learners can:

1. Explain Zero Trust, its core principles, and common misconceptions.
2. Distinguish identity authentication, device evaluation, authorization, network segmentation, and continuous verification.
3. Describe the components Policy Engine, Policy Administrator, Policy Enforcement Point, and policy information sources.
4. Analyze user, device, workload, and API access flows per specific resource.
5. Translate Zero Trust objectives into requirements, security controls, test cases, and evidence.
6. Build a risk-based rollout roadmap, manage exceptions, measure effectiveness, and continuously improve.

## 2. Why is network-based trust no longer sufficient?

### 2.1. The network perimeter has changed

A modern application can be accessed from an office, home, mobile phone, vendor computer, cloud workload, CI/CD pipeline, and SaaS service. Data also moves across APIs, queues, object storage, data warehouses, and partners. There is no longer a single perimeter enclosing all users and resources.

Typical scenarios:

- **Valid account stolen:** an attacker uses real login credentials to access an application from an unusual location or device.
- **Device already on VPN compromised:** malware uses the device's network access to scan for other servers.
- **Internal server breached:** an attacker uses an existing service identity or credential to call APIs and move laterally.
- **Old privileges not revoked:** an employee changes roles, yet sessions, groups, or application permissions remain.
- **API called directly:** a user bypassing the web interface can still call an endpoint if the backend does not enforce resource-level authorization.
- **Cloud control plane abused:** an over-privileged workload accesses storage, keys, or databases beyond its needs.

### 2.2. Traditional perimeter model vs. Zero Trust

| Aspect | Network-perimeter trust | Zero Trust |
| --- | --- | --- |
| Starting point | Relative trust once inside the internal network. | No implicit trust based on network location. |
| Access decision | Can rely heavily on subnet, VPN, or network zone. | Based on identity, device/workload, resource, action, and policy. |
| Permission scope | Broad network access can open paths to many systems. | Resource- and task-scoped permissions with bounded reach. |
| Post-login evaluation | Can keep long sessions with little context re-review. | Can re-evaluate over time, events, and risk. |
| Lateral movement | One compromise point can reach many internal services. | Segmentation and policy restrict paths between workloads/resources. |
| Evidence | May focus on VPN, firewall, and network access. | Requires evidence for identity, device, policy, enforcement, resource, and response. |

Zero Trust **does not eliminate firewalls, VPNs, internal networks, or network zoning**. Those mechanisms still have a role, but network location does not by itself prove a subject is permitted to access a resource. A device in the office can still fail posture; a workload in a private subnet must still have a specific identity and permissions.

### 2.3. An illustrative example

An accounting employee is using a company laptop and is connected to the VPN. They request to download the payroll sheet for tenant A. The system needs to verify:

1. Is the identity authenticated and is the account still active?
2. Is the device managed, disk-encrypted, patched, and free of compromise signals per policy?
3. Does the user have the appropriate role and belong to tenant A?
4. Does the requested resource belong to tenant A, the right payroll period, and the right task scope?
5. Does bulk downloading require step-up authentication, approval, or additional risk checks?
6. Is the decision enforced at the API and storage, or only in the UI?

Being connected to the VPN is a transport fact, not an answer to these six questions.

## 3. Core principles of Zero Trust

Zero Trust is not a single product or configuration. It is an architecture of coordinated principles tailored to risks and assets.

### 3.1. No implicit trust

Do not automatically trust a subject solely because it:

- Resides in an internal network, VPN, or private subnet.
- Uses a previously authorized device.
- Holds a valid login session even though context has changed.
- Is a service account or workload in the same cloud account.
- Was granted permissions in the past without a current need.

Every request must be evaluated against policy and sufficiently trustworthy facts. "Verify explicitly" does not mean every request must force the user to re-enter a password; verification can rely on tokens, sessions, device posture, workload identity, risk signals, and action sensitivity.

### 3.2. Least privilege access

Grant only the **minimum necessary permissions** for the appropriate subject, action, resource, tenant, and time window. Avoid standing administrative privileges when temporary access can be used; avoid a shared service account across multiple applications; restrict token and API scopes.

Least privilege must be evaluated on **effective permissions**: direct grants, group membership, inherited permissions, cloud roles, database grants, API scopes, cached sessions, and third-party permissions. A role named "Reader" can still read overly broad sensitive data.

### 3.3. Assume breach

Design under the assumption that an account, device, workload, or network segment may already be compromised. Accordingly:

- Limit blast radius with segmentation and narrow permissions.
- Require verification at critical access boundaries.
- Protect credentials, tokens, and keys; detect anomalous behavior.
- Record events sufficiently for investigation without creating additional data leakage.
- Be able to revoke permissions, sessions, or credentials when risk is detected.

Assume breach does not mean assuming every user is an attacker. It is a design assumption to reduce impact if one layer of defense fails.

### 3.4. Resource-centric decisions

The unit of protection is the **resource**: an employee record, database, bucket, API, workload, server, key, administrative function, or specific dataset. Policy must specify which subject may perform which action on which resource under which conditions.

### 3.5. Continuous evaluation and revocability

Trust is not a one-time authentication kept forever. The system needs to update signals when:

- An account is disabled, a role is revoked, or credential compromise is suspected.
- A device loses compliant status or exhibits dangerous signals.
- Workload identity changes, a certificate expires, or a secret is revoked.
- A resource changes classification, tenant, state, or sensitivity level.
- A session ages, exhibits anomalous behavior, or policy conditions no longer hold.

Continuous evaluation does not necessarily mean resending every request to a policy server for every byte. Evaluation points, decision validity duration, update/revocation mechanisms, and risks from caches or still-valid tokens must be defined.

## 4. What Zero Trust does not mean

| Misconception | Reality |
| --- | --- |
| "Zero Trust means trusting no one." | Systems still allow legitimate access; decisions are based on evidence and policy. |
| "Buying a Zero Trust platform is enough." | Requires architecture, inventory, identity, device, resource policy, enforcement, telemetry, and governance. |
| "Zero Trust means removing VPNs/firewalls." | Network controls remain useful, but do not create implicit access permissions. |
| "Requiring MFA every minute is Zero Trust." | MFA is one control; resource authorization, posture, segmentation, and lifecycle are also needed. |
| "Every request must prompt the user again." | Session/workload context can be evaluated without causing constant re-authentication. |
| "Authenticated means authorized." | Authentication confirms identity; authorization decides permitted actions. |
| "All data must sit behind a single proxy." | Enforcement can reside at the gateway, service, host, database, or resource layer depending on architecture. |
| "Micro-segmentation alone is enough." | Segmentation reduces lateral paths but does not replace identity and resource authorization. |
| "Zero incidents means Zero Trust works." | Active testing, evidence coverage, and assessment of unobserved paths are required. |
| "Zero Trust can eliminate all risk." | The goal is to reduce implicit trust and limit impact; residual risk still exists. |

## 5. Architecture model: Policy Engine, Policy Administrator, and PEP

A Zero Trust architecture needs to separate **access decision-making** from **decision enforcement**. Common terms include:

- **Policy Engine (PE):** evaluates requests and facts to decide allow, deny, or access conditions.
- **Policy Administrator (PA):** establishes or orchestrates the access path per the decision, such as creating a session, issuing configuration, or terminating a connection.
- **Policy Enforcement Point (PEP):** the point enforcing policy; blocks, allows, or restricts flows to the resource.
- **Policy Information Point (PIP):** sources providing facts for decisions, such as identity provider, device management, asset inventory, threat intelligence, resource metadata, and risk signals.
- **Policy Decision Point (PDP):** the decision logic component; in the reference model, PE and PA coordinate to form the PDP function.

Names and divisions may vary across products/architectures. What matters is that the organization knows **who supplies data, which component decides, and which point enforces**.

### 5.1. Component diagram

```mermaid
flowchart LR
    S["Subject: user / device / workload"] --> PEP["Policy Enforcement Point"]
    PEP -->|"Access request + context"| PE["Policy Engine"]
    PIP["Policy Information Points"] -->|"Identity, posture, risk, resource data"| PE
    PE -->|"Allow / deny / conditions"| PA["Policy Administrator"]
    PA -->|"Session / route / credential action"| PEP
    PEP --> R["Protected resource"]
    PEP --> L["Audit and telemetry"]
    PE --> L
    L --> M["Monitoring / response"]
```

Example: a user requests access to the payroll system. The PEP at the application gateway or service receives the request; the PE evaluates identity, device, role, tenant, resource, and risk; the PA creates or adjusts the session; the PEP only forwards the request if the decision and conditions are valid. Telemetry is logged for monitoring and re-evaluation.

### 5.2. Where is the PEP placed?

A PEP can be:

- Reverse proxy, identity-aware proxy, or API gateway.
- Agent/host enforcement on a server or endpoint.
- Sidecar/service mesh proxy for service-to-service traffic.
- Middleware/authorization layer inside the application.
- Database proxy or database-level access control mechanism.
- Policy enforcement integrated at storage, message broker, or cloud resource.

No single PEP covers every data path. If the application checks policy while the bucket allows public access or a job can access the DB directly, side paths can still bypass it. **Assurance must reconcile data flows and enforcement points**.

### 5.3. PIP: input data must be trustworthy

A PIP may provide:

| Source | Data | Risk if data is wrong/stale |
| --- | --- | --- |
| Identity Provider/directory | Subject, account state, groups, MFA/authentication context. | Offboarded account or old group is still treated as valid. |
| Device management/EDR | Device identity, compliance, encryption, patch, threat status. | Compromised device still reports compliant posture. |
| Resource inventory | Owner, classification, tenant, environment, criticality. | Policy applies the wrong sensitivity level or tenant. |
| Workload identity platform | Service identity, attestation, certificate, audience. | Spoofed workload or token used against the wrong service. |
| Threat/risk signals | IP reputation, anomaly, impossible travel, behavior. | False positives/false negatives, signals lacking sufficient sources. |
| Session/context service | Time, auth age, location context, request history. | Cache or clock skew causes incorrect policy decisions. |

The PE needs to know the **source, freshness, integrity, confidence, and unavailable state** of each signal. A missing or unreachable value should not be treated as "compliant" by default.

## 6. How does a Zero Trust access decision work?

A request can be described by a set of attributes:

- **Subject:** user, service, device, or workload identity.
- **Action:** read, write, export, approve, administer, execute.
- **Resource:** API, record, database, file, key, cluster, or service.
- **Context:** time, tenant, session, network path, request origin.
- **Posture/risk:** device state, authentication, behavioral signals, workload attestation.
- **Policy:** business requirements, classification, risk threshold, exceptions, and obligations.

The decision can be **deny**, **allow**, or **allow with conditions** such as step-up authentication, read-only scope, time limit, managed-device-only restriction, or required approval.

### 6.1. Example decision logic

Suppose an employee needs to view a payroll sheet:

| Condition | Required value for a sensitive action |
| --- | --- |
| Account | Active, not locked or revoked. |
| Authentication | Valid token, correct issuer/audience, auth context satisfies policy. |
| Device | Registered, posture fresh and compliant per policy. |
| Tenant | User has active membership in the tenant owning the record. |
| Role/action | Has `payroll.read` permission; not inferred from a generic role. |
| Resource | Record belongs to the right tenant and permitted period. |
| Risk | No compromise signals exceeding the defined threshold. |
| Session | Within lifetime; permissions and posture have not been revoked. |

If all mandatory conditions pass, the PE can allow **read** within scope. If the user requests **full export**, the policy may require step-up or approval. If device posture cannot be verified, the outcome depends on risk policy; do not default to allow for sensitive data.

### 6.2. Illustrative pseudocode

```text
decision = policy_engine.evaluate(
    subject = verified_subject,
    device = current_device_posture,
    action = requested_action,
    resource = resource_from_trusted_inventory,
    tenant = trusted_resource_tenant,
    context = current_session_and_risk
)

if decision.effect == "deny":
    enforcement_point.reject()
elif decision.is_expired or decision.policy_version_is_stale:
    enforcement_point.reject_or_re_evaluate()
elif decision.effect == "allow_with_conditions":
    enforcement_point.enforce(decision.conditions)
else:
    enforcement_point.allow_with_scope(decision.scope)
```

This is conceptual logic, not an authorization library. In a real system, subject/resource data must come from verified sources; clients must not self-assert tenant, role, device compliance, or policy version.

### 6.3. Policy cannot rely on a single signal

A good office IP does not compensate for a token with the wrong audience. Successful MFA does not compensate for a user lacking permission on the record. A compliant device does not compensate for a service role allowed to read every tenant. Zero Trust requires **multiple meaningful attributes** evaluated at the right points according to risk.

## 7. Identity is the foundation of Zero Trust

Identity tells **which subject is requesting access**. Zero Trust needs identities governed across their lifecycle, verifiable, and bound to the right actions/resources. Identity is not only user accounts; it also includes service accounts, workloads, virtual machines, containers, devices, pipelines, bots, and third parties.

### 7.1. Human identity

Important controls:

- **Identity proofing/onboarding:** authoritative source creating identities, verifying person–organization–tenant linkage.
- **Authentication:** appropriate MFA, preferring phishing-resistant methods for sensitive privileges where feasible and per baseline.
- **Session management:** lifetime, idle timeout, re-auth/step-up, cookie/token protection, and logout.
- **Lifecycle:** joiner/mover/leaver, permission revocation, handling guest/vendor and dormant accounts.
- **Privileged access:** temporary/JIT privileges, PAM/PIM, approval, session recording/monitoring per policy.
- **Account recovery:** protecting enrollment, resets, device replacement, and privilege recovery.

A user having MFA does not mean every action is allowed. Identity must be combined with device, tenant membership, resource, and action. When an account is disabled, it is necessary to verify whether **sessions, tokens, local accounts, API keys, and application permissions** are handled per policy.

### 7.2. Workload identity

Workload identity is the identity of a service, job, container, VM, function, pipeline, or process that needs to communicate with other resources. Short-lived and verifiable credentials bound to a specific workload should be preferred; limit long-lived static secrets and shared service accounts.

| Component | Zero Trust question |
| --- | --- |
| Workload identity | Can we identify which workload is calling? |
| Authentication | Are certificates/tokens/attestations verified against trust anchors? |
| Audience | Is the credential issued for the right receiving service? |
| Scope | Does it have only the necessary permissions and APIs? |
| Lifecycle | Does the credential have expiry, rotation, revocation, and an owner? |
| Runtime | Is the workload running from an allowed image/config/host? |
| Observability | Are actor, target, action, result, and correlation ID logged? |

A payroll batch job should not use credentials from a marketing application. Each workload should have its own identity and permissions; if sharing is necessary, state the rationale, limits, and compensating measures.

### 7.3. Third-party identity

Vendors, support partners, and contractors need individual identities, sponsors, expiry dates, scope, device conditions, and auditing. Avoid shared accounts like `vendor-support` where the individual user cannot be identified. Access must end when the contract/ticket/task ends, while also checking remaining valid sessions and credentials.

## 8. Device posture: devices must also prove their state

A valid account on a compromised device can become an entry path to data. Device posture enables policy to examine **which device is being used and its current security state**.

### 8.1. Evaluable device attributes

- Is the device enrolled with the organization and bound to an owner?
- Does it have disk encryption, screen lock, and endpoint protection per baseline?
- Are the OS/browser on supported versions and patched within thresholds?
- Is the EDR/MDM agent active and reporting recently enough?
- Does the device show signs of root/jailbreak, malware, or compromise?
- Is the certificate/device identity still valid?
- Is the device marked lost, stolen, quarantined, or revoked?

Not every attribute can be measured accurately. Policy must specify **signal source, update timing, trustworthiness, thresholds, and behavior when data is missing**.

### 8.2. Device posture is not a permanent label

A device may be compliant at 9:00 AM yet have EDR disabled or malware detected at 10:00 AM. If policy only reads posture at login and caches the result all day, the system may continue granting access after conditions have changed. Define:

- Maximum duration posture is considered fresh.
- Events that trigger re-evaluation or session revocation.
- Which resources require stronger posture.
- Whether unmanaged devices can be used for low-sensitivity data.
- When MDM/EDR is unavailable, whether policy fails closed or uses what restricted mode.

### 8.3. Examples by sensitivity level

| Resource/action | Illustrative device condition |
| --- | --- |
| View public information page | May be allowed on unmanaged devices, depending on policy. |
| View employee profile | Protected device, valid session, appropriate MFA. |
| Export payroll sheet | Managed device, fresh posture, step-up or approval per risk. |
| Administer KMS/IAM | Dedicated administrative device, privileged session, and enhanced monitoring. |

These are tiered examples, not universal rules. Asset owners and security risk assessments determine appropriate conditions.

## 9. Protecting workloads, service-to-service, and APIs

In distributed systems, many accesses occur without direct human interaction. Zero Trust must protect both **machine identities and service-to-service flows**.

### 9.1. Service identity instead of subnet trust

If service A calls service B, B needs to verify:

1. Does the caller have a valid identity belonging to a trusted workload?
2. Is the credential valid, audience correct, and unrevoked?
3. Is service A authorized to call this endpoint/action?
4. Is the request bound to an authorized tenant, user, or job when required?
5. Is returned data constrained by resource/action?
6. Do verification errors lead to safe denial and generate telemetry?

Private subnets or mutual TLS only protect transport and authenticate peers per configuration. They do not automatically grant business permissions on every API.

### 9.2. API authorization

APIs should validate **issuer, signature, audience, expiry, token type, scope/claims per contract**, and resource permissions. Protect object-level authorization to prevent BOLA/IDOR: changing an ID in the URL must not allow accessing another person's or another tenant's record.

| Layer | Control example |
| --- | --- |
| Token validation | Accept tokens only from registered issuers with the right audience/resource. |
| Client/workload identity | Client ID and credentials bound to a specific workload. |
| Scope/action | Permit only granted actions. |
| Object authorization | Check permissions on each record/file/job. |
| Tenant boundary | Derive tenant from trusted membership/resource, not arbitrary headers. |
| Rate/risk controls | Limit bulk operations, detect anomalous behavior. |
| Audit | Log actor, action, resource reference, outcome, and correlation ID. |

### 9.3. Credential and secret lifecycle

Secrets need to reside in a secret manager or approved mechanism; restrict reading principals/workloads, lifetime, rotation, revocation, and auditing. CI/CD should not embed long-lived cloud administrator credentials in pipelines. Workload federation or short-lived credentials can be used if the platform supports them.

When a secret is exposed, rotating to a new value is not enough: identify **where the secret was copied, created sessions/tokens, used permissions, logs, and dependencies**. Zero Trust assurance checks both revocation/rotation and post-revocation behavior.

## 10. Network segmentation and micro-segmentation

Zero Trust still uses network controls, but segmentation is designed to **limit paths and blast radius**, not grant implicit trust to every host in a zone.

### 10.1. Segmentation by application, workload, and data

Example architectural zones:

- User/device access.
- Public-facing edge/API gateway.
- Application services.
- Data services/database.
- Management/control plane.
- CI/CD build and deployment.
- Backup/recovery.
- Third-party connectivity.

Each cross-zone flow needs an owner, protocol/port, caller identity, target, purpose, conditions, and rationale. Unnecessary connections must be blocked.

### 10.2. Micro-segmentation

Micro-segmentation applies granular policies between workloads or workload groups—for example, only `payroll-api` may connect to `payroll-db` on an approved protocol/port. It reduces the chance that a breached server can scan and call every other service.

However, if `payroll-api` has permission to read all tenants, segmentation does not fix that authorization flaw. If network rules are auto-generated without inventory and review, policies can become overly broad or stale.

### 10.3. Evidence for segmentation

- Network flow inventory and list of approved flows.
- Runtime firewall/security group/service mesh policy.
- Tests from unauthorized sources to resources.
- Drift checks and rules lacking an owner/need.
- Bypass path tests via public endpoints, alternate ports, direct storage, or admin plane.
- Deny/allow logs, alerts, and policy change handling.

A nice network diagram is design evidence; proving effectiveness requires checking **effective rules and traffic behavior in scope**.

## 11. Zero Trust data and resource protection

Zero Trust does not stop at granting access to a network or application. Every resource needs an **owner, classification, access policy, and evidence**.

### 11.1. Resource inventory

Resources to manage may include:

- Personal data, payroll sheets, transactions, medical records.
- Databases, buckets, files, queues, topics, search indexes, and backups.
- APIs, microservices, functions, clusters, and VMs.
- KMS/HSM keys, secrets, certificates, and signing keys.
- Admin consoles, cloud control planes, CI/CD pipelines.
- SaaS tenants, integrations, webhooks, and third-party accounts.

Each resource should have an ID, owner, tenant/environment, data class, criticality, exposed interfaces, policy refs, dependencies, and review triggers.

### 11.2. Resource- and action-based policy

A good policy describes **who may do what on which resource, under what conditions, for how long, and with what obligations**. It does not merely say "authenticated user -> allow."

Example:

| Subject | Action | Resource | Conditions | Decision |
| --- | --- | --- | --- | --- |
| Payroll operator A | read | Payroll record A | Active membership, compliant device, permitted payroll period | Allow |
| Payroll operator A | read | Payroll record B | Tenant mismatch | Deny |
| Payroll operator A | export | Payroll dataset A | Step-up and approval when exceeding threshold | Allow with conditions |
| Analytics workload | read | Raw payroll DB | No matching purpose/scope | Deny |
| Backup operator | restore | Backup vault | JIT approval, incident/change ticket, audit | Allow with conditions |

### 11.3. Data protection controls remain necessary

Encryption at rest/in transit, key management, minimization, retention/deletion, DLP, backups, and auditing are data protection layers. Zero Trust adds evaluation of **identity, context, and policy before allowing access**, rather than replacing those controls.

## 12. Continuous verification and session management

### 12.1. Event- and risk-driven evaluation

Certain events should trigger re-evaluation:

- Changes to account status, groups, roles, tenant membership, or employment status.
- Device posture changes, agent stops running, or compromise is detected.
- Credential/token/certificate is revoked or suspected exposed.
- User escalates to a more sensitive action, such as read -> export or view -> approve.
- Resource changes classification, owner, or state.
- Access behavior deviates from baseline, bulk downloads occur, or requests originate from an anomalous context.
- Policy version or risk threshold changes.

Re-authentication is not required for every event. Policies can re-evaluate, downgrade scope, require step-up, terminate the session, or switch to deny depending on risk level.

### 12.2. Tokens and sessions should not outlive policy

Short-lived tokens reduce the abuse window but do not automatically solve revocation. If permissions are revoked while an API still accepts tokens carrying old claims until expiry, define the **acceptable window**, introspection/revocation/event mechanisms, cache TTL, and resource risk.

| Mechanism | Role | Required evidence |
| --- | --- | --- |
| Short-lived access token | Limits credential usage window. | Actual TTL, audience/scope, expiry tests. |
| Refresh token rotation/revocation | Manages long-lived sessions and detects reuse per design. | Config, events, revoke and reuse tests. |
| Session invalidation | Terminates app session when conditions no longer hold. | Disable-user/device tests, runtime session state. |
| Continuous access evaluation | Propagates change events to re-evaluate permissions. | Event propagation, latency, fail behavior, tests. |
| Step-up authentication | Raises authentication level before high-risk actions. | Triggers, authentication context, bypass tests. |

### 12.3. Latency is also a control objective

If device compromise is detected at 10:00 but an active session accessing sensitive data is only blocked after 45 minutes, evaluate **whether those 45 minutes fall within acceptable thresholds**. Set measurable criteria such as time from signal -> policy update -> PEP enforcement, tiered by resource criticality. Do not claim continuous verification simply because a system emits events.

## 13. Zero Trust for privileged access and control plane

Administrative privileges can alter policies, issue credentials, read data, or disable logging. This is a high-risk area requiring strict controls:

- Dedicated admin identities, strong MFA, and controlled administrative devices.
- Minimal standing privileges; use JIT/PIM/PAM where appropriate.
- Task-based approvals, time limits, and narrow scope.
- Appropriate session recording or auditing, with independently protected logs.
- Separation between policy authors and reviewers/approvers where needed.
- Conditional break-glass access with inventory, alerting, and post-event review.
- Reviews of cloud control plane, KMS, identity provider, and CI/CD permissions.

**An authenticated admin may still not be allowed to perform every action**. For example, an operations admin may restart a service but must not arbitrarily export customer data or destroy encryption keys without a separate process.

### 13.1. CI/CD and build identity

Pipelines can deploy to production, read secrets, sign artifacts, and change policies. Zero Trust needs to verify:

1. Which pipeline/job is running, from which repository/branch/commit?
2. Does the artifact have appropriate provenance, signature, or attestation?
3. Is the runner/agent managed with trustworthy posture?
4. Are credentials short-lived, properly scoped/audience-bound, and used only for the task?
5. Who can modify pipelines, approve deployments, or retrieve secrets?
6. Are there audits and capabilities to revoke credentials/runners upon compromise?

Do not grant a single shared admin credential to every build. Separate build, publish, deploy, production approval, and key signing permissions according to architecture/risks.

## 14. Zero Trust deployment patterns

### 14.1. Identity-aware proxy

A proxy checks identity and context before allowing connections to an application. This pattern is useful for web apps and admin portals, but direct APIs, alternate endpoints, and internal app permissions still need checking. If the proxy is the sole enforcement point, all bypass paths must be closed.

### 14.2. API gateway + authorization service

The gateway validates tokens and applies baseline policies; the service or authorization engine checks per-resource permissions. Do not let the gateway check only a generic role while the backend trusts any object ID. Object-level authorization usually requires business context inside the service.

### 14.3. Service mesh and workload identity

A service mesh can provide mTLS, service identity, policy, and telemetry between workloads. Verify certificates/identities, trust domains, audiences, effective policies, and flows bypassing the mesh. mTLS authenticates peers under a trust model; **it does not by itself prove the peer is permitted to read all data**.

### 14.4. Cloud-native resource policy

Cloud IAM, resource policies, KMS policies, database grants, and storage policies can enforce permissions close to resources. Check direct/inherited grants, wildcards, cross-account access, service principals, public access, and drift. IaC reviews do not replace runtime reconciliation.

### 14.5. Combining patterns

An organization often combines multiple patterns: identity-aware access for users, service mesh for service-to-service, cloud IAM for storage/KMS, and authorization logic in applications. **No need to force every flow through a single product**; ensure no critical access path sits outside policy/evidence.

## 15. Threat modeling and defining Zero Trust requirements

Do not start by buying a proxy or turning on micro-segmentation. First identify **assets, access paths, subjects, trust boundaries, threat scenarios, and consequences**.

### 15.1. Threat modeling questions

1. Which assets matter most: data, services, keys, admin plane, or pipelines?
2. Who or which workloads need access; from which sources are identities verified?
3. What entry points does the resource have, including APIs, jobs, storage, and administrative paths?
4. If an identity/device/workload is compromised, how far can an attacker reach?
5. Which permissions are overly broad, long-lived, or ownerless?
6. Which signals indicate context has changed and policy needs re-evaluation?
7. Where does enforcement sit; are there bypass paths or single points of failure?
8. What evidence can prove the control works, and who will review it?

### 15.2. Sample threat scenarios

| Risk ID | Scenario | Security objective | Control direction |
| --- | --- | --- | --- |
| **ZT-R01** | Stolen account accesses sensitive data from a non-compliant device. | Confidentiality. | Strong authentication, device posture, risk-based policy, resource authorization. |
| **ZT-R02** | Internal host is breached and moves laterally to the database. | Confidentiality/integrity. | Workload identity, segmentation, least privilege, PEP near resource. |
| **ZT-R03** | Shared service account calls APIs outside its duty. | Confidentiality/integrity. | Unique workload identity, scope/audience, policy, and rotation. |
| **ZT-R04** | Leaver still uses tokens/sessions after account is disabled. | Confidentiality/accountability. | Lifecycle events, session/token revocation, effective-state tests. |
| **ZT-R05** | Gateway allows request, but backend skips object ownership checks. | Confidentiality. | Object-level authorization, tenant binding, and negative tests. |
| **ZT-R06** | Stale device posture is still treated as compliant. | Confidentiality/integrity. | Freshness SLA, re-evaluation, quarantine/revocation. |
| **ZT-R07** | Admin alters policy and deletes the audit trail. | Integrity/accountability. | Separation of duties, immutable/independent logging, privileged monitoring. |
| **ZT-R08** | Policy engine or PIP outage causes fail-open. | Confidentiality/integrity. | Fail-safe behavior, bounded fallback, outage tests. |
| **ZT-R09** | Compromised CI/CD runner uses deploy credentials. | Integrity/availability. | Workload identity, artifact provenance, short-lived credentials, approvals. |
| **ZT-R10** | Token with wrong audience/scope is still accepted by resource server. | Confidentiality/integrity. | Token validation, resource-specific policy, negative tests. |

### 15.3. From threats to testable requirements

| Requirement ID | Requirement | Verifiable criterion |
| --- | --- | --- |
| **ZT-REQ-01** | Every access to sensitive resources must bind to a verified principal. | Requests lacking or with invalid identity are rejected at the PEP. |
| **ZT-REQ-02** | Decisions must evaluate action, resource, tenant, and current policy. | A user with a generic role in the wrong tenant/resource cannot access it. |
| **ZT-REQ-03** | Workload permissions must be scoped per service and audience. | Tokens with wrong audience/scope or spoofed workloads are rejected. |
| **ZT-REQ-04** | Device posture must be fresh within approved bounds for sensitive resources. | Expired freshness or revoked posture triggers deny/step-up per policy. |
| **ZT-REQ-05** | Revoked permissions must take effect within a defined time window. | Account/role revocation tests measure time until PEP blocks. |
| **ZT-REQ-06** | All critical access paths must traverse defined enforcement. | Direct/bypass path tests cannot circumvent policy. |
| **ZT-REQ-07** | Dependency failures must not silently open sensitive resources. | PEP/PE/PIP failure tests operate per safe-failure policy. |
| **ZT-REQ-08** | Privileged access requires approval, time limits, and audit per risk level. | JIT expiry, unauthorized admin action, and review tests. |
| **ZT-REQ-09** | Policy changes must have an owner, version, approval, and rollback capability. | Change records reconciled against runtime policy version. |
| **ZT-REQ-10** | Critical access decisions and changes must have appropriately protected telemetry. | Event-to-log/alert/response tests using non-sensitive data. |

A good requirement has **resource scope, action, principal type, condition, expected result, environment, owner, and evidence**. Saying "apply Zero Trust to everything" is not an acceptance criterion.

## 16. Assurance controls: proving Zero Trust is effective

### 16.1. Illustrative control catalog

| Control ID | Objective | Control design | Operational evidence |
| --- | --- | --- | --- |
| **ZT-C01 Identity** | Subjects have trusted identities and managed lifecycles. | IdP, unique identities, MFA, JML, service identity. | Identity inventory, authentication tests, revocation tests, access reviews. |
| **ZT-C02 Device** | Devices meet appropriate posture before access. | MDM/EDR, compliance policy, device identity. | Runtime posture, stale/revoked device tests, event propagation. |
| **ZT-C03 Resource authorization** | Permissions bind to resource/action/tenant. | PDP/PEP, RBAC/ABAC, object-level checks. | Negative tests, effective permissions, direct endpoint tests. |
| **ZT-C04 Workload** | Service-to-service uses only granted identity/scope. | Workload identity, short-lived credentials, audience binding. | Token validation, unauthorized service tests, credential revocation. |
| **ZT-C05 Segmentation** | Restricts flows and lateral movement. | Network/micro-segmentation, service mesh policy. | Runtime flow policy, denied connection tests, drift reviews. |
| **ZT-C06 Continuous evaluation** | Risk changes lead to re-evaluation/revocation. | Event-driven reevaluation, TTL, session invalidation. | Measured revocation latency, stale signal tests. |
| **ZT-C07 Privileged access** | Administrative privileges are temporary, bounded, and audited. | PAM/PIM/JIT, approval, break-glass. | Eligibility/activation logs, expiry tests, independent reviews. |
| **ZT-C08 Telemetry** | Traces access and detects anomalies. | Audit schema, SIEM/alerts, response playbook. | Event-to-alert tests, triage evidence, log access reviews. |
| **ZT-C09 Policy governance** | Policies have proper versions, owners, and managed changes. | Versioning, review, approval, rollback. | Policy diff, deployment evidence, runtime reconciliation. |
| **ZT-C10 Recovery/failure** | Dependency failures do not open access outside policy. | Fail-safe design, HA/DR, bounded fallback. | PEP/PDP/PIP outage tests, recovery drills, measured outcomes. |

### 16.2. Design effectiveness and operating effectiveness

An architecture having a PEP/PDP is design evidence. A policy file in a repository is intended implementation evidence. To conclude a control is effective, it is necessary to prove:

- The PEP actually protects **every in-scope entry point**.
- The PIP supplies data with appropriate source, freshness, and trustworthiness.
- The PE evaluates attributes accurately and returns decisions per the policy version.
- The PA/PEP accurately enforces allow/deny/conditions, including revocation and expiry.
- Telemetry reflects actual events and has responders handling them.
- Changes to resources, identities, networks, or policies are detected and reviewed.

### 16.3. Control dependencies and common points of failure

For example, many policies rely on a single IdP. If the IdP is compromised, multiple authentication layers may fail together. A falsified device compliance signal can cause waves of requests to be allowed. A single policy engine can become an availability dependency. Assurance must document **common dependencies, fallbacks, blast radius, and independent tests**, rather than adding dependent layers together as if they were completely independent.

## 17. Zero Trust rollout roadmap

Zero Trust is a transformation journey, not a one-time feature toggle. Prioritize high-value assets and high risks, roll out incrementally, measure outcomes, and adjust.

### 17.1. Phase 1 — Discover and baseline

- Inventory users, devices, workloads, applications, APIs, data, admin planes, and network flows.
- Identify critical assets, data classifications, and business owners.
- Review identity sources, MFA, service accounts, tokens, keys, and current permissions.
- Identify entry points and bypass paths.
- Collect baseline evidence: current effective permissions, posture coverage, policy gaps, logging, and revocation behavior.

**Exit criteria:** priority scope and inventory gaps confirmed by owners; unknowns have assigned actions.

### 17.2. Phase 2 — Define policies and protect identities

- Establish unique identities for users, admins, services, and workloads.
- Improve MFA, privileged access, JML, and credential lifecycles.
- Classify resources, define actions, and specify policy conditions.
- Define device posture per resource tier.
- Select PEPs/PDPs/PIPs and trust boundaries.

**Exit criteria:** policies have owners/versions, a test plan, and priority access paths defined.

### 17.3. Phase 3 — Enforce and segment

- Place PEPs on critical access paths.
- Enforce resource-level authorization and workload identities.
- Segment network flows by need, closing unnecessary paths.
- Restrict permissions, token scopes, and sessions.
- Test for bypass paths and policy drift.

**Exit criteria:** negative tests for critical assets pass; uncovered paths have risk mitigations and explicit decisions.

### 17.4. Phase 4 — Continuous verification and response

- Connect identity, device, workload, resource, and threat signals.
- Measure signal freshness, update latency, and revocation latency.
- Test alerts, triage, containment, and recovery.
- Review exceptions, stale policies, service identities, and privileged access.
- Automate appropriate checks in CI/CD and runtime.

**Exit criteria:** evidence exists for event-to-policy-to-enforcement-to-response; critical failure modes rehearsed.

### 17.5. Phase 5 — Optimize and continuous assurance

- Re-evaluate threat models, resource inventories, and policies upon changes.
- Measure effectiveness against risk and detect new bypasses.
- Review false positives/false negatives and user impact.
- Update the control catalog, risk register, exceptions, and evidence.
- Review vendors, cloud services, and architectural changes.

Do not use the number of products bought or policies created as maturity metrics. Measure **coverage, enforcement effectiveness, revocation latency, blast-radius reduction, and provability**.

## 18. Zero Trust testing: proving allow and deny behave properly

A good test program must include both **positive tests** (the right user/device/workload gets access within scope) and **negative tests** (wrong subjects or unmet conditions are denied). Testing only deny can result in a system so strict it breaks operations; testing only allow easily misses authorization flaws.

### 18.1. Test matrix

| Test ID | Scenario | Expected outcome | Evidence |
| --- | --- | --- | --- |
| **ZT-T01** | Active user, MFA satisfied, compliant device accesses resource in right tenant. | Allow within scope. | Identity/device/policy versions, request ID, result. |
| **ZT-T02** | Valid token, but audience belongs to another API. | Resource server rejects. | Synthetic token fixture, expected/actual, validation log. |
| **ZT-T03** | User A changes resource ID to tenant B. | Deny, without leaking sensitive payload/metadata. | Object-level negative test, tenant mapping. |
| **ZT-T04** | User has the right role, but device is revoked/quarantined. | Deny or restrict per policy. | Device event, reevaluation trace, PEP result. |
| **ZT-T05** | Posture signal is older than freshness threshold. | Do not treat stale state as compliant. | Signal timestamp, policy threshold, decision. |
| **ZT-T06** | Leaver disabled in IdP while holding an old session. | Session/token handled within approved threshold. | Disable event, revocation latency, access retry. |
| **ZT-T07** | Workload A calls an API reserved for workload B. | Deny due to identity/audience/scope. | Workload identity, token claims, PEP decision. |
| **ZT-T08** | Host in internal subnet calls database without identity/policy. | Deny. | Network flow test, DB/PEP logs. |
| **ZT-T09** | Admin requests temporary access past expiry or without approval. | Deny; expired access is revoked. | JIT activation/expiry events. |
| **ZT-T10** | Policy engine or PIP times out. | Fail-safe or bounded fallback per policy. | Fault test, decision trace, service availability. |
| **ZT-T11** | Permission revoked during an active session. | Re-evaluate/revoke within target latency. | Timeline event -> PEP block. |
| **ZT-T12** | Direct object storage URL bypasses application gateway. | Deny or allow only valid signed access with right TTL/scope. | Storage policy and direct-access test. |
| **ZT-T13** | Shared service account attempts to call an endpoint outside duty. | Deny and detect per policy. | Effective IAM, token scope, alert. |
| **ZT-T14** | Policy changes while PEP still caches old version. | Cache invalidation/re-evaluation within bounds. | Policy version, propagation time, test result. |
| **ZT-T15** | Credential revoked while old token/certificate is retried. | Deny per designed revocation/expiry mechanism. | Revoke event, retry result, audit. |
| **ZT-T16** | Break-glass activated under valid emergency conditions. | Bounded allow, time-limited, audited, and post-reviewed. | Approval/incident ref, session logs, expiry. |
| **ZT-T17** | Unauthorized CI/CD runner requests production deployment. | Deny; only valid pipeline identity/approval can deploy. | Runner attestation, credential scope, deployment log. |
| **ZT-T18** | Bulk export exceeds normal threshold. | Step-up, approval, rate limit, or deny per risk policy. | Risk signal, decision conditions, audit. |

### 18.2. Testing policy consistency

When the same user/device/resource request goes through web, mobile, API, jobs, and direct storage, results need to remain consistent per **corresponding policy and context**. Valid differences between clients may exist, but must be documented. Testing one UI path does not prove APIs or jobs have the same enforcement.

### 18.3. Testing failure and degraded modes

Rehearse IdP outages, stale MDM/EDR signals, PDP timeouts, unreachable PEPs, audit pipeline failures, network segmentation drift, and key service outages. Clearly define **which paths are blocked, which continue in restricted scope, who may activate fallback, maximum duration, and recovery steps**.

### 18.4. Do not run unauthorized tests in production

Tests altering posture, revoking credentials, disabling policies, injecting faults, or simulating lateral movement require appropriate environments, accounts, and approvals. Use synthetic data and rollback plans. For production, prefer passive checks or controlled canaries when processes permit.

## 19. Evidence package for Zero Trust assurance

A Zero Trust program must prove **policies are defined, input data is trustworthy, enforcement works, permissions are revocable, and activities are monitored**. Submitting only architecture diagrams or dashboard screenshots is insufficient.

### 19.1. Evidence by layer

| Evidence ID/group | Contents | What it proves | Limitations |
| --- | --- | --- | --- |
| **EV-ZT-SCOPE** | Resource/identity/device/workload inventory, data flows, trust boundaries. | Assessment scope and identified assets/paths. | Inventory may miss sources or legacy paths. |
| **EV-ZT-RISK** | Threat model, risk register, business impact, and control objectives. | Rationale for controls and priority risks. | Does not prove controls are running. |
| **EV-ZT-POLICY** | Policy definitions, owners, versions, conditions, and approvals. | Access decision design. | Policy file is not guaranteed deployed or enforced. |
| **EV-ZT-IDENTITY** | Identity sources, MFA, lifecycle, workload identities, and grants. | Identities and permissions are governed in scope. | Must check sessions/tokens and resource effectiveness. |
| **EV-ZT-DEVICE** | MDM/EDR posture, freshness, device identity, and quarantine events. | Posture signals and update workflows. | Does not prove PEP uses signals correctly. |
| **EV-ZT-PEP** | PEP inventory, route coverage, runtime config, and bypass analysis. | Policy enforcement points are identified. | Each entry point's behavior must be tested. |
| **EV-ZT-PDP** | Decision traces, policy versions, PIP inputs, allow/deny/conditions. | Policy engine evaluates attributes in tests. | Sample traces do not represent every request. |
| **EV-ZT-SEG** | Network/service mesh/resource policies and effective flows. | Segmentation and allowed/blocked flows. | Does not replace object-level authorization. |
| **EV-ZT-TEST** | Positive/negative, stale signal, revocation, outage, and bypass tests. | Behavior in tested build/environment/time. | Coverage and test fixtures must be disclosed. |
| **EV-ZT-TELEMETRY** | Audit schemas, event-to-alert, triage/response. | Observability and response in tests. | Cannot see unlogged or undetected events. |
| **EV-ZT-CHANGE** | Policy diffs, approvals, rollouts, rollbacks, and runtime reconciliation. | Change governance and active versions. | Closed tickets do not prove runtime state. |
| **EV-ZT-REMEDIATION** | Findings, owners, actions, retests, and risk decisions. | Deviations are tracked and remediated. | Does not by itself prove zero residual risk. |

### 19.2. Evidence metadata

Each artifact should include:

- Evidence ID and claim/control/requirement/risk refs.
- Resource, principal type, tenant, environment, and scope.
- Policy/build/config version and collection/execution timestamp.
- Source system, collector, queries/filters, or methodology.
- Expected/actual, outcome, errors, limitations, and test data classification.
- Executor, reviewer, and independence level if required.
- Integrity/provenance, repository, and access permissions.
- Finding/action/decision refs if deviations exist.

### 19.3. Evidence quality

**Completeness:** does it cover all critical paths, including direct APIs, service accounts, storage, and admin planes?

**Accuracy:** is the data effective state or merely intended configuration? Are inherited permissions, cached sessions, and runtime policies verified?

**Freshness:** is the evidence still representative after changes to IdP, device policies, PEPs, resources, or network rules?

**Provenance/integrity:** who collected it, from what source, with what edit history and reproducibility?

**Independence:** did the configurator self-assess in high-risk scenarios?

**Protection:** does evidence contain tokens, sensitive IPs, personal data, unpatched configs, or restricted architectural details?

File hashes can help detect content changes, but do not prove provenance, completeness, or interpretation. Evidence must be stored in repositories with appropriate access control and retention.

### 19.4. From claim to conclusion

Claim: "Non-compliant devices cannot access payroll."

Control: PEP checks posture from a trusted device source and applies resource policy.

Evidence: device quarantine event, posture timestamp, policy version, synthetic request, PEP deny trace, and direct API/storage checks.

Conclusion: "Entry points A/B on build X denied revoked devices in staging; direct export path C has not been verified, so there is insufficient basis to conclude all payroll access is protected."

A good conclusion **states both what has been proven and what remains untested**.

## 20. Case study: Zero Trust for a multi-tenant HR SaaS

### 20.1. Context

An HR SaaS platform serves tenants A and B. Users include employees, HR operators, payroll operators, support, and job-running workloads. The system has web apps, mobile apps, APIs, databases, object storage, queues, KMS, analytics, backups, and a cloud control plane.

Objectives:

- Users access only their own tenant's data and authorized functions.
- Devices failing posture cannot perform sensitive actions.
- Services/jobs use only necessary identities, audiences, and scopes.
- Revoked permissions take effect within defined time windows.
- A compromised host does not gain a path to all data.
- Privileged actions and policy changes are traced, verified, and acted upon.

### 20.2. Illustrative architecture

```mermaid
flowchart TB
    U["User / managed device"] --> EDGE["Identity-aware edge / PEP"]
    EDGE --> APP["HR web / mobile API"]
    APP --> PDP["Policy Engine / Decision service"]
    IDP["IdP / directory"] --> PDP
    MDM["MDM / EDR posture"] --> PDP
    INV["Resource & tenant inventory"] --> PDP
    RISK["Risk / session signals"] --> PDP
    PDP --> PA["Policy Administrator"]
    PA --> EDGE
    APP --> AUTHZ["Object-level authorization"]
    AUTHZ --> DB[("Tenant-aware HR database")]
    JOB["Payroll workload identity"] --> MESH["Service PEP / mesh"]
    MESH --> JOBAPI["Payroll API"]
    JOBAPI --> DB
    APP --> STORE["Private export storage"]
    APP --> AUDIT["Audit / SIEM"]
    PDP --> AUDIT
    ADMIN["Privileged admin"] --> PAM["PAM / JIT / PEP"]
    PAM --> CONTROL["Cloud control plane / KMS"]
```

The diagram is a reference model. In practice, each resource must have a PEP or equivalent enforcement mechanism; job paths, direct storage, and control planes must be included in the threat model.

### 20.3. Hypothetical findings from an assurance review

| Finding | Observation | Status |
| --- | --- | --- |
| **ZT-F01** | Web UI blocks wrong tenant, but direct export API returns files if object ID is known. | Failed – incomplete object-level enforcement. |
| **ZT-F02** | Device posture is read at login; upon EDR quarantine, existing sessions continue downloading data for 30 minutes. | Failed/Partial – revocation latency exceeds hypothetical target. |
| **ZT-F03** | Payroll job uses a dedicated service identity, but DB grants allow reading both tenants' data. | Failed – least privilege and tenant scope. |
| **ZT-F04** | Network segmentation blocks user subnet to DB, but a compromised app host can call many internal services. | Partial – workload segmentation and identity policy missing. |
| **ZT-F05** | Policy engine outage causes gateway to use an unbounded allow cache. | Failed – unbounded fallback. |
| **ZT-F06** | Admin JIT has approvals and expiry, but activation logs have not been tested event-to-alert. | Implemented, unverified. |
| **ZT-F07** | API token validation checks issuer and signature, but one endpoint lacks audience binding. | Failed – resource token validation. |

### 20.4. Analysis and remediation

**ZT-F01 — API export bypass:** move authorization to the backend and check export owner/tenant; protect object storage with private policies; test direct URLs, substituted object IDs, and expired links. Check jobs and caches as well.

**ZT-F02 — stale posture:** set freshness thresholds per resource risk; emit quarantine events to session/policy layers; measure time until PEP denies; test dropped events and MDM outages.

**ZT-F03 — workload scope:** assign DB roles per need and tenant context; isolate workload identities; review direct DB grants, query paths, and job retries; run cross-tenant tests.

**ZT-F04 — lateral movement:** inventory service flows, verify workload identity/mTLS, close unneeded paths, and test from a simulated compromised host.

**ZT-F05 — fail-open cache:** set TTLs and bound fallbacks; deny sensitive actions when unverifiable; design approved availability paths; rehearse PDP/PIP outages.

**ZT-F06 — privileged telemetry:** generate activation/expiry test events, verify alerts and recipients; ensure admins cannot untraceably delete their own logs.

**ZT-F07 — audience:** configure proper resource audiences/token types; run negative tests with tokens meant for other services; check all endpoints sharing the middleware.

### 20.5. Illustrative assurance conclusion

Do not report "Zero Trust implemented" simply because IdP, MDM, VPN, gateway, and service mesh exist. A more accurate conclusion:

> The architecture includes identity, device posture, policy decision, and network segmentation components. However, testing uncovered an API export bypass, overly broad DB privileges for a workload, one endpoint missing audience validation, and an unbounded policy engine fallback. Device quarantine did not revoke sessions within target windows. Therefore, controls are only partially effective within tested scope; prioritize fixing data access paths and re-verifying runtime before concluding target assurance is achieved.

## 21. Sample Zero Trust policy and evidence record

The following YAML is an **educational descriptive template**, not a live configuration for a specific product. Fields must be mapped to the actual policy engine and reviewed against architecture.

```yaml
policy_id: "ZT-HR-PAYROLL-READ-01"
version: "1.3"
owner_role: "HR data security owner"
resource:
  type: "payroll-record"
  classification: "restricted"
  tenant_binding: "trusted-resource-metadata"
action: "read"
subject:
  principal_types: ["human"]
  identity_source: "approved-enterprise-idp"
  account_state: "active"
  required_role: "payroll.reader"
authentication:
  issuer: "registered-issuer"
  audience: "hr-api"
  max_auth_age: "policy-defined"
  mfa_context: "required-for-sensitive-access"
device:
  managed: true
  compliant: true
  posture_freshness: "policy-defined"
context:
  tenant_membership: "must-match-resource"
  risk_state: "below-approved-threshold"
decision:
  effect: "allow"
  conditions:
    - "resource-level authorization"
    - "audit access decision"
fallback:
  policy_engine_unavailable: "deny-sensitive-access"
governance:
  approval_ref: "ZT-APPROVAL-001"
  review_triggers:
    - "resource classification change"
    - "identity/device policy change"
    - "new entry point"
    - "security incident"
evidence:
  requirement_refs: ["ZT-REQ-01", "ZT-REQ-02", "ZT-REQ-04"]
  test_refs: ["ZT-T01", "ZT-T03", "ZT-T05", "ZT-T10"]
  runtime_policy_ref: "EV-ZT-POLICY-01"
```

### 21.1. Sample decision evidence

```yaml
decision_trace_id: "TRACE-ZT-2026-00041"
timestamp: "2026-11-28T10:15:00+07:00"
environment: "staging"
build_ref: "HR-BUILD-124"
policy:
  id: "ZT-HR-PAYROLL-READ-01"
  version: "1.3"
subject_ref: "TEST-USER-A"
device_ref: "TEST-DEVICE-A"
resource_ref: "TEST-PAYROLL-RECORD-A"
action: "read"
inputs:
  identity_state: "active"
  mfa: "satisfied"
  device_posture: "compliant"
  posture_age_seconds: 90
  tenant_membership: "tenant-A"
  resource_tenant: "tenant-A"
  risk_state: "low"
decision:
  effect: "allow"
  conditions_applied: ["resource-level-authorization", "audit"]
pep_result: "enforced"
evidence_ref: "EV-ZT-TEST-01"
limitations:
  - "Test data only"
  - "Does not represent all production entry points"
```

Do not log access tokens, session cookies, secrets, or real payroll data in decision traces. Identity/resource values in the sample are test identifiers; production evidence must be protected per classification and retention rules.

## 22. Java example: resource- and context-aware authorization

The following example illustrates the principle that backends must verify **principal, tenant, action, and resource**. It is not a complete PDP/PEP implementation, nor does it replace token validation or device attestation in middleware.

```java
public final class PayrollAccessService {
    private final MembershipRepository memberships;
    private final DeviceTrustService deviceTrust;
    private final RiskPolicy riskPolicy;
    private final AuditSink audit;

    public PayrollAccessService(
            MembershipRepository memberships,
            DeviceTrustService deviceTrust,
            RiskPolicy riskPolicy,
            AuditSink audit) {
        this.memberships = memberships;
        this.deviceTrust = deviceTrust;
        this.riskPolicy = riskPolicy;
        this.audit = audit;
    }

    public PayrollRecord read(
            VerifiedPrincipal principal,
            VerifiedDevice device,
            UUID recordId) {

        PayrollRecord record = repository.findById(recordId)
                .orElseThrow(() -> new NotFoundException());

        boolean member = memberships.hasRole(
                principal.localId(),
                record.tenantId(),
                "payroll.reader");

        boolean compliant = deviceTrust.isCompliantAndFresh(device);
        boolean acceptableRisk = riskPolicy.isAllowed(
                principal, device, "payroll.read", record);

        if (!member || !compliant || !acceptableRisk) {
            audit.denied(
                    principal.reference(),
                    "payroll.read",
                    record.reference());
            throw new AccessDeniedException();
        }

        audit.allowed(
                principal.reference(),
                "payroll.read",
                record.reference());
        return record;
    }
}
```

**Example limitations:** assumes middleware has validated token/issuer/audience and objects/resources come from trusted sources. Production needs to handle policy freshness, caching, revocation events, timeouts, error handling, audit redaction, data minimization, race conditions, and all other access paths such as exports/jobs/storage. Do not use a long-cached boolean device-compliant flag as proof of current posture.

## 23. Governance, RACI, and exception management

Zero Trust spans multiple teams: identity, endpoint, network, cloud, application, data, security operations, risk owners, and vendors. Clear accountability is required so policies have owners and findings get remediated.

### 23.1. Illustrative RACI

**R** Responsible, **A** Accountable, **C** Consulted, **I** Informed. Each activity below has one A:

| Activity | Leadership (LD) | Product/resource owner (PO) | Identity/Device team (ID) | Platform/Network (PLAT) | Engineering (ENG) | Security/GRC (SEC) | QA/Assessor (QA) | Operations (OPS) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Define assets, criticality, and risk appetite | **A** | **R** | C | C | C | R | I | C |
| Govern identity, MFA, and lifecycle | I | C | **A/R** | C | C | C | C | R |
| Manage device posture and signal freshness | I | C | **A/R** | C | C | C | R | R |
| Design resource authorization | I | **A** | C | C | **R** | C | C | I |
| Design workload identity and segmentation | I | C | R | **A/R** | R | C | C | R |
| Manage policy engine/PEP and policy versions | I | C | R | **A** | R | C | C | R |
| Execute Zero Trust testing | I | C | C | R | R | C | **A/R** | C |
| Operate telemetry and response | I | I | R | R | C | C | C | **A/R** |
| Consolidate assurance and track findings | I | C | C | C | R | **A** | **R** | C |
| Accept residual risk within authority | I | **A** | C | C | C | R | C | C |
| Risks exceeding organizational authority | **A** | R | C | C | C | R | I | C |

### 23.2. Exception governance

Legacy assets may not yet support device posture, older workloads may use long-lived credentials, or vendor devices may be unmanageable. Exceptions require:

- Specific resource, principal, tenant, and flow.
- Rationale, risk scenario, impact, and duration.
- Verifiable compensating controls.
- Properly authorized approver with conflicts of interest reviewed.
- Expiry date, triggers, and review schedule.
- Root-cause elimination plan and retest evidence.

Do not use indefinite exceptions to turn legacy paths into implicit trust. Exceptions also cannot waive legal/contractual obligations or mandatory requirements.

### 23.3. Policy change governance

Each policy needs an owner, version, description, resource scope, tests, approval, deployment evidence, and rollback. When changing policies, evaluate both **security impact and business impact**: false denies can disrupt payroll; false allows can leak data. Canary/gradual rollouts and monitoring can reduce risk where appropriate.

## 24. Metrics: measuring implicit trust reduction and enforcement effectiveness

Metrics require **denominators, scope, sources, timestamps, and interpretation caveats**. Do not use the count of purchased products, agents, or policies as a proxy for Zero Trust maturity.

| KPI/KRI | How to measure | Limitations to state |
| --- | --- | --- |
| **Critical resource inventory coverage** | Critical resources with owner, classification, entry points, and policy refs / total reconciled critical resources. | Incomplete inventory creates falsely high ratios. |
| **Identity lifecycle coverage** | In-scope human/workload identities with owner, lifecycle, and review / total discovered identities. | Does not by itself prove effective permissions are right. |
| **MFA/strong authentication coverage** | Sensitive access paths meeting authentication policy / total applicable paths. | Must account for recovery, bypasses, and sessions. |
| **Device posture coverage** | Sensitive requests/resources with fresh posture signals enforced / total in-scope requests. | Having signals does not guarantee PEPs use them properly. |
| **PEP route coverage** | Critical entry points with verified enforcement / total discovered entry points. | Must include direct APIs, storage, jobs, and admin planes. |
| **Resource authorization test coverage** | Critical resource/action/tenant combinations with positive/negative tests / total combinations in test scope. | Test count does not reflect fixture quality. |
| **Workload identity coverage** | Service-to-service flows using dedicated identities, scoped and lifecycle-reviewed / total flows requiring verification. | mTLS alone does not prove business permissions. |
| **Least privilege drift** | Grants exceeding policy or lacking owners, by severity and finding age. | Must calculate inherited and effective grants. |
| **Revocation latency** | Time from disable/revoke/posture event to PEP deny, segmented by resource class. | Must also measure event propagation failures. |
| **Policy decision freshness** | Requests using in-threshold policy versions and PIP signals / total in-scope requests. | Cache/version drift can be missed if checking config only. |
| **Segmentation verification** | Tested allow/deny flows and reconciled runtime rules / total critical flows. | Does not replace object-level authorization. |
| **Privileged JIT coverage** | Sensitive admin activities using temporary approved/expiring access / total controlled activities. | Break-glass and service admins must be included. |
| **Event-to-response effectiveness** | Test events logged, alerted, triaged, and handled per target / total test events. | Does not reflect false negatives never tested. |
| **Unverified/stale evidence** | Controls with missing, expired, or non-representative post-change evidence. | Must not be counted as Pass. |
| **High-risk finding aging** | High-severity findings not retested/closed by proper authority, by age and blast radius. | Closed ticket does not equal verified. |

### 24.1. Example of a misleading dashboard

An organization reports "95% of applications integrated with SSO." That number does not tell:

- Which APIs remain directly accessible without traversing a PEP.
- Which service accounts hold broad permissions and long-lived credentials.
- Whether device posture is re-evaluated after a device is quarantined.
- Whether backends enforce permissions per record/tenant.
- Whether a policy engine outage causes fail-open.

Reports should separate **identity coverage, PEP coverage, resource authorization, workload controls, revocation latency, segmentation, telemetry, and findings**. Metrics must connect to assets and consequences; never use one composite score to hide a critical flaw on an access path.

### 24.2. Sampling and inference scope

Assessors may sample users, workloads, resources, or request logs. Record methodology, population, selection criteria, time window, coverage ratio, and inference limits. For high-risk paths like admin planes, payroll exports, or KMS, testing all critical principals/permissions may be required instead of random sampling alone.

## 25. Common pitfalls when implementing Zero Trust

| Pitfall | Why assurance is insufficient | How to improve |
| --- | --- | --- |
| Treating Zero Trust as a product. | Tools do not automatically build inventories, proper policies, or ownership. | Build architecture, control objectives, and cross-system governance. |
| Requiring MFA only. | Does not address device compromise, workloads, resource authorization, or bypasses. | Combine identity, device, resource, action, and context. |
| Trusting everything inside VPN/private subnets. | Compromised hosts can still move laterally. | Control each flow and resource; apply segmentation. |
| Protecting only the web gateway. | APIs, jobs, storage, or admin planes may take other paths. | Reconcile entry points and test for bypasses. |
| Using overly broad shared roles. | One compromised identity creates a huge blast radius. | Unique workload identities, least privilege, and access reviews. |
| Checking only token signatures. | Misses issuer/audience/scope, tenant, and object authorization. | Validate per resource contract and run negative tests. |
| Treating mTLS as authorization. | A valid peer can still invoke actions outside its duty. | Identity + action/resource policy at the service. |
| Caching device posture indefinitely. | Quarantined devices keep active sessions. | Freshness thresholds, event re-evaluation, and revocation tests. |
| Allowing on policy engine outage for uptime. | Creates uncontrolled fail-open paths. | Bounded fallbacks, deny sensitive actions, and DR design. |
| Not measuring revocation latency. | "Continuous" is just a label without time criteria. | Measure event-to-enforcement per resource risk. |
| Checking only policy files. | Runtime may differ due to drift, caches, or bypasses. | Runtime reconciliation and behavioral tests. |
| Using a single composite Zero Trust score. | Severe flaws can be masked by good percentages elsewhere. | Report by asset, risk, control, and gaps. |
| Ignoring legacy/third-party paths. | Implicit trust persists in poorly managed systems. | Inventory, exception owners, deadlines, and compensating controls. |
| Assuming logs mean good detection. | Alerts/triage/response may be missing or logs dropping events. | Event-to-alert-to-response tests. |
| Closing findings upon deployment. | Does not prove PEPs enforce correctly at runtime. | Retests, effective state checks, and independent verifiers. |
| Big-bang rollout without staging. | Can cause outages or lock out legitimate users. | Risk-based prioritization, canaries, rollbacks, and monitoring. |

## 26. Practical exercise: designing Zero Trust for a multi-tenant HR platform

**Context:** an HR SaaS serves multiple enterprises. Users include employees, HR, payroll, support, and administrators. Components include web/mobile, API gateway, microservices, databases, object storage, queues, KMS, CI/CD, backups, and analytics systems. Infrastructure has a VPN and private subnets, though some APIs and service accounts were created earlier.

During review, the team discovers:

- Users have MFA, yet some API endpoints do not check object tenant.
- Devices quarantined by EDR still retain valid application sessions.
- The payroll job uses a service account with read access to the entire database.
- An application host can directly call multiple internal services.
- The gateway uses an unbounded allow cache when the policy engine times out.
- Admins hold standing privileges on the cloud control plane.
- Audits log logins, but not exports or deny decisions.
- A support vendor uses a shared account without a sponsor or expiry.

### Tasks

1. **Build inventory:** identify users, devices, workloads, resources, APIs, network flows, admin planes, and third parties; state data sources and unreconciled items.
2. **Draw architecture:** mark PEP, PDP/PE, PA, PIP, identity sources, device management, resources, and audit pipeline.
3. **Threat model:** write at least eight risk scenarios, covering stolen identity, stale posture, lateral movement, workload privileges, API BOLA, fail-open, admin misuse, and vendor access.
4. **Write requirements:** at least eight requirements with pass/fail criteria, owners, resource scope, and evidence refs.
5. **Design policies:** create decision tables for users, workloads, and admins; specify allow, deny, and allow-with-conditions.
6. **Build test plan:** select at least 12 tests from ZT-T01 through ZT-T18; include positive, negative, revocation, outage, and bypass tests.
7. **Verify PEP coverage:** locate all entry points including direct storage, APIs, jobs, databases, and control planes; explain which paths lack enforcement.
8. **Build evidence manifest:** record build/policy version, environment, source, time, synthetic test identities, expected/actual, limitations, and protected storage ref.
9. **Handle findings:** propose containment/remediation for API BOLA, broad service roles, stale posture, and fail-open; identify verifiers and closure criteria.
10. **Manage exceptions:** address the shared vendor account or legacy workload lacking identity; document owner, expiry, compensating controls, and replacement plan.
11. **Measure effectiveness:** propose metrics for PEP coverage, revocation latency, least privilege, workload identity, and event-to-response.
12. **Report:** conclude which parts are Pass, Partial, Failed, Implemented-unverified, and Unknown; do not call the system "complete Zero Trust" merely because VPN, MFA, and gateway exist.

**Passing criteria:** an independent reviewer can trace **resource -> threat/risk -> requirement -> identity/context/policy -> PEP enforcement -> test/evidence -> finding/remediation -> residual risk -> decision**, understanding verified paths and remaining gaps. Use synthetic accounts, devices, and data; all fault tests must remain within authorized scope.

## 27. Self-check questions

**1. What is Zero Trust?**  
An architectural approach granting no implicit trust based on network location; every access request is evaluated based on identity, device/workload, resource, action, context, and policy.

**2. Does Zero Trust mean removing VPNs and firewalls?**  
No. They still protect transport and limit network exposure, but do not automatically grant access to resources.

**3. How do authentication and authorization differ?**  
Authentication verifies the subject; authorization decides what the subject may do on a specific resource under given conditions.

**4. What do PEP, PE, PA, and PIP do?**  
PEP enforces; PE evaluates policy; PA orchestrates establishing/terminating access paths; PIP supplies input data for decisions.

**5. Is mTLS sufficient to prove a service is allowed to read a database?**  
No. mTLS authenticates peers and protects channels per a trust model; authorization by service identity, action, resource, and scope is still required.

**6. Should device posture be evaluated only once at login?**  
No. Freshness and update events are needed; when posture changes, sessions/resource policies may need re-evaluation or revocation.

**7. Why must direct API and storage paths be checked?**  
Because users or workloads can bypass UIs/gateways; every in-scope entry point must be protected by corresponding enforcement.

**8. How does workload identity differ from a shared service account?**  
Workload identity binds credentials to a specific workload, scope, and lifecycle; shared accounts make actor attribution, permission scoping, and revocation difficult.

**9. Should a policy engine timeout default to allow?**  
Not for sensitive actions. Fail-safe behavior or clearly bounded, approved, and tested fallbacks are required.

**10. How is continuous verification proven?**  
Measure signal freshness, event propagation, policy re-evaluation, PEP enforcement, and revocation times; also test delayed or lost events.

**11. Does network segmentation replace object-level authorization?**  
No. Segmentation limits connection paths; applications/APIs still must verify permissions per object and tenant.

**12. Does a reviewed policy file prove runtime enforcement?**  
No. Deployed policy versions, PEP coverage, effective permissions, and behavioral tests must be reconciled.

**13. Can Zero Trust be concluded as achieved because there have been no incidents?**  
No. Lack of incidents does not prove control effectiveness; active testing, evidence coverage, and gap analysis are required.

**14. When may residual risk be lowered after fixing a PEP?**  
Once runtime behavior at the right resources/entry points is verified, positive/negative tests pass, and authorized personnel evaluate the remaining risk.

## 28. Summary

**Zero Trust is a way of designing and operating access based on explicit verification, least privilege, assuming breach, and protecting close to each resource.** It combines user/workload identities, device states, context, resource policies, PEP/PDP/PIP, segmentation, continuous evaluation, telemetry, and revocability. Zero Trust is not a product, does not eliminate all risk, and does not replace controls such as encryption, data protection, backups, or response.

In **SECURITY_SECURITY_ASSURANCE**, organizations must prove the chain **inventory -> threat/risk -> requirement -> policy/design -> identity/device/workload signals -> PEP enforcement -> positive/negative tests -> telemetry/response -> findings/remediation/retest -> residual risk -> decision and continuous monitoring**. Only by knowing precisely which resources are protected, which paths enforce policy, whether inputs are trustworthy, and whether revocations take effect can an organization make an evidence-based Zero Trust conclusion rather than relying on product names or architectural claims.
