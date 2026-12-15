# Long-Term Support Roadmaps and Security Updates by JDK Vendor

> **Verification date: 2026-11-27.** Support milestones and patch schedules may be updated by vendors; before deciding to purchase support or deploy to production, always cross-check the roadmap, release notes, license terms, and support package applicable to the exact JDK build in use.

## 1. What does Java 25 LTS mean for a running application?

**JAVA_VERSION_JAVA25** focuses on Java 25 capabilities that remain useful in modern Java development—from compact source files, module imports, flexible constructor bodies, `ScopedValue`, and the key derivation API to AOT cache, JFR observability, and JDK upgrade evaluation. However, before adopting those capabilities in systems expected to run for years, development teams must choose a **JDK distribution/vendor** with an appropriate security update policy and support timeline.

Java 25 reached general availability on **2025-09-16** and belongs to an **LTS (Long-Term Support)** line. LTS indicates that many vendors commit to maintaining this line longer than six-month feature releases; it does **not** mean all vendors will:

- Deliver patches until the same end date.
- Provide the same level of technical support or the same SLA.
- Apply the same license, pricing, commercial rights, or binary access terms.
- Release patches at the exact same hour or on the exact same day.
- Support the same operating systems, CPU architectures, and container base images.

As of late November 2026, Java 27 is a newer feature release, yet **Java 25 remains an LTS line** and remains appropriate when an organization prioritizes stability, long-term support, and regular security updates. Do not equate "newest JDK" with "longest-supported line."

### Three concepts to keep separate

| Concept | Meaning | Question to ask the vendor |
|---|---|---|
| **Java SE / OpenJDK version** | Platform/language version, e.g. `25.0.5.1` | Is the application compatible with Java 25 and `25.0.x` updates? |
| **Distribution** | Binaries built, tested, and released by Oracle, Eclipse Adoptium, Amazon, Microsoft, Azul, Red Hat, etc. | Who builds and is responsible for delivering patches for the running binary? |
| **Support contract/lifecycle** | Update policy, duration, SLA, advisory, backports, and commercial terms | Until when does the current package include security patches, incident support, and production usage rights? |

**Core rule:** "Java 25 LTS" is a **product-line** choice; "Oracle JDK 25", "Eclipse Temurin 25", or "Amazon Corretto 25" is a **distribution and operational channel** choice. An application must track both.

## 2. Lifecycle picture for Java 25 and subsequent releases

```mermaid
timeline
    title Java 25 Roadmap and Reference Milestones (as of 2026-11-27)
    2025-09 : Java 25 LTS GA
    2026-11 : Oracle Java 25.0.5.1 CSPU
    2027-09 : Java 29 LTS projected
    2028-09 : Oracle projected end of NFTC period for JDK 25 updates
    2030-09 : Oracle Premier Support ends
    2031-09 : Temurin 25 committed at least until this date
    2032-10 : Corretto 25 projected EOL
    2033-09 : Oracle Extended Support ends
```

The milestones above belong to **different policies**. For example, 2028 is the **license milestone for Oracle JDK 25 updates**, not the date Java 25 stops receiving patches; 2030 is the end of **Oracle Premier Support**, not the end of support for Temurin or Corretto. The Java 29 LTS milestone in September 2027 is **projected**, not a mandate forcing an immediate upgrade.

In planning, maintain three horizons:

1. **Nearest patch:** Does the binary already include the latest CPU/CSPU? Are there newly disclosed vulnerabilities requiring action before the scheduled patch cycle?
2. **Annual budget cycle:** Will the OS, container image, libraries, CI, vendor, and support contract remain suitable over the next 12 months?
3. **LTS transition plan:** Before the period of support with security fixes ends, allocate time to upgrade the application and evaluate compatibility with the next LTS rather than waiting until just before EOL.

An application's lifespan may exceed the support window of a single JDK release. Schedule the **next LTS migration** even while Java 25 is still running smoothly.

## 3. Comparing Java 25 roadmaps across vendors

The table below summarizes information from **each vendor's official support page** as of the verification date. "Until" reflects current roadmap targets only; actual entitlements depend on the patch channel, contract, and deployment platform.

| Vendor | Channel/commitment for Java 25 | Published milestone | Conditions to verify |
|---|---|---|---|
| **Oracle JDK 25** | **Premier Support** until **09/2030**; **Extended Support** until **09/2033**; Sustaining Support thereafter per Oracle policy | Oracle Java SE Support Roadmap | Premier/Extended apply to entitled customers; **Sustaining does not equate to continuing to receive new security fixes**. Binary/update licensing is evaluated separately |
| **Eclipse Temurin 25 (Adoptium)** | Provides builds and community support at least until **09/2031** | Temurin Support Roadmap | Eclipse **does not directly provide a commercial SLA**; a separate support contract with a third-party provider is needed if the workload requires an SLA |
| **Amazon Corretto 25** | **Last Planned Update: 07/2032**; **End of Life: 10/2032** | Corretto FAQ | This is the projected schedule for the Corretto line; check distro channels, new patches, and incident support via AWS Support when applicable |
| **Microsoft Build of OpenJDK 25** | **Earliest end-of-support: 09/2030**; free quarterly updates | Microsoft Support Roadmap | Microsoft may extend this date; **commercial support** is limited to Azure/Azure Stack/Azure Arc workloads covered under support |
| **Azul Zulu / Azul Core 25** | **Production Support** until **09/2033**; plus **2 years Extended Support** under Azul's LTS policy | Azul Support Roadmap | After Production Support, Extended Support focuses on **migration advisory/assistance**; it does not by default include the same security fixes as Production Support |
| **Red Hat build of OpenJDK 25 on RHEL** | **Full Support** until **2030-12-31**; **ELS-1** until **2033-09-30** | Red Hat OpenJDK Lifecycle | ELS-1 is an extended phase with separate conditions/subscriptions; also depends on RHEL lifecycle and supported platforms |

Reference sources: [Oracle Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html), [Adoptium Support](https://adoptium.net/support), [Corretto FAQ](https://aws.amazon.com/corretto/faqs/), [Microsoft Support](https://learn.microsoft.com/en-us/java/openjdk/support), [Azul Support](https://www.azul.com/products/azul-support-roadmap/), [Red Hat Lifecycle](https://access.redhat.com/articles/1299013).

### 3.1. Oracle: support, licensing, and usage rights are three separate topics

Oracle JDK 25 is released under the **Oracle No-Fee Terms and Conditions (NFTC)**, permitting uses covered by the license terms during the published period. According to Oracle's roadmap updated on 2026-10-20, **updates to Oracle JDK 25 released after September 2028 are projected to transition to the Java SE OTN license**. Therefore, verify usage rights for future patches in production rather than assuming that "having downloaded Oracle JDK 25 for free once" means updates after 2028 keep the same terms.

Distinguish clearly:

- **Current NFTC:** terms applying to Oracle JDK 25 builds released during the NFTC period.
- **OTN for future updates:** includes certain no-fee usage rights but **is not a universal free license for commercial production**. Read the exact terms when selecting updates.
- **Premier/Extended Support:** Oracle's commercial support periods for customers with valid entitlements; this is not a guarantee that any freely downloaded binary carries a support contract.
- **Sustaining Support:** should not be read as a guarantee of receiving new CVE patches forever.

If a product team plans to run Oracle JDK 25 beyond 09/2028, ask legal/procurement to confirm **licensing for each update and deployment model**. Another option is evaluating OpenJDK distributions with their own terms and roadmaps.

### 3.2. Temurin: long-term community maintenance vs. SLA-backed support

Eclipse Temurin 25 is scheduled to maintain binaries at least until September 2031 and publishes updates based on upstream OpenJDK. Adoptium runs its own build/test pipeline, so Temurin binaries **are not necessarily available on the exact same day** as Oracle CPU/CSPU releases. The roadmap page notes there can be a lag of several days to a few weeks for testing across platforms.

Adoptium provides **community support** via issues and community channels rather than signing direct commercial SLAs. If a system requires incident response times, 24/7 support, or contractual backports, choose a commercial support provider for Temurin or consider another distribution.

### 3.3. Corretto, Microsoft, Azul, and Red Hat: important operational context

- **Corretto** fits organizations using the AWS ecosystem or wanting an OpenJDK distribution with a clear LTS schedule. `Last Planned Update` can be **earlier than** `End of Life`, so use the right milestone when evaluating how long patches continue to arrive.
- **Microsoft Build of OpenJDK** offers free quarterly updates to all users, while Microsoft commercial support applies only within Azure/Azure Stack/Azure Arc resources under applicable policies and support plans. Outside Azure on private hosts, the binaries still run, but support terms differ.
- **Azul** offers distinct products/support terms; the roadmap states 8 years of Production Support for Java 25 plus 2 years of Extended Support. Do not conflate Azul Core support timelines with terms of Azul Prime or Zulu community binaries.
- **Red Hat build of OpenJDK** must be evaluated alongside the **RHEL** release and lifecycle; published policy states Java 25 supports RHEL **9.7+ and 10.1+**. An earlier-expiring RHEL version can cut off JDK support for that environment even if the Java 25 roadmap still has time left.

## 4. LTS does not mean patching only in January, April, July, and October

### 4.1. Baseline CPU cadence

Java's long-standing security update mechanism follows a **CPU (Critical Patch Update)** schedule in the months of:

| Month | Scheduled cycle type | Purpose |
|---|---|---|
| **01** | CPU | Scheduled cumulative security patches and bug fixes |
| **04** | CPU | Scheduled cumulative security patches and bug fixes |
| **07** | CPU | Scheduled cumulative security patches and bug fixes |
| **10** | CPU | Scheduled cumulative security patches and bug fixes |

Most Java LTS vendors still commit to or prioritize the corresponding quarterly cadence, though **binary distribution dates can lag upstream disclosure**. After a vendor releases, the application team still needs to test, rebuild images, and deploy; thus **upstream patch date** and **workload patched date** are two distinct milestones.

### 4.2. Change to know in 2026: out-of-band CSPUs outside the quarterly schedule

Oracle added **Critical Security Patch Updates (CSPU)** to address high-priority vulnerabilities earlier during months **without a CPU**. Oracle released CSPUs on **2026-08-18** and **2026-11-17**. According to an update announcement on **2026-11-24**, Oracle plans multiple CSPU cycles in 2027 alongside the January, April, July, and October CPUs.

A concrete example:

- The October 2026 CPU fell on the quarterly schedule.
- **2026-11-17:** Oracle published Java 25 **`25.0.5.1`** in the November CSPU cycle.
- **2026-12-15:** Oracle announced a projected CSPU date; at the time of writing this remains a **future date**.
- Throughout 2027, monitor published per-cycle CSPU schedules instead of relying on a rigid "check only four times a year" rule.

Sources: [Oracle — Transitioning Java to More Frequent Security Updates](https://blogs.oracle.com/java/transitioning-java-to-more-frequent-security-updates), [CSPU November 2026](https://www.oracle.com/security-alerts/cspunov2026.html), [Oracle Java Management Release Notes, 25.0.5.1](https://docs.oracle.com/en-us/iaas/releasenotes/java-management/jdk-cspu-november-2026.htm).

This **does not mean every vendor will ship a CSPU at the exact same time**. Adoptium states a policy of releasing when OpenJDK releases a CSPU; Microsoft publishes a quarterly cadence; for Corretto/Azul/Red Hat, check the release notes and security advisories of **that specific distribution** before concluding which patches have been backported.

### 4.3. CPU, CSPU, release build, and CVE are distinct layers of information

| Term | What is it for? | Do not mistake it for |
|---|---|---|
| **CPU** | Oracle's scheduled cumulative security update cycle | A single shared binary artifact across all vendors |
| **CSPU** | High-priority security patch outside the regular CPU cadence | A guarantee that every vendor has shipped the same build |
| **PSU / bug-fix stream** | Update that may include additional non-security bug fixes depending on policy | Always safer than CPU in terms of behavioral stability |
| **Version/build metadata** | Identifies a specific binary such as `25.0.5.1+...` | Proof of provenance without verifying signatures/hashes |
| **CVE/advisory** | Describes risk, affected scope, and remediation | Every JVM sharing the major version being affected identically |
| **SBOM** | Inventory of runtime, application libraries, and OS packages | Automatic proof of zero vulnerabilities |

Read the **vendor's security advisory**, assess applicability to your workload, and verify the patch source. CVEs in the JDK, Maven/Gradle libraries, and base OS can all impact an application, but should not be lumped into a single uncategorized "Java 25 vulnerability" count.

## 5. Find the exact JDK running in production, not just the build JDK

An application may be compiled with Java 25 on CI yet run inside an image containing JDK 21 or an older Java 25 build. In Kubernetes, some services may run a JRE from a different vendor than the build machine.

Check on the **actual running process/container**:

```bash
java -version
java -XshowSettings:properties -version
echo "$JAVA_HOME"

# If using Maven / Gradle, verify which JVM the build tool actually uses:
mvn -version
./gradlew -version
```

Details to record:

- `java.version`, `java.runtime.version`, or the actual version string.
- `java.vendor` and `java.vm.vendor`.
- `java.home` and the location of `java` on `PATH`.
- OS, CPU architecture, container base image, and image digest.
- Runtimes in **production** and in test pipelines; check all running replicas (pods/VMs/tasks).

On Windows PowerShell:

```powershell
java -version
java -XshowSettings:properties -version
where.exe java
$env:JAVA_HOME
```

**Important:** `java -version` can indicate vendor and build, but in some cases you must inspect the `$JAVA_HOME/release` file, package metadata, or container provenance to confirm the exact distribution. Do not infer the vendor merely from `JavaLanguageVersion.of(25)` in source build configuration; toolchain settings select the **language/build toolchain**, not a substitute for checking the production runtime.

### Example version-tracking manifest

Instead of recording only "Java 25", maintain a traceable operational record:

```yaml
service: orders-api
environment: production
javaMajor: 25
distribution: Eclipse Temurin
runtimeVersion: "25.0.5.1"
imageDigest: "sha256:<digest-from-internal-registry>"
supportPolicyUrl: "https://adoptium.net/support"
owner: platform-runtime
lastVerifiedAt: "2026-11-27"
patchSource: "official-vendor-release"
nextReview: "after-next-security-advisory"
```

This is a **metadata format example**, not a real binary inventory entry. Populate `runtimeVersion` and digest from actual builds; do not use the placeholder values above to claim security compliance. If a product does not support a given update version on the verification date, records must reflect releases that actually exist.

## 6. Choose a distribution using operational criteria

No single choice fits every enterprise. Decide against a verifiable checklist of criteria:

| Criterion | What to evaluate | Example evidence |
|---|---|---|
| **LTS line** | Will Java 25 still receive patches past the planned transition to the next LTS? | Official roadmap, review date |
| **Security fix turnaround** | How soon after upstream does the vendor typically release patches? Are urgent CSPUs provided? | Release notes from the last 2–3 cycles |
| **OS/CPU** | Are the OS and `x64`/`aarch64`/other architectures officially supported? | Platform matrix, TCK/binary checksums |
| **Licensing** | Permitted to use, distribute, and update in production under current terms? | Binary license text and procurement sign-off |
| **SLA** | Incident response times, backports, 24/7 coverage, and escalation paths? | Support contract, RACI, pricing |
| **Binary source** | Are artifacts from official sources with signatures/checksums, SBOM, and provenance? | Official URL, digest, signature, build logs |
| **Runtime stack** | Do containers, Kubernetes, RHEL, Azure, or AWS have their own patch mechanisms? | Platform provider guidance |
| **Observability & tooling** | Version inventory, CVE advisory tracking, health checks, JFR, runtime metrics? | POC, patch reports |
| **Portability** | Does switching vendors tie the app to proprietary APIs/crypto/providers? | Test matrix, TLS/cert/JNI checks |
| **Lifecycle cost** | Includes binaries, SLA, licensing fees, operations, and expiration risk | TCO, support timeline, migration budget |

A short decision matrix:

- **Need Oracle JDK 25 and clear commercial entitlement:** track both the **Premier/Extended** roadmap and **NFTC/OTN** licensing terms when receiving updates after 09/2028.
- **Want OpenJDK community binaries with community support:** Temurin is a common option; if an SLA is required, contract with an appropriate Temurin support provider.
- **Prioritizing AWS or Azure:** Corretto/Microsoft Build of OpenJDK offer advantages within their respective ecosystems, though you must still verify patching responsibilities across managed vs. self-managed services.
- **Need longer support contracts or enterprise Linux alignment:** evaluate the exact Azul or Red Hat tier being purchased; account for ELS and OS lifecycle rather than Java major version alone.

Do not pick a distribution based solely on an EOL date table. If an environment lacks official binaries for the target CPU architecture or lacks support for required cryptography/hardware, a later support end date will not solve operational risk.

## 7. Security workflow when a new CPU/CSPU arrives

This can be implemented as a cycle starting from the vendor advisory and ending with **the verified binary running in production**:

```mermaid
flowchart TD
    A["Advisory / CPU / CSPU published"] --> B["Verify running version and vendor"]
    B --> C["Assess CVE / exposure / SLA"]
    C --> D["Download patch from official vendor source"]
    D --> E["Verify checksum / signature / provenance"]
    E --> F["Rebuild application and container image"]
    F --> G["Functional, security, and performance tests"]
    G --> H["Monitored canary / rollout"]
    H --> I["Verify production runtime version"]
    I --> J["Update inventory + evidence"]
    G -->|"Failed"| K["Analyze incompatibility / remediation plan"]
    H -->|"Error"| K
```

### Step 1 — Receive reliable signals

Monitor official channels of the distribution in use: advisories, release notes, security pages, update announcements, and release repositories. At minimum, include:

- Scheduled CPU checks in January, April, July, and October, plus new **CSPUs** when published by the vendor.
- Tracking urgent out-of-band announcements that can appear off-cycle.
- Tracking relevant distro/container images and OS package updates.
- An inventory of applications, versions, and owners to map the impact of each patch.

Receiving notifications **does not by itself make runtimes safer**; the goal is turning an advisory into a ticket/deployment with an owner and a deadline.

### Step 2 — Prioritize based on real risk

For each advisory, record:

1. CVE/advisory ID, severity, and affected version range.
2. Does the workload actually use the affected component? Is there an exploit path via network, untrusted input, client/browser, or local privileges?
3. Minimum build confirmed by the vendor as fixed, and alternative mitigations if binaries are not yet available.
4. Exposure duration, sensitive data, environment, internet exposure, and availability requirements.
5. Risk-accepting owner and re-evaluation date if immediate deployment is not possible.

**Illustrative internal policy example:** Critical CVEs exploitable from the Internet are triaged within 24 hours and patched via emergency change once verified; routine CPU releases are tested and rolled out within 7–14 days. This is **not a mandatory Oracle/OpenJDK SLA**; adapt it to organizational policy and risk level.

### Step 3 — Prepare traceable binaries

- Download from the vendor or an authorized repository.
- Verify package signatures/hashes according to vendor instructions.
- Record image digest, JDK build number, SBOM, and artifact hash.
- Use an updated base image, rebuild the application, and rescan JDK + OS + dependencies.
- Ensure CI, staging, and production move in order rather than letting patches live only on developer laptops.

If a Dockerfile uses:

```dockerfile
FROM eclipse-temurin:25-jre
WORKDIR /app
COPY build/libs/app.jar app.jar
ENTRYPOINT ["java", "-jar", "app.jar"]
```

then the `25-jre` tag **does not guarantee running containers are automatically patched**: you must pull the updated base, rebuild, and deploy a new image. In production, use image digests/metadata locking per supply-chain policy for reproducibility, paired with a **controlled digest-update workflow** when patches arrive. Do not pin a digest forever without an update review mechanism.

### Step 4 — Testing when applying a patch update within Java 25

Even a `25.0.x` update can alter JVM behavior or security defaults. A minimum regression suite should cover:

| Group | What to verify |
|---|---|
| **Functional** | Unit/integration, serialization, concurrency, module boundaries, batch jobs |
| **Secure connectivity** | TLS, mTLS, truststores, certificate validation, cipher suites, JDBC/HTTP connections |
| **Crypto** | JCA providers, KDF, keystores, and active algorithms; no reliance on disabled weak algorithms |
| **Performance** | Startup, RSS/heap, GC pauses, p95/p99 latency, throughput under representative load |
| **Tooling** | Maven/Gradle, annotation processors, bytecode agents, test coverage, profilers, JFR |
| **Deployment** | Restarts, readiness/liveness, graceful shutdown, canary rollback |
| **Supply chain** | Signatures/hashes, CVE scan, SBOM, image digest, JDK vendor and runtime version |

Java 25 offers valuable new APIs and tools like `ScopedValue` and JFR; however, **the focus here is JDK lifecycle and security**, not rewriting applications to use every new feature before patching. Separate **patch/security upgrades** from **feature refactoring** to reduce blast radius per release.

### Step 5 — Canary and verify patch completion

Verify **on the running container/pod itself** via `java -version` or standardized inventory mechanisms; confirm the exact vendor/build and percentage of updated workloads. Watch crash rates, TLS failures, throughput, p99, JFR/JVM telemetry, and anomalies against baseline.

If rollback is required, weigh the risk of **reverting to a JDK build with a known CVE**; any rollback must carry risk classification, mitigation, and a remediation deadline. Final proof is production running the patched build—not just a ticket marked done or a green CI build.

## 8. Operational example: patching Java 25 after the November 2026 CSPU

Suppose `orders-api` runs a Java 25 build released prior to 2026-11-17. The security team sees Oracle announce **Java 25.0.5.1** in the November CSPU. A sound workflow:

1. **Identify the actual distro:** if production runs Oracle JDK 25, cross-check Oracle's advisory and release notes; if it runs Temurin/Corretto/Microsoft, look up **that vendor's corresponding release**. Do not map Oracle's version string onto another distro before that vendor releases.
2. **Assess vulnerabilities:** determine which CVEs apply to Java 25 and active application components, network exposure, and temporary mitigations.
3. **Acquire the fixed release:** fetch from the official vendor channel, verify checksum and build number, and store artifact hashes.
4. **Test:** run API, TLS/JDBC, batch/concurrency, JFR, and load-level benchmarks.
5. **Roll out:** canary a slice of traffic and ramp up; monitor CPU, memory, GC, latency, and error rates.
6. **Prove state:** production inventory shows the patched build on all in-scope instances, with deployment date and owner.

**What changed in 2026:** a "patch once per quarter" calendar alone is no longer sufficient when vendors issue mid-cycle CSPUs. Processes need an **intake path for supplemental advisories and an emergency rollout lane**. At the same time, never auto-deploy unverified builds merely because a version number is higher.

## 9. Update responsibilities in cloud and container environments

The shared-responsibility model depends on where the runtime is managed:

| Environment | Who updates the JDK? | What the application team still must do |
|---|---|---|
| Self-managed VM | Ops/application team | Patch OS/JDK, restart services, verify production version |
| Self-built container on Kubernetes | Image and release-pipeline owner | Rebuild from patched base, scan, push, deploy, verify pods |
| Managed Java runtime (some PaaS) | Platform provider may maintain the underlying JDK | Select supported runtime line, track **service** end-of-support dates, test app |
| Serverless with managed Java runtime | Provider may rotate runtime per its own policy | Verify runtime identifier, changelog, compatibility, and library behavior |
| Embedded/custom runtime via `jlink` | Application packaging team | Rebuild runtime image when patched; distribute package and verify version |
| Developer workstation / CI | Machine or CI-image owner | Update JDK toolchain, ensure tests match production baseline |

Do not equate "AWS/Azure manages infrastructure" with "the provider automatically patches the JDK inside my custom Docker image." With managed services, the **service's support schedule** may differ from a distribution's roadmap. Microsoft's documentation also stresses distinguishing support for Microsoft Build of OpenJDK from Java version support in App Service/Functions.

An effective practice is maintaining a table of **service → deployed image digest → distro → Java build → support deadline → owner** and querying inventory after every CPU/CSPU to spot services still on old builds.

## 10. Planning the upgrade from Java 25 to the next LTS

Java 25 has a long support window, but choosing LTS does not mean postponing upgrades indefinitely. Oracle currently **projects** Java 29 as the next LTS in **09/2027**, though dates can change. Organizations can outline a phased plan:

| Relative timing | Tasks |
|---|---|
| **Immediately in 2026** | Standardize inventory, distro, licensing, CPU/CSPU cadence, CI toolchains, and hotfix procedures |
| **When the next LTS reaches GA** | Evaluate framework/driver/agent compatibility, create an experimental branch, re-test key runtime features |
| **12–18 months before support/entitlement ends** | Finalize budget, service order, rollback plans, and business acceptance tests |
| **After LTS migration completes** | Retire Java 25 scope, confirm no stale instances remain, update support records and SBOMs |

Do not adopt non-LTS feature releases merely because they are newer if the organization requires stability and lacks the capacity to upgrade every six months. Conversely, if a team needs a feature available only in a higher release and accepts the short cadence, it may choose non-LTS with an explicit update policy.

### Mandatory planning questions

- How long will the system live, and when will it need a major Java upgrade?
- Does the current distro provide security fixes **beyond the planned migration date**?
- Do support/ELS contracts renew automatically or require new procurement?
- Who manages the production runtime? Does a managed service have its own EOL?
- Is support needed for specific cryptography, hardware, agents, native libraries, or container profiles?
- Does the next LTS timeline conflict with Spring Boot/framework/database EOLs?

## 11. Misconceptions to avoid

**"Java 25 is LTS, so all vendors support it until 2033."** Incorrect. Oracle Extended Support runs to 09/2033, Temurin commits at least until 09/2031, Corretto EOL is 10/2032, and Microsoft states earliest 09/2030. Commercial support packages also vary across vendors.

**"Oracle lets us use Java 25 for free, so future 25 updates will always be free for all production."** Unfounded. Oracle projects updates **after 09/2028** will move to the OTN license; check usage rights for each period and entitlement.

**"Indefinite Sustaining Support means CVE patches forever."** Sustaining Support does not guarantee delivery of all new security fixes; verify Oracle's policy and applicable entitlements.

**"New patches land on the exact same day across every distribution."** Each vendor tests, builds, and publishes on its own schedule; some have not committed to matching off-cycle CSPUs simultaneously. Follow release notes for your actual binary.

**"Checking in January, April, July, and October is enough."** Oracle has already shipped out-of-band CSPUs, such as 2026-11-17; modern processes must also track supplemental advisories and urgent announcements.

**"Using image tag `25` automatically patches all running pods."** A tag may point to a newer binary on pull, but already-deployed containers do not update themselves; rebuild/redeploy and verify the runtime version.

**"The latest Java 25 release fixes every CVE in our application."** Maven/Gradle libraries, OS packages, container layers, and custom TLS/JCA settings carry separate risks; scan and verify every layer.

**"No errors after deployment means we are safe."** Verify security advisories, provenance, runtime inventory, license/entitlement compliance, tests, and patch evidence across every instance.

## 12. Hands-on exercise: making JDK distribution and patch decisions

Suppose an enterprise runs 3 services on Java 25:

| Service | Platform | Requirements |
|---|---|---|
| `payment-service` | Self-managed Kubernetes | Strict SLA, mTLS, encryption, cannot tolerate slow patches |
| `report-service` | VM on Azure | Scheduled batch downtime allowed, needs clear vendor support |
| `notification-worker` | AWS | Variable load, event-heavy, needs easy automated image updates |

**Exercise steps:**

1. Collect `java -version` from each running runtime, recording exact distribution and version.
2. Cross-check Java 25 entries across **at least three roadmaps** among Oracle/Temurin/Corretto/Microsoft/Azul/Red Hat. Mark security-fix end dates, end-of-support dates, and contract conditions.
3. Build a table of *actual binary → latest vendor patch → relevant CVEs → deployment deadline*.
4. Design an image/VM rebuild pipeline triggered after a CPU/CSPU; describe checksum/signature verification and rollout evidence collection.
5. Select a distro for each service, justifying SLA, cloud fit, OS/architecture, licensing, and TCO. Selecting a single distro for all three is valid if operationally justified; there is no single mandated vendor answer.
6. Simulate the 2026-11-17 CSPU notice: decide which service needs an emergency patch and which can follow the standard batch after triage.
7. Outline a migration plan to the next LTS before the chosen distro's support/entitlement expires.

### Output table template

| Field | Details |
|---|---|
| Service and owner | ... |
| Java major / runtime build / vendor | ... |
| OS and architecture | ... |
| License and support entitlement | ... |
| Support deadline and patch channel | ... |
| Advisories/CVEs reviewed | ... |
| Selected patch / release date | ... |
| SHA-256 / image digest | ... |
| Regression tests and residual risk | ... |
| Canary / deploy / post-rollout runtime version | ... |
| Next advisory review / LTS migration plan | ... |

**Pass criteria:** learners justify support choices using **real distro roadmaps**, distinguish licensing from technical support, recognize that CPUs and CSPUs follow different cadences, and demonstrate how to verify that a JDK build is genuinely patched in production.

## 13. Checklist for development and operations teams

- [ ] Know that Java 25 GA was 09/2025 and is an LTS line; understand LTS is not a uniform SLA across vendors.
- [ ] Identified **vendor/distribution + exact build** of the JDK in every production workload.
- [ ] Checked the roadmap for the exact distro, OS/CPU, and support contract type.
- [ ] If using Oracle JDK, distinguished NFTC, post-09/2028 updates under OTN, Premier, Extended, and Sustaining.
- [ ] If using Temurin, distinguished community support from commercial SLA contracts.
- [ ] If using Corretto/Microsoft/Azul/Red Hat, checked vendor-specific support terms and cloud/OS EOLs.
- [ ] Have a feed for quarterly CPUs and out-of-band CSPUs/advisories, tracking **actual vendor-released builds**.
- [ ] Have a CVE triage process based on exposure, severity, exploitability, and internal SLAs.
- [ ] Binaries are fetched from official sources with verified checksums/signatures and trusted provenance.
- [ ] Have CI/tests covering TLS, crypto, drivers, agents, JFR, compatibility, and performance across JDK build updates.
- [ ] Have image rebuild/redeploy automation; never assume JDKs inside containers self-update.
- [ ] Have canary rollouts, controlled rollback/mitigation, and runtime version verification across all instances.
- [ ] Have a plan ahead of support/license expiration or the transition date to the next LTS.

### Official references

1. [Oracle — Java SE Support Roadmap (updated 2026-10-20)](https://www.oracle.com/java/technologies/java-se-support-roadmap.html)
2. [Oracle — Transitioning Java to More Frequent Security Updates (updated 2026-11-24)](https://blogs.oracle.com/java/transitioning-java-to-more-frequent-security-updates)
3. [Oracle — Critical Security Patch Update November 2026](https://www.oracle.com/security-alerts/cspunov2026.html)
4. [Oracle Java Management — Java 25.0.5.1 CSPU November 2026](https://docs.oracle.com/en-us/iaas/releasenotes/java-management/jdk-cspu-november-2026.htm)
5. [Eclipse Adoptium — Temurin Support Roadmap](https://adoptium.net/support)
6. [Amazon AWS — Corretto FAQ and support schedule](https://aws.amazon.com/corretto/faqs/)
7. [Microsoft Learn — Microsoft Build of OpenJDK Support Roadmap](https://learn.microsoft.com/en-us/java/openjdk/support)
8. [Azul — Java Support Roadmap and support phases](https://www.azul.com/products/azul-support-roadmap/)
9. [Red Hat — OpenJDK Life Cycle and Support Policy](https://access.redhat.com/articles/1299013)
10. [OpenJDK — Project page, releases, and source](https://openjdk.org/projects/jdk/)
