# Configuring Native Access Permissions for Classpath or Named Modules by Target JDK

**Native access** is the permission that allows a Java module to perform operations interacting with code or data outside the JVM. This permission governs operations that can bypass some of Java's safety guarantees, such as calling restricted methods in the Foreign Function & Memory (FFM) API, declaring JNI methods, or loading native libraries.

The **--enable-native-access** option was introduced alongside the final FFM API in Java 22. Starting in JDK 24, JEP 472 expanded the native access policy to cover JNI as well. Therefore, when configuring an application, you need to distinguish JDK 22–23 from JDK 24 and later, as well as determine whether native-calling code resides on the classpath or in a named module.

## 1. What Does Native Access Control?

Native access allows Java code to cross the JVM boundary to work with native libraries or off-runtime memory. These operations are useful when integrating C/C++ libraries, drivers, cryptography systems, image processing, databases, or software needing direct hardware interaction.

Operations that may require native access include:

- Calling restricted methods in the FFM API, such as **Linker.downcallHandle(...)**, **Linker.upcallStub(...)**, **SymbolLookup.libraryLookup(...)**, **MemorySegment.reinterpret(...)**, or **AddressLayout.withTargetLayout(...)**.
- Declaring and using Java methods with the **native** keyword via JNI on JDK 24 and later.
- Loading native libraries with **System.load(...)** or **System.loadLibrary(...)** under the JNI policy from JDK 24 onward.
- Granting native access to dynamically created modules via **ModuleLayer.Controller.enableNativeAccess(...)**. This method is itself a restricted method.

Not every FFM operation requires this permission. Creating a segment with **Arena.allocate(...)**, creating a heap segment with **MemorySegment.ofArray(...)**, or reading/writing a valid segment with **get(...)** and **set(...)** does not by itself require enabling native access. Permission is checked when the program invokes operations in the restricted category or performs native access under the JDK's policy.

Nor is native access a mechanism for granting file, network, or OS permissions. It solely controls whether a Java module is allowed to perform native operations within the JVM policy's scope.

## 2. How the Policy Changes Across JDK Versions

| Runtime Version | Native Access Scope | Default Behavior and Configuration |
|---|---|---|
| **JDK 22–23** | Policy applies to restricted methods of the FFM API. JNI is not yet included in JEP 472's native access restrictions. | Calling a restricted method emits a warning by default. Use **--enable-native-access** to grant permission and suppress warnings for selected modules. Once this option is specified, modules not on the list calling restricted methods receive **IllegalCallerException**. |
| **JDK 24 and later** | JEP 472 extends native access to JNI, including declaring native methods and loading native libraries; FFM restricted methods remain within this scope. | Defaults to **--illegal-native-access=warn**: ungranted operations still execute and emit at most one warning per module. You can use **deny** to turn ungranted access into **IllegalCallerException**. |
| **JDK 25 LTS and JDK 27** | Applies the JDK 24+ policy. | Use **--enable-native-access** to explicitly declare modules requiring permission. Use **--illegal-native-access=deny** during upgrade testing; JDK 27 documentation marks this option for removal in a future release. |

Two points to remember when upgrading:

1. **--enable-native-access** specifies which modules are permitted to use native access.
2. **--illegal-native-access** (from JDK 24) specifies how the JVM handles a module performing native access without permission.

In JDK 24 and later, the default **warn** mode still allows the operation to proceed. The warning indicates that the application relies on permission not yet explicitly declared. When switched to **deny**, that same operation throws **IllegalCallerException**.

Do not pass **--illegal-native-access** to JDK 22 or JDK 23 because those releases do not support that option.

## 3. Configuration for Applications Running on the Classpath

Code running on the classpath belongs to the **unnamed module**. The special value **ALL-UNNAMED** grants native access to all code belonging to unnamed modules in the process.

### Running Directly on the Classpath

~~~shell
java --enable-native-access=ALL-UNNAMED -cp "<classpath>" com.example.Main
~~~

Replace **<classpath>** with the application's list of directories and JARs. The classpath element separator is a semicolon on Windows and a colon on Linux/macOS.

Example running an application packaged as an executable JAR:

~~~shell
java --enable-native-access=ALL-UNNAMED -jar app.jar
~~~

JVM options must be placed before **-cp**, **-jar**, the main class name, or module launch options. If placed after the class name or JAR name, the argument may be passed to the program instead of being interpreted by the JVM as an option.

### When to Use ALL-UNNAMED?

Use **ALL-UNNAMED** when code needing native access resides on the classpath, for example:

- Java applications not using the module path.
- FFM/JNI libraries placed in a dependency directory on the classpath.
- Executable JARs run with **java -jar**.
- Framework applications packaging multiple dependencies into a single JAR where those classes belong to the unnamed module.

**ALL-UNNAMED** grants permission to all code on the process's classpath, including third-party dependencies. If only one library needs native access, this scope is broader than necessary. Whenever possible, move that library alone onto the module path to grant permission by module name.

### Granting Permission via an Executable JAR Manifest

For an executable JAR run on the classpath, you can add the following attribute to the main attributes section of the manifest file:

~~~text
Manifest-Version: 1.0
Main-Class: com.example.Main
Enable-Native-Access: ALL-UNNAMED

~~~

When launched with **java -jar app.jar**, the JVM reads the manifest attribute and grants native access to code on the classpath. The **Enable-Native-Access** attribute only accepts the value **ALL-UNNAMED**; do not use named module names here.

If manifest configuration does not fit how the application is packaged, pass the option directly in the launch command or the deployment environment's launcher configuration.

## 4. Configuration for Named Modules

Code loaded from the module path with an explicit module name is called a **named module**. When granting native access, use the exact module name declared in **module-info.java** or the automatic module name derived by the JVM.

Example module structure:

~~~text
mods/
  com.example.app.jar
  com.example.nativebridge.jar
~~~

Suppose:

- **com.example.app** is the application module, containing code calling FFM restricted methods.
- **com.example.nativebridge** is a module containing classes declaring JNI native methods or loading native libraries.

You can grant permission to both modules:

~~~shell
java --enable-native-access=com.example.app,com.example.nativebridge --module-path mods --module com.example.app/com.example.Main
~~~

Module names are comma-separated, not package names or main class names. You can grant permission to one module or multiple modules at once.

### Selecting the Right Modules to Grant Permission

Grant permission to the modules that actually perform native access:

- If code in **com.example.app** calls **Linker.downcallHandle(...)**, module **com.example.app** needs native access.
- If a class in **com.example.nativebridge** declares **native** methods or loads a JNI library, module **com.example.nativebridge** needs native access from JDK 24 onward.
- If another module also directly calls restricted methods or performs native access, add that module to the list.

Do not assume you only need to grant permission to the module containing **main()**. Where the code calling restricted methods or performing JNI resides determines which module needs permission.

### Determining the Automatic Module Name

A JAR without **module-info.class** placed on the module path is treated as an automatic module. Its module name is derived from the JAR filename unless the JAR declares the **Automatic-Module-Name** attribute.

Use the following command to check the actual module name:

~~~shell
jar --describe-module --file libs/native-bridge.jar
~~~

For example, if the output shows the automatic module name is **native.bridge**, you can grant permission with:

~~~shell
java --enable-native-access=native.bridge --module-path mods --module com.example.app/com.example.Main
~~~

Placing a dependency on the module path does not require the JAR to have a **module-info.java**. However, you must verify its module name and dependency relationships to configure permissions accurately.

## 5. Key Differences When Configuring JDK 22 vs. JDK 24+

### JDK 22–23: Scope of FFM Restricted Methods

In JDK 22, native access is used to control calling restricted methods of the FFM API. If an application runs on the classpath and calls restricted methods, you can grant permission as follows:

~~~shell
java --enable-native-access=ALL-UNNAMED -cp app.jar com.example.Main
~~~

If the application runs under a named module:

~~~shell
java --enable-native-access=com.example.app --module-path mods --module com.example.app/com.example.Main
~~~

If a module not in the granted list calls a restricted method when this option is present, the JVM throws **IllegalCallerException**. Therefore, identify all modules using FFM restricted methods before specifying the list.

If the option is omitted, JDK 22 emits a warning by default when restricted methods are called. This is a warning about sensitive operations, not proof that every FFM operation is dangerous or requires native access.

### JDK 24 and Later: Both FFM and JNI Are Covered by the Policy

Starting in JDK 24, JEP 472 brings JNI usage under the native access policy. Consequently, applications using **native** methods or loading native libraries must also configure permissions for the corresponding modules.

Command to run a classpath application on JDK 24+:

~~~shell
java --enable-native-access=ALL-UNNAMED -cp app.jar com.example.Main
~~~

Command to run a module-path application:

~~~shell
java --enable-native-access=com.example.app,com.example.nativebridge --module-path mods --module com.example.app/com.example.Main
~~~

If a module has not been granted permission, the default **warn** mode allows the operation to proceed and warns at most once for that module. When testing with **deny**, ungranted operations fail:

~~~shell
java --illegal-native-access=deny -cp app.jar com.example.Main
~~~

When the application needs certain modules granted permission, combine both options:

~~~shell
java --enable-native-access=com.example.app,com.example.nativebridge --illegal-native-access=deny --module-path mods --module com.example.app/com.example.Main
~~~

**deny** mode is useful for discovering unconfigured dependencies or modules. Do not treat **--illegal-native-access=allow** as a fix for missing permission configurations in production; find the module performing the operation and grant permission with the appropriate scope. On JDK 27, the **--illegal-native-access** option still exists, though documentation marks it for future removal, so use it as a verification tool during migration.

## 6. Configuring Native Access in Application Runtime Environments

Native access is a JVM runtime option. Adding it only to the **javac** command does nothing to grant permission when the application runs. You must pass the option to the exact Java process executing FFM/JNI code.

### Maven Surefire

If tests run on the classpath, add JVM arguments to the forked test process:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <argLine>--enable-native-access=ALL-UNNAMED</argLine>
    </configuration>
</plugin>
~~~

When tests run on JDK 24 or later, you can add **--illegal-native-access=deny** to find modules performing native access without permission:

~~~xml
<argLine>--enable-native-access=ALL-UNNAMED --illegal-native-access=deny</argLine>
~~~

If tests run on named modules, replace **ALL-UNNAMED** with the comma-separated list of module names needing permission.

### Gradle Test

For tests running on the classpath:

~~~groovy
tasks.withType(Test).configureEach {
    jvmArgs("--enable-native-access=ALL-UNNAMED")
}
~~~

On JDK 24 and later, add strict verification mode in the test configuration:

~~~groovy
tasks.withType(Test).configureEach {
    jvmArgs(
        "--enable-native-access=ALL-UNNAMED",
        "--illegal-native-access=deny"
    )
}
~~~

If your build configuration has both unit tests and integration tests running in separate JVMs, you must pass the permission to each process requiring native access. Configuring the Gradle or Maven JVM does not automatically configure production processes launched in another environment.

### Environment Variable JDK_JAVA_OPTIONS

You can pass options to the Java launcher via the **JDK_JAVA_OPTIONS** environment variable:

~~~shell
JDK_JAVA_OPTIONS="--enable-native-access=ALL-UNNAMED"
~~~

In PowerShell:

~~~powershell
$env:JDK_JAVA_OPTIONS = "--enable-native-access=ALL-UNNAMED"
~~~

The launcher prepends these options to the command line of **java** invocations in that environment. This is useful when a deployment platform makes modifying launch commands difficult, though it can affect multiple Java applications or tools running in the same environment. In systems with multiple services, per-service configuration is usually easier to control.

## 7. Checking Which Modules Need Native Access

Starting in JDK 24, the **jnativescan** tool can analyze JARs on the classpath or module path to locate restricted method calls and **native** method declarations.

Scan a classpath application:

~~~shell
jnativescan --class-path app.jar --release 27 --print-native-access
~~~

Scan a module path, starting from the application module and its dependencies:

~~~shell
jnativescan --module-path mods --add-modules com.example.app --release 27 --print-native-access
~~~

Replace **27** with the planned target runtime version. For JDK 25 LTS, use **--release 25** so the tool checks against JDK 25's set of restricted methods.

The output of **--print-native-access** is the list of modules using native functionality. If a JAR is scanned from the classpath, the tool prints **ALL-UNNAMED**. If the JAR is a named module or automatic module on the module path, the output displays the corresponding module name.

You can omit **--print-native-access** to view a more detailed tree showing JARs, classes, and methods that use restricted methods or **native** declarations. Static analysis tools help identify modules to inspect, though they do not replace integration tests for dynamically constructed call paths or runtime-configured loading.

## 8. Choosing the Permission Scope

| Deployment Type | Recommended Configuration |
|---|---|
| Pure classpath application | **--enable-native-access=ALL-UNNAMED** |
| Modular application, one module calling FFM restricted methods | **--enable-native-access=com.example.app** |
| Modular application, multiple modules with native functionality | **--enable-native-access=com.example.app,com.example.nativebridge** |
| Unmodularized dependency placed on the module path | Use the actual automatic module name |
| Executable JAR run with **java -jar** | Command-line option or manifest **Enable-Native-Access: ALL-UNNAMED** |
| JDK 24+ preparing for upgrade | Grant needed permissions and run tests with **--illegal-native-access=deny** |

Grant permission only to the modules that need it. **ALL-UNNAMED** is convenient for classpath applications but broad in scope, as every library on the classpath belongs to the unnamed module. When a native dependency is standalone, consider moving that JAR to the module path to restrict permission to its automatic module or named module.

## 9. Misconceptions to Avoid

| Misconception | Correct Understanding |
|---|---|
| Enabling **--enable-preview** to use FFM | The FFM API has been final since JDK 22; native access is a separate policy, not a preview feature. |
| Using **--add-opens** or **--add-exports** instead of native access | Those two options adjust package/module accessibility; they do not grant native access. |
| Using **--illegal-access** to handle JNI/FFM warnings | **--illegal-access** belonged to the old reflective access mechanism; native access policy uses **--enable-native-access** and, from JDK 24, **--illegal-native-access**. |
| Only granting permission to the module containing **main()** | You must identify the modules that actually call restricted methods, declare native methods, or load native libraries. |
| Thinking **ALL-UNNAMED** includes named modules | This value applies only to code on the classpath. Named modules must be specified by module name. |
| Thinking adding **--enable-native-access** to **javac** is enough | This is a runtime configuration; it must be passed to the JVM running the application or tests. |
| Ignoring default warnings on JDK 24+ | Warnings indicate that a module lacks explicit permission; test with **--illegal-native-access=deny** and update configuration. |

## 10. Deployment and Upgrade Workflow

1. **Determine the runtime version.** Check the actual JDK used to run services, tests, and containers. Do not rely solely on the compiler version on a developer machine.
2. **Locate native functionality usage.** Check FFM restricted methods, JNI native method declarations, and calls to **System.load(...)** or **System.loadLibrary(...)**.
3. **Identify modules containing native code.** Distinguish unnamed modules on the classpath, named modules, and automatic modules on the module path.
4. **Grant narrow permissions.** Use **ALL-UNNAMED** for the classpath when necessary; use a list of module names for modular applications.
5. **Verify on JDK 24+.** Run **jnativescan** and run integration tests with **--illegal-native-access=deny** to find undeclared permissions.
6. **Synchronize runtime configuration.** Update service launch commands, test configurations, containers, or custom runtimes. Verify both production and test environments.
7. **Re-evaluate after JDK upgrades.** The list of restricted methods and native access policy may change across releases; consult the target JDK's documentation.

Do not grant native access globally just to silence warnings without knowing which libraries need permission. Native code can crash the JVM or corrupt memory if misused. Identifying modules, granting permission intentionally, and testing under strict policy makes JDK upgrades much easier to control.

## Official References

- [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): JNI policy changes starting in JDK 24.
- [The java Command — JDK 22](https://docs.oracle.com/en/java/javase/22/docs/specs/man/java.html): **--enable-native-access** syntax and behavior on JDK 22.
- [The java Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): native access syntax, **--illegal-native-access**, and current launcher options.
- [Restricted Methods — JDK 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html): list of FFM restricted methods, granting permissions, and choosing module scopes.
- [Migrating from JDK 8 to Later JDK Releases — JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): preparing applications for the native access policy and inspection tools.
- [The jnativescan Command — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jnativescan.html): analyzing JARs, module paths, and finding modules using native functionality.
- [Java Native Interface Specification — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/jni/intro.html): JNI overview and native access requirements.
- [JAR File Specification — JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/jar/jar.html): the **Enable-Native-Access** manifest attribute.
