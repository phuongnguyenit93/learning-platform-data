# Running mvnw or mvnw.cmd Consistently Across Environments

## 1. Purpose and Significance

In a Maven project, **Maven Wrapper** provides two entry points to run the exact Maven version chosen for the project:

- **mvnw**: script for POSIX-compatible shells, typically used on Linux and macOS; also usable in Git Bash if the environment meets the requirements.
- **mvnw.cmd**: batch script for Windows, run from Command Prompt (cmd.exe) or invoked by PowerShell as an external program.

Once the repository contains the Wrapper, team members and CI systems invoke the script matching their OS instead of relying on a global Maven version via the **mvn** command. Both scripts read the Wrapper configuration of **the same project** to download (when needed) and run the specified Maven distribution.

**Expected outcome:** a semantically identical build command (**clean verify**, **package**, **test**...) executes with **the same Maven version** on developer machines and CI, even though script names and path syntax differ across operating systems.

The Wrapper **does not automatically install a JDK**, does not freeze the OS or all dependencies, and does not guarantee identical build results if Java, profiles, plugins, environment variables, or settings differ. Those factors must be controlled separately.

## 2. Files Required in the Repository

Typical layout:

~~~text
wrapper-demo/
├── pom.xml
├── mvnw
├── mvnw.cmd
├── .mvn/
│   └── wrapper/
│       └── maven-wrapper.properties
└── src/
    ├── main/
    │   └── java/
    └── test/
        └── java/
~~~

The file **.mvn/wrapper/maven-wrapper.properties** contains **distributionUrl** pointing to the project's Maven distribution. Example URL for Maven 3.9.9:

~~~properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
~~~

The URL above is only an example of **one pinned version**; real projects pick a version meeting technical requirements and the team's upgrade policy. Commit both the scripts and the properties file so everyone uses that exact configuration.

Depending on the **Wrapper type**, `.mvn/wrapper/` may also contain **maven-wrapper.jar** or **MavenWrapperDownloader.java**. With the **only-script** type of modern Apache Maven Wrapper, the two scripts can download Maven directly, so **having no wrapper JAR** is normal. Do not assume the Wrapper is incomplete just because no JAR file is visible.

When Maven is not yet in the Wrapper cache, the first run downloads and extracts the distribution according to **distributionUrl**, typically storing it under **~/.m2/wrapper/dists** (or a location determined by environment settings). Subsequent runs usually reuse the downloaded distribution. Downloading Maven and downloading dependencies/plugins from Maven repositories are two separate operations.

## 3. Standard Commands on Each Operating System

**Stand at the repository root directory** (where `pom.xml`, `mvnw`, and `mvnw.cmd` reside) before running.

| Environment | Check running Maven Wrapper | Build with tests per configured phases |
| --- | --- | --- |
| Linux, macOS (Bash, sh, zsh) | **./mvnw --version** | **./mvnw -B -ntp clean verify** |
| Windows PowerShell | **.\mvnw.cmd --version** | **.\mvnw.cmd -B -ntp clean verify** |
| Windows Command Prompt (cmd.exe) | **mvnw.cmd --version** | **mvnw.cmd -B -ntp clean verify** |
| Windows Git Bash | **./mvnw --version** | **./mvnw -B -ntp clean verify** |

**Why does the syntax differ?**

- **./** on POSIX systems specifies the executable **mvnw** in the current directory. The script needs execute permission; a POSIX-compatible shell must be available.
- **.\** in PowerShell specifies **mvnw.cmd** in the current directory; PowerShell by default does not look up programs in the current directory when given a bare name.
- **cmd.exe** searches the current directory for commands, so **mvnw.cmd** can be invoked directly. **.\mvnw.cmd** can also be used when you want to be explicit.
- **Git Bash on Windows** provides a POSIX-style shell environment so **./mvnw** usually works; for PowerShell or cmd.exe, **mvnw.cmd** is the explicit choice.

Arguments following the script name are **Maven arguments**:

- **--version** (or **-v**) displays the Maven and Java versions actually used by the build process.
- **-B** enables batch mode, suitable for CI and non-interactive logs.
- **-ntp** suppresses transfer progress output, keeping logs concise; this option is available in Maven 3.9.9 in the example.
- **clean verify** cleans previous build outputs and runs the default lifecycle up to **verify**. Tests run only when the project has valid tests and plugins/settings recognize them.

The examples below are **equivalent commands**; you do not need to run all of them on one machine.

**Linux/macOS — terminal:**

~~~bash
cd /duong-dan/den/wrapper-demo
./mvnw --version
./mvnw -B -ntp clean verify
~~~

**Windows PowerShell — terminal:**

~~~powershell
cd C:\du-an\wrapper-demo
.\mvnw.cmd --version
.\mvnw.cmd -B -ntp clean verify
~~~

**Windows Command Prompt — terminal:**

~~~bat
cd /d C:\du-an\wrapper-demo
mvnw.cmd --version
mvnw.cmd -B -ntp clean verify
~~~

The paths **/duong-dan/den/wrapper-demo** and **C:\du-an\wrapper-demo** above are directory location examples: replace them with your actual repository directory.

## 4. How Does the Wrapper Operate?

~~~text
Developer or CI
          |
          | invokes ./mvnw or .\mvnw.cmd
          v
Repository Wrapper script
          |
          | reads .mvn/wrapper/maven-wrapper.properties
          v
Pinned Maven distribution
          |
          | if missing: downloads and extracts into cache
          v
Maven executes the passed goals
          |
          +--> reads pom.xml and effective settings
          +--> resolves dependencies/plugins
          +--> runs corresponding lifecycle / goals
          v
Build result and process exit code
~~~

For example, on Linux the command:

~~~bash
./mvnw -B -ntp clean verify
~~~

and in Windows PowerShell the command:

~~~powershell
.\mvnw.cmd -B -ntp clean verify
~~~

both pass **-B -ntp clean verify** to Maven. Script invocation differs to match the shell; the build request and **distributionUrl** are shared.

**Practical verification:** run **--version** in each environment. Compare the **Apache Maven** line against the pinned version in properties and the **Java version** line against the project's required Java version. Do not check **mvn --version** alone, as that may point to a separate Maven installed on the machine.

## 5. Hands-On Example from a Java 17 Project

This example shows how a small Maven project can be built using the Wrapper on both Windows and Linux/macOS. The Java and POM files below are **complete contents you can use for practice**; the Wrapper scripts are **generated by Maven Wrapper Plugin**, not written by hand.

**Step 1 — create pom.xml:**

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>wrapper-demo</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Here **maven.compiler.release=17** requires Java bytecode/API compatibility with Java 17. The build machine needs a JDK supporting this release target. The Maven Compiler Plugin version is pinned to avoid relying purely on an environment's default plugin.

**Step 2 — create src/main/java/vn/example/HelloWrapper.java:**

~~~java
package vn.example;

public final class HelloWrapper {
    private HelloWrapper() {
    }

    public static void main(String[] args) {
        System.out.println("Xin chào từ Maven Wrapper!");
    }
}
~~~

**Step 3 — the project initializer generates the Wrapper once.** If the project does not yet have a Wrapper, a maintainer needs a pre-installed Maven to run the script-generation goal. Example command in a POSIX terminal:

~~~bash
mvn wrapper:wrapper -Dmaven=3.9.9 -Dtype=only-script
~~~

This command installs the Wrapper files and selects Maven **3.9.9** as the distribution version. If the project **already has a Wrapper**, skip generation; do not regenerate it on every build. Commit the generated files so teammates do not have to install Maven globally. In Windows PowerShell during preparation, you can quote arguments like **"-Dmaven=3.9.9"** if needed so the shell passes them intact.

**Step 4 — run via the Wrapper:**

~~~bash
# Linux/macOS or Git Bash
./mvnw --version
./mvnw -B -ntp clean verify
java -cp target/wrapper-demo-1.0.0.jar vn.example.HelloWrapper
~~~

~~~powershell
# Windows PowerShell
.\mvnw.cmd --version
.\mvnw.cmd -B -ntp clean verify
java -cp target\wrapper-demo-1.0.0.jar vn.example.HelloWrapper
~~~

**verify** runs the build and creates the JAR during the `package` phase for **jar** packaging; this example **creates no tests**, so do not interpret a "BUILD SUCCESS" log as proof that tests ran. **java -cp ...** runs the main class from the JAR. **Exact output of the final Java command alone**:

~~~text
Xin chào từ Maven Wrapper!
~~~

This is a standard JAR without **Main-Class** set in the manifest, so we use **java -cp ... package.ClassName**. Running **java -jar** would require appropriate manifest configuration. Both platforms produce the same artifact name per the POM, **target/wrapper-demo-1.0.0.jar**, though artifact bytes may not always be identical if non-reproducible build factors are present.

## 6. Execute Permissions and Storing the Wrapper in Git

On Linux/macOS, if you hit **Permission denied** when invoking **./mvnw**, check the script's execute permission:

~~~bash
chmod +x mvnw
./mvnw --version
~~~

To preserve execute permission when checked out on other machines, record the executable bit of **mvnw** in the Git index:

~~~bash
git add mvnw mvnw.cmd .mvn/wrapper/
git update-index --chmod=+x mvnw
git diff --cached --summary
~~~

Git stores the executable bit for the POSIX script. On Windows, file mode changes may not be detected automatically, so **git update-index --chmod=+x mvnw** explicitly sets this bit in the index. Inspect the staged diff before committing.

Ensure **mvnw** retains line endings suited for POSIX shells (typically **LF**) to prevent **bad interpreter** errors caused by CRLF characters. A `.gitattributes` rule is often helpful:

~~~gitattributes
mvnw text eol=lf
mvnw.cmd text eol=crlf
~~~

This controls line endings and **does not replace** storing the executable bit in Git. In repositories that already have different line-ending rules, coordinate with the existing configuration before adding these lines.

**Do not omit .mvn/wrapper/** when committing. Having scripts without **maven-wrapper.properties** prevents identifying/downloading the expected Maven version. For **bin** or **source** types, commit the corresponding additional files generated by the Wrapper Plugin.

## 7. Applying the Same Principle in CI

Have CI run **the script from the repository** and explicitly install the JDK required by the POM. Example GitHub Actions workflow testing on Ubuntu and Windows:

~~~yaml
name: Maven Wrapper Build

on:
  push:
  pull_request:

jobs:
  verify:
    strategy:
      matrix:
        os: [ubuntu-latest, windows-latest]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Build on Linux
        if: runner.os == 'Linux'
        run: ./mvnw -B -ntp clean verify

      - name: Build on Windows
        if: runner.os == 'Windows'
        run: .\mvnw.cmd -B -ntp clean verify
~~~

Real projects place workflows under **.github/workflows/**. This example illustrates how to invoke the Wrapper; action versions in workflows should be managed by your team according to CI policy.

In the Linux job, **mvnw** must have execute permission after checkout. In the Windows job, PowerShell invokes **.\mvnw.cmd** directly. Both use the shared POM and properties from the same commit, along with Java 17 installed by the setup step.

You can adapt the workflow for macOS or other JDKs, though you should test the actual environment combinations the product supports. When running scripts in Docker or another CI shell, apply that shell's syntax; for example, standard Linux containers still use **./mvnw**.

## 8. Conditions for "Consistency" to Be Meaningful

**Matching the Maven version is necessary but not sufficient.** When results differ between two machines, check these factors in turn:

| Factor | How to keep consistent |
| --- | --- |
| Maven version | Commit and share **.mvn/wrapper/maven-wrapper.properties**, and always run the repository's **mvnw/mvnw.cmd**. |
| JDK version | Declare **maven.compiler.release**, install the right JDK on CI, and compare the Java line in **Wrapper --version**. |
| Dependencies and plugins | Declare/manage stable versions in POM/parent; avoid uncontrolled **SNAPSHOT**s, version ranges, or unpinned plugin versions when reproducible builds are required. |
| Profiles and environment variables | Check **-P**, **-D**, **JAVA_HOME**, **MAVEN_OPTS**, OS parameters, and secrets/settings affecting the build. |
| Repositories and mirrors | Manage **settings.xml**, proxies, certificates, and mirrors; prevent machines from unintentionally pulling from different artifact sources. |
| Working directory | Invoke the Wrapper from the project root, keeping paths and commands consistent across local/CI. |
| File modes and line endings | Keep the executable bit on **mvnw** and POSIX-compatible line endings. |

For example, **./mvnw --version** may display the exact Maven 3.9.9 on both machines while one uses JDK 17 and the other uses JDK 21. If the project targets Java 17, manage the JDK explicitly; the Wrapper does not switch JDK versions on its own.

Similarly, if one person runs **./mvnw -DskipTests package** while CI runs **./mvnw clean verify**, the two builds are not testing the same conditions. Standardize **goals, options, and profiles** alongside the Maven version. Never skip tests just to make an environment "green".

## 9. Common Troubleshooting

**Error 1 — Linux/macOS reports "Permission denied".** The script lacks the executable bit. Run **chmod +x mvnw**, check the mode in the Git index, and commit the permission so CI checkouts run properly too.

**Error 2 — PowerShell does not recognize "mvnw.cmd".** PowerShell does not resolve files in the current directory by bare name. Change to the project root and run **.\mvnw.cmd --version**. If still missing, verify the repository contains **mvnw.cmd**.

**Error 3 — "bad interpreter" or ^M characters in mvnw.** Check **LF** line endings on the POSIX script; use `.gitattributes` if appropriate. Do not run **mvnw.cmd** as a Linux shell script.

**Error 4 — "JAVA_HOME is not defined correctly" or "java not found".** Install a suitable JDK, point **JAVA_HOME** to the OS-specific JDK root directory, and make sure Java is accessible from the execution environment. Check **java -version** and **Wrapper --version**. The Wrapper selects the Maven version, but still needs Java to run Maven.

**Error 5 — Maven download fails: DNS, proxy, TLS, HTTP, or offline.** Open **.mvn/wrapper/maven-wrapper.properties** and inspect **distributionUrl**; check network, proxy, certificates, and distribution source permissions. With **only-script**, downloading relies on OS utilities such as curl/wget (POSIX) or PowerShell (Windows). The first run requires reaching the URL or already having the distribution cached. Maven's **-o** option cannot resolve a Wrapper distribution that has not yet been downloaded.

**Error 6 — Someone runs a different Maven version than CI.** Check whether both invoke **mvnw/mvnw.cmd** from the same commit and use the same **distributionUrl**. A side running global **mvn** may be using a different version. Compare **--version** directly from the Wrapper.

**Error 7 — Build succeeds on Windows but fails on Linux.** Check filename case sensitivity, path separators, executable bits, charsets, timezones, JDKs, profiles, and exact commands run. Fix configuration/scripts to be portable rather than expecting the Wrapper to normalize every OS difference.

**Error 8 — CI hangs on interactive prompts or logs grow too long from download progress.** Pass **-B** for batch mode and **-ntp** if supported by the Maven version. Inspect exit codes and actual error logs; do not rely solely on the final line.

**Error 9 — Untrusted downloaded Maven file or distribution source.** Verify a trusted URL. Apache Maven Wrapper supports **distributionSha256Sum** (and **wrapperSha256Sum** where applicable for the wrapper JAR) in properties to validate SHA-256; specify only checksums verified against the exact distribution, and never guess values.

## 10. Recommended Team Workflow

1. **Set up the Wrapper once** for the repository and choose an appropriate Maven version; commit **mvnw**, **mvnw.cmd**, and **.mvn/wrapper/** alongside the POM.
2. **Standardize build commands** in README and CI: **./mvnw -B -ntp clean verify** on POSIX; **.\mvnw.cmd -B -ntp clean verify** in PowerShell; corresponding cmd.exe syntax.
3. **Pin JDK and key dependencies/plugins**; verify in practice using **Wrapper --version** on each supported operating system.
4. **Test across at least the required target environments**; consider running from a clean checkout with an empty cache to catch Wrapper, execute-permission, or bootstrap networking issues.
5. **Upgrade Maven in a controlled way**: update Wrapper configuration through an accepted maintenance process, run full CI, review changes, and commit with source code as needed.

Thus, **mvnw** and **mvnw.cmd** are two OS-specific launchers for **the same Maven Wrapper mechanism**. Consistency comes from every environment drawing the Maven version, POM, required JDK, and build commands from managed project configuration, rather than depending on machine-specific Maven installations.

**Official references:**
- [Apache Maven Wrapper](https://maven.apache.org/tools/wrapper/)
- [Apache Maven Wrapper Plugin — Usage](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/usage.html)
