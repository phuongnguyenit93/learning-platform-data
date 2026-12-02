# Publishing by Uploading a Deployment Bundle via the Portal UI

## 1. When should you upload a bundle directly through the Central Publisher Portal?

The Central Publisher Portal allows publishers to upload a pre-built archive containing the components and accompanying files needed to publish to Maven Central. This approach is appropriate when the team:

- Wants to prepare artifacts themselves using Maven, Gradle, or an internal script and then upload the bundle manually.
- Needs to review the deployment and validation results in the UI before deciding to publish.
- Wants to release one or more components in a single upload.
- Is piloting the release workflow or has not yet integrated automated uploads into CI/CD.

The workflow has two distinct stages:

1. **Upload and validation:** select the archive, create a deployment on the Portal, and wait for the system to check it.
2. **Publish:** once the deployment is successfully validated, an authorized person clicks Publish to sync the artifact to Maven Central.

The **Publish Component** button in the upload dialog starts the upload. After validation finishes, the **Publish** button on the validated deployment is the final release action.

~~~mermaid
flowchart TD
    A["Prepare GAV and artifacts"] --> B["Create Maven Repository Layout"]
    B --> C["Add POM, sources/Javadoc,<br/>checksums, and signatures"]
    C --> D["Package ZIP or tar.gz archive"]
    D --> E["Sign in to Central Publisher Portal"]
    E --> F["Publish Component / Upload File"]
    F --> G["Create deployment"]
    G --> H["Portal validation"]
    H --> I{"Validation passed?"}
    I -->|No| J["Read Validation Results,<br/>fix bundle locally"]
    J --> D
    I -->|Yes| K["Review deployment"]
    K --> L["Publish"]
    L --> M["PUBLISHED on Maven Central"]
    M --> N["Re-download and test consumer"]
~~~

The key point is that the Portal accepts a **deployment bundle structured in Maven Repository Layout**, not a standalone JAR file. The publisher must prepare the archive contents before opening the upload UI.

## 2. Prerequisites before uploading

### 2.1. Account and namespace

Before uploading a bundle:

- Have a Central Publisher Portal account and be able to sign in.
- The namespace used in `groupId` is Verified.
- The current account/organization has permission to publish to that namespace.
- The GAV coordinates in the bundle belong to an authorized namespace.
- Finalize the release version; do not use versions ending in `-SNAPSHOT` for Maven Central releases.

For example, namespace `com.example` can contain child groupId `com.example.libs`:

~~~text
Namespace:  com.example
groupId:    com.example.libs
artifactId: slugify-core
version:    1.2.0
GAV:        com.example.libs:slugify-core:1.2.0
~~~

Successfully signing in to the Portal does not automatically grant permission for every namespace. If you do not see the namespace or the deployment is rejected due to permissions, check account, organization, and namespace permissions before rebuilding the bundle.

### 2.2. Preparing complete artifacts and metadata

For a Java library with `jar` packaging, the file set typically includes:

~~~text
slugify-core-1.2.0.pom
slugify-core-1.2.0.jar
slugify-core-1.2.0-sources.jar
slugify-core-1.2.0-javadoc.jar
~~~

The POM must contain the exact GAV and project metadata required by Sonatype:

- `name`, `description`, `url`.
- `licenses`.
- `developers`.
- `scm` (`connection`, `developerConnection`, and URL).
- `packaging` if other than the default `jar`.
- Accurate dependencies and scopes so consumers can resolve transitive dependencies.

For projects with packaging other than `pom`, Sonatype requires corresponding source and Javadoc JARs for each main JAR. A BOM with `pom` packaging does not need source/Javadoc JARs like a normal JAR library, but the BOM's POM must still be signed and have checksums.

### 2.3. Checksums and signatures

Each deployed content file needs corresponding checksums and a signature:

| Content file | Required checksum files | Signature file |
| --- | --- | --- |
| `slugify-core-1.2.0.pom` | `.pom.md5`, `.pom.sha1` | `.pom.asc` |
| `slugify-core-1.2.0.jar` | `.jar.md5`, `.jar.sha1` | `.jar.asc` |
| `slugify-core-1.2.0-sources.jar` | `.sources.jar.md5`, `.sources.jar.sha1` | `.sources.jar.asc` |
| `slugify-core-1.2.0-javadoc.jar` | `.javadoc.jar.md5`, `.javadoc.jar.sha1` | `.javadoc.jar.asc` |

The actual filenames are the full artifact filename plus the suffix. For example:

~~~text
slugify-core-1.2.0.jar
slugify-core-1.2.0.jar.md5
slugify-core-1.2.0.jar.sha1
slugify-core-1.2.0.jar.sha256
slugify-core-1.2.0.jar.sha512
slugify-core-1.2.0.jar.asc
~~~

Sonatype requires `.md5` and `.sha1`; `.sha256` and `.sha512` are supported but optional. All deployed content files must have a corresponding GPG/PGP `.asc` signature. `.asc` files do not need checksums, and checksum files do not need `.asc` signatures.

Checksums do not replace signatures: checksums detect bytes differing from a hash value; signatures allow verifying data with the publisher's public key. The public key's fingerprint must be verified through an independent trusted channel.

## 3. Organizing the deployment bundle in Maven Repository Layout

### 3.1. Converting GAV into a directory path

Maven Repository Layout uses `groupId` with dots replaced by `/`, followed by `artifactId` and `version`.

Example:

~~~text
GAV:
com.example.libs:slugify-core:1.2.0

Path:
com/example/libs/slugify-core/1.2.0/
~~~

A minimal ZIP bundle for this example extracts to:

~~~text
bundle-root/
└── com/
    └── example/
        └── libs/
            └── slugify-core/
                └── 1.2.0/
                    ├── slugify-core-1.2.0.pom
                    ├── slugify-core-1.2.0.pom.asc
                    ├── slugify-core-1.2.0.pom.md5
                    ├── slugify-core-1.2.0.pom.sha1
                    ├── slugify-core-1.2.0.jar
                    ├── slugify-core-1.2.0.jar.asc
                    ├── slugify-core-1.2.0.jar.md5
                    ├── slugify-core-1.2.0.jar.sha1
                    ├── slugify-core-1.2.0-sources.jar
                    ├── slugify-core-1.2.0-sources.jar.asc
                    ├── slugify-core-1.2.0-sources.jar.md5
                    ├── slugify-core-1.2.0-sources.jar.sha1
                    ├── slugify-core-1.2.0-javadoc.jar
                    ├── slugify-core-1.2.0-javadoc.jar.asc
                    ├── slugify-core-1.2.0-javadoc.jar.md5
                    └── slugify-core-1.2.0-javadoc.jar.sha1
~~~

The structure inside the ZIP must start from the `com/` directory per the example, without wrapping an extra outer folder like `bundle-root/com/...` if that breaks the Maven layout root. When opening the archive, the Portal must see the `groupId`/`artifactId`/`version` tree directly.

### 3.2. One bundle can contain multiple components

An archive can contain multiple components or multiple versions, each coordinate having its own path. For example:

~~~text
com/example/libs/slugify-core/1.2.0/...
com/example/libs/slugify-json/1.2.0/...
com/example/platform/logging-api/3.1.0/...
~~~

Each component must still have a complete POM, artifacts, checksums, and signatures as required. Do not mix files from multiple coordinates into the same version directory.

### 3.3. Archive formats and limits

According to Sonatype's current upload guide:

- The Portal supports common archive formats, such as `.zip` and `.tar.gz`.
- Each publishing request uploads only **one archive**.
- One archive can contain multiple components.
- The maximum archive size is **1 GB**.

If upload fails or does not create a deployment, verify the archive is below the limit and can be extracted with local tools. If the file is valid, under 1 GB, and still fails to upload, save screenshots/logs/reproduction steps and contact Central Support.

## 4. Packaging the archive on the local machine

### 4.1. Inspecting the directory tree before archiving

Suppose the staging directory is `bundle-root`, containing `com/` directly at the top level. Check the structure:

~~~powershell
Get-ChildItem -Recurse .\bundle-root
~~~

Verify the files in each version directory:

- Has a POM with accurate coordinates.
- Has main JAR, sources, and Javadoc if required by packaging.
- Has `.md5` and `.sha1` for each content file.
- Has `.asc` for each content file.
- Contains no private keys, passphrases, Portal tokens, temporary files, or unintended artifacts.

### 4.2. Creating a ZIP on Windows PowerShell

From the directory containing `bundle-root`, create a ZIP with the contents inside `bundle-root` as the root:

~~~powershell
Compress-Archive -Path .\bundle-root\* -DestinationPath .\central-bundle.zip -Force
~~~

After creating, inspect the file list:

~~~powershell
tar -tf .\central-bundle.zip
~~~

If the output starts with `com/example/...`, the root structure matches the example. If the output starts with `bundle-root/com/example/...`, recreate the ZIP from the contents inside `bundle-root`.

### 4.3. Creating a ZIP on Linux/macOS

You can use:

~~~bash
cd bundle-root
zip -r ../central-bundle.zip .
cd ..
unzip -l central-bundle.zip
~~~

Do not archive the parent folder instead of its inner contents. Extract the ZIP into an empty test directory and confirm paths start from `groupId`.

### 4.4. Verifying local integrity

Before uploading:

1. Extract the ZIP into a new directory.
2. Compare the extracted file tree against the staging tree.
3. Run checksum verification on the artifacts.
4. Run `gpg --verify` for each artifact and `.asc` pair.
5. Open the packaged POM to confirm post-build metadata.
6. Record the archive name, size, commit/tag, and release version.

Do not modify artifacts after signing and generating checksums. If bytes change, you must regenerate checksums and signatures for that file before re-archiving.

## 5. Uploading a bundle via the Central Publisher Portal UI

### 5.1. Opening the Publish Component dialog

Sign in at [Central Publisher Portal](https://central.sonatype.com/).

You can open the upload dialog from one of these locations:

- In the **Namespaces** tab, select a Verified namespace and click **Publish Component**.
- Click the **Publish** link in the top-right corner.
- Open **Publishing Settings → Deployments**, then click **Publish Component**.

The Portal requires at least one Verified namespace to start publishing from the Namespaces page. If you do not have a namespace yet, complete namespace registration and verification first.

### 5.2. Entering deployment details

In the **Publish Component** dialog:

1. Enter **Deployment Name** to identify this upload.
2. You can name it after the GAV, such as `com.example.libs:slugify-core:1.2.0`.
3. You can enter a longer **Description** to note brief release notes, commit/tag, or deployment purpose.
4. Scroll to the bottom of the dialog to find the **Upload File** button.

Deployment Name helps distinguish uploads on the Deployments page. It does not replace the GAV inside the POM and Maven Repository Layout.

### 5.3. Selecting the archive and starting the upload

1. Click **Upload File**.
2. Select `central-bundle.zip` or the prepared archive on your machine.
3. Confirm the right file is selected and its size is under 1 GB.
4. Click **Publish Component** in the dialog to start uploading.
5. Wait for the Portal to receive the file and create the deployment.

Each upload accepts one archive. If you need to release multiple components together, place their coordinates in the same archive following Maven Repository Layout.

~~~mermaid
sequenceDiagram
    participant U as Publisher
    participant UI as Central Portal UI
    participant V as Validation Service
    participant C as Maven Central
    U->>UI: Open Publish Component
    U->>UI: Enter Deployment Name / Description
    U->>UI: Upload ZIP or tar.gz
    UI->>V: Create deployment
    V-->>UI: Deployment ID and status
    UI-->>U: Display deployment card
    U->>UI: Refresh / inspect Validation Results
    V-->>UI: VALIDATED or FAILED
    alt Validation succeeded
        U->>UI: Click Publish
        UI->>C: Sync component
        C-->>UI: PUBLISHED
    else Validation failed
        U->>UI: Read errors, fix local bundle
        U->>UI: Create new deployment
    end
~~~

## 6. Monitoring validation on the Deployments page

### 6.1. Deployment card and the Refresh button

After the upload is accepted, the Portal creates a deployment and starts validation. On the **Deployments** page, find the newly created deployment by name or upload time.

- Click **Refresh** to load the latest status.
- Observe the deployment status.
- Open the **Validation Results** column on the right side of the deployment card if there are errors.
- Wait for validation to complete before deciding to publish.

According to the Portal guide, validation typically takes no more than a few minutes, though actual duration depends on bundle size and service load. Do not treat the browser reporting upload completion as proof that validation succeeded.

### 6.2. Understanding deployment states

States in the Portal Publisher documentation have the following meanings:

| State | Meaning | Next step |
| --- | --- | --- |
| `PENDING` | Bundle uploaded and waiting for validation processing | Wait and refresh |
| `VALIDATING` | Validation service is checking components | Wait for results |
| `VALIDATED` | Bundle passed validation, waiting for user to publish manually | Review then click Publish |
| `PUBLISHING` | Portal is syncing artifacts to Maven Central | Wait for completion |
| `PUBLISHED` | Artifact has been published successfully | Verify repository and consumer |
| `FAILED` | Upload/validation/publish encountered errors | View error details and resolve |

The UI may display statuses with different labels or messages depending on the Portal version. The state's meaning is what to monitor; if unsure, open deployment details or current status documentation.

### 6.3. Reading Validation Results

If the status is `FAILED`, open **Validation Results** and classify the error:

| Error category | Example | Remediation |
| --- | --- | --- |
| Layout | Missing `groupId` directory or wrong `artifactId`/`version` path | Fix Maven Repository Layout directory tree |
| POM | Missing name, description, URL, license, developer, or SCM | Fix source POM and rebuild |
| Sources/Javadoc | Missing sources/Javadoc JAR for `jar` packaging | Configure plugins to generate and attach both JARs |
| Checksum | Missing `.md5`/`.sha1` or mismatched hash | Generate checksums from exact final bytes |
| Signature | Missing `.asc` or invalid signature | Re-sign each content file and verify |
| Namespace/coordinates | `groupId` outside verified namespace | Check namespace and GAV |
| Archive | Corrupted ZIP, wrong root, or exceeds limit | Create a new archive and test local extraction |

After fixing, rebuild the affected files, generate new checksums/signatures, and compress into a new archive. On the Portal, click **Publish Component** to create a new deployment and upload the fixed bundle. Do not expect a FAILED deployment to replace its contents via another upload.

## 7. Publishing a validated deployment

### 7.1. Reviewing before clicking Publish

When the deployment transitions to `VALIDATED` with no remaining errors:

- Confirm Deployment Name and description match the release.
- Review the GAV and component list in the deployment.
- Check that the version is the intended release, not a mistaken candidate or test build.
- Confirm the release approver has reviewed validation results.
- Ensure this is the deployment intended for public release.

If the deployment is wrong or you do not want to proceed, use the **Drop** action if shown by the Portal for unpublished deployments. This action removes the pending deployment; it is not a mechanism to delete a publicly released version.

### 7.2. Clicking Publish

On the validated deployment card:

1. Click **Publish**.
2. Confirm if the Portal displays a confirmation dialog.
3. Monitor the `PUBLISHING` state.
4. Wait for it to transition to `PUBLISHED`.

The Publish action syncs the component to Maven Central. If the state transitions to FAILED, read the error message instead of blindly re-uploading the same archive.

**Once published, components on Maven Central are immutable:** you cannot change bytes, edit metadata, or delete a published version through normal workflows. If there is a bug in the release, create a new version, such as `1.2.1`, and instruct consumers to upgrade.

## 8. Post-publish verification

### 8.1. Downloading artifacts from the repository

After the Portal reports `PUBLISHED`, check the POM/JAR along the Maven Repository Layout path.

For GAV `com.example.libs:slugify-core:1.2.0`, the corresponding repository path is:

~~~text
https://repo1.maven.org/maven2/com/example/libs/slugify-core/1.2.0/
~~~

You can check the POM in a browser or via command:

~~~bash
curl -fI https://repo1.maven.org/maven2/com/example/libs/slugify-core/1.2.0/slugify-core-1.2.0.pom
~~~

The GAV example here is illustrative only. Replace it with the actual published coordinates.

### 8.2. Testing an independent consumer

Create a small Maven or Gradle project in another directory, declare the release GAV, and run the build from a clean cache or fresh CI environment.

Maven:

~~~xml
<dependency>
  <groupId>com.example.libs</groupId>
  <artifactId>slugify-core</artifactId>
  <version>1.2.0</version>
</dependency>
~~~

Gradle:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.libs:slugify-core:1.2.0")
}
~~~

The consumer test must compile and invoke the public API at runtime. For libraries with transitive dependencies, verify those also resolve from the public repository.

### 8.3. Distinguishing successful publish from search indexing

The Portal reporting `PUBLISHED` is proof that the deployment was synced to Central. Search results on Central Search may appear later because the index updates separately.

If not yet found immediately in the Search UI:

- Check the POM/JAR directly via the repository path.
- Try resolving the dependency with Maven/Gradle.
- Wait for the index to update and search again.
- If the repository path is also inaccessible after a reasonable period, save the deployment ID and contact Central Support.

Do not conclude the release failed simply because Search results do not appear instantaneously.

## 9. Common errors when uploading via the Portal UI

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Publish Component not visible | No Verified namespace yet or in wrong Portal section | Check Namespaces, account permissions, and Deployments tab |
| Upload finished but no deployment appears | Corrupted archive, over 1 GB, or upload error | Extract locally, check size, save logs/screenshots |
| Portal reports invalid Maven layout | ZIP has extra outer folder or wrong `groupId` path | Open ZIP and ensure root starts from `groupId` |
| One component in bundle fails | One coordinate has invalid POM/artifact/checksum/signature | Check Validation Results by component and version |
| Missing checksum | Missing `.md5` or `.sha1` for a content file | Generate checksums from exact final bytes |
| Missing signature | Missing `.asc` for POM/JAR/attached artifact | Sign each file and package a new bundle |
| POM rejected | Missing required metadata or wrong GAV | Fix source POM; do not edit already signed files inside ZIP |
| Invalid namespace | `groupId` outside namespace or account lacks permission | Verify namespace/organization permissions |
| Deployment stays VALIDATING | Validation not yet finished or service processing | Click Refresh, wait longer, and check Central Status if prolonged |
| Deployment FAILED | Validation detected errors | Read Validation Results, fix locally, and upload a new deployment |
| No Publish button | Deployment not yet VALIDATED, already FAILED, or already PUBLISHED | Check status and deployment details |
| Portal reports PUBLISHED but Search does not show it | Search index not yet updated | Check direct repository path and test consumer |
| Re-uploaded but still seeing old errors | Viewing old deployment or uploaded wrong archive | Compare Deployment Name, timestamp, and create new deployment |
| Release already public yet bug discovered | Public artifacts are immutable | Release a new version and provide upgrade instructions |

## 10. Checklist before uploading a bundle

### Release preparation

- [ ] Namespace is Verified and account has publish permission.
- [ ] GAV is accurate; version does not end with `-SNAPSHOT`.
- [ ] POM has complete required metadata and accurate dependencies.
- [ ] Main JAR built from tested commit/tag.
- [ ] Sources/Javadoc JARs present if required by packaging.
- [ ] Each content file has valid `.md5` and `.sha1`.
- [ ] Each content file has a corresponding `.asc` signature.
- [ ] Checksums and signatures generated after artifact contents are finalized.

### Bundle

- [ ] ZIP/tar.gz extracts cleanly.
- [ ] Archive root follows Maven Repository Layout with no extra outer folder.
- [ ] Each component has its own `groupId`/`artifactId`/`version` directory.
- [ ] No secrets, tokens, private keys, or temporary build files.
- [ ] Archive is under 1 GB.
- [ ] Extracted to test and compared against staging.

### Portal and publish

- [ ] Deployment Name accurately describes GAV/release.
- [ ] Uploaded the verified archive.
- [ ] Monitored validation with Refresh.
- [ ] Validation Results have zero errors.
- [ ] Reviewed deployment before clicking Publish.
- [ ] Final state is `PUBLISHED`.
- [ ] Verified POM/JAR on repository and tested Maven/Gradle consumer.

## 11. Hands-on exercises

1. Create a ZIP bundle for a hypothetical component with GAV `com.example.libs:demo-api:1.0.0`. Convert `groupId` into a Maven Repository Layout directory path.
2. List the files required in the version directory: POM, JAR, sources, Javadoc, checksums, and signatures. Mark which files need `.asc` and which need `.md5` and `.sha1`.
3. Create a ZIP with an incorrect outer wrapper folder, list the archive contents, and explain why the Portal might fail to find the Maven layout.
4. Upload a test bundle on the Central Publisher Portal. Record the Deployment Name, upload timestamp, and deployment state.
5. Create a candidate missing sources or signatures in a test environment, observe Validation Results, and explain how to fix the bundle.
6. For a `VALIDATED` deployment, describe the review steps before clicking Publish.
7. After publishing a test component, create Maven and Gradle consumers to verify dependency resolution, compilation, and runtime.
8. Explain why a `PUBLISHED` deployment that does not immediately appear in Central Search can still have synced successfully.

## 12. Self-assessment questions

1. Which file type does the Central Publisher Portal accept when publishing via the UI? Why should you not upload a standalone JAR?
2. For GAV `org.example:sample:2.0.0`, how is the Maven Repository Layout path constructed?
3. Can one archive contain multiple components? How many archives can each publishing request upload, and what is the size limit?
4. Which components must be prepared before uploading: POM, sources/Javadoc, checksums, or signatures?
5. How does the Publish Component button in the upload dialog differ from the Publish button on a validated deployment?
6. What information does Validation Results provide when a deployment is FAILED?
7. Why must a new deployment be created after fixing the bundle?
8. How does `PUBLISHED` differ from `VALIDATED`?
9. If a release is already public and has a bug, why must a new version be released?
10. How do you verify an artifact is downloadable even when Central Search has not updated yet?

## References

- Sonatype — [Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): Publish Component UI, Deployment Name, Upload File, archive formats, Maven Repository Layout, and 1 GB limit.
- Sonatype — [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, Refresh, Validation Results, Publish/Drop, and release flow.
- Sonatype — [Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/): definitions of deployment states such as PENDING, VALIDATING, VALIDATED, PUBLISHING, PUBLISHED, and FAILED.
- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): sources/Javadoc, checksums, GPG/PGP signatures, and POM metadata.
- Sonatype — [Maven Central Publishing Limits](https://central.sonatype.org/publish/publishing-limits/): current publishing limits.
- Sonatype — [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): generating tokens for automated upload workflows if integrating CI later.
- Apache Maven — [Maven Repository Layout](https://maven.apache.org/repositories/layout.html): rules for converting GAV coordinates into repository directory structures.
- Sonatype — [Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): immutability policy for published artifacts.
