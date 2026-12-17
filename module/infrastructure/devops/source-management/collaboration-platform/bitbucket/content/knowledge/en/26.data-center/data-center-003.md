# Assessing System Requirements and the Supported Platforms Matrix

> **Module:** COLLABORATION_BITBUCKET — learn to organize collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, and code reviews; apply merge checks, Bitbucket Pipelines, webhooks, runners, and security measures to manage code changes and team releases.  
> **Chapter:** Data Center.  
> **Scope:** **Self-managed Bitbucket Data Center**, including single-node or cluster, Bitbucket Mesh, database, shared home, OpenSearch, Git clients, and CI/CD integrations. Bitbucket Cloud requirements do not substitute for Data Center support matrices.  
> **Matrix snapshot date:** **December 15, 2026**. Versions, end-of-support dates, and supported platforms are subject to change. Always open the documentation for the exact **target version** before purchasing infrastructure, installing, or upgrading. User counts, node counts, repo counts, and sizing configurations in this lesson are **training assumptions**, not Atlassian-guaranteed configurations.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish Bitbucket Cloud, Bitbucket Data Center, and legacy Bitbucket Server; choose the right installation docs, licensing, and support lifecycle.
2. Read **Supported platforms**, **Upgrade matrix**, **Release notes**, and **End of support policy** for a specific version.
3. Evaluate a stack of Bitbucket, Java, operating system, database, Git server/client, Git LFS, OpenSearch, browser, and plugins.
4. Explain the difference between **platform minimum** and **production sizing**; avoid treating the 3 GB minimum RAM as enterprise sizing.
5. Estimate resources based on user count, repo size, Git clone/fetch concurrency, CI parallelism, database, cache, and Mesh.
6. Design a single-node or cluster architecture including load balancer, application nodes, external database, shared home, and remote search server.
7. Understand NFS/shared home requirements and storage options when **all Git repositories have been migrated to Bitbucket Mesh**.
8. Identify breaking changes in Bitbucket 10.x and 11.0, especially Java 25, app packaging, runtime plugin transformation, and OpenSearch.
9. Build a compatibility matrix for Marketplace apps, custom plugins, Jenkins/Bamboo, reverse proxies, backup/restore, and CI clients.
10. Build a preflight checklist, staging tests, maintenance plan, rollback, and acceptance criteria before promoting a new version to production.
11. Evaluate Bitbucket Data Center end-of-support and commercial planning within the Atlassian Data Center lifecycle.
12. Practice a system evaluation exercise with **SUPPORTED / LIMITED / DEPRECATED / UNSUPPORTED / CONFLICT / UNKNOWN** statuses and clear evidence.

## 1. Choosing the Right Product and Deployment Type

The name "Bitbucket" can refer to different products and operating models. System requirements cannot be inferred from the product name alone.

| Product | Model | Who manages infrastructure? | Documentation needed |
| --- | --- | --- | --- |
| **Bitbucket Cloud** | SaaS operated by Atlassian | Atlassian operates the service; customers manage workspaces, access, pipelines, and integrations | Bitbucket Cloud docs, Cloud REST API, Cloud plans/features |
| **Bitbucket Data Center** | Self-managed, single-node or clustered | Organization operates app nodes, DB, shared storage, search, network, backups, upgrades | Version-specific Supported platforms, Data Center requirements, release notes |
| **Bitbucket Server** | Former single-node deployment product name | Customer self-managed | Historical docs and end-of-support notices; do not use as a new target |
| **Bitbucket Data Center on Kubernetes** | Self-managed via Helm chart/containers | Organization manages Kubernetes cluster and infrastructure; Atlassian supports product-specific boundaries | DC 11.0 supported platforms, official Helm chart, Kubernetes support disclaimer |
| **Bitbucket Data Center on AWS/Azure** | Self-managed cloud infrastructure | Organization/cloud provider manages infrastructure under shared responsibility | Data Center docs and corresponding reference deployments |

**Do not mix Cloud and Data Center matrices.** A Cloud feature may not exist in Data Center or may be configured differently; Git/Java/database versions for Bitbucket Data Center must come from the **Supported platforms page for that exact Data Center version**.

Bitbucket Data Center can run on **a single node** if the organization does not yet need high availability/disaster recovery. Choosing a Data Center license does not force you to build a cluster immediately. Clustering is an architectural decision to meet uptime, scalability, and resilience goals.

## 2. Current Versions and Support Matrix as of December 15, 2026

### 2.1. Latest Release and LTS

Per Atlassian release notes:

- **Bitbucket Data Center 11.0**, released **December 8, 2026**, is a platform release running on **Atlassian Data Center Platform 9**.
- **Bitbucket Data Center 10.2**, released **March 3, 2026**, is designated as **Long Term Support (LTS)**.
- Bitbucket 10.5 released September 29, 2026; 10.4 released July 21, 2026; 10.3 released May 12, 2026.
- Release 11.0 introduces breaking changes for Marketplace/in-house apps and runtime; do not treat it as a routine bug-fix upgrade.

| Version | Release date | Classification | End of Support (EoS) | Status at Dec 15, 2026 |
| --- | --- | --- | --- | --- |
| **11.0** | Dec 8, 2026 | Platform release | **Dec 8, 2028** | Supported |
| **10.5** | Sep 29, 2026 | Feature release | **Sep 29, 2028** | Supported |
| **10.4** | Jul 21, 2026 | Feature release | **Jul 21, 2028** | Supported |
| **10.3** | May 12, 2026 | Feature release | **May 12, 2028** | Supported |
| **10.2** | Mar 3, 2026 | **LTS** | **Mar 3, 2028** | Supported; LTS |
| **10.1** | Nov 20, 2025 | Feature release | **Nov 20, 2027** | Supported |
| **10.0** | Sep 8, 2025 | Major release | **Sep 8, 2027** | Supported |
| **9.6** | Mar 18, 2025 | Feature release | **Jan 18, 2027** | Supported; nearing EoS |
| **9.5** | Jan 7, 2025 | Feature release | **Jan 7, 2027** | Supported; nearing EoS |
| **9.4** | Dec 3, 2024 | LTS | **Dec 3, 2026** | **End of Support reached** |

Atlassian's support policy generally supports feature/LTS releases for two years from initial release. Once a version reaches EoS, Atlassian no longer provides support for it. An LTS release suits organizations with slower, complex upgrade cycles, but **LTS does not mean the latest version or indefinite support**.

**Assessment examples as of December 15, 2026:**

- A system running 9.4 passed EoS on December 3, 2026: plan an upgrade and manage support risk.
- A system running 9.5 or 9.6 is still supported on the assessment date, but has only weeks remaining.
- A system running 10.2 is supported through March 3, 2028 and is the current LTS listed by Atlassian.
- A system running 11.0 is supported through December 8, 2028, but must pass breaking-change and compatibility checks before selection.

### 2.2. How Do LTS, Feature Releases, and EoS Differ?

| Concept | Meaning | Planning impact |
| --- | --- | --- |
| **Feature release** | Release adding features, improvements, and bug fixes | May require plugin/integration updates and testing new features |
| **Platform release** | Release that may change underlying platform/runtime, frameworks, dependencies, or compatibility | Must review release notes, API changelogs, Marketplace app compatibility, and test deeply |
| **LTS** | Long-term support release under Atlassian policy | Suits slower upgrade cadences; still requires applying security fixes and planning for EoS |
| **Bug-fix release** | Patch release within a version branch | Still requires reading release notes; do not assume every bug-fix is zero-downtime |
| **End of Support** | Milestone when Atlassian stops supporting a release | No more official support; must upgrade or handle risk per policy |

**Do not pick an LTS solely for the "LTS" label.** Check Marketplace apps, database, Java, Git, search server, internal plugins, backup/restore, and feature needs. An LTS may offer a stable support window yet still be incompatible with an old dependency or a needed feature.

### 2.3. Product EOL and the Bitbucket Data Center Exception

Atlassian announced a **Data Center End of Life** plan for affected Data Center products with a general milestone of **March 28, 2029, 23:59 PST**. Per the announcement, starting **March 30, 2026**, new customers can no longer purchase new Data Center subscriptions or new Data Center Marketplace apps; existing customers can purchase new subscriptions/apps and expand subscriptions until **March 30, 2028, 23:59 PST**. Affected products transition to read-only at end of life per the notice.

**Bitbucket and Bamboo Data Center are explicitly named exceptions by Atlassian:** these two products **do not reach end of life at the general 2029 EOL milestone**. Existing Bitbucket/Bamboo Data Center customers gain access to the **Bitbucket Hybrid License**, allowing continued use of Data Center alongside Bitbucket Cloud entitlement. Therefore:

- Do not apply March 28, 2029 directly as the date Bitbucket Data Center becomes read-only.
- Do not infer that every Bitbucket version remains supported indefinitely: **per-version EoS in Table 2.1 still applies**.
- Separate technical decisions (supported versions, platform compatibility) from commercial decisions (licensing/renewal/Hybrid License terms).
- Verify eligibility and license terms with Atlassian/partners before budgeting or long-term planning; policies can change.

Official sources: [Atlassian Data Center End of Life](https://www.atlassian.com/licensing/data-center-end-of-life) and [Atlassian End of Support Policy](https://confluence.atlassian.com/support/atlassian-support-end-of-life-policy-201851003.html).

## 3. Platform Matrix: Which Components Must Be Compatible?

For a specific Bitbucket Data Center version, check at minimum:

1. Bitbucket version and release-specific upgrade notes.
2. Operating system, kernel, libc, CPU architecture.
3. The Java runtime **Bitbucket actually uses**.
4. Database engine and exact major/minor version.
5. Git server version, Git client version, Git LFS client.
6. Search engine (OpenSearch/compatibility).
7. Browser/client requirements.
8. Load balancer, reverse proxy, NFS/shared home, cloud storage.
9. Marketplace apps, custom plugins, and in-house integrations.
10. Jenkins/Bamboo/CI, REST API consumers, and automation.
11. License/support lifecycle and security advisories.

### 3.1. Reading Support Indicators

Atlassian Supported platforms distinguishes:

| Status | Interpretation | Action |
| --- | --- | --- |
| **SUPPORTED** | Supported for that specific version | Eligible for target design; still test actual configuration |
| **LIMITED** | Usable for evaluation, not for production | Do not select for production |
| **DEPRECATED** | Temporarily supported, planned for removal in a later release | Plan replacement before upgrading further |
| **UNSUPPORTED / ERROR** | Not supported or has known compatibility issues | Exclude from target design |
| **CONFLICT** | Public Atlassian documentation sources disagree | Do not guess; confirm with Atlassian Support before purchasing/upgrading |
| **UNKNOWN** | No official evidence for this combination | Do not approve deployment yet |

A platform may be supported on **Bitbucket 10.5** yet unsupported on **11.0**. Always tie status to the exact version rather than writing generic notes like "PostgreSQL supported" or "Java supported."

## 4. Bitbucket Data Center 11.0 Platform Matrix

The tables below are a snapshot of **Supported platforms – Bitbucket Data Center 11.0** and release notes published by Atlassian at the time of writing. This is a starting matrix for evaluation; it does not replace reading the official support page at deployment time.

### 4.1. CPU, RAM, and Operating System

| Component | 11.0 details | How to evaluate |
| --- | --- | --- |
| CPU architecture | x86-64 | Do not assume ARM64 is supported simply because a container runtime executes it |
| Minimum CPU | 2+ cores | Baseline floor, not production sizing |
| Listed minimum RAM | 3 GB available memory | Atlassian gives a reference split of 1 GB for Bitbucket plus 2 GB for Git operations; do not use as a production target |
| Linux | Kernel 2.6.17+ and glibc 2.7+ per support page | E.g., RHEL 8/9, Ubuntu LTS, AWS Linux; check actual distribution/kernel |
| macOS | Evaluation only | Do not use for production |
| Windows Server | No longer a supported production environment since Bitbucket 8.0 | Use Linux per supported platforms |
| Dedicated service user | Production should run under a dedicated account | Do not run the application day-to-day as root |

### 4.1.1. Containers and Kubernetes

Atlassian provides Docker images/templates and **official Helm charts** for Bitbucket Data Center. Distinguish support boundaries:

- Atlassian supports **Bitbucket product** issues when using official Docker templates/Helm charts.
- Atlassian does not support the Docker engine itself or arbitrary Kubernetes environment issues.
- When customizing Kubernetes deployments, verify against the official Helm chart, support disclaimer, persistent storage, networking, ingress/load balancer, secrets, and backup/restore.
- Do not assume a Kubernetes distribution, CSI driver, or storage class is supported simply because pods start.

**3 GB is not a recommended production configuration.** It is the minimum listed in supported platforms; production sizing must account for concurrent clones, repository size, CI workload, database, search, and Mesh.

### 4.2. Java Runtime and Bitbucket 11.0 Changes

| Bitbucket version | Supported Java / key note |
| --- | --- |
| 10.x | Per supported platforms for each 10.x release; do not back-apply 11.0's Java 25 to 10.x |
| **11.0** | **Requires Java 25**; Java 21 removed from support |

The Bitbucket installer can install a supported OpenJDK JRE dedicated to Bitbucket. If the organization **manages Java separately**, you must install and configure Java 25 on **every Bitbucket node** before starting 11.0.

Check with:

```bash
java -version
```

This command only shows Java on the shell's PATH. Bitbucket may use a JRE inside its installation directory or a custom service configuration; verify the **actual runtime of the Bitbucket process** via startup logs/system information and node configuration rather than concluding from terminal `java -version` alone.

### 4.3. Supported Databases

| Database | Supported platforms 11.0 | Important notes |
| --- | --- | --- |
| PostgreSQL | **16–18** | Check driver, collation, encoding, connection limits, and upgrade path |
| Oracle | **19c, 23ai** | Cross-check Oracle edition/patches against supported platforms |
| Amazon Aurora PostgreSQL | **16–17** | PostgreSQL-compatible configuration; one writer, optional replication to readers |
| Azure PostgreSQL Flexible Server | **Single primary node** per supported platforms page | Do not generalize to arbitrary Azure PostgreSQL topologies |
| Microsoft SQL Server | Supported platforms page lists **2019 and 2022** | See documentation conflict warning below |
| H2 bundled | Evaluation only for Data Center | Do not use H2 instead of an external DB in a production cluster |
| HSQLDB | Unsupported for Data Center; long deprecated | Do not use |
| MySQL | Atlassian states unsupported/not recommended for Bitbucket Data Center due to deadlocks under high load | Do not choose for new designs |

A Data Center cluster needs an external, shared database with sufficient connection capacity for all application nodes. Installation docs note Bitbucket can use up to about **80 database connections per cluster node** by default; default DB connection limits may be too low. DBAs must calculate total connections, pooling, other consumers, and headroom. Do not generalize into "every clustered database type is supported": Atlassian documents specific HA models such as **Amazon RDS Multi-AZ** and **Aurora PostgreSQL one writer, one or more readers**; confirm the exact engine/topology in Supported platforms and deployment guides.

**SQL Server 2025 documentation conflict:** The 11.0 release notes explicitly state **Microsoft SQL Server 2025 support was added**; however, the 11.0 Supported platforms table currently lists **SQL Server 2019 and 2022**. The two official pages disagree. Therefore:

1. Do not mark SQL Server 2025 Supported based on one page alone.
2. Mark **CONFLICT** in the internal matrix.
3. Open an Atlassian Support case requesting official confirmation for Bitbucket 11.0, SQL Server 2025, driver, and deployment topology.
4. Retain the ticket/response as evidence before finalizing architecture.

### 4.4. Search Server and Changes Since Bitbucket 10.0

| Component | 11.0 support | Notes |
| --- | --- | --- |
| OpenSearch | **2.x, 3.x** | Remote search server |
| Amazon OpenSearch Service | OpenSearch 2.x | Verify service compatibility |
| Elasticsearch 7 | Unsupported since Bitbucket 9.0 | Do not reuse old Elasticsearch clusters without compatibility |
| Bundled OpenSearch | No longer bundled since **Bitbucket 10.0** | Must deploy and connect a remote search server |

A Data Center cluster needs a remote search server connected to the cluster. The search server can be standalone or a cluster behind a load balancer; the Bitbucket cluster uses **one remote connection to the shared search server**. Do not confuse "the search server can be clustered" with each Bitbucket app node configuring its own separate search server.

### 4.5. Git Server, Git Client, and Git LFS

| Component | 11.0 matrix | Status/notes |
| --- | --- | --- |
| Git server 2.54.x | Supported from Bitbucket 10.3.1+ | Suitable for 11.0 per current table |
| Git server 2.50.x | Supported | Verify exact build |
| Git server 2.49.x | Supported | Verify exact build |
| Git server 2.46.x–2.47.x | Supported | Verify exact build |
| Git server 2.42.x | Supported | Older release; consider upgrading per security policy |
| Git server 2.48.x | **Unsupported** | Atlassian documented regressions |
| Git server 2.51.x–2.53.x | **Unsupported / Error** in current matrix | Do not use solely because the version number is higher than 2.50 |
| Git server 2.43.x–2.45.x | Deprecated / not recommended | Performance regressions with certain clones/fetches |
| Git client | 1.8.4.3+ in table | Latest Git compatible with server is recommended |
| Git LFS client | 3.0.0+, 2.0.0+, 1.1.0+ listed | Verify LFS compatibility with server release |

The Supported platforms page also lists supporting tools such as **Perl 5.8.8+** and **OpenSSH 7.2+**. Check these in actual Git/SSH environments; they do not replace checking Git server/client compatibility.

**Higher version numbers do not always imply support.** For instance, Git server 2.51–2.53 may be unsupported even though its version number exceeds Git 2.50.x.

Additional notes:

- Atlassian recommends against Git 2.42.2, 2.43.4, 2.44.1, and 2.45.1 because clone protection behavior can cause errors or block forks.
- Git 2.43–2.45 contains regressions affecting certain clone/fetch types.
- Git for Windows **2.50.windows** has a bug causing `git clone` to hang intermittently at Receiving objects; Atlassian advises using `2.50.windows.2`, which fixes it.
- Clients and Git server must be compatible. Do not check only the Git version on app nodes while ignoring developer, Jenkins/Bamboo, and runner Git clients.

### 4.6. Browsers, CI/CD, and Secret Managers

| Component | 11.0 details | How to evaluate |
| --- | --- | --- |
| Desktop browsers | Latest stable Chrome, Firefox, Edge, Safari | Do not use legacy Microsoft Edge |
| Minimum browser resolution | 1100 px | Check user environments if using kiosks/VDI |
| Jenkins | 2.162+ listed | Needs Bitbucket Integration plugin; Application Link for full Integrated CI/CD |
| Bamboo | 5.6–6.10 limited integration; **7.0+** for Integrated CI/CD | Check version and AppLink |
| AWS Secrets Manager | Plaintext/structured secret options per supported platforms | Design credentials and IAM per documentation |
| HashiCorp Vault | **KV v2** | KV engine V2 is the listed version |

The Jenkins/Bamboo numbers above are what Bitbucket docs list for integration support. Do not treat them as a recommendation to run an outdated CI server in production; check support lifecycles for Jenkins/Bamboo and corresponding plugins before connecting.

## 5. System Architecture: Single-Node vs. Data Center Cluster

### 5.1. Single-Node Deployment

Suitable when:

- The system is small or in evaluation.
- The organization does not yet require active/active high availability.
- Planned maintenance windows/downtime are acceptable.
- Tested backup/restore and a disaster recovery plan exist.

A single node **does not create high availability on its own**. A Data Center license does not remove single points of failure at the host, database, or storage level.

### 5.2. Multi-Node Cluster

A typical architecture:

```mermaid
flowchart TB
    USERS["Developers / Git clients / CI"] --> LB["Load balancer\nHTTP(S) + SSH TCP\nSticky sessions"]
    LB --> APP1["Bitbucket app node 1"]
    LB --> APP2["Bitbucket app node 2"]
    LB --> APP3["Bitbucket app node 3"]
    APP1 <--> APP2
    APP2 <--> APP3
    APP1 <--> APP3
    APP1 --> DB["Shared external database"]
    APP2 --> DB
    APP3 --> DB
    APP1 --> SHARED["Shared home / NFS"]
    APP2 --> SHARED
    APP3 --> SHARED
    APP1 --> SEARCH["Remote OpenSearch"]
    APP2 --> SEARCH
    APP3 --> SEARCH
    APP1 --> MESH["Bitbucket Mesh nodes (if deployed)"]
    APP2 --> MESH
    APP3 --> MESH
```

Components:

| Component | Role | Key requirements |
| --- | --- | --- |
| Load balancer | Entry point for HTTP(S) and SSH | HTTP mode + TCP mode, sticky sessions |
| Application nodes | Run Bitbucket web/app and Git request orchestration | Dedicated machines, identical version, synchronized clocks/timezone |
| External database | Store application metadata | Supported DB; shared, dedicated, low network latency |
| Shared home | Store repositories/config/attachments/avatars/plugins in traditional model | High-performance storage, single shared mount point |
| OpenSearch | Shared search server | Remote search; supported version |
| Bitbucket Mesh | Distribute/store Git repositories when architecture uses Mesh | Dedicated nodes, fast storage and network |
| Local home/cache | Per-app-node caches, logs, temporary files | Never share entire local home between nodes |

### 5.3. Load Balancer and Network

The load balancer must:

- Support **HTTP mode** for web traffic and **TCP mode** for SSH traffic.
- Support **session affinity/sticky sessions**.
- Have high-bandwidth, low-latency LAN connections to app nodes.
- Have health checks to stop sending requests to unhealthy nodes.
- Commonly terminate TLS/HTTPS at the load balancer per organizational security/performance design.

Only the load balancer URL needs to be exposed to users. App nodes, database, shared filesystem, and search server do not need Internet exposure. Use firewalls/network segmentation so only authorized nodes reach the cluster/Hazelcast port **5701**; do not expose internal cluster ports to user networks.

### 5.4. Shared Home, Local Home, and Bitbucket Mesh

In a cluster:

- Only **`$BITBUCKET_HOME/shared`** is share-mounted at the identical path.
- Remaining directories—including local home, cache, logs, and temporary files—must be node-local.
- Shared home holds repository data, configuration, attachments, avatars, and plugins in the traditional model.
- Local nodes retain caches, logs, and temporary files.

If **all Git repositories have not yet migrated to Bitbucket Mesh**, the shared filesystem requires high-performance storage, a dedicated server, same data center, high-speed LAN, a single NFS mount point, and an NFS lock service.

If **all Git repositories have migrated to Mesh**, Atlassian lists additional shared-home filesystem options including NFSv4, Amazon EFS, Amazon FSx for NetApp ONTAP NFS, FSx for OpenZFS, and FSx for Lustre. The condition "all repositories migrated" is critical; do not apply this storage list while any repository remains on traditional shared home.

### 5.5. Bitbucket Mesh: Dedicated Requirements

Per Bitbucket Data Center requirements:

- At least **4 CPUs/vCPUs** per Mesh node is recommended.
- At least **8 GB RAM** is recommended, often more depending on repository page cache.
- Filesystem must handle many small files well; evaluate XFS and inode counts, not just GB capacity.
- Use storage with high random read/write performance.
- Networking between app nodes and Mesh nodes, as well as among Mesh nodes, should be **10 GbE or better**.
- Fewer well-resourced Mesh nodes can outperform many under-resourced nodes.

Do not mechanically fold Mesh resources into application node RAM; Mesh nodes are a distinct role requiring separate sizing.

## 6. Production Sizing: From Workload to CPU, RAM, Disk, and Network

### 6.1. Why Is 3 GB RAM Not Production Sizing?

The Supported platforms page lists x86-64, 2+ cores, and 3+ GB available RAM. That is the minimum baseline. Production also needs resources for:

- Bitbucket's JVM.
- Git server processes running **outside the JVM**.
- Concurrent clones/fetches and initial pushes.
- Third-party apps, indexing, and search.
- OS, filesystem page cache, logs, and monitoring agents.
- Database, OpenSearch, and Mesh (if separated onto dedicated nodes, size those nodes separately).

Setting JVM heap excessively high can starve Git processes of RAM. Atlassian notes **1–2 GB heap is often sufficient** for the Bitbucket JVM in typical setups; measure apps/plugins before altering it. Git processes are not constrained by JVM **-Xmx**.

### 6.2. Estimating from Concurrent Clones

Atlassian provides **rough guidelines**:

- Estimate the number of concurrent clone operations occurring regularly (especially driven by CI).
- Add roughly **1 CPU per 2 concurrent clone operations**.
- Estimate memory for Git clone operations via the approximation:

\[
M_{\text{Git}} \approx 1.5 \times C \times \min(R,700\text{ MB})
\]

Where:

- \(C\): number of concurrent clone operations.
- \(R\): average repository size (MB).
- The result is **estimated memory for Git clone work**, not total cluster RAM or total app JVM RAM.

**Training example:** 500 MB average repo, 4 concurrent clones:

\[
M_{\text{Git}} \approx 1.5 \times 4 \times 500 = 3000\text{ MB}
\]

If average repo is 1 GB, the formula caps at 700 MB:

\[
M_{\text{Git}} \approx 1.5 \times 4 \times 700 = 4200\text{ MB}
\]

These calculations are starting points only. Measure real CPU, RSS, GC, clone duration, repository size distribution, and peak CI concurrency in staging/production load tests.

### 6.3. CPU and CI Concurrency

Cloning is CPU-intensive because the server builds packfiles and compresses objects. CI running parallel stages can trigger many simultaneous clones.

Measure:

- Peak concurrent clones/fetches.
- Number of large repos and repos with heavy binary history.
- Pipeline trigger frequency.
- Concurrent stages/jobs on Jenkins/Bamboo.
- HTTPS/SSH ratio, TLS termination, and auth latency.
- CPU utilization/steal time and Git pack generation duration.

If adding app nodes leaves a shared DB or storage saturated, throughput may not scale linearly. Identify bottlenecks before scaling horizontally.

### 6.4. Disk and I/O

- Git repository data resides on the filesystem; low latency and high IOPS accelerate repository operations.
- High storage throughput with high latency can still perform poorly for Git operations.
- SCM cache on each app node can store generated packs to serve subsequent clones, reducing CPU/RAM load.
- Atlassian recommends, where possible, disk capacity for **`$BITBUCKET_HOME/caches`** equal to **`$BITBUCKET_HOME/shared/data/repositories`**.
- Monitor disk usage, inode exhaustion, IOPS, latency, and NFS server process capacity.
- Never allow logs, temp files, backups, or build artifacts to fill the partition holding Git repositories.

### 6.5. Network and Database

**Network:**

- There is no single fixed bandwidth threshold for all deployments.
- Full-history clones, CI concurrency, and repo size heavily influence bandwidth.
- Cluster NFS shared-home is very sensitive to network latency.
- Where possible, separate NICs/networks for client-facing traffic and NFS/shared-storage traffic.

**Database:**

- The DB stores metadata; repository data primarily lives on the filesystem.
- DB size depends on repository count and commit count, not directly proportional to Git object size.
- Atlassian provides a rough guideline:

\[
DB_{\text{size}} \approx 100 + \frac{\text{total commits}}{2500}\text{ MB}
\]

This is a rough storage estimate, not a replacement for capacity planning covering connections, IOPS, backups, transaction rates, or retention. Isolate the database on dedicated hosts/VMs when needed to avoid CPU, RAM, and disk I/O contention with the Bitbucket app.

## 7. Evaluating Compatibility for a Specific System

### 7.1. Gather Inventory Before Reading the Matrix

| Group | Data to collect | Source |
| --- | --- | --- |
| Bitbucket | Version, build number, license, node count | Administration/System information |
| Java | Actual runtime of Bitbucket process, vendor, version | Startup logs/process/system info |
| OS | Distribution, version, kernel, glibc, architecture | OS inventory |
| Git | Server Git, Git clients on CI/developer nodes | Bitbucket diagnostics, `git --version` |
| Git LFS | Client version, endpoint, usage | CI/developer environments |
| Database | Engine, exact version, edition, driver, topology | DBA inventory |
| Search | OpenSearch version, topology, authentication | Search cluster inventory |
| Plugins | App key, vendor, version, criticality | Manage apps / Marketplace |
| CI/CD | Jenkins/Bamboo version, plugins, AppLinks, runners/agents | CI administration |
| Storage | Shared home, local home, NFS version, Mesh migration status, IOPS | Storage/network inventory |
| Network | LB, ports, TLS, DNS, firewalls, latency | Network diagrams/configuration |
| Browser | Supported browsers and versions used by teams | Endpoint management |
| Lifecycle | EoS date, LTS, maintenance, renewal plan | Atlassian End of Support Policy |

### 7.2. Compatibility Matrix Template

Every row should include **actual version**, **target version**, **official evidence**, **status**, and **owner**.

| Component | Actual | Target requirement | Status | Evidence / owner |
| --- | --- | --- | --- | --- |
| Bitbucket | 9.6.x | 11.0 | REVIEW | Upgrade matrix / platform owner |
| Java | 21 | Java 25 | UNSUPPORTED for 11.0 | Release notes / app owner |
| OS | RHEL 8 x86-64 | Supported Linux, kernel/glibc compliant | VERIFY | OS team |
| PostgreSQL | 15 | 16–18 | UNSUPPORTED from 10.0+ | Supported platforms / DBA |
| SQL Server | 2022 | 11.0 matrix conflict for 2025 | CONFLICT / VERIFY | Atlassian Support / DBA |
| Git server | 2.52.x | 2.54.x or another supported version | UNSUPPORTED | Supported platforms / Git admin |
| OpenSearch | 1.x | 2.x or 3.x | UNSUPPORTED from 9.0+ | Search owner |
| Marketplace app | 4.2 | 11.0 compatible build | UNKNOWN until vendor check | App owner |
| Jenkins plugin | Legacy | Current compatible plugin | VERIFY | CI owner |
| Shared storage | Windows NFS | Supported NFS configuration | UNSUPPORTED | Storage owner |

Actual values above are **hypothetical examples**. Never treat a sample table as an inventory of a real system.

### 7.3. Calculating Overall System Status

- If any **required** component is unsupported, the system is not ready even if all other components are supported.
- If official sources conflict, keep status **CONFLICT** rather than picking whichever source looks more convenient.
- If plugin compatibility lacks evidence, status is **UNKNOWN**, not PASS.
- If a platform is deprecated yet still supported on the target version, record a replacement deadline and risk acceptance.
- Record version, timestamp, and evidence links so future reviews are reproducible.

## 8. Upgrade Matrix: Evaluating Source Version → Target Version

### 8.1. Do Not Compare Version Numbers Alone

An upgrade can simultaneously alter:

- Java runtime.
- Git server compatibility.
- Database version support.
- Search engine and external OpenSearch requirements.
- Plugin packaging/runtime transformation.
- REST APIs, web frameworks, and UI.
- Mesh properties and metrics.
- Backup/restore, cluster rolling-upgrade, and maintenance procedures.

Therefore, review the **Upgrade matrix**, **Release notes**, and **Upgrade guide** for the target version; never use a generic "N → N+1" table for every combination.

### 8.2. Notable Changes in Bitbucket 11.0

| 11.0 change | Impact |
| --- | --- |
| Runs on Atlassian Data Center Platform 9 | Breaking changes for Marketplace and in-house apps |
| Requires Java 25 | Java 21 is no longer supported |
| Runtime plugin transformation removed | Apps still relying on it are disabled upon upgrade |
| Certain libraries no longer exported to apps | Apps must bundle their own dependencies |
| Apps must build with JDK 25 | App developers must upgrade toolchains and test APIs |
| Mesh repository import/export | Enables moving repos between Mesh clusters/sidecars via new APIs |
| SQL Server 2025 added in release notes | Must resolve conflict with Supported platforms page currently listing 2019/2022 |

**Do not upgrade production to 11.0 before checking every critical app.** An app may still appear on the Marketplace while the currently installed version is incompatible with Platform 9.

### 8.3. Upgrade Paths and Downtime

The Atlassian upgrade guide notes you can update from earlier Bitbucket Data Center versions to a newer version without a forced step-by-step upgrade path. This **does not mean** any version can be upgraded directly without preparation.

- Read version-specific upgrade notes and release notes for the target version.
- For major/platform releases, create a staging copy and test the upgrade.
- Cluster bug-fix upgrades may support zero downtime in specific documented scenarios; do not generalize this into a zero-downtime guarantee for every major/minor release.
- Verify app compatibility, database, Java, Git, OpenSearch, and integrations prior to the maintenance window.
- Perform a full backup and test restore before upgrading production.

## 9. Preflight Checklist Before Deployment or Upgrade

### 9.1. Infrastructure and Data

- [ ] Target version is within support lifecycle with valid license/maintenance.
- [ ] OS, kernel, glibc, CPU architecture meet supported platforms.
- [ ] Actual Java runtime on each node matches required version.
- [ ] Git server/client and Git LFS are compatible.
- [ ] Database engine/version/driver/topology are supported; connection pools are sufficient.
- [ ] OpenSearch version and authentication are supported.
- [ ] Shared home/NFS/Bitbucket Mesh meet topology and performance requirements.
- [ ] Load balancer HTTP/TCP, sticky sessions, health checks, and TLS are configured properly.
- [ ] Cluster node clocks/timezones are synchronized; Hazelcast firewall allows only authorized nodes.
- [ ] CPU/RAM/disk/IOPS/inodes/network have capacity based on real workload.
- [ ] Backups of DB, shared home, configuration, and relevant LFS/attachments are complete.
- [ ] Restore rehearsal succeeded in a non-production environment.

### 9.2. Applications and Integrations

- [ ] All Marketplace apps have compatible versions for the target release.
- [ ] In-house apps are built/tested against the new JDK and APIs/frameworks.
- [ ] Apps do not rely on runtime plugin transformation when upgrading to 11.0.
- [ ] Jenkins/Bamboo plugins, Application Links, and webhook consumers are verified.
- [ ] REST API clients, custom hooks, Git integrations, and automation are tested.
- [ ] Search indexing/reindexing plan and expected duration are documented.
- [ ] Monitoring, alerting, backup jobs, and log forwarding are verified.

### 9.3. Change Window and Rollback

- [ ] Owner, approver, downtime window, and communication plan are defined.
- [ ] Staging upgrade ran on a production-like copy.
- [ ] Smoke tests pass for clone/fetch/push, PRs, permissions, search, CI, and webhooks.
- [ ] Pre-upgrade version/build number, DB schema state, app versions, and config are recorded.
- [ ] Rollback procedure has an assigned owner and backup data has been restore-tested.
- [ ] Do not assume simple binary downgrade after DB schema migrations.
- [ ] Explicit **abort** criteria exist if health checks, data integrity, or app compatibility fail.
- [ ] Post-upgrade, verify all nodes share the identical version and cluster health is stable.

## 10. Requirements Assessment Example: Commerce Organization

### 10.1. Hypothetical Demand

- 1,200 developer/engineer accounts.
- 4,000 repositories.
- 12,000 pull requests/month.
- 20 concurrent CI clones during peak hours.
- Average repo 500 MB, with several multi-GB large repos.
- Jenkins for builds, OpenSearch for code search.
- HA requirements and short maintenance windows.

This is an illustrative workload. Never derive exact node counts solely from user counts; use **concurrent operations, repo sizes, CI behavior, and load profiles**.

### 10.2. Design Questions

1. Do the 20 concurrent clones occur simultaneously or only as brief peaks?
2. Does CI run parallel stages that spawn additional clones?
3. Does repository data reside on shared home or is it fully migrated to Mesh?
4. Which PostgreSQL/Oracle/SQL Server engine is used, and are version/driver supported?
5. Does the OpenSearch cluster have enough RAM/disk and a single remote connection from the Bitbucket cluster?
6. Can app nodes reach DB, shared home, search, and Mesh over low-latency networks?
7. Which plugins perform business-critical functions, and is 11.0 compatibility confirmed?
8. Is disaster recovery required in another zone/region?
9. Do backups and restores meet RPO/RTO?
10. Can the team stay on LTS 10.2 or does it need feature/Platform release 11.0?

### 10.3. Rough Sizing Calculation for Git Clones

With 20 concurrent clones and 500 MB average repo:

- Rough CPU guideline: 1 CPU per 2 concurrent clones → roughly **10 CPUs for clone concurrency** per rule of thumb.
- Rough Git memory: \(1.5 \times 20 \times 500 = 15{,}000\) MB (~15 GB) for Git clone workload.

**15 GB is not total app node RAM.** You must also include JVM, OS, caches, plugin overhead, peak variance, and other Git operations. Workload can be distributed across cluster nodes and Mesh, then validated with load tests measuring CPU, memory, clone latency, storage IOPS, and NFS latency.

### 10.4. Proposed Architecture for Testing

- Dedicated load balancer, HTTP(S) + SSH TCP, sticky sessions.
- Application nodes on identical versions and equivalent specs, NTP synchronized.
- Supported external PostgreSQL/Oracle/SQL Server; never MySQL.
- Remote OpenSearch 2.x/3.x.
- High-performance NFS shared home if repositories remain; if all repos are migrated to Mesh, evaluate storage alternatives.
- Mesh nodes with at least 4 vCPUs, 8 GB RAM, and 10 GbE; actual sizing driven by repo count/throughput.
- SCM cache and local SSD/cache tailored to clone workload.
- Compatible Jenkins plugin/AppLink; throttle CI concurrency based on load test findings.
- Monitoring for app JVM, Git processes, DB pool, OpenSearch, Mesh, NFS latency, disk/inodes, clone duration, and 5xx/errors.

This is a **target architecture for testing**, not an approved configuration or benchmark.

## 11. Quick Verification via Commands and Admin Pages

The commands below aid inventory collection; they do not replace verifying the exact version actually used by the Bitbucket process.

### 11.1. Checks on a Linux Node

```bash
# Operating system and architecture
uname -a
uname -m
getconf GNU_LIBC_VERSION

# Java and Git available in current shell
java -version
git --version

# Filesystem and mount information
df -h
df -i
findmnt

# NFS mount details (when NFS is used)
nfsstat -m

# OpenSearch endpoint reachability (use approved endpoint)
curl -sS -o /dev/null -w "%{http_code}\n" \
  https://opensearch.example.invalid/
```

`example.invalid` is a hypothetical hostname. Do not run commands on production without authorization; replace endpoints with organization-approved test addresses. `java -version` and `git --version` only report binaries on the shell PATH.

### 11.2. Database Check

With the PostgreSQL client:

```bash
psql --version
```

`psql --version` shows the client version, not the database server version. The DBA must verify server version, JDBC driver, connection capacity, topology, and Bitbucket supported platforms.

### 11.3. Bitbucket Admin Pages

- **Administration / System information:** confirm Bitbucket version/build, environment, and system details.
- **Manage apps / Bitbucket update check:** verify app compatibility for target version.
- **Support Tools / Log analyzer:** scan for issues before upgrading.
- **Cluster administration:** check node membership and health.
- **Repository/Project settings:** verify integrations and repo operations in smoke tests.
- **Marketplace app version history:** confirm compatible vendor releases, not just app names.

## 12. Troubleshooting Compatibility Failures

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Bitbucket 11.0 fails to start | Java 21 or runtime other than Java 25 | Verify actual runtime per node and startup logs |
| App disabled after upgrade | App depends on runtime plugin transformation or lacks Platform 9 compatibility | Update app/transformerless build, check bundled dependencies |
| Database connection fails | Unsupported engine/version/driver, insufficient connection pool | Cross-check Supported platforms and DB logs |
| SQL Server 2025 rejected | Supported platforms page and release notes differ | Open Atlassian Support case; keep status CONFLICT |
| Startup error after OS upgrade | Kernel/glibc/filesystem/NFS compatibility | Check OS supported platforms and storage mounts |
| Search broken after Bitbucket 10 | Assumed OpenSearch was still bundled | Deploy supported remote OpenSearch and configure connection |
| Cluster node fails to join | Hazelcast/network/firewall/clock/timezone | Check port 5701, NTP, timezone, multicast/TCP discovery |
| Users repeatedly logged out | Sticky sessions not working | Check LB session affinity and proxy headers |
| Slow or timed-out clones | CPU/memory/IOPS/NFS/network or high clone concurrency | Measure Git processes, clone load, storage latency |
| Push/fetch fails on specific Git version | Unsupported Git server/client version or regression | Use supported Git versions per matrix |
| Git clone hangs on Windows clients | Git for Windows 2.50.windows bug | Upgrade to 2.50.windows.2 or a supported release |
| DB pool exhausted | Concurrent operations, node count, DB max connections | Measure connection usage and configure pool/DB |
| Mesh GC errors/no space | Insufficient disk/inodes/IOPS | Check filesystem, inodes, and Mesh node resources |
| High NFS latency | Remote storage, slow network, or overloaded server | Measure RTT/IOPS, isolate network, evaluate Mesh migration |
| LFS clone fails to download files | Git LFS client, auth, network, or object store | Check Git LFS client support and endpoint |
| CI integration missing PR/build status | Incompatible Jenkins plugin/Bamboo version/AppLink | Check plugin and Application Link |
| Upgrade finished but search is empty | Index not rebuilt or search service not ready | Follow reindex runbook, monitor remote search health |
| Backup exists yet restore fails | Backed up DB without shared home/config or missing version mapping | Perform full restore per disaster recovery guide |
| EoS passed | System running unsupported version | Create upgrade plan, risk acceptance, and owner |
| Browser renders UI poorly | Outdated browser or low resolution | Use latest stable supported browser and adequate viewport |

## 13. Practical Exercise: Building a Compatibility Matrix for Bitbucket Data Center 11.0

### 13.1. Objective

Learners receive a hypothetical configuration, classify every component against Supported platforms, and compile a remediation list before upgrading.

### 13.2. Hypothetical Inventory

```text
Current Bitbucket: 9.6.2
Target Bitbucket: 11.0.0
OS: RHEL 8 x86-64
Java runtime: OpenJDK 21
Git server: 2.52.0
Git client: 2.50.windows
Database: PostgreSQL 15
Search: Elasticsearch 7
Topology: 3 app nodes, shared NFS, no Mesh
CI: Jenkins + Bitbucket Integration plugin (old build)
Marketplace apps: 14 installed, 3 business-critical
Load: 12 concurrent clones at peak
Repository average: 600 MB
```

### 13.3. Tasks

1. Create a matrix with columns: component, actual version, target requirement, evidence URL, status, risk, owner, remediation.
2. Evaluate Java 21, Git server 2.52, PostgreSQL 15, and Elasticsearch 7 against target 11.0.
3. Check which issue affects Git for Windows 2.50.windows.
4. Read 11.0 release notes to identify app packaging/runtime transformation changes.
5. List information required from vendors for the 3 business-critical Marketplace apps.
6. Check NFS shared-home, network latency, load balancer, Hazelcast, and external DB.
7. Estimate rough CPU/Git memory for 12 concurrent clones and 600 MB repo size.
8. Design staging upgrade tests, backup/restore rehearsal, and smoke tests.
9. Clearly flag **CONFLICT/UNKNOWN** items requiring Atlassian Support or vendor confirmation.
10. Mark Ready only when every required component has evidence.

### 13.4. Submission Matrix Template

```text
Evaluation date:
Source Bitbucket version/build:
Target Bitbucket version/build:
Target release type (feature/platform/LTS):
Target EoS:
License / maintenance:
OS / kernel / glibc:
CPU architecture:
CPU / RAM per app node:
Java runtime actually used:
Git server:
Git clients:
Git LFS:
Database engine/version/driver/topology:
OpenSearch:
Shared home filesystem:
Bitbucket Mesh:
Load balancer / reverse proxy:
CI server / plugin / AppLinks:
Marketplace app inventory:
Concurrent clones / repository size:
Network latency / bandwidth:
Disk IOPS / inode capacity:
Backup and restore evidence:
Security advisories reviewed:
Upgrade test results:
Status by component:
Unresolved conflicts:
Approver:
Go / No-Go decision:
```

### 13.5. Pass Criteria

| Criterion | Evidence |
| --- | --- |
| Distinguishes Cloud and Data Center | Correct docs/license/version selected |
| Version lifecycle | Accurately records LTS/EoS and evaluation date |
| Platform matrix | No unsupported platforms used |
| Java/Git/DB/Search | Versions and vendor support verified |
| Topology | App nodes, DB, shared home, LB, search properly assigned |
| Sizing | Includes concurrent clone, repo size, CPU/RAM/IOPS reasoning |
| Plugins | Vendor/in-house app compatibility confirmed |
| Upgrade safety | Staging, backup/restore, rollback, maintenance plan |
| Evidence | Every PASS has link/ticket/timestamp |
| Risk handling | CONFLICT/UNKNOWN items have owner and deadline |
| Go/No-Go | Blockers not bypassed merely to hit a schedule |

## 14. Self-Check Questions

1. How do Bitbucket Cloud and Bitbucket Data Center differ in who operates infrastructure?
2. Why is a Bitbucket 10.5 supported platforms table insufficient to approve Bitbucket 11.0?
3. What is the latest Bitbucket Data Center version as of December 15, 2026?
4. What does LTS mean for version 10.2?
5. How does End of Support differ from End of Life in Atlassian documentation?
6. Is Bitbucket 9.4 still supported on December 15, 2026?
7. Why is 3 GB RAM not production sizing?
8. Which Java version does Bitbucket 11.0 require, and which did it remove?
9. What happens to apps relying on runtime plugin transformation when upgrading to 11.0?
10. Why must in-house apps be tested on staging?
11. Which databases are listed for Bitbucket 11.0?
12. Why not use H2 as a production database for a Data Center cluster?
13. What documentation conflict currently exists for SQL Server 2025?
14. Starting from which version is OpenSearch no longer bundled with Bitbucket?
15. Is Git server 2.48.x supported?
16. Why can Git 2.51.x–2.53.x not be assumed compatible merely because of higher version numbers?
17. Do Git server and Git client need to match versions exactly?
18. When must Git LFS clients be checked?
19. What is the load balancer's role in a cluster?
20. Why does the load balancer need both HTTP and TCP modes?
21. What problem do sticky sessions solve?
22. Which hosts should be allowed to reach Hazelcast port 5701?
23. Do cluster nodes require clock/timezone synchronization?
24. Why does a Data Center cluster need an external database?
25. How does shared home differ from local home in stored contents?
26. When can additional storage options be used after migrating to Mesh?
27. What considerations apply to Bitbucket Mesh RAM, CPU, storage, inodes, and networking?
28. Why do concurrent clone operations affect CPU and memory?
29. Which variables appear in the rough Git memory sizing formula?
30. Why can increasing JVM heap slow down Git clones?
31. How do disk IOPS and latency affect repository operations?
32. Does shallow cloning in CI reduce remote repository size?
33. Why does database size not scale linearly with Git repository size?
34. Why must backups include both the database and shared home/configuration?
35. Should a plugin lacking a compatibility statement be marked PASS or UNKNOWN?
36. Why does "no mandatory upgrade path" not mean skipping staging tests?
37. What changes does Bitbucket 11.0 introduce under Atlassian Data Center Platform 9?
38. Why check support lifecycles of Jenkins/Bamboo plugins outside Bitbucket?
39. Do Bitbucket and Bamboo Data Center share the same EOL as other Data Center products?
40. When should a matrix with a CONFLICT status be approved for production?

## 15. Official References

### Bitbucket Data Center: Versions, Releases, and Compatibility

- [Supported platforms — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html): Java, OS, databases, Git, LFS, OpenSearch, browsers, and CI/CD integrations.
- [Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html): release date, Platform 9, Java 25, SQL Server 2025, and app breaking changes.
- [Upgrade matrix](https://confluence.atlassian.com/bitbucketserver/upgrade-matrix-966065971.html): comparing versions, features, supported platform changes, and LTS.
- [Bitbucket Data Center upgrade guide](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html): preflight, app compatibility, staging, and upgrading.
- [End of support announcements](https://confluence.atlassian.com/bitbucketserver/end-of-support-announcements-776640855.html): platform deprecations by release.
- [Atlassian End of Support Policy](https://confluence.atlassian.com/support/atlassian-support-end-of-life-policy-201851003.html): support windows and EoS dates per product/version.
- [Atlassian Data Center End of Life](https://www.atlassian.com/licensing/data-center-end-of-life): Data Center lifecycle and Bitbucket/Bamboo exceptions.

### Infrastructure, Cluster, Sizing, and Mesh

- [Install Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html): single-node/cluster, database, NFS, OpenSearch, load balancer, and node setup.
- [Bitbucket Data Center requirements 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-requirements-913477100.html): component requirements, external DB, shared home, Mesh, and remote search.
- [Scaling Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/scaling-bitbucket-data-center-776640073.html): concurrent clones, CPU/RAM, disk, network, database sizing.
- [Clustering with Bitbucket](https://confluence.atlassian.com/bitbucketserver/clustering-with-bitbucket-776640164.html): cluster topology and high availability.
- [Bitbucket Mesh](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-1128304351.html): repository storage and Mesh architecture.
- [Deploy Bitbucket Data Center in AWS](https://confluence.atlassian.com/bitbucketserver/deploy-bitbucket-data-center-in-aws-776640083.html): AWS reference architecture.

### Git, Database, Search, and Integrations

- [Connect Bitbucket to PostgreSQL](https://confluence.atlassian.com/bitbucketserver/connect-bitbucket-to-postgresql-776640056.html): database setup and driver.
- [Connect Bitbucket to SQL Server](https://confluence.atlassian.com/bitbucketserver/connect-bitbucket-to-sql-server-776640055.html): SQL Server connection.
- [Connect Bitbucket to Oracle](https://confluence.atlassian.com/bitbucketserver/connect-bitbucket-to-oracle-776640057.html): Oracle configuration.
- [Install and configure a remote OpenSearch server](https://confluence.atlassian.com/bitbucketserver/install-and-configure-a-remote-opensearch-server-1095774016.html): remote search setup.
- [Installing and upgrading Git](https://confluence.atlassian.com/bitbucketserver/installing-and-upgrading-git-776640049.html): Git server compatibility.
- [Git LFS](https://confluence.atlassian.com/bitbucketserver/git-large-file-storage-lfs-776640052.html): Git LFS client and storage.
- [Integrated CI/CD](https://confluence.atlassian.com/bitbucketserver/integrated-ci-cd-776640040.html): Jenkins/Bamboo integration and Application Links.
- [Checking app compatibility with application updates](https://confluence.atlassian.com/bitbucketserver/checking-app-compatibility-with-application-updates-776640063.html): Marketplace app compatibility checks.

> **Remember:** A Bitbucket Data Center system is considered ready only when **target version, Java, OS, Git, database, OpenSearch, storage, topology, Marketplace apps, and CI integrations all have compatibility evidence**. Distinguish **minimum platform requirements** from production sizing; measure concurrent clones, repository size, RAM, CPU, disk IOPS, NFS latency, and Mesh workload. For 11.0, specifically verify **Java 25, Platform 9, and app packaging changes**. If official documents conflict—such as SQL Server 2025 appearing in release notes but not yet in the supported platforms table—keep status as **CONFLICT** and confirm with Atlassian before finalizing architecture. Never let a single version number or outdated table substitute for the target release's compatibility matrix.