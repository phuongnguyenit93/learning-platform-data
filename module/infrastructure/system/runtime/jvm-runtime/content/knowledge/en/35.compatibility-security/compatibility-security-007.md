# Security Manager Across JDK Lines and Off-JVM Isolation Alternatives

The Security Manager is a resource access control mechanism at the Java runtime level. In the legacy model, JDK libraries called check methods such as `checkRead`, `checkConnect`, or `checkPermission`; the JVM inspected the call stack, `ProtectionDomain`, and policy to decide whether the operation was permitted or denied. This mechanism historically supported running code with varying trust levels inside a single JVM.

That model has changed across JDK releases. JEP 411 deprecated the Security Manager for removal in JDK 17. Starting in JDK 18, dynamically installing a Security Manager was disallowed by default, though it could be temporarily enabled in JDK 18–23 with `-Djava.security.manager=allow`. JEP 486 permanently disabled the Security Manager starting in JDK 24: it can neither be enabled at startup nor installed at runtime. APIs remain to support transition, but they no longer enforce security policies as before.

When upgrading applications, locate every dependency on the Security Manager, policy files, `AccessController`, and custom permissions. For untrusted code, protection boundaries belong outside the JVM: separate processes, dedicated OS accounts, containers/cgroups, seccomp, AppArmor/SELinux, or virtual machines depending on risk. A class loader, module system, or single Java agent does not create an equivalent security sandbox.

## 1. What Problem Did the Security Manager Solve?

### 1.1 Java Code Does Not Always Share the Same Trust Level

An application may load code from multiple sources: internal organization code, third-party plugins, extensions, or dynamically loaded code. If all code runs inside the same process with full application privileges, a plugin could attempt to read config files, open sockets, terminate the JVM, or access resources the host application does not intend to grant.

The Security Manager was designed to check sensitive operations before Java APIs executed them. For example:

- Reading or writing a file path.
- Opening a network connection to a host/port.
- Loading a native library.
- Reading system properties or accessing certain runtime attributes.
- Performing administrative operations such as exiting the JVM or altering configurations.

If the policy did not grant permission, the check method threw `SecurityException` and blocked the operation.

### 1.2 Permission-Based Access Control Mechanism

The Security Manager relied on these primary classes and concepts:

- **Permission:** describes a type of privilege, such as `FilePermission`, `SocketPermission`, `PropertyPermission`, or a custom permission.
- **Policy:** rule set mapping code sources / `ProtectionDomain` instances to granted permissions.
- **ProtectionDomain:** binds a class to its code source metadata and associated permissions.
- **AccessControlContext:** represents the access control context, typically tied to the call stack.
- **SecurityManager:** runtime enforcement point, typically via `check...` methods.
- **AccessController:** performed stack inspection and supported `doPrivileged` boundaries in the legacy model.

Simplified model:

```mermaid
flowchart TD
    A[Application calls sensitive Java API] --> B[API invokes SecurityManager check]
    B --> C[AccessController / AccessControlContext]
    C --> D[ProtectionDomain of callers]
    D --> E[Policy and Permissions]
    E --> F{Sufficient permission?}
    F -- Yes --> G[Allow operation]
    F -- No --> H[Throw SecurityException]
```

The diagram illustrates the conceptual flow. Exact check details depend on the API and JDK implementation.

### 1.3 Permission Example

A legacy policy could grant read access to a specific directory and connection rights to a host/port:

```java
grant codeBase "file:/opt/app/plugins/report-plugin.jar" {
    permission java.io.FilePermission "/srv/app/reports/-", "read";
    permission java.net.SocketPermission "reports.internal:443", "connect,resolve";
};
```

High-level meaning:

- The plugin can read files inside the reports directory.
- The plugin can connect to `reports.internal` on port 443.
- Ungranted permissions are denied if operations pass through Security Manager-protected checks.

A policy file is not a general firewall. It governs only Java API operations integrated with permission checks and does not fully protect against native code, JVM vulnerabilities, side channels, or kernel bugs.

### 1.4 Stack Inspection and `doPrivileged`

In the legacy model, caller privileges could be evaluated along the call stack. A library holding file read permission did not automatically let an unprivileged caller read the same file through it. `AccessController.doPrivileged` created a privileged action boundary: when used properly, inspection could stop at the privileged domain rather than continuing up through all callers above it.

Legacy-style example:

```java
String value = AccessController.doPrivileged(
    (PrivilegedAction<String>) () -> System.getProperty("app.home")
);
```

`doPrivileged` does not automatically make code safe. If a privileged block accepts paths or parameters controlled by an untrusted caller and executes broad operations, it becomes a confused deputy. Privileged blocks had to remain small, validate inputs, and hold least privilege.

## 2. History of the Security Manager Across JDKs

### 2.1 Before JDK 17

In JDKs prior to 17, the Security Manager could be enabled at startup via the `java.security.manager` system property, or installed dynamically via `System.setSecurityManager` depending on configuration/runtime. Policy files were typically configured via `java.security.policy` or policy provider mechanisms.

Legacy applications and plugin containers could use the Security Manager to restrict plugin privileges within the same JVM. This model required accurate policies, compatible libraries, and APIs implementing permission checks.

### 2.2 JDK 17: Deprecated for Removal — JEP 411

JEP 411 marked the Security Manager and related APIs as deprecated for removal. When enabled on the command line or installed dynamically, the runtime emits warnings that the mechanism will be removed in the future.

Key points:

- JDK 17 can still run many legacy applications using the Security Manager.
- Deprecation warnings do not mean the mechanism is already disabled.
- This is the time to start transitioning; do not build new features on top of the Security Manager.
- Inventory policies, custom `SecurityManager` subclasses, `System.setSecurityManager`, and `AccessController` APIs.

### 2.3 JDK 18–23: Dynamic Installation Disallowed by Default

Starting in JDK 18, the default value of the `java.security.manager` system property became `disallow`. Consequently, calling `System.setSecurityManager(nonNullManager)` without allowing it causes the JVM to throw `UnsupportedOperationException`.

During the JDK 18–23 transition, dynamic installation could be temporarily permitted with:

```bash
java -Djava.security.manager=allow -jar legacy-app.jar
```

`allow` does not install a Security Manager at startup; it permits the application to install one dynamically. Startup mechanisms for enabling the Security Manager remained available during this period depending on JDK and config. This is a temporary compatibility bridge for testing/migration, not a long-term direction.

You can test whether an application still attempts to install a Security Manager via:

```bash
java -Djava.security.manager=disallow -jar legacy-app.jar
```

On JDK 17–23, if the application attempts dynamic installation, this command exposes it via `UnsupportedOperationException`. On JDK 24+, this flag is unnecessary for disabling because the Security Manager is permanently disabled.

### 2.4 JDK 24 Onward: Permanently Disabled — JEP 486

JEP 486 permanently disables the Security Manager starting in JDK 24. It cannot be enabled at startup, including via `-Djava.security.manager`, `=default`, `=allow`, or a custom class name. The JVM aborts during initialization if the command line attempts to enable it.

Calling:

```java
System.setSecurityManager(new SecurityManager());
```

throws `UnsupportedOperationException` indicating that setting a Security Manager is not supported.

Several API behaviors change once disabled:

- `System.getSecurityManager()` returns `null`.
- `AccessController.doPrivileged` overloads execute the action immediately without creating a legacy Security Manager privilege boundary.
- Certain Security Manager APIs return `null`/`false`, bypass checks, or unconditionally throw exceptions per the updated specification.
- `AccessController.checkPermission` always throws `AccessControlException` under the behavior specified for JDK 24+.
- `Policy.setPolicy` throws `UnsupportedOperationException`.
- `SecurityManager.check...` methods always throw `SecurityException` per JDK 24+ behavior.
- Security Manager-specific system/security properties are ignored; the system policy file `$JAVA_HOME/conf/security/java.policy` is removed.

Because behaviors differ per method, do not assume every method in `java.security` becomes a no-op or throws the exact same exception. Verify the specific APIs your application calls.

### 2.5 Quick Comparison Table

| JDK Line | Status | Meaning for Applications |
|---|---|---|
| JDK 8–16 | Security Manager can be enabled and used under the legacy model. | Policies and custom managers can govern certain Java API operations. |
| JDK 17 | Deprecated for removal; warnings on enable/install. | Begin inventorying and planning migration. |
| JDK 18–23 | Dynamic installation blocked by default; `=allow` temporarily re-enables it. | Use `disallow` to detect dependencies; keep opt-in only during transition. |
| JDK 24+ | Security Manager permanently disabled. | Cannot be enabled; remaining APIs provide no Security Manager sandbox. |

This timeline reflects OpenJDK/JDK behavior; vendors may backport changes or ship builds with variations. When diagnosing production issues, record exact vendor, version, and build number.

## 3. Why Was the Security Manager Removed?

### 3.1 Complexity and Maintenance Cost

The Security Manager has a sprawling surface area, numerous permission types, policy syntax, and check sites threaded throughout JDK libraries. Every API or library change required analyzing permission-check impacts. The mechanism was also hard to reason about and configure accurately in applications with complex class loaders, libraries, and privileged blocks.

### 3.2 Protection Effectiveness No Longer Fits Modern Expectations

The Security Manager is not a complete security boundary against hostile code. It does not mitigate vulnerabilities in the JVM, native code, the kernel, side channels, or application logic bugs. Some APIs lacked corresponding permission checks, while native code can operate beneath Java-level checks.

### 3.3 No Direct Replacement API Inside the JDK

JEP 411 and migration guides state clearly that there is no direct in-JDK replacement API for the Security Manager. Rather than rebuilding a permission-based sandbox inside Java, modern architectures should isolate untrusted code at process and OS/container/VM boundaries while minimizing the privileges granted to those processes.

This does not mean Java security as a whole is turned off. TLS, JSSE, cryptographic providers, keystores, certificate validation, authentication APIs, and other JDK security features continue to exist according to their version and configuration. What was removed is the Security Manager mechanism controlling permissions of code running inside the JVM.

## 4. APIs and Configurations to Locate During Migration

### 4.1 Searching Source Code

Search for these API names and patterns across application code, tests, plugin frameworks, and internal libraries:

```text
java.lang.SecurityManager
System.setSecurityManager
System.getSecurityManager
checkPermission
checkRead / checkWrite / checkConnect / checkExec
java.security.Policy
Policy.setPolicy
AccessController
AccessControlContext
ProtectionDomain
PrivilegedAction / PrivilegedExceptionAction
```

Not every occurrence means the application requires the Security Manager. Code may simply maintain backward compatibility with older environments, or a library may invoke `doPrivileged` without relying on the Security Manager for core enforcement. Classify every call site.

### 4.2 Inspecting Startup Scripts and Deployment Configs

Search for these JVM options and configuration files:

```text
-Djava.security.manager
-Djava.security.manager=allow
-Djava.security.manager=disallow
-Djava.security.policy
-Djava.security.properties
java.policy
java.security
```

Inspect Dockerfiles, entrypoints, systemd units, shell scripts, Helm values, Kubernetes manifests, CI/CD variables, and runtime configs. An application might never call `setSecurityManager` in source yet still enable the manager via JVM options or external policy files.

### 4.3 Inspecting Dependencies and Bytecode

Libraries can install a Security Manager or call related APIs from compiled bytecode. Use `jdeprscan` on JDK 17–23 to find APIs deprecated for removal:

```bash
jdeprscan --for-removal --class-path "libs/*" app.jar
```

This illustrates the command; adjust classpath and syntax for actual artifacts. Run against application JARs and relevant dependencies. Static tools miss reflection, runtime config, and dynamically loaded code.

Combine:

- Source and build script searches.
- Bytecode scanning with `jdeprscan`.
- Dependency tree / SBOM inspection.
- Integration tests on JDK 17–23 with `-Djava.security.manager=disallow`.
- Compatibility tests on JDK 24+.
- Monitoring warnings, exceptions, and code paths when plugins load and execute.

### 4.4 Classifying Dependencies

| Pattern | Risk When Moving to JDK 24+ | Required Action |
|---|---|---|
| Only calls `System.getSecurityManager()` and checks `null` | Continues running, though manager branch is permanently inactive. | Confirm whether the guard branch is still needed; move policies to external boundaries. |
| Only wraps calls in `AccessController.doPrivileged` for compatibility | Action runs directly once Security Manager is disabled. | Verify the action does not rely on a permission boundary; remove legacy API when appropriate. |
| Calls `System.setSecurityManager` | JDK 24+ throws `UnsupportedOperationException`; startup flags enabling manager abort JVM initialization. | Remove manager installation and design off-JVM isolation. |
| Calls `AccessController.checkPermission` to enforce custom policy | May always throw `AccessControlException` on JDK 24+. | Replace with explicit authorization logic in the application or service boundary. |
| Calls `Policy.setPolicy` or uses custom `Policy` | No longer behaves as before; `setPolicy` throws `UnsupportedOperationException`. | Move policy logic to dedicated authorization/configuration systems. |
| Custom `SecurityManager` overriding `check...` | Cannot be installed; no equivalent runtime hook exists. | Isolate plugins/processes and constrain via OS/container/VM controls. |

## 5. Off-JVM Isolation Alternatives

### 5.1 Separating Processes and JVMs

If untrusted plugins or scripts handle sensitive data, execute them in a separate process/JVM. A separate process provides an isolated address space, heap, threads, and lifecycle; however, a separate process under the same OS user and OS privileges can still access resources permitted by the OS.

Thus, separating JVMs is a first step, not a sufficient security boundary on its own. Run the process under a dedicated OS identity, mount only required files, and restrict network, filesystem, and syscalls per platform policy.

### 5.2 Containers and cgroups

Containers can provide:

- Namespaces to isolate process, mount, network, and user views.
- Cgroups to cap CPU, memory, and task/PID counts.
- Dedicated filesystem views and mount allowlists.
- Controlled network policies/namespaces and port exposure.
- Capability sets and seccomp profiles to reduce kernel privileges.

Containers share a kernel with the host. Consequently, they are not equivalent to a virtual machine with its own kernel and should not be the sole boundary for highly hostile workloads. Configure non-privileged execution, drop capabilities, use read-only filesystems where possible, restrict syscalls, keep kernels/runtimes patched, and minimize attack surface.

### 5.3 OS Sandboxing: seccomp, AppArmor, and SELinux

On Linux:

- **seccomp** filters syscalls a process is allowed to invoke, blocking unnecessary syscalls.
- **AppArmor** enforces profiles restricting file access, capabilities, and certain process behaviors by policy.
- **SELinux** uses mandatory access control labels and type enforcement to constrain interactions between processes and resources.

These mechanisms operate at the OS layer, independent of the Java permission model. Use minimal profiles tailored to the application; overly broad profiles provide weak isolation, while overly strict profiles can break startup or functionality.

### 5.4 VMs or microVMs

A hypervisor/VM provides a separate kernel and guest OS, creating a stronger boundary than containers under many threat models. MicroVMs can reduce footprint and boot time compared to traditional VMs, though they still require hardening, guest patching, and virtual device management.

VMs are better suited when running high-risk code, requiring kernel isolation, or enforcing strict tenant boundaries. They carry higher operational, memory, startup, and observability overhead than containers.

### 5.5 Brokered Capabilities / APIs

Rather than granting plugins direct file or network access, the host application can expose a narrow API:

- `readReport(reportId)` instead of full filesystem read access.
- `sendNotification(destinationId, payload)` instead of arbitrary sockets.
- `queryCustomer(customerId)` instead of passing database credentials.

The host validates identity, inputs, authorization, quotas, and auditing before performing the action. This enforces least privilege at the business layer. Plugins receive only needed data and operations, never broad credentials or handles.

## 6. Choosing Boundaries by Risk Level

### 6.1 Selection Matrix

| Trust Level / Workload | Commonly Suitable Architecture | Limits to Remember |
|---|---|---|
| Controlled internal code | Current JVM/process, module/API boundaries, and application/OS least privilege. | Do not treat packages/modules as sandboxes for hostile code. |
| Vetted third-party plugins | Separate process/JVM, dedicated OS user, container/cgroup, network/filesystem allowlists, and broker APIs. | Containers still share the kernel; hardening is required. |
| User-supplied plugins | Per-tenant or per-trust-tier process/container, resource quotas, seccomp/AppArmor/SELinux, and egress policy. | Avoid sharing secrets, writable mounts, or host sockets. |
| Truly hostile code or high-risk tenants | VM/microVM or dedicated sandbox with separate kernel boundary, brokered I/O, and monitoring. | Requires a formal threat model and specialized operations. |

No single choice fits every workload. Base decisions on threat models, data sensitivity, required privileges, shared-kernel risk tolerance, and operational cost.

### 6.2 Do Not Use ClassLoaders as Security Boundaries

ClassLoaders handle class identification and loading, prevent certain namespace collisions, and support plugin lifecycles. They do not restrict OS privileges of loaded classes. Once the Security Manager is disabled, creating a custom class loader does not stop a plugin from reading files the process can read, opening sockets, or invoking native code.

### 6.3 The Java Module System Is Not a Sandbox

JPMS controls module readability, package exports/opens, and encapsulation. It reduces access to internal implementations within the module model, but does not replace OS access control. Any module running in the process still holds the privileges of that process.

### 6.4 Java Agents and Bytecode Instrumentation

Java agents can instrument or transform bytecode to log, block certain APIs, or apply application policies. However, agents run inside the same process and share the same JVM/runtime. Native code, reflection, attach mechanisms, JVM bugs, and uninstrumented API paths can bypass policy enforcement.

Agents are useful for observability, compatibility shims, or targeted functional controls in trusted environments. Never rely on a lone agent as a sandbox against hostile code.

## 7. Plugin Architecture Pattern After Security Manager

### 7.1 Host and Worker Process Model

A common pattern keeps sensitive data and orchestration in the host process while a worker process executes plugins with restricted privileges. Both communicate over IPC with a strict schema.

```mermaid
flowchart LR
    U[User / request] --> H[Host service]
    H --> A[Authentication + authorization]
    A --> B[Broker API / validated input]
    B --> W[Sandboxed worker JVM]
    W --> R[Result over IPC]
    R --> V[Host validates result]
    V --> O[Response]
    W -. constrained by .-> S[OS user, cgroup, seccomp, filesystem/network policy]
```

The host never passes database passwords, cloud credentials, or broad file descriptors to the worker. The worker receives only minimal input and returns results over a validated protocol.

### 7.2 IPC Design

The IPC protocol should include:

- Schema versioning and message size limits.
- Timeouts and cancellation.
- Authentication between host and worker if IPC uses sockets.
- Validation for all inputs and outputs.
- Request rate and concurrency limits.
- Auditing of identity, plugin version, and request ID.
- Rules for handling worker crashes, restarts, and partial results.

Do not accept arbitrary serialized Java objects from untrusted plugins when JSON, Protocol Buffers, or simple structured schemas can be used. Avoid deserialization gadgets and restrict allowed classes/types.

### 7.3 Managing Worker Resources

Workers need caps on:

- CPU quota and maximum execution time.
- Memory limits and appropriate swap policy.
- Process/thread/PID counts.
- File descriptors and connection counts.
- Disk quotas, temporary storage, and log volume.
- Network egress, DNS, and destination allowlists.
- Restart counts and total concurrency.

When a worker exceeds limits, the host must time out, cancel, or restart per policy. Never let a single plugin hold worker slots indefinitely or exhaust host resources.

## 8. Process for Migrating Off the Security Manager

### 8.1 Step 1: Inventory

1. Record JDK vendor, version, and build across all environments.
2. Inspect command lines, startup scripts, container images, and system properties.
3. Search for custom `SecurityManager`, `System.setSecurityManager`, `Policy`, `AccessController`, and `AccessControlContext`.
4. Locate policy files and permission grants.
5. Inspect libraries, plugin frameworks, and compiled dependencies.
6. Document which resource operations legacy policies sought to restrict: files, network, processes, properties, native libraries.

### 8.2 Step 2: Classify Intent

Each usage falls into one of these categories:

- **Runtime permission sandbox:** preventing plugins from accessing resources directly.
- **Business authorization:** deciding whether a user/plugin may read/modify a record or invoke an action.
- **API interception:** blocking or observing a Java API call.
- **Compatibility-only:** libraries calling `getSecurityManager` or `doPrivileged` to support older runtimes.

Each category has a distinct replacement path. Business authorization belongs in the host/service; resource sandboxing needs OS boundaries; instrumentation may use agents if the threat model allows; compatibility-only wrappers can be removed after testing.

### 8.3 Step 3: Test on JDK 17–23

On compatible runtimes, run the application with deprecation warnings and with:

```bash
java -Djava.security.manager=disallow -jar app.jar
```

Verify startup, plugin loading, file/network access, and error handling. If the application only runs when adding `=allow`, flag that dependency for removal before JDK 24.

### 8.4 Step 4: Scan and Test on JDK 24+

- Run `jdeprscan --for-removal` on JDK 17–23 to catch APIs deprecated for removal.
- Run integration/system tests on JDK 24 or later.
- Inspect startup options; remove `-Djava.security.manager` and legacy policy configs.
- Monitor `UnsupportedOperationException`, `AccessControlException`, and branches formerly relying on `getSecurityManager()`.
- Verify file/network/process permissions have moved to OS/container policies or broker APIs.

### 8.5 Step 5: Design New Boundaries

1. Write a threat model: who supplies code, what data it can access, and the impact of compromise.
2. Move untrusted code into a separate process.
3. Run under an unprivileged OS identity.
4. Use minimal filesystem mounts, read-only by default, and dedicated temp directories.
5. Cap CPU, memory, PIDs, and file descriptors.
6. Apply network egress policies, seccomp, and AppArmor/SELinux where appropriate.
7. Use a broker API to expose validated capabilities.
8. Monitor processes, syscall denials, network traffic, and resource exhaustion.
9. Test both valid paths and privilege-escalation attempts.

### 8.6 Step 6: Remove Compatibility Layers

Once confirmed no consumers require the Security Manager:

- Delete custom `SecurityManager` subclasses.
- Remove `System.setSecurityManager` and manager-enabling logic.
- Remove unused policy files and properties.
- Replace `AccessController.checkPermission` with explicit authorization logic where actually needed.
- Remove legacy-only `doPrivileged` wrappers after compatibility impact checks.
- Update operational documentation, startup scripts, and test matrices.

Do not delete `doPrivileged` blindly in bulk. Some libraries maintain compatibility with older JDKs or wrap calls across runtimes; evaluate behavior by specific version and API.

## 9. Compatibility Verification Examples

### 9.1 Detecting Dynamic Security Manager Installation

```java
public final class LegacyBootstrap {
    public static void main(String[] args) {
        if (System.getSecurityManager() == null) {
            System.setSecurityManager(new SecurityManager());
        }
        startApplication();
    }

    private static void startApplication() {
        System.out.println("Application started");
    }
}
```

Behavior across JDK lines:

- JDK 17: installs while emitting a deprecation warning.
- JDK 18–23: throws `UnsupportedOperationException` by default; `-Djava.security.manager=allow` temporarily permits dynamic installation.
- JDK 24+: throws `UnsupportedOperationException` unconditionally; startup flags enabling or allowing the manager fail JVM initialization.

This snippet illustrates a legacy dependency, not a pattern for new code.

### 9.2 Testing `disallow` Mode

```bash
java -Djava.security.manager=disallow -jar app.jar
```

On JDK 17–23, this test detects code that dynamically installs a Security Manager. On JDK 24+, the Security Manager is permanently disabled; primary testing should focus on remaining APIs and startup options used by the application.

### 9.3 Scanning APIs Deprecated for Removal

```bash
jdeprscan --for-removal app.jar
```

Supply a classpath if the application requires external dependencies. `jdeprscan` analyzes bytecode statically; it does not prove whether a code path executes and can miss reflection or string-based configuration. Combine findings with source searches and runtime tests.

## 10. Coordinating Defense-in-Depth Layers

The Security Manager previously centralized certain permission checks inside the Java runtime. When moving to off-JVM isolation, coordinate multiple layers:

| Layer | Goal | Example Controls |
|---|---|---|
| Identity | Define who the process runs as. | Dedicated UID/GID, unprivileged service account. |
| Filesystem | Minimize accessible data and files. | Read-only root, mount allowlists, private temp dirs, file permissions. |
| Network | Restrict inbound/outbound traffic. | Network namespaces, firewalls, egress allowlists, DNS policies. |
| Syscall/kernel | Reduce callable kernel surface. | seccomp, AppArmor, SELinux, capability dropping. |
| Resource | Prevent exhaustion and noisy neighbors. | cgroup CPU/memory/PIDs, ulimits, disk quotas, timeouts. |
| Application API | Expose only required business operations. | Broker APIs, authorization, schema validation. |
| Supply chain | Reduce artifact/dependency risks. | Dependency scanning, signatures/provenance, patching. |
| Observability | Detect anomalous behavior. | Audit logs, process metrics, syscall/network telemetry. |

No single layer replaces the others. For instance, a cgroup memory limit does not block reading secrets; a read-only filesystem does not block network connections; a network policy does not prevent CPU exhaustion. Combine layers according to your threat model.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| JDK 17 removed the Security Manager. | JDK 17 only deprecated it for removal; it still runs with warnings. |
| JDK 18–23 cannot use the Security Manager under any circumstances. | Dynamic installation is blocked by default; `-Djava.security.manager=allow` temporarily allows it during this transition. |
| `-Djava.security.manager=allow` keeps working on JDK 24. | JDK 24 permanently disables it; flags attempting to enable/allow it cause JVM initialization errors. |
| JDK 24 only removed warnings. | The manager cannot be enabled; `setSecurityManager` throws `UnsupportedOperationException`. |
| Every `java.security` API was deleted in JDK 24. | Many APIs remain with changed behavior; Security Manager APIs are scheduled for removal in a future JDK. |
| The Security Manager is a firewall for every action. | It only checks Java API operations with permission checks and is not a complete sandbox. |
| Separate ClassLoaders safely isolate plugins. | ClassLoaders do not restrict OS process privileges. |
| JPMS module boundaries are sandboxes. | The module system governs readability/encapsulation, not process/OS isolation. |
| A Java agent can completely replace the Security Manager. | Agents can instrument some call sites, but do not form a strong boundary against hostile code. |
| Containers always isolate as strongly as VMs. | Containers normally share a kernel; high-risk workloads may need VMs/microVMs or dedicated sandboxes. |
| Disabling Security Manager in JDK 24 means Java is no longer secure. | TLS, crypto, keystores, and many other security APIs remain; only the Security Manager was disabled. |
| Deleting `setSecurityManager` completes migration. | Policies, permission boundaries, startup configs, plugin architecture, and actual runtime behavior must all be updated and tested. |

## 12. Migration and Operations Checklist

### Inventory

- [ ] Record JDK vendor/version/build across all environments.
- [ ] Locate `System.setSecurityManager`, `getSecurityManager`, custom `SecurityManager`, and `checkPermission`.
- [ ] Locate `AccessController`, `AccessControlContext`, `Policy`, and `ProtectionDomain`.
- [ ] Locate `java.security.manager`, `java.security.policy`, and policy files.
- [ ] Inspect dependencies, plugin frameworks, agents, and dynamically loaded code.
- [ ] Document which resource each legacy permission protected.

### Replacement

- [ ] Identify which code is genuinely untrusted and which data requires protection.
- [ ] Move untrusted code to a separate process/JVM.
- [ ] Run workers under an unprivileged OS identity.
- [ ] Restrict filesystem, network, syscalls, and resources.
- [ ] Use a broker API for privileged business operations.
- [ ] Choose containers vs. VMs/microVMs per threat model.
- [ ] Never treat ClassLoaders, JPMS, or lone agents as sandboxes.

### Testing

- [ ] Run tests on JDK 17 to surface deprecation warnings.
- [ ] Run tests on JDK 18–23 with `-Djava.security.manager=disallow`.
- [ ] Run `jdeprscan --for-removal` on application/dependency bytecode.
- [ ] Run integration tests on JDK 24+ without legacy Security Manager flags/policies.
- [ ] Test startup, plugin loading, file/network access, worker crashes, and timeouts.
- [ ] Test privilege-escalation attempts and verify OS/container boundaries actively block them.
- [ ] Log/audit and alert when workers breach quotas or hit access denials.

## 13. References

- [JEP 411: Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411) — deprecation rationale, warnings, and transition phases.
- [JEP 486: Permanently Disable the Security Manager](https://openjdk.org/jeps/486) — behavioral changes starting in JDK 24.
- [The Security Manager Is Permanently Disabled (Java SE 24)](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html) — API details, startup options, and migration.
- [Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/25/migrate/migrating-jdk-8-later-jdk-releases.html) — compatibility guidance and Security Manager removal plan.
- [Secure Coding Guidelines for Java SE](https://www.oracle.com/java/technologies/javase/seccodeguide.html) — access control guidelines and recommendations for isolating untrusted code.

## 14. Key Takeaways

- The Security Manager provided permission-based runtime access control built on `Permission`, `Policy`, `ProtectionDomain`, `AccessControlContext`, and stack inspection.
- JDK 17 deprecated the Security Manager for removal under JEP 411 and emitted warnings when enabled or installed.
- JDK 18–23 disallowed dynamic installation by default; `-Djava.security.manager=allow` served only as a transitional opt-in.
- JDK 24 permanently disables the Security Manager under JEP 486; it cannot be enabled at startup or installed at runtime.
- JDK 24+ returns `null` from `System.getSecurityManager`; `setSecurityManager` throws `UnsupportedOperationException`; several other Security Manager APIs exhibit updated behaviors.
- There is no direct in-JDK replacement API for the Security Manager. TLS, cryptography, and other Java security features remain intact.
- ClassLoaders and JPMS are not sandboxes; Java agents likewise do not establish a strong boundary against hostile code.
- Separating processes/JVMs is a starting point; enforce OS identities, filesystem/network restrictions, cgroups, seccomp, and AppArmor/SELinux per threat model.
- Containers share a kernel; VMs/microVMs may be more appropriate when a separate kernel boundary is required.
- Use brokered APIs and least privilege so workers receive only minimal operations and data.
- Migration requires inventorying source, dependencies, startup flags, and policy files, plus testing across multiple JDK lines.

When upgrading from older JDKs, treat the Security Manager as an architectural dependency requiring deliberate replacement. JDK 17 and JDK 18–23 provide warning and testing windows to uncover legacy code; JDK 24+ no longer enforces Security Manager sandboxing. For plugins or untrusted code, move protection boundaries outside the JVM via process isolation, OS/container/VM controls, and broker APIs. This places access enforcement at layers capable of genuinely constraining the process while keeping the host application and sensitive data outside untrusted workers.
