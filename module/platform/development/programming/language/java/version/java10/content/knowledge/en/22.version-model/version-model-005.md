# Distinguishing Java Version Numbers from Vendor Support Policies (Java 10+)

## 1. Objective and real-world problem

When inspecting a server, you see:

```text
openjdk version "25.0.5" ...
```

or you receive a requirement: "the service must run **Java LTS**." Looking only at `25` or `25.0.5` is **not enough** to conclude whether the server still receives security patches, has a support contract, may be used under a given license, or is compatible with a given operating system.

Since Java 10, version numbering has been clarified under **JEP 322 — Time-Based Release Versioning**. This model identifies **feature milestones, updates, patches, and builds**. Meanwhile, **LTS (Long-Term Support)** schedules, end-of-support dates, update channels, SLAs, and licensing terms are **policies of the JDK distribution provider**. These two information systems are related, but **neither replaces the other**.

For instance, given the same feature version `25`, the following options may differ in support duration and how patches are delivered:

- Oracle JDK 25;
- Eclipse Temurin 25;
- Amazon Corretto 25;
- Azul Zulu 25;
- an OpenJDK build compiled and maintained in-house by an organization.

All of these products may conform to Java SE 25 and originate from OpenJDK sources, yet **they do not share the same support contract or patch-release schedule**.

**Learning objectives:**

1. Read Java 10+ version strings as `FEATURE.INTERIM.UPDATE.PATCH`, distinguishing `+BUILD`, `-ea`, and `LTS` labels.
2. Understand that a six-month release cycle **does not** mean every release is supported for a fixed period across all vendors.
3. Distinguish the Java SE specification, the OpenJDK project, binary distributions, licenses, and support services.
4. Verify the actual runtime with `java --version`, `Runtime.version()`, and system properties.
5. Make deployment decisions based on **evidence of update support from the exact vendor**, not solely on a version number.
6. Avoid recommending legacy Java 10 as a production runtime simply because the lesson belongs to the Java 10 module; retain only knowledge that **still applies today**.

This article references vendor documentation as of **November 2026**. The support milestones below are a **snapshot of published policies**, subject to change; re-check official vendor pages when making operational decisions.

## 2. Three layers to keep separate

### Layer A — Java platform version

A **Java SE feature release** such as Java 17, 21, 25, or 27 defines the set of language features, Java SE APIs, and compatibility contracts specified for that release.

For example:

- `Java SE 25` is the name of the specification/platform version.
- A JDK 25 can compile and run the stable features of Java SE 25.
- Update `25.0.5` belongs to **feature version line 25**, and may include bug fixes and security updates.

**Do not infer** that any arbitrary JDK 25 installation is at the latest update level or that every JDK 25 has the same vendor-specific patches. The version number identifies the product line; you also need the **specific build**.

### Layer B — Distribution vendor and actual binary

**OpenJDK** is the open-source reference implementation project for the Java Platform. Many organizations build and distribute **binary distributions** from OpenJDK sources, such as Oracle OpenJDK builds, Eclipse Temurin, Amazon Corretto, and Azul Zulu.

Distributions may differ in:

- release schedules for tested builds;
- supported OS/architecture platforms;
- backported patches and verification processes;
- packaging tools, runtime images, and vendor-published modifications;
- download channels, vulnerability advisories, and support channels.

There is no rule saying "if the distribution name contains OpenJDK, everyone receives the same warranty." **The exact binary and exact release source** are what must be evaluated.

### Layer C — Support policy and terms of use

A vendor may describe:

- **LTS:** a product line receiving longer maintenance than ordinary feature releases.
- **Feature release / short-term support:** a line superseded quickly when the next feature release arrives.
- **Production/Premier support:** the period receiving fixes/patches and support under applicable terms.
- **Extended/Sustaining/maintenance phases:** names vary by vendor and **do not necessarily** continue delivering all new patches.
- **Community support:** community issue reporting and new binary builds while maintained by the project, distinct from an SLA-backed support contract.
- **Commercial support:** support entitlements governed by specific products, contracts, and terms.

**An `LTS` label does not automatically grant patches, an SLA, or perpetual commercial usage rights.** You must read the policy of the exact binary distribution and the entitlement your organization holds.

## 3. Version-numbering model since Java 10 — JEP 322

Java 9 introduced JEP 223 for the new scheme, while **JDK 10/JEP 322** refined component names to match the time-based release model. General signature:

```text
$FEATURE.$INTERIM.$UPDATE.$PATCH
```

Trailing `0` components may be omitted in displayed strings.

| Component | Meaning in the current model | Example |
| --- | --- | --- |
| `FEATURE` | Feature line incremented on the release cycle, roughly every six months | `25`, `26`, `27` |
| `INTERIM` | Reserved for compatible interim releases if any; in the current six-month model normally `0` | `25.0...` |
| `UPDATE` | Counter for update releases including bug fixes, regressions, security, and eligible fixes | `25.0.5` has update `5` |
| `PATCH` | Emergency patch release counter | `25.0.5.1` has patch `1` |

**Do not read `25.0.5` as "major 25, minor 0, security level 5."** Since Java 10, the third component means the **update-release counter**, not a "safety level" or count of fixed vulnerabilities.

### 3.1. Version strings also have pre-release and build parts

A full release string may contain:

```text
$VNUM(-$PRE)?+$BUILD(-$OPT)?
$VNUM-$PRE(-$OPT)?
$VNUM(+- $OPT)?   (spaced only for illustration)
```

In actual `Runtime.Version` syntax, arbitrary spaces are not allowed. Common, readable examples:

```text
10.0.2+13
25.0.5+8-LTS
27-ea+5
27.0.1+9
```

Meaning:

- `10.0.2+13`: feature `10`, interim `0`, update `2`, build `13`.
- `25.0.5+8-LTS`: feature `25`, update `5`, build `8`; `LTS` is **optional build information** in the sample string.
- `27-ea+5`: **early access** build `5`; `ea` is the pre-release indicator.
- `27.0.1+9`: feature `27`, update `1`, build `9`.

These are **syntactically valid string examples for learning to read**, not proof that any vendor currently distributes or supports those exact builds.

### 3.2. Release and update milestones

Under the six-month release model:

- Feature releases arrive around **March and September**.
- Routine bug/security fix cycles for maintained lines follow a **quarterly** schedule, usually in **January, April, July, and October**.
- Emergency patches may appear outside the normal cadence depending on vendor and incident severity.
- Not every feature line is maintained for the same duration by every vendor.

For example, as of **2026-11-07**, Java **27** was released in September 2026, while Java **25** is the **LTS** line released in September 2025. Java **29** is **planned** as the next LTS in September 2027, **not yet an existing release** at the time of this article.

Hence: "the newest version" and "an LTS line suitable for systems needing a long support lifecycle" **can be two different numbers**.

## 4. How to read versions with the Java API?

Java provides the `Runtime.Version` API for typed parsing and manipulation instead of manual string slicing.

```java
Runtime.Version release = Runtime.Version.parse("25.0.5+8-LTS");

System.out.println(release.feature());             // 25
System.out.println(release.interim());             // 0
System.out.println(release.update());              // 5
System.out.println(release.patch());               // 0
System.out.println(release.build().orElse(-1));     // 8
System.out.println(release.optional().orElse(""));  // LTS
```

These lines belong inside a Java 10+ method; a complete runnable example is in section 12.

Key APIs on `Runtime.Version`:

| API | Purpose |
| --- | --- |
| `Runtime.version()` | Version of the **currently running runtime** as a `Runtime.Version`; API since Java 9 |
| `Runtime.Version.parse(String)` | Parse a version string matching the scheme |
| `feature()`, `interim()`, `update()`, `patch()` | Read numeric version components with Java 10+ meanings |
| `pre()` | `Optional<String>` holding the pre-release marker, e.g., `ea` |
| `build()` | `Optional<Integer>` holding the build number |
| `optional()` | `Optional<String>` holding additional build info, such as `LTS` in the example |
| `compareTo(...)` | Compare version strings according to the API contract |

**Do not use** the legacy accessors `major()`, `minor()`, `security()` to interpret the Java 10+ scheme: those names were deprecated because their old meanings can mislead. Using `feature()`, `interim()`, `update()`, and `patch()` is the current practice.

### 4.1. `compareTo` compares versions, not lifecycles

```java
var lts = Runtime.Version.parse("25.0.5+8-LTS");
var newest = Runtime.Version.parse("27.0.1+9");

System.out.println(newest.compareTo(lts) > 0); // true
```

`27` has a higher feature number than `25`; that **does not** prove a Java 27 binary has a longer support schedule than the Java 25 LTS line.

`Runtime.Version.compareTo` does not call vendor websites, knows nothing about support contracts, does not check for the latest patches, and has no mechanism to evaluate licensing policies.

### 4.2. An `-LTS` label in a build is not proof of an SLA

Some builds include `LTS` in runtime naming; some do not. For the sample string `25.0.5+8-LTS`, `optional()` returns `"LTS"`, yet that is merely **build information**.

**Do not write this check:**

```java
// Do not use as the sole criterion for production support:
// boolean supported = Runtime.version().optional()
//        .orElse("").contains("LTS");
```

Why is this wrong? A line once marked LTS may have passed a vendor's patch-delivery end date, or may be running without an SLA for the current customer. Conversely, a supported distribution might not place `LTS` in the field you inspect.

There is no standard API like `Runtime.version().isSupportedByVendorUntil(date)` in Java SE.

## 5. "LTS" is a code-line maintenance choice, not a feature level

LTS (*Long-Term Support*) describes a vendor's **maintenance investment choice**. It is **not** a separate language feature and does not create a distinct Java SE specification.

A Java 25 LTS JDK and a Java 27 feature-release JDK have **two different language/API feature levels** corresponding to `25` and `27`; support differences come from the vendor and release channel.

| What you care about | Is the version number enough? | What else to check |
| --- | --- | --- |
| Does it have Java 25 APIs/language? | Basis via `FEATURE=25`, must check preview/specific conditions | Java SE 25/JDK APIs, flags |
| Can it run class files compiled with `--release 17`? | Baseline basis, but insufficient for the whole system | Target runtime, dependencies, native libraries, tests |
| Will it get next quarter's security patches? | No | Vendor support matrix and update channel |
| Is Linux ARM64 supported in a specific build? | No | Supported platform matrix |
| Do we have rights to use Oracle JDK commercially? | No | License of the exact release/build and entitlements |
| Is there an SLA or P1/P2 incident support? | No | Support contract and service tier |
| Can it be used until 2032? | No | Vendor roadmap, phases, and EOL dates |
| Does it still get patches after "Premier" ends? | No | Whether Extended/Sustaining exists and what fixes it includes |

### 5.1. Multiple definitions of "support"

The word `supported` on a download page may simply mean binaries are still published. It **does not automatically include**:

- out-of-cycle CVE patches;
- production consulting contracts with on-call hours;
- priority ticket rights;
- backward compatibility for all third-party libraries;
- support for retired OS/CPU platforms;
- licensing for all deployment models.

In particular, a vendor's **Sustaining Support** may continue after regular patch delivery ends. Do not read "Sustaining Support: Indefinite" as **indefinite new security patches**.

### 5.2. Community builds and commercial SLAs are two different things

The **Eclipse Temurin** project publishes community-supported release binaries, provides an issue tracker, and releases subsequent builds when fixes land. However, **the Eclipse Foundation does not directly sell commercial support/SLAs**; organizations wanting commercial service packages can work with companies offering support on Temurin.

Choosing Temurin can be completely appropriate for production if it fits organizational criteria. What to avoid is inferring "Temurin is free = no updates" or "Temurin has community support = our company already has a 24/7 support contract."

## 6. Comparing vendors: same feature number, different support schedules

The table below extracts key points from **official roadmaps published up to November 2026**. Treat these milestones purely as illustrations separating **version** from **vendor policy**; do not use them as a support certificate for a specific future binary.

| Java line | Oracle Java SE (customers with eligible entitlement) | Amazon Corretto | Azul Zulu/Azul Core |
| --- | --- | --- | --- |
| **25 (LTS)** | Premier Support until **9/2030**, Extended Support until **9/2033** | Corretto 25 LTS: published EOL **10/2032** | Azul Core 25: Production Support until **9/2033**, with an additional Extended Support phase per policy |
| **27 (feature/short-term)** | Non-LTS: Premier Support until **3/2027**, no Extended Support in table | Corretto 27 feature release: supported until **4/2027** | Azul Core 27 STS: Production Support until **3/2027** |

Reference sources: Oracle Java SE Support Roadmap (updated 2026-08-04), AWS Corretto FAQ/GA announcement 2026-09-17, and Azul Support Roadmap. **Milestones are product-specific policies, not properties computed by `Runtime.Version`.**

Another example from Eclipse Temurin:

- Temurin maintains LTS lines under its community roadmap, targeting **at least four years** per LTS line under published policy.
- Temurin 25 LTS plans to continue providing builds over an extended period, yet **community support does not equal a commercial SLA**.
- Upstream release dates **are not necessarily the exact date Temurin builds finish**, as their testing/release pipeline has its own cadence.

### 6.1. Why do Java 25 EOL dates differ?

Because each provider makes its own decisions on:

- how long to backport security patches;
- how many versions to maintain in parallel;
- OS/CPU lifecycles;
- pricing and support terms;
- emergency patch capacity;
- contracted support horizons for customers.

A vendor may provide longer support for a specific customer or product **under contract**, even when the public website lists a general date. Conversely, do not assume anyone downloading a binary online receives all benefits of a paid support offering.

### 6.2. Java 10 as a historical case to distinguish clearly

Java 10 reached GA in **March 2018** as a **non-LTS feature release**. Under the Oracle Java SE Support Roadmap, Premier Support for Java 10 on the non-LTS schedule ended in **September 2018**, when Java 11 arrived.

This does **not** mean "running Java 10 in 2026 throws an exception" or "learning Java 10 code is forbidden." Code may still run, but an old Java 10 runtime **is not a recommended default choice for modern production systems** without a specific support/patching plan from a vendor.

Another vendor might offer exceptional legacy services; verify the exact contract. **Do not assume that because a historical binary is still downloadable, it still receives security updates.**

## 7. License to use differs from support entitlement

A point often overlooked in audits:

**License to use/download** and **maintenance/support entitlement** are two separate questions.

For example, with Oracle JDK:

- Oracle made Oracle JDK 21 and 25 available under **No-Fee Terms and Conditions** during certain periods, but schedules and terms for later updates can change by release.
- According to the Oracle Support Roadmap updated 2026-08-04, Oracle JDK 21 updates **after September 2026** are scheduled to be provided under the **Java SE OTN license** rather than remaining indefinitely under the earlier NFTC terms.
- Oracle JDK 8/11/17 and Oracle OpenJDK builds carry their own distribution/licensing terms.

Do not conclude from "Java is open source" that **every Oracle JDK binary and every update share the exact same license**. OpenJDK source code and a vendor's packaged binary are distinct artifacts to evaluate.

When selecting a Java distribution, verify **the license applicable to the exact downloaded artifact and intended use**, **subsequent updates**, and your organization's internal compliance process. This is a technical/compliance note, **not a substitute for legal advice**.

### 7.1. Information to collect from the vendor

| Question | What evidence is needed? |
| --- | --- |
| May it be used in production? | License and permitted scope for the release/build |
| Are updates free? | Public binary policy and update licensing |
| Is paid support available? | Contract, entitlement, SLA, and supported platforms list |
| When does support end? | Lifecycle/roadmap by JDK line and plan |
| Out of support, yet still allowed to run? | Separate license terms from receiving patches/incident support |

## 8. Verifying the exact JDK running on a host or container

A Java application may be built with a different JDK than the one running it. IDEs, CLI shells, CI runners, and container images may all point to different JDKs.

### 8.1. Diagnostic commands

```bash
java --version
java -version
javac -version
java -XshowSettings:properties -version
```

The output of `java --version`/`-version` usually shows feature version, build, runtime/VM, and distribution name. Do not expect an identical stdout string across all vendors; providers may print `OpenJDK`, `Corretto`, `Temurin`, `Zulu`, or custom build names.

In POSIX shells:

```bash
command -v java
command -v javac
```

In Windows PowerShell:

```powershell
Get-Command java
Get-Command javac
```

These commands identify **the actual executable found by the shell**. Also inspect `JAVA_HOME`, `PATH`, Gradle/Maven toolchains, and container base images. Do not rely solely on `JAVA_HOME` to guess the JDK when `PATH` or IDE settings point elsewhere.

### 8.2. Checking inside the application

```java
Runtime.Version running = Runtime.version();

String javaVersion = System.getProperty("java.version");
String runtimeVersion = System.getProperty("java.runtime.version");
String vendor = System.getProperty("java.vendor");
String vmVendor = System.getProperty("java.vm.vendor");
String javaHome = System.getProperty("java.home");
```

These lines belong **inside a method**; by themselves they produce no output. Record necessary values in internal diagnostics/health reports, and avoid exposing local paths or sensitive system details on public APIs.

**Read the meanings accurately:**

- `Runtime.version()`: current runtime version as a typed object.
- `java.version`/`java.runtime.version`: implementation/runtime version strings.
- `java.vendor`/`java.vm.vendor`: metadata published by the build, **not a live online check guaranteeing vendor support**.
- `java.home`: directory of the running runtime, useful when investigating multiple JDKs on one host.

Do not conclude "the running build has the latest patches" just because the feature and vendor match. Compare the **exact update/build** against release notes from **the exact vendor**.

### 8.3. Container images and base images are also in support scope

If the program runs inside a container:

- `java --version` executed **inside the container** reveals the workload's actual Java.
- Record the image tag **and digest**, OS packages, and architecture.
- Verify whether the image source continues to rebuild when security updates ship.
- Check EOL policies for both the runtime **and the OS inside the image**.
- If the image uses a `jlink`-created runtime, verify which modules are included; the version number alone does not list the module set.

Do not equate re-pulling a `25` tag with guaranteed fresh builds. Tags can be mutable, pinned to an old digest, or cached by an internal mirror.

## 9. Security updates: the right feature is not automatically safe

An LTS feature release such as `25` may have many update releases `25.0.1`, `25.0.2`, `25.0.5`, and so on. Knowing only "we run Java 25" does not tell you the patch level.

### 9.1. CPU/PSU cycles and out-of-cycle patches

Many vendors ship quarterly updates aligned with OpenJDK. Common terms include:

- **CPU (Critical Patch Update)**: scheduled update focusing on critical fixes, including security;
- **PSU (Patch Set Update)** in some ecosystems: a broader set of fixes or different update channel, depending on vendor policy;
- **Out-of-cycle / emergency patch**: may be released when an urgent issue requires immediate remediation.

**Do not infer actual patch contents across all vendors purely from CPU/PSU labels.** Check the corresponding advisories, release notes, and CVE/security matrices.

### 9.2. "Having support" does not apply patches automatically

Even with a vendor advertising LTS through 2033, an application can stay stuck on an old `25.0.1` build for quarters if operations does not upgrade.

A well-maintained system needs **both**:

1. A Java/binary line that **still has an active patch channel** from its vendor.
2. A process to **receive, test, approve, and deploy updates** on a schedule or risk-based trigger.

Do not delay patching critical vulnerabilities just because EOL is far away. Conversely, a high update number does not prove every risk has been eliminated.

### 9.3. Support at the OS/architecture level

A support table may cover `Java 25` generally yet drop support for a specific OS or architecture earlier. Consult the **support matrix for your exact OS, CPU, container base, and FIPS/security requirements** if applicable, rather than reading only the feature-release lifecycle table.

## 10. Choosing a JDK for a project: ask questions in the right order

A practical workflow:

**Step 1 — Identify feature needs.** Does the app need APIs from Java 17, 21, 25, or 27? Do frameworks, libraries, and toolchains impose minimum/maximum version requirements? Is using preview features acceptable?

**Step 2 — Identify the operational horizon.** Must the app run stably for 6 months, 2 years, or 5 years? A non-LTS feature release can fit experiments or teams planning six-month upgrades; it is unsuitable if the organization cannot sustain that pace.

**Step 3 — Choose an actual distribution.** Oracle JDK, Temurin, Corretto, Zulu, or another distribution with clear build provenance, support for your OS/architecture, and a matching update process?

**Step 4 — Review the exact vendor's roadmap.** Verify LTS/non-LTS status, update policy, EOL, and plan-specific support lifecycle. **Record the verification date**, since roadmaps can change.

**Step 5 — Review license/entitlement.** Are you licensed to use the binary and updates? Is an SLA contract required? Is support provided by a community project, vendor, OS provider, or contractor?

**Step 6 — Establish patch management.** Who monitors security advisories? How frequently are patches applied? How are regression testing and rollback handled? Are build, test, and runtime environments all in scope?

**Step 7 — Test in a production-equivalent environment.** Verify APIs, GC/tuning, container images, JNI/native libraries, TLS/certificates, and date/time or locale data if business logic relies on them, then record the actual binary used.

**Step 8 — Track the lifecycle.** Set review milestones ahead of EOL or free-support expiration. Do not wait until updates stop shipping to begin planning.

For products that do not strictly require brand-new features, a **current LTS JDK actively patched by a reliable vendor** is usually easier to manage; if you need the latest feature release, **plan for upgrades every six months** aligned with the vendor's support schedule.

## 11. `javac --release` and runtime compatibility are not a support policy

Java supports compiling toward a specific platform version:

```bash
javac --release 17 Example.java
```

The `--release 17` flag instructs `javac` to apply Java 17 source rules, target bytecode, and Java SE API surface. However, that does **not** mean:

- the application is actually running on JDK 17;
- the JDK 17 deployment target still receives vendor updates;
- all dependencies, native libraries, or third-party SDKs are compatible;
- the bytecode has been tested on every Java 17 distribution;
- the code is immune to runtime errors caused by differing security/TLS/time-zone configurations.

Similarly, `java --version` printing `25.0.5` does not prove the source code was compiled with JDK 25. **Build toolchain and runtime must be verified independently.**

Use an explicit build pipeline to control toolchain, `--release`, and dependency compatibility; use vendor roadmaps and security pipelines to govern **support lifecycles**. These are **two complementary dimensions**, not substitutes.

## 12. Standalone Java 17+ program: reading version strings properly

The following example **does not guess support** from version strings. It illustrates only what Java can verify through the `Runtime.Version` API.

Save the code in **`VersionSupportDemo.java`**:

```java
public class VersionSupportDemo {
    public static void main(String[] args) {
        Runtime.Version old = Runtime.Version.parse("10.0.2+13");
        Runtime.Version lts = Runtime.Version.parse("25.0.5+8-LTS");
        Runtime.Version feature = Runtime.Version.parse("27.0.1+9");
        Runtime.Version early = Runtime.Version.parse("27-ea+5");

        System.out.println("oldFeature=" + old.feature());
        System.out.println("oldInterim=" + old.interim());
        System.out.println("oldUpdate=" + old.update());
        System.out.println("oldPatch=" + old.patch());
        System.out.println("oldBuild=" + old.build().orElse(-1));

        System.out.println("ltsFeature=" + lts.feature());
        System.out.println("ltsUpdate=" + lts.update());
        System.out.println("ltsLabel=" + lts.optional().orElse("none"));

        System.out.println("featureUpdate=" + feature.update());
        System.out.println("featureNewerThanLts=" +
                (feature.compareTo(lts) > 0));
        System.out.println("earlyPre=" + early.pre().orElse("none"));
        System.out.println("earlyBuild=" + early.build().orElse(-1));

        Runtime.Version current = Runtime.version();
        String javaVendor = System.getProperty("java.vendor");
        System.out.println("runtimeFeatureAtLeast17=" +
                (current.feature() >= 17));
        System.out.println("vendorPropertyPresent=" +
                (javaVendor != null && !javaVendor.isBlank()));
    }
}
```

Compile and run on JDK 17 or newer:

```bash
javac --release 17 -encoding UTF-8 VersionSupportDemo.java
java VersionSupportDemo
```

**Program stdout on JDK 17+:**

```text
oldFeature=10
oldInterim=0
oldUpdate=2
oldPatch=0
oldBuild=13
ltsFeature=25
ltsUpdate=5
ltsLabel=LTS
featureUpdate=1
featureNewerThanLts=true
earlyPre=ea
earlyBuild=5
runtimeFeatureAtLeast17=true
vendorPropertyPresent=true
```

The lines from `oldFeature` through `earlyBuild` come from **sample version strings parsed by the program**, independent of the running Java version. `runtimeFeatureAtLeast17` and `vendorPropertyPresent` merely check that the real runtime meets the compilation/test conditions; those two lines **do not prove the JDK line is currently supported**.

### 12.1. Detailed explanation

1. `oldFeature=10` and `oldUpdate=2`: `10.0.2+13` belongs to feature 10, second update; `+13` is the build number, not a support end date.
2. `oldInterim=0`, `oldPatch=0`: when a component is absent or 0, the accessor returns 0.
3. `ltsFeature=25` and `ltsUpdate=5`: belongs to feature 25, update 5.
4. `ltsLabel=LTS`: `optional()` reads the marker present in the **illustrative string**; no Java SE API looks up a support schedule from it.
5. `featureNewerThanLts=true`: Java 27 is a higher version than Java 25, which does not mean "supported longer."
6. `earlyPre=ea`: `ea` is pre-release; not a default choice for production since it is not GA.
7. `vendorPropertyPresent=true` says only that the runtime publishes vendor metadata; to know the exact vendor and policy, check the binary and official sources.

**This example intentionally avoids printing `java.vendor` or `Runtime.version()` verbatim in the expected stdout**, because those values depend on the JDK in use. If you need a diagnostic report for a specific machine, use the commands in section 8 separately.

## 13. Scenarios for evaluating deployment choices

### Scenario A — Choosing between Java 27 feature release and Java 25 LTS

Suppose an application must operate for at least three years and requires no features exclusive to Java 27.

- **Java 27** offers a newer feature level and suits teams ready for a fast release cadence. Under 2026 roadmaps, several vendors maintain Java 27 only until early 2027.
- **Java 25 LTS** may be more appropriate for a multi-year maintenance plan if the selected vendor publishes updates and support covering the product's horizon.

The choice cannot be decided by `27 > 25` alone. Evaluate feature needs, distribution support lifecycle, licensing, OS/architecture, and upgrade costs.

### Scenario B — A security report says "Java 17 LTS"

That report is **incomplete**. You must add:

- exact `17.0.x+build`;
- exact distribution/vendor name;
- deployed OS/CPU and image/package;
- release notes and integrated CVE fixes;
- EOL schedule of **that distribution**, not Java 17 in general;
- the enterprise's actual support tier (if any).

A Java 17 LTS installation that has not been updated for a long time can still lack patches already released by its vendor.

### Scenario C — Legacy material requires Java 10

This comes up in many Java 10 learning projects. Practicing the concepts remains valuable, yet new production systems should not **by default** pin their runtime to Java 10, whose mainstream support ended years ago.

If code genuinely must stay Java 10 compatible, plan a migration to an actively updated JDK, verify dependencies, and test behavior. You can write academic exercises using Java 10 syntax on a newer JDK or configure `--release 10` if the JDK/toolchain still supports that target; **do not assume every new `javac` supports all historical releases indefinitely**.

The goal is **keeping applicable knowledge**, not recommending maintaining an unpatched runtime.

## 14. Checklist before approving a Java runtime

Use this checklist for change records or deployment reviews:

| Verification question | Expected evidence |
| --- | --- |
| What is the actual runtime? | `java --version` from the running host/container and build info |
| Which vendor/distribution? | Package name, source/repository or image digest, runtime metadata |
| Exact feature/update/patch/build? | `Runtime.version()`, `java.runtime.version`, release notes |
| LTS/non-LTS line per **vendor**? | Support page and policy verification date |
| When do patches/security support end? | Lifecycle/EOL and plan-specific notes |
| Is there a support SLA? | Contract, ticket channel, and incident responsibilities |
| Is the license appropriate? | License of the exact artifact and planned updates |
| Are OS/architecture supported? | Supported platforms matrix and OS status |
| Which patches are available/deployed? | Advisory/CVE matrix and current version |
| When is an upgrade needed? | Pre-EOL review milestone and patching process |

**Record the policy verification date.** Do not turn a static table in internal docs into a "source of truth" once a vendor updates its roadmap.

## 15. Common mistakes and misconceptions

**Misconception 1: "Java 27 is newer than Java 25, so it is supported longer."**  
False. The feature number indicates only the feature line; Java 25 LTS can be maintained by vendors for many years, while non-LTS Java 27 has a shorter schedule.

**Misconception 2: "Every vendor must support Java 25 until the exact same date."**  
False. Oracle, Amazon Corretto, Azul, and Temurin have distinct lifecycles and terms.

**Misconception 3: "A string with `-LTS` guarantees paid support."**  
False. `LTS` can be optional build metadata; support requires a contract and product-specific policy.

**Misconception 4: "Always upgrading to the highest update number is safe enough."**  
Insufficient. You must verify the vendor's actual update, advisories, OS support, and deployment workflow, not just compare numbers.

**Misconception 5: "Java SE 25, OpenJDK 25, Oracle JDK 25, and Corretto 25 are all names for the same product."**  
False. They represent different layers: specification, project/build, and distinct distributions.

**Misconception 6: "Oracle has indefinite Sustaining Support, so security updates are indefinite."**  
False. A support phase's name does not guarantee ongoing new patches. Read each phase's exact entitlements.

**Misconception 7: "Free Java always means a commercial SLA."**  
False. Usage licenses, update delivery channels, and SLAs are separate terms.

**Misconception 8: "`javac --release 17` guarantees the production runtime is the latest Java 17."**  
False. `--release` is a compilation target option; it does not check runtime binaries or support schedules.

**Misconception 9: "`java.vendor` returns the vendor name, so it verifies a support contract."**  
False. The system property is merely build metadata; it does not query entitlement status.

**Misconception 10: "If a JDK build can still be downloaded, it is still being patched."**  
False. Download availability and security maintenance are two separate questions.

**Misconception 11: "Java 10 is still worth learning, so Java 10 is still a good runtime for new production."**  
False. JEP 322 concepts remain useful, while Oracle's support schedule for Java 10 ended years ago.

## 16. Self-check questions

**Q1.** What does `25.0.5+8-LTS` tell you, and what does it not tell you?  
**Answer:** It tells you feature 25, interim 0, update 5, build 8, and optional metadata `LTS`. It does **not** tell you the EOL deadline, support contract, license terms, or vendor patch status relative to the latest build.

**Q2.** Java 27 has a higher feature number than Java 25. Is every Java 27 distribution better suited for a project that must run for 5 years?  
**Answer:** No. You must weigh API needs and distribution support schedules. Java 25 is an LTS line with long-term maintenance plans across vendors, whereas Java 27 is a non-LTS feature release.

**Q3.** Why cannot `Runtime.Version.compareTo` be used as a "longer support" comparison?  
**Answer:** It only compares two version strings under the numbering scheme, knowing nothing about vendor lifecycles or contracts.

**Q4.** Must an Oracle JDK and an Amazon Corretto build of Java 25 share the same EOL date?  
**Answer:** No. Each vendor publishes its own support roadmap.

**Q5.** Is `java -version` enough to conclude a JDK has the latest security patches?  
**Answer:** No. You must check the exact version/build against security-update release schedules and advisories from the exact distribution.

**Q6.** Can `Runtime.Version.optional().orElse("").contains("LTS")` be used to check support entitlement?  
**Answer:** No. `LTS` metadata is no substitute for verifying support policies and contractual entitlements.

**Q7.** If `javac --release 17` succeeds, do you still need to test on the actual deployment runtime?  
**Answer:** Yes. Dependencies, native libraries, security providers, container/OS configuration, and actual patches still apply.

**Q8.** Does "Eclipse Temurin has community support" mean your organization holds a commercial SLA from the Eclipse Foundation?  
**Answer:** No. Adoptium's site notes that the Eclipse Foundation does not directly provide commercial support; SLAs may come from other commercial entities.

**Q9.** If an Oracle table says "Sustaining Support: Indefinite," what else should you check?  
**Answer:** The specific entitlements of that phase, especially whether new security patches are still delivered.

**Q10.** Was Java 10 from 2018 an LTS release according to Oracle?  
**Answer:** No. It was a non-LTS feature release; knowledge of its version model remains valuable, while modern deployments require a properly maintained runtime under policy.

## 17. Key takeaways

1. **The Java version answers "which feature line/update/build is this?"; vendor policy answers "for whom, until when, and how is this distribution maintained, patched, and supported?"**
2. **JEP 322 / Java 10** introduced the `FEATURE.INTERIM.UPDATE.PATCH` model alongside the six-month release cadence; use `Runtime.Version` and `feature/interim/update/patch` instead of deprecated accessor names.
3. **LTS is a maintenance lifecycle commitment from an individual vendor**, not a Java data type, SLA certificate, or default license guarantee.
4. As of **11/2026**, Java **27** is the new feature line and Java **25** is the current LTS; EOL dates across Oracle, Corretto, Azul, and Temurin **are not necessarily the same**.
5. **Licensing, support, security patch levels, OS/architecture, and binary provenance** must be checked separately. An LTS line can still be running an outdated update.
6. Use `java --version`, `Runtime.version()`, and system properties to inspect the running runtime, while **consulting vendor roadmaps/advisories** to confirm update eligibility.
7. **Java 10 remains useful for learning** enduring concepts; do not treat an old runtime past official support as a default production choice.
8. When approving a Java runtime, record **version + build + vendor + OS/arch + binary source + usage rights + EOL date + patching plan**, rather than recording only `Java 25`.

## Official and current references

- **JEP 322 — Time-Based Release Versioning** (model since Java 10): https://openjdk.org/jeps/322
- **Oracle Java SE 27 Installation Guide — Version-String Format**: https://docs.oracle.com/en/java/javase/27/install/version-string-format.html
- **Java SE 27 API — `Runtime.Version`** (`feature`/`interim`/`update`/`patch`/`optional`): https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Runtime.Version.html
- **Oracle Java SE 27 Migration Guide — New Version-String Scheme**: https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html
- **Oracle Java SE Support Roadmap** (updated August 4, 2026; LTS/non-LTS and licensing): https://www.oracle.com/java/technologies/java-se-support-roadmap.html
- **Eclipse Adoptium — Temurin Support / Release Roadmap** (community support, build cadence, and commercial-support distinction): https://adoptium.net/support/
- **Amazon Corretto — FAQs / support calendar**: https://aws.amazon.com/corretto/faqs/
- **AWS — Amazon Corretto 27 now generally available**, announced September 17, 2026: https://aws.amazon.com/about-aws/whats-new/2026/09/amazon-corretto-27-generally-available/
- **Azul — Java Support Roadmap** (LTS/STS by product): https://www.azul.com/products/azul-support-roadmap/
- **Azul — Support Lifecycle**: https://docs.azul.com/core/support-lifecycle
- **Java SE Specifications** (distinguishing specifications per feature): https://docs.oracle.com/javase/specs/
