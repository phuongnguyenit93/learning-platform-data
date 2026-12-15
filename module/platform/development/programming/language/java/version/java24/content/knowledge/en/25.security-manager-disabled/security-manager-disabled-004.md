# Impact on AccessController, Policy Files, and Permission-Checking Code

> **Status as of 29/11/2026:** [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486) **permanently disabled the Security Manager as of JDK 24**. This status continues on **JDK 25 LTS, 26, and 27**. This is an **official platform change**, not a preview feature, and **there is no flag to turn the Security Manager back on**. Legacy APIs such as `java.security.AccessController`, `Policy`, and `SecurityManager` still remain in JDK 27 as **deprecated for removal**; new protection features should not be built on them. This lesson focuses on **analyzing legacy permission-dependent code and migrating to mechanisms that still apply today**, rather than restoring the discontinued `java.policy` model.

## 1. Why Is Disabling the Security Manager a Security-Design Change?

In the legacy Java model, an application could install a `SecurityManager` so the JVM would check a `Permission` before certain operations such as file access, sockets, reflection, or `System.exit`. Permissions were computed from the code's `ProtectionDomain`, policy files, the call stack, and `AccessController` mechanisms.

That model **no longer operates** starting in JDK 24. The consequences go beyond a few APIs producing compiler warnings:

- **Applications cannot activate the Security Manager**, whether by passing a launcher option or calling `System.setSecurityManager`.
- **Automatic JDK permission checks based on the Security Manager no longer block resources**. File/network APIs that previously checked a `Permission` only when a Security Manager was present now proceed without performing that check.
- **Several APIs still exist but have changed behavioral contracts**: `doPrivileged` merely runs the action; `AccessController.checkPermission` always throws an exception; `Policy.setPolicy` always throws an exception.
- **Policy files no longer take effect**, including the `java.security.policy` property and the legacy `$JAVA_HOME/conf/security/java.policy` file.
- **Business-protection code relying solely on the Security Manager loses its control layer**, while code explicitly calling `checkPermission` in the legacy way may **reject every request**.

This does not mean “Java has no security left”: Java still has type safety, TLS, JCA/JCE, API boundary checks, module encapsulation, and other active security mechanisms. However, **the Security Manager is no longer a sandbox for untrusted Java code**; you must move to **process/container/OS** boundaries and explicit **authorization** checks in application logic.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **JDK 17 (deprecated for removal)**, **JDK 24 (permanently disabled)**, and newer JDKs maintaining this status.
2. Accurately predict the behavior of `System.getSecurityManager`, `setSecurityManager`, `AccessController.doPrivileged`, `checkPermission`, `Policy.getPolicy`, and `Policy.setPolicy`.
3. Identify launcher options and `java.policy` files that **no longer protect resources**.
4. Separate **compatibility code that can keep running** from **fail-fast**, **fail-closed**, or **fail-open** code when upgrading JDKs.
5. Write effective application permission checks without relying on `Permission` or call-stack privileges.
6. Migrate **JAAS Subject** to `Subject.current` / `Subject.callAs` when identity propagation is needed, and distinguish identity from authorization.
7. Evaluate sandbox alternatives, run dependency searches, negative tests, and a safe upgrade plan.

## 2. Version Milestones: “Deprecated” Differs from “Disabled”

| JDK Version | Security Manager Status | Impact on Code |
|---|---|---|
| **JDK 8–16** | Historical Security Manager mechanism still supported. | Meaningful only when studying legacy systems; **not** a currently recommended architecture. |
| **JDK 17–23** | [JEP 411](https://openjdk.org/jeps/411): APIs **deprecated for removal**, with some enabling modes still available depending on version and config. | Useful as a **legacy reference environment** when auditing migration; not recommended for new development. |
| **JDK 24** | **JEP 486: permanently disabled**. | Enabling Security Manager at launch **fails**, installing at runtime **fails**, JVM `Permission` policies have no effect. |
| **JDK 25 LTS** | Remains **permanently disabled**. | Reasonable baseline for rewriting authorization/security architecture and testing on a supported release. |
| **JDK 26 / 27** | Remains **permanently disabled**; legacy APIs still exist but are **slated for removal in a future release**. | Do not introduce new dependencies; avoid assuming these classes/methods will remain long-term. |

**Do not call JEP 486 a preview feature** just because the Java 24 module also covers preview JEPs such as Structured Concurrency at that time. JEP 486 changed runtime behavior directly in release 24 and **there is no `--enable-preview` to reverse it**.

## 3. Historical Permission Model and What Was Lost

Conceptual diagram:

```text
Before JDK 24 (when the Security Manager was actually enabled):

  Untrusted plugin
       |
       v
   Files.readString(path)
       |
       v
   SecurityManager/checkPermission
       |
       +--> CodeSource / ProtectionDomain / call stack
       |          |
       |       Policy grants
       |          |
       +--> Allowed or SecurityException

JDK 24+:

  Plugin code
       |
       v
   Files.readString(path)
       |
       +--> OS/filesystem permissions, API checks
       |
       +--> NO Security Manager check via java.policy
```

**Two distinct conclusions to avoid confusing:**

1. `Files.readString` can still throw `AccessDeniedException` if the **operating system** does not allow the process to open the file. Disabling the Security Manager **does not grant extra OS permissions** to the process.
2. `AccessController.checkPermission(new FilePermission(...))` **always denies**, even if `Files.readString` directly can read the file under OS permissions. That is **the degraded behavior of a legacy API**, not evidence that Java is enforcing a data-protection policy.

Therefore, keeping `AccessController.checkPermission` as “an additional verification layer” does **not** produce a functioning policy checker. It must be **replaced with an authorization rule controlled by the application**.

## 4. Behavior Matrix of Legacy APIs on JDK 24–27

Per the Oracle Security Developer's Guide, the API groups changed as follows:

| API | Behavior on JDK 24+ | Migration consequence |
|---|---|---|
| `System.getSecurityManager()` | **Always `null`**. | `if (sm != null) ...` becomes a **never-executed** branch. |
| `System.setSecurityManager(...)` | **Always `UnsupportedOperationException`**, even when passing `null`. | Frameworks/sandboxes attempting to install an SM fail at startup or configuration time. |
| `AccessController.doPrivileged(PrivilegedAction)` | Runs the action **immediately**, with no privilege elevation/change. | May be kept temporarily for compatibility, but the wrapper **neither protects nor elevates privileges**. |
| `AccessController.doPrivileged(PrivilegedExceptionAction)` | Runs the action immediately; per contract still **wraps checked exceptions** in `PrivilegedActionException`. | Remove the wrapper when possible, adjusting checked-exception handling. |
| `doPrivilegedWithCombiner(...)` | Runs the action directly; SM privilege-combiner semantics are gone. | Do not rely on `DomainCombiner` to establish a permission boundary. |
| `AccessController.checkPermission(Permission)` | **Always `AccessControlException`**. | Manual permission checks using this API **reject every request**. |
| `AccessController.getContext()` | Returns an `AccessControlContext` that **grants no permissions**. | No longer a useful permission context for authorization. |
| `AccessControlContext.checkPermission(...)` | **Always `SecurityException`**. | Checking custom contexts cannot reproduce the historical sandbox. |
| `new SecurityManager().checkPermission(...)` and `check*` | **Always `SecurityException`**; some specific subtypes like `AccessControlException`. | Cannot build a trick to “manually instantiate SM and call check.” |
| `Policy.getPolicy()` | Returns a policy that **grants no permissions**. | Does not reflect actual OS/JVM permissions. |
| `Policy.getPolicy().implies(domain, perm)` | **Always `false`**. | Returning `false` does **not** mean file/network operations are blocked by the JVM. |
| `Policy.getPolicy().getPermissions(domain)` | Returns an **empty, read-only `PermissionCollection`**. | No longer a live application permission database. |
| `Policy.setPolicy(policy)` | **Always `UnsupportedOperationException`**. | Cannot install a policy engine into the JVM using this API. |
| `Permission.checkGuard(...)` | **Always `SecurityException`**. | Legacy `GuardedObject`/Permission patterns may break. |
| `ProtectionDomain` and dynamic policy | Current policy grants **no permissions**. | Do not use `ProtectionDomain.implies` as a business permission check. |

**Important distinction regarding `ProtectionDomain`:** a `ProtectionDomain` **manually constructed with a static `PermissionCollection`** can still retain those static permissions per its class contract, but **no Security Manager automatically uses them to block I/O**. For classes defined by default loaders without static permissions, `getPermissions()` may be `null`; do **not** claim every `ProtectionDomain.getPermissions()` is always null.

### Do not use the table as a “new authorization policy”

These methods still appear in JDK 25/27 documentation primarily for **temporary source/binary compatibility**. Oracle marks them **deprecated for removal** and explicitly states **there is no equivalent replacement API for the Security Manager**. This lesson's guidance is to identify/migrate away from them, **not to use them in new code**.

## 5. Diagnostic Example: Which APIs Run, Which Always Deny?

The following snippet is solely for **verifying compatibility behavior on JDK 25+**. It is **not a recommended security design**, and `AccessController`/`Policy` calls should not be copied into new projects.

Create **`SecurityManagerCompatibilityProbe.java`**:

```java
import java.io.FilePermission;
import java.security.AccessControlException;
import java.security.AccessController;
import java.security.Policy;
import java.security.PrivilegedAction;

@SuppressWarnings("removal") // Only for legacy API analysis example.
public final class SecurityManagerCompatibilityProbe {
    public static void main(String[] args) {
        System.out.println("SecurityManager present: "
                + (System.getSecurityManager() != null));

        // Still executes the action, but with NO privilege elevation.
        String result = AccessController.doPrivileged(
                (PrivilegedAction<String>) () -> "action executed");
        System.out.println("doPrivileged: " + result);

        var permission = new FilePermission("demo.txt", "read");
        try {
            AccessController.checkPermission(permission);
            throw new AssertionError("checkPermission unexpectedly passed");
        } catch (AccessControlException expected) {
            System.out.println("AccessController.checkPermission: DENIED");
        }

        // The default JDK 24+ Policy grants NO Permissions.
        Policy policy = Policy.getPolicy();
        boolean implied = policy.implies(
                SecurityManagerCompatibilityProbe.class
                        .getProtectionDomain(),
                permission);
        System.out.println("Policy implies FilePermission: " + implied);

        try {
            Policy.setPolicy(policy);
            throw new AssertionError("setPolicy unexpectedly passed");
        } catch (UnsupportedOperationException expected) {
            System.out.println("Policy.setPolicy: UNSUPPORTED");
        }

        try {
            System.setSecurityManager(null);
            throw new AssertionError("setSecurityManager unexpectedly passed");
        } catch (UnsupportedOperationException expected) {
            System.out.println("System.setSecurityManager: UNSUPPORTED");
        }
    }
}
```

**Bash (Linux/macOS):**

```bash
java -version
javac --release 25 SecurityManagerCompatibilityProbe.java
java SecurityManagerCompatibilityProbe
```

**PowerShell (Windows):**

```powershell
java -version
javac --release 25 SecurityManagerCompatibilityProbe.java
java SecurityManagerCompatibilityProbe
```

Expected output:

```text
SecurityManager present: false
doPrivileged: action executed
AccessController.checkPermission: DENIED
Policy implies FilePermission: false
Policy.setPolicy: UNSUPPORTED
System.setSecurityManager: UNSUPPORTED
```

### Correct interpretation

`doPrivileged` returns `"action executed"` because it **runs the lambda**; no “privilege elevation” occurs. `AccessController.checkPermission` denies because of its degraded API contract, **not** because `demo.txt` lacks OS permissions or a policy file is blocking it. `Policy.getPolicy().implies(...)` always being `false` does **not** predict whether `Files.readString(Path.of("demo.txt"))` can read the file.

`@SuppressWarnings("removal")` only prevents the **legacy-study example** from emitting compiler warnings. It **does not** make the APIs safe, does not restore the Security Manager, and should not be used to hide deprecation warnings across an entire codebase.

**Do not run this example on JDK 21 expecting the same output**: it demonstrates the **changed behavior of JDK 24+**, and `--release 25` requires a JDK 25 or newer compiler.

## 6. `AccessController.doPrivileged`: Compatibility Does Not Mean Remaining Privileges

Previously, `AccessController.doPrivileged` was used to limit the scope of call-stack permission checks. For instance, a library might wrap a file-access operation:

```java
// Legacy pattern to detect during code review; DO NOT use as new design.
String value = AccessController.doPrivileged(
        (PrivilegedAction<String>) () -> computeValue());
```

In JDK 24–27:

- The action **is still invoked**, and its return value **is still returned**.
- Unchecked exceptions from the action **still propagate** normally.
- Context/permission parameters or `DomainCombiner` **do not establish the prior permission model**.
- There is no active Security Manager for this operation to alter resource rights.
- This is a **deprecated-for-removal API**; if a library merely needs to invoke a callback, **remove the wrapper** when possible.

The current code equivalent to the example above may simply be:

```java
String value = computeValue();
```

`computeValue()` is an illustrative application function. When removing `doPrivileged`, review **exception handling**, especially the overload taking `PrivilegedExceptionAction`, whose contract wraps checked exceptions in `PrivilegedActionException`. Switching to a direct call to `Callable.call()` or a business method may require adjusting `throws`/`catch` so errors are neither swallowed nor given altered error codes.

### Do not treat `doPrivileged` as an authorization check

If code looks like:

```java
// Does NOT check whether the user has "delete-report" permission.
AccessController.doPrivileged(
        (PrivilegedAction<Void>) () -> {
            deleteReport();
            return null;
        });
```

then there is **no user authentication or authorization** here. `deleteReport()` still runs under the process's OS permissions unless **the application checks authorization itself**. Proper migration identifies **who is requesting**, **which resource**, **what action**, and **which allow/deny rule**; do not replace `doPrivileged` with another wrapper lacking checks.

## 7. `AccessController.checkPermission`: The Fail-Closed Trap

**This is a different impact from `doPrivileged`.** Oracle confirms `AccessController.checkPermission(...)` **always throws `AccessControlException`** starting in JDK 24.

Legacy code example:

```java
// Invalid pattern when used on JDK 24+:
void requireFileAccess(Path file) {
    AccessController.checkPermission(
            new FilePermission(file.toString(), "read"));
}
```

Calling `requireFileAccess` in new code will always throw an exception, even when the file is readable by OS permissions and even when the requester is an administrator. A system using it as a guard on an API endpoint may **reject every request**.

**Do not “fix” this by catching `AccessControlException` and skipping the check altogether**, as that can accidentally convert fail-closed into **fail-open**. Understand the original intent:

| Purpose of legacy check | Applicable replacement approach |
|---|---|
| Check whether a user may read a report | **Application-layer authorization** (RBAC/ABAC, resource ownership, tenant isolation) directly at the service/data access boundary. |
| Restrict plugin code to a specific directory | **Process/container filesystem isolation**, separate user, mount only permitted directories, avoid running untrusted code in the same privileged process. |
| Restrict network access to specific hosts/ports | **Network policies/firewalls/egress controls** at OS/container/VPC level, plus destination validation in the application. |
| Prevent `System.exit` from a plugin | **Process isolation** or plugin API design that grants no process-control capability; agent interception suits some cases, not a replacement for a strong sandbox. |
| “Simulate” permissions via `Policy.getPolicy().implies` | Replace with an **application policy engine** or real authentication/resource permission checks. |

**Safety note:** `Files.isReadable(path)` is **not** equivalent to authorization or a guarantee that a subsequent read will succeed. It reflects a point-in-time access check, suffers from races, and does not answer “is user A allowed to read tenant B's report?”. Business checks and resource protection must be designed at the proper boundary.

## 8. Policy Files: Legacy Configuration Present on the Command Line No Longer Protects

In previous systems, a `.policy` file typically had `grant` entries for `CodeSource`, `Principal`, or `Permission`:

```text
// HISTORICAL PATTERN ONLY, FOR IDENTIFICATION DURING MIGRATION
grant codeBase "file:/legacy/plugins/-" {
    permission java.io.FilePermission "/srv/data/reports/*", "read";
    permission java.net.SocketPermission "example.org:443", "connect";
};
```

**This is not a working configuration on JDK 24+**. The permission lines in it **are no longer read and enforced by the JVM via Security Manager**. If an application previously restricted a plugin to `/srv/data/reports` solely via this file, upgrading the JDK risks letting the plugin read additional files that the **OS process still has rights to**.

### Options to identify and remove in a controlled manner

| Legacy config | Status on JDK 24+ | Action |
|---|---|---|
| `-Djava.security.manager` or `-Djava.security.manager=default` | **Error during JVM initialization**. | Remove the option and build another isolation model; cannot simply flip a flag to re-enable. |
| `-Djava.security.manager=allow` | **Error during JVM initialization**; no longer means “allow installing SM later.” | Remove and check whether frameworks call `setSecurityManager`. |
| `-Djava.security.manager=com.example.CustomSM` | **Error during JVM initialization**. | Eliminate custom-SM-based sandbox architecture. |
| `-Djava.security.policy=/path/app.policy` | Property **unsupported**; no longer applies policy. | Replace `grant` rules with concrete OS/container/app authorization; do not equate app startup success with safety. |
| `-Djava.security.policy==/path/app.policy` | Legacy **policy-override pattern**, also no longer effective. | Do not use to construct current deny-lists/allow-lists. |
| `$JAVA_HOME/conf/security/java.policy` | **Removed from the JDK as of JDK 24**. | Do not edit, restore, or copy this file as a protection measure. |
| `policy.url.1`, `policy.provider`, `package.access` in Security Manager config | **Unsupported** security properties group. | Audit leftover config; do not confuse with valid JCA/JCE configuration. |
| `java.security.debug=access,policy` | SM-specific debug options have been removed. | Use audit/application logs and observability at the new enforcement layer. |

**Distinguish two similarly named files:** `$JAVA_HOME/conf/security/java.policy` was removed, whereas `$JAVA_HOME/conf/security/java.security` **still exists** and configures many **current security subsystems**, such as JCA providers and TLS/crypto properties. Do not delete or disable all of `java.security` by mistaking it for the Security Manager policy.

### Negative test with VM option

Run on JDK 25+ in a test environment (the command below **intentionally causes a JVM startup error**):

```bash
java -Djava.security.manager=allow -version
```

The output typically includes:

```text
Error occurred during initialization of VM
java.lang.Error: A command line option has attempted to allow or enable the
Security Manager. Enabling a Security Manager is not supported.
```

Do not attempt to turn this into “warning only.” **What must be fixed is the startup configuration**, not recompiling the Java program or adding `--add-opens`/`--enable-preview`.

## 9. Current Example: Authorization in the Service Instead of `Permission`

Suppose a service returns multi-tenant report content. The wrong approach is letting any caller invoke `readReport` and relying on `AccessController.checkPermission(new FilePermission(...))` to decide. On JDK 24+ it always denies; if you delete that line without a replacement rule, the service may allow reading the **wrong tenant**.

Instead, you need:

1. **Authentication** establishing a trusted caller (`principalId`, tenant, granted authorities).
2. **Authorization** deciding the **right action, right resource, right tenant**.
3. **Resource boundary** checking before emitting data or causing side effects.
4. **OS/container policy** continuing to protect the process even if application code has a bug.

### 9.1. Complete program without legacy APIs

Create file **`ReportAuthorizationDemo.java`**:

```java
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Set;

public final class ReportAuthorizationDemo {
    // In production, the context must be created by a trusted authentication layer.
    record AuthContext(
            String principalId, String tenantId, Set<String> authorities) {
        AuthContext {
            Objects.requireNonNull(principalId);
            Objects.requireNonNull(tenantId);
            authorities = Set.copyOf(
                    Objects.requireNonNull(authorities));
            if (principalId.isBlank() || tenantId.isBlank()) {
                throw new IllegalArgumentException("Missing identity");
            }
        }
    }

    record Report(String ownerTenant, String content) { }

    static final class ReportService {
        private final Map<String, Report> reports = Map.of(
                "r-100", new Report("tenant-a", "Revenue: 100"),
                "r-200", new Report("tenant-b", "Revenue: 200"));

        String read(AuthContext user, String reportId) {
            Objects.requireNonNull(user);
            Objects.requireNonNull(reportId);

            Report report = reports.get(reportId);
            if (report == null) {
                throw new NoSuchElementException("Unknown report");
            }

            boolean hasPermission =
                    user.authorities().contains("report:read");
            boolean belongsToTenant =
                    user.tenantId().equals(report.ownerTenant());

            if (!hasPermission || !belongsToTenant) {
                throw new SecurityException("Forbidden");
            }
            return report.content();
        }
    }

    public static void main(String[] args) {
        ReportService service = new ReportService();
        AuthContext alice = new AuthContext(
                "alice", "tenant-a", Set.of("report:read"));

        System.out.println(service.read(alice, "r-100"));
        try {
            service.read(alice, "r-200");
            throw new AssertionError("Cross-tenant read was allowed");
        } catch (SecurityException expected) {
            System.out.println("Cross-tenant access denied");
        }

        AuthContext guest = new AuthContext(
                "guest", "tenant-a", Set.of());
        try {
            service.read(guest, "r-100");
            throw new AssertionError("Unauthorized read was allowed");
        } catch (SecurityException expected) {
            System.out.println("Missing permission denied");
        }
    }
}
```

Run on **JDK 25 LTS or newer**:

**Bash (Linux/macOS):**

```bash
javac --release 25 ReportAuthorizationDemo.java
java ReportAuthorizationDemo
```

**PowerShell (Windows)** uses the same two commands.

Output:

```text
Revenue: 100
Cross-tenant access denied
Missing permission denied
```

**Why is this approach still valid without a Security Manager?** The decision to read the report lives **right inside the service**, using verified identity/tenant data and a **default-deny** principle. No `Policy`, `Permission`, `AccessControlContext`, or `AccessController` is needed.

### 9.2. Limitations of the example and additional steps for production

- **Do not trust a self-declared `AuthContext` from the request body/header.** In the example, `alice` and `guest` are constructed manually for illustration. Production must derive the context from a **signature- and claims-verified session/JWT, mTLS identity, IAM, or identity provider**; never let clients self-assign `"report:read"`.
- **Do not check tenant only after reading the data.** In a real database, push tenant/ownership constraints into the **query/repository boundary** and re-verify in the service where appropriate to avoid leaking data across branches.
- **Check both action and object.** `report:read` does not mean reading every report of every tenant; an ID is not a permission.
- **Do not use a static global mutable `currentUser`.** In multithreaded/virtual-thread servers, pass `AuthContext` explicitly or use an appropriate scoped context, remembering **context propagation does not automatically perform authorization**.
- **Controlled auditing:** log ID/tenant/action/decision and correlation ID, while avoiding logging tokens, passwords, or sensitive report contents.
- **When handling filesystem files:** map from a business resource ID to a file in a server-controlled directory, prevent path traversal/symlink races, and enforce OS permissions. Simply checking `Path.normalize().startsWith(base)` **does not by itself protect** against all symlink attacks.

### 9.3. Use explicit permissions; do not mimic `java.security.Permission`

In new code, business permissions can be represented with **enums, scopes, or application-specific permission strings**:

```java
enum Action {
    READ_REPORT,
    EXPORT_REPORT,
    DELETE_REPORT
}

boolean allowed = policyEngine.isAllowed(
        authenticatedIdentity, Action.READ_REPORT, report);
```

`policyEngine` and `authenticatedIdentity` are **illustrative abstractions** that must be implemented/defined in your system, not a built-in Java SE permission engine. The benefit is that evaluation rules are **transparent, testable**, and independent of disabled Security Manager APIs.

**Do not equate a service's `SecurityException` with the result of `AccessController.checkPermission`.** Both can carry a “denied” message, but the service exception is thrown **after the application itself evaluates a valid policy**, whereas the exception from `AccessController` is the outcome of a legacy API that always denies.

## 10. JAAS: `Subject.current` and `Subject.callAs` Replacing ACC Context

Some legacy code did not use the Security Manager as a sandbox, but used **`javax.security.auth.Subject`** to pass an **authenticated identity** across an execution segment.

Previously, a library might call:

```java
// Legacy, DO NOT use in new code:
Subject oldSubject = Subject.getSubject(
        AccessController.getContext());
```

**Starting in JDK 24, `Subject.getSubject(AccessControlContext)` always throws `UnsupportedOperationException`.** Thus, not every JAAS application can run unmodified even though `AccessController.doPrivileged` still runs. The two methods **`Subject.current()` and `Subject.callAs(subject, action)`** (available since JDK 18, and still applicable on JDK 25/27) replace retrieving/propagating a subject within a dynamic scope.

### 10.1. Runnable `Subject.callAs` example

Create **`SubjectContextDemo.java`**:

```java
import java.security.Principal;
import javax.security.auth.Subject;

public final class SubjectContextDemo {
    record UserPrincipal(String name) implements Principal {
        @Override
        public String getName() {
            return name;
        }
    }

    public static void main(String[] args) {
        Subject alice = new Subject();
        alice.getPrincipals().add(new UserPrincipal("alice"));
        alice.setReadOnly();

        System.out.println("Before: " + Subject.current());

        String name = Subject.callAs(alice, () -> {
            Subject current = Subject.current();
            if (current == null) {
                throw new IllegalStateException("Subject missing");
            }
            return current.getPrincipals(UserPrincipal.class)
                    .stream()
                    .findFirst()
                    .orElseThrow()
                    .getName();
        });

        System.out.println("Inside: " + name);
        System.out.println("Restored: "
                + (Subject.current() == null));
    }
}
```

Run:

```bash
javac --release 25 SubjectContextDemo.java
java SubjectContextDemo
```

Output:

```text
Before: null
Inside: alice
Restored: true
```

**Key contracts:**

- `callAs(subject, callable)` **binds the `Subject` for the scope of running the action**, then **restores the prior binding** even if the action throws.
- `Subject.current()` returns the current `Subject`, or `null` if none is bound.
- `Subject.callAs` **does not automatically check authorization**. It propagates identity context; business services must still evaluate permissions.
- If `Callable.call()` throws a checked/unchecked exception, `Subject.callAs` may **wrap it in `CompletionException`** per Javadoc. Test error paths and adjust `catch` clauses when replacing `doAs`.
- `Subject` holds principals/credentials; keep the data minimal, **limit lifetime**, and protect private credentials. Do not place an unauthenticated `Subject` into context and treat it as a trusted identity.

### 10.2. Legacy `doAs` code is not completely disabled

According to Oracle, `Subject.doAs(...)` and `doAsPrivileged(...)` **still run the action and bind the subject** as of JDK 24, even though the Security Manager “privileged” semantics are gone. These methods are **deprecated for removal**, so new or migrating code should use:

| Legacy approach | Current approach |
|---|---|
| `Subject.getSubject(AccessController.getContext())` | `Subject.current()` |
| `Subject.doAs(subject, action)` | `Subject.callAs(subject, callable)` |
| `Subject.doAsPrivileged(subject, action, acc)` | `Subject.callAs(subject, callable)` for **identity scoping**; there is no ACC-based privilege-restriction equivalent. |
| Checking `Subject` combined with `Permission` via policy/SM | **Application authorization checks** based on verified principals/claims. |

**Distinguish JAAS authentication from legacy authorization:** JAAS `LoginModule`, authentication flows, and `Subject` remain usable tools. However, **JAAS authorization depending on `SecurityManager`/policy is no longer supported**; having a `Subject` does not make Java block files/network by principal. Do not delete all of JAAS just because the Security Manager is gone, and do not keep the discontinued permission-based authorization model.

## 11. Running Untrusted Code: No Equivalent Java SE Replacement Sandbox

**JEP 486 does not introduce a new `Sandbox` API** to replace the Security Manager. According to the Oracle Migration Guide and Security Developer's Guide, if an application truly needs to run **plugins, scripts, partner code, or user-uploaded code** with restricted rights, move the trust boundary outside the same JVM process.

### Process-separation design

```text
                   TRUSTED SERVICE
          ┌────────────────────────────────┐
          │ Authentication / authorization │
          │ Validation / quota / audit     │
          │ Task selection & data scoping  │
          └─────────────┬──────────────────┘
                        │ Authenticated IPC/RPC contract
                        ▼
          ┌────────────────────────────────┐
          │ UNTRUSTED PLUGIN / WORKER      │
          │ Separate process, container/VM │
          │ Dedicated UID, resource limits │
          │ Minimal filesystem mounts      │
          │ Network egress policy          │
          └────────────────────────────────┘
```

Control layers that can be combined:

| Need | Current mechanism | Limits to remember |
|---|---|---|
| Restrict file reads/writes | **OS user/group**, ACLs, read-only filesystem, mount namespace, mount only permitted directories. | Root/container privileges can bypass barriers if misconfigured; test real process rights. |
| Restrict network egress | Firewall/ACLs, Kubernetes NetworkPolicy, egress proxy, cloud VPC security controls. | Network policy does not check authorization at the destination endpoint. |
| Limit CPU/RAM/processes | Cgroups, container resource limits, OS quotas, VM isolation. | Resource limits do not make untrusted code logically safe. |
| Reduce risky syscalls | Linux **seccomp**, AppArmor/SELinux, macOS App Sandbox, or equivalent OS mechanism. | Policies are OS-dependent; must evaluate compatibility with the JDK/native libraries. |
| Isolate multiple tenants/high risk | **VM/hypervisor** or stronger isolated service. | Higher deployment cost, but stronger boundary than JVM class loaders. |
| Authenticate business calls | OAuth/OIDC/JWT validation, mTLS, RBAC/ABAC, tenant/resource checks. | Effective only if every data access path goes through the checks. |

**Do not treat `ClassLoader`, JPMS exports/opens, or reflection flags as a sandbox for malicious code.** They aid code organization/encapsulation and help reduce unintended dependencies, but do not replace file/network enforcement at the process boundary.

### Things still in use that do not restore the Security Manager

- **`--enable-native-access`** manages access to certain JNI/FFM boundaries, **not** Java file/network `Permission`s, and does not create a sandbox.
- **`--add-opens` / `--add-exports`** affect module encapsulation, not a replacement for `java.policy`.
- **JDK Flight Recorder, logging, Java agents** help observe/conditionally intercept in certain instrumentation models, **not** becoming a new Security Manager.
- **JCA/JCE, TLS, key stores, signature validation** remain essential for data/transport security; they do not restrict untrusted bytecode in the same process.
- **Containers** provide isolation only when configured with proper OS controls (non-root, dropped capabilities, kernel isolation, resource quotas, mount/network policies); a **default container** is not an absolute security solution.

### When you need to block `System.exit` from a plugin

In the legacy Security Manager model, code could rely on `checkExit`. Starting in JDK 24, that check API no longer prevents code in the same process from calling `System.exit` via the SM mechanism.

If the plugin is **untrusted** code, the safer approach is running it in a separate **child process**: a plugin's `System.exit` terminates the **worker**, without bringing down the parent service. For trusted plugins where only accidental shutdown needs preventing, use plugin interface/lifecycle design, code review, error handling, and controlled instrumentation. Do **not** claim a javaagent can always block every process-termination technique.

## 12. Auditing Legacy Code and Dependencies Before Upgrading JDKs

### 12.1. Searching for affected locations

Search source code and build/deployment configs for these strings:

```text
System.getSecurityManager
System.setSecurityManager
SecurityManager
AccessController.doPrivileged
AccessController.checkPermission
AccessController.getContext
AccessControlContext
Policy.getPolicy
Policy.setPolicy
Permission.checkGuard
Subject.getSubject
Subject.doAs
java.security.manager
java.security.policy
java.policy
policy.url.
java.security.debug=access
```

**Do not automatically delete every match**. The same API might be a **harmless compatibility wrapper**, a **mandatory security check that must be rewritten**, or **a test simulating the legacy system**. Classify before editing.

If using Git or grep, you can search within the **target project repository being migrated**. This is an example command for learners to run in their own project, **not** a request to inspect files outside the assigned scope:

```bash
git grep -n -E 'AccessController|SecurityManager|Policy\.setPolicy|java\.security\.manager|java\.security\.policy'
```

On Windows PowerShell, if not using Git:

```powershell
Get-ChildItem -Recurse -File -Include *.java,*.xml,*.properties,*.gradle,*.yml,*.yaml,*.sh,*.ps1 |
    Select-String -Pattern 'AccessController','SecurityManager','Policy.setPolicy','java.security.manager','java.security.policy'
```

The PowerShell command may scan many files in a large project; scope the directory/search and respect sensitive information. For pre-compiled JAR dependencies, source searching is **not enough**; scan bytecode and run integration tests.

### 12.2. Using `jdeprscan` to find APIs deprecated for removal

The Oracle Migration Guide recommends using **`jdeprscan`** to list APIs slated for removal. For a built artifact (illustrative path):

```bash
jdeprscan --for-removal build/libs/app.jar
```

If dependencies must be specified to resolve types:

```bash
jdeprscan --for-removal --class-path libs/app-dependency.jar build/libs/app.jar
```

**Limitations:** `jdeprscan` analyzes references in bytecode and does not fully detect reflection, configuration-driven class loading, Security Manager enabled via startup scripts, or native code. The tool will also report **many deprecated-for-removal APIs unrelated to SM**; filter by target without ignoring other important issues.

**Version note:** Oracle mentions using JDK 17–23 to study legacy Security Manager behavior; do not run those JDKs in production just to preserve a sandbox. `jdeprscan` on JDK 25+ remains useful for **finding deprecated references** even though it does not reproduce prior permission enforcement.

### 12.3. Triaging impact by severity

| Dependency type found | Impact on JDK 24+ | Priority |
|---|---|---|
| Startup script contains `-Djava.security.manager=allow` or `=default` | JVM **fails to start**. | **P0 — fix before upgrading**. |
| Code calls `System.setSecurityManager` during init/tests | `UnsupportedOperationException`; may fail startup. | **P0/P1**, depending on call path. |
| Plugin sandbox code relies on `java.policy` to restrict I/O | Permissions are **no longer enforced**, risking broader access. | **P0 — security risk**, requires new isolation design. |
| Calls `AccessController.checkPermission`/`Policy.setPolicy` | Throws exception unconditionally. | **P1** if business logic is blocked. |
| `Subject.getSubject(AccessController.getContext())` | Always `UnsupportedOperationException`. | **P1** for authentication/session handling. |
| Only `AccessController.doPrivileged` around trusted code | May still run, but wrapper has no permission meaning. | **P2**: clean up deprecation/exception handling, verify assumptions. |
| `if (System.getSecurityManager() != null) check...` | Check branch never runs. | **P0 if it is the sole security check**, P2 if only a compatibility hook. |
| Leftover unreferenced policy/config file | No longer effective. | **P2**: clean up to avoid a false sense of security. |

Do not downplay a site just because the app “still runs”: **fail-open** is often more dangerous than a visible exception. For example, a plugin might read out-of-scope data while all smoke tests still pass if the legacy policy is no longer enforced.

## 13. Test Matrix: Proving Both Correctness and Permission Boundaries

Upgrading from Java 21/23 to 24–27 requires testing in **two opposite directions**:

- **Negative compatibility tests:** attempts to enable Security Manager or legacy APIs must fail or behave per the new contract; do not mask those errors.
- **Security regression tests:** **unauthorized** resources must still be blocked by **current policies** (application or OS), even though Security Manager does not exist.

### 13.1. Minimum test suite

| Test case | Expected behavior on JDK 25/27 | What can it catch? |
|---|---|---|
| Normal run without `-Djava.security.manager` | JVM starts. | Startup no longer depends on Security Manager. |
| Run with `-Djava.security.manager=allow` | **JVM startup fails**. | Legacy flag lingering in scripts/containers/runtime. |
| `System.getSecurityManager()` | `null`. | `if(sm != null)` branch is not activated. |
| `System.setSecurityManager(null)` | `UnsupportedOperationException`. | Code still attempting to alter Security Manager. |
| `AccessController.doPrivileged(action)` | Action runs, returns expected value. | Legacy wrapper may still run, but lacks privilege semantics. |
| `AccessController.checkPermission(permission)` | `AccessControlException`. | Legacy-style permission check code will fail closed. |
| `Policy.getPolicy().implies(domain, permission)` | `false`. | Legacy policy is no longer a permission decision source. |
| `Policy.setPolicy(policy)` | `UnsupportedOperationException`. | Cannot install a custom JVM policy. |
| `Subject.getSubject(acc)` | `UnsupportedOperationException`. | JAAS code relying on ACC must migrate. |
| `Subject.callAs(s, action)` and `Subject.current()` | Correct subject inside action; restored outside scope. | Identity context still works when using the right API. |
| Tenant A's report read by tenant B's account | **Rejected by authorization service**. | Did not fail open when dropping Security Manager. |
| Untrusted plugin reads file outside granted mount | **Blocked by OS/container**, regardless of Java Permission. | Process isolation is actually enforced. |
| Egress request from worker to forbidden host | **Blocked by network boundary**. | Not relying on ineffective `SocketPermission`. |

### 13.2. Safe negative-testing principles

**Do not try “escaping the sandbox” on production hosts or accounts with real data**. For OS/container isolation, use **non-sensitive canary files** outside allowed mounts, mock hosts/ports, and least-privilege accounts. Tests must produce a **deterministic denial**, not just an ambiguous request timeout.

Example:

```text
integration test:
  identity: tenant-a, permission report:read
  resource: tenant-b's report
  expected: FORBIDDEN

container isolation test:
  worker UID: unprivileged
  allowed mount: /work/input (read-only)
  canary path: /protected/canary.txt (contains no real data)
  expected: OS access denied
```

**Separate the sources of conclusions:** the first test verifies **business authorization**; the second verifies the **OS/container boundary**. Both return “denied” but via completely different mechanisms. If the application itself throws `SecurityException`, do not cite that as proof the container blocked reading files outside mounts.

### 13.3. Do not test only the happy path of migrated code

For `ReportAuthorizationDemo`, test all of these:

1. Authenticated user with `report:read` and matching tenant → allowed to read.
2. User lacking `report:read` → denied.
3. User with permission but wrong tenant → denied.
4. Non-existent report ID → error follows policy without leaking cross-tenant info.
5. Client attempts to tamper with `tenantId`/`authorities` in payload → authentication layer **does not trust** that data.
6. Concurrent requests/virtual threads → request A's identity **never leaks into request B**.
7. Repository/data layer has secondary read paths bypassing the service → add controls at the repository or data boundary.

Depending on the threat model, the API may be required to return the **same external error code** for a non-existent resource and a cross-tenant resource to hinder ID enumeration; the demo separates the two exceptions **strictly for illustrating logic**.

## 14. Common Errors and Proper Migration Paths

| Symptom | Cause | Remediation |
|---|---|---|
| `Error occurred during initialization of VM` when upgrading to JDK 25 | Script still has `-Djava.security.manager=allow`/`=default`. | Remove option, inspect deployment configs, and retire SM architecture. |
| `UnsupportedOperationException: Setting a Security Manager is not supported` | Framework/library calls `System.setSecurityManager`. | Upgrade library to drop installing SM; if sandboxing is needed, isolate at process/OS level. |
| `AccessControlException` even though filesystem allows access | Code explicitly calls `AccessController.checkPermission`. | Remove legacy check; replace with purpose-built authorization/OS control. |
| `Policy.getPolicy().implies` always `false`, app denies everything | Used SM policy as a business policy engine. | Move permissions to an application engine or IAM/RBAC/ABAC. |
| Service still runs, yet plugin reads files outside previous scope | `java.policy` is no longer enforced; OS process has broad rights. | **Assess security incident risk**, reduce process/mount/egress rights, isolate plugin. |
| `Subject.getSubject(AccessController.getContext())` throws exception | ACC is no longer the storage mechanism for `Subject`. | `Subject.current()`; use `Subject.callAs` to bind. |
| `Subject.doAs` still runs, leading team to think JAAS authorization still exists | `doAs` only binds subject, does not enforce SM permission checks. | Application must explicitly check authorization. |
| Separate `ClassLoader` still reads files | Class loader is not an OS sandbox; SM is gone. | Run untrusted code in a separate process/container. |
| Enabled `--add-opens` or `--enable-native-access` yet policy still doesn't block | Those are different mechanisms and do not enable SM. | Design authorization and process boundaries separately. |
| `java.security.policy` remains at startup, app runs normally so team assumes sandbox exists | Property is ignored. | Audit and remove false-security config; design replacement controls. |
| Build fails due to “for removal” Security Manager APIs | Legacy references flagged by compiler or toolchain/linter. | Triage and migrate; use limited suppression only for compatibility tests, never to hide security bugs. |
| Same run produces `SecurityException` from new service | Caused by **application's own explicit check**, not SM. | Inspect policy decision/audit and business logic; do not try editing `java.policy`. |

### Do not propose “tricks” to recreate the Security Manager

Do **not** use any of the following as solutions:

- Installing a custom `SecurityManager` and catching the exception to continue running.
- Using `Policy.setPolicy` or `AccessController.checkPermission` to build a fake sandbox.
- Copying `java.policy` from an older JDK into JDK 27.
- Switching to `-Djava.security.manager=allow` or `--enable-preview` to dodge the error.
- Running untrusted plugins in the same JVM and relying solely on module exports or class loaders to “lock down” the filesystem.
- Catching all `SecurityException`s and proceeding with business logic without replacement authorization.

These approaches either **do not work** or **create a false sense of security**. Proper migration must be based on the original control objective and threat model.

## 15. Upgrade Checklist and Practice Exercises

### 15.1. Pre-release checklist on JDK 25/27

- [ ] Confirm **JDK version/vendor/build** and the full set of JVM options across all launchers, containers, and test runners.
- [ ] Removed all configurations attempting to **enable** the Security Manager at JVM startup.
- [ ] Searched for `AccessController`, `Policy`, `Permission`, `System.setSecurityManager`, and `Subject.getSubject` in source **and** dependencies.
- [ ] Properly classified code segments into **compatibility-only wrappers**, **exception paths**, **authorization enforcement**, and **untrusted-code sandboxes**.
- [ ] No longer relying on `java.security.policy` or `java.policy` to restrict files/network/processes.
- [ ] Critical `AccessController.checkPermission`/`Policy.setPolicy` calls replaced with **truly effective rules**.
- [ ] `doPrivileged` calls do not create false safety; removable wrappers simplified and exception handling updated.
- [ ] JAAS code needing identity context uses `Subject.current`/`callAs`, not `Subject.getSubject(acc)`.
- [ ] Authorization tests cover **cross-tenant access, missing permissions, resource ownership, secondary access paths, and identity spoofing**.
- [ ] Plugins/scripts/untrusted bytecode isolated via appropriate **process/container/OS/VM**; file/network denials tested under the worker's real account.
- [ ] Log/secret management, dependency updates, and rollback plans do not rely on restoring the legacy Java sandbox.
- [ ] Verified application on the **exact target LTS JDK/runtime** and ran negative tests; explicitly documented changed assumptions.

### 15.2. Applied exercises

1. **`doPrivileged`:** If `AccessController.doPrivileged(() -> readConfig())` returns data on JDK 27, does that prove `readConfig()` has special elevated privileges? Why?
2. **`checkPermission`:** A service calls `AccessController.checkPermission(new FilePermission("report.txt","read"))` before opening a file. Predict the result on JDK 25 regardless of whether the OS allows reading the file.
3. **Policy:** Why does `-Djava.security.policy=/opt/app.policy` no longer protect `/srv/secrets`? Name two still-applicable mechanisms that can enforce the corresponding restriction.
4. **Fail-open:** Legacy code has `if (System.getSecurityManager() != null) { checkPermission(); }`. On JDK 27, does that check still run? If it was the sole authorization layer, what risk arises?
5. **Fail-closed:** Why does `Policy.getPolicy().implies(domain, permission)` returning `false` not prove the JVM blocked `Files.readString`?
6. **Startup:** Does `java -Djava.security.manager=allow -jar app.jar` work on JDK 25? Is there another flag to turn SM back on?
7. **JAAS:** Which API replaces `Subject.getSubject(AccessController.getContext())`? If you want to run a callback within a `Subject`'s scope, which API do you use?
8. **Business authorization:** Extend `ReportAuthorizationDemo` with `DELETE_REPORT` and test a user who has `report:read` but lacks delete permission.
9. **Tenant isolation:** Why is verifying a user is logged in **not enough** to prevent reading another tenant's report?
10. **Containers:** A plugin runs in the same service process with OS rights to read secrets. Is a new `ClassLoader` enough for isolation? How would you change the architecture?
11. **Audit:** When `jdeprscan` reports `AccessController.doPrivileged` references but no `checkPermission`, can you conclude the app is safe on JDK 27? What checks are missing?
12. **JDK migration:** Design negative tests for startup flags, policy files, and resource isolation before rolling out a Java service upgraded to JDK 25 LTS.

### 15.3. Summary answers

1. **No**; the action simply runs like a normal call, with no privilege elevation.
2. **`AccessControlException`**; independent of whether the OS permits reading the file.
3. Policy files are **ignored**; replace with **OS/container filesystem isolation** and **application authorization** when the goal is business permissions.
4. **Does not run** because `getSecurityManager() == null`; creates a **fail-open** risk.
5. Current `Policy` **grants no permissions**, yet the OS/JVM does not apply it to block file reads.
6. **No**; JVM initialization fails and **no flag** restores SM.
7. `Subject.current()`, `Subject.callAs(...)`; permissions must still be checked manually.
8. Check `Action.DELETE_REPORT` before deleting; test that missing permission is denied.
9. You must verify **resource ownership/tenant and action** alongside identity.
10. **No**; use process/container/VM isolation with explicit resource permissions.
11. **No**; you must also check policy configs, plugin trust, branches skipping SM, dependencies, and runtime behavior.
12. Test that startup **properly fails** with SM flags, the app **does not rely** on policy files, and resources are **properly denied** by OS/app boundaries.

## 16. Official Documentation and Verification Sources

- [OpenJDK — JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486): official change in **Java 24**, impossibility of re-enabling SM, scope of API degradation, and removal plans.
- [OpenJDK — JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411): **JDK 17 historical milestone**, distinguishing deprecation from being **permanently disabled** since Java 24.
- [Oracle — The Security Manager Is Permanently Disabled, JDK 27](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html): complete **API affected** table, rules for `doPrivileged`, `checkPermission`, `Policy`, startup options, and applicable migration examples.
- [Oracle — The Security Manager Is Permanently Disabled, JDK 25](https://docs.oracle.com/en/java/javase/25/security/security-manager-is-permanently-disabled.html): policy cross-reference on **Java 25 LTS**, including JAAS, properties, and `java.policy`.
- [Oracle — Security Developer's Guide, JDK 27](https://docs.oracle.com/en/java/javase/27/security/index.html): current Java SE security guide portal; distinguishes still-supported Java Security mechanisms from the disabled Security Manager.
- [Oracle — `AccessController`, Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/AccessController.html): `doPrivileged` merely runs the action, `checkPermission` always denies; API **deprecated for removal**.
- [Oracle — `AccessControlContext`, Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/AccessControlContext.html): state no longer a useful permission context.
- [Oracle — `Policy`, Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/Policy.html): current policy grants no permissions; `setPolicy` unsupported.
- [Oracle — `ProtectionDomain`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/ProtectionDomain.html): distinguishes static permissions and policy grants; do not infer it blocks I/O automatically.
- [Oracle — `Subject`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/security/auth/Subject.html): `current`/`callAs`, deprecation of `getSubject`/`doAs`, and scope/exception contracts.
- [Oracle — JAAS Reference Guide, JDK 26](https://docs.oracle.com/en/java/javase/26/security/java-authentication-authorization-service-jaas-reference-guide.html): **SM-based JAAS authorization is no longer supported**; authentication and identity context must be distinguished.
- [Oracle — JDK 24 Security Enhancements, Inside Java](https://inside.java/2025/04/08/jdk24-security-enhancements/): explains `AccessController`/`Policy` behavior and `Subject` migration.
- [Oracle — Migrating from JDK 8 to Later JDK Releases, JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): confirms **no Security Manager replacement**, discusses sandbox/OS alternatives.
- [Oracle — `jdeprscan` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeprscan.html): scanning bytecode for deprecated APIs and `--for-removal`.
- [Oracle — Secure Coding Guidelines for Java SE](https://www.oracle.com/java/technologies/javase/seccodeguide.html): many other guidelines remain valuable; specifically, the **`AccessController.doPrivileged`** section states it **applies only before Java 24**, not as current practice.
- [Oracle — Removed APIs / Migration Guide, JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/removed-apis.html): using `jdeprscan` and assessing compatibility during JDK upgrades.

> **Remember:** Starting in **JDK 24**, the Security Manager is **permanently disabled**, with no restoration flag. `AccessController.doPrivileged` still **runs the action but does not elevate privileges**; `AccessController.checkPermission` always **throws `AccessControlException`**; `Policy` grants no permissions and `java.security.policy` **is no longer enforced**. Some legacy code becomes a meaningless wrapper, some **denies everything**, while policy-dependent sandboxes can **lose protection**. On **JDK 25 LTS/27**, replace authorization with **explicit business rules**, use `Subject.current`/`Subject.callAs` for identity context when needed, and **isolate untrusted code via process/container/OS**; always test **both allow and deny behavior** before releasing.