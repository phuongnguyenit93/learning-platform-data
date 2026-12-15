# Choosing Optimization Plugins for the Active JDK

## 1. Understanding Plugins Correctly When Building a Custom Runtime

In the context of creating a custom runtime with JPMS, the plugins discussed here are **plugins of the jlink tool**. `jlink` assembles required modules into a runtime image that can be deployed alongside an application. Plugins participate in processing the image's contents, such as stripping debug information, compressing resources, removing headers or man pages, and ordering resources.

`jlink` plugins are provided by the JDK running the tool. The available list and options can vary across JDK versions or JDK distributions. Therefore, do not copy a plugin list from another JDK's documentation and assume every option is present.

Three groups must be distinguished:

- **jlink options** control the image creation process, such as **--module-path**, **--add-modules**, **--bind-services**, and **--output**.
- **jlink plugins** process or transform the image's contents, such as **--strip-debug**, **--compress**, or **--include-locales** if provided by the current JDK.
- **Maven/Gradle plugins** are build tool extensions. They may invoke `jlink` or prepare artifacts, but they are not built-in `jlink` plugins.

This lesson focuses on `jlink` plugins because the goal is selecting an appropriate configuration when building a custom runtime. The key principle is to choose based on the list provided by the exact target JDK, deployment objectives, and benchmark measurements.

## 2. Checking the JDK and Available Plugins

Before choosing plugins, verify the exact JDK the build is using:

~~~bash
java --version
jlink --version
jlink --list-plugins
~~~

- **java --version** shows the Java version of the `java` command found on `PATH`.
- **jlink --version** shows the version of the `jlink` tool.
- **jlink --list-plugins** lists the plugins along with their syntax and descriptions supported by the current `jlink` tool.

When `java` and `jlink` point to two different JDKs, verification results can be misleading. In CI or release scripts, invoke the tools using absolute paths from the same JDK directory, for example:

~~~bash
"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/jlink" --version
"$JAVA_HOME/bin/jlink" --list-plugins
~~~

On Windows PowerShell:

~~~powershell
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\jlink.exe" --version
& "$env:JAVA_HOME\bin\jlink.exe" --list-plugins
~~~

The output of **--list-plugins** is the direct source of truth for the active JDK. Read the syntax, valid values, and description of each plugin. If a plugin you need does not appear in the list, check the JDK, vendor, and version before designing an alternative configuration.

## 3. Selecting Plugins by Deployment Goal

There is no single optimal plugin set for every application. Start from the requirements of the runtime image:

| Goal | Plugin or Option to Consider | Trade-Offs to Evaluate |
|---|---|---|
| Reduce image size | **--compress** | Reduces storage footprint; measure startup time and resource loading. |
| Strip debug information | **--strip-debug** | Leaner image; debugging and stack trace analysis may contain less detail. |
| Exclude C/C++ headers | **--no-header-files** | Suitable for deployment runtimes; unsuitable for images used as an SDK to compile native code. |
| Exclude man pages | **--no-man-pages** | Reduces image contents; unsuitable for environments needing local man pages. |
| Keep only selected locales | **--include-locales** | Reduces locale data; must retain all locales the application actually supports. |
| Order resources | **--order-resources** | Can improve locality in some cases; measure on the actual application. |
| Generate CDS archive | **--generate-cds-archive**, if listed | Can improve startup time; verify usage conditions and archive creation cost. |
| Retain ServiceLoader providers | **--bind-services** | This is an image creation option, not a compression plugin; can make the image include additional provider modules. |

Prioritize functional requirements and real size targets. Do not enable every plugin simply because it is listed. A smaller runtime image that lacks locales, providers, or resources needed by the application is not an optimal result.

## 4. Common jlink Plugins

The actual list must be taken from **jlink --list-plugins** on the target JDK. The plugins below are common choices across many modern JDKs; exact syntax and capabilities should still be verified against the output of the tool in use.

### 4.1. Compressing Resources with `--compress`

The **--compress** plugin controls how contents inside the runtime image are compressed. Common levels:

- **0**: no compression.
- **1**: constant string sharing as supported by jlink.
- **2**: ZIP-based resource compression.

Example:

~~~bash
jlink --compress=2 --module-path mods --add-modules com.acme.hello --output runtime
~~~

Higher compression levels can make the image smaller but incur CPU overhead when the runtime reads or decompresses data. Measure image size, startup time, and the application's resource loading behavior. Do not choose a compression level based solely on output file size.

### 4.2. Stripping Debug Information with `--strip-debug`

The **--strip-debug** plugin strips debug information from classes placed into the runtime image:

~~~bash
jlink --strip-debug --module-path mods --add-modules com.acme.hello --output runtime
~~~

This option suits deployment runtimes when keeping full debug metadata is unnecessary. If the system requires production error analysis with source line info or debug metadata, evaluate the impact before enabling it.

You can maintain one image for diagnostics and one optimized image for deployment if operational processes require two different targets.

### 4.3. Excluding Headers and Man Pages

Two plugins commonly used when creating a runtime image solely to run an application:

~~~bash
jlink --no-header-files --no-man-pages --module-path mods --add-modules com.acme.hello --output runtime
~~~

- **--no-header-files** omits native headers.
- **--no-man-pages** omits man pages.

These options generally make sense for Java application deployment images. Do not enable them if the image is also used as a native development environment or requires local man pages.

### 4.4. Limiting Locales with `--include-locales`

Some applications only require a defined set of locales. The **--include-locales** plugin allows limiting the locale data included in the image. This plugin relates to the **jdk.localedata** module; verify that both the module and the plugin exist in the active JDK.

Illustrative example:

~~~bash
jlink --add-modules com.acme.hello,jdk.localedata --include-locales=en,vi --module-path mods --output runtime
~~~

Keep only locales that have been tested against product requirements. If users can select other locales, a stripped image may cause date, number, currency formatting, or localized messages not to behave as expected.

### 4.5. Ordering Resources with `--order-resources`

The **--order-resources** plugin lets you specify the ordering of resources inside the image. It can be useful when prioritizing resources accessed early.

~~~bash
jlink --order-resources='**/module-info.class' --module-path mods --add-modules com.acme.hello --output runtime
~~~

The pattern above only illustrates passing a pattern; useful ordering depends on how the application loads classes and resources. Do not treat resource ordering as a guaranteed performance improvement. Measure with a representative workload before and after enabling the plugin.

### 4.6. Generating a CDS Archive If Supported by the JDK

Some JDK distributions provide the **--generate-cds-archive** plugin to generate a Class Data Sharing archive during runtime image creation.

CDS can reduce class initialization work on subsequent runs in suitable environments. However, the plugin and usage conditions depend on the JDK. Use it only when **--list-plugins** confirms the plugin is available, then inspect the actual image and measure startup time in the deployment environment.

## 5. Distinguishing Plugins from Runtime Creation Options

Several important `jlink` options are not plugins. They determine which modules are included in the image and how the runtime is packaged.

| Option | Role |
|---|---|
| **--module-path** | Specifies where `jlink` searches for application modules and JDK modules. |
| **--add-modules** | Selects root modules to include in the image; `jlink` resolves their dependencies. |
| **--bind-services** | Adds provider modules matching service bindings in the module graph. |
| **--launcher** | Creates a custom launcher for the application. |
| **--output** | Specifies the output runtime image directory. |
| **--plugin-module-path** | Specifies a module path containing extension plugins if the environment has extra plugins. |
| **--list-plugins** | Lists plugins provided by the current `jlink`. |

For example, if an application uses `ServiceLoader`, adding only the application module to the image might not be enough to include the desired providers. In that case, understand `uses` and `provides` declarations and consider **--bind-services**.

Do not use **--bind-services** as a compression or size-optimization plugin. It changes the set of provider modules included in the image, so it can make the image larger to ensure service functionality.

## 6. Workflow for Selecting Plugins by JDK

A selection workflow applicable to a project:

1. **Lock down the target JDK.** Record the vendor, release version, architecture, and operating system of the runtime to be deployed.
2. **Use `jlink` from that exact JDK.** Verify `java --version` and `jlink --version` to avoid accidentally using a different tool on `PATH`.
3. **List plugins.** Run `jlink --list-plugins` and save the output in the build log so the configuration is traceable.
4. **Identify required modules.** Analyze application dependencies, service declarations, and modules needed by the runtime.
5. **Select plugins by goal.** Choose compression, debug stripping, locales, resource ordering, or CDS when there is a clear requirement and the JDK supports it.
6. **Build a test image.** Use the exact module path, plugins, and options that will run in the release pipeline.
7. **Test functionality.** Run business flows, resource loading, locale formatting, provider loading, and critical startup tasks.
8. **Measure performance and footprint.** Compare image size, startup time, memory usage, and resource loading time.
9. **Pin the configuration.** Record the chosen JDK, plugins, and parameters in the build script or pipeline so results are reproducible.

When upgrading the JDK, re-run the plugin listing and testing steps. Do not assume old plugins still have the same name, same parameters, or same behavior in a newer version.

## 7. Complete Example: Creating a Custom Runtime for a Modular Application

The following example creates a small Java application and uses `jlink` to produce a runtime image. The configuration selects several common plugins; before running, confirm the active JDK lists those options.

Project structure:

~~~text
project/
└── src/
    └── com.acme.hello/
        ├── module-info.java
        └── com/acme/hello/Main.java
~~~

File **src/com.acme.hello/module-info.java**:

~~~java
module com.acme.hello {
}
~~~

File **src/com.acme.hello/com/acme/hello/Main.java**:

~~~java
package com.acme.hello;

public class Main {
    public static void main(String[] args) {
        System.out.println("Hello from custom runtime");
    }
}
~~~

### 7.1. Checking Tools and Plugins

~~~bash
java --version
jlink --version
jlink --list-plugins
~~~

Confirm the active JDK supports **--strip-debug**, **--no-header-files**, **--no-man-pages**, and **--compress** before using these parameters.

### 7.2. Compiling the Application Module

From the `project` directory:

~~~bash
javac --module-source-path src -d mods -m com.acme.hello
~~~

This command compiles the module into the **mods** directory. The application module only uses **java.base** implicitly, so it does not need a separate `requires` declaration for that platform module.

### 7.3. Creating the Runtime Image

On Linux or macOS:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" --add-modules com.acme.hello --strip-debug --no-header-files --no-man-pages --compress=2 --output runtime
~~~

On Windows PowerShell:

~~~powershell
& "$env:JAVA_HOME\bin\jlink.exe" --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.acme.hello --strip-debug --no-header-files --no-man-pages --compress=2 --output runtime
~~~

The **jmods** directory provides JDK modules; **mods** provides the application module. `jlink` resolves dependencies of the root module and creates the image inside the **runtime** directory.

### 7.4. Running Using the Newly Created Runtime Image

On Linux or macOS:

~~~bash
runtime/bin/java -m com.acme.hello/com.acme.hello.Main
~~~

On Windows:

~~~powershell
.\runtime\bin\java.exe -m com.acme.hello/com.acme.hello.Main
~~~

Output:

~~~text
Hello from custom runtime
~~~

The application runs using the Java runtime created in the **runtime** directory. No full JDK is needed to launch this image.

## 8. How to Evaluate Selected Plugins

After creating the image, compare it against a baseline image without optimization plugins enabled. A simple measurement table:

| Metric | Baseline Image | Optimized Image |
|---|---|---|
| Image directory size | Measure directly | Measure directly |
| Startup time | Measure multiple runs | Measure multiple runs |
| Resource loading time | Measure by workload | Measure by workload |
| Locale behavior | Test required locales | Retest |
| Service providers | Test provider list | Retest |
| Business functionality | Standard test suite | Re-run full suite |

To make measurements meaningful:

- Use the same application, data, machine, and runtime conditions.
- Run multiple iterations and compare medians or appropriate percentiles.
- Distinguish cold startup time from warm-cache startup time.
- Measure image size after complete creation, not just intermediate module directory size.
- Test the application on the exact target operating system and architecture.

A plugin should only be kept in the release configuration when measurement results or functional requirements prove its value.

## 9. Extension Plugins and Compatibility

In addition to built-in JDK plugins, `jlink` can accept extension plugins via **--plugin-module-path** if the JDK and plugin provide compatible mechanisms.

When using external plugins:

- Check documentation and plugin versions to ensure support for the exact target JDK version.
- Only use plugins from trusted sources and manage versions as a build dependency.
- Verify the plugin module can be loaded and registered properly by `jlink`.
- Re-run `jlink --list-plugins` with the appropriate plugin module path configuration if the tool supports listing them in that environment.
- Test the generated runtime image; do not rely solely on `jlink` exiting successfully.

Do not place a plugin built for a different JDK into the release pipeline without verifying compatibility. Plugins may depend on internal APIs or SPIs of a specific JDK version.

## 10. Common Errors

| Symptom | Causes to Check |
|---|---|
| `jlink` reports unrecognized option or unknown plugin | Plugin does not exist in the active JDK, or argument syntax is incorrect. Run `--list-plugins` to check. |
| `java` and `jlink` report different versions | `PATH` points to different JDKs. Use paths from the same `JAVA_HOME`. |
| Module not found when creating image | Module path is missing JMODs or application modules; check `--module-path` and `--add-modules`. |
| Runtime missing providers | Application uses a service, but the provider was not included in the image. Check `uses`/`provides` and `--bind-services`. |
| Small image, yet app fails when displaying languages | Locale plugin stripped data needed by the application. Check `jdk.localedata` and `--include-locales`. |
| Cannot compile native code against image | Header files were removed with `--no-header-files`. Use a JDK or suitable SDK environment for compilation tasks. |
| Slower startup or resource loading after compression | Decompression overhead may affect the workload. Benchmark compression levels and choose based on actual results. |
| Plugin works on dev machine, fails in CI | JDK or vendor in CI differs from development environment. Pin the JDK and save `--list-plugins` output. |
| Image runs on build machine, fails on target | Runtime images are tied to OS and architecture. Build and test the image for the exact deployment platform. |

## 11. Pre-Release Custom Runtime Checklist

- [ ] Target vendor, JDK version, operating system, and architecture are pinned.
- [ ] `java` and `jlink` are invoked from the same JDK.
- [ ] Output of `jlink --list-plugins` is saved.
- [ ] Each selected plugin has a clear purpose and is supported by the active JDK.
- [ ] All required application modules and dependencies are identified.
- [ ] Service providers are checked if the application uses `ServiceLoader`.
- [ ] Required locales and resources remain in the image.
- [ ] The image is tested using the `java` runtime inside the image itself.
- [ ] Size and performance are measured with a representative workload.
- [ ] The build pipeline pins parameters so results are reproducible.
- [ ] Full tests are re-run whenever upgrading the JDK.

## 12. Conclusion

The most reliable way to select `jlink` plugins is to inspect the list from the exact JDK that will generate the runtime image, then select plugins based on specific application goals. **--list-plugins** helps confirm names, syntax, and available capabilities; plugins such as **--compress**, **--strip-debug**, **--no-header-files**, **--no-man-pages**, and **--include-locales** address different needs and carry distinct trade-offs.

An optimal result must retain all modules, providers, locales, and resources the application needs while meeting footprint, startup time, and operational targets. When changing JDK versions or vendors, re-check plugins and build a test image. Do not pick a plugin simply because it exists; keep only plugins verified on the actual runtime and deployment environment.
