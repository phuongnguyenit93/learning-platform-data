# Protecting the Control Plane

The **control plane** comprises the components that **govern, configure, and orchestrate** system behavior: granting permissions, deploying workloads, updating configurations, managing infrastructure, routing traffic, publishing policies, and driving incident recovery. The **data plane** handles actual user traffic and business operations, such as customer-facing APIs, request-forwarding proxies, and order-processing workers.

When a business API overloads, impact can stay contained to one feature. When the control plane is compromised or rendered unavailable, attackers can alter permissions, wipe resources, push broken configurations globally, or lock operators out of fixing faults. Therefore, **protecting the control plane is both a security requirement and an availability requirement**, far beyond putting a password on an admin dashboard.

Within the **Availability design** chapter of the **Secure Design Principles** module, this design applies **least privilege, secure defaults, defense in depth, trust-boundary enforcement, attack-surface reduction, and fail-secure error handling**. The goal is preserving control and recovery capabilities even during attacks, misconfigurations, or infrastructure dependency failures.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish control plane, data plane, and management interfaces; identify critical control assets.
2. Map trust boundaries, identities, and modification authorities along administrative paths.
3. Design least-privilege authentication, authorization, and secret management for operators, pipelines, and service accounts.
4. Defend management APIs, configuration stores, workload orchestrators, and policy engines against unauthorized access, overload, misconfiguration, and cascading failures.
5. Design continuity and recovery mechanisms for admin access, configurations, and desired state when the control plane degrades or goes down.
6. Build tests, monitoring, drills, and pre-production checklists.

## 1. What Makes Up the Control Plane?

Not every product runs a single standalone control plane. The boundary is defined by **control authority and blast radius**, not service names.

| Component | Example control-plane functions | Consequence if compromised or unavailable |
|---|---|---|
| Cloud/infrastructure management API | Create/delete VMs, networks, buckets, keys, accounts | Infrastructure loss, data exposure, or inability to scale/recover |
| IAM and administrative identity | Assign roles, edit policies, rotate credentials | Privilege escalation; legitimate admins locked out |
| Orchestrator | Kubernetes API server, scheduler, controller manager, cluster ops | Malicious workloads deployed, deployments wiped, orchestration stalled |
| Service discovery & configuration | Registries, feature flags, config distribution | Misrouted traffic, widespread outage from bad config rollout |
| Network control plane | Authoritative DNS, route policies, load-balancer config, mesh control | Routing blackouts or misapplied network policies |
| CI/CD and GitOps | Deployment pipelines, config-sync controllers | Widespread rollout of unapproved code or manifests |
| Key/secret management | KMS, secret managers, vault policies/rotation | Loss of decryption capability or secret abuse |
| Monitoring / incident tooling | Alert rules, automation, rollback triggers | Concealed incidents, disabled defenses, or blocked recovery |

One component can act as **data plane** for one layer and **control plane** for another. For example, a config-distribution API serves HTTP requests like any standard service, yet its responses dictate behavior across every workload. Protect it according to its **real downstream authority**.

### 1.1. Separating Data Paths from Control Paths

```mermaid
flowchart TD
    O["Admins / CI-CD / Automation"] --> I["Identity, MFA, administrative privileges"]
    I --> M["Management API / Policy / Config"]
    M --> C["Control plane: scheduler, controller, registry"]
    C -. "config / desired state" .-> D["Data plane: API, proxy, workers"]
    U["Users / Internet"] --> D
    D --> B[("Business database")]
    M --> A[("Audit, config history")]

    classDef control fill:#eef4ff,stroke:#315f9c,color:#162945;
    class I,M,C control;
```

Dashed lines transmit configuration or orchestration state. **Normal user traffic should not depend on hitting the control plane on every request** when architecture allows decoupling execution from administration. This separation lets the data plane survive certain control-plane outages, though launching new workloads, pushing config changes, failing over, or recovering may still rely on the control plane.

## 2. Threat Model: Protected Assets and Security Objectives

Evaluate at least three properties:

- **Confidentiality:** who can read configs, topologies, keys, admin logs, and privileged access records?
- **Integrity:** who can modify policies, routing, cluster state, container images, or resources?
- **Availability:** who can exhaust control-plane CPU/connections/storage, lock out admins, or destroy recovery paths?

Five representative scenarios:

| Scenario | Attack/failure vector | Impact | Control objective |
|---|---|---|---|
| Admin account compromised | Phishing, leaked credentials, over-broad privileges | Deleted deployments, altered IAM, disabled audits | Strong authn, least privilege, approval on sensitive edits |
| Management API exposed to Internet | Wide network exposure, uncapped requests, weak policies | Privilege probing, vulnerability exploits, API server DoS | Narrow network sources, harden network and API layers |
| Poisoned CI/CD pipeline | Untrusted workflows or dependencies | Malicious manifests/images pushed broadly | Separate CI/CD privileges, provenance, code review |
| Control plane loses quorum/state store | Regional failure, full disk, expired cert, partition | Cannot change config, scale, or launch workloads | Proper HA design, tested backup/restore drills |
| Bad config propagates globally | Broken routing, policy, or admission rule | Widespread request errors, hard rollbacks | Validation, staged rollouts, verified rollbacks |

**Do not confuse "services are still returning 200" with "the system can still recover."** A cluster can keep serving traffic from existing pods while its control plane is dead; only when pods crash or routes must shift do teams discover orchestration is gone.

## 3. Mapping Trust Boundaries

Trace administrative paths individually:

1. **Admin device -> identity provider:** can identity be spoofed, is phishing-resistant MFA enforced, and is account/device posture still valid?
2. **Admin -> management API:** which people, devices, and networks may connect? Are privileges scoped by environment, tenant, and action?
3. **CI/CD -> cloud/Kubernetes:** do pipelines hold distinct workload identities with short-lived, environment-scoped tokens?
4. **Controllers -> API server and state store:** do service accounts hold narrow permissions and mutually verify peers? Can they create or alter dangerous resources?
5. **Control plane -> data plane:** do configs come from authenticated sources, carry versions, and pass validation before applying?
6. **Control plane -> backups and monitoring:** can a compromised control-plane account wipe backups and erase forensic logs?
7. **Emergency path -> recovery rights:** can on-call responders intervene safely if SSO, DNS, proxies, or normal management networks fail?

Putting an API server on a private subnet is **one defense layer**, not a substitute for authentication and authorization. A compromised internal workload can still probe management endpoints if network policies and service identities permit it.

### 3.1. Tiering Administrative Authority

| Operation tier | Examples | Design requirements |
|---|---|---|
| Observability | View workload health, alerts, deploy history | Read-only privileges; scrub sensitive fields |
| Scoped operations | Restart a deployment inside an assigned namespace | Namespace/resource/action scoping and audit |
| Product delivery | Deploy images, update replicas/feature flags | Peer review, authenticated pipelines, staged rollout/rollback |
| Platform administration | Edit network policies, cluster RBAC, DNS configs | Dedicated roles, blast-radius checks, approvals where needed |
| Break-glass / top privilege | Edit root IAM, KMS policies, rebuild control plane | Just-in-time access, audited break-glass, strict secret protection |

"Read logs" permission can still leak secrets if logs capture credentials. Scope privileges by **actual readable data and executable blast radius**, not merely role names.

## 4. Protecting Identities and Administrative Permissions

### 4.1. Human Operators

- Use individual named identities instead of shared admin accounts; tie every change to an accountable human.
- Require strong MFA—preferring phishing-resistant methods for high-privilege roles; cap session lifetimes and enforce device posture by risk.
- Separate permissions across production/staging, tenants, and resource groups. Log viewers need no rights to edit IAM or delete clusters.
- Grant elevated privileges via *just-in-time access* wherever feasible; auto-revoke when sessions expire or tasks finish.
- Gate high-impact operations (cluster deletion, KMS policy edits, superuser grants) with extra confirmations, approvals, or separation of duties.
- Log verified actor, action, target resource, source, and outcome; isolate audit logs from operators holding routine deploy rights.

### 4.2. Service Accounts, Controllers, and CI/CD

A build pipeline **rarely needs production deploy privileges**. A controller watching deployments in namespace A needs no access to read every cluster secret.

Core practices:

1. Assign **distinct workload identities** per component, environment, and role; eliminate shared static runner keys.
2. Grant strictly required actions, resources, namespaces/projects, and lifetimes; audit `create/get/patch/delete` separately.
3. Prefer short-lived credentials, OIDC federation, or attested workload identities over long-lived cloud keys in CI.
4. Disable automatic mounting of service-account tokens onto Pods that never call management APIs; protect token files and read permissions.
5. Guard impersonation, token exchange, role assumption, and indirect paths letting a service account escalate its own privileges.
6. Restrict controllers/automation from altering security policies, admission webhooks, nodes, namespaces, or secrets unless strictly needed.

**Anti-escalation rule:** inspect not just direct verbs, but rights to **create or modify resources that grant higher authority**—such as launching Pods running privileged service accounts or editing role bindings.

### 4.3. Example Restricted Kubernetes RBAC

This manifest grants **Pod read-only access** to a service account inside namespace `team-a`, denying secret reads and workload edits:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-observer
  namespace: team-a
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: team-a
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observer
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: pod-observer
    namespace: team-a
roleRef:
  kind: Role
  name: pod-observer
  apiGroup: rbac.authorization.k8s.io
```

`automountServiceAccountToken: false` intentionally **omits automatic token mounting** on Pods using this service account. If an app legitimately needs the Kubernetes API, bind an explicitly scoped, audience-restricted, short-lived token path for that Pod alone—never delete controls simply because an app lacked access. This snippet illustrates isolated RBAC only; audit **all other role bindings** attached to the identity in real clusters.

## 5. Reducing the Management API Attack Surface

Management APIs wield broad change authority. Every unnecessary exposed path expands exploitation and DoS risk.

| Layer | Design control | What to avoid |
|---|---|---|
| Network | Private endpoints, segmentation, firewall/allowlists for managed origins, secure admin bastions/tunnels | Exposing management APIs to the public Internet for convenience |
| TLS and identity | Verified TLS, admin/workload authn, peer verification, audience-bound tokens | Disabling cert verification or using shared unrestricted tokens |
| Authorization | Role/attribute/resource-scoped deny-by-default enforced per action | Assuming "inside internal network" implies permission to edit |
| API input | Strict schemas, field allowlists, body caps, validation, idempotency | Arbitrary payloads or mass-assignment of privilege fields |
| Rate/resources | Per-principal/action quotas & concurrency, request deadlines, max inflight, size caps | Counting raw calls without capping expensive operations |
| Hygiene | Maintain endpoint inventory, disable unused alpha/debug features, patch promptly | Leaving legacy debug/admin endpoints open and unmonitored |

Define **approved access sources** up front; in hybrid setups crossing VPNs, bastions, private links, or management proxies, audit alternate routes, break-glass paths, and automation connections alike.

### 5.1. Bounding High-Cost Operations

Listing all cluster objects, dumping vast event histories, mutating thousands of resources, pushing cluster-wide configs, or spawning massive workload batches burn heavy resources. Bound:

- Manifest sizes, batch object counts, and concurrent mutations.
- Policy/admission evaluation budgets, webhook fan-out, and retry caps.
- Requests per principal and global control-plane ceiling.
- Watch/event stream volume and state storage growth.
- Blast radius across multiple regions or tenants; add approval gates and phased rollouts.

**Rate limiting never replaces authorization.** An attacker needs only one or two privileged requests to break a cluster; per-action, per-resource authorization remains essential.

## 6. Safe Configuration and Change Management

Many availability outages stem from **authorized changes with bad content**: wrong namespace, broken global routing, policy blocking secret fetches, or crash-looping deployments.

A safe change pipeline includes:

1. **Authoritative config source:** versioned manifests or desired state with clear write ownership and sync controls.
2. **Validation:** syntax, schema, permissions, dependencies, compatibility, and resource-impact checks.
3. **Risk-tiered review and approval:** IAM, networking, KMS, admission rules, and wide orchestration edits demand stricter scrutiny than routine tweaks.
4. **Progressive rollout:** canaries or scoped waves gated by live metrics and error budgets before expanding.
5. **Rollback or roll-forward:** retain known-good config versions and practice low-friction, access-controlled recovery steps.
6. **Auditing:** record who changed what, at which version, deployed where, by which pipeline, and final outcome.

### 6.1. GitOps and CI/CD Are Not Automatically Secure

GitOps restores desired state and tracks history, yet open repo write access or sloppy controller permissions still hand attackers total control. Secure simultaneously:

- Branch protection, mandatory reviewers, committer identity, repo tokens, and protected policy files.
- Pull-request workflows from untrusted forks; never expose production secrets or cloud roles to untrusted build steps.
- Image/artifact provenance, registry push permissions, and immutable digest pinning.
- GitOps controller identity, allowed target namespaces, and creation of privileged cluster objects.
- Secret hygiene across manifests, pipeline logs, and artifacts; never commit plaintext secrets.

**A validly merged PR does not prove every change is safe to apply everywhere at once.** Independent validation and progressive rollouts remain vital.

### 6.2. Admission Control: Strong Guardrail, Potential Bottleneck

In orchestration platforms, admission webhooks block non-compliant workloads. Yet a slow or dead webhook can freeze all Pod/resource creation and updates.

Design principles:

- Narrow **matching scope** by resource, operation, namespace, and request type; avoid needlessly gating recovery components needed to fix admission itself.
- Enforce finite timeouts, scale webhook replicas, watch latency, and protect backend dependencies.
- Choose **fail closed** for sensitive mutations requiring mandatory enforcement; permit fail open strictly on low-risk policies with explicit approval and compensating checks.
- Maintain an authorized, tested policy fix/rollback path when webhooks fail; log every skipped evaluation clearly.
- Test webhook ordering, version upgrades/rollbacks, compatibility, and cluster bootstrap/recovery scenarios.

No single `failurePolicy` or timeout suits every webhook. Weigh **security impact of bypassing** against **availability impact of blocking**, while preserving a safely governed recovery path.

## 7. Defense in Depth for Kubernetes and Orchestration Infrastructure

Apply controls aligned with actual architecture and shared responsibility between cloud providers and operations teams. Never assume managed Kubernetes exposes or lets you tune every control-plane component directly.

| Area | Controls to evaluate | Availability impact |
|---|---|---|
| API server access | Private endpoints, identity & RBAC, TLS, audits, rate/origin limits | Curbs probing/DoS; protects mutation authority |
| etcd or state store | TLS/mTLS, least-privilege access, encryption at rest where supported, quorum, backups | Protects desired state and recoverability |
| Scheduler/controllers | Dedicated workload permissions, health probes, resource reservations, HA | Stops one buggy controller from stalling orchestration |
| Admission/webhooks | Timeouts, HA, narrow scope, policy versioning, rollback path | Prevents bad policies from wedging updates/scaling |
| Nodes/kubelet | Authn, authz, network policies, patching, restricted host privileges | Blocks lateral movement from compromised Pods to control plane |
| Third-party CRDs/controllers | Review cluster-wide permissions, compatibility, quotas, lifecycle | Limits blast radius of buggy or malicious controllers |
| Observability | API audits, events, saturation metrics, cert expiration, quorum health | Early detection and safe recovery |

In managed control planes, map **shared responsibility**: which layers the provider runs vs. what you own—IAM, endpoint exposure, Kubernetes RBAC, admission, network policies, data/state backups, and workloads. "Managed" never guarantees every security box is checked.

### 7.1. Protecting the State Store and Recoverability

Control-plane state stores hold workload definitions, configurations, and sometimes secrets or secret references. Enforce:

- Authenticated, encrypted peer connections; minimal direct read/write rights on the state store.
- Quorum nodes spread across genuine failure domains rather than packed onto one host or zone.
- Monitoring for store latency, disk usage, write throughput, sync errors, disk health, and cert expiry.
- Consistent, access-controlled, encrypted backups paired with verified restore tests.
- Never "hot-patch the state store directly" via unsupported shortcuts; mutate via audited APIs and controlled workflows.

**Quorum does not mean merely running extra replicas**: three nodes packed into one failing zone still lose quorum together. Conversely, excessive cross-region latency hurts write stability. Align topology with the product's consistency and failure-domain guarantees.

## 8. Designing Availability: What Happens to the Data Plane When the Control Plane Fails?

Ask concretely: **If the control plane goes unreachable for 20 minutes, what keeps running and what stops?**

| Activity | Can it continue if control plane fails? | Dependencies to check |
|---|---|---|
| Serving requests from running workloads | Usually yes in decoupled architectures | No per-request control-plane dependency; routes/certs remain valid |
| Launching new Pods/VMs or autoscaling | Usually impacted | Scheduler, controllers, cloud management APIs |
| Updating configuration or routing | Likely disrupted | Config push, service discovery, mesh control |
| Recovering from dead nodes | Severely disrupted | Controllers needed to detect loss and reschedule workloads |
| Logins or permission checks | Depends on design | Centralized per-request IAM/PDP calls fail alongside control plane |
| Rolling back bad deployments | Likely blocked | Access to management API, registry, config store |
| Investigating and mitigating incidents | Degraded | Audit/monitoring/incident tooling and backup admin access |

Resilient designs verify **real runtime dependencies** instead of assuming data planes automatically survive control-plane outages. Cached proxy configs keep forwarding existing traffic, yet newly booted proxies need config pulls, and expiring tokens/certificates will eventually halt the data plane.

### 8.1. Decoupling Control Paths from Serving Paths

- Keep routine user requests from calling cluster management APIs on every request unless strictly needed.
- Distribute authenticated, versioned configs with bounded TTLs appropriate to sensitivity; never apply stale security configs forever.
- Separate networks, resource pools, and quotas between user traffic and control operations so Internet floods cannot starve admin connections/threads.
- Reserve minimum capacity for health, rollbacks, policy updates, and recovery near saturation—under strict authorization and monitoring.
- Define policies for lost config feeds: when workloads may run on known-good state vs. when they must halt because critical data/permissions cannot be verified.

### 8.2. Balancing Fail-Closed and Continuity

**Fail closed** prevents executing **unverified changes**. Yet shutting down the entire data plane on every control-plane blip creates needless outages. Tier decisions cleanly:

1. **Sensitive control-plane edits** (IAM, keys, policies, cluster roles): reject whenever authority or validity cannot be confirmed.
2. **Workloads holding valid current config**: may continue serving within policy-defined known-good bounds and lifetimes if no fresh checks are mandated.
3. **High-risk actions needing live verification**: never rely on expired caches or skip checks just to finish.
4. **Emergency recovery**: protected break-glass authority with strict audits and time bounds rather than granting open privileges when identity fails.

Document **decision criteria, max stale duration, and re-sync procedures** once the control plane returns.

## 9. High Availability and Eliminating Single Points of Failure

Replicating the management API frontend alone does not achieve HA. Inspect the entire chain:

```mermaid
flowchart LR
    A["Admin / CI-CD"] --> B["Auth path / IAM"]
    B --> C["Management entry point"]
    C --> D["API server replicas"]
    D --> E["State store / quorum"]
    D --> F["Admission / policy"]
    D --> G["Cloud APIs / provider"]
    D --> H["Audit / telemetry"]
```

SPOFs often hide in IAM, DNS, certificates, admin proxies, state stores, webhooks, KMS, or recovery pipelines. Engineer:

- Multi-failure-domain placement for replicas and control components matched to product semantics.
- Independent/redundant management entry paths so recovery tools do not depend exclusively on the broken component.
- Backend capacity/stability matching frontend scaling across state stores, admission, and IAM.
- Elimination of circular dependencies (e.g., service A needs DNS B to start while B needs a secret issued only by A).
- Automated cert/key lifecycle tracking and early expiry alerts before control links snap.
- Tested upgrade/rollback compatibility across APIs, controllers, state schemas, and webhooks.

### 9.1. RTO, RPO, and Recovery Scope

- **RTO (Recovery Time Objective):** target duration to restore control capabilities.
- **RPO (Recovery Point Objective):** acceptable state/configuration loss when restoring from backup.

Tie both to **concrete capabilities**: "deploy new workloads," "update routing," "revoke leaked credentials," and "rebuild whole cluster" carry distinct priorities. Claiming a 30-minute RTO without a working admin login path when IAM is down fails reality.

## 10. Backups, Restores, and Break-Glass Access

### 10.1. Control-Plane Backups Must Actually Restore

Useful backups satisfy four conditions:

1. **Completeness:** capture desired config state, policies, identities, keys/key-recovery plans, and dependencies—never confuse app config snapshots with business DB backups.
2. **Consistency:** taken using product-safe snapshot mechanisms readable at the target restore version.
3. **Independent protection:** daily operational accounts cannot delete/tamper with backups; encrypt, restrict IAM, and use immutability or cross-domain isolation where suitable.
4. **Tested restores:** maintained runbooks, isolated drill environments, named owners, measured timings, and post-restore validation.

Having backups while losing the certificates, KMS keys, or identity bindings required to decrypt or boot leaves the control plane dead. Never test restores directly on live production; use controlled drill environments.

### 10.2. Emergency Access (*Break-Glass*)

When IAM/SSO, corporate networks, or JIT access fails, responders need pre-approved recovery access. Break-glass accounts carry extreme privilege risk and must:

- Serve strictly declared emergencies, store credentials outside the failing infrastructure path, and use strong hardware/cryptographic protection.
- Restrict activation authority, custody lists, granted permissions, and operational scope.
- Emit independent/tamper-evident audit trails even when central logging degrades, with mandatory post-incident review.
- Undergo periodic controlled drills and immediate credential rotation/revocation after every use.
- Never double as routine ops accounts or shortcuts around peer approvals.

Never leave break-glass procedures untested on paper: verify they actually work when DNS, IdP, or standard APIs are offline.

## 11. Monitoring Control Behavior and Detecting Incidents

Key signals to watch:

| Category | Signals | Meaning |
|---|---|---|
| Management API | Request rate, `401/403/429/5xx`, p95/p99 latency, inflight, payload size | Probing, overload, buggy clients, or control degradation |
| Authn/authz | Failed logins, MFA events, role-binding edits, new grants, impersonation | Privilege escalation or anomalous admin access |
| Config/deploy | Policy edits, route edits, failed deploys, rollbacks, config drift | Risky changes or broken configs |
| State store | Quorum state, disk usage, write latency, leader elections, replication health | Risk of inconsistency or write stalls |
| Scheduler/controllers | Queue depth, reconcile lag/errors, restarts, backlogs | Inability to apply desired state or heal workloads |
| Admission/IAM dependencies | Timeouts, latency, error rates, certificate expiration | Single webhook or IdP threatening cluster-wide changes |
| Backup/recovery | Backup age, job failures, restore tests, measured RTO/RPO | Unproven recoverability |

**Separate audit access from routine deploy rights**: operators who push code/configs must not be able to turn off logs or erase evidence of their own actions. Capture subject, action, resource, result, timestamp, source, correlation ID, and policy version—while omitting access tokens, private keys, secrets, and unnecessary sensitive payloads.

### 11.1. High-Priority Alerts

- Broad admin grants or usage, especially off-hours or from unfamiliar origins.
- Role-binding changes to top roles, KMS/secret policy edits, disabled logging, broad network-policy changes.
- Sudden bursts of `delete/patch` calls or rapid repetitive config edits.
- Control-plane API slowdowns/errors paired with rising controller queue backlogs.
- Repeated admission-webhook timeouts; approaching certificate expiry on controllers or management endpoints.
- Failed or overdue backups breaching recovery targets.

Correlate alerts with deploy calendars and approved changes to limit alert fatigue, while still auditing all high-privilege actions even during planned maintenance.

## 12. Practical Scenario: One Bad Policy Locks Up an Entire Cluster

**Context:** a platform team runs a Kubernetes cluster serving three product groups. They deploy a new admission webhook enforcing Pod resource limits. The webhook runs as a single replica with a soon-to-expire cert, configured to reject any Pod create/update on failure—and the webhook Pod itself runs inside the same cluster.

When the webhook dies:

1. Creating new Pods fails because the API server gets no admission verdict.
2. Existing Pods keep serving traffic, yet crashed Pods fail to reschedule.
3. Operators try deploying a fix for the webhook, only for the webhook itself to block creating the replacement Pod.
4. Stacked API/controller retries amplify pressure across the API server.

**The design flaw** is not the goal of "enforcing resource limits," but **unrestricted blocking scope and circular recovery dependencies**.

### 12.1. Safer Design Approach

| Aspect | Improvement |
|---|---|
| Scope | Match only target Pod types, namespaces, and operations; evaluate controlled exclusions for bootstrap/recovery namespaces |
| Webhook HA | Multiple replicas across failure domains, reserved resources, PDBs, and appropriate HA setup |
| Timeouts & load | Finite deadlines, latency benchmarks, request bounds, saturation monitoring |
| Failure handling | Fail closed on security-critical checks; analyze low-risk cases individually for approved degradation behavior |
| Policy governance | Versioning, pre-deploy validation, scoped canaries, independent rollbacks |
| Identity/certs | Monitoring, verified auto-renewal, least-privilege access |
| Recovery | Controlled break-glass runbook able to restore/bypass the broken webhook safely without relying on it |

Exclusions must never let arbitrary workloads slap on a "recovery" label to dodge policy. Recovery exemptions must bind to verified principals, protected namespaces, or trusted controls with strict auditing.

### 12.2. Architecture Review Questions

1. Who can modify admission webhooks and policies? Can a CI service account disable every policy globally?
2. Which operations survive if a webhook or API server fails? Are critical recovery actions blocked?
3. Do webhooks and state stores hold enough capacity if hundreds of Pods restart together?
4. How are webhook certificates/CAs managed, monitored, and rotated/recovered?
5. Can you roll back if the GitOps controller or standard IdP is down?
6. How are policy edits, break-glass activations, recovery steps, and post-incident checks audited?

## 13. Test Suite and Drills

| Test case | Scenario | Expected outcome |
|---|---|---|
| Least privilege | Pod-observer SA tries creating a Deployment or reading Secrets | Denied; zero indirect escalation paths |
| External access | Internet client hits management API outside approved admin path | Unreachable or blocked by authn and network policies |
| Leaked CI credential | CI token attempts out-of-scope production cluster edits | Denied; revocable and audited |
| Broad role binding | Change requests cluster-admin privileges | Gated by review/policy and clearly alerted |
| API flood | High-rate list/watch or object creation calls | Rate/quota/resource caps protect latency and state store |
| Bad rollout | Broken manifest/policy triggers Pod crash loops | Detected early, blast radius contained, rollback succeeds |
| Admission down | Webhook times out / stops | Behavior matches policy without permanently blocking recovery paths |
| Control plane down | API server unreachable for simulated window | Existing workloads run per policy; known degraded controls documented |
| State-store quorum | Loss of one failure domain within HA model | Zero state loss past RPO; recovers per plan |
| Backup failure | Backup overdue or unreadable | Fires alert; RPO marked unmet |
| Restore drill | Restore isolated environment from backup | Control plane and credentials operate cleanly; real RTO/RPO measured |
| IAM/SSO down | Normal auth path fails | Break-glass activates cleanly via protected workflow |
| Audit tampering | Deploy-capable account tries disabling/deleting audit history | Blocked from erasing trails; triggers security alert |
| Expired cert | Control component cert expires during drill | Early warnings fired; rotation/recovery procedure succeeds |
| Multi-tenant | Tenant A drives excessive workload/quota churn | Tenant B and platform administration retain planned capacity |

**Test objective:** prove the architecture **blocks unauthorized mutations, absorbs control load, and recovers under control**. Seeing one replica restart is not proof of HA.

## 14. Pre-Deployment Checklist

- [ ] Inventoried all systems governing IAM, infrastructure, config, routing, workloads, keys, and backups.
- [ ] Mapped trust boundaries and admin paths for humans, pipelines, controllers, and internal services.
- [ ] Management APIs kept off broad exposure with strong authn, TLS, source restrictions, and resource-level authz.
- [ ] Individual and workload identities separated, least-privileged, and scoped by env/tenant/action; checked for indirect escalation.
- [ ] Sensitive mutations protected by review, audits, JIT access, or separation of duties matching risk.
- [ ] CI/CD, GitOps, artifact registries, secrets, and policies hardened against untrusted inputs.
- [ ] Configurations versioned, pre-validated, staged in rollouts, and backed by tested rollbacks.
- [ ] Admission/policy engines scoped with finite timeouts, HA, and recovery paths free of unbreakable circular dependencies.
- [ ] Control plane enforces resource reservations, rate limits, queue/concurrency caps, and saturation metrics.
- [ ] Analyzed exactly which data-plane behaviors continue when the control plane, IAM, state store, or KMS fail.
- [ ] Designed HA across real failure domains with protected quorum/state stores, backups, and restore drills.
- [ ] Defined concrete RTO/RPO per critical control operation backed by measured exercise results.
- [ ] Protected, scoped, audited, and regularly drilled break-glass access.
- [ ] Monitored privileged operations, policy/routing edits, orchestration errors, certificate expiry, and backup failures.
- [ ] Tested permissions, overload, bad rollouts, dependency outages, recovery, and data-plane survival during control-plane loss.

## Takeaways

**Because the control plane shapes the entire system**, both privilege compromise and loss of availability cause sweeping outages. Protecting it demands simultaneously **narrowing administrative paths, enforcing strong authn, restricting privileges, governing changes, preventing resource exhaustion, and preparing tested recovery paths**. Good design lets the data plane keep serving safely during control-plane degradation while sensitive mutations remain verified and audited—turning least privilege, secure defaults, and defense in depth into fault-tolerant, recoverable operations before deployment.
