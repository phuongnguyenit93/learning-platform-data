# Integrating Frontend Tools via Tasks or Plugins with Declared Inputs and Outputs in Gradle

## 1. Why Not Just Run `npm` from Gradle?

A Java 17 project packages a frontend into its JAR/WAR. The frontend is built with Node.js, npm, pnpm, Yarn, Vite, or Webpack. Developers want `gradle jar` to automatically generate JavaScript/CSS bundles and copy them into resources—while skipping the rebuild if frontend sources have not changed.

A naive initial attempt might look like:

~~~kotlin
tasks.register("buildWeb") {
    doLast {
        // Anti-pattern: no input/output contract.
        project.exec {
            commandLine("npm", "run", "build")
        }
    }
}
~~~

This code is poor design for modern Gradle. It fails to declare inputs such as the source tree, `package-lock`, Vite config, Node version, and environment, and declares no output directory. Moreover, calling `project.exec` inside a task action conflicts with the Configuration Cache; use an `Exec` task or injected `ExecOperations` instead.

**Core principle:** Gradle does not need to understand JavaScript itself. It only needs to know *which inputs alter the result*, *which task owns the outputs*, *which tool is invoked*, and *which task consumes the outputs*. Once the contract is accurate, Gradle performs up-to-date checks and builds a safe task graph.

This lesson belongs to the **Gradle Ecosystem** group of the **Build Tool Gradle** module. We cover two paths: writing a custom typed task invoking Node, or using the Node Gradle plugin to integrate npm/pnpm/Yarn. We also practice packaging frontend assets into Java resources and verifying incremental build correctness.

### 1.1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish `Exec`, custom task + `ExecOperations`, `NodeTask`, and `NpmTask`.
2. Declare `@InputDirectory`, `@InputFiles`, `@InputFile`, `@Input`, `@OutputDirectory`, and `@OutputFile`.
3. Use the Gradle runtime API (`inputs.files`, `inputs.property`, `outputs.dir`) on `Exec`/`NpmTask` tasks.
4. Choose `PathSensitivity.RELATIVE` instead of absolute paths when frontend bundlers rely on relative imports.
5. Distinguish `UP-TO-DATE` from `FROM-CACHE` and know when to apply `@CacheableTask`.
6. Manage `package.json` and `package-lock.json`/`pnpm-lock.yaml`/`yarn.lock` in the dependency graph.
7. Distinguish `npm install`/`npm ci` and choose deterministic installation for CI.
8. Use `tasks.register`, `TaskProvider`, and `Provider.flatMap` to wire the frontend producer into `processResources`/`jar`.
9. Avoid copying generated files into `src/main/resources` or having two tasks write to the same `dist`.
10. Verify Node runtime, registry/proxy, lockfile integrity, CI matrix, and reproducibility.
11. Write a complete Kotlin DSL project using Java 17, Node ES modules, a typed Gradle task, and resource packaging.
12. Run standalone `javac`/`java`, standalone `node`, and Gradle tasks with expected stdout.
13. Diagnose why a task fails to rebuild after config/env changes or rebuilds too often.
14. Distinguish Configuration Cache, Build Cache, Gradle Daemon, and package manager caches.
15. Design a convention plugin for multiple frontend modules without breaking lazy configuration.

## 2. Producer → Consumer Model

~~~text
frontend/src/index.html
frontend/src/app.js
frontend/src/style.css
frontend/build.mjs
        |
        | Gradle declares source/script/mode as inputs
        v
:buildFrontend
        |
        | Node process transforms frontend
        v
build/generated/frontend/
  index.html
  app.js
  style.css
        |
        | TaskProvider.flatMap(output directory)
        v
:processResources
        |
        v
build/resources/main/public/
        |
        +--> :jar (packaged public/* resources)
        +--> :run (Java runtime classpath)
~~~

Gradle builds the dependency graph. Node runs the transform. The Java plugin copies outputs into resources. That is a crucial difference from a shell script that merely runs commands sequentially without declaring file ownership.

### 2.1. What Contract Does a Frontend Build Task Have?

A task transforms input set I into output set O:

~~~text
O = bundle(
    source files,
    bundler script/config,
    dependency lockfile,
    build mode,
    public environment,
    toolchain versions
)
~~~

Everything affecting the bytes of O must be tracked as a Gradle task input or constrained by a hermetic environment. Outputs must reside in a directory owned by the task, not arbitrary workspace state.

### 2.2. Commonly Forgotten Inputs

| Input | Example | Consequence if Undeclared |
| --- | --- | --- |
| Frontend source | `frontend/src/**/*` | Code changes, yet bundle does not rerun |
| Public resources | `frontend/public/**/*` | Logos/fonts stay stale |
| Build script | `frontend/build.mjs` | Transformer changes, yet task falsely reports `UP-TO-DATE` |
| Bundler config | `vite.config.ts`, `webpack.config.cjs` | Base URL/chunk config changes, yet output stays old |
| TypeScript config | `tsconfig*.json`, `extends` chain | Type/build emit changes without rebuilding |
| Package manifest | `package.json` | Script/dependency changes go unnoticed |
| Lockfile | `package-lock.json` / `pnpm-lock.yaml` / `yarn.lock` | Dependency graph drift |
| Environment | `NODE_ENV`, `PUBLIC_BASE_URL` | Wrong build mode/API base |
| Tool versions | Node/npm/pnpm/Yarn/Vite/esbuild | Output bytes can vary by runtime |
| Generated schemas | OpenAPI/GraphQL/protobuf | Client code falls out of sync with backend |
| Assets outside source tree | Fonts/icons/static files | Outputs become stale |

Do not mark every file in the repo as an input if only a few affect the output: overly broad inputs cause excessive rebuilds. Missing inputs are even more dangerous, causing **false `UP-TO-DATE`** results.

### 2.3. Outputs Must Have Independent Ownership

Typically:

~~~text
build/generated/frontend/
├── index.html
├── app.js
└── style.css
~~~

Do not allow another task to write into the same location. Never declare `frontend/src` as both input and output; if a bundler writes back into the source directory, the source snapshot changes after every build, creating invalidation loops and a dirty Git tree.

## 3. Gradle Task Input/Output APIs

### 3.1. Typed Task Annotations

~~~kotlin
@get:InputDirectory
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val sources: DirectoryProperty

@get:InputFile
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val builderScript: RegularFileProperty

@get:Input
abstract val mode: Property<String>

@get:OutputDirectory
abstract val destination: DirectoryProperty
~~~

This is a **snippet inside a custom task**, requiring Gradle imports and a task class. In Kotlin DSL, annotations go on property getters via `@get:...`. Gradle fingerprints declared inputs and outputs. If you omit an input that affects the output, Gradle cannot detect changes automatically.

### 3.2. `@InputFiles` and `@SkipWhenEmpty`

For a task accepting multiple file collections:

~~~kotlin
@get:InputFiles
@get:SkipWhenEmpty
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val sourceFiles: ConfigurableFileCollection
~~~

`@SkipWhenEmpty` makes the task return `NO-SOURCE` when no files match. Use it when skipping on empty sources makes sense; if sources are mandatory for the bundler, a required `@InputDirectory` that fails early may be more appropriate.

### 3.3. `@OutputFile` vs `@OutputDirectory`

- `@OutputFile`: task produces a single file at a known path, e.g. `manifest.json`.
- `@OutputDirectory`: task owns an entire directory tree, suitable for JS chunks/static bundles.
- `@OutputFiles`/`@OutputDirectories`: multiple outputs, used only when the task genuinely has that contract.
- `@LocalState`: local state not cached as portable artifacts.
- `@Internal`: internal-only property, **must not** affect outputs—marking an output-affecting property `@Internal` breaks the task model.

### 3.4. `PathSensitivity`

| Level | Path Data Fingerprinted | Advice |
| --- | --- | --- |
| `ABSOLUTE` | Full absolute path | Only when the tool genuinely embeds absolute paths in outputs |
| `RELATIVE` | Relative path under input root | Best fit for relative imports in JS/TS |
| `NAME_ONLY` | Filename only | Risk of collisions across directories |
| `NONE` | Ignores file path | Only when output is completely independent of names/locations |

Use `RELATIVE` for standard frontend sources. Moving `src/components/Button.ts` to `src/pages/Button.ts` can change the bundler's module graph even when file bytes stay identical. `NONE` can produce false unchanged conclusions.

### 3.5. Input Normalization and Output Portability

`@IgnoreEmptyDirectories` and `@NormalizeLineEndings` can reduce cross-platform invalidation when semantically valid. Never normalize line endings on raw binary assets or files where CRLF/LF alters output bytes. A task copying bytes verbatim **must not** claim equivalence if line endings change.

## 4. Up-to-Date Checks and Build Cache

### 4.1. `UP-TO-DATE`

When a task has sufficient inputs/outputs, Gradle records snapshots. On the next run with unchanged sources/configs/outputs, the task can report:

~~~text
> Task :buildFrontend UP-TO-DATE
~~~

The Node/npm process **is not invoked again**. Changing an input, deleting an output, or altering the task implementation causes Gradle to re-execute.

### 4.2. `FROM-CACHE`

When a task is cacheable and Gradle finds a matching cached output:

~~~text
> Task :buildFrontend FROM-CACHE
~~~

Gradle restores the artifact instead of running the external tool. This requires a **genuinely cacheable task**, not merely `outputs.dir` or `org.gradle.caching=true`.

### 4.3. Frontend Cacheability Must Be Proven

A Node task can depend on undeclared factors:

- Node executable bytes/version not tracked by `executable="node"`.
- npm package manager version/lockfile and resolved tarball integrity.
- OS/CPU architecture for packages with native binaries (`esbuild`/`sharp`/`swc`).
- Environment variables, locale, timezone, random IDs.
- Remote fonts/icons/API schemas and network responses.
- Timestamps/Git SHAs in generated banners.
- Plugin/bundler implementation classpath.
- Absolute workspace paths in source maps.
- Non-deterministic file ordering.

That is why the lab uses `@DisableCachingByDefault`: allowing **up-to-date checks** while avoiding saving/restoring outputs via a remote Build Cache when the toolchain is not yet hermetic.

### 4.4. When to Use `@CacheableTask`?

Only after:

1. Pinning Node/runtime/package manager/bundler versions.
2. Declaring all source/lock/config/env/tool inputs.
3. Building from two clean workspaces and comparing output SHA-256 hashes.
4. Testing relocation across different absolute paths.
5. Testing OS/architectures when native packages are present.
6. Eliminating hidden network requests during builds.
7. Ensuring deterministic outputs with no volatile timestamps or randomness.
8. Using Gradle TestKit or CI to empirically verify cache hits and output correctness.

Only then attach `@CacheableTask` to a typed task or enable caching through documented APIs. Never slap `outputs.cacheIf { true }` blindly to "make it faster".

### 4.5. Configuration Cache Differs from Build Cache

| Technology | What Does It Reuse? |
| --- | --- |
| Configuration Cache | Configuration/task graph results across invocations |
| Build Cache | Task outputs keyed by cache keys |
| Up-to-date checks | Skips execution when local input/output snapshots are unchanged |
| Gradle Daemon | JVM/JIT/classes/in-memory state |
| npm/pnpm/Yarn cache | Downloaded packages/tarballs/store |

A task can be `UP-TO-DATE` even with Build Cache disabled. A Configuration Cache hit does not guarantee the Node bundler is skipped.

## 5. Choosing Your Tools

### 5.1. Gradle `Exec` Task

`Exec` is a core Gradle task type suitable for short Node commands:

~~~kotlin
import org.gradle.api.tasks.Exec
import org.gradle.api.tasks.PathSensitivity

val generatedDir =
    layout.buildDirectory.dir("generated/frontend")

tasks.register<Exec>("buildFrontendExec") {
    executable = "node"
    args(
        file("frontend/build.mjs").absolutePath,
        file("frontend/src").absolutePath,
        generatedDir.get().asFile.absolutePath,
        "production"
    )

    inputs.dir("frontend/src")
        .withPathSensitivity(PathSensitivity.RELATIVE)
    inputs.file("frontend/build.mjs")
        .withPathSensitivity(PathSensitivity.RELATIVE)
    inputs.property("mode", "production")
    inputs.property("nodeExecutable", "node")
    outputs.dir(generatedDir)
}
~~~

This is a **fragment** for frontend files like Section 7's lab, not a second full project. `Exec` already provides the process action; do not wrap it in `doLast { project.exec(...) }`. The task is registered lazily. Calling `generatedDir.get()` happens during task configuration rather than top-level evaluation, though typed managed properties are even cleaner.

### 5.2. Custom Typed Task + `ExecOperations`

Use a typed task when you want:

- Input/output declarations via annotations.
- Reuse across modules via a convention plugin.
- Easy unit/TestKit testing of task logic.
- No `Project` access inside `@TaskAction`.
- Typed `DirectoryProperty`, `RegularFileProperty`, `Property<String>`.
- Explicit cacheability policies.

Gradle `ExecOperations` is an injected service via `javax.inject.Inject`. Running external processes from a task action through this service is Configuration Cache friendly compared to `project.exec`.

### 5.3. Community Node Gradle Plugin

Plugin `com.github.node-gradle.node` provides Node/npm/pnpm/Yarn provisioning and task types such as `NodeTask` and `NpmTask`. According to the Gradle Plugin Portal when checked, **7.1.0** is the latest displayed release. Pin/review the version and consult docs for the exact version applied.

The plugin helps provision the Node runtime, yet **cannot automatically infer all inputs/outputs of a Vite bundle**; build authors must still declare them accurately.

## 6. Runnable Lab: Java 17 + Node Frontend + Gradle

### 6.1. Lab Objectives

The lab uses no external npm dependencies—only built-in Node modules. It runs when the machine has:

- JDK 17 (or a newer JDK supported by Gradle, with a Java 17 toolchain).
- A Gradle distribution supporting Java 17; use the Wrapper when present.
- Node.js supporting ES modules/`node:fs/promises` (e.g., Node 22).
- Files arranged according to the directory tree.

We will prove:

- `buildFrontend` runs only when inputs/outputs change.
- `processResources` consumes frontend outputs without hardcoding generated file paths.
- `jar` contains `public/index.html`, `public/app.js`, and `public/style.css`.
- `run` launches the Java application reading packaged resources.
- Standalone `javac`/`java` runs a Java 17 class.
- Standalone `node frontend/build.mjs ...` produces the assets.

### 6.2. Directory Tree

~~~text
frontend-gradle-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── frontend/
│   ├── build.mjs
│   └── src/
│       ├── index.html
│       ├── app.js
│       └── style.css
└── src/main/java/demo/frontend/
    ├── AssetInspector.java
    └── StandaloneCheck.java
~~~

The `build/` directory is generated by Gradle and should not be committed. A fresh lab has no `gradlew`; use an installed `gradle` or generate the Wrapper per team workflow.

### 6.3. `settings.gradle.kts`

~~~kotlin
rootProject.name = "frontend-gradle-lab"
~~~

### 6.4. `build.gradle.kts` — Complete File

~~~kotlin
import javax.inject.Inject
import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.language.jvm.tasks.ProcessResources
import org.gradle.process.ExecOperations
import org.gradle.work.DisableCachingByDefault

plugins {
    application
}

group = "demo.frontend"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
    options.encoding = "UTF-8"
}

application {
    mainClass.set("demo.frontend.AssetInspector")
}

@DisableCachingByDefault(
    because = "Node runtime and process environment are not fully pinned"
)
abstract class BundleFrontend @Inject constructor(
    private val execOperations: ExecOperations
) : DefaultTask() {

    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sources: DirectoryProperty

    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val builderScript: RegularFileProperty

    @get:Input
    abstract val mode: Property<String>

    @get:Input
    abstract val nodeExecutable: Property<String>

    @get:OutputDirectory
    abstract val destination: DirectoryProperty

    @TaskAction
    fun bundle() {
        execOperations.exec {
            commandLine(
                nodeExecutable.get(),
                builderScript.get().asFile.absolutePath,
                sources.get().asFile.absolutePath,
                destination.get().asFile.absolutePath,
                mode.get()
            )
        }.assertNormalExitValue()
    }
}

val buildFrontend = tasks.register<BundleFrontend>("buildFrontend") {
    group = "frontend"
    description = "Bundles tracked frontend sources"

    sources.set(
        layout.projectDirectory.dir("frontend/src")
    )
    builderScript.set(
        layout.projectDirectory.file("frontend/build.mjs")
    )
    mode.convention(
        providers.gradleProperty("frontendMode")
            .orElse("production")
    )
    nodeExecutable.convention(
        providers.gradleProperty("nodeBinary")
            .orElse("node")
    )
    destination.set(
        layout.buildDirectory.dir("generated/frontend")
    )
}

tasks.named<ProcessResources>("processResources") {
    from(buildFrontend.flatMap { it.destination }) {
        into("public")
    }
}
~~~

#### Explanation of Each Component

1. The core `application` plugin creates `run` and Java source sets; no external Gradle plugin is required.
2. `java.toolchain` selects JDK 17 for compile/runtime tasks; `options.release` constrains the bytecode/API target.
3. `BundleFrontend` is a typed task; `ExecOperations` is constructor-injected.
4. `@InputDirectory sources` tracks the source tree.
5. `@InputFile builderScript` tracks the Node transformation logic.
6. `@Input mode` tracks `-PfrontendMode`.
7. `@Input nodeExecutable` tracks the literal executable option; it **does not** track the actual binary bytes of `node` on `PATH`.
8. `@OutputDirectory destination` tracks the generated tree owned by the task.
9. `@PathSensitive(RELATIVE)` avoids sensitivity to absolute workspace paths.
10. `@DisableCachingByDefault` states why Build Cache is disabled; it **does not disable local up-to-date checks**.
11. `TaskProvider<BundleFrontend>` is retained in `buildFrontend`.
12. `processResources.from(buildFrontend.flatMap...)` creates a source provider carrying producer task identity.
13. Gradle infers the dependency before copying assets; no redundant `dependsOn(buildFrontend)` is needed.
14. Neither `project.exec` nor `project.file` is used inside the task action.
15. A nonzero exit from the external Node command fails the task so the build never passes falsely.
16. Paths come from managed `DirectoryProperty`/`RegularFileProperty` instead of raw static `build/...` strings.
17. The task action embeds no credentials or network calls.

### 6.5. `frontend/build.mjs`

~~~javascript
import {
    mkdir,
    readFile,
    rm,
    writeFile
} from "node:fs/promises";
import { join, resolve } from "node:path";

const [sourceArgument, targetArgument, mode] =
    process.argv.slice(2);

if (!sourceArgument || !targetArgument || !mode) {
    throw new Error("Expected sourceDir targetDir mode");
}

if (!["production", "development"].includes(mode)) {
    throw new Error("Unsupported mode: " + mode);
}

const sourceDirectory = resolve(sourceArgument);
const targetDirectory = resolve(targetArgument);
const files = ["index.html", "app.js", "style.css"];

// This lab's build output is controlled by its Gradle task.
await rm(targetDirectory, {
    recursive: true,
    force: true
});
await mkdir(targetDirectory, { recursive: true });

for (const filename of files) {
    let content = await readFile(
        join(sourceDirectory, filename),
        "utf8"
    );

    if (filename === "app.js") {
        content = "// mode=" + mode + "\n" + content;
    }

    await writeFile(
        join(targetDirectory, filename),
        content,
        "utf8"
    );
}

console.log("FRONTEND_BUNDLE=OK");
~~~

The script uses built-in Node APIs, so no `npm install` is needed for the lab. Outputs are deterministic from input files and mode. The script deletes `targetDirectory` to avoid stale assets; in production, validate the output path and never pass arbitrary paths pointing outside the workspace or to critical directories.

### 6.6. `frontend/src/index.html`

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Gradle frontend</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <h1 id="headline">Gradle + Node</h1>
  <script type="module" src="app.js"></script>
</body>
</html>
~~~

### 6.7. `frontend/src/app.js`

~~~javascript
const title = document.getElementById("headline");

if (title) {
    title.dataset.ready = "yes";
}
~~~

### 6.8. `frontend/src/style.css`

~~~css
h1 {
    color: #2563eb;
    font-family: sans-serif;
}
~~~

### 6.9. `src/main/java/demo/frontend/AssetInspector.java`

~~~java
package demo.frontend;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public final class AssetInspector {
    private AssetInspector() {
    }

    public static void main(String[] args)
            throws IOException {

        try (
            InputStream htmlStream =
                AssetInspector.class.getResourceAsStream(
                    "/public/index.html"
                );
            InputStream jsStream =
                AssetInspector.class.getResourceAsStream(
                    "/public/app.js"
                )
        ) {
            if (htmlStream == null || jsStream == null) {
                throw new IllegalStateException(
                    "Frontend resources missing"
                );
            }

            String html = new String(
                htmlStream.readAllBytes(),
                StandardCharsets.UTF_8
            );
            String script = new String(
                jsStream.readAllBytes(),
                StandardCharsets.UTF_8
            );

            boolean htmlFound = html.contains(
                "Gradle + Node"
            );
            boolean production = script.startsWith(
                "// mode=production\n"
            );

            System.out.println(
                "HTML_FOUND=" + htmlFound
            );
            System.out.println(
                "BUNDLE_MODE=" +
                    (production ? "production" : "other")
            );
        }
    }
}
~~~

Java does not execute JavaScript; it opens the resources from the classpath and verifies their contents. No HTTP server is required for this test.

### 6.10. `src/main/java/demo/frontend/StandaloneCheck.java`

~~~java
package demo.frontend;

public final class StandaloneCheck {
    private StandaloneCheck() {
    }

    public static void main(String[] args) {
        System.out.println("JAVA17_STANDALONE=OK");
    }
}
~~~

### 6.11. Running the Frontend Task

From project root:

~~~bash
java -version
node --version
gradle --version
gradle clean buildFrontend --console=plain
~~~

When the task executes, the Node script prints the marker:

~~~text
FRONTEND_BUNDLE=OK
~~~

Outputs:

~~~text
build/generated/frontend/
├── index.html
├── app.js
└── style.css
~~~

Run again:

~~~bash
gradle buildFrontend --console=plain
~~~

With unchanged sources/script/mode/outputs, Gradle normally reports `UP-TO-DATE` and omits the marker. If the Node runtime on `PATH` changes while the literal `nodeBinary` stays identical, Gradle does not detect the tool change automatically—an intentional limitation of the lab that production setups solve by pinning the tool.

### 6.12. Running the Java App via Gradle

~~~bash
gradle clean run --quiet
~~~

With the default `production` mode, deterministic stdout from the two programs is:

~~~text
FRONTEND_BUNDLE=OK
HTML_FOUND=true
BUNDLE_MODE=production
~~~

The first line comes from Node; the next two lines come from Java `main`. If the Gradle/plugin environment emits extra logging despite `--quiet`, extra lines may appear; these three markers remain the expected output to check.

Why does `run` run the frontend? The `application` plugin creates `run` using the runtime classpath, which includes `processResources`; `processResources`'s `CopySpec` consumes files from `buildFrontend`'s `Provider`, scheduling the producer automatically when needed.

### 6.13. Packaging the JAR

~~~bash
gradle clean jar --console=plain
jar tf build/libs/frontend-gradle-lab-1.0.0.jar
~~~

Archive entries you should see:

~~~text
public/index.html
public/app.js
public/style.css
demo/frontend/AssetInspector.class
demo/frontend/StandaloneCheck.class
~~~

`jar` from the core Java/Application plugins does not automatically produce a fat JAR or a `Main-Class` manifest entry. Running `java -jar` requires appropriate packaging/manifest/runtime classpath configuration; using `gradle run` is simplest in the lab.

### 6.14. Mode Is a Real Input

~~~bash
gradle buildFrontend -PfrontendMode=development \
    --console=plain
~~~

PowerShell:

~~~powershell
gradle buildFrontend -PfrontendMode=development --console=plain
~~~

Mode changed → input fingerprint changed → frontend action reruns when needed. Output `app.js` starts with:

~~~javascript
// mode=development
~~~

Run the Java app with the same property:

~~~bash
gradle run -PfrontendMode=development --quiet
~~~

Java prints `BUNDLE_MODE=other` because the program checks for the literal `production` prefix. That intentionally confirms `mode` changed the packaged artifact bytes.

### 6.15. Source/Script Changes

Edit `frontend/src/app.js` or `frontend/build.mjs` and run:

~~~bash
gradle buildFrontend --info --console=plain
~~~

Gradle detects the declared input change. If the script reads another config file outside those two inputs, declare that file too, or the task model retains a blind spot.

### 6.16. Dry Run

~~~bash
gradle run --dry-run --console=plain
~~~

Inspects the task graph without executing Node/Java actions. Seeing `:buildFrontend` before `:processResources` confirms the graph relationship; it **does not** prove assets were actually generated.

### 6.17. Running Node Standalone

Linux/macOS or PowerShell:

~~~bash
node frontend/build.mjs frontend/src manual-dist production
~~~

Exact stdout:

~~~text
FRONTEND_BUNDLE=OK
~~~

Writes to `manual-dist` with no Gradle task history. Useful for debugging the script; use Gradle commands to verify task orchestration.

### 6.18. Standalone `javac`/`java` on Java 17

Linux/macOS:

~~~bash
mkdir -p manual-java
javac --release 17 -d manual-java \
    src/main/java/demo/frontend/StandaloneCheck.java
java -cp manual-java demo.frontend.StandaloneCheck
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force manual-java | Out-Null
javac --release 17 -d manual-java src\main\java\demo\frontend\StandaloneCheck.java
java -cp manual-java demo.frontend.StandaloneCheck
~~~

Exact stdout:

~~~text
JAVA17_STANDALONE=OK
~~~

Running standalone requires neither Node nor Gradle, so it does not verify resource packaging; the two checks serve different goals.

## 7. Node Gradle Plugin: Version 7.1.0

Per the Gradle Plugin Portal at the time of writing, `com.github.node-gradle.node` version **7.1.0** is the latest displayed release. The plugin supports Node/npm/pnpm/Yarn tasks and can provision the Node runtime.

### 7.1. Adding the Plugin

An **alternative** configuration for integrating Node via the plugin:

~~~kotlin
import com.github.gradle.node.task.NodeTask
import org.gradle.api.tasks.PathSensitivity

plugins {
    id("com.github.node-gradle.node") version "7.1.0"
}

node {
    version.set("22.14.0")
    download.set(true)
    nodeProjectDir.set(file("frontend"))
}
~~~

Access to the Plugin Portal or an approved mirror is required to fetch the plugin. `download=true` tells the plugin to provision a Node distribution if absent. With `download=false`, Node on `PATH`/environment must be managed by the team/CI. Never let both the plugin task and a custom core task write to the same output directory.

### 7.2. `NodeTask` Runnable with the Lab Script

~~~kotlin
val pluginOutput = layout.buildDirectory.dir(
    "generated/frontend-plugin"
)

val frontendViaPlugin =
    tasks.register<NodeTask>("frontendViaPlugin") {
        script.set(file("frontend/build.mjs"))

        args.set(
            pluginOutput.map { directory ->
                listOf(
                    file("frontend/src").absolutePath,
                    directory.asFile.absolutePath,
                    "production"
                )
            }
        )

        inputs.dir("frontend/src")
            .withPathSensitivity(PathSensitivity.RELATIVE)
        inputs.file("frontend/build.mjs")
            .withPathSensitivity(PathSensitivity.RELATIVE)
        inputs.property("mode", "production")
        inputs.property("nodeVersion", "22.14.0")

        outputs.dir(pluginOutput)
    }
~~~

This is a **snippet for a build with the Node plugin 7.1.0 applied** using the lab files; it does not replace the full Java Application setup. The Gradle plugin supplies `NodeTask` and Node provisioning; you still declare inputs/outputs for actual sources and configs.

### 7.3. Consuming the Plugin Output in Java Resources

If **choosing `NodeTask` instead of the lab's typed task**, configure the consumer accordingly:

~~~kotlin
tasks.named<ProcessResources>("processResources") {
    from(pluginOutput) {
        into("public")
    }
    dependsOn(frontendViaPlugin)
}
~~~

This snippet declares `dependsOn` explicitly because a bare directory `Provider` may not carry producer provenance automatically; wiring a task output property with `Provider` identity or `from(frontendViaPlugin)` after confirming task outputs is cleaner. Never wire both producers into `public/` at the same time; pick **one** path.

### 7.4. Configuring Repositories When Node Downloads Are Blocked

The Node Gradle plugin can add an Ivy repository to download Node distributions. Under `RepositoriesMode.FAIL_ON_PROJECT_REPOS`, `download=true` can fail because project repositories are forbidden. The plugin FAQ documents declaring the Ivy repository in `settings.gradle.kts` and setting an appropriate `distBaseUrl`, or preinstalling Node in CI with downloads disabled. Never disable strict repository policy just to work around provisioning errors.

## 8. `NpmTask` and `npmInstall`

### 8.1. What Is `npm ci`?

When a project has `package.json` and a matching committed `package-lock.json`:

~~~bash
npm ci
npm run build
~~~

`npm ci` installs dependencies from the lockfile in a clean environment without intentionally modifying the lockfile. If the lockfile drifts from the manifest, it fails fast. `npm install` can update dependency resolution and the lockfile, so never swap `npm ci` out carelessly in release CI.

### 8.2. Dependency Installation via the Node Plugin

In a `build.gradle.kts` with the Node plugin applied:

~~~kotlin
import com.github.gradle.node.npm.task.NpmTask

node {
    nodeProjectDir.set(file("frontend"))
    npmInstallCommand.set("ci")
}
~~~

`npmInstall` is a task provided by the plugin; `npmInstallCommand` selects `ci`. A valid lockfile is required. Do not set this property in a vanilla JS project lacking `package.json`/`package-lock.json`.

### 8.3. Illustrative Vite `package.json`

~~~json
{
  "name": "web-client",
  "private": true,
  "version": "1.0.0",
  "type": "module",
  "scripts": {
    "build": "vite build --outDir ../build/generated/vite"
  },
  "devDependencies": {
    "vite": "6.3.6"
  }
}
~~~

This is an **illustrative manifest**, insufficient on its own to run `npm ci`. Generate `package-lock.json` with a matching `npm` and commit it; verify package versions, security policy, and availability before production use.

### 8.4. Declaring Inputs/Outputs on `NpmTask`

~~~kotlin
import com.github.gradle.node.npm.task.NpmTask
import org.gradle.api.tasks.PathSensitivity

val viteOutput = layout.buildDirectory.dir(
    "generated/vite"
)

val buildVite = tasks.register<NpmTask>("buildVite") {
    dependsOn(tasks.named("npmInstall"))
    npmCommand.set(listOf("run", "build"))

    inputs.files(
        "frontend/package.json",
        "frontend/package-lock.json"
    ).withPathSensitivity(PathSensitivity.RELATIVE)

    inputs.files(
        fileTree("frontend/src") {
            include("**/*")
        }
    ).withPathSensitivity(PathSensitivity.RELATIVE)

    inputs.files(
        fileTree("frontend") {
            include("vite.config.*")
            include("tsconfig*.json")
            include("postcss.config.*")
        }
    ).withPathSensitivity(PathSensitivity.RELATIVE)

    inputs.property("nodeVersion", "22.14.0")
    inputs.property("mode", "production")
    outputs.dir(viteOutput)
}
~~~

This fragment assumes Vite `--outDir ../build/generated/vite` and the default root build directory. In production, pass the output path via a `Provider`/env/CLI argument so `viteOutput` and the Vite script never fall out of sync if `layout.buildDirectory` changes. If `frontend/public`, `tsconfig.base.json`, or shared workspace modules affect outputs, **add them to inputs too**.

### 8.5. `dependsOn` Install Does Not Replace Declared Inputs

`dependsOn(tasks.named("npmInstall"))` ensures the install task runs before the bundler. It **does not automatically declare** all source/config/lockfile/env inputs for `buildVite`. If locked dependencies change, the manifest+lockfile fingerprint must invalidate the bundle even when JS sources are untouched.

### 8.6. `NodeTask`/`NpmTask` Are Not Automatically Cacheable

The plugin handles process execution/version management; tasks still require an accurate input and output model. Never point `outputs.dir` at a folder the command does not actually write. Never enable caching if the build depends on hidden environment state or platform-specific `node_modules` native binaries.

## 9. Other Package Managers

### 9.1. pnpm

~~~bash
pnpm install --frozen-lockfile
pnpm run build
~~~

Track `pnpm-lock.yaml`, `pnpm-workspace.yaml`, `package.json`, and workspace packages. pnpm stores/symlinks behave differently from npm; do not simply swap the command while keeping npm lockfile/task assumptions.

### 9.2. Yarn

Modern Yarn:

~~~bash
yarn install --immutable
yarn build
~~~

Yarn Classic v1 uses different flags such as `--frozen-lockfile`. With Yarn Berry/Plug'n'Play, there may be no `node_modules`; track `.yarnrc.yml`, `.pnp.cjs`, and `.yarn/` when they affect the build and adhere to security policy.

### 9.3. Do Not Keep Multiple Arbitrary Lockfiles

When `package-lock.json`, `pnpm-lock.yaml`, and `yarn.lock` coexist in a repo without policy, local and CI machines can install different dependency graphs. Pick one package manager and version, commit its matching lockfile, and track it in input fingerprints.

### 9.4. Workspaces

If the frontend depends on a `shared-ui` package in an npm/pnpm workspace, declare `shared-ui` sources/manifests and the **root lockfile**. Tracking only `frontend/src` leaves missing inputs, causing stale bundles when `shared-ui` changes.

## 10. Packaging into Java Resources

### 10.1. Java Application Plugin

In the lab:

~~~kotlin
tasks.named<ProcessResources>("processResources") {
    from(buildFrontend.flatMap { it.destination }) {
        into("public")
    }
}
~~~

Gradle wires producer outputs into consumer inputs. `jar` then picks up compiled classes and resources from the Java source set. Never copy build outputs into tracked `src/main/resources`.

### 10.2. Spring Boot

For Spring Boot serving static resources, `into("public")` can be swapped for:

~~~kotlin
tasks.named<ProcessResources>("processResources") {
    from(buildFrontend.flatMap { it.destination }) {
        into("static")
    }
}
~~~

This is an **alternative**, not an add-on if a `public` `CopySpec` already exists. Inspect `bootJar` archive entries and framework static path conventions. Never assume WARs, executable JARs, and static-site distributions share the exact same layout.

### 10.3. Direct `Jar.from`

~~~kotlin
tasks.named<Jar>("jar") {
    from(buildFrontend.flatMap { it.destination }) {
        into("META-INF/web")
    }
}
~~~

This is an option when placing assets under `META-INF/web` rather than the Java resources root. Do not copy the same files to the same path via both `processResources` and `jar`, which creates duplicate entries.

### 10.4. WAR and Distributions

The WAR plugin typically uses a webapp root layout distinct from Java classpath resources. Application distributions offer `distributions.main.contents.from(...)`. Match the deployment contract rather than hardcoding that all frontends belong in `build/resources/main/public`.

### 10.5. Verify Outputs, Not Just Task Status

~~~bash
gradle clean jar
jar tf build/libs/frontend-gradle-lab-1.0.0.jar
~~~

Confirm the archive actually contains the assets in the expected mode and omits `node_modules`. `UP-TO-DATE` is only an optimization, not a substitute for artifact validation.

## 11. CI: Unified Orchestration

### 11.1. Pipeline

~~~text
checkout -> JDK 17 & Node 22 setup
         -> Gradle Wrapper
         -> :buildFrontend (or :npmInstall -> :buildVite)
         -> :processResources -> :jar
         -> tests/verification
         -> artifact archive/publish
~~~

Let the Gradle task graph manage ordering rather than having one CI step run `npm build` and Gradle run another task targeting the same directory.

### 11.2. Illustrative GitHub Actions

~~~yaml
name: Gradle frontend and Java

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7

      - uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'

      - uses: actions/setup-node@v4
        with:
          node-version: '22.14.0'

      - uses: gradle/actions/setup-gradle@v6

      - name: Build
        run: ./gradlew clean build --stacktrace --console=plain

      - name: Keep diagnostics
        if: always()
        uses: actions/upload-artifact@v7
        with:
          name: frontend-gradle-diagnostics
          retention-days: 7
          if-no-files-found: warn
          path: |
            build/generated/frontend/
            build/reports/
            build/libs/
~~~

This snippet **assumes the repo already committed the Gradle Wrapper**, unlike the starter lab without a Wrapper. Pin action commit SHAs if required by security policy, verify action major versions/trust, and isolate secrets from untrusted fork PRs. `always()` cannot rescue uploads if the runner crashes outright.

### 11.3. When the Plugin Downloads Node

With `node.download=true`, the Gradle plugin manages the Node version; `actions/setup-node` is not strictly needed. However, if CI runs `npm` commands **outside Gradle**, avoid having two different Node versions. When CI and laptops differ, compare versions, environment variables, executable paths, and lockfiles.

### 11.4. Build Artifacts

Retain when needed:

- Versioned Java JAR/WAR.
- Asset manifests/stats/source maps if allowed by policy.
- Gradle build logs and Node/npm errors.
- Test/coverage reports.
- SHA-256 checksums and toolchain metadata.
- Lockfile / package-manager version evidence.

Never upload `~/.gradle`, `node_modules`, or private npm tokens as routine diagnostic artifacts.

## 12. Reproducibility and Security

### 12.1. Package Scripts Can Execute Code

`npm ci` can execute install lifecycle scripts. A malicious dependency can read the workspace or environment. Use trusted registries, lockfile/integrity checks, dependency scanning, least-privilege CI tokens, and isolated untrusted PR builds.

### 12.2. Never Embed Secrets into the Frontend

Static JS/CSS/HTML is downloaded by end users. A `PUBLIC_API_BASE_URL` variable can be valid public config; `NPM_TOKEN`, database passwords, and OAuth client secrets must never enter the bundle. Console masking in CI does not make a raw ZIP/JAR containing secrets safe.

### 12.3. Node/Toolchain Versions Must Be Tracked Inputs or Pinned Environments

Literal `nodeBinary = "node"` does not fingerprint executable bytes. For safe remote caching, use Gradle Node plugin/toolchain provisioning or an explicit file/provider, pin versions, and verify cross-platform behavior. If a build tool dynamically pulls the latest version remotely, the task is not hermetic.

### 12.4. Build Outputs Must Be Deterministic

Avoid embedding current timestamps, uncontrolled random hashes, absolute checkout paths, or environment noise into bundles if stable outputs are desired. Content-based asset hashes work well; timestamped filenames break cache relocation.

### 12.5. Source Maps

Source maps can expose original source code and path metadata. Never upload or publish them publicly without security/compliance review. Keep retention policies and access controls on debug artifacts.

### 12.6. Native Packages and OS Matrix

`esbuild`/`swc`/`sharp` can pull CPU/OS-specific binaries. Sharing task caches between macOS ARM64 and Linux `x86_64` can break unless platform-sensitive inputs are modeled; test and scope caches appropriately.

## 13. Multi-Project Frontends

Suppose a repository has:

~~~text
root/
├── backend/
├── admin-ui/
└── customer-ui/
~~~

Each frontend module should have its own output directory:

~~~text
admin-ui/build/generated/frontend/
customer-ui/build/generated/frontend/
~~~

Never have both tasks write to root `build/generated/frontend`. If `backend` needs both, use artifact variants, project dependencies, or provider wiring with clear ownership; `processResources` can copy them under distinct prefixes.

### 13.1. Convention Plugin

With multiple modules, package the custom task type and Node plugin setup in a `build-logic` convention plugin. Each subproject configures only `sourceDir`/`outputDir`/`mode`/tool version. Avoid eager root `subprojects { tasks.create(...) }` and order-dependent cross-project mutation.

### 13.2. Included Builds / Composite Builds

If the frontend lives in an included build, do not assume you can grab raw output paths as strings; design artifact publication/consumption or task dependency bridges properly. Consumers need producer identity, not just a directory name.

### 13.3. Monorepo Package Workspaces

When `shared-ui` changes → `admin-ui`/`customer-ui` bundles can change. Declare workspace manifests, root lockfile, and shared source inputs; tracking only each module's local `src` causes Gradle to skip erroneously.

## 14. Groovy DSL Equivalents

### 14.1. `Exec` Variant

~~~groovy
tasks.register('buildFrontendExec', Exec) {
    def outputDir = layout.buildDirectory
        .dir('generated/frontend')

    commandLine(
        'node',
        file('frontend/build.mjs').absolutePath,
        file('frontend/src').absolutePath,
        outputDir.get().asFile.absolutePath,
        'production'
    )

    inputs.dir('frontend/src')
        .withPathSensitivity(PathSensitivity.RELATIVE)

    inputs.file('frontend/build.mjs')
        .withPathSensitivity(PathSensitivity.RELATIVE)

    inputs.property('mode', 'production')
    outputs.dir(outputDir)
}
~~~

This is an **alternative fragment** without the lab's full Java/Application configuration.

### 14.2. Node Plugin Groovy DSL

~~~groovy
plugins {
    id 'com.github.node-gradle.node' version '7.1.0'
}

node {
    version = '22.14.0'
    download = true
    nodeProjectDir = file('frontend')
}
~~~

Same Gradle task modeling, different syntax. Consult version-specific plugin docs since API syntax and features can change across major releases.

## 15. Diagnosing Incremental Behavior

### 15.1. Task Always Reruns

Possible causes:

- Output directory wiped by `clean` or CI cleanup.
- Task writes outside its declared output directory.
- Source input includes self-modifying generated files.
- Inputs include timestamps or volatile env values.
- `npm install` mutates `node_modules`/lockfile on every run.
- Bundler emits random filenames/contents.
- Task implementation or source inputs changed.

Use:

~~~bash
gradle buildFrontend --info --console=plain
~~~

to inspect the out-of-date reason; do not blindly increase Gradle daemon heap to fix it.

### 15.2. Task Skips Even Though Config Changed

Likely missing `inputs.file("vite.config.ts")`, lockfile, public env property, or shared workspace sources. Open the build script and enumerate **every file the tool actually reads**. `--rerun-tasks` is only a temporary diagnostic, not a model fix.

### 15.3. Build Cache Restores Wrong Output

Toolchain/OS/env may be unfingerprinted or outputs non-deterministic. Temporarily disable caching on the task, collect artifact hashes, compare Gradle task key inputs, and add missing input declarations.

### 15.4. CI `"Cannot find module"`

Check whether the npm/pnpm install task ran, package manager working directory, `package.json`/lockfile, registry credentials, and workspace layout. Do not just add `dependsOn("npmInstall")` if the Node task runs in a folder missing those modules.

### 15.5. Missing Resource in Java

Check:

~~~bash
gradle processResources --info
gradle jar
jar tf build/libs/frontend-gradle-lab-1.0.0.jar
~~~

If `public/index.html` is absent, inspect the producer output directory, `CopySpec` `into`, plugin resource config, and task graph. Do not tweak Java `getResourceAsStream` before checking whether the archive or classpath is missing the file.

### 15.6. Plugin Fails to Resolve

`com.github.node-gradle.node` is resolved from the Gradle Plugin Portal or mirror, not the npm registry. Check `pluginManagement.repositories` in Gradle settings, Gradle Wrapper version, offline/proxy/TLS settings, and corporate plugin allowlists.

### 15.7. `node.download` Blocked by Repository Mode

The plugin needs a Node distribution repository. Under `FAIL_ON_PROJECT_REPOS`, declare the Node Ivy repo in `settings` per the FAQ or use a preinstalled runtime. Never weaken repository security policies arbitrarily.

### 15.8. `npm ci` Fails

If `package-lock` v3 does not match `package.json`, `npm ci` errors out; regenerate the lockfile with the matching `npm` major version, commit everything cleanly, and let CI run clean installs. Never delete the lockfile just to stop CI from failing.

## 16. Common Integration Pitfalls

### Error 1. Running `npm` in the Configuration Phase

**Problem:** `gradle help` or IDE sync triggers `npm`/network I/O even when frontend build is not requested.

**Fix:** keep task actions/plugin tasks lazy; never invoke processes at top-level script evaluation.

### Error 2. Missing Output Declaration

**Problem:** Gradle does not track `dist`, breaking up-to-date checks.

**Fix:** `@OutputDirectory` or `outputs.dir` pointing to the directory the tool creates.

### Error 3. Forgetting Bundler Script Input

**Problem:** editing `build.mjs` still skips the task.

**Fix:** `@InputFile`/`inputs.file` for scripts and configs.

### Error 4. Forgetting `package-lock`

**Problem:** dependency versions change while outputs stay stale.

**Fix:** declare the lockfile as an input and pin the toolchain.

### Error 5. Output Inside Input

**Problem:** self-triggering builds and dirty source trees.

**Fix:** output into `layout.buildDirectory`.

### Error 6. Two Tasks Writing the Same Output

**Problem:** overlapping outputs/races, unsafe caching.

**Fix:** one task owns each output directory.

### Error 7. Node Runtime on `PATH` Unfingerprinted

**Problem:** machines with different Node versions produce identical `UP-TO-DATE`/cache keys.

**Fix:** pin/provision the tool version and disable caching when runtime identity is missing.

### Error 8. Confusing `UP-TO-DATE` with `FROM-CACHE`

**Fix:** distinguish local snapshot skipping from Build Cache output restoration.

### Error 9. `--no-build-cache` Does Not Force Task Execution

**Fix:** use `--rerun-tasks` for diagnostics; do not confuse Build Cache with up-to-date checks.

### Error 10. Task Always Reruns Because Build Output Is Included in Inputs

**Fix:** exclude `dist`/`build`/`node_modules` when tracking the frontend source tree.

### Error 11. Copying Directly into `src/main/resources`

**Fix:** `processResources.from(output provider)` from a directory under `build/`.

### Error 12. Only Using `dependsOn` with a Hardcoded File Path

**Fix:** use a `Provider` property/source carrying both output location and task dependency provenance.

### Error 13. `mustRunAfter` Instead of `dependsOn`

**Fix:** ordering constraints do not schedule producers; use `dependsOn`/provider wiring.

### Error 14. Ignoring Nonzero Exit Codes from `npm`

**Fix:** fail the Gradle task and CI job whenever the bundler fails.

### Error 15. Treating `npm ci` as a Cache Hit

**Fix:** `npm ci` is dependency installation, not the Gradle Build Cache.

### Error 16. `npm ci` Without a Lockfile

**Fix:** generate and commit a lockfile matching the package manager version.

### Error 17. Passing `--immutable` to Yarn v1

**Fix:** use flags matching the Yarn major version; Yarn Classic uses `--frozen-lockfile`.

### Error 18. pnpm Workspace Changes Without Rerunning Bundle

**Fix:** declare root lockfile, shared packages, and `pnpm-workspace.yaml`.

### Error 19. Changing Vite Config Does Not Invalidate Cache

**Fix:** declare `vite.config.*` and TypeScript/PostCSS/Tailwind configs.

### Error 20. Treating the Gradle Node Plugin as a Gradle Core Plugin

**Fix:** `com.github.node-gradle.node` is a community plugin; pin its version and configure plugin repositories.

### Error 21. Bundling `node_modules` into the JAR

**Fix:** copy only generated `dist` assets.

### Error 22. Cacheable Frontend Build Depends on Network

**Fix:** provision inputs offline or pin remote content; cache only when deterministic.

### Error 23. Timestamps in the Bundle

**Fix:** remove volatile values or model inputs deliberately to avoid false caching.

### Error 24. Source Maps Exposing Sensitive Code

**Fix:** enforce strict access permissions and publishing rules.

### Error 25. CLI Passes Locally, CI Missing `node`

**Fix:** provision via the Node plugin or CI `setup-node`, verifying `PATH`/JDK/Gradle versions.

### Error 26. Node Plugin `download=true` with `FAIL_ON_PROJECT_REPOS`

**Fix:** declare the Node Ivy repo in `settings` or provision externally, per the plugin FAQ.

### Error 27. Copying Frontend into JAR Twice

**Fix:** pick one integration point (`processResources` or `jar.from`); avoid duplicate paths.

### Error 28. Vite Output Path Differs from Gradle `outputs.dir`

**Fix:** use a single source of truth and test that artifacts actually exist.

### Error 29. Adding `@CacheableTask` Before Testing Relocation

**Fix:** build in two clean workspaces and compare hashes and cache outcomes.

### Error 30. Testing Only `--dry-run`

**Fix:** dry-run checks only the graph; run actual tasks to verify bytes and Java runtime.

### Error 31. Running `npm install` Twice in a Build

**Fix:** CI and Gradle should share one orchestrator with a unified task graph.

### Error 32. Secrets Placed in Frontend `PUBLIC_` Variables

**Fix:** pass only public config; never embed secrets into static assets.

## 17. Exercises with Answers

### Exercise 1. Why Is `doLast { npm run build }` Not Enough?

**Answer:** It lacks inputs/outputs/tool identity, so Gradle cannot perform accurate up-to-date checks or caching.

### Exercise 2. Which Annotation Tracks the Source Directory?

**Answer:** `@InputDirectory`, typically paired with `@PathSensitive(PathSensitivity.RELATIVE)`.

### Exercise 3. How Is the Bundler Script Declared?

**Answer:** `@InputFile`, so editing the script invalidates outputs.

### Exercise 4. What Tracks the Destination?

**Answer:** `@OutputDirectory` for a bundle containing multiple files.

### Exercise 5. Build Mode Affects Asset Contents?

**Answer:** Declare it as `@Input Property<String>` or `inputs.property(...)`.

### Exercise 6. Lab's Default Output Directory?

**Answer:** `build/generated/frontend`.

### Exercise 7. Java Resources Directory?

**Answer:** `build/resources/main/public/` via `processResources.from(...)`.

### Exercise 8. Why Does `processResources` Know to Run `buildFrontend`?

**Answer:** `CopySpec` consumes `buildFrontend.flatMap { it.destination }`; the provider carries producer identity so Gradle infers the dependency.

### Exercise 9. What Does `gradle clean run --quiet` Print?

**Answer:**

~~~text
FRONTEND_BUNDLE=OK
HTML_FOUND=true
BUNDLE_MODE=production
~~~

### Exercise 10. Running the Node Script Standalone?

**Answer:** `node frontend/build.mjs frontend/src manual-dist production` prints `FRONTEND_BUNDLE=OK`.

### Exercise 11. What Does Standalone Java 17 Print?

**Answer:**

~~~text
JAVA17_STANDALONE=OK
~~~

when compiled with `javac --release 17` and run with `java -cp manual-java demo.frontend.StandaloneCheck`.

### Exercise 12. Rerunning with No Source Changes?

**Answer:** The task can report `UP-TO-DATE` if outputs remain intact.

### Exercise 13. Deleting Output `app.js`?

**Answer:** The task must rerun (or restore from cache if cacheable); the lab reruns because caching is disabled by default.

### Exercise 14. Switching Mode `production` → `development`?

**Answer:** The task reruns because `@Input mode` changed; `app.js` starts with `// mode=development`.

### Exercise 15. Why Omit `@CacheableTask` in the Lab?

**Answer:** The Node executable on `PATH` and external environment are not fully pinned/fingerprinted.

### Exercise 16. What Does `NpmTask` Require?

**Answer:** `npmCommand`, install dependency, source/lock/config/mode inputs, and output declaration.

### Exercise 17. `npm ci` Without `package-lock`?

**Answer:** Fails; a matching committed lockfile is required.

### Exercise 18. Changing Vite Config Without Triggering Rerun?

**Answer:** Missing input declaration; add `vite.config.ts` and transitive configs.

### Exercise 19. Name of the pnpm Lockfile?

**Answer:** Typically `pnpm-lock.yaml`.

### Exercise 20. Yarn Berry Immutable Option?

**Answer:** `yarn install --immutable`; Yarn Classic uses different flags.

### Exercise 21. How Does Build Cache Differ from `npm` Cache?

**Answer:** Build Cache stores Gradle task outputs; `npm` cache stores downloaded packages/tarballs.

### Exercise 22. Spring Boot Static Assets?

**Answer:** Put them in the right classpath directory (`static` or `public` per Boot conventions) and inspect `bootJar`.

### Exercise 23. Multi-Module Output Overlap?

**Answer:** Give each frontend task its own output directory, with controlled merging in the consumer.

### Exercise 24. Does `--no-build-cache` Turn Off `UP-TO-DATE`?

**Answer:** No. To force task actions to execute, use `--rerun-tasks`.

### Exercise 25. When Should Remote Caching Be Enabled?

**Answer:** After pinning toolchains/inputs and testing deterministic outputs, relocation, OS/architecture, and security with no hidden network/env state.

## 18. Production Review Checklist

| Check | Expected State |
| --- | --- |
| Gradle/Java/Node versions | Pinned via Wrapper/toolchain/CI setup |
| Input sources | All relevant HTML/JS/TS/CSS/assets included |
| Config inputs | Vite/Webpack/Babel/PostCSS/TS configs tracked |
| Package inputs | `package.json` + matching lockfile/workspace metadata |
| Runtime inputs | Node/npm/pnpm/Yarn/plugin versions/OS where needed |
| Mode | Public env flags as `@Input`; zero secrets |
| Output directory | Owned by one task, located under `build/` |
| Path sensitivity | `RELATIVE` when relative paths carry semantics |
| Task action | `Exec` or injected `ExecOperations`, never `project.exec` |
| Task registration | `tasks.register`/`TaskProvider` |
| Producer wiring | `flatMap` output → consumer |
| Build Cache | Enabled only after hermetic/deterministic verification |
| CI | Failed frontend task fails the job; logs preserved |
| Java packaging | `processResources`/JAR contains the right static assets |
| Incremental tests | No-change `UP-TO-DATE`, relevant input change reruns |
| Reproducibility | Clean workspaces and target platforms tested |
| Security | Lockfile/registry trust; no leaked secrets/source maps |
| Multi-project | No overlapping outputs; clear ownership |
| Documentation | Documented run commands, output paths, troubleshooting |

**Conclusion:** A well-integrated frontend build in Gradle needs an explicit **input/output contract**, not just an `npm` invocation. Use `Exec` for small commands, a typed task + `ExecOperations` for extensible/testable models, or the Node Gradle plugin to manage Node/npm/pnpm/Yarn. Declare source/config/lock/env/tool inputs and a task-owned output directory, connect `TaskProvider.flatMap` into `processResources`/`jar`, and enable Build Cache only when runtime and outputs are genuinely deterministic. Gradle can then skip redundant work while reliably packaging the frontend inside your Java application.

## 19. Official References

- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html) — inputs/outputs, path sensitivity, up-to-date checks, and validation.
- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html) — typed tasks/annotations/`TaskAction`.
- [Gradle — Service Injection](https://docs.gradle.org/current/userguide/service_injection.html) — injected `ExecOperations`.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html) — `register`/`named`/`TaskProvider`.
- [Gradle — Lazy Configuration](https://docs.gradle.org/current/userguide/lazy_configuration.html) — `Provider.flatMap`/implicit dependencies.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html) — `@CacheableTask` and cache policy.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html) — process/task action isolation.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — `processResources`/JAR.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html) — `run`/runtime classpath.
- [Gradle Plugin Portal — com.github.node-gradle.node](https://plugins.gradle.org/plugin/com.github.node-gradle.node) — verified plugin 7.1.0.
- [Node Gradle plugin — Usage](https://github.com/node-gradle/gradle-node-plugin/blob/main/docs/usage.md) — `NodeTask`/`NpmTask`/Node setup.