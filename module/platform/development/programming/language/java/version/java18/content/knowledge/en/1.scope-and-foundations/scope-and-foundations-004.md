# Choosing a Modern Supported JDK to Practice the Module's Topics

> **Chapter:** Scope and Foundations  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Practical goal:** Choose a JDK that still receives updates, install and verify the full toolset, and then learn the durable changes introduced in Java 18: UTF-8 by default, Simple Web Server, Javadoc snippets, the Internet-address resolver SPI, and core reflection using method handles.  
> **Lifecycle reference date:** 27/11/2026. Policies and patch releases from each distributor can change; always re-check your distributor's source before installing for a real project.

## 1. Choosing an Environment for Java 18 Lessons Based on Current Needs

**You do not need to install JDK 18 to learn the still-useful features of Java 18.** Improvements officially released in Java 18 can continue to be studied and verified on newer JDKs. Using a JDK that still receives security patches avoids turning your learning environment into an end-of-life system.

Default recommendations as of 27/11/2026:

- **Learning fresh, unconstrained by an existing project:** use **JDK 25 LTS**, the latest patch provided by a supported distributor.
- **Project or class already standardized on Java 21:** use **JDK 21 LTS**, updated with the distributor's current patches. Java 21 already includes the stable changes from Java 18.
- **Need to cross-check behavior on the newest feature release:** you can add **JDK 27** to the test matrix. This is a short-term feature release; plan the move to the next release.
- **Only JDK 17 available:** some distributors still support JDK 17, but it is **not** an appropriate JDK for running the full set of lessons on APIs/tools introduced in Java 18.

Distinguish **Java version** (17, 18, 21, 25, 27) from **JDK distribution** (Eclipse Temurin, Amazon Corretto, Oracle JDK, etc.). LTS status, update duration, distribution terms, and support level depend on the vendor; "pick Java 25" is only the first half of the decision.

After this lesson, you can answer on your own:

1. Why do JDK 25 or 21 serve today's practice environment better than JDK 18?
2. Which distributor commits to updates until when, on the exact OS/architecture you need?
3. How do you verify `java`, `javac`, `javadoc`, and `jwebserver` belong to the same JDK?
4. How do you prove an API appeared in Java 18 using `javac --release` and observe runtime behavior?
5. When a difference appears, how do you separate installation errors, OS configuration, API contracts, and internal JDK changes?

## 2. Java Lifecycle: "Newest" and "Still Supported" Are Two Different Criteria

### 2.1. Appropriate Choices as of November 2026

| JDK line | Release type | Status and role | Use for this module? |
|---|---|---|---|
| **18** | Feature release, released 03/2022 | Superseded by later feature releases; the old release line no longer receives regular updates | **Do not choose for daily practice** |
| **17** | LTS, released 09/2021 | Still patched by distributors, but **below the introduction baseline** of JEP 400/408/413/418/416 | Use only when **comparing pre-Java 18 behavior** |
| **21** | LTS, released 09/2023 | Continues to be supported by major distributors | **Suitable**, especially if your project already uses 21 |
| **25** | LTS, released 09/2025 | **Latest LTS** as of 27/11/2026; long update lifecycle | **Preferred for new learners** |
| **26** | Feature release, released 03/2026 | Superseded by Java 27 in the six-month release cadence | No reason to choose over 25/27 |
| **27** | Feature release, released 09/2026 | Newest Java release at the reference date; still receives short-term updates | **Optional for cross-testing**, with an upgrade plan |

According to the [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html), Java 21 and 25 are LTS releases; Java 27 is a non-LTS release. [Oracle Java Downloads](https://www.oracle.com/java/technologies/downloads/) confirms at the reference date that Java 27 is the latest release and Java 25 is the latest LTS. The release schedule is not a guarantee that every JDK distribution receives patches for the same duration.

**Point to remember:** That JDK 17 is still supported does not mean JDK 17 contains `InetAddressResolverProvider` or `jwebserver`. "Still supported" and "capable of running the exercises" must be evaluated **together**.

### 2.2. Examples of Support Windows *by Distributor*

The milestones below are from official pages checked on 27/11/2026. Do not treat them as permanent guarantees for a contract or a future version.

| Distributor, JDK line | Published milestone | What to understand |
|---|---|---|
| **Eclipse Temurin 25 LTS** | Expected support until **at least 09/2031** | LTS build line updated by Adoptium; use the latest patch and check supported platforms |
| **Eclipse Temurin 21 LTS** | Expected support until **at least 12/2029** | Suitable for projects standardized on 21 |
| **Amazon Corretto 25 LTS** | Published end of life **10/2032** | Distributor plans to publish patches through the published date |
| **Amazon Corretto 21 LTS** | Published end of life **10/2030** | Long-term option for applications running Java 21 |
| **Oracle Java SE 25 LTS** | Premier Support until **09/2030**, Extended Support until **09/2033** | These are **Oracle product support tiers**; rights to support, updates, and licensing depend on applicable terms |
| **Oracle Java SE 21 LTS** | Premier Support until **09/2028**, Extended Support until **09/2031** | Must likewise check current service tiers and license terms |
| **Java 27 non-LTS** | On Oracle's roadmap, Premier Support projected until **03/2027** | Intended for keeping up with feature releases; plan for moving to the next release |

Direct sources: [Eclipse Temurin Support](https://adoptium.net/support), [Amazon Corretto FAQ / Support Calendar](https://aws.amazon.com/corretto/faqs/), and [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html).

"LTS" does not automatically guarantee every form of support is free, indefinite, or governed by identical policies. For example, **Oracle JDK 21** changed its licensing mechanism for certain updates starting **20/10/2026**, per the Oracle support roadmap notice; those terms are not the same as Eclipse Temurin or Amazon Corretto distribution terms. When installing a JDK at a company, read the license and support policy **for that exact distributor, build, and use case**.

### 2.3. What Must Be Checked for "Supported"?

A JDK choice is appropriate when it simultaneously satisfies:

- **Still receiving patches:** the release line has not reached end-of-updates for its distributor, with active security advisories/new builds.
- **Platform support:** packages exist for your OS and CPU architecture, e.g., Windows x64, macOS ARM64, Linux x64/aarch64; do not assume every distributor ships every combination.
- **Complete tooling:** must be a **JDK** containing `javac`, `javadoc`, and tools/modules needed for the lessons, rather than a stripped-down JRE.
- **Legal/operational fit:** licensing terms, update delivery, checksums/signatures, and company policy.
- **Real project fit:** build tools, frameworks, native libraries, IDEs, CI, and production can use the chosen version.

If a machine has an old installation from years ago, even if the JDK line is still supported, **an old build is not automatically safe**. Update to the distributor's recommended patch. Likewise, do not treat "Java 25" release dates as proof the machine already has recent 2026 patches.

## 3. Decision Flowchart for Learners Choosing a JDK

~~~text
Start
   |
   v
Is a JDK mandated by your project/organization?
   |
   +-- Yes --> Is that JDK >= 18 and still updated by its distributor?
   |                    |
   |           +--------+--------+
   |           |                 |
   |          Yes               No
   |           |                 |
   |      Use that          Agree on adding
   |      supported JDK     JDK 21/25
   |           |
   +-- No ----+
              |
              v
       Choose JDK 25 LTS
       + current patches
              |
              v
  Do IDE/CI/production need cross-checking?
              |
       +------+------+
       |             |
      Yes           No
       |             |
  Add JDK 21       Start practicing
  or 27 per        with JDK 25
  test goal
~~~

**Clear recommendations:**

- **New personal learning environment:** Eclipse Temurin 25 LTS is a sensible choice because it offers widely used JDK packages, installation docs, and a public update schedule.
- **Learning in a system already using Corretto:** pick Corretto 25 or 21 matching your runtime/CI; check the Corretto roadmap.
- **Commercial environment using Oracle JDK:** use the version and patch level aligned with your organization's license/support terms.
- **Need to catch version differences early:** build tests on the primary LTS JDK and run an additional job on JDK 27 as a secondary check. Do not force beginners to switch all tools to a short-lived feature release.

There is no single "best" distributor for every machine. Choose the **Java line**, then choose a **build supported by a distributor on your real platform**, then record the exact version to reproduce results.

## 4. Installing a Full, Verifiable JDK

### 4.1. Obtain From Official Sources

Download pages and installation documentation:

| Distributor | Download or install | Check lifecycle |
|---|---|---|
| **Eclipse Temurin** | [Temurin Releases](https://adoptium.net/temurin/releases/) · [Installation Guide](https://adoptium.net/installation) | [Temurin Support](https://adoptium.net/support) |
| **Amazon Corretto** | [Amazon Corretto](https://aws.amazon.com/corretto/) · [Corretto Documentation](https://docs.aws.amazon.com/corretto/) | [Corretto FAQ](https://aws.amazon.com/corretto/faqs/) |
| **Oracle JDK** | [Java Downloads](https://www.oracle.com/java/technologies/downloads/) | [Oracle Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) |

On the download page, verify **JDK 25 (or 21)**, CPU architecture, OS, package type, and latest patch. Verify checksums/signatures published by the distributor when security policy requires; avoid downloading installers from unverified third-party mirrors.

For **Windows with WinGet**, Adoptium currently publishes an example to install Temurin 25:

~~~powershell
winget install EclipseAdoptium.Temurin.25.JDK
~~~

Run in PowerShell/Terminal with WinGet and appropriate install privileges. After installing, open a **new terminal** to reload environment variables, then check per the next section. If not using WinGet, download the matching x64/ARM64 JDK package from the Temurin site and follow the distributor's instructions.

For macOS and Linux, use the corresponding official package (`.pkg`, `.deb`, `.rpm`, `.tar.gz`, etc., depending on OS) or the distributor-documented package manager. Package names and repositories change across OS versions, so follow the [current installation guide](https://adoptium.net/installation) rather than copying an untested command from another machine.

### 4.2. Verify You Have a True *JDK* and the Right Patch

After installing, open a new terminal and run:

~~~shell
java -version
javac -version
javadoc --version
jwebserver --version
~~~

As an illustration, a machine with an updated JDK 25 will show version numbers in the `25.0.x` line for `java`/`javac`; **the specific patch number is not a fixed requirement of the lesson**, as patches are released periodically. All tools must belong to **the same JDK installation you intend to use**. If `java` shows 25 while `javac` shows 17, or `javadoc` is not found, your environment has a mismatched `PATH`/`JAVA_HOME` or is using a runtime missing tools.

Check the module providing Simple Web Server:

~~~shell
java --describe-module jdk.httpserver
~~~

If the JDK provides this module, the command describes the module and its packages. If it reports `Module jdk.httpserver not found`, inspect the distribution/runtime in use. Do not automatically conclude the JDK is "broken" if you are running a **custom runtime image** that intentionally omitted the module.

### 4.3. On Windows: Determine Which Executable Is Actually Invoked

PowerShell:

~~~powershell
Get-Command java, javac, javadoc, jwebserver
where.exe java
where.exe javac
$env:JAVA_HOME
~~~

`where.exe` and `Get-Command` help uncover multiple JDKs on `PATH`. `JAVA_HOME` normally points to the **JDK root directory**, not the `bin` directory. Depending on the tool, `JAVA_HOME` and `PATH` may be read differently; check both.

A common situation:

~~~text
JAVA_HOME -> JDK 25
PATH      -> .../jdk-17/bin ; .../jdk-25/bin
java -version  -> 17 ...
javac -version -> 17 ...
~~~

Fix this by adjusting `PATH` order or configuring the terminal/IDE to invoke the intended JDK; do not rely on "Java 25 is installed" to conclude commands are actually using JDK 25.

**Do not edit system environment variables blindly.** In multi-project environments, you may need separate JDK configurations per terminal, IDE, toolchain, and CI pipeline.

### 4.4. IDE, Build Tools, and CI Must Be Consistent

Check at least three places:

1. **IDE:** Project SDK/JDK and language level. Some IDEs run on their own bundled runtime, different from the JDK used to compile the project.
2. **Build tool:** Maven/Gradle may use a different JDK than the terminal; check toolchain configuration and the tool's own version output.
3. **CI/CD and production:** Pipelines should explicitly specify the distribution and major JDK, ideally pulling current patches of the supported line; production may run on its own runtime image.

A project can **compile with JDK 25 using `--release 18`** yet still must be tested on the runtime it actually supports. `--release` constrains source/bytecode/API to the target release; it **does not turn JDK 25 into a Java 18 JVM**.

## 5. Minimal Test: Does the JDK Include Java 18 APIs?

Instead of relying on an "About Java" screen, write a small Java example using representative components. The test below needs only a single source file, with no DNS or framework setup.

Create `Java18EnvironmentCheck.java`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Method;
import java.net.spi.InetAddressResolverProvider;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

public final class Java18EnvironmentCheck {
    public static String greet(String name) {
        return "Xin chào, " + name;
    }

    public static void main(String[] args) throws Throwable {
        System.out.println("Java runtime: "
                + Runtime.version());
        System.out.println("Default charset: "
                + Charset.defaultCharset());
        System.out.println("UTF-8 available: "
                + StandardCharsets.UTF_8.name());

        // SPI class introduced in Java 18 (JEP 418).
        // References the type only, without registering a provider or altering DNS.
        System.out.println("Resolver SPI: "
                + InetAddressResolverProvider.class.getName());

        // Reflection API existed before Java 18.
        Method reflected = Java18EnvironmentCheck.class.getMethod(
                "greet", String.class);
        String fromReflection =
                (String) reflected.invoke(null, "Java");

        // MethodHandle API existed since Java 7;
        // JEP 416 changed how the JDK executes core reflection internally.
        MethodHandle handle = MethodHandles.lookup().findStatic(
                Java18EnvironmentCheck.class,
                "greet",
                MethodType.methodType(String.class, String.class));
        String fromHandle = (String) handle.invokeExact("Java");

        if (!fromReflection.equals(fromHandle)) {
            throw new AssertionError("Invocation results do not match");
        }
        System.out.println("Invocation: " + fromHandle);
    }
}
~~~

Run with the installed JDK 21 or 25:

~~~shell
javac -encoding UTF-8 Java18EnvironmentCheck.java
java Java18EnvironmentCheck
~~~

Expected output under default configuration:

~~~text
Java runtime: 25.0.x+...
Default charset: UTF-8
UTF-8 available: UTF-8
Resolver SPI: java.net.spi.InetAddressResolverProvider
Invocation: Xin chào, Java
~~~

The version line will vary by JDK and distributor. If `Default charset` is not UTF-8, inspect JVM configuration—especially `file.encoding`—rather than concluding the JDK lacks JEP 400. A console displaying Vietnamese accents incorrectly may also be due to terminal encoding; distinguish **data bytes** from **how the terminal renders characters**.

**This test verifies:**

- The JDK is modern enough to **compile and run** code referencing Java 18's `InetAddressResolverProvider` API.
- `Charset.defaultCharset()` reflects the runtime's selected value.
- Both reflection and `MethodHandle` perform simple invocation.

**This test does not prove:** how long the JDK vendor provides security updates, that a DNS provider is installed, that all charset setups are UTF-8, or that reflection optimizations run faster. Those require separate sources and tests.

## 6. Using `--release` to Demonstrate Versioned API Boundaries

A useful check is compiling **the exact same `Java18EnvironmentCheck.java` file** at two API levels on JDK 21/25:

~~~shell
javac --release 17 -encoding UTF-8 Java18EnvironmentCheck.java
javac --release 18 -encoding UTF-8 Java18EnvironmentCheck.java
~~~

`--release 17` is **expected to fail** on `java.net.spi.InetAddressResolverProvider` because that API was introduced in Java 18. `--release 18` is **expected to succeed** if the current `javac` supports release 18. You can run `javac --help` to see the set of releases supported by your compiler.

From this test, we can conclude:

- `MethodHandle` has existed since Java 7, so its presence **does not** prove the program requires Java 18.
- `InetAddressResolverProvider` was added in Java 18, so `--release 17` forbids referencing that API.
- Compiling with `--release 18` proves **specified API availability**, not that a Java 18 JVM is still updated or that Java 18 runtime tests have passed.

Read the [`javac` Tool Specification (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) to see how `--release` constrains language, target class file, and platform APIs. Do not combine `--release` with `--source` and `--target` in the same invocation.

**Note for future JDKs:** A compiler supports only a finite number of older releases. If `--release 18` is no longer supported in a future JDK, that is a limit of the compiler in use; update your verification approach or use an appropriate test environment. Do not cling to an unsupported JDK 18 as your default environment.

## 7. Checking Javadoc Snippets and Simple Web Server on the Chosen JDK

These two components confirm you have installed a **full JDK** with the Java 18 tools needed for the module.

### 7.1. Generate a Javadoc Page with a Snippet

Create `SnippetDemo.java`:

~~~java
/**
 * Javadoc snippet example available since Java 18 (JEP 413).
 *
 * {@snippet lang="java" :
 *     String result = "  Hello  ".strip();
 *     System.out.println(result); // Hello
 * }
 */
public final class SnippetDemo {
    private SnippetDemo() {}

    public static String normalize(String input) {
        return input.strip();
    }
}
~~~

Generate docs on JDK 21 or 25:

~~~shell
javadoc -encoding UTF-8 -d api-docs SnippetDemo.java
~~~

Open the generated HTML and confirm the snippet renders properly. `javadoc` **does not compile/test code inside snippets**, so when an example represents critical API behavior, maintain an independent test. `{@snippet}` syntax is part of the standard doclet, not a `MethodHandle` API or a JVM compile-time change.

### 7.2. Serve the HTML Directory on Loopback

From the directory containing the generated `api-docs`:

~~~shell
jwebserver -d api-docs -p 8000 -b 127.0.0.1
~~~

Open `http://127.0.0.1:8000/` in a browser, or from another terminal:

~~~shell
curl -I http://127.0.0.1:8000/
~~~

`GET` and `HEAD` are the methods supported by the tool for serving static content. Stop the server with `Ctrl+C`. If port `8000` is occupied by another application, pick another port, e.g., `-p 8001`.

According to the [`jwebserver` Tool Specification on JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jwebserver.html), this is a minimal HTTP server for development, testing, and debugging; it **does not support HTTPS/HTTP/2** and is not intended as a production server. Using loopback ensures test requests do not expose your study directory to other machines on the network.

### 7.3. Do You Need to Test the Resolver SPI with Real DNS?

Not yet in an installation-check exercise. The line `InetAddressResolverProvider.class.getName()` already confirms the class is present. **Custom provider behavior** is a separate deep-dive topic: you must register the provider via `ServiceLoader` (module service declaration or `META-INF/services`), launch a fresh JVM to control resolver selection, and account for `InetAddress` caching.

Simply calling `InetAddress.getByName("example.com")` only tests the active resolution path in the current environment; **it does not prove** the application registered or used a custom JEP 418 provider. On machines without network access or behind restrictive proxies, external DNS tests are also prone to misleading failures.

### 7.4. Do You Need to Inspect JEP 416's Reflection Implementation Directly?

Not necessarily. The example in Section 5 checks the **public contract** of `Method.invoke` and `MethodHandle.invokeExact`. That JDK 18 reimplemented core reflection on top of method handles comes from [JEP 416](https://openjdk.org/jeps/416), and cannot be inferred solely because both invocation paths produce the same output string.

`MethodHandle` and `MethodHandles` existed since Java 7; Java 18 did not create this API. On modern JDKs, continue choosing reflection or `MethodHandle` according to their contracts and application needs. Do not set `jdk.reflect.useDirectMethodHandle=false` to "restore the old way": starting in JDK 22, the old core reflection implementation was removed and the flag became a **no-op**, per JDK 22 release notes.

## 8. Working with Multiple JDKs Without Confusing Versions

A developer's machine may need JDK 21 for a running project, JDK 25 for this learning module, and JDK 27 for early compatibility checks. A durable way to manage this is to **pin explicit versions wherever execution actually occurs**.

| Configuration site | What to pin or verify | Check |
|---|---|---|
| Learner's terminal | `PATH`, `JAVA_HOME`, location of `java`/`javac` | `java -version`, `javac -version` |
| IDE | Project SDK and compiler language level | Build/run a class using a Java 18 API |
| Maven/Gradle | Toolchain/JDK running the build and release target | Build tool version command; verify actual compiler |
| CI | Distributor, major JDK, and patch update mechanism | Log versions at the start of the pipeline |
| Production | Actual runtime, vendor, patch, available modules | Image metadata and controlled smoke test results |

**Example project policy:**

~~~text
JDK used for Java 18 exercises:
  Major: 25 (LTS)
  Distribution: Eclipse Temurin
  Patch: latest build approved by test team
  OS/architecture: recorded from actual environment
  Build API target: per exercise or project requirement
  Runtime test: JDK 25 from the chosen distribution
  Extra validation: JDK 21 when project requires; JDK 27 for cross-checks
  Updates: per distribution security/PSU advisories
~~~

In CI, **do not simply use** `--release` and consider the job finished: code can compile against an older target while the application still depends on runtime behavior, charsets, or third-party libraries. Run integration/smoke tests on the target runtime.

If you need to build an artifact running across multiple JDKs, stay especially **aware of APIs introduced in Java 18**. For instance, an artifact using `InetAddressResolverProvider` cannot be expected to run on JDK 17 as-is merely because a compiler flag was set.

## 9. Distributor Evaluation Workflow Before Deciding

This checklist remains useful long-term, even after Java 25/27 are no longer the latest releases.

| Question | Rationale | Pass sign |
|---|---|---|
| Minimum JDK line to practice all features? | Module features start at Java 18 | JDK **18 or newer** |
| Which line still receives updates and fits long-term? | Avoid unpatched platforms | Choose a supported LTS, e.g., 21/25 at the reference date |
| Does the distributor support your OS/CPU? | Not every package supports Windows ARM64, macOS ARM64, various Linuxes | Compatible package and official docs exist |
| Do the terms of use fit? | Licensing and support are conditions of the distribution | Reviewed policy for the exact version |
| Is there a patch schedule and advisory channel? | "LTS" does not replace update operations | Roadmap and updated builds are available |
| Does the installer include `javac`, `javadoc`, `jwebserver`? | Lessons need JDK tools, not just a runtime | Commands and `jdk.httpserver` are present |
| Do IDE/CI use the designed major/vendor? | Avoid "works on my machine" | Reproducible version logs and configs |
| Can it compile/read JDK 18 APIs? | Check required features | `--release 18` and appropriate smoke tests |
| Are there special security/ops constraints? | Corporate systems may enforce specific rules | Approved by admin/platform team |

For commercial applications, compliance needs, or paid support, the final decision should rest on vendor SLAs and organizational policy. For personal learning, an up-to-date, working JDK 25 LTS on your machine is already a solid foundation.

## 10. Common Errors and Root-Cause Troubleshooting

### Error A — `javac` Is Not Recognized

**Symptom:** `java -version` works, but `javac -version` reports command not found.

**Common causes:** Only a runtime/JRE is installed, `PATH` is missing the JDK `bin` directory, the terminal has not reloaded new environment settings, or a trimmed runtime image is in use.

**How to check:** Verify the install is a full JDK, use `Get-Command`/`where.exe` or OS equivalent to find the real path, open a new terminal, and retry.

### Error B — `--release 17` Fails to Compile the SPI Class

**Symptom:** `cannot find symbol` or an error mentioning `java.net.spi.InetAddressResolverProvider`.

**Conclusion:** This is the **expected result** when verifying API boundaries, because the SPI class was introduced in Java 18. Switch to `--release 18` or a project-supported level if the exercise requires that API.

### Error C — `jwebserver` Does Not Exist

**Symptom:** `jwebserver: command not found` or `'jwebserver' is not recognized`.

**How to check:** Check which JDK is actually invoked, whether module `jdk.httpserver` is present, and whether the JDK's `bin` directory is on `PATH`. Do not treat `java -version` reporting a number above 18 as proof that every custom runtime image includes the tool.

### Error D — Terminal Prints Broken Vietnamese Even Though `Charset.defaultCharset()` Is UTF-8

**Possible causes:** Console encoding, font, terminal settings, or byte rendering differs from Java's default charset. Do not jump to the circular conclusion that "JEP 400 is wrong" just because screen characters look garbled. Verify a round-trip via `Files.writeString`/`readString` with `StandardCharsets.UTF_8`, then inspect terminal configuration separately.

### Error E — Two Machines Both Run Java 25 Yet Differ in Output or Performance

**Possible causes:** Differences in patch level, vendor, OS, CPU, JVM options, locale, classpath/module path, data, and application state.

**How to handle:** Record full version/vendor/configuration, test against the API contract, and classify specified differences vs. implementation details. MethodHandle/reflection benchmarks are meaningful only on representative workloads.

### Error F — JDK 27 Is Newer so It Must Be "Best" for Learning

Java 27 is the newest feature release at the reference date, yet its update window is shorter than an LTS. If the goal is stable study and practice over months or years, JDK 25 LTS is usually a better choice. Use JDK 27 for **cross-testing**, with a plan for feature-release upgrades.

### Error G — Using JDK 18 to Keep Historical Examples Untouched

Most officially released Java 18 APIs remain in newer releases. Running on an outdated, unsupported release adds risk and does not reflect how modern applications operate. If a behavior only existed in an old release and was later removed, **it is not knowledge you should carry into modern practice**.

## 11. Practice Exercises with Completion Criteria

### Practice 1 — Choose a JDK with Rationale

As of the day you do the exercise, check the support roadmap of at least one distributor you can use. Record the major version, patch build, OS, architecture, license, and projected end-of-updates date. Compare JDK 21 LTS and 25 LTS; explain your final choice.

**Pass when:** You distinguish distributor support cycles from "Java major released," and do not pick an unsupported JDK 18 as your default environment.

### Practice 2 — Audit Invoked Tools

Run `java -version`, `javac -version`, `javadoc --version`, `jwebserver --version`, and `java --describe-module jdk.httpserver`. On Windows, add `where.exe java` and `where.exe javac`.

**Pass when:** You can pinpoint the exact JDK installation providing the required commands and resolve any `PATH`/`JAVA_HOME` version mismatch.

### Practice 3 — Separate API Availability From Runtime

Compile `Java18EnvironmentCheck.java` with `--release 17` and `--release 18`, recording the respective messages. Then run the successful build on your installed JDK.

**Pass when:** You explain why the `InetAddressResolverProvider` error under `--release 17` is expected; you do not use compile output to infer reflection performance.

### Practice 4 — Generate and Serve Documentation

Run `javadoc` on `SnippetDemo.java`, use `jwebserver` to serve the HTML directory, and open it in a browser over loopback.

**Pass when:** The snippet renders properly in Javadoc; you clearly explain that `jwebserver` is for static files and `{@snippet}` does not run tests itself.

### Practice 5 — Compare Two Supported JDKs

If your machine or CI has both JDK 21 and 25, run the same smoke test on both. Record full versions, vendor, OS, important JVM options, and results; compare against the API specification.

**Pass when:** You separate contract-guaranteed behavior (e.g., API presence, `Method.invoke` exception type) from environment-dependent observations (latency, provider order, console charset).

## 12. "Environment Record" Template to Save with Exercises

You can fill this into a study report or internal issue without needing special config files for a short exercise:

~~~text
Verification date:
OS / CPU architecture:
JDK major / full version:
Distribution / JVM vendor:
Download source and integrity check:
Support roadmap / end-of-updates date:
Relevant license terms:
JAVA_HOME / location of java and javac:
Target javac --release:
Confirmed jdk.httpserver:
Charset.defaultCharset():
Javadoc snippet generated:
Simple Web Server GET/HEAD:
Resolver SPI present:
Reflection and MethodHandle ran:
Unverified aspects:
~~~

When switching JDKs in later lessons, compare two records to see whether a difference comes from a patch, distributor, configuration, or the program itself. This template is more useful than a lone screenshot of `java -version`.

## 13. Official Sources for Ongoing Verification

**JDK lifecycle and downloads**

- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — LTS/non-LTS and support dates for Oracle products; note separate Oracle JDK update terms.
- [Oracle Java Downloads](https://www.oracle.com/java/technologies/downloads/) — newest Java release and newest LTS published by Oracle.
- [Eclipse Temurin Support](https://adoptium.net/support) — Temurin lifecycle table; as of 27/11/2026 includes Temurin 21 and 25.
- [Eclipse Temurin Installation Guide](https://adoptium.net/installation) — packages for Windows, macOS, Linux; package managers and CI.
- [Amazon Corretto FAQs](https://aws.amazon.com/corretto/faqs/) — update schedules and end-of-life dates per Corretto line.

**APIs and tools directly relevant to Java 18 lessons**

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400), [`Charset` API — Java 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/Charset.html).
- [JEP 408 — Simple Web Server](https://openjdk.org/jeps/408), [`jwebserver` Tool Specification — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jwebserver.html).
- [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413), [Javadoc Documentation Comment Specification — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/javadoc/doc-comment-spec.html).
- [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418), [`InetAddressResolverProvider` API — Java 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html).
- [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416), [`Method` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html), [`MethodHandle` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html).
- [`javac` Tool Specification — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — meaning and limits of `--release`.
- [JDK 22 Release Notes](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html) — removal of the JDK's old core reflection implementation.

**Required outcome:** Have a JDK 25 LTS (or JDK 21 LTS when a project requires it) that continues receiving updates from its distributor, with matching `java`/`javac`/`javadoc`/`jwebserver` versions and passing Java 18 checks. From there, you can study **behavior still guaranteed on modern JDKs** while recognizing boundaries between APIs, runtime configuration, and implementation details.
