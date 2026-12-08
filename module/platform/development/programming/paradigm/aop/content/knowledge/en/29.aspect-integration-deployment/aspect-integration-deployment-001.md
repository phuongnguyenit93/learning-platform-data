# Declaring the Compiler or Weaver in the AOP Build Pipeline

## 1. Objectives

When using **Aspect-Oriented Programming (AOP)**, declaring an `aspect` or `advice` in source code is not enough for cross-cutting behavior to appear at runtime. Depending on the AOP technique, the build process must **compile aspects**, **weave aspects into target classes**, or **package a weaver to transform classes when the JVM loads them**. This lesson explains how to choose and declare those steps in the build, manage dependencies, verify output artifacts, and troubleshoot common configuration errors.

A proper build configuration should answer:

1. **Who executes compilation/weaving?** For example: the `ajc` compiler/weaver, a custom build task, a plugin, or a Java agent.
2. **Where are the inputs?** Java sources, aspect sources, libraries containing aspects, compiled `.class`/JAR files, and related dependencies.
3. **When does weaving occur?** At compile time, after compilation, or when the JVM loads classes.
4. **Which actual output is executed/released?** Woven classes, the JAR containing them, or the plain application paired with an agent and configuration.
5. **How do we prove advice was wired?** `weave info` messages, smoke tests, bytecode inspection, and launch command verification.

In essence, a pointcut describes **which join points to select**; the compiler/weaver or interceptor infrastructure decides **whether that behavior is integrated into the execution flow**. A valid pointcut without an active weaving step can still leave the advice completely absent.

## 2. Classification of AOP Techniques and Build Responsibilities

| Mechanism | When is advice integrated? | What must be declared in build/deployment |
| --- | --- | --- |
| **Compile-time weaving (CTW)** | Compile sources and weave in the same step | Aspect-aware compiler, Java/aspect sources, compilation level, classpath, output |
| **Post-compile / binary weaving (PCW)** | After Java has produced `.class` files or JARs | Weaver task, binary input (`-inpath`), source or binary aspects (`-aspectpath`), separate output |
| **Load-time weaving (LTW)** | When the JVM classloader defines classes | Compiled aspects, `aspectjweaver` agent, `META-INF/aop.xml`, runtime classpath, launch command |
| **Proxy/interception AOP** | Calls pass through a proxy/interceptor at runtime | Proxy library, interceptor wiring configuration, and proper distribution of proxy references; may not need a bytecode weaver |

**Do not confuse proxy AOP with binary weaving.** A build that only runs `javac` can still use proxy-based AOP at runtime. Conversely, AspectJ-style `execution`/`call`/`get`/`set` weaving generally requires a compiler/weaver that supports those join points. The fact that a proxy is bypassed by self-invocation does not imply that a woven execution join point is also bypassed.

The concrete examples below use **AspectJ and the `ajc` tool** as an example of Java bytecode-weaving AOP; the principles regarding task ordering, artifact correctness, and testing apply more broadly. Syntax and join point support in other AOP tools may differ.

## 3. Clearly Defining the Input/Output Contract

A weaving pipeline can be represented as follows:

```text
Java source + Aspect source + dependencies
                       |
                       v
              Aspect-aware compiler (CTW)
                       |
                       v
                 Woven .class/JAR
                       |
               test -> package -> run

Java source --javac--> Plain .class/JAR
                              |
Plain .class/JAR + Aspect binary + weaver
                              |
                              v
                       Woven .class/JAR (PCW)
                              |
                       test -> package -> run

Plain .class/JAR + compiled aspects + aop.xml
                              |
                 JVM + weaving javaagent (LTW)
                              |
                       Woven code in memory
```

Core differences:

- **CTW:** woven code is stored as a post-compilation artifact; at runtime, typically only the corresponding runtime dependencies are needed. No agent is required solely to activate already-woven advice.
- **PCW:** keeps `plain classes` and `woven classes` in **two separate directories/JARs**, avoiding input overwrites and making it explicit which artifact must be released.
- **LTW:** the application artifact can remain unwoven classes; AOP capability depends on both the **JVM launch command**, `aspectjweaver`, the aspects, and configuration found at runtime. Simply adding a compile-time dependency does not automatically enable the agent.
- **Proxy:** the build is responsible for having the right library/runtime configuration, while pointcuts may be evaluated at proxy boundaries rather than by bytecode transformation.

In every pipeline, **tests must run against the output that production will use**. If tests run on unwoven classes while the release package contains woven classes (or vice versa), test results will be misleading.

## 4. Dependencies and Common `ajc` Options

Three artifacts play distinct roles in a typical AspectJ setup:

| Artifact | Role |
| --- | --- |
| `org.aspectj:aspectjtools` | Contains the `org.aspectj.tools.ajc.Main` compiler/weaver, used at build time |
| `org.aspectj:aspectjrt` | Runtime types required by compiled/woven aspects, used at application runtime |
| `org.aspectj:aspectjweaver` | Weaving engine and Java agent; critical for LTW, does not automatically turn a CTW build into LTW |

Key options:

| `ajc` option | Meaning | Common confusion |
| --- | --- | --- |
| `-classpath` | Types/dependencies the compiler needs for name resolution and linking | It is **not synonymous** with the list of classes to weave |
| `-inpath` | Directory/JAR containing input bytecode for **binary weaving** | Does not take input directly from every library just because it is on the classpath |
| `-aspectpath` | Directory/JAR containing **binary aspects** to weave into sources/inpath | Does not replace `-classpath` for all referenced classes |
| `-d` | Output directory for resulting classes | Do not write back into the same directory as `-inpath` when avoidable |
| `-outjar` | Writes build output as a JAR | Ensure the released JAR is actually the woven result |
| `-source`, `-target`, `-17` | Selects corresponding syntax/bytecode level | Not compatible by default with the JDK running `ajc` if the compiler is too old |
| `-showWeaveInfo` | Prints messages about join point/advice weaving | Missing output may be due to non-matching pointcuts or no classes to weave |
| `-Xlint:warning` / `-Xlint:error` | Detects notable AOP issues | Not every warning proves runtime failure; categorize them |
| `-sourceroots` / `@argfile` | Specifies source trees/argument files | `ajc` does not automatically discover every needed source the way one might expect from `javac` |

`-inpath` and `-aspectpath` accept a single path-list argument, separated by `:` on Linux/macOS or `;` on Windows. When invoking from a build tool, construct classpaths via the tool's API instead of manually concatenating OS separators. Binary aspects from `-aspectpath` must be compatible with the weaving compiler; keep runtime/compiler versions aligned for reproducibility.

There is no single fixed "latest AspectJ version" for all projects. When upgrading the Java language level, check the JDK/compiler compatibility matrix of the chosen `ajc` version and pin the version in the build. The versions written below are **fixed examples for learning and reproducibility**, and should be reviewed against your project's dependency policy for long-term adoption.

## 5. Minimal Runnable Example: Java 17 + Compile-Time Weaving

### 5.1. File Structure

```text
aop-build-demo/
├── src/
│   └── demo/
│       ├── Main.java
│       └── TraceAspect.aj
└── lib/
    ├── aspectjtools-1.9.22.jar
    └── aspectjrt-1.9.22.jar
```

Download the two JARs matching Maven coordinates `org.aspectj:aspectjtools:1.9.22` and `org.aspectj:aspectjrt:1.9.22` from a trusted dependency repository. These are two separate dependencies; the filenames in the example assume the JARs have been placed in `lib/`.

**`src/demo/Main.java`**:

```java
package demo;

public final class Main {
    public static void main(String[] args) {
        work();
    }

    static void work() {
        System.out.println("business work");
    }
}
```

**`src/demo/TraceAspect.aj`**:

```java
package demo;

public aspect TraceAspect {
    before(): execution(void demo.Main.work()) {
        System.out.println("advice before work");
    }
}
```

This is an **AspectJ code-style aspect**; `.aj` files require an AspectJ-aware compiler. Plain `javac` cannot compile `public aspect` and `before(): ...` syntax. The pointcut selects the execution of `Main.work()`, not `Main.main()`.

### 5.2. Compiling and Running on Linux/macOS

Run inside `aop-build-demo/` with JDK 17+ and the two JARs present:

```bash
mkdir -p out/ctw
java -cp "lib/aspectjtools-1.9.22.jar:lib/aspectjrt-1.9.22.jar"   org.aspectj.tools.ajc.Main   -17 -classpath "lib/aspectjrt-1.9.22.jar"   -showWeaveInfo -d out/ctw   src/demo/Main.java src/demo/TraceAspect.aj
java -cp "out/ctw:lib/aspectjrt-1.9.22.jar" demo.Main
```

On Windows PowerShell, the corresponding commands (ensuring `out/ctw` exists):

```powershell
New-Item -ItemType Directory -Force out/ctw | Out-Null
java -cp "lib/aspectjtools-1.9.22.jar;lib/aspectjrt-1.9.22.jar" org.aspectj.tools.ajc.Main -17 -classpath "lib/aspectjrt-1.9.22.jar" -showWeaveInfo -d out/ctw src/demo/Main.java src/demo/TraceAspect.aj
java -cp "out/ctw;lib/aspectjrt-1.9.22.jar" demo.Main
```

**Application standard output** (excluding weave info messages during the `ajc` step):

```text
advice before work
business work
```

Explanation: `ajc` takes **both business sources and aspect sources** in the same compilation step and produces woven classes in `out/ctw`. When running `demo.Main`, `-javaagent` is not needed because the advice is already embedded in the output bytecode. `-showWeaveInfo` output during the build step helps prove the weaver matched the intended join point; exact message formatting may vary by version.

**Control experiment:** if you only run `javac -d out/plain src/demo/Main.java` and then `java -cp out/plain demo.Main`, the output is only `business work`. Those are two different artifacts, not a pointcut changing on its own.

### 5.3. Distinguishing Compile-Time Weaving and Post-Compile Weaving

With the same two source files, you can separate compiling Java first, compiling the aspect separately, and then binary weaving:

```bash
mkdir -p out/plain out/aspects out/woven
javac -d out/plain src/demo/Main.java

java -cp "lib/aspectjtools-1.9.22.jar:lib/aspectjrt-1.9.22.jar"   org.aspectj.tools.ajc.Main -17   -classpath "out/plain:lib/aspectjrt-1.9.22.jar"   -d out/aspects src/demo/TraceAspect.aj

java -cp "lib/aspectjtools-1.9.22.jar:lib/aspectjrt-1.9.22.jar"   org.aspectj.tools.ajc.Main -17   -classpath "out/plain:out/aspects:lib/aspectjrt-1.9.22.jar"   -inpath out/plain -aspectpath out/aspects   -d out/woven -showWeaveInfo

java -cp "out/woven:out/aspects:lib/aspectjrt-1.9.22.jar" demo.Main
```

**Expected application output remains:**

```text
advice before work
business work
```

In this PCW example, `out/plain` is the input to `-inpath`; `out/aspects` provides binary aspects via `-aspectpath`; `out/woven` holds the transformed classes. Do not use `out/plain` in the final run command. On Windows, replace `:` path separators with `;` in the classpath arguments while keeping other options unchanged.

An `-inpath` input can be a compiled JAR, not just a directory. In real builds, **do not pass the same class from multiple inputs into the weaver**, nor reuse the `-d` output directory as `-inpath` in a subsequent build: doing so can cause repeated weaving, conflicts, or non-reproducible output.

## 6. Declaring Maven in the Build Lifecycle

Maven focuses on binding compilation/weaving goals to the phases executed by `mvn clean test` and `mvn package`. The following example is **a complete basic POM** for a Java 17 project containing Java sources and `.aj` files; dependency versions are pinned for illustration and reproducibility.

Reorganizing the code from Section 5:

```text
aop-maven-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/demo/Main.java
        └── aspect/demo/TraceAspect.aj
```

**`pom.xml`**:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>demo</groupId>
  <artifactId>aop-maven-demo</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.aspectj</groupId>
      <artifactId>aspectjrt</artifactId>
      <version>1.9.22</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>dev.aspectj</groupId>
        <artifactId>aspectj-maven-plugin</artifactId>
        <version>1.14.1</version>
        <configuration>
          <complianceLevel>17</complianceLevel>
          <aspectDirectory>src/main/aspect</aspectDirectory>
          <showWeaveInfo>true</showWeaveInfo>
        </configuration>
        <executions>
          <execution>
            <goals>
              <goal>compile</goal>
              <goal>test-compile</goal>
            </goals>
          </execution>
        </executions>
        <dependencies>
          <dependency>
            <groupId>org.aspectj</groupId>
            <artifactId>aspectjtools</artifactId>
            <version>1.9.22</version>
          </dependency>
        </dependencies>
      </plugin>
    </plugins>
  </build>
</project>
```

Run:

```bash
mvn clean package
```

Implementation notes:

- The `dev.aspectj:aspectj-maven-plugin` plugin runs `ajc` for the `compile` and `test-compile` goals. `aspectjtools` is a **plugin dependency** so the plugin uses the right compiler; `aspectjrt` is a **project dependency** because woven code may require AspectJ runtime types.
- Use `complianceLevel` **or** matching `source`/`target` settings; do not stack inconsistent settings. For Java 17 code, the compiler version running the build must also support Java 17.
- Java and aspect sources must reside in the directories configured for the plugin. If a separate module holds binary aspects, both the aspect dependency and weaving configuration in the consuming module must be declared explicitly; adding `aspectjrt` alone does not apply those aspects.
- If both the default Java compiler and `ajc` run in the same lifecycle, understand their order and ensure the **final artifact** contains woven classes. Inspect `target/classes` and the JAR after `mvn clean package`; do not see "BUILD SUCCESS" and assume advice ran.
- `test-compile` handles test sources and test weaving if needed. Integration tests must execute the actual woven classes; if tests load outputs from elsewhere, they can produce false results.

Adjust plugin/compiler versions based on the documentation and compatibility matrix applicable to your system; do not blindly copy a configuration written for a different Java level.

## 7. Declaring Gradle: Task Graph and Output Model

Gradle typically needs an **explicit task** to run the compiler/weaver, then wires it into the `compile → weave → test/package` graph. A clean coordination model:

```text
compileJava ------------------+
                              v
                          weaveMain
                              |
                     +--------+---------+
                     v                  v
               testWovenClasses      wovenJar
                                        |
                                        v
                                    publish
```

Key detail: Gradle treats `compileJava` as the producer of `build/classes/java/main`, whereas `weaveMain` should have its **own output directory** `build/woven/main`. Do not overwrite `compileJava`'s output in place if task tracking/caching assumes that output remains immutable.

Example **Gradle Groovy DSL skeleton** for *binary weaving of compiled classes* (assuming a separate library containing binary aspects is configured):

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

configurations {
    ajcTools
    binaryAspects
}

dependencies {
    implementation 'org.aspectj:aspectjrt:1.9.22'
    ajcTools 'org.aspectj:aspectjtools:1.9.22'
    binaryAspects files('libs/aspects.jar')
}

def wovenDirectory = layout.buildDirectory.dir('woven/main')

tasks.register('weaveMain', JavaExec) {
    dependsOn tasks.named('compileJava')
    classpath = configurations.ajcTools
    mainClass = 'org.aspectj.tools.ajc.Main'

    doFirst {
        def output = wovenDirectory.get().asFile
        output.mkdirs()
        def plainClasses = tasks.named('compileJava').get()
            .destinationDirectory.get().asFile
        args '-17',
             '-classpath', sourceSets.main.compileClasspath.asPath,
             '-inpath', plainClasses.absolutePath,
             '-aspectpath', configurations.binaryAspects.asPath,
             '-d', output.absolutePath,
             '-showWeaveInfo'
    }
}

tasks.register('wovenJar', Jar) {
    dependsOn tasks.named('weaveMain')
    archiveClassifier = 'woven'
    from(wovenDirectory)
    from(sourceSets.main.output.resourcesDir)
}
```

This is a **skeleton for a project that already has** a `libs/aspects.jar` compiled separately with AspectJ; it does not build that file. Add the aspect JAR to the appropriate dependency classpath if the application needs to reference types in that JAR. A multi-project pipeline should replace the file path with a version-controlled project/artifact dependency.

After wiring the tasks, run:

```bash
gradle clean wovenJar
```

Verify that the JAR with the `woven` classifier contains **classes from `build/woven/main`**, rather than accidentally publishing the default JAR containing unwoven classes. In a real project, add a test task that runs against the woven classes with the required dependency classpath. For properly cacheable tasks, declare `inputs`/`outputs` accordingly, avoid constructing arguments outside task actions in ways that hide dependencies from Gradle, and never use the same directory for both input and output. The skeleton above intentionally separates `wovenJar` to clearly distinguish the woven artifact from the default Java artifact.

If using an external Gradle plugin instead of invoking `ajc` directly, verify that the plugin is maintained, supports your Gradle/JDK versions, and actually wires the weaving task into `test`, `jar`, and `publish`. **Seeing an AspectJ dependency in `build.gradle` does not guarantee weaving is executed.**

## 8. Load-Time Weaving: Declarations at Build Time and JVM Startup

LTW does not weave classes during the normal build. The build must supply three things: **application classes**, **compiled aspect classes**, and **`META-INF/aop.xml`** on the runtime classpath; the JVM launch environment must add the weaving agent.

Example **`src/main/resources/META-INF/aop.xml`** configuration for a compiled aspect with fully qualified name `demo.TraceAspect`:

```xml
<!DOCTYPE aspectj PUBLIC
  "-//AspectJ//DTD//EN"
  "https://www.eclipse.org/aspectj/dtd/aspectj.dtd">
<aspectj>
  <aspects>
    <aspect name="demo.TraceAspect"/>
  </aspects>
  <weaver options="-verbose -showWeaveInfo">
    <include within="demo..*"/>
  </weaver>
</aspectj>
```

*This is a configuration snippet*, not a standalone runnable program. Ensure the file is packaged at the exact path `META-INF/aop.xml` and that the `demo.TraceAspect` class is loaded through a classloader visible to the weaver.

**Illustrative JVM command** on Linux/macOS after preparing `app.jar`, `aspects.jar`, runtime, and agent of matching versions:

```bash
java -javaagent:lib/aspectjweaver-1.9.22.jar   -cp "app.jar:aspects.jar:lib/aspectjrt-1.9.22.jar"   demo.Main
```

Windows environments use `;` for `-cp`. The JAR names in the example represent artifacts already built/placed in the right location; attaching the agent alone does not create `app.jar`, `aspects.jar`, or `aop.xml`. Only if the configuration file is inside `aspects.jar` or `app.jar` and packaged with the proper structure can the weaver read it.

Critical LTW constraints:

- **The agent must be attached before the target classes are defined.** Declaring aspects after a classloader has already loaded classes can cause join points to be missed.
- **Classloaders determine visibility scope.** A weaver does not automatically weave classes already defined by a parent classloader.
- **Separate build config from runtime.** Maven/Gradle resolving `aspectjweaver` in the dependency tree does not mean the final `java` command includes `-javaagent`.
- **Keep CTW/PCW and LTW intentional.** If passing already-woven artifacts into an LTW environment, understand reweaving and ensure configuration does not double-weave unintentionally.
- **Keep packaging and deployment synchronized.** Docker entrypoints, service start commands, test launchers, and staging/prod must receive the same agent, aspect JAR, classpath, and configuration.

When investigating LTW, enable `-verbose` and `-showWeaveInfo` in a controlled reproducible environment, inspect the classloader list, and verify `aop.xml` is actually present on the classpath.

## 9. Designing a Reproducible Build Pipeline

A reliable pipeline orders steps by dependency relationships:

1. **Resolve versions:** pin the JDK toolchain, `aspectjtools`, `aspectjrt`, `aspectjweaver` (if applicable), plugins, and aspect libraries. Ensure version upgrades are controlled.
2. **Compile aspects and Java:** CTW for sources you own, or `javac` followed by preparing binary aspects for PCW.
3. **Weave:** execute the task from well-defined inputs; write woven output to a separate location and record diagnostics.
4. **Test on woven output:** run unit/integration tests with a classpath containing the right artifact and runtime dependencies. If using LTW, tests must pass the agent and configuration equivalent to production.
5. **Package:** prefer packaging only the verified woven artifact, or package the plain artifact along with explicitly declared LTW requirements.
6. **Publish/deploy:** publish hashes, versions, artifact coordinates, and JVM flag instructions; release the exact artifact that was tested.
7. **Post-deploy smoke test:** verify that a representative join point triggers advice exactly once, and a negative case is not falsely matched.

Architectural trade-offs to consider:

- **Source code available:** CTW is usually clearest if aspects need inter-type declarations or Java code directly depends on members added by aspects.
- **External libraries available only as binaries:** PCW is suitable when modifying classes/JARs is permitted; pay attention to licensing, JAR signatures, and provenance of the new artifact.
- **Need to vary weave scope per environment:** LTW provides load-time configuration but increases requirements around JVM flags, classloaders, and debugging.
- **Only need to intercept API boundaries:** proxy/interception may suffice without `ajc`, provided you accept its limitations for non-proxied calls.

In multi-module projects, the module containing aspects must be built before modules using it; however, merely "the aspect module built" does not weave the business module. Wire both the dependency **and** the weaving task/goal in the consuming module, then inspect that module's bytecode.

## 10. Proving the Build Actually Wove the Aspect

Never use exit code 0 or "BUILD SUCCESS" alone as proof. Combine:

| Evidence | Meaning | Limitation |
| --- | --- | --- |
| `-showWeaveInfo` log | Compiler/weaver reports which join points received advice | Logging may be disabled, and match messages do not prove the right artifact was executed |
| `jar tf app.jar` | Confirms classes/resources are inside the released JAR | Does not prove advice was woven solely from class filenames |
| `javap -c -p` or bytecode hash diff | Checks that output classes differ from plain classes as expected | Compiler optimizations or other metadata also change bytecode; inspect carefully |
| Positive smoke test | A representative execution path actually runs advice | Does not cover all signatures or runtime conditions |
| Negative smoke test | Ensures the pointcut is not overly broad with unintended side effects | Does not replace testing complex join point characteristics |
| Classpath/JVM startup log | Proves the LTW agent/config initialized | Agent may start while classes loaded early or excluded remain unwoven |

Minimal smoke test for the `demo.Main` example: when running the woven output, the program prints exactly two lines: `advice before work` then `business work`. When running the plain output, only the business line is printed. Together, these two checks demonstrate the build had a real effect, rather than advice appearing accidentally from another runtime environment.

For live systems, test a method with a narrow pointcut and no side effects; do not choose payment or data-mutation transactions as a smoke test without an isolated environment.

## 11. Build Errors and Root-Cause Fixes

| Symptom | Likely cause | How to check/fix |
| --- | --- | --- |
| `javac` fails on `aspect`, `before()` | Passed `.aj` syntax to the standard Java compiler | Use `ajc` for AspectJ sources and configure source roots properly |
| `ajc` cannot find types | Missing `-classpath` or dependent sources, wrong module build order | List actual dependencies and source inputs |
| `ajc` succeeds but does not weave | Target classes outside sources/inpath, wrong pointcut, missing aspectpath | Inspect `-showWeaveInfo` and which classes are processed |
| Application runs without advice | Built woven output, but runtime classpath uses plain output | Compare launch command, released JAR, and actual loaded classes |
| Class woven twice | Pipeline runs both CTW and PCW, or old output fed back into `-inpath` | Separate inputs/outputs, inspect task graph, and run a clean build |
| AspectJ-related `NoClassDefFoundError` | Runtime classpath missing `aspectjrt` or aspect library | Attach proper runtime dependencies to package/launcher |
| Silent LTW | `-javaagent` not passed, missing `aop.xml`, agent cannot see aspect | Check actual JVM command, JAR contents, and verbose weaver logs |
| LTW misses classes | Loaded before agent/config, different classloader, exclude pattern | Check load timing, classloader, and include/exclude scope |
| Tests pass but production fails | Test/production use different artifacts or agent is missing in one environment | Align test launcher, artifact hashes, and startup flags |
| Incremental build flaky | Missing inputs/outputs on weave task, stale cache, or output overwrites input | Declare proper task graph, clean-rebuild to compare, fix cache dependencies |

**Pitfalls to avoid:** adding a dependency and assuming weaving occurs; using `-classpath` instead of `-inpath`; feeding woven output back into weaving uncontrolled; packaging plain classes after a successful weave; ignoring warnings about unmatched join points; or forgetting to pass the agent when deploying LTW.

## 12. Code Review and CI Checklist

- [ ] Explicitly chose **CTW, PCW, LTW, or proxy interception** based on join point requirements.
- [ ] Compiler and runtime versions are pinned and support the target JDK and bytecode level.
- [ ] Java sources, aspect sources, binary aspects, and libraries are attached to the right classpaths/source roots.
- [ ] `-inpath`, `-aspectpath`, `-d`, and `-outjar` (if used) are used with their exact semantics.
- [ ] Build graph enforces `compile → weave → test → package` in the right direction; CI does not skip weaving.
- [ ] Weaving inputs and outputs do not overwrite each other; cached/clean builds are reproducible.
- [ ] The tested classes/JAR are the exact classes/JAR released; plain output is not accidentally used.
- [ ] Positive/negative tests prove the pointcut hits the right places the right number of times.
- [ ] For LTW: `META-INF/aop.xml`, aspects, runtime dependencies, and `-javaagent` are all present at runtime.
- [ ] Reviewed weave diagnostics and key warnings; never equate "BUILD SUCCESS" with "AOP SUCCESS".
- [ ] Verified classloaders, module boundaries, and executable JAR/container packaging where applicable.

## 13. Authoritative Version Reference Documentation

- [Eclipse AspectJ `ajc` Documentation](https://eclipse.dev/aspectj/doc/latest/devguide/ajc.html): compiler options, `-inpath`, `-aspectpath`, compiler levels, and diagnostics.
- [Eclipse AspectJ Load-Time Weaving](https://eclipse.dev/aspectj/doc/latest/devguide/ltw.html): `META-INF/aop.xml` configuration, agent, classloaders, and weave scope.
- [AspectJ Maven Plugin](https://github.com/dev-aspectj/aspectj-maven-plugin): running the AspectJ compiler from Maven and wiring compiler/runtime versions.
- [AspectJ Maven Plugin Usage](https://dev-aspectj.github.io/aspectj-maven-plugin/usage.html): `compile` and `test-compile` goals.

**Practical principle:** the build must explicitly define **where weaving happens, the input bytecode set, the applied aspects, and the final runnable artifact**. When these four elements are clear, adding AOP becomes a testable and reproducible step rather than relying on an IDE setting or an easily forgotten JVM flag.
