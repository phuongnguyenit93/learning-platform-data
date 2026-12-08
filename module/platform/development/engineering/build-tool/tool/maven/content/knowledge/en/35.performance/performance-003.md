# Comparing Cold Builds vs. Warm Builds with a Local Dependency Repository in Maven

## 1. Learning Objectives and Key Question

A Maven project can take a long time on its first build on a fresh machine, yet run noticeably faster on subsequent builds. One major reason is that the **Maven local repository** has cached JARs, POMs, Maven plugins, and transitive dependencies downloaded from remote repositories. However, the timing difference is **not solely** due to the Maven repository alone: filesystem caching, JVM startup/JIT, DNS/TLS, repository mirrors, network congestion, antivirus software, and test workloads can all play a role.

This lesson explains how to run a controlled comparison:

- **Cold dependency-cache build:** run the same Maven goals using a **new, empty local repository**.
- **Warm dependency-cache build:** re-run the exact same Maven goals using **the same local repository just populated by the cold run**.
- **Both runs use `clean verify`** so both must compile, test, and package from cleaned outputs; do not conflate dependency caching with incremental builds.
- Record **wall-clock elapsed time** with a clock outside Maven, verify exit codes and test counts, repeat multiple paired measurements, and compute the median.
- Analyze how much time can be attributed to the repository cache versus factors that cannot be cleanly separated, and establish safe CI caching practices.

The goal is to reach an evidence-based answer to: "Is the build slow because Maven must download remote artifacts, or because compilation, testing, and packaging themselves are expensive?" Do not click Build once in an IDE and jump to conclusions about how much the Maven cache sped things up.

## 2. What Does the Maven Local Repository Store?

Maven uses a **local repository** on the current machine and **remote repositories** configured via POMs, settings, or the Super POM. The default local path is typically `${user.home}/.m2/repository`, which can be overridden with:

```bash
mvn -Dmaven.repo.local=/path/to/isolated-repo -B clean verify
```

The path in the command above is a **syntax example**; replace it with an actual writable directory. `-Dmaven.repo.local` selects the **local artifact cache** location and does not change remote repositories, Maven version, JDK, or project GAV.

A local repository can contain:

| Artifact Group | Example | Why It May Be Downloaded |
| --- | --- | --- |
| Direct dependency | `org.apache.commons:commons-lang3:3.14.0` | Declared in the project's `<dependencies>` |
| Transitive dependency | JUnit Platform/Jupiter components | Required by other dependencies |
| Maven build plugin | Compiler, Surefire, Resources, Clean, JAR | Lifecycle invokes plugin goals |
| Plugin dependency | Libraries used by plugins | Plugins have their own dependency graphs |
| Parent POM/BOM | Project uses `<parent>` or imports a BOM | Maven must construct the effective model |
| Metadata / tracking | Files describing artifacts and source repositories | Maven Resolver manages cache/resolution |
| Installed artifact | JAR/POM from `mvn install` | Local repo also stores developer-built artifacts |

**Not every file inside `.m2` is a "download cache."** The Maven local repository stores both remote downloads and locally installed artifacts. Maven Resolver maintains metadata, locking, and layout variants; do not manipulate or delete internal files by script as if they were a public API.

### 2.1. Directories to Distinguish

```text
project/
├── pom.xml
├── src/
└── target/                     project build outputs

~/.m2/repository/                default Maven local repository
~/.m2/settings.xml               user settings, NOT an artifact cache
~/.m2/wrapper/dists/             example location where Maven Wrapper caches distributions
```

`mvn clean` typically deletes the project's `target/` output via the Maven Clean Plugin. It is **not responsible for deleting `~/.m2/repository`**. Therefore:

```bash
mvn clean verify
mvn clean verify
```

are two clean builds of **project outputs**, yet the second run typically still uses a warmed local Maven repository. Do not call the second run "dependency-cold" merely because `clean` was passed.

### 2.2. Maven Wrapper Has Its Own Cache

If using `./mvnw`, the first run may need to download the Maven distribution before Maven itself even starts. That download is **Wrapper bootstrap**, not a Maven local repository download. When benchmarking, run `./mvnw -version` before the timing loop to **lock in and prepare the Maven distribution**, and explicitly note that bootstrap is excluded from the cold artifact-cache build.

The Wrapper pins the Maven version, **not the JDK or project dependencies**. For a fair comparison, keep JDK, Maven distribution, Wrapper version, and settings fixed.

## 3. Four Types of "Cold/Warm" That Often Get Confused

| Scenario | `target/` | Maven Local Repository | Actual Question |
| --- | --- | --- | --- |
| **A. Cold repository, clean build** | Cleaned | New/empty | Cost of fresh dependency/plugin downloads + full build |
| **B. Warm repository, clean build** | Cleaned | Populated by A | Build cost when most artifacts do not need re-downloading |
| C. Warm repository, incremental build | Retains prior output | Warm | Benefit of skipping compile/resources/tests via up-to-date checks |
| D. Warm repository, offline clean build | Cleaned | Has all artifacts | Ability to build with no remote access |

**The exact comparison for this topic is A vs. B**, not A vs. C or D.

In both A and B, the commands should be identical, such as:

```bash
mvn -B -ntp "-Dmaven.repo.local=/absolute/path/to/repo" clean verify
```

Only the **repository state before the command** changes. Directory names can vary across benchmark pairs, but within each cold/warm pair you must use the **same path**.

C and D are still useful, but they are **separate experiments**: incremental caching does less work, while offline mode alters remote access policy.

## 4. What Happens During a Cold Build?

Simplified flow:

```text
Maven starts and reads POM/settings
           |
           v
Build effective POM and plugin/dependency graph
           |
           v
JAR/POM/plugin missing from local repository?
           |
      yes  |  no
           v
Resolve from remote repositories/mirrors
           |
           v
Download artifacts/metadata, verify checksums per config
           |
           v
Save artifacts into local repository
           |
           v
Run Clean -> Resources -> Compile -> Test -> Package -> Verify
           |
           v
Write logs, Surefire XML, JAR, and timing
```

When the repo is empty, Maven may have to download **not just one direct dependency**, but also many POMs, transitive dependencies, and plugin artifacts. For example, the project needs the Compiler and Surefire plugins, JUnit artifacts, and Apache Commons Lang. Download count and duration depend on the effective POM, Maven version, mirrors, and which artifacts are already present.

With a warm repo, Maven can resolve most artifacts from local disk, **but not all remote requests are guaranteed to vanish**: SNAPSHOT update policies, metadata checks, newly missing artifacts, changed profiles, dynamic version ranges, and repository rules can still trigger network traffic.

### 4.1. A "Cold" Maven Repo Is Not a Fully "Cold" Machine

Even with a fresh `.m2`, the operating system may still retain OS file cache, DNS cache, TLS session state, or antivirus state from an earlier run. CPU frequencies can vary; a remote repository CDN may be closer or slower. Therefore, only claim:

> "A cold run of the **Maven local artifact repository** in this measurement environment."

Do not claim "we simulated a brand-new machine" unless you use a fresh VM/container with network and caches controlled much more strictly.

## 5. Designing a Fair Benchmark

### 5.1. Variables to Hold Constant

1. **Same source commit, POM, dependency versions, and profiles.** Do not edit code between runs.
2. **Same Maven version**, ideally via a pinned Maven Wrapper.
3. **Same JDK** for Maven, compiler, and tests; verify with `mvn -version`.
4. **Same Maven goals**, e.g., `clean verify` in both cold and warm runs.
5. **Same flags**; do not add `-o`, `-U`, `-DskipTests`, or `-T` to only one side.
6. **Same settings, mirrors, credentials, and proxy**, including plugin repositories.
7. **Same machine/CPU/memory/disk**, avoiding heavy concurrent workloads while measuring.
8. **Same test workload**; no flaky tests or time-dependent data.
9. **Same timing method**, preferring `time.perf_counter()` or a monotonic wall clock.
10. **Same completion checks**, verifying Maven's exit code and test count.

Do not vary log verbosity between runs: `-B` sets non-interactive mode and `-ntp` suppresses transfer progress bars for steadier console output. Use `-ntp` on **both** sides.

### 5.2. Recommended Paired Repetition

One benchmark pair:

```text
Create fresh repo R1 (initially empty)
    cold(R1): clean verify
    warm(R1): clean verify
End pair, discard R1
Create fresh repo R2
    cold(R2): clean verify
    warm(R2): clean verify
...
```

Repeat at least **3 pairs** when feasible. Report **median cold**, **median warm**, **median of per-pair differences**, and the number of pairs. Real-world measurements can swing widely due to the network; never declare the numbers from one pair to be "Maven's universal speedup."

**Running cold then warm within each pair is mandatory so the warm run uses the exact repo populated by the cold run.** This can introduce some ordering bias from OS caching, JIT, or machine state over time. For rigorous research, add controls for machine temperature, VM snapshots, and varying network/CPU conditions. For training and CI evaluation, paired benchmarks already yield solid insight into dependency repository cache impact.

## 6. Java 17 Maven Example with Real Dependencies and Tests

We use a small single-module project. It is chosen to make observing Commons Lang and JUnit downloads straightforward, not to mimic the runtime of a multi-million-line repository.

Structure:

```text
cache-build-lab/
├── pom.xml
├── src/main/java/demo/cache/
│   ├── PriceLabel.java
│   └── Main.java
├── src/test/java/demo/cache/
│   └── PriceLabelTest.java
└── benchmark.py
```

Prerequisites: JDK 17+, Maven 3.9.x (or Maven 3 supporting the pinned plugins), Python 3.9+ to run the benchmark script, and access to permitted repositories/mirrors. This exercise needs no database, container, or external service beyond Maven repositories.

### 6.1. Complete `pom.xml`

File `cache-build-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo.cache</groupId>
    <artifactId>cache-build-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Important points for the benchmark:

- The Compiler Plugin uses `release=17`; Java code and tests run on a compatible JDK.
- Commons Lang **is actually used** in production code, so Maven must resolve it to compile.
- JUnit Jupiter 5.10.2 is in test scope, and Surefire 3.2.5 runs the test methods.
- Clean, Resources, Compiler, Surefire, and JAR Plugins are pinned to prevent plugin versions from changing silently between cold and warm runs.
- The artifact is an ordinary JAR; no `install`, `deploy`, network services, or DB are needed.
- `clean verify` recompiles, tests, and repackages on **both runs**.

This is an illustrative project at version 1.0.0; plugin and dependency versions are pinned only to make the exercise reproducible, **not as a claim that they are the latest releases or meet every project's support/security requirements**.

## 7. Production Code: `PriceLabel.java`

File `src/main/java/demo/cache/PriceLabel.java`:

```java
package demo.cache;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class PriceLabel {
    private PriceLabel() {
    }

    public static String format(String rawSku, long cents) {
        String sku = StringUtils.upperCase(
                StringUtils.trimToEmpty(rawSku), Locale.ROOT);
        if (sku.isBlank()) {
            throw new IllegalArgumentException("sku required");
        }
        if (cents < 0) {
            throw new IllegalArgumentException("negative cents");
        }
        return "SKU " + sku + " / " + cents + " cents";
    }
}
```

`StringUtils.trimToEmpty` and `StringUtils.upperCase(String, Locale)` come from Commons Lang; if the dependency fails to resolve, compilation fails. `Locale.ROOT` ensures deterministic uppercasing independent of the host locale. `String.isBlank()` is in Java 11+, so Java 17 is valid.

File `src/main/java/demo/cache/Main.java`:

```java
package demo.cache;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(PriceLabel.format("  tea  ", 2500));
    }
}
```

After `mvn clean verify`, you can run it with a classpath containing the application and Commons Lang. For example, on Linux/macOS when using the default local repository:

```bash
java -cp "target/classes:$HOME/.m2/repository/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar" demo.cache.Main
```

**Exact stdout of the Java program**, when Commons Lang is properly on the classpath:

```text
SKU TEA / 2500 cents
```

**Important:** the benchmarks below point `-Dmaven.repo.local` to a **temporary repository**. In that case, the `java -cp` command pointing to `~/.m2` above **no longer matches where the dependency was downloaded**. The objective of this lesson is comparing `mvn clean verify`, not necessarily running `Main`. If you want to run `Main` from an isolated repo, adjust the JAR path to match that local repo or use the Exec Plugin to assemble the runtime classpath. Do not mistake a manual `java` classpath error for a Maven benchmark failure.

## 8. Unit Tests: Four Cases to Ensure Comparable Workload

File `src/test/java/demo/cache/PriceLabelTest.java`:

```java
package demo.cache;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceLabelTest {

    @Test
    void formatsNormalizedSku() {
        assertEquals("SKU TEA / 2500 cents",
                PriceLabel.format("  tea  ", 2500));
    }

    @Test
    void handlesZeroCents() {
        assertEquals("SKU BOOK / 0 cents",
                PriceLabel.format("book", 0));
    }

    @Test
    void rejectsBlankSku() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> PriceLabel.format("   ", 100));
        assertEquals("sku required", error.getMessage());
    }

    @Test
    void rejectsNegativeCents() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> PriceLabel.format("tea", -1));
        assertEquals("negative cents", error.getMessage());
    }
}
```

Each build runs **4 JUnit tests**, expecting zero failures, errors, and skipped tests:

```text
PriceLabelTest: 4 tests
Failures: 0
Errors:    0
Skipped:   0
```

This is the **expected test summary**, not an actual Maven log. The measurement script must **re-verify the Surefire XML report after every run**: if one run skips tests or fails, its timing is no longer fairly comparable to a successful run.

Do not pass `-DskipTests`, `-Dmaven.test.skip=true`, or omit `clean` solely on the warm build; those flags change the amount of work, not just the repository cache.

## 9. Manual Measurement: Same Local Repository, Cold First and Warm Second

First confirm your tools:

```bash
java -version
mvn -version
```

If the repository has a vetted/committed Maven Wrapper, you can use `./mvnw` and run `./mvnw -version` **before starting timing**. To keep the example self-contained when no Wrapper exists, the commands below use installed `mvn`.

### 9.1. Linux/macOS

From the `cache-build-lab/` directory:

```bash
REPO="$(mktemp -d)"

# Cold: fresh local artifact repo.
time mvn -B -ntp "-Dmaven.repo.local=$REPO" clean verify

# Warm: reuse the exact repository from cold.
time mvn -B -ntp "-Dmaven.repo.local=$REPO" clean verify
```

`mktemp -d` creates an empty directory at an OS-chosen location. **The second measurement reuses the exact same `$REPO`**, so most dependencies and plugins were already downloaded during the first run. Both commands execute `clean verify`.

What to read:

- Shell `real`/elapsed time (do not confuse with `user`/`sys` CPU time).
- Maven `BUILD SUCCESS` and exit code.
- Test counts in Surefire XML.
- Lines such as `Downloading from ...`, `Downloaded from ...`, or resolver logs when present (display depends on flags/version).
- Size and location of the local repo, plus mirror/remote policy info.

**Do not use `rm -rf ~/.m2` to run a cold build.** That command can wipe caches for many projects as well as locally installed artifacts. Create an isolated repo so everyday data is untouched.

If you plan to clean up `$REPO`, remove only the temporary directory created for the measurement per your machine's policies. This lesson does not ask any script to delete or alter the user's default cache.

### 9.2. Windows PowerShell

From `cache-build-lab/`:

```powershell
$repo = Join-Path $env:TEMP (
    'maven-cache-bench-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $repo | Out-Null

$cold = Measure-Command {
    mvn -B -ntp "-Dmaven.repo.local=$repo" clean verify
    if ($LASTEXITCODE -ne 0) { throw 'Cold Maven build failed' }
}
$warm = Measure-Command {
    mvn -B -ntp "-Dmaven.repo.local=$repo" clean verify
    if ($LASTEXITCODE -ne 0) { throw 'Warm Maven build failed' }
}

Write-Output ("Cold seconds: {0:F3}" -f $cold.TotalSeconds)
Write-Output ("Warm seconds: {0:F3}" -f $warm.TotalSeconds)
```

PowerShell `Measure-Command` returns a `TimeSpan`; read `TotalSeconds` (never `Seconds`, because `Seconds` is only the 0-59 seconds component). `Guid.NewGuid()` avoids reusing an old repo. Ensure Maven is installed and can reach remote dependencies.

When `mvnw.cmd` exists in the project, replace `mvn` with `.\mvnw.cmd` in both commands. Do not time the Wrapper downloading the Maven distribution if your goal is measuring **local artifact-cache performance**.

### 9.3. When Manual Measurement Is Not Enough

Two runs are just **one sample pair**; the network at the start might be unusually fast or slow. The OS and JVM also warm up gradually. Stronger conclusions require multiple pairs and median statistics. The next section provides a Python script that collects timings consistently without manual arithmetic or fixed timing assumptions.

## 10. Complete Python 3 Script: Three Cold/Warm Pairs with Automated Test Verification

Create `cache-build-lab/benchmark.py`. The script:

- Automatically picks `mvnw.cmd`/`mvnw` if the Wrapper exists, otherwise falls back to `mvn` on PATH.
- Runs `-version` before benchmarking to prepare the Maven distribution if using the Wrapper.
- Creates an empty `TemporaryDirectory` as the Maven local repository for each pair.
- Runs **cold `clean verify`**, then **warm `clean verify`** against that same directory.
- Computes wall-clock duration using `time.perf_counter()`.
- Aborts and raises an error if Maven returns a non-zero exit code.
- Parses fresh **Surefire `TEST-*.xml`** reports and verifies exactly 4 tests with zero failures, errors, or skipped tests.
- Verifies that the main JAR exists after the build.
- Prints elapsed seconds for each pair, followed by cold/warm medians and the median percentage reduction.
- Cleans up **only the `TemporaryDirectory` folders it created**, never touching `~/.m2`.

```python
from pathlib import Path
from statistics import median
import os
import subprocess
import tempfile
import time
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
PAIRS = 3
WRAPPER = ROOT / ("mvnw.cmd" if os.name == "nt" else "mvnw")
MAVEN = str(WRAPPER) if WRAPPER.is_file() else "mvn"
EXPECTED_JAR = ROOT / "target" / "cache-build-lab-1.0.0.jar"
REPORT_DIR = ROOT / "target" / "surefire-reports"


def call_maven(args):
    result = subprocess.run(
        [MAVEN, *args],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        tail = "\n".join(result.stdout.splitlines()[-45:])
        raise RuntimeError(
            "Maven failed (exit code "
            + str(result.returncode) + "):\n" + tail
        )
    return result.stdout


def check_build_output():
    if not EXPECTED_JAR.is_file():
        raise RuntimeError("Missing expected packaged JAR")

    reports = sorted(REPORT_DIR.glob("TEST-*.xml"))
    if len(reports) != 1:
        raise RuntimeError(
            f"Expected 1 Surefire test suite, found {len(reports)}"
        )

    totals = dict(tests=0, failures=0, errors=0, skipped=0)
    for path in reports:
        suite = ET.parse(path).getroot()
        if suite.tag != "testsuite":
            raise RuntimeError(f"Unexpected XML root in {path}")
        for key in totals:
            totals[key] += int(suite.get(key, "0"))

    if totals != dict(tests=4, failures=0, errors=0, skipped=0):
        raise RuntimeError(f"Unexpected test results: {totals}")

    return EXPECTED_JAR.stat().st_size


def measure(repo):
    args = [
        "-B",
        "-ntp",
        f"-Dmaven.repo.local={repo}",
        "clean",
        "verify",
    ]
    start = time.perf_counter()
    call_maven(args)
    elapsed = time.perf_counter() - start
    jar_bytes = check_build_output()
    return elapsed, jar_bytes


def main():
    # Bootstrap Wrapper/verify Maven before measuring.
    version_log = call_maven(["-version"])
    print(version_log.splitlines()[0])
    cold_times = []
    warm_times = []
    paired_reductions = []

    for number in range(1, PAIRS + 1):
        with tempfile.TemporaryDirectory(
            prefix="maven-local-cache-pair-"
        ) as directory:
            repo = Path(directory).resolve()

            cold, cold_size = measure(repo)
            warm, warm_size = measure(repo)

            if cold_size != warm_size:
                raise RuntimeError(
                    "Packaged JAR size differs within a pair"
                )

            reduction = 100.0 * (cold - warm) / cold
            cold_times.append(cold)
            warm_times.append(warm)
            paired_reductions.append(reduction)

            print(
                f"Pair {number}: cold={cold:.3f}s; "
                f"warm={warm:.3f}s; "
                f"observed_reduction={reduction:.1f}%"
            )

    print(f"Median cold: {median(cold_times):.3f}s")
    print(f"Median warm: {median(warm_times):.3f}s")
    print(
        "Median paired reduction: "
        f"{median(paired_reductions):.1f}%"
    )


if __name__ == "__main__":
    main()
```

### 10.1. Running the Script

At the project root:

```bash
python3 benchmark.py
```

Windows PowerShell, if using the Python launcher:

```powershell
py -3 benchmark.py
```

The script uses only the Python standard library and requires no `pip install`. Each pair creates a new local Maven repository, so **all three cold runs may download many plugins and dependencies remotely**, consuming bandwidth and disk I/O. Do not run large repetition counts against a rate-limited repository manager or metered network without considering the cost.

### 10.2. Output Format and Interpretation

The script prints **actual measured timings**; there is no fixed stdout timing because every machine and network differs. Each `Pair` line reports elapsed cold time, elapsed warm time, and observed percentage reduction, followed by the group medians.

Per-pair formula:

\[
\text{reduction (\%)} =
\frac{T_{\mathrm{cold}}-T_{\mathrm{warm}}}
{T_{\mathrm{cold}}}\times100
\]

If warm is slower than cold, the percentage is **negative**; that is an observation to investigate, never data to massage into looking good. If cold and warm are nearly identical, artifact downloads may be small relative to compilation/tests, or a local mirror may already be very fast.

The group medians and the **median paired reduction** do not necessarily equal the ratio computed from the two medians. The script prints them separately to prevent false inferences.

### 10.3. Why Verify JAR Size Without Calling It a Reproducible Build?

The script checks matching test counts and matching JAR sizes within each pair as a **sanity check**. Two JARs with the same byte size **do not prove byte-for-byte identity**. ZIP entry timestamps and metadata can yield different SHA-256 hashes even when Java behavior is identical. When reproducibility analysis is needed, configure deterministic packaging, output timestamps, and compare checksums per policy.

### 10.4. When the Script Stops with an Error

A non-zero return from `call_maven()` makes the script surface the tail of Maven's output. That is a **failed benchmark sample** and must never be included in the median as a successful build time.

`check_build_output()` also fails if Surefire does not produce exactly one `TEST-*.xml`, if the test count is not 4, or if any errors, failures, or skips occur. For real projects with multiple suites or tests, update the expected policy appropriately rather than treating this sample script as a universal parser for every Maven build.

**Security:** Maven console logs can contain internal URLs, file paths, or sensitive test details. Share only reviewed values; do not upload raw logs to public places out of habit.

## 11. Reading Build Time Components Accurately

The wall-clock time of a `mvn clean verify` run can include:

| Component | Present in Cold? | Present in Warm? | Assessment |
| --- | --- | --- | --- |
| Maven JVM startup, reading settings/POM | Yes | Yes | Not dependency downloading |
| Building Maven effective model & dependency graph | Yes | Yes | Can be cheaper if metadata is ready |
| Resolving/downloading plugin JARs and dependencies | Potentially heavy | Usually less | Primary cache comparison target |
| Remote metadata/SNAPSHOT checks | Policy-dependent | Can still happen | Warm does not mean 0 requests |
| Clean `target` | Yes | Yes | Fixed workload |
| Process resources | Yes | Yes | Both rebuild outputs |
| Compile source | Yes | Yes | Should not be skipped incrementally |
| Compile/run JUnit tests | Yes | Yes | Must keep identical test count |
| JAR packaging | Yes | Yes | Keep plugin config identical |
| OS page cache/antivirus/JIT effects | Yes | Yes | Noise difficult to eliminate completely |

In Maven logs, `Total time` describes the duration Maven measures internally; shell/Python timing measures **Maven launcher/JVM startup as well**. The two figures can differ, so state **which metric** when comparing benchmarks.

### 11.1. Distinguishing First-Time Downloads from Always-Executed Graph Resolution

Maven may still build the graph, read POMs, check metadata, and look up local cache entries on every run. "Files exist in the cache" does not mean Maven skips running the Maven Resolver. However, avoiding full JAR downloads from remote servers usually reduces build time when the network is a bottleneck.

### 11.2. A Warm Repository Cache Does Not Guarantee a Fast Build

A CPU-bound build with heavy annotation processing, compilation, or slow integration tests may barely change between cold and warm. A very fast internal remote mirror also narrows the gap. Conversely, a slow corporate proxy or extensive plugin downloads can make cold runs vastly slower than warm ones.

**Only measurements on the real workload** justify prioritizing cache optimizations over compiler, test, or I/O improvements.

## 12. Offline Mode: A Separate Experiment, Not an Equivalent Warm Build

Maven CLI `-o`/`--offline` instructs Maven **not to contact remote repositories**.

After warming a repo:

```bash
mvn -B -o -ntp "-Dmaven.repo.local=/absolute/path/to/warm-repo" clean verify
```

If every required artifact is cached with valid metadata, the offline build can pass. If a plugin, POM, dependency, platform-specific artifact, or snapshot metadata is missing, the offline build fails. **A cold run with an empty repo normally cannot succeed offline** in a project needing uncached plugins/dependencies, and provides no meaningful comparison of remote download cost.

Do not compare:

```text
cold online build
warm offline build
```

and attribute the entire difference to Maven caching. You changed **both cache state and network policy**. Offline mode is a **network-free build capability experiment** and belongs in a separate table.

### 12.1. What Does `dependency:go-offline` Do?

The Maven Dependency Plugin provides `dependency:go-offline` to resolve project dependencies along with many plugin and report dependencies before going offline. For example, using a plugin version compatible with your Maven version:

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.6.1:go-offline
```

This goal is useful for preparing a cache, but **is not an absolute guarantee** that every build goal, profile, or extension will run offline: some dependencies are resolved only during a specific goal, profile, plugin execution, or runtime environment.

If you want to benchmark **cold downloads**, do not run `go-offline` on the test repo **before the cold run**, because it warms the repo and invalidates the comparison. You can use `go-offline` in a **separate study** of CI cache prefetch strategies or to prepare an offline environment.

## 13. `-U`, SNAPSHOTs, `updatePolicy`, and Cache Freshness

Maven CLI `-U`/`--update-snapshots` forces checking remotes for missing releases and updated snapshots. SNAPSHOT versions may be redeployed repeatedly, and remote metadata/`updatePolicy` governs when Maven checks again. Thus, even a "warm" repo using SNAPSHOTs can still perform network I/O.

To benchmark **basic artifact download caching**, this example uses **fixed release versions** for Commons Lang, JUnit, and plugins. Do not enable `-U` exclusively on either cold or warm runs. For projects using SNAPSHOTs or dynamic metadata, document:

- Which SNAPSHOT artifacts exist?
- What is the active remote `updatePolicy`?
- Were `-U` or `-nsu` passed?
- Could metadata or POMs have been updated unexpectedly?
- What caching policy does the mirror/server use?

**Run a separate experiment** if you want to measure "warm cache + SNAPSHOT update checks" or "dependency update latency." Never mix it into the cold/warm baseline.

## 14. Dependency Caching and Build Incrementality Are Two Different Problems

Compare:

```bash
mvn clean verify
mvn clean verify
```

against:

```bash
mvn verify
mvn verify
```

They differ because the second pair can retain `target/classes`, processed resources, and test outputs. Maven compiler, plugin, and test behavior may apply up-to-date checks, though actual incrementality depends on the plugin, version, and configuration. Running `mvn verify` does not automatically mean Java compilation or tests are skipped completely.

To measure the effectiveness of the local artifact cache, **always keep `clean verify` on both runs** so code is still compiled, tested, and packaged. If your goal is optimizing the developer iteration loop, measure a separate table for incremental builds and note whether source files changed.

| Benchmark | Question | Commands on Both Sides |
| --- | --- | --- |
| Dependency cache | Do downloads/resolution slow cold runs? | `clean verify` vs. `clean verify` |
| Incremental build | Does keeping `target` reduce work? | `verify` after a build vs. next `verify` |
| Compile-only | How much does the test workload weigh? | Compare identical target phases in a separate experiment |
| Offline readiness | Can it build without a network? | Warm cache then `-o clean verify` |
| Multi-module selection | Is building only related modules faster? | `-pl/-am` per graph, different workload scope |
| Parallelism | Does `-T` reduce elapsed time? | Same cache state, same workload, varying thread count |

Do not treat `-DskipTests`, `-Dmaven.test.skip`, or `-T4` as ways to "warm the cache"—they alter the work performed or CPU scheduling.

## 15. Why Shouldn't You Delete `~/.m2/repository` to Benchmark?

A user may have gigabytes of dependencies, locally installed project artifacts, plugin metadata, and private packages in the local Maven repository. Deleting the whole repository to time a cold build:

- Wipes caches for **many other projects**.
- Forces massive re-downloads and adds load to corporate repository managers.
- Can destroy artifacts installed via `mvn install` that were never deployed elsewhere.
- Slows down other developer tasks or CI jobs.
- Still does not guarantee a "system-wide cold state" because OS, Maven Wrapper, and network caches remain.
- Risks corruption if concurrent Maven processes share the same local repo.

**Correct approach:** create **an isolated, fresh/empty local repository**, point to it via `-Dmaven.repo.local`, test against it, and clean up only the test directory created by your workflow. Never tamper with someone else's default cache. In CI, use a unique directory or controlled cache policy.

## 16. Cache Strategy for CI

CI platforms commonly allow caching the Maven local repository across jobs/runs. Concept:

```text
Checkout source at commit N
          |
          v
Restore Maven cache by key/policy
          |
          v
Maven clean verify
          |
          v
Save test reports/artifacts
          |
          v
Save Maven cache (if policy allows)
```

Crucially, **caching never replaces artifact provenance or QA**. Even on a cache hit, CI must still compile and test the exact commit.

### 16.1. What Should the Cache Key Consider?

| Dimension | Why It Can Matter |
| --- | --- |
| OS/CPU architecture | Native/classifier artifacts can differ |
| JDK major/vendor when native/toolchain deps exist | Classifiers and plugin compatibility can differ |
| Maven major/version | Resolver/plugin behavior and layout can change |
| POM/parent/BOM/lockfiles | Set of dependencies and plugins changes |
| Active profiles | Resolved dependencies can change |
| Settings/mirror namespace | Private artifacts and download sources differ |
| Snapshot/update policy | Cache can go stale; not immutable like releases |
| Security boundary | Do not reuse private artifacts across projects/accounts |

You do not necessarily need to discard the entire cache on every `pom.xml` edit; Maven Resolver can still reuse valid existing artifact versions and download only what is missing. Cache keys can adopt a **strict** or **prefix/fallback** strategy depending on trust requirements and staleness risk.

### 16.2. Safe Maven Caching

- Never cache secrets from `settings.xml`, tokens/private certificates, or logs containing credentials.
- Never share a writable cache across untrusted jobs if artifact poisoning is a risk.
- Restrict read/write permissions and scope for private dependencies.
- Handle repository manager/certificate updates properly instead of disabling TLS validation.
- Do not assume a local cache entry's SHA-256 equals the remote artifact when strong provenance is required: verify repository/checksums/signatures per policy.
- Guard cache restoration against becoming an unvetted supply-chain vector.
- If multiple jobs share a real local repository, account for file locking and concurrent Maven Resolver access; prefer restoring an isolated cache snapshot per job rather than writing concurrently to one shared writable folder.

### 16.3. Cache Hit Does Not Equal Test Pass

A job with a cache hit can still fail because of broken Java code, flaky tests, missing configuration, stale SNAPSHOTs, dependency conflicts, or repository permission issues. CI must only promote artifacts when Maven's exit code and test reports satisfy policy.

### 16.4. Optimizing Actual End-to-End Cost

Sometimes uploading and downloading cached artifacts through a CI cache service is **slower** than fetching from a fast internal repository manager. To decide, compare:

1. Cache restore time.
2. Maven build time.
3. Cache save time.
4. Cache size and transfer cost.
5. Cache hit rate and eviction frequency.
6. Reliability and access controls of the remote repository.

**Total pipeline duration** is the metric that delivers business value—not just `mvn verify` after the cache has already been restored.

## 17. Two Kinds of Elapsed Time to Distinguish

Maven typically prints a `Total time` line, whereas the Python script measures from launching the Maven command until the process exits.

- **External wall-clock:** includes shell, launcher, JVM startup, Maven goal execution, and process teardown.
- **Maven internal Total time:** measures the portion Maven manages; does not necessarily cover full launcher overhead.
- **CPU time:** total CPU time consumed by the process(es), not identical to elapsed wall-clock time.
- **Download elapsed:** depends on network latency, transfer sizes, TLS/proxy, and metadata calls.

Do not mix `real` from `time`, `TotalSeconds` from PowerShell, and Maven's `Total time` in a single chart without labeling the metric type. For paired benchmarks, the script uses **one consistent metric: external monotonic elapsed seconds**.

### 17.1. Median, Difference, and Uncertainty

You can report:

| Metric | Meaning |
| --- | --- |
| N pairs | Number of completed cold/warm pairs |
| Median cold | Wall-clock median of cold runs |
| Median warm | Wall-clock median of warm runs |
| Median paired reduction | Median of per-pair percentage reductions |
| Min/max or IQR | Result spread across multiple runs |
| Failures/missing tests | Invalid samples excluded from statistics |
| Environment | JDK/Maven, OS, source commit, mirror/network |

A handful of benchmark runs are not enough to commit to an SLA; treat them as diagnostics. If a large outlier occurs due to a remote outage or CI queue spike, document the cause and re-measure per protocol rather than silently discarding unfavorable samples.

## 18. Checking Download Sources When Reading Maven Logs

With a cold repo, Maven may print:

```text
Downloading from ...
Downloaded from ...
```

This is an **illustrative log pattern**, not proof that every artifact came from the same URL. Maven may be using a mirror from `settings.xml`, a repository manager, a remote HTTP cache, or an internal proxy.

For production benchmarks:

- Record the mirror/repository ID and network conditions.
- Never log credentials or blindly run `-X` in public CI logs.
- Check Maven update policies and SNAPSHOTs.
- If exact download counts or byte totals are needed, use a controlled Maven transfer listener or repository manager metrics.
- Do not treat the absence of transfer progress bars under `-ntp` as proof of zero remote requests: `-ntp` hides **progress**, not network activity.

If a cold build is slow because one repository endpoint times out and falls back to another, that is a mirror/repository health issue rather than simply "Maven is slow."

## 19. Making Optimization Decisions Based on Results

### 19.1. Cold Is Much Slower Than Warm

Areas to inspect:

- Use a repository manager/mirror close to CI runners.
- Avoid re-downloading dependencies/plugins on every job when cache restore is safe and faster.
- Pin plugin/dependency versions and avoid unnecessary version ranges.
- Audit unnecessary transitive dependencies and plugin graphs.
- Improve repository availability, TLS, proxy, and DNS latency.
- For short jobs, weigh total restore + build + save cost before enabling a cache service.

**Never remove tests or disable checksum/TLS validation** just to make benchmark numbers look faster.

### 19.2. Cold Is Nearly Equal to Warm

This can happen because tests/compilation dominate runtime, the remote mirror is very fast, the project has few dependencies, or local OS caching/network conditions mask the difference. Measure in finer detail:

- Per-goal/plugin Maven durations.
- Test suite durations (Surefire XML).
- Compilation/`javac` and annotation processing.
- File I/O and compiler daemons/tooling (if used).
- Verify the cold repo was genuinely empty before the first run.
- Check `settings.xml`/mirrors and Maven Wrapper bootstrap.

**Do not conclude the Maven cache is useless** simply because a small sample project shows a minor difference.

### 19.3. Warm Is Slower Than Cold

Possible causes include noise, OS scheduling, antivirus scans, JVM/GC, snapshot updates, thread contention, or network metadata checks. You should:

1. Repeat additional sample pairs.
2. Inspect Maven logs, errors, and repository requests.
3. Confirm every command used the intended repo, flags, and JDK.
4. Confirm Surefire test counts, POMs, and profiles did not change.
5. Check the host for CPU throttling, memory pressure, or I/O contention.
6. Avoid massaging numbers so that "warm always wins."

A negative observation is still a valid finding that must remain in the report.

## 20. Multi-Module Builds: A Reactor Can Mask Dependency Downloads

In a multi-module Maven Reactor, Maven can resolve a sibling module artifact from the **reactor project** currently being built rather than downloading it from the local repository. Cold vs. warm local artifact caches still affect third-party dependencies and plugins, but **inter-module dependencies must not be assumed to be network downloads**.

When measuring multi-module builds:

```bash
mvn -B -ntp clean verify
```

must be run from the **same aggregator root** with identical active profiles on both sides. Do not run cold across the entire Reactor and warm on a single module:

```bash
mvn -B -ntp -pl :app -am clean verify
```

and attribute the difference to caching, because you altered the number of modules and tests executed. `-pl`, `-am`, `-amd`, and `-rf` are **Reactor scope** selectors, not cold/warm switches.

Use effective POM and `dependency:tree` to verify workload and versions, and record how many modules and tests ran in each run. If you want to benchmark selective reactor builds, run that as a separate experiment.

## 21. Build Output Caching Is Not the Same as Local Maven Dependency Caching

Some build tools and plugins offer a **build output cache** or remote cache for task, compilation, or test results. The Maven local repository discussed here primarily caches **artifact dependencies and plugin distributions**, not compilation outputs of the current project by default.

Distinguish them:

| Cache Type | What Is Reused? | Example |
| --- | --- | --- |
| Maven local repository | Downloaded/installed JARs, POMs, plugins | `.m2/repository` |
| Maven Wrapper distribution cache | Maven binary distribution | `.m2/wrapper/dists` or equivalent |
| Project build outputs | Compiled classes, test outputs, JARs in `target` | `target/` |
| OS filesystem cache | Hot disk pages and metadata | Managed by the OS |
| CI cache service | Archived/restored folder chosen by CI config | Maven repo cache snapshot |
| Build tool output cache | Reusable task outputs | Only when a specific solution/plugin is enabled |

When a team says "Maven warm builds are fast," ask **which cache was warmed**. This exercise's A/B test varies **only the Maven local artifact repository state**, while using `clean verify` to hold compilation and testing work steady.

## 22. Common Issues and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Cold build downloads nothing | Repo was not empty, wrong `maven.repo.local` | Print absolute repo path and verify Maven invocation |
| Warm still downloads heavily | SNAPSHOT/update policy, new artifacts, metadata | Check profiles, `-U`, repo logs |
| `mvn clean` is not "cold" | Clean only deletes project `target` | Use a fresh isolated local repo |
| `-o` fails even though warm online passed | Missing plugin/dependency/report artifact in cache | Inspect missing GAV, warm with exact goals |
| Huge first-run duration in benchmark | Wrapper bootstrap, JDK/Maven download | Run Maven `-version` before timing |
| Script reports wrong test count | Surefire skipped tests or test names/config changed | Inspect TEST XML and Maven exit code |
| Script reports differing JAR sizes | Non-deterministic output or edited source | Inspect POM, commit, and JAR contents |
| Windows benchmark fails to run | `mvn` not on PATH, bad repo path quoting | Use `mvnw.cmd`, check `mvn -version` |
| Linux benchmark permission denied | `mvnw` lacks executable bit | Check git file mode/permissions on Wrapper |
| Maven 401/403/PKIX | Credentials, proxy/TLS/mirror issue | Check settings and repository policies |
| Batch cold runs overload proxy | N pairs concurrently pulling plugins remotely | Reduce N per policy, use test mirror |
| CI cache hit yet `verify` fails | Broken build logic/tests, stale cache | Keep QA gates independent |
| Maven reports missing transitive dependency | Unresolved POM/remote artifact/version | Inspect effective POM and repo logs |
| `-ntp` shows no progress | Flag intentionally hides progress bars | Do not infer "no network used" |
| Warm > cold | Scheduler/OS cache/SNAPSHOT/metadata checks | Measure more pairs, inspect logs |
| Different profiles between runs | `.mvn/maven.config`, settings, or `-P` | Compare command and effective POM |
| Different JDK between runs | Different `JAVA_HOME`/runner JRE | Compare `mvn -version` |
| Faster compile because tests were skipped | One side had `-DskipTests` | Compare flags and Surefire XML |
| Repo full of installed artifacts | Local repo is no longer just a download cache | Use an isolated cold repo |
| Cache service restore takes minutes | Large cache archive, distant WAN | Measure total pipeline time |
| Offline warm passes while cold online fails | Repository outage/network auth | Not a valid performance comparison |
| Multi-module warm builds fewer modules | Different `-pl`/`-am` | Keep Reactor selection identical |
| Maven plugin version changes unexpectedly | Unpinned plugin or dynamic ranges | Inspect effective POM/plugin resolution |
| CPU time differs from elapsed time | Using `user`/`sys` instead of wall-clock | Use `perf_counter` / `real` |
| Deleting whole `.m2` breaks other projects | Wiped machine-wide cache | Only use and clean isolated test repos |

## 23. Self-Check Questions

**Q1.** Why is a second run of `mvn clean verify` not a cold dependency build?

Because `clean` deletes build outputs, not the Maven local artifact repository; previously downloaded dependencies and plugins remain cached.

**Q2.** If the warm run omits `clean`, where does the comparison go wrong?

You simultaneously change the local repository state and retain compiled/test outputs. Thus, part of the speedup may come from incremental builds rather than dependency caching alone.

**Q3.** Does `-Dmaven.repo.local=...` force Maven to use a different remote repository?

No. It selects the local repository path; remote repositories and mirrors still depend on POMs and settings.

**Q4.** Why shouldn't you run `dependency:go-offline` right before a cold benchmark?

That goal downloads dependencies and plugins to prime the cache, leaving the repo non-empty before the cold run.

**Q5.** Does `-ntp` mean Maven uses no network?

No. It only disables transfer progress output. `-o` is the offline flag.

**Q6.** Can you pass `-o` on the warm run and compare it directly with a cold online run?

Not as a standard A/B baseline because the network policy changed; offline readiness is a separate experiment.

**Q7.** If cold takes 60 seconds and warm takes 20 seconds, what is the paired elapsed reduction percentage?

By the formula `(60 - 20) / 60 * 100 = 66.7%` (rounded to one decimal place). This is an **illustrative calculation**, not a real benchmark result of the sample project.

**Q8.** Why does the measurement script also inspect Surefire XML?

To avoid comparing a build that ran all 4 tests against one that skipped or failed tests; the workload must be equivalent.

**Q9.** Does a warm local repo guarantee zero network requests?

No. SNAPSHOT metadata, `updatePolicy`, missing artifacts, or newly activated profiles can still trigger network calls.

**Q10.** Should you delete `~/.m2/repository` to get a "true" cold number?

No. Using a fresh, empty isolated repository is safer and more controlled, avoiding destroying artifacts for other projects.

**Q11.** What should you do when cold is faster than warm?

Keep the data, run more sample pairs, and inspect timing, network, CPU, cache, and test consistency instead of doctoring results to match expectations.

**Q12.** Does CI restoring the Maven cache automatically guarantee a release artifact is compatible?

No. You still need compilation, testing, verification, and management of artifact provenance, security, and immutability.

## 24. Performance Measurement and Reporting Checklist

- [ ] Defined cold as **Maven local artifact repository** cold, not "completely cold machine"?
- [ ] Cold repo directory is fresh and empty, not someone else's default repository?
- [ ] Warm run reuses the exact repo populated by the cold run?
- [ ] JDK, Maven version, profiles, POM, commit, settings, and mirrors are held constant?
- [ ] Maven Wrapper bootstrap is performed outside timing (if using the Wrapper)?
- [ ] Both sides run `clean verify` without changing `-o`, `-U`, `-T`, or skip flags?
- [ ] Dependencies and plugins have fixed versions per policy?
- [ ] Wall-clock time is measured with the same clock and method?
- [ ] Both builds return exit code 0?
- [ ] Surefire XML confirms identical test counts with failures/errors/skipped meeting QA?
- [ ] Main JAR exists after every run without altering project sources or POM?
- [ ] Repeated at least several pairs instead of relying on a single run?
- [ ] Reported median cold, median warm, and paired reduction along with N and variance?
- [ ] Documented network/mirror/OS/CPU/memory/toolchain to establish boundaries?
- [ ] Documented snapshot/`updatePolicy`, plugin metadata, and CI cache policies?
- [ ] Kept any offline experiments separate rather than mixing them into cold/warm?
- [ ] Kept any incremental experiments separate rather than mixing them with repo cache results?
- [ ] Did not delete global `.m2` and did not leak credentials in logs?
- [ ] Accounted for CI cache restore/save overhead when evaluating total pipeline duration?
- [ ] Scoped conclusions accurately: local cache contributes, without attributing 100% of the difference solely to Maven Resolver?

**Conclusion:** accurately comparing Maven dependency-cache performance requires two **`clean verify` runs with identical workloads**, one using a fresh empty local repo and the next using **that same warmed repo**; measure multiple pairs, verify build/test outputs, use an external wall-clock timer, and report medians. `mvn clean` does not make the local repository cold; `-o`, `-U`, incremental compilation, Maven Wrapper bootstrap, and CI cache restore are distinct variables that must be isolated. Only when dependency downloads are shown to be a bottleneck should you focus on mirrors or CI caching; otherwise, focus on compilation, tests, or build configuration.

### Official Documentation

- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
- [Apache Maven — Local Repositories](https://maven.apache.org/repositories/local.html)
- [Apache Maven — Configuring Apache Maven](https://maven.apache.org/configure.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — CLI Options Reference](https://maven.apache.org/ref/3.9.7/maven-embedder/cli.html)
- [Apache Maven Clean Plugin — Usage](https://maven.apache.org/plugins/maven-clean-plugin/usage.html)
- [Apache Maven Dependency Plugin — dependency:go-offline](https://maven.apache.org/plugins/maven-dependency-plugin/go-offline-mojo.html)
- [Apache Maven — Multiple Modules and Reactor](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven Surefire Plugin — Usage](https://maven.apache.org/surefire/maven-surefire-plugin/usage.html)
