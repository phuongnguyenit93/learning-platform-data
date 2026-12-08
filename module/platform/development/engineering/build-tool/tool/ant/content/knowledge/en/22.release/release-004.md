# Generating Checksums and Product Provenance Information

When releasing a Java product, you need to provide recipients with a way to verify whether a downloaded file has been altered and understand which source code, dependencies, and build process produced the artifact. Apache Ant can compute checksums for artifacts, write build metadata into manifests or separate info files, and invoke signing tools or CI provenance generators.

These pieces of information serve different purposes:

- **Checksum** is a hash value of file contents used to detect data differing from the computed original.
- **Digital signature** confirms the artifact was signed with a corresponding private key; recipients verify the signature using a trusted public key.
- **Build metadata** describes the version, commit, timestamp, and tools that produced the artifact.
- **SBOM** lists components and dependencies included in the product.
- **Build provenance/attestation** records input sources, the builder, and the process that produced the artifact, typically signed or protected by the build platform.

A SHA-256 value alone does not prove who built an artifact or which repository it came from. To obtain trustworthy provenance information, combine checksums with appropriate metadata, signatures, and provenance.

## 1. Checksums and Their Role in Releases

A checksum is the output of a cryptographic hash function computed over every byte of a file. If the file content changes, the checksum is virtually guaranteed to change as well. Recipients can recompute the checksum after downloading an artifact and compare it against the value published by the issuer.

Example of a JAR file and SHA-256 checksum:

```text
inventory-2.4.0.jar
inventory-2.4.0.jar.sha256
```

The `.sha256` file can contain the hash value of the JAR. If the recomputed value matches, the inspected file contents are identical to the contents used to generate the checksum.

### 1.1. Choosing a Hash Algorithm

Common algorithms:

| Algorithm | Characteristics | Recommendation |
|---|---|---|
| MD5 | Fast but has known collision vulnerabilities | Do not use for securing release artifacts |
| SHA-1 | Practical collision attacks exist | Avoid for new security checksums |
| SHA-256 | Part of SHA-2, widely supported in modern JDKs and OS tools | Suitable default choice for release checksums |
| SHA-512 | Part of SHA-2, produces a longer digest than SHA-256 | Can be used when policy or distribution systems require it |

For release artifacts, explicitly specify `SHA-256` or a stronger algorithm rather than relying on task defaults. Ant's `<checksum>` task may default to MD5 if `algorithm` is not specified, so set `algorithm="SHA-256"` explicitly.

### 1.2. What Does a Checksum Prove?

A checksum is useful when the recipient already has a trustworthy hash value to compare against. It detects transmission errors, corrupted files, or content modified relative to the reference digest.

However, if an attacker replaces both the JAR and the checksum file downloaded from the same untrusted source, the two files may still match. A checksum does not authenticate the publisher's identity. To authenticate origin, you need digital signatures or attestations verified by a trusted key or organization.

## 2. Computing Checksums With Ant's `<checksum>` Task

Ant provides the `<checksum>` task to compute digests for a single file or a set of files. Results can be stored in an Ant property, written to a checksum file next to the artifact, or placed in a separate directory.

### 2.1. Computing a Checksum and Storing It in a Property

Example computing SHA-256 for a JAR:

```xml
<target name="calculate-checksum">
    <checksum file="build/dist/inventory.jar"
              algorithm="SHA-256"
              property="inventory.sha256"/>

    <echo message="SHA-256: ${inventory.sha256}"/>
</target>
```

The `property` attribute receives the computed digest value. This is suitable when you need the checksum in a later step, to write into manifest metadata, or to generate a combined checksum file.

Do not use `property` to overwrite checksums of multiple artifacts into the same property name. Ant properties are immutable under first-definition-wins semantics; use distinct names for each artifact or create corresponding checksum files.

### 2.2. Creating a Sidecar Checksum Alongside the Artifact

If `property` is not specified, the task can write the checksum to a separate file. Use `fileext` to specify the desired extension:

```xml
<target name="checksum-jar">
    <checksum file="build/dist/inventory.jar"
              algorithm="SHA-256"
              fileext=".sha256"/>
</target>
```

The task creates a checksum file matching the artifact, such as `inventory.jar.sha256`. You can use `todir` to place checksum files in a separate directory instead of alongside each artifact.

### 2.3. Generating Checksums for Multiple Artifacts Using a FileSet

The `<checksum>` task supports nested `<fileset>`. Example creating SHA-256 sidecars for JARs and ZIPs in the release directory:

```xml
<target name="checksum-release-artifacts">
    <mkdir dir="build/checksums"/>

    <checksum algorithm="SHA-256"
              fileext=".sha256"
              todir="build/checksums">
        <fileset dir="build/dist">
            <include name="*.jar"/>
            <include name="*.zip"/>
        </fileset>
    </checksum>
</target>
```

Ant computes the checksum for each selected resource and writes output files into `todir` with matching structure. Select only final artifacts to be released; avoid including the checksum directory inside the input FileSet itself.

### 2.4. Important Attributes of `<checksum>`

| Attribute | Meaning |
|---|---|
| `file` | Single file to compute or verify checksum for |
| `todir` | Destination directory for writing checksum files when processing a set of files |
| `algorithm` | Hash algorithm name, e.g., `SHA-256` |
| `provider` | Java Cryptography Architecture provider name if a specific provider must be selected |
| `fileext` | Checksum file extension, e.g., `.sha256` |
| `property` | Ant property name receiving the computed digest for the file |
| `verifyproperty` | Property name receiving the result of verifying the checksum against an existing sidecar file |
| `totalproperty` | Property receiving the combined checksum for a set of files when used with a FileSet |
| `forceOverwrite` | Allows overwriting checksum files even if modification time checks indicate no update is needed |
| `readbuffersize` | Buffer size for reading data to compute checksum |

Specific attributes and their combinations should follow the Ant documentation for the version in use. In release builds, the simplest approach is specifying `algorithm`, `file` or `fileset`, and `property` or `todir` as appropriate.

## 3. Verifying Checksums With Ant

The `<checksum>` task can check an artifact against a previously generated sidecar checksum. Use `verifyproperty` to capture the verification result:

```xml
<target name="verify-jar-checksum">
    <checksum file="build/dist/inventory.jar"
              algorithm="SHA-256"
              fileext=".sha256"
              verifyproperty="inventory.checksum.valid"/>

    <condition property="inventory.checksum.matches">
        <equals arg1="${inventory.checksum.valid}" arg2="true"/>
    </condition>

    <fail unless="inventory.checksum.matches"
          message="SHA-256 verification failed for inventory.jar"/>
</target>
```

The task reads the `inventory.jar.sha256` sidecar, recomputes the JAR's digest, and sets the verification result in `inventory.checksum.valid`. The subsequent condition checks that value; if it does not match, `<fail>` stops the build.

Do not write `<fail unless="inventory.checksum.valid">` to check a true/false result. Ant's `unless` checks whether a property is set at all; a property with string value `false` still exists. Perform an explicit value comparison as in the example above.

### 3.1. Verifying With OS Tools

Artifact recipients can compute SHA-256 themselves using standard tools.

Linux:

```bash
sha256sum inventory-2.4.0.jar
```

macOS:

```bash
shasum -a 256 inventory-2.4.0.jar
```

Windows PowerShell:

```powershell
Get-FileHash .\inventory-2.4.0.jar -Algorithm SHA256
```

Compare the full digest string against the value provided by the publisher. Do not compare only the first or last few characters.

### 3.2. Creating a `SHA256SUMS` File in Standard Format

Some tools like `sha256sum -c` expect a checksum file formatted as digest, two spaces, then filename. You can generate a combined file by capturing digests into properties and writing artifact filenames:

```xml
<target name="write-sha256sums">
    <checksum file="build/dist/inventory.jar"
              algorithm="SHA-256"
              property="inventory.sha256"/>
    <checksum file="build/dist/inventory-sources.zip"
              algorithm="SHA-256"
              property="sources.sha256"/>

    <echo file="build/dist/SHA256SUMS"
          message="${inventory.sha256}  inventory.jar"/>
    <echo file="build/dist/SHA256SUMS"
          append="true"
          message="${sources.sha256}  inventory-sources.zip"/>
</target>
```

The output file looks like:

```text
<sha256-of-inventory-jar>  inventory.jar
<sha256-of-sources-zip>  inventory-sources.zip
```

The angle-bracketed strings above are illustrative placeholders; Ant writes actual hash values. On Linux, recipients can place the JAR, ZIP, and `SHA256SUMS` in the same directory and run:

```bash
sha256sum -c SHA256SUMS
```

On macOS you can use:

```bash
shasum -a 256 -c SHA256SUMS
```

On Windows, use `Get-FileHash` for each file and compare with the digests in the list, or use a tool compatible with this checksum format.

Filenames in `SHA256SUMS` are resolved relative to the directory from which the check command is run. Distribute the checksum file alongside the artifacts and instruct recipients to run the command from the proper directory.

## 4. Generating Provenance Metadata in the Build

Checksums only describe artifact contents. For recipients to know where an artifact came from, the build should record version and input source identification information.

Useful fields typically include:

| Field | Example | Purpose |
|---|---|---|
| Artifact name | `inventory` | Identify the product |
| Version | `2.4.0` | Identify the release |
| Repository | `https://example.org/scm/inventory.git` | Indicate source code origin |
| Commit | `8c12...` | Pinpoint the specific revision built |
| Build ID | `release-2026.11.12.4` | Link artifact to a CI run |
| Build time | UTC timestamp | Support investigation and historical correlation |
| Builder | Workflow/runner name or build system | Identify environment that produced the artifact |
| Toolchain | JDK and Ant versions | Help reproduce the environment |
| Dependencies | Resolved dependency versions | Show build input components |
| Artifact digest | SHA-256 | Bind metadata to exact artifact bytes |

Not every piece of information needs to go into the manifest. Some can be placed in the manifest for quick inspection, while more detailed information goes into `build-info.properties`, an SBOM, or provenance attestation.

### 4.1. Receiving Commit and Build ID From CI

A straightforward approach is requiring the pipeline to pass identifying values into Ant:

```bash
ant -Dapp.version=2.4.0 \
    -Dsource.repository=https://example.org/scm/inventory.git \
    -Dsource.revision=8c12f4a... \
    -Dbuild.id=release-2026.11.12.4 \
    package
```

In Windows PowerShell, you can write the same command on one line or use backticks for line continuation. The commit value should be the full commit checked out by the pipeline; do not use a branch label like `main` as an immutable source identifier.

If the build is run locally, you can set appropriate default properties or require the caller to pass them. For official releases, have CI supply the revision and build ID from that exact checkout/build run to avoid misidentifying the source.

### 4.2. Writing `build-info.properties`

You can create a build information file alongside the artifact:

```xml
<target name="write-build-info">
    <fail unless="app.version"
          message="app.version is required for a release."/>
    <fail unless="source.revision"
          message="source.revision must identify the source commit."/>
    <fail unless="build.id"
          message="build.id must identify this build run."/>

    <echo file="build/dist/build-info.properties">
artifact.name=inventory
artifact.version=${app.version}
source.repository=${source.repository}
source.revision=${source.revision}
build.id=${build.id}
build.time=${build.timestamp}
build.ant.version=${ant.version}
build.java.version=${java.version}
    </echo>
</target>
```

The `build.timestamp` property must be provided by the pipeline or declared earlier in the build. You can use a UTC timestamp supplied by CI so systems share a single time standard. Avoid local time without a timezone if metadata must be compared across regions.

If `source.repository` is not mandatory in every environment, validate it similarly or record `unknown` explicitly per policy. Avoid recording sensitive information such as repository URLs containing tokens, passwords, or credentials.

### 4.3. Writing Metadata Into the JAR Manifest

The manifest can contain several quick-identification fields:

```xml
<jar destfile="build/dist/inventory.jar"
     basedir="build/classes">
    <manifest>
        <attribute name="Main-Class" value="com.example.app.Main"/>
        <attribute name="Implementation-Title" value="inventory"/>
        <attribute name="Implementation-Version" value="${app.version}"/>
        <attribute name="Build-Revision" value="${source.revision}"/>
        <attribute name="Build-Id" value="${build.id}"/>
        <attribute name="Build-Jdk" value="${java.version}"/>
        <attribute name="Build-Ant" value="${ant.version}"/>
    </manifest>
</jar>
```

The headers `Build-Revision`, `Build-Id`, `Build-Jdk`, and `Build-Ant` are custom project-defined metadata. Recipients can read them with `jar` or the `java.util.jar.Manifest` API.

The manifest is not cryptographic proof of origin: anyone who can modify a JAR can also modify its manifest. Use it for identification and investigation support, not as a substitute for signatures or provenance attestations.

## 5. Collecting Commit and Toolchain Information

A build can record the Git revision and tool versions, but must ensure values are collected from the right checkout.

### 5.1. Passing Revision From the Pipeline

CI usually already knows the checked-out commit and can pass it via `-Dsource.revision`. This avoids having the build file guess a branch or pick up a commit from another repository in the working directory.

If you want to obtain the revision directly using Git, you can invoke the command from Ant:

```xml
<target name="read-source-revision">
    <exec executable="git"
          dir="${basedir}"
          failonerror="true"
          outputproperty="source.revision">
        <arg value="rev-parse"/>
        <arg value="HEAD"/>
    </exec>
</target>
```

This target assumes Git is installed and `${basedir}` is the right working tree. For release builds, a CI-supplied revision is usually clearer and can be cross-checked against pipeline checkout records.

### 5.2. Recording the Toolchain

Ant provides several system properties such as `ant.version`, `ant.java.version`, and `java.version`. You can write them into build info so recipients know the execution environment.

```xml
<echo message="Ant version: ${ant.version}"/>
<echo message="Ant Java version: ${ant.java.version}"/>
<echo message="Runtime Java version: ${java.version}"/>
```

These properties describe the JVM running Ant. If the project forks a different JVM to compile or run tests, record that JDK version separately; Ant's `java.version` is not necessarily the child JVM's version.

## 6. SBOM and Provenance Attestation

Build metadata, SBOMs, and provenance are often distributed together but answer different questions.

| Document | Question answered |
|---|---|
| `build-info.properties` | Which version/commit/build ID produced this artifact? |
| Checksum | Do file contents match the published digest? |
| Digital signature | Was the artifact signed by a key the recipient trusts? |
| SBOM | Which components or dependencies does the artifact contain or depend on? |
| Provenance attestation | Which builder created the artifact, from which sources/materials, and through what process? |

### 6.1. SBOM

An SBOM (Software Bill of Materials) is an inventory of software components in a product. Common formats include CycloneDX and SPDX. An SBOM can record package names, versions, suppliers, licenses, dependency relationships, and identifiers such as PURL.

Ant does not automatically generate a complete SBOM using only `<checksum>` or `<jar>`. You can integrate an SBOM generation tool suited to the project's dependency ecosystem and store the output next to the artifact:

```text
dist/
├── inventory.jar
├── inventory.jar.sha256
├── inventory.cdx.json
└── build-info.properties
```

If the SBOM is generated before packaging, ensure it describes the exact set of dependencies actually present in the artifact. For dependencies resolved with Ivy, dependency reports can serve as an input data source, though an Ivy report is not by itself a standard CycloneDX or SPDX SBOM.

### 6.2. Provenance Attestation

Provenance describes the relationship between an artifact, its input sources, and the build process. Useful provenance typically contains:

- Artifact digest to uniquely identify the product.
- Source repository and immutable commit.
- Builder identity or workflow that executed the build.
- Build type and key parameters.
- Materials/dependencies used.
- Timestamp and execution environment details.

Formats and frameworks such as SLSA provenance provide machine-verifiable structures for this information. Ant can produce metadata or invoke an attestation generator, but a self-written properties file does not automatically become verified provenance. Have the CI platform or dedicated tooling generate and sign attestations based on actual pipeline execution details.

## 7. Signing Artifacts With Detached Signatures

To authenticate release origin, JARs can be signed with OpenPGP or an organization's artifact signing system. With GnuPG, a detached signature is typically generated as a separate file:

```bash
gpg --armor --detach-sign --output inventory.jar.asc inventory.jar
```

Recipients verify with:

```bash
gpg --verify inventory.jar.asc inventory.jar
```

A valid signature result only authenticates identity when the recipient has verified the public key's fingerprint and trusts that key. Do not rely solely on a `Good signature` line without confirming the key belongs to the expected publisher.

### 7.1. Invoking the Signing Tool From Ant

GnuPG can be integrated into a release target via the `<exec>` task:

```xml
<target name="sign-artifact" depends="package">
    <exec executable="gpg" failonerror="true">
        <arg value="--batch"/>
        <arg value="--armor"/>
        <arg value="--detach-sign"/>
        <arg value="--output"/>
        <arg file="${dist.dir}/inventory.jar.asc"/>
        <arg file="${dist.dir}/inventory.jar"/>
    </exec>
</target>
```

The example assumes GnuPG is installed, the signing key is securely configured in a keyring or signing agent, and the process has permission to use the key. Do not store private keys or passphrases in `build.xml`, the repository, manifests, or logs. In CI, prefer a secret store, signing service, or platform-managed signing mechanism.

### 7.2. Signing and Checksum Order

A common workflow:

1. Finalize the JAR, ZIP, and SBOM.
2. Sign artifacts requiring authentication.
3. Compute checksums for the final distributed files, including detached signatures if you want transfer verification for signatures too.
4. Generate provenance attestation bound to the artifact digest and build details.
5. Re-verify signatures and checksums before publishing to the release repository.

Do not modify an artifact after signing. If a JAR changes by even a single byte after signing, the old detached signature will no longer verify. If you modify the artifact, re-sign and regenerate checksums.

## 8. Ant Release Workflow Example

The following example combines JAR creation, writing build info, generating checksums, and invoking GnuPG to sign the artifact. Source identification properties are passed from CI.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="inventory-release" default="release" basedir=".">

    <property name="app.name" value="inventory"/>
    <property name="app.version" value="2.4.0"/>
    <property name="build.dir" location="${basedir}/build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>

    <target name="check-release-metadata">
        <fail unless="source.repository"
              message="source.repository is required for a release."/>
        <fail unless="source.revision"
              message="source.revision is required for a release."/>
        <fail unless="build.id"
              message="build.id is required for a release."/>
        <fail unless="build.timestamp"
              message="build.timestamp is required for a release."/>
    </target>

    <target name="prepare-dist" depends="check-release-metadata">
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="package" depends="prepare-dist">
        <jar destfile="${dist.dir}/${app.name}-${app.version}.jar"
             basedir="${classes.dir}">
            <manifest>
                <attribute name="Main-Class" value="com.example.app.Main"/>
                <attribute name="Implementation-Title" value="${app.name}"/>
                <attribute name="Implementation-Version" value="${app.version}"/>
                <attribute name="Build-Revision" value="${source.revision}"/>
                <attribute name="Build-Id" value="${build.id}"/>
                <attribute name="Build-Jdk" value="${java.version}"/>
                <attribute name="Build-Ant" value="${ant.version}"/>
            </manifest>
        </jar>
    </target>

    <target name="write-build-info" depends="package">
        <echo file="${dist.dir}/build-info.properties">
artifact.name=${app.name}
artifact.version=${app.version}
source.repository=${source.repository}
source.revision=${source.revision}
build.id=${build.id}
build.timestamp=${build.timestamp}
build.ant.version=${ant.version}
build.java.version=${java.version}
        </echo>
    </target>

    <target name="sign" depends="write-build-info">
        <exec executable="gpg" failonerror="true">
            <arg value="--batch"/>
            <arg value="--armor"/>
            <arg value="--detach-sign"/>
            <arg value="--output"/>
            <arg file="${dist.dir}/${app.name}-${app.version}.jar.asc"/>
            <arg file="${dist.dir}/${app.name}-${app.version}.jar"/>
        </exec>
    </target>

    <target name="checksums" depends="sign">
        <checksum file="${dist.dir}/${app.name}-${app.version}.jar"
                  algorithm="SHA-256"
                  property="artifact.sha256"/>
        <checksum file="${dist.dir}/${app.name}-${app.version}.jar.asc"
                  algorithm="SHA-256"
                  property="signature.sha256"/>
        <checksum file="${dist.dir}/build-info.properties"
                  algorithm="SHA-256"
                  property="buildinfo.sha256"/>

        <echo file="${dist.dir}/SHA256SUMS"
              message="${artifact.sha256}  ${app.name}-${app.version}.jar"/>
        <echo file="${dist.dir}/SHA256SUMS"
              append="true"
              message="${signature.sha256}  ${app.name}-${app.version}.jar.asc"/>
        <echo file="${dist.dir}/SHA256SUMS"
              append="true"
              message="${buildinfo.sha256}  build-info.properties"/>
    </target>

    <target name="release" depends="checksums">
        <echo message="Release artifacts prepared in ${dist.dir}"/>
    </target>

</project>
```

The `source.repository`, `source.revision`, `build.id`, and `build.timestamp` properties must be passed from the pipeline, for example:

```bash
ant \
  -Dsource.repository=https://example.org/scm/inventory.git \
  -Dsource.revision=8c12f4a... \
  -Dbuild.id=release-2026.11.12.4 \
  -Dbuild.timestamp=2026-11-12T09:30:00Z \
  release
```

The example focuses on the release step; the `package` target assumes `build/classes` is already compiled. Add compile/test dependencies and SBOM generation using your project's tooling before signing if those steps are part of the release workflow.

## 9. Inspecting Release Outputs

After the target finishes, the distribution directory may look like:

```text
build/dist/
├── inventory-2.4.0.jar
├── inventory-2.4.0.jar.asc
├── build-info.properties
└── SHA256SUMS
```

Verify checksums:

```bash
sha256sum -c SHA256SUMS
```

Verify signature:

```bash
gpg --verify inventory-2.4.0.jar.asc inventory-2.4.0.jar
```

Then verify the signing key's fingerprint against a trusted published source. Read metadata inside the JAR:

```bash
unzip -p inventory-2.4.0.jar META-INF/MANIFEST.MF
```

Inspect `build-info.properties` to reconcile the commit, build ID, version, and timestamp with the CI run. If an SBOM and provenance attestation exist, verify them using their corresponding formats and tools.

## 10. Common Mistakes

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Digest differs from published value | Artifact is corrupted, altered, or checksum belongs to another version | Re-download from official source, verify name/version, and recompute digest |
| Task uses MD5 when SHA-256 is needed | `algorithm` was not specified | Set `algorithm="SHA-256"` explicitly |
| `verifyproperty` returns false | Stale sidecar, wrong algorithm, or artifact changed | Regenerate checksum from final artifact and verify `fileext` |
| Checksum property has no value | Wrong property name, task did not run, or input file missing | Check target dependencies, paths, and Ant logs |
| Checksum file not written | Target directory does not exist or lacks write permission | Create `todir` with `<mkdir>` and check filesystem permissions |
| Checksum list fails verification with `sha256sum -c` | Format or file path does not match tool convention | Use `digest  filename` format and run command from artifact directory |
| Build info records wrong commit | Pipeline passed wrong revision or build file read from another working tree | Obtain revision from actual checkout and link to build ID |
| Manifest has metadata but origin cannot be verified | Manifest is editable data, not a signature | Sign artifact and verify public key or use provenance attestation |
| Signature invalid after packaging | Artifact modified after signing or wrong signature used | Finalize artifact first, re-sign after any changes |
| `gpg` cannot sign in CI | Keyring/agent not configured or runner lacks permission to use key | Configure signing service or secret store; do not put private keys in repository |
| SBOM does not match artifact | SBOM generated from a different dependency graph or before package changes | Generate SBOM from exact release dependencies/artifact and record tool version |

## 11. Principles for Protecting Provenance Information

- Never record private keys, passphrases, tokens, or passwords in manifests, build info, or checksum files.
- Do not use `user.name` or home paths as proof of builder identity; these are mutable environment details.
- Use full commits, repository URIs, and immutable build IDs to identify input sources.
- Record resolved dependencies and toolchain versions used to build the artifact.
- Generate checksums after all artifact modifications are complete.
- Sign the final artifact and verify key fingerprints via a trusted channel.
- Store SBOM and provenance alongside the artifact or in a traceable release system.
- Keep build logs and attestations linked to the same build ID.
- Do not treat self-written metadata files as cryptographic proof unless signed or verified by a trusted builder.

## 12. Release Checklist

- [ ] Final artifacts for distribution have been identified.
- [ ] SHA-256 or stronger algorithm selected and declared explicitly in `<checksum>`.
- [ ] Sidecars or `SHA256SUMS` generated for the exact final artifacts.
- [ ] Checksums verified using Ant or an independent tool.
- [ ] Build info accurately records version, repository, commit, and build ID.
- [ ] Toolchain and build timestamp recorded using consistent conventions.
- [ ] Manifest contains only appropriate metadata, no secrets.
- [ ] SBOM accurately describes dependencies of the released artifact.
- [ ] Provenance attestation binds the digest to the actual source and builder.
- [ ] Artifact signed after all content changes are complete.
- [ ] Signature verified using a trusted public key and fingerprint.
- [ ] Checksums recomputed after signing if the checksum list includes signatures.
- [ ] Artifact, checksum, signature, SBOM, and provenance stored under the same build ID or release record.

Generating checksums and provenance information is an important step in a verifiable release process. Ant handles computing digests, generating manifests, and recording build metadata well; digital signatures, SBOMs, and provenance attestations add evidence of publisher, composition, and build process. When combining these layers and verifying them before distribution, recipients can verify both the integrity and origin of the product.

References: [Apache Ant Manual — Checksum Task](https://ant.apache.org/manual/Tasks/checksum.html), [Apache Ant Manual — Manifest Task](https://ant.apache.org/manual/Tasks/manifest.html), [SLSA — Provenance](https://slsa.dev/spec/v1.0/provenance), and [CycloneDX Specification](https://cyclonedx.org/specification/).
