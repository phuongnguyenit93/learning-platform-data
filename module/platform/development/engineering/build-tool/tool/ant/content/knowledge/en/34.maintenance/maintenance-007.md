# Keeping Generated Artifacts Outside Managed Source Trees in Apache Ant

## 1. Why Is This an Important Maintenance Principle?

A Java project using Apache Ant has two groups of files with completely different management models. **Managed source files** are files intentionally authored and maintained in version control (typically Git): Java sources, configuration, resources, `build.xml`, templates, and generator input data. **Generated artifacts** are files that Ant or tools invoked by Ant can recreate: `.class` files, JARs, test reports, Javadocs, temporary files, processed resources, and generated source code.

When both groups share the same directory tree, every build run risks altering tracked files. Then `git status` fills with unrelated changes, code reviews become noisy, cleanup tools can accidentally delete kept content, and builds can inadvertently pick up leftover files from prior runs.

In Ant, the maintainable layout is to **keep managed inputs in `src/`, `config/`, and `templates/`; route generated outputs into a separate tree such as `.ant-out/` or `build/`; and configure tasks to write strictly within that output tree**.

Boundary examples:

| File category | Example | Ownership and management |
|---|---|---|
| Hand-written Java | `src/main/java/demo/App.java` | Managed in Git; Ant only **reads** it. |
| Authored configuration resources | `src/main/resources/application.properties` | Managed in Git; may be copied to output. |
| Generator templates | `templates/client.mustache` | Managed in Git; generator reads them to emit new files. |
| Generator and build config | `build.xml`, generator scripts | Managed in Git; controls where and how outputs are written. |
| Generated Java sources | `.ant-out/generated-sources/java/...` | Owned by Ant/generator; safe to delete and recreate. |
| Compiled classes | `.ant-out/classes/...` | Owned by Ant/`javac`; never commit. |
| Distributable packages | `.ant-out/dist/app.jar` | Owned by Ant/`jar`; CI can retain as artifacts. |
| Reports and logs | `.ant-out/reports/...`, `.ant-out/logs/...` | Owned by test/build tools; keep separate from sources. |

**Not every tool-generated file must be excluded from Git.** A project may intentionally version-control a generated API client distributed to consumers, snapshot docs requiring review, or bootstrap code. In those cases, establish a clear contract: who owns the file, whether manual edits are allowed, how to regenerate it, and how changes are reviewed. This lesson applies to **purely automated outputs reproducible from managed inputs**.

## 2. Problems That Appear When Writing Directly Into `src/`

Suppose a generator writes `GeneratedVersion.java` into `src/main/java/demo/generated/`, and Ant compiles `.class` files right next to the sources:

```text
project/
├── src/main/java/demo/
│   ├── App.java
│   ├── App.class                     # emitted by compile: improper placement
│   └── generated/
│       ├── GeneratedVersion.java    # generator writes directly into source
│       └── GeneratedVersion.class
└── build.xml
```

This layout introduces several risks:

1. **Review noise:** every build that alters timestamps or generation order can mark dozens of files in `src/` as modified.
2. **Blurred source of truth:** it becomes unclear whether to edit the generated file or the template/generator; the next run may overwrite manual edits.
3. **Deleted items linger:** when the generator renames or removes a class, the old generated file remains in `src/` and continues to compile.
4. **Unsafe cleanup:** `clean` must selectively delete generated files mixed among hand-written code; broad deletion risks data loss.
5. **Developer machine drift:** one developer has run code generation while another has not, causing IDEs and builds to see different source sets.
6. **CI risks:** builds in dirty workspaces can carry over stale files, behaving differently from a clean checkout.

Adding `*.class` to `.gitignore` only hides untracked files from Git; **it does not fix files physically polluting the source tree**. The real fix is reconfiguring where Ant and generators **write files**, then using Git ignore as a secondary safeguard.

## 3. Recommended Directory Layout

For a simple Java application, use a single output root `.ant-out/` at the project level:

```text
portable-ant-project/
├── .gitignore
├── build.xml
├── src/                                # managed sources
│   └── main/
│       ├── java/demo/App.java
│       └── resources/                  # hand-authored resources (optional)
├── templates/                          # generator templates (if any)
└── .ant-out/                           # auto-generated, ignored by Git
    ├── generated-sources/
    │   └── java/demo/generated/GeneratedMessage.java
    ├── generated-resources/
    │   └── build-info.properties
    ├── classes/
    │   ├── demo/App.class
    │   ├── demo/generated/GeneratedMessage.class
    │   └── build-info.properties
    ├── reports/
    ├── logs/
    ├── temp/
    └── dist/
        └── demo.jar
```

Principles of this layout:

- **`src/` holds only managed input sources/resources**. Ant never compiles `.class` files here.
- **`generated-sources/` holds only tool-generated sources**. The compiler reads them after generation finishes.
- **`generated-resources/` holds build-generated resource files**. They are copied into `classes/` when needed for packaging.
- **`classes/` and `dist/` hold processed outputs**; safe to delete and rebuild.
- **`reports/`, `logs/`, `temp/`** give tools dedicated write areas instead of writing alongside source code.

Placing outputs inside the repository folder yet outside `src/` is simple and idiomatic. "Outside managed source trees" **does not require** placing outputs outside the checkout directory altogether; what matters is that outputs never become Git-managed sources and stay within a clear cleanup boundary. For multi-module repos or concurrent CI jobs sharing a workspace, expand this to `.ant-out/<module>/<run-id>/...` to isolate output ownership.

## 4. Complete Example: Ant Generating Sources and Compiling in Separate Directories

The example below generates a simple Java class from Ant to illustrate how generated files flow. Real generators might be JAXB, ANTLR, OpenAPI Generator, or internal tools; the principle of pointing them to a **dedicated output directory** remains identical.

Prepare hand-written code in `src/main/java/demo/App.java`:

```java
package demo;

import demo.generated.GeneratedMessage;

public class App {
    public static void main(String[] args) {
        System.out.println(GeneratedMessage.text());
    }
}
```

File `build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="clean-source-tree" default="dist" basedir=".">

    <!-- Read-only directories from the build's perspective. -->
    <property name="src.dir" location="src/main/java"/>
    <property name="authored.resources.dir"
              location="src/main/resources"/>

    <!-- All outputs reside under a single dedicated root. -->
    <property name="output.dir" location=".ant-out"/>
    <property name="generated.src.dir"
              location="${output.dir}/generated-sources/java"/>
    <property name="generated.resources.dir"
              location="${output.dir}/generated-resources"/>
    <property name="classes.dir" location="${output.dir}/classes"/>
    <property name="reports.dir" location="${output.dir}/reports"/>
    <property name="logs.dir" location="${output.dir}/logs"/>
    <property name="temp.dir" location="${output.dir}/temp"/>
    <property name="dist.dir" location="${output.dir}/dist"/>
    <property name="jar.file" location="${dist.dir}/demo.jar"/>

    <target name="validate">
        <available file="${src.dir}"
                   type="dir"
                   property="source.exists"/>
        <fail unless="source.exists"
              message="Source directory not found: ${src.dir}"/>
    </target>

    <target name="prepare" depends="validate">
        <mkdir dir="${generated.src.dir}/demo/generated"/>
        <mkdir dir="${generated.resources.dir}"/>
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${reports.dir}"/>
        <mkdir dir="${logs.dir}"/>
        <mkdir dir="${temp.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <!-- Example code generator: writes strictly into generated-sources. -->
    <target name="generate" depends="prepare">
        <echo file="${generated.src.dir}/demo/generated/GeneratedMessage.java"
              encoding="UTF-8"><![CDATA[
package demo.generated;

public final class GeneratedMessage {
    private GeneratedMessage() {}

    public static String text() {
        return "Hello from generated Java source";
    }
}
]]></echo>

        <!-- Generate a resource to illustrate the packaging step. -->
        <echo file="${generated.resources.dir}/build-info.properties"
              encoding="UTF-8">application.name=clean-source-tree</echo>
    </target>

    <!-- javac reads both hand-authored and generated sources.
         .class files are written only to classes.dir. -->
    <target name="compile" depends="generate">
        <javac destdir="${classes.dir}"
               release="17"
               encoding="UTF-8"
               includeantruntime="false">
            <src path="${src.dir}"/>
            <src path="${generated.src.dir}"/>
        </javac>
    </target>

    <!-- Copy resources onto classpath without modifying src. -->
    <target name="copy-resources" depends="generate">
        <copy todir="${classes.dir}">
            <fileset dir="${authored.resources.dir}"
                     erroronmissingdir="false"/>
            <fileset dir="${generated.resources.dir}"/>
        </copy>
    </target>

    <target name="dist" depends="compile,copy-resources">
        <jar destfile="${jar.file}" basedir="${classes.dir}">
            <manifest>
                <attribute name="Main-Class" value="demo.App"/>
            </manifest>
        </jar>
        <echo message="Artifact: ${jar.file}"/>
    </target>

    <!-- Clean touches only the Ant-owned area. -->
    <target name="clean">
        <delete dir="${output.dir}"/>
    </target>
</project>
```

Environment requirements: **Apache Ant supporting `<javac>`'s `release` attribute and JDK 17 or newer**. The example uses standard Ant tasks; no external libraries are needed to generate the sample class. `src/main/resources` is optional, handled via `erroronmissingdir="false"`.

Run from the project root:

```bash
# Clean outputs, then generate, compile, and package:
ant -f build.xml clean dist

# Run the packaged JAR:
java -jar .ant-out/dist/demo.jar
```

Expected application output:

```text
Hello from generated Java source
```

During execution, Ant reads `App.java` in `src/main/java`, generates `GeneratedMessage.java` under `.ant-out/generated-sources/java`, compiles both source trees into `.ant-out/classes`, and packages `.ant-out/dist/demo.jar`. No task writes back to `src/main/java/demo/App.java` or creates `.class` files under `src/`.

### 4.1. How Data Flow Protects Sources

```text
  src/main/java/               templates / generator config
   (hand-authored)                       |
          |                              v
          |                   .ant-out/generated-sources/
          |                              |
          +--------------+---------------+
                         |
                         v
                       javac
                         |
                         v
                .ant-out/classes/
                         ^
                         |
   src/main/resources/    +--- .ant-out/generated-resources/
          |                           |
          +---------> copy <----------+
                         |
                         v
                    jar / dist
                         |
                         v
                 .ant-out/dist/demo.jar
```

Every arrow from `src/` points **outward**. The generate, compile, copy, and package steps alter contents inside `.ant-out/`, never inputs managed by developers. When errors occur, `.ant-out/` can be wiped and rebuilt without restoring any sources.

### 4.2. Why Declare `<src>` in Two Parts?

`<javac>` must know about both hand-written and generated sources. Configuring:

```xml
<javac destdir="${classes.dir}"
       includeantruntime="false"
       release="17">
    <src path="${src.dir}"/>
    <src path="${generated.src.dir}"/>
</javac>
```

lets Ant compile two source trees into **one class tree**. There is no need to move generated sources into `src/main/java` for the compiler to see them. Declaring each path via `<src>` also avoids manually concatenating paths with OS-dependent `:` or `;` separators.

Some generators emit JARs or other resources without generating `.java` files; simply point their output paths to the appropriate subdirectory under `.ant-out/`. Do not create a `generated-sources` tree if a build has no generated sources.

### 4.3. Cleaning Outputs and Rebuilding

`clean` deletes only `${output.dir}`, i.e., `.ant-out/` under the default configuration. `dist` recreates output directories and files. This yields two benefits:

1. A deleted source file leaves no stale `.class` behind in the JAR on a clean build.
2. When a generator renames or removes an output, old generated files do not keep participating in compilation.

However, **`clean` must never become an arbitrary delete command**. Setting `<delete dir="src"/>` or `<delete dir="${basedir}"/>` violates ownership boundaries. Since Ant permits overriding properties with `-D`, CI should only accept output paths from trusted configuration; never pass an unchecked user-supplied path straight to deletion.

## 5. Using `.gitignore` in Its Proper Role

`.gitignore` at the repository root:

```gitignore
# Apache Ant outputs
/.ant-out/

# If the project still uses legacy output directories, consider adding:
# /build/
# /dist/
```

With `/.ant-out/`, the leading `/` anchors the rule to the repository root. Git ignores **untracked** files under that subtree; managed sources like `src/main/java/demo/App.java` remain tracked normally.

Useful checks:

```bash
# View working tree status (ignored files normally stay hidden):
git status --short

# Check if Git ignore rules match a generated file:
git check-ignore -v .ant-out/dist/demo.jar

# Check if any files inside output are currently tracked by Git:
git ls-files .ant-out
```

**`.gitignore` does not automatically untrack files that were already committed.** If old outputs were previously committed to Git, the team must carefully determine which files are reproducible outputs and remove them from the Git index in a dedicated change. For a file confirmed to be purely generated output:

```bash
# Example: untrack one exact file while keeping the workspace copy:
git rm --cached -- .ant-out/dist/demo.jar
```

`git rm --cached` stages removal of the file from the **index** for the next commit while keeping it in the working tree; review the list of untracked files carefully before committing. Never run broad commands across `src/` where actual managed sources could be removed by mistake.

`.gitignore` is only a version-control safeguard. It **does not stop** Ant from writing to the wrong directory, **does not delete** stale outputs, and **does not guarantee** another tool will not accidentally pick up ignored files. The root fix is configuring the right output paths directly in tasks.

## 6. Migrating a Legacy Ant Build That Generates Into Source Trees

Suppose `build.xml` originally has:

```xml
<!-- Old state: generated Java mixed into hand-written sources. -->
<property name="generated.dir" location="src/main/java/demo/generated"/>

<target name="generate">
    <!-- Generator assumed generated.dir is the code output folder. -->
    <!-- ... -->
</target>
```

Do not just add `src/main/java/demo/generated/` to `.gitignore`. Change where the generator writes:

```xml
<!-- New state: generated sources sit outside managed source tree. -->
<property name="generated.dir"
          location=".ant-out/generated-sources/java"/>
```

At the same time, update downstream consuming targets:

```xml
<javac destdir="${classes.dir}"
       includeantruntime="false"
       release="17">
    <src path="${src.dir}"/>
    <src path="${generated.dir}"/>
</javac>
```

Migration usually requires checking each step:

1. **Identify the source of truth:** generators, templates, and config are the truth; do not edit generated Java like primary source.
2. **Redirect generator output:** use a separate folder like `.ant-out/generated-sources/java` or `build/generated-sources`.
3. **Update downstream input paths:** `javac`, Javadoc, tests, `copy`, `jar`, and IDEs must point to the new location where needed.
4. **Handle legacy generated files:** accurately classify which files were auto-generated and which had manual edits; reconcile valuable edits before untracking or removing.
5. **Scope `clean` safely:** delete only the new generator-owned area, never source directories.
6. **Configure `.gitignore`:** exclude the new output path from Git; handle previously committed files via a reviewed index change.
7. **Inform the IDE of generated source roots:** if the IDE needs symbol resolution, register `.ant-out/generated-sources/java` as a generated source root in IDE settings rather than copying files back into `src/`.

The generated-source directory may not exist right after a fresh checkout until the generator runs. Avoid assuming developers ran Ant before opening the IDE or starting CI. Provide an explicit `generate` preparation target.

## 7. Separating Different Categories of Generated Outputs

Not all outputs belong in one shared subfolder. Mixing generated sources, JARs, XML reports, and temporary files makes cleanup and verification hard to distinguish. Practical conventions:

| Task | Ant configuration example | Output destination |
|---|---|---|
| Generate Java sources | Generator's `destdir`/`outputDirectory` parameter | `.ant-out/generated-sources/java/` |
| Compile Java | `<javac destdir="${classes.dir}"/>` | `.ant-out/classes/` |
| Copy resources or emit runtime config | `<copy todir="${classes.dir}">...` | `.ant-out/classes/`, sourced from `generated-resources/` |
| Package application | `<jar destfile="${dist.dir}/demo.jar" .../>` | `.ant-out/dist/` |
| Generate Javadoc | `<javadoc destdir="${output.dir}/docs" .../>` | `.ant-out/docs/` |
| Save JUnit XML | `<batchtest todir="${reports.dir}/junit">...` | `.ant-out/reports/junit/` |
| Transform files, generate docs, process templates | Output attribute of the corresponding task | `.ant-out/generated-resources/` or `.ant-out/docs/` |
| External tool logs and temp files | Tool's own output/log/temp arguments | `.ant-out/logs/`, `.ant-out/temp/` |

For `<exec>` tasks invoking external scripts or tools, inspect their **working directory** and default output paths. Nothing guarantees a subprocess automatically writes to `.ant-out/` merely because Ant defines `output.dir`; pass explicit output paths to each tool.

### 7.1. Compiler, Annotation Processors, and Tool-Generated Sources

`<javac destdir="...">` specifies where the compiler writes `.class` files. However, Java annotation processors can also emit `.java` files or resources. Compilers/toolchains provide ways to set generated-source output (such as `javac`'s `-s` option). If the project uses annotation processing, configure **both** where `.java` files and `.class` files are written so neither ends up inside `src/main/java`.

Avoid simultaneously letting an annotation processor emit sources during a `javac` pass while also feeding an entire old generated-source directory back onto the source path without clear rules, as that can cause duplicate compilation or stale files. For builds with complex generators, split `generate` and `compile` targets, declaring dependencies, outputs, cleanup logic, and incremental behavior transparently.

### 7.2. Build-Processed Resources

A source configuration template may live in `src/main/resources/application.properties`, while the version with placeholders substituted or build metadata injected should be written into `.ant-out/generated-resources/` before copying to `classes/`. Never run in-place substitution over the managed source file:

```xml
<!-- Read source file and write processed version into separate output. -->
<copy file="src/main/resources/app-template.properties"
      tofile="${generated.resources.dir}/app.properties">
    <filterset>
        <filter token="APPLICATION_NAME" value="demo"/>
    </filterset>
</copy>
```

When filtering, target only the resources that need transformation; never apply text filtering to binary files. For reproducible builds, substituted values should come from explicit configuration rather than implicitly reading developer machine state.

### 7.3. Documentation, Reports, and Distribution Artifacts

Generated Javadoc, JUnit XML, coverage reports, checksums, and JARs can all be stored as **CI artifacts** when needed; this does not require committing them to Git. Pipelines can upload subtrees such as `.ant-out/reports/` and `.ant-out/dist/` after builds. CI artifacts are snapshots of a run with their own retention and access controls; **they are not managed source code**.

## 8. Clean Builds, Incremental Builds, and Stale Files

Having a dedicated output area supports both build modes:

**Clean build:**

```bash
ant -f build.xml clean dist
```

All prior outputs are deleted, generators recreate sources and resources, and the compiler rebuilds and packages. This works well for comparing against clean checkouts or resolving stale-class/file issues.

**Incremental build:**

```bash
ant -f build.xml dist
```

Ant and related tools can reuse existing files when targets/tasks support it. However, code generators must handle deleted or renamed inputs; relying purely on modification timestamps can leave stale outputs behind. A generator that overwrites files even when contents did not change updates timestamps and causes unnecessary recompilation.

In the small example in section 4, `<echo>` rewrites the generated Java file on every `generate` call. That illustrates path flow, not optimal incremental generation. Real generators should consider comparing inputs/outputs, using checksums or tool-supported up-to-date checks, and pruning obsolete generator outputs when inputs change.

Keeping generated outputs outside `src/` makes cleanup easier, yet **does not automatically guarantee reproducible builds**. Two builds from identical sources can still differ if toolchains, dependencies, locales, JAR timestamps, or environment settings change. Outputs must reside in clear locations to inspect diffs, and critical inputs must be pinned per project requirements.

## 9. Considerations for Git, IDEs, CI, and Multi-Module Builds

### Git: Reduce Noise Without Hiding Real Changes

Keeping managed sources in their own tree keeps `git diff` focused on reviewable edits. However, never blindly ignore config files, test fixtures, or templates merely because they reside in a folder with "generated" in its name. A folder might mix approved inputs and outputs; fix the directory layout first, then write scoped ignore rules.

### IDE: Use Generated Source Roots Intentionally

If the IDE needs code completion for generator-created sources, configure the IDE or build integration to recognize `.ant-out/generated-sources/java` after generation. Never copy files back into `src/main/java` just to satisfy IDE imports; doing so creates two competing sources of truth between build and IDE.

### CI: Keep Workspaces Clean, Artifacts Outside Sources

In CI, a fresh checkout will not have `.ant-out/` yet. `prepare` and `generate` targets must reconstruct the entire output tree solely from version-controlled inputs. Upload jobs for JARs or reports can point directly to `.ant-out/dist/` and `.ant-out/reports/`. If CI caches dependencies, separate caches from build outputs and never treat caches as mandatory source inputs.

### Multi-Module: Separate Ownership

A multi-module repository can use `.ant-out/module-a/` and `.ant-out/module-b/`; parallel CI runs may also need a `run-id` subtree or separate workspaces. Then module A's `clean` target cleans only module A's area. Avoid `<delete dir="${basedir}/.ant-out"/>` inside a sub-build if it could wipe outputs of other concurrently running modules.

Example path formula:

```text
<repository>/.ant-out/<module-id>/<run-id>/
    generated-sources/
    generated-resources/
    classes/
    reports/
    dist/
```

Validate `module-id`/`run-id` formats so they cannot contain segments like `../`, and never let untrusted inputs override properties passed to `<delete>`. Concurrent jobs must own distinct output paths.

## 10. Common Design Mistakes

| Issue | Consequence | Better organization |
|---|---|---|
| `javac` writes `.class` files into `src/main/java` | Binaries pollute source tree, easily confused with sources | Set `destdir` to `.ant-out/classes`. |
| Generator writes `.java` straight into `src/main/java` | Manual edits get overwritten; noisy Git diffs | Generate into `.ant-out/generated-sources/java` and add it to `<javac>` source path. |
| Copying filtered resources back over source files | Destroys original config template or complicates review | Write processed files into `generated-resources` and copy to `classes`. |
| Only adding `.gitignore` without changing write paths | Outputs still dirty source tree and can be picked up accidentally | Fix output paths directly in tasks/generators. |
| Running `clean` against `src/` or repository root | Risks deleting managed source data | Delete only build-owned output folders. |
| Deleting manually edited generated code without auditing | Loses intentional edits | Clarify ownership and migrate via code review. |
| Generating files without registering them with `javac` or IDE | Compiler misses classes; IDE reports missing imports | Add generated source root as input after generation. |
| Reusing output dirs across modules or jobs | Files overwrite each other; one job's clean breaks another | Isolate outputs by module/job/run or workspace. |
| Committing CI artifacts as sources | Bloats Git history, hard to trace, stale binaries | Route JARs/reports to Git-ignored outputs; publish via CI. |
| Treating every generated file as unconditionally deletable | Can wipe intentionally tracked snapshots/docs | Clearly define what is reproducible and inside clean scope. |

## 11. Observation Lab

Using the example from section 4, walk through step by step:

1. Create `src/main/java/demo/App.java` and `build.xml`, and add `/.ant-out/` to `.gitignore`.
2. Run `ant -f build.xml clean dist`. Observe that `GeneratedMessage.java` appears only under `.ant-out/generated-sources/java`, while `App.java` remains in `src/main/java`.
3. Open `.ant-out/classes` to see both compiled Java classes; inspect `.ant-out/dist/demo.jar` with a ZIP/JAR reader and confirm `build-info.properties` was packaged.
4. Run `git status --short`, `git check-ignore -v .ant-out/dist/demo.jar`, and `git ls-files .ant-out` to distinguish untracked, ignored, and Git-indexed files.
5. Run `ant -f build.xml clean` and verify `src/main/java/demo/App.java` remains intact while `.ant-out/` is gone.
6. Re-run `ant -f build.xml dist` from empty outputs to confirm generated sources and resources rebuild cleanly without copying generated files from another machine.

This lab highlights **path ownership boundaries**: managed sources are inputs; generated sources, classes, reports, and JARs are reproducible outputs. A maintainable Ant script expresses that boundary directly in its properties, target dependencies, task settings, and `clean` scope. When boundaries are explicit, code reviews, workspace resets, CI runs, and generator expansions all carry far less risk.
