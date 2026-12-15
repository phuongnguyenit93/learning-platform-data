# Cloud Security Assurance – Evidence-Based Assessment of Security Assurance in Cloud Environments

## Learning Objectives

After this lesson, you can:

- Explain **cloud security assurance** and distinguish it from cloud security, cloud compliance, cloud posture monitoring, penetration testing, and point-in-time audits.
- Delineate **shared responsibility**, control ownership, and inherited/co-managed controls across IaaS, PaaS, container platforms, serverless, and SaaS, avoiding the misconception that "the provider handles everything."
- Construct an **assurance claim** with scope, risk, security objective, requirement, control, test, evidence, limitations, and confidence.
- Identify assets across multiple cloud accounts/projects/subscriptions, regions, workloads, and identities; recognize **ephemeral resources, shadow cloud, asset drift**, and missing telemetry.
- Model trust boundaries among users, identity providers, APIs, the cloud control plane, data plane, network, storage, KMS, CI/CD, and service-to-service communication.
- Assess control groups covering IAM, workload federation, least privilege, networking, encryption/key management, backups, logging, configuration, supply chain, and incident response.
- Organize **policy-as-code, configuration assessment, runtime verification, drift detection, and continuous control monitoring** to avoid "pass once and forget."
- Distinguish evidence of **design, implementation, and operating effectiveness**; handle stale, incomplete, contradictory, and provider-derived evidence.
- Design risk-based coverage metrics, requirement/test catalogs, reports, and finding remediation; never treat "green CSPM" or "available SOC 2 report" as proof that all objectives are met.
- Practice with Rego/policy-as-code examples, Java 17/JUnit, YAML evidence registers, and case studies of Java/Spring Boot systems in the cloud.

## 1. What Is Cloud Security Assurance?

**Cloud security assurance** is a program for **assessing and maintaining evidence** demonstrating that cloud environments, workloads, and operations meet **defined security objectives**, at a specific time/scope and throughout continuous change.

Cloud security covers **designing and operating** controls such as IAM, encryption, network segmentation, monitoring, and backups. Cloud security assurance asks a different question:

> "What evidence is trustworthy enough to conclude that the right controls are implemented, effective on real assets and data, continuing to operate, and which parts cannot yet be confirmed?"

For example, an architecture states "S3 bucket private" or "object storage must not be public." Achieving assurance requires more than a diagram:

1. Identify the **bucket/account/project/region** and data classification.
2. Inspect effective public access policies at the resource, account/organization, ACL, or equivalent layers provided by that cloud.
3. Verify access paths through applications, signed URLs, identities, and networks per policy.
4. Reconcile runtime configuration and recent changes against the baseline.
5. Execute **safe negative access tests** using authorized test principals and synthetic objects.
6. Verify logging and alerts when configurations change outside policy.
7. Record evidence timestamps, sources, revisions, assessors, gaps/limitations, and owners.

The claim "bucket is private" only **passes within scope** when evidence matches the access paths and requirements to be proven. A CSPM rule reporting PASS does not automatically prove the application cannot issue **overly broad signed download URLs** or that data is not exposed via an API.

### Within the SECURITY_SECURITY_ASSURANCE Module

This module teaches how to establish **security objectives, risk assessments, controls, tests, audits, and finding remediation** across the full development/operations lifecycle. Cloud security assurance brings that mindset into environments with centralized management APIs, rapidly changing assets, managed services, and multi-party shared responsibility.

**Mental formula:**

~~~text
Cloud assurance =
  scoped risk/objective/requirement
  + control ownership and effective design
  + implementation/operation verification
  + trusted evidence with freshness and coverage
  + finding, exception, remediation and retest
  + reassessment when cloud conditions change
~~~

No single percentage or product automatically proves the entire system is "secure."

## 2. Distinguishing Easily Confused Terms

| Term | Question answered | Does not automatically prove |
|---|---|---|
| **Cloud security architecture** | How are controls and trust boundaries designed? | Controls are running properly at runtime |
| **Cloud security engineering** | How are protections configured, deployed, and operated? | Evidence of effectiveness and coverage is complete |
| **Cloud security assurance** | Is there adequate evidence that objectives are met in scope? | Zero remaining risk exists |
| **Cloud compliance** | Are applicable standards/regulations/contractual requirements met? | A system cannot be exploited |
| **CSPM** (cloud security posture management) | Do cloud resources have configuration/rule deviations? | Business authZ or app-layer data exposure |
| **CWPP** (cloud workload protection) | Do workloads/hosts/containers show runtime risk signals? | All cloud controls and business requirements |
| **CIEM** (cloud infrastructure entitlement management) | Are effective cloud permissions overly broad/unused? | Permissions are properly enforced per business object |
| **CNAPP** (cloud-native application protection platform) | Aggregates posture/workload/identity/code signals | Automatically completes an authoritative assessment |
| **Cloud pentest / DAST** | Can specific attack paths bypass boundaries? | The entire cloud population was tested |
| **Cloud provider audit report** | Does the provider have control assertions for the report scope/period? | Your tenant/customer configuration is correct |
| **Control monitoring** | Has a control/state changed or failed? | The control fits every risk scenario |

Product names and offered capabilities vary by provider; this lesson uses universal concepts only. When applying them, inspect actual service documentation and evidence policies.

## 3. Shared Responsibility: Delineating Accountability Properly

### 3.1. Responsibilities Vary by Service Model

The shared responsibility model typically distinguishes:
- **Cloud provider:** components the provider genuinely operates, such as parts of datacenters, physical infrastructure, and service platforms.
- **Cloud customer:** data, identities, application code, modifiable configurations, access, service usage, monitoring, and controls within their authority.
- **Shared / co-managed:** some activities depend on model/service/configuration, e.g., patching, encryption, recovery, logging, networking.
- **External partners / vendors:** IdPs, SaaS, CDNs, third-party CI, support channels, and subprocessors with their own contracts/permissions.

**There is no single immutable matrix for all IaaS/PaaS/SaaS.** You must read the **shared-responsibility documentation of the specific service** and determine each control activity rather than inferring from the label "managed."

### 3.2. Conceptual Matrix

| Control domain | IaaS VM | Managed PaaS / database | SaaS |
|---|---|---|---|
| Physical datacenter | Primarily provider | Primarily provider | Primarily provider |
| Guest OS / package patching | Usually customer | Depends on service/provider and version choices | Usually provider |
| Application code | Customer | Customer for self-deployed apps | Primarily vendor; customer still configures integrations |
| Identity, roles, and access | Customer | Customer for configured roles/permissions | Customer for tenant accounts/SSO/sharing |
| Data and classification | Customer | Customer | Customer retains obligations for data use/sharing |
| Storage encryption | Provider platform + customer choices | Service-specific shared | Contract/service-specific; customer has settings |
| KMS / key lifecycle | Depends on provider- vs. customer-managed keys | Service-specific | Depends on integrations and contracts |
| Network policies | Customer VPC/security groups/host | Service networking/customer connectors | Customer access/network configuration where available |
| Backup / restore | Customer design/operation | Managed capabilities + customer policies | Contract/vendor capability + customer contingency |
| Audit logging | Provider events + customer log enabling/retention | Service-specific | Customer tenant audit logs + vendor evidence |
| Incident response | Provider handles platform scope | Shared / handoff | Vendor + customer per data/account |
| Security assurance | Customer verifies own part and evaluates provider evidence | Customer verifies applicable control portions | Customer performs vendor/tenant/control assurance |

This is a learning model; specific assignments must be based on the **service and contract**.

### 3.3. Control Inheritance Is Not Unconditional Evidence

An organization may **inherit assurance** from the provider for controls truly managed by the provider. Yet it must verify:
- Does the provider report/service scope cover the workload's exact service/region?
- Does the reporting period match the assessment timeframe?
- Does the report have any exceptions, qualifications, or carve-outs?
- Do provider controls depend on **Complementary User Entity Controls (CUECs)** or other customer controls?
- Have keys, logs, networks, or identity options that customers must configure been verified?
- Are there subservice organizations or third-party dependencies outside the report?
- What areas does the provider offer no direct observability into?
- Which risks and obligations remain with the customer?

**A certified provider does not mean your tenant meets requirements.** A provider may implement encryption at rest for managed storage while a user still grants public access or the app sends data out via another endpoint.

### 3.4. Sample Control Ownership RACI

| Activity | Cloud / platform team | App team | Security / AppSec | Risk / GRC | Provider |
|---|---|---|---|---|---|
| Account / project baseline | Responsible | Consulted | Reviewer | Accountable per policy | Provides platform |
| App authorization | Support | Responsible | Assessor | Risk owner on deviation | Does not decide business authZ |
| Key usage / policies | Platform + service owner | Implementer | Reviewer | Governance | Manages KMS infra per service |
| Cloud audit logs | Platform / SRE | Consume | Detection owner | Assurance | Emits service events per capability |
| Provider controls | Receives evidence | Evaluates dependencies | Assessor | Vendor / compliance owner | Control operator |
| Exception approval | Recommend / operate | Remediation owner | Risk assessor | Authorized risk owner | Does not self-approve customer risk |
| Retest / finding closure | Runtime evidence | Fix + tests | Independent review | Record oversight | Provides in-scope evidence |

**RACI must be granular per requirement**, not merely stating generally that "the cloud team is responsible."

## 4. Assurance Claims and the Evidence Chain

### 4.1. Claim – Argument – Evidence

One way to structure an assessment is:

- **Claim:** what is asserted, with scope and timestamp.
- **Argument:** why the controls and verification methods suffice to support the claim.
- **Evidence:** artifacts/observations with provenance, timestamp, identity, and trust.
- **Limitations:** unproven parts, assumptions, data gaps, and residual risk.
- **Decision:** PASS/FAIL/INCONCLUSIVE per approved acceptance criteria.

Example:

> "Production object storage buckets containing customer reports, in accounts and regions X at time T, do not allow principals outside approved policies to read objects; public access changes are detected within the specified timeframe."

Supporting the claim may require:
- Asset inventory and data classification.
- Effective resource/account/org access policies.
- IAM role/identity inventory and actual principal paths.
- Negative tests with **test objects/principals** in authorized environments.
- Configuration/drift detection coverage.
- Log source-health and alert-test evidence.
- Exclusions, inherited controls, and reviewer sign-off.

**Claim scope must match evidence scope.** Checking one test bucket in account A is insufficient to state all production buckets in accounts B/C pass.

### 4.2. Linking Risk → Control → Test

~~~text
RISK CLOUD-R01:
  Sensitive report object may be accessed without authorization
  -> OBJECTIVE: Confidentiality and tenant isolation
  -> REQUIREMENT: Object access only through approved identities/routes
  -> CONTROLS: Private policy, role scoping, encryption, signed-URL policy
  -> TESTS: Effective-policy check, negative access test, API authZ test
  -> EVIDENCE: Bucket/account/resource identity + policy revision
               + test object/principal + runtime test + log IDs
  -> FINDING: Unexpected external read / access path if observed
  -> REMEDIATION: Tighten policy, remove bypass, rotate affected access
  -> RETEST: Repeat same deny scenario on deployed state
  -> MONITOR: Public policy changes, role changes, new buckets
  -> ASSURANCE: Scoped PASS / FAIL / INCONCLUSIVE
~~~

### 4.3. Three Evidence Levels That Must Not Be Conflated

| Level | Question | Example |
|---|---|---|
| **Design effectiveness** | Is the control designed for the right risk/requirement? | Architecture, threat model, policy definition |
| **Implementation effectiveness** | Is the control deployed on the right assets? | Effective policy, enabled logs, key settings |
| **Operating effectiveness** | Is the control still running and genuinely producing required behavior? | Deny tests, alert exercises, restore tests, evidence history |

An IaC template containing `block_public_access=true` is only **design/implementation intent**, insufficient to prove the production resource was updated or has no alternate access path.

## 5. Cloud Architecture and Trust Boundaries

### 5.1. Reference Architecture

~~~mermaid
flowchart LR
    USER["Customer / partner"] --> EDGE["CDN / WAF / API gateway"]
    EDGE --> API["report-api / Spring Boot"]
    API --> DB["Managed database"]
    API --> OBJ["Object storage"]
    API --> Q["Message queue"]
    Q --> WORKER["Export worker"]
    WORKER --> OBJ
    IDP["Identity provider / Federation"] --> API
    STS["Cloud identity / STS"] --> API
    STS --> WORKER
    KMS["KMS / keys"] --> DB
    KMS --> OBJ
    CI["Git / CI / Artifact registry"] --> CD["Deploy automation"]
    CD --> API
    CD --> WORKER
    ORG["Cloud organization / accounts / policies"] -. "control plane" .-> API
    ORG -. "control plane" .-> OBJ
    LOG["Central audit / detection"] -. "events" .-> ORG
    LOG -. "events" .-> API
    LOG -. "events" .-> WORKER
~~~

Trust boundaries can include:
1. Internet/partner → edge.
2. Gateway → application/data plane.
3. User identity → application authorization.
4. Workload identity → cloud API/STS.
5. App/worker → database, queue, and object storage.
6. CI/CD → cloud deployment/control plane.
7. Root/org admin → accounts/projects/subscriptions.
8. Service/data plane → central audit/monitoring.
9. Customer configuration → provider-operated platform.
10. Region/account → another region/account via peering, replication, and shared resources.

### 5.2. Cloud Control Plane and Data Plane

**Control plane:** APIs and identities creating/deleting/modifying resources, IAM policies, networking, encryption, logging, role bindings, deployments. A compromise here can alter the entire posture.

**Data plane:** where requests actually execute, data is read/written, workloads run, and queues/storage operate.

An IAM policy or WAF rule looking "correct" on the control plane **is not enough** to prove all data-plane paths are protected; conversely, an API endpoint denial does not prove policies cannot be altered via a privileged control-plane identity.

### 5.3. Cloud-Native Threats to Include in Assurance

| Risk scenario | Trust boundary | Assurance question |
|---|---|---|
| Public object exposure | External principal → storage | Are effective policies and signed URLs properly scoped? |
| Excessive workload permissions | Pod/function/VM → cloud API | Are least privilege, temporary credentials, and conditions applied? |
| Misconfigured federation | CI/OIDC principal → STS/role | Do trust conditions bind issuer/audience/subject? |
| Account takeover | Human identity → control plane | Are MFA, conditional access, and break-glass tests in place? |
| Data exfiltration path | App/worker → egress/storage | Do egress controls and monitoring cover paths? |
| Unpatched image | Registry/CI → runtime | Does the signed/approved digest match the deployed workload? |
| Logging disabled | Admin/control plane → audit pipeline | Are detection/alerts on config changes effective? |
| KMS misuse | Workload → key decrypt | Are key policies, usage logs, and rotation/revocation appropriate? |
| Backup tampering | Production identity → backup vault | Is immutable/separated recovery access effective? |
| Cross-account trust | Account A principal → resource B | Do resource/identity conditions constrain access? |
| Secret exposure | CI/config/app → logs/repository | Are secrets prevented, scanned, and rotated? |
| Region outage | Cross-region dependencies | Are recovery procedures tested against RTO/RPO? |
| Metadata service misuse | Untrusted input → workload identity | Are SSRF boundaries/metadata protections and IAM scope enforced? |
| Tenant isolation error | User A → report B | Are business authorization tests run on synthetic data? |

Threat models must examine **the service's context**: sensitive data, actors, exposure, privileges, and business impact. Not all risks are caught by a CSPM rule.

## 6. Cloud Inventory: Getting the Denominator Right

### 6.1. Resource Universe

Cloud resources can be created/deleted within minutes:
- Accounts, management groups, organizations, folders, projects.
- Regions, availability zones, VPC/VNet, subnets, gateways.
- VMs, autoscaling groups, container clusters, nodes, pods, images.
- Functions, API gateways, load balancers, DNS records.
- Buckets, object versions, databases, caches, queues, and event buses.
- IAM users, roles, groups, policies, service accounts, workload identities.
- KMS keys, secrets, certificates.
- CI/CD roles, registries, deployment pipelines.
- Backups, snapshots, logs, monitoring sinks, and recovery environments.
- SaaS tenants/connected apps outside the main cloud account.

If population is defined as "assets scanned by CSPM," unmanaged accounts and disconnected regions drop out of the denominator—metrics can turn **falsely green**.

### 6.2. Inventory Sources to Reconcile

| Source | Strong information | Limitations |
|---|---|---|
| Organization / account APIs | Accounts, regions, hierarchy, ownership | Does not automatically see all app-level assets |
| Cloud resource inventory | Current resource IDs, tags, states | Has latency and service blind spots |
| Cloud billing / cost inventory | Shadow assets, subscription usage | Lacks security metadata |
| IaC state / Git | Intended resources and policies | Drift or manually created resources |
| Kubernetes API | Deployed workloads/pods/service accounts | Does not cover unregistered clusters |
| Registry / SBOM | Images/packages/artifacts | Registry images may not be deployed |
| IdP / IAM audit | Principals, access/role changes | Insufficient for effective permissions without trust/paths |
| Network discovery / flow logs | Exposed services/traffic | Has sampling/retention gaps |
| CMDB / service catalog | Owner, business criticality, data class | Typically lags behind actual cloud |
| Provider reports | Provider-controlled scope | Does not replace customer tenant inventory |

### 6.3. Stable Resource Identity

Bind:
`(provider, organization/account/project/subscription, region, resource type, resource ID, deployment/generation)`.

Do not rely solely on hostname, IP, tag, or image tag as a unique key:
- IPs are reused; hostnames can change.
- Resource names can be recreated with a new ID.
- Container image tags can point to different digests.
- One image digest can run across multiple clusters.
- Serverless has distinct function versions/aliases, concurrency, and execution roles.
- Kubernetes pod UIDs and controller templates carry distinct meaning.

### 6.4. Discovery Gaps and Ephemeral Workloads

- Resource appears without an owner → **unowned asset finding**.
- Resource vanishes before scan → need event/inventory history to know it existed during the window.
- New account not yet onboarded to logging → **assurance coverage gap**, not "0 findings."
- Region disabled in dashboard yet hosting workloads → scope mismatch.
- Terminated resource evidence may leave the current snapshot, yet **historical incidents/evidence must still be retained**.
- Serverless function uses an alias pointing to a different version → check actual invocation mapping, not just source repository.

### 6.5. Data Classification Is Part of Asset Identity

You cannot prioritize cloud controls by resource type alone. A storage bucket holding public images and a bucket holding health records carry different risks. You need:
- Owner, data class, environment, exposure.
- Business function and downstream consumers.
- Corresponding security objectives.
- Applicable policies and regulatory/contractual obligations.
- Retention, backup, replication, and data residency.
- Tenants and data access pathways.

**Unknown owner/classification** must be flagged for triage, never defaulted to low risk.

## 7. Governance: Cloud Landing Zones and Security Baselines

### 7.1. Organizing Cloud Hierarchy

A landing zone typically aims for:
- Account/project/subscription separation by environment, workload, and ownership.
- Central identity/federation and privileged-access procedures.
- Organization-level guardrails/policy constraints where services support them.
- Network architecture and approved connectivity.
- Centralized audit logs/monitoring, encryption, and retention.
- Baseline resource tags, ownership, and data classification.
- Secure account vending/onboarding, IaC/policy checks.
- Resource lifecycle, budgets, exceptions, and decommissioning.
- Incident and recovery capabilities.

Yet **an "approved landing zone" does not automatically assure new workloads** if automation fails to apply policies or users hold bypass permissions.

### 7.2. Guardrails vs. Detective Controls

| Control | Type | Required assurance |
|---|---|---|
| Deny public storage policy via organization rules | Preventive | Effective scope, exception paths, negative create tests |
| Required encryption policy | Preventive / configuration | Deployment/effective key settings and restore semantics |
| CSPM rule detecting public resources | Detective | All accounts/regions covered, freshness, and alert delivery |
| IaC PR policy gate | Preventive pre-deploy | Does it prevent bypass/direct cloud API calls? |
| Central audit logging | Detective / evidence | Events delivered, durable, protected, source-health |
| Auto-remediation | Corrective | Permissions, safety, rollback, conflict with business |
| Privileged role review | Governance / preventive | Effective entitlements and approval history |
| Break-glass account | Resilience / control | Access limited, monitored, tested, and recovered |
| Backup isolation | Recovery | Restore drills, permissions, integrity, recovery time |

Use **defense in depth**: preventive policies + detective posture + runtime behavior tests + incident response. One control reduces part of the risk yet does not replace other controls.

### 7.3. Limitations of "Secure by Default"

Cloud vendors may provide default configurations by version/account, yet:
- Defaults may vary by resource creation date and service generation.
- Config migrations may preserve legacy settings.
- API/IaC overrides can still change states.
- New controls do not automatically protect old resources.
- Service edge cases, delegated admins, or service-linked roles carry unique semantics.

Therefore inspect **effective configuration of resources and policy hierarchies**, rather than inferring solely from default docs.

## 8. IAM and Cloud Identity Assurance

### 8.1. Human Identities

A key control objective: **only authorized humans can perform corresponding cloud operations**, at the right time and context.

Verification must inspect:
- Central IdP, federation/SSO, provisioning/deprovisioning.
- Strong authentication/MFA for privileged and high-risk actions per policy.
- Human roles/groups and actually assigned permission sets.
- Least privilege, separation of duties, just-in-time access where appropriate.
- Administrator/root/break-glass identities, recovery, and usage alerts.
- Long-lived API keys, dormant users, and unowned roles.
- Conditional access, session duration, and step-up policies.
- External guests, contractors, support roles, and expiration.
- Access reviews, ownership, and audit evidence.

**"MFA enabled" is an attribute, insufficient to prove admin rights are used only when appropriate.** Inspect permission assignments, bypass routes, break-glass lifecycles, and actual events.

### 8.2. Workload Identities

Applications typically use cloud IAM to access queues, storage, KMS, databases, or service APIs. Objectives:
- Never hardcode long-lived cloud keys in images, Git, CI, or container environments.
- Prefer workload identities, short-lived credentials, and federation where supported.
- Bind trust to **issuer, audience, subject/namespace/service account/workflow** per environment.
- Distinguish workload **authentication** from **authorization** to resources and data scopes.
- IAM role/session credentials hold least-privilege permissions, scoped by resource/conditions.
- Retain trust policies and effective permissions; test deny with out-of-scope identities.
- Rotation, revocation, incident response, and auditing identity issuance/use.

### 8.3. Example of Federation via CI

A CI pipeline receives an OIDC assertion to request temporary credentials. Risk arises if trust checks only the issuer without restricting:
- Approved repository/workflow/ref/environment.
- Audience and token type.
- Credential scope, expiry, and role permissions.
- Artifact registry/environment where the pipeline may deploy.
- Security reviews for reusable workflows and third-party actions.

**Assurance assessment:** IaC trust policy code is design evidence, effective provider IAM policy is implementation evidence, testing an untrusted PR identity returning **DENY** and logs/audits are operating evidence.

Never conclude "no static secrets" means federation is completely secure: faulty trust conditions can allow untrusted workloads to obtain broad tokens.

### 8.4. Resource-Based vs. Identity-Based Policies

Effective permissions can depend on **multiple layers**:
- Identity policies and group/role assignments.
- Resource-based access policies.
- Organization-level permission boundaries, constraints/deny rules.
- Session policies, conditions, service resource scopes.
- Trust relationships between accounts/projects.
- Network controls (if any) and application-level authorization.

Therefore never judge permissions from a single JSON policy. Use effective-permission analysis, explicit deny tests with test principals, and review **all reachable paths** per platform semantics.

### 8.5. IAM Evidence Checklist

| Claim | Required evidence | Sample negative test |
|---|---|---|
| No unowned privileged accounts | IAM inventory, owner records, access reviews | Unowned account never auto-PASSES |
| CI PR cannot deploy to prod | Trust policy, workflow identity, deploy role | Untrusted PR principal is denied |
| Worker only reads report objects | Workload role, bucket policy, key scope | Write outside prefix is denied |
| Temporary credentials have expiry | Issuer/session settings, logs | Expired credentials fail to work |
| Break-glass is controlled | Account/role config, alerts, drills | Unauthorized use is detected |
| Human access revoked on departure | IdP lifecycle, cloud session policy | Revoked user retains no effective access |

## 9. Network and Cloud Exposure Assurance

### 9.1. Network Boundaries

Cloud network posture is more than one firewall rule:
- Public/private addresses and routes.
- VPC/VNet/subnets, gateways, NAT, peering/transit.
- Security groups/firewall policies, NACLs, and host firewalls (platform-dependent).
- Public-facing load balancers/API gateways, CDN/WAF.
- Private service endpoints and managed service network access.
- Kubernetes ingress/network policies and service mesh.
- Workload outbound egress, DNS, and proxies.
- Hybrid VPN/direct connectivity and corporate networks.
- Cross-region/account network paths.

An instance without a public IP **can still be reachable from the Internet** via a public gateway/proxy. Conversely, a private cloud security group cannot mask an application authorization defect.

### 9.2. Assessing Effective Ingress and Egress

| Claim | Test / evidence | Easily overlooked |
|---|---|---|
| Admin ports not public | Cloud network configs + safe connectivity deny test | LB, jump hosts, public proxies, rule inheritance |
| Database allows only app workloads | Effective source/destination policy | Shared networks/sidecars/route bypasses |
| Export worker calls no arbitrary external APIs | Egress policy + mock-destination deny test | NAT, DNS, service mesh bypasses |
| Private endpoint is actually used | DNS/route/runtime connection evidence | SDK still hitting public endpoint |
| WAF rules protect exposed API | Gateway config + behavior tests | Direct-to-origin, internal/async paths |
| K8s tenants/workloads isolated | Network policies + namespace/service account tests | Node/host network bypasses, CNI semantics |

**Proof boundary:** use controlled connectivity tests against **owned and authorized** resources; never probe cloud metadata endpoints or third-party networks to prove egress policies.

### 9.3. Zero Trust in the Cloud

Zero Trust is a mindset verifying by **identity, device/workload, resource, request context, and policy**, not a single product. Assurance must prove:
- Requests to sensitive resources require the exact principal.
- Identity/permission is not trusted solely by source IP/subnet.
- Controls remain effective when workloads move across network zones.
- Segmentation pairs with server-side authorization.
- Cross-tenant/data access is enforced at the business layer.
- All permissions/delegations undergo review/revocation as needed.

A "restrictive" security group does not replace object-level authorization; business data can leak through an API permitted across the network.

### 9.4. Monitoring Exposure Drift

When adding a new ingress listener, DNS record, peering, public LB, security group rule, or route:
- Refresh the attack-surface inventory.
- Run policy-as-code and effective config verification.
- Identify the risk owner and target's data classification.
- Verify service/API authentication and authorization.
- Open a finding if controls fail.
- Feed triggers into continuous assurance rather than waiting for annual audits.

## 10. Data Protection, Encryption, and Key Assurance

### 10.1. Protecting Data Across Its Lifecycle

Requirement groups:
1. Classify data and identify data owners.
2. Restrict ingestion and location/data residency per policy.
3. Authentication/authorization and least-privilege access.
4. Secure data **in transit** and **at rest** where applicable.
5. Encryption keys, rotation/usage/revocation.
6. Backups, replication, snapshots, and secure deletion.
7. Retention/lifecycle and access logging.
8. Privacy/PII redaction in metrics, traces, and audit logs.
9. Data export/download/signed URL policies.
10. Incident detection and response for unauthorized access.

### 10.2. Encryption at Rest Alone Is Insufficient to Declare Data Secure

Encryption at rest mitigates specific risks, yet if an application role holds decrypt permissions and sends data out through a public API, encryption does not prevent business-level leaks.

Assurance must distinguish:
- Service-managed encryption vs. customer-managed key options.
- Key policies and principals allowed to use/decrypt/rotate/disable.
- KMS grant/session behavior and audit logs.
- Key lifecycles, recovery, and outage consequences.
- Key region/replication and cross-account access.
- Whether data classification requires key separation.
- Do backups/snapshots/replicas and logs share equivalent protection objectives?
- Effective encryption state of the live resource, not just an IaC flag.

### 10.3. Key-Management Evidence

| Claim | Evidence | In-scope negative / failure test |
|---|---|---|
| Sensitive data encrypted with approved key | Resource encryption config + key identity | Unapproved key/config denied by policy |
| Only approved workloads decrypt | Effective key policy, role bindings, grants | Untrusted test principal denied |
| Key usage is audited | KMS logs, event delivery health | Synthetic key use generates event |
| Rotation meets policy | Rotation config + key history | Evidence freshness and dependency compatibility |
| Safe recovery if key disabled | Tested recovery procedure | Lab restore when key unavailable |
| Secrets absent from artifacts/logs | Secret scans, CI log reviews | Synthetic canary not exposed |

**Never disable production keys or delete data to generate evidence.** Use isolated test keys/resources and tabletop/integration exercises.

### 10.4. Data Access Differs from Resource Access

IAM allowing a service to read a bucket does not guarantee the service reads only the right tenant's objects. You need:
- Server-side resource ownership and field-level authorization.
- Resource prefixes or tenant-specific access controls if appropriate.
- Signed URL scope, expiration, HTTP method, and revocation semantics.
- Copy/replication destinations and external principals.
- Secret/PII leakage checks across logs, dead-letter queues, and object metadata.
- CORS/CDN/cache behavior for sensitive content.
- Negative authorization tests using synthetic tenants A/B.

## 11. Workload, Container, Kubernetes, and Serverless Assurance

### 11.1. Compute and Runtime Controls

| Workload | Controls to assess | Actual evidence |
|---|---|---|
| VM | OS patches, access, disk encryption, endpoint agent, egress, backups | Running kernel/packages, IAM, monitoring |
| Container image | Provenance, dependencies, secrets, fixed versions | Immutable digest, SBOM/SCA, signing/attestation |
| Kubernetes cluster | RBAC, admission, secrets, API exposure, network policies, nodes | Effective objects, authZ deny tests, node status |
| Serverless function | Execution role, event sources, versions/layers, concurrency | Actual alias/version, IAM, invocations, configs |
| Managed container service | Image identity, deployment identity, task role, traffic | Task/pod current digest and policies |
| Managed database | Access, engine/version, encryption, backups, connectivity | Effective engine/roles, restore and policy tests |
| SaaS | Tenant identities, sharing, auditing, vendor controls | Settings, IdP, vendor reports/assurance limitations |

### 11.2. Container / Image Provenance

A registry holding a patched/signed image does not prove production runs that exact image. You must link:
- Source commit and reviewed change.
- Build environment, provenance, dependency graph/SBOM.
- Image digest and approved policy.
- Deployment manifest/desired state.
- Runtime pods/tasks/functions running the exact digest/version.
- Old replicas/CronJobs/regions/rollback paths.
- Admission policies and enforcement evidence.

**Mutable tags ≠ immutable digests.** If a gate scans image A while runtime deploys image B, A's evidence does not prove B is patched.

### 11.3. Kubernetes Security

Assurance domains include:
- Control-plane access and RBAC.
- Service accounts/workload identities.
- Pod security restrictions: privileged, hostPath, hostNetwork, capabilities, runtime user.
- Secrets management and encryption.
- Cluster/node patching, supported versions.
- Network policies, ingress, API server exposure.
- Admission/policy rules and bypass routes.
- Supply-chain controls for images/deployments.
- Multi-tenant namespace isolation and external secrets.
- Audit logs, workload monitoring, and incident response.

Do not treat `namespace` as a sufficient security boundary in every model. Policies also depend on IAM, workload runtime, cluster roles, network CNI, nodes, and service identities.

### 11.4. Serverless

A function's source may be updated while the production alias still points to an old version. Also inspect:
- Event triggers, allowed invoke principals, function URLs.
- Execution roles and accessible data sources.
- Environment variables/secrets.
- Runtime/layer/extension versions and patch responsibilities.
- Network egress, timeouts, concurrency, and abuse limits.
- Logs, DLQs, and event payload PII.
- Version/alias routing, deployment rollbacks, and actual execution identity.

Assurance must **bind the currently deployed/executed version** to control evidence.

### 11.5. Shared Platform vs. Customer Controls

A managed Kubernetes provider operating the control plane does not exempt customers from:
- Workload RBAC and image provenance.
- Customer-managed node pools, if applicable.
- App authentication/authorization.
- Database/queue IAM.
- Runtime network policies and egress.
- Data confidentiality and retention.

Simply "using a managed service" is not evidence-backed risk treatment.

## 12. Logging, Detection, Forensics, and Incident Response

### 12.1. Critical Log Sources

- Organization/account/control-plane events.
- IAM login/role-assume/policy-change events.
- Network connection/flow/WAF/load-balancer events.
- Object-storage/data access events if enabled/supported by the service.
- KMS key usage/admin events.
- Application/worker audit logs for business actions.
- Kubernetes cluster/workload logs.
- Container/process runtime alerts.
- CI/CD deployment, artifact signing, and approval events.
- Security scanner/CSPM findings and exceptions.
- Backup/restore, configuration, and data deletion events.

Not all cloud services emit sufficient events by default, and **cost, latency, coverage, and service limitations** may apply. Enabling logging is an implementation step; assurance must verify **events reach the right sink, are complete, secure, and actively used**.

### 12.2. Audit Pipeline Trust Boundary

~~~mermaid
flowchart LR
    CP["Cloud control plane events"] --> PIPE["Collector / event routing"]
    APP["Application & worker logs"] --> PIPE
    KMS["Key usage events"] --> PIPE
    PIPE --> STORE["Protected centralized log store"]
    STORE --> DET["Detection / SIEM / analytics"]
    DET --> IR["Incident triage / response"]
    HEALTH["Source health and synthetic events"] -. "Verify pipeline" .-> PIPE
    IR --> CASE["Case, evidence, follow-up actions"]
~~~

Cloud audit assurance must verify:
- Log sources enabled across **all expected accounts/regions/services**.
- Delivery delay, failures, source health, and last event time.
- Identity/region/timestamp correlation.
- Integrity and permissions to modify/delete logs.
- Retention compliant with policy; sensitive data not exposed.
- Alerts routed with right priority, owner, notification, and runbook.
- Authorized synthetic events can **reach analysts/alerts**.
- Monitoring when a user/role **disables logging**.

**Zero alerts** does not prove "zero attacks" if collectors are turned off.

### 12.3. Incident Response and Cloud Forensics

A cloud compromise runbook should define:
- Who has authority to revoke sessions/roles/keys, isolate workloads, disable public access.
- Which assets are snapshotted/log-preserved within legal/privacy bounds.
- How to record chain-of-custody, timestamps, affected accounts/regions.
- How to prevent attackers from using control-plane access to erase evidence.
- How to rotate workload credentials and check downstream dependencies.
- How to restore safely from clean images/configs.
- How to coordinate provider support, third parties, and business owners.
- How to retest controls before restoring service.

Never run destructive containment on production while learning; use tabletops, lab drills, and approvals per incident policy.

## 13. Backup, Resilience, and Recovery Assurance

### 13.1. Backup Configured ≠ Recoverable

A dashboard reporting `backup job SUCCESS` does not prove:
- Data/application state can be restored at the right version.
- Backups cannot be deleted/altered by the same compromised role.
- Encryption keys needed for recovery remain available.
- DB snapshots are consistent with queue/object storage state.
- Regional outages will not wipe out all copies.
- RTO/RPO meets business requirements.
- Recovery accounts/permissions/networks are available when primary is unavailable.
- Restore procedures are practiced and applications start cleanly.

### 13.2. Recovery Evidence

| Objective | Design evidence | Operating evidence |
|---|---|---|
| Data recovery point | Backup/replication policy | Restore test and measured data loss |
| Recovery time | DR plan and dependencies | Timed failover/restore exercise |
| Backup integrity | Immutable/isolated storage design | Access-deny tests, restore checksums |
| Recovery identity | Break-glass/DR role design | Access drill with proper controls |
| Cross-region availability | Architecture dependency map | Controlled failover/tabletop test |
| Key availability | KMS/secret recovery plan | Lab restore across key states |
| Incident containment | Isolation/recovery runbook | Incident exercise audit |

**Set RTO/RPO per approved business risk**, never treating provider advertised timings as achieved commitments without testing.

### 13.3. Two Copies Are Not Always Two Failure Domains

Two snapshots in the same account and permission domain can both be deleted by one compromised admin. Assurance must examine **independent access boundaries, recovery credentials, retention/immutability controls, and replication/dependency graphs**.

## 14. IaC, CI/CD, and Policy-as-Code

### 14.1. "Shift Left," Yet Do Not Stop at Pre-Deploy

Infrastructure as Code (IaC) helps check configurations pre-merge:
- Pull request reviews and branch/environment protections.
- Static IaC checks and policy-as-code rules.
- Sensitive variable/secret checks.
- Resource naming, owner/tagging, and data classification.
- IAM/network/storage constraints.
- Supply-chain provenance, module/provider pinning, and approvals.
- Plan/diff reviews, drift detection, and change authorization.
- CI identity least privilege, short-lived credentials, and release provenance.

Yet **PASS in CI** does not automatically prove effective cloud state:
- Users may create resources via console/APIs outside the pipeline.
- An update fails/rolls back while the pipeline summary stays green.
- Provider defaults/permissions may differ from expectations.
- Manual hotfixes create drift.
- Runtime workloads run older builds/images.
- New accounts/regions are not onboarded to scanners/logging.

Combine **pre-deploy guardrails + post-deploy actual-state verification + continuous monitoring**.

### 14.2. Policy-as-Code Matters When Applied to the Right Scope

A simple rule detecting a bucket without public-access block **is insufficient** to prove all data paths are secure. It checks one narrow condition.

The **illustrative Rego** example below uses `rego.v1` syntax. It assumes inputs were normalized by a collector; it is not a complete verification suite for AWS/Azure/GCP and does not conclude a bucket is private from a single flag.

~~~rego
package assurance.storage

import rego.v1

deny contains msg if {
    input.resource.type == "object_storage_bucket"
    input.resource.classification == "confidential"
    not input.resource.public_access_guardrail_enabled

    msg := sprintf(
        "Confidential bucket %s lacks approved public-access guardrail",
        [input.resource.canonical_id],
    )
}

deny contains msg if {
    input.resource.type == "object_storage_bucket"
    input.resource.classification == "confidential"
    not input.resource.owner_known

    msg := sprintf(
        "Confidential bucket %s has no accountable owner",
        [input.resource.canonical_id],
    )
}
~~~

Sample normalized input:

~~~json
{
  "resource": {
    "canonical_id": "cloud:account-01:region-a:bucket-report-test",
    "type": "object_storage_bucket",
    "classification": "confidential",
    "owner_known": true,
    "public_access_guardrail_enabled": true
  }
}
~~~

With this input, the two rules produce no `deny`, yet **that is not a full security PASS**. You must:
- Validate input sources and resource identities.
- Inspect effective bucket/access policies, identity paths, signed URLs, and application authZ.
- Check account/org-level guardrails and platform semantics.
- Verify monitoring/drift and actual data.
- Combine negative tests with test principals/objects.
- Add policies for encryption, key scopes, logging, egress, and retention.
- Test in labs/CI and verify tool/rule versions before production enforcement.

### 14.3. Policy Enforcement and Exceptions

A pipeline can:
1. Lint/validate IaC.
2. Run policy rules against the approved baseline.
3. Classify policy violations by risk/owner.
4. Check exception authority, scope, expiry, and compensating controls.
5. Block or escalate per release policy.
6. Deploy with constrained workload identities.
7. Verify actual resources post-deploy.
8. Record evidence and alert on drift.

**Exceptions do not automatically make a control compliant/fixed.** Report technical deviations, risk decisions, and remediation milestones separately. Never apply wildcard suppressions across an entire account/region.

## 15. Continuous Control Monitoring

### 15.1. Snapshot Assessments Are Necessary Yet Insufficient

Cloud changes stem from:
- Autoscaling, ephemeral workloads, scheduled jobs.
- New accounts/projects/subscriptions.
- IAM roles/policies and CI trust changes.
- Public endpoint/storage policy updates.
- New regions, peering, gateways/WAF.
- Key rotation/disabling, secrets updates.
- Images, dependencies, runtime versions, and service upgrades.
- Provider configuration/evidence changes.
- Backup/retention policies and restore conditions.
- Incidents/active exploitation intelligence.

Therefore **continuous assurance** needs event-driven reassessment alongside periodic reviews.

### 15.2. Signals and Triggers

| Trigger | Controls to reassess | Expected response |
|---|---|---|
| New cloud account / region | Inventory, logging, guardrails, ownership | Onboarding gate prior to production |
| Role policy / trust changed | IAM least privilege, federation conditions | Diff + effective permission tests |
| New public route / IP / bucket | Exposure, authN/authZ, WAF/data controls | Risk review, negative checks |
| Storage ACL / policy changed | Object confidentiality, data classification | Alert, policy enforcement/retest |
| Key / grant changed | KMS authorization, backup recovery | Key tests and audit review |
| New image / function version | SCA, provenance, runtime permissions | Digest-bound verification |
| Worker / queue topology changed | Data-flow/tenant isolation | Threat model and authZ tests |
| Logging disabled / source delay | Evidence/control monitoring | Inconclusive/alert/escalation |
| Backup / retention changed | Recovery claim, immutability | Restore/validation plan |
| Provider advisory / incident | Inherited controls and exposure | Risk assessment, vendor coordination |
| Exception expired / revoked | Technical deviation still present | Enforcement/escalation |
| New exploitation intelligence | Prioritization and containment | Review emergency treatment |

### 15.3. Data Pipeline to Prevent False Greens

~~~mermaid
flowchart TD
    INV["Accounts/projects/resource inventory"] --> EVAL["Control applicability and effective-state engine"]
    POL["Approved security requirements / policies"] --> EVAL
    OBS["Runtime config, logs, tests, provider evidence"] --> EVAL
    EVAL --> Q{"Evidence fresh, trusted and scope-complete?"}
    Q -- "No" --> INC["INCONCLUSIVE / inventory or source gap"]
    Q -- "Yes" --> R{"Requirement meets acceptance?"}
    R -- "Yes" --> PASS["Scoped VERIFIED_PASS"]
    R -- "No" --> FAIL["FAIL + risk finding"]
    FAIL --> FIX["Owner, remediation, controlled exception"]
    FIX --> RETEST["Retest actual deployed state"]
    RETEST --> EVAL
    PASS --> WATCH["Drift / change / incident triggers"]
    INC --> WATCH
    WATCH --> INV
~~~

### 15.4. "Continuous" Does Not Mean Absolute Real-Time

Controls differ in:
- Provider query capabilities and event latencies.
- Criticality and acceptable detection delays.
- Costs/quotas/API throttling.
- Batch vs. event-based evidence.
- Provider-managed evidence availability.
- Number of accounts/regions and required coverage.

Choose monitoring cadence **by risk** and measure actual latency; never claim zero-latency if the system cannot deliver it.

## 16. Cloud Posture Tools and Assurance Scope

### 16.1. CSPM / CNAPP Supply Data, Not Every Conclusion

Platforms can assist with:
- Cloud asset discovery and configuration snapshots.
- IaC policy checks, misconfiguration detection, and security benchmarks.
- Identity/permission risk analysis.
- Workload/container vulnerability findings.
- Network exposure/path graphs.
- Compliance reporting, exceptions, and drift alerts.
- Risk prioritization combining assets, exposure, and attack paths.
- Incident/detection correlations.

Yet every tool has distinct **connector scopes, supported service APIs, update latencies, resource coverage, and rule semantics**. Verify the tool:
- Has it onboarded all accounts/projects/subscriptions?
- Does it hold required read permissions for resources and IAM policies?
- Does it scan all relevant regions/managed services?
- Does it handle ephemeral resources and terminated history?
- Which rule versions/benchmarks are applied?
- Are there blind spots in application/business authorization?
- Does it self-test when collectors/APIs fail?
- Does it preserve raw findings when exceptions/suppressions apply?
- Does it replay/reconcile actual state against scanner snapshots?
- Do alerts reach the right owners and actually get handled?

A dashboard displaying "0 critical" may result from **disabled rules, missing account connectors, lost source permissions, or unexecuted scans**, rather than an environment meeting objectives.

### 16.2. Types of Assessment

| Approach | Value | Limitations |
|---|---|---|
| CSPM posture rules | Detects config drift from baseline | Does not measure business behavior |
| CIEM / effective permissions | Shows which resources cloud rights can reach | Does not fully understand application authorization |
| Container / image scanning | Known vulnerable packages and provenance signals | Does not prove actual deployed/running state |
| IaC scanning | Pre-deploy deviations | Does not prove production has not drifted |
| K8s admission / policy | Blocks deployments violating boundary rules | Bypass routes and running objects still need checks |
| Cloud threat detection | Suspicious events | Absence of alerts does not mean absence of abuse |
| Manual architecture review | Control design fits threat model | Does not replace runtime tests |
| Penetration / security tests | Verifies attack-path behavior | Valid only for approved scenarios |
| Provider assurance | Evidence for provider-operated controls | Does not cover customer-controlled settings |

### 16.3. Do Not Equate Finding Severity with Business Risk

A public bucket holding static marketing assets carries different impact than a public bucket holding customer reports. Conversely, a non-public wildcard service role poses severe risk if CI trust is compromised.

During triage:
1. Confirm asset/resource identity and data/business criticality.
2. Determine actual exposure/reachability and attacker prerequisites.
3. Verify control effectiveness, not merely a boolean.
4. Assess likelihood, potential impact, uncertainty, and regulatory obligations.
5. Set remediation priority/owner per policy.
6. Link findings, exceptions, and retest evidence in the source of truth.

### 16.4. Rule Coverage and Customization

A vendor baseline rule may:
- Not apply to a new service.
- Use different option/version semantics on a cloud provider.
- Be disabled or filtered in the dashboard.
- Generate false positives due to backports/equivalent controls.
- Generate false negatives due to unobserved application paths.
- Be unaware of enterprise-specific obligations.

Therefore the **policy catalog** must be organization-controlled: each rule has an owner, version, security objective, applicable asset classes, acceptance criteria, and test plan; rule changes require review and migration to keep historical comparisons accurate.

## 17. Mapping to Standards and Governance Frameworks

Cloud assurance can draw structure from:
- **NIST Cybersecurity Framework (CSF)**: govern, identify, protect, detect, respond, and recover at outcome/risk-governance levels.
- **ISO/IEC 27001** and related standards/regulations where in scope: managing information security control systems, controls, and evidence.
- **Cloud Security Alliance Cloud Controls Matrix (CSA CCM)**: cloud-specific control categories reference.
- **CIS Benchmarks**: hardening configurations per platform/service/version.
- **SOC 2 reports**: evidence on controls within audited scope/type/period, useful for provider/vendor assurance.
- **Industry/regulatory requirements** such as PCI DSS, data protection/privacy obligations, contracts, and residency when genuinely applicable.

These frameworks **differ in purpose, terminology, and scope**. Never self-assign a control ID or claim "standard compliance" without a reviewed mapping against the applicable version.

### 17.1. Conceptual Mapping

| Cloud risk / control | Security objective | Control evidence | Governance outcome |
|---|---|---|---|
| Public storage exposure | Data confidentiality | Effective access policies + deny tests | Risk/finding & cloud control mapping |
| Excessive privileged access | Least privilege | IAM entitlement graph + reviews + deny tests | Access governance |
| Missing audit trails | Accountability / detection | Log source health + synthetic events | Operating effectiveness |
| Untrusted CI deployment | Software integrity | Build provenance + federation trust + runtime digest | Supply-chain assurance |
| Unsupported image / OS | Vulnerability management | Baselines, patch inventory, runtime verification | Remediation/backlog/exceptions |
| Overly broad KMS permissions | Key / data protection | Key policies and usage audits | Cryptographic control assurance |
| Unverified recovery | Availability / resilience | Restore drills and measured outcomes | Business continuity/recovery |
| Weak vendor evidence | Shared responsibility | Scope/period/vendor report/CUEC review | Third-party risk management |

### 17.2. Evidence Reuse Must Be Conditional

An audit report or control test can serve multiple requirements if:
- Asset, service, environment, and control identity share exact scope.
- Observation period aligns.
- Acceptance criteria are compatible.
- Evidence has provenance/integrity.
- Assumptions and exclusions are disclosed.
- No change trigger invalidated the older result.

Never create "evidence reuse" by copying one screenshot across services/regions without checking effective state.

## 18. Evidence Quality and Bounded Assurance Evaluation

### 18.1. What Makes an Evidence Record Trustworthy?

| Dimension | Question | Example gap |
|---|---|---|
| **Provenance** | Collected from which API/log/test, by which identity? | Screenshot lacking source |
| **Resource identity** | Exact account/region/resource/deploy/digest? | Confusing identically named resources |
| **Completeness** | Covers all in-scope assets/controls? | 3 accounts not yet onboarded |
| **Freshness** | Is the observation still current? | Last scan 40 days old |
| **Integrity** | Could report/config be altered without authorization? | Unverified manual CSV |
| **Authenticity** | Is source/assessor trustworthy with proper authorization? | Self-declared PASS |
| **Consistency** | Do sources contradict each other? | IaC denies, runtime is public |
| **Test relevance** | Does the test genuinely prove the requirement? | Logging enabled yet zero events |
| **Operating behavior** | Is the control effective in practice? | WAF detect-only, not blocking |
| **Coverage boundaries** | Are exclusions and untested paths recorded? | SaaS provider report omits tenant configs |
| **Reviewability** | Can another reviewer recheck/reconcile? | Missing timestamp/deployment ID |
| **Data minimization** | Does evidence leak secrets/PII? | Raw access tokens in reports |

### 18.2. Evidence Freshness

A snapshot is accurate at capture time yet becomes stale when:
- Resources are recreated or moved across accounts/regions.
- IAM trusts/policies change.
- Images/digests/function aliases change.
- Storage bucket policies/ACLs change.
- Key grants or encryption configs change.
- Logs are disabled or lose sources.
- Providers upgrade service generations.
- Exceptions expire.
- New threats/incidents alter risk assessments.

Freshness policies should specify:
- **Maximum observation age** by control criticality.
- **Immediate invalidation events** independent of TTL.
- Sensor/source health.
- Assessment clock/timezone and clock-skew tolerance.
- Handling missing/partial/historical data.
- Owners and remediation workflows for evidence gaps.

A report with a fresh timestamp pulled from an **old resource version** is still not current evidence.

### 18.3. Conclusion States

| Status | Condition | Counts as verified assurance PASS? |
|---|---|---|
| **VERIFIED_PASS** | Requirement met, effective evidence matches scope/freshness and suffices | Yes |
| **CONFIRMED_FAIL** | Requirement not met, backed by trustworthy evidence | No |
| **INCONCLUSIVE** | Insufficient evidence, source, applicability, or coverage | No |
| **NOT_RUN** | Not yet evaluated, including tool unavailable | No |
| **STALE_EVIDENCE** | Evidence expired or invalidated | No |
| **CONTROL_NOT_APPLICABLE_VERIFIED** | Requirement genuinely inapplicable with rationale | Controlled exclusion, reported separately |
| **EXCEPTION_ACTIVE** | Deviation holds valid risk approval | Never turns technical result into PASS |
| **MITIGATED_NOT_FIXED** | Risk reduced yet original requirement unmet | Not automatically PASS |
| **INHERITED_VERIFIED** | Provider-operated control inherited within matching scope/period | Supports that claim, not entire tenant |

### 18.4. Never Auto-"PASS" When Sources Are Missing

- Source connector loses permissions → **INCONCLUSIVE**, not "no findings."
- Cloud service does not support a rule → **NOT_RUN or evidence-backed NOT_APPLICABLE**, never default PASS.
- Provider report lacks scope/current period → **inherited-control evidence gap**.
- Service owner has not declared data classification → **unknown applicability/risk**, never auto-low.
- IaC control PASSES yet runtime drifts → report current effective state as FAIL/needs reconciliation.
- Active risk exception → separate decision, never turns original technical control into PASS.

## 19. Coverage Metrics and Denominator Integrity

### 19.1. Defining a Control Obligation

A cloud assurance obligation can be:

`(account/project, region, resource ID, requirement ID, policy version, assessment scope)`.

Examples:
- `storage:account-A:region-1:bucket-X` + `CONFIDENTIAL_NO_PUBLIC_ACCESS`.
- `iam:account-B:role-Y` + `NO_UNRESTRICTED_TRUST`.
- `logs:account-A:region-2:control-plane-log-source` + `EVENT_DELIVERY_ACTIVE`.

You may choose **resource-control pair** or **risk scenario-control-test** units depending on goals, yet state it explicitly. Never weight a resource with 20 rules equally against a resource with one critical control as if risk were identical.

### 19.2. Eligible Set and Numerator

For snapshot `t`:
- `U(t)` = candidate obligations from **complete cloud inventory + approved policy catalog**.
- `N(t)` = obligations verified not applicable, with rationale/evidence.
- `D(t) = U(t) \ N(t)` = eligible obligations, including requirements with unknown applicability needing triage.
- `P(t)` = obligations VERIFIED_PASS or inherited controls **proven within scope/criteria** in `D(t)`.

~~~text
Cloud control assurance coverage (%) =
  100 × |verified PASS obligations| / |eligible obligations|

Eligible = candidate in-scope obligations
           − verified-not-applicable obligations

CONFIRMED_FAIL, INCONCLUSIVE, NOT_RUN, STALE_EVIDENCE
and EXCEPTION_ACTIVE remain unresolved in denominator.
~~~

If `D=0` because scope genuinely has zero eligible obligations, report **N/A with explanation**. If inventory is incomplete and **population is unknown**, report **INCONCLUSIVE**; never turn it into 100%.

### 19.3. Numerical Example

Suppose an assessment has:
- 120 candidate resource–control pairs.
- 12 verified not applicable.
- 75 verified PASS.
- 10 confirmed FAIL.
- 7 with approved exceptions yet failing the technical control.
- 10 INCONCLUSIVE (missing/conflicting evidence).
- 6 NOT_RUN.

~~~text
Candidate:         120
Not applicable:     12
Eligible:          108 = 120 - 12

Verified PASS:      75
Confirmed FAIL:     10
Exception (not PASS): 7
Inconclusive:       10
Not run:             6

Coverage = 75 / 108 × 100 ≈ 69.44%
Valid evaluated outcomes = 75 + 10 = 85
Evidence-backed outcome coverage = 85 / 108 × 100 ≈ 78.70%
~~~

An approved exception may satisfy risk governance within scope, yet **must not be added to the technical assurance numerator**. If using a metric like `policy-compliant-or-excepted`, rename it, publish the formula, and never present it as verified controls.

### 19.4. Risk-Segmented Metrics

| Segment | Metrics to include | Must accompany |
|---|---|---|
| Critical production IAM | Verified restrictive trusts/permissions | Open excessive roles, active incidents |
| Public-facing applications | AuthN/authZ, TLS, WAF, and egress checks | Untested critical routes, exploitable findings |
| Confidential data storage | Encryption, private access, auditing | Public/external access counts |
| Central logging | Source delivery coverage and freshness | Missing accounts/regions, collector outages |
| KMS / secret management | Key policy tests/usage audits | Unowned keys, expiring credentials |
| Production workloads | Approved image/digest, runtime controls | Unscanned/old replicas, exceptions |
| Recovery | Restore tests vs. RTO/RPO | Untested recovery domains |
| SaaS / provider controls | Inherited control evidence coverage | Report scope/period/CUECs/customer settings |

**A 99% rate can hide one overly broad production admin role or one public bucket holding sensitive data.** Report absolute counts, critical risk gaps, and detection times alongside percentages.

### 19.5. Historical Comparison

Each time series must retain:
- Scope and cloud population snapshot.
- Requirement catalog/policy version.
- Tool/query/evidence semantics.
- Freshness and exclusion policies.
- Assessment cutoff.
- Criticality mapping/risk weights if used.
- Provider report/control inheritance sources.

If 10 previously uninventoried accounts are added, coverage may drop due to expanded visibility—**this is not necessarily worsening security posture**, but eliminating a blind spot. Never compare before/after percentages across different denominators without noting adjustments.

## 20. Java 17: Cloud Control Assurance Coverage Aggregator

### 20.1. Problem Statement

Suppose the cloud inventory and policy catalog produced **expected control obligations**. Collectors supply observations for each resource–requirement pair.

The aggregator must prevent three common errors:
1. A resource missing telemetry gets **dropped from the denominator**.
2. A test with PASS status yet **stale/out-of-scope evidence** still gets counted.
3. An approved exception or unverified "not applicable" gets **counted as technical PASS**.

The code below illustrates **aggregation invariants**, makes no cloud API calls, and does not validate raw evidence authenticity itself. `trustedEvidenceValidated` must come from a trustworthy provenance/authorization/integrity validation system, **not a client-self-reported flag**.

### 20.2. Model and Calculator

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class CloudAssuranceCalculator {

    public enum Applicability {
        APPLICABLE,
        NOT_APPLICABLE_VERIFIED,
        UNKNOWN
    }

    public enum ResultState {
        VERIFIED_PASS,
        CONFIRMED_FAIL,
        EXCEPTION_ACTIVE,
        INCONCLUSIVE,
        NOT_RUN
    }

    public record Obligation(
            String canonicalResourceId,
            String requirementId) {}

    public record Observation(
            String canonicalResourceId,
            String requirementId,
            Applicability applicability,
            ResultState state,
            Instant observedAt,
            String evidenceRef,
            boolean sourceHealthy,
            boolean trustedEvidenceValidated) {}

    private record Key(String resourceId, String requirementId) {}

    public record Report(
            int candidate,
            int notApplicableExcluded,
            int eligible,
            int verifiedPass,
            int confirmedFail,
            int unresolved,
            Double coveragePercent) {}

    public Report calculate(
            List<Obligation> expected,
            List<Observation> observations,
            Clock clock,
            Duration maxAge) {

        Objects.requireNonNull(expected);
        Objects.requireNonNull(observations);
        Objects.requireNonNull(clock);
        Objects.requireNonNull(maxAge);

        if (maxAge.isZero() || maxAge.isNegative()) {
            throw new IllegalArgumentException(
                    "maxAge must be positive");
        }

        Set<Key> obligations = new HashSet<>();
        for (Obligation item : expected) {
            if (item == null || blank(item.canonicalResourceId())
                    || blank(item.requirementId())) {
                throw new IllegalArgumentException(
                        "Invalid obligation");
            }

            Key key = new Key(
                    item.canonicalResourceId(),
                    item.requirementId());
            if (!obligations.add(key)) {
                throw new IllegalArgumentException(
                        "Duplicate resource-control obligation");
            }
        }

        Map<Key, Observation> observedByKey = new HashMap<>();
        for (Observation item : observations) {
            if (item == null || blank(item.canonicalResourceId())
                    || blank(item.requirementId())
                    || item.applicability() == null
                    || item.state() == null) {
                throw new IllegalArgumentException(
                        "Invalid observation");
            }

            Key key = new Key(
                    item.canonicalResourceId(),
                    item.requirementId());

            if (!obligations.contains(key)) {
                throw new IllegalArgumentException(
                        "Observation outside expected population");
            }
            if (observedByKey.putIfAbsent(key, item) != null) {
                throw new IllegalArgumentException(
                        "Multiple observations need reconciliation");
            }
        }

        Instant now = clock.instant();
        Instant earliest = now.minus(maxAge);

        int excluded = 0;
        int eligible = 0;
        int passed = 0;
        int failed = 0;

        for (Key key : obligations) {
            Observation row = observedByKey.get(key);

            // Missing observation -> eligible but not yet evaluated.
            if (row == null) {
                eligible++;
                continue;
            }

            boolean fresh = row.observedAt() != null
                    && !row.observedAt().isAfter(now)
                    && !row.observedAt().isBefore(earliest);

            boolean evidenceReady = fresh
                    && !blank(row.evidenceRef())
                    && row.sourceHealthy()
                    && row.trustedEvidenceValidated();

            // NOT_APPLICABLE takes effect only when evidence passes.
            if (row.applicability()
                    == Applicability.NOT_APPLICABLE_VERIFIED
                    && evidenceReady) {
                excluded++;
                continue;
            }

            eligible++;

            if (!evidenceReady
                    || row.applicability()
                    != Applicability.APPLICABLE) {
                continue;
            }

            if (row.state() == ResultState.VERIFIED_PASS) {
                passed++;
            } else if (row.state()
                    == ResultState.CONFIRMED_FAIL) {
                failed++;
            }

            // Exceptions / unknown / not-run:
            // kept in eligible, not counted as PASS.
        }

        int unresolved = eligible - passed - failed;
        Double coverage = eligible == 0
                ? null : (100.0 * passed / eligible);

        return new Report(obligations.size(), excluded,
                eligible, passed, failed, unresolved, coverage);
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
~~~

### 20.3. Explanation of Constraints

- **Expected population** must be built from cloud inventory + approved control catalog; missing accounts/regions remain a **source completeness gap** outside the calculator.
- One resource–requirement is one unit; when multiple snapshots exist, upstream must select the **current view** with history rather than picking the "greenest" observation.
- `maxAge` is an example rule. Changes to IAM/buckets/images can invalidate evidence **immediately**, even before TTL expires.
- `trustedEvidenceValidated` merely represents validation output from a trusted system, not standalone proof. Real implementations must verify source identity, policy version, cloud resource ID, deployment, signature/authorization, and applicable test semantics.
- `NOT_APPLICABLE_VERIFIED` may be excluded from eligible yet requires rationale and proper approval; here it is **never added to PASS**.
- Approved exceptions never convert a known weakness into a compliant technical result.
- `INCONCLUSIVE`, `NOT_RUN`, missing observations, and unhealthy sources always remain in the denominator.
- `eligible=0` yields `coveragePercent=null` (N/A). If inventory completeness is unproven, higher-level assessment must be INCONCLUSIVE rather than accepting N/A automatically.
- Risk-based priority and inherited controls require additional policy/evidence modeling rather than forcing everything into one Boolean.

### 20.4. JUnit 5: Negative Tests for Assurance Data

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class CloudAssuranceCalculatorTest {

    private static final Instant NOW =
            Instant.parse("2026-11-28T03:00:00Z");
    private static final Clock CLOCK =
            Clock.fixed(NOW, ZoneOffset.UTC);
    private static final Duration MAX_AGE =
            Duration.ofHours(24);

    private final CloudAssuranceCalculator calculator =
            new CloudAssuranceCalculator();

    private CloudAssuranceCalculator.Obligation expected(String id) {
        return new CloudAssuranceCalculator.Obligation(
                "cloud:account-a:region-1:" + id,
                "CONFIDENTIAL_PRIVATE_ACCESS");
    }

    private CloudAssuranceCalculator.Observation observation(
            String id,
            CloudAssuranceCalculator.Applicability applicability,
            CloudAssuranceCalculator.ResultState state,
            Instant when,
            String evidence,
            boolean healthy) {

        return new CloudAssuranceCalculator.Observation(
                "cloud:account-a:region-1:" + id,
                "CONFIDENTIAL_PRIVATE_ACCESS",
                applicability, state, when, evidence, healthy, true);
    }

    @Test
    void onlyCurrentTrustedPassesIncreaseNumerator() {
        var pass = observation(
                "bucket-a",
                CloudAssuranceCalculator.Applicability.APPLICABLE,
                CloudAssuranceCalculator.ResultState.VERIFIED_PASS,
                NOW, "EVIDENCE-01", true);
        var fail = observation(
                "bucket-b",
                CloudAssuranceCalculator.Applicability.APPLICABLE,
                CloudAssuranceCalculator.ResultState.CONFIRMED_FAIL,
                NOW, "EVIDENCE-02", true);
        var exception = observation(
                "bucket-c",
                CloudAssuranceCalculator.Applicability.APPLICABLE,
                CloudAssuranceCalculator.ResultState.EXCEPTION_ACTIVE,
                NOW, "EXCEPTION-01", true);

        var result = calculator.calculate(
                List.of(expected("bucket-a"), expected("bucket-b"),
                        expected("bucket-c"), expected("bucket-d")),
                List.of(pass, fail, exception),
                CLOCK, MAX_AGE);

        assertEquals(4, result.candidate());
        assertEquals(4, result.eligible());
        assertEquals(1, result.verifiedPass());
        assertEquals(1, result.confirmedFail());
        assertEquals(2, result.unresolved());
        assertEquals(25.0, result.coveragePercent(), 0.001);
    }

    @Test
    void verifiedNotApplicableIsExcluded() {
        var na = observation(
                "bucket-a",
                CloudAssuranceCalculator.Applicability.NOT_APPLICABLE_VERIFIED,
                CloudAssuranceCalculator.ResultState.NOT_RUN,
                NOW, "N_A_EVIDENCE", true);

        var result = calculator.calculate(
                List.of(expected("bucket-a")),
                List.of(na), CLOCK, MAX_AGE);

        assertEquals(1, result.notApplicableExcluded());
        assertEquals(0, result.eligible());
        assertNull(result.coveragePercent());
    }

    @Test
    void notApplicableWithoutEvidenceStaysEligible() {
        var na = observation(
                "bucket-a",
                CloudAssuranceCalculator.Applicability.NOT_APPLICABLE_VERIFIED,
                CloudAssuranceCalculator.ResultState.NOT_RUN,
                NOW, null, true);

        var result = calculator.calculate(
                List.of(expected("bucket-a")),
                List.of(na), CLOCK, MAX_AGE);

        assertEquals(0, result.notApplicableExcluded());
        assertEquals(1, result.eligible());
    }

    @Test
    void stalePassIsNotTrusted() {
        var old = observation(
                "bucket-a",
                CloudAssuranceCalculator.Applicability.APPLICABLE,
                CloudAssuranceCalculator.ResultState.VERIFIED_PASS,
                NOW.minus(Duration.ofDays(3)), "OLD-EVIDENCE", true);

        var result = calculator.calculate(
                List.of(expected("bucket-a")),
                List.of(old), CLOCK, MAX_AGE);

        assertEquals(0, result.verifiedPass());
        assertEquals(1, result.unresolved());
    }

    @Test
    void sourceOutageNeverBecomesVerifiedPass() {
        var outage = observation(
                "bucket-a",
                CloudAssuranceCalculator.Applicability.APPLICABLE,
                CloudAssuranceCalculator.ResultState.VERIFIED_PASS,
                NOW, "EVIDENCE-01", false);

        var result = calculator.calculate(
                List.of(expected("bucket-a")),
                List.of(outage), CLOCK, MAX_AGE);

        assertEquals(0, result.verifiedPass());
    }

    @Test
    void unknownApplicabilityNeverBecomesPass() {
        var unknown = observation(
                "bucket-a",
                CloudAssuranceCalculator.Applicability.UNKNOWN,
                CloudAssuranceCalculator.ResultState.VERIFIED_PASS,
                NOW, "EVIDENCE-01", true);

        var result = calculator.calculate(
                List.of(expected("bucket-a")),
                List.of(unknown), CLOCK, MAX_AGE);

        assertEquals(0, result.verifiedPass());
        assertEquals(1, result.eligible());
    }

    @Test
    void futureObservationCannotCount() {
        var future = observation(
                "bucket-a",
                CloudAssuranceCalculator.Applicability.APPLICABLE,
                CloudAssuranceCalculator.ResultState.VERIFIED_PASS,
                NOW.plusSeconds(3600), "FUTURE-EVIDENCE", true);

        var result = calculator.calculate(
                List.of(expected("bucket-a")),
                List.of(future), CLOCK, MAX_AGE);

        assertEquals(0, result.verifiedPass());
    }

    @Test
    void duplicateExpectedObligationIsRejected() {
        assertThrows(IllegalArgumentException.class, () ->
                calculator.calculate(
                        List.of(expected("bucket-a"),
                                expected("bucket-a")),
                        List.of(), CLOCK, MAX_AGE));
    }

    @Test
    void wrongResourceObservationIsRejected() {
        var wrong = observation(
                "bucket-b",
                CloudAssuranceCalculator.Applicability.APPLICABLE,
                CloudAssuranceCalculator.ResultState.VERIFIED_PASS,
                NOW, "EVIDENCE-02", true);

        assertThrows(IllegalArgumentException.class, () ->
                calculator.calculate(
                        List.of(expected("bucket-a")),
                        List.of(wrong), CLOCK, MAX_AGE));
    }

    @Test
    void emptyPopulationIsNotHundredPercent() {
        var result = calculator.calculate(
                List.of(), List.of(), CLOCK, MAX_AGE);

        assertEquals(0, result.eligible());
        assertNull(result.coveragePercent());
    }
}
~~~

**These tests were not executed in STEP 4**; they are illustrative code for learner practice. They test aggregation logic; they do not verify cloud provider APIs or physical/managed platform controls. When applying, add unit/integration tests for resource inventory, IAM effective policies, provider evidence, control inheritance, and mismatches between actual state and IaC.

## 21. Security Requirements for Cloud Assurance

`CA-REQ-*` codes are **educational samples**, not IDs from an official standard. An organization must tailor them to its services, risks, policies, obligations, and cloud providers/service models in use.

| ID | Verifiable requirement | Acceptance / evidence |
|---|---|---|
| **CA-REQ-01** | Every in-scope cloud account/project/subscription must have an owner and be inventoried | Org + resource discovery reconciliation |
| **CA-REQ-02** | New resources must receive data/risk classification and an owner before production use | Onboarding metadata/policy tests |
| **CA-REQ-03** | Shared responsibility must have control owners and inheritance/evidence mapping | Service-specific responsibility register |
| **CA-REQ-04** | Privileged human cloud access must follow approved identity/authN/access policies | Effective roles, IdP, MFA/conditional control tests |
| **CA-REQ-05** | Workload identities must use trusted federation/credentials and least-privilege permissions | Effective trust + deny tests |
| **CA-REQ-06** | Cross-account/resource access must constrain principals, conditions, and resources | Resource policies + effective permission tests |
| **CA-REQ-07** | Confidential object storage must not be public outside approved business requirements | Effective access policies + synthetic deny tests |
| **CA-REQ-08** | Sensitive data encrypted at rest/in transit per approved classification policy | Runtime configs + key/TLS checks |
| **CA-REQ-09** | KMS keys/grants usable only by approved identities | Key policies + denied principal tests + audits |
| **CA-REQ-10** | Public exposure/network ingress/egress must follow approved architecture | Route/firewall graphs + safe connectivity tests |
| **CA-REQ-11** | Production containers/functions must run approved artifacts/versions/digests | Runtime identity + provenance/signed builds |
| **CA-REQ-12** | OS/runtime/dependency patch obligations must be measured on actual workloads | Patch baselines + image/host/runtime verification |
| **CA-REQ-13** | IaC/policy violations must be blocked or escalated per release policy | CI gates + effective deployed state |
| **CA-REQ-14** | Required service logs across all accounts/regions must reach protected detection pipelines | Source health, synthetic delivery events |
| **CA-REQ-15** | Configuration changes reducing protection must emit drift/risk events | Controlled change detection tests |
| **CA-REQ-16** | Backup/recovery controls must be verified against corresponding RTO/RPO/permissions | Approved restore drills and measured outcomes |
| **CA-REQ-17** | Service-managed/inherited controls must have provider evidence matching scope/period | Provider reports/CUEC/service applicability reviews |
| **CA-REQ-18** | SaaS tenant sharing/SSO/access must be verified by the customer owner | Tenant settings + negative access reviews |
| **CA-REQ-19** | Cloud findings must have risk owners, severity context, treatment, and retest plans | Finding/remediation register |
| **CA-REQ-20** | Exceptions must be time-bound, authorized, and never counted as technical PASS | Exception verification + coverage tests |
| **CA-REQ-21** | Evidence must include provenance, asset/deployment identity, timestamp, integrity, and reviewer | Evidence register + sampled audits |
| **CA-REQ-22** | Unknown applicability and stale/missing telemetry must never auto-PASS | Coverage unit/failure tests |
| **CA-REQ-23** | New accounts/routes/regions/keys/roles/image changes must trigger risk-based reassessment | Change events + monitoring evidence |
| **CA-REQ-24** | Incidents/privilege compromises must have containment, recovery, and audit preservation procedures | Tabletops/authorized exercises |
| **CA-REQ-25** | Cloud data access must enforce server-side object/tenant authorization at the app layer | Synthetic cross-tenant integration tests |
| **CA-REQ-26** | APIs/CI/automation holding production deploy rights must follow separation of duties | Workflow approvals + untrusted identity deny tests |
| **CA-REQ-27** | Cloud resource/control inventory must reconcile scanner coverage and detect shadow accounts | Reconciliation reports + negative tests |
| **CA-REQ-28** | Evidence for fixed controls must bind to actual post-change deployments and retests | Runtime verification + reviewer sign-off |

### From Requirement to Test

A solid requirement needs:
- Accountable **owner** and source of authority.
- **Asset scope**: resource types, environments, accounts/regions.
- **Risk statement** and security objective.
- **Control behavior**, not just tool configuration.
- **Applicability** and verified exclusion rules.
- **Evidence source, freshness, and validation**.
- **Acceptance criteria**: clear PASS/FAIL/INCONCLUSIVE.
- **Monitoring/reassessment triggers**.
- **Remediation/exception paths**.
- **Audit/retention** for evidence.

For example, `CA-REQ-07` cannot be evaluated merely by "CSPM rule 12 = true." You must identify confidential buckets from inventory, effective access paths, storage policies, and appropriate negative behavior tests.

## 22. Cloud Assurance Verification Test Plan

The tests below are a **plan**, not assertions that they were executed. Perform only on authorized cloud accounts/resources; negative tests should use synthetic principals and resources, without accessing real user data or disrupting production.

| Test ID | Scenario | Expected result |
|---|---|---|
| **CA-T01** | New account not yet onboarded to CSPM/logging | Coverage gap, not PASS |
| **CA-T02** | Resource lacks an owner | Finding, never auto low-risk |
| **CA-T03** | CMDB says resource retired, yet cloud API shows running | Reconcile, keep active in scope |
| **CA-T04** | Resource name reused with a new ID | Do not inherit old evidence |
| **CA-T05** | Region not scanned | INCONCLUSIVE/NOT_RUN for obligations |
| **CA-T06** | IAM human admin lacks required factor | FAIL per policy |
| **CA-T07** | Break-glass test account used per approval | Properly audited and alerted |
| **CA-T08** | Untrusted CI PR identity assumes production role | DENY |
| **CA-T09** | Workload outside approved namespace/subject requests role | DENY |
| **CA-T10** | Workload holds read rights on right object prefix | ALLOW per authorized policy |
| **CA-T11** | Workload writes outside prefix or reads another tenant | DENY, no side effects |
| **CA-T12** | Resource policy grants out-of-scope external principal | Finding/risk review |
| **CA-T13** | Confidential bucket lacks public guardrail | Policy FAIL and alert |
| **CA-T14** | Public guardrail enabled yet signed URL overly broad | Separate app/data access finding |
| **CA-T15** | Encrypted resource uses unapproved key | FAIL per classification |
| **CA-T16** | Unauthorized test principal calls decrypt | DENY, usage event |
| **CA-T17** | Key rotation configured yet key usage auditing disabled | Operating evidence gap |
| **CA-T18** | Database public route due to network misconfiguration | Exposure finding |
| **CA-T19** | Database private yet gateway app authZ is lax | Separate application finding |
| **CA-T20** | WAF rule only detects while requirement demands blocking | FAIL enforcement |
| **CA-T21** | Source IP private yet request lacks authorization | Server-side deny still mandatory |
| **CA-T22** | CI scans fixed image A; runtime runs digest B | Do not transfer A's PASS to B |
| **CA-T23** | Container node patched, app library vulnerable | App obligation stays open |
| **CA-T24** | New K8s namespace contains privileged workload | Policy gate/alert per requirement |
| **CA-T25** | Serverless alias points to old vulnerable version | Reassess actual version |
| **CA-T26** | IaC PASSES yet console drifts to public | Actual state FAIL and drift alert |
| **CA-T27** | Config scanner times out / loses permissions | INCONCLUSIVE, not no-findings PASS |
| **CA-T28** | Cloud audit logging disabled | Detection and control finding |
| **CA-T29** | Synthetic control-plane change fails to reach central sink | Source-health FAIL |
| **CA-T30** | Log sink writes yet retention fails requirement | Policy FAIL |
| **CA-T31** | Backup job succeeded yet restore test fails | Recovery claim FAIL |
| **CA-T32** | Backup deletable by primary compromised role | Isolation/control gap |
| **CA-T33** | SaaS vendor report omits region/service | Inherited evidence INCONCLUSIVE |
| **CA-T34** | Provider evidence lists unimplemented customer CUEC | Customer control gap |
| **CA-T35** | Active exception for an unpatched image | Technical numerator does not increase |
| **CA-T36** | Exception expired/revoked | Gate/escalate per policy |
| **CA-T37** | NOT_APPLICABLE lacks evidence | Remains in eligible denominator |
| **CA-T38** | Evidence timestamp stale or in the future | Not VERIFIED_PASS |
| **CA-T39** | Duplicate/conflicting resource observations | Reconcile, never pick "greenest" |
| **CA-T40** | New public endpoint after assessment | Trigger new scenario/control evaluation |
| **CA-T41** | Data class raised from internal to confidential | Recalculate applicable requirements |
| **CA-T42** | Official role revoked yet session persists | Check lifecycle per expiry/revocation policy |
| **CA-T43** | KMS/service outage causes fail-open behavior | Never broaden rights; record test outcome |
| **CA-T44** | Cloud asset lacks agent yet keeps running | Inventory gap; do not exclude |
| **CA-T45** | Staging test PASSES, production uses different gateway config | Do not infer production PASS |
| **CA-T46** | Remediation PR merged yet cloud resource un-updated | Finding stays open |
| **CA-T47** | Fixed policy deployed, retest of same deny case passes | Can mark VERIFIED_CLOSED per scope |
| **CA-T48** | Rollback reverts to overly permissive policy | Reopen/reassess finding |
| **CA-T49** | One critical account-risk FAIL yet 99% overall PASS | Prioritize/escalate by risk, not average |
| **CA-T50** | New incident/active exploitation intelligence | Trigger contingency/risk reassessment |

### Running Tests Across Multiple Layers

- **Design review:** threat modeling, shared responsibility, control architecture.
- **IaC / policy unit:** parse/lint, rule logic, applicability, deny test fixtures.
- **Integration:** IAM, storage policies, gateway/API and identities with synthetic resources.
- **Runtime:** actual VM/pod/function versions, network endpoints, key usage, logs.
- **Negative security:** wrong principal/role/account/tenant, stale evidence, direct paths.
- **Failure injection:** disabled collectors, revoked permissions, failed backup restores in lab.
- **Operational:** incidents/tabletops, log alert exercises, recovery and stop procedures.
- **Governance:** exception approvals, risk ownership, vendor reports, and audit retention.

Specifically, never cause an outage by **disabling production KMS, deleting backups, or attempting to leak real data** just to assess. All failure injection requires isolated environments or approved safe methods.

## 23. Cloud Security Assurance Evidence Register

### 23.1. Sample YAML Assessment Record

Items in `<...>` are placeholders to replace with values from real systems. Illustrative figures reuse the example in section 19; **no actual assessment has occurred**.

~~~yaml
assessment_id: CLOUD-ASSURANCE-001
module: SECURITY_SECURITY_ASSURANCE
topic: Cloud security assurance
assessment:
  state: PLANNED
  cutoff_at: "<ISO_8601_UTC>"
  assessor: "<AUTHORIZED_SECURITY_ASSESSOR>"
  reviewer: "<INDEPENDENT_REVIEWER>"
  approved_policy_catalog_ref: "<VERSIONED_POLICY_BASELINE>"
  scope_version: "<VERSION>"
  security_objectives:
    - cloud-identity-and-least-privilege
    - cloud-data-confidentiality
    - runtime-and-supply-chain-integrity
    - monitoring-and-resilience
scope:
  provider_services: ["<CLOUD_PROVIDER_AND_SERVICE_TYPES>"]
  organization_id: "<CLOUD_ORGANIZATION_ID>"
  accounts_or_projects: ["<APPROVED_ACCOUNT_IDS>"]
  environments: ["production"]
  regions: ["<REGION_IDS>"]
  asset_classes: ["iam", "storage", "network", "compute", "keys", "logs"]
  service_owner: "<SERVICE_OWNER>"
  inventory_snapshot_ref: "<ACCOUNT_AND_RESOURCE_INVENTORY>"
  account_discovery_coverage_ref: "<SHADOW_ACCOUNT_RECONCILIATION>"
  classification_ref: "<DATA_OWNER_AND_CLASSIFICATION>"
responsibility:
  service_model_map_ref: "<IAAS_PAAS_SAAS_RESPONSIBILITY_MATRIX>"
  inherited_controls_ref: "<PROVIDER_ASSURANCE_SCOPE_AND_PERIOD>"
  customer_controls_ref: "<CUES_AND_TENANT_CONTROL_REGISTER>"
  shared_controls_ref: "<SHARED_OPERATION_AND_EVIDENCE_OWNER>"
evidence_policy:
  provenance_verification_ref: "<TRUSTED_COLLECTORS_AND_ATTESTATIONS>"
  max_age_policy_ref: "<RISK_BASED_FRESHNESS_POLICY>"
  invalidation_triggers_ref: "<CLOUD_CHANGE_EVENT_CATALOG>"
  source_health_ref: "<API_LOG_SCAN_CONNECTOR_HEALTH>"
  protected_store_ref: "<EVIDENCE_STORE_AND_RETENTION>"
metric:
  name: cloud-control-assurance-coverage
  unit: resource-control-obligation
  definition_version: "1.0"
  candidate_obligations: 120
  not_applicable_verified: 12
  eligible_obligations: 108
  verified_pass: 75
  confirmed_fail: 10
  exception_not_pass: 7
  inconclusive: 10
  not_run: 6
  coverage_percent: 69.44
  outcome_observed_percent: 78.70
  denominator_rule: >
    Reconciled in-scope resource-control obligations,
    excluding only independently verified not-applicable items.
  numerator_rule: >
    Requirements with current, trusted, scope-matching
    verified implementation and effectiveness evidence.
  zero_denominator_rule: "N/A; never automatically 100%"
critical_risk:
  public_confidential_storage_findings: ["<FINDING_IDS>"]
  excessive_production_admin_roles: ["<ROLE_FINDING_IDS>"]
  known_exploited_runtime_exposure: ["<VULN_FINDING_IDS>"]
  high_risk_inconclusive: ["<SCENARIO_IDS>"]
control_evidence:
  - requirement_id: CA-REQ-07
    resource_id: "<CANONICAL_STORAGE_RESOURCE_ID>"
    result: "<VERIFIED_PASS_FAIL_INCONCLUSIVE>"
    configuration_ref: "<EFFECTIVE_ACCESS_POLICY>"
    negative_test_ref: "<SYNTHETIC_ACCESS_TEST_ID>"
    observed_at: "<ISO_8601_UTC>"
    collector_id: "<TRUSTED_SOURCE>"
    reviewer: "<REVIEWER>"
  - requirement_id: CA-REQ-14
    resource_id: "<CANONICAL_LOGGING_SOURCE_ID>"
    result: "<VERIFIED_PASS_FAIL_INCONCLUSIVE>"
    source_health_ref: "<LOG_DELIVERY_TEST>"
    observed_at: "<ISO_8601_UTC>"
findings:
  open_ids: ["<OPEN_FINDING_IDS>"]
  remediations: ["<OWNER_ACTION_DUE_DATE_AND_RETEST>"]
  exception_refs: ["<AUTHORIZED_SCOPED_EXPIRING_EXCEPTIONS>"]
recovery:
  last_restore_exercise_ref: "<RESTORE_DRILL>"
  result: "<PASS_FAIL_INCONCLUSIVE>"
limitations:
  - "<MISSING_PROVIDER_SCOPE_OR_REGIONS>"
  - "<UNVERIFIED_SERVICE_CONTROL_INHERITANCE>"
  - "<EPHEMERAL_RESOURCE_INVENTORY_LAG>"
assessment_decision:
  result: "<PASS_FAIL_INCONCLUSIVE>"
  basis_ref: "<ACCEPTANCE_AND_RISK_POLICY>"
  approved_by: "<AUTHORIZED_DECISION_OWNER>"
  decision_at: "<ISO_8601_UTC>"
reassessment_triggers:
  - "New accounts, projects, regions or exposed routes"
  - "IAM/trust, storage policy or KMS grant change"
  - "New deployment digest, vulnerability or provider advisory"
  - "Logging/collector outage or backup restore failure"
  - "Expired exception, incident or change in risk appetite"
~~~

### 23.2. How Is Evidence Protected?

For IAM, KMS, logs, and configs:
- Never store private keys, tokens, client secrets, or customer records in reports.
- Use principal/resource IDs, sanitized config diffs, immutable digests, and evidence references.
- Restrict read permissions on evidence, with auditing and retention/deletion policies.
- Maintain records verifying provenance and integrity.
- Never place raw cloud configurations with sensitive contents into public CI artifacts.
- When provider reports carry confidentiality restrictions, store them in authorized repositories; extract only metadata/scope into the risk register.

### 23.3. Test Results vs. Overall Result

A `control_evidence.result=VERIFIED_PASS` applies only to a specific requirement/resource. `assessment_decision.result` depends on:
- Organizational acceptance criteria.
- Critical failure/risk hard stops.
- Coverage and uncertainty.
- Applicability and inherited controls.
- Approved exceptions and obligations.
- Reviewer/authority.

Never let a coverage percentage or manually typed YAML `result: PASS` replace an **evidence-backed assessment**.

## 24. Cloud Assurance Operating Workflow

~~~mermaid
flowchart TD
    GOV["Define objectives, risk appetite and policy"] --> SCOPE["Reconcile cloud accounts/resources/owners"]
    SCOPE --> MAP["Shared responsibility, applicability and control owners"]
    MAP --> DES["Design / threat-model assessment"]
    DES --> COL["Collect config, runtime, provider and test evidence"]
    COL --> HEALTH{"Evidence trusted, fresh and complete?"}
    HEALTH -- "No" --> UNC["INCONCLUSIVE + discovery/collector gap"]
    HEALTH -- "Yes" --> EVAL{"Requirement acceptance achieved?"}
    EVAL -- "Yes" --> PASS["Scoped VERIFIED_PASS"]
    EVAL -- "No" --> FAIL["Finding + risk/impact assessment"]
    FAIL --> FIX["Owner, containment, remediation or exception"]
    FIX --> RETEST["Verify actual state and original behavior"]
    RETEST --> COL
    PASS --> MON["Change, exploit, drift and provider-event monitoring"]
    UNC --> MON
    MON --> SCOPE
~~~

### Step 1 – Confirm Objectives / Scope

- Service/business owner, security objectives, data classification, criticality.
- Cloud providers/services, organizations/accounts, environments, regions, and asset classes.
- Policy/standard versions, obligations, and risk tolerance.
- Provider vs. customer/shared control ownership.

### Step 2 – Inventory and Applicability

- Reconcile cloud inventory, CMDB, IaC, runtime, and SaaS/vendor scope.
- Identify resource–control obligations and verified exclusions.
- Recognize shadow accounts, ephemeral workloads, and missing data owners.
- Record timestamp/scope version to reproduce the denominator.

### Step 3 – Assess Design / Implementation / Operation

- Threat model/architecture reviews.
- IaC and effective cloud policies.
- Runtime identities, network, data, images, logs/backups.
- Safe negative tests and restore/drift exercises.
- Provider report inheritance, scope, periods, and customer dependencies.

### Step 4 – Classify Outcomes

- VERIFIED_PASS when evidence is sufficient, fresh, and scope-matched.
- CONFIRMED_FAIL when controls fail acceptance criteria.
- INCONCLUSIVE/NOT_RUN when sources, assets, or tests are missing.
- NOT_APPLICABLE only after rationale/evidence exists.
- Exceptions/risk acceptances kept separate from technical state.

### Step 5 – Remediate and Retest

- Risk-based priority, system/service owners.
- IaC fixes, access tightening, key/data controls, network isolation, logging/restore.
- Deploy with change approvals.
- Verify actual cloud state and run negative tests.
- Close findings with reviewers and evidence.

### Step 6 – Continuous Assurance

- Monitor changes, new accounts/regions, cloud service updates, and incidents.
- Trigger re-evaluation on changed resources and dependent controls.
- Refresh inherited/vendor evidence when scopes/report periods change.
- Report metrics, gaps, exceptions, and trends with denominator consistency.
- Hold governance meetings to address systemic issues like missing ownership and unmanaged assets.

## 25. Findings, Risk Acceptance, and Escalation

### 25.1. Finding Lifecycle

Suggested states:
- `NEW/UNDER_REVIEW`: signal not yet fully verified.
- `CONFIRMED_OPEN`: behavior/config fails the requirement.
- `MITIGATED_NOT_FIXED`: risk reduced yet weakness persists.
- `EXCEPTION_ACTIVE`: valid deviation decision exists, **not a technical PASS**.
- `FIXED_AWAITING_RETEST`: change deployed yet lacks effectiveness evidence.
- `VERIFIED_CLOSED`: tested actual state satisfies acceptance criteria.
- `INCONCLUSIVE`: missing source/scope/test.

Technical finding state and exception decision state should be two independent fields/objects; an approved exception must never erase scanner findings automatically.

### 25.2. When Must the Risk Owner Engage?

- A confidential bucket has public read/third-party access paths.
- Production admin roles have trust/permissions exceeding risk appetite.
- Cloud logging fails to capture events in a critical region.
- KMS/secrets or backup isolation is no longer appropriate.
- A provider service incident may impact data.
- Patches/fixes cannot deploy before deadlines.
- Managed services lack sufficient evidence to support critical obligations.
- Control failures risk triggering privacy/operational incidents.

**Approvals must match authority and never violate mandatory obligations.** Active exploitation or confirmed incidents usually require incident response/emergency escalation instead of waiting for quarterly exception reviews.

### 25.3. Conditions for a Time-Bound Exception

- Finding/requirement and exact cloud resources/account/region.
- Technical reason remediation cannot occur yet.
- Risk scenario/current/residual risk and uncertainty.
- **Verified** compensating controls along with limitations.
- Risk owner approval and authority record.
- Start/expiration dates, review cadence, immediate invalidation triggers.
- Monitoring/alert owner.
- Remediation milestones and exit plan.
- CI/CSPM exception policies that do not erase raw findings.
- Reassess when exposure/trust/provider advisories/known exploits change.

### 25.4. Escalate by Risk, Not by Average Rate

An enterprise with 20,000 resource–control pairs may show very high coverage while hiding **one overly broad root/organization role** or one public object store holding critical records. Hard stops/escalations must follow approved risk policies. Never use overall averages to mask single points of failure.

## 26. Case Study 1 – Object Storage "Encrypted" Yet Still Leaking Data

### 26.1. Context

A Java/Spring Boot platform runs on the cloud:
- `report-api` serves customers across multiple tenants.
- Object storage holds PDF/CSV reports with confidential data.
- Gateway/API performs OIDC authentication.
- Worker holds a workload identity to generate export files.
- Object storage enables **encryption at rest** with KMS.
- CSPM reports the encryption rule as **PASS**.
- API returns signed download URLs to users once exports finish.

The product team says: "The bucket is encrypted, so confidentiality is assured."

### 26.2. Threat Scenario

An object can be read without authorization via:
1. Overly broad direct resource access policy.
2. Cross-account principal no longer on the allowlist.
3. Signed URL with overly long expiration or unbound scope.
4. API authorization flaw: tenant A gets a URL for report B.
5. Worker saves files under the wrong tenant prefix.
6. Logs/backups/replicas exposed publicly or broadly accessible.
7. Cache/CDN serving files belonging to another tenant.
8. KMS principal holding broad decrypt rights while app routes omit ownership checks.

Encryption at rest only protects part of the data; if a valid API decrypts and serves the wrong tenant's report, **encryption does not prevent disclosure**.

### 26.3. Assurance Claim Requiring Revision

**Overly broad claim:** "All reports are safe because storage is encrypted."

**Assessable claim:**
> Within the scope of production bucket X in account A/region R and `report-api` deployments in release D, confidential report objects must be readable only by authorized workload principals; API download URLs must be issued only to actors authorized for the resource/tenant within the policy's effective time window. Evidence must cover effective policies, data paths, and appropriate negative tests.

### 26.4. Controls and Evidence Set

| Security requirement | Control | Required evidence |
|---|---|---|
| Storage not public | Resource/org access policies | Effective config, deny tests with test principals |
| Workload reads/writes only right prefix | Least-privilege role + resource policy | IAM effective permissions, deny outside prefix |
| Data encrypted | Approved encryption/key settings | Actual resource/key ID and KMS policy |
| Tenant isolation | Server-side report ownership checks | Synthetic tenant A/B negative tests |
| Signed URLs time-bound | URL policy/expiry, authZ at issuance | Expired/wrong-tenant tests |
| Audit trail | Object access + API audit events | Source health and synthetic access records |
| Backups / replicas protected | Replica encryption/access control | Separate resource inventory/policy tests |
| Continuous scope | Drift alerts and onboarding | New bucket/policy-change tests |

### 26.5. Hypothetical Observations

- Bucket encrypted with approved key → `CA-REQ-08` can PASS in scope after verification.
- Resource policy non-public → one `CA-REQ-07` control can PASS.
- Yet the API under tenant A obtains a signed URL for synthetic report B → **FAIL `CA-REQ-25`** on tenant/object-level authorization.
- A replication bucket in another region is not yet onboarded to inventory → **INCONCLUSIVE** for coverage across all copies.
- Log delivery from one source is turned off → **FAIL/INCONCLUSIVE** for detection requirements depending on evidence.

**Conclusion:** overall confidentiality assurance cannot be declared PASS, even though the encryption rule is green. Cloud and application controls must be evaluated along the same trust path.

### 26.6. Remediation and Retest

1. Fix server-side ownership and field-level policies at the API.
2. Restrict export worker role/prefix and signed-URL issuance.
3. Verify effective key/storage policies, backups/replicas.
4. Onboard missing region/account inventory/logs.
5. Retest synthetic tenant A→report B: deny and zero URL/file returned.
6. Retest expired URLs and out-of-scope roles.
7. Reconcile deployed artifacts, KMS/logging status, and reviewers.
8. Monitor regressions when API/tenant/workload policies change.

**Never access real customer data** just to prove a deviation; authorized synthetic objects and negative authorization tests usually suffice.

## 27. Case Study 2 – Over-Privileged CI Federation

### 27.1. Context

An organization deploys Spring Boot applications via CI/CD:
- Pull requests run tests.
- Trusted release workflows sign and publish container images.
- OIDC federation grants CI short-lived cloud credentials.
- Production deployment roles can modify compute/configurations.
- Risk review finds the trust policy restricts the issuer yet fails to check repository/ref/workflow context completely.
- Cloud posture tool reports "no long-lived access keys" and the identity dashboard is green.

### 27.2. Threat Model

If trust policies do not distinguish untrusted PR contexts from approved releases, an unapproved workflow can obtain the production role despite zero static secrets. Risk does not depend on whether an attacker already exploited the rights during assessment; **wrong design/implementation conditions are already a gap to remediate**.

### 27.3. Safe Assurance Plan

| Step | Check | Evidence |
|---|---|---|
| Inventory | CI workflows, trust policies, production roles | Approved workflow and identity lists |
| Design review | Issuer/audience/subject/context binding | Threat model and trust requirements |
| Effective state | Applied trust policy/deploy role permissions | Current provider IAM configs |
| Negative test | Untrusted **test** workflow principal in sandbox requests protected role | DENY audit event |
| Positive test | Approved release identity in test environment | Conditional ALLOW per policy |
| Pipeline review | PRs cannot edit production policy/secret scopes | Change/approval evidence |
| Runtime binding | Image digest from trusted release matches actual production | Artifact/deployment provenance |
| Alerting | Unexpected role assume attempts are detected | Log/alert source health |

**You do not need to acquire production credentials or mutate production** to prove a trust condition is overly broad. Policy simulation and sandbox principals work; any active IAM tests must stay within authorized environments/roles.

### 27.4. Remediation

- Narrow federation trust per approved CI provider/repository/workflow/ref/environment/audience semantics.
- Set least-privilege deployment permissions per service/environment.
- Isolate untrusted PR jobs from release credentials/caches/runners.
- Protect branch/environment approvals and workflow changes.
- Use short-lived sessions with audits/alerts.
- Review roles/resource policies assumable by CI identities.
- Pin/verify artifact provenance and image digests at deployment.
- Add negative tests into CI trust policy reviews.

### 27.5. Assurance Claim and Limitations

> Within the scope of verified release workflows, untrusted test principals cannot obtain production-dedicated roles and approved release identities hold scoped rights matching effective trust/resource policies. Measurements carry policy and synthetic denial evidence; they do not claim all provider workflows or all historical deployments were tested.

A tool signal saying "no static keys" is **one positive indicator**, not self-sufficient proof that entitlements and workload federation are secure.

## 28. Case Study 3 – Centralized Logging and Regional Recovery

### 28.1. Context

A cloud organization maintains accounts:
- `security-logging` for audit/detection.
- `production-a` and `production-b` deploying APIs and data.
- `backup-recovery` holding separately authorized backups.
- One region has active log sources; the other region does not send data-access events.
- Backups report success, yet no full restore drill has run.

Summary dashboard:
> "Logging enabled everywhere, backup 100% successful."

### 28.2. Questions to Investigate

1. Is there an inventory of **all** expected accounts/regions and event sources?
2. Which event classes does the cloud provider emit by default; must data-access logs be enabled separately?
3. Do collectors actually receive events, and are there delays/drops?
4. Do production admin accounts hold rights to disable/delete the log sink too?
5. Do detection rules have synthetic test events and on-call responses?
6. Which trust domain holds recovery backups; can a compromised primary role delete them?
7. Are RTO/RPO defined per business objectives?
8. Does restoration require KMS keys, application images, secrets, and DNS/failover?
9. Have recovery procedures been executed in a lab/controlled environment?
10. Which services/periods does the provider shared-responsibility report cover?

### 28.3. Assurance Matrix

| Control | Available evidence | Missing | Assessment |
|---|---|---|---|
| Audit source configuration | Log configs in 2 regions | Data event source region B | Gap; cannot PASS full scope |
| Central log delivery | Some control-plane events reach sink | Region B delivery test | INCONCLUSIVE for source B |
| Detection | Rule configs exist | Synthetic end-to-end alert exercise | Operating effectiveness unverified |
| Backup configured | Scheduled jobs SUCCESS | Restore test and integrity check | Cannot conclude recoverable |
| Backup isolation | Separate account | Effective denial of primary compromised role | Needs test/review |
| Recovery RTO / RPO | DR plan | Measured exercise | INCONCLUSIVE |
| Provider controls | Report with service scope | Customer controls/CUECs unmapped | Partial inheritance |

### 28.4. Remediation Plan

- Complete expected event inventory across accounts/regions/services.
- Enable required events, protect central sinks, and test end-to-end delivery.
- Generate synthetic audit events in sandbox/approved scope.
- Test alerts and incident runbooks on schedule.
- Verify effective denial of backup/log deletion by unapproved roles.
- Run restore drills with synthetic data and measure outcomes against approved RTO/RPO.
- Reconcile provider evidence and customer responsibilities.
- Record findings/limitations per account/region instead of turning overall dashboards green.

**Lesson:** "configured" is insufficient to prove "operating"; availability and incident detection security objectives must be measured by realistic, safety-appropriate tests.

## 29. Practical Exercises

### Context

You are the assessor for the `security-assurance-learning` platform deployed across multiple cloud accounts:
- Two production accounts and one security account.
- One new staging account not yet connected to CSPM.
- One region running Java/Spring Boot APIs and Kafka workers.
- One region using managed databases and object storage replicas.
- CI OIDC federation issuing deployment roles.
- Production Kubernetes running container image digests and one CronJob using an old image.
- One encrypted confidential bucket holding a policy allowing an external principal.
- Central audit logs missing a source in one region.
- Vendor provides a report on the managed database platform yet excludes tenant DB roles.
- A backup job reports SUCCESS yet has never been restored.
- An approved exception for a legacy runtime is about to expire.

### Requirements

1. Write **three scoped assurance claims** for identity, confidentiality, and resilience.
2. Draw DFD / control-plane and data-plane trust boundaries.
3. Create a shared-responsibility matrix for VMs, Kubernetes, managed DB, and supporting SaaS.
4. List accounts/regions/resources to inventory, distinguishing resource sources vs. owners/classifications.
5. Define control obligations as `(account, region, resource, requirement, policy version)`.
6. Classify the external bucket policy, old image, missing logging, unknown vendor evidence, exception, and backup success into PASS/FAIL/INCONCLUSIVE.
7. Propose **at least 12 negative/failure tests** on authorized resources to prove controls.
8. Describe an IAM federation deny test for an untrusted test workflow.
9. Assess KMS key usage policies and backup key recovery dependencies.
10. Define evidence freshness and change-trigger invalidation for IAM, buckets, images, and provider reports.
11. Write at least **10 CA-REQ IDs**, including owner, risk, test, and acceptance.
12. Write a YAML evidence register per section 23 for an **unexecuted** assessment, keeping `state: PLANNED` and result placeholders.
13. Calculate technical coverage given 120 candidates, 12 verified NA, 75 PASS, 10 FAIL, 7 exceptions, 10 INCONCLUSIVE, 6 NOT_RUN.
14. Design a dashboard showing absolute critical findings, unknown sources, expired exceptions, recent drift, and measured coverage.
15. Create a remediation plan for the external bucket policy and old CronJob image.
16. Design a restore drill using synthetic data, approved RTO/RPO, and evidence limitations.
17. Document a vendor/CUEC mapping for managed DB and tenant customer controls.
18. Explain why a green CSPM dashboard does not guarantee business tenant authZ.
19. Write a finding report with observed behavior, risk, scope, mitigation, and retest plan.
20. Write a concluding assurance claim stating PASS/FAIL/INCONCLUSIVE, reviewer, and unavoidable limitations.

### Solution Guide: Sample Data for Question 13

~~~text
Eligible = 120 - 12 = 108
Verified PASS = 75
Technical assurance coverage = 75 / 108 × 100 ≈ 69.44%

Confirmed FAIL = 10
Exception (not technical PASS) = 7
INCONCLUSIVE = 10
NOT_RUN = 6
Unresolved / not verified PASS = 33
~~~

**Never add exceptions to PASS**, never drop NOT_RUN/INCONCLUSIVE from the denominator, and never report 100% if missing cloud accounts/regions leave the population incomplete.

### Advanced Question

CSPM reports **100% encrypted object storage** across 30 connected buckets. The Organization API reveals 8 buckets in an un-onboarded account. One of the 30 buckets has a signed URL for tenant B's report wrongly issued by the API to user A.

**Can confidentiality be declared PASS?**

**Hint:** no. The 100% rate applies only to **encryption configuration of the 30 scanned buckets**, omits the 8 buckets lacking visibility, and does not prove application authorization/signed URLs. Fix inventory, inspect access paths, and run cross-tenant tests with synthetic data; overall confidentiality concludes **FAIL/INCONCLUSIVE per requirements**, never equated with a local encryption check PASS.

## 30. Misconceptions and Anti-Patterns

| Misconception | Why it is wrong | Proper practice |
|---|---|---|
| "The cloud provider secures everything." | Customer controls remain accountable | Service-specific responsibility map |
| "Provider has certifications so the app is compliant." | Provider scope differs from tenant/application | Inheritance + customer testing |
| "CSPM 100% means secure." | Blind spots, rule limits, and business risks | Scoped requirements/evidence |
| "Accounts connected to the scanner are all accounts." | Shadow accounts/regions omitted | Org-level reconciliation |
| "One policy screenshot is enough evidence." | May miss exact resource/time or drift | Effective-state and runtime tests |
| "All accounts share identical controls." | Services/regions/provider semantics vary | Applicability mapping |
| "MFA enabled means admin access is safe." | Permissions/sessions/break-glass still carry risk | IAM effectiveness |
| "No long-lived keys means federation is safe." | CI trust/subject conditions may be flawed | Trusted federation negative tests |
| "Private IP means not Internet-reachable." | Gateways/proxies/peering can open paths | Effective network route analysis |
| "WAF means backend authZ is right." | WAF inspects only one path | Server-side resource authorization |
| "Encrypted at rest means data cannot leak." | Authorized routes can still return wrong data | Access/tenant tests |
| "KMS rotation stops credential misuse." | Permissions/usage still need checks | Key policy and log evidence |
| "Bucket private means report downloads are secure." | Signed URLs and API authZ can fail | End-to-end data paths |
| "Signed image means zero vulnerabilities." | Integrity differs from vulnerability | SCA + runtime verification |
| "CI deploy PASS means prod is fixed." | Runtime may still run an old digest | Actual deployment binding |
| "Managed Kubernetes means no RBAC/network needed." | Workload/tenant controls belong to customer | Shared responsibility verification |
| "Backup SUCCESS means restorable." | Integrity/keys/recovery untested | Restore drills/RTO/RPO |
| "Logs enabled means incidents detectable." | Source delivery/alerts can fail | Synthetic detection exercises |
| "Zero alerts means zero threats." | Monitoring sources may be down | Source health/coverage |
| "NOT_APPLICABLE needs no evidence." | May wrongly shrink denominator | Verified applicability |
| "Drop missing resources to make % look good." | Creates false green | Unknown/visibility gaps |
| "Approved exception equals technical PASS." | Risk acceptance does not fix controls | Separate decision from technical status |
| "Provider reports are always fresh for all regions." | Scope/period/carve-outs apply | Evidence limitation reviews |
| "Lower severity because asset is internal." | Privileged/insider paths still exist | Reachability and impact assessment |
| "Use one metric to decide release." | Single critical risk can be hidden | Risk-based hard stops |
| "One audit is enough." | Cloud drift and ephemeral workloads | Event-driven continuous assurance |
| "Fixing IaC suffices, skip retest." | Deployed state may diverge | Post-deploy effective tests |
| "Staging PASS means production PASS." | Configs/roles/regions differ | Scoped transfer of evidence |
| "Old screenshot remains valid within 24h." | Change events can invalidate immediately | Event-triggered invalidation |
| "Unknown source gets temporary PASS." | Zero evidence | INCONCLUSIVE and finding |

## 31. Cloud Security Assurance Implementation Checklist

### 31.1. Governance and Scope

- [ ] Security objectives, business risks, and applicable obligations are clear.
- [ ] Cloud provider/service models and shared responsibility are mapped.
- [ ] Resource/control owners and assessors/reviewers are identified.
- [ ] Organizations, accounts, projects, subscriptions, and regions are fully in scope.
- [ ] Asset inventory, CMDB, IaC, deployed workloads, and source health reconcile.
- [ ] Data classification, service criticality, exposure, and tenant boundaries are clear.
- [ ] Policy/control catalog has versions, requirements, and applicability.
- [ ] Provider/inherited evidence matches service, region, period, and CUECs.
- [ ] Shadow accounts/unknown resources are managed as coverage gaps.

### 31.2. Technical Verification

- [ ] IAM, federation, privileged access, and service roles have effective evidence.
- [ ] Public routes, network ingress/egress, and resource policies are verified.
- [ ] Storage/data encryption and KMS policies/key usage have evidence.
- [ ] Kubernetes/VM/serverless/managed services verified per exact responsibility.
- [ ] IaC policy-as-code is tested and not bypassed post-deploy.
- [ ] Artifact/image digests bind to actual runtime, not just CI.
- [ ] Logs/alerts/source health operate end-to-end.
- [ ] Backups/restores/DR have exercises with measured outcomes.
- [ ] Business object/tenant authorization is tested independently with synthetic fixtures.
- [ ] Negative/failure tests carry approvals/safety boundaries.

### 31.3. Evidence and Decisions

- [ ] Control evidence includes asset ID, requirement ID, timestamp, source, policy version.
- [ ] Effective config and operating evidence are distinguished.
- [ ] No-secret/no-PII evidence handling and retention comply with policy.
- [ ] Missing/stale/conflicting evidence never defaults to PASS.
- [ ] Exclusions and inherited controls have rationale and reviewers.
- [ ] Coverage has transparent numerators/denominators and metric definitions.
- [ ] Absolute critical risk gaps and unscanned assets are reported separately.
- [ ] Exceptions have risk owners, scope, expiry, and never increase technical PASS.
- [ ] Assessments state clear PASS/FAIL/INCONCLUSIVE and limitations.
- [ ] Reviewers/case history/evidence refs allow re-auditing.

### 31.4. Continuous Operations

- [ ] New accounts/regions/resources trigger onboarding and reassessment.
- [ ] IAM trust, policy, key, network, and storage public access changes trigger checks.
- [ ] Runtime image/function/worker changes trigger appropriate tests.
- [ ] Logging outages, drift, provider advisories, and incidents are detected.
- [ ] Findings have owners, risk priority, remediation, and retest deadlines.
- [ ] Patch/permission/data misconfiguration fixes are verified on actual state.
- [ ] Rollbacks/regressions can reopen findings and invalidate evidence.
- [ ] Restore/security exercises run per risk with concrete outcomes.
- [ ] Metrics never ignore UNKNOWN, incomplete inventory, or high-impact exceptions.
- [ ] Service/security/risk owners review critical gaps periodically and upon triggers.

## Key Takeaways

- **Cloud security assurance is a program verifying evidence that cloud controls meet security objectives within defined scope and timeframes**, not merely turning on posture tools.
- **Shared responsibility must map per service/control:** provider-operated evidence can be inherited conditionally; tenant configurations, identities, data, and applications still require customer assurance.
- **Control plane and data plane both matter:** IaC/config PASS does not automatically prove runtime behavior, while API denials do not guarantee privileged cloud roles cannot bypass controls.
- **Complete inventory of accounts/projects/regions/ephemeral resources** is prerequisite for a trustworthy denominator; missing telemetry, UNKNOWN, and stale observations never turn into PASS.
- Verify IAM, federation, networks, storage, KMS, workloads, supply chains, logging, backup/restore, and business authorization by **risk and trust boundaries**.
- **CSPM/CNAPP, provider audit reports, standards, and policy-as-code are evidence/reference sources**, never replacing actual-state verification and reviewer decisions.
- Evidence must bind **resource identity, requirement, policy, source, timestamp, effectiveness test, tool/version, reviewer, limitations**, and be protected from secret/PII leaks.
- Approved exceptions are risk-governance decisions within scope/timeframes, **never fixing technical controls**; remediation requires actual-state retesting.
- Clouds change rapidly, so assurance needs **continuous monitoring, change-triggered reassessment, drift detection, incident handoff, and recovery verification**.
- In **SECURITY_SECURITY_ASSURANCE**, maintain the chain **risk → objective → requirement → ownership → control → test → evidence → finding → remediation/retest → reassessment** to protect the cloud accountably and auditably.
