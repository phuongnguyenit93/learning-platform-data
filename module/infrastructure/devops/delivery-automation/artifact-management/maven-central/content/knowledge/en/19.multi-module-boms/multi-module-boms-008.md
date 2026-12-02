# Handling Multi-Module Releases Without Assuming Every Step Always Succeeds Together

A multi-module JVM library typically consists of a parent POM, a BOM, child libraries, and integration or example modules. Modules can be built in the same Maven reactor, yet that does not mean every module finishes, gets packaged, passes validation, and publishes at the same time.

For example, telemetry-core builds successfully while telemetry-json fails tests; or the entire reactor finishes building yet one POM lacks metadata, causing Portal validation to fail. Another situation is when some modules were already published previously while remaining modules need a new version released. If the pipeline treats the whole project as a single operation, the team can easily upload the wrong components, omit dependencies, or try to overwrite a published release.

A multi-module release needs to be viewed across four layers: **Maven reactor**, **bundle**, **Portal deployment**, and **each component's GAV**. Each layer has its own state and recovery method. This lesson belongs to the **Multi-module and BOMs** chapter of the service for managing and publishing JVM libraries to Maven Central.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish aggregator POM, parent POM, BOM, and artifact-producing modules.
2. Explain how the Maven reactor orders and executes modules with dependency relationships.
3. Choose --fail-fast, --fail-at-end, --resume-from, --projects, and --also-make according to the situation.
4. Explain how Central Publishing Maven Plugin groups components into a bundle and creates a deployment.
5. Use failOnBuildFailure, ignorePublishedComponents, skipPublishing, and skipUpload for their intended purposes.
6. Distinguish build errors, bundle validation errors, publish errors, and errors occurring after some GAVs are already public.
7. Recover a release with a new deployment while maintaining proper version and dependency alignment.
8. Explain why deployAtEnd does not guarantee atomicity and has no rollback.
9. Design a release record for each module, bundle, and deployment ID.

## 2. Four layers to track during a release

A multi-module project may contain components such as:

```text
telemetry-parent       Parent POM and build configuration
telemetry-bom          BOM managing dependency versions
telemetry-core         Core JVM library
telemetry-json         JSON adapter, depends on telemetry-core
telemetry-http         HTTP adapter, depends on telemetry-core
telemetry-integration  Integration tests or examples
```

These components pass through four layers:

| Layer | Tracked unit | Question to answer |
| --- | --- | --- |
| Maven reactor | Module in a build | Which modules built, which failed, which dependencies must build first? |
| Central bundle | Set of POM/JAR/sidecar files grouped into a ZIP | Which exact modules and exact GAVs does the bundle contain? |
| Portal deployment | A single bundle upload, with a deployment ID | What state have upload, validation, and publish reached? |
| Component/GAV | A groupId:artifactId:version coordinate | Which components are already public, which are missing or need a new version? |

```mermaid
flowchart TD
    A["Maven multi-module project"] --> B["Reactor build"]
    B --> C["Module outputs"]
    C --> D["Central Publishing plugin stages components"]
    D --> E["Central bundle ZIP"]
    E --> F["Portal deployment ID"]
    F --> G["Validation"]
    G --> H{"Deployment valid?"}
    H -->|"No"| I["FAILED: fix bundle and create new deployment"]
    H -->|"Yes"| J["VALIDATED"]
    J --> K["Manual or automatic publish"]
    K --> L["PUBLISHED"]
    L --> M["Verify each GAV with a consumer"]
```

The Maven reactor manages build order. Central Publishing Maven Plugin collects files to publish into a bundle and uploads that bundle to the Portal. The Portal tracks the deployment; end consumers still use individual components by GAV. Therefore, BUILD SUCCESS, VALIDATED, and PUBLISHED are three distinct signals.

## 3. Distinguish aggregator, parent POM, and BOM

The three POM types often appear together in a multi-module project yet serve different roles.

### 3.1. Aggregator POM

An aggregator POM lists modules so Maven builds them in the same reactor:

```xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-build</artifactId>
  <version>1.4.0</version>
  <packaging>pom</packaging>

  <modules>
    <module>telemetry-bom</module>
    <module>telemetry-core</module>
    <module>telemetry-json</module>
    <module>telemetry-http</module>
  </modules>
</project>
```

Listing in modules does not automatically make that POM a dependency of consumers. If the aggregator serves internal builds only, the team may not need to publish it. If that POM is also a parent inherited by external projects, the POM must be published so consumers can resolve the parent.

### 3.2. Parent POM

A parent POM supplies inherited configuration such as properties, pluginManagement, dependencyManagement, and general metadata. When a child POM declares a parent, Maven must resolve that parent when a consumer reads the child POM.

If publishing modules for external users and a child POM references a separate parent POM, the parent must be present in a repository used by consumers. Do not confuse the POM being installed in the local repository during a build with the POM having been published to Maven Central.

### 3.3. BOM POM

A BOM (Bill of Materials) centralizes dependency versions so consumers can import a consistent version set. A BOM typically has pom packaging and uses dependencyManagement:

```xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-bom</artifactId>
  <version>1.4.0</version>
  <packaging>pom</packaging>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>telemetry-core</artifactId>
        <version>1.4.0</version>
      </dependency>
      <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>telemetry-json</artifactId>
        <version>1.4.0</version>
      </dependency>
      <dependency>
        <groupId>com.acme.platform</groupId>
        <artifactId>telemetry-http</artifactId>
        <version>1.4.0</version>
      </dependency>
    </dependencies>
  </dependencyManagement>
</project>
```

Consumer importing the BOM in dependencyManagement:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>telemetry-bom</artifactId>
      <version>1.4.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>telemetry-core</artifactId>
  </dependency>
  <dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>telemetry-json</artifactId>
  </dependency>
</dependencies>
```

A BOM does not pull libraries onto the classpath simply because they are listed in dependencyManagement; the BOM manages versions when consumers declare corresponding dependencies. A BOM is also a POM component with its own GAV and must be published if consumers import it.

### 3.4. Do not use dependencyManagement to control reactor order

The Maven reactor sorts modules according to declared and initialized relationships, such as direct dependencies, parent module, plugins, or build extensions. An entry in dependencyManagement or pluginManagement by itself does not create a build order relationship.

Maven also warns against importing a BOM defined in a submodule of the very POM importing it; the build will fail to resolve that POM. Within a reactor, use a parent POM for inherited build configuration, or place the BOM in an independently resolvable project/repository. If a BOM is published for external consumers to import, verify that the BOM's POM references the exact versions of published components. [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html) and [Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html).

## 4. Reactor build order and behavior when a module fails

The Maven reactor collects modules, sorts them by the dependency graph, and runs the lifecycle in that order. For example, telemetry-json depends on telemetry-core, so core must be processed before json. The order of modules in modules is used when no other dependency rule governs it.

Important options:

| Option | Behavior | When appropriate |
| --- | --- | --- |
| --fail-fast (-ff) | Default; stops at the first failing module | CI needs early feedback |
| --fail-at-end (-fae) | Continues independent modules and reports aggregated errors at the end | Want to know which additional modules also fail in the same build |
| --fail-never (-fn) | Maven still reports module BUILD FAILURE yet exits with exit code 0 | Do not use for release gates |
| --projects (-pl) | Selects one or more modules to build | Build only changed parts |
| --also-make (-am) | Includes modules that selected modules depend on | Rebuild required dependencies |
| --also-make-dependents (-amd) | Includes modules that depend on selected modules | Check downstream impact |
| --resume-from (-rf) | Resumes the reactor from the specified module | Recover after identifying the failing module |

Examples:

```bash
# Build all modules, stop immediately on error
mvn -B -ff clean verify

# Continue building independent modules to collect more errors
mvn -B -fae clean verify

# Build JSON module and its dependencies in the reactor
mvn -B -pl :telemetry-json -am verify

# After fixing HTTP module, resume from that module
mvn -B -rf :telemetry-http verify
```

Do not use -fn in a release pipeline. This option can return exit code 0 even when a module reports BUILD FAILURE, causing downstream jobs to mistakenly assume the build passed. With -rf, read the Reactor Summary and inspect dependencies before resuming; modules skipped in the earlier part may not have been built/installed in a clean workspace.

A useful strategy is running -fae in the verify step to detect multiple independent errors, while still keeping the release gate failing if any required module fails. Once fixed, rerun a clean build before the signing and upload steps.

## 5. Grouping multiple modules into a Central bundle

Central Publishing Maven Plugin hooks into the Maven lifecycle and collects selected artifacts to build a bundle. For a multi-module project, the plugin can place POMs, JARs, sources/Javadoc, signatures, and checksums of multiple components into a single ZIP and upload it as one deployment on the Central Publisher Portal.

Configuration example in the root POM:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.sonatype.central</groupId>
      <artifactId>central-publishing-maven-plugin</artifactId>
      <version>0.12.0</version>
      <extensions>true</extensions>
      <configuration>
        <publishingServerId>central</publishingServerId>
        <autoPublish>false</autoPublish>
        <waitUntil>validated</waitUntil>
        <failOnBuildFailure>true</failOnBuildFailure>
        <deploymentName>telemetry-platform-1.4.0</deploymentName>
      </configuration>
    </plugin>
  </plugins>
</build>
```

The server ID must match a server ID in Maven settings.xml; username/password is the Portal user token. Version 0.12.0 is the version published in plugin documentation at the time of writing; pin a tested version.

Key points:

- failOnBuildFailure defaults to true: the plugin can stop before uploading/publishing if the project build has failed.
- autoPublish defaults to false: validated deployments wait for someone with Publish permission.
- waitUntil defaults to validated: Maven waits until Portal validation completes.
- The plugin generates checksums for files in the bundle per default configuration; the plugin does not generate all prerequisites such as sources/Javadoc or GPG signatures.
- Each bundle upload creates a deployment ID; save that ID alongside the release record.

For multi-module releases, keep failOnBuildFailure=true, run full tests/verify, and use autoPublish=false initially to review the deployment before making it public. Once the pipeline has reliable quality gates, you can enable auto publish and waitUntil=published. [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

## 6. Choosing which modules go into the bundle

In a multi-module project, not every module needs to be published in every release. Central Publishing Maven Plugin provides specific options:

| Option | Effect | When to use |
| --- | --- | --- |
| ignorePublishedComponents | Skips previously published components when building the bundle | Some modules/parents are already released and only new modules or new versions need publishing |
| skipPublishing | Excludes the module's artifacts from staging/bundle | Module serves build/test only or is not a public component |
| excludeArtifacts | Excludes components by artifactId | Need to exclude one or more artifacts by name |
| skipUpload | Still stages and builds the bundle, yet does not upload | Want to inspect the ZIP or upload manually later |

### 6.1. ignorePublishedComponents

Defaults to false. When enabled as true, the plugin omits components published in the past from the bundle. For example, parent, child1, and child2 were already released; next time only child2 has a new version 1.0.1, while parent and child1 remain unchanged. This option keeps the bundle containing only components needing release, avoiding resubmitting existing coordinates that would cause publishing to fail.

```xml
<configuration>
  <publishingServerId>central</publishingServerId>
  <ignorePublishedComponents>true</ignorePublishedComponents>
  <autoPublish>false</autoPublish>
  <waitUntil>validated</waitUntil>
</configuration>
```

This option does not allow modifying or overwriting already-published GAVs. If telemetry-core:1.4.0 is already published, changing contents of the same version remains prohibited; release 1.4.1 or a suitable new version and let the plugin pick the new components to include in the bundle.

### 6.2. skipPublishing per module

Since plugin 0.9.0, skipPublishing applies independently per module. When enabled, the module's artifacts are not staged, not included in the bundle, and not uploaded/published. Use for test, demo, or build-only aggregator modules. Do not skip a BOM or parent POM if consumers need to import/inherit them.

Configuration example for a non-published module:

```xml
<plugin>
  <groupId>org.sonatype.central</groupId>
  <artifactId>central-publishing-maven-plugin</artifactId>
  <configuration>
    <skipPublishing>true</skipPublishing>
  </configuration>
</plugin>
```

Inspect inherited/overridden configuration in the effective POM to ensure only intended modules are excluded.

### 6.3. skipUpload differs from skipPublishing

skipUpload=true still stages artifacts and creates the ZIP bundle, then stops before the upload step. This is useful for reviewing the file list before submitting. skipPublishing=true removes the module from staging from the start; it does not produce a complete bundle for the skipped module. Do not use the two options interchangeably.

## 7. Errors can occur at different stages

A multi-module release does not have a single outcome. Use the following table to pinpoint stopping points and handling:

| Stage | Example error | Visible outcome | Action needed |
| --- | --- | --- | --- |
| Reactor collection | Module not declared or POM unreadable | Module absent from Reactor Summary or build halts early | Fix aggregator/POM |
| Compile/test | telemetry-json tests fail | Reactor BUILD FAILURE | Fix failing module; do not upload bundle yet |
| Package/sign | A module lacks JAR, sources/Javadoc, or .asc | Plugin cannot build a valid bundle or Portal validation fails | Fix the right module and regenerate artifact/sidecar |
| Bundle staging | Module accidentally skipped or files have wrong GAV | Bundle missing components or has wrong coordinates | Check skipPublishing, excludeArtifacts, staging |
| Upload | Token, network, or archive error | No deployment ID or request fails | Check logs, token, and Portal status before retrying |
| Portal validation | One POM/signature/checksum fails | Deployment FAILED | Read Validation Results per component, fix, and create a new deployment |
| Publish | Portal encounters error moving deployment to public | PUBLISHING then FAILED | Keep deployment ID, errors, and check Central Status |
| Consumer | BOM points to non-existent GAV or parent POM fails to resolve | Dependency resolution failure | Check each GAV, parent/BOM, and repository |

### 7.1. A module fails to build before upload

If failOnBuildFailure=true, the Central plugin should not upload the bundle after a reactor build failure. Fix the failing module, rerun verify, and confirm all required modules succeed before releasing.

--fail-at-end can help collect errors from independent modules, yet the overall build must still be treated as failed. Do not use --fail-never to let the pipeline keep publishing when a module fails.

### 7.2. Portal validation fails due to one component

Once a bundle is uploaded, the Portal creates a deployment. If validation reports a failing component, open Validation Results and identify the exact module, file, or POM causing the error. Fix in source/build configuration, rebuild the artifact, re-sign and re-checksum changed files, and build a new bundle.

Do not patch a file inside an already-uploaded ZIP. One deployment represents the bundle of that upload; a new bundle needs a new deployment ID. Retain the old ID and errors for traceability.

### 7.3. Publish fails after validation passes

If a deployment reached VALIDATED and then transitioned to PUBLISHING and FAILED, save the deployment ID and errors. Check service status before resubmitting. Do not blindly create a new deployment without knowing which components became public or the final state of the old deployment.

If the Portal confirms the deployment did not publish and needs re-uploading, create a new bundle/deployment. If some GAVs already became public from an earlier independent deployment, do not re-include the already-released coordinates; use ignorePublishedComponents or select the remaining components.

## 8. deployAtEnd reduces risk but is not atomic

Maven Deploy Plugin has a deployAtEnd option. When enabled, deploy requests of projects are queued and executed when the last project with a deploy execution reaches the deploy phase. This reduces the chance of one module being deployed while another module has not finished building.

Example:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-deploy-plugin</artifactId>
  <configuration>
    <deployAtEnd>true</deployAtEnd>
  </configuration>
</plugin>
```

However, Maven documentation states that deployAtEnd **is not atomic all-or-nothing**:

- The batch starts when the last project with a deploy execution reaches the deploy phase; a trailing aggregator module that does not run a deploy goal can still fail afterward.
- Requests are sent sequentially. If an error occurs midway, repositories that already received earlier artifacts retain them; there is no automatic rollback.
- Projects with deployAtEnd=false still deploy immediately during their own phase.

Therefore, deployAtEnd is a mechanism to defer Maven Deploy Plugin's deploy timing, not a distributed transaction and not a rollback mechanism. Also do not confuse it with Central Publishing Maven Plugin: the Central plugin bundles artifacts and uploads via the Portal, whereas deployAtEnd belongs to Maven Deploy Plugin's direct deploy behavior. [Apache Maven — Deploy Plugin: deployAtEnd](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html).

## 9. Versioning and BOM strategy when only some modules change

Not every project versions all modules simultaneously. Two common strategies exist:

| Strategy | Example | Advantage | What needs managing |
| --- | --- | --- | --- |
| Lockstep version | core, json, http, BOM all 1.4.1 | Easy for consumers to understand one release train | Changing one module may cause re-releasing multiple modules |
| Independent version | core 2.0.0, json 1.4.1, http 1.3.2, BOM 1.5.0 | Only changed modules need version bumps | BOM must reference exact compatible versions of each module |

If using a BOM, check dependencyManagement after changing a module:

- The BOM only manages versions of components that actually exist and have been published.
- If module telemetry-json requires telemetry-core:1.4.1, the BOM must point to that version.
- Once the BOM is published, the BOM's contents are immutable; to adjust version mappings, release a new BOM version.
- If a parent POM is published and external modules inherit from it, changing the parent also requires a new version and child POMs must point to the matching parent version.
- If the aggregator is not referenced by consumers, it does not necessarily have to be published just because it coordinates the reactor.

Example BOM updating only the JSON module:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>telemetry-core</artifactId>
      <version>1.4.0</version>
    </dependency>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>telemetry-json</artifactId>
      <version>1.4.1</version>
    </dependency>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>telemetry-http</artifactId>
      <version>1.4.0</version>
    </dependency>
  </dependencies>
</dependencyManagement>
```

If BOM version 1.4.0 is already public with the old mapping, do not modify it. Release a new BOM version, such as 1.4.1, and instruct consumers to import the new BOM.

## 10. Multi-module release workflow with control gates

A safe workflow can be divided into stages:

1. **Finalize scope:** identify required-to-publish modules, build-only modules, already-published modules, and each module's GAV/version.
2. **Verify reactor:** run mvn -B -fae clean verify to collect errors; if any required module fails, halt the release.
3. **Inspect POMs:** confirm parent, BOM, dependencyManagement, GAV, license, SCM, and developer metadata.
4. **Build artifacts:** build JAR, sources/Javadoc, and POMs for published modules.
5. **Sign and checksum:** sign each signable file, generate checksums from the final files.
6. **Stage bundle:** Central plugin collects selected components; use ignorePublishedComponents or skipPublishing intentionally.
7. **Review ZIP:** check file list, GAVs, classifiers, signatures, checksums, and ensure no out-of-scope modules are present.
8. **Upload one deployment:** save the deployment ID immediately when the Portal returns it.
9. **Validation:** wait for VALIDATED; if FAILED, fix the failing module and create a new bundle/deployment.
10. **Publish:** manual review or automatic publishing per policy.
11. **Consumer smoke test:** resolve each GAV and import the BOM from a clean project.
12. **Save release record:** keep the mapping between modules, versions, commits, checksums, and deployments.

```mermaid
flowchart TD
    A["Finalize GAVs and module scope"] --> B["Reactor verify"]
    B --> C{"All required modules pass?"}
    C -->|"No"| D["Fix failing module, re-verify"]
    D --> B
    C -->|"Yes"| E["Package, sources/Javadoc, sign"]
    E --> F["Stage bundle + checksums"]
    F --> G["Review component list"]
    G --> H["Upload to Portal"]
    H --> I["Save deployment ID"]
    I --> J["Validation"]
    J --> K{"VALIDATED?"}
    K -->|"No"| L["Read errors, fix, and create new deployment"]
    L --> E
    K -->|"Yes"| M["Publish"]
    M --> N["Consumer resolves each GAV/BOM"]
    N --> O["Complete release record"]
```

### 10.1. Maven command example for a release gate

```bash
# Run tests/verify on all modules, continue independent modules to collect errors
mvn -B -fae clean verify

# Only when Reactor Summary shows all required modules SUCCESS,
# run the gated release/deploy step
mvn -B clean deploy
```

Do not combine the release command with a step that can mask errors. If using a multi-job pipeline, the upload job must depend on successful verify results for every module being released.

## 11. Recovering when only part of a release succeeds

Before retrying, classify the state of each module and deployment:

| Situation | Recovery approach |
| --- | --- |
| Reactor fails before upload | Fix module, rebuild; no Portal deployment handling needed if none was created |
| Bundle uploaded yet validation FAILED | Keep deployment ID/errors, fix component, build new bundle and deployment |
| Deployment VALIDATED yet not published | Review; if bundle needs changes, do not publish the old bundle and create a new deployment |
| Deployment PUBLISHING | Monitor until final state; do not re-upload while outcome is unclear |
| Deployment PUBLISHED | Verify each GAV; published releases cannot be overwritten |
| Module A published in prior deployment, module B unpublished | Keep A in release record; publish B with appropriate version, using ignorePublishedComponents to avoid repackaging A if needed |
| BOM published yet mapping is wrong | Release a new BOM version; do not replace POM under the same GAV |
| One repository received artifacts, another failed during deployAtEnd | Keep logs showing which repository received them; do not assume rollback |

### 11.1. Deciding whether to keep or increment versions

- If a GAV has never been published, you can fix the bundle and resubmit the intended version after checking the Portal.
- If a GAV is already PUBLISHED, never submit different contents under the same GAV/version.
- If some modules are published while others are not, publish only the missing components or new versions per the release plan.
- If a BOM/parent is already public yet needs content fixes, increment the BOM/parent version and update consuming POMs.
- Do not use ignorePublishedComponents to modify an already-public artifact; the option only excludes already-published components from the new bundle.

Central preserves the immutability of public components. Releasing a new version is how you fix bugs and maintain reproducibility for consumers.

## 12. Release record per module and deployment

A multi-module release needs to store evidence per GAV, not merely log one line saying release succeeded.

Example:

```json
{
  "release": "telemetry-platform-1.4.0",
  "gitTag": "v1.4.0",
  "commitSha": "0123456789abcdef",
  "deploymentId": "<portal-deployment-uuid>",
  "deploymentState": "PUBLISHED",
  "components": [
    {
      "gav": "com.acme.platform:telemetry-core:1.4.0",
      "included": true,
      "status": "PUBLISHED",
      "sha256": "<artifact-digest>"
    },
    {
      "gav": "com.acme.platform:telemetry-json:1.4.0",
      "included": true,
      "status": "PUBLISHED",
      "sha256": "<artifact-digest>"
    },
    {
      "gav": "com.acme.platform:telemetry-http:1.4.0",
      "included": false,
      "status": "ALREADY_PUBLISHED",
      "sha256": "<previous-artifact-digest>"
    },
    {
      "gav": "com.acme.platform:telemetry-bom:1.4.0",
      "included": true,
      "status": "PUBLISHED",
      "sha256": "<pom-digest>"
    }
  ]
}
```

This is an illustrative example. In a real release record, retain:

- Git tag, commit SHA, and build URL.
- Module list with GAV/version.
- Which modules were included, skipped, or already published earlier.
- Bundle checksum and artifact checksums.
- Deployment ID, deployment name, and publishing type.
- Validation Results, errors, and final state.
- Approver and publish timestamp.
- BOM version and list of managed dependency versions.

Do not record Portal tokens, private keys, or passphrases in the record.

## 13. Practice exercise: recovering a release with a failing module

**Context:** Acme releases four components:

```text
com.acme.platform:telemetry-core:1.4.0
com.acme.platform:telemetry-json:1.4.0
com.acme.platform:telemetry-http:1.4.0
com.acme.platform:telemetry-bom:1.4.0
```

telemetry-json depends on telemetry-core; telemetry-http also depends on telemetry-core. The BOM manages versions for all three libraries. During the first release attempt:

- telemetry-core builds and packages successfully.
- telemetry-json fails an integration test.
- telemetry-http builds successfully.
- telemetry-bom builds successfully.

### Part A — Reactor failure

1. Run mvn -B -fae clean verify.
2. Record the Reactor Summary and identify which module failed.
3. Explain why the bundle must not be uploaded when a required module has not passed.
4. Fix telemetry-json, rerun verify.
5. Confirm all modules requiring publication report SUCCESS.

### Part B — Bundle and Portal validation

1. Verify Central plugin failOnBuildFailure=true.
2. Identify which modules need publishing and which are build-only.
3. Generate JARs, sources/Javadoc, signatures, and checksums.
4. Build the bundle, inspect the file list and GAVs.
5. Upload and save the deployment ID.
6. Simulate a validation error in telemetry-http's POM; record the errors.
7. Fix the POM, create a new bundle and a new deployment ID.
8. Monitor the new deployment until VALIDATED.

### Part C — Previously published module

1. Suppose telemetry-core:1.4.0 was already PUBLISHED in the previous run.
2. Prepare telemetry-json:1.4.1 and new BOM version 1.4.1.
3. Enable ignorePublishedComponents=true if needed to exclude already-public components from the bundle.
4. Confirm the new BOM properly manages telemetry-core:1.4.0 and telemetry-json:1.4.1.
5. Publish the new deployment and test a consumer project importing BOM 1.4.1.

### Assessment questions

1. Which relationships does the Maven reactor use to order modules?
2. Why does dependencyManagement not automatically determine reactor order?
3. How does --fail-at-end differ from --fail-fast?
4. Why not use --fail-never in a release pipeline?
5. Which stage does failOnBuildFailure=true protect?
6. What scenario does ignorePublishedComponents solve in a multi-module project?
7. Does skipPublishing create a bundle for a skipped module?
8. How does skipUpload differ from skipPublishing?
9. Does deployAtEnd=true roll back if deploying one module fails mid-batch?
10. If a BOM is already PUBLISHED with the wrong version, can you fix it under the same GAV?
11. If one module is PUBLISHED and another is not, how should you handle it?
12. Why must you store the deployment ID alongside each GAV's status?

**Suggested answers:**

| Question | Answer |
| --- | --- |
| 1 | Direct dependencies, parent module, plugin declarations/dependencies, build extensions, and module order when no other rule applies. |
| 2 | Maven only uses initialized relationships for ordering; dependencyManagement is version management metadata, not an execution dependency. |
| 3 | --fail-fast stops immediately on the first failing module; --fail-at-end continues independent modules and reports errors at the end. |
| 4 | Maven can return exit code 0 even when modules report BUILD FAILURE. |
| 5 | Prevents the Central plugin from uploading/publishing when the build has failed. |
| 6 | Excludes previously published components from the bundle so only new/updated components are submitted. |
| 7 | No. Skipped modules are not staged and are not included in the bundle. |
| 8 | skipUpload still builds the bundle and then stops; skipPublishing removes the module from the bundle. |
| 9 | No. Deploy requests can execute sequentially; the portion already published will not automatically roll back. |
| 10 | No. Release a new BOM version. |
| 11 | Keep the release record of the published module and release only missing components or new versions; do not overwrite the old GAV. |
| 12 | To link build, bundle, Portal deployment, and individual component state for auditing/recovery. |

## 14. Pre-publish multi-module checklist

- [ ] Classified aggregator, parent POM, BOM, and artifact-producing modules.
- [ ] Identified which modules need publishing and which are build/test only.
- [ ] Reactor order and dependency graph have been checked.
- [ ] Not importing a BOM defined in a submodule of the same POM doing the import.
- [ ] Build/tests for all required modules succeed.
- [ ] failOnBuildFailure is kept true.
- [ ] --fail-never is not used in release gates.
- [ ] ignorePublishedComponents, skipPublishing, and excludeArtifacts are chosen intentionally.
- [ ] Checked that the bundle ZIP contains the right GAVs and sidecars.
- [ ] POM/BOM/parent have appropriate metadata and version alignment.
- [ ] Saved bundle checksums and deployment ID.
- [ ] Waited for Portal validation before publishing.
- [ ] Verified each GAV's status after publishing.
- [ ] If using Maven Deploy Plugin, understood that deployAtEnd is not atomic and has no rollback.
- [ ] If a PUBLISHED component needs fixing, a new version has been chosen.

## 15. Official references

- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): Maven reactor, module ordering, fail-fast, fail-at-end, and resume.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): dependencyManagement, BOM imports, and limitations when importing a BOM from a submodule.
- [Apache Maven — Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html): deployAtEnd, retry, and multi-module deploy behavior.
- [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): bundle, failOnBuildFailure, ignorePublishedComponents, skipPublishing, skipUpload, autoPublish, and waitUntil.
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): POM metadata, sources/Javadoc, signatures, and checksums.
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): public releases cannot be modified or overwritten.

The GAVs, module names, and deployment IDs in this lesson are examples. In real operations, cross-check the Reactor Summary, effective POM, file list in the bundle, and Portal status for each deployment; do not infer that the entire release succeeded from the result of a single module alone.
