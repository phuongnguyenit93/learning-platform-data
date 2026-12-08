# Automatic Formatting and Separating Check Tasks from Fix Tasks in Gradle

## 1. Overview: checking code is not the same as modifying code

In a Java project, the team usually agrees on spacing, indentation, import ordering, line breaks, braces, trailing newlines, and license headers. There are two distinct needs:

- **Format check:** computes the canonical form of a file and compares it against the current content. On mismatch, the task fails and lists the files/diffs needing fixes, **without overwriting sources**.
- **Auto-formatting (format apply/fix):** actively rewrites bytes of configured source files to match the formatter.
- **Testing/compilation:** confirms valid code and expected behavior. A file can compile yet be poorly formatted; a nicely formatted file can still contain bugs.
- **Static analysis/lint:** checks specific quality rules, not all of which have auto-fixes.

In Gradle, the **Spotless** plugin creates two tasks with transparent semantics:

~~~bash
./gradlew spotlessCheck
./gradlew spotlessApply
~~~

`spotlessCheck` is **verification**. `spotlessApply` is **mutation**. In a safe workflow, CI runs `spotlessCheck` to verify the **exact commit submitted**, while developers explicitly run `spotlessApply`, review, and commit the changes.

~~~text
Developer local                       CI / Pull request
---------------------                 ----------------------
edit Java source                     checkout exact commit
       |                                     |
       v                                     v
./gradlew spotlessApply             ./gradlew spotlessCheck
       |                                     |
       v                              +------+------+
git diff / review                     |             |
       |                            PASS           FAIL
       v                              |             |
commit source                        build/test    Reject, do not modify source
       |
       v
./gradlew spotlessCheck
~~~

If CI runs `spotlessApply` before `spotlessCheck`, the original commit might violate formatting yet CI still passes because the code was **modified inside the runner's workspace**. That is no longer a read-only verification of the original commit.

**Learning outcomes:** you can install Spotless in Gradle Groovy DSL, understand `check`/`build`/`spotlessCheck`/`spotlessApply`, run a Java 17 example with deterministic stdout, configure targets/exclusions and CI, avoid modifying generated code, pin stable formatter versions, distinguish Checkstyle, and split checking and fixing into two independent tasks when needed.

This lesson uses `build.gradle`/`settings.gradle` (Groovy DSL), Java 17, and the Gradle Wrapper. Linux/macOS commands use `./gradlew`; Windows PowerShell uses `.\gradlew.bat`. Plugin/formatter versions in the examples are **pinned for learning** and do not imply every repository must use those exact versions.

## 2. Contract of a check task versus an apply task

| Aspect | Check | Apply |
| --- | --- | --- |
| Question | Are current sources properly formatted? | Format the sources properly |
| Reads sources | Yes | Yes |
| Writes tracked sources | **No** | **Yes** |
| On violation | Fails with report/diff | Writes formatted files |
| On CI | Recommended | Should not run automatically before check |
| Before commit | Used to verify | Explicitly run by developer |
| Wired into `check` | Yes | No |
| Impact on `git diff` | Produces no source diff | May produce source diff |
| Spotless task | `spotlessCheck` | `spotlessApply` |

Here "read-only" means **does not modify source code**. A verification build may still write reports and Gradle metadata/cache under `build/` or Gradle User Home. Do not enforce an "absolutely zero bytes written to disk" requirement on every `check` task.

### 2.1. Anti-pattern: build modifies code before checking it

**Do not** write this in a Spotless-enabled project:

~~~groovy
tasks.named('check') {
    dependsOn 'spotlessApply'
}
~~~

Or:

~~~groovy
tasks.named('compileJava') {
    dependsOn 'spotlessApply'
}
~~~

When a verification/compile task modifies tracked files:
1. The build has unexpected side effects.
2. CI no longer verifies the actual commit state.
3. The IDE may see files changing mid-build.
4. Other tasks may observe different source before and after formatting.
5. Reviewers struggle to separate formatting diffs from feature changes.

**Proper approach:**

~~~groovy
tasks.named('check') {
    dependsOn 'spotlessCheck'
}
~~~

This is an **illustrative snippet** of the right relationship and is not required when using Spotless. Modern Spotless Gradle plugin versions usually **wire `spotlessCheck` into `check` automatically** by default. If writing a custom formatter plugin, preserve the rule of wiring only the checker into lifecycle verification.

### 2.2. Idempotence: formatting twice produces no further changes

A consistent formatter satisfies:

~~~text
format(format(source)) == format(source)
~~~

For example:
- The first `spotlessApply` may adjust indentation and import order.
- A second run with the same inputs/rules/formatter version **should produce zero new byte changes**.
- `spotlessCheck` then passes.

If repeated apply runs keep generating new diffs, suspect two conflicting formatters, mismatched formatter versions between IDE and Gradle, inconsistent newline rules, or a non-deterministic step. Never accept a constantly mutating formatter as normal.

## 3. `check`, `build`, and Spotless tasks in Gradle

With the Java plugin, lifecycle tasks relate roughly as:

~~~text
build
|-- assemble
|   +-- jar / artifacts
+-- check
    |-- test
    |-- spotlessCheck          (when Spotless is applied)
    +-- checkstyleMain/Test    (when Checkstyle is applied)
~~~

This is a **conceptual diagram**; the actual graph depends on plugins, Gradle version, and source sets.

- `assemble` groups artifact creation.
- `check` groups verification tasks such as unit tests, style checks, and static analysis.
- `build` typically depends on `assemble` and `check`.
- `spotlessCheck` checks all format groups.
- `spotlessApply` applies formatting across all format groups.
- `spotlessJavaCheck` / `spotlessJavaApply` apply only to the Java format group.
- A custom group `gradleFiles` also gets `spotlessGradleFilesCheck` and `spotlessGradleFilesApply`.

Not every Gradle project has Spotless tasks. `id 'java'` **does not install Spotless automatically**; the external plugin `com.diffplug.spotless` must be declared.

### 3.1. Why should `build` FAIL on bad formatting?

When `check` depends on `spotlessCheck`, running `./gradlew build` can fail on style violations even though the Java source compiles. This is the intended behavior: the build not only produces a JAR but also enforces quality policy.

What is **unintended** is `build` auto-formatting the violation away. Developers must fix and commit before verification passes.

### 3.2. When fail-fast is needed

On CI, you can run separately:

~~~bash
./gradlew spotlessCheck
./gradlew check
~~~

The first command reports style issues quickly before slow unit tests run. In a build where Spotless is wired into `check`, the second invocation may simply show `UP-TO-DATE`; that is normal Gradle task optimization. Running two commands is optional if `./gradlew check` alone meets your needs.

## 4. Tools: Spotless, Checkstyle, lint, IDE

### 4.1. What does Spotless do?

The Spotless Gradle plugin configures **format groups**. Each group contains:
- **Target files**, selected via `target` and `targetExclude`.
- **Formatter steps**, such as `googleJavaFormat`, `removeUnusedImports`, `trimTrailingWhitespace`, and `endWithNewline`.
- Per-group check and apply tasks.
- Aggregate tasks `spotlessCheck` and `spotlessApply`.

For Java, you can choose google-java-format, the Eclipse formatter, or Palantir Java Format per team policy. Steps execute in order; do not casually stack conflicting Java formatters on the same files.

### 4.2. Checkstyle differs from Spotless

The Gradle **Checkstyle plugin** validates Java sources against rule configurations, creating tasks like `checkstyleMain`/`checkstyleTest` and wiring them into `check`. Checkstyle **is not an autoformatter** by default.

**Snippet in a Java project:**

~~~groovy
plugins {
    id 'java'
    id 'checkstyle'
}

checkstyle {
    toolVersion = '10.24.0'
}
~~~

To run properly, a `config/checkstyle/checkstyle.xml` file containing valid rules is required. The version above is an example value, not necessarily the latest. When the Checkstyle version changes, the tool's runtime JDK requirements may also change.

Checkstyle and Spotless can be used together, but their rules must be **compatible**: if Spotless sorts imports one way and Checkstyle forbids that order, both tools will force developers to fight formatting endlessly.

### 4.3. Lint is not always auto-fixable

Spotless 7+ also includes some lint functionality. A lint violation may require **a human fix or a justified suppression**. `spotlessApply` cannot automatically cure every static analysis issue. `spotlessCheck` failing after `apply` does not necessarily mean the plugin is broken; read the error message carefully to distinguish a formatting diff from a lint error.

### 4.4. IDE format-on-save

An IDE can format on save, yet IntelliJ, Eclipse, and VS Code use different engines or profiles. If CI uses Google Java Format while the IDE uses a different rule set, every save can fight `spotlessApply`.

Establish a **formatter authority** in the repository/Gradle and align the IDE where integrations exist, without forcing every developer to use the same IDE.

## 5. Complete hands-on lab: Java 17, Spotless check and apply

This lab uses plugin `com.diffplug.spotless` version `8.11.0` and pins formatter `googleJavaFormat('1.28.0')`, with an intentionally unformatted Java source file. That plugin version has been published on the Gradle Plugin Portal. If using an incompatible Gradle Wrapper/JVM, adjust versions per release notes before running.

### 5.1. Directory layout

~~~text
format-lab/
|-- settings.gradle
|-- build.gradle
|-- .editorconfig
|-- src/main/java/demo/Main.java
|-- gradlew
|-- gradlew.bat
+-- gradle/wrapper/
    |-- gradle-wrapper.jar
    +-- gradle-wrapper.properties
~~~

Prerequisites: a Gradle Wrapper running on JDK 17, with Spotless 8.11.0 and google-java-format 1.28.0 resolvable from plugin/artifact repositories or already cached. No external application libraries are needed. If no Wrapper exists yet, use an installed Gradle once to run `gradle wrapper` and commit the Wrapper files to the repository.

### 5.2. `settings.gradle`

~~~groovy
rootProject.name = 'format-lab'
~~~

Plugin resolution may require access to the Gradle Plugin Portal. If your organization uses a mirror, configure `pluginManagement.repositories` appropriately in settings; do not confuse it with repositories for Java dependencies.

### 5.3. `build.gradle` — complete

~~~groovy
plugins {
    id 'application'
    id 'com.diffplug.spotless' version '8.11.0'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.Main'
}

spotless {
    java {
        // Team-owned Java sources in main/test source sets.
        target 'src/*/java/**/*.java'

        // Protect generated Java if located inside the source tree.
        targetExclude 'src/*/java/**/generated/**'

        // Pin engine version, not only the plugin version.
        googleJavaFormat('1.28.0')
        removeUnusedImports()
        trimTrailingWhitespace()
        endWithNewline()
    }

    format 'gradleFiles', {
        target '*.gradle', 'gradle/*.gradle'
        trimTrailingWhitespace()
        endWithNewline()
    }
}
~~~

**Explanation:**
- `application` applies the Java plugin and creates the `run` task.
- `com.diffplug.spotless` is an external plugin and must resolve via the plugins DSL.
- `java.toolchain` requires Java 17 for Java tasks.
- `target` specifies Java sources to format, avoiding scanning build outputs.
- `targetExclude` illustrates protecting generator outputs inside the source tree; normally generated sources belong in `build/generated`.
- `googleJavaFormat('1.28.0')` pins the **formatter engine** separately from `Spotless 8.11.0`.
- `removeUnusedImports` can modify import declarations, not just whitespace; run compilation/tests after applying.
- `trimTrailingWhitespace` and `endWithNewline` handle text whitespace.
- Custom group `gradleFiles` formats Gradle scripts with lightweight steps instead of forcing a Java formatter onto Groovy code.
- `spotlessCheck` is wired into `check` by default by the plugin; **do not add `spotlessApply` to `check`**.

### 5.4. `.editorconfig`

~~~editorconfig
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true

[*.java]
indent_style = space
indent_size = 2
~~~

This file helps IDEs align on UTF-8/LF. Google Java Format enforces its own rules and does not read every EditorConfig key.

### 5.5. `src/main/java/demo/Main.java` — unformatted file

Save as a single UTF-8 Java line:

~~~java
package demo;public class Main{public static void main(String[] args){System.out.println("Spotless check/apply: OK");}}
~~~

This is valid Java, yet fails Google Java Format. It has `package demo`, public class `Main`, and exact `main(String[])`.

### 5.6. Running the checker for the first time

~~~bash
./gradlew spotlessCheck
~~~

**Expected:** task `spotlessJavaCheck` reports a style violation and fails, usually showing filename/diff and suggesting `spotlessApply`. Exact log output varies across Gradle/Spotless versions and OSes, so do not fabricate a full stdout transcript.

**Important:** `Main.java` remains a single line. The checker does not make code pass by modifying it.

### 5.7. Running the fixer

~~~bash
./gradlew spotlessApply
~~~

Spotless rewrites `Main.java` in a style equivalent to:

~~~java
package demo;

public class Main {
  public static void main(String[] args) {
    System.out.println("Spotless check/apply: OK");
  }
}
~~~

This layout is the expected output of the pinned formatter version; in real projects, review the actual output/diff rather than treating sample code as a 100% specification of every formatter algorithm.

Run next:

~~~bash
./gradlew spotlessCheck
./gradlew check
./gradlew run --quiet
~~~

**Exact stdout of the Java program, excluding Gradle logs:**

~~~text
Spotless check/apply: OK
~~~

`./gradlew check` may display `test NO-SOURCE` because the lab has no test sources; it still runs verification tasks. `spotlessCheck` must PASS after `apply` if no other violations exist.

### 5.8. Compiling/running Java without Gradle

With JDK 17 on `PATH`:

~~~bash
javac --release 17 -encoding UTF-8 -d out src/main/java/demo/Main.java
java -cp out demo.Main
~~~

Stdout:

~~~text
Spotless check/apply: OK
~~~

These two commands only verify **Java syntax/behavior** and do not check formatting. `javac` is not Spotless.

### 5.9. Verifying a second apply run

~~~bash
./gradlew spotlessApply
git diff --stat
git diff -- src/main/java/demo/Main.java

./gradlew spotlessApply
git diff --stat
~~~

If sources, config, and versions did not change between the two apply runs, the second run **should introduce no new changes**. However, `git diff` may still show the uncommitted diff from the first apply. To prove idempotence rigorously, compare **hashes/bytes before and after the second run**, or use a clean checkpoint.

**Do not use `git reset --hard` to discard formatting while holding unsaved source changes**, as that can lose code.

## 6. Running check/apply per file group

Spotless allows scoping tasks:

~~~bash
./gradlew spotlessCheck
./gradlew spotlessJavaCheck
./gradlew spotlessGradleFilesCheck
~~~

- `spotlessCheck`: all Java and Gradle scripts defined in the lab.
- `spotlessJavaCheck`: Java files only.
- `spotlessGradleFilesCheck`: only the `gradleFiles` group.

When fixing a specific group:

~~~bash
./gradlew spotlessJavaApply
./gradlew spotlessGradleFilesApply
~~~

There is no need to auto-format the entire repo when you only want to fix a single Java file. Check the actual task list with `./gradlew tasks --all`, since task names depend on configured groups.

### 6.1. Narrow targets are better than overly broad globs

**Mistake prone to side effects:**

~~~groovy
spotless {
    java {
        target '**/*.java'
        googleJavaFormat('1.28.0')
    }
}
~~~

This can scan `build/generated`, OpenAPI/protobuf/annotation processor outputs, or even another tool's build logic. A formatter writing to **outputs owned by another task** can break incremental builds or produce style diffs on every regeneration.

**Recommended:**

~~~groovy
spotless {
    java {
        target 'src/main/java/**/*.java', 'src/test/java/**/*.java'
        targetExclude 'src/generated/**/*.java'
        googleJavaFormat('1.28.0')
    }
}
~~~

This is a **replacement snippet** for the lab's Java configuration; do not apply two overlapping blocks simultaneously. Add `src/integrationTest/java` when that source set actually exists.

### 6.2. Handling generated sources

Typical locations:

~~~text
build/generated/sources/annotationProcessor/java/main/
build/generated/sources/openapi/java/
build/generated/sources/protobuf/java/main/
~~~

These are example paths; plugins may use different names. Rules:
- Do not let `spotlessApply` arbitrarily modify those outputs.
- If generated code must match style, adjust generator templates/options or integrate formatting as **a step inside the generator pipeline** with clear ownership.
- Never allow two tasks to write into the same output directory.
- If generated code is committed, document who owns it, when it is regenerated, and whether formatting is applied.
- Do not widen `target` to scan `build/` merely because one generated file wasn't matched.

### 6.3. Formatting other text files

~~~groovy
spotless {
    format 'misc', {
        target '*.gradle', '*.md', '.gitattributes'
        trimTrailingWhitespace()
        endWithNewline()
    }
}
~~~

This snippet handles plain text only and does not replace a parser-specific Java formatter. Never configure text steps with `target '**/*'` and accidentally corrupt PNG/JAR/ZIP binaries.

## 7. CI checks only, never applies

A trustworthy verification workflow:

~~~text
checkout commit
    |
    v
JDK / Gradle Wrapper setup
    |
    v
spotlessCheck
    |
    +-- FAIL -> report error, reject PR, do not modify tracked source
    |
    +-- PASS -> check / tests / build
                  |
                  v
                publish artifacts if policy allows
~~~

### 7.1. GitHub Actions example

~~~yaml
name: Gradle verification
on: [push, pull_request]

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - name: Check formatting
        run: ./gradlew spotlessCheck
      - name: Run verification
        run: ./gradlew check
~~~

This is a CI snippet; GitHub is not mandatory. Actions, plugin binaries, and repositories must be reviewed/pinned per security policy. Even though `check` may already include Spotless, running `spotlessCheck` first is a **fail-fast** pattern.

**Semantically flawed verification:**

~~~yaml
- name: Auto-fix before verifying
  run: ./gradlew spotlessApply spotlessCheck
~~~

This command verifies the **post-fix state**, no longer ensuring the contributor's original commit satisfied style rules. If you want a bot to auto-fix, build a separate workflow that opens a PR or posts a diff with proper write permissions and review.

### 7.2. Why `--dry-run` does not replace `spotlessCheck`

~~~bash
./gradlew spotlessApply --dry-run
~~~

Gradle lists the tasks that **would execute** without running formatter logic, so it neither fixes **nor checks style**. For read-only checking, use `./gradlew spotlessCheck`.

`./gradlew check --dry-run` is useful **for inspecting wiring/task graphs**, not as proof that verification passed.

### 7.3. Checking the working tree

~~~bash
git diff --exit-code
git status --short
~~~

`git diff --exit-code` detects unstaged modifications to tracked files, though not all untracked files. `git status --short` shows modifications and untracked files per Git ignore rules. Gradle may write outputs inside Git-ignored `build/`; that does not violate the rule that checkers leave tracked sources untouched.

## 8. Java formatting does not replace Checkstyle or tests

| Tool | Function | Modifies Sources? |
| --- | --- | --- |
| `spotlessCheck` | Formatting verification | No |
| `spotlessApply` | Autoformats sources | Yes |
| `checkstyleMain` | Java style/static rules | No by default |
| PMD/SpotBugs tasks | Static analysis per plugin | No by default |
| `compileJava` | Compiles Java | Should not |
| `test` | Tests program behavior | Should not |
| IDE format-on-save | Editor formatting | Yes when enabled |

A Java class can be formatted flawlessly yet still harbor a security bug, race condition, or business logic error. Therefore:
- `spotlessCheck PASS` is not `build PASS`.
- `build PASS` does not guarantee all bugs are eliminated.
- After `apply`, run compilation/tests and review the diff.
- Choose Checkstyle and Spotless rules that do not conflict.

### 8.1. Checkstyle and Spotless conflicts

For example, Spotless formats imports per Google Java Format while Checkstyle requires a different import order. A developer runs `apply` and Checkstyle fails; they fix for Checkstyle and Spotless fails. That indicates **two inconsistent policies**. The solution is to align the style configuration, not wire a second fixer into `check` that rewrites code back and forth.

## 9. Multi-project Gradle

Assume a build with `:app` and `:library`:

~~~text
root/
|-- settings.gradle
|-- build.gradle
|-- app/build.gradle
|-- app/src/main/java/...
|-- library/build.gradle
+-- library/src/main/java/...
~~~

### 9.1. Pinning the plugin version in one place

**Root `build.gradle`:**

~~~groovy
plugins {
    id 'com.diffplug.spotless' version '8.11.0' apply false
}
~~~

**`app/build.gradle` or `library/build.gradle`:**

~~~groovy
plugins {
    id 'java'
    id 'com.diffplug.spotless'
}

spotless {
    java {
        target 'src/*/java/**/*.java'
        googleJavaFormat('1.28.0')
        trimTrailingWhitespace()
        endWithNewline()
    }
}
~~~

These are multi-project snippets, not a standalone runnable project; `settings.gradle` must include the projects and real source code must exist. Root `apply false` **does not automatically apply the plugin to subprojects**. Each module must apply Spotless or use a convention plugin that does so.

### 9.2. Task paths

~~~bash
./gradlew :app:spotlessCheck
./gradlew :library:spotlessCheck
./gradlew :app:spotlessApply
~~~

The third command modifies **only `:app`'s code**, not `:library`. To add a root task checking both modules:

~~~groovy
tasks.register('formatCheckAll') {
    group = 'verification'
    description = 'Check formatting across both modules'
    dependsOn ':app:spotlessCheck', ':library:spotlessCheck'
}
~~~

This snippet lives in root and requires those project/task paths to exist.

### 9.3. When to use a convention plugin

With many projects, use a **convention plugin** to:
- Apply Spotless conditionally by module type.
- Pin formatter engines and configure targets/exclusions.
- Avoid repeating the same block across 20 subprojects.
- Place plugins cleanly on the classpath/versions when using precompiled script plugins.
- Verify that `spotlessCheck` fails without altering sources and `spotlessApply` fixes them so `check` passes.
- Avoid broad cross-project configuration when unnecessary.

## 10. Plugin version and engine version are two separate levels

~~~groovy
plugins {
    id 'com.diffplug.spotless' version '8.11.0'
}

spotless {
    java {
        googleJavaFormat('1.28.0')
    }
}
~~~

- **Spotless 8.11.0:** Gradle plugin integration and task behavior.
- **google-java-format 1.28.0:** Java source formatting algorithm.
- **Gradle Wrapper:** APIs and tool execution compatibility.
- **JDK:** capability to run Gradle, formatter, and compiler.

If you omit the version in `googleJavaFormat()`, the default formatter can change when upgrading the Spotless plugin, producing thousands of diff lines. Pin the engine separately so upgrades happen on schedule.

### 10.1. Changing formatter engines requires a dedicated PR

When switching from Eclipse JDT to Google Java Format or upgrading a major formatter:
1. Review release notes and compatibility.
2. Create a branch/PR dedicated to the style migration.
3. Pin versions.
4. Run `spotlessApply`.
5. Inspect `git diff --stat` and actual changes.
6. Run `spotlessCheck`, `compileJava`, and `test`.
7. Sync IDE/convention plugins.
8. Merge on a planned schedule to minimize conflicts with open feature PRs.

Do not upgrade the formatter inside a small logic-fix PR without clearly calling out the impact.

### 10.2. Idempotence differs from Gradle `UP-TO-DATE`

`UP-TO-DATE` is Gradle's task up-to-date state, not a guarantee that running the formatter twice produces identical bytes on every machine. To verify formatting reproducibility, compare files/hashes before and after a second apply run when inputs/rules have not changed. If they diverge, inspect formatter steps and OS/line-ending differences.

## 11. Newlines, encoding, and Git

Source files can accumulate noisy diffs due to:
- Windows CRLF vs. Linux LF.
- Tabs vs. spaces mismatches.
- Missing final newline.
- Trailing whitespace.
- Differing editor and Gradle formatters.
- UTF-8 BOM or legacy encodings.

### 11.1. Policy via EditorConfig + Git attributes

**`.editorconfig`:**

~~~editorconfig
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true

[*.java]
indent_style = space
indent_size = 2
~~~

**`.gitattributes`:**

~~~gitattributes
*.java text eol=lf
*.gradle text eol=lf
*.md text eol=lf
*.properties text eol=lf
~~~

EditorConfig guides supporting IDEs; Git attributes control text normalization/checkout. They complement Spotless without replacing parser-based Java formatting. When introducing new rules to an existing repo, perform a separate renormalization PR.

### 11.2. Do not format binaries

**Wrong:**

~~~groovy
spotless {
    format 'everything', {
        target '**/*'
        trimTrailingWhitespace()
        endWithNewline()
    }
}
~~~

This pattern can touch PNG, JAR, ZIP, or generated outputs. Specify explicit text files/globs. If a binary file is misdetected, text transformations can corrupt its bytes.

## 12. Local developer workflow

A sensible cycle:

~~~bash
./gradlew spotlessApply
git diff --check
git diff --stat
git diff
./gradlew spotlessCheck
./gradlew test
~~~

Explanation:
- `Apply` may modify tracked sources.
- `git diff --check` catches certain whitespace errors in the diff.
- `git diff --stat` shows the scope of changes.
- `git diff` lets you review each hunk.
- `spotlessCheck` confirms formatting complies with rules.
- `test` confirms code behavior was not unintentionally broken.

The developer explicitly stages and commits reviewed files. If the formatter touches far more files than expected, inspect `target`/formatter version before committing.

### 12.1. Git hooks

Pre-commit/pre-push hooks can run `spotlessCheck`. Even though Spotless supports certain hook tasks, never assume every developer clone has hooks installed. CI still needs the checker to prevent bypasses.

A clean workflow has the hook check and fail with instructions to run `apply`; the developer runs `apply`, reviews the diff, re-stages, and commits/pushes. Avoid hooks that auto-edit and auto-commit unreviewed changes.

### 12.2. IDE format-on-save

If the IDE formatter differs from the Gradle engine, auto-formatting on every save causes friction. Use a matching formatter integration or treat Gradle `spotlessApply` as the canonical fixer and `spotlessCheck` as the final verification authority. There is no need to force every developer onto one specific IDE.

## 13. When writing custom check/fix tasks

An organization may have custom text rules outside existing formatters. Keep them separated:
- `verifyX`: reads sources only, fails on mismatch.
- `fixX`: actively modifies files, never wired into `check`.
- Reports written under `build/` if needed, with clear output.
- Never let multiple tasks mutate the same file concurrently without clear ownership/ordering.

### 13.1. Example checking a file's trailing newline

**`build.gradle` snippet in a project with the Java plugin, where `docs/config.txt` exists:**

~~~groovy
def docFile = layout.projectDirectory.file('docs/config.txt')

tasks.register('verifyDocFinalNewline') {
    group = 'verification'
    inputs.file(docFile)

    doLast {
        byte[] bytes = docFile.asFile.bytes
        if (bytes.length == 0 || bytes[bytes.length - 1] != (byte) 10) {
            throw new GradleException(
                'docs/config.txt must end with LF'
            )
        }
    }
}

tasks.register('fixDocFinalNewline') {
    group = 'formatting'

    doLast {
        File file = docFile.asFile
        byte[] bytes = file.bytes
        if (bytes.length == 0 || bytes[bytes.length - 1] != (byte) 10) {
            file.append('\n', 'UTF-8')
        }
    }
}

// ONLY verify is a dependency of check.
tasks.named('check') {
    dependsOn tasks.named('verifyDocFinalNewline')
}
~~~

This is a **learning example**, not a production formatter:
- The file must already exist; missing files require separate error/creation policy.
- The checker only verifies the final byte is LF and does not normalize CRLF throughout the file.
- The fixer mutates the file and is not cached like a task producing outputs in `build/`.
- `tasks.named('check')` requires the `check` lifecycle task from the Java/verification plugin; the Base plugin alone might not provide `check`.
- For complex rules, use Spotless or a dedicated formatter instead of ad hoc Groovy file mutations.

Run:

~~~bash
./gradlew verifyDocFinalNewline
./gradlew fixDocFinalNewline
./gradlew verifyDocFinalNewline
~~~

Expected: if the file lacks a trailing newline, the initial verify fails; `fix` appends the newline; the subsequent verify passes. There is no fixed application stdout beyond Gradle messages since these are illustrative tasks.

### 13.2. Avoid a single ambiguous task that both checks and fixes

**Avoid:**

~~~groovy
tasks.register('format') {
    doLast {
        if (project.hasProperty('fix')) {
            // Write sources
        } else {
            // Only check sources
        }
    }
}
~~~

This task changes semantics based on a `-Pfix` flag, making it easy for CI to mutate files accidentally, hard to declare inputs/outputs, and hard to audit. Split it into two clearly named tasks.

## 14. Common errors

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `Task spotlessCheck not found` | Spotless not applied to project | Check plugin ID/target module |
| `spotlessJavaCheck FAILED` | Sources do not match formatter | Run `spotlessJavaApply` locally and review |
| `check` still fails after `spotlessApply` | Non-auto-fixable lint or formatter conflict | Read error and fix/suppress with justification |
| CI passes despite bad code | CI ran `apply` before `check` | Remove `apply` from verification |
| `--dry-run` reports no violations | Gradle skipped task actions | Use `spotlessCheck` |
| Checkstyle fails after `apply` | Conflicting rules | Align rules and formatter engine |
| Java files not scanned | `target` or `targetExclude` mismatch | Adjust source globs |
| Generated sources get modified | `target` scans `build/generated` | Exclude generated outputs; fix generator templates |
| Windows and Linux flip whitespace | Git/EditorConfig/IDE mismatch | Standardize LF/UTF-8/style policy |
| Plugin upgrade causes huge diffs | Default engine changed | Pin engine and use a migration PR |
| Java compile fails yet Spotless passes | Formatter is not a compiler | Run `compileJava`/`test` |
| Root `apply false`, app lacks tasks | Plugin not applied to app | Apply at module or via convention plugin |
| Plugin fails to resolve | Plugin ID/version/repository/JDK | Check Wrapper, Java runtime, mirrors |
| `git diff` still shows changes after 2nd apply | Uncommitted diff from 1st apply | Compare hashes before/after 2nd run |
| `check` modifies sources | Wrong `dependsOn spotlessApply` wiring | Wire only the verification task |
| Static analysis fails and `apply` doesn't help | Lint/bug cannot be auto-fixed | Fix code/rule instead of forcing `apply` |

### 14.1. Diagnostic command suite

~~~bash
./gradlew tasks --all
./gradlew spotlessCheck --info
./gradlew spotlessJavaCheck
./gradlew spotlessApply
./gradlew check --dry-run
./gradlew check
./gradlew compileJava
./gradlew test
git diff --stat
git status --short
~~~

- `tasks --all`: actual task names.
- `spotlessCheck`: real format verification.
- `spotlessApply`: source mutation.
- `check --dry-run`: inspects task graph only, does not execute checks.
- `compileJava`/`test`: Java functionality.
- Git commands: working tree status.

### 14.2. When `check` does not run Spotless

Spotless wires `spotlessCheck` into `check` by default. It can be disabled:

~~~groovy
spotless {
    enforceCheck false
}
~~~

This is a **behavior-changing snippet**. It should not be the default because it removes a quality gate from the lifecycle. If an organization has a reason to disable it, invoke `spotlessCheck` explicitly in CI or re-wire the check task per policy. **Never** substitute `spotlessApply`.

### 14.3. Plugin/JDK compatibility errors

If Spotless or google-java-format fails to load:
1. Check `./gradlew --version` and the JVM running Gradle.
2. Verify plugin/engine versions support that Gradle Wrapper/JDK.
3. Check plugin repositories, proxies, and offline caches.
4. If code uses newer Java syntax, check formatter engine compatibility.
5. Do not arbitrarily downgrade source compatibility when the root cause is the plugin runtime.

## 15. Exercises with answers

### Exercise 1 — What should CI run?

**Question:** CI must only detect style violations on a commit without modifying code. What should it run?

**Answer:** `./gradlew spotlessCheck` or `check` with Spotless wired in. Never run `spotlessApply` beforehand.

### Exercise 2 — Fixing only Java

**Question:** A developer wants to format Java files without touching Gradle scripts.

**Answer:** `./gradlew spotlessJavaApply`. Then inspect `git diff` and run `spotlessJavaCheck`.

### Exercise 3 — One-line Java file

**Question:** Can the one-line `Main.java` in the lab compile while failing `spotlessCheck`?

**Answer:** Yes. The Java compiler and formatter verify two different properties.

### Exercise 4 — Wrong wiring

**Question:** Why is `check.dependsOn spotlessApply` wrong?

**Answer:** It turns verification into mutation, allowing CI to pass on modified files rather than the submitted commit.

### Exercise 5 — Idempotence

**Question:** After a second `apply`, `git diff` is non-empty. Does that prove the second run produced a new diff?

**Answer:** No. The diff may remain from the uncommitted first run. Compare bytes/hashes before and after the second run.

### Exercise 6 — Checkstyle

**Question:** Does `checkstyleMain` auto-format like `spotlessJavaApply`?

**Answer:** Not by default; Checkstyle checks and reports violations.

### Exercise 7 — Generated files

**Question:** A code generator writes to `build/generated`, and Spotless with `target '**/*.java'` modifies those outputs. What should be done?

**Answer:** Exclude generated outputs, use narrow globs, and fix generator/templates if formatting is required there.

### Exercise 8 — Version drift

**Question:** Why can upgrading Spotless produce many Java diffs without changing config?

**Answer:** The default formatter/behavior can change. Pin the engine version separately from the plugin version and review migrations.

### Exercise 9 — Dry-run

**Question:** Does `spotlessApply --dry-run` replace `spotlessCheck`?

**Answer:** No, because it does not execute formatter actions.

### Exercise 10 — Multi-project

**Question:** Does root `apply false` automatically apply Spotless to `:app`?

**Answer:** No. `:app` must apply the plugin or a convention plugin.

### Exercise 11 — Self-modifying CI

**Question:** CI runs `apply` then `check` and passes. Does this prove the original commit had valid style?

**Answer:** No, only the modified state. CI must fail if the original code is misformatted.

### Exercise 12 — Hands-on practice

1. Create the `format-lab` project per section 5 with a one-line `Main.java`.
2. Run `spotlessCheck`: observe failure and confirm the file is untouched.
3. Run `spotlessApply` and review the diff.
4. Run `spotlessJavaCheck` and `check`: expect PASS.
5. Run `run --quiet` and check stdout.
6. Run `apply` a second time and verify no new bytes changed.
7. Try adding an unformatted Java test file and confirm the glob picks it up.
8. Try creating a file in `build/generated` and confirm it is not formatted.
9. Configure CI to run only the checker and verify an unformatted commit is rejected.
10. If adding Checkstyle, compare formatter vs. lint violations.

**Completion criteria:** You know which task reads/checks and which mutates sources, understand the Gradle `check`/`build` lifecycle, can run the Java 17 lab, pin formatter versions, pick proper globs, and build CI that never rewrites code.

## 16. Repository adoption checklist

- [ ] Agree on one formatter authority for Java.
- [ ] Pin Spotless plugin and formatter engine versions.
- [ ] Keep `spotlessCheck` and `spotlessApply` separate.
- [ ] Have `check` depend only on the formatter checker, never on `apply`.
- [ ] Java source targets cover main/test/managed source sets.
- [ ] Exclude generated sources and binary files.
- [ ] Maintain UTF-8/LF/Git attributes/EditorConfig policies.
- [ ] CI fails on unformatted code without auto-applying.
- [ ] Developers run `apply` and review Git diffs before committing.
- [ ] Run compilation/tests after applying formatting.
- [ ] Non-auto-fixable lint rules have clear fixes or justified suppressions.
- [ ] Checkstyle and Spotless rules do not conflict.
- [ ] Multi-project builds use a unified convention plugin when needed.
- [ ] Upgrade formatter engines in planned PRs.
- [ ] Verify formatter idempotence.
- [ ] Do not use destructive Git resets as a formatting workflow.
- [ ] Control Gradle Wrapper, JDK, plugin repositories, and security.

## 17. Official documentation and references

- [Spotless Gradle plugin](https://github.com/diffplug/spotless/blob/main/plugin-gradle/README.md): format groups, `spotlessCheck`, `spotlessApply`, Java formatter steps, `enforceCheck`, and targets/exclusions.
- [Spotless repository](https://github.com/diffplug/spotless): illustrative output and methods for resolving formatting violations.
- [Gradle Plugin Portal — com.diffplug.spotless](https://plugins.gradle.org/plugin/com.diffplug.spotless): plugin ID, versions, and plugins DSL declaration.
- [Gradle — Checkstyle Plugin](https://docs.gradle.org/current/userguide/checkstyle_plugin.html): `checkstyleMain`/`checkstyleTest`, `check` integration.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `compileJava`, `test`, `check`, and `build`.
- [Gradle — Base Plugin](https://docs.gradle.org/current/userguide/base_plugin.html): `assemble`/`check`/`build` lifecycle.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `register`/`named`/`configureEach`.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): input/output tracking and reproducibility.
- [EditorConfig specification](https://editorconfig.org/): charset, indentation, and line endings.