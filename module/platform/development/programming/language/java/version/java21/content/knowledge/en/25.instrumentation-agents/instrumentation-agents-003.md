# Declaring -javaagent or -agentlib According to Tool Documentation

A monitoring tool, profiler, coverage tool, or debugger may require loading an agent at JVM startup. Before adding an option to the launch command, determine whether the tool requires a **Java agent** or a **native agent**:

- **-javaagent** loads an agent packaged in a JAR and starts it via the Java **premain()** method.
- **-agentlib** loads a native agent library by library name; with JVMTI, the JVM calls the native entry point **Agent_OnLoad()**.
- **-agentpath** also loads a native agent, but explicitly specifies the full path to the library.

These three options cannot be arbitrarily interchanged. Follow the tool's installation documentation precisely, including agent type, path, parameters, and startup order.

## 1. Identify which agent type the tool requires

| Clue in tool documentation | Common option | Required artifact |
|---|---|---|
| Agent JAR, Premain-Class, premain() | -javaagent:<jarpath>[=<options>] | JAR with a manifest declaring the agent class |
| Native library, JVMTI, Agent_OnLoad | -agentlib:<libname>[=<options>] | Native library matching the operating system and architecture |
| Full path to DLL or shared library | -agentpath:<pathname>[=<options>] | Native library file at the specified path |
| Java debugger using JDWP | -agentlib:jdwp=<options> | JDWP agent bundled with the JDK |

A Java agent belongs to the **java.lang.instrument** mechanism. The agent receives an **Instrumentation** object to register transformers or perform instrumentation operations supported by the JVM.

A native agent typically uses the **JVM Tool Interface (JVMTI)**. This is a native interface for tools that need to observe or control JVM state, such as debuggers, profilers, or thread analysis tools.

If the documentation only says "enable agent", check the tool's installation section to find the artifact and agent type. Do not guess the agent type from the filename or swap `-javaagent` for `-agentlib` when the initial command fails.

## 2. Declaring a Java agent with -javaagent

Java 21 launcher syntax:

~~~text
-javaagent:<jarpath>[=<options>]
~~~

- **jarpath** is the path to the agent JAR.
- **options** is the agent-specific option string passed to the premain() method.
- The =<options> part can be omitted if the agent does not need parameters.

Example running a JAR application with an agent:

~~~bash
java -javaagent:tools/metrics-agent.jar=env=prod,interval=10 -jar application.jar
~~~

The agent option must be placed among the JVM options, before the main class name or before -jar application.jar. In the example, the JVM loads metrics-agent before calling the application's main.

Do not place -javaagent after the application JAR name. When placed after -jar application.jar, it is passed to main(String[] args) as an application argument rather than being treated as an agent startup option.

## 3. Agent JAR must declare Premain-Class

An agent JAR launched with -javaagent must have the **Premain-Class** attribute in the main section of its manifest. The value is the fully qualified binary name of the agent class, including the package if any.

Example META-INF/MANIFEST.MF:

~~~text
Manifest-Version: 1.0
Premain-Class: com.example.monitor.MonitorAgent
Can-Redefine-Classes: false
Can-Retransform-Classes: true

~~~

The agent class must declare one of the two valid premain() signatures:

~~~java
package com.example.monitor;

import java.lang.instrument.Instrumentation;

public final class MonitorAgent {
    public static void premain(
            String agentArgs,
            Instrumentation instrumentation
    ) {
        System.out.println("Monitor agent started");
        System.out.println("Options: " + agentArgs);
    }
}
~~~

The JVM prioritizes calling premain(String, Instrumentation). If the class does not have this signature, the JVM tries premain(String). The method must be **public static**. For a Java agent that does not need access to Instrumentation, the signature accepting only String can be used.

If Premain-Class is missing, the agent class fails to load, there is no valid premain method, or premain throws an unhandled error, the JVM aborts startup before calling the application's main.

## 4. Declaring redefine and retransform capabilities only when actually needed

The manifest can declare the following attributes:

| Attribute | Meaning | Default if omitted |
|---|---|---|
| Can-Redefine-Classes | Agent needs capability to redefine loaded classes | false |
| Can-Retransform-Classes | Agent needs capability to retransform loaded classes | false |
| Can-Set-Native-Method-Prefix | Agent needs to set a prefix for native methods | false |

Example:

~~~text
Premain-Class: com.example.monitor.MonitorAgent
Can-Retransform-Classes: true
~~~

Only enable capabilities that the tool actually uses. The JVM may still not support a capability; the agent should check using methods such as **Instrumentation.isRetransformClassesSupported()** or **isRedefineClassesSupported()** before invoking the corresponding operation.

Can-Retransform-Classes: true does not automatically make every class modifiable. Some classes cannot be modified; check **isModifiableClass(Class<?>)** and handle exceptions according to the tool's documentation.

## 5. Passing options to a Java agent

The part after the = sign in -javaagent is passed as a single string to the agentArgs parameter of premain(). The JVM does not define key-value structure, commas, or how this string is parsed; the agent defines its own format.

Example:

~~~bash
java -javaagent:tools/trace-agent.jar=service=orders,level=basic -jar application.jar
~~~

In the example, premain() receives the string:

~~~text
service=orders,level=basic
~~~

If the agent requires a path or value containing spaces, quote the argument according to the shell's rules so the entire option is passed as a single argument. Do not add commas, semicolons, or rename keys on your own if the tool documentation specifies a different format.

## 6. Loading multiple Java agents and startup order

-javaagent can be declared multiple times on the same command. The premain() methods are called in the order the agents appear on the command line, before the application calls main:

~~~bash
java -javaagent:tools/telemetry-agent.jar=service=orders -javaagent:tools/coverage-agent.jar=output=coverage.exec -jar application.jar
~~~

In the example, the telemetry agent starts before the coverage agent. If the first agent modifies class loading or bytecode, subsequent agents may observe results that have already passed through earlier transformers. Ordering can affect instrumentation results; use the order recommended by the tool vendor.

If an agent fails to start during the startup phase, the JVM stops before main. Therefore, when an application fails to start after adding an agent, check for JAR loading errors, manifest issues, agent class name, premain signature, and options before investigating the application's main logic.

## 7. Loading a native agent with -agentlib

A native agent is loaded by library name:

~~~text
-agentlib:<libname>[=<options>]
~~~

The JVM locates the library according to the operating system's naming and path rules:

| Operating system | Example searched filename |
|---|---|
| Linux and POSIX systems | lib<libname>.so |
| macOS | lib<libname>.dylib |
| Windows | <libname>.dll |

For a native library named libprofiler.so on Linux, libname is typically profiler:

~~~bash
java -agentlib:profiler=mode=cpu,interval=10 -jar application.jar
~~~

The JVM must be able to find the library through the platform's native library search mechanism, such as **LD_LIBRARY_PATH** on Linux, **DYLD_LIBRARY_PATH** on macOS, or **PATH** on Windows. Follow the tool's installation instructions to configure the library directory properly.

For a native JVMTI agent, the JVM calls the **Agent_OnLoad(JavaVM*, char*, void*)** entry point in the library at startup. The options string is passed to the agent; format and parsing are defined by the tool. If Agent_OnLoad returns an error code, the JVM terminates startup.

## 8. Using -agentpath when the tool requires an absolute path

~~~text
-agentpath:<pathname>[=<options>]
~~~

Example on Linux:

~~~bash
java -agentpath:/opt/profiler/lib/libprofiler.so=mode=cpu -jar application.jar
~~~

Example on Windows:

~~~powershell
java -agentpath:C:/tools/profiler/profiler.dll=mode=cpu -jar application.jar
~~~

-agentpath loads the same kind of native agent as -agentlib, but uses a full path and does not expand the library name via name-search rules. The path must point to a native file compatible with the running operating system, CPU architecture, and JVM.

## 9. Example JDWP debugger with -agentlib

JDWP is the debugger protocol used in the Java Platform Debugger Architecture. On JDK 21, the JDWP agent can be loaded with -agentlib:jdwp:

~~~bash
java -agentlib:jdwp=transport=dt_socket,server=y,address=127.0.0.1:5005,suspend=n -jar application.jar
~~~

Meaning of the example options:

- transport=dt_socket: uses the socket transport.
- server=y: JVM waits for the debugger to connect.
- address=127.0.0.1:5005: listens on the loopback interface, port 5005.
- suspend=n: does not pause the JVM waiting for the debugger before running the application.

If the tool instructs using suspend=y, the JVM will pause at startup until the debugger connects. Use the exact configuration from your IDE or debugger. Do not expose the debug port to public networks; choose an address and network rules appropriate for the deployment environment.

## 10. How do Java agents and native agents differ?

| Criterion | Java agent | Native JVMTI agent |
|---|---|---|
| Startup option | -javaagent | -agentlib or -agentpath |
| Artifact | JAR | DLL, .so, .dylib, or corresponding native library |
| Startup entry point | premain() | Agent_OnLoad() |
| Primary API | java.lang.instrument.Instrumentation | JVM Tool Interface (JVMTI) |
| Passing options | A single agentArgs string | Native options string |
| Platform dependency | Generally less OS-dependent | Must match OS, architecture, and ABI/runtime |

A tool may provide both a Java agent and a native agent for different purposes. Choose the right type according to the vendor's instructions; do not switch between them just to try fixing a loading error.

## 11. Placing agents in the right position in the launch command

Agent options are JVM options, so they must be placed before the main class, -jar, or -m:

~~~bash
java -Xms1g -Xmx2g -javaagent:tools/monitor.jar -agentlib:jdwp=transport=dt_socket,server=y,address=127.0.0.1:5005,suspend=n -jar application.jar --spring.profiles.active=prod
~~~

In the example:

- -Xms, -Xmx, -javaagent, and -agentlib are JVM options.
- -jar application.jar specifies the application to launch.
- Arguments after application.jar are passed to the application's main.

If the application is launched via a main class or module, the same principle applies: place agent options in the launcher's options section, before the main class or module name.

## 12. Checking configuration when the agent fails to start

When adding an agent prevents the application from starting, check in order:

1. **Agent type**: does the tool documentation require a Java agent, native agent, or debugger?
2. **Path**: does the JAR or native library exist and does the process have read permission?
3. **Platform compatibility**: does the native library match the OS, CPU architecture, and JVM?
4. **Manifest**: does the Java agent JAR have Premain-Class with the exact binary class name?
5. **Entry point**: does the agent class have a valid premain or does the native library have Agent_OnLoad?
6. **Options**: does the argument string match the format specified by the tool?
7. **Command-line position**: is the agent option placed before the main class or -jar?
8. **Agent order**: are there conflicts or ordering dependencies between agents?
9. **Startup logs**: read the JVM messages and the agent's own logs to identify the failing loading step.

For Java agents, manifest or premain errors typically cause the JVM to stop before main. For native agents, library lookup failures, missing native dependencies, or Agent_OnLoad returning an error code can also cause startup to fail.

## 13. Security and operational notes

An agent runs in the same process as the application and can observe or modify bytecode and JVM state according to granted capabilities. A native agent can execute native code with the process's privileges. Therefore:

- Only load agents from trusted vendors and release sources.
- Verify that the JAR file or native library matches the right version and environment.
- Do not include options containing secrets on the command line if they could be exposed via process listings or logs.
- Restrict access permissions to agent files and directories containing native libraries.
- Evaluate performance impact and compatibility before deploying to production.
- Use configurations appropriate for the JDK version; do not copy internal or outdated options from old guides.

## 14. Agent declaration checklist

- [ ] Clearly identify whether the tool requires a Java agent or a native agent.
- [ ] Use -javaagent for an agent JAR with Premain-Class.
- [ ] Use -agentlib for a native library by name or -agentpath for an absolute path.
- [ ] Place agent options before the main class, -jar, or -m.
- [ ] Pass options in the exact format specified by the tool documentation.
- [ ] Verify manifest and premain signature for Java agents.
- [ ] Verify native library matches OS, CPU architecture, and dependencies.
- [ ] Only enable redefine/retransform when the tool needs it and the JVM supports it.
- [ ] Check ordering if loading multiple Java agents.
- [ ] Inspect startup logs if the agent fails to load.
- [ ] Verify agent origin and access permissions before deploying to production.

## References

- [Java SE 21: The java Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html)
- [Java SE 21 API: java.lang.instrument package](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [Java SE 21 API: Instrumentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/Instrumentation.html)
- [Java SE 21: JVM Tool Interface (JVMTI)](https://docs.oracle.com/en/java/javase/21/docs/specs/jvmti.html)
- [Java SE 21 API: ClassFileTransformer](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/ClassFileTransformer.html)
