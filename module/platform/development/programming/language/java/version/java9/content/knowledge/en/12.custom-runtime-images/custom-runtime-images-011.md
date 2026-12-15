# Testing a Runtime Image in an Environment Without a Full JDK Installed

`jlink` builds a custom runtime image from JDK modules and required application modules. The deployment machine can run the application using the Java launcher inside the image without needing a full JDK installed—no `javac`, `jlink`, or `jdeps` is required on that machine. A full JDK is only needed during the image build phase.

To prove the image is independent of the JDK installed on the build machine, package the image, extract it into a deployment directory, and test running it with `PATH` pointing solely to the image's `bin`. Then confirm development tools are not found and the application still runs. Finally, repeat the test on a clean VM/container with the same operating system and architecture as the target machine.

## 1. What Does a Runtime Image Contain?

A runtime image created by `jlink` includes the Java launcher, selected runtime modules, and required configuration/library files. It does not contain the full set of development tools such as the compiler and linker.

| Component | Role | Present in Minimal Runtime Image? |
| --- | --- | --- |
| `bin/java` | Launches Java applications. | Yes. |
| `lib/modules` | Linked runtime modules. | Yes. |
| `conf` | Runtime configuration, e.g., security and logging. | Yes, when needed by modules/runtime. |
| `javac` | Compiles Java source code. | No. |
| `jlink` | Builds runtime images. | No. |
| `jdeps` | Analyzes dependencies. | No. |
| `jar` | Creates and inspects JARs. | No. |

The target machine only needs the appropriate runtime image and required application resources. Do not assume an image can be used to compile, debug, or package applications like a JDK.

## 2. Prerequisites Before Using `jlink`

`jlink` links explicit modules. Applications and libraries to be included in the image must have proper module descriptors; automatic modules and classpath-only JARs cannot be linked directly as modules inside an image. For unmodularized dependencies, resolve packaging boundaries before creating the image, or keep them outside the image and design an appropriate launch strategy.

Determine beforehand:

- The application's root module, e.g., `com.example.imagecheck`.
- Modules directly required by the application and transitive dependencies.
- Providers to be discovered via `ServiceLoader`. If service providers in the module graph must be linked, consider `jlink --bind-services`.
- Target Java version. The runtime image is built from the modules of the JDK running `jlink`; `javac --release 17` only sets bytecode compatibility and does not turn an image created by JDK 24 into a Java 17 runtime.
- Target operating system and CPU architecture. Runtime images contain platform-specific binaries/native libraries; build and test a separate image for each supported platform.

## 3. Creating a Sample Modular Application

This example creates a small application using `java.net.http`. The program initializes `HttpClient` and prints the runtime version along with module names. No network requests are sent, so test output does not depend on external endpoints.

Project structure:

```text
src/
└── com.example.imagecheck/
    ├── module-info.java
    └── com/example/imagecheck/
        └── Main.java
```

**`src/com.example.imagecheck/module-info.java`**

```java
module com.example.imagecheck {
    requires java.net.http;
}
```

**`src/com.example.imagecheck/com/example/imagecheck/Main.java`**

```java
package com.example.imagecheck;

import java.net.http.HttpClient;

public class Main {
    public static void main(String[] args) {
        HttpClient.newHttpClient();
        System.out.println("Runtime feature: " + Runtime.version().feature());
        System.out.println("HTTP module: " + HttpClient.class.getModule().getName());
        System.out.println("Application module: " + Main.class.getModule().getName());
    }
}
```

Compile using the JDK installed on the build machine:

```powershell
javac --release 17 --module-source-path src -d out -m com.example.imagecheck
New-Item -ItemType Directory -Force app-mods | Out-Null
jar --create --file app-mods/com.example.imagecheck.jar -C out/com.example.imagecheck .
```

Verify the JAR is an explicit module:

```powershell
jar --describe-module --file app-mods/com.example.imagecheck.jar
```

The output should display module `com.example.imagecheck` and dependency `java.net.http`. If the JAR lacks a module descriptor, resolve that before proceeding to `jlink`.

## 4. Creating the Runtime Image with `jlink`

Locate the JDK directory containing `javac`, then use that exact JDK's `jmods` directory as the module source:

```powershell
$jdkBin = Split-Path (Get-Command javac -CommandType Application).Source -Parent
$javaHome = Split-Path $jdkBin -Parent
jlink --module-path "$javaHome\jmods;app-mods" --add-modules com.example.imagecheck --launcher imagecheck=com.example.imagecheck/com.example.imagecheck.Main --strip-debug --no-header-files --no-man-pages --compress=zip-6 --output runtime-image
```

Option meanings:

- `--module-path`: where to find JDK modules and application modules.
- `--add-modules`: selects the root module; `jlink` automatically pulls required dependencies into the image.
- `--launcher`: creates an application launch command inside the image's `bin` directory.
- `--strip-debug`: strips debug information from the runtime image.
- `--no-header-files` and `--no-man-pages`: excludes native headers and manual pages unnecessary on the runtime machine.
- `--compress=zip-6`: compresses resources at level `zip-6`; this is also the current default of the compression plugin.
- `--output`: target directory containing the runtime image.

Do not use legacy numeric values `--compress=0`, `--compress=1`, or `--compress=2`; current JDKs mark them deprecated. `zip-0` through `zip-9` are the current value forms.

Verify the newly created image:

```powershell
Test-Path runtime-image/bin/java.exe
Test-Path runtime-image/bin/javac.exe
Test-Path runtime-image/bin/jlink.exe
Test-Path runtime-image/bin/jdeps.exe
```

On Windows, the expected results are `True`, `False`, `False`, `False` respectively. Executable names differ on Linux/macOS; on those platforms check `bin/java`, `bin/javac`, `bin/jlink`, and `bin/jdeps`.

## 5. Testing Directly Inside the Runtime Image

Run the application using the Java launcher inside the image:

```powershell
.\runtime-image\bin\java.exe -m com.example.imagecheck/com.example.imagecheck.Main
```

With an image built using JDK 24, STDOUT:

```text
Runtime feature: 24
HTTP module: java.net.http
Application module: com.example.imagecheck
```

The number `24` is the feature version of the JDK used to build the image in this example. If built with a different JDK, the first line reflects that runtime image.

Inspect linked modules:

```powershell
.\runtime-image\bin\java.exe --list-modules
.\runtime-image\bin\java.exe --describe-module com.example.imagecheck
```

The list must contain `com.example.imagecheck`, `java.base`, and `java.net.http`. If a required module is absent from the image, review `requires`, the module path, and the `--add-modules` list before release.

## 6. Packaging the Image for Transfer to a Deployment Machine

A runtime image is a structured directory. When distributing, preserve that entire structure; do not copy `java.exe` alone, because the launcher requires the accompanying libraries and modules.

Example creating a ZIP and extracting into a deployment directory:

```powershell
New-Item -ItemType Directory -Force dist, deploy | Out-Null
Compress-Archive -Path runtime-image\* -DestinationPath dist\imagecheck-runtime.zip -Force
Expand-Archive -LiteralPath dist\imagecheck-runtime.zip -DestinationPath deploy\imagecheck-runtime -Force
```

In real products, you can place configuration files, data, log directories, or service scripts alongside the runtime image. Keep configuration paths and permissions per deployment conventions; do not write operational data inside the runtime image directory if the image is replaced on each release.

## 7. Simulating a Machine Without a Full JDK on Windows

Set `PATH` exclusively to the image's `bin` and the Windows system directory. Temporarily remove `JAVA_HOME` to ensure the process does not rely on the JDK installed on the build machine:

```powershell
$runtimeBin = (Resolve-Path .\deploy\imagecheck-runtime\bin).Path
$oldPath = $env:PATH
$oldJavaHome = $env:JAVA_HOME
$system32 = Join-Path $env:SystemRoot 'System32'
try {
    $env:PATH = "$runtimeBin;$system32"
    Remove-Item Env:JAVA_HOME -ErrorAction SilentlyContinue

    $javaCommand = Get-Command java -CommandType Application -ErrorAction Stop
    if ($javaCommand.Source -ne (Join-Path $runtimeBin 'java.exe')) {
        throw 'Java launcher is not coming from the deployed image.'
    }

    foreach ($tool in @('javac', 'jlink', 'jdeps', 'jar')) {
        if (Get-Command $tool -CommandType Application -ErrorAction SilentlyContinue) {
            throw "$tool unexpectedly exists on the isolated PATH."
        }
    }

    java -m com.example.imagecheck/com.example.imagecheck.Main
    if ($LASTEXITCODE -ne 0) {
        throw 'Application failed with the custom runtime image.'
    }
}
finally {
    $env:PATH = $oldPath
    if ($null -eq $oldJavaHome) {
        Remove-Item Env:JAVA_HOME -ErrorAction SilentlyContinue
    } else {
        $env:JAVA_HOME = $oldJavaHome
    }
}
```

During this test run:

1. `Get-Command java` must point to `deploy\imagecheck-runtime\bin\java.exe`.
2. `javac`, `jlink`, `jdeps`, and `jar` must not be found on the isolated `PATH`.
3. The `java -m ...` command must still run and print all three output lines.
4. After the test, `PATH` and `JAVA_HOME` in the shell are restored.

This is a useful test to catch applications accidentally invoking `java` or tools from the JDK installed on the build machine. For final acceptance, still copy the ZIP to a clean VM/container with no JDK installed, extract it, and run the same smoke test; isolating `PATH` on the build machine does not fully replace a clean environment.

## 8. Actual Testing on the Target Machine

On a VM/container or machine without a full JDK installed, check in order:

1. **Platform:** confirm OS, CPU architecture, and that the runtime image was built for the right platform.
2. **Startup:** run the launcher generated by `--launcher` or invoke `bin/java -m module/main-class` directly.
3. **Modules:** use `java --list-modules` and `java --describe-module` to confirm application modules and dependencies are present.
4. **Application:** run smoke tests, followed by critical business workflows.
5. **External resources:** verify configuration files, certificates, timezone data, fonts, native libraries, log write permissions, and environment variables.
6. **Networking and data:** if the application connects to databases or HTTP endpoints, test DNS, TLS, firewalls, credentials, and real connections in the target environment.
7. **Operations:** verify logging, shutdown, restart, service manager integration, and image update procedures.

An image can run on a machine without a JDK installed, yet it still requires any native or OS libraries the application depends on. `jlink` does not automatically bundle every application native library, external driver, service configuration, or business data file.

## 9. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `jlink` reports automatic module or invalid module | Dependency is not yet an explicit module or module path lacks matching JMOD/JAR | Modularize the dependency and inspect with `jar --describe-module`. |
| Image builds successfully yet app fails to start | Missing module, resource, or provider needed at runtime | Check `requires`, `uses`/`provides`; consider `--bind-services` when using service binding. |
| Runs on build machine, fails on target machine | Build machine has JDK or native libraries outside the image that target lacks | Test in a clean VM/container, isolate `PATH`, and add required native dependencies. |
| `UnsatisfiedLinkError` | Missing native library, wrong architecture, or library absent from OS library path | Package the right native binary and check OS/CPU/library path. |
| Runtime image reports unsuitable Java version | Image was built from a JDK different from the target version | Use `jlink` from the exact target JDK; `--release` at compile time does not change the runtime image version. |
| App cannot find configuration files | Paths resolved relative to an unexpected working directory | Use explicit config directories, documented arguments, or environment variables. |

## 10. Release Checklist

- [ ] Build the application and dependencies into required explicit modules.
- [ ] Use the proper JDK/JMODs for the target runtime version.
- [ ] Create the image with `jlink` using clear root modules and launcher.
- [ ] Verify `bin/java` is present and development tools are absent in the minimal image.
- [ ] Run smoke tests using the Java launcher inside the image itself.
- [ ] Package the entire image directory and test the ZIP after extraction.
- [ ] Test with an isolated `PATH` without JDK/`JAVA_HOME`.
- [ ] Test on a clean VM/container matching the deployment OS and architecture.
- [ ] Verify native libraries, configuration, certificates, permissions, logs, and external connections.

`jlink` enables distributing just enough runtime to run an application without requiring a full JDK on the target machine. Testing the packaged image, running with a `PATH` devoid of compilers/linkers, and validating in a clean environment helps uncover unintended build-machine dependencies early.
