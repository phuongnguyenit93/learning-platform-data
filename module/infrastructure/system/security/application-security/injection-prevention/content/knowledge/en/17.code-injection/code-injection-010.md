# Sandboxes are not absolute: Limitations of isolated environments against code injection

## 1. Why is "running in a sandbox" insufficient for safety?

**Code injection** happens when untrusted data is passed into a **code interpreter or executor** and interpreted as a program, expression, statement, or behavior carrying higher authority than its original data role. Dangerous input-receiving points can be `eval`, `exec`, `Function`, script interpreters, template engines, plugin systems, notebooks, or application-provided code runners.

When executing untrusted code cannot be avoided, teams often employ a **sandbox**: an environment attempting to constrain code capabilities through boundaries around APIs, processes, OS users, filesystems, networks, time, and memory. Sandboxes help **reduce the capabilities and impact** of executed code, yet **are not an absolute proof that the code is harmless**.

For example, an online programming judge wants to run student-submitted programs. If a program can:

- Read backend config files or secrets.
- Connect to internal services or the Internet.
- Modify other users' files in the same working directory.
- Exhaust CPU, RAM, disk space, or process counts.
- Call host-provided APIs that manipulate data across privilege boundaries.

then claiming "we ran it inside a sandbox" fails to answer **which operations the sandbox actually blocks, at which boundaries, under which privileges, and under which assumptions**.

**Core thesis:** *a sandbox is a bounded defensive layer, not a justification to turn untrusted data into executable code*. Prefer not executing external code if business needs can be satisfied with a data structure, parser, or controlled sub-language.

This lesson belongs to the **Code injection** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module examines injection where untrusted data is interpreted as commands, queries, or executable syntax, including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; related defenses include parameterization, output encoding, testing, and context-aware controls. Here, we focus on **the finiteness of sandbox boundaries** and secure design when dynamic code or expressions must be processed.

### Learning objectives

After this lesson, readers will be able to:

1. Distinguish **code injection**, **sandbox escape**, **logic abuse**, and **resource exhaustion**.
2. Describe sandbox boundaries at language, runtime, process, container, VM, browser, and WebAssembly layers.
3. Explain why removing some global variables or running default containers **does not equal** complete security isolation.
4. Identify privileges of host APIs, filesystems, networks, credentials, process identities, and input/output data.
5. Choose a **no-eval** architecture, restricted expression language, or isolated worker with deny-by-default policies.
6. Build threat models, test suites, and operational criteria for untrusted-code execution features.

## 2. Terms commonly conflated

| Concept | Meaning | Question to ask |
| --- | --- | --- |
| **Code injection** | Data is treated by an interpreter as unintended syntax/code | Why does an untrusted source reach a code sink? |
| **Arbitrary code execution** | An actor can cause the system to run code they control | Is this an intentional feature or a vulnerability? |
| **Sandbox** | Set of mechanisms limiting capabilities executable code can use | Which limits are genuinely enforced? |
| **Sandbox escape** | Code breaks out of the designed isolation boundary | Is there an escape via implementation bugs or granted capabilities? |
| **Capability abuse** | Code uses an API/privilege granted by the sandbox to cause inappropriate impact | Is the granted API overly privileged? |
| **Denial of service** | Code exhausts resources or renders the service unresponsive | Are there quotas/timeouts/concurrency limits? |
| **Authorization bypass** | Code or caller accesses unauthorized data | Where are caller permissions verified? |
| **Defense in depth** | Multiple independent layers limiting single-point failures | If one layer fails, what still blocks impact? |

**Sandbox escape is not a prerequisite for harm.** Code can remain **inside the sandbox** and still read sensitive data if that data is mounted in, call overly privileged host APIs, send requests over permitted network routes, or consume resources past limits.

Similarly, a sandbox may isolate the host very well yet let code access every user's submissions in the same workspace. That is a **data-scope/authorization flaw**, not necessarily an OS sandbox escape.

## 3. Trust boundary: where is code trusted, where is data trusted?

A typical flow:

```mermaid
flowchart TD
    A["User / document / model output / plugin"] --> B["Backend receives untrusted content"]
    B --> C{"Is code execution truly required?"}
    C -->|"No"| D["Schema + bounded parser/DSL/AST"]
    D --> E["Execute business logic via fixed server code"]
    C -->|"Yes"| F["Verify permission policy + create job"]
    F --> G["Isolated runner with minimal privileges/secrets"]
    G --> H["Runtime and untrusted code"]
    H --> I{"Outbound channels"}
    I --> J["Filesystem/DB"]
    I --> K["Network/host API"]
    I --> L["CPU/RAM/process/output"]
    G --> M["OS/VM/network/quota/monitoring limits"]
    J --> N["Authorized data only"]
    K --> N
    L --> N
```

On the **no code execution** branch, input only needs to be parsed into business structures while the server chooses actual operations. On the **code execution** branch, we intentionally accept an untrusted program and must protect **every channel that program can influence**.

Prerequisite questions:

- Who supplies the code: authenticated user, outsider, plugin developer, document data, or AI model?
- Who can modify code after review: libraries, dependencies, workspace files, or images/containers?
- Which privileges does the code **genuinely** need: CPU, stdin, temp files, standard library, Internet, input data?
- Which threats are in the **threat model**: file deletion, reading secrets, internal network access, background persistence, host API abuse, DoS?
- Who is the data principal: end user, service account, or shared worker?
- If the sandbox is bypassed or misconfigured, what stopping layers remain?

There is no meaningful "safe sandbox" claim without specifying the exact threat model and environmental capabilities.

## 4. Layer 1: preventing data from reaching code sinks

A direct code injection example in Python:

```python
# UNSAFE: expression comes from request.
result = eval(request_json["expression"])
```

The application might only want users to compute `2 + 3`, yet `eval` is built to evaluate **Python expressions**. That operation is not narrow-grammar arithmetic: input gains control over **a code interpreter**.

In JavaScript:

```javascript
// UNSAFE: input is compiled and executed as code.
const calculate = new Function("return " + userExpression);
const result = calculate();
```

In many template engines or automation tools, compiling a client-sent string as **template source or script** shares the same boundary flaw.

The **strongest measure** is never letting input become code:

1. If calculations are needed, accept **operands and operations** or parse a restricted arithmetic grammar.
2. If data filtering is needed, accept a JSON schema of field/operator/value and let the server build queries.
3. If workflow selection is needed, use enums mapped to fixed functions.
4. If template UIs are needed, use registered templates and pass data via variable binding.
5. If running tools is needed, the server picks executables/argument lists, never invoking shells with user scripts.

**An allowlist placed in front of `eval` is unlikely to suffice** if it only checks "no semicolons," "no `import` keywords," or character blacklists. Language parsers offer many ways to write expressions; you must restrict the **permitted language itself**, not block a few common tokens.

## 5. Alternative example: narrow arithmetic expression language instead of a sandbox

Suppose a system only needs to add/subtract small integers. We can parse expressions with `ast.parse` while **never calling `eval` or `exec`**, walking only code-approved node types.

### 5.1. Python AST evaluator allowing only integer addition/subtraction

```python
import ast
import re

MAX_CHARS = 120
MAX_NODES = 48
MAX_DEPTH = 12
MAX_ABS = 1_000_000


def evaluate_small_arithmetic(raw: object) -> int:
    if type(raw) is not str or not (1 <= len(raw) <= MAX_CHARS):
        raise ValueError("Invalid expression length")

    # Example contract: decimal digits, +/- signs, parens, and whitespace only.
    if re.fullmatch(r"[0-9+\-() \t]+", raw) is None:
        raise ValueError("Unsupported character")

    try:
        parsed = ast.parse(raw, mode="eval")
    except SyntaxError as exc:
        raise ValueError("Invalid arithmetic syntax") from exc

    if sum(1 for _ in ast.walk(parsed)) > MAX_NODES:
        raise ValueError("Expression too complex")

    def visit(node: ast.AST, depth: int) -> int:
        if depth > MAX_DEPTH:
            raise ValueError("Expression too deeply nested")

        if isinstance(node, ast.Expression):
            value = visit(node.body, depth + 1)
        elif isinstance(node, ast.Constant) and type(node.value) is int:
            value = node.value
        elif isinstance(node, ast.UnaryOp) and type(node.op) in (
            ast.UAdd,
            ast.USub,
        ):
            operand = visit(node.operand, depth + 1)
            value = operand if type(node.op) is ast.UAdd else -operand
        elif isinstance(node, ast.BinOp) and type(node.op) in (
            ast.Add,
            ast.Sub,
        ):
            left = visit(node.left, depth + 1)
            right = visit(node.right, depth + 1)
            value = (
                left + right
                if type(node.op) is ast.Add
                else left - right
            )
        else:
            raise ValueError("Unsupported arithmetic expression")

        if abs(value) > MAX_ABS:
            raise ValueError("Result out of range")
        return value

    return visit(parsed, 0)
```

Key characteristics:

- Input must be a **properly typed string**, short, and using characters in a very narrow grammar.
- AST accepts only `Expression`, integer constants, addition/subtraction, and unary signs. `Call`, `Attribute`, `Subscript`, `Name`, `Lambda`, comprehensions, etc. have no handler branch and are rejected.
- Ceilings exist on length, node count, depth, and result magnitude.
- **Nowhere are nodes evaluated by a Python code interpreter**.
- Even AST parsing consumes resources, so bounding input **before** parsing is meaningful.

Usage example:

```python
assert evaluate_small_arithmetic("2 + (3 - 1)") == 4
assert evaluate_small_arithmetic("-5 + 2") == -3

for invalid in ("open('/tmp/x')", "2 ** 10000", "x + 1"):
    try:
        evaluate_small_arithmetic(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError("Unexpectedly accepted invalid input")
```

**This is not a "Python sandbox" permitting arbitrary programs.** It is a *sub-language interpreter* with very limited operations. If extended to functions, loops, object access, or imports, safety properties must be re-evaluated. If decimals, division, exponentiation, or business formulas are needed, overflow, precision, complexity, and numeric types must be designed specifically.

### 5.2. Why doesn't `ast.literal_eval` solve everything?

`ast.literal_eval` can be useful for parsing a supported subset of Python literals without evaluating arbitrary function calls. Yet it is **not a general parser for arithmetic formulas** and carries no guarantee that oversized or deeply nested inputs **cannot exhaust resources**. Never promote it as a complete sandbox for untrusted data.

Better: if the API receives JSON, use a size/depth-bounded JSON parser and schema; if formulas are needed, use a dedicated resource-checked grammar guaranteed to have zero I/O privileges.

## 6. Layer 2: "restricting globals" or "removing builtins" is not a reliable sandbox

Some applications attempt to run untrusted Python by specifying a restricted `globals` environment:

```python
# DO NOT USE to protect against arbitrary code.
result = eval(untrusted_expression, {"__builtins__": {}}, {})
```

The idea is "builtins are gone so dangerous operations can no longer be called." This **is not a trustworthy security boundary** against intentionally adversarial input. The Python runtime has a rich object system, introspection mechanisms, and many features that dictionary filtering cannot fully model. Moreover, even an I/O-free expression can exhaust CPU/RAM if unbounded.

Similarly in JavaScript:

```javascript
// Do not treat Node.js vm as a security isolation mechanism for adversarial code.
import vm from "node:vm";

const context = vm.createContext({ value: 3 });
const result = vm.runInContext(userSuppliedCode, context);
```

`node:vm` allows executing code in a separate context, **with no commitment that it serves as a security sandbox** for untrusted code. Placing host objects/functions into the context can also grant unintended capabilities, depending on design and runtime boundaries.

**Rule:** sandboxes relying solely on mutating globals/objects in dynamic languages are notoriously fragile. Never use them as the sole defensive layer where multiple tenants, sensitive data, or adversarial users exist.

## 7. Layer 3: separate processes do not automatically isolate privileges

Spawning a new process separates address space and manages execution duration better than running code inside the web server. Yet a child process can **inherit** dangerous privileges and resources:

- UID/GID or access tokens of the parent service.
- Environment variables holding API keys and database credentials.
- Read/write access to shared directories.
- Network reachability to internal databases, cloud metadata, or admin services.
- Inherited file descriptors, sockets, or handles if configuration permits.
- Current working directory containing sensitive data.
- Ability to spawn many child processes or write excessive data.

For example, calling:

```python
# Illustrates process creation ONLY, not a complete sandbox measure.
subprocess.run(
    ["python3", "-I", "-S", script_path],
    shell=False,
    timeout=5,
)
```

does not prove the script is safe. `-I` and `-S` alter initialization aspects of the Python interpreter; they **do not automatically block filesystem, network, system calls, or account privileges**. `shell=False` blocks one class of shell injection at process invocation, yet the script can still perform anything the interpreter and OS allow.

**A process boundary is better than running in the same runtime**, yet its security meaning is only as strong as the **privilege policies actually enforced by the operating system**.

## 8. Layer 4: containers are a useful isolation layer, not an airtight box

Containers typically use namespaces, cgroups, mounts, and OS mechanisms to package workloads. They help run jobs in reproducible environments and limit resources, yet many Linux container environments **share the host kernel**.

A container can be overly permissive if it:

- Runs with `--privileged` or unnecessary capabilities.
- Mounts `/var/run/docker.sock` or a high-privilege control socket.
- Mounts directories holding secrets, source code, other users' data, or the host filesystem writable.
- Runs under an unnecessary UID/privilege, or omits user namespaces when appropriate.
- Has unnecessary network egress to internal resources/Internet.
- Lacks CPU, RAM, PID, disk, and concurrent-job limits.
- Permits modifying image contents, executables, runtime configuration, or monitoring policies.

**Default containers are not a promise that untrusted code cannot touch the host.** Beyond configuration, kernels/container runtimes can also have bugs; hence patch management, reducing syscall surface, mechanisms like seccomp and appropriate mandatory access control (AppArmor/SELinux), and higher isolation layers per threat model are required.

### 8.1. Policy set for a code runner

Policy-level design requirement examples:

| Resource | What should the default be? | When to open access? |
| --- | --- | --- |
| Host filesystem | Do not mount | Mount only minimal input data, preferably read-only |
| Workspace | Dedicated per job/tenant | Only granted resources, wipe upon completion |
| Root filesystem | Read-only if workload permits | Separate quota-limited scratch area |
| OS privileges | Non-root, drop unneeded capabilities | Grant individual privileges only with clear justification |
| Network | Deny egress and ingress by default | Open only approved destinations/protocols via enforced policy |
| Secrets | Do not inject into untrusted jobs | Rare cases requiring a narrow capability, never root keys |
| CPU/RAM/PID | Quota-enforced | Per approved budget |
| Runtime | Managed image/policy | Do not let user code modify policy or runtime |
| Logging/output | Size-limited, secrets stripped | Return only sanitized/permission-checked results |

In practice, **a single Docker command or Kubernetes config does not guarantee all rows above**. For instance, network policies need real CNI/firewall enforcement; storage and log quotas must be infrastructure-controlled; nodes/clusters may carry their own privileges and configurations.

### 8.2. VM/microVM-level isolation

When high-risk adversarial code must be processed, consider **VMs/microVMs** or stronger system isolation technologies with dedicated kernels/boundaries per architecture. They raise the cost of escaping boundaries, yet **do not secure overly broad host APIs, networks, secrets, or authorization flaws**. Furthermore, hypervisors, firmware, and control planes can still have bugs or misconfigurations.

Assurance levels must rest on threat models and test evidence, not on standalone labels like "VM," "container," "rootless," or "secure runtime."

## 9. Browser sandboxes, iframes, and Same-Origin Policy

Browsers provide isolation mechanisms across pages, origins, and script contexts, yet they are not equivalent to an environment allowing arbitrary HTML/JS to run safely by assumption.

Example of a page embedding untrusted HTML:

```html
<iframe sandbox src="https://untrusted.example/widget"></iframe>
```

The `sandbox` attribute can reduce certain privileges according to granted tokens. However:

- Tokens like `allow-scripts`, `allow-same-origin`, `allow-forms`, and top-navigation each carry distinct consequences.
- Inappropriate privilege combinations can defeat expected isolation; be especially careful with **same-origin** content and enabling scripts alongside `allow-same-origin`.
- Same-Origin Policy is part of the browser model; it is not authorization for backend APIs.
- Verify `postMessage` against exact origin and schema rather than trusting messages from any frame.
- CSP and Trusted Types (where applicable) help mitigate DOM XSS, yet do not prove an iframe or data source is trustworthy.

Example receiving messages with origin checks:

```javascript
const allowedOrigin = "https://untrusted.example";

window.addEventListener("message", (event) => {
  if (event.origin !== allowedOrigin) return;

  const data = event.data;
  if (
    !data ||
    typeof data !== "object" ||
    data.type !== "render-complete" ||
    typeof data.jobId !== "string"
  ) {
    return;
  }

  // Also verify which session/user jobId belongs to before updating UI.
});
```

The snippet illustrates **origin and schema checking**; a real app must also verify relationships between window/source, current frame, and session/job, especially when multiple iframes share an origin. Never use client-side messages as authorization evidence for sensitive operations.

## 10. WebAssembly and embedded runtimes: host functions are the decisive boundary

WebAssembly (*Wasm*) executes modules inside a memory and instruction model bounded by the runtime. It can be a useful foundation for building sandboxes, yet **modules can be granted capabilities through imports/host functions**.

If the host provides functions like:

```text
read_document(document_id)
fetch_url(url)
write_report(report_id, bytes)
get_secret(name)
```

then an untrusted module can **call those functions within whatever scope the host allows**, even without escaping Wasm memory. If the host does not check tenant/ACL on each call, adversarial code can abuse a valid capability to access unauthorized data.

Therefore:
- Expose minimal imports; prefer read-only APIs for non-sensitive data.
- Every host call must check **subject, action, resource, context**.
- Bound memory, stack, time, and—where runtime supports it—**fuel/epoch interruption** or equivalents.
- Disable unnecessary host capabilities: filesystem, clock, random, network, environment.
- When using WASI, preopened directory permissions, file descriptors, and networking must be explicitly scrutinized.
- Never equate "Wasm memory-safe" with "whole system vulnerability-free." The host, runtime, import APIs, native extensions, and infrastructure remain attack surface.

**Capability-based security** is especially helpful here: code holds only a *handle* or narrow interface for permitted operations rather than being handed secrets or broad DB/OS privileges.

## 11. Sandboxing templates, expressions, and plugins is not identical

Some systems offer a "sandbox mode" for template engines or expression evaluators. Sandboxes may restrict property access, function calls, filters, tags, and host-provided objects. Yet these configurations usually have **specific protective scopes, not a blanket certificate against all code injection**.

Examples:
- **Templates:** if users only supply data, the app should keep template source fixed. Compiling user-entered template source can be *server-side template injection* even if the engine has a sandbox mechanism.
- **Expression engines:** a narrow grammar for arithmetic and comparisons can be safer for business formulas than running a general script language.
- **Plugins:** plugins may be "valid" third-party code yet remain untrusted; versions, supply chain, imports, filesystems, and egress must be examined.
- **Notebooks/code runners:** letting users run code is an intentional feature, yet requires isolating accounts, secrets, network, storage, and resources per job.
- **AI-generated code:** code produced by a model from data or prompts must be treated as **untrusted code** unless verified and governed by policy; AI does not grant authority to generated code.

A sandbox "allowing only utility functions" can still be dangerous if those utilities have permissions to read sensitive documents, run unscoped queries, execute commands, or send HTTP requests to arbitrary destinations.

## 12. Host APIs and objects granted to a sandbox: misplaced privileges

In embedded runtimes, developers may pass objects/functions into the sandbox for inner code to work with:

```javascript
// Pseudocode: illustrates overly broad capability risk.
const sandboxApi = {
  loadReport: hostLoadReport,
  sendHttpRequest: hostHttpRequest,
  saveFile: hostSaveFile
};

executeUntrustedCodeWithApi(code, sandboxApi);
```

If `hostLoadReport` allows passing any report ID and reads under service account privileges, the sandbox can return others' reports **without ever escaping**. If `sendHttpRequest` permits calling arbitrary URLs, data can leave over the network. If `saveFile` can write to a shared directory, programs can affect other jobs.

A better API should:
1. Grant **handles to the exact resource** instead of accepting IDs and querying the whole system.
2. Bind privileges to the **current principal and job**, not the backend's global authority.
3. Check ACL/role/action on **every operation**, never trusting `userId` arguments passed by the sandbox.
4. Limit input/output sizes and API call frequencies.
5. Forbid access to resources the job does not need; disable generic functions like `runCommand` without strong justification.
6. Revoke capabilities when the job ends, permissions change, or timeouts occur.
7. Write bounded audit logs while protecting sensitive data.

**A sandbox is an execution venue, whereas authorization is a policy enforced across every effect point.** Memory isolation does not fix an overly privileged API.

## 13. Network: "no Internet access" is insufficient to block every path

Network access has multiple layers:

- Direct Internet access via HTTP/HTTPS.
- Access to **internal services** inside the VPC/cluster.
- Access to databases, caches, metadata endpoints, or message brokers.
- Access to proxies, DNS resolvers, and pre-provisioned egress services.
- Access to control planes or admin APIs reachable over the network.
- Sending data via a **host API** even when direct sandbox networking is blocked.

If a code runner only needs to receive input and output calculation results, the appropriate rule is **no networking by default**. If packages must be fetched or an external service called, consider building a separate controlled preparation environment; never open unrestricted egress to untrusted jobs.

With domain allowlists, additionally assess DNS/IP/redirects, proxies, internal endpoints, and actual network policy enforcement. Checking a hostname string before sending a request **does not prove** actual traffic never reaches unlisted addresses. Network rights must be **enforced at the appropriate layer**, not merely promised by sandboxed code.

### Secrets and outbound channels

Even with direct networking disabled, never mount secrets into the workspace believing "it cannot send them out." Stdout results, output artifacts, logs, errors, data sent via host APIs, or job results can become **data exfiltration channels**. Protective policies must constrain both **secret read access** and **data output channels**.

## 14. Filesystem, process identity, and multi-tenant data

A sandbox might share cache directories or volumes with other jobs. If OS permissions are too broad, code runners can:

- Read another tenant's input/output.
- Modify dependencies, executables, or configs used by the next job.
- Create symlinks or swap files between check time and use time.
- Read mounted credential files or environment-inherited secrets.
- Leave dangerously structured artifacts for downstream processing layers.

Appropriate defensive layers:

- **Dedicated workspace per job**, without arbitrary shared write paths.
- Read-only mounts for inputs where possible; outputs into dedicated quota-limited areas.
- Non-root and appropriate UID/GID; never let containers/runners escalate privileges.
- Block writes to executables, policies, and system directories.
- Manage symlinks/path traversal/TOCTOU when handling user-created files.
- Clean workspaces, processes, and credentials after jobs; never reuse state altered by prior code without resetting.
- When downloading results, re-verify the **recipient's permission on the artifact**, not only the creator job's permission.

**Separating tenants by directory names or an environment variable is not a security boundary** if processes can still access other paths under OS permissions.

## 15. Resource exhaustion: a permission-safe sandbox can still suffer DoS

Code needs neither network nor file permissions to exhaust resources:

```python
# Bounded computation example illustrating CPU budget;
# never run unbounded loops in production.
def bounded_work(items):
    total = 0
    for item in items[:1000]:
        total += item
    return total
```

Even valid calculations can grow expensive on huge inputs, deep recursion, poor algorithmic complexity, or excessive concurrent jobs. Limits must be **enforced outside untrusted code**, without relying on sandboxed code stopping itself.

### Budgets to define

| Resource | Risk | How to bound |
| --- | --- | --- |
| CPU | Long-running tasks or excessive computation | CPU quotas, wall-clock deadlines, queue budgets |
| RAM | Excessive allocation impacting workers/nodes | Memory limits and termination mechanisms |
| PID/thread | Spawning many processes/threads | PID limits and concurrency caps |
| Disk/tmp | Creating huge files or huge file counts | Quotas, inode limits, cleanup |
| Stdout/stderr | Flooding logs or holding oversized buffers | Byte limits, capped streams |
| Network | Opening many connections or fetching large resources | Deny/egress quotas/rate limits |
| Host API/DB | Repeated calls to granted APIs | Per-capability quotas, circuit breakers |
| Queue | Spawning infinite child jobs | Max job counts and execution cycles |
| Output artifact | Oversized or malicious output files | Size caps, format validation, and download authorization |

**HTTP request timeouts do not always stop real tasks.** If the backend returns `504` while the worker keeps running, resource abuse can continue. Verify processes, process trees, containers/VMs, and child jobs are killed or reclaimed per policy.

### Multi-layered limits

A design may combine:
- Validation bounding inputs before entering the runner.
- Cgroups/job objects/OS quotas.
- Runtime fuel/memory limits if supported.
- Orchestrator deadlines with reliable kill mechanisms.
- Per-user/tenant job quotas.
- Capped autoscaling and protecting other services via resource isolation.

Do not treat a single `timeout=5` setting as proof that all CPU, RAM, disk, and child processes are released.

## 16. A practical multi-layered code runner architecture

A grading or submitted-code computation environment can be structured into components:

```mermaid
flowchart TD
    A["Client sends source + language + input"] --> B["API authenticate, validate, authorize"]
    B --> C["Bounded job spec schema"]
    C --> D["Queue with per-principal quotas"]
    D --> E["Orchestrator creates fresh runner"]
    E --> F["Non-root runner, private FS, no secrets"]
    E --> G["Policy: network deny, syscall/OS isolation, CPU/RAM/PID quotas"]
    F --> H["Compile / execute code"]
    G --> H
    H --> I["Collect bounded output"]
    I --> J["Evaluate status, sanitize artifacts"]
    J --> K["Store results with per-job ACL"]
    K --> L["Client downloads results via authorization"]
```

### Separation of responsibilities

| Component | Must do | Must not assume |
| --- | --- | --- |
| API | Authenticate, check permissions and job schema | A valid token means infinite execution rights |
| Queue | Limit job counts, priorities, retries, dedup | Retries do not increase cost |
| Orchestrator | Provision environments, assign resources, teardown | Runners always exit on time on their own |
| Runtime | Execute code per permitted language/version | Runtimes never have bugs |
| OS isolation | Enforce filesystem/network/process/quotas | Default containers block all host access |
| Host API | Expose minimal permission-checked actions | Modules have right to read arbitrary data |
| Result store | Store outputs with ACL/TTL | User-generated results are safe to render |
| Observability | Record status, latency, limits, incidents | Logs can hold unbounded raw code/secrets |

**Never let the web server run user code directly in the same process, account, and secret space.** Separate workers and clearly define when jobs are accepted, run, reclaimed, and authorized for result download.

### 16.1. Separating build/compile from run

Some languages require compiling code before running. Build stages can download dependencies, run build scripts, invoke compilers/plugins, and write files. **Building is also code execution or untrusted input processing**, and must not be assumed completely safe merely because "the final program hasn't run yet."

If dependencies are needed:
- Use controlled dependency sets or registries/proxies with explicit policies.
- Never grant registry tokens/secrets to user builds.
- Never run install scripts in high-privilege environments.
- Apply quotas and isolation to both build and run.
- Check integrity/image provenance appropriately, without treating signed packages as proof against harm.

### 16.2. Do not share runtime state across jobs

Reusing interpreters/contexts or containers across users can leave behind global state, module caches, temp files, processes, or data. If reuse is needed for cost optimization, prove the **reset/recreation** mechanism meets the threat model; fresh provisioning per job is usually simpler for trust boundaries.

## 17. A "sandbox API" can be misused without any escape

Suppose sandboxed code is supplied tools:

```text
tool: generate_report(report_id)
tool: read_database_row(table, id)
tool: fetch_document(url)
```

If the host does not enforce permissions, code can try a `report_id` or `id` belonging to another tenant without breaking isolation. The bug is **over-privileged capability delegation**.

**Better design:**
- Never expose generic `read_database_row(table,id)` if the job only needs one dataset.
- Grant handles to specific files/datasets, read-only and bounded.
- Enforce tenant, principal, and action permissions in host policy, never trusting claims from inside the sandbox.
- Check each request against current permissions; cached results must be properly scoped.
- Cap call counts, downloaded bytes, and durations.
- Revoke privileges after the job or when user access is revoked.

This is the distinction between a **sandbox restricting execution instructions** and **authorization determining which effects are permitted**. Both layers require independent test evidence.

## 18. Common misconceptions

**"Running in Docker is an absolute security sandbox."** No. Inspect privilege config, mounts, namespaces, kernel, network, secrets, quotas, and implementation bugs.

**"Removing `__builtins__` makes Python `eval` safe."** Insufficient for adversarial code; runtime surfaces and resource exhaustion remain. Never use that as a security boundary.

**"Node `vm` creates a different context so it is a security sandbox."** An execution context is not a security isolation guarantee for untrusted code. Use proper boundaries and restrict host capabilities.

**"Disabling network means zero data leakage."** Not if code can still read secrets and send them through stdout, artifacts, logs, or host APIs.

**"Wasm code cannot access files so all host functions are safe."** No. Host-granted capabilities can still access unauthorized data or cause DoS.

**"A 5-second HTTP timeout automatically kills all dangerous code."** No. Verify processes/VMs/jobs actually stop and resources are reclaimed.

**"The sandbox is strong enough so authorization isn't needed."** Wrong. Users must hold rights to data, actions, tools, and outputs; sandboxes rarely understand business policies.

**"AI-generated code is safer than user code."** Do not infer that. Model outputs are a code source needing verification and isolation like any other untrusted source.

**"A keyword blacklist suffices to protect `eval`."** No. Programming languages have many representation and evaluation mechanisms; eliminate code sinks or use a small explicit grammar.

**"The sandbox library is up to date so escape risks are gone."** Updates mitigate known bugs, not unknown flaws, misconfigurations, or overly broad host privileges.

## 19. Sandbox security testing: evaluating forbidden behaviors

Do not test only "running a valid program yields the right output." Test **which capabilities must be blocked** and **recovery after failures**.

### 19.1. Test matrix

| Scenario | Property to prove | Expected |
| --- | --- | --- |
| Formula `2+(3-1)` | Narrow grammar | Evaluates accurately without running Python code |
| Expression with function call | No-eval parser | Rejected before evaluation |
| Overly long/deep expression | Input/resource bounds | Rejected |
| User lacks code-run rights | Job authorization | Job not created |
| Code asked to read secret file | Filesystem isolation | Cannot read |
| Code tries connecting outside policy | Network isolation | Connection refused/blocked |
| Code asks host API for other tenant's data | Capability authorization | Rejected |
| Code spawns many processes/threads | PID quota | Bounded/stopped per policy |
| Code generates huge output | Output limit | Capped/aborted per policy |
| Code runs past deadline | Process/VM lifecycle | Terminated and resources reclaimed |
| Code creates temp files then errors | Cleanup | Leaves no data for other jobs |
| Two different-tenant jobs run concurrently | Cross-tenant isolation | Cannot read/write each other's data |
| Worker has sensitive config mounts | Secret management | Mounts absent or unreadable |
| Job canceled mid-run | Cancellation | Does not keep running in background |
| Runner uses outdated image | Patch management | Blocked or covered by update policy |
| API receives HTML artifact from code | Output XSS | Output not rendered as arbitrary script |
| Code built from external dependencies | Supply-chain boundary | Build is also isolated |
| Restoring job from cache | Ownership/TTL | Cache does not expose other tenants' data |
| Host API permissions change mid-run | Authorization freshness | Checked against current policy |
| Sandbox runtime upgrade | Regression | Boundary test suite re-run |

Test cases should run in an **authorized isolated environment**, using dummy resources and clear test targets. Destructive exploit payloads or disrupting real infrastructure are unnecessary to prove forbidden behaviors are blocked.

### 19.2. Grammar unit test instead of `eval`

For `evaluate_small_arithmetic` in section 5:

```python
import pytest

@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("2 + (3 - 1)", 4),
        ("-5 + 2", -3),
        ("100 - 20 - 3", 77),
    ],
)
def test_allowed_arithmetic(expression, expected):
    assert evaluate_small_arithmetic(expression) == expected


@pytest.mark.parametrize(
    "expression",
    [
        "open('file')",
        "x + 1",
        "1 ** 100",
        "[1, 2]",
        "2 * 3",
        "1 + " + "1" * 121,
        None,
        2,
    ],
)
def test_rejects_unsupported_expressions(expression):
    with pytest.raises(ValueError):
        evaluate_small_arithmetic(expression)
```

These tests prove the function intentionally **cannot execute arbitrary Python**, rather than measuring the strength of an OS sandbox. For actual code-execution features, OS/network/host API permissions and limits need dedicated integration tests.

### 19.3. Runner integration tests

With a real runner, prove:

1. Jobs run under a low-privilege OS principal with zero unneeded secrets.
2. Filesystems and working directories are isolated per job and cleaned up properly afterward.
3. Network policies are genuinely enforced, not merely configured attributes.
4. Host APIs reject out-of-tenant/ACL requests even while the runner is active.
5. Output/logs/artifacts enforce byte caps, quotas, TTLs, and ownership.
6. Expiring deadlines **genuinely** stop process groups, containers/VMs, and child jobs per policy.
7. Build/compile stages obey the same or stricter policies than run stages.
8. Failures in one job do not affect the worker or other jobs' data.
9. Images/runtimes are updated and privileges/surfaces reviewed on upgrades.
10. Telemetry suffices for incident investigation without recording raw secrets or sensitive code/data beyond policy.

Assessments must match the real runner configuration and deployment platform. Tests run under admin or local developer accounts may fail to reflect production boundaries.

### 19.4. Reviewing privilege exceptions

If a job needs network access or special file mounts, that is an **exception** requiring documentation of:
- Business reason and specific task.
- Permitted resources and duration.
- Evaluated risk evidence.
- Policy owner and revocation process.
- Tests added for that capability.
- Impact on cross-tenant isolation and quotas.

The goal is not "sandboxes can never do anything," but that **every granted privilege is intentional and verified**.

## 20. Distinguishing sandbox escape from other security flaws

The same symptom—"reading unintended data"—can stem from different root causes:

| Symptom | Possible cause | Corresponding fix |
| --- | --- | --- |
| Code in sandbox reads mounted secret | Secret was placed within runner reach | Do not inject/mount secrets, minimal FS privileges |
| Code calls host API to read other tenant | Missing authorization in host API | Bind principal/ACL on every call |
| Code exfiltrates data via allowed endpoint | Overly broad egress policy/host API | Restrict destinations, data-export capabilities |
| Code creates excessive files/processes | Missing quotas | OS limits, cleanup, job caps |
| Code bypasses kernel isolation | Kernel/runtime flaw or misconfiguration | Patch, shrink surface, strengthen isolation layer |
| Expression parser permits function calls | Overly broad grammar, code sink | Avoid eval; AST whitelist/DSL |
| HTML artifact runs script in browser | Output XSS | Encode/iframe sandbox/CSP and policy |
| Another job reads shared file | Broken cross-tenant FS isolation | Separate workspace, OS permissions, and ACLs |

**Do not fix every problem by increasing container isolation.** A host API permitting out-of-privilege data reads still needs authorization fixes even if the runtime moves from containers to microVMs.

## 21. Comprehensive scenario: programming assignment grader

An online learning platform receives:
- `sourceCode`: student-submitted code.
- `language`: language chosen from supported set.
- `testCaseId`: registered test suite.
- `submissionId`: submission identifier.

A risky design runs code directly in the backend process or inside a shared container with database credentials and internal network routes, then lets students freely download logs/outputs.

**Defensive design separates responsibilities:**

1. **API authentication/authorization:** verify student may submit to the course; limit submission counts and source sizes.
2. **Job schema:** accept language from enum and test cases from server data; never let clients pick executables or shell commands.
3. **Orchestration:** spin up dedicated workers per job; never share backend credentials in untrusted runtimes.
4. **Isolation:** restrict OS privileges, read-only base image, dedicated workspace/input files; deny network by default.
5. **Compile/run:** enforce quotas/timeouts on both phases; never grant arbitrary package fetching or install-script execution unless needed.
6. **Host APIs:** if a function accesses testcases, grant only that job's test cases; never expose hidden answer keys via APIs/volumes.
7. **Output:** cap bytes, mask secrets, inspect content before web rendering; logs and artifacts have ACLs.
8. **Lifecycle:** bound cancel/retry, reclaim processes/workers, clean workspaces and retention windows.
9. **Monitoring:** track CPU/RAM/PID, policy errors, and attempts to access out-of-bounds resources.
10. **Security testing:** run permission-denial and cross-tenant tests, benchmark resource budgets, re-test on runtime upgrades.

### Applied questions

- If a runner has network deny yet receives `fetch_document(url)` from a host API, what still must be checked?
- If `sourceCode` runs via `python -I -S`, why is that not a complete sandbox?
- With `limit=5s` at the HTTP gateway, why can the worker still suffer DoS?
- If a container mounts a secret read-only, does "read-only" guarantee the secret cannot be read?
- Why shouldn't two untrusted students share an interpreter?
- If only evaluating addition/subtraction formulas, what solution shrinks the code-injection surface far better than running Python in a VM?
- When a signed plugin is permitted to call `read_database_row`, who checks it does not read another tenant's data?
- When sandbox-produced results are inserted into HTML, why is output encoding still required?

**Answer hints:** distinguish *execution capability*, *operation privileges*, *data origin*, *sink syntax*, *resource budgets*, and *output channels*. One sandbox layer cannot substitute for all of them simultaneously.

## 22. Code review and operations checklist

Before deploying a sandboxed feature, check:

1. **Can untrusted code execution be avoided via a restricted DSL/schema/AST?**
2. **What is the exact code sink?** `eval`, `exec`, script engine, template source, shell, plugin, notebook?
3. **Does the threat model specify what must be blocked?** Files, network, host APIs, cross-tenant access, DoS, escapes?
4. **Who supplies the code and where can it be modified?** Users, dependencies, agents, files, queues?
5. **Which layer is the sandbox?** Language runtime, process, container, VM, browser, or Wasm?
6. **Does it rely on a mechanism never designed as a security boundary?** E.g., `node:vm` or `eval` with empty globals?
7. **Are OS principal, capabilities, filesystem, and network minimized?**
8. **Are any sensitive secrets, sockets, images, configs, or volumes exposed to the runner?**
9. **Which host APIs are exposed?** Are principal/tenant/action/resource checked on every call?
10. **Are timeout/CPU/RAM/PID/disk/output/queue quotas enforced externally?**
11. **Upon task termination, are process trees, containers/VMs, temp files, and capabilities reclaimed?**
12. **Can jobs/tenants share data across caches, workspaces, logs, or artifacts?**
13. **Are outputs protected at downstream HTML/SQL/template/shell/LLM sinks?**
14. **Are runtime configs, kernels, dependencies, and sandbox policies updated and audited?**
15. **Are forbidden operations actively tested, not just valid functionality?**
16. **When adding privilege exceptions, who reviews and approves, and can they be revoked?**
17. **Is authorization re-checked when downloading artifacts or running asynchronous jobs?**
18. **Do errors or isolation breaches trigger alerts, stop jobs, and contain impact?**

No single signal like "container," "VM," "sandbox mode," "no shell," or "just an expression" suffices to conclude safety. Justification requires **defined boundaries tested by actual behavior**.

## 23. Key takeaways

**Sandboxes are not absolute** means an isolation environment always carries **trust assumptions, configurations, granted privileges, integration surfaces, and resource limits**. It can reduce the impact of code injection or intentionally executed code, yet does not render code benign and does not replace controlling what code is allowed to affect.

The priority order is: **avoid turning data into code where possible; use controlled grammars/ASTs/DSLs for narrow needs; if external code must run, isolate at the appropriate layer and apply deny-by-default across filesystems, networks, secrets, OS privileges, host APIs, and resources**. Never forget user/resource-level authorization, job lifecycles, and output encoding at downstream sinks.

When reviewing, ask: **"If the code inside the sandbox intentionally does the worst thing its current APIs and privileges allow, what boundary still enforces stopping it—and where is the test evidence?"**
