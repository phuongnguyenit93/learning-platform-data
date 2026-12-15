# Auditing GC Flags and Obsolete or Invalid JVM Options

A JVM configuration that worked reliably on an older JDK is not guaranteed to remain valid or retain the same meaning on a newer JDK. Across JDK 23–27, several GC and launcher options were removed; some were marked deprecated while still taking effect; others became obsolete, accepted yet ignored. Additionally, some flags remain valid while their defaults or interpretation changed.

This lesson uses **JDK 27** as the current baseline and reviews key changes from JDK 23 to JDK 27. Options starting with `-XX` and most `-X` options are HotSpot-specific rather than Java APIs and are not guaranteed to match across every JVM or vendor. Therefore, verify on the exact binary, vendor, build, and deployment platform.

## 1. Classifying a JVM Flag's Status

Do not lump all warnings into one category. The JDK clearly distinguishes these statuses in the `java` command documentation:

| Status | How the JVM Handles It | Action During Audit |
|---|---|---|
| Supported | Accepted and applied per current documentation | Keep if justified and effectiveness is measured |
| Deprecated | Still accepted and effective, but emits a warning; may be removed in a future release | Plan replacement; avoid adding to new configurations |
| Obsolete | Still accepted but ignored; emits a warning | Remove from configuration since it no longer produces the intended effect |
| Removed | No longer accepted; JVM typically reports Unrecognized VM option and exits at startup | Remove or switch to the published replacement option |
| Unsupported / vendor-specific | Not guaranteed to exist on every JVM or build | Check documentation of the exact vendor and test on the exact binary |

~~~mermaid
flowchart TD
    A["A JVM option in configuration"] --> B{"Documented for the exact JDK/vendor?"}
    B -->|"No"| C["Inspect actual runtime"]
    B -->|"Yes"| D{"Status"}
    D -->|"Supported"| E["Keep if justified and measured"]
    D -->|"Deprecated"| F["Plan replacement"]
    D -->|"Obsolete"| G["Remove from configuration"]
    D -->|"Removed"| H["Delete or use replacement"]
    C --> I["Check java -version, flags, and warnings"]
~~~

### Deprecated Does Not Mean Disabled

A deprecated flag can still control the JVM. Assuming the JVM ignored an option simply because you saw a warning leads to wrong conclusions. Conversely, an obsolete flag can allow the application to start successfully while silently failing to apply the effect that the legacy configuration intended.

Examples on JDK 27:

- `-Xloggc:gc.log` is still accepted and still configures GC logging, though deprecated; replace with Unified Logging.
- `-XX:+AggressiveHeap` is listed as obsolete: the JVM accepts yet ignores it and emits a warning.
- `-XX:+UseCompressedClassPointers` became obsolete on JDK 27; the JVM ignores it and always uses compressed class pointers.
- Removed options such as `-noverify` or `-XX:-ZGenerational` cause startup failures rather than being silently ignored.

## 2. Key Changes from JDK 23 to JDK 27

| Version | Change | Audit Significance |
|---|---|---|
| JDK 23 | Non-generational ZGC deprecated for removal; generational mode became default | Look for configurations explicitly reverting to non-generational ZGC |
| JDK 24 | Non-generational ZGC removed | Legacy mode and its selector flag no longer exist |
| JDK 24 | Security Manager permanently disabled | Startup options attempting to enable Security Manager fail; policy files and related properties have no effect |
| JDK 24 | Several legacy launcher/heap options removed; another group deprecated for removal | Update startup scripts and heap flags |
| JDK 25 | UseCompressedClassPointers deprecated | Do not rely on this flag to choose compressed/uncompressed class pointers on newer JDKs |
| JDK 26 | Several JVM flags such as AggressiveHeap, MaxRAM, Xmaxjitcodesize, and server-class flags deprecated for removal | Remove legacy tuning recipes; check warnings on target build |
| JDK 27 | G1 renamed InitiatingHeapOccupancyPercent to G1IHOP; old alias deprecated | Use new name and understand Adaptive IHOP properly |
| JDK 27 | UseCompressedClassPointers became obsolete | Flag ignored; class pointers are always compressed |
| JDK 27 | Compact Object Headers enabled by default | No need to enable explicitly; disabling flag remains for now but is planned for deprecation and removal |
| JDK 27 | Several launcher/verification flags removed | Update scripts still using noverify, verifyremote, or noclassgc |
| JDK 27 | JVM Compiler Interface (JVMCI) removed from HotSpot | Do not use JVMCI flags or UseGraalJIT on HotSpot JDK 27 |

These changes directly impact GC/JVM configurations in this release span. Never deduce that an option was deleted merely because it was deprecated in a prior release; check the target version's exact status.

## 3. ZGC: Complete Removal of Non-Generational Mode in JDK 24

Generational ZGC was introduced earlier and became the default mode in JDK 23. In JDK 23, non-generational mode was deprecated for removal, though it could still be enabled by disabling the generational flag.

Legacy configuration example on JDK 23:

~~~shell
java -XX:+UseZGC -XX:-ZGenerational -Xmx8g -jar app.jar
~~~

That configuration requested non-generational ZGC. It is a legacy option in JDK 23, not a tuning recipe to carry into newer JDKs.

Starting in **JDK 24**, non-generational mode was removed under JEP 490. Across JDK 24–27, ZGC has only generational mode. Current configuration needs only:

~~~shell
java -XX:+UseZGC -Xmx8g -jar app.jar
~~~

Do not pass `-XX:-ZGenerational` or `-XX:+ZGenerational` on JDK 24 and later. The generation selector flag was removed alongside non-generational mode. If a script still contains that flag, delete it instead of searching for a new flag to mimic the old behavior.

### Checking ZGC and Heap Before Tuning

JDK 27 supports `-XX:+UseZGC`. ZGC is a low-pause collector that performs most work concurrently and needs sufficient heap headroom to serve allocations while GC is running.

Before modifying ZGC parameters:

1. Confirm the actual selected collector.
2. Measure post-GC live set and allocation rate.
3. Check heap headroom during peak load.
4. Compare pause times, concurrent GC CPU, and application latency.
5. Change `-Xmx` or related parameters only when metrics show insufficient capacity or a specific problem.

Do not copy ZGC tuning flags verbatim from JDK 21–23 onto JDK 27 without checking documentation. Some older examples contain generational enable/disable flags that are no longer valid.

## 4. Security Manager: Disabled in JDK 24, API Not Yet Deleted in JDK 27

Security Manager was deprecated for removal in JDK 17. Starting in **JDK 24**, Security Manager is permanently disabled under JEP 486.

Startup attempts to enable Security Manager fail and terminate the JVM:

~~~shell
java -Djava.security.manager -jar app.jar
java -Djava.security.manager=allow -jar app.jar
java -Djava.security.manager=default -jar app.jar
java -Djava.security.manager=com.example.CustomSecurityManager -jar app.jar
~~~

The error message is similar to:

~~~text
Error occurred during initialization of VM
A command line option has attempted to allow or enable the Security Manager.
Enabling a Security Manager is not supported.
~~~

Distinguish attempts to enable Security Manager from `-Djava.security.manager=disallow`. The `disallow` value was used on JDK 17–23 to detect code attempting to install a Security Manager. On JDK 24 and later, Security Manager is always disabled, so this check configuration is no longer needed.

### What Still Exists in JDK 27?

Do not describe the entire Security Manager API as having been removed in JDK 24. According to JDK 27 documentation:

- Security Manager cannot be enabled at startup.
- `System.setSecurityManager(...)` throws `UnsupportedOperationException`.
- `System.getSecurityManager()` always returns `null`.
- `AccessController.doPrivileged` methods execute actions immediately, as when no Security Manager is enabled.
- Certain permission-checking methods always throw `SecurityException` or `AccessControlException`.
- Security Manager–specific system/security properties are ignored.
- The default policy file `$JAVA_HOME/conf/security/java.policy` has been removed.
- The Security Manager API is planned for removal in a future JDK; JDK 27 retains the API in a disabled state.

Consequently, if an application used policy files, permission checks, or a Security Manager to sandbox plugins, redesign the security boundary. You cannot restore the old mechanism with another JVM flag. Use process/container isolation, OS permissions, separate sandboxes, or deployment-layer resource limits depending on your threat model.

## 5. Launcher and Verification Options Removed in JDK 27

JDK 24 deprecated several legacy launcher options for removal. JDK 27 removes part of those options:

| Old Option | JDK 27 Status | Replacement |
|---|---|---|
| `-noclassgc` | Removed | `-Xnoclassgc` if keeping loaded classes is truly required |
| `-verifyremote` | Removed | `-Xverify:remote` |
| `-noverify` | Removed | No replacement; do not disable bytecode verification |
| `-Xverify:none` | Removed | No replacement; do not disable bytecode verification |

Do not confuse `-noverify` with `-verifyremote`. JDK 27 documents a replacement for `-verifyremote`, but provides no replacement for disabling verification. Disabling bytecode verification should not be a performance tuning step.

JDK 24 also removed legacy launcher options such as `-t`, `-tm`, `-Xfuture`, `-checksource`, `-cs`, and `-noasyncgc`. If an old script still uses them, the JVM may report `Unrecognized VM option`. For `-Xfuture`, JDK 24 documentation directs users to `-Xverify:all` for strict class-file verification.

## 6. Removed Legacy Heap Sizing Flags

JDK 24 removed heap parameters expressed as fractions of the RAM limit:

| Old Option | Status | Current Replacement |
|---|---|---|
| `-XX:InitialRAMFraction` | Removed | `-XX:InitialRAMPercentage` |
| `-XX:MaxRAMFraction` | Removed | `-XX:MaxRAMPercentage` |
| `-XX:MinRAMFraction` | Removed | `-XX:MinRAMPercentage` |

Legacy example:

~~~shell
java -XX:MaxRAMFraction=4 -jar app.jar
~~~

Use the percentage option on current JDKs:

~~~shell
java -XX:MaxRAMPercentage=25 -jar app.jar
~~~

Choose the percentage based on actual memory limits, native memory, thread stacks, metaspace, direct buffers, and other process components. Do not mechanically convert a fraction value to a percentage without verifying the semantics and resulting heap size.

JDK 24 also removed `-XX:+ScavengeBeforeFullGC`. That option previously enabled a young collection before each Full GC and was already on by default. There is no need to seek a new flag to recreate the old default behavior.

## 7. G1: Use `G1IHOP` Instead of the Old Alias

In JDK 27, `-XX:InitiatingHeapOccupancyPercent` was renamed to `-XX:G1IHOP` to reflect that it is a G1-specific parameter.

The old name is retained for backward compatibility, though deprecated:

~~~shell
# Old name: still accepted on JDK 27 but deprecated
java -XX:InitiatingHeapOccupancyPercent=45 -jar app.jar

# Current name
java -XX:G1IHOP=45 -jar app.jar
~~~

`G1IHOP` is the old-generation occupancy percentage used to start the initial concurrent marking cycles. With Adaptive IHOP enabled by default, this value acts as the initial value until G1 gathers enough data to tune the threshold automatically. If Adaptive IHOP is disabled, `G1IHOP` continues to govern the initiation threshold.

Do not treat `G1IHOP` as a generic parameter across all collectors. It is a G1-specific flag. If the application does not use G1, this parameter has no tuning meaning for another collector.

### Default Changes for `MinHeapFreeRatio` and `MaxHeapFreeRatio`

JDK 27 changed G1 defaults:

| Flag | Default Before Change | JDK 27 Default |
|---|---:|---:|
| `-XX:MinHeapFreeRatio` | 40 | 0 |
| `-XX:MaxHeapFreeRatio` | 70 | 100 |

With these new defaults, heap resizing driven by these two free-ratio thresholds is effectively disabled. The change avoids unnecessary heap expansion/shrinking after Full GC, especially in applications that frequently call `System.gc()`.

If a configuration explicitly sets these two flags, resizing behavior according to the configured values is preserved. When reviewing an old tuning recipe, distinguish JDK 27 defaults from values explicitly set on the command line, in environment variables, or in argument files.

Do not continue assuming every JDK uses 40/70 defaults. If the goal is reducing footprint, measure used/committed heap, live set, and latency before setting ratios.

## 8. `UseCompressedClassPointers`: Obsolete on JDK 27

`UseCompressedClassPointers` was deprecated in JDK 25 and became **obsolete in JDK 27**.

On JDK 27:

- The JVM accepts the option name but emits a warning that the option is ignored.
- Neither the enabled nor disabled form selects a mode anymore.
- HotSpot always compresses class pointers in Java objects.

Legacy example:

~~~shell
java -XX:-UseCompressedClassPointers -jar app.jar
~~~

On JDK 27, this option does not disable compressed class pointers. Do not use it to estimate or control object layout.

Distinguish `UseCompressedClassPointers` from `UseCompressedOops`. They are two distinct mechanisms. One flag becoming obsolete does not mean all compressed pointer options were removed together.

## 9. `AggressiveHeap` and Server-Class Flags Are No Longer Tuning Recipes

JDK 26 deprecated for removal several legacy HotSpot flags including `AggressiveHeap`, `AlwaysActAsServerClassMachine`, `NeverActAsServerClassMachine`, `MaxRAM`, and `Xmaxjitcodesize`.

In JDK 27 command documentation:

- `-XX:+AggressiveHeap` is obsolete: accepted but ignored.
- `-XX:+NeverActAsServerClassMachine` is obsolete: the old Client VM emulation mode is no longer activated.
- Server-class flags are deprecated for removal; do not use them to force collector, JIT, or heap behavior.

`AggressiveHeap` used to instruct the JVM to configure a bundle of heap/runtime values based on machine RAM and CPUs. It was a composite tuning recipe built on old hardware assumptions. On JDK 27, passing this flag does not apply that optimization bundle. For `MaxRAM`, clarify your intent: use `-Xmx` for a concrete maximum heap limit, or `-XX:MaxRAMPercentage` to let the JVM size heap as a fraction of available RAM; these two approaches are not strictly equivalent in all environments.

JDK 27 enables Compact Object Headers by default. The flag `-XX:-UseCompactObjectHeaders` can still disable this feature for now, though JDK 27 release notes state the disabling flag is planned for deprecation and removal in a future JDK. Keep the disabling setting only if a verified compatibility requirement exists on your exact workload; do not add an explicit enabling flag merely to request the default.

Instead of using a composite flag:

1. Determine the actual RAM limit of the process/container.
2. Define the heap budget using `-Xms`, `-Xmx`, or supported percentage options.
3. Define latency/throughput objectives.
4. Select the collector based on workload and empirical measurement.
5. Adjust only specific flags confirmed in JDK 27 documentation.

## 10. JVMCI and `UseGraalJIT` Removed in JDK 27

JDK 27 removes the experimental JVM Compiler Interface (JVMCI) from HotSpot. Changes include:

- JVMCI implementation in HotSpot.
- Modules `jdk.internal.vm.ci`, `jdk.graal.compiler`, and `jdk.graal.compiler.management`.
- JVMCI-specific JIT compilation policies.
- Related configure feature-selection flags.
- All flags containing `JVMCI` and `-XX:+UseGraalJIT`.

If a JDK 27 configuration still includes `-XX:+UseGraalJIT` or `-XX:+UseJVMCICompiler`, remove them and re-evaluate your runtime/compiler selection. Do not assume installing any HotSpot JDK includes built-in Graal JIT.

GraalVM or a vendor runtime may supply its own compiler/runtime per product and release. When Graal compilation is needed, follow the documentation of that exact GraalVM distribution rather than carrying flags from an older HotSpot build into JDK 27.

## 11. Unified Logging: Replacing Legacy GC Logging Flags

Current GC logging uses Unified JVM Logging via `-Xlog`. JDK 27 still lists `-Xloggc:filename` as deprecated; it is accepted and takes effect but emits a warning. Replace with `-Xlog`.

| Legacy Configuration | Unified Logging Configuration |
|---|---|
| `-XX:+PrintGC` | `-Xlog:gc` |
| `-XX:+PrintGCDetails` | `-Xlog:gc*` |
| `-Xloggc:gc.log` | `-Xlog:gc:file=gc.log` |
| `-XX:+PrintHeapAtGC` | `-Xlog:gc+heap=trace` |
| `-XX:+PrintReferenceGC` | `-Xlog:gc+ref*=debug` |
| `-XX:+PrintTenuringDistribution` | `-Xlog:gc+age*=debug` |
| `-XX:+PrintGCApplicationStoppedTime` | `-Xlog:safepoint` |
| `-XX:+PrintAdaptiveSizePolicy` | `-Xlog:gc+ergo*=debug` |

A practical logging configuration:

~~~shell
java -XX:+UseG1GC ^
  -Xlog:gc*=info,safepoint*=info:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M ^
  -jar app.jar
~~~

The example above uses the Windows Command Prompt line-continuation character. In PowerShell or Unix shells, write the command on one line or use that shell's line-continuation syntax.

To view tags and levels available in the exact build:

~~~shell
java -Xlog:help
~~~

Unified Logging configures outputs, timestamps, uptime, levels, tags, and file rotation. Do not continue passing legacy flags such as `UseGCLogFileRotation`, `GCLogFileSize`, and `NumberOfGCLogFiles` for log rotation; rotation is handled by the logging framework.

Not every legacy GC flag has a one-to-one replacement. Some details such as GC ID, cause, or timestamp are logged automatically; some old flags have no individual setting because the logging framework changed how data is organized. Read the mapping in the JDK 27 `java` command docs before translating an old flag set.

## 12. Inventorying Flags with `PrintFlagsFinal`

`-XX` flags are HotSpot-specific. On Oracle JDK/HotSpot and corresponding OpenJDK HotSpot builds, use `PrintFlagsFinal` to view final VM flag values after the JVM applies defaults, ergonomics, and command-line arguments.

Inspection command:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

Filter selected GC/JVM-related flags on Windows:

~~~shell
java -XX:+PrintFlagsFinal -version 2>&1 | findstr /I "UseG1GC UseZGC ZGenerational G1IHOP UseCompressedClassPointers MaxHeapSize"
~~~

On Linux/macOS:

~~~shell
java -XX:+PrintFlagsFinal -version 2>&1 | grep -E "UseG1GC|UseZGC|ZGenerational|G1IHOP|UseCompressedClassPointers|MaxHeapSize"
~~~

The output helps answer:

- Does the flag exist in the current build?
- What is its final value?
- Did the value come from default, ergonomics, or command line?
- Was a flag removed from the list or marked obsolete/deprecated?

If a flag does not appear, do not immediately conclude only that it was removed. It may not exist in that vendor build, may not be unlocked, or may not apply to the current collector/platform. Cross-check the exact vendor's docs and test launching a process with that flag in a test environment.

### Inspecting a Running JVM with `jcmd`

For an already-running process, use:

~~~shell
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
~~~

- `VM.version` shows the running JVM version.
- `VM.command_line` displays the command line received by the process.
- `VM.flags` displays the flags in effect for the VM.

Diagnostic commands can vary by JVM. Use `jcmd <pid> help` to view available commands on the target process. `jcmd` must run on the same machine and under the same effective user/group as the JVM process.

### `PrintFlagsFinal` Does Not Replace Startup Testing

`PrintFlagsFinal` is an inventory tool, not a guarantee that a flag shares identical semantics across every vendor or release. For critical flags:

1. Check the target version's documentation.
2. Run a short-lived JVM with the exact flags and `-version` in a test environment.
3. Record warnings/errors and the exit code.
4. Verify effective values with `PrintFlagsFinal` or `jcmd`.
5. Run the application with a representative workload and measure results.

Do not test unfamiliar flags directly on production command lines. A removed flag can prevent the JVM from starting; an obsolete flag can let the JVM start while ignoring settings operators believe are active.

## 13. Verifying the Exact Vendor and Build

Not every JVM is HotSpot. JDK 27 documentation confirms flags only for the corresponding implementation. `-XX` options are HotSpot-specific and can change across releases.

Before auditing:

~~~shell
java -version
java -XshowSettings:vm -version
~~~

Record:

- Vendor and distribution name.
- Full version string/build number.
- Runtime architecture and operating system.
- Actual collector.
- Container/VM memory limits and CPU quota.
- Sources of options: command line, environment variables, service wrappers, container manifests, or argument files.

Environment variables can inject flags outside visible scripts, such as `JDK_JAVA_OPTIONS` and `JAVA_TOOL_OPTIONS`. Some HotSpot builds also read `_JAVA_OPTIONS`; this is not a portable mechanism, so include it in the audit only if your vendor/runtime supports it. Inspect service configs, Docker/Kubernetes, systemd, application servers, and startup scripts.

### Distinguishing HotSpot from Other Vendor JVMs

- Oracle JDK and OpenJDK HotSpot share the HotSpot foundation but can differ in builds, defaults, and commercial support.
- Some vendors distribute HotSpot with custom patches or options.
- GraalVM has runtime/compiler options per distribution and release.
- OpenJ9 does not use all HotSpot `-XX` flags and has its own option system.

If a flag is unrecognized on one vendor, do not conclude it was deleted from all Java runtimes. Record the scope against the exact implementation tested.

## 14. Project GC/JVM Flag Audit Process

A repeatable audit can follow these steps:

1. **Collect all configuration sources:** startup scripts, containers, service units, environment variables, build/deployment manifests, and argument files.
2. **Record the runtime:** vendor, version, build, OS, architecture, collector, and memory/CPU limits.
3. **Group options:** GC selection, heap sizing, GC logging, verification, Security Manager, JIT/JVMCI, and other flags.
4. **Cross-check release history:** determine the version where flags became deprecated, obsolete, or removed.
5. **Verify on the exact binary:** use `java -version`, `-XX:+PrintFlagsFinal`, and `jcmd VM.flags`.
6. **Classify findings:** supported, deprecated-but-active, obsolete-ignored, removed/error, or vendor-specific.
7. **Select replacements:** use the new name or Unified Logging when a documented replacement exists.
8. **Remove dead flags:** do not keep obsolete flags merely because the JVM still starts.
9. **Run compatibility checks:** start a test process with the final configuration and confirm startup logs show no unexpected warnings/errors.
10. **Re-benchmark:** measure latency, throughput, allocation, heap, pauses, and CPU under representative workloads.
11. **Keep an audit trail:** record JDK build, final command line, effective flags, and measurement results in deployment documentation.

The audit table should resemble:

| Flag / Option | Config Source | Status on Target JDK | Actual Value | Replacement | Decision |
|---|---|---|---|---|---|
| UseZGC | JVM args | Supported | Enabled/Disabled | Not needed unless ZGC selected | Keep if workload benefits |
| ZGenerational | JVM args | Removed since JDK 24 | N/A | Use only UseZGC | Remove |
| Xloggc | JVM args | Deprecated, still active | File path | Xlog | Migrate |
| InitiatingHeapOccupancyPercent | JVM args | Deprecated alias on JDK 27 | G1IHOP value | G1IHOP | Rename |
| UseCompressedClassPointers | JVM args | Obsolete on JDK 27 | Ignored | No controlling flag | Remove |
| java.security.manager=allow | JVM args | Enabling Security Manager causes startup error since JDK 24 | N/A | No replacement | Remove and redesign sandbox |
| UseGraalJIT | JVM args | JVMCI/flag removed from HotSpot JDK 27 | N/A | Separate vendor runtime if needed | Choose supported runtime |

## 15. Tuning Recipes Not to Carry Verbatim to JDK 27

- **Non-generational ZGC:** removed; do not use `-XX:-ZGenerational`.
- **Security Manager policy sandbox:** cannot be re-enabled via system property or startup flag on JDK 27.
- **`AggressiveHeap`:** obsolete and ignored; configure heap explicitly based on workload and memory budget.
- **`UseCompressedClassPointers`:** obsolete; the JVM always compresses class pointers.
- **`InitiatingHeapOccupancyPercent`:** deprecated old alias; use `G1IHOP` if tuning G1 is truly required.
- **`MinHeapFreeRatio=40` and `MaxHeapFreeRatio=70`:** no longer G1 defaults on JDK 27; new defaults are 0 and 100.
- **`PrintGCDetails`, `PrintGC`, `Xloggc`:** migrate to Unified Logging.
- **`UseGraalJIT`/JVMCI flags:** no longer present on HotSpot JDK 27.
- **`noverify`/`Xverify:none`:** removed; no replacement exists to skip bytecode verification.

CMS was removed in JDK 14. If very old configurations still contain `-XX:+UseConcMarkSweepGC` or `-XX:+UseParNewGC`, those are relics predating JDK 23–27 and must be removed; there is no reason to reintroduce them into a modern tuning recipe.

## 16. Pre-Release Checklist for JVM Configurations

- [ ] Recorded exact JVM vendor, distribution, version, and build.
- [ ] Checked all flag sources, including command lines, environment variables, and argument files.
- [ ] Removed non-generational ZGC flags on JDK 24 and later.
- [ ] Removed attempts to enable Security Manager on JDK 24 and later.
- [ ] Removed launcher options removed in JDK 27.
- [ ] Converted removed heap fraction options to supported percentage options.
- [ ] Used `G1IHOP` instead of `InitiatingHeapOccupancyPercent`.
- [ ] Removed `UseCompressedClassPointers` from JDK 27 configurations.
- [ ] Checked JVMCI/Graal flags against the exact runtime distribution.
- [ ] Migrated GC logging to Unified Logging.
- [ ] Verified effective values with `PrintFlagsFinal` and `jcmd`.
- [ ] Checked warnings/errors and exit codes on the exact binary.
- [ ] Re-benchmarked GC/heap flag changes under identical workload and resource limits.
- [ ] Archived the final command line and audit results.

## References

- [JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [JDK 27 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html)
- [JDK 27 Release Notes — GC and JVM changes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Consolidated JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [JDK 27 — Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html)
- [JDK 27 — Diagnostic Tools and jcmd](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [JDK 27 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html)
- [JDK 27 — Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html)
- [JDK 24 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/24/migrate/removed-tools-components.html)
- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474)
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490)
- [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486)
