# Selecting a Supported Version and Building a Required Capabilities List

> **Chapter:** Products and Versions. **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` — operating Sonatype Nexus Repository to manage, distribute, and govern artifacts across Maven, npm, Docker registries, and CI/CD pipelines.

## 1. Desired Outcomes and Opening Scenario

A DevOps team is tasked with deploying Nexus Repository so pipelines can publish internal libraries and download external dependencies under a unified policy. The team could immediately install whatever Nexus Repository 3 build they find online, but doing so leaves critical decision questions unanswered:

- **Is that version still within its support lifecycle?** Does it receive security patches and have a Sonatype-documented upgrade path?
- **Which edition fits?** Do mandatory capabilities live in Community, Pro, Pro+, Enterprise, or require a separate license/service?
- **Can the environment support it?** Are the database, OS, Java runtime, storage, recovery mechanisms, and Maven/npm/Docker clients compatible?
- **How do we measure whether the choice passes?** Simply opening the admin UI is not valid verification.

After this lesson, learners should produce **two approval-ready deliverables**: (1) a proposed version/edition/deployment profile backed by support evidence; (2) a prioritized requirements list with owners and acceptance criteria. Numbers and versions in the examples are benchmarked as of **November 30, 2026**; when implementing in production, re-verify official pages because lifecycles and feature matrices evolve over time.

## 2. Distinguishing Version, Edition, and Deployment Model

Three independent yet interrelated decision axes:

| Axis | Question to Answer | Example |
| --- | --- | --- |
| **Release/version** | Which software build is running, and what is its support status? | Nexus Repository `3.98.3` in the `3.98.x` line |
| **Edition/entitlement** | Which capabilities does the license authorize? | Community, Pro, Pro+, Enterprise; Repository Firewall entitlement |
| **Deployment** | Who operates the system, and where does data live? | Self-hosted on VM; self-hosted on Kubernetes; Nexus Repository Cloud |

Never confuse **newest version** with **sufficient features**. A brand-new Community release will not satisfy HA or SSO mandates; an older Pro release has HA yet may be past full support. Likewise, a feature listed in the Pro matrix will not work without configuration, an active matching license, or required companion components.

Other distinctions to keep clear:

- **Nexus Repository** manages hosted/proxy/group repositories and artifact distribution.
- **Repository Firewall** adds ingress gating, malicious component quarantine, and dependency source policies depending on entitlement. Some setups require deploying **IQ Server** and configuring integration; a Pro+ license alone does not turn a repository into a complete scanner without setup.
- **Artifact format** defines content type such as Maven, npm, or Docker/OCI; **repository type** defines repository behavior such as hosted, proxy, or group. One instance can serve multiple formats, while specific permissions and capabilities remain governed by edition/version.

## 3. Checking Version Support Status

### 3.1. Understanding the Sonatype Nexus Repository 3 Version Lifecycle

Per Sonatype's **Nexus Repository 3 Versions Status** table, a release line receives full support for **1 year from the initial release date of that line**, followed by **6 months of extended maintenance** before **sunset**. The clock starts from the line's first release—such as `3.98.0`—and is **not reset** by patch releases `3.98.1`, `3.98.2`, or `3.98.3`.

| Status | Decision Meaning | Appropriate Action |
| --- | --- | --- |
| **General Availability (GA)** | Release line currently within published full support window | Prioritize for new deployments while checking advisories and known issues |
| **Extended Maintenance** | Post-GA extended maintenance window; remaining time before sunset is shorter | Plan upgrades; retain only with documented justification and deadline |
| **Sunsetted** | Release line has reached end of published support lifecycle | Exclude from new deployments; if running in production, schedule upgrade to a supported line |

**Reference comparison as of November 30, 2026:**

| Release Line | Published Status | Key Dates | Preliminary Decision |
| --- | --- | --- | --- |
| `3.98.x`, patch `3.98.3` released **Nov 19, 2026** | GA | End of GA **Nov 3, 2027**; sunset **May 3, 2028** | Candidate for shortlist after reading release notes |
| `3.86.x` | Extended Maintenance | Sunset **May 5, 2027** | Do not prioritize for new deployments; plan version migration |
| `3.80.x` | Sunsetted | Sunset since **Nov 6, 2026** | Disqualify for new systems |

Direct verification sources: [Nexus Repository 3 Versions Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html) and [2026 Self-Hosted Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html). If operating **Nexus Repository Cloud**, consult Cloud release notes and operational boundaries rather than mechanically applying self-hosted upgrade workflows.

### 3.2. "Supported" Is Necessary, Not Sufficient

For every candidate build, evaluate further:

1. **Security patches:** check whether advisories affect your edition, config, and exposed endpoints; select a patch resolving relevant issues.
2. **Known issues and upgrade prerequisites:** read notes for the *exact patch release*, paying special attention to bugs affecting artifact or database integrity.
3. **Compatibility:** verify bundled Java version, database type, PostgreSQL version, OS, CPU architecture, blob stores, clients, and plugins.
4. **Required capabilities:** check the feature matrix for both version and edition, and test functions with an actual license.
5. **Remaining support runway:** compare the sunset date against your project's expected lifespan and upgrade budget, not just today's status.

Verifiable **security** example: a November 4, 2026 Sonatype advisory described an SSO account-state vulnerability affecting Nexus Repository **Pro 3.86.0–3.97.x**, fixed in **3.98.0**. For organizations using SAML/OIDC, this becomes a mandatory version-selection filter even though older lines may still sit inside GA or extended maintenance at the time of review. See [CVE-2026-113373](https://support.sonatype.com/hc/en-us/articles/56614238092947-CVE-2026-113373-Nexus-Repository-3-Disabled-or-Locked-Single-Sign-On-Users-Can-Sign-In-Again-2026-11-04).

**Practical rule:** choose from a **GA** line and an appropriate published patch; finalize only after gathering evidence from the versions status table, release notes, advisories, feature matrix, and tests in a production-like environment. Never treat `3.x` alone as sufficient support proof.

## 4. Choosing an Edition by Scale and Required Capabilities

As of November 30, 2026, Sonatype differentiates Community, Pro, Pro+, and Enterprise with distinct focuses. The table below provides **screening guidance**, not a replacement for your contract or the version-specific feature matrix.

| Edition | When to Evaluate | Limits or Differentiating Capabilities to Verify |
| --- | --- | --- |
| **Community Edition** | Labs, small teams, self-managed setups | Free, self-hosted; capped at **40,000 components** or **100,000 requests/day**; no Pro-tier HA/SSO in the edition matrix |
| **Pro** | Business-critical artifact hubs needing HA, SSO, and enterprise operations/scale | Provides HA and SAML/OIDC options; requires matching license, sizing, and configuration |
| **Pro+** | Need ingress controls like malware quarantine, security policies, or dependency license gates | Includes Repository Firewall entitlement; self-hosted requires meeting IQ Server install/integration prerequisites per docs |
| **Enterprise** | Need enterprise multi-region distribution mechanisms such as CDN | Verify capabilities that are **already GA** vs. items marked **coming soon** |

**Two limits to keep separate:** (a) Community Edition enforces usage caps of **40,000 components / 100,000 requests/day** per edition policy; (b) the embedded **H2** database carries its own architectural constraints and does not suit every workload. Never cite H2 constraints to bypass Community limits, or assume moving Community to PostgreSQL removes licensing caps.

Questions to document before selecting an edition:

- Actual and forecasted load: total components, peak requests/day, concurrent users and runners, current/projected storage, and regions.
- Operational needs: acceptable downtime, HA, disaster recovery, backups, logs, monitoring, and scalability.
- Security and governance: LDAP vs. SAML/OIDC SSO, per-repository permissions, separation of duties, Internet ingress control, and auditing.
- Application needs: Maven/npm/Docker or extra formats; hosted/proxy/group, uploads, promotion, replication, tokens, APIs, or specialized features.
- Organizational constraints: self-hosted vs. Cloud, data policies, licensing budget, support SLAs, staffing, and maintenance windows.

Read [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html), [Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html), and [Usage Center](https://help.sonatype.com/en/usage-center.html). **Do not assume every Pro feature exists in Community just because both use Nexus Repository 3.** For instance, the feature matrix lists deploying directly to a group in certain commercial editions; standard CI/CD practice should still publish to hosted and consume via group unless that specific capability has been deliberately verified.

## 5. Building a Capabilities List: From Wishes to Testable Requirements

A vague wish list like "need Docker, good security, stable runtime" is inadequate for product evaluation. Every requirement should capture **an ID, priority, source, testable acceptance criteria, and an owner**. Use **MUST** (mandatory), **SHOULD** (recommended), **COULD** (nice to have), and **OUT** (out of current scope).

### 5.1. Example Requirements Table for an Internal Artifact Repository

Assume an organization runs Java, web, and container apps. These requirements and targets are **illustrative design examples**, not Sonatype defaults:

| ID | Required Capability | Priority | Testable Acceptance Criterion |
| --- | --- | --- | --- |
| `F-01` | **Maven**: hosted releases/snapshots, Maven Central proxy, read group | MUST | CI publishes releases and snapshots to respective hosted repos; consumers resolve via `settings.xml` pointing to group |
| `F-02` | **npm**: internal hosted, npmjs proxy, application group | MUST | Publishes internal scoped packages; `npm ci` resolves dependencies and lockfiles through permitted endpoint |
| `F-03` | **Docker**: registry push/pull, external proxy, TLS | MUST | Pipeline pushes to hosted; another runner pulls image; image digest matches published digest |
| `F-04` | **Immutable release versions** | MUST | A published Maven release cannot be overwritten by standard accounts; pipeline records checksums/digests |
| `F-05` | **Separation of permissions** for read, publish, and admin per repository | MUST | Consumers cannot push; publishers push only to assigned repos; admin roles remain isolated |
| `F-06` | **Secure authentication** with HTTPS and CI secrets | MUST | No real tokens in Git/logs; endpoints use valid certs; credentials can be rotated/revoked |
| `F-07` | **Proxy caching of external dependencies** | MUST | Cached packages download during simulated upstream outage per cache policy; uncached behavior is documented |
| `F-08` | **Retention and cleanup** | MUST | Age/usage policies with exemptions for active releases; storage report captured before and after cleanup |
| `F-09` | **Backup and restore** of metadata/database + blob store | MUST | Test environment restored from verified backup; artifacts, permissions, repositories, and search/indexes remain usable |
| `F-10` | **API and CI/CD integration** | MUST | Pipelines create/query/publish/download artifacts within permissions; results cross-checked in logs and REST API |
| `F-11` | **Operational monitoring and logging** | MUST | Tracks failed requests, upstream health, disk usage, system load, backups, and alerts at agreed thresholds |
| `F-12` | **High Availability** | SHOULD | Shut down one node in an HA lab while essential read/publish calls still meet target SLO |
| `F-13` | **SSO/SAML/OIDC** | SHOULD | Sign in via identity provider, verify role mapping, and confirm access revokes when account is disabled |
| `F-14` | **Risky package scan/quarantine and license control** | SHOULD | Sample policy-violating package is blocked/quarantined; waiver approval is logged; entitlement verified |
| `F-15` | **Replication or multi-region distribution** | COULD | Clients in secondary region fetch exact artifacts within latency and sync-time design targets |

Implementation teams should add **owner and test-evidence columns** when putting this into practice. You may expand the list, but every row must represent a **verifiable** function or quality. Vague words like "fast," "secure," or "easy" must translate into concrete measures: p95 read latency, permission rules, recovery time, or repeatable operator runbooks.

### 5.2. Turning Business Needs into Measurable Criteria

| Initial Need | Why It Is Insufficient | Better Requirement Statement |
| --- | --- | --- |
| "Nexus must stay up" | Does not specify tolerable downtime | "Meet 99.9% monthly SLO with HA/DR architecture and tested failover" |
| "Regular backups" | Unclear how much data can be lost on restore | "Max RPO 30 minutes; max RTO 2 hours, proven by a full restore drill" |
| "Strong security" | Cannot be acceptance-tested | "Separate read/publish/admin roles, TLS on all endpoints, dynamic secrets, and audit logging on sensitive actions" |
| "Docker support" | Data direction and networking unspecified | "TLS endpoint for pushing to hosted and pulling via group/proxy; verify tags and digests with Docker CLI" |

The SLO/RPO/RTO values in this table are **hypothetical organizational targets**, not Sonatype guarantees for every edition. Record approvers and operating assumptions alongside them, since a 99.9% SLO can demand far greater architecture, staffing, and budget than a lab instance.

## 6. Technical Filters Before Finalizing a Version

### 6.1. Database and Upgrade Paths

Sonatype currently recommends **external PostgreSQL** for Nexus Repository deployments; embedded H2 remains an option subject to workload and deployment limits. Published system requirements support Linux, Windows, and macOS under specific conditions, while emphasizing workload-appropriate storage and compute sizing.

For environments running older builds, pay special attention to **architectural inflection points**:

- **3.71.0 and later:** embedded OrientDB is no longer supported; older deployments must migrate to H2 or PostgreSQL prior to upgrading. Legacy H2 migration paths require intermediate versions.
- **3.87.0 and later:** distributions bundle a Java 21 runtime. If you have custom JVM settings or certificates in an older Java truststore, plan to migrate those configs/certs rather than assuming old truststores carry over automatically.
- **Other checkpoints in the upgrade-path matrix:** may require rebuilding search indexes or updating configs. Read guidance for **every milestone** your upgrade path crosses.
- **Downgrades are not a supported rollback strategy:** retain consistent backups to restore the prior version/data if an upgrade fails.

See [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html), [Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html), and [Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html).

### 6.2. System Compatibility Checklist Template

| Area | Information to Collect | How to Verify |
| --- | --- | --- |
| **Platform** | OS/arch, VM/container/Kubernetes, file descriptor limits, service account | Check system requirements + run lab installation |
| **Database** | H2 vs. PostgreSQL, version, connectivity, redundancy, backup/PITR | Cross-check supported PostgreSQL versions; test backup and restore |
| **Java and certs** | Bundled/external runtime, truststore, internal CA, upstream proxies, LDAP/SSO | Read release notes and test inbound/outbound TLS post-install/upgrade |
| **Blob store** | Storage type, capacity, throughput, encryption, snapshots, replication | Verify edition, blob store docs, and read/write/restore tests |
| **Protocols and network** | Maven/npm URLs, Docker registry host/port/TLS, firewalls/allowlists, DNS | Test from a real CI runner or equivalent network zone |
| **Scale** | Components, requests/day, concurrent builds, growth, deployment regions | Gather current metrics, project 6–12 months, and check license/arch limits |
| **Specialized features** | SSO, HA, Firewall, replication, cleanup, REST API | Check edition-exact feature matrix and run PoC with target license |

**Common misconception:** a release may support an artifact format yet **not support every capability of that format in every edition**; or newer docs may announce format support absent in an older running build. For critical capabilities, document minimum version, edition, and supporting doc links instead of merely marking "Yes."

## 7. Decision Workflow: From Candidates to Approval

```mermaid
flowchart TD
    A["Collect needs, load metrics, constraints"] --> B["Prioritize MUST / SHOULD / COULD"]
    B --> C["Filter editions by entitlement and limits"]
    C --> D["Filter releases by GA, advisories, known issues"]
    D --> E["Verify OS, DB, runtime, blob store, upgrade path"]
    E --> F["PoC Maven, npm, Docker, auth, backup/restore"]
    F --> G{"MUST items and acceptance criteria met?"}
    G -- "No" --> H["Adjust edition/version/architecture or revise requirements"]
    H --> C
    G -- "Yes" --> I["Record decision, patching schedule, ops plan"]
```

Recommended execution steps:

1. **Set the evaluation baseline:** record date, current scale, and target production launch window.
2. **Prioritize requirements:** screen out candidates eliminated immediately by MUST items (e.g., exceeding Community quotas or requiring HA).
3. **Shortlist editions:** consult matrices; flag capabilities requiring commercial licenses, add-ons, or companion services.
4. **Shortlist releases:** keep only appropriately supported lines and inspect advisories. Favor patches fixing relevant bugs with ample support runway.
5. **Assess compatibility:** verify all mandatory database, Java, storage, and topology adjustments; draft backup/restore and upgrade plans.
6. **Execute a PoC:** exercise publish and consume paths from real CI, test permission denials, upstream outages, and recovery.
7. **Approve and record:** document version, edition, deployment model, evidence, exceptions, owner, and review deadline.

### Data-Driven Selection Example

Suppose an enterprise forecasts **65,000 components** and **140,000 requests/day** over 12 months across Java/npm/Docker teams, with mandatory HA, SSO login, and recovery workflows. Security does *not* yet mandate automated malware quarantine in phase one.

| Decision | Requirement Rationale | Example Conclusion |
| --- | --- | --- |
| Community or Pro? | Forecast exceeds Community caps and requires HA/SSO | **Rule out Community**; evaluate **Pro** or higher |
| Pro or Pro+? | Malware quarantine/policy gates are not yet MUST | **Pro** is the candidate; upgrade to Pro+ only when Firewall becomes required |
| Which version? | Needs GA line, relevant security fixes, and support runway | **Evaluate `3.98.3`** as of Nov 30, 2026, after reading full release notes and known issues |
| Database? | High traffic needing reliable recovery | **Evaluate PostgreSQL** with backup/PITR and low-latency connectivity |
| Deployment? | Enterprise self-manages data and has ops staff | **Evaluate self-hosted HA** using Sonatype-supported architecture |

This is an **input proposal for a PoC**, not a claim that any environment passes simply by picking `3.98.3 Pro`. If "automatically block malware and enforce license checks on proxy intake" becomes MUST, evaluate **Pro+/Firewall** (and required companion components) before finalizing. If shifting to Cloud, re-evaluate backup duties, networking, release cadences, and SLAs under the Cloud contract.

## 8. Minimum Acceptance Test Suite

A version/edition evaluation is complete only when MUST requirements have evidence. A PoC can use these tests:

| Check | Sample Action | Evidence to Retain |
| --- | --- | --- |
| **Version** | Read instance version info; cross-check versions status and release notes | Exact version, doc URLs, verification date |
| **Maven publish/consume** | Pipeline publishes sample release to hosted; consumer runs `mvn -B dependency:resolve` via group | `deploy` and `resolve` logs, artifact/checksums, target repo |
| **npm publish/consume** | Publish an internal package; consumer runs `npm ci` with configured registry | Build output, lockfile/`resolved` URLs, proxy/hosted logs |
| **Docker registry** | Push sample image, pull via consumer endpoint | Image manifest/digest, TLS, pull/push permissions |
| **RBAC** | Have a consumer account attempt publish and a publisher touch out-of-scope repos | Appropriate `401/403` errors and queryable audit/logs |
| **Proxy/cache** | Download package via proxy, then simulate temporary upstream outage in lab | Retrieval results for cached vs. uncached packages; TTL policy |
| **Retention** | Tag a release to preserve; dry-run/test cleanup policy | Lists of deleted vs. retained items and storage impact |
| **Backup/restore** | Consistently back up database, blob store, and config; restore into lab | Restore checklist, download checks, measured RTO/RPO |
| **HA/SSO (if required)** | Test node failover; sign in and disable account in IdP | Failover logs, outage duration, permission check output |
| **Observability** | Trigger auth errors, upstream failures, or alert thresholds in lab | Metrics/logs and alert delivery to the right operators |

Note: simulate upstream outages only in a **controlled test environment**; a proxy cache is not a complete mirror of a public registry. With real data, run restores in an isolated environment so production repositories remain untouched. For Maven releases, configure redeploy prevention per policy; for Docker, verify digests since tags can be reassigned.

## 9. Version Decision Record Template and Tracking Checklist

A concise decision record helps future operators understand *why* a version and edition were chosen rather than merely seeing a version string. Use a structure like this in design docs or change requests:

```yaml
decision_id: ADR-NEXUS-001
evaluated_at: '2026-11-30'                 # example
owner: 'platform-team'                   # replace with actual team
product: 'Sonatype Nexus Repository'
edition_candidate: 'Pro'                 # sample candidate, license not yet purchased
version_candidate: '3.98.3'
release_line: '3.98.x'
release_status_at_evaluation: 'GA'
support_status_source: 'https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html'
release_notes_source: 'https://help.sonatype.com/en/nexus-repository-2026-release-notes.html'
deployment_candidate: 'self-hosted HA'
database_candidate: 'external PostgreSQL'
required_formats: [maven, npm, docker]
must_have:
  - hosted_proxy_group
  - scoped_publish_read_permissions
  - tls_and_secret_management
  - backup_restore_test
  - ha_and_sso
capacity_estimate:
  components: 65000
  requests_per_day: 140000
acceptance_status: 'PENDING_POC'
known_gaps:
  - 'Validate entitlement and HA sizing'
  - 'Test CI clients and disaster recovery'
review_before: '2027-05-01'             # example team-selected milestone
```

At minimum, add the **owner**, capacity data sources, PoC outcomes, formal approval, patching schedule, restore-based rollback plan, and cost/entitlement details to the live record. `review_before` is an internal review date, not an official Sonatype deadline.

### Maintaining the Decision in Production

- **Monthly or on major advisories:** review release notes, patches, and security impact; update the version record.
- **Before reaching extended maintenance or sunset:** allow ample lead time for PoCs, backups, migrations, and change windows so mandatory database steps are never discovered at the last minute.
- **When load grows or formats expand:** revisit edition quotas, database capacity, blob store throughput, ops staffing, and new features.
- **When security policies shift:** if SSO, HA, malware quarantine, or license controls become mandatory, re-evaluate edition and entitlement rather than merely bumping patch versions.
- **After every upgrade:** re-verify Maven/npm/Docker publish/consume, TLS/identity, scheduled tasks, monitoring, backups, and restores.

## 10. Pitfalls to Avoid

| Pitfall | Why It Is Dangerous | How to Prevent |
| --- | --- | --- |
| Picking "Nexus 3" without pinning patch/version | Cannot prove support status or patch level | Record full version, release line, status, and verification date |
| Assuming new patches extend a line's support window | Causes miscalculated sunset dates | Track dates from the release line's initial release per Sonatype |
| Reading only one high-level feature table | May miss edition, license, minimum version, or integration prerequisites | Check the feature matrix and test with actual entitlements |
| Sizing Community strictly by GB used | Overlooks components and requests/day caps | Collect usage and growth metrics and compare against edition limits |
| Upgrading across multiple milestones without reading upgrade paths | Risks database, Java/truststore, or index failures | Map upgrade paths and test full restore before touching production |
| Treating HA as a backup replacement | Logic bugs, accidental deletes, or corruption replicate across nodes | Design and test DR/restore independently from HA |
| Marking "Pass" just because the UI loads | Does not prove pipelines or permissions work | Run end-to-end tests with real Maven/npm/Docker and CI jobs |

## 11. Sonatype Docs to Consult Before Finalizing

All links below are **official sources to re-read at deployment time**:

1. [Nexus Repository 3 Versions Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html) — GA, extended maintenance, and sunset dates per release line.
2. [2026 Self-Hosted Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html) and [3.98.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-98-0-release-notes.html) — patches, changes, and known issues by release.
3. [Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) and [Nexus Repository Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html) — capabilities by edition and entitlement.
4. [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) — platforms, databases, and architectural limits.
5. [Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html) and [Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html) — version transition prerequisites and special steps.
6. [Usage Center](https://help.sonatype.com/en/usage-center.html) — measuring components/requests and Community Edition limits.

**Knowledge self-check:** If a team currently has only 5,000 components and 10,000 requests/day, yet HA and SSO are MUST requirements, is Community enough? If you are on `3.86.x` and just installed the latest patch in November 2026, does the sunset date extend by another year? If a release is GA, can you skip reading an SSO security advisory? Answering all three questions correctly and completing the PoC checklist provides the basis to submit your Nexus Repository version proposal for technical approval.
