# Combining Source Generation, Javadoc Generation, and Signing With Publishing

## 1. The Artifact Set of a Maven Release

When publishing a JVM library to Maven Central, consumers typically need more than the JAR containing bytecode. They need source code for reading and debugging, Javadoc to understand the API, a POM for coordinates and dependencies, and signatures to verify integrity and signing origin of the published files.

For a hypothetical artifact com.example:report-core:1.4.0, a release file set typically looks like:

```text
report-core-1.4.0.pom
report-core-1.4.0.pom.asc
report-core-1.4.0.jar
report-core-1.4.0.jar.asc
report-core-1.4.0-sources.jar
report-core-1.4.0-sources.jar.asc
report-core-1.4.0-javadoc.jar
report-core-1.4.0-javadoc.jar.asc
```

For a typical Java library, the publisher must prepare the main JAR, POM, Sources JAR, Javadoc JAR, and corresponding signatures. Maven Central may reject the bundle if any required component or signature is missing.

This lesson combines four plugin groups:

- Maven Source Plugin packages source code and attaches the Sources JAR to the publication.
- Maven Javadoc Plugin generates API documentation and attaches the Javadoc JAR.
- Maven GPG Plugin signs generated files, typically in the verify phase.
- Central Publishing Maven Plugin packages and submits the release to Central Publisher Portal during the deploy phase, then performs validation and publishing per configuration.

Lifecycle order matters greatly: **produce all artifacts first, sign after contents are finalized, and only then upload**. If any file is modified after signing, the old signature no longer matches the new content.

## 2. The Maven Lifecycle Determines Execution Order

| Phase | Related task |
| --- | --- |
| validate | Validate project configuration and input metadata |
| compile | Compile main source code |
| test | Run unit tests |
| package | Produce main JAR, Sources JAR, and Javadoc JAR |
| verify | Run final checks and sign artifacts |
| install | Install artifacts into the local Maven repository |
| deploy | Send artifacts to the remote publication endpoint or Central Publisher Portal via the configured plugin |

A single mvn clean deploy command executes phases sequentially from the start of the lifecycle through deploy. When executions are bound to the right phases, Maven can automatically:

1. Compile and test sources.
2. Produce the main JAR.
3. Produce and attach the Sources JAR.
4. Generate Javadoc and attach the Javadoc JAR.
5. Sign the POM and attached artifacts.
6. Submit the signed bundle to Central Publisher Portal.

```mermaid
flowchart LR
    A["compile / test"] --> B["package"]
    B --> C["Main JAR"]
    B --> D["Sources JAR"]
    B --> E["Javadoc JAR"]
    C --> F["verify: GPG signs files"]
    D --> F
    E --> F
    F --> G["deploy: Central Publishing Plugin"]
    G --> H["Portal validation"]
    H --> I["Publish"]
```

The diagram illustrates the conceptual flow. Specific plugins and executions may add other steps; inspect the effective POM and lifecycle logs of the actual project.

During preparation, run mvn clean verify to build, produce attached JARs, and sign without invoking the deploy phase yet. Only once results are satisfactory and ready for release does the pipeline run mvn clean deploy.

## 3. Declaring Project Metadata

The published POM is the metadata contract read by Maven consumers. Before configuring plugins, the project needs accurate GAV and project details:

```xml
<groupId>com.example</groupId>
<artifactId>report-core</artifactId>
<version>1.4.0</version>
<packaging>jar</packaging>
<name>Report Core</name>
<description>JVM library for generating reports</description>
<url>https://example.com/report-core</url>
<licenses>
  <license>
    <name>Apache License, Version 2.0</name>
    <url>https://www.apache.org/licenses/LICENSE-2.0</url>
  </license>
</licenses>
<developers>
  <developer>
    <id>example-team</id>
    <name>Example Team</name>
  </developer>
</developers>
<scm>
  <url>https://example.com/report-core/source</url>
  <connection>scm:git:https://example.com/report-core.git</connection>
</scm>
```

The values com.example and example.com are hypothetical data. In a real release, groupId must belong to a verified publisher namespace; URL, license, developers, and SCM must reflect the real project. Never copy example metadata into a release without replacing it.

Besides the metadata above, the POM declares dependencies and build configuration. Verify dependency scopes accurately describe consumers' compile/runtime needs.

## 4. Generating the Sources JAR With Maven Source Plugin

The Sources JAR lets consumers inspect source code matching the exact binary version. It is useful for IDE debugging, reading implementations, and verifying library behavior.

Maven Source Plugin provides the jar-no-fork goal to create the source JAR without re-running a separate build lifecycle. Configuration is typically placed in build/plugins:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-source-plugin</artifactId>
  <version>3.3.1</version>
  <executions>
    <execution>
      <id>attach-sources</id>
      <phase>package</phase>
      <goals>
        <goal>jar-no-fork</goal>
      </goals>
    </execution>
  </executions>
</plugin>
```

When the lifecycle reaches package, the plugin produces a file like:

```text
target/report-core-1.4.0-sources.jar
```

The file is attached to the Maven project as an artifact with classifier sources, so deploy and signing steps process it alongside the publication.

Verify that the Sources JAR contains the exact source of the release version, including the source sets the project intends to publish. Never put test sources, files containing secrets, personal machine config files, or code unauthorized for distribution into the archive.

The plugin version in the example is an illustrative pinned version. When implementing, verify the Maven Source Plugin version supported by your project and update in a controlled manner.

## 5. Generating the Javadoc JAR With Maven Javadoc Plugin

The Javadoc JAR provides API documentation generated from source and Javadoc comments. Consumers can open documentation in an IDE or browser without checking out the source repository.

A common configuration:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-javadoc-plugin</artifactId>
  <version>3.11.2</version>
  <executions>
    <execution>
      <id>attach-javadocs</id>
      <phase>package</phase>
      <goals>
        <goal>jar</goal>
      </goals>
    </execution>
  </executions>
</plugin>
```

The plugin generates Javadoc and attaches an archive with classifier javadoc, typically:

```text
target/report-core-1.4.0-javadoc.jar
```

Javadoc must reflect the public API supported by the publisher. Before releasing, verify:

- Key public classes, constructors, and methods clearly describe their purpose.
- Parameters, return values, exceptions, and usage preconditions are explained.
- Links to external types resolve during documentation generation.
- No internal details, developer machine paths, or sensitive information appear in comments.
- Javadoc builds have no errors or suppressed serious warnings.

If Javadoc fails due to source/doc comment errors, fix the root cause. Do not broadly disable documentation checks merely to produce an archive. Some projects require configuring doclint or matching JDK/toolchains; configurations must align with the Java level supported by the library.

## 6. Signing Files With Maven GPG Plugin

### 6.1. Signing After Artifacts Are Produced

Maven GPG Plugin uses GnuPG to generate detached .asc signatures. The sign goal is typically bound to the verify phase:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-gpg-plugin</artifactId>
  <version>3.2.7</version>
  <executions>
    <execution>
      <id>sign-artifacts</id>
      <phase>verify</phase>
      <goals>
        <goal>sign</goal>
      </goals>
    </execution>
  </executions>
</plugin>
```

When Maven reaches verify, artifacts built in package are ready to be signed. The GPG Plugin signs project artifacts and generates corresponding signatures; compare the exact set of files against Central requirements and build outputs.

An expected output set may include:

```text
target/report-core-1.4.0.jar
target/report-core-1.4.0.jar.asc
target/report-core-1.4.0.pom
target/report-core-1.4.0.pom.asc
target/report-core-1.4.0-sources.jar
target/report-core-1.4.0-sources.jar.asc
target/report-core-1.4.0-javadoc.jar
target/report-core-1.4.0-javadoc.jar.asc
```

This illustrates the main release files. Inspect auxiliary artifacts, checksums, and actual signatures produced by the plugin/version in use.

### 6.2. Supplying Keys to GPG in CI

GPG needs access to the private signing key and an appropriate unlocking mechanism. In CI:

1. Store the private key and passphrase in a secret manager.
2. Only protected release jobs receive these secrets.
3. Import the private key into a temporary GPG home or use an organization-approved signing service.
4. Configure GPG agent/pinentry or a passphrase mechanism supported by the plugin.
5. Verify the selected key fingerprint before signing.
6. Delete keyrings and temporary files during cleanup even when the job fails.

Never write private keys, passphrases, or tokens into POMs, committed settings.xml, logs, or CI artifacts. The exact passphrase mechanism depends on Maven GPG Plugin, GnuPG, and the runner; use a secret injection mechanism verified in your organization's environment.

### 6.3. Verifying Signatures Before Uploading

After signing, verify signatures on the actual files:

```bash
gpg --verify target/report-core-1.4.0.jar.asc target/report-core-1.4.0.jar
gpg --verify target/report-core-1.4.0.pom.asc target/report-core-1.4.0.pom
gpg --verify target/report-core-1.4.0-sources.jar.asc target/report-core-1.4.0-sources.jar
gpg --verify target/report-core-1.4.0-javadoc.jar.asc target/report-core-1.4.0-javadoc.jar
```

Signatures must match the exact files and content must remain unchanged after signing. Beyond checking for a valid signature message, publishers must verify the key fingerprint against the officially published fingerprint. A Good signature message does not prove identity on its own unless the public key was authenticated through a trusted channel.

## 7. Combining With Central Publishing Maven Plugin

### 7.1. Role of the Publishing Plugin

Central Publishing Maven Plugin integrates with the Maven lifecycle to build the bundle and submit it to Central Publisher Portal. This plugin handles the publishing step; it does not replace Source Plugin, Javadoc Plugin, or GPG Plugin.

Example configuration:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <version>0.9.0</version>
  <extensions>true</extensions>
  <configuration>
    <publishingServerId>central</publishingServerId>
    <autoPublish>false</autoPublish>
  </configuration>
</plugin>
```

publishingServerId links to the server id in Maven settings.xml. autoPublish is set to false in this example to hold the deployment for review after validation; teams can choose automatic publishing if release workflows and approvals permit.

The plugin version in the example is an illustrative value. Before using it, verify the Sonatype-supported version and current configuration parameters.

### 7.2. Configuring the Token in settings.xml

Create settings.xml outside the source repository, with a server id matching publishingServerId:

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>PORTAL_TOKEN_USERNAME</username>
      <password>PORTAL_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
```

The strings PORTAL_TOKEN_USERNAME and PORTAL_TOKEN_PASSWORD are placeholders. Replace them with the issued Central Portal user token stored in CI's secret manager. Never use the Central Portal login password or legacy OSSRH tokens in place of a Central Publisher Portal user token.

The token authenticates upload requests; the GPG private key signs files. Server credentials and signing keys must be issued, stored, and rotated independently.

### 7.3. Combined Build POM

Place the plugins in the same build/plugins section of the project POM. The snippet below illustrates combining executions:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-source-plugin</artifactId>
      <version>3.3.1</version>
      <executions>
        <execution>
          <id>attach-sources</id>
          <phase>package</phase>
          <goals><goal>jar-no-fork</goal></goals>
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
          <phase>package</phase>
          <goals><goal>jar</goal></goals>
        </execution>
      </executions>
    </plugin>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-gpg-plugin</artifactId>
      <version>3.2.7</version>
      <executions>
        <execution>
          <id>sign-artifacts</id>
          <phase>verify</phase>
          <goals><goal>sign</goal></goals>
        </execution>
      </executions>
    </plugin>
    <plugin>
      <groupId>org.sonatype.central</groupId>
      <artifactId>central-publishing-maven-plugin</artifactId>
      <version>0.9.0</version>
      <extensions>true</extensions>
      <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>false</autoPublish>
      </configuration>
    </plugin>
  </plugins>
</build>
```

This is an integration example for learning order, not a complete ready-to-publish POM. Replace project GAV/metadata, verify the namespace, choose compatible plugin versions, configure tokens and GPG keys in a secure environment, and satisfy all current Central requirements.

## 8. Running and Verifying Releases Stage by Stage

### 8.1. Build and Sign Without Uploading

Run:

```bash
mvn clean verify
```

After this command, verify:

- The main JAR in target has the expected contents.
- Sources JAR and Javadoc JAR were built and attached.
- The generated POM has exact GAV, metadata, and dependencies.
- Corresponding .asc signatures are present.
- GPG verify succeeds with the right fingerprint.
- No test or Javadoc failures were bypassed.

If verify fails, fix the root cause and rebuild. Never upload a bundle missing artifacts or signatures.

### 8.2. Uploading via Central Publisher Portal

Once the release candidate is approved, run:

```bash
mvn clean deploy
```

With Central Publishing Maven Plugin configured, the deploy phase builds the bundle and submits the deployment to Portal. Afterward:

1. Open Central Publisher Portal and locate the corresponding deployment.
2. Read the validation result; fix any POM, artifact, signature, or metadata errors.
3. If autoPublish is false, review the deployment and trigger publish through Portal when ready.
4. If autoPublish is true, the plugin/Portal may auto-publish after validation per configuration; the pipeline must wait and record the final state.
5. After publishing, confirm artifacts are reachable on Maven Central and consumers can resolve the exact GAV.

mvn deploy succeeding on the Maven side only indicates the deployment submission step ran successfully per the plugin's result. Check Portal status to know whether the deployment is pending, published, or failed.

### 8.3. Verifying From the Consumer Side

Create an independent consumer project declaring only the dependency:

```xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>report-core</artifactId>
  <version>1.4.0</version>
</dependency>
```

Attempt resolution:

```bash
mvn dependency:get -Dartifact=com.example:report-core:1.4.0
mvn dependency:tree
```

The coordinates above are hypothetical examples; replace them with the real GAV after release. Check the POM, JAR, Sources JAR, and Javadoc JAR in the repository, then verify signatures using the publisher's announced public key.

## 9. Common Errors

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Sources JAR missing | Source Plugin not bound to the right phase or source sets misconfigured | Check jar-no-fork execution, package phase, and target output |
| Javadoc JAR not created | Javadoc errors, incompatible JDK, or plugin did not run | Read Javadoc logs, fix source/doc comments, and verify toolchain |
| JAR built yet .asc missing | GPG Plugin did not run, key unavailable, or signing errored | Check verify phase execution, GPG home, key ID, and passphrase |
| Invalid signature after upload | Artifact modified after signing or wrong files paired in bundle | Rebuild, sign last, and verify each signature/file pair |
| Portal returns 401 | Wrong/expired token or mismatched server id | Generate/check Central Portal user token and publishingServerId/settings.xml |
| Portal validation rejects bundle | Missing POM metadata, artifacts, or signatures | Read validation results and fix root cause before resubmitting |
| mvn deploy succeeds yet artifact is not public | Deployment awaiting publish or manual publish pending | Check deployment status and trigger publish in Portal if needed |
| Consumers cannot download newly released GAV | Publish incomplete, wrong coordinates, or repository/cache not updated yet | Check Portal status, GAV URL, and retry resolution after confirming publish |

## 10. Pre-Publish Checklist

- [ ] GAV belongs to a verified namespace and version is the intended release.
- [ ] POM has accurate project metadata, licenses, developers, SCM, and dependencies.
- [ ] Main JAR is built from reviewed source with passing tests.
- [ ] Sources JAR is generated and contains source for the exact version.
- [ ] Javadoc JAR is generated and API documentation is usable.
- [ ] GPG signs the POM and required artifacts after content is finalized.
- [ ] .asc signatures are verified with a verified public key/fingerprint.
- [ ] Publishing token is injected from a secret manager and server id matches plugin config.
- [ ] No private keys, passphrases, or tokens appear in POM, Git, logs, or build artifacts.
- [ ] mvn clean verify completes before uploading.
- [ ] Central Publisher Portal validation passes requirements.
- [ ] Final published status is confirmed.
- [ ] An independent consumer resolves the GAV and verifies signatures.

## 11. Practice Exercises and Self-Assessment Questions

### Exercise 1 — Binding Plugins to the Right Phases

For a Maven library project, configure Source Plugin to produce the Sources JAR at package, Javadoc Plugin to produce the Javadoc JAR at package, GPG Plugin to sign at verify, and Central Publishing Maven Plugin to handle deploy. Draw the execution order and explain why signing must happen after attached artifacts are created.

### Exercise 2 — Inspecting the Bundle Before Uploading

Run mvn clean verify in a test project. List JAR, POM, and ASC files in target. Use GPG verify to check each pair; record the fingerprint and explain why modifying the POM after signing invalidates the signature.

### Exercise 3 — Handling an Unpublished Deployment

A pipeline reports mvn deploy succeeded yet consumers cannot resolve the GAV. Determine which state the deployment is in within Central Publisher Portal, check validation and autoPublish, and describe the steps needed to complete public distribution.

### Self-Assessment Questions

1. Which two artifacts do Source Plugin and Javadoc Plugin produce?
2. Why must Sources JAR and Javadoc JAR be generated before the GPG signing step?
3. Which lifecycle phase is GPG Plugin typically bound to?
4. What tasks does Central Publishing Maven Plugin handle in the deploy phase?
5. How does a publishing token differ from a private signing key?
6. Why is mvn clean verify useful before running mvn clean deploy?
7. What must be checked if a deployment was uploaded yet is not public?
8. How do consumers verify a publisher's signature and fingerprint?

Properly combining Sources JAR, Javadoc JAR, signatures, and Central Publishing Plugin provides releases with full usage content, lookup documentation, and cryptographic evidence for verification. This is an essential step in distributing JVM libraries via Maven Central.
