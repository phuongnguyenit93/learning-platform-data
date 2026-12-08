# Verifying Checksums of Files and Distribution Packages

When building a Java application, the output is typically packaged as a JAR, WAR, ZIP, or distribution directory. Before delivering the artifact to users, servers, or another CI/CD step, you need a way to verify that the received file matches the file originally produced.

A checksum is a value computed from a file's contents using a hash algorithm. Whenever the content changes, the checksum normally changes as well. Apache Ant provides the `<checksum>` task to compute checksums, write the value to a separate file or property, and verify whether a file matches a stored checksum.

## 1. What Are Checksums Used For?

Checksums help detect file corruption or modification during storage, copying, downloading, and distribution. For example, after creating `app.zip`, the build can also generate `app.zip.sha256` containing the SHA-256 checksum. The recipient downloads both files and uses Ant to verify them.

```text
Build source
    |
    v
Package app.zip
    |
    v
Calculate SHA-256
    |
    +----> app.zip
    |
    +----> app.zip.sha256
                |
                v
       Transfer / publish
                |
                v
       Verify received file
                |
          +-----+-----+
          |           |
        Match       Mismatch
          |           |
       Continue      Fail
```

A checksum does not encrypt a file or hide its contents. Nor does it by itself prove who produced the artifact. If someone can alter both the artifact and the checksum file, they can compute a new checksum for the modified file. To authenticate the publisher, combine digital signatures or a trusted metadata distribution channel.

## 2. Choosing a Hash Algorithm

The `<checksum>` task supports digest algorithms provided by the Java runtime via `MessageDigest`. For new distribution packages, explicitly specify `SHA-256` rather than relying on the task's default.

| Algorithm | Characteristics | Recommendation |
|---|---|---|
| MD5 | Fast, common in legacy systems, but no longer secure against collision attacks | Use only when legacy compatibility is required; do not use for security assurances |
| SHA-1 | Practical collision attacks exist | Avoid for new artifacts |
| SHA-256 | Part of the SHA-2 family, widely supported | Suitable default choice for distribution checksums |
| SHA-512 | Part of the SHA-2 family, longer digest than SHA-256 | Can be used when required by system policy |

In Ant, the algorithm name is passed via the `algorithm` attribute, for example `algorithm="SHA-256"`. The algorithm must be supported by the JDK and security provider running Ant.

## 3. Computing a Checksum for One File into a Property

If you only need the checksum for logging, comparison, or passing to another task, use the `property` attribute:

```xml
<target name="calculate-checksum">
    <checksum file="dist/app.zip"
              algorithm="SHA-256"
              property="artifact.sha256"/>
    <echo message="SHA-256: ${artifact.sha256}"/>
</target>
```

`file` specifies the file to hash. `algorithm` selects the hash algorithm. `property` is the property name where Ant stores the computed checksum result.

When using `property`, the task stores the result in a property instead of creating a checksum file alongside the artifact. This is suitable when the value is used only within the same build, such as logging, generating metadata, or passing to another task.

Ant properties are immutable. If the same property was already set earlier, subsequent computations will not overwrite the old value. When computing multiple checksums within the same build, use distinct property names for each artifact or run a fresh build flow.

## 4. Creating a Checksum File Alongside the Artifact

To distribute a checksum with a package, use the `fileext` attribute:

```xml
<target name="write-checksum">
    <checksum file="dist/app.zip"
              algorithm="SHA-256"
              fileext=".sha256"/>
</target>
```

For `dist/app.zip`, Ant creates the corresponding checksum file `dist/app.zip.sha256`. The `fileext` attribute specifies the checksum file's extension. Use clear and consistent naming across the project, such as `.sha256` for SHA-256.

The checksum sidecar must be stored and published together with the artifact. If you keep only the artifact and omit the checksum file, recipients will have no reference value to verify integrity after downloading.

Do not manually edit the checksum file after generation. If the artifact is repackaged, metadata inside the ZIP is changed, or extra files are written into a JAR, recompute the checksum from the final artifact.

## 5. Computing Checksums for Multiple Files in a Distribution Package

When the `dist` directory contains multiple artifacts, you can use a `fileset` to select the file set and the `todir` attribute to write checksums into a target directory:

```xml
<target name="checksum-all">
    <checksum todir="dist/checksums"
              algorithm="SHA-256"
              fileext=".sha256">
        <fileset dir="dist">
            <include name="*.jar"/>
            <include name="*.zip"/>
            <include name="*.war"/>
        </fileset>
    </checksum>
</target>
```

Here, `fileset` selects artifacts with the specified extensions. `checksum` computes the digest for each file. `todir` specifies where to write the checksum files, and `fileext` defines the extension. Ant preserves appropriate relative path relationships from the source files when creating outputs in the checksum directory.

If you do not need to separate checksums into a dedicated directory, you can use `fileext` without `todir` to create sidecars beside each artifact. Pick one consistent convention so recipients know where to find checksums.

Do not include previously generated `.sha256` files in the input `fileset` if the goal is to hash only artifacts. The example above includes only JAR, ZIP, and WAR files so sidecars are not selected again.

## 6. Verifying a File with `verifyproperty`

The `<checksum>` task can verify the current file against a stored checksum. Use `verifyproperty` to receive the verification result in a property:

```xml
<target name="verify-artifact">
    <checksum file="dist/app.zip"
              algorithm="SHA-256"
              fileext=".sha256"
              verifyproperty="artifact.checksum.matches"/>

    <condition property="artifact.checksum.valid">
        <equals arg1="${artifact.checksum.matches}" arg2="true"/>
    </condition>

    <fail unless="artifact.checksum.valid"
          message="SHA-256 verification failed for dist/app.zip"/>

    <echo message="Artifact checksum verified."/>
</target>
```

Execution flow:

1. Ant reads `dist/app.zip` and its corresponding checksum file `dist/app.zip.sha256`.
2. The task recomputes the checksum using SHA-256.
3. The comparison result is placed in the `artifact.checksum.matches` property as `"true"` or `"false"`.
4. The `<condition>` task sets `artifact.checksum.valid` only when the result equals the string `"true"`.
5. The `<fail>` task fails the build if the valid property has not been set.

Important point: Ant's classic `if` and `unless` check whether a property is set, not its boolean string value. Therefore, do not write `<fail unless="artifact.checksum.matches"/>`: the property still exists when its value is `"false"`, causing that condition to miss a checksum mismatch. Convert the boolean result into a property that is only set when the condition holds, as shown above.

If the checksum file does not exist or cannot be read, the task may raise an error during verification. The build should be treated as failed whenever the artifact cannot be verified.

## 7. Generating and Verifying Checksums in the Same Build Workflow

A distribution build typically has three stages: preparing outputs, packaging artifacts, and then computing checksums. You can organize this with separate targets:

```xml
<project name="distribution" default="release" basedir=".">
    <property name="staging.dir" location="${basedir}/build/staging"/>
    <property name="dist.dir" location="${basedir}/dist"/>
    <property name="artifact.file" location="${dist.dir}/app.zip"/>

    <target name="init">
        <mkdir dir="${staging.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="stage" depends="init">
        <copy todir="${staging.dir}">
            <fileset dir="src/distribution">
                <include name="**/*"/>
            </fileset>
        </copy>
    </target>

    <target name="package" depends="stage">
        <zip destfile="${artifact.file}" basedir="${staging.dir}"/>
    </target>

    <target name="checksum" depends="package">
        <checksum file="${artifact.file}"
                  algorithm="SHA-256"
                  fileext=".sha256"/>
    </target>

    <target name="verify" depends="checksum">
        <checksum file="${artifact.file}"
                  algorithm="SHA-256"
                  fileext=".sha256"
                  verifyproperty="artifact.checksum.matches"/>
        <condition property="artifact.checksum.valid">
            <equals arg1="${artifact.checksum.matches}" arg2="true"/>
        </condition>
        <fail unless="artifact.checksum.valid"
              message="Distribution checksum verification failed"/>
    </target>

    <target name="release" depends="verify">
        <echo message="Distribution is packaged and verified: ${artifact.file}"/>
    </target>

    <target name="clean">
        <delete dir="${staging.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>
</project>
```

Target dependency graph for the example:

```text
release
  └── verify
        └── checksum
              └── package
                    └── stage
                          └── init

clean
```

When running `ant release`, Ant creates the staging directory, copies distribution contents, builds the ZIP, generates the checksum, and verifies the file again. If verification fails, the `release` target does not complete successfully.

In a real release workflow, the checksum step must run after all write operations on the artifact are complete. If a task modifies the ZIP after the checksum is generated, the sidecar will no longer match.

## 8. Verifying an Artifact After Download

The recipient needs both the artifact file and the checksum file published alongside it. You can create a target that performs only verification without repackaging the artifact:

```xml
<target name="verify-downloaded-artifact">
    <checksum file="download/app.zip"
              algorithm="SHA-256"
              fileext=".sha256"
              verifyproperty="download.checksum.matches"/>
    <condition property="download.checksum.valid">
        <equals arg1="${download.checksum.matches}" arg2="true"/>
    </condition>
    <fail unless="download.checksum.valid"
          message="Downloaded artifact is corrupted or does not match its checksum"/>
    <echo message="Downloaded artifact is intact."/>
</target>
```

This target assumes both files reside at `download/app.zip` and `download/app.zip.sha256`. If the artifact is downloaded to a different directory, adjust the file path and `fileext` rule accordingly.

Never recompute a new checksum from a freshly downloaded file and use that new checksum to verify that same file. The proper practice is to obtain the reference checksum from a trusted release source and compare it against the received file.

## 9. Checksums for Multiple Artifacts and Release Manifests

For a release containing multiple JARs or ZIPs, you can generate one checksum sidecar per artifact. This enables downloading and verifying each file independently.

Example:

```text
dist/
├── app.jar
├── app.jar.sha256
├── sources.zip
├── sources.zip.sha256
├── docs.zip
└── docs.zip.sha256
```

Another convention is generating a manifest containing artifact names and checksums. A manifest gives recipients a complete list of files belonging to the same release. If generating a manifest manually using `<checksum property="...">`, assign a distinct property per artifact and write those values into the manifest file. Ensure the manifest is generated after all artifacts are finalized.

When verifying a manifest, verify each artifact against its corresponding reference checksum value. Do not check only that a sidecar file exists; the presence of a sidecar does not prove the artifact's contents are intact.

## 10. Common Errors

| Symptom | Common cause | Resolution |
|---|---|---|
| Checksum is not generated | Source file does not exist or wrong path | Check `file`, `todir`, and dependencies that produce the artifact |
| Unsupported algorithm | JDK/provider does not provide the chosen algorithm | Use a JDK-supported algorithm, preferring SHA-256 |
| Verification fails | Artifact was modified or sidecar belongs to a different version | Regenerate checksum from the final artifact or re-download the matching pair |
| Sidecar is not next to the artifact | `todir` configured to a different directory | Check destination paths and distribution convention |
| Checksum always treated as valid | Using `unless` directly on a property holding `"false"` | Compare the value with `<condition>` before calling `<fail>` |
| Checksum valid right after build but invalid after publish | A step after checksum modified the artifact | Move the checksum step to the end of the artifact-creation chain |
| Recipient computes a new checksum and misses tampering | Not using a trusted reference checksum | Obtain checksum or signature from an independent, trusted release source |

## 11. Practice with SHA-256

Create a `dist` directory and place a sample ZIP file inside it. Then perform the following:

1. Write a target that computes SHA-256 for one file using the `property` attribute and prints the value to the log.
2. Write a target that creates a `.sha256` sidecar next to the ZIP file.
3. Write a target using `verifyproperty` to verify the file against the sidecar.
4. Use `<condition>` to set the `checksum.valid` property only when the verify result equals `"true"`.
5. Use `<fail>` to fail the build when the checksum does not match.
6. Run verification the first time while the artifact is intact and record the result.
7. Alter one byte in the ZIP file and rerun the verify target; the build must fail.
8. Restore the valid artifact or regenerate the artifact and checksum, then verify successfully.
9. Extend to a `fileset` to generate checksums for all JAR and ZIP files in the distribution directory.

Upon completion, you should be able to explain where the checksum is computed from, where the sidecar is placed, what `verifyproperty` returns, and why `<condition>` must be used to inspect the boolean value instead of simply checking property existence.

## 12. Guidelines for Integrating Checksums into Release Workflows

Compute checksums after artifacts are finalized, use a strong algorithm such as SHA-256, publish checksums alongside artifacts, and verify on the receiving end before using the files. Keep sidecar naming conventions consistent so CI/CD steps can locate and verify them automatically.

Checksums detect integrity errors during distribution. For publisher authentication requirements, sign artifacts or manifests with digital signatures and distribute the public key over a trusted channel. The two mechanisms answer different questions: a checksum answers whether contents match a reference value; a digital signature helps verify that data was signed by the holder of the corresponding private key.
