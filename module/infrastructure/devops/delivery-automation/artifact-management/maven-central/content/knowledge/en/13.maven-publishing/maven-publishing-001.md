# Role of central-publishing-maven-plugin in the Portal Workflow

Central Publisher Portal is where Maven Central artifacts are received, validated, and published. For a Maven project to submit releases through the Portal, teams can use **`org.sonatype.central:central-publishing-maven-plugin`**. The plugin bridges the Maven lifecycle with the Portal workflow: collecting built artifacts, preparing the bundle structure, generating checksums, authenticating with a user token, uploading deployments, and tracking processing status.

The plugin acts as a **publishing bridge** between Maven and Central Portal. It does not replace preparing the library, writing a compliant POM, generating Sources/Javadoc JARs, GPG/PGP signing, or verifying artifact quality. Clearly understanding this boundary helps assign proper responsibilities to each step in the release pipeline.

This lesson belongs to the **Publishing with Maven** chapter of the `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL` module, focusing on the plugin's role, configuration, and behavior in the Portal workflow.

## 1. Where Does the Plugin Fit in the Release Chain?

A typical Maven Central workflow includes these steps:

1. Prepare source, GAV, POM, and project metadata.
2. Build, run tests, and produce the main artifact along with supplementary artifacts.
3. Generate GPG/PGP signatures for files requiring signing.
4. Let Central Publishing Maven Plugin collect files, generate checksums, and assemble the bundle.
5. The plugin uses a user token in Maven `settings.xml` to upload the bundle to Central Portal.
6. Portal validates the bundle and transitions the deployment through processing states.
7. A user publishes manually after validation or configures auto-publish.
8. Verify the release is live on Maven Central and test consumption from an independent project.

Role diagram:

```mermaid
flowchart TD
    A[Source, GAV, and POM] --> B[Maven build and tests]
    B --> C[JAR, Sources, Javadoc]
    C --> D[GPG/PGP signing]
    D --> E[Central Publishing Maven Plugin]
    E --> F[Stage files and generate checksums]
    F --> G[Bundle ZIP]
    G --> H[Upload with Portal user token]
    H --> I[Central Portal validation]
    I --> J{Publish mode}
    J -- Manual --> K[Authorized user confirms Publish]
    J -- Automatic --> L[Portal auto-publishes after validation]
    K --> M[Maven Central]
    L --> M
    M --> N[Consumer verification]
```

The plugin primarily handles steps E through I, while also controlling waiting and publishing behavior based on configuration. Preceding preparation steps remain the responsibility of the project and other specialized plugins.

## 2. Installing the Plugin in the POM

According to current Sonatype documentation at the time of writing, the documented plugin version is **0.12.0** (released 2026-10-13). Pin an explicit version in the POM and check release notes before upgrading.

Minimal configuration:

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
            </configuration>
        </plugin>
    </plugins>
</build>
```

Meaning of the main elements:

- `groupId` and `artifactId` identify Sonatype's Central Portal plugin.
- `version` pins the plugin version used by the project.
- `extensions=true` registers the extension so the plugin integrates into Maven's deploy phase.
- `publishingServerId` points to the server ID holding Portal credentials in `settings.xml`.

With the extension configured above, running `mvn deploy` triggers the publish goal integrated into the lifecycle by the plugin. Projects normally do not need to write custom curl commands to upload bundles or manage Portal endpoints in the POM.

Do not confuse this plugin with the traditional `maven-deploy-plugin` that pushes files to a repository manager via `distributionManagement`. Central Publishing Maven Plugin creates a Portal-compliant bundle and sends it to Central Publisher Portal. Legacy publishing via OSSRH/Nexus Staging is a different workflow.

## 3. Providing Credentials via Maven settings.xml

The plugin requires a Central Portal user token. Create a token on the [User Tokens](https://central.sonatype.com/usertoken) page, then store the token username/password pair in Maven settings. Example:

```xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username>${env.CENTRAL_TOKEN_USERNAME}</username>
            <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
        </server>
    </servers>
</settings>
```

Using environment variables illustrates separating secrets from the POM. Confirm the environment variable interpolation mechanism used by your Maven/CI environment; you can generate a temporary settings file from a secret store before invoking Maven. Never commit real tokens into repositories and never print settings containing credentials to logs.

The value:

```xml
<publishingServerId>central</publishingServerId>
```

must match:

```xml
<server>
    <id>central</id>
    ...
</server>
```

If the IDs differ, Maven will not retrieve the right credentials for the plugin. This is a common cause of missing server credentials errors.

A CI pipeline should:

- Read tokens from a secret store or CI protected secrets.
- Grant secrets only to protected release jobs.
- Never enable shell tracing or debug flags that could print tokens.
- Restrict token scope and lifetime per organizational policy.
- Revoke/rotate tokens when exposed or when owners no longer hold release responsibilities.

**User tokens authenticate only the publishing client.** The account must still have publishing permissions on the namespace containing `groupId`; a valid token does not automatically grant namespace permissions.

## 4. What Happens When Running mvn deploy?

In a project configured with the plugin and release prerequisites, the command:

```bash
mvn clean deploy
```

runs Maven lifecycle phases preceding deploy, such as validate, compile, test, package, verify, and deploy. Upon reaching the publish step, the plugin performs these main tasks:

1. **Inspect build and modules:** identify modules/artifacts to include in the deployment.
2. **Stage artifacts:** copy POMs, JARs, and attached files into a staging directory following Maven Repository Layout.
3. **Prepare checksums:** generate checksums for files in the bundle per the `checksums` configuration.
4. **Create ZIP bundle:** package staged contents into a bundle structured as accepted by the Portal.
5. **Authenticate and upload:** read credentials from the configured server ID and send the bundle to Central Portal.
6. **Track deployment:** depending on `waitUntil`, wait for uploaded, validated, or published status.
7. **Return result to Maven:** report status or upload/validation/publishing errors per the chosen wait level.

Example logs may show steps such as:

```text
--- central-publishing-maven-plugin:0.12.0:publish ... ---
Using Central baseUrl: https://central.sonatype.com
Using credentials from server id central in settings.xml
Staging files
Generate checksums
Creating central-bundle.zip
Uploading bundle
Deployment will require manual publishing
Waiting until deployment is validated
Deployment has been validated
```

This is an abbreviated illustrative log; actual line contents and ordering may differ by plugin version and module count. Do not store or share logs if they contain sensitive details; current plugin versions include improvements reducing detailed authentication logging.

## 5. Distinguishing Upload, Validation, and Publish

A common misconception is assuming `mvn deploy` ending with `BUILD SUCCESS` means the artifact has already appeared publicly on Maven Central.

Portal processes deployments through these states:

| State | Meaning |
| --- | --- |
| `PENDING` | Deployment has been received and is awaiting processing. |
| `VALIDATING` | Portal is validating the bundle. |
| `VALIDATED` | Bundle has passed validation. |
| `PUBLISHING` | Portal is pushing artifacts to Maven Central. |
| `PUBLISHED` | Deployment has been successfully published. |
| `FAILED` | Upload, validation, or publishing encountered an error; inspect details. |

In the minimal configuration, `autoPublish` defaults to `false`. The plugin waits until Portal confirms validation succeeded; the deployment then requires an authorized user to enter Portal and select Publish. Therefore, `BUILD SUCCESS` in this mode usually confirms upload and validation succeeded, not that public publishing has completed.

### Manual Publish Mode

Manual configuration suits workflows requiring bundle inspection, metadata confirmation, deployment review, or accountable approval prior to release:

```xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <deploymentName>${project.groupId}:${project.artifactId}:${project.version}</deploymentName>
    <autoPublish>false</autoPublish>
    <waitUntil>validated</waitUntil>
</configuration>
```

After Maven finishes and Portal reports the deployment is validated:

1. Sign in to Central Publisher Portal with an account holding publish rights.
2. Open the Deployments page and select the right deployment name/ID.
3. Inspect the status and bundle details.
4. Select Publish only after the review satisfies requirements.
5. Monitor until `PUBLISHED` status, then verify the public repository.

### Automatic Publish Mode

In CI/CD with an approval gate and controlled release conditions, you can enable:

```xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <deploymentName>${project.groupId}:${project.artifactId}:${project.version}</deploymentName>
    <autoPublish>true</autoPublish>
    <waitUntil>published</waitUntil>
</configuration>
```

`autoPublish=true` allows Portal to publish automatically after the bundle passes validation. `waitUntil=published` instructs the plugin to keep waiting until the deployment is published. The `waitUntil=published` option requires automatic publishing.

Do not enable auto-publish merely to shorten pipeline duration if the team lacks pre-publish checks and proper approval mechanisms. Once a release is published, versions on Maven Central are immutable; mistakes typically require releasing a new version.

## 6. Configuration Options to Understand

| Option | Role | Default value / notes |
| --- | --- | --- |
| `publishingServerId` | Server ID in Maven settings containing the user token. | `central`. |
| `autoPublish` | Auto-publish after validation. | `false`; defaults to requiring manual publish. |
| `waitUntil` | Status the plugin will wait for. | `validated`; values include `uploaded`, `validated`, `published`. |
| `checksums` | Select which checksums the plugin generates. | `all`: MD5, SHA-1, SHA-256, SHA-512; `required`: MD5 and SHA-1; `none`: generate none. |
| `deploymentName` | Display name on the Deployments page. | Defaults to `Deployment`; use a traceable name. |
| `centralBaseUrl` | Base URL for release uploads. | Defaults to `https://central.sonatype.com`. |
| `outputDirectory` | Where the plugin writes the output bundle. | Defaults to `target/central-publishing`. |
| `outputFilename` | Name of the bundle ZIP. | Defaults to `central-bundle.zip`. |
| `stagingDirectory` | Directory where files are staged before packaging. | Defaults to `central-staging`. |
| `waitMaxTime` | Maximum time to wait for status. | Defaults to 1800 seconds; documentation does not allow setting below 1800. |
| `waitPollingInterval` | Interval between status checks. | Defaults to 5 seconds; documentation does not allow below 5. |
| `skipUpload` | Stage and build bundle without uploading. | Useful when manual upload via Portal is needed. |
| `skipPublishing` | Exclude a module's artifacts from the bundle. | Does not create a bundle for the skipped module. |
| `excludeArtifacts` | Exclude components from the bundle by artifactId. | Use intentionally and inspect results. |
| `ignorePublishedComponents` | Skip already-published components in multi-module builds. | Useful when publishing only new/changed modules. |
| `centralSnapshotsUrl` | Snapshot upload destination. | Can fall back to `distributionManagement` when omitted. |

### The Three Wait Levels Are Not Identical

- `waitUntil=uploaded`: waits only for upload completion. Validation failures may not yet appear in Maven output; check Portal.
- `waitUntil=validated`: waits for upload and validation. This is the default.
- `waitUntil=published`: waits for upload, validation, and publish. Requires `autoPublish=true`.

If the pipeline only needs to create a deployment and hand off for review, `validated` is usually appropriate. If the pipeline requires the final publish outcome before marking the job successful, use `autoPublish=true` with `published` after designing proper approvals and release controls.

## 7. The Plugin Generates Checksums, Not Prerequisites

Central Publishing Maven Plugin can generate checksums for files in the bundle. By default `checksums=all` generates MD5, SHA-1, SHA-256, and SHA-512. However, the plugin **does not automatically generate every component required** for a valid bundle.

| Component | Does Central Publishing Plugin generate it automatically? | Responsibility |
| --- | --- | --- |
| Portal-structured bundle ZIP | Yes | Plugin stages and bundles artifacts. |
| Checksums | Yes, per `checksums` configuration. | Plugin generates checksums for bundle files. |
| Main JAR | No | Produced by Maven build/package. |
| Sources JAR | No | Configure Maven Source Plugin or equivalent mechanism. |
| Javadoc JAR | No | Configure Maven Javadoc Plugin and resolve Javadoc build issues. |
| GPG/PGP `.asc` signatures | No | Configure GPG signing plugin / dedicated signing workflow. |
| Required POM fields | Not fully enforced | Release team must verify POM against requirements. |
| Namespace ownership/permissions | No | Portal account and namespace must be verified/authorized. |
| Code and dependency quality | No | Project testing, review, scanning, and consumer verification. |

Never assume `mvn deploy` is a single command that magically turns source into a bundle meeting every Maven Central requirement. If Sources/Javadoc JARs or signatures are missing, Portal may reject the bundle or the publisher will fail distribution requirements.

Plugin-generated checksums do not make checksums equivalent to signatures. Checksums detect files not matching digests; GPG/PGP signatures bind content to a signing key and must be configured separately. See [Requirements](https://central.sonatype.org/publish/requirements/) and [GPG Signatures](https://central.sonatype.org/publish/requirements/gpg/).

## 8. Building the Bundle First for Manual Inspection

You may want to inspect the bundle before sending it to Portal. In that case use `skipUpload`:

```bash
mvn clean deploy -Dcentral.skipUpload=true
```

The plugin still stages artifacts and creates the bundle, then stops before the upload step. Under default settings, the bundle typically resides at:

```text
target/central-publishing/central-bundle.zip
```

You can open the ZIP and inspect:

- GAV paths following Maven Repository Layout.
- POM containing all required metadata and dependencies.
- Main JAR, sources, and Javadoc matching the right version.
- `.asc` signatures present for files requiring signing.
- Checksums generated per configuration.
- Absence of temporary files, logs, out-of-scope artifacts, or credentials.

After review, you can upload the bundle through the Central Publisher Portal UI. `skipUpload` does not skip bundle creation and is not a way to exclude a module from publication.

### Distinguishing skipUpload and skipPublishing

| Configuration | Behavior |
| --- | --- |
| `skipUpload=true` | Still stages and bundles; does not upload. Use when inspecting or uploading manually. |
| `skipPublishing=true` | Module artifacts are excluded immediately from staging/bundle; no bundle is produced for that module. |
| `excludeArtifacts` | Excludes components from the bundle by artifactId. |

In a multi-module project, mistakenly choosing `skipPublishing` when intending to create a bundle for manual upload will cause artifacts to be missing. If you only want to produce the ZIP without sending it to Portal, use `skipUpload`.

## 9. Multi-Module Projects and Already-Published Components

In a multi-module reactor, the plugin can stage multiple components into the same bundle. Clearly determine which modules are being released and which versions already exist on Central.

Useful options:

- `skipPublishing`: exclude a specific module from the bundle.
- `excludeArtifacts`: exclude artifacts by artifactId.
- `ignorePublishedComponents`: skip previously published components, useful when submitting only new or changed modules in a reactor.

Example module layout:

```text
acme-platform/
├── pom.xml
├── acme-api/
├── acme-core/
└── acme-cli/
```

If only `acme-cli` changed, re-submitting the parent and already-released modules can cause the bundle to be rejected due to immutable versions. Exclusion configurations must accurately reflect the release plan. Never use `ignorePublishedComponents` to mask version errors or omit components the new module actually needs; always inspect the bundle ZIP and dependency graph.

## 10. Snapshot Publishing vs. Release Publishing

The plugin supports a dedicated snapshot path via `centralSnapshotsUrl`; if omitted, it can fall back to the project's `distributionManagement` per plugin documentation. This is a workflow dedicated to snapshots, separate from immutable release versions on Maven Central.

Example:

```xml
<configuration>
    <publishingServerId>central</publishingServerId>
    <centralSnapshotsUrl>https://central.sonatype.com/repository/maven-snapshots/</centralSnapshotsUrl>
</configuration>
```

Never use `-SNAPSHOT` as a release version to publish to Maven Central releases. When preparing a release, pin a fixed version, create a bundle with exact coordinates, and verify the corresponding destination path.

## 11. Common Errors When Using the Plugin

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Server credentials not found | `publishingServerId` mismatches `settings.xml` or Maven loaded a different settings file. | Verify server ID and the settings path used by CI. |
| `401 Unauthorized` | Wrong, expired, or revoked user token. | Generate/reset token for the right Portal account; never put tokens in logs. |
| `403 Forbidden` | Account lacks publisher permissions for namespace/GAV. | Verify namespace is Verified and check member permissions. |
| Bundle validation fails | Missing POM metadata, signatures, Sources/Javadoc, or wrong file layout. | Inspect validation details in Portal and review the bundle ZIP. |
| Maven reports BUILD SUCCESS yet artifact is absent from Central | Only upload/validation succeeded; `autoPublish=false` leaves manual publish pending. | Open the deployment in Portal and check status. |
| Pipeline finishes before publish completes | `waitUntil=uploaded` or `validated`. | Use `published` with `autoPublish` if waiting for final state is needed. |
| Bundle missing modules | Misconfigured `skipPublishing` or `excludeArtifacts`. | Open the ZIP and verify staged modules. |
| Bundle contains already-published components | Multi-module build re-submitted immutable versions. | Check `ignorePublishedComponents`, versions, and release plan. |
| Maven 4.x build hits plugin errors | Sonatype documentation currently lists publishing with Maven 4.x as a known issue. | Use a supported Maven version in release workflows and check known issues/release notes before upgrading. |

According to the Sonatype documentation page updated alongside plugin 0.12.0, publishing with Maven 4.x.x remains listed under **Known Issues**. When implementing pipelines, check this section before upgrading Maven; do not assume plugin compatibility merely because Maven 3 builds succeed.

## 12. Example Controlled Release Configuration

The following example selects manual publishing after validation, suited for teams reviewing deployments in Portal:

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
                <deploymentName>${project.groupId}:${project.artifactId}:${project.version}</deploymentName>
                <autoPublish>false</autoPublish>
                <waitUntil>validated</waitUntil>
                <checksums>all</checksums>
                <failOnBuildFailure>true</failOnBuildFailure>
            </configuration>
        </plugin>
    </plugins>
</build>
```

In CI/CD with approval gates, tests, POM verification, signatures, and namespace permissions in place, you can switch to:

```xml
<autoPublish>true</autoPublish>
<waitUntil>published</waitUntil>
```

Never enable automatic publishing before proving the pipeline runs only from approved tags/releases, secrets are protected, and all prerequisites are checked. A single misconfiguration can release the wrong component/version, which cannot be overwritten like ordinary files.

## 13. Practice Exercise: Reading mvn deploy Output

A project `dev.acme:retry-client:1.6.0` configures plugin 0.12.0 with:

```xml
<publishingServerId>central</publishingServerId>
<autoPublish>false</autoPublish>
<waitUntil>validated</waitUntil>
```

The Maven log ends with:

```text
Uploaded bundle successfully, deployment name: dev.acme:retry-client:1.6.0
Deployment will require manual publishing
Waiting until deployment ... is validated
Deployment ... has been validated
BUILD SUCCESS
```

**Questions:**

1. Which tasks did the plugin complete?
2. Is the artifact publicly published yet?
3. Who needs to perform the next step?
4. If you want CI to auto-publish and wait until completion, what configuration changes are needed?
5. If you want to inspect the ZIP before uploading, do you use `skipUpload` or `skipPublishing`?

**Solution Guide:**

1. The plugin staged artifacts, generated checksums, packaged the bundle, uploaded the bundle, and waited for Portal validation.
2. Not yet confirmed published; with `autoPublish=false`, the deployment requires a manual Publish action.
3. A user with publish privileges in Central Portal must review the deployment and confirm Publish.
4. Set `autoPublish=true` and `waitUntil=published`; also ensure CI has appropriate release gates.
5. Use `-Dcentral.skipUpload=true` to generate the ZIP without uploading. `skipPublishing` excludes the module from the bundle.

## 14. Checklist Before and After Running the Plugin

| Stage | Check |
| --- | --- |
| Before build | Namespace Verified; account authorized; release version correct; POM and metadata meet requirements. |
| Before deploy | Sources/Javadoc generated; GPG/PGP signatures complete; resources and artifacts inspected. |
| Maven settings | User token in secret store; server ID matches `publishingServerId`. |
| Plugin config | Version pinned; deploymentName easily traceable; `autoPublish`/`waitUntil` match policy. |
| Bundle | ZIP inspected if needed; no out-of-scope modules/files. |
| After upload | Record deployment ID and check status in Portal. |
| After validation | Publish manually or confirm auto-publish ran. |
| After PUBLISHED | Download POM/JAR from Maven Central, compare version/checksum, and run consumer smoke test. |
| Evidence | Store commit, build logs, deployment ID, status, checksums, and consumer test results. |

The role of `central-publishing-maven-plugin` is to bring Maven build outputs into the Central Publisher Portal workflow: staging artifacts, creating bundles/checksums, authenticating with user tokens, uploading, and tracking status. Bundle quality still depends on prior steps preparing the POM, JAR, Sources/Javadoc, and signatures; publishing decisions depend on manual/automatic configuration and account permissions. Distinguishing these responsibilities lets teams design clear Maven Central pipelines, control deployments, and avoid mistaking an upload for a published release.

## Official Documentation

- [Sonatype – Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/) — plugin configuration, credentials, `mvn deploy` lifecycle, autoPublish, waitUntil, and options.
- [Sonatype – Requirements](https://central.sonatype.org/publish/requirements/) — POM, checksums, signatures, and bundle prerequisites.
- [Sonatype – Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/) — creating user tokens for Maven settings.
- [Sonatype – GPG Signatures](https://central.sonatype.org/publish/requirements/gpg/) — generating GPG/PGP signatures for artifacts.
- [Sonatype – Publisher Portal](https://central.sonatype.org/publish/publish-portal/) — deployment workflow and states in Portal.
