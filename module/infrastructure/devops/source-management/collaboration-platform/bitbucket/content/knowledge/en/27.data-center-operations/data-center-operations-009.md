# Tracking Patches, Security Advisories, and the Bitbucket Data Center Support Lifecycle

Bitbucket Data Center houses source code, pull requests (PRs), review history, and CI/CD integrations. An unpatched vulnerability or end-of-support release can jeopardize source code, credentials, pipelines, and release workflows. Therefore, administrators need a continuous process to **track advisories, identify affected versions, assess risk, schedule patches, and prove systems are updated**.

This lesson belongs to the **Data Center Operations** chapter of the **COLLABORATION_BITBUCKET** module. Content focuses on self-managed Bitbucket Data Center: security advisories, CVEs, monthly security bulletins, release notes, supported platforms, End of Support (EoS), upgrades, maintenance windows, testing, and Marketplace app lifecycle management.

> **Reference milestone:** Version examples and dates in this lesson were verified against Atlassian documentation through **December 15, 2026**. Releases, fixed versions, and EoS dates may change. Before every production decision, consult the latest security advisories, release notes, supported platforms, and Atlassian End of Support Policy. This lesson does not replace organizational risk assessments or change management procedures.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish security advisories, monthly security bulletins, CVEs, CVSS, bug-fix releases, feature releases, platform releases, and EoS.
2. Locate authoritative Atlassian sources to track vulnerabilities and support changes for Bitbucket Data Center.
3. Read advisories to extract affected versions, fixed versions, severity, exploit conditions, and mitigations.
4. Assess CVEs based on actual version, deployment architecture, exposure, and data protected by the instance.
5. Maintain an inventory of Bitbucket nodes, Java, Git, database, search, Mesh, Marketplace apps, and integrations.
6. Establish regular patch schedules and emergency advisory response workflows.
7. Distinguish feature branches from Long Term Support (LTS) branches and track EoS dates per branch.
8. Plan upgrades with supported platforms, upgrade matrices, app compatibility, and staging.
9. Prepare backups, maintenance windows, rollbacks, and communications prior to production changes.
10. Execute post-upgrade checks across Git, PRs, permissions, webhooks, CI, and cluster health.
11. Understand the difference between EoS for a Bitbucket version and EOL for the overall Data Center product.
12. Preserve evidence proving patches were applied across every protected node and environment.

## 2. Key Concepts to Distinguish

| Concept | Meaning | Administrative Action |
| --- | --- | --- |
| **Security advisory** | Specific notice regarding a notable vulnerability, typically detailing CVE, severity, affected versions, fixed versions, and remediation guidance. | Assess affected scope and action deadline immediately. |
| **Security bulletin** | Periodic summary of vulnerabilities resolved in recent releases. | Fold into regular maintenance and upgrade schedules. |
| **CVE** | Unique identifier for a disclosed vulnerability, e.g., `CVE-2026-21589`. | Use to cross-reference advisories, scanners, and inventories. |
| **CVSS** | Technical severity scoring system for a vulnerability. | Use as one prioritization signal, never the entire risk assessment. |
| **Affected version** | Version falling within the vulnerable range stated by an advisory. | Match against exact running version/build. |
| **Fixed version** | Version containing the fix per the advisory. | Select a version matching a supported branch and platform. |
| **Bug-fix release** | Maintenance update fixing bugs and potentially security issues within a branch. | Often deployable on a shorter cadence than feature upgrades. |
| **Feature release** | Release introducing new features and potential compatibility adjustments. | Assess app compatibility, platform prerequisites, and migrations. |
| **Platform release** | Foundational release capable of changing frameworks, runtimes, or API compatibility. | Plan thorough upgrades and deep testing. |
| **Deprecation** | Component continues working for now, yet Atlassian announces future removal. | Plan replacement ahead of the announced deadline. |
| **End of Support (EoS)** | A version branch no longer receives support under Atlassian policy. | Upgrade to a supported branch. |
| **End of Life (EOL)** | Entire product or service reaches end of lifecycle per separate announcement. | Execute transition roadmap per product notice. |

A CVE may affect a third-party library used by Bitbucket. The library's raw CVSS score does not automatically equal real-world risk given how Atlassian integrates that library. Read the description, Atlassian's product assessment, and product fixed versions together.

## 3. Official Sources to Monitor

| Atlassian Source | Purpose | Suggested Check Frequency |
| --- | --- | --- |
| [Security Advisories & Bulletins](https://confluence.atlassian.com/security/public-security-advisories-1236937381.html) | Critical advisories and monthly security bulletins for Server/Data Center. | Continuously; inspect upon new notices. |
| [Atlassian Vulnerability Disclosure Portal](https://www.atlassian.com/trust/data-protection/vulnerabilities) | Look up vulnerabilities, CVEs, and related disclosures. | During CVE triage or audits. |
| [Bitbucket Data Center release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-release-notes-872139866.html) | Versions, bug-fix releases, feature releases, and resolved issues. | Weekly or prior to maintenance. |
| [Bitbucket 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html) | Platform shifts, Java requirements, and app compatibility in 11.0. | Prior to upgrading to 11.0. |
| [Bitbucket Data Center upgrade guide](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html) | Upgrade workflow, staging, backups, cluster stop, and startup. | Before every upgrade. |
| [Supported platforms](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html) | Supported OS, Java, database, search, Git, and platforms. | When planning upgrades and after infra changes. |
| [End of support announcements](https://confluence.atlassian.com/bitbucketserver/end-of-support-announcements-776640855.html) | Platforms or components slated for future removal. | Monthly and prior to upgrades. |
| [Atlassian End of Support Policy](https://confluence.atlassian.com/support/atlassian-support-end-of-life-policy-201851003.html) | Support lifespans for each Bitbucket branch. | Quarterly and during roadmap planning. |
| [Atlassian Marketplace](https://marketplace.atlassian.com/) | Compatibility and security releases for third-party apps. | Before and after every upgrade. |

**Distinguish channels:** Statuspage communicates cloud/service outages, not security advisories. Release notes describe features and bug fixes, while advisories/bulletins detail vulnerabilities and fixed versions. Cross-check both before acting.

Administrators can subscribe to **Alerts emails** in their Atlassian account at `my.atlassian.com/email` for security advisory notifications. Use an organization-managed group mailbox with backups; never rely on a single admin's personal inbox.

## 4. Security Advisories and Monthly Security Bulletins

Atlassian publishes two primary notice formats:

### Urgent Security Advisories

- Issued when a vulnerability is assessed as requiring prompt action.
- Details affected products, CVE, severity, affected versions, fixed versions, and remediation steps.
- May be published outside the monthly bulletin cycle.
- May include temporary mitigations if immediate upgrading is impossible.

### Monthly Security Bulletins

- Summarize vulnerabilities resolved in recent releases.
- May cover high/critical vulnerabilities in third-party libraries.
- List CVE, CVSS, affected versions, and fixed versions.
- Help organizations plan routine security maintenance.

Atlassian notes monthly bulletins are typically published on the **third Tuesday of each month**. Critical security advisories may still be released off-cycle whenever immediate risk handling is required.

Atlassian's current Security Bug Fix Policy specifies vulnerability remediation SLOs for self-managed/Data Center products: Critical, High, and Medium within **90 days** of verification; Low within **180 days**. This is Atlassian's target timeframe to ship a fix, **not a grace period allowing customers to delay deployment**. Once a fixed version ships, customers must still assess risk and patch promptly; critical advisories may demand immediate action.

Inside bulletins, Atlassian may list a third-party library's CVSS as Critical while rating product-context risk lower. Never ignore a notice merely because raw CVSS and severity differ; read Atlassian's explanation and fixed versions carefully.  
Source: [Security Advisories & Bulletins](https://confluence.atlassian.com/security/public-security-advisories-1236937381.html).

For example, in the December 9, 2026 bulletin: `CVE-2026-59313` in a Spring Framework dependency carries CVSS 9.8 Critical; Atlassian concurrently explains that how the dependency is used within Bitbucket results in a lower assessed risk, not critical. This underscores reading product-specific assessments rather than copying raw CVSS scores blindly into risk registers.

## 5. Reading a CVE Properly

When receiving a CVE, do not record only its CVSS score. Extract at minimum:

| Field | Question to Answer |
| --- | --- |
| CVE ID | What is the identifier? |
| Product/component | Does it apply to Bitbucket Data Center or only another product? |
| Affected versions | Exactly which branches and versions are affected? |
| Fixed versions | Which version contains the fix? Is there a separate LTS fix? |
| Severity/CVSS | How does Atlassian rate it? What conditions does the CVSS vector reflect? |
| Preconditions | Does exploitation require authentication, special privileges, specific config, or network conditions? |
| Exposure | Is the instance internet-facing, behind a proxy, or inside a trusted network? |
| Impact | Could source code, credentials, PR metadata, availability, or downstream systems be affected? |
| Mitigation | Did Atlassian publish a temporary workaround? |
| Evidence | Which logs, scans, version outputs, or change records prove remediation? |

### CVSS Is Not Organizational Risk Score

CVSS measures technical severity under standardized vectors. Actual instance risk also depends on:

- Whether the instance is public-facing or strictly internal.
- Whether the affected feature is enabled and used.
- Whether required privileges exist in your environment.
- Which source code, secrets, and data could be impacted.
- Whether active exploitation or urgent Atlassian warnings exist.
- Whether a fixed version is available and immediately deployable.

Never downgrade priority solely because "the server sits behind a VPN." VPNs/WAFs are compensating controls, not substitutes for patches.

## 6. Maintaining an Inventory to Know Which Instances Need Patching

Security advisories are actionable only when the organization knows every running version and dependency.

### Bitbucket Inventory

| Group | Details to Record |
| --- | --- |
| Instance | Environment name, URL, owner, business criticality, internet exposure. |
| Version | Bitbucket version/build, install date, and last patch date. |
| Topology | Single-node or cluster; list of all application nodes. |
| Runtime | Java version, OS, container image, JVM options. |
| Database | Product, version, driver, and topology. |
| Git/search | Git version, OpenSearch version, and search service location. |
| Mesh | Mesh version, node count, repository placement. |
| Marketplace apps | App name, vendor, version, Data Center compatibility. |
| Custom apps | Internal apps, JDK/framework, owner, and compatible versions. |
| Integrations | Jenkins, Bamboo, LDAP/AD, SAML, webhooks, REST clients, reverse proxy. |
| Operations | Backup status, maintenance window, monitoring, and rollback owner. |

### Where to Gather Versions

- **Administration → System information** in Bitbucket.
- Version/build on each application node.
- Deployed package or container image tags.
- Actual Java runtime executing the service.
- DBA's database/server inventory.
- Marketplace app versions under **Manage apps**.
- SBOM if provided by the product version.

Do not read the version on node 1 only. In a cluster, every application node must be verified. If one node remains on an older binary after maintenance, the cluster enters an inconsistent state.

## 7. SBOM and Dependency Inventory

An SBOM (Software Bill of Materials) lists software components, libraries, and dependencies bundled in a product. SBOMs help match CVEs to concrete components rather than relying solely on product names.

Bitbucket Data Center 8.19 introduced CycloneDX JSON SBOMs under the `sbom/` folder of the installation directory, named:

```text
<product_name>-<version>-cyclonedx-sbom.json
<product_name>-<version>-sbom.cdx.json
```

Atlassian notes the SBOM currently covers only a subset of dependencies due to the product's plugin-rich architecture. Therefore:

- Use SBOMs to assist library triage.
- Inventory Marketplace apps and custom apps separately.
- Never conclude "not affected" merely because a CVE is absent from the SBOM.
- Inspect the SBOM for your exact running version, not another version's file.
- Archive the SBOM alongside version/build and change records for audits.

Source: [Bitbucket 8.19 release notes — SBOM](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-8-19-release-notes-1354498386.html).

## 8. Security Advisory Handling Workflow

```mermaid
flowchart TD
    A["Receive advisory / bulletin"] --> B["Log CVE, publish date, and source"]
    B --> C["Cross-check version/build inventory"]
    C --> D{"Affected version?"}
    D -->|"No"| E["Record Not affected + evidence"]
    D -->|"Yes"| F["Assess exposure, impact, CVSS, and mitigation"]
    F --> G{"Critical / active exploit / immediate action?"}
    G -->|"Yes"| H["Emergency incident/change"]
    G -->|"No"| I["Add to maintenance backlog"]
    H --> J["Apply mitigation and schedule earliest patch"]
    I --> K["Select supported fixed version"]
    J --> K
    K --> L["Backup + staging + compatibility tests"]
    L --> M["Maintenance / upgrade"]
    M --> N["Verify every node and feature"]
    N --> O["Close ticket with evidence"]
```

### Seven Execution Steps

1. Save the advisory link, CVE ID, publish date, and update date.
2. Match affected versions against all instances and nodes.
3. Determine exposure and business impact.
4. Choose a fixed version on a supported branch, rather than picking an old version just because it was "fixed" for an older CVE.
5. Prepare mitigations if the advisory mandates urgent action prior to patching.
6. Test, deploy, and verify the patch.
7. Close the ticket with version/build, timestamps, node list, and test results.

If whether an instance is affected remains unclear, mark `Unknown` and assign an owner to investigate; never default to `Not affected`.

## 9. Risk-Based Patch Prioritization

The table below is a **suggested internal convention**, not an Atlassian-published SLA.

| Internal Tier | Example Conditions | Handling |
| --- | --- | --- |
| **P0 – Emergency** | Critical advisory demanding immediate action; active exploitation evidence; public-facing instance in affected range. | Trigger emergency incident/change, restrict exposure per advisory, patch and verify ASAP. |
| **P1 – High** | High/Critical CVE with relevant impact; fixed version available; critical or widely used instance. | Prioritize next maintenance window; streamlined yet controlled staging. |
| **P2 – Scheduled** | Monthly bulletin with lead time and no signs of active exploitation. | Bundle into regular patch cycle; test and deploy per change calendar. |
| **P3 – Monitor** | Compatibility changes, unused components, or advisory unimpactful per current evidence. | Log, monitor release notes, and reassess if inventory shifts. |

Never rely on CVSS as the sole criterion. A lower-scoring CVE directly affecting a public-facing endpoint can warrant higher priority than a high-scoring CVE inside a dependency not invoked in the vulnerable manner.

## 10. Real-World Case: CVE-2026-21589

On **October 5, 2026**, Atlassian published an advisory for **CVE-2026-21589 – Arbitrary File Access Vulnerability** impacting Bitbucket Data Center and several other Data Center products.

Atlassian described it as allowing an unauthenticated attacker to access specific files inside the web application root if the exact filename and path are known. The advisory rated it **Critical, CVSS 9.3**. Initial fixed versions listed for Bitbucket Data Center:

| Branch | Initial Fixed Version in Advisory |
| --- | --- |
| 9.4 | 9.4.26 |
| 10.2 LTS | 10.2.8 |
| 10.5 | 10.5.1 |

These were initial fixed milestones for that specific CVE. Subsequent bulletins may require newer versions for other CVEs. Do not stop at 9.4.26 or 10.2.8 when newer patches exist.

When unable to patch immediately, the advisory advised restricting internet access and applying Atlassian-published mitigations. Mitigations are temporary measures only; continue planning an upgrade to a supported fixed version.

Source: [CVE-2026-21589 — Atlassian Security Advisory](https://confluence.atlassian.com/security/cve-2026-21589-arbitrary-file-access-vulnerability-impacts-multiple-products-1870495748.html).

## 11. Real-World Case: November 2026 Security Bulletin

Atlassian published the **November 2026 Security Bulletin** on **November 17, 2026**. The bulletin listed multiple vulnerabilities in dependencies of Bitbucket and other products with specific affected ranges and fixed versions.

Example rows in the Bitbucket table:

| Branch | Affected Range Listed in Bulletin | Fixed Version in Bulletin |
| --- | --- | --- |
| 10.5 | 10.5.0–10.5.1 | 10.5.2 Data Center Only |
| 10.2 LTS | 10.2.0–10.2.8 | 10.2.9 LTS Data Center Only |
| 9.4 LTS | 9.4.0–9.4.26 | 9.4.27 Data Center Only |

The bulletin also cited CVEs from dependencies such as Netty, Bouncy Castle, Tomcat, and others. While some dependency CVSS scores were Critical, Atlassian explained how product usage may yield a different risk rating.

Operational takeaways:

- Read both affected range and fixed version columns, not just CVE titles.
- Check the exact LTS branch if your organization runs LTS.
- Confirm the fixed version targets Data Center.
- After installing a fixed version, monitor subsequent bulletins for follow-on updates.

Source: [November 17 2026 Security Bulletin](https://confluence.atlassian.com/security/security-bulletin-november-17-2026-1874690748.html).

## 12. Real-World Case: December 2026 Security Bulletin

Atlassian published the **December 2026 Security Bulletin** on **December 9, 2026**. As of publication, the bulletin listed affected Bitbucket branches and fixed versions as follows:

| Branch | Affected Range Listed | Fixed Versions Listed |
| --- | --- | --- |
| 10.5 | 10.5.0–10.5.2 | 10.5.3 to 10.5.4, Data Center Only |
| 10.4 | 10.4.1–10.4.3 | No separate fixed version listed in this table |
| 10.3 | 10.3.0–10.3.2 | No separate fixed version listed in this table |
| 10.2 LTS | 10.2.0–10.2.9 | 10.2.10 to 10.2.11 LTS, Data Center Only |
| 9.4 LTS | 9.4.0–9.4.29 | No 9.4 fixed version listed in this table |

Concurrently, release notes indicated Bitbucket 10.5.4 shipped on **December 7, 2026**. The 10.2 LTS branch listed 10.2.11 among fixed versions. The 9.4 branch reached End of Support on December 3, 2026, so teams should not wait for a new patch on that branch and must plan migration to a supported branch.

The bulletin FAQ notes that if a feature version does not appear in the Fixed Versions column, upgrading to the latest version or an LTS branch may be necessary. For LTS, backports may still be pending or technically infeasible. Thus, **having no separate fixed version listed does not prove a branch is unaffected**; check the Security Bug Fix Policy, release notes, and latest guidance.

**Do not over-infer from the table:** If a version such as 11.0 does not appear in this bulletin's affected range, never conclude it is free of all vulnerabilities. Consult release notes and separate advisories for that version. Bulletin tables are snapshots at publication date, not permanent static lists.

Source: [December 9 2026 Security Bulletin](https://confluence.atlassian.com/security/security-bulletin-december-9-2026-1904017739.html), [Bitbucket 10.5 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-10-5-release-notes-1822000407.html).

## 13. Bitbucket Data Center Versions and EoS Dates

Atlassian supports branches for **two years from initial feature or LTS release**. Once a branch hits EoS, Atlassian stops supporting that branch. The table below reflects the Atlassian End of Support Policy verified **December 15, 2026**:

| Bitbucket Branch | Classification | EoS Date | Status on 12/15/2026 |
| --- | --- | --- | --- |
| 11.0 | Feature/platform release | 12/08/2028 | Supported |
| 10.5 | Feature release | 09/29/2028 | Supported |
| 10.4 | Feature release | 07/21/2028 | Supported |
| 10.3 | Feature release | 05/12/2028 | Supported |
| 10.2 | **LTS** | 03/03/2028 | Supported |
| 10.1 | Feature release | 11/20/2027 | Supported |
| 10.0 | Feature release | 09/08/2027 | Supported |
| 9.6 | Feature release | 01/18/2027 | Supported, approaching EoS |
| 9.5 | Feature release | 01/07/2027 | Supported, approaching EoS |
| 9.4 | **LTS** | 12/03/2026 | End of Support reached |

### Using the EoS Table

- Identify your current branch and exact EoS date.
- Set internal deadlines well before EoS to allow staging and rollback.
- If a branch nears EoS, do not wait until the final day to start upgrading.
- If a branch is already EoS, treat remediation as high priority; never build long-term plans expecting new patches on that branch.
- Re-check policy periodically since Atlassian can revise support dates.

Source: [Atlassian End of Support Policy](https://confluence.atlassian.com/support/atlassian-support-end-of-life-policy-201851003.html).

## 14. LTS vs. Feature Releases: Which Branch to Choose?

Atlassian offers both feature releases and Long Term Support branches.

| Criterion | Feature Release | LTS Release |
| --- | --- | --- |
| Goal | Access newer features and platforms earlier. | More predictable upgrade cadence for large, complex instances. |
| Changes | May introduce platform/API changes and new compatibility demands. | Focuses on branch stability within the support window. |
| Security fixes | Per policy and supported branch status. | Atlassian backports critical security/product bug fixes during the LTS window; other security fixes backported where architecture permits. |
| Best fit | Organizations able to test and upgrade frequently. | Organizations preferring less frequent major upgrades. |

As of December 15, 2026, **10.2 is the active LTS branch on the EoS list**. 9.4 was previously an LTS but reached End of Support on December 3, 2026.

LTS does not mean skipping patches. Track fixed versions and apply the latest bug-fix release within your supported LTS branch.

Atlassian updated its Security Bug Fix Policy effective **March 15, 2024**: continuing bug-fix support for active LTS releases, while standard bug-fix support targets only the latest feature release. For critical vulnerabilities, Atlassian states fixes ship for the latest feature release and supported LTS branches; older feature branches may require upgrading to the latest feature or LTS rather than awaiting backports. Always inspect each advisory's fixed-version table and bulletin FAQs.

Source: [Bitbucket 8.19 LTS release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-8-19-release-notes-1354498386.html), [Atlassian End of Support Policy](https://confluence.atlassian.com/support/atlassian-support-end-of-life-policy-201851003.html).

## 15. Distinguishing Version EoS from Product EOL

These two terms are distinct:

- **Version EoS:** a branch like Bitbucket 9.4 or 10.2 reaches end of support; upgrade to a supported branch.
- **Product EOL:** the entire product ends its lifecycle per product announcement.

Atlassian announced several Data Center products will reach EOL on **March 28, 2029**. However, the Data Center EOL page explicitly states **Bitbucket Data Center and Bamboo Data Center are excluded from the products reaching EOL on that date**; existing Bitbucket/Bamboo Data Center customers will be eligible for a Bitbucket Hybrid License to continue using Data Center alongside Bitbucket Cloud.

Therefore:

1. Do not apply the March 28, 2029 date as Bitbucket Data Center's EOL.
2. You must still honor EoS dates for each Bitbucket branch.
3. You must still maintain licensing, software maintenance, security patching, and compatibility.
4. Track Bitbucket Hybrid License details and eligibility criteria from Atlassian.
5. Never assume Bitbucket Data Center is exempt from security updates merely because the product continues past 2029.

Source: [Atlassian Data Center End of Life](https://www.atlassian.com/licensing/data-center-end-of-life).

## 16. Lifecycle of Bundled and Underlying Platforms

Bitbucket may remain on a supported branch while its runtime environment or dependencies become deprecated. Track both Bitbucket versions and underlying platforms.

### Example Platform Transitions

| Component | Atlassian Announcement | Impact |
| --- | --- | --- |
| Java 17 | Deprecated starting Bitbucket 10.0 | Must move to Java supported by target version. |
| PostgreSQL 13/14 and PostgreSQL 15 | Deprecation announced; PostgreSQL 15 unsupported from Bitbucket 10.0 per EoS table. | Verify database version before upgrading. |
| Git 2.34.x–2.41.x | Support ended starting Bitbucket 10.0 per deprecation table. | Select a Git version listed in supported platforms for your running version. |
| OpenSearch 1 | Support ended starting Bitbucket 9.0. | Use a supported OpenSearch version. |
| Elasticsearch | Removed starting Bitbucket 9.0; OpenSearch is the supported search distribution. | Do not retain search servers dropped from the support matrix. |
| Windows hosting | Bitbucket Data Center 8.0+ does not support hosting on Windows. | Production hosts must run Atlassian-supported platforms. |

These are examples from end-of-support announcements, not an exhaustive list. Before upgrading, open [Supported platforms](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html) for your exact target version.

### Bitbucket 11.0 Introduces Major Platform Shifts

Bitbucket 11.0 shipped on **December 8, 2026** as a platform release on Atlassian Data Center Platform 9:

- Requires **Java 25**.
- Drops support for **Java 21**.
- Adds support for Microsoft SQL Server 2025 per release notes.
- Removes runtime plugin transformation.
- Several libraries are no longer exported to apps; apps may need to bundle their own dependencies.
- Apps relying on runtime transformation are disabled upon upgrading to 11.0.
- Marketplace apps and custom apps require compatibility checks before production upgrade.

Source: [Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html).

## 17. Distinguishing Bug-Fix, Feature, and Platform Upgrades

| Change Type | Example | Evaluation and Testing |
| --- | --- | --- |
| Bug-fix update | 10.5.3 → 10.5.4 | Read resolved issues/security bulletin, test affected features, follow bug-fix workflow. |
| Feature release | 10.4 → 10.5 | Read release notes, upgrade matrix, platform support, and app compatibility. |
| Major/platform release | 10.x → 11.0 | Analyze breaking changes, runtime, Java, app packaging, APIs, and database/platform. |
| Platform dependency upgrade | Java, database, Git, OpenSearch | Check compatibility matrix and deployment ordering changes. |
| Marketplace app update | Newer app release | Check app vendor, Data Center compatibility, permissions, and release notes. |

Atlassian allows multi-node clusters to perform zero-downtime upgrades strictly within the scope of the **next bug-fix update** following supported procedures. This does not imply feature/major/platform upgrades are zero-downtime.

The 11.0 upgrade guide states upgrading a cluster to a major or minor version incurs downtime. Schedule an appropriate maintenance window and follow exact version instructions.

## 18. Scheduling Patches and Maintenance

A mature process combines two cadences:

### Emergency Cadence

For critical advisories, active exploitation, or severe risk:

1. Triage immediately upon receiving notice.
2. Identify affected instances and versions.
3. Restrict exposure or apply Atlassian-published mitigations if unable to patch immediately.
4. Select a supported fixed version.
5. Prepare emergency change, backups, and risk-proportionate staging tests.
6. Patch as soon as feasible and verify every node.

### Routine Cadence

For monthly security bulletins and bug-fix updates:

- Weekly: check advisories, release notes, and Marketplace app notices.
- Monthly: consolidate CVEs, EoS dates, and patch backlogs.
- Each sprint or maintenance cycle: test and upgrade relevant branches.
- Quarterly: review supported platforms, Java, database, Git, search, OS, and plugin lifecycles.
- Prior to each major release: create dedicated staging, backup, testing, communication, and rollback plans.

This is a suggested internal cadence. If an advisory mandates immediate action, never wait for a scheduled maintenance cycle.

## 19. Pre-Upgrade Preparation

Before picking a maintenance date, complete these checks:

### Determining the Upgrade Path

- Record current and target versions/builds.
- Check the [upgrade guide](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html).
- Check the [upgrade matrix](https://confluence.atlassian.com/bitbucketserver/upgrade-matrix-966065971.html).
- Check target release notes and notable intermediate changes.
- Check End of Support announcements and supported platforms.

Atlassian notes you can upgrade from prior Bitbucket Data Center versions to the latest version without a single mandatory stepped path; nevertheless, migrations and version-specific prerequisites must still be checked.

### Checking Apps and Customizations

1. Open **Administration → Manage apps → Bitbucket update check**.
2. Select the target version and run the compatibility check.
3. Cross-check app versions on Marketplace.
4. Audit custom plugins, scripts, hooks, and REST integrations.
5. Check whether apps rely on Bitbucket-exported libraries or runtime plugin transformation.
6. For Bitbucket 11.0, check Platform 9 and JDK 25 readiness for internal apps.
7. Confirm app vendors provide Data Center-compatible versions.

If an essential app lacks compatibility, weigh deferring the upgrade or temporarily disabling the app under a business-owner-approved plan.

## 20. Staging and Pre-Production Testing

Atlassian recommends creating a staging copy of production and testing the upgrade before upgrading production.

### Creating a Representative Staging

- Match Bitbucket version/build, database type, topology, and Marketplace app versions.
- Ensure representative data while obeying data protection policies.
- Isolate URLs, DNS, webhook receivers, SMTP, CI endpoints, and credentials from production.
- Never allow staging to send emails, trigger builds, or call live webhooks unintentionally.
- Record upgrade timings, errors, logs, and all migration steps.

### Post-Staging-Upgrade Test Suite

| Group | Verification |
| --- | --- |
| Startup | All application nodes boot cleanly. |
| Cluster | Node membership, load balancer, and health checks remain stable. |
| Git | Clone, fetch, push over SSH/HTTPS. |
| Repository | Branches, tags, refs, and repository browsing. |
| PR/review | Open PR, diff, comment, approval, merge checks, and merge. |
| Permissions | Workspace/project/repository permissions and branch restrictions. |
| REST/API | API clients, authentication, pagination, and response contracts. |
| Webhooks | Event delivery, signature validation, and retries. |
| CI/CD | Bamboo/Jenkins integrations, build statuses, and deployment links. |
| Marketplace apps | App loading, UI modules, hooks, background jobs, and permissions. |
| Search | OpenSearch connectivity and indexing. |
| Operations | Logs, metrics, monitoring, backup jobs, and alerting. |

Proceed to production only once staging yields clean results, serious issues are resolved, and owners sign off.

## 21. Backups, Maintenance Windows, and Rollback

### Before Maintenance

- Create consistent backups of Bitbucket home and the external database.
- Back up essential configs, TLS/SSH keys, `bitbucket.properties`, app inventory, and customizations.
- If using Mesh, confirm backups follow Mesh node procedures.
- Verify checksums and backup readability.
- Record restore point, accountable owner, and expected window.
- Notify developers, reviewers, release managers, and CI owners.
- Freeze changes or coordinate pushes/merges per maintenance plan.

### Rollback Must Be Defined Upfront

Never assume reinstalling old binaries alone rolls back an upgrade. Upgrades can modify database schemas, home data, and app states. Rollback plans must specify:

- Pre-upgrade filesystem/database restore point.
- Steps to restore installation and configuration.
- Steps to revert load balancer/DNS.
- Disposition of data created during the maintenance window.
- Rollback decision authority and trigger criteria.
- Post-rollback validation for Git refs, PRs, and permissions.

Test the restore runbook in staging before relying on it for production recovery.

## 22. Cluster Maintenance Runbook

The workflow below summarizes key steps in the Atlassian upgrade guide; always follow detailed instructions for your target version and deployment platform.

1. Announce maintenance start and halt new user traffic to Bitbucket.
2. Configure the load balancer to divert traffic away from Bitbucket.
3. Confirm pre-upgrade backups and restore points are ready.
4. Stop **all application nodes** in the cluster per instructions.
5. Download the exact OS archive/package.
6. Extract into a new installation directory; never overwrite the old installation directory accidentally.
7. Point `BITBUCKET_HOME` to the existing home.
8. Copy required customizations such as service configs, ports, external auth, and Atlassian-documented files.
9. Install the new version across remaining nodes with uniform configuration.
10. Start nodes **one by one sequentially** per Atlassian instructions.
11. Verify cluster connectivity and node status under Administration → Settings → Clustering.
12. Reopen traffic once smoke tests and health checks pass.
13. Monitor logs, Git traffic, PRs, webhooks, and CI post-maintenance.

### Mirrors

If using Bitbucket mirrors or mirror farms:

- Check compatibility between primary and mirror versions.
- Plan mirror upgrades in the order specified by the upgrade guide.
- Post-upgrade, verify mirrors are authorized and back in Online/Synchronized state.
- Never declare an upgrade finished when primary looks good yet mirrors remain unsynchronized.

Source: [Bitbucket Data Center upgrade guide](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html).

## 23. Post-Patch Verification and Closing Changes

Post-deployment, record evidence for every environment and node.

### Version Verification

- Capture version/build from System Information.
- Cross-check every application node.
- Cross-check Mesh versions if deployed.
- Verify Java runtime, database, Git, and OpenSearch against supported platforms.
- Check Marketplace app versions and enabled/disabled states.

### Security Verification

- Confirm fixed version matches the advisory.
- Re-run scanners or version checks if used by the organization.
- Inspect logs for post-patch errors.
- If the advisory indicated active exploitation, execute incident response; patching alone does not prove an instance escaped compromise.
- Rotate credentials or secrets if investigation suggests exposure.
- Retain logs and evidence per security policy.

### Ticket Closure Criteria

Close a patch ticket only when:

1. Fixed version is deployed across all relevant nodes.
2. All core workflows passed smoke tests.
3. Cluster, mirrors, and integrations are healthy.
4. No nodes or environments were missed.
5. Logs/monitoring show no severe new errors.
6. Backup/rollback evidence is archived.
7. Technical owner and business owner sign off.

## 24. Handling Situations Where Immediate Patching Is Impossible

If an advisory requires prompt action while maintenance cannot happen immediately:

- Read mitigations in the specific advisory; never invent workarounds solely from a CVE name.
- Restrict public exposure or access paths per Atlassian recommendations.
- Apply WAF/network restrictions only when confirmed suitable by the advisory or security team.
- Heighten logging/monitoring and watch for anomalies.
- Document owner, deferral reason, remediation deadline, and approver.
- Never equate mitigations with a fixed version; keep the ticket open until patched and verified.
- If exploitation indicators appear, escalate to incident response rather than treating it as a routine change ticket.

## 25. Managing Marketplace Apps and Custom Integrations

Bitbucket Data Center may run Marketplace apps, custom plugins, and external integrations. They require lifecycle management too:

- Monitor vendor release notes/security notices.
- Confirm apps are supported on the target Bitbucket version.
- Audit app permissions and repository access.
- Update apps in staging before production.
- Audit libraries bundled inside custom apps.
- Verify app compatibility with Java/JDK and the Atlassian Data Center Platform of the new version.
- Temporarily disable incompatible apps if business processes allow; document affected features.
- Never install apps from unverified sources or bypass signatures/validation just to push past upgrade errors.

With Bitbucket 11.0, Platform 9 alters plugin packaging and removes runtime plugin transformation—an example where product upgrades compel internal apps to update builds and dependencies.

## 26. Sample Change Register for Patch Management

| ID | Notice/CVE | Affected Version | Fixed Version | Priority | Owner | Internal Deadline | Evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BB-SEC-001 | CVE-2026-21589 | 10.5.0 / 10.2.0 / 9.4.x pre-fix | 10.5.1 / 10.2.8 / 9.4.26 (initial fixed milestones) | P0/P1 by exposure | Platform team | Per advisory | Version, logs, change ID |
| BB-SEC-002 | Dec 2026 Security Bulletin | 10.5.0–10.5.2 | 10.5.3–10.5.4 | P1/P2 | Bitbucket owner | Before next maintenance | System Information |
| BB-SEC-003 | Dec 2026 Security Bulletin | 10.2.0–10.2.9 LTS | 10.2.10–10.2.11 LTS | P1/P2 | Bitbucket owner | Before next maintenance | System Information |
| BB-LIFE-001 | EoS 9.4 | 9.4.x | Supported branch | P1 | Platform architect | Before/urgently post-EoS | Upgrade plan |
| BB-UPG-001 | Platform 11.0 | 10.x | 11.0 | Per change plan | DevEx + Ops | Per roadmap | Staging report |

Rows above are training examples. Fixed versions in advisories reflect publication-date milestones; always verify the latest bulletin in real operations. Never treat sample tables as live system status.

## 27. Hands-on Exercise

**Context:** Organization `acme-dev` runs Bitbucket Data Center 10.5.2 on a three-node cluster with Marketplace apps, a custom plugin, Jenkins integration, OpenSearch, and Git mirrors. The security team forwards the December 2026 Security Bulletin.

### Part A — Bulletin Triage

1. Open the December 9, 2026 Security Bulletin.
2. Determine whether 10.5.2 falls within the affected range.
3. Record fixed versions for the 10.5 branch.
4. Check the release notes date for 10.5.4.
5. Plan tests for apps, custom plugin, Jenkins, mirrors, and cluster prior to maintenance.
6. Write ticket closure criteria and version evidence requirements across all three nodes.

### Part B — Handling an EoS Instance

Another instance runs Bitbucket 9.4.29 on December 15, 2026.

1. Has the 9.4 branch passed EoS?
2. Why should you not wait for a new patch on 9.4?
3. Plan migration to a supported branch.
4. Choose LTS vs. feature release and explain the trade-offs.
5. Identify Java, database, Git, search, and app compatibility checks required.

### Part C — Planning a Move to 11.0

1. Determine whether the current Java runtime supports Java 25.
2. Check whether apps rely on runtime plugin transformation.
3. Check whether custom app dependencies need separate bundling.
4. Build a staging copy and execute an upgrade test.
5. Schedule a maintenance window because platform releases contain breaking changes.
6. Draft backup, rollback, node upgrade order, and smoke test plans.

### Part D — Self-Check Questions

1. How do CVE and CVSS differ?
2. How does a Monthly Security Bulletin differ from a Critical Security Advisory?
3. Why does a dependency's CVSS 9.8 not automatically mean Bitbucket shares the same real-world risk?
4. Can a fixed version in an earlier advisory become outdated when a newer bulletin ships?
5. On what date did Bitbucket 9.4 reach End of Support?
6. Is Bitbucket 10.2 an LTS, and when is its EoS date?
7. Is Bitbucket Data Center included in the March 28, 2029 Data Center EOL?
8. Which Java version does Bitbucket 11.0 require?
9. Which Java version does 11.0 drop support for?
10. Why verify Marketplace apps prior to a platform upgrade?
11. When can a cluster perform a zero-downtime upgrade per guidance?
12. Why is staging needed before production?
13. Which data must be backed up before upgrading?
14. When are mitigations insufficient, requiring incident response?
15. What conditions allow closing a patch ticket?

**Hints:** (1) CVE is an ID, CVSS is a severity scale; (2) bulletins are scheduled monthly, critical advisories can be off-cycle; (3) must evaluate how the dependency is used; (4) yes; (5) 12/03/2026; (6) 10.2 LTS, EoS 03/03/2028; (7) no; (8) Java 25; (9) Java 21; (10) Platform 9 alters plugin packaging/runtime; (11) next bug-fix update under supported conditions; (12) reduce risk and surface incompatibilities; (13) home, database, config, keys, app inventory; (14) when exploitation indicators appear or risk cannot be contained by mitigations; (15) every node patched, smoke tests pass, and evidence captured.

## 28. Patch and Lifecycle Management Checklist

- [ ] Maintain complete version/build inventory across all Bitbucket instances and nodes.
- [ ] Monitor Atlassian Security Advisories & Bulletins.
- [ ] Assign an owner to read and triage urgent advisories.
- [ ] Schedule reviews of monthly bulletins and release notes.
- [ ] Match CVEs against affected versions and fixed versions.
- [ ] Evaluate CVSS alongside exposure, exploitability, and business impact.
- [ ] Maintain inventories for Marketplace apps and custom plugins.
- [ ] Maintain inventories for Java, Git, database, OpenSearch, OS, and Mesh.
- [ ] Track the EoS date of your active branch.
- [ ] Avoid building long-term plans on EoS branches.
- [ ] Distinguish version EoS from product EOL.
- [ ] Maintain a maintenance calendar and emergency change process.
- [ ] Maintain a production-representative staging copy.
- [ ] Establish backup/rollback plans before upgrading.
- [ ] Verify supported platforms and upgrade matrices.
- [ ] Verify app compatibility and customizations.
- [ ] Notify users and CI/release owners.
- [ ] Verify versions across every node post-change.
- [ ] Run smoke tests covering Git, PRs, permissions, webhooks, and CI.
- [ ] Archive evidence and obtain owner sign-off before closing tickets.

## 29. Atlassian Reference Documentation

1. [Security Advisories & Bulletins](https://confluence.atlassian.com/security/public-security-advisories-1236937381.html) — source for urgent advisories and monthly security bulletins.
2. [CVE-2026-21589 — Arbitrary File Access Vulnerability](https://confluence.atlassian.com/security/cve-2026-21589-arbitrary-file-access-vulnerability-impacts-multiple-products-1870495748.html) — example advisory, affected versions, fixed versions, and mitigation.
3. [November 17 2026 Security Bulletin](https://confluence.atlassian.com/security/security-bulletin-november-17-2026-1874690748.html) — example affected/fixed versions across Bitbucket branches.
4. [December 9 2026 Security Bulletin](https://confluence.atlassian.com/security/security-bulletin-december-9-2026-1904017739.html) — latest bulletin cross-checked in this lesson.
5. [Bitbucket Data Center release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-release-notes-872139866.html) — release summaries and resolved issues.
6. [Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html) — Platform 9, Java 25, app compatibility, and breaking changes.
7. [Bitbucket Data Center upgrade guide](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html) — staging, backups, cluster stop/start, and maintenance.
8. [Supported platforms](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html) — runtime, database, OS, Git, and search support matrix.
9. [End of support announcements](https://confluence.atlassian.com/bitbucketserver/end-of-support-announcements-776640855.html) — support changes across Git, Java, databases, and search.
10. [Atlassian End of Support Policy](https://confluence.atlassian.com/support/atlassian-support-end-of-life-policy-201851003.html) — support durations per Bitbucket branch and two-year policy.
11. [Atlassian Data Center End of Life](https://www.atlassian.com/licensing/data-center-end-of-life) — distinguishing EOL Data Center products from Bitbucket Data Center.
12. [Bitbucket 8.19 release notes — LTS and security bug fix policy](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-8-19-release-notes-1354498386.html) — LTS, security bug fixes, and SBOMs.
13. [Atlassian Marketplace](https://marketplace.atlassian.com/) — verify app compatibility and vendor releases.
14. [Atlassian Vulnerability Disclosure Portal](https://www.atlassian.com/trust/data-protection/vulnerabilities) — look up published CVEs and disclosures.
15. [Atlassian Security Bug Fix Policy](https://www.atlassian.com/trust/security/bug-fix-policy) — security bug fix policy and SLOs.

## Summary

Bitbucket Data Center patch management is a continuous lifecycle: **track advisories and bulletins, match CVEs against inventory, pick supported fixed versions, test in staging, deploy via maintenance plans, and verify every node**. Distinguish LTS from feature releases, version EoS from product EOL, and bug-fix updates from platform upgrades. As of December 15, 2026, Bitbucket 11.0 is the latest platform release, 10.2 is the active LTS, and 9.4 has reached End of Support; Bitbucket Data Center is not part of the March 28, 2029 Data Center product EOL. Always re-verify these milestones on official Atlassian pages before any production change.
