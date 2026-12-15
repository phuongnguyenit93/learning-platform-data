# Reading JDK Versions, Build Numbers, and Vendor Support Policies

When inspecting a Java environment, knowing only that a machine runs "Java 27" is not enough. You need to identify the exact update release, build number, the vendor that packaged the JDK, and how long they continue to provide patches. These details help cross-reference bugs, download the right artifact, and plan safe updates.

This article uses JDK 27 as an example and uses November 27, 2026 as the reference date. Release and support schedules may change; when applying this to live systems, re-check the official page of the distribution you use.

## 1. Distinguishing Java Version, Distribution, and Build Number

A JDK installation carries several layers of information:

- **Platform version (feature release):** for example, Java 27. This is the Java SE version that the JDK implements.
- **Distribution:** the JDK package built, tested, and released by a vendor, such as Oracle JDK or Eclipse Temurin. Distributions may be built from the same OpenJDK source code yet have different release schedules, packaging, platform support, and support policies.
- **Update version:** indicates which bug fixes, security updates, and patches the JDK has received.
- **Build number:** identifies a specific build of the JDK package. Two builds can share the same version number while having different build numbers.
- **Support policy:** defines how long the vendor continues releasing updates, the type of support provided, and the conditions for receiving support.

Therefore, two machines both reporting Java 27 are not necessarily running the same JDK build. When documenting an environment, record the vendor name, full version string, and build number.

## 2. Checking Which JDK Is in Use

Run the following commands in a terminal:

```shell
java -version
javac -version
java -XshowSettings:properties -version
```

`java -version` prints the version of the runtime found via `PATH` for the `java` command. `javac -version` prints the version of the compiler found for `javac`. The two commands may point to different installations if the machine has multiple JDKs or an inconsistent `PATH` configuration.

The command `java -XshowSettings:properties -version` prints the runtime's system properties. Focus on these keys:

| System property | Meaning when inspecting an environment |
| --- | --- |
| `java.version` | Version string of the running Java Runtime Environment. Can be parsed into `Runtime.Version` to read individual components. |
| `java.version.date` | Release date of the runtime version, in `YYYY-MM-DD` format. |
| `java.vendor` | Vendor of the Java Runtime Environment. |
| `java.vendor.version` | Vendor-specific version string; this property may not be provided. |
| `java.vm.vendor` | Vendor of the Java Virtual Machine implementation. |
| `java.vm.name` | Name of the JVM implementation. |
| `java.vm.version` | Version of the JVM implementation. |
| `java.specification.version` | Feature version of the Java specification implemented by the runtime, for example `27`. |
| `java.home` | Installation directory of the runtime used by the process. |

`java.vendor` and `java.vm.vendor` answer closely related questions but are not synonymous: one describes the runtime vendor, while the other describes the JVM implementation vendor. `java.vendor.version` is optional, so its absence should not be treated as an error.

To find out which executable the terminal is picking up, check the resolved paths:

```powershell
# Windows PowerShell
Get-Command java -All
Get-Command javac -All
```

```shell
# Linux or macOS
command -v java
command -v javac
```

An IDE, Gradle, Maven, container, or running service may be configured to use a different JDK than the current terminal. When investigating a specific application, check the version inside that process itself or in the launcher's runtime configuration; terminal output only confirms the JDK that the terminal resolves.

## 3. Reading the Version String Structure

For JDK 10 and later, the version string follows this structure:

```text
FEATURE.INTERIM.UPDATE.PATCH
```

| Component | Interpretation |
| --- | --- |
| `FEATURE` | Feature-release counter, incremented on each feature release. Java 27 has the value `27`. |
| `INTERIM` | Interim-release counter. Under the current six-month release model, this value is `0`; the component is reserved for potential future use. |
| `UPDATE` | Update-release counter, used for compatible updates that fix security vulnerabilities, regressions, and bugs. |
| `PATCH` | Emergency-patch counter, used when an emergency patch must be released for a critical issue. |

Trailing `0` components are omitted. For example, `27.0.1` already represents feature `27`, interim `0`, update `1`, patch `0`; it does not need to be written as `27.0.1.0`.

### Example: `27.0.1.1+4`

Oracle published the full version string `27.0.1.1+4` for JDK 27.0.1.1 released on November 17, 2026. It can be read as follows:

| Part | Value | Meaning |
| --- | --- | --- |
| Feature | `27` | Java 27 release family. |
| Interim | `0` | No separate interim release in the current cycle. |
| Update | `1` | First update release of the 27 family. |
| Patch | `1` | Emergency patch component with value 1. |
| Build | `4` after the `+` sign | Build number of the released version. |

The `+` sign separates the build number from the version number. Thus, `27.0.1.1` and `27.0.1.1+4` are not two different feature releases: the leading part is the version number, and `+4` identifies the build. The build number increments across promoted builds and resets when any version number component changes.

Version strings can also include pre-release information and additional build metadata. For example, the suffix `-ea` denotes an Early Access build under development; a build carrying a pre-release indicator should not be treated as a stable GA release. Additional vendor-supplied metadata may also differ across distributions.

Do not split version strings manually under the assumption that every dot-separated segment means the same thing. Java provides the `Runtime.Version` API to parse and compare versions according to platform rules.

### Reading the Version Programmatically

`Runtime.version()` returns the version of the runtime executing the program. The methods `feature()`, `interim()`, `update()`, `patch()`, and `build()` retrieve each component:

```java
Runtime.Version version = Runtime.version();

System.out.println("Full version: " + version);
System.out.println("Feature: " + version.feature());
System.out.println("Interim: " + version.interim());
System.out.println("Update: " + version.update());
System.out.println("Patch: " + version.patch());
System.out.println("Build: " + version.build().orElse(-1));
System.out.println("Pre-release: " + version.pre().orElse("GA"));

System.out.println("Vendor: " + System.getProperty("java.vendor"));
System.out.println("Vendor version: "
        + System.getProperty("java.vendor.version", "not provided"));
System.out.println("VM vendor: " + System.getProperty("java.vm.vendor"));
System.out.println("VM version: " + System.getProperty("java.vm.version"));
System.out.println("Java home: " + System.getProperty("java.home"));
```

The value `-1` in the example above is simply a placeholder indicating that the runtime did not provide a build number. In real code, you can handle the `Optional<Integer>` returned by `build()` directly.

When writing new code, use `feature()`, `interim()`, and `update()` with their current meanings. The `major()`, `minor()`, and `security()` methods on `Runtime.Version` have been deprecated since Java 10 because the old names no longer accurately describe the components in the time-based release model.

## 4. Identifying the Distribution and Build

Do not rely solely on the text `OpenJDK` or the number `27` to determine the origin of a JDK. Combine these signals:

1. Read `java.vendor`, `java.vendor.version`, `java.vm.vendor`, and `java.vm.name` from the runtime.
2. Read the full version and build string from `java -version` or `Runtime.version()`.
3. Inspect `java.home` to see which directory the running runtime comes from.
4. Cross-check against the vendor's official release page, including package name, operating system, CPU architecture, and download checksums when verifying the installation source.

Vendors may build from the same OpenJDK release line yet publish binaries at different times, add custom identifiers, or provide builds for different operating systems and architectures. Consequently, do not assume Oracle JDK's build number matches every other distribution's build number, nor use one vendor's version string to infer the patch status of another vendor.

## 5. Reading a Vendor's Support Policy

**LTS is a vendor's support commitment for a release line, not a guarantee that every JDK carrying the same version number has the same support duration.** When reading a roadmap, distinguish at least the following concepts:

- **LTS (Long-Term Support):** a release line maintained by a vendor over a longer period, typically with multiple scheduled update cycles.
- **Non-LTS:** a release line with a shorter maintenance window. Once a new feature release appears, the previous non-LTS line may quickly be superseded.
- **Community support:** users report issues through the community or project; resolution generally follows the project's development and release process.
- **Commercial support:** support under a contract, which may include SLAs, advisory services, patches, or backports depending on the service provider's terms.
- **End of Availability / End of Support Life:** milestones when a vendor stops providing new binaries or stops maintaining a release line. Read the roadmap's own definitions, as these two milestones may not be identical.

### Example Policies as of November 27, 2026

| Vendor | Java 27 Status | Support Notes to Keep in Mind |
| --- | --- | --- |
| Oracle | Java 27 is non-LTS. Oracle lists GA in September 2026 and Premier Support until March 2027; the roadmap lists no Extended Support for this line. Java 25 is Oracle's latest LTS at the time of lookup. | Premier/Extended dates in Oracle's table apply to commercially supported Oracle JDK releases for Oracle Customers. Oracle treats prior non-LTS releases as superseded when a new feature release arrives. License usage rights and commercial support entitlements must be verified separately. |
| Eclipse Adoptium (Eclipse Temurin) | The current release table lists Temurin 27 with its latest November 2026 release as `jdk-27.0.1.1+4`, and the next release projected for January 2027. Java 27 is not marked LTS in the table; Java 25 is marked LTS. | Adoptium provides community support for its released binaries; Eclipse does not directly sell commercial support services. Those needing an SLA can find commercial providers on Adoptium's published list. Adoptium commits to supporting LTS lines for at least four years. |

The two rows in the table illustrate why you must read the roadmap of the exact vendor you use. Oracle's Premier Support date does not automatically apply to Temurin; Adoptium's LTS commitment does not grant commercial support entitlements from Oracle. Dates on roadmaps can be updated, so revisit the official source before making operational decisions.

Usage licensing, public update availability, and SLA-backed support entitlement are separate concerns. A JDK binary may be free to download, but that does not automatically mean the vendor provides free commercial support for production systems.

### How to Read a Roadmap

When evaluating a JDK line for a system, answer these questions in order:

1. Does the vendor mark this exact version line as LTS?
2. What are the GA date, the latest update release date, and the end-of-updates milestone?
3. Does the vendor still release security patches for that line? Is the update cadence monthly, quarterly, or on a custom schedule?
4. Is support community-based or commercial? What SLAs, response times, backported patches, and platform scopes apply?
5. Which license terms and entitlements apply to your organization's usage?
6. Do the system's frameworks, libraries, operating systems, CPU architectures, and deployment tools support that JDK line?

Do not infer support duration solely from the word `LTS` or from the version number. Record the vendor name, lookup date, and roadmap link so operators can re-verify later.

## 6. Putting Java 27 in Release Context

Java uses a six-month feature-release cadence. JDK 27 reached GA on September 15, 2026. As of November 27, 2026, Oracle's release notes record JDK 27.0.1.1 released on November 17, 2026 with the full string `27.0.1.1+4`.

According to the Oracle roadmap updated on October 20, 2026:

- Java 27 is non-LTS; Oracle Premier Support is scheduled to end in March 2027, with no Extended Support listed in the roadmap table.
- Java 25 is Oracle's latest LTS, with Premier Support until September 2030 and Extended Support until September 2033.
- Oracle projects Java 29 as the next LTS in September 2027; this is the published plan at the time of lookup and is subject to change.

This means JDK 27 is well suited when a project needs new feature releases and accepts a short upgrade cycle. For systems requiring long maintenance windows, evaluate an LTS line that your vendor commits to supporting, and check application and infrastructure compatibility before choosing a version.

## 7. Verification Checklist Before Adopting a JDK

A short verification workflow can be applied to developer workstations, servers, and containers:

1. Run `java -version` and `javac -version` to confirm the runtime and compiler.
2. Run `java -XshowSettings:properties -version` to record the vendor, vendor version, VM vendor, VM version, version date, and `java.home`.
3. Verify the executable paths and JDK settings of the IDE, build tool, service, or container running the application.
4. Compare the full version string and build number against the security baseline/release notes of that exact vendor.
5. Cross-check the release line against the support roadmap, license, and required commercial support coverage.
6. Record the findings along with the inspection date; schedule a review before the end-of-support date or at each security update cycle.

A minimal inventory record should look like this:

| Field | Example |
| --- | --- |
| Feature release | `27` |
| Full version | `27.0.1.1` |
| Build | `4` |
| Vendor | Actual value read from `java.vendor` |
| VM vendor | Actual value read from `java.vm.vendor` |
| Version date | Actual value read from `java.version.date` |
| Java home | Actual value read from `java.home` |
| LTS / non-LTS | Per the vendor's roadmap |
| Supported until | Date per the exact vendor's roadmap |
| Verification source | Links to release notes and support roadmap |

With these fields captured, the development team can identify the exact running environment, compare two builds, verify patch status, and time upgrades based on actual support commitments.

## Official References

- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html) — JDK 27.0.1.1+4 version and build, release dates, and security baselines.
- [Version-String Format for JDK 27](https://docs.oracle.com/en/java/javase/27/install/version-string-format.html) — meaning of the feature, interim, update, and patch components.
- [Runtime.Version API (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Runtime.Version.html) — parsing version strings, build numbers, and current methods.
- [System class (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#getProperties()) — definitions of system properties for version, vendor, and runtime.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — Oracle's LTS/non-LTS classification and support timelines.
- [Eclipse Temurin Support](https://adoptium.net/support) — community support, commercial support, and Temurin release roadmap.
