# Checking Signatures, Metadata, and Accompanying Bundles for Each Publication Type

## 1. Why must we check by each publication type?

A multi-module Maven project can publish multiple types of components: JAR libraries, BOMs, parent POMs, or a POM used solely to aggregate modules in the reactor. These types do not produce the same set of files. If a single checklist is applied to all modules, teams easily miss signatures for POM-only publications or try to generate sources/Javadoc for modules without source code.

**Each module has its own GAV and POM.** When a module is published, Central evaluates the deployed files of that module. Therefore, you must list publications by each GAV, determine the packaging type, and then check the corresponding metadata, primary artifact, attached artifacts, checksums, and signatures.

This lesson uses an example of a library consisting of multiple modules:

~~~text
platform-build/                 # Aggregator POM to run the reactor
platform-parent/                 # Shared Parent POM
platform-bom/                    # BOM for consumers
platform-core/                   # JAR library
platform-json/                   # JAR module depending on platform-core
~~~

Example coordinates:

| Module | GAV | Packaging | Role |
| --- | --- | --- | --- |
| platform-build | com.acme.platform:platform-build:4.2.0 | pom | Aggregates modules to build |
| platform-parent | com.acme.platform:platform-parent:4.2.0 | pom | Provides shared configuration and metadata |
| platform-bom | com.acme.platform:platform-bom:4.2.0 | pom | Manages dependency versions for consumers |
| platform-core | com.acme.platform:platform-core:4.2.0 | jar | Core library |
| platform-json | com.acme.platform:platform-json:4.2.0 | jar | JSON adapter |

This is an illustrative model. In a real project, publish only the coordinates consumers need to use or reference. An internal aggregator POM may not need to be released; a parent POM and BOM usually need to be released if consumer POMs reference them.

~~~mermaid
flowchart TD
    A["platform-build<br/>Aggregator POM"] --> B["Maven Reactor"]
    B --> P["platform-parent<br/>Parent POM"]
    B --> C["platform-core<br/>JAR"]
    B --> D["platform-json<br/>JAR"]
    B --> E["platform-bom<br/>BOM POM"]
    P -. "inherits configuration" .-> C
    P -. "inherits configuration" .-> D
    E -. "manages version" .-> C
    E -. "manages version" .-> D
    C --> F["Consumer project"]
    D --> F
    E --> F
~~~

## 2. Distinguish aggregator, parent POM, and BOM

These three roles often appear together in a repository, yet they address different needs.

| Role | How linked | Effect on consumers | Needs to be published? |
| --- | --- | --- | --- |
| Aggregator POM | Declares modules element | On its own, does not cause consumers to inherit configuration or add dependencies | Only if consumers need to reference that POM itself; if used only internally to build, it may not be published |
| Parent POM | Child declares parent pointing to parent's GAV | Provides inherited configuration, properties, dependencyManagement, pluginManagement, and metadata | Needs to be published if published module POMs rely on that parent |
| BOM POM | Consumer imports in dependencyManagement using type=pom and scope=import | Manages versions and some dependency attributes; does not automatically add libraries to classpath | Needs to be published if consumers need to import the BOM |

### 2.1. Aggregator POM

An aggregator is a POM with packaging=pom and a modules list:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.platform</groupId>
  <artifactId>platform-build</artifactId>
  <version>4.2.0</version>
  <packaging>pom</packaging>

  <modules>
    <module>../platform-parent</module>
    <module>../platform-core</module>
    <module>../platform-json</module>
    <module>../platform-bom</module>
  </modules>
</project>
~~~

An aggregator allows running Maven across multiple projects as a single reactor. Merely declaring modules does not cause children to automatically inherit all configuration from the aggregator. Inheritance occurs only when the child POM declares the corresponding parent element.

If platform-build is only an entry point for CI to run builds, and no consumer POM uses it as a parent or imports it as a BOM, it can stay in the internal repository. Do not include it in the deployment bundle simply because it sits in the root directory.

If you decide to publish the aggregator, it becomes a normal POM publication: it needs a valid POM, checksums, and a signature for the POM; no sources/Javadoc JARs are needed because packaging is pom.

### 2.2. Parent POM

A parent POM is referenced by children using coordinates:

~~~xml
<parent>
  <groupId>com.acme.platform</groupId>
  <artifactId>platform-parent</artifactId>
  <version>4.2.0</version>
</parent>
~~~

The parent can contain:

- Shared properties, such as Java release or plugin versions.
- dependencyManagement to align dependency versions.
- pluginManagement and shared build configuration.
- Inherited license, developer, SCM, and URL information.

If a published child POM depends on a parent POM, consumers need to resolve the parent by GAV. Therefore, the parent must be published to a repository or available in a repository configured for consumers. Keeping the parent only in the source repository is not enough for external consumers.

### 2.3. BOM POM

A BOM is a POM centralizing a list of version-managed dependencies. Example:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.platform</groupId>
  <artifactId>platform-bom</artifactId>
  <version>4.2.0</version>
  <packaging>pom</packaging>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>platform-core</artifactId>
        <version>4.2.0</version>
      </dependency>
      <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>platform-json</artifactId>
        <version>4.2.0</version>
      </dependency>
    </dependencies>
  </dependencyManagement>
</project>
~~~

Consumer importing the BOM:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>platform-bom</artifactId>
      <version>4.2.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>platform-core</artifactId>
  </dependency>
  <dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>platform-json</artifactId>
  </dependency>
</dependencies>
~~~

dependencyManagement does not automatically add platform-core or platform-json to the classpath. Consumers must still declare needed dependencies in dependencies. The BOM only supplies managed versions for those dependencies.

A BOM and a parent POM can both contain dependencyManagement, yet how consumers use them differs: a parent is inherited via parent, whereas a BOM is imported in dependencyManagement. A BOM does not automatically replace a parent POM and does not provide complete build configuration like a parent.

## 3. Matrix of required files by publication type

Sonatype requires every deployed content file to have valid checksums and its own GPG/PGP signature. For projects with packaging other than pom, Central requirements also include corresponding sources and Javadoc JARs. Thus, the file matrix varies by packaging.

| Publication type | Primary content files | Sources/Javadoc | Checksums | Signatures |
| --- | --- | --- | --- | --- |
| Library jar | POM + primary JAR | Both sources JAR and Javadoc JAR | Each content file has .md5, .sha1; optionally .sha256, .sha512 | Each content file has .asc |
| BOM pom | BOM POM | No sources/Javadoc JARs required | POM has .md5, .sha1; optionally SHA-256/SHA-512 | POM has .asc |
| Parent POM pom | Parent POM | No sources/Javadoc JARs required | POM has .md5, .sha1; optionally SHA-256/SHA-512 | POM has .asc |
| Published aggregator POM pom | Aggregator POM | No sources/Javadoc JARs required | POM has .md5, .sha1; optionally SHA-256/SHA-512 | POM has .asc |
| Additional classifier artifact | Each deployed classifier file | Per component type and Central requirements | Each file has checksums | Each file has .asc |

### 3.1. JAR library

For platform-core:4.2.0, the basic file set:

~~~text
platform-core-4.2.0.pom
platform-core-4.2.0.pom.asc
platform-core-4.2.0.pom.md5
platform-core-4.2.0.pom.sha1

platform-core-4.2.0.jar
platform-core-4.2.0.jar.asc
platform-core-4.2.0.jar.md5
platform-core-4.2.0.jar.sha1

platform-core-4.2.0-sources.jar
platform-core-4.2.0-sources.jar.asc
platform-core-4.2.0-sources.jar.md5
platform-core-4.2.0-sources.jar.sha1

platform-core-4.2.0-javadoc.jar
platform-core-4.2.0-javadoc.jar.asc
platform-core-4.2.0-javadoc.jar.md5
platform-core-4.2.0-javadoc.jar.sha1
~~~

Each primary JAR needs a sources/Javadoc pair with the exact artifactId and version. Do not use sources from one module to satisfy the requirement for another module. Inspect archive contents to ensure sources match the exact bytecode and API of that release.

### 3.2. BOM, parent, and aggregator POM

For platform-bom:4.2.0, the POM is the published artifact:

~~~text
platform-bom-4.2.0.pom
platform-bom-4.2.0.pom.asc
platform-bom-4.2.0.pom.md5
platform-bom-4.2.0.pom.sha1
~~~

Do not create a dummy platform-bom-4.2.0.jar or sources/Javadoc JARs just to make the file set look like a regular library. Pom packaging has no primary JAR.

The same rule applies to a parent POM and an aggregator POM if they are published. Even if there is only a POM file, that file still needs checksums and a signature.

### 3.3. Classifiers and supplementary metadata

A module may deploy additional files such as:

~~~text
platform-core-4.2.0-tests.jar
platform-core-4.2.0-all.jar
platform-core-4.2.0-linux-x86_64.jar
platform-core-4.2.0.module
~~~

Only publish extra files when consumers genuinely need them or the distribution process intends it. If a classifier or Gradle Module Metadata is included in the deployment, it is a separate content file and must have corresponding checksums and a signature.

Do not apply nested signing rules to sidecar files:

- Content files .jar, .pom, .module, or classifiers: require checksums and .asc.
- Signature file .asc: does not need checksums and does not need another .asc signature.
- Checksum files .md5, .sha1, .sha256, .sha512: do not need .asc signatures.

## 4. POM metadata must be checked for each module

Each publication needs a POM accurately describing the component. Sonatype requires the following information in the published POM:

| Field | How to verify |
| --- | --- |
| groupId | Belongs to the publisher's verified namespace |
| artifactId | Unique and matches the module name |
| version | Exact release version, not ending in -SNAPSHOT |
| packaging | Declared when other than default jar; BOM/parent/aggregator use pom |
| name | Clear component name |
| description | Accurately describes module functionality |
| url | Project page or related documentation |
| licenses | Actual license used for distribution |
| developers | Developer person/organization information |
| scm | Connection, developerConnection, and URL of source control |

Do not inspect only the root POM in the aggregator directory. Inspect the effective POM and actual packaged POM of every published module. If a module inherits metadata from a parent, ensure the parent POM is published and consumers can resolve it; do not assume an aggregator's modules relationship equals POM inheritance. Do not assume all validators handle inherited metadata identically: compare the POM in the bundle against Central requirements and read validation results; if needed, explicitly declare required metadata in the module POM.

### 4.1. BOM metadata

In addition to common required fields, a BOM must have its dependencyManagement entries carefully inspected:

- Each managed dependency has the right groupId, artifactId, type, classifier if needed, and version.
- Versions/properties have resolved to the expected release values in the actual published POM.
- Modules belonging to the same release have versions matching the versions managed by the BOM.
- Test dependencies or internal dependencies not permitted for public release are not placed in the BOM.
- Other BOM imports are declared with type=pom and scope=import.
- Managed dependencies are not confused with dependencies actually added to the classpath.

If importing multiple BOMs containing the same dependency, ordering and precedence rules may make the managed version differ from expectations. Use the consumer's effective POM and dependency tree to confirm the final version.

### 4.2. Parent POM metadata

A parent POM needs a stable GAV because every child references it by coordinates. Check:

- Coordinates in each child's parent section match the published parent.
- The parent contains properties, dependency management, and plugin management with the right versions.
- URL, license, developer, and SCM reflect the real project.
- No release child depends on a -SNAPSHOT parent.
- The parent POM in the repository can be downloaded independently by consumers.

If parent and aggregator are two separate POMs, do not put the aggregator's GAV in place of the parent in child POMs.

### 4.3. JAR module metadata

Each JAR module needs its own metadata. Sharing the same inherited license or SCM from a parent does not merge the modules' coordinates into one. Inspect the effective POM and actual POM in the bundle for each module, especially:

- GAV and packaging.
- Dependencies and scopes.
- Optional/exclusions.
- Sources/Javadoc classifiers.
- Parent coordinates.
- Module-specific description and URL if different from parent.

The published POM is the data Maven consumers use to resolve transitive dependencies. If metadata is wrong, the JAR may download yet consumers still fail to build or run properly.

## 5. Checking multi-module structure and GAV

### 5.1. Each module is a separate publication

A multi-module reactor does not produce a single GAV representing all libraries. Each published module has its own coordinates and its own repository directory.

Example:

~~~text
com/acme/platform/platform-parent/4.2.0/
com/acme/platform/platform-bom/4.2.0/
com/acme/platform/platform-core/4.2.0/
com/acme/platform/platform-json/4.2.0/
~~~

Before building the release, create a manifest:

| Module | GAV | Publish? | Required file types |
| --- | --- | --- | --- |
| platform-build | com.acme.platform:platform-build:4.2.0 | No, if internal aggregator only | Do not include in bundle |
| platform-parent | com.acme.platform:platform-parent:4.2.0 | Yes, because children use it as parent | POM + .asc + checksums |
| platform-bom | com.acme.platform:platform-bom:4.2.0 | Yes, because consumers import the BOM | POM + .asc + checksums |
| platform-core | com.acme.platform:platform-core:4.2.0 | Yes | POM, JAR, sources, Javadoc, and sidecars |
| platform-json | com.acme.platform:platform-json:4.2.0 | Yes | POM, JAR, sources, Javadoc, and sidecars |

The manifest is the baseline for reconciling against the deployment bundle. Do not infer the publication list merely from directories containing pom.xml.

### 5.2. Reactor build order is not dependency release order

The Maven Reactor collects modules and sorts them by project dependency, plugin dependency, parent, and module declaration order when no other rule applies. However, entries in dependencyManagement and pluginManagement do not automatically create relationships for the reactor to order builds.

That means a BOM can manage the version of platform-core without forcing the BOM to be built after platform-core. If you need to guarantee that components in a release match, use a version manifest and bundle checks instead of relying on module ordering in the POM.

Run the reactor from the aggregator directory:

~~~bash
mvn --batch-mode --no-transfer-progress clean verify
~~~

Inspect module ordering and results in the Reactor Summary. If testing only one module and internal dependencies that must be built alongside it:

~~~bash
mvn --batch-mode --no-transfer-progress \
  --projects :platform-json \
  --also-make \
  clean verify
~~~

When releasing the entire library suite, run the release pipeline from the aggregator after checking all modules in the manifest.

## 6. Signing and generating checksums for each publication

### 6.1. Signing principles

Central requires every deployed content file to have its own GPG/PGP .asc signature. This rule applies to:

- Each JAR module's POM.
- The primary JAR.
- Sources JAR and Javadoc JAR.
- The BOM's POM.
- Parent/aggregator POM if published.
- Classifiers and separate metadata files if deployed.

Do not sign only the primary JAR and treat the whole module as signed. Cross-check each content file in the manifest against a signature file with the same name plus .asc.

### 6.2. Maven GPG Plugin configuration example

You can configure the Maven GPG Plugin in the parent build so published modules share a single signing policy. Example:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-gpg-plugin</artifactId>
  <version>3.2.8</version>
  <executions>
    <execution>
      <id>sign-release-artifacts</id>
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

Place the plugin in build/plugins of the parent if you want executions inherited; if placed only in pluginManagement, the configuration is managed without triggering the goal automatically. Inspect the effective POM of each module to confirm the signing execution is genuinely applied.

Each module has its own lifecycle and artifacts. After verify, inspect each module's target directory to see the POM/artifacts along with .asc files. For modules with pom packaging, the target is the POM signature; do not expect a non-existent JAR.

The private key and passphrase must be supplied via GPG agent or the CI secret store. Do not put secrets into POMs, source control, or logs.

### 6.3. Verifying signatures

Once the right public key is in the keyring, verify each file pair:

~~~bash
gpg --verify platform-core-4.2.0.pom.asc platform-core-4.2.0.pom
gpg --verify platform-core-4.2.0.jar.asc platform-core-4.2.0.jar
gpg --verify platform-core-4.2.0-sources.jar.asc platform-core-4.2.0-sources.jar
gpg --verify platform-core-4.2.0-javadoc.jar.asc platform-core-4.2.0-javadoc.jar

gpg --verify platform-bom-4.2.0.pom.asc platform-bom-4.2.0.pom
gpg --verify platform-parent-4.2.0.pom.asc platform-parent-4.2.0.pom
~~~

Cross-check the public key fingerprint over a trusted channel. A Good signature message confirms the signature matches the public key used to verify; it does not on its own prove that key belongs to the publisher consumers expect.

### 6.4. Checksums

Sonatype requires .md5 and .sha1 for every deployed content file; .sha256 and .sha512 are supported but not mandatory. Central Publishing Maven Plugin generates checksums for files in the bundle according to configuration; the default is all.

Checksums must reflect the exact final bytes. If an artifact, POM, or classifier changes after signing, you must re-sign the changed file and regenerate checksums before sealing the bundle. Do not generate checksums for .asc and do not sign checksum files.

## 7. Checking accompanying packages for each module

### 7.1. Checking JAR, sources, and Javadoc

For each module with jar packaging, confirm:

- Primary JAR exists and contains the expected classes/resources.
- Sources JAR contains sources for the right module and version.
- Javadoc JAR contains appropriate API documentation.
- Classifiers are named properly without mixing up modules.
- Sidecars .asc, .md5, .sha1 exist for each content file.

In each JAR module, you can configure Maven Source Plugin and Maven Javadoc Plugin to attach the two corresponding archives. For example, plugins to place in the JAR module's build (or a profile applied only to JAR modules), not enabled unconditionally for BOM/parent POMs:

~~~xml
<plugins>
  <plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-source-plugin</artifactId>
    <version>3.4.0</version>
    <executions>
      <execution>
        <id>attach-sources</id>
        <goals><goal>jar-no-fork</goal></goals>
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
        <goals><goal>jar</goal></goals>
      </execution>
    </executions>
  </plugin>
</plugins>
~~~

Pin plugin versions tested with the project's JDK/Maven. If placing configuration in a shared parent, ensure POM-only modules do not run executions that generate inappropriate archives.

You can inspect JAR contents:

~~~bash
jar tf platform-core/target/platform-core-4.2.0.jar
jar tf platform-core/target/platform-core-4.2.0-sources.jar
jar tf platform-core/target/platform-core-4.2.0-javadoc.jar
~~~

Repeat for platform-json and other JAR modules. Do not copy files from a previous module's target to mix into a later module's release.

### 7.2. Checking BOM and parent POM

For POM-only publications, inspect the POM contents and sidecars:

~~~text
platform-bom/target/
  platform-bom-4.2.0.pom
  platform-bom-4.2.0.pom.asc

platform-parent/target/
  platform-parent-4.2.0.pom
  platform-parent-4.2.0.pom.asc
~~~

Checksums may be generated by the plugin in the staging bundle. No sources/Javadoc JARs are needed for these POMs. Open the POMs to check GAV, metadata, and parent/import relationships.

### 7.3. Checking auxiliary files and classifiers

If a module produces auxiliary files such as tests.jar, all.jar, or .module, explicitly decide whether to publish them. For files being published:

1. Ensure the file belongs to the right GAV and classifier.
2. Confirm contents match the consumer purpose.
3. Generate .asc and corresponding checksums.
4. Add the file to the manifest.
5. Verify the file appears in the final bundle.

Do not publish temporary build files, debug files, duplicate archives, or undocumented classifiers.

## 8. Checking the final bundle before uploading

A multi-module deployment can contain many GAVs. Create an expected file manifest and compare it against the staged bundle contents.

Abbreviated manifest example:

~~~text
platform-parent: 1 POM
platform-bom: 1 POM
platform-core: POM + JAR + sources + Javadoc
platform-json: POM + JAR + sources + Javadoc
~~~

For each GAV, check:

- POM has complete metadata and accurate coordinates.
- Parent POM referenced by children is present in the release set or already exists in the repository.
- BOM manages the right versions of modules.
- Each JAR module has corresponding sources and Javadoc.
- Each content file has .asc, .md5, .sha1.
- Additional classifiers/metadata are approved and have sidecars.
- No files from other versions or modules outside the manifest are present.

Central Publishing Maven Plugin can automatically generate checksums for files in the bundle, yet it does not generate sources/Javadoc, GPG signatures, or mandatory POM metadata for you. Therefore, do not treat the presence of checksums as proof that a module meets all publishing requirements.

## 9. Testing BOM and parent from an independent consumer

Portal validation does not replace testing how consumers use the POMs. Create a new Maven project in a separate directory outside the library's reactor.

### 9.1. Consumer importing BOM

Declare the BOM as in section 2.3, then declare only needed dependencies without repeating versions. Run:

~~~bash
mvn --batch-mode --no-transfer-progress \
  -Dmaven.repo.local=.m2-bom-consumer \
  clean verify
~~~

Inspect the effective POM:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

Confirm managed versions are the expected versions. Inspect the dependency tree:

~~~bash
mvn dependency:tree
~~~

If the consumer still requires versions for modules, check that the BOM has the right GAV/version, is imported with type=pom and scope=import, and that the dependencies are declared in dependencyManagement.

### 9.2. Consumer inheriting parent

Create a consumer POM declaring the parent with coordinates platform-parent:4.2.0. Run with a clean local repository to confirm Maven can download the parent POM from the repository.

Inspect the effective POM to see that properties, dependencyManagement, and pluginManagement are inherited properly. If the parent only exists in the publisher's workspace, an independent consumer will fail when it cannot find the parent.

### 9.3. Consumer using individual modules

Declare platform-core and platform-json with the published GAVs. Do not run mvn install on the source reactor before the consumer test; do not use systemPath or mavenLocal() to substitute for Central artifacts.

The consumer test should compile, run an API smoke test, and resolve transitive dependencies. This catches wrong POMs, missing classifiers, dependency versions not managed by the BOM, and unreachable parents.

## 10. Common errors in multi-module publications

| Symptom | Cause | Resolution |
| --- | --- | --- |
| JAR module is missing .asc | Only signed the primary artifact or execution was not inherited | Inspect effective POM and sign POM, JAR, sources, Javadoc, classifiers |
| BOM reported missing sources/Javadoc | Confused BOM POM with a JAR library | Confirm packaging is pom; do not create a dummy JAR |
| BOM imports yet dependencies still require versions | BOM lacks dependencies in dependencyManagement or consumer imported incorrectly | Check type=pom, scope=import, GAV, and effective POM |
| Consumer cannot resolve parent | Parent POM unpublished or child references wrong GAV | Publish the right parent and verify parent coordinates |
| Aggregator has no artifact yet Portal still expects files | Aggregator was added to manifest despite not needing publication | Explicitly decide whether the aggregator is a publication |
| Reactor builds in unexpected order | Thought dependencyManagement automatically creates dependency edges | Check actual dependencies, parent relations, and reactor summary |
| BOM manages old version | Property or version in BOM does not match release | Inspect actual published POM and consumer effective POM |
| POM has metadata in parent yet module validation fails | Effective metadata/parent reference was not packaged or resolved as expected | Inspect each module's POM and verify parent is downloadable from repository |
| Sources/Javadoc taken from wrong module | Manually copied files between target directories | Build/attach from the module itself and match classifier/GAV |
| Checksums exist yet signature fails | File modified after signing or wrong file signed | Freeze artifacts, re-sign, and verify with trusted public key |
| Consumer resolves JAR yet fails at runtime | Missing transitive dependency or wrong scope | Inspect POM, dependency:tree, and runtime smoke test |
| Bundle has extra files | Plugin generated unnecessary classifiers/archives | Compare bundle against manifest and remove unintended files |

## 11. Release checklist for multi-module and BOM

### Publication list

- [ ] Have a manifest listing each GAV and packaging.
- [ ] Distinguished aggregator, parent POM, BOM, and library modules.
- [ ] Internal aggregator is not unintentionally included in the bundle.
- [ ] Parent POM needed by consumers is included in the release set or already in the repository.
- [ ] BOM manages the right versions of published modules.

### POM metadata

- [ ] Each module has a POM with accurate GAV and packaging.
- [ ] Includes name, description, URL, license, developers, and SCM.
- [ ] Effective POM has no unresolved version properties remaining.
- [ ] Parent coordinates of each child point to the right release parent.
- [ ] BOM imports/managed dependencies use the right GAV, type, and version.
- [ ] Dependency scopes, optional flags, and exclusions match intent.

### Accompanying bundles

- [ ] Each jar-packaging module has a primary JAR.
- [ ] Each primary JAR has corresponding sources and Javadoc.
- [ ] Pom-packaging BOM/parent/aggregator has only the POM and required sidecars.
- [ ] Classifiers and .module metadata are reviewed separately.
- [ ] No artifacts from other modules/versions are present.

### Checksums and signatures

- [ ] Every deployed content file has .md5 and .sha1.
- [ ] Every deployed content file has a corresponding .asc.
- [ ] .sha256/.sha512 are added if policy requires.
- [ ] Signatures verify successfully with a fingerprint-verified public key.
- [ ] Checksums are generated after file contents are finalized.
- [ ] No checksums are generated for .asc and no signatures for checksum files.

### Consumer verification

- [ ] Independent consumer project successfully imports the BOM.
- [ ] Consumer resolves the parent POM from the repository.
- [ ] Consumer declares module dependencies without repeating BOM-managed versions.
- [ ] API compile/runtime tests pass.
- [ ] Dependency tree matches the published POM and BOM.

## 12. Practice exercises

1. Design a reactor containing one aggregator, one parent POM, one BOM, and two JAR modules. Record the GAV and packaging of each module.
2. Create a file manifest for one JAR module and one BOM. Mark each file requiring checksums and signatures.
3. Remove the .asc file of the sources JAR in a candidate bundle. Identify why the module is still ineligible even though the primary JAR is signed.
4. Change the BOM packaging from pom to jar in a test project. Compare the required publication file set and explain why the publication type changes.
5. Import the BOM in a consumer project and declare two dependencies without versions. Use the effective POM to confirm the managed versions.
6. Try using an unpublished parent POM in an independent consumer project. Observe the parent resolution failure and then publish the parent at the right GAV in a test environment.
7. Create two BOMs managing the same dependency with different versions. Observe the effective POM and explain the import/override order.
8. Add an extra classifier to a JAR module. Update the manifest and check the signature/checksums of that file.
9. Run the Maven reactor and record the build order. Explain why entries in dependencyManagement do not automatically determine reactor order.
10. Write a release audit record including GAV, packaging, POM metadata, artifact list, signature results, checksum results, and consumer tests.

## 13. Self-assessment questions

1. By what relationship does an aggregator POM differ from a parent POM?
2. When does an aggregator POM need to be published to Maven Central?
3. Does a BOM imported via dependencyManagement automatically add dependencies to the classpath?
4. Why does a pom-packaging BOM not need sources/Javadoc JARs yet still needs signatures and checksums?
5. For a JAR module, which files besides the primary JAR must be signed?
6. Why must each module's POM be inspected instead of only inspecting the root POM?
7. If a child POM references an unpublished parent, what problem will external consumers encounter?
8. Why does dependencyManagement not automatically determine the Maven reactor build order?
9. When adding a classifier or Gradle Module Metadata to a publication, which sidecar checks must be added?
10. How do you prove that a BOM and parent POM actually work from a consumer's perspective?

## References

- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): sources/Javadoc, checksums, GPG/PGP signatures, and POM metadata.
- Sonatype — [Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): Central Publishing Maven Plugin, automatic checksums, and prerequisites the project must still prepare.
- Apache Maven — [POM Reference](https://maven.apache.org/pom.html): packaging, inheritance, aggregation, and POM structure.
- Apache Maven — [Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): Maven Reactor, build order, and relationships used to sort modules.
- Apache Maven — [Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependency scopes, dependencyManagement, import scope, and BOM POMs.
- Apache Maven — [Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): distinguishing project inheritance and project aggregation.
- Apache Maven — [Maven GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/): signing POMs and attached artifacts.
