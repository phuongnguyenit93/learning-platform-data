# Platform Review

A development team prepares to release a new version of a document-processing SaaS platform on Kubernetes. Code reviews and API tests pass. Cloud dashboards show a healthy cluster, applications run full replicas, monitoring receives data, and CI/CD deployments are automated. Functionally, everything looks ready.

When the security assurance team conducts a **platform review**, they discover a service account authorized to read Secrets across unnecessary scope; a worker running a container image with unverified provenance; a network policy sitting in the repository yet unapplied to a new namespace; an emergency admin account with an untested revocation procedure; and no restore verification for the latest backup. These issues do not necessarily surface in unit tests or API DAST, yet they can substantially alter **confidence in the deployed system's security**.

**Platform review (platform security review / platform assurance review)** is the systematic examination of the **design, configuration, access privileges, security controls, runtime enforcement state, operational procedures, and evidence** of the platform hosting applications. The objective is not merely finding as many misconfigurations as possible, but determining **whether the platform satisfies in-scope security requirements; which evidence supports the conclusion; what gaps and residual risks remain; and who owns remediation**.

Within **SECURITY_SECURITY_ASSURANCE**, this lesson applies **evidence-based security assurance**: moving from risks, objectives, and security requirements to controls, verification methods, findings, remediation, and grounded decisions. A platform review may occur during architecture design, environment onboarding, pre-production readiness, post-incident review, periodic audits, or continuous assurance programs.

## 1. What Is the Platform Within Review Scope?

The **platform** is the layer providing capabilities for applications to be **built, deployed, executed, connected, stored, observed, administered, and recovered**. Depending on the system, it spans some or all of:

- Cloud accounts, organizations, projects/subscriptions, deployment regions, and networking.
- Virtual machines, operating systems, container hosts, and images.
- Kubernetes clusters, namespaces, admission controls, workload controllers, and service networking.
- Container registries, artifact repositories, build runners, CI/CD, and artifact signing/verification mechanisms.
- Identity providers, cloud IAM, Kubernetes RBAC, service accounts, and workload identities.
- Secret stores, certificate authorities, KMS, key/secret lifecycles.
- API gateways, ingress, load balancers, DNS, TLS/mTLS, proxies, firewalls, and egress.
- Databases, queues, object storage, caches, and managed services.
- Audit logging, metrics, tracing, alerting, SOC integrations, and incident-response workflows.
- Backups, restores, disaster recovery, configuration drift detection, and change management.

**Platform review does not mean only Kubernetes review.** Systems without containers still require OS, IAM, network, storage, and operational checks. A managed SaaS may forbid inspecting underlying hosts directly, yet customer-owned controls and provider evidence still require review.

### 1.1. How Platform Review Differs from Application Review

| Perspective | Application Security Review | Platform Security Review |
| --- | --- | --- |
| **Target** | Business logic, APIs, data handling, sessions, authorization | Hosting infrastructure, identities, policies, configuration, operations |
| **Risk example** | User B reads tenant A's documents | Worker identity has permission to access more buckets than needed |
| **Evidence sources** | Code review, SAST/DAST, API testing, threat models | IaC, runtime configs, IAM graphs, audit logs, verification tests |
| **Control example** | Object-level authorization checks | Network segmentation, runtime isolation, least-privilege workload identity |
| **Limitation** | Does not prove the platform lacks excessive privileges | Does not prove per-document authorization logic is bug-free |

Both layers complement each other. **A well-hardened platform can still harbor IDOR/BOLA**; conversely, secure application code cannot compensate for a CI token able to deploy unchecked to production or a publicly exposed sensitive storage bucket.

### 1.2. Platform Review Differs from a Simple Audit Checklist

Checklists help prevent omissions, yet a quality review must answer:

1. **Which risk does the control mitigate?**
2. **Which assets, environments, and data flows does it cover?**
3. **Do desired and actual configurations match?**
4. **Does the control genuinely enforce when triggered by a threat scenario?**
5. **What evidence is trustworthy enough to confirm that?**
6. **If insufficient, is the verdict FAIL, UNKNOWN, or an approved exception?**

A flag like `enabled=true` is only **part of the evidence**. It might apply to only one region, exclude new workloads, or remain untested under failure conditions.

## 2. Principles of Platform Assurance

- **Risk-driven:** select checks from assets, threat models, incidents, and requirements.
- **Scope-aware:** never extrapolate conclusions beyond the evaluated environments, accounts, clusters, and timestamps.
- **Shared responsibility:** know who controls each layer, especially in managed cloud services.
- **Least privilege:** every control-plane or data-plane permission needs justification and bounds.
- **Defense in depth:** avoid relying on a single control to protect every boundary.
- **Effective-state verification:** verify running state, not merely manifests.
- **Positive and negative testing:** prove legitimate paths work and prohibited paths are blocked.
- **Fail visibly:** failed scans/tests, missing logs, or absent evidence never default to PASS.
- **Traceability:** connect findings to requirements, owners, artifacts/configs, and retests.
- **Continuous reassessment:** monitor drift and re-evaluate when architecture, permissions, or threats change.

### 2.1. Distinguishing Degrees of Certainty

| Level | Question | Example |
| --- | --- | --- |
| **Designed** | Did the security design specify the control? | Diagram mandates database accepts connections only from API |
| **Declared** | Is the control declared in source/policy? | NetworkPolicy file exists in Git |
| **Deployed** | Is the artifact/policy applied to the right environment? | NetworkPolicy object exists in production namespace |
| **Enforced** | Does runtime actually enforce it? | CNI supports and binds policy to selected Pods |
| **Verified** | Did tests confirm the intended behavior? | Unauthorized Pod fails to connect; valid Pod connects |
| **Monitored** | Are control changes and failures detected? | Drift alert has owner, history, and response |
| **Assured** | Does the evidence set support a bounded claim? | Review record and risk decision |

**Having a manifest** does not equal **an active control**; **passing tests** in staging does not prove production is equally protected. Reports must distinguish these levels.

## 3. Defining Review Scope and Targets

Before running tools, the review team must know **which assets are in scope, which actors use them, and which layers the organization controls**.

### 3.1. Dimensions of Scope

- **Environment:** development, test, staging, production, disaster recovery.
- **Cloud/account/project/subscription:** including auxiliary accounts, sandboxes, and management orgs.
- **Region/zone:** active, standby, backup, data residency.
- **Cluster/namespace/node pool:** including ephemeral workloads and shared systems.
- **Service/workload:** APIs, workers, batch jobs, admin tools, third-party connectors.
- **Data classification:** public, internal, confidential, regulated, or internal tiers.
- **Identity boundary:** human admins, CI/CD, service accounts, managed identities.
- **Control plane / data plane:** management resources vs. data-processing paths.
- **Release/configuration version:** commit, artifact digest, IaC version, and timestamp.
- **Provider/vendor responsibility:** which parts require supplier evidence instead of direct inspection.

If you check only the `document-api` namespace without inspecting runners authorized to deploy, conclusions cannot cover all paths that modify production.

### 3.2. Reference Inventory for a SaaS Platform

| Asset ID | Asset | Criticality | Owner | Boundaries of Concern |
| --- | --- | --- | --- | --- |
| `PLAT-ORG-01` | Cloud organization and production accounts | Very high | Cloud platform | Admin rights, auditing, policies |
| `PLAT-K8S-01` | Production Kubernetes cluster | Very high | Platform | Control plane, nodes, admission, RBAC |
| `PLAT-API-01` | Document API workloads | High | Service owner | Runtime identity, ingress, secrets |
| `PLAT-WRK-01` | Export workers and queues | High | Backend/platform | Authorization context, egress, data access |
| `PLAT-DATA-01` | Metadata DB, object storage, KMS | Very high | Data platform | Identity, encryption, backups |
| `PLAT-CI-01` | Build runners, registries, deploy identities | Very high | DevSecOps | Supply-chain integrity, release rights |
| `PLAT-OBS-01` | Log pipeline, SIEM, audit archive | High | SRE/SOC | Integrity, retention, visibility |
| `PLAT-REC-01` | Backup/restore and DR environment | Very high | SRE/BCP | Recovery, isolation, proof of restore |

This is a **sample inventory**, not data from a real system. Actual reviews must record resource IDs/cloud accounts, regions, owners, and verification sources.

### 3.3. A Single Source of Truth Is Rarely Enough

Organizations may track inventory via CMDBs, IaC, cloud resource inventories, Kubernetes APIs, and registries. Never trust a single list: manually created resources may be absent from IaC; deleted assets may linger in CMDBs; clusters continuously spawn nodes/Pods.

**Reconcile** sources and classify items as:
- Managed with an assigned owner.
- Discovered yet lacking an owner.
- Declared yet not deployed.
- Running yet absent from baseline.
- Decommissioned yet retaining permissions/tokens/backups.
- Third-party or shared services needing explicit responsibility mapping.

## 4. Architectural Boundaries and Platform Threat Model

A quality platform review starts from paths of **who can control whom**, **who can read/write which data**, and **how far a compromise of one component spreads**.

```mermaid
flowchart LR
    U["Users / tenants A-B"] --> EDGE["DNS / WAF / API Gateway"]
    EDGE --> API["Document API"]
    API --> DB[("Metadata DB")]
    API --> Q[("Export Queue")]
    Q --> WRK["Export Worker"]
    WRK --> STORE[("Object Storage")]
    API --> IDP["Identity Provider"]
    CI["CI/CD + Registry"] --> CL["Cluster Control Plane"]
    CL --> API
    CL --> WRK
    IAM["Cloud IAM / KMS"] --> CL
    IAM --> DB
    IAM --> STORE
    API --> LOG[("Audit / Logs")]
    WRK --> LOG
    CL --> LOG
    LOG --> SOC["SOC / IR"]
```

Arrows here form a **logical model requiring verification**, not a replacement for official network maps. Most critical are the trust boundaries:

1. **Internet → edge → workload:** untrusted input arrives.
2. **Tenant identity → business data:** object/tenant authorization decisions.
3. **Workload → cloud resources:** service identities, secrets, and IAM.
4. **Build/release → production runtime:** who can change code/configs.
5. **Human admin → control plane:** elevated privileges and accountability.
6. **Workload → external/vendor:** network egress and data protection.
7. **Platform → audit/archive:** evidence needing protection against tampering and loss.
8. **Production → backup/DR:** privilege blast radius and incident resilience.

### 4.1. Questions the Threat Model Must Answer

- If a Pod is compromised, to what extent can an attacker read Secrets, call the Kubernetes API, or access storage?
- Can a developer alter admission policies, image registries, release gates, or their own deploy permissions?
- Can a compromised admin account delete audit logs or backups before the SOC responds?
- If a node is compromised, can it access credentials of co-located workloads?
- Can a worker exfiltrate data to the Internet or unlisted vendors?
- Can a backup containing production data be copied into staging with weaker permissions?
- Are there undocumented administrative backdoors, break-glass paths, or emergency access channels?
- If the log pipeline dies, who knows and what compensating evidence exists?
- If the cloud provider or a region suffers an outage, how do data and permissions recover?

## 5. Shared Responsibility and Inherited Controls

On cloud or managed platforms, an organization **does not directly control every layer**. That does not remove assurance obligations; it shifts the required evidence types.

| Layer | What Provider Typically Owns | What Customer Typically Must Verify |
| --- | --- | --- |
| Physical datacenter | Physical security, facilities, base infrastructure | Contracts, attestations, scope, and validity period |
| Managed control plane | Operating the control-plane service per product | API access, exposed configurations, auditing, SLAs, and boundaries |
| Compute/nodes | Depends on IaaS/PaaS/managed nodes | OS images, patching, bootstrapping, workload permissions where owned |
| Kubernetes workloads | Scheduling/primitive capabilities | Pod security, RBAC, admission, networking, secrets, deployments |
| Managed database | DB infrastructure per shared responsibility | Auth, network exposure, encryption, auditing, backups, and DB privileges |
| Object storage | Service durability and select base controls | Bucket/container policies, data access, retention, keys, and public exposure |
| Identity integration | IdP platform capabilities | MFA, role mappings, accounts, lifecycle, and audit exports |
| Managed logging / backup | Collection/storage service features | Coverage, retention, access, recoverability, event verification |

An **inherited control** relies on evidence from a provider or another platform team. Record **provider name, asset/scope, specific control, evidence, effective dates, and uncovered responsibilities**. A provider's general certification does not prove the customer's IAM, tenant isolation, or app backups are configured properly.

## 6. Building a Risk-Based Control Baseline

Reviews need an **approved baseline**, not merely comparisons against platform defaults.

### 6.1. Minimum Control Domains to Consider

| Control Domain | Security Objective | Check Examples |
| --- | --- | --- |
| Governance and asset inventory | Every asset has an owner and control scope | Inventory, account/cluster ownership |
| Control-plane identity | Only authorized principals alter the platform | MFA, role mappings, break-glass, admin audits |
| Workload identity | Service permissions fit least-privilege needs | IAM policies, service account bindings |
| Compute/runtime hardening | Reduce privilege escalation and escape risks | OS baselines, container sandboxes, pod security |
| Network isolation | Constrain access paths and egress | Flow matrices, SG/ACLs, NetworkPolicy, proxies |
| Secrets/keys | Protect credential and key lifecycles | Secret stores, access audits, rotation |
| Supply chain | Deploy only valid-provenance/quality artifacts | Signed/provenanced builds, registry policies |
| Patch/vulnerability management | Reduce risk from outdated components | Inventories, scans, patch SLAs, retests |
| Logging/detection | Trace changes and suspected intrusions | Audits, delivery, alerts, retention |
| Data protection | Data and backups appropriately encrypted/authorized | IAM, KMS, storage access, privacy controls |
| Resilience/recovery | Recover from faults, compromise, or region loss | Backup restore drills, RPO/RTO evidence |
| Change/configuration management | Maintain baselines, detect drift | IaC plans, reviews, effective readback |
| Incident readiness | Stop, contain, investigate, and recover | Runbooks, drills, emergency credentials |

### 6.2. Tailoring Baselines by Asset and Criticality

Not every preview namespace needs identical controls to production holding sensitive data. Yet **non-production can still hold credentials, source code, or links to production**, so never blanket-classify it all as “low risk.”

Tiering can consider:
- Data classification and tenant scope.
- Internet exposure.
- Access to production control planes or deployment pipelines.
- Cross-service blast radius.
- Regulatory/contractual obligations.
- Sensitivity of artifacts, backups, and secrets.
- Impact of unavailability or data corruption.

### 6.3. Standards Are Inputs, Not Substitutes for System Conditions

CIS Benchmarks, vendor baselines, and control frameworks help structure checklists, yet require explicit version, profile, applicability, and exceptions. Generic guidance may not apply literally to a managed service; conversely, domain-specific threats like cross-tenant exports may be absent from generic hardening checklists.

**Never declare compliance solely from a high tool score** without scope, version, rule coverage, and remediation evidence.

## 7. Reviewing IAM and Privileged Access

**Identity and platform admin privileges** often carry a larger blast radius than a flaw in one endpoint.

### 7.1. Human Access

Evaluate:
- Joiner/mover/leaver account provisioning and revocation workflows;
- MFA / phishing-resistant authentication where policy requires;
- Role-based access and count of admin principals;
- Separation of log reading, deploying, editing policies, and managing keys;
- Just-in-time / just-enough access or privilege approvals where applicable;
- Break-glass accounts, usage criteria, credential custody, testing/revocation;
- Time-bounded, audited vendor/support admin access;
- Dormant accounts, shared accounts, and stale keys;
- Auditing of role/policy edits, failed logins, and sensitive access.

**An account with MFA** does not automatically enforce least privilege if its attached role remains overly broad.

### 7.2. Workload Identity

APIs, workers, queue consumers, CronJobs, and CI runners should not share a single high-privilege identity out of deployment convenience.

| Identity | Legitimate Need | Privileges to Question |
| --- | --- | --- |
| Document API | Read/write metadata within required scope | Managing entire cluster or deleting backups |
| Export worker | Pull jobs, read objects for export | Listing/downloading all buckets or editing IAM |
| CI build runner | Read source, build, push approved artifacts | Reading production secrets |
| Deployment controller | Deploy artifacts to target scope | Creating global admins or altering log archives |
| Observability collector | Read/ship required logs | Modifying workloads or deleting audit archives |
| Backup agent | Read/back up approved sources to backup store | Deleting all backups and retention locks |

### 7.3. Effective IAM Permissions Differ from Policy Files

An identity can derive permissions from:
- identity policies;
- resource policies;
- role/group memberships;
- trust/assume-role policies;
- permission boundaries or organization policies;
- temporary session privileges;
- Kubernetes RBAC;
- service-specific ACLs or database roles.

Evaluate the **effective access path**, not a single Terraform file. For instance, a bucket policy may grant access to an external principal even when internal identity policies look tight.

### 7.4. Positive and Negative Access Tests

Verify:
1. Valid service identity reads its granted test resource.
2. Same identity is denied access to out-of-scope resources.
3. Principal whose role was revoked loses access per policy and timing.
4. Non-admin users cannot alter security controls.
5. Break-glass usage generates audits and alerts as designed.

Never treat failures caused by expired secrets as proof of authorization; use **valid principals, real test resources, and working call paths**.

## 8. Reviewing Cloud and Kubernetes Control Planes

### 8.1. Cloud Organization / Account Guardrails

Key questions:
- Do all production accounts/projects/subscriptions have owners, policies, and auditing?
- Are guardrails enforced beyond individual baselines per provider capabilities?
- Is there a dedicated security account or centralized destination protecting logs and backups?
- How are new accounts onboarded into the baseline?
- Are there unintended public resources or unowned resources?
- Do changes to IAM, networking, logging, and KMS require review/auditing?
- Are service/region restriction policies applied where needed?
- Are break-glass and root-level permissions governed per threat model?

Organization-level guardrails reduce some risks, yet **you must verify accounts sit in the right org unit, policies apply properly, and check for exceptions**.

### 8.2. Kubernetes Control Plane and API Access

Review points:
- API endpoint exposure and administrative routes.
- Authentication, RBAC, `cluster-admin` memberships, and impersonation rights.
- Admission policies and enforcement configurations.
- Controller/operator permissions, especially cluster-scoped controllers.
- Audit logs, retention, and alerts on privileged changes.
- Network reachability from Pods/nodes to the API server.
- Version upgrade practices and handling unsupported versions.
- Backup/restore capabilities for critical cluster config and state.
- Governance of CRDs, webhooks, and third-party operators.

**Kubernetes RBAC does not automatically grant cloud IAM**, nor does cloud IAM represent all in-cluster permissions. Evaluate both and the workload identity bridge between them.

### 8.3. Pod Security Admission and Admission Policies

Pod Security Admission offers profiles/modes such as `privileged`, `baseline`, and `restricted` with Kubernetes-version-dependent semantics. Namespaces can configure `enforce`/`audit`/`warn`. Reviews must determine **which namespaces enforce which policies**, system exemptions, and whether alternate workload-creation paths exist outside scope.

Admission controls block certain risky Pod settings on create/update, but do not replace network segmentation, secret governance, runtime detection, or cloud permission limits.

### 8.4. Overly Broad RBAC Is a Critical Finding

For example, an app service account does not need `secrets.list` across a namespace, much less `cluster-admin`. Wildcard verbs/resources can create privilege escalation depending on context. Compare **effective permissions** against actual required API calls, including webhook and controller permissions.

Never fix production RBAC by stripping all permissions at once; inventory needs, roll out carefully, and run negative tests to avoid outages.

## 9. Reviewing Nodes, Host OS, and Container Runtimes

### 9.1. Host OS Baseline

A workload can be compromised via its host:
- OS/kernel and security patch status.
- SSH/remote admin, local accounts, sudo/privileged commands.
- Disk encryption, secure boot, or attestation as needed.
- File permissions, OS logging, and auditing.
- Host firewalls, listening ports, unnecessary services.
- Time synchronization and certificate trust stores.
- Vulnerability/EDR/runtime telemetry per environment.
- Node access to cloud metadata, instance profiles, and service endpoints.
- Node image rotation/replacement workflows and incompatible-node handling.

For managed nodes/services, responsibility and visibility may be limited; rely on provider assurances, customer-managed settings, and **tests at observable boundaries**.

### 9.2. Container Images

Reviews should separate:
- **Image provenance:** which build pipeline and source commit produced it?
- **Image integrity:** are digests or signatures verified?
- **Known vulnerabilities:** which packages/dependencies are affected and fixable?
- **Runtime configuration:** does the container run privileged, with sensitive mounts, or excess rights?
- **Registry permissions:** who can push, move tags, or delete artifacts?
- **Admission enforcement:** does the cluster block policy-violating images?

**An image scan showing “0 critical” does not prove absolute safety**, since advisories may lag, packages go unrecognized, or logic flaws fall outside scanner scope. Likewise, signatures confirm designed provenance/trust chains rather than bug-free code.

### 9.3. Example Hardened-Default Pod `securityContext`

The Kubernetes template below illustrates **some** guardrails for a Java application not needing Kubernetes API access. It is not automatically production-ready and must be tested against runtime, ports, storage, health probes, and cluster policies.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: document-api
  namespace: docs-test
spec:
  replicas: 2
  selector:
    matchLabels:
      app: document-api
  template:
    metadata:
      labels:
        app: document-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.test/document-api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "256Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: "128Mi"
```

**How to read this example:**
- `automountServiceAccountToken: false` helps when the workload never calls the Kubernetes API; if it needs the API, configure a scoped identity rather than toggling blindly.
- `runAsNonRoot` requires an image/process compatible with a non-root user; this example omits an explicit `runAsUser`.
- `RuntimeDefault` relies on container runtime and node support.
- `readOnlyRootFilesystem` requires separate temporary storage if the app writes files; here `/tmp` uses a size-capped `emptyDir`.
- `allowPrivilegeEscalation: false` and dropping capabilities curb some escalation paths; they do not replace Pod sandboxing and kernel patching.
- Resource limits are illustrative values needing real load profiling, not copy-paste defaults.
- The image digest is a **placeholder** requiring a valid digest; never rely on floating tags as proof an artifact stayed unchanged.
- Namespace/ServiceAccount, Pod Security policies, NetworkPolicies, secrets, probes, and deployments require further design.

### 9.4. Privileged Pods and Host Access

Settings like `privileged: true`, sensitive `hostPath`, `hostPID`, `hostNetwork`, host devices, or root containers may be required for certain system agents, yet need **owner, justification, scope, sandboxing, and review**. Never exempt every DaemonSet from baseline automatically just because “it is a platform agent.”

### 9.5. Runtime Isolation Is a Complementary Layer

Seccomp, Linux capabilities, LSMs (where supported), sandboxed runtimes, and dedicated node pools reduce blast radius. Yet a container-level control does not protect against overly broad cloud permissions or secrets mounted into the container.

## 10. Reviewing Kubernetes Workload Identities and Service Accounts

Workloads interact with the Kubernetes API, cloud storage, queues, or databases via different identities. Reviews must **trace the trust chain**:
1. Which Kubernetes ServiceAccount is assigned to the Pod?
2. Is a projected token/credential mounted?
3. Do token audience, expiration, and scope fit?
4. How is the cloud IAM role/managed identity bound?
5. Do resource policies and effective permissions exceed need?
6. If the Pod is compromised, where can its credentials be used?
7. How are tokens/keys/roles revoked or rotated?
8. How are privilege-usage events audited?

### 10.1. Do Not Share One Identity Across an Entire Namespace

If APIs and workers share a ServiceAccount authorized to read secrets and storage for all services, compromising one workload breaches multiple boundaries. Separate identities by task, restrict permissions, and verify with negative tests.

### 10.2. Cloud Permissions and Kubernetes Permissions Differ

A Pod with zero Kubernetes RBAC permissions can still reach cloud object storage via a node-level or workload identity if misconfigured. Conversely, a Kubernetes service account permitted to read secrets can harvest credentials and expand reach. Inspect **runtime metadata paths, token mounts, role bindings, and resource permissions**.

## 11. Reviewing Networking, Ingress, Egress, and Service Boundaries

### 11.1. Connectivity Baseline

A useful connectivity matrix:

| Source | Destination | Purpose | Controls to Assess |
| --- | --- | --- | --- |
| Internet | Public API Gateway | HTTPS ingress | TLS, WAF, gateway routing |
| Gateway | Document API | API traffic | Network rules, service identity |
| Document API | Metadata DB | Query metadata | Firewalls/SGs, DB identity |
| Document API | Export queue | Enqueue jobs | Broker ACLs, credentials, egress |
| Export worker | Object storage | Process authorized data | Workload IAM, private endpoints/egress |
| Export worker | Arbitrary Internet | No routine need | Egress default-deny/allowlist |
| CI runner | Production control plane | Deploy per policy | Identity, approvals, artifact trust |
| Admin workstation | Management endpoints | Operations | MFA, VPN/ZTNA/bastion, audit |

**Network controls are only one layer.** Letting the API reach the database does not prove queries enforce tenant filters; letting workers reach storage does not prove workers read only job-authorized objects.

### 11.2. Checking Effective Paths

- Does public ingress traverse mandatory gateways/WAFs?
- Do backends/origins expose alternate IPs/hostnames bypassing gateways?
- Do firewall/security group rules attach to the exact intended interfaces/resources?
- Are Kubernetes NetworkPolicies enforced by the CNI and selecting the right Pods?
- Is default-deny applied to both ingress **and** egress where required?
- Do NAT, proxies, VPNs, peering, or private endpoints create unintended paths?
- Do IPv6 paths diverge from IPv4 rules?
- Do DNS, TLS termination, or service meshes introduce bypasses?
- Are admin, metrics, debug, and cloud metadata ports exposed?

### 11.3. A NetworkPolicy Object Is Not Proof of Enforcement

Standard Kubernetes NetworkPolicy uses **additive allow rules**; once isolated in a direction, a Pod only sends/receives flows matched by allow rules. Creating the object does not prove CNI enforcement; host-networking or service-networking paths may behave differently by platform.

Inspect **Pod selectors, namespace selectors, ingress/egress isolation, CNI capabilities, and positive/negative connectivity tests**. If the target service is down, a connection timeout from an unauthorized Pod does not prove policy blocked it.

### 11.4. Egress and SSRF

Workers or APIs handling untrusted URLs may attempt connections to internal services, metadata endpoints, or the Internet. Egress reviews must examine allowed destinations, DNS/proxy/NAT, redirect handling, private endpoints, logging, and workload permissions. Never treat “Pod lacks a public IP” as proof it cannot make outbound connections.

## 12. Reviewing Secrets, Key Management, and Certificates

### 12.1. Secret Inventory

Inventory should cover:
- Cloud API credentials and service principals.
- Database users/passwords.
- JWT signing keys and session secrets.
- TLS/mTLS private keys and trust roots.
- Encryption keys/KMS grants.
- Webhook signing secrets and vendor API tokens.
- Backup/DR credentials.
- CI/CD access tokens, deploy credentials, and registry tokens.

**Never read or export secret values to prove secrets are protected.** Assess permissions, origin, lifecycle, auditing, and redaction; when testing, use dummy credentials or authorized test identities.

### 12.2. Review Questions

1. Are secrets generated/provisioned by a controlled system or hard-coded?
2. Are they scoped per service/environment under least privilege?
3. Do they have expirations, rotation, or revocation paths?
4. Are they leaked into images, CI logs, Terraform state, crash dumps, or observability logs?
5. Can a workload read secrets belonging to another service?
6. Are KMS keys/grants subject to separation of duties, auditing, and lifecycle protection?
7. Is there a procedure for lost or suspected compromised keys?
8. Do secret backups/replications comply with data residency and retention?
9. Are expiring certificates and trust-root changes detected?
10. Is fail-safe behavior tested if the secret manager or KMS becomes unreachable?

### 12.3. Kubernetes Secrets Do Not Automatically Mean Complete Security

A Kubernetes Secret is a primitive for storing/injecting sensitive config into workloads; Base64 representation in manifests **is not encryption protecting confidentiality**. Evaluate control-plane encryption at rest, RBAC, admission, mounts/exposure, external-secret integrations, and auditing per deployment model.

In managed clusters, encryption configurability, KMS usage, and provider secret handling must be verified for the specific product in use.

### 12.4. Key Rotation/Revocation Is a Testable Action

A key-rotation plan on paper does not prove the system can rotate without data loss or retiring stale credentials on time. Test in an authorized environment with dummy data, checking authorization and recoverability. Keys needed to decrypt backups require aligned lifecycles so backups never become unrecoverable.

## 13. Reviewing the Supply Chain and CI/CD Platform

A platform can be compromised through its pipeline rather than user requests.

### 13.1. Paths That Modify Production

- Who can merge to protected branches?
- Who can edit CI/CD workflows or security gate rules?
- Do build runners execute untrusted code alongside production tokens?
- Are runners shared across projects of differing trust levels?
- Can artifacts be altered after passing tests?
- Does the registry govern pushes, deletes, tags, and retention?
- Is there evidence linking source commit → build → image digest → deploy?
- Does admission verify artifact source, policies, and provenance as designed?
- Who can deploy directly, bypassing pipelines?
- Are changes to secrets, deploy rights, and release approvals audited?

### 13.2. Build Provenance, Signing, and Vulnerability Scanning

Complementary controls:

| Control | What Does It Prove? | What It Does Not Prove Alone |
| --- | --- | --- |
| Source review / protected branches | Code changes followed review rules | Code is bug-free |
| Reproducible/build provenance | Source–builder–artifact link up to pipeline trust level | Builder uncompromised if trust model weak |
| Signing / signature verification | Artifact carries signature from accepted identity/key | Artifact has no vulnerabilities |
| SBOM / SCA | Components and known advisories observed | Vulnerable code path is actually reachable/exploitable |
| Image scanning | Select package/config findings | Business logic and runtime authorization |
| Admission policy | Blocks non-compliant artifacts/configs | All deploy paths covered if bypasses exist |
| Promotion by digest | Deployed item matches tested artifact | Runtime configuration hasn't drifted |

### 13.3. Never Let the Same PR Disable Its Own Gates

If a contributor can edit app code, tests, scanner configs, and `skip-security` rules without independent review where required, gates are easily bypassed. Inspect branch protection, gate-edit permissions, CI credential scoping, and emergency deploy paths.

An “emergency release” may follow a special approval workflow, yet needs an owner, rationale, expiration, and compensating validation; never treat emergencies as carte blanche to skip controls.

### 13.4. Managed Runners and Third-Party Actions

Build steps depend on runner images, plugins/actions, registries, package repos, and external services. Control sources, version/digest pinning where appropriate, token permissions, security updates, and data exposed to vendors. Never equate “pinned an action version” with complete supply-chain assurance.

## 14. Reviewing Vulnerability and Patch Posture

### 14.1. What to Evaluate

- Inventory of OSes, kernels, container base images, libraries, and managed service versions.
- End-of-life or unsupported components.
- Scanner coverage, signature/rule versions, and scan timestamps.
- Advisory severity and **business exploitability**.
- Owners, remediation SLAs, patches, mitigations, and exceptions.
- Ability to restart/recreate workloads after image/node updates.
- Verification of effective deployed versions post-patch.
- Regression tests for controls at risk of impact.
- Vulnerability backlog stratified by asset, privilege, and exposure.

### 14.2. A Zero-Finding Scan Report Does Not Mean a Clean System

Scanners may lack registry read access, scan only an old tag, or miss unrecognized packages. Inspect **targets, scope, scan completeness, artifact digests, exceptions, and deployment paths**.

### 14.3. Patch Management and Availability Must Be Evaluated Together

A kernel/node or cluster control-plane upgrade improves security yet can cause outages without capacity, drain policies, or compatibility tests. Reviews should require rollout plans, canaries where appropriate, rollback/roll-forward plans, and recovery tests.

For critical vulnerabilities, temporary containment may precede patching. Compensating controls must be tested and time-bounded; never call “mitigated” “verified fixed.”

## 15. Platform Logging, Detection, and Investigation Readiness

### 15.1. Log Sources

Review coverage of:
- Cloud IAM/management API and policy changes.
- Kubernetes audit/control-plane events.
- Node/OS security telemetry within organization-managed scope.
- Ingress, WAF, load balancer, flow/DNS/egress logs where needed.
- Workload authentication/authorization decisions.
- Object storage/database data access for sensitive data where required.
- CI/CD, registry, admission, and deployment changes.
- KMS/secret access, break-glass usage, and logging config changes.
- Backup/restore, deletion, and retention modifications.

### 15.2. End-to-End Log Pipeline

```mermaid
flowchart LR
    SRC["Cloud / cluster / workload events"] --> COL["Collector / sink"]
    COL --> BUF["Buffer + validation"]
    BUF --> SIEM[("SIEM / detection")]
    BUF --> ARC[("Protected archive")]
    SIEM --> SOC["SOC / IR"]
    BUF -. "health, drops, lag" .-> MON["Pipeline monitoring"]
    MON --> SOC
```

**Log statements in source code** do not prove events reach the archive. Emit intentional test events from sources and verify schema, delivery, latency, retention, and queryability.

### 15.3. Integrity, Retention, and Privacy

- Restrict audit log edit/delete rights, separated from workload admin rights where needed.
- Encrypt in transit and at rest; govern KMS and decryption rights.
- Enforce immutability/retention locks when policy demands, verifying actual mechanisms.
- Never log tokens, passwords, keys, or protected raw data.
- Set retention and data residency per applicable obligations; no fixed day count fits every log type.
- Enable SOC investigation without granting unneeded access to customer data.
- Detect halted log pipelines, changed sinks, or collectors missing on new nodes.

### 15.4. Detections Must Be Tested

An alert rule for IAM privilege escalation, network policy edits, or logging disablement holds value only when **event source, parser, detector, and responder delivery all work**. Trigger approved test events and verify alerts end-to-end; never deliberately break production controls to generate events.

## 16. Data Protection, Storage, and Backups

### 16.1. Platform Data Protection

- Storage buckets/databases are not public when requirements forbid it.
- IAM/database privileges are scoped to intended workloads and resources.
- Encryption at rest and in transit matches classification/threat model.
- KMS grants, rotation, and revocation capabilities are governed.
- Private endpoints and constrained network data paths are used where needed.
- Lifecycle/retention/deletion policies are defined.
- Replicas/copies/test fixtures never enter environments with weaker permissions.
- Logs/traces never leak customer data or tokens.
- Tenant separation pairs with application-level authorization.

### 16.2. Backup Existence Differs from Recoverability

A “backup succeeded” dashboard shows only that a backup job exited per its own criteria. **Restore assurance** requires:
1. Backup inventory by service/data classification.
2. Defined RPO and RTO per business requirements.
3. Protecting backups from unauthorized modification/deletion and credential compromise.
4. Availability of keys/secrets needed to restore.
5. Executing restore drills in an authorized, isolated environment.
6. Verifying data integrity and application startup.
7. Verifying access controls and auditing post-restore.
8. Recording outcomes, elapsed time, and limits relative to RPO/RTO.
9. Maintaining runbooks and designated restore operators/approvers.

Under ransomware threat models, evaluate **blast radius between production and backups**, backup-deletion permissions, immutability, and recovery workflows when the primary control plane is compromised.

### 16.3. Retention and Data Residency

If data residency or contracts restrict storage regions, include backups, log archives, and DR replicas in scope. Checking only primary database location does not ensure all copies comply.

## 17. Reliability and Security Resilience

**Platform assurance** treats availability as a security property, particularly for critical services.

### 17.1. Requirements to Verify

- Are single points of failure known and accepted?
- Does failover affect IAM, token validation, or logging?
- Do network policies remain active in standby regions/clusters?
- Do autoscaled nodes/Pods receive the same baseline and auditing as existing ones?
- Could certificate/KMS/IdP outages cause unintended fail-open behavior?
- Do quotas/resource limits prevent one tenant from exhausting shared resources?
- Can `PodDisruptionBudget`s and node maintenance execute within capacity?
- Can retries/queue redeliveries duplicate sensitive operations?
- Does DR restore proper roles, network restrictions, and secrets?
- Do incident runbooks define stop criteria, containment, and recovery paths?

### 17.2. “Fail-Safe” Must Balance Objectives

Not every control should fail-closed by halting the entire system on dependency failure. For example, a debug-log outage may be monitored and handled differently from an outage in mandatory auditing of critical admin actions. Decisions must stem from requirements, CIA risk, and impact mitigations.

### 17.3. Scoped Negative Tests

Use test environments to simulate collector outages, expired secrets, node restarts, or queue delays, verifying:
- Controls fail properly without leaking data.
- Critical requests/jobs report accurate states.
- No out-of-policy temporary permissions are opened.
- Audits/alerts remain sufficient for investigation.
- Recovery and cleanup succeed.

Chaos/failure tests require explicit approval; never run heavy loads or service-disrupting faults unapproved on production.

## 18. End-to-End Platform Review Workflow

```mermaid
flowchart TD
    A["Define goals + review authorization"] --> B["Inventory, scope, data classification"]
    B --> C["Threat model + control baseline"]
    C --> D["Design test/evidence plan"]
    D --> E["Review IaC, architecture, IAM, policies"]
    E --> F["Read effective runtime configuration"]
    F --> G["Positive + negative verification"]
    G --> H["Findings, risks, and coverage gaps"]
    H --> I{"Requirements proven?"}
    I -->|"Yes"| J["Scoped assurance decision"]
    I -->|"No or unclear"| K["Remediate / exception / add tests"]
    K --> F
    J --> L["Continuous drift + event-triggered reassessment"]
    L --> B
```

### Step 1 — Confirm Authorization and Review Boundaries

Read-only config reviews may carry different authorization than active network testing, IAM negative tests, fault injection, or restore drills. Require RoE/change windows for impactful checks; never use production credentials/secrets out of scope. Note any third-party systems needing separate approval.

### Step 2 — Lock Scope, Versions, and Owners

List cloud accounts, regions, clusters, namespaces, workloads, build pipelines, data resources, and DR. Pin source commits, artifact digests, IaC revisions, and snapshot timestamps.

### Step 3 — Understand Architecture and Trust Boundaries

Map administrative, data, deployment, secret, logging, and backup paths. Flag high-impact assets, especially cross-tenant workloads, CI runners, and KMS.

### Step 4 — Establish Baseline and Review Plan

Select requirements and controls to verify, validation methods, test IDs, and owners. Distinguish provider-inherited controls from directly managed controls.

### Step 5 — Review Design and Declared Configuration

Inspect architecture/IaC/policies in scope for wildcard permissions, public ingress, untrusted images, missing admission/NetworkPolicies, unclear retention/backups, exposed secrets, and expired exceptions.

### Step 6 — Collect Effective-State Evidence

Fetch live state from cloud/cluster APIs using least-privilege read access whenever possible. Compare effective policies, resource attachments, running workloads, identities, routes, and component versions.

### Step 7 — Verify Behavior

Run safe tests with positive/negative controls: e.g., service A reads bucket A yet fails on bucket B; admin test role performs approved actions while non-admin fails to edit policies; canary log reaches archive; restore completes cleanly.

### Step 8 — Triage and Assess Impact

Link findings to risk scenarios and security requirements. Separate:
- Confirmed misconfigurations.
- Controls declared correctly yet inactive in runtime.
- Unexecuted scans/tests or insufficient evidence.
- Substantiated false positives.
- Authorized accepted risks with expiry and compensating controls.
- Inherited controls needing third-party evidence.

### Step 9 — Fix, Re-Verify, Decide Release

Never close findings solely on PR merge. Reconcile **deployment/effective config**, retest in scope, document residual risk, and issue `PASS`/`BLOCK`/`NEEDS_REVIEW`/`CONDITIONAL` per policy.

### Step 10 — Hand Off to Continuous Assurance

Operationalize valuable rules and tests into CI, admission, and drift monitoring. Whenever architecture, providers, cluster versions, permissions, or data classification change, re-evaluate affected claims.

## 19. Collecting Evidence Without Introducing New Risk

### 19.1. Prefer Read-Only Snapshots

In many cases, reviewers can use read-only access to inspect:
- IAM roles/bindings/policies;
- Kubernetes Deployments/Pods/namespaces/NetworkPolicies/RBAC;
- Cloud security groups/routes/logging settings;
- Registry artifact digests/signatures;
- KMS key policies and secret metadata (never secret values);
- Backup inventories and restore test history;
- Pipeline/workflow permissions;
- Config change/audit logs.

Never share raw credentials, customer data contents, or key material in reports.

### 19.2. Example Observation Commands in an Authorized Namespace

These commands are **illustrative only** for an authorized Kubernetes environment. Do not run them automatically against user clusters in this lesson.

```bash
# Inventory workloads and namespaces within authorized scope.
kubectl -n docs-test get deployments,pods,serviceaccounts

# View network policies and inspect active policy details in namespace.
kubectl -n docs-test get networkpolicies
kubectl -n docs-test describe networkpolicy

# Check permissions for a test service account in the namespace.
# Output depends on the caller's impersonation rights.
kubectl auth can-i get secrets \
  --as=system:serviceaccount:docs-test:document-api \
  -n docs-test

# Inspect pod security contexts and applied configuration.
kubectl -n docs-test get deployment document-api -o yaml
```

**Limitations:**
- `can-i` queries authorization under the current context; it does not replace testing full privileges or cloud IAM paths.
- Without impersonation permissions, results are unusable for assessing the target service account.
- YAML manifests may contain environment values or secret references; protect outputs before archiving as evidence.
- Policy presence does not prove enforcement; test actual network paths when authorized.
- API snapshots do not replace logs/traces and workload behavioral results.

### 19.3. Impactful Tests Require Approval

Actions such as rotating secrets, running restores, modifying roles, applying deny rules, or testing failover can disrupt services. They require a test plan, maintenance window, approver, stop conditions, and cleanup. In production, follow risk-policy-approved methods; never break controls out of scope to test them.

## 20. Designing Positive and Negative Verification

### 20.1. Example Test Matrix

| Test ID | Objective | Positive Control | Negative Control |
| --- | --- | --- | --- |
| `PTF-IAM-01` | Workload least privilege | API reads authorized test metadata DB | API cannot read out-of-scope secrets/backups |
| `PTF-NET-02` | Network segmentation | Gateway connects to API on valid port | Untrusted Pod cannot connect to backend API |
| `PTF-IMG-03` | Artifact trust | Valid provenance/digest image deploys | Non-compliant image blocked in test |
| `PTF-POD-04` | Pod security guardrail | Valid non-root workload runs | Unapproved privileged config denied |
| `PTF-LOG-05` | Auditability | Test event arrives in archive | Unauthorized identity cannot delete/read archive |
| `PTF-KEY-06` | Secret/key access | Workload reads its assigned secret | Another role cannot read that secret |
| `PTF-BKP-07` | Recoverability | Restore drill succeeds in isolated env | Unauthorized identity cannot delete backups |
| `PTF-CI-08` | Release gate | Digest-verified artifact promotes | Policy bypass in test branch rejected |
| `PTF-DRIFT-09` | Detect config drift | Drift test logged and alerted | Unauthorized change never silently passes |

High-risk tests must use test environments. For production, replace state-altering negative tests with **evidence from an equivalent test environment + read-only effective verification**, explicitly stating the inference limits.

### 20.2. Separating Security Failure from Environment Failure

If a DB connection fails because the DB is stopped, you cannot conclude the firewall properly denied it. If a log test yields no events because the collector is broken, never infer no dangerous action occurred. Test suites must log **preconditions, source/destination, principal, artifact/config, timestamp, error conditions, and verification method**.

### 20.3. Scanning Tools Are Insufficient If They Only Score

A posture scanner can flag wildcard IAM or exposed ports, yet cannot by itself prove:
- Sensitive resources sit inside scan scope.
- All paths are properly blocked.
- Logging/detection pipelines work.
- Application-level tenant authorization is sound.
- Backups can restore.
- Risk acceptances and exceptions are valid.

**Tool output is an evidence candidate, not the entire assurance argument.**

## 21. Sample Platform Review Finding

A finding should enable remediators to fix **the exact control** and reviewers to re-verify.

### 21.1. Example `PLAT-FIND-014`

**Title:** Export worker has storage access permissions exceeding operational need.

**Assets:** `PLAT-WRK-01` and `PLAT-DATA-01` within defined production scope.

**Security requirement:** `SR-PLAT-IAM-03` — workloads hold permissions only on resources needed for their task and cannot access out-of-scope data stores.

**Expected control:** worker identity accesses only approved objects/buckets per design; holds no KMS/backup administration rights outside its task.

**Observed evidence:** runtime identity bindings and resource policies show permissions broader than baseline; an authorized check using a test identity confirmed access to an out-of-scope test resource.

**Risk:** if the worker is compromised, data access can exceed task boundaries. Actual risk depends on data sensitivity, networking, resource policies, and compensating controls.

**Remediation:** narrow IAM policies, separate identities if needed, review storage-side policies, and roll out cleanly.

**Verification:** positive test allows valid workload export; negative test denies out-of-scope resources; audit and runtime policy snapshots taken post-change.

**Closure:** confirm only once config is active in the target environment with passing tests/evidence. If full remediation is blocked, document a time-bounded risk exception with an owner.

### 21.2. Minimum Required Fields

| Field | Purpose |
| --- | --- |
| Finding ID and requirement ID | Traceability |
| Asset/region/cluster/release | Scope |
| Risk scenario and impact | Why it matters |
| Intended control | Benchmark for comparison |
| Actual/effective condition | Grounded deviation |
| Evidence references | Re-verifiable proof |
| Confidence and limitations | Degree of certainty |
| Risk rating and owner | Prioritization decisions |
| Fix/mitigation | Action |
| Due date / exception | Time governance |
| Retest/verification result | Closure condition |
| Residual risk | Unmet remainder |

Never write only “CIS fail” without naming the resource, expected state, observed state, and impact.

## 22. Risk, Prioritization, and Exceptions

### 22.1. Technical Severity Differs from Business Risk

A wildcard IAM permission can be severe on an Internet-facing workload holding sensitive data, yet prioritized differently inside a fully isolated sandbox. However, **a sandbox with a path to CI secrets or production still carries a large blast radius**. Assess real permission paths and isolation trustworthiness.

### 22.2. Scoped Risk Acceptance

An exception for a control should record:
- Specific asset, environment, account/cluster, and rule;
- Technical/business justification and threat scenario;
- Owner and authorized approver;
- Compensating controls and evidence;
- Effective date, expiration date, and review triggers;
- Remediation/exit plan;
- Monitoring while unremediated;
- Limitations imposed on assurance claims.

**Accepted risk does not turn a finding into fixed.** Dashboards must not hide assets operating under expired exceptions.

### 22.3. Prioritize by Attack Path, Not Finding Count

One service account able to edit Deployments, read production secrets, and delete audit logs outweighs ten findings about inconsistent resource labels. Prioritize by confidentiality, integrity, availability, exposure, exploitability, detectability, and recoverability.

## 23. Sample Platform Review Record

The YAML template below is a **teaching schema**, not a mandatory tool format, and **does not prove a review actually occurred**. Replace placeholder values with verified evidence.

```yaml
platform_assurance_review:
  review_id: "PLAT-REVIEW-<id>"
  service: "SECURITY_SECURITY_ASSURANCE"
  subject: "document-platform"
  review_type: "<pre-release|periodic|post-change|incident-followup>"
  performed_at: "<UTC-timestamp>"

  scope:
    environments: ["production"]
    cloud_accounts_or_projects: ["<approved-scope>"]
    regions: ["<approved-regions>"]
    clusters: ["<cluster-id>"]
    namespaces: ["document-api", "export-worker"]
    workloads: ["<workload-references>"]
    artifact_digests: ["sha256:<release-artifact>"]
    excluded_assets:
      - asset: "<out-of-scope>"
        reason: "<reason-and-owner>"

  context:
    asset_inventory_ref: "<inventory-snapshot>"
    architecture_ref: "<dataflow-and-trust-boundaries>"
    risk_register_ref: "<risk-register>"
    requirements_ref: "<security-requirements>"
    shared_responsibility_ref: "<responsibility-matrix>"

  baseline:
    version: "<approved-baseline>"
    sources:
      - "<internal-platform-policy>"
      - "<applicable-vendor-baseline>"
    owner: "<platform-security-owner>"

  configuration_evidence:
    iac_commit: "<git-commit>"
    plan_review_ref: "<iac-plan-and-approval>"
    cloud_effective_state_ref: "<cloud-api-snapshot>"
    kubernetes_effective_state_ref: "<cluster-snapshot>"
    iam_effective_permissions_ref: "<iam-review>"
    image_provenance_ref: "<build-provenance>"

  verification:
    test_plan_ref: "<approved-verification-plan>"
    positive_tests: ["PTF-IAM-01", "PTF-NET-02"]
    negative_tests: ["PTF-POD-04", "PTF-LOG-05"]
    results_ref: "<test-results>"
    log_delivery_ref: "<audit-canary-evidence>"
    backup_restore_ref: "<restore-drill-result>"
    coverage_gaps: ["<unknown-or-untested-path>"]

  findings:
    confirmed_open: ["<finding-id>"]
    remediation_in_progress: ["<finding-id>"]
    verified_fixed: ["<finding-id>"]
    approved_exceptions: ["<exception-id>"]
    untriaged: ["<finding-id>"]

  monitoring:
    drift_detection_ref: "<config-monitoring>"
    audit_health_ref: "<logging-health>"
    recheck_triggers:
      - "iam-policy-change"
      - "cluster-upgrade"
      - "network-change"
      - "new-production-account"
      - "security-incident"

  assurance_decision:
    outcome: "<pass|block|needs-review|conditional>"
    claims_supported: ["CLM-PLAT-01"]
    reviewer: "<authorized-reviewer>"
    decided_at: "<UTC-timestamp>"
    limitations: ["<scope-and-evidence-limits>"]
    residual_risks: ["<risk-ids>"]
    next_review_trigger: "<event-or-schedule>"
```

### 23.1. Why Are Snapshots and Timestamps Required?

Platforms change continuously. An IAM role binding, node image, or Kubernetes NetworkPolicy can change right after a review. Evidence must therefore carry **timestamps, environments, resource identifiers, config/version, collector permissions, and data source**.

### 23.2. Queryable Evidence Is Not Immutable Evidence

A dashboard URL may point to shifting live data or data pruned by retention. Archive properly governed report snapshots/manifests rather than relying on an unreproducible link. When logs contain sensitive data, protect and minimize rather than creating unauthorized copies.

## 24. Claim – Argument – Evidence for Platform Assurance

### 24.1. Bounded Claim

> **CLM-PLAT-01:** For the specified platform scope and release, mandatory security controls covering privileged access, workload isolation, network access, artifact integrity, secret handling, logging, and recovery were reviewed on effective configurations using approved verification checks; remaining deviations and limitations are documented and governed per risk policy.

This claim does **not** assert that every cloud resource, every attack path, or every application logic bug has been inspected.

### 24.2. Argument

1. Asset inventory, architecture, and data classification accurately represent scope.
2. Security requirements and control baseline are grounded in threats and risks.
3. Shared responsibilities for managed services are explicitly defined.
4. Critical configurations have owners, reviews, and versions.
5. Effective state matches baseline or carries explicit findings/exceptions.
6. IAM/workload/network/artifact/logging/recovery controls are appropriately tested.
7. Missing or uncertain checks are never labeled PASS.
8. Findings have remediation, retest, or time-bounded risk-owner acceptance.
9. Evidence binds to commits, artifacts/configs, environments, and timestamps.
10. Drift detection and reassessment triggers are active.

### 24.3. Evidence Matrix

| Evidence ID | Artifact | What Does It Support? | Limitation |
| --- | --- | --- | --- |
| `EV-PLAT-01` | Asset inventory and scope approval | Clear evaluation boundary | Inventory may not yet catch shadow resources |
| `EV-PLAT-02` | Threat model, requirements, control baseline | Rationale for checking these controls | Does not prove controls operate |
| `EV-PLAT-03` | IaC diffs, reviews, policy-as-code | Desired design/config is governed | Runtime may still drift |
| `EV-PLAT-04` | Cloud IAM/Kubernetes RBAC effective snapshots | Granted privileges at assessment time | Indirect permission paths may remain |
| `EV-PLAT-05` | Runtime/Pod/node admission evidence | Workload guardrails exist | Needs enforcement and exception checks |
| `EV-PLAT-06` | Network allowed/denied tests | Specific trust boundaries verified | Does not cover every route |
| `EV-PLAT-07` | Artifact provenance, registry/admission checks | Source–build–deploy and artifact policy | Does not prove code is bug-free |
| `EV-PLAT-08` | Secret/KMS access, rotation/drills | Lifecycle and permissions verified | Does not cover secrets outside inventory |
| `EV-PLAT-09` | Audit logging canary + access tests | Events arrive and evidence integrity holds in scope | Other event types may still be missing |
| `EV-PLAT-10` | Backup restore drills and DR tests | Recoverability under test conditions | Production RTO/RPO may differ |
| `EV-PLAT-11` | Findings, exceptions, and retests | Risks governed and remediated | Not proof every finding is closed |
| `EV-PLAT-12` | Release manifest + runtime deployment snapshot | Review binds to exact release/environment | Must watch post-review config changes |

### 24.4. Traceability to the Assurance Decision

```mermaid
flowchart LR
    O["Security objective"] --> R["Threat / risk"]
    R --> SR["Security requirement"]
    SR --> C["Platform control"]
    C --> B["Approved baseline + IaC"]
    B --> E["Effective runtime configuration"]
    E --> T["Positive / negative validation"]
    T --> EV["Evidence + coverage"]
    EV --> F["Finding / remediation / exception"]
    F --> D["Scoped assurance decision"]
    D --> M["Drift / change-triggered reassessment"]
    M --> E
```

**Claims must never exceed their evidence.** If only staging was tested, write staging; if failover region restores went untested, log a gap; if tenant isolation was verified only at the gateway, do not infer workers and storage are comprehensively protected.

## 25. Continuous Platform Assurance and Configuration Drift

A point-in-time review assesses state at a specific moment. A **continuous assurance** program must detect **when prior conclusions no longer hold**.

### 25.1. Reassessment Triggers

- New cloud account/project, cluster, node pool, or namespace created.
- Changes to privileged IAM roles, Kubernetes RBAC, or service accounts.
- New ingress/egress, peering, or private endpoints opened.
- Changes to identity providers, secret/KMS policies, or trust roots.
- Upgrades to Kubernetes, container runtimes, OSes, or managed databases.
- Changes to build pipelines, registries, admission, or artifact signing.
- Changes to logging destinations, retention, or SIEM parsers.
- Changes to backup/DR topology or data residency.
- Changes to data classification, tenant boundaries, or business architecture.
- Newly disclosed vulnerabilities affecting the platform.
- Incidents, near misses, or recurring findings.
- Expired exceptions or failed compensating controls.

### 25.2. Monitoring Layers

| Layer | What Can It Detect? | Limitations |
| --- | --- | --- |
| IaC plan/policy checks | Dangerous rules pre-deployment | Misses manual edits outside pipelines |
| Admission policies | Non-compliant workloads/configs at creation | Does not replace all runtime behavior checks |
| Cloud config inventory | Security group/IAM/storage drift | May lag or miss uncovered accounts |
| Runtime posture scans | Node/Pod/image/control state | Depends on scanner permissions and coverage |
| Audit/security detections | Privilege changes or suspicious actions | Depends on log delivery and rules |
| Active verification canaries | Specific allowed/denied paths | Covers only scripted test scenarios |
| Backup/restore drills | Proven recoverability | Does not cover every disaster scenario |
| Human reviews | Context, architecture, and exceptions | Resource-intensive; needs periodic refresh |

### 25.3. Drift Triage Must Consider Availability

An overly broad security group might stem from temporary debugging or an approved incident fix. Never auto-delete drift blindly, especially in management networks or recovery systems. Check change records, owner, risk, duration, and rollout/rollback plans; then verify effective behavior.

## 26. Release Gates for Platform Review

Platform assessments can participate in release decisions, particularly when deploying to **new environments** or altering permissions, infrastructure, and data planes.

| Condition | Illustrative Action |
| --- | --- |
| Mandatory controls verified with zero blocking findings | May `PASS` for platform criteria |
| Unaddressed IAM escalation path or high-risk exposure | `BLOCK` per policy |
| Scanner failed, missing account/cluster scope, or effective state unchecked | `INCOMPLETE / NEEDS_REVIEW` |
| Mandatory backup restore test not run | Do not assume recoverability passes |
| Approved emergency exception with valid expiry and compensating controls | `CONDITIONAL` if policy allows |
| Artifact or environment differs from verified version | Re-verify affected portions |
| Logging evidence lost or unqueryable | Flag review gap; never infer unlogged paths are safe |

**A release gate does not mean the whole system is secure**: application controls, business logic, privacy, operational procedures, and unknown risks still remain. Platform gates verify the specific requirements they are designed to assess.

### 26.1. Do Not Cosmeticize PASS Rates

If 99 controls pass yet the single failing control allows editing global IAM or deleting the audit archive, a 99% average cannot justify approving release by default. Decisions must weigh **risk-weighted requirements, blocking conditions, and residual risk**, not simply count green checks.

### 26.2. Distinguish Release Gates from Remediation SLAs

A finding whose remediation SLA has not yet expired can still **block release** if it violates a mandatory launch requirement. Conversely, an authorized exception may permit conditional release without relabeling the finding “fixed” or “passed.”

## 27. Metrics for a Platform Review Program

| Metric | What We Want to Know | What Must Not Be Inferred |
| --- | --- | --- |
| **Critical asset inventory coverage** | Do critical assets have owners and baselines? | Inventory may still miss shadow resources |
| **Effective control verification coverage** | How many controls have runtime evidence? | Having YAML does not equal enforcement |
| **High-risk negative-test coverage** | Which trust boundaries were tested for denial? | Failures may stem from downed test environments |
| **Excess privilege exposure** | How many identities exceed least privilege? | Must factor effective permissions and use cases |
| **Unsupported component count** | Which nodes/images/managed versions are EOL? | Scanner version coverage may lag |
| **Drift age / remediation time** | How long does drift persist? | Detection time differs from start time |
| **Expired exception count** | Are temporary exemptions overdue? | Even valid exceptions still carry risk |
| **Artifact provenance enforcement** | Which releases hold full verification chains? | Signed does not mean secure |
| **Audit coverage/health** | Do required logs reach sinks and remain queryable? | High log volume does not prove completeness |
| **Restore success + measured recovery** | Can we recover under drill scenarios? | One drill does not cover every failure mode |
| **Finding recurrence** | Do fixed issues reappear after changes? | Requires finding/root-cause mapping |
| **Evidence freshness** | Do snapshots/tests still match current versions? | Stale results do not stay valid automatically |
| **Platform control-plane admin changes** | Are privileged edits reviewed and audited? | Low change counts do not mean low risk |

A credible dashboard presents **coverage, freshness, gaps, exceptions, and confidence** alongside PASS/FAIL counts.

## 28. Roles and Responsibilities

| Role | Scope of Responsibility | Evidence Examples |
| --- | --- | --- |
| **Platform owner** | Baselines, architecture, core platform services | Design reviews, control matrices |
| **Cloud/IAM team** | Accounts, policies, privileged identities, networking | Cloud API snapshots, IAM reviews |
| **Kubernetes/infra team** | Clusters, nodes, admission, CNI, workload configs | Policies, runtime snapshots |
| **DevSecOps/supply-chain owner** | Build runners, registries, artifact provenance, release gates | CI runs, SBOMs, digests, admission |
| **Application/service owner** | Workload requirements and security regression tests | API tests, resource dependencies |
| **Security engineering** | Threat models, control verification, risk triage | Findings, verification plans |
| **SRE/Operations** | Availability, logs, incidents, backup/restore, drift | Metrics, restore drills, runbooks |
| **Privacy/data owner** | Data classification, residency, retention, tenant isolation duties | Data protection reviews |
| **Risk owner** | Authorized risk-acceptance decisions | Exceptions and deadlines |
| **Assurance/audit reviewer** | Inspects claims, arguments, evidence, and limitations | Assurance decisions |

One group may hold multiple roles, yet authority to **modify controls, approve exceptions, and self-certify remediation** must be governed proportionately to risk; never assume one person can approve every sensitive change.

## 29. Common Anti-Patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “Kubernetes runs fine, so platform is secure” | Availability does not prove confidentiality/integrity | Review controls and behavior |
| Reading only IaC without checking runtime | Drift and manual changes go unseen | Effective readback |
| Seeing a policy object and assuming enforcement | CNI/admission may not enforce | Validate engine and run negative tests |
| Scanning only one cluster/region | Misses secondary scopes or DR | Inventory/review across full scope |
| Sharing one admin/service identity across workloads | Huge blast radius | Least privilege and separate identities |
| Letting developers disable gates unreviewed | Control bypass | Protected policies and approvals |
| Pinning image tags without digests | Silent artifact swaps go unnoticed | Provenance + digest verification |
| Treating signed images as “CVE-free” | Confuses origin with safety | SCA/SAST/runtime reviews |
| Assuming private subnets cannot egress | NAT/proxies/peering can expose paths | Effective path verification |
| Testing only blocked connections | Downed services cause false passes | Positive + negative controls |
| Trusting mTLS to fix data authorization bugs | Service identity is not business authorization | Object/tenant tests |
| Pasting secrets into review evidence | Creates credential-leak risk | Metadata-based checks/redaction |
| Backup success without restore tests | Recovery may fail | Restore drills with documented outcomes |
| Audit logging without canaries | Broken pipelines go unseen | End-to-end logging verification |
| Disabling detections to cut alerts unreviewed | Blind spots | Documented tuning and acceptance |
| Scan report “0 findings” = all controls pass | Unclear coverage and false negatives | Scoped claims |
| Changing rules without regression tests | Baseline drift and new blind spots | Versioned rule tests |
| Opening “temporary” exceptions with no expiry | Vulnerabilities persist indefinitely | Owner/expiry/compensating controls |
| Closing findings when PRs merge | Runtime may remain unfixed | Verify deployed state/retest |
| Auto-remediating production without impact assessment | Can trigger outages | Safe rollouts/guardrails |
| Ignoring inherited controls | Assumes provider owns everything | Shared-responsibility evidence |
| Reviewing once and never updating | Conclusions go stale | Change-triggered reassessment |

## 30. Platform Review Checklist

- [ ] Authorization, scope, timeframe, owners, and review objectives are defined.
- [ ] Inventory covers in-scope cloud accounts/projects, regions, clusters, namespaces, workloads, and DR.
- [ ] Data classification, critical assets, and trust boundaries are established.
- [ ] Shared responsibility and provider/vendor inherited controls are defined.
- [ ] Requirements and control baselines are versioned, owned, and approved.
- [ ] Designed, declared, deployed, enforced, verified, and monitored states are distinguished.
- [ ] Cloud org/account guardrails, admin access, MFA, and break-glass are reviewed.
- [ ] Effective IAM permissions for humans, workloads, CI, and service accounts are verified.
- [ ] Kubernetes RBAC, API access, and admission are evaluated per scope.
- [ ] Pod security, container capabilities, users, filesystems, and seccomp fit workloads.
- [ ] Nodes/OS/runtimes have patch posture, vulnerability coverage, and controlled image replacement.
- [ ] Artifacts have source/build provenance, registry permissions, and reliable versions/digests.
- [ ] CI/CD and release gates are protected against unauthorized bypass.
- [ ] Ingress, egress, NetworkPolicy/CNI, DNS/TLS, and control-plane routes are verified.
- [ ] Both IPv4 and IPv6 paths are checked where dual-stack exists.
- [ ] Secrets, KMS grants, certs, and service credentials have least privilege, lifecycles, and auditing.
- [ ] No secret values, raw tokens, or customer data appear in review evidence.
- [ ] Cloud, Kubernetes, application, and CI/CD logs cover in-scope threat scenarios.
- [ ] Canaries confirm logs reach sinks, are searchable, and are protected.
- [ ] Storage/database/network access, encryption, and backups match data classification.
- [ ] Restore drills, RPO/RTO, and post-restore permissions are verified.
- [ ] Critical working paths have positive tests.
- [ ] Prohibited paths have negative tests with valid preconditions.
- [ ] Error, `NOT_RUN`, and `INCONCLUSIVE` are never treated as `PASS`.
- [ ] IaC/policy-as-code/scan results bind to config versions and effective runtime state.
- [ ] Findings include risk/requirement, owner, evidence, remediation, and retest results.
- [ ] Risk exceptions specify approver, expiry, compensating controls, and residual risk.
- [ ] Drift detection, audit events, and reassessment triggers are active.
- [ ] Release decisions bind to exact source/artifact/config/environment and timestamp.
- [ ] Assurance claims stay within evidence bounds; unverified areas are disclosed.
- [ ] Post-review owners, deadlines, rechecks, and incident-response readiness are handed off.

## 31. Applied Scenarios

### Scenario A — Non-Root Pod Yet Overly Broad Cloud Permissions

An API Pod runs non-root, drops capabilities, and enforces seccomp `RuntimeDefault`. However, its workload identity can delete all objects in a shared bucket. Can least privilege be declared satisfied?

**No.** Pod security mitigates only certain runtime risks. Cloud IAM/resource permissions form a separate boundary. Narrow the identity, inspect effective access, and run positive/negative tests with authorized test objects.

### Scenario B — Deployed NetworkPolicy Fails to Block

A NetworkPolicy declares default-deny in a test namespace, yet an unauthorized Pod still reaches the DB. Can the review mark PASS because the YAML is valid?

**No.** Check CNI enforcement, Pod/namespace selectors, directions, other allow rules, and the datapath. Valid YAML does not prove actual network conditions.

### Scenario C — Signed Image Yet Vulnerable Dependency

A registry permits deploying an image with signature and provenance. SCA later flags a dependency advisory affecting the running version. Does the signature resolve the issue?

**No.** Signatures/provenance support integrity and origin, not absence of vulnerabilities. Triage the advisory, exposure, patch/mitigation, and retest on a new digest.

### Scenario D — Scanner Reports Zero Because It Could Not Scan

A cloud posture scanner lacks read access to a secondary account. The aggregate dashboard still displays 0 high findings. Can that account be marked compliant?

**No.** That is a coverage gap, not a clean result. Separate `NOT_SCANNED` from `PASS` and resolve permissions, inventory, or alternate evidence.

### Scenario E — Logs Lost While Application Stays Healthy

A log collector on one node pool fails after an upgrade. All API health checks stay green. Does platform assurance satisfy auditability?

**Insufficient.** Verify event sources, delivery paths, archive/searchability, and pipeline health alerts. Good availability does not prove complete audit logging.

### Scenario F — Daily Backups Yet Unrestorable

A service shows 30 days of succeeding backup jobs. During a restore drill, the required KMS key was revoked and data cannot decrypt. Is recoverability met?

**No.** Backup success does not equal restore assurance. Fix key lifecycle governance, re-run the restore drill, check data/identities, and update runbooks.

### Scenario G — Admin Action via Emergency Account

A break-glass account is used to alter production network policies. It requires MFA, yet generates no alert, lacks usage justification, and undergoes no post-event permission review. Is there an issue?

**Yes.** MFA does not replace accountability and emergency-privilege governance. Require audit events, reason/ticket tracking, notifications, and post-use review plus credential revocation/rotation per policy.

### Scenario H — Staging Checked, Production in Another Region

All tests pass in a staging cluster in region A. Production runs in region B with different IAM bindings and node images. Can staging results prove production fully passes?

**Not automatically.** Compare artifacts/configs/identities/regions and verify any controls that could diverge. Claims must state each evidence item's exact scope.

### Scenario I — CI Runner Holds Production Tokens

A PR from an untrusted source executes on a runner holding production deploy tokens. SAST gates still run fully. Is supply-chain assurance achieved?

**Not yet.** Inspect runner isolation, credential exposure, trigger conditions, token permissions, and branch protection. Scanning tools do not protect a pipeline from untrusted code.

### Scenario J — Service Account Holds Cross-Namespace Rights

A worker uses a dedicated Kubernetes ServiceAccount, yet a ClusterRoleBinding lets it read Secrets across multiple namespaces. Managers state “we separated service accounts.” Is that enough?

**No.** Separating identity names does not prove least-privilege permissions. Inspect effective RBAC, role bindings, cluster-wide rights, and linked cloud IAM.

### Scenario K — Full Internet Egress from Worker

An export worker sits in a private subnet with no public inbound listeners, yet reaches the Internet freely via NAT. Is network isolation complete?

**Incomplete.** Ingress and egress differ. Define approved destinations, egress controls, service identities, data flows, and run controlled denied-connection tests.

### Scenario L — 98% Pass Rate Across All Controls

A posture report shows 98% PASS and 2% FAIL. The failures involve permissions to delete the audit archive and public exposure of a sensitive bucket. Should release proceed based on the high percentage?

**Never use simple averages.** Those may be high-impact blocking conditions. Decide based on risk, mandatory requirements, compensating controls, exception authority, and concrete evidence.

### Scenario M — Drift Auto-Remediated Mid-Incident

While SREs mitigate a network outage, a drift controller automatically rolls back an approved temporary rule and breaks the recovery path. Should drift detection be disabled permanently?

**Not necessarily.** Improve change context, exception expirations, orchestration, and guardrails so automation recognizes authorized incident actions. Drift remediation must never compromise availability uncontrollably.

### Scenario N — Pod Receives Secret Directly in Environment

An app holds a third-party token in an environment variable. A reviewer requests switching to a file mount and declares the risk closed. Is that enough?

**No.** Check secret origin, provisioning/mount permissions, log/dump exposure, lifecycle, rotation, network destinations, and who can exec/inspect the workload. Changing mount mechanics reduces some risks without addressing the rest.

### Scenario O — DR Restore Succeeds Yet Permissions Are Wrong

Data restores to the DR region and the app starts. However, DR storage has broader IAM than production and audit logs are off. Can DR pass solely because the app runs?

**No.** Recoverability includes integrity, confidentiality, and control parity in the recovered environment. Verify IAM, networking, auditing, key handling, and DR requirement limits.

### Scenario P — Finding Fixed in IaC Yet Persists in Runtime

A PR tightening a security group is merged. Another automation still recreates the old rule in runtime, keeping unauthorized connectivity open. Can the finding be closed?

**No.** Verify effective rules/resource attachments, run positive/negative connectivity tests, and eliminate the drift source. Closure depends on active controls, not a merged PR.

## 32. Conclusion

**Platform review** is the systematic assessment of controls protecting the environment where applications run and operate: from inventory, governance, control plane/IAM through OS, Kubernetes, containers, networking, secrets, supply chain, logging, data storage, backups, recovery, and change management. Results carry value when reviewers compare **designs and baselines** against **enforced configurations and verified behavior**.

In **SECURITY_SECURITY_ASSURANCE**, a platform review must build the chain **objective → risk → requirement → control → baseline → effective state → test → evidence → finding/remediation → decision**. Evidence must bind to exact environments, assets, versions, and timestamps; unexecuted tests, unenforced controls, and unverified vendor responsibilities must be disclosed transparently.

A sustainable platform assurance program does not end with a high checklist score. It maintains **owners, policy-as-code, change control, drift detection, negative security tests, remediation, and event-driven reassessment**, ensuring today's conclusions do not silently expire after tomorrow's changes.

**A platform review succeeds when the organization can explain and prove which critical controls protect the right assets, in the right environments, per requirements — while clearly knowing what remains unverified and what residual risk endures.**
