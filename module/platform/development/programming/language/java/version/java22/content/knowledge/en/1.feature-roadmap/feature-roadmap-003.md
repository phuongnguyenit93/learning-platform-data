# Role of Java 22 in Evolution History and Choosing a Still-Supported JDK

Java 22 is a milestone in Java's transition to a steady six-month feature release cadence. This release brought many improvements in language, libraries, tooling, and performance to the platform; some features stabilized right in Java 22, while several preview APIs continued to be finalized in Java 24 and Java 25.

However, Java 22 is a **non-LTS** release. At the time of writing, November 24, 2026, JDK 27 is the latest feature release, and JDK 25 is the latest LTS according to Oracle's roadmap. Therefore, Java 22's value today lies primarily in understanding the evolution of the platform and recognizing which features have matured; when choosing a JDK for a new system, base your decision on a version still supported by a vendor.

## 1. Where Does Java 22 Sit in Java's Release History?

Java 22 reached GA on March 19, 2024, after Java 21 and before Java 23. It is a feature release in the six-month release cycle. Each feature release may add language features, APIs, JVM improvements, or tools; updates within the same release line continue delivering bug fixes and security patches.

Since Java 9, version numbering also changed: the first version number is the feature release number. Thus, Java 22 is the platform/JDK version name, while a version like `25.0.5.1` indicates feature line 25 along with its corresponding update and patch levels.

| Version | GA Date | Role in Cycle |
| --- | --- | --- |
| Java 21 | September 2023 | LTS prior to Java 22 |
| Java 22 | March 2024 | Feature release, non-LTS |
| Java 23 | September 2024 | Feature release, non-LTS |
| Java 24 | March 2025 | Feature release, non-LTS |
| Java 25 | September 2025 | Latest LTS per Oracle's roadmap at time of writing |
| Java 26 | March 2026 | Feature release, non-LTS |
| Java 27 | September 2026 | Latest feature release at time of writing, non-LTS |
| Java 28 | Planned March 2027 | Planned release, subject to change |
| Java 29 | Planned September 2027 | Next planned LTS per Oracle's current schedule, subject to change |

This cycle enables Java to deliver improvements to developers regularly. Development teams can try new features in feature releases, while projects needing a stable lifecycle can choose an LTS line and receive updates over a longer period per their JDK vendor's commitment.

## 2. Java 22's Role in the Evolution of the Platform

Java 22 is not an LTS release intended as a long-term deployment baseline. It was an important transitional step: many new capabilities were introduced or continued in testing, and were then finalized in subsequent releases.

Some notable examples:

| Item Appearing in Java 22 | Progression After Java 22 | Significance Today |
| --- | --- | --- |
| Unnamed Variables & Patterns | Final right in Java 22 | Cleaner syntax when a variable or pattern component is unused |
| Foreign Function & Memory API | Final in Java 22 | Standard API for Java to call native code and access off-heap memory |
| Launch Multi-File Source-Code Programs | Final in Java 22 | Launcher runs source programs split across multiple files |
| Stream Gatherers | Preview in Java 22, final in Java 24 | Extends Stream with customizable intermediate transformations |
| Class-File API | Preview in Java 22, final in Java 24 | Standard API to read, generate, and transform class files |
| Scoped Values | Preview in Java 22, final in Java 25 | Pass immutable context data by execution scope |
| Flexible Constructor Bodies | Preview in Java 22, final in Java 25 | Allows validating or normalizing data before the superclass constructor call |
| Compact Source Files & Instance Main Methods | Preview in Java 22, final in Java 25 | Reduces boilerplate syntax needed for small Java programs and introductory lessons |

These examples highlight two things to distinguish when reading Java documentation:

- A feature introduced in Java 22 does not mean every later Java version keeps it in preview status. Several features have become final APIs or syntax in newer versions.
- Source code using preview APIs or preview language features must be evaluated against the exact JDK version. When a feature is finalized, API signatures, usage rules, or how the feature is enabled may differ from the initial preview.

Therefore, learning about Java 22 remains useful for understanding how features evolved and why modern APIs are designed as they are today. When writing new applications, use the final version of a feature on a still-supported JDK rather than keeping an application on JDK 22 merely because the feature was introduced there.

## 3. How Do Feature Releases, Update Releases, and LTS Differ?

### 3.1. Feature Release

A feature release is a new platform version, such as Java 22, 23, 24, or 25. A feature release can add or change APIs, language syntax, JVM behavior, and tools. Consequently, upgrading between two feature releases requires compatibility checks, even though Java strongly prioritizes maintaining compatibility.

### 3.2. Update Release

An update release is an update within the same feature release line, typically containing bug fixes, stability improvements, and security patches. For example, `25.0.5` still belongs to the Java 25 line. When operating in production, monitor and install appropriate security updates instead of installing an initial JDK build and leaving it unchanged for a long time.

Under Java's version string convention, the first four components mean:

| Component | Meaning | Example in `25.0.5.1` |
| --- | --- | --- |
| FEATURE | Feature release line | `25` |
| INTERIM | Compatible interim release | `0` |
| UPDATE | Compatible update level | `5` |
| PATCH | Emergency patch | `1` |

Do not compare JDK builds solely by vendor name or shortened version string. Check the feature version, update level, build number, and distribution source.

### 3.3. LTS — Long-Term Support

LTS is a support lifecycle label announced by a JDK vendor for certain release lines. This label helps organizations plan long-term operations, but it does not automatically guarantee that every Java distribution has the same update duration, support level, or terms of use.

OpenJDK provides the foundation and source code for Java releases; Oracle, Eclipse Adoptium, Amazon, Azul, Microsoft, Red Hat, and other vendors may ship JDK builds with their own update and support policies. Thus, when stating that a Java version is still supported, specify **which distribution**, **which vendor**, **which type of support**, and **which end-of-support date**.

## 4. JDK Lines to Consider Today

The table below uses the **Oracle Java SE commercial support roadmap** as a concrete example. These dates are not universal support commitments across all OpenJDK distributions. End dates may also be adjusted under vendor policies and contracts.

| JDK | Oracle Classification | Published Oracle Support Milestones | How to Consider |
| --- | --- | --- | --- |
| 25 | Latest LTS | Premier Support through September 2030; Extended Support through September 2033 | Worthwhile default choice for new projects needing a long lifecycle |
| 21 | LTS | Premier Support through September 2028; Extended Support through September 2031 | Suitable when frameworks or existing systems need more time before moving to Java 25 |
| 17 | LTS | Premier Support ended September 2026; Extended Support through September 2029 | Should only be continued for existing systems if the vendor still commits to support; an upgrade plan is needed |
| 27 | Latest Non-LTS | Premier Support through March 2027 per current Oracle roadmap | Use when testing new features and the team accepts a short upgrade cadence |
| 22 | Non-LTS | Oracle Premier Support ended September 2024 | Should not be chosen as a new production baseline today |

Oracle designated Java 25 as the latest LTS and plans Java 29 as the next LTS in September 2027. This is Oracle's schedule; LTS designations and support timelines may differ across other vendors. For Java 17, distinguish between Premier Support having ended and Extended Support still being on the roadmap: these two support tiers are not equivalent.

The Premier Support and Extended Support milestones in the table are commercial support entitlements for Oracle customers meeting the corresponding support criteria. They do not automatically apply to everyone downloading or using a JDK. Licensing terms permitting software usage and entitlement to commercial support are two separate matters to verify.

### 4.1. Choosing Java 25 for New Systems Needing a Long Lifecycle

Java 25 is a sensible choice for starting a new project if frameworks, libraries, build plugins, monitoring agents, and deployment environments already support it. It is the latest LTS line according to Oracle at the time of writing, with a longer published support window than regular feature releases.

Before locking in Java 25, confirm that:

- Frameworks officially support Java 25 and have suitable releases for the system.
- Libraries, annotation processors, Maven/Gradle plugins, code analysis tools, and runtime agents are compatible.
- Container images, application servers, cloud platforms, and monitoring systems have compatible builds.
- The JDK vendor has a security patch schedule and support level meeting operational requirements.

### 4.2. Keeping Java 21 When Transition Time Is Needed

Java 21 remains an LTS line with Oracle Premier Support through September 2028. This can be an appropriate option if an existing application is already stable on Java 21 while some dependencies or frameworks are not yet ready for Java 25.

If choosing Java 21, set a clear timeframe to re-evaluate Java 25, track updates, and verify vendor support terms. Never treat staying on a major version as an excuse to skip security updates.

### 4.3. Continuing Java 17 Requires an Upgrade Plan

Java 17 is still an LTS line, but under Oracle's roadmap, Premier Support ended in September 2026. Extended Support is published through September 2029. This means the support service tier has changed; organizations need to review actual entitlements, costs, and patch types received under their contracts.

For systems currently running Java 17, plan an evaluation of Java 21 or Java 25, check frameworks and dependencies, and then upgrade through staging environments. Do not interpret the LTS label as a guarantee that a JDK line will always receive the same free support level from every vendor.

### 4.4. Using Java 27 When Accepting a Fast Update Cadence

Java 27 is the latest feature release at the time of writing, suitable for development teams wanting access to recent improvements and capable of testing and releasing upgrades frequently. Under Oracle, it is non-LTS and its current Premier Support ends in March 2027.

Choose a feature release for production only when the organization has a regular JDK update workflow, performs its own compatibility testing, and has verified the vendor's support policy. If the requirement is maintaining a stable version for multiple years, prefer an LTS line.

## 5. How to Evaluate Whether a JDK Is Truly Still Supported

Before adopting a JDK in a project, answer the following questions:

1. **Who provides the JDK build?** Specify the vendor name and distribution name; a single Java feature version can have multiple binary distributions.
2. **Which release build is being used?** Record the feature version, update version, build number, and OS architecture.
3. **Does the vendor still release security updates?** Check the official support roadmap or update schedule page.
4. **What is the support model?** Distinguish community support, public updates, Premier Support, Extended Support, and contract-based support.
5. **When is an upgrade required?** Document the end-of-updates date, end-of-support date, and planned target version.
6. **Are the terms of use suitable?** Check the license for the exact distribution, version, deployment purpose, and application distribution model.

Note that being able to download an old JDK build does not prove it still receives security patches. Likewise, a JDK being able to run an application does not mean frameworks, cloud providers, or operations teams still support that configuration.

## 6. Process for Choosing and Upgrading a Project's JDK

### Step 1. Lock In Lifecycle Goals

Determine whether the system requires long-term stability or frequent feature updates. For production business systems with multi-year operating cycles, an LTS is usually best. For libraries, tools, or products capable of frequent upgrades, a feature release can be tried if vendor support and test pipelines are strong enough.

### Step 2. Check Compatibility Before Switching JDKs

Read the compatibility matrices of frameworks, libraries, and build tools. Inspect sensitive areas such as reflection, access to JDK internal APIs, JNI/FFM, agents, bytecode instrumentation, plugins, and JVM flags. Each JDK's release notes list changes that may affect compatibility.

When evaluating an upgrade, distinguish three layers of compatibility:

- **Source compatibility**: whether existing source code still compiles.
- **Binary compatibility**: whether compiled class files still link and load.
- **Behavioral compatibility**: whether the program preserves expected runtime behavior.

A project may compile cleanly yet still exhibit runtime behavioral changes. Therefore, integration tests, performance tests, and testing in production-like environments remain essential.

### Step 3. Pin the Version in the Build Environment

Do not let developer machines, CI, and production pick different JDKs implicitly. Declare toolchains or JDK configurations explicitly in Maven/Gradle, CI pipelines, and container images. When building with a newer JDK while needing bytecode compatible with an older version, use the `--release` option:

```bash
# Identify the JDK currently in use
java --version
javac --version

# Compile targeting the APIs, language, and bytecode of Java 25
javac --release 25 -d out src/Main.java
```

`--release` restricts the Java APIs that source code may use to the target version. It does not replace choosing an appropriate runtime JDK at deployment. For example, if an application must run on Java 21, the build target must be Java 21 and the runtime environment must satisfy that version.

### Step 4. Test and Roll Out in a Controlled Manner

Run unit tests, integration tests, startup checks, load tests, and tests covering paths that use reflection or native code. Deploy first to staging or a small group of instances, monitoring logs, errors, memory, response times, and CPU usage before expanding.

### Step 5. Maintain Updates

After selecting a JDK, establish a schedule to check update releases and security patches. Follow vendor advisories, apply patches within the same feature line as appropriate, run regression tests, and record deployed versions. When a major version approaches end of support, begin evaluating the next version early enough to avoid rushed upgrades.

## 7. Recommendations by Scenario

| Scenario | Recommended Direction |
| --- | --- |
| Starting a new backend project needing long-term operation | Prefer JDK 25 LTS if frameworks and dependencies are compatible |
| Application running stably on Java 21 | Continue updating within the 21 line and plan migration to 25 |
| Application running on Java 17 | Check the vendor's current support policy and plan migration to 21 or 25 |
| Wanting to try the latest improvements | Use JDK 27 in dev/test environments; deploy only if accepting a short upgrade cadence with suitable support |
| Currently using Java 22 | Evaluate upgrading to a still-supported line; do not stay on Java 22 merely because the project used a feature introduced in this version |

## 8. Conclusion on the Role of Java 22

Java 22 is an important feature release in Java's six-month release cadence. It introduced capabilities that became stable foundations while providing a preview environment for several APIs and syntax features to be finalized in Java 24 and Java 25.

Today, Java 22 should be studied to understand the platform's evolution and the features that matured from this stage. When choosing a JDK for development or operations, prioritize an LTS line still receiving vendor update commitments, verify full-ecosystem compatibility, and keep security patches up to date. Per the Oracle roadmap referenced in this article, Java 25 is the latest LTS; Java 21 still has Premier Support, while Java 22 has passed Oracle's Premier Support window.

## 9. References

- [JDK 22 Release Notes — Oracle](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html)
- [The Arrival of Java 22 — Oracle](https://blogs.oracle.com/java/the-arrival-of-java-22)
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html)
- [JDK 27 Release Notes — Oracle](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [JDK 27.0.1.1 Release Notes — Oracle, 17 November 2026](https://www.oracle.com/java/technologies/javase/27-0-1-1-relnotes.html)
- [The Arrival of Java 27 — Oracle](https://blogs.oracle.com/java/the-arrival-of-java-27)
- [Runtime.Version — Java SE 27 API Specification](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Runtime.Version.html)
- [JEP 322 — Time-Based Release Versioning](https://openjdk.org/jeps/322)
