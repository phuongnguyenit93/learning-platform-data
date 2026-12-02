# Grouping Multiple Related Components into One Deployment When Appropriate

A multi-module JVM project can produce multiple artifacts: API, implementation, adapters, BOM, and parent POM. When these components belong to the same release wave and should be validated as a group, publishers can **package them into the same deployment on Central Publisher Portal**. One deployment can contain multiple components with different GAV coordinates; each component still has its POM, artifacts, and accompanying files per Maven Repository Layout.

Grouping deployments helps manage a single upload, a single validation pass, and a single publish decision for a group of components with a clear release relationship. Grouping is appropriate only when the components are ready together, have valid publishing permissions, and have been tested as a cohesive set. Test modules, demos, or unapproved components must be excluded from the bundle.

This lesson belongs to the **Deployment Bundles** chapter of the JVM library distribution workflow to Maven Central. It covers selecting component groups, assembling the bundle, configuring multi-module Maven, manual uploading, and tracking deployment status.

After this lesson, you will be able to:

- Distinguish artifact, component, deployment, and deployment bundle.
- Determine when multiple GAVs should be grouped into one deployment vs. separated into distinct release waves.
- Read Maven Repository Layout structure when an archive contains multiple components.
- Configure Central Publishing Maven Plugin for multi-module builds and select modules to publish.
- Inspect bundles before upload, monitor validation, and handle already published modules.
- Design a reproducible CI/CD workflow and avoid accidentally publishing internal components.

## 1. Distinguishing Component, Bundle, and Deployment

These terms are closely related yet describe different layers:

| Term | Meaning | Example |
| --- | --- | --- |
| **Artifact** | A single published file, such as a JAR or POM | `json-core-1.4.0.jar` |
| **Component** | A Maven product identified by GAV and accompanying files | `com.acme.codec:json-core:1.4.0` |
| **Deployment bundle** | Archive containing one or more components along with metadata, checksums, and signatures | `codec-release-1.4.0.zip` |
| **Deployment** | A single submission of a bundle to Central Publisher Portal for validation and publishing | Deployment named `codec-release-1.4.0` |

For example, a library has three modules:

- `com.acme.codec:codec-api:1.4.0`
- `com.acme.codec:codec-core:1.4.0`
- `com.acme.codec:codec-jackson:1.4.0`

These three GAVs can reside in **one bundle** and be submitted as **one deployment**. Inside the bundle, each GAV has its own directory per Maven Repository Layout. Once the deployment passes validation, the publisher executes publish per the configured mode.

Central Publisher Portal supports archives containing multiple components. With the manual upload UI, each publishing request accepts one archive; that archive can contain multiple components. Current Sonatype documentation lists common formats such as ZIP and TAR.GZ, with an archive size limit of **1 GB**. [Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/).

## 2. When Should Multiple Components Be Grouped?

Group components when they share a release relationship and consumers should receive them in the same release wave. Examples:

- API and implementation always evolve together.
- Core library and adapters need the same tested version set.
- A BOM manages the versions of modules released in the same release train.
- A group of modules was built from the same tag/revision and passed an integration test suite together.
- A parent POM and child modules share an inheritance relationship, and that parent POM is a component consumers need to download.

Decision table:

| Situation | Appropriate release approach | Reason |
| --- | --- | --- |
| API, core, and adapters share version, testing, and release timing | Group into one deployment | Consumers receive a synchronized set of versions |
| BOM manages the exact modules in the same release wave | Group BOM and related modules | One deployment holds the complete intended component set |
| Libraries have independent release schedules and maintainers | Separate deployments | One change does not have to wait for or drag along another release |
| A module is used only for tests, demos, or internal builds | Exclude from bundle | Avoid creating public artifacts with no consumption value |
| One component already published current version, another needs a new version | Include only the new component in the bundle | Avoid resubmitting an already existing GAV |
| Modules have different testing or approval statuses | Split by ready release waves | Do not force unready components into a release |

**Relevance matters more than module count.** Do not lump unrelated libraries together just to reduce upload count. Grouping puts them through one validation cycle and one shared publish decision; pick a group the team can take responsibility for as a single release unit.

One deployment can contain different versions if project policy calls for it. Central identifies each component by GAV; the Portal does not require every component in an archive to share the same version. However, for a release train, using the same version or a clear versioning rule helps consumers understand which component set is compatible.

## 3. Example of a Multi-Module Library Suite

Suppose the `json-codec` project has the structure:

~~~text
json-codec/
├── pom.xml
├── codec-api/
│   └── pom.xml
├── codec-core/
│   └── pom.xml
├── codec-jackson/
│   └── pom.xml
├── codec-bom/
│   └── pom.xml
├── codec-test-fixtures/
│   └── pom.xml
└── integration-tests/
    └── pom.xml
~~~

Modules can be classified as follows:

| Module | Publishable? | Role |
| --- | --- | --- |
| `codec-api` | Yes | API that consumers compile against and import |
| `codec-core` | Yes | Main implementation, depends on API |
| `codec-jackson` | Yes | Jackson integration adapter, chosen by consumers when needed |
| `codec-bom` | Yes | BOM managing versions for public modules |
| `codec-test-fixtures` | Usually no | Test fixtures, not a standard runtime dependency |
| `integration-tests` | No | Test scenarios, test data, and test configuration |

If the BOM is published, the BOM's POM can manage versions of API, core, and adapter. Consumers import the BOM and declare the modules they need. Putting the BOM and modules in the same deployment allows validating a consistent release set before publishing.

Parent/aggregator POMs must be evaluated separately:

- **Aggregator POM** lists `<modules>` so Maven runs the reactor. It is not necessarily a parent POM that consumers must download.
- **Parent POM** is inherited by child POMs. If a child module's published POM references that parent, the parent must be resolvable by consumers.
- If the root POM only orchestrates the build and is not a consumer dependency, it can be excluded from the bundle.
- If the parent POM is a public component, publish it at its exact GAV and ensure child POMs reference the right version.

Do not assume a `pom.xml` at the root must automatically be published. Inspect each module's final POM and consumers' actual needs.

## 4. One Bundle Containing Multiple GAVs in Maven Repository Layout

Archives uploaded to Central must follow Maven Repository Layout. Directory paths are derived from GAV:

1. Convert dots in `groupId` to slashes `/`.
2. Append `artifactId`.
3. Append `version`.
4. Place the POM, artifacts, and accompanying files into the corresponding version directory.

Example bundle containing API, core, adapter, and BOM:

~~~text
codec-release-1.4.0.zip
├── com/
│   └── acme/
│       └── codec/
│           ├── codec-api/
│           │   └── 1.4.0/
│           │       ├── codec-api-1.4.0.pom
│           │       ├── codec-api-1.4.0.pom.asc
│           │       ├── codec-api-1.4.0.jar
│           │       ├── codec-api-1.4.0.jar.asc
│           │       ├── codec-api-1.4.0-sources.jar
│           │       ├── codec-api-1.4.0-sources.jar.asc
│           │       └── codec-api-1.4.0-javadoc.jar
│           ├── codec-core/
│           │   └── 1.4.0/
│           │       ├── codec-core-1.4.0.pom
│           │       ├── codec-core-1.4.0.pom.asc
│           │       ├── codec-core-1.4.0.jar
│           │       └── codec-core-1.4.0.jar.asc
│           ├── codec-jackson/
│           │   └── 1.4.0/
│           │       ├── codec-jackson-1.4.0.pom
│           │       ├── codec-jackson-1.4.0.pom.asc
│           │       └── codec-jackson-1.4.0.jar
│           └── codec-bom/
│               └── 1.4.0/
│                   ├── codec-bom-1.4.0.pom
│                   └── codec-bom-1.4.0.pom.asc
~~~

This is an abbreviated diagram illustrating placement of multiple GAVs. Real bundles must also include source/Javadoc files per applicable requirements, plus corresponding checksums and signatures for deployed files. The BOM has `pom` packaging, so it has no main JAR like library JARs.

**GAV directories sit at the archive root.** Upon extraction, you should immediately see `com/`, `org/`, or the corresponding `groupId` at the root. Avoid adding an extra wrapper folder layer such as `codec-release-1.4.0/com/...`, because that breaks the repository layout expected by the Portal.

Each component must have a POM with accurate GAV and valid metadata. If one component depends on another in the same suite, check dependency versions in its POM so consumers resolve the complete library set cleanly.

## 5. Grouping Multi-Module Maven Builds with Central Publishing Maven Plugin

Central Publishing Maven Plugin supports building a bundle from Maven build artifacts and uploading that bundle to Central Publisher Portal. For multi-module projects, run the release from the aggregator/root POM so Maven executes the reactor build and the plugin collects configured publishable modules.

Plugin configuration in the shared POM:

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
                <deploymentName>codec-release-1.4.0</deploymentName>
                <autoPublish>false</autoPublish>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

`publishingServerId` points to server credentials in Maven `settings.xml`. `deploymentName` is the display name in the Portal's Deployments list; it helps identify the release wave and **does not replace GAV**. With `autoPublish=false`, the deployment is uploaded and validated, after which the publisher can inspect results and actively click Publish in the Portal.

Run from the project root directory:

~~~bash
mvn deploy
~~~

The plugin stages build components, generates checksums, and packages contents into `central-bundle.zip` before uploading. By default the plugin waits for the deployment to be validated; the outcome can be a `validated` deployment that still requires a manual Publish action. [Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

### Selecting Which Modules Are Published

Not every module in a Maven reactor needs to go to Central. Three mechanisms must be distinguished:

| Configuration | Effect | When to use |
| --- | --- | --- |
| `skipPublishing` | Omits the module's artifacts from staging/bundling | Internal modules, tests, or modules not to be published |
| `excludeArtifacts` | Excludes components by `artifactId` from the bundle | When there is a specific list of modules to exclude in release config |
| `ignorePublishedComponents` | Skips previously published components when building the bundle | Multi-module builds releasing only new or updated modules |

Example excluding test fixture modules using `excludeArtifacts`:

~~~xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <excludeArtifacts>
        <excludeArtifact>codec-test-fixtures</excludeArtifact>
        <excludeArtifact>integration-tests</excludeArtifact>
    </excludeArtifacts>
</configuration>
~~~

`excludeArtifacts` filters by `artifactId`. If a project has components across multiple `groupId`s sharing the same `artifactId`, evaluate the filter's impact scope before using it.

With `skipPublishing`, you can configure it on non-published modules:

~~~xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <configuration>
        <skipPublishing>true</skipPublishing>
    </configuration>
</plugin>
~~~

This configuration omits the module's artifacts from staging. Since plugin version 0.9.0, `skipPublishing` applies independently per module in multi-module builds. It does not create a bundle for skipped modules.

### Modules Already Published at the Current Version

By default `ignorePublishedComponents` is `false`. If a bundle contains previously published components, resubmitting the same component can cause the deployment to fail because Central disallows updating already published GAVs.

For multi-module builds, the plugin can skip already published components when `ignorePublishedComponents` is enabled:

~~~xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <ignorePublishedComponents>true</ignorePublishedComponents>
</configuration>
~~~

Example: parent, `codec-api`, and `codec-core` already published version `1.4.0`; later only `codec-jackson` needs to release version `1.4.1`. With proper configuration, the plugin can omit the previously published components from the bundle and send only the new/updated component.

Carefully inspect staging output to confirm that skipped components truly exist on Central and the new component's POM references appropriate versions. This option **does not allow modifying the contents of an already published GAV**. If that component needs changes, create a new version.

### Generating the Bundle Only Without Uploading

In some cases, teams want to review the archive or upload manually via the Portal UI. Use `skipUpload`:

~~~xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <skipUpload>true</skipUpload>
</configuration>
~~~

The plugin still stages and creates the bundle, then stops before the upload step. By default the bundle sits at:

~~~text
target/central-publishing/central-bundle.zip
~~~

`skipUpload` differs from `skipPublishing`:

- `skipUpload=true`: still creates the bundle normally without sending it to the Portal.
- `skipPublishing=true`: omits the module's artifacts from the bundle; creates no bundle for skipped modules.

Neither option replaces `excludeArtifacts` or `ignorePublishedComponents`. Read build output carefully to see exactly which components enter the archive.

## 6. Uploading a Bundle Manually to Central Publisher Portal

If your build tool produces the bundle or the team assembles the archive manually, you can upload via the Central Publisher Portal UI.

Workflow:

1. Ensure the account has at least one verified namespace and permission to publish the `groupId`s in the bundle.
2. Create a ZIP or TAR.GZ archive following Maven Repository Layout.
3. Test-extract the archive in a clean directory; inspect structure and file list.
4. Confirm the archive does not exceed the 1 GB limit.
5. Open Central Publisher Portal and go to the Publish Component area.
6. Enter a meaningful `Deployment Name`, such as `codec-release-1.4.0`; optionally add a release description.
7. Select the archive and start the upload.
8. Monitor the deployment on the Deployments page and read Validation Results.
9. Once validation succeeds, Publish per your team's approval workflow.

One manual publishing request accepts one archive; the archive can contain multiple components. Sonatype documentation notes common formats ZIP and TAR.GZ, alongside a 1 GB archive limit. If an archive fails, check size and local extractability first.

### Inspecting the Archive Before Upload

You can use your OS ZIP tool or the following command to list files:

~~~bash
unzip -l codec-release-1.4.0.zip
~~~

Extract to a temporary directory:

~~~bash
mkdir bundle-check
unzip codec-release-1.4.0.zip -d bundle-check
~~~

Then inspect the extracted root directory, every `groupId/artifactId/version` path, POMs, JARs, sources/Javadoc, checksums, and signatures. Do not leave temporary build files, logs, caches, CI config files, or secrets inside the archive.

If using TAR.GZ:

~~~bash
tar -tzf codec-release-1.4.0.tar.gz
~~~

Do not include workspace folders or build directories outside Maven layout in the archive.

## 7. Validation and Deployment States

After upload, Central Publisher Portal creates a deployment and runs validation. States in the Publisher API include:

| State | Meaning |
| --- | --- |
| `PENDING` | Deployment uploaded and waiting for validation |
| `VALIDATING` | Portal is validating the bundle |
| `VALIDATED` | Bundle passed validation, waiting for user publish if user-managed |
| `PUBLISHING` | Deployment is syncing to Maven Central |
| `PUBLISHED` | Components in the deployment have been published successfully |
| `FAILED` | Deployment encountered an error; details are in error results |

For user-managed deployments, `VALIDATED` does not mean artifacts have appeared on Maven Central yet. A Publish action or appropriate auto-publish configuration is needed. If using the Maven plugin:

- `autoPublish=false` is the default, allowing review before publishing.
- `autoPublish=true` instructs the Portal to auto-publish after validation succeeds.
- `waitUntil=validated` waits until validation completes.
- `waitUntil=published` waits until the deployment has been published; this option requires `autoPublish=true`.

Example CI auto-publishing and waiting for completion:

~~~xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <deploymentName>codec-release-1.4.0</deploymentName>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
</configuration>
~~~

For critical releases, teams may keep manual mode to review the deployment before publishing. For pipelines with full automated controls and tests, `autoPublish` reduces manual steps. The choice should align with your organization's release approval workflow.

If validation fails, open Validation Results, pinpoint the failing component and file, fix build/configuration, build a new bundle, and submit a new deployment. Do not assume files can be edited directly inside an already submitted deployment.

## 8. Never Resubmit an Already Published GAV

Maven Central keeps components immutable after release. Once a GAV has been published, its contents cannot be modified or deleted. Resubmitting the same coordinates with different files can cause the deployment to be rejected or fail validation.

Example:

~~~text
Already released:
com.acme.codec:codec-core:1.4.0

Do not reuse GAV 1.4.0 to fix the JAR.

Release the fixed version:
com.acme.codec:codec-core:1.4.1
~~~

When grouping multiple components, compile the GAV list before creating the bundle and cross-check against already published releases. If only one module needs updating, include only that module in the deployment or use `ignorePublishedComponents` after confirming staging behavior. Do not mechanically bump every module's version if versioning policy allows independent modules.

If components depend on one another, inspect POMs to confirm dependency versions point to existing, compatible GAVs. The BOM must manage the exact versions the team intends to publish.

## 9. Controlling File Count and Bundle Size

Grouping multiple components into one deployment does not reduce the number of published files. Each POM, JAR, sources, Javadoc, signature, and checksum still counts toward the organization's file volume. Larger archives also increase release size and upload time.

Sonatype recommends:

- Publish only artifacts consumers genuinely need.
- Review classifiers and remove duplicate-content files.
- Do not publish large archives or documentation unless needed.
- Batch small changes into one release when aligned with development cycles.
- Inspect build output before publishing to know exactly which files are sent.

Therefore, treat bundles as a way to organize a related release wave; do not treat them as a way to bypass file count or release size limits. You can track your organization's usage in Central Portal's Usage Center. [Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/).

## 10. Multi-Module Release Workflow in CI/CD

A well-structured pipeline can include these stages:

~~~mermaid
flowchart TD
    A["Select module group and lock release version"] --> B["Build Maven reactor"]
    B --> C["Unit tests and integration tests"]
    C --> D["Generate POM, JAR, sources, Javadoc"]
    D --> E["Sign artifacts and generate checksums"]
    E --> F["Stage components into Maven layout"]
    F --> G["Inspect bundle: GAV, files, size"]
    G --> H["Upload one deployment to Portal"]
    H --> I["Monitor validation"]
    I --> J{"Validation passed?"}
    J -->|No| K["Read errors, fix build, and create new deployment"]
    K --> B
    J -->|Yes| L["Review and Publish or autoPublish"]
    L --> M["Verify public GAVs and consumer smoke test"]
~~~

Key items to record in CI:

1. **Lock the component list:** identify which modules are public, which are skipped/excluded, and why.
2. **Lock versions:** record each component's GAV in the release manifest or pipeline logs.
3. **Build from one source revision:** build modules in the same release train from the chosen tag/commit.
4. **Integration testing:** run cross-module tests before assembling the bundle.
5. **Inspect staged artifacts:** save file lists and checksums for review.
6. **Controlled upload:** grant Central user token and GPG key access only to trusted release jobs.
7. **Track deployment:** save deployment ID, deployment name, validation/published state, and timestamps.
8. **Consumer verification:** after publishing, run a test build using public GAVs from Maven Central to verify dependency resolution and APIs.

If the pipeline only needs to build a bundle for human review, use `skipUpload=true` and store the archive as an internal build artifact. Once reviewers approve, upload the inspected archive through the Portal. If the pipeline auto-uploads, configure `autoPublish` only after appropriate test gates and approvals are in place.

## 11. Practice Exercise: Grouping API, Core, and BOM

Create a hypothetical multi-module Maven project:

~~~text
codec-suite/
├── pom.xml
├── codec-api/
│   └── pom.xml
├── codec-core/
│   └── pom.xml
├── codec-bom/
│   └── pom.xml
└── integration-tests/
    └── pom.xml
~~~

Intended components:

~~~text
com.acme.codec:codec-api:1.4.0
com.acme.codec:codec-core:1.4.0
com.acme.codec:codec-bom:1.4.0
~~~

`integration-tests` is only for testing and is not published.

Practice steps:

1. Configure the aggregator POM and declare all four modules.
2. Configure Central Publishing Maven Plugin in the appropriate place in the project.
3. Exclude `integration-tests` from publication using `skipPublishing` or `excludeArtifacts`.
4. Build and run tests from the root.
5. Run `mvn deploy` in a test environment with credentials configured; if not ready to upload, enable `skipUpload=true`.
6. Open `central-bundle.zip`, verify it contains the exact three expected GAVs and no integration tests.
7. Verify each component has its POM and required files; BOM with `pom` packaging needs no main JAR.
8. If `codec-api` and `codec-core` already published the same version, try configuring `ignorePublishedComponents=true` and confirm they are omitted from the bundle when releasing only a new BOM version.
9. Once a test deployment exists, inspect validation results; do not publish if the component list or metadata is wrong.
10. In a consumer project, import the BOM and declare API/core dependencies using versions managed by the BOM; run compile/test after components are published.

Self-check questions:

- Why can three GAVs sit in the same ZIP while remaining three independent components?
- When should `skipPublishing`, `excludeArtifacts`, and `ignorePublishedComponents` be used?
- Why does `skipUpload` not mean modules were excluded from the bundle?
- Why might a root aggregator POM not need publishing, whereas a parent POM inherited by consumers must be published?
- If a deployment is in `VALIDATED` state, what step is needed before users can download artifacts from Central?
- If a component that already released version `1.4.0` has a bug, why can you not re-upload a new JAR under the same GAV?

## 12. Checklist Before Grouping a Deployment

- [ ] Components in the deployment have a clear release or dependency relationship.
- [ ] All `groupId`s belong to namespaces the account is authorized to publish to.
- [ ] GAV list and versions are locked; no already published GAVs are being resubmitted.
- [ ] Parent POM, BOM, and dependencies declare accurate versions.
- [ ] Test, sample, demo, and build-only modules are excluded from the bundle if not intended for consumers.
- [ ] Each component has a valid POM and required metadata.
- [ ] Main artifacts, sources/Javadoc, checksums, and signatures are generated per current requirements.
- [ ] Bundle follows Maven Repository Layout and has no structurally invalid outer wrapper folder.
- [ ] Archive extracts cleanly and does not exceed the 1 GB limit for manual uploads.
- [ ] Checked `skipPublishing`, `excludeArtifacts`, `ignorePublishedComponents`, and `skipUpload` for intended behavior.
- [ ] `deploymentName` helps identify the release wave.
- [ ] Explicit choice made between manual publish and `autoPublish`.
- [ ] Recorded deployment ID and validation results.
- [ ] Consumer smoke test executed after publishing.

## Official References

- [Sonatype Central — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): archives, Maven Repository Layout, multiple components in one bundle, and 1 GB upload limit.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): building bundles from Maven builds, multi-module configuration, `skipPublishing`, `skipUpload`, `excludeArtifacts`, `ignorePublishedComponents`, `autoPublish`, and `waitUntil`.
- [Sonatype Central — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): controlling file count, size, and release frequency.
- [Sonatype Central — Publisher API](https://central.sonatype.org/publish/publish-portal-api/): deployment states and tracking validation/publishing.
- [Sonatype Central — Requirements](https://central.sonatype.org/publish/requirements/): POM, main artifact, sources/Javadoc, checksums, and signatures.
- [Sonatype Central — Can I change, modify, delete, remove, or update a component?](https://central.sonatype.org/faq/can-i-change-a-component/): immutability policy after a component is published.
- [Apache Maven — Maven Repository Layout](https://maven.apache.org/repository/layout.html): mapping GAV to repository directory structure.
