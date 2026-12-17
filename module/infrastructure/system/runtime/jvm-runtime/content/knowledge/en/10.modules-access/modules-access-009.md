# Separating Module Access Boundaries from Operating System Security Mechanisms

The Java Platform Module System (JPMS) helps organize applications into modules with explicitly declared dependencies and published APIs. One module can read another module, use exported packages, and allow frameworks deep reflective access via opened packages. These rules establish encapsulation boundaries at the Java level.

However, a module is not an independent process and is not an operating system sandbox. Modules within the same JVM run inside the same process, share the same address space, and share the privileges of the OS account running that process. If a module calls `Files.readString()`, opens a socket, or invokes native code, the operating system checks the permissions of that process. JPMS does not grant each module its own UID, token, ACL, or isolated memory region.

To protect an application properly, apply the right control layer: JPMS to restrict APIs and encapsulate Java types; the operating system or deployment platform to restrict access to resources, processes, networks, and memory. When untrusted plugin code must be executed, the security boundary must reside at a process or sandbox enforced by the operating system rather than relying solely on `module-info.java`.

## 1. Two Types of Boundaries Serving Two Different Purposes

JPMS and operating system security mechanisms answer different questions:

| Question | JPMS / Java Access Control | Operating System |
|---|---|---|
| Which module may read which module? | `requires`, readability | Does not manage Java module concepts |
| Which package is published to other modules? | `exports` | Does not manage Java packages |
| Can a framework reflect on non-public members? | `opens`, reflection access rules | Does not govern Java reflection permissions |
| Can the process read a file on disk? | JPMS does not grant file permissions | UID/GID, ACLs, tokens, sandboxes, and system policies |
| Can the process open a network connection? | Module access does not govern socket permissions | Firewalls, network namespaces, network policies, and OS privileges |
| Can native code read/write process memory? | Java encapsulation cannot protect against all native accesses | Process boundaries and OS memory protection |
| CPU and RAM limits | Not a function of module descriptors | Cgroups, Job Objects, quotas, and OS schedulers |

JPMS is a structural and encapsulation mechanism at the Java runtime level. The operating system enforces permissions on processes and resources. The two layers complement each other, but do not replace each other.

~~~mermaid
flowchart TB
    subgraph OS["Operating system / deployment environment"]
      direction TB
      P["JVM Process<br/>single PID, single OS identity"]
      subgraph JVM["Single JVM"]
        direction LR
        M1["Module A"]
        M2["Module B"]
        M3["Module C"]
        M1 -->|"reads / accesses exported APIs"| M2
        M2 -->|"reads / accesses exported APIs"| M3
      end
      RES["Files • sockets • CPU • RAM • devices"]
      P --> JVM
      P -->|"uses process privileges"| RES
    end
~~~

Modules inside a JVM can be restricted from accessing one another's types and packages. Yet they do not possess separate PIDs, OS accounts, or address spaces. OS permissions are applied to the JVM process whenever it requests operations on system resources.

## 2. What Does JPMS Control?

JPMS was officially introduced in Java 9. Each named module can declare:

- Which modules it depends on using `requires`.
- Which packages are exposed to other modules using `exports`.
- Which packages are opened for deep reflection using `opens`.
- Which services the module provides or consumes using `provides` and `uses`.

Example structure:

~~~text
src/
  com.acme.billing/
    module-info.java
    com/acme/billing/api/InvoiceService.java
    com/acme/billing/internal/InvoiceRepository.java
  com.acme.application/
    module-info.java
    com/acme/application/Main.java
~~~

The billing module can publish its API while keeping internal packages closed:

~~~java
module com.acme.billing {
    exports com.acme.billing.api;
}
~~~

The application module declares its dependency:

~~~java
module com.acme.application {
    requires com.acme.billing;
}
~~~

Application code can use public types in the `com.acme.billing.api` package. The `com.acme.billing.internal` package is not exported, so the application module cannot use public APIs in that package via normal access.

This creates clear API boundaries, reduces coupling to implementation details, and allows frameworks or libraries to evolve internally without maintaining every class as a public API.

## 3. Readability: Which Module Can Read Which?

A module can only use types from another module when it reads the module providing those types. Merely declaring `exports` in the source module is not enough; the target module must also have an appropriate readability relationship.

Directive:

~~~java
module com.acme.application {
    requires com.acme.billing;
}
~~~

`requires` establishes a read relationship from `com.acme.application` to `com.acme.billing`. It does not automatically open every package of billing.

Some variants:

| Directive | Meaning |
|---|---|
| `requires module.name;` | The current module reads the named module and depends on it during resolution. |
| `requires transitive module.name;` | The dependent module is also read by modules reading the current module under transitive rules. |
| `requires static module.name;` | Compile-time dependency that may not be required at runtime if not used in linkage requirements. |

`requires transitive` is useful when the current module's public API exposes types from another module. `requires static` is commonly used for annotations or optional APIs needed only at compile time.

Readability is a rule of the module graph. It does not create new OS accounts, restrict file-reading privileges, or isolate module memory.

## 4. `exports`: Publishing Package APIs

`exports` publishes a package to modules that read the source module. This directive does not turn every member in the package public; Java access rules still apply.

Example:

~~~java
module com.acme.billing {
    exports com.acme.billing.api;
}
~~~

In the API package:

~~~java
package com.acme.billing.api;

public class InvoiceService {
    public Invoice createInvoice() {
        return new Invoice();
    }
}
~~~

Other modules can access public types and public members under Java rules. A private member remains private; `exports` does not grant access to private or package-private members for all other modules.

### 4.1. Qualified Exports

A package can be published only to specific modules:

~~~java
module com.acme.billing {
    exports com.acme.billing.spi to com.acme.payment,
                                  com.acme.reporting;
}
~~~

Here, `com.acme.billing.spi` is conditionally exported to the two named target modules. Other modules do not receive access to this package merely because they read the billing module.

Qualified exports help expose an SPI to a controlled group of integration modules while keeping internal packages closed to the rest of the application.

## 5. `opens`: Permitting Deep Reflection

`opens` differs from `exports`. It permits runtime reflection to deeply access members of a package under module rules, such as a framework needing to read or write private fields for object mapping.

Example:

~~~java
module com.acme.billing {
    exports com.acme.billing.api;
    opens com.acme.billing.model to com.acme.orm;
}
~~~

Module `com.acme.orm` can perform deep reflection on `com.acme.billing.model` if other access conditions are met. The model package does not thereby become a public source-level API for all modules.

### 5.1. `exports` and `opens` Differ

| Directive | Access from Regular Java Code | Deep Reflection into Non-Public Members |
|---|---|---|
| `exports p;` | Allows public types and members per Java rules | Not automatically allowed |
| `opens p;` | Does not publish package for normal source-level access | Allows deep reflection at runtime |
| `exports p to m;` | Published to named target modules | Does not automatically open private members |
| `opens p to m;` | Does not publish source-level API | Opens deep reflection to target modules |
| `open module x { ... }` | Does not replace `exports` directives | Opens all packages of the module for deep reflection |

An `open module` does not automatically export packages for regular Java code. It opens packages for deep reflection; if source-level APIs must be published, the module must still declare corresponding `exports`.

Example:

~~~java
Field field = Account.class.getDeclaredField("balance");
field.setAccessible(true);
~~~

If the package containing `Account` is not open to the calling module, `setAccessible(true)` can fail with `InaccessibleObjectException`. Adding an appropriate `opens` can permit that reflection operation.

### 5.2. Qualified Opens

Open packages only to the frameworks that require them:

~~~java
module com.acme.billing {
    opens com.acme.billing.model to com.acme.orm;
}
~~~

This is generally better than opening the entire module when only one framework needs deep reflection on a specific package.

Do not add broad `opens` just to silence reflection warnings or errors without understanding which packages frameworks are accessing. Every opened package weakens encapsulation at module boundaries.

## 6. Command-Line Options That Can Relax Module Boundaries

The JVM provides several options to add module relationships at launch. They are helpful for migration and legacy library integration, yet can also weaken intended encapsulation configurations.

| Option | Effect |
|---|---|
| `--add-reads A=B` | Adds readability so module A reads module B. |
| `--add-exports A/p=B` | Exports package `p` of module A to module B. |
| `--add-opens A/p=B` | Opens package `p` of module A for deep reflection from module B. |
| `--patch-module A=path` | Augments or replaces module A contents with contents at `path` under patch module rules. |

Example:

~~~bash
java --add-opens java.base/java.lang=ALL-UNNAMED -jar legacy-app.jar
~~~

This command opens the `java.lang` package of `java.base` to classes in unnamed modules, typically code run from the classpath. This is a runtime encapsulation relaxation; it does not grant OS permission to read every file or open every socket.

Document these options in deployment configurations, remove them once libraries are updated, and limit target modules to the smallest necessary scope.

## 7. Modules Do Not Create a Sandbox for Java Code

Suppose a JVM process runs under the `appuser` account. Inside the process are two modules:

- `com.acme.web`: handles requests.
- `com.acme.plugin`: dynamically loaded plugin.

The plugin module might not be allowed to read internal packages of the web module under JPMS. Yet if the plugin module can call a Java API such as:

~~~java
Files.readString(Path.of("/srv/app/secrets.txt"));
~~~

then file-reading permission is determined by the JVM process's privileges and relevant OS mechanisms. If the `appuser` account is permitted to read that file, plugin code inside the same process can read it unless another control layer prevents the operation.

Similarly, if the process has permission to open connections to an internal server, code in any module can invoke allowed network APIs and exercise the process's network privileges. JPMS does not create a per-module firewall.

### 7.1. Modules Share the Same Address Space

Modules in the same JVM:

- Run within the same process and the same address space.
- Can exchange objects via accessible APIs.
- Share the heap, GC, runtime threads, and process resources.
- Have no separate per-module UID/GID, access tokens, or file descriptor tables.

A memory corruption bug in native code can affect the entire process. An infinite loop in a plugin module can consume the process's CPU. A module continuously allocating objects can increase GC pressure for the entire JVM.

That is why module encapsulation is useful for design and maintainability, not as a resource-isolation boundary or defense against malicious code.

## 8. How Does the Operating System Enforce Process Permissions?

When the JVM asks the operating system to open a file, create a socket, or spawn a child process, the OS checks permissions based on the identity and policies applied to the process.

### 8.1. Linux and Unix-Like Systems

Common mechanisms:

- **UID/GID:** user and group identities of the process.
- **File modes and ACLs:** read, write, and execute permissions on files and directories.
- **Linux capabilities:** granular subsets of root privileges.
- **SELinux/AppArmor:** mandatory access control policies restricting process behavior.
- **Namespaces:** isolate views of PIDs, mounts, network, users, and other resources.
- **Seccomp:** restricts the set of system calls a process is allowed to make.
- **cgroups:** limits or tracks CPU, memory, I/O, and resource counts.

For example, running the JVM under a dedicated service account and granting read access only to needed config directories limits the ability of all modules inside the JVM to read other files.

### 8.2. Windows

Common mechanisms:

- **Access tokens:** hold identity, groups, and privileges of the process/thread.
- **NTFS ACLs:** control access to files and directories.
- **Integrity levels:** help restrict interactions across integrity tiers.
- **Job Objects:** manage and enforce limits on groups of processes.
- **AppContainer or appropriate sandboxes:** restrict application privileges within a configured environment.

Across both OS families, OS policies normally apply at the process or resource-object level. They do not understand `module-info.java` or Java package names.

## 9. Example: JPMS and File Read Permissions

Suppose an application has a module:

~~~java
module com.acme.report {
    exports com.acme.report.api;
}
~~~

The API package provides:

~~~java
package com.acme.report.api;

import java.nio.file.Files;
import java.nio.file.Path;

public class ReportReader {
    public String read(Path path) throws Exception {
        return Files.readString(path);
    }
}
~~~

JPMS determines which modules can use the `ReportReader` type. When the method executes, `Files.readString` asks the OS to read the file. If the process lacks permission, the operation can fail with `AccessDeniedException` or a corresponding I/O error.

If the process has read permission, whether the report package is exported or not does not alter OS file-read privileges. Exporting only determines whether other modules can access the Java API under module rules.

To control file access, configure the privileges of the account running the JVM, ACLs, sandboxes, or appropriate read-only mounts. Do not attempt to use `exports` or `opens` as replacements for those mechanisms.

## 10. Security Manager: Historical Mechanism and Modern Status

Java historically had a **Security Manager** and policy-based permission model to check actions such as reading/writing files, opening sockets, loading native libraries, or accessing properties. This was an in-JVM protection mechanism, distinct from JPMS.

However, the Security Manager was deprecated for removal in JDK 17 under JEP 411. Starting in JDK 24, JEP 486 permanently disabled the Security Manager: applications can no longer enable it as a usable sandbox.

Consequently:

- Do not design new systems relying on Security Manager or policy files to sandbox plugins.
- Do not view JPMS as an equivalent replacement for the Security Manager.
- For legacy applications, verify compatibility when upgrading to JDK 24 or later if the application attempts to enable the Security Manager.
- Shift untrusted-code isolation to processes/containers/VMs and OS policies.

Historical APIs such as `AccessController` or policy-related code may still appear in legacy libraries, but they must not be treated as a reliable sandbox mechanism on modern JDKs.

## 11. JNI, FFM, and Native Code Reach Beyond Java Encapsulation

Native code runs in the same process as the JVM. When a C/C++ library is loaded via JNI or native functions are invoked via the Foreign Function & Memory (FFM) API, that code executes with the privileges of the process.

Example:

~~~java
System.loadLibrary("nativehelper");
~~~

Once the library is loaded, native functions can invoke OS APIs, access process memory, and call other native libraries. JPMS still governs certain aspects of type/package access on the Java side, yet cannot sandbox arbitrary native code.

FFM has its own native access control. Depending on the JDK and module, native access permission may need to be granted via `--enable-native-access`. This setting controls which modules are permitted to call restricted native APIs under JDK rules; it does not create a separate OS account and does not confine native libraries to a safe memory region.

If an untrusted plugin can load native libraries, treat it as having privileges near that of the entire JVM process. The safer approach is disallowing untrusted plugins from loading native code, or running plugins in a separate process with restricted OS privileges.

## 12. `ModuleLayer` Is Also Not a Security Boundary

JPMS allows creating dynamic module layers using `ModuleLayer`. Frameworks can use layers to load separate plugin module groups, manage versions, and handle service binding.

Conceptual example:

~~~java
ModuleLayer layer = ModuleLayer.boot();
~~~

A new layer can have its own module graph and class loaders depending on configuration. However:

- A layer does not create a new PID.
- A layer does not create a separate address space.
- A layer does not grant a separate UID/GID or access token.
- A layer does not restrict file, network, CPU, or native access via OS policies.
- Classes and objects across layers can still interact if APIs and access permissions allow.

Therefore, `ModuleLayer` is an organizational and dynamic module-loading tool. It is not a container, process sandbox, or security virtual machine.

## 13. When to Use Module Boundaries vs. Process Boundaries

Choose boundaries according to trust levels and the types of resources requiring protection:

| Scenario | Appropriate Measure |
|---|---|
| Separating public APIs and internal implementations in an app built by the same team | JPMS with minimal `exports` and unexported internal packages |
| Framework needs access to private fields of models | Qualified `opens` restricted to the specific framework module |
| Loading trusted, controlled plugins needing efficient object sharing | `ModuleLayer` or separate class loaders, paired with clear lifecycles and APIs |
| Plugins that may fail or leak resources yet share the same trust domain | Class loaders/module layers for organization; add executor, timeout, and process-level quotas |
| Untrusted third-party plugins needing file or network restrictions | Separate process with dedicated OS account, ACLs, sandbox, and network policies |
| Code potentially executing untrusted native code | Isolated process/container/VM; avoid loading into the main JVM |
| Needing CPU, RAM, and process count limits | cgroups, Job Objects, or platform quota mechanisms |

A useful rule of thumb: if a security requirement is expressed as "module X must not read file Y" or "plugin Z must not connect to the network," a module descriptor is insufficient to enforce that requirement. Place the plugin in a process with restricted OS privileges or use a service broker exposing only permitted operations.

## 14. Deployment Pattern: Untrusted Plugins Running in a Separate Process

Instead of loading plugins directly into the main JVM:

~~~mermaid
flowchart TB
    subgraph HOST["Host application"]
      HJVM["Main JVM"]
      API["API / IPC client"]
    end
    subgraph SANDBOX["Process sandbox"]
      PJVM["Separate plugin JVM"]
      PLUGIN["Untrusted plugin"]
    end
    OS["Operating system"]
    HJVM --> API
    API <-->|"Authenticated and bounded IPC"| PJVM
    PJVM --> PLUGIN
    OS -->|"Dedicated UID • file ACLs • network policy • CPU/RAM quota"| SANDBOX
~~~

In this design:

- The host sends only permitted processing requests to the plugin over IPC.
- The plugin runs under a dedicated account or sandbox.
- The filesystem mounts or grants ACLs only for required directories.
- Network policies restrict reachable destinations.
- CPU, RAM, process count, and execution time are bounded.
- The host validates and bounds data returned from the plugin.

IPC itself must be designed securely: authenticate peers, validate payloads, bound message sizes, enforce timeouts, and control invocation privileges. A process boundary increases isolation, yet does not automatically secure an application if OS configuration is overly broad or IPC allows privileged operations.

## 15. Secure Design Principles

1. **Use JPMS for API encapsulation:** export only packages that other modules genuinely require.
2. **Restrict deep reflection:** use qualified `opens` for specific frameworks rather than opening entire modules.
3. **Do not treat modules as sandboxes:** all modules in one JVM share process privileges.
4. **Run with least privilege:** use dedicated service accounts, minimal file permissions, and tight network policies.
5. **Separate trust domains:** untrusted plugins should run in separate processes/containers/VMs.
6. **Control native code:** prevent untrusted code from loading JNI/FFM into the main JVM.
7. **Bound resources:** configure CPU, memory, file descriptors/handles, threads, and execution timeouts.
8. **Manage secrets:** avoid exposing unnecessary secrets in environment variables or filesystems readable by plugins.
9. **Track deployment configuration:** audit `--add-opens`, `--add-exports`, native access, and OS permissions.
10. **Test actual permissions:** test under the real production account and sandbox, not solely under a broadly privileged developer account.

## 16. Diagnosing Access Errors: Module Error or OS Error?

The two control layers produce different error messages:

| Symptom | Related Control Layer | Where to Check |
|---|---|---|
| `package ... is not visible` at compile time | JPMS readability/exports | Check `requires`, `exports`, module path |
| `IllegalAccessError` | Runtime access/linkage | Check exports, access modifiers, module graph, and class versions |
| `InaccessibleObjectException` | Deep reflection blocked by module | Check `opens`, qualified opens, and caller module |
| `AccessDeniedException` reading/writing files | OS resource permissions or provider | Check user, ACLs, mounts, SELinux/AppArmor, and paths |
| `java.net.ConnectException` or timeout | Network connectivity, target service, or network policy | Check routes, firewalls, network namespaces, and service state |
| `UnsatisfiedLinkError` | Native library loading or symbol resolution | Check library, architecture, paths, and native access |
| Process killed or container OOM | Process/container limits | Check exit status, kernel events, cgroups, or Job Objects |

Do not handle `AccessDeniedException` by adding `--add-opens`: that option only adjusts module-level deep reflection. Likewise, altering file ACLs will not fix an unexported package error.

### Tools for Inspecting the Module Graph

Several useful JDK commands:

~~~bash
# List modules in the runtime image
java --list-modules

# Inspect the module descriptor inside a JAR or module path
jar --describe-module --file billing.jar

# Analyze the module graph at startup
java --show-module-resolution --module-path mods -m com.acme.app/com.acme.app.Main

# Inspect a JDK module description
jmod describe path/to/module.jmod
~~~

To inspect OS permissions, use corresponding tools: `id`, `getfacl`, `ls -l`, `namei`, `getenforce`, `aa-status` on Linux where available; Event Viewer, PowerShell, Process Explorer, and ACL inspection on Windows. Exact tools depend on administrative privileges and system configuration.

## 17. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| If a module does not export a package, code inside it cannot read files | Exports control only Java package/type access; file permissions belong to the process and OS. |
| `opens` grants operating system permissions | `opens` permits deep reflection within the module system. |
| Each module has its own user privileges | Modules inside the same JVM share the OS identity of the same process. |
| `ModuleLayer` is a sandbox | Layers organize module graphs and loaders; they do not create process isolation. |
| Security Manager is the modern sandbox replacing JPMS | Security Manager was deprecated for removal in JDK 17 and permanently disabled in JDK 24. |
| JNI is still constrained by private/package encapsulation | Native code can access process memory and resources; module encapsulation does not sandbox native code. |
| Adding `--add-opens` fixes all `AccessDenied` errors | This option does not grant file-reading, socket-opening, or OS resource permissions. |

## Key Takeaways

JPMS governs module readability, exported packages, and packages opened for deep reflection. It aids API design, reduces coupling, and encapsulates implementations. Modules in the same JVM still share the same process, memory, and operating system identity.

File read/write privileges, network connections, process creation, CPU/RAM usage, and device access are governed by the operating system and deployment configuration. The Security Manager is a historical mechanism, no longer a usable sandbox on JDK 24 and later. For untrusted code, use separate processes/containers/VMs, least-privilege OS identities, restricted filesystem and network policies, and resource quotas. Use module boundaries for Java structure and OS boundaries for security isolation.
