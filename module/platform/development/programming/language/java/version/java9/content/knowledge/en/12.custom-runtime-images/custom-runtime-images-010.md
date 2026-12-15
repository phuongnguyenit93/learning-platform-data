# Updating Patches and Rebuilding Images When the JDK Changes

A runtime image created with **jlink** contains the selected JDK modules along with launchers, native libraries, and configuration required to run an application. When the JDK receives security updates or bug fixes, an old runtime image does not automatically receive those patches. You must use the updated JDK to build a new image, test the new image, and deploy it as a new runtime version.

This workflow applies both to JDK updates within the same release line and when upgrading to a new feature release. The critical point is that **jlink must take both the tool and the input modules from the same target JDK**. Record the JDK version, input modules, link options, and test results so released images can be reproduced and traced.

This lesson uses Java 17 or later syntax. Examples were compiled and linked on Zulu OpenJDK 24.0.2; this is the command verification environment, not a recommendation for choosing a deployment JDK version. In production, use a JDK version still supported by its vendor and approved by your organization.

## 1. What Does a Runtime Image Contain?

**jlink** is the JDK tool used to link a set of named modules into a custom runtime image. The image contains only the modules required by the application and related runtime components included by the tool.

A typical image has the following structure:

~~~text
runtime-image/
  bin/
    java
    app
  conf/
  include/
  legal/
  lib/
    modules
    security/
  release
~~~

Launcher filenames and some directories may vary by operating system. An image typically contains:

- The **java** runtime launcher and application launchers if declared with **--launcher**.
- Resolved and linked modules, stored in the runtime module image.
- Native libraries and supporting components required by the selected modules.
- Runtime configuration, version metadata, and corresponding licenses.

A runtime image is not a full copy of the JDK. It usually does not include **javac**, **jlink**, **jdeps**, source code, or full development tooling. Keep the JDK used for building images in a separate build environment.

## 2. Why Must You Build a New Image When the JDK Is Patched?

JDK updates can fix bugs in core modules, security libraries, TLS, certificate handlers, parsers, timezone data, native libraries, or other runtime components. If the application is running on an old image, those changes do not appear automatically just because the build machine's JDK was updated.

Example:

~~~text
JDK 24.0.1
    |
    v
runtime-image-24.0.1
    |
    |  JDK receives security update
    v
JDK 24.0.2
    |
    v
jlink + application modules
    |
    v
runtime-image-24.0.2
~~~

The proper update workflow is to use **jlink and jmods from the patched JDK** to re-link the image. Do not replace individual files in an old image with files copied from a new JDK, because modules, native libraries, configuration, and runtime data must remain synchronized to the same release.

A previously linked image is also not a valid input for `jlink` to update incrementally. The tool links from input modules/JMODs; modern JDK help documentation explicitly notes that linking from a runtime image is not supported. Therefore, retain the application modules and build configuration to generate a fresh image on every update.

## 3. Distinguishing JDK Updates from Application Updates

These two changes can occur simultaneously yet must be tracked separately:

| Change | Input to Update | Action Required |
|---|---|---|
| JDK receives security/correction update | Patched JDK, especially the **jmods** directory | Re-run `jlink` to build a new runtime image |
| Application source code changes | Built application modules/JARs | Recompile the application and build a new image if the image packages application modules |
| Application dependencies change | Modular JARs or module dependencies | Re-analyze required modules and re-link |
| JDK feature release upgrade | New JDK, APIs/module graph, and corresponding `jlink` options | Rebuild, review compatibility, and run broader tests |

An application compiled with **--release 17** can still run on a JDK 24 or compatible newer runtime image. However, **--release 17 does not turn an image created by JDK 24's jlink into a Java 17 runtime**. The runtime version of the image is determined by the JDK providing the input modules to `jlink`.

If the product must run on Java 17, use a supported JDK 17 to build a Java 17 image. Do not mix the `jlink` tool from one feature release with the `jmods` directory from another feature release.

## 4. Managing the Input JDK for Builds

Before building, verify the exact JDK being used:

~~~bash
export JDK_HOME=/opt/jdk-supported-update

"$JDK_HOME/bin/java" --version
"$JDK_HOME/bin/javac" --version
"$JDK_HOME/bin/jlink" --version
cat "$JDK_HOME/release"
~~~

Verify the following details:

- JDK vendor and update/build version.
- Feature release and operating system architecture.
- Versions of **java**, **javac**, and **jlink** come from the same installation.
- The **$JDK_HOME/jmods** directory exists and contains **java.base.jmod**.
- The JDK package checksum or signature has been verified per the vendor's release process.

On Windows PowerShell, you can run the corresponding checks:

~~~powershell
$JDK_HOME = "C:\Java\jdk-supported-update"

& "$JDK_HOME\bin\java.exe" --version
& "$JDK_HOME\bin\javac.exe" --version
& "$JDK_HOME\bin\jlink.exe" --version
Get-Content "$JDK_HOME\release"
Test-Path "$JDK_HOME\jmods\java.base.jmod"
~~~

Do not take **jlink.exe** from an old JDK and point it to **jmods** of a new JDK. Always invoke the tool directly from the JDK being used to create the image.

## 5. Identifying Modules to Package

Before linking the image, you must know which modules the application needs. For a modular application, declare direct dependencies in **module-info.java**. Example:

~~~java
module com.example.app {
    requires java.sql;
}
~~~

You can use **jdeps --print-module-deps** to inspect module dependencies detected from bytecode:

~~~bash
"$JDK_HOME/bin/jdeps" --print-module-deps \
    --module-path mods \
    --module com.example.app
~~~

For the example below, the output on JDK 24.0.2 is:

~~~text
java.base,java.sql
~~~

This result assists in checking the module graph, though it does not replace reviewing runtime configuration. Some modules may be used via reflection, service loading, plugins, or configuration and thus do not appear as direct bytecode dependencies.

If the application uses service providers, check the modules providing those services. Depending on requirements, **jlink --bind-services** can link provider modules found on the module path along with their dependencies. This option can increase image size; enable it only when the application needs those providers.

Non-modular libraries placed on the classpath do not automatically become part of the module set linked by `jlink`. Package and configure those classpath libraries according to your application's deployment strategy, or migrate dependencies to proper modules when architecture permits.

## 6. Complete Example: Creating a Runtime Image for a Modular Application

This example uses the **com.example.app** module depending on **java.sql**. The application prints the runtime version and the count of registered JDBC drivers. No driver provider is added in the example, so the count is 0.

Structure:

~~~text
project/
  src/
    com.example.app/
      module-info.java
      com/example/app/Main.java
  mods/
~~~

**File `src/com.example.app/module-info.java`:**

~~~java
module com.example.app {
    requires java.sql;
}
~~~

**File `src/com.example.app/com/example/app/Main.java`:**

~~~java
package com.example.app;

import java.sql.DriverManager;

public final class Main {
    public static void main(String[] args) {
        System.out.println("Runtime: " + Runtime.version());
        System.out.println("JDBC drivers: " + DriverManager.drivers().count());
    }
}
~~~

Compile the module with the chosen JDK:

~~~bash
"$JDK_HOME/bin/javac" --release 17 \
    --module-source-path src \
    -d mods \
    -m com.example.app
~~~

Inspect dependencies:

~~~bash
"$JDK_HOME/bin/jdeps" --print-module-deps \
    --module-path mods \
    --module com.example.app
~~~

Link the runtime image into a new output directory:

~~~bash
"$JDK_HOME/bin/jlink" \
    --module-path "$JDK_HOME/jmods:mods" \
    --add-modules com.example.app \
    --launcher app=com.example.app/com.example.app.Main \
    --strip-debug \
    --no-header-files \
    --no-man-pages \
    --output runtime-image
~~~

On Windows, the separator between paths in **--module-path** is a semicolon (**;**) instead of a colon (**:**). Single-line PowerShell example:

~~~powershell
& "$JDK_HOME\bin\jlink.exe" --module-path "$JDK_HOME\jmods;mods" --add-modules com.example.app --launcher app=com.example.app/com.example.app.Main --strip-debug --no-header-files --no-man-pages --output runtime-image
~~~

Run using the newly created launcher:

~~~bash
./runtime-image/bin/app
./runtime-image/bin/java --version
./runtime-image/bin/java --list-modules
~~~

Output on the JDK 24.0.2 verification environment:

~~~text
Runtime: 24.0.2+12
JDBC drivers: 0
~~~

On Windows, the corresponding launcher is created at **runtime-image\bin\app.bat** and the runtime launcher is **runtime-image\bin\java.exe**.

## 7. Workflow for Rebuilding an Image After a JDK Patch

Suppose the current image was built with **JDK_HOME_OLD**. The vendor releases a new JDK update and the organization approves **JDK_HOME_NEW**.

Follow these steps:

1. Obtain the new JDK from the approved vendor and verify checksums/signatures.
2. Confirm the version, vendor, build number, architecture, and **jmods** directory of the new JDK.
3. Retain the application modules, modular dependencies, `jlink` configuration, and metadata from the old image.
4. Rebuild the application if source code or dependencies changed; if only the JDK was patched, still build a new image from the new JDK's input modules.
5. Run **jdeps** and review required modules.
6. Invoke **jlink** from the new JDK, using **jmods** from that exact new JDK, and write to a new image directory.
7. Verify the runtime version in the new image, module list, launcher, and application behavior.
8. Run regression, integration, security/TLS, and product-specific tests.
9. Release the new image with its own tag/version. Keep the previous image for the defined rollback window.

Example rebuild commands on Linux/macOS:

~~~bash
export NEW_JDK_HOME=/opt/jdk-supported-update-new

"$NEW_JDK_HOME/bin/java" --version
"$NEW_JDK_HOME/bin/jlink" --version
test -f "$NEW_JDK_HOME/jmods/java.base.jmod"

"$NEW_JDK_HOME/bin/jlink" \
    --module-path "$NEW_JDK_HOME/jmods:mods" \
    --add-modules com.example.app \
    --launcher app=com.example.app/com.example.app.Main \
    --strip-debug \
    --no-header-files \
    --no-man-pages \
    --output runtime-image-new

./runtime-image-new/bin/java --version
./runtime-image-new/bin/app
~~~

The example above intentionally creates **runtime-image-new**. Do not overwrite an image currently serving production. The output path of each new build should be a new/non-existent directory; to rebuild, use a fresh output path after archiving the old artifact per workflow.

If the JDK changes feature releases, do not check only the patch. Review APIs, module graphs, `jlink` plugin options, default behaviors, native dependencies, and compatibility tests. Even for an update release within the same feature line, still run full security checks and product smoke tests.

## 8. Choosing `jlink` Options Intentionally

Some commonly useful options:

| Option | Meaning | Notes |
|---|---|---|
| **--module-path** | Where to find input JMODs/modules | Includes target JDK **jmods** and application modules |
| **--add-modules** | Selects root modules to link | Required dependencies are resolved via the module graph |
| **--launcher** | Creates a named launcher for module/main class | Allows operators to run the app with a stable command |
| **--bind-services** | Links service provider modules and their dependencies | Enable only when providers found on the module path are needed |
| **--strip-debug** | Strips debug information | Can reduce size; keep separate symbols/debug artifacts if needed |
| **--no-header-files** | Excludes header files from the image | Suitable for runtimes not needing development headers |
| **--no-man-pages** | Excludes man pages from the image | Suitable for deployment runtimes |

You can inspect options and plugins supported by the exact JDK used for building:

~~~bash
"$JDK_HOME/bin/jlink" --help
"$JDK_HOME/bin/jlink" --list-plugins
~~~

Do not blindly copy options from legacy pipelines. Plugin syntax can change or be deprecated across JDKs. For example, JDK 24.0.2 marked numeric compression values **0**, **1**, **2** as deprecated; current compression plugin syntax uses **zip-0** through **zip-9**. If compression tuning is unnecessary, keeping the default is simpler.

## 9. Verifying the New Image Before Deployment

`jlink` exiting with code 0 only confirms linking finished. Before release, verify that the image genuinely uses the right JDK and runs the application.

Basic checks:

~~~bash
runtime-image-new/bin/java --version
runtime-image-new/bin/java --list-modules
runtime-image-new/bin/app
cat runtime-image-new/release
~~~

Additional checks:

- Runtime version and vendor match the selected new JDK.
- Mandatory application modules are present in the image.
- The application launcher works from the expected deployment directory.
- Configuration files, truststores, certificates, and required resources are supplied properly.
- TLS, JDBC, DNS, timezone, locale, and native integrations behave as required by the application.
- Service providers are discovered if the application relies on **ServiceLoader** or SPI.
- External classpath dependencies outside the image are packaged and located properly.
- Tested on the same OS/architecture as the deployment environment.

A runtime image contains launchers and native libraries tailored to the build platform. Therefore, build separate artifacts for each supported deployment OS and architecture. Do not assume a Windows image can run on Linux or vice versa.

## 10. Safe Deployment and Rollback

Once the new image passes testing, deploy it as a separately versioned artifact:

~~~text
releases/
  runtime-image-old/
  runtime-image-new/
current -> runtime-image-new
~~~

In environments supporting symlink switching or deployment pointer updates, switch to the new image after verification. On Windows or container systems, use the platform's equivalent release/version-switching mechanism.

Keep the previous image until the rollback window expires. If smoke tests or post-deployment monitoring detect failures, switch the deployment back to the archived old artifact. Do not edit files inside a running image to attempt hot patching; replacing runtime files arbitrarily can leave modules and native libraries out of sync.

For containers, update the base/build stage containing the patched JDK, rebuild the runtime image, build a new container image, and publish an immutable tag. Only update moving tags in a container registry after the artifact passes tests and can be traced to its exact digest.

## 11. Common Errors When Updating Runtime Images

| Symptom | Possible Cause | Resolution |
|---|---|---|
| **jlink** reports module not found | Application module or dependency missing from module path | Check **jmods** path, **mods** directory, and module name |
| Image still reports old JDK version | Accidentally used **jlink** or **jmods** from old JDK | Check tool path and input modules with **--version** |
| New build runs but lacks service provider | Provider module missing from module path or unbound | Add provider module; consider **--bind-services** and test SPI |
| App cannot find classpath libraries | Non-modular JARs are not automatically packaged into module image | Package dependencies separately and configure launcher classpath |
| New image lacks dynamically loaded module | Reflection/plugin dependency absent from static analysis | Add required root module and test dynamic loading flows |
| `jlink` rejects output directory | Output path already exists or contains old data | Choose a new output directory for each build |
| Image runs on build machine, fails in production | Different OS/architecture, config, file permissions, or native dependencies | Build/test on the matching deployment platform |
| Legacy `jlink` option no longer supported | Plugin option deprecated or changed between JDKs | Check **jlink --help** and **--list-plugins** of target JDK |
| JDK upgrade alters TLS or certificates | Security providers, truststore, or default algorithms changed | Review security configuration and run TLS integration tests |
| Cannot update old image using `jlink` | `jlink` links from input JMODs/modules, not existing runtime images | Use the new JDK and input modules to build a fresh image |

## 12. Checklist Before Releasing an Updated Image

- [ ] New JDK release, vendor, update/build, and target architecture are identified.
- [ ] JDK package checksum/signature has been verified.
- [ ] **java**, **javac**, **jlink**, and **jmods** come from the exact same target JDK.
- [ ] Module graph and dependencies were checked with **jdeps**.
- [ ] Service providers, reflection, plugins, and classpath dependencies were reviewed.
- [ ] New image was built into a separate output path.
- [ ] **java --version**, **java --list-modules**, and **release** file inside the image were verified.
- [ ] Launcher and application configuration work on the deployment OS/architecture.
- [ ] Regression, integration, security/TLS, and smoke tests passed.
- [ ] Build options, JDK version, dependency checksums, and artifact digests are recorded.
- [ ] Previous image is retained for rollback.
- [ ] Deployment pointer/container tag is switched only after the new image is approved.

## 13. References

- [Java SE 25 — jlink tool reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html)
- [Java SE 25 — jdeps tool reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html)
- [JEP 282 — jlink: The Java Linker](https://openjdk.org/jeps/282)
- [JEP 220 — Modular Run-Time Images](https://openjdk.org/jeps/220)
- [Java SE 25 — java launcher reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
