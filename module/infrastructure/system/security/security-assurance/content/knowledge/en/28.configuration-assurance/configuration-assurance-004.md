# Runtime Configuration in Configuration Assurance

## 1. Why is runtime configuration a security assurance topic?

A development team inspects the Invoice SaaS repository and sees that the security configuration looks right: APIs require authentication, TLS is enabled, cookies have the required attributes, workloads do not run as root, and the database uses encrypted connections. Yet in production, one instance still loads an old environment variable enabling debug endpoints, one ingress route does not apply the new policy, one pod uses a different service account, and a feature flag accidentally turns on a legacy export path. The files in Git are right, yet **the running state at the time of assessment** differs.

**Runtime configuration** is the set of parameters, policies, feature switches, secret references, and operational choices **used by a process, service, container, platform, or control plane when the system actually executes**. They govern how the application handles requests, grants permissions, consumes resources, writes logs, encrypts data, connects to dependencies, and handles errors.

In the **Configuration assurance** chapter, the critical question is not just "has a secure configuration been written down?", but rather:

> **Which security configuration is actually in effect on the right asset, version, region, tenant, and timestamp? Is there sufficiently reliable, independent evidence proving it satisfies the requirement?**

For the **SECURITY_SECURITY_ASSURANCE** module, the broader goal is to establish an evidence-based way of evaluating whether a system meets its security objectives—spanning risk analysis, security requirements, and controls through testing, auditing, remediation, and continuous assurance. Runtime configuration is a crucial link between a **designed control** and an **operating control**.

The reasoning chain of this lesson:

**Security objective → testable configuration requirement → approved baseline → actual deployment → effective runtime state → behavior test → evidence → finding/remediation → continuous assurance.**

### Running example

This lesson uses a **hypothetical Invoice SaaS**, comprising a Java/Spring Boot API, an invoice export worker, Kubernetes, a managed database, object storage, an API gateway, an IdP, and cloud IAM. All hostnames, accounts, values, IDs, and test results in the examples are illustrative; they are not observations from a real system.

## 2. Distinguishing declared, deployed, loaded, effective, and observed configurations

The following states are easily conflated yet carry distinct assurance meanings.

| State | Meaning | Example sources | Does not prove by itself |
| --- | --- | --- | --- |
| **Desired/declared** | Configuration intended for application per design/IaC/Git. | Spring YAML, Helm values, Terraform, policy repo. | That the system deployed or uses that configuration. |
| **Approved baseline** | Desired state approved by policy/risk/change owners. | Versioned hardening baseline, review/approval. | That controls fit every workload or are effective. |
| **Deployed/applied** | Config artifact/resource delivered to host/cluster. | Deployment history, resource spec, config artifact hash. | That the process reloaded or the controller reconciled. |
| **Loaded** | Process has read a set of settings into memory/startup state. | Safe in-process diagnostics, redacted startup logs. | That the parameter actually governs every request/path. |
| **Effective** | Policy/value determining behavior on a specific execution path. | Security decisions, actual policy evaluation, provider API readback. | That all other paths are equivalent. |
| **Observed behavior** | Test/system response outcome under specific preconditions. | Authorized negative/positive tests, runtime telemetry. | Root cause or full control coverage. |
| **Attested state** | State certified/attested by an authoritative source for a scope and time. | Signed release manifests, attestation/source provenance. | Attestation accuracy if the measurement source is wrong/compromised. |

### A very common example

A Git file contains `app.security.debug-enabled: false`, yet a higher-precedence environment variable sets the same property to `true`. Reviewing Git confirms only **declared intent**. To conclude that the debug endpoint is disabled, you must verify **property source resolution**, process state, and behavior on the exact route.

### There is no "single source of truth" for every assertion

Git may be the source of truth for **approved intent**; the Kubernetes API for **the desired spec currently stored by the control plane**; process inspection for **loaded values**; and policy decision logs and negative tests for **effective behavior**. They support different claims. No single source can prove them all by itself.

## 3. How runtime configuration differs from build-time configuration and code

| Change type | Example | Assessment consequence |
| --- | --- | --- |
| **Compile/build-time** | Compiled-out features, dependencies/BOM, build flags, embedded resources. | Requires source-to-build artifact provenance, not just runtime environment. |
| **Image/package defaults** | Default configs baked into a container image or OS package. | Must know image digest, inherited defaults, and overrides. |
| **Deployment-time** | Env vars, Kubernetes Deployment spec, ConfigMaps, secret references. | Requires deployment readback and update/restart semantics. |
| **Startup-time loaded** | Spring `@ConfigurationProperties` bound once at bean creation. | Changing a ConfigMap does not necessarily update a running bean. |
| **Dynamically evaluated** | Feature flags, authorization policies, service discovery, or rate limits from a config service. | Values can change while the process runs; needs effective evaluation point/time. |
| **Control-plane enforced** | Cloud IAM, ingress policies, security groups, object storage policies. | Effective policy may live outside the application process. |
| **Data-driven policy** | Tenant plans, role grants, account state, or business rules. | Do not confuse business data with static YAML; inspect policy lifecycle. |

**Runtime configuration is the intersection of multiple layers.** A requirement that "only tenant A users can view invoice A" depends not only on a security-enabled property, but also on token validation, role mapping, query scoping, database permissions, cache keys, and job worker identities.

## 4. Security objectives and related runtime configurations

| Security objective | Runtime controls to inspect | Evidence to use |
| --- | --- | --- |
| **Confidentiality** | Tenant isolation, encryption/TLS, object storage access, egress, log redaction. | Effective policies, controlled access tests, sanitized logs. |
| **Integrity** | Authorization, input/state validation, CI artifact provenance, DB constraints. | Runtime decision/transaction tests, deployed digests. |
| **Availability** | Resource limits, health checks, timeouts, rate limits, replica/quorum settings. | Runtime metrics, failover tests, config readback. |
| **Authentication** | Issuer/audience trust, session rules, MFA/step-up, credential/token lifecycle. | Controlled IdP/API tests, trust policy readback. |
| **Least privilege** | Pod/user/service accounts, capabilities, IAM grants, secret scopes, DB roles. | Effective permission inspection and denied-use tests. |
| **Accountability** | Security audit logging, time sync, log shipping, retention, integrity. | Canary events, collector health, reconciliation. |
| **Privacy** | Data minimization, sensitive fields in telemetry, retention/feature flags. | Approved data flows, redaction/retention evidence. |
| **Resilience** | Restart/rollout strategies, dependency retries, degradation modes, backup/restore. | Failure tests, DR rehearsals, operational telemetry. |

### Linking requirements to controls

A generic security objective like "Confidentiality" is insufficient for writing runtime tests. It must be refined into a specific requirement: "Every invoice retrieval response must pass through object-level authorization and return no records from another tenant; security events must not contain customer billing data." From there, you select **runtime parameters, control paths, and expected/observed tests**.

## 5. Runtime inventory and scope: which assets are assessed?

A configuration verified as passing on one pod is not guaranteed to hold across 200 other pods. You must define the **population**:

- Business services and still-supported API versions.
- Environments: production, DR, staging, and development holding sensitive data or privileges.
- Cloud accounts/projects/subscriptions, regions, zones, and network contexts.
- Kubernetes clusters/namespaces/deployments/DaemonSets/Jobs/Pods.
- VM hosts, system services, edge gateways, serverless functions.
- Databases, caches, message brokers, object stores, search indexes.
- Service identities, secrets providers, KMS keys, IAM trust relationships.
- Tenants/tiers/feature cohorts, canary/blue-green rings, and legacy clients.
- Temporary/ephemeral resources and decommissioned-but-still-reachable services.

### Inventory freshness

An inventory snapshot on day T does not suffice to assert that the cluster at T+1 is equivalent. Autoscaling, pod replacement, progressive rollouts, and cloud events can alter the denominator minute by minute. Controls over short-lived assets require **event-based evidence** or appropriate observation cadences.

### Independent denominator

If a configuration scanner discovers 120 assets and finds all 120 compliant, that is only **100% of the scanner-known population**. You must reconcile against independent account/cluster/service registries, including assets unknown to the scanner, to assess completeness.

## 6. What is a security baseline for runtime configuration?

A **baseline** is an approved set of configuration requirements tailored to asset class, environment, sensitivity, threat model, and policy. It must be specific enough to measure, not just "set secure configuration."

### A good baseline contains

1. **Control ID** and corresponding security requirement/threat.
2. **Asset class/scope:** API/worker/DB/pod/gateway/region/tenant tier.
3. **Expected condition:** value, range, or behavior, including negative cases.
4. **Allowed exceptions/variants:** which workloads qualify and who approves.
5. **Applicable versions:** framework, platform, image, or feature tier.
6. **Evaluation method:** readback, effective evaluation, controlled tests, sample size.
7. **Evidence schema:** source, timestamp, checksum/provenance, actor, result.
8. **Owner/risk authority:** who owns it and handles findings.
9. **Freshness/SLA:** how often re-evaluation is required, triggers for event-driven checks.
10. **Remediation/retest:** closure conditions and residual risk handling.

### Example baselines by workload class

| Runtime class | Illustrative requirement | Do not assume |
| --- | --- | --- |
| Public Invoice API | Authentication and resource authorization enforced; sensitive debug endpoints disabled. | "Every endpoint only needs a 401 to be secure." |
| Export worker | Reads only data belonging to verified jobs/tenants; least-privilege service role. | "Workers are private so no authorization check is needed." |
| Kubernetes container | Non-privileged execution per workload, dropped capabilities, appropriate filesystem model. | "One copy-pasted securityContext fits every app." |
| Managed database | TLS/auth, roles, and logging/backup aligned with data class. | "A private port is enough." |
| Object storage | Private by default, scoped grants, purpose-bound link lifecycle. | "An unguessable bucket name is access control." |
| Monitoring agent | Integrity of security events, redaction, and trusted transport. | "Having a heartbeat means all logs are delivered." |

Baselines such as CIS Benchmarks or NIST control mappings can be referenced by **version/platform and actual policy**. Never take a single benchmark score as compliance proof for the entire system or enforce generic settings that break availability without evaluating the workload.

## 7. Runtime configuration lifecycle and drift points

~~~mermaid
flowchart TD
    A["Approved security requirement and baseline"] --> B["Config as code / deployment intent"]
    B --> C["Review, policy validation and change approval"]
    C --> D["Build/release and deployment"]
    D --> E["Control plane / host applies configuration"]
    E --> F["Process loads or dynamically evaluates settings"]
    F --> G["Effective authorization / transport / resource behavior"]
    G --> H["Independent readback and controlled tests"]
    H --> I{"Meets approved condition?"}
    I -- "Yes with evidence" --> J["Time-scoped assurance record"]
    I -- "No or unknown" --> K["Drift finding, rollback/repair or exception"]
    K --> C
    J --> L["Monitor events, flags, secrets and platform changes"]
    L --> F
~~~

### Different drift points

**Repository drift:** the approved baseline changes, but the code/config branch does not follow.

**Deployment drift:** actual images/manifests or IaC differ from approved Git.

**Runtime drift:** processes have not reloaded, env overrides differ, the control plane has not converged, or feature flags were updated out of band.

**Behavior drift:** effective responses change due to caches, IAM, identity claims, policy evaluation, tenant-specific data, or dependencies.

**Evidence drift:** measurement sources stop working, scripts no longer support a new platform, and dashboards keep displaying stale PASS statuses.

A tool that detects only Git drift does not automatically detect behavior drift; measurements are required at the appropriate layers.

## 8. Configuration precedence: which source wins?

Modern systems declare the same parameter in multiple places: application defaults, profile-specific files, env vars, command-line args, cloud config services, feature-flag services, or runtime APIs. **Precedence order depends on framework/version and how the application binds/refreshes**, with no universal order across all platforms.

### Spring Boot example

Suppose an app has `security.export.legacy-download-enabled=false` in a configuration file. If a higher-precedence property source supplies `true`, the application may load a different state. During review, inspect:

- Framework/runtime version and version-specific **property source precedence**.
- Active profiles, including profile-specific files.
- Environment variables, JVM system properties, command-line arguments, and external configuration.
- How properties bind to beans, default values, and validation.
- When properties are read: startup vs. dynamic refresh.
- If overridden, whether that override has an approved change ID.
- Behavior on the actual endpoint/feature, not just the raw string.

### Do not expose secrets while inspecting

Endpoints/config dumps like actuator `env`/`configprops` can contain secrets, connection strings, or sensitive internal details. Never enable them publicly for debugging. Use **role-protected diagnostics**, redacted values, source identity, and positive/negative tests instead of copying an entire environment into a ticket.

### Recommended evidence model

Store `property_key`, `effective_boolean_or_classification`, `origin/source_id`, `application_version`, `instance_id`, `observed_at`, `test_id`, and `evidence_ref`; for secrets, store only **presence/rotation/version metadata**, never secret values.

## 9. Spring Boot runtime: binding, validation, and security defaults

In Java/Spring Boot, configuration layers can include defaults in code, per-profile values, property sources, and external dependencies. A reliable control should combine **secure defaults, startup validation, and behavioral testing**.

### Common failure modes

- A `false` value in code is overridden by an external env var.
- A property is renamed during a framework upgrade, causing old configuration to be ignored.
- The binder falls back to an unexpected default when a property is missing.
- A bean binds only at startup while operators believe they refreshed it dynamically.
- The `dev` profile is accidentally active in production.
- A conditional bean registers a different endpoint or filter under a specific profile.
- A feature flag service returns a fallback value of "allow" during a network failure.
- One instance failed to restart, leaving mixed configs during rollout.
- Actuator/diagnostic endpoints are exposed more broadly than intended.
- CORS/security filter match rules differ from actual routes.

### Matching requirements against behavior

For a requirement like "the legacy bulk export route must be disabled in production," you can combine **safe in-process state readback**, route registration inspection, and **authorized negative requests using synthetic users**. Checking that a property is `false` on one pod is insufficient if an alternate ingress routes traffic to an older pod.

## 10. Containers and runtime configuration inside images

Containers encompass multiple layers: image layers, default `ENTRYPOINT`/`CMD`, environment, user, filesystem, capabilities, mounts, namespaces, seccomp/AppArmor/SELinux policies (where applicable), runtime flags, and orchestrator policies.

| Layer | What to verify | Avoid assuming |
| --- | --- | --- |
| **Image** | Digest, base image, embedded defaults, USER, installed packages. | That a correct Dockerfile guarantees the pod uses that digest. |
| **Deployment spec** | Env, args, volumes, service account, securityContext. | That the manifest in Git matches the live spec. |
| **Admission mutation** | Sidecars, defaults, injected env/mounts, policy changes. | That the source manifest equals post-admission config. |
| **Running container** | UID/GID, capabilities, process args, mounts, seccomp status. | That `runAsNonRoot` proves no process holds unexpected privileges. |
| **Runtime networking** | Container/pod traffic, ingress/egress, namespace policies. | That the presence of a NetworkPolicy blocks all traffic. |
| **Runtime filesystem** | Read-only root, writable mounts, temp storage permissions. | That a read-only root eliminates every write path. |

### Build and runtime are two distinct scopes

An image built with fixed settings can be overridden at runtime. Conversely, an image without `USER` may be forced non-root by a deployment runtime policy, requiring readback and compatibility verification. Conclusions must state **which configuration is effective at runtime**, not merely the Dockerfile.

### Process identity

Do not write "non-root" and conclude least privilege. Examine Linux capabilities, privileged mode, hostPID/hostNetwork, mounts, writable paths, service accounts, cloud IAM, and access to kernel interfaces. Privileges across **multiple layers** can compound.

## 11. Kubernetes: desired spec, admission, and actual pods

Kubernetes exemplifies a **system whose control plane continuously reconciles desired state**, yet this does not eliminate the need to verify effective state.

### Relevant objects

| Object | Contains | Common pitfalls |
| --- | --- | --- |
| Deployment/StatefulSet/DaemonSet | Desired workload/template, replicas/strategy. | Old pods not rolled out yet, or other workloads bypassing the template. |
| ReplicaSet/Pod | Actual instantiated spec post-admission and container state. | Pods Pending, in CrashLoop, or still running old image/config. |
| ConfigMap | Non-secret configuration data. | Updates do not trigger app reload under every mount type. |
| Secret | Secret references/data with base64 encoding in API representation. | Base64 **is not encryption**; access and rotation require protection. |
| ServiceAccount | Workload Kubernetes identity. | Cloud/IAM role bindings may be overly broad. |
| NetworkPolicy | Intended pod ingress/egress rules. | Does the CNI support/enforce it? Are policy selection/default-deny right? |
| Ingress/Gateway | Edge routes and policies. | Alternate direct service paths bypass auth controls. |
| Admission controller | Validation/mutation prior to storing Pods. | Which namespaces is it enabled on? What is its failure mode? |
| PodSecurity/RuntimeClass | Security restrictions and runtime profiles. | Labels/policies alone do not prove effective process capabilities. |
| HPA/Jobs/CronJobs | Ephemeral instances and scaling. | Periodic snapshots miss short-lived pods. |

### Configs can change without apps auto-updating

Environment variables injected into a container **do not change inside running processes when the source ConfigMap/Secret is modified**. For mounted volumes, Kubernetes updates projected data under certain conditions, yet the application still must **re-read** them, and exceptions exist such as `subPath` mounts that do not receive automatic updates the same way. Never claim "ConfigMap updated" = "all requests now use the new setting."

### Verifying deployments

Starting from the approved manifest, inspect live Deployment/Pod specs, admission mutations, image digests, actual environment/config source refs (without dumping secrets), restart/reload evidence, active routes, and controlled behavioral tests. Assess rollout progress/replica convergence, not just a single API object.

## 12. Secrets, ConfigMaps, and dynamic configuration

Configuration management sometimes attempts to put every value in one place, yet **secret values, public settings, and policy decisions** require different controls.

### Common failure cases

- Placing production API keys in a ConfigMap, logs, or an actuator endpoint.
- Using Kubernetes Secrets where RBAC grants read access to too many principals, or printing secrets to stdout.
- Rotating a secret in the secret manager while pods still hold old credentials in memory.
- Config service connection loss causing an app to fall back to enabling debug or skipping auth.
- Feature flags toggleable from an admin UI without approval/audit.
- Passing sensitive values via command args, exposing them in process lists/logs.
- Two secrets sharing the same key name from different namespaces/environments.

### Secret rotation is a state-machine problem

**Secret store updated → workload loads new credential → target service accepts new one → old credential revoked → negative test proves old no longer works.** Each milestone is a distinct assertion. A "rotation complete" ticket is insufficient if a worker still holds the old key or a partner endpoint still accepts the revoked key.

### Fail-closed behavior must be designed in context

If an authorization policy fails to load, a permission-enforcing endpoint typically needs to **deny** rather than allow. However, for certain availability-critical functions, the requirement may specify safe degraded operation under risk policy. Never write "every config failure kills the process" as a universal rule; define **safe failure modes** per security invariant.

## 13. Runtime identity, IAM, and effective permissions

An application may declare "uses read-only role only," yet **effective permissions** depend on the runtime-assigned identity, trust policies, resource policies, role assumptions, temporary credentials, and access conditions.

### Layers to distinguish

1. **Attached Kubernetes ServiceAccount** or VM workload identity.
2. **Cloud principal/role** the workload actually receives.
3. **Identity trust policy:** who can assume/impersonate the role, under what conditions.
4. **Identity permissions:** actions, resources, conditions.
5. **Resource policy:** whom a bucket, KMS key, queue, or managed service permits.
6. **Organization guardrails:** SCPs/permission boundaries/policy constraints where the platform provides them.
7. **Effective request decision:** policy evaluation at the target service.
8. **Cached/rotating credentials:** TTL, revocation, and session continuity.

### Common mistake

A pod spec states `serviceAccountName: invoice-reader`, yet admission, identity binding, or an annotation points to a cloud role with bucket write access; or code inadvertently picks up credentials from another environment. Reading a service account name **does not prove** effective least privilege.

### Assurance requirement

**REQ-IAM-01:** "The export worker may only read invoices for verified jobs and write to approved export storage; it must not read secrets or KMS keys outside its purpose." This requires checking both **effective IAM policies**, **application-level tenant authorization**, and **denied-use tests** in a sandbox using equivalent identities. Broad cloud permissions might not directly cause a cross-tenant leak if app controls are sound, but they widen the blast radius if the app is compromised.

### Measurement timing

Identity sessions, credentials, and access policies can be cached. Record `observed_at`, principal/role ID, resource, evaluated action, decision, and policy version; never store raw tokens.

## 14. Network, TLS, ingress/egress, and service mesh

Runtime network security configuration does not reside in a single file. A request may traverse **DNS/CDN → load balancer → ingress/gateway → service mesh/proxy → app**, or take a shortcut.

| Control | Desired state | Effective-state questions |
| --- | --- | --- |
| **TLS termination** | TLS per approved security profile. | With what certificate/protocol do clients reach the real endpoint? Are backend hops protected? |
| **mTLS** | Service-to-service identity validation. | Do exact source/destination workload identities and paths enforce policy? |
| **Ingress authN** | Protected routes pass through authentication proxy. | Can alternate routes/direct origins bypass it? |
| **NetworkPolicy** | Only approved ingress/egress. | Do pod labels, namespaces, CNI enforcement, default-deny, and selected peers align? |
| **Cloud firewall/security group** | Only required ports/peers. | Are effective merged rules, route tables, and peer permissions accurate? |
| **Egress restriction** | No connections to arbitrary destinations. | Are redirects/proxies/DNS, wildcard destinations, and service identities checked? |
| **WAF/rate control** | Rules enforced on public endpoints. | Do rules cover all API versions/paths, actual traffic routes, and exceptions? |
| **DNS/config discovery** | Only approved services used. | Do runtime clients pin/allowlist, fall back, or hold stale addresses? |

### Configuration present yet unenforced

A Kubernetes NetworkPolicy can exist in the API yet have zero effect if the network plugin does not enforce it as expected or the policy fails to select the right pods/namespaces. Therefore, combine **policy readback, label selection checks, plugin support verification, and synthetic connectivity checks**.

### Caution with TLS claims

"Port 443 is open" proves neither that every hop is encrypted nor that clients properly validate certificates. Checks must distinguish **external edge**, **internal service-to-service**, **database**, and **vendor integrations**, along with host identity/trust semantics.

## 15. Database runtime settings and effective privileges

Database configurations can be set at service startup, in database parameter groups, or at the session level, and some settings take effect only after a restart/reconnect.

### Common requirement groups

- Network listeners, allowed clients, and transport encryption.
- Database role privileges, default roles, schema permissions.
- Row-level security, tenant filters, or equivalent access-control architecture.
- Logging/auditing and redaction of sensitive queries/parameters.
- Backups, point-in-time recovery, replication, and restore readiness.
- Password/key storage, credential rotation, and connection pool lifecycle.
- Resource limits/timeouts, connection limits, and risk-appropriate transaction isolation.
- Unneeded extensions/features or unsafe functions per baseline.

### Three easily confused layers

**Server-level config** may enable TLS, yet **client sessions** still use a mode that skips server identity verification if policy is lax. A **database role** may be restricted, yet the application connection pool connects as a different role. An **RLS policy** may exist, yet a privileged role or query path bypasses it.

### Audit question example

"Under which DB principal do Invoice API read queries run, and can they read tenant B records out of scope?" Answering requires checking effective session identity, granted permissions, query/policy context, and **synthetic cross-tenant negative tests**—not merely a screenshot of a grants file.

### Do not expose data during checks

Never run broad queries on production customer tables just to prove read roles. Use test schemas/fixtures, policy simulation, or approved safe readbacks.

## 16. API gateway, proxies, and runtime authorization policy

API gateways typically configure routing, authentication, header transformation, rate limiting, CORS, caching, TLS, and backend selection. **Every route must be reconciled against its actually enforced policy.**

### Failure modes

1. Route v2 uses an authorization plugin, while route v1 does not.
2. Gateway validates JWTs without checking audience/resource or tenant ownership.
3. Proxy trusts a client-supplied `X-User-Id` header that was neither stripped nor signed.
4. A path with a trailing slash or encoding variation hits a different route matcher.
5. Backend has direct network access bypassing the gateway.
6. New plugin config has not rolled out to one proxy replica.
7. An emergency allow rule lingers after an incident.
8. Cache keys omit tenant/authorization context.
9. Health/debug routes have weaker access control than intended.
10. Gateway logs record raw Authorization headers or sensitive payloads.

### Illustrative requirement

**REQ-GW-02:** "All supported public Invoice API versions must authenticate principals with the proper issuer/audience and route to server-side object authorization; no origin bypass path exists outside policy." Checking `JWT_PLUGIN_ENABLED=true` on one proxy is insufficient; **route enumeration, effective configs, and controlled negative behavior** across supported versions are required.

### Do not over-rely on HTTP status codes

An unauthorized request returning 403 might still enqueue a job or cause side effects if authorization occurs after a processing step. When claims involve integrity and data isolation, verify downstream observed state using synthetic records.

## 17. Feature flags and runtime security invariants

Feature flags control business rollouts, experimentation, and circuit breakers. When a flag affects a **security control** or data exposure, it requires stricter governance than a UI feature toggle.

### Attributes to record

- Flag ID, purpose, approved default, and data/security classification.
- Owner, approver, allowed environments, tenants, and cohorts.
- Evaluation point: server, client, edge proxy, or worker.
- Targeting conditions: role, region, tenant tier, device, or percentage.
- Cache TTL, change propagation, emergency overrides, and failure behavior.
- Audit: who/when/why changed, previous/new states, and approvals.
- Kill-switch semantics, rollback, and compatibility with old consumers.
- Tests for **on/off/unknown**, version transitions, and mixed cohorts.

### An important boundary

A frontend feature flag **is not server-side authorization**. If the UI hides "Download all invoices," the API must still check the actor's permissions before creating a job or serving a file. Flags should decide only **feature availability** within scope; security decisions must remain at trusted enforcement points.

### Fallback danger

A flag service failure causing the app to fall back to `true` for "legacy unauthenticated export" creates exposure right when the system is degraded. Define safe defaults per security requirement and run **dependency outage tests**.

## 18. Configuration propagation, refresh, and eventual consistency

Distributed systems do not necessarily update every instance instantaneously. After a policy change, a period of **mixed runtime states** may occur:

- Proxy A loaded the new rule; proxy B retains the old rule.
- New pods use env config v2; old pods use v1.
- Feature flag caches expire at different times across services.
- Authorization grants were revoked, yet tokens/sessions remain valid until expiry.
- Secret store rotated, yet long-running workers retain old credentials.
- Managed database parameters changed, yet connection pool sessions were not recreated.

### Defining propagation windows

A requirement such as "role revocation takes effect within at most X seconds" requires an **approved window, clock sync, measurement method, and test cases**. Do not automatically mark FAIL because a token remains valid for a few seconds if policy permits it, nor mark PASS when a critical path stays open past the limit.

### Eventual consistency is not a license to fail open

For sensitive security actions, the design may require revocation checks at a server-side decision point or refreshing policies before acting. Strategies must balance availability and authorization without hiding risk behind the word "eventually."

### Mixed-version tests

Test **old/new APIs, workers, configuration schemas, and database behavior** during rollouts. If a new policy requires an identity claim that an old worker does not understand, pushing a new ConfigMap can trigger silent bypasses or false denials.

## 19. IaC, GitOps, and configuration as code

**Infrastructure as Code (IaC)** and **GitOps** are highly valuable for repeatability, review, and audit. Yet **the existence of an approved file does not mean the corresponding runtime state is proven**.

### Three dimensions to compare

1. **Approved intent:** Git commits, code owners, change records, policy evaluations.
2. **Control plane actual state:** cloud/Kubernetes APIs, provider parameter groups, gateway policies.
3. **Runtime effective behavior:** process readback, identity access decision tests, network route/DB results.

### Configuration drift categories

| Drift | Example | Evidence / remediation |
| --- | --- | --- |
| **Out-of-band change** | Admin opens a security group directly in the console. | Cloud audit event, IaC plan diff, revert via approved change. |
| **Missing deployment** | Git merged, yet cluster still runs the older release. | Reconciler status, live object ID, runtime tests. |
| **Admission mutation** | Webhook injects a privileged sidecar. | Effective Pod spec, admission audit/decision. |
| **Ignored setting** | New app version drops an old property. | Startup diagnostics, behavior tests, config schema validation. |
| **Stale session/instance** | New config not reloaded. | Instance-by-instance effective state. |
| **Dynamic override** | Feature flag UI changed without updating Git. | Flag audit events, approved control registry. |
| **Unsupported resource** | Scanner does not understand a new cloud service type. | Source inventory/collector health; UNKNOWN, not PASS. |

### Drift remediation

Before auto-reverting, check **business owner, break-glass/incident state, and potential outage**. If an emergency change was approved, update desired state or record a time-bound exception per governance; do not let auto-remediation become the cause of deleting a configuration keeping availability intact.

## 20. Admission, policy-as-code, and runtime verification

Policy-as-code can check manifests pre-merge, at admission, or on a post-deploy schedule. Each enforcement point has distinct effectiveness and limitations.

| Gate | Example | Value | Limitations |
| --- | --- | --- | --- |
| **Pre-commit/CI** | Detects `privileged: true` or missing owner. | Early feedback, clear policy version. | Cannot see manual changes or actual injected configs. |
| **Admission** | Rejects pods missing required security context. | Blocks non-compliant resource creation at admission time. | Existing pods, webhook outage/fail modes, exemptions. |
| **Continuous inventory scan** | Compares live resources to baseline. | Detects post-deploy drift. | Polling gaps, collector permissions, ephemeral resources. |
| **Runtime observation** | Process UID/capabilities, API authz, egress tests. | Verifies effective controls. | Does not by itself prove every path/control comprehensively. |

### Bypass logic to review

- Namespaces not selected by the policy.
- Policies with overly broad exempt selectors.
- Admission webhook `failurePolicy` and service availability misaligned with risk.
- Privileged actors able to bypass/edit policies or labels.
- Existing resources not re-evaluated when new policies are created.
- Mutating webhooks running after a check made faulty assumptions.
- Runtime processes gaining extra privileges via host/device mounts.

### Accurate conclusions

"Admission rejected a canary Pod lacking a securityContext in namespace X" is specific evidence for one control. Do not extrapolate to "all pods in all namespaces are always non-root" without live inventory and effective checks.

## 21. Environment-, tenant-, and region-specific configuration

A major challenge in configuration assurance is **conditionally scoped configuration**, rather than a single global value across the entire system.

### Dimensions to include in evidence

| Dimension | Example | Risk if omitted |
| --- | --- | --- |
| Environment | staging vs. production vs. DR. | Staging passes while production overrides differ. |
| Region/zone | primary vs. backup region. | DR ingress lacks the auth plugin. |
| Tenant tier | enterprise vs. free/test. | Feature flag enabled per tenant outside rules. |
| API version | v1 vs. v2/legacy. | V1 retains permissive authorization. |
| Workload role | API vs. export worker vs. support. | Shared IAM role overly broad. |
| Release ring | canary vs. stable/blue-green. | Canary updated, stable instances still old. |
| Runtime instance | pod/VM/serverless function ID. | One instance failed to reload. |
| Time | before/after flag change or revocation. | Snapshot fails to reflect the event window. |

### Units of evaluation must be clear

Do not treat a "production cluster" as a single asset when a security requirement applies to **each API route/replica**. Similarly, do not multiply pod counts as independent business services when calculating risk; define metrics by **logical control target** and **runtime enforcement point**.

### False confidence example

A team demos 1 canary pod running non-root, while 30 worker pods in the stable pool have `privileged: true` from an older template. Concluding "Kubernetes workloads compliant" is false. Report **sample coverage, exceptions, per-workload populations, and criticality**.

## 22. Performing effective readback without exposing secrets

Readbacks should prioritize **describing control state** rather than dumping full configs.

### Layered approaches

- **Application diagnostics:** strongly authorized internal endpoint returning only state such as `debugEnabled=false`, `authzPolicyVersion`, `configHash`, `buildId`; never print secrets.
- **Kubernetes:** read `Deployment/Pod` specs, identities, imageIDs, and statuses via a read-only identity; fetch only Secret metadata/versions when sufficient.
- **Cloud IAM:** list policy/resource permissions via approved APIs; test a denied action in a sandbox if needed.
- **Network:** retrieve effective routes/policies and run targeted synthetic connectivity checks.
- **Database:** read non-sensitive server/session configurations, role grants, and run RLS/tenant negative tests on fixtures.
- **Gateway:** export sanitized effective route/auth plugin mappings by version and test outcomes.
- **Feature flag service:** audit events + effective flag evaluation on test tenants/cohorts, including cache TTL.

### "Read-only" does not mean harmless

A config dump can contain API keys, internal hosts, IAM trust topologies, and user identities. This information can aid an attacker if leaked. Collectors require least privilege, auditing, redaction, retention limits, and protection aligned with data classification.

### Check source health as well

If a collector loses permissions or API pagination breaks, a dashboard may drop assets and report 100% compliant across the visible remainder. Monitor **permissions, errors, source heartbeats, completeness, scope, and lag**, distinguishing **asset deleted** from **source unavailable**.

## 23. Claim–Argument–Evidence at the runtime level

### Claim

"During the assessment window, all in-scope production Invoice API workloads enforce tenant object authorization, do not expose debug endpoints, and comply with least-privilege configurations per the approved baseline."

### Argument

1. Population of workloads, routes, and release rings is complete.
2. The baseline is approved and accurately mapped to security requirements.
3. Deployments and runtime identities/config sources are reconciled.
4. Effective authorization and debug behavior are tested using synthetic identities.
5. Least privilege is evaluated across process, Kubernetes, and cloud IAM—not just one field.
6. Exceptions, collector gaps, stale instances, and altered configs are detected.
7. Post-change retests along with source/provenance are preserved.

### Evidence

| Assertion | Evidence | Limitations |
| --- | --- | --- |
| Runtime population complete. | Cloud/cluster service registries, live inventory, release history. | Ephemeral/unmanaged workloads outside sources. |
| Desired security state approved. | Versioned baseline, change approval, policy mapping. | Does not state actual state. |
| Deployed config matches intended. | Live specs, config refs/hashes, reconciliation status. | Process might not have reloaded. |
| Effective authorization works. | Cross-tenant API/worker/download negative tests. | Covers only tested actors/paths. |
| Debug surfaces disabled. | Effective route inventory, controlled negative checks. | Untested alternate direct paths. |
| Least privilege active. | Effective IAM, container process identity, denied-use tests. | Privileges may shift across roles/time. |
| Evidence valid. | Source health, timestamps, immutable refs, reviewed exceptions. | No single tool proves every layer. |

### Distinguishing design effectiveness and operating effectiveness

**Design:** are the baseline and control placement suited to the threat? **Operating:** does runtime actually enforce them, do sensors measure accurately, and are security decisions right throughout the evaluation window? A sound policy in Git alone does not prove operating effectiveness.

## 24. Evidence collection architecture: desired, actual, and behavioral signals

~~~mermaid
flowchart LR
    G["Approved Git / IaC / security baseline"] --> N["Normalized control requirements"]
    K["Kubernetes and workload APIs"] --> O[("Timestamped runtime observations")]
    C["Cloud IAM / network / storage control plane"] --> O
    A["Application diagnostics and dynamic flag audit"] --> O
    D["DB / gateway effective configuration"] --> O
    T["Authorized behavioral and negative tests"] --> R[("Observed security outcomes")]
    N --> X["Reconciliation and control evaluation"]
    O --> X
    R --> X
    X --> F["PASS / FAIL / PARTIAL / UNKNOWN / N-A"]
    X --> E[("Versioned evidence and exception register")]
    F --> E
    E --> M["Remediation / change / retest"]
    M --> O
~~~

### Recommended data model

A **Control target** is a meaningful combination: `requirement_id + asset/workload + environment + release + effective-policy-layer`.

An **Observation** records `source`, `source_version`, `collector_identity`, `observed_at`, `asset_id`, `control_id`, `value_class` (never secrets), `raw_ref`, `quality`.

An **Evaluation** records `expected`, `observed`, `method`, `test_id`, `status`, `reviewer`, `known_gaps`.

A **Remediation** records owner, due date, change link, interim control, retest evidence, current residual risk, and exception expiration.

### Why retain raw observations?

If a rule changes or a collector has a bug, reviewers need to trace back to the original observation and metadata. Overwriting a single `compliant=true` column cannot support historical drift investigations or prove before/after remediation states.

## 25. Java/Spring Boot example: checking security invariants at startup

Suppose the Invoice API has two options: enabling tenant authorization enforcement and enabling a legacy export path. For this service, production policy requires **tenant authorization always enabled** and **legacy export always disabled**. A startup guard helps prevent certain dangerous configurations from loading, yet it **does not by itself prove** that every endpoint enforces authorization properly.

### ConfigurationProperties with validation

~~~java
package example.invoice.security;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "assurance.security")
public record RuntimeSecuritySettings(
    @NotNull Boolean strictTenantAuthorization,
    @NotNull Boolean legacyExportEnabled,
    @NotBlank String policyVersion
) {
    public RuntimeSecuritySettings {
        // Illustrative fixed baseline for this specific service.
        if (!Boolean.TRUE.equals(strictTenantAuthorization)) {
            throw new IllegalStateException(
                "Tenant authorization must be enabled");
        }
        if (!Boolean.FALSE.equals(legacyExportEnabled)) {
            throw new IllegalStateException(
                "Legacy export endpoint must be disabled");
        }
    }
}
~~~

Enable binding for the configuration class using `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(RuntimeSecuritySettings.class)` according to the application structure and Spring Boot version. The project must configure the corresponding validation dependency. **Do not copy the example without checking compatibility, annotation discovery, or dependency binding in the real codebase.**

### Illustrative approved configuration

~~~yaml
assurance:
  security:
    strict-tenant-authorization: true
    legacy-export-enabled: false
    policy-version: "invoice-security-policy-v3"
~~~

### What the code guard achieves

- Rejects startup when properties are missing or fail the illustrative baseline.
- Reduces the chance of an operator enabling `legacy-export-enabled` via override without failing startup.
- Produces a verifiable failure event in CI/staging.

### What the code guard **does not prove**

1. **Filter/authorization actually enforces:** a `true` property might go unused or be bypassed.
2. **All instances use the new guard:** older pods or other services may still run images built before the guard was added.
3. **Dynamic configs remain unchanged post-startup:** if a refresh/dynamic flag exists outside the guard, inspect at the evaluation point.
4. **No alternate routes exist:** a gateway or worker may still expose a separate legacy path.
5. **Failing startup is always right for every service:** this is specific to the example's requirements, not a universal policy for every workload.
6. **No secrets leak via diagnostics:** the code grants no permission to dump the environment.

### Additional tests needed

Write startup tests for valid, missing, mis-overridden, and mistyped properties; verify startup failure. Then run **synthetic user/tenant tests** on HTTP paths to ensure object authorization executes. Finally, read back runtime instances across the production scope to confirm complete rollout.

## 26. Java/JUnit example: guarding against misconfiguration and false PASS

This is a unit test for the constructor validation in the previous example. It tests the **configuration contract**, not a substitute for security integration tests.

~~~java
package example.invoice.security;

import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RuntimeSecuritySettingsTest {
    @Test
    void acceptsApprovedBaseline() {
        RuntimeSecuritySettings config =
            new RuntimeSecuritySettings(
                true, false, "invoice-security-policy-v3");

        assertEquals("invoice-security-policy-v3",
            config.policyVersion());
    }

    @Test
    void rejectsMissingTenantAuthorization() {
        assertThrows(IllegalStateException.class, () ->
            new RuntimeSecuritySettings(
                false, false, "invoice-security-policy-v3"));
    }

    @Test
    void rejectsReenabledLegacyExport() {
        assertThrows(IllegalStateException.class, () ->
            new RuntimeSecuritySettings(
                true, true, "invoice-security-policy-v3"));
    }

    @Test
    void rejectsNullSecurityBooleans() {
        assertThrows(IllegalStateException.class, () ->
            new RuntimeSecuritySettings(
                null, false, "invoice-security-policy-v3"));
    }
}
~~~

### A validation detail to understand

The illustrative constructor guard checks two booleans; the `@NotBlank` annotation on `policyVersion` requires **Bean Validation integration** to be enforced by the framework during binding. If instantiating the record directly with `new`, do not assume Bean Validation annotations run automatically. This illustrates the distinction between **declared validation annotations** and the **effective validation path**.

### Security-negative behavior test

With synthetic tenants A and B, an HTTP integration test must prove that user A **cannot read invoice B**, even when the property loaded as `true`. If that test fails, a passing property guard cannot compensate for broken authorization.

## 27. Kubernetes example: workload hardening and inspection

An illustrative Deployment configuring non-root execution, privilege reduction, and readiness. This is a **starting point** for an application already designed to support a read-only filesystem and needing no service account token. Do not assume every workload can copy this verbatim.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: invoice-prod
  labels:
    app: invoice-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      serviceAccountName: invoice-api
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/invoice-api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: "prod"
            - name: ASSURANCE_SECURITY_STRICTTENANTAUTHORIZATION
              value: "true"
          volumeMounts:
            - name: temporary-files
              mountPath: /tmp
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            initialDelaySeconds: 5
            periodSeconds: 10
      volumes:
        - name: temporary-files
          emptyDir: {}
~~~

### Adjustments required before production use

- `sha256:REPLACE_WITH_REAL_DIGEST` is a **placeholder, not a valid digest**; use the immutable digest of the real artifact and verify provenance.
- Spring Boot environment variables and relaxed binding require checking **version-accurate key formatting, actual property binding, and precedence**; never assume a hand-written env var name guarantees the property is bound. For multi-word properties, test binding/startup and consider sourcing approved configs via ConfigMap or command line per framework guidance.
- `automountServiceAccountToken: false` is appropriate only if the workload needs no Kubernetes API/workload identity token; if needed, design scoped projected tokens/trust and assess separately rather than "re-enabling everything" to fix it.
- `readOnlyRootFilesystem` requires the application and dependencies to write only to allowed writable mounts.
- Probe paths must be implemented and suitably protected by the app; do not expose sensitive health data over public ingress.
- Resource requests/limits, UID/GID, and seccomp profile must fit capacity/risk rather than treating illustrative values as universal requirements.
- NetworkPolicy, cloud IAM, secret access, ingress AuthZ, and application authorization **are not protected by securityContext alone**.

### Effective readback

Reconcile **approved Deployment → live Deployment/ReplicaSets → Pod specs/actual images → process identity/capabilities → endpoint behavior** per ring and region. If only 1 of 3 replicas runs the new digest, concluding FULL PASS is wrong.

## 28. YAML control specification sample with evaluation conditions

This is a **sample control registry entry**, not a Kubernetes manifest or lesson metadata.

~~~yaml
schema_version: "1.0"
record_type: "runtime_configuration_control"
control_id: "CONF-RUNTIME-AUTHZ-001"
service: "invoice-saas"
security_objective: "Prevent cross-tenant access"
requirement: >
  Every supported production invoice read/export path
  enforces server-side object and tenant authorization.
scope:
  environments:
    - "production"
  workload_classes:
    - "invoice-api"
    - "invoice-export-worker"
    - "download-service"
  api_versions:
    - "supported-current"
    - "supported-legacy"
expected:
  approved_policy_version: "invoice-security-policy-v3"
  fail_mode: "DENY_FOR_UNAUTHORIZED_ACCESS"
  raw_debug_config_exposed: false
  identity_binding: "verified-principal-not-client-tenant-id"
sources:
  desired:
    - "approved-policy-repository"
  actual:
    - "kubernetes-live-workload-inventory"
    - "application-sanitized-config-diagnostics"
  effective:
    - "authorized-cross-tenant-negative-tests"
    - "gateway-route-verification"
    - "worker-and-download-data-access-tests"
verification:
  test_ids:
    - "RC-T08"
    - "RC-T09"
    - "RC-T10"
  require_runtime_build_identity: true
  require_source_health: true
  status_if_missing_evidence: "UNKNOWN"
  acceptance: >
    All identified protected paths deny cross-tenant
    access, and authorized own-tenant flows still work.
status: "NOT_EVALUATED"
evidence_refs: []
exceptions: []
owners:
  control: "Application Security Owner"
  operations: "Invoice Platform Team"
  risk: "Invoice Business Risk Owner"
reassessment_triggers:
  - "api-version-added"
  - "authorization-policy-changed"
  - "new-production-workload"
  - "feature-flag-changed"
  - "runtime-digest-updated"
  - "evidence-source-unavailable"
~~~

### Why three source types?

A policy repo proves **approved intent**; Kubernetes + app diagnostics prove part of **actual/loaded state**; controlled negative tests provide evidence of **effective authorization**. Missing any part can leave the claim unproven.

### NOT_EVALUATED status

The template does not fabricate real evidence. `status: NOT_EVALUATED` and `evidence_refs: []` are intentional to avoid mistaking it for a verified control.

## 29. JSON runtime observation sample: recording enough without exposing secrets

~~~json
{
  "eventType": "runtime_config_assurance_observation",
  "schemaVersion": "1.0",
  "observationId": "obs-invoice-example-001",
  "observedAt": "2026-11-28T03:00:00Z",
  "environment": "production",
  "region": "region-example",
  "service": "invoice-api",
  "workloadId": "invoice-api-deployment",
  "instanceId": "example-pod-001",
  "artifactDigest": "example-not-a-real-digest",
  "controlId": "CONF-RUNTIME-AUTHZ-001",
  "propertyId": "strict-tenant-authorization",
  "declaredState": "ENABLED",
  "loadedState": "ENABLED",
  "effectiveTestResult": "NOT_TESTED",
  "source": {
    "name": "sanitized-application-diagnostic",
    "version": "illustrative",
    "health": "OBSERVED"
  },
  "evidenceConfidence": "LIMITED_TO_PROPERTY_READBACK",
  "evidenceRef": "restricted-evidence/example-001",
  "containsSecrets": false
}
~~~

### Event limitations

`loadedState: ENABLED` does not guarantee all endpoints or worker paths enforce the policy. `source.health: OBSERVED` indicates only that the diagnostic returned output, not that the collector covers the entire population. The `artifactDigest` field is a placeholder, not a real hash. Production requires format validation, provenance, and deduplication.

## 30. SQL example: reconciling expected controls with observations

At scale across workloads, centralized data helps identify **missing/stale evidence**. The illustrative SQL assumes the system has:

- `required_runtime_controls`: control targets from an independent population source.
- `runtime_config_observations`: observations with asset/control IDs, timestamps, and validated results.

~~~sql
-- PostgreSQL-style illustration; :as_of and :freshness
-- must be supplied by an approved evaluation policy.
WITH required AS (
    SELECT
        asset_id,
        control_id,
        environment,
        expected_state
    FROM required_runtime_controls
    WHERE environment = 'production'
      AND in_scope = TRUE
      AND active_at_assessment = TRUE
),
latest_observations AS (
    SELECT
        o.asset_id,
        o.control_id,
        o.observed_state,
        o.source_health,
        o.observed_at,
        ROW_NUMBER() OVER (
            PARTITION BY o.asset_id, o.control_id
            ORDER BY o.observed_at DESC
        ) AS rn
    FROM runtime_config_observations o
    WHERE o.observed_at <= :as_of
      AND o.validation_status = 'VALID'
)
SELECT
    r.asset_id,
    r.control_id,
    r.expected_state,
    o.observed_state,
    o.observed_at,
    CASE
      WHEN o.asset_id IS NULL THEN 'UNKNOWN_NO_OBSERVATION'
      WHEN o.source_health <> 'HEALTHY'
           OR o.observed_at < (:as_of - :freshness)
        THEN 'UNKNOWN_STALE_OR_UNHEALTHY'
      WHEN o.observed_state = r.expected_state
        THEN 'CONFIG_MATCH_REQUIRES_EFFECTIVE_TEST'
      ELSE 'CONFIG_DRIFT'
    END AS configuration_assessment
FROM required r
LEFT JOIN latest_observations o
  ON o.asset_id = r.asset_id
 AND o.control_id = r.control_id
 AND o.rn = 1
ORDER BY r.asset_id, r.control_id;
~~~

### Why does the query return CONFIG_MATCH_REQUIRES_EFFECTIVE_TEST?

The query compares desired state against **reported observed property**, which does not prove enforcement. For example, `strictTenantAuthorization=true` may hold while a code path bypass still exists. You must join or separately evaluate `effective_behavior_tests` with build/asset identities and test outcomes.

### The "100%" measurement trap

If `required_runtime_controls` comes from the same scanner and misses one cloud account, the query may report all assets compliant within an incomplete population. **Denominators must be independently reconciled and collector health monitored.** When the population is unknown, status must be UNKNOWN—never assume 100%.

## 31. Threat model for runtime configuration

An attacker or incident can affect configuration beyond source code:

| Threat | Impact point | Security consequence |
| --- | --- | --- |
| **Unauthorized config change** | Cloud console, feature flag UI, ConfigMap, gateway API. | Disables authz or opens exposure. |
| **Privilege escalation** | IAM role/ServiceAccount, privileged pod, host mounts. | Out-of-purpose access to DB/secrets/host. |
| **Configuration injection** | Env vars, CI variables, user-supplied admin config. | Triggers debug mode, wrong destinations, or policy bypass. |
| **Drift/forgotten route** | Legacy ingress, old pod, DR region. | Control bypass on a rarely used path. |
| **Compromised evidence** | Collector, dashboard, config API, logs. | Fake PASS, hides changes/risk. |
| **Unsafe failover** | Policy service/IdP outage, cached stale grants. | Fail open, privilege overreach, or false denials. |
| **Secret disclosure** | Config dump, diagnostic endpoint, logs, CI output. | Credential abuse and lateral movement. |
| **Supply-chain config tampering** | Image defaults, IaC modules, admission webhooks. | Hidden insecure settings post-deploy. |
| **Partial rollout** | Ring/region/pod fails to converge. | Part of production runs weaker controls. |
| **Mis-scoped tenant flag** | Dynamic policy targeting/cohort. | Sensitive feature enabled for wrong tenant. |

### Attack-path reasoning

A hypothetical path: leaked flag service admin token → flag turns on legacy export endpoint → gateway retains old route → API lacks tenant check → object storage file disclosure. A single "flag=true" does not prove the entire attack path, yet it forms a **hypothesis and security requirements to verify at each boundary**.

### Avoiding overclaiming

If a legacy flag is enabled yet the endpoint was removed at runtime, the finding may be **config drift/policy violation** rather than exploitable data disclosure. Conversely, if the flag is off yet a direct route remains reachable, a behavior test refutes the assurance claim. Distinguish **policy noncompliance, vulnerability, observable impact, and unknown root cause**.

## 32. Runtime configuration testing matrix

These tests run in **authorized environments using synthetic identities/data and controlled canaries**. Canaries that alter configuration require owners/maintenance/rollback plans. Test only within authorized scope.

| Test ID | Scenario | Expected evidence/outcome |
| --- | --- | --- |
| **RC-T01** | Git baseline requires debug off, yet env override enables it. | Startup/gate FAIL or runtime drift detected. |
| **RC-T02** | Spring property missing; default differs from expectation. | Config validation/report flags UNKNOWN/FAIL per contract. |
| **RC-T03** | `dev` profile appears on a production pod. | Detection and appropriate fail-safe/escalation. |
| **RC-T04** | Property renamed after framework upgrade. | Binding/behavior tests detect ignored config. |
| **RC-T05** | One pod did not restart when ConfigMap changed. | Per-instance mixed state reported as PARTIAL. |
| **RC-T06** | Secret rotated, worker still uses old credential. | Old credential revoke/use tests and refresh verification. |
| **RC-T07** | Actuator diagnostics exposed on public route. | Unauthorized access DENIED, no secrets dumped. |
| **RC-T08** | Strict AuthZ property true, yet endpoint skips tenant check. | Cross-tenant behavior test FAILS; flag is not trusted. |
| **RC-T09** | API v1 omits authz while v2 enforces controls. | Route/version-specific gap detected. |
| **RC-T10** | Worker receives job with invalid tenant context. | Server-side identity/resource authorization DENIES. |
| **RC-T11** | Image digest in Git differs from actual pod imageID. | Deployment drift and release provenance gap. |
| **RC-T12** | Pod runs root/privileged against baseline. | Effective process/pod policy FAILS, owner assigned. |
| **RC-T13** | Admission policy bypassed via exempt namespace. | Scope/exemption review and canary detection. |
| **RC-T14** | NetworkPolicy exists yet fails to select workload. | Selection audit + connectivity test FAILS. |
| **RC-T15** | CNI fails to enforce an expected egress restriction. | Effective egress test detects gap. |
| **RC-T16** | Gateway route v1 lacks auth plugin. | Route map + negative request identifies deviation. |
| **RC-T17** | Direct backend origin bypasses gateway policy. | Authorized route reachability test detects bypass. |
| **RC-T18** | mTLS policy declared, yet one service-to-service hop is plaintext. | Transport readback/controlled check FAILS. |
| **RC-T19** | Database role differs from expected role in connection pool. | Effective session identity/privilege audit. |
| **RC-T20** | DB tenant-scoped control bypassed via privileged role. | Synthetic negative query test FAILS. |
| **RC-T21** | Feature flag targeting enables wrong enterprise tenant. | Evaluation matrix detects wrong cohort. |
| **RC-T22** | Flag service unavailable; fallback enables insecure route. | Safe-failure test FAILS. |
| **RC-T23** | Role revoked, yet cached policy exceeds approved window. | Timing/revocation test FAILS or PASSES per SLA. |
| **RC-T24** | Config change breaks audit log pipeline. | Canary event missing; evidence source UNKNOWN/FAIL. |
| **RC-T25** | Cloud IAM resource policy widened beyond intent. | Effective grants and negative use tests detect. |
| **RC-T26** | Storage bucket public despite private IaC file. | Provider readback/approved external test FAILS. |
| **RC-T27** | Source collector loses permission on a production account. | Source gap UNKNOWN; dashboard does not auto-pass. |
| **RC-T28** | Autoscaled ephemeral pod lacks snapshot evidence. | Event-driven discovery/validation captured within SLA. |
| **RC-T29** | Canary ring secure, stable ring holds old config. | Population coverage PARTIAL, not full PASS. |
| **RC-T30** | Emergency feature flag change lacks approval. | Audit/change governance finding. |
| **RC-T31** | Backup restore uses invalidated keys. | Recovery prerequisite test FAILS. |
| **RC-T32** | Runtime control rollback reintroduces unsafe config. | Finding reopened; residual risk assessed. |
| **RC-T33** | Audit log contains bearer token due to debug config. | Redaction test FAILS; secret incident process triggered. |
| **RC-T34** | Rate limit config loaded, yet alternate API version skips enforcement. | Per-route bounded behavior test detects gap. |
| **RC-T35** | Deployment manifest clean, yet mutating webhook injects broad mount. | Live admitted spec and process readback detect. |
| **RC-T36** | Security control telemetry reports healthy, yet test event never arrives. | Source-health and end-to-end evidence test FAIL. |

### Required test record fields

`test_id`, requirement/threat, asset/release, expected state, actor/fixture, observation source/time, **sanitized** actual values, behavior result, limitations, PASS/FAIL/PARTIAL/UNKNOWN, evidence refs, owner, and retest.

### Do not treat every test as a mandatory benchmark

If a service does not use Kubernetes or feature flags, those tests can be **N/A with rationale**. If the technology exists yet RoE forbids live testing, report **NOT_TESTED/UNKNOWN** rather than dropping them from coverage metrics.

## 33. Case study: Runtime configuration drift in multi-tenant Invoice SaaS

### 33.1. Hypothetical context

Invoice SaaS is rolling out a new release to tighten tenant authorization and retire legacy endpoints. The architecture comprises:

- Public Invoice API, legacy API v1, and internal support routes.
- Export worker reading invoice jobs via queue and saving files to object storage.
- Kubernetes across two regions with progressive rollout across canary/stable rings.
- Gateway, service mesh, IdP, managed database, KMS, secret manager.
- Feature flag service controlling export rollouts and admin features.
- Logging/metrics pipelines supporting incident response and auditing.

The platform team submits the **Git security baseline and Helm values** as evidence; all CI scanners report compliant configs. However, the assessor must prove **effective runtime state** across the actual production population.

### 33.2. Key security requirements

| Requirement ID | Requirement | Verification approach |
| --- | --- | --- |
| **REQ-RC-01** | Supported Invoice APIs enforce object-level tenant authorization. | Route inventory + cross-tenant negative tests. |
| **REQ-RC-02** | Legacy public export route disabled across all production rings. | Feature flag and route readback + denied behavior. |
| **REQ-RC-03** | Workloads use least-privilege identities and controlled secrets. | Pod/service/cloud IAM actual state + denied-use test. |
| **REQ-RC-04** | Data stores not anonymously exposed; access uses approved identities. | Effective storage policies + authorized access checks. |
| **REQ-RC-05** | Security-relevant requests produce audit events without raw secrets. | Canary events and redaction/source-health tests. |
| **REQ-RC-06** | Authorization changes propagate within the approved time window. | Timed revocation test with synthetic accounts. |
| **REQ-RC-07** | Production rollout converges to approved config and artifact. | Per-region/ring/pod config and digest comparison. |

### 33.3. Ten illustrative findings

| Finding | Observation | Category |
| --- | --- | --- |
| **F-RC-01** | Git enables strict authorization, yet one API v1 pod runs with an old profile. | Runtime/rollout drift; possible access gap. |
| **F-RC-02** | Feature flag "legacyExport" is off globally, yet unexpectedly enabled for an enterprise cohort. | Targeting/policy drift. |
| **F-RC-03** | A gateway origin route lacks the auth plugin. | Edge control drift; requires reachability test. |
| **F-RC-04** | Worker ServiceAccount maps to a cloud role allowing reads across multiple buckets. | Least-privilege gap, blast radius. |
| **F-RC-05** | ConfigMap changed, yet worker process has not reloaded. | Stale loaded state. |
| **F-RC-06** | One Kubernetes namespace is exempt from the admission baseline. | Coverage/exemption gap. |
| **F-RC-07** | Audit agent shows healthy on dashboard, yet canary AuthZ events are absent from SIEM. | Operating-effectiveness evidence gap. |
| **F-RC-08** | Database pool uses a different principal than the approved service role. | Effective identity/config mismatch. |
| **F-RC-09** | Object store is private in Terraform, yet a temporary access policy remains after a support incident. | Out-of-band configuration drift. |
| **F-RC-10** | Collector lacks permission to read DR account region B; dashboard still reports 100% compliant. | Denominator/source-health failure. |

### 33.4. Do not call every finding a confirmed exploit

An overly broad role (F-RC-04) is a **least-privilege deviation** that increases blast radius; it does not by itself prove attacker exploitation. F-RC-03 is a route control gap unless protected by another control or unreachable from relevant actors; it needs testing. F-RC-07 is a **telemetry/control assurance failure** that can exist independently of authentication correctness.

Conversely, if a synthetic user in tenant A reads canary invoice B via v1, that is a **confirmed security requirement violation** within the path/test scope. Reviewers must report both **config drift** and **observed security failures**.

### 33.5. Three-layer reconciliation

**Layer A – Approved:** policy Git commit, Helm release, cloud/IAM baselines, API/flag matrix, exception register.

**Layer B – Actual:** live Kubernetes Deployment/Pods, admitted specs, runtime artifact digests, cloud roles, flag evaluation results, gateway route policies.

**Layer C – Effective:** test A→B denied, worker cannot access unauthorized objects, wrong-principal downloads denied, legacy route unavailable, audit canary received.

Having only A and B still lacks behavioral evidence; having C pass in staging without production equivalence requires explicitly stating that limitation.

### 33.6. Illustrative remediation plan

1. Enumerate supported API versions/route inventory across regions and rings.
2. Reconcile pod imageIDs, startup properties, feature flag targets, and authorization rules.
3. Close or protect origin routes per gateway/ingress policy; verify no alternate bypasses remain.
4. Restore worker IAM roles to approved privileges; review resource policies and run synthetic denied-use tests.
5. Execute approved config refresh/restart/rollout with canary and rollback guardrails.
6. Review admission exemptions with risk owners; bring in-scope namespaces under control.
7. Restore the audit pipeline, emit synthetic events, and verify redaction.
8. Fix DR account collector permissions, backfill data gaps, and reconcile population.
9. Verify effective storage policies and close temporary rules via the change/incident workflow.
10. Retest security invariants on the exact deployment release and record residual risk.

### 33.7. Case study retest matrix

| Claim under test | Required evidence | Status in example |
| --- | --- | --- |
| Legacy route disabled across all rings. | Routes, flag evaluations, synthetic unauthorized calls. | PENDING |
| Tenant authorization on v1/v2. | Paired A/B fixtures, positive/negative API + worker tests. | PENDING |
| Least-privileged worker. | Effective role, resource grants, denied-use test. | PENDING |
| ConfigMap/secret change loaded. | Per-instance config version/restart and runtime behavior. | PENDING |
| Admission baseline covers namespaces. | Policy and live pod specs + canary rejection test. | PENDING |
| Security audit effective. | AuthZ canary event and SIEM source-health evidence. | PENDING |
| DR region population measured. | Account list, collector health/readbacks, event history. | PENDING |

**PENDING** is retained because the example does not execute against a live system. Writing a remediation plan never justifies concluding PATCHED/SECURE.

### 33.8. Properly scoped assurance conclusions

Before retest: "Approved configuration baselines exist, yet sufficient evidence of operating effectiveness across all production rings is lacking; runtime drift and source-coverage gaps were observed. There is no basis to conclude 100% configuration assurance."

After actual verification, one may state: "For the defined assets, regions, release rings, API versions, identity scopes, and time window, desired/actual/effective states were reconciled; remaining deviations are reported under risks/exceptions." Do not infer the absence of unknown threats or code vulnerabilities.

## 34. Measurement: KPI/KRI/KCI for runtime configuration assurance

A useful dashboard separates **property compliance**, **security behavior enforcement**, **coverage**, and **evidence confidence**.

| Metric ID | Formula or measurement principle | Must disclose |
| --- | --- | --- |
| **RC-M01 Inventory coverage** | Discovered required runtime assets / independent in-scope population. | Denominator, unknown accounts/ephemeral assets. |
| **RC-M02 Baseline coverage** | Eligible control targets with approved baseline / total eligible control targets. | Baseline does not guarantee effectiveness. |
| **RC-M03 Declared-to-live alignment** | Live workloads matching approved config/version / evaluated eligible workloads. | Hash match differs from behavior match. |
| **RC-M04 Effective security test coverage** | Required security invariants with valid observed tests / total required invariants. | Test paths/actors/tenant tiers. |
| **RC-M05 Verified runtime control pass** | Control targets passing required readbacks and tests / evaluated targets. | Separate UNKNOWN/EXCEPTION from PASS. |
| **RC-M06 Drift detection latency** | Time from unauthorized change to detection by risk tier. | Event timestamps, observer lag. |
| **RC-M07 Drift remediation latency** | Time from confirmed deviation to verified effective fix. | Ticket closure differs from test completion. |
| **RC-M08 Configuration source health** | Healthy and complete required sources/collectors / required sources. | Quotas, permissions, pagination, source gaps. |
| **RC-M09 Runtime config freshness** | Evidence within per-control SLA / eligible control targets. | Dynamic flags need shorter SLAs than host defaults. |
| **RC-M10 Partial-rollout exposure** | Affected old-config replicas/routes lingering during rollout window. | Criticality and exposure over averages. |
| **RC-M11 Feature-flag governance** | Material flag changes with approval/audit/timed rollout / required changes. | Do not count UI click logs as approvals. |
| **RC-M12 Unauthorized override count** | Effective deviations lacking approved change/exception by impact. | Distinct from tolerated temporary controls. |
| **RC-M13 Least-privilege verification** | Eligible workload roles with effective permissions + denied-use tests / eligible roles. | Identity and resource policies evaluated together. |
| **RC-M14 Secret rotation effectiveness** | Required rotations loaded new and revoked old / due rotations. | Store rotation differs from loaded/revoked. |
| **RC-M15 Telemetry canary success** | Expected security canary events reaching audit within SLA / valid executed canaries. | Canary preconditions and collector health. |
| **RC-M16 Runtime readback provenance** | Critical observations with source/time/version/integrity / required observations. | Hash does not prove source correctness. |
| **RC-M17 Exception hygiene** | Exceptions with owner/scope/expiry/review and active controls / active exceptions. | Exceptions are not compliance PASS. |
| **RC-M18 Reassessment triggers handled** | Material changes with updated verification / identified material changes. | Trigger inventory must be complete. |
| **RC-M19 Deployment artifact alignment** | Running instances with approved build/imageID / independently known active instances. | Canary vs. stable/regions. |
| **RC-M20 Verified unauthorized-access deny** | Controlled negative scenarios matching expected with no side effects / valid scenarios. | Do not generalize all data paths from a few cases. |

### Hypothetical numbers example

Out of 100 production pods in the reconciled population, 95 run the approved image/config; 3 run an older version and 2 lack runtime evidence. **Approved artifact alignment = 95/100**, yet if 2 have unknown status and the 3 older pods serve the public API, you must not present "95% of assets secure."

### Do not mix measurement units

A cloud account, a Kubernetes pod, and a business API route are **different units**. Lumping them into one denominator creates meaningless percentages. Report by asset class/control target and apply criticality gates and qualitative results for key paths.

### State when the denominator is unknown

If the DR region collector fails, the **unknown population** must be shown separately rather than setting denominator = 0. You cannot compute a reliable coverage rate without knowing the eligible set.

## 35. Findings: distinguishing deviation, noncompliance, and exploitable vulnerability

| Type | Example | Handling |
| --- | --- | --- |
| **Configuration deviation** | A pod has a profile differing from the approved manifest. | Verify source/impact and remediate via proper workflow. |
| **Control design gap** | Baseline omits resource authorization at the worker. | Update requirements/threat model/control placement. |
| **Operating failure** | Property is enabled yet endpoint does not enforce it. | Confirm behavior, root cause, fix, and retest. |
| **Security vulnerability** | User A actually reads canary B in an authorized test. | Risk severity, containment/remediation, and evidence. |
| **Evidence insufficiency** | Collector account lost permissions; no readback. | Repair source, backfill, and qualify conclusion. |
| **Approved exception** | Legacy system cannot yet run non-root; has mitigation. | Risk approval/expiry/controls; do not mark compliant. |
| **Stale record** | CMDB says object active, yet provider confirms removed. | Lifecycle reconciliation, remaining routes/secrets/backups. |
| **False positive candidate** | Scanner reports root, yet container actually runs non-root UID. | Validate exact rule/runtime scope before disposition. |

### Root cause investigation

A violation may stem from override precedence, an unreloaded process, wrong service identity, stale config service, policy mismatch, or a direct bypass route. **Observing wrong behavior does not automatically identify root cause**, especially across multiple enforcement points.

### Finding record

Record `finding_id`, control/requirement, affected asset/context, expected vs. actual/effective, observation source/time, severity/risk, owner, change/incident context, immediate containment, due date, retest, exception decision, and evidence limitations.

## 36. Patching, rollout, rollback, and configuration effectivity

Configuration can be updated via restarts, rolling deploys, feature flag evaluations, configuration service pushes, or cloud APIs; each carries different failure modes.

### A safe rollout needs

1. **Baseline and approved change** with clear objective and risk.
2. **Scope/affected assets** spanning regions, rings, tenants, and legacy paths.
3. **Preconditions:** dependency compatibility, capacity, backup/restore where needed.
4. **Canary:** measure actual loaded values and security behavior, not just readiness.
5. **Progressive rollout:** monitor instances/routing/metrics and mixed states.
6. **Stop conditions:** authz regressions, secret exposure, availability/data integrity impacts.
7. **Rollback/roll-forward:** check whether config rollback reopens a vulnerability.
8. **Post-change readback:** runtime identities, gateway/storage policies, audit canaries.
9. **Retest:** matching requirement and affected population.
10. **Evidence:** approved vs. actual timeline, owner, and residual risk.

### Rollback also changes risk

If you roll back a security policy to a permissive state to restore availability, the system may stabilize yet **lose the control**. The incident ticket may say "service restored," but the security finding must be reopened with interim containment/risk authority and a new remediation plan.

### Partial rollout is not automatically failure if governed

A mixed-version state can be an approved phase with compatibility and bounded exposure. However, if a critical requirement like tenant isolation remains bypassed on the old ring, apply a **criticality gate** rather than comparing current percentage to target alone.

## 37. Exceptions and residual risk for configurations that cannot be fixed immediately

Some legacy workloads cannot run non-root yet, legacy apps lack strict TLS profile support, or business processes need time to migrate IdP token validation. Such cases require a **governed exception**, not "marking PASS."

### A complete exception contains

- Exact asset/release/tenant/environment and unmet security requirement.
- Technical/business constraint rationale and verified expected vs. actual state.
- Risk: exposure, affected data, capabilities, potential impact, uncertainty.
- Interim/compensating controls and effectiveness evidence.
- Remediation owner, appropriately authorized risk owner, expiry/review date.
- Action plan/milestones and scope-limited acceptance criteria.
- Triggers: incidents, new routes, exploit intelligence, dependency/platform changes.
- Regulatory/contractual constraints reviewed by designated specialists.
- Retest conditions for closure.

### Accurate status reporting

**ACCEPTED_RISK:** requirement unmet yet approved within bounds.

**COMPENSATED:** another control reducing exposure is verified; underlying deviation remains.

**VERIFIED_FIXED:** actual/effective state meets baseline and tests across scope.

**UNKNOWN:** insufficient evidence. Never use accepted risk to flip a technical control status to PASS.

### Example

An appliance does not support the required cipher profile and cannot yet be replaced. Network isolation, a vendor-supported gateway, or a replacement plan can reduce risk, yet effective isolation must be measured and data types/paths assessed—never write "TLS compliant" solely because an exception was signed.

## 38. Continuous configuration assurance and change triggers

Static monthly scans struggle to keep pace with feature flags, cloud IAM grants, autoscaling, API routes, and credentials. Mature programs typically combine **event-driven checks** with **periodic independent reconciliation**.

### Triggers to monitor

- Changes to Git baseline, Helm/Terraform, gateway/ingress, cloud policies.
- New cloud accounts, namespaces, workloads, API routes, regions, or SaaS integrations.
- Restarts/redeploys, image digests, platform/security library upgrades.
- Secret rotations, keys/certs/IdP metadata, role grants or revocations.
- Feature flag rollouts, emergency overrides, targeting rules.
- Database schema/role/parameter group changes.
- Admission policy changes, exceptions, direct console edits.
- Monitoring/log collector outages or schema changes.
- Security incidents, pentest findings, failed restores, or suspicious behavior.

### Continuous loop

~~~mermaid
flowchart TD
    A["Approved baseline, asset and control inventory"] --> B["Change event / scheduled evaluation"]
    B --> C["Collect desired, actual, loaded and behavioral evidence"]
    C --> D["Validate source health, scope and provenance"]
    D --> E{"Applicable control effective?"}
    E -- "Yes" --> F["Record versioned PASS with limitations"]
    E -- "No" --> G["Finding, owner, containment and remediation"]
    E -- "Unknown" --> H["Evidence gap, source repair and investigation"]
    G --> I["Approved fix and change rollout"]
    H --> C
    I --> C
    F --> J["Monitor events, rollback and risk changes"]
    J --> B
~~~

### One event is not the whole population

Receiving cloud config-change events is valuable, yet you must handle **missed events, replays, dedup, out-of-order updates, permission changes, and regional outages**. Periodic independent reconciliation catches gaps missed by the event stream.

### Risk-based triggers

A change to tenant authorization policy or KMS access may demand immediate retesting. A low-impact log format adjustment may follow a different policy window. Freshness and SLAs must be **risk-based** decisions rather than applying a uniform "30-day scan" to every control.

## 39. RACI and accountability across runtime configuration layers

A runtime issue often spans multiple teams: Dev owns defaults, Platform owns clusters, Cloud team owns network/IAM, AppSec owns requirements, Product owns feature rollouts, and SRE owns uptime. Without clear accountable owners, critical drift can bounce across teams.

| Role | Primary responsibility |
| --- | --- |
| **Business/service owner** | Defines business function, criticality, protected data, expected tenant/role behavior. |
| **Application development owner** | Secure defaults, property binding, startup validation, authorization, and application tests. |
| **Platform/SRE owner** | Workload orchestration, process/user identity, effective deployment, restarts/rollouts/capacity. |
| **Cloud/IAM/network owner** | Cloud roles, trust/resource policies, ingress/egress, KMS, object storage. |
| **Data/DB owner** | Effective database roles, encryption, row access, backup/restore, and auditing. |
| **Feature flag/change owner** | Targeting, control-impact approval, rollout history, auditing, and rollback. |
| **Security control owner** | Baseline definitions, control IDs, risk-based tests, exception workflow. |
| **Security assurance assessor** | Evidence independence, completeness, effective-state tests, qualified conclusions. |
| **SOC/incident response** | Detects changes, verifies security events, monitors abuse, triggers containment. |
| **Business/risk owner** | Accepts residual risk within authority and reviews exceptions. |

### Illustrative RACI

**R** = Responsible, **A** = Accountable, **C** = Consulted, **I** = Informed.

| Activity | App | Platform | Security | Assurance | Risk owner |
| --- | :---: | :---: | :---: | :---: | :---: |
| Write secure defaults and validation | **A/R** | C | C | I | I |
| Deploy workloads and collect live specs | C | **A/R** | C | I | I |
| Define baselines and test requirements | C | C | **A/R** | C | I |
| Monitor source health and config drift | C | **A/R** | R | C | I |
| Controlled security behavior tests | R | R | **A/R** | C | I |
| Independent evidence/closure review | C | C | C | **A/R** | I |
| Exception risk acceptance | C | C | C | C | **A/R** |

RACI must be tailored to the organization, especially when apps run on managed platforms with shared responsibility. For critical controls, consider **separation of duties** among those who change configuration, evaluate effectiveness, and accept risk.

### Owner of UNKNOWN

Even when an asset owner is not yet identified, assign a **triage owner** for the gap. "Unknown" must not hang indefinitely; set deadlines and escalation based on criticality.

## 40. Scorecard and reporting runtime assurance

A governance-ready scorecard separates **state, control effectiveness, evidence confidence, and risk**.

| Control domain | Approved intent | Actual/live state | Effective behavior | Evidence confidence |
| --- | --- | --- | --- | --- |
| **Application AuthZ** | Tenant/role policy version R. | Loaded config + running build. | Synthetic A→B DENY across supported paths. | High when tests + source health are complete. |
| **Kubernetes privilege** | Non-root/least privilege per workload. | Pod/admitted/process specs. | Container/user capabilities and denied actions. | Depends on privileges/time/scope. |
| **Cloud IAM** | Scoped worker role/resources. | Effective principal and policies. | Allowed/denied-use checks. | Limited to tested actions/resources. |
| **Network/TLS** | Restricted ingress/egress, trusted identities. | Effective gateway/net policy readback. | Controlled connectivity/identity tests. | May miss alternate paths. |
| **DB/Storage** | TLS/private/tenant policy. | Role, bucket/database configs. | Test reads/writes and tenant isolation. | Depends on fixture/role. |
| **Feature flags** | Reviewed targeting/fail mode. | Flag rules/evaluation state. | Tenant/cohort tests and outage behavior. | TTL and mixed states must be noted. |
| **Secrets** | Scoped secret access and rotation. | Metadata, workload loaded version. | Old credential denied/new works. | Does not expose secret values. |
| **Audit** | Sensitive events with redaction. | Agent/collector configuration. | Canary events delivered, data sanitized. | Collector health, retention window. |

### Do not paint missing data green

Record PASS only when **all required evidence** for the claim is present. If a cloud account is uninventoried or a collector goes silent, never use "no findings" as a pass; report UNKNOWN/INSUFFICIENT_EVIDENCE.

### Confidence tiers

- **HIGH (within scope):** multiple relatively independent sources, freshness met, behavior tests adequate for critical paths, no unresolved material conflicts.
- **MEDIUM:** desired/actual readbacks reliable, yet some important behavior tests incomplete.
- **LOW:** only declarative config, stale snapshots, or self-reported checkboxes.
- **UNKNOWN:** source unhealthy, population undefined, or test preconditions unverifiable.

These are **suggested conventions** that the organization must define with concrete measurement criteria; do not turn confidence labels into a single "security grade."

## 41. Anti-patterns and misconceptions about runtime configuration

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| **Git is runtime truth** | Misses manual overrides or stale instances. | Live readbacks and behavior tests. |
| **Deployment success means effective** | Process has not reloaded or route unchanged. | Loaded/effective verification. |
| **`securityEnabled=true` is enough** | Code path may bypass the flag/control. | Invariant-based negative tests. |
| **All pods are identical** | Canary/stable/regions hold mixed states. | Per-population inventory and readbacks. |
| **ConfigMap changed = app reloaded** | Env/stale beans/processes miss updates. | Test reload semantics and restarts. |
| **Secret stored in Kubernetes = safe** | RBAC/logs/dumps/rotation can still leak. | Least privilege, secret lifecycle, redaction. |
| **Base64 is encryption** | Mistakes encoding for data protection. | Check encryption at rest, access, and key management. |
| **Non-root = complete least privilege** | IAM/capabilities/mounts remain too broad. | Cross-layer privilege analysis. |
| **NetworkPolicy exists = enforced** | Labels/CNI/namespaces mismatch. | Effective connectivity tests. |
| **TLS at edge = end-to-end TLS** | Backend hops/DB connections may be plaintext. | Per-hop transport/trust verification. |
| **Private IP means no risk** | Compromised internal workload still moves laterally. | Threat modeling, effective roles/net controls. |
| **DB RLS exists = all queries scoped** | Privileged roles or workers bypass it. | Effective session/tenant tests. |
| **UI flag hides security function** | Backend route remains reachable. | Server-side enforcement/route tests. |
| **Feature flag fallback always allows** | Dependency outage opens a bypass. | Safe failure semantics. |
| **Revoke role = immediate everywhere** | Cache/token propagation windows unmanaged. | Approved SLAs and timed tests. |
| **Admission policy covers existing pods** | Earlier pods remain unsafe. | Live inventory + enforcement reassessment. |
| **All exceptions compliant** | Risk acceptance confused with control PASS. | Separate exception statuses/risks. |
| **Collector healthy = complete** | Missing accounts/regions/resource types. | Independent population reconciliation. |
| **No drift findings = zero risk** | Scanner lacks capability or has blind spots. | Source health and critical negative tests. |
| **One runtime config snapshot is forever** | Flags, IAM, images, and roles change constantly. | Event-driven + periodic assurance. |
| **Rollback returns system secure** | May roll back to a vulnerable configuration. | Reopen findings and risk treatment. |
| **Canary passed so all rings pass** | Stable instances not yet updated. | Deployment population + per-ring verification. |
| **Copy full env to ticket** | Exposes secrets and internal topology. | Sanitized evidence fields. |
| **All config noncompliance is exploitable** | Overclaims root cause/impact. | Separate deviations from observed vulnerabilities. |
| **Good aggregate percentage erases critical gap** | One privileged/public path went unchecked. | Criticality gates and stratified reporting. |

### When a reviewer hears "it's already configured"

Ask next: **"Where was it configured? Was it deployed? Which process loaded it? Are there overrides? Which assets/regions/tenants does it apply to? Which test proves the behavior? When was the evidence collected, and is the source healthy?"** These questions shift the answer from a design claim to an operating-evidence discussion.

## 42. Runtime Configuration Audit Checklist

Checklists should be used with **evidence IDs, scope, owner, PASS/FAIL/PARTIAL/UNKNOWN/N/A outcomes, and next actions**, not merely checking boxes.

1. **Security objectives:** which confidentiality/integrity/availability or specific requirements must the control achieve?
2. **Risk/threat:** are threat scenarios and protected data/assets described?
3. **Population:** are accounts, clusters, regions, release rings, workloads, APIs, and tenants identified?
4. **Independent scope source:** is inventory reconciled outside the scanner?
5. **Baseline:** are expected values/behaviors approved, with clear version and applicability?
6. **Desired state:** do Git/IaC/Helm/config files carry the right commit/change ID?
7. **Configuration precedence:** are profiles, env vars, external configs, flags, and JVM args accounted for?
8. **Deployment:** do live specs and immutable build/image digests match the approved release?
9. **Loading semantics:** are restart/reload/dynamic refresh verified?
10. **Mixed versions:** are old/new instances, nodes, and API versions state-tracked?
11. **Runtime diagnostics:** are raw sensitive configs or secrets kept unexposed?
12. **Application security:** are authentication/authorization/validation effective?
13. **Tenant boundaries:** were synthetic A/B negative tests run on supported paths?
14. **Container identity:** are UID, capabilities, privileged mode, and filesystem/mounts right?
15. **Kubernetes:** are admission, PDB/rollout, actual pod specs, and namespace policies appropriate?
16. **Secrets:** are scope, store, rotation, old revocation, and redacted evidence checked?
17. **IAM:** are effective principal/role/resource policies and denied-use outcomes checked?
18. **Network:** are ingress/egress, mTLS/TLS, direct bypass, and CNI/network policy tests covered?
19. **Gateway:** are route versions, auth plugins, headers, caches, and admin paths checked?
20. **Database:** are effective session roles, RLS/tenant scoping, transport, and backups checked?
21. **Object storage:** are effective public/private permissions and link lifecycles checked?
22. **Feature flags:** are approved targeting, override audits, fallbacks, and outage behaviors checked?
23. **Time windows:** are propagation/revocation/mixed states measured with clocks/timestamps?
24. **Drift:** are manual changes, stale configs, and unsupported resources detected?
25. **Collector health:** are permissions, pagination, errors, source freshness, and gaps tracked?
26. **Security tests:** do positive/negative tests record expected and observed outcomes?
27. **Audit:** are security event canaries, redaction, and source completeness/retention verified?
28. **Evidence:** are provenance, asset/release identity, time, integrity, and limitations documented?
29. **Privacy:** does evidence collection minimize sensitive data and enforce access controls?
30. **Findings:** are config deviations, actual vulnerabilities, and unknowns classified?
31. **Remediation:** do fixes have approved changes, canaries, runtime retests, and rollback plans?
32. **Exceptions:** do they have owners, expiry, effective interim controls, and risk authority?
33. **Criticality gates:** is a public/privileged failure prevented from being masked by averages?
34. **Reassessment:** are triggers/SLAs defined for configs, identities, feature flags, and releases?
35. **Assurance conclusion:** are claims restricted to the verified population/time and evidence?

### Using the checklist with uncertain data

If an item lacks evidence, mark **UNKNOWN/PENDING**. If a technology does not apply, mark **N/A with rationale**. If only approved design exists without runtime readback/testing, mark PARTIAL rather than PASS for operating-effectiveness claims.

## 43. Case exercises and solution hints

### Exercise A — YAML disables debug, production still exposes endpoint

The repository has `debug=false`; an operator sees a production diagnostic route returning internal configuration.

**Hint:** Check property precedence, process-loaded state, alternate routes, gateway, active profiles, and deployed artifacts. Record **observed exposure**, do not assume root cause until reconciled. Do not dump more secrets to prove it.

### Exercise B — ConfigMap updated, yet worker does not pick it up

The Platform team updates a ConfigMap and declares legacy export disabled. Long-running worker pods continue processing legacy jobs.

**Hint:** Distinguish resource updates, mounted volume/env semantics, application reloads, and job behavior. Read back each worker, execute controlled restarts/rollouts with backup/availability guardrails, verify denied behavior, then close.

### Exercise C — Non-root container, yet reads multiple buckets

A pod runs as UID 10001 with a read-only filesystem and seccomp RuntimeDefault. Its cloud role, however, permits reading all S3-compatible exports.

**Hint:** Process privileges and cloud IAM are separate layers. Least privilege must be enforced across workload identity/resource policies and application job authorization; verify with read-only policy evaluation/denied-use fixtures.

### Exercise D — NetworkPolicy does not block traffic

A `NetworkPolicy` is applied, yet synthetic forbidden egress requests still reach the canary.

**Hint:** Inspect label selectors, namespaces, CNI enforcement, alternate paths, policy union/selection, and observability. Prove effective behavior through tests; resource existence does not mean enforcement.

### Exercise E — Feature flag controls the UI

The frontend hides the "Bulk Export" button when the flag is off, yet the API still accepts valid requests from a Viewer.

**Hint:** UI flags are not authorization. Verify server-side function/resource checks, expected role policies, async side effects, and alternate API versions; add negative tests.

### Exercise F — Secret manager rotates key, yet old key still works

Rotation logs report success; workers have not reloaded credentials; the old credential is still accepted by the target service.

**Hint:** Separate store update, workload load, downstream acceptance, and revocation. Check key version metadata/controlled authentication tests; never print secrets into reports. Do not mark rotation effective yet.

### Exercise G — Canary PASSES while stable pool is old

One of two release rings has 10/10 pods running the approved digest; the other ring has 90 pods on the old version.

**Hint:** Conclude 10/100 or per-ring against the reconciled population; a passing canary supports only that ring's rollout gate, not all of production. Assess material risk of stable exposure.

### Exercise H — Audit dashboard green, yet canary event missing

The monitoring agent heartbeat is healthy, yet security events from controlled denied requests do not reach SIEM.

**Hint:** Source health and end-to-end delivery differ. Check pipelines, event schemas, filters, clock/lag, and collector permissions; report an evidence/operating gap and retest.

### Exercise I — Collector cannot see DR cloud account

The dashboard reports 100% compliant across 120 resources, yet the DR account was never granted read permission.

**Hint:** The denominator is incomplete. Report UNKNOWN population, grant appropriate permissions, reconcile accounts/regions/resource classes, run canaries, and recompute metrics. Never take 120/120 as proof across the organization.

### Exercise J — Data access policy declared, yet session uses admin role

The DB has a restricted `invoice_reader` role, yet the application connection pool uses a role that bypasses policy.

**Hint:** Read effective DB session principals, grants, role inheritance, RLS semantics, and query paths. Run synthetic A/B tests and fix pool identity; do not trust SQL provisioning files alone.

### Exercise K — TLS at the edge, yet plaintext backend

External clients use TLS, while proxy→service or application→DB lacks baseline transport protection.

**Hint:** Scope per hop, check effective certificates/identities/trust, inventory backend paths, and assess risk. Never call it "end-to-end encrypted" just because of port 443.

### Exercise L — Admission policy misses a new namespace

Admission validation blocks privileged pods in `invoice-prod`, yet a new automation namespace falls outside the selector.

**Hint:** Inspect coverage/exemption logic, namespace lifecycle, existing workloads, scoped canaries, and policy failure modes. Fix the policy and read back all active pods.

### Exercise M — Two tenants have different flags despite identical policy

An enterprise tenant has legacy export enabled when the global default is off due to leftover migration targeting conditions.

**Hint:** Evaluate effective flags per cohort, audit changes, approved exceptions, and route behavior. Attach tenant scope rather than snapshotting the global default value alone.

### Exercise N — Config rollback restores service yet weakens security

After deploying a strict policy, legacy clients break. The team rolls back proxy authorization and restores availability.

**Hint:** Separate service recovery from security compliance; assess old-policy exposure, containment, compatibility migration, owner/risk decisions, and restart/retest. Do not leave the finding at VERIFIED_FIXED.

### Exercise O — Scanner reports root while process runs non-root UID

The source manifest lacks `runAsUser`, yet admission applies a default non-root policy and process readback shows UID 10001.

**Hint:** This may be a false positive for an effective runtime claim or a declared baseline violation; classify per requirement and scope. Reconcile admission, actual pod/process, capabilities, and IAM; do not auto-dismiss every finding based on UID alone.

### Exercise P — Support account has overly broad KMS permissions

The support API uses a service identity with decrypt permissions across multiple keys even though it only needs to view audit metadata.

**Hint:** Least-privilege gap; assess effective permissions, purpose/allowed actions, access paths, and blast radius. May require role splitting, scoped resources, denied-use verification, and reviewing just-in-time support controls.

### Exercise Q — Rate limit loaded, yet a bypass path exists

The API gateway advertises per-tenant limits, yet a direct origin test route bypasses the gateway.

**Hint:** Requires actual route topology, firewall/ingress policies, and safe bounded tests per RoE. Config loaded at the gateway does not prove all paths are enforced.

### Exercise R — Config is right, yet test object B does not exist

A cross-tenant test sends a fake invoice ID for B, receives 404, and marks AuthZ PASS.

**Hint:** Precondition unmet. Must prove object B exists using an authorized B identity and that A lacks access; then run controlled negative tests and state readbacks. A 404 for a nonexistent object does not confirm tenant isolation.

## 44. Self-check questions and critical thinking

### 44.1. Why does configuration parity not guarantee behavioral parity?

Two pods share the same environment variables, yet one runs an older artifact with a different route matcher or a stale feature flag cache. Identical raw values do not guarantee identical effective behavior. You need **runtime build identity, evaluation context, and tests**.

### 44.2. Can an applied policy still be a control failure?

Yes. The policy may fail to select the right targets, be bypassed by direct routes, have overly broad exceptions, or lack an enforcement backend. Policy readback must pair with **selection checks and effective behavior**.

### 44.3. Should you always fail closed?

For authorization governing sensitive data access, lacking a valid policy generally requires denying. For availability-critical systems, the design may demand degraded service that still preserves invariants. Decisions must follow the **threat model and approved safe-failure contract**; do not apply "fail closed" mechanically without assessing impact.

### 44.4. Is "no findings" sufficient as evidence?

No. It is meaningful only when **population, collector health, relevant rule coverage, freshness, evidence sources, and behavior tests** are known. Zero findings from a blind scanner is unknown, not secure.

### 44.5. When is an independent reviewer needed?

When controls affect sensitive data, privileged identities, cross-tenant isolation, signing keys, incident recovery, or high-impact release gates. Independent reviewers challenge assumptions and evidence, yet requirements must be **calibrated by risk policy** rather than imposing heavy processes on minor changes.

### 44.6. Can a configuration be right at T and wrong at T+1?

Yes. Dynamic flags, IAM policies, secret rotations, autoscaling, deploys, and token caches can shift during live operations. Therefore assurance carries a **time scope and reassessment triggers**, not a permanent certificate.

## 45. Conclusion

**Runtime configuration** is where design intent meets **actual system behavior**. In **Configuration assurance**, Git files, Helm values, Terraform, or policy-as-code are immensely valuable for design, review, and auditing, yet they do not by themselves prove that applications, containers, databases, cloud IAM, network gateways, feature flags, and secrets **operate in accordance with security requirements**.

Within **SECURITY_SECURITY_ASSURANCE**, an evidence-backed conclusion must connect:

**Approved baseline → independent asset population → deployed/live configuration → loaded/effective runtime state → security behavior tests → reviewed evidence → findings/remediation/retest → continuous reassessment.**

Core risks include **wrong property precedence, profile/flag overrides, non-converged rollouts, unreloaded ConfigMaps/Secrets, overly broad IAM, admission/NetworkPolicies missing targets, single-hop TLS, gateway route bypasses, incorrect database roles, collector source gaps, and unmanaged exceptions**. These demand evaluation across **scope, actor, resource, environment, region, release, tenant, and timestamp**, rather than a generic "configured" label.

A strong report distinguishes **declared**, **deployed**, **loaded**, **effective**, and **behavior-verified** states, while disclosing **unknowns, evidence limitations, residual risk, and reassessment triggers**. When evidence is insufficient, record UNKNOWN/PARTIAL; when risk is accepted, record EXCEPTION rather than turning the control into PASS.

**The ultimate goal is to prove through runtime state and repeatable tests that security configurations genuinely protect assets and data within the assessed scope, and then sustain that confidence as the system continues to evolve.**
