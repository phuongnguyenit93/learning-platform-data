# Detecting Missing Signatures, Wrong Checksums, and Unexpected Files

## 1. Why Must a Deployment Bundle Be Inspected Before Upload?

A JVM library release typically comprises multiple files: main JAR, POM, sources JAR, Javadoc JAR, OpenPGP signatures, and checksums. These files must match one another and sit in the right locations per Maven Repository Layout. Even a missing POM signature, a checksum mismatched against the JAR, or a temporary build file accidentally included in the ZIP can cause Central Portal to reject the deployment or publish unintended contents.

Within the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, a deployment bundle is the package containing one or more components along with metadata and verification files for submission to Central Publisher Portal. This lesson focuses on pre-upload bundle review: detecting **missing signatures**, **wrong or missing checksums**, and **unexpected files**.

After this lesson, you will be able to:

- Identify the required file set for a standard Maven component and distinguish exceptions for `pom`-packaged artifacts.
- Match each artifact/POM against its corresponding `.asc` signature and checksum sidecars.
- Recompute checksums to detect files altered or corrupted during packaging.
- Verify signatures against exact files and compare the release key's fingerprint.
- Inspect ZIP/TAR structure and GAV paths, and spot extra, duplicate, or temporary build files.
- Use Central Portal logs and validation results to pinpoint root causes, fix the bundle, and re-run checks.

## 2. What Does a Deployment Bundle Contain?

A deployment bundle is an archive containing files structured in Maven repository layout. For illustrative coordinates:

```text
groupId:    com.example.platform
artifactId: report-core
version:    1.2.0
packaging:  jar
```

paths inside the archive start from the namespace where dots in `groupId` become directories:

```text
com/example/platform/report-core/1.2.0/
```

Example directory tree of a JAR release:

```text
com/
└── example/
    └── platform/
        └── report-core/
            └── 1.2.0/
                ├── report-core-1.2.0.pom
                ├── report-core-1.2.0.pom.asc
                ├── report-core-1.2.0.pom.md5
                ├── report-core-1.2.0.pom.sha1
                ├── report-core-1.2.0.jar
                ├── report-core-1.2.0.jar.asc
                ├── report-core-1.2.0.jar.md5
                ├── report-core-1.2.0.jar.sha1
                ├── report-core-1.2.0-sources.jar
                ├── report-core-1.2.0-sources.jar.asc
                ├── report-core-1.2.0-sources.jar.md5
                ├── report-core-1.2.0-sources.jar.sha1
                ├── report-core-1.2.0-javadoc.jar
                ├── report-core-1.2.0-javadoc.jar.asc
                ├── report-core-1.2.0-javadoc.jar.md5
                └── report-core-1.2.0-javadoc.jar.sha1
```

This is an example structure, not the sole list for every project. There may be extra classifiers or multiple components in the same archive; each additional artifact must have required sidecars and genuinely belong to the release.

### 2.1. Distinguishing Artifacts, Signatures, and Checksums

| Group | Examples | Meaning |
| --- | --- | --- |
| Artifacts and metadata | `.jar`, `.pom`, `-sources.jar`, `-javadoc.jar` | Actual distributed content or metadata describing the component |
| Signatures | `.jar.asc`, `.pom.asc` | OpenPGP signature of the exact file preceding the `.asc` suffix |
| Checksums | `.jar.md5`, `.jar.sha1`, `.jar.sha256`, `.jar.sha512` | Hash values for comparing bytes of the original file |

A signature or checksum sidecar is not an independent JAR. For example, `report-core-1.2.0.jar.asc` signs `report-core-1.2.0.jar`; it does not sign the POM or sources JAR.

### 2.2. Which Files Are Required?

Per current Sonatype publishing requirements:

- Every deployed file must have valid `.md5` and `.sha1` checksums.
- `.sha256` and `.sha512` are supported, yet not required per the requirements page.
- Every deployed file must have a corresponding GPG/PGP `.asc` signature.
- `.asc` signature files do not need checksum sidecars; checksum files do not need `.asc` signatures.
- Components with packaging other than `pom` must supply sources JAR and Javadoc JAR matching the main JAR. Artifacts with `pom` packaging, such as BOMs or parent POMs, fall under this exception.

For classified artifacts such as `report-core-1.2.0-tests.jar`, treat it as a separate artifact in the bundle: if deployed, it needs corresponding signatures and checksums. Do not assume the main JAR's signature also covers classifiers.

Consult the detailed requirements list at [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/).

## 3. File and Sidecar Cross-Reference Matrix

When auditing a bundle, start from **each payload file** intended for release. For each payload, determine required and optional sidecars:

| Payload | `.asc` | `.md5` | `.sha1` | `.sha256` / `.sha512` |
| --- | --- | --- | --- | --- |
| POM | Required | Required | Required | Optional, supported |
| Main JAR | Required | Required | Required | Optional, supported |
| Sources JAR | Required | Required | Required | Optional, supported |
| Javadoc JAR | Required | Required | Required | Optional, supported |
| Deployed classified JAR | Required | Required | Required | Optional, supported |
| Checksum sidecar file | Not needed | N/A | N/A | N/A |
| `.asc` signature file | No checksum needed | N/A | N/A | N/A |

For example, if the bundle has four payloads—POM, main JAR, sources JAR, and Javadoc JAR—then at minimum it needs four `.asc` signatures, four `.md5` files, and four `.sha1` files. If an extra classifier JAR is present, add signatures and checksums for that classifier.

Do not verify merely by counting files. A bundle with 16 files can still be broken if a signature is misnamed, a checksum was computed from a different JAR version, or a secondary file is duplicated.

## 4. Detecting Missing Signatures

### 4.1. Signs of Missing Signatures

For each payload, look for a sidecar with the same name and `.asc` suffix. Common scenarios:

- `report-core-1.2.0.jar` exists without `report-core-1.2.0.jar.asc`.
- Main JAR has a signature yet POM or sources JAR lacks a signature.
- Signature filename does not match the payload name exactly, e.g., signing `report-core-1.2.0.jar` while naming the file `report-core-1.2.0-sources.jar.asc`.
- `.asc` file is empty, truncated, or not a valid OpenPGP signature.
- Bundle has signatures yet they were created before the JAR/POM was modified.

Filenames are part of verification. Never rename an `.asc` file to make it “look like it matches” a payload; regenerate the signature on the exact contents.

### 4.2. Listing Files and Checking Signature Pairs

On Linux/macOS, first list the extracted contents:

```bash
find bundle -type f | sort
```

Then check that payloads have signature sidecars:

```bash
find bundle -type f \
  ! -name '*.asc' \
  ! -name '*.md5' \
  ! -name '*.sha1' \
  ! -name '*.sha256' \
  ! -name '*.sha512' \
  -print |
while IFS= read -r file; do
  if [ ! -f "$file.asc" ]; then
    printf 'MISSING SIGNATURE: %s.asc\n' "$file"
  fi
done
```

This snippet checks only for the presence of sidecar files. It does not verify signature contents, fingerprints, or checksums. Run it inside the extracted bundle directory and review the payload list so unexpected files are not treated as valid artifacts.

### 4.3. Verifying Signatures on Each Payload

With GnuPG, pass both paths: signature first, signed content second:

```bash
gpg --verify \
  bundle/com/example/platform/report-core/1.2.0/report-core-1.2.0.jar.asc \
  bundle/com/example/platform/report-core/1.2.0/report-core-1.2.0.jar
```

Repeat for the POM, sources JAR, Javadoc JAR, and any classifiers. A `Good signature` result indicates the signature is cryptographically valid with an available public key. It does not by itself prove the key belongs to the expected publisher; compare the full fingerprint against an independent official source.

If GPG reports `No public key`, fetch the public key from a source published by the publisher, then verify the fingerprint before concluding. If it reports `BAD signature`, halt release and inspect the exact file pair, payload contents, and signing timestamp.

### 4.4. At Which Step Should Missing or Wrong Signatures Be Fixed?

Remediation workflow:

1. Identify the final payload going into the bundle.
2. Check GAV, version, classifier, and file size.
3. If the file changed after signing, re-run the signing step on the final payload.
4. Verify the signature with the expected public key and fingerprint.
5. Place the exact `.asc` in the same directory as the payload in Maven layout.
6. Re-run the full bundle audit, not only the newly fixed file.

Do not fix or create a new signature with a different key without announcing the fingerprint change per the project's release procedure.

## 5. Detecting Missing or Wrong Checksums

### 5.1. What Do Checksums Help Detect?

A checksum is a hash value of a file's bytes. If a file is altered during building, copying, compressing, uploading, or storage, the recomputed value can differ from the sidecar.

Example:

```text
report-core-1.2.0.jar.sha256
8f...<64 hex characters>...
```

This is an illustrative format only, not a real checksum. When checking, never guess or fill in fake hashes.

Checksums are useful for detecting transfer errors and byte modifications, yet a `.sha256` file by itself does not prove the publisher. If an attacker can swap both the JAR and sidecar on the same unprotected source, the two files can still match each other. Digital signatures and verified fingerprints provide an additional trust layer.

### 5.2. Detecting Missing Checksums

For every deployed payload, check the two required sidecars:

```text
report-core-1.2.0.jar.md5
report-core-1.2.0.jar.sha1
```

If configured to generate SHA-256/SHA-512, check that they are also generated completely for corresponding payloads. Checksums of `.asc` files are not required; Central does not require checksum sidecars for signatures.

A common mistake is generating checksums only for the main JAR while the POM, sources JAR, or Javadoc JAR lack complete sidecars. Build the inventory from all payloads, not only from the main artifact name.

### 5.3. Recomputing SHA-256 on Linux/macOS

If the sidecar directly contains the hash value, you can compare as follows:

```bash
file="report-core-1.2.0.jar"
expected="$(awk '{print $1; exit}' "$file.sha256" | tr 'A-F' 'a-f')"
actual="$(sha256sum "$file" | awk '{print $1}' | tr 'A-F' 'a-f')"

if [ "$expected" = "$actual" ]; then
  echo "SHA-256 OK: $file"
else
  echo "SHA-256 MISMATCH: $file"
  exit 1
fi
```

If the operating system lacks `sha256sum`, use an equivalent SHA-256 tool. Parse the exact sidecar format generated by your build tool; the example above extracts the first token on the line.

### 5.4. Recomputing SHA-256 with PowerShell

On Windows:

```powershell
$file = "report-core-1.2.0.jar"
$expected = ((Get-Content -Raw -LiteralPath "$file.sha256").Trim() -split '\s+')[0].ToLowerInvariant()
$actual = (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant()

if ($expected -eq $actual) {
    Write-Host "SHA-256 OK: $file"
} else {
    throw "SHA-256 MISMATCH: $file"
}
```

The snippet assumes the sidecar holds the hash as the first token. If your pipeline's sidecar uses a different format, adjust parsing to the actual format and verify there are no stray characters.

### 5.5. Interpreting Checksum Results

| Result | Possible meaning | Action |
| --- | --- | --- |
| Sidecar does not exist | Checksum generation step skipped or file omitted from bundle | Regenerate sidecar for the exact payload, then check entire bundle |
| Sidecar empty or malformed | File creation failed, truncated, or metadata tool generated wrong output | Regenerate checksum and confirm hex format |
| Recomputed hash differs from sidecar | Payload altered, stale sidecar, wrong version, or wrong classifier | Do not publish; identify the exact source file and regenerate checksums |
| MD5/SHA-1 match yet SHA-256 fails | Payload or one sidecar inconsistent; or wrong file | Check actual bytes; do not ignore SHA-256 mismatches |
| SHA-256 matches | Current bytes match sidecar value | Proceed to verify signature and checksum provenance |

Do not automatically overwrite old checksums as soon as you see a mismatch. First determine which file is the final release build and which build produced the sidecar. Merely updating a sidecar to match an unintentionally altered payload can mask an artifact tampering or build bug.

## 6. Detecting Unexpected Files

### 6.1. Why Are Extra Files Dangerous?

The bundle is what gets sent to a public repository. Unexpected files can be:

- Logs, test reports, temporary files, or caches not meant for consumers.
- Old JARs or old POMs packaged alongside a new release.
- Artifacts with unreviewed classifiers.
- Files containing internal configuration, build machine info, or secret data.
- Files with similar names sitting under a different GAV/version from the intended release.
- Signatures or checksums for a file no longer in the bundle.

An extra file does not necessarily always fail validation, yet it could be published as a downloadable component. Therefore, the audit must compare the **actual list** against the **approved list**.

### 6.2. Examples of Files to Investigate

| File or directory | Why it needs checking |
| --- | --- |
| `.DS_Store`, `Thumbs.db`, `__MACOSX/` | OS files or compression metadata, not Maven artifacts |
| `.git/`, `.svn/` | Source control data, does not belong in deployments |
| `target/surefire-reports/`, `*.log` | Test reports or build logs |
| `*.tmp`, `*.bak`, `*.orig` | Temporary files or backups |
| JAR with version differing from intended release | May be an old artifact packaged by mistake |
| Second POM under same GAV/version with different contents | Risk of inconsistent metadata |
| `*.asc.asc` or mismatched signature filenames | May have signed a signature or renamed multiple times |
| Checksum of a non-existent file | Leftover stale sidecar |
| Duplicate `*-sources.jar` or `*-javadoc.jar` | May be duplicate classifiers or bundle merged from multiple builds |
| `build/`, `dist/`, `reports/` outside Maven layout | May be a wrapper folder compressed by mistake |

Some classifier JARs or extra artifacts are valid if the project intentionally publishes them. Do not delete them merely because the filename differs from the main JAR; check publication configuration, release docs, and what consumers genuinely need.

### 6.3. Checking Archive Structure

For ZIP:

```bash
unzip -t central-bundle.zip
unzip -l central-bundle.zip
```

Extract into a temporary directory to inspect structure:

```bash
mkdir -p bundle-check
unzip -q central-bundle.zip -d bundle-check
find bundle-check -type f | sort
```

For TAR.GZ:

```bash
tar -tzf central-bundle.tar.gz
tar -xzf central-bundle.tar.gz -C bundle-check
find bundle-check -type f | sort
```

Inside the archive, paths should start with the namespace path, e.g., `com/example/platform/...`. Avoid packaging an extra wrapper directory such as `release-output/com/...` if it shifts the root of Maven repository layout. Check both folder names and filenames: the version directory must match the version in the POM and artifact names.

Central Publisher Portal supports common archives such as ZIP and TAR.GZ; current upload documentation specifies a maximum archive size of 1 GB. One publishing request uploads one ZIP, yet an archive can contain multiple components. Confirm current limits and formats before running large releases.

### 6.4. Checking Unexpected Files with PowerShell

After extracting the bundle into `bundle-check`, you can list all files:

```powershell
$root = (Resolve-Path -LiteralPath ".\bundle-check").Path
Get-ChildItem -LiteralPath $root -File -Recurse |
    ForEach-Object {
        $_.FullName.Substring($root.Length).TrimStart('\')
    } |
    Sort-Object
```

Find filenames that typically do not belong in a bundle:

```powershell
Get-ChildItem -LiteralPath ".\bundle-check" -Force -Recurse |
    Where-Object {
        $_.Name -in @(".DS_Store", "Thumbs.db", ".git", ".svn", "__MACOSX") -or
        $_.Name -like "*.tmp" -or
        $_.Name -like "*.bak" -or
        $_.Name -like "*.log"
    } |
    Select-Object -ExpandProperty FullName
```

This is a suggested filter, not an exhaustive blocklist. An unusual filename must be cross-checked against the release manifest; a normal-looking filename can still have wrong contents.

## 7. Building an Expected Manifest for Comparison

Before creating the archive, the pipeline should have a list of files allowed for release. The manifest can be a CI job artifact or a list in release review. For a simple JAR component, an inventory table might look like:

| Relative path inside bundle | Type | Required? | Check status |
| --- | --- | --- | --- |
| `com/example/platform/report-core/1.2.0/report-core-1.2.0.pom` | POM | Yes | Pending check |
| `.../report-core-1.2.0.jar` | Main JAR | Yes | Pending check |
| `.../report-core-1.2.0-sources.jar` | Sources | Yes for packaging other than `pom` | Pending check |
| `.../report-core-1.2.0-javadoc.jar` | Javadoc | Yes for packaging other than `pom` | Pending check |
| `.../report-core-1.2.0.pom.asc` | POM signature | Yes | Pending check |
| `.../report-core-1.2.0.jar.asc` | JAR signature | Yes | Pending check |
| `.../report-core-1.2.0.pom.md5` and `.sha1` | POM checksums | Yes | Pending check |
| `.../report-core-1.2.0.jar.md5` and `.sha1` | JAR checksums | Yes | Pending check |

In practice, expand the manifest for sources, Javadoc, classifiers, and corresponding signatures and checksums. Do not use `...` in machine-readable manifest files; the table above is abbreviated only for readability.

A simple rule:

```text
EXPECTED   = RELEASE PAYLOADS + REQUIRED SIGNATURES + REQUIRED CHECKSUMS
ACTUAL     = ALL FILES EXTRACTED FROM THE DEPLOYMENT ARCHIVE

MISSING    = EXPECTED - ACTUAL
UNEXPECTED = ACTUAL - EXPECTED
```

Beyond comparing names, you must verify the contents of each payload, signature, and checksum. The manifest catches missing/extra files yet does not by itself prove file contents are accurate.

## 8. End-to-End Bundle Audit Workflow

Follow the sequence below to isolate errors at the right layer:

1. **Confirm release identity:** approved GAV, packaging, classifiers, and component list.
2. **Build inventory:** determine which payloads will be published; for packaging other than `pom`, verify sources and Javadoc.
3. **Inspect archive:** ZIP/TAR readable, uncorrupted, within size limits, and root paths follow Maven layout.
4. **Compare file list:** compare actual files against manifest; investigate missing, duplicate, and unexpected files.
5. **Check sidecars:** each payload has `.asc`, `.md5`, `.sha1`; optional SHA-256/SHA-512 if expected by the pipeline.
6. **Recompute checksums:** compare hash of each payload against sidecars, preferring SHA-256/SHA-512 as well.
7. **Verify signatures:** run GPG on each payload and compare signing key fingerprint.
8. **Inspect POM:** GAV, metadata, dependencies, licenses, SCM, and version must match release.
9. **Final check after zipping:** file list inside the archive must match the staging directory; do not check only the pre-compression directory.
10. **Upload and read validation:** resolve Central Portal errors before publishing; after publishing, download public artifacts for consumer-side verification.

```mermaid
flowchart TD
    A["Release GAV and manifest approved"] --> B["Create staging directory"]
    B --> C["Package JAR/POM/sources/Javadoc"]
    C --> D["Generate checksums and signatures"]
    D --> E["Package ZIP/TAR per Maven layout"]
    E --> F["Inspect archive and inventory"]
    F --> G{"Missing/extra files?"}
    G -->|"Yes"| H["Fix staging and rebuild bundle"]
    H --> E
    G -->|"No"| I["Check checksums and signatures"]
    I --> J{"All checks PASS?"}
    J -->|"No"| H
    J -->|"Yes"| K["Upload Central Portal"]
    K --> L["Validation Results"]
    L --> M{"Validation succeeded?"}
    M -->|"No"| H
    M -->|"Yes"| N["Publish and verify from consumer"]
```

## 9. Example Checking One Component Before Upload

Suppose the staging directory contains:

```text
staging/
└── com/example/platform/report-core/1.2.0/
    ├── report-core-1.2.0.pom
    ├── report-core-1.2.0.pom.asc
    ├── report-core-1.2.0.pom.md5
    ├── report-core-1.2.0.pom.sha1
    ├── report-core-1.2.0.jar
    ├── report-core-1.2.0.jar.asc
    ├── report-core-1.2.0.jar.md5
    ├── report-core-1.2.0.jar.sha1
    ├── report-core-1.2.0-sources.jar
    ├── report-core-1.2.0-sources.jar.asc
    ├── report-core-1.2.0-sources.jar.md5
    ├── report-core-1.2.0-sources.jar.sha1
    ├── report-core-1.2.0-javadoc.jar
    ├── report-core-1.2.0-javadoc.jar.asc
    ├── report-core-1.2.0-javadoc.jar.md5
    └── report-core-1.2.0-javadoc.jar.sha1
```

A manual check can run sequentially:

```bash
cd staging/com/example/platform/report-core/1.2.0

# Verify payload signatures
gpg --verify report-core-1.2.0.pom.asc report-core-1.2.0.pom
gpg --verify report-core-1.2.0.jar.asc report-core-1.2.0.jar
gpg --verify report-core-1.2.0-sources.jar.asc report-core-1.2.0-sources.jar
gpg --verify report-core-1.2.0-javadoc.jar.asc report-core-1.2.0-javadoc.jar

# Recompute SHA-1 and SHA-256 to compare against sidecars if present
sha1sum report-core-1.2.0.jar
sha256sum report-core-1.2.0.jar
```

Repeat checksum comparisons for POM, sources, and Javadoc. Do not use the main JAR's checksum to validate the remaining files.

Before compressing, inspect the list:

```bash
find com -type f | sort
zip -r central-bundle.zip com
unzip -t central-bundle.zip
```

Run `zip` from the verified staging directory so the archive has `com/` as its root directory. After compressing, always run `unzip -l central-bundle.zip` and compare against the manifest.

## 10. Integrating Checks into Maven and CI/CD

### 10.1. What Does Central Publishing Maven Plugin Generate?

`central-publishing-maven-plugin` can build bundles to send to Central Publisher Portal and generate checksums for files inside the bundle. Per current documentation, by default the plugin generates MD5, SHA-1, SHA-256, and SHA-512 checksums; the `checksums` option can adjust scope.

However, the plugin does not automatically generate all prerequisites for a valid bundle. Publishers must still configure generating the sources JAR, Javadoc JAR, GPG/PGP signatures, and ensuring complete POM metadata. Therefore, a successful upload task does not replace auditing the file list and signatures.

Refer to [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

### 10.2. Pre-Upload Checks

The pipeline should have distinct steps:

- Build artifacts and generate source/Javadoc archives.
- Sign payloads and POM.
- Generate checksums.
- Package the bundle.
- Extract into a temporary check directory and confirm the archive is readable.
- Compare file list against the manifest.
- Check required sidecars and recompute checksums.
- Verify signatures and fingerprints.
- Upload to Central Portal only when all steps pass.

Retain the file list, verification logs, and fingerprint in build artifacts or release records for later investigation. Never save secret keys, passphrases, or Central tokens in logs.

### 10.3. Note on Gradle and Checksums of Signatures

Some Gradle publishing configurations may also generate checksums for `.asc` files themselves. Sonatype notes that these checksums are generally unnecessary for Maven Central and can inflate file counts. When auditing reveals files like `.jar.asc.sha256`, check which plugin generated them, project policy, and current Central requirements; do not confuse them with required JAR checksums.

Do not delete valid classifier artifacts solely to reduce file count. First verify whether consumers use the file and whether it belongs in the release manifest.

## 11. Reading Central Portal Validation Results

After upload, Central Publisher Portal runs validation to check repository requirements. If the bundle has errors, the Validation Results section on the deployment displays failing items. Common situations:

| Validation result or symptom | Check locally |
| --- | --- |
| Missing signature | Look for `.asc` for POM/JAR/sources/Javadoc/classifiers |
| Invalid signature | Verify exact file, signing key, fingerprint, and key status |
| Missing checksum | Look for `.md5` and `.sha1` for every payload |
| Invalid checksum | Recompute hash on exact payload and compare sidecar |
| POM fails requirements | Check GAV, `name`, `description`, `url`, licenses, and related metadata |
| Component not found or wrong structure | Check Maven repository layout and archive root folder |
| Upload failed before creating deployment | Check that archive opens cleanly, format is supported, and size is within limit |

If validation fails, fix staging/bundle locally and create a new deployment. Do not randomly patch files after upload without regenerating and re-auditing the archive. Once published to Central, components are governed by the immutability policy; never rely on overwriting or deleting released versions.

Bundle upload instructions and the Portal UI are described at [Sonatype — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/). Validation workflow and deployment states are covered in [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-ea-guide/).

## 12. Common Errors and Remedies

| Error | Common cause | Remedy |
| --- | --- | --- |
| Only main JAR has `.asc` | Signing script ran only on main artifact | Sign POM and all attached/classifier artifacts |
| POM checksum missing | Plugin or script iterated only over JAR files | Iterate over all payloads in the bundle |
| SHA-256 mismatch | Payload altered after checksum creation or stale sidecar | Identify final payload, regenerate checksums and signatures |
| Signature mismatch | File edited after signing or wrong `.asc` paired | Re-sign exact final file and verify pair |
| Bundle contains `target/` or `.git/` | Compressed entire workspace instead of staging directory | Create dedicated staging containing only Maven repository layout |
| Two versions inside same component path | Merged outputs from multiple releases | Separate versions, check GAV, and create a new bundle |
| Checksum file with no payload | Leftover stale sidecar | Find source, remove from staging if not in manifest, and recreate archive |
| Unexpected `.asc.sha256` | Gradle plugin or checksum tool created sidecars for signatures | Check policy and file-generation config; remove unneeded files per reviewed workflow |
| ZIP has extra wrapper folder | Compressed from wrong parent directory | Compress from the directory directly containing namespace paths |
| Upload exceeds size limit | Archive contains extra files or unnecessary data | Remove unexpected files, optimize contents, and check current limits |

## 13. Practice Exercises

### Exercise 1. Finding a Missing Signature

A version directory contains:

```text
widget-2.0.0.pom
widget-2.0.0.pom.asc
widget-2.0.0.pom.md5
widget-2.0.0.pom.sha1
widget-2.0.0.jar
widget-2.0.0.jar.asc
widget-2.0.0.jar.md5
widget-2.0.0.jar.sha1
widget-2.0.0-sources.jar
widget-2.0.0-sources.jar.md5
widget-2.0.0-sources.jar.sha1
widget-2.0.0-javadoc.jar
widget-2.0.0-javadoc.jar.asc
widget-2.0.0-javadoc.jar.md5
widget-2.0.0-javadoc.jar.sha1
```

Question: which file lacks a signature? Are any other files missing per checksum/signature requirements?

**Hint:** The sources JAR lacks `.asc`; Javadoc and remaining files have signatures. If packaging is `jar`, sources/Javadoc files are present; `.md5` and `.sha1` sidecars are all present in the example.

### Exercise 2. Finding a Wrong Checksum

After recomputing SHA-256 of `widget-2.0.0.jar`, the result does not match the `.sha256` file. Should you overwrite the sidecar immediately?

**Hint:** No. Confirm whether the JAR is the final build, whether it was altered after checksum generation, and whether the sidecar belongs to a different version/classifier. Only after confirming the canonical payload should you regenerate checksums and signatures, then audit the whole bundle.

### Exercise 3. Classifying Unexpected Files

An archive contains:

```text
com/example/widget/2.0.0/widget-2.0.0.jar
com/example/widget/2.0.0/widget-2.0.0.jar.asc
com/example/widget/2.0.0/widget-2.0.0.jar.md5
com/example/widget/2.0.0/widget-2.0.0.jar.sha1
com/example/widget/2.0.0/.DS_Store
com/example/widget/2.0.0/build.log
com/example/widget/2.0.0/widget-1.9.0.jar
```

Question: should the last three files be inside the `2.0.0` release bundle?

**Hint:** `.DS_Store` and `build.log` are unexpected files; `widget-1.9.0.jar` is a different version and requires investigation. Do not include them in the `2.0.0` bundle unless there is an approved release reason and an appropriate separate GAV structure.

### Exercise 4. Distinguishing Required and Optional Files

A BOM has `pom` packaging, accompanied by its POM and sidecars. Are sources JAR and Javadoc JAR required? Are signatures and checksums required for the POM?

**Hint:** `pom` packaging falls under the exception to the sources/Javadoc JAR requirement. The POM is still a deployed payload, so it needs `.asc`, `.md5`, and `.sha1` per Central requirements.

### Exercise 5. Auditing After Creating the ZIP

The pipeline inspected the staging directory and all checks passed. After compression, the ZIP contains a `release-output/` folder at the root level. Why must you still inspect the archive?

**Hint:** The file list and structure inside an archive can differ from staging due to compression commands, working directories, or globs. Central reads the archive; therefore you must verify the exact final ZIP/TAR, not only the pre-compression directory.

## 14. Pre-Deployment Submission Checklist

```text
[ ] GAV, version, packaging, and classifiers are approved.
[ ] Each component sits in exact Maven Repository Layout.
[ ] POM has accurate GAV and required metadata.
[ ] For packaging other than pom, sources JAR and Javadoc JAR are present.
[ ] Each payload has a matching .asc signature.
[ ] Signing key fingerprint has been verified against a trusted source.
[ ] Each payload has .md5 and .sha1.
[ ] Checksum sidecars match payload bytes.
[ ] SHA-256/SHA-512 checked if generated by pipeline.
[ ] No orphan signatures/checksums or extra files outside manifest.
[ ] No .git, logs, temp files, .DS_Store, Thumbs.db, or other versions' files.
[ ] ZIP/TAR opens cleanly and has namespace path at root level.
[ ] File list verified after compressing the archive.
[ ] Bundle is within current upload limits.
[ ] Audit logs contain no private keys, passphrases, or tokens.
[ ] Bundle can be re-verified from a clean directory.
```

## 15. Official References

- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): list of POM, sources/Javadoc, checksum, and signature requirements.
- [Sonatype Central — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/): archive formats, Maven repository layout, upload methods, and size limits.
- [Sonatype Central — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): creating bundles, configuring checksums, and prerequisites the plugin does not auto-generate.
- [Sonatype Central — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/): reviewing unnecessary files, duplicate classifiers, and redundant signature checksums.
- [Sonatype Central — Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-ea-guide/): validation results, publishing, and post-release policy.
- [GnuPG — Operational GPG Commands](https://gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html): commands to verify detached signatures.

Before uploading, inspect the bundle across three dimensions: **complete files**, **accurate contents**, and **no unexpected files**. The manifest confirms inventory; checksums catch byte discrepancies; signatures together with fingerprints verify signing provenance. Finally, audit the exact archive to be uploaded and use Central Portal's Validation Results to resolve errors before publishing.
