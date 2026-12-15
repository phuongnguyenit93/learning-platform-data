# Distinguishing Mechanism Disabling from Full Removal of Security Manager APIs

> **Chapter:** Security Manager Disabled · **Module:** `JAVA_VERSION_JAVA24` · **Updated:** 29/11/2026.  
> Objective: accurately explain **JEP 486 — Permanently Disable the Security Manager** in Java 24, distinguish **a non-functional mechanism** from **classes/methods that still exist with altered behavior**, and design security upgrades toward Java 25–27. This knowledge remains valid on current JDKs; legacy API examples are strictly for compatibility analysis, **not recommendations for new usage**.

## 1. Version Landscape: Disabled Does Not Mean Removed

| JDK | Change milestone | Practical meaning |
| --- | --- | --- |
| **17** | [JEP 411](https://openjdk.org/jeps/411): deprecated Security Manager for removal | Transition path still existed; warnings emitted when enabling/installing |
| **18–23** | Transition period for Security Manager | Useful only when analyzing legacy systems predating Java 24 |
| **24** | [JEP 486](https://openjdk.org/jeps/486): **permanently disabled** | Cannot enable Security Manager at startup or runtime; many APIs remain present |
| **25** | Added several `Permission` types to deprecated-for-removal list | Increased pressure to remove dependencies on the legacy permission model |
| **26–27** | Security Manager remains **disabled**, legacy APIs **not yet fully removed** | New code should not import legacy APIs; legacy systems require inventory |
| **Future JDK, version unconfirmed** | Planned **removal of Security Manager APIs** | Do not tie plans to an unconfirmed version number |

On **Java 27 (11/2026)**, `java.lang.SecurityManager`, `java.security.AccessController`, `java.security.Policy`, and `System.getSecurityManager/setSecurityManager` still appear in the API documentation and the **deprecated for removal** list. However, that **does not** restore the legacy Java permission-granting or sandbox mechanism.

**Two statements that cannot be interchanged:**

- **“The Security Manager is disabled”**: the JVM has no active Security Manager, cannot install a new one, and does not automatically perform permission checks against `java.policy`.
- **“All Security Manager APIs have been removed”**: class or method names no longer exist and fail to resolve/link; **this is not yet the full state of JDK 24–27**.

**For production:** Java 24 is non-LTS, so prefer a **currently maintained JDK** such as Java 25 LTS, or a verified target JDK. The Security Manager is permanently disabled across all Java 24–27 releases; no preview flag or incubator module is needed to observe this.

Primary sources: [Oracle JDK 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html), [Oracle Migration Guide JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html).

## 2. What Did the Security Manager Previously Protect?

In the pre-Java 24 model, Java APIs could consult the Security Manager before risky operations. `Policy` combined `Permission` and `ProtectionDomain` to determine which code source was permitted to read/write files, connect to networks, manage threads, or perform specific runtime actions. `AccessController.doPrivileged` could alter the scope of stack-based checks within that model.

```mermaid
flowchart TD
    A["Java code calls file-read or socket API"] --> B{"Security Manager present?"}
    B -- "Older JDK: yes" --> C["Check stack, Policy, and Permission"]
    C --> D{"Allowed?"}
    D -- "Yes" --> E["Proceed"]
    D -- "No" --> F["SecurityException"]
    B -- "JDK 24+: always no" --> G["No Security Manager check"]
    G --> H["OS permissions and other checks still apply"]
```

The legacy model relied on the Java stack/policy to create a **sandbox for code running in the same JVM**. JEP 411/486 established that this is **no longer a maintained protection mechanism** in modern Java applications. Untrusted plugin code running in the same process cannot be isolated via Security Manager starting in JDK 24.

**Do not conclude Java has lost all security.** The following mechanisms do not depend on the Security Manager and remain valuable: bytecode verification, Java type safety, JPMS encapsulation, JCA/JSSE, TLS, keystores, native-access controls, application authentication/authorization systems, OS-enforced file/network permissions, and process/container isolation.

**The Security Manager differs from active Java 24 features:** Stream Gatherers and the Class-File API became standard APIs; virtual threads improved `synchronized` behavior; AOT assists startup; ML-KEM/ML-DSA serve post-quantum cryptography. None of those features “re-enables” the Security Manager.

## 3. Actual API Behavior Matrix for JDK 24–27

Per the official table in the [Oracle Security Developer Guide JDK 27](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html):

| Still-present API | Current behavior | Action to take |
| --- | --- | --- |
| `System.getSecurityManager()` | **Always returns `null`** | No longer need branches checking whether a manager exists |
| `System.setSecurityManager(manager)` | **Always throws `UnsupportedOperationException`**, even with `null` | Remove code attempting to install a manager |
| `SecurityManager` | Class name/constructor still exist; cannot be set as system-wide manager | Do not create new manager subclasses |
| `SecurityManager.check*` | **Always throws `SecurityException`**; `checkPermission` takes the deny path | Do not use for authorization |
| `AccessController.doPrivileged(...)` | Action runs immediately, as in an environment without Security Manager | Remove meaningless wrappers in newer-JDK code |
| `AccessController.doPrivilegedWithCombiner(...)` | Action runs; legacy privilege-granting semantics are gone | Do not rely on it for privilege elevation |
| `AccessController.checkPermission(...)` | **Always throws `AccessControlException`** | Replace with real permission checks |
| `AccessController.getContext()` | Returns a context granted no permissions | Do not use as an authorization context |
| `AccessControlContext.checkPermission(...)` | **Always throws `SecurityException`** | Remove context-based permission checks |
| `Policy.setPolicy(...)` | **Always throws `UnsupportedOperationException`** | Cannot install `java.policy` or a new policy |
| `Policy.getPolicy()` | Returns a policy that **grants no permissions**, `implies` returns `false` | Do not use `Policy` as an ACL |
| `Permission.checkGuard(...)` | **Always throws `SecurityException`** | Do not use `Guard` as a Java sandbox mechanism |
| `ProtectionDomain` | No longer receives grants from the policy system; default domain permissions may be null | Do not use this permission set as a security model |
| `Subject.getSubject(context)` | **Always throws `UnsupportedOperationException`** | Use `Subject.current()` |
| `Subject.doAs` / `doAsPrivileged` | Runs action and binds `Subject` in scope, but deprecated-for-removal | Use `Subject.callAs(...)` for new code |
| `RMISecurityManager` | Class remains where the RMI module is present; follows disabled SecurityManager semantics | Do not use to enable an RMI sandbox |

**Most important point:** On Java 24+, Java file-reading APIs **do not call Security Manager checks**, yet **code directly calling** `AccessController.checkPermission` will **always be denied**. Thus you can simultaneously observe file reads no longer blocked by policy while a custom component calling permission checks continuously throws exceptions. These are **two different execution paths**, not a contradiction.

Other methods that previously threw `SecurityException` when a manager was present have dropped that check path; that does not mean `SecurityException` was deleted or all security errors were disabled. A library/application may still throw `SecurityException` under another contract, and the OS can still return `AccessDeniedException`.

## 4. Compatibility Probe Example: Methods Still Compile, Sandbox Is Gone

The snippet below **intentionally** uses deprecated APIs to demonstrate JDK 24–27 behavior. It is **not production code**. Create `SecurityManagerCompatibilityProbe.java`:

```java
import java.security.AccessControlException;
import java.security.AccessController;
import java.security.Policy;
import java.security.PrivilegedAction;

@SuppressWarnings("removal") // Used only for compatibility probing.
public final class SecurityManagerCompatibilityProbe {
    public static void main(String[] args) {
        // Class/method still exist, but no active manager exists.
        System.out.println("getSecurityManager == null: "
                + (System.getSecurityManager() == null));

        try {
            System.setSecurityManager(null);
            throw new AssertionError("Must not enable Security Manager");
        } catch (UnsupportedOperationException expected) {
            System.out.println("setSecurityManager: UNSUPPORTED");
        }

        String text = AccessController.doPrivileged(
                (PrivilegedAction<String>) () -> "action-ran");
        System.out.println("doPrivileged: " + text);

        try {
            AccessController.checkPermission(
                    new RuntimePermission("exitVM"));
            throw new AssertionError("checkPermission must deny");
        } catch (AccessControlException expected) {
            System.out.println("checkPermission: DENIED");
        }

        try {
            Policy.setPolicy(null);
            throw new AssertionError("setPolicy must be unsupported");
        } catch (UnsupportedOperationException expected) {
            System.out.println("Policy.setPolicy: UNSUPPORTED");
        }
    }
}
```

Use **JDK 24, 25, or 27** to observe:

```text
java -version
javac SecurityManagerCompatibilityProbe.java
java SecurityManagerCompatibilityProbe
```

Expected output:

```text
getSecurityManager == null: true
setSecurityManager: UNSUPPORTED
doPrivileged: action-ran
checkPermission: DENIED
Policy.setPolicy: UNSUPPORTED
```

`@SuppressWarnings("removal")` only keeps the **example** from printing certain compiler warnings; it **does not enable features**, grant permissions, and **is not a migration strategy**. In real application CI, warnings should be **enabled** to detect references to APIs slated for removal.

### 4.1. Legacy startup flags prevent the JVM from running

Examples from Java prior to 24:

```text
java -Djava.security.manager=allow -jar app.jar
java -Djava.security.manager=default -jar app.jar
java -Djava.security.manager=com.example.CustomSecurityManager -jar app.jar
```

On Java 24–27, if an option **attempts to enable or allow** the Security Manager, the JVM **errors during initialization before `main`**, for example:

```text
Error occurred during initialization of VM
java.lang.Error: A command line option has attempted to allow or enable the
Security Manager. Enabling a Security Manager is not supported.
```

**There is no way to convert this error into a warning or re-enable the mechanism**. You must remove legacy startup flags from scripts, container entrypoints, systemd/Windows services, IDE/CI, `JDK_JAVA_OPTIONS`, and `JAVA_TOOL_OPTIONS`.

## 5. Legacy Application Groups Affected Differently

| Legacy code usage | What happens on JDK 24+ | Required remediation level |
| --- | --- | --- |
| Only `if (System.getSecurityManager() != null)` | Branch always false | May not fail yet, but should be removed to avoid upcoming API deletion |
| Wraps action with `doPrivileged` | Still executes callback directly | May still run, but new code should remove it |
| `setSecurityManager(...)` at runtime startup | Throws `UnsupportedOperationException` | **Must fix** |
| `Policy.setPolicy(...)` | Throws `UnsupportedOperationException` | **Must fix** |
| Direct `AccessController.checkPermission` | Throws `AccessControlException` | **Must replace authorization** |
| Uses `AccessControlContext`/`Policy.implies` | No meaningful grants/policies remain | Do not treat as a permission source |
| Uses `Subject.getSubject` | Throws `UnsupportedOperationException` | Use `Subject.current` |
| Sandboxes plugins via `java.policy` | No sandbox remains | **Switch to OS/process isolation architecture** |
| RMI downloads classes from remote codebase | Remote code downloading removed | Switch to controlled class distribution |
| `SecurityManager.checkExit` blocks `System.exit` | No Security Manager interception remains | Move to worker process or instrumentation for narrow cases |

**Why not just change exception handling?** If code previously relied on `Policy` to let a plugin read one directory while denying all others, catching the error and continuing **loses permission control**. Upgrade goals must include **moving the security boundary**, not merely turning tests green.

### 5.1. `doPrivileged` still runs but does not elevate privileges

A legacy pattern used `AccessController.doPrivileged` to wrap a property read. With JDK 24+, the callback runs directly without changing JVM rights; it can be replaced with the direct API call when compatibility with older JDKs having a real Security Manager is unnecessary:

```java
// Current code: does not use deprecated doPrivileged.
String home = System.getProperty("user.home");
```

Removing the wrapper can break compatibility if a library still supports pre-24 JDKs with an active Security Manager. Therefore apply this only after **confirming the support matrix**; a multi-JDK library may need a temporary shim and a clear removal plan.

### 5.2. Do not treat every `SecurityException` as “obsolete”

`SecurityException` and `AccessControlException` still exist in JDK 27. `SecurityException` may be thrown by the application/SDK itself for authorization or custom security conditions. Broadly removing `catch` blocks or swallowing all exceptions hides real errors worth handling. Analyze **each call site** and distinguish:
- legacy direct-check APIs that now always throw;
- business policies that **must still deny** unauthorized actions;
- OS/FS/network errors with their own mechanisms.

## 6. `java.policy` Was Removed, While `java.security` and Cryptography Remain

JDK 24 removed the system policy file previously used for the Security Manager:

```text
$JAVA_HOME/conf/security/java.policy
```

Legacy settings no longer supported:

| Property / file | Meaning on JDK 24–27 |
| --- | --- |
| `-Djava.security.manager=allow/default/CustomManager` | **Invalid**: attempting to enable manager causes JVM startup error |
| `java.security.policy` | No longer grants permissions via `java.policy` |
| `policy.provider`, `policy.url.n`, `policy.ignoreIdentityScope` | No effect in the legacy policy engine |
| `package.access`, `package.definition` | No Security Manager blocking mechanism remains |
| `jdk.security.filePermCompat` | No longer supported |
| `java.security.debug=access`/`policy` | Legacy debug options no longer supported |
| `$JAVA_HOME/conf/security/java.policy` | **Removed** as of JDK 24 |
| **`$JAVA_HOME/conf/security/java.security`** | **Still exists** for providers, algorithms, and TLS/crypto security settings |

**Do not confuse `java.policy` and `java.security`.** Disabling the Security Manager **does not delete JCA**, `KeyStore`, `Signature`, `Cipher`, TLS/JSSE, key stores, security providers, or the post-quantum cryptography algorithms ML-KEM/ML-DSA added in Java 24.

Do not delete or disable `jdk.tls.disabledAlgorithms`, truststore/certificate validation, or JCA provider settings over a `java.security.manager` error. Those are **active** security mechanisms.

## 7. Permission APIs: Further Deprecated in JDK 25/26, Not Completely Gone Yet

Classes such as `java.io.FilePermission`, `java.lang.RuntimePermission`, `java.net.SocketPermission`, `java.util.PropertyPermission`, and `javax.net.ssl.SSLPermission` still exist. However, **a class existing does not mean the VM blocks access based on that class**.

- **JDK 25** deprecated for removal many permission classes including `FilePermission`, `RuntimePermission`, `ReflectPermission`, `NetPermission`, `URLPermission`, `AuthPermission`, `LoggingPermission`, and related types.
- **JDK 26** continued deprecating for removal additional types such as `SocketPermission` and `SQLPermission`.
- **JDK 27** still retains many classes in the Java SE API, though they are no longer used by the JVM as a security sandbox.

A `FilePermission` object can still be instantiated or compared by some methods, but **must not** be interpreted as the OS allowing reads of that path, or a `java.policy` granting permission to Java code.

Sources: [Oracle JDK 25 Release Notes — Permission classes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html), [Java SE 27 Deprecated API List](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html).

## 8. JAAS/Subject: An Example That Truly Has a Replacement API

You should not say “nothing related to the Security Manager has an alternative.” **There is no equivalent Security Manager sandbox in Java SE**, yet some tasks that used related APIs do have modern APIs.

`javax.security.auth.Subject.getSubject(AccessControlContext)` **always throws `UnsupportedOperationException`** starting in JDK 24. `Subject.doAs` and `Subject.doAsPrivileged` still bind a `Subject` within the action scope, but are deprecated for removal. The APIs to use:

- **`Subject.current()`**: returns the `Subject` bound to the current thread's execution scope, or `null` when none exists.
- **`Subject.callAs(subject, Callable<T>)`**: runs an action in a scope bound to the corresponding `Subject`.

Example using no deprecated Security Manager APIs, runnable from Java 24:

```java
import java.security.Principal;
import javax.security.auth.Subject;

public final class ModernSubjectDemo {
    public static void main(String[] args) {
        Subject authenticated = new Subject();
        Principal identity = () -> "billing-service";
        authenticated.getPrincipals().add(identity);

        String name = Subject.callAs(authenticated, () -> {
            Subject current = Subject.current();
            if (current == null || current.getPrincipals().isEmpty()) {
                throw new SecurityException("No authenticated principal");
            }
            return current.getPrincipals().iterator().next().getName();
        });

        System.out.println(name); // billing-service
    }
}
```

**Warning:** The example only demonstrates the **Subject bind/read mechanism**. `new Subject()` does not authenticate identity; a client request **must not self-assign a `Subject` name** and be treated as logged in. Real systems must verify credentials/tokens before binding a `Subject`, then check roles/resource ownership in the service. `Subject.callAs` does not create a Java sandbox or restrict code in the same JVM.

Sources: [Oracle — Migrate Subject.getSubject and Subject.doAs to current/callAs](https://docs.oracle.com/en/java/javase/25/security/migrating-from-deprecated-removal-subject-getsubject-subject-doas-methods-subject-current-subject-callas-methods.html), [JDK 27 Subject Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/security/auth/Subject.html).

## 9. What Can Replace the Security Manager on Current JDKs?

**No single new Java SE API replaces the entire Security Manager.** Solutions vary by **protection goal**:

| Legacy security goal | No longer usable | Still-applicable solution |
| --- | --- | --- |
| Forbid untrusted plugin from reading host files | `FilePermission`/`java.policy` in the same JVM | **Separate process/container**, least-privilege OS user, read-only mounts, separated secrets |
| Restrict plugin sockets/egress | `SocketPermission` in Java policy | Firewall, network namespace, egress policies, deny-by-default routing |
| Control user roles on documents | `AccessController.checkPermission` tied to Java codebase | **Application authorization** on authenticated principal, roles/scopes, tenant ownership |
| Prevent plugin from calling `System.exit` | Override `SecurityManager.checkExit` | **Worker process** and supervisor; instrumentation for narrow trusted-code use cases |
| Limit CPU, memory, process count | Java policy/permission checks | cgroups/containers/resource quotas, timeouts, job objects |
| Let a service “elevate privileges” for data operations | `doPrivileged` and stack-based permission grants | Service separation, OS credentials, KMS/secret delegation, audited privileged APIs |
| Allow only specific modules to call native code | Security Manager policies | JEP 472 `--enable-native-access`, restrict modules/JNI/FFM **and** OS sandbox |
| Block reflective/internal Java access | Legacy permission checks | JPMS encapsulation, control exports/opens; this is not an OS sandbox |
| Control library/plugin provenance | Trusting policy-constrained code is safe | SBOM, artifact signing, verification, patch management, process isolation |

### 9.1. Application authorization instead of permission checks

The code below uses a `PrincipalContext` **created by a trusted authentication layer** to check **business permissions** on a specific resource:

```java
import java.util.Objects;
import java.util.Set;

public final class ResourceAuthorization {
    public record PrincipalContext(
            String userId,
            String tenantId,
            Set<String> permissions) {}

    public record Document(
            String documentId,
            String tenantId,
            String content) {}

    public static String readDocument(
            PrincipalContext principal, Document document) {
        Objects.requireNonNull(principal);
        Objects.requireNonNull(document);

        if (!principal.permissions().contains("documents:read")) {
            throw new SecurityException("Missing permission to read document");
        }
        if (!principal.tenantId().equals(document.tenantId())) {
            throw new SecurityException("Does not belong to tenant");
        }
        return document.content();
    }
}
```

**Practical security requirements:**

1. Do not construct `PrincipalContext` directly from user-submitted JSON parameters. Verify JWT/session/OIDC/mTLS at the trust boundary and validate issuer, audience, expiry, signature, and revoked credentials.
2. Check roles/scopes against the **actual resource** fetched from storage and its tenant ownership, not merely a client-supplied tenant ID.
3. Enforce policies consistently across **every** endpoint, background job, batch, and database access path; do not allow bypassing authz helpers.
4. Log appropriate audit events, without logging credentials/secrets.
5. The code above is only **authorization logic in a trusted application**, not a sandbox against a malicious Java plugin running in the same process and accessing other objects.

When files/networks are the target resources, **OS permissions must still restrict the process**. For example, `Files.readString` can throw `AccessDeniedException` if the OS user lacks permission; there is no need and no reason to instantiate `new FilePermission(...)` to mimic the legacy API.

### 9.2. Sandboxing untrusted code requires a process/OS boundary

`ClassLoader`, `ModuleLayer`, and JPMS help organize namespaces/encapsulation. They **do not** replace the legacy Security Manager's resource boundaries or control every system call made by code running inside the JVM.

```mermaid
flowchart LR
    A["Main app: holds credentials"] --> B["Authenticated IPC/RPC with quotas"]
    B --> C["Separate plugin worker process"]
    C --> D["Minimal OS identity, read-only mounts"]
    D --> E["Network egress/CPU/RAM/time limits"]
```

Separate plugins into their own process/container, assign a minimal OS identity, restrict mounted volumes, and deny access to host secrets. Depending on the OS, use seccomp/AppArmor/SELinux/Windows sandboxes or a hypervisor. A container running `--privileged`, mounting the Docker socket, or mounting host secrets is **not** inherently safe; evaluate the threat model and test it.

### 9.3. A Java agent is only narrow interception

Oracle JDK 27 describes a **Java agent using the Class-File API** to rewrite bytecode at class load time and block `System.exit` in certain classes. This is a tool for **instrumentation**, observability, or applying a rule to **controlled code**, not an unbypassable sandbox. When running genuinely untrusted code, process isolation is still required to protect the service.

Source: [Oracle JDK 27 — Migrating Away and an Agent that Blocks System.exit](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html).

## 10. RMI Remote Code Downloading: Removed Mechanism Even Though RMI APIs Remain

`java.rmi.server.RMIClassLoader` still has its API and service-provider mechanism in current Java. However, the legacy **remote code downloading** feature — loading classes from a codebase provided by an RMI peer — **has been removed** because it previously depended on the Security Manager to handle untrusted code.

Do **not** resolve this by restoring `-Djava.security.manager`; JDK 24+ refuses to enable it. When a system needs to update plugins/remote components, use a **trusted artifact registry, provenance/signature/checksum verification, version pinning**, and explicit deployment. If untrusted third-party code must be executed, isolate it in a separate process with OS limits.

**Do not confuse:** the presence of `RMIClassLoader` does not mean unauthenticated remote class loading from peers under legacy policy still exists. An RMI service with pre-packaged class files is a different use case from remote code downloading.

## 11. Inventorying Dependencies from Code to Launch Configuration

### 11.1. Finding Security Manager traces in source code

Search application source, relevant dependencies, and configuration files:

```text
System.getSecurityManager(
System.setSecurityManager(
new SecurityManager(
extends SecurityManager
AccessController.checkPermission(
AccessController.doPrivileged(
AccessController.getContext(
AccessControlContext
java.security.Policy
Policy.setPolicy(
java.security.Permission
new FilePermission(
new SocketPermission(
Subject.getSubject(
Subject.doAs(
RMISecurityManager
RMIClassLoader
java.security.manager
java.security.policy
java.policy
package.access
package.definition
```

This is an **inventory checklist**, not an automatic deletion list: `checkPermission` may be the name of a valid framework authorization helper; `java.security` contains still-supported JCA/JSSE APIs; `RMIClassLoader` has other local/classloader uses.

### 11.2. Using `jdeprscan` on existing binaries

`jdeprscan` checks usage of **deprecated Java SE APIs**, including **deprecated for removal**. Example run using JDK 27:

```bash
java -version
jdeprscan --help
jdeprscan --release 27 --for-removal --class-path "libs/*" app.jar
jdeprscan --release 27 --for-removal --class-path "libs/*" build/classes
```

If using JDK 25, replace `--release 27` with `--release 25` and use that toolchain's scanner. On Windows, when passing multiple directories in the classpath, use **`;` instead of `:`**. Check `jdeprscan --help` on your actual JDK to confirm supported releases.

**Limitations to note clearly:**

- `jdeprscan` performs **static binary analysis** for deprecated Java SE APIs; it does not detect all third-party APIs.
- It may report missing classes if the classpath is incomplete; include dependencies to reduce false negatives.
- Reflection, generated code, native code, or dynamically loaded plugins may not be fully analyzed.
- Results do not prove a method actually executed, nor do they inspect startup flags or policy files.
- Code may still use legacy APIs inside a closed-source library; update/review transitive dependencies.

For team-owned code, enable:

```text
javac -Xlint:removal ...
```

Depending on configuration, warnings can be promoted to CI errors. Do **not** apply `@SuppressWarnings("removal")` project-wide as a migration measure; in the compatibility probe example, it only served to demonstrate behavior.

### 11.3. Do not skip inventorying launcher configs

A codebase that does not import `SecurityManager` can still **fail to start** if scripts pass `-Djava.security.manager=allow`. Inspect:

- Dockerfile/entrypoint, Kubernetes/Helm, systemd, and Windows service wrappers.
- Maven Surefire/Failsafe `argLine`, Gradle `Test`/`JavaExec`, IDE run configurations.
- `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS`, and `@argfiles`.
- App server/container wrappers, plugin frameworks, and test sandbox setups.
- `java.policy` or custom `Policy` configured indirectly by scripts or libraries.

Do not only edit `pom.xml` and assume production launch args are updated; inspect the **effective command line** and logs on the distributed image.

## 12. Test Matrix to Verify the Transition

| Test | Input/condition | Expected result on JDK 24–27 |
| --- | --- | --- |
| Startup without legacy flag | `java -jar app.jar` | JVM starts normally (if app is valid) |
| Enable manager via CLI | `-Djava.security.manager=allow` | **VM initialization error** before `main` |
| Read manager | `System.getSecurityManager()` | `null` |
| Install manager | `System.setSecurityManager(null)` | `UnsupportedOperationException` |
| `doPrivileged` | Action returns data | Action still runs, **no privilege elevation** |
| Direct `checkPermission` | `AccessController.checkPermission` | `AccessControlException` |
| Install legacy policy | `Policy.setPolicy(null)` | `UnsupportedOperationException` |
| Legacy Subject lookup | `Subject.getSubject(context)` | `UnsupportedOperationException` |
| New Subject APIs | `Subject.current/callAs` | Subject bound properly within action scope |
| OS denies file read | Process lacks read permission | OS I/O exception, regardless of no Security Manager |
| User lacks business permission | Request with invalid role/tenant | Service **denies** per authorization policy |
| Plugin runs separately | Worker has restricted files/network | OS/container policy blocks unauthorized access |
| Legacy RMI remote downloading | Client/server attempts loading remote codebase class | Legacy class-loading mechanism absent |
| Scan deprecated APIs | `jdeprscan --for-removal` | Inventory and owner assigned for each risk |
| Java 27 | Security Manager APIs remain in class library | Build may see APIs, but cannot enable manager |

**Pass criteria:** not merely “compiles” or “zero warnings,” but verifying **startup, business workflows, authentication, authorization, tenant isolation, OS restrictions, and handling of untrusted code**. A warning-free test run that deleted all business permission checks is **unsafe**.

### 12.1. Production testing choices

For new services, use **JDK 25 LTS or an approved current JDK** as the baseline. Java 24 non-LTS is only needed if a system must reproduce JEP 486 behavior as of its introduction. Do not compare performance or startup time between Java 17 and 27 and attribute every difference to the Security Manager: JIT, GC, TLS, virtual threads, the Class-File API, native access, and many other mechanisms have also changed.

### 12.2. Functional and security test scenarios

1. Start the service with updated runtime flags, without `-Djava.security.manager`.
2. Call authz-protected endpoints with a user lacking roles, wrong tenant, and expired session; verify all are denied.
3. Verify file/network access under a least-privilege OS user, not root/administrator.
4. If plugins/dynamic JS scripting exist, test running them in an **isolated worker process**, ensuring they cannot read host secrets or connect to arbitrary networks.
5. Run JAAS/Subject use cases with `current/callAs`; do not use `getSubject`.
6. Verify dependency scans, startup logs, and pipelines on the actual OS/container.
7. Roll out via canary with rollback criteria for authorization errors, data exposure, or integration failures.

## 13. Project-Level Migration Plan

Suppose a Java 17 system previously used the Security Manager to apply `java.policy` to plugins and included a `doPrivileged` library.

**Step 1 — Categorize dependencies.** List startup flags, `SecurityManager` subclasses, `Policy`/`Permission` checks, `AccessController` wrappers, `Subject`/JAAS, and RMI codebase loading. Each item gets an owner, source or dependency location, risk level, and use case.

**Step 2 — Separate goals.** Identify what is just a removable compatibility shim; what protects data that must not be exposed; and what acts as a security boundary for third-party code requiring a process architecture change.

**Step 3 — Replace with current solutions.** Use service-level authorization for business rights, OS/container isolation for plugins, and `Subject.current/callAs` for subject scoping. Do not replace with a policy file or a secret JVM flag.

**Step 4 — Test before rollout.** `jdeprscan` and lint, smoke/integration/E2E tests, negative authorization tests, OS permission tests, crash/recovery, and logs. Ensure policies still protect sensitive content.

**Step 5 — Maintain.** Whenever vendors update the JDK or dependencies, rerun scans and regressions. Watch release notes to learn **when APIs are actually removed**, rather than guessing a version.

```mermaid
flowchart TD
    A["Inventory code/dependencies/launch flags"] --> B{"Attempts to enable Security Manager?"}
    B -- "Yes" --> C["Remove flags / custom manager"]
    B -- "No" --> D["Scan deprecated APIs"]
    C --> D
    D --> E{"Needs permission checks / sandbox?"}
    E -- "Business authz" --> F["Replace with application policy"]
    E -- "Untrusted plugin" --> G["Process + OS isolation"]
    E -- "Compatibility only" --> H["Remove legacy wrappers"]
    F --> I["Test startup + denial + isolation"]
    G --> I
    H --> I
    I --> J["Canary, release, monitor"]
```

## 14. Misconceptions to Correct

**“JDK 24 completely deleted the `SecurityManager` class.”** False. The mechanism is permanently disabled, yet the class/methods remain in the JDK 27 API as deprecated for removal.

**“Because `getSecurityManager()==null`, Java has no security left.”** False. OS permissions, JCA/JSSE, TLS, module checks, authentication, and application authorization are still needed and active.

**“`doPrivileged` allows bypassing OS file permissions.”** False. It grants no new privileges and does not bypass OS ACLs.

**“`AccessController.checkPermission` will pass because no manager exists.”** False. This direct-check method **always throws `AccessControlException`** on JDK 24+.

**“Simply deleting the Security Manager flag makes all untrusted plugins safe.”** False. Another security boundary is required, typically process/OS isolation.

**“`java.policy` being removed means Java no longer has `java.security`.”** False. `java.security` still configures cryptographic/JCA security, independent of Security Manager policies.

**“Because `Subject` still exists, `Subject.getSubject(context)` still runs.”** False. This method always throws `UnsupportedOperationException`; use `Subject.current/callAs`.

**“The `Permission` classes still compile so the old policy works.”** False. Class availability does not mean the JVM enforces grants. Several permission types were deprecated in JDK 25/26.

**“A separate `ClassLoader` is enough to isolate malicious code.”** False. A classloader is not an OS sandbox; untrusted code still shares process privileges and native libraries.

**“All `SecurityException`s are meaningless now.”** False. Exceptions and authorization checks defined by applications can still be valid.

## 15. Final Checklist Before Upgrading JDK

- [ ] Distinguished **JDK 24 permanently disabled** from **APIs still present in JDK 27**.
- [ ] Removed `-Djava.security.manager=allow/default` and custom manager startup options.
- [ ] Removed code calling `System.setSecurityManager`/`Policy.setPolicy`; do not catch and ignore the error.
- [ ] Replaced direct `AccessController.checkPermission` and `AccessControlContext` checks with a real authorization model.
- [ ] Reduced/removed `doPrivileged` wrappers once all supported runtimes are Java 24 or newer.
- [ ] Migrated `Subject.getSubject` to `Subject.current` and `Subject.doAs` to `Subject.callAs` where appropriate.
- [ ] Audited RMI codebase loading; do not rely on legacy flags to re-enable remote code downloading.
- [ ] Removed ineffective `java.policy` grant configs while keeping `java.security` and TLS/crypto/keystore policies.
- [ ] Ran `jdeprscan --release <target> --for-removal`, compiler warnings, and dependency artifact reviews.
- [ ] Verified the system does not rely on `SecurityManager` as a plugin sandbox.
- [ ] Enforced least privilege at OS/container/process level, restricting filesystem/network/secrets.
- [ ] Verified authentication/authorization requirements by user, tenant, role, and data ownership using negative tests.
- [ ] Avoided running the app with excessive OS privileges just to stop legacy permission tests from failing.
- [ ] Updated dependencies/profilers/agents and tracked official API removal in future JDKs.
- [ ] Chose a **currently supported JDK** for new production deployments rather than staying on non-LTS JDK 24 just because legacy code used Security Manager.

## 16. Review Questions

**1. Does Java 27 still have the `SecurityManager` class?** Yes, but it is deprecated for removal and cannot be installed as the system manager.

**2. Why does `System.setSecurityManager(null)` still error?** Because starting in JDK 24, the method always throws `UnsupportedOperationException` regardless of the argument passed.

**3. Does `doPrivileged` on JDK 27 grant privileges bypassing OS ACLs?** No; the callback runs as ordinary Java code.

**4. Why does direct `AccessController.checkPermission` fail even though Java file-reading APIs do not call the Security Manager?** Because the direct-check method changed to always deny; Java file APIs no longer perform the legacy check.

**5. Can a legacy JDK policy be reinstalled with `Policy.setPolicy`?** No; this method always throws `UnsupportedOperationException`.

**6. Can `Subject.current()` be used without enabling the Security Manager?** Yes. It reads the `Subject` bound to the scope via `Subject.callAs` and does not depend on the legacy sandbox.

**7. Should `java.security` be deleted along with `java.policy`?** No. `java.security` remains the JDK's configuration for security providers and algorithms.

**8. If an untrusted plugin runs in the same JVM, does the module path replace a sandbox?** No; process/OS isolation must be considered.

**9. Does `jdeprscan` detect the `-Djava.security.manager` flag in a container entrypoint?** No. Runtime configuration must be inspected separately.

**10. Which JDK will remove all Security Manager APIs?** Java 27 documentation states only **a future release**; there is no basis to tie it to a specific version number yet.

## Official References

1. [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): JDK 24 behavior and API removal roadmap.
2. [JEP 411 — Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411): Java 17 deprecation history.
3. [Oracle Java 24 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html): description at the original release.
4. [Oracle Java 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html): behavior tables for `System`, `Policy`, `AccessController`, `Subject`, RMI, and properties.
5. [Oracle Java 27 — Deprecated API List](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html): evidence that classes/methods remain present, marked for removal.
6. [Oracle JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): newly deprecated-for-removal permission classes.
7. [Java 27 SecurityManager Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/SecurityManager.html), [AccessController Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/AccessController.html), [Policy Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/Policy.html): current API contracts.
8. [Oracle — Migrating Subject.getSubject/doAs to Subject.current/callAs](https://docs.oracle.com/en/java/javase/25/security/migrating-from-deprecated-removal-subject-getsubject-subject-doas-methods-subject-current-subject-callas-methods.html): replacement JAAS APIs.
9. [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): migrating applications and related dependencies.
10. [Oracle JDK 27 — jdeprscan](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html): guide to scanning Java binaries for deprecated APIs.
11. [Oracle Secure Coding Guidelines for Java SE](https://www.oracle.com/java/technologies/javase/seccodeguide.html): historical `doPrivileged`/Security Manager guidelines apply only to JDKs **prior to 24**.
12. [JEP 472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): separate native permissions as of JDK 24, not the Security Manager.
13. [JEP 484 — Class-File API](https://openjdk.org/jeps/484): standard bytecode instrumentation mechanism, not an in-process security sandbox.

> **Remember:** Saying **“the Security Manager was permanently disabled starting in Java 24”** is accurate; saying **“all Security Manager APIs were removed from Java 24–27”** is false. Many methods remain present for temporary compatibility but lack sandbox behavior: `getSecurityManager` returns null, `doPrivileged` executes directly, direct checks always deny, and `setSecurityManager` cannot re-enable it. For new applications, use **identity-based authorization** and **process/OS isolation** instead of relying on `java.policy`, and resolve deprecated APIs before they are removed in a future JDK.