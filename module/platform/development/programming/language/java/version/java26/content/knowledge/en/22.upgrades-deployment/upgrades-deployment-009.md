# Packaging the Runtime, Rolling Out Incrementally, and Monitoring Results

Deploying Java 26 applications requires managing both the application and the runtime executing it. A new JAR alone is insufficient if production still runs an older JDK, lacks modules, misses providers loaded via `ServiceLoader`, or retains a custom runtime missing security patches. A sound workflow produces reproducible artifacts, tests on the exact target runtime, shifts a fraction of traffic to the new release first, monitors metrics, and keeps a path back to a known-good release.

JDK 26 provides `jlink` to assemble runtime images containing only needed modules and `jpackage` to bundle the application and runtime into a platform-specific application image or installer. These are stable release tools, not preview/incubator features. For server deployments, custom runtimes can go inside containers; for desktop apps, native installers can be produced for Windows, macOS, or Linux.

## 1. Choose the right packaging format

Before building artifacts, determine where the application is distributed and operated:

| Format | Delivered contents | Best fit | Runtime update responsibility |
|---|---|---|---|
| Executable JAR | Application and dependencies; target host supplies compatible JRE/JDK | Servers with standardized runtimes, container/runtime platforms | Operations team updates the base runtime |
| `jlink` runtime image | Custom Java runtime containing selected modules | Lean runtime, pinned modules, and strict Java version control | Dev/release team must rebuild image when JDK patches arrive |
| `jpackage` application image | Launcher, application, dependencies, and runtime | Testing self-contained bundles or internal distribution | Release team ships updated bundle with runtime |
| `jpackage` native installer | Application image inside MSI, EXE, DEB, RPM, PKG, or DMG installer | Desktop software or user-installed applications | Release team builds and distributes new installers |
| Container image | Application, runtime, and required OS files inside an image | Server services, orchestrators, and cloud environments | Operations team rebuilds/publishes image when runtime or base image needs patching |

`jpackage` can package both modular and non-modular applications. Unless supplied a prebuilt runtime image, it invokes `jlink` to assemble a runtime based on required modules. The resulting package can bundle the launcher, JARs/modules, runtime, and JVM options; users need no separate Java installation. See [Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html) and [jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html).

## 2. Lock down the JDK and build environment

The runtime image must be created from the JDK version and vendor chosen for the product. Record at minimum:

- JDK vendor, full version string, and build number.
- Operating system, CPU architecture, and libc/base image for Linux containers.
- Compiler target version (`--release`) and dependency versions.
- JVM options, module list, locale, timezone data, and required providers.
- Commit hash, build ID, artifact checksums, and SBOM if produced by the pipeline.

Do not use `java --version` from a developer laptop as proof that CI or production runs the same runtime. Inspect the version in each environment and store it with release metadata.

JDK 26 is a feature release; support policies and patch timelines depend on the JDK vendor. Pick a vendor/distribution whose update cadence matches operational requirements, then pin an approved build. Before each release, review vendor security release notes and update to a supported patch.

### 2.1. Build on the exact target platform

`jpackage` generates native packages for the platform executing the tool. Windows, macOS, and Linux packages must be built on their respective operating systems; formats such as MSI, DMG, DEB, and RPM cannot be cross-built from a single host. Configure a build matrix covering every OS and CPU architecture your product supports. See [Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html).

JDK 26 also tightens `jlink` cross-linking checks: standard/JDK modules for the target runtime must match the exact version/update and vendor of the JDK running `jlink`. Do not mix `jlink` from one vendor/build with JMODs from another vendor/build. The safest approach is building the runtime on the target platform using the exact pinned JDK distribution. See [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html).

## 3. Identify modules required in the runtime

`jlink` builds a runtime image from modules and all their transitive dependencies. For modular applications, the main module is normally the root module. For non-modular applications, analyze libraries and select appropriate modules to produce a smaller runtime.

`jdeps` helps analyze static dependencies:

```bash
jdeps --multi-release 26 --print-module-deps \
  --class-path "build/lib/*" \
  build/app.jar
```

The output lists JDK modules detected through static dependencies that the tool can inspect. Treat this as a starting point, not an exhaustive list for every application. Reflection, dynamically computed class names, JDBC drivers, logging providers, service loading, native libraries, and plugin configurations may require extra modules or files that static analysis cannot infer. Run integration tests and production workflows before pruning modules.

### 3.1. Creating a custom runtime with jlink

Example for a modular application whose main module is `com.example.inventory`:

```bash
jlink \
  --module-path "$JAVA_HOME/jmods:build/mods" \
  --add-modules com.example.inventory \
  --bind-services \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --compress=zip-6 \
  --output build/runtime
```

Explanation of options:

- `--module-path` specifies where to find JMODs and modular JARs. On Linux/macOS, `:` separates paths; on Windows, use `;`.
- `--add-modules` names the root module. `jlink` pulls in transitive dependencies automatically.
- `--bind-services` includes service provider modules and their dependencies when the application uses `ServiceLoader`.
- `--strip-debug`, `--no-header-files`, `--no-man-pages` trim content unnecessary in production runtimes.
- `--compress=zip-6` compresses image resources; measure startup time and image size before changing compression levels.
- `--output` sets the output runtime image directory.

Do not blindly add `ALL-MODULE-PATH` merely to dodge missing-module errors. Identify required modules and verify the application on the trimmed runtime. If the runtime lacks providers or locale data, add the specific module intentionally.

### 3.2. Verify service binding

Starting in JDK 25, runtime images created by `jpackage` no longer include service bindings by default. If the application relies on `ServiceLoader` or providers discovered via service binding, pass `--bind-services` inside the `jlink` options invoked by `jpackage`. When running `jlink` directly, pass `--bind-services`. This change is documented in [JDK 26 Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html) and [jlink Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html).

Example keeping `jpackage` default stripping options while adding service binding:

```bash
jpackage \
  --type app-image \
  --name Inventory \
  --module-path build/mods \
  --module com.example.inventory/com.example.Main \
  --jlink-options "--strip-native-commands --strip-debug --no-man-pages --no-header-files --bind-services" \
  --dest build/package
```

Do not assume a new runtime image contains the same module set as one built on an older JDK. Test driver loading, logging backends, charset providers, locales, and plugins on the exact new image.

## 4. Packaging the application with jpackage

`jpackage` can produce an `app-image` to test before creating an installer. An `app-image` bundles the launcher and runtime, making it useful for direct testing on clean hosts without installation. Once verified, pass that application image as input to generate native installers.

### 4.1. Non-modular applications

Suppose an application has `inventory.jar` and dependencies inside `build/dist`:

```text
build/dist/
  inventory.jar
  database-driver.jar
  logging-provider.jar
```

Create the application image:

```bash
jpackage \
  --type app-image \
  --name Inventory \
  --input build/dist \
  --main-jar inventory.jar \
  --main-class com.example.Main \
  --app-version 2.4.0 \
  --vendor "Example Engineering" \
  --java-options "-Xms256m" \
  --java-options "-Xmx1g" \
  --dest build/package
```

Every file inside `--input` is copied into the application image; the launcher's default classpath includes JARs placed directly inside the input directory. `--main-jar` is relative to the input directory. If you manually specify `-cp` or `-classpath` via `--java-options`, that overrides the default classpath, so all required JARs must be listed. For classpath applications, `jpackage` creates a runtime containing the JDK modules the standard launcher exposes to unnamed-module apps; if additional modules are needed, specify `--add-modules` and retest. See [Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html) and [Packaging Tool User's Guide](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-tool-user-guide.pdf).

### 4.2. Modular applications

With modular JARs placed in `build/mods`, create the application image as follows:

```bash
jpackage \
  --type app-image \
  --name Inventory \
  --module-path build/mods \
  --module com.example.inventory/com.example.Main \
  --app-version 2.4.0 \
  --vendor "Example Engineering" \
  --dest build/package
```

If the application needs service binding, add `--jlink-options` as shown earlier. When using a runtime image built and tested separately with `jlink`, pass `--runtime-image` so `jpackage` embeds that exact approved runtime:

```bash
jpackage \
  --type app-image \
  --name Inventory \
  --module-path build/mods \
  --module com.example.inventory/com.example.Main \
  --runtime-image build/runtime \
  --app-version 2.4.0 \
  --dest build/package
```

### 4.3. Creating native installers

After testing `app-image`, generate OS-specific packages:

```bash
# Windows: run on Windows with required packaging tools installed.
jpackage --type msi --name Inventory --app-image build/package/Inventory --dest build/installers

# macOS: run on macOS.
jpackage --type dmg --name Inventory --app-image build/package/Inventory --dest build/installers

# Linux: run on Linux.
jpackage --type deb --name Inventory --app-image build/package/Inventory --dest build/installers
```

Supported formats depend on the platform and companion tooling. For instance, Windows requires WiX for MSI/EXE per JDK docs; macOS requires Xcode tools for signing or customizing certain resources; Linux requires packaging tools matching DEB/RPM. Do not treat a successful `jpackage` run on the build machine as proof that the installer works across all OS distributions. Consult [Packaging Prerequisites](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html).

## 5. Test the runtime image before release

A trimmed runtime image may omit a module used only in a rarely invoked feature. Tests must run against the packaged artifact, not just on the classpath of a full JDK on a developer workstation.

Minimum checks:

1. Verify the launcher starts and prints the expected runtime version.
2. Run smoke tests covering core features and readiness/health endpoints.
3. Open connections to databases, message brokers, HTTP clients, and required external services.
4. Test `ServiceLoader`, JDBC drivers, logging providers, charsets, locales, timezones, and TLS certificates.
5. Check file read/write, directory permissions, relative paths, and JVM configs.
6. Test shutdown, signals, graceful draining, and restart handling.
7. Test on a clean host/VM/container without a full JDK installed.

For modular runtime images, inspect the module list while tools are still present in the image. If native commands were stripped from the runtime, perform module analysis during the build before stripping and verify with integration tests on the final image.

### 5.1. Testing the launcher and version

For application images, invoke the `jpackage`-generated launcher instead of running `java -jar` from a system JDK:

```bash
# Launcher name and path vary by platform.
build/package/Inventory/bin/Inventory --version
```

If the application lacks a `--version` flag, provide a diagnostic command or startup log printing `Runtime.version()`, `java.vendor`, `java.home`, and application build ID. Never log secrets or sensitive configuration values.

### 5.2. Testing configuration compatibility

Keep configuration separate from the artifact. The same image can run in staging and production with different settings, provided configuration schemas and defaults are cleanly managed. Secrets must come from a secret manager or platform security mechanism, never baked into JARs, runtime images, Docker layers, or launcher properties files.

Document key JVM options and verify them on JDK 26. Avoid passing internal/unsupported options just to make builds work; those options may change or vanish across updates. Use `java -X`/`java --help` on the target runtime to confirm option support.

## 6. Packaging in containers

For server services, a container image is typically the deployment artifact. You can assemble a custom runtime using `jlink` in a build stage, then copy only the runtime and application into the final image. Ensure the builder and final base image match in OS, architecture, libc, and native libraries; never copy a runtime built for glibc into a musl image and expect it to run.

The Dockerfile below is an illustrative skeleton; adjust images, build commands, and paths for your project:

```dockerfile
FROM <jdk-26-builder-image> AS build
WORKDIR /workspace
COPY . .
RUN ./mvnw -B package

# For modular apps, build a custom runtime with the exact pinned JDK.
RUN jlink \
    --module-path "$JAVA_HOME/jmods:build/mods" \
    --add-modules com.example.inventory \
    --bind-services \
    --strip-debug \
    --no-header-files \
    --no-man-pages \
    --output /opt/runtime

FROM <compatible-minimal-linux-base>
WORKDIR /app
COPY --from=build /opt/runtime /opt/java
COPY --from=build /workspace/build/app.jar /app/app.jar
RUN groupadd --system app && useradd --system --gid app --create-home app
USER app
ENV PATH="/opt/java/bin:${PATH}"
ENTRYPOINT ["/opt/java/bin/java", "-jar", "/app/app.jar"]
```

If the application is non-modular, replace the `jlink` step by building a suitable runtime via `jpackage` or using an approved JRE image. This Dockerfile is strictly a structural example; `groupadd`/`useradd` commands and system packages depend on the final base image.

Container operational principles:

- Pin images by digest in release builds; tags can shift over time.
- Run as a non-root user, use a read-only filesystem where the app allows, and grant write access only to required directories.
- Set appropriate memory/CPU requests and limits; verify the JVM detects container resource limits as expected.
- Stream logs to stdout/stderr per platform standards; avoid writing sensitive logs to image layers or uncontrolled shared volumes.
- Ensure the Java process receives `SIGTERM` and has enough time for graceful shutdown before the orchestrator sends `SIGKILL`.
- Use readiness probes to gate traffic; keep liveness probes focused on process health to avoid restart loops when dependencies slow down transiently.
- Never download JDKs or dependencies dynamically from the internet during production container startup.

## 7. Standardize artifacts and release metadata

Every release should produce an immutable artifact set. Never overwrite or rebuild the same version tag with different contents once deployed.

Release metadata should include:

| Field | Example | Purpose |
|---|---|---|
| Application version | `2.4.0` | Identifies logical release version |
| Build ID/commit | Commit SHA | Traces back to source |
| JDK | Vendor, full version, build | Identifies packaged runtime |
| OS/architecture | `Linux x86_64`, `Windows x64` | Identifies artifact platform |
| Artifact digest | SHA-256 | Verifies integrity |
| Dependency manifest/SBOM | Library and version list | Audits dependency risks |
| Configuration schema | `config-v7` | Validates config compatibility |
| Database migration | `V42` | Identifies schema state |

Sign artifacts or container images per organizational policy. Verify signatures and digests at release/deployment gates. Never expose private signing keys in build logs or images. Where platforms support provenance/attestation, attach build origin metadata to artifact digests for post-incident investigation.

## 8. Roll out incrementally

Do not shift 100% of traffic to a new release the moment artifacts finish building. Choose a strategy aligned with parallel-run capability, data state, and startup time.

### 8.1. Common rollout strategies

| Strategy | Deployment pattern | Advantages | What to control |
|---|---|---|---|
| Rolling update | Replaces instances incrementally while keeping old instances serving | Easy orchestrator integration | Both versions must be simultaneously compatible with APIs and databases |
| Canary | Routes a small share of traffic to the new build, then ramps up | Catches bugs under real load with small blast radius | Accurate traffic splitting, sufficient sample size, and stop thresholds |
| Blue-green | Runs two independent environments, switching traffic from blue to green | Fast rollback by flipping traffic back to blue | Parallel resource overhead, sessions, background jobs, and migrations |
| Shadow traffic | Mirrors requests to the new version without side effects | Evaluates behavior without impacting user responses | Suppress side effects, mask sensitive data, and cap load |

Not every system needs all four strategies. For stateless services, canary or blue-green is usually straightforward. For stateful apps or desktop installers, plan specifically for sessions, local state, file updates, and downgrading to previous versions.

### 8.2. Example staged canary rollout

An illustrative rollout path for a service:

1. **Staging:** run the final artifact with production-like config; test migrations, load, shutdown, and rollback.
2. **Small canary:** shift roughly 1–5% of traffic or a small instance group to the new version.
3. **Ramp traffic:** if metrics hold steady, increase to 10–25%, then 50%, then 100% across defined observation windows.
4. **Post-rollout observation:** keep monitoring errors, latency, CPU, memory, GC, queues, and business metrics after reaching 100%.
5. **Close rollback window:** retire old builds only after confirming stability and data recoverability per policy.

These percentages and windows are illustrative; tune them to your traffic volume, risk profile, and parallel-run constraints. Do not advance stages solely because a timer elapsed if request volume was too low to draw conclusions.

```mermaid
flowchart TD
    B[Build artifact and runtime image] --> T[Staging: smoke, integration, load, rollback]
    T --> C[Canary: 1–5% traffic]
    C --> M{Errors, latency, and resources stable?}
    M -->|No| R[Halt rollout, route traffic back to old build]
    M -->|Yes| P[Increase traffic: 10–25%]
    P --> Q{Metrics still within thresholds?}
    Q -->|No| R
    Q -->|Yes| H[50% then 100%]
    H --> O[Post-rollout monitoring]
```

### 8.3. Blue-green and rollback

In blue-green, blue serves live traffic while green holds the new release. Deploy green in parallel, run smoke tests against an internal endpoint, then switch load balancer/service routing to green. Keep blue ready throughout the rollback window.

Rollback is more than swapping an image tag. Verify:

- The new database schema remains compatible with blue code.
- Messages/events emitted by green can be consumed by blue code.
- Background jobs do not duplicate work while both environments coexist.
- Sessions/caches do not hold formats understood only by green code.
- Traffic drains from stopped instances and in-flight requests respect timeouts.

For databases, prefer expand-contract migrations: add compatible schema structures first, deploy code capable of reading both old and new schemas, backfill data, and drop old columns or constraints only after no old version remains active. Never run destructive migrations before the rollback window closes.

## 9. Monitor results after deployment

Track both technical metrics and business outcomes. A deployment can look healthy on CPU while failing payments, synchronization, or message processing; health checks must be paired with business metrics.

### 9.1. Metric groups to watch

| Category | Suggested metrics | Signals requiring investigation |
|---|---|---|
| Availability | Readiness, success rate, HTTP 5xx, restart count | Instances unready, errors rising after traffic shift |
| Latency | p50, p95, p99, timeouts, queue wait | Tail latency rising despite stable averages |
| Throughput | Requests/s, jobs/s, messages/s | Throughput drops or queue backlog grows |
| JVM memory | Heap used/after GC, metaspace, direct memory, RSS | OOMs, memory growth, or rising native memory |
| GC | Collection count/time, pause distribution, GC CPU | Long pauses, rising GC CPU, allocation pressure |
| CPU | Process CPU, throttling, load, thread count | Container throttling or lock contention |
| Dependencies | DB pool, connection errors, retries, broker lag | New release puts abnormal load on dependencies |
| Business | Completed orders, payment success, event processing lag | App runs cleanly yet business logic fails or drops data |
| Deployment | Version/build ID, artifact digest, config version | Instances running wrong artifact or configuration |

Tag logs, metrics, and traces with application version and build ID to compare old and new builds across the same time window. Avoid high-cardinality labels like request ID or user ID on metrics; keep those in controlled logs/traces.

### 9.2. Define rollout stop thresholds before starting

Stop thresholds must derive from system SLOs and baselines. Illustrative examples:

- Canary error rate exceeds baseline by an agreed threshold across consecutive windows.
- p95 or p99 breaches SLO or jumps significantly above the control group.
- Readiness fails, restarts/OOMs spike, or queue backlogs fail to drain.
- DB connection pool saturates, retries surge, or dependencies overload.
- Business success rate drops even though HTTP statuses remain 2xx.

When a critical threshold is breached, halt traffic ramp-up and execute the rollback playbook. Do not wait for every metric to turn red; a single data-integrity or security failure may require immediate halt.

### 9.3. Distinguish readiness and liveness

- **Readiness:** whether an instance is fit to receive traffic. During warm-up, draining, or when a mandatory dependency is unready, readiness may be false.
- **Liveness:** whether the process is alive and capable of self-recovery. Do not fail liveness merely because a database is temporarily slow if repeated restarts would worsen the outage.
- **Startup probe:** gives slow-starting applications time to initialize without premature liveness kills.

Health endpoints should be fast, use short timeouts, and avoid heavy dependency load. Separate process-liveness endpoints from deep dependency-readiness endpoints when orchestrators need distinct signals.

## 10. Manage configuration, secrets, and data

Keep artifacts immutable between staging and production; inject environment differences via separately managed configuration. Never rebuild a JAR solely to swap a database URL or API key.

Key rules:

- Never store passwords, tokens, private keys, or secret certificates inside JARs, `jpackage` images, Dockerfiles, image layers, or command-line arguments visible in process listings.
- Use a secret manager, mounted secrets, or platform credential providers with least privilege and rotation schedules.
- Validate configuration at startup; invalid config should log safely and clearly and fail readiness.
- Version configuration schemas; when renaming or retyping environment variables, support both during transition periods.
- Verify write permissions for log, temp, cache, and upload directories when running as non-root.
- Never dump all environment variables into diagnostic logs; they may contain secrets.

## 11. Updating and patching custom runtimes

A `jlink`-built runtime is a standalone distribution. It does not automatically pick up updated modules or libraries when a vendor publishes CPU/security updates. The development team is responsible for rebuilding the runtime image, testing, and releasing new artifacts. The `jlink` documentation explicitly states that updating custom runtimes is the developer's responsibility: [The jlink Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html).

The update workflow should include:

1. Monitoring security advisories and release notes for the JDK vendor, base OS, and dependencies.
2. Selecting a supported JDK patch build with matching vendor/version for both the JDK and JMODs used by `jlink`.
3. Rebuilding the custom runtime or container image from a patched base image.
4. Running regression, integration, startup, load, and security tests on the new artifact.
5. Rolling out via canary/blue-green, monitoring metrics, and keeping rollback ready.
6. Confirming all instances run the new build; retiring old images per retention policy after the rollback window.

Do not merely update the JDK on the build machine while continuing to ship an old runtime image. Likewise, never mix a runtime image built from one vendor/update with JDK tools or JMODs from another vendor/update.

## 12. Common deployment failures

| Issue | Common cause | Remediation |
|---|---|---|
| Application misses modules in custom runtime | `jdeps` missed reflection or service loading | Inspect stack trace, analyze service providers, and add needed modules |
| JDBC/logging provider not found | JDK 25+ `jpackage` runtimes do not bind service providers by default | Add `--bind-services` or declare provider modules explicitly |
| Runtime image fails to run on target host | Differing OS, CPU architecture, libc, or native libraries | Build on compatible target platform/base image and test on clean host |
| `jlink` rejects module path | Vendor or version/update of JMODs mismatches `jlink` JDK | Align full version and vendor across JDK and JMODs |
| Installer works on build host, fails on user host | Missing OS dependencies, permissions, certificates, or native libs | Test installers on clean VMs per OS/architecture |
| New build starts, fails readiness | Misconfiguration, pending migrations, or unready dependencies | Inspect startup logs, config schema, and migration status |
| Rollback corrupts or fails on data | Destructive migration or incompatible message format | Use expand-contract and preserve backward compatibility |
| CPU/memory rises after rollout | JVM options, heap sizing, GC, or workload differs from baseline | Compare identical load windows, JFR/GC logs, and container throttling |
| Canary is green yet business fails | Monitoring only HTTP/health without business metrics | Add business success rates and invariant checks |
| Runtime remains vulnerable despite new JAR | Custom runtime was not rebuilt after a JDK patch | Rebuild runtime/image and redeploy all instances |

## 13. Java 26 release checklist

### Before build

- [ ] Selected JDK vendor/build and pinned version for compile, `jlink`, and `jpackage`.
- [ ] Identified target OS/CPU architectures and prepared matching build runners.
- [ ] Analyzed modules with `jdeps` and audited reflection, service loading, and native dependencies.
- [ ] Verified configurations, secrets, database migrations, and rollback compatibility.

### During packaging

- [ ] Built runtime image with `jlink` or let `jpackage` generate an appropriate runtime.
- [ ] Checked `--bind-services` if the app needs service provider modules.
- [ ] Built and tested `app-image` before generating installers.
- [ ] Built each native installer on its target OS.
- [ ] Recorded JDK version, build ID, digests, SBOM, and config metadata.

### Before rollout

- [ ] Tested application image/container in a clean environment.
- [ ] Ran smoke, integration, load, security, and graceful shutdown tests.
- [ ] Verified readiness/liveness/startup probes and logs/metrics/traces.
- [ ] Confirmed database/message formats remain compatible with the old version during the rollback window.
- [ ] Defined stop thresholds and rollback owners upfront.

### During and after rollout

- [ ] Started in staging/canary or green environment.
- [ ] Compared error rates, latency percentiles, throughput, CPU, memory, GC, and business metrics.
- [ ] Halted traffic ramp-up on threshold breaches; rolled back on severe errors.
- [ ] Verified all instances run the expected application version and JDK build.
- [ ] Scheduled custom runtime rebuilds whenever security updates ship.

## 14. Tool status on JDK 26

| Tool | Role | Status |
|---|---|---|
| `jdeps` | Analyzes JAR/module dependencies | Stable JDK tool |
| `jlink` | Builds custom runtime images from modules | Stable JDK tool |
| `jpackage` | Builds application images and native installers | Stable JDK tool |
| `jlink --bind-services` | Links service provider modules | Official `jlink` option |
| Container image | Packages app/runtime per container platform | Deployment mechanism outside JDK; relies on container tooling |
| Canary/blue-green | Release and traffic-shifting strategy | Operational process, not a Java API |

Packaging tools require neither `--enable-preview` nor incubator modules. However, runtime images are artifacts bound to JDK vendor/build, OS, and architecture; rebuild and retest whenever upgrading JDK patches or base platforms.

## References

- [Java SE 26: Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)
- [Java SE 26: The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Java SE 26: The jlink Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html)
- [Java SE 26: The jdeps Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html)
- [Java SE 26: JDK 26 Release Notes – jlink cross-linking](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [Java SE 26: Packaging Tool User's Guide](https://docs.oracle.com/en/java/javase/26/jpackage/index.html)
