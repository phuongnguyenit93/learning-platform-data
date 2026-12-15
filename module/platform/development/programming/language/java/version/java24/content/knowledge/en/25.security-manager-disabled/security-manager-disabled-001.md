# JEP 486: Security Manager Permanently Disabled in Java 24

## 1. What Changed, and What Still Holds on Current JDKs?

The **Java Security Manager** used to be a mechanism allowing a Java application to check code permissions before performing sensitive operations, such as reading files, opening network connections, calling `System.exit`, or loading libraries. Programs could write a custom `SecurityManager`, using `java.policy` and `java.security.Permission` to attempt running code segments with different trust levels **within the same JVM**.

As of **JDK 24**, this model **no longer works**. **JEP 486 — Permanently Disable the Security Manager** decides to **permanently disable** the Security Manager: it cannot be enabled at JVM startup, nor can a new manager be installed via Java code at runtime. Related classes still remain in some JDK releases to support binary compatibility or source migration, but **no longer provide sandbox functionality as before**.

This is the lesson **“JEP 486: Security Manager Permanently Disabled in Java 24”** in the chapter **Security Manager Disabled** of module **JAVA_VERSION_JAVA24**. The goal of this lesson is to accurately identify the changes in Java 24, avoid outdated security tricks, and choose **currently effective protection models** when developing on newer JDKs.

> **Status updated as of 29/11/2026:** **JDK 24, 25, 26, and 27** all **cannot enable the Security Manager**. On **JDK 27**, classes such as `java.lang.SecurityManager`, `AccessController`, and `Policy` **may still appear in the API**, but they are **deprecated for removal** and no longer provide the legacy permission control system. Oracle/JEP 486 documentation states they will be removed in **a future JDK release**, and a specific release version should not be assumed without evidence. Using Java 17–23 or switching to an older JDK solely to restore this sandbox is not recommended.

| Milestone | Status | Implication for new projects |
| --- | --- | --- |
| JDK 17 — **JEP 411** | Security Manager and related APIs **deprecated for removal** | Historical milestone to understand the transition, **not** a new sandbox choice |
| **JDK 24 — JEP 486** | **Permanently disabled**; attempting to enable at startup causes an error | Migrate completely away from legacy policy/security checks |
| **JDK 25–27** | Continues to be disabled; many APIs still exist but have no effect or throw exceptions | Use OS permissions, process isolation, application authorization checks, and current security APIs |
| Later JDK | **Planned removal of Security Manager APIs** | Avoid adding new source dependencies on `forRemoval=true` APIs |

**Important:** No longer having a Security Manager **does not mean Java loses its other security mechanisms**. TLS/JSSE, JCA/JCE, authentication, certificates, keystores, module encapsulation, and **operating system permissions** still have their own roles. JEP 486 removes **an optional Java-code-level sandbox mechanism**, not the entire security of the JVM.

Foundational sources: [JEP 486](https://openjdk.org/jeps/486), [Oracle JDK 24 — Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html), [Oracle JDK 27 — Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html), [JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html).

## 2. Why Was the Security Manager Used, and Why Should It Be Abandoned?

### 2.1. Historical model — only for recognizing legacy code

Before Java 24, an application could use one or more parts of the following system:

```text
Trusted application JVM
  ├── Code from JARs/libraries/plugins with different trust levels
  ├── Java SecurityManager / AccessController
  ├── ProtectionDomain / Permission / Policy
  └── java.policy: grant / deny by code source, signer...
                         ↓
             Decide whether to allow sensitive Java operations
```

Some legacy applications used it to restrict **untrusted plugins**, historical Java Web Start applications, RMI remote code, classes checking `RuntimePermission`, or blocking `System.exit` when embedding Java code. This is **no longer a JDK-supported sandbox model**. It is presented here to inspect remaining dependencies, **not** to advise building new policy files or a `CustomSecurityManager`.

### 2.2. Difficult to guarantee a secure and effective sandbox

JEP 411/JEP 486 note that the Security Manager is a mechanism that is hard to maintain, rarely used to protect modern server applications, requires large parts of the JDK to participate in permission checks, and no longer handles untrusted code models well. The fact that code can still call JNI/native, library bugs, or complex execution paths makes managing a sandbox within a single JVM especially difficult.

The current protection model should separate:

- **Process trust:** restrict files, network, user privileges, and resources via OS/container/VM.
- **Authentication and business authorization:** control users/services/tenants at the API and service layers.
- **Runtime integrity:** use JPMS access controls, restrict native access, and limit reflection/agents according to appropriate JVM policies.
- **Supply chain management:** sign artifacts, verify dependencies, apply patches, and avoid running untrusted code in the same process.

**There is no “Security Manager version 2” in Java 24–27 replacing the entire legacy model**. Each requirement needs a solution suited to its protection boundary.

## 3. Security Manager Can No Longer Be Enabled via JVM Flags

### 3.1. The following commands are error examples — **do not use in production**

On JDK 24+, each of the following commands **attempts to allow or enable the Security Manager** and causes the JVM to **fail to initialize**:

```bash
# INTENTIONALLY INVALID COMMANDS — only to identify legacy startup config:
java -Djava.security.manager -version
java -Djava.security.manager=allow -version
java -Djava.security.manager=default -version
java -Djava.security.manager=com.example.CustomSecurityManager -version
```

According to Oracle documentation, an empty value form like `-Djava.security.manager=""` is also a request to enable it and is rejected. The JVM reports an error similar to:

```text
Error occurred during initialization of VM
java.lang.Error: A command line option has attempted to allow or enable the
Security Manager. Enabling a Security Manager is not supported.
```

The message may vary slightly by build/JDK; the core point is that **the error occurs before `main()`**. Therefore, application loggers, dependency injection, telemetry, or exception handlers in `main` cannot catch or resolve it. Inspect **process stderr, launcher scripts, environment variables, and JVM args**.

`-Djava.security.manager=disallow` was previously used to forbid enabling the Security Manager during testing before Java 24. On modern JDKs, the mechanism is **permanently disabled**; **there is no need to keep the `disallow` flag** in new designs, and it **does not create an extra sandbox layer**. Prefer **removing all related legacy configuration** from the launch environment.

### 3.2. Finding JVM flags injected from elsewhere

A source file might never mention Security Manager, yet the product still fails to start because of:

- Docker ENTRYPOINT, Kubernetes manifests, Helm values, JVM startup shell scripts, or systemd services.
- Environment variables `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, `_JAVA_OPTIONS` in the deployment environment.
- Maven Surefire/Failsafe, Gradle test tasks, application servers/launchers, and test harnesses.
- Config flags from old application libraries, legacy plugins, or operations documentation copied from earlier JDK versions.

**Recommendation:** record the **effective JVM command line** and environment variable values in controlled CI without printing secrets/tokens. Only remove the offending flag from the **actual configuration source**; do not manually edit the JDK installation or security properties to try re-enabling it.

### 3.3. Do not use a policy file to “grant all permissions”

`$JAVA_HOME/conf/security/java.policy` was **removed in JDK 24**. The `java.security.policy` property and many policy-specific properties are **unsupported/ignored**. For example:

```bash
# NO LONGER A VALID SOLUTION:
java -Djava.security.policy=/path/to/legacy.policy -jar app.jar
```

Even a policy containing `grant { permission java.security.AllPermission; };` **cannot re-enable** the Security Manager. If the program reads a file successfully, that is the result of **OS permissions and application logic**, **not** because `java.policy` granted permission.

**Do not confuse `java.policy` with `conf/security/java.security`.** The `java.security` file still holds important security properties and provider/algorithm configurations; only the fields **specifically tied to Security Manager** are disabled. Do not delete the entire `java.security` file during migration.

## 4. APIs Still Exist but No Longer Have Their Previous Meaning

### 4.1. JEP 486 impact table on JDK 24–27

| Legacy API | Current behavior | Consequence |
| --- | --- | --- |
| `System.getSecurityManager()` | **Always returns `null`** | `if (sm != null)` branches never run; do not treat this as confirmation the system is secure |
| `System.setSecurityManager(...)` | **Always throws `UnsupportedOperationException`**, even when attempting to set a custom manager | No way to install a sandbox at runtime |
| `AccessController.doPrivileged(...)` | **Runs the action directly**, as when no manager is present | No longer elevates privileges or switches permission check context; should be removed when refactoring |
| `AccessController.checkPermission(...)` | **Always throws `AccessControlException`** | Must not be used as a new business authorization checker |
| `AccessController.getContext()` | Returns an `AccessControlContext` that grants no permissions | Obtaining the context does not make permission checks work |
| `AccessControlContext.checkPermission(...)` | **Always throws `SecurityException`** | Custom permission checks relying on ACC cannot be used as before |
| `SecurityManager.check*` | **Always throws `SecurityException`**; `checkPermission` is typically `AccessControlException` | Must not be called directly to make security decisions |
| `Policy.getPolicy()` | Returns a policy that grants no permissions | Does not reflect an active sandbox policy |
| `Policy.setPolicy(...)` | **Always throws `UnsupportedOperationException`** | No mechanism to install a new policy |
| `Permission.checkGuard(...)` | **Always throws `SecurityException`** | Do not build new permissions/guards on the legacy model |
| `Thread.checkAccess()` / `ThreadGroup.checkAccess()` | No longer performs permission checks; methods are no-ops | Do not use as an access-control boundary |
| `java.security.policy` / `policy.url.n` | No longer supported by the Security Manager system | Has no sandbox effect |

Sources: [Oracle JDK 24 — Changes to the Security Manager API](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html) and [Javadoc SecurityManager JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/SecurityManager.html).

**Two opposite traps:**

1. **“Fail open” from skipping checks:** code like `if (System.getSecurityManager() != null) ...` always skips the check branch, potentially allowing an operation that was previously denied.
2. **“Fail closed” from calling checks directly:** code calling `AccessController.checkPermission(...)` always throws an exception, causing valid flows to fail even when policy previously allowed them.

Therefore, **do not** conclude that “all code using legacy APIs continues running normally” or “all operations will be blocked.” You must inspect **the exact API usage** in each library.

### 4.2. What was **not** removed

The following mechanisms continue to operate independently:

- **Java language access control** (`private`, `protected`, module `exports/opens`, and reflection/`MethodHandles` controls).
- **OS file permissions, network policies, and container limits**; Java I/O performs operations under the **process** privileges.
- **JCA/JCE/JSSE/TLS**, cryptography, certificates, `KeyStore`, signature verification, and security providers.
- **JAAS authentication, `Subject`, and `Principal`**; some legacy uses of `Subject` must migrate to newer APIs, but identity management has not disappeared.
- **`--enable-native-access` / `--illegal-native-access`** from JEP 472: a separate control mechanism for JNI/FFM, **not** a general-purpose sandbox permission.

Do not say “Java 24 no longer has `SecurityException`”: the exception class still exists and many other APIs can throw it for their own reasons.

## 5. JDK 24 Hands-On: Confirming Legacy APIs Are Disabled

The program below is a **verification/migration-aid probe** that intentionally uses APIs **deprecated for removal**. **Do not copy this code into a new security library.** The program does not read sensitive files, does not open network connections, and does not run untrusted code.

Create file `SecurityManagerReality24.java`:

```java
import java.security.AccessControlException;
import java.security.AccessController;
import java.security.PrivilegedAction;

@SuppressWarnings("removal") // Only for testing migration of obsolete APIs.
public class SecurityManagerReality24 {
    public static void main(String[] args) {
        System.out.println("manager=" + System.getSecurityManager());

        String action = AccessController.doPrivileged(
                (PrivilegedAction<String>) () -> "action-ran");
        System.out.println("doPrivileged=" + action);

        try {
            System.setSecurityManager(null);
            throw new AssertionError("setSecurityManager must fail");
        } catch (UnsupportedOperationException expected) {
            System.out.println("setSecurityManager=unsupported");
        }

        try {
            AccessController.checkPermission(
                    new RuntimePermission("exitVM"));
            throw new AssertionError("checkPermission must fail");
        } catch (AccessControlException expected) {
            System.out.println("checkPermission=always-denied");
        }
    }
}
```

On **JDK 24**:

```bash
java --version
javac --version
javac --release 24 SecurityManagerReality24.java
java SecurityManagerReality24
```

Output:

```text
manager=null
doPrivileged=action-ran
setSecurityManager=unsupported
checkPermission=always-denied
```

**Correct interpretation:**

- `manager=null` is **fixed** behavior in JDK 24+, and says nothing about the application's authorization policy.
- `doPrivileged=action-ran` does **not** mean the action was “elevated”; it simply invoked the action directly.
- `setSecurityManager=unsupported` proves a manager cannot be installed, **even when passing `null`**.
- `checkPermission=always-denied` does **not** show that all JVM file/network operations are blocked; it is only **the behavior of the legacy permission-check API**.

Do not use `--enable-preview` for this example: JEP 486 is a Java platform/runtime change, not a preview feature. The code may still compile on JDK 25–27 (per those releases' deprecated APIs), but **do not use it as a new dependency**, as these APIs are slated for future removal.

### 5.1. JVM startup negative test

If you want a CI check to detect legacy flags, run **a separate process**:

```bash
# Negative test: this command MUST exit with a nonzero exit code on JDK 24+.
java -Djava.security.manager=allow -version
```

In **PowerShell**, check `$LASTEXITCODE` afterward; in Bash, check `echo $?`. Do not let the test harness treat this startup error as an application bug to fix in Java code: remove the flag from launcher/JVM args.

## 6. From Legacy `Permission` Checks to Explicit Application Authorization

Suppose a service wants to allow only **authenticated users** with the `report:read` permission to download a report. Previously, some projects called `AccessController.checkPermission(new FilePermission(...))` as a hidden precondition. On JDK 24+, that is **no longer** a valid way to perform user authorization.

A modern approach is to use a **context from the authentication boundary** and check **business authorization** at the API/service boundary:

```java
import java.util.Set;

public class ReportGate24 {
    record AuthenticatedCaller(String id, Set<String> grants) { }

    static String readReport(AuthenticatedCaller caller) {
        if (caller == null || caller.grants() == null
                || !caller.grants().contains("report:read")) {
            throw new SecurityException("Not authorized to read report");
        }
        return "report-ready-for-" + caller.id();
    }

    public static void main(String[] args) {
        // DEMO: in a real system, grants must be verified at the
        // authentication/authorization service, not taken from user input.
        AuthenticatedCaller permitted = new AuthenticatedCaller(
                "user-123", Set.of("report:read"));
        AuthenticatedCaller denied = new AuthenticatedCaller(
                "user-456", Set.of());

        System.out.println(readReport(permitted));
        try {
            readReport(denied);
            throw new AssertionError("Should deny");
        } catch (SecurityException expected) {
            System.out.println("denied");
        }
    }
}
```

Run with **JDK 24+**, no special flags needed:

```bash
javac --release 24 ReportGate24.java
java ReportGate24
```

Output:

```text
report-ready-for-user-123
denied
```

**Security boundary:** `readReport` is only a **business permission check**. **Untrusted code running in the same process** could construct a fake `AuthenticatedCaller` and call this method if permitted to access the API. Therefore, the example is only meaningful if the **caller context has been authenticated and controlled by a trusted layer**, not `request.getParameter("role")`. It does **not** replace a sandbox for untrusted plugins.

If a service also reads files or makes network calls, it must continue relying on **OS/container permissions** to enforce least privilege at the process level. For example, the process account only has read access to the allowed report directory, no write access to the configuration directory, no unnecessary host filesystem mounts, and no unnecessary network egress.

## 7. JAAS and `Subject`: Migrating APIs That Still Have Meaning

Some applications use **JAAS** to associate a `Subject` (containing principals and credentials) with an execution region. Starting in JDK 24, the two representative APIs to use are:

- **`Subject.callAs(subject, action)`**: binds `subject` as the current identity **within the dynamic extent** of the action.
- **`Subject.current()`**: retrieves the subject currently bound to that execution region.

Legacy APIs tied to `AccessControlContext` are deprecated for removal or have changed behavior: `Subject.getSubject(AccessControlContext)` **always throws `UnsupportedOperationException`**, while `Subject.doAs`/`doAsPrivileged` execute the action and bind the subject but **do not elevate Security Manager permissions**. Use `callAs/current` in new code as these are the Oracle-recommended replacements.

### 7.1. Java 24 example using `callAs/current`

Create file `SubjectContext24.java`:

```java
import java.security.Principal;
import javax.security.auth.Subject;

public class SubjectContext24 {
    record NamedPrincipal(String value) implements Principal {
        @Override
        public String getName() {
            return value;
        }
    }

    static String currentName() {
        Subject current = Subject.current();
        if (current == null) {
            return "none";
        }
        return current.getPrincipals(NamedPrincipal.class).stream()
                .findFirst()
                .map(NamedPrincipal::getName)
                .orElse("none");
    }

    public static void main(String[] args) {
        Subject authenticated = new Subject();
        authenticated.getPrincipals().add(new NamedPrincipal("alice"));
        authenticated.setReadOnly();

        System.out.println("outside=" + currentName());
        String inside = Subject.callAs(authenticated,
                SubjectContext24::currentName);
        System.out.println("inside=" + inside);
        System.out.println("after=" + currentName());
    }
}
```

Compile and run on **JDK 24+**, **without `--enable-preview`**:

```bash
javac --release 24 SubjectContext24.java
java SubjectContext24
```

Output:

```text
outside=none
inside=alice
after=none
```

**Important:** `Subject.callAs` only **attaches a context**; it **does not prove the `alice` identity was authenticated**, does not grant OS filesystem permissions, and **does not create a sandbox**. When real authentication is established via JAAS or an identity provider, only principals from trusted sources should be used for business decisions.

Propagating `Subject` to subtasks when using **Structured Concurrency** follows structured inheritance rules; that is a separate API whose preview status depends on the JDK. Do **not** assume every `ExecutorService`/`CompletableFuture` automatically inherits identity. When using async execution, explicitly design scope/lifetime and propagation.

Sources: [Oracle JDK 24 — Migrating from Subject.getSubject and Subject.doAs](https://docs.oracle.com/en/java/javase/24/security/java-authentication-and-authorization-service-jaas-reference-guide.html), [Javadoc Subject JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/security/auth/Subject.html), [Javadoc Subject JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/javax/security/auth/Subject.html).

## 8. If You Truly Need to Sandbox Untrusted Code, Change the Architecture

A JVM process cannot be protected simply by calling `System.setSecurityManager` or editing `java.policy`. When you must run **potentially malicious third-party plugins/scripts/code**, you need an **isolation boundary outside the same JVM**.

```mermaid
flowchart LR
    A[Trusted API / application] -->|Authenticated IPC + resource limits| B[Separate worker process]
    B --> C[Low-privilege OS user + filesystem restrictions]
    B --> D[Network egress policy]
    B --> E[Container/VM + syscall sandbox]
    B --> F[CPU, RAM, execution time quotas]
```

| Requirement | Currently meaningful tool/mechanism | Limits to understand |
| --- | --- | --- |
| Prevent plugin from reading secret files/host filesystem | **Process identity/permissions**, filesystem isolation, container mounts, SELinux/AppArmor where appropriate | Do not run both service and plugin with the same high privileges and expect Java APIs to block access |
| Restrict network egress | OS firewall, container/Kubernetes network policies, egress proxy | Must check DNS, metadata endpoints, and network exceptions |
| Prevent dangerous actions from untrusted code | Separate process, OS/VM sandbox, seccomp syscall policy, resource limits | A container without strict isolation config is **not automatically** a strong enough security boundary |
| Limit CPU/RAM/processes | cgroups/quotas, worker timeouts, and supervisor | Do not rely on Security Manager to control resource exhaustion |
| Authorize users/tenants in the application | AuthN/AuthZ service, explicit authorization at entry points, audit | Do not allow clients to forge identity context/trusted roles |
| Restrict reflection into JDK internals | JPMS strong encapsulation, restrict `--add-opens`/`--add-exports` | Does **not** replace a sandbox if code has native/OS privileges |
| Control JNI/FFM restricted operations | `--enable-native-access` and `--illegal-native-access` per JEP 472 | Only controls **restricted native operations**, not a replacement for all `Permission`s |
| Block a specific API in **trusted code** for testing | Static analysis, code rewriting, instrumented agent | Does not guarantee safety against arbitrary code with rights to manipulate the same process |

**Sensible design order:** Classify the **threat model** (regular users, third-party code, buggy libraries, attackers with RCE) → place **trust boundaries** → grant least privilege per process → test policies → guard business APIs and data. No single Java API completely replaces the Security Manager.

### 8.1. Plugin system example

A platform allowing customers to upload untrusted plugins can:

1. Verify artifact signatures and provenance, **but do not assume a signature makes a plugin safe**.
2. Run the plugin in a **separate worker/container/VM** using an unprivileged user.
3. Mount only the necessary data (read-only if possible), and do not expose service credentials to the worker.
4. Restrict network/CPU/memory, timeouts, and appropriate syscall policies.
5. Communicate via **authenticated IPC with message schemas and validation**, without passing high-privilege Java objects directly.
6. Collect audit logs, roll back, and destroy the worker after each use if strong isolation is required.

Do not call it a sandbox merely because you use a **custom `ClassLoader`**: class loaders solve class loading and namespace separation; starting in JDK 24, they do **not** restrict OS resource access of executed code.

## 9. Secondary Impacts Easily Overlooked

### 9.1. RMI Remote Code Downloading removed

JEP 486 removes the **default RMI remote code downloading mechanism**, which depended on the Security Manager to be enabled. If a system previously expected to receive classes from a codebase URL supplied by a remote endpoint, that flow **no longer works as before** on JDK 24+.

Writing a custom `RMIClassLoaderSpi` to download arbitrary code from the network and run it in the same unsandboxed JVM is **not** recommended. Oracle documents custom SPI capabilities, but doing so requires its own **threat model, code source authentication, and process isolation**. Java RMI using pre-packaged/locally loaded classes and serialization is a separate topic; do not conclude that “all of RMI was deleted.”

### 9.2. APIs mentioning `SecurityException` in Javadoc

Many JDK APIs previously documented that they would throw `SecurityException` **if a Security Manager is present and permission is denied**. Starting in Java 24, that Security Manager condition no longer happens. However:

- **OS access denial** can still cause I/O to throw `IOException`/`AccessDeniedException` or another exception depending on the API.
- **Frameworks** may throw `SecurityException` themselves to represent business/policy errors.
- **Restricted JNI/FFM** operations on newer JDKs are governed by separate native-access mechanisms.

**Do not write tests asserting “`Files.readString` always throws `SecurityException` unless granted by `java.policy`”**: that test is obsolete. Proper tests should verify **OS file permissions** or permissions from the authentication/authorization layer.

### 9.3. Do not reuse legacy policy debugging tools

The `java.security.debug=access` and `java.security.debug=policy` options have been removed; properties such as `policy.url.n`, `policy.provider`, and `java.security.policy` no longer assist with sandbox testing. `java.security.Policy` remains a class in JDK 27, but is no longer wired to an enforcing policy manager.

To verify new policies, use **OS audit logs, container security tooling, IAM logs**, network policies, observability, and application authorization tests. Do not try to re-enable debug output from the legacy system.

## 10. Detecting Security Manager Dependencies Before Upgrading JDKs

### 10.1. Scanning code and artifacts

On current JDKs, `jdeprscan` helps detect Java SE APIs marked **deprecated for removal** in **JARs/compiled classes**:

```bash
# Using the installed JDK toolchain, in a project with artifact app.jar.
jdeprscan --for-removal app.jar

# Add the full class path if jdeprscan reports missing dependencies.
jdeprscan --for-removal --class-path "lib/*" app.jar
```

On Windows, multiple class path entries are joined with `;`; on Unix with `:`. When using wildcards/paths, check `jdeprscan --help` for your target JDK. The tool only scans references in bytecode to deprecated Java SE APIs; it does **not** catch every call via reflection, native code, system configuration, or dynamically loaded plugins.

In source code, search for indicators such as:

```text
SecurityManager
System.setSecurityManager(
System.getSecurityManager(
AccessController.doPrivileged(
AccessController.checkPermission(
AccessControlContext
Policy.setPolicy(
Policy.getPolicy(
java.security.policy
java.security.manager
Subject.getSubject(
Subject.doAs(
java.rmi.server.codebase
```

These strings are **investigation leads**, not proof that every match will fail. For example, a library that only calls `System.getSecurityManager()` and skips when `null` may still run, though it should be updated not to rely on an API slated for removal. A library that unconditionally calls `AccessController.checkPermission` will likely break immediately on JDK 24.

Recompile source with removal warnings (when possible):

```bash
javac -Xlint:removal --release 24 YourJavaFile.java
```

`YourJavaFile.java` is a placeholder. This compile step only finds source dependencies; use `jdeprscan` for third-party JARs without source and check vendor documentation.

### 10.2. Reviewing dependencies and startup config

An inventory checklist:

| Surface | What to look for | Failure signs |
| --- | --- | --- |
| JVM startup args | `-Djava.security.manager`, `-Djava.security.policy` | JVM **fails to start** or policy is **ignored** |
| Test runners/build tools | Security manager tests, `@RunWith`/harness setting a custom SM | `UnsupportedOperationException` during startup/tests |
| Application servers/legacy plugins | Sandboxing, `checkPermission`, and custom `Policy` | Code fails open, fails closed, or is unprotected |
| JAAS integrations | `Subject.getSubject`, `doAs`, `doAsPrivileged` | Deprecated/unsupported APIs; replace with `current/callAs` |
| RMI | Remote codebase downloading | Default remote code download no longer exists |
| Container/OS | Running process as root, secret mounts, overly broad egress | No Java-level safety net left; must tighten rights |
| Pre-compiled dependencies | `jdeprscan`, transitive APIs, reflection | Compiling cleanly does not mean runtime behaves right |

### 10.3. Testing against an explicit matrix

1. **Startup:** no Security Manager enable flags; service passes health checks normally.
2. **Positive business authorization:** valid users can access resources matching their tenant/permissions.
3. **Negative business authorization:** unauthorized users, cross-tenant requests, expired tokens, and forged payloads are rejected.
4. **OS permissions:** process cannot read/write files outside granted mounts/ACLs; cannot reach blocked metadata/network endpoints.
5. **External code:** process-isolated plugin sandbox cannot read secrets or call APIs outside the allowlist.
6. **Legacy exceptions:** all code using `AccessController.checkPermission` or `Subject.getSubject` is updated and does not silently swallow exceptions.
7. **Observability:** deny decisions are logged/audited at the proper layer without relying on `java.security.debug=policy`.

**Do not simply assert `System.getSecurityManager() == null` and conclude migration is complete.** What must be proven is that **the new protection policy works** under realistic negative tests.

## 11. Distinguishing JEP 486 from Other Java 24 Security Changes

Java 24 includes several parallel security/runtime improvements. They do **not** replace the role the Security Manager once had:

| Mechanism | Primary goal | What it is not |
| --- | --- | --- |
| **JEP 486 — Security Manager disabled** | Remove the legacy Java-level sandbox mechanism | An automatic mechanism protecting plugins inside the JVM |
| **JEP 472 — Native access warnings/control** | Control restricted JNI/FFM operations per module; `--enable-native-access` | A policy file for all file/network/process operations |
| **JPMS / strong encapsulation** | Restrict access to module packages and deep reflection | Blocking all resource access of a module |
| **JEP 484 — Class-File API** | Read/write/transform class files via a standard API | A security boundary preventing arbitrary code from harming the process |
| **JEP 496/497 — ML-KEM / ML-DSA** | Standard-algorithm post-quantum key encapsulation and signatures | Automatically authenticating/restricting all Java code in a process |
| **OS/container isolation** | Restrict process privileges on the host, file/network/syscalls/resources | Fine-grained business authorization inside Java methods |

**Note:** Using `javaagent`/instrumentation (even using the Class-File API to rewrite `System.exit` calls) is an **interception/test tooling** strategy for controlled code, **not** a trusted sandbox against malicious code capable of running native code/reflection or modifying its own environment.

## 12. Common Troubleshooting Table

| Symptom | Possible cause | Current remediation |
| --- | --- | --- |
| `Error occurred during initialization of VM` with `Enabling a Security Manager is not supported` | Launcher still passes `-Djava.security.manager=allow/default/custom` | Remove the JVM flag in the configuration source; do **not** try to enable via policy |
| `UnsupportedOperationException: Setting a Security Manager is not supported` | Calling `System.setSecurityManager` in app/harness | Upgrade dependency or remove custom SM; replace policy with OS isolation/app authorization |
| `System.getSecurityManager() == null` | **Mandatory** behavior since JDK 24 | Remove legacy branch; do not treat `null` as sandbox confirmation |
| `AccessControlException` despite a previous policy grant | Calling `AccessController.checkPermission`/`SecurityManager.checkPermission` | Refactor to explicit authorization; do not use `AllPermission` to solve |
| `Policy.setPolicy` throws `UnsupportedOperationException` | Policy API can no longer be installed | Change policy model; do not try attaching a provider/`java.policy` |
| Code with `doPrivileged` runs without restricting permissions | API simply executes the action directly | Remove legacy wrapper if safe; review security assumptions |
| `Subject.getSubject` throws `UnsupportedOperationException` | API tied to `AccessControlContext` no longer works | Use `Subject.current` / `Subject.callAs` |
| Plugin can still access unwanted network/files | Previously relied on Security Manager to block | Move plugin into least-privilege process/container; test real denials |
| RMI does not load remote classes as before | Default Remote Code Downloading was removed | Package local classes or design an isolated protocol/plugin safely |
| `jdeprscan` misses API in a plugin, yet runtime fails | Configuration/reflection/dynamic loading not scanned | Combine inventory, source/config search, and integration tests |
| App file reads are denied by OS | File ownership/ACL/container mount/SELinux | Investigate **OS permissions**, do not edit `java.policy` |
| JDK 27 still has `SecurityManager` class so team thinks it can be enabled | Deprecated API remains in JDK but **feature is disabled** | Distinguish **API presence** from **active feature**; prepare for future removal |

## 13. Migration and Release Roadmap

### Phase 1 — Identify the right threat model

What was the Security Manager used for in the legacy system? There are three very different cases:

1. **Sandboxing plugins/untrusted code** → requires **real process/OS/VM isolation**.
2. **Restricting user/tenant operations** → requires **business authorization** and authenticated identity.
3. **Intercepting/monitoring Java APIs** → requires code restructuring, static analysis, or managed instrumentation; do **not** treat it as a sandbox.

Do not deploy a single “replacement” for all three needs.

### Phase 2 — Migrate dependencies and configuration

1. Remove JVM startup properties that enable the Security Manager.
2. Remove assumptions that `java.policy`/`Policy` still enforces rules.
3. Categorize `SecurityManager`, `AccessController`, `AccessControlContext`, `Permission`, and `Subject.getSubject` across source/JARs.
4. Use `Subject.callAs/current` for preserving **identity context**, and explicit authorization for business permissions.
5. Evaluate legacy frameworks/test libraries and upgrade to versions **supporting modern JDKs**; do not bypass exceptions or skip tests.

### Phase 3 — Establish real boundaries and verify

1. Run the app as an unprivileged **OS user**, granting minimal file/storage permissions.
2. Audit container/VM isolation, restrict host mounts, egress, capabilities, and resource quotas.
3. Verify secrets and credentials exist only in processes that truly need them.
4. Run negative tests against files/networks/tenants the application must **not** access.
5. Monitor audits/denials and compare performance and compatibility on the exact JDK/vendor.
6. Canary deployment with rollback plans for both the application and **operational policies**.

### Phase 4 — Prepare for API removal in a future release

`SecurityManager`, `AccessController`, `Policy`, and related classes remain present in JDK 27 as `deprecated for removal`. Therefore, prioritize eliminating **source dependencies** rather than merely keeping old code compilable. Run `jdeprscan --for-removal` in CI and monitor target JDK release notes without inventing an unconfirmed API removal date.

## 14. Quick Checklist for Java 24 and Newer Releases

1. **Verify the exact JDK:** `java --version`; starting in JDK 24, the Security Manager is **permanently disabled**.
2. **Do not enable via flags:** remove `-Djava.security.manager`, `allow`, `default`, and custom classnames from launchers.
3. **Do not use policy files:** `java.security.policy`/`java.policy` do not protect processes; distinguish them from active `java.security` settings.
4. **Do not trust legacy APIs:** `getSecurityManager()` is always `null`, `setSecurityManager` throws UOE, `doPrivileged` does not elevate privileges, `checkPermission` always denies.
5. **Prevent silent failures:** review `if (sm != null)` branches since they can fail open; review direct `checkPermission` calls since they can fail closed.
6. **Use `jdeprscan --for-removal`** and search for legacy configuration in source/JARs/containers/test runners.
7. **Migrate identity context:** use `Subject.current/callAs` (JDK 24+) for identity context; do **not** treat `Subject` as a sandbox.
8. **Design explicit authorization:** roles/tenants/permissions verified by trusted sources, checked at service boundaries, with negative tests.
9. **Protect untrusted code with OS/process isolation:** unprivileged users, mount/egress/CPU/RAM policies, containers/VMs where needed.
10. **Preserve other security layers:** JCA/JSSE/TLS, module encapsulation, native access policies, and signing are not replaced by JEP 486.
11. **Test less-traveled paths:** plugins, RMI remote code dependencies, startup/shutdown, subject propagation, and third-party libraries.
12. **Track newer JDKs:** APIs are deprecated for removal in JDK 27; do not predict removal milestones without official release notes.

## 15. Official and Currently Applicable Sources

1. [OpenJDK — JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486): decision and scope of changes as of **JDK 24**.
2. [Oracle Java 24 Security Developer's Guide — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html): full tables for `System`, `AccessController`, `Policy`, `ProtectionDomain`, `Subject`; startup errors, properties, and migration roadmap.
3. [Oracle JDK 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html): verification that **the feature remains disabled** on current JDKs.
4. [Oracle JDK 24 Migration Guide — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): confirms JEP 486 as a breaking change to the legacy security mechanism.
5. [OpenJDK — JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411): **historical context** for the deprecation decision in JDK 17, **not to be used as instructions to enable a current sandbox**.
6. [Oracle JDK 24 — `jdeprscan` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeprscan.html) and [Running jdeprscan](https://docs.oracle.com/en/java/javase/24/core/running-jdeprscan.html): finding references to `deprecated for removal` APIs in artifacts.
7. [Oracle JDK 24 — JAAS Guide](https://docs.oracle.com/en/java/javase/24/security/java-authentication-and-authorization-service-jaas-reference-guide.html) and [Javadoc `Subject`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/security/auth/Subject.html): migrating `getSubject/doAs` to `current/callAs` for identity context.
8. [Oracle JDK 27 — `SecurityManager` Javadoc](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/SecurityManager.html) and [Deprecated API List](https://docs.oracle.com/en/java/javase/27/docs/api/deprecated-list.html): class/APIs still appear as `forRemoval`, not security enforcement.
9. [Inside Java — JDK 24 Security Enhancements](https://inside.java/2025/04/08/jdk24-security-enhancements/): explains JEP 486 and independent Java 24 security features.
10. [OpenJDK — JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472): native access control mechanism **distinct** from Security Manager, used within its proper scope.