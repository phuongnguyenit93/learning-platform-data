# Behavior When Passing -Djava.security.manager at Startup

> **Chapter:** Security Manager Disabled — **JAVA_VERSION_JAVA24**. This lesson focuses on **JEP 486: Permanently Disable the Security Manager**: what happens when `-Djava.security.manager` is passed on the JVM startup command line, how to diagnose errors occurring before `main()`, and the process for replacing Security Manager dependencies on current JDKs. This is part of evaluating and safely upgrading to Java 24 alongside new capabilities such as Stream Gatherers, Class-File API, virtual threads, AOT, and post-quantum cryptography.

**Currency (29/11/2026):** As of **JDK 24**, the Security Manager is **permanently disabled** and cannot be enabled at startup or installed at runtime. JDK 25–27 continue this behavior. **`SecurityManager` and related APIs still exist in JDK 27 as deprecated for removal**, so “non-functional” must not be confused with “class/method removed.” `-Djava.security.manager` values that request enabling or allowing installation of a Security Manager cause a **VM initialization error**, not merely a warning. The **`disallow` value remains valid**, but is completely unnecessary to ensure the manager is off.

## 1. Learning Objectives and Prerequisites

After this lesson, learners can:

1. Explain the historical purpose of `java.lang.SecurityManager`, security policy, and the `java.security.manager` system property.
2. Distinguish JEP 411 (JDK 17: deprecated for removal), the JDK 18–23 default behavior change, and JEP 486 (JDK 24: permanently disabled).
3. Accurately predict behavior for `-Djava.security.manager`, `=""`, `=allow`, `=default`, `=disallow`, and a subclass name.
4. Diagnose errors occurring **before `main()`** and capture exit code and stderr rather than looking in the application logger.
5. Distinguish `System.setSecurityManager(...)` throwing `UnsupportedOperationException` from a JVM startup `java.lang.Error`.
6. Identify behavioral changes in `AccessController`, `Policy`, `Subject`, and parts of RMI.
7. Locate legacy configuration in startup scripts, build tools, containers, and environment variables.
8. Migrate identity context to `Subject.current()`/`Subject.callAs()` when appropriate; implement explicit authorization at the application layer.
9. Choose process isolation, OS permissions, or sandbox/containers instead of the removed in-JVM permission mechanism.
10. Design smoke tests and regression tests for JDK 24–27 upgrades.

**Prerequisites:** JDK 24 or newer, familiarity with `java`/`javac` syntax, and basic Java. The Java examples use the standard library, requiring no preview flags or extra modules. Legacy code is shown strictly for **diagnostics**; do not add Security Manager calls to new applications.

## 2. What Problem Did the Security Manager Previously Solve?

Before JDK 24, the Security Manager was designed for an application to check permissions of code running **within the same JVM**. Some systems used it to restrict file access, network access, reflection, class loading, or `System.exit` calls from plugins. Policies could come from a `java.policy` file.

~~~text
Historical model (NOT applicable from JDK 24):

JVM
  ├── Application code
  ├── Plugin/extension
  └── SecurityManager
       └── checkPermission(Permission)
            ├── Allowed
            └── SecurityException if denied

Legacy configuration example:
java -Djava.security.manager -Djava.security.policy=app.policy -jar app.jar
~~~

This is a permission-enforcement model that has been removed from JVM operation, **not a way to harden Java 24 today**.

### Four concepts that must be kept separate

| Concept | Previous purpose | JDK 24–27 |
|---|---|---|
| `java.lang.SecurityManager` | Object checking permissions | Cannot be installed; API deprecated for removal |
| `-Djava.security.manager` | Flag requesting to enable/allow Security Manager | Enabling values stop the JVM before main |
| `java.security.policy` and `java.policy` | Policy granting permissions | This policy mechanism is no longer supported |
| Application authorization | Checking who may do what on data | **Still essential**, must be designed/implemented independently |

**The Security Manager being disabled does not mean “Java has no security left.”** TLS/JSSE, JCA/JCE, keystores, certificate validation, OS permissions, container isolation, and application access controls still exist. Disabling the Security Manager means there is no longer a **general call-stack-based permission sandbox inside the JVM**.

## 3. Timeline: JEP 411 → JEP 486

| Version | Status | Consequence |
|---|---|---|
| **JDK 17** | **JEP 411 — Deprecated for Removal** | Security Manager and related APIs marked for removal; legacy functionality remained under some configs |
| **JDK 18–23** | Disallowed installing manager by default | Omitting the property or setting `disallow` prevents runtime installation via `setSecurityManager`; historical configs could allow/enable |
| **JDK 24** | **JEP 486 — Permanently Disabled** | Startup configs attempting to enable/allow a manager cause initialization failure; cannot install manager at runtime |
| **JDK 25–27** | Keeps JEP 486 behavior | APIs remain for compatibility but provide no effective Security Manager |
| **Future release** | APIs planned for removal | Do not speculate on a removal version if release notes have not confirmed it |

**Terminology note:** `Deprecated for removal` does not mean already removed; `permanently disabled` means code may still compile while the feature no longer functions. Therefore, on **JDK 27**, `SecurityManager` should not be described as “completely removed.”

## 4. Table of `-Djava.security.manager` Values at JVM Startup

Assume the `-D...` option is actually placed **before the main class name or `-jar`** and the running JVM is JDK 24–27.

| JVM Configuration | Historical interpretation | JDK 24–27 behavior |
|---|---|---|
| **Property omitted** | Manager not requested | **Starts normally**, no manager |
| **`-Djava.security.manager=disallow`** | Forbid installing manager | **Starts normally**, no manager |
| **`-Djava.security.manager`** | Enable default manager | **VM initialization error**, never enters main |
| **`-Djava.security.manager=""`** | Empty value, enable default manager | **VM initialization error** |
| **`-Djava.security.manager=allow`** | Allow installing manager after startup | **VM initialization error**, even without installing immediately |
| **`-Djava.security.manager=default`** | Select default manager | **VM initialization error** |
| **`-Djava.security.manager=com.example.CustomSecurityManager`** | Select specific subclass | **VM initialization error** |
| **`-Djava.security.manager=false`** | Mistaken for an off flag | **VM initialization error**; not a valid special token |

**Important:** The word `allow` does not mean “allow the program to run normally”; it requests **allowing a Security Manager to be installed** — behavior prohibited by JEP 486. Among the special values from older Java, **`disallow`** is the value compatible with the disabled state.

### Should `=disallow` be kept?

If a script needs a temporary compatibility step, `-Djava.security.manager=disallow` still launches. However, **removing the property** from JDK 24+ configs is recommended once nothing depends on it: the manager is permanently off by default. Do not use `disallow` to claim the system is **sandboxed**; it merely avoids trying to enable a disabled feature.

## 5. Distinguishing Pre-`main()` Errors from Runtime Errors

When receiving an option intended to activate the Security Manager, the JVM stops during initialization. Oracle documents an error of the form:

~~~text
Error occurred during initialization of VM
java.lang.Error: A command line option has attempted to allow or enable the
    Security Manager. Enabling a Security Manager is not supported.
~~~

Key indicators:

- `main()` **has not been called**; none of the logs explicitly printed by the application in `main` appear.
- The Java process has a **nonzero exit code**, causing readiness/startup to fail.
- The error appears on **Java process stderr** or launcher/container supervisor logs, not necessarily in the application logging framework.
- Stack trace formatting and line numbers in `System.initPhase3` may vary across JDK updates.
- There is no supported flag to downgrade this error to a warning or re-enable the Security Manager.

~~~mermaid
flowchart TD
    A["Java launcher receives JVM options"] --> B{"java.security.manager requests enable/allow?"}
    B -->|"No or =disallow"| C["Initialize JVM"]
    C --> D["Invoke main()"]
    B -->|"Yes"| E["java.lang.Error<br/>VM initialization"]
    E --> F["Terminate process<br/>exit code != 0"]
~~~

**Contrast with runtime:** If an application starts and then calls `System.setSecurityManager(...)`, that method throws `UnsupportedOperationException`. You can catch that exception inside `main`, but you **cannot catch a VM initialization error from `main`** because the program has not started running.

## 6. Java Program Demonstrating Whether `main` Is Reached

Create file **`SecurityManagerStartupProbe.java`**:

~~~java
public final class SecurityManagerStartupProbe {
    public static void main(String[] args) {
        System.out.println("MAIN_REACHED");
        System.out.println("java.version = "
                + System.getProperty("java.version"));
        System.out.println("java.security.manager = "
                + System.getProperty(
                        "java.security.manager", "<not-set>"));
        System.out.println("READY");
    }
}
~~~

This is ordinary Java code and does not use legacy `SecurityManager` APIs.

Compile:

~~~shell
java --version
javac SecurityManagerStartupProbe.java
~~~

### Case 1 — without the property

~~~shell
java SecurityManagerStartupProbe
~~~

You will see `MAIN_REACHED` and `READY`, with the property as `<not-set>`:

~~~text
MAIN_REACHED
java.version = 24
java.security.manager = <not-set>
READY
~~~

The number `24` is illustrative; updates/vendors may print strings like `24.0.x`, `25.0.x`, or `27`.

### Case 2 — using `disallow`

~~~shell
java -Djava.security.manager=disallow SecurityManagerStartupProbe
~~~

The program still runs:

~~~text
MAIN_REACHED
java.version = 24
java.security.manager = disallow
READY
~~~

Having the system property value `disallow` does **not** mean a manager object is installed.

### Case 3 — using `allow`

~~~shell
java -Djava.security.manager=allow SecurityManagerStartupProbe
~~~

The result must be a **VM initialization error**, with no `MAIN_REACHED` line. Other invalid configurations can be tried in a test environment:

~~~shell
java -Djava.security.manager SecurityManagerStartupProbe
java "-Djava.security.manager=" SecurityManagerStartupProbe
java -Djava.security.manager=default SecurityManagerStartupProbe
java -Djava.security.manager=com.example.CustomSecurityManager SecurityManagerStartupProbe
java -Djava.security.manager=false SecurityManagerStartupProbe
~~~

These commands are **negative tests**, not configurations permitted in production.

### Checking the exit code

On Bash:

~~~bash
java -Djava.security.manager=allow SecurityManagerStartupProbe
echo "exit_code=$?"
~~~

On PowerShell:

~~~powershell
java -Djava.security.manager=allow SecurityManagerStartupProbe
Write-Output "exit_code=$LASTEXITCODE"
~~~

**Interpretation:** If `exit_code` is nonzero and `MAIN_REACHED` is not printed, that is evidence of the initialization error covered in this lesson. Do not hard-code a single exit code across all JDKs/launchers/OSes: use the **nonzero** rule for detection.

## 7. Placing `-D` Before vs. After the Main Class Matters Greatly

~~~text
java [JVM options] MainClass [application arguments]
java [JVM options] -jar app.jar [application arguments]
~~~

These two commands have different meanings:

~~~shell
# This is a JVM property: rejected by JDK 24+.
java -Djava.security.manager=allow -jar app.jar

# This is normally an application argument, not a JVM property.
java -jar app.jar -Djava.security.manager=allow
~~~

If the second command does not trigger a VM initialization error, that does not mean the JDK accepted `allow`. The JVM **does not parse `-D` after the JAR name as a JVM option**; depending on the application, that string may be ignored or treated as input.

In tools like Maven, Gradle, Spring Boot, systemd, and Kubernetes, you need to know the **actual position** where the launcher places JVM options.

## 8. Where the `java.security.manager` Flag May Be Hidden

When an app fails to start after a JDK upgrade, do not inspect only `main()` source code. Check:

- Shell scripts: `start.sh`, `run.sh`, `JAVA_OPTS`, `APP_JAVA_OPTS`.
- Dockerfile `ENTRYPOINT`/`CMD`, Docker Compose, and new base images.
- Kubernetes `command`/`args`, Helm values, and deployment charts.
- Systemd `ExecStart`, Windows service wrappers, and process supervisors.
- IDE run configurations, Maven Surefire `argLine`, Gradle `jvmArgs`, or tasks launching forked JVMs.
- JVM environment variables: **`JAVA_TOOL_OPTIONS`** and **`JDK_JAVA_OPTIONS`**.
- Child Java processes spawned by test runners, build tools, or the application itself.
- The effective command line after templates/entrypoints merge options.

Check on Bash:

~~~bash
printf 'JAVA_TOOL_OPTIONS=%s\n' "$JAVA_TOOL_OPTIONS"
printf 'JDK_JAVA_OPTIONS=%s\n' "$JDK_JAVA_OPTIONS"
printf 'JAVA_OPTS=%s\n' "$JAVA_OPTS"
~~~

On PowerShell:

~~~powershell
Write-Output "JAVA_TOOL_OPTIONS=$env:JAVA_TOOL_OPTIONS"
Write-Output "JDK_JAVA_OPTIONS=$env:JDK_JAVA_OPTIONS"
Write-Output "JAVA_OPTS=$env:JAVA_OPTS"
~~~

`JAVA_OPTS` is **not consumed by the Java launcher itself**; it only takes effect if a wrapper script reads it. Conversely, `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS` can affect JVM execution without `-D...` appearing in the original command.

If the environment contains:

~~~text
JDK_JAVA_OPTIONS=-Djava.security.manager=allow
~~~

then even `java SecurityManagerStartupProbe` can fail before `main`. In CI, capture **stderr and sanitized options info** without printing the full environment if it contains credentials.

## 9. `System.getSecurityManager` and `setSecurityManager` at Runtime

JEP 486 also changed the APIs for code **that reaches `main`**:

| API | JDK 24–27 behavior |
|---|---|
| `System.getSecurityManager()` | **Always returns `null`** |
| `System.setSecurityManager(new SecurityManager())` | **Always throws `UnsupportedOperationException`** |
| `System.setSecurityManager(null)` | **Still throws `UnsupportedOperationException`**, even though `null` installs nothing |
| `AccessController.doPrivileged(...)` | Runs action immediately, with no security policy privilege effect |
| `AccessController.checkPermission(...)` | Always throws `AccessControlException` |
| `SecurityManager.check*` | Can no longer grant per policy; throws `SecurityException` |

### Diagnostic example (do not use in new code)

Create **`SecurityManagerRuntimeProbe.java`**:

~~~java
@SuppressWarnings("removal")
public final class SecurityManagerRuntimeProbe {
    public static void main(String[] args) {
        System.out.println("Manager is null: "
                + (System.getSecurityManager() == null));

        try {
            System.setSecurityManager(null);
            System.out.println("UNEXPECTED");
        } catch (UnsupportedOperationException ex) {
            System.out.println("setSecurityManager: unsupported");
        }
    }
}
~~~

Run:

~~~shell
javac SecurityManagerRuntimeProbe.java
java SecurityManagerRuntimeProbe
~~~

Output:

~~~text
Manager is null: true
setSecurityManager: unsupported
~~~

**Verification only:** `@SuppressWarnings("removal")` keeps the test example concise and is not a way to silence warnings from legacy APIs in production systems. New code **must not call** `getSecurityManager`/`setSecurityManager`.

## 10. Supporting APIs Whose Behavior Changed

Several classes can still be imported, but **their legacy semantics are gone**:

| API | Behavior in effect on JDK 24–27 |
|---|---|
| `AccessController.doPrivileged` and `doPrivilegedWithCombiner` | Executes action as if no Security Manager existed previously |
| `AccessController.getContext` | Returns a context that grants no legacy policy permissions |
| `AccessController.checkPermission` | Throws `AccessControlException` |
| `AccessControlContext.checkPermission` | Throws `SecurityException` |
| `java.security.Policy.getPolicy` | Policy grants no permissions; `implies` returns `false` |
| `java.security.Policy.setPolicy` | Throws `UnsupportedOperationException` |
| `java.security.Permission.checkGuard` | Throws `SecurityException` |
| `java.lang.Thread.checkAccess` | No longer checks permission; no-op |
| `java.lang.ThreadGroup.checkAccess` | No-op |
| `java.util.logging.LogManager.checkAccess` | No-op |
| `javax.security.auth.Subject.getSubject(AccessControlContext)` | Throws `UnsupportedOperationException` |
| `Subject.doAs/doAsPrivileged` | Still binds `Subject` in scope, but **grants no Security Manager permissions** |

**Do not infer that every `SecurityException` disappears:** Application code may still intentionally throw `SecurityException` when a business permission is invalid; TLS, OS permissions, JSSE/certificate validation, and independent validation checks can still deny operations.

## 11. Policy Files and Security Properties No Longer Work as Before

Historical example:

~~~shell
java -Djava.security.manager \
     -Djava.security.policy=app.policy \
     -jar app.jar
~~~

On JDK 24+, `-Djava.security.manager` **stops the JVM immediately**. Removing the manager flag while keeping `-Djava.security.policy` also **does not restore the policy sandbox**. The system file `$JAVA_HOME/conf/security/java.policy` has been removed.

Security Manager-related settings no longer supported per Oracle:

| Category | Name |
|---|---|
| System property | `java.security.policy` |
| System property | `jdk.security.filePermCompat` |
| System property | `sun.security.policy.utf8`, `sun.security.policy.numcaches` |
| System property | `sun.net.maxDatagramSockets` |
| Security property | `policy.provider`, `policy.url.n` |
| Security property | `policy.ignoreIdentityScope` |
| Security property | `package.access`, `package.definition` |
| Debug option | `java.security.debug=access` and `policy` |

**Do not delete the entire JDK `java.security` configuration file**: many valid security settings remain for providers, TLS, certificates, algorithms, etc. Clean up only the parts belonging to the legacy Security Manager.

## 12. RMI: Distinguishing Remote Code Downloading from RMI in General

Some legacy RMI systems allowed loading **classes from a remote codebase** and relied on the Security Manager to restrict permissions of the downloaded code. As of JDK 24, default **RMI Remote Code Downloading** has been removed.

- **This does not mean all of Java RMI was removed.**
- Applications that only use RMI with pre-distributed classes may be unaffected by this change.
- If an application previously loaded bytecode from an RMI codebase, it must redesign class distribution or configure a **RMIClassLoader SPI** using a controlled solution.
- Implementing a custom SPI to load code from untrusted sources can introduce severe risk; prefer pre-packaging verified artifacts or isolating external code in a separate process.

**You cannot restore legacy RMI remote class downloading just by passing `-Djava.security.manager=allow`**: that command stops the JVM before startup.

## 13. Migrating JAAS to `Subject.current` and `Subject.callAs`

`javax.security.auth.Subject` remains a useful structure for holding **principals/credentials**, even though the Security Manager is disabled. Oracle recommends using **`Subject.current()`** and **`Subject.callAs(subject, action)`** instead of legacy calls that depend on `AccessControlContext`.

Create **`SubjectContextDemo.java`**:

~~~java
import java.security.Principal;
import javax.security.auth.Subject;

public class SubjectContextDemo {
    public static void main(String[] args) {
        Subject subject = new Subject();
        Principal principal = () -> "alice";
        subject.getPrincipals().add(principal);
        subject.setReadOnly();

        System.out.println("Before: " + Subject.current());

        String name = Subject.callAs(subject, () -> {
            Subject current = Subject.current();
            if (current == null) {
                throw new IllegalStateException("Missing Subject");
            }
            return current.getPrincipals()
                    .iterator().next().getName();
        });

        System.out.println("Inside: " + name);
        System.out.println("After: " + Subject.current());
    }
}
~~~

Run on JDK 24+:

~~~shell
javac SubjectContextDemo.java
java SubjectContextDemo
~~~

Output:

~~~text
Before: null
Inside: alice
After: null
~~~

Meaning:

1. `Subject.callAs` binds the `Subject` for the **execution extent** of the callback.
2. `Subject.current()` reads the `Subject` within that scope.
3. After the callback, the previous binding is restored.
4. No Security Manager is installed; **subject binding does not itself perform authorization**.

### Calls to remove

| Legacy usage | Migration path |
|---|---|
| `Subject.getSubject(AccessController.getContext())` | `Subject.current()` |
| `Subject.doAs(subject, PrivilegedAction)` | `Subject.callAs(subject, Callable)`, noting exception types |
| `Subject.doAsPrivileged(..., AccessControlContext)` | No 1:1 replacement for SM permissions; redesign if enforcement is needed |
| `AccessController.doPrivileged` to “elevate privileges” | Drop elevated-permissions assumption; use appropriate authorization/OS policy |

**Warning:** A `Subject` self-constructed by an untrusted plugin is **not an authenticated identity**. User/role checks must rely on the application's authentication mechanism and trust boundary.

## 14. No 1:1 API Replacement for the Security Manager Sandbox

Oracle does not provide a new Java class that completely replaces the Security Manager. The right solution depends on the **specific protection goal**.

| What needs to be prevented? | Viable solutions today | Notes |
|---|---|---|
| Untrusted plugin reading out-of-scope files | **Separate process** running under a low-privilege OS account; directory mounts/ACLs | Do not put plugins in the same process holding broad privileges |
| Code accessing the Internet unexpectedly | Firewall, network namespaces, Kubernetes NetworkPolicy where supported by CNI | Verify egress is actually blocked |
| Code invoking disallowed syscalls | Linux **seccomp**, OS sandbox, or VM | Deploy OS-specific policies and test them |
| A plugin stopping the JVM via `System.exit` | **Process isolation**; instrumentation/agents are only limited API controls | Agents are not a trusted sandbox for arbitrary code with native access |
| User modifying documents they do not own | Authentication + authorization at service/DB | Check tenant/ownership and write audit logs |
| Propagating identity across methods | `Subject.callAs/current`, explicit context, or Scoped Values per JDK | Context alone does not enforce permissions |
| Running externally supplied programs | Container/VM, OS sandbox, resource/time/network limits | Separate processes and control credentials/volumes |

### Business authorization example

Create **`DocumentAuthorizationDemo.java`**:

~~~java
import java.util.Set;

public class DocumentAuthorizationDemo {
    record UserContext(String userId, Set<String> roles) {}

    static void requireRole(UserContext user, String role) {
        if (user == null || !user.roles().contains(role)) {
            throw new SecurityException("Forbidden");
        }
    }

    static void deleteDocument(UserContext user, String documentId) {
        requireRole(user, "document-admin");
        System.out.println("Authorized delete: " + documentId);
        // Real production systems must check tenant/ownership at the data layer.
    }

    public static void main(String[] args) {
        UserContext viewer = new UserContext("u-1", Set.of("viewer"));
        UserContext admin = new UserContext(
                "u-2", Set.of("viewer", "document-admin"));

        try {
            deleteDocument(viewer, "doc-7");
        } catch (SecurityException ex) {
            System.out.println("Viewer denied");
        }

        deleteDocument(admin, "doc-7");
    }
}
~~~

Run:

~~~shell
javac DocumentAuthorizationDemo.java
java DocumentAuthorizationDemo
~~~

Output:

~~~text
Viewer denied
Authorized delete: doc-7
~~~

**This is not a plugin sandbox.** `UserContext` must be built from verified backend authentication data, not accepted from client JSON or unverified tokens. Production deployments also require owner/tenant checks, policy rules, auditing, and transactions.

## 15. Migration Workflow and CI/CD Testing

~~~mermaid
flowchart TD
    A["Upgrade to JDK 24+<br/>application fails to start"] --> B{"VM initialization error<br/>before MAIN_REACHED?"}
    B -->|"Yes"| C["Find -Djava.security.manager<br/>in startup/env"]
    C --> D["Remove enabling flag<br/>or temporary =disallow"]
    B -->|"No"| E{"UnsupportedOperationException<br/>from setSecurityManager?"}
    E -->|"Yes"| F["Upgrade dependency / refactor<br/>to stop installing manager at runtime"]
    E -->|"No"| G["Analyze other errors"]
    D --> H["Unit + integration + authz tests"]
    F --> H
    H --> I["Test OS/container isolation<br/>and readiness"]
~~~

### Step 1 — Inventory

Record `java --version`, vendor/build, image/OS/architecture, Java processes, startup flags, `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS`, dependencies, and which Security Manager methods are being called.

### Step 2 — Static analysis and search

~~~shell
jdeprscan --for-removal app.jar
~~~

Search code/configuration for these strings:

~~~text
java.security.manager
java.security.policy
setSecurityManager
getSecurityManager
java.lang.SecurityManager
AccessController
AccessControlContext
Policy.setPolicy
Subject.getSubject
Subject.doAs
RMISecurityManager
~~~

**Tool limitations:** `jdeprscan` helps find deprecated APIs referenced in bytecode. `jdeps --jdk-internals` focuses only on internal JDK APIs, so it is **not sufficient** to locate all `java.lang.SecurityManager` usage since it is a public deprecated API. Reflection, dynamically loaded code, nested JARs, and generated classes require additional testing.

### Step 3 — Smoke test all launchers

| Test case | Expectation |
|---|---|
| Without `java.security.manager` | `MAIN_REACHED` printed, app runs |
| `-Djava.security.manager=disallow` | `MAIN_REACHED` printed, no Security Manager |
| `-Djava.security.manager` | **No** `MAIN_REACHED`, VM error |
| `-Djava.security.manager=allow` | VM error, nonzero exit |
| `-Djava.security.manager=default` | VM error, nonzero exit |
| `-Djava.security.manager=com.example.CustomManager` | VM error, nonzero exit |
| `System.setSecurityManager(null)` in legacy test | Throws `UnsupportedOperationException` |
| `Subject.callAs/current` | Reads correct context inside scope; restores afterward |
| Business authorization | Unauthorized user rejected by application checks |
| Untrusted process/plugin | OS/container/network permissions restricted per threat model |

Do not test only one launcher; **test runners, build tools, and forked worker JVMs** may have separate JVM flags. For containers, test against the **exact runtime image to be deployed**.

### Step 4 — Re-verify security controls

From JDK 24 onward, Security Manager policies no longer enforce permissions, so **removing the startup flag and getting the app to start** is not enough. Check data boundaries, roles, directory permissions, credentials, network egress, and OS/service-account rights, especially for systems that used to load plugins or external code.

### Step 5 — Deployment

Run regression tests, integration/security tests, canary rollout, and monitor stderr/health metrics. If it fails, roll back to a **still-supported and tested** JDK/container image; rolling back to an outdated JDK merely to keep using the Security Manager is not recommended.

## 16. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| “JDK 24 only warns when enabling the Security Manager.” | **False:** The JVM halts before `main` when a startup option attempts to enable/allow a manager. |
| “`allow` should be accepted because it hasn't installed a manager yet.” | **False:** Allowing installation is also blocked. |
| “`disallow` also causes startup to fail.” | **False:** `disallow` remains valid, though redundant. |
| “`false` is the right way to turn it off.” | **False:** Not a special token; omit the property or use `disallow`. |
| “`-Djava.security.manager=""` is equivalent to omitting the property.” | **False:** The empty value attempts to enable the default manager and is rejected. |
| “Startup errors can be caught inside `main`.” | **False:** `main` has not started running. |
| “Putting `-D` after `-jar app.jar` is still a JVM option.” | **False:** That part is normally an application argument. |
| “`System.setSecurityManager(null)` will succeed.” | **False:** JDK 24+ always throws `UnsupportedOperationException`. |
| “The `SecurityManager` API was removed from JDK 24.” | **False:** Permanently disabled; APIs exist and are deprecated for removal through JDK 27. |
| “`java.security.policy` will re-enable the sandbox.” | **False:** Security Manager policy is no longer supported. |
| “`AccessController.doPrivileged` still grants special privileges.” | **False:** There is no longer a corresponding permission mechanism. |
| “`Subject.current()` is an authorization policy.” | **False:** It only reads the bound `Subject`; it does not enforce OS/business permissions. |
| “Disabling the manager means TLS/crypto is disabled.” | **False:** Other security mechanisms continue working. |
| “RMI was completely removed.” | **False:** Remote **code downloading** is the feature that was removed. |
| “Adding `--enable-preview` or `--add-opens` will turn the manager back on.” | **False:** There is no way to re-enable the Security Manager on JDK 24+. |

## 17. Practice Exercises

1. **Startup table:** For `allow`, `disallow`, `default`, empty value, class name, and omitted property, predict whether code enters `main()` and verify with `SecurityManagerStartupProbe`.
2. **`false` trap:** Why is `-Djava.security.manager=false` not a valid way to disable it?
3. **Exit status:** On Bash/PowerShell, record the exit codes for `allow` and `disallow`; explain why stderr must be inspected.
4. **`-D` placement:** Compare the property before and after `-jar app.jar`. When is `-D...` only an app argument?
5. **Environment variables:** The VM still errors even though no property appears in the command. Build a checklist to inspect `JAVA_TOOL_OPTIONS`/`JDK_JAVA_OPTIONS` and wrappers.
6. **Runtime:** Run `SecurityManagerRuntimeProbe` and explain why `setSecurityManager(null)` still throws UOE.
7. **Policy:** An application has an `app.policy` restricting a plugin's file reads. If you only delete `-Djava.security.manager`, does the security boundary remain? What must replace it?
8. **Subject:** Use `Subject.callAs/current` to pass a principal, then explain why a principal does not automatically grant database permissions.
9. **Authorization:** Run `DocumentAuthorizationDemo`, add tenant/ownership conditions, and test an unauthorized user case.
10. **Process sandbox:** Design how to run an untrusted plugin that may only read `/sandbox/input` and has no network egress.
11. **RMI:** State the difference between regular RMI and RMI remote code downloading, and explain which part JEP 486 impacts.
12. **Migration:** Create a plan covering startup flags, dependencies, policy files, and regression tests for migrating a Java 21 service to Java 25/27.

**Completion criteria:** Able to accurately explain that **JDK 24–27 prohibit every `-Djava.security.manager` value aimed at enabling/allowing a manager**, verify `disallow` is a valid exception, distinguish pre-`main` vs. runtime errors, and propose authorization/isolation mechanisms still applicable today.

## 18. Official References

1. OpenJDK, [JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — rationale and new behavior as of JDK 24.
2. OpenJDK, [JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411) — deprecation milestone from JDK 17.
3. Oracle, [The Security Manager Is Permanently Disabled — JDK 24](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html) — startup errors, API changes, migration, properties, and RMI.
4. Oracle, [The Security Manager Is Permanently Disabled — JDK 27](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html) — confirms the behavior remains in effect on current JDKs.
5. Oracle, [Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — JEP 486 and incompatible changes.
6. Oracle, [`System` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/System.html) — `getSecurityManager()` always null and `setSecurityManager` always UOE.
7. Oracle, [`SecurityManager` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/SecurityManager.html) — class deprecated for removal.
8. Oracle, [Migrating Subject APIs — JDK 24](https://docs.oracle.com/en/java/javase/24/security/migrating-deprecated-removal-subject-getsubject-and-subject-doas-methods-subject-current-and-subje.html) — replacing `Subject.getSubject/doAs` with `Subject.current/callAs`.
9. Oracle, [`Subject` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/javax/security/auth/Subject.html) — `Subject` binding semantics.
10. Oracle, [Migrating from JDK 8 to Later JDK Releases — JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — roadmap for removing Security Manager dependencies.
11. Oracle, [`jdeprscan` — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeprscan.html) — finding deprecated APIs.
12. Oracle, [Java Security Developer's Guide — JDK 24](https://docs.oracle.com/en/java/javase/24/security/security-developer-guide.html) — security foundation and still-supported mechanisms.

> **Remember:** **JDK 24–27 permanently disable the Security Manager.** `-Djava.security.manager=allow/default/empty/class` **halts the JVM during initialization**, before `main()`. `-Djava.security.manager=disallow` still runs but provides no extra protection. No policy flag, preview mode, or Java API restores the Security Manager; **remove obsolete configuration**, test every JVM process, and use application authorization alongside appropriate OS/container isolation.