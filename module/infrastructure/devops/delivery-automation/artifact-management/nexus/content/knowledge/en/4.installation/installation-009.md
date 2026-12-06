# Distinguishing Lab Environments from Production Requirements for Sonatype Nexus Repository

## Lesson Objectives

While learning **Sonatype Nexus Repository**, you can start a container, open the web UI, and create your first repository in a single lab session. However, a **successful installation** only proves the software boots; it does not prove the system is ready to serve as a shared enterprise artifact repository for builds and releases.

This lesson in the **Installation** chapter helps you:

1. Distinguish the goals, assumptions, and risks of a **lab/PoC (proof of concept)** versus **production**.
2. Design a lab environment safe enough for practicing hosted, proxy, and group repositories across Maven, npm, and Docker without mistaking lab shortcuts for operational configs.
3. Translate business needs into production criteria for throughput, persistent storage, TLS, access control, networking, backups, and monitoring.
4. Understand why "it works on localhost" is insufficient for CI/CD, release deployments, or incident recovery.
5. Build a structured validation and promotion plan to move Nexus from testing to production use.

> **Technical scope:** Examples focus on Nexus Repository 3 at an architectural level. UI option names, storage backends, databases, connectors, APIs, HA support, and security features vary by version, edition, and license. Always verify support documentation for your **exact version** before deploying to production.

## 1. Two Environments Answer Different Questions of Success

A **lab environment** asks: *"Can I understand the features and test workflows on a small scale?"*

A **production environment** asks: *"Can this service deliver accurate, complete, secure, and recoverable artifacts to engineering teams over the long term?"*

Those two questions drive very different designs:

| Criterion | Lab / Local Machine / Small PoC | Production |
| --- | --- | --- |
| Goal | Learn installation and verify basic features | Provide a committed artifact service with clear ownership |
| Users | One person or a small test group | Multiple pipelines, developers, deployment tools |
| Downtime tolerance | Can be stopped, wiped, and recreated anytime | Defined uptime expectations, maintenance windows, incident response |
| Data | Sample packages, easily recreated | Release binaries, internal libraries, rollback-critical images |
| Compute | Laptop, test VM, or single container | Managed hosts/containers with sized resources, monitoring, lifecycle |
| Storage | Local Docker volume or scratch directory | Persistent, sized storage with alerts and consistent backups |
| Endpoint | `http://127.0.0.1:8081` when used locally only | Stable DNS, TLS, reverse proxy/ingress, and proper registry endpoints |
| Accounts | Lab admin for exploration on a private network | Individual and service accounts, least-privilege RBAC, protected secrets |
| Network | Minimal components, direct access | Egress/ingress policies, corporate proxies, DNS, and firewalls |
| Repositories | A few sample repositories | Clear conventions by format, purpose, and lifecycle |
| CI/CD | Manual test publish/pull commands | Automated pipelines, credential management, immutability, provenance |
| Operations | Checking console logs when broken | Metrics, centralized logs, alerts, runbooks, on-call ownership |
| Backups | Optional if test data is disposable | Defined RPO/RTO, independent copies, and restore drills |
| Upgrades | Swap test image and recreate if needed | Compatibility testing, backup plans, maintenance windows, recovery |
| Acceptance bar | Login works, repo created, sample package pulled | Passes functional, load, security, failure, and restore tests |

**Common misconception:** "The Docker container ran smoothly for two days" does not mean "the service is production-ready." Containers only package and run the app; **artifact durability depends on storage, metadata/databases, operational processes, and recovery readiness**.

## 2. Minimalist Lab Architecture

In a lab, the goal is observing artifact flows through Nexus:

```mermaid
flowchart LR
    U["Developer / test terminal"] -->|"localhost:8081"| NX["Lab Nexus Repository"]
    CI["Test CI or Maven/npm CLI"] --> NX
    NX --> VOL["Docker volume: Nexus data"]
    NX -->|"proxy as needed"| PUB["Public package sources"]
```

On a single machine with one container, you can:

- Create **Maven hosted** for sample JARs/POMs, **Maven proxy** to public repos, and **Maven group** combining compatible repos.
- Create **npm hosted/proxy/group** per format and version support; test publishing a mock package.
- Explore **Docker hosted registries**, manifests, layers, and tags with proper endpoint setup; Docker requires different registry endpoint/TLS setup than Maven or npm.
- Test read-only vs. write accounts to observe privileges and repository roles.
- Simulate retention policies on non-critical data and observe results per version behavior.

A learning environment can omit production components like load balancers, 24/7 alerting, or multi-zone backups **as long as practice data is disposable**. Still, build good habits: never put real passwords in exercise files, never expose ports to the public Internet, and never treat test artifacts as official releases.

### 2.1. Docker lab startup example

This example assumes a working **Docker Engine or Docker Desktop**. Pick a **real, appropriate Nexus 3 image tag** from your release docs/channel and replace `SELECTED_TAG` before running:

```bash
docker volume create nexus-lab-data

docker run -d --name nexus-lab \
  --restart no \
  -p 127.0.0.1:8081:8081 \
  -v nexus-lab-data:/nexus-data \
  sonatype/nexus3:SELECTED_TAG
```

This snippet uses Bash multi-line syntax. In Windows PowerShell, combine `docker run` onto **one line** or use PowerShell line-continuation syntax; trailing backslashes are not PowerShell line continuations.

**Meaning of each option:**

- `-p 127.0.0.1:8081:8081`: binds the HTTP UI only on the Docker host's loopback for lab use. Never expose ports to corporate/public networks without connection protection.
- `-v nexus-lab-data:/nexus-data`: uses a Docker named volume so data survives container deletion/recreation; **a volume is not a backup**.
- `--restart no`: keeps the learning instance from auto-starting on host reboot; adjust per lab preference.
- Explicit image tag records the exact lab version. Avoid `latest` when reproducibility matters.

Inspect the running container with:

```bash
docker ps --filter name=nexus-lab
docker logs --tail 100 nexus-lab
```

Once Nexus is ready, open `http://127.0.0.1:8081/` locally. Startup duration depends on hardware and config; `running` status does not mean the UI is ready yet. When initial password setup applies in Nexus 3, `/nexus-data/admin.password` usually holds the initial password; read it **locally** via:

```bash
docker exec nexus-lab cat /nexus-data/admin.password
```

Right after first login, complete the new admin password wizard. **Never paste the password into tickets, CI logs, screen recordings, or Git repositories.** File paths and setup wizards may vary by version; consult product docs for your exact release.

When finished with the lab:

```bash
docker stop nexus-lab
docker rm nexus-lab
```

These commands stop and delete only the container; the named volume remains intact. Deleting the volume removes lab data and should be done deliberately when cleaning up the whole lab.

### 2.2. Labs need clear boundaries

Never use real release data or production tokens to test configs. Instead:

- Use sample packages/images that can be regenerated or deleted.
- Keep endpoints restricted to localhost, a lab network, or a controlled VPN.
- Create dedicated test accounts with scoped rights; test both authorized and unauthorized logins.
- Test proxy caching with public dependencies following company policy; labs must still respect upstream access rules.
- Record commands, image tags, repository configs, network assumptions, and lab outcomes so setups are reproducible.

If a lab tests Docker Registry over internal HTTP, note that clients may require explicit `insecure registries` config. **This is strictly for isolated lab networks**; production requires TLS and a trusted certificate chain. Never propagate TLS-skipping settings onto developer workstations or real CI runners.

## 3. Production Architecture: What Extra Components Are Added?

A reference production architecture:

```mermaid
flowchart TD
    DEV["Developers / CI / CD"]
    DNS["DNS: artifact.example.internal"]
    EDGE["Ingress / reverse proxy / TLS"]
    NEX["Nexus Repository"]
    META["Supported metadata / datastore for version"]
    BLOB["Persistent blob store"]
    UP["Allowed upstream sources"]
    OBS["Metrics, logs, alerts"]
    BAK["Consistent backup + restore test"]

    DEV --> DNS --> EDGE --> NEX
    NEX <--> META
    NEX <--> BLOB
    NEX -->|"Policy-controlled proxy"| UP
    NEX --> OBS
    META -. "backup scope" .-> BAK
    BLOB -. "backup scope" .-> BAK
```

This diagram illustrates **logical roles**, not a mandate that every production Nexus uses a separate datastore or HA. Metadata storage, supported blob backends, node count, and HA depend on version/edition. Never point multiple replicas at shared storage and assume you have HA; use a vendor-supported architecture and prerequisites.

### 3.1. DNS, TLS, and reverse proxy

In a lab, `localhost:8081` suffices. Production requires a stable service domain—such as `artifacts.internal.example`—valid TLS certificates, and accurate proxy forwarding.

Questions to answer:

1. Where do pipelines run, which networks do they traverse, and is multi-region/VPN access required?
2. Who manages DNS and certificate renewals? If using an internal CA, do all clients and runners trust that CA?
3. Does the reverse proxy preserve host, scheme, path, and required headers? Do request body limits or timeouts break large Docker layers/images?
4. For Docker registries, how are connectors, endpoints, or hostnames configured for your Nexus version?
5. Is anonymous read access allowed? If so, to which exact repositories and resources is it restricted?

**Real-world example:** the Nexus web UI opens over HTTPS, yet `docker push` fails because the reverse proxy mishandles the registry endpoint or caps request size too low. Passing a UI check **does not** prove Maven, npm, and Docker can push/pull. Every protocol needs its own end-to-end test.

### 3.2. Compute resources and performance

A lab runs smoothly with a couple of mock jobs, whereas production must handle concurrent demand:

- Peak concurrent developers and CI runners.
- Artifact sizes and daily download/upload counts.
- Parallel connections when multiple Docker layers pull simultaneously.
- Blob store characteristics: bandwidth, latency, IOPS, permissions, file/object limits.
- Application/runtime memory; CPU for metadata processing, checksums, and networking.
- Headroom for growth, cleanup tasks, backups, maintenance, and traffic bursts.

No single CPU/RAM/disk formula fits every version and traffic pattern. Start from the **official minimum/recommended requirements for your version**, then measure under realistic workloads. Never copy laptop specs straight into production.

One measurement approach: pick three representative workloads (a multi-dependency Maven build, an `npm install` with lockfile, and a multi-layer Docker image), run them at normal and peak load, and record `p95` download duration, error rate, CPU, RAM, disk, and I/O usage.

### 3.3. Persistent storage and metadata

An artifact is only usable when both **payload bytes** and **repository metadata/references** are intact. Everything needed for recovery must be mapped to your Nexus version's architecture and backends.

In a lab, a Docker named volume suffices for restarting containers. In production, decide:

- Volumes/disks/object storage **supported by your version, edition, and deployment target**.
- Current usage, daily growth rate, alert thresholds, headroom, and expansion plans.
- Encryption at rest and in transit, plus storage access controls.
- Consistent backup of metadata/datastore and blobs; verify via restore drills rather than copying files blindly.
- Compatibility across upgrades, blob store migrations, and datastore transitions.

**Never** assume every cloud/object storage backend or database mode is supported in every edition. Never edit blob files or datastore records directly as a "quick fix"; use supported APIs, admin tasks, and procedures.

## 4. Sizing: From One Test Package to Months of Data

In a lab, you might publish one 5 MB JAR and one 300 MB image. Production must account for **daily new artifacts**, **actual physical growth**, **retention windows**, and **rollback retention**.

Initial estimation formula:

```text
Retained artifact capacity ≈
  New artifacts/day
  × Average actual physical growth/artifact
  × Retention days

Primary capacity to provision ≈
  Retained artifact capacity
  + metadata, temp files, logs, and other growth
  + operational headroom

Backup capacity = budgeted separately by schedule and snapshot retention
```

**Hypothetical sizing calculation exercise:**

A system produces 30 new Docker images/day, each adding an average of 300 MB of **actual new physical data** after layer sharing. Retained for 30 days:

- Daily growth: `30 × 300 MB = 9,000 MB` ≈ **9 GB**.
- Retained data: `9 GB × 30 = 270 GB`.
- Adding 40% initial headroom: `270 GB × 1.4 = 378 GB` provisioned capacity **before adding excluded items** like large metadata, auxiliary Docker images, proxy caches, Maven/npm data, and temp files.
- Backups and recovery staging copies **are not included in that 378 GB**.

These numbers are only a modeling exercise, not a Sonatype recommendation. Summed Docker image sizes differ from physical blob storage due to shared layers, deduplication, and cleanup/compaction behavior. Conversely, logical component deletion may not reclaim disk immediately. After a pilot, calibrate using **measured blob store growth**.

### 4.1. Growth scenarios to prepare for

| Scenario | Often Hidden in a Lab | Required in Production |
| --- | --- | --- |
| 50 concurrent builds pulling dependencies | Single test laptop always feels fast | Measure concurrent throughput and connection limits |
| Multi-GB Docker images | Tiny sample images | Tune upload/download limits, timeouts, bandwidth, capacity |
| Multi-month snapshot retention | Only a handful of builds | Conditional cleanup policies protecting active releases |
| Continuously growing proxy cache | A few dependencies | Track cache size, retention, and real footprint |
| Disk nearing full | Wipe volume and start fresh | Pre-threshold alerts, expansion plan, recovery runbook |

## 5. Security: Lab Defaults vs. Production Baseline

### 5.1. Accounts, roles, and privileges

In a lab, you may log in as `admin` to browse menus and create repos. In production, **`admin` is strictly for controlled administration**—never embed it in Jenkins, GitLab CI, GitHub Actions, or any runner.

Design least-privilege roles by responsibility:

| Role | Example Required Permissions | Permissions to Remove |
| --- | --- | --- |
| Developer installing dependencies | Read allowed repositories/groups | Publish, delete, system config |
| CI publisher | Read dependencies and write to target hosted repo | Admin, privilege edits, deleting entire repos |
| Deployment agent | Read-only access to approved releases/images | Publish or alter releases |
| Operations staff | Approved task-based administration | Shared personal logins or uncontrolled secrets |
| Cleanup automation | Scoped privileges and controlled tasks | Access to unrelated repos and components |

Create dedicated service accounts per major workflow, store secrets in a secret manager or CI secret store, and rotate/revoke on staff changes or incidents. Verify SSO, token systems, auditing, and advanced RBAC capabilities against your version/edition.

### 5.2. Encryption, access control, and dependency sources

Production requires **TLS** for client access and critical backend links; certificates must be validated, renewed, and trusted properly. Never carry lab TLS-bypass flags into production.

For proxy repositories, explicitly define approved upstream sources per organizational policy. A Nexus proxy/cache does not automatically sanitize untrusted packages. If you need vulnerability scanning, SBOMs, artifact/image signing, or package firewalling, integrate appropriate tooling/products; **never assume a default Nexus Repository install provides complete supply-chain security out of the box**.

### 5.3. Environment isolation

Prevent test pipelines from writing straight into official release repos. A common separation:

- **Snapshot/test** repositories with short retention and publish rights scoped to test jobs.
- **Release** repositories with immutable version policies writable only by release jobs.
- **Read group** endpoints allowing Maven/npm clients to pull from approved sources.
- Purpose-separated Docker registries/repositories where organizational policy and format constraints dictate.

Isolation can be achieved via separate repositories, roles, environments, or dedicated instances depending on risk tolerance. A single production instance does not have to host every sandbox environment; isolation boundaries should be an explicit decision.

## 6. Integrating Nexus with Real CI/CD Workflows

A single `mvn deploy` or `npm publish` in a lab only verifies basic connectivity. Production must answer: *who* published, *which package*, *from which commit and pipeline*, *was it tested*, and *how do we deploy and roll back those exact bytes*?

Reference pipeline flow:

```mermaid
flowchart LR
    SRC["Controlled commit"] --> BUILD["CI build + test"]
    BUILD --> PKG["Package artifact"]
    PKG --> HOST["Nexus hosted: publish"]
    HOST --> VERIFY["Verify version/checksum/digest"]
    VERIFY --> STG["Deploy staging"]
    STG --> APPROVE["Release approval"]
    APPROVE --> PRD["Production pulls exact artifact"]
```

Real-world requirements:

1. **Publish to the right target:** release jobs write to hosted repositories; clients resolve dependencies through format-compatible group endpoints. Never configure a group repository as an upload target when the repository model forbids it.
2. **Secure secrets:** CI injects credentials at runtime, masks logs, scopes privileges, and keeps secrets out of source code and Docker images.
3. **Versioning and provenance:** record artifact name, version, checksum/digest, CI job, commit SHA, and approver. For Docker, prefer deploying by digest when byte immutability is required, because tags can move.
4. **Immutable releases:** overwrite policies must support auditability and rollbacks; clearly separate releases from snapshots and test tags.
5. **Failure handling:** when Nexus times out or an upload drops midway, jobs must detect errors, check artifact state, and retry safely. Never assume every failed HTTP call wrote nothing.
6. **Dependency control:** lockfiles for npm, pinned Maven versions, and base image digests remain essential for reproducible builds; Nexus alone does not guarantee build reproducibility.

### 6.1. Mandatory end-to-end test suite

| Test | Lab Minimum | Production Acceptance |
| --- | --- | --- |
| Maven | Publish sample JAR/POM and pull back | Real multi-module project build from real runner with scoped repo roles |
| npm | Publish/install sample package | Install via lockfile, proxy metadata and tarballs, auth/scoped packages |
| Docker | Push/pull small image | Push/pull real image over hostname/TLS, verify digest and large layers |
| Read-only account | Download artifact | Can read allowed scope; blocked from publishing/deleting |
| Publish account | Upload artifact | Cannot alter config, create roles, or delete outside scope |
| Upstream failure | Observe proxy/cache | Test cache hit/miss and expected behavior during public registry outages |
| Recovery | Optional if lab data is disposable | Restore a real backup and verify pulling real artifacts |

You do not need to test every package in the catalog, but you must run representative workloads for **every format** production supports.

## 7. Backups, Restores, and Data Acceptance Criteria

In a lab, a named volume preserves data across container restarts, yet **offers no protection against disk failure, host deletion, lost volumes, or metadata corruption**. Production requires recoverable copies.

Two core design metrics:

- **RPO (Recovery Point Objective):** maximum acceptable data loss after an incident. For example, a 4-hour RPO allows losing at most roughly 4 hours of updates under agreed policy.
- **RTO (Recovery Time Objective):** maximum acceptable time to restore service after an incident. For example, a 2-hour RTO means restoring scoped download/publish operations within 2 hours—not merely restarting a process.

Production holding approved releases must back up **both blobs and matching metadata/datastore/configs** using a vendor-supported method. Copying blobs at time A and metadata at time B while pipelines keep publishing can yield an inconsistent restore.

A restore drill should cover:

1. Create sample Maven, npm, and Docker artifacts and record version coordinates plus checksums/digests.
2. Take a backup following the supported procedure for your Nexus version, backend, and database.
3. Restore into an **isolated** environment—never overwrite live production.
4. Verify repositories, permissions, endpoints, and downloads across all three formats.
5. Match checksums/digests against the pre-backup inventory.
6. Measure restore duration and data loss against RPO/RTO targets.
7. Document the runbook, owner, and escalation steps if part of a backup fails.

**Having backup files alone** is never enough to claim safety. Restore drills prove metadata still links cleanly to artifact bytes and permissions/configs return intact.

### 7.1. Concentration risk

Pointing every runner to one Nexus endpoint standardizes builds nicely, but an outage can stall many pipelines at once. Production must define:

- Target availability and acceptable outage duration.
- Auto-recovery, monitoring, and alerting mechanisms.
- Backup/recovery plans or an official HA architecture where supported by version, edition, and requirements.
- Incident fallback procedures when the registry is down: pausing deploys, rescheduling releases, safe rollbacks, and avoiding unvetted external artifact sources.

Never treat a Kubernetes `replicas: 2` Deployment as supported HA unless datastore, blob store, and node coordination meet official requirements.

## 8. Monitoring, Operations, and Upgrades

Labs typically only check `docker logs` when a page fails to load. Production requires full observability and designated incident responders.

| Target | Signals to Monitor | Action on Anomaly |
| --- | --- | --- |
| Endpoints and API | Reachability, 4xx/5xx errors, response latency | Isolate auth vs. network vs. repository vs. app |
| Blob store | Utilization, growth rate, I/O errors or latency | Review retention, expand before disk fills |
| Datastore/metadata | Backend health and error logs | Assess impact on resolution and downloads |
| Proxy | Upstream timeouts, cache misses, metadata refresh errors | Check DNS, TLS, egress policy, and upstream health |
| CI/CD | Job failure rates from pull/publish errors | Isolate service bottlenecks, tune retries/backoff |
| Backups | Job pass/fail, backup age, restore drills | Alert whenever RPO/RTO compliance slips |
| TLS and identity | Certificate expiration, abnormal auth events | Renew certs, rotate secrets, audit roles |

Define alert recipients, severity levels, and runbooks. For instance, when disk crosses a warning threshold, operators must know which repository is growing fastest, which cleanup tasks are safe to run, when the last backup succeeded, how much space remains, and how to expand storage—without ever deleting files inside the blob store manually.

### 8.1. Controlled upgrades

Production upgrades must include:

1. Tracking OS, Java/container image, datastore, blob store, and feature support for the **target Nexus version**.
2. Testing upgrades in staging with representative configs and workloads, including plugins/integrations.
3. Taking backups and verifying rollback capability per official docs before the maintenance window.
4. Communicating CI/CD impact, scheduling downtime if needed, and monitoring post-upgrade.
5. Verifying Maven, npm, Docker, permissions, cleanup, backups, and endpoints afterward.

Avoid casual "pull latest and restart" upgrades in production; upgrades can trigger metadata/datastore migrations, storage format changes, or client incompatibilities. There is no guarantee that any upgrade can be rolled back merely by reverting an image tag.

## 9. Cost Estimation and Deployment Model Decisions

Production cost extends well beyond a single VM or container bill:

```text
TCO ≈ Compute + Primary storage + Backup + Network
    + Licensing/support if applicable
    + Engineering setup/maintenance/on-call labor
    + Monitoring, upgrades, restore drills
    + Cost of downtime risk
```

When selecting a deployment model, weigh:

- **Self-managed VM:** fits teams strong in server/storage ops needing tight network control; still requires patching, backups, and restores.
- **Self-managed Docker/container:** improves deployment repeatability, though persistent storage, DNS/TLS, lifecycle, and datastore operations remain your responsibility.
- **Kubernetes:** suits teams with mature K8s operations; requires careful volume, ingress, monitoring, and upgrade design. K8s does not make Nexus zero-ops.
- **Managed artifact registry alternative:** worth considering if supported package formats and network controls fit and self-hosting/on-call costs outweigh benefits.

Licensing, HA support, object storage, and enterprise features vary across editions and versions. Production proposals must explicitly state **version, edition, actually licensed features, and support constraints**.

## 10. Three Real-World Lab-to-Production Scenarios

### Scenario A — Nexus on a developer's laptop

**Context:** A developer runs Nexus in Docker, creates a Maven hosted repo, uploads a JAR, and shares `localhost:8081` with teammates.

**Assessment:** The publish lab worked, yet `localhost` on a colleague's machine points to that colleague's own machine. The laptop sleeps, the port binds only to loopback, data sits in an individual's Docker volume, and there are no backups or access controls.

**Action:** Keep this strictly as a personal lab. To share it as a team service, move to a managed host with proper DNS/TLS, dedicated accounts, and backups, then test from real CI runners. Never expose `0.0.0.0:8081` to the Internet as a quick fix.

### Scenario B — Company needs Maven/npm/Docker registries for 40 pipelines

**Context:** A low-traffic PoC successfully publishes packages and pushes Docker images. The team proposes promoting the PoC setup directly to production.

**Assessment:** There is no evidence covering concurrent throughput, multi-GB image handling, group-level RBAC enforcement, reverse proxy/TLS tuning, or upstream outage behavior.

**Action:** Build a representative staging environment matching production endpoints, identity, and storage; run concurrent load tests, measure metrics, test Docker push/pull by digest, npm lockfiles, and Maven releases. Promote only after passing SLOs, backup/restore, and security gates.

### Scenario C — CI/CD depends on releases for rollbacks

**Context:** A company keeps images and JARs in one Nexus instance where releases auto-delete after 14 days. When production breaks on day 20, the team cannot pull the previously tested release.

**Assessment:** The server may be "up," yet it fails business rollback requirements. The flaw is in lifecycle and retention design.

**Action:** Inventory actively deployed artifacts by version/digest, set minimum retention exceeding rollback windows, separate snapshots from releases, configure proper backups, and run restore drills. Verify retrieving older releases before approving cleanup policies.

## 11. Quality-Gate Plan for Production Readiness

Promoting from lab to production should pass verifiable quality gates:

### Gate 1 — Confirm scope and ownership

Document who administers Nexus, which teams need Maven/npm/Docker, which artifacts are critical, retention rules, RBAC, data locations, and change approvers. Without clear ownership, no shared service remains healthy long-term.

### Gate 2 — Lock reproducible architecture and configuration

Select version/edition, host architecture, storage, datastore, TLS/DNS, network policy, IAM, repo conventions, and config management. Store build/deploy workflows in documentation or IaC, keeping secrets separate.

### Gate 3 — Test functionality and permissions

Publish/pull at least one representative artifact per active format. Verify read-only jobs cannot write/delete and publish jobs cannot alter configuration. Test endpoints from actual CI/CD runners inside target subnets/VPNs.

### Gate 4 — Load and failure testing

Run normal and expected peak traffic. Measure latency, error rate, CPU, RAM, I/O, and storage growth. Simulate upstream timeouts, DNS/TLS issues, expired tokens, and approaching disk limits **in staging**, confirming alerts fire and runbooks work.

### Gate 5 — Backup and recovery

Perform an isolated restore from a real backup, measure RPO/RTO, and verify artifacts by checksum/digest. Check hosted releases, repository metadata, and access configurations.

### Gate 6 — Traffic cutover and hypercare

If replacing a legacy registry, inventory artifacts to migrate, URL/format compatibility, and sync plans. Follow a cutover plan with milestones, owners, abort criteria, and rollback steps. Afterward, monitor CI/CD error rates, upload/download health, proxy behavior, and storage growth.

**Never treat a pilot as production merely because DNS switched or a port opened.** Promotion must rely on passing quality gates proportional to service criticality.

## 12. Pre-Shared-Use Production Checklist

Use the table below as an acceptance checklist. Mark "Pass / Fail / N/A" using concrete evidence—such as test reports, dashboards, or runbook links—rather than guesswork.

| Area | Verification Question | Accepted Evidence |
| --- | --- | --- |
| Version | Target version/edition and support terms finalized? | Design doc specifying version, features, constraints |
| Ownership | On-call rotation, change workflow, incident contacts set? | Named owners and runbook |
| Connectivity | DNS, TLS, CA trust, firewall/egress, reverse proxy tested? | End-to-end test from real runners |
| Storage | Supported blob store/datastore with sufficient headroom? | Usage charts and expansion plan |
| Backups | Consistent backups with valid recovery points? | Backup logs and restore test report |
| Recovery | Meets RPO/RTO and restores saved releases intact? | Drill log and checksum/digest match |
| IAM | Read/write/admin roles follow least privilege? | Positive and negative auth test results |
| CI/CD | Maven/npm/Docker tested end-to-end? | Sample jobs passing over production network paths |
| Artifacts | Versioning, retention, and rollback policies enforced? | Policy config and historical pull test |
| Observability | Alerts active for endpoints, storage, backups, TLS? | Dashboards, alerts, verified recipients |
| Performance | Meets latency/throughput targets under representative load? | Load test report |
| Operations | Plans ready for upgrades, pre-change backups, incidents? | Runbooks and maintenance schedule |

A well-written acceptance criterion reads: **"In staging, restore the latest backup to an isolated instance, download JAR version 1.4.0 and the recorded Docker image digest; checksums/digests match and total recovery completes within the target RTO."** That verifies real capability far better than "backups are enabled."

## 13. Hands-On Exercises and Critical-Thinking Questions

### Exercise 1 — Classify the environment

A team runs Nexus on a VM with DNS/TLS, a Maven hosted repo, and read/write roles. There are no backups, monitoring, or incident owners. Is this production yet? Explain.

**Suggested Answer:** It has some production-like elements, yet fails data durability and operational requirements. It cannot serve as a critical artifact store without RPO/RTO targets, backup/restore, monitoring, incident procedures, and clear ownership. Final readiness also depends on artifact criticality and organizational risk tolerance.

### Exercise 2 — Design tests across three formats

An organization uses Maven, npm, and Docker in CI/CD. Define at least two tests per format to prove Nexus is production-ready.

**Suggested Answer:**

- Maven: publish sample JAR/POM via publisher account; resolve that exact version from a read-only build runner.
- npm: publish an internal package; install from a lockfile via the proper registry endpoint and verify scoped package auth.
- Docker: push a multi-layer image over TLS; pull from another runner by digest and verify digest/size.
- Across all three: test `401/403` or equivalent permission denial for unauthorized accounts, plus restoring backed-up artifacts.

### Exercise 3 — Estimate capacity

Using the formula in Section 4, assume 15 new Maven packages/day averaging 20 MB of actual growth each, retained for 90 days. Calculate the Maven-only data growth and name at least three factors excluded from that figure.

**Reference Answer:** `15 × 20 MB × 90 = 27,000 MB` ≈ **27 GB** before headroom. Excludes npm, Docker, proxy caches, metadata, logs, temporary files, backup copies, and cleanup behavior. For long-term planning, measure daily actuals and project growth.

### Exercise 4 — Handling a request to "temporarily open HTTP"

A CI team hits a Docker push error through Nexus and asks to disable TLS and open `8081` to the Internet to meet a release deadline. How do you investigate and respond?

**Suggested Answer:** Record the registry URL, exact Docker client error, certificate/CA trust state, reverse proxy or connector config, request size limits, and network path between runner and server. Test in staging against the proper HTTPS endpoint. Fix only the misconfigured component while keeping production TLS and access controls intact. If the release window is impacted, trigger the agreed incident/release exception workflow.

### Exercise 5 — Making a go-live decision

A pilot passes publish/pull and load tests, yet the backup restore drill failed. The team wants to go live with critical releases anyway. State your recommendation and required evaluation data.

**Suggested Answer:** Without verified recovery of artifacts and metadata, you cannot commit to RPO/RTO for critical releases. Fix the restore failure, re-run the drill, verify checksums/digests, and document the passing result before approving production go-live.

## 14. Summary

**A lab helps you learn features; production must sustain a reliable artifact service across the entire build and release lifecycle.** The difference is not merely vCPUs, RAM, or running on Docker versus Kubernetes. It lies in protecting payloads and metadata, authenticating users, tracing versions, controlling networks, handling real load, retaining releases, and recovering from failures.

When evaluating Sonatype Nexus Repository for DevOps, start from actual workloads and risks, test Maven/npm/Docker end-to-end through CI/CD, verify policies and permissions, and validate backup/restore using artifacts with known checksums or digests. **A system is ready for deployment when evidence proves agreed requirements are met—not simply when the admin UI opens and one test upload succeeds.**
