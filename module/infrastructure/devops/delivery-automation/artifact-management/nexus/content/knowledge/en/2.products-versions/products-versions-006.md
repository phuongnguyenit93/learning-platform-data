# Distinguishing Self-Hosted Deployments from Sonatype Cloud Service

> **Chapter:** Products and Versions  
> **Scope:** Sonatype Nexus Repository in DevOps pipelines, managing Maven, npm, Docker/OCI artifacts; CI/CD integration, hosted/proxy/group repositories, permissions, retention, backups, and troubleshooting.  
> **Product documentation reference date:** November 2026. Characteristics by edition, subscription tier, and version must be re-verified before actual design or implementation.

## Learning Objectives

After this lesson, you will be able to:

1. Accurately distinguish **self-hosted Nexus Repository** from **Sonatype Nexus Repository Cloud**, including self-installing Nexus on AWS/Azure/GCP.
2. Identify who is responsible for servers, upgrades, high availability, backups, user identity, repository permissions, and artifact data in each model.
3. Recognize differences affecting **Maven, npm, Docker/OCI, and CI/CD** integration: URLs, tokens, network connectivity, server access, and APIs.
4. Evaluate options based on control requirements, security, networking, total cost, operations, and resiliency.
5. Outline a migration plan from self-hosted to Cloud with testing and risk control steps.

## 1. Two Deployment Models for the Same Artifact Management System

**Sonatype Nexus Repository** is a repository manager used to store, distribute, and govern packages/artifacts. Common formats include Maven, npm, and Docker/OCI. When choosing a deployment model, the central question is: **who owns and operates the infrastructure running Nexus?**

### 1.1. Self-Hosted

The organization **installs and administers** Nexus Repository on infrastructure it operates, such as:

- Physical servers or VMs in an on-premises datacenter.
- VMs, containers, or Kubernetes inside the enterprise's own AWS, Azure, or Google Cloud accounts.
- Hybrid topologies connecting internal networks to one or more clouds.

The organization's operations team handles host sizing, OS, compatible Java/runtime, database, blob stores, networking, TLS, monitoring, upgrades, backups, and recovery. The enterprise gains deeper control over network placement, data, and upgrade timing, while also needing the capacity to sustain those controls.

> **Common misconception:** Installing Nexus Repository on an EC2 instance is still **self-hosted**. Merely running on a cloud provider's compute does not make the system **Sonatype Nexus Repository Cloud**.

### 1.2. Sonatype Nexus Repository Cloud (SaaS)

**Nexus Repository Cloud** is a Nexus Repository service **provisioned, operated, and maintained by Sonatype**. Sonatype manages infrastructure, maintenance, updates, and platform components; customers use their provisioned tenant, configure repositories, and integrate pipelines/permissions within service boundaries.

Users still work with **hosted**, **proxy**, and **group** concepts and clients like Maven, npm, and Docker. However, options tied directly to the host filesystem, database, blob stores, realms, or server admin tasks may be managed by Sonatype and absent from the customer UI/API.

Per Sonatype documentation, Nexus Repository spans different editions and commercial capabilities. **Edition (Community, Pro, Pro+, Enterprise) and deployment model (self-hosted vs. Cloud) are two separate axes to verify.** Do not assume every Cloud plan includes every feature or that a single subscription automatically enables all Repository Firewall, HA, or external integration features. Consult current entitlement terms in product documentation and your contract.

### 1.3. Operational Boundary Diagram

~~~mermaid
flowchart TB
    subgraph SH["Self-hosted: enterprise operated"]
        SHC["CI/CD, Maven, npm, Docker"] --> SHR["Nexus Repository"]
        SHR --> SHD["Database + Blob store"]
        SHO["Operations team"] --> SHI["Hosts / K8s / TLS / backup / upgrade / HA"]
        SHI --> SHR
    end

    subgraph SAAS["Nexus Repository Cloud: Sonatype operates platform"]
        CC["CI/CD, Maven, npm, Docker"] --> CR["Nexus tenant"]
        SO["Sonatype"] --> CI["Platform, database, blob store, backup, upgrade, HA"]
        CI --> CR
        CU["Customer"] --> CFG["Repositories, permissions, tokens, retention, integrations"]
        CFG --> CR
    end
~~~

The diagram illustrates primary ownership; some responsibilities are **shared**. For instance, Sonatype runs Cloud platform backups, yet customers still decide which artifacts to retain, who may delete them, and confirm that recovery procedures meet business requirements.

## 2. High-Level Comparison Table

| Criterion | Nexus Repository Self-Hosted | Nexus Repository Cloud |
| --- | --- | --- |
| **Infrastructure** | Customer selects and operates datacenter, VMs, Kubernetes, or cloud account | Sonatype provisions and operates the service |
| **Server responsibility** | Customer manages OS/runtime, compute resources, networking, maintenance | Sonatype manages the platform; customer manages permitted business config |
| **Version upgrades** | Customer selects target version and upgrade schedule, prepares rollback | Sonatype updates the service on the Cloud release cadence |
| **High Availability** | Customer designs/deploys; capabilities depend on architecture and edition | HA, failover, and multi-AZ resiliency managed by Sonatype per service tier |
| **Backup/DR** | Customer protects database, blob store, and config; tests restores themselves | Sonatype handles platform backup/recovery; customer confirms RPO/RTO and support request flow |
| **System customization** | Direct access matching self-managed environment | Bounded to supported UI/API features; no arbitrary OS/filesystem access |
| **Users and authentication** | Can configure local users, LDAP/AD, SSO, realms per version/edition | Centralized authentication via Sonatype Cloud and IdP; no self-hosted-style local users or direct LDAP |
| **Anonymous access** | Can be enabled if policy and configuration allow | Anonymous tenant access is not supported |
| **Hosted/proxy/group** | Yes; customer managed | Yes; customer configured within permissions and service plan |
| **Maven/npm** | Clients connect to organization endpoints | Clients connect to the Cloud tenant endpoint |
| **Docker/OCI routing** | Can use path, port connector, and certain subdomain forms per edition/config | **Path-based routing** is supported; no Docker connector ports or subdomain routing |
| **Storage scale** | Depends on self-provisioned infrastructure/blob stores | Elastic with usage; governed by subscription terms and metering |
| **Cost** | Software/subscription, VMs/K8s, database, storage, network, staff, and operational risk | Service/consumption fees plus applicable network/integration costs per contract |
| **Incident investigation** | Direct access to host, logs, database, and storage per internal privileges | Uses provided UI/API/logs; server-layer access typically goes through Sonatype Support |
| **Vendor dependency** | Self-controlled environment, still dependent on Nexus software traits and support | Additionally dependent on Sonatype upgrade schedules, SaaS terms, network connectivity, and support process |

**Note:** This table describes practical operations, not a licensing matrix. A feature existing in Nexus Repository is not guaranteed to be enabled for every edition or tenant. Sonatype maintains a [Feature Parity with Sonatype Cloud](https://help.sonatype.com/en/feature-parity-with-sonatype-cloud.html) page and [edition documentation](https://help.sonatype.com/en/sonatype-nexus-repository.html); check them before deciding.

## 3. Operational Responsibilities: Who Does What?

### 3.1. Self-Hosted: Deep Control Comes with Broad Duties

A self-hosted deployment requires operations teams to own at least these workstreams:

1. **Resource sizing:** CPU, RAM, storage capacity, and IOPS; size by repository count, artifact count, download/publish rates, and growth.
2. **Database and blob stores:** select supported configurations, monitor health, run consistent backups, and restore.
3. **OS and runtime:** apply security patches, supported Java versions, TLS certificates, reverse proxies, and network firewalls.
4. **Availability:** monitor health, handle restarts, and build HA or DR when business requirements and edition allow.
5. **Upgrades:** review release notes, test in staging, prepare rollback paths and maintenance windows.
6. **Nexus administration:** configure hosted/proxy/group repos, read/write permissions, cleanup policies, upstream connections, and tokens/secrets.
7. **Incidents:** collect logs, diagnose HTTP errors, disk exhaustion, upstream timeouts, data inconsistencies, and restore service.

In return, teams can enforce strict internal rules on network zones, proxies, data residency, and change calendars. However, root/administrator access **does not automatically make a system secure or highly available** without monitoring, controlled changes, and restore drills.

### 3.2. Cloud: Sonatype Operates the Platform, Customers Operate Usage

In Cloud, Sonatype handles environment provisioning, updates, system component maintenance, backups, and service-provided HA mechanisms.

Customers remain actively responsible for:

- Designing **repository topology** by format, environment, and product line.
- Configuring **hosted/proxy/group**, upstreams, cleanup rules, and rollback retention windows.
- Connecting **IdP/SSO**, inviting users, mapping roles, and assigning least-privilege repository permissions.
- Issuing CI/CD tokens, protecting secrets, rotating tokens, and revoking unused credentials.
- Allowing build runner network connectivity to the tenant and required binary download endpoints.
- Monitoring consumption, policy changes, and incidents from a service/application perspective.
- Coordinating with Sonatype Support for underlying data issues, restore requests, platform incidents, and settings outside tenant permissions.

Sample responsibility split:

| Activity | Self-Hosted | Cloud |
| --- | --- | --- |
| Patch OS/Java and maintain hosts | Customer infrastructure team | Sonatype |
| Execute and validate platform-level backups | Customer operations team | Sonatype operates; customer confirms recovery requirements |
| Define who can publish releases | Customer repo admin/DevOps team | Customer repo admin/DevOps team |
| Clean up unused snapshots | Customer designs and executes cleanup | Customer configures provided cleanup; Sonatype operates platform |
| Revoke exposed CI tokens | Customer | Customer |
| Troubleshoot host/DB/blob store failures | Customer directly | Sonatype, via support channel |
| Verify artifact version running in production | Product/CD teams | Product/CD teams |

Remember that **infrastructure management** and **artifact lifecycle management** are two distinct responsibilities.

## 4. Differences in Versions, Editions, and Upgrades

### 4.1. Software Version and Edition Are Not the Same

- **Version (release):** the Nexus Repository software build carrying fixes and features over time. Self-hosted uses specific versioned Nexus Repository 3 installations.
- **Edition/tier:** feature scope by license or subscription; product tiers may include Community, Pro, Pro+, and Enterprise depending on offering.
- **Deployment model:** self-hosted or Cloud; determines who runs the platform and which system actions are exposed.

For example, a team running self-hosted 3.x on Kubernetes and a team on Cloud can both configure Maven hosted/proxy repositories. Yet add-on capabilities, UI experience, timing of new features, and server configuration privileges may differ.

### 4.2. Update Lifecycle

**Self-hosted:** operations teams schedule upgrades to specific releases, evaluate database, plugin, format, and runtime changes, back up, and test before upgrading production. This grants control over change timing, but risks falling behind on security patches if staffing is tight.

**Cloud:** Sonatype updates tenants through service release cycles. Customer teams do not pick individual server builds or schedule OS/Java patching windows; therefore, monitor Cloud release notes and validate critical CI/CD workflows whenever changes roll out.

Two separate release note streams:

- [Nexus Repository Cloud release notes](https://help.sonatype.com/en/2026-nexus-repository-cloud-release-notes.html)
- [Nexus Repository self-hosted 2026 release notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html)

**Rule:** never use a self-hosted version number alone to infer all Cloud behavior, or vice versa. Verify supported capabilities in your exact environment and edition.

## 5. Differences in Authentication, Permissions, and Security

### 5.1. Self-Hosted

Organizations can combine supported authentication mechanisms such as local users, LDAP/Active Directory, SSO, and admin-configured realms. Read, browse, add, edit, and delete permissions are managed separately through roles and privileges.

**Anonymous read** can be enabled on selected repositories if security policy allows. That is a risk choice to evaluate, not a mandatory setup. Sharing generic accounts or admin credentials with CI creates excessive blast radius if a token leaks.

### 5.2. Cloud

Cloud uses centralized identity management and integrates with your organization's **Identity Provider (IdP)**; customers do not manage local users, LDAP connectors, or security realms the way self-hosted admins do. **Cloud does not support anonymous access**: tools and users must authenticate.

Even when logging into the UI via SSO, Maven/npm/Docker clients typically need **user tokens or service tokens compatible with current entitlements and configuration**. Tokens must hold least-privilege repository access, live in a CI secret manager, and be rotated periodically.

Do not confuse two authorization layers:

- **Authentication:** verifies the identity of a user, service account, or pipeline.
- **Authorization:** determines which packages that identity can read, where it can publish, and which repositories it can delete or administer.

For example, a CI account that only publishes Maven libraries should have upload access to **maven-releases**, not user management or whole-repository delete privileges.

### 5.3. Security Questions to Confirm

Before rollout, verify token policies, SSO/MFA, RBAC, network egress, data residency, audit logs, log retention, and support request workflows. Cloud eliminates much host maintenance, yet does not automatically ensure repositories are properly permissioned or that stored artifacts meet security/quality standards.

Package evaluation, malware blocking, license compliance, and security policy capabilities may depend on Repository Firewall/Pro+/integrated products. **Never conclude an artifact is safe merely because it is stored in Nexus**, under either model.

## 6. Networking and Endpoints: Differences That Cause Real Failures

### 6.1. Artifact Download Request Path

Self-hosted typically uses an organization-controlled domain. Cloud uses a tenant hostname, for example:

- Illustrative self-hosted: **https://nexus.internal.example/**
- Illustrative Cloud: **https://tenant-a.repo.sonatype.app/**

For binary downloads in Cloud, a request may follow this flow:

~~~mermaid
sequenceDiagram
    participant CI as CI Runner / Maven
    participant N as Nexus Cloud Tenant
    participant S as Private S3 bucket (Sonatype managed)
    CI->>N: GET artifact (authenticated)
    N-->>CI: Redirect to pre-signed S3 URL
    CI->>S: GET binary via temporary URL
    S-->>CI: Artifact content
~~~

Sonatype documentation notes that Cloud can serve binary downloads via temporary **pre-signed S3 URLs**. This heavily impacts build runners behind corporate proxies: besides the tenant hostname, connectivity to the tenant's bucket URL must also be permitted. Never allowlist individual pre-signed URLs because they rotate.

General pattern:

~~~text
https://<tenant>.repo.sonatype.app
https://<tenant-identifier>.s3.amazonaws.com
~~~

These are two different hostname patterns serving distinct stages of one download. Obtain exact hostname/bucket patterns from your tenant details and Sonatype documentation; never guess from repository names.

Cloud also offers **AWS PrivateLink** options subject to service terms and network design. Do not assume Cloud forces all traffic over the public Internet, nor assume Cloud operates inside air-gapped networks lacking supported connectivity paths.

### 6.2. Docker/OCI: Pay Special Attention to Routing

Docker/OCI CLIs use Registry API rules with distinct hostname/path handling compared to Maven/npm.

**Self-hosted:** depending on configuration and edition, registries can be exposed via connector ports, path-based routing, or supported subdomains.

**Nexus Repository Cloud:** current documentation states **only path-based routing is supported**; users cannot create Docker port connectors or Docker subdomain routing on a tenant. Required realms are managed by Sonatype.

*Illustrative* example for a Docker hosted repository named **docker-hosted**:

~~~bash
# Self-hosted: example registry using connector port 5000
docker login registry.internal.example:5000
docker tag inventory-api:1.4.0 registry.internal.example:5000/team/inventory-api:1.4.0
docker push registry.internal.example:5000/team/inventory-api:1.4.0

# Cloud: repository sits in the path after the tenant hostname
docker login tenant-a.repo.sonatype.app
docker tag inventory-api:1.4.0 tenant-a.repo.sonatype.app/docker-hosted/team/inventory-api:1.4.0
docker push tenant-a.repo.sonatype.app/docker-hosted/team/inventory-api:1.4.0
~~~

This assumes Docker CLI, DNS, TLS, repositories, and publish permissions are properly configured. Verify exact addresses and routing against your tenant/version. In CI, pull tokens from a secret manager and use **docker login --password-stdin** or another supported login method to avoid exposing secrets in commands or logs.

**Migration consequence:** changing just the registry domain is insufficient if old pipelines used **host:port**. You must update full image references, login commands, Kubernetes image references, `imagePullSecrets`, allowlists, and CD steps storing digests.

## 7. Hosted, Proxy, Group: Same Concepts, Different Platform Administration

Both self-hosted and Cloud organize artifact management around the same repository types:

| Repository Type | Role | Decisions Owned by Customer in Both Models |
| --- | --- | --- |
| **Hosted** | Stores internally published packages/images | Name, format, write permissions, versioning rules, retention policy |
| **Proxy** | Fetches and caches dependencies from upstream | Allowed upstreams, read permissions, cache/distribution policies |
| **Group** | Combines repositories into one format-specific consumption endpoint | Members, ordering, read-authorized groups |

**Organizational example:** use **maven-releases** and **maven-snapshots** (hosted), **maven-central-proxy** (proxy), and **maven-public** (group). Developers and CI resolve dependencies via **maven-public**; release pipelines publish explicitly to the target hosted repository.

Similarly, npm can use **npm-hosted**, **npm-proxy**, and **npm-group**. Docker/OCI uses repository structures and routing compatible with the Registry API. These names are illustrative conventions, not mandatory names.

In self-hosted, admins also handle databases, blob stores, and host-level tasks tied to those repositories. In Cloud, tenant admins focus on repositories, permissions, tokens, cleanup, and integrations while Sonatype operates the underlying system components.

## 8. Integrating Maven and npm with CI/CD

### 8.1. Maven: Update Endpoints, Keep Publish/Resolve Logic

A typical Maven pipeline defines:

- **Dependency read repository**: usually **maven-public**.
- **Release publish repository**: **maven-releases**.
- **Snapshot publish repository**: **maven-snapshots**.
- **Credentials**: injected by CI into `settings.xml` from secure secrets; server IDs in settings must match deployment config.

Corresponding URL examples:

| Function | Self-Hosted | Cloud |
| --- | --- | --- |
| Read dependencies | https://nexus.internal.example/repository/maven-public/ | https://tenant-a.repo.sonatype.app/repository/maven-public/ |
| Publish releases | https://nexus.internal.example/repository/maven-releases/ | https://tenant-a.repo.sonatype.app/repository/maven-releases/ |
| Publish snapshots | https://nexus.internal.example/repository/maven-snapshots/ | https://tenant-a.repo.sonatype.app/repository/maven-snapshots/ |

In **pom.xml**, a pipeline can configure publish targets:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://tenant-a.repo.sonatype.app/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://tenant-a.repo.sonatype.app/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

This example illustrates Cloud; for self-hosted, swap in the corresponding endpoint. **distributionManagement** sets publish targets, while mirrors/groups for resolving dependencies are usually declared in **settings.xml**. Passwords/tokens must never be embedded in source code.

Illustrative build command:

~~~bash
mvn -B -s /path/to/ci-settings.xml deploy
~~~

If binary downloads fail after redirect when moving to Cloud, verify runner connectivity to both the tenant and the pre-signed S3 endpoint (Section 6).

### 8.2. npm: Ensure Registry URL and Token Stay Aligned

Example for a Cloud tenant:

~~~bash
npm ci --registry=https://tenant-a.repo.sonatype.app/repository/npm-group/
npm publish --registry=https://tenant-a.repo.sonatype.app/repository/npm-hosted/
~~~

In self-hosted, URLs use the organization's configured hostname and path. **npm ci** installs from the lockfile and configured registry; lockfiles may record exact registry URLs, so inspect them when switching endpoints. The publishing account must hold write permissions on the hosted repo, with tokens configured securely in CI.

**Technical takeaway:** Maven and npm build logic stays largely unchanged. Moving models is about updating **URLs, authentication, permissions, and network routing**, then verifying pipelines resolve and publish the exact expected versions.

## 9. Backups, Retention, and Recovery

### 9.1. Self-Hosted: The Enterprise Owns Restore Capability

Backup processes must protect all coupled datasets: **database/metadata**, **binary blob stores**, and required configuration/secrets per architecture. Copying blob stores alone does not guarantee a consistent Nexus Repository restore.

Example operational lifecycle:

1. Define RPO (acceptable data loss) and RTO (target recovery time).
2. Choose backup/snapshot methods aligned with your version, database, and blob storage; ensure consistency.
3. Store backups in an isolated, encrypted location with strict access control.
4. Validate artifact readability and publish/resolve behavior in a **test restore environment**.
5. Document runbooks for database failures, full blob stores, failed nodes, or rebuilding from scratch.

If HA/DR is needed, architecture must address load balancers, supported databases, shared storage, edition, and deployment constraints. Simply running more Nexus pods does not automatically create valid HA.

### 9.2. Cloud: Sonatype Manages Platform Backups; Customers Still Define Retention

Nexus Repository Cloud includes platform backups and recovery operated by Sonatype. Customers typically **cannot directly read or copy raw backup files from the server**, and database/blob-store intervention or filesystem-level data export must follow supported mechanisms.

However, artifact retention policies still directly affect rollback readiness:

- Keep releases running in production plus mandatory rollback versions.
- Clarify retention durations for snapshots, proxy caches, and test artifacts.
- Never enable cleanup on repository groups without assessing impact first.
- Record artifact IDs/digests linked to commits and builds; test pulling released versions.
- Confirm RPO/RTO, restore scope, support ticket workflows, and incident SLAs under your support contract ahead of time.

In Cloud, **storage/egress costs** can scale with consumption; retention is both an operational **and** financial decision. In self-hosted, cleanup prevents disk exhaustion and infrastructure expansion, while still protecting rollback artifacts.

## 10. Total Cost and Control Boundaries

Do not compare only VM rental against Cloud plan pricing. Build a **Total Cost of Ownership (TCO)** comparison over the same period, workload, and availability targets.

**Self-hosted — items to include:**

- License/edition (if using commercial capabilities).
- VMs/Kubernetes, databases, disk/blob storage, backup/DR, networking, and bandwidth.
- Engineering labor for deployment, patching, maintenance, monitoring, on-call, and restore drills.
- Capacity headroom, HA/DR infrastructure, and outage risk.

**Cloud — items to include:**

- Subscription fees and commercial tier terms.
- Actual consumption, especially **storage** and **egress** as billed under contract.
- Network connectivity, PrivateLink (if used), IdP integration, and token/permission administration.
- Migration effort, testing, CI/CD adjustments, and repository governance.
- Support SLAs and alignment with vendor change policies.

Conceptual evaluation formula:

~~~text
TCO self-hosted =
    software/subscription + infrastructure + storage + backup/DR
  + operations/staffing + networking + risk and headroom

TCO Cloud =
    subscription + contracted storage/egress
  + connectivity/integration + tenant admin + migration + related support
~~~

**Never hardcode a static price** because rates and entitlements vary by contract, tier, usage, and date. Use actual measurements when comparing: stored GB, monthly downloaded GB, build frequency, image sizes, and release retention durations.

## 11. Pre-Migration Checklist: Self-Hosted to Cloud

Migrating an artifact repository is not as simple as copying JARs or changing a URL.

### Step 1: Inventory

Catalog repositories by **format, type, endpoint, artifact count, total size, download/publish rates, cache/cleanup policies, and read/write permissions**. Identify every pipeline, developer machine, and CD system referencing each repository.

Specifically record:

- Does Docker use a **port connector**, subdomain, or path?
- Does Maven define URLs in **pom.xml**, **settings.xml**, or CI variables?
- Do npm **package-lock.json**, **.npmrc**, or metadata hardcode old URLs?
- Which accounts use local/LDAP auth, custom realms, or user tokens?
- Are there admin scripts running directly on the server/filesystem, OSGi/scripting APIs, or custom scheduled tasks?
- Do any workflows depend on anonymous read or air-gapped networking?

### Step 2: Map Features and Constraints

Check the Cloud edition/tier for required formats and features, SSO/IdP, roles, APIs, system access limits, connectivity paths, and backup/restore models. Self-hosted local users, custom realms, or direct server scripts **cannot be assumed to carry over** into Cloud.

### Step 3: Plan Data Migration

Use Sonatype-supported documentation and migration tools for your source version and dataset. Sonatype documents **Instance Migrator** and workflows for moving **self-hosted to Nexus Repository Cloud**. Do not treat copying blob stores, filesystem imports/exports, or direct database restores into Cloud as a general migration API.

Inventory data that must remain intact: package coordinates, versions, checksums/digests, related metadata, users/roles, repository/group mappings, and active build state.

### Step 4: End-to-End Testing on the Target Tenant

Verify at minimum:

1. Users and CI service identities hold exact expected permissions.
2. Maven **resolve → build → publish → re-download** succeeds.
3. npm **ci → publish → install** succeeds.
4. Docker **login → push → pull → deploy by digest** succeeds using path-based routing.
5. Runners behind corporate firewalls/proxies successfully fetch binaries after S3 redirects.
6. Release artifacts and critical rollback versions remain accessible.
7. Cleanup, quotas/usage, and support escalation workflows meet requirements.

### Step 5: Cutover and Rollback

Schedule the cutover window, define how concurrent publishes are handled during sync, switch URLs and secrets by pipeline group, watch error rates, and maintain a fallback plan to the old endpoint within synced-data boundaries. Avoid letting both systems accept publishes for the same coordinates without consistency rules.

**Never promise "zero downtime" simply because the target is Cloud.** Cutover duration and rollback options depend on migration method, data volume, write concurrency, and client behavior.

## 12. Three Selection Scenarios

### Scenario A: Small Company, Lean Ops Staffing

A company runs multiple Maven/npm and Docker projects needing a central repository, SSO, and solid uptime, without dedicated sysadmins or database/blob restore expertise.

**Direction:** Cloud is often favored since Sonatype operates the platform. The company still needs owners for permissions, tokens, repository naming, retention, and egress costs. Verify data residency, CI runner connectivity, and service terms.

### Scenario B: Strictly Isolated Network

An organization requires all artifacts to remain on-premises with zero outbound connections to external services. CI runners can reach only private datacenter endpoints.

**Direction:** self-hosted usually fits better if the organization has operational capacity. Cloud is viable only if network and regulatory mandates can be satisfied via officially supported private connectivity; never assume SaaS services operate inside isolated networks.

### Scenario C: Multi-Team Enterprise with Strict Recovery Mandates

An enterprise has dozens of teams requiring DR, traceability, granular permissions, and explicit RPO/RTO targets.

**Direction:** no default winner. Compare internally operable HA/backup architectures against Sonatype's Cloud recovery commitments and procedures; evaluate TCO, edition capabilities, data regulations, networking, and transition paths. The choice may even vary by region or product sensitivity.

## 13. Practical Decision Matrix

Use this table to record requirements and evidence before deciding; treat indicators as guidance rather than absolute rules.

| Question | Leans Toward Self-Hosted When… | Leans Toward Cloud When… |
| --- | --- | --- |
| Who will operate it? | Dedicated infra team with clear maintenance/backup schedules | Want Sonatype to run underlying platform infrastructure |
| Need server-level access? | Need direct host, filesystem, database, or runtime operations | Repository configs and supported APIs are sufficient |
| What does networking allow? | Only self-managed resources inside private zones permitted | CI/clients can reach tenant and supported download endpoints |
| Identity policy? | Require local/LDAP or custom realms | Using IdP/SSO and Sonatype Cloud identity model |
| Data/audit mandates? | Data must reside in specific customer-controlled environments | Cloud data handling, region, and SLAs satisfy compliance |
| Upgrade timing? | Must control exact maintenance dates and exact versions | Accept Sonatype-managed service updates |
| Cost control? | Existing infra and staff yield favorable TCO | Usage profile and Cloud pricing fit while offloading ops |

Your decision process should include **mandatory requirements**, technical testing, contract cross-checks, and cost estimates grounded in real metrics. Avoid deciding on slogans like "Cloud is always cheaper" or "self-hosted is always more secure."

## 14. Common Errors and Misconceptions

| Symptom or Statement | How to Understand and Verify |
| --- | --- |
| "Nexus on AWS is Nexus Cloud" | Self-installing and operating on EC2/EKS is still self-hosted |
| "Cloud needs no administration" | Cloud removes host ops; you still manage repos, permissions, tokens, cleanup, and integrations |
| "Cloud downloads Maven metadata fine, but JARs time out" | Check connectivity to S3 after redirect, proxy allowlists, and tokens |
| "Docker on Cloud fails because port 5000 isn't open" | Cloud uses path-based routing; update image references and registry URLs accordingly |
| "SSO works in the UI so Maven needs no token" | CLI clients still need supported authentication and repository permissions |
| "Cloud runs backups so old releases don't need retention" | Backups do not replace retention rules, rollback versions, or release governance |
| "Self-hosted has HA because we run multiple containers" | True HA requires supported architecture/DB/storage and edition; pod count alone proves nothing |
| "Any Cloud tenant matches any 3.x self-hosted build" | Check actual editions, features, release cadence, and APIs |
| "Moving to Cloud only requires changing the hostname" | Must also handle auth, Docker paths, redirects, permissions, scripts, and legacy data |
| "With Cloud we don't need to monitor downloads/publishes" | Monitor from the team's workflow and SLO perspective even though Sonatype monitors hosts |

## 15. Exercises and Self-Assessment

**Design exercise:** An organization runs 20 Java projects, 10 npm frontends, and 8 Docker services. Self-hosted Nexus currently runs on an internal VM; CI runners are in AWS. It uses LDAP accounts, Docker push on port 5000, and repositories **maven-public**, **npm-group**, and **docker-hosted**. They are evaluating Cloud to offload backups, upgrades, and server troubleshooting.

Create a table with at least these columns: **Area / Current State / Cloud Target / Required Changes / Verification Method / Owner**. Include at least six areas:

1. Identity and permissions: mapping LDAP to IdP/SSO and issuing CI tokens.
2. Docker: migrating from `host:port` endpoints to path-based endpoints.
3. Maven/npm: updating URLs and auditing `settings.xml`, `.npmrc`, and lockfiles.
4. Network: traffic from AWS runners to the tenant and S3 URLs generated on binary downloads.
5. Data: supported migration strategy, checksum/digest checks, and rollback versions.
6. Operations: cleanup policies, storage/egress TCO, SLA/RPO/RTO, and support channels.

**Review questions:**

- Why is Nexus self-operated by an enterprise on GCP still self-hosted?
- In Cloud, who is responsible for retaining production artifacts needed for rollback?
- Why can Docker `host:port` configurations stop working when migrating to Cloud?
- CI downloads metadata through Cloud normally but fails to fetch binaries: what should you check first?
- Why is comparing the two models by license fee alone insufficient?

**Guidance answers:** (1) Because infrastructure operational ownership belongs to the enterprise; (2) the customer configures retention, while Sonatype manages platform backups; (3) Cloud supports path-based routing; (4) permissions/tokens plus S3 redirect paths and allowlists; (5) because infrastructure, staffing, storage, egress, backup/DR, networking, and support must all be accounted for.

## 16. Official References

The Sonatype pages below serve as live verification references when working on real systems. Lesson content reflects public documentation reviewed as of **November 30, 2026**; if features or service tiers change, follow the latest docs and your tenant agreement.

1. [Sonatype Nexus Repository – Product and Edition Overview](https://help.sonatype.com/en/sonatype-nexus-repository.html)
2. [Feature Parity with Sonatype Cloud – Comparing Self-Hosted and Cloud](https://help.sonatype.com/en/feature-parity-with-sonatype-cloud.html)
3. [Getting Started with Nexus Repository Cloud – Tenant Ops, SSO, Networking, S3 Downloads](https://help.sonatype.com/en/nexus-repository-cloud.html)
4. [Configure OCI Repository – OCI/Docker Routing and Authentication](https://help.sonatype.com/en/configure-oci-repository.html)
5. [License Management – Self-Hosted Licenses and Cloud Subscriptions](https://help.sonatype.com/en/license-management.html)
6. [Nexus Repository Cloud Release Notes](https://help.sonatype.com/en/2026-nexus-repository-cloud-release-notes.html)
7. [2026 Self-Hosted Nexus Repository Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html)

## Conclusion

**Self-hosted Nexus Repository** gives an enterprise deep control over infrastructure and change schedules, while placing operational, backup, and recovery responsibilities on internal teams. **Sonatype Nexus Repository Cloud** shifts most platform operations to Sonatype, while customers retain ownership of repository design, access permissions, token protection, retention policies, and CI/CD workflow quality.

Choose a model based on **responsibility boundaries, network/data constraints, edition, operational requirements, and TCO**. Across Maven, npm, and Docker ecosystems, be sure to thoroughly test **Cloud authentication, path-based OCI URLs, package URLs, and S3 artifact download redirects** before promoting pipelines to production.
