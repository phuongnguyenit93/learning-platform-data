# Agent JAR Structure and the Premain-Class Manifest Attribute

## 1. Java Agent Starting Up with the JVM

A Java agent is a component loaded by the JVM to observe or exert controlled influence over the running of an application. Since Java 5, the java.lang.instrument package has provided the standard API for startup agents and the ability to work with class bytecode.

A startup agent is declared in the JAR's manifest using the **Premain-Class** attribute. When launching the JVM with the **-javaagent** option, the JVM locates this class, loads it, and calls the **premain** method before calling the application's **main**.

A minimal agent JAR consists of:

- An agent class with a premain method of the correct signature.
- A manifest with Premain-Class pointing to the full name of the agent class.
- The classes and dependencies that the agent needs at runtime.

An agent JAR can be a regular JAR in terms of packaging structure, but its startup agent role comes from the manifest and the -javaagent option, not from the filename or whether the JAR contains main.

## 2. Directory Structure of a Simple Agent

Project example:

~~~text
startup-agent/
├── src/
│   └── com/
│       └── example/
│           └── agent/
│               └── StartupAgent.java
├── build/
│   ├── classes/
│   └── MANIFEST.MF
└── startup-agent.jar
~~~

After compilation, the agent class must reside at the right package path inside the JAR:

~~~text
com/example/agent/StartupAgent.class
META-INF/MANIFEST.MF
~~~

The class name in the manifest uses the fully qualified class name format, for example **com.example.agent.StartupAgent**. Do not write a .class file path, do not write / instead of dots, and do not add the .class extension.

## 3. Writing a Class with the premain Method

The JVM supports two startup entry point signatures:

~~~java
public static void premain(
        String agentArgs,
        java.lang.instrument.Instrumentation instrumentation)

public static void premain(String agentArgs)
~~~

The two-parameter method takes precedence if the agent provides both. If the two-parameter method is not found, the JVM looks for the one-parameter method. The method must be public static void and reside in the class specified by Premain-Class.

Minimal example:

~~~java
package com.example.agent;

import java.lang.instrument.Instrumentation;

public final class StartupAgent {

    private StartupAgent() {
    }

    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {

        String options = agentArgs == null ? "" : agentArgs;

        System.out.println("[startup-agent] premain invoked");
        System.out.println("[startup-agent] options=" + options);
        System.out.println(
                "[startup-agent] redefine supported="
                + instrumentation.isRedefineClassesSupported());
    }
}
~~~

agentArgs contains the option string passed after the = sign in -javaagent. The agent defines its own syntax and how to parse that string; the JVM does not automatically convert it into a key/value map. If no options are passed, the code should handle null or an empty string.

Instrumentation is the object provided by the JVM to the agent. It indicates the instrumentation capabilities supported by the runtime and allows registering transformers or performing certain class operations within API limits.

## 4. One-Parameter and Two-Parameter Methods

If the agent does not need Instrumentation, a one-parameter entry point can be declared:

~~~java
public static void premain(String agentArgs) {
    System.out.println("Agent options: " + agentArgs);
}
~~~

If both overloads are present:

~~~java
public static void premain(String agentArgs) {
    System.out.println("One-argument entry point");
}

public static void premain(
        String agentArgs, Instrumentation instrumentation) {
    System.out.println("Instrumentation entry point");
}
~~~

The JVM selects the overload with Instrumentation. Do not rely on method declaration order in source. You should choose one signature matching your needs to avoid confusion during maintenance.

If no method has the right signature or the agent class cannot be loaded, startup agent initialization fails. If premain throws an unhandled exception, the JVM treats agent initialization as failed and application startup is aborted. Therefore, premain should perform brief initialization, validate configuration early, and report errors clearly.

## 5. Declaring Premain-Class in the Manifest

Create the MANIFEST.MF file:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.agent.StartupAgent

~~~

Premain-Class is the critical attribute for the JVM to locate the entry point. The manifest must have a trailing blank line ending the main section. The class name must match the package and class packaged inside the JAR.

You can declare additional capabilities that the agent needs:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.agent.StartupAgent
Can-Redefine-Classes: false
Can-Retransform-Classes: false
Can-Set-Native-Method-Prefix: false

~~~

The three capability attributes mean:

| Attribute | Meaning |
| --- | --- |
| Can-Redefine-Classes | The agent needs the ability to redefine already loaded classes |
| Can-Retransform-Classes | The agent needs the ability to retransform already loaded classes |
| Can-Set-Native-Method-Prefix | The agent needs the ability to set a prefix for native methods in certain instrumentation scenarios |

If omitted, the default value is not requesting the corresponding capability. Only set true when the agent actually uses that feature. Actual capabilities still depend on the JVM; check isRedefineClassesSupported(), isRetransformClassesSupported(), and isNativeMethodPrefixSupported() before use.

These capabilities must be requested in the manifest when the JVM loads the startup agent. You cannot arbitrarily elevate instrumentation privileges after premain has started.

Version milestone note: redefine and startup transformers belong to the instrumentation foundation since Java 5; retransformation and the Can-Retransform-Classes capability were added in Java 6. The one-parameter transformer registration example earlier is compatible with Java 5. To register a transformer that can be invoked again during retransform, use the addTransformer(transformer, true) overload on supported runtimes and only when the manifest requests the corresponding capability.

## 6. Distinguishing Premain-Class from Main-Class

The two attributes serve two different mechanisms:

| Attribute | Used By | Target Method |
| --- | --- | --- |
| Premain-Class | JVM when the JAR is specified with -javaagent | premain(...) |
| Main-Class | Launcher when the JAR is run with java -jar | public static void main(String[] args) |

An application JAR can have Main-Class; an agent JAR has Premain-Class. A JAR can declare both if it genuinely needs both roles, but -javaagent still uses Premain-Class, while -jar uses Main-Class.

Do not use Main-Class instead of Premain-Class. If a JAR only has Main-Class and is passed to -javaagent, the JVM has no valid startup agent entry point.

## 7. Packaging the Agent JAR

Assuming the source is at src/com/example/agent/StartupAgent.java, compile into the build directory:

~~~bash
javac -d build/classes src/com/example/agent/StartupAgent.java
~~~

Package the class together with the manifest:

~~~bash
jar cfm startup-agent.jar build/MANIFEST.MF -C build/classes .
~~~

In the syntax above:

- c: create a new archive.
- f: specify the JAR filename.
- m: take the manifest from the provided file.
- -C build/classes .: change to the class output directory and add the contents of that directory.

If using a build tool such as Maven or Gradle, configure the manifest in the JAR packaging section of the build tool so the artifact can be built reproducibly. Regardless of the method used, the result must still have META-INF/MANIFEST.MF with the exact Premain-Class.

## 8. Inspecting JAR Contents and Manifest

After packaging, inspect the list of entries:

~~~bash
jar tf startup-agent.jar
~~~

The result needs to contain at least:

~~~text
META-INF/
META-INF/MANIFEST.MF
com/
com/example/
com/example/agent/
com/example/agent/StartupAgent.class
~~~

You can extract the manifest to inspect:

~~~bash
jar xf startup-agent.jar META-INF/MANIFEST.MF
~~~

Open META-INF/MANIFEST.MF and confirm:

- Manifest-Version is present.
- Premain-Class is present.
- The class name matches the packaged package and class.
- Capabilities are enabled only when the agent needs them.
- No manifest lines are broken/merged incorrectly due to encoding/format.

JAR manifests follow specific formatting rules: each header has the form Name: Value, and long headers are continued on the next line starting with a single space. Always leave a blank line ending the main section. Use the jar tool to create or inspect manifests instead of manually assembling archive bytes.

## 9. Launching the Application with -javaagent

When running the application, place the -javaagent option before -jar or before the main class name:

~~~bash
java -javaagent:startup-agent.jar -jar application.jar
~~~

Pass options to the agent using the = sign:

~~~bash
java -javaagent:startup-agent.jar=mode=observe,level=basic -jar application.jar
~~~

In the example, the entire string mode=observe,level=basic is passed into agentArgs. The agent defines for itself which commas, equals signs, or syntax have meaning.

If using classpath:

~~~bash
java -javaagent:startup-agent.jar=mode=observe -cp application.jar com.example.app.Main
~~~

JAR paths with spaces need to be quoted according to the shell in use. On Windows, macOS, and Linux, quoting rules depend on the command shell; the goal is for the JVM to receive the entire path value as a single -javaagent argument.

## 10. Startup Order and Multiple Agents

A startup agent runs before the application's main. This is the right time to:

- Read agent configuration.
- Check JVM capabilities.
- Register ClassFileTransformer.
- Initialize counters, metrics, or observation hooks needed before application classes are loaded.

If the command line has multiple -javaagent options, the JVM invokes premain in the order the agents are specified. Therefore, the order can affect transformers and the bytecode changes agents make.

Agents should avoid initializing too many heavy components in premain, avoid creating circular dependencies with application classes, and not assume the application's logging framework is ready. An agent initialization error can prevent the application from starting.

## 11. Registering ClassFileTransformer from premain

A common task of a startup agent is registering a transformer to observe or transform bytecode when classes are loaded:

~~~java
package com.example.agent;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;

public final class StartupAgent {

    private StartupAgent() {
    }

    public static void premain(
            String agentArgs,
            Instrumentation instrumentation) {

        instrumentation.addTransformer(new AuditTransformer());
    }
}
~~~

A transformer must implement ClassFileTransformer. For an example that only observes class names and does not modify bytecode:

~~~java
package com.example.agent;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.IllegalClassFormatException;
import java.security.ProtectionDomain;

public final class AuditTransformer
        implements ClassFileTransformer {

    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer)
            throws IllegalClassFormatException {

        if (className != null
                && className.startsWith("com/example/app/")) {
            System.out.println("[agent] loading " + className);
        }

        return null;
    }
}
~~~

Returning null means the transformer does not provide replacement bytecode. This example only illustrates the registration point and class observation; to actually transform bytecode, you need to produce a valid class file and comply with the JVM verifier rules.

The className parameter uses internal form with / slashes, not dotted Java names. Do not assume this parameter is always non-null in all situations. The transformer needs to handle errors and avoid slowing down class loading.

## 12. Instrumentation Capabilities in the Manifest

Premain-Class specifies the entry point; capability attributes declare the capabilities the agent needs to use.

### Can-Redefine-Classes

If enabled and supported by the JVM, the agent can use Instrumentation.redefineClasses() to replace the bytecode of loaded classes with a new definition within JVM limits. Redefinition does not allow arbitrary changes to class structure, such as adding/removing fields or instance methods in ways not supported by the JVM.

### Can-Retransform-Classes

If enabled and supported by the JVM, the agent can request Instrumentation.retransformClasses() to re-run the transformer chain on loaded classes. Transformers must be registered with the appropriate retransformation capability.

### Can-Set-Native-Method-Prefix

This capability supports certain instrumentation techniques related to native methods. Only request it when the agent actually implements the corresponding feature; this is not an attribute to enable for an agent that only observes classes.

Check at runtime before using:

~~~java
if (instrumentation.isRetransformClassesSupported()) {
    // Có thể thiết kế luồng retransform nếu manifest đã yêu cầu capability.
}

if (instrumentation.isRedefineClassesSupported()) {
    // Có thể thiết kế luồng redefine nếu manifest đã yêu cầu capability.
}
~~~

Do not enable all capabilities out of habit. Least privilege makes the agent easier to deploy, reduces compatibility risks, and makes the actually required functionality clear.

## 13. Premain-Class and Agent-Class

Premain-Class is for startup agents loaded via -javaagent. Java Instrumentation also defines Agent-Class for agents loaded into a running JVM via the attach mechanism; the entry point for that type is agentmain(...).

| Attribute | Load Time | Entry Point |
| --- | --- | --- |
| Premain-Class | When the JVM starts with -javaagent | premain(...) |
| Agent-Class | When an agent is attached to a running JVM | agentmain(...) |

The two mechanisms have different lifecycles and deployment conditions. This lesson focuses on startup agents because Premain-Class is the required entry point when using -javaagent. Dynamic attach also depends on the attach mechanism, process permissions, and runtime policies; it is not a replacement for explicit startup configuration.

One JAR can declare both attributes if it needs to support both startup and attach, but it must properly provide both premain and agentmain with signatures specified by the Instrumentation API.

## 14. Agent Dependencies and Class Loading

The agent class must be loaded by the JVM through the system class loader. Therefore, classes the agent depends on must be visible from this loader.

Common packaging approaches:

- Package the agent class and appropriate dependencies in the same JAR according to a valid package structure.
- Place dependencies on the process classpath in a controlled deployment manner.
- Declare dependency JARs via the appropriate manifest/classpath mechanism if the environment requires it.

A JAR nested inside another JAR does not automatically become part of the classpath just by being packaged. If the agent needs third-party libraries, explicitly verify that the class loader can find those libraries when premain runs.

Avoid bundling duplicate classes belonging to the JDK or standard APIs such as java.lang.instrument. Do not attempt to place classes from platform namespaces into the agent JAR to override JDK classes.

## 15. Diagnosing Agent Loading Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| JVM reports agent JAR not found | Wrong path or read permissions | Check the path passed to -javaagent |
| Premain-Class not found | Manifest missing attribute or wrong name | Check META-INF/MANIFEST.MF |
| Agent class not found | Wrong package/path or class not packaged | Use jar tf to check the .class entry |
| Dependency not found | Dependency not visible to system class loader | Check classpath and packaging |
| premain not found | Wrong signature, missing public static, or wrong name | Check the one/two-parameter signature |
| Agent initialization fails and JVM stops | premain throws exception or agent cannot load | Read startup errors and agent logs |
| Capability not supported | JVM does not provide requested capability | Check manifest and is...Supported() methods |
| Transformer does not see expected class | Class already loaded before registration, wrong name filter, or different class loader | Register early, check internal class name and loader |
| Running java -jar agent.jar reports missing main | Agent JAR has no Main-Class | Run application with -javaagent:agent.jar |

When debugging, check in order: command line, JAR file, manifest, class entry, dependencies, premain signature, and then investigate instrumentation logic.

## 16. Workflow for Creating and Verifying a Startup Agent

A practical workflow:

1. Create the agent class with public static premain(String, Instrumentation).
2. Compile classes and dependencies into the output directory.
3. Create a manifest with Manifest-Version and Premain-Class.
4. Declare only necessary capabilities.
5. Package with jar cfm.
6. Verify jar tf and manifest in the artifact.
7. Run the application with -javaagent:...
8. Confirm logs in premain appear before logs from main.
9. Verify the agent runs on the exact target JDK and deployment environment.

Do not judge success solely on the JAR file being created. The artifact must be loaded by the JVM, the entry point must be invoked, and the agent functionality must work in the target runtime.

## 17. Common Mistakes

| Error | Consequence | How to Handle |
| --- | --- | --- |
| Missing Premain-Class | JVM cannot find the startup entry point | Declare it in the main manifest section |
| Writing Premain-Class as a .class path | Does not match class name the JVM needs to load | Use the fully qualified class name |
| Wrong package path inside JAR | Class loader cannot find the agent class | Package into the exact directory matching the package |
| Only declaring Main-Class | -javaagent does not use this entry point | Declare Premain-Class separately |
| Using wrong premain signature | JVM cannot invoke the entry point | Use public static void with one of the two valid signatures |
| Assuming agentArgs is already parsed into a map | Agent receives raw string | Define your own parser and validate options |
| Enabling all capabilities | Adds unnecessary runtime requirements | Enable only capabilities the agent actually uses |
| Registering transformer too late | Misses already loaded classes | Register immediately inside premain |
| Throwing exception from premain | JVM aborts startup process | Validate config, handle errors intentionally, and report cause |
| Using dependencies only inside a nested JAR | System class loader cannot find them automatically | Package or configure classpath explicitly |
| Confusing Agent-Class with Premain-Class | Using wrong lifecycle | Use Premain-Class for -javaagent |

## 18. Self-Check Exercises

### Exercise 1: Role of Premain-Class

What does the Premain-Class attribute tell the JVM?

**Answer:** The full name of the startup agent class containing the premain method for the JVM to invoke when loading the JAR via -javaagent.

### Exercise 2: Supported Signatures

What are the two valid startup entry point signatures?

**Answer:** public static void premain(String, Instrumentation) and public static void premain(String). The JVM prefers the two-parameter signature if present.

### Exercise 3: Main-Class

Can Main-Class replace Premain-Class when using -javaagent?

**Answer:** No. Main-Class is for the java -jar launcher; -javaagent looks for Premain-Class.

### Exercise 4: Agent Arguments

With -javaagent:monitor.jar=mode=observe, which string is passed into agentArgs?

**Answer:** The string mode=observe. The agent parses this content itself.

### Exercise 5: Manifest Capabilities

Should Can-Retransform-Classes: true be set for every agent?

**Answer:** No. Enable it only when the agent needs retransformation and the runtime supports that capability.

### Exercise 6: Startup Order

Does premain run before or after the application's main?

**Answer:** Before main. This is the point where the agent can register transformers before most application classes are loaded.

### Exercise 7: Dynamic Attach

Do Agent-Class and agentmain replace Premain-Class and premain?

**Answer:** No. They serve dynamic attach into a running JVM; startup agents use Premain-Class and premain.

### Exercise 8: Inspecting the JAR

What are two things to check after packaging an agent JAR?

**Answer:** Check that the manifest has the right Premain-Class and check that the agent class actually exists in the JAR at the corresponding package path.

## 19. Reference Documentation

- [Java SE 25 API — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): agent API, transformer, redefine, and retransform.
- [Java SE 25 API — ClassFileTransformer](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html): class file transformation contract.
- [Java SE 25 API — Package java.lang.instrument](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/package-summary.html): startup agent, manifest, and lifecycle.
- [Java SE 25 Tools — java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): -javaagent option.
- [JAR File Specification — Manifest](https://docs.oracle.com/en/java/javase/25/docs/specs/jar/jar.html): JAR and manifest structure.

**Key takeaway:** A startup agent is activated with -javaagent; the JVM reads Premain-Class in the manifest and invokes premain before main. Package the right class path and manifest, check dependencies, request only necessary capabilities, and then verify the agent is actually loaded on the target JDK.
