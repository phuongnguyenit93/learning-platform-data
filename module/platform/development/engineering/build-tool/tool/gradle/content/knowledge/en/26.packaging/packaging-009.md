# Connecting Scoped Container Packaging via Tasks or Plugins in Gradle

## 1. The Problem: From a Java Project to a Container Image

Gradle compiles Java, runs tests, and builds JARs and application distributions. However, a **container image** is a different deliverable: it holds application files, Java runtime / base image metadata, filesystem layers, a launcher, default environment settings, and execution permissions. When a project needs container packaging, the question is not merely "where do I invoke `docker build`?"—it is also:

1. **Which task produces the container's inputs?** Java classes, a JAR, a distribution, or an executable script?
2. **Who actually builds the image?** Docker CLI/BuildKit, Jib, or a buildpack plugin?
3. **Is the task graph accurate?** Never use a stale JAR or miss dependencies because tasks ran out of order.
4. **What scope is permitted?** Only the application module needs an image; `test` or normal `build` should not implicitly require a Docker daemon or registry push permissions.
5. **Where does the output live?** An image lives inside a Docker daemon or registry, unlike a `build/libs/app.jar` file that Gradle tracks easily.
6. **What about trust and security?** Base image tags/digests, image labels, secrets, registry permissions, build context, vulnerabilities, and non-root users.
7. **How does CI release it?** Test → build image → smoke test → inspect/scan/sign → push/deploy under a dedicated policy.

**Focus of this lesson:** connecting **a clearly scoped container-packaging step** to Gradle via two approaches: using `Sync` + `Exec` to invoke the Docker CLI, or applying a dedicated plugin such as **Jib**. Never turn every Gradle task into an implicit container build/push step.

~~~text
Java source + resources
          |
          v
compileJava / processResources / classes
          |
          +-------> test ------------------------> CI quality gate
          |
          v
Java application distribution (installDist)
          |
          v
stageContainerContext (Sync)
          |
          v
containerBuild (Exec -> docker build)
          |
          v
Docker daemon: hello-cli:local
          |
          v
containerSmokeTest (Exec -> docker run)
          |
          v
Separate, authorized release/push step
~~~

An alternative path: Jib creates container layers directly from Gradle Java sources, classes, and runtime dependencies **without needing a Dockerfile**. Task `jibDockerBuild` loads the image into the local Docker daemon; `jibBuildTar` writes a TAR; `jib` pushes the image to a registry when explicitly invoked with proper credentials.

## 2. Concepts and Boundaries to Keep Separate

| Concept | What it manages | Example |
| --- | --- | --- |
| Java compilation | Turns source into `.class` files | `compileJava` |
| Runtime classpath | Classes/resources + runtime dependencies | `sourceSets.main.runtimeClasspath` |
| JAR | Archive of classes/resources per Java plugin | `jar` |
| Application distribution | Start scripts, app JAR, and libraries | `installDist`, `distZip` |
| Docker build context | Files the Docker builder is allowed to see | `build/container/context` |
| Dockerfile | Layer order, base image, user, entrypoint | `src/container/Dockerfile` |
| Docker image | Set of layers and container runtime config | `hello-cli:local` |
| Container | Runtime instance started from an image | `docker run --rm ...` |
| Registry | Store/publish location keyed by repo/tag/digest | Internal or cloud registry |
| Gradle `Sync` | Stages exact files into a dedicated directory | `stageContainerContext` |
| Gradle `Exec` | Executes an external process | `containerBuild` |
| Jib | Dedicated Gradle plugin for Java images | `jibDockerBuild`, `jibBuildTar`, `jib` |
| Gradle Build Cache | Caches modeled Gradle task outputs | Not the same as Docker layer cache |
| Docker/BuildKit cache | Reuses image layers and build steps | `docker build` may reuse old layers |

**Note:** `docker build` mutates state inside the Docker daemon (or a remote builder), unlike a pure file-producing Gradle task. Never assume Gradle automatically knows whether local image `hello-cli:local` still exists, was pruned, or has a given digest based solely on a tag string.

### 2.1. Three Scopes to Distinguish

- **Project scope:** build containers only for the executable module `:app`; do not auto-apply the plugin to `:library` or every subproject.
- **Task scope:** only invoking `containerBuild` or `jibDockerBuild` triggers an image build; `test` must not depend on Docker.
- **System scope:** local builds write only to the local Docker daemon; pushing to a registry is a separate step requiring separate credentials and release authorization.

A syntactically valid script that accidentally wires `build.dependsOn(containerPush)` at the root is still **poor design**, because every developer running `./gradlew build` could be prompted for registry credentials or trigger unwanted side effects.

## 3. Choosing the Right Tool: `Exec` Task or Plugin?

| Situation | Reasonable choice | Advantages | Trade-offs |
| --- | --- | --- | --- |
| Organization maintains a standard Dockerfile | `Sync`/`Copy` + `Exec` invoking `docker build` | Explicit CLI/build context, unified Dockerfile | Requires Docker CLI + daemon/BuildKit; cache/tag/security managed manually |
| Simply containerizing a Java app | Jib Gradle plugin | Understands Java classpath, splits layers, supports tar/daemon/registry | Adds plugin and separate metadata/config; not suited to arbitrary OS needs |
| Spring Boot project using Spring Boot plugin | `bootBuildImage` | Integrates Cloud Native Buildpacks and Spring lifecycle | Fits only when Spring Boot plugin and compatible builder/runtime are used |
| Organization standardized on Cloud Native Buildpacks | Buildpack plugin / `pack` / CI pipeline | Builds images per buildpack contracts | Must manage builder images, network/cache/policies |
| Complex multi-stage Dockerfile or native tools | Dockerfile / BuildKit | Full control over OS packages and layers | Easy to bloat context, image size, and attack surface |
| Running Java locally during dev | `application.run` | No container needed | Does not verify image/runtime compatibility |
| Packaging a JAR for Maven repository | `jar` / publishing | Matches library purpose | Does not build an image |
| Pushing to a production registry | Separate release pipeline/task | Clear authorization and auditability | Requires authentication, scanning, approval/attestation |

No plugin replaces understanding **base images**, **image tags/digests**, **runtime users**, **secret injection**, **network policies**, and **image provenance**. Plugins only model the packaging tasks cleanly.

## 4. Designing a Gradle Task Graph with Clear Boundaries

With a Dockerfile approach, a small pipeline should have these relationships:

~~~text
:compileJava
     |
     v
:classes
     |
     v
:jar -----------------------+
                            |
:startScripts --------------+
                            |
                            v
                       :installDist
                            |
                            v
                  :stageContainerContext
                            |
                            v
                      :containerBuild
                            |
                            v
                   :containerSmokeTest
~~~

`installDist` comes from the Application plugin and creates a directory holding launcher scripts and runtime libraries. `stageContainerContext` takes only that directory and the Dockerfile, placing them in a **dedicated build context** without copying the entire source repository. `containerBuild` is an `Exec` task invoking the Docker CLI.

In this model:

- `stageContainerContext` is a Gradle `Sync` with a real directory output, straightforward for incremental checks.
- `containerBuild` is an external side-effect task and must declare an explicit dependency on staging.
- `containerSmokeTest` runs the image and only makes sense after the image build succeeds.
- `test` stays independent of `containerBuild`, unless an organization defines a dedicated **release verification lifecycle** requiring both.
- **Never** wire `containerBuild` into default `build` or `check` just because the task exists.

### 4.1. Task Dependencies and Data Flow

Using `from(tasks.named("installDist"))` inside `Sync` passes **task outputs** as a `CopySpec` source, allowing Gradle to preserve producer/consumer relationships. With `Exec` running an external command line, Gradle cannot infer dependencies from the `"."` argument, so you need:

~~~kotlin
tasks.register<Exec>("containerBuild") {
    dependsOn(stageContainerContext)
    // commandLine("docker", "build", ...)
}
~~~

This is an **explanatory snippet**; the full `stageContainerContext` definition and execution appear in the demo below. `mustRunAfter` is insufficient because it only orders tasks if both are already in the graph rather than forcing the producer to run.

## 5. Complete Demo A: Java 17 + Application Plugin + Dockerfile + `Exec`

This demo uses a tiny Java CLI application. Gradle builds the distribution via `installDist`, stages it into the build context via `Sync`, and calls Docker via `Exec`. You can still compile and run the Java code directly even without Docker installed to separate Gradle issues from daemon issues.

### 5.1. Environment Prerequisites

- JDK 17 and a compatible, organization-approved Gradle Wrapper.
- Docker CLI with a running **Docker Engine/daemon** (or compatible backend) accessible to the current user. On Windows, run Docker Desktop in Linux containers mode or an appropriate Linux builder.
- Network access to pull the Java base image on the first run, or a pre-populated controlled mirror/cache.
- No registry credentials are needed for this local public-base `docker build` demo, though network/proxy settings must still work.
- Do not run sample builds against an unauthorized production Docker daemon; `docker run` starts processes/containers with permissions granted by the daemon.

Project structure:

~~~text
hello-container/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── src/
│   ├── main/java/demo/Main.java
│   └── container/Dockerfile
└── build/                      (generated by Gradle during build)
    ├── install/hello-cli/...
    └── container/context/...
~~~

Do not fabricate dummy Wrapper files. Use Wrapper files matching your project's version, with distribution checksum verification when policy requires.

### 5.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "hello-container"
~~~

### 5.3. Complete `build.gradle.kts`

~~~kotlin
import org.gradle.api.tasks.Exec
import org.gradle.api.tasks.Sync
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    application
}

group = "demo"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

application {
    mainClass.set("demo.Main")
    applicationName = "hello-cli"
}

// Only this directory is sent to the Docker builder.
val containerContextDir =
    layout.buildDirectory.dir("container/context")

// Stage the app distribution + Dockerfile.
// installDist is created by the Application plugin.
val stageContainerContext =
    tasks.register<Sync>("stageContainerContext") {
        group = "distribution"
        description = "Stage only the files required for Docker build"

        from(tasks.named("installDist")) {
            into("app")
        }
        from(layout.projectDirectory.file("src/container/Dockerfile"))

        into(containerContextDir)
    }

// The Docker image is a Docker daemon side effect, not an
// OutputFile managed directly by Gradle.
val containerBuild =
    tasks.register<Exec>("containerBuild") {
        group = "distribution"
        description = "Build local image hello-cli:local with Docker"

        dependsOn(stageContainerContext)

        workingDir = containerContextDir.get().asFile
        commandLine(
            "docker", "build",
            "--tag", "hello-cli:local",
            "."
        )
    }

// Standalone smoke test, executed only when requested.
tasks.register<Exec>("containerSmokeTest") {
    group = "verification"
    description = "Run local image to check its launcher"

    dependsOn(containerBuild)
    commandLine(
        "docker", "run", "--rm",
        "hello-cli:local", "Ada"
    )
}
~~~

**Contract of each part:**

1. `plugins { application }` creates `installDist`, `run`, `jar`, and the Java source-set model.
2. `applicationName = "hello-cli"` names the installed launcher `hello-cli`, while the Java class remains `demo.Main`.
3. `containerContextDir` is a `Provider<Directory>` inside `build`; the root directory is never used as the context.
4. `stageContainerContext` is a `Sync` task. It takes outputs from `installDist` into `app/` and copies the Dockerfile into the context root.
5. `from(tasks.named("installDist"))` preserves producer task provenance because `Sync` is a first-class Gradle task type.
6. `dependsOn(stageContainerContext)` is essential because `docker build` is an external command that does not infer task dependencies automatically.
7. `workingDir` of `containerBuild` points to the context root, so `.` in the Docker command resolves to `build/container/context`.
8. `containerSmokeTest` depends on the image build and runs `docker run --rm` with argument `Ada`, yet never runs automatically during `build` or `test`.
9. `Exec` uses default failure behavior: if `docker` exits non-zero, the Gradle task fails; never set `isIgnoreExitValue = true` just to keep CI green.
10. `Sync` deletes extraneous files inside **its own destination directory**. Therefore, never set `into` to the project root, home directory, or a shared directory holding other tasks' files.

Note: `containerContextDir.get()` here resolves only a path managed by `layout.buildDirectory` when **the requested task is configured**; it does not read or materialize producer task files during the configuration phase. `containerBuild` does not invoke `docker` while Gradle merely evaluates the build script.

### 5.4. Java Source: `src/main/java/demo/Main.java`

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "World";
        System.out.println("Hello from container, " + name + "!");
    }
}
~~~

Uses no external dependencies, network, randomness, or system clock. Output is strictly deterministic based on arguments.

### 5.5. Dockerfile: `src/container/Dockerfile`

~~~dockerfile
FROM eclipse-temurin:17-jre

WORKDIR /opt/app

COPY app/ /opt/app/

RUN chmod +x /opt/app/bin/hello-cli

USER 10001:10001

ENTRYPOINT ["/opt/app/bin/hello-cli"]
~~~

Explanation:

- `FROM` uses a **Linux Java 17 JRE** base with a JVM sufficient for the demo. This is an **illustrative tag**, not digest-pinned, so long-term byte-for-byte reproducibility is not guaranteed.
- `WORKDIR /opt/app` sets the working directory inside the container, distinct from `workingDir` on the Gradle `Exec` task.
- `COPY app/ /opt/app/` reads the **`app/` directory** inside the Gradle-staged Docker build context, never paths outside the context.
- The Application plugin generated `app/bin/hello-cli` and `app/lib/hello-container-1.0.0.jar`; the launcher resolves its relative classpath automatically.
- `RUN chmod +x` guarantees the Unix launcher has its execute bit set inside the Linux image, especially helpful when staging the context on Windows.
- `USER 10001:10001` drops runtime privileges relative to `root`. Since the demo writes no files to the image filesystem, a numeric UID/GID runs cleanly as long as files are readable/executable.
- `ENTRYPOINT` invokes the generated shell launcher; arguments appended after the image name in `docker run` pass straight to Java `Main`.
- No `EXPOSE` is declared because a CLI app opens no network ports. Never add arbitrary port declarations.
- The demo assumes the base image provides a shell and Java to run the Gradle launcher script; when choosing a shell-less distroless image, design a direct Java entrypoint instead.

**Never put** `RUN gradle build` inside the demo's Dockerfile: Gradle has already built the app distribution beforehand. The Dockerfile packages only the runtime distribution, keeping the Gradle Wrapper, sources, and compilers out of the runtime image.

### 5.6. Building and Running

Linux/macOS:

~~~bash
./gradlew -q run --args="Ada"
./gradlew stageContainerContext
./gradlew containerBuild
./gradlew containerSmokeTest
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -q run --args="Ada"
.\gradlew.bat stageContainerContext
.\gradlew.bat containerBuild
.\gradlew.bat containerSmokeTest
~~~

**Stdout line printed by Java `Main` when passed `Ada`:**

~~~text
Hello from container, Ada!
~~~

During `./gradlew containerBuild` and `containerSmokeTest`, the console also shows Gradle/Docker logs. The resulting Docker image name is `hello-cli:local` if the build succeeds; there is no fixed image ID or digest to fabricate.

Running the image directly:

~~~bash
docker run --rm hello-cli:local
docker run --rm hello-cli:local Ada
~~~

Line printed by Java without arguments:

~~~text
Hello from container, World!
~~~

Line printed by Java when passed `Ada`:

~~~text
Hello from container, Ada!
~~~

When using Docker Desktop's Linux backend, the shell launcher inside the image executes under Linux even when Gradle was invoked from Windows PowerShell.

### 5.7. Running Java Source Standalone with `javac`/`java`

The commands below **require no Gradle, Docker, or libraries beyond the JDK**, useful for confirming app logic:

Linux/macOS:

~~~bash
mkdir -p out
javac --release 17 -encoding UTF-8 \
    -d out src/main/java/demo/Main.java
java -cp out demo.Main Ada
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -encoding UTF-8 -d out src\main\java\demo\Main.java
java -cp out demo.Main Ada
~~~

Exact Java stdout:

~~~text
Hello from container, Ada!
~~~

Matching the container example's output because the Java source is identical **does not mean** `javac`/`java` built a container image. It simply isolates application code issues from Gradle/Docker integration.

## 6. Inspecting the Build Context Before `docker build`

After running `./gradlew stageContainerContext`, expected structure:

~~~text
build/container/context/
├── Dockerfile
└── app/
    ├── bin/
    │   ├── hello-cli
    │   └── hello-cli.bat
    └── lib/
        └── hello-container-1.0.0.jar
~~~

Additional runtime dependencies (when declared) are placed by the Application plugin into `app/lib`. The JAR name or layout can vary if the project customizes archives or `applicationDistribution`.

Key security benefit: the Docker builder sees only `build/container/context`, **never the entire project directory**. This context must never contain:

- `.git` and commit history;
- `gradle.properties` holding credentials;
- `~/.gradle`, caches, init scripts;
- `.env` files holding secrets;
- test reports, logs, or unneeded source code;
- private keys, SSH configs, or CI token files;
- stale artifacts from other jobs.

A `.dockerignore` helps when building directly from a repository root. With a **staged context**, the safer model is **allowlisting via `Sync.from(...)`**: sensitive files never enter the context in the first place. You can still add `.dockerignore` inside the context for defense in depth, without treating it as a substitute for restricting inputs at the source.

### 6.1. Why `Sync` Instead of `Copy`?

`Sync` copies required files and deletes stale extra files from the destination by definition. This prevents a removed runtime dependency JAR from lingering in the context and sneaking into the next image build.

`Copy` only adds and overwrites, leaving deleted source files behind in the destination. In container pipelines, **stale files in the context** pose a serious risk.

However, `Sync` **deletes any files in its destination** that it did not copy. Always assign a dedicated output directory inside `layout.buildDirectory` **owned solely by the staging task**—never share it with reports, user data, or CI files.

### 6.2. The Dockerfile Always Resolves Relative to Context Root

In the Dockerfile:

~~~dockerfile
COPY app/ /opt/app/
~~~

`app/` is relative to the **Docker build context**, not the project root and not the folder holding the source Dockerfile. If you run `docker build` with context `.` at the project root without staging, the Dockerfile will not find `app/` at that path.

That is why `Exec`'s `workingDir` must match the staged context, or the Docker command must pass the exact context directory path.

## 7. Common Wiring Errors Between Gradle and Docker

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `COPY app/ ...` reports not found | Docker build context lacks `app/` | Run `stageContainerContext` and pass the right context |
| Direct Docker build passes, Gradle task fails | Gradle `Exec` working directory differs | Check `workingDir`, daemon env, and CLI `PATH` |
| Gradle `containerBuild` runs before `installDist` | Missing producer/consumer task relationship | `Sync.from(installDist)` and `Exec.dependsOn(stage)` |
| Image contains a stale JAR | Context retained stale outputs or upstream didn't run | Use `Sync` consuming `installDist` outputs |
| `docker: command not found` | Docker CLI absent from `PATH` | Install/provision CLI or use a plugin/another CI builder |
| `Cannot connect to Docker daemon` | Engine/Desktop stopped, socket permissions, wrong remote context | Inspect `docker info` and daemon permissions |
| `permission denied` running launcher | Unix script lacks execute bit | `chmod +x` in Dockerfile or source |
| `Unable to access jarfile` / `ClassNotFound` | Altered launcher/lib layout or missing runtime deps | Inspect `app/bin`, `app/lib`; use proper distribution |
| `exec format error` | Incompatible image platform / CPU architecture | Choose matching base/platform and builder |
| `no such file or directory` even though script exists | Missing shebang/interpreter, CRLF, or distroless base | Check shell, line endings, and binary architecture |
| CI image builds yet `docker run` fails | Wrong Java JRE, env, working dir, permissions, or external service | Smoke test built image and check logs |
| `docker build` runs on every `build` | Task wired to broad lifecycle | Remove `build.dependsOn(containerBuild)` outside explicit policy |
| Docker build cache "succeeds" yet image is wrong | Wrong cached layer, context, or tag | Inspect image ID/digest, context, and target daemon |
| `Sync` deletes unintended files | Shared destination directory | Use a dedicated build output directory, never project root |

### 7.1. Corresponding Diagnostic Commands

~~~bash
./gradlew stageContainerContext --dry-run
./gradlew containerBuild --dry-run
./gradlew stageContainerContext --info --console=plain

docker version
docker info
docker image inspect hello-cli:local
docker run --rm hello-cli:local Ada
~~~

`--dry-run` shows the planned task graph without invoking Docker or creating the context. `docker image inspect` prints live metadata with no fixed stdout. Docker daemon failures must be resolved at the environment level; editing Java sources while the daemon is down will not help.

### 7.2. Never Mask Docker's Exit Code

With `Exec`, non-zero exit codes normally fail the Gradle task. Setting `isIgnoreExitValue = true` irresponsibly lets Gradle report success even when the Docker build failed.

When wrapping commands or writing custom task types, always inspect the process exit code and preserve `stderr`. Never swallow errors in a `try/catch` block just to keep an image release pipeline green.

## 8. `Exec` Tasks: Strengths and Limitations

`Exec` is a built-in task for running external processes. It fits well when:

- Your organization already standardizes on Dockerfiles/BuildKit.
- Gradle only needs to orchestrate **a clearly named integration step**.
- CI provides a valid Docker CLI and builder.
- No Java-specific plugin is needed to split classpath layers.
- Developers want to reproduce the exact Docker command outside Gradle.

However, `Exec` **does not understand Docker image semantics**:

1. The Docker daemon uses its own cache outside the Gradle Build Cache.
2. Tag `hello-cli:local` can be overwritten by another process.
3. An image inside the Docker daemon is not a declared Gradle file output.
4. Gradle may re-run the `Exec` task while Docker still reuses cached layers.
5. The Docker command may depend on network, socket permissions, or credentials Gradle does not provision.
6. Side effects of `docker push` must never be modeled as cacheable task outputs.

**Never annotate a raw Docker-building `Exec` task with `@CacheableTask` and emit a dummy flag file to "skip" image builds**, because a flag file on disk does not prove the Docker daemon still holds the image. When a verifiable on-disk artifact is needed, look into `docker save` or Jib's `jibBuildTar` and manage outputs/provenance verifiably.

### 8.1. Keeping Container Builds Out of Regular `build`

An anti-pattern:

~~~kotlin
// AVOID if normal build/test runs should not require Docker or a registry:
tasks.named("build") {
    dependsOn("containerBuild")
}
~~~

This forces `./gradlew build` on every developer workstation to require a Docker daemon. If `containerBuild` also pushes, every developer might even need registry credentials.

Only wire it into the normal lifecycle when an **explicit policy** requires every build to produce an image. A safer approach: define `containerBuild` and have an explicit CI job invoke it after tests pass.

## 9. Complete Demo B: Jib Gradle Plugin Without a Dockerfile

When the target is a **Java application** with no complex OS packages or custom multi-stage Dockerfile needs, **Jib** is worth considering. Jib reads Java classes, resources, and runtime dependencies to assemble container layers, separating dependency layers from class files to minimize work when only source code changes.

Per the Gradle Plugin Portal as of November 2026, the plugin ID is `com.google.cloud.tools.jib` and the latest confirmed release covered here is **3.5.4** (released 14/07/2026). In real projects, pin an organization-approved version and check compatibility with your Gradle Wrapper and JDK; never confuse the plugin version with the Java version.

**The Jib approach is an ALTERNATIVE to the Dockerfile/`Exec` approach.** Never paste both configurations into one project and force them to run together unless you deliberately maintain two independent pipelines.

### 9.1. Java Project Using Kotlin DSL and Jib

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "hello-jib"
~~~

`build.gradle.kts`:

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    application
    id("com.google.cloud.tools.jib") version "3.5.4"
}

group = "demo"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

application {
    mainClass.set("demo.Main")
}

jib {
    from {
        image = "eclipse-temurin:17-jre"
    }
    to {
        image = "hello-cli:jib-local"
    }
    container {
        mainClass = "demo.Main"
        user = "10001:10001"
        jvmFlags = listOf("-Dfile.encoding=UTF-8")
    }
}
~~~

`src/main/java/demo/Main.java` is the exact same Java file from **section 5.4**, not a different class. Jib uses the same Java `Main` logic yet builds the image **without `installDist` or a `Dockerfile`**. `container.mainClass` is set explicitly to avoid ambiguity when a project contains multiple `main` methods.

### 9.2. Jib Tasks and Prerequisites

| Task | Output / side effect | Docker daemon? |
| --- | --- | --- |
| `jibDockerBuild` | Loads image into local Docker daemon | **Requires** matching daemon/client |
| `jibBuildTar` | Writes image TAR to disk (typically `build/jib-image.tar`) | **No** Docker daemon needed to create TAR |
| `jib` | Builds and pushes image to a container registry | **No** Docker daemon needed; **requires registry/network/credentials** |
| `run` | Runs Java app inside Gradle | No daemon needed |
| `build` | Standard build/test | Does not automatically run Jib tasks unless wired |

Running the local image:

~~~bash
./gradlew jibDockerBuild
docker run --rm hello-cli:jib-local Ada
~~~

Java `Main` is expected to print:

~~~text
Hello from container, Ada!
~~~

When no Docker daemon is available, you can build a TAR:

~~~bash
./gradlew jibBuildTar
~~~

To load the TAR into a Docker daemon in a separate step:

~~~bash
docker load --input build/jib-image.tar
~~~

**Do not** mistake `jibBuildTar` for a registry push. Invoke `jib` only in authorized release stages. If no valid registry target is configured, Gradle/Jib will ask for image coordinates/credentials and fail—never guess a valid registry automatically.

### 9.3. Layering Advantages

Jib separates dependency JARs, classes, and resources into distinct layers. When only Java sources change, dependency layers do not necessarily rebuild; actual caching also depends on metadata, base images, and plugin versions.

Jib attempts to produce reproducible images by default using stable (epoch-based) timestamps. Still, **base image tags can mutate** and other inputs must be pinned/verified for true reproducibility. Jib also writes image digest and ID outputs, typically under `build/jib-image.digest` and `build/jib-image.id` per its documentation.

### 9.4. Do Not Treat Jib as a Dockerfile Runner

Jib and `docker build` are **two different packaging mechanisms**. Jib ignores the Dockerfile from section 5 when assembling Java layers its own way. If OS packages must be installed or a complex multi-stage Dockerfile is required, use Dockerfile/BuildKit or a vetted extension.

Also avoid assuming Jib always infers the right JVM main class: while it can infer in simple cases, setting `jib.container.mainClass` explicitly is safer whenever multiple main classes exist.

## 10. Equivalent Groovy DSL

### 10.1. Docker CLI/`Exec` in Groovy DSL

Assuming the Application plugin is applied, a Groovy build script can wire the corresponding tasks:

~~~groovy
plugins {
    id 'application'
}

application {
    mainClass = 'demo.Main'
    applicationName = 'hello-cli'
}

def contextDir = layout.buildDirectory.dir('container/context')

def stageContainerContext = tasks.register('stageContainerContext', Sync) {
    from(tasks.named('installDist')) {
        into 'app'
    }
    from layout.projectDirectory.file('src/container/Dockerfile')
    into contextDir
}

tasks.register('containerBuild', Exec) {
    dependsOn stageContainerContext
    workingDir = contextDir.get().asFile
    commandLine 'docker', 'build', '--tag', 'hello-cli:local', '.'
}
~~~

This is an **equivalent Groovy DSL skeleton**; running it requires the same `settings.gradle`, `Main.java`, Dockerfile, JDK, and Docker Engine as demo A. Never mix Groovy syntax like `id 'application'` into `build.gradle.kts`.

### 10.2. Jib in Groovy DSL

~~~groovy
plugins {
    id 'application'
    id 'com.google.cloud.tools.jib' version '3.5.4'
}

application {
    mainClass = 'demo.Main'
}

jib {
    from {
        image = 'eclipse-temurin:17-jre'
    }
    to {
        image = 'hello-cli:jib-local'
    }
    container {
        mainClass = 'demo.Main'
        user = '10001:10001'
    }
}
~~~

This is the **alternative** approach with the Jib plugin. When adapting the Groovy demo for Java 17, include the matching toolchain/encoding configuration as in Kotlin DSL (or build with an appropriate JDK) rather than treating a snippet as a full production config.

## 11. Multi-Project Builds: Only Executable Modules Build Images

Suppose a repository has:

~~~text
workspace/
├── settings.gradle.kts
├── api/
│   └── build.gradle.kts
├── core/
│   └── build.gradle.kts
└── app/
    ├── build.gradle.kts
    └── src/container/Dockerfile
~~~

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "workspace"
include(":api", ":core", ":app")
~~~

`app/build.gradle.kts` can declare:

~~~kotlin
plugins {
    application
}

dependencies {
    implementation(project(":core"))
    implementation(project(":api"))
}

application {
    mainClass.set("com.example.app.Main")
}
~~~

Then place the **container staging/`Exec` tasks strictly inside `:app`**, just like demo A. Those snippets show only dependency/plugin wiring and are not runnable until `com.example.app.Main` and the related module sources exist.

Commands:

~~~bash
./gradlew :app:run
./gradlew :app:containerBuild
./gradlew :app:containerSmokeTest
~~~

The Java plugin and project dependency model connect `:app` to `:core` and `:api`. Never write:

~~~kotlin
// ANTI-PATTERN if every subproject is forced to build an image.
subprojects {
    apply(plugin = "com.google.cloud.tools.jib")
}
~~~

because `:core` may be a library with no `main` method. If only the application needs an image, apply Jib **only in `:app`**, or use a clearly scoped convention plugin applied explicitly to executable modules.

### 11.1. When Are Convention Plugins Useful?

When an organization has many microservices sharing container policies (base image, labels, non-root user, registry, scanning), create a **convention plugin** providing standardized Gradle tasks and configuration. Services apply that plugin explicitly instead of copy-pasting arbitrary `allprojects` blocks.

A convention plugin should provide:

- non-colliding task names;
- properties for image repo/tag/platform;
- output providers for staging artifacts;
- clear separation among local build, publish, and deploy;
- validation of registry/tag inputs without leaking credentials;
- compatibility with Gradle Configuration Cache where possible;
- plugin tests using sample consumer projects.

**Do not** create an internal plugin just to wrap a single `docker build` line for a tiny project; a clear `Exec` task suffices. Introduce abstraction only when it genuinely eliminates duplication and enforces policy.

## 12. Distinguishing Local Build, Push, and Deploy

| Action | Example command | Side effect | Risks |
| --- | --- | --- | --- |
| Compile/test | `./gradlew test` | Gradle outputs | Unreliable tests, missing dependencies |
| Local Docker build | `./gradlew containerBuild` | Image in local daemon | Docker socket access and base image trust |
| Local Jib | `./gradlew jibDockerBuild` | Image in daemon | Requires daemon |
| Jib image TAR | `./gradlew jibBuildTar` | `build/jib-image.tar` | Artifact holds code/deps; control access |
| Image smoke test | `docker run --rm ...` | Container process | App side effects |
| Push | `docker push ...` or `./gradlew jib` | Image in registry | Credentials, tag overwrite, auditing |
| Deploy | Separate Kubernetes/Cloud/Helm/CI tool | Alters live running systems | Rollout/rollback, production privileges |

**Building is not deploying.** Never treat image creation as permission to publish or roll out. Registry pushes and production deployments need approval gates, scanning/signing, policies, and often separate jobs with isolated credentials.

### 12.1. Why Image Tags Are Not Enough

A tag such as `hello-cli:local` or `service:latest` is a **mutable pointer**. Two builds using the same tag do not guarantee the same digest. In CI, use immutable tags tied to a commit SHA or release version, for example:

~~~text
registry.example.com/team/hello-cli:<commit-sha>
~~~

This is a **naming pattern**, not a push command or real digest. In production, reference the image **digest** in deployment manifests when policy requires pinning exact bytes. Always obtain digests from **actually built/pushed images**, never invent a plausible-looking hash.

### 12.2. Base Image Tags Can Also Change

The demo Dockerfile uses `eclipse-temurin:17-jre` for readability, yet that tag can be updated upstream by the vendor. When reproducibility or provenance is required, pin the base image by verified digest:

~~~dockerfile
# FORMAT illustration, not a real digest:
# FROM eclipse-temurin:17-jre@sha256:<trusted-digest>
FROM eclipse-temurin:17-jre
~~~

**Never paste `<trusted-digest>` into a real Dockerfile**; it only shows the format. Obtain real digests from a trusted registry, manage updates so you keep receiving security patches, and run vulnerability scans.

## 13. Security: Limiting Context, Secrets, and Low-Privilege Runtime

### 13.1. Docker Daemon Socket Access Is High Privilege

Access to a host Docker daemon normally grants deep control over the host and container runtime; never let untrusted PR jobs access a privileged Docker daemon holding secrets or production rights. In CI, use isolated builders/runners with least privilege.

### 13.2. Never Put Secrets into Docker Image Layers

Avoid:

~~~dockerfile
# UNSAFE way to pass tokens into an image.
ARG API_TOKEN
ENV API_TOKEN=some-private-token
RUN echo "$API_TOKEN" > /opt/app/token.txt
~~~

`ARG`, `ENV`, and layer files can leak through image metadata, layers, build logs, or caches. For build-time secrets, use **BuildKit secret mounts** or authorized registry/cloud mechanisms in CI—never use build arguments to hide credentials. For runtime secrets, inject them at deploy time via a secret manager instead of baking them into images.

Similarly with Jib, never hardcode usernames or passwords inside `jib.to.auth` in source or Gradle logs. Use credential helpers, CI service accounts, and plugin-supported auth mechanisms, and never log tokens or push to untrusted registries.

### 13.3. Hardening Container Runtime

- Run under a non-root UID/GID whenever the image and app allow.
- Grant only necessary file permissions.
- Do not let the JVM write into source or read-only image layers; use writable volumes/temp mounts per policy.
- Do not `EXPOSE`/publish ports if a CLI app needs none.
- Do not install OS packages, compilers, or build tools into the runtime image unless needed.
- Select base images only from trusted registries with a vulnerability-patching policy.
- Run image scanners, provenance generation, and signing per the approved release pipeline.
- For services, configure health checks and graceful shutdown for the specific app.

### 13.4. `.dockerignore` Is Not Cryptography

A Dockerfile can receive the entire build context sent by the CLI. `.dockerignore` filters out unneeded files, yet **does not replace** building an allowlisted context from staged artifacts. In the demo, Gradle staging copies only the app distribution and Dockerfile, keeping the repository root away from the Docker builder.

If using a direct root context (an alternative pattern), audit `.dockerignore` to exclude `.git`, `.gradle`, build reports, `.env`, credentials, private keys, and unneeded files while ensuring **artifacts meant for `COPY` are not excluded**.

## 14. Gradle Build Cache, Docker Cache, and Jib Cache

Three distinct caching layers:

| Mechanism | Inputs / outputs | When helpful |
| --- | --- | --- |
| Gradle incremental / Build Cache | Inputs/outputs of `compileJava`, `jar`, `installDist`, `Sync` when cacheable | Skips rebuilding unchanged Java artifacts/staging |
| Docker/BuildKit layer cache | Dockerfile instructions, build context contents/metadata, base image | Reuses layers when rebuilds are unneeded |
| Jib layer/cache | Java classes/resources/dependencies, base layers, Jib metadata | Separates dependency layers from fast-changing source |

**Invalid inference:** re-running `:containerBuild` does not force Docker to rebuild every layer; the Docker builder may hit its cache. Conversely, Gradle reporting `UP-TO-DATE` for `stageContainerContext` does not guarantee the image still exists in the daemon.

### 14.1. Do Not Abuse Fake Outputs

Never declare:

~~~kotlin
// ANTI-PATTERN: a fake flag file does not prove the image exists.
tasks.register("fakeDockerBuild") {
    outputs.file(layout.buildDirectory.file("image-built.flag"))
    doLast {
        // Did not verify image or compare daemon state.
    }
}
~~~

If that flag file remains, Gradle skips the task even if the Docker daemon dropped the image or someone retagged it. A container-build task with daemon side effects must be modeled honestly. When a concrete artifact file is needed, export an image TAR and publish the archive digest.

### 14.2. Image Reproducibility

For image digests to be meaningfully comparable, control:

- Java, Gradle Wrapper, and toolchains.
- Runtime dependencies/plugins and verified checksums.
- Base image digest and platform.
- Dockerfile/Jib configuration, entrypoint, environment, UID/GID.
- Archive timestamps, ordering, and permissions.
- Build arguments, source version, labels, creation time, and tool versions.
- Registry/mirror, builder platform, and compression/media format.

Two identically behaving images **do not necessarily share the same digest** if metadata, layers, or timestamps differ. Jib supports deterministic timestamps; Docker BuildKit offers reproducible build options, yet no magic flag pins uncontrolled external inputs.

## 15. Multi-Platform Containers: Differences Between Build and Run

An image built for `linux/amd64` will not run natively on `linux/arm64` unless a matching platform variant or emulation is configured. Common error:

~~~text
exec format error
~~~

With Docker Buildx, CI can build multi-platform images using proper tooling:

~~~bash
docker buildx version
docker buildx ls
~~~

Depending on builder and multi-platform support, `docker buildx build` provides `--platform` and export/push flags. **Do not casually add `--push` to local Gradle `containerBuild`**: registry publication is a separate authorized action with credentials and auditing. Verify that the base image provides variants for every target architecture and that native JVM libraries/OS dependencies are compatible.

With Jib, certain versions support selecting base platforms; check your version's docs rather than assuming every config emits multi-arch images automatically.

## 16. Running the Image and Verifying Runtime Instead of Trusting `BUILD SUCCESSFUL`

After container build:

~~~bash
docker image inspect hello-cli:local
docker run --rm hello-cli:local Ada
~~~

For the demo, the app prints:

~~~text
Hello from container, Ada!
~~~

Yet a production smoke test should verify more thoroughly:

1. Does the actual Java version inside the image support the class file major version?
2. Are the classpath and all runtime dependency JARs intact?
3. Can the non-root user read and write required directories?
4. Is configuration injected at runtime rather than hardcoded into the image?
5. Do service startup and health readiness checks pass under real conditions?
6. Does the container exit cleanly with the expected code and release resources?
7. Are external services mocked/isolated or pointed at dedicated test instances?
8. Are OCI image metadata, digest, provenance, and SBOM/scan records stored per policy?

**Never treat image build success as proof the app works.** A Dockerfile can build cleanly even with a broken `ENTRYPOINT` path; only a smoke test catches that.

### 16.1. Running CI Tests Before Building the Image

CI can run:

~~~bash
./gradlew clean test
./gradlew containerBuild
./gradlew containerSmokeTest
~~~

This is an illustrative workflow for a single project. If `test` fails, CI stops before the image stage per policy. You do not have to hardcode `containerBuild.dependsOn(test)` everywhere when CI already orchestrates quality gates cleanly. If an organization wants a graph-enforced guarantee for a dedicated release target, register a separate lifecycle task **without touching default `build`**.

## 17. Designing an Explicit Release Task

You can register a dedicated composite task invoked solely by CI:

~~~kotlin
tasks.register("verifyContainerRelease") {
    group = "verification"
    description = "Run tests and verify the locally built image"
    dependsOn("test", "containerSmokeTest")
}
~~~

**This is a supplementary snippet for demo A.** It pulls both `test` and `containerSmokeTest` into the graph, yet Gradle does not guarantee `test` finishes **before** `containerBuild` starts since the two branches are independent. If policy strictly requires tests to pass prior to Docker build, either:

- Use two sequential CI stages where failing tests skip the image stage; **or**
- Declare an explicit dependency edge inside a release-specific configuration, such as `containerBuild.dependsOn("test")` in the module/release setup.

Never rely on `mustRunAfter` as a mandatory gate: it orders tasks only when both are already scheduled, without scheduling `test` itself.

### 17.1. High-Privilege Tasks Run Only When Explicitly Requested

- `containerBuild`: creates only the local image.
- `containerSmokeTest`: runs the local image and validates assumptions.
- `containerPush` or `jib`: runs only in authorized registry release stages.
- `containerDeploy`: runs only in approved deployment stages.

Separating task names by action verbs protects developers from unexpected lifecycle side effects.

## 18. Using Buildpacks or Spring Boot Instead of Jib/Dockerfile

A Spring Boot project applying the Spring Boot plugin gains the `bootBuildImage` task (depending on plugin version). It uses Cloud Native Buildpacks with an appropriate builder to containerize the executable application.

**Never write `tasks.named("bootBuildImage")` in a project using only the Java/Application plugin**, because that task does not exist. You need:

1. The right version of the Spring Boot plugin applied.
2. A compatible Boot artifact and builder image.
3. A Docker/buildpack daemon or remote builder per plugin requirements.
4. Runtime metadata/base image policy and target image tagging.
5. Secret-free management of buildpack environment variables.
6. A separate CI workflow for scanning, signing, and pushing.

Buildpacks shine when organizations manage builder stacks and want to avoid maintaining Dockerfiles; Jib shines for Java classpath layering; Dockerfiles shine when full control over the OS filesystem/runtime is needed. **Pick one intentional primary path** to avoid diverging image behaviors.

## 19. Container Artifacts and Gradle Publications Are Two Separate Systems

`maven-publish` handles Maven artifacts (JAR/POM/Gradle Module Metadata), whereas OCI registries handle image manifests, layers, and digests. Publishing a JAR to Maven does not push an image.

In CI:

~~~text
Java source
   |
   +--> test/check
   |
   +--> jar/distribution
             |
             +--> container image
                        |
                        +--> scan/SBOM/sign
                                   |
                                   +--> registry push
                                               |
                                               +--> deployment
~~~

Each stage has its own artifact, provenance, and permissions. Never assume "JAR upload succeeded" means the registry image was updated, or that building a container image created a Maven publication.

When artifact signing or attestations are required, never log private keys. Use organization-approved OCI-aware tooling, scanning policies, and identity-based authentication wherever possible.

## 20. Multi-Module Builds and Convention Plugins: Common Pitfalls

| Issue | Cause | Resolution |
| --- | --- | --- |
| Every subproject gets `containerBuild` | Applied container plugin inside `allprojects` | Apply only to executable modules |
| Image lacks library module code | App lacks project dependency | Add `implementation(project(":core"))` in app |
| Consumer reads `../lib/build/libs/*.jar` | Hardcoded output path of another project | Use Gradle dependency/artifact providers |
| `build` task slowed down by Docker | Wired into root lifecycle | Separate container tasks and CI stages |
| Jib infers wrong `mainClass` | Multiple entry points or plugins | Set `jib.container.mainClass` explicitly |
| Docker image tags overwritten across jobs | Shared `:latest`/`:local` in a shared daemon | Per-commit tags, isolated builders/namespaces |
| Docker build on Windows fails on Linux image | Shell/permissions/CRLF/cross-platform issues | Check Linux Docker backend and launcher |
| Registry push prompts for password locally | Push wired accidentally into `build` | Isolate publish job and secret scope |
| Generated context lacks dependency JARs | Used `jar` instead of `installDist` | Use distribution or Jib runtime classpath |
| Two tasks write to same Docker context | Overlapping outputs | Let one `Sync` task own the destination |
| CI uses untrusted shared host Docker daemon | Over-privileged socket | Dedicated isolated builder |
| Container runs as root | Default Dockerfile/base behavior | Set non-root UID/GID and check filesystem permissions |

### 20.1. Library Modules Do Not Need Images

A library Gradle module emits a JAR for apps to consume. It **has no main class** to execute directly inside a container. Never auto-apply Jib to every library module; Jib would lack an entry point or create meaningless images. Only deployable apps/services belong in container packaging configs.

### 20.2. Concurrent Builds Colliding on Shared Docker Tags

Two Gradle builds or CI jobs sharing one Docker daemon and targeting tag `hello-cli:local` can overwrite each other. Separate workspaces do not help when **the daemon's image tag** is shared.

Solution: use per-run/per-commit unique tags, isolated Docker contexts/builders, and never rely on a shared mutable tag for security or reproducibility checks. For releases, record exact digests and push to registries per staging/prod policy.

## 21. Practice Exercises with Answers

**Exercise 1 — Distinguishing artifacts.** `./gradlew jar` built a JAR. Does a Docker image automatically appear?  
**Answer:** No. Container images require a separate Docker, Jib, or buildpack stage.

**Exercise 2 — Choosing a task.** A project already has a Dockerfile and a Docker daemon in CI. Which Gradle task can invoke Docker?  
**Answer:** `Exec`, with `commandLine("docker", "build", ...)` and accurate task dependencies.

**Exercise 3 — Scope.** A multi-project build has library `:core` and executable `:app`. Which module should configure `containerBuild`?  
**Answer:** `:app`, not every subproject.

**Exercise 4 — Image input.** Why does the demo use `installDist` instead of just `jar`?  
**Answer:** The distribution includes launcher scripts, the application JAR, and runtime dependencies, well suited for packaging a CLI.

**Exercise 5 — Context.** The Dockerfile has `COPY app/ /opt/app/`. Where does `app/` come from?  
**Answer:** From `build/container/context/app` created by the `Sync` staging task; the Docker builder resolves paths relative to the context root.

**Exercise 6 — Ordering.** `containerBuild` has only `mustRunAfter(stageContainerContext)`. Is that enough to guarantee staging always runs?  
**Answer:** No; use `dependsOn(stageContainerContext)` because the Docker CLI lacks automatic provider provenance.

**Exercise 7 — Runtime output.** Running `docker run --rm hello-cli:local Ada` with the Java demo prints what?  
**Answer:** `Hello from container, Ada!`.

**Exercise 8 — Without Docker.** Which tools can test Java `Main` directly?  
**Answer:** `javac --release 17` and `java -cp ... demo.Main`; this does not test the container image.

**Exercise 9 — Docker daemon.** Does `jibDockerBuild` need a local daemon?  
**Answer:** Yes, it needs an accessible Docker daemon/client.

**Exercise 10 — Jib TAR.** What does `jibBuildTar` produce?  
**Answer:** An image TAR, typically `build/jib-image.tar`, requiring no Docker daemon to create.

**Exercise 11 — Registry.** Which Jib task pushes the image to a registry?  
**Answer:** `jib`, requiring valid target registry and credentials; never trigger it implicitly inside `build`.

**Exercise 12 — Local image ID.** Can you hardcode a "guaranteed" image digest into a README before building?  
**Answer:** No. Digests must be observed from an actually built image and verified.

**Exercise 13 — Tags.** Does using `:latest` guarantee a reproducible image?  
**Answer:** No; tags are mutable. Pin base image digests and track output digests when needed.

**Exercise 14 — Security.** Why avoid `ARG PASSWORD` to pass secrets into a Docker image?  
**Answer:** Values can leak in layers, metadata, logs, and caches; use BuildKit secrets or controlled secret injection.

**Exercise 15 — Least privilege.** Why does the demo Dockerfile specify `USER 10001:10001`?  
**Answer:** To run the JVM under a non-root UID/GID when filesystem and application needs allow.

**Exercise 16 — Caching.** Does Gradle reporting `stageContainerContext` `UP-TO-DATE` prove the Docker image still exists in the daemon?  
**Answer:** No. The staging output is files on disk; the daemon's image store is separate state.

**Exercise 17 — `Sync`.** Should `stageContainerContext` write into the root directory containing sources and user files?  
**Answer:** No; `Sync` deletes unowned files. Always use a dedicated build directory.

**Exercise 18 — `build`.** Should `build.dependsOn(containerBuild)` be wired unconditionally for all developers?  
**Answer:** Usually no; it forces Docker as a prerequisite across the entire build even when developers do not need images.

**Exercise 19 — Spring Boot.** Does a plain Java project without the Spring Boot plugin automatically have `bootBuildImage`?  
**Answer:** No. That task belongs to the Spring Boot plugin integration.

**Exercise 20 — Jib scope.** Should a library module without a main class apply Jib by default?  
**Answer:** No; container packaging requires an executable entry point and should not auto-apply to all modules.

**Exercise 21 — CI.** An image builds cleanly, yet `docker run` fails. Can you conclude Gradle's compile task failed?  
**Answer:** No; inspect `ENTRYPOINT`, launcher permissions, classpath, container Java version, env vars, and runtime service dependencies.

**Exercise 22 — Docker context.** What is the advantage of a staged context over `docker build .` at the repository root?  
**Answer:** Sends only required artifacts and the Dockerfile, reducing build context size and preventing leaks of secrets, sources, and logs.

**Exercise 23 — Smoke test.** Which single task in demo A builds and executes the verification test?  
**Answer:** `./gradlew containerSmokeTest`; the task graph pulls in `containerBuild` and staging first.

**Exercise 24 — CI gate.** Does a lifecycle task depending on both `test` and `containerBuild` guarantee `test` passes before the image builds?  
**Answer:** Not automatically, as Gradle can execute independent branches in parallel. Use sequential CI stages or an explicit dependency edge.

**Exercise 25 — Publication.** Does Maven `publish` push an OCI image to a registry?  
**Answer:** No; Maven artifacts and OCI images use distinct publication models.

## 22. Container Pipeline Preparation Checklist

- [ ] Does the project have an executable entry point rather than being only a library?
- [ ] Have you selected one primary path: Dockerfile/`Exec`, Jib, or buildpack?
- [ ] Are `containerBuild`/Jib plugins applied only to deployable modules?
- [ ] Do container tasks have clear names and groups without hijacking `build`/`test`?
- [ ] Are source app/dist/JAR outputs built before Docker/Jib consumes them?
- [ ] Are `TaskProvider`/output provenance or `dependsOn` edges accurate?
- [ ] Does the Docker build context contain only necessary files without leaking `.git`/secrets?
- [ ] When using `Sync`, does the task exclusively own its destination directory?
- [ ] Have Docker CLI/daemon or Jib plugin/registry prerequisites been verified?
- [ ] Does the Java runtime in the base image support the application's bytecode version?
- [ ] For apps with runtime dependencies, are the launcher and classpath complete?
- [ ] Does `ENTRYPOINT` run and does a container smoke test check output and exit code?
- [ ] Does the container run non-root where filesystem and app permissions permit?
- [ ] Are base image tags/digests and security update policies defined?
- [ ] Are credentials kept out of Dockerfile `ARG`/`ENV`, image layers, and Gradle logs?
- [ ] Are local build, image push, and deploy separated with distinct privileges?
- [ ] Are registry target, tag, digest, and release provenance clearly recorded?
- [ ] Are shared mutable image tags avoided across concurrent CI jobs?
- [ ] Have Docker/BuildKit cache boundaries vs. Gradle Build Cache been accounted for?
- [ ] If using Jib, are `jibDockerBuild`, `jibBuildTar`, and `jib` properly distinguished?
- [ ] If using buildpacks, are plugin, builder, and runtime policies handled separately?
- [ ] Are multi-platform images built only when builder and base image support them?
- [ ] Does the CI quality gate verify tests and image before authorized publishing?
- [ ] Is an appropriate image vulnerability scan, SBOM, signing, and rollback plan in place?

## 23. Official Documentation

- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`, `installDist`, `startScripts`, runtime distributions.
- [Gradle — Working with Files](https://docs.gradle.org/current/userguide/working_with_files.html): `Sync`, `CopySpec.from(TaskProvider)`, build directory, and task outputs.
- [Gradle — Exec task DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.Exec.html): `commandLine`, `workingDir`, exit behavior.
- [Gradle — Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html): `dependsOn` vs. `mustRunAfter`, task graph.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register`, `TaskProvider`, and lazy configuration.
- [Gradle Plugin Portal — Jib](https://plugins.gradle.org/plugin/com.google.cloud.tools.jib): plugin ID, version 3.5.4 (2026).
- [Jib Gradle Plugin — README](https://github.com/GoogleContainerTools/jib/blob/master/jib-gradle-plugin/README.md): `jib`, `jibDockerBuild`, `jibBuildTar`, image config, and layers.
- [Jib — FAQ](https://github.com/GoogleContainerTools/jib/blob/master/docs/faq.md): Docker daemon, tar, entrypoint, and troubleshooting.
- [Docker Docs — Build Context](https://docs.docker.com/build/concepts/context/): context semantics, file visibility, and `.dockerignore`.
- [Docker Docs — Dockerfile Reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `COPY`, `RUN`, `USER`, `ENTRYPOINT`.
- [Docker Docs — Build Best Practices](https://docs.docker.com/build/building/best-practices/): pinning base image digests, minimizing context, caching, and security updates.
- [Docker Docs — Build Secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret mounts instead of secrets in `ARG`/`ENV`.
- [Docker Docs — Cache Optimization](https://docs.docker.com/build/cache/optimize/): Docker layer caching and build context.
- [Spring Boot — Gradle Plugin Packaging](https://docs.spring.io/spring-boot/gradle-plugin/packaging.html): `bootBuildImage`/buildpacks when using the Spring Boot plugin.

**Conclusion:** The cleanest way to integrate container packaging into Gradle is **modeling a small, explicitly named, well-scoped pipeline**. With a Dockerfile, `installDist` builds the application distribution, `Sync` stages a safe context, and `Exec` runs `docker build` only on demand; the task graph encodes dependencies without forcing Docker on every `build` or `test`. For pure Java apps, Jib builds layered images, image TARs, local Docker images, or registry images through dedicated tasks. In both models, keep **local builds** separate from **pushes and deploys**, restrict privileges and build contexts, pin and track base images and output digests, and smoke-test the container image before releasing.