# Choosing a Fallback Execution Strategy When the Cache Cannot Be Used

HotSpot's **AOT cache** helps reduce startup and warm-up times, but it is an **optional optimization**. A Java 25 application must continue functioning correctly when the cache is missing, unreadable, or incompatible with the current application, JDK, or platform. The critical deployment decision is choosing between **automatic fallback** and **fail-fast to detect configuration errors**, while ensuring logs and metrics are clear enough to show whether the JVM used the cache or fell back to the standard execution path.

This lesson belongs to the **AOT Operations** chapter of the **Java 25** (`JAVA_VERSION_JAVA25`) module, under the topic **"Choosing a Fallback Execution Strategy When the Cache Cannot Be Used"**. The content uses current JDK 25 AOT options, distinguishes `auto`, `on`, `off`, `record`, and `create`, and covers diagnosis, deployment, testing, and rollback. The scope prioritizes practices applicable in modern Java; legacy workflows are not used as default options.

## 1. Operational Principle: The Cache Does Not Determine Application Correctness

When an AOT cache cannot be loaded, the JVM can still launch the application through the standard runtime mechanism: loading classes, linking, executing bytecode, and JIT compiling based on runtime conditions. The application may lose some startup/warm-up benefits, but it **must not lose business functionality** simply because the cache is absent.

```mermaid
flowchart TD
    A["Launch Java 25 JVM"] --> B{"AOT cache configured?"}
    B -->|Yes| C["JVM attempts to load cache"]
    B -->|No| D["Run with standard runtime configuration"]
    C --> E{"Cache valid and compatible?"}
    E -->|Yes| F["Use AOT cache"]
    E -->|No, AOTMode=auto| G["Log reason and fall back"]
    E -->|No, AOTMode=on| H["Report error and stop JVM"]
    G --> I["Run without AOT cache"]
    D --> I
    F --> J["Readiness and serve requests"]
    I --> J
```

Goals of fallback design:

- **Availability:** a corrupted or missing cache does not halt the production application when fallback is the chosen policy.
- **Observability:** it is detectable that the cache was not used, along with the reason and impact on startup/warm-up.
- **Predictability:** business functionality, security settings, and transactions do not change merely because the cache was skipped.
- **Recoverability:** cache artifacts can be fixed or rolled back to a known-good image/config without changing application code.

The cache is an optimization. It is not a source of business data, not a database replica, and not a prerequisite for authentication or authorization to work.

## 2. Understanding JDK 25 AOT Modes Precisely

JDK 25 provides five values for the `-XX:AOTMode` option:

| Mode | Meaning | When cache cannot be used | Suitable role |
| --- | --- | --- | --- |
| `auto` | Default mode; JVM automatically selects record/on/off based on options and cache availability | **Continues running without cache** if cache loading fails | Production requiring resilience |
| `on` | Production mode requiring an attempt to load the AOT cache | JVM prints an error and **exits immediately** if loading fails | CI/staging or fail-fast diagnostics |
| `off` | Does not use the AOT cache | Runs without cache; other AOT command-line options are ignored | Baseline, intentional rollback, testing |
| `record` | Training phase, running the application to record AOT configuration data | Not a production fallback mode | Generating training data |
| `create` | Assembly phase, reading AOT configuration to create the cache | Does not run the application in this phase | Creating the cache file before production |

**Important distinctions:**

- `auto` is the option recommended by Oracle for production, especially when the command line may be modified by launch scripts or deployment environments.
- `on` does not mean "enable AOT more safely." It is a fail-fast mode to verify that the cache and options are compatible.
- `off` is an intentional way to disable AOT; it does not attempt the cache and fall back, instead skipping the cache from the start.
- `record` and `create` belong to the cache-creation pipeline, not to a production instance serving requests when a cache is missing.

### Behavior of `auto` depends on options

According to Java 25 launcher documentation, when `-XX:AOTMode` is omitted, the default is `auto`:

1. If `-XX:AOTCacheOutput=...` is present, the JVM switches to `record` for training and performs assembly according to the corresponding workflow.
2. If `AOTCacheOutput` is absent and a loadable AOT cache exists, the JVM switches to `on` for a production run.
3. If no loadable cache exists, the JVM switches to `off` and runs without a cache.

With an explicitly deployed cache file, specify `-XX:AOTCache=...` to identify the artifact the instance should attempt to load. Do not mix `AOTCache` and `AOTCacheOutput` in the same invocation; these two options are mutually exclusive.

## 3. Choosing a Production Policy: Prefer `auto`

Example production command:

```bash
java \
  -XX:AOTMode=auto \
  -XX:AOTCache=/opt/shop/cache/shop.aot \
  -Xlog:aot \
  -jar /opt/shop/app/shop-service.jar
```

If the cache loads successfully, the JVM uses the AOT artifacts. If the file is missing, inaccessible, or incompatible, the JVM logs diagnostic information and continues running without the AOT cache. Startup/warm-up may then be slower, yet the application must still achieve readiness and serve requests properly.

This policy is appropriate when:

- The cache is a rebuildable build artifact.
- The application can serve via the standard runtime.
- Service availability is more critical than forcing every instance to use the cache.
- The launch command may be affected by the environment, container entrypoint, or platform operator.

**Do not ignore cache miss warnings silently.** Fallback preserves availability, while logs, metrics, and operational alerts must indicate that the optimization is inactive. If every rollout falls back, AOT benefits are lost even though the service remains green.

### When is `on` needed?

Example of strict checking in CI or staging:

```bash
java \
  -XX:AOTMode=on \
  -XX:AOTCache=build/aot/shop.aot \
  -Xlog:aot \
  -jar build/libs/shop-service.jar
```

If the cache fails to load, the JVM prints an error and stops immediately. This is helpful for catching:

- The cache was not packaged or the path is wrong.
- The cache was created from a different JDK release or application.
- The cache is incompatible with the OS/CPU or JVM options.
- The cache-creation pipeline does not match the image-building pipeline.

Do not use `on` as the production default merely to "ensure AOT is used." A single cache artifact mistake can turn a rollout into an outage even when the application could run normally without the cache.

## 4. Choosing `off` as an Intentional Fallback

When AOT must be disabled during a rollout or incident, use:

```bash
java \
  -XX:AOTMode=off \
  -jar /opt/shop/app/shop-service.jar
```

`off` does not attempt to load a cache file. It is useful when:

- Investigating whether a bug is related to the AOT cache.
- Needing to revert to a known-working runtime path to restore service.
- Benchmarking a non-AOT baseline with the exact same JDK and artifact.
- Temporarily suspending AOT after a cache-generation pipeline failure.

This is an **intentional operational fallback**, not necessarily a permanent end state. Once the issue is resolved, `auto` can be re-enabled with a newly verified cache.

If the launch script includes other AOT options, remember that in `off` mode the remaining AOT options are ignored. Therefore, when switching modes, review both the command line and logs to avoid mistakenly assuming the cache is still in use.

## 5. Common Causes of Cache Load Failure

Oracle JDK 25 identifies the primary categories of causes:

| Category | Example | Verification step |
| --- | --- | --- |
| Incompatible application | Different `-jar`, classpath, module path, or artifact build | Compare build ID, checksum, and dependency graph |
| Different JDK release | Training with one JDK release, production with another | Compare `java -version`, vendor/build, and pipeline |
| Different platform | Training on Linux x86_64, production on ARM64 or another OS | Compare OS image, architecture, and runtime platform |
| Missing cache | Wrong path, unmounted volume, unpackaged file | Check file, mounts, working directory |
| No access permissions | User running JVM cannot read file or parent directory | Check owner, permissions, read-only mounts |
| Incompatible JVM options | Certain options/agents alter class loading or runtime assumptions | Compare training and production options; read AOT logs |
| Corrupted or incomplete artifact | Interrupted cache upload/download, wrong artifact | Check size/checksum and rebuild from a trusted pipeline |

**Do not assume every cache miss means a corrupted cache.** A completely valid cache can be incompatible because the JDK, application artifact, OS/CPU, or JVM options differ. Start with `-Xlog:aot` messages and verify provenance before rebuilding the cache.

### Cache incompatibility differs from an application error

If `AOTMode=auto` falls back and the application launches successfully, that proves the **uncached runtime can run**. It does not prove the cache loaded, nor does it prove all business functionality works. Verify readiness, smoke tests, and business metrics after startup.

If the application still fails when running with `AOTMode=off`, the cause likely lies in code, configuration, dependencies, database, or the general runtime; do not continue blaming the AOT cache.

## 6. Diagnosing with `-Xlog:aot`

This is the first step to determine whether the JVM loaded the cache or fell back:

```bash
java \
  -XX:AOTMode=auto \
  -XX:AOTCache=/opt/shop/cache/shop.aot \
  -Xlog:aot \
  -jar /opt/shop/app/shop-service.jar
```

Inspect the logs to determine:

- Whether the JVM found the cache at the expected path.
- Whether the cache loading process started.
- What compatibility reason caused the cache to be rejected.
- Whether the JVM continued in uncached mode or loaded successfully.

Exact log messages may vary across JDK builds. Do not write automation that depends on a single exact log sentence without verifying its stability in the running version.

### Comparing three purposeful runs

| Run | Options | Goal |
| --- | --- | --- |
| A | `-XX:AOTMode=auto -XX:AOTCache=shop.aot -Xlog:aot` | Determine whether cache loaded or fell back |
| B | `-XX:AOTMode=on -XX:AOTCache=shop.aot -Xlog:aot` | Turn compatibility errors into startup failures in staging |
| C | `-XX:AOTMode=off` | Run uncached baseline for comparison |

Do not run the three configurations concurrently on the same port/database or shared data if they produce side effects. Use isolated environments, separate data fixtures, and the same build for comparison.

## 7. Designing a Launch Script with Clear Fallback

A launch script should:

1. Identify the application artifact and matching cache from the same release.
2. Check basic deployment details (files, read permissions, build metadata).
3. Run the JVM in `auto` mode for production.
4. Enable AOT logging at an appropriate level to determine cache hit/miss.
5. Avoid infinite automatic restart loops merely because of a cache miss.
6. Allow operators to switch to `off` during an incident without modifying code.

Shell example:

```bash
#!/usr/bin/env bash
set -eo pipefail

APP_JAR="/opt/shop/app/shop-service.jar"
AOT_CACHE="/opt/shop/cache/shop.aot"

if [[ ! -r "$APP_JAR" ]]; then
  echo "Application artifact is missing or unreadable" >&2
  exit 1
fi

if [[ "$AOT_DISABLED" == "true" ]]; then
  exec java -XX:AOTMode=off -jar "$APP_JAR"
fi

# auto allows the JVM to continue if the cache cannot be loaded.
exec java \
  -XX:AOTMode=auto \
  -XX:AOTCache="$AOT_CACHE" \
  -Xlog:aot \
  -jar "$APP_JAR"
```

This script intentionally **does not gate enabling `auto` on whether the cache file exists**. If the file is absent, the JVM in `auto` mode can still fall back according to policy and log the reason. To distinguish a missing cache from a cache load failure, add separate checks or telemetry, but never turn a missing cache into a restart loop.

`AOT_DISABLED` is an illustrative operational flag. In production, manage it via deployment configuration or a feature flag with auditing, access control, and clear rollback; avoid letting end users inject arbitrary JVM options.

## 8. Cache Artifacts: Paths, Permissions, and Provenance

The cache should be managed as a **build artifact tied to a specific release**, not a temporary file arbitrarily overwritten by each instance.

| Attribute | Recommended policy |
| --- | --- |
| Artifact name | Include app/build/JDK/platform, e.g., `shop-2026.11-jdk25-linux-x64.aot` |
| Creation source | Trusted pipeline, same commit/dependencies as deployed app |
| File permissions | Production JVM needs read-only access; cache-building pipeline holds separate write access |
| Storage | Registry/artifact store with checksums and retention |
| Deployment | Bundle cache with release or mount read-only at the exact path |
| Rollback | Retain the cache matching the previous release; do not reuse a cache from another release |
| Access control | Do not allow untrusted users to replace the cache at the production path |

The cache is not a secret store, yet it remains part of the software supply chain. Only deploy caches generated from controlled builds; verify checksums and provenance. If a file is replaced by an untrusted artifact, do not "try running it just to see" in production.

### Do not embed a single cache into an image shared across all platforms

The cache is tied to the **application, JDK release, OS, and CPU architecture**. If the same application has Linux x86_64, Linux ARM64, and Windows images, the pipeline must produce an appropriate cache for each target. Do not put a single cache file into a shared manifest expecting every instance to use it.

## 9. Checking JVM Option Differences Between Training and Production

A successfully created cache is not guaranteed to load in production. Options that modify class loading, instrumentation, or the module graph can render the cache incompatible.

Store and compare:

- JDK vendor/build and JVM flags.
- `-javaagent`, JVMTI agents, and bytecode instrumentation.
- `--module-path`, `--add-modules`, `--patch-module`, `--upgrade-module-path`, and module options.
- `-classpath`/`-jar`/artifact dependencies.
- Relevant AOT/CDS options, including `-XX:+AOTClassLinking` if used by the pipeline.

Do not conclude that all agents break the cache; inspect the logs and JEP 483/JDK 25 documentation for the specific scenario. If an agent is present only in production, run training with the matching configuration or reassess whether a cache is needed for those instances.

### Using `-XX:AOTMode=on` in CI to detect drift

A useful verification step:

```bash
java \
  -XX:AOTMode=on \
  -XX:AOTCache=artifacts/shop.aot \
  -Xlog:aot \
  -jar artifacts/shop-service.jar \
  --smoke-test
```

Here `--smoke-test` is an illustrative application argument, not a Java option. CI needs a real verification entry point or a separate test harness. If the cache fails to load, `on` fails the check so the pipeline does not release an artifact already known to be incompatible.

Do not run a smoke test that mutates a production database or sends real emails/payments just to verify the cache.

## 10. Fallback Does Not Replace Readiness and Health Checks

When the JVM falls back to the uncached runtime, the service may require a longer warm-up time. Readiness must reflect **business serving capability**, not merely that the process exists.

| Signal | What to observe | Distinction |
| --- | --- | --- |
| JVM startup | Time from process start to app initialization | Cache load/fallback can affect this |
| Readiness | When the service accepts traffic | Do not mark ready too early if dependencies are unready |
| First useful request | Latency of the first business request | A fast health endpoint does not guarantee business paths are warm |
| Warm-up | Latency/throughput over time after startup | Distinguish startup benefits from JIT warm-up |
| Cache status | AOT logs or supported management info | Know whether the instance used the cache or fell back |
| Error rate | HTTP 5xx, timeouts, message failures | Ensure a cache miss does not mask application errors |

If a cache miss slows down readiness, adjust startup budgets/probes based on actual measurements. **Do not increase timeouts indefinitely** and do not bypass health checks just to push a rollout through.

## 11. Metrics and Alerting for Fallback

Not every application exposes built-in AOT cache metrics under the same name or format. Rely on information actually available from JDK 25 and platform telemetry. If direct metrics are unavailable, classify outcomes from standardized startup logs at the deployment layer.

An operational dashboard should answer:

| Question | Signal |
| --- | --- |
| How many instances loaded the cache successfully? | Cache-load outcome by instance/build |
| How many instances fell back? | AOT mode/outcome from startup logs |
| Why did the cache miss? | Reason category: missing, permission, app mismatch, JDK mismatch, platform, JVM options |
| How did fallback affect startup? | Startup-to-ready and first-useful-request latency |
| Does the application have business errors? | HTTP error rate, consumer failures, dependency timeouts |
| Was the exact cache artifact deployed? | Cache checksum/build ID/platform in deployment metadata |

Example standardized log schema:

```json
{
  "event": "aot_cache_load",
  "service": "shop-service",
  "buildId": "build-2026-11-27",
  "jdkRelease": "25",
  "platform": "linux-x86_64",
  "outcome": "fallback",
  "reason": "cache_not_readable"
}
```

This is an **illustrative schema**, not actual JVM log output. Avoid parsers coupled to full internal message text. Standardize error categories in the startup observer or log processor while retaining bounded raw diagnostics for deep investigation.

**Do not attach unbounded values such as build ID, instance ID, or cache path as metric tags if they create high cardinality.** Use deployment inventory/logs for drill-down, while keeping aggregate metrics grouped by service, environment, outcome, and bounded reason categories.

## 12. Incident Response Workflow When the Cache Fails to Load

```mermaid
flowchart TD
    A["Instance startup"] --> B{"AOT cache loaded?"}
    B -->|Yes| C["Monitor startup/warm-up normally"]
    B -->|No, auto| D["Service continues without cache"]
    D --> E["Record fallback and reason"]
    E --> F{"Readiness achieved within budget?"}
    F -->|Yes| G["Serve traffic, investigate cache artifact"]
    F -->|No| H["Handle startup/dependency/app issue"]
    G --> I["Compare JDK, app, OS/CPU, JVM flags, file permissions"]
    I --> J["Create new cache or roll out without cache"]
    J --> K["Verify with on in staging, deploy auto in production"]
```

### Ordered runbook

1. **Confirm the instance is falling back:** inspect `-Xlog:aot`, build ID, and cache path.
2. **Assess availability:** has the service reached readiness? Are error rates and dependencies normal?
3. **Inspect the cache file:** exists, right path, right checksum, readable by the JVM's user.
4. **Cross-check provenance:** app artifact, JDK release/vendor, OS/CPU architecture, and JVM options.
5. **Reproduce with `AOTMode=on` in staging:** confirm whether fail-fast reproduces and read diagnostics.
6. **Compare against `AOTMode=off` baseline:** determine whether the error persists without AOT.
7. **Restore:** use `auto` or `off` per policy; do not force production to use a broken cache.
8. **Recreate the cache:** train and assemble from the exact build/platform; verify the cache before rollout.
9. **Canary:** deploy to a small subset, confirming cache hits, startup, and request latency.
10. **Close the incident:** document root cause, affected instance scope, SLO impact, and pipeline changes to prevent recurrence.

If `AOTMode=off` also fails, stop investigating the cache and pivot to startup/application/dependency diagnostics. Continuing to delete and regenerate the cache will not fix that root cause.

## 13. Rollout and Rollback Strategy

A cached release should be deployed as an **artifact pair**: application artifact + AOT cache sharing provenance. Rollouts can follow these stages:

| Stage | Configuration | Promotion criteria |
| --- | --- | --- |
| CI | `on` with newly created cache | Cache loads successfully, smoke tests pass |
| Staging | `on` and `auto` in two test passes | Clearly verify both fail-fast and fallback behavior |
| Canary | `auto` | Accurate cache hits, startup/latency within thresholds |
| Production rollout | `auto` | Fallback rate low or explained; SLOs met |
| Incident rollback | `off` or previous release artifacts with `auto` | Service recovers; cache provenance accurate |

### Rollback options

- **Disable cache with `off`:** useful when suspecting the cache causes a discrepancy and wanting to restore the non-AOT path on the same JDK/app.
- **Revert to previous release:** use the application artifact and cache created for that release; do not mix a new cache with an old app.
- **Redeploy with `auto` and remove broken cache path:** the JVM runs without a cache if no suitable artifact exists; record the reason in deployment metadata.

Do not automatically retry startup repeatedly to "wait for the cache to appear." A missing cache is typically a packaging/mounting/deployment problem, not a transient error that repeated restarts will resolve.

## 14. Testing Fallback Scenarios

| ID | Scenario | Config/action | Expected result |
| --- | --- | --- | --- |
| F01 | Valid cache | `auto` + cache matching build | JVM uses cache and app starts |
| F02 | Missing cache | `auto` + non-existent path | JVM falls back, app can still start |
| F03 | Unreadable cache | `auto` + restricted permissions | Fallback, logs state access error |
| F04 | JDK release mismatch | Cache from different release | Cache unused; `auto` continues if load fails |
| F05 | Different OS/CPU | Cache built on another platform | Cache unused; verify platform mismatch |
| F06 | Different app/classpath | Changed dependency or JAR | Cache rejected or unsuitable |
| F07 | Incompatible JVM option | Added option/agent known to interfere | Diagnostics indicate cache cannot be used |
| F08 | Mode `on` with broken cache | Fail-fast staging | JVM exits with load error |
| F09 | Mode `off` | Omit cache | App runs without AOT cache |
| F10 | Cache hit, yet app has business error | Run smoke/integration tests | Do not confuse cache hit with app correctness |
| F11 | Fallback slows readiness | Measure startup and readiness | Probe budget reflects real times, no restart loop |
| F12 | Rollback | Deploy prior artifact pair or `off` | Service recovers, cache provenance accurate |

Mismatch tests must run in an isolated environment. **Do not corrupt a production cache or alter permissions on a live instance** to simulate failure cases.

## 15. Hands-On Exercise: Building a Fallback Policy for `shop-service`

### Context

The `shop-service` application runs Java 25 and has an AOT cache built by the pipeline. After a deployment, some instances start up slower than usual. Logs show the cache failed to load on a group of ARM64 nodes, whereas the pipeline only generated a cache for Linux x86_64.

Goal: keep the service available, identify the cause, and adjust the pipeline so each platform receives a matching cache.

### Tasks

1. **Check policy:** verify whether production uses `AOTMode=auto` or `AOTMode=on`; if using `on`, explain the rollout risk.
2. **Collect provenance:** record build ID, JDK release/vendor, OS/CPU, classpath/module path, cache path, and JVM options.
3. **Confirm fallback:** enable `-Xlog:aot`, verify whether the instance continues running without the cache or exits.
4. **Assess readiness:** compare startup-to-ready, first useful request, p95/p99, and error rate between x86_64 and ARM64.
5. **Reproduce in staging:** run the x86_64 cache on an ARM64 target using `on` mode to confirm the mismatch in a controlled manner.
6. **Compare baseline:** run the same application artifact on ARM64 with `AOTMode=off` to verify the uncached application works.
7. **Fix pipeline:** generate separate caches per OS/CPU/JDK/build, attaching metadata and checksums.
8. **Verify artifacts:** use `on` in CI/staging to fail fast when a cache targets the wrong platform.
9. **Production canary:** use `auto`, confirm cache hits on the right targets, and ensure the service meets SLOs.
10. **Write runbook:** stipulate that on a cache miss, keep the service running, emit an alert, investigate provenance, and rebuild the cache.

### Report template

| Item | Linux x86_64 | Linux ARM64 |
| --- | --- | --- |
| JDK vendor/build | Not measured | Not measured |
| Application build ID | Not recorded | Not recorded |
| Cache artifact/platform | Not verified | Not verified |
| Cache load outcome | Not measured | Not measured |
| Startup-to-ready | Not measured | Not measured |
| First useful request | Not measured | Not measured |
| Error rate/p95/p99 | Not measured | Not measured |
| Fallback policy | Not verified | Not verified |

Do not fill in fabricated numbers. Record commands, build IDs, sanitized logs, and workload conditions so others can reproduce them.

### Completion criteria

- Correctly explain differences among `auto`, `on`, `off`, `record`, and `create`.
- Demonstrate the application still runs uncached when production fallback triggers.
- Identify the reason for a cache miss using `-Xlog:aot` and provenance.
- Avoid using caches built for the wrong OS/CPU/JDK/build.
- Have CI fail-fast, production fallback, and executable rollback procedures.
- Measure startup/readiness/first-request and confirm the service meets SLOs under both cache hit and cache miss.

## References

- [Oracle JDK 25 — The java Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `auto`, `on`, `off`, `record`, `create` modes, causes of cache load failure, and fallback behavior.
- [JEP 483 — Ahead-of-Time Class Loading and Linking](https://openjdk.org/jeps/483): consistency between training and production, cache compatibility limits.
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): simplifying AOT cache commands in Java 25.
- [Oracle JDK 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): diagnostic and JVM control tool during training workflows.
- [Oracle Java 25 Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): AOT changes in JDK 25.

**Conclusion:** When an AOT cache cannot be used, production should generally choose **`AOTMode=auto`** so the JVM logs the cache miss and continues running without the cache. Use **`on`** in CI/staging to catch mismatches early, and **`off`** when needing a baseline or intentional rollback. Diagnose with `-Xlog:aot`, cross-check app/JDK/OS/CPU/JVM options and cache provenance, and then verify readiness alongside SLOs. A well-operated system must preserve correctness and availability whenever AOT optimizations are temporarily unavailable.
