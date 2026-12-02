# Understanding Plugin-Generated Checksums and Requirements You Still Must Prepare

## 1. Which Part Does the Maven Publishing Plugin Handle?

When releasing a JVM library to Maven Central, the team must produce a set of files that can be identified, verified, and downloaded. Example release:

~~~text
com.example.libs:slugify-core:1.2.0

slugify-core-1.2.0.pom
slugify-core-1.2.0.jar
slugify-core-1.2.0-sources.jar
slugify-core-1.2.0-javadoc.jar
~~~

Each content file also needs a corresponding GPG/PGP signature and checksums as required by Central. Publishers must also prepare a POM with accurate metadata, verify the namespace, grant permissions to the publishing account, and configure credentials securely.

Sonatype's **Central Publishing Maven Plugin** automates packaging and submitting deployments to Central Publisher Portal. One task the plugin performs automatically is generating checksums for files in the bundle. However, the plugin **does not automatically satisfy every condition for a valid bundle**: it does not generate source/Javadoc JARs on your behalf, does not sign artifacts with GPG itself, and does not guarantee the POM contains all mandatory metadata.

Distinguish two groups of responsibilities:

- **Plugin automates:** collects built/attached Maven artifacts, generates checksums per configuration, creates the bundle ZIP, authenticates uploads, and waits for the chosen deployment state.
- **Project must prepare/configure:** valid GAV coordinates and namespace, JAR contents, sources/Javadoc JARs, POM metadata, GPG signatures, Portal user token, publishing permissions, and release verification workflows.

~~~mermaid
flowchart TD
    SRC["Source code and POM"] --> BUILD["Maven compile / test / package"]
    BUILD --> JAR["Main JAR"]
    BUILD --> SRCJAR["Sources JAR"]
    BUILD --> DOCJAR["Javadoc JAR"]
    POM["Complete POM metadata"] --> STAGE["Artifact set ready"]
    JAR --> STAGE
    SRCJAR --> STAGE
    DOCJAR --> STAGE
    KEY["GPG private key"] --> SIGN["Maven GPG Plugin signs files"]
    STAGE --> SIGN
    SIGN --> CHECK["Central Publishing Plugin<br/>generates checksums"]
    CHECK --> ZIP["Bundle ZIP"]
    TOKEN["Portal user token"] --> UPLOAD["Upload to Central Portal"]
    ZIP --> UPLOAD
    UPLOAD --> VALIDATE["Validation / publish"]
~~~

The diagram shows checksum generation is one stage of the publishing plugin after the project has already produced the required artifacts and signatures. If inputs lack a JAR or the POM lacks required information, successful checksum generation by the plugin will not automatically make the release compliant.

## 2. What Are Checksums and Why Does Maven Central Require Them?

A **checksum** is a hash value computed from the bytes of a file. Downloaders can recompute the hash on the received file and compare it against the published value to detect altered or corrupted content during transfer/download.

For example, an artifact directory may contain:

~~~text
slugify-core-1.2.0.jar
slugify-core-1.2.0.jar.md5
slugify-core-1.2.0.jar.sha1
slugify-core-1.2.0.jar.sha256
slugify-core-1.2.0.jar.sha512
~~~

Checksum files hold the hexadecimal digest for the corresponding algorithm. They are auxiliary sidecar files beside the artifact, not a separate version of the library.

Under current Sonatype requirements:

- **MD5 and SHA-1 are mandatory checksums** for deployed files.
- **SHA-256 and SHA-512 are supported but not mandatory**.
- GPG/PGP signatures are a separate mechanism, distributed as .asc files.
- .asc signature files do not require checksums; checksum files do not require .asc signatures.

Checksums detect content discrepancies. Digital signatures bind content to a signing key. If an attacker replaces both the artifact and checksum on the same channel, checksums alone cannot prove provenance. To verify the publisher, users must check the signature and public key fingerprint through a trusted channel.

MD5 and SHA-1 remain required by Central for compatibility with the long-standing repository ecosystem, yet they should not be treated as strong anti-tampering guarantees. The all mode adds SHA-256 and SHA-512; GPG/PGP signatures with verified fingerprints remain the separate signing-origin verification layer.

Sidecar rules to remember: deployed content files require required checksums; .asc signature files do not require checksums, and checksum files do not require .asc signatures. Never create nested signatures for checksums or .asc.asc files.

## 3. How Does Central Publishing Maven Plugin Generate Checksums?

### 3.1. Default Behavior

Sonatype documentation currently lists plugin version **0.12.0**. When the plugin is configured and Maven deploy runs, the plugin:

1. Collects artifacts built by Maven or attached to the project.
2. Stages files according to Maven Repository Layout coordinates.
3. Generates checksums for files in the bundle per configuration.
4. Packages staged contents into a ZIP file, defaulting to central-bundle.zip.
5. Uploads the bundle to Central Publisher Portal using a user token.
6. Waits for the processing status per configuration.

The default value of the **checksums** option is **all**. This means the plugin generates all four checksum types: MD5, SHA-1, SHA-256, and SHA-512. Thus, under default settings, the team does not need custom scripts to hash each artifact.

### 3.2. Three Checksum Modes

| Checksums value | Plugin generates | When to use |
| --- | --- | --- |
| all | MD5, SHA-1, SHA-256, SHA-512 | Default; provides both required checksums and stronger algorithms |
| required | MD5 and SHA-1 | When generating only the two minimum checksums required by Central |
| none | Generates no checksums | Only when another tool has already generated and included valid checksums in the bundle |

Explicit configuration example:

~~~xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.12.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <checksums>all</checksums>
  </configuration>
</plugin>
~~~

Keep all in most cases. With required, the bundle still satisfies the minimum MD5/SHA-1 checksums but lacks plugin-generated SHA-256/SHA-512. With none, you must prove another tool generated checksums for required files; Sonatype documentation warns validation can fail when a bundle lacks checksums.

**Do not generate checksums a second time for the same files** when the plugin already generates them. Avoid letting multiple tools write to the same checksum files or produce values that fail to match final artifact bytes.

### 3.3. Which Content Does the Plugin Hash?

Checksums must be computed from the exact final bytes of the files to be published. Therefore, the plugin generates checksums after artifacts are staged. If the team modifies a JAR or POM after checksums were created, old checksum values no longer reflect the new content.

Proper sequence:

1. Build the JAR.
2. Produce the finalized POM.
3. Attach sources/Javadoc JARs.
4. Sign content files.
5. Let Central Publishing Plugin stage the bundle and generate checksums.
6. Inspect the bundle and upload.

In normal workflows, the plugin coordinates staging/checksums/bundling at the publish step. There is no need to write extra hashing tasks merely to satisfy Central's checksum requirements.

## 4. What Does the Plugin Not Generate?

This is the most important part when preparing a release. The plugin packages and submits files provided by Maven; it does not produce missing files and metadata by itself.

| Requirement | Generated by Central Publishing Maven Plugin? | What the project must do |
| --- | --- | --- |
| MD5/SHA-1 checksums | Yes, by default along with other types | Choose appropriate checksum mode; do not disable without a replacement tool |
| SHA-256/SHA-512 checksums | Yes in default all mode | Keep default to distribute stronger checksums as well |
| Main JAR | No | Built from source by Maven package/build |
| POM | Does not write metadata on behalf of project | Configure coordinates and mandatory POM fields |
| Sources JAR | No | Configure Maven Source Plugin |
| Javadoc JAR | No | Configure Maven Javadoc Plugin |
| GPG/PGP .asc signatures | No | Configure Maven GPG Plugin or equivalent signing tool |
| Verified namespace | No | Register/verify namespace in Central Portal |
| User token and publish rights | No | Generate token, grant namespace rights, store in Maven settings.xml/secret store |
| License and project docs | No | Provide real license, README, release notes, and project details |
| API/runtime compatibility checks | No | Run tests and consumer verification |

**Checksums do not replace signatures.** If a bundle has complete checksums yet lacks .asc files, Central can still reject it for missing signatures. Similarly, if a POM lacks developers or SCM, the plugin can still compute checksums for that POM; checksums do not make missing metadata valid.

## 5. Preparing POM Metadata Before Running Publish

### 5.1. Fields Required by Sonatype

The published POM must accurately describe the artifact. Key fields:

| POM field | Role |
| --- | --- |
| groupId | Top-level Maven namespace of the project |
| artifactId | Component name |
| version | Release version; must not end with -SNAPSHOT |
| packaging | Artifact type; defaults to jar, declare if different |
| name | Human-readable project name |
| description | Functional description |
| url | Project page or documentation |
| licenses | License under which the component is distributed |
| developers | Developer/organization details |
| scm | Source control management details, including connection and URL |

Sonatype requires accurate GAV coordinates, name/description/URL, licenses, developers, and SCM. The POM should also declare dependencies accurately so Maven/Gradle resolve transitive dependencies for consumers.

### 5.2. Illustrative POM

The domains, emails, and coordinates below are examples only. Real projects must replace them with verified information:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example.libs</groupId>
  <artifactId>slugify-core</artifactId>
  <version>1.2.0</version>
  <packaging>jar</packaging>

  <name>Slugify Core</name>
  <description>Java library for creating URL-friendly slugs.</description>
  <url>https://example.com/slugify-core</url>

  <licenses>
    <license>
      <name>Apache License, Version 2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
      <distribution>repo</distribution>
    </license>
  </licenses>

  <developers>
    <developer>
      <id>example-team</id>
      <name>Example Team</name>
      <email>maintainers@example.com</email>
      <organization>Example</organization>
      <organizationUrl>https://example.com</organizationUrl>
    </developer>
  </developers>

  <scm>
    <connection>scm:git:https://github.com/example/slugify-core.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/example/slugify-core.git</developerConnection>
    <url>https://github.com/example/slugify-core</url>
    <tag>v1.2.0</tag>
  </scm>
</project>
~~~

This example does not replace real dependency configuration. If the library uses dependencies needed by consumers at compile/runtime, declare them accurately in dependencies with appropriate scopes. Never allow test dependencies or VPN-only repositories to leak into public metadata.

### 5.3. The Publishing Plugin Does Not Fully Validate POMs

Sonatype documentation states explicitly that Central Publishing Maven Plugin does not enforce all POM metadata requirements. Therefore, a POM can be staged and checksummed by the plugin while still missing fields required by Portal.

Inspect the packaged POM inside the staging directory or bundle ZIP, not just the pom.xml in the source tree. Parent POMs, profiles, and properties can make the published POM differ from the snippet currently open in an editor.

## 6. Generating Sources JAR and Javadoc JAR

For projects with non-pom packaging, Sonatype requires each main JAR to have a corresponding source JAR and Javadoc JAR.

Example:

~~~text
slugify-core-1.2.0.jar
slugify-core-1.2.0-sources.jar
slugify-core-1.2.0-javadoc.jar
~~~

Maven does not guarantee these two auxiliary JARs will appear unless the project configures the corresponding plugins. You can use Maven Source Plugin and Maven Javadoc Plugin:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-source-plugin</artifactId>
      <version>3.4.0</version>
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
      <version>3.12.0</version>
      <executions>
        <execution>
          <id>attach-javadocs</id>
          <goals>
            <goal>jar</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

Versions in the example are pinned for reproducible builds; check plugin release notes and Maven/JDK requirements before using in real projects.

After building, inspect:

~~~bash
mvn -B -ntp clean package
jar tf target/slugify-core-1.2.0-sources.jar
jar tf target/slugify-core-1.2.0-javadoc.jar
~~~

The Sources JAR must contain source matching the main JAR; the Javadoc JAR must contain useful API documentation. Never generate empty files just to bypass validation. If providing sources or documentation is genuinely impossible, Sonatype documents a placeholder JAR exception with a README directing users to project info, though that is not standard for an ordinary library.

## 7. Generating GPG/PGP Signatures for Files

Central Publishing Maven Plugin does not sign artifacts. All deployed content files require corresponding .asc signatures per Sonatype requirements.

For a JAR library, the file set may include:

~~~text
slugify-core-1.2.0.pom
slugify-core-1.2.0.jar
slugify-core-1.2.0-sources.jar
slugify-core-1.2.0-javadoc.jar

slugify-core-1.2.0.pom.asc
slugify-core-1.2.0.jar.asc
slugify-core-1.2.0-sources.jar.asc
slugify-core-1.2.0-javadoc.jar.asc
~~~

Maven GPG Plugin can sign the project artifact, POM, and attached artifacts:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-gpg-plugin</artifactId>
  <version>3.2.8</version>
  <executions>
    <execution>
      <id>sign-artifacts</id>
      <phase>verify</phase>
      <goals>
        <goal>sign</goal>
      </goals>
    </execution>
  </executions>
  <configuration>
    <bestPractices>true</bestPractices>
    <passphraseEnvName>MAVEN_GPG_PASSPHRASE</passphraseEnvName>
  </configuration>
</plugin>
~~~

The plugin signs using GnuPG/keys configured in the runtime environment. Private keys and passphrases must be managed separately; never commit them into POM, settings.xml, or Git. bestPractices enables secret-handling controls; passphrases in batch/CI are provided via environment variables or GPG agent.

After signing, inspect each corresponding .asc file and verify with a trusted public key. If a POM/JAR is modified after signing, re-sign the changed file. Checksums are generated afterward by Central Publishing Plugin; they do not replace signatures.

## 8. Namespace and Portal User Token Still Must Be Prepared

The plugin needs credentials to upload yet cannot create publisher identity or publishing rights by itself.

Before publishing, you need:

- A Central Portal account able to sign in.
- A verified namespace matching the groupId.
- A publisher account/organization granted permissions on the namespace.
- A user token generated from Central Portal.
- A Maven server ID in settings.xml matching publishingServerId in the plugin.

Example settings.xml:

~~~xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>${env.CENTRAL_TOKEN_USERNAME}</username>
      <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

Environment variable names are examples. CI must supply them from a secret manager or protected variables. Never write user tokens directly into POM, Git, or logs.

The publishingServerId configuration must match the central ID above:

~~~xml
<configuration>
  <publishingServerId>central</publishingServerId>
</configuration>
~~~

If the token is valid yet the account lacks namespace permissions, upload can still be rejected. If the namespace is not Verified, the plugin cannot fix that by generating checksums or resubmitting bundles.

## 9. Complete Central Publishing Maven Plugin Configuration

The example below combines automatic checksums with the credential ID declared in settings.xml:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.sonatype.central</groupId>
      <artifactId>central-publishing-maven-plugin</artifactId>
      <version>0.12.0</version>
      <extensions>true</extensions>
      <configuration>
        <publishingServerId>central</publishingServerId>
        <deploymentName>com.example.libs:slugify-core:1.2.0</deploymentName>
        <checksums>all</checksums>
        <autoPublish>false</autoPublish>
      </configuration>
    </plugin>
  </plugins>
</build>
~~~

Here:

- extensions=true installs plugin integration into the Maven build.
- publishingServerId selects server credentials in settings.xml.
- deploymentName helps identify the deployment in Portal.
- checksums=all instructs the plugin to generate MD5, SHA-1, SHA-256, and SHA-512.
- autoPublish=false keeps publishing manual after validation. This is also the default.

Once source/Javadoc plugins, GPG signing, and Central Publishing are configured, run:

~~~bash
mvn -B -ntp clean deploy
~~~

Maven runs phases preceding deploy, including package and verify. Sources/Javadoc are attached, GPG plugin signs artifacts, and then Central Publishing Plugin stages them, generates checksums, packages the bundle, and uploads to Portal.

**Build SUCCESS does not necessarily mean the artifact is public.** With autoPublish=false, the plugin waits by default for the deployment to be validated; the publisher still must log into Central Portal and click Publish. To have CI auto-publish after validation, set autoPublish=true and optionally waitUntil=published so the command completes only once Portal confirms published.

Example auto-publishing CI configuration:

~~~xml
<configuration>
  <publishingServerId>central</publishingServerId>
  <checksums>all</checksums>
  <autoPublish>true</autoPublish>
  <waitUntil>published</waitUntil>
</configuration>
~~~

Enable auto-publish only when tag/release workflows have proper testing and approvals. waitUntil=published must accompany autoPublish=true; otherwise, the plugin cannot wait for a manual publish action not yet performed.

## 10. Inspecting the Bundle and Files Before Uploading

Central Publishing Maven Plugin by default creates the bundle ZIP in target/central-publishing/, named central-bundle.zip. The default staging directory is target/central-staging/.

After running Maven, inspect the staging structure:

~~~text
target/
├── slugify-core-1.2.0.jar
├── slugify-core-1.2.0.pom
├── slugify-core-1.2.0-sources.jar
├── slugify-core-1.2.0-javadoc.jar
├── slugify-core-1.2.0.jar.asc
├── slugify-core-1.2.0.pom.asc
├── slugify-core-1.2.0-sources.jar.asc
├── slugify-core-1.2.0-javadoc.jar.asc
├── central-staging/
│   └── com/example/libs/slugify-core/1.2.0/
│       ├── slugify-core-1.2.0.jar
│       ├── slugify-core-1.2.0.pom
│       ├── ...
│       └── checksum files
└── central-publishing/
    └── central-bundle.zip
~~~

Actual filenames and locations depend on Maven/plugin configuration. List ZIP contents with an available archive tool, for example:

~~~bash
unzip -l target/central-publishing/central-bundle.zip
~~~

Verify:

1. Every GAV has the right artifacts and POM.
2. Main JAR, sources, and Javadoc have exact names/classifiers.
3. Every deployed content file has an .asc signature.
4. MD5 and SHA-1 checksums are present and valid.
5. If checksums=all is used, SHA-256/SHA-512 checksums are also present.
6. No temporary build files, internal Maven metadata, credentials, or unintended artifacts exist.
7. The POM in the bundle has exact metadata after Maven parent/profile inheritance.

If you need to generate the bundle for preview or manual upload, use skipUpload=true. The plugin still stages and builds the bundle yet stops before uploading. Do not confuse this with skipPublishing=true: that option excludes module artifacts from the bundle instead of building the bundle and skipping upload.

## 11. Deployment Processing Flow and Status Meanings

Central Publishing Plugin can upload the bundle, wait for validation, or wait for publish. Key states:

| Status / wait point | Meaning |
| --- | --- |
| uploaded | Bundle was uploaded; validation may not yet be complete |
| validated | Portal validated the bundle and accepted it from a validation standpoint |
| publishing | Portal is performing publishing |
| published | Artifact has been published to Maven Central |
| failed | Upload, validation, or publish failed; inspect specific errors |

By default, the plugin uses autoPublish=false and waitUntil=validated. Consequently, a log ending with BUILD SUCCESS after validation may mean only that the deployment passed checks and awaits manual publishing.

To wait until public, enable:

~~~xml
<autoPublish>true</autoPublish>
<waitUntil>published</waitUntil>
~~~

Never tell users a release is available for download based solely on an upload success message. After publishing, check the POM/JAR URLs on Maven Central and test resolving the GAV from an independent consumer.

## 12. Common Errors

| Symptom | Common cause | What to check |
| --- | --- | --- |
| Portal reports missing checksums | checksums=none set, or bundle built by another tool missing files | Inspect checksums setting and .md5/.sha1 files in ZIP |
| Checksums exist yet validation fails | Checksums do not match final bytes or were generated before artifact changed | Recompute on exact files; never modify after bundling |
| Bundle missing sources/Javadoc | Source/Javadoc plugins unconfigured or executions did not run | Check attached artifacts in staging |
| Bundle missing .asc | GPG plugin unconfigured or signed only main JAR | Check POM, JAR, and all attached artifacts |
| POM rejected despite complete checksums | Missing name, description, URL, license, developer, SCM, or wrong GAV | Open POM in bundle and cross-check Sonatype requirements |
| Unauthorized during upload | Wrong token, mismatched server ID, or expired token | Check settings.xml, publishingServerId, and CI secrets |
| Namespace not permitted | Namespace unverified or publisher not granted access | Check Central Portal account/organization |
| mvn deploy green yet artifact not visible | Deployment only reached validated and was not published | Check autoPublish, waitUntil, and Deployments page |
| Publish fails because version already exists | Release versions on Central are immutable | Create a new version and rebuild |
| CI signs yet Portal rejects signature | Missing signature, wrong file, or key fails verification rules | Verify each .asc and check public key/fingerprint |
| Bundle contains extra files | Module/plugin attached unintended artifacts | Check staging, excludeArtifacts, and module config |
| Maven 4.x cannot publish | Plugin docs currently note Maven 4.x compatibility issues | Use a supported Maven version and check latest release notes |

## 13. Checklist Before Running mvn deploy

### What the Project Must Prepare

- [ ] GAV is exact; version is a release and does not end with -SNAPSHOT.
- [ ] Namespace is verified and account has publishing rights.
- [ ] POM has name, description, URL, licenses, developers, and SCM.
- [ ] Dependencies and scopes are declared accurately for consumers.
- [ ] Main JAR is built from a tested commit/tag.
- [ ] Sources JAR and Javadoc JAR are built and attached.
- [ ] GPG plugin signs the POM, JAR, and all attached artifacts.
- [ ] User token is stored in Maven settings.xml or CI secret store.
- [ ] Release pipeline never exposes tokens, passphrases, or private keys.

### What Central Publishing Plugin Automates

- [ ] Stages selected Maven artifacts for publishing.
- [ ] Generates checksums per configuration (all by default).
- [ ] Packages the bundle ZIP.
- [ ] Uploads the bundle using the user token from server ID.
- [ ] Waits for validated or published status per configuration.

### What Must Be Checked After Deploy

- [ ] Bundle lacks no POM/JAR/sources/Javadoc/signature.
- [ ] Required checksums are present and match contents.
- [ ] Portal validation succeeded.
- [ ] Deployment is published, not merely uploaded/validated.
- [ ] POM/JAR can be downloaded from Maven Central and consumer test resolves cleanly.

## 14. Practice Exercises

1. Configure Central Publishing Maven Plugin with checksums=all. Run mvn deploy on a test project and identify which checksum files the plugin generates.
2. Change checksums to required. Compare the bundle and explain why only MD5/SHA-1 remain.
3. Temporarily set checksums=none in a test environment. Observe validation and explain why this mode should not be used without an alternative checksum tool.
4. Remove Maven Source Plugin or Javadoc Plugin config in a test project. Inspect what remains in the bundle and why the checksum plugin cannot create sources/Javadoc on its own.
5. Temporarily omit GPG plugin in a release candidate. Identify which .asc files are missing and distinguish that error from having complete checksums.
6. Create a POM missing a mandatory metadata field, then compare the POM inside the bundle against Sonatype's requirements list. Explain why the plugin can still compute checksums yet Portal validation rejects it.
7. Configure autoPublish=false and observe post-deploy status; then describe how to complete manual publishing. Explain the difference when using autoPublish=true and waitUntil=published.

## 15. Self-Assessment Questions

1. Which checksum algorithms does central-publishing-maven-plugin generate by default?
2. What is the difference between checksums=all, required, and none?
3. Why do checksums not replace GPG/PGP signatures?
4. Does the plugin automatically create Sources JAR and Javadoc JAR? Which Maven plugins must be configured?
5. Which POM fields does Sonatype require that Central Publishing Plugin does not add automatically?
6. Why must GAV/namespace and Portal user token be checked before running deploy?
7. When mvn deploy ends with BUILD SUCCESS, how do you know whether the artifact is public or only validated?
8. If checksums exist yet .asc signatures are missing, does the bundle meet publishing requirements?

## References

- Sonatype — [Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): plugin configuration, bundle upload, checksums, autoPublish, waitUntil.
- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): Javadoc/sources, checksums, GPG signatures, and mandatory POM metadata.
- Sonatype — [Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/): generating keys and signing artifacts.
- Sonatype — [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): creating user tokens for Maven/CI.
- Sonatype — [Register a Namespace](https://central.sonatype.org/register/namespace/): verifying publishing rights for a groupId.
- Apache Maven — [Maven Source Plugin](https://maven.apache.org/plugins/maven-source-plugin/): building and attaching sources JARs.
- Apache Maven — [Maven Javadoc Plugin](https://maven.apache.org/plugins/maven-javadoc-plugin/): building and attaching Javadoc JARs.
- Apache Maven — [Maven GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/): signing POMs and attached artifacts.
- Apache Maven — [POM Reference](https://maven.apache.org/pom.html): POM metadata and dependency structure.
