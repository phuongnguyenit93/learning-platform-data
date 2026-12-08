# Installing from Binaries and Verifying Downloads

Apache Tomcat can be installed by downloading a binary distribution, verifying the package's origin and integrity, extracting it into an installation directory, and configuring the Java runtime and execution permissions. This approach gives operators direct control over version selection, deployed contents, and straightforward upgrades or rollbacks between installations.

The installation process should distinguish three tasks:

1. **Choose the right release:** the Tomcat version must be compatible with Java and the APIs used by the application.
2. **Verify the downloaded package:** checksums detect data corruption or tampering; digital signatures verify the package was signed by a trusted release key.
3. **Install and verify runtime:** extract to the proper location, grant least-privilege permissions, configure Java, and confirm Tomcat starts.

Do not skip verification simply because the downloaded file has the right name or came from a familiar mirror. A corrupted, mismatched, or substituted package can cause installation failures, security issues, or misleading test results.

## 1. Choosing the Right Tomcat Distribution

### 1.1. Identify the Version Matching the Application

Before downloading, determine which Servlet/Jakarta Servlet version the application needs and whether the environment has a compatible Java runtime. Different Tomcat branches have different minimum Java requirements and API support. Check the Java requirements page and release notes of the exact branch before installing.

A critical point when upgrading from Tomcat 9 to Tomcat 10 or higher is the Servlet API namespace change from `javax.servlet` to `jakarta.servlet`. Applications and libraries compiled for the old namespace may require conversion or upgrading before running on the new Tomcat branch. Do not choose a version solely based on a higher version number.

Cross-check at least the following factors:

- The Java version installed on the server and the minimum Java version required by Tomcat.
- The Servlet/Jakarta Servlet version required by the application or framework.
- Whether libraries, monitoring agents, JDBC drivers, and integration components support the target Tomcat branch.
- Support policies and security updates for the Tomcat branch.
- Operating system, CPU architecture, and intended deployment method.

Check the documentation for the exact version rather than copying Java requirements from an old guide. Newer Tomcat versions may require newer Java than what is currently running in the environment.

### 1.2. Select the Core Binary Package

The official Apache Tomcat download page provides release packages for each branch and version. For standard server installations, choose the **Core** package under binary distributions:

| OS / Requirement | Common Package | Notes |
|---|---|---|
| Linux or Unix-like | `.tar.gz` | Suitable for standard `tar` tools available on servers |
| Windows | `.zip` | Can be extracted with File Explorer or PowerShell |
| Windows wanting service install via installer | Windows Service Installer if provided by the release | Separate packaging option; verify the exact version and corresponding signature/checksum |

The Core package contains the standard runtime structure such as `bin`, `conf`, `lib`, `logs`, `temp`, `webapps`, and `work`. Packages such as source code, standalone documentation, or deployer tools serve different purposes; do not accidentally download the source package when the goal is running standalone Tomcat.

Filenames typically take the form `apache-tomcat-<version>.tar.gz` or `apache-tomcat-<version>.zip`. Replace `<version>` with the exact version chosen. Do not hardcode a fixed version string in deployment scripts if pipelines need to upgrade across releases.

### 1.3. Download from Official Sources

Open the Apache Tomcat Download page at https://tomcat.apache.org/ and select the appropriate release branch. The download page may direct you to an appropriate Apache mirror. Download the Core package along with accompanying verification files if provided, typically including:

- A checksum file, such as SHA-512.
- A detached signature file, typically with a `.asc` extension.
- A `KEYS` release key list file to obtain public keys for signature verification.

Keep the downloaded filenames unchanged to simplify checksum and signature comparison. If downloading from a mirror, use the links provided by the project's official site.

## 2. Distinguishing Checksums and Digital Signatures

Checksums and digital signatures both help detect issues with downloaded packages, but answer two different questions.

| Mechanism | What It Checks | Limitations |
|---|---|---|
| SHA-512 checksum | Whether file contents produce the same hash value as published | If both the file and checksum are replaced on the same untrusted source, comparison can still match |
| OpenPGP digital signature | Whether the file was signed by the private key matching a verified public key | Requires verifying the public key fingerprint through a trusted channel |
| Archive structure check | Whether the file is readable and contains the expected structure | Does not verify the publisher or safety of contents |

A trustworthy release workflow should verify both checksum and signature when the project provides both. Checksums conveniently catch transfer corruption; digital signatures provide proof of the signing key's identity once the fingerprint is independently verified.

## 3. Verifying SHA-512 Checksums

Assume two files were downloaded:

- `apache-tomcat-<version>.tar.gz`
- `apache-tomcat-<version>.tar.gz.sha512`

Actual checksum filenames may vary depending on download packaging. Use the exact file provided alongside the release.

### 3.1. Linux

If the checksum file is formatted compatibly with `sha512sum -c` and the archive filename inside matches the file on disk:

~~~bash
sha512sum -c apache-tomcat-<version>.tar.gz.sha512
~~~

A successful result normally displays `OK`. If the tool reports `FAILED` or cannot find the referenced file, do not proceed with extraction; re-check filename, working directory, and checksum source.

If the checksum file contains only the hash string or uses another format, compute the value manually:

~~~bash
sha512sum apache-tomcat-<version>.tar.gz
~~~

Compare the entire SHA-512 string against the value published through the official download channel. Do not skip characters or compare only the first few characters.

### 3.2. macOS

You can use:

~~~bash
shasum -a 512 apache-tomcat-<version>.tar.gz
~~~

Compare the output against the SHA-512 published by the project. If using another compatible checksum verification tool on the system, ensure the selected algorithm is SHA-512.

### 3.3. Windows PowerShell

For the ZIP package:

~~~powershell
Get-FileHash .\apache-tomcat-<version>.zip -Algorithm SHA512
~~~

Or use the built-in utility:

~~~powershell
certutil -hashfile .\apache-tomcat-<version>.zip SHA512
~~~

Compare the resulting hash string against the checksum for the exact ZIP file. Do not use the `.tar.gz` checksum to check the `.zip` package, as the two archives have different byte contents and therefore different hashes.

### 3.4. Handling Checksum Mismatches

If the checksum does not match:

1. Halt the installation process and do not extract that archive.
2. Check whether the wrong version, wrong format, or wrong checksum file was downloaded.
3. Re-download both the archive and checksum from the official release page/mirror.
4. Recompute SHA-512 after download completion.
5. If it still mismatches, check release announcements or contact project support channels before using the package.

Never edit a checksum file manually to make a verification check pass.

## 4. Verifying OpenPGP Signatures

Checksums only prove the archive contents match the reference hash value. To verify the package was signed by a release key, use the detached OpenPGP signature if provided by the project.

### 4.1. Prepare the Public Keys

Download the `KEYS` file from the official Apache Tomcat project source or corresponding Apache release source. This file contains public keys used for signature verification. Import the keys into your keyring:

~~~bash
gpg --import KEYS
~~~

Importing keys only adds them to the keyring; it does not prove a key belongs to the expected publisher. Inspect the fingerprints:

~~~bash
gpg --fingerprint
~~~

Compare the signing key's fingerprint against information published over an independent, trusted channel, such as project verification documentation or authenticated release announcements. Do not rely solely on the display name or email address inside a key.

### 4.2. Verify the Detached Signature

Assume you have the archive and signature:

- `apache-tomcat-<version>.tar.gz`
- `apache-tomcat-<version>.tar.gz.asc`

Run:

~~~bash
gpg --verify apache-tomcat-<version>.tar.gz.asc apache-tomcat-<version>.tar.gz
~~~

On Windows, `gpg` commands can run in PowerShell if GnuPG is installed and both files are in the current directory. The argument order is signature file first, archive to verify second.

A valid result typically shows a message like `Good signature`. Verify that the key/fingerprint in the output matches the verified key. A good signature message from an unverified key identity is not sufficient to conclude the package was released by a trusted project.

GPG may display a warning that the key is not certified with a trusted signature. That warning differs from a signature failure. Evaluate fingerprints and trust according to organizational procedures; do not disable checks or ignore signature errors to proceed with installation.

### 4.3. When a Signature is Invalid

If GPG reports `BAD signature`, do not use the archive. Re-check:

- Whether the archive and `.asc` file belong to the same version and format.
- Whether downloaded files were accidentally renamed or swapped.
- Whether the public key being used has the publisher's true fingerprint.
- Whether the file was corrupted during download or storage.

If the signature remains invalid after re-downloading from official sources, stop deployment and verify against project release notices.

## 5. Inspecting the Archive Before Extraction

After verifying checksums/signatures, inspect the archive structure and ensure it is the correct Core package version.

### 5.1. Inspecting a TAR.GZ Package

List contents:

~~~bash
tar -tzf apache-tomcat-<version>.tar.gz | head -40
~~~

Verify the archive can be read completely:

~~~bash
gzip -t apache-tomcat-<version>.tar.gz
tar -tzf apache-tomcat-<version>.tar.gz > /dev/null
~~~

Normally, paths inside the archive reside beneath a single root directory named `apache-tomcat-<version>/`. Check that no abnormal paths escape the target directory, such as absolute paths or `../` components.

### 5.2. Inspecting a ZIP Package

On Windows PowerShell:

~~~powershell
Get-ChildItem .\apache-tomcat-<version>.zip
~~~

You can inspect the archive with:

~~~powershell
tar -tf .\apache-tomcat-<version>.zip
~~~

Or use an extraction utility with archive inspection capabilities. When extracting, ensure entries are placed inside the intended installation directory; never extract an unverified archive into a system directory.

### 5.3. Standard Directory Structure

A Core distribution normally contains the following directories:

| Directory | Role |
|---|---|
| `bin/` | Startup, shutdown, verification, and administrative scripts |
| `conf/` | Server, context, logging, and administrative user configurations |
| `lib/` | Tomcat shared libraries |
| `logs/` | Tomcat logs and access logs if configured |
| `temp/` | Runtime temporary files |
| `webapps/` | Deployed web applications |
| `work/` | Working data, such as compiled JSP contents |

Do not arbitrarily delete or move default directories before understanding which components use them. Some directories can be relocated via configuration or environment variables.

## 6. Installing on Linux from TAR.GZ

The example below illustrates installing a verified Tomcat Core release into `/opt`. Replace `<version>` with the actual version. Administrative commands require `sudo`; Tomcat will run under a dedicated system account.

### 6.1. Check Java

Check available Java:

~~~bash
java -version
~~~

If Tomcat requires a newer Java runtime, install a compatible JDK/JRE according to OS and organizational standards. If multiple Java versions exist, set `JAVA_HOME` explicitly so Tomcat does not inadvertently run with a different Java than tested.

Example setting variables in an administrative shell:

~~~bash
export JAVA_HOME=/usr/lib/jvm/java-<version>
export PATH="$JAVA_HOME/bin:$PATH"
~~~

The path above is an example; replace it with the actual Java directory. `JAVA_HOME` must point to the root directory of the JDK/JRE, not directly to its `bin` directory.

### 6.2. Create a Dedicated Runtime Account

Tomcat should not run as `root`. Create a dedicated system account without an interactive login shell. User creation syntax may vary across Linux distributions:

~~~bash
sudo useradd --system --user-group --create-home --home-dir /var/lib/tomcat --shell /usr/sbin/nologin tomcat
~~~

If the account or home directory already exists per server standards, verify and reuse it instead of creating duplicates. Do not grant `sudo` privileges to the Tomcat runtime account.

### 6.3. Extract into a Versioned Directory

Assume the archive has been downloaded and verified in the current directory:

~~~bash
sudo tar -xzf apache-tomcat-<version>.tar.gz -C /opt
~~~

This normally creates the directory:

~~~text
/opt/apache-tomcat-<version>/
~~~

Keep versioned directories to facilitate controlled upgrades and rollbacks. You can create a stable symlink `/opt/tomcat` pointing to the active version:

~~~bash
sudo ln -s /opt/apache-tomcat-<version> /opt/tomcat
~~~

If the symlink already exists, inspect its current target and version cutover procedure before modifying it; do not overwrite a link actively serving a system.

### 6.4. Set Permissions

A common pattern gives ownership of program and configuration files to `root`, read access to group `tomcat`, and ownership of writable runtime directories to the `tomcat` account:

~~~bash
sudo chown -R root:tomcat /opt/apache-tomcat-<version>
sudo chmod -R g+rX /opt/apache-tomcat-<version>
sudo chown -R tomcat:tomcat /opt/apache-tomcat-<version>/logs
sudo chown -R tomcat:tomcat /opt/apache-tomcat-<version>/temp
sudo chown -R tomcat:tomcat /opt/apache-tomcat-<version>/work
~~~

If an application or deployment method needs to write elsewhere, grant scoped permissions only as required. Avoid `chmod -R 777` or giving the Tomcat account write access to all configuration files and libraries. Exact permissions should align with groups, ACLs, SELinux/AppArmor, and OS policies.

### 6.5. Verify Structure and Version

Set environment variables for the verification session:

~~~bash
export CATALINA_HOME=/opt/tomcat
export CATALINA_BASE=/opt/tomcat
~~~

`CATALINA_HOME` points to the Tomcat installation; `CATALINA_BASE` identifies the runtime instance. For a simple single-instance setup, both variables can point to the same directory. When running multiple instances sharing one set of binaries, each instance typically has its own `CATALINA_BASE`.

Check the version:

~~~bash
sudo -u tomcat env JAVA_HOME="$JAVA_HOME" CATALINA_HOME="$CATALINA_HOME" CATALINA_BASE="$CATALINA_BASE" "$CATALINA_HOME/bin/catalina.sh" version
~~~

The output should show the expected Tomcat version and Java runtime. If the command reports Java not found or uses the wrong Java, check `JAVA_HOME`, execute permissions, and the `tomcat` user's environment.

### 6.6. Test Run in Foreground

To observe logs directly during the initial check:

~~~bash
sudo -u tomcat env JAVA_HOME="$JAVA_HOME" CATALINA_HOME="$CATALINA_HOME" CATALINA_BASE="$CATALINA_BASE" "$CATALINA_HOME/bin/catalina.sh" run
~~~

As the server starts, verify logs show no bind errors, config parsing errors, or library loading errors. Open another terminal and test:

~~~bash
curl -v http://127.0.0.1:8080/
~~~

If the default page or an HTTP response is returned, the path to the Connector is working. The exact HTTP status code depends on the deployed application and configuration; do not rely solely on a default welcome page to conclude business applications are ready.

End the test run using `Ctrl+C` in the foreground terminal. For long-term operation, use a service manager like systemd with the `tomcat` account, environment variables, and appropriate restart/logging policies; do not rely on an administrator's login shell to keep the server running.

## 7. Installing on Windows from ZIP

### 7.1. Check Java and Checksum

Open PowerShell:

~~~powershell
java -version
Get-FileHash .\apache-tomcat-<version>.zip -Algorithm SHA512
~~~

Compare the hash against the exact ZIP package's checksum. If organizational policy requires signature verification, perform the GPG step as described earlier.

### 7.2. Extract

For example, installing to drive C:

~~~powershell
New-Item -ItemType Directory -Force C:\Apps\Tomcat
Expand-Archive -LiteralPath .\apache-tomcat-<version>.zip -DestinationPath C:\Apps\Tomcat
~~~

The extracted directory is normally:

~~~text
C:\Apps\Tomcat\apache-tomcat-<version>\
~~~

Point `JAVA_HOME` to a compatible JDK/JRE directory. This can be set for the current PowerShell session:

~~~powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-<version>'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
~~~

Replace the example path with the actual installed Java directory.

### 7.3. Verify and Run

Run:

~~~powershell
Set-Location C:\Apps\Tomcat\apache-tomcat-<version>
.\bin\catalina.bat version
~~~

To run in foreground and view logs:

~~~powershell
.\bin\catalina.bat run
~~~

From another PowerShell window:

~~~powershell
Test-NetConnection 127.0.0.1 -Port 8080
Invoke-WebRequest http://127.0.0.1:8080/
~~~

When testing finishes, stop the foreground process with `Ctrl+C`. If running as a Windows Service is required, consult the service scripts and guides included with that exact release; the service configuration must explicitly specify the Java runtime, Tomcat paths, and a least-privilege service account.

## 8. Important Directory Variables

| Variable | Meaning | Example |
|---|---|---|
| `JAVA_HOME` | Root directory of the Java runtime used to run Tomcat | `/usr/lib/jvm/java-<version>` |
| `CATALINA_HOME` | Directory containing the Tomcat binaries | `/opt/tomcat` |
| `CATALINA_BASE` | Configuration/runtime data directory of an instance | `/var/lib/tomcat-instance-a` |

For a simple single instance, `CATALINA_HOME` and `CATALINA_BASE` can be identical. When running multiple instances, share `CATALINA_HOME` while separating `CATALINA_BASE` so each instance maintains independent configs, logs, webapps, `temp`, and `work`.

Do not place all runtime data into a directory shared across multiple instances. Separating bases limits blast radius during upgrades, restarts, or incident investigations on individual instances.

## 9. Post-Installation Checks

Before handing over an installation, perform the following verification steps:

| Item | How to Check | Expected Result |
|---|---|---|
| Download source | Cross-check release page and version | Right branch and Core package |
| Checksum | SHA-512 | Matches published value |
| Signature | GPG detached signature if available | Good signature from a key with verified fingerprint |
| Archive | Check structure and readability | No archive errors, proper directory layout |
| Java | `java -version`, `catalina.sh version`, or `catalina.bat version` | Compatible Java and Tomcat prints expected version |
| Permissions | Check owner/group and write rights | Tomcat runs under dedicated account, writing only to required runtime areas |
| Connector | `ss -ltnp` or `Get-NetTCPConnection` | Listening on expected address/port |
| HTTP | `curl` or `Invoke-WebRequest` | Response received from Connector |
| Logs | Startup and Catalina logs | No startup, bind, or config loading errors |

A single successful HTTP check only confirms the server accepts and responds to requests on the tested endpoint. Verify real applications, TLS, proxies, health checks, sessions, datasources, and integrations before considering the system production-ready.

## 10. Common Installation Errors

### 10.1. Java Not Found or Wrong Version

Tomcat fails to start and reports Java not found or an unsupported Java version. Check:

- `java -version` output under the account running Tomcat.
- Whether `JAVA_HOME` points to the actual Java directory.
- Whether the service manager receives the same environment variables as the admin shell.
- Whether the Java version meets the Tomcat branch's requirements.

Do not simply update `PATH` in `root`'s profile and assume the Tomcat service inherits the same environment.

### 10.2. Permission Denied

This error occurs when the Tomcat account cannot read binaries/configs or cannot write logs, `temp`, or `work`. Check owner, group, parent directory permissions, ACLs, and protections such as SELinux/AppArmor. Grant permissions to the exact needed directories; do not work around it by opening write permissions across the entire installation tree.

### 10.3. Address Already in Use

Another process is already using the address/port the Connector needs to bind. Use `ss -ltnp` on Linux or `Get-NetTCPConnection` on Windows to identify the process, then select an appropriate port or stop the conflicting service per operational procedures.

### 10.4. Extracted into Nested Directories

Some extraction steps create structures like `/opt/apache-tomcat-<version>/apache-tomcat-<version>/` if the archive already contains a root folder and the extraction command or copy step adds another layer. Check the location of `bin`, `conf`, and `lib`; `CATALINA_HOME` must point to the directory directly containing them.

### 10.5. Wrong or Corrupted Archive Downloaded

If `bin/catalina.sh`, `conf/server.xml`, or standard Core structure is missing, the wrong package may have been downloaded or extraction failed. Verify package name, checksum, signature, and archive contents before reinstalling.

## 11. Upgrading and Rolling Back with Versioned Directories

Keep each installation in its own directory, for example:

~~~text
/opt/
  apache-tomcat-<version-a>/
  apache-tomcat-<version-b>/
  tomcat -> apache-tomcat-<version-a>/
~~~

When upgrading, download and verify the new release, extract it into a new directory, prepare configurations, and verify application compatibility. Switch the symlink or service configuration to the new directory only after planning downtime, backups, and validation. If issues arise, you can revert to the previous version directory following a tested procedure.

Do not blindly copy the entire `conf` directory from an old version to a new one. Compare against sample configs and release notes; some attributes may have changed, been removed, or received new defaults. Application and runtime data directories must be managed separately, with backups and access controls.

## 12. Summary

Installing Tomcat from a binary distribution should follow this sequence: **choose the right version and Core package → download from official sources → verify SHA-512 and signature → inspect the archive → extract into a versioned directory → configure Java and permissions → test run and verify logs/sockets/HTTP**.

Checksums detect archives mismatched against published values; digital signatures verify release keys when fingerprints are trusted. After installation, confirm Tomcat uses the right Java, runs the right version, binds the expected address/port, and runs under a least-privilege account. These steps establish a safe foundation for Connector configuration, WAR deployment, and production operations in subsequent articles.
