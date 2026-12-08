# Maven Version Comparison Rules and Limits of the SemVer Assumption

## 1. Goal: Precisely Understanding "Which Version Is Higher" in Maven

In Maven, a **version** is part of the artifact coordinates **groupId:artifactId:version**. For example, **org.example:billing-api:2.4.1** identifies a specific version of a library. Maven needs to compare versions to evaluate **version ranges**, choose candidates from repositories, and power certain version management tools.

A common mistake is seeing numbers like **1.2.3** and assuming Maven strictly follows **Semantic Versioning (SemVer) 2.0.0**. In reality, **Maven has its own version comparison rules**. It supports many non-SemVer formats, normalizes certain differing strings to the same comparison order, has a special **qualifier order**, treats uppercase/lowercase identically during comparison, and **does not have SemVer 2.0's rule ignoring build metadata after a plus sign (+)**.

This lesson answers:

1. In what order does Maven compare numeric segments and qualifiers such as **alpha**, **beta**, **rc**, **SNAPSHOT**, and **sp**?
2. Why can **1.0** and **1.0.0** compare equal in ordering?
3. Why cannot an arbitrary qualifier like **foo** simply be treated as a prerelease under SemVer?
4. Why can the range **[1.0,2.0)** accept **2.0-rc1**?
5. When multiple dependencies appear together, why does Maven **not always pick the highest version**?
6. How can you verify actual results with Java 17 and the **maven-artifact** library instead of guessing?

This knowledge concerns **version comparison and resolution**. It is not a rule that automatically guarantees API compatibility; a major/minor/patch bump only carries semantic meaning if *the publisher actually follows* the SemVer contract.

## 2. Distinguishing Five Types of "Version" in a Build

A POM can contain multiple version numbers with independent meanings:

| Type | Example | Role |
| --- | --- | --- |
| Main artifact version | **com.example:service:1.4.0** | Identifies the project's own output |
| Dependency version | **org.junit.jupiter:junit-jupiter:5.11.4** | Selects a library used at compile/test/runtime |
| Maven Core version | **Apache Maven 3.9.9** | Version of the build tool running the build |
| Plugin version | **maven-compiler-plugin:3.13.0** | Selects the version of the goal executing a task |
| Java version | **Java 17**, compiler release **17** | Target tool/language/API/bytecode level |

These versions do not sit on the same axis. For example, **project.version=1.4.0** does not require Maven Core to be 1.4.0; **maven.compiler.release=17** is not a library at version 17.

When saying "Maven picks the newest version", you must ask: **for which artifact, among which candidates, under which hard constraints, through which resolver/plugin?** A version comparator is a tool for ordering, not the entire dependency mediation algorithm.

## 3. What Does SemVer 2.0.0 Actually Specify?

SemVer 2.0 specifies the form:

~~~text
MAJOR.MINOR.PATCH[-PRERELEASE][+BUILDMETADATA]
~~~

Common meanings:

- **MAJOR**: incompatible API changes.
- **MINOR**: backward-compatible new functionality.
- **PATCH**: backward-compatible bug fixes.
- **PRERELEASE**: dot-separated identifiers following **-**, commonly used for alpha/beta/rc.
- **BUILD METADATA**: follows **+** and **does not participate in precedence comparison under SemVer**.

Key precedence rules of SemVer 2.0:

1. Compare **major**, then **minor**, then **patch** numerically as integers.
2. With identical **major.minor.patch**, **a version without prerelease is greater than one with prerelease**.
3. Between two prereleases, compare identifiers left to right: numeric-only segments are compared numerically; numeric identifiers have lower precedence than non-numeric identifiers; non-numeric identifiers are compared in ASCII order (case-sensitive).
4. **Build metadata after + does not affect precedence.** For example, **1.2.3+ci.10** and **1.2.3+ci.11** have equal precedence under SemVer.
5. Versions such as **1**, **1.2**, and **1.2.3.4** are not valid standard SemVer 2.0 strings.

SemVer is a **versioning contract** adopted by publishers. It does not by itself prove a library is compatible from numeric structure alone: read release notes, migration guides, and run integration tests.

## 4. Maven Does Not Apply SemVer 2.0 Verbatim

The **Apache Maven POM Reference** describes version ordering and explicitly states that Maven's algorithm **is not fully compatible with SemVer 2.0**. Maven shares similarities when versions follow simple SemVer 1.0 patterns (especially lowercase), but it does not treat every SemVer 2.0 rule as the resolver standard.

Differences with practical consequences:

| Case | Expected Under SemVer 2.0 | Maven Version Order |
| --- | --- | --- |
| **1.0.0** vs. **1.0.0-rc1** | Release is higher than prerelease | Maven also ranks release higher than the rc qualifier |
| **1.0.0** vs. **1.0.0-sp1** | sp1 is a prerelease, so **lower** than release | **sp** is a "service pack" qualifier ranked **higher** than release by Maven |
| **1.0.0** vs. **1.0.0-foo** | foo is a prerelease, so **lower** than release | Unknown qualifiers are ranked **after known qualifiers**, and can be **higher than release** |
| **1.2.3+build.1** and **1.2.3+build.2** | Equal precedence because the part after + is ignored | Maven **does not specially ignore** build metadata after + |
| **1.0.0-rc1** and **1.0.0-RC1** | Identifiers differ in case, so precedence can differ | Maven compares qualifiers **case-insensitively** |
| **1.0**, **1.0.0** | **1.0** does not fit the standard SemVer 2.0 three-number pattern | Maven generally treats them as **equal in ordering** |
| **1.0.0.0** | Not standard SemVer 2.0 | Maven can still compare it and treat it as equivalent to **1.0.0** |

**Be careful with the word "equal":** Maven can return **compareTo == 0** for two version strings, yet **two artifact coordinates still have distinct version strings** and different repository paths. A **1.0** release and a **1.0.0** release must not be assumed to point to "the exact same published JAR file".

## 5. How Does Maven Tokenize Version Strings?

In the **Maven Artifact / ComparableVersion** versioning algorithm, Maven does not simply call whole-string comparison. It processes components as follows:

- **Dots .** separate version components.
- **Hyphens -** and (per the current POM Reference) **underscores _** are also significant separators.
- **Transitions between letters and digits** also create token boundaries, for example between **alpha** and **1**.
- Tokens consisting of ASCII digits **0–9** are treated as numeric segments and compared **by integer value**, not lexicographically.
- Non-numeric tokens are treated as qualifiers. Maven has a list of well-known qualifiers and a separate string-comparison rule for unknown qualifiers.
- Separators can matter when comparing numbers with qualifiers or when tokens have different types; you must not treat every **.** and **-** as equivalent.

Conceptual examples:

~~~text
1.10          and 1.9
 -> 10 > 9 numerically, so 1.10 > 1.9

1.0.0-foo2    and 1.0.0-foo10
 -> recognizes parts 2 and 10, so foo2 < foo10

1.0           and 1.0.0
 -> trailing .0 segments can be normalized away
 -> both strings compare equal
~~~

Maven also normalizes trailing **"null/insignificant"** values, such as numeric token **0** or release aliases like **ga**, **final**. Thus **1**, **1.0**, **1.0.0**, and **1-ga** can **compare equal**.

**Do not apply this normalization to file naming, artifact repository paths, or migration scripts.** Ordering equality in the comparator does not mean Maven renames version directories under **~/.m2/repository**.

## 6. Qualifier Order: The Rule Behind Many Surprising Results

Maven has a well-known qualifier order (from lowest to highest):

~~~text
alpha / a
   <
beta / b
   <
milestone / m
   <
rc / cr
   <
snapshot
   <
no qualifier / ga / final / release
   <
sp
   <
qualifiers not in the well-known list
~~~

This table is **Maven's comparison order for qualifiers**, not a release workflow every organization must follow.

| Qualifier | Common Meaning | Relative Position in Maven |
| --- | --- | --- |
| **alpha** | Very early release | Before beta |
| **beta** | Testing release | After alpha, before milestone |
| **milestone** | Development milestone | After beta, before rc |
| **rc** (alias **cr**) | Release candidate | Before snapshot |
| **SNAPSHOT** | Development snapshot | Before unqualified release |
| **empty**; **ga**, **final**, **release** | Release in comparator ordering | Before sp |
| **sp** | Service pack | After release |
| **foo**, **preview**, **redhat**, ... | No special meaning under standard rules | Ranked after known qualifiers, then compared textually case-insensitively |

Aliases to apply in context:

- **cr** is equivalent to **rc** under Maven rules.
- **ga/final/release** have the same ordering as **no qualifier**.
- **a**, **b**, **m** are recognized as shorthand for **alpha**, **beta**, **milestone** when immediately followed by a number in syntax supported by the parser, e.g., **a1**, **b2**, **m3**. Do not assume a standalone letter **a** always means alpha.
- **alpha1**, **beta2**, **rc3**, **foo10** typically have their numeric parts compared in natural numeric order.

Important: **unrecognized qualifiers are not automatically prereleases smaller than stable releases.** If a team invents arbitrary names like **-preview**, **-customer**, **-hotfix**, or **-foo**, Maven may rank them differently from SemVer intuition.

Name versions using clear conventions, stick to well-known qualifiers for prereleases, and **test with the real comparator** when encountering unusual formats.

## 7. Concrete Comparison Pairs

The following representative examples follow Apache Maven versioning rules:

| Version A | Relation | Version B | Explanation |
| --- | :---: | --- | --- |
| **1.9** | < | **1.10** | Numeric 9 < 10 |
| **1.0.0-alpha1** | < | **1.0.0-beta1** | alpha precedes beta |
| **1.0.0-beta1** | < | **1.0.0-m1** | beta precedes milestone |
| **1.0.0-m1** | < | **1.0.0-rc1** | milestone precedes rc |
| **1.0.0-rc1** | < | **1.0.0-SNAPSHOT** | rc precedes snapshot |
| **1.0.0-SNAPSHOT** | < | **1.0.0** | snapshot precedes release |
| **1.0.0** | < | **1.0.0-sp1** | sp is greater than release in Maven |
| **1.0.0** | < | **1.0.0-foo** | foo is an unknown qualifier, after well-known qualifiers |
| **1.0.0-foo2** | < | **1.0.0-foo10** | Numeric part 2 < 10 |
| **1.0.0** | = | **1.0** | Trailing 0 component is normalized |
| **1.0.0** | = | **1.0.0.0** | Extra trailing numeric 0 components can be normalized |
| **1.0.0-rc1** | = | **1.0.0-RC1** | Maven compares qualifiers case-insensitively |
| **1-ga** | = | **1-final** | Release aliases in the comparator |

The **=** symbol in the table means **ordering relation returned by the comparator**, not the same published artifact, not identical binary contents, and not SemVer equality.

### Do Not Reduce to Purely Lexicographical Sorting

If strings are sorted purely lexicographically, **1.10** comes before **1.9** because the first characters after the dot are 1 and 9. That result is **wrong** compared to Maven's numeric ordering. Similarly, comparing raw strings **foo10** and **foo2** can give the opposite result; Maven handles letter/digit boundaries.

### Hyphens and Dots Are Not Decorative

The Apache Maven POM Reference gives examples like **1.0.RC2 < 1.0-RC3 < 1.0.1**. Segments **.qualifier**, **-qualifier**, and numeric parts occupy different positions in comparison outcomes. It is best to write **1.0.0-RC1** instead of **1.0.0.RC1** to both reduce surprises and clarify prerelease intent.

## 8. "Prereleases Are Always Lower Than Releases" Is False for Some Maven Qualifiers

Under SemVer 2.0, for the same **major.minor.patch**, a version with a prerelease **always has lower precedence** than one without a prerelease.

However, Maven gives special positions to **sp** and unknown qualifiers:

~~~text
1.0.0-rc1   < 1.0.0
1.0.0       < 1.0.0-sp1
1.0.0       < 1.0.0-foo
~~~

Therefore, the rule of thumb "everything after `-` is a beta/prerelease" is false for Maven.

If a library publishes both **2.0.0** and **2.0.0-preview**, do not assume the resolver will always treat **preview** as older than stable just because its name sounds experimental. A qualifier outside the special list can be ranked higher than the release by Maven.

To manage critical artifacts: use standard release versions (**x.y.z**) or well-known qualifiers understood by tooling, apply version pins, and inspect the actual dependency graph.

## 9. SNAPSHOT Is a Repository Resolution Concept, Not Just a Qualifier

In Maven, **1.4.0-SNAPSHOT** usually indicates a development version that can be published repeatedly while work is ongoing. The repository can contain **timestamped snapshots** associated with that base version and metadata for the resolver to choose the actual artifact according to update policy.

Keep three things separate:

1. **Comparator:** for the same base, **1.4.0-SNAPSHOT < 1.4.0** per qualifier ordering.
2. **Repository resolution:** when Maven needs dependency **1.4.0-SNAPSHOT**, repository metadata and update policies can cause the downloaded artifact to change over time.
3. **Reproducible builds:** merely writing **1.4.0-SNAPSHOT** in a POM does not guarantee that two builds at different times fetch the exact same bytes.

**A SNAPSHOT is not an immutable build identifier.** If a release pipeline must repeat identically, use fixed release versions, preserve checksums/artifact provenance, and avoid dynamic snapshots in parts requiring stability.

A timestamped snapshot artifact does not become a stable SemVer release simply because its name contains a date. To know which bytes were used, check resolution logs, repository metadata, dependency tree, and artifact checksums.

## 10. Version Ranges: Syntax and Meaning

A dependency can be declared with a concrete version or a **version requirement/range**. In Maven, brackets determine closed or open bounds:

| Syntax | Meaning in Maven |
| --- | --- |
| **1.3** | Soft requirement at 1.3; other constraints/mediation can lead to a different version |
| **[1.3]** | Hard requirement for exactly version 1.3 |
| **[1.2,1.5]** | From 1.2 to 1.5, inclusive on both ends |
| **[1.2,1.5)** | From 1.2 (inclusive) up to before 1.5 |
| **(1.2,1.5]** | Greater than 1.2, excluding 1.2; up to 1.5 inclusive |
| **[1.5,)** | From 1.5 onward, no upper bound |
| **(,2.0]** | No lower bound, up to 2.0 inclusive |
| **(,1.1),(1.1,)** | Permits every version except 1.1 under comparison order |
| **[1.0,2.0)** | From 1.0 up to before 2.0, **but watch out for 2.0 prereleases** |

Example dependency using a range:

~~~xml
<dependency>
    <groupId>org.example</groupId>
    <artifactId>sample-api</artifactId>
    <version>[1.2,2.0)</version>
</dependency>
~~~

**org.example:sample-api** in the example is illustrative coordinates only; this artifact is not claimed to exist on Maven Central. The XML illustrates syntax only and is not a full POM.

Maven picks a version satisfying **hard requirements** from the list of resolvable candidates; if no version satisfies the hard constraints, the build fails. Results also depend on versions actually present in repositories, update configuration, dependency graph, and mediation; **you cannot deduce an exact version from a range alone without knowing repository metadata**.

### Famous Trap: [1.0,2.0) Can Accept 2.0-rc1

According to the comparator:

~~~text
2.0-rc1 < 2.0
~~~

Thus **2.0-rc1** lies below the upper bound **2.0** and can fall inside **[1.0,2.0)**. Readers sometimes imagine this range means "major version 1 only". In reality it is an **ordering interval**, not a SemVer major-version filter.

The Apache Maven POM Reference notes this case and mentions using alternative bounds such as **[1,2-alpha)** under specific policies. However, unusual qualifiers and non-standard version formats can still cause surprises. Never promise that a wide range will **exclude all 2.x prereleases** without testing against the actual list of versions.

**Important recommendation:** for reproducible production/CI builds, use approved concrete versions in **dependencyManagement/BOM**, upgrade deliberately, and verify the dependency graph, instead of choosing wide ranges just to "auto-pick latest".

## 11. Maven Does Not Always Pick the Highest Version in the Dependency Graph

Many people confuse two things:

- **Version comparison:** determining whether A is higher than, lower than, or equal to B.
- **Dependency mediation:** when multiple dependency paths lead to different versions of **the same artifact**, Maven decides which version participates in the classpath.

For standard dependency version declarations, Maven uses the **nearest definition** rule: a version appearing on a dependency path closer to the root can be selected **even if its version number is lower**. When multiple candidates sit at equal depth, declaration order can decide the outcome.

Illustrative graph example:

~~~text
my-app
├── lib-a:1.0
│   └── common-util:2.7
└── lib-b:1.0
    └── common-util:2.9
~~~

Both candidates **common-util:2.7** and **common-util:2.9** are at equal depth. **Do not assume Maven must pick 2.9 because it is higher.** Mediation can follow whichever declaration path appears first. If root **my-app** directly declares **common-util:2.7**, the direct version has closer priority to root regardless of a library transitively wanting 2.9.

**dependencyManagement** in the application or parent POM can provide a version policy for the artifact, avoiding accidental dependence on dependency-tree ordering. When using a **BOM import**, only the managed dependency entries are imported; it does not mean versions are auto-updated per SemVer.

Use:

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.example:common-util
mvn help:effective-pom
~~~

The **dependency:tree** command may need to download the plugin if not cached. In the hypothetical example, **org.example:common-util** does not necessarily exist, so the `includes` command makes sense only after replacing the coordinates with a real artifact in your project.

**In summary:** highest-by-comparator is a separate question, whereas the actual version Maven picks from a dependency graph is governed by nearest-wins, hard version requirements, and management. Never replace the entire resolver system with a simple sort operation.

## 12. Artifact Identity: Equality Under compareTo Does Not Mean Identical Coordinates

Suppose a repository holds two POMs/JARs under:

~~~text
~/.m2/repository/org/example/api/1.0/api-1.0.jar
~/.m2/repository/org/example/api/1.0.0/api-1.0.0.jar
~~~

Maven's comparator may yield:

~~~text
ComparableVersion("1.0").compareTo(ComparableVersion("1.0.0")) == 0
~~~

Yet **org.example:api:1.0** and **org.example:api:1.0.0** are **two different declared coordinates in terms of version string**. Do not assume there is an automatic mechanism renaming them and pointing to one shared file in the local repository. If only one version was published, `compareTo == 0` does not guarantee an artifact exists for the other version.

The same applies to spellings like **1-ga**, **1-final**, **1.0**, and **1**: they may rank equally in order, yet there is no contract guaranteeing those repository paths hold identical bytes.

Practical rules:

- **Comparing order:** use the comparator.
- **Identifying referenced artifacts:** use exact coordinates.
- **Resolving artifacts:** use Maven Resolver and repository metadata.
- **Verifying contents:** use checksums/provenance, not "equivalent-looking versions".

## 13. Runnable Java 17 Example: Using ComparableVersion

To avoid guessing orderings, we can write a Java program using **org.apache.maven.artifact.versioning.ComparableVersion** from the **maven-artifact** library. This API illustrates Maven's comparator; **it is not a required dependency for normal Java applications**.

The example pins **maven-artifact:3.9.9**, JDK 17+, Maven 3.9+, and uses the Exec Maven Plugin to run the main method.

### 13.1. Project Structure

~~~text
maven-version-order-demo/
├── pom.xml
└── src/
    ├── main/java/com/example/versions/VersionOrderDemo.java
    └── test/java/com/example/versions/VersionOrderTest.java
~~~

### 13.2. Complete pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>maven-version-order-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.maven</groupId>
            <artifactId>maven-artifact</artifactId>
            <version>3.9.9</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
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
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Note:** **maven-artifact** is a Maven library placed on this example's classpath to **invoke the comparator directly**. Using Maven APIs inside a normal application merely to compare versions should be weighed carefully; if you only need POM dependency resolution, Maven handles that during the build and the application does not need to import this API.

### 13.3. Main Class to Print Comparison Results

Create **src/main/java/com/example/versions/VersionOrderDemo.java**:

~~~java
package com.example.versions;

import org.apache.maven.artifact.versioning.ComparableVersion;

public final class VersionOrderDemo {

    private VersionOrderDemo() {
    }

    public static int compare(String left, String right) {
        ComparableVersion a = new ComparableVersion(left);
        ComparableVersion b = new ComparableVersion(right);
        return Integer.signum(a.compareTo(b));
    }

    private static void show(String left, String right) {
        int value = compare(left, right);
        String sign = value < 0 ? "<" : value > 0 ? ">" : "=";
        System.out.println(left + " " + sign + " " + right);
    }

    public static void main(String[] args) {
        show("1.9", "1.10");
        show("1.0.0-alpha1", "1.0.0-beta1");
        show("1.0.0-beta1", "1.0.0-rc1");
        show("1.0.0-rc1", "1.0.0");
        show("1.0.0", "1.0.0-sp1");
        show("1.0.0", "1.0.0-foo");
        show("1.0", "1.0.0");
        show("1.0.0-rc1", "1.0.0-RC1");
        show("1.0.0-foo2", "1.0.0-foo10");

        boolean sameOrder =
                compare("1.0.0+build.1", "1.0.0+build.2") == 0;
        System.out.println("Maven ignores +build metadata: " + sameOrder);
    }
}
~~~

The **compare** method returns -1, 0, or 1 according to `compareTo`. It does not redefine version rules, instead calling `ComparableVersion` directly. The **show** method prints `<`, `=`, or `>`.

### 13.4. JUnit 5 Tests Confirming Key Rules

Create **src/test/java/com/example/versions/VersionOrderTest.java**:

~~~java
package com.example.versions;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class VersionOrderTest {

    @Test
    void numericSegmentsAreComparedNumerically() {
        assertTrue(VersionOrderDemo.compare("1.9", "1.10") < 0);
    }

    @Test
    void releaseAliasesAndTrailingZerosCanCompareEqual() {
        assertEquals(0, VersionOrderDemo.compare("1", "1.0.0"));
        assertEquals(0, VersionOrderDemo.compare("1-ga", "1"));
    }

    @Test
    void knownQualifiersFollowMavenOrdering() {
        assertTrue(VersionOrderDemo.compare("1.0.0-rc1", "1.0.0") < 0);
        assertTrue(VersionOrderDemo.compare("1.0.0", "1.0.0-sp1") < 0);
    }

    @Test
    void unexpectedSemverAssumptionsAreDetected() {
        assertTrue(VersionOrderDemo.compare("1.0.0", "1.0.0-foo") < 0);
        assertEquals(0,
                VersionOrderDemo.compare("1.0.0-rc1", "1.0.0-RC1"));
        assertNotEquals(0,
                VersionOrderDemo.compare(
                        "1.0.0+build.1", "1.0.0+build.2"));
    }
}
~~~

The last test is especially important: it does not attempt to test SemVer using Maven code, but **highlights places that diverge from SemVer assumptions**. The demo build requires no Internet access once Maven has cached all plugins/dependencies compatibly, though the first run may resolve artifacts from repositories.

### 13.5. Run Commands and Output

From **maven-version-order-demo**:

~~~bash
mvn -version
mvn clean test
mvn -q compile exec:java -Dexec.mainClass=com.example.versions.VersionOrderDemo
~~~

The second command runs **four JUnit tests**, expected to yield **0 failures, 0 errors** when the environment and dependencies are healthy. The last command invokes the **Exec Maven Plugin** to run the Java class with the classpath Maven built, rather than manually assembling a classpath.

**Stdout lines from the main method**:

~~~text
1.9 < 1.10
1.0.0-alpha1 < 1.0.0-beta1
1.0.0-beta1 < 1.0.0-rc1
1.0.0-rc1 < 1.0.0
1.0.0 < 1.0.0-sp1
1.0.0 < 1.0.0-foo
1.0 = 1.0.0
1.0.0-rc1 = 1.0.0-RC1
1.0.0-foo2 < 1.0.0-foo10
Maven ignores +build metadata: false
~~~

**This is the output of the main method**, excluding any logs Maven/Exec Plugin may emit. Passing **-q** reduces Maven logs, which does not mean every environment will display strictly 10 lines with zero warnings.

If the Maven artifact library is upgraded, re-run the tests; the version comparator itself is what needs verification, rather than assuming ordering stays immutable across all future tool releases.

## 14. How to Test Version Order Directly Using the Maven Distribution

The Apache Maven POM Reference describes a version-order testing tool inside the Maven distribution, invocable via **maven-artifact-<version>.jar** in the **lib** directory (when that JAR has the corresponding entrypoint).

Illustrative syntax on an eligible distribution:

~~~bash
java -jar /path/to/apache-maven/lib/maven-artifact-3.9.9.jar 1 1.0 1.0.0
~~~

**This path is an example**, not a command to copy verbatim on every OS or every Maven installation. You must locate the actual path/version of the Maven Artifact JAR; different distributions or installation methods may use different layouts. The Java approach in Section 13 is clearer when you need to run tests against a dependency version pinned in a project.

When comparing **multiple unusual version pairs**, running the real comparator is far better than inferring solely from SemVer text.

## 15. How to Check the Actual Version Selected by the Resolver

For Maven projects with real dependencies, check with dependency graph tools:

~~~bash
mvn help:effective-pom
mvn dependency:tree
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

- **effective-pom** shows dependencies/dependencyManagement/plugin configuration merged from parents and active profiles.
- **dependency:tree** shows actual dependencies on tree paths and selected versions; many plugin versions also support options to show omitted versions.
- **includes** filters the artifact name to investigate. In examples, replace it with your project's real coordinates.
- For **SNAPSHOTs/ranges**, check repositories and update policies; output at two different times can differ.
- **-U** can change metadata/SNAPSHOT update behavior per Maven policy; do not mistake it for "upgrade all dependencies to the highest version".

If you suspect a dependency version changed because of a BOM import or parent dependencyManagement, inspect **effective-pom** first, then compare **dependency:tree** and resolution logs. Do not look only at the direct declaration in one child module.

### Parent Version, Plugin Version, and Dependency Version Must All Be Pinned

A build might pin application versions while leaving plugin versions unpinned. Even then, environment or repository changes can affect build outcomes. Manage versions of compiler, Surefire/Failsafe, JAR plugin, dependencies, and parent BOMs consistently per project policy.

**SemVer does not make builds reproducible on its own.** Reproducibility requires fixed dependencies, artifact provenance, consistent Maven/JDK setup, repositories, plugin versions, and controlled environments.

## 16. Version Selection Rules in Real Projects

A practical checklist:

1. **Identify the artifact** by **groupId:artifactId[:type[:classifier]]** and the version to resolve; never read version numbers detached from artifact identity.
2. **Accurately distinguish concrete versions and ranges.** If using ranges, write closed/open bounds explicitly and watch qualifiers near bounds.
3. **Do not assume every version is valid SemVer 2.0.** Maven allows extra numeric segments, qualifiers, and alternate spellings.
4. **Do not treat every suffix after `-` as a prerelease older than stable.** Check the well-known qualifier list and the placement of unknown qualifiers.
5. **Do not assume build metadata after `+` is ignored** in the Maven comparator.
6. **Do not rely on case-sensitive comparison** like SemVer for Maven; avoid mixing case in qualifiers.
7. **Do not treat `compareTo == 0` as the same artifact.** Check the exact version string and repository coordinates.
8. **Verify SNAPSHOT policies.** Dynamic snapshots are not immutable releases.
9. **Use dependencyManagement/BOM for approved versions** in multi-module builds; prefer tested managed upgrades.
10. **Check mediation.** Nearest definition and dependency management can outweigh which version has the largest number.
11. **Keep API compatibility separate from comparison order.** A major bump is a publisher's promise if they follow SemVer, not a rule Maven enforces.
12. **Test the real comparator** on unusual strings like vendor qualifiers or metadata.
13. **Read release notes/migration guides** before minor/major upgrades, especially for major frameworks/plugins.
14. **Verify the final classpath** with dependency trees and application tests, not POM XML alone.
15. **Pin build tools/plugins and inspect outputs** on CI for critical release artifacts.

## 17. Common Mistakes When Assuming Maven Follows SemVer

| Symptom | Wrong Assumption | How to Handle |
| --- | --- | --- |
| Version **1.10** treated as older than **1.9** in a script | Comparing strings via lexical sort | Use `ComparableVersion` or an appropriate comparator |
| **1.0.0-foo** assumed to be a prerelease lower than **1.0.0** | Applying SemVer 2.0 rules to unknown qualifiers | Check Maven qualifier ordering |
| **1.0.0-sp1** selected despite preferring stable | Thinking every `-xxx` suffix is lower than stable | Treat **sp** as a Maven qualifier higher than release |
| **1.0.0+ci.1** and **1.0.0+ci.2** given different ordering | Thinking Maven ignores `+build` metadata | Do not use `+` expecting SemVer precedence |
| **1.0** and **1.0.0** compare equal | Thinking every string has a distinct rank | Distinguish comparison from artifact identity |
| Declaring **[1.0,2.0)** still picks up **2.0-rc1** | Understanding range as "any major 1" | Check bounds under Maven's comparator |
| A lower dependency version is selected | Thinking Maven always picks highest version | Check nearest-wins, dependencyManagement, BOM |
| Artifact changes between two CI runs with identical POM | Relying on SNAPSHOT/range/metadata updates | Use pinned release versions/provenance |
| Local Machine A passes, CI fails with a different version | Profiles/settings/repos/mirrors update differently | Compare effective POM, tree, Maven/JDK |
| Dependency tree lacks the expected version | Version managed by parent/BOM | Check effective dependencyManagement |
| A minor release breaks API compatibility | Blindly trusting publishers follow SemVer | Read changelogs and run integration tests |
| Non-Maven tool sorts differently from Maven | Each ecosystem has its own rules | Use the comparator matching the system performing resolution |

## 18. Self-Assessment Exercises

**Question 1:** In Maven, between **1.0.0-alpha1** and **1.0.0-beta1**, which comes later?

**Answer:** **1.0.0-beta1** comes later because beta is higher than alpha in the well-known qualifier order.

**Question 2:** Is **1.0.0-rc1 < 1.0.0** true?

**Answer:** Yes in Maven; the `rc` qualifier precedes an unqualified version.

**Question 3:** Does **1.0.0-sp1** precede **1.0.0** because it has a hyphen `-`?

**Answer:** No. Maven has a special ordering **sp > release**, differing from SemVer 2.0's prerelease rule.

**Question 4:** Maven compares **1.0.0** with **1.0** and returns 0. Is it guaranteed that both versions' repositories contain the same JAR?

**Answer:** No. `compareTo == 0` concerns ordering only; artifact version strings and repository paths can differ.

**Question 5:** Under SemVer 2.0, do **1.2.3+ci.1** and **1.2.3+ci.2** differ in precedence?

**Answer:** No; SemVer ignores build metadata. However, Maven's comparator does not apply that rule verbatim.

**Question 6:** Can range **[1.0,2.0)** accept **2.0-rc1**?

**Answer:** Yes. Because **2.0-rc1 < 2.0**, it can sit below the open upper bound.

**Question 7:** Two libraries transitively request the same artifact at **2.7** and **2.9**. Does Maven always choose 2.9?

**Answer:** No. Dependency mediation follows nearest definition and declaration order, and can be overridden by dependencyManagement/hard requirements.

**Question 8:** Does using **1.4.0-SNAPSHOT** in a release POM guarantee repeated builds produce identical bytes?

**Answer:** No. SNAPSHOTs are typically artifacts that vary over time and with repository metadata.

**Question 9:** Can the string **1.2.3.4** be used as a Maven version?

**Answer:** Maven can compare strings with multiple numeric components; that does not mean it is valid SemVer 2.0.

**Question 10:** If a library is versioned **3.0.0**, has its API definitely broken backward compatibility?

**Answer:** No. That is a semantic convention publishers may or may not follow. Maven resolves strictly by coordinates and version rules, without proving API contents.

## References

- [Apache Maven — POM Reference: Dependency Version Requirement Specification and Version Order Specification](https://maven.apache.org/pom.html#version-order-specification)
- [Apache Maven — POM Reference: version requirements](https://maven.apache.org/pom.html#dependency-version-requirement-specification)
- [Apache Maven Artifact API — ComparableVersion](https://maven.apache.org/ref/3-LATEST/apidocs/org/apache/maven/artifact/versioning/ComparableVersion.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Semantic Versioning 2.0.0 Specification](https://semver.org/spec/v2.0.0.html)
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
