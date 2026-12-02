# Checking Resources, Configurations, and Files Prohibited from Packaging

A JVM library that builds successfully does not automatically mean it is safe to publish. A JAR file can lack resources required by the API, contain developer-machine-specific configuration, accidentally bundle test data, or inadvertently carry passwords, tokens, and private keys. These defects often surface only after users download the library from Maven Central and run it in a different environment.

In the **Library Preparation** chapter of the `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL` module, the package inspection step verifies three things: **required resources are present**, **configuration works outside the author's machine**, and **no unauthorized internal data or files are included**. This must happen before signing and publishing artifacts so every published file has passed verification.

## 1. Understanding what content enters the artifact

For a Maven project using standard layout, source directories normally play these roles:

| Path | Purpose | Included in main JAR? |
| --- | --- | --- |
| `src/main/java/` | Main Java source code | Compiled classes are packaged into the JAR; .java files are not included in the JAR by default. |
| `src/main/resources/` | Runtime resources for the app/library | Usually yes; preserves relative paths inside the JAR. |
| `src/test/java/` | Test source code | Not included in the main JAR. |
| `src/test/resources/` | Data and configs for tests | Not included in the main JAR. |
| `target/classes/` | Compiled classes and processed resources | Source content normally packaged by Maven JAR Plugin. |
| `target/test-classes/` | Compiled test classes and test resources | Not included in the main JAR. |
| `target/` | Build outputs, reports, temporary artifacts | Never arbitrarily package this entire directory. |

By default, Maven treats `src/main/resources` as resources of the main artifact and copies them into the output directory (usually `target/classes`). Resources in `src/test/resources` are copied into a separate output directory for tests. When creating the JAR, Maven JAR Plugin packages matching contents from the main output.

Example layout:

```text
library/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/
    │   │   └── dev/acme/report/ReportClient.java
    │   └── resources/
    │       ├── META-INF/
    │       │   └── services/
    │       │       └── dev.acme.report.spi.ReportFormatter
    │       └── dev/acme/report/
    │           └── default-template.json
    └── test/
        ├── java/
        │   └── dev/acme/report/ReportClientTest.java
        └── resources/
            └── fixtures/
                └── report-sample.json
```

In this example, `default-template.json` and the Service Provider Interface (SPI) registration file may be required by the library at runtime, so they must appear in the JAR. `report-sample.json` is only used in tests, so it must not appear in the main artifact.

Resource paths inside the JAR are part of the library's usage contract. If source code reads `/dev/acme/report/default-template.json`, the file must reside at that exact path after packaging. Renaming or placing a resource in the wrong directory can let the library build while throwing `FileNotFoundException` or returning `null` when users run it.

## 2. Classifying resources and configurations before packaging

Not every file in `src/main/resources` should be published as-is. Classify by purpose and sensitivity:

| Category | Examples | Handling |
| --- | --- | --- |
| Public runtime resources | Default templates, JSON schemas, error messages, small lookup data | Package if required by API/runtime; check exact path and encoding. |
| Extension registrations | `META-INF/services/*`, framework metadata, default logging config | Keep exact names and contents; check framework merge requirements when building shaded JARs. |
| Sample configs | `application-example.yml`, `client-config.sample.properties` | May be distributed once secrets are stripped and customization instructions are documented. |
| Dev-environment configs | Localhost URLs, dev profiles, mock configs | Usually for test/dev only; do not place in runtime artifacts unintentionally. |
| Secrets and credentials | API tokens, passwords, private keys, keystores, cloud credentials | Must never be placed in JARs, POMs, source archives, logs, or any published file. |
| Test data | Fixtures, snapshots, sample files with real data | Keep in test sources or private test storage; include reviewed public examples only when truly needed. |
| Internal operational files | Logs, dumps, coverage reports, IDE configs, temp files | Exclude from artifacts. |
| Development docs | Contributor guides, internal scripts | Choose a separate distribution channel; do not include in runtime JARs by default. |

Sample configs can be a helpful part of the usage API. For example, a connectivity library can supply `client-config.sample.properties` documenting property names and non-sensitive default values. Users will create their own real config in their application. However, **sample files must never contain real tokens, real passwords, or internal endpoints**.

For libraries, avoid packaging environment-specific configs of the consuming application. A library should receive configuration via constructors, builders, APIs, or injection mechanisms supplied explicitly by the application. If a library reads a default config file on its own, clearly document the resource name and path, precedence order, override mechanism, and behavior when the file is absent.

## 3. Keeping configuration independent of the publisher's machine

A publicly distributed library must work in environments the author does not control. Therefore, never bake values that are only valid on a developer's machine into the artifact.

Signs to audit:

- Absolute paths such as `C:\Users\...`, `/home/alice/...`, or internal workspace directories.
- `localhost` URLs, staging/private hostnames, corporate network IP addresses.
- Profile names such as `dev`, `local`, or `sandbox` enabled by default in a release.
- Tokens, passwords, private keys, or connection strings containing credentials.
- Debug, trace, or verbose logging flags unsuitable as production defaults.
- Values tied to the build machine's timezone, locale, encoding, or OS.
- Build placeholders replaced with empty strings or wrong values by filtering.

Example of a safe sample config:

```properties
# client-config.sample.properties
service.base-url=https://api.example.invalid
service.connect-timeout-ms=3000
service.read-timeout-ms=10000
service.api-token=<set-in-consuming-application>
```

The `.invalid` domain is reserved for examples, not a live endpoint. The consuming application must supply the token at runtime. If the library needs environment variables, document variable names and how to pass them; do not package environment variable values inside the JAR.

### Build configuration is not runtime configuration

Distinguish two groups:

- **Build configuration**: plugins, compiler release, encoding, resource filtering, release profiles, and packaging parameters. These govern how the package is built.
- **Runtime configuration**: endpoints, timeouts, feature flags, credentials, and values used by the library at runtime. These must be supplied or overridden by the consuming application.

Do not place `settings.xml`, Maven repository credentials, or signing configs into the JAR. Those belong to the build/CI environment and must be managed via a secret store or appropriate security mechanism.

## 4. Controlling resource filtering in Maven

Maven Resources Plugin can substitute placeholders in resources with property values. This is useful for text files that genuinely need version/build metadata, yet it can also corrupt files if applied indiscriminately.

Example configuration explicitly specifying encoding and enabling filtering for a text config directory:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
</properties>

<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>false</filtering>
        </resource>
        <resource>
            <directory>src/main/resources-filtered</directory>
            <filtering>true</filtering>
            <includes>
                <include>**/*.properties</include>
                <include>**/*.yml</include>
            </includes>
        </resource>
    </resources>
</build>
```

In the example, regular resources are copied verbatim, while only selected text files in `src/main/resources-filtered` undergo filtering. Ensure configuration reflects actual project directories; do not declare the same file under multiple resource roots with conflicting rules unintentionally.

If the project version needs to appear in a resource, a placeholder such as `${project.version}` can be used in filtered text files. Before releasing, verify the content was substituted accurately. Avoid enabling filtering on:

- Images, fonts, archives, PDFs, binary files, and non-text resources.
- Certificates, keystores, or encrypted data.
- Files whose syntax contains `${...}` expressions easily mistaken for Maven placeholders.
- Resources whose exact bytes must stay unchanged.

For text resources that must preserve framework placeholders, configure delimiters/escaping or separate resource roots rather than applying global filtering. Always inspect contents inside the built JAR, not just source files.

## 5. Declaring exclusions for the main JAR

Maven JAR Plugin normally packages the main output directory contents. If the project has a legitimate reason for extra files to appear there, specific includes/excludes can be declared. Example:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-jar-plugin</artifactId>
            <version>3.4.2</version>
            <configuration>
                <excludes>
                    <exclude>**/*.log</exclude>
                    <exclude>**/*.dump</exclude>
                    <exclude>internal/**</exclude>
                    <exclude>secrets/**</exclude>
                </excludes>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is a defensive example, **not a safety filter replacing proper source tree hygiene**. If a secret is already in `src/main/resources`, the proper fix is removing it from source, revoking/rotating credentials if needed, and moving config to a secret store. Excludes in the JAR Plugin do not automatically remove secrets from the sources archive, shaded artifacts, attached artifacts, POM, logs, or other packages.

Be careful with broad excludes such as `**/*.json` or `**/*.yml`: they can accidentally strip schemas, templates, and default configs needed at runtime. Favor a clear directory layout and an allowlist of releasable files; use path-specific excludes, then inspect actual packages.

For a library with multiple artifact types (main JAR, sources, Javadoc, shaded JAR, distribution ZIP), inspect each artifact individually. A file excluded from the main JAR can still slip into the sources JAR or ZIP package if packaging configurations differ.

## 6. Files that must never enter a release package

The list below covers content types to exclude from public artifacts. Not every filename is always sensitive in every project, yet if present its purpose must be verified before releasing.

| File/data type | Example names or indicators | Risk |
| --- | --- | --- |
| Secrets, tokens, passwords | `.env`, `credentials.json`, `application-prod.yml`, strings `password=`, `api_key=` | Compromise of system/service access. |
| Private keys and keystores | `*.key`, `id_rsa`, `*.p12`, `*.jks`, `*.keystore` | Exposure of signing identities, TLS, or access keys. |
| Maven/CI credentials | `settings.xml` with server passwords, CI tokens, auth files | Exposure of publish rights or private repository access. |
| Internal certificates | Private CAs, private client certificates, corporate truststores | Exposes infrastructure or ties artifact to internal environments. |
| Logs and dumps | `*.log`, `*.hprof`, heap dumps, thread dumps | Can contain user data, request headers, tokens, and operational info. |
| Private test data | Fixtures containing emails, phone numbers, access tokens, or production data | Leakage of personal data or trade secrets. |
| Outputs and caches | `target/`, `.gradle/`, `.m2/`, `.idea/`, `.classpath` | Breaks package layout, bloats size, leaks internal paths/environments. |
| Unintended internal source/tests | `src/test/**`, deploy scripts, local config files | Publishes logic and tooling outside the distribution API. |
| OS/editor files | `.DS_Store`, `Thumbs.db`, swap/backup `*.bak`, `*~` | Clutter, leaks usernames or local data. |
| Copies of other artifacts | Old JARs, `*-SNAPSHOT.jar` files, experimental artifacts | Causes version and provenance confusion. |

**Do not confuse public signatures with private keys.** Detached `.asc` signature files published alongside artifacts can be valid parts of the verification workflow. Secret keys used to create signatures, exported secret key files, and passphrases must never be distributed.

Similarly, a `LICENSE`, `NOTICE`, or license metadata file is not internal clutter to remove. These can be essential notices regarding usage rights and distribution obligations. Include required license details in the POM and/or package per the applicable license. Never delete legal documents merely to reduce size.

## 7. Preparing metadata and accompanying resources for consumers

A JVM library release usually involves multiple related artifacts:

```text
retry-client-1.6.0.jar
retry-client-1.6.0.pom
retry-client-1.6.0-sources.jar
retry-client-1.6.0-javadoc.jar
retry-client-1.6.0.jar.asc
retry-client-1.6.0.pom.asc
...
```

The main JAR must contain the right compiled code and runtime resources. The POM needs accurate coordinates, project metadata, and dependencies matching runtime usage. Sources and Javadoc are supplementary artifacts for IDEs/users; build them with proper settings and check current repository publishing requirements. Signatures are created at the artifact-signing stage once contents are finalized.

### Checking the POM

The published POM should accurately represent:

- `groupId`, `artifactId`, `version`, and `packaging`.
- Project name, description, and URL.
- Applicable licenses.
- Appropriate developer and SCM details.
- Dependencies genuinely needed by consumers, with accurate scopes and optional flags.
- Dependency management/BOMs and exclusions where needed.
- No internal repositories, personal machine paths, credentials, or secret properties.

Example metadata section:

```xml
<name>Retry Client</name>
<description>Client library for retry-aware operations</description>
<url>https://example.org/retry-client</url>

<licenses>
    <license>
        <name>Apache License, Version 2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        <distribution>repo</distribution>
    </license>
</licenses>

<scm>
    <connection>scm:git:https://example.org/acme/retry-client.git</connection>
    <url>https://example.org/acme/retry-client</url>
</scm>
```

This is an illustrative snippet. Only declare licenses, SCM, and organization details matching the actual project; do not copy example values into a release POM.

## 8. Inspecting JAR contents after building

Do not guess JAR contents from the source directory tree. Build the artifact and inspect it directly.

Common Maven commands:

```bash
mvn clean verify
mvn package
jar tf target/retry-client-1.6.0.jar
```

In Windows PowerShell, `jar.exe` can be called if the JDK is in PATH. `jar tf` only lists entries; to inspect file contents, extract into a separate temporary directory to view. Never extract over the source tree or a working directory holding important data.

Expected indicators:

```text
dev/acme/report/ReportClient.class
dev/acme/report/default-template.json
META-INF/services/dev.acme.report.spi.ReportFormatter
META-INF/MANIFEST.MF
```

Unexpected indicators in a standard runtime JAR:

```text
dev/acme/report/ReportClientTest.class
fixtures/report-sample.json
.env
settings.xml
id_rsa
application-prod.yml
logs/publish.log
target/surefire-reports/...
```

These are examples to guide inspection, not an absolute mechanical blocklist. A config file might be required by the library at runtime; verify its role before deciding. However, secrets, private keys, credentials, and private data must never be published.

### Using quick inspection commands

On Unix-like shells, list and filter notable entries:

```bash
jar tf target/retry-client-1.6.0.jar > jar-contents.txt

grep -Ei '(^|/)(\.env|settings\.xml|id_rsa|secrets?/|logs?/|target/|\.idea/)|\.(log|dump|hprof|jks|p12|key|bak)$' jar-contents.txt
```

The command above is only an indicator filter, not a complete secret-detection tool. Secrets can live in innocuously named files such as `application.yml`, `config.properties`, or even inside bytecode. Audit both contents and source history.

You can inspect the manifest:

```bash
unzip -p target/retry-client-1.6.0.jar META-INF/MANIFEST.MF
```

Check fields such as `Implementation-Version`, `Automatic-Module-Name`, or `Multi-Release` if used by the project. The manifest must not contain personal paths, sensitive CI details, or attributes meaningless to consumers.

## 9. Checking sources JAR, Javadoc, and transformed artifacts

Sources and docs can be built as separate artifacts:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-source-plugin</artifactId>
    <version>3.3.1</version>
    <executions>
        <execution>
            <id>attach-sources</id>
            <goals>
                <goal>jar-no-fork</goal>
            </goals>
        </execution>
    </executions>
</plugin>

<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-javadoc-plugin</artifactId>
    <version>3.11.2</version>
    <executions>
        <execution>
            <id>attach-javadocs</id>
            <goals>
                <goal>jar</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This config illustrates attaching both artifacts to the build lifecycle; plugin versions, Javadoc options, and release policies must be checked per JDK/project. A sources JAR can contain comments or source files not compiled into the main JAR; therefore, audit it separately rather than assuming filtering the main JAR filtered the sources JAR.

If using Maven Shade Plugin or a fat-JAR tool, additionally verify:

- Service descriptors under `META-INF/services/` are merged properly.
- Licenses and NOTICE files of dependencies are handled per license obligations.
- Signature files `META-INF/*.SF`, `*.RSA`, `*.DSA` from dependency JARs are not carried verbatim into the shaded JAR if contents were transformed.
- Same-named resources are not silently overwritten.
- Package relocation does not break service loaders, reflection, serialization, or module descriptors.

A shaded JAR is a distinct artifact in content compared to a plain JAR. If publishing both, define classifiers/coordinates clearly, inspect contents separately, and generate signatures only after each final file is produced.

## 10. Automating checks before signing and publishing

A pre-release step should inspect packages right after artifact creation and before signing. Reference sequence:

```mermaid
flowchart TD
    A[Prepare source and build configuration] --> B[Clean build]
    B --> C[Build JAR, POM, sources, and Javadoc]
    C --> D[List contents of each artifact]
    D --> E{Runtime resources complete and at right paths?}
    E -- No --> F[Fix resources or build configuration]
    E -- Yes --> G{Any secrets, private data, or internal files?}
    G -- Yes --> H[Remove, audit source, and rotate secrets if exposed]
    G -- No --> I[Inspect POM, dependencies, and licenses]
    I --> J{Bundle valid?}
    J -- No --> K[Fix configuration and rebuild]
    J -- Yes --> L[Sign exact final files]
    L --> M[Publish and run consumer verification]
```

A CI script can flag suspicious entry names, yet do not rely solely on a filename blocklist. Combine multiple check layers:

1. **File/entry list:** detect disallowed files per project conventions.
2. **Secret scanning:** run suitable secret scanners on the source tree and built artifacts; check tokens, private keys, passwords, and connection strings.
3. **Dependency inspection:** read the generated POM and dependency tree to catch internal repositories or non-publicly-accessible dependencies.
4. **Resource testing:** run tests that load resources from the packaged JAR itself, not just from `target/classes`.
5. **License/NOTICE check:** confirm required legal notices are included per distributed dependencies' terms.
6. **Supplementary artifact check:** scan the main JAR, sources JAR, Javadoc JAR, shaded JAR, and ZIPs separately.
7. **Save evidence:** record commit, version, checksums, build logs, and check results before signing.

If a credential is found in an artifact or commit, deleting the file from the next build **does not revoke an exposed credential**. Revoke/rotate the secret, review repository/archive history, and handle the release per the organization's incident policy. Do not re-publish a signed artifact under the same version as if contents never changed; published releases must be handled via a new version and repository policy.

## 11. Practice exercise: pre-release bundle review

A team is preparing to release `dev.acme:report-client:2.3.0`. After running `mvn clean verify`, the team obtains:

```text
target/report-client-2.3.0.jar
target/report-client-2.3.0-sources.jar
target/report-client-2.3.0-javadoc.jar
target/report-client-2.3.0.pom
```

Listing the main JAR's contents reveals:

```text
dev/acme/report/ReportClient.class
dev/acme/report/default-template.json
dev/acme/report/application-prod.yml
META-INF/services/dev.acme.report.spi.ReportFormatter
META-INF/MANIFEST.MF
```

`application-prod.yml` contains:

```yaml
service:
  base-url: https://internal-api.corp.example
  api-token: "prod-token-value"
```

In the source tree, this file sits at `src/main/resources/dev/acme/report/`. `default-template.json` is a resource needed by the API, and `ReportFormatter` is registered via SPI.

**Questions:**

1. Which entries may be valid runtime resources? Which entry must be addressed before publishing?
2. Why is putting `application-prod.yml` into the JAR risky, even if the file is only used in production?
3. If Maven JAR Plugin excludes are used to drop this file, which other artifacts must be audited?
4. Which test can prove `default-template.json` and SPI still work after packaging?
5. If a real token was already published publicly, does merely deleting the file and re-releasing the same version resolve the risk?

**Solution guide:**

1. `ReportClient.class`, `default-template.json`, and the service descriptor may be required at runtime. `application-prod.yml` contains an internal endpoint and a real token, so it must not be distributed.
2. Public artifacts can be downloaded and extracted by anyone. The token can be abused; the internal hostname also leaks infrastructure details and ties the library to a private environment.
3. Audit the sources JAR, Javadoc JAR, shaded JAR, distribution ZIPs, and all attached artifacts. Better yet, move production configs out of release source/resources and pass needed details from the consuming environment.
4. Run tests on a classpath containing only the packaged JAR: load the resource via `Class.getResourceAsStream("/dev/acme/report/default-template.json")`, and use `ServiceLoader.load(ReportFormatter.class)` to confirm providers are discovered. Do not test only against `target/classes`.
5. No. Revoke/rotate the exposed token, assess impact, and release a fix under a new version per workflow. Already-published release artifacts must not be silently overwritten.

## 12. Package acceptance criteria before signing

Before signing artifacts and submitting to Maven Central, the team can record results using the following table:

| Item | Pass condition |
| --- | --- |
| Compiled code | Correct packages/APIs, free of test classes or temporary outputs. |
| Runtime resources | Complete files, accurate paths, encoding, and post-filtering contents. |
| Sample configs | No credentials; defaults safe for public environments with override docs. |
| Publisher machine configs | No personal paths, internal hostnames, tokens, or settings containing credentials. |
| Tests and fixtures | Excluded from runtime artifacts; contain no private data. |
| POM | Accurate GAV, packaging, project metadata, and dependencies; no internal repositories/credentials exposed. |
| Sources/Javadoc | Accurate contents, free of secrets or internal files; build passes project requirements. |
| License/NOTICE | Preserved and distributed per applicable license obligations. |
| Transformed artifacts | Shaded/attached artifacts verified independently; valid metadata and service descriptors. |
| Secret scan | Zero secrets found in source and all releasable artifacts; findings resolved before publishing. |
| Evidence | Checksums, build logs, commit, and review results saved per version. |

Only after all checks pass should you sign **the exact final files** to be released. Any byte change after signing invalidates the signature. Once published, re-verify public files and run consumer tests to ensure users receive the exact verified contents.

Good library preparation starts by controlling content right in the source tree, continues with direct inspection of every built artifact, and only then moves to signing and publishing. A trustworthy release package includes all code and resources users need, provides configuration suited to consuming environments, preserves required legal notices, and carries no secrets or internal traces from the publisher's machine.
