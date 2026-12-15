# Choosing a JDK 21 Runtime Image and Patch Strategy According to Operational Policy

Deploying Java 21 to production requires locking down three things: **the JDK vendor**, **the runtime image that actually runs the application**, and **the patch update process**. A `21` tag or the word LTS is not enough to determine whether a runtime is still supported, has received security fixes, or complies with your organization's licensing policy.

A good production image must contain the exact runtime and OS libraries the application needs, have an identifiable origin and version, run with least privilege, be scanned for vulnerabilities, and follow a clear update schedule. A smaller image can reduce the attack surface, but minimization should only happen after thoroughly testing TLS, locales, timezones, fonts, native libraries, observability, and incident-response procedures.

## 1. Distinguishing JDK, Runtime Image, and Container Image

These three concepts are often loosely grouped together as a "Java image," yet they serve different purposes:

| Component | Contents | Purpose |
|---|---|---|
| JDK | Runtime along with compiler, debugger, development tools, and JDK modules | Build, test, debug, and optionally run applications |
| Runtime image | Java runtime containing the modules needed to run an application; can be a full runtime or a custom image built with `jlink` | Run applications without shipping the full set of development tools |
| Container image | Runtime image or JDK together with the application, OS libraries, and required configuration inside an OCI image | Package and deploy consistently across a container platform |

A typical Java application only needs the `java` command to run a JAR; `javac` is not needed in production. However, diagnostic tools such as `jcmd`, `jstack`, JFR, a shell, or a package manager may be needed for operations. If you remove them from the runtime image, you need a controlled way to debug—such as a debug image from the same vendor/JDK build or tooling attached from an administrative environment.

There is no single runtime choice that fits every system. Choose based on vendor supportability, module requirements, native dependencies, observability, footprint, and incident response procedures.

## 2. Choosing a JDK 21 Vendor and Support Policy

Java 21 is a Java SE LTS release, but support duration, binary release cadence, patch eligibility criteria, and usage terms depend on the JDK vendor. LTS does not mean every distribution shares the same end-of-support date or the same license.

When selecting a vendor, determine:

- Who is responsible for publishing security updates and CVE advisories?
- Is the runtime supported on the organization's OS, CPU architecture, container platform, and cloud environment?
- Are binaries available for the exact OS and architecture targeted for deployment?
- Are there requirements for subscriptions, support contracts, certifications, or FIPS providers?
- Does the policy provide SBOMs, checksums, signatures, provenance, and upgrade guidance?
- Does the support window cover the application's lifecycle and the transition period to the next LTS?

For example, Oracle publishes Java 21 as LTS with its own Premier/Extended Support milestones; Adoptium also publishes a separate support schedule for Temurin. Do not use Oracle's dates to infer support timelines for Temurin, Amazon Corretto, Microsoft Build of OpenJDK, or other vendors. Finalize the vendor and support contract before promoting an image to production.

### Track the update stream, not just the major version

A runtime may still report `21` while lagging several security updates behind. Record the full version string, vendor, and build—for example, in the form `21.0.x+build`; vendors may use their own suffixes or packaging conventions.

As of November 16, 2026, Oracle's release notes page lists JDK 21.0.13 and related update builds; Temurin 21 tags also include 21.0.13. This is only a snapshot to illustrate that a single feature release has multiple distributions/builds. In real deployments, look up the latest security baseline and release notes for your exact vendor directly within the release process.

**Time-sensitive license note:** Oracle announced that Oracle JDK 21 updates starting from October 2026 transition to Java SE OTN terms; usage conditions and distribution rights must be verified against the exact binary and contract. Do not infer licensing merely from Java 21 being LTS or from a registry image tag.

## 3. Choosing the Type of Runtime Image

### Using a JDK image for build, test, and diagnostics

A JDK image fits the build stage because `javac`, `jdeps`, `jlink`, test runners, or packaging tools are required. It is also useful in a controlled diagnostic environment when operations teams need `jcmd`, `jstack`, `jfr`, or other tools.

It is not necessary to ship the entire JDK in the image serving production traffic. Separating the build stage from the runtime stage keeps the running image limited to the application and its required runtime.

### Using a vendor-provided JRE/runtime image

Some vendors offer `jre` or runtime-only images. This is often the simplest choice for applications that do not need a compiler or development tools at runtime. Check the included module list, CA certificates, timezone database, locales, fonts, native libraries, and observability support.

Do not assume every image labeled `jre` is identical. One vendor may ship a minimal runtime, while another bundles extra OS tools or libraries. Read the documentation for the specific tag and test the actual image.

### Building a custom runtime with jlink

`jlink` assembles JDK modules and their transitive dependencies into a custom runtime image. This reduces unnecessary modules, but the application team becomes responsible for identifying modules, rebuilding the image when JDK patches arrive, and testing after every update.

You can use `jdeps` to obtain the list of static module dependencies from an artifact:

```bash
# Analyze module dependencies of the application and libraries on the classpath.
jdeps --multi-release 21 \
      --class-path 'lib/*' \
      --print-module-deps \
      app.jar
```

After reviewing the output, add modules loaded via reflection, `ServiceLoader`, JDBC drivers, logging providers, locales, or other runtime mechanisms that static analysis cannot fully detect. Example command to create a runtime (the module list is illustrative only and must be replaced with your application's verified modules):

```bash
jlink \
  --module-path "$JAVA_HOME/jmods" \
  --add-modules java.base,java.logging,java.sql,jdk.crypto.ec,jdk.management,jdk.jfr \
  --bind-services \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --compress=2 \
  --output runtime
```

Key points to keep in mind:

- Run `jlink` from the exact JDK 21 distribution/build selected by your organization; take modules from the same JDK image to avoid mixing modules from different vendors or patch levels.
- `--bind-services` pulls discovered service provider modules and their dependencies into the image; you still must verify actual providers and dynamically loaded modules.
- Only include `jdk.jfr`, `jdk.management`, or `jdk.jcmd` when your operational model requires them. A smaller image can leave out diagnostic tools.
- If the application needs locales outside the default set, check `jdk.localedata` and configure `--include-locales` appropriately.
- A custom runtime is tied to the build OS and architecture. Build and test separate images for Linux/Windows, glibc/musl, and each supported CPU architecture.
- Every time the JDK is updated, you must rebuild the custom runtime from the patched JDK; you cannot simply swap the application JAR and assume the old runtime has received security fixes.

### Choosing by requirement

| Requirement | Option to evaluate |
|---|---|
| Simple operations, vendor responsible for packaging the runtime | Vendor JRE/runtime image |
| Application needs specific modules or native integrations | JDK image or custom `jlink` after testing |
| Need `jcmd`, JFR, or debugger in incident environments | JDK image or separate controlled debug image |
| Want to trim modules and footprint, with a pipeline to test/patch the runtime | Custom `jlink` image |
| Build with Maven/Gradle and run the application in a container | Multi-stage: JDK in build stage, runtime image in final stage |

## 4. Choosing the Base OS and Container Architecture

The base OS is part of the runtime image and has a patch lifecycle separate from the JDK. The same JDK build may be packaged on Ubuntu, Debian, UBI, Alpine, or distroless; these variants differ in libc, packages, and available tools.

Before deciding, verify:

- **libc:** Alpine typically uses musl; many native libraries/JNI binaries are built for glibc. Do not switch to Alpine just for a smaller image without confirming native compatibility.
- **CPU architecture:** native libraries must match `amd64`, `arm64`, or the target architecture. Test on the exact production architecture, especially with multi-arch builds.
- **TLS and CAs:** verify that the Java truststore and OS CA bundle include all root/intermediate CAs required by your services. If your organization uses private CAs, manage truststore updates through a dedicated process.
- **Timezones and locales:** verify tzdata, locale data, and date/time formatting. JDK updates may also update the IANA timezone database.
- **Fonts and native dependencies:** PDF, image, AWT applications, or JNI libraries may require fontconfig, fonts, native libraries, or additional OS packages.
- **Operational tools:** minimal images may lack a shell, package manager, `curl`, `jcmd`, or `jfr`. Define how to capture thread dumps, heap dumps, and JFR when needed.
- **OS lifecycle:** the base image must still be supported by the OS vendor and receive patches. A newer JDK does not automatically patch OpenSSL, libc, CA bundles, or OS packages.

Distroless/minimal images remove unnecessary components and reduce the attack surface, but lacking a shell or package manager makes on-container investigation harder. You can use a controlled debug image with the same JDK vendor/version and matching configuration instead of installing tools into a running production image.

## 5. Multi-stage Docker Build for Java 21

The template below illustrates a JDK in the build stage and a JRE/runtime in the final stage. Replace the image references with registry paths, tags, and digests approved by your organization; the digest strings below are placeholders, not directly usable digests.

```dockerfile
# Build stage: use JDK 21 to build/test the application.
FROM registry.example.com/java/temurin:21-jdk@sha256:<approved-build-digest> AS build
WORKDIR /workspace
COPY . .
RUN ./mvnw -B -DskipTests package

# Runtime stage: use a tested runtime from the same vendor and update stream.
FROM registry.example.com/java/temurin:21-jre@sha256:<approved-runtime-digest> AS runtime
WORKDIR /app
COPY --from=build --chown=10001:10001 /workspace/target/app.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

In a real pipeline:

- Use the same vendor and compatible update level for build/runtime; if builds differ, enforce explicit compatibility testing.
- Do not use `latest` or floating tags as the sole identifier for production artifacts.
- Pin base images by digest so builds are reproducible and auditable. Automate scheduled PRs to update digests; pinning a digest without updating it freezes old vulnerabilities in place.
- Use multi-stage builds so Maven/Gradle caches, source code, compilers, and build tools do not enter the runtime stage.
- Run as a non-root user; grant write permissions only to directories that truly need them.
- Never place passwords, tokens, private keys, or credentials in `ARG`, `ENV`, source files, or image layers. Use a secret manager or runtime secret mounts.
- If using a read-only root filesystem, provide `tmpfs` or dedicated volumes for `/tmp`, logs, or writable directories required by the application.

## 6. Hardening the Runtime Container

A patched image still needs to run with least privilege. A container policy typically considers:

- Non-root user/group, stable UID, and minimal file permissions.
- Dropping unnecessary Linux capabilities; enabling `no-new-privileges` if supported by the platform.
- Read-only root filesystem; mounting writable volumes only for data that must be persisted.
- CPU, memory, PID, and ephemeral storage limits based on measured workloads.
- Not running an SSH daemon, package manager, or unnecessary services inside the application container.
- Not storing secrets in image layers or logs; restricting read access to secrets at runtime.
- Using managed TLS and truststores; never disabling certificate validation to work around environment errors.
- Configuring graceful shutdown and an appropriate termination grace period so the application can close pools, flush data, and finish in-flight requests.

Do not set a single fixed `MaxRAMPercentage` or heap size across all workloads. Java 21 detects container limits in supported environments, but you must verify `MaxRAM`, `MaxHeapSize`, native memory, direct buffers, thread stacks, and orchestrator memory limits in the exact target image. Setting the heap too large can push total memory over the container limit even before the heap fills up.

## 7. JDK 21 Patch Update Policy

JDK updates can include security fixes, bug fixes, timezone updates, CA certificates, crypto implementation changes, and other runtime updates. Do not update only when an application bug occurs; runtimes in production must also track the vendor's security baseline.

An operational policy can define the following streams:

| Update type | Operational action |
|---|---|
| Critical/actively exploited vulnerability | Assess impact immediately, produce a new build, and deploy via the organization's emergency procedure |
| Regular Security CPU/update | Monitor vendor advisories, update within internal SLA, and keep runtimes aligned with the security baseline |
| Bug fix or regression fix | Review release notes, run regression/performance tests, and release on the scheduled cadence |
| OS/base image update | Update the base OS independently, rescan the image, and verify native library compatibility |
| Certificate/timezone data update | Verify truststore, TLS, schedules, local time, and time-dependent business logic |

Oracle JDK has its own Critical Patch Update schedule; other OpenJDK vendors have their own build and support schedules. Follow the schedule of the exact vendor and binary channel you deploy. If a vendor releases an out-of-band emergency patch, internal policy needs a fast-track path.

### Do not patch merely by re-pushing a tag

An image tag can point to different contents over time. Conversely, a fixed digest always points to the same image and will never pick up new patches automatically. Therefore, the workflow should be:

1. Monitor advisories and new releases from both the JDK vendor and OS vendor.
2. Update the version/tag and digest in the build source.
3. Rebuild the image, even if application source code has not changed.
4. Generate an SBOM and run a CVE scan on the new image.
5. Run regression, integration, startup, TLS, native, performance, and smoke tests.
6. Roll out via canary/rolling deployment according to risk level.
7. Record the digest, JDK version, vendor, OS base, and scan results of the deployed artifact.

Docker `--pull` fetches updated base tag metadata during a build, but it does not change the image if the Dockerfile pins an old digest. With digest pinning, you must update the digest in source control and review the change intentionally.

## 8. Managing SBOMs, Scanning, and Image Provenance

A production runtime image should be able to answer: where the image was built from, which JDK build it contains, which OS packages and application dependencies are inside, and who approved deployment.

Recommended pipeline steps:

- Generate an SBOM in an organization-supported format, such as SPDX or CycloneDX.
- Scan OS packages, the JDK, and application dependencies for vulnerabilities.
- Verify checksums/signatures or provenance from the JDK distribution source and base image.
- Sign the image or artifact using the organization's signing system.
- Record the version string, vendor, build number, base image digest, source revision, and build timestamp.
- Continuously monitor for newly disclosed CVEs after release; build-time scanning alone does not cover the full lifecycle.

A vulnerability present in a package is not necessarily exploitable in every application, yet it must not be ignored automatically simply because the package was not exercised in tests. Evaluate severity, exploitability, exposure, package path, vendor advisories, and exception policies. Any exception must have an owner, justification, mitigations, and an expiration date.

For example, Docker BuildKit can export SBOM and provenance during build:

```bash
docker buildx build \
  --pull \
  --sbom=true \
  --provenance=mode=max \
  -t registry.example.com/team/app:release-candidate \
  --push .
```

The command above demonstrates generating build metadata; combine it with scanners, signature/verification, and registry or CI policy gates. If the base image is digest-pinned, update the digest before building to receive new patches.

## 9. Verifying the Runtime Actually Running

Do not rely solely on a Dockerfile or tag to conclude that production is running the expected JDK. You can inspect inside the container or via a protected startup diagnostic:

```bash
java --version
java -XshowSettings:properties -version
```

Record at minimum:

- `java.runtime.version` and `java.version`.
- `java.vendor` and `java.vm.name`.
- `java.home`.
- OS name/version and `os.arch`.
- Module list if using a custom runtime (`java --list-modules`).
- Image digest and base OS release from container platform metadata.

If the image has no shell or diagnostic tools, expose version details via startup logs or an internal-only management endpoint. Never expose detailed runtime, dependency, or build metadata on an unprotected public endpoint.

For a custom `jlink` runtime, verify which modules are actually present:

```bash
./runtime/bin/java --list-modules
./runtime/bin/java --version
```

After deployment, verify that running pods/containers use the expected digest, not just the image tag declared in the manifest. Check every replica during rollout to avoid an unplanned split state where some replicas run the new JDK and others still run the old one.

## 10. Testing Before Promoting Patches to Production

JDK updates generally preserve Java SE compatibility, but behavior can change due to security fixes, providers, certificates, timezone databases, locale data, native libraries, or bug fixes. Run at minimum:

1. **Startup test:** JVM startup, configuration loading, modules, logging, and framework initialization.
2. **Functional regression:** business APIs, serialization, database, messaging, and scheduled jobs.
3. **TLS/crypto test:** handshakes, certificate chains, truststores, ciphers/providers, and dependency connections.
4. **Time/locale test:** timezones, daylight saving time, parsing/formatting, and locales used by the application.
5. **Native integration:** JNI/FFM, fonts, PDF/image processing, compression, or native libraries.
6. **Observability test:** logs, metrics, JFR, health checks, and thread dump/heap dump capture on the chosen image.
7. **Performance test:** startup time, throughput, p95/p99 latency, memory, GC, and thread behavior under a representative workload.
8. **Container test:** non-root user, filesystem permissions, signal handling, graceful shutdown, resource limits, and target architecture.

Test on the exact final image—not just on a developer workstation with a full JDK. If the build stage uses a JDK image from a different vendor or patch level than the runtime stage, tests must run using that runtime stage.

## 11. Canary, Rollout, and Rollback

A patch should be rolled out in a controlled sequence:

```text
Build new image
      |
      v
SBOM + vulnerability scan + signature
      |
      v
Automated tests on final runtime image
      |
      v
Staging / pre-production
      |
      v
Canary on a fraction of traffic
      |
      v
Monitor errors, latency, CPU, memory, GC, TLS
      |
      +---- Failed ----> Halt rollout, investigate
      |
      v
Full rolling deployment
      |
      v
Verify digest and version across all replicas
```

Retain the previous image digest so you can roll back quickly if a regression occurs. However, rolling back to an image with known security vulnerabilities can reopen exposure. If a rollback is necessary, require a time-bound exception, assess exposure and mitigations, and continue preparing a replacement patch.

Never patch packages directly inside a running container. Build a new patched image, test it, sign it, and deploy it so every replica runs the same immutable artifact. This preserves traceability and reproducibility in production.

## 12. Example Operational Policy for a Java 21 Service

An internal policy can be structured as follows (specific timelines must be approved by the organization based on SLA and risk tolerance):

| Item | Sample rule |
|---|---|
| JDK vendor | Use only one approved distribution with a designated channel for security advisories |
| Feature release | Stay on Java 21 for the required product lifecycle; plan the next LTS upgrade before the support window closes |
| Patch level | Track the vendor's latest security baseline; never pin indefinitely to an outdated update |
| Base OS | Use a supported OS image; track OS patches independently from the JDK |
| Image identity | Human-readable tag plus immutable digest; record the deployed digest in release records |
| Build | Multi-stage; JDK in build stage, runtime-only/custom runtime in final stage after testing |
| Security | Non-root, minimal permissions, SBOM, vulnerability scan, and signature/provenance |
| Update cadence | Review every vendor CPU/update release and maintain an emergency track for critical CVEs |
| Validation | Regression, TLS, timezone, native, observability, performance, and container tests |
| Rollout | Canary/rolling deployment, SLO monitoring, and controlled rollback |
| Audit | Record vendor, version/build, OS, architecture, SBOM, digest, scan result, and approval |

This policy must be tied to a specific vendor. For instance, Oracle's CPU schedule, Temurin's build schedule, and base OS update schedules may differ; an "update Java" ticket should not simply bump a version string while ignoring the OS layer or license review.

## 13. Common Operational Pitfalls

| Issue | Common cause | Mitigation |
|---|---|---|
| Application reports Java 21 yet still has old CVEs | Pinned only to a major tag without tracking update builds or base OS | Check version string, digest, vendor advisories, and scan the image |
| Small image fails TLS | Missing CA certificates, providers, or required crypto modules | Check truststore, `jdk.crypto.ec`, providers, and test handshakes |
| Works on build machine but fails in container | Runtime stage lacks modules, locales, fonts, or native libraries | Test the final image on the production OS/architecture |
| Custom runtime fails to load a driver | `jdeps` misses modules loaded via reflection or service loading | Add required modules, consider `--bind-services`, and run integration tests |
| JDK is patched but OS CVEs remain | JDK patches and OS package patches are separate streams | Rebuild from a patched base OS and rescan the entire image |
| Digest pinning blocks updates | Digests are immutable; new tags do not change pinned digests | Automate digest-update PRs, review, and rebuild periodically |
| Cannot capture thread dumps in production | Runtime image stripped diagnostic tools | Use a controlled debug image/attach workflow or retain required tools/modules |
| Rollback restores service but reintroduces CVEs | Previous image has known vulnerabilities | Grant a time-bound exception, reduce exposure, and ship a fix quickly |
| Switching JDK vendors causes runtime differences | Differences in providers, crypto, timezone, packaging, or support policy | Run compatibility tests and approve vendor migration separately |

## 14. Checklist for Selecting and Patching a Runtime Image

- [ ] Selected a JDK 21 vendor with a clear support lifecycle and security advisory channel.
- [ ] Confirmed license/redistribution terms for the exact binary and image.
- [ ] Chosen JDK, vendor JRE/runtime image, or custom `jlink` based on operational needs.
- [ ] Verified modules, TLS providers, CAs, locales, timezones, fonts, and native libraries.
- [ ] Selected a supported base OS with the right libc and CPU architecture.
- [ ] Separated build stage and runtime stage if a compiler is not needed in production.
- [ ] Pinned base image digests and configured automation to propose digest-update PRs.
- [ ] Established separate patching processes for the OS layer and the JDK layer.
- [ ] Generated SBOMs, scanned for CVEs, verified provenance, and signed artifacts per policy.
- [ ] Configured containers to run non-root with least privilege and no secrets in image layers.
- [ ] Verified memory/CPU limits and JVM ergonomics inside the container.
- [ ] Tested the final image on the exact production runtime, OS, and architecture.
- [ ] Established canary rollout, digest verification across all replicas, and controlled rollback.
- [ ] Recorded version, vendor, build, base image, digest, scan results, and approvals.

## References

- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): LTS status and support milestones per Oracle product.
- [Oracle JDK 21 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/21all-relnotes.html): JDK 21 updates/builds, security baselines, and CPU upgrade recommendations.
- [Oracle Java Downloads](https://www.oracle.com/java/technologies/downloads/): current JDK 21 binaries and release-specific license terms.
- [Eclipse Temurin Support](https://adoptium.net/support/): Temurin-specific support timeline and update stream.
- [Eclipse Temurin Container Images](https://adoptium.net/installation/containers): JDK/JRE tags, base OS variants, and image architectures.
- [The jlink Command — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jlink.html): creating custom runtime images from modules and transitive dependencies; developers are responsible for updating the resulting image.
- [The jdeps Command — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeps.html): `--print-module-deps` for obtaining module dependencies for `jlink`.
- [Docker Build Best Practices](https://docs.docker.com/build/building/best-practices/): pinning base image versions/digests and workflows for updating base images.
- [Docker Build: Find and Fix Vulnerabilities](https://docs.docker.com/learn/content/find-and-fix-vulnerabilities-before-you-ship/): building with SBOM and provenance, and updating pinned digests.
