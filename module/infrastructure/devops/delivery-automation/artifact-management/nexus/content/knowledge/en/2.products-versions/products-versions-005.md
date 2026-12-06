# Checking Edition Usage Limits and License Terms

> **Chapter:** Products and Versions  
> **Scope:** Sonatype Nexus Repository 3 across Community (CE), Pro, Pro+, and Enterprise editions; self-hosted deployments and essential Cloud differences.  
> **Reference date:** November 30, 2026. Sonatype may update features, pricing, and terms by version or contract; when making purchasing or architectural decisions, re-verify official documentation and entitlements on the actual system.

## 1. Objectives and Context

In **DevOps delivery automation**, Sonatype Nexus Repository stores and distributes artifacts for Maven, npm, Docker/OCI, and many other formats. CI/CD systems may rely on Nexus to pull dependencies through a **proxy**, publish build outputs to a **hosted** repository, and consume packages through a **group repository**. As artifact counts and request volume grow, edition selection directly impacts publishing reliability, service recovery, scaling, and software supply chain protection.

After this lesson, learners will be able to:

1. Distinguish **Community Edition technical limits**, **edition feature entitlements**, and **commercial license terms**.
2. Read `components`, `requests per day`, `peak components`, and `monthly requests` accurately without guessing from disk usage or CI job counts.
3. Inspect edition, license status, expiration date, and entitlements via the UI or API.
4. Identify limit-overrun risks, plan for growth, and select appropriate mitigations without losing artifacts that must be preserved.

**Operational principle:** The question "does running Nexus support this feature?" differs from "is our organization entitled to use this feature under our contract?". Both must be answered.

## 2. Distinguishing Edition, License, and Entitlement

Three concepts that are often conflated:

| Concept | What to Check | Examples |
|---|---|---|
| **Edition** | Product capability tier in the running version | CE, Pro, Pro+, Enterprise |
| **Usage limit / meter** | Usage metrics and enforced thresholds | Total components, 24-hour HTTP requests, monthly requests, monthly peak components |
| **License / entitlement** | Granted usage rights, features, validity, and capacity scope | Valid `.lic` file; Pro+ includes Repository Firewall; contracted usage limits |

### 2.1. Practical Comparison by Need

| Aspect | Community Edition | Pro | Pro+ | Enterprise |
|---|---|---|---|---|
| Best suited for | Individuals, small teams | Production CI/CD needing high availability and governance | Organizations needing dependency risk control upon repository intake | Multi-region/enterprise-wide artifact distribution |
| Model | Free self-hosted | Self-hosted or Sonatype-supported service models | Same as Pro | Per Enterprise agreement |
| CE operational thresholds | **40,000 components** and **100,000 requests/day** | No CE-style block on adding components; check commercial usage quotas | Same as Pro plus added entitlement | Per contract/entitlement |
| HA, clustering, SSO/SAML/OIDC, cloud blob storage | Not in CE | Yes | Yes | Yes |
| Malware quarantine / policy gates via Repository Firewall | Not in CE | Requires separate Firewall entitlement if used | Included per version and configuration requirements | Included per tier terms |
| Artifact distribution CDN | No | No | No | Yes |
| Commercial support | Community channels | Per tier | Per tier | Per tier |

Sonatype introduced **Pro+ starting in Nexus Repository 3.97.0** and **Enterprise starting in 3.98.0**. Some Enterprise features remain marked *coming soon*; do not assume that merely having the Enterprise edition means every roadmap capability is implemented. Verify specific capabilities via [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) and [Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html).

**Note on Pro:** "Lacks CE's 40k/100k hard limits" **does not mean** "unlimited usage under contract." Usage-based Pro tiers can define allotted **requests/month** and **total/peak components**; inspect the Licensing page and your contract for your organization's exact allowances. Do not substitute sample numbers from a pricing page for a contract limit.

### 2.2. Edition vs. Software Version

- **Version** (e.g., `3.96.x`, `3.97.x`, `3.98.x`) determines whether a feature exists and is supported in the binary.
- **Edition** determines which features are permitted within that version.
- **License** activates commercial entitlements on self-hosted deployments. Installing a newer binary does not grant Pro/Pro+.
- On a self-hosted instance with no valid commercial license activating paid rights, the system runs as CE; however, an **installed commercial license that has expired** is a different scenario carrying service-interruption risk (see Section 6).

In self-hosted environments, Sonatype uses a `.lic` file for Pro/Pro+/Enterprise. On Nexus Repository Cloud, Sonatype provisions entitlements by subscription and does not require admins to upload a `.lic` file via the UI as in self-hosted. Do not mechanically apply Cloud storage/egress billing models to self-operated CE.

## 3. Community Edition Usage Limits

Per current Sonatype documentation, CE for small teams has two thresholds:

- **Maximum 40,000 components** on the instance.
- **Maximum 100,000 HTTP requests/day** to repository endpoints. CE's *Requests Per Day* metric represents requests over the **trailing 24 hours**, recalculated hourly.

When an instance **exceeds either threshold**, Nexus Repository CE **prevents adding new components** until usage **drops below both thresholds**. Never misdescribe this as "Nexus deletes artifacts" or "all requests are blocked": documentation specifically confirms blocking the addition of new components. This can prevent **publish** pipelines from completing and disrupt fetching new uncached components through proxies. Verify actual behavior in your running environment.

Metrics carry latency: typical metrics can take **up to roughly an hour** to refresh; monthly request totals refresh **once per day**. After cleanup, avoid repeatedly retrying publishes before metrics update.

### 3.1. A "Component" Is Not a "File" or "GB"

Nexus counts **component records in repositories**, which map to *assets* (files) per format:

| Format | How Components Are Counted | Common Counting Mistakes |
|---|---|---|
| **Maven** | One `groupId:artifactId:version` coordinate | One version holds `.pom`, `.jar`, sources, and checksums; each file is not automatically a separate component |
| **npm** | One package + version, typically one `.tgz` archive | Multiple downloads of the same version do not create new components in the same repository |
| **Docker/OCI** | One stored manifest counts as a component; tags reference manifests, layers are assets | Counting every tag or layer as a component is wrong; two tags pointing to the same manifest may be one component |
| **Raw** | Each file is one component | Unlike Maven, multiple assets are not grouped by GAV |
| **PyPI** | Depends on name, version, and qualifier/extension | Same name and version with different distribution/extension files may require separate consideration |

Example: a Java application publishes `com.acme:billing-api:1.4.0` with a JAR, POM, and sources; that is **one Maven component** by GAV coordinates. If a Docker image has three tags pointing to three distinct manifests, Nexus counts **three components**, even if those images share many layers. Never run `du -sh` on a blob store to infer component count.

Count components **actually stored** across the instance's repositories, including cached proxy contents. Group repositories aggregate member repositories; avoid double-counting records simply because artifacts are accessed via multiple group URLs.

### 3.2. A "Request" Is Not "One Build"

Nexus counts HTTP requests to `/repository/*` paths. Operations that increase request count include:

- Maven resolving metadata, POMs, JARs, checksums, and SNAPSHOTs.
- npm fetching metadata, tarballs, version checks, and installing dependencies through proxy.
- Docker pulls querying manifests and multiple layers with `GET`/`HEAD`; a single `docker pull` can generate dozens of HTTP requests.
- CI/CD publishing packages, syncing metadata, or accessing repository endpoints.

Do not multiply "150 daily pipelines" by one request and assume ample headroom remains. Measure **actual Nexus request counts** via Usage Center or metrics. Distinguish CE's rolling 24-hour count from **UTC monthly** totals used in usage-based contracts.

### 3.3. Status Classification Examples

| Hypothetical Scenario | Total Components | Requests / 24h | Conclusion |
|---|---:|---:|---|
| A: Small team | 24,000 | 45,000 | Headroom remains under both CE caps |
| B: Many old build versions | 42,000 | 70,000 | Exceeds component cap → cannot add new components until back below limits |
| C: Burst of Docker builds | 29,000 | 112,000 | Exceeds request cap → cannot add new components until back below limits |
| D: Near limits | 38,000 | 94,000 | Under caps, but high risk when multiple pipelines release concurrently |

These numbers are for practicing metric interpretation only, not a snapshot of an actual instance.

## 4. Inspecting Directly in the Admin UI

Applies to users with appropriate admin/monitoring permissions. Menu names may vary between the classic UI and **Nexus One UI**.

**Step 1 — Confirm version and deployment model.** Record the Nexus Repository version, self-hosted vs. Cloud, single-node/HA topology, database, and requirements for HA, SSO, blob storage, replication, and Firewall. Cross-check the version-specific Feature Matrix.

**Step 2 — Inspect edition and license.** In self-hosted, open **Settings → Licensing** (on some screens under **Settings → System → Licensing**). Record:

- Edition/license type and entitled features.
- Effective date, expiration date, and validity status.
- Request and component entitlements if a usage-based license displays them.
- Licensee entity/organization; verify against your contract, and never paste sensitive license file contents into public tickets.

**Step 3 — Check Usage Center / Usage Metrics.** Log in as an administrator, open **Usage Center**, and capture **Total Components** and **Requests Per Day** on CE. With metered commercial licenses, open the **Historical Usage/Usage** tab on the Licensing page to check **Monthly Total Requests** and **Peak Components**. Sonatype documentation notes historical metrics starting from **3.80.x onward**; historical data starts collecting only after upgrading and accumulates over time rather than retroactively filling 12 months prior to the upgrade.

**Step 4 — Compare against the relevant thresholds.** CE: compare current components and 24-hour requests against 40,000 / 100,000. Pro/Pro+/Enterprise: compare consumption metrics against the instance/subscription's commercial entitlements and terms. Cloud: use the metrics and units defined in the Cloud tier.

**Step 5 — Archive evidence.** Record date/time and timezone, edition, version, metric type, measurement timestamp, applicable thresholds, headroom, reviewer, and action decision. Never equate a *last 24 hours* metric with a "UTC calendar day."

## 5. Checking via REST API and Metrics

In automated operations, APIs feed license and usage data into reports, alerts, or pre-release gates. The commands below are **read-only** and assume the runner has `curl`, `jq`, valid HTTPS, and an appropriately authorized account. Environment variables should be injected from a secret store; never write passwords in scripts or CI logs.

### 5.1. Reading Self-Hosted License Info

Official API:

```http
GET /service/rest/v1/system/license
Accept: application/json
```

Shell example:

```bash
# NEXUS_URL, NEXUS_USER, and NEXUS_PASSWORD are provided via environment.
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --header 'Accept: application/json' \
  "$NEXUS_URL/service/rest/v1/system/license" |
jq '{
  licenseType,
  effectiveDate,
  expirationDate,
  maxRepoComponents,
  maxRepoRequests,
  features
}'
```

Fields like `expirationDate`, `licenseType`, `maxRepoComponents`, and `maxRepoRequests` represent **licensed entitlements**, not current consumption metrics. Do not assume `0`, `null`, or missing fields mean "unlimited": check the API documentation for your running release and your actual entitlement. If the API returns no data, check URL, access permissions, HTTP status, and edition before concluding no license is installed.

**Never automatically invoke** `POST /service/rest/v1/system/license` or `DELETE /service/rest/v1/system/license` as a "check": they modify the active license.

### 5.2. Reading Usage Snapshots

Per Sonatype guidance, the metrics API is:

```http
GET /service/metrics/data
```

Example:

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$NEXUS_URL/service/metrics/data" |
jq '{
  total_components_now:
    .gauges["nexus.analytics.component_total_count"].value,
  requests_today_utc:
    .gauges["nexus.analytics.content_request_count"].value.day
}'
```

This endpoint requires the `nexus:metrics:read` privilege. Use `total_components_now` to observe total components at the sampling instant. `requests_today_utc` in this example is a **UTC daily counter** per the endpoint and does not automatically match CE's **rolling 24-hour** display. To accurately verify CE quota status, prefer the **Requests Per Day** metric in the running instance's Usage Center.

For usage-based licenses, track **monthly peak components** and **monthly UTC total requests**; the Historical Usage tab in newer versions is much more reliable than summing logs manually. When collecting metrics yourself, sample consistently, check for duplicates or missing days, and verify timezone handling.

### 5.3. Suggested Periodic Check in CI/CD

An independent pre-release check job can follow this flow:

```mermaid
flowchart TD
    A[Collect edition, version, license] --> B[Read Usage Center / API]
    B --> C{Correct measurement units and thresholds?}
    C -->|No| D[Cross-check docs, contract, and API]
    C -->|Yes| E{Near or over threshold?}
    E -->|Yes| F[Evaluate growth, cleanup, or tier upgrade]
    E -->|No| G[Continue periodic monitoring]
    F --> H[Re-verify after action]
```

Never auto-delete production artifacts solely due to a quota alert: an older version may be actively running or serve as an incident rollback point.

## 6. Verifying License Terms and Feature Entitlements

### 6.1. Mandatory Questions for Commercial Editions

Review the license shown in Nexus alongside the **EULA**, order/subscription forms, and related entitlement documentation:

1. Which **deployment environment**, organization, and expiration date is the license valid for?
2. Is the purchased tier **Pro, Pro+, or Enterprise**, and are features like HA, SSO, content replication, cloud blob storage, or Firewall included in the entitlement?
3. Does the contract meter/report usage by **requests/month**, **peak/total components**, or other units? What are the exact limits and the process for purchasing additional capacity?
4. Are separate licenses, versions, or add-on components required? For example, **self-hosted Pro+ from 3.97.0** using Repository Firewall requires **Nexus Repository 3.97+**, **IQ Server 208+**, matching license files installed on **both Nexus and IQ Server**, plus configured integration/policies.
5. Have renewal schedules, owners, expiry alert channels, and license replacement procedures been agreed upon?

**Distinguish package "license compliance" from the Nexus license.** Dependency license policy features (such as blocking packages with disallowed OSS licenses) belong to Pro+/Firewall supply chain controls. They do not substitute for complying with the Nexus Repository product's EULA and entitlements.

The public `sonatype/nexus-public` repository declares the **Eclipse Public License 1.0** for that source code. This does not mean every binary, commercial plugin, entitlement, or Sonatype service falls under the same terms. To determine legal obligations, verify the license of the **exact distribution and components** in use along with your EULA/commercial agreement.

### 6.2. What Happens When a Commercial License Expires?

Sonatype's **Expired Licenses** documentation states that when a license expires, Nexus Repository is disabled except for **installing a new license** or **generating a support zip**. Therefore:

- Check expiration dates ahead of major release cycles.
- Configure **License Expiry Notification** and recipient lists; monitor Status Checks.
- Rehearse the renewal workflow in an appropriate environment, store `.lic` files securely, and keep recovery copies.
- When running a **cluster**, ensure every node has a valid license; apply updates per the HA guide for your version.
- With containers/Kubernetes, persist license data and configuration across pod restarts; never leave the license solely on ephemeral container filesystems.

Do not assume an expired license automatically downgrades to CE and lets pipelines continue running normally.

### 6.3. Upgrading Editions and Verifying Post-Change

For self-hosted deployments, installing a valid license activates edition entitlements on the existing binary **without reinstalling the binary**, though features requiring a newer release still require following the supported upgrade path. After installing a license via the UI, Sonatype instructs **restarting** for the license to take effect; afterward, re-check the Licensing page, service status, and test required feature permissions.

With Pro+ on Nexus **prior to 3.97.0**, a Pro+ entitlement does not automatically enable Repository Firewall; you must upgrade to a supported version and install a compatible IQ Server. Never perform production upgrades or permission provisioning without a backup plan, testing, and a change window.

## 7. Practical Scenario: Evaluating One Nexus Instance for Three CI/CD Teams

Suppose an organization has:

- 9 Maven projects deploying `SNAPSHOT` builds continuously.
- 5 Node.js services publishing internal npm packages.
- 18 Docker microservices rebuilding images on merges or releases.
- Maven/npm/Docker `proxy` repos caching external dependencies; `group repositories` serve as shared developer access points.

Hypothetical metrics report:

| Metric | Week 1 | Week 4 | Meaning |
|---|---:|---:|---|
| Total components | 27,500 | 37,600 | +10,100 components; CE is at 94% of component cap |
| Peak Requests Per Day | 63,000 | 96,500 | Reached 96.5% of CE request cap |
| Upcoming changes | — | More Docker builds ahead of release | Risk of breaching request cap during concurrent build bursts |

**How to evaluate:**

1. **Verify metrics:** Are numbers directly from the instance or pipeline estimates? Are requests rolling 24-hour or UTC daily? Are components double-counted across group repositories?
2. **Identify growth drivers:** old Maven snapshots, unreferenced Docker images, npm prereleases, or fast-growing proxy caches; analyze by repository type and retention strategy.
3. **Define retention requirements:** running versions, rollback releases, audit-mandated artifacts, and actively deployed images must be protected.
4. **Reduce usage safely if appropriate:** curb duplicate builds, optimize build caching, and consider removing unneeded items under a backup-protected process. Available cleanup policies and criteria must be checked by **edition + version**; certain advanced cleanup options require Pro/PostgreSQL.
5. **Evaluate edition upgrade:** if components/traffic keep rising or HA, SSO, or Firewall are needed, collect 30–90 days of metrics to select the right commercial tier and entitlement capacity. Do not wait until publishing is blocked to start procurement or renewal.

For CE, an **internal warning threshold** such as 75–85% helps teams prepare early, but that is a team operational choice—**not** a new hard limit set by Sonatype.

## 8. Symptom-Based Troubleshooting

| Symptom | Check First | Reasonable Action |
|---|---|---|
| Maven/npm publish or Docker push fails to add new components | Is CE over 40k components or 100k requests/24h? What error is in the logs? | Check both metrics; safely reduce usage or upgrade entitlement; re-check after metric refresh |
| Usage stays high after deleting a few artifacts | Did actual component records decrease? Is there UI lag? | Wait for refresh cycle; verify right repository/asset; distinguish component reduction from blob space reclamation |
| Pulling one Docker image generates excessive requests | Are manifests, metadata, and layers re-checked repeatedly? | Inspect request logs/metrics, measure with real traffic, optimize CI frequency and caching |
| Historical Usage tab is empty | What Nexus version is running? When was 3.80+ upgraded to? | Confirm collection start period; use current metrics and external monitoring without fabricating history |
| SAML, HA, or cloud blob storage missing | Edition, version, entitlement, and valid license? | Cross-check Feature Matrix and installed license; perform valid upgrade/licensing |
| Pro+ cannot use Firewall yet | Nexus ≥ 3.97? IQ Server ≥ 208? License on both? Protected repos configured? | Complete all integration prerequisites and test in a sandbox repo |
| License expiring or expired | `expirationDate`, notifications, EULA, and renewal contract | Renew, install license properly, verify after restart; if expired, prioritize service recovery |

**An important distinction:** cleanup can reduce visible component counts, yet blobs marked for deletion remain on disk until compaction runs. Conversely, compaction reclaims storage—it is **not** a way to "reset request quotas." For rollback or compliance-retained artifacts, delete only after checking dependencies and retention policies.

## 9. Operational Edition Audit Record Template

Copy this template into change tickets or runbooks:

```text
System/URL (internal): ______________________________
Audit date, timezone: _______________________________
Verifier: ___________________________________________
Nexus version / deployment: _________________________
Current edition: ____________________________________
License type / expiry / entitlement: ________________
Total components (point in time): ___________________
Requests Per Day (24h, CE if applicable): ___________
Monthly Peak components / Total requests (if appl.):_
Applicable CE cap or commercial limit: ______________
Required features (HA, SSO, Firewall...): ___________
Feature Matrix / EULA / contract check: _____________
Risks to release/rollback schedule: _________________
Decision, owner, due date: __________________________
Next review date/time: ______________________________
```

**Passing criteria:** edition/version verified, usage measured in exact units, entitlements and expiration validated, limit-overrun impact understood, and monitoring owner assigned. You cannot claim "license compliance" merely because the service is running and returning HTTP 200.

## 10. Self-Check Questions

1. CE has 31,000 components but 110,000 requests in the last 24 hours. Why can publishing fail even though components are under 40,000?
2. One Maven component contains a POM, JAR, and sources JAR. Why should it not be counted as three components?
3. How do two Docker tags pointing to the same manifest differ in component count from two tags pointing to two distinct manifests?
4. Why is `requests_today_utc` from the Metrics API insufficient as a direct substitute for CE's `Requests Per Day`?
5. A Pro instance has an active license but contracted usage allowances. Can you conclude there are "no limits at all"?
6. Pro+ is installed on Nexus 3.96 with no IQ Server; why can Repository Firewall not be used immediately?
7. When a commercial license expires, why must you not build a recovery plan assuming automatic fallback to CE?
8. Should all old Docker images be deleted immediately upon reaching 90% quota? What evidence is required before deciding?

## 11. Official Documentation References

These links are the sources to **check at implementation time**, especially when editions or licensing policies change:

1. [Nexus Repository Editions and Feature Availability](https://help.sonatype.com/en/nexus-repository-tiers-and-feature-availability.html) — editions, features, CE caps, Pro+ and Enterprise conditions.
2. [Nexus Repository Feature Matrix](https://help.sonatype.com/en/nexus-repository-feature-matrix.html) — feature entitlements.
3. [Usage Center](https://help.sonatype.com/en/usage-center.html) — CE: 40,000 components, 100,000 requests/day, overrun impact, update latency.
4. [Usage Metrics](https://help.sonatype.com/en/usage-metrics.html) — request definitions, time windows, and metrics by edition.
5. [How Components are Defined within Nexus Repository](https://help.sonatype.com/en/nexus-repository-component-definitions.html) — Maven/npm/Docker/Raw and other formats.
6. [Usage-Based Consumption Guide for Self-Hosted Deployments](https://help.sonatype.com/en/usage-based-consumption-guide-for-self-hosted.html) — monthly requests, peak components, historical views, and Metrics API.
7. [License Management](https://help.sonatype.com/en/license-management.html) and [Licensing API](https://help.sonatype.com/en/licensing-api.html) — reading, installing, and renewing licenses; expired state.
8. [Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) — cleanup rules and feature/version limits.
9. [2026 Self-Hosted Nexus Repository Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html) — verify before upgrading versions.
10. [Sonatype Nexus Repository source license (EPL-1.0)](https://github.com/sonatype/nexus-public/blob/main/LICENSE.txt) — license of the public source repo, distinct from commercial entitlements.

> **Practical takeaway:** measure usage from the instance's actual data sources, verify edition and license against entitlements, and only then decide whether to stay on CE, optimize retention, or upgrade to Pro/Pro+/Enterprise.
