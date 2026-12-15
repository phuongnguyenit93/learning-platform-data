# Limitations of Checking Third-Party Libraries When Assessing Java Compatibility

## 1. Purpose and Scope

When upgrading an application to a new JDK version, you must determine whether third-party libraries depend on specific JDK APIs, classes, or behaviors. This check helps catch compilation, linkage, and module-system risks early.

`jdeps` is a static dependency analysis tool included with the JDK. It reads bytecode in classes or JARs to construct dependency relationships among classes, packages, and modules. `jdeps` options can help identify references to JDK internal APIs, missing class dependencies, and required modules.

The scope of `jdeps` is limited to what can be inferred from bytecode and the provided inputs. Its results are not a certification that a library is fully compatible with the target JDK. Static analysis must be combined with dependency verification and running tests on the application.

## 2. What Can Be Checked with jdeps

- `--recursive`: expands analysis across resolvable dependencies rather than inspecting only a single artifact directly.
- `--class-path`: provides required JARs or directories when the application uses the classpath.
- `--module-path`: provides modules when the application is resolved via the module path.
- `--jdk-internals`: finds references to JDK internal APIs. This is an important signal because internal APIs carry no compatibility guarantee like publicly supported Java APIs.
- `--missing-deps`: reports unresolved class dependencies within the current input set.
- `--multi-release <version>`: selects the appropriate class version when analyzing a multi-release JAR. The value must match the target Java version; use only when the artifact has a multi-release structure.

Example analyzing an application running on the classpath on Linux or macOS:

```bash
jdeps --recursive --jdk-internals --missing-deps \
  --class-path "lib/a.jar:lib/b.jar" \
  app.jar
```

On Windows, the classpath entry separator is a semicolon (`;`) instead of a colon (`:`). Include on the classpath the full set of libraries the application actually uses. If deploying on the module path, supply the corresponding module path instead of misrepresenting actual execution.

Use `jdeps` from the target JDK for analysis and record the tool version. For multi-release JARs, specify the exact target version with `--multi-release`; analyzing the wrong class variant may yield a report that does not reflect the code loaded in the deployment environment.

## 3. Important Limitations

### 3.1. Incomplete Visibility into Dynamic Class Loading

`jdeps` primarily reads references identifiable in bytecode. Some applications only determine classes or implementations at runtime, for example:

- `Class.forName()` receiving class names from configuration, databases, or user input.
- Reflection or `MethodHandles` constructing calls based on class names, method names, or runtime-computed metadata.
- Frameworks scanning packages, registering plugins, performing dependency injection, or loading providers based on configuration.
- Runtime-generated code, custom classloaders, or plugins loaded from external directories.

References appearing only as strings, configurations, or runtime decisions may not materialize as static dependency edges detectable by `jdeps`. A `uses` or `provides` declaration in a module descriptor can offer useful static information, yet it does not guarantee that all runtime-configured providers and loading paths appear in the report.

Therefore, reporting zero issues does not prove the application loads no additional classes at runtime. Functional flows involving reflection, plugins, providers, and dynamic configuration must be executed.

### 3.2. Incomplete Analysis of Native Code and OS Environment

Java libraries can call native code via JNI, JNA, or another bridge layer. `jdeps` does not replace inspecting native files, OS libraries, CPU architectures, ABIs, environment variables, or native library search paths.

A JAR may show no bytecode dependency issues yet still fail at runtime due to missing native libraries, mismatched architecture, differing native runtime versions, or incompatibility with the target operating system. These aspects must be tested in the actual deployment environment.

### 3.3. Dependency Reports Depend on Input Completeness

`jdeps` only analyzes the artifacts and paths supplied in the command or resolvable by the tool. If dependency JARs, runtime libraries, plugins, application-server-provided libraries, or optional dependencies are missing, the report may show missing dependencies or omit relationships needing review.

Analyzing a single JAR is not equivalent to analyzing the entire application. Determine the resolved dependency graph for the exact profile, scope, and build/deployment environment. In particular, runtime-only dependencies may not be present in the JAR set used at compile time.

### 3.4. Does Not Prove Binary or Behavioral Compatibility

Observing a dependency edge between two classes or packages does not prove that every called method still exists, retains the same signature, or preserves the same behavior in a newer library version. `jdeps` also does not verify API contracts, business results, performance, security, or application correctness.

For instance, a library may still resolve all required classes yet change how it handles TLS, serialization, charsets, timezones, concurrency, or default configurations. These behavioral changes must be caught through vendor release notes and testing on the target JDK.

### 3.5. Does Not Replace Version Verification and Vendor Support Checks

`jdeps` is not a dependency resolver, a vulnerability scanner, or a database of JDK support matrices for individual libraries. It does not confirm whether the artifact version in use is still maintained, has security patches, or is vendor-supported on the target JDK.

Cross-check the actual versions in the dependency graph against release notes, compatibility documentation, and security advisories from the project or library vendor. Having no references to JDK internal APIs does not mean a library is certified for a new Java version.

### 3.6. Repackaged or Transformed Artifacts Can Obscure Tracing

JARs that have been shaded, relocated, obfuscated, or merged from multiple dependencies can alter package names and artifact boundaries compared to the original dependency graph. Classes generated during the build, loaded from outside the package, or substituted via configuration may also fall outside the analyzed set.

With multi-release JARs, different class versions may be chosen depending on the JDK running the application. Analyze the exact target variant with `--multi-release <version>`; analyzing one variant does not represent all JDKs supported by the artifact.

## 4. Reliable Verification Workflow

1. **Lock down the target environment.** Document the JDK version, OS, architecture, deployment model, and whether the application runs on the classpath or module path.
2. **List resolved dependencies.** Extract the dependency tree from the build tool, verifying exact versions, scopes, transitive dependencies, optional dependencies, plugins, and deployment-provided libraries. Retain lockfiles or version manifests for reproducibility.
3. **Analyze with jdeps using complete inputs.** Analyze the application artifact and relevant libraries. Provide the proper classpath or module path; use `--recursive`, `--jdk-internals`, and `--missing-deps` as appropriate. For multi-release JARs, select the exact target version.
4. **Classify each finding.** For missing dependencies, determine whether it is a missing JAR, a runtime-only dependency, an optional dependency, or a dynamic reference. For internal APIs, identify which library originates the reference and find a replacement version using public APIs.
5. **Compile and test on the target JDK.** Run unit tests, integration tests, startup checks, and flows using reflection, plugins, `ServiceLoader`, JNI, or dynamic configuration. Test using the actual built package and a configuration close to deployment.
6. **Verify support and security.** Review release notes, JDK support matrices, maintenance status, and security patches for each critical library. Update dependencies when necessary and re-run all checks.
7. **Preserve evidence.** Record the JDK and `jdeps` versions, commands executed, dependency graph, artifact versions, reports, and test results. This enables comparison during subsequent JDK or library upgrades.

## 5. Interpreting Results

| Result | Correct Interpretation | Action Required |
|---|---|---|
| Reference to JDK internal API | Risk of depending on an API without compatibility guarantees | Identify the artifact and replace with public APIs or an updated library version |
| Missing dependency | Current input set cannot resolve a referenced class | Check classpath/module path, runtime dependencies, and packaging |
| Dependency edge between modules | Tool detected a static dependency relationship | Review module descriptors, module path, and required access permissions |
| No warnings | No issues detected within analysis scope for current inputs | Still test dynamic behavior, native code, version support, and run test suites |

A dependency line in a report does not automatically mean a compatibility error; it indicates a relationship to evaluate. Conversely, a clean report applies only to the bytecode, artifacts, and paths analyzed. Never use `jdeps` results alone to conclude that a library is ready for a new JDK.

## 6. Pre-Conclusion Checklist

- [ ] Used `jdeps` from the target JDK and recorded the tool version.
- [ ] Analyzed the exact application artifact and actual dependency versions.
- [ ] Classpath or module path reflects how the application is deployed.
- [ ] Reviewed `--jdk-internals` and `--missing-deps`.
- [ ] Multi-release JARs analyzed with the exact target Java version.
- [ ] Reflection, plugins, providers, classloaders, and dynamic configuration checked via runtime tests.
- [ ] JNI/JNA, native libraries, target OS, and CPU architecture verified.
- [ ] Vendor support documentation, release notes, and security patches cross-checked.
- [ ] Application compiled and integration-tested on the target JDK.

## 7. Conclusion

`jdeps` is a useful tool for surfacing static dependencies and spotting risks involving internal APIs or unresolved classes. Its main limitation is that it does not execute the application and cannot fully observe runtime class-loading decisions, native code, or behavioral changes.

Evaluating third-party libraries requires combining three sources of evidence: bytecode analysis with `jdeps`, dependency and vendor support policy verification, and application testing on the target JDK and deployment environment. Only when all of these steps pass is there a solid basis to determine compatibility.