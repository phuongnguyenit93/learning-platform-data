# Tracking Security Advisories and Updating on Supported Branches

An Apache Tomcat server configured securely today may not remain secure a few months from now. New vulnerabilities can be discovered in the HTTP Connector, request processing, sessions, JSP, WebSockets, `DefaultServlet`, management apps, or deployment components. Meanwhile, the Tomcat version an organization operates may reach **End of Life (EOL)**: the installation keeps running normally yet no longer receives new security patches on that branch.

Server hardening is therefore not merely disabling default accounts or closing management ports. You need a repeatable process to **receive advisories → assess real impact → select a fix on a supported branch → test → deploy in a controlled manner → verify the patch is running → continue monitoring**. With Tomcat serving as the servlet container for Java web applications, upgrade decisions must also account for Servlet/Jakarta APIs, JDK, libraries, `server.xml` configurations, WARs, and load balancers.

The goal of this lesson is to build an operational production workflow rather than relying on an engineer remembering to check release pages every few months. No static list of supported versions or CVEs remains accurate forever; always verify branch support status and patches against official sources **at the time of handling**.

## 1. Three questions to answer before patching

Upon hearing "Tomcat has a CVE," do not immediately download a new JAR or restart the entire cluster. First distinguish:

1. **Which version is the system running, from what source, and on which nodes?** For example, upstream Apache Tomcat, a Linux vendor package, or an organization-built container image. The same `9.0.x` string does not prove two artifacts contain identical patches.
2. **Does the CVE affect how the system uses Tomcat?** An advisory may apply only to a specific branch, version range, module, config option, access privilege, or exploitation condition. Read *affected versions*, *fixed versions*, and prerequisites rather than looking only at CVSS.
3. **Does the active branch still receive patches?** If so, choose the patched release that fixes the issue within that compatible branch. If the branch is EOL, plan migration to a supported branch; never treat "the final release of an old branch" as a long-term security solution.

Decision diagram:

```mermaid
flowchart TD
    A[Advisory or CVE detected] --> B[Cross-check Tomcat / JDK / artifact inventory]
    B --> C{Version and usage conditions affected?}
    C -->|No, with evidence| D[Record NOT AFFECTED and evidence]
    C -->|Yes or unclear| E{Current branch still supported?}
    E -->|Yes| F[Select fixed patch release on branch]
    E -->|No| G[Plan migration to a supported branch]
    F --> H[Test staging, security, and compatibility]
    G --> H
    H --> I{Release gates pass?}
    I -->|No| J[Hold/quarantine candidate, apply temporary mitigation]
    I -->|Yes| K[Rolling / canary rollout with rollback]
    K --> L[Verify every node, update inventory, keep monitoring]
```

If signs indicate active exploitation in the wild, switch to incident response: restrict attack paths, isolate vulnerable components, heighten monitoring, and expedite patching. Never let demands for exhaustive testing become an excuse to leave a critical, actively exploited Internet-facing vulnerability unpatched.

## 2. Security tracking sources and order of priority

### 2.1. The primary source must be the Apache Tomcat project

Sources to maintain in runbooks:

| Source | Purpose | How to use |
|---|---|---|
| [Apache Tomcat Security](https://tomcat.apache.org/security.html) | Official advisories and per-branch security links | Read affected/fixed ranges, exploitation conditions, and mitigations |
| [Apache Tomcat Which Version](https://tomcat.apache.org/whichversion.html) | Branch, Servlet/Jakarta API, and Java requirement mapping | Use when selecting target branches or planning major upgrades |
| [Apache Tomcat Downloads](https://tomcat.apache.org/download-11.cgi) and exact branch download page | Obtain official project releases/artifacts | Choose the **truly matching** branch link; verify signatures and checksums |
| Apache Tomcat announce/security mailing lists | Receive release and security announcements | Subscribe monitored mailboxes/on-call groups with assigned owners |
| Changelog/release notes for exact branch | Fixes, behavior changes, and compatibility notes | Review every release between running and target versions |

The download link in the table is only an example for branch 11, not a recommendation to upgrade every system to 11. Branch pages and support status must be checked directly during every planning cycle. Official advisory pages are the authoritative source for project-disclosed impact ranges.

### 2.2. Supplementary sources

- **NVD and CVE records:** useful for linking identifiers, descriptions, and technical references; updates may lag behind vendor announcements.
- **CISA Known Exploited Vulnerabilities (KEV)** or trusted threat-intelligence feeds: assesses active exploitation and urgency. Do not assume every high-CVSS CVE is actively exploited.
- **OS/distribution vendor advisories:** critical if Tomcat comes from vendor packages with backported patches. Version strings may not increment like upstream, so cross-check vendor advisories and package build IDs.
- **SCA/SBOM and container image scanners:** help flag artifacts with alerted components, though findings require verification; scanners may misread backports or custom packaging.
- **Internal SOC/SIEM, WAF, IDS, access logs, and app metrics:** surface exploitation attempts, abnormal requests, and mitigation effectiveness.

Practical rule: a third-party scanner finding is a signal to **begin investigation**, never a replacement for reading the upstream advisory and verifying the runtime artifact. When certainty is lacking, mark status as *under investigation* rather than asserting unaffectedness.

### 2.3. Owner-assigned tracking, not just email subscriptions

Minimal operational workflow:

1. Ingest release/advisory notifications into a monitored channel.
2. Triage by component/branch; automatically match against the organization's Tomcat inventory.
3. Open a ticket with an owner, priority, SLA deadline, and links to official sources.
4. Responsible team verifies affected/fixed versions, exposure, and mitigations.
5. When updating code/runtime, link the ticket to deployment IDs, artifact checksums, and test results.
6. Close the ticket only after **every relevant instance** is updated or documented with clear non-affected evidence.

A dashboard showing "zero alerts" might simply mean a feed stopped syncing. Monitor **last sync timestamps for both feeds and inventories**. When input data goes stale, alert on broken observability rather than showing a green safe state.

## 3. Maintaining an accurate running-version inventory

Inventory is a prerequisite for patch management. Each record should include:

| Field | Illustrative example | Why needed |
|---|---|---|
| Service / environment | `orders-prod` | Identifies owner, criticality, and SLO |
| Host / instance / pod | `tomcat-03` | Prevents missed nodes during rolling updates |
| Tomcat product/version | `Apache Tomcat 10.1.x` | Matches affected/fixed branch (use exact version, never `x`, in real inventories) |
| Artifact source | Official binary / OS vendor / container image | Clarifies who backports and ships updates |
| SHA-512 or image digest | Digest of actual artifact | Ensures nodes run the approved build |
| Java runtime | Vendor, major version, patch version | Checks compatibility and separate JDK CVEs |
| `CATALINA_HOME`, `CATALINA_BASE` | Exact process paths | Separates engine binaries from per-instance config/data |
| Connector exposure | Internal HTTP 8080, HTTPS 8443, AJP if present | Evaluates CVE conditions and attack paths |
| Applications/WARs | `orders.war`, build ID | Ties runtime to Servlet/Jakarta/framework versions |
| LB/Ingress/Proxy | Listener name and backend pool | Identifies TLS/HTTP parsing/routing layers |
| Owner, change window, rollback | On-call team / runbook | Establishes decision authority and recovery plan |

### 3.1. Confirming Tomcat version from the instance itself

On Windows or Linux, Tomcat's `version` script prints version, build, and JVM info:

```bash
# Run in the environment of the target Tomcat installation/instance.
"$CATALINA_HOME/bin/version.sh"

# If Tomcat is installed on Windows, use the matching script:
# %CATALINA_HOME%\bin\version.bat
```

Script output verifies only **the installation invoked**. It does not prove a running Windows Service, systemd unit, or container uses that same binary. Cross-check process arguments, service definitions, image digests, or deployment metadata of the live process.

For example on Linux, once an authorized PID is identified:

```bash
# Replace with real PID; jcmd may require the Tomcat user's privileges.
jcmd 24680 VM.version
jcmd 24680 VM.command_line
```

`jcmd VM.version` reports **JVM** information, not the Tomcat version directly. Use it to verify the Java runtime and command line, then confirm the Tomcat build loaded by that process. Avoid pasting full environment/system property dumps into tickets, as they may contain credentials.

For containers, record the deployed image digest and build provenance. Tags like `stable` or `latest` can point to different contents later; a tag **is never sufficient** proof of patching.

### 3.2. Checking when `CATALINA_HOME` differs from `CATALINA_BASE`

Tomcat allows one binary installation at `CATALINA_HOME` to serve multiple base instances holding configurations and apps. Upgrading binaries in `CATALINA_HOME` can affect several instances at once; conversely, editing `server.xml` in one `CATALINA_BASE` does not update other instances.

Never guess topology from folder names. Verify the exact binaries, JVM process, `conf`, `lib`, `webapps`, `logs`, and external resource sets for each instance—especially when apps place JARs in `$CATALINA_BASE/lib` or use layered Docker images.

## 4. Release branches, patch versions, and EOL

Tomcat maintains multiple **release branches**. A branch normally keeps the same Servlet/Jakarta API level and baseline feature set, receiving bugfix and security patches at its own cadence. Examples illustrating generational differences:

| Reference line | Core API | What to verify when choosing |
|---|---|---|
| Tomcat 9.0.x | Servlet 4.0, `javax.servlet.*` namespace | Support status at deployment time, Java runtime, and `javax` dependencies |
| Tomcat 10.1.x | Jakarta Servlet 6.0, `jakarta.servlet.*` namespace | Minimum Java runtime, Java EE → Jakarta migration, and JSP/EL/WebSocket libs |
| Tomcat 11.0.x | Jakarta Servlet 6.1, `jakarta.servlet.*` namespace | Newer Java requirement, Servlet API differences, and framework compatibility |

These rows are **branch-identification examples**, not assertions of which branches remain supported on the day you read this. **Support/EOL status must be checked against Apache Tomcat's official table** and vendor support policies if using OS packages. End-of-life branches must not be kept running simply because applications still work.

### 4.1. In-branch patch release vs. major branch upgrade

Two non-equivalent changes:

- **Updating to a patch release within the same branch:** usually preferred for CVEs when a project fix is available; still review changelogs and test for regressions rather than assuming zero behavioral changes.
- **Migrating to a major/minor branch with API changes:** may require switching `javax.*` to `jakarta.*`, updating Servlet/JSP dependencies, upgrading JDK, and adjusting Filters, listeners, security, and configs. This is a distinct migration project, not a drop-in `catalina.jar` swap.

When an advisory lists fixes across **multiple branches**, pick the fix for your active branch if it **remains supported**. If your branch has no fixed release because it is EOL, schedule migration or adopt a vendor-supported backport with explicit evidence and commitments.

### 4.2. `10.1.x` is not enough to close a ticket

In security tickets, record exact version, build ID, artifact hash, and package source. `10.1.x` suffices only to discuss a version family; confirming a CVE is remediated requires verifying the **exact release** meeting the advisory's fixed version.

## 5. Reading advisories accurately

Suppose a **hypothetical** advisory states:

```text
Example only (NOT a real CVE):
Affected: branch X, versions X.a through X.b
Fixed in: branch X release X.c
Conditions: feature F enabled + access to endpoint E
Impact: security consequence described by upstream
```

Never replace placeholders with numbers recalled from memory. Fill in real data from the official advisory when assessing a real vulnerability. Build a per-application assessment table:

| Question | Evidence to collect |
|---|---|
| Which component is flawed? | Software name, module, and code path named in advisory |
| Which versions are affected? | Affected/fixed range on **the exact branch**, plus vendor backports if any |
| Is the related feature enabled? | Connector/Valve/Servlet config, network routes, feature flags |
| What privileges does an actor need? | Anonymous/authenticated, network reachability, roles, special config |
| Do exploitation conditions hold here? | Topology, app workflow, payload class, proxy normalization |
| How severe is it for this system? | CIA impact, Internet exposure, sensitive data, exploit status, business criticality |
| What fixed release exists? | Advisory URL and verified artifact version/hash |
| Is a temporary mitigation available? | Verified environment measure, scope, and protection limits |

**Never mark `not affected` solely because "logs show no errors."** A CVE may still be exploitable without yet being attacked, or logging may miss it. Conversely, a scanner matching upstream package names does not prove vulnerability if a vendor backported the fix into an older version string. When marking non-affected, document configuration, version/build, and concrete rationale.

### 5.1. Distinguishing CVSS from real-world remediation priority

CVSS describes technical characteristics of a vulnerability; remediation urgency also depends on **exposure and exploitability in your environment**. A flaw requiring an unused feature differs in urgency from one in a public Internet-facing HTTP endpoint.

Still track vulnerabilities lacking public exploits, as threat status evolves. For vulnerabilities actively exploited in the wild or enabling takeover, trigger incident response rather than waiting for regular patch cycles.

### 5.2. Distinguishing configuration mitigations from patches

Advisories sometimes describe disabling a feature or changing configuration to curb exploitation. That is a **mitigation**, not necessarily a root fix. Closing an unused Connector or blocking an admin endpoint cuts exposure, yet vulnerable code remains in the binary for other paths.

For every mitigation, record: approver, scope, conditions for effectiveness, verification method, deadline to replace with a patch, and business impact risk. Never assume a WAF rule blocks all payload variants, especially when proxy and Tomcat decode/normalize URLs differently.

## 6. Attack surfaces to cross-check against CVEs

Tomcat runs varied components with differing configs across environments. When reviewing advisories, inspect relevant surfaces:

| Surface | Example conditions to check | Operational impact |
|---|---|---|
| HTTP/HTTPS Connector | HTTP parsing, HTTP/2, TLS, request limits, proxy headers | Internet-facing ingress, DoS, or request ambiguity |
| AJP Connector | Whether enabled, network reachability, secret/auth config | Never leave AJP open to the Internet |
| `DefaultServlet` | `readonly`, listings, static resource mappings, partial PUT if enabled | Static resource requests and file uploads |
| JSP/Jasper | JSP compilation, TLD/resource parsing | Untrusted WARs/JSPs or related configs |
| Session & authentication | Session IDs, FORM, SSO Valve, Realms, cookies | Unauthorized access, session confusion, auth bypass |
| Manager/Host Manager | Whether installed, roles, and IP/network restrictions | Risk of remote WAR deployment or Host manipulation |
| WebSocket | Upgrade, framing, request handling, and resource limits | Long-lived connections or unpredictable payloads |
| Deployment & classloading | WAR upload, symlinks/resource sets, classpath/JARs | Processing deployment content, filesystem boundaries |
| Logging/monitoring | Request logs, JMX/RMI, admin interfaces | Exposure of configs, credentials, debug data |

Do not enable AJP, Manager, or Host Manager merely for "operational convenience" when unneeded. Where used, enforce layered network and permission restrictions. Advisories mentioning specific config conditions must be checked against **the live running configuration**, not just `conf/server.xml` in a source repo.

## 7. Updating with the right artifact: verifying source and integrity

Downloading binaries from unverified sources can be more dangerous than the vulnerability being patched. Runbooks must prefer artifacts published by the Apache Tomcat project or a trusted OS/container vendor, paired with source and integrity verification.

### 7.1. Never trust a download link blindly

When downloading Apache Tomcat distributions:

1. Select the exact **branch** and **release** identified from the advisory.
2. Fetch artifacts and signature/checksum files from appropriate official channels.
3. Verify SHA-512 (when provided by the project) to catch corruption or tampering.
4. Verify PGP signatures where available, using public keys/fingerprints verified through an independent trusted channel; downloading `KEYS` from the same mirror as the artifact does not establish trust on its own.
5. Record the artifact hash in the release record/SBOM and ensure the exact same hash is deployed across all target nodes.

Example checking downloaded files on Linux and Windows:

```bash
# Compare this digest against the independently obtained official SHA-512.
sha512sum apache-tomcat-VERSION.tar.gz
```

```powershell
# PowerShell: print SHA-512 to compare against the verified checksum.
Get-FileHash -LiteralPath .\apache-tomcat-VERSION.zip -Algorithm SHA512
```

If checksums do not match, **do not install the artifact**. If signatures/sources or vendor builds cannot be verified, document a blocker; never skip verification due to deployment deadlines.

### 7.2. Upstream binaries vs. OS vendor packages

Some distros/vendors apply security fixes by **backporting** patches into their own package versions. Scanners may report a low upstream version string even though the vendor package is patched; conversely, a custom-built image may carry an unpatched old Tomcat even after OS host updates.

With distro packages, verify using **vendor advisories, package release/build IDs, and repository state**; with upstream Tomcat, verify ASF release numbers and signatures. Never mix binaries from two update channels without a validated process.

### 7.3. Avoid "patching by copying a single JAR"

Tomcat bundles JARs, scripts, native integrations, and configs that evolve together across releases. Copying only `catalina.jar` or a single scanner-flagged JAR into an older install risks an untested **mixed runtime**. Standard upgrades should replace the entire distribution/package/image alongside separately managed and tested instance configs.

Exceptions require official instructions or explicit vendor backing, plus compatibility tests and rollback plans; never improvise ad-hoc hotfixes in production.

## 8. Planning upgrades across supported branches

If you are on a supported branch and an in-branch patch exists, upgrades usually require fewer application changes. When changing branches, verify every layer:

### 8.1. Compatibility matrix

| Layer | Questions when switching branches |
|---|---|
| Java runtime | Does the JDK major/minor meet target Tomcat requirements and Java security patch policies? |
| Servlet API | Does the WAR use `javax.servlet` or `jakarta.servlet`? Are frameworks/Filters/Listeners/JSPs compatible? |
| JSP, EL, WebSocket | Do compile/runtime dependencies and TLDs/taglibs match the new specification? |
| Connector & TLS | Are `server.xml`, ciphers, HTTP/2, AJP, and proxy attributes still valid? |
| Auth & Realms | Do FORM/SSO/JNDI Realms, role mappings, and user stores behave identically? |
| Sessions | Are session serialization/replication, affinity, and failover safe across the two versions? |
| JDBC/JNDI | Are drivers in the right Common/webapp classloader and compatible with the JDK version? |
| Logging/JMX | Did JULI configs, log patterns, JMX names, or monitoring exporters change? |
| Native/OS | Are APR/OpenSSL integrations (if any), OS libs, architectures, and service scripts still suitable? |
| WAR & libraries | Have frameworks, Jakarta dependencies, native libs, and security filters been upgraded too? |

Particularly when moving from Tomcat 9 to Tomcat 10+, migrating namespaces from `javax.servlet.*` to `jakarta.servlet.*` can require updating source code and libraries. Never solve this by bundling both Servlet API JARs in a WAR; the container supplies its own API and frameworks must target the matching namespace.

### 8.2. Reading migration guides and changelogs

Before every upgrade, read the migration guide for your **source → target version pair** plus intervening changelogs. Note default changes in Connectors, request parsing, cookies, TLS, logging, security constraints, and config parameters. Security behavior changes occasionally reject legacy non-standard URLs or clients; fix the client or valid config rather than disabling controls blindly.

### 8.3. Shared Tomcat instances hosting multiple applications

One `CATALINA_HOME` or JVM may host multiple WARs. Upgrading to fix a CVE affecting one app impacts **all WARs** on the instance. When picking target branches, test every application in the container or split them onto separate instances so they do not block each other's security updates.

## 9. Preparing staging environments and rollback

Track versioned components separately:

```text
release-record/
  tomcat-distribution: version + verified digest
  java-runtime: vendor + version + image digest
  server-config: immutable config revision
  application-wars: build IDs + checksums
  external-libraries: manifest / SBOM
  database-migrations: applied versions
  proxy-lb-configuration: revision
  feature-flags: recorded state
```

On hosts separating `CATALINA_HOME`/`CATALINA_BASE`, never overwrite live binaries in place without a rollback path. Deploy the new Tomcat distribution into a versioned directory/image paired with controlled `CATALINA_BASE` configs; however, **never blindly overwrite custom configs with stock `conf` from the new branch** nor reuse old configs ignoring schema changes. Diff, migrate, and review before activating.

Staging should mirror:

- Production-matching JDK branch, Connectors, TLS termination, and network topology.
- Candidate WAR and external library versions.
- Appropriate test data/fixtures without unnecessary production credentials.
- Normal requests, edge cases, auth/authz, uploads, JSPs, sessions, and WebSockets if used.
- Rollback tests from the new binary to the old binary **while DB schema and session state remain compatible**.
- Resource consumption, startup duration, readiness, access logs, errors, and JVM GC/threads.

During critical incidents, staging does not need to replay all production traffic before deploying a mitigation; nevertheless, execute minimum checks per risk level to prevent a total outage.

## 10. Rolling updates and release gates

With multiple Tomcat nodes behind a load balancer, avoid upgrading all nodes simultaneously. Typical workflow:

```mermaid
flowchart TD
    A[Confirmed advisory and verified fixed artifact] --> B[Build staging image / distribution]
    B --> C[Security + compatibility tests]
    C --> D{Gates pass?}
    D -->|No| E[Keep stable build, fix candidate or mitigation]
    D -->|Yes| F[Drain one backend from LB]
    F --> G[Deploy new runtime + config + WAR revision]
    G --> H[Startup / readiness / smoke tests]
    H --> I{Node healthy and running fixed version?}
    I -->|No| J[Roll back node or keep quarantined]
    I -->|Yes| K[Add node to pool / canary traffic]
    K --> L[Monitor error rate, latency, and security signals]
    L --> M{Release gates pass?}
    M -->|No| J
    M -->|Yes| N[Proceed to remaining nodes; verify entire cluster]
```

A sound release gate usually checks:

1. **Runtime correctness:** process runs the exact approved Tomcat build and JDK; no mixed-version binaries.
2. **Availability:** readiness, health checks, and critical smoke tests pass; no restart loops.
3. **Security:** CVE-related configs do not regress to unsafe states; fixed version/patch evidence is verified.
4. **Performance:** p95/p99, 5xx, timeouts, busy threads, and DB pools stay within baseline thresholds.
5. **Routing:** the updated node serves expected traffic share; older nodes drain cleanly.
6. **Observability:** logs, JMX, traces, and security alerts continue reporting post-upgrade.

### 10.1. Draining means more than stopping TCP accepts

Applications may have HTTP keep-alive, HTTP/2 streams, async Servlets, SSE, WebSockets, and in-memory sessions. Load balancers should stop sending new requests and wait for in-flight requests to finish within an approved drain window. Where force-stops are unavoidable, ensure reconnect, retry, and idempotency protections for side-effecting operations.

### 10.2. Distinguishing code rollback from data rollback

Old Tomcat binaries can be redeployed if safe and compatible with live data; however, destructive DB schema migrations, changed session formats, or messages produced by the new version may be incompatible. For branch migrations, use expand-and-contract or backward-compatible data changes so rollback windows remain viable.

**Never roll back to a Tomcat release known to have an actively exploited Internet vulnerability as a long-term strategy.** If a patch causes regressions, prefer isolation, verified mitigations, vendor-supported hotfixes, or shifting traffic to a safe environment; any temporary rollback must carry explicit risk sign-off and a remediation deadline.

## 11. Post-deployment verification: right patch and full scope

CI/CD may report success while missing a node or running the wrong binary. Close the ticket only after verifying in reality:

| Must prove | Verification method |
|---|---|
| Released artifact is the approved build | Compare version/build ID/hash of image or distribution |
| **Running process** uses new runtime | Check process, service definition, container digest, and live Tomcat version |
| Every backend was upgraded | Inventory per node/zone, not just shared LB hostname |
| Connectors and security work | HTTP/HTTPS, TLS/SNI, AJP (if used), headers, auth/authz |
| Application remains functional | Smoke tests, login/session/logout, JSPs, static assets, uploads/long requests |
| No major regressions | Error rates, latency, memory/GC, threads, DB pools, access logs |
| CVE is remediated | Advisory fixed release or verified vendor backport; active mitigation if used |
| Monitoring remains active | Security alerts, CVE feeds, logs, SIEM/SCA, and assigned owners |

In container orchestrators, `Ready` replica counts do not prove every pod's running image digest matches the approved release. Inspect running image IDs/digests or deployment metadata. If any node was offline during rollout, flag it in inventory so it never rejoins the pool unpatched.

### 11.1. Cross-checking against security findings

If scanners still flag the CVE post-upgrade:

- Check whether the scanner scanned the **running image/artifact** or a stale cache.
- Check whether the CVE belongs to Tomcat runtime, JDK, WAR dependencies, or OS packages.
- Cross-check fixed versions and vendor backports; never whitelist CVEs without evidence.
- Check if old Tomcat JARs remain copied into the classpath or package layers.
- If the finding is valid, open a follow-up ticket rather than marking remediation complete.

## 12. Emergency handling when a CVE shows signs of exploitation

When an advisory describes remote exploitation and your environment matches the exposure conditions, consider invoking incident response rather than waiting for routine change windows.

1. **Confirm and preserve evidence:** record the advisory, detection timestamp, inventory, LB/proxy access logs, JMX/host telemetry, and anomalous signals; avoid wiping logs via unnecessary restarts.
2. **Scope impact:** list Internet-facing endpoints, relevant Connectors/features, accounts/roles, and sensitive data.
3. **Mitigate while awaiting the patch:** disable the exploited path if confirmed safe by the advisory, block unneeded network access, shrink exposure, and heighten monitoring; assess business impact.
4. **Check for compromise:** do not ask only "did we patch?"; hunt for anomalous access or unauthorized changes if indicators suggest prior exploitation.
5. **Replace artifacts from trusted sources:** if host/process compromise is possible, in-place upgrades may be insufficient; rebuild from clean images and rotate relevant credentials.
6. **Verify thoroughly:** security smoke tests, fixed versions, routing, logs, SIEM, credentials, and monitoring policies.
7. **Post-mortem:** document exposure window, root causes of update lag, preventive actions, and action owners.

**Never share PoCs or sensitive exploit details for unpatched flaws** inside broad-access tickets. Use controlled disclosure and incident response channels. When customer or regulatory notifications are required, follow applicable contractual and legal rules.

## 13. Automation and recurring update policy

A practical cadence might follow:

| Cadence | Activity | Required output |
|---|---|---|
| Continuous or daily | Ingest upstream/vendor security advisories and exploit alerts | Tickets for relevant alerts; catch feed failures |
| Weekly | Reconcile CVEs against runtime, dependency, and image inventories | List of affected systems, owners, and ETAs |
| Every release/maintenance cycle | Check patch releases on active branches; review changelogs | Signed/verified release candidates and test plans |
| Monthly or per policy | Check version/config drift; roll out approved patches | No forgotten nodes/instances running stale versions |
| Quarterly or per cycle | Review support/EOL status, branch migrations, and rollback drills | Pre-EOL migration plans and tested runbooks |

This is a **suggested cadence**, not a fixed SLA. Actively exploited flaws require urgency matching their risk. Track KPIs such as time from advisory publication to triage, time to deploy fixed artifacts, and percentage of fleet on unsupported branches.

### 13.1. Never auto-deploy production solely because a release appeared

Automation can ingest alerts, open tickets, verify signatures/checksums, build images, and run tests. However, auto-upgrading Tomcat in production without release gates, monitoring, canaries, or rollback can cause outages. Organizations with mature progressive delivery and safeguards can automate further; decisions must always align with risk policy.

### 13.2. Never let legacy become the default state

When a branch approaches EOL, open a migration roadmap ahead of deadline: inventory apps tied to `javax`/`jakarta`, plan framework/JDK upgrades, test classloading/JNDI, session replication, and config updates. Waiting until an urgent CVE strikes forces a painful choice between system outages and running unpatched software.

## 14. Illustrative scenario: a three-node Tomcat cluster

Suppose `orders-prod` runs three Tomcat backends `node-a`, `node-b`, and `node-c` behind a reverse proxy. An official advisory shows the deployed branch/version lies in the affected range with a fixed patch release on the same supported branch. No specific CVE ID or version number is needed to follow the workflow:

1. Inventory confirms **all three nodes** run the affected Tomcat version; `node-b` has custom Connector configs requiring review.
2. Reading the advisory confirms exploitation conditions match current network exposure; priority is set accordingly.
3. Download the fixed release on the matching branch, verify signature/checksum, and record the image digest/binary hash.
4. Build the new image with known-good WARs/configs; test Servlet routes, TLS, authentication, HTTP/2 if enabled, and data sources.
5. Drain `node-a`, deploy the new runtime, verify process version, readiness, smoke tests, and error rates.
6. Return `node-a` to the pool at low canary traffic; watch request metrics, latency, and logs.
7. Once release gates pass, repeat for `node-b` then `node-c`, confirming custom configs remain intact.
8. Post-rollout, query live versions/digests across **every node** and attach fixed-release evidence to the ticket.
9. Track any exceptions—e.g., an offline node must not rejoin the load balancer until patched.

If the active branch is already EOL with no official fixed release, the plan must migrate to a supported branch or adopt backed vendor support/backports. Never close a ticket by writing "updated to the latest EOL release" when the flaw remains unpatched.

## 15. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Reading only CVE aggregators, skipping upstream advisory | Misreading affected/fixed ranges or prerequisites | Read the upstream/vendor advisory authoritative for your artifact |
| Using `latest` tag as proof | Cannot verify whether running binary has the fix | Pin versions/digests and verify live runtimes |
| Patching one node and assuming cluster safety | Unpatched nodes still serve traffic or reappear on restart | Enforce per-node/per-zone inventories and release gates |
| Upgrading Tomcat while ignoring JDK and WAR dependencies | Unpatched CVEs remain outside Tomcat or break compatibility | Maintain SBOMs and lifecycles across the full stack |
| Copying single JARs into old installs | Mixed-version classpaths, hard-to-reproduce bugs | Upgrade via complete distributions/packages/images |
| Keeping EOL branches because apps still run | No fixed releases for new CVEs | Build pre-EOL migration plans |
| Rolling back indefinitely to an exploited version | Restores uptime while remaining exposed | Isolate/mitigate, deploy compatible fixes, or use vendor-supported patches |
| Disabling security controls to pass regression tests | Reopens attack paths | Fix app or compatible config within approved policy |
| Prioritizing solely by CVSS, ignoring exposure | Misaligned remediation priorities | Combine threat model, KEV, and business impact |
| Auto-whitelisting scanner alerts | Misses real vulnerabilities | Require evidence from official/vendor advisories and build IDs |
| Failing to record regression/rollback results | Hard to prove remediation or recover cleanly | Store release records, artifact hashes, tests, and monitoring |

## 16. Operator checklist

### Before deciding to update

- [ ] Received upstream/vendor alert and identified the CVE/advisory to assess.
- [ ] Confirmed Tomcat version and artifact **actually running** on every instance.
- [ ] Checked affected/fixed versions on **the exact branch**, including vendor backports.
- [ ] Reviewed exploitation conditions, exposure surface, priority, and evidence.
- [ ] Confirmed branch remains supported; if EOL, established a migration or supported alternative plan.
- [ ] Assigned owner, SLA deadline, and temporary mitigation where needed.

### Before and during rollout

- [ ] Artifact downloaded from trusted source with signatures/checksums verified.
- [ ] Read migration guides/changelogs and checked Servlet/Jakarta/JDK compatibility.
- [ ] Tested configs, WARs, JNDI, Connectors, Realms, TLS, and logging in staging.
- [ ] Recorded deployment versions/digests and tested a compatible rollback plan.
- [ ] Avoided simultaneous cluster-wide deploys where availability is required.
- [ ] Verified new nodes pass readiness, smoke tests, security checks, and latency/error gates.
- [ ] Monitored long requests, WebSockets, sessions, and dependency pools while draining.

### After rollout

- [ ] All nodes/images actually run the fixed version or verified vendor patch.
- [ ] No offline instances risk rejoining the pool with old binaries.
- [ ] Error rates, latency, auth, sessions, HTTP/HTTPS, and business metrics meet baselines.
- [ ] Scanners/SIEM reconciled; false positives backed by evidence, true positives remain tracked.
- [ ] Recorded build IDs, checksums, changelogs, test results, approvers, and timestamps.
- [ ] Advisory tracking and EOL review schedules remain active.

## Conclusion

Hardening Apache Tomcat is an ongoing process, not a one-time edit to `server.xml`. When a security advisory arrives, determine **the actual runtime version and support branch**, read the authoritative advisory, evaluate exploitation conditions, and choose a fixed release or supported migration path. Safe updates require integrity-verified artifacts, Tomcat–JDK–WAR compatibility testing, canary/rolling rollouts, and per-node verification that the patch is live. Above all, organizations must maintain feeds, inventories, owners, alerting, and pre-EOL migration plans before emergencies strike. **Close alerts only with verified remediation evidence, never merely because a CI pipeline reported deploy success.**
