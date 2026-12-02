# Monitoring Service Status and Preparing Information When Support Is Needed

## 1. Why does the release workflow need an operational runbook?

A Maven Central release can be delayed or fail for many different reasons: the Portal is experiencing an incident, the corporate network blocks connections, a token or namespace permission is invalid, deployment validation fails, the archive is too large, publishing limits are hit, or download traffic is rate-limited. These causes look quite similar in CI logs yet require different actions.

For example:

- Maven reporting a timeout when downloading dependencies does not automatically mean Maven Central is down.
- The Portal returning a deployment ID after upload does not mean the artifact has been published.
- HTTP 429 when downloading dependencies is a consumption traffic limit signal; it differs from monthly publishing limits on file count, release size, and release count.
- HTTP 403 when downloading from Central can be a policy block; HTTP 403 when calling Publisher API can also be a permissions or authentication issue.

A sound operational workflow should start by identifying the failing service and operation, gathering reproducible evidence, checking relevant limits, and only then contacting support. This helps teams avoid futile retries, preserve investigative data, and shorten recovery time.

Within the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson focuses on operating Central Publisher Portal and Maven Central: monitoring service status, tracking usage limits, handling upload/consumption errors, and preparing a well-documented support request.

### Learning objectives

After this lesson, learners can:

1. Locate the right status page for Maven Central and distinguish service components.
2. Classify errors by HTTP status, operation, and deployment stage.
3. Check deployment state via Portal UI or Publisher API.
4. Monitor file count, release size, and release count in Usage Center.
5. Distinguish publishing limits from consumption rate limits and the upload archive size limit.
6. Choose appropriate actions to reduce usage, retry, or halt the pipeline.
7. Collect logs, egress IPs, deployment IDs, and reproduction steps to request support.

## 2. Distinguishing services to monitor

Maven Central is an ecosystem with multiple endpoints and functions. When an error occurs, first identify which component is being used:

| Component | Role | URL/status to check |
| --- | --- | --- |
| Central Repository CDN | Serves POM, JAR, checksums, and signatures to consumers | `https://repo.maven.apache.org/maven2`; CDN status component at `https://status.maven.org/` |
| Central Publisher Portal | Sign-in, upload, validation, publishing, and deployment management | `https://central.sonatype.com`; Portal status component |
| Publisher API | Bundle upload, status checks, publish/drop deployments | `https://central.sonatype.com/api/v1/publisher` |
| Central Search | Component search and indexing | `https://search.maven.org` |
| Maven Central Usage Center | View organization publishing usage and thresholds | `https://central.sonatype.com/publishing/usage` |

Do not use a single signal to conclude that all services are healthy or all are broken. For example, Search might not yet show a new release while artifact files are already downloadable from the CDN; the Portal might be operational while build machines cannot reach the CDN due to an internal proxy.

### Official status page

Open `https://status.maven.org/` to check current status and incident history. The status page separates components such as:

- CDN serving `repo1.maven.org`.
- Portal `central.sonatype.com`.
- Portal for SNAPSHOTs.
- Legacy Search `search.maven.org`.
- Cloudflare CDN/Cache.

Check the status of the relevant component, incident start/end times, and impact description. The page can send notifications via email, Slack, Atom, or RSS; operations teams can subscribe to an appropriate channel for alerts.

Sonatype documentation instructs checking `status.maven.org` first before investigating internal networks, Central incidents, or IP blocks. https://central.sonatype.org/central-status/

## 3. Incident triage workflow before acting

Do not start by re-running the entire pipeline. Answer in sequence:

1. **Which operation failed?** Dependency download, artifact search, Portal login, bundle upload, validation, or publish?
2. **Which endpoint failed?** CDN, Portal, Search, or API?
3. **Which HTTP status was returned?** 401, 403, 404, 429, 5xx, or timeout?
4. **Where did the error occur?** One developer machine, one CI runner, the entire organization, or a shared egress IP?
5. **Does the status page report a matching incident?**
6. **Does Usage Center show a publishing limits warning?**
7. **Does the error reproduce when tested from another controlled network environment?**

Triage diagram:

~~~mermaid
flowchart TD
    A["Record error and endpoint"] --> B["Check status.maven.org"]
    B --> C{"Component incident?"}
    C -->|Yes| D["Monitor incident, keep deployment/logs"]
    C -->|No| E["Check HTTP status and request"]
    E --> F{"Portal publishing or Central download?"}
    F -->|Portal/API| G["Check token, namespace, deployment, upload size"]
    F -->|Download| H["Check network, proxy, egress, cache, and rate limit"]
    G --> I["Check Usage Center if publishing limit"]
    H --> J["Distinguish 403, 404, 429, and 5xx"]
    I --> K["Collect evidence and contact the right channel"]
    J --> K
    D --> K
~~~

If the status page reports everything operational, keep investigating. Green status cannot check proxies, firewalls, DNS, NAT, account permissions, or build configurations on the organization's side.

## 4. Testing connectivity and collecting technical details

Test a known-existing artifact URL to separate connectivity issues from GAV errors. For example, the Apache Maven POM:

~~~text
https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9.pom
~~~

### Linux/macOS

~~~bash
curl -sS -o /dev/null -w \
  "http=%{http_code} connect=%{time_connect}s first_byte=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download}\n" \
  -I https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9.pom

curl -IL https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9.pom

nslookup repo.maven.apache.org
traceroute repo.maven.apache.org
~~~

### Windows PowerShell

~~~powershell
curl.exe -sS -o NUL -w "http=%{http_code} connect=%{time_connect}s first_byte=%{time_starttransfer}s total=%{time_total}s bytes=%{size_download}" -I https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9.pom

curl.exe -IL https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9.pom

nslookup repo.maven.apache.org
tracert repo.maven.apache.org
~~~

Record timestamp, HTTP status, connection time, redirects, DNS results, and runtime environment. If only one runner fails, compare results with another machine using the same GAV but a different egress. If multiple systems fail together, check proxy/NAT/VPN or provider incidents.

Do not paste unfiltered full debug output into public tickets. Maven/Gradle logs may contain internal URLs, usernames, tokens, or environment details; mask sensitive data before sharing.

## 5. Distinguishing common error codes

| Code/outcome | Common context | Investigation direction |
| --- | --- | --- |
| `401 Unauthorized` | Portal API or Portal session | Expired/wrong token, malformed header, credentials not issued |
| `403 Forbidden` | Publisher API/namespace or download from Central | Check namespace permissions when publishing; for downloads, check policy/abuse blocks and egress IP |
| `404 Not Found` | Wrong GAV/path, file not yet published, or wrong classifier URL | Check groupId/artifactId/version, repository path, deployment status, and index delay |
| `429 Too Many Requests` | Download/consumption from Maven Central or rate-limited API | Check endpoint type and usage pattern; reduce traffic, cache, and avoid aggressive retries |
| `5xx` | Server, CDN, gateway, or intermediate service | Check status page, request timestamp, and retry with backoff where appropriate |
| Timeout/DNS/TLS | Internal network, proxy, DNS, firewall, certificates, or service | Check curl, DNS, route, proxy, and truststore |
| `413` or upload size error | Upload archive exceeds limit or proxy limits body size | Check bundle size and proxy limits; Portal upload currently supports archives up to 1 GB |

**Do not lump every 403 error into a single cause.** When publishing, 403 can mean missing namespace permissions or authentication issues; when downloading from Maven Central, 403 can indicate traffic blocked under Terms of Service or anti-abuse mechanisms. Read the response content and endpoint before drawing conclusions.

HTTP 429 and 403 on the download path also differ: 429 is a temporary rate-limit signal; 403 can be stricter policy enforcement. Do not try rotating IPs, spoofing User-Agent, or bypassing proxies to evade blocks. https://central.sonatype.org/faq/403-error-central/

## 6. Inspecting deployments when upload/publish fails

With Central Publisher Portal, upload, validation, and publish are separate steps. After a successful upload, save the deployment ID and monitor its state:

| State | Meaning | Action required |
| --- | --- | --- |
| `PENDING` | Waiting for the validation service | Wait and re-query |
| `VALIDATING` | Portal is validating the bundle | Wait, read results once finished |
| `VALIDATED` | Bundle passed validation | If `USER_MANAGED`, wait for an authorized person to Publish |
| `PUBLISHING` | Syncing to Maven Central | Track using the same deployment ID |
| `PUBLISHED` | Published successfully | Verify consumer/download |
| `FAILED` | Deployment has errors | Save errors and evidence before fixing |

You can view deployments in the Portal's Deployments tab or call the Publisher API:

~~~bash
curl --request POST \
  --header "Authorization: Bearer ${CENTRAL_TOKEN}" \
  "https://central.sonatype.com/api/v1/publisher/status?id=${DEPLOYMENT_ID}"
~~~

The example above assumes the token and deployment ID are placed in secure environment variables; do not record secret values in command history or logs. The status response includes deployment ID, deployment name, state, PURL, and errors when present.

If a deployment is FAILED and Sonatype support is needed, **do not drop the deployment before saving evidence or before being instructed**. Files attached to the deployment can be helpful for investigation. If the Portal did not create a deployment ID, check the archive, size, and structure before re-uploading.

## 7. Upload archive size limit

Central Publisher Portal currently supports archives up to **1 GB per upload**. The archive must extract cleanly and follow Maven Repository Layout. An archive may contain multiple components, though each upload request sends a single archive.

Before uploading:

~~~bash
ls -lh central-bundle.zip
unzip -t central-bundle.zip
unzip -l central-bundle.zip
~~~

PowerShell:

~~~powershell
Get-Item -LiteralPath "central-bundle.zip" | Select-Object Name, Length
tar -tf central-bundle.zip
~~~

If the bundle exceeds 1 GB:

- Check whether the archive contains extra build files, backups, test reports, or binaries not meant to be published.
- Remove duplicate files or alternate archives with no value to consumers.
- Optimize unnecessary large resources in JAR/Javadoc.
- Split independent releases into appropriate deployments without breaking version relationships or cross-module synchronization requirements.

Do not remove required POMs, signatures, checksums, sources, or Javadoc solely to reduce size. If the archive is under the limit and extracts cleanly yet still fails to upload, save logs/screenshots/reproduction steps and contact Central Support. https://central.sonatype.org/publish/publish-portal-upload/

## 8. Publishing limits: tracking file count, release size, and release count

Publishing limits apply to an organization's **publishing activity**. They differ from download rate limits. Sonatype currently tracks three metrics per organization:

| Metric | Measures | Example growth causes |
| --- | --- | --- |
| File count | Total number of files published during the month | Many classifiers, modules, platform variants, generated files, or duplicate files |
| Release size | Total size of files published during the month | Large JARs, native binaries, static resources, or documentation archives |
| Release count | Number of release events during the month | Publishing every minor change or overly frequent automated releases |

Metrics are aggregated at the organization level and may encompass multiple namespaces. They are evaluated by the current calendar month, not a multi-month average. A large release or security fix cycle still counts in full toward that month.

### Usage Center is the source of active thresholds

Sign in to Central Publisher Portal and open `Publishing → Usage Center`:

`https://central.sonatype.com/publishing/usage`

Usage Center displays:

- Aggregate figures for the organization in the current month.
- File count, release size, and release count.
- Status showing within limits, approaching, or critical warning level.
- Detailed data by namespace if the user's permissions allow.
- Three-month trends and CSV data export capability.

Metric cards show color indicators: yellow starting around 75% to warn of approaching capacity, red starting at 90% to signal critical levels. The organization's actual thresholds are shown right inside Usage Center and may change under Sonatype policy. Do not use a percentile table in documentation guides to infer the quota applied to your account. https://central.sonatype.org/publish/publish-portal-usage-center/

### Periodic monitoring method

1. Select the right organization in Usage Center.
2. Record file count, release size, and release count at the start/end of the period.
3. Open the namespace table to identify which project generates most of the usage.
4. Inspect three-month trends to distinguish one-off spikes from steady growth.
5. Export CSV if needed to reconcile against CI release history.
6. If a namespace is grouped under the wrong organization or data is anomalous, contact Central Support with the organization, namespace, and discrepancy description.

Do not look only at aggregate metrics. One namespace may be the source of high file count while another generates large release size; remediation differs accordingly.

## 9. Grace period and enforcement conditions

When an organization exceeds a publishing threshold during a month, Sonatype applies a **30-day grace period** instead of blocking immediately. This grace period gives teams time to audit usage, reduce file count/size/frequency, or request a higher limit.

Operational principles:

- The grace period triggers when a threshold is exceeded during a month.
- If the grace period ends while the organization still exceeds that metric, new releases that keep pushing that metric over the threshold may be rejected.
- Enforcement applies to the exceeded metric and scope (organization or namespace), not as a default lock on all organization activity.
- Previously published artifacts remain downloadable; publishing limits do not delete old releases.
- The grace period resets after **two consecutive months** below thresholds; a subsequent overage can start a new grace period.

If a planned large release or security fix is expected to exceed a threshold, contact Sonatype before publishing instead of waiting until pipelines are blocked. Cases needing a grace period extension are evaluated case by case. https://central.sonatype.org/publish/maven-central-publishing-limits/

## 10. Distinguishing community open source from company/commercial publishing

Publishing volume and commercial nature are two independent factors.

Under current Sonatype policy, effective **01-10-2026**, if any published artifact is commercial in nature — meaning it supports the adoption, integration, or operation of the organization's commercial product/service — the organization requires Maven Central Publisher Pro, regardless of whether file count, release size, or release count stays within free thresholds.

Examples that may fall under commercial publishing scope:

- SDKs and generated clients tied to commercial products.
- Drivers, agents, integrations, or platform components distributed to customers.
- Developer tools or build tooling that are part of a commercial distribution model.
- Libraries used to deploy, integrate, or operate commercial services.

A company-sponsored open-source project is not automatically considered commercial. Evaluate whether the artifact participates in go-to-market, adoption, integration, or operation of a commercial product/service, or is genuinely an independent community open-source project.

If an organization has both commercial artifacts and some independent community artifacts, it can request an exemption per artifact or groupId for eligible community open-source portions. Prepare:

- Specific organization and namespace/groupId.
- Project description and distribution purpose.
- Why the artifact is outside commercial go-to-market.
- Confirmation of other commercial artifacts in the organization (if any).

Do not infer solely from Usage Center numbers that an organization qualifies for free usage. Classify published content per policy and check current Publisher Pro guidance. https://central.sonatype.org/publish/maven-central-publishing-limits/

## 11. Reducing publishing usage while keeping releases useful

When Usage Center warns that a threshold is close, identify which metric is rising before changing the build.

### Reducing file count

- Only publish artifacts and classifiers that consumers need.
- Check whether multiple archives with different formats but identical contents are being produced.
- Remove backups, test fixtures, internal reports, and generated files not meant for distribution.
- Check whether multi-module builds accidentally publish aggregators or internal artifacts that should not be public.
- Do not generate extra artifacts for every snapshot build or every commit if it is not a release meant for distribution.

POMs, signatures, checksums, sources JARs, and Javadoc JARs are standard files in a normal release. Focus on removing valueless extra files rather than dropping metadata and files consumers need.

### Reducing release size

- Remove large unnecessary resources from JARs.
- Avoid bundling images, fonts, media, or static binaries that are not part of library functionality.
- Keep sources/Javadoc focused on contents meant for distribution.
- Check whether the Javadoc archive contains redundant resources.
- Review native binaries and platform variants to ensure each file is genuinely needed.

### Reducing release count

- Publish release-ready versions rather than every intermediate build.
- Batch minor changes into a single release when aligned with versioning and release schedules.
- Avoid releasing a new version merely for minor documentation or metadata changes when unnecessary.
- Separate CI verification from publishing: build/test on every commit, publish on approved tags/releases.

Do not break APIs or drop artifacts consumers rely on just to cut usage without a compatibility plan. Any optimization must preserve the library's distribution contract. https://central.sonatype.org/publish/reducing-publishing-usage/

## 12. Consumption limits: handling HTTP 429 when downloading dependencies

Consumption rate limits are a separate mechanism from publishing limits. They apply to traffic observed by Maven Central at the network edge, typically aggregated by egress IP or network exit path. Traffic can originate from:

- Developer workstations.
- Multiple CI runners.
- Dependency scanners, SCA tools, or SBOM generators.
- Container builds and provisioning scripts.
- Bypassed repository managers.
- Multiple teams/tenants sharing NAT, VPN, or hosted CI egress.

Thus, a single build may generate reasonable traffic yet still receive 429 if total traffic through the organization's egress is too high.

### What does 429 mean?

HTTP 429 indicates consumption traffic has exceeded a threshold. Sonatype rolls out enforcement in phases, focusing first on high-traffic consumer groups. There is no fixed public requests-per-second number usable as a universal quota for every organization; follow current notices and 429 guidance.

Initial blocks are typically short to signal investigation is needed. If the same overconsumption pattern keeps recurring, blocks can last longer, up to 30 days in repeated/sustained cases. Aggressive retries usually worsen the situation.

### How to handle 429

1. Record the endpoint returning 429: repository download, Search, or Publisher Portal.
2. Identify the egress IP/IP range seen by Maven Central.
3. Check NAT gateways, corporate proxies, VPNs, hosted CI, and shared runners.
4. List builds, scanners, container jobs, and tools downloading directly from Central.
5. Check whether the repository manager cache is actually being used or some jobs are bypassing it.
6. Reduce duplicate load, enable caching, and limit concurrent resolving jobs.
7. Stop continuous retries; use bounded retries with backoff when re-testing is needed.

Do not change IPs, rotate proxies, spoof User-Agent, or attempt to evade enforcement mechanisms. If traffic is blocked, investigate and reduce the root cause. https://central.sonatype.org/faq/429-error/

## 13. Repository managers, shared egress, and the Maven Central index

### Using a repository manager to cache dependencies

A repository manager such as Sonatype Nexus Repository or JFrog Artifactory can proxy Maven Central and cache artifacts. Instead of every developer/runner downloading the same JAR from the Internet, the first download fetches from Central and subsequent ones are served from internal cache.

Verify:

- Whether Maven `settings.xml` has a mirror pointing to the repository manager.
- Whether Gradle repository blocks use the right proxy/mirror.
- Whether container builds inherit the repository manager configuration.
- Whether SCA/SBOM scanners use the proxy or download directly on their own.
- Whether ephemeral jobs reuse caches or proxies.

Installing a repository manager alone is not enough; bypassing traffic must be detected. Some scanners, plugins, or scripts may call `repo.maven.apache.org` directly.

### Shared egress

If multiple organizations/tenants share an egress IP, Maven Central may see combined traffic as a single large consumer. In that case, working with the provider or network team owning the NAT/CI/VPN is often more effective than tuning just one project.

### Maven Central index

The full Maven Central Lucene index can be around 400–600 MB compressed and is updated roughly every two weeks. Do not configure IDEs or tools to download the full index on every startup/build.

- Cache the index on the machine or repository manager.
- Use incremental chunks after the initial full download.
- Track the highest applied chunk number.
- Only re-download the full index when the local index is too old for incremental updates.

The index is not a real-time feed. Newly published artifacts may not appear in the index until the next rebuild. https://central.sonatype.org/faq/429-maven-index/

### Runtime/operational artifacts

Maven Central is designed primarily for cacheable build-time dependencies, not as a CDN for hundreds of machines to re-download server distributions or runtime tarballs on every deploy/startup.

For large runtime files:

- Use official project distribution channels such as GitHub Releases, a CDN, or object storage.
- If fetching from Maven Central is unavoidable, cache the file in the organization's artifact store/repository manager.
- Distribute internally from cache instead of having every node access Central.

## 14. Retries, backoff, and preserving state

Do not use the same retry policy for every error:

| Error | Appropriate behavior |
| --- | --- |
| 429 from Central download | Reduce load, check egress/cache; bounded retry with backoff, respect `Retry-After` if present in response |
| Transient 5xx | Bounded retry with exponential backoff and jitter; log request/time |
| 401/403 from token/permissions | Do not retry blindly; check credentials, namespace, and policy |
| 404 from GAV/path | Verify coordinates and publish state before retrying |
| Timeout after upload | Check Portal/deployment history before sending a new upload |
| Portal `PUBLISHING` | Keep deployment ID and poll status; do not re-upload |
| Archive over 1 GB or corrupted ZIP | Fix bundle before resending |

Example download retry strategy:

~~~text
attempt 1 -> wait 2s + jitter
attempt 2 -> wait 4s + jitter
attempt 3 -> wait 8s + jitter
then stop and escalate
~~~

These wait durations are internal examples only, not retry intervals mandated by Sonatype. Use bounds suited to the pipeline and never loop infinitely.

For uploads, save the deployment ID immediately upon receiving a response. If the request times out before knowing the outcome, check the Portal by deployment name, GAV, and timestamp before resending to avoid creating duplicate deployments. For FAILED deployments requiring support, keep the deployment so Sonatype can investigate.

## 15. Status page and incident notifications

Include status checks in the on-call runbook:

1. Open `https://status.maven.org/`.
2. Check CDN if consumers cannot download dependencies.
3. Check Portal if sign-in, upload, or publish fails.
4. Check Search if search results are not updating.
5. Check Past Incidents and impact timeframes.
6. Subscribe via email/Slack/Atom/RSS if the team needs automated alerts.

If the status page shows an incident:

- Record incident title, component, and timestamp.
- Link the incident to affected CI runs and deployment IDs.
- Pause aggressive retries.
- Retain logs and deployment state.
- Resume only after the incident is updated/resolved and a sample request is verified.

If the status page shows no incident, continue checking network paths, proxies, DNS, tokens, namespaces, quotas, and client configurations. https://central.sonatype.org/pages/support/

## 16. Preparing information before contacting support

A support request can be handled faster if the recipient has enough data to pinpoint the endpoint, timestamp, scope, and reproduction steps. Before sending, prepare:

| Category | Required details |
| --- | --- |
| Summary | One sentence describing the error, e.g., bundle upload timed out or download returned 429 |
| Impact | One project or many; CI halted or developers merely slowed; whether a release/security fix is blocked |
| Timing | Timestamp with timezone, start time, and frequency of occurrence |
| Service | Portal, Publisher API, CDN/download, Search, or Usage Center |
| Endpoint | URL/hostname and HTTP method; never send URLs containing tokens or query secrets |
| HTTP | Status code, response body/headers with sensitive data stripped |
| Publisher | Namespace, GAV/PURL, deployment name, and deployment ID |
| Bundle | Size, archive format, extraction test result, checksum |
| Environment | Maven/Gradle version, JDK, OS, CI provider, cloud/region |
| Network | Egress IP/IP range, NAT/proxy/VPN, and repository manager if present |
| Reproduction | Minimal steps, commands executed, and results |
| Attempted | Status page, retry/backoff, cache, proxy, mirror, or config changes checked |

### Additional details specific to HTTP 429

For 429 from Maven Central, the egress IP or IP range is the first piece of information Sonatype needs to look up. Central observes traffic at the network edge and cannot identify it solely from an organization, project, or account name.

Include:

- Egress IP/IP range of the NAT gateway, proxy, VPN, or hosted CI.
- Specific endpoint: `repo1.maven.org`, `repo.maven.apache.org`, `search.maven.org`, or `central.sonatype.com`.
- Whether traffic originates from Maven/Gradle builds, CI jobs, scanners, SCA tools, container builds, provisioning, or scripts.
- Whether a repository manager exists; which traffic routes through it and which bypasses it.
- Toolchain, CI platform, cloud provider, and orchestration environment.
- Investigation conducted, changes applied, and results.

If egress belongs to a shared platform and you cannot determine the IP, state that clearly, provide the provider/platform, and engage the team owning the shared egress to coordinate. Do not guess a public IP.

### Additional details specific to upload/publish

- Confirm archive is under 1 GB.
- Confirm archive extracts cleanly.
- Save deployment ID if the Portal created one.
- Save verbatim validation errors or sanitized response body.
- Record the last observed deployment state and timestamp.
- If requesting investigation of a FAILED deployment, keep the deployment; do not drop it before being instructed.

### When a release is published yet does not appear in Search

Check first:

1. Is the Portal state actually PUBLISHED?
2. Can POM/JAR files be downloaded directly from the repository CDN at the exact GAV?
3. Has the sync/indexing window elapsed?

Sonatype support documentation advises contacting Central Support if an artifact has been released yet results do not appear on Central after **4 hours**, or if there is an inconsistency. Do not rely solely on Search as proof of whether a binary has been published. https://central.sonatype.org/pages/support/

## 17. Appropriate support channels

### Central Support for publishers

For publisher registration, publishing errors, validation, Search results, or requests to add/remove publisher users for a namespace, Central documentation directs contacting:

`central-support@sonatype.com`

If the organization has a commercial Sonatype support account, use the contractual support channel; commercial tickets are routed separately. For 429s, read the rate-limit guidance and provide egress IPs before submitting a request.

### Artifact consumption issues

If download errors happen inside a corporate network:

- Work with the network/proxy/firewall team to verify outbound routing.
- If traffic goes through a repository manager, inspect remote proxy, cache, upstream URL, and request logs.
- If using shared CI/cloud egress, work with the provider or platform administration team.
- After checking those layers, contact Central Support with the collected technical data.

### Legacy issue tracking system

Do not follow old instructions asking to open tickets at `issues.sonatype.org`. Sonatype retired that system and replaced it with Central Support via email/Zendesk. Check current support documentation before following an old OSSRH guide. https://central.sonatype.org/faq/what-happened-to-issues-sonatype-org/

## 18. Support request template

The following template helps assemble information before sending. Pick one primary issue per request; unrelated issues should be submitted separately.

~~~text
Subject: [Maven Central] <short error description>

Issue summary:
<One sentence describing the error and endpoint>

Impact:
<Number of affected projects/teams/runners; which release is blocked>

First observed:
<YYYY-MM-DD HH:MM:SS + timezone>

Service / endpoint:
<Central CDN / Publisher Portal / Publisher API / Search>
<Hostname + path, without tokens or secrets>

HTTP status / error:
<Status code, response message with sensitive data removed>

Publisher details (if applicable):
Organization:
Namespace:
GAV/PURL:
Deployment name:
Deployment ID:
Deployment state:

Bundle details (if uploading):
Archive format:
Archive size:
SHA-256:
Archive extraction test:

Environment:
Build tool and version:
JDK:
Operating system:
CI/cloud provider and region:
Repository manager:
Proxy/NAT/VPN:
Egress IP or range:

Reproduction:
1. <Step 1>
2. <Step 2>
3. <Step 3>

Diagnostics:
<curl status/timing, DNS, traceroute, relevant sanitized logs>

What we checked:
<Status page, Usage Center, cache, proxy, retry, endpoint>

What changed:
<Adjustments tried and results>

Attachments:
<Screenshots, sanitized logs, usage CSV, or archive metadata>
~~~

This is an internal draft. Only send data necessary for the issue under investigation; do not attach the entire repository or build workspace unless requested.

## 19. Protecting credentials and operational data

Central Support does not need passwords, publishing tokens, or PGP private keys to investigate. Sonatype documentation explicitly states support will never ask for this information; if a user sends it, the credentials may be treated as compromised and tokens may be revoked.

Before sending logs or screenshots:

- Remove `Authorization` headers and Bearer token values.
- Mask usernames/passwords in Maven `settings.xml` and Gradle properties.
- Never send PGP private keys, passphrases, or files containing secrets.
- Mask environment variables, URLs with query tokens, cookies, and session identifiers.
- Review Maven `-X`/Gradle `--debug` logs because they can print configurations and authentication details.
- Retain timestamps, endpoints, status codes, deployment IDs, and necessary error excerpts.

If a token or password was exposed in a ticket/log/chat, treat that credential as compromised: revoke/rotate per organizational procedure, create a new token, and audit access logs. Do not wait for support to tell you to act.

## 20. Ordered incident handling runbook

When an incident involves Maven Central, the on-call operator can follow this sequence:

1. **Record:** timestamp, reporter, project, endpoint, operation, and impact.
2. **Classify:** download, Portal/API, Search, or Usage Center; record HTTP status.
3. **Check status:** inspect the corresponding component on the status page and incident history.
4. **Check deployment:** if upload created an ID, save the ID and query state; do not re-upload blindly.
5. **Check quota:** open Usage Center if publishing; identify metric, organization, and namespace.
6. **Check network/egress:** if download 429/403 or timeout, identify NAT/proxy/VPN, caching, and bypassing traffic.
7. **Mitigate impact:** stop unbounded retries, enable caching, or pause non-essential jobs; do not evade enforcement.
8. **Preserve evidence:** sanitized logs, responses, deployment IDs, archive checksums, egress IPs, and reproduction steps.
9. **Escalate:** use Central Support or commercial support through the proper channel.
10. **Recover:** after addressing the root cause, run a sample request/build and confirm deployment/consumer status.
11. **Close incident:** document root cause, scope, corrective actions, and runbook/monitoring updates.

Do not close an incident just because a single retry succeeded. Confirm the traffic pattern, cache, or configuration that caused the error has been fixed to prevent recurrence.

## 21. Self-check exercises

**Question 1.** The Maven Central status page reports operational, yet a CI runner cannot download dependencies. What should be checked next?

*Answer:* DNS, proxy, firewall, NAT/egress, TLS, repository manager, and endpoint from the exact failing runner.

**Question 2.** Which metrics make up publishing limits?

*Answer:* File count, release size, and release count per organization in the current month.

**Question 3.** Which source displays an organization's active publishing thresholds?

*Answer:* Usage Center in Central Publisher Portal; thresholds can change, so do not infer them from general percentile figures.

**Question 4.** Does exceeding publishing thresholds delete already-published artifacts?

*Answer:* No. Enforcement affects new releases for the exceeded metric/scope; already-published artifacts remain downloadable.

**Question 5.** Starting 01-10-2026, what requirement applies to artifacts of a commercial nature?

*Answer:* Maven Central Publisher Pro, independent of publishing volume; classify artifacts by commercial purpose and check current policy.

**Question 6.** Is HTTP 429 when downloading dependencies the same as a publishing limit?

*Answer:* No. 429 is a consumption rate limit based on traffic Central sees at the network edge; publishing limits apply to file count, release size, and release count.

**Question 7.** When hit with 429, should you rotate IPs or retry continuously?

*Answer:* No. Find the traffic source, egress path, and cache bypasses, and reduce traffic; aggressive retries or block evasion can make the situation worse.

**Question 8.** What is the size limit for an upload archive?

*Answer:* Up to 1 GB per upload archive under current Portal documentation.

**Question 9.** If a release is FAILED and Sonatype support is needed, should you drop the deployment first?

*Answer:* No. Keep the deployment and related files to aid investigation; only drop when evidence is no longer needed or per appropriate guidance.

**Question 10.** Which details are especially important when submitting a 429 support request?

*Answer:* Egress IP/IP range, endpoint, traffic-generating sources, repository manager/cache, toolchain/CI/cloud, and investigation already performed.

## 22. Official references

- Maven Central Status: https://status.maven.org/
- Sonatype — Advanced Guide for Checking Central Repository Status: https://central.sonatype.org/central-status/
- Sonatype — Maven Central Publishing Limits: https://central.sonatype.org/publish/maven-central-publishing-limits/
- Sonatype — Usage Center: https://central.sonatype.org/publish/publish-portal-usage-center/
- Sonatype — Reducing Publishing Usage: https://central.sonatype.org/publish/reducing-publishing-usage/
- Sonatype — Uploading a Deployment Bundle: https://central.sonatype.org/publish/publish-portal-upload/
- Sonatype — 429 Too Many Requests and Maven Central Consumption Limits: https://central.sonatype.org/faq/429-error/
- Sonatype — 429 Contact Support: https://central.sonatype.org/faq/429-contact-support/
- Sonatype — 429 Maven Central Index Download Limits: https://central.sonatype.org/faq/429-maven-index/
- Sonatype — 403 Forbidden error downloading from Central: https://central.sonatype.org/faq/403-error-central/
- Sonatype — Where to Find Help: https://central.sonatype.org/pages/support/
- Sonatype — What Happened to issues.sonatype.org?: https://central.sonatype.org/faq/what-happened-to-issues-sonatype-org/

**Key takeaway:** Identify the right endpoint and HTTP status before acting. Monitor publishing usage in Usage Center; distinguish publishing limits, consumption rate limits, and the 1 GB archive limit. When support is needed, provide sanitized deployment IDs, egress IPs, timestamps, responses, and reproduction steps; never send passwords, publishing tokens, or PGP private keys.
