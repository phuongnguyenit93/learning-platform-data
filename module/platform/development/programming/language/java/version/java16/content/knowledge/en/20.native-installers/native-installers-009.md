# Bundle Identifier and macOS App Signing by Distribution Environment

When packaging a Java application for macOS with **jpackage**, you must specify a stable bundle identifier and select a signing workflow matching the distribution channel. The bundle identifier identifies the application within macOS; code signing verifies the publisher and protects bundle integrity. These two parts are closely related, yet play distinct roles.

Applications distributed directly via a website, CDN, or device management system typically use **Developer ID** and notarization so Gatekeeper can verify the application. Applications submitted to the **Mac App Store** must follow App Store Connect, App Sandbox, provisioning profile, and App Store distribution signing workflows. Never use the same signing configuration set for both channels.

In the Java 16 module, jpackage is already a finalized packaging tool. This lesson focuses on bundle identifiers, code signing, Developer ID, Hardened Runtime, entitlements, notarization, and the App Store workflow. These principles continue to apply in modern macOS; jpackage options vary by JDK, so verify with the help command of the exact active JDK.

## 1. What Is a Bundle Identifier?

A bundle identifier is a unique identifying string for an application in the Apple ecosystem. For a macOS app bundle, this value is stored in the **CFBundleIdentifier** key of the `Info.plist` file inside the bundle:

~~~text
InventoryDesk.app/
  Contents/
    Info.plist
    MacOS/
    Resources/
    app/
    runtime/
~~~

macOS uses the bundle identifier to identify the application, apply certain settings, route documents through Launch Services, and verify signature-related metadata. Bundle identifiers typically use reverse-DNS notation, for example:

~~~text
com.example.inventory
~~~

Apple specifies that this string contains only Latin letters, digits, hyphens, and periods. Bundle identifiers are case-insensitive. Use a domain name controlled by your organization and a stable product name to reduce the risk of collisions with other developers' applications.

## 2. Distinguishing Application Name from Bundle Identifier

jpackage provides several options with similar names that control different information:

| Option | Role |
|---|---|
| --name | Application name used during packaging and default bundle name. |
| --mac-package-identifier | Bundle identifier written into macOS application metadata. |
| --mac-package-name | Short name displayed in the menu bar and application info window. |
| --mac-package-signing-prefix or corresponding prefix option in active JDK | Prefix for the bundle identifier of components needing signing that lack their own identifier. |

For example, the display name might be Inventory Desk, while the bundle identifier is `com.example.inventory.desktop`. Changing the display name does not necessarily require changing the bundle identifier.

Do not rely on the main class name as the default bundle identifier for long-term released products. jpackage may fall back to the main class as a default, but class names can change during refactoring. Explicitly specify the bundle identifier to keep identity stable across versions.

## 3. Choosing a Stable Bundle Identifier

Before releasing, decide the bundle identifier using these principles:

1. Use reverse-DNS based on a domain or namespace controlled by your organization.
2. Pick a distinct string for each independent application.
3. Keep the identifier unchanged when upgrading the same application.
4. Use a distinct identifier for another product, even from the same vendor.
5. Align the identifier with the App ID in your Apple Developer account if distributing via the Mac App Store or using App ID-bound capabilities.
6. Check the app bundle, extensions, helpers, and provisioning profiles if the application has multiple components.

Example structure:

~~~text
com.example.inventory
com.example.inventory.helper
com.example.inventory.updater
~~~

Identifiers for helpers or embedded components can have their own namespace. A signing prefix can be used to assign identifiers to components lacking one, but it does not replace designing identifiers for each independent bundle.

## 4. Configuring the Bundle Identifier with jpackage

Example of creating an application image on macOS:

~~~bash
jpackage \
  --type app-image \
  --name InventoryDesk \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --mac-package-identifier com.example.inventory \
  --dest build/mac
~~~

In the command:

- `--type app-image` creates the app bundle for inspection prior to building a distribution package.
- `--name` sets the displayed application name.
- `--mac-package-identifier` sets `CFBundleIdentifier`.
- `--dest` specifies the output directory.

After creating the image, verify the actual identifier:

~~~bash
/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' \
  build/mac/InventoryDesk.app/Contents/Info.plist
~~~

Or use:

~~~bash
plutil -p build/mac/InventoryDesk.app/Contents/Info.plist
~~~

The output must match the chosen identifier. If the bundle identifier is wrong, fix the configuration and rebuild the image before signing. Modifying `Info.plist` after signing invalidates the signature.

## 5. Bundle Identifier in the Mac App Store

If distributing via the Mac App Store, the bundle identifier must match the App ID registered in your Apple Developer account and the bundle ID of the app record in App Store Connect.

Apple identifies a build by its bundle ID, version, and build string. Once the first build is uploaded to App Store Connect, that app record's bundle ID cannot be changed. If a different identifier is needed, you must create a new app record and treat it as a separate application.

Therefore:

- Choose the identifier before creating the App ID and app record.
- Pass the exact identifier in `--mac-package-identifier`.
- Verify that the provisioning profile was created for the matching explicit App ID.
- Never change the identifier between updates of the same application.
- If app extensions or helpers require separate capabilities, check the identifier and entitlements of each target.

For direct distribution outside the App Store, the bundle identifier should still stay stable even though no App Store Connect app record is needed. This ensures macOS identifies the application consistently and avoids creating applications with different identities after renames or refactors.

## 6. What Does Code Signing on macOS Protect?

Code signing binds a publisher identity to executables, frameworks, helpers, and the app bundle. The signature enables macOS to verify:

- Which identity signed the code.
- Whether contents were modified after signing.
- Whether embedded code components have valid signatures.
- Which special permissions are declared via entitlements.

Signing does not replace security testing and does not prove the application is bug-free. It proves origin according to the signing identity and detects tampering with signed contents.

An app bundle may contain the native jpackage launcher, the Java runtime, native libraries, frameworks, and helpers. All executables or code bundles must be properly signed. Regular data files are placed in Resources according to appropriate bundle layout.

## 7. Two Distribution Environments Have Different Signing Workflows

| Aspect | Direct Distribution Outside Mac App Store | Mac App Store |
|---|---|---|
| Goal | Users download from website, CDN, or org channel | Users download via App Store |
| App signing identity | Developer ID Application | Apple Distribution per current App Store distribution workflow |
| PKG installer signing | Developer ID Installer | App Store distribution installer identity per current Apple config |
| App Sandbox | Not mandatory for all direct apps; choose by design | Mandatory |
| Hardened Runtime | Mandatory for apps submitted to notarization | Follows App Store signing and sandbox requirements; do not substitute notarization config |
| Notarization | Uses Apple's notary service | Separate notarization submission not needed for App Store distribution |
| Provisioning profile | Only needed when using capabilities that require a profile | Uses App Store distribution profile tied to App ID |
| Distribution & updates | Managed by developer | Managed by App Store Connect and App Store |

Do not substitute a Developer ID certificate for an App Store distribution certificate. Likewise, do not use an App Store provisioning profile for a directly distributed Developer ID package if that profile does not belong to the active distribution channel.

## 8. Direct Distribution: Developer ID Application and Developer ID Installer

For applications downloaded directly from a website or organizational system, Apple provides two primary identity types:

- **Developer ID Application:** signs app bundles, executables, frameworks, and embedded code.
- **Developer ID Installer:** signs `.pkg` installer packages containing signed applications.

If distributing a `.dmg` containing an app bundle, sign the app bundle with Developer ID Application. You can also sign the disk image itself to protect the container after creation.

If distributing a `.pkg`, the inner app must be signed with Developer ID Application; the outer installer package is signed with Developer ID Installer. After signing, submit the distribution container to the notary service per Apple's workflow.

Apple requires an appropriate Developer ID certificate for notarization. Self-signed certificates or certificates for other purposes do not substitute for Developer ID.

## 9. Checking Signing Identities in Keychain

Before invoking jpackage, confirm the certificate and matching private key exist in the build account's keychain:

~~~bash
security find-identity -v -p codesigning
~~~

This command lists valid code-signing identities, such as Developer ID Application or Apple Distribution.

An installer signing identity is a distinct identity type. When checking certificates for `.pkg`, do not filter with `-p codesigning` because that filter may exclude installer identities:

~~~bash
security find-identity -v
~~~

If using a custom keychain, confirm the keychain path and private key access permissions. jpackage provides `--mac-signing-keychain` to specify a keychain; if omitted, the tool searches default keychains.

Do not place private key files, keychain passwords, or notarization credentials into repositories or CI logs. Use the build system's secret store and grant minimal access to signing jobs.

## 10. Signing with jpackage for Direct Distribution

jpackage provides the following primary options:

- `--mac-sign` requests signing the application bundle or package.
- `--mac-signing-key-user-name` selects the team/user portion of the Apple signing identity.
- `--mac-signing-keychain` specifies the keychain containing the identity if not using the default keychain.
- A signing prefix option assigns a prefix to components needing signing that lack a bundle identifier.

Example of creating a signed DMG using Developer ID Application:

~~~bash
jpackage \
  --type dmg \
  --name InventoryDesk \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --mac-package-identifier com.example.inventory \
  --mac-sign \
  --mac-signing-key-user-name "Example Team" \
  --dest dist
~~~

Example of creating a PKG with an installer signature:

~~~bash
jpackage \
  --type pkg \
  --name InventoryDesk \
  --app-version 1.4.0 \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --mac-package-identifier com.example.inventory \
  --mac-sign \
  --mac-signing-key-user-name "Example Team" \
  --dest dist
~~~

The team name in the example must match the name portion of an identity in the keychain. When building a DMG, jpackage requires an application signing identity. When building a PKG, the installer requires an appropriate package signing identity. Verify actual identities before running; do not assume one certificate handles both app and installer.

With JDK 16, Oracle's man page documents the signing prefix option as **--mac-bundle-signing-prefix**. Another JDK 16 packaging guide page uses **--mac-package-signing-prefix**, while newer JDK man pages use that name. Because JDK 16 documentation varies, run **jpackage --help** from the exact JDK used to build and use the exact option name advertised by the executable.

Example prefix syntax per the JDK 16 man page:

~~~bash
jpackage \
  --type dmg \
  --name InventoryDesk \
  --input build/libs \
  --main-jar inventory-app.jar \
  --main-class com.example.inventory.Main \
  --mac-package-identifier com.example.inventory \
  --mac-sign \
  --mac-bundle-signing-prefix com.example.inventory. \
  --mac-signing-key-user-name "Example Team" \
  --dest dist
~~~

On newer JDKs where the option name changed, replace **--mac-bundle-signing-prefix** with **--mac-package-signing-prefix** per that JDK's man page.

## 11. Signing Prefix for Embedded Components

A bundle may contain executables or libraries requiring signing that do not have their own bundle identifier. A signing prefix is used to construct identifiers for those components.

Example prefix:

~~~text
com.example.inventory.
~~~

The prefix ends with a period so it can be concatenated with the component name. It differs from the main bundle identifier:

| Value | Example | Role |
|---|---|---|
| Application bundle identifier | com.example.inventory | Identifies the main app. |
| Signing prefix | com.example.inventory. | Constructs identifiers for components lacking an identifier. |
| Display name | Inventory Desk | Name visible to the user. |

Do not use a signing prefix to replace `--mac-package-identifier`. If a helper or framework already has its own identifier, keep that identifier according to the component's design.

## 12. Hardened Runtime and Entitlements for Notarization

Hardened Runtime adds runtime protections when the application executes. Apple requires enabling Hardened Runtime for apps and command-line targets prior to submitting for notarization.

Entitlements declare permissions or security exceptions an executable needs. Only add entitlements genuinely required for application functionality:

- Java applications may require default entitlements provided by jpackage for the Java runtime to operate.
- Applications using JIT or specialized native components may need to check corresponding entitlements.
- Applications accessing protected resources require permissions aligned with the sandbox model and macOS authorization prompts.
- Do not add broad entitlements merely to pass notarization.

Newer JDKs have `--mac-entitlements` to pass an entitlements file when signing executables and libraries in the bundle. Current jpackage documentation describes default resources for the JDK runtime. If a custom file is needed, base it on actual functionality and Apple documentation.

The JDK 16 man page does not list `--mac-entitlements`. Do not include newer JDK options in JDK 16 commands if the active binary does not support them. When custom entitlements are needed with JDK 16, use an Apple-supported external signing workflow or upgrade to a JDK providing that option; verify signatures again after every signing step.

## 13. Notarization for Directly Distributed Applications

Notarization is the process of submitting Developer ID-signed software to Apple so automated systems check for malware and signing issues. It is not App Review and does not prove the application is completely safe.

Key requirements:

1. Sign all executables and code bundles to be distributed.
2. Use the right Developer ID certificate type.
3. Enable Hardened Runtime for app and command-line targets.
4. Sign with a secure timestamp.
5. Create an appropriate distribution container and submit to the notary service.
6. Inspect result logs and resolve errors or warnings.
7. Staple the notarization ticket onto the app, DMG, or PKG if supported by the format.

Apple now requires **notarytool**; the notarization service stopped accepting uploads via `altool` on November 1, 2023. Do not build new pipelines based on `altool` or Xcode 13 and earlier.

## 14. Submitting and Stapling with notarytool

First, create a keychain profile for `notarytool` using App Store Connect credentials per Apple instructions. Then submit the container:

~~~bash
xcrun notarytool submit dist/InventoryDesk.dmg \
  --keychain-profile "notary-profile" \
  --wait
~~~

If submitting a PKG, replace the path with the PKG file. Use `--wait` to wait for the result; once the job finishes, inspect the status and notarization log. Do not release if the result is Invalid.

Once notarization succeeds, staple the ticket onto the container:

~~~bash
xcrun stapler staple dist/InventoryDesk.dmg
xcrun stapler validate dist/InventoryDesk.dmg
~~~

For PKG:

~~~bash
xcrun stapler staple dist/InventoryDesk.pkg
xcrun stapler validate dist/InventoryDesk.pkg
~~~

Stapling allows Gatekeeper to verify the ticket even when the user's machine is offline. If distributing a ZIP, you cannot staple directly to a ZIP; staple the app bundle before creating the ZIP.

## 15. Signing Order and Container Packaging

If distributing an app inside a PKG and placing the PKG inside a DMG, the order must be controlled:

1. Sign code inside the app bundle, from embedded components outward to the outermost bundle.
2. Sign the app bundle.
3. Build the PKG and sign the PKG with the installer identity.
4. Create the DMG containing the PKG and sign the DMG if required by the distribution channel.
5. Notarize the outermost container that users download.
6. Staple the ticket to the outermost container.

If distributing only a DMG containing an app bundle, sign the app first, create the DMG, sign the DMG, and then notarize the DMG. If distributing only a PKG, sign the app, create and sign the PKG, and then notarize the PKG.

Apple recommends against using `codesign --deep` to sign a complex product. That approach can apply the same entitlements to every component, even when helpers or embedded executables require different permissions. Sign code from the inside out. The `--deep` option can be useful when recursively verifying signatures, but should not be used as a way to sign all components in one command.

## 16. Distributing via the Mac App Store

The Mac App Store follows a different workflow from Developer ID distribution:

- Bundle identifier must match the explicit App ID and app record in App Store Connect.
- The application must enable App Sandbox.
- Required capabilities must be configured in the App ID, entitlements, and provisioning profile.
- The app must be signed with the App Store distribution identity per current Apple procedures.
- The app is packaged and uploaded via App Store Connect for Apple review.

Apple currently describes **Apple Distribution** as the code-signing identity for Mac App Store apps. Legacy certificate names such as **3rd Party Mac Developer Application** or **3rd Party Mac Developer Installer** may appear in jpackage docs or older workflows; do not copy those names into new configurations if they do not exist in your keychain and are no longer issued by Apple for current workflows. Verify identities via Xcode/Apple Developer account and check against current Apple documentation. If your active JDK's jpackage does not recognize current identities properly, complete signing and export using supported Xcode/Apple workflows.

With jpackage in newer JDKs, `--mac-app-store` marks output for the Mac App Store and `--mac-entitlements` specifies entitlements. If custom entitlements are omitted, newer jpackage can use default sandbox entitlements when App Store mode is enabled.

The JDK 16 man page does not list `--mac-app-store` or `--mac-entitlements`. Therefore, do not copy those options into JDK 16 commands if the help command does not support them. For Java apps targeting the Mac App Store, use current Apple toolchains to finalize profiles, entitlements, signing, packaging, and upload; or choose a newer JDK that supports the needed options and verify the entire artifact against the App Store workflow.

Notarization applies to the direct Developer ID distribution channel. Apps submitted via the Mac App Store go through App Store verification and review; a separate notarization submission like direct downloads is not required.

## 17. Inspecting Certificates and Signatures

After creating an app image or installer, inspect the signing identity and structure:

~~~bash
codesign -dv --verbose=4 build/mac/InventoryDesk.app
codesign --verify --deep --strict --verbose=2 build/mac/InventoryDesk.app
~~~

The first command displays signature details, including authority and identifier. The second recursively verifies embedded code. Use `--deep` here for verification, not as a method to sign the entire bundle.

Check the bundle identifier:

~~~bash
/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' \
  build/mac/InventoryDesk.app/Contents/Info.plist
~~~

For directly distributed apps, evaluate Gatekeeper:

~~~bash
spctl --assess --type execute --verbose=4 \
  build/mac/InventoryDesk.app
~~~

For DMG, verify image integrity:

~~~bash
hdiutil verify dist/InventoryDesk.dmg
~~~

Successful signature verification does not replace notarization. Likewise, successful notarization does not replace functional testing and installation verification on supported macOS versions.

## 18. Verifying the Bundle and Signature After Creation

Before release, verify:

1. `CFBundleIdentifier` is accurate and stable.
2. Display name, version, and icon are correct.
3. The app bundle contains the required runtime and resources.
4. Every executable, framework, helper, and native library has a valid signature.
5. Team ID and signing identity match the distribution channel.
6. Entitlements grant only necessary permissions.
7. Hardened Runtime is enabled if submitting for notarization.
8. The installer package is signed with the right installer identity type.
9. Notarization status is Accepted and the ticket is stapled when applicable.
10. Gatekeeper accepts the app on a clean macOS machine.

Do not modify files inside the app bundle after signing. If changing `Info.plist`, runtime, native libraries, icons, or resources covered by the signature, re-sign and re-verify notarization.

## 19. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| App appears as a new app after upgrade | Bundle identifier changed | Keep `--mac-package-identifier` stable across releases. |
| App Store Connect rejects bundle ID | Identifier mismatches App ID/app record | Sync `CFBundleIdentifier` with explicit App ID and App Store Connect. |
| jpackage cannot find signing identity | Certificate or private key missing from build account's keychain | Check `security find-identity` and active keychain. |
| DMG signs fine but PKG fails to sign | Used Developer ID Application instead of Developer ID Installer | Use the right installer signing identity for PKG. |
| Notarization rejects application | Incomplete signing, missing Hardened Runtime/timestamp, or invalid embedded component signature | Read notarization log, fix signing, and resubmit. |
| Invalid signature after modifying files in app bundle | Contents changed after signing | Complete all edits before signing; re-sign after modifications. |
| Helper bundle identifier collides | Signing prefix or individual identifier poorly designed | Assign distinct namespaces and inspect each nested bundle. |
| jpackage reports unrecognized `--mac-entitlements` | Using a JDK that does not support this option | Check `jpackage --help`; use external signing workflow or a supporting JDK. |
| App Store build rejected due to sandbox | Missing App Sandbox or mismatched entitlement/profile | Verify App ID, provisioning profile, and entitlements per App Store requirements. |
| Cannot submit notarization using `altool` | Apple discontinued uploads via `altool` | Switch to `notarytool` and `stapler`. |

## 20. Recommended Direct Distribution Workflow

1. Choose a reverse-DNS bundle identifier and keep it constant across versions.
2. Build the application image with jpackage on a macOS runner.
3. Verify `Info.plist` and `CFBundleIdentifier`.
4. Install the Developer ID Application identity; if building PKG, also prepare Developer ID Installer identity.
5. Sign the app bundle and embedded code using jpackage or a controlled `codesign` workflow.
6. Enable Hardened Runtime and use minimal entitlements.
7. Build the DMG/PKG and sign the container if needed.
8. Submit the outermost container via `notarytool`.
9. Inspect logs, staple, and validate the ticket.
10. Test Gatekeeper and perform a test install on a clean machine.
11. Store the artifact, checksums, bundle ID, Team ID, JDK, Xcode, and notarization results.

## 21. Recommended Mac App Store Release Workflow

1. Choose a bundle identifier and register an explicit App ID.
2. Create an app record in App Store Connect with the same bundle ID.
3. Configure App Sandbox, capabilities, and entitlements.
4. Create an App Store provisioning profile matching the App ID.
5. Use the App Store distribution signing identity per current Apple guidelines.
6. Build the app bundle and installer package meeting App Store requirements.
7. Verify bundle ID, signatures, profile, and entitlements.
8. Upload via App Store Connect/Transporter and resolve validation findings.
9. Submit for App Review and release via the App Store.

If using newer jpackage with `--mac-app-store`, confirm the option and default entitlements in the exact JDK's documentation. Do not assume this flag automatically creates app records, profiles, uploads, or completes App Review.

## 22. Applying This in Modern Java Workflows

- Specify `--mac-package-identifier` explicitly and keep it stable across releases.
- Distinguish the bundle identifier from the display name and signing prefix.
- Use Developer ID Application for directly distributed app bundles; use Developer ID Installer for directly distributed PKGs.
- Enable Hardened Runtime, secure timestamps, and minimal entitlements when notarizing.
- Use `notarytool` and `stapler`; do not use `altool`, which Apple no longer supports.
- For the Mac App Store, synchronize bundle ID, App ID, App Store Connect, sandbox, profile, and distribution identity.
- Check your JDK version before using `--mac-entitlements`, `--mac-app-store`, or signing-prefix options.
- Sign embedded code from the inside out; do not use `codesign --deep` to sign the whole application.
- Verify signatures, notarization, Gatekeeper, and actual installation prior to release.

A stable bundle identifier enables macOS to recognize the application consistently; code signing verifies origin and application integrity. Choosing the right Developer ID or App Store distribution channel, configuring entitlements for the channel, and completing notarization for direct distribution help Java applications satisfy modern macOS security mechanisms.

## References

- [Oracle JDK 16 — The jpackage Command](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html)
- [Oracle JDK 16 — Sign the Application Package (macOS)](https://docs.oracle.com/en/java/javase/16/jpackage/support-application-features.html)
- [Oracle JDK 26 — The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Oracle JDK 26 — Packaging Tool User's Guide](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-tool-user-guide.pdf)
- [Apple — CFBundleIdentifier](https://developer.apple.com/documentation/bundleresources/information-property-list/cfbundleidentifier)
- [Apple — Developer ID Certificates](https://developer.apple.com/help/account/certificates/create-developer-id-certificates)
- [Apple — Certificates Overview](https://developer.apple.com/help/account/certificates/certificates-overview)
- [Apple — Creating Distribution-Signed Code for macOS](https://developer.apple.com/documentation/xcode/creating-distribution-signed-code-for-the-mac)
- [Apple — Notarizing macOS Software Before Distribution](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)
- [Apple — Customizing the Notarization Workflow](https://developer.apple.com/documentation/security/customizing-the-notarization-workflow)
- [Apple — Hardened Runtime](https://developer.apple.com/documentation/security/hardened-runtime)
- [Apple — Preparing Your App for Distribution](https://developer.apple.com/documentation/xcode/preparing-your-app-for-distribution)
- [Apple — Packaging Mac Software for Distribution](https://developer.apple.com/documentation/xcode/packaging-mac-software-for-distribution)
