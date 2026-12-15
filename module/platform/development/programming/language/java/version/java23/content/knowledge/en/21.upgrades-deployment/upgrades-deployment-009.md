# Packaging Target-JDK Runtimes with jlink and jpackage When Appropriate

When distributing a Java application, you can ask users to install a compatible JDK/JRE themselves or bundle a runtime image under your control. With the second option, `jlink` creates a runtime image containing only the required modules; `jpackage` builds an application image and platform-native installers such as EXE/MSI, DEB/RPM, and PKG/DMG.

Both tools belong to the JDK and run at build/release time. The resulting runtime image is a distinct artifact: it contains the Java runtime and modules needed to run the application, typically without the compiler, packaging tools, or development documentation. The build machine needs a full JDK; the user's machine needs only the runtime image bundled with the application.

This lesson is based on current Oracle JDK 27 documentation. One critical detail to note is that starting in JDK 25, `jpackage` no longer automatically includes service bindings in the runtime image. If the application requires provider modules via `ServiceLoader`, you must request `--bind-services` via `--jlink-options` or build the runtime image yourself with `jlink`.

## 1. When Should You Bundle a Custom Runtime?

Bundling a dedicated runtime helps when you need to:

- Distribute desktop applications without requiring users to install Java separately.
- Control the JDK feature release, vendor, update level, and permitted modules.
- Reduce footprint compared to shipping an entire JDK.
- Provide native launchers, shortcuts, file associations, and installers familiar to each OS.
- Reduce incidents caused by applications accidentally running on a different Java version than tested.

Not every application needs `jlink` or `jpackage`:

| Deployment Style | Appropriate Approach |
|---|---|
| CLI/server app running in a JDK-managed environment | Distribute JARs/containers and specify the minimum JDK; no native installer needed |
| Modular app needing a small, fixed runtime | Build a custom runtime with `jlink` |
| Desktop app needing native installer, launcher, and bundled runtime | Use `jpackage`; let it invoke `jlink` automatically if appropriate |
| App needing a deeply customized runtime image | Run `jlink` separately, test the image, then pass `--runtime-image` to `jpackage` |
| App with many dynamic plugins/JARs or complex native libraries | Evaluate module closure carefully; consider a fuller runtime or organization-managed JDK |

A smaller runtime does not automatically mean a safer or faster application. The goal is a sufficient, updatable, and testable runtime.

## 2. Distinguishing Build-Time JDK and Distributed Runtime

`jlink`, `jpackage`, `jdeps`, and `jmod` are JDK tools. They must exist on the build/release machine, not to run the packaged application.

| Component | Role | Needed on User Machine? |
|---|---|---|
| Full JDK | Contains compiler, JDK tools, module metadata, and packaging tools | No, if the app bundles a runtime |
| `jdeps` | Analyzes class/JAR/module dependencies | No |
| `jlink` | Builds a runtime image from modules and dependencies | No |
| `jpackage` | Builds an application image or native installer | No |
| `jmod` | Creates/inspects JMOD archives for module packaging | No |
| Runtime image | Contains Java launcher, runtime modules, and native runtime libraries | Yes, if the app bundles a runtime |
| App JARs/modules and resources | Application logic, configuration, and resources | Yes |

`jlink` typically pulls JDK modules from the build JDK's `jmods` directory. A generated runtime image is not a full copy of the JDK: usually it omits `javac`, `javadoc`, `jdeps`, `jlink`, `jpackage`, source archives, and developer docs. By default, `jpackage` also passes options to `jlink` to strip native commands, debug info, man pages, and header files.

Therefore:

- CI/release agents must install an appropriate JDK to run the tools.
- `JAVA_HOME` used to build the runtime must point to a JDK with modules/JMODs compatible with the release target.
- End users do not need a JDK installed when the runtime image is fully bundled.
- If the application genuinely needs to compile Java at runtime via the Java Compiler API, explicitly design and test the required modules/runtime; do not assume a minimal runtime image contains `jdk.compiler`.

## 3. Module Graph and Module Closure

`jlink` builds images from modules rather than arbitrary package lists. Inputs may include:

- JDK modules in the `jmods` directory.
- Modular JARs containing `module-info.class`.
- JMOD archives.
- Exploded module directories.

Modules specified via `--add-modules` act as roots of the link step. `jlink` adds those root modules and the dependency closure resolved by the module system, including modules declared with `requires`.

Example:

    jlink ^
      --module-path "%JAVA_HOME%\jmods;mods" ^
      --add-modules com.example.desktop,java.logging,java.sql ^
      --output build\runtime ^
      --strip-debug ^
      --no-header-files ^
      --no-man-pages ^
      --compress=zip-6

The example above uses Windows cmd.exe and semicolon module path separators. On Linux/macOS, module paths use colons:

    jlink \
      --module-path "$JAVA_HOME/jmods:mods" \
      --add-modules com.example.desktop,java.logging,java.sql \
      --output build/runtime \
      --strip-debug \
      --no-header-files \
      --no-man-pages \
      --compress=zip-6

`com.example.desktop` is the application module on module path `mods`; `java.logging` and `java.sql` are added explicitly to show dependencies needed by the app. If those modules are already in the closure, listing them explicitly does not duplicate them.

### Analyzing Dependencies with `jdeps`

For statically analyzable JARs/classes/modules, `jdeps --print-module-deps` prints a comma-separated module list suitable for `jlink --add-modules`.

    jdeps --multi-release 27 ^
      --recursive ^
      --print-module-deps ^
      --class-path "lib/*" ^
      app.jar

If the JAR contains multi-release dependencies, `--multi-release 27` analyzes the corresponding class version. Ensure the classpath includes all application libraries so dependencies are not missed.

You can use `jdeps` output as a starting point:

    jdeps --multi-release 27 --recursive --print-module-deps --class-path "lib/*" app.jar

Inspect and review the module list, then pass the approved list to `jlink`. Do not pipe unreviewed output straight into production commands.

### Limits of Static Analysis

`jdeps` analyzes dependencies from bytecode and the module graph. It cannot infer all dynamically loaded dependencies:

- Classes loaded via reflection or class names read from config.
- Providers discovered via `ServiceLoader` or `META-INF/services`.
- Plugin JARs loaded from external directories.
- Native libraries loaded via JNI or FFM.
- Resources, locales, fonts, image codecs, and configuration files loaded by name at runtime.
- Modules enabled conditionally based on feature flags or environment.

Therefore, supplement root modules based on architecture and testing. `jdeps --ignore-missing-deps` only ignores missing dependencies during analysis; it does not eliminate the dependency. Do not use that option to hide a module missing from the runtime.

### `--limit-modules`

`--limit-modules` restricts observable modules to the closure of specified modules plus the main module and modules added via `--add-modules`. It is a tool to narrow the module space, not a default image-shrinking switch.

Use it only when you know the module graph and have run regression tests. Overly tight limits can prevent service providers, dynamically loaded modules, or optional dependencies from resolving.

## 4. Service Binding and `ServiceLoader`

Some APIs use service providers instead of direct implementation references. Examples include logging, JDBC, security, locale, charset, or custom application services.

In modular applications, the consuming module declares `uses`, while the providing module declares `provides ... with ...`:

    module com.example.desktop {
        requires java.sql;
        uses java.sql.Driver;
    }

    module com.example.jdbc.provider {
        requires java.sql;
        provides java.sql.Driver
            with com.example.jdbc.ExampleDriver;
    }

`jlink --bind-services` links service provider modules and their dependencies into the runtime image. Provider modules must be visible on `jlink`'s module path.

You can inspect provider suggestions with:

    jlink --module-path "%JAVA_HOME%\jmods;mods" ^
      --suggest-providers java.sql.Driver

Then build an image with service binding:

    jlink --module-path "%JAVA_HOME%\jmods;mods" ^
      --add-modules com.example.desktop ^
      --bind-services ^
      --output build\runtime

### Important Change Since JDK 25

Starting in JDK 25, runtime images created by `jpackage` no longer include service bindings by default. Before JDK 25, `jpackage` included provider bindings in the image. Consequently, upgrading from JDK 24 or earlier to JDK 25+ can drop provider modules even when source code and `jpackage` commands barely change.

If the application needs service provider modules, pass `--bind-services` via `--jlink-options`. When specifying `--jlink-options` yourself, also include the default options you want to keep:

    jpackage ^
      --name ExampleDesktop ^
      --input build\input ^
      --main-jar example-desktop.jar ^
      --jlink-options "--strip-native-commands --strip-debug --no-man-pages --no-header-files --bind-services"

If you omit the default strip options from that list, the image may retain native commands, debug info, man pages, or header files. Choose deliberately.

Notes:

- `--bind-services` handles only provider modules observable by the module system; it does not automatically bundle arbitrary plugin JARs.
- For classpath apps using `META-INF/services`, provider JARs must still be included in application input/classpath per launcher configuration.
- For dynamically loaded providers, verify `uses`, `provides`, module path, service configs, and `ServiceLoader` results on the generated runtime image itself.
- You can add specific provider modules via `--add-modules` when the exact needed providers are known; this is an explicit alternative to binding all matching providers.

## 5. Useful `jlink` Plugins

JDK 27 supports the plugins listed by `jlink --list-plugins`. Use only plugins documented for the exact build JDK.

| Option | Effect | Notes |
|---|---|---|
| `--strip-debug` | Strips debug information from the image | Reduces size; keep separate debug symbols in the build pipeline if diagnostics are needed |
| `--no-header-files` | Excludes native header files | Usually appropriate for production runtimes |
| `--no-man-pages` | Excludes man pages | Usually appropriate for production runtimes |
| `--compress=zip-0` to `zip-9` | Compresses resources in the image | JDK 27 defaults to `zip-6`; benchmark size vs. startup time |
| `--include-locales` | Keeps only selected locale data | Must include module `jdk.localedata` |
| `--order-resources` | Orders resources by pattern | Use only after measuring actual benefit |
| `--generate-cds-archive` | Generates a CDS archive if supported by the image | Test workload and target environment |

Example keeping only English and Japanese locales:

    jlink --module-path "%JAVA_HOME%\jmods;mods" ^
      --add-modules com.example.desktop,jdk.localedata ^
      --include-locales=en,ja ^
      --output build\runtime

Legacy compression values `--compress=0`, `--compress=1`, and `--compress=2` are deprecated in JDK 27. Use the `zip-0` to `zip-9` forms; do not copy old commands verbatim from older JDK docs.

Do not strip resources or modules solely because they do not appear in ordinary test paths. Check all locales, timezones, charsets, providers, fonts, TLS/security providers, and optional features actually supported by the application.

## 6. Runtime Images Do Not Automatically Include All App Dependencies

`jlink` packages runtime modules. `jpackage` packages an application image from input files and a runtime image. The following items still must be managed separately:

| Component | How to Include |
|---|---|
| Application classpath JARs | `--input` directory and launcher config |
| Application modular JARs | Module path when linking/packaging |
| Dynamically loaded plugin JARs | Application input/plugin directory and loading config |
| Config files, templates, licenses | `--input` or `--app-content` |
| Native DLL/SO/dylib files | Place in appropriate app content and configure library path |
| Database drivers/providers | App dependency or provider module; test service binding |
| Locale data | `jdk.localedata` module and `--include-locales` when needed |
| OS native dependencies | Verify runtime libraries, ABI, architecture, and system installation requirements |

For example, an app using JNI needs DLL/SO files matching the target OS and CPU. `jlink` does not discover and bundle native files loaded dynamically via `System.loadLibrary()`. Place the proper files in the application image, configure search paths, and test on a clean machine.

With `jpackage --input`, every file inside the input directory is copied into the application image. Do not let this directory contain sources, secrets, test files, credentials, or undistributable artifacts. `--app-content` can add files/directories outside input. On macOS, additional content must match bundle structure, e.g., inside `Resources` or a valid location under `Contents`.

## 7. Using `jpackage` to Create Application Images and Installers

`jpackage` creates a self-contained application by combining application files, launchers, and a Java runtime image. Without `--runtime-image`, the tool invokes `jlink` to build the runtime. With a custom runtime image, pass `--runtime-image` to package that image.

JDK 27 output types:

| `--type` | Platform | Result |
|---|---|---|
| `app-image` | Windows, macOS, Linux | Application image directory for execution/testing |
| `exe`, `msi` | Windows | Installer |
| `deb`, `rpm` | Linux | Packages for Debian/Red Hat ecosystems |
| `pkg`, `dmg` | macOS | Installer package or disk image |

### Starting from a Non-Modular JAR

    jpackage ^
      --type app-image ^
      --name ExampleDesktop ^
      --input build\input ^
      --main-jar example-desktop.jar ^
      --main-class com.example.desktop.Main ^
      --app-version 2.4.0 ^
      --vendor "Example Company" ^
      --dest build\package

For non-modular applications, `jpackage` builds a runtime with the set of JDK modules normally exposed to classpath applications by the Java launcher. This is a simple packaging path, though not equivalent to computing the minimal module closure for a modular app.

### Packaging a Modular Application

    jpackage ^
      --type app-image ^
      --name ExampleDesktop ^
      --module-path "mods;%JAVA_HOME%\jmods" ^
      --module com.example.desktop/com.example.desktop.Main ^
      --add-modules java.sql ^
      --dest build\package

For modular applications, the runtime image includes the main module and transitive dependency closure. `--add-modules` adds extra root modules when the app requires modules outside the automatic closure.

### Packaging from a Separately Built Runtime Image

    jlink --module-path "%JAVA_HOME%\jmods;mods" ^
      --add-modules com.example.desktop ^
      --bind-services ^
      --strip-debug ^
      --no-header-files ^
      --no-man-pages ^
      --compress=zip-6 ^
      --output build\runtime

    jpackage ^
      --type app-image ^
      --name ExampleDesktop ^
      --input build\input ^
      --main-jar example-desktop.jar ^
      --runtime-image build\runtime ^
      --dest build\package

`--runtime-image` lets you use an already tested/customized image. `jpackage` copies that runtime into the application image without calling `jlink` again.

### Testing Before Building Installers

Build `--type app-image` first:

1. Run the launcher inside the application image.
2. Confirm `bin/java --list-modules` displays required modules.
3. Test service providers, resources, locales, JNI, and config files.
4. Test on a clean machine/VM with no JDK installed.
5. Only after the image passes checks should you build EXE/MSI, DEB/RPM, or PKG/DMG.

Do not test only on the build machine, which may accidentally supply modules, DLLs, fonts, or config files outside the package.

## 8. Launchers, JVM Options, and Metadata

`jpackage` can generate dedicated launchers, pass default arguments, and configure JVM options:

- `--arguments`: default arguments passed to the main class.
- `--java-options`: options passed to the Java runtime, e.g., heap sizes or system properties.
- `--add-launcher`: creates additional launchers with separate properties files.
- `--icon`, `--description`, `--vendor`, `--app-version`, `--copyright`: application metadata and identity.
- `--file-associations`: registers file types opened by the application.
- `--win-menu`, `--win-shortcut`, `--linux-shortcut`: platform menu/shortcut integration.

Example:

    jpackage ^
      --type exe ^
      --name ExampleDesktop ^
      --input build\input ^
      --main-jar example-desktop.jar ^
      --java-options Xms256m ^
      --java-options Xmx2g ^
      --arguments "--profile desktop" ^
      --win-menu ^
      --win-shortcut ^
      --icon packaging\example.ico ^
      --app-version 2.4.0 ^
      --vendor "Example Company"

JVM options are baked into launcher config; users cannot pass arbitrary JVM options as ordinary application arguments. Therefore, include only values suitable across all target machines. Avoid writing credentials, tokens, or secrets into launcher properties.

## 9. Platform Requirements and Cross-Platform Limits

`jpackage` does not create installers for an OS different from the OS running the tool. Every native format must be built on its target platform:

| Build Platform | Formats | Notable Requirements |
|---|---|---|
| Linux | DEB, RPM | Red Hat requires `rpm-build`; Ubuntu requires `fakeroot` |
| macOS | PKG, app in DMG | Xcode command-line tools needed for `--mac-sign` and custom DMG icons |
| Windows | EXE, MSI | Requires WiX Toolset 3.0 or later per JDK 27 docs |

For multi-platform releases, create dedicated CI jobs for Windows, macOS, and each supported Linux family. Also separate CPU architectures: x64 and AArch64 need matching runtime/native libraries. Never take a Windows runtime image and package it into a DMG, or ship an x64 image for ARM without compatibility testing.

Beyond `jpackage` prerequisites, native runtimes depend on OS ABI, system libraries, C runtime, GPU/desktop stacks, or drivers. A package may build cleanly yet still fail on a clean machine if external native dependencies are missing.

## 10. Signing Applications and Installers

`jpackage` supports direct macOS signing via `--mac-sign`. JDK 27 does not provide an equivalent Authenticode signing flag for Windows or a Linux repository signing mechanism; those steps belong to the platform's release pipeline.

### macOS

For distribution outside the Mac App Store, Oracle directs using a `Developer ID Application` certificate for application bundles and `Developer ID Installer` for installer packages when needed. `jpackage --mac-sign` with `--mac-signing-key-user-name` and keychain/entitlement options can sign bundles.

Example:

    jpackage \
      --type dmg \
      --name ExampleDesktop \
      --input build/input \
      --main-jar example-desktop.jar \
      --mac-sign \
      --mac-signing-key-user-name "Example Team"

The illustrative command above must run on macOS with a valid identity/keychain and Xcode command-line tools. After signing, Developer ID distribution usually also requires notarization. Use Xcode's `notarytool` to submit, check status/logs, and `stapler` to attach the ticket to the artifact. `altool` was retired by Apple for notarization on November 1, 2023; do not use that legacy workflow.

### Windows

Build EXE/MSI with `jpackage`, then sign binaries/installers with Authenticode using Windows SDK SignTool or a managed signing service. Sign the executables/DLLs/installers users receive, apply a trusted timestamp, and verify signatures in the release pipeline.

Conceptual SignTool example:

    signtool sign /a /fd SHA256 /tr https://timestamp.example.com /td SHA256 ExampleDesktop.exe
    signtool verify /pa /v ExampleDesktop.exe

Never pass PFX passwords or private keys on command lines or in logs. Use certificate stores, HSMs, or managed signing services and protect key access. Sign launchers/installers after packaging completes; modifying files after signing invalidates the signature.

### Linux

`jpackage` produces DEB/RPM packages but does not sign repository metadata for distribution systems. Organizations typically sign packages/repository metadata in a separate release step using tools and keys appropriate for APT/YUM/DNF or a repository manager. Users must be able to verify package origin and integrity before installing.

Code signing and package/repository signing address two different layers. Clearly define which artifacts are signed, where signatures are verified, and how keys are rotated/revoked.

## 11. Native Runtime and System Dependencies

A runtime image includes JDK native libraries required for the Java runtime, but cannot replace all system libraries required by the application or JNI.

Specifically:

- Windows runtime images built by `jpackage` may include Microsoft runtime libraries bundled with the JDK. If the app needs another MS runtime version, the publisher must add/replace it as required.
- JNI libraries must match OS/CPU architecture and ABI.
- JavaFX, drivers, browser engines, codecs, or non-JDK native libraries must be managed separately.
- Desktop apps may need fonts, certificate stores, desktop integration, or graphics libraries supplied by the OS.
- Never copy native libraries from the build machine into a package without knowing their provenance, version, and license.

Testing on a clean image/VM reveals dependencies accidentally supplied by a developer workstation.

## 12. Testing Runtime Images and Installers

After building the image, inspect the module list:

    build\runtime\bin\java --list-modules

Test the launcher and runtime:

    build\package\ExampleDesktop\bin\ExampleDesktop.exe

Actual launcher paths differ across Windows, macOS, and Linux; check platform image layouts. For installed packages, test running from the default installation directory and from a path containing spaces.

Minimum test matrix:

| Category | Check |
|---|---|
| Runtime | Runs on a machine with no JDK installed; verify version and architecture |
| Module | `--list-modules` includes required modules; no missing optional modules |
| Service | `ServiceLoader` finds expected providers, especially with JDK 25+ |
| Resource | Configs, locales, fonts, templates, certificates, and data files resolve properly |
| Native | JNI/FFM loads cleanly on target OS/architecture |
| Launcher | JVM options, application arguments, working directory, and environment |
| Installer | Fresh install, upgrade, uninstall, shortcuts, file associations |
| Signing | Valid signatures, valid timestamps/notarization tickets |
| Update | Updates replace the old runtime cleanly and a rollback procedure exists |

## 13. Updating and Lifecycle of Custom Runtimes

Custom runtime images do not automatically update when a user updates a system JDK. Developers are responsible for building and distributing new runtime images whenever the JDK receives security updates or bug fixes. Oracle explicitly states that updating custom runtime images is the developer's responsibility.

Release workflow should:

1. Track security updates for the JDK vendor/feature release in use.
2. Update the build JDK image and re-run `jdeps`/`jlink`.
3. Rebuild the runtime image with the approved module/service closure.
4. Run regression, security, and native compatibility tests.
5. Rebuild installers, sign, and notarize artifacts if required by the platform.
6. Release the application/runtime update with clear versions and checksums.
7. Maintain a support policy and end-of-support dates for older runtime images.

Do not update only the application JAR and leave an old runtime image indefinitely. JDK security fixes do not appear automatically inside previously packaged images.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Adding only modules visible in source code | Dynamically loaded modules missing | Use `jdeps`, inventory reflection/ServiceLoader/JNI, and test runtime |
| Assuming `jlink` automatically bundles all app JARs | App JARs/resources missing from runtime image | Use `jpackage --input` or modular application module path |
| Forgetting `--bind-services` with JDK 25+ `jpackage` | Provider modules absent from runtime image | Pass `--bind-services` via `--jlink-options` or add provider modules explicitly |
| Assuming `--bind-services` scans all classpath plugins | Dynamic provider JARs are not linked | Bundle JARs in app input and configure classpath/service files |
| Using `--limit-modules` prematurely | Optional modules/services fail to resolve | Limit only after knowing the module graph and passing regression tests |
| Testing only on machines with a full JDK | User machines lack modules/native libraries | Test application image on a clean VM |
| Using a runtime image for the wrong OS/architecture | Fails to run or native loading fails | Build/test per platform and architecture |
| Using `--jlink-options --bind-services` while forgetting default options | Image may retain unwanted debug/docs/native commands | Pass all desired options explicitly |
| Using `--compress=2` from old guides | Warning/deprecation in JDK 27 | Use `--compress=zip-0` through `zip-9` |
| Signing before modifying the application image | Signature invalidated | Finalize image contents first, then sign and verify |
| Skipping runtime rebuilds on JDK security updates | App continues running a vulnerable runtime | Rebuild, retest, and release a new runtime image |

## 15. Recommended Implementation Workflow

1. Choose target OSes/CPU architectures, JDK vendor/feature release, and installer formats to support.
2. Determine whether the app is modular or classpath-based; list JARs, modules, service providers, plugins, resources, and native libraries.
3. Use `jdeps --print-module-deps` as a baseline; review dynamic dependencies missed by the tool.
4. Define root modules with `--add-modules`; decide whether `--bind-services` is required.
5. Build the runtime image with `jlink` or let `jpackage` invoke `jlink`.
6. Inspect `--list-modules`, service bindings, locales, native libraries, and resources.
7. Build `app-image` and run on a clean machine without a JDK installed.
8. Build native installers on runners matching each OS.
9. Sign packages with platform mechanisms; notarize macOS when distributing with Developer ID.
10. Verify signatures, install/upgrade/uninstall flows, and publish checksums.
11. Schedule runtime image rebuilds whenever JDK security updates are released.

## 16. Current Status of Tools and Mechanisms

| Component | Status in JDK 27 |
|---|---|
| `jlink` | Stable JDK tool for creating custom runtime images from modules |
| `jdeps --print-module-deps` | Stable JDK tool for generating module dependency lists for `jlink` |
| `jpackage` | Stable JDK tool for creating application images and native installers |
| `jlink --bind-services` | Stable option for linking service provider modules and dependencies |
| Default `jpackage` service binding | No longer added by default since JDK 25; must be requested explicitly if needed |
| `--compress=zip-0` to `zip-9` | Current option syntax |
| `--compress=0`, `--compress=1`, `--compress=2` | Legacy values deprecated; do not use in new configs |
| `jpackage --mac-sign` | Supports signing bundles on macOS |
| Windows Authenticode / Linux repository signing | Performed with platform signing tools/workflows outside `jpackage` signing options |

## 17. References

1. [Oracle JDK 27 — The jlink Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html) — module path, module closure, `--add-modules`, `--bind-services`, plugins, and compression.
2. [Oracle JDK 27 — The jdeps Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — `--recursive`, `--print-module-deps`, and module dependency analysis.
3. [Oracle JDK 27 — The jpackage Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html) — package types, runtime images, launchers, signing, and platform-specific options.
4. [Oracle JDK 27 — Packaging Tool User's Guide](https://docs.oracle.com/en/java/javase/27/jpackage/packaging-tool-user-guide.pdf) — packaging prerequisites, module runtimes, JDK 25 service binding change, macOS signing, and image layout.
5. [Microsoft Learn — SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool) — signing, verifying, and timestamping Windows executables/installers.
6. [Microsoft Learn — Use SignTool to Sign a File](https://learn.microsoft.com/en-us/windows/win32/seccrypto/using-signtool-to-sign-a-file) — Authenticode sign and verify examples.
7. [Apple Developer — Notarizing macOS Software Before Distribution](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution/) — Developer ID, hardened runtime, timestamping, and notarization.
8. [Apple Developer — Customizing the Notarization Workflow](https://developer.apple.com/documentation/security/customizing-the-notarization-workflow) — `notarytool`, upload, ticket, and staple.
