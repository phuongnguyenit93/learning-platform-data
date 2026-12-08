# Checking Release Gates and Verifying Packages After Distribution

A completed Ant build does not mean the release package is ready for users or deployment to live environments. A build can compile successfully yet lack documentation, carry the wrong version, miss runtime dependencies, contain temporary files, become corrupted during copying, or no longer match the artifact that was tested.

A release workflow needs two clear groups of checks:

- **Pre-release gate checks:** confirm inputs, version, tests, configuration, contents, and artifacts meet agreed criteria before allowing distribution.
- **Post-distribution verification:** inspect the package at its final destination, confirming checksums, archive structure, metadata, and usability after uploading, copying, or passing through an artifact repository.

Apache Ant provides tasks such as `available`, `fail`, `condition`, `checksum`, `unzip`, `jar`, `zip`, `copy`, and `exec` to construct verification steps. Ant orchestrates the workflow and halts the build when conditions are not met; specialized business or deployment checks may require programs, test runners, or release system tools.

## 1. Distinguishing Build Successful, Release-Ready, and Distributed

These three states have different meanings:

| State | Meaning | Required evidence |
|---|---|---|
| Build successful | Build targets completed | Ant logs and successful exit code |
| Release-ready | Artifact meets release criteria | Tests, metadata, dependencies, contents, and quality checks pass |
| Distributed and verified | Package transferred to destination and received copy verified | Checksums match, archive is readable, contents are accurate, and post-distribution checks pass |

For example, the `package` target produces `application-1.4.0.zip`. If that file is created successfully, Ant only proves the packaging step completed. It does not prove the ZIP has all files, the checksum stayed unchanged after upload, or the application can run in the target environment.

A release workflow can be represented as:

~~~text
Source code + configuration + dependencies
              |
              v
         Check inputs
              |
              v
        Compile + Test
              |
              v
      Check release gates
              |
              v
       Create artifact
              |
              v
    Verify artifact locally
              |
              v
      Distribute / upload
              |
              v
 Fetch or read distributed copy
              |
              v
  Verify checksum + structure
              |
              v
     Smoke test / acceptance
              |
              v
        Release verified
~~~

Do not lump every step into one giant target with no boundaries. When a step fails, separate targets pinpoint which stage broke and preserve relevant logs.

## 2. Defining Release Gates Before Packaging

A release gate is the set of conditions that must pass before an artifact is permitted to be released. Conditions must fit the product type and team policies.

A release gate typically checks:

- Release version code is supplied and follows conventions.
- Required source directories, descriptors, sample configurations, and dependencies exist.
- Build runs using supported JDK and Ant versions.
- Mandatory compilation and tests complete successfully.
- Mandatory Checkstyle or static analysis passes.
- No secret files, personal environment configs, or sensitive test data exist in the package.
- Artifact is produced with the right name, type, and non-zero size.
- Required modules and libraries are present.
- Metadata, manifest, and release documentation match the version.

Not every project needs every item above. Clearly define which conditions are mandatory, which only emit warnings, and who has authority to approve exceptions. A mandatory condition should be expressed with a task that fails the build when unmet, rather than merely printing a message.

## 3. Validating Release Parameters and Inputs

### 3.1. Requiring an Explicit Version

Do not generate release artifacts with generic names like `application-latest.zip` or an uncontrolled default version. Require the caller to pass the version:

~~~xml
<target name="validate-release-version">
    <fail unless="release.version"
          message="Missing required property: release.version" />
</target>
~~~

Invoke Ant:

~~~text
ant -Drelease.version=1.4.0 release
~~~

You can validate the version format against project conventions in a separate validation step. For example, if the organization accepts pipeline-generated version strings, validate them in the pipeline and pass the verified value to Ant. Never concatenate an arbitrary string into paths or system commands without validating allowed characters.

Regular Ant properties are immutable. Therefore, pass user properties from the command line or load configuration before targets consume them; do not design the build as if properties can mutate back and forth across targets.

### 3.2. Checking Required Files

The `available` task checks whether a file or directory exists. Example:

~~~xml
<target name="validate-release-inputs">
    <available file="${basedir}/README.md"
               type="file"
               property="release.readme.present" />
    <available file="${basedir}/config/default.properties"
               type="file"
               property="release.config.present" />
    <available file="${basedir}/build/libs/application.jar"
               type="file"
               property="release.jar.present" />

    <fail unless="release.readme.present"
          message="Release input is missing: README.md" />
    <fail unless="release.config.present"
          message="Release input is missing: config/default.properties" />
    <fail unless="release.jar.present"
          message="Release input is missing: build/libs/application.jar" />
</target>
~~~

Place this target before the packaging step:

~~~xml
<target name="package" depends="validate-release-inputs">
    <!-- Create distribution package -->
</target>
~~~

If a file is generated during the build, target dependencies must ensure it is created before validation runs. Do not run validation too early before input artifacts exist.

### 3.3. Checking Directories and Configuration

You can use `available type="dir"` to confirm required staging or configuration directories exist. For environment-specific configurations, verify the right profile is selected and no local file is picked up by mistake.

Do not merely check a file's existence and assume its contents are valid. For instance, `default.properties` may exist yet lack required keys. For configuration data, load properties and validate each needed value with `condition`, `fail`, or a dedicated validator.

## 4. Checking Compile, Test, and Code Analysis Results

An artifact should only be packaged after mandatory checks have completed. A composite target can be created:

~~~xml
<target name="verify">
    <antcall target="compile" />
    <antcall target="test" />
    <antcall target="checkstyle" />
</target>

<target name="release" depends="verify">
    <antcall target="package" />
</target>
~~~

The example above illustrates grouping steps into a release flow. In real projects, prefer direct `depends` relationships between targets when possible, because Ant manages the dependency graph more cleanly and avoids redundant target invocations.

You can declare:

~~~xml
<target name="verify" depends="compile,test,checkstyle" />
<target name="package" depends="verify" />
<target name="release" depends="package" />
~~~

If the test or Checkstyle target fails, Ant cannot complete the dependency chain successfully. Ensure the CI release target truly depends on mandatory steps; a standalone `package` target invoked directly can bypass gates if dependencies are not declared.

For integration tests, specify matching test environments and data. Passing unit tests do not prove a package deploys properly on an application server or works with a real database.

## 5. Checking Artifact Name, Size, and Location

After creating the package, verify the artifact exists and has a sensible size:

~~~xml
<target name="validate-package-file">
    <available file="${dist.file}"
               type="file"
               property="release.package.present" />

    <fail unless="release.package.present"
          message="Release package was not created: ${dist.file}" />

    <length file="${dist.file}"
            property="release.package.bytes" />

    <condition property="release.package.nonempty">
        <not>
            <equals arg1="${release.package.bytes}" arg2="0" />
        </not>
    </condition>

    <fail unless="release.package.nonempty"
          message="Release package is empty: ${dist.file}" />
</target>
~~~

The `length` task can store file size into a property. If you only need to check a file is non-empty, use an equivalent condition suitable for your Ant version. Remember Ant properties cannot be overwritten; use distinct property names per artifact and per check within a single invocation.

Size checks do not prove valid contents. A ZIP can be large yet miss a module, contain stale files, or be unreadable. Verify the archive in the next step.

## 6. Checking Archive Structure and Contents

### 6.1. Extracting Into a Temporary Directory to Inspect

The `unzip` task can extract the artifact into a verification directory. Then use `available` to confirm required items:

~~~xml
<property name="verify.dir"
          location="${basedir}/build/release-verification" />

<target name="verify-package-contents" depends="validate-package-file">
    <delete dir="${verify.dir}" />
    <mkdir dir="${verify.dir}" />

    <unzip src="${dist.file}" dest="${verify.dir}" />

    <available file="${verify.dir}/application.jar"
               type="file"
               property="package.app.present" />
    <available file="${verify.dir}/README.md"
               type="file"
               property="package.readme.present" />
    <available file="${verify.dir}/config/default.properties"
               type="file"
               property="package.config.present" />

    <fail unless="package.app.present"
          message="Package is missing application.jar" />
    <fail unless="package.readme.present"
          message="Package is missing README.md" />
    <fail unless="package.config.present"
          message="Package is missing config/default.properties" />
</target>
~~~

This verifies structure after the archive is read and extracted. It catches errors such as missing packaged files, wrong filenames, or wrong relative paths.

Only extract artifacts created by your own pipeline or with verified origin into a dedicated verification directory. Never use a directory holding user data as an extraction target. For packages received from untrusted sources, check archive safety and entry paths before extracting using appropriate tools.

### 6.2. Checking Manifest and Metadata

For JARs, inspect contents using:

~~~text
jar tf build/libs/application.jar
~~~

For ZIPs:

~~~text
jar tf dist/application-1.4.0.zip
~~~

The `jar tf` command lists archive entries. `unzip -l` can be used if the environment has `unzip`. Confirm:

- Manifest is present if required by the format and application.
- `Main-Class` or required manifest attributes are set properly.
- Descriptors have the right schema version.
- Module names in descriptors match the actual archive.
- No test files, logs, temporary files, or build libraries were packaged by mistake.
- Distributed configuration files are sample templates, containing no secrets or environment-specific endpoints.

### 6.3. Checking File Counts and File Lists

For products with fixed structures, define mandatory and optional file lists clearly. If a new module is added, update the verification list alongside the build change.

Do not check only archive entry counts. An accurate count can still contain the wrong files. Verify specific paths and names, as well as important metadata contents.

## 7. Generating Checksums for Release Artifacts

### 7.1. Generating SHA-256 After Packaging

Checksums help detect artifacts altered or corrupted during storage, copying, and transfer.

Ant has the `checksum` task. Example generating a SHA-256 digest:

~~~xml
<target name="create-release-checksum" depends="validate-package-file">
    <checksum file="${dist.file}"
              algorithm="SHA-256"
              property="release.package.sha256" />

    <echo file="${dist.file}.sha256"
          message="${release.package.sha256}  ${dist.file}" />
</target>
~~~

The sidecar file may look like:

~~~text
<sha256-hex>  application-1.4.0.zip
~~~

The digest is the real value computed by Ant from the artifact; never hardcode an illustrative constant in the build file. The filename in the sidecar should match the artifact filename recipients will verify.

Checksums should be generated after packaging finishes and before distribution. If the artifact is modified after generating the checksum, the sidecar no longer represents current contents.

### 7.2. Comparing Checksums of Original and Copied Versions

To verify a copy at the destination directory, compute separate digests for both files:

~~~xml
<target name="verify-distribution-copy">
    <checksum file="${dist.file}"
              algorithm="SHA-256"
              property="source.package.sha256" />

    <checksum file="${received.file}"
              algorithm="SHA-256"
              property="received.package.sha256" />

    <condition property="distribution.copy.valid">
        <equals arg1="${source.package.sha256}"
                arg2="${received.package.sha256}" />
    </condition>

    <fail unless="distribution.copy.valid"
          message="Distributed package checksum does not match source package" />
</target>
~~~

Before this target runs, ensure `received.file` has been downloaded or copied into place. Use different property names for the two digests because Ant properties do not overwrite previously set values.

If the received copy sits on another machine, compute the checksum on the receiving machine or in a verification job after downloading. Comparing digests generated on both ends detects data corruption during transfer.

### 7.3. Checksums Do Not Replace Digital Signatures

SHA-256 proves two files have identical contents when digests match, but does not by itself prove the artifact came from a trusted publisher. If an attacker can replace both the artifact and the checksum file, the two files can still match.

When origin authentication is required, use digital signatures or artifact signing managed with trusted keys. Signature verification must check certificates/keys, trust chains, and release policies. Never store private keys in the repository or build logs.

## 8. Verifying Packages After Distribution

### 8.1. Checking at the Final Receiving Location

Verifying only in the local build directory is not enough. After uploading to an artifact repository, copying to a server, or downloading from a distribution system, inspect the exact copy at the receiving location.

The workflow may include:

1. Identify the URL, artifact ID, or receiving path.
2. Download the artifact into a clean verification directory.
3. Verify file existence and non-zero size.
4. Compute SHA-256 of the received copy.
5. Compare against the digest published via a trusted channel.
6. Open the archive and inspect contents.
7. Run smoke tests or appropriate deployment checks.

When using an artifact repository, verify exact coordinates, version, classifier, and packaging type. Do not check only a generic URL that may point to the latest build.

### 8.2. Do Not Overwrite Published Versions

A release version's artifact should be immutable. If contents must be fixed, create a new version or a distinctly identified release per organizational policy.

Overwriting `application-1.4.0.zip` after distribution leaves checksums, logs, release notes, and copies held by users inconsistent. If the repository supports immutable releases or retention policies, enable those policies.

### 8.3. Re-Checking Release Metadata

The received copy must carry the exact metadata of the approved release:

- Artifact name and version.
- Source commit or revision if recorded by the workflow.
- Build number or pipeline ID.
- JDK and Ant versions.
- Checksum and signature if present.
- Release notes and accompanying documentation.
- Release timestamp and target repository.

This information can be stored in a separate release manifest or artifact repository metadata. Never put secrets, access tokens, or unnecessary internal details into public metadata.

## 9. Smoke Tests and Post-Distribution Checks

Checksums and archive structure confirm file integrity and presence, but do not yet prove the application runs properly. A smoke test checks a minimal set of behaviors after the package is placed in an environment close to its target usage.

Example for a Java application with a command-line entry point:

~~~xml
<target name="smoke-test" depends="verify-package-contents">
    <java jar="${verify.dir}/application.jar"
          fork="true"
          timeout="60000"
          failonerror="true">
        <arg value="--version" />
    </java>
</target>
~~~

This example assumes the JAR supports `--version` and exits with code 0. Not every application has such a CLI. For web applications, a smoke test may call a health endpoint; for EARs, it must deploy to a compatible application server and check endpoints, EJB/JNDI, or required integration flows.

If a smoke test needs to inspect stdout to compare versions, redirect output to a file or property per the Java task's capabilities, then verify the result in a separate step. Do not rely solely on exit code 0 if the program could report the wrong version while still returning success.

### 9.1. Testing the Application in the Target Environment

For applications deployed on an application server, post-distribution procedures usually need to:

- Deploy the right EAR/WAR to the designated server version.
- Confirm the server accepts descriptors and initializes modules.
- Check startup logs for critical errors.
- Check datasources, JNDI, transactions, security, and messaging.
- Call health endpoints or run minimal integration tests.
- Confirm the running version matches the newly distributed artifact.

Ant can invoke server scripts or CLIs via `exec`, though syntax and authentication depend on the vendor. Never embed admin passwords directly in the build file; use a secret store and CI deployment permissions.

### 9.2. Separating Smoke Tests From Unit Tests

Unit tests typically run on source code or compiled classes in the workspace. Post-distribution smoke tests must use the built artifact itself or the downloaded copy. If a smoke test accidentally uses `build/classes` instead of package contents, it cannot catch missing packaged files or broken classpaths.

Configure smoke tests to read from the extracted directory or deploy the exact received artifact. That way, tests verify both packaging output and minimal product behavior.

## 10. Organizing Release and Verify Targets in build.xml

A target structure can look like:

~~~xml
<project name="release-example" default="release" basedir=".">

    <property name="release.version" value="1.4.0" />
    <property name="dist.dir" location="${basedir}/dist" />
    <property name="build.dir" location="${basedir}/build" />
    <property name="verify.dir" location="${build.dir}/release-verification" />

    <property name="dist.file"
              location="${dist.dir}/application-${release.version}.zip" />

    <target name="validate-release-version">
        <fail unless="release.version"
              message="Missing release.version" />
    </target>

    <target name="verify-prerequisites" depends="validate-release-version">
        <available file="${basedir}/README.md"
                   type="file"
                   property="readme.present" />
        <fail unless="readme.present"
              message="README.md is required for release" />
    </target>

    <target name="compile" depends="verify-prerequisites">
        <!-- Compile application -->
    </target>

    <target name="test" depends="compile">
        <!-- Run required tests -->
    </target>

    <target name="package" depends="test">
        <mkdir dir="${dist.dir}" />
        <zip destfile="${dist.file}">
            <fileset dir="${basedir}/build/distribution" />
            <fileset file="${basedir}/README.md" />
        </zip>
    </target>

    <target name="verify-package" depends="package">
        <available file="${dist.file}"
                   type="file"
                   property="package.present" />
        <fail unless="package.present"
              message="Release package was not created" />

        <delete dir="${verify.dir}" />
        <mkdir dir="${verify.dir}" />
        <unzip src="${dist.file}" dest="${verify.dir}" />

        <available file="${verify.dir}/README.md"
                   type="file"
                   property="package.readme.present" />
        <fail unless="package.readme.present"
              message="Package is missing README.md" />

        <checksum file="${dist.file}"
                  algorithm="SHA-256"
                  property="package.sha256" />
        <echo file="${dist.file}.sha256"
              message="${package.sha256}  application-${release.version}.zip" />
    </target>

    <target name="release" depends="verify-package">
        <echo message="Release package verified: ${dist.file}" />
    </target>

</project>
~~~

This is an illustrative skeleton. In a real project:

- Remove the default value for `release.version` if policy requires the version to be passed explicitly.
- Replace compile/test comments with real project targets.
- Ensure `build/distribution` contains the proper staging contents.
- Check additional mandatory files beyond README.
- Add targets to verify uploaded/downloaded copies; the example above only verifies the local artifact.
- Configure CI to preserve logs and reports even when a gate fails.

A completed `release` target should mean only that gates declared in the build file succeeded. Without upload and received-copy verification steps, do not label that state distributed-and-verified.

## 11. Using Separate Targets for Distribution and Received-Copy Verification

Not every distribution system has the same interface. You can separate artifact transfer into one target and verification into another:

~~~xml
<target name="publish-artifact" depends="verify-package">
    <!-- Invoke project-configured repository CLI or upload task -->
</target>

<target name="verify-received-artifact" depends="publish-artifact">
    <!-- Download artifact into received.dir -->
    <!-- Compute checksum and compare with approved digest -->
    <!-- Extract and inspect contents of received copy -->
</target>
~~~

The comments mark where real tooling integrates, not runnable Ant tasks as-is. Use the plugin, CLI, or API suited to your organization's artifact repository.

If upload and download are two separate jobs, save the digest and release metadata as artifacts of the first job, then pass them to the verification job. The verification job must download the exact version just released, not an alias that can change over time.

Example target comparing checksums when the received copy is present locally:

~~~xml
<target name="compare-received-package">
    <checksum file="${dist.file}"
              algorithm="SHA-256"
              property="source.sha256" />
    <checksum file="${received.file}"
              algorithm="SHA-256"
              property="received.sha256" />

    <condition property="received.matches">
        <equals arg1="${source.sha256}"
                arg2="${received.sha256}" />
    </condition>

    <fail unless="received.matches"
          message="Received artifact differs from released artifact" />
</target>
~~~

In a real pipeline, `received.file` must point to the newly downloaded file. If the distribution source is another machine, perform the comparison after download completes.

## 12. Storing Release Evidence

A release may require evidence for incident traceability. Depending on workflow, store:

- Ant logs for `verify`, `package`, and `release` targets.
- Compile, test, and static analysis results.
- Artifact SHA-256 checksums.
- Digital signatures and signature verification results if applicable.
- Archive file listings or content inspection reports.
- Version, commit, build number, and toolchain.
- Smoke test or deployment verification results.
- Artifact repository path and distribution timestamp.

Do not save only passing logs while deleting failure logs. Error logs are often the most critical evidence for identifying which release gate blocked a release.

If an artifact is distributed to multiple destinations, record the checksum of each received copy. A failed download should not invalidate the verified original; it can be re-downloaded and re-verified per system retry policies.

## 13. Safety During Verification and Distribution

Artifacts can contain executable code, scripts, configuration, and metadata. Before releasing:

- Do not include passwords, tokens, private keys, or credential files in archives.
- Do not package local settings such as development endpoints or workspace paths.
- Do not include logs containing sensitive data in the package.
- Check dependencies and licenses against organizational policy.
- Restrict write permissions on published artifact directories.
- Never overwrite distributed artifact versions.
- Verify signatures when origin authenticity is required.
- Extract only trusted packages into controlled verification directories.

Checksums protect integrity when compared against a trusted digest; digital signatures or provenance mechanisms verify origin under the organization's key and trust model. Do not treat the two mechanisms as interchangeable.

## 14. Common Mistakes

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Build succeeds but no release file exists | `package` target not invoked or wrong output path | Check target dependencies and `dist.file` |
| Artifact is empty or unusually small | Staging lacks contents or wrong fileset | Check staging directory and file list |
| ZIP created but missing module | Fileset include name mismatch or module unbuilt | Check archive contents and target dependencies |
| Checksum changes after upload | File corrupted, replaced, or repository stored wrong artifact | Re-download exact version and compare digest |
| Both checksums match but origin unclear | Digest retrieved from same untrusted source | Verify signature or fetch digest via trusted channel |
| Smoke test passes on workspace but package fails | Test uses build classpath instead of extracted artifact | Run tests against packaged or received copy |
| Artifact has wrong version | Default version property or pipeline passed wrong value | Require explicit version and check metadata |
| Release overwritten | Repository or script allows uploading same name/version | Use immutable versions and no-overwrite policy |
| Reports missing after job fails | Pipeline only archives artifacts on success | Configure log/report archival even on failure |
| Archive contains extra files or secrets | Fileset too broad or staging not cleaned | Use explicit includes, clean staging, and inspect contents |
| Ant reports missing file when validation runs | Check target runs before file-creating target | Order dependencies to build inputs before validating |
| Received copy is not the newly built artifact | Used alias URL or unpinned version | Download by exact coordinates/version and compare checksum |

## 15. Release Gate and Post-Distribution Verification Checklist

**Pre-release**

- [ ] Release version supplied and validated.
- [ ] JDK, Ant, and dependencies match specified versions.
- [ ] Required configuration files and documentation exist.
- [ ] Compilation completes successfully.
- [ ] Unit tests and required tests pass.
- [ ] Checkstyle/static analysis passes per policy.
- [ ] No secrets or local files in staging.
- [ ] Artifact has valid name, type, and size.
- [ ] Archive contains all modules, resources, and metadata.
- [ ] Checksum generated and stored with release metadata.

**Post-distribution**

- [ ] Exact artifact version retrieved from receiving location.
- [ ] Received copy exists and is non-empty.
- [ ] SHA-256 of received copy matches approved digest.
- [ ] Archive opens cleanly and structure is valid.
- [ ] Manifest, descriptors, and module list are correct.
- [ ] Digital signature verified if required by workflow.
- [ ] Smoke test or deployment verification passes.
- [ ] Logs, checksums, and metadata saved for traceability.
- [ ] Published artifact version has not been overwritten.

## 16. Maintenance Principles

- Clearly distinguish build successful, release-ready, and distributed-and-verified.
- Place release gates before package or publish steps.
- Use `available`, `condition`, and `fail` to turn mandatory conditions into executable checks.
- Inspect archive structure by reading or extracting into a dedicated verification directory.
- Generate checksums after the artifact is finalized and re-compare on the received copy.
- Understand that checksums verify integrity, while signatures verify origin under a trust model.
- Run smoke tests on the packaged artifact or downloaded copy.
- Use immutable versions and avoid overwriting releases.
- Store logs, checksums, metadata, and verification results for each release.
- Keep secrets out of artifacts, logs, and build files.

A reliable release workflow does not end the moment Ant produces a ZIP or EAR file. The artifact must pass release gates, have its contents inspected, be distributed under a specific version, and be re-verified at the destination. When these steps are expressed as clear targets, the team has stronger evidence of exactly which package was released and whether it remained intact after distribution.
