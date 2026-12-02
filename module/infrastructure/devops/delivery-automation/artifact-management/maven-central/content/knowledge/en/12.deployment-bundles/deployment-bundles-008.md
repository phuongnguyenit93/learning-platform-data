# Verifying Format and Size Limits Before Uploading

## 1. Why Must a Bundle Be Checked Before Upload?

When releasing a JVM library to Maven Central via **Central Publisher Portal**, the publisher submits a deployment bundle for the Portal to inspect. A bundle is an archive containing components and accompanying files arranged in **Maven Repository Layout**. The Portal does not accept an arbitrary build directory and guess which files to publish.

Before uploading, three questions must be answered:

1. **Is the archive format supported by the Portal?** Current upload documentation cites common formats such as ZIP and TAR.GZ.
2. **Is the archive size within limits?** The Portal allows uploading archives up to 1 GB; if an upload fails, Sonatype instructs checking whether the archive is smaller than 1 GB and can be extracted with local tools.
3. **Do the internal contents have the right structure and all required files?** A small, properly formatted archive can still be rejected by validation due to wrong GAV paths, missing POMs, signatures, checksums, sources, or Javadoc.

These limits are part of a JVM library release process with clear provenance: GAV identification, namespace verification, POM preparation, artifact signing, packaging, and release verification.

### Learning Objectives

After this lesson, learners can:

1. Recognize archive formats supported by Central Publisher Portal.
2. Apply the 1 GB upload size limit and distinguish it from monthly publishing quotas.
3. Verify archive size, extractability, and structure before uploading.
4. Reduce size and file count without omitting required components.
5. Analyze failures caused by format, size, multipart requests, or bundle contents.
6. Determine when to optimize a bundle, split a release into independent deployments, or contact Central Support.

## 2. Supported Archive Formats

Central Publisher Portal supports **common archive formats**, for example:

| Format | Common filename | Notes |
| --- | --- | --- |
| ZIP | `telemetry-release-1.5.0.zip` | Common in Portal guides and API examples |
| TAR.GZ | `telemetry-release-1.5.0.tar.gz` | Gzip-compressed TAR archive |

Sonatype documentation cites common formats such as `zip` and `tar.gz`. Do not assume every compression format is accepted. If another format is not listed in current documentation, confirm with Sonatype before building pipelines dependent on it.

### One Archive per Upload Request

Each publishing upload request sends **one archive**. For the Portal UI, documentation describes selecting a single upload file per publishing request. That archive can contain **multiple components/GAVs**.

For example, a release comprising a core library, exporter, and BOM can place all three components inside the same archive:

~~~text
telemetry-suite-1.5.0.zip
└── com/example/
    ├── telemetry-core/1.5.0/...
    ├── telemetry-exporter/1.5.0/...
    └── telemetry-bom/1.5.0/...
~~~

There is no need to issue a separate request for each JAR when they belong to the same bundle. Organize components under their exact GAV directories inside the archive.

### Do Not Upload a Single Standalone JAR Directly

A JAR is a distributed artifact; Portal uploads follow the bundle workflow. For example, selecting only `telemetry-core-1.5.0.jar` cannot substitute for an archive containing Maven repository structure along with the POM, required signatures, and checksums.

## 3. Archive Size Limit: Maximum 1 GB

Sonatype's upload documentation currently states explicitly: **uploaded archives may be up to 1 GB in size**. When an upload fails or the Portal does not create a deployment, the first check is ensuring the file is smaller than 1 GB and extractable using local archive tools.

To reduce the risk of boundary failures, pipelines should set an internal threshold lower than the published limit rather than generating archives right up against 1 GB. A safety margin guards against measurement rounding, component growth across builds, and unit display differences.

### Distinguishing Archive Size from Component File Size

- **Archive size** is the size of the ZIP or TAR.GZ file sent in the upload request.
- **Component size** is the size of each JAR, POM, sources, Javadoc, and related file after extraction.
- **Extracted size** is the total size of files inside the archive once unpacked.

The 1 GB limit is stated by upload documentation for the **uploaded archive**. Do not invent a separate per-JAR limit or a different unpacked-size threshold unless documentation states one. The bundle must still be extractable and meet content requirements.

### Size Assessment Example

Suppose the staging directory contains:

| Component | Post-build size (illustrative) |
| --- | ---: |
| Main JAR | 85 MB |
| Sources JAR | 40 MB |
| Javadoc JAR | 65 MB |
| POM, signatures, and checksums | 2 MB |
| Total files before compression | 192 MB |

The final ZIP size may be smaller than the sum above due to compression, yet the reduction depends on content. JARs are already ZIP archives; re-compressing them may yield little reduction. Always measure the **final archive file**, rather than relying on estimated sums or expected compression ratios.

## 4. Do Not Confuse the Single-Upload Limit with Monthly Publishing Quotas

Maven Central tracks publishing metrics at the **organization level**. The Publishing Limits documentation identifies three primary metrics:

- **File count:** total number of published files.
- **Release size:** total size of releases.
- **Release count:** number of published releases.

These metrics are calculated on a monthly cycle and can span multiple namespaces under the same organization. Current thresholds may be adjusted; **Usage Center is where you look up figures, alerts, and thresholds currently applied to your organization**.

| Limit | Scope | Question to answer |
| --- | --- | --- |
| Archive max 1 GB | One archive file in one publishing request | Is this ZIP/TAR.GZ file small enough to upload? |
| File count | Organization publishing activity for the month | Is total published file count approaching the threshold? |
| Release size | Total release size for the organization for the month | How much total size do published releases occupy? |
| Release count | Number of releases for the organization for the month | Is release frequency exceeding the threshold? |

Thus, a 100 MB archive can upload fine in isolation while still contributing toward monthly release size. Conversely, an organization with plenty of monthly quota remaining still cannot upload an archive exceeding the 1 GB limit.

Do not treat percentile tables in limits documentation as fixed quotas for every account. Open your organization's **Usage Center** to check actual thresholds and usage. Policies for commercial-grade artifacts are also a separate condition and must not be inferred from the archive size limit.

## 5. What Must the Archive Contain After Extraction?

Meeting format and size rules is only the first step. Archive contents must follow Maven repository layout.

Example GAV:

~~~text
groupId    = com.example
artifactId = telemetry-core
version    = 1.5.0
~~~

Version directory path:

~~~text
com/example/telemetry-core/1.5.0/
~~~

An abbreviated structure:

~~~text
telemetry-release-1.5.0.zip
└── com/
    └── example/
        └── telemetry-core/
            └── 1.5.0/
                ├── telemetry-core-1.5.0.pom
                ├── telemetry-core-1.5.0.pom.asc
                ├── telemetry-core-1.5.0.pom.md5
                ├── telemetry-core-1.5.0.pom.sha1
                ├── telemetry-core-1.5.0.jar
                ├── telemetry-core-1.5.0.jar.asc
                ├── telemetry-core-1.5.0.jar.md5
                ├── telemetry-core-1.5.0.jar.sha1
                ├── telemetry-core-1.5.0-sources.jar
                ├── telemetry-core-1.5.0-sources.jar.asc
                ├── telemetry-core-1.5.0-javadoc.jar
                └── telemetry-core-1.5.0-javadoc.jar.asc
~~~

This is an illustrative example, not a complete list of every checksum. Checksum files must exist for every deployed file; signatures must match exact files.

### Components to Remember

| File | Role |
| --- | --- |
| `.pom` | GAV, dependencies, and project metadata |
| `.jar` | Main artifact containing classes/resources |
| `-sources.jar` | Source code for IDE and user lookup |
| `-javadoc.jar` | API documentation |
| `.asc` | Detached OpenPGP/PGP signature of the corresponding file |
| `.md5`, `.sha1` | Required checksums per current requirements |
| `.sha256`, `.sha512` | Supported checksums, optional per the Requirements page |

For projects with `pom` packaging, sources/Javadoc JAR requirements apply differently than for projects with packaging other than `pom`. Check the component type and current requirements; do not arbitrarily create empty JARs.

## 6. Optimizing a Bundle Without Omitting Required Files

When an archive approaches or exceeds 1 GB, inspect its components before altering structure:

1. Remove build directories, caches, logs, test reports, temporary files, and source archives outside Maven repository layout.
2. Include only the GAVs and classifiers genuinely needed for release in the bundle.
3. Keep the POM, JAR, sources/Javadoc, and required signature/checksum files per component type.
4. Do not package multiple builds or old versions of the same component in a single release.
5. Do not add duplicate binary files merely as backups.
6. Check that Javadoc and sources JARs are generated cleanly, avoiding accidentally packaging raw source directories or unpacked HTML docs.
7. When there are multiple modules, determine which modules belong to the same release and which can be released independently.

### Do Not Strip Verification Files to Reduce Size

Never reduce size by deleting `.asc`, `.md5`, or `.sha1` files. These files provide authentication and integrity per Portal requirements. Also never omit sources/Javadoc for components required to supply them just to shrink the ZIP.

The current Requirements document specifies:

- Every deployed file must have valid checksums; `.md5` and `.sha1` are required.
- Every deployed file must have a corresponding GPG/PGP signature.
- `.asc` files do not need checksums; checksum files do not need `.asc` signatures.
- Components with packaging other than `pom` must provide corresponding sources and Javadoc JARs.

Therefore, optimization should focus on out-of-scope files, redundant components, and how releases are organized.

## 7. Measuring Size and Inspecting the Archive on a Developer Machine

Run checks after the bundle has been completely created.

### On Windows PowerShell

Check file size:

~~~powershell
$bundle = Get-Item -LiteralPath ".\telemetry-release-1.5.0.zip"
$bundle | Select-Object Name, Length
~~~

The `Length` field is in bytes. You can compare it against an internal threshold set below 1 GB:

~~~powershell
$maxBytes = 900MB
if ($bundle.Length -ge $maxBytes) {
    throw "Bundle is at or above the internal upload threshold."
}
~~~

`900MB` here is an illustrative internal threshold in PowerShell size units, set below the published limit to leave headroom. Organizations may choose a different safety threshold; do not interpret this as an official limit set by Sonatype.

Inspect ZIP:

~~~powershell
tar -tf .\telemetry-release-1.5.0.zip
~~~

On Windows with modern built-in `tar.exe`, the command above can list ZIP archives. If your local `tar` tool does not support ZIP, use `7z l` or an archive tool approved by your organization.

### On Linux/macOS

Check size:

~~~bash
ls -lh telemetry-release-1.5.0.zip
wc -c < telemetry-release-1.5.0.zip
~~~

Verify ZIP integrity:

~~~bash
unzip -t telemetry-release-1.5.0.zip
unzip -l telemetry-release-1.5.0.zip
~~~

For TAR.GZ:

~~~bash
gzip -t telemetry-release-1.5.0.tar.gz
tar -tzf telemetry-release-1.5.0.tar.gz
~~~

Archive verification commands detect corrupted or unreadable compressed files before sending them over the network. Listing output also confirms the `groupId` path sits at the archive root.

## 8. Checking Paths and Filenames Inside the Archive

An archive can be smaller than 1 GB and extract cleanly yet still be rejected due to invalid structure.

### Avoiding Wrapper Directories

Right:

~~~text
telemetry-release.zip
└── com/
    └── example/
        └── telemetry-core/
            └── 1.5.0/
                └── telemetry-core-1.5.0.pom
~~~

Wrong:

~~~text
telemetry-release.zip
└── release-output/
    └── com/
        └── example/
            └── telemetry-core/
                └── 1.5.0/
                    └── telemetry-core-1.5.0.pom
~~~

In the wrong case, the Portal may fail to locate the repository layout directly from the archive root. When creating a ZIP, compress the **contents** of the staging directory, not the parent folder itself.

### Checking GAV and Classifiers

Filenames must match:

~~~text
artifactId-version[-classifier].extension
~~~

Example:

~~~text
telemetry-core-1.5.0.pom
telemetry-core-1.5.0.jar
telemetry-core-1.5.0-sources.jar
telemetry-core-1.5.0-javadoc.jar
~~~

Compare filenames against the version directory and coordinates in the POM. Do not place a `1.4.0` JAR inside a `1.5.0` directory or sign a file and then rename/recreate its contents.

## 9. Uploading via the UI and Publisher API

### Central Publisher Portal UI

Once the namespace is verified:

1. Open Central Publisher Portal and go to the Publish/Deployments area.
2. Select **Publish Component**.
3. Enter a Deployment Name to identify the submission; you can use the GAV or release name.
4. Select the verified archive file.
5. Start the upload and monitor the created deployment.

The deployment name only identifies the submission; it does not replace GAV in the POM and Maven repository layout paths.

### Publisher API

The Publisher API accepts a `POST` request to:

~~~text
https://central.sonatype.com/api/v1/publisher/upload
~~~

The request uses `multipart/form-data` with **one part**:

- Part name: `bundle`.
- Part content type: `application/octet-stream`.
- Explicit filename provided.
- Part body is the deployment bundle archive.

Example:

~~~bash
curl --request POST \
  --header "Authorization: Bearer <BASE64_USERNAME_COLON_PASSWORD>" \
  --form "bundle=@telemetry-release-1.5.0.zip" \
  "https://central.sonatype.com/api/v1/publisher/upload"
~~~

The illustrative header uses a Portal user token; never put real tokens in scripts or logs. The API has optional parameters to set deployment name and publishing type. Whether using the UI or API, archive limits and content requirements must still be met.

### One Request Does Not Mean Only One Component

The `bundle` part is an archive. Inside the archive there can be multiple components, each with its own GAV and paths. Do not send individual JARs, POMs, and signatures as separate multipart parts in place of a bundle.

## 10. When a Bundle Exceeds 1 GB or Upload Fails

Follow in order:

1. **Re-measure the final archive file.** Do not use the pre-compression staging directory size.
2. **Check the format.** Use an appropriate tool to list and test-extract.
3. **Check root layout.** Ensure the `groupId` path sits directly under the archive root.
4. **Remove out-of-scope files.** Delete logs, caches, backups, leftover build files, and modules outside the release.
5. **Check component count and classifiers.** Keep only artifacts needing publication; do not drop required files.
6. **Build a new archive and re-run checks.** Signatures and checksums must match the final file contents.
7. **Retry the upload.** Record timestamp, deployment name, result, and error messages.

If the archive is valid and under the limit yet still fails to upload or fails to create a deployment, Sonatype documentation advises contacting **Central Support** at `central-support@sonatype.com` and providing supporting information such as screenshots, logs, and reproduction steps.

### Should a Bundle Be Split into Multiple Uploads?

Split only when component groups can be released independently and the team has clearly mapped dependency ordering. Each uploaded archive creates a separate deployment; therefore partial states can occur if one deployment publishes successfully while another fails.

If modules depend on one another or must be consumed as a synchronized release, prefer keeping them in the same bundle if size permits. If the limit is still exceeded, plan releases in dependency order, verify parents/BOMs, and test consumers after each deployment. Do not split archives arbitrarily just to squeeze under the size limit.

## 11. Monthly Publishing Limits and How to Monitor Them

In addition to single-archive size, organizations must monitor monthly publishing volume. Central Publisher Portal provides **Usage Center** to view organization and namespace activity:

~~~text
https://central.sonatype.com/publishing/usage
~~~

Primary metrics include:

- Total published files.
- Total release size.
- Total releases.

Thresholds and usage levels may change per Sonatype policy. Usage Center is the authoritative place to check current figures; do not copy a number from an old article as a fixed quota for every organization.

### Reducing Usage While Maintaining Release Quality

When an organization approaches a threshold, check which metric is growing:

| Increasing metric | Actions to consider |
| --- | --- |
| File count | Remove unnecessary secondary artifacts, avoid publishing duplicate copies, review module/classifier counts |
| Release size | Reduce out-of-scope files, optimize sources/Javadoc sensibly, remove redundant contents |
| Release count | Batch changes on an appropriate release schedule, avoid publishing versions merely for experimentation |

Never omit POMs, signatures, checksums, or required sources/Javadoc to lower file counts. Do not use Maven Central to store snapshot builds or internal non-release files.

## 12. Troubleshooting by Symptom

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Portal reports unsupported format | Archive uses unsupported extension or format | Use common formats like ZIP/TAR.GZ per documentation |
| Upload fails before deployment ID exists | File exceeds 1 GB, malformed request, or unreadable archive | Measure archive size and test extractability |
| Archive uploads yet validation fails | Internal contents have wrong layout or missing files | Read Validation Results and compare with Maven repository layout |
| Portal cannot find component | Outer wrapper folder exists or wrong GAV path | List ZIP and verify `groupId/artifactId/version` |
| Missing sources/Javadoc | Corresponding artifacts not generated | Check classifier files and packaging |
| Invalid signature or checksum | File altered after signing/hashing or secondary file mismatched | Regenerate signatures/checksums after artifacts are finalized |
| API upload reports request error | Wrong multipart part name or missing filename/content type | Ensure part is named `bundle`, `application/octet-stream`, with clear filename |
| Upload under 1 GB still fails | Network, Portal, request, or archive error | Inspect logs, test local extraction; contact Central Support if reproducible |
| Uploaded yet public release not visible | Deployment has not finished validation/publishing | Track deployment status until `PUBLISHED` |
| Individual archive valid yet organization receives usage warning | Monthly quota at organization level | Check Usage Center and which metric is approaching threshold |

## 13. Self-Check Exercises

**Question 1.** Which common archive formats does the upload documentation cite as examples supported by the Portal?

*Answer:* ZIP and TAR.GZ.

**Question 2.** Can a single publishing request submit multiple JAR files as separate multipart parts?

*Answer:* No. A request submits one bundle archive; that archive can contain multiple components/GAVs.

**Question 3.** What archive size limit is published in Sonatype's documentation?

*Answer:* Maximum 1 GB for uploaded archives. Leave a safety buffer below this threshold and inspect the final compressed file.

**Question 4.** A 200 MB ZIP extracts cleanly yet the Portal cannot find the POM. What should you check?

*Answer:* Check whether the archive root has the `groupId` directory at the top level or is wrapped in a project directory; verify GAV paths and POM filename.

**Question 5.** An organization has remaining monthly publishing quota; can it upload a 1.2 GB archive?

*Answer:* No. Monthly quotas and the per-request archive limit are two separate limits.

**Question 6.** Can `.asc` and `.sha1` files be omitted to reduce bundle size?

*Answer:* No. Signatures and checksums are required components per current rules; optimize out unnecessary files instead of dropping verification controls.

**Question 7.** An archive is under 1 GB, properly formatted, and extractable, yet upload still fails to create a deployment. What should you do?

*Answer:* Check the request, logs, and reproduction steps; if a valid archive still fails, contact Central Support and provide screenshots/logs/steps.

### Comprehensive Practice Exercise

A release has three components `telemetry-core`, `telemetry-exporter`, and `telemetry-bom`. Prepare a bundle and fill in a preflight table:

| Check | Result to record |
| --- | --- |
| Archive format | ZIP or TAR.GZ |
| Archive size | Byte count and confirmation under 1 GB |
| Extractability | Check command and result |
| Root layout | `groupId` path at root |
| GAV | Three coordinates match POM and directories |
| Required files | POM, appropriate artifacts, sources/Javadoc, signatures, checksums |
| Secrets | No tokens, private keys, or settings containing credentials |
| Upload | One archive in one request |
| Deployment | Record deployment ID and validation state |
| Publish | Confirm final state and run consumer tests |

## 14. Official References

- Sonatype Central — Publishing by Uploading a Bundle: https://central.sonatype.org/publish/publish-portal-upload/
- Sonatype Central — Publishing Requirements: https://central.sonatype.org/publish/requirements/
- Sonatype Central — Portal Publisher API: https://central.sonatype.org/publish/publish-portal-api/
- Sonatype Central — Maven Central Publishing Limits: https://central.sonatype.org/publish/maven-central-publishing-limits/
- Sonatype Central — Usage Center: https://central.sonatype.org/publish/publish-portal-usage-center/
- Apache Maven — Maven Repository Layout: https://maven.apache.org/repositories/layout.html

**Key takeaway:** Before uploading, confirm the archive uses a common format supported by the Portal, is at most 1 GB in size, is extractable, and follows Maven repository layout. One request submits one archive, yet the archive can contain multiple components. The archive limit is a per-upload limit; file count, release size, and release count are monthly publishing metrics at the organization level. Check both sets of limits while keeping all required POMs, artifacts, sources/Javadoc, signatures, and checksums intact.
