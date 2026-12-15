# Choosing a Maintained musl-Supported JDK Distribution

When running Java on Alpine Linux, you need to select a JDK distribution with binaries built and tested for `musl libc`. A JDK that merely states general Linux support or container compatibility is not sufficient proof of Alpine compatibility. Check the platform matrix, security update schedule, support end dates for the Java version, CPU architecture, and image tags maintained directly by the vendor.

As of this lesson update (November 2026), practical options for new applications include Eclipse Temurin, Amazon Corretto, and BellSoft Liberica. Java 25 is the latest LTS; Java 21 remains a suitable LTS if the application or its libraries are not yet ready to upgrade to Java 25. Java 16 is a feature release that has reached the end of regular support, so do not choose JDK 16 for new production deployments merely to match the version of this lesson.

## 1. Criteria for choosing a maintained musl JDK

A suitable distribution should simultaneously meet the following criteria:

1. **Clearly published musl builds:** documentation must explicitly specify Alpine/musl or Linux musl, rather than inferring from a generic Linux tag.
2. **Still receiving patches:** the vendor still publishes CPU/security updates for the selected major version and corresponding image/base OS.
3. **Appropriate support window:** prefer LTS for services requiring long-term operation; verify the vendor's exact end-of-support date.
4. **Right architecture:** confirm the image provides `linux/amd64`, `linux/arm64`, or whatever architecture your actual cluster uses.
5. **Compatible native dependencies:** JNI, JNA, agents, `.so` libraries, and helper executables must work with musl.
6. **Appropriate support level:** distinguish between community support and commercial support with SLAs or incident-handling contracts.
7. **Updatable and controllable image:** use specific tags, track digests, scan for vulnerabilities, and follow a patch upgrade schedule.

Do not judge solely by image size or brand name. A small image without proper patches, missing the target deployment architecture, or unable to run native dependencies will increase operational costs.

## 2. Current options with Alpine/musl builds

### Eclipse Temurin

Eclipse Temurin is published by Adoptium. Docker Official Images currently provide Alpine tags for Java 17, 21, and 25, with both JDK and JRE variants. Example Java 25 tags include:

```text
eclipse-temurin:25-jdk-alpine-3.24
eclipse-temurin:25-jre-alpine-3.24
```

You can pin a specific patch release, such as `25.0.5.1_2-jdk-alpine-3.24`, instead of only using a major tag like `25-jdk-alpine`. Adoptium publishes its update schedule following the OpenJDK cycle and commits to supporting LTS releases for at least four years. Direct support from Adoptium is community support; if a commercial SLA is needed, choose a Temurin support provider listed by Adoptium.

Temurin fits well when a development team wants a widely used OpenJDK build, a transparent release process, and ready-made Alpine JDK/JRE images. Check tags by target architecture and Alpine version before each upgrade.

### Amazon Corretto

Amazon Corretto is a no-cost OpenJDK distribution with an LTS schedule published by AWS. AWS confirms that Corretto 17, 21, and 25 support Linux using musl on Alpine Linux 3.21 and later. Docker Official Images provide JDK tags per Alpine version, for example:

```text
amazoncorretto:25-alpine3.24-jdk
amazoncorretto:21-alpine3.24-jdk
```

According to the Corretto support calendar published by AWS at the time of this lesson update, Corretto 25 LTS is scheduled to receive updates until July 2032 and reach end of support in October 2032; Corretto 21 LTS is scheduled to reach end of support in October 2030. AWS plans quarterly scheduled updates and may issue out-of-band emergency fixes.

Corretto is worth considering when you need a free LTS with a long support window, especially for workloads running on AWS. Even so, verify the exact Alpine tag and supported Alpine version; a Corretto image based on Amazon Linux or Debian is not a musl image.

### BellSoft Liberica JDK

BellSoft provides Liberica JDK and JRE images for Alpine, including a repository that explicitly specifies the musl variant:

```text
bellsoft/liberica-openjdk-alpine-musl:25
bellsoft/liberica-openjre-alpine-musl:25
```

BellSoft publishes images for x86_64 and AArch64/arm64. Tag lists include LTS lines such as Java 17, 21, and 25; the Alpine musl repository is updated regularly. BellSoft also offers commercial Liberica support options. If a support contract is needed, confirm the Java version, operating system, architecture, and response times covered by the specific support plan.

Liberica is suitable when you need an explicit musl image option, multiple registry options, or want to evaluate direct JDK vendor support. When using it, verify the tag and digest of the exact `alpine-musl` repository to avoid confusing it with Alpine or Linux repositories configured with a different libc.

## 3. Comparison by operational needs

| Distribution | Example Alpine/musl tag | Notable support policy | Suitable when |
|---|---|---|---|
| Eclipse Temurin | `eclipse-temurin:25-jdk-alpine-3.24` | LTS supported by Adoptium for at least 4 years; community support, SLAs via partners | Want a popular OpenJDK build, clear JDK/JRE images, and a broad community |
| Amazon Corretto | `amazoncorretto:25-alpine3.24-jdk` | Corretto 25 LTS scheduled for updates until 2032; free regular updates | Need a long LTS timeframe, especially in AWS environments |
| BellSoft Liberica | `bellsoft/liberica-openjdk-alpine-musl:25` | Has musl images for x86_64/arm64 and commercial support options | Need a dedicated musl repository or want to evaluate direct vendor support |

The tags in the table are real examples from image listings at the time of writing, not a guarantee that those tags will exist forever. Major tags like `25` may point to newer patches later. For production builds requiring reproducibility, pin the patch release and digest after testing.

## 4. Should you choose Java 25 LTS or Java 21 LTS?

Java 25 is the current LTS and is a sensible starting point for new systems if frameworks, libraries, agents, and build tools all support it. Java 21 remains a solid LTS choice when an application is already running stably on 21 or a dependency is not yet compatible with 25.

| Version | Status | Usage guidance |
|---|---|---|
| Java 25 | Current LTS | Prefer for new projects after verifying compatibility |
| Java 21 | Maintained LTS | Use for systems that need to stay on 21 or require a staged upgrade path |
| Java 17 | Older LTS, still vendor-maintained | Use when a framework or product still requires 17; plan an upgrade |
| Java 27 | Feature release, non-LTS | Choose only when there is a specific reason to use new features and a short upgrade cycle is acceptable |
| Java 16 | End of regular support lifecycle | Do not use as a new production runtime |

Do not infer a JDK's support schedule from the general upstream schedule. Different vendors may commit to different update windows. For example, Adoptium publishes a minimum four-year LTS support window, whereas AWS publishes separate schedules for each Corretto release. Document the vendor and end-of-support date in the application's operational records.

## 5. Choosing a JDK or JRE image?

A JDK is required during compilation and when the application needs tools such as `javac`, `jlink`, `jcmd`, or `jstack`. A production runtime that only needs to run the application can typically use a JRE image or a custom runtime to reduce unnecessary tooling.

With Temurin, separate Alpine JDK and JRE tags are available. Multi-stage Dockerfile example:

```dockerfile
FROM eclipse-temurin:25.0.5.1_2-jdk-alpine-3.24 AS build
WORKDIR /workspace
COPY . .
RUN ./mvnw -B -DskipTests package

FROM eclipse-temurin:25.0.5.1_2-jre-alpine-3.24 AS runtime
WORKDIR /app
COPY --from=build /workspace/target/app.jar /app/app.jar
USER 10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Both stages use the same Java line and the same Alpine version, avoiding libc environment differences between build time and runtime. If the application uses JNI, native libraries, or agents, confirm that the native files are built for the exact architecture and musl of the runtime stage.

Not every vendor publishes the same set of JDK/JRE tags for every major version and architecture. Before using a JRE tag, verify that the tag actually exists. If you need to create a custom runtime with `jlink`, use a JDK targeting musl to build the runtime image.

## 6. Verifying tag, architecture, and libc before finalizing

Do not choose a tag merely because its name contains `alpine`. Confirm that the image belongs to the right vendor, Java version, Alpine version, and target architecture.

Example with Temurin:

```sh
docker pull eclipse-temurin:25-jdk-alpine-3.24
docker run --rm eclipse-temurin:25-jdk-alpine-3.24 java -version
docker run --rm eclipse-temurin:25-jdk-alpine-3.24 sh -c "ldd --version; apk info musl; uname -m"
```

Inspect multi-architecture manifest:

```sh
docker buildx imagetools inspect eclipse-temurin:25-jdk-alpine-3.24
```

With Corretto, you can inspect the specific tag in Docker Official Images and run similarly:

```sh
docker pull amazoncorretto:25-alpine3.24-jdk
docker run --rm amazoncorretto:25-alpine3.24-jdk java -version
```

With Liberica, select the right musl repository:

```sh
docker pull bellsoft/liberica-openjdk-alpine-musl:25
docker run --rm bellsoft/liberica-openjdk-alpine-musl:25 java -version
```

These commands confirm that the image pulls and the JVM starts. They do not prove the entire application is compatible; you still need to run integration tests with actual native libraries.

## 7. Checking maintenance schedules and update processes

An image with a new tag does not automatically mean every component inside is patched. Track the JDK, Alpine base, system packages, and native dependencies.

Recommended process:

1. Record the vendor, major version, full tag, digest, architecture, and Alpine base.
2. Subscribe to the JDK vendor's CPU/security release schedule.
3. Track Alpine patches and update system packages when needed.
4. Scan images with your organization's security tooling, then triage CVEs by actual package and exploitability.
5. Rebuild the image from the new tag/digest, and run unit and integration tests inside the exact musl container.
6. Deploy via canary or workload groups, monitoring startup errors, native library loading, TLS, DNS, and performance.
7. Store the deployed digest for reproducibility or rollback.

For example, the tag `25-jdk-alpine-3.24` can be updated to a new JDK patch while the tag name remains unchanged. Therefore, pinning only a major tag is not enough to accurately reproduce a build. Use a specific patch tag combined with a digest; still update the digest on your security patch cycle.

## 8. When to choose a glibc image

If an essential native library only publishes glibc binaries, or if the vendor does not support musl for the required architecture, choose a JDK distribution on a glibc image such as Debian, Ubuntu, or UBI. Do not try to stick with Alpine by copying glibc libraries into a musl image or installing compatibility layers without vendor confirmation.

Before deciding, list all native components:

- JNI/JNA provided by the application or third-party libraries.
- Java agents, profilers, and APM agents.
- Native transports, compression, imaging, cryptography, or database client libraries.
- Executables invoked via `ProcessBuilder`.
- Monitoring and diagnostic tools with native binaries.

If any required component lacks a maintained musl build, a glibc image is usually easier to operate and support.

## 9. Sample decision rules

For a new service, the following rules can be applied:

- Choose Java 25 LTS if frameworks and dependencies have confirmed compatibility.
- Choose Corretto 25 if a long LTS schedule, no-cost updates, and the AWS ecosystem are priorities.
- Choose Temurin 25 if you want a popular community OpenJDK build and clear Alpine JDK/JRE images.
- Choose Liberica 25 if you need a dedicated musl repository or want to evaluate BellSoft's commercial support options.
- Choose Java 21 LTS if the application cannot yet upgrade to 25.
- Choose a glibc image if the native stack does not support musl.

This is a starting point for evaluation, not a substitute for testing the application and verifying vendor support terms. The final decision should record the Java version, vendor, tag/digest, Alpine version, architecture, support window, and the owner responsible for updates.

## 10. Takeaways

- Choose a JDK with musl builds explicitly published by the vendor.
- Temurin, Corretto, and Liberica currently offer images or binaries suited for Alpine/musl on recent LTS releases.
- Java 25 LTS is a sensible default for new projects; Java 21 LTS remains appropriate when compatibility requires it.
- Distinguish between community support, no-cost update schedules, and commercial support with SLAs.
- Verify the exact Alpine version, CPU architecture, JDK/JRE tag, and native dependencies.
- Pin tags/digests, follow security releases, and test in the production image.
- If the native stack only supports glibc, choose a maintained glibc image.

## References

- [Eclipse Temurin Docker Official Images](https://github.com/docker-library/docs/blob/master/eclipse-temurin/README.md) — Alpine tags for JDK/JRE and image variants.
- [Temurin Support and Release Roadmap](https://adoptium.net/support) — community support, LTS support, and release schedule.
- [Amazon Corretto Docker Official Image](https://hub.docker.com/_/amazoncorretto) — Alpine tags, JDK variants, and supported architectures.
- [Amazon Corretto FAQs and Support Calendar](https://aws.amazon.com/corretto/faqs/) — musl support on Alpine and LTS timelines.
- [BellSoft Liberica JDK Containers](https://bell-sw.com/libericajdk-containers) — Alpine/musl images, registries, and architectures.
- [Liberica Alpine musl Docker tags](https://hub.docker.com/r/bellsoft/liberica-openjdk-alpine-musl/tags) — actual tags and updates of the musl repository.
