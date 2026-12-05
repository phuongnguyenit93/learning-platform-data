# Tracking Application Version and Run Reproducibility

When a Spring Shell command produces wrong output or behaves differently between two executions, operations teams need to know which binary ran, which source built it, which configuration and data it used, and then reproduce that run.

To achieve this, track two layers of information:

- **Application provenance:** release version, Git commit, build time, Java version, dependencies, and artifact digest.
- **Per-run context:** invoked command, inputs, data snapshots, effective configuration, runtime environment, outcome, and exit code.

Spring Boot 3.3 provides `BuildProperties`, `GitProperties`, and Actuator `info` to expose build details. Spring Shell can use these beans in a command like `app version`. The application can also write a run manifest capturing the context of each execution.

## 1. Distinguishing Version, Build, and Run

The values below answer different questions:

| Value | Question Answered | Example |
|---|---|---|
| Application version | Which release is the user running? | `2.4.1` |
| Source revision | Which commit built the binary? | `8d2c4f1a...` |
| Build identifier | Which pipeline or build produced the artifact? | `release-2026.11.26-1842` |
| Artifact digest | What are the exact bytes of this binary file? | SHA-256 |
| Dependency set | Which libraries are packaged inside? | SBOM |
| Run ID | Which specific execution is this? | UUID |
| Correlation ID | Which logs/events belong to the same operation? | `job-7c1...` |

Do not rely solely on a version like `2.4.1` to identify a binary. Two artifacts can share the same version while coming from different commits, different dependencies, or different build pipelines.

A useful identifier set for a CLI application typically includes:

~~~text
Application version : 2.4.1
Git commit          : 8d2c4f1a7b...
Git branch          : release/2.4
Build ID            : release-2026.11.26-1842
Artifact SHA-256    : 2b7f...c91a
Java runtime        : 17.0.12
Run ID              : 4c8d...
~~~

Application version, Git commit, and Artifact SHA-256 identify the software build. Run ID identifies a single execution. Every command invocation can generate a new Run ID even though the binary has not changed.

## 2. Generating Build Metadata with Spring Boot

The Spring Boot Maven Plugin and Gradle Plugin can generate `META-INF/build-info.properties` containing group, artifact, name, and version. When this file is on the classpath, Spring Boot auto-configures a `BuildProperties` bean.

`BuildProperties` provides these methods:

- `getGroup()`: group ID.
- `getArtifact()`: artifact ID.
- `getName()`: project name.
- `getVersion()`: project version.
- `getTime()`: build timestamp, if present in metadata.

Build metadata is useful for an `app version` command, startup logs, error reports, and Actuator endpoints.

### 2.1. Maven: Generating build-info

Add the `build-info` execution to `spring-boot-maven-plugin`:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
            <executions>
                <execution>
                    <goals>
                        <goal>build-info</goal>
                    </goals>
                    <configuration>
                        <time>off</time>
                        <additionalProperties>
                            <java.version>${java.version}</java.version>
                        </additionalProperties>
                    </configuration>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

`build-info` creates a file under `target/classes/META-INF/build-info.properties` packaged with the application. `time` can be set to `off` or excluded via `excludeInfoProperties` if you do not want build time included in metadata.

In pipelines that need to record build time, you can retain `build.time`, though a stable timestamp is needed if the goal is byte-identical reproducible artifacts. Avoid arbitrarily embedding the current wall-clock time in build metadata files.

### 2.2. Gradle: Generating build-info

With the Spring Boot Gradle Plugin:

~~~groovy
springBoot {
    buildInfo {
        excludes = ['time']
    }
}
~~~

Or minimal configuration:

~~~groovy
springBoot {
    buildInfo()
}
~~~

By default, `buildInfo()` sets `build.time` to the current build time. This value changes on every build, preventing the task from staying up-to-date and altering the output. If artifact repeatability is a priority, exclude `time` as in the first example.

You can add stable properties such as a CI-provided build number, revision, or Java version. Only include normalized metadata containing no secrets or private build-machine details.

## 3. Recording the Git Commit

Version identifies the release, whereas Git commit identifies the source revision. Two builds with the same version can still come from two different commits.

Spring Boot auto-configures `GitProperties` if `git.properties` is at the classpath root. This bean provides:

- `getBranch()`: branch name.
- `getCommitId()`: full commit ID.
- `getShortCommitId()`: abbreviated commit ID.
- `getCommitTime()`: commit timestamp.

### 3.1. Maven: Generating git.properties

When using `spring-boot-starter-parent`, you can declare the Git Commit ID Plugin:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>io.github.git-commit-id</groupId>
            <artifactId>git-commit-id-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

The plugin generates `git.properties` from the repository at build time. You can configure the plugin to retain only needed fields. If a pipeline builds from a source archive lacking `.git`, supply the revision via CI-injected build metadata.

### 3.2. Gradle: Generating git.properties

Use the `gradle-git-properties` plugin:

~~~groovy
plugins {
    id 'com.gorylenko.gradle-git-properties' version '2.4.1'
}
~~~

The plugin writes `git.properties` into output resources. Restrict emitted properties to avoid bundling unnecessary environment details into the artifact.

### 3.3. Notes on Branch and Working Tree

The full commit ID identifies source more reliably than branch names. Branches can be renamed or deleted, and pipelines frequently check out in a detached HEAD state.

If building from a working tree with uncommitted changes, the commit ID does not fully describe the actual source. Release pipelines should enforce a clean working tree. If test builds from uncommitted changes are allowed, record the dirty status and the digest of the patch or source archive used.

Never write private patch contents into logs or run manifests. Store only identifiers and access-controlled artifact locations.

## 4. Displaying Version via a Spring Shell Command

Spring Shell does not require applications to keep a fixed version command. You can define `app version` so operators can inspect the running binary.

Example using `ObjectProvider` so the command still works when metadata has not been generated:

~~~java
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.boot.info.BuildProperties;
import org.springframework.boot.info.GitProperties;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class VersionCommands {

    private final ObjectProvider<BuildProperties> buildProperties;
    private final ObjectProvider<GitProperties> gitProperties;

    public VersionCommands(
            ObjectProvider<BuildProperties> buildProperties,
            ObjectProvider<GitProperties> gitProperties) {
        this.buildProperties = buildProperties;
        this.gitProperties = gitProperties;
    }

    @ShellMethod(key = "app version", value = "Display application version.")
    public String version() {
        BuildProperties build = buildProperties.getIfAvailable();
        GitProperties git = gitProperties.getIfAvailable();

        String version = build != null
                ? build.getVersion()
                : "unknown";
        String artifact = build != null
                ? build.getArtifact()
                : "unknown";
        String commit = git != null
                ? git.getCommitId()
                : "unknown";
        String branch = git != null
                ? git.getBranch()
                : "unknown";

        return """
                Application : %s
                Artifact    : %s
                Git commit  : %s
                Git branch  : %s
                """.formatted(version, artifact, commit, branch);
    }
}
~~~

After configuring build-info and git.properties, users can run:

~~~text
shell:>app version
Application : 2.4.1
Artifact    : inventory-shell
Git commit  : 8d2c4f1a7b...
Git branch  : release/2.4
~~~

If metadata does not exist yet, the command displays `unknown`. In release pipelines, make metadata mandatory to avoid shipping unidentified artifacts.

You can also display `build.getTime()` and `git.getCommitTime()` if your organization tracks timestamps. The two timestamps mean different things: when the artifact was built versus when the source was committed.

## 5. Using Actuator info When Management Endpoints Are Present

If the application includes `spring-boot-starter-actuator`, the `info` endpoint can expose build and Git metadata:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

Spring Boot automatically creates contributors when the corresponding data exists:

| Contributor | Data Source |
|---|---|
| `build` | `META-INF/build-info.properties` |
| `git` | `git.properties` |
| `env` | `info.*` properties |
| `java` | Java runtime details |
| `os` | Operating system details |

You can add application-managed metadata:

~~~yaml
info:
  app:
    name: inventory-shell
    owner: inventory-platform
    data-schema: "v5"
~~~

When needed, create a custom `InfoContributor` to add metadata. Never include passwords, tokens, URLs with credentials, sensitive environment variables, or the full runtime configuration in this endpoint.

`info` is not exposed over HTTP by default in standard configuration; only the `health` endpoint is exposed by default. When exposing `info`, restrict network access and apply proper authentication/authorization. To omit Git metadata, set `management.info.git.enabled=false`.

For CLIs without an HTTP server, an `app version` command is usually a better fit. Do not add Actuator solely to print a version if the application uses no other management features.

## 6. Distinguishing Reproducible Builds from Reproducible Runs

Two concepts are frequently confused:

| Concept | Goal | Verification |
|---|---|---|
| Reproducible build | Identical source, dependencies, and build environment produce byte-for-byte identical artifacts | Compare SHA-256 digests of independent artifacts |
| Reproducible run | Identical binary, inputs, configuration, and dependency state produce identical logical results | Replay with a run manifest and compare output |

A reproducible artifact does not guarantee a command produces identical results on every run. For example, commands using `LocalDate.now()`, random numbers, unstable collection ordering, or external API data can return different results.

Conversely, two runs can yield identical logical results even when artifacts differ by a few bytes, such as when build metadata embeds different build timestamps. That is why both binary provenance and execution context must be tracked.

## 7. Making Build Artifacts Reproducible

To produce identical artifacts across builds, control inputs that can vary:

- Source revision and working tree status.
- JDK and compiler versions.
- Gradle/Maven Wrapper and build plugin versions.
- Dependency versions—avoid version ranges or unlocked snapshots.
- File ordering inside archives and entry timestamps.
- Build metadata containing timestamps or build-machine paths.
- Locale, timezone, encoding, and environment variables used during the build.

### 7.1. Maven: Stable Output Timestamp

Maven supports `project.build.outputTimestamp` so archive packaging plugins use a deterministic timestamp:

~~~xml
<properties>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
~~~

The value above is a fixed example. In real pipelines, supply a stable timestamp derived from the source revision or release metadata. Do not set it to the current time on every build if you want byte-for-byte identical artifacts.

Verify packaging plugins support reproducible output. You can use the Maven Artifact Plugin to compare two builds:

~~~bash
./mvnw clean install
./mvnw clean verify artifact:compare
~~~

Comparing on the same machine catches unstable timestamps or archive entry ordering. For stronger verification, rebuild in an isolated environment from the same source and build instructions.

### 7.2. Gradle: Archive Ordering and Timestamps

With Gradle, configure archive tasks:

~~~groovy
import org.gradle.api.tasks.bundling.AbstractArchiveTask

tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
~~~

Gradle 9 enables these two settings for reproducibility by default. On earlier versions, explicit configuration avoids depending on per-version defaults.

Use the Gradle Wrapper and Java toolchains to pin build tool and JDK versions. Enable dependency locking if the project needs guaranteed identical dependency resolution across builds.

### 7.3. Keep Build Metadata from Breaking Repeatability

`build.time` easily makes artifacts differ. Gradle's `buildInfo()` uses the current time by default and forces the task to re-run every time. Exclude `time` if the artifact does not need it:

~~~groovy
springBoot {
    buildInfo {
        excludes = ['time']
    }
}
~~~

With Maven, use `time=off` or remove `time` via `excludeInfoProperties`. If a timestamp is still required, use a deterministic value shared across builds of the same source revision.

Build info can contain `version`, `commit`, and a stable `build ID`. Avoid embedding hostnames, usernames, workspace paths, or arbitrary timestamps when they do not serve traceability.

## 8. Computing Checksums and Storing SBOMs

After building an artifact, compute its SHA-256 digest to identify the exact distributed file:

~~~bash
sha256sum build/libs/inventory-shell.jar
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash .\build\libs\inventory-shell.jar -Algorithm SHA256
~~~

Store the digest in the release manifest or artifact repository. When downloading a binary to reproduce an issue, recompute its digest and verify it against the published value.

An SBOM describes components and dependency versions inside an artifact. Spring Boot supports generating CycloneDX SBOMs via Maven or Gradle plugins. Store the SBOM alongside the artifact so operations can identify which dependencies shipped in a release.

Artifact digests and SBOMs complement each other:

- Digest identifies the exact bytes of the file.
- SBOM describes the software components.
- Git commit identifies the source revision.
- Build ID identifies the pipeline that produced the artifact.

Do not substitute a version string or filename for a digest. Filenames can stay unchanged while contents change.

Digests are normally computed after packaging and stored in release manifests, artifact repositories, or container image metadata. You cannot embed the SHA-256 of the entire JAR inside the JAR itself and expect it to match, because adding the digest alters the bytes being hashed. If a command needs to show the digest, pipelines can supply it via external deployment metadata.

## 9. Creating a Run Manifest for Every Execution

To reproduce a run, save a record describing the execution context. You can name this record `run-manifest.json` or `run-manifest.yaml`.

Example:

~~~json
{
  "runId": "4c8d5b73-22a4-4d90-8a1d-0db0e1b9f610",
  "startedAt": "2026-11-26T15:00:00Z",
  "correlationId": "job-7c1...",
  "application": {
    "name": "inventory-shell",
    "version": "2.4.1",
    "gitCommit": "8d2c4f1a7b...",
    "artifactSha256": "2b7f...c91a"
  },
  "command": {
    "name": "report generate",
    "options": {
      "warehouse": "HN",
      "format": "csv"
    }
  },
  "inputs": [
    {
      "reference": "inventory-snapshot-2026-11-25",
      "sha256": "7a21...9f31"
    }
  ],
  "configuration": {
    "profile": "production",
    "fingerprint": "8f5c...1e2a"
  },
  "runtime": {
    "java": "17.0.12",
    "os": "Linux",
    "architecture": "amd64",
    "locale": "vi_VN",
    "timeZone": "Asia/Ho_Chi_Minh"
  },
  "determinism": {
    "clock": "2026-11-25T00:00:00Z",
    "randomSeed": 12345
  },
  "result": {
    "status": "SUCCESS",
    "exitCode": 0
  }
}
~~~

Fields in the manifest should be chosen by command type. Read-only reporting commands may need data snapshots, formats, and locales. Data-mutating commands may also need schema version, transaction references, and side-effect state.

### 9.1. Fields to Include in a Run Manifest

| Group | Suggested Fields | Reason |
|---|---|---|
| Identity | `runId`, `correlationId` | Locate logs and outputs of a single run |
| Application | version, commit, artifact digest | Identify the exact binary |
| Command | command name, sanitized options | Know which operation ran |
| Inputs | reference, checksum, dataset version | Restore identical input data |
| Configuration | profile, config fingerprint, feature flags | Restore application behavior |
| Runtime | Java, OS, architecture, locale, timezone | Spot environment differences |
| Determinism | clock, random seed | Control sources of non-determinism |
| External systems | API version, database schema, snapshot ID | Identify external dependencies |
| Result | status, exit code, output digest, duration | Compare outcomes |

Never store full environment variables or raw command lines. Record only allowlisted fields with credentials stripped.

### 9.2. Generating Run ID and Correlation ID

Generate a Run ID when the command starts:

~~~java
UUID runId = UUID.randomUUID();
~~~

Run ID identifies the execution, not a seed for deterministic output. Correlation ID can be propagated across services or logs when a command invokes multiple components.

Log events in structured form:

~~~java
log.info(
        "command.started runId={} correlationId={} command={}",
        runId,
        correlationId,
        "report generate");
~~~

At completion, log the same ID alongside status, duration, and exit code. Do not generate a fresh ID at every layer when the goal is linking an entire execution.

## 10. Hashing Inputs and Configuration

A file path alone does not identify input contents. A file can be replaced while keeping the same name. For input files, record both the reference and checksum.

Example computing SHA-256:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

public static String sha256(Path path) throws Exception {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");

    try (InputStream input = Files.newInputStream(path)) {
        byte[] buffer = new byte[8192];
        int read;
        while ((read = input.read(buffer)) != -1) {
            digest.update(buffer, 0, read);
        }
    }

    return HexFormat.of().formatHex(digest.digest());
}
~~~

For configuration, fingerprint only a selected, canonically sorted set of properties. Never hash the full `Environment` or secrets into a manifest digest; low-entropy secret values can be brute-forced.

A safe property set might include:

- Profile name.
- Schema version.
- Non-sensitive feature flags.
- Report format.
- Locale and timezone.
- Published processing limits.

If you need to verify configuration that contains sensitive values, compute an HMAC fingerprint using a separately protected key. Never put the HMAC key inside the artifact, logs, or run manifest.

## 11. Controlling Sources of Non-Determinism at Runtime

Even with identical binaries and inputs, outcomes can vary due to time, randomness, data ordering, or external systems.

| Source of Variance | Control Measure |
|---|---|
| `LocalDate.now()` / `Instant.now()` | Inject `Clock` and record the reference time |
| Random numbers | Use a recordable seed passed into the generator |
| Collection ordering | Sort by a stable key before computing or exporting |
| Default locale | Set locale explicitly |
| Default timezone | Set timezone explicitly |
| Default charset | Use UTF-8 or a declared charset |
| Changing database data | Use a snapshot ID or transaction-consistent export |
| Changing external APIs | Record version/response references or use fixtures on replay |
| Changing feature flags | Record relevant flag values in the manifest |
| Different working directory | Use explicit config paths and normalize input paths |
| Number rounding/formatting | Specify precision, scale, and locale |

Not every command requires strict determinism. For commands reading live operational systems, the goal may be reconstructing the exact inputs and dependency states rather than guaranteeing identical output.

### 11.1. Injecting Clock

Do not call `LocalDate.now()` directly in reproducible business logic. Inject `Clock`:

~~~java
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TimeConfiguration {

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
~~~

Service using the clock:

~~~java
import java.time.Clock;
import java.time.LocalDate;

public class ReportService {

    private final Clock clock;

    public ReportService(Clock clock) {
        this.clock = clock;
    }

    public LocalDate reportDate() {
        return LocalDate.now(clock);
    }
}
~~~

In tests or replays, supply a fixed clock:

~~~java
Clock replayClock = Clock.fixed(
        Instant.parse("2026-11-25T00:00:00Z"),
        ZoneOffset.UTC);
~~~

The manifest records the logical clock used. `startedAt` still records the actual wall-clock time of the run for investigation; `clock` records the business timestamp used in calculations.

### 11.2. Recording Seeds for Randomized Calculations

If an algorithm uses randomness, accept the seed from parameters or configuration:

~~~java
import java.util.Random;

long seed = 12345L;
Random random = new Random(seed);
~~~

Record the seed in the manifest if it is non-sensitive. Use the same algorithm and runtime version during replay, as random implementations or libraries can vary across versions.

Never use a fixed seed for security purposes such as generating tokens, passwords, or keys. Fixed seeds are strictly for reproducible computation.

## 12. Writing the Run Manifest in the Application

You can model the manifest with a Java record:

~~~java
import java.time.Instant;
import java.util.Map;

public record RunManifest(
        String runId,
        String correlationId,
        Instant startedAt,
        String applicationVersion,
        String gitCommit,
        String artifactSha256,
        String command,
        Map<String, String> safeOptions,
        String inputReference,
        String inputSha256,
        String configurationFingerprint,
        String javaVersion,
        String operatingSystem,
        String architecture,
        String locale,
        String timeZone,
        Instant logicalClock,
        Long randomSeed,
        String status,
        Integer exitCode,
        String outputSha256,
        Long durationMillis) {
}
~~~

A service responsible for writing the manifest using Jackson:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public class RunManifestWriter {

    private final ObjectMapper objectMapper;

    public RunManifestWriter(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    public void write(RunManifest manifest, Path target) throws IOException {
        Path absoluteTarget = target.toAbsolutePath();
        Files.createDirectories(absoluteTarget.getParent());
        objectMapper.writerWithDefaultPrettyPrinter()
                .writeValue(absoluteTarget.toFile(), manifest);
    }
}
~~~

The output path should be configurable and access-controlled. Filenames can include the Run ID to avoid overwriting previous runs' manifests.

In the command, generate the Run ID and pass the same context through the steps:

~~~java
import java.time.Clock;
import java.util.UUID;

@ShellMethod(key = "report generate")
public String generate(String input) {
    UUID runId = UUID.randomUUID();
    Instant startedAt = clock.instant();

    try {
        ReportResult result = reportService.generate(input);
        runRecorder.success(runId, startedAt, result);
        return "Report generated. Run ID: " + runId;
    }
    catch (RuntimeException ex) {
        runRecorder.failure(runId, startedAt, ex);
        throw ex;
    }
}
~~~

This example illustrates the flow only. In a real application, `runRecorder` needs the application version, Git commit, input hash, config fingerprint, and outcome. Store only sanitized options; never put raw input or secrets in the manifest.

If the command performs multiple side effects, record states like `STARTED`, `SUCCESS`, `FAILED`, or `PARTIAL` and update the manifest once the outcome is known. Avoid recording `SUCCESS` before transactions or external tasks complete.

## 13. Reproducing a Run

Given a Run ID and manifest, the reproduction workflow can proceed in order:

1. Obtain the artifact matching the exact version and Git commit.
2. Compute the artifact's SHA-256 and compare it against the manifest digest.
3. Restore matching dependencies/SBOM and runtime.
4. Fetch the input snapshot and verify its checksum.
5. Restore allowlisted configuration properties and verify the fingerprint.
6. Set the recorded locale, timezone, Clock, and random seed.
7. Run the exact command with sanitized options.
8. Collect the new output, exit code, logs, and manifest.
9. Compare the logical outcome with the original run.

For commands with side effects, never replay directly against production. Use an isolated environment, database snapshot, or mocked external systems to avoid deleting, sending, or writing data a second time.

### 13.1. Comparing Output

Not every byte of output needs to match. Terminal output may contain timestamps, Run IDs, ANSI colors, or processing durations. Separate:

- **Business output:** report data, computed results, record lists.
- **Operational info:** Run ID, runtime timestamps, host, and duration.
- **Presentation info:** ANSI colors, tables, padding, and line wrapping.

When verifying reproducibility, compare normalized business output. If output is JSON, canonicalize key order and strip varying operational fields before hashing.

Never strip semantically meaningful business fields just to force two outputs to match. Document normalization rules explicitly in tests.

## 14. Using Run Metadata in Logs and Error Reports

Every important log line in a run should carry the same Run ID or Correlation ID:

~~~java
log.info(
        "report.completed runId={} rows={} outputRef={}",
        runId,
        result.rowCount(),
        result.outputReference());
~~~

When handling errors:

~~~java
log.error(
        "report.failed runId={} errorType={}",
        runId,
        ex.getClass().getSimpleName());
~~~

Users can send the Run ID to operations. Operations uses the ID to locate the related manifest, logs, and artifact. CLI messages do not need to show stack traces or internal details.

Never use a Run ID as authentication or an access token. It is a tracing identifier, not a secret or credential.

## 15. Verifying Reproducible Builds

Build reproducibility can be verified with these steps:

| Step | Action | Expected Result |
|---|---|---|
| 1 | Check out the same commit in two independent workspaces | Identical source revision |
| 2 | Use the same JDK, Wrapper, plugins, and dependency lock | Identical toolchain |
| 3 | Use the same build arguments and output timestamp | Identical build inputs |
| 4 | Build the artifact in both workspaces | Two independent artifacts |
| 5 | Compute SHA-256 | Digests must match |
| 6 | If different, use diffoscope or inspect archive entries | Identify changed files/metadata |

Rebuilding on the same machine is an initial check. Stronger verification uses separate workspaces or containers to detect dependencies on usernames, current directories, timezones, file permissions, or environment variables.

## 16. Testing Run Reproducibility

Write tests for both metadata and behavior:

| Test | What to Verify |
|---|---|
| Version command | Displays accurate version, artifact, and commit |
| Missing build metadata | Clearly reports missing metadata state |
| Git metadata | Commit ID is read properly from `git.properties` |
| Run ID | Each run receives a unique ID consistent across logs |
| Run manifest | Includes input reference, config fingerprint, and runtime |
| Secret redaction | Passwords/tokens never appear in manifests or logs |
| Input checksum | Identical file produces identical SHA-256 |
| Clock replay | Identical Clock and input produce the same business date |
| Random seed | Identical seed produces the same sequence with the same algorithm |
| Deterministic ordering | Identical data produces identical output order |
| Replay integration | Replaying from a manifest yields equivalent business results |
| Artifact reproducibility | Two independent builds yield the same digest when configured |

Replay tests should use fixed fixtures or snapshots. If a test connects to a live changing database or API, its results cannot serve as proof of determinism.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Recording only application version | Cannot distinguish two binaries with the same version | Record commit ID and artifact digest |
| Not generating `build-info.properties` | `BuildProperties` has no data | Enable Maven `build-info` or Gradle `buildInfo()` |
| Not generating `git.properties` | Cannot trace back to source revision | Configure Git Commit ID Plugin or gradle-git-properties |
| Building from a dirty working tree | Commit ID does not fully reflect source | Enforce clean trees or record dirty state and patch digest |
| Leaving changing `build.time` enabled | Artifact/task outputs are non-repeatable | Exclude `time` or use a fixed timestamp |
| Comparing only JAR filenames | Same filename can have different contents | Compare SHA-256 digests |
| Not saving input snapshots | Cannot restore exact input data | Record input references and checksums |
| Logging the full command line | Can leak passwords/tokens | Allowlist options and redact |
| Hashing full config containing secrets | Digest can aid guessing sensitive values | Fingerprint safe config subset or use HMAC |
| Calling system clock directly in business logic | Replay results vary by date or timezone | Inject Clock and record logical time |
| Using random without saving seed | Results cannot be reproduced | Pass and store seeds for replayable computations |
| Replaying side-effect commands on prod | Creates duplicate data or repeats actions | Use snapshots/isolated environments |
| Logging Run ID only in the first line | Hard to correlate logs in other services | Propagate correlation context throughout |
| Exposing full Actuator info | Leaks build and internal details | Restrict endpoints, authenticate, and filter fields |

## 18. Recommended Operational Workflow

1. Assign a clear application version to every release.
2. Embed build-info and Git metadata into artifacts.
3. Verify a clean source tree before release.
4. Pin JDK, build tools, plugins, and dependencies.
5. Configure archive reproducibility and stable timestamps.
6. Generate SHA-256 checksums and SBOMs after builds.
7. Provide an `app version` command so users can inspect binaries.
8. Generate a Run ID for every important command execution.
9. Write a run manifest capturing artifact, commit, inputs, config fingerprint, and runtime.
10. Log with Run ID/Correlation ID while stripping sensitive data.
11. Use Clock, seeds, and snapshots when results need to be replayed.
12. Test two independent builds and replay representative manifests.

## 19. Summary

Tracking application versions requires more than a version string. Spring Boot 3.3 can populate `BuildProperties` from `META-INF/build-info.properties` and `GitProperties` from `git.properties`. Use them to show version and commit via an `app version` command, or expose them through Actuator `info` when properly secured.

Run reproducibility requires identifying the binary by commit and SHA-256, saving input references/checksums, sanitized configuration, runtime details, logical timestamps, random seeds, and outcomes. Distinguish reproducible builds from reproducible runs: one verifies artifacts byte-for-byte, while the other verifies behavior when replayed with the same context.

With build metadata, SBOMs, checksums, and run manifests in place, operations teams can pinpoint the binary, restore inputs and configuration, replay in a safe environment, and compare results to uncover root causes of discrepancies.

## References

- [Spring Boot 3.3 — Generate Build Information and Git Information](https://docs.spring.io/spring-boot/3.3/how-to/build.html) — generating BuildProperties, GitProperties, build-info, and git.properties with Maven/Gradle.
- [Spring Boot 3.3 — BuildProperties API](https://docs.spring.io/spring-boot/3.3/api/java/org/springframework/boot/info/BuildProperties.html) — group, artifact, version, and build time.
- [Spring Boot 3.3 — GitProperties API](https://docs.spring.io/spring-boot/3.3/api/java/org/springframework/boot/info/GitProperties.html) — branch, commit ID, and commit time.
- [Spring Boot 3.3 — Actuator Endpoints](https://docs.spring.io/spring-boot/docs/3.3.0-M1/reference/html/actuator.html) — Git and build information in the info endpoint.
- [Spring Boot 3.3 — Gradle Plugin: Integrating with Actuator](https://docs.spring.io/spring-boot/3.3/gradle-plugin/integrating-with-actuator.html) — build-info properties and excluding build.time for repeatability.
- [Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html) — project.build.outputTimestamp, artifact comparison, and independent builds.
- [Gradle — Reproducible Archives](https://docs.gradle.org/current/userguide/working_with_files.html#sec:reproducible_archives) — fixed timestamps and deterministic file ordering in archives.
- [Spring Boot — Generate a CycloneDX SBOM](https://docs.spring.io/spring-boot/how-to/build.html) — generating SBOMs with Maven or Gradle.
- [Reproducible Builds](https://reproducible-builds.org/) — principles and methods for verifying reproducible artifacts.
