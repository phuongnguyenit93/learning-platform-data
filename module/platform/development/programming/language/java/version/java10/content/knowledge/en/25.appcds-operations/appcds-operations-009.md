# Classpath and Application File Compatibility When Operating AppCDS

## 1. Why Does an Archive Exist Yet the Application Cannot Use It?

**AppCDS (Application Class-Data Sharing)**, introduced in **Java 10 via JEP 310**, allows HotSpot to store processed data for application classes in a CDS archive for reuse in later runs. One easily confusing scenario:

```text
At archive creation:
    java ... -cp app.jar:lib/a.jar ...

At runtime:
    java ... -cp lib/a.jar:app.jar ...
```

The same two JARs, the same class names, the same application command line—yet the **classpath order changed**. The JVM may ignore the archive, and the application still runs if `-Xshare:auto` permits fallback. Another case: the classpath is unchanged, yet `app.jar` was rebuilt; the old `.jsa` file no longer matches the current application bytecode.

This is not a Java syntax error: it is a **consistency protection mechanism for archived classes**. The JVM must not take class metadata from an old JAR and apply it to a class of the same name resolved from a new classpath/JAR.

This lesson thoroughly explains:

- **Dump-time and runtime classpath rules**: identical or a *prefix* relationship.
- **JAR identity/integrity**: editing, repackaging, swapping dependencies, or replacing files while keeping the filename can still invalidate the archive.
- **Non-empty directories and modular JARs**: restrictions when creating/storing classes.
- **Module path**: does not share the same prefix rule, yet carries other constraints.
- **JDK build, working directory, container image, launcher flags**: why identical-looking written commands do not guarantee compatibility.
- **Runnable verification**: creating an archive, appending a JAR at the end, reordering JARs, updating the app, and reading class-loading logs.
- **Modern operations**: static AppCDS remains valid in current JDKs; dynamic CDS/AOT are distinct options whose rules should not be conflated.

**Scope:** focuses on compatibility of **static CDS archives** built with `-Xshare:dump`. Hands-on examples use **JDK 17+** and were tested with **OpenJDK 24.0.2**; deploying legacy JDK 10 in production solely to learn AppCDS is not recommended.

## 2. Components Actually Involved

A minimal static AppCDS workflow comprises:

```text
app.jar containing demo.Hello
      |
      | java -Xshare:off
      | -XX:DumpLoadedClassList=app.classlist
      v
app.classlist
      |
      | java -Xshare:dump
      | -XX:SharedClassListFile=app.classlist
      | -XX:SharedArchiveFile=app.jsa
      | -cp app.jar
      v
app.jsa (static archive)
      |
      | java -XX:SharedArchiveFile=app.jsa
      | -cp app.jar demo.Hello
      v
JVM locates classes, verifies match, then uses archived metadata
```

| Component | Role |
| --- | --- |
| `app.jar` | Application file containing bytecode, manifest, and possibly resources |
| `lib/a.jar` | Dependency on classpath, may also contain archived classes |
| `app.classlist` | List of classes loaded in the profiling run, used as input to dump |
| `app.jsa` | Archive containing pre-prepared class data |
| `-cp` / `-classpath` | Ordered list of locations where the JVM searches for classes |
| `--module-path` | List of module sources per the Java Platform Module System |
| `-XX:SharedArchiveFile` | Path to the archive being created or used |
| `-Xlog:class+load=info` | Class source log, confirming target classes use the archive |
| `-Xlog:cds=info` | CDS activity/diagnostic log |

**A `.jsa` file is not a replacement JAR.** The application still needs real JARs and a valid classpath. An archive holds pre-prepared metadata, not all bytecode and resources needed by the application.

### 2.1. CDS Is Not Simply a Cache Keyed by Class Name

The name `demo.Hello` might exist in multiple JARs. If classpath order changes, the classloader might pick a different `demo.Hello`. Even when only one JAR currently holds the class, the JVM still checks consistency with dump-time configuration.

Thus "identical class name" is **not enough**; source JAR, location, ordering, classloader, JVM build, and launcher options can all affect archive usability.

### 2.2. Role of `-Xshare:dump`

`-Xshare:dump` is an **archive creation mode**, not running `main(String[] args)`. The command:

```bash
java -Xshare:dump -XX:SharedClassListFile=app.classlist \
     -XX:SharedArchiveFile=app.jsa -cp app.jar
```

writes `app.jsa` for eligible classes/classpath. The archive is then used in a **separate** command:

```bash
java -XX:SharedArchiveFile=app.jsa -cp app.jar demo.Hello
```

Do not assume the JVM used `app.jsa` in a later run simply because the file exists. Verify class sources in logs.

## 3. Most Important Rule: Creation Classpath Must Be a Prefix of Runtime Classpath

Current JDK `java` documentation states:

> The class path at archive creation time must be the same as, or a prefix of, the class path at runtime.

Here **prefix** is a relation between two **ordered lists**, not between two arbitrary sets of JARs.

### 3.1. Same Order: Compatible

```text
DUMP: app.jar:lib/a.jar
RUN : app.jar:lib/a.jar
```

This is the standard case. If JARs are unchanged and other conditions match, archived classes can be used.

### 3.2. Appending a JAR at the End: Can Be Compatible

```text
DUMP: app.jar:lib/a.jar
RUN : app.jar:lib/a.jar:lib/b.jar
```

The first two entries of the runtime classpath still match the dump-time prefix. AppCDS can continue using archived classes belonging to JARs in that prefix. **The newly appended `b.jar` is not automatically added to the old archive.**

The prefix condition is **necessary but not sufficient**: JDK build, JAR contents, module options, and classloaders must still remain compatible.

### 3.3. Prepending a JAR or Reordering: No Longer a Prefix

```text
DUMP: app.jar:lib/a.jar
RUN : lib/b.jar:app.jar:lib/a.jar
```

`app.jar` is no longer at the head of the list. Similarly:

```text
DUMP: app.jar:lib/a.jar
RUN : lib/a.jar:app.jar
```

Both lists contain the same two JARs in **different order**. Do not treat "sorted JAR names match" as an AppCDS compatibility check.

In the experiment in section 9, simply prepending `extra.jar` to the **front** of the classpath prevented `demo.Hello` from loading from the archive. Adding `-Xshare:on` in that test caused the JVM to exit with `shared class paths mismatch`.

### 3.4. Separators Differ by Operating System

```text
POSIX (Linux/macOS):  app.jar:lib/a.jar:lib/b.jar
Windows:              app.jar;lib\a.jar;lib\b.jar
```

`:` and `;` are the respective classpath separators. **Do not copy a POSIX classpath verbatim to Windows** expecting the JVM to parse it identically.

Beyond separators, file paths, script encoding, volume mounts, and special characters in folder names affect the launcher. In cross-platform pipelines, construct the classpath for the target OS and verify the exact command received by the JVM.

### 3.5. Be Careful with Classpath Wildcards

A classpath like `lib/*` is convenient, yet the order in which the launcher expands wildcards may not stay fixed across runs.

When building reproducible archives:

- lock dependency versions;
- generate an **explicit ordered list of JARs**;
- use that same list across classlist collection, dump, and runtime;
- if the JAR set or order changes, retest and usually re-dump;
- when troubleshooting errors, enable `-Xlog:class+path=info` or `-Xlog:cds=info`.

Do not rely on `lib/*` when proving exact class source ordering tied to an archive, unless your launcher/build tool guarantees deterministic ordering and you verified it on the real runtime.

## 4. JAR Modified After Dump: The Archive Cannot Be Assumed Valid

A rule independent of classpath ordering:

**JDK documentation states an archive cannot be loaded if a JAR on the classpath or module path was modified after the archive was created.**

Example:

```text
At dump:
  app.jar -> demo.Hello prints "app=V1"

After rebuild:
  app.jar -> demo.Hello prints "app=V2"

At runtime:
  still -cp app.jar, still using old app.jsa
```

The classpath string stayed identical, yet the expected program contents changed. The JVM must not apply V1 archived metadata to V2 code.

### 4.1. Changes That Can Invalidate an Archive

- Recompiling classes in `app.jar`.
- Updating a dependency `lib/a.jar` to a new version.
- Repackaging a JAR while keeping the same filename.
- Adding/removing resources or modifying the manifest/metadata of a JAR used during dump.
- Pointing a symlink to a different release JAR.
- Swapping a binary with the same version label from a different build.
- Copying/repacking in CI in a way that alters timestamps or file identity recorded by the JVM.

HotSpot can detect mismatches via JAR attributes like timestamp and size. **Do not tamper with timestamps to bypass checks**, because bytecode and class source correctness matters far more than forcing archive acceptance.

### 4.2. Timestamps Are Not the Only Integrity Check

In our test, after creating `app.jsa`, editing `Hello.java` to V2 and updating the JAR produced logs stating:

```text
hello.jar timestamp has changed.
Unable to use shared archive.
```

That is **an observed message on the tested JDK**, not a promise every file error prints identical wording. Runtimes may inspect additional properties and evolve internal checks across versions.

For CI artifact protection, store SHA-256, SBOMs, and JAR provenance; however, **pipeline-managed checksums do not replace the JVM's actual archive validation**.

### 4.3. JAR Resources Are Still Required

A static CDS archive primarily stores prepared class data. It is **not a replacement store for all application resources** such as:

- `META-INF/services`;
- properties, YAML, and JSON files inside JARs;
- UI assets;
- templates or resource bundles;
- external runtime configuration.

Even when classes are archived, the application may still need to access actual JARs/resources. Do not delete `app.jar` or `lib/` after the dump step.

## 5. Relative Paths, Working Directory, and Moving Artifacts

Example:

```bash
java -cp hello.jar demo.Hello
```

`hello.jar` is a relative path against the **process working directory**. If the archive was created in `/opt/app` but run in `/tmp`, `hello.jar` may point to a different file or nowhere.

Common deployment shifts:

- Docker `WORKDIR` changes.
- A systemd service uses a different `WorkingDirectory`.
- Kubernetes mounts a volume at a new path.
- Release directories swap a symlink to a new version.
- Gradle/Maven or a launcher script constructs the classpath with different paths.
- Dependencies are copied to a new folder even though filenames stay identical.

**Solution:** record resolved classpath paths, keep deployment layout consistent, and verify the archive in the **final runtime image**.

Absolute paths reduce ambiguity yet **do not** prove a JAR is unchanged. Relative paths are not inherently wrong if working directories are controlled and the JVM accepts archive conditions. Avoid an absolute rule like "every classpath must use absolute paths"; the real rule to check is **class sources and valid classpath relationships for the running JDK**.

## 6. Non-Empty Directory Restrictions and Application Packaging

Current launcher docs list these restrictions:

- CDS-involved classpaths cannot contain **non-empty directories** in restricted workflows.
- For the static AppCDS classlist workflow archiving application classes, guides specify the classpath **contains only JAR files**.
- `-Xbootclasspath/a` also carries restrictions on non-empty directories.
- Module paths for archives support **modular JAR files**, not **exploded modules**.

Recommended pattern:

```bash
javac --release 17 -d classes src/demo/Hello.java
jar --create --file hello.jar -C classes .
java -Xshare:off -XX:DumpLoadedClassList=hello.classlist \
     -cp hello.jar demo.Hello
```

**Do not blindly swap `-cp hello.jar` for `-cp classes/`** expecting classes in a build folder to be static-archived like JAR classes. Exact non-empty directory rules can vary by JDK/config, so a **stable JAR** model is the safest choice for practice.

An empty directory does not necessarily trigger the same error as a directory with class files; avoid claiming "every directory always crashes HotSpot." For real deployments, check Javadoc/launcher docs and verify archives via logs.

### 6.1. Why Do Build Tools Introduce Risk?

In IDEs, `build/classes` or `target/classes` changes constantly as developers compile. Static archives fit **final packaged artifacts** once dependencies are frozen.

A reliable pipeline follows:

```text
compile -> package JARs -> freeze artifacts
        -> trial run/classlist -> static dump
        -> smoke test -> publish artifact bundle
```

Do not repackage JARs **after** creating the archive unless you also regenerate the corresponding archive.

## 7. Classpath Differs from Module Path

The JDK has supported the Java Platform Module System since Java 9. When applications use `--module-path` and `--module`, distinguish:

| Condition | Classpath | Module Path |
| --- | --- | --- |
| Dump/run prefix rule | **Yes**: identical or prefix | **Does not apply the same prefix requirement** |
| JAR modified after dump | Can invalidate archive | Can also invalidate archive |
| Non-empty directory/exploded source | Restricted per CDS workflow | **Exploded modules are not archived** |
| Class/module source changes | May load class from elsewhere | May prevent archived class from being used |
| Check launcher options | Yes | Yes, especially module-related options |

**Do not say** that because module path lacks the prefix rule you can arbitrarily swap any module JAR after dump. Modified JARs remain invalid. If a module JAR is removed or a same-named class resolves elsewhere, archived classes may go unused.

### 7.1. Module-Related Options

Current JDK docs list options compatible with CDS such as:

```text
--module-path
--module
--add-modules
--enable-native-access
```

When used, **keep corresponding values consistent between archive creation and runtime** per JVM rules; mismatches can disable part or all CDS optimizations.

Options like `--patch-module`, `--upgrade-module-path`, and `--limit-modules` can disable CDS or cause dump failures depending on version/config. Never use them as a "workaround" for a classpath mismatch without understanding the impact.

### 7.2. Framework Class Loaders

Frameworks may use custom classloaders, nested JAR layouts, or launch mechanisms unlike `java -cp app.jar Main`. A valid classpath prefix **does not guarantee all classes are archived**.

When using Spring or similar frameworks, consult that framework's official CDS/AOT guide and inspect **target classes** in logs. Do not apply a simple JAR example blindly to another application launcher without testing.

## 8. `-jar`, Classpath, and Environment Variables

Two launch forms:

```bash
java -cp app.jar com.example.Main
java -jar app.jar
```

can launch the same app when the manifest permits, yet main class and classpath selection behave differently. With `-jar`, manifest `Main-Class` and possibly `Class-Path` affect class loading; `-cp` is not used the usual way.

**Do not switch launcher mode after creating an archive** assuming compatibility persists. If production runs `java -jar app.jar`, build and verify the archive using that exact startup command and confirm via logs.

Additionally, `CLASSPATH`, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, agent plugins, and wrapper scripts may inject options invisible in sample commands. Record actual configuration across both stages, while **avoiding logging secrets** or full public environments.

## 9. Tested Java 17+ Hands-On Lab

This lab uses two JARs to demonstrate **unchanged – append at end – prepend at front – modify JAR**. Run on **Windows PowerShell** or a POSIX shell using the indicated classpath syntax. Archive commands and Java code were tested with JDK 24.0.2.

### 9.1. Create Application Class and Auxiliary Class

Create layout:

```text
src/
  demo/Hello.java
  extra/Extra.java
```

Contents of **`src/demo/Hello.java`**:

```java
package demo;

public final class Hello {
    public static void main(String[] args) {
        System.out.println("app=V1");
    }
}
```

Contents of **`src/extra/Extra.java`**:

```java
package extra;

public final class Extra {
    public static int answer() {
        return 42;
    }
}
```

`Extra` is never called by `Hello`; it exists solely to package a second JAR for testing classpath ordering.

### 9.2. Compile and Build Both JARs

From the directory containing `src`:

```bash
mkdir -p classes extraClasses
javac --release 17 -encoding UTF-8 -d classes src/demo/Hello.java
javac --release 17 -encoding UTF-8 -d extraClasses src/extra/Extra.java
jar --create --file hello.jar -C classes .
jar --create --file extra.jar -C extraClasses .
```

In PowerShell, replace `mkdir -p` with:

```powershell
New-Item -ItemType Directory -Force -Path classes,extraClasses
```

The four `javac`/`jar` commands remain identical. Inspect the JARs with:

```bash
jar --list --file hello.jar
jar --list --file extra.jar
```

`hello.jar` contains `demo/Hello.class`; `extra.jar` contains `extra/Extra.class`.

### 9.3. Collect Classlist from the Correct Source JAR

```bash
java -Xshare:off -XX:DumpLoadedClassList=hello.classlist \
     -cp hello.jar demo.Hello
```

Stdout:

```text
app=V1
```

`hello.classlist` is created and includes `demo/Hello`. `-Xshare:off` collects the workload's class list without using any existing CDS archive.

### 9.4. Create Static Archive

```bash
java -Xshare:dump \
     -XX:SharedClassListFile=hello.classlist \
     -XX:SharedArchiveFile=hello.jsa \
     -cp hello.jar
```

This creates `hello.jsa` and **does not invoke `main()`**, so there is no `app=V1` application stdout. Verify exit code 0 and that `hello.jsa` exists with size > 0.

### 9.5. Case A: Unchanged Classpath

```bash
java -XX:SharedArchiveFile=hello.jsa \
     -Xlog:class+load=info \
     -cp hello.jar demo.Hello
```

Among the many log lines, find:

```text
demo.Hello source: shared objects file
app=V1
```

This is a **two-line meaningful excerpt**, not full stdout: real logs have timestamps and many system classes. On the tested JDK, `demo.Hello` loaded from the archive.

### 9.6. Case B: Append JAR to the End of Classpath

In Windows PowerShell/CMD:

```powershell
java -XX:SharedArchiveFile=hello.jsa '-Xlog:class+load=info' -cp 'hello.jar;extra.jar' demo.Hello
```

On Linux/macOS (POSIX shell):

```bash
java -XX:SharedArchiveFile=hello.jsa -Xlog:class+load=info \
     -cp 'hello.jar:extra.jar' demo.Hello
```

The tested JDK still prints:

```text
demo.Hello source: shared objects file
app=V1
```

Because dump classpath `hello.jar` remains a **prefix** of the runtime classpath.

### 9.7. Case C: Reorder by Prepending New JAR

On Windows:

```powershell
java -XX:SharedArchiveFile=hello.jsa '-Xlog:class+load=info' -cp 'extra.jar;hello.jar' demo.Hello
```

On POSIX:

```bash
java -XX:SharedArchiveFile=hello.jsa -Xlog:class+load=info \
     -cp 'extra.jar:hello.jar' demo.Hello
```

In the test, the app still prints `app=V1` but **lacks** `demo.Hello source: shared objects file`. It ran via normal loading instead of using `Hello`'s archived class.

To prove the mismatch using **diagnostic** mode on Windows:

```powershell
java -Xshare:on -XX:SharedArchiveFile=hello.jsa '-Xlog:cds=info' -cp 'extra.jar;hello.jar' demo.Hello
```

The tested JDK exited non-zero and printed:

```text
shared class paths mismatch
Unable to use shared archive.
```

**Do not put `-Xshare:on` in production just to enforce optimization**: it can prevent the service from starting when an archive mismatches.

### 9.8. Case D: Modify the JAR After Creating the Archive

Replace **`src/demo/Hello.java`** with:

```java
package demo;

public final class Hello {
    public static void main(String[] args) {
        System.out.println("app=V2");
    }
}
```

Then run:

```bash
javac --release 17 -encoding UTF-8 -d classes src/demo/Hello.java
jar --update --file hello.jar -C classes .
java -XX:SharedArchiveFile=hello.jsa -cp hello.jar demo.Hello
```

In default mode on the tested JDK, the program prints:

```text
app=V2
```

The JVM does not apply V1 archived metadata to a modified JAR. Adding `-Xshare:on` causes the JVM to error and exit; logs from that test contained `hello.jar timestamp has changed`.

**After editing a JAR, regenerate the classlist and `hello.jsa`**, then re-verify class logs. Do not alter timestamps to reuse old archives.

### 9.9. Lab Conclusions

| Change After Dump | App Runs Normally? | Archived `demo.Hello` in Test |
| --- | --- | --- |
| Keep `hello.jar` unchanged | Yes | Yes |
| Append `extra.jar` at end | Yes | Yes |
| Prepend `extra.jar` at front | Yes with `-Xshare:auto` | No |
| Modify `hello.jar` to V2 | Yes with `-Xshare:auto` | Old archive no longer valid |
| Use `-Xshare:on` on mismatch | No | JVM exits with error |

**These are observations on JDK 24.0.2**, not a promise every JDK prints identical messages or runtime log timestamps. General compatibility rules are specified in current Java launcher documentation.

## 10. Diagnosing Why AppCDS Is Not Working

### 10.1. Check the JVM

```bash
java --version
javac -version
```

Check the actual JDK inside the container, not just the host machine's JDK. CDS archives can bind to a **specific JDK build**: upgrading a JDK patch release or changing runtime images can invalidate an archive.

### 10.2. Check Classpath and JARs

- Is the list in the exact right order?
- Was a new entry **inserted in the middle or at the front**?
- Was a JAR modified/copied/repacked after dump?
- Are relative paths resolved from the same working directory?
- Did wildcards, symlinks, `-jar`, or manifest `Class-Path` alter class lookup?
- Did a custom classloader load the class from a different source?
- Do module-related options differ from dump time?

### 10.3. Check Class Source

```bash
java -XX:SharedArchiveFile=hello.jsa \
     -Xlog:class+load=info -cp hello.jar demo.Hello
```

Look for `demo.Hello` and `shared objects file`. If you only see `file:/.../hello.jar`, the class loaded from the JAR rather than the shared archive.

### 10.4. Enable CDS and Classpath Logs

```bash
java -XX:SharedArchiveFile=hello.jsa -Xlog:cds=info \
     -cp hello.jar demo.Hello
```

When suggested by the JVM, `-Xlog:class+path=info` can also help. Avoid matching the entire log byte-for-byte; extract key events like `shared class paths mismatch`, `timestamp has changed`, failure to map archive, or ineligible classes.

### 10.5. Distinguish Fallback from Operational Errors

| Mode | Valid Archive | Incompatible Archive | Recommendation |
| --- | --- | --- | --- |
| `-Xshare:auto` | Uses CDS when possible | Can fall back | Suitable for production needing startup resilience |
| `-Xshare:on` | Requires CDS | Usually exits JVM with error | Testing/diagnostics only |
| `-Xshare:off` | Disables CDS | N/A | Baseline for benchmarks/training |

An application printing correct stdout **does not prove** the archive was used. Conversely, a JVM exiting under `-Xshare:on` does not prove application code is buggy; the archive alone may be mismatched.

## 11. Operating Consistently in CI/CD

Treat the following items as a single **artifact bundle**:

```text
runtime/JDK build or container digest
app.jar
lib/*.jar (in fixed order)
app.jsa
startup script/arguments
build metadata
```

A solid pipeline should:

1. Build the app and lock dependency versions.
2. Record vendor/JDK build, OS/CPU, and JVM configuration.
3. Package JARs **before** collecting the classlist.
4. Run a representative workload to produce the classlist.
5. Create the static archive in an environment compatible with the final runtime.
6. Run smoke tests **on the real image**, confirming key classes load from `shared objects file`.
7. Store checksums/provenance for JARs alongside the archive.
8. Rebuild and test the archive whenever updating JDK, base image, classpath, launcher, or dependency JARs.
9. Measure startup/footprint on the workload to confirm gains justify build/storage cost.

### 11.1. Do Not Turn Archives into an Availability Risk

If AppCDS is an optional optimization, production should use a suitable fallback policy instead of always enabling `-Xshare:on`. Use `on` in pipelines that **strictly validate the archive**, then run production in `auto`.

### 11.2. Protect Archive Files and Source JARs

Store archives/JARs with proper permissions, deploy only from verified sources, and prevent untrusted parties from modifying files. A tampered `.jsa` file can cause class loading failures; protect it like any software supply-chain artifact. CRC32 checks do not replace cryptographic signatures/SBOM/provenance.

### 11.3. Benchmark Performance Properly

A valid archive does not automatically yield a fixed startup percentage improvement. Results depend on:

- count of shared classes;
- startup workload and class loading profile;
- disk I/O, page cache, container memory;
- framework initialization, DB/network connections, JIT;
- classlist coverage and whether the JVM actually used the archive.

Compare multiple runs under identical configs, separating cold and warm startup. Never measure once and attribute everything to AppCDS.

## 12. Common Misconceptions

**1. "Having the same JARs on the classpath is enough."**  
False. For static archives, **order** matters and dump classpath must match or be a prefix of runtime classpath.

**2. "Adding a JAR at the end or at the front is equivalent."**  
False. Appending preserves the prefix; prepending breaks the prefix.

**3. "The JAR kept the same filename, so the archive can't be invalidated."**  
False. The file could be rebuilt, have updated manifest/resources, or changed metadata.

**4. "The archive exists, so the app is using it."**  
False. Verify class load logs for application classes rather than checking file size alone.

**5. "The archive can replace the JAR."**  
False. JARs, resources, and dependencies remain required.

**6. "`-Xshare:on` makes AppCDS safer in production."**  
False. On mismatch, the JVM may fail to start. `on` is for testing.

**7. "Every classpath directory is archived just like a JAR."**  
False in the standard static workflow taught here. Non-empty directories have restrictions; prefer JAR packaging.

**8. "Module path must also obey the exact same prefix rule as classpath."**  
False. Both configurations have different rules, though module JARs must still remain compatible.

**9. "`-jar` and `-cp` don't change the class loading environment."**  
False. Manifest/launcher differences can alter class sources.

**10. "An archive made by JDK 17 works on JDK 27 if JARs don't change."**  
Not guaranteed. Archives bind to the JDK build and runtime CDS format.

**11. "Matching JAR hashes alone suffices; no need to test the archive."**  
False. JDK options, paths, and environment also matter.

**12. "One unshared class means CDS is completely off."**  
Not necessarily. CDS may load some classes from the archive and others from JARs; check per-class logs and archive status.

## 13. Self-Check Questions

**Question 1.** Dumping with `-cp a.jar:b.jar` and running with `-cp a.jar:b.jar:c.jar` on Linux—does it preserve the prefix?  
**Answer:** Yes, if the first two entries are unchanged and other conditions match.

**Question 2.** Dumping with `-cp a.jar:b.jar` and running with `-cp b.jar:a.jar`—is it valid under the prefix rule?  
**Answer:** No; the same set of JARs does not mean the same ordered list.

**Question 3.** Why does modifying `a.jar` while keeping the exact same path still render the archive unusable?  
**Answer:** Class data was archived from the prior artifact; the JDK must reject mismatches instead of applying stale metadata to new classes.

**Question 4.** If an app still prints `app=V1`, is that enough to prove `demo.Hello` loaded from the shared archive?  
**Answer:** No; the program can run via normal class loading. Check `-Xlog:class+load=info`.

**Question 5.** Does the classpath prefix rule apply to the module path?  
**Answer:** No. The module path does not share the same prefix requirement, though JARs/sources/options must still be compatible.

**Question 6.** Why be cautious with `lib/*`?  
**Answer:** Actual expanded JAR order may vary and break archive compatibility.

**Question 7.** How does `-Xshare:on` differ from `-Xshare:auto` when an archive is invalid?  
**Answer:** `auto` typically falls back; `on` requires CDS and can terminate the JVM.

**Question 8.** Can you build an archive with `-cp classes/` expecting all classes in a non-empty directory to be archived?  
**Answer:** No. Static AppCDS carries classpath restrictions; package into JARs properly.

**Question 9.** When changing a Docker base image to update the JDK, what should happen to `app.jsa`?  
**Answer:** Rebuild and retest on the new JDK/runtime image; never assume the old archive works.

**Question 10.** In the lab, why did appending `extra.jar` at the end preserve sharing for `demo.Hello`?  
**Answer:** The dump classpath `hello.jar` remained a prefix of runtime classpath `hello.jar;extra.jar`.

## 14. Key Takeaways

1. **Classpath compatibility is a constraint of static AppCDS**, not merely matching class names.
2. **Dump classpath must match or be a prefix of runtime classpath**. Appending at the end can work; prepending/reordering breaks archive usage.
3. **Modifying a JAR on the classpath/module path after dumping invalidates the archive.**
4. **Do not use non-empty class directories** as static archive sources instead of JARs in the standard workflow; module path has separate restrictions for modular JARs.
5. **Module path does not share the same prefix requirement**; however, launcher/module options and JARs must still stay consistent.
6. **`-Xshare:auto` can fall back, while `-Xshare:on` is for testing**. Do not trade availability for startup optimization.
7. **A log line like `demo.Hello source: shared objects file`** is direct proof a specific class loaded from the archive.
8. **Rebuild the archive whenever changing JDK build, JARs, classpath, or deployment environment**, then smoke test with the real application.
9. Static AppCDS originated in **Java 10/JEP 310** and remains applicable today; on newer JDKs, evaluate dynamic CDS/AOT cache as complementary options.

## Official Applicable References

- OpenJDK **JEP 310 — Application Class-Data Sharing** (Java 10): https://openjdk.org/jeps/310
- Oracle **Java SE 27 — The java Command**, sections *Using CDS Archives*, *Creating a Static CDS Archive File*, *Restrictions on Class Path and Module Path*: https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html
- Oracle **Java SE 25 — Class Data Sharing** (`-Xshare:on` testing-only warning): https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html
- Dev.java — **CDS and AppCDS in HotSpot**: https://dev.java/learn/jvm/cps-appcds/
- Dev.java — **Java Application Launcher** (module-path restrictions): https://dev.java/learn/jvm/tools/core/java/
- Spring Framework — **Class Data Sharing (CDS)** (classpath/JAR timestamp compatibility, diagnostics): https://docs.spring.io/spring-framework/reference/integration/cds.html
- OpenJDK **JEP 483 — Ahead-of-Time Class Loading & Linking** (modern AOT context): https://openjdk.org/jeps/483
