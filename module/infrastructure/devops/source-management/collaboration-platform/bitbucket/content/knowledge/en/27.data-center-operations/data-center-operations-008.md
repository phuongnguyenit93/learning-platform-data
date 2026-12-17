# Upgrading in a Staging Environment and Verifying Plugin Compatibility

A Bitbucket Data Center operations team wants to upgrade from their running release to a newer release. Beyond changes in Bitbucket itself, the system includes Marketplace apps, internal plugins, webhooks, reverse proxies, Git clients, CI servers, and administrative tools depending on the instance. An upgrade may start cleanly yet still break code reviews, merge checks, authentication, or releases if a single plugin is incompatible.

A **staging upgrade** is an upgrade rehearsal performed on an isolated copy of production. Teams use it to verify the target version, supported platforms, compatibility of every plugin, and real behavior of core workflows. Staging results establish the evidence needed to proceed, defer, or adjust the production plan.

This lesson belongs to the **Data Center Operations** chapter of the **COLLABORATION_BITBUCKET** module. The module teaches collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls to manage code changes and team releases. This lesson focuses on **self-managed Bitbucket Data Center**, staging upgrade workflows, and add-on app verification. Hostnames, versions, and apps in examples are hypothetical; always consult documentation for your exact deployed version.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why upgrades must be rehearsed in staging before altering production.
2. Plan upgrades using release notes, supported platforms, end-of-support announcements, and licenses.
3. Verify compatibility across operating systems, Java, databases, Git, OpenSearch, proxies, and integrated components.
4. Inventory Marketplace apps, internal plugins, versions, owners, criticality, and dependencies.
5. Run the Bitbucket update check in Universal Plugin Manager (UPM) and interpret compatibility statuses.
6. Cross-check results on Atlassian Marketplace and confirm with vendors when needed.
7. Verify app signature verification and trusted certificates prior to installing/updating apps.
8. Build a staging copy with sufficiently representative data/config while isolated from production side effects.
9. Execute the rehearsal upgrade and test plugins alongside real Git/PR/CI workflows.
10. Construct a test matrix, Go/No-Go criteria, and recovery plans.
11. Coordinate cluster and Smart Mirror upgrades according to version compatibility tables.
12. Document evidence to support auditable upgrade decisions.

## 2. What Is a Staging Upgrade?

**Staging** is a test environment built from a controlled copy of production. Its purpose is reproducing every factor capable of affecting an upgrade:

- Bitbucket version, instance configuration, and license.
- Project/repository structure, access permissions, and branch restrictions.
- Git data, pull requests, merge checks, webhooks, and Pipelines configuration.
- App list, app versions, app licenses, and integration settings.
- Data Center topology, local home, shared home, database, and load balancer.
- Git server/client, Java, database, search engine, and related component versions.

Staging need not replicate production's full user load, yet must be representative enough to test critical workflows. If production uses multiple nodes, shared home, external database, Mesh, or mirrors, staging should mirror those components at an appropriate scale or explicitly note what remained untested.

### 2.1. Questions Staging Answers

1. Does Bitbucket start cleanly on the target platform?
2. Do database migrations and startup tasks finish cleanly?
3. Which apps are compatible, need updating, need updating after the product upgrade, or lack a compatible release?
4. Do internal plugins operate with the new API/runtime?
5. Do proxy settings, SSH/HTTP clones, Git LFS, webhooks, and CI still work?
6. Can users create branches, open/review/merge PRs, evaluate merge checks, and access repositories?
7. Do upgrade, indexing, startup, and background task durations fit the planned maintenance window?
8. Can a consistent backup be restored if the upgrade fails?

### 2.2. Do Not Treat Staging as a Second Production

A staging copy can contain source code, account details, internal URLs, integration configs, and sensitive data. Therefore:

- Restrict staging access to the testing team.
- Mask/anonymize data where required by policy.
- Use dedicated staging hostnames, databases, home directories, and secrets.
- Disable or redirect outbound webhooks, emails, scheduled jobs, and pipeline triggers that could impact production.
- Never reuse production tokens/SSH private keys in staging without explicit approval.
- Ensure test apps do not send data to production systems or third-party services outside test scope.

## 3. Planning the Target Upgrade Version

Before downloading installers, document current and target versions:

| Information | Hypothetical Example | Verification Source |
| --- | --- | --- |
| Current version | Bitbucket Data Center 9.x | Administration/About and inventory. |
| Target version | An approved 10.x release | Release notes and Download Archives. |
| Topology | 3 nodes, shared home, external database | Deployment configuration. |
| Search | External OpenSearch | Search settings and supported platforms. |
| Critical apps | Pull request policy app, security scanner, reporting app | Manage apps and Marketplace. |
| Integrations | Jenkins/Bamboo, SSO, webhooks, Git LFS | Integration inventory and system owners. |

### 3.1. Read Version-Matched Documentation

Collect and read:

1. The Bitbucket Data Center upgrade guide for the target version.
2. Release notes for the target version and relevant intermediate versions.
3. Supported platforms for the exact target version.
4. End-of-support announcements covering OS, Java, database, Git, and other platforms.
5. Migration guides for architectural or configuration changes.
6. Marketplace app compatibility and app vendor notes.

Atlassian notes you can update directly from an earlier Bitbucket Data Center version to the latest version without a mandatory stepped upgrade path. This does not eliminate reading release notes, checking platforms, or rehearsing. If using mirrors, check the primary–mirror version compatibility table.

### 3.2. Distinguishing Upgrade Types

| Change Type | Characteristics | Preparation |
| --- | --- | --- |
| Bug-fix update | Bug-fix patch within the same release line. | Read release notes, check apps and deployment steps. For certain clusters upgrading to the next bug-fix release, Atlassian provides a dedicated zero-downtime procedure; all prerequisites in that guide must be satisfied. |
| Minor/platform update | May alter behavior, config, or platform requirements. | Full rehearsal, plugin checks, and integration tests. |
| Major upgrade | May introduce breaking changes, migrations, and altered UPM/app behavior. | Full backup, staging rehearsal, app signature checks, and app re-enablement. |

Never assume every upgrade supports zero downtime. Standard cluster upgrade guides require downtime; use zero-downtime procedures only when the exact update type and version fall within documented scope.

### 3.3. Example of Version-Specific Changes to Review

Bitbucket Data Center 10.0 exemplifies a major upgrade with notable shifts:

- User-installed apps are disabled when upgrading from versions older than Bitbucket 10.x; compatible apps must be reviewed and re-enabled once the product upgrade completes.
- OpenSearch is no longer bundled starting in Bitbucket 10.0. Single-node installs previously using bundled search must prepare a standalone remote OpenSearch; clusters already used external OpenSearch.
- Atlassian requires verifying app compatibility, reading release notes, taking full backups, and testing the upgrade in non-production prior to production.

This example pertains to the 10.x line, not a universal rule for future releases. For any other target, consult that exact target's documentation rather than copying older checklists.

## 4. Checking Supported Platforms and Infrastructure Dependencies

A plugin cannot be deemed compatible if the underlying Bitbucket environment fails target version prerequisites. Use supported platforms as the authoritative reference for every component.

| Component | What to Verify | Evidence to Retain |
| --- | --- | --- |
| Operating system | Distribution, kernel, system libraries, architecture, support status. | Per-node OS version and matching entry in supported platforms. |
| Java/JRE | Supported Java version and how Bitbucket uses bundled/pre-installed JREs. | Actual runtime version and target version docs. |
| Database | Engine, version, driver, collation/encoding, connection pool, backup/restore. | Database version, driver, and connection test results. |
| Git server | Git version used by Bitbucket; versions with regressions or exclusions. | Git version on each node and compatibility notes. |
| Git clients | Git on workstations, CI agents, runners, build tools. | Client version list and clone/fetch/push test runs. |
| Git LFS | Client version, endpoint, authentication, storage. | LFS object upload/download tests. |
| Search | OpenSearch version, endpoint, TLS, auth, indexing, migration. | Search health, reindex results, and test queries. |
| Load balancer/proxy | TLS, headers, context path, timeouts, sticky/session behavior, WebSockets if used. | Reviewed config and live URL access test results. |
| Shared home/storage | Supported NFS or storage, mounts, permissions, latency, capacity. | Mount options, permissions, and health metrics. |
| CI/CD and app links | Jenkins/Bamboo versions, Application Links, webhooks, REST integrations. | Compatibility matrix and end-to-end tests. |
| Mirrors/Mesh | Primary/mirror versions, topology, networking, authorization. | Version-pair table and node statuses. |

**Do not copy example version numbers from lessons into production requirements.** Supported platforms change across releases. For instance, Bitbucket Data Center 10.5 docs maintain dedicated tables for Java, database, Git, OpenSearch, Git LFS, and CI integrations; consult the exact table for your target version.

## 5. Inventorying Apps and Plugins Before Upgrading

In Bitbucket, add-on plugins are commonly called **apps**, **add-ons**, or **plugins**. Inventory both Marketplace apps and internal custom apps.

### 5.1. Building the Inventory

Each app entry should include at minimum:

| Field | Meaning |
| --- | --- |
| App key / name | Exact app identifier in Manage apps. |
| Vendor / owner | Atlassian Marketplace vendor or owning internal team. |
| Installed version | Version currently running in production. |
| Target-compatible version | App version verified compatible with target Bitbucket. |
| App type | Marketplace, bundled/system app, custom app, or integration. |
| Criticality | Critical, high, medium, or low by business impact. |
| Feature owner | Team/person validating the app's functionality. |
| Dependencies | Other apps, REST APIs, databases, SSO, CI, or external services. |
| License | License status and expiry date if applicable. |
| Configuration/data | Settings, app data, scheduled jobs, secrets, and backup method. |
| Compatibility evidence | UPM check, Marketplace listing, vendor confirmation, staging test. |
| Decision | Keep, update, temporarily disable, replace, or retire. |

### 5.2. Determining Criticality

Examples:

| Level | Example | Criterion |
| --- | --- | --- |
| Critical | App enforcing mandatory pull request policies or release gates. | If broken, teams cannot satisfy change controls. |
| High | Security scanning, compliance reporting, ticket synchronization. | Can operate briefly in degraded mode, yet needs an alternate plan. |
| Medium | Reporting, dashboards, or review UI enhancements. | Can wait temporarily if core workflows continue running. |
| Low | Personal utilities or rarely used features. | Can be disabled/removed upon owner confirmation. |

Do not judge criticality purely by user count. An app used by few people that enforces merge gates or collects audit evidence can still be Critical.

### 5.3. Handling Ownerless Apps

If no owner steps forward to validate:

- Determine which projects/repositories actually use the app.
- Check logs/audits and consult business process owners.
- Check whether the vendor still maintains it and offers a compatible release.
- Document risks and an explicit decision: keep, replace, temporarily disable, or retire.

Never delete an app automatically merely because an owner wasn't listed; assess workflow impact first.

## 6. Checking Compatibility with Universal Plugin Manager

Bitbucket includes **Bitbucket update check** inside Universal Plugin Manager (UPM) to compare installed app versions against a target Bitbucket version.

### 6.1. Steps

1. Log in to Bitbucket with app administration rights.
2. Open **Administration → Manage apps**.
3. Select **Bitbucket update check**.
4. Choose the target Bitbucket version.
5. Click **Check**.
6. Save results, cross-reference the inventory, and flag apps requiring action.
7. Re-run whenever the target version changes or vendors ship new app versions.

UPM update check functions only when the host application runs in **online mode** and can reach Atlassian Marketplace. If the instance is offline or blocked from Marketplace, blank/unavailable results do not mean every app is compatible. Perform manual Marketplace checks, read vendor release notes, and verify in staging.

### 6.2. Interpreting Results

UPM classifies apps as:

| Status | Meaning | Action |
| --- | --- | --- |
| **Compatible** | Current app version is compatible with the target Bitbucket version. | Record evidence; still run functional tests in staging. |
| **Compatible, if updated** | Installed app is incompatible, yet an update exists compatible with the target version. | Identify target app version and update sequence; test in staging. |
| **Compatible once both are updated** | Current app is incompatible with target Bitbucket; a compatible app update exists, yet that update does not run on current Bitbucket. | Rehearse product upgrade first, then update the app per vendor order. |
| **Incompatible** | Installed app is incompatible and no compatible update exists for target Bitbucket. | Defer upgrade if essential; or design an approved replacement/disablement plan. |

UPM reports published compatibility metadata, not runtime workflows, app data migrations, or external integrations. An app marked Compatible can still fail due to config, licensing, permissions, external APIs, or inter-app conflicts.

### 6.3. Example Result Interpretation

Suppose a team upgrades to a newer Bitbucket release and UPM returns:

| App | Status | Staging Test Decision |
| --- | --- | --- |
| PR Policy | Compatible | Keep current version; test merge checks in staging. |
| Security Scanner | Compatible, if updated | Install vendor-specified release in staging; verify scans and reports. |
| Release Dashboard | Compatible once both are updated | Upgrade Bitbucket in staging first, then update app; verify data migration/config. |
| Legacy Report | Incompatible | Confirm replacement with owner; leave disabled in staging if unsupported. |

This is illustrative data. Never infer that a real app holds these Marketplace statuses.

## 7. Cross-Checking Atlassian Marketplace and Vendor Confirmations

For every app, verify:

1. Exact app key and name.
2. Vendor and support channels.
3. Installed app version.
4. Supported target Bitbucket Data Center version.
5. Minimum required app version or product/app upgrade sequence.
6. Known issues, migration notes, and Java/API/runtime requirements.
7. Licensing, entitlements, and offline download availability.
8. App-specific backup/restore or data migration guides.

If Marketplace is ambiguous or the app is custom-built, contact the vendor/dev team for written confirmation:

- Which app version supports target Bitbucket?
- Are database schema changes or migrations involved?
- Must the app be upgraded before or after the product upgrade?
- Have any APIs/permissions/scopes changed?
- Are there known issues with clustering, search, Git LFS, proxies, or CI?
- If the app fails startup, how do we disable/roll back and recover app data?

**Retain evidence** including Marketplace URLs, verification dates, vendor-confirmed versions, ticket/vendor replies, and decision-makers. Never rely on a vague confirmation email without exact app keys and versions.

## 8. Checking Internal Plugins and Custom Apps

Custom apps may not appear in Marketplace or carry UPM metadata. Owners must review:

- Source repository and build branch/tag.
- Bitbucket plugin descriptor, app key, and version.
- Bitbucket/Atlassian APIs invoked.
- Java/runtime compatibility and bundled libraries.
- Event listeners, REST modules, web panels, merge checks, and hooks.
- Data storage mechanisms, migrations, background jobs, and caches.
- Build, signing, distribution, and installation pipelines.

### 8.1. Custom App Validation Process

1. Identify exact source revision and artifact deployed in production.
2. Review breaking changes in target Bitbucket release notes/API docs.
3. Build/test the custom app using the target SDK/toolchain.
4. Install the artifact in staging following the product upgrade sequence.
5. Inspect startup and UPM logs for module, dependency, or signature errors.
6. Test all endpoints, listeners, merge checks, and UI panels.
7. Run business-logic tests with representative data.
8. Archive the artifact, checksum, config, and compatibility sign-off.

If a custom app lacks an owner or its source no longer builds, treat that as an upgrade risk requiring resolution prior to production.

## 9. App Signature Verification and Installing Apps

Starting with UPM 8.0, app signature checks are enabled by default for new app installations. Bitbucket 10+ ships with UPM 8.0 or newer per Atlassian's UPM version matrix. When signature checking is enabled while the trust store lacks trusted certificates, new apps may fail to install and UPM logs signature verification errors.

Before upgrading or installing apps in staging:

1. Identify the UPM version bundled with your target Bitbucket release.
2. Check whether app signature verification is enabled or disabled.
3. Verify trust store location in UPM configuration.
4. Install Atlassian-provided trusted certificates per UPM instructions.
5. Confirm ownership and permissions on config/trust stores satisfy safety checks.
6. Test installing/updating a valid app in staging and inspect UPM audits/logs.

Never disable signature verification as a default workaround for app installation failures. First inspect certificate bundles, trust store paths, read permissions, and app signature validity. Any policy change to signature verification requires security approval and an assessment of impact across Marketplace apps, uploaded apps, and other install sources.

## 10. Preparing a Staging Copy

### 10.1. Components to Reproduce

| Component | Staging Requirement |
| --- | --- |
| Bitbucket home | Consistent copy or restored via backup/restore procedure. |
| Shared home | Isolated from production shared home; retains data layout needed for testing. |
| Database | Dedicated staging database; never point to production. |
| Installation | Current-version installation prior to rehearsal; separate upgrade directory. |
| Load balancer/proxy | Dedicated staging hostname and routing; reproduces critical TLS/header/timeout rules. |
| OpenSearch | Dedicated staging service or test cluster configured accordingly. |
| Apps/plugins | Matching app versions and configs to test; licenses verified. |
| CI/webhooks/SSO | Staging endpoints or mock integrations; zero production side effects. |
| Mirrors/Mesh | Test replicas or a dedicated topology test plan. |

### 10.2. Building Staging

1. Inventory production Bitbucket, app, Java, database, Git, and search versions.
2. Take a consistent backup/snapshot per Atlassian guidance.
3. Restore database and home onto isolated staging infrastructure.
4. Configure staging hostnames, context paths, TLS, proxies, and storage.
5. Replace secrets/credentials with test values; mask personal data if required.
6. Disable outbound webhooks, emails, scheduled jobs, and CI triggers pointing to production or repoint them to sandbox endpoints.
7. Verify staging runs stably at the current version before starting the upgrade rehearsal.
8. Document every discrepancy between staging and production.

### 10.3. Pre-Upgrade Staging Checks

- Log in with test accounts.
- Clone/fetch a representative repository over HTTPS and SSH.
- Open a pull request, inspect diffs, comment, and test merge checks.
- Confirm apps operate at baseline.
- Verify webhook/CI test endpoints do not touch production.
- Check search, indexing, and Git LFS if applicable.
- Confirm logs and monitoring collect cleanly.

If the staging baseline is already broken pre-upgrade, fix or record those issues beforehand. Never attribute pre-existing faults to the new release.

## 11. Executing the Rehearsal Upgrade in Staging

The sequence below serves as a reference framework. For Docker, Kubernetes, AWS Quick Starts, or deployment automation, follow instructions specific to that deployment model.

### 11.1. Pre-Upgrade Gate

1. Confirm approved target version.
2. Confirm supported platforms across all nodes and dependent services.
3. Review release notes and version-specific upgrade notes.
4. Archive UPM update check results and vendor confirmations.
5. Stage app versions and installation ordering.
6. Verify UPM signature trust store.
7. Run Log Analyzer in Support Tools and resolve existing issues.
8. Verify staging backup restorability.
9. Record baseline metrics and task durations.

### 11.2. Performing the Product Upgrade

For a Data Center cluster installed directly on hosts, Atlassian guidelines typically require:

1. Back up Bitbucket home and the external database.
2. Stop all nodes in the cluster.
3. Divert traffic away from Bitbucket at the load balancer during upgrade.
4. Download the OS/version-matched installer/archive.
5. Extract into a new installation directory separate from the old one.
6. Point the new installation to staging's `BITBUCKET_HOME`.
7. Migrate necessary customizations and update service definitions.
8. Install/update software on remaining nodes.
9. Once all nodes are upgraded, start nodes one by one in documented order; never start all nodes simultaneously.
10. Inspect cluster connectivity, node health, and application logs.

This workflow fits direct cluster installations; never apply it verbatim to Helm charts, containers, or AWS Quick Starts. Never perform production upgrades solely from this lesson.

### 11.3. Post-Startup Bitbucket Checks

- About page displays the exact target version.
- Every node appears in the Cluster monitoring console.
- Database migrations finished; no migration errors in logs.
- Shared home, storage, search, and Git repositories are accessible.
- Web URLs, HTTPS clones, SSH clones, and REST APIs function.
- Log Analyzer reports no new critical errors.
- Apps disabled after a major upgrade are logged for controlled re-enablement.

## 12. Updating and Re-Enabling Apps in Staging

### 12.1. Determining App/Product Ordering

For each app, follow one of these paths:

- Update the app on the current Bitbucket version first if the vendor requires an intermediate app version.
- Upgrade Bitbucket first, then update the app if UPM status is **Compatible once both are updated**.
- Upgrade Bitbucket and keep the app disabled if no compatible version exists yet.
- Hold the product upgrade if a Critical app lacks a compatible release and no approved workaround exists.

Never batch-update all apps blindly without checking dependencies and vendor ordering. Where apps depend on each other, step through a controlled sequence and capture state after each step.

### 12.2. Re-Enabling Apps After a Major Upgrade

During a major upgrade, user-installed apps may be disabled. Once Bitbucket boots cleanly:

1. Review the disabled apps list.
2. Cross-reference compatibility evidence and target app versions.
3. Update apps to compatible versions in the rehearsed order.
4. Enable validated apps one by one.
5. Check logs, UPM, and functionality immediately after each enablement.
6. Leave Incompatible apps disabled and track alternatives.

Never enable every app at once before testing. If one app slows startup, breaks background jobs, or disrupts workflows, enabling one by one isolates the culprit.

### 12.3. Checking App Data and Licenses

An app may boot yet leave migrations unfinished or hold invalid licensing. Verify:

- App license and entitlement.
- App-specific settings, custom fields, project settings, and permission schemes.
- Data stored in database/app tables.
- Background jobs, queues, schedulers, and indexing.
- REST endpoints, webhooks, and Application Links.
- App logs, warnings, and errors post-enablement.

Never uninstall an app to fix a transient error without understanding how its data is stored/backed up. Disable and uninstall have very different impacts.

## 13. Plugin Compatibility Test Matrix

Testing must verify **runtime behavior**, not merely whether an app lists Enabled.

| Test Area | Actions | Expected Outcome |
| --- | --- | --- |
| App lifecycle | Enable, disable, restart node, inspect app state. | App starts stably with no recurring errors. |
| Permissions | Test users/groups across roles. | App respects Bitbucket permissions and app-specific ACLs. |
| Pull requests | Create PR, comment, approve, request changes. | App displays and transitions states properly. |
| Merge checks | Test passing and failing conditions. | Checks allow/block merges per policy. |
| Branch restrictions | Push to protected and test branches. | Permissions and restrictions hold. |
| Code browsing | Open source, diffs, blame, large files. | No UI/API errors, content consistent. |
| REST APIs | Call app endpoints and related Bitbucket APIs. | Status codes, responses, and permissions accurate. |
| Webhooks | Fire test events to staging endpoints. | Payloads, retries, and signatures/secrets work. |
| CI/CD | Run pipelines/build status integrations. | Build status and commit/PR links align. |
| Search/indexing | Search projects, repos, code, or app data. | Results appear without gaps. |
| Git LFS | Clone/pull/push test objects. | LFS auth and transfers succeed. |
| Cluster | Access across individual nodes and load balancer. | App behaves consistently across all nodes. |
| Performance | Measure response, startup, and background tasks. | No abnormal degradation vs. baseline. |
| Security | Verify audits, permission boundaries, and secrets. | App does not escalate privileges or leak credentials. |

### 13.1. Positive and Negative Tests

For merge-policy apps, run both:

- **Positive:** PR satisfying all criteria merges cleanly post-review.
- **Negative:** PR missing approvals, failing builds, or violating branch rules is blocked.

For permission apps:

- Authorized users see proper capabilities.
- Unauthorized users are denied.
- Expired or revoked tokens cannot continue authenticating.

For webhook apps:

- Valid events process once as designed.
- Bad secrets, invalid signatures, or malformed payloads are rejected.
- Retries create no duplicate side effects where idempotency is required.

### 13.2. Testing Inter-App Interactions

An app can pass solo tests yet conflict with another app. For example:

- Two apps both inject merge checks or modify PR workflows.
- A security scanner writes build statuses consumed by a policy app.
- A reporting app relies on custom fields created by another app.
- Two apps register overlapping event listeners or UI extensions.

Select key app combinations and test them together in staging. Record app pairs, versions, test cases, and outcomes.

## 14. Backup, Restore, and Recovery Planning

Upgrades can modify database schemas, app data, and configuration layouts. A backup containing only the database or only the home directory cannot restore an entire instance consistently.

### 14.1. Components to Protect

| Component | Contents to Back Up |
| --- | --- |
| External database | Bitbucket database at a consistent point in time. |
| Shared home | Repository data, encryption keys in `shared/keys`, secured configuration in `shared/secured` and `shared/secrets-config.yaml`. |
| Mesh node homes | Home directory of each Mesh node if using Bitbucket Mesh. |
| Per-node local home | Config/local data per version guidance and deployment model. |
| Per-node installation directory | Binaries, installation configs, and essential customizations. |
| System config | `bitbucket.properties`, service definitions, proxy/TLS, SSH host keys, and related settings. |
| Search | OpenSearch configuration, indexing strategy, and reindex/rebuild instructions. |
| Apps | App list, versions, licenses, settings, and app-specific data. |
| Secrets/integrations | Secret references, CI endpoints, webhooks, SSO, and connection configs. |

Atlassian instructs backing up the Bitbucket home directory and external database; clusters require an appropriate strategy such as Zero Downtime Backup, DIY Backup, or snapping shared home and database with all nodes stopped per guidelines. If using Mesh, protect each Mesh node's home directory. Backing up encryption keys and secured configuration is vital because Bitbucket needs them to decrypt secrets upon recovery. Remote OpenSearch indexes can be rebuilt from home and database per Atlassian docs.

**Never use Bitbucket Server Backup Client on a Data Center cluster.** Atlassian explicitly warns Backup Client is incompatible with clustered Data Center, even if temporarily scaled down to one node. Choose a backup strategy supported for your actual topology.

### 14.2. Verifying Restorability

Prior to production upgrade:

1. Confirm backup completion and checksums/metadata.
2. Record timestamp, version, node list, and database snapshot identifier.
3. Restore the backup into an isolated environment.
4. Start Bitbucket per restore guidance.
5. Verify repository clones, PRs, permissions, app data, and search.
6. Record actual restore duration and any issues encountered.

**A backup counts as valid only once restorability is proven.** Seeing a backup file exist does not prove data is recoverable.

### 14.3. Rollback Principles

- Never assume you can downgrade simply by swapping old binaries back after database migrations have run.
- Prepare to restore **database and home from the exact same consistent point in time**.
- Stop writes to the upgraded instance before starting restore.
- Never mix a migrated database with an old home directory or vice versa.
- Define rollback decision authority and trigger criteria upfront.
- Post-restore, verify clone/fetch, PRs, permissions, apps, and webhooks before reopening traffic.

Staging rehearsals must execute the restore/rollback workflow at realistic scale at least once to measure duration and catch gaps.

## 15. Verifying Cluster and Related Components

### 15.1. Cluster Nodes

After upgrading staging:

- Confirm every node runs the exact target version.
- Check Cluster monitoring console and node connectivity.
- Verify shared home mounts, database connectivity, and cache/lock behavior.
- Hit the load balancer repeatedly to confirm consistent request serving.
- Inspect logs across every node, not just node 1.
- Confirm apps behave identically across nodes.

Per Atlassian's cluster upgrade guide, once all nodes are upgraded, start nodes one by one. Booting multiple nodes simultaneously can cause severe startup errors.

### 15.2. Smart Mirrors

If the organization runs Smart Mirrors or mirror farms:

1. Consult the primary–mirror version compatibility table.
2. Check Git versions, mirror configs, networking, and authorization.
3. Upgrade primary per documented sequence.
4. Upgrade mirrors/mirror farms in corresponding order.
5. Re-authorize mirrors if required.
6. Confirm Online status and test clone/fetch from mirrors.

For example, Atlassian docs note Bitbucket 8.x mirrors are incompatible with Bitbucket 9.0+ primaries. Always check the target release's version-pair table rather than reusing outdated compatibility rules.

### 15.3. OpenSearch, Mesh, and Git

Include these services in upgrade verification:

- Search endpoints, TLS/authentication, index health, and reindex capability.
- If upgrading single-node from bundled OpenSearch to Bitbucket 10.0+, provision standalone remote OpenSearch.
- Mesh node versions, metrics configs, and renamed properties.
- Server Git version on every node and client Git versions across workstations/CI.
- Git LFS endpoints, authentication, and storage.

If search is unready or server Git is unsupported, never open production traffic merely because the Bitbucket web UI loads.

## 16. Evaluating Staging Results and Making Go/No-Go Decisions

### 16.1. Result Classification

| Outcome | Meaning | Decision |
| --- | --- | --- |
| **Pass** | App/flow meets expected results with log/test evidence. | Eligible to proceed if all other gates pass. |
| **Pass with action** | Minor issue with an assigned owner, workaround, and accepted deadline. | Proceed only with risk owner sign-off. |
| **Blocked** | Critical app or platform incompatible; no acceptable workaround. | No-Go; wait for vendor fix or adjust plan. |
| **Failed** | Upgrade, migration, restore, or core workflow failed. | No-Go; investigate and re-rehearse. |
| **Not tested** | No evidence captured for a critical component. | Cannot mark Pass; decision rests on risk owner and criticality. |

### 16.2. Go Criteria

Recommend Go only when:

- Target version and upgrade path are approved.
- Every platform component satisfies supported platforms.
- Zero Critical apps remain Incompatible.
- Required apps are updated and verified.
- Custom apps have verified artifacts/versions and accountable owners.
- App signature verification/trust stores operate per policy.
- Git, PRs, merge checks, permissions, CI, webhooks, search, and LFS passed testing.
- Cluster/mirrors/Mesh reach expected states.
- Backups passed restore drills and rollback plans are approved.
- Maintenance windows, on-call staff, and communication channels are aligned.

### 16.3. No-Go Triggers

Defer the production upgrade if:

- Database migration fails or backups cannot restore.
- A Critical app lacks a compatible release and approved alternative.
- Policy apps/merge checks bypass or misbehave.
- Core CI/webhook/security integrations fail.
- Cluster nodes fail to sync or search/repository storage is unstable.
- Unexplained critical errors appear in logs.
- Backups, recovery durations, or on-call owners remain unconfirmed.

### 16.4. Approval Evidence Table

| Item | Evidence | Owner | Result |
| --- | --- | --- | --- |
| Product upgrade | Version, release notes, rehearsal logs. | Platform admin | Pass/Fail |
| Platform compatibility | Supported platforms matrix. | Infrastructure | Pass/Fail |
| Marketplace apps | UPM report, Marketplace/vendor confirmations. | App owner | Pass/Fail |
| Custom apps | Build artifacts, test reports, checksums. | Development team | Pass/Fail |
| Git/PR/CI | Test cases, build logs, PR screenshots/logs. | DevOps | Pass/Fail |
| Cluster/mirrors | Node status, mirror authorization, health. | Operations | Pass/Fail |
| Backup/restore | Backup metadata and restore evidence. | DBA/Operations | Pass/Fail |
| Rollback | Runbook, restore duration, approver. | Change owner | Pass/Fail |

A machine-readable record simplifies comparing results across rehearsals. The example below uses synthetic data:

```yaml
upgrade_rehearsal:
  environment: staging
  source_version: "9.6.x"
  target_version: "10.5.x"
  apps:
    - app_key: "com.example.pr-policy"
      compatibility: compatible
      staging_test: pass
      owner: platform-team
    - app_key: "com.example.legacy-report"
      compatibility: incompatible
      staging_test: blocked
      owner: reporting-team
  gates:
    platform_support: pass
    database_migration: pass
    git_clone: pass
    pull_request: pass
    merge_checks: pass
    backup_restore: pass
  decision: no-go
  reason: "A critical app has no accepted compatibility path."
```

In real environments, substitute actual versions, app keys, owners, and observed rehearsal evidence.

## 17. Troubleshooting Upgrades and App Checks

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| UPM update check shows no results. | Instance offline or blocked from Atlassian Marketplace. | Check network/proxy; check Marketplace and contact vendors manually. |
| App displays Incompatible. | App version unsupported on target or no update yet. | Confirm with vendor; defer upgrade if Critical or plan replacement. |
| App fails install with signature check failed. | Trust store missing cert, untrusted cert, or wrong file permissions. | Check UPM version, trust store, Atlassian certificates, and safety checks. |
| Apps disabled after major upgrade. | Product upgrade intentionally disables user-installed apps. | Verify app versions, update in order, and re-enable compatible apps individually. |
| App Enabled yet functionality broken. | API, permission, license, background job, or external endpoint failure. | Check app logs, audits, licenses, app settings, and run functional test cases. |
| App migration slow or failing. | Large datasets, schema changes, or incomplete migrations. | Check vendor migration guide, database/logs, and actual staging timings. |
| Bitbucket starts yet search fails. | OpenSearch unready, wrong endpoint config, or bad indexes. | Check supported version, connectivity, auth, and reindex procedure. |
| Clone/fetch fails through proxy. | Proxy/TLS/header/timeout/context path changed. | Diff pre/post config; test direct vs. through load balancer. |
| One node fails while others work. | Version/config drift, shared home, or service config mismatch. | Compare node versions, properties, mounts, logs, and service status. |
| Mirror stays offline post-upgrade. | Incompatible version pair or un-reauthorized. | Check compatibility matrix, mirror logs, and authorize per guidance. |
| Webhooks or CI hit production from staging. | Staging copy kept production outbound endpoints/secrets. | Disable integrations, rotate secrets, and isolate staging immediately. |
| App conflicts with another app. | Competing hooks/events/PR extensions or dependency versions. | Disable apps individually in staging, test pairs, engage vendors. |
| App runs yet license invalid. | Expired license or entitlement excludes new version. | Confirm licensing with vendor prior to production rollout. |
| Upgrade succeeds yet rollback infeasible. | Missing or DB/home-mismatched backups. | No-Go; complete backup/restore rehearsal before production. |

### 17.1. Plugin Error Investigation Sequence

1. Record app key, version, target Bitbucket version, and failure timestamp.
2. Inspect app state in Manage apps and UPM logs.
3. Read application logs across all relevant nodes.
4. Check app license, configuration, trust store, and dependencies.
5. Reproduce the issue in staging under matching app version/config.
6. Safely disable the app in a controlled manner to confirm causality.
7. Send vendor evidence: app key/version, Bitbucket version, scrubbed stack traces, and reproduction steps.

Never delete app data or edit the database directly without vendor/Atlassian instructions.

## 18. Comprehensive Hands-on Exercise

### 18.1. Sandbox Context

A hypothetical organization runs Bitbucket Data Center 9.x with:

- 2 Bitbucket nodes, external database, and shared home.
- 1 external OpenSearch.
- 4 Marketplace apps and 1 custom app.
- Jenkins build status, webhooks, and Git LFS.

The team wants to evaluate upgrading to a newer major version. This is a simulated scenario; learners must pull real target versions and supported platforms from sandbox reference docs.

### 18.2. Build an Inventory

Create a table:

| App | Current Version | Owner | Criticality | Target Compatibility | Decision |
| --- | --- | --- | --- | --- | --- |
| PR Policy | 2.4 | Platform team | Critical | Compatible | Test workflow |
| Security Scanner | 5.1 | Security team | High | Compatible, if updated | Update in staging |
| Release Dashboard | 1.8 | DevOps team | Medium | Compatible once both are updated | Product then app |
| Legacy Reporter | 1.2 | Unknown | Low | Incompatible | Verify/retire |
| Internal Guard | 3.0 | Engineering | Critical | No data yet | Build and test custom app |

Values are synthetic training data, not real app states.

### 18.3. Run Compatibility Checks

1. Open Manage apps → Bitbucket update check.
2. Select target version.
3. Click Check and record each app's status.
4. For offline instances, look up compatibility on Marketplace/vendors manually.
5. Match app keys/versions against the inventory.
6. Record which apps update before, after, or stay disabled.

### 18.4. Build Staging and Upgrade

1. Create a staging copy with isolated database/home.
2. Isolate webhooks, emails, CI triggers, and secrets.
3. Verify baseline clones, PRs, merge checks, and app behavior.
4. Back up staging and record current versions.
5. Upgrade the product per the target upgrade guide.
6. Check startup, node statuses, search, and logs.
7. Install app updates in chosen order.
8. Enable compatible apps individually and execute test cases.

### 18.5. Execute the Test Matrix

| ID | Test | Expected Outcome |
| --- | --- | --- |
| U01 | UPM check against target version. | Report shows status per app. |
| U02 | Critical app lacks compatibility evidence. | No-Go for production. |
| U03 | App Compatible, if updated. | New app version installs and passes staging tests. |
| U04 | App Compatible once both are updated. | Product upgrade then app upgrade succeeds in documented order. |
| U05 | Incompatible app. | Kept disabled or replaced via approved workaround. |
| U06 | Install app while trust store lacks certificate. | Signature check rejects install; once configured properly, valid app installs. |
| U07 | Create PR meeting merge checks. | Merge check returns expected pass. |
| U08 | Create PR violating merge check. | Merge is blocked. |
| U09 | Webhook/CI event in staging. | Sent solely to sandbox endpoints. |
| U10 | Clone over HTTPS/SSH and Git LFS. | Repositories and LFS objects remain accessible. |
| U11 | Restart each node. | Cluster health and app state remain stable. |
| U12 | Restore staging backup. | Instance recovers cleanly from a consistent backup. |

### 18.6. Make a Recommendation

Write a brief change recommendation:

- Target upgrade version and rationale.
- List of compatible, needing-update, and incompatible apps.
- Remaining risks and owners.
- Critical workflow test results.
- Backup/restore and rollback evidence.
- Go/No-Go decision with approvers.

**Passing criteria:** Learners can justify why each app is enabled, updated, kept disabled, or delays the upgrade—basing recommendations on actual test evidence rather than UPM status alone.

## 19. Pre-Approval Upgrade Checklist

**Version plan**

- [ ] Clearly identified current and target versions.
- [ ] Read release notes, upgrade notes, and end-of-support announcements.
- [ ] Verified supported platforms for OS, Java, database, Git, OpenSearch, and storage.
- [ ] Reviewed major-release architectural/configuration changes.
- [ ] Verified mirror/Mesh version compatibility.

**Apps and plugins**

- [ ] Inventoried Marketplace apps and custom apps.
- [ ] Each app has owner, version, criticality, and dependencies.
- [ ] Ran UPM Bitbucket update check or documented why unable to run.
- [ ] Offline apps manually confirmed via Marketplace/vendors.
- [ ] Defined target app version and upgrade ordering per app.
- [ ] No Critical apps left in an unresolved Incompatible state.
- [ ] Custom apps rebuilt/tested against target APIs/runtime.
- [ ] UPM signature verification and trust store checked.
- [ ] Plan prepared to re-enable apps after major upgrade.

**Staging rehearsal**

- [ ] Staging isolates database, home, hostnames, secrets, and external endpoints.
- [ ] Data protected/masked per policy.
- [ ] Webhooks, emails, and CI triggers cannot touch production.
- [ ] Staging baseline verified stable pre-upgrade.
- [ ] Product upgrade completed with all nodes healthy.
- [ ] Plugin test matrix completed with log evidence.
- [ ] Git, PRs, merge checks, CI, webhooks, search, and LFS tested.

**Backup and release**

- [ ] Backed up database, home, shared home, node configs, and required app data.
- [ ] Restore rehearsed and timed.
- [ ] Rollback runbook has owners/approvers.
- [ ] Maintenance window and user communications scheduled.
- [ ] On-call support lined up across platform, database, app vendors, and CI integrations.
- [ ] Go/No-Go formally approved with evidence.

## 20. Self-Check Questions

**Q1.** Why is staging needed before upgrading Bitbucket Data Center?  
**Answer:** To test versions, platforms, apps, configurations, and workflows on an isolated copy before modifying production.

**Q2.** Which elements must staging mirror from production?  
**Answer:** Topology, versions, database/home, apps, proxies, search, and critical integration flows.

**Q3.** Where is the Bitbucket update check located?  
**Answer:** Administration → Manage apps → Bitbucket update check.

**Q4.** Does UPM update check work when the instance is offline?  
**Answer:** No, if the host application cannot connect to Atlassian Marketplace; manual verification and vendor confirmation are required.

**Q5.** Does Compatible status guarantee all app workflows work?  
**Answer:** No. Functionality, config, licensing, data, and integrations must still be tested in staging.

**Q6.** What does Compatible, if updated mean?  
**Answer:** The installed app version is incompatible, yet an update exists that supports the target Bitbucket version.

**Q7.** What does Compatible once both are updated mean?  
**Answer:** Bitbucket and the app must be upgraded in the appropriate order; the new app release may not run on the current Bitbucket version.

**Q8.** Should Incompatible be ignored automatically?  
**Answer:** No. If the app is essential, defer the upgrade or implement an approved alternative.

**Q9.** Why must custom apps be inventoried separately?  
**Answer:** Custom apps may lack Marketplace/UPM entries; owners must verify source, APIs, builds, and runtimes.

**Q10.** What did UPM 8.0 change regarding app signature checks?  
**Answer:** App signature checks are enabled by default for new app installs; the trust store requires trusted certificates.

**Q11.** Why can app installation report signature check failed?  
**Answer:** Trust store missing certificates, untrusted certificates, wrong paths, or improper permissions.

**Q12.** What happens to user-installed apps during a major upgrade per Bitbucket 10 guidance?  
**Answer:** Apps are disabled at startup; compatible apps must be verified and re-enabled post-upgrade.

**Q13.** Why must staging disable production webhooks/CI triggers?  
**Answer:** The copy can emit production-like events and accidentally trigger real deployments, emails, or live data mutations.

**Q14.** Can you back up only the database and skip shared home?  
**Answer:** No. Consistent backups of required components—including both database and home/shared home—are mandatory.

**Q15.** After upgrading a cluster, should all nodes start simultaneously?  
**Answer:** No. Guidance requires starting nodes one by one after all nodes are upgraded.

**Q16.** What changed in Bitbucket 10.0 regarding OpenSearch?  
**Answer:** OpenSearch is no longer bundled; single-node setups using bundled search must connect to standalone remote OpenSearch.

**Q17.** Why test inter-app interactions?  
**Answer:** Two apps may modify the same PR workflow, merge checks, event listeners, or depend on each other's data.

**Q18.** If a Critical app lacks a compatible release, what is the default decision?  
**Answer:** No-Go or defer the upgrade until a compatible release or approved alternative is ready.

**Q19.** Why test-restore backups?  
**Answer:** To prove data consistency and measure real recovery time; existing backup files alone do not prove restorability.

**Q20.** What is the overriding Go condition?  
**Answer:** Platforms supported, critical apps compatible, core workflows tested, backup/rollback verified, and residual risks signed off by owners.

## 21. Key Takeaways

A safe Bitbucket Data Center upgrade requires a production-representative staging environment, a complete app inventory, and compatibility evidence for the target version. UPM update check helps classify apps, yet works only online with Marketplace access; Compatible status must still be validated via live testing. Marketplace apps, custom apps, licenses, migrations, signature verification, and inter-plugin interactions all warrant review. Rehearsals must cover database/home, cluster nodes, mirrors, search, proxies, Git, PRs, merge checks, CI, webhooks, and Git LFS. Mark the production upgrade Go only when Critical apps and core workflows pass, backups have been restore-tested, and rollback has clear ownership.

### Official Reference Documentation

- [Atlassian — Bitbucket Data Center upgrade guide](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html): upgrade paths, major upgrades, app compatibility, staging, backups, cluster nodes, and mirrors.
- [Atlassian — Supported platforms, Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html): version-specific supported OS, Java, database, Git, OpenSearch, Git LFS, and integrations.
- [Atlassian — Checking app compatibility with application updates](https://confluence.atlassian.com/upm/checking-app-compatibility-with-application-updates-273875705.html): UPM update check, online-mode requirement, and compatibility statuses.
- [Atlassian — Configuring UPM app signature check](https://confluence.atlassian.com/upm/configuring-upm-app-signature-check-1489470544.html): UPM 7.1/8.0, trusted certificates, trust stores, and safety checks.
- [Atlassian — Data recovery and backups](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html): consistency across home, Mesh node homes, database, encryption keys, and backup/restore strategies.
- [Atlassian Marketplace](https://marketplace.atlassian.com/): look up app keys, vendors, versions, and published compatibility details.
