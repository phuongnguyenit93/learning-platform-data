# Non-resolvable parent POM and Incorrect relativePath in Maven

## 1. Where Does the Error Occur and Why Does Maven Stop Early?

In Maven, a child project can declare a **parent POM** to inherit `groupId`, `version`, properties, dependencyManagement, pluginManagement, or build configuration. Maven must **locate and read the parent POM** before it can build the child project's effective model. If this step fails, Maven may stop right during **Scanning for projects**, before `compile`, `test`, or `package`.

Two common messages:

```text
[FATAL] Non-resolvable parent POM for com.example:sample-app:1.0.0:
Could not find artifact com.example:sample-parent:pom:1.0.0
and 'parent.relativePath' points at wrong local POM
```

or:

```text
[FATAL] Non-resolvable parent POM for com.example:sample-app:1.0.0:
Could not transfer artifact com.example:sample-parent:pom:1.0.0
from/to company-releases (https://repo.example.org/releases):
status code: 401, reason phrase: Unauthorized
and 'parent.relativePath' points at no local POM
```

**These are illustrative logs, not real errors collected from a project.** In particular, the message can have *two halves*: unable to resolve the parent from a repository **and** `relativePath` could not find the right parent POM in the checkout. Do not look only at the phrase `wrong local POM` and blindly edit the path, because the root cause may be wrong GAV coordinates, an unpublished parent, a wrong repository/mirror, authentication, DNS/TLS, or cache.

This guide covers the diagnostic branches for **unresolvable parent POM** and **incorrect `relativePath`**, with a runnable Java 17 multi-module Maven example, the option of using a parent POM in the checkout, the option of fetching the parent from a repository, repository/settings checks, cache errors, and how to confirm the fix is correct.

## 2. Distinguishing Parent, Aggregator, and Dependency

These are three related roles, but they are **not synonymous**.

| Concept | Where declared? | Effect |
| --- | --- | --- |
| **Parent POM** | Inside `<parent>` of child | Inherits model/configuration from the parent |
| **Aggregator** | Inside `<modules>` of root | Groups modules into a single Maven reactor build |
| **Dependency** | Inside `<dependencies>` | Provides artifacts on the classpath/dependency graph |
| **BOM** | Inside `dependencyManagement`, `type=pom`, `scope=import` | Imports version management; not a `parent` |

A root POM can serve as both parent and aggregator, but:
- `<modules>` **does not automatically make root the parent** of a child if the child does not declare `<parent>`.
- `<parent>` **does not automatically make a child a module in the reactor** if the aggregator does not list it.
- A library JAR cannot replace a parent POM's role simply by placing it in `<dependencies>`.
- An imported BOM's POM is not located via `<parent><relativePath>`.

**Parent packaging:** a parent/configuration-only POM typically sets `<packaging>pom</packaging>`. If `<packaging>` is omitted, Maven defaults to `jar`; that is not the standard way to publish a parent-only POM. Ensure the parent artifact in the repository has the **`pom` extension**, for example:

```text
com/example/build/company-parent/2.4.0/company-parent-2.4.0.pom
```

The Maven repository path is formed by converting dots in `groupId` to slashes, followed by `artifactId`, `version`, and the corresponding filename. A repository artifact that only has a JAR without a matching POM cannot resolve the parent model.

## 3. In What Order Does Maven Search for the Parent?

Per the Maven Model Reference, a child declares:

```xml
<parent>
    <groupId>com.example.build</groupId>
    <artifactId>company-parent</artifactId>
    <version>2.4.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
```

Conceptual process:

1. **Filesystem:** checks the path from the **child POM** location to the parent POM via `relativePath`.
2. **Local Maven repository:** looks up the parent POM matching `groupId:artifactId:version` in the local repository.
3. **Configured remote repositories:** if needed, resolves from the appropriate Maven repositories/mirrors.

**All three GAV coordinates in `<parent>` are required and must match the located POM.** If a file at `relativePath` exists but its `groupId`, `artifactId`, or `version` does not match, Maven cannot accept it as the requested parent and falls back to searching repositories. Hence you may see the warning `parent.relativePath points at wrong local POM` **even though `../pom.xml` exists**.

### 3.1. Which directory is `relativePath` calculated from?

**From the directory containing the child's `pom.xml`**, not from the shell working directory, the aggregator root project, or the Maven local repository.

Example:

```text
workspace/
├── pom.xml                   (company-parent)
└── services/
    └── billing/
        └── pom.xml           (child)
```

From `services/billing/pom.xml`:
- `../pom.xml` points to `services/pom.xml` (**wrong**, because that file does not exist).
- `../../pom.xml` points to `workspace/pom.xml` (**correct**).

If you stand in `workspace` and run `mvn -f services/billing/pom.xml validate`, `relativePath` is still resolved relative to `services/billing/pom.xml`; it **does not change based on the current working directory**.

### 3.2. When `relativePath` is omitted

By default, Maven assumes:

```xml
<relativePath>../pom.xml</relativePath>
```

Therefore, a layout where the parent sits immediately above the child is the convenient case:

```text
repo/
├── pom.xml              (parent)
└── child/
    └── pom.xml          (child)
```

In this layout, you can **omit `<relativePath>`** or write `../pom.xml` explicitly. However, if the child is two or more directory levels deep, omitting it does not mean Maven will automatically search arbitrary ancestors.

### 3.3. When `<relativePath/>` is used

```xml
<relativePath/>
```

**An empty value disables checking for the parent POM via a relative filesystem path**, instructing Maven to resolve the parent via repositories. It **does not**:
- disable inheritance;
- disable `<parent>`;
- automatically download a non-existent parent;
- turn wrong GAV settings into valid ones;
- fix HTTP 401, 403, or a mirror missing the parent.

Use an empty value when the parent is an **external/corporate parent already properly installed/deployed** and you **do not want** Maven to accidentally pick up an unrelated `../pom.xml` in the checkout.

**Do not use `<relativePath/>` as a knee-jerk reaction to every local parent error.** If the parent's source lives in the same repository and has not been published yet, you can turn a simple path fix into an “artifact not found” error.

## 4. Quick-Reference Table for Message Types

| Message/symptom | Hypothesis to check | What not to do immediately |
| --- | --- | --- |
| `parent.relativePath points at wrong local POM` | File at path does not have the requested parent GAV | Delete all of `.m2` |
| `parent.relativePath points at no local POM` | Path wrong/missing, or intentionally repository-only | Arbitrarily change parent version |
| `Could not find artifact ...:pom:...` | Parent not installed/deployed, wrong GAV, missing repository | Add random repositories |
| `401 Unauthorized` | Missing/wrong credentials, server id/mirror | Put password in `pom.xml` |
| `403 Forbidden` | Account/token lacks permission or policy blocked | Disable TLS/auth |
| `404 Not Found` | GAV/version unpublished, wrong URL, snapshots policy | Run `-U` in an endless loop |
| `Unknown host`, timeout | DNS/proxy/VPN/network | Edit local path if parent is remote |
| `PKIX path building failed` | SSL truststore/TLS/proxy certificate | Disable certificate verification |
| `Cannot access ... in offline mode` | Parent not in local repository when using `-o` | Expect Maven to download offline |
| `resolution is not reattempted until update interval` | Negative lookup result cached | Delete the entire repository |
| `Non-parseable POM` | XML syntax error, different from parent resolution | Use `-U` to fix XML |

**Read both `Caused by` and the repository id/URL in the error.** A `parent.relativePath ...` line can accompany a primary remote failure. Proper diagnosis requires determining whether the parent **should come from the filesystem or a repository** first.

## 5. Minimal, Low-Impact Diagnostic Workflow

### Step 1. Record the environment and failing command

```bash
mvn -version
java -version
mvn -B -ntp validate
```

If the last command fails due to the parent, **that is expected**. Keep the original log, and note the child project name, parent GAV, and failure reason. `validate` is chosen because it is simple and sufficient to force Maven to build the model; `clean package` is unnecessary for parent analysis.

Verify the shell is in the exact folder containing the failing project POM. In a workspace with multiple POMs, use `-f` to target accurately:

```bash
mvn -B -ntp -f services/billing/pom.xml validate
```

Here `services/billing/pom.xml` is an **illustrative path** for the layout in section 3, not a file created in this article's main code example.

### Step 2. Check `<parent>` in the child POM

Locate:

```xml
<parent>
    <groupId>com.example.build</groupId>
    <artifactId>company-parent</artifactId>
    <version>2.4.0</version>
    <relativePath>../../pom.xml</relativePath>
</parent>
```

This is a **fragment** for a parent layout two levels up, not a complete POM. Check:
- Exact `groupId`, `artifactId`, `version` (distinguish snapshot vs. release).
- Do not confuse the aggregator's artifact name with another module's name.
- Verify the local parent file at the expected path actually exists.
- If the child declares an empty `<relativePath>`, verify the parent exists in repositories.
- Do not assume changing the child's `<version>` automatically changes the parent's `<version>`.

**Important:** Parent coordinates must be provided directly per the model, not via arbitrary property interpolation inside `<parent>`. Maven CI-friendly versions have supported exceptions such as `${revision}`, but in ordinary troubleshooting cases you should use literal versions to avoid introducing another variable.

### Step 3. If using a local parent, verify the target file and GAV

Example layout:

```text
workspace/
├── pom.xml
└── services/
    └── billing/
        └── pom.xml
```

From `services/billing`:

```bash
ls -l ../../pom.xml
```

On Windows PowerShell:

```powershell
Test-Path -LiteralPath "../../pom.xml"
```

After confirming existence, **open the parent POM and compare its GAV**, not just the filename. A `pom.xml` at the right directory depth belonging to a different project is **not the right parent**.

### Step 4. If using a repository parent, locate the exact artifact GAV

Example parent:

```text
com.example.build:company-parent:pom:2.4.0
```

Default Maven local repository path on Linux/macOS:

```text
~/.m2/repository/com/example/build/company-parent/2.4.0/company-parent-2.4.0.pom
```

However, Maven can use a different local repo via `settings.xml` or `-Dmaven.repo.local`. Therefore, inspect the **actual repository** rather than concluding a missing file in `~/.m2` means Maven lacks the artifact.

If the parent lives only in a private repository:
- Is the repository URL correct and accessible?
- Is the release/snapshot repository policy right?
- Is the settings profile active?
- Is a mirror intercepting/redirecting to a repository lacking the artifact?
- Are credentials sent to the right repository/mirror id?
- Has that parent version actually been deployed successfully?

### Step 5. Run targeted diagnostics

```bash
mvn -B -ntp -e validate
```

When repository resolution details are needed:

```bash
mvn -B -ntp -X validate
```

**Caution:** `-X` can log extensive repository/proxy/environment details. Do not share raw debug logs without reviewing for internal URLs, tokens, usernames, and sensitive data.

Do not use `help:effective-pom` as your first rescue step when the child model itself cannot be built: **the Help Plugin goal must also go through reading the project model** in project-based contexts. Only inspect the effective POM **after fixing parent resolution**.

## 6. Runnable Java 17 Example: Parent Two Levels Up

Let us create a Maven reactor with a root aggregator/parent and two modules located inside `modules/`. This example demonstrates the proper `relativePath` when child POMs sit **two levels below** the parent POM.

### 6.1. Directory tree

```text
parent-path-lab/
├── pom.xml                             (parent + aggregator)
└── modules/
    ├── util/
    │   ├── pom.xml                     (child, parent ../../pom.xml)
    │   └── src/
    │       ├── main/java/com/example/diagnostics/util/TextUtil.java
    │       └── test/java/com/example/diagnostics/util/TextUtilTest.java
    └── app/
        ├── pom.xml                     (child, parent ../../pom.xml)
        └── src/main/java/com/example/diagnostics/app/Main.java
```

**Level-counting note:**
- From `modules/util/pom.xml`, `../pom.xml` points to `modules/pom.xml` (**does not exist**).
- `../../pom.xml` points to `parent-path-lab/pom.xml` (**correct**).
- From `modules/app/pom.xml`, `../../pom.xml` is also needed.

This setup represents a very common real-world case where a module is moved from `root/app` to `root/modules/app` without updating the parent relative path.

### 6.2. Complete `parent-path-lab/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.diagnostics</groupId>
    <artifactId>parent-path-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <name>Parent Path Lab</name>

    <modules>
        <module>modules/util</module>
        <module>modules/app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.jupiter.version>5.11.4</junit.jupiter.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>${junit.jupiter.version}</version>
                <scope>test</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.14.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.5.4</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-resources-plugin</artifactId>
                    <version>3.3.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

**This is the complete root POM**, serving two roles:
1. **Parent** declared by both child POMs in `<parent>`.
2. **Aggregator** listing modules via `<modules>`.

Maven compiler release 17 and UTF-8 encoding are inherited. `dependencyManagement` only **manages** JUnit version/scope; it does not automatically add the JUnit dependency to every child. `pluginManagement` manages versions for lifecycle-executed goals.

### 6.3. Complete `parent-path-lab/modules/util/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.diagnostics</groupId>
        <artifactId>parent-path-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../../pom.xml</relativePath>
    </parent>

    <artifactId>parent-util</artifactId>
    <packaging>jar</packaging>
    <name>Parent Util</name>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
        </dependency>
    </dependencies>
</project>
```

Exact three coordinates in `<parent>`:
- Group `com.example.diagnostics`;
- Artifact `parent-path-lab`;
- Version `1.0.0`.

Correct path `../../pom.xml`. The child inherits `groupId` and `version` if not declared explicitly.

### 6.4. Complete `parent-path-lab/modules/app/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.diagnostics</groupId>
        <artifactId>parent-path-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../../pom.xml</relativePath>
    </parent>

    <artifactId>parent-app</artifactId>
    <packaging>jar</packaging>
    <name>Parent App</name>

    <dependencies>
        <dependency>
            <groupId>com.example.diagnostics</groupId>
            <artifactId>parent-util</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
```

App has a Maven dependency on Util. When building the reactor from root, Maven determines the order:
`parent-path-lab` (parent) → `parent-util` → `parent-app`.

Running from root ensures the dependency module is available in the same reactor. It **does not replace declaring the correct parent relativePath**, because Maven must build each module's model before running goals.

### 6.5. `modules/util/src/main/java/com/example/diagnostics/util/TextUtil.java`

```java
package com.example.diagnostics.util;

import java.util.Locale;

public final class TextUtil {

    private TextUtil() {
    }

    public static String normalize(String input) {
        if (input == null || input.isBlank()) {
            return "GUEST";
        }
        return input.strip().toUpperCase(Locale.ROOT);
    }
}
```

The code uses Java 17. `Locale.ROOT` ensures uppercase conversion does not depend on the machine's default locale.

### 6.6. `modules/util/src/test/java/com/example/diagnostics/util/TextUtilTest.java`

```java
package com.example.diagnostics.util;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class TextUtilTest {

    @Test
    void trimsAndNormalizes() {
        assertEquals("MAVEN", TextUtil.normalize("  maven  "));
    }

    @Test
    void handlesBlank() {
        assertEquals("GUEST", TextUtil.normalize("   "));
    }

    @Test
    void handlesNull() {
        assertEquals("GUEST", TextUtil.normalize(null));
    }
}
```

These are **3 JUnit Jupiter tests**, running in the Util module. When the POMs are complete and Maven resolves JUnit, Surefire will run 3 tests, expecting zero failures or errors.

### 6.7. `modules/app/src/main/java/com/example/diagnostics/app/Main.java`

```java
package com.example.diagnostics.app;

import com.example.diagnostics.util.TextUtil;

public final class Main {

    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Parent resolved: " + TextUtil.normalize("  maven  "));
        System.out.println("Blank fallback: " + TextUtil.normalize("   "));
    }
}
```

### 6.8. Build and run from root

Requirements: **JDK 17+**, Maven compatible with the pinned plugins, and repository access to download plugins/JUnit if not already in the local cache.

```bash
mvn -version
mvn -B -ntp clean verify
```

You should see the reactor `Parent Path Lab`, `Parent Util`, `Parent App`, 3 tests run in Util, and JARs generated:
- `modules/util/target/parent-util-1.0.0.jar`;
- `modules/app/target/parent-app-1.0.0.jar`.

Run on Linux/macOS:

```bash
java -cp "modules/app/target/classes:modules/util/target/classes" com.example.diagnostics.app.Main
```

Windows PowerShell:

```powershell
java -cp "modules/app/target/classes;modules/util/target/classes" com.example.diagnostics.app.Main
```

**Exact stdout of the Java main**, excluding Maven logs:

```text
Parent resolved: MAVEN
Blank fallback: GUEST
```

The app POM does not configure an executable `Main-Class` and does not build a fat JAR, so **do not run `java -jar modules/app/target/parent-app-1.0.0.jar` expecting the demo to run**.

## 7. Case 1: Wrong `relativePath` When Moving a Module

In the section 6 layout, if copied by mistake from a project whose child sits directly under root:

```xml
<parent>
    <groupId>com.example.diagnostics</groupId>
    <artifactId>parent-path-lab</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
```

then from `modules/app/pom.xml` it points to `modules/pom.xml`, instead of the root `pom.xml`.

**Possible outcomes:**
- If `modules/pom.xml` **does not exist** and parent `com.example.diagnostics:parent-path-lab:pom:1.0.0` **is not in repositories yet**, Maven reports `Non-resolvable parent POM` with `points at no local POM`.
- If `modules/pom.xml` exists but is a POM with a **different GAV**, Maven may warn `points at wrong local POM`; if the repository fallback also lacks the parent, the build fails.
- If the right parent was previously installed/deployed, Maven may still resolve it from the repository and succeed, masking the wrong path. Thus **a single passing build on a developer's machine does not prove the local path is right**.

**Proper fix when the parent is in the checkout:**

```xml
<relativePath>../../pom.xml</relativePath>
```

Then run from the root project:

```bash
mvn -B -ntp clean verify
```

Do not change the parent groupId/artifactId/version just to match an accidental POM file at the wrong path. The declared parent is **a contract** and must match the intended parent.

### When CI builds have a different directory layout

A local parent path only works if the checkout/monorepo has the **matching structure**. Do not use absolute paths like `C:\Users\Alice\projects\parent\pom.xml` or `/home/alice/private-parent/pom.xml` in a shared POM.

If CI checks out only a child module separately, your options are:
- Check out the parent source in the expected layout and keep the relative path;
- Or publish/install the parent POM and use repository-only resolution.

Copying only a child module without the parent POM **is a change in inputs**, not Maven “forgetting the parent”.

## 8. Case 2: Local File Exists but Has the Wrong GAV

Suppose:

```text
repo/
├── pom.xml                  (artifactId=some-other-parent, version=9.0)
└── child/pom.xml            (parent=company-parent:2.4.0)
```

`child/pom.xml` uses the default `../pom.xml`, and `repo/pom.xml` **does exist**. However, it is a different POM; Maven must reject the non-matching candidate and look up `company-parent:2.4.0` in repositories.

Therefore, the error:

```text
'parent.relativePath' points at wrong local POM
```

does not necessarily mean the path has syntax errors or the file cannot be opened. It specifically means **the file at that path is not the parent with the declared GAV**.

**Fix options:**
- If the right parent is elsewhere in the checkout, specify the actual path.
- If the parent is supposed to come from a repo, use `<relativePath/>`.
- If the child's parent GAV has a typo, fix the version/coordinates per design.
- If the POM at the path fails because someone renamed artifactId, do not change GAVs arbitrarily without checking the parent hierarchy.

Separating **layout** (where the file is) from **identity** (what `groupId:artifactId:version` is) helps avoid fixing the wrong thing.

## 9. Case 3: Parent Lives in a Maven Repository, Not in the Checkout

For a published corporate/external parent, a reasonable fragment is:

```xml
<parent>
    <groupId>com.example.build</groupId>
    <artifactId>company-parent</artifactId>
    <version>2.4.0</version>
    <relativePath/>
</parent>
```

**This is a fragment**, not a complete POM. It expresses the intent to always resolve the parent through local/remote repositories without trying `../pom.xml`.

The parent must exist as:

```text
com.example.build:company-parent:pom:2.4.0
```

in the local Maven repository or an accessible configured remote repository. If the artifact has never been deployed and is absent from Maven's local cache, using `<relativePath/>` **certainly will not conjure up the artifact**.

### 9.1. Intentionally installing the parent POM into the local repository

With an **already available** parent source project, you can run at the parent root:

```bash
mvn -B -ntp -N install
```

`-N` (non-recursive) builds only the current root POM without building child modules; this fits when you need to install the **parent POM** first so an independent child checkout can resolve the parent from the local repo.

For the section 6 example, you can run inside `parent-path-lab`:

```bash
mvn -B -ntp -N install
```

and then test a child with `<relativePath/>` in a **practice copy**. However:
- If `parent-app` depends on `parent-util`, building app fully still requires installing util or building a reactor containing util.
- `-N install` installs only the parent POM; it does **not** publish child JARs.
- Local install does not help **other CI machines** unless CI also receives the exact parent artifact.
- To distribute a shared parent, you must **deploy** it to a managed repository via a release process, not just install it on one machine.

### 9.2. Maven repository is not a plugin repository

A parent POM is a **project POM artifact**. When Maven resolves a parent, it needs appropriate `<repositories>` or repository profiles in settings. **`<pluginRepositories>` is only for Maven plugins** and is not how you add locations to look up parent POMs.

If a company parent resides only in Nexus/Artifactory/a private repository, configure the repository/mirror properly and put credentials outside the POM. Do not add a plugin repository and expect the parent to download.

## 10. Case 4: Remote Repository, Mirror, and Authentication

A child has the right parent GAV and an empty `relativePath`, yet Maven reports `401`, `403`, `not found`, or timeout. That is the **repository resolution branch**, not a local relativePath error.

### 10.1. Repositories and settings

Maven selects repositories from effective settings/build model and applies mirrors before downloading artifacts. Common causes:
- Wrong repository URL or mirror pointing to a host that does not proxy the parent.
- Repository profile not active.
- Only `pluginRepositories` configured, missing a repository for POM artifacts.
- Policy disallows downloading SNAPSHOTs from a releases-only repository.
- `settings.xml` lacks matching credentials for the repository/mirror.
- Network requires VPN, proxy, or TLS truststore.
- That parent version has not been published to that repository yet.

**Do not put username/password directly in `pom.xml`.** Use Maven user/global settings, CI secrets, or a repository manager. The `server` declaration must match **the actual repository id Maven connects to**, including a mirror's id if it replaces the original repository.

Example **illustrative `settings.xml` snippet**, where `repo.example.org` is a sample URL only:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <servers>
        <server>
            <id>company-releases</id>
            <username>${env.MAVEN_REPO_USER}</username>
            <password>${env.MAVEN_REPO_TOKEN}</password>
        </server>
    </servers>

    <profiles>
        <profile>
            <id>company-repo</id>
            <repositories>
                <repository>
                    <id>company-releases</id>
                    <url>https://repo.example.org/releases/</url>
                    <releases>
                        <enabled>true</enabled>
                    </releases>
                    <snapshots>
                        <enabled>false</enabled>
                    </snapshots>
                </repository>
            </repositories>
        </profile>
    </profiles>

    <activeProfiles>
        <activeProfile>company-repo</activeProfile>
    </activeProfiles>
</settings>
```

**This is a sample settings file**; do not place real credentials in lessons. Environment variables only work if the environment actually provides them. In Maven 3.10+ and Maven 4, security also checks **repository origins** for credentials; do not loosen security scopes recklessly to bypass errors. Consult the Settings Reference for your Maven version.

Do not overwrite real settings without knowing which mirrors/profiles/proxies your organization uses. In production, copy/edit settings per company policy, use a secret manager, and ensure HTTPS/TLS.

### 10.2. Mirrors can change the target repository

If user settings have a mirror `<mirrorOf>*</mirrorOf>`, Maven can route **all repository requests** through that repository manager. If the manager does not proxy/host the private parent, even if the child POM declares the right repository, Maven still gets 404.

Check:
- Mirror id, `mirrorOf`, URL;
- `server.id` credentials matching the actual mirror/repository id;
- Whether the parent GAV exists on the target host;
- Whether the repository group includes the required hosted releases/snapshots.

**Do not use unencrypted `http` or disable TLS verification just to get a green build.** Fix the truststore, proxy, repository manager, and credentials per policy.

### 10.3. Inspecting effective settings

Once you have a healthy project/location capable of running the Help Plugin, you can run:

```bash
mvn -B -ntp help:effective-settings -Doutput=effective-settings.xml
```

If **the child model is failing on the parent**, running the Help Plugin directly inside the child may also fail before the goal runs. Run from a minimal healthy POM or another project when you need to inspect effective settings; do not treat the Help Plugin's failure as proof that “settings are broken”.

Inspect these files/outputs because they may contain environment info/private URLs. Do not upload them publicly without review.

## 11. Case 5: Cached Failure from a Previous Resolution and `-U`

Maven Resolver can cache artifact-not-found/failed-transfer results in the local repository, typically via `*.lastUpdated` files, and refrain from retrying until the update interval elapses. Thus, right after a parent POM is deployed, Maven may still report:

```text
Failure to find com.example.build:company-parent:pom:2.4.0
was cached in the local repository, resolution will not be reattempted
until the update interval has elapsed
```

**Fix the real cause first**: has the parent been published, are the GAV and repository URL right, and is download permission granted?

Afterward, you can force Maven to recheck remote metadata/cached failures once:

```bash
mvn -B -ntp -U validate
```

`-U` makes Maven attempt updates per Resolver mechanics, but it **does not fix**:
- a mispointed `relativePath`;
- a typo in the parent GAV;
- an actually unpublished parent POM;
- repository 401/403;
- offline mode or broken DNS/TLS.

If you must clear cache, **target only the failing parent GAV artifact** after backing up/having permission. Do not delete the entire `~/.m2/repository` or a shared local repository, as it forces other projects to re-download everything and can mask the cause.

A safer temporary diagnostic is testing an **isolated local repo**:

```bash
mvn -B -ntp -Dmaven.repo.local=/tmp/maven-parent-probe validate
```

This is an example path for Linux/macOS; Maven will create/populate artifacts in this directory and may use the network. If download permission or repository auth is missing, the error remains. On Windows, use a temporary directory you own with appropriate path syntax.

**Do not repeat `mvn -U` blindly** when the real error is 401/404 or wrong POM coordinates.

## 12. Case 6: Failures That Only Occur on CI or After Moving a Project

Common patterns:

### 12.1. Developer has the parent in `.m2`, CI does not

A developer previously ran `mvn install` with the parent locally. The child has a wrong `relativePath` yet still picks up the cached parent from the repository, so the local build passes. Clean CI lacks the parent artifact, exposing the bug.

Fix depends on architecture:
- Repo contains parent source → fix `relativePath` properly and run from the reactor root.
- Corporate parent is published → declare the right parent GAV, `<relativePath/>`, and configure CI repository/auth.
- Parent is unpublished → add a valid publish/install step in the pipeline instead of relying on personal workstation cache.

### 12.2. Running a child from an isolated folder

A multi-module reactor needing sibling dependencies can build cleanly from root, yet `mvn -f modules/app/pom.xml package` fails to resolve `parent-util` if util is not installed. **That is a sibling dependency error**, different from a non-resolvable parent if the local parent path is already correct.

To build a selected module along with upstream modules in the reactor:

```bash
mvn -B -ntp -pl :parent-app -am verify
```

Run from the **aggregator root**. `-pl` selects App; `-am` builds required upstream modules in the reactor. It is useful **after parent models resolve properly**, not as a command to “patch” a wrong parent GAV.

### 12.3. Different monorepo checkout layouts

If CI checks out only `modules/app` without checking out the root `pom.xml`, `../../pom.xml` will no longer exist. That is a difference in **input filesystem layout**. You can use sparse checkout keeping the root parent and required modules, or consume the parent artifact from a repository if properly published.

**Do not hard-code absolute workstation paths** in `<relativePath>`, because the Maven build will break on every other machine.

### 12.4. New parent is a SNAPSHOT

Child example:

```xml
<parent>
    <groupId>com.example.build</groupId>
    <artifactId>company-parent</artifactId>
    <version>2.5.0-SNAPSHOT</version>
    <relativePath/>
</parent>
```

If the remote repository only allows releases, the SNAPSHOT will not be found. You need a repository with snapshots enabled and that version deployed, rather than switching to a non-existent release version just to pass the build. Within teams, distinguish **SNAPSHOT repository policy** from **cache update interval**.

### 12.5. Maven running offline

```bash
mvn -B -ntp -o validate
```

`-o` tells Maven to use only existing artifacts; if the parent has not been installed into the local repo, a repository-only parent cannot be downloaded from remote. You can retry online once network/credentials are available; if the environment must stay offline, pre-populate the local repository completely with the exact GAV.

## 13. Fixing the True Cause: Decision Tree

```text
Non-resolvable parent POM
|
+-- Is parent in the same checkout?
|   |
|   +-- Yes --> From child pom.xml determine the exact relativePath
|   |           --> Check if target file has matching parent GAV
|   |           --> Fix path or GAV per design
|   |           --> mvn validate from root
|   |
|   +-- No --> Has parent been installed/deployed?
|               |
|               +-- No --> Install/publish parent per release workflow
|               |
|               +-- Yes --> Use <relativePath/> when fetching only from repo
|                           --> Check actual local/remote repository
|
+-- Got 401/403? --> Check settings servers, repository/mirror id, permissions
|
+-- Got 404/not found? --> Check GAV, repository URL, releases/snapshots
|
+-- Timeout/TLS/DNS? --> Check VPN/proxy/truststore/connectivity
|
+-- Cached failure? --> Fix root cause first, try -U; clean exact artifact if needed
|
+-- Model resolved? --> Now run effective-pom, compile, tests, package
```

This is an illustrative text flow of branches, not an executable shell script.

### Safe operational sequence

1. **Save the original log and parent GAV**.
2. **Determine the intended parent source** (checkout vs. repo).
3. **Check file/GAV or repository/settings** depending on that source.
4. **Fix one condition backed by evidence**.
5. **Run `mvn validate`** to confirm passing the model-building step.
6. **Run `mvn clean verify`** to confirm the real build.
7. **Use `help:effective-pom`** after the model can be read to verify inheritance.
8. If CI fails uniquely, run with the same profiles/settings/toolchain and inspect checkout layout.

## 14. Memorable Diagnostic Commands

| Command | When to use | Notes |
| --- | --- | --- |
| `mvn -version` | Identify running Maven/JDK | Toolchain/version mismatch can hide bugs |
| `mvn -B -ntp validate` | Quick model check | No need to run tests |
| `mvn -B -ntp -e validate` | View moderate stacktrace | Does not fix parent automatically |
| `mvn -B -ntp -X validate` | Need resolver debugging | Log may expose sensitive metadata |
| `mvn -B -ntp -U validate` | Newly published parent/cached miss | Does not rescue wrong GAV/path |
| `mvn -B -ntp -N install` | Install root parent POM without building modules | Local repository only |
| `mvn -B -ntp -pl :parent-app -am verify` | Build App with upstream modules | Must run from reactor root |
| `mvn -B -ntp -o validate` | Test offline capability | Parent must be in local repo or local path |
| `mvn help:effective-settings` | View repositories/mirrors after config | Requires a healthy project model |
| `mvn help:effective-pom` | View inheritance after resolving parent | Can fail if parent is still broken |

Not every command needs to be run in every case; pick the smallest branch that resolves the symptom.

## 15. Misdiagnosis Pitfalls to Avoid

### 15.1. Seeing `relativePath` and immediately adding `<relativePath/>`

If the parent is in the checkout and unpublished, an empty value removes the local path that could work. **Fix the correct path instead of disabling local lookup**.

### 15.2. Only editing `<repositories>` inside the unreachable parent POM

If Maven cannot resolve the parent POM itself yet, configurations inside that parent POM **cannot rescue downloading that very parent POM**. Configure the repository early enough in the child/settings/active profile and verify effective repositories.

### 15.3. Adding `<pluginRepositories>` instead of a POM lookup location

A parent model is an artifact of type `pom`; `<pluginRepositories>` is for resolving Maven plugins. **Use `<repositories>`/settings** for parent artifacts.

### 15.4. Changing `groupId`/version to match an unintended local file

A POM file at a path that is not the intended parent should not be “legitimized” by arbitrarily editing the child's GAV. Verify the true parent hierarchy design.

### 15.5. Using `-U` for 401/TLS errors

`-U` only affects remote update/check behavior; it does not grant access permissions or fix certificates. Fix repository credentials/proxy/TLS per security policy.

### 15.6. Installing/deploying parent with `-DskipTests` and bypassing build quality

If a real parent build/release has quality requirements, do not skip checks just to fill a missing artifact. For a parent-only `pom` packaging, `-N install` may be suitable for testing local resolution; real releases must follow the pipeline.

### 15.7. Deleting the entire `.m2` for a single GAV cache miss

This wastes bandwidth, affects other projects, and can make bugs harder to reproduce. Fix the root cause, use `-U` or an isolated local repo to diagnose, and touch only the exact artifact once certain.

### 15.8. Publishing settings and debug logs containing tokens

`settings.xml` can hold credentials and mirror/internal URLs; `-X` logs can expose environment details. **Do not post to public issues without redaction**, and do not disable TLS to get `BUILD SUCCESS`.

### 15.9. Confusing parent errors with dependency/plugin errors

Three distinct messages:
- **Non-resolvable parent POM:** Maven could not fetch the parent POM to build the model.
- **DependencyResolutionException:** the project POM was built, but Maven could not fetch a dependency artifact.
- **PluginResolutionException:** Maven could not fetch a plugin/plugin dependency.

Repository fixes differ and may require `<repositories>` or `<pluginRepositories>` depending on **which artifact type is actually missing**. Do not apply a single blanket recipe.

## 16. After Fixing the Parent: Verify Real Inheritance

Once `mvn validate` passes:

```bash
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
```

Check inherited properties/settings in `effective-pom.xml`:
- Are the child's `groupId` and `version` inherited properly?
- Is compiler release 17 from the parent in effect?
- Are Surefire/Compiler Plugin versions right?
- Does JUnit dependencyManagement have the right version and scope?
- Are profiles activated as expected?

**Do not treat an effective POM pass as the full build passing.** Next run:

```bash
mvn -B -ntp clean verify
```

Then run the Java application as in section 6.8, verifying the exact two lines of stdout. In parent-resolution issues, the key milestone is that Maven clears model building with no `Non-resolvable parent POM` and proper inherited settings.

## 17. Practice Exercises

### Exercise 1 — Counting path levels

Layout:

```text
repo/
├── pom.xml
└── products/
    └── payments/
        └── pom.xml
```

Question: Should `products/payments/pom.xml` use `../pom.xml`, `../../pom.xml`, or `<relativePath/>` to fetch the local parent? **Answer:** `../../pom.xml`.

### Exercise 2 — File exists but wrong local POM

From `child/pom.xml`, `../pom.xml` exists but has artifactId `unrelated-root`. The child declares parent `company-parent:2.4.0`. Why does Maven warn? **Because the GAV does not match**, not simply because a file is missing.

### Exercise 3 — Parent from corporate repository

Child uses `<relativePath/>`, the private remote repository already has the parent, yet CI reports 401. What should be fixed? **Check settings servers, repository/mirror id, credential scope, and access rights**; do not change relativePath to `../../pom.xml` if no local parent exists.

### Exercise 4 — Parent deployed yet Maven still caches miss

After verifying the artifact and auth really exist, which command should you run once to force an update check? **`mvn -B -ntp -U validate`**. If the error persists, read the new cause instead of repeatedly retrying `-U`.

### Exercise 5 — Parent only installed on dev machine

Why does clean CI still fail even though the local build passes? **Because the local repository is per-machine state**. The parent must either be present in the checkout at the right path or downloaded by CI from a properly configured and authorized repository.

### Exercise 6 — Maven parent vs. aggregator

If the root POM only has `<modules>` and the child has no `<parent>`, does the child inherit compiler release 17? **No**, aggregation alone does not create inheritance.

### Exercise 7 — Run Java 17

If you create the exact files from section 6, run from root:

```bash
mvn -B -ntp clean verify
java -cp "modules/app/target/classes:modules/util/target/classes" com.example.diagnostics.app.Main
```

**Exact Java output:**

```text
Parent resolved: MAVEN
Blank fallback: GUEST
```

### Exercise 8 — Root runs fine, standalone child fails

If the parent resolves fine, yet `mvn -f modules/app/pom.xml package` reports missing `parent-util`, is that definitely an unresolvable parent POM? **No.** It can be an uninstalled sibling dependency; run from the reactor root with `-pl :parent-app -am verify` to include upstream modules when appropriate.

## 18. Complete Diagnostic Checklist

- [ ] Have the original Maven log, knowing which child POM fails.
- [ ] Read the parent GAV in the child: groupId, artifactId, version.
- [ ] Determine whether the parent must come from the checkout or a repository.
- [ ] If local: compute relativePath from the **child pom.xml**, not shell CWD.
- [ ] Verify the local parent file exists and has the exact GAV.
- [ ] Know that the default relativePath is `../pom.xml`.
- [ ] Use `<relativePath/>` only when intentionally using a repository-only parent.
- [ ] If remote: verify the parent is installed/deployed with `pom` packaging.
- [ ] Verify the actual Maven local repository path in use.
- [ ] Check repositories/settings profiles/mirrors.
- [ ] Do not confuse pluginRepositories with repositories for parents.
- [ ] Check snapshots/releases policy matching the parent version.
- [ ] Check 401/403, TLS, DNS, proxy/VPN before editing XML without reason.
- [ ] Use `-U` only when needing to refresh remote/cached misses.
- [ ] Do not wipe all of `.m2`, disable SSL, or commit secrets.
- [ ] If CI differs from dev, inspect checkout layout and local cache.
- [ ] Do not expect `help:effective-pom` to fix an unresolved parent.
- [ ] Run `mvn validate` after fixing the parent.
- [ ] Run `mvn clean verify` to confirm the full build.
- [ ] Verify effective inheritance and parent coordinates.
- [ ] For multi-module builds, use the root reactor and appropriate `-pl/-am`.
- [ ] Do not treat a relativePath warning as a fatal error if Maven successfully resolves the parent via a repository.
- [ ] Document the verified root cause and changes made.

**Conclusion:** `Non-resolvable parent POM` is a Maven failure where **the child's effective model cannot be built because the parent POM could not be retrieved**. Distinguish **parent identity** (`groupId:artifactId:version`) from **parent location** (`relativePath`, local repository, remote repositories). The default `relativePath` is `../pom.xml`, resolved from the child POM's directory; any local file must match the GAV. When the parent is published and intentionally fetched from a repository, use `<relativePath/>`; when the parent resides in the checkout, fix the path accurately. Only after checking path/GAV should you move to repository/auth/cache/network diagnostics, and verify with `mvn validate` followed by `mvn clean verify`.

## References

- [Apache Maven — Maven Model Reference: parent, relativePath](https://maven.apache.org/ref/3-LATEST/maven-model/maven.html)
- [Apache Maven — Maven Parent model API](https://maven.apache.org/ref/3.10.0/apidocs/org/apache/maven/model/Parent.html)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings)
- [Apache Maven — Multiple Repositories and Resolution Order](https://maven.apache.org/guides/mini/guide-multiple-repositories.html)
- [Apache Maven — Configuring Maven](https://maven.apache.org/guides/mini/guide-configuring-maven.html)
- [Apache Maven — UnresolvableModelException](https://cwiki.apache.org/confluence/display/MAVEN/UnresolvableModelException)
- [Apache Maven — ProjectBuildingException](https://cwiki.apache.org/confluence/display/MAVEN/ProjectBuildingException)
- [Apache Maven — PluginResolutionException](https://cwiki.apache.org/confluence/spaces/MAVEN/pages/4589202/PluginResolutionException)