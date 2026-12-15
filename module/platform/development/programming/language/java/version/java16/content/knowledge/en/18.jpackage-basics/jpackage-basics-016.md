# Reading Errors with --verbose and Keeping Diagnostic Directories with --temp

> **Chapter:** jpackage Basics  
> **Module:** `JAVA_VERSION_JAVA16` — learn how to package Java applications using the jpackage tool finalized in Java 16, while using diagnostic options that remain useful in modern JDKs. This lesson focuses on reading logs, identifying which packaging step failed, and preserving intermediate data for investigation.

## Learning Objectives

After this lesson, you will be able to:

- Explain the roles of `--verbose` and `--temp` in jpackage.
- Re-run packaging commands with detailed logs and a dedicated intermediate directory.
- Distinguish the diagnostic temp directory from the `--dest` output directory.
- Read logs to pinpoint whether jpackage, jlink, or a native tool failed.
- Inspect resources and intermediate files created during packaging.
- Separate application image errors from native installer creation errors.
- Use `--resource-dir` to customize resources after inspecting the defaults.
- Gather enough information to reproduce issues on a developer machine or CI.
- Clean up diagnostic data safely after completing an investigation.

## 1. jpackage and the Need for Diagnostics

`jpackage` is a tool for packaging Java applications into an application image or a platform-native installation package, such as EXE/MSI on Windows, DEB/RPM on Linux, or PKG/DMG on macOS.

The tool was finalized in Java 16 via JEP 392. During packaging, jpackage may coordinate with `jlink` to create a runtime image, process launcher resources, and invoke operating-system-specific packaging tools.

A packaging command can pass through multiple steps:

- Reading input JARs, modules, and resources.
- Creating a runtime image with jlink if no pre-built runtime image is supplied.
- Creating the application image and launcher.
- Preparing metadata, icons, templates, and installer configuration.
- Invoking native tools to generate the OS package format.
- Writing the final product to the destination directory.

When a command fails, the final message sometimes merely states that the packaging operation failed. You need to know which exact step failed and which resources were used. Two helpful options are:

- `--verbose`: increases information printed during execution.
- `--temp`: specifies a directory to retain intermediate files for inspection.

These two options complement each other: logs show the progress and commands executed; the temp directory lets you inspect artifacts produced along the way.

## 2. Distinguishing --verbose, --temp, and --dest

These three options have different roles:

| Option | Role | Resulting Data |
| --- | --- | --- |
| `--verbose` | Displays more detailed information about packaging progress | Console or logger output depending on JDK version |
| `--temp <directory>` | Specifies a directory for intermediate files and preserves it after the task ends | Configurations, resources, and intermediate artifacts depending on platform |
| `--dest <directory>` | Specifies where to place the final packaged product | Application image or installer |

`--temp` is not the final output directory. It exists for investigating the packaging process. `--dest` is where the artifact for users or release pipelines belongs.

If `--temp` is omitted, jpackage creates a temporary directory itself and deletes it after the task completes. When `--temp` is specified, the directory must be new or currently empty; jpackage retains the directory after the task finishes and you must clean it up manually.

## 3. Running with --verbose to Observe Packaging Progress

Example packaging a non-modular application into an application image:

```bash
jpackage \
  --type app-image \
  --input input \
  --name ReportDesk \
  --main-jar report-desk.jar \
  --main-class com.example.report.Main \
  --dest build/package \
  --verbose
```

Detailed logs let you observe the steps jpackage performs. Depending on the JDK version and platform, logs may show:

- Which default resources are being used.
- Which filename to place in the resource directory if you want to override a resource.
- Which native tool is being invoked.
- Arguments or command lines passed to that tool.
- Which phase finished successfully and which phase failed.

When an error occurs, read the log starting from the first relevant warning or error, then trace back to the command immediately preceding the failure notice. The last error line may simply be a summary of an earlier sub-command failure.

Do not conclude the JAR is broken just because jpackage returns a non-zero exit code. The failure might come from jlink, a resource template, filesystem permissions, or an OS native tool.

## 4. Retaining Intermediate Files with --temp

To preserve intermediate data, specify a new or empty directory:

```bash
jpackage \
  --type app-image \
  --input input \
  --name ReportDesk \
  --main-jar report-desk.jar \
  --main-class com.example.report.Main \
  --dest build/package \
  --temp build/jpackage-debug-001 \
  --verbose
```

The `build/jpackage-debug-001` directory is used to store temporary files. With `--temp`, jpackage does not delete this directory after the task ends.

Notes:

- Use a separate directory for each investigation, such as `jpackage-debug-001`, `jpackage-debug-002`.
- If you reuse a directory that already has contents, jpackage may reject it; use a fresh directory or clear the old one after saving what you need.
- Use absolute paths if the build agent's working directory might change.
- Ensure the packaging process has permission to create and write files in that directory.
- The temp directory can consume significant disk space, especially when it holds a runtime image and installer resources.

If `--temp` is not specified, the temporary directory created by jpackage is deleted upon completion. Therefore, add this option whenever investigating a reproducible failure.

## 5. Combining --verbose and --temp in a Single Run

When full diagnostics are needed, use both options:

```bash
jpackage \
  --type app-image \
  --input input \
  --name ReportDesk \
  --main-jar report-desk.jar \
  --main-class com.example.report.Main \
  --dest build/package \
  --temp build/jpackage-debug-001 \
  --verbose
```

Observation workflow:

```mermaid
flowchart TD
    A["Run jpackage with --verbose and --temp"] --> B["Read log in execution order"]
    B --> C["Identify failing step or command"]
    C --> D["Open retained temp directory"]
    D --> E["Inspect config, resources, and intermediate artifacts"]
    E --> F["Cross-check inputs, JDK, and native tools"]
    F --> G["Run again after fixing root cause"]
    G --> H["Verify final artifact in --dest"]
```

Logs and the temp directory serve different purposes:

- Logs tell you what jpackage did and which tools it invoked.
- The temp directory shows the intermediate data generated or staged.
- The destination directory shows whether the final product was produced.

Not every intermediate file exists on every platform or for every package type. Actual layouts depend on the JDK, operating system, and artifact type.

## 6. Reading Logs to Find the Exact Failing Step

When reviewing verbose logs, read in sequence:

1. **Input information:** JAR names, modules, main class, resource directory, and destination.
2. **Runtime image:** whether jpackage invoked jlink or used a supplied runtime image.
3. **Application image:** whether launcher, libraries, runtime, and resources were prepared.
4. **Native packaging:** whether the platform's installer tool was invoked.
5. **Result:** whether the final file was written to the destination.

Hypothetical log example:

```text
Creating app package...
Using default package resource main.wxs
Running [native-packager, ...]
Error: native-packager exited with code 1
```

In this situation, investigate the native packager command and installer resources first. Re-running the application JAR with java is not enough to prove the installer tool works.

Another log might show jlink failing while creating the runtime image. In that case, check the module path, module list, and runtime image options instead of focusing on icons or installer templates.

## 7. Inspecting Files in the --temp Directory

Contents of the temp directory depend on the package type and platform.

You may see:

- A `config` directory containing resources and templates used during packaging.
- An `images` directory containing image data or application image preparation steps.
- Intermediate files from native packaging tools, such as object or project files.
- Metadata and configuration for building the installer.

On Windows, packaging docs may illustrate files like `main.wxs`, `overrides.wxi`, or launcher properties files. On Linux and macOS, file layouts vary by package format.

Do not assume every directory or filename shown in documentation examples appears on every JDK. Inspect the actual structure of your run and compare it with the verbose log.

## 8. Using Logs to Discover Which Default Resources Are Used

jpackage supports a resource directory to replace certain default resources such as icons, launcher properties, or installer templates.

When you need to know which resources are being used, run with `--verbose` and check the resource messages. Illustrative example:

```text
Using default package resource WinLauncher.template
(add ReportDesk.properties to the resource-dir to customize).

Using default package resource main.wxs
(add main.wxs to the resource-dir to customize).
```

Exact filenames depend on the platform, launcher, and installer type. Verbose messages help identify the override resource names expected by jpackage.

If customization is needed, use `--resource-dir`:

```bash
jpackage \
  --input input \
  --name ReportDesk \
  --main-jar report-desk.jar \
  --main-class com.example.report.Main \
  --resource-dir packaging/resources \
  --dest build/package \
  --verbose
```

`--resource-dir` is where custom resources are supplied. `--temp` is where intermediate files are kept for inspection. Do not edit files directly inside the temp directory expecting jpackage to reuse them on the next run.

When overriding a template or properties file, make sure the custom file contains all required content and properties of the default resource. Copying only a fragment can break installer generation.

## 9. Separating Application Image Errors from Installer Errors

A useful diagnostic technique is building the application image first, then building the native installer.

Example:

```bash
jpackage \
  --type app-image \
  --input input \
  --name ReportDesk \
  --main-jar report-desk.jar \
  --main-class com.example.report.Main \
  --dest build/app-image \
  --verbose \
  --temp build/jpackage-image-debug
```

If the application image is created successfully, you can test the launcher and runtime independently of the installer packaging step.

Next, use the created application image to build the package:

```bash
jpackage \
  --type <installer-type-for-host> \
  --name ReportDesk \
  --app-image build/app-image/ReportDesk \
  --dest build/installer \
  --verbose \
  --temp build/jpackage-installer-debug
```

`<installer-type-for-host>` is a placeholder for a package type valid on the host, such as `msi` or `exe` on Windows, `deb` or `rpm` on Linux, and `pkg` or `dmg` on macOS. Replace the placeholder with a valid value before running.

This separation helps identify whether the failure is in building the application image or in building the installer. Use a separate temp directory for each run so intermediate data does not mix.

jpackage does not support creating a native installer for another platform from the current host. Build native package types on the corresponding target platform.

## 10. Diagnosing When jpackage Uses jlink

If `--runtime-image` is not specified, jpackage uses jlink to create the Java runtime image according to required modules and related options.

When logs show the error occurred in jlink:

- Check whether the module path contains the required modules.
- Check the main module and dependency modules.
- Check whether the application references an unresolved module.
- Review the jlink options passed to jpackage or used by default.
- If you already have a separately built and tested runtime image, try supplying it via `--runtime-image` to isolate the runtime creation step.

Example using a prepared runtime image:

```bash
jpackage \
  --type app-image \
  --input input \
  --name ReportDesk \
  --main-jar report-desk.jar \
  --main-class com.example.report.Main \
  --runtime-image build/runtime-image \
  --dest build/package \
  --verbose \
  --temp build/jpackage-debug-runtime
```

If the run with a pre-built runtime image succeeds while the run letting jpackage invoke jlink fails, focus your investigation on the configuration or module graph of the jlink step.

## 11. Platform-Specific Native Tool Errors

jpackage creates installers by coordinating with operating system tools. Verbose logs can show which command was invoked and what error was returned by that tool.

| Platform | Common Package Types | Investigation Direction |
| --- | --- | --- |
| Windows | EXE, MSI | Check Windows packaging tools required by the JDK, write permissions, and related WiX/resource files |
| Linux | DEB, RPM | Check distribution package creation tools, permissions, and package metadata |
| macOS | PKG, DMG | Check package/disk image creation tools, signing identity, and entitlements if signing |

External tool requirements can change across JDKs and package types. Do not install a toolchain version from an old guide without checking the documentation of the active JDK.

If the log shows an external executable running and exiting with a non-zero code:

1. Identify the executable and arguments invoked.
2. Check whether the executable is on `PATH` or in the exact location expected by the JDK.
3. Run a version check according to that tool's documentation.
4. Read the sub-tool's own output in the log.
5. Inspect related resources and project files inside the temp directory.
6. Reproduce on a host with the same operating system and architecture.

## 12. Differences in --verbose Syntax Between JDK 16 and Newer JDKs

In JDK 16 and many subsequent JDKs, the basic usage is:

```bash
jpackage --verbose [other packaging options]
```

In newer JDK releases, jpackage documentation may support selecting verbose message categories. For example, JDK 27 documentation describes categories such as `resources`, `summary`, `tools`, `trace`, and `errors`.

Example on JDK 27:

```bash
jpackage --verbose resources,summary,tools [other packaging options]
```

Or enable details on trace and tool commands:

```bash
jpackage --verbose trace,tools [other packaging options]
```

General meaning:

- `resources`: information about resources used.
- `summary`: bundle properties and tool versions.
- `tools`: command lines of invoked tools.
- `trace`: execution details and stack traces of suppressed errors.
- `errors`: error information.

Message category syntax differs by version. When running on JDK 16, use the basic `--verbose` option. On newer JDKs, check `jpackage --help` of the exact JDK in use before adding a category list; do not copy new syntax into builds running on JDK 16.

## 13. Recording Environment and Command to Reproduce Errors

Logs are only useful when tied to the exact environment that produced them. When an error occurs, save:

- The full jpackage command and argument order.
- JDK version and path to the jpackage executable.
- Operating system, OS version, and architecture.
- Working directory.
- Package type being created.
- Paths for input, resource directory, runtime image, and destination.
- Stdout/stderr logs and exit code.
- Path to the retained temp directory.
- Versions of invoked native tools if logs show they were used.

Do not save only the last line such as `Error: package failed`. Keep the preceding log output to see the first failing command or step.

Before sharing logs with others, review and redact sensitive information such as usernames in paths, tokens, signing details, private file locations, or internal metadata.

## 14. Repeatable Diagnostic Workflow

A practical workflow:

1. Run the original packaging command and save the exact command and environment.
2. Add `--verbose` to identify the failing step.
3. Add `--temp` with a new or empty directory to preserve intermediate data.
4. Read the log from top to the first meaningful error.
5. Determine whether the error belongs to inputs, jlink, application image, resources, or native tools.
6. Inspect the relevant files inside the temp directory.
7. Change one suspected cause at a time.
8. Re-run with a new temp directory for clean evidence.
9. Verify the artifact in `--dest` and test-run the launcher/package.
10. After completing the investigation, save necessary evidence and delete unused temp data.

Do not change multiple settings simultaneously before knowing the root cause. If each new run uses a fresh temp folder and a single change, comparing logs and artifacts becomes much easier.

## 15. Common Errors When Using --verbose and --temp

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| No detailed output shown | Verbose not enabled or viewing an incomplete portion of the log | Re-run with `--verbose` and capture full stdout/stderr |
| Temp directory not found | `--temp` not specified or checking the wrong working directory | Use an explicit path and verify the exact directory passed |
| jpackage rejects temp directory | Directory already exists and is not empty | Use a new directory or empty the chosen directory |
| Temp folder is not auto-deleted | Expected behavior when `--temp` is specified | Delete manually after inspecting and saving needed data |
| Log shows jlink failure | Wrong module path, dependencies, or runtime image options | Check module graph and test with a separately built runtime image |
| App image succeeds but installer fails | Native tool, template, or package metadata error | Check native command and intermediate files |
| Unsure which default template is used | Have not inspected resource info in logs | Enable verbose resource output suited to the JDK version |
| Edited file in temp but next run unchanged | Temp folder contains data from the previous run | Use `--resource-dir` to supply official overrides |
| Local build succeeds but CI fails | Different JDK, OS, PATH, permissions, or native tools | Capture environment details and reproduce on the matching runner |
| Logs contain internal paths | Verbose reflects the actual environment and command | Redact before sharing logs |

## 16. Practice Exercises

### Exercise 1: When Is --temp Needed?

A jpackage command fails and the default temporary directory is gone after the command exits. What should you do on the next diagnostic run?

**Answer:** Add `--temp` and specify a new or empty directory. jpackage will preserve that directory after the task finishes so you can inspect intermediate data.

### Exercise 2: Is --temp Where the Final Installer Goes?

Explain the difference between `--temp` and `--dest`.

**Answer:** `--temp` holds intermediate data used during packaging and is preserved for diagnostics. `--dest` holds the final application image or installer.

### Exercise 3: Logs Show an Error from a Native Tool

The application image built successfully, but the installer step fails when invoking an OS tool. Where should you investigate?

**Answer:** Check the native tool's command and output in the verbose log, toolchain version, permissions, and resources/templates inside the temp directory. No need to focus back on application code if the application image already built cleanly.

### Exercise 4: Can New Verbose Syntax Be Used on JDK 16?

A guide for JDK 27 uses `--verbose trace,tools`. Can that command be copied verbatim into a JDK 16 environment?

**Answer:** No. JDK 16 uses the basic `--verbose` flag. Category lists are syntax documented for newer JDKs; check `jpackage --help` for the exact version.

### Exercise 5: Editing Resources in the Temp Folder

You find an installer template inside the temp directory and want to modify it for future builds. Should you edit that file directly?

**Answer:** No. Use `--resource-dir` and place an override file using the name indicated by verbose logs. The temp folder holds diagnostic data from a run, not an input configuration directory for the next run.

## Key Takeaways

`--verbose` helps inspect jpackage progress, resources, and invoked tools; `--temp` preserves intermediate files for investigation after the task finishes. `--dest` remains the location for the final application image or installer. When diagnosing issues, use a new or empty temp directory, save the full log, and identify the first failing step. If you need to customize templates or icons, use `--resource-dir` instead of editing intermediate files. Verbose syntax can expand across JDK releases; check `jpackage --help` of the active runtime and only use log categories on versions that support them.

## References

- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392).
- [The jpackage Command — Java SE 16](https://docs.oracle.com/en/java/javase/16/docs/specs/man/jpackage.html).
- [The jpackage Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html).
- [The jpackage Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html).
- [Packaging Tool User's Guide — Java SE 26](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-tool-user-guide.pdf).
- [Override jpackage Resources — Java SE 23](https://docs.oracle.com/en/java/javase/23/jpackage/override-jpackage-resources.html).
