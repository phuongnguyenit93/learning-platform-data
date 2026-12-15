# Java Release-Calendar Versioning — The Time-Based Release Model (Java 10+)

## 1. Why understand the version model?

Java no longer has just "a new release whenever a major feature is finished." Starting from Java 9–10, the JDK ecosystem moved to a **predictable release cadence** (*time-based release model*), in which a **feature release** is scheduled roughly **every six months**, typically in March and September.

For developers, DBAs, DevOps engineers, and product teams, this change directly affects:

- **When** a new JDK release reaches General Availability (*GA*).
- **How to read version numbers**: for example, `10`, `10.0.2`, `25.0.1+8-LTS`, and `27.0.1` carry different meanings.
- **Distinguishing feature updates from security/bug-fix updates**.
- **Choosing between LTS and non-LTS** based on the vendor's support policy rather than merely chasing the "latest number."
- **Setting compilation and runtime targets** for applications, containers, and CI/CD pipelines.
- **Verifying the actual Java** running in production using `java --version`, `javac --version`, and the `Runtime.version()` API.
- **Tracking support lifecycles**, applying patches, and evaluating compatibility when upgrading.

This lesson belongs to the parent topic **Version Model**, associated with **Java 10**: JEP 322 (*Time-Based Release Versioning*) was implemented in Java 10 and defines the modern version-number structure. The model principles, APIs, and JDK selection workflow presented here **are still used in Java today**; deploying an old JDK whose community support has ended merely to follow the lesson is not recommended.

### One sentence to remember

**Feature releases arrive on an approximately six-month cadence; update releases patch a branch; LTS is a vendor's long-term support policy; a version number indicates the branch and update level, without by itself guaranteeing a support duration or compatibility.**

## 2. Feature release schedule: March and September

Under the current model, JDK **feature releases** typically reach GA around **mid-March and mid-September**. Each feature cycle increments the **FEATURE** counter by one, regardless of how many major features that release contains.

A few historical and current milestones to anchor the cycle:

| JDK feature release | GA milestone | Significance in the model |
| --- | --- | --- |
| **Java 10** | 2018-03-20 | March feature release; JEP 322 describes the time-based version structure |
| **Java 11** | 2018-09-25 | Next feature release roughly six months later; LTS release on Oracle's roadmap |
| **Java 17** | 2021-09-14 | Another LTS milestone on the September schedule |
| **Java 21** | 2023-09-19 | September LTS milestone |
| **Java 25** | 2025-09-16 | September LTS milestone; as of 2026-11-07 still the latest LTS release according to Oracle |
| **Java 26** | 2026-03-17 | March feature release, non-LTS |
| **Java 27** | 2026-09-15 | September feature release, non-LTS; **the latest GA feature release as of 2026-11-07** |
| **Java 28** | Planned 03/2027 | Future schedule, **not yet released** as of the date above |
| **Java 29** | Planned 09/2027 | Oracle plans this as the next LTS milestone; schedules are subject to adjustment |

Historical dates and 2026 status are cross-checked against [Oracle JDK 27 release announcement](https://www.oracle.com/news/announcement/oracle-releases-java-27-and-strengthens-post-quantum-cryptography-support-2026-09-15/), [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html), and [JDK release timeline](https://ops.java/releases/). **A planned schedule is not an available release**; check the official release page when updating documentation or planning future deployments.

### "Time-based" does not mean "every feature finishes on time"

When a release cycle arrives, a feature that has not yet met the appropriate quality/configuration criteria can be deferred to a later cycle. As a result, the release schedule **does not have to wait for every feature in a large group to be completed**.

The key point is that **the FEATURE number increments per release**, rather than getting a new "major" number only when a special feature appears. A feature release may bring changes to libraries, the runtime, performance, security behavior, preview/incubator features, or tooling. You cannot deduce "JDK 27 definitely contains feature X" solely from the number 27; you must read the release notes/JEPs for that release.

### GA, EA, and update are three different states

- **EA (*Early Access*)**: a build for testing and feedback prior to GA; do not treat it as a stable production release without an explicit acceptance policy.
- **GA (*General Availability*)**: the official general release of a feature release.
- **Update**: an update version for an already released branch intended to fix bugs/security issues and issues within the branch's policy.

A build with `-ea` in its version string must be distinguished from a GA release; comparing only the FEATURE number hides this difference.

## 3. "Six months" does not mean support lasts only six months for every release

There are **two independent schedules**:

1. **Feature release schedule:** roughly every six months, from Java 10 to the present.
2. **Update and support schedule:** differs by LTS/non-LTS branch and by vendor/distribution, contract, and patch-delivery policy.

A non-LTS release is usually superseded by the next feature release in Oracle's main release line after about six months; that **does not mean** an LTS release also stops receiving patches right after six months. Vendors may continue maintaining LTS branches for many years.

For example, Java 25 LTS continues to be published by Oracle with a long-term support schedule even after Java 26 and then Java 27 were released after it. Do not read "largest FEATURE" as "the release that should be used for all production systems."

**LTS (*Long-Term Support*) is a support/distribution commitment**, not a Java keyword or a JVM capability guaranteed by the language. Different JDK vendors can have different schedules and terms. Check the roadmap of **the exact vendor you use**, not just general Java overview blogs.

## 4. JEP 322 and the modern version number format

JEP 322 defines the first four components of a version number:

```text
$FEATURE.$INTERIM.$UPDATE.$PATCH
```

This is a **component model**; not all four numbers always appear. A version number **has no trailing zeros**: trailing components equal to 0 are omitted. If a middle component is 0 while a later component is non-zero, the middle 0 must still be kept.

| Component | Role under JEP 322 | Example |
| --- | --- | --- |
| `FEATURE` | Feature release counter, incremented on each scheduled cycle | `25`, `26`, `27` |
| `INTERIM` | Reserved for interim releases with compatible changes under the model; on the normal six-month cadence **it is 0** | Second number of `27.0.1` is `0` |
| `UPDATE` | Update release counter: security fixes, regressions, production bugs | The `1` in `27.0.1` |
| `PATCH` | Emergency patch counter when a critical issue must be fixed outside the normal cycle | A non-zero fourth component may appear |

Examples:

```text
27        -> FEATURE=27, INTERIM=0, UPDATE=0, PATCH=0
27.0.1    -> FEATURE=27, INTERIM=0, UPDATE=1, PATCH=0
25.0.2    -> FEATURE=25, INTERIM=0, UPDATE=2, PATCH=0
```

Warning: **`27.0.1` is not feature release 27.1**. It is the first update release on the feature 27 branch under the scheme. Likewise, `25.0.2` does not necessarily contain new APIs in the sense of feature release 26.

Do not attach generic semantic-versioning labels like "major.minor.patch" to the JDK's four components and infer compatibility from them. JEP 322 itself defines the meaning of these components.

## 5. Trailing-zero omission rules and extended components

The versions below illustrate **omitting trailing zeros**:

```text
10         // not 10.0.0.0
10.0.1     // INTERIM=0 must be kept so UPDATE=1 stays in the right position
25.0.2     // PATCH=0 is omitted
```

If there are vendor-specific versions, **the fifth component onward** is reserved for consumers or implementors of the JDK codebase to mark their own patch levels.

For example, a vendor may provide a version number with more than four elements such as:

```text
27.0.1.0.3
```

Under the JEP 322 structure:

- `FEATURE=27`
- `INTERIM=0`
- `UPDATE=1`
- `PATCH=0`
- The fifth component `3` is **implementor-specific additional information**, not automatically the standard fourth PATCH component.

Do not assign a universal meaning to every extended component across all vendors. When you need to process it, use `Runtime.Version` or the official documentation of the distribution you are running.

Some Oracle release notes may publish specific versions with 5 components; application code should still read via the API rather than splitting on dots and assuming there are always exactly four fields.

### Compare versions numerically, not as strings

Direct comparison:

```java
"10.0.9".compareTo("10.0.10")
```

can produce the **wrong** order because it compares character by character: `"9"` and `"10"` are not interpreted as integers as intended.

Use the API:

```java
Runtime.Version v9 = Runtime.Version.parse("10.0.9");
Runtime.Version v10 = Runtime.Version.parse("10.0.10");

boolean newer = v9.compareTo(v10) < 0;
```

This uses Java's version comparison rules rather than lexical ordering. In production code, you should clarify whether you want to compare the **version number**, **pre-release**, **build**, or **vendor optional data**, because full version strings and update-selection policies can be more complex than a single comparison.

## 6. Update releases and the patching schedule

After a feature release, **update** releases are typically issued on a schedule roughly **every three months**. With the six-month model, feature releases fall in March and September, while major security update cycles are usually aligned with **January, April, July, and October**.

Under JEP 322's model:

- One month after a feature release, the first update usually appears: for example, Java 10 released in March 2018, followed by `10.0.1` in April 2018.
- Subsequent updates on the corresponding branch increment `UPDATE`, such as `10.0.2`.
- On an LTS line, the maintained branch may continue receiving many updates over the years according to the vendor's policy.
- An emergency release (*out-of-band patch*) may appear outside the schedule when an exceptional issue must be addressed.

Do not confuse the concepts:

| Release type | Primary purpose | Number change |
| --- | --- | --- |
| **Feature** | Accumulate language/API/runtime changes on the cadence | Increments `FEATURE` |
| **Update** | Security patches, regressions, and bug fixes | Increments `UPDATE` on the branch |
| **Emergency patch** | Patch an exceptional urgent issue | May increment `PATCH` |
| **Vendor-specific patch** | Implementor-specific fix | May add numeric version components from the fifth position onward |

**An incremented VERSION number is not a guarantee of the number of bugs fixed or the safety of a deployment.** You still need to read the exact vendor's advisories and release notes, check relevant CVEs/configurations, and test the application.

### Do not deduce the exact version from a release date

Scheduled dates on the calendar can be shifted or supplemented by out-of-cycle updates. There are also vendor-specific fixes that different JDK distributions name differently. Therefore, the calendar helps with **planning**, but during deployment you must verify the **specific artifact/build** published by the registry or vendor.

## 7. Version string: pre-release, build, and optional information

The **version number** is only part of the full **version string**. JEP 322 describes these forms:

```text
$VNUM(-$PRE)?+$BUILD(-$OPT)?
$VNUM-$PRE(-$OPT)?
$VNUM(+- $OPT)?    // Only illustrates the position of the optional part.
```

To avoid confusion with regex syntax, a few *valid real-world* examples illustrate this:

```text
10
10.0.2
11-ea+13
25.0.1+8-LTS
27.0.1
```

Meaning:

- `11-ea+13`: feature 11, pre-release label `ea`, build 13.
- `25.0.1+8-LTS`: feature 25, update 1, build 8, and the optional field reads `LTS` (an example of a valid version string).
- `27.0.1`: only a version number; contains no build/optional information in the parsed string.
- Information after `+` usually relates to build or optional metadata and must not be interpreted as a new feature.
- The `-ea` (early access) marker does not mean the build is GA.

**String length, build labels, and optional data depend on the distribution.** JEP 322 allows optional information in the version string; do not build a parser solely around `-` and `+` and assume every vendor prints the same format.

### LTS is not a fifth number

A string containing `-LTS` is a hint that an implementor may include in the version information. Maintenance choices and patch entitlement still depend on the vendor's support policy. Therefore, **do not write logic like "only when `java --version` contains `LTS` is this release an LTS."**

LTS classification for operational purposes should be based on the public roadmap/contract with the vendor you use. In Java SE, there is no standard API like `isLongTermSupported()` that confirms maintenance duration across all JDK distributions.

## 8. LTS milestones worth knowing right now

As of **2026-11-07**, according to the Oracle Java SE Support Roadmap:

- Java **8, 11, 17, 21, 25** belong to the lines designated as LTS by Oracle.
- Java **25 LTS** (09/2025) is the most recent LTS line that has reached GA.
- Java **27** (2026-09-15) is the most recent feature release that has reached GA, but it belongs to a **non-LTS** line.
- Java **29** is only a **planned LTS** milestone for September 2027, not yet an available GA release.

Do not interpret "Java 8 is LTS" as meaning every Java 8 binary is still safe or receives free patches for every purpose from every vendor. **LTS is a support policy category, not a guarantee for every build/license.**

For a new product, evaluating a vendor-supported LTS branch usually makes sense when fewer feature upgrades and a stable update strategy are needed. For applications wanting to leverage new features, a non-LTS branch can be chosen, provided you accept a **feature-upgrade schedule of roughly every six months**.

Do not claim that every LTS always has a fixed 5- or 10-year lifecycle: the number of years and type of support depend on the vendor, version, license, and support tier.

## 9. Distinguishing Java SE, JDK, runtime, distribution, and LTS

A statement like "the application runs Java 25" is **not enough operational information**.

| Concept | Meaning | Example questions to verify |
| --- | --- | --- |
| **Java SE specification** | Platform/language/library specification | Which Java SE feature APIs does the app use? |
| **JDK feature version** | Release branch, e.g., 25/27 | Which feature JDK is being used? |
| **JDK update/build** | Specific patch within the branch | Has it received the appropriate security updates? |
| **Distribution/vendor** | Binary provider and support policy | Oracle, Temurin, Corretto, or another provider? |
| **LTS/non-LTS** | Long-term support or short cycle per vendor | Until when does the contract/support roadmap apply? |
| **Build toolchain** | JDK used to compile/package | Does CI match production? |
| **Application runtime** | The JVM actually running the process | Which `java` binary does the image/container/service use? |

**The feature release name does not identify the running JVM build**, and the version string does not by itself state commercial support levels.

An application can be compiled with a newer JDK while targeting an older compatibility level; conversely, a service running an older JDK feature release may be maintained by a vendor under contract. Choosing a runtime must consider at least: compatibility, updates/security, dependencies, deployment environment, and support policy.

Do not reduce evaluating an LTS release to an "absolute right/wrong" judgment without considering the project's release-cadence goals.

## 10. Checking the actual version on a machine and in a container

Before upgrading or debugging differing behavior, **measure the actual version** rather than relying on folder names or lines in documentation config.

Common commands:

```bash
java --version
javac --version
```

Sample output may include vendor name, version, release date, build, and runtime/VM information. Exact contents depend on the distribution, so **do not treat one machine's stdout as the standard for every JDK**.

Check **both commands**: in some environments, `java` runs from a different runtime than `javac` on `PATH`. If using containers, run the commands **inside the actual image/container**, not just on your laptop.

Additional environment-specific checks:

```bash
java -XshowSettings:properties -version
```

This command helps inspect property information such as `java.home`, runtime version, and JVM configuration. Output can be long and contain machine paths, so avoid pasting it verbatim into public logs unnecessarily.

For build tools, check the **Gradle/Maven toolchain**, compiler fork, runtime used for unit tests, and actual deployment runtime. "JDK 25 in the IDE" does not prove that the pipeline or production runs JDK 25.

### Library or framework versions are a separate matter

Do not infer the version of Spring Boot, JUnit, Maven, or build plugins from `java --version`. You must inspect artifact dependencies and their separate compatibility matrices. The JDK feature number is **one axis** among many version axes in a product.

## 11. Using Runtime.version() and Runtime.Version from Java 10+

If you need to inspect the runtime from Java code, use the strongly typed API:

```java
Runtime.Version current = Runtime.version();

int feature = current.feature();
int interim = current.interim();
int update = current.update();
int patch = current.patch();
```

`Runtime.version()` provides the version of the currently running runtime. The `Runtime.Version` API has existed since Java 9, and the accessors `feature()`, `interim()`, `update()`, and `patch()` were introduced under JEP 322 in Java 10.

More to read:

- `current.pre()`: `Optional<String>` describing the pre-release label, if present.
- `current.build()`: `Optional<Integer>` describing the build number, if present.
- `current.optional()`: implementor-dependent optional information, if present.
- `current.version()`: the numeric version components.
- `Runtime.Version.parse(text)`: creates a version object from a valid string.
- `compareTo(...)`: compares according to Java's version rules, not string order.

### Do not check versions by manual string comparison

Wrong:

```java
// Only string comparison, not numeric version comparison:
boolean newer = "10.0.10".compareTo("10.0.9") > 0;
```

Better:

```java
Runtime.Version a = Runtime.Version.parse("10.0.10");
Runtime.Version b = Runtime.Version.parse("10.0.9");

boolean newer = a.compareTo(b) > 0;
```

**Also do not use a single version comparison to claim a feature is available everywhere**: preview/removed APIs, platform differences, flags, and distributions can all affect availability. When executing a specific feature, verify feature flags/API availability according to the contract that feature requires.

## 12. Complete Java 10 example: parsing structured version strings

Create **`ReleaseCalendarVersionDemo.java`**:

```java
import java.lang.Runtime;
import java.util.List;

public final class ReleaseCalendarVersionDemo {
    static void inspect(String input) {
        Runtime.Version v = Runtime.Version.parse(input);
        System.out.println(input
                + " -> feature=" + v.feature()
                + ", interim=" + v.interim()
                + ", update=" + v.update()
                + ", patch=" + v.patch()
                + ", pre=" + v.pre().orElse("none")
                + ", build=" + v.build().map(Object::toString).orElse("none")
                + ", optional=" + v.optional().orElse("none"));
    }

    public static void main(String[] args) {
        inspect("10");
        inspect("10.0.2");
        inspect("11-ea+13");
        inspect("25.0.1+8-LTS");
        inspect("27.0.1");

        Runtime.Version older = Runtime.Version.parse("25.0.1+8");
        Runtime.Version newer = Runtime.Version.parse("25.0.2+1");
        System.out.println("updateAscending=" + (older.compareTo(newer) < 0));

        Runtime.Version feature10 = Runtime.Version.parse("10");
        Runtime.Version feature11 = Runtime.Version.parse("11");
        System.out.println("featureAscending=" + (feature10.compareTo(feature11) < 0));

        Runtime.Version current = Runtime.version();
        System.out.println("runtimeFeaturePositive=" + (current.feature() >= 10));
        System.out.println("runtimeVersionFromAPI=" + current);
        System.out.println("javaSpecVersion="
                + System.getProperty("java.specification.version"));
    }
}
```

Compile and run with a JDK that supports the Java 10 target:

```bash
javac --release 10 ReleaseCalendarVersionDemo.java
java ReleaseCalendarVersionDemo
```

**Fixed output lines verified by running the program:**

```text
10 -> feature=10, interim=0, update=0, patch=0, pre=none, build=none, optional=none
10.0.2 -> feature=10, interim=0, update=2, patch=0, pre=none, build=none, optional=none
11-ea+13 -> feature=11, interim=0, update=0, patch=0, pre=ea, build=13, optional=none
25.0.1+8-LTS -> feature=25, interim=0, update=1, patch=0, pre=none, build=8, optional=LTS
27.0.1 -> feature=27, interim=0, update=1, patch=0, pre=none, build=none, optional=none
updateAscending=true
featureAscending=true
```

**Runtime-dependent portion**, in the tested execution environment (JDK 24.0.2):

```text
runtimeFeaturePositive=true
runtimeVersionFromAPI=24.0.2+12
javaSpecVersion=24
```

Understand accurately:

1. The five `inspect` lines are **parsed from test strings** and do not depend on whether the actual runtime is Java 24, 25, or 27. They **do not mean** the machine has all those JDK versions installed.
2. `Runtime.Version.parse("11-ea+13")` parses a **simulated early-access string**; it does not prove the machine is running a preview build.
3. `25.0.1+8-LTS` in the example only shows that *optional metadata* has the value `LTS` in the supplied string; it does not prove this build has a specific support contract.
4. `updateAscending=true` and `featureAscending=true` show that `Runtime.Version.compareTo` understands version numeric ordering.
5. `runtimeVersionFromAPI` reflects **the real JVM running the process**; it will differ if you run the same program in another container/JDK.
6. `javaSpecVersion` is a property of the current runtime, not a list of available JDKs.
7. On a JDK older than the feature required by the program, calling a nonexistent API will not succeed. The example uses accessors from Java 10 to fit the module version.

**Do not use the `runtimeFeaturePositive` output as a standalone Java 10 test:** this line is just a simple boolean for the experiment environment and cannot replace thorough API and policy checks.

If a product wants to log environment info for operational support, logs can include `Runtime.version()`, vendor metadata, and build ID; there is no need to log personal data/secrets to diagnose versions.

## 13. Can an older runtime run code compiled with a newer JDK?

Three concepts are very easy to confuse:

1. **JDK used to compile**: the installation in the build environment.
2. **Java language/API target**: the language and API level the application is allowed to use.
3. **Actual JVM**: the runtime that will load and execute the classes.

Example:

```bash
javac --release 10 ReleaseCalendarVersionDemo.java
```

`--release 10` (if the JDK compiler in use still supports this target) instructs the compiler to restrict **syntax, class file version, and public Java SE APIs** to the Java 10 level. This is a safer choice than using only `-source 10 -target 10` when you want to avoid accidentally referencing newer APIs.

However, `--release 10` **does not turn the current runtime into JDK 10** and **does not prove that all behavioral bugs on Java 10 have been tested**. To be sure an application runs on a target JVM, you must run the test suite on the target runtime or a managed compatible environment.

A newer JDK may **drop support for very old targets** in `javac`, depending on the compiler version. Do not hard-code that every future JDK will support `--release 10` forever; check `javac --help` and your build toolchain policy.

### Why does class-file version matter?

A class compiled at a newer target level cannot be loaded on an older JVM, throwing `UnsupportedClassVersionError`. Conversely, a compatible class-file target does not guarantee the application will run if a dynamically used Java SE API, a native library, or a runtime feature is missing.

A pipeline can verify:

- The `--release` target is explicitly set.
- The build agent uses the expected compiler.
- Unit/integration tests run on the target production JDK.
- The container image pins the right JDK/patch version.
- If supporting multiple JDKs, use a test matrix across the supported branches.

**Conclusion:** Calendar versioning helps you know the upgrade schedule, but **it does not replace binary/API compatibility testing**.

## 14. A feature release does not mean every JEP has become a stable feature

Each feature release may include:

- Features that have been finalized/standardized;
- **Preview features**, which must be enabled with appropriate flags in supporting releases;
- **Incubator modules/APIs**, which may change as they evolve;
- Runtime, performance, security, and API changes, as well as features slated for future removal.

Do not take "a JEP appeared in release 27" as proof that the feature is stable, enabled by default, or will keep the exact same signature across every subsequent release. You must read **the JEP's status in the release notes themselves**.

The six-month release schedule allows unready features to move to a later cycle. Preview/incubator mechanisms exist for experimentation and feedback, but should not be baked into product requirements without clearly defining their lifecycle/compatibility level and build/run flags.

In organizations requiring stability guarantees, using an LTS branch still does not eliminate the need to read deprecations, removals, and behavioral changes at each feature upgrade.

## 15. Choosing LTS vs. non-LTS in a real project

There is no single fixed answer for every system. Use the following factors to decide:

| Need | Choice direction | What to verify |
| --- | --- | --- |
| Production app needing long-term support and infrequent feature upgrades | Consider an LTS branch actively maintained by a vendor | Roadmap, license, patch cadence, dependency compatibility |
| Team wants new features early and has strong CI | May use non-LTS | Plan to upgrade roughly every six months, API testing |
| Service with many dependencies/native libraries | Prefer a JDK supported by all critical components | SDKs, agents, DB drivers, OS images, observability |
| Organization running multiple JVMs | Establish a supported-JDK matrix | Both feature version and update/build |
| App needing consistent security patches | Use a distribution with a reliable update cadence | Update/advisory schedule, date patches were deployed |
| System that cannot upgrade features quickly | Choose a long-term supported branch | Do not confuse "no feature upgrades" with "no security updates" |

A pragmatic policy:

1. Choose a **JDK distribution/vendor** with an appropriate support level.
2. Choose a **feature branch** based on stability, LTS status, and required features.
3. Pin/record the **update and build** in artifacts/images or corresponding management mechanisms.
4. Apply security/fix updates per policy rather than waiting for feature-upgrade days.
5. Rehearse upgrades before GA on EA builds **if resources and safe conditions permit**, but do not ship EA to production unless policy allows it.
6. Use a CI matrix and test performance, encoding, TLS, JVM flags, GC, and dependencies during feature upgrades.
7. Document release info in operational runbooks and check end-of-support dates from the vendor.

### Is Java 10 an appropriate runtime for starting a new project?

Java 10 is hugely important **for understanding the version model**, but it is a **2018 non-LTS feature release** and has long been superseded in primary support cycles. This Java 10 lesson uses concepts introduced in Java 10; **installing Java 10 as a new production runtime is not recommended** in 2026.

If a new project chooses Java 25 LTS or a current vendor-supported non-LTS branch, most of the version-model APIs presented here still work.

## 16. Common mistakes about release cadence and versions

**Mistake 1 — "Java's number only changes when there is a breakthrough feature."** False. `FEATURE` increments on the release schedule, not by the count of major features.

**Mistake 2 — "Java 27 means the year 2027."** False. `27` is the feature version counter; Java 27 reached GA in **2026**.

**Mistake 3 — "Java 27 is the newest, so we should always use Java 27."** False. You must consider LTS, vendor support, security updates, dependencies, and operational policy.

**Mistake 4 — "Java 25 LTS stopped receiving updates when Java 26 came out."** False according to Oracle's published support roadmap; LTS continues on its own update schedule per vendor policy.

**Mistake 5 — "`27.0.1` has Java 27.1 features."** False. The `1` is in the `UPDATE` position, after `INTERIM=0`.

**Mistake 6 — "Every version has four numbers."** False. Trailing zeros are usually omitted; some strings contain only `FEATURE`, and implementor-specific components may be added.

**Mistake 7 — "The build number after + is the PATCH number."** False. `+8` is the build component in the version string, not `PATCH=8`.

**Mistake 8 — "Having LTS in the output guarantees a maintenance contract, and lacking LTS means no long-term support."** Inaccurate. LTS depends on vendor policy, not solely on an optional string.

**Mistake 9 — "`java --version` on my laptop tells me what production runs."** False. You must check the runtime **inside the actual service/container/host**.

**Mistake 10 — "`javac --release 10` means the program runs on JDK 10."** False. It is a compilation target, not a change to the executing JVM.

**Mistake 11 — "Just upgrade feature releases without testing the application."** False. Behavior, dependencies/native agents, reflection, JVM flags, or APIs may change. Testing is required.

**Mistake 12 — "Updates always arrive exactly every three months, no need to read advisories."** False. There is a common cadence, but out-of-cycle patches and schedule changes occur; follow release notes.

**Mistake 13 — "`Runtime.Version.parse` automatically reports the installed JDK."** False. It only parses the supplied string; `Runtime.version()` reflects the current runtime.

**Mistake 14 — "Comparing versions with `String.compareTo` is enough."** False. Lexical ordering is not equivalent to numeric/version ordering.

**Mistake 15 — "A preview feature in a feature release is already a stable API."** False. You must check its JEP status and enablement/compatibility requirements.

## 17. Operations and code review checklist

- [ ] Distinguished **feature release** (six-month cadence) from **update/patch release**.
- [ ] Identified versions using the `FEATURE.INTERIM.UPDATE.PATCH` structure, not as generic semantic versioning.
- [ ] Did not infer `FEATURE` from the calendar year or vice versa.
- [ ] Distinguished EA/GA and build/optional information.
- [ ] If choosing LTS, read the policy of the **exact JDK vendor/distribution**.
- [ ] If choosing non-LTS, established a feature-upgrade plan for the shorter lifecycle.
- [ ] Checked the runtime in production with `java --version` / `Runtime.version()`, not only locally.
- [ ] Verified compiler and `javac --release` target if compatibility must be preserved.
- [ ] Avoided direct string comparison for versions; used `Runtime.Version` when handling JDK versions in Java.
- [ ] Preview/incubator JEPs are used only with policy approval and full tests.
- [ ] Security updates are tracked on the vendor's schedule, not only on new feature GA dates.
- [ ] CI/CD has a test matrix of actually supported versions, including different distributions if required by the product.
- [ ] Deployments pin/update reproducible artifacts with clear build identity.
- [ ] When upgrading JDKs, tested libraries, toolchain, TLS, encoding, GC, and application startup.
- [ ] Documentation records the reference date for "latest/LTS" claims to avoid turning 2026 status into a permanent assertion.

## 18. Self-check questions with answers

**Q1.** Why are Java 10 and Java 11 only about six months apart?

**Answer:** The time-based release model schedules feature releases roughly every six months, usually in March and September. `FEATURE` increments each cycle rather than waiting for a large set of features to complete.

**Q2.** Does `27.0.1` mean "Java 27 feature 0, patch 1"?

**Answer:** No. Under JEP 322: FEATURE=27, INTERIM=0, UPDATE=1, PATCH=0. The 1 is in the update position.

**Q3.** Why isn't `25.0.2` written as `25.0.2.0`?

**Answer:** Trailing zero components are omitted under the version-number rules. PATCH=0 is implied.

**Q4.** What does `11-ea+13` tell you?

**Answer:** Feature=11, pre-release=ea, build=13. It is an example version string; it does not prove the machine is running JDK 11.

**Q5.** Java 27 reached GA in September 2026; does Java 25 LTS automatically lose vendor support?

**Answer:** No. LTS branches have their own update/support lifecycles per vendor. Feature GA schedules and support schedules are two separate things.

**Q6.** Why shouldn't you pick a production JDK simply by choosing the highest FEATURE number?

**Answer:** You must consider LTS status, vendor support/licensing, security updates, dependency compatibility, operations, and feature-upgrade capacity. "Newest" does not replace all selection criteria.

**Q7.** Does `Runtime.Version.parse("27.0.1")` tell you the program is running Java 27?

**Answer:** No. That method only parses the supplied string. Use `Runtime.version()` or `java --version` on the running JVM to inspect the actual runtime.

**Q8.** Why shouldn't you compare `"10.0.9"` and `"10.0.10"` with `String.compareTo`?

**Answer:** Character-by-character string comparison does not compare version components numerically; use `Runtime.Version.parse(...).compareTo(...)`.

**Q9.** Is `+8` in `25.0.1+8-LTS` equal to PATCH=8 or build=8?

**Answer:** It is **build=8**. PATCH remains 0 because there is no non-zero PATCH component in VNUM.

**Q10.** Is LTS a boolean-returning API on the JVM?

**Answer:** No. It is a vendor/distribution support designation; optional `-LTS` may appear in the version string, but it does not replace a support contract.

**Q11.** Does `javac --release 10` guarantee code will run properly on a feature-10 JVM?

**Answer:** Not yet. It restricts the language/API/class-file target when supported by the compiler; you still need to run tests on the target runtime and check dependencies and configuration.

**Q12.** How do the feature schedule and update schedule generally differ?

**Answer:** Features arrive roughly every six months, while updates/security patches are usually quarterly and may include out-of-cycle releases. You must check vendor announcements.

**Q13.** As of 2026-11-07, what are the latest GA release and the latest Oracle LTS release?

**Answer:** JDK 27, GA on 2026-09-15, is the latest feature release; JDK 25, GA in September 2025, is the latest LTS line on Oracle's roadmap at this time.

**Q14.** If a feature is introduced in a JDK feature release as a preview, should it be treated as a stable API?

**Answer:** No. You must check the JEP status, enablement flags, and compatibility rules before incorporating it into production contracts.

## 19. Official documentation and how to keep knowledge current

1. [OpenJDK — JEP 322: Time-Based Release Versioning](https://openjdk.org/jeps/322): feature/interim/update/patch model and version strings.
2. [Oracle — Version-String Format](https://docs.oracle.com/en/java/javase/23/install/version-string-format.html): how to read version numbers in the six-month model; trailing-zero omission rules.
3. [Java SE — Runtime.Version](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.Version.html): `feature()`, `interim()`, `update()`, `patch()`, `pre()`, `build()`, and `parse()`.
4. [Java SE — Runtime.version()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#version()): querying the current runtime version.
5. [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): LTS/non-LTS branches and support timelines (varies by vendor).
6. [Oracle — Java 27 GA announcement, 15/09/2026](https://www.oracle.com/news/announcement/oracle-releases-java-27-and-strengthens-post-quantum-cryptography-support-2026-09-15/): example of the latest GA feature release at the time of writing.
7. [OpenJDK — JDK Releases](https://jdk.java.net/): GA/early-access builds and JDK information from OpenJDK.
8. [Oracle — Java Platform, Standard Edition Documentation](https://docs.oracle.com/en/java/javase/): documentation and release notes for the platform version in use.

**Update note:** The "latest" milestones in this lesson were verified **as of 2026-11-07**. When reading or reusing this material after that date, re-check **GA JDKs, support schedules, and vendor policies**; the JEP 322 model and usage of the `Runtime.Version` API remain foundational knowledge in active use.

**Conclusion:** Java 10 marks the time-based version model clarified in JEP 322: **features advance on an approximately six-month cadence**, **updates/patches** are managed separately, and **LTS** belongs to the vendor's support strategy. Properly understanding `FEATURE.INTERIM.UPDATE.PATCH`, build metadata, and the actual runtime helps you select a JDK, roll out patches, and build a test matrix on a sound basis — rather than relying on the gut feeling that "a bigger number is always better."
