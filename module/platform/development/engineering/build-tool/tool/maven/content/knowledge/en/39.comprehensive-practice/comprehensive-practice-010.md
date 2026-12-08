# Comparing Checksums from Two Independent Build Environments with Maven

**A build is considered byte-for-byte reproducible when identical sources, build instructions, and controlled inputs/environment produce identical artifact bytes, even when built independently.** With Java/Maven, the clearest verification is taking one exact Git commit, building on two separate machines or CI runners, publishing the **SHA-256 checksum of the JAR file itself** on each side, comparing the digests, and verifying build conditions. Two files sharing the same name, version, or program output **do not necessarily share the exact same bytes**.

This lesson is in the **Comprehensive Practice** category; it covers **Java 17 + Maven 3.9.x + JUnit 5**, configuring `project.build.outputTimestamp`, pinning plugin/dependency versions, collecting SHA-256 checksums via Linux/macOS/PowerShell and a standalone Python 3 verifier. It also distinguishes **rebuilding twice on the same machine** from a **genuinely independent rebuild**, explains mismatched checksums, inspects JAR/ZIP contents, uses Maven Artifact Plugin to compare against reference artifacts, and designs a CI gate that does not skip tests.

**Expected result:** both sides build `checksum-compare-lab-1.0.0.jar` from the exact same commit; when inputs and build tooling are properly controlled, both JARs' SHA-256 checksums **must match**. This lesson does not fabricate a 64-character digest since the real SHA can only be known after executing the build. Meanwhile, the sample Java app's output is exact and deterministic: `receipt=BOOK:450` and `verified=true`.

## 1. Three Important Terms

| Term | Meaning | Evidence |
| --- | --- | --- |
| **Deterministic build** | Same inputs and conditions produce the same output | Multiple builds yield identical bytes |
| **Reproducible build** | An independent party can rebuild the artifact byte-for-byte from the same source/build definition and controlled environment | Two independent environments, matching SHA-256, sufficient provenance |
| **Verifiable build** | A verifier confirms the referenced artifact matches the right source/build instructions | Checksum + provenance + trusted process |
| **Artifact checksum** | Digest of a specific file's bytes, e.g., JAR's SHA-256 | 64 hex chars; identical digest when bytes match |
| **Provenance** | Source and build condition data: commit, Maven/JDK, OS, plugin/dependency resolution | Metadata stored **outside** the JAR, CI attestations |
| **Bitwise identical** | Every byte at every offset is equal | `cmp` / SHA-256 / binary compare |

Do not conflate **functional equivalence** with **bitwise equality**. Two JARs differing in ZIP timestamp metadata can still run with identical behavior. Conversely, two JARs sharing the same SHA-256 indicate with extremely high probability identical bytes, yet **do not prove** the code is harmless, functionally correct, or free of vulnerabilities.

### 1.1. What Does SHA-256 Actually Verify?

SHA-256 takes a byte sequence `B` and outputs a 256-bit digest:

```text
SHA256(B) -> 256 bit -> 64 hex characters
```

If `A.jar` and `B.jar` truly have identical bytes, necessarily `SHA256(A.jar) = SHA256(B.jar)`. If hashes differ, the files definitely differ in bytes. If hashes match under trusted checksum verification, it serves as very strong evidence of byte identity, though mathematically it is not an impossibility proof against hash collisions.

SHA-256 **does not** encrypt data, authenticate who built it, or stop an attacker from replacing **both the JAR and the checksum file**. To verify release origin, combine signed checksums, artifact signatures, attestation/provenance, and trusted distribution channels.

### 1.2. Hash the JAR File, Not the Entire `target` Directory Arbitrarily

`target` holds generated classes, compiler metadata, Surefire reports, timestamps/logs, and temporary files; several parts are **not release artifacts** and are not promised to be byte-reproducible. First define the scope:

```text
Release artifact (lab):
target/checksum-compare-lab-1.0.0.jar

Other outputs needing separate policies:
target/classes/
target/test-classes/
target/surefire-reports/
target/*.buildinfo
target/*.buildcompare
build logs
SBOM/signatures/sources/javadoc JARs if published
```

When a project publishes **multiple files** (main JAR, sources JAR, javadoc JAR, POM, BOM, ZIP, OCI image...), CI must build a manifest covering **all required artifacts**, not just the main JAR. Retain reports/logs as separate evidence rather than mistaking an unstable log file's digest for JAR build reproducibility.

## 2. What Does "Two Independent Environments" Mean?

At least **two separate build executions** are needed, with increasing levels of confidence:

1. **A and B are two different directories on the same machine.** Helpful for catching absolute paths/timestamps; does not catch differing JDK/OS/username.
2. **Two clean Git checkouts on two independent CI workers/containers.** Separate filesystems, processes, Maven caches, and working directories; well suited for practicing reproducibility.
3. **Two independent machines with separate administrators/build origins.** Stronger check against hidden state/paths/usernames, provided toolchains/inputs are clearly specified.
4. **A third-party rebuilder comparing against a published artifact.** Must trust reference artifact identity, source commit/tag, and build instructions; this provides stronger software supply-chain assurance.

**Two consecutive `mvn clean package` runs on the same checkout, same local Maven repo, and same user are only a preliminary check.** The Apache Maven guide also warns that comparing a local build with an `install`ed copy does not prove third-party reproducibility because environmental leaks like username or current directory persist.

### 2.1. What Must Be Standardized at Minimum?

| Variable | Requirement for initial comparison |
| --- | --- |
| Source revision | **Exact same Git commit SHA**, unmodified checkout |
| POM/parent/BOM | Same effective model; pinned dependencies/extensions/plugins |
| Maven distribution | Same Maven version, e.g., Maven 3.9.x pinned in CI image |
| Java | Same JDK 17 toolchain; keep same vendor/build for baseline |
| Build command | Same goals/phases/profiles/`-D` flags |
| Dependency resolution | No floating version ranges/snapshots; consistent mirrors/repositories |
| Encoding | UTF-8 for Java/resources, normalized line endings |
| Archive timestamp | Fixed `project.build.outputTimestamp` or deterministic time source |
| External runtime inputs | Env vars, templates, generated sources, network, random, locale, timezone controlled |
| Output set | Same artifact path/GAV/classifier/packaging |
| Test gate | `mvn clean verify` succeeds; same test selection, no skipping |
| Build caches | Do not use opaque cache hits to pretend an independent rebuild happened |

**Not every physical factor must stay identical forever**: once the same-OS/JDK baseline passes, deliberately vary path, timezone, locale, user, OS, or JDK vendor to test robustness. Whenever a mismatch occurs, determine **which input differed** instead of blaming Maven when two build commands were actually different.

## 3. Why Can JARs Have Different Checksums Despite Identical Code?

A JAR is a **ZIP archive** containing class files, resources, and metadata. Common sources of variance include:

- **ZIP entry timestamps:** file packaging/creation time; two runners have different clocks.
- **Archive ordering:** unstable ZIP entry order if a plugin/generator relies on filesystem enumeration order.
- **Manifest metadata:** `Build-Jdk-Spec`, `Created-By`, commit/build times, arbitrary build hostnames.
- **Resource filtering:** injecting `${user.name}`, `${env.HOSTNAME}`, paths/usernames, current date, or branch names.
- **Generated code:** emitting UUIDs, timestamps, random ordering/sequences, or absolute source paths.
- **Java compiler/toolchain:** bytecode differences across major JDKs or compiler implementations/flags.
- **Newlines:** Windows CRLF vs. Unix LF inside `.properties`/`.xml`/text resources.
- **Locale/timezone:** string formatting, sorting, date generation, `Locale.getDefault()`.
- **File permissions/ZIP extra fields:** OS/plugin-dependent metadata.
- **Dependency transitivity:** dynamic versions, timestamped snapshots, changing repository metadata.
- **Signatures:** signatures containing randomness/timestamps or signed by different keys/signers; sign post-build under a separate verification policy.
- **Post-processing:** non-deterministic Shade, Assembly, minimization, obfuscation, coverage, or code generation.

A Maven build reporting `BUILD SUCCESS` only means the requested goals succeeded. It **does not** mean JAR bytes are identical between machines A and B.

### 3.1. What Does `project.build.outputTimestamp` Solve?

Apache Maven documents declaring the property:

```xml
<properties>
    <project.build.outputTimestamp>2025-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
```

Supporting Maven archive plugins use that timestamp when writing archive entries instead of the current build wall-clock time. Modern `maven-jar-plugin` versions such as **3.4.2** support this property. The value may be ISO-8601 UTC or integer seconds since epoch per plugin docs.

**Note:** the property is just one input; **it does not make code generation, custom manifest fields, JDK bytecode, sorted input order, or external timestamps deterministic on its own**. An older plugin lacking reproducible archiving support will still cause differences even with the property set.

### 3.2. What Is `SOURCE_DATE_EPOCH`?

`SOURCE_DATE_EPOCH` is a standard environment variable from the Reproducible Builds effort, representing **integer UTC seconds since 1970-01-01**, set from source/release metadata rather than current time. Several tools read it as a deterministic timestamp source.

Example:

```bash
export SOURCE_DATE_EPOCH=1735689600
```

That value corresponds to **2025-01-01T00:00:00Z**. However, do not assume every Maven plugin/JDK version reads it automatically. In this lab we **set `project.build.outputTimestamp` directly in the POM** so archive behavior is explicit on Maven 3.9.x. If an organization uses release automation, tooling can update the timestamp from the Git commit/release tag as long as the same source yields the same timestamp.

## 4. Complete Java 17 Lab Project for Deterministic JAR Creation

The project has a **main JAR, one text resource file, and 5 JUnit Jupiter test methods**. Code reads no current time, random seeds, absolute paths, hostnames, or environment variables. Maven plugin and dependency versions are pinned.

### 4.1. Directory Tree

```text
checksum-compare-lab/
├── .gitattributes
├── .gitignore
├── pom.xml
├── scripts/
│   ├── build-and-hash.sh
│   └── compare_jars.py
└── src/
    ├── main/
    │   ├── java/vn/example/repro/
    │   │   ├── PriceMath.java
    │   │   ├── Receipt.java
    │   │   └── Main.java
    │   └── resources/
    │       └── catalog.properties
    └── test/
        └── java/vn/example/repro/
            ├── PriceMathTest.java
            └── ReceiptTest.java
```

`scripts` contains two files written in full in Sections 6–7. Create them after saving the Java/POM files. The `target` directory is generated solely by Maven and ignored in Git. For a meaningful reproducibility test, all sources/scripts/POM/resources must be committed and both sides must check out the exact same commit SHA.

### 4.2. `.gitattributes`: Standardizing Line Endings

File `.gitattributes`:

```gitattributes
*.java text eol=lf
*.xml text eol=lf
*.properties text eol=lf
*.sh text eol=lf
*.py text eol=lf
*.md text eol=lf
```

Git checks out these text files with **LF** across Windows and Unix, barring custom local overrides or special file handling. This is especially crucial for `src/main/resources/catalog.properties`, whose exact resource bytes go into the JAR.

File `.gitignore`:

```gitignore
/target/
*.log
```

Never leave source resources, important generated sources, or reproducibility configs untracked outside Git and expect two checkouts to match automatically.

### 4.3. Complete `pom.xml`

File `checksum-compare-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>checksum-compare-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2025-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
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
                <configuration>
                    <release>${maven.compiler.release}</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <outputTimestamp>${project.build.outputTimestamp}</outputTimestamp>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-artifact-plugin</artifactId>
                <version>3.7.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

**Explanation:**

1. `project.build.outputTimestamp` is fixed; it does not use `new Date()` or Maven's launch time.
2. `maven-jar-plugin:3.4.2` builds JARs with deterministic timestamps, supporting the property; `outputTimestamp` is stated explicitly for ease of verification in this lesson.
3. `maven-compiler-plugin:3.13.0` uses `--release 17`, requiring Maven to run on a JDK supporting release 17.
4. `maven-resources-plugin:3.3.1` copies `catalog.properties` byte-for-byte without filtering environment variables.
5. `maven-surefire-plugin:3.5.2` runs JUnit Jupiter with `failIfNoTests=true` to prevent green builds with zero tests.
6. `maven-artifact-plugin:3.7.0` enables `artifact:check-buildplan` and `artifact:compare` when needed; merely declaring the plugin **does not run `compare` on every `verify`**, keeping the main lab build self-contained.
7. Test-only `junit-jupiter` is excluded from the main runtime JAR; Java main needs only the JDK.
8. No version ranges, `LATEST`, `RELEASE`, or floating SNAPSHOTs appear in the lab.
9. The POM does not define a Maven Wrapper on its own. Real CI should pin Maven via Maven Wrapper or a digest-pinned image; do not invent wrapper files where the lab omitted them.

**Compatibility range:** Maven 3.9.x, JDK 17+, and plugins pinned above. For easiest cross-environment verification, both hosts use **the same JDK 17 distribution/version** and same Maven version at baseline.

### 4.4. `PriceMath.java`

File `src/main/java/vn/example/repro/PriceMath.java`:

```java
package vn.example.repro;

public final class PriceMath {
    private PriceMath() {
    }

    public static long subtotal(int unitCents, int quantity) {
        if (unitCents < 0 || quantity < 0) {
            throw new IllegalArgumentException(
                    "unitCents and quantity must be nonnegative");
        }
        return (long) unitCents * quantity;
    }
}
```

The calculation widens to `long` before multiplying two non-negative `int`s; the maximum result fits well below `Long.MAX_VALUE`. The method uses no clock, locale, or random state, ensuring identical behavior across compatible JVMs.

### 4.5. `catalog.properties` (Real Resource in JAR)

File `src/main/resources/catalog.properties`:

```properties
item=book
unitPriceCents=150
quantity=3
```

The text file uses strictly ASCII and LF. Maven Resources Plugin copies the exact bytes from `src/main/resources` to `target/classes`, and Maven JAR Plugin packages them into the archive. If one host checks out CRLF and the other LF, **SHA hashes can differ despite identical Java behavior**, which is why `.gitattributes` matters in practice.

### 4.6. `Receipt.java`: Reading Resource from Classpath

File `src/main/java/vn/example/repro/Receipt.java`:

```java
package vn.example.repro;

import java.io.IOException;
import java.io.InputStream;
import java.util.Locale;
import java.util.Properties;

public final class Receipt {
    private Receipt() {
    }

    public static String line() throws IOException {
        try (InputStream in =
                     Receipt.class.getResourceAsStream("/catalog.properties")) {
            if (in == null) {
                throw new IOException("Missing catalog.properties");
            }
            Properties props = new Properties();
            props.load(in);

            String item = props.getProperty("item");
            if (item == null || item.isBlank()) {
                throw new IllegalArgumentException("Missing item");
            }
            int price = Integer.parseInt(
                    props.getProperty("unitPriceCents"));
            int quantity = Integer.parseInt(
                    props.getProperty("quantity"));

            return item.strip().toUpperCase(Locale.ROOT)
                    + ":" + PriceMath.subtotal(price, quantity);
        }
    }
}
```

`getResourceAsStream("/catalog.properties")` reads from the **classpath**, independent of Host A/B's working directory. `Locale.ROOT` removes default-locale uppercasing variance. `Properties.load(InputStream)` decodes per Java rules; pure ASCII keeps it deterministic.

### 4.7. `Main.java`: Deterministic Output

File `src/main/java/vn/example/repro/Main.java`:

```java
package vn.example.repro;

import java.io.IOException;

public final class Main {
    private Main() {
    }

    public static String output() throws IOException {
        String receipt = Receipt.line();
        return "receipt=" + receipt
                + "\nverified=" + "BOOK:450".equals(receipt);
    }

    public static void main(String[] args) throws IOException {
        System.out.println(output());
    }
}
```

After Maven packaging:

```bash
java -cp target/checksum-compare-lab-1.0.0.jar vn.example.repro.Main
```

**Exact stdout from the program**, printed as two lines:

```text
receipt=BOOK:450
verified=true
```

On Windows consoles, `System.out.println`'s trailing line separator may be CRLF; that is **console output outside the artifact**, not inside the JAR. `Main.output()` explicitly joins the two internal lines with `\n` for consistent JUnit assertions. This plain JAR sets no `Main-Class` manifest attribute, so `java -jar` will not run by default.

### 4.8. `PriceMathTest.java` — Three Tests

File `src/test/java/vn/example/repro/PriceMathTest.java`:

```java
package vn.example.repro;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceMathTest {

    @Test
    void computesSubtotal() {
        assertEquals(450L, PriceMath.subtotal(150, 3));
    }

    @Test
    void zeroQuantity() {
        assertEquals(0L, PriceMath.subtotal(150, 0));
    }

    @Test
    void rejectsNegativeInputs() {
        assertThrows(IllegalArgumentException.class,
                () -> PriceMath.subtotal(-1, 2));
        assertThrows(IllegalArgumentException.class,
                () -> PriceMath.subtotal(1, -2));
    }
}
```

There are **three** JUnit Jupiter test methods. `*Test` matches Surefire default patterns; tests verify real business behavior rather than synthetic `assertTrue(true)`.

### 4.9. `ReceiptTest.java` — Two Tests

File `src/test/java/vn/example/repro/ReceiptTest.java`:

```java
package vn.example.repro;

import java.io.IOException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReceiptTest {

    @Test
    void readsBundledResource() throws IOException {
        assertEquals("BOOK:450", Receipt.line());
    }

    @Test
    void mainOutputContract() throws IOException {
        assertEquals("receipt=BOOK:450\nverified=true",
                Main.output());
    }
}
```

Total: `PriceMathTest` 3 + `ReceiptTest` 2 = **5 JUnit methods**. Surefire reports showing `Tests run: 5, Failures: 0, Errors: 0, Skipped: 0` provide concrete proof that these test methods ran in the lab build. On their own, these tests **do not** prove both hosts yield identical checksums; you must run the SHA step.

## 5. Single-Environment Baseline Before Splitting Across Two Hosts

When first creating the source, run from root:

```bash
java -version
mvn --version
mvn -B --no-transfer-progress clean verify
java -cp target/checksum-compare-lab-1.0.0.jar vn.example.repro.Main
```

Expect Maven to pass **5 tests**, succeed, and Java stdout to match Section 4.7. `clean` wipes prior outputs; `verify` runs compile/test/package. Never add `-DskipTests` or `-Dmaven.test.skip=true` to a job intended to verify quality gates.

Inspect the artifact:

```bash
jar tf target/checksum-compare-lab-1.0.0.jar
```

Key entries:

```text
META-INF/MANIFEST.MF
catalog.properties
vn/example/repro/PriceMath.class
vn/example/repro/Receipt.class
vn/example/repro/Main.class
```

Listing order or extra entries can vary by plugin; never use a `jar tf` listing as proof of byte identity. It only confirms key components exist in the artifact.

### 5.1. A Clean Build Must First Identify Its Exact Source

When sources are committed in Git:

```bash
git rev-parse HEAD
git status --porcelain
```

`git rev-parse HEAD` prints the commit SHA, e.g., **a 40- or 64-character hex string depending on Git object format**. Never cite a fabricated example SHA as a real revision. `git status --porcelain` must be **empty** before each independent build; local edits or untracked files can alter outputs without changing the commit ID.

After creating the full lab, commit `pom.xml`, `src`, `.gitattributes`, `.gitignore`, and `scripts` in a repository you control. In real CI, both runners must check out **the exact same commit SHA announced upfront**, rather than a mutable branch name like `main` hoping it doesn't change between jobs.

## 6. Build-and-Hash Script on Each Host

To eliminate command-typing discrepancies between both sides, use **the exact same Git-tracked script**. File `scripts/build-and-hash.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

if [[ ! -f pom.xml ]]; then
  echo "ERROR: run at repository root" >&2
  exit 2
fi
if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "ERROR: source must be a Git checkout" >&2
  exit 2
fi
if [[ -n "$(git status --porcelain)" ]]; then
  echo "ERROR: checkout must be clean before build" >&2
  exit 2
fi

commit="$(git rev-parse HEAD)"
artifact="checksum-compare-lab-1.0.0.jar"
evidence_dir="${EVIDENCE_DIR:-../checksum-evidence}"

mvn -B --no-transfer-progress clean verify

if [[ ! -s "target/$artifact" ]]; then
  echo "ERROR: expected artifact missing/empty" >&2
  exit 2
fi

mkdir -p "$evidence_dir"
cp "target/$artifact" "$evidence_dir/$artifact"
printf '%s\n' "$commit" > "$evidence_dir/commit.txt"
java -version > "$evidence_dir/java-version.txt" 2>&1
mvn --version > "$evidence_dir/maven-version.txt"

(
  cd "$evidence_dir"
  sha256sum "$artifact" > SHA256SUMS
  sha256sum -c SHA256SUMS
)

echo "Commit: $commit"
echo "Evidence directory: $evidence_dir"
```

**Script requirements:** Bash, Git, Maven 3.9.x, JDK 17, GNU `sha256sum` (Linux; macOS may need GNU coreutils or switching to `shasum -a 256`), and a clean repository. `EVIDENCE_DIR` defaults **outside the repository root** to avoid dirtying the checkout; set an absolute, runner-specific path. The script copies **the artifact bytes** and generates `SHA256SUMS` in the same evidence directory so `sha256sum -c` verifies immediately.

Resulting evidence layout after running:

```text
checksum-evidence/
├── checksum-compare-lab-1.0.0.jar
├── SHA256SUMS
├── commit.txt
├── java-version.txt
└── maven-version.txt
```

This is **sidecar evidence** that must not be embedded inside the JAR. Embedding `java-version.txt` or build times inside the archive would make two machines produce different JARs from identical sources.

### 6.1. Why Enforce `git status --porcelain`?

`git rev-parse HEAD` alone does not prove the working tree matches the commit, because sources could have uncommitted edits or untracked resources read by generators. The script **fails** if the Git checkout is dirty at startup. This check does not replace checking external inputs, yet it eliminates a common source of mismatches.

`.gitignore` ignores `target/` so build outputs do not dirty the working tree. Placing evidence outside the repo lets you re-run on clean checkouts without dropping `SHA256SUMS` inside a tracked folder. If your team doesn't use Git, substitute an equivalent signed source archive digest/provenance, defining the source explicitly.

### 6.2. Host A Execution

On **Host A or CI Runner A**, check out the agreed immutable commit with Git, confirm `git status --porcelain` is empty, then run:

```bash
export EVIDENCE_DIR="$HOME/repro-evidence-host-a"
bash scripts/build-and-hash.sh
```

The evidence bundle is written to `$HOME/repro-evidence-host-a`. Retain `commit.txt`, `java-version.txt`, `maven-version.txt`, `SHA256SUMS`, and the JAR as CI artifacts **linked to the job/build ID**. Never publish a hand-typed hash without its matching artifact.

### 6.3. Host B Execution

On **Host B or CI Runner B**, repeat:

```bash
export EVIDENCE_DIR="$HOME/repro-evidence-host-b"
bash scripts/build-and-hash.sh
```

Both hosts **must never share `target/`** or a Docker volume holding the other host's build outputs. Each side runs `mvn clean verify` itself rather than downloading Host A's JAR and re-hashing it under Host B's name. Each runner can use its own local Maven dependency cache; for stronger verification, use isolated Maven repositories and pinned released dependencies.

**Practice responsibility note:** these commands **assume the source repository is cloned on each host**. No fake Git remote URL is invented here. With GitHub/GitLab/any CI, the orchestrator checks out the exact commit before invoking the script.

### 6.4. What If You Only Have One Machine?

You can make two clean clones in two separate folders, each with its own `target`, and run the script with distinct `EVIDENCE_DIR` paths. This is a **preliminary exercise**, useful for catching some path/directory dependencies; it is not yet full proof that an independent party managing its own environment can rebuild it.

To test differing user/path/timezone while keeping Java/JDK aligned, use two digest-pinned sandbox containers/VMs with separate JAR/artifact repositories. Never create the illusion of an "independent build" by re-hashing a JAR from an existing `target`.

## 7. Comparing via `SHA256SUMS` on Linux/macOS

Transfer both evidence packages to a comparison host (the **verifier**) over a trusted channel, preserving filenames and provenance. Layout:

```text
verifier/
├── host-a/
│   ├── checksum-compare-lab-1.0.0.jar
│   ├── SHA256SUMS
│   ├── commit.txt
│   ├── java-version.txt
│   └── maven-version.txt
└── host-b/
    ├── checksum-compare-lab-1.0.0.jar
    ├── SHA256SUMS
    ├── commit.txt
    ├── java-version.txt
    └── maven-version.txt
```

From `verifier`:

```bash
(cd host-a && sha256sum -c SHA256SUMS)
(cd host-b && sha256sum -c SHA256SUMS)

cmp -s host-a/commit.txt host-b/commit.txt
diff -u host-a/SHA256SUMS host-b/SHA256SUMS

cmp -s \
  host-a/checksum-compare-lab-1.0.0.jar \
  host-b/checksum-compare-lab-1.0.0.jar

echo "Both JAR files are byte-identical."
```

This is a **practice command sequence**; in a CI shell with `set -e` or `set -eu`, a non-zero `cmp`/`diff` fails the job before reaching the final `echo`. When pasting into an interactive shell without `set -e`, the terminal may still execute the last line even if `cmp` failed earlier; **never treat the final `echo` as a quality gate**. Proper scripts use `set -eu`, `if` blocks, or explicit exit-status checks.

### 7.1. A Verifier Shell Script That Actually Fails

Example `verify-both.sh` stored outside both artifacts:

```bash
#!/usr/bin/env sh
set -eu

(
  cd host-a
  sha256sum -c SHA256SUMS
)
(
  cd host-b
  sha256sum -c SHA256SUMS
)

cmp host-a/commit.txt host-b/commit.txt
cmp host-a/SHA256SUMS host-b/SHA256SUMS
cmp host-a/checksum-compare-lab-1.0.0.jar \
    host-b/checksum-compare-lab-1.0.0.jar

echo "PASS: same commit, matching SHA-256, identical JAR bytes"
```

If any `cmp` detects a mismatch or missing file, `set -e` exits non-zero. `sha256sum -c` checks each artifact against its received manifest; `cmp SHA256SUMS` checks both sides reported the same digest; `cmp` on the JARs verifies the actual bytes match, not just checksum text.

For a stronger provenance gate, compare `maven-version.txt` and `java-version.txt` strictly at baseline. When deliberately testing differing OSes/vendors, do not demand identical metadata unconditionally, yet **record and review the differences**.

### 7.2. When You Only Have Checksums Without JAR B Yet

You can compare digest text via:

```bash
diff -u host-a/SHA256SUMS host-b/SHA256SUMS
```

If identical, this shows **both sides published matching checksums**, though the verifier has not yet recomputed digests from both files' bytes. Download both JARs and run `sha256sum -c` inside their evidence folders. Never trust a checksum that could have been altered over an unauthenticated channel.

### 7.3. Does `SHA256SUMS` Always Match Textually?

`sha256sum` typically outputs lines formatted as:

```text
<64_hex_chars>  checksum-compare-lab-1.0.0.jar
```

That line is a **format description, not a real digest**. Host A and B's `SHA256SUMS` must use **the same basename** for textual comparison to work. If one side hashes an absolute path and the other a relative path, the manifest text differs even when JAR bytes match; compare the digest column alone or normalize filenames as our script does.

## 8. Comparing on Windows PowerShell

If Host A/B use Windows, PowerShell provides `Get-FileHash`:

```powershell
$jar = "target\checksum-compare-lab-1.0.0.jar"
$hash = (Get-FileHash -LiteralPath $jar -Algorithm SHA256).Hash
"SHA256=$hash"
```

`Get-FileHash` returns a hex digest usually in **uppercase**. Unix `sha256sum` outputs lowercase. **Compare digests case-insensitively** across tools; never claim bytes differ because hex casing differs.

A PowerShell verifier comparing two copied JARs:

```powershell
$a = "host-a\checksum-compare-lab-1.0.0.jar"
$b = "host-b\checksum-compare-lab-1.0.0.jar"

$ha = (Get-FileHash -LiteralPath $a -Algorithm SHA256).Hash
$hb = (Get-FileHash -LiteralPath $b -Algorithm SHA256).Hash

if (-not ($ha -ceq $hb)) {
    throw "FAIL: artifact SHA-256 differs"
}
Write-Output "PASS: two JAR SHA-256 digests match"
```

Because both digests come from the same cmdlet, casing matches and `-ceq` works. When comparing Windows hashes against Unix hash text, normalize with `ToLowerInvariant()` or compare case-insensitively. Always check `commit.txt`/toolchains before calling it an independent reproducible build.

**Watch PowerShell exits:** `throw` fails the script/job; `Write-Output` alone is not proof of pass/fail if an earlier hash call threw a swallowed exception. Enforce strict CI PowerShell error handling per platform and never swallow exceptions.

## 9. Python 3 Verifier: Independent of `sha256sum`

File `scripts/compare_jars.py` uses only the standard library and accepts **two paths to independently built JARs**:

```python
#!/usr/bin/env python3
import hashlib
import sys
from pathlib import Path

ARTIFACT = "checksum-compare-lab-1.0.0.jar"

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            block = f.read(1024 * 1024)
            if not block:
                break
            h.update(block)
    return h.hexdigest()

def resolve_file(argument: str) -> Path:
    p = Path(argument)
    if p.is_dir():
        p = p / ARTIFACT
    if not p.is_file():
        raise SystemExit(f"ERROR: missing artifact: {p}")
    return p

def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: compare_jars.py HOST_A_JAR HOST_B_JAR",
              file=sys.stderr)
        return 2

    a = resolve_file(sys.argv[1])
    b = resolve_file(sys.argv[2])
    hash_a = sha256(a)
    hash_b = sha256(b)
    size_a = a.stat().st_size
    size_b = b.stat().st_size

    print(f"A size={size_a} sha256={hash_a}")
    print(f"B size={size_b} sha256={hash_b}")

    if size_a != size_b or hash_a != hash_b:
        print("FAIL: artifacts are not byte-identical")
        return 1
    print("PASS: matching SHA-256 and file size")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
```

Example run from `verifier`:

```bash
python3 scripts/compare_jars.py \
  host-a/checksum-compare-lab-1.0.0.jar \
  host-b/checksum-compare-lab-1.0.0.jar
```

**Final output when equal** (the preceding two size/hash lines vary with the real artifact):

```text
PASS: matching SHA-256 and file size
```

On mismatch, the script prints `FAIL: artifacts are not byte-identical` and exits **1**; on missing arguments or missing files, it exits **2**. Run this as a standalone verifier, **not as a Java unit test**, and never embed its hash output inside the JAR itself.

Because it hashes real bytes directly, it runs cleanly on Windows, macOS, and Linux wherever Python 3 is installed. However, the script does not check commit/JDK itself, so still compare `commit.txt`/provenance before claiming cross-environment reproducibility.

## 10. Positive Control: Full Two-Environment Procedure

The goal of the positive control is proving **when inputs are locked, SHA checksums match**. Never use fake measurements or digests; perform it for real:

1. Commit POM, Java sources, resources, tests, scripts, and `.gitattributes`.
2. Pass the exact Git commit SHA into CI job parameters or a signed release source manifest.
3. Host A and B check out **the exact same commit SHA**, ensuring clean working trees.
4. Each host confirms Maven/JDK versions, active profiles, and dependency mirrors.
5. Each host runs `scripts/build-and-hash.sh` from its own checkout root.
6. Collect both evidence folders; do not let A fetch B's JAR before both builds finish.
7. Verifier checks each `SHA256SUMS` against its JAR, compares `commit.txt`, then compares both JARs via Python or `cmp`.
8. If all pass, record `REPRODUCIBLE=PASS` for **that artifact/version/commit/toolchain matrix**.
9. Attach CI evidence: Maven/JDK metadata, exact commit, file size, hashes, job IDs, and test reports.
10. If different, record `REPRODUCIBLE=FAIL` and begin diffing rather than picking a "nicer" digest.

**Do not promise two JARs will match across every OS and JDK vendor.** Expected outcomes rely on pinned POM/plugin versions and controlled environments, and must be measured empirically. Deliberate environmental changes are follow-up experiments after establishing the baseline.

### 10.1. Testing That Paths and Usernames Do Not Leak into the JAR

To test robustness, build the same commit inside two very differently named directories:

```text
Host A: /home/builder-a/work/checksum-compare-lab/
Host B: /opt/ci/sandbox/very-different-path/checksum-compare-lab/
```

These are **illustrative path layouts**, not required paths. If JAR SHAs differ, inspect generated resources, manifest, and classfiles for leaked absolute paths, usernames, or working directories. Do not rename Host B's directory to "match" Host A and treat that as strong independent proof.

## 11. Negative Control: Intentionally Differing Artifacts and Ensuring the Gate Catches Them

A good exercise needs a **negative control**: proving the gate fails when bytes change, even if Java runtime output wouldn't necessarily change.

### 11.1. Modifying Resource Content

On an **experimental copy/branch** of Host B, change:

```properties
item=book
unitPriceCents=150
quantity=4
```

`mvn clean verify` will then fail `ReceiptTest` because it expects `BOOK:450`, showing the test gate caught the behavioral change. Even if tests were skipped, the JAR would differ because `catalog.properties` bytes changed; a SHA mismatch is guaranteed.

**Revert** the edit before testing "same commit" again. When Host A and B sources differ, a mismatch **does not prove non-determinism**; it merely confirms different inputs yield different outputs.

### 11.2. Testing the Checksum Gate Without Editing Source

Copy an artifact into `verifier` and flip **one byte** on the disposable copy (only in the test folder, never on a release JAR). Example Python snippet run **on the `host-b` copy**:

```python
from pathlib import Path

p = Path("host-b/checksum-compare-lab-1.0.0.jar")
data = bytearray(p.read_bytes())
if not data:
    raise SystemExit("JAR is empty")
data[-1] ^= 1
p.write_bytes(data)
```

After modification, Host B's `sha256sum -c` and `compare_jars.py` must report **FAIL**. This tests the **integrity/checksum verifier**, not a valid Maven build: mutating a JAR post-build can corrupt the ZIP. Always use a **disposable copy**, never real artifacts or signed evidence.

### 11.3. Deliberately Testing Timestamp Issues

Temporarily remove `project.build.outputTimestamp` on an experimental branch and build twice at different times. If the plugin uses live ZIP entry timestamps, hashes will differ; **though do not assert that blindly**, as a Maven/JAR plugin version may supply another default reproducible timestamp. Measure against a known baseline, inspect `jar tvf`, and record actual differences.

## 12. When Checksums Do Not Match: Which Layer to Diagnose?

Split any mismatch into layers:

```text
SHA(A.jar) != SHA(B.jar)
        |
        +--> Different source revision? Dirty/untracked inputs?
        |
        +--> Different POM/parent/BOM/dependency/plugin versions?
        |
        +--> Different JDK/Maven/OS/env/locale/timezone?
        |
        +--> Different archive ZIP entry timestamps/order/metadata?
        |
        +--> Different classfiles (compiler, generated code, debug paths)?
        |
        +--> Different resources (CRLF/LF, filtering, env substitution)?
        |
        +--> Different shading/repackaging/signing/tooling?
        |
        +--> Artifact modified post-build or wrong classifier picked?
```

**Do not blame timestamps immediately.** Inspect evidence and file sizes first, then open the archive. Only when two builds share **the exact same commit and controlled inputs** yet still differ do you have evidence of a non-deterministic build pipeline to investigate.

### 12.1. Comparing Files, Sizes, and Archive Entries

```bash
ls -l host-a/checksum-compare-lab-1.0.0.jar \
      host-b/checksum-compare-lab-1.0.0.jar

jar tf host-a/checksum-compare-lab-1.0.0.jar > jar-a.list
jar tf host-b/checksum-compare-lab-1.0.0.jar > jar-b.list
diff -u jar-a.list jar-b.list

unzip -l host-a/checksum-compare-lab-1.0.0.jar > jar-a.ziplist
unzip -l host-b/checksum-compare-lab-1.0.0.jar > jar-b.ziplist
diff -u jar-a.ziplist jar-b.ziplist
```

`jar tf` lists entry names; `unzip -l` shows sizes/timestamps as formatted by the tool. These narrow things down, **without catching every difference**: two archives with matching filenames and timestamps can still differ in bytecode, compressed streams, file modes, or ZIP extra fields, yielding different hashes.

### 12.2. Comparing Actual Manifest and Resource

```bash
unzip -p host-a/checksum-compare-lab-1.0.0.jar \
  META-INF/MANIFEST.MF > manifest-a.txt
unzip -p host-b/checksum-compare-lab-1.0.0.jar \
  META-INF/MANIFEST.MF > manifest-b.txt
diff -u manifest-a.txt manifest-b.txt

unzip -p host-a/checksum-compare-lab-1.0.0.jar \
  catalog.properties > resource-a.properties
unzip -p host-b/checksum-compare-lab-1.0.0.jar \
  catalog.properties > resource-b.properties
diff -u resource-a.properties resource-b.properties
```

If manifests differ, check `Build-Jdk-Spec`, `Created-By`, and custom build time/user/commit headers. If resources differ only in CRLF/LF, fix source normalization/filtering. Never hand-edit a JAR and re-sign it; fix the POM/plugin/source so the build emits deterministic bytes natively.

### 12.3. Using `diffoscope` for Subtle Differences

If `diffoscope` is available:

```bash
diffoscope \
  host-a/checksum-compare-lab-1.0.0.jar \
  host-b/checksum-compare-lab-1.0.0.jar
```

`diffoscope` inspects deep inside ZIP members, manifests, and classfiles to pinpoint differences. It may require auxiliary tools/decompilers and produce lengthy output. This lesson provides no fake `diffoscope` output; inspect real output directly. Avoid exposing internal paths or secrets in public logs.

### 12.4. When `.class` Files Differ Despite Identical Source

Compare `javac -version` and Maven Compiler Plugin flags. `--release 17` constrains target bytecode and public APIs, yet **does not guarantee byte-identical bytecode across different major JDKs** or compiler implementations. For a passing baseline, keep the exact same JDK distribution/vendor/build and vary only one factor per experiment.

### 12.5. When Archive Metadata Differs

Maven JAR Plugin and shared archivers must be versions supporting reproducible mode. Check the effective `project.build.outputTimestamp`, whether other packaging plugins (Shade, Assembly, Spring Boot repackage...) write their own timestamps, and whether input ordering is sorted or filesystem-dependent. Do not rely on `zip -X` post-packaging as a sole fix, because post-processing breaks manifests/signatures or bypasses pipeline verification.

## 13. Maven Artifact Plugin: Official Check Alongside SHA-256

Apache provides **Maven Artifact Plugin** to diagnose Reproducible Builds. Three key goals:

- `artifact:check-buildplan`: checks the buildplan for plugins with known reproducibility issues.
- `artifact:compare`: compares current build outputs (post-`package`) against an `install`ed reference or a remote repository artifact; writes `.buildcompare`.
- `artifact:describe-build-output`: describes build outputs (experimental), run at the reactor root via CLI when needed.

Artifact Plugin **does not replace two-environment SHA-256 evidence**. It helps identify plugin upgrade paths and compare against reference artifacts. `artifact:buildinfo` is deprecated; do not base new runbooks on its internal format.

### 13.1. Checking Plugin Readiness

From the lab project:

```bash
mvn -B \
  org.apache.maven.plugins:maven-artifact-plugin:3.7.0:check-buildplan
```

If the goal flags a plugin lacking reproducible builds support, look up the recommended plugin version, upgrade carefully, and re-verify artifact bytes. "No known issues" **does not prove** SHAs match; you must still perform a rebuild.

### 13.2. Comparing Against a Local Reference on the Same Machine

This is a **preliminary check** (not an independent two-host proof):

```bash
mvn -B clean install

mvn -B clean verify \
  org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
```

The first run `install`s the reference artifact into the local Maven repo. The second run `verify` builds the current artifact without overwriting the reference. `artifact:compare` compares against the local repo reference and writes `.buildcompare` under `target`. Per Maven Artifact Plugin 3.7.0, `compare.fail` **defaults to true**, failing the build on diff; the goal is **not marked thread-safe**, so avoid combining it with `-T` by default.

When comparing against a **reference deployed** to another repository, pass `-Dreference.repo` per plugin docs as a repository ID or URL; that repository must already contain the artifact GAV/version. Never run an unpublished lab with `-Dreference.repo=central` and treat a 404 as a reproducibility bug.

### 13.3. Comparing Artifacts Against a Real Remote Reference

In a release pipeline, Host A can publish a release candidate to an **immutable staging repository** with GAV/version, checksums, and metadata. Host B independently checks out the same source, builds, and runs `artifact:compare` with `reference.repo` pointing to that repository ID/URL (with credentials via settings).

**Do not put fake organization repository URLs into runnable lab commands.** Official parameter syntax forms:

```text
-Dreference.repo=central
-Dreference.repo=<repository-id>
-Dreference.repo=<repository-url>
-Dreference.repo=<repository-id>::<repository-url>
```

Lines with angle brackets **describe parameter forms only**, not literal commands. Goal docs also describe `compare.fail`, `compare.aggregate.only`, `buildinfo.skipModules`, `buildinfo.ignoreJavadoc`, and `diagnose`. Never set `compare.fail=false` to hide mismatches in a quality gate.

### 13.4. `compare` vs. SHA Manifest

| Aspect | `SHA256SUMS` + byte compare | Maven Artifact Plugin `compare` |
| --- | --- | --- |
| What is compared | Bytes of specific files you choose | Maven project output artifacts/references per goal |
| Depends on Maven | Not needed on verifier | Yes; runs inside Maven project |
| Reference origin | Two files collected from hosts | Locally installed or remote repository |
| Output | SHA text, exit code, file size | Maven log and `.buildcompare` |
| Multi-module | Needs per-artifact/module manifest | Supports aggregate/module config |
| Proves independence? | Only if both JARs were built independently | Only if reference came from a trusted independent build |
| Explains mismatch | Needs ZIP/`diffoscope` | Goal provides summary/diagnostics |

Use **both** when building release assurance: standalone SHA evidence provides a simple contract, while Artifact Plugin gives Maven-specific diagnostics and comparison against reference releases.

## 14. Checksums, Signatures, and Provenance in the Software Supply Chain

A `SHA256SUMS` file can be altered alongside a JAR; a checksum only verifies **consistency** against a known digest. For high-assurance releases:

1. Choose an immutable Git commit/tag (signed tag per policy).
2. Pin Maven Wrapper/JDK image and dependency/plugin versions.
3. Build independently on two trusted runners or with a third-party rebuilder.
4. Attach the **artifact digest** and source/build command metadata.
5. Sign the checksums/attestation or sign the artifact with Sigstore/GPG per release workflow.
6. Verify signatures using trusted keys/identities before trusting digests.
7. Compare artifact bytes; fail release on mismatch.
8. Record an audit trail of CI jobs, OS/toolchains, input sets, and validators.

**Matching digests do not mean the artifact is safe**; both A and B could reproducibly build source containing a bug or malware. Reproducibility strengthens confidence in the source↔binary link; it never replaces code review, SAST, dependency scanning, or integration tests.

### 14.1. Avoid Embedding Dynamic Evidence Inside the JAR

If CI generates after build:

```text
build-id.txt
runner-hostname.txt
current-time.txt
sha256-of-current-jar.txt
```

and puts them inside the JAR, you introduce circularity or non-determinism. In particular, **a JAR cannot simply embed the SHA-256 of itself** while remaining an invariant checksum. Store evidence outside the artifact (sidecars) or use a dedicated provenance/signing system.

### 14.2. Matching Artifact Names Are Not Enough

`checksum-compare-lab-1.0.0.jar` on A and B might share a filename while coming from different commits or Maven profiles. Verifiers must therefore check:

- Maven GAV: `vn.example:checksum-compare-lab:1.0.0:jar`.
- Matching commit SHA.
- Clean repo / no untracked state verified.
- Compiler/JDK/Maven/plugin versions.
- Command, profiles, and test flags.
- Test count executed and passed.
- File bytes + digest, not filename alone.

## 15. Multi-Module and Attached Artifacts

In a reactor:

```text
root/
├── pom.xml       # packaging pom
├── core/target/core-1.0.0.jar
├── app/target/app-1.0.0.jar
└── docs/target/docs-1.0.0.jar
```

Do not hash only `app` and declare "the whole reactor is reproducible." A build can emit:

- Parent POM effective/published POM.
- Binary JAR per module.
- Sources JAR / Javadoc JAR (attached artifacts).
- Shaded/assembly ZIP/TAR, boot executable JARs.
- Maven metadata, BOMs, generated sources, SBOMs, or native binaries.
- Post-build signatures and checksum sidecars.

With a defined release scope, build a **manifest sorted by artifact coordinates/classifier/filename** and compute each file's digest. Sorting inputs keeps manifests deterministic; when using `find`/`sort`, set `LC_ALL=C` as needed. A `pom`-packaged module emitting no JAR is not an error for lacking `target/*.jar`; policy defines each artifact type.

### 15.1. Why Hashing All `target/*.jar` Is Sometimes Wrong

`target` may hold Shade's `original-...jar`, test-jars, sources/javadoc, and temporary JARs. Blindly globbing `target/*.jar` without understanding classifiers risks:

- Comparing artifacts that aren't published.
- Missing attached artifacts in other directories.
- Picking a pre-repackage JAR instead of the final artifact.
- Mixing outputs from prior builds if `clean` wasn't run.

Solution: derive the artifact set from the Maven release/publishing plan, or list explicit paths with stable GAVs/classifiers. This lab intentionally builds **one main JAR** so basic verification stays clear.

## 16. CI Pipeline: Two Separate Build Jobs, Third Job Checks SHA

A general workflow:

```text
Immutable Git commit
      |
      +--> Job A: Linux runner A / JDK 17 / Maven 3.9
      |       clean verify -> JAR_A + SHA256SUMS_A + provenance_A
      |
      +--> Job B: Linux runner B / JDK 17 / Maven 3.9
              clean verify -> JAR_B + SHA256SUMS_B + provenance_B
                        |
                        v
                 Verifier job
                 check exact commit
                 check JDK/Maven matrix
                 verify each SHA256SUMS against JAR
                 compare SHA256SUMS / bytes
                        |
          +-------------+-------------+
          |                           |
      SAME SHA                    DIFFERENT SHA
          |                           |
      gate PASS                 gate FAIL + diffoscope
          |                           |
     eligible for later QA      block release, investigate
```

CI providers differ in artifact upload/download syntax, runner isolation, and job dependencies. The diagram does not imply every CI system isolates jobs by default. **Explicitly configure** each runner to check out source independently, never share `target`, and never reuse one job's build output as an "independent artifact."

### 16.1. Shell Fragment for Each Build Job

```bash
#!/usr/bin/env sh
set -eu

java -version
mvn --version

mvn -B --no-transfer-progress clean verify
test -s target/checksum-compare-lab-1.0.0.jar

sha256sum target/checksum-compare-lab-1.0.0.jar
```

This is a **CI job fragment after checkout**, not a replacement for the full evidence script in Section 6. Release pipelines should also preserve Surefire reports on failure, check Maven's exit code, and block `-DskipTests`. The verifier job must depend on **both build jobs succeeding**, never running if only job A passed.

### 16.2. Using Maven Wrapper in Its Proper Role

If the repository has a Maven Wrapper:

```bash
./mvnw -B --no-transfer-progress clean verify
```

The Wrapper pins the Maven distribution, **without installing or pinning the JDK distribution**. When using the Wrapper in CI, both build script and policy must invoke it consistently; never let Host A run system `mvn` while Host B runs `./mvnw` unless versions are explicitly matched.

### 16.3. Do Dependency/Mirror Caches Break Independence?

A Maven local repository cache holds downloaded dependencies/plugins; reusing **released, immutable artifact bytes** does not violate independent-build logic. However, if two jobs share **`target/`** or download **JAR_A as the output instead of compiling**, it is no longer an independent rebuild. When dependency versions are mutable/compromised or SNAPSHOTs drift between jobs, caches undermine trust; pin versions and artifact origins, use mirrors enforcing checksums/signatures, and consider isolated repositories for strict independent challenges.

### 16.4. Quotas/Resources: No Need to Force Parallel Execution

The two build jobs can run concurrently or sequentially. "Independent" refers to **build origin/isolation**, not simultaneous CPU execution. Concurrency optimizations must never break reproducibility or create file contention. Across a build matrix, verify OS/JDK/command per job configuration.

## 17. Common Diagnostic Errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Two JARs share name yet have different SHAs | Name doesn't prove bytes | Check commit, source, POM, digest, archive diff |
| SHA differs solely due to build time | ZIP entry timestamps | `project.build.outputTimestamp`, plugin versions |
| SHA differs between Windows and Linux | CRLF/LF resources, OS metadata | `.gitattributes`, resource encoding/packaging |
| SHA differs between JDK 17 and JDK 21 | Bytecode/manifest/toolchain | Keep same JDK at baseline |
| SHA differs across usernames/paths | Generated code/resources embed absolute paths | Remove env leakage, normalize paths |
| SHA differs after version range resolution | Dependency drift | Pin versions/BOM/plugin repos |
| Builds A and B pass, 0 tests | Skip flags, wrong Surefire discovery | XML test gate, `failIfNoTests`, `clean verify` |
| Maven Artifact Plugin reports 404 reference | GAV/version absent in reference repo | Publish staging immutably or run local preliminary check |
| `artifact:compare` reports mismatch | Different artifact bytes or artifact set | Read `.buildcompare` and `diffoscope` |
| `artifact:compare` + `-T` warning | Goal not marked thread-safe | Run `compare` sequentially |
| SHA text differs in letter case | PowerShell uppercase, `sha256sum` lowercase | Normalize to lowercase |
| SHA manifest differs due to absolute path | Same bytes hashed with different path labels | Use stable basenames |
| Verifier only compares checksum text | Attacker could alter both JAR and manifest | Verify bytes and signed provenance |
| Two builds share `target` | Not genuinely independent | Isolated checkouts and output dirs |
| Negative test edits source and JAR hash changes | Inputs changed, not non-determinism | Revert and compare same commit |
| Same filenames inside JAR yet different digests | Content/metadata/compression/order differ | Diff manifest/resource/class/ZIP |
| JARs match yet app test fails | Hash identity doesn't prove correctness | Run tests and quality gates independently |
| Hashing `target` directory | Logs/reports/timestamps differ | Hash final artifacts per release inventory |
| SHAs match yet versions differ | Accidental match or mismatched provenance | Never ignore mismatched source/build identity |

## 18. Repeatable Diagnostic Workflow

1. Record both full file digests and byte sizes without truncating digests.
2. Check `git rev-parse HEAD`, `git status --porcelain`, and source checkout identity on A/B.
3. Check Java/Maven versions, `JAVA_HOME`, Maven Wrapper, profiles, and env flags.
4. Check POM, parent, BOM, plugin/dependency versions, and Maven repositories.
5. Confirm both ran `mvn -B clean verify` and Surefire tests passed.
6. Check effective `project.build.outputTimestamp` and plugin support.
7. Diff `jar tf` entries, `unzip -l` metadata, and `MANIFEST.MF`.
8. Compare resource bytes, line endings, and generated resources.
9. Compare `.class` files/bytecode if ZIP entries look identical yet hashes differ.
10. Run `diffoscope` for archive-level diagnostics.
11. Run Maven Artifact Plugin `check-buildplan` to spot plugins with known reproducibility issues.
12. Run `artifact:compare` against a trusted reference (local preliminary or remote independent reference).
13. Fix source/POM/build toolchain; never patch binaries post-build to mask mismatches.
14. Rebuild from clean source on **both environments**.
15. Save manifests/provenance from both runs and their exit codes.
16. Mark PASS only when source identity, tests, artifact inventory, and SHA equality are all confirmed.

## 19. Exercises and Answers

**Q1.** Two builds print identical stdout `receipt=BOOK:450`; does that prove the JARs are identical?

**Answer:** No. Equivalent Java runtime behavior does not guarantee identical ZIP entry timestamps, manifests, or archive bytes.

**Q2.** Why are two builds on the same machine not a strong independent rebuild?

**Answer:** They share username, paths, JDK, Maven repo, caches, and hidden state; a separate environment or third party is needed.

**Q3.** What do differing SHA-256 checksums for the same filename indicate?

**Answer:** The file bytes definitely differ (assuming digests were computed properly), though the cause could be differing sources/environments or non-deterministic outputs.

**Q4.** Does `project.build.outputTimestamp` eliminate all non-determinism?

**Answer:** No. It makes supporting archive plugins use a fixed timestamp; it does not fix randomness, differing JDKs, generated sources, dependency drift, or unsupported plugins.

**Q5.** Why verify identical Git commit SHA and clean working trees?

**Answer:** If inputs differ, a checksum mismatch is expected and cannot be called a reproducibility failure.

**Q6.** Host A uses JDK 17 and Host B uses JDK 21. Is a SHA mismatch surprising?

**Answer:** No. Different major Java versions can emit different bytecode/manifests. Pin the same compiler toolchain for baseline.

**Q7.** `sha256sum` and `Get-FileHash` print different hex casing; do bytes differ?

**Answer:** No. Identical digest bytes can be formatted uppercase or lowercase. Normalize casing before comparing.

**Q8.** Why accompany the JAR with `SHA256SUMS`?

**Answer:** So the verifier recomputes the digest from real file bytes. A SHA string pasted in a log or email does not verify a specific file.

**Q9.** When two files have matching checksums, does that prove the source is trustworthy?

**Answer:** No. You still need verified source commits, provenance/signatures, and publisher trust; a checksum is not a signature.

**Q10.** Can Maven Artifact Plugin `artifact:compare` replace a two-host proof?

**Answer:** Not automatically. It compares against reference artifacts; if the reference is a local `install` on the same machine, independence is not yet proven.

**Q11.** Is `mvn -T 4 ... artifact:compare` safe by default?

**Answer:** Not recommended; Artifact Plugin's `compare` goal is not marked thread-safe. Run comparisons sequentially.

**Q12.** When JAR hashes differ, should you manually patch ZIP timestamps post-build to PASS?

**Answer:** No. Fix build config/plugins so the build emits deterministic artifacts natively, and re-verify from source.

**Q13.** A multi-module build emits 5 JARs and you hash only 1 JAR; have you proven the full reactor reproducible?

**Answer:** Not yet. You need an inventory and manifest covering every actually published artifact.

**Q14.** Must signatures generated post-build be byte-identical between signers A and B?

**Answer:** No. Signatures embed entropy, timestamps, and signer identity; policies verify binary reproducibility pre-signing and handle signatures separately.

**Q15.** Two CI jobs download the same JAR compiled by one job and re-hash it; are those independent builds?

**Answer:** No. That is checking integrity twice on **one** artifact, not two independent rebuilds from source.

## 20. Practice Acceptance Checklist

- [ ] Java 17 project has POM, Java sources, tests, resources, and scripts committed.
- [ ] `project.build.outputTimestamp` has a stable value supported by JAR Plugin.
- [ ] Compiler, Resources, JAR, Surefire, and Artifact Plugin versions are pinned.
- [ ] Exact same immutable Git commit on Host A and B; working trees clean.
- [ ] Two machines/CI runners have independent filesystems and `target` dirs.
- [ ] Identical Maven/JDK distribution/versions and build command at baseline.
- [ ] No dependency version ranges, floating SNAPSHOTs, or unverified hidden inputs.
- [ ] Text resources use LF per `.gitattributes` and UTF-8 policy.
- [ ] `mvn -B clean verify` passes on both hosts with **5 JUnit tests executed**.
- [ ] Main JAR exists; Java `main` prints `receipt=BOOK:450` and `verified=true`.
- [ ] Each host exports JAR, `SHA256SUMS`, Git commit, and toolchain provenance.
- [ ] Verifier runs `sha256sum -c` on **both** evidence packages.
- [ ] Verifier confirms exact commit and artifact GAV/filename.
- [ ] SHA-256 digests match and (when both JARs are present) byte compare matches.
- [ ] Negative control flipping one byte on a copied JAR makes the gate FAIL.
- [ ] `artifact:check-buildplan` and `artifact:compare` used when diagnostics/reference comparison are needed.
- [ ] On mismatch, retain evidence and diff ZIP/manifest/resources/classfiles; never patch binaries post-build.
- [ ] Multi-module/release artifacts have separate inventories and manifests covering full outputs.
- [ ] SHA manifests/provenance are stored as sidecars, avoiding embedding dynamic data inside JARs.
- [ ] Release gate passes only when source, tests, provenance, and artifact hashes all satisfy policy.

## 21. Official Documentation

- [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html)
- [Apache Maven Artifact Plugin — Goals](https://maven.apache.org/plugins/maven-artifact-plugin/plugin-info.html)
- [Apache Maven Artifact Plugin — compare Goal](https://maven.apache.org/plugins/maven-artifact-plugin/compare-mojo.html)
- [Apache Maven Artifact Plugin — Usage](https://maven.apache.org/plugins/maven-artifact-plugin/usage.html)
- [Apache Maven JAR Plugin — jar Goal](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Reproducible Builds — SOURCE_DATE_EPOCH specification](https://reproducible-builds.org/specs/source-date-epoch/)
- [Reproducible Builds — Timestamps](https://reproducible-builds.org/docs/timestamps/)
- [Reproducible Builds — Stable Inputs](https://reproducible-builds.org/docs/stable-inputs/)
- [Reproducible Builds — JVM](https://reproducible-builds.org/docs/jvm/)
- [Diffoscope](https://diffoscope.org/)
