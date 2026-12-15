# Verifying Checksums, Runtime Versions, and Package Behavior Before Release

## 1. Why Must Packages Be Verified Before Release?

A Java application may run smoothly in a development environment yet fail after packaging or installing on user machines. Causes can include modified package files, an incorrect bundled runtime version, missing modules, wrong metadata, or unexpected installation behavior.

With `jpackage`, a release workflow must verify at least three areas:

1. **Artifact integrity:** whether the release file's checksum matches the checksum generated after packaging and signing complete.
2. **Actual runtime:** which runtime the application image contains, and whether that runtime has the exact version and modules the application needs.
3. **Package behavior:** whether the installer accurately installs the app, launcher, runtime, shortcuts, file associations, and uninstalls cleanly.

Distinguish three versions that often appear in workflows:

- Application version, declared in metadata such as `--app-version`.
- JDK version used to compile or invoke the packaging tool.
- Java runtime version actually placed inside the application image.

These three values are related yet not necessarily identical. Publishers must inspect the runtime inside the package rather than inferring it from the JDK installed on the build machine.

Lesson objectives:

- Generate and compare SHA-256 checksums for artifacts.
- Distinguish checksums from digital signatures.
- Verify signatures per platform.
- Locate and inspect the runtime bundled with the application.
- Confirm application version and package metadata.
- Test installation, execution, upgrade, and uninstallation in a clean environment.
- Build a checklist and store evidence before release.

## 2. Distinguishing Application Image, Installer, and Release Artifact

`jpackage` can generate an application image or a native installer. These two outputs serve different verification goals.

| Output | Purpose | How to Verify |
| --- | --- | --- |
| Application image | App directory containing launcher, app files, and runtime. | Run launcher directly; inspect runtime and config. |
| Native installer | Installable package such as MSI, EXE, DEB, RPM, PKG, or DMG. | Inspect metadata, signatures, install, upgrade, and uninstall. |
| Release archive | ZIP/TAR file containing an application image or distribution files. | Inspect archive contents and checksum of the final archive. |

Create the application image first:

~~~bash
jpackage \
    --type app-image \
    --name AcmeDesk \
    --input input \
    --main-jar acme-desk.jar \
    --main-class com.acme.desktop.Main \
    --app-version 2.1.0 \
    --dest dist
~~~

Then test running the launcher inside the application image. Once the image passes, create the installer from that image:

~~~bash
jpackage \
    --type msi \
    --name AcmeDesk \
    --app-version 2.1.0 \
    --app-image dist/AcmeDesk \
    --dest release
~~~

`msi` is a Windows format. On Linux and macOS, pick the package type matching the platform. `jpackage` does not build cross-platform native packages; each target platform needs its own packaging and testing workflow.

Do not treat `jpackage` exiting successfully as proof that the package is ready to release. A successful command confirms the tool wrote output, not that the application runs properly on user machines.

## 3. What Is a Checksum and What Does It Verify?

A checksum is a hash value calculated from file contents. Given the same algorithm and identical contents, the hash value matches. Even a tiny change to the file alters the hash with overwhelmingly high probability.

In release workflows, checksums help:

- Detect corrupted files during download or copying.
- Compare artifacts across two locations.
- Confirm the file a user received matches the file recorded in the release manifest.
- Detect whether an artifact changed after manifest generation.

Use SHA-256 for release checksums:

~~~text
SHA256 (AcmeDesk-2.1.0.msi) = <64 hex characters>
~~~

Do not use MD5 or SHA-1 as integrity protection against tampering. Those algorithms are unsuitable for modern security needs.

### Checksums Do Not Authenticate the Publisher Alone

If a package and its checksum file are downloaded from the same compromised source, an attacker could alter both. Therefore:

- Checksums compare contents.
- Digital signatures prove signing origin and integrity via a trust chain.
- Checksum manifests should be distributed via a trusted channel or digitally signed.

Checksums and digital signatures complement rather than replace each other.

## 4. Generating SHA-256 on Windows

PowerShell provides the `Get-FileHash` cmdlet. Its default algorithm is SHA-256, though release commands should specify the algorithm explicitly:

~~~powershell
Get-FileHash .\AcmeDesk-2.1.0.msi -Algorithm SHA256
~~~

Output fields include:

- `Algorithm`: algorithm used.
- `Hash`: hash value.
- `Path`: file path.

You can write the output into a manifest:

~~~powershell
$artifact = ".\AcmeDesk-2.1.0.msi"
$hash = (Get-FileHash $artifact -Algorithm SHA256).Hash
"$hash  AcmeDesk-2.1.0.msi" |
    Set-Content -Encoding ascii .\SHA256SUMS.txt
~~~

To verify a downloaded file:

~~~powershell
$expected = "<SHA256_EXPECTED>"
$actual = (Get-FileHash .\AcmeDesk-2.1.0.msi -Algorithm SHA256).Hash

if ($actual -ne $expected) {
    throw "Checksum mismatch"
}

"Checksum verified"
~~~

Do not copy hash values from examples into real releases. `<SHA256_EXPECTED>` must be replaced with the value retrieved from a trusted release manifest.

## 5. Generating and Checking SHA-256 on Linux and macOS

On Linux, use `sha256sum`:

~~~bash
sha256sum AcmeDesk-2.1.0.deb
~~~

Create a manifest:

~~~bash
sha256sum AcmeDesk-2.1.0.deb > SHA256SUMS
~~~

Verify files against the manifest:

~~~bash
sha256sum --check SHA256SUMS
~~~

On macOS, use `shasum`:

~~~bash
shasum -a 256 AcmeDesk-2.1.0.dmg
~~~

If verifying an archive containing an application image, compute the hash on the final archive:

~~~bash
tar -czf AcmeDesk-2.1.0-linux.tar.gz AcmeDesk/
sha256sum AcmeDesk-2.1.0-linux.tar.gz
~~~

An application image directory does not have a single simple file checksum like an installer. Two common options are:

- Package the directory into a ZIP/TAR and compute the checksum for the final archive.
- Create a manifest listing checksums of each individual file alongside its relative path structure.

When creating an archive, compute the checksum after the archive finishes building. Any subsequent change—even modifying a file or re-compressing—produces a different artifact requiring a new checksum.

## 6. When to Compute Checksums in the Release Workflow

Checksums must represent the exact file users download. Thus, compute checksums after all operations that modify the artifact have completed.

A reference order:

1. Build the application and prepare the runtime.
2. Create the application image.
3. Test the application image.
4. Create the native installer.
5. Sign the package or bundle if required by platform.
6. Verify the signature.
7. Compute SHA-256 on the final file after signing.
8. Generate the checksum manifest.
9. Sign the manifest or distribute it through a trusted channel.
10. Re-download the artifact from the distribution point and verify the checksum.

Never compute a checksum before signing and reuse that value for the signed file. Embedded signatures or signing metadata alter file bytes, making pre-signing and post-signing checksums differ.

If a package is re-signed or metadata is edited after hashing, regenerate checksums and the manifest.

## 7. Distinguishing Checksums from Digital Signatures

| Characteristic | SHA-256 Checksum | Digital Signature |
| --- | --- | --- |
| Based on | File contents and hash algorithm. | File contents, private key, and certificate/public key. |
| Detects file tampering | Yes, when compared to a trusted value. | Yes, upon successful signature verification. |
| Authenticates signer identity | No. | Can authenticate identity via trust chain and verification policy. |
| Requires keys/certificates | No, to compute hash. | Yes. |
| Distribution | Can use a checksum manifest. | Embedded or detached signature depending on format. |

A checksum file placed next to a package does not prove an official publisher built the package. To authenticate origin, users need to verify a digital signature or fetch a signed manifest from a trusted channel.

Before release, check:

- Is the signature valid?
- Does the certificate match the expected publisher?
- Is the certificate chain trusted by the OS?
- Does the signature carry a valid timestamp when policy requires it?
- Was the file altered after signing?

## 8. Verifying Signatures on Windows

If a package or executable is Authenticode-signed, use SignTool from the Windows SDK:

~~~powershell
signtool verify /pa /v .\AcmeDesk-2.1.0.msi
~~~

Key parts:

- `verify` requests signature verification.
- `/pa` uses the Default Authentication Verification Policy.
- `/v` prints verbose output including signer and check status.

Inspect further with PowerShell:

~~~powershell
Get-AuthenticodeSignature .\AcmeDesk-2.1.0.msi |
    Format-List Status, StatusMessage, SignerCertificate
~~~

When reviewing results, do not stop at seeing a signed status. Check:

- `Status` is valid.
- Publisher in the certificate matches the releasing organization.
- Certificate is still valid or has a valid timestamp per policy.
- Signature covers the exact released package file.

## 9. Verifying Signatures on macOS

For `.app` applications, use `codesign` to verify code signatures:

~~~bash
codesign --verify --deep --strict --verbose=2 "AcmeDesk.app"
~~~

This command checks signature validity and all components sealed under the code-signing layout.

View signer information:

~~~bash
codesign --display --verbose=4 "AcmeDesk.app"
~~~

To evaluate whether Gatekeeper accepts the app under the test machine's policy:

~~~bash
spctl --assess --type execute --verbose=4 "AcmeDesk.app"
~~~

These steps answer different questions:

- `codesign --verify` checks code signature validity.
- `spctl --assess` evaluates the app against macOS security policy on that machine.

A valid signature does not automatically prove the app is notarized or guaranteed accepted in all environments. When releasing outside the App Store under workflows requiring notarization, verify notarization status and test installing/running on target macOS versions.

After signing or notarizing, recalculate the checksum of the final distributed DMG or archive.

## 10. Checking Packages on Linux

For DEB packages, inspect metadata and contents:

~~~bash
dpkg-deb --info AcmeDesk-2.1.0.deb
dpkg-deb --contents AcmeDesk-2.1.0.deb
~~~

For RPM packages:

~~~bash
rpm -qpi AcmeDesk-2.1.0.rpm
rpm -qpl AcmeDesk-2.1.0.rpm
rpm --checksig --verbose AcmeDesk-2.1.0.rpm
~~~

These commands check:

- Package name and version.
- Package architecture.
- Maintainer/vendor metadata.
- List of files to be installed.
- RPM digests and signatures per system verification settings.

For DEB, integrity and origin authentication in distribution systems are typically protected via APT repository metadata and signatures. `dpkg-deb --info` and `--contents` mainly inspect package metadata/structure, not publisher signatures for standalone DEB files.

After inspecting package contents, test installing on a clean Linux machine or container matching supported distributions and architectures. Verify the launcher, install directories, file permissions, and uninstallation behavior.

## 11. Verifying the Actual Bundled Runtime

`jpackage` can generate a runtime with `jlink` or accept a prepared runtime via `--runtime-image`.

If `--runtime-image` is omitted, the tool generates a runtime based on the JDK running `jpackage` and modules needed by the application. If an existing runtime is passed, the application image uses the specified runtime.

Consequently, running `java --version` in the build machine's terminal does not prove the runtime inside the package has the same version.

### Runtime Location in Application Images

Directory layout depends on the platform. Common examples:

~~~text
Linux:
AcmeDesk/
  bin/
    AcmeDesk
  lib/
    app/
    runtime/
      bin/java

Windows:
AcmeDesk/
  AcmeDesk.exe
  app/
  runtime/
    bin/java.exe

macOS:
AcmeDesk.app/
  Contents/
    MacOS/
    app/
    runtime/
      Contents/
        Home/
          bin/java
~~~

This is a reference layout for application images. Some implementation details vary by JDK and platform. Use the actual runtime path inside the image under inspection.

### Checking the Bundled Runtime Version

On Linux:

~~~bash
./AcmeDesk/lib/runtime/bin/java --version
~~~

On Windows:

~~~powershell
.\AcmeDesk\runtime\bin\java.exe --version
~~~

On macOS:

~~~bash
./AcmeDesk.app/Contents/runtime/Contents/Home/bin/java --version
~~~

Compare the output with the product's target Java version. If using a custom runtime image, verify the source runtime before packaging and re-verify the runtime copied into the application image.

## 12. Checking Modules and Runtime Metadata

A `jlink`-created runtime may contain only required modules. Do not assume it resembles a full JDK installed on a developer machine.

List modules inside the runtime:

~~~bash
./runtime/bin/java --list-modules
~~~

On Windows:

~~~powershell
.\runtime\bin\java.exe --list-modules
~~~

Verify modules the application requires, such as:

- `java.base`
- `java.desktop` if the app uses AWT/Swing.
- `java.logging` if using the logging API.
- `java.sql` if using the JDBC API.
- Other modules matching actual dependencies.

Do not add modules solely because they normally exist in a full JDK. Confirm which modules the app and libraries genuinely need, then run smoke tests on the minimal runtime.

Runtime images usually contain a `release` file with build info and runtime configuration. You can read it to cross-check metadata:

~~~bash
cat runtime/release
~~~

On PowerShell:

~~~powershell
Get-Content .\runtime\release
~~~

The `release` file is supplementary evidence; running `java --version` and testing the application on the packaged runtime itself remains essential.

## 13. Distinguishing Application Version, Packaging JDK, and Runtime

One release can record three distinct values:

| Value | Verification Source | Meaning |
| --- | --- | --- |
| Application version | Package metadata and `--app-version` setting | Released product version. |
| Packaging JDK | `java --version` and `jpackage --version` on build machine | Toolset used to create the application image/installer. |
| Bundled runtime | Running `runtime/bin/java --version` in the image | Java version the packaged launcher executes. |

Example build record:

~~~text
Application: AcmeDesk 2.1.0
Packaging JDK: 21.0.x
jpackage: 21.0.x
Bundled runtime: 21.0.x
Target OS: Windows 11 x64
Package: AcmeDesk-2.1.0.msi
~~~

Version numbers in the example only illustrate how to document a build record. Substitute actual values from your build.

If the packaging JDK and bundled runtime differ in version, document the reason and verify compatibility. Avoid a vague generic `"Java version"` line that fails to clarify whether it refers to the build tool or the runtime users execute.

## 14. Testing Installation and Runtime Behavior

After checksums, signatures, and runtime pass inspection, install the package in a clean environment.

A clean environment should:

- Have no pre-installed development JDK/JRE if the product promises to carry its own runtime.
- Not rely on the build machine's `JAVA_HOME` or `PATH` environment variables.
- Use a user account and install privileges resembling target users.
- Match supported operating system, CPU architecture, and platform versions.
- Contain no leftover folders or files from previous installs masking errors.

Behaviors to verify:

1. Installer launches and completes without error.
2. Name, version, vendor, and install location match metadata.
3. Main launcher appears in the exact expected location.
4. Shortcuts/menu entries are created per configuration.
5. Application runs using the bundled runtime.
6. Core features work.
7. Config files, logs, and data are written to appropriate locations.
8. File associations open the right launcher if declared by the package.
9. File and directory permissions match the target user.
10. Application does not require an external JDK unless specified in product requirements.

If the application starts on the build machine yet fails on a clean machine, check launcher logs, bundled runtime, native dependencies, and permissions before modifying the package.

## 15. Verifying Upgrades, Uninstallation, and User Data

Packages must be verified across their entire lifecycle, not only first-time installation.

### Upgrade

Test upgrading from the previous released version:

- Does the new package properly recognize the old product?
- Are application files fully updated?
- Is the old runtime replaced by the new runtime?
- Do shortcuts and file associations remain accurate?
- Are user configuration and data preserved per policy?

### Uninstall

After uninstalling, verify:

- Application files and runtime are cleanly removed.
- Shortcuts/menu entries are cleaned up.
- File associations are restored or removed per design.
- User data is kept or deleted per published policy.
- No package-created services or processes remain uncleaned.

Never unexpectedly delete user data on uninstall. If the product preserves configuration or data, document the location and policy in operational documentation.

### Fresh Install After Uninstall

Test reinstalling after uninstalling to catch leftover files or registry entries causing conflicts. Test both per-user and system-wide installations if the product supports both modes.

## 16. Pre-Release Verification Workflow

You can follow this workflow for each release:

1. Record commit/source revision and application version.
2. Record vendor and versions of the JDK and `jpackage` used for building.
3. Build the application image via `--type app-image`.
4. Verify the runtime version using the executable inside the application image.
5. Verify required modules and run smoke tests.
6. Build the native installer on the matching platform.
7. Inspect package metadata and file lists.
8. Sign the package/bundle per platform requirements.
9. Verify signatures and publisher.
10. Compute SHA-256 on the final artifact after signing.
11. Generate the checksum manifest and protect it via a trusted channel or signature.
12. Install the package on a clean machine.
13. Verify launch, features, shortcuts, permissions, and file associations.
14. Verify upgrade and uninstall.
15. Download the artifact from the release channel and re-verify checksums.
16. Store test results, logs, checksums, signatures, and runtime metadata with the release.

If any step fails, halt releasing that artifact until the cause is identified and re-tested.

## 17. Release Checklist

| Item | Passing Criterion |
| --- | --- |
| Application version | Matches approved version. |
| Packaging JDK | Actual vendor and version recorded. |
| `jpackage` | Tool version recorded. |
| Bundled runtime | Executed `java --version` from image runtime and verified against target. |
| Required modules | Runtime includes all modules for tested features. |
| Package metadata | Name, version, vendor, architecture, and package type are accurate. |
| Package signature | Valid signature and right publisher when required by platform. |
| SHA-256 | Checksum computed from final post-signing artifact. |
| Checksum manifest | Stored or distributed through a trusted channel. |
| Clean install | Installs in an environment lacking a development JDK. |
| Launch | Launcher uses bundled runtime and opens the app. |
| Core functions | Smoke tests pass. |
| Upgrade | Upgrading from previous version succeeds. |
| Uninstall | Uninstalls cleanly and handles data per policy. |
| Download verification | File fetched from distribution channel matches checksum. |
| Release evidence | Logs, verification results, and build metadata are archived. |

## 18. Common Errors and Remedies

1. **Computing checksum before signing:** signing alters file bytes; recompute hash after signing.
2. **Comparing checksums against an untrusted source:** obtain the manifest from a trusted release channel or verify the manifest signature.
3. **Using MD5 or SHA-1 for release integrity:** use SHA-256 or a strong algorithm approved by release policy.
4. **Checking only `java --version` on the build machine:** run the Java executable inside the application image's runtime.
5. **Confusing application version with Java version:** record product version, packaging JDK, and bundled runtime separately.
6. **Assuming the runtime is a full JDK:** `jlink` runtimes typically contain only required modules and files; verify actual modules and features.
7. **Running only the application image on a developer machine:** install the installer in a clean environment to catch external dependencies.
8. **Checking only that installer generation succeeded:** verify metadata, signatures, installation, launcher, upgrade, and uninstall.
9. **Skipping verification after download:** recompute checksums on the downloaded file.
10. **Assuming a valid signature means OS acceptance:** also verify platform policy, notarization, or trust chain where applicable.
11. **Hardcoding runtime layout across all platforms:** resolve runtime paths according to the active platform and JDK's application image layout.
12. **Skipping file associations and shortcuts:** verify real user experience after installation.
13. **Failing to archive build records:** retain source revision, JDK, `jpackage`, runtime, package hash, and test results.
14. **Modifying artifacts after verification:** any edit after signing or hashing requires full re-verification.

## 19. Practice Exercises

1. Build an application image with `jpackage --type app-image` and locate the runtime on your current operating system.
2. Run `java --version` from the runtime inside the application image; compare with the JDK used to invoke `jpackage`.
3. Use `java --list-modules` to list runtime modules and cross-check against modules required by the application.
4. Generate SHA-256 for an installer using PowerShell `Get-FileHash`.
5. Create a manifest with `sha256sum` and verify using `sha256sum --check` on Linux.
6. Modify one byte in a copy of a package and observe the checksum change.
7. Explain why checksums and digital signatures solve two different problems.
8. Verify an MSI/EXE signature using `signtool verify /pa /v`.
9. Verify a macOS bundle using `codesign --verify --deep --strict` and evaluate Gatekeeper with `spctl`.
10. Inspect metadata and file lists of DEB/RPM packages.
11. Install a package on a VM without a development JDK and confirm the app runs via its bundled runtime.
12. Test upgrading from an older version, then uninstall and fresh install.
13. Draft a release manifest containing application version, packaging JDK, bundled runtime, target platform, package type, and SHA-256.
14. Write a verification checklist for a desktop app with shortcuts, file associations, and user data.

## Key Takeaways

Before releasing, check final artifacts with SHA-256 and verify digital signatures per platform. Checksums confirm file contents match reference values; digital signatures authenticate signing origin and integrity through a trust chain. Compute checksums after signing and protect manifests via trusted distribution channels. With `jpackage`, verify the actual runtime inside the application image by running the Java executable inside that runtime rather than inferring from the build machine's JDK. Track application version, packaging JDK, and bundled runtime separately. Finally, test install in a clean environment, check launcher and functionality, upgrade, uninstall, and re-download the artifact from the release channel for a final checksum check.

**Official References:**

- [JDK 16 – The jpackage Command](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html)
- [Current jpackage – Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)
- [Current jpackage – Command Reference](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Microsoft Learn – Get-FileHash](https://learn.microsoft.com/en-us/powershell/module/Microsoft.PowerShell.Utility/Get-FileHash)
- [Microsoft Learn – Use SignTool to Verify a File Signature](https://learn.microsoft.com/en-us/windows/win32/seccrypto/using-signtool-to-verify-a-file-signature)
- [Apple Developer – Verify a code signature](https://developer.apple.com/documentation/technotes/tn3161-inside-code-signing-certificates)
- [RPM – rpmkeys and package signature verification](https://rpm.org/docs/latest/man/rpmkeys.8.html)
