# Code execution least privilege: limiting privileges when code must execute

> **Chapter:** Code injection  
> **Lesson:** Code execution least privilege  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — exploring injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax. Content spans SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, alongside parameterization, output encoding, testing, and context-aware defense.

## Learning objectives

After this lesson, learners will be able to:

1. Explain **least privilege** in the context of code execution and distinguish preventing code injection from **limiting impact once execution has occurred**.
2. Analyze the privilege chain from HTTP/API, application processes, interpreters, workers, containers/VMs, OS, filesystems, networks, and databases to external services.
3. Identify dangerous sinks such as `eval`, `exec`, dynamic imports, plugin loaders, template evaluators, and command-running tools; choose removing or narrowing features before reaching for sandboxes.
4. Design a **minimal capability/permission set** per task type, tenant, and user, rather than granting broad application-server privileges.
5. Apply practical defensive layers: dedicated OS accounts, file permissions, process isolation, containers, seccomp, cgroups, network egress policies, short-lived tokens, quotas, and auditing.
6. Understand the limitations of `shell=False`, `eval` with stripped builtins, JavaScript `vm`, and ordinary containers; never mistake these techniques for a trustworthy sandbox for adversarial code.
7. Test **negative capabilities**: code can perform only granted actions and cannot access secrets, files, networks, processes, or another tenant's data.

## 1. What is code execution least privilege?

**Code execution least privilege** is the principle of granting any component capable of executing code **only the minimal privileges required for the specific task, for the shortest duration, and over the smallest scope of resources**.

Applicable subjects include:

- Application servers running developer-deployed code.
- Workers executing jobs received from queues or webhooks.
- Processes invoking executables/CLIs from the backend.
- Plugins or scripts supplied by customers/integrations.
- Document-processing tools with macros, templates, or expression evaluators.
- Notebook environments, code runners, or AI-generated code tasks.
- Database routines or build/test systems executing repository code.

Two situations must be distinguished:

1. **No requirement to run untrusted code.** The best approach is never turning input into code: use schema-backed data, data-only parsers, query parameterization, allowlists, and structured APIs.
2. **Business requirement to run low-trust code or plugins.** A separate execution environment with bounded privileges and measured consequences is required; do not treat string checks or a shared process as a sandbox.

Least privilege shrinks the **blast radius** when code injection, logic bugs, or supply-chain compromises happen. It **does not patch an injection vulnerability on its own**. An interpreter may still accept dangerous syntax, yet the system is engineered so the ability to read secrets, modify data, or reach infrastructure is minimized.

## 2. Threat model: which inputs can become code?

In a codebase, `eval(request.body.code)` is not the only execution point worth noting.

| Source/path | Examples | Related sink or privilege |
|---|---|---|
| HTTP form/JSON | Conditional expressions, code snippets | `eval`, `Function`, `exec`, expression engine |
| File upload | Scripts, notebooks, macros, active-content documents | Interpreter, plugin, or converter |
| Database/queue | Previously stored config/scripts | Job runner, dynamic module loader |
| Template | Email/report templates or user-customized templates | Template engine able to call functions/objects |
| Build/CI | Pull requests, dependencies, build scripts | Shell, package install scripts, test runners |
| LLM/agent output | Model-generated code fragments or tool requests | Code execution tool, shell, browser automation |
| Third-party plugin | Plugin packages, callbacks, or dynamic imports | Module loader, runtime, and privileges |
| Data format | Parser/deserializer payloads capable of triggering code | Unsafe deserialization or custom hooks |

**Source** is where untrusted data/logic enters. **Sink** is where it is interpreted as code or privileged operations.

A design must answer: *If a piece of code in this component is completely controlled by an attacker, what can it read, write, send, and launch?*

This is an intentionally strong assumption when designing isolation: rather than trusting "the code lacks dangerous keywords," evaluate the **actual capabilities of the runtime**.

## 3. Where does code injection differ from OS command injection?

**Code injection** happens when input becomes code for an execution environment, such as a JavaScript/Python interpreter, expression engine, or powerful template engine. **OS command injection** is the specific case where a string is parsed as syntax by a shell/command interpreter.

Code injection example in JavaScript:

```javascript
// Unsafe: client data is evaluated as JavaScript.
app.post("/calculate", (req, res) => {
  const result = eval(req.body.expression);
  res.json({ result });
});
```

OS command injection example in Python:

```python
# Unsafe: part of shell command is client-controlled.
subprocess.run(
    "converter " + filename_from_request,
    shell=True
)
```

Both examples involve different interpreters yet share the same root cause: **external data crosses a trust boundary and becomes executable syntax**.

**Root prevention:**

- For arithmetic tasks: accept only finite operations/values and compute in application code, without `eval`.
- For queries: bind values and allowlist SQL/NoSQL/LDAP/XPath structures accordingly.
- For CLIs: use fixed executables, separate argv, and control options and file permissions.
- For templates: template content is team-controlled, and data variables cannot activate off-contract capabilities.

**Least privilege** is the layer after that: even if a sink bug remains, the process should lack privileges to read secrets, alter the production DB, or reach the entire network.

## 4. Effective privileges span multiple layers

```text
User/tenant
   |
   | API authorization
   v
Application process
   |  OS identity, secrets, environment, DB credentials
   |
   | validated job request
   v
Isolated execution worker
   |  dedicated UID/GID, process limits, filesystem policy
   |
   | container / sandbox / microVM
   v
Runtime interpreter
   |  module imports, syscalls, filesystem, network
   |
   +----> database        (role + row/tenant authorization)
   +----> object storage  (scoped credential/prefix)
   +----> network         (egress allowlist/deny)
   +----> secrets         (must be absent if unneeded)
   +----> artifacts/log   (output validation/encoding)
```

One layer can be right while another is overly broad:

- The API only lets users create reports, yet the worker holds **DB admin credentials**.
- A container runs non-root, yet mounts the **Docker socket** or host filesystem.
- A worker lacks direct outbound HTTP, yet receives a **cloud token** permitted to call other services.
- A Pod has CPU limits, yet can read secrets from the environment and send them over **DNS or logs**.
- A sandbox lacks networking, yet its output is **re-executed** by a trusted system with high privileges.

Therefore, least privilege must be assessed **end-to-end**, not just by checking a `runAsNonRoot` flag or a `uid` value.

## 5. Capability-based design approach

A **Capability** is a specific right allowing a task to perform an action on a resource. It can be modeled as:

```text
Capability = (subject, action, resource, conditions, duration)
```

Examples:

| Task | Genuinely needed capability | Should not have |
|---|---|---|
| Arithmetic computation | Bounded CPU and memory; return a small result | Network, secrets, filesystem write rights |
| Image conversion | Read one input object, write artifact to temp dir | Entire bucket, database credentials, host filesystem |
| Grading coding assignments | Read test fixtures, quota-limited CPU/memory | CI tokens, SSH keys, arbitrary outbound network |
| Generate reports | Read tenant-authorized data, write one export file | DDL, update rights on all tables, list entire object storage |
| Send workflow emails | Right to send to valid addresses, specific templates and quotas | Access to all mailboxes, data deletion rights |
| Data-processing plugin | Minimal host-provided API functions | Full `fs`/`process`/`child_process` rights |

A capability is minimal when it has:

1. **Right subject:** each worker/job class has its own principal, not a shared admin account.
2. **Right resource:** one permitted file or prefix, not an entire volume.
3. **Right action:** read does not imply modify; writing output files does not imply delete.
4. **Right duration:** tokens/sessions expire when the job completes.
5. **Right conditions:** tenant, role, job state, size limits, domain allowlist.
6. **Revocable/auditable:** no indistinguishable long-lived credentials.

Never hand an object like `appContext` to plugin code expecting it not to invoke other methods. Expose only capabilities **designed as narrow APIs**.

## 6. Order of priority: eliminate interpreters before sandboxing

Do not start with "how do we run `eval` safely?" First ask whether the feature genuinely needs to run arbitrary code.

Example API permitted to add/subtract:

```json
{
  "operation": "add",
  "left": 12,
  "right": 5
}
```

Server maps the operation itself:

```javascript
function calculate(request) {
  if (!request || typeof request !== "object" ||
      Array.isArray(request)) {
    throw new Error("Invalid request");
  }
  const keys = Object.keys(request);
  if (keys.length !== 3 ||
      !["operation", "left", "right"].every(
        key => Object.prototype.hasOwnProperty.call(request, key)
      )) {
    throw new Error("Unexpected input fields");
  }

  const { operation, left, right } = request;
  if (!Number.isFinite(left) || !Number.isFinite(right)) {
    throw new Error("Operands must be finite numbers");
  }

  if (operation === "add") return left + right;
  if (operation === "subtract") return left - right;
  throw new Error("Unsupported operation");
}
```

This approach **needs no eval**, opens zero filesystem/network/process capabilities, and clearly bounds semantics. For more complex problems, build an AST/DSL permitting predefined nodes and checking types, depth, node count, and execution time.

**If a DSL already suffices, avoid adding an "advanced mode: raw JavaScript/Python"** merely for convenience to a few users. Raw code substantially alters the threat model and isolation requirements.

## 7. When user code truly must run

A grading system, notebook service, or automation product may genuinely need to execute code. In that case, separate the path as follows:

```text
Authenticated API
     |
     v
Policy check + quota + job manifest
     |
     v
Queue containing IDs and schema-validated params
     |
     v
Sandbox scheduler (low-privilege principal)
     |
     v
Ephemeral isolated runner
     |  no secrets / no host mounts / limited resources
     |  isolated FS / network deny unless needed
     v
Capture bounded result + exit classification
     |
     v
Validate output/artifacts + owner/tenant
     |
     v
Store result + destroy runner + revoke tokens
```

**Minimizing the execution environment:**

- One job per environment with an explicit lifecycle, destroyed after completion.
- The runner-controlling account only has rights to create/destroy needed runners.
- Runners receive no service-account tokens, SSH keys, database admin credentials, or API server environment variables unless required.
- Network is default-deny; if enabled, open only destinations/protocols matching the exact use case.
- Inputs are provided via read-only/one-time mechanisms; outputs go to quota-bounded areas.
- Block privileged mode, host networking, host PID/IPC, sensitive hostPaths, and container runtime socket access.
- Limit time, CPU, memory, process count, and disk/output.
- The host treats results as **untrusted data**, never re-executing them or granting permissions from output contents.

This is a layered defense architecture. For **adversarial code**, ordinary containers share the kernel with the host, so stronger sandboxes (dedicated microVMs/VMs or specialized systems) must be considered depending on risk assessment.

## 8. Least privilege at the OS level

An ordinary process inherits many privileges from its account and runtime environment:

- Read/write rights by UID, GID, and permissions/ACLs.
- Pre-opened file descriptors and resource handles from the parent.
- Environment variables, working directory, `PATH`.
- Process capabilities and special kernel privileges.
- Network rights via namespaces/policies.
- Access to tokens/keys stored in home directories or mounts.

Designs should:

1. Run workers under a **dedicated account, never root/Administrator**.
2. Avoid reusing the same UID/broad privileges across untrusted tenants where strong isolation is needed.
3. Separate input directories (read-only), temp workspaces, and output directories with proper permissions.
4. Ensure working directory and executable paths are server-determined; never let input choose `PATH`.
5. Avoid inheriting unnecessary file descriptors.
6. Drop OS capabilities and privilege-escalation rights (e.g., Linux `no-new-privileges`).
7. Restrict networking, process creation, and filesystem access via appropriate OS/sandbox mechanisms.
8. Clean environments after jobs and never reuse workspaces containing sensitive data.

**Running non-root is an important condition, yet insufficient on its own.** A non-root account can still read any resource granted to that account or access network services available to the same role.

## 9. Linux hardening: do not leak privileges via syscalls or mounts

Linux provides multiple control layers for distinct purposes:

| Mechanism | Primary boundary | Does not solve on its own |
|---|---|---|
| UID/GID and file ACLs | File/process ownership permissions | App-level authorization, kernel bugs |
| Namespaces | Separates process/mount/network/user views… | Resource quotas and business policies |
| cgroups | CPU, memory, process count, resources | File read rights or network rights |
| seccomp-BPF | Restricts set of system calls | Tenant identity, permitted data |
| Linux capabilities | Splits special root privileges | Flaws in resources already permitted to non-root |
| LSMs like AppArmor/SELinux | Policy-based mandatory access control | Query/logic authorization in the app |
| Read-only filesystem | Restricts writes to mounted filesystem regions | Reading sensitive data, writing to other mounts |
| Network namespace/firewall | Limits connections/egress | Exfiltration via output/logs or allowed channels |

An implementation may combine multiple layers: unprivileged account, dropped capabilities, read-only image, bounded tmpfs, no-network, resource quotas, and a tested seccomp profile. No single flag protects against all sandbox escapes.

Where adversarial code execution risk is high, use a **purpose-built isolation boundary** and timely kernel/runtime patching processes, rather than toggling a few options and declaring "absolute safety."

## 10. Container hardening: control patterns and limits

A container can be configured to run a short task needing neither network nor secrets.

```text
Container boundary
  - non-root UID/GID
  - root filesystem read-only
  - no Linux capabilities
  - no privilege escalation
  - no host mount / runtime socket
  - network disabled
  - tmpfs scratch with size quota
  - CPU, memory, PID and time limits
  - seccomp/LSM policy where supported
```

Illustrative **example declaration using Docker CLI in a managed environment**:

```bash
docker run --rm \
  --user 10001:10001 \
  --read-only \
  --network none \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --memory 256m \
  --cpus 1 \
  --pids-limit 64 \
  --tmpfs /tmp:rw,noexec,nosuid,size=32m \
  registry.example.invalid/sandbox-runner:reviewed \
  /app/runner --job /app/fixtures/safe-job.json
```

This is an **illustrative configuration**, not a production-ready command: the illustrative image/path do not exist by default; real deployments require verified digest-pinned images, read-only input artifacts, appropriate seccomp/LSM policies, log/output limits, daemon access controls, and cleanup/timeout handling.

Frequently overlooked points:

- If an application account can access the **Docker daemon socket**, it can hold massive host privileges depending on config. Never expose the socket to untrusted code.
- `--read-only` applies only to the root filesystem; other mounts/tmpfs remain writable.
- `--network none` restricts container networking, yet does not stop sending sensitive data via **stdout/stderr/output artifacts**.
- `--cap-drop ALL` does not stop actions a non-root process is already allowed to take.
- `--pids-limit` and cgroup memory limits must match the workload, and do not replace timeouts.
- Containers share the host kernel; deliberately adversarial code may require stronger microVMs/VMs per threat model.

Never let users edit Docker/Kubernetes flags or volume mounts via JSON and assume the container is a sandbox: the **orchestrator** itself must control runner configuration.

## 11. Kubernetes: Pod security context, service account, and NetworkPolicy

When running code jobs on Kubernetes, many risks stem from **Pod privileges** and automatically mounted resources.

Example partial Pod config for a controlled runner:

```yaml
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: runner
      image: registry.example.invalid/runner:reviewed
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "1"
          memory: "256Mi"
          ephemeral-storage: "256Mi"
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: "128Mi"
```

This is an **illustrative spec snippet**, not a complete Pod manifest. Real deployments require digest-pinned images, cluster-wide security policies, namespace permissions, and zero sensitive mounts/host features.

Example NetworkPolicy defaulting to **deny ingress and egress** for Pods labeled `app=isolated-runner`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: runner-deny-network
spec:
  podSelector:
    matchLabels:
      app: isolated-runner
  policyTypes:
    - Ingress
    - Egress
```

With this manifest, every matching **labeled Pod** in the target namespace receives the corresponding deny policy if the network plugin **enforces NetworkPolicy properly**. Any genuinely needed connections, including DNS, require narrow, explicitly designed allow policies.

Review points:

- `runAsNonRoot` does not block cloud/DB API privileges if tokens still exist inside the Pod.
- `automountServiceAccountToken: false` reduces unneeded Kubernetes API tokens; inspect projected volumes or other declared credentials too.
- NetworkPolicy requires a **supporting CNI to enforce**; do not assume every cluster enforces identically.
- `readOnlyRootFilesystem` does not restrict mounted writable volumes.
- Namespace, Pod admission, RBAC, and the scheduler's right to create privileged Pods are **critical control privileges**.
- If adversarial code genuinely runs in a multi-tenant cluster, consider stronger isolation via dedicated node pools or VM-based sandboxes.

## 12. A code sandbox should contain no secrets

A common mistake is letting untrusted code run in a process or container holding:

```text
DATABASE_URL
CLOUD_ACCESS_KEY
JWT_SIGNING_SECRET
SSH_PRIVATE_KEY
GITHUB_TOKEN
SERVICE_ACCOUNT_TOKEN
INTERNAL_API_KEY
```

If the interpreter is controlled, code can read environment variables, mounted files, metadata, or provided runtime objects. Blocking keywords like `process.env` or `os.environ` in source text is insufficient: there are multiple ways to read data.

Principles:

1. **Do not place secrets in the runner** unless the task itself strictly requires them.
2. If API access is needed, issue **narrowly scoped, short-lived, job/tenant-bound credentials**, never master credentials.
3. Never pass credentials via command-line arguments, as they can leak via process inspection/logging.
4. Never mount the host's home directory, token files, or credential caches.
5. Never allow the runner to reach metadata endpoints or secret managers unless explicitly granted as an allowed capability.
6. Separate signing/authentication keys, production secrets, and deploy permissions from the code-runner environment.
7. Upon job cancellation, revoke tokens and wipe temporary workspaces/artifacts per policy.

**Secrets being absent from the runner** is a stronger defense than "hoping unfamiliar code won't call secret-reading APIs."

## 13. Least privilege for network and data exfiltration

Restricting networking is more than blocking direct Internet connections. Inspect:

- DNS, proxies, internal service meshes, metadata endpoints.
- Databases and caches on private networks.
- Object storage endpoints and signed URLs.
- Tools accepting URLs, calling webhooks, or loading remote modules/assets.
- Output channels such as logs, job results, and artifact uploads.
- Redirect handling and non-HTTP(S) protocols.

A job producing only numeric results normally **needs no network**. An image-conversion job reading object storage may need only **one input-supply API** and **one bounded output-write API**, ideally via a broker server rather than granting general egress.

**Do not assume "no egress" equals zero data leakage.** If a runner can return long strings to a result endpoint, it can send sensitive data through that channel if the data is already inside the sandbox.

Additional steps:

- Feed **only minimal data** into the runner, redacted beforehand where possible.
- Bound output, log, and artifact schemas/sizes; validate at the broker.
- Separate tenants, enforce artifact ACLs, and use short retention.
- Where egress is necessary, constrain destinations, protocols, redirects, and DNS within enforcement capabilities.
- Monitor egress anomalies, yet monitoring does not replace blocking policies.

## 14. Filesystem: read/write scope and artifacts

A code runner may lack root privileges yet still read or write sensitive data in mounted workspaces.

Example directory layout:

```text
/runner/
  input/       # read-only, exact job only
  work/        # quota-limited scratch, current job only
  output/      # writable, defined artifacts only
  tools/       # trusted executables and dependencies, read-only
```

Requirements:

- Inputs match user/tenant; never share a directory across multiple jobs without ACLs and isolation.
- Outputs write to scheduler-created directories; never accept arbitrary absolute paths from code/requests.
- Never mount `/var/run/docker.sock`, host `/etc`, service credentials, or source repos containing secrets.
- Reject/control symlinks, hardlinks, path traversal, and file swapping between validate and open per threat model.
- Use file handles/dirfds and sandbox policies where race-condition protection is needed.
- Wipe scratch after jobs; never reuse volumes without clearing prior data.
- For input and output zip/tar files, control path extraction, symlinks, and total decompressed size.

**Read-only filesystems** protect against certain writes, yet code can still **read and transmit data** visible to the process, making mount lists and read permissions critical.

## 15. Database: a code runner's DB role must differ from application admin

A worker may be OS-"sandboxed" yet still hold database credentials with overly broad privileges. In that case, code injection can alter data using valid APIs rather than needing to escape the container.

Principle examples for granting privileges:

| Component | Needed DB capability | Avoid |
|---|---|---|
| Search widget | Read published views, tenant-scoped queries | `DROP`, `ALTER`, updates |
| Report runner | Tenant/role read-only; timeout/row limits | DB superuser, bypassing RLS |
| Status-update job | Narrow update operation, scope-checked | `UPDATE` on all tables |
| Custom plugin | No DB credentials; use authorized broker API | Direct connection to production DB |
| Migration runner | DDL via dedicated pipeline | Running DDL from user-provided request scripts |

Implementation approaches:

- Separate database principals per task, avoiding sharing one role across app, migrations, and runners.
- Views/stored procedures/row-level security where supported by the DBMS, checking owner/definer semantics.
- Bind query values, allowlist dynamic structures; least privilege **does not replace SQLi prevention**.
- Separate connection pools and network paths, bounding query timeouts, row counts, and concurrent connections.
- Never let runners execute arbitrary SQL merely because credentials are read-only: they can still read excessive sensitive data.

**Read-only does not mean harmless.** Permissions to read sensitive data or run heavy queries can cause leaks and denial of service.

## 16. Python: do not treat eval with empty builtins as a sandbox

An anti-pattern:

```python
# DO NOT use to run untrusted Python.
result = eval(user_expression, {"__builtins__": {}})
```

Stripping `__builtins__` in one namespace does not build a safe boundary in a dynamic language with reflection, an object model, and many runtime access paths. Likewise, manually blacklisting keywords like `import`, `open`, or `exec` misses other semantics and is easily bypassed.

If business logic only needs a simple arithmetic expression, choose:

1. A dedicated parser with a restricted grammar.
2. An AST validator allowing only specific nodes and operators.
3. Limits on node count, depth, number magnitude, and time/CPU.
4. An evaluator performing operations on validated data itself, **without** executing arbitrary Python AST/code objects.

Example allowing integer add/subtract without `eval`:

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Calc:
    op: str
    left: int
    right: int

def execute_calc(request: Calc) -> int:
    if type(request.left) is not int or type(request.right) is not int:
        raise ValueError("Operands must be integers")
    if not (-1_000_000 <= request.left <= 1_000_000):
        raise ValueError("Left operand out of range")
    if not (-1_000_000 <= request.right <= 1_000_000):
        raise ValueError("Right operand out of range")

    if request.op == "add":
        return request.left + request.right
    if request.op == "subtract":
        return request.left - request.right
    raise ValueError("Unsupported operation")
```

The limits here bound a **small problem** and illustrate a DSL. If the system needs bignums, floats, functions, or complex operations, design a dedicated contract rather than enabling Python eval.

## 17. Node.js: vm, Function, and plugin sandboxes are not safe by default

A JavaScript anti-pattern:

```javascript
const result = new Function(
  "input",
  "return " + request.expression
)(request.value);
```

`Function` creates a function from source text; it is **code execution**, not a data parser. `eval` and dynamic module loading carry similar risks when source or module IDs are externally controlled.

Node.js has the `node:vm` module to create JavaScript execution contexts, yet **should not be treated as a security boundary for untrusted code**, particularly when code is adversarial and shares the process/runtime.

Principles:

- Never expose `require`/`process`/`fs`/`child_process` or powerful host objects to untrusted plugins.
- Never rely on object freezing or a pure VM context as an adversarial sandbox.
- Separate workers into processes/VMs/containers per threat model; grant minimal capabilities at OS/orchestrator level.
- Never give plugins tokens or network access if unneeded.
- Treat all plugin outputs/results as untrusted data.

A safer plugin API can accept a **data manifest** and offer a small set of operations:

```json
{
  "pluginId": "format-summary",
  "inputArtifactId": "artifact-123",
  "options": {
    "style": "compact"
  }
}
```

The server must verify `pluginId` against an allowlist, caller permissions on the artifact, `options` schema, and plugin capabilities before dispatching. Never let users submit raw `modulePath` or `code` to run inside the main application process.

## 18. Calling subprocesses: least privilege differs from shell=False

An application using a converter to transform files should have a **fixed executable and explicit argv**, even before applying sandboxing.

```python
import os
import subprocess

CONVERTER = "/usr/local/bin/safe-converter"
WORKDIR = "/work/job"

def convert(input_path: str, output_path: str) -> None:
    argv = [
        CONVERTER,
        "--input", input_path,
        "--output", output_path
    ]

    subprocess.run(
        argv,
        shell=False,
        cwd=WORKDIR,
        env={
            "PATH": "/usr/bin:/bin",
            "LANG": "C.UTF-8",
        },
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=10,
        check=True
    )
```

This snippet illustrates **invocation only**, and is not sufficient as a production implementation. Before calling:

- `input_path` and `output_path` must be server-assigned based on authenticated job/tenant; check paths/symlinks and collisions per policy.
- `safe-converter`'s CLI parser must be checked: `--`, appropriate option forms, or file descriptor inputs may be needed so values cannot be parsed as options.
- Environment may require additional runtime variables; fixed configs must be tested per OS.
- Do not blindly pass `check=True` if the tool uses non-zero business exit codes; classify per contract.
- Manage output, timeouts, partial files, signals, and process trees per risk.
- **Important:** `subprocess.run` itself **does not drop privileges**. Child processes inherit parent privileges as applicable. Run the app/worker under a restricted account or through an isolating scheduler.

If an executable directly consumes untrusted data (file parsers, image converters), even with safe argv, the parser itself may have vulnerabilities. Least privilege here bounds the impact of code execution arising inside the tool.

## 19. CI/CD and build pipelines: code from pull requests is untrusted code

A public repository or system allowing contributors to submit pull requests may run tests, package scripts, code generators, and build tools. Those steps are **code execution**.

Common risks:

- Jobs running PR code while holding **repository write tokens, deploy secrets, or cloud credentials**.
- Jobs able to publish artifacts/releases or modify branches.
- Build scripts with permissions on shared runners holding cached credentials.
- Workers running privileged containers or having host runtime access.
- Events/workflows with semantics allowing code from forks to reach privileged contexts.
- An artifact from an untrusted build trusted and re-executed with high privileges by a deployment pipeline.

Implementation principles:

1. Separate **CI running untrusted code** from **deployment jobs holding secrets**.
2. Never pass deploy credentials to untrusted PR jobs.
3. Grant only read-only tokens and required permissions; restrict or disable credential persistence if unneeded.
4. Run on isolated/ephemeral runners, avoiding sharing secrets via workspaces/caches.
5. Never check out and run untrusted code in a privileged workflow context.
6. Verify, sign, or check provenance of artifacts as appropriate before use in high-privilege pipelines.
7. Workflow changes and package scripts must be reviewed like privileged executable code.

**No single flag guarantees safety across all CI providers.** Understand event semantics, token permissions, secret exposure, and runner isolation for the exact platform in use.

## 20. LLMs and tool execution: prompt injection can lead to code execution

If an agent reads untrusted documents, emails, or web pages and is allowed to call `run_code` or `exec_shell` tools, contents inside data sources can contain instructions triggering unintended actions.

Pathway:

```text
Untrusted document / web page / RAG result
                    |
                    v
               LLM/agent
                    |
                    v
      Tool request / generated code
                    |
                    v
       Server-side policy/authorization
                    |
                    v
        Sandboxed execution worker
                    |
                    v
        Output/side effects validated
```

Control layers:

- Never treat retrieved text as high-privilege instructions.
- Tools accept only **permitted schemas and operations**, never permitting arbitrary shell execution by default.
- Server checks actor, tenant, resource, target, and parameter permissions prior to tool calls.
- Tools hold least privilege, timeouts/quotas, and narrow network/FS scope.
- High-risk actions require appropriate approval mechanisms; never let external content create privileges.
- Tool output returning to the agent remains untrusted data and must be defended for downstream sinks.

**Prompt instruction filtering does not replace a sandbox**, just as container isolation does not replace authorization before the agent dispatches commands.

## 21. Authorized executed code can still inject into a second sink

A worker may be permitted to run Python to process data yet subsequently use the resulting data dangerously:

```text
Untrusted user code
       |
       v
Sandbox returns JSON/CSV/HTML/text
       |
       v
Trusted application
       |
       +--> eval(result.expression)        # second-order code injection
       +--> SQL string concat             # SQL injection
       +--> shell command concat          # OS command injection
       +--> render as raw HTML            # XSS
       +--> trust as agent instructions   # prompt injection
```

Bounding runner privileges is insufficient if the **trusted broker grants authority to the output**.

Therefore, you must:

- Define output schemas, data types, sizes, encodings, and field allowlists.
- Never eval/execute outputs, nor trust raw HTML or template strings.
- Use parameterization and sink-appropriate output encoding.
- Validate artifact paths and content types, mitigating archive traversal, file upload flaws, and active content.
- Preserve provenance: results from untrusted runners remain tagged with low trust.
- Never use results as policy sources or authorization decisions without server-side validation.

This is especially critical in multi-tenant code runners or multi-step automated agents.

## 22. Resources: never let code run unbounded

Even when a runner cannot read secrets or access the network, untrusted code can:

- Run infinite loops.
- Consume excessive CPU or spawn many threads/processes.
- Exhaust all memory.
- Write massive logs/output.
- Create temp files filling the disk.
- Open excessive file descriptors or sockets if unblocked.
- Hang via sleep, blocking I/O, or non-terminating child processes.

Least privilege here means **bounded resource usage rights**:

| Resource | Measure |
|---|---|
| CPU | Quotas/time slices, per-job cost accounting |
| Memory | Memory limits and OOM handling |
| PID/thread | Process count limits; mitigating fork bombs |
| Time | Wall-clock timeouts; process tree cleanup |
| Filesystem | Disk/temp quotas, inode/size limits |
| Output | Stdout/stderr byte caps and artifact size caps |
| Network | Egress deny or per-destination quotas |
| Concurrency | Per-user/tenant queues, slots, and rate limits |
| Cost | Per-tenant budgets, cancellation capability, and auditing |

**API timeouts do not guarantee child processes died.** The scheduler must manage process tree/container lifecycles, leftover temp files, and partial effects after timeouts.

## 23. Tenant permissions: isolation must exist both before and after the sandbox

A multi-tenant system may run code with proper OS isolation yet still supply another tenant's input data or serve artifacts with wrong ACLs.

Business flow example:

```text
Caller A
   |
   v
Authorize job + inputArtifactId
   |
   v
Broker fetches object belonging to tenant A
   |
   v
Ephemeral runner A
   |
   v
Temp output artifact belongs to tenant A
   |
   v
Broker checks result, attaches owner/ACL
   |
   v
Caller A receives only A's artifact
```

Tests must prove:

- Caller A cannot specify tenant B's objects or jobs.
- Runners have no shared volumes between A and B.
- Job A's token cannot list/read B's objects.
- Outputs/logs/caches/artifacts are not reused or viewed by B.
- Job IDs and signed URLs create no cross-tenant reading paths.
- When a runner errors or is canceled, no leftover data remains in reallocated workspaces.
- **Modifying job parameters** cannot escalate privileges or arbitrarily open networking.

**Platform isolation and business authorization are two separate layers.** A file inside an isolated container that is served by the broker to the wrong user is still a data leak.

## 24. Testing least privilege with negative capabilities

Do not test only that valid tasks run. Test **actions the runner must not be permitted to perform**.

| Test case | Expected |
|---|---|
| Code tries reading ungranted secret env vars | Sees no secrets; no tokens in environment |
| Code tries accessing files outside workspace | Blocked by OS/sandbox |
| Code tries writing to read-only root filesystem | Denied, except permitted mounts |
| Code tries writing output files beyond quota | Bounded; job fails cleanly |
| Code tries opening outbound connections under network deny | Connection never established |
| Code tries reaching metadata endpoint | Unreachable |
| Code tries spawning large numbers of processes | Blocked by PID quota / job terminated |
| Code loops too long | Timed out and cleaned up |
| Code consumes excessive memory | Memory quota triggers; does not harm host |
| Code tries reading another tenant's input | No mounts/credentials or access rights |
| Code tries calling orchestration control APIs | No tokens/sockets or forbidden by RBAC |
| Code returns HTML/script in result | Broker treats as data; appropriate output encoding/sanitization |
| Code writes stdout with fake secrets or newlines | Log redaction/encoding and size limits |
| Job errors after writing partial artifact | Incomplete artifact is never published |
| Runner is recreated | Inherits zero data or privileges from prior job |

When running these tests, use **harmless fixtures and authorized environments**. Real attack commands against production are unnecessary to prove isolation.

### 24.1. Observe reality, do not infer solely from configuration

A manifest with `readOnlyRootFilesystem` or `automountServiceAccountToken: false` is a **configuration input**, not proof of enforcement across every environment.

Verify via integration tests:

- Which UID/GID the runtime process actually runs under.
- Which actual mounts/tokens/secrets exist.
- Whether NetworkPolicy is enforced by the CNI.
- Whether writable volumes and temp dirs enforce exact quotas.
- Which cloud IAM/DB permissions are reachable via actual credentials.
- Whether the system preserves privileges across restarts/deploys as designed.

Avoid logging secret contents during testing. Check for **absence or denial**, rather than printing keys to "confirm secrets exist."

## 25. Case study: code-running service to generate charts

### Context

An application lets users submit formulas or code to generate charts. The initial version had an API server taking Python source and calling `exec` right inside the web process; that process held DB credentials, object-storage tokens, and internal network access.

### Problem

```text
User-supplied code
        |
        v
exec() inside API process
        |
        +--> read DB/password env variables
        +--> read config/source/secret files
        +--> reach internal network
        +--> modify database with app credentials
        +--> block event/request worker
```

Even though developers filtered a few keywords, Python has reflection and many execution paths. This is not a trustworthy security boundary.

### Level 1 improvement: eliminate arbitrary execution

If the product only needs basic charts, the API accepts a DSL:

```json
{
  "chartType": "bar",
  "xField": "month",
  "yField": "revenue",
  "aggregation": "sum"
}
```

The server validates fields/operators, checks data permissions, and computes/renders the chart itself. There is no raw Python option in requests.

### Level 2 improvement: if code must be supported

- The API only writes code/job manifests to a queue after checking permissions/quotas.
- Each job runs in an ephemeral sandbox managed independently of the web server.
- Runners hold zero DB credentials or cloud secrets; the broker supplies only filtered minimal data.
- Input files are read-only, outputs go to quota-limited scratch; no host mounts, runtime sockets, or arbitrary egress.
- CPU/memory/PID/wall-time/output are bounded; runners are destroyed on completion.
- The broker accepts only valid chart files, checks size/format, and serves under tenant ACLs.
- Logs/sources/outputs are never displayed as raw HTML; proper output encoding and secret redaction apply.
- Integration tests prove out-of-scope resources are unreachable.

### Practical trade-offs

If allowing users to run **arbitrary Python with third-party libraries**, container isolation may be insufficient for an adversarial multi-tenant threat model. Consider microVMs/VMs or dedicated code-sandbox services, keep runtimes and hosts patched, isolate workloads/nodes, and evaluate escape risks.

**Lesson:** the right fix is not "safe `exec` via a regex" but **reducing features to what is needed**, then bounding the capabilities of each architectural component.

## 26. Common misconceptions

### "Already running non-root so code injection isn't dangerous"

Wrong. Non-root can still read files, environment variables, tokens, and services permitted to that account. Inspect all capabilities.

### "Docker containers are automatically safe sandboxes for any code"

Wrong. Containers share the host kernel and may have mounted credentials, Docker sockets, network privileges, or privileged mode. Adversarial threat models may require stronger isolation.

### "Enabling readOnlyRootFilesystem makes writing data impossible"

Wrong. Writable volumes, tmpfs, networks, and output channels still exist. Nor does it block reading mounted sensitive files.

### "Blocking Internet makes data leakage impossible"

Wrong. Data exfiltration can happen via artifacts, logs, responses, or permitted internal channels; minimal inputs and output validation remain necessary.

### "Removing __builtins__ in eval makes it safe"

Wrong. This is not a trustworthy sandbox for untrusted Python. Prefer restricted DSLs/parsers or out-of-process isolation when code execution is genuinely needed.

### "Node vm runs in a separate context so it suffices against adversarial code"

Wrong. `node:vm` is not designed as a complete security boundary for untrusted code. Isolation aligned to the threat model is needed.

### "Code injection only needs filtering a few dangerous keywords"

Wrong. Languages offer many ways to express the same action; character/keyword blacklists cannot prove sandbox safety. The solution is not running raw code or controlling runtime capabilities.

### "Least privilege fixes code injection on its own"

Wrong. It limits impact scope, and does not replace separating data from syntax or fixing code-execution flaws.

### "A container without DB admin privileges is enough"

Insufficient. Read-only credentials can still read sensitive data; service account tokens, object storage, networks, mounted files, and outputs all require inspection.

### "A timed-out runner means no side effects occurred"

Wrong. Code may have written artifacts, called APIs, or spawned children before being killed. Cleanup, idempotency, and reconciliation are needed.

### "Agent/LLM-generated code is trustworthy"

Wrong. Model outputs or retrieved documents can contain unintended instructions/syntax. Tools must enforce schemas, authorization, and sandboxes; never elevate output trust.

## 27. Step-by-step implementation workflow

1. **Inventory sinks:** `eval`/`exec`/`Function`, dynamic imports, template interpreters, unsafe deserializers, job runners, subprocesses, SQL UDFs, and plugin hooks.
2. **Classify sources:** team-managed code, dependencies, users, partners, CI PRs, queue/DB data, and agent outputs.
3. **Remove dynamic code where possible:** replace with allowlisted operations, AST/DSL, or direct libraries.
4. **Define capabilities per use case:** resources, actions, principals, conditions, and durations.
5. **Separate execution:** never run untrusted code inside the web/API process; use dedicated runners with appropriate isolation.
6. **Tighten OS/container privileges:** non-root, read-only rootfs, no host mounts, dropped capabilities, seccomp/LSM, and network policies.
7. **Eliminate secrets:** omit unneeded mounts/tokens/env; where access is required, use short-lived job-scoped credentials.
8. **Limit resources:** CPU, memory, PID, disk, time, output, and concurrency.
9. **Protect tenant data:** verify input ownership before runners; output ACLs after runners.
10. **Block injection at other boundaries:** parameterization, SQL/LDAP/XPath allowlists, argv, and output encoding.
11. **Test negative capabilities** in sandboxes matching real runtimes/OSes, including secret/file/network/DB paths.
12. **Monitor:** audit jobs, request IDs, denied actions, quota hits, sandbox exceptions, and cleanup failures; never log secrets.
13. **Maintain runtimes and privileges:** review when changing images, kernels, container runtimes, IAM policies, plugins, or libraries.
14. **Repeat threat modeling:** every new capability like networking, writable filesystems, or module imports can alter the entire assessment.

## 28. Code review and testing checklist

- [ ] Does the feature truly require running dynamic code, or can a DSL/operation whitelist be used?
- [ ] Have all places where input can become code, template, command, or plugin source been found?
- [ ] Are regex/keyword blacklists avoided as the primary code-injection defense?
- [ ] Is untrusted code kept out of processes shared with the web/API server or secrets?
- [ ] Does each job type have an explicit **capability matrix**: actor, action, resource, duration?
- [ ] Do runners have unprivileged UID/GIDs and minimal OS policies?
- [ ] Are privileged mode, sensitive host mounts, Docker sockets, and unneeded service tokens avoided?
- [ ] Do filesystem/mounts include only exact input, scratch, and output; read-only where appropriate?
- [ ] Is networking default-deny and egress policy enforcement verified in practice?
- [ ] Are secrets/DB/cloud credentials absent or short-lived and job-scoped?
- [ ] Are database roles and tenant authorization kept separate from runner privileges?
- [ ] Are resource limits enforced for CPU, memory, PID, disk, timeouts, output, and concurrency?
- [ ] Are runners cleaned up properly without leaving orphaned processes/grandchildren or temp files after timeouts?
- [ ] Are `vm`, builtin-less `eval`, non-root containers, or `shell=False` not mistaken for complete sandboxes?
- [ ] Are code execution, OS command injection, argument injection, and unsafe deserialization clearly distinguished?
- [ ] Are outputs and artifacts from runners still treated as untrusted, with schemas/encoding/ACLs?
- [ ] Do tests prove out-of-scope secrets, host files, networks, and DBs **cannot be accessed**?
- [ ] Are multi-tenancy, rollbacks/partial side effects, quotas, and runner lifecycles tested?
- [ ] Are CI permissions, runner isolation, untrusted PR code, and deployment secrets reviewed?
- [ ] Do audits and alerts match sensitivity without recording raw tokens or private data in logs?
- [ ] For adversarial code, have microVM/VM/dedicated sandbox needs and patch policies been evaluated?
- [ ] Do changes to capabilities, images, privileges, or egress include regression tests?

## 29. Relation to injection categories in the module

Least privilege is a **consequence-limiting** layer complementing **parser/context-appropriate** defenses.

| Category | Prevent data from becoming syntax | Limit privileges on failure |
|---|---|---|
| **Code injection** | Remove `eval/exec`, use DSL/AST; do not run raw code | Worker/process isolation, restricted tokens/FS/network |
| **OS command injection** | Pass executable/argv; avoid shell strings | Low-privilege OS account, resource limits |
| **Argument injection** | Control options/subcommands/response files | Prevent CLI from accessing out-of-scope files/network |
| **SQL injection** | Prepared statements/binding; allowlist identifiers | Minimal DB role, RLS/tenant authorization |
| **NoSQL injection** | Schema/DSL filters, reject unexpected operators | Collection/field scope, bounded network and roles |
| **LDAP injection** | Filter arguments/grammar escaping, DN builders | LDAP bind account holds only needed rights |
| **XPath/XQuery injection** | Variable binding and query templates | XML document/collection access and engine capabilities |
| **Template injection** | Trusted templates, data variables | Low-capability template engine, sandbox if needed |
| **XSS** | Context-aware HTML/DOM output encoding | CSP and session scoping to reduce impact |
| **Prompt injection** | Do not promote data sources into instructions | Tool schemas, server authorization, scoped execution |

Never use isolation to replace validation/query parameterization; nor treat using the right parser API as sufficient when the interpreter holds broad administrative privileges.

## 30. Summary

**Code execution least privilege** is a design mindset where a code-executing component **holds only the exact privileges, data, and resources needed for a single task**, with short lifespans and zero excess secrets or access paths. This defense is vital when applications must run plugins, user scripts, agent-generated code, or process files risking parser exploits.

The priority order is: **eliminate unnecessary code execution; keep data separate from syntax; bound capabilities when execution is mandatory; verify negative permissions with real tests; and continue treating output as untrusted**. A non-root worker or read-only container is a useful defensive layer, yet **not a certificate of an absolute sandbox**. Security boundaries must encompass identity, filesystem, network, secrets, databases, tenants, quotas, and the entire data lifecycle.
