# Designing a CI Pipeline with Caching, Test Reports, and Traceable Artifacts Using Maven

## 1. Comprehensive Practice: Goals and Passing Criteria

Running `mvn clean verify` successfully is necessary, yet **not enough** for a reliable CI pipeline. Whoever receives a JAR must be able to tell: which **commit** built it, with which **Maven/JDK**, which tests ran, what reports exist if tests failed, whether the downloaded file has the exact **verified bytes**, and where that build is stored.

This comprehensive practice uses **Java 17, Maven Wrapper, and GitHub Actions** to build the chain:

**Checkout → JDK/Dependency cache → `clean verify` → Surefire reports → binary staging + metadata + SHA-256 → upload artifact → download/verify bundle → optional attestation/release.**

The same principles apply to GitLab CI, Jenkins, or Azure Pipelines even though YAML/commands differ.

**Required outputs:**

- A Java 17 Maven project with POM, Wrapper, and **actually executed** JUnit 5 tests.
- Dependency caching that cuts download time without skipping tests.
- `target/surefire-reports` accessible even when Maven tests FAIL.
- Binary JAR uploaded only when the quality gate PASSES.
- Binary bundle containing JAR, POM, Wrapper properties, Maven/JDK versions, `BUILD-INFO.txt`, and `SHA256SUMS`.
- Manifest recording GAV, repository, ref, event, trigger/checkout SHA, run ID, **run attempt**, and run URL.
- An independent job that downloads that exact workflow run's bundle and runs `sha256sum --check`.
- Job summary showing status, test counts, and binary artifact link/digest when present.
- No publish permissions/secrets/OIDC granted to untrusted pull requests.
- Clear distinction among **cache**, **artifact**, **checksum**, **provenance attestation**, and **reproducible build**.

The lesson builds a small self-contained project so you can copy the contents and run it. Versions are **pinned for the example**, without claiming they are always the latest.

## 2. Defining Three Easily Confused Data Types

| Type | Where does it live? | Purpose |
| --- | --- | --- |
| Maven dependency cache | Local repository (typically `~/.m2/repository`) | Reuse downloaded POMs/JARs/plugins |
| Test reports | `target/surefire-reports/` | Inspect tests run/failure/error/skipped |
| Binary artifact bundle | GitHub Actions artifact or release repository | Distribute exact JAR + metadata + hashes |

Cache is an **input optimization**, not proof that current source PASSED. Reports are **diagnostic outputs**, needed especially on failure. Binaries are **build outputs** that must be blocked whenever a gate FAILS.

A run with a **cache hit yet failing tests** must still yield CI status FAILED, a report artifact (if XML was written), and **no verified binary**. Conversely, an empty cache does not break correctness as long as Maven can fetch all dependencies from trusted repositories.

## 3. Defining Traceability and Integrity

A "traceable" artifact has at least:

1. **Source identity**: repository, exact checked-out commit, event, and ref.
2. **Build identity**: Maven/JDK version, workflow name, run ID, run attempt.
3. **Output identity**: Maven GAV, JAR filename, SHA-256, artifact ID/URL.
4. **Quality evidence**: test reports and verify/check-bundle status.
5. **Access/retention**: storage repository, retention period, and download permissions.

**SHA-256 verifies integrity only if you trust the source of the hash.** If an attacker alters both the JAR and checksum, `sha256sum -c` will PASS. Signed artifact attestation binds the binary digest to a verified builder identity; attestation itself does not replace code review, security scanning, license approval, or release processes.

**Reproducibility** is a separate concept: two independent builds from equivalent inputs produce the exact same binary digest. Having a manifest and SHA does not prove reproducibility on its own.

## 4. Treating the CI Flow as a State Machine

~~~text
Push / Pull Request
        |
        v
Checkout source
        |
        v
Setup Java 17 + Maven caches
        |
        v
./mvnw -B -ntp clean verify
        |
     +--+--+
     |     |
    PASS  FAIL
     |     |
     |     +------> Upload Surefire reports if available
     |                     |
     |                  JOB RED
     v
Summarize tests & upload reports
     |
     v
Stage JAR + POM + toolchain + BUILD-INFO
     |
     v
Compute file SHA256SUMS
     |
     v
Local sha256sum -c PASS?
     |
     v
Upload binary artifact
     |
     v
Another job: download artifact from same run
     |
     v
sha256sum -c + GAV check
     |
     v
CI GREEN; binary is a release candidate
     |
     v
[Optional trusted attestation / protected publish]
~~~

If Compiler fails before tests, Surefire reports may not exist; uploading reports should **warn** rather than fake success. If binary staging has no files, uploading the binary must **error**.

## 5. Tool Versions and Environment

Choices in this lesson:

| Component | Version used in lesson |
| --- | --- |
| JDK | 17+ |
| Apache Maven via Wrapper | 3.9.9 |
| Maven Wrapper Plugin | 3.3.4 |
| Maven Compiler Plugin | 3.13.0 |
| Maven Surefire Plugin | 3.2.5 |
| JUnit Jupiter | 5.11.4 |
| Maven Clean Plugin | 3.3.2 |
| Maven Resources Plugin | 3.3.1 |
| Maven JAR Plugin | 3.4.2 |
| `actions/checkout` | `@v7` |
| `actions/setup-java` | `@v6` |
| `actions/upload-artifact` | `@v7` |
| `actions/download-artifact` | `@v8` |
| `actions/attest` | `@v4`, optional |

GitHub Actions major versions are aligned with upstream guidance, though GitHub Enterprise Server or self-hosted runners may require different versions. In production, pin actions by **approved full commit SHA** per supply-chain policy instead of mutable major tags; never invent a hash just "to fill space."

The baseline workflow runs on GitHub.com-hosted `ubuntu-latest`; it uses Bash, GNU `sha256sum`, and Python 3 available on that runner.

## 6. Sample Project Source

Create the project:

~~~text
traceable-math/
├── pom.xml
├── .gitignore
├── mvnw
├── mvnw.cmd
├── .mvn/wrapper/maven-wrapper.properties
├── src/main/java/dev/learning/ci/
│   ├── Numbers.java
│   └── App.java
├── src/test/java/dev/learning/ci/
│   └── NumbersTest.java
├── scripts/test_summary.py
├── .github/workflows/maven-ci.yml
└── target/                    (generated, do not commit)
~~~

`mvnw` and `mvnw.cmd` will be generated in the Maven Wrapper step. `target/` appears only after building.

Demo project Maven coordinates:

~~~text
dev.learning.ci:traceable-math:1.0.0
~~~

Binary file created by JAR Plugin:

~~~text
target/traceable-math-1.0.0.jar
~~~

If you change `version` or `artifactId`, update the JAR filename/GAV used in staging and verification.

## 7. Complete Java 17 Maven POM

File `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learning.ci</groupId>
    <artifactId>traceable-math</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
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
~~~

### CI-Related Decisions

- JDK must genuinely be 17+; `maven.compiler.release=17` does not install a JDK.
- JUnit `test` scope ensures consumer runtimes do not pull JUnit just to run the main class.
- `failIfNoTests=true` prevents a project with mandatory tests from turning green when zero tests are discovered. For reactors with POM-only modules, apply per-module policies.
- `project.build.outputTimestamp` stabilizes archive timestamps where supported by plugins, **without guaranteeing the entire build is reproducible**.
- Maven lifecycle plugins have pinned versions.
- Neither `testFailureIgnore` nor `skipTests` is enabled in the QA gate.
- The JAR is a plain JAR; the runtime class uses only the Java standard library.

## 8. Java Code: `Numbers.java`

File `src/main/java/dev/learning/ci/Numbers.java`:

~~~java
package dev.learning.ci;

/** Integer addition that fails on 32-bit overflow. */
public final class Numbers {

    private Numbers() {
        throw new AssertionError("Utility class");
    }

    public static int addExact(int left, int right) {
        return Math.addExact(left, right);
    }
}
~~~

`Math.addExact` returns the exact sum within `int` range and throws `ArithmeticException` on overflow. This gives deterministic behavior to test.

## 9. Java Main: `App.java`

File `src/main/java/dev/learning/ci/App.java`:

~~~java
package dev.learning.ci;

public final class App {

    private App() {
        throw new AssertionError("Utility class");
    }

    public static String message() {
        return "3 + 4 = " + Numbers.addExact(3, 4);
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

**Exact stdout:**

~~~text
3 + 4 = 7
~~~

To run after compile:

~~~bash
java -cp target/classes dev.learning.ci.App
~~~

To run from the packaged JAR:

~~~bash
java -cp target/traceable-math-1.0.0.jar dev.learning.ci.App
~~~

Do not use `java -jar` because the baseline POM sets no `Main-Class` in the manifest; a missing main manifest attribute error is expected, not a build bug here.

## 10. JUnit 5 Test Class

File `src/test/java/dev/learning/ci/NumbersTest.java`:

~~~java
package dev.learning.ci;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class NumbersTest {

    @ParameterizedTest
    @CsvSource({
        "3, 4, 7",
        "-3, 4, 1",
        "0, 0, 0"
    })
    void addsWithoutOverflow(int left, int right, int expected) {
        assertEquals(expected, Numbers.addExact(left, right));
    }

    @Test
    void rejectsOverflow() {
        assertThrows(ArithmeticException.class,
                () -> Numbers.addExact(Integer.MAX_VALUE, 1));
    }

    @Test
    void printsMessage() {
        assertEquals("3 + 4 = 7", App.message());
    }
}
~~~

There are **5 test invocations**: 3 from `@CsvSource`, one overflow test, and one message test. Baseline expectation: `Tests run: 5, Failures: 0, Errors: 0, Skipped: 0`. The test class is discovered by Surefire via `*Test.java`.

If the `Test` suffix is dropped or tests aren't discovered, `failIfNoTests=true` fails the gate instead of passing falsely. Do not use method count in place of parameterized test invocation count.

## 11. Generating the Maven Wrapper Pinning the Maven Version

The first time requires pre-installed Maven to generate the Wrapper:

~~~bash
mvn -N org.apache.maven.plugins:maven-wrapper-plugin:3.3.4:wrapper -Dmaven=3.9.9 -Dtype=only-script
~~~

Maven Wrapper Plugin generates standard files:

~~~text
mvnw
mvnw.cmd
.mvn/wrapper/maven-wrapper.properties
~~~

With `only-script`, no `maven-wrapper.jar` needs to be committed. Review `distributionUrl` in properties to confirm Maven 3.9.9 and a trusted HTTPS endpoint. You can pin the expected Maven distribution SHA-256 when provided upstream; **do not invent a fake hash**.

Linux/macOS:

~~~bash
chmod +x ./mvnw
./mvnw -version
./mvnw -B -ntp clean verify
~~~

Windows PowerShell:

~~~powershell
.\mvnw.cmd -version
.\mvnw.cmd -B -ntp clean verify
~~~

Wrapper pins the **Maven distribution**, not the JDK; CI uses `setup-java`. Commit Wrapper scripts/properties with source; never commit `target/` or caches.

## 12. Local Verification Before Enabling CI

After `clean verify`:

~~~bash
jar tf target/traceable-math-1.0.0.jar
java -cp target/traceable-math-1.0.0.jar dev.learning.ci.App
~~~

Look for entries:

~~~text
dev/learning/ci/Numbers.class
dev/learning/ci/App.class
~~~

JUnit test reports are normally under:

~~~text
target/surefire-reports/TEST-dev.learning.ci.NumbersTest.xml
target/surefire-reports/dev.learning.ci.NumbersTest.txt
~~~

Expect no `NumbersTest.class` inside the main JAR, since test compile outputs go to `target/test-classes`.

**Do not fabricate a specific SHA-256.** When running locally for real, generate it with:

~~~bash
sha256sum target/traceable-math-1.0.0.jar
~~~

The result depends on the exact binary bytes of that build.

## 13. `GITHUB_STEP_SUMMARY` and XML Test Reports

GitHub Actions exposes the `GITHUB_STEP_SUMMARY` environment file. Markdown appended to it renders on the workflow run summary page.

Maven Surefire writes XML/TXT reports under `target/surefire-reports`. Instead of merely printing `BUILD SUCCESS`, the pipeline should summarize:

- Number of XML test suites.
- Total test invocations reported.
- Failures, errors, skipped.
- Missing reports if the build stopped before the test phase.
- Report artifact path for detailed inspection.

**Do not turn the summary into a second gate claiming PASS on its own.** Maven's exit code and required checks decide build quality. The summary script must handle cases where XML reports do not yet exist.

## 14. Python Script Reading Surefire XML

Create `scripts/test_summary.py`:

~~~python
from pathlib import Path
import os
import xml.etree.ElementTree as ET


files = sorted(Path("target/surefire-reports").glob("TEST-*.xml"))
stats = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
bad = []

for path in files:
    try:
        root = ET.parse(path).getroot()
        for key in stats:
            stats[key] += int(root.attrib.get(key, "0"))
    except (ET.ParseError, ValueError, OSError) as error:
        bad.append(f"{path.name}: {type(error).__name__}")

lines = [
    "### Maven Surefire tests",
    "",
    f"- XML files: {len(files)}",
    f"- Tests: {stats['tests']}",
    f"- Failures: {stats['failures']}",
    f"- Errors: {stats['errors']}",
    f"- Skipped: {stats['skipped']}",
]

if not files:
    lines.append("- No test XML: build may have failed before Surefire.")
if bad:
    lines.append(f"- Malformed/unreadable XML: {len(bad)}")
    lines.extend(f"  - {name}" for name in bad)

summary = "\n".join(lines) + "\n"
print(summary, end="")

path = os.environ.get("GITHUB_STEP_SUMMARY")
if path:
    with open(path, "a", encoding="utf-8") as output:
        output.write(summary)
~~~

The script uses only the Python standard library, needing no `pip install`. It **does not alter Maven's exit status** when tests fail. If Maven fails to compile before Surefire runs, `XML files: 0` does not mean `tests PASS`.

This script is for the single-module demo. For multi-module projects, traverse `**/target/surefire-reports/TEST-*.xml` carefully and avoid double-counting.

## 15. Maven Caching with `setup-java` v6

Use inputs:

~~~yaml
- name: Set up Java and Maven cache
  uses: actions/setup-java@v6
  with:
    distribution: temurin
    java-version: '17'
    cache: maven
    cache-dependency-path: |
      pom.xml
      .mvn/wrapper/maven-wrapper.properties
    cache-read-only: ${{ github.event_name == 'pull_request' }}
~~~

- `cache: maven` manages downloaded Maven dependencies (and supporting caches like Wrapper/JDK depending on action version behavior).
- `cache-dependency-path` includes POM + Wrapper properties in cache key inputs.
- `cache-read-only` restricts PRs to reading caches without writing new caches where supported by the action.
- Cache misses/invalidations must never affect build correctness.
- Local repository caches contain executable plugin code; enforce policies preventing cache poisoning and dependency substitution.

Never cache the entire `target/` folder as a pre-QA'd binary from another commit. `clean verify` must still run on the current run's sources even on a cache hit.

## 16. Complete GitHub Actions Workflow

Create `.github/workflows/maven-ci.yml`. The baseline uses two jobs—one to build/test/upload and the other to download and re-verify bytes:

~~~yaml
name: Traceable Maven CI

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

concurrency:
  group: maven-ci-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - name: Checkout
        uses: actions/checkout@v7
        with:
          persist-credentials: false

      - name: Setup Java and Maven cache
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
          cache-dependency-path: |
            pom.xml
            .mvn/wrapper/maven-wrapper.properties
          cache-read-only: ${{ github.event_name == 'pull_request' }}

      - name: Build and run all tests
        shell: bash
        run: |
          set -euo pipefail
          chmod +x ./mvnw
          ./mvnw -version > toolchain.txt
          ./mvnw -B -ntp clean verify

      - name: Summarize tests
        if: always()
        shell: bash
        run: |
          if [[ -f scripts/test_summary.py ]]; then
            python3 scripts/test_summary.py
          else
            echo "Summary unavailable: checkout/setup failed." \
              >> "$GITHUB_STEP_SUMMARY"
          fi

      - name: Upload test reports even after failure
        if: always()
        uses: actions/upload-artifact@v7
        with:
          name: surefire-${{ github.run_id }}-${{ github.run_attempt }}
          path: target/surefire-reports/
          if-no-files-found: warn
          retention-days: 14

      - name: Stage binary and build identity
        if: success()
        shell: bash
        run: |
          set -euo pipefail
          jar="target/traceable-math-1.0.0.jar"
          test -s "$jar"
          mkdir -p target/ci-bundle
          cp "$jar" target/ci-bundle/
          cp pom.xml target/ci-bundle/pom.xml
          cp .mvn/wrapper/maven-wrapper.properties \
            target/ci-bundle/maven-wrapper.properties
          cp toolchain.txt target/ci-bundle/toolchain.txt
          {
            printf 'gav=dev.learning.ci:traceable-math:1.0.0\n'
            printf 'repository=%s\n' "$GITHUB_REPOSITORY"
            printf 'ref=%s\n' "$GITHUB_REF"
            printf 'event=%s\n' "$GITHUB_EVENT_NAME"
            printf 'trigger_sha=%s\n' "$GITHUB_SHA"
            printf 'checkout_sha=%s\n' "$(git rev-parse HEAD)"
            printf 'run_id=%s\n' "$GITHUB_RUN_ID"
            printf 'run_attempt=%s\n' "$GITHUB_RUN_ATTEMPT"
            printf 'workflow=%s\n' "$GITHUB_WORKFLOW"
            printf 'run_url=%s/%s/actions/runs/%s\n' \
              "$GITHUB_SERVER_URL" "$GITHUB_REPOSITORY" \
              "$GITHUB_RUN_ID"
          } > target/ci-bundle/BUILD-INFO.txt
          (
            cd target/ci-bundle
            sha256sum \
              traceable-math-1.0.0.jar \
              pom.xml \
              maven-wrapper.properties \
              toolchain.txt \
              BUILD-INFO.txt > SHA256SUMS
            sha256sum --check SHA256SUMS
          )

      - name: Upload verified binary
        if: success()
        id: binary
        uses: actions/upload-artifact@v7
        with:
          name: traceable-math-${{ github.run_id }}-${{ github.run_attempt }}
          path: target/ci-bundle/
          if-no-files-found: error
          retention-days: 30

      - name: Job summary
        if: always()
        shell: bash
        env:
          JOB_STATUS: ${{ job.status }}
          ARTIFACT_URL: ${{ steps.binary.outputs['artifact-url'] }}
          ARCHIVE_DIGEST: ${{ steps.binary.outputs['artifact-digest'] }}
        run: |
          {
            printf '### Maven CI result\n\n'
            printf -- '- Status: %s\n' "$JOB_STATUS"
            printf -- '- Trigger SHA: %s\n' "$GITHUB_SHA"
            printf -- '- Run ID/attempt: %s/%s\n' \
              "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT"
            if [[ -n "$ARTIFACT_URL" ]]; then
              printf -- '- Artifact URL: %s\n' "$ARTIFACT_URL"
              printf -- '- Archive digest: %s\n' "$ARCHIVE_DIGEST"
            else
              printf '%s\n' '- No verified binary artifact uploaded.'
            fi
          } >> "$GITHUB_STEP_SUMMARY"

  check-bundle:
    name: Download and verify saved artifact
    needs: verify
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - name: Download successful build bundle
        uses: actions/download-artifact@v8
        with:
          name: traceable-math-${{ github.run_id }}-${{ github.run_attempt }}
          path: downloaded

      - name: Check exact bytes and GAV
        shell: bash
        run: |
          set -euo pipefail
          cd downloaded
          sha256sum --check SHA256SUMS
          test -s traceable-math-1.0.0.jar
          grep -Fx 'gav=dev.learning.ci:traceable-math:1.0.0' \
            BUILD-INFO.txt
          echo "Downloaded artifact integrity: PASS"
~~~

**Conditions for running cleanly:** Wrapper scripts/properties, POM, Java sources, tests, Python script, and workflow must all be committed. The workflow targets GitHub-hosted Ubuntu runners with Python 3, Bash, and `sha256sum`. For GHES or self-hosted runners, check action major/Node runtime compatibility in the docs before adopting.

## 17. Why Reports Use `always()` and Binaries Use `success()`

A Surefire unit test failure makes Maven return a non-zero exit code, skipping normal subsequent steps. Therefore:

~~~yaml
- if: always()
  uses: actions/upload-artifact@v7
  with:
    path: target/surefire-reports/
    if-no-files-found: warn
~~~

keeps saving reports whenever XML/TXT files were generated. If the build failed during checkout or compilation before Surefire, reports are absent, so `warn` avoids creating fake failure noise. Note `always()` also runs on cancellation; workflows wanting to avoid network work after cancel can consider `!cancelled()` per policy.

For the binary:

~~~yaml
- if: success()
  uses: actions/upload-artifact@v7
  with:
    path: target/ci-bundle/
    if-no-files-found: error
~~~

because only artifacts passing the gate may be promoted. Never add `continue-on-error: true` to the test step to fake a green status.

## 18. Explaining a `BUILD-INFO.txt` Record

The staging step produces a metadata file:

~~~text
gav=dev.learning.ci:traceable-math:1.0.0
repository=<owner>/<repository>
ref=<event-ref>
event=<event-name>
trigger_sha=<trigger-commit>
checkout_sha=<checked-out-commit>
run_id=<workflow-run-id>
run_attempt=<run-attempt>
workflow=<workflow-name>
run_url=<github-run-link>
~~~

This is an **illustrative schema, not a record from a real CI execution**. In a real workflow run, each field comes from the GitHub environment or `git rev-parse HEAD` of the checkout.

**Distinguishing the two SHAs:**

- `GITHUB_SHA` is tied to the event; on `pull_request`, it can be the merge commit used for testing.
- `git rev-parse HEAD` is the exact commit checked out in the working tree.
- If you also want the PR source head SHA, log it in its own field from the right source rather than mixing it up with the checked-out SHA.

Never rely solely on a branch name like `main` or `feature/foo` to identify a binary: refs move, whereas a commit SHA is fixed.

## 19. Why Include Both `run_id` and `run_attempt`?

GitHub `run_id` identifies a workflow run, and re-running that workflow increments `run_attempt`. The same commit can be rebuilt in a slightly changed environment and yield a different artifact digest.

The lesson's artifact name:

~~~text
traceable-math-<run_id>-<run_attempt>
~~~

prevents collisions across re-runs and traces back to the exact attempt that produced the binary. When expanding to a matrix, add OS/JDK/module labels so each job's artifact name is unique.

Artifact URLs expire once deleted or past retention; long-term releases require a dedicated artifact repository with retention/immutability policies.

## 20. `SHA256SUMS` with Relative Paths

In staging:

~~~bash
(
  cd target/ci-bundle
  sha256sum \
    traceable-math-1.0.0.jar \
    pom.xml \
    maven-wrapper.properties \
    toolchain.txt \
    BUILD-INFO.txt > SHA256SUMS
  sha256sum --check SHA256SUMS
)
~~~

Checksums are computed after all files are staged in the bundle. Because the listing uses **relative filenames**, after downloading into a new directory you can run:

~~~bash
cd downloaded
sha256sum --check SHA256SUMS
~~~

If checksums recorded `target/ci-bundle/...` paths, verification after download would look in the wrong directory. **Never include `SHA256SUMS` itself inside `SHA256SUMS`** as that creates a circular dependency.

The JAR's hash differs from the GitHub uploaded archive digest: one hashes the raw JAR bytes, while the other hashes the artifact archive representation.

## 21. `check-bundle` Job vs. Rebuilding

The `check-bundle` job declares:

~~~yaml
needs: verify
~~~

and runs only `download-artifact` + `sha256sum -c`, never invoking `mvn package` again.

**Principle:** build once, verify, save, promote the **same bytes**. If job B rebuilds from source, it could encounter a different JDK/plugin/cache and emit a JAR with a different digest; that rebuild would not be the binary QA'd in job A.

If `check-bundle` fails due to a hash mismatch or missing file, the entire workflow must be treated as FAILED even though the earlier `verify` job was green.

## 22. GitHub Artifact ID, URL, and Digest

Recent versions of `upload-artifact` expose outputs for artifact ID/URL/archive digest. The lesson sets `id: binary` and reads:

~~~yaml
ARTIFACT_URL: ${{ steps.binary.outputs['artifact-url'] }}
ARCHIVE_DIGEST: ${{ steps.binary.outputs['artifact-digest'] }}
~~~

- URL lets reviewers download the exact run/attempt artifact.
- Artifact ID identifies the record on GitHub.
- Archive digest verifies the uploaded artifact bundle representation, **not** the JAR file inside it.
- `SHA256SUMS` holds the digest of each individual file inside.
- If using attestation, the subject digest should be the **exact JAR bytes**.

GitHub artifact v4+ should not be used with a "multiple jobs append to the same artifact name" pattern. Stage completely first, then upload once; matrix jobs must use distinct names.

## 23. File Retention and Long-Term Tracing

The workflow sets:

- Test reports: `retention-days: 14`.
- Verified binary bundle: `retention-days: 30`.

These are **illustrative** values still bounded by repository/organization/enterprise policies. An artifact with a recorded checksum can disappear once expired and become undownloadable.

For releases needing months/years of auditability:

1. After QA, promote the **exact verified bytes** to a managed Maven repository/registry.
2. Store POM, digest, commit, run/attempt, and build tool info.
3. Retain test evidence with appropriate duration and read permissions.
4. Store SBOM/attestation if required by policy.
5. Never overwrite an immutable release version with a different binary.
6. Handle rollbacks by exact version/digest.

GitHub workflow artifacts are useful for CI debugging and release candidates; **they do not replace a permanent release repository**.

## 24. Cache Keys and the Maven Model

In a single project, key inputs:

~~~yaml
cache-dependency-path: |
  pom.xml
  .mvn/wrapper/maven-wrapper.properties
~~~

because POM changes alter dependencies/plugins and Wrapper properties alter the Maven distribution version. In multi-module projects:

- Include all `**/pom.xml`.
- Include `.mvn/extensions.xml` if extensions are used.
- Note that active profiles and settings can influence resolution beyond hashed files.
- A cache hit does not guarantee every plugin/dependency is already present.
- Never share cache paths across incompatible OS/JDK architectures.

Maven plugins can download artifacts dynamically when goals run. `dependency:go-offline` helps prefetch declared dependencies/plugins without guaranteeing every custom runtime download. **CI must still run `clean verify` for real.**

## 25. Cache Poisoning and Pull Request Security

Pull requests can edit POMs, Maven Wrapper scripts, tests, and workflow files—meaning CI runs untrusted code.

Principles:

- Use `pull_request` rather than recklessly combining `pull_request_target` with checking out untrusted code under privileged tokens.
- Grant only `permissions: contents: read` for baseline build/test.
- Set `persist-credentials: false` when authenticated Git pushes aren't needed.
- Enable `cache-read-only` on PRs where supported by the action version.
- Never pass deploy keys, tokens, or signing credentials into PR jobs.
- Never run untrusted PRs on self-hosted runners holding sensitive internal access.
- Never save `settings.xml` containing secrets inside shared caches.
- Use HTTPS and trusted Maven mirrors/repository policies.
- Review third-party actions and pin approved full SHAs for production.
- Limit sensitive data in logs, test XMLs, and GitHub summaries.

Caches contain plugin code that Maven executes; never treat a Maven dependency cache as "harmless inert data."

## 26. Test Failures Must Stay Red—Do Not Use `continue-on-error`

An improper configuration:

~~~yaml
- run: ./mvnw -B -ntp clean verify
  continue-on-error: true
~~~

This is an **anti-pattern** and is absent from the complete workflow. It turns a test failure into an accepted step, letting binary staging run unless blocked by another gate.

**Proper approach:** let the Maven step fail normally, attach `if: always()` solely to test report uploads, and keep `if: success()` on binary staging/upload. Never enable `-DskipTests`, `-Dmaven.test.skip=true`, `-Dmaven.test.failure.ignore=true`, or plugin `testFailureIgnore=true` in the baseline gate.

## 27. Three Report Failure Scenarios

| Scenario | Surefire XML | CI verify | Verified binary |
| --- | --- | --- | --- |
| 5 tests PASS | Present | PASS | Uploaded if staging/upload PASS |
| Assertion failure | Usually present | FAIL | Not uploaded |
| Compiler/Wrapper fails before tests | May be absent | FAIL | Not uploaded |

If the test summary shows `XML files: 0`, **do not** conclude "0 failures, PASS." Read the first failure: checkout, Maven distribution, dependency resolution, compiler, or test discovery.

## 28. Verifying That the Test Gate Works

On a test branch, temporarily add a failing assertion:

~~~java
@Test
void intentionallyFails() {
    assertEquals(999, Numbers.addExact(3, 4));
}
~~~

This is an **intentionally broken fragment**, not part of baseline `NumbersTest.java`. When running `clean verify`:

1. Surefire must catch the assertion failure.
2. The build step exits non-zero.
3. XML/TXT reports are still uploaded if created.
4. Binary staging/upload does not run.
5. Job `check-bundle` does not run due to `needs: verify`.

Revert the test before merging. If the binary still uploads, the CI gate is broken; never mistake another step's green status for verified tests.

## 29. Checking Downloads and SHAs on Another Machine

After downloading and extracting the artifact into `downloaded/`:

~~~bash
cd downloaded
sha256sum --check SHA256SUMS
cat BUILD-INFO.txt
jar tf traceable-math-1.0.0.jar
java -cp traceable-math-1.0.0.jar dev.learning.ci.App
~~~

**Stdout:**

~~~text
3 + 4 = 7
~~~

On Windows PowerShell without GNU `sha256sum`, use:

~~~powershell
Get-FileHash -Algorithm SHA256 ".\traceable-math-1.0.0.jar"
~~~

and compare the hex digest against the corresponding line in `SHA256SUMS`. Do not assume Windows includes GNU coreutils by default.

A passing `sha256sum -c` only proves bytes match the checksums **you are checking against**; it does not prove those checksums came from a trusted builder.

## 30. Optional: Signed Artifact Attestation

To strengthen provenance, after `check-bundle` PASSES, add a job **on trusted `main` pushes** with GitHub Actions artifact attestation (if supported by your repository/plan/policy). Insert the fragment below **at the same indentation level as `verify` and `check-bundle`**:

~~~yaml
  attest:
    name: Attest verified JAR on trusted main
    needs: check-bundle
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
      attestations: write
      artifact-metadata: write
    steps:
      - name: Download verified bundle
        uses: actions/download-artifact@v8
        with:
          name: traceable-math-${{ github.run_id }}-${{ github.run_attempt }}
          path: attested

      - name: Create build provenance attestation
        uses: actions/attest@v4
        with:
          subject-path: attested/traceable-math-1.0.0.jar
~~~

**This is an optional extension**, not part of the baseline workflow. GitHub supports OIDC/Sigstore provenance signing per documentation, though availability in private/internal repos depends on plan/organization settings.

- Grant `id-token: write` only to the `attest` job; never at workflow level or on PR jobs.
- `attest` binds the subject digest to the build/workflow identity; consumers must **verify the attestation**, not merely check for a success message.
- Never auto-deploy without protected branches/environments, approvals, release repos, and authorized credentials.
- Do not replace checksums/reports with attestations; each piece of evidence answers a different question.

## 31. Verifying Signed Attestations on the Recipient Side

With GitHub CLI and appropriate permissions, an illustrative command is:

~~~bash
gh attestation verify traceable-math-1.0.0.jar --repo OWNER/REPO
~~~

Replace `OWNER/REPO` with the real repository. This command only succeeds when the artifact has an attestation and the repository is accessible; in the baseline **there is no attestation**, so do not expect it to pass there.

Provenance verification policies should inspect: JAR subject SHA-256, repo identity, workflow, branch/ref, builder, and accepted commit. Never treat a signed attestation as a substitute for dependency license/security reviews.

## 32. SBOM and Reproducibility Are Distinct Extensions

An SBOM (CycloneDX/SPDX) inventories components and versions. With Maven you can run:

~~~bash
./mvnw -B -ntp org.cyclonedx:cyclonedx-maven-plugin:2.9.3:makeBom
~~~

This is an **optional** goal; if added to the main pipeline, decide its phase/step, pin its version, include the SBOM in the bundle and `SHA256SUMS`, and verify it alongside the binary. A Maven SBOM does not automatically list OS/JRE/native components.

**Reproducible builds** must be verified by an independent build yielding the exact same digest from controlled inputs. POM `outputTimestamp` helps archive timestamps, yet does not eliminate plugin environment differences, SNAPSHOT drift, or generated files containing timestamps/hostnames.

## 33. Multi-Module Considerations

When root has:

~~~text
root/
├── pom.xml
├── core/pom.xml
└── app/pom.xml
~~~

reports live in `core/target/surefire-reports` and `app/target/surefire-reports`. The baseline Python script reads only root `target/`, so update it to:

- Traverse `**/target/surefire-reports/TEST-*.xml` carefully.
- Avoid double-counting reports or stale outputs from prior jobs.
- Stage JARs only from **modules intended for release**.
- Record each module's GAV/version/digest.
- Include child POMs and extensions in cache keys.
- With `-pl/-am`, record the selected reactor in the manifest without claiming every module was built.
- If a `packaging=pom` module has no tests, adjust `failIfNoTests` per module policy.
- Track per-JAR checksums/release metadata rather than a single generic filename.

Never copy every `target/*.jar` in the reactor into an archive and treat all of them as production binaries; test fixtures or source JARs can slip in.

## 34. JDK/OS Matrix and Artifact Collisions

If adding:

~~~yaml
strategy:
  matrix:
    java: ['17', '21']
    os: [ubuntu-latest, windows-latest]
~~~

note this is just a **fragment**; do not drop it straight into the Ubuntu/Bash workflow without making scripts/commands Windows-compatible.

In a matrix, artifact names must include OS/JDK/module alongside run ID and attempt. Decide which job produces the **canonical release binary**; the other jobs serve as validation.

Never upload from multiple jobs into the same artifact name expecting `upload-artifact` to append. Artifact v4+ does not work that way.

## 35. Artifact Retention and Long-Term Storage

The workflow picks 14 days for reports and 30 days for binaries as **examples**. GitHub repositories/organizations enforce their own retention caps, and artifacts vanish upon expiry/deletion.

For real releases:

- Use an immutable Maven repository/registry keyed by GAV/version.
- Retain POM, checksums, test evidence, run/commit mapping, and attestation/SBOM per required retention.
- Protect overwrite/delete permissions.
- Never rebuild and publish an un-QA'd binary; follow **build once, promote same bytes**.
- Roll back by exact version/digest rather than "latest JAR."

GitHub Actions artifacts in this lesson are release candidates, not a permanent release repository.

## 36. Common CI Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Wrapper missing or permission denied | Not committed / missing execute bit | Generate Wrapper and `chmod +x` |
| Wrong JDK | `setup-java`/`JAVA_HOME` | Check `./mvnw -version` |
| Maven dependency resolution fails | Mirror/proxy/TLS/GAV | Read root cause; don't delete all `~/.m2` |
| Repeated cache misses | Cache key/permissions/branch | Inspect `setup-java` logs |
| Cache hit yet build still slow | Compile/tests actually running | Profile Maven goals/tests |
| Tests not discovered | Naming, JUnit/Surefire config | `NumbersTest` and `failIfNoTests` |
| Assertion fails, binary still exists | `continue-on-error` / wrong `if` gate | Guard binary with `success()` |
| Missing test XML | Failed before tests or wrong path | Debug Maven root cause |
| Report upload fails | Permissions/action/network/storage | Check upload action status |
| Binary missing | Stale staging filename after version bump | Update GAV/JAR path |
| `SHA256SUMS` check fails | Absolute paths or wrong copy | Use relative names |
| `download-artifact` not found | Wrong run/attempt/name or expired | Match exact run identity |
| Archive digest differs from JAR digest | Two different byte objects | Compare matching digests |
| Optional `attest` fails | Unsupported plan/permissions/OIDC | Enable only on trusted supported repos |
| GHES action incompatibility | Node/runtime/action versions | Pick supported major |
| PR has secrets | Overly broad workflow permissions | `pull_request` + least privilege |

## 37. Distinguishing Three FAIL Cases

**Case A — tests FAIL:** Maven returns non-zero, Surefire reports likely exist, binary is not uploaded. Fix source/test; do not reflexively delete caches.

**Case B — compile/Wrapper FAIL:** Maven never reaches Surefire, so reports may be absent. `if-no-files-found: warn` keeps the primary failure log easy to read. Binary is not uploaded.

**Case C — `check-bundle` FAIL:** Build/tests PASSED earlier, yet downloaded artifact/checksum or metadata validation failed; the workflow FAILS and the release candidate must not be promoted. Never rebuild the JAR and pretend it is the same artifact.

All three cases require reading the first failing job/step along with exact run ID/attempt.

## 38. Tracing a Run from Report to Binary

When receiving a JAR from CI:

1. Obtain the artifact URL, ID, and run ID/attempt.
2. Read `BUILD-INFO.txt`; verify repository/ref/event.
3. Compare `checkout_sha` with the commit CI checked out.
4. Check the Maven version in `toolchain.txt` and Wrapper properties.
5. Verify Surefire reports exist, along with test counts/status and build gate status.
6. Run `sha256sum -c SHA256SUMS` inside the directory containing the downloaded files.
7. If policy requires signed provenance, run `gh attestation verify` and check the subject digest.
8. If publishing, compare the published registry JAR digest with the verified bundle JAR digest.
9. Verify the artifact remains stored in a retention-compliant, immutable release repo.
10. Never approve simply because a file is named `traceable-math-1.0.0.jar`; filenames guarantee nothing about contents.

## 39. CI Implementation Checklist

- [ ] Complete POM, Java 17 compiler target.
- [ ] Maven Wrapper 3.9.9 scripts/properties committed.
- [ ] JUnit Jupiter in `test` scope and Surefire `failIfNoTests` true.
- [ ] `clean verify` runs without `skipTests`/`testFailureIgnore`.
- [ ] Maven cache optimizes downloaded artifacts only, never replacing the build.
- [ ] Cache keys track POM/Wrapper and relevant profiles.
- [ ] PR caches read-only where supported.
- [ ] Checkout sets `persist-credentials: false` when Git push isn't needed.
- [ ] Workflow baseline permission is `contents: read`.
- [ ] Never use `pull_request_target` to run untrusted PRs with secrets.
- [ ] Test reports upload even when tests FAIL, with `if-no-files-found: warn`.
- [ ] Summary script does not interpret missing XML as PASS.
- [ ] Binary uploads only after `verify` and local checksum PASS.
- [ ] Binary upload sets `if-no-files-found: error`.
- [ ] Bundle contains JAR, POM, Wrapper config, toolchain, `BUILD-INFO`, `SHA256SUMS`.
- [ ] Manifest records GAV, ref, event, trigger SHA, checkout SHA.
- [ ] Manifest records run ID, attempt, and run URL.
- [ ] `SHA256SUMS` uses relative filenames and does not hash itself.
- [ ] Artifact name is unique per run/attempt/matrix label.
- [ ] `check-bundle` job downloads the artifact without rebuilding.
- [ ] Job summary records status and artifact URL/digest when present.
- [ ] Distinguish archive digest, JAR digest, and attestation subject digest.
- [ ] Retention aligns with org policy; releases go to an immutable repository.
- [ ] No secrets/private data logged in test reports or summaries.
- [ ] Optional signed attestation enabled only in trusted supported environments.
- [ ] Attestation verified by consumers when required by policy.
- [ ] Never call `SHA256SUMS` proof of a reproducible build.
- [ ] Multi-module/matrix policies defined before scaling up.
- [ ] Action majors and runner compatibility reviewed periodically.
- [ ] Run failures never masked as green via `continue-on-error`.

## 40. Acceptance Exercises with Answers

1. **Does a cache hit mean tests PASSED?** No.
2. **What is the QA Maven command in this lesson?** `./mvnw -B -ntp clean verify`.
3. **JDK baseline?** Java 17.
4. **JAR GAV?** `dev.learning.ci:traceable-math:1.0.0`.
5. **Test framework?** JUnit Jupiter 5.11.4.
6. **Test plugin?** Maven Surefire Plugin 3.2.5.
7. **Number of test invocations?** 5.
8. **What does the overflow test expect?** `ArithmeticException`.
9. **App stdout?** `3 + 4 = 7`.
10. **Where are test reports stored?** `target/surefire-reports`.
11. **Why does report upload use `always()`?** To keep evidence when tests/build FAIL.
12. **Why set reports missing=`warn`?** Compiler/Wrapper can fail before tests run.
13. **Why does binary upload use `success()`?** To block binaries if the QA gate FAILS.
14. **What happens if the binary path is wrong?** `test -s` and `if-no-files-found: error` fail the job.
15. **Why not cache `target/` as a verified binary?** It could serve stale outputs from another commit.
16. **What does `setup-java` `cache: maven` store?** Downloaded project/plugin artifacts and related caches depending on major version.
17. **Does `run_id` change on re-run of the same run?** No; `run_attempt` increments.
18. **Is `GITHUB_SHA` always the PR head SHA?** No; it depends on the event.
19. **Why record `checkout_sha`?** To identify the exact commit built on the runner.
20. **What does `SHA256SUMS` hash?** The individual files inside the binary bundle.
21. **Should `SHA256SUMS` hash itself?** No.
22. **Why use relative paths?** So verification still works after downloading into a new directory.
23. **Are the JAR SHA and GitHub archive digest identical?** No.
24. **Does `check-bundle` re-run the Maven build?** No.
25. **Why "build once, promote same bytes"?** To avoid publishing a binary different from the one tested.
26. **What does signed attestation add?** Provenance claims linking a trusted builder/workflow to the binary digest.
27. **Does attestation replace security scanning?** No.
28. **Should OIDC permissions be granted to untrusted PRs?** No when unneeded; this lesson confines them to the trusted `attest` job.
29. **What is cache poisoning?** An untrusted cache causing a trusted workflow to consume malicious artifacts.
30. **When tests fail, should the binary still upload?** No.
31. **When compilation fails, will XML reports definitely exist?** No.
32. **Does a summary showing 0 XML reports prove PASS?** No.
33. **What happens when an artifact exceeds retention?** It may no longer be downloadable; a separate release repository is needed.
34. **Is reproducibility proven automatically by a hash?** No.
35. **What must change when scaling to multi-module?** Report traversal, artifact selection, GAVs/digests, cache paths, and policies.
36. **How should matrix jobs name artifacts?** Uniquely by OS/JDK/module/run/attempt.
37. **Is a cache miss allowed to FAIL the build?** Only if dependencies cannot resolve; a cache miss by itself is not a correctness failure.
38. **What if `check-bundle` FAILS while `verify` PASSED?** The workflow still FAILS; do not promote.
39. **Should a JAR be published automatically from a PR?** Not in the baseline.
40. **Strongest conditions for a trusted release?** Passing QA, exact binary digest + source/run identity, and provenance/review per policy.

## 41. Official Reference Documentation

- [Maven Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `test`, `package`, `verify`, `install`/`deploy` phases.
- [Maven POM Reference](https://maven.apache.org/pom.html): GAV, dependencies, build plugins.
- [Maven Wrapper](https://maven.apache.org/tools/wrapper/): Maven version pinning.
- [Maven Wrapper Plugin — wrapper goal](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/wrapper-mojo.html): generating wrapper scripts.
- [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/): Java release.
- [Maven Surefire Plugin 3.2.5](https://maven.apache.org/surefire-archives/surefire-3.2.5/maven-surefire-plugin/): XML/TXT reports.
- [JUnit 5 User Guide](https://docs.junit.org/5.11.4/user-guide/): Jupiter tests.
- [actions/checkout](https://github.com/actions/checkout): checkout/permissions/ref behavior.
- [actions/setup-java](https://github.com/actions/setup-java): Java and Maven cache behavior.
- [setup-java Advanced Usage](https://github.com/actions/setup-java/blob/main/docs/advanced-usage.md): `cache-dependency-path` and `cache-read-only`.
- [actions/upload-artifact](https://github.com/actions/upload-artifact): artifacts, archive digest, retention.
- [actions/download-artifact](https://github.com/actions/download-artifact): artifact retrieval/checking.
- [GitHub Actions Contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts): `run_id`, `run_attempt`, `sha`.
- [GitHub Workflow Commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands): `GITHUB_STEP_SUMMARY`.
- [Artifact attestations with GitHub Actions](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations): signed provenance, OIDC.
- [actions/attest](https://github.com/actions/attest): attestation workflow.
- [GitHub CLI attestation verify](https://cli.github.com/manual/gh_attestation_verify): verifying provenance.
- [CycloneDX Maven Plugin](https://cyclonedx.github.io/cyclonedx-maven-plugin/): SBOM.
- [Java 17 Math.addExact](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html#addExact(int,int)): overflow check.

**Conclusion:** CI with caching is merely **faster**, not automatically more trustworthy. Truly traceable CI must establish clear source identity, run tests against the current run's checkout, retain Surefire reports on failures, upload binaries **only after the gate PASSES**, produce checksums and a manifest, and verify **the exact same artifact bytes** after download. Additional layers such as signed provenance, SBOMs, and reproducibility are applied per release policy and never replace testing and code review.
