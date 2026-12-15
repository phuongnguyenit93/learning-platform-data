# Target-Platform Package Signing Workflow and Output Signature Verification

When releasing a Java application as a native installer, generating EXE, MSI, PKG, DMG, DEB, or RPM files only completes the packaging step. Before distribution, you must sign the artifact using an identity suited to the operating system, verify the signature, and re-verify the exact final file that will be downloaded or installed.

Signing workflows differ by platform:

- Windows uses Authenticode to sign executables and installers such as EXE and MSI.
- macOS uses code signing for app bundles, executables, and installers; directly distributed Developer ID apps also require notarization.
- RPM supports OpenPGP signatures embedded directly into the package.
- For DEB, APT normally authenticates repositories through signed Release metadata and package checksums. This is a repository trust chain, not an OpenPGP signature attached directly to individual DEB files.

In the Java 16 module, jpackage is a stable packaging tool and continues to be used in modern Java workflows. This lesson focuses on signing artifacts on runners matching the target platform, protecting signing keys, verifying identity and integrity, checking timestamps/notarization, and releasing only verified artifacts. Verify options of the exact JDK and OS signing tools; do not assume jpackage automatically signs every package type.

## 1. What Does a Package Signature Protect?

A digital signature binds an artifact to a signing identity and enables recipients to check whether contents were altered after signing. Depending on the ecosystem, signatures also allow package managers or operating systems to authenticate the distribution source.

A solid signing workflow checks several things:

1. **Identity:** the certificate or public key belongs to the right publisher.
2. **Integrity:** artifact contents have not been modified after signing.
3. **Trust chain:** the certificate chains up to a CA or root key trusted by the receiving machine.
4. **Signing time:** a valid timestamp allows the signature to remain verifiable after the signing certificate expires, depending on policy and revocation status.
5. **Exact artifact:** the verified file must be the exact file that gets released.
6. **Platform policy compliance:** the signature satisfies Authenticode, Gatekeeper, APT, or RPM requirements of the target environment.

A signature does not prove software is free of vulnerabilities or malware. It proves origin under the signing identity and detects tampering of signed contents. Apple's notarization is likewise an automated check under Apple policies, not quality testing or App Review.

## 2. Distinguishing Code Signing, Installer Signing, and Repository Signing

A release can have multiple artifact layers:

| Layer | Examples | Purpose |
|---|---|---|
| Code inside the app | EXE, DLL, Mach-O, frameworks, helpers | Authenticates executable components when loaded or run by the OS. |
| Application image | `app-image` directory or app bundle | Protects launcher, runtime, and bundled code. |
| Native installer | EXE/MSI, PKG, RPM | Authenticates the installer file downloaded by users. |
| Distribution container | DMG, ZIP | Protects the container or supports Gatekeeper/notarization on macOS. |
| Repository metadata | APT InRelease/Release.gpg, RPM repomd.xml | Authenticates metadata and package checksums inside a repository. |

Signing one layer does not automatically sign other layers. For instance, signing an EXE inside the application image does not mean the outer MSI is signed; signing an MSI does not replace signing embedded code if deployment policy requires code signing on those executables.

Similarly, an APT repository signature authenticates repository metadata and published package checksums. It is not a signature embedded directly in the DEB file. Know whether you are verifying code, installer, or repository to choose the right tool.

## 3. General Rule: Build and Sign on the Target Platform

jpackage builds native packages for the running platform. There is no jpackage-supported cross-platform workflow to create Windows installers on Linux or macOS installers on Windows. Therefore, pipelines should provide matching runners:

| Artifact | Suitable Runner | Signing/Verification Tools |
|---|---|---|
| EXE/MSI | Windows | SignTool / Windows SDK |
| PKG/DMG/app bundle | macOS | codesign, productsign/pkgbuild/productbuild, notarytool, stapler |
| RPM | RPM-family Linux or compatible build environment | rpmsign, rpm |
| DEB and APT repository | Debian-family Linux or compatible build environment | apt-ftparchive, GPG, APT |

Runners must have managed JDK versions, SDKs, package toolchains, and certificates/keys. Do not place private keys into source repositories or store them inside application images.

The two-stage `app-image` then installer workflow is useful when executables inside the image must be signed before building the installer. With the direct workflow, jpackage builds the package first; additional signing steps are run on the artifact afterward, according to each platform's capabilities.

## 4. Artifact Processing Order

A general pipeline can be structured as follows:

~~~text
Source + dependencies
        |
        v
Build JAR and runtime
        |
        v
Create application image
        |
        v
Sign inner code when required
        |
        v
Create native installer/package
        |
        v
Sign final installer or repository metadata
        |
        v
Verify signature, identity, timestamp and integrity
        |
        v
Install/test on a clean target system
        |
        v
Generate checksum and publish the verified artifact
~~~

Do not modify files after signing. If changing an executable, a resource covered by the signature, the installer, or repository metadata, regenerate and re-verify the corresponding signature.

## 5. Protecting Signing Keys and Release Identity

The private key is the most critical security asset in a signing workflow. Anyone holding the private key can produce signatures under the publisher's identity, so usage permissions must be restricted.

Principles to apply:

- Prefer hardware security modules, cloud key vaults, or vendor remote signing services when appropriate.
- If using certificate files, protect files and passwords with CI secret stores; do not commit them to Git.
- Grant signing permissions only to release jobs; routine build and test jobs do not need private keys.
- Use dedicated runner accounts with least privilege.
- Log certificate fingerprint, key ID, signer identity, signing timestamp, and artifact digest.
- Plan for certificate/key renewal, revocation, and rotation.
- Never print passwords, tokens, private keys, or secret contents into logs.
- Never use development keys or self-signed certificates for public releases.

Public keys, certificate chains, or repository keys must be distributed through a trusted channel. If recipients fetch a public key from the same unauthenticated location as the package, the trust chain can be broken.

## 6. Windows: Signing EXE and MSI with Authenticode

### 6.1. Tools and Certificates

On Windows, Microsoft SignTool is part of the Windows SDK. It signs, timestamps, and verifies Authenticode-supported files, including EXE, DLL, and MSI.

Certificates must have the Code Signing purpose and a matching private key. Certificates can be installed in the user/machine certificate store or accessed via hardware/remote signing providers supported by SignTool.

Inspect certificates in the store:

~~~powershell
Get-ChildItem Cert:\CurrentUser\My | Select-Object Subject, Thumbprint, NotAfter, HasPrivateKey
~~~

Ensure the certificate is valid, has a private key, and matches the publisher identity. When selecting an exact certificate in CI, use a controlled thumbprint or subject rather than relying on the first certificate found.

### 6.2. Signing EXE or MSI

Example of signing an EXE using an eligible certificate in the store:

~~~powershell
signtool sign /a /fd SHA256 /tr https://timestamp.digicert.com /td SHA256 InventoryDesk-Setup.exe
~~~

Sign an MSI following the same principle:

~~~powershell
signtool sign /a /fd SHA256 /tr https://timestamp.digicert.com /td SHA256 InventoryDesk-1.4.0.msi
~~~

Meaning:

- **/a** automatically selects a suitable certificate in the store. In pipelines with multiple certificates, select a specific identity by subject or thumbprint.
- **/fd SHA256** selects the file digest algorithm.
- **/tr** uses an RFC 3161 timestamp server.
- **/td SHA256** selects the digest algorithm for the timestamp.

SHA-256 and RFC 3161 timestamps are the right choices for new releases. Do not build new pipelines relying on SHA-1 or legacy timestamping solely to retain compatibility with very old unsupported Windows versions.

If using a PFX certificate in a controlled environment, SignTool can accept certificate paths and passwords via its corresponding options. Avoid passing plaintext passwords on command lines or in CI logs; prefer certificate stores, HSMs, or proper secret integrations.

### 6.3. Verifying Windows Signatures

After signing, verify the exact file to be released:

~~~powershell
signtool verify /pa /all /v InventoryDesk-Setup.exe
signtool verify /pa /all /v InventoryDesk-1.4.0.msi
~~~

**/pa** uses the default Authenticode verification policy. **/all** verifies all signatures if a file carries multiple signatures; **/v** displays verbose output.

You can inspect signature details via PowerShell:

~~~powershell
Get-AuthenticodeSignature .\InventoryDesk-Setup.exe | Format-List Status, StatusMessage, SignerCertificate, TimeStamperCertificate
~~~

Release only when Status is Valid, SignerCertificate matches the publisher, and the timestamp is valid. SignTool's exit code must be checked in CI; do not merely grep for "Successfully verified" in logs.

### 6.4. Signing Launchers and DLLs Inside the Application Image

If application executables must be signed separately before creating the MSI/EXE:

1. Create the application image on Windows using jpackage.
2. List launcher EXEs, helper EXEs, and native DLLs supplied by the application.
3. Sign product binaries using SignTool.
4. Verify each binary.
5. Create the installer from the signed application image.
6. Sign the final MSI/EXE file.
7. Re-verify the final installer.

Example signing the launcher:

~~~powershell
signtool sign /a /fd SHA256 /tr https://timestamp.digicert.com /td SHA256 build\app-image\InventoryDesk\InventoryDesk.exe
signtool verify /pa /all /v build\app-image\InventoryDesk\InventoryDesk.exe
~~~

Sign only product binaries and components required by release policy. Do not arbitrarily modify or re-sign third-party runtime files; preserve vendor signatures and verify their validity.

## 7. jpackage and Windows Signing

The JDK 16 jpackage man page has no Windows option equivalent to **--mac-sign**. Therefore, the typical Windows workflow builds the package with jpackage and then runs SignTool to sign the final EXE/MSI.

Example creating an MSI:

~~~powershell
jpackage --type msi --name InventoryDesk --app-version 1.4.0 --input build\input --main-jar inventory-app.jar --main-class com.example.inventory.Main --dest dist
~~~

Then sign and verify:

~~~powershell
signtool sign /a /fd SHA256 /tr https://timestamp.digicert.com /td SHA256 dist\InventoryDesk-1.4.0.msi
signtool verify /pa /all /v dist\InventoryDesk-1.4.0.msi
~~~

If the launcher needs signing before building the MSI, build `app-image` first, sign the necessary binaries, and then invoke jpackage with **--app-image**. Do not modify files inside the MSI after signing the MSI.

## 8. macOS: Signing App Bundles and Installers

### 8.1. Choosing the Right Signing Identity

For direct distribution outside the Mac App Store:

- Use **Developer ID Application** to sign app bundles, executables, frameworks, and embedded code.
- Use **Developer ID Installer** to sign PKG installer packages.
- If distributing a DMG, sign the app before placing it into the image. You can also sign the DMG per distribution policy.

Do not use Developer ID Installer to sign Mach-O executables or app bundles. Do not substitute Developer ID Application for a PKG's installer certificate.

Check identities in Keychain:

~~~bash
security find-identity -v -p codesigning
security find-identity -v
~~~

The first command lists code-signing identities; the second helps inspect installer identities as well. Select the right Team ID and certificate type for each artifact.

### 8.2. Signing the App Bundle

jpackage on macOS supports **--mac-sign**. Example creating a signed app image:

~~~bash
jpackage \
  --type app-image \
  --name InventoryDesk \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --mac-package-identifier com.example.inventory \
  --mac-sign \
  --mac-signing-key-user-name "Example Team" \
  --dest build/mac
~~~

The identity name in the example must match a certificate in Keychain. You can use **--mac-signing-keychain** to specify a keychain if the identity is not in the default keychain. Check **jpackage --help** for the exact JDK because signing options and behavior can vary across versions.

If signing externally with `codesign`, sign nested code first, then sign the outermost app bundle. Complete changes to `Info.plist`, resources, runtime, and executables before signing. Never modify contents inside the app bundle after signing.

### 8.3. Verifying the App Bundle

Verify the code signature:

~~~bash
codesign --verify --deep --strict --verbose=2 build/mac/InventoryDesk.app
~~~

View identity and identifier details:

~~~bash
codesign -dv --verbose=4 build/mac/InventoryDesk.app
~~~

**--deep** in the command above is used to verify embedded code. Do not use **codesign --deep** to sign an entire complex application because it can apply wrong entitlements across multiple components.

### 8.4. Signing PKG and DMG

For directly distributed PKGs, sign the app bundle with Developer ID Application first, then sign the package with Developer ID Installer. You can use jpackage **--mac-sign** if the JDK and identities match; to sign a package externally, use `productsign`:

~~~bash
productsign --sign "Developer ID Installer: Example Team" InventoryDesk-unsigned.pkg InventoryDesk-1.4.0.pkg
~~~

Verify the PKG signature:

~~~bash
pkgutil --check-signature InventoryDesk-1.4.0.pkg
spctl --assess --type install --verbose=4 InventoryDesk-1.4.0.pkg
~~~

For DMGs, sign the app before placing it into the image. After creating the DMG, sign the container if required by the distribution channel:

~~~bash
codesign --force --sign "Developer ID Application: Example Team" --timestamp InventoryDesk.dmg
hdiutil verify InventoryDesk.dmg
~~~

Do not modify DMG contents after signing. **hdiutil verify** checks disk image integrity; it does not replace verifying the code signature or notarization.

## 9. Notarization and Gatekeeper on macOS

For directly distributed Developer ID software, Apple requires valid signatures, Hardened Runtime enabled for app and command-line targets, and a secure timestamp before submitting software to the notary service.

Notarization differs from code signing:

- Code signing proves signing identity and integrity.
- Notarization is Apple's automated check on signed software.
- Stapling attaches the notarization ticket to the artifact so Gatekeeper can verify it offline.

Apple stopped accepting notarization uploads via **altool** or Xcode 13 and earlier on November 1, 2023. Use **notarytool** and **stapler** in current workflows.

Submit DMG:

~~~bash
xcrun notarytool submit InventoryDesk.dmg --keychain-profile "notary-profile" --wait
~~~

Once status is Accepted:

~~~bash
xcrun stapler staple InventoryDesk.dmg
xcrun stapler validate InventoryDesk.dmg
spctl --assess --type execute --verbose=4 InventoryDesk.app
~~~

If distributing PKG, submit the PKG to the notary service, staple the ticket onto the PKG, and verify with **pkgutil**, **stapler**, and **spctl**. Inspect the notarization log if Apple returns Invalid; never release a rejected artifact.

Notarization is not a separate requirement for apps downloaded from the Mac App Store because the App Store workflow has its own verification steps. Do not substitute the Developer ID distribution workflow for the App Store signing workflow.

## 10. Linux RPM: Signing Packages Directly with OpenPGP

### 10.1. Creating and Managing RPM Signing Keys

RPM packages can contain OpenPGP signatures. Publishers need a private key for signing and distribute the public key/fingerprint through a trusted channel for installers.

Private keys should be protected by GPG agent, smartcard, HSM, or an equivalent key management mechanism. Do not place private keys in source repositories or application images.

Before signing, check keys:

~~~bash
gpg --list-secret-keys --keyid-format LONG
gpg --fingerprint KEY_ID
~~~

Compare the fingerprint with the value published in release procedures. Do not rely solely on UID names because display names can collide.

### 10.2. Signing RPM

After building the package with jpackage, run `rpmsign`:

~~~bash
rpmsign --addsign dist/inventory-desk-1.4.0-1.x86_64.rpm
~~~

`rpmsign` reads GPG signing settings from the user's or build environment's RPM configuration. Configure key ID, GPG path, and signing command according to the runner's RPM version. Run in a dedicated account authorized to use the signing key.

**--addsign** adds a signature to the package. **--resign** replaces existing signatures; use it only when intentionally re-signing an artifact. Never strip or re-sign to mask verification failures.

### 10.3. Verifying RPM

Verify signature and checksum:

~~~bash
rpm --checksig --verbose dist/inventory-desk-1.4.0-1.x86_64.rpm
~~~

Output should show valid digests and a signature verified by a trusted key. A package with a valid digest but **NOKEY** status does not prove a trusted signer; import the exact public key via a trusted channel and re-verify.

Check package metadata:

~~~bash
rpm -qp --qf '%{NAME} %{VERSION}-%{RELEASE}\n' dist/inventory-desk-1.4.0-1.x86_64.rpm
rpm -qpl dist/inventory-desk-1.4.0-1.x86_64.rpm
~~~

Only publish a package to a repository after the package signature has been verified. If the repository also signs metadata, proceed with the repository signing step.

## 11. Linux RPM Repository: Signing Metadata Separately

When distributing RPMs through a repository, there can be two verification layers:

1. OpenPGP signature attached directly to each RPM package.
2. Repository metadata signature, typically **repomd.xml**, so package managers authenticate metadata and package checksums.

Example after generating repository metadata:

~~~bash
gpg --armor --detach-sign --output repodata/repomd.xml.asc repodata/repomd.xml
~~~

Repository clients must be configured to verify both metadata and packages, for instance with DNF:

~~~ini
[inventory]
name=Inventory Application
baseurl=https://packages.example.com/rpm/
enabled=1
gpgcheck=1
repo_gpgcheck=1
gpgkey=https://packages.example.com/keys/RPM-GPG-KEY-inventory
~~~

**gpgcheck=1** requires verifying package signatures; **repo_gpgcheck=1** requires verifying repository metadata. Key names, URLs, and policies must match the target distribution and package manager.

If repository contents change, regenerate metadata and re-sign the new metadata. Never edit `repomd.xml` after signing.

## 12. Linux DEB: Authenticating APT Repositories

### 12.1. Understanding the APT Signature Model

APT does not normally verify OpenPGP signatures embedded in individual DEB files. APT's trust chain relies on:

1. The repository containing an **InRelease** file or a **Release** and **Release.gpg** pair.
2. The Release file being signed by the archive/repository key.
3. Release containing checksums of `Packages` files.
4. `Packages` metadata containing checksums of DEB files.
5. APT verifying metadata signatures and checksums when downloading/installing packages.

Thus, APT detects packages or metadata altered in transit or on a mirror. Trusting a repository means users trust the repository maintainer; it does not prove a package has no malware.

### 12.2. Generating and Signing Repository Metadata

Example after organizing DEBs and generating `Packages` metadata per repository layout:

~~~bash
apt-ftparchive release dists/stable > dists/stable/Release
gpg --clearsign --output dists/stable/InRelease dists/stable/Release
gpg --armor --detach-sign --output dists/stable/Release.gpg dists/stable/Release
~~~

The repository public key must be distributed over a trusted channel and scoped using the **Signed-By** setting in the APT source entry. Do not use **apt-key** for new workflows; manage dedicated keyrings and bind keys only to their matching repositories.

Example source entry:

~~~text
Types: deb
URIs: https://packages.example.com/debian
Suites: stable
Components: main
Signed-By: /etc/apt/keyrings/inventory-archive.gpg
~~~

### 12.3. Verifying an APT Repository

You can check Release signatures with GPG:

~~~bash
gpgv --keyring /etc/apt/keyrings/inventory-archive.gpg dists/stable/InRelease
~~~

Or verify a detached signature:

~~~bash
gpgv --keyring /etc/apt/keyrings/inventory-archive.gpg dists/stable/Release.gpg dists/stable/Release
~~~

Then test using APT itself on a test client environment:

~~~bash
sudo apt update
apt-cache policy inventory-desk
~~~

APT automatically verifies Release signatures and checksums when updating repositories. If a signature is invalid, a key is untrusted, or a checksum mismatches, do not bypass the error by enabling flags that allow insecure repositories.

### 12.4. When Are Direct DEB Signatures Needed?

If distributing a standalone DEB file outside an APT repository, an organization's policy may require a separate verification mechanism. **debsig-verify** verifies package signatures against configured policies; **debsign** typically signs `.changes` files during package upload workflows. The third-party tool **dpkg-sig** can also create/verify signatures on DEB archives.

Example verifying package-level signatures when tools and matching policy/keyring are configured:

~~~bash
debsig-verify inventory-desk_1.4.0-1_amd64.deb
dpkg-sig --verify inventory-desk_1.4.0-1_amd64.deb
~~~

This is not APT's default package verification mechanism. Recipients must install and configure the corresponding tools/keyrings to check those signatures. Do not describe `dpkg-sig` as a replacement for repository `InRelease`/`Release.gpg` signatures.

## 13. Checking Artifacts After Signing

After the signing step, verify each file type with its matching tool:

| Platform | Artifact | Verification |
|---|---|---|
| Windows | EXE/MSI | `signtool verify /pa /all /v file` |
| macOS | App bundle | `codesign --verify --deep --strict --verbose=2 App.app` |
| macOS | PKG | `pkgutil --check-signature file.pkg` |
| macOS | App/installer policy | `spctl --assess` with appropriate type |
| macOS | DMG | `hdiutil verify file.dmg` and verify signature/notarization if required |
| macOS | Notarization ticket | `xcrun stapler validate file` |
| RPM | Package | `rpm --checksig --verbose file.rpm` |
| APT | Repository | `gpgv` on `InRelease` or `Release.gpg`, then `apt update` |

Do not use one generic tool to verify all file types. **sha256sum** or **Get-FileHash** only verifies digests; without a digest retrieved from a trusted source, they do not authenticate the publisher.

## 14. Verifying Identity, Timestamp, and Trust Chain

A mathematically valid signature alone is not enough. Pipelines must verify:

- Signer subject or Team ID matches the expected publisher.
- The certificate chain is trusted by the operating system.
- The certificate has not been revoked at verification time per policy.
- The timestamp was issued by a trusted timestamp authority.
- The digest algorithm meets current standards.
- Package signatures or repository signatures match a pinned/trusted public key.
- Post-signing artifact digest matches the uploaded file.

Windows: inspect SignerCertificate and TimeStamperCertificate from SignTool/Authenticode results. macOS: inspect authority, Team ID, identifier, and Gatekeeper/notarization outcomes. RPM/APT: verify the exact key fingerprint, not just the UID name.

If a certificate has expired, a valid timestamp can help the operating system evaluate the signature as of the signing time. However, a timestamp does not rescue a revoked certificate or an invalid signature. Handle expired/revoked certificates per CA and platform policy.

## 15. Generating Checksums After Signing

After signing and verification succeed, generate checksums for the exact final artifacts:

Windows PowerShell:

~~~powershell
Get-FileHash .\dist\InventoryDesk-1.4.0.msi -Algorithm SHA256
~~~

macOS/Linux:

~~~bash
shasum -a 256 dist/InventoryDesk-1.4.0.pkg
sha256sum dist/inventory-desk-1.4.0-1.x86_64.rpm
~~~

For DEB:

~~~bash
sha256sum dist/inventory-desk_1.4.0-1_amd64.deb
~~~

Checksums help detect when a downloaded file differs from the published artifact when recipients obtain the checksum from a trusted channel. Checksums do not replace digital signatures and do not prove publisher origin if distributed from the same untrusted source.

## 16. Recommended CI Pipeline

A release pipeline can be divided into jobs:

1. **Build:** compile, test, and generate JAR/runtime.
2. **Package:** run jpackage on a runner matching the OS/architecture.
3. **Inner-code signing:** sign application executables/native libraries if policy requires.
4. **Installer signing:** sign EXE/MSI, PKG, or RPM; for DEB, create repository metadata and sign Release when publishing via APT.
5. **Verification:** check signature, identity, timestamp, notarization, and metadata.
6. **Install test:** install on a clean machine/VM and run smoke tests.
7. **Checksum:** generate checksums after signing and verification.
8. **Publish:** upload only artifacts that passed every check.

Example release gate:

~~~text
if package_build_failed:
    stop
if signing_failed:
    stop
if signature_verification_failed:
    stop
if signer_identity_mismatch:
    stop
if timestamp_or_notarization_required_but_missing:
    stop
if clean_install_test_failed:
    stop
publish_verified_artifact()
~~~

Retain verification logs, certificate fingerprints/key IDs, JDK/SDK versions, checksums, and build provenance with the release. Never store private keys or secrets in artifacts/logs.

## 17. Testing on a Clean Machine

Build machines may already trust certificates or public keys that user machines do not have. Therefore, test installation in an environment close to the recipient's:

- Windows: clean Windows VM, verifiable certificate chain, check publisher in UAC/installer, and test install/uninstall.
- macOS: clean Mac or VM with Gatekeeper enabled, verify notarization, stapled ticket, and first-launch experience.
- RPM: target distribution machine or container with the public key properly installed, test installing via DNF and verify the package.
- APT: clean client having only the published repository keyring, run `apt update`, install the package, and confirm no signature warnings.

Also test failure cases: missing key, wrong key, tampered package, and missing timestamp/notarization. Pipelines should reject these cases rather than automatically bypassing checks.

## 18. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| SignTool cannot find certificate | Certificate/private key missing from store or inaccessible to runner account | Check certificate store, private key, and selected identity. |
| Windows reports invalid signature after signing | File modified after signing or timestamp/signing command error | Rebuild artifact, re-sign, and verify final file. |
| Windows verifies fine but wrong publisher | Pipeline auto-selected wrong certificate | Select identity by thumbprint/subject and verify signer in CI. |
| PKG lacks trusted signature | Used Developer ID Application instead of Developer ID Installer | Sign PKG with the right installer identity. |
| macOS notarization rejected | Incomplete code signing, missing Hardened Runtime/timestamp, or wrong certificate | Inspect notary log, fix nested code signing, and resubmit. |
| RPM returns NOKEY | Client does not yet trust the RPM signing public key | Distribute fingerprint/public key via trusted channel, import, and re-verify. |
| RPM digest OK but signature fails | Package tampered with or invalid signature | Rebuild package from original artifact and re-sign with right key. |
| APT reports unauthenticated repository | Missing/invalid InRelease/Release.gpg signature or client lacks trusted key | Check Release metadata, keyring, and Signed-By. |
| APT updates but package file changed | Metadata checksums not updated or repository not re-signed | Regenerate Packages/Release and re-sign InRelease and Release.gpg. |
| DEB exists but APT rejects standalone signature | Confused package signature with repository signature | Use APT Release signatures; use package-level signatures only if clients are configured with dedicated tools. |
| Signature valid but published checksum wrong | Generated checksum before signing or from another artifact | Generate checksum after signing and verifying the exact published file. |

## 19. Pre-Release Checklist

- [ ] Build packages on runners matching the platform and architecture.
- [ ] Verify the application image and installer before signing.
- [ ] Use official publisher certificates/keys.
- [ ] Protect private keys via secret store/HSM/keychain.
- [ ] Sign inner code before signing outer containers if required by platform.
- [ ] Sign installers/packages or repository metadata following the platform model.
- [ ] Use SHA-256 and proper timestamps for Authenticode.
- [ ] Enable Hardened Runtime, sign with Developer ID, and notarize for direct macOS distribution.
- [ ] Verify RPM signatures or APT repository signatures with the right public key.
- [ ] Verify signer identity, certificate chain, timestamp, and integrity.
- [ ] Test installation in a clean environment.
- [ ] Generate checksums after signing and verification.
- [ ] Publish only verified artifacts.
- [ ] Store logs, fingerprints, checksums, and provenance; do not store secrets.

## 20. Applying This in Modern Java Workflows

- Treat jpackage as the native package creation step; perform signing with platform tools where jpackage lacks matching options.
- On Windows, use SignTool to sign EXE/MSI with SHA-256 and RFC 3161 timestamps; verify against Authenticode policy.
- On macOS, sign apps with Developer ID Application, sign PKGs with Developer ID Installer, use `notarytool`/`stapler` for direct distribution, and test Gatekeeper.
- On RPM, sign packages with `rpmsign` and verify with `rpm --checksig`; if using a repository, also sign repository metadata.
- For DEB, prefer the APT repository model with signed `InRelease` or `Release.gpg`; distinguish it clearly from optional package-level signatures.
- Manage public keys, certificate fingerprints, and key rotation via trusted channels.
- Never modify artifacts after signing; verify first, then generate checksums and publish.
- Use clean runners/VMs to confirm recipients can genuinely verify and install.

Package signing is part of a verifiable release workflow. Each platform has its own trust model, requiring the right identity, right tools, and right verification commands for each artifact. When CI verifies signatures, signers, timestamps, repository metadata, and real installation before publishing, recipients have solid grounds to authenticate the release origin and detect tampered packages.

## References

- [Oracle JDK 16 — The jpackage Command](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html)
- [Oracle JDK 24 — The jpackage Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jpackage.html)
- [Microsoft Learn — SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool)
- [Microsoft Learn — Time Stamping Authenticode Signatures](https://learn.microsoft.com/en-us/windows/win32/seccrypto/time-stamping-authenticode-signatures)
- [Microsoft Learn — Use SignTool to Sign a File](https://learn.microsoft.com/en-us/windows/win32/seccrypto/using-signtool-to-sign-a-file)
- [Apple — Notarizing macOS Software Before Distribution](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)
- [Apple — Resolving Common Notarization Issues](https://developer.apple.com/documentation/security/resolving-common-notarization-issues)
- [RPM — rpmsign Manual](https://rpm.org/docs/6.0.x/man/rpmsign.1)
- [Debian — apt-secure Manual](https://manpages.debian.org/trixie/apt/apt-secure.8.en.html)
- [Debian — dpkg-sig Manual](https://manpages.debian.org/unstable/dpkg-sig/dpkg-sig.1.en.html)
