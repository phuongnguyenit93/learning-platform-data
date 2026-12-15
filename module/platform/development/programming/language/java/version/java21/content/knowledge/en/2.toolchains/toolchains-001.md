# Installing Vendor-Maintained JDK 21 Updates

Java 21 is an LTS (Long-Term Support) release. When a project needs to continue running on Java 21, keep major version 21 and apply patch updates in the 21.0.x branch from a vendor that still maintains that distribution. New updates typically include security patches, JVM bug fixes, standard library fixes, and time zone data updates; installing a new JDK lets the development environment receive these fixes without migrating the project to another major version.

As of November 16, 2026, the latest update branch published by vendors is JDK 21.0.13. For example, Eclipse Temurin published version 21.0.13 on October 30, 2026, and Amazon Corretto provides version 21.0.13. Check the vendor's release page right before installing because patch numbers and release dates may vary across distributions.

## Choosing a Maintained JDK 21 Distribution

OpenJDK is the shared open-source foundation. Vendors package, test, release, and set their own support schedules for their distributions. Therefore, the LTS label indicates a Java release line with a longer lifecycle, while the update window and support model still depend on the vendor.

| Distribution | Published Status and Timeline | When to Choose |
| --- | --- | --- |
| **Eclipse Temurin 21** by Eclipse Adoptium | LTS line; Adoptium publishes a maintenance window until at least December 2029. Community support; Eclipse does not directly provide commercial SLA contracts. | Suitable for learning, development, and deployment when you need a free, widely used OpenJDK build with an open release process. |
| **Amazon Corretto 21** | LTS line; Amazon plans to release the final update in July 2030 and end support in October 2030. Quarterly updates, with out-of-band emergency fixes when needed. | Suitable when you want an AWS-maintained distribution, especially in AWS environments or when you need a clearly published support schedule. |
| **Oracle JDK 21** | Oracle publishes Premier Support through September 2028 and Extended Support through September 2031. Starting with version 21.0.13 released after September 2026, Oracle JDK 21 transitions to the Oracle Technology Network License Agreement (OTN). | Choose when your organization has clearly verified Oracle licensing rights and support requirements. Read the OTN terms or hold appropriate support entitlements before deploying. |

Lifecycle sources: [Adoptium Support](https://adoptium.net/support), [Amazon Corretto FAQs](https://aws.amazon.com/corretto/faqs/), and [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html). Adoptium provides community support and guidance for finding commercial support providers on the [Temurin Support](https://adoptium.net/support) page. For Oracle JDK 21.0.13 and later, do not assume the free terms from earlier 21 releases still apply to commercial deployments; see the [Oracle Java SE Licensing FAQ](https://www.oracle.com/java/technologies/javase/jdk-faqs.html).

For most projects that need a free JDK 21, Temurin and Corretto are two practical options. Standardize on one distribution across developer machines, build machines, and runtime environments to minimize differences between environments. If an enterprise requires an SLA, choose a vendor with an appropriate support contract; community support does not replace an SLA response commitment.

## Checking the Environment Before Updating

Open a terminal or PowerShell and note the versions currently in use:

```bash
java -version
javac -version
```

`java` displays the runtime being invoked; `javac` confirms that the JDK compiler is available. If `javac` is not recognized, the machine may not have a JDK installed or `PATH` may not point to the JDK's `bin` directory.

Check the executable path to see which installation the operating system prioritizes:

```powershell
# Windows PowerShell
where.exe java
$env:JAVA_HOME
```

```bash
# macOS or Linux
command -v java
echo "$JAVA_HOME"
```

If the project uses Maven or Gradle, also check the JVM that the build tool is running on:

```bash
mvn -version
./gradlew -version
```

IDEs, Maven, Gradle, and launch scripts may select their own JDK. Therefore, the `java -version` output in the terminal alone is not enough to conclude that the entire project has switched to the new JDK.

Before downloading an installer, identify the operating system and CPU architecture. Choose the right `x64` (Intel/AMD 64-bit) or `aarch64`/`ARM64` (ARM 64-bit) package, the right operating system, and major version 21. When developing in Java, select the **JDK** package so you get `java`, `javac`, and the development tools.

## Downloading and Installing JDK 21

Download only stable releases from the vendor's official website or official repository. Do not use nightly builds, early-access builds, or an old archived release as your daily development environment. The [Eclipse Temurin 21](https://adoptium.net/temurin/releases/?version=21) download page lets you choose the version, operating system, architecture, and package format. The [Amazon Corretto 21 download page](https://docs.aws.amazon.com/corretto/latest/corretto-21-ug/downloads-list.html) provides installation packages along with SHA-256 checksums and signatures for the corresponding formats.

### Windows

1. Open the Temurin 21 or Corretto 21 download page, and choose **JDK**, Windows, and your machine's CPU architecture. For Temurin, download the `.msi` package; for Corretto, download the Windows `.msi` installer.
2. Verify the SHA-256 checksum of the downloaded file against the value published by the vendor. In PowerShell, run:

   ```powershell
   Get-FileHash .\ten-goi-cai.msi -Algorithm SHA256
   ```

3. Run the `.msi` file and complete the installer. Note the JDK 21 installation directory that was created.
4. Open **System Properties → Advanced → Environment Variables**. Create or update the `JAVA_HOME` variable to point to the JDK root directory, for example `C:\Program Files\Eclipse Adoptium\<jdk-21-directory>`; add `%JAVA_HOME%\bin` to `Path` and place it before any older Java paths.
5. Open a new terminal window to verify that the environment variables have been loaded.

If installing Amazon Corretto via MSI, AWS documentation also requires setting `JAVA_HOME` to the current version's installation directory and adding `%JAVA_HOME%\bin` to `PATH`. Refer to the [Corretto 21 Windows installation guide](https://docs.aws.amazon.com/corretto/latest/corretto-21-ug/windows-install.html).

### macOS

1. Download the `.pkg` package for Temurin 21 or Corretto 21. Select the matching Intel (`x64`) or Apple Silicon (`aarch64`) architecture.
2. Verify the SHA-256 checksum if the download page provides one. You can compute the checksum with:

   ```bash
   shasum -a 256 ten-goi-cai.pkg
   ```

3. Open the `.pkg` file and follow the installer. After installing, list the JDKs recognized by macOS:

   ```bash
   /usr/libexec/java_home -V
   ```

4. Select JDK 21 for the current terminal:

   ```bash
   export JAVA_HOME=$(/usr/libexec/java_home -v 21)
   export PATH="$JAVA_HOME/bin:$PATH"
   ```

   To apply this to subsequent terminal sessions, add those two `export` lines to your shell configuration file—typically `~/.zshrc` for zsh or `~/.bash_profile` for bash—and open a new terminal.

AWS documents the Corretto 21 installation location under `/Library/Java/JavaVirtualMachines/` and how to select `JAVA_HOME` in the [Corretto macOS installation guide](https://docs.aws.amazon.com/corretto/latest/corretto-21-ug/macos-install.html). The `java_home -v 21` command selects a JDK 21 recognized by macOS instead of hardcoding a directory containing a specific patch number.

### Debian or Ubuntu Linux

The example below installs Amazon Corretto 21 from the official AWS repository. Add the key and repository once on the machine:

```bash
wget -O - https://apt.corretto.aws/corretto.key \
  | sudo gpg --dearmor -o /usr/share/keyrings/corretto-keyring.gpg

echo "deb [signed-by=/usr/share/keyrings/corretto-keyring.gpg] https://apt.corretto.aws stable main" \
  | sudo tee /etc/apt/sources.list.d/corretto.list
```

Update the package index and install JDK 21:

```bash
sudo apt-get update
sudo apt-get install -y java-21-amazon-corretto-jdk
```

If this package is already installed and you only want the latest patch in the 21 branch, run:

```bash
sudo apt-get update
sudo apt-get install --only-upgrade java-21-amazon-corretto-jdk
```

### RPM-Based Linux (Amazon Linux, RHEL, or Compatible Systems)

Add the official Corretto key and repository:

```bash
sudo rpm --import https://yum.corretto.aws/corretto.key
sudo curl -L -o /etc/yum.repos.d/corretto.repo https://yum.corretto.aws/corretto.repo
```

Install JDK 21:

```bash
sudo yum install -y java-21-amazon-corretto-devel
```

When you need to update the installed package with new patches:

```bash
sudo yum update java-21-amazon-corretto-devel
```

On systems using `dnf`, you can replace `yum` with `dnf` in the corresponding commands. Package names and distribution-specific instructions are maintained in the [Corretto 21 Linux installation guide](https://docs.aws.amazon.com/corretto/latest/corretto-21-ug/generic-linux-install.html). If you choose Temurin, follow the official repository instructions at [Adoptium Linux installation](https://adoptium.net/installation/linux/) and install the `temurin-21-jdk` package.

## Selecting JDK 21 as the Active Version

Multiple Java major versions can be installed on the same machine. After installing an update, ensure that both `JAVA_HOME` and `PATH` point to the intended JDK 21.

- **Windows:** `JAVA_HOME` must point to the JDK 21 root directory; the `%JAVA_HOME%\bin` entry should appear before older Java paths in `Path`. Update the path if the installation directory changes after an upgrade.
- **macOS:** use `export JAVA_HOME=$(/usr/libexec/java_home -v 21)` to select an installed JDK 21. Place `$JAVA_HOME/bin` at the front of `PATH`.
- **Debian/Ubuntu:** if multiple JDKs coexist, select the runtime and compiler using `sudo update-alternatives --config java` and `sudo update-alternatives --config javac`.
- **RPM-based Linux:** on systems using alternatives, select `java` and `javac` respectively with `sudo alternatives --config java` and `sudo alternatives --config javac`.

Do not check only `java`. Some projects invoke `javac`, Maven, or Gradle directly; these tools must also use the same JDK 21. In your IDE, check the **Project SDK/JDK**, the JVM running Gradle, and the Maven runner JDK if configured separately.

## Verifying After Installation or Update

Close and reopen the terminal, then run:

```bash
java -version
javac -version
```

The output should report major version `21` and the installed patch version, for example `21.0.13`. The version string should also identify the vendor you selected, such as `Temurin` or `Corretto`. If `java` reports 21 but `javac` does not exist or reports a different major version, check `JAVA_HOME` and the order of entries in `PATH`.

Continue by verifying the build tools:

```bash
mvn -version
./gradlew -version
```

Check the JVM line in the output. Then run the project's build and tests. If the terminal uses JDK 21 but the build still uses another version, check the IDE's JDK settings, Maven toolchains, or Gradle Java toolchains. Restart the terminal, IDE, or background build daemon after changing environment variables so they pick up the new configuration.

Keep the older JDK while verifying the application and dependent services. Remove the old version only after confirming that no tool or application still needs it.

## Maintaining JDK 21 Updates

OpenJDK maintenance updates are typically released on a quarterly cycle, usually in January, April, July, and October. Adoptium publishes its release schedule on this cycle; Corretto also plans quarterly updates and may issue out-of-band emergency fixes. Follow your specific vendor's release page and support schedule rather than checking only once at installation time.

A periodic update workflow should include the following steps:

1. Check the official release page or repository to identify the latest JDK 21 patch release and the vendor's support status.
2. Update the JDK 21 package through the configured repository/package manager or download the new installer from the official page. Keep major version 21 if the project still requires Java 21.
3. Verify the checksum or digital signature published by the vendor before installing a manually downloaded package.
4. Update `JAVA_HOME` if the installation path changes; re-check `PATH`, the IDE, and build tools.
5. Run `java -version`, `javac -version`, and the project's build and tests. Record the verified JDK version in environment documentation or the CI pipeline.
6. Monitor the vendor's end-of-support timeline and plan a migration to a supported LTS release before the JDK 21 line reaches end of support.

When configuring CI, specify both the distribution and major version, such as Temurin 21 or Corretto 21. If strict build reproducibility is required, pin the exact tested patch/build number and update it proactively on a schedule. If you only lock the major version, configure the pipeline to refresh the JDK on an update schedule to pick up security patches in the 21 branch.

## Troubleshooting Common Issues

| Symptom | Common Cause | How to Check and Fix |
| --- | --- | --- |
| `java -version` still shows Java 17 or an older version | `PATH` prioritizes an older Java directory, or the terminal has not loaded the new environment variables. | Check `where.exe java` on Windows or `command -v java` on macOS/Linux; place `%JAVA_HOME%\bin` or `$JAVA_HOME/bin` for JDK 21 first. Open a new terminal. |
| `java` runs, but `javac` does not exist | Only a runtime is installed, or `PATH` does not include the JDK's `bin` directory. | Install the full JDK package and verify `JAVA_HOME` points to the JDK 21 root directory. |
| `java` and `javac` show two different versions | The two commands resolve from different paths, or the alternatives configuration is out of sync. | Check the paths of both commands; re-select `java` and `javac` using the alternatives tool on Linux. |
| Terminal uses Java 21, but IDE/build uses another version | The IDE, Maven runner, Gradle JVM, or toolchain has a separate JDK configuration. | Select JDK 21 in the project and build tool configuration; re-run `mvn -version` or `./gradlew -version`. |
| Installer fails to run or reports wrong architecture | Wrong package downloaded (x64 for an ARM64 machine or vice versa), or wrong operating system selected. | Check the machine architecture and download the matching package from the vendor's page. |
| Checksum or signature mismatch | Downloaded file is corrupted, came from the wrong source, or does not match the published release. | Do not install that file. Re-download from the official source and re-verify the checksum/signature. |

## Official Documentation

- [Eclipse Temurin 21 — Releases and Installers](https://adoptium.net/temurin/releases/?version=21)
- [Adoptium — Release Schedule and Support Timeline](https://adoptium.net/support)
- [Adoptium — Installation Guides by Operating System](https://adoptium.net/installation)
- [Adoptium — Installing Temurin on Linux](https://adoptium.net/installation/linux/)
- [Amazon Corretto — Support Schedule](https://aws.amazon.com/corretto/faqs/)
- [Amazon Corretto 21 — Downloads, Checksums, and Signatures](https://docs.aws.amazon.com/corretto/latest/corretto-21-ug/downloads-list.html)
- [Amazon Corretto 21 — Windows Installation](https://docs.aws.amazon.com/corretto/latest/corretto-21-ug/windows-install.html)
- [Amazon Corretto 21 — macOS Installation](https://docs.aws.amazon.com/corretto/latest/corretto-21-ug/macos-install.html)
- [Amazon Corretto 21 — Linux Installation](https://docs.aws.amazon.com/corretto/latest/corretto-21-ug/generic-linux-install.html)
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html)
- [Oracle — Java SE Licensing FAQ](https://www.oracle.com/java/technologies/javase/jdk-faqs.html)
