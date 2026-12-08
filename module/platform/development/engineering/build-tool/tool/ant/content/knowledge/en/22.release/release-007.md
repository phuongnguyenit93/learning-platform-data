# Downloading or Transferring Artifacts via HTTP, SCP, and External Tasks When Appropriate

After a build completes, a project often needs to fetch dependencies from an artifact server or transfer packaged outputs to a test server, staging machine, or storage system. Apache Ant has the `<get>` task to download resources via URL. For file transfers over SSH, you can use Ant's optional SCP task or invoke the OS's `scp` program using `<exec>`. External tools such as `curl`, `wget`, or `rsync` can also be integrated when protocols and deployment requirements fit.

What matters is choosing the right tool for the protocol, managing credentials safely, verifying files after transfer, and letting the build fail when an operation does not succeed. A successful connection-level download or transfer is not enough to prove the received artifact is the right version or uncorrupted.

## 1. Choosing the Right Transfer Method

| Method | Typical transfer direction | Ant or OS tool | Suitable use cases |
|---|---|---|---|
| HTTP/HTTPS | Download from repository or server to build machine | Ant `<get>` | Downloading public artifacts or simple HTTP endpoints |
| HTTP/HTTPS with API or upload | Send artifact to server or work with APIs | `curl`/`wget` via Ant `<exec>` | Uploads via PUT/POST, tokens, headers, or custom APIs |
| SCP over SSH | Send files from build machine to server or pull files back | Ant optional `<scp>` or `scp` program via `<exec>` | Transferring artifacts over key-authenticated SSH connections |
| Other file transfer tools | Depends on protocol and system | `rsync`, `sftp`, artifact repository CLI via `<exec>` | Syncing directories, transferring many files, or integrating with specific systems |

Prefer protocols supported by the target system that offer appropriate authentication and integrity verification. There is no need to invoke an external tool if a built-in Ant task already meets the requirement; conversely, do not force `<get>` to handle complex uploads or API workflows it was not designed for.

## 2. Downloading Artifacts Over HTTP/HTTPS With `<get>`

The `<get>` task downloads content from a URL to a file or directory on the build machine. Example downloading a JAR from a repository:

```xml
<project name="http-download-demo" default="download" basedir=".">

    <property name="download.dir" location="build/downloads"/>
    <property name="artifact.url"
              value="https://repo.example.com/releases/com/example/tool/1.2.0/tool-1.2.0.jar"/>
    <property name="artifact.file" location="${download.dir}/tool-1.2.0.jar"/>

    <target name="download">
        <mkdir dir="${download.dir}"/>
        <get src="${artifact.url}"
             dest="${artifact.file}"
             verbose="true"/>
    </target>

</project>
```

Commonly used attributes:

- `src`: source URL to download, typically `https://` or `http://`.
- `dest`: destination file or directory receiving the content.
- `verbose`: instructs Ant to display more detailed download progress.
- `usetimestamp`: if enabled and the server provides appropriate modification headers, Ant can avoid re-downloading unchanged content.

If `dest` is a filename, the buildfile explicitly controls the saved artifact's name. If `dest` is a directory, the task derives the resource name from the URL. For release builds, specifying an explicit destination file makes subsequent checksum, packaging, and archival steps more predictable.

HTTPS encrypts the connection to the server. However, HTTPS alone does not replace verifying the artifact's checksum or signature when the source provides those verification values.

## 3. Re-Downloading Only When the Artifact Changes

If the server provides a `Last-Modified` header, `usetimestamp="true"` allows Ant to compare the remote modification time against the local file and avoid re-downloading when the local copy is still up to date:

```xml
<get src="https://downloads.example.com/tool/tool-1.2.0.zip"
     dest="build/downloads/tool-1.2.0.zip"
     usetimestamp="true"
     verbose="true"/>
```

This feature helps reduce download volume when the server supports timestamp headers. It is not a version-locking mechanism and does not prove remote content was not altered unexpectedly. For release artifacts requiring reproducibility, use URLs containing fixed versions and verify checksums.

If a URL points to a name like `latest.zip`, contents can change over time even though the name does not. In such cases, relying solely on filename or timestamp may not suffice to know which exact binary was used. Store the version or build identifier in project metadata.

## 4. Downloading to a Staging Location and Verifying Before Use

Do not let compilation or packaging steps immediately consume a partially downloaded file. A clean workflow downloads into a temporary file, checks existence and checksum, and only then moves the file to its official name.

Example using Ant `<get>` and `<checksum>`:

```xml
<project name="verified-download" default="download-verified" basedir=".">

    <property name="download.dir" location="build/downloads"/>
    <property name="artifact.url"
              value="https://downloads.example.com/tool/tool-1.2.0.jar"/>
    <property name="temp.file" location="${download.dir}/tool-1.2.0.jar.part"/>
    <property name="final.file" location="${download.dir}/tool-1.2.0.jar"/>
    <property name="expected.sha256" value="replace-with-published-sha256"/>

    <target name="download-verified">
        <mkdir dir="${download.dir}"/>
        <delete file="${temp.file}" quiet="true"/>

        <get src="${artifact.url}"
             dest="${temp.file}"
             verbose="true"/>

        <available file="${temp.file}" property="download.exists"/>
        <fail unless="download.exists"
              message="Downloaded artifact was not created"/>

        <checksum file="${temp.file}"
                  algorithm="SHA-256"
                  property="actual.sha256"/>

        <condition property="checksum.matches">
            <equals arg1="${actual.sha256}" arg2="${expected.sha256}"/>
        </condition>
        <fail unless="checksum.matches"
              message="SHA-256 mismatch for downloaded artifact"/>

        <move file="${temp.file}" tofile="${final.file}" overwrite="true"/>
    </target>

</project>
```

Replace `expected.sha256` with the checksum published through a trusted channel for that exact artifact version. Never compute an expected value from the downloaded file itself and treat that as independent verification.

The `.part` file distinguishes the in-progress download from the verified copy. The `<move>` task places the verified copy into its official location. If the temporary file and target file reside on the same filesystem, the move is usually straightforward; however, do not treat every `move` implementation across all filesystems as a strict atomic guarantee.

## 5. Downloading Multiple Artifacts

When multiple files need to be downloaded from different URLs, you can declare multiple `<get>` tasks in a target:

```xml
<target name="download-tools">
    <mkdir dir="build/downloads"/>

    <get src="https://downloads.example.com/tool-a-1.0.jar"
         dest="build/downloads/tool-a-1.0.jar"/>
    <get src="https://downloads.example.com/tool-b-2.3.jar"
         dest="build/downloads/tool-b-2.3.jar"/>
    <get src="https://downloads.example.com/tool-c-4.1.zip"
         dest="build/downloads/tool-c-4.1.zip"/>
</target>
```

If each artifact has its own checksum, verify each file before subsequent targets use it. Shared properties or helper targets can avoid duplicating verification logic, though each artifact still needs its own expected checksum value.

For large numbers of dependencies, Ivy or an appropriate dependency manager is usually more convenient than writing a `<get>` task per JAR. `<get>` fits downloading a handful of direct artifacts or fixed resources, whereas a dependency manager resolves metadata and transitive dependencies.

## 6. When to Use External Tools Like `curl`?

The `<get>` task focuses on downloading resources from URLs. Some workflows require additional capabilities such as:

- Uploading files using HTTP PUT or POST.
- Sending custom headers or authentication tokens.
- Calling artifact repository APIs.
- Selecting HTTP methods, content types, or upload metadata.
- Controlling retries, timeouts, and status codes per system policy.

In such cases, `curl` can be invoked via Ant `<exec>`. Example uploading an artifact with HTTP PUT:

```xml
<target name="upload-artifact">
    <exec executable="curl" failonerror="true">
        <arg value="--fail"/>
        <arg value="--show-error"/>
        <arg value="--silent"/>
        <arg value="--upload-file"/>
        <arg file="dist/inventory-app.jar"/>
        <arg value="https://artifacts.example.com/releases/inventory-app/1.0.0/inventory-app.jar"/>
    </exec>
</target>
```

The example uses `--upload-file` to send file contents via PUT. The server endpoint must support this method and the account must have write permissions. `--fail` makes curl return an error exit code on HTTP error responses, while `failonerror="true"` tells Ant to mark the target failed when curl returns a non-zero exit code.

`<arg>` elements pass arguments individually to the program. This avoids building a long shell string and reduces error risks from spaces or special characters in file paths.

## 7. Passing Tokens or HTTP Credentials

Do not put tokens, passwords, or API keys directly in `build.xml`, URLs, logs, or command-line arguments committed to the repository. Such values can be recorded in Git history, CI logs, or process listings.

With curl, use a secret store or CI-provided authentication mechanism. For example, if the environment provides a permission-protected curl config file, you can use:

```xml
<property environment="env"/>

<exec executable="curl" failonerror="true">
    <arg value="--fail"/>
    <arg value="--show-error"/>
    <arg value="--config"/>
    <arg value="${env.CURL_CONFIG_FILE}"/>
    <arg value="--upload-file"/>
    <arg file="dist/inventory-app.jar"/>
    <arg value="https://artifacts.example.com/releases/inventory-app/1.0.0/inventory-app.jar"/>
</exec>
```

The curl configuration file must be created and managed outside the repository with appropriate permissions. The `${env.NAME}` syntax depends on how Ant accesses environment properties; if the build environment does not expose them automatically, declare the corresponding property in the manner permitted by your organization. Never print the config file contents or token to logs.

For HTTP Basic or bearer tokens, follow the authentication scheme required by the server and the tool's guidance. Prefer least-privilege, short-lived tokens issued specifically for CI. Never disable TLS certificate verification to bypass connection errors; fix the environment's trust store or certificates instead.

## 8. Downloading With `wget` or Other CLI Tools

If the environment already has `wget`, Ant can invoke it via `<exec>`:

```xml
<target name="download-with-wget">
    <mkdir dir="build/downloads"/>
    <exec executable="wget" failonerror="true">
        <arg value="--https-only"/>
        <arg value="--output-document=build/downloads/tool-1.2.0.zip"/>
        <arg value="https://downloads.example.com/tool-1.2.0.zip"/>
    </exec>
</target>
```

Depending on `wget` version and operating system, flags may vary. Check `wget --help` on the build environment and pin tool versions if the build relies on specific behavior.

Do not assume every machine running Ant has `curl`, `wget`, or the same executable path. When using external tools, document installation requirements in build environment docs or check program availability before running the target.

## 9. Transferring Files via SCP With Ant's Optional Task

Ant includes the `<scp>` task in its optional tasks using the JSch SSH library. This is not a core task built into every Ant installation. Compatible Ant/JSch libraries must be on Ant's classpath, matching the version specified in the documentation for your installed Ant release.

Example configuration sending a JAR to a server using an SSH key:

```xml
<target name="publish-scp">
    <scp file="dist/inventory-app.jar"
         todir="deploy@staging.example.com:/srv/releases/inventory-app/1.0.0/"
         keyfile="${user.home}/.ssh/id_ed25519"
         knownhosts="${user.home}/.ssh/known_hosts"
         trust="false"
         verbose="true"/>
</target>
```

Common attributes of the optional task include:

- `file`: local file to send.
- `todir`: destination directory on the server in `user@host:/path` format.
- `keyfile`: path to the private key used for authentication.
- `knownhosts`: file containing trusted host keys.
- `trust`: controls whether to trust unverified host keys; blind trust should not be enabled in release builds.
- `verbose`: displays more detailed transfer information.

Attribute names and supported features may depend on the `scp`/Ant-JSch task version. Consult the optional task manual for your exact version before deploying. If the task is unrecognized, verify whether the optional task JARs and SSH library are present on Ant's classpath.

Never write private keys or passphrases directly into the buildfile. Private keys should be supplied by a CI agent/secret store or a build account with restricted read permissions. Server host keys must be verified through a trusted channel and stored in `known_hosts`.

## 10. Using the OS `scp` Program via `<exec>`

If the build machine has an OpenSSH client installed, `scp` can be invoked directly. This does not require Ant's optional SSH task:

```xml
<target name="publish-scp-cli">
    <exec executable="scp" failonerror="true">
        <arg value="-i"/>
        <arg file="${user.home}/.ssh/id_ed25519"/>
        <arg value="-o"/>
        <arg value="BatchMode=yes"/>
        <arg value="-o"/>
        <arg value="StrictHostKeyChecking=yes"/>
        <arg value="-o"/>
        <arg value="UserKnownHostsFile=${user.home}/.ssh/known_hosts"/>
        <arg file="dist/inventory-app.jar"/>
        <arg value="deploy@staging.example.com:/srv/releases/inventory-app/1.0.0/inventory-app.jar"/>
    </exec>
</target>
```

Ant passes each argument directly to the executable. `BatchMode=yes` prevents SSH from prompting interactively in CI; `StrictHostKeyChecking=yes` requires host key verification; `UserKnownHostsFile` specifies the trusted host keys file. Depending on OpenSSH version, option passing or paths may need adjustment.

On Windows, the executable may be `scp.exe`; on Linux/macOS it is usually `scp`. If Ant cannot find the program via `PATH`, configure `executable` with the installed path on the build machine.

Do not use `StrictHostKeyChecking=no` as a quick fix for host key errors in release environments. Verify the server fingerprint and update `known_hosts` via a secure process.

## 11. Sending Directories or Multiple Files via SCP

With OpenSSH `scp`, the recursive `-r` flag sends directories:

```xml
<exec executable="scp" failonerror="true">
    <arg value="-r"/>
    <arg value="-i"/>
    <arg file="${user.home}/.ssh/id_ed25519"/>
    <arg file="dist/release-bundle"/>
    <arg value="deploy@staging.example.com:/srv/releases/"/>
</exec>
```

If only a few artifacts need sending, you can specify individual files across calls or use a tool supporting source lists. For large directories or syncing only changes, `rsync` over SSH can be more efficient than SCP if both ends have it installed.

Destination paths should be created or verified beforehand on the server. SCP does not design release structures or validate that the application can run; it only transfers data to the specified path.

## 12. Using `rsync` When Synchronization Is Needed

`rsync` fits scenarios requiring release directory synchronization, transferring only deltas, or preserving directory layouts. Example:

```xml
<target name="sync-release">
    <exec executable="rsync" failonerror="true">
        <arg value="-az"/>
        <arg value="--delete-delay"/>
        <arg value="-e"/>
        <arg value="ssh -i ${user.home}/.ssh/id_ed25519 -o BatchMode=yes -o StrictHostKeyChecking=yes"/>
        <arg file="dist/"/>
        <arg value="deploy@staging.example.com:/srv/releases/inventory-app/"/>
    </exec>
</target>
```

`-a` preserves many file attributes and syncs recursively; `-z` compresses transferred data; `--delete-delay` deletes files at the destination no longer present in the source after the transfer phase. Understand the impact of `--delete-delay` thoroughly: specifying the wrong source or destination directory can delete unintended data on the server.

The `-e` argument in the example is an SSH command string interpreted by rsync. Unlike single arguments to `scp`, this part follows rsync's own syntax. If the private key path contains spaces or special characters, verify quoting rules for your rsync/SSH versions. Use deletion flags only when the destination is a release directory dedicated to synchronization.

If the requirement is simply sending a single JAR, SCP is usually simpler. If the requirement is syncing a large directory tree across multiple releases, rsync can save bandwidth.

## 13. Invoking External Commands Safely and Diagnosably

When integrating `curl`, `scp`, `rsync`, or `wget`, follow these principles:

- Use separate `<arg>` elements for each argument rather than concatenating a full command into a shell string.
- Enable `failonerror="true"` when transfer is a mandatory target requirement.
- Use absolute paths or Ant properties built from `${basedir}` for critical files.
- Verify the executable is available in the build environment.
- Use timeouts if supported by the tool and task to prevent indefinite hangs.
- Log enough detail for diagnostics without printing tokens, passwords, or private key contents.
- Avoid `spawn="true"` for release operations that must wait for completion and check exit codes.

Checking executable availability beforehand can use `<available>` on a known fixed path, or let `<exec>` report a clear error if the program is not in `PATH`. In CI environments, install and pin external tool versions in the build image.

## 14. Transferring Artifacts via a Staging Workflow

Do not overwrite an active release directly if the destination server may serve the application during transfer. A staging workflow can include:

1. Create a new release directory by version or build ID.
2. Transfer the JAR, dependencies, and metadata into the staging directory.
3. Verify file sizes or checksums on the target machine.
4. Only after verification, update the `current` path, symlink, or deployment configuration.
5. Keep the previous version so rollback is possible per operational policy.

Example directory naming:

```text
/srv/releases/inventory-app/
├── 1.0.0/
│   ├── inventory-app.jar
│   ├── SHA256SUMS
│   └── lib/
└── 1.0.1/
    ├── inventory-app.jar
    ├── SHA256SUMS
    └── lib/
```

With SCP, files can be sent to the new version directory. A separate step on the server verifies checksums before switching the serving link or configuration. Do not let file transfer steps simultaneously delete or replace a running directory without a safe deployment mechanism.

## 15. Verifying Checksums After Transfer

Checksums confirm the received file has the exact same contents as the generated artifact. Before uploading, compute the checksum on the build machine:

```sh
sha256sum dist/inventory-app.jar
```

On Windows PowerShell:

```powershell
Get-FileHash .\dist\inventory-app.jar -Algorithm SHA256
```

The result can be saved as a metadata file in the release package. After transfer, compute the checksum on the target machine and compare. If checksums differ, do not put the artifact into service; investigate the transfer, source file, and destination write step.

For HTTP downloads, compare against checksums published by a trusted release source. For SCP, before/after checksums detect corruption or wrong files, while SSH authentication remains necessary to protect the connection and target server.

## 16. Troubleshooting HTTP, SCP, and External Tool Errors

| Symptom | Common cause | How to resolve |
|---|---|---|
| `<get>` fails to download URL | Wrong URL, DNS/network error, untrusted TLS certificate, or server rejection | Check URL, connectivity, certificates, and Ant logs |
| HTTP returns 401 or 403 | Missing permission or invalid authentication | Check supplied credentials, token scope, and repository permissions |
| Download finishes but JAR is unusable | Wrong artifact downloaded, truncated, or corrupted content | Check file size, checksum, and try listing JAR contents |
| Ant reports `curl`, `scp`, or `rsync` not found | Tool not installed or missing from `PATH` | Install tool on build agent or configure executable path |
| SCP reports host key verification failed | Host key missing or differs from stored value | Verify server fingerprint and update `known_hosts` via trusted channel |
| SCP reports permission denied | Wrong user, key, directory permission, or server policy | Check account, supplied key, and destination write permission |
| `<scp>` task unrecognized | Missing Ant optional SSH task or JSch dependency | Check Ant-JSch/JSch and compatible versions |
| `curl` errors yet Ant continues | Missing `--fail` or Ant not configured to fail on non-zero exit code | Use `--fail` and `failonerror="true"` |
| Upload succeeds but server lacks file | Uploaded to different endpoint/path or server handles storage separately | Confirm API endpoint, destination, and server response |
| Target file partially written when build aborted | Writing directly to final release filename | Upload to temporary name or new version directory, verify, then publish |
| Artifact checksum differs | Wrong file, modified content, or wrong checksum source | Compare against checksum from trusted source and re-download/re-transfer |

## 17. Checklist Before Downloading or Transferring Artifacts

- [ ] Right protocol chosen: HTTP/HTTPS, SCP, SFTP, rsync, or appropriate API.
- [ ] URL, artifact name, version, and destination path explicitly declared.
- [ ] File downloaded to temporary location before verification when avoiding partial files.
- [ ] Checksum or signature verified against a trusted source.
- [ ] Credentials supplied from secret store or build environment, not recorded in repository.
- [ ] SSH host key verified and stored in `known_hosts`.
- [ ] External tools installed at compatible versions on the build machine.
- [ ] `<exec>` arguments passed individually using `<arg>`.
- [ ] Transfer errors returned to Ant via `failonerror` or matching exit-code checks.
- [ ] Artifact transferred to a separate staging/version directory before publishing.
- [ ] File verified at destination before deploying or allowing user downloads.
- [ ] Logs contain no passwords, tokens, or private keys.

## 18. Conclusion

Ant `<get>` suits downloading artifacts over HTTP/HTTPS in simple workflows. When HTTP uploads, API calls, or header and authentication control are needed, `curl` can be used via `<exec>`. For SSH, use the optional `<scp>` task when libraries are properly configured, or invoke OpenSSH `scp` from the build environment. `rsync` fits synchronizing directory trees and transferring only deltas.

Regardless of the tool chosen, pin artifact versions, keep credentials outside the buildfile, verify hosts and checksums, transfer into a staging area before publishing, and let Ant detect process error codes. That way, downloading and transferring artifacts becomes a reproducible and diagnosable part of the release workflow.
