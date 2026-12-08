# Library Vulnerability Control and Upgrade Policies in Maven

## 1. The problem: using a dependency means inheriting its risks

A Java application rarely contains only code written by its own team. Maven resolves dependencies by artifact coordinates and POMs, including libraries pulled **transitively** by direct dependencies. For example:

~~~text
my-service
├── org.apache.commons:commons-lang3:3.17.0       [direct compile]
├── org.example:integration-adapter:2.0.0          [direct runtime]
│   ├── org.example:network-client:4.0.0           [transitive runtime]
│   └── org.example:serialization-core:1.5.0      [transitive runtime]
└── org.junit.jupiter:junit-jupiter:5.11.4         [direct test]
~~~

This is an **example dependency structure diagram**, not the actual dependency tree of `commons-lang3` or a scanned report. A CVE disclosed in `network-client` can affect the application even though the application's `pom.xml` never mentions that artifact directly.

"No direct dependency has a CVE" **does not mean safe**; conversely, "the scanner reported a CVE" **is not enough to prove** the vulnerable code path is used and exploitable. You must examine the resolved graph, actual version, deployment scope, affected versions, and exploitation preconditions.

**Lesson objectives:** learn how to detect and govern risks from Maven libraries; configure alerts and quality gates in CI; triage, upgrade, and test; avoid hiding CVEs with uncontrolled suppressions; and follow scheduled and emergency upgrade policies.

This lesson uses Maven 3.9.x, JDK 17+, and Java 17 examples. Security scanning plugins rely on online data or an NVD cache and can fail due to infrastructure issues rather than a flaw in the Java project. These distinctions will be noted explicitly.

## 2. Distinguishing four layers of risk

| Layer | Examples | How to check |
| --- | --- | --- |
| **Project dependencies** | Libraries used at compile/runtime/test. | Maven dependency tree, SCA, SBOM, published POMs. |
| **Build plugins/extensions** | Compiler, Surefire, Codegen, Enforcer, Site, Maven plugins and plugin dependencies themselves. | Pin plugin versions, scanners supporting plugin classpaths, update advisories, CI review. |
| **JDK/base image/OS/native code** | JDK runtime, container OpenSSL, Linux packages, JNI shared libraries. | Image/host scanners, JDK vendor advisories, SBOMs beyond Maven. |
| **Build/distribution supply chain** | Altered repositories, dependency confusion, forged signatures, republished artifacts. | Repo allowlists, checksums/signatures/provenance, immutable releases, credentials. |

Maven Dependency-Check analyzes what falls within the plugin's scope and parameters: **it does not turn itself into a complete scanner for the kernel, OS packages, runtime image, infrastructure, or external services**.

In a Dockerized Java service, scanning Maven libraries while ignoring the JDK and OS image still leaves independent vulnerabilities unaddressed. A sound dependency policy requires a unified inventory spanning application dependencies and the base runtime.

## 3. Concepts: CVE, CVSS, CPE, PURL, CWE, KEV, and EPSS

- **CVE (Common Vulnerabilities and Exposures):** identifier for a publicly disclosed vulnerability, e.g., `CVE-YYYY-NNNN` as an *identifier format*, not a specific CVE in this lesson.
- **CVSS (Common Vulnerability Scoring System):** a standardized way to quantify technical severity; it does not indicate whether exploitation is possible in your application.
- **CPE (Common Platform Enumeration):** product/vendor identifier used by some datasets and scanners. Mapping Maven GAV → CPE can be imprecise, producing false positives or false negatives.
- **PURL (Package URL):** ecosystem-aware package identifier, e.g., `pkg:maven/org.apache.commons/commons-lang3@3.17.0`. PURLs help match advisories to exact Maven coordinates more accurately.
- **CWE:** software weakness category; helps explain the bug class and remediation pattern, not artifact versions.
- **CISA KEV:** CISA's catalog of vulnerabilities observed as exploited in the wild; a strong prioritization signal when applicable to your stack.
- **EPSS:** statistical estimate of exploitation probability; complements CVSS, never replaces testing or triage.

**Key triage questions:** Is this GAV/version **actually affected** according to the maintainer advisory? Where does the vulnerable code sit on execution paths? Can untrusted users control inputs? Are mitigations already present? Is a fixed release available? Is the service publicly exposed? Is there KEV/active exploitation?

Do not treat "high CVSS" as the final verdict, though CVSS thresholds are useful as an **initial automated alert gate**, followed by contextual review.

## 4. Resolved version vs. version written in the POM

Maven does not simply collect every `<version>` tag and place all artifact versions onto the classpath. It:

1. Reads direct dependencies.
2. Reads dependency POMs to expand the transitive graph.
3. Applies scopes, `optional`, exclusions, BOMs, and `dependencyManagement`.
4. Resolves version conflicts via mediation and management.
5. Places the winning artifacts onto compile/runtime/test classpaths.

Therefore, a security inventory must rely on the **resolved dependency graph**, not merely grepping `<dependencies>` in the source POM.

A conflict example:

~~~text
service
├── library-A:1.0.0
│   └── parser-core:1.2.0
└── library-B:1.0.0
    └── parser-core:2.0.0
~~~

Maven 3 applies the **nearest definition** rule with declaration-order tie-breaking when no version management governs it. Scanners and security teams must know which `parser-core` **version is actually resolved**. Seeing `1.2.0` in `library-A`'s POM does not guarantee the service runs that version at runtime.

Use `mvn dependency:tree`, `dependencyManagement`/effective POMs, and resolution-based SBOMs. When using Shade or fat JARs, also inspect the **actual binary**, as dependency metadata may not fully reflect embedded or relocated classes.

## 5. Scope determines context, not whether a vulnerability matters

| Maven scope | Typical role | How to evaluate |
| --- | --- | --- |
| `compile` | Compile and usually runtime; transitive per rules. | Check production exploitability and API usage. |
| `runtime` | Needed at runtime, not necessarily at compile time. | High priority if the service runtime is exposed. |
| `provided` | Needed at compile/test, provided at runtime by container/platform. | Check the actual version in the container/app server; do not ignore. |
| `test` | Test tooling and module test runtime. | Do not dismiss completely: can impact CI, secrets, and test infrastructure. |
| `system` | Machine-specific local library path, poorly portable. | Avoid in production; inventory separately. |
| `import` | Only for `type=pom` BOMs in `dependencyManagement`. | Verify BOM versions/availability and the effective graph. |

For instance, if CI has a test dependency vulnerable to code execution when parsing untrusted data, **CI secrets** are still at risk even though that artifact never ships to production runtime. Policy can tier priority and quality gates by scope and threat model, **never equating "test-only = safe"**.

OWASP Dependency-Check provides parameters such as `skipTestScope` and `scanPlugins`; per plugin 13.x documentation, `skipTestScope` defaults to true and `scanPlugins` defaults to false. To inspect those areas, configure them intentionally or use complementary tools.

## 6. Dependency risk vs. security advisory vs. actual exploit

An SCA report typically provides:

~~~text
Component/GAV: org.example:parser-core:1.2.0
Advisory/CVE:  [an identifier verified by a trusted source]
Severity:      per advisory/CVSS
Affected:      version range
Fixed:         patched version per vendor, if available
Evidence:      how the scanner matched the component
Paths:         service -> library-A -> parser-core
~~~

The block above is a **sample report structure**, not a real finding or verified CVE data.

Fields vary across NVD, GitHub Security Advisories, OSV, Sonatype, and maintainer advisories. A package name resembling another product can trigger a wrong CPE match. If the scanner shows a package/namespace/version mismatch with the advisory, **do not automatically mark it affected**.

Conversely, having no published CVE **does not prove** a dependency is vulnerability-free: zero-days, undisclosed issues, or incomplete scanner data can all occur. Maintain updates and defense in depth alongside SCA.

## 7. Lifecycle workflow for dependency security control

A practical workflow for an application team:

~~~text
Accurate inventory (tree/SBOM/lock policy)
                 |
                 v
Updated advisory feeds + automated scanning
                 |
                 v
Triage affected component, exploitability, exposure
                 |
            +----+----+
            |         |
       True positive  False positive
            |         |
         Remediate   Suppress with evidence,
         or mitigate owner, ticket, expiry, and review
            |
            v
Upgrade version / swap library / patch / config mitigation
            |
            v
Test compile + unit + integration + regression + performance
            |
            v
Re-scan, verify dependency tree and release artifacts
            |
            v
CI gate, approval, deploy, ongoing advisory monitoring
~~~

Every finding requires an **owner, priority, due date or approved exception**, status, and evidence. Do not turn scanning into "an HTML report nobody reads".

A solid baseline includes: scanning every pull request touching POM/BOM/lock files, periodic scans on builds because new CVEs emerge even when code is static, and urgent tracking for advisories with active exploitation.

## 8. Tools in the Maven ecosystem and their roles

| Tool | What it provides | Limitations |
| --- | --- | --- |
| Maven Dependency Plugin `dependency:tree` | Resolved direct/transitive graph, scopes/versions. | Not a CVE scanner. |
| OWASP Dependency-Check Maven Plugin | Matches dependencies against advisory data, generates HTML/JSON/SARIF/... reports, supports CVSS gates. | Can produce false positives/negatives; requires fresh online/cached data. |
| MojoHaus Versions Maven Plugin | Discovers newer versions of dependencies, plugins, properties, and assists POM updates. | Does not verify new versions are secure or compatible. |
| Maven Enforcer Plugin | Rule-based policies: `bannedDependencies`, `requireUpperBoundDeps`, convergence, no snapshots... | Not a CVE database; rules must be explicitly configured. |
| CycloneDX Maven Plugin | Exports SBOM listing components/dependencies for archiving/scanning in other tools. | An SBOM does not block CVEs without pairing a scanner/policy. |
| Repository manager (Artifactory/Nexus/... if used) | Access control, caching, policy/metadata/quarantine. | Depends on license/config; does not replace application risk evaluation. |
| OS/container scanner | Identifies JDK, native libs, base image packages. | Does not replace the Maven resolved graph. |

The example project below uses **Maven Dependency/Versions/Enforcer/CycloneDX/OWASP Dependency-Check** while separating normal builds from security scans requiring NVD data. Do not force every local `mvn test` across all apps to bear the cost of downloading CVE feeds.

## 9. Runnable Java 17 example: project protected by Maven policies

Create the project tree:

~~~text
secure-greeting-demo/
├── pom.xml
└── src/
    ├── main/java/org/example/security/
    │   ├── GreetingService.java
    │   └── Main.java
    └── test/java/org/example/security/
        └── GreetingServiceTest.java
~~~

The example uses **one real library dependency**:

~~~text
org.apache.commons:commons-lang3:3.17.0
~~~

Version `3.17.0` is purely a **configuration baseline to demonstrate commands**, with no claim that it is the latest release or immune to CVEs on any given date. Teams must check current advisories/releases at build time and change the baseline if policy requires.

`GreetingService` uses `StringUtils` from commons-lang3 so the dependency is genuinely exercised. JUnit Jupiter `5.11.4` is for tests only. Plugin versions are pinned; libraries are not silently upgraded just by running Maven.

The `security-audit` Maven profile integrates CycloneDX and OWASP Dependency-Check; when the profile is inactive, `mvn clean verify` still compiles and runs JUnit normally.

## 10. Complete `pom.xml`: dependency, Enforcer, and scan profile

File `secure-greeting-demo/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.security</groupId>
    <artifactId>secure-greeting-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <name>Secure Greeting Demo</name>
    <description>Maven dependency security and upgrade policy demo.</description>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <commons-lang3.version>3.17.0</commons-lang3.version>
        <junit-jupiter.version>5.11.4</junit-jupiter.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>${commons-lang3.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit-jupiter.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.3</version>
                <executions>
                    <execution>
                        <id>validate-toolchain</id>
                        <phase>validate</phase>
                        <goals><goal>enforce</goal></goals>
                        <configuration>
                            <rules>
                                <requireJavaVersion>
                                    <version>[17,)</version>
                                </requireJavaVersion>
                                <requireMavenVersion>
                                    <version>[3.9,4.0)</version>
                                </requireMavenVersion>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>security-audit</id>
            <build>
                <plugins>
                    <plugin>
                        <groupId>org.cyclonedx</groupId>
                        <artifactId>cyclonedx-maven-plugin</artifactId>
                        <version>2.9.3</version>
                        <executions>
                            <execution>
                                <id>create-sbom</id>
                                <phase>package</phase>
                                <goals><goal>makeBom</goal></goals>
                            </execution>
                        </executions>
                    </plugin>
                    <plugin>
                        <groupId>org.owasp</groupId>
                        <artifactId>dependency-check-maven</artifactId>
                        <version>13.0.0</version>
                        <configuration>
                            <failBuildOnCVSS>7.0</failBuildOnCVSS>
                            <failOnError>true</failOnError>
                            <formats>
                                <format>HTML</format>
                                <format>JSON</format>
                            </formats>
                        </configuration>
                        <executions>
                            <execution>
                                <id>scan-known-vulnerabilities</id>
                                <phase>verify</phase>
                                <goals><goal>check</goal></goals>
                            </execution>
                        </executions>
                    </plugin>
                </plugins>
            </build>
        </profile>
    </profiles>
</project>
~~~

The POM above is a **complete file** for the demo, with no ellipses or external parent/BOM required. Essential details:

- `commons-lang3.version`/`junit-jupiter.version` are properties holding Maven dependency versions.
- JUnit has `scope=test`, not an application runtime dependency.
- Enforcer validates Java 17+ and Maven 3.9.x; it **does not scan for CVEs**. Maven 4 is outside the demo's version range.
- `security-audit` is a profile that is **inactive by default**. When activated, CycloneDX goal `makeBom` runs at `package`, and Dependency-Check goal `check` runs at `verify`.
- `failBuildOnCVSS=7.0` is a **hypothetical organizational threshold**, not a mandatory Maven standard. Findings scoring at or above this threshold can fail the build when evaluated by the tool, depending on data, matching, and suppressions.
- `failOnError=true` turns scanner execution errors (e.g., data update failures) into build failures; distinguish these from vulnerability findings.
- Do not hardcode an NVD API key in the POM. `Dependency-Check 13.0.0` needs access to data sources or a valid cache; an initial scan may be slow or rate-limited without NVD credentials or caching configured.
- No plugin automatically modifies the POM inside the profile: build and audit are **observation/gating** steps, while upgrades happen via separate pull requests.

**Interpretation limit:** this POM does not guarantee `commons-lang3:3.17.0` is vulnerability-free. Knowing actual security posture requires running the scanner and checking current advisories at the time of use. A scan build can fail due to genuine CVEs, false positives, rate limits, or server outages; differentiate them via reports and logs.

## 11. Java source: exercising a real dependency

File `src/main/java/org/example/security/GreetingService.java`:

~~~java
package org.example.security;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class GreetingService {
    private GreetingService() {
    }

    public static String greet(String rawName) {
        String name = StringUtils.isBlank(rawName)
                ? "guest"
                : rawName.strip();
        return "Hello, " + StringUtils.upperCase(name, Locale.ROOT) + "!";
    }
}
~~~

`StringUtils.isBlank(null)` returns true so the demo handles null safely; `StringUtils.upperCase(String, Locale)` uppercases using a deterministic locale. For `" Maven "`, output is `"Hello, MAVEN!"`; for `"   "` or `null`, output is `"Hello, GUEST!"`.

File `src/main/java/org/example/security/Main.java`:

~~~java
package org.example.security;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? " Maven " : args[0];
        System.out.println(GreetingService.greet(name));
    }
}
~~~

`Main` does not bundle commons-lang3 itself; it calls `GreetingService`, which is compiled against commons-lang3. When running Java manually, you must place the commons-lang3 JAR on the runtime classpath; Maven dependency resolution does not automatically inject JARs into a user-typed `java -cp` command.

## 12. Java 17 tests and exact stdout

File `src/test/java/org/example/security/GreetingServiceTest.java`:

~~~java
package org.example.security;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class GreetingServiceTest {
    @Test
    void formatsProvidedName() {
        assertEquals("Hello, MAVEN!", GreetingService.greet(" Maven "));
    }

    @Test
    void usesDefaultForBlankInput() {
        assertEquals("Hello, GUEST!", GreetingService.greet("   "));
        assertEquals("Hello, GUEST!", GreetingService.greet(null));
    }
}
~~~

Maven Surefire 3.5.2 executes the JUnit Jupiter tests per the POM. There are two test methods and three assertions. The JUnit dependency artifacts are resolved by Maven in **test scope**, not on the runtime classpath used to run `Main`.

In the `secure-greeting-demo/` directory:

~~~bash
mvn --version
java --version
mvn -B -ntp clean verify
~~~

After the build passes, copy direct/runtime dependencies into `target/dependency`:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies -DincludeScope=runtime
~~~

Linux/macOS:

~~~bash
java -cp "target/classes:target/dependency/*" org.example.security.Main
~~~

Windows PowerShell/CMD:

~~~powershell
java -cp "target\classes;target\dependency\*" org.example.security.Main
~~~

**Exact stdout of the Java program alone with no arguments:**

~~~text
Hello, MAVEN!
~~~

This is stdout **of the Java command**, not the full Maven log. `target/dependency/*` uses the Java launcher wildcard to include JARs in that directory; on Windows, the classpath separator is `;`. The demo does not configure a main JAR manifest or uber-JAR, so do not run `java -jar target/secure-greeting-demo-...jar` without dependencies.

## 13. Checking the baseline graph with Maven Dependency Plugin

From the project root:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

Inspect artifacts:

~~~text
org.example.security:secure-greeting-demo:jar:1.0.0-SNAPSHOT
+- org.apache.commons:commons-lang3:jar:3.17.0:compile
\- org.junit.jupiter:junit-jupiter:jar:5.11.4:test
   \- ... test-only dependencies per JUnit's POM ...
~~~

This is an **abbreviated structure**, not full log output or a claim about a fixed number of transitive artifacts. JUnit pulls additional JUnit Platform/engine/API artifacts according to that version's published POM.

Filter command:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -Dincludes=org.apache.commons:commons-lang3
~~~

Inspect the effective model when POMs use parents/BOMs/profiles:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.1:effective-pom
~~~

Interpret findings against **resolved versions**. A CPE matching a library with the same name but different coordinates must not be automatically treated as a vulnerability in commons-lang3. When scanning for a CVE, verify the GAV + advisory affected range instead of guessing from `pom.xml`.

## 14. Scanning with OWASP Dependency-Check Maven Plugin

When a security audit is needed, run:

~~~bash
mvn -B -ntp -Psecurity-audit clean verify
~~~

Inside the `security-audit` profile:

- Goal `cyclonedx:makeBom` generates an SBOM at the `package` phase.
- Goal `dependency-check:check` scans dependencies at the `verify` phase using current CVE/advisory data and writes reports to the build output directory.
- `failBuildOnCVSS=7.0` allows findings exceeding the quality gate to fail the Maven build. This is an **example policy gate**, not a fixed scan outcome.

Key outputs are typically:

~~~text
target/bom.xml
target/bom.json
target/dependency-check-report.html
target/dependency-check-report.json
~~~

Exact filenames and generation depend on configured plugin versions/settings and must never be replaced with dummy report files when a scanner fails. If the scan is blocked before generating reports due to missing NVD data, outputs may be absent.

**Never claim scan output is "0 CVEs"** without running it and given that CVE data changes constantly. Never embed a specific dependency's CVSS result into lesson text as if it were live evidence. CI must archive actual reports and inspect real logs/exit statuses.

## 15. NVD API data and cache policies

OWASP Dependency-Check updates vulnerability data from external sources such as NVD/NIST (alongside other sources depending on enabled analyzers). On an initial scan, downloading and indexing data can take significant time and hit rate limits. If the cache goes stale for too long, it can **miss newly disclosed advisories**.

Operational options:

1. Request an organizational **NVD API key** per official guidance; store it in a secret manager or Maven settings `<server>`, never commit it to Git.
2. Configure `nvdApiServerId` referencing `<server><id>...` in `settings.xml` where appropriate; the plugin retrieves the API key via that configuration.
3. Reuse the Dependency-Check cache/database across CI runners consistent with plugin version, schema, and retention policies.
4. Monitor the last-updated timestamp of data feeds and alert if stale.
5. Separate **scanner/feeds unavailable** errors from **confirmed vulnerability** failures. With `failOnError=true`, both can fail the build, yet they require different runbooks.
6. Use a scheduled update job or managed mirror/service; **do not** disable `autoUpdate` indefinitely just to keep CI green.

Partial reference plugin configuration example:

~~~xml
<configuration>
    <nvdApiServerId>nvd-readonly</nvdApiServerId>
    <failOnError>true</failOnError>
</configuration>
~~~

This is **not a complete POM** and should not be inserted into the demo unless you have configured server `nvd-readonly` in settings/CI. An NVD API key is sensitive data; never put `<nvdApiKey>plain-text-secret</nvdApiKey>` in source control.

When encountering HTTP 403/429, check the NVD API key, quota, proxy, network, and CI concurrency before touching any dependency version.

## 16. Reading scanner reports with an evidence-first lens

A useful finding needs at minimum:

| Field | Why it is needed |
| --- | --- |
| GAV/PURL/CPE evidence | Identifies which component/version the scanner matched. |
| Advisory/CVE ID and source | Links to original description and affected/fixed ranges. |
| CVSS base severity | Signals urgency, without concluding exploitability. |
| Dependency path | Shows what pulled the component in—direct or transitive? |
| Scope/runtime reachability | Is it packaged into the app/container? |
| Code path/attack preconditions | Can untrusted input reach the vulnerable method? |
| Fixed version/mitigation | Can it be upgraded cleanly, or is a patch/backport/config workaround needed? |
| Data freshness | When was the advisory feed updated? Do scanner version/schema match? |
| False positive evidence | Is the product mapping actually accurate? |
| Owner, due date, exception | Ensures accountable follow-up. |

HTML reports aid human review, while JSON/SARIF/JUnit-style reports support CI aggregation when supported by plugins and tools. Do not stop at a log line containing "CVE"; locate the exact **artifact and affected version** record.

If the scanner mis-matches a CPE, first verify PURL/GAV and upstream advisories, then apply a narrowly scoped suppression. If the scanner misses something because of shaded/vendored dependencies, supplement with binary/SBOM scanning.

## 17. CVSS threshold is an intake policy, not final business risk

A demo threshold:

~~~xml
<failBuildOnCVSS>7.0</failBuildOnCVSS>
~~~

means that when the scanner sees a CVSS score at or above 7.0, the quality gate can fail. However, **do not automatically treat every CVSS 6.9 finding as ignorable**.

Scenario A: A high-CVSS remote code execution library bug used directly on a public endpoint accepting untrusted input → top priority. Scenario B: A high-severity finding caused by a scanner mismatching CPE to an unrelated product → document false positive evidence. Scenario C: A medium-severity vulnerability actively exploited in the wild on your exact stack → may still require urgent remediation.

A policy can combine:

- **Active exploitation** (CISA KEV, vendor incidents, exploited in the wild).
- **Exposure** (public/internal, auth, attack surface, data classification).
- **Reachability** (whether the affected method is invoked, runtime conditions).
- **CVSS/EPSS** and advisory confidence.
- **Patch availability** and upgrade/test effort.
- **Service criticality** and business impact.

CI thresholds remain valuable for fast feedback, paired with triage channels and formal approvals for justified exceptions.

## 18. Auditable CVE triage workflow

Hypothetical triage record example:

~~~text
Finding ID: SEC-204
Component: org.example:parser-core:1.2.0
Source: vendor advisory + vulnerability scanner
Dependency path: checkout-service -> data-adapter -> parser-core
Environment: production API
Evidence: affected version confirmed; vulnerable parser input reachable
Priority: P1 (internal policy example)
Action: upgrade adapter/parser-core to validated patched combination
Owner: Checkout team
Due: per organization P1 SLO
Validation: integration tests + rescan + SBOM diff
Exception: none
~~~

This is **not a real CVE**; it illustrates a triage record and decision workflow. Each step:

1. **Confirm:** verify GAV/filename/checksum, scanner match, and advisory affected range.
2. **Scope:** identify which deployed services run that version, via which paths, and in which environments.
3. **Impact:** is there an exploitable data path or privilege impact?
4. **Mitigation:** patch, upgrade, disable feature, restrict input, WAF/ACL, sandbox, or temporarily disable functionality; record residual risk.
5. **Test:** compile/unit/regression/performance/security tests and deployment smoke tests.
6. **Close:** re-scan, verify final GAV/SBOM, and record SHA and patched release version.
7. **Review:** if temporarily accepting risk, require an approver, expiration date, and re-evaluation.

Never leave a record marked "ignored" with no owner, no expiration date, and no evidence source.

## 19. False positives: suppressions must be precise and time-bound

Dependency-Check can mis-match CPEs because many packages share similar product names. When there is clear evidence the scanner attached an advisory from an **unrelated product**, you can create a suppression XML file.

Per official guidance, you can bind the suppression using `gav`/`packageUrl` or hash/filename combined with `cpe`/`cve`, and add an `until` attribute for automatic expiration. A **simulated example snippet**—do not copy verbatim into a real project:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<suppressions
    xmlns="https://jeremylong.github.io/DependencyCheck/dependency-suppression.1.4.xsd">
    <suppress until="2027-01-15Z">
        <notes><![CDATA[
        SEC-204: confirmed false-positive product identity;
        reviewer: AppSec; revisit before expiration.
        ]]></notes>
        <gav>org.example:demo-parser:1.0.0</gav>
        <cpe>cpe:/a:unrelated:product</cpe>
    </suppress>
</suppressions>
~~~

Coordinates/CPEs in this snippet **are fictional data** and do not match a real finding; they merely illustrate scope + owner + expiry. In real use, take syntax and IDs directly from your plugin report and match the running schema.

Plugin configuration can add:

~~~xml
<configuration>
    <suppressionFiles>
        <suppressionFile>config/security/dependency-check-suppressions.xml</suppressionFile>
    </suppressionFiles>
    <failBuildOnUnusedSuppressionRule>true</failBuildOnUnusedSuppressionRule>
</configuration>
~~~

This is also an **optional configuration snippet**, not included in the runnable POM. Add it only when the corresponding suppression file exists. `failBuildOnUnusedSuppressionRule` detects suppressions that no longer match any finding, though it may need review in CI.

**Never suppress all high-CVSS findings** just to pass a build; never use wildcard patterns hiding every version of an affected library; never suppress a confirmed affected CVE merely because an upgrade isn't ready yet. Real risks require **risk acceptance** and an action plan, not mislabeling them as false positives.

## 20. Upgrade policy: proactive vs. emergency

Distinguish two tracks:

**Scheduled upgrades:** keep dependencies/plugins on supported versions, reduce technical debt, and stay ahead of EOL/supply-chain risks. Cadence may be monthly or per sprint depending on dependency count and system sensitivity.

**Emergency upgrades:** triggered by confirmed affected advisories, KEV/active exploitation, critical RCEs, or violated policy gates. Never wait for the routine upgrade cycle if risk is unacceptable.

Policy should answer:

- Who owns each Maven module and BOM/platform version?
- Which commit is each project's dependency/SBOM inventory synced to?
- When a new advisory appears, who receives notifications and who verifies?
- Which CVEs must block merge/release, and who can approve bypasses?
- What are the target remediation timeframes per risk level?
- Are automatic major upgrades allowed? Who owns API compatibility?
- If no fixed version exists yet, what are the mitigations and review dates?
- Which tests/logs/SBOMs constitute closure evidence for a finding?

**There is no mandatory SLA/SLO defined by Maven.** The timeframes in section 22 are internal examples that must be tailored to each system and organization.

## 21. Upgrade categories: patch, minor, major, and risks

| Upgrade type | Illustrative case | What to verify |
| --- | --- | --- |
| Patch `x.y.z → x.y.(z+1)` | Security patch/bugfix under semantic versioning if the library adheres to it. | Release notes, regressions, transitive changes. |
| Minor `x.y → x.(y+1)` | New features or behavior per maintainer policy. | API compatibility, config defaults, deprecations. |
| Major `x → x+1` | Potential breaking API/bytecode/config changes. | Migration guide, compile/integration/performance tests. |
| Swap implementation | Library is EOL or has no fix. | License, semantics, security, migration cost. |
| Pin/override transitive | Vendor fix not yet released in upstream wrapper. | Conflicts/compatibility, CVE impact, override owner. |
| Reduce exposure | Disable feature, filter input, isolate service. | Mitigation evidence, wait deadline for patch. |

**SemVer is not a law**: many artifacts do not strictly follow it, and even patch releases can alter behavior. Read changelogs and test the actual system after any version bump.

The newest version is not necessarily the best version: it might lack JDK 17 compatibility, change licenses, introduce regressions, or lack organizational approval. **Select a version only after checking advisories + compatibility + tests.**

## 22. Vulnerability remediation SLO/SLA: an example, not a Maven standard

An organization might adopt a sample matrix:

| Scenario | Example priority | Example internal remediation target |
| --- | --- | --- |
| Actively exploited vulnerability affecting a public service with a real attack path. | P0 | Immediate mitigation on-shift; patch via incident process. |
| Confirmed critical vulnerability, exposed, no direct exploit observed yet. | P1 | Reviewed fix or mitigation within a few days. |
| Medium risk with constrained exploit conditions, patch available. | P2 | Schedule into the upcoming sprint/update cycle. |
| Low severity/unreachable, yet confirmed affected. | P3 | Track and remediate routinely; document risk acceptance if needed. |
| Evidence-backed false positive. | Exception | Narrowly scoped suppression + expiry + owner; do not call it "patched". |

Do not turn "a few days" from this example into a universal company policy. Regulated systems or critical public infrastructure may carry different obligations; follow your actual legal and security policies.

A low-scoring CVE listed in CISA KEV or having a viable exploit may be escalated to P0/P1. A high-scoring finding from a scanner product mismatch needs investigation, not accusing the team of being compromised.

## 23. Discovering newer versions without modifying the POM

MojoHaus Versions Maven Plugin provides goals that **only display update candidates**:

~~~bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:display-dependency-updates
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:display-plugin-updates
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:display-property-updates
~~~

In the demo POM, properties `commons-lang3.version` and `junit-jupiter.version` manage versions centrally, so `display-property-updates` can surface candidates when repository metadata is reachable.

**Important limitations:**

- Versions Plugin compares versions **from repository metadata**; it is not an advisory scanner.
- A newer version appearing does not prove it fixes a specific security issue.
- If the repo is offline or the cache is stale, update lists may be incomplete.
- A newer candidate may be a pre-release or incompatible with your JDK/toolchain.
- The `display-*` goals above do not edit the source POM. `update-*` or `set` goals **can modify the POM** and must go through PRs and review.

Record the "newer version" into the triage record, then inspect the library's advisories and release notes. Never blindly apply every latest release directly on the production branch.

## 24. Safely upgrading `commons-lang3` in the example

Suppose a scan/advisory confirms version `3.17.0` needs an upgrade and a replacement version has been vetted by the team (let's call it `APPROVED_VERSION`). **Never claim a specific version number is patched** without advisory confirmation.

Sequence for an upgrade PR:

1. Identify the **minimum fixed version** from the upstream advisory/security notice.
2. Confirm the fixed version exists in an approved repository and matches Maven/JDK 17 compatibility.
3. Update the `commons-lang3.version` property in the POM to **an actual approved version number**.
4. Inspect `git diff` to ensure only the intended coordinates changed.
5. Run compilation, unit/integration tests, and the quality gate/security scan.
6. Run `dependency:tree` to verify the old artifact/version no longer appears in the resolved graph.
7. Run runtime smoke tests and an SBOM diff.
8. Review release notes, classpath conflicts, API/config impact, and performance.
9. Merge/release per approvals and monitor post-deploy incidents.

Commands to run after the source POM is updated:

~~~bash
git diff -- pom.xml
mvn -B -ntp clean verify
mvn -B -ntp -Psecurity-audit verify
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

**It is unnecessary to run `verify` twice if CI already runs the `security-audit` profile in the same build**; the commands above illustrate separate checks to distinguish unit test failures from scanner data failures. Optimized CI can combine them appropriately while preserving clear logs and reports.

If `security-audit` fails because NVD data is unavailable, do not call that "the new version still has CVEs". Classify the infrastructure error first while keeping the release gate unapproved per policy.

## 25. Upgrading transitive dependencies via direct override and `dependencyManagement`

Suppose the effective POM graph shows:

~~~text
service
  -> adapter:1.0.0
      -> parser-core:1.2.0 [affected]
~~~

One option is upgrading **adapter** to a release pulling the fixed `parser-core` version. This is usually easier to maintain because the vendor has tested compatibility.

If the adapter has no update yet and the patched `parser-core` is binary-compatible, the consumer can manage the transitive version:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example</groupId>
            <artifactId>parser-core</artifactId>
            <version>2.0.1</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is an **illustrative snippet with fictional artifacts**, not part of the runnable POM and not claiming `2.0.1` is a real patch. Management controls the version only if that dependency appears in the graph; it **does not add a dependency on its own**.

If the project imports a BOM, place the version override in the appropriate management layer or update the BOM per platform policy. Check precedence across direct dependencies, BOMs, and parents; a parent change can affect dozens of modules.

**Override risk:** `parser-core` gets upgraded while `adapter` is API/binary incompatible, causing `NoSuchMethodError`, `ClassNotFoundException`, or runtime behavior changes. When a temporary override is needed, create a ticket, assign an owner, and plan to remove the override once the upstream adapter updates.

## 26. Enforcer rules to keep bad dependency graphs from returning

Maven Enforcer Plugin does not know CVE databases, yet it can structurally lock down policies:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.6.3</version>
    <executions>
        <execution>
            <id>dependency-policy</id>
            <phase>validate</phase>
            <goals><goal>enforce</goal></goals>
            <configuration>
                <rules>
                    <dependencyConvergence/>
                    <requireUpperBoundDeps/>
                    <banDynamicVersions/>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is an **advanced policy configuration snippet**; **do not** drop it into the base runnable POM to avoid adding unselected quality gates. Meaning:

- `dependencyConvergence` flags multiple versions of the same GAV across branches that should converge.
- `requireUpperBoundDeps` checks whether resolved versions satisfy upper-bound rules across the transitive graph.
- `banDynamicVersions` forbids versions requiring dynamic resolution per plugin rules.

**Note:** Enforcer may fail on existing dependency graphs for valid technical reasons; evaluate and design exceptions rather than enabling rules and abusing exclusions. Moreover, these rules **do not** prove CVEs are gone: a converged version can still be affected by an advisory.

To explicitly ban an artifact/version confirmed risky, use `bannedDependencies` with `excludes` scoped by GAV/ranges. Understand version-range syntax and check transitive paths too. A ban rule targeting one specific CVE/version must be updated as new advisories arrive and never replaces periodic SCA.

## 27. Limitations and exceptions of `bannedDependencies`

Example snippet:

~~~xml
<bannedDependencies>
    <searchTransitive>true</searchTransitive>
    <excludes>
        <exclude>org.example:insecure-parser:[1.0,2.0)</exclude>
    </excludes>
</bannedDependencies>
~~~

This snippet uses **fictional artifacts** and an illustrative version range, **not part of the runnable POM**. It expresses a policy banning a version range confirmed affected. Maven Enforcer supports `searchTransitive`, enabling it to block dependencies pulled through intermediate modules.

A new direct dependency might not mention `parser` in its name yet still pull `insecure-parser` transitively. Thus `searchTransitive=true` is normally appropriate for banned-dependency policies. If adding exceptions via `includes`, document conditions/owners and review periodically.

**Never use `bannedDependencies` as a complete replacement for a scanner**: manual blocklists cannot automatically know about newly disclosed CVEs, especially in packages the team has never used before.

## 28. CycloneDX SBOM as inventory evidence

CycloneDX is an SBOM (Software Bill of Materials) format. Its Maven plugin exports the list of components and dependency relationships to store alongside releases.

In the demo profile:

~~~xml
<plugin>
    <groupId>org.cyclonedx</groupId>
    <artifactId>cyclonedx-maven-plugin</artifactId>
    <version>2.9.3</version>
    <executions>
        <execution>
            <phase>package</phase>
            <goals><goal>makeBom</goal></goals>
        </execution>
    </executions>
</plugin>
~~~

For a **single-module** project, the `makeBom` goal is appropriate; default outputs are typically:

~~~text
target/bom.xml
target/bom.json
~~~

The SBOM captures components and versions from the dependency graph, making diffs between two builds possible. Plugin configuration can adjust output format/name, `projectType`, `classifier`, or `skipAttach`; with `makeAggregateBom`, the plugin also supports **multi-module reactors**.

**An SBOM does not itself report whether a component has CVEs** without vulnerability data/enrichment; it is an inventory. Tie each SBOM to the release GAV and Git SHA, store it as an immutable artifact, and have scanners/services evaluate newly disclosed CVEs against that SBOM over time.

An archived SBOM remains valuable for querying affected deployments when new advisories emerge, though it can be incomplete if the actual build includes shaded, vendored, or native artifacts not captured in Maven's graph.

## 29. Using SBOMs to answer "which applications are affected?"

When a new advisory arrives for `parser-core`, do not search only Git source files; the version may sit in the transitive graph. Workflow:

1. From the advisory, determine the Maven ecosystem, `groupId`/`artifactId`, and affected version ranges.
2. Search across SBOMs of **deployed builds**, not just the current `main` branch.
3. For each affected service/release, identify the resolved dependency, scope, packaging, and link to its producer.
4. Check runtime exposure: server, batch, CI worker, Android/client, or reusable library.
5. Create issues, assign team owners, and prioritize remediation by risk.
6. After patching, build a new SBOM and diff it.

A service might have an updated POM version in source control while production still runs an older container image. That is why inventory must link **artifact digests/image digests and deployment versions**, not just Git state.

Minimum correlated metadata should link: GAV + Git commit + Maven dependency tree/SBOM + CI build ID + container digest + deployment environment. Do not expose private SBOMs publicly if they reveal unauthorized internal architecture details.

## 30. Build plugins and supply-chain risks of scanning tools themselves

Maven plugins execute code on developer/CI machines with the privileges of the build process. A taken-over plugin or a vulnerable plugin dependency can be dangerous even though that artifact never enters the application runtime classpath.

Countermeasures:

- Pin versions of Maven Compiler, Surefire, Deploy, Shade, Codegen, and Security plugins.
- Restrict repositories/mirrors and write permissions; avoid fetching Maven plugins from arbitrary sources.
- Never pass credentials directly in POMs or publicly logged arguments.
- Review plugin updates via Versions Plugin and advisories just like project libraries.
- Use isolated CI runners, least-privilege secrets, and never grant publish credentials to PRs from untrusted sources.
- Inspect Maven extensions in `.mvn/extensions.xml` or core extensions if used.
- Dependency-Check offers `scanPlugins` to scan plugin artifacts within supported scope, though do not assume full coverage across all build tools and integrations.

Thus even a security pipeline "running the latest scanner" must vet **the scanner/plugin being downloaded**, data updates, and execution privileges. Do not assume an app's `mvn dependency:tree` lists plugin classpaths.

## 31. Multi-module reactor: checking the full graph and avoiding duplicate scans

A multi-module project may look like:

~~~text
platform-parent/
├── pom.xml
├── core/
├── adapter/
├── api/
└── cli/
~~~

Security policy for a reactor should:

- Check **every module**/effective POM if released independently.
- Include transitive dependencies that may appear only in an `adapter` module.
- Use aggregation for an overall report while preserving module ownership and paths.
- Distinguish `pom` parent/BOM artifacts from runtime JARs.
- Ensure test scopes and plugin scans are not unintentionally skipped.
- Avoid launching multiple jobs simultaneously downloading NVD data/cache, causing rate limits or database lock contention.
- Attribute findings to the exact module using the affected library.

OWASP Dependency-Check Maven Plugin has an `aggregate` goal for multi-module reports; CycloneDX has `makeAggregateBom`. These are **different goals** from `check`/`makeBom` in the single-module example. When using aggregation, check plugin docs, Maven reactor config, and actual output naming; do not expect copying single-module executions verbatim into every child to produce optimal reports.

## 32. CI gates: separating security findings from scanner infrastructure failures

Example pipeline:

~~~text
Checkout + JDK17/Maven3.9.x
    |
    v
mvn -B -ntp clean verify
    |
    v
mvn -B -ntp -Psecurity-audit verify
    |
    +--> SBOM artifacts
    +--> Dependency-Check HTML/JSON
    |
    v
Classify exit:
- Tests fail                        -> code/test failure
- Dependency-Check finding >= gate -> vulnerability gate failure
- NVD/API/update/cache error        -> scanner infrastructure failure
- All pass                          -> eligible for review/release
    |
    v
Review + approve exceptions + promote artifacts
~~~

Never simply append `|| true` after a scanner: that erases both CVEs and feed failures from build status. If an advisory-only mode is desired on development branches, configure policy explicitly while still publishing reports and filing issues; production release gates should be stricter.

When a scanner suffers an infrastructure error, teams can follow a **temporary fallback procedure** (bounded CI retries, updated cache, alternate approved scanner, time-bound release exception) but **must not** call that "no vulnerabilities". Whether a release proceeds must follow agreed risk policy.

## 33. Storing reports properly and avoiding sensitive data leaks

A scan can generate:

~~~text
target/dependency-check-report.html
target/dependency-check-report.json
target/bom.xml
target/bom.json
~~~

Archive them as CI artifacts per retention policy, linked to commit and service/version. Reports can expose dependency names, GAVs, file paths, and attack surfaces—potentially sensitive in enterprise environments.

Review before making public:

- Ensure no NVD API keys/credentials appear in logs or artifacts.
- Check whether the scanner prints local file paths, internal repository URLs, env vars, or system properties.
- Check suppression XMLs for internal data or ticket IDs requiring redaction.
- Enforce access controls and retention on SBOMs and vulnerability findings.
- Provide a workflow for module owners to locate historical reports when new CVEs surface.

For open-source projects, SBOMs may be shared per transparency policies; for internal services, restrict access per organizational security requirements.

## 34. Case study 1: direct dependency with an advisory—how to upgrade

Hypothetical scenario:

~~~text
Before:
service -> library-X:1.0.0 [affected version]
After:
service -> library-X:1.0.2 [validated fixed version]
~~~

Steps:

1. Locate the original advisory confirming `1.0.0` is affected and `1.0.2` is fixed (in this hypothetical example).
2. Verify version `1.0.2` exists in an approved repository and fits JDK/Java API compatibility.
3. Update the direct version or version property for `library-X`.
4. Run `dependency:tree`, unit/integration tests, and the scan.
5. Confirm the updated SBOM no longer contains the affected version.
6. Deploy to a staging environment first, then monitor metrics and errors.

Do not treat `library-X` as a real artifact name; this is a **simulated scenario** making no claim about any real CVE or advisory. In practice, patched versions must come from vendor advisories.

## 35. Case study 2: affected transitive dependency

Scenario:

~~~text
Before:
service -> adapter-A:3.0.0 -> parser-core:1.2.0 [affected]
Option 1:
service -> adapter-A:3.1.0 -> parser-core:1.2.5 [fixed]
Option 2:
service -> adapter-A:3.0.0 -> parser-core:1.2.5 [temporary override]
~~~

These are **simulated versions**.

Prefer upgrading `adapter-A` to a vendor-maintained release tested alongside the patched `parser-core`. If no `adapter` update is available, consider `dependencyManagement`/direct override after checking API compatibility. Never exclude `parser-core` if `adapter` requires its classes at runtime.

After changing, inspect all graph paths:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

Sometimes `parser-core` enters the graph via **multiple paths**; an exclusion on `adapter-A` will not block another path. To strictly forbid an affected version, combine Enforcer `bannedDependencies` with organizational SCA gates.

## 36. Case study 3: scanner reports false positive or missing feed

**False positive:** the scanner matches Maven artifact `org.example:demo-parser` to another product's CPE purely by name similarity. After checking PURL/GAV/version and upstream advisories, AppSec confirms a mismatch. Resolution: a narrowly scoped suppression with owner/ticket/expiry, verifying the scanner still catches genuine CVEs.

**Feed unavailable:** CI reports HTTP 429 from the NVD API. This is **not a CVE**; do not change `commons-lang3` versions to fix it. Check API keys, caches, parallel job concurrency, throttling/quotas, and proxies. The pipeline may fail because of `failOnError=true`; report "security scan unavailable" rather than "project has vulnerabilities".

**True positive with no fix yet:** document affected paths/exposure, patches/mitigations, and a time-bound, accountable exception process. Never suppress it as a false positive.

These three situations share the outward symptom **"red CI"**, yet require three distinct remediation workflows.

## 37. Common error troubleshooting table

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `dependency:tree` omits the dependency cited in a CVE. | Omitted due to scope/exclusion, or scanner detected embedded/shaded classes. | Inspect the effective graph and binary/package evidence. |
| Scanner reports a CVE for an unused product. | CPE mapping false positive. | Verify PURL/GAV, upstream advisory, add time-bound suppression. |
| Scanner reports 0 vulnerabilities while offline for a long time. | Stale data cache/un-updated scan. | Check data freshness; never treat 0 as guaranteed clean. |
| NVD returns 403/429. | API key/quota/proxy/rate-limit. | Configure key securely, cache/update job, and concurrency limits. |
| Scan fails before generating reports. | Data/DB schema update or plugin error. | Classify as an infrastructure failure. |
| `failBuildOnCVSS=11` never fails the build on CVEs. | 11 exceeds the 0–10 scale; disables severity failure. | Set a threshold matching policy. |
| `failOnError=true` set yet scanner still reports CVEs. | `failOnError` controls tool execution errors, not CVSS thresholds. | Inspect both flags separately. |
| Dependency bumped yet CVE remains in report. | Non-patched version chosen, alternate transitive path, stale cache, or false positive. | Inspect advisory/graph/report with evidence. |
| App compiles yet throws `NoSuchMethodError` at runtime. | Upgrade broke binary compatibility or transitive mediation. | Run integration/smoke tests and adjust versions. |
| `versions:display-dependency-updates` shows newer version yet no CVE exists. | Tool reports update availability, not vulnerabilities. | Review release notes and policy before upgrading. |
| `dependencyManagement` changes version yet component never appears. | Management does not add an actual dependency. | Check dependency declarations and graph. |
| Medium CVE yet listed in KEV exploits. | Base score alone does not reflect active exploitation. | Raise priority via threat intelligence. |
| Wildcard suppression hides all CVEs. | Overly broad suppression lacking owner/expiry. | Scope per finding and audit exceptions. |
| Test-scope dependency skipped by scan. | `skipTestScope` defaults to true in tool config. | Define CI tool risk and enable supplemental scanning. |
| Maven plugin has a CVE missing from app's `dependency:tree`. | Plugin classpath is separate from project dependencies. | Check build plugin versions and supported analyzers. |
| SBOM lacks native libraries inside the container image. | Maven BOM only knows components in its scope. | Run container/OS scanners and combined SBOMs. |
| Scanner passed PR yet CVE appears next week. | Vulnerability feeds evolve over time. | Periodically re-scan deployed releases/SBOMs. |
| Edited Maven property yet version stays unchanged. | BOM/`dependencyManagement` override or wrong module. | Inspect `help:effective-pom`, tree, and profiles. |
| Automatic major upgrade breaks APIs. | Breaking changes or higher minimum Java version. | Review changelogs/migration guides and compatibility suites. |

**Debugging order:** GAV + resolved graph → scanner/plugin/data freshness → advisory affected range → scope/reachability → version policy → test/CI logs → deployed artifact/SBOM.

## 38. Project team adoption checklist

- [ ] Every Java Maven module has an owner and vulnerability alert routing.
- [ ] Maintain an inventory of **resolved** direct/transitive dependencies and plugin versions.
- [ ] Scan on PRs/releases and periodically re-scan deployed versions.
- [ ] Maintain NVD/API credentials, caching strategy, and feed freshness monitoring.
- [ ] Distinguish scanner infrastructure failures from genuine vulnerability findings.
- [ ] Keep triage records: component/GAV/version, CVE/advisory, paths, exposure, owner, due date.
- [ ] Combine CVSS with KEV/EPSS, reachability, and service criticality.
- [ ] Never assume the newest version is automatically safe.
- [ ] Back patch/major upgrades with regression, integration, and performance tests.
- [ ] Upgrade transitive dependencies with checks for mediation, BOMs, and parent management.
- [ ] Keep exceptions/suppressions scoped with tickets, reviews, expirations, and unused-rule checks.
- [ ] Enforce structural policies with Enforcer rules where expressible.
- [ ] Generate and archive SBOMs tied to release artifacts and Git SHAs.
- [ ] Enforce SCA quality gates and export CI reports; never silently `|| true` all failures.
- [ ] Maintain playbooks for active exploitation, EOL libraries, and unpatched advisories.
- [ ] Scan container/JDK/OS/native dependencies using tools outside Maven.
- [ ] Include build plugins, CI runners, and repository access in supply-chain policy.
- [ ] Never expose API keys, tokens, or secrets in POMs, logs, or public reports.
- [ ] After remediation, confirm version changes via `dependency:tree`, tests, and re-scans.
- [ ] Track overdue findings and fix/false-positive ratios regularly.

## 39. Self-check questions

1. **Is reading `pom.xml` enough to see all actual dependencies?** No; inspect the transitive resolved graph, BOM/management, and scopes.
2. **Does CVSS 9.8 guarantee the application is exploitable?** No; check GAV/version match, reachability, preconditions, and exposure.
3. **Do KEV/EPSS replace CVSS?** No; they are complementary prioritization signals.
4. **Can a vulnerable test dependency impact CI?** Yes; test tooling can process data and run alongside secrets.
5. **Does OWASP Dependency-Check automatically update POMs to patched versions?** No; the scanner only analyzes, reports, and gates per configuration.
6. **Does `failBuildOnCVSS=11` block a CVSS 9.8 vulnerability?** Not via that threshold, since CVSS maxes out at 10.
7. **Does `failOnError=true` mean every CVE fails the build?** No; it governs tool execution errors, while `failBuildOnCVSS` governs the findings gate.
8. **Can scanners produce false positives?** Yes; especially in CPE/package identity mapping.
9. **Should a real CVE be suppressed because there isn't time to upgrade yet?** Never label it a false positive; use approved risk acceptance and mitigations.
10. **Does `dependencyManagement` add a missing dependency?** No.
11. **Why run `dependency:tree` after an upgrade?** To verify the effective resolved version and real transitive paths.
12. **Do Versions Plugin `display-*` goals edit the POM?** No; they list candidates, whereas `update-*` can modify files.
13. **Is a major upgrade always better for security?** No; compatibility, regressions, and license risks still apply.
14. **Does a CycloneDX BOM block CVEs by itself?** No; it primarily builds an inventory and requires a scanner/policy.
15. **Does a scan passing yesterday guarantee no new CVEs today?** No; vulnerability feeds change, requiring periodic re-scans.
16. **Should Maven plugins and OS images also be scanned?** Yes, per threat model; project dependency scanning alone does not cover every layer.
17. **If the POM compiles a library yet the app ships a shaded binary, does the dependency tree reflect every class?** No; supplement with binary/SBOM inspection.
18. **If a CVE is patched in source yet production still runs an old image, is production safe?** No; track real deployments.
19. **Is an NVD API 429 error a CVE?** No; it is an infrastructure/data-fetch failure needing separate handling.
20. **What does a trustworthy security gate need besides an exit code?** Reports, data freshness, context/triage, time-bound exceptions, and build/test evidence.

## 40. Official references

- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): transitive graph, scopes, mediation, optional/exclusions, and `dependencyManagement`.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): parent, BOM, dependencies, plugin configuration, and repositories.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): resolved GAV/dependency graph.
- [Apache Maven Dependency Plugin — copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html): runtime classpath JARs.
- [OWASP Dependency-Check — Maven Plugin Configuration](https://dependency-check.github.io/DependencyCheck/dependency-check-maven/configuration.html): `failBuildOnCVSS`, `failOnError`, NVD data, reports, scopes.
- [OWASP Dependency-Check — check goal](https://dependency-check.github.io/DependencyCheck/dependency-check-maven/check-mojo.html): Maven goal and plugin version properties.
- [OWASP Dependency-Check — Suppressing False Positives](https://dependency-check.github.io/DependencyCheck/general/suppression.html): CPE/GAV/PURL suppressions, expiration, and review.
- [OWASP Dependency-Check Project](https://owasp.org/projects/dependency-check): Software Composition Analysis principles, data sources, and limitations.
- [MojoHaus Versions Maven Plugin](https://www.mojohaus.org/versions/versions-maven-plugin/): `display-*` and `update-*` goals.
- [MojoHaus Versions Plugin — display-dependency-updates](https://www.mojohaus.org/versions/versions-maven-plugin/display-dependency-updates-mojo.html): listing new versions without editing the POM.
- [Apache Maven Enforcer — Built-In Rules](https://maven.apache.org/enforcer/enforcer-rules/index.html): rule catalog, `bannedDependencies`, `requireUpperBoundDeps`, `banDynamicVersions`.
- [Apache Maven Enforcer — Dependency Convergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html): conflict/convergence.
- [Apache Maven Enforcer — Banned Dependencies](https://maven.apache.org/components/enforcer/enforcer-rules/bannedDependencies.html): banning artifacts/versions and scanning transitive graphs.
- [CycloneDX Maven Plugin](https://cyclonedx.github.io/cyclonedx-maven-plugin/): `makeBom`, `makeAggregateBom`, SBOM formats.
- [CISA — Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog): exploited vulnerability signal.
- [FIRST — EPSS](https://www.first.org/epss/): predictive exploitation probability.
- [NIST — National Vulnerability Database](https://nvd.nist.gov/): CVEs, CVSS, vulnerability data.
- [OpenSSF — Scorecard](https://securityscorecards.dev/): open-source project assessment practices; complements rather than replaces SCA.

**Conclusion:** Maven vulnerability management is a **governance lifecycle**: inventory GAV/transitive dependencies → up-to-date scan/advisory feeds → verify affected status and exposure → prioritize using CVSS, active exploitation, and criticality → reviewed upgrades/mitigations → tests + re-scan + SBOM → ongoing monitoring. OWASP Dependency-Check assists detection and quality gating; Versions Plugin finds upgrade candidates; Enforcer preserves structural policies; CycloneDX records inventory. Never treat "scanner passed" as an absolute guarantee, and never use suppressions to hide unresolved risks.
