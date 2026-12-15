# Moving Isolation Requirements to Processes, Containers, and Operating System Permissions

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** Security Manager Disabled.
>
> **Objective:** translate isolation rules previously based on the Java Security Manager into security boundaries enforceable at the **process, container, virtual machine, and operating system** levels; identify risks of continuing to trust `java.policy` or `SecurityManager.checkPermission`; design environments for running untrusted code/plugins, test permissions under a *deny-by-default* model, and upgrade cleanly to maintained JDKs.

**Current status (29/11/2026):** **JEP 486 — Permanently Disable the Security Manager** took effect in **JDK 24**. The Security Manager cannot be re-enabled via `-Djava.security.manager=allow`, `default`, a class name, or legacy startup flags; attempting to do so causes **the JVM to refuse startup**. `System.setSecurityManager(...)` always throws `UnsupportedOperationException`, and `System.getSecurityManager()` always returns `null`. These behaviors are also confirmed by **JDK 27** documentation. Security Manager APIs remain present as **deprecated for removal**, have no sandbox functionality, and are planned for removal in a future Java release.

**Design principle:** no single Java API replaces the entire Security Manager. If you must restrict untrusted software from reading files, making network calls, spawning commands, consuming CPU, or terminating the host, you must **place that software in a separate privilege domain enforced by the OS/container runtime/hypervisor**. A separate process separates faults and lifecycles; **a process running with the same UID, credentials, and filesystem permissions is not yet a strong enough security boundary**.

## 1. From In-JVM Permission Checks to OS-Enforced Boundaries

In the legacy model, the Security Manager could check sensitive actions such as reading files, opening network connections, or calling `System.exit`. A policy file granted permissions by code source/protection domain **inside a single JVM**.

As of JDK 24, that model **can no longer be used as a permission-enforcement mechanism**:

```text
LEGACY MODEL — only to identify systems needing migration
┌────────────────────────── Single JVM ───────────────────────────┐
│  Trusted app          Untrusted plugin/JAR                      │
│         │                     │                                 │
│         └──── SecurityManager / code-source Policy ─────────────┤
│                          (no longer functional in JDK 24+)      │
└─────────────────────────────────────────────────────────────────┘

NEW MODEL — multi-layer enforcement
                    Trusted app/orchestrator
                              │
                      Controlled API/IPC
                              │
        ┌───────────────┴────────────────────┐
        │                                    │
   Worker process A                     Worker process B
   UID/credentials A                    UID/credentials B
   read-only mounts                     read-only mounts
   CPU/RAM/PIDs limits                  CPU/RAM/PIDs limits
   egress policy                        egress policy
        │                                    │
        └────────── OS kernel / VM boundary ──┘
```

In the new model, the **kernel/namespaces/ACLs/seccomp/mandatory access control**, or a hypervisor for higher isolation, enforces the policy. The Java application must still perform **authentication and business authorization**; OS boundaries do not inherently know which rights belong to a tenant, user, or job.

### 1.1. Why must Java bytecode from plugins be treated as potentially harmful code?

A plugin running in the same JVM can typically:

- Read process resources accessible to the OS user (unless separate restrictions apply).
- Access many Java APIs, call native code as permitted by the runtime, and hold onto references passed to it.
- Crash the entire process via `System.exit`, `Runtime.halt`, OOM, or thread/memory exhaustion.
- Interact with configuration, environment variables, secrets, or files mounted into the process.
- Abuse network connections, database resources, or downstream credentials already held by the host.

**`ClassLoader`, Java modules, custom `ProtectionDomain`s, or separate package names do not create an OS sandbox.** JPMS provides API encapsulation and strong encapsulation controls, but does not replace OS file read permissions, outbound network policies, or quotas.

## 2. Exact Behavior of JEP 486 on JDK 24+

| Legacy feature/mechanism | Behavior on JDK 24–27 | Migration implication |
| --- | --- | --- |
| `-Djava.security.manager=allow` | **JVM startup error**, not downgraded to a warning | Remove from all startup flags |
| `-Djava.security.manager=default`, class name, or empty value | **JVM startup error** | Do not search for syntax to re-enable |
| `System.setSecurityManager(...)` | Always throws `UnsupportedOperationException` | Drop runtime custom-manager installation |
| `System.getSecurityManager()` | Always returns `null` | `if (sm != null) check...` no longer acts as a permission guard |
| `AccessController.doPrivileged(...)` | Runs action immediately, **no privilege elevation/reduction** | Do not use as an isolation boundary |
| `AccessController.checkPermission(...)` | Always throws `AccessControlException` | Cannot be used as a custom permission engine |
| `SecurityManager.check*` if called directly | Throws `SecurityException` per disabled API | Do not replace with `new SecurityManager().checkRead(...)` |
| `Policy.setPolicy(...)` | Throws `UnsupportedOperationException` | Java permission policies can no longer be installed |
| `Policy.getPolicy()` | Policy grants no permissions | Must not be treated as an OS denial policy |
| `java.security.policy` | Legacy property no longer used to control permissions | Remove obsolete policy configs |
| `$JAVA_HOME/conf/security/java.policy` | **Removed** from the JDK | Do not copy legacy policy into runtime images |
| Traditional RMI remote code downloading | Default mechanism removed along with Security Manager | Audit remote code-loading paths |

**Distinction:** the `java.security` file used to configure JDK **security providers/algorithms** is **not the same** as the legacy `java.policy` file. JEP 486 does not remove standard cryptographic APIs such as TLS, JCA/JCE, `KeyStore`, `Signature`, or `Permission` as a data structure; it removes **the ability to use Security Manager to enforce permissions**.

### 2.1. Testing startup flags with a real JDK

```bash
java --version

# NOT a production command: only to observe JDK 24+ behavior.
java -Djava.security.manager=allow -version
```

On JDK 24+, the second command will **fail during VM initialization**, with a message similar to:

```text
Error occurred during initialization of VM
java.lang.Error: A command line option has attempted to allow or enable
the Security Manager. Enabling a Security Manager is not supported.
```

There is no supported option to turn this error into a warning or restore the Security Manager sandbox. A `System.setSecurityManager` call in source code provides no protection either; it throws at runtime.

### 2.2. Do not misinterpret deprecation status

- **JDK 17 / JEP 411:** Security Manager was deprecated for removal; some legacy configs could still work on intermediate JDKs.
- **JDK 24 / JEP 486:** the mechanism is **permanently disabled**, even though old code still compiles because the API classes have not been deleted yet.
- **JDK 25–27:** documentation continues to confirm the Security Manager cannot be enabled; APIs exist solely to reduce transition breakage and may be removed in the future.

Therefore, **do not write new code based on `java.security.Permission` and `AccessController` to sandbox code**. That is a legacy direction incompatible with modern JDK requirements.

## 3. Mapping Each Isolation Requirement

Start from the **business security requirement**, not by looking for an API with a similar name.

| Requirement previously addressed by legacy Java policy | Current boundary to use | What must be verified |
| --- | --- | --- |
| Plugin may only read one input directory | **Dedicated UID/GID, ACL/permissions, read-only bind mount** | Plugin cannot read secrets, home directories, or paths outside the mount |
| Prevent writing to source/config and system files | **Read-only root filesystem**, dedicated scratch area, and OS DAC/MAC | Writes to unpermitted paths fail |
| Allowed to call only specific endpoints | **Network namespace/egress policy/firewall**, minimal network credentials | Connections to metadata services, internal databases, or disallowed Internet fail |
| Forbidden from running sensitive OS commands | **Separate process, syscall filtering (seccomp), capabilities, AppArmor/SELinux** | Exec/process injection paths are blocked by appropriate OS policies |
| Prevent `System.exit` from terminating the host | Run plugin in a **separate worker process/container** | Worker exits; parent simply receives exit status and continues |
| Prevent exhausting RAM/CPU/threads | **cgroups/container CPU, memory, PIDs limits**, deadline/timeout | Overloading workloads are throttled and do not topple the host |
| Prevent reading main service secrets | **Different OS principal, scoped credentials, secrets not mounted/passed** | Worker cannot see parent's tokens/credentials |
| Isolate tenant code | **Processes/containers by trust tier**, VM/microVM if needed | No unintended shared filesystem, keys, network, or tenant state |
| Control business permissions (accessing invoices) | **AuthN/AuthZ in application/service/API gateway** | Users cannot read another tenant even if the OS permits the process to read the DB |
| Monitor/quarantine malicious plugins | **Orchestrator, audit events, logs, restart policy, image scanning** | Denied behavior is detected, blocked, and can be rolled back |

**There is no 1:1 mapping for every legacy permission.** The old mechanism could grant rights to **a JAR inside a JVM**; OSes normally grant rights to a **process/UID/container**. To give code A and code B different privileges, **separate them from the same process**, then assign separate credentials and policies.

## 4. Choosing Trust Boundaries by Threat Model

Before choosing between a process and a VM, answer these questions:

1. **Who owns the code?** A team-built plugin, an audited third-party library, a customer-uploaded script, or a program from the Internet?
2. **What can an attacker modify?** Input contents, plugin logic, native libraries, runtime image, requests, environment?
3. **What assets need protection?** API keys, DB credentials, customer documents, host filesystem, VPC network, service availability?
4. **Which privileges must be restricted?** File read/write, network egress, execution rights, CPU/RAM, wall-clock time, shared memory, syscalls?
5. **What is the blast radius of a sandbox escape?** Losing one request, one container, one node, or accessing multi-tenant data?
6. **How is recovery handled?** Timeout, killing/restarting worker, auditing, credential revocation, artifact rollback?

### 4.1. Isolation tier comparison table

| Tier | Mechanism | Suitable for | Weaknesses to know |
| --- | --- | --- | --- |
| **Same JVM** | API boundaries, modules, classloaders | **Trusted code**, plugins controlled by your team | Not a sandbox for actively malicious code; shares process/UID/secrets |
| **Separate process, same UID** | Isolated IPC and lifecycle | Isolating crashes, timeouts, basic resource accounting | Shares filesystem rights and credentials unless configured further |
| **Separate process, separate UID/GID** | OS DAC/ACL, cgroups/limits, network policies | Moderately untrusted workers with proper OS policies | Must design filesystem, syscalls, credentials, and network; still shares kernel |
| **Hardened container** | Namespaces + cgroups + seccomp + MAC + read-only mounts | Many backend workloads and batch jobs | **Not a VM**; shares host kernel, misconfigurations can widen access |
| **Dedicated VM/microVM** | Hypervisor + guest OS + cross-layer policies | Strongly untrusted code, high-risk multi-tenant hosts | Higher image/startup/operational cost; still requires in-guest configuration |
| **Managed isolation/sandbox service** | Runtime/worker pool with contracts and auditing | Multi-team shared platforms | Must verify trust model, egress, data retention, and isolation guarantees |

**Risk-based recommendation:** completely untrusted plugin code should not be “sandboxed” with only a classloader or a `ProcessBuilder` running under the main application's UID. For hostile multi-tenant environments, consider a VM/microVM or an audited dedicated sandbox combined with OS policies and breakout testing.

## 5. Another Process Alone Is Not Enough: Lifecycle Separation Differs from Privilege Separation

Suppose a Java application calls:

```java
new ProcessBuilder("java", "-jar", "untrusted-plugin.jar").start();
```

This is **process separation**, preventing the plugin from directly calling `System.exit` to kill the parent JVM; however, the child process **inherits the user identity and many environment variables by default**, and can read/write files that user is permitted to access. Thus it is **not a complete security sandbox**.

### 5.1. Java 24 example: separating a worker and enforcing a timeout

This example illustrates **process orchestration**, without pretending Java APIs provide a sandbox. Run only a worker demo you trust yourself; OS/container policies must still be configured **externally**.

**File:** `WorkerProcessDemo.java`

```java
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

public class WorkerProcessDemo {
    public static void main(String[] args) throws Exception {
        boolean windows = System.getProperty("os.name")
                .toLowerCase().contains("windows");
        String executable = windows ? "java.exe" : "java";

        String javaPath = Path.of(System.getProperty("java.home"),
                "bin", executable).toString();

        ProcessBuilder pb = new ProcessBuilder(
                javaPath,
                "-Xmx128m",
                "-cp",
                System.getProperty("java.class.path"),
                "ExampleWorker"
        );

        // Avoid blocking pipes if the worker writes output (this demo discards output).
        pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        pb.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process child = pb.start();
        boolean completed = child.waitFor(5, TimeUnit.SECONDS);

        if (!completed) {
            child.destroyForcibly();
            child.waitFor();
            throw new IllegalStateException("Worker timeout");
        }
        if (child.exitValue() != 0) {
            throw new IllegalStateException(
                    "Worker failed with exit=" + child.exitValue());
        }
        System.out.println("Worker completed successfully");
    }
}

class ExampleWorker {
    public static void main(String[] args) {
        long total = 0;
        for (int i = 0; i < 1000; i++) {
            total += i;
        }
        if (total != 499500) {
            System.exit(3);
        }
    }
}
```

Practice:

```bash
javac --release 24 WorkerProcessDemo.java
java WorkerProcessDemo
```

Expected output:

```text
Worker completed successfully
```

**Safety limitations:** the example above only proves **a worker runs in another process and the parent enforces a timeout**. It **does not** apply a separate UID, block network access, hide env secrets, or configure cgroups. Do not copy it verbatim to execute bytecode uploaded from the Internet under the server's user.

**In production**, have a **job runner/container orchestrator** spawn workers with their own identity and policies. The Java parent simply sends structured requests over IPC or a queue, receives validated results, tracks deadlines, and kills the worker when needed. Spawning a separate process with the same UID while passing all parent tokens fails the isolation goal.

### 5.2. Restricting IPC between parent and worker

A minimal secure protocol requires:

- **Fixed message schema**: do not pass arbitrary Java serialized objects without an evaluated trust boundary; use JSON/Protobuf/CBOR with limits and validation.
- **Input size/CPU/time quotas**: byte counts, concurrent task counts, object depth, total RAM, deadlines.
- **Worker authentication**: local socket/mTLS/service identity per policy; do not trust every process in the same network namespace.
- **Explicit output allowlist**: accept only results matching valid types/formats; never load classes or execute commands returned by the worker.
- **Separated secrets**: do not pass the parent's environment or system-wide DB credentials to the worker.
- **Audit trace**: record `requestId`, `tenantId`, `workerId`, image digest, timestamps, and outcomes without logging secret data.
- **Kill/restart**: the worker can crash/OOM or be killed without corrupting the main process's state.

```text
Trusted API
   │ (authorize, validate request)
   ▼
Job queue / IPC
   │
   ▼
Isolated worker
   │
   ├── dedicated input, read-only
   ├── output to dedicated area
   ├── no host credentials
   ├── OS/namespace/cgroup/network controls
   └── deadline + logs
   │
   ▼
Result validation + policy check
   │
   ▼
Application/DB
```

## 6. Granting OS Permissions Instead of Java `.policy`

### 6.1. Linux: UID/GID and file permissions

Instead of “allowing JAR A to read file X” via `java.policy`, create a **dedicated OS principal for the worker** and grant permissions following **least privilege**:

- The worker runs under a non-root UID/GID belonging to no sensitive privileged groups.
- Parent and worker have separate **home directories** and **secrets**, with distinct ownership/ACLs.
- The worker sees only selected input via a read-only bind mount or controlled copy.
- Output is written to a dedicated directory with a quota; the parent validates it before ingestion.
- Do not mount `/var/run/docker.sock`, host root, SSH keys, full-privilege service-account tokens, or host `/proc`.
- Linux namespaces, cgroups, seccomp, and SELinux/AppArmor provide different enforcement layers: no single layer replaces the rest.

**Note:** OS file permissions do not understand “which JAR reads the file”; all code in the **same process running under the same UID** typically shares those OS permissions. That is why process/identity separation is required when distinct permissions are needed between a plugin and the host.

### 6.2. Linux mechanisms solve different problems

| Tool | Primary control | Does not solve alone |
| --- | --- | --- |
| **UID/GID, mode bits, ACLs** | Permissions on file/process objects | Network egress or global resources |
| **Mount namespace + read-only mount** | Which filesystems are visible and writable | Network access or mistakenly mounted secrets |
| **User namespace** | Maps container user privileges to the host | Access exposed via bind mounts |
| **Network namespace + firewall/CNI policy** | Reachability and outbound destinations | Correctness of business authorization |
| **cgroups** | Memory, CPU, PIDs, and accounting | Blocking file access, syscalls, or exfiltration |
| **seccomp** | Allowing/denying **syscalls** | Typically not fine-grained path/domain ACLs |
| **SELinux/AppArmor** | Label/profile-based Mandatory Access Control | Completely replacing service/user authentication |
| **`no_new_privs`, capability dropping** | Reduces privilege escalation or capability usage | Automatically blocking all dangerous syscalls without a profile |

**Do not treat seccomp as a list of “which domains may be accessed”**: seccomp filters syscalls, while network policy requires firewalls, namespaces/CNI egress, or equivalent layers.

### 6.3. Windows and macOS

- **Windows:** use separate users/Restricted Tokens, file ACLs, **Job Objects** to monitor/limit processes, and **AppContainer** or sandbox primitives suited to the trust level, combined with firewall policies.
- **macOS:** apply **App Sandbox**, filesystem and network permissions via entitlements/profiles suited to the deployment; separate processes/users where needed.
- **When targeting multiple OSes:** do not copy Linux `--cap-drop` or seccomp flags to Windows; pick enforcement native to each OS and test accordingly.

## 7. Docker Example: Running a Java Worker with Narrow Privileges

**Conditional template only**, assuming an existing Docker image `example/java-worker:1.0` containing a trusted application at `/app/worker.jar` capable of running as UID 10001. The command uses **Linux Docker Engine**, not Windows containers. Running the command successfully is not proof that a threat model is complete.

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --cap-drop=ALL \
  --security-opt no-new-privileges=true \
  --network none \
  --memory=512m \
  --cpus=1 \
  --pids-limit=128 \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  example/java-worker:1.0 \
  java -Xmx256m -Djava.io.tmpdir=/tmp -jar /app/worker.jar
```

### 7.1. Effect and limits of each option

| Option | Effect | Notes |
| --- | --- | --- |
| `--user 10001:10001` | Does not run the Java process as root inside the container | Ensure the image/volumes allow this UID to read the app/JDK and write where required |
| `--read-only` | Read-only root filesystem | Writes are still possible to separately mounted volumes/tmpfs |
| `--cap-drop=ALL` | Drops granted Linux capabilities | Test whether the app truly requires any specific privilege |
| `--security-opt no-new-privileges=true` | Prevents privilege escalation via certain exec mechanisms | Does not itself block all syscalls/networking |
| `--network none` | Provides no regular network interfaces other than loopback | If the worker needs specific APIs, configure a controlled egress allowlist instead of opening everything |
| `--memory=512m` | Caps container memory | The JVM also uses native memory, metaspace, threads; `-Xmx` must leave headroom |
| `--cpus=1` | Caps CPU | Does not replace a wall-clock deadline |
| `--pids-limit=128` | Limits process/thread count via PID accounting | Tune for actual JVM thread count |
| `--tmpfs /tmp:...` | Temporary scratch memory/filesystem with quota | `noexec` can affect libraries/agents needing to execute files from `/tmp` |

**Operational note:** replace `example/java-worker:1.0` with an organization-owned image and enforce **digest/vulnerability scanning**. Do not treat image tags as immutable identifiers. If the worker needs input, mount **only the required file/directory** read-only rather than exposing the entire host filesystem.

### 7.2. Cases where a container is still insecure

- `--privileged`, `--network host`, `--pid host`, or `--cap-add=SYS_ADMIN` strip away multiple isolation layers.
- Mounting the Docker/CRI socket or host filesystem into the container can let the container manage/touch host resources.
- A worker given the same **database master password** as the main service can still cause damage via the database despite filesystem restrictions.
- Without **egress restrictions**, the worker can call internal APIs, cloud metadata endpoints, or exfiltrate data.
- Containers and the host **share a kernel**, so kernel/runtime bugs can cross the boundary; use VMs/microVMs for higher trust requirements.
- Unpatched images or unnecessary debugging tools/binaries expand the attack surface.

## 8. Kubernetes: Hardening a Job for Untrusted Code

A Pod/Job created strictly for short-lived processing is a better model than loading untrusted JARs into the main server JVM. The example below assumes `registry.example/worker:1.0` exists, starts without root, and **needs no network**.

**Reference `Job` configuration example (Linux):**

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: java-isolated-worker
spec:
  backoffLimit: 0
  ttlSecondsAfterFinished: 300
  template:
    metadata:
      labels:
        app: java-isolated-worker
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: worker
          image: registry.example/worker:1.0
          command: ["java", "-Xmx256m", "-jar", "/app/worker.jar"]
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: "64Mi"
```

**Explanation:** the Pod `securityContext` sets UID, non-root, and seccomp; the container `securityContext` blocks privilege escalation, drops capabilities, and sets a read-only root FS. `resources.limits` caps CPU/memory; `automountServiceAccountToken: false` avoids injecting Kubernetes API credentials into the worker. The `Job` sets `backoffLimit: 0` to avoid endlessly retrying an unsafe task and sets a TTL for cleanup per policy.

**However, this YAML does not lock down network egress by itself.** If the cluster must deny all ingress/egress for the worker, add a separate **NetworkPolicy** in the **same namespace**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: java-isolated-worker-deny-network
spec:
  podSelector:
    matchLabels:
      app: java-isolated-worker
  policyTypes:
    - Ingress
    - Egress
```

With no `ingress` or `egress` rules, the policy permits no connections for the selected Pod. **Requires a CNI/network plugin supporting NetworkPolicy**, and you must check **other NetworkPolicies that might add allowed paths** (policies are additive); do not treat the policy as a host firewall for every protocol. It may block DNS, metrics, or callbacks; if networking is needed, design a controlled allowlist and test in a real cluster.

### 8.1. Pod Security Standards do not replace NetworkPolicy

The Kubernetes **Restricted Pod Security Standard** mandates requirements such as non-root, `allowPrivilegeEscalation: false`, dropping `ALL` capabilities, and seccomp `RuntimeDefault/Localhost`. However:

- **Admission** enforces/validates Pod security policy; it does not create deny-all network egress.
- `readOnlyRootFilesystem` should be set explicitly as needed; do not infer from the name “Restricted” that every root FS is read-only.
- Secret volumes, RBAC, ServiceAccounts, egress, and host policies must be checked separately.
- The container image must support the UID, file permissions, read-only filesystem, and writable `/tmp`; otherwise the workload will fail even with sound security policies.

## 9. Protecting Secrets and Shared Resources

**A security boundary is only as strong as the privileges handed to the worker.** If a worker holds a token able to read all tenant data, being unable to read `/etc/passwd` does not protect tenant data.

### 9.1. Separating machine and application identities

- The main service and the worker **must not share a cloud service account** if their access scopes differ.
- Each job/tenant receives only **short-lived credentials with specific audience/scope**, when truly necessary.
- Do not bake credentials into image layers, command-line args, job annotations, or logs.
- Disable auto-mounting of unused credentials; audit inherited file descriptors/environment variables when using `ProcessBuilder`.
- Data store: enforce **authorization at the API/SQL/row-level policy layer**, not just network reachability.
- Revocation/rotation: a worker may exit while an old token stays valid; configure appropriate TTLs/revocation.

### 9.2. Allow files and network strictly per problem scope

Example of an image-conversion worker needing no Internet access:

```text
Input:    a validated image file, mounted read-only
Output:   a dedicated result directory, 100 MiB quota
Network:  deny all
CPU:      1 core quota
RAM:      512 MiB limit
Time:     30 seconds per job
Identity: dedicated UID, no production credentials
```

The main service **does not** pass the entire `/var/data` tree containing all tenants' data into the worker. After the job finishes, the parent validates the output's size, contents, MIME/type, and permissions before admitting the result into real data.

## 10. Business Authorization Is Still Needed Even with Containers

Some risks cannot be solved solely by a kernel sandbox:

- **SQL injection** in an API called by the worker can access data across tenants.
- **Missing authorization checks** can let a user call an endpoint to read another user's documents.
- **SSRF** through a backend proxy with broad network access even though the worker has no direct network.
- **Logic bugs** in the application can corrupt data even when all processes run non-root.
- **Credential reuse** across tenants lets a worker call valid APIs out of scope.

Therefore, migrating legacy Java policies to the OS must be paired with:

1. Caller and service identity authentication.
2. Explicit authorization by tenant/resource/action.
3. Schema-based input/output validation.
4. Egress filtering, denying metadata endpoints, and allowing only mandatory API destinations.
5. Short-lived token scopes, rate limits, auditing, and anomaly detection.
6. Breakout testing from the perspective of a plugin or least-privilege user.

**An OS sandbox does not replace writing secure code; application authorization does not replace an OS sandbox.** Both layers work together in defense-in-depth.

## 11. Auditing Legacy Security Manager Configurations

Cases to look for in code and deployments:

| Indicator | Risk in JDK 24+ | Remediation |
| --- | --- | --- |
| `-Djava.security.manager=allow/default` | **JVM errors immediately at startup** | Remove flag and change architecture |
| `-Djava.security.manager=com.vendor.Manager` | **JVM startup error** | Remove manager, analyze the permission logic it enforced |
| `System.setSecurityManager(...)` | `UnsupportedOperationException` | Remove call; do not use a custom Manager |
| `System.getSecurityManager()!=null` | Always **false** | Do not use as a condition governing data protection |
| `AccessController.doPrivileged` | Creates no extra permissions or sandbox | Upgrade libraries, remove obsolete wrappers |
| `Policy.setPolicy`, `java.security.policy` | No longer effective or throws error | Split policies into OS and application layers |
| `checkPermission`/custom `ProtectionDomain` | May **always deny** or no longer perform prior role | Rewrite permission model via authZ/OS |
| `SecurityException` used solely as “permission denied” | Other APIs may no longer throw it via Security Manager | Test actual denials at OS/application levels |
| RMI remote class downloading | Default mechanism was removed | Move to deploying verified artifacts; never auto-load unknown code |
| Java sandbox for scripts/tenants | No boundary left inside the JVM | Separate worker process/container/VM with distinct privileges |

### 11.1. Search actual configs, not only source code

In a repository **owned by your team**, search for literals:

```bash
grep -R -n -E 'java\.security\.manager|java\.security\.policy|SecurityManager|AccessController|Policy\.setPolicy' \
  ./src ./scripts ./deploy
```

The paths `./src`, `./scripts`, `./deploy` are **examples** and must match your actual repository. On Windows/PowerShell, `Select-String` can be used. Also inspect Helm values, Dockerfiles, Kubernetes manifests, systemd units, IDE launchers, Maven/Gradle test JVM arguments, `JAVA_TOOL_OPTIONS`, and `JDK_JAVA_OPTIONS`.

**Do not dump the entire production environment** to logs just to hunt for options; it may contain tokens/credentials. Only read and report relevant keys/config entries.

### 11.2. Finding deprecated APIs with `jdeprscan`

In an environment with JDK 24:

```bash
# Scan an application/JAR you are authorized to analyze for Java SE APIs marked for removal.
jdeprscan --for-removal --release 24 app.jar

# If dependencies are not yet on the analysis classpath:
jdeprscan --for-removal --release 24 \
          --class-path "lib/*" app.jar
```

`jdeprscan` is a **static scanner**: it finds direct bytecode references and cannot guarantee detecting reflection, code generation, JARs nested inside fat JARs, or runtime-loaded plugins. Oracle advice also notes `jdeprscan` can run on JDK 17–23 for historical surveying, but current upgrade paths still must test directly on **JDK 24+** and updated source/dependencies.

Do not treat `jdeprscan` as a permission enforcer; it only informs code fixes. If `SecurityManager` appears in a maintained library, look for a release that dropped the dependency; avoid using reflection or config tricks to “restore” the sandbox.

## 12. Negative Testing: How Do You Know the Boundary Actually Enforces Rights?

**A service still running does not mean the sandbox is secure.** You must execute **denial** tests in a test environment with scoped, simulated resources.

| Test | Expected if policy is correct | What to observe |
| --- | --- | --- |
| Worker reads file outside input mount | Permission denied / file does not exist in namespace | Exit status and OS audit |
| Worker writes to read-only root filesystem | Write fails | Image layer unchanged |
| Worker tries calling Internet/metadata endpoint | Connection refused or times out per policy | Egress logs, firewall/network policy |
| Worker spawns excessive threads/processes | Hit by PIDs/cgroups limit | Container events; host unaffected |
| Worker exceeds RAM quota | OOM/kill **inside sandbox** per policy | Job failure; parent and cluster stay healthy |
| Worker loops forever | Killed by deadline/timeout | No lingering process tree/held resources |
| Worker calls `System.exit(1)` | Only the worker stops | Parent handles job failure; server stays up |
| Worker presents under-privileged token | API/DB rejects | No cross-tenant data leaked |
| Worker alters input/output path outside allowlist | Rejected by validation/OS policy | No traversal/symlink escape |
| Image/worker restart | Credentials revoked/time-bounded | Out-of-scope tokens cannot be reused |

**For containers**, run negative tests using the exact production image, namespace, service account, Linux security context, and network policy. Test per-tenant/job requirements as well as fail-open misconfigurations.

### 12.1. Design mistakes easily overlooked

- Testing file permissions only via `Files.isReadable` — results can differ; test actual operations inside the sandbox namespace.
- Relying on path normalization while ignoring symlinks/hardlinks, race conditions, and mount behavior.
- Monitoring only container CPU/RAM metrics without setting wall-clock deadlines and process cleanup.
- Running the application as root in the container and trusting `readOnlyRootFilesystem` is enough.
- Defining a deny-all `NetworkPolicy` in YAML when **the cluster CNI does not enforce network policies**.
- Using the same UID and mounting parent secrets into the worker while calling it a sandbox.
- Testing only `java --version` in the worker without testing filesystem/network code paths.
- Keeping an “old JDK with Security Manager” indefinitely instead of building new isolation.

## 13. Phased Migration Roadmap

### Phase A — Inventory and threat-model definition

1. Identify software running at **different trust levels**: plugins, uploaded scripts, templates, tenant code, build jobs, documents processed by native libraries.
2. Audit legacy flags, Java policy files, `System.setSecurityManager`, `AccessController`, and custom security hooks.
3. Categorize each legacy permission into **file/network/process/secret/authZ/resources**.
4. Identify assets, data classification, user/tenant trust, and compromise impact if a worker is taken over.

### Phase B — Boundary and enforcement design

1. Move untrusted code into a worker process, container, or VM per the threat model.
2. Provision **dedicated OS users/service accounts**, required mounts, and minimal credentials.
3. Deny network egress by default, explicitly opening only truly needed endpoints; protect metadata/management planes.
4. Apply CPU/RAM/PIDs/disk/time limits; design controlled deadlines/kills/retries.
5. Define an IPC protocol with clear schemas, authentication, auditing, and result validation.
6. Retain only JDKs/security providers receiving vendor security patches.

### Phase C — Migration and verification

1. Remove Security Manager-enabling JVM flags that cause startup errors.
2. Replace custom permission checks with **application authorization** and **OS policies**.
3. Upgrade libraries that still depend on `SecurityManager`, `Policy`, and `AccessController`.
4. Test the sandbox on JDK 24+ as well as newer target JDKs; no preview flags needed.
5. Execute negative tests for filesystem, network, subprocesses, credentials, quotas, exit, and replay.
6. Benchmark process/container startup, IPC, memory, CPU, concurrency, and p95/p99 costs; adjust pools and limits as needed.

### Phase D — Release and operations

1. Deploy canary with audits/alerts for deny events and unusual egress.
2. Monitor timeouts, OOMs, container restarts, policy violations, and business results.
3. Pin/scan images, rotate credentials, and update kernels/container runtimes/JDKs regularly.
4. Never infinitely auto-retry untrusted jobs; handle duplicates/replay and idempotency.
5. Ensure kill switches, rollbacks, and playbooks exist for sandbox breakouts or leaked tokens.

## 14. Common Misconceptions

| Misconception | Why it is wrong | Proper practice |
| --- | --- | --- |
| “JDK 24 only warns about Security Manager; `allow` still works.” | JEP 486 **rejects VM startup** when attempting to enable | Remove flag and migrate isolation |
| “`java.policy` still blocks permissions if placed at the right path.” | Legacy policy is disabled and the system file was removed | OS filesystem permissions + sandbox |
| “JDK 27 completely deleted the `SecurityManager` class.” | APIs remain deprecated for removal per docs, yet **non-functional** | Do not write new code using these APIs |
| “`System.getSecurityManager()==null` proves the app is safe.” | It is **always null** | Test real OS/worker isolation |
| “Wrapping operations in `doPrivileged` restricts plugin privileges.” | Simply executes the action; enforces no policy | Move to OS-enforced boundaries |
| “A separate `ClassLoader` suffices to sandbox code from the Internet.” | Shares UID/process/secrets; no OS isolation | Separate worker process/container/VM |
| “`ProcessBuilder` creates a complete sandbox.” | Child inherits parent's user/env/capabilities by default | Use separate identity and OS enforcement |
| “Containers have no network by default.” | Many runtimes permit outbound networking by default | Verified egress deny/allowlist |
| “A deny-all `NetworkPolicy` always works on every cluster.” | Depends on CNI and other policies that may add allow rules | Test actual enforcement |
| “`--read-only` prevents the worker from reading secrets.” | Read-only blocks writes, not **reading** mounted secrets | Do not mount secrets into workers or use separate ACLs |
| “Enabling `--privileged` helps FFM/Java run more compatibly.” | Expands attack capabilities, not a standard solution | Grant exact needed permissions; use supported JDKs and APIs |
| “OS quotas automatically solve authZ between tenants.” | Cgroups cap resources; they do not check business rights | Enforce tenant/identity at API and DB layers |
| “VMs are completely immune.” | VMs can still have vulnerabilities and weak configs | Harden guest/hypervisor, patch, test |

## 15. Exercises and Practical Scenarios

**Exercise 1 — JDK 24 status.** State the result of running `java -Djava.security.manager=allow -version`, calling `System.getSecurityManager()`, and calling `System.setSecurityManager(...)`. Why can't you “keep an old policy file and re-enable it later”?

**Exercise 2 — Translating file permissions.** Previously a plugin could read only `/data/tenant-A/in`. Sketch a worker process model under a separate UID with read-only input mount and an output directory; attempting to access `/data/tenant-B` must fail.

**Exercise 3 — A process is not a sandbox.** Run `WorkerProcessDemo` and explain what is separated (PID/lifecycle) vs. what is not separated (UID/env/network/filesystem). Propose how to run the worker inside a container with dedicated privilege policies.

**Exercise 4 — Docker hardening.** Analyze every flag in the Docker example. If you drop `--network none`, `--cap-drop=ALL`, or `--read-only`, what risks emerge? Verify whether the app runs with scratch tmpfs and an appropriate `-Xmx`.

**Exercise 5 — Kubernetes.** Apply the `Job` model in section 8 and `NetworkPolicy` to a mock workload; verify CNI enforces egress deny, the ServiceAccount token is not mounted, and non-root and read-only FS are effective.

**Exercise 6 — Protecting secrets.** A worker runs non-root yet receives the parent's full `AWS_SECRET_ACCESS_KEY` and database admin credentials. Is the system sufficiently isolated? Propose token scoping/TTL and a separate API broker.

**Exercise 7 — Handling output files.** An untrusted worker writes a JSON file and returns its path to the parent. Why must the parent validate file bytes/schema/size and defend against symlinks/path traversal/TOCTOU rather than opening arbitrary paths?

**Exercise 8 — Business authentication/authorization.** A user calls an API asking a worker to process another tenant's invoice. The worker's container is tightly locked down; what checks are still missing at the gateway and data service?

**Exercise 9 — Scanner.** Run `jdeprscan --for-removal --release 24` on your own application's JAR, combined with scanning launch scripts/dependencies. Classify what requires source edits vs. runtime architecture changes.

**Exercise 10 — Choosing VM/microVM.** A grading platform lets thousands of users upload arbitrary Java code to run. Why shouldn't you share a JVM/classloader? Design an execution model using quota-enforced workers, OS/VM isolation, network restrictions, auditing, and cleanup.

## 16. Official and Currently Applicable References

1. [OpenJDK JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): decision to disable the Security Manager as of JDK 24, goals, and API changes.
2. [Oracle JDK 24 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/24/security/security-manager-is-permanently-disabled.html): behavior tables for `System`, `AccessController`, `Policy`, startup errors, migration scenarios, and process/container/VM isolation.
3. [Oracle JDK 27 — The Security Manager Is Permanently Disabled](https://docs.oracle.com/en/java/javase/27/security/security-manager-is-permanently-disabled.html): cross-reference confirming it remains impossible to enable on newer JDKs; APIs remain deprecated for removal.
4. [OpenJDK JEP 411 — Deprecate the Security Manager for Removal](https://openjdk.org/jeps/411): historical context for understanding migration goals; do not use as instructions to enable a legacy sandbox.
5. [Oracle JDK 27 — Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html): confirms no replacement API and guidance for moving away from Security Manager.
6. [Oracle JDK 24 — `jdeprscan` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeprscan.html): scanning static references to APIs deprecated for removal.
7. [Docker CLI — `docker container run`](https://docs.docker.com/reference/cli/docker/container/run/): flags for user, read-only root FS, capabilities, security options, networking, and resource limits.
8. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Restricted requirements for non-root, capabilities, seccomp, and privilege escalation.
9. [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsNonRoot`, `allowPrivilegeEscalation`, `readOnlyRootFilesystem`, and OS security controls.
10. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): egress/ingress deny, CNI support requirements, additive policies, and DNS considerations.
11. [Kubernetes — Linux Kernel Security Constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): capabilities, seccomp, user namespaces, and process privileges.
12. [OWASP — Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): hardening, admission, and defense-in-depth guidance.

> **Remember:** since **JDK 24**, the **Security Manager is no longer a sandbox** and cannot be re-enabled by flags or code. To give untrusted plugins/code lower privileges than the main application, isolate them into a **worker process with a separate identity**, use **containers and kernel/OS policies** to restrict filesystem, network, syscalls, secrets, and resources; if the threat model demands stronger multi-tenant protection, consider **VMs/microVMs**. Then enforce **business authorization, auditing, denial testing, and operational patching**. These are enforceable controls verifiable on JDK 24–27, rather than relying on `java.policy` or obsolete permission checks.