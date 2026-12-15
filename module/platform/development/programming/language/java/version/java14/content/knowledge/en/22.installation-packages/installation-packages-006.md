# Signing and Verifying Installation Packages According to Platform Requirements

> **Context:** Java 14 -> **Installation Packages** -> **Signing and verifying packages per platform requirements**. `jpackage` was an *incubating* tool in Java 14/15, but became the official packaging tool starting in **Java 16 (JEP 392)**. In current JDKs, the tool can create `app-image` and `exe`/`msi` (Windows), `dmg`/`pkg` (macOS), and `deb`/`rpm` (Linux) packages. **Signing and verification do not follow a single mechanism across all operating systems.** This lesson uses only currently applicable tools and workflows, and does not cover `jdk.incubator.jpackage`, legacy Apple `altool`, SHA-1 for new signatures, or configurations that bypass signature verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **packaging**, **digital signing**, **signature verification**, **trust checking**, **notarization**, **timestamping**, and **checksums**.
2. Identify **which exact artifact needs signing**: launchers, `.app` bundles, `.exe`/`.msi`/`.pkg` installers, RPMs, or repository metadata.
3. State the role of `jpackage`: macOS offers `--mac-sign`; on Windows, Authenticode signing is typically a **separate step** using SignTool/a signing service; Linux follows the RPM/APT ecosystem.
4. Execute the proper Windows workflow: build -> sign with a trusted code-signing certificate and SHA-256 -> attach an RFC 3161 timestamp -> `signtool verify` -> test installation.
5. Execute the proper macOS workflow: sign the app with **Developer ID** when distributing outside the Mac App Store -> submit to Apple **`notarytool`** -> obtain **Accepted** -> **staple** the ticket -> verify Gatekeeper and test-run.
6. Distinguish OpenPGP signatures on RPMs from the signed **`InRelease`/`Release`** metadata model of APT repositories hosting `.deb` packages.
7. Use SHA-256 to verify integrity while **never mistaking a checksum for proof of publisher identity**.
8. Build a CI/CD checklist: certificates, private keys, post-build signing, verification on clean machines, distribution channels, updates, and incident response.
9. Test concepts with standalone Java 17 examples without pretending you can produce real signatures on every OS without valid publisher accounts and keys.

## 2. Why "`jpackage` Succeeded" Is Not Enough to Release

Example of the tool succeeding:

~~~bash
jpackage --type app-image --name ExampleDesk --input input --main-jar app.jar --dest build
~~~

This is an **illustrative command**, assuming `input/app.jar` exists and has an entry point. It creates an **application image**—a bundle with a launcher, application, and Java runtime ready to run. It **does not prove** the launcher or installer package is signed with a trusted publisher identity.

Key differences:

| Step | Question to answer | Typical tools |
| --- | --- | --- |
| **Build / packaging** | Does the artifact contain the needed code and runtime to run? | `javac`, `jar`, `jlink`, `jpackage` |
| **Hash / digest** | Do the bytes match a reference copy? | SHA-256, `sha256sum`, `Get-FileHash` |
| **Digital signature** | Was signed content modified, and which public key corresponds to it? | Authenticode, Apple Code Signing, OpenPGP |
| **Identity / trust** | Is the public key/certificate trusted by platform or repository policy? | Certificate chain, CA, keyring, repository trust |
| **Timestamp** | At what time was the signature confirmed? | RFC 3161 TSA on Windows; signing/notary timing per ecosystem |
| **Notarization** | Has Apple scanned and issued a ticket for software distributed outside the Store? | `xcrun notarytool`, `xcrun stapler` |
| **OS policy** | Does the target machine allow downloading/installing/running the app? | SmartScreen / Smart App Control, Gatekeeper, RPM/APT trust |
| **Functional test** | Does the signed bundle actually install and run? | Smoke tests on a clean machine/VM |

**A valid signature does not guarantee software is completely safe.** Signatures establish integrity and key/identity linkage within a trust model; they do not prove code is free of bugs or malware. Operating systems also enforce reputation, revocation, enterprise policies, and independent malware checks.

**A self-published checksum alone does not verify the publisher.** An attacker able to alter both the download file and the checksum string on the same page can forge a matching pair. Stronger assurance requires an authenticated checksum source, digital signature, or protected release channel.

## 3. Tool Map by Platform

| Operating System | `jpackage --type` | Primary signing / verification mechanism | Key points to watch |
| --- | --- | --- | --- |
| **Windows** | `exe`, `msi`, `app-image` | **Authenticode** via `signtool` or signing service; `signtool verify /pa` | JDK 25 `jpackage` has no Windows signing flag equivalent to `--mac-sign`. |
| **macOS** | `dmg`, `pkg`, `app-image` | **Apple Code Signing**, `--mac-sign`; **Developer ID**, **notarytool**, **stapler**, Gatekeeper | Signing differs from notarization; each artifact type must be verified properly. |
| **RPM Linux** | `rpm`, `app-image` | **OpenPGP** signature on the RPM; `rpmsign`, `rpmkeys --checksig` | Requires a trusted public key, not merely checking "has signature." |
| **Debian / Ubuntu** | `deb`, `app-image` | Signed **APT repository `InRelease`**, chaining to package hashes | `dpkg -i` on a standalone `.deb` **does not verify repository signatures by default**. |

Several platform constraints are non-negotiable:

- **`jpackage` builds native packages on the target OS.** To create a `.msi` for Windows, run on Windows with the right toolchain; `.dmg` on macOS; `.rpm`/`.deb` on Linux.
- Packaging on one OS and copying to another **does not turn the launcher into a native binary for the new OS**.
- CI environments need both the appropriate JDK and the platform's installer/certificate tools.
- Running `jpackage --help` on your current OS shows options applicable to that platform; do not assume macOS flags exist on Windows.

Signing and verification steps **differ by artifact type**, so do not write one generic "sign-anything" script expecting identical results.

## 4. General Release Workflow

Recommended pipeline:

~~~text
Reviewed source + controlled dependencies
          |
          v
Compile / test / build JAR, modules
          |
          v
jpackage on target OS
          |
          v
Smoke-test UNSIGNED artifact
          |
          v
Sign artifact and/or payload per OS policy
          |
          v
Verify signature + chain/identity + timestamp
          |
          v
macOS: notarize -> Accepted -> staple -> verify
Linux: sign RPM or publish to APT repo with signed InRelease
          |
          v
Generate SHA-256 manifest of the FINAL ARTIFACT
          |
          v
Test install, upgrade, uninstall, and launch on clean machine
          |
          v
Publish via controlled channel and retain audit evidence
~~~

**Do not arbitrarily modify bytes after signing.** Actions such as injecting files, swapping icons, editing `Info.plist`, replacing the launcher, adding resources, or modifying an installer post-signing can invalidate the signature. **Stapling** a notarization ticket can change the bytes of the distribution file; therefore, compute the checksum manifest **after the final step that modifies the artifact**.

When CI tracks reproducible builds, store both the **pre-signing hash** (to investigate the build) and the **final release hash** (for recipients to verify); the two hashes **will not necessarily match**, since signatures, timestamps, and notary tickets add metadata.

## 5. Windows: Authenticode Signing with SignTool

### 5.1. `jpackage` Entry Point

On Windows, the tool can produce `.exe` or `.msi`; example given an input JAR:

~~~powershell
jpackage --type msi --name ExampleDesk --app-version 1.0 --input input --main-jar app.jar --dest dist
~~~

This is a **packaging command template**, requiring a valid `input/app.jar` and needed Windows toolchains (Windows SDK/installer tools per JDK version and package type). Check the exact **MSI filename produced in `dist`**, because naming/version/architecture may differ from expectations.

**Do not assume a generated MSI is already signed.** JDK 25 `jpackage` documentation provides `--mac-sign` specifically for macOS, but **does not provide an equivalent Windows signing option**. On Windows, you need a signing step outside `jpackage`.

### 5.2. Preparing a Signing Identity

For public releases, use a **code-signing** certificate with a trust chain recognized by Windows, with the private key securely managed (hardware token/HSM/cloud signing per policy). Microsoft supports options such as certificates from an appropriate CA or **Artifact Signing** (the current name of the service formerly called Trusted Signing), depending on region and account eligibility.

Never store a PFX file containing a private key alongside its password in a Git repository. In CI, use a secret manager/HSM or signing service, restrict access permissions, keep audit trails, and enforce rotation/revocation policies.

**Note:** a self-signed certificate is suitable for internal testing with managed trust, **not automatically trusted by Internet users**. Only choose certificate options after reviewing distribution criteria—never tell users to bypass OS warnings.

### 5.3. Signing the Packaged File

Microsoft **SignTool** is part of the Windows SDK. If the signing machine has an appropriate certificate in its certificate store, an **example command on a Windows signing host** is:

~~~powershell
signtool sign /a /fd SHA256 /tr https://timestamp.digicert.com /td SHA256 "dist\ExampleDesk-1.0.msi"
~~~

Explanation:

- `sign`: requests creating an Authenticode signature.
- `/a`: automatically selects a matching certificate from the store. **In production CI with multiple identities, select the exact certificate by thumbprint/policy identity** to avoid signing with the wrong identity.
- `/fd SHA256`: file digest algorithm used when signing; use SHA-256 rather than legacy SHA-1 for new releases.
- `/tr`: URL of an **RFC 3161** timestamp server; use a real, trusted TSA.
- `/td SHA256`: digest algorithm for the RFC 3161 timestamp.
- The MSI path must be **replaced with the actual built file** if the name differs; the command only succeeds when the certificate, private key, network, and SignTool are properly configured.

This is **not an unconditional operation**: missing certificates, keys, or timestamp servers cause failure. Never report signing as successful just because `jpackage` or `signtool --help` runs.

To sign the `.exe` launcher or other code components per Smart App Control/customer policies, sign the required binaries before packaging the installer or use a pipeline that builds an app image -> signs binaries -> builds the installer from that app image. **A signature on an MSI does not automatically satisfy every signing requirement for all executables inside it.**

### 5.4. Verifying Authenticode

After signing, run:

~~~powershell
signtool verify /pa /v "dist\ExampleDesk-1.0.msi"
~~~

Here `/pa` applies the **Default Authenticode Verification Policy**. Inspect the exit code, publisher info, chain, and timestamp—do not merely check that the tool printed a few lines.

An additional PowerShell check:

~~~powershell
$signature = Get-AuthenticodeSignature -FilePath "dist\ExampleDesk-1.0.msi"
$signature.Status
$signature.SignerCertificate.Subject
~~~

`Status` should normally be `Valid` in the expected trust context; verify the certificate identity matches your organization. If you see `NotSigned`, `UnknownError`, or `NotTrusted`, **do not release** before investigating.

**Do not check only the signature and skip installer testing.** Also test installation, upgrades, uninstallation, and running the launcher on a clean Windows machine under realistic policies. A validly signed installer can still fail due to dependencies, permissions, or upgrade GUID issues.

### 5.5. Timestamps and SmartScreen

According to Microsoft, an Authenticode signature with an **RFC 3161 timestamp** provides proof of signing time and plays a crucial role once the code-signing certificate expires. For new releases, sign with SHA-256 and timestamp with SHA-256 as shown above. Do not default to legacy `/t` timestamps or SHA-1-only signatures.

**A valid signature does not guarantee Windows SmartScreen will show no warnings.** SmartScreen evaluates file hash and publisher reputation, so a new release or certificate may still be treated as lacking reputation; enterprise policies can be stricter still. **EV certificates no longer guarantee immediate SmartScreen bypass** per current Microsoft guidance. Never instruct users to disable SmartScreen to bypass signing issues; implement proper code signing, clean distribution channels, and test on target machines.

## 6. macOS: `jpackage --mac-sign`, Developer ID, and Notarization

### 6.1. Choosing the Right Certificate Type

When distributing **outside the Mac App Store**, Apple requires **Developer ID** identities matching the component type:

- **Developer ID Application**: signs applications, executables, and `.app` bundles.
- **Developer ID Installer**: signs `.pkg` installers.
- Must satisfy **hardened runtime**, entitlements, and bundle structure requirements so Apple notarization can accept it.
- For the **Mac App Store**, signing/submission follows a separate set of certificates and workflow; do not use the outside-Store Developer ID workflow as a substitute.

To view code-signing identities available on a Mac:

~~~bash
security find-identity -v -p codesigning
~~~

A list missing the proper certificate indicates an environment setup issue. The tool will not generate a valid production Developer ID on its own.

### 6.2. Signing with `jpackage`

On a **macOS machine**, given an application JAR with an entry point:

~~~bash
jpackage --type dmg --name ExampleDesk --app-version 1.0 --input input --main-jar app.jar --dest dist --mac-package-identifier com.example.exampledesk --mac-sign --mac-signing-key-user-name "Example Team"
~~~

This is a **workflow template**, where `"Example Team"` must be **replaced with the exact user/team name from the installed Apple signing identity**, and `com.example.exampledesk` must be the app's real identifier. Without `input/app.jar`, the certificate, and signing setup, the command **cannot succeed** as an unconditional copy-paste snippet.

Option meanings:

| Option | Effect |
| --- | --- |
| `--type dmg` | Creates a disk image for macOS distribution. |
| `--type pkg` | Creates a `.pkg` installer package if chosen instead of `dmg`. |
| `--mac-sign` | Instructs `jpackage` to sign the bundle/package on macOS. |
| `--mac-signing-key-user-name` | User/team portion of the Apple certificate name to select the identity. |
| `--mac-signing-keychain` | Optional non-default keychain holding the signing identity. |
| `--mac-package-identifier` | Application identifier, must be stable/unique. |
| `--mac-package-signing-prefix` | Prefix for signed components lacking their own package identifier. |
| `--mac-entitlements` | Entitlements file if the app requires specific runtime permissions/config. |
| `--mac-app-store` | Mode for the Mac App Store; do not use in place of Developer ID distribution. |

`jpackage` documentation also supports signing a **pre-built app image** on macOS via `--app-image` with `--mac-sign` and related options. Whenever resources or the app bundle are modified after signing, you must **re-sign and re-verify** per your approved pipeline.

### 6.3. Verifying App Signature Before Notarization

For an app bundle created by `jpackage`, inspect on macOS:

~~~bash
codesign --verify --strict --verbose=2 "/Applications/ExampleDesk.app"
codesign --display --verbose=4 "/Applications/ExampleDesk.app"
~~~

The path above is an **example**: if the app is not yet installed, substitute the actual path to `.app` in the app image or mounted disk image. Check TeamIdentifier, signing authority, and entitlements against policy; `codesign` succeeding verifies the signature at the tool level, **it does not prove notarization was Accepted**.

You can check Gatekeeper assessment:

~~~bash
spctl --assess --type execute --verbose=4 "/Applications/ExampleDesk.app"
~~~

Behavior also depends on quarantine attributes, Gatekeeper policy, and the test machine. Use a clean macOS machine or VM to verify the real user experience of downloading/mounting the disk image and opening the app.

For `.pkg` files, verify the installer signature via:

~~~bash
pkgutil --check-signature "dist/ExampleDesk-1.0.pkg"
~~~

Do not run `pkgutil --check-signature` to verify a `.dmg` file as if it were a `.pkg`; each tool and artifact type has its own role.

### 6.4. Notarization Is Not Code Signing

For software distributed with Developer ID outside the Store, Apple operates a **notarization service** to inspect the bundle, detect signing issues, and scan contents per policy. When `status: Accepted`, Apple issues a **notarization ticket**; Gatekeeper can look up the ticket online or read a ticket *stapled* to the artifact.

Typical sequence:

1. Create the app bundle and sign all required components thoroughly.
2. Create the `.dmg` or `.pkg` in the proper distribution structure.
3. Submit the artifact via **`xcrun notarytool submit`**.
4. Wait for the result and **confirm `Accepted`**, not merely that upload succeeded.
5. If rejected, download the log and fix the signing/hardened runtime/entitlements issues.
6. Attach the ticket using **`xcrun stapler staple`** when the artifact supports stapling.
7. Run **`xcrun stapler validate`** and test Gatekeeper on a target system.
8. Compute checksums of the artifact **after stapling**, then publish.

Example on a Mac configured with a valid **`release-notary` keychain profile** (a name created beforehand by the publisher, not a built-in default credential):

~~~bash
xcrun notarytool submit "dist/ExampleDesk-1.0.dmg" --keychain-profile "release-notary" --wait
~~~

On success, look for **`status: Accepted`**. If `Invalid`, use the **actual returned submission ID** to fetch the log:

~~~bash
xcrun notarytool log SUBMISSION_ID --keychain-profile "release-notary" "notary-log.json"
~~~

`SUBMISSION_ID` in the snippet is an **ID returned by `notarytool`**, not a guessable value. Substitute the ID you received. Never print Apple ID passwords or API private keys in build logs; the `release-notary` profile must be configured in a secret-protected environment.

After **Accepted**:

~~~bash
xcrun stapler staple "dist/ExampleDesk-1.0.dmg"
xcrun stapler validate "dist/ExampleDesk-1.0.dmg"
~~~

These commands require the real file to exist and the ticket to be retrievable. **`stapler validate` checks the stapled ticket**; it does not replace verifying the code signature or Gatekeeper assessment.

**Do not use `altool` for new notarizations.** Apple stopped accepting notarization uploads from `altool` on **November 1, 2023**; `notarytool` or the Notary API is the current approach.

## 7. macOS: Statuses to Check Carefully

| Status | Meaning | Ready to release immediately? |
| --- | --- | --- |
| `codesign --verify` succeeds | Code signature verified on the selected target | **Not enough** if the workflow requires notarization. |
| `notarytool` upload succeeds | Apple received the artifact for inspection | **No**. Must wait and check Accepted/Invalid. |
| `notarytool` returns `Accepted` | Notarization service accepted the submission | Proceed to staple/verify if required by workflow. |
| `stapler validate` succeeds | Appropriate notarization ticket is attached to the artifact | Still test Gatekeeper and run on a clean machine. |
| `spctl --assess` permitted by policy | Gatekeeper accepts the target in that environment | Still need functional/install smoke tests. |
| `notarytool` returns `Invalid` | Artifact was rejected | **No**; read log, fix, and resubmit. |

For apps distributed **via the Mac App Store**, submission/review is a separate workflow and does not follow this outside-Store Developer ID -> `notarytool` sequence. Do not mix the two sets of certificates and processes.

## 8. Linux RPM: OpenPGP Package Signatures

In the RPM ecosystem, `jpackage --type rpm` produces an RPM file, while an organization's signing workflow typically runs **post-build** using RPM tools configured with an OpenPGP key.

Packaging example on an appropriate Linux host:

~~~bash
jpackage --type rpm --name exampledesk --app-version 1.0 --input input --main-jar app.jar --dest dist
~~~

The output filename depends on version/release/architecture; locate the **actual generated RPM file**. Suppose it is located at:

~~~text
dist/exampledesk-1.0-1.x86_64.rpm
~~~

That path is an **example** and does not guarantee every `jpackage` build uses the exact same filename.

Once the signing environment has the protected OpenPGP private key and proper RPM macros:

~~~bash
rpmsign --addsign "dist/exampledesk-1.0-1.x86_64.rpm"
~~~

To verify on a machine whose RPM trust store has the publisher's public key imported:

~~~bash
rpmkeys --checksig --verbose "dist/exampledesk-1.0-1.x86_64.rpm"
~~~

**Do not look only for the words "digest OK".** You need to confirm the signature belongs to the **right key** and that the public key is trusted per distro/customer policy. A `NOKEY` result indicates the appropriate public key is missing from the trust store; never equate it with a trusted signature.

Secure RPM workflow:

1. Build the RPM.
2. Sign with the organization's proper release key.
3. Publish/distribute the **public key** via a trusted channel and document the verified fingerprint.
4. Import the key per system administration procedures.
5. Run `rpmkeys --checksig` and test installing from the repo.
6. When using a repository, also verify repo metadata, TLS, distribution policy, and package manager verification rules.

Never place the RPM private key inside a repository or shared container image; only the public key is distributed to target machines.

## 9. Debian/Ubuntu `.deb`: Critical Difference from RPM

On Debian/Ubuntu, the **APT repository** security model relies on **digital signatures on repository metadata**, typically the **`InRelease`** file, chaining down to hashes of `Packages` and `.deb` files:

~~~text
Trusted repository signing key
         |
         v
Signed InRelease metadata
         |
         v
Hashes of Packages index
         |
         v
Hashes of .deb files
         |
         v
Downloaded .deb matches trusted repository metadata
~~~

Therefore, the statement "sign each `.deb` individually and `dpkg -i` verifies it automatically via APT policy" is **false**.

Build example:

~~~bash
jpackage --type deb --name exampledesk --app-version 1.0 --input input --main-jar app.jar --dest dist
~~~

After building, you have two distinct distribution paths:

### 9.1. Distributing via an APT Repository

Place the `.deb` file into a repository with properly generated metadata, sign **`InRelease`** with the repository key, and configure clients to trust that specific repository key, for example via **`Signed-By`** and a dedicated keyring per current policy.

When clients run `apt update` and install from the configured repository, APT verifies metadata signatures and hashes along the trust chain. **Signing the `.deb` file externally alone does not create a trusted APT repository.**

### 9.2. Distributing a `.deb` File Directly

You can supply a **detached OpenPGP signature** and instruct recipients to verify manually. The example below assumes `exampledesk.deb` and a matching signing key exist:

~~~bash
gpg --armor --detach-sign --output exampledesk.deb.asc exampledesk.deb
gpg --verify exampledesk.deb.asc exampledesk.deb
~~~

In practice, the `.deb` filename must match the generated artifact. Ensure recipients have the **correct public key** and have verified its fingerprint independently. **`dpkg -i exampledesk.deb` does not automatically verify this detached signature.**

This option differs from the APT repository model. For multi-machine environments with regular updates, a repository with a properly signed `InRelease` and `Signed-By` configuration generally offers better manageability than distributing standalone `.deb` files without an authenticated update channel.

**Do not use `apt-key add` or `trusted=yes` as the default setup for new repositories**, and never advise `--allow-unauthenticated` to bypass signature warnings. Disabling trust checks defeats the security of the distribution system.

## 10. SHA-256 Checksums: Useful, But No Substitute for Signatures

A SHA-256 digest detects modified bytes when compared against a value authenticated via a trusted channel.

Commands to inspect hashes by OS:

**Windows PowerShell:**

~~~powershell
Get-FileHash -Algorithm SHA256 -Path "dist\ExampleDesk-1.0.msi"
~~~

**Linux:**

~~~bash
sha256sum "dist/exampledesk-1.0-1.x86_64.rpm"
~~~

**macOS:**

~~~bash
shasum -a 256 "dist/ExampleDesk-1.0.dmg"
~~~

The output is a **64-character** hex string for SHA-256, changing with the **bytes of the final artifact**. Never print a "sample" hash and treat it as valid for an unbuilt artifact.

### When to Compute Checksums?

- After finishing **every step that changes the artifact**: signing, timestamping, stapling notarization, or repackaging.
- On a trusted release CI machine; record filename, version, OS, architecture, and hash.
- When downloading, compare against an authenticated manifest; if hashes differ, abort installation and investigate.
- To verify provenance, you still need **signatures and a trust chain**. A hash does not know who created the file.

### Standalone Java 17 Example: SHA-256 Is Not a Signature

Create **`Sha256VectorDemo.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

public class Sha256VectorDemo {
    static String sha256(String text) throws Exception {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        byte[] digest =
                MessageDigest.getInstance("SHA-256").digest(bytes);
        return HexFormat.of().formatHex(digest);
    }

    public static void main(String[] args) throws Exception {
        String expected =
                "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad";

        System.out.println(sha256("abc").equals(expected));
        System.out.println(sha256("abcd").equals(expected));
    }
}
~~~

Run with a current JDK supporting Java 17:

~~~bash
javac --release 17 Sha256VectorDemo.java
java Sha256VectorDemo
~~~

**Exact stdout:**

~~~text
true
false
~~~

`"abc"` is a standard SHA-256 test vector; modifying the content to `"abcd"` produces a different digest. However, the example **does not know who generated `expected`**. If an attacker alters both the data and the checksum, a comparison alone does not verify the publisher. That is why **signatures and key trust** are needed.

### Java 17 Example: Streaming SHA-256 of Large Files Without Loading All Into RAM

Create **`PackageHash.java`**:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

public class PackageHash {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: java PackageHash <artifact>");
            System.exit(2);
        }

        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (InputStream in = Files.newInputStream(Path.of(args[0]))) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = in.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }

        System.out.println(HexFormat.of().formatHex(digest.digest()));
    }
}
~~~

Run:

~~~bash
javac --release 17 PackageHash.java
java PackageHash path/to/final-package
~~~

This is a **runnable program that requires an argument pointing to a real file**. Stdout is the **SHA-256 of the selected file**, with no fixed value until the bytes are known. It only confirms integrity when compared to an expected value from a trusted source and **does not check Authenticode/Apple notarization/GPG signatures**.

## 11. Java Example: Mathematically Verifiable Digital Signature Without OS Trust

To understand the difference between a **signature** and a **trusted publisher**, you can sign a small payload using a temporary in-memory RSA key pair. The example below is strictly for cryptography education and is **not how production installers are signed**.

File **`SignatureConceptDemo.java`**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.Signature;

public class SignatureConceptDemo {
    static boolean verify(PublicKey key, byte[] data, byte[] sig)
            throws Exception {
        Signature checker = Signature.getInstance("SHA256withRSA");
        checker.initVerify(key);
        checker.update(data);
        return checker.verify(sig);
    }

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);

        KeyPair pair = generator.generateKeyPair();
        byte[] original = "release".getBytes(StandardCharsets.UTF_8);
        byte[] changed = "releases".getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("SHA256withRSA");
        signer.initSign(pair.getPrivate());
        signer.update(original);
        byte[] signature = signer.sign();

        System.out.println(verify(pair.getPublic(), original, signature));
        System.out.println(verify(pair.getPublic(), changed, signature));

        KeyPair unrelated = generator.generateKeyPair();
        System.out.println(verify(unrelated.getPublic(), original, signature));
    }
}
~~~

Run:

~~~bash
javac --release 17 SignatureConceptDemo.java
java SignatureConceptDemo
~~~

**Exact stdout on JDKs supporting this standard algorithm:**

~~~text
true
false
false
~~~

The three results respectively demonstrate: original data + matching public key -> verification succeeds; modified data -> fails; mismatched public key -> fails.

**Intentional limitation:** the self-generated RSA keypair **has no CA chain, Developer ID, Authenticode certificate, or repository key trust**. A mathematically valid signature **is not enough** for Windows/macOS/Linux to trust the publisher. Real packages require platform signing tools/certificates/repository policies; **never ship test keys in releases**.

## 12. Important Note: Signing a JAR Is Not Signing a Native Package

`jarsigner` is a Java tool for signing and verifying **JAR** signatures:

~~~bash
jarsigner -verify -verbose -certs signed-library.jar
~~~

This command is a **command fragment** meaningful only when the JAR has already been signed and certificates/trust are set up. JAR signatures can be useful in certain library distribution chains, but:

- They **do not replace** Authenticode on Windows `.exe`/`.msi` files.
- They **do not replace** Apple Code Signing on `.app`/`.pkg` or Apple notarization.
- They **do not replace** RPM signatures or APT repository `InRelease` signatures.
- A validly signed JAR may still fail to run if the module graph, native libraries, or runtime are missing components.

**Package signing** requires verifying **the artifact the OS actually downloads, installs, and runs**, not stopping at checking the source JAR.

## 13. Testing Signed Packages on Clean Machines

A successful sign step is a checkpoint, not release completion. End-to-end tests:

| Question | Windows | macOS | Linux |
| --- | --- | --- | --- |
| Artifact matches OS/arch/version? | Correct EXE/MSI build | Correct DMG/PKG build | Correct RPM/DEB distro/arch |
| Signature valid? | `signtool verify /pa` | `codesign --verify`; `pkgutil --check-signature` for PKG | `rpmkeys --checksig`; APT `InRelease` |
| Publisher / key trusted? | Certificate chain and publisher correct | Developer ID/Apple signing identity and policy | RPM key fingerprint / apt `Signed-By` |
| Notarization? | N/A | `notarytool Accepted`, `stapler validate`, Gatekeeper | N/A |
| Timestamp? | Verify RFC 3161 timestamp | Verify signing/notary per Apple policy | Verify key validity / repo metadata |
| Artifact modified post-signing? | Compare signature and SHA-256 of final file | Compare signature/ticket and SHA-256 after stapling | Compare repo signature/hash and SHA-256 |
| Installs and runs? | Install MSI/EXE, open launcher | Mount DMG, open APP or install PKG | Install from trusted repo and run |
| Upgrades / uninstalls? | Test upgrade, uninstall | Test update/reinstall, removal | Test package manager upgrade/remove |

Negative test cases are equally important:

- **Tampered artifact:** modifying bytes post-signing must fail verification; never ignore it.
- **Wrong signer:** mathematically valid signature whose identity is not an approved publisher -> fail the release.
- **Expired/revoked/unknown certificate:** handle per OS and timestamp policy, never allow blindly.
- **Notarization `Invalid`:** inspect logs and fix root cause rather than blindly resubmitting.
- **RPM `NOKEY` / APT missing trusted repo key:** import/configure the key with an **independently verified fingerprint**, never disable verification checks.
- **Installer runs but app won't start:** check runtime, module/native dependencies, system permissions; signing does not fix functional bugs.

A **clean machine** here means a VM/test runner whose trust store and policies reflect target users—**not** a developer workstation where arbitrary self-signed certificates were imported.

## 14. CI/CD: Key and Release Identity Management

A signing pipeline carries high privilege: anyone holding the keys can ship software bearing the organization's identity. Establish strict boundaries:

1. **Build reproducibility / provenance:** record commit, dependencies, toolchain, OS, and pre-signing artifact digest.
2. **Separate build from signing:** low-privilege build runners; gated signing runner/service with required approvals.
3. **Private keys inside HSM/KMS/Keychain/secret manager**, never in repos, source code, CI logs, or container images.
4. **Restrict permissions and scope:** only release branches/tags may request signing; enforce approvals, auditing, expiration, and rotation.
5. **Protect timestamp and notarization credentials:** never print Apple ID app-specific passwords/API keys or PFX passwords to console logs.
6. **Verify immediately after signing:** failure in any step -> block publication; never allow the pipeline to advance merely because a file exists.
7. **Do not modify binaries after signing** outside defined steps like stapling, and re-verify afterward.
8. **Create a final manifest** containing OS, arch, version, signing identity, final-bytes SHA-256, notary submission ID if applicable, and toolchain/JDK.
9. **Test downloads via user-facing channels**, verifying proxies/CDNs do not alter the payload.
10. **Maintain key revocation and release retraction procedures** in case of suspected compromise; signatures do not eliminate the risk of bad releases or stolen keys.

### Example Release Gate Pseudocode

~~~text
if build_or_tests_failed: BLOCK
if signing_failed: BLOCK
if signer_identity_not_approved: BLOCK
if signature_verification_failed: BLOCK
if macos_outside_store_and_notarization_required:
    if notary_status != Accepted: BLOCK
    if stapled_ticket_required_and_invalid: BLOCK
if platform_install_or_launch_test_failed: BLOCK
calculate_final_sha256()
publish_release_and_audit_evidence()
~~~

This is **pseudocode**, not a directly executable script. **PASS** status must depend on verified exit codes, tool outputs, and identities—not just files ending in `.dmg`, `.msi`, or `.rpm`.

## 15. Common Mistakes and How to Fix Them

| Mistake | Why it's wrong | How to handle |
| --- | --- | --- |
| `jpackage` succeeded so assuming it is signed | Packaging and code signing are separate | Add OS-specific signing and verification. |
| Trying to pass `--mac-sign` on Windows | Flag is macOS-only | Windows uses Authenticode/SignTool or a suitable signing service. |
| Using SHA-1 for new signatures | Incompatible with modern trust policies | Use SHA-256 with `/fd`, RFC 3161 `/tr`, and `/td`. |
| Signing without timestamping on Windows | Signature may expire when the certificate expires | Use a trusted timestamp server and verify timestamp. |
| Using a self-signed cert for public release | Not in default trusted CA chains | Use a valid release certificate or signing service. |
| Assuming an EV cert removes all SmartScreen warnings | Reputation still applies | Sign properly, distribute cleanly, test policy/reputation. |
| On macOS only running `codesign` without notarizing when needed | Gatekeeper may reject | Developer ID + notarization + staple/verify. |
| Using `altool` for notarization | Workflow has been retired | Use current `notarytool` or Notary API. |
| Seeing notarization upload succeed and stopping | Does not tell if Accepted or Invalid | Pass `--wait`, check status and logs. |
| Stapling ticket before `Accepted` | No valid ticket exists yet | Wait for acceptance, then staple/validate. |
| Signing app then editing `Info.plist`/executable | Invalidates signature | Finalize contents before signing; re-verify. |
| Assuming `dpkg -i` checks APT signatures | `dpkg` does not validate repository trust chains | Use an APT repository with signed `InRelease` or verify detached signatures separately. |
| RPM signature shows `NOKEY` | Trusted public key not installed yet | Verify fingerprint, then import/configure properly. |
| Disabling `apt-secure` to install quickly | Removes distribution chain protection | Fix repository keys/metadata; never bypass. |
| Signing only the JAR and assuming MSI/DMG is signed | Two different signature layers | Verify the actual OS artifact. |
| Checking digest from the same untrusted source | Attacker could alter both file and hash | Authenticate the manifest source or signature. |
| Skipping tests on target OS/arch | Installers are native and trust policies vary | CI build + verify + install on each OS. |

## 16. Actionable Release Checklist

- [ ] Distribution target identified: `app-image`, EXE/MSI, APP/DMG/PKG, RPM, or DEB?
- [ ] Built with official `jpackage` on the **target OS**, without old incubating APIs?
- [ ] Verified the application runs before signing and uses the intended JDK/runtime?
- [ ] Approved **signing identity** available with private key properly protected?
- [ ] Signed the **proper artifacts/required binaries** without modifying bytes arbitrarily afterward?
- [ ] Windows: `signtool sign` SHA-256 + RFC 3161 timestamp, `verify /pa`, valid publisher/chain?
- [ ] macOS: `--mac-sign` Developer ID, `codesign --verify`, notarization `Accepted`, stapled, and Gatekeeper tested if applicable?
- [ ] RPM: valid OpenPGP signature, exact key fingerprint trusted on target machines?
- [ ] Debian/Ubuntu: signed repository `InRelease`, clients using proper `Signed-By` key, and package hashes match?
- [ ] Final artifact SHA-256 computed **after all signing/stapling**, and manifest served over a protected channel?
- [ ] Tested installation, launch, upgrade, and uninstallation on a clean machine/VM representing users?
- [ ] Zero secrets/tokens/private keys/Apple passwords in repo, logs, or artifacts?
- [ ] Audit trail and revocation/retraction process ready if a certificate or key is compromised?

## 17. Practice Exercises

### Exercise 1 — Choosing the Right Windows Mechanism

You have `ExampleDesk.msi` created by `jpackage`. Operations says "just rename it to `SignedExampleDesk.msi`."

**Answer:** wrong. Renaming a file creates no signature. You need an Authenticode signing identity, signing via SignTool/suitable service with `/fd SHA256`, timestamp `/tr ... /td SHA256`, then `signtool verify /pa`, and finally MSI testing on Windows.

### Exercise 2 — Distinguishing Notarization and Signing

An `.app` passed `codesign --verify`, yet `notarytool` returned `Invalid`. Can you ship this Developer ID download outside the Store immediately?

**Answer:** no, if your release process requires notarization. Inspect the notary log, fix code-signing/hardened runtime/entitlements or bundle structure issues, re-sign as needed, resubmit, and confirm `Accepted`.

### Exercise 3 — Why Does Checksum Change After Stapling?

Compute SHA-256 before and after `xcrun stapler staple` on the same `.dmg`. The value can change because the ticket is attached to the artifact. **Answer:** never use the pre-staple hash as the final release hash; recompute and verify after completion.

### Exercise 4 — DEB and Trust

Someone downloads `exampledesk.deb` over HTTPS and runs `dpkg -i`. Does `dpkg` automatically verify APT's `InRelease`?

**Answer:** no. `dpkg -i` handles a standalone file and does not perform APT repository authentication. For distribution chain trust, install from an APT repository with a properly signed `InRelease` or verify detached signatures/hashes via a separate policy.

### Exercise 5 — RPM `NOKEY`

`rpmkeys --checksig --verbose` shows digest OK, but the signature says `NOKEY`. Is that enough to declare "publisher verified"?

**Answer:** no. You need the publisher's public key, verify its fingerprint via a separate channel, and configure trust on the test machine. A valid digest does not establish identity.

### Exercise 6 — Detecting Tampered Bytes with Java 17

Run:

~~~bash
javac --release 17 Sha256VectorDemo.java
java Sha256VectorDemo
~~~

What do `true`/`false` show? **Answer:** `"abc"` matches the known SHA-256 vector; `"abcd"` does not. There is no publisher signature step yet.

### Exercise 7 — Mathematical Verification of a Signature

Run:

~~~bash
javac --release 17 SignatureConceptDemo.java
java SignatureConceptDemo
~~~

`true`, `false`, `false` demonstrate that matching data and the right key verify, while altered data or a different key fail. **Additional answer:** OS-level certificate/key trust is still required before shipping a trusted app.

### Exercise 8 — Designing a Release Matrix

Set up three independent release jobs:

- Windows: build MSI -> sign Authenticode -> verify identity/timestamp -> install/launch.
- macOS: build and sign DMG/PKG -> `notarytool` `Accepted` -> staple/validate -> Gatekeeper/launch.
- Linux: OpenPGP-signed RPM or DEB in an APT repo with signed `InRelease` -> verify trust -> install/launch.

What can be shared? **Source tags, dependency policies, versioning, tests, manifest format, and audit gates.** What cannot be shared? **Signing tools, certificates, trust policies, installer formats, and native smoke tests.**

## 18. Current Official Documentation

1. [Oracle JDK 25 — `jpackage` command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): `--mac-sign`, `--mac-signing-key-user-name`, package types, and per-OS options.
2. [Oracle JDK 25 — Packaging Overview](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-overview.html): building native packages on the target OS, toolchain prerequisites, application, and runtime.
3. [Oracle JDK 25 — Packaging Tool User's Guide](https://docs.oracle.com/en/java/javase/25/jpackage/packaging-tool-user-guide.pdf): macOS app/package signing chapter, Developer ID Application/Installer, and related options.
4. [OpenJDK JEP 392 — Packaging Tool](https://openjdk.org/jeps/392): `jpackage` became an official tool in Java 16.
5. [Microsoft — SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool): signing, timestamping, verifying Authenticode; flags `/fd`, `/td`, `/pa`.
6. [Microsoft — Time Stamping Authenticode Signatures](https://learn.microsoft.com/en-us/windows/win32/seccrypto/time-stamping-authenticode-signatures): RFC 3161 timestamps and SHA-256, role regarding certificate expiration.
7. [Microsoft — SmartScreen Reputation](https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation): signatures and reputation are distinct signals; EV certs do not bypass SmartScreen automatically.
8. [Apple — Notarizing macOS software before distribution](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution): Developer ID, notarization tickets, Gatekeeper, `notarytool`/`stapler`.
9. [Apple — Customizing notarization workflow](https://developer.apple.com/documentation/security/customizing-the-notarization-workflow): submit/Accepted/log/credentials via `notarytool`.
10. [Red Hat Enterprise Linux 10 — Packaging Software with RPM](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10/html/packaging_and_distributing_software/packaging-software-with-rpm): `rpmsign --addsign`, verifying RPM signatures with the proper key.
11. [Debian — Checking Package Authenticity](https://www.debian.org/doc/manuals/debian-handbook/sect.package-authentication.en.html): APT authenticating repository metadata and package hashes via a trust chain.
12. [OpenJDK `java.security.Signature` API (Java 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/Signature.html): data signing/verification API used in the Java example; does not replace OS certificates.

**Remember:** for packages created with `jpackage`, **digital signing and verification must follow each platform's requirements**. Windows uses Authenticode/SignTool with SHA-256 and timestamping; macOS uses Apple Code Signing/Developer ID and notarization when distributing outside the Store; RPM uses OpenPGP signatures; Debian/Ubuntu rely on signed APT repository metadata or verifying standalone detached signatures. **Successful signing is insufficient unless you verify identity, trust, policy, final bytes, and install/run behavior on target machines.**