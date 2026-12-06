# Cross-Checking HA Architecture, Licensing, and Supported Versions

In the build and release pipeline, Nexus Repository serves as the storage and distribution hub for artifacts shared by build tools, CI/CD pipelines, and development teams. Within the scope of module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`, operating Nexus well goes beyond creating hosted, proxy, and group repositories; administrators must also ensure service availability, data recoverability, and that the running version remains within Sonatype's support lifecycle.

Three commonly conflated decisions must be evaluated separately:

1. **Deployment architecture** determines how the system tolerates node, storage, database, or infrastructure zone failures.
2. **Edition and licensing** determine which operational features you are entitled to use, including High Availability (HA).
3. **Version lifecycle status** determines whether a release still receives full support, is in extended maintenance, or has reached sunset.

A multi-node cluster does not automatically mean the system has complete HA. Likewise, holding a Pro license does not guarantee every Nexus version or every accompanying infrastructure component is supported. All three layers must be cross-checked before selecting an architecture for production.

## 1. Distinguishing HA, Recoverability, and Disaster Recovery

**High Availability** reduces downtime when an application node fails. In the Nexus Repository HA architecture, a load balancer distributes requests across multiple active Nexus nodes. The nodes share an external PostgreSQL database and a blob store accessible by all nodes.

```mermaid
flowchart LR
    C[Developers and CI/CD] --> LB[Load balancer]
    LB --> N1[Nexus node A]
    LB --> N2[Nexus node B]
    N1 --> DB[(External PostgreSQL)]
    N2 --> DB
    N1 --> BS[(Shared blob store)]
    N2 --> BS
    N1 -. node-local config .-> L1[(Local sonatype-work)]
    N2 -. node-local config .-> L2[(Local sonatype-work)]
```

In this model:

- **Load balancer** provides a stable endpoint for clients, distributes traffic, and stops routing requests to unhealthy nodes. HAProxy, NGINX, Apache HTTP Server, or a cloud load-balancing service may be used.
- **Nexus nodes** run the same version and identical configuration in `nexus.properties`. Each node must independently meet CPU, memory, and file descriptor requirements. Place nodes on separate hosts so a single host failure does not stop the entire cluster.
- **External PostgreSQL** stores metadata and state that all nodes need to access. Connectivity between Nexus and the database must have low latency. Nexus HA requires external PostgreSQL; embedded H2 is not a database configuration for an HA cluster.
- **Shared blob store** stores artifact content. Every active node must be able to access this same data region. Storage platforms listed in Sonatype documentation include AWS S3, Azure Blob Storage, Google Cloud Storage, AWS EFS, and NFS v4.
- **Per-node local storage** holds node-local working data such as the `sonatype-work` directory; it does not replace the shared database or blob store.

HA nodes must reside within the **same data center or region**. Sonatype warns that deploying an HA cluster across multiple regions can increase database latency and cause data loss. If content needs to be distributed to another geographic region, evaluate federation or Disaster Recovery (DR) models supported by Sonatype documentation rather than stretching an HA cluster across multiple regions.

HA also does not automatically protect every component. If the load balancer, PostgreSQL, or the blob store remains a single point of failure, that component can still bring down the service. Therefore, availability must be designed for the access path, database, and storage as well. For PostgreSQL, Nexus documentation explicitly states that Nexus Repository does not support PostgreSQL running in an active/active model; a two-node database configuration in the reference architecture uses one writer node and one reader node to support failover and backup.

**HA differs from DR and backups:** HA handles operational failures within the serving cluster. DR prepares for major events such as losing an entire site or region. Backups create restorable copies when data is deleted, corrupted, or altered unintentionally. An HA cluster can still replicate an accidental deletion across every node, so it cannot replace backups and restore drills.

## 2. Cross-Checking Editions and Feature Entitlements

Sonatype publishes Community Edition (CE), Pro, Pro+, and Enterprise editions. The feature matrix serves as the reference for comparing features at deployment time; tier names, limits, and entitlements may change with contracts or product updates.

| Edition | Model and purpose | Availability-related capabilities |
|---|---|---|
| **Community Edition (CE)** | Free, self-hosted; suitable for learning, testing, and small teams within published operational limits. | Does not include HA/clustering, SSO/SAML, cloud blob storage, or DR replication in the feature matrix. The current edition table publishes limits of 40,000 components and 100,000 requests per day. |
| **Pro** | Commercial tier for critical pipelines; available as self-hosted and Nexus Repository Cloud. | Includes HA/clustering, SSO (SAML 2.0/OIDC), cloud blob storage, DR replication, accidental deletion rollback, and FIPS support per the feature matrix. |
| **Pro+** | Extends Pro with inbound security controls and dependency governance. | Includes Pro's HA capabilities; adds automated malware quarantine, age/CVSS/risk policy gates, license and legal controls, and AI/MCP dependency controls. |
| **Enterprise** | Targeted at large-scale, multi-region repository distribution. | The feature matrix currently marks HA/clustering and CDN as available. Bundled releases, federation, enterprise reporting, and tiered storage are marked as coming soon; check release status before including them in a design. |

HA is a commercial entitlement. Dedicated HA requirements documentation cites a Nexus Repository Pro license; the current feature matrix also lists HA under Pro, Pro+, and Enterprise. When purchasing or renewing, confirm the HA entitlement under your organization's exact SKU and contract. Never assume HA entitlement solely because the software installs or an older license is present.

### How Licensing Is Applied

- For **self-hosted** deployments, a Sonatype `.lic` license file unlocks the features of the purchased tier. A self-hosted instance without a valid commercial license operates as Community Edition. Installing a valid license activates tier features without reinstalling the binary.
- For **Nexus Repository Cloud (SaaS)**, Sonatype provisions and manages the edition according to the tenant's subscription; customers do not upload `.lic` files directly to the instance.
- In a **multi-node cluster**, every instance must have a valid license. The License Management documentation describes updating licenses across a cluster and requires updating configuration so new nodes start with the current license. Therefore, check expiration dates, renewal workflows, and how licenses are provisioned to replacement nodes before putting a cluster into production.
- Starting in Nexus Repository 3.97.0, Pro+ includes the Repository Firewall entitlement. Self-hosted deployments wanting these capabilities need a Pro+ license on Nexus Repository and a connected IQ Server, with IQ Server version 208 or later. Pro can use Repository Firewall with a separate Firewall entitlement.

Do not select an edition solely by user count. First determine requirements for HA, SSO, storage, DR, dependency security controls, and content distribution. If release pipelines must continue operating when a Nexus node fails, CE does not meet HA requirements even if a reverse proxy or load balancer is placed in front of it.

## 3. Reading Nexus Repository Version Support Status

Nexus Repository 3 follows a support lifecycle published by Sonatype per version line:

- **General Availability (GA):** fully supported for one year from the initial version release date.
- **Extended Maintenance:** an additional six months of maintenance following the GA period.
- **Sunset:** the version has reached the end of its published support lifecycle; plan an upgrade rather than continuing to treat it as a supported production release.

Status applies per root version line; each patch does not receive an independent support clock. For example, a new patch on an older branch does not return that branch to GA. Consequently, inventory records should capture the version line, PDLC status, and sunset date.

**Status snapshot as of 2026-11-30** per the Sonatype Nexus Repository 3 Versions Status page:

| Version line | Status on reference date | Notable milestones |
|---|---|---|
| **3.98.0–3.98.3** | GA | 3.98.3 released on 2026-11-19; extended maintenance scheduled from 2027-11-03 and sunset on 2028-05-03. |
| **3.97.0–3.97.5** | GA | Patch 3.97.5 released on 2026-11-19; sunset on 2028-04-14. |
| **3.96.0–3.96.6** | GA | Patch 3.96.6 released on 2026-11-18; sunset on 2028-03-01. |
| **3.87.0–3.87.4** | GA | Extended maintenance scheduled to begin on 2026-12-02; sunset on 2027-06-02. |
| **3.86.0–3.86.5** | Extended Maintenance | Sunset on 2027-05-05. |

As of the reference date, the latest branch listed on the status page is **3.98.0–3.98.3**, with 3.98.3 as the latest patch in that branch. This table is only a point-in-time snapshot, not a static list for future deployments. Before every upgrade, open the version status page and release notes to check current status, new patches, known issues, and upgrade impacts.

### Checking Platform Dependencies

Nexus version status is only one part of the compatibility matrix. Operators must also cross-check runtime, operating system, database, storage, and deployment platform:

| Component | How to verify |
|---|---|
| **Java** | Current System Requirements documentation requires OpenJDK 21. Since release 3.78.0, the Nexus distribution bundles the recommended JVM; prefer the bundled JVM and check the Java Compatibility Matrix if changing the runtime. |
| **Operating system** | Sonatype lists Linux, Windows, and macOS as supported operating systems; other operating systems have not been tested or officially supported by Sonatype. |
| **Database** | Nexus supports embedded H2 and external PostgreSQL in appropriate configurations. HA requires external PostgreSQL; the PostgreSQL version must remain supported by the PostgreSQL project itself. |
| **Blob store** | Confirm the storage type and access method match the edition, topology, and Nexus version. In HA, all nodes must be able to access the shared blob store. |
| **Kubernetes and cloud** | Cross-check Kubernetes version, Helm chart/operator, cloud provider, and corresponding HA guides at deployment time. Do not use a minimum version from an old document as proof that the entire current stack remains supported. |
| **CI/CD integrations** | Check whether active clients and plugins, registry protocols, TLS certificates, authentication, and APIs have changes noted in the release notes. |

A common point of confusion: HA documentation lists Nexus Repository Pro 3.50.0+ as the version threshold for HA deployment capability. This number does not mean every release from 3.50.0 onward remains supported by Sonatype today. Technical feature availability and PDLC support status are two independent checks.

## 4. Cross-Check Workflow Before Choosing an Architecture

Follow this sequence to decide whether HA is needed and pick a version sustainable for long-term operations:

1. **Define service objectives.** Document operating hours, impact when pipelines cannot download or publish artifacts, uptime targets, RTO (recovery time objective), and RPO (acceptable data loss). Estimate request rate, component count, storage capacity, and growth rate.
2. **Select topology by failure domain.** If a single-node outage stalls builds or releases broadly, evaluate HA with multiple Nexus nodes, a load balancer, external PostgreSQL, and a shared blob store. If recovery from site/region loss is required, add separate DR and backup plans.
3. **Cross-check edition and contract.** Flag mandatory features such as HA, SSO, cloud blob storage, DR replication, Firewall, or CDN. Confirm your actual subscription carries the matching entitlements and sufficient licenses for every node.
4. **Select a supported version line.** Check PDLC, latest patch, sunset date, and release notes. Do not just check version numbers while overlooking known issues, configuration changes, database migration requirements, or post-upgrade behavioral changes.
5. **Verify full-stack compatibility.** Cross-check Java, OS, PostgreSQL, storage, Kubernetes/Helm, load balancer, and CI/CD clients. Record verified versions in deployment records so nodes do not drift in configuration.
6. **Test failures and recovery before production.** Stop nodes one by one to verify the load balancer shifts traffic; test database failover, blob store disconnection, license expiration, backup restore, and replacement node startup. Measure actual RTO/RPO and verify artifact integrity after each test.

### Selection Example

An organization runs numerous Maven, npm, and Docker pipelines that must download dependencies and publish images throughout business hours. If one Nexus node going down blocks multiple release teams, the operations team should evaluate Pro or a higher tier with HA entitlement, deploy independent application nodes within the same region behind a load balancer, and use external PostgreSQL with a shared blob store. The database, load balancer, and storage also need independent redundancy plans. If the organization also requires malware controls and dependency policies at ingress, compare Pro+; if global content distribution via CDN is needed, evaluate Enterprise based on released features.

Conversely, a small team using Nexus for internal testing that can tolerate downtime and stays within CE limits can start with Community Edition. The team must still back up regularly, test restores, and monitor usage limits. When Nexus becomes a shared service for production pipelines, re-evaluate availability targets and entitlements before load grows.

## 5. Operational Checklist

Before approving a Nexus Repository deployment, confirm:

- [ ] Target RTO, RPO, uptime, traffic volume, and capacity have been defined.
- [ ] Topology matches failure domains; HA is not confused with backups or DR.
- [ ] Edition and contract grant the required features; every node in the cluster holds a valid license.
- [ ] HA nodes run the same version and configuration on separate hosts within the same region/data center.
- [ ] Load balancer, external PostgreSQL, and shared blob store are configured, monitored, and redundant.
- [ ] Version line is in a supported state; patches, sunset dates, and release notes have been reviewed.
- [ ] Java, OS, PostgreSQL, storage, Kubernetes/Helm, and CI/CD clients are compatible with the chosen version.
- [ ] Node failover, database failover, backup/restore, and node replacement procedures have been tested; results meet RTO/RPO.
- [ ] A schedule exists for reviewing version status, renewing licenses, checking storage capacity, and running DR drills.

A sound deployment decision links service objectives directly to a specific topology, entitlement, and version line. Documenting these choices in operational records informs CI/CD teams which endpoints are supported and tells infrastructure teams which failure domains must be protected as Nexus becomes a critical link in the release pipeline.

## References

- [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) — editions and feature matrix.
- [Requirements for High Availability](https://help.sonatype.com/en/system-requirements-for-high-availability-deployments.html) — topology and infrastructure requirements for HA.
- [License Management](https://help.sonatype.com/en/license-management.html) — installing, renewing, and licensing in a cluster.
- [Sonatype Nexus Repository 3 Versions Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html) — support lifecycle and version line statuses.
- [Sonatype Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) — Java, OS, database, and sizing.
- [2026 Self-Hosted Nexus Repository Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html) — releases and changes in 2026.
