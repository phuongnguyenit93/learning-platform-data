# Fixing Wrong Checksums, Wrong Bundle Paths, and Inconsistent Coordinates

## 1. Why Do These Three Errors Frequently Appear Together?

When publishing a JVM library to Maven Central, a deployment bundle must accurately describe the artifact the team intends to distribute. Every file must sit in the exact position per Maven Repository Layout, have a filename matching the coordinates, and have corresponding checksums/signatures.

Three error groups are often directly related:

- **Wrong checksum:** the `.md5`, `.sha1`, `.sha256`, or `.sha512` file does not contain the hash of the exact bytes in the artifact file.
- **Wrong bundle path:** the ZIP/TAR archive has an unnecessary extra root directory, lacks part of the groupId, has the wrong artifactId/version folder, or places sidecars in another directory.
- **Inconsistent coordinates:** the GAV in the POM, filename, directory path, and intended release coordinates do not describe the same component/version.

For example, the POM declares `com.example:telemetry-core:1.5.0`, yet the bundle contains `telemetry-core-1.4.0.jar` inside `com/example/telemetry-core/1.5.0/`. Even if the ZIP opens cleanly and the JAR's checksum is valid, the bundle is still inconsistent: the filename states version `1.4.0`, the directory states `1.5.0`, and the POM might declare a third version.

Within the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson helps publishers identify whether an error lies in file contents, archive structure, or GAV metadata; then fix the root cause and re-run preflight checks before uploading.

### Learning Objectives

After this lesson, learners can:

1. Compute and compare sidecar checksums against artifact files.
2. Distinguish artifact checksums from detached `.asc` signatures.
3. Convert GAV into Maven Repository Layout paths.
4. Verify that a ZIP/TAR has the right root directory and no wrapper directory.
5. Cross-check POM, filename, classifier, extension, and version.
6. Verify multiple modules inside a single deployment bundle.
7. Handle validation failures and avoid attempting direct edits on already published releases.

## 2. Three Layers That Must Match in a Deployment Bundle

A Maven artifact is identified across three layers of information:

| Layer | Example | What to check |
| --- | --- | --- |
| POM coordinates | `com.example:telemetry-core:1.5.0` | GAV in effective POM |
| Repository path | `com/example/telemetry-core/1.5.0/` | groupId dots converted to folders |
| Artifact filename | `telemetry-core-1.5.0.jar` | artifactId, version, classifier, extension |

Then each artifact file has accompanying files:

| Original file | Accompanying verification files |
| --- | --- |
| `telemetry-core-1.5.0.pom` | `.pom.md5`, `.pom.sha1`, `.pom.asc` |
| `telemetry-core-1.5.0.jar` | `.jar.md5`, `.jar.sha1`, `.jar.asc` |
| `telemetry-core-1.5.0-sources.jar` | `.sources.jar.md5`, `.sources.jar.sha1`, `.sources.jar.asc` |
| `telemetry-core-1.5.0-javadoc.jar` | `.javadoc.jar.md5`, `.javadoc.jar.sha1`, `.javadoc.jar.asc` |

`.md5` and `.sha1` are required per current Central requirements; `.sha256` and `.sha512` are supported but optional. Every deployed artifact file needs a GPG/PGP `.asc` signature. `.asc` files do not need checksums, and checksum files do not need separate `.asc` files. https://central.sonatype.org/publish/requirements/

Do not verify a JAR's hash with the POM sidecar or use the JAR's signature to verify the POM. A sidecar must always accompany the exact file sharing the same basename.

## 3. How Maven Maps GAV to Repository Path

Maven Repository Layout uses the rule:

~~~text
<repository-root>/
  <groupId with dots replaced by slashes>/
  <artifactId>/
  <version>/
  <artifactId>-<version>[-<classifier>].<extension>
~~~

Example:

~~~text
GAV:        com.example:telemetry-core:1.5.0
groupId:    com.example
artifactId: telemetry-core
version:    1.5.0
~~~

Directory path:

~~~text
com/example/telemetry-core/1.5.0/
~~~

Main filenames:

~~~text
telemetry-core-1.5.0.jar
telemetry-core-1.5.0.pom
~~~

Classifier filenames:

~~~text
telemetry-core-1.5.0-sources.jar
telemetry-core-1.5.0-javadoc.jar
~~~

This rule also applies to other extensions such as `war`, `zip`, `tar.gz`, or `pom`. The classifier is appended after the version with a hyphen; the extension is the part after the final dot of the artifact file. https://maven.apache.org/repository/layout.html

### Common Mapping Errors

| Wrong | Right | Cause |
| --- | --- | --- |
| `com.example/telemetry-core/1.5.0/` | `com/example/telemetry-core/1.5.0/` | groupId must be split on dots |
| `com/example/telemetry-core/1.5/` | `com/example/telemetry-core/1.5.0/` | version folder mismatch |
| `telemetry-core-1.5.0-sources-jar.jar` | `telemetry-core-1.5.0-sources.jar` | classifier/extension joined incorrectly |
| `telemetry-core-1.5.0.jar` in folder `1.4.0/` | File and folder share the same version | Version path differs from filename |
| `telemetry-core-1.5.0.jar` in `target/` | File directly inside version directory | Do not preserve internal build directories |

Do not guess paths from source project folder names. Take the GAV from the effective POM and apply the repository layout rules.

## 4. Correct ZIP Structure: Do Not Add a Wrapper Directory

Central Publisher Portal requires archives to extract following Maven Repository Layout. For example, a bundle containing only `telemetry-core` must have the structure:

~~~text
central-bundle.zip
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
                ├── telemetry-core-1.5.0-sources.jar.md5
                ├── telemetry-core-1.5.0-sources.jar.sha1
                ├── telemetry-core-1.5.0-javadoc.jar
                ├── telemetry-core-1.5.0-javadoc.jar.asc
                ├── telemetry-core-1.5.0-javadoc.jar.md5
                └── telemetry-core-1.5.0-javadoc.jar.sha1
~~~

When extracted, the top-level directory must be `com/`, not:

~~~text
central-bundle/
  com/example/...
~~~

or:

~~~text
target/central-staging/
  com/example/...
~~~

This is a wrapper directory error: whoever created the ZIP selected the parent folder instead of selecting the inner groupId folders as the archive root. The Portal sees `central-bundle/com/...` or `target/central-staging/com/...` instead of `com/...`, preventing paths from mapping to coordinates.

### Multi-Module Bundle

An archive can contain multiple components. Each GAV has its own version directory:

~~~text
com/example/
├── telemetry-core/
│   └── 1.5.0/
│       ├── telemetry-core-1.5.0.pom
│       └── telemetry-core-1.5.0.jar
├── telemetry-http/
│   └── 1.5.0/
│       ├── telemetry-http-1.5.0.pom
│       └── telemetry-http-1.5.0.jar
└── telemetry-bom/
    └── 1.5.0/
        └── telemetry-bom-1.5.0.pom
~~~

This is only an abbreviated view of the directory tree; when publishing, include the required sidecars for each artifact file. Do not dump all JARs into a single shared folder merely because they belong to the same Git repository.

Sonatype allows one archive to contain multiple components, yet each publishing request uploads only one archive. The archive must be extractable and must not exceed current upload limits. https://central.sonatype.org/publish/publish-portal-upload/

## 5. Checking Archive Structure Before Upload

### Linux/macOS

Verify the archive can be extracted:

~~~bash
unzip -t central-bundle.zip
~~~

List entries:

~~~bash
unzip -Z1 central-bundle.zip
~~~

Check root paths:

~~~bash
unzip -Z1 central-bundle.zip | head -30
~~~

If the first lines start with `com/example/...`, the structure is likely right. If they start with `central-bundle/`, `target/`, or another workspace folder, recheck how the ZIP is created.

For tar.gz archives:

~~~bash
tar -tzf central-bundle.tar.gz | head -30
~~~

### Windows PowerShell

Inspect entry list without extracting:

~~~powershell
tar -tf .\central-bundle.zip
~~~

Or extract to a temporary directory and inspect:

~~~powershell
$inspect = Join-Path $env:TEMP ("central-bundle-" + [guid]::NewGuid().ToString("N"))
Expand-Archive -LiteralPath .\central-bundle.zip -DestinationPath $inspect
Get-ChildItem -LiteralPath $inspect -Force
Get-ChildItem -LiteralPath $inspect -Recurse -File | Select-Object -ExpandProperty FullName
~~~

Do not extract directly over an old staging directory without checking first. Leftover files can remain and introduce unrelated versions or sidecars into the bundle.

## 6. Checking the Actual GAV in the POM

A POM may not declare all three coordinates directly. If `groupId` or `version` is inherited from a parent, you must inspect the **effective POM** to see the values Maven uses after inheritance and profiles.

Run in the project/module:

~~~bash
mvn -q help:evaluate -Dexpression=project.groupId -DforceStdout
mvn -q help:evaluate -Dexpression=project.artifactId -DforceStdout
mvn -q help:evaluate -Dexpression=project.version -DforceStdout
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

Check inside `effective-pom.xml`:

- `project/groupId`.
- `project/artifactId`.
- `project/version`.
- `project/packaging`.
- Parent GAV if the project inherits from a parent.
- Whether profiles alter version/properties per environment.

Source POM example:

~~~xml
<parent>
    <groupId>com.example</groupId>
    <artifactId>telemetry-parent</artifactId>
    <version>1.5.0</version>
</parent>

<artifactId>telemetry-core</artifactId>
<packaging>jar</packaging>
~~~

This POM does not specify `groupId` and `version` at the project level, yet its effective GAV can be `com.example:telemetry-core:1.5.0` through parent inheritance. Do not conclude a POM lacks GAV merely by searching for `<groupId>` or `<version>` at the top of the file.

### Release Version Must Not Be SNAPSHOT

Maven Central does not accept versions ending in `-SNAPSHOT` for releases. If the effective POM returns `1.5.0-SNAPSHOT` while the bundle path uses `1.5.0`, the pipeline is building the wrong profile/version or the bundle was assembled from another build's output. https://central.sonatype.org/publish/requirements/

## 7. Verifying POM, Filename, and Classifier Share the Same Coordinates

For each component, build a verification table before packaging:

| Field | Authoritative source | Example | Where it must match |
| --- | --- | --- | --- |
| groupId | Effective POM | `com.example` | Path `com/example/` |
| artifactId | Effective POM | `telemetry-core` | Filename and artifact folder |
| version | Effective POM | `1.5.0` | Version folder and filename |
| packaging/extension | POM and built artifact | `jar` | Main file extension |
| classifier | Artifact-generating plugin | `sources`, `javadoc` | Secondary artifact filename |

Example for `packaging=jar`, main artifact is:

~~~text
telemetry-core-1.5.0.jar
~~~

Standard classifiers are:

~~~text
telemetry-core-1.5.0-sources.jar
telemetry-core-1.5.0-javadoc.jar
~~~

For a POM-only artifact such as a parent or BOM, the main file is:

~~~text
telemetry-bom-1.5.0.pom
~~~

Do not create a dummy JAR for POM packaging just to match the library JAR pattern. Sonatype requires the POM artifact; the sources/Javadoc JAR requirement applies to projects with packaging other than `pom`. https://central.sonatype.org/publish/requirements/

### Common Coordinate Drift Cases

- POM generated from version `1.5.0`, yet files copied from an old `1.4.9` build.
- Parent supplies version via a property, yet a CI profile overrides it to `1.5.0-SNAPSHOT`.
- A submodule has its own artifactId, yet the script reuses the root project's filename.
- Sources/Javadoc generated from another module or assigned the wrong classifier.
- Bundle path uses the new groupId, while the POM still holds the old groupId.
- POM file was manually renamed while project coordinates inside were not updated.
- Multi-module build has one module using an independent version, yet the script assumes all modules share the same version.

Do not fix errors by renaming files to match the path if the POM inside still declares different coordinates. Fix the source producing the GAV or build configuration, rebuild, and regenerate all dependent artifacts.

## 8. Checksum Sidecars Must Be Computed from the Exact Final Bytes

A checksum is the hash value of a file's contents. Sidecars have names with the algorithm appended:

~~~text
telemetry-core-1.5.0.jar.md5
telemetry-core-1.5.0.jar.sha1
telemetry-core-1.5.0.jar.sha256
telemetry-core-1.5.0.jar.sha512
~~~

The value inside a sidecar must be the hex string of the exact file preceding the checksum extension. For example, `telemetry-core-1.5.0.jar.sha1` contains the hash of `telemetry-core-1.5.0.jar`, not the hash of the `.asc`, ZIP, or POM file.

### Reference Hex Lengths

| Algorithm | Hex length |
| --- | ---: |
| MD5 | 32 characters |
| SHA-1 | 40 characters |
| SHA-256 | 64 characters |
| SHA-512 | 128 characters |

An incorrect length usually signals a truncated sidecar, log output written instead of a hash, or the wrong algorithm computed. Even when the length is right, still compare the value against a hash recomputed from the file.

### Correct Processing Order

1. Finish the build and produce final artifact files.
2. Do not edit, repackage, or overwrite files after this point.
3. Compute checksums from the final files.
4. Sign the exact same final files with GPG/PGP to produce `.asc`.
5. Re-verify checksums and signatures.
6. Place original files alongside sidecars in the exact version directory.
7. Package the ZIP from the verified repository tree.
8. Do not extract, edit, or regenerate file contents inside the bundle after computing checksums/signatures.

If a JAR is modified after checksums/signatures were generated, both proofs can fail to match. In that case, regenerate checksums and signatures from the new file; never edit sidecar contents manually.

## 9. Computing and Comparing Checksums on Linux/macOS

### Computing Hashes from an Artifact File

~~~bash
FILE="telemetry-core-1.5.0.jar"

md5sum "$FILE"
sha1sum "$FILE"
sha256sum "$FILE"
sha512sum "$FILE"
~~~

On macOS, you can use `md5 -q` and `shasum`:

~~~bash
md5 -q "$FILE"
shasum -a 1 "$FILE"
shasum -a 256 "$FILE"
shasum -a 512 "$FILE"
~~~

### Comparing Against a Hash-Only Sidecar

~~~bash
FILE="telemetry-core-1.5.0.jar"
EXPECTED="$(tr -d '[:space:]' < "$FILE.sha1" | tr '[:upper:]' '[:lower:]')"
ACTUAL="$(sha1sum "$FILE" | awk '{print tolower($1)}')"

if [ -z "$EXPECTED" ] || [ "$EXPECTED" != "$ACTUAL" ]; then
  echo "SHA-1 mismatch: $FILE"
  exit 1
fi

echo "SHA-1 OK: $FILE"
~~~

The snippet above assumes the sidecar contains only the hex hash. If the sidecar was generated in `HASH filename` format, extract the first token instead of stripping all whitespace:

~~~bash
EXPECTED="$(awk '{print tolower($1)}' "$FILE.sha1")"
~~~

Do not mix the two parsing methods without knowing the actual format of the sidecar. For files generated by Maven plugins, inspect sidecar contents before choosing a parser.

## 10. Computing and Comparing Checksums on Windows PowerShell

Compute hashes:

~~~powershell
$file = "telemetry-core-1.5.0.jar"

Get-FileHash -Algorithm MD5 -LiteralPath $file
Get-FileHash -Algorithm SHA1 -LiteralPath $file
Get-FileHash -Algorithm SHA256 -LiteralPath $file
Get-FileHash -Algorithm SHA512 -LiteralPath $file
~~~

Compare SHA-1 when the sidecar contains only the hash:

~~~powershell
$file = "telemetry-core-1.5.0.jar"
$expected = (Get-Content -Raw -LiteralPath "$file.sha1").Trim().ToLowerInvariant()
$actual = (Get-FileHash -Algorithm SHA1 -LiteralPath $file).Hash.ToLowerInvariant()

if ([string]::IsNullOrWhiteSpace($expected) -or $expected -ne $actual) {
    throw "SHA-1 checksum mismatch: $file"
}

Write-Output "SHA-1 OK: $file"
~~~

If the sidecar contains both hash and filename, take the first token:

~~~powershell
$expected = (
    (Get-Content -Raw -LiteralPath "$file.sha1").Trim() -split "\s+"
)[0].ToLowerInvariant()
~~~

You can use `certutil` for diagnostics on machines without modern PowerShell:

~~~powershell
certutil -hashfile telemetry-core-1.5.0.jar SHA1
certutil -hashfile telemetry-core-1.5.0.jar SHA256
~~~

Do not copy hashes from an old build into a new sidecar. Always recompute against the exact file going into the bundle.

## 11. Handling Checksum Mismatches by Root Cause

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Hash differs right after build | Sidecar generated from another file/version | Recompute from the artifact file in current staging |
| Hash matches in build output yet fails in bundle | File altered during copy, misnamed, or mispackaged | Compare hash before and after copy; rebuild staging |
| SHA-1 matches yet SHA-256 fails | Stale SHA-256 sidecar, wrong algorithm, or wrong parser | Recompute SHA-256 and inspect sidecar |
| All hashes fail | Artifact file changed after sidecars were generated | Rebuild/repackage then regenerate all checksums and signatures |
| Only one classifier fails | Sources/Javadoc pulled from another module or version | Check classifier and source module |
| Sidecar empty or contains log text | Wrong output redirection or failed command | Check exit code and regenerate sidecar |
| Sidecar has wrong length | Truncated, stray newline/encoding, or wrong output captured | Regenerate with standard tool and verify hex length |
| Hash matches locally yet Portal reports invalid | Uploaded old bundle, sidecar at wrong path, or archive has duplicates | Inspect ZIP entries and upload the exact new bundle |

### Isolating Errors with Hashes at Three Points

Record hashes at:

1. Build output.
2. Staging directory right before zipping.
3. File extracted from the final ZIP.

All three hashes must be identical for the same artifact. If build output and staging differ, the bug is in copying/renaming. If staging and extracted file differ, the bug is in packaging or you are inspecting the wrong ZIP. If all three match yet the sidecar disagrees, the sidecar was generated improperly or is stale.

## 12. PGP Signatures Are Separate Proof from Checksums

Checksum sidecars detect when file contents differ from published hash values. Detached `.asc` signatures verify that a file was signed by the private key corresponding to a public key.

Example:

~~~text
telemetry-core-1.5.0.jar
telemetry-core-1.5.0.jar.asc
~~~

Verify:

~~~bash
gpg --verify telemetry-core-1.5.0.jar.asc telemetry-core-1.5.0.jar
~~~

If the checksum matches yet GPG reports `BAD signature`, the `.asc` file may belong to another JAR build or was signed with the wrong key. If GPG reports `Good signature` yet the fingerprint is not the project's verified key, the signature is cryptographically valid while the signer's identity is not yet trusted.

Do not generate checksums of `.asc` files, and do not generate `.asc` signatures for checksum sidecar files. Sonatype specifies these exceptions in the publishing requirements. https://central.sonatype.org/publish/requirements/

### If Using central-publishing-maven-plugin

The Maven Central plugin can generate required checksums for files in the bundle; plugin documentation notes it generates supported algorithms such as MD5, SHA1, SHA256, and SHA512 by default. However, the plugin does not automatically fulfill all publishing requirements: sources/Javadoc JARs, GPG signatures, and required POM metadata fields must still be prepared properly. https://central.sonatype.org/publish/publish-portal-maven/

If the plugin generates checksums yet the Portal still reports a mismatch:

1. Confirm the plugin is packaging the exact final file.
2. Check that the plugin does not run before a repackage/relocation/shading step.
3. Check whether any copy/rename step alters the file after the plugin creates sidecars.
4. Generate fresh staging output per the project's build process.
5. Re-run the build and inspect sidecars inside the ZIP, not only inside the module's target directory.

## 13. Computing Expected Paths from GAV to Compare Against the ZIP

For GAV `com.example:telemetry-core:1.5.0`, the path must start with:

~~~text
com/example/telemetry-core/1.5.0/
~~~

You can compute the path prefix in shell:

~~~bash
GROUP_ID="com.example"
ARTIFACT_ID="telemetry-core"
VERSION="1.5.0"

GROUP_PATH="$(printf '%s' "$GROUP_ID" | tr '.' '/')"
EXPECTED_DIR="$GROUP_PATH/$ARTIFACT_ID/$VERSION/"
EXPECTED_JAR="$EXPECTED_DIR$ARTIFACT_ID-$VERSION.jar"

printf 'Expected directory: %s\n' "$EXPECTED_DIR"
printf 'Expected JAR: %s\n' "$EXPECTED_JAR"
~~~

Compare with entries inside the ZIP:

~~~bash
unzip -Z1 central-bundle.zip > bundle-entries.txt
grep -F "$EXPECTED_JAR" bundle-entries.txt
grep -F "$EXPECTED_DIR$ARTIFACT_ID-$VERSION.pom" bundle-entries.txt
~~~

If `grep` does not find the expected file, inspect the actual paths. If multiple files exist with the same GAV/version yet different contents, find the source producing duplicates before uploading.

### Creating a ZIP with the Right Root on Linux/macOS

Assuming the staging directory looks like:

~~~text
staging/
└── com/
    └── example/
        └── telemetry-core/
            └── 1.5.0/
~~~

Run the command from inside `staging`:

~~~bash
cd staging
zip -r ../central-bundle.zip com
~~~

The archive will contain `com/...` at the root. Avoid running from the parent directory with a command compressing `staging/`, because then the top entry becomes `staging/com/...`.

### Creating a ZIP with the Right Root on Windows PowerShell

Run inside the staging directory containing the `com` folder:

~~~powershell
Compress-Archive -Path .\com -DestinationPath ..\central-bundle.zip -Force
~~~

Then inspect again:

~~~powershell
tar -tf ..\central-bundle.zip | Select-Object -First 30
~~~

Do not rely solely on the command that ran; always inspect actual entries in the final archive.

## 14. Checksum and Bundle Preflight for One Artifact

The shell example below checks that the main file and POM have required sidecars. The file list must be adjusted for actual artifacts/classifiers:

~~~bash
set -eu

VERSION_DIR="staging/com/example/telemetry-core/1.5.0"
FILES="
telemetry-core-1.5.0.pom
telemetry-core-1.5.0.jar
telemetry-core-1.5.0-sources.jar
telemetry-core-1.5.0-javadoc.jar
"

for name in $FILES; do
  file="$VERSION_DIR/$name"
  test -s "$file"
  test -s "$file.md5"
  test -s "$file.sha1"
  test -s "$file.asc"

  expected="$(awk '{print tolower($1)}' "$file.sha1")"
  actual="$(sha1sum "$file" | awk '{print tolower($1)}')"
  if [ "$expected" != "$actual" ]; then
    echo "SHA-1 mismatch: $file"
    exit 1
  fi

  gpg --verify "$file.asc" "$file"
done

echo "Artifact files, SHA-1 sidecars and signatures passed"
~~~

This example assumes sidecars have the hash as the first token and the signer's public key has been imported and fingerprint-verified. In a full release pipeline, check MD5 sidecars and SHA-256/SHA-512 if present; verify POM, JAR, sources, and Javadoc individually. If a component has `pom` packaging, library JAR/classifiers are not required.

### Path and File Existence Preflight on PowerShell

~~~powershell
$groupId = "com.example"
$artifactId = "telemetry-core"
$version = "1.5.0"
$groupPath = $groupId.Replace(".", "/")
$versionDir = Join-Path "staging" (Join-Path $groupPath (Join-Path $artifactId $version))

$required = @(
    "$artifactId-$version.pom",
    "$artifactId-$version.jar",
    "$artifactId-$version-sources.jar",
    "$artifactId-$version-javadoc.jar"
)

foreach ($name in $required) {
    $file = Join-Path $versionDir $name
    foreach ($suffix in @("", ".md5", ".sha1", ".asc")) {
        $candidate = "$file$suffix"
        if (-not (Test-Path -LiteralPath $candidate -PathType Leaf)) {
            throw "Missing bundle file: $candidate"
        }
    }

    $expected = (Get-Content -Raw -LiteralPath "$file.sha1").Trim().Split()[0].ToLowerInvariant()
    $actual = (Get-FileHash -Algorithm SHA1 -LiteralPath $file).Hash.ToLowerInvariant()
    if ($expected -ne $actual) {
        throw "SHA-1 mismatch: $file"
    }
}

Write-Output "Required files and SHA-1 checks passed"
~~~

This is a template for a standard JAR library. For multiple modules, repeat checks per each module's own GAV list; do not reuse a single artifactId/version across the entire repository if modules have different coordinates.

## 15. Common Validation Error Diagnostic Table

| Symptom/validation error | Common cause | First check |
| --- | --- | --- |
| Checksum missing | Missing `.md5` or `.sha1` for artifact file | Check sidecars in exact version directory |
| Checksum invalid/mismatch | Sidecar hashes a different file or file changed after sidecar creation | Recompute hash on the file inside the ZIP |
| Signature missing | Missing `.asc` for POM/JAR/classifier | Check each artifact file and its corresponding signature |
| Signature invalid | `.asc` does not match the file or signed with wrong key | Run GPG verify with exact file; verify signer fingerprint |
| Invalid repository layout/path | ZIP has wrapper directory or wrong groupId path | Inspect `unzip -Z1` and root entries |
| Missing POM | No POM in version directory | Verify POM was generated and copied into bundle |
| Incorrect coordinates | POM GAV does not match directory/filename | Read effective POM and compare with bundle path |
| Snapshot version rejected | Version ends with `-SNAPSHOT` | Check release profile and version property |
| Sources/Javadoc missing | Missing required classifiers for JAR project | Check source/javadoc plugins and output files |
| Duplicate/conflicting component | Bundle has multiple entries for same GAV or duplicated copies | Inspect all ZIP entries and staging |
| Parent POM cannot resolve | Child POM references unpublished/wrong-version parent | Check parent GAV and availability |
| POM metadata incomplete | Missing required name/description/url/license/developer/SCM | Inspect final POM inside bundle |

This is a classification scheme for investigation; actual Portal validation wording may vary. Prioritize reading the verbatim error, cited filenames/paths, and deployment ID. Do not apply guesswork fixes when the Portal has pointed to a specific file.

## 16. Handling Inconsistent Coordinates in Multi-Module Releases

A repository may contain a root aggregator, parent POM, multiple JAR modules, and a BOM. Each published component has its own GAV:

| Component | Example GAV | Main files |
| --- | --- | --- |
| Parent | `com.example:telemetry-parent:1.5.0` | `telemetry-parent-1.5.0.pom` |
| Core | `com.example:telemetry-core:1.5.0` | `telemetry-core-1.5.0.jar` and POM |
| HTTP | `com.example:telemetry-http:1.5.0` | `telemetry-http-1.5.0.jar` and POM |
| BOM | `com.example:telemetry-bom:1.5.0` | `telemetry-bom-1.5.0.pom` |

A pre-ZIP release manifest table should look like:

| GAV | Path prefix | Main files | Parent/BOM reference |
| --- | --- | --- | --- |
| `com.example:telemetry-parent:1.5.0` | `com/example/telemetry-parent/1.5.0/` | POM | None |
| `com.example:telemetry-core:1.5.0` | `com/example/telemetry-core/1.5.0/` | JAR + POM | Parent `telemetry-parent:1.5.0` |
| `com.example:telemetry-http:1.5.0` | `com/example/telemetry-http/1.5.0/` | JAR + POM | Parent and core dependency |
| `com.example:telemetry-bom:1.5.0` | `com/example/telemetry-bom/1.5.0/` | POM | Parent if BOM inherits |

Check each module:

1. Read the module's effective GAV.
2. Derive the path prefix from groupId/artifactId/version.
3. Confirm the POM has the right GAV and parent reference.
4. Confirm JAR/POM/classifier filenames have the right version.
5. Confirm sidecars and signatures match every file.
6. Verify inter-module dependencies use exact release versions, with no remaining SNAPSHOTs.
7. Confirm parent/BOM are published in the same bundle or already exist in a repository resolvable by consumers.

Do not assume every module shares the same version merely because of a single release tag. If versioning is independent, manifests and scripts must read each module's actual GAV.

## 17. Inspecting the Bundle Created by the Maven Plugin Before Upload

If using `central-publishing-maven-plugin`, the plugin can create a staging directory and ZIP bundle. You can configure `skipUpload=true` to only generate the bundle and stop before uploading; by default the bundle is located at:

~~~text
target/central-publishing/central-bundle.zip
~~~

This is how to inspect the plugin's own output in CI before sending it to the Portal:

1. Run the build and required packaging steps.
2. Enable `skipUpload=true` for the preflight run.
3. Check logs to obtain the actual ZIP path.
4. Run `unzip -t` or `tar -tf` to inspect the archive.
5. List root entries and compare paths with effective GAVs.
6. Check checksum/signature sidecars inside the ZIP.
7. Only run the actual upload step after preflight passes.

The plugin generates checksums for files in the bundle, yet does not replace preparing sources/Javadoc, GPG signatures, and required POM metadata. If using another plugin version, verify the exact option names and output directories in the documentation for that pinned version. https://central.sonatype.org/publish/publish-portal-maven/

### Avoiding Inspecting a Stale Bundle

Some pipelines preserve artifacts between jobs. If a ZIP from an earlier run remains, logs may point to an old bundle. Store alongside the bundle:

- CI run ID and commit SHA.
- Bundle creation timestamp.
- SHA-256 of the ZIP.
- Expected GAVs and file list.

Before uploading, confirm the ZIP checksum and filename match the artifact produced by the current run. If needed, use a dedicated output directory per run to avoid overwriting or reusing staging.

## 18. Checking Coordinates When Building with Gradle

With Gradle, Maven coordinates are configured in the publication. Do not assume `project.name` or `rootProject.name` always equals the published artifactId.

Example:

~~~kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            groupId = "com.example"
            artifactId = "telemetry-core"
            version = "1.5.0"
            from(components["java"])
        }
    }
}
~~~

In multi-project builds, each subproject can declare its own publication. Inspect `groupId`, `artifactId`, and `version` of every publication instead of reading only root project properties.

You can generate a publication's POM to inspect:

~~~bash
./gradlew generatePomFileForMavenJavaPublication
~~~

The task name depends on the publication name; for another publication name, the task typically takes the form `generatePomFileFor<PublicationName>Publication`. Open the generated POM and compare GAV, packaging, dependencies, and parent/BOM metadata against the bundle path.

Common Gradle pitfalls:

- `artifactId` taken from project name while the release script uses a different module name.
- `version` read from CI environment while the bundle-creation task uses an old property.
- Sources/Javadoc classifier differs from the filename expected by scripts.
- Publication attaches custom artifacts while the ZIP script grabs only the default JAR.
- POM is generated properly yet files were copied from another publication by mistake.

Fix the `MavenPublication` configuration or artifact attachment at the source; do not manually rename files to mask a mismatch.

## 19. Workflow When Portal Validation Fails

When a deployment transitions to `FAILED`:

1. Save the deployment ID, deployment name, timestamp, and all validation errors.
2. Record the specific path/file cited by the Portal in each error.
3. Group errors into checksum, signature, layout, GAV/POM metadata, or dependency/parent.
4. Download/keep the uploaded bundle to compare against the local bundle.
5. Inspect the exact files inside the ZIP, not only files in build directories.
6. Fix build/staging configuration at the source.
7. Create a new bundle and re-run all preflight checks.
8. Create a new deployment following the Portal workflow and monitor status.

Do not swap a sidecar or rename a file inside an already uploaded archive and expect the old deployment to update automatically. A deployment is tied to the uploaded bundle contents; you must upload the fixed bundle as an appropriate new deployment.

### Prioritizing Fixes by Dependency Order

| Order | Check | Why |
| ---: | --- | --- |
| 1 | Effective GAV and version | Wrong GAV invalidates every downstream path/filename |
| 2 | Repository path and ZIP root | Portal must find files at the right locations |
| 3 | POM filename and contents | POM identifies the component and metadata |
| 4 | Artifact filename/classifier | Identifies the exact published binary |
| 5 | Checksum sidecars | Hashes must be computed from the exact files |
| 6 | PGP signatures | Signatures must belong to the exact final files |
| 7 | Dependency/parent availability | Consumers must be able to resolve the effective model |

If the path is wrong, do not waste time fixing checksums on files sitting in the wrong folder. If the GAV is wrong, fix the GAV first and then regenerate paths, filenames, checksums, and signatures.

## 20. If an Error Is Discovered After Publishing

Maven Central preserves the immutability of published components. Sonatype does not modify or delete already published releases under normal procedures. If a published version has wrong checksums, POM, or artifact contents:

1. Do not try to re-upload different files under the same GAV/version.
2. Determine the scope of impact: POM, JAR, classifiers, dependencies, or metadata.
3. Prepare a new version according to your project's versioning policy.
4. Fix the build/POM/bundle and run full preflight checks.
5. Publish the new version and run consumer verification.
6. Notify users about the affected version and the replacement version.

For example, if `1.5.0` was published with wrong JAR contents, release a patch such as `1.5.1` when appropriate under Semantic Versioning. Do not edit sidecars locally and expect the public repository to replace old content. https://central.sonatype.org/publish/requirements/immutability/

## 21. Final Checklist Before Uploading the Bundle

Check off every item for every component in the release:

- [ ] Effective `groupId`, `artifactId`, `version` are accurate.
- [ ] Version does not end with `-SNAPSHOT`.
- [ ] Parent POM/BOM references have accurate GAVs and are resolvable.
- [ ] GroupId is converted into the right directory path.
- [ ] ArtifactId/version folders match the GAV.
- [ ] POM filename is `<artifactId>-<version>.pom`.
- [ ] JAR/classifiers/extensions match the actual publication.
- [ ] Sources/Javadoc are present for library packaging as required.
- [ ] Each artifact file has valid `.md5` and `.sha1`.
- [ ] `.sha256`/`.sha512` are present if policy requires or build generated them.
- [ ] Each artifact file has a corresponding `.asc`.
- [ ] Hashes were computed from the exact final bytes.
- [ ] GPG verify succeeds and signer fingerprint is verified.
- [ ] ZIP extracts cleanly and has no wrapper directory.
- [ ] ZIP entries contain no stale files, duplicates, or modules outside the release.
- [ ] SHA-256 of artifacts in build, staging, and extracted ZIP match.
- [ ] ZIP SHA-256 and CI run/commit are recorded.

If any item fails, stop before uploading. Do not use Portal validation as a trial substitute for local preflight checks.

## 22. Self-Check Exercises

**Question 1.** A POM declares `com.example:telemetry-core:1.5.0`. Which version directory path is right?

*Answer:* `com/example/telemetry-core/1.5.0/`.

**Question 2.** A ZIP extracts to `central-bundle/com/example/...`. Where is the error?

*Answer:* There is a `central-bundle` wrapper directory at the root. The ZIP must be created so `com/` sits directly at the archive root.

**Question 3.** An SHA-1 sidecar is valid in `target/classes` yet wrong inside the ZIP. What should you check?

*Answer:* Whether the file was altered/miscopied after checksum generation, whether staging holds stale files, and whether the ZIP was built from the right staging directory.

**Question 4.** A module POM does not declare groupId/version directly. Can you conclude the POM is broken?

*Answer:* No. Those values may be inherited from a parent. Inspect the effective POM.

**Question 5.** A `.sha1` sidecar contains a 32-character hash. What is suspicious?

*Answer:* SHA-1 requires 40 hex characters; 32 characters is the typical length of MD5. Check whether the sidecar was generated with the wrong algorithm or captured wrong output.

**Question 6.** Do you need to create `.sha1.asc` for a `.sha1` file?

*Answer:* No. Checksum sidecars do not need `.asc` signatures; `.asc` files also do not need checksum sidecars.

**Question 7.** Module `telemetry-http` uses its own version `1.5.2`, while core uses `1.5.0`. Can both be placed in the `1.5.0` version folder?

*Answer:* No. Each component must sit in the version directory and have filenames matching its actual GAV.

**Question 8.** The Portal reports checksum mismatch even though sidecars are right in build output. Where should you check next?

*Answer:* The staging directory and the files extracted from the ZIP; confirm the exact current bundle was uploaded and no step altered files after checksums were created.

**Question 9.** Release `1.5.0` is already published, yet the JAR has wrong contents. Can you re-upload the same GAV to replace it?

*Answer:* No. Published releases are immutable; release a new version and instruct consumers to upgrade.

## 23. Official References

- Sonatype Central — Publishing Requirements (checksums, GPG signatures, POM coordinates): https://central.sonatype.org/publish/requirements/
- Sonatype Central — Uploading a Deployment Bundle (ZIP root and Maven repository layout): https://central.sonatype.org/publish/publish-portal-upload/
- Sonatype Central — Publishing with the Maven Plugin (skipUpload, staging, checksums): https://central.sonatype.org/publish/publish-portal-maven/
- Sonatype Central — Immutability of Published Components: https://central.sonatype.org/publish/requirements/immutability/
- Apache Maven — Maven Repository Layout (groupId path, artifact filename, classifier, extension): https://maven.apache.org/repository/layout.html
- Apache Maven — Maven Artifacts and Coordinates: https://maven.apache.org/repositories/artifacts.html
- Apache Maven — Naming Conventions of Maven Coordinates: https://maven.apache.org/guides/mini/guide-naming-conventions.html

**Key takeaway:** Diagnose in the order GAV → repository path → filename/classifier → checksum → signature → consumer resolution. The bundle must extract directly according to Maven Repository Layout; checksums and signatures must be computed from the exact final files; POM, path, and filenames must all describe the same coordinates. Once a release is public, publish a new version to fix mistakes rather than trying to overwrite old artifacts.
