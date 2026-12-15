# Behavior of `System.getSecurityManager` and `System.setSecurityManager` Since Java 24

## 1. Objectives and Current Status

The **Java Security Manager** previously allowed Java code to check certain sensitive operations against a *permission policy*, such as reading files, connecting to the network, or exiting the JVM. **JEP 486 — Permanently Disable the Security Manager** in **Java 24** **permanently disabled** this mechanism.

This lesson belongs to the chapter **Security Manager Disabled** of module **`JAVA_VERSION_JAVA24`**. The direct topic is the **behavior of `System.getSecurityManager()` and `System.setSecurityManager(...)`**, how to properly read startup errors, and how to fix code that previously relied on the Security Manager **without reusing legacy concepts as current protection controls**.

After this lesson, you will be able to:

1. Explain why `System.getSecurityManager()` **always returns `null`** on JDK 24+.
2. Accurately predict that `System.setSecurityManager(...)` **always throws `UnsupportedOperationException`**, **even when the argument is `null`**.
3. Know that options `-Djava.security.manager=allow`, `default`, or a custom manager **do not re-enable the mechanism** and instead cause JVM initialization to fail.
4. Distinguish between **legacy code still running** and **legacy code still enforcing authorization** — the two are not equivalent.
5. Identify related legacy APIs such as `AccessController` and `Policy` whose behavior changed.
6. Choose replacement mechanisms by objective: business authorization, isolation for untrusted code, or interception/observability.
7. Build tests and a JDK upgrade checklist without equating the Java Security Manager with **Java's entire security architecture**.

### 1.1. Version milestones: Java 17 to newer JDKs

| Version | Milestone | Meaning |
| --- | --- | --- |
| **Java 17** | **JEP 411** | Security Manager marked **deprecated for removal** |
| **Java 18–23** | Transition period | Legacy configs and conditional Security Manager calls may be encountered; suitable only for auditing legacy systems |
| **Java 24** | **JEP 486** | Security Manager **permanently disabled**; cannot be enabled from command line or installed at runtime |
| **Java 25–27** | Inherited behavior | `getSecurityManager` always `null`; `setSecurityManager` always throws `UnsupportedOperationException`; APIs still exist as **deprecated for removal** |
| **Future JDK** | API removal target | Security Manager APIs may be completely deleted; **do not assert an unannounced removal version** |

**Important:** Java 24 **does not mean the immediate deletion of both method signatures from `java.lang.System`**. Code calling them may still **compile with `[removal]` warnings**, but **no longer has the previous permission-checking behavior**. Source dependencies should be removed rather than merely suppressing compiler warnings.

> **Current guidance:** Do not instruct how to install a `SecurityManager` as a new solution, and do not provide sample policies to “sandbox an application.” The code snippets calling legacy APIs below are **strictly for learning diagnostics and migration**.

## 2. What Did the Security Manager Do — and What Disappeared?

### 2.1. Permission-policy model (historical)

In an earlier application with a Security Manager, certain Java Platform APIs could consult the manager when performing sensitive operations:

```text
                   Java application
                          |
                          v
                 Files / Socket / ...
                          |
                          v
                 Security Manager
                          |
                   permission check
                    /           \
                 granted        denied
                   |              |
                   v              v
                continue    SecurityException
```

On Java 24+, **the Security Manager can no longer be activated**. Checks placed inside Java Platform APIs solely for the Security Manager **no longer block according to legacy policy**. This is an important change if an application previously ran untrusted plugins or scripts in the **same JVM** and relied on the manager to prevent file reads/writes or network connections.

### 2.2. Do not confuse this with “Java has no security left”

Disabling the Security Manager **does not turn off** other mechanisms:

- TLS/HTTPS, JCA/JCE, digital signatures, `KeyStore`, KDF/post-quantum cryptography APIs per JDK status.
- Authentication and authorization performed **by the application**.
- Java Platform Module System (JPMS) and module encapsulation controls.
- Operating system file and network permissions, service accounts, containers, and OS sandboxes.
- Native-access restrictions for JNI/FFM when enforced by the JDK.

However, these mechanisms are **not** a “switch to turn the Security Manager back on.” They solve **different layers of problems** and must be combined appropriately for the threat model.

## 3. `System.getSecurityManager()`: Always `null`

### 3.1. JDK 24+ contract

```java
SecurityManager manager = System.getSecurityManager();
System.out.println(manager == null); // true
```

On JDK 24 and later JDKs that retain this method, `getSecurityManager()` **always returns `null`**. It **does not** return an immutable manager, does not return a “default” manager, and does not reflect any active permission policy.

In JDK 27 Javadoc, the method still carries `@Deprecated(since="17", forRemoval=true)`. **Do not use this call in new code** and do not take `getSecurityManager() == null` as proof that “the service controls all permissions.”

### 3.2. Misleading compatibility code pattern

```java
// LEGACY ONLY: do not use as new authorization.
SecurityManager sm = System.getSecurityManager();
if (sm != null) {
    sm.checkRead(filePath);
}
doWork();
```

On JDK 24+, `sm` is always `null`, so:

- The `sm.checkRead(...)` branch **never executes**.
- `doWork()` can still run normally.
- If this was only optional support for a manager installed **by a legacy application**, the library may remain functionally compatible.
- If this was the **only check** preventing a plugin from accessing sensitive data, **the protection layer is gone**.

Many dangerous migration bugs are not crashes, but rather **applications continuing to run under authorization assumptions that no longer hold**.

### 3.3. Unsafe logic pattern

```java
// LEGACY UNSAFE: this logic does not determine the application's security posture.
boolean isSandboxDisabled = System.getSecurityManager() == null;
```

The expression above is always `true`, regardless of whether the application uses process isolation, authn/authz, network policies, or proper OS permissions. **Do not decide whether to execute untrusted code based on this condition**.

## 4. `System.setSecurityManager(...)`: Always Fails

### 4.1. Cannot install a new one

```java
// LEGACY ONLY: will throw UnsupportedOperationException on Java 24+.
System.setSecurityManager(new SecurityManager());
```

JDK 24+ always throws:

```text
java.lang.UnsupportedOperationException:
    Setting a Security Manager is not supported
```

This is an `UnsupportedOperationException`, **not** a `SecurityException` or an ignorable warning. The message above is documented by Oracle; in tests, verify the **exception type** rather than hard-coding the full message/stack trace across vendors and versions.

### 4.2. Passing `null` also throws an exception

A common misconception:

```java
// LEGACY ONLY: previously used to uninstall a manager.
System.setSecurityManager(null);
```

**On Java 24+, this line still throws `UnsupportedOperationException`.** The setter **no longer operates even as a no-op when the argument is `null`**. This can break shutdown hooks, test teardown, or `finally` blocks in legacy code.

| Statement | JDK 24+ behavior | Common impact |
| --- | --- | --- |
| `System.getSecurityManager()` | `null` | `if (sm != null)` branches are skipped |
| `System.setSecurityManager(new SecurityManager())` | `UnsupportedOperationException` | Startup/initialization fails |
| `System.setSecurityManager(null)` | **Still** `UnsupportedOperationException` | Cleanup/shutdown/teardown fails |
| `new SecurityManager().checkRead(path)` | `check*` methods directly throw `SecurityException` | Cannot build a replacement policy engine |
| `System.getSecurityManager() == null` | `true` | Does not indicate actual authorization/isolation status |

### 4.3. Deprecated-for-removal APIs are no longer a long-term contract

`SecurityManager`, `System.getSecurityManager`, and `System.setSecurityManager` have been marked **deprecated for removal** since Java 17. Some current JDK releases keep the signatures to reduce compile errors, but the setter **cannot execute**.

**Do not “fix” this with `@SuppressWarnings("removal")`**, nor wrap it in `try/catch (UnsupportedOperationException ignored)` and continue executing untrusted code. You must **redesign the protection behavior**, then remove the legacy calls from production.

## 5. Self-Contained Example Testing Both `get` and `set`

Create file **`SecurityManagerBehaviorDemo.java`**:

```java
public final class SecurityManagerBehaviorDemo {
    public static void main(String[] args) {
        // Deprecated APIs are used here ONLY for migration verification.
        System.out.println("getIsNull="
            + (System.getSecurityManager() == null));

        try {
            System.setSecurityManager(null);
            System.out.println("UNEXPECTED: set(null) succeeded");
        } catch (UnsupportedOperationException expected) {
            System.out.println("setNull="
                + expected.getClass().getSimpleName());
        }

        try {
            System.setSecurityManager(new SecurityManager());
            System.out.println("UNEXPECTED: set(instance) succeeded");
        } catch (UnsupportedOperationException expected) {
            System.out.println("setInstance="
                + expected.getClass().getSimpleName());
        }

        System.out.println("stillNull="
            + (System.getSecurityManager() == null));
    }
}
```

With JDK **24 or higher**:

```bash
java --version
javac -Xlint:removal SecurityManagerBehaviorDemo.java
java SecurityManagerBehaviorDemo
```

**The `[removal]` warning from the compiler is expected**, since the example intentionally references legacy APIs. Runtime output:

```text
getIsNull=true
setNull=UnsupportedOperationException
setInstance=UnsupportedOperationException
stillNull=true
```

Run the example in a test environment; **do not copy setter calls into production startup paths**.

### 5.1. Direct verification on OpenJDK 25.0.1

Equivalent calls were verified in JShell on OpenJDK 25.0.1:

```text
System.getSecurityManager() == null
  → true

System.setSecurityManager(null)
  → UnsupportedOperationException:
    Setting a Security Manager is not supported

System.setSecurityManager(new SecurityManager())
  → UnsupportedOperationException
```

This is **the behavior specified by JEP 486 and Oracle JDK 24/27 documentation**, not a random result on one machine.

## 6. Cannot Be Re-Enabled via Startup Flags

### 6.1. Legacy configurations that now cause startup failure

Since Java 24, the JVM **does not allow enabling the Security Manager** via forms such as:

```bash
# LEGACY COMMANDS THAT SHOULD NOT RUN IN PRODUCTION ON JDK 24+:
java -Djava.security.manager -jar app.jar
java -Djava.security.manager=allow -jar app.jar
java -Djava.security.manager=default -jar app.jar
java -Djava.security.manager=com.example.CustomSecurityManager -jar app.jar
```

The `-Djava.security.manager=""` form is also rejected. To test without needing a JAR file:

```bash
# Linux/macOS
java -Djava.security.manager=allow -version
```

On **Windows PowerShell 5.1**, **enclose the entire `-D...` argument in quotes** when invoking the native executable:

```powershell
java '-Djava.security.manager=allow' -version
```

Typical error:

```text
Error occurred during initialization of VM
java.lang.Error: A command line option has attempted to allow or
enable the Security Manager. Enabling a Security Manager is not supported.
```

The JVM **stops during initialization, before running `main`**. This cannot be fixed with `try/catch` in `main` or `--enable-preview`. **Remove the manager-enabling parameter**.

### 6.2. `disallow` and policy files no longer control protection

On OpenJDK 25.0.1, the following commands still start:

```powershell
java '-Djava.security.manager=disallow' -version
java '-Djava.security.policy=obsolete.policy' -version
```

However:

- `disallow` is a historical configuration; the Security Manager **could not be enabled anyway** since Java 24, so this value creates no special security mode.
- `java.security.policy` no longer applies a Security Manager permission policy. The JVM starting **does not mean `obsolete.policy` is used to block access**.
- `$JAVA_HOME/conf/security/java.policy` was **removed from JDK 24**.

You should not carry forward redundant options. At the same time, **do not delete them and deploy immediately** if the system previously truly relied on the sandbox: first replace the corresponding protection control.

### 6.3. Where to look for VM arguments

- Startup scripts and service/systemd configurations on Linux, macOS, or Windows.
- `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, Dockerfile, and Kubernetes/Helm manifests.
- Gradle/Maven test JVM arguments, IDE run profiles, container entrypoints, and application servers.
- Deployment templates maintained by third parties or CI/CD.

If an error occurs **before `main`**, inspect all sources of VM options. You do not need to edit Java source code when the cause is solely a legacy JVM flag.

## 7. Legacy Code Patterns and Their Different Consequences

### 7.1. Library checks the manager only if present

```java
// LEGACY COMPATIBILITY ONLY:
SecurityManager sm = System.getSecurityManager();
if (sm != null) {
    sm.checkPermission(permission);
}
doWork();
```

On JDK 24+, `doWork()` still runs because the permission-check branch is skipped. If the library only provided optional support for applications with a Security Manager, it may continue working. **But if this was the sole barrier for a sensitive action, that barrier no longer exists.**

### 7.2. Library tries to install a manager at startup

```java
// LEGACY: will throw UnsupportedOperationException.
System.setSecurityManager(new CustomSecurityManager());
```

If a framework initializes a custom manager itself and **catches and swallows the exception**, it may keep running **without the restrictions** the author intended. This is a security risk, not just an API compatibility issue.

### 7.3. Library calls the setter in `finally` or teardown

```java
// LEGACY: set(null) also throws UnsupportedOperationException.
try {
    runTest();
} finally {
    System.setSecurityManager(null);
}
```

This call can **mask the original exception** from `runTest`. Fix it by **removing the entire install/uninstall Security Manager lifecycle** and managing resources via `AutoCloseable`/`try-with-resources` or the dependency's actual lifecycle.

### 7.4. Do not treat `getSecurityManager() == null` as authorization

Replacement example at the **business layer**:

```java
import java.util.Set;

public final class PermissionGate {
    public record User(String id, Set<String> permissions) {}

    public static void requireRead(User user) {
        if (user == null || user.permissions() == null
                || !user.permissions().contains("document:read")) {
            throw new SecurityException("Not authorized to read document");
        }
    }

    public static void main(String[] args) {
        var user = new User("reader-1", Set.of("document:read"));
        requireRead(user);
        System.out.println("AUTHORIZED");
    }
}
```

**Critically important:** `user` and `permissions` must be determined by a **trusted server-side authn/authz mechanism**, never taken verbatim from client-supplied fields. This only illustrates an **authorization gate**, not a complete sandbox. Production systems also require checks for tenant, owner, scope, resource, OS permissions, path-traversal defense, and auditing as appropriate.

## 8. `AccessController`, `Policy`, and Related APIs Also Changed

JEP 486 did not modify only two methods of `java.lang.System`. Some APIs of the legacy permission mechanism **return immutable results**, some **run actions directly**, and others **always throw exceptions**. Do not assume all of them became no-ops.

### 8.1. `AccessController.doPrivileged` no longer elevates privileges

```java
// LEGACY ONLY: this still runs but grants no special privilege.
String result = java.security.AccessController.doPrivileged(
    (java.security.PrivilegedAction<String>) () -> "completed"
);
System.out.println(result); // completed
```

On JDK 24+, `doPrivileged` and `doPrivilegedWithCombiner` variants run the action directly **as when there is no Security Manager**. They no longer grant privileges via `java.policy`. Libraries that used them solely to bypass Security Manager permission checks may still work; new code should not depend on APIs slated for removal.

**Conversely**, `AccessController.checkPermission(Permission)` **always throws `AccessControlException`**. This is not a new way to perform business authorization.

### 8.2. `Policy` no longer decides permissions for Java Platform APIs

`Policy.getPolicy()` returns a policy object that grants no permissions; its `implies` method returns `false`. `Policy.setPolicy(...)` **always throws `UnsupportedOperationException`**. Because the JVM no longer runs **Security Manager permission checks** before platform operations, `false` from the policy API **does not itself prevent a file read**.

| Legacy API | Behavior since JDK 24 | Can be used as new authorization? |
| --- | --- | --- |
| `System.getSecurityManager()` | Always `null` | **No** |
| `System.setSecurityManager(...)` | Always `UnsupportedOperationException` | **No** |
| `AccessController.doPrivileged(...)` | Runs action immediately, no Security Manager elevation | **No** |
| `AccessController.checkPermission(...)` | Always `AccessControlException` | **No** |
| `AccessControlContext.checkPermission(...)` | Always `SecurityException` | **No** |
| `SecurityManager.check*` (called directly) | Always `SecurityException` | **No** |
| `Policy.getPolicy()` | Policy grants no permissions | **No** |
| `Policy.setPolicy(...)` | Always `UnsupportedOperationException` | **No** |
| `Permission.checkGuard(...)` | Always `SecurityException` | **No** |

Several Java Platform methods previously documented as “throws `SecurityException` if denied by Security Manager” now proceed with the operation **as when no manager is present**. `Thread.checkAccess()`, `ThreadGroup.checkAccess()`, and `LogManager.checkAccess()` become no-ops per Oracle documentation.

### 8.3. `SecurityException` was not deleted

**This does not mean no Java API will ever throw `SecurityException`.** Business logic (like `PermissionGate`), providers, security APIs, and other control layers may still use `SecurityException` under their own contracts.

The change in JEP 486 is **the loss of the Security Manager permission-check path** where it previously depended on that mechanism. Do **not** use an `AccessControlException` raised by calling `AccessController.checkPermission` directly as evidence that the JVM has a manager.

### 8.4. Impacts outside `System`

- Security properties that defined `policy.provider`, `policy.url.n`, `package.access`, and `package.definition` are no longer used to enforce a Security Manager policy.
- `java.security.debug` options specific to `access` and `policy` have been removed.
- The **RMI Remote Code Downloading** mechanism relying on the Security Manager was removed in JDK 24; do not rely on an RMI endpoint loading bytecode from a remote codebase as before.
- Several `javax.security.auth.Subject` and `ProtectionDomain` APIs were adjusted for the unsupported Security Manager state; consult Javadoc for the exact JDK version instead of treating legacy permission contexts as an active security environment.

These points underscore that changing **only a single setter call** does not resolve all dependencies on the legacy security-policy sandbox.

## 9. Choosing Replacement Measures by Practical Goal

**There is no one-to-one standard Java API replacement for the Security Manager sandbox.** You must identify why the Security Manager was previously used:

| Previous goal | Appropriate choice today |
| --- | --- |
| Prevent untrusted plugins or code from reading files, opening network, executing processes | **Isolation via process/container/VM/OS sandbox**, least-privilege OS rights, filesystem/network/secrets restrictions |
| Authorize users, scopes, roles, tenants, or document ownership | **Authorization at API/service/data boundaries**, based on trusted identity and deny-by-default |
| Control or observe `System.exit(int)` in cooperative code | Change process-management design or use instrumentation/Class-File API when appropriate; **do not treat as a sandbox** |
| Rate-limit/resource-limit processing uploaded by customers | Run in a process/container with **CPU, memory, timeout, and network policies**, monitoring OOM/exit |
| Control certain native JNI/FFM operations | Review `--enable-native-access`/`--illegal-native-access` restrictions in newer JDKs; **does not restore Security Manager** |
| Still using `java.policy` to describe JAR permissions | Translate policy into **OS/container configuration** or business authorization, depending on where it was enforced |

### 9.1. Authorization differs from isolation

**Authorization** answers: “Does user `U` have permission to read document `D`?”. This should be checked **server-side** by tenant, role/scope, ownership, resource state, token integrity, and audit.

**Isolation** answers: “If plugin code has a bug or is exploited, what resources can that process access?”. The answer lies in **OS user, container/VM boundaries, seccomp/AppArmor/SELinux, mount namespaces, network policies, and withholding unnecessary secrets**.

**Do not substitute one problem for the other**: an `if (isAdmin)` check cannot stop a malicious plugin running in the same JVM as host code from reading data the JVM has permission to read. Conversely, a strong OS sandbox does not automatically verify a user's right to read each business document.

### 9.2. Example of upgrading a plugin system

A service previously used `java.policy` to restrict a Java plugin to directory `/srv/data/plugin-a` and one network endpoint:

A **current approach** can be:

1. Run the plugin in a **separate process/container** under a low-privilege account.
2. Mount only permitted data; **do not** mount all secret volumes/configs of the main service.
3. Allow network egress only to required endpoints; limit CPU/RAM/process lifecycle.
4. Use IPC/RPC for the plugin to request privileged actions; **the main service verifies authorization itself**.
5. Negative test: attempts by the plugin to access other paths, env secrets, or disallowed connections must be rejected at the OS/network boundary.

**Note:** containers/VMs must be properly configured and tested; merely adding a `Dockerfile` does not automatically make things safe. What matters is that the **trusted computing boundary** is independent of untrusted bytecode's privileges.

### 9.3. Do not confuse JPMS, Java agents, or native-access flags

- **JPMS** (`module-info.java`, `exports`/`opens`) controls module encapsulation and dependencies, **not** a file/network sandbox.
- **Java agents** and the **Class-File API** can help transform specific calls for observability or compatibility, but are not a secure boundary against **malicious code executed inside the same JVM**. Oracle illustrates an agent intercepting `System.exit`; that is not a complete Security Manager replacement.
- **Native-access controls** (JEP 472) apply to restricted JNI/FFM operations; they do not re-enable `SecurityManager`.
- TLS, Java Cryptography, KDFs, and post-quantum cryptography mechanisms handle data/key protection at their own layer; they do not authorize filesystem access or isolate plugins.

## 10. Upgrade Process: Inventory, Replacement, and Testing

### Step 1 — Configuration inventory

Search launch scripts, CI, Docker/Kubernetes, IDEs, and environment variables for:

```text
-Djava.security.manager
-Djava.security.manager=allow
-Djava.security.manager=default
-Djava.security.manager=<class name>
-Djava.security.manager=disallow
-Djava.security.policy=<path>
```

**Distinguish severity**: options requesting to enable the manager **halt the JVM immediately**; `disallow`/`policy` are still accepted in some JDK builds but **provide no sandbox**. If the legacy policy was a real barrier, **do not delete it and deploy without a replacement**.

### Step 2 — Find calls in source and dependencies

Strings to inventory:

```text
System.getSecurityManager(
System.setSecurityManager(
new SecurityManager(
extends SecurityManager
SecurityManager.checkPermission
AccessController.doPrivileged(
AccessController.checkPermission(
AccessControlContext
Policy.getPolicy(
Policy.setPolicy(
ProtectionDomain
```

Classify each occurrence:

- Called only for compatibility with a Security Manager **if present**: may still run, but is technical debt.
- Attempts to **install/uninstall** a manager: guaranteed runtime error on JDK 24+ if the branch executes.
- Relies on a permission check to protect user data/plugins: **security risk that must be replaced**.
- Uses same-named APIs for something else: check the exact contract before changing.

**Check third-party libraries too**, not only your team's source. Oracle documentation suggests using **`jdeprscan` from JDK 17–23** to detect deprecated Security Manager APIs in legacy applications; static scanning does not prove every branch was executed.

### Step 3 — Triage risks

| Finding | Priority |
| --- | --- |
| JVM refuses startup due to `-Djava.security.manager=allow` | **Operational blocker** |
| App installs custom manager at startup | **Functional blocker** |
| Untrusted plugin previously sandboxed with `java.policy` | **Security blocker** if replacement isolation is not yet in place |
| `setSecurityManager(null)` in teardown | Lifecycle/test failure, must be fixed |
| `getSecurityManager` for optional compatibility branch | Technical debt, verify then remove |
| `doPrivileged` or `AccessController.checkPermission` driving business decisions | Requires authorization redesign |
| Leftover `java.policy` in runtime/container | Clean up after verifying no dependency |

### Step 4 — Apply real protection

When the requirement is **restricting untrusted code**, use process/OS isolation and create **negative tests** proving unauthorized resources are denied. When the requirement is **user authorization**, place checks at the API boundary and data access layer. When interception is needed to preserve functionality, instrumentation can be used, but distinguish **application compatibility** from a **security boundary**.

### Step 5 — Regression and rollout

- Ensure the application starts on the **exact target JDK/vendor/OS** without passing manager-enabling flags.
- Exercise product flows that previously relied on `SecurityManager`; verify replacement permission checks.
- Test shutdown/teardown, plugin loading, and error branches.
- For new sandboxes, test restricted paths, mounts, egress, secrets, process rights, and resources.
- Measure process isolation overhead if tasks previously ran in the same JVM.
- Have an appropriate rollback plan; **do not expect to re-enable the Security Manager on JDK 24+**.

## 11. Negative Test Suite and CI Checklist

### 11.1. Java API behavior

| Test | Expected result on JDK 24–27 |
| --- | --- |
| `System.getSecurityManager()` | `null` |
| `System.setSecurityManager(null)` | `UnsupportedOperationException` |
| `System.setSecurityManager(new SecurityManager())` | `UnsupportedOperationException` |
| JVM startup with `-Djava.security.manager=allow` | **Fails before `main`** |
| JVM without manager-enabling option | Starts normally per other configuration |
| `AccessController.doPrivileged(...)` | Runs action, **no policy elevation** |
| `AccessController.checkPermission(...)` | `AccessControlException` |
| `Policy.setPolicy(...)` | `UnsupportedOperationException` |
| Relying on `java.security.policy` to block access | **No longer blocked** by the Security Manager mechanism |

**Do not add failing setter calls to production startup just to “verify”**. Use a standalone program like `SecurityManagerBehaviorDemo`, unit tests, or JShell in a test environment.

### 11.2. CI must also verify security behavior

```text
[ ] java --version matches target JDK/vendor
[ ] No launcher option enabling the Security Manager remains
[ ] getSecurityManager is no longer used for authorization decisions
[ ] setSecurityManager is removed from startup/shutdown/test lifecycles
[ ] Legacy AccessController/Policy/Permission usages categorized
[ ] Upgraded dependencies containing incompatible Security Manager code
[ ] Authn/authz tests prove unauthorized requests are blocked
[ ] Untrusted plugins/code isolated per threat model
[ ] Negative tests for files/network/secrets actually fail inside the sandbox
[ ] OS/container config follows least privilege
[ ] Monitoring startup exceptions and deprecation warnings
[ ] Regression, rollout, and rollback plans suited for the newer JDK
```

**Running does not prove safety**: a service may not crash because `getSecurityManager` branches are always skipped, while simultaneously losing its previous file/network restrictions. You must verify **actual denied behavior** at the product/OS level.

### 11.3. Compilation warnings are not runtime results

`javac -Xlint:removal` may warn on `SecurityManager`, `System.getSecurityManager`, or `setSecurityManager` while still emitting bytecode. This does not mean the setter works. Do not mask risk by disabling all compiler warnings or adding project-wide `@SuppressWarnings("removal")`.

When the APIs are actually **removed in a future JDK**, legacy code will also **fail to compile**; migrating prior to upgrading avoids both security and technical failures.

## 12. Diagnosing Common Scenarios

| Symptom | Meaning | Solution |
| --- | --- | --- |
| `getSecurityManager()` is always `null` | Security Manager is permanently disabled | Remove legacy branch; do not use for authorization |
| `setSecurityManager(null)` throws `UnsupportedOperationException` | Setter is no longer supported even with `null` | Delete legacy teardown logic |
| `setSecurityManager(new ...)` fails | Cannot install a custom Security Manager | Choose replacement authz/isolation |
| JVM errors before `main` | `-Djava.security.manager` flag requests enable/allow | Remove option from launcher/CI/environment |
| VM accepts `java.security.policy` but does not block files | Security Manager policy no longer operates | Migrate policy to the proper protection layer |
| `doPrivileged` runs without changing permissions | No Security Manager to elevate | Remove wrapper after reviewing purpose |
| `AccessController.checkPermission` always fails | Permission-check API has been degraded | Implement explicit authorization |
| Code still throws `SecurityException` | May be an application or other API exception | Identify the source of the error; do not infer manager is running |
| Plugin suddenly accesses secrets | Lost sandbox that relied on Security Manager | Halt rollout, apply process/OS isolation and negative tests |
| Java compiler reports `[removal]` | Deprecated-for-removal API | Migrate; do not merely suppress the warning |

## 13. Practice Exercises and Suggested Answers

### Exercise 1 — Two methods, two behaviors

On Java 25:

```java
System.out.println(System.getSecurityManager());
System.setSecurityManager(null);
```

**Answer:** the first line prints `null`; the second line throws `UnsupportedOperationException`. `set(null)` is not a no-op.

### Exercise 2 — Fixing startup

A container has `JDK_JAVA_OPTIONS=-Djava.security.manager=allow`, and the JVM errors during initialization. Will adding `try/catch` in `main` help?

**Answer:** no, the application never enters `main`. You must fix the launcher/environment and audit what the Security Manager previously protected before releasing.

### Exercise 3 — A vulnerability with no exception

```java
SecurityManager sm = System.getSecurityManager();
if (sm != null) sm.checkRead(secretPath);
loadPlugin();
```

On JDK 24+, why can this snippet be dangerous even though it raises no error?

**Answer:** `sm` is always `null`, so no permission check occurs. If this was the sole check, the plugin can access resources the Java process has rights to read. It must be replaced with appropriate sandboxing/authorization.

### Exercise 4 — Difference between `Policy.implies` and file reads

Why does `Policy.getPolicy().implies(...)` return `false` while the application can still read files permitted by the OS?

**Answer:** legacy permission policy is no longer consulted by Java Platform APIs. `implies=false` does not mean an active Security Manager denied the file read.

### Exercise 5 — Do not use warning suppression as a fix

Does adding `@SuppressWarnings("removal")` to a class installing a Security Manager make it compatible with JDK 25?

**Answer:** no; it only hides the compiler warning and does not change the `UnsupportedOperationException` when the setter is called.

### Exercise 6 — Designing a replacement

A system lets customers upload JARs and run processing on their own data. Previously it used `java.policy`. What control layers must you propose?

**Hint:** isolate process/container/VM, unprivileged OS user, restrict mounts/secrets/network/CPU/memory, authenticated IPC APIs, and negative tests on disallowed resources.

### Exercise 7 — Security Manager and Java security

Do TLS, JCA/JCE, JPMS, OS file permissions, and application-level role checking still work? Why is no single mechanism a complete replacement?

**Hint:** those components still work, but protect **different layers**. There is no standard one-to-one call replacing the Security Manager sandbox.

### Exercise 8 — JDK upgrade plan

Design a checklist for upgrading a Java 21 application with untrusted plugins to JDK 25 or 27; specify how to detect VM flags, calls, dependencies, the security testing workflow, and rollback.

**Hint:** inventory, legacy code, JDK support, authorization/isolation, testing both allowed and denied behaviors, logging, and production-like rollout testing.

## 14. Official Sources and Version Cross-References

- [OpenJDK — JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486): decision and implementation behavior starting in Java 24.
- [OpenJDK — JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411): Java 17 milestone leading to the disabling roadmap.
- [Oracle JDK 24 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html): primary source for `get`/`set`, startup flags, related APIs, and migration.
- [Oracle JDK 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html): confirms the behavior remains in effect in newer JDKs.
- [Oracle JDK 27 — `System` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html): both deprecated-for-removal methods, return values, and exceptions.
- [Oracle JDK 27 — Deprecated List](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html): status of legacy Security Manager APIs and migration advice.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): JEP 486 among the major changes in Java 24.
- [Oracle JDK 25 — Security Developer's Guide](https://docs.oracle.com/en/java/javase/25/security/security-manager-is-permanently-disabled.html): migration and alternative protection choices.

**Summary:** Since **Java 24**, the Security Manager **cannot be enabled or newly installed**. `System.getSecurityManager()` is **always `null`**, while `System.setSecurityManager(...)` **always throws `UnsupportedOperationException`, even when passing `null`**. Startup configurations requesting to enable the manager halt the JVM before `main`; legacy permission policies no longer control resources. On JDK 25–27, this continues to hold. During migration, you must **restore the actual protection goal via authorization and/or OS/process isolation**, rather than merely eliminating exceptions and assuming the application is secure.