# Verifying Native Packaging Tools Compatible with the Active JDK

`jpackage` builds an application image or native installer for a Java application. To produce an installer, the build machine must have the right JDK and the packaging tools used by that `jpackage` version. Having a tool installed on the machine is not enough to prove compatibility: you must verify the exact executable, version, availability on `PATH`, and the result of a test packaging run.

Tool requirements vary by operating system, output format, and JDK version. For instance, the JDK 16 guide specifies WiX Toolset for EXE/MSI on Windows, `rpm-build` for RPM on Red Hat, and `fakeroot` for DEB on Ubuntu. Newer JDK versions may add compatibility with newer toolchain versions. Therefore, do not copy one JDK's prerequisite list verbatim to another JDK.

In the Java 16 module, `jpackage` is a finalized tool and continues to be used in modern Java release workflows. This lesson shows how to verify the exact active JDK, check Windows/Linux/macOS toolchains, identify cases where older tools have reached end of support, and perform a smoke test using the exact `jpackage` binary used for release. The content focuses on verification practices that remain applicable, and does not recommend new deployments based on legacy toolchains.

## 1. Identifying the Exact JDK Used by `jpackage`

A machine may have multiple JDKs installed. Commands like `java`, `javac`, `jlink`, and `jpackage` are resolved via `PATH`; if different JDK directories appear earlier or later in `PATH`, they may not belong to the same installation.

On Windows PowerShell:

```powershell
$env:JAVA_HOME
Get-Command java -All
Get-Command jpackage -All
where.exe java
where.exe jpackage
java --version
jpackage --version
```

On Linux or macOS:

```bash
echo "$JAVA_HOME"
command -v java
command -v jpackage
java --version
jpackage --version
```

To ensure you are checking a specific JDK, invoke the executables inside `JAVA_HOME` directly:

```powershell
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\jpackage.exe" --version
```

```bash
"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/jpackage" --version
```

Confirm the following results:

- `java` and `jpackage` belong to the intended JDK installation.
- The displayed version matches the chosen JDK version.
- `jpackage` is present on the target build platform and supports the package type to be created.
- The CI runner and developer machines use the same JDK major version or have a clear test matrix.

Do not rely solely on `java --version`. If `java` points to JDK 25 while `jpackage` points to JDK 16, installing a toolchain based on JDK 25 documentation will not give the running `jpackage` command those newer capabilities.

## 2. Reading Prerequisites for the Exact JDK Version

Before installing additional tools, open the `jpackage` documentation for the active JDK and check:

1. Whether the operating system and package format are supported.
2. Which external tools are mandatory prerequisites.
3. The executable names that `jpackage` searches for in `PATH`.
4. Minimum supported version or major versions.
5. Which options introduce extra prerequisites, such as signing or custom icons.
6. Compatibility changes in the JDK release notes.

You can list the options of the exact executable with:

```bash
jpackage --help
jpackage --version
```

`--help` shows package types and options for the current JDK, but does not replace the prerequisites section in the documentation. If using a JDK distribution from another vendor, check that vendor's documentation and test on the runner that builds the artifacts.

## 3. Windows: Verifying WiX Toolset

For JDK 16, the `jpackage` documentation requires WiX Toolset for Windows `exe` and `msi` formats. The tools JDK 16 looks for are `candle.exe` and `light.exe`.

Check on PowerShell:

```powershell
Get-Command jpackage -All
Get-Command candle.exe -All
Get-Command light.exe -All
where.exe jpackage
where.exe candle.exe
where.exe light.exe
```

If the WiX commands are found, verify the version using the method supported by the installed WiX release. For WiX v3, you can inspect program details with:

```powershell
candle.exe -?
light.exe -?
```

For newer WiX major versions using the `wix` CLI, check:

```powershell
Get-Command wix -All
wix --version
```

Do not treat the presence of `wix.exe` on `PATH` as sufficient proof for JDK 16. JDK 16 shipped with WiX v3 integration based on `candle.exe` and `light.exe`; support for the CLI of newer WiX majors depends on capabilities added in later JDKs.

### WiX Lifecycle Note

JDK 16 documentation specifies WiX 3.0 or later. However, WiX v3 reached end of community support on February 6, 2025. WiX v4 reached end of community support on February 5, 2025, and WiX v5 reached end of community support on February 5, 2026. Do not make these end-of-support versions the default for new pipelines.

JDK 24 added support for WiX v4 and v5 alongside v3, and can automatically select the newest supported WiX version and convert custom WiX sources from v3 format to v4. That does not mean older JDKs share the same capability. According to the current WiX lifecycle, v6 and v7 still have active community support, but you must verify exactly whether your active JDK supports those major versions before standardizing a pipeline on them.

If a JDK only works with a WiX major version that has reached end of community support, consider upgrading the JDK to a version supporting a maintained toolchain, or using an independently maintained MSI/EXE creation workflow. If an older environment must be retained due to product constraints, ensure extended security support and clear risk controls are in place; do not install an unpatched legacy toolchain onto a new build system.

## 4. Linux: Verifying DEB and RPM Tools

On Linux, prerequisites depend on the package format and distribution family. The JDK 16 `jpackage` guide specifies:

- For RPM on Red Hat Linux, the `rpm-build` package, which provides the `rpmbuild` tool.
- For DEB on Ubuntu Linux, the `fakeroot` package.

Check the executables:

```bash
command -v jpackage
jpackage --version
command -v dpkg-deb
dpkg-deb --version
command -v fakeroot
fakeroot --version
command -v rpmbuild
rpmbuild --version
rpm --version
```

Not every Linux machine needs both DEB and RPM toolsets. Only install and verify the toolchain matching the package type the job builds.

### Debian and Ubuntu

`dpkg-deb` belongs to the Debian package management toolset; `fakeroot` is typically needed for DEB creation per the `jpackage` guide on Ubuntu. On minimal Debian/Ubuntu machines, check both commands separately because having `apt` does not guarantee `fakeroot` is installed.

If `fakeroot` is missing on Ubuntu, install it with the system package manager according to build machine policy:

```bash
sudo apt update
sudo apt install fakeroot
```

After installation, confirm `command -v fakeroot` and `fakeroot --version`. You do not need to run install commands on every runner if the CI image already provides the right dependencies.

### Fedora, RHEL, and RPM Systems

`rpmbuild` is typically provided by the `rpm-build` package. Verify:

```bash
command -v rpmbuild
rpmbuild --version
```

On DNF-based systems, install the prerequisite with:

```bash
sudo dnf install rpm-build
```

The package manager name or install command may differ by distribution version. On SUSE or other environments, use the system's official repository and re-check the executables required by `jpackage`.

### Distinguishing Package Creation Tools from Package Installation Tools

`dpkg-deb` and `rpmbuild` are package creation tools; `apt`, `dnf`, and `zypper` are primarily used by users to install and manage packages. Having `apt` or `dnf` does not mean all packaging prerequisites are ready.

## 5. macOS: Verifying Packaging Tools and Xcode Command Line Tools

`jpackage` creates `pkg` or `dmg` on macOS using native operating system tools. When customizing the workflow, confirm that the packaging utilities are available and properly configured:

```bash
command -v jpackage
jpackage --version
command -v pkgbuild
command -v productbuild
command -v hdiutil
pkgbuild --help
productbuild --help
hdiutil help
```

According to the JDK 16 `jpackage` guide, Xcode Command Line Tools are required when using `--mac-sign` to request package signing or `--icon` to customize the DMG icon. Check the location of the toolset:

```bash
xcode-select -p
codesign --version
xcrun --find notarytool
xcrun notarytool --help
```

`xcode-select -p` confirms the active developer tools path. If signing or custom icon options are used in CI, verify that the required tools exist on the runner and match the Xcode/Command Line Tools version required by the release workflow.

Code signing and notarization are separate release steps requiring the appropriate publisher identity, certificates, and credentials. `jpackage` successfully creating a DMG/PKG file does not prove the application is signed, notarized, or passes Gatekeeper.

## 6. What Does `app-image` Verify?

`app-image` is a packaged application bundle containing the launcher, application, and runtime if bundled. This is a good way to verify the JAR, main class, resources, and runtime image before creating an installer:

```bash
jpackage \
  --type app-image \
  --name ToolCheck \
  --input build/libs \
  --main-jar tool-check.jar \
  --main-class com.example.tools.Main \
  --dest build/package-test \
  --verbose
```

Replace `build/libs`, `tool-check.jar`, and the main class name with your application's artifacts. This command checks the ability to create an application image on the current platform. It does not confirm that WiX, `fakeroot`, `rpmbuild`, or the entire installer toolchain works, because `app-image` does not create EXE/MSI/DEB/RPM/DMG/PKG.

Once `app-image` works, run an additional smoke test with the exact installer type to be released. For example, on Linux:

```bash
jpackage \
  --type deb \
  --name ToolCheck \
  --input build/libs \
  --main-jar tool-check.jar \
  --main-class com.example.tools.Main \
  --dest build/package-test \
  --temp build/jpackage-temp \
  --verbose
```

On Windows, replace `--type deb` with `--type msi` or `exe`; on macOS, use `pkg` or `dmg`. The `--temp` directory must be new or empty as required by the command; when re-running, use a different temporary directory or clean the test build directory beforehand.

## 7. Smoke Tests by Platform

A reliable check must run on the same runner type and exact JDK version used for release:

| Platform | Toolchain Check | Package Smoke Test |
|---|---|---|
| Windows | `jpackage --version`, `where.exe candle.exe`, `where.exe light.exe`, `wix --version` if the JDK supports that CLI | Build `--type msi` or `--type exe`, then test installing on a clean Windows machine. |
| Debian/Ubuntu | `dpkg-deb --version`, `fakeroot --version` | Build `--type deb`, test installing on the target distribution. |
| Fedora/RHEL | `rpmbuild --version`, `rpm --version` | Build `--type rpm`, test installing on the target distribution. |
| macOS | `pkgbuild`, `productbuild`, `hdiutil`; check Xcode tools if signing or customizing icons | Build `--type pkg` or `--type dmg`, test opening/installing on the target macOS. |

After successful creation, inspect the launcher, runtime, resources, icon, metadata, signature, upgrade, and uninstallation. Do not conclude compatibility solely because `--version` commands succeed.

## 8. Using `--verbose` and a Temp Directory to Troubleshoot

When `jpackage` reports an error, re-run with `--verbose` to obtain more details. To retain intermediate files, point `--temp` to a new or empty directory:

```bash
jpackage \
  --type app-image \
  --name ToolCheck \
  --input build/libs \
  --main-jar tool-check.jar \
  --main-class com.example.tools.Main \
  --dest build/package-test \
  --temp build/jpackage-debug \
  --verbose
```

Read the output to distinguish error categories:

- **Tool not found:** executable is not installed, missing from `PATH`, or the shell/runner uses a different `PATH`.
- **Wrong version or CLI:** the JDK invokes a tool using names or arguments not provided by the installed major version.
- **Permission error:** the runner lacks write access to the temporary or output directory, or cannot execute a step requiring administrative privileges.
- **Wrong package format:** selecting a package type unsupported on the current operating system.
- **Application error:** missing JAR, main class, resources, or runtime modules; this is not necessarily a native toolchain issue.
- **Signing error:** missing certificate, identity, entitlement, or notarization configuration; the package may have been created but is not yet eligible for release.

If multiple toolchain versions coexist, check the exact executable the process invokes. Do not only inspect the list of installed programs; `PATH` may prioritize a different version.

## 9. Pinning Toolchain Versions in CI

For reproducible builds, each CI job should record:

- JDK vendor, version, and path.
- Output of `java --version`, `jpackage --version`, and `jlink --version`.
- Operating system, runner version, and CPU architecture.
- Version of WiX, `fakeroot`, `rpmbuild`, Xcode Command Line Tools, or relevant native utilities.
- Generated package type and the full `jpackage` command.
- `--verbose` logs, artifact checksums, and smoke test results.

Example diagnostic step at the start of a Linux job:

```bash
echo "JAVA_HOME=$JAVA_HOME"
command -v java
command -v jpackage
java --version
jpackage --version
jlink --version
command -v fakeroot && fakeroot --version
command -v rpmbuild && rpmbuild --version
```

In CI scripts, if a tool is a prerequisite for the job, fail early when the tool is missing instead of ignoring errors by making every check optional. DEB jobs should verify DEB tools; RPM jobs should verify RPM tools; macOS signing jobs should verify Xcode tools and signing configuration.

Do not upgrade a toolchain to a new major version in the same change as packaging logic without separate testing. When upgrading the JDK or WiX, create a compatibility test branch, build real artifacts, and test installation before updating the main release configuration.

## 10. Decision Matrix When Tools Are Incompatible

| Situation | Appropriate Action |
|---|---|
| JDK cannot find tool even though installed | Check `PATH`, `JAVA_HOME`, and the actual executable; restart runner/shell if environment just changed. |
| Tool is present but CLI does not match major invoked by JDK | Check JDK release notes; select a verified combination or upgrade JDK. |
| JDK 16 requires WiX v3 but new policy forbids end-of-support WiX | Do not introduce unpatched WiX v3 into new pipelines; consider upgrading JDK or using an independently maintained installer workflow. |
| Newer JDK supports new WiX major but custom WiX sources are incompatible | Use the source format supported by the JDK or convert per documentation; re-run smoke tests. |
| Missing `fakeroot` when building DEB | Install the `fakeroot` package from the distribution repository and re-verify. |
| Missing `rpmbuild` when building RPM | Install `rpm-build` or equivalent package on the RPM system and re-verify. |
| `app-image` succeeds but installer fails | Check installer-specific prerequisites; `app-image` does not verify the package creation toolchain. |
| Package builds but signing/notarization fails | Check certificates, identities, entitlements, accounts, and platform security toolchains. |

If a maintained combination of JDK and tools cannot be used, separate native installer creation into another packaging tool with an appropriate support lifecycle. The JAR or application image can serve as input to that process, but the launcher, runtime, metadata, upgrade, and uninstallation must be re-tested.

## 11. Checklist Before Moving a Toolchain to Production

- Confirmed the exact JDK and exact `jpackage` that CI will invoke.
- Read prerequisites and release notes for the exact JDK rather than copying from another version.
- All mandatory executables are on the runner's `PATH` and at the right versions.
- The WiX version in use is still supported and confirmed compatible with the active JDK.
- DEB/RPM tools have been verified on the right Linux family.
- macOS tools and Xcode Command Line Tools are ready if using signing or custom icons.
- `app-image` builds and runs successfully.
- The real native installer has been built with the intended `--type`.
- The package has been installed, launched, upgraded, and uninstalled in testing on the target platform.
- Logs, tool versions, and artifacts are stored so builds can be reproduced.

## 12. Applying This in Modern Java Workflows

- Treat the JDK version as part of the toolchain, not just the version used to run the application.
- Verify executables and versions instead of relying solely on machine installation status.
- Distinguish prerequisites for `app-image` from prerequisites for specific installers.
- Use documentation for the exact JDK to identify WiX, `fakeroot`, `rpm-build`, and Xcode tools.
- Monitor external tool support lifecycles; avoid using unpatched end-of-life majors in new pipelines.
- Run smoke tests using the exact package type to be released on the target runner.
- Record JDK, toolchain, OS, architecture, and logs for artifact reproducibility.

Verifying packaging tools requires confirming three things: the right JDK version, the exact executables the JDK invokes, and the ability to build and install a real package. Prerequisite lists in documentation are the starting point; smoke testing on the target runner confirms the active combination works. This keeps `jpackage` workflows stable and avoids relying on unsupported tools.

## References

- [Oracle JDK 16 — Packaging Overview](https://docs.oracle.com/en/java/javase/16/jpackage/packaging-overview.html)
- [Oracle JDK 16 — The jpackage Command](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html)
- [Oracle JDK 24 Release Notes — jpackage supports WiX Toolset v4 and v5](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html)
- [FireGiant — WiX Toolset lifecycle and supported versions](https://docs.firegiant.com/wix/)
