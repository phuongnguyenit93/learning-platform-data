# Distinguishing Strong Encapsulation from Untrusted-Code Isolation

## Objectives

In the Java Platform Module System (JPMS), **strong encapsulation** controls which packages and members of a module can be accessed by other modules. **Untrusted-code isolation** controls the effects a program can have on the operating system, data, and resources of the host machine.

The two mechanisms solve two different problems. JPMS helps design clean APIs and architectural boundaries within a single JVM. To run potentially malicious code, you need an execution boundary at the process/OS level, typically reinforced by containers or virtual machines.

## 1. Strong Encapsulation in JPMS

A module declares in `module-info.java` which modules it depends on and which packages it exposes externally. For a regular module:

- `requires` declares dependencies and establishes readability relationships between modules.
- `exports` exposes a package to other modules. Receiving modules gain compile-time and runtime access to `public`/`protected` types and members in the exported package, under Java access rules.
- `opens` permits reflective access at runtime. An opened package does not thereby become a package that can be imported and used directly at compile time.
- `exports p to m` and `opens p to m` restrict permissions to the named target module. This is the preferred approach when only a specific framework or module needs API or reflection access.
- `open module` opens all packages for runtime reflection. Use only when there is a clear need because its scope is broader.

The distinction between `exports` and `opens` is crucial. `exports` exposes an API; `opens` allows frameworks or libraries to use deep reflection, including on private members. A package can be opened without being exported.

### Strong Encapsulation of JDK Internal APIs

Since JDK 17, JDK internals are strongly encapsulated by default. Application code should not depend on internal JDK classes, methods, or fields because they are not stable APIs. The `--illegal-access` option is obsolete and no longer relaxes access. `--add-opens` can still open a specific package for reflection in compatibility situations, but should be treated as a narrowly scoped transitional measure, not a default application configuration.

When reflection is needed, the `AccessibleObject.trySetAccessible()` API indicates whether access can be enabled. The method returns `false` when the module containing the target class does not open the appropriate package to the calling module. This lets you handle unauthorized cases without relying on ignoring access exceptions.

## 2. Untrusted-Code Isolation

Untrusted code may attempt to read or modify files, open network connections, spawn processes, terminate the JVM, consume CPU/memory, create excessive threads, or exploit libraries that the host process has permission to use. The isolation problem must restrict those actions and resources.

Modules in the same JVM still run in the same process, the same memory space, and with the same OS-level process identity and privileges. A module has no separate user ID, no separate filesystem, no separate network namespace, and no independent CPU/memory quotas. A module can call public APIs that the process is permitted to use. Therefore, omitting package exports or blocking reflection does not stop malicious code from performing OS actions via APIs it can still access.

A modern design typically performs the following steps:

1. **Run code in a separate process.** The host service receives requests, launches an isolated worker, and communicates over IPC with a narrow protocol. A worker crash or termination does not bring down the main JVM.
2. **Drop worker privileges.** Use a dedicated OS account with no administrative privileges, granting read/write access only to necessary directories. Do not pass credentials, tokens, sensitive environment variables, admin sockets, or host mounts to the worker.
3. **Limit resources.** Set limits on CPU, memory, process/thread count, storage space, and execution time. Upon timeout, terminate the worker.
4. **Restrict system access.** Disable networking if unnecessary; if needed, allow only specific destinations. Use a read-only filesystem and a dedicated temporary directory. Add seccomp, AppArmor, or SELinux depending on the OS.
5. **Use containers or virtual machines appropriate to the risk level.** Properly configured containers isolate filesystems, namespaces, and resources, though they still share a kernel with the host. For highly adversarial code or where stronger boundaries are required, consider VMs/microVMs or dedicated sandbox services.
6. **Keep IPC minimal.** Send only needed data; validate types, sizes, and input/output formats. Enforce timeouts, cap result sizes, and do not trust returned data.

Running a child process under the same user account, with the same filesystem and network permissions, is not enough to create a sandbox. A process boundary is meaningful only when that process's privileges and resources are restricted at the OS level.

## 3. Why JPMS Is Not a Sandbox

| Criterion | JPMS Strong Encapsulation | Untrusted-Code Isolation |
|---|---|---|
| Primary boundary | Modules/packages inside one JVM | Process and OS or virtual machine protections |
| Purpose | Control APIs, dependencies, and reflective access | Limit impact on host, data, and resources |
| Mechanism | `requires`, `exports`, `opens`, Java access rules | Dedicated account, OS permissions, namespaces, quotas, container/VM |
| Resource scope | Does not create separate quotas or filesystems per module | Can limit CPU, memory, processes, filesystem, and network |
| Malicious code on same host | Can still call public APIs that the process is permitted to use | Can be constrained by privileges and execution boundaries |

Several misconceptions to avoid:

- **Not exporting a package does not mean blocking all actions.** It prevents other modules from accessing types in the package under JPMS rules; it does not revoke file-read or network privileges of the entire process.
- **Not opening a package does not mean disabling reflection completely.** Reflection permissions also depend on module, package, and calling context. Code in the same module has different rights from external code.
- **ClassLoader is not a security boundary.** A ClassLoader is useful for loading classes and managing namespaces, but creates neither an OS identity nor independent resource limits.
- **`--add-opens` does not create a sandbox.** This option opens packages for reflection; broad use also weakens encapsulation.
- **Do not design new sandboxes around Security Manager.** Since JDK 24, the Security Manager has been permanently disabled: the JVM disallows enabling it at startup or installing a custom Security Manager at runtime. Related APIs are being removed.

## 4. Example: `exports` and `opens` Have Different Effects

The example has two modules. Module `com.example.secret` exports only the API package, keeps the `Credential` class in an internal package, and opens that package specifically to the consumer module to illustrate deep reflection.

Directory structure:

```text
src/
├── com.example.secret/
│   ├── module-info.java
│   └── com/example/secret/
│       ├── api/CredentialFactory.java
│       └── internal/Credential.java
└── com.example.consumer/
    ├── module-info.java
    └── com/example/consumer/Main.java
```

**Secret module — `module-info.java`**

```java
module com.example.secret {
    exports com.example.secret.api;
    opens com.example.secret.internal to com.example.consumer;
}
```

**Exported API — `CredentialFactory.java`**

```java
package com.example.secret.api;

import com.example.secret.internal.Credential;

public final class CredentialFactory {
    private CredentialFactory() {}

    public static Object create() {
        return new Credential("vault-key-123");
    }
}
```

**Internal type — `Credential.java`**

```java
package com.example.secret.internal;

public final class Credential {
    private final String value;

    public Credential(String value) {
        this.value = value;
    }
}
```

**Consumer module — `module-info.java`**

```java
module com.example.consumer {
    requires com.example.secret;
}
```

**Consumer code — `Main.java`**

```java
package com.example.consumer;

import com.example.secret.api.CredentialFactory;
import java.lang.reflect.Field;

public class Main {
    public static void main(String[] args) throws Exception {
        Object credential = CredentialFactory.create();
        Field valueField = credential.getClass().getDeclaredField("value");

        if (valueField.trySetAccessible()) {
            System.out.println(valueField.get(credential));
        } else {
            System.out.println("Deep reflection is not permitted");
        }
    }
}
```

Compile from the directory containing the `src` directory:

```bash
javac --module-source-path src -d out -m com.example.secret,com.example.consumer
```

Run the consumer module:

```bash
java --module-path out -m com.example.consumer/com.example.consumer.Main
```

Stdout when `opens com.example.secret.internal to com.example.consumer;` is present:

```text
vault-key-123
```

To test the restriction, remove the `opens` line from `com.example.secret`'s `module-info.java`, recompile into a fresh output directory, and run again. Output:

```text
Deep reflection is not permitted
```

The example shows:

- Consumer compiles and calls `CredentialFactory` because the API package is `exports`ed.
- The internal package is not `exports`ed, so consumer cannot import and directly reference the `Credential` type.
- When the internal package is qualified-`opens`ed to consumer, consumer can use deep reflection at runtime.
- Removing `opens` causes `trySetAccessible()` to return `false`; the public API still works.

This is only an example of module access and reflection permissions. It does not demonstrate that consumer is isolated from the filesystem, network, CPU, memory, or other public JVM APIs.

## 5. Choosing Mechanisms

- **Designing a modular library or application:** use JPMS to declare dependencies, export only necessary APIs, and keep implementation packages closed.
- **Framework needing access to private members:** open only necessary packages to the exact framework module; avoid opening the entire module unless specifically required.
- **Compatibility with legacy libraries needing reflection:** identify packages that genuinely need opening and use narrowly scoped `--add-opens` during transition; prefer updating the library to drop reliance on internals.
- **Running third-party plugins or user-submitted code:** run in a separate worker with a low-privilege OS account, resource limits, and filesystem/network restrictions; pick containers or VMs according to trust level.
- **Running adversarial code or handling sensitive data:** prefer a dedicated sandbox/VM, without sharing secrets or admin privileges with the execution process.

JPMS can be combined with a sandbox: JPMS gives the worker clean, well-defined internal APIs; process-level sandboxing limits what the worker can do on the machine. These two layers complement each other but do not replace each other.

## 6. Pre-Deployment Quick Check

- [ ] Have all public API packages been explicitly listed in `exports`?
- [ ] Which packages genuinely need deep reflection, and have they been restricted with `opens ... to ...`?
- [ ] Can `open module` or broad `--add-opens` be eliminated?
- [ ] Does untrusted code run in a separate process?
- [ ] Does the worker have its own account, minimal filesystem/network privileges, and resource quotas?
- [ ] Is the worker isolated from host credentials, admin sockets, and sensitive mounts?
- [ ] Does IPC enforce size limits, data validation, and timeouts?
- [ ] Is there a mechanism to stop the worker and clean up resources upon timeout or anomaly?

## References

1. [Java Language Specification, Java SE 25 — Chapter 7: Packages and Modules](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html), especially §7.7 and §7.7.2 on modules, exported packages, and open packages.
2. [Java SE 25 API — AccessibleObject](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html), describing `trySetAccessible()`, `setAccessible()`, and package opening conditions.
3. [Oracle Java SE 25 Security Developer's Guide — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/25/security/security-manager-is-permanently-disabled.html), confirming the status since JDK 24.
4. [Oracle — Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/25/migrate/migrating-jdk-8-later-jdk-releases.html), section Strong Encapsulation in the JDK on changes since JDK 17.
