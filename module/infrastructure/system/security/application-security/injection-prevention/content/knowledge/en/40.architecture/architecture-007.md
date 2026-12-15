# Isolate high-risk parsers: isolating dangerous data parsers

## 1. What problem does "Isolate high-risk parser" solve?

**Isolate high-risk parser** is an architectural principle: when an application must interpret data that is **untrusted, complex, or capable of triggering unintended behavior**, move that parsing into a **separate, low-privilege execution environment with resource budgets**, instead of running it inside the API process or service holding production data, credentials, and network connections.

This lesson belongs to the **Architecture** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module examines injection when untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with defenses via parameterization, output encoding, testing, and context-aware controls. **Parser isolation** is a critical *containment* layer when inputs enter XML, PDF, archives, media, office formats, serialization frameworks, template compilers, or native libraries with a history of memory-safety bugs.

For example: a service lets customers upload PDFs to extract metadata. If the web API runs a native PDF decoder directly inside the same process holding database credentials, network access, and secret-reading privileges, a parser bug can compromise the entire API. A better design has the API store the **untrusted** data, dispatch a job to a worker lacking sensitive credentials and arbitrary egress, with CPU/memory quotas, and return only **validated metadata**.

**Important:** a sandbox does not eliminate bugs in the parser. The goal is to **reduce the likelihood of a parser bug escalating into full compromise** and limit impact; you still need library updates, parser hardening settings, validation, authorization, and proper output handling.

### Learning outcomes

After this lesson, learners will be able to:

1. Explain why parsers for PDF/XML/ZIP/media/templates/deserialization carry high risk.
2. Trace the flow **ingress → quarantine → queue → isolated worker → output validation → business service**.
3. Choose the appropriate isolation tier: process, OS sandbox, container, microVM, or dedicated host.
4. Design input/output contracts preventing shell injection, path traversal, SSRF, and **confused deputy** flaws.
5. Define filesystem, network, identity, syscall, capability, memory, CPU, and deadline policies.
6. Distinguish **parser hardening** from **runtime isolation**.
7. Apply Kubernetes Job and NetworkPolicy patterns as a **conditional** defensive configuration.
8. Organize worker lifecycles, cancellation, retries/idempotency, and cleanup.
9. Test with canaries and synthetic data to prove **zero out-of-policy side effects**.
10. Monitor performance, failures, escape attempts, and version drift, and redeploy in a controlled manner.

## 2. Why are parsers a special risk point?

A parser typically receives external bytes and interprets a **data language with a grammar**, which may include references, recursion, compression, plugins, or runtime extensions. This boundary differs from handling plain text.

| Parser/format | Examples of complex features | Risks to assess |
| --- | --- | --- |
| XML/SOAP/SAML | DTDs, entities, XInclude, XSLT, schemas | XXE, SSRF, file reads, DoS, signature ambiguity |
| PDF | Objects, embedded streams, fonts, scripts, images | Memory corruption, resource DoS, outbound fetches depending on renderer |
| Archives ZIP/TAR | Nested files, symlinks, paths, compression | Zip Slip, decompression bombs, quota bypass |
| Image/video/audio | Codecs, metadata, native decoders | RCE/memory safety, CPU/memory exhaustion |
| Office-like documents | Embedded resources, macros, XML/ZIP | External links, parser bugs, unsafe conversions |
| YAML/object serialization | Custom tags, constructors, gadget chains | Unsafe deserialization or object construction |
| Templates | Dynamic compilation, includes, custom functions | SSTI, file/resource access |
| Regex/expression engines | Complex expressions, recursive backtracking | ReDoS or expression evaluation |
| Markdown/HTML/SVG | HTML parsing, links, URLs, plugins | XSS, external resource loads, sandbox escapes |
| AI document ingestion | Embedded instructions and tool outputs | Agent prompt injection; requires separate tool boundary |

**Not every parser for these formats is equally exploitable or enables all features by default.** The threat model depends on the library, version, configuration, invoked API, and attacker-controllable content.

### Three distinct bug classes

- **Parser implementation bug:** out-of-bounds, use-after-free, integer overflow, or panic.
- **Parser feature abuse:** external entity resolution, schema fetching, includes, template execution, or decompression.
- **Application integration bug:** using a filename as a path, placing extracted text into HTML source, driving auth decisions from parser output, or passing user values into shells/SQL.

Process isolation bounds the impact of the first class and part of the second. **The third class must still be fixed at the application boundary.**

## 3. Identifying assets and privileges to protect

```mermaid
flowchart TD
  A["Client / third-party upload"] --> B["Ingress auth + bounded raw bytes"]
  B --> C["Quarantine store: opaque ID + no execution"]
  C --> D["Durable queue: job ID, policy version"]
  D --> E["Isolated parser worker"]
  E --> F["Typed, size-bounded parse result"]
  F --> G["Trusted result validator"]
  G --> H["Authorization + business mapping"]
  H --> I["DB / API response / UI safe sink"]
  E -.-> J["No default network egress"]
  E -.-> K["No DB credentials / cloud tokens"]
  E -.-> L["Ephemeral scratch + OS limits"]
  E -.-> M["Deadline + process cleanup"]
```

List the assets **forbidden from appearing** inside the worker:

- DB credentials, production API keys, and session signing secrets.
- Cloud instance / service-account credentials.
- Network routes to internal admin endpoints, metadata services, or private control planes.
- Host filesystem, container runtime sockets, and deployment credentials.
- Write access to source code, binaries, policy files, or shared tenant data.
- Read access to other jobs' or tenants' data.
- Unbounded CPU, memory, disk, or process counts.

### Trust boundary table

| Boundary | What crosses the boundary | Control needed |
| --- | --- | --- |
| Client → ingress | Raw bytes and metadata | Auth, body size, rate limits, MIME policy |
| Ingress → quarantine | Opaque file/object | Quarantine ACL, immutable snapshot, checksum |
| Queue → worker | Job descriptor | HMAC/service authentication, allowlisted fields, tenant scope |
| Storage → worker | One approved input | Read-only scoped access or staged file |
| Worker → result receiver | Structured metadata | Schema/size limits, allowlist, no trust elevation |
| Result → DB/UI | Typed values | Authorization, parameterization, context encoding |
| Worker → OS/network | Files/syscalls/egress | Least privilege, sandbox, resource quotas |

**Worker output does not become trusted** merely because it emerged from a low-privilege container. It remains **data derived from untrusted input**, potentially poisoned or malformed by a parser bug.

## 4. "Isolation" differs from "validation" and "sanitization"

Three concepts serve distinct purposes:

| Measure | Primary defense | Does not solve on its own |
| --- | --- | --- |
| **Input validation** | Blocks off-contract shape/range/format | Memory-safety bugs in parsers on valid inputs |
| **Parser hardening** | Disables DTDs/external entities/scripts/plugins, restricts grammar | All runtime bugs or library side effects |
| **Execution isolation** | Limits what a process can read/write/reach and consume | Downstream SQL/XSS/authorization flaws |
| **Output validation** | Accepts only schema-compliant typed results | Files already read illicitly by the parser |
| **Output encoding** | Keeps data from turning into HTML/JS/CSS/URL source | Parser RCE or SSRF |
| **Parameterized SQL/argv** | Separates values from SQL/shell grammar | Parser DoS and memory corruption |
| **Authorization** | Limits which users/tenants may access | XML external entities or PDF decoder bugs |

For instance, blocking `<!DOCTYPE` in XML parser settings prevents XXE, yet parsing an XML file with millions of elements still causes DoS without quotas. Conversely, a networkless worker does not protect the API if the business service later concatenates extracted text into SQL source.

**Defense in depth** means independent layers: bypassing one layer must not hand over all service privileges.

## 5. When is stronger isolation required?

Not every parser warrants a dedicated VM. Use a **risk assessment**:

| Criterion | Risk increases when |
| --- | --- |
| Data source | Public anonymous uploads, external feeds, tenant-controlled documents |
| Parser implementation | Native libraries/codecs, complex recursive grammars, unsafe constructors |
| Attack surface | DTDs, XInclude, XSLT, macros, embedded files, external URLs |
| Current privilege | Co-located in-process with DB/admin/secret-bearing services |
| Impact | Multi-tenant breach, RCE, persistent writes, high-volume DoS |
| Update cadence | Aging parser/library, slow patching, uncontrolled plugins |
| Document complexity | Nested archives, huge files, many objects/pages, decompression |
| Existing isolation | No sandbox, open egress, root identity |
| Exposure | High-traffic endpoints or background retries |
| Reliability | Parser crashes cause API outages; blast radius hard to contain |

### Selection heuristics

- **Typed JSON with strict schemas**, maintained parser, no plugins: usually fine in-service with size/depth limits and validation.
- **XML needing partner DTD/schema parsing:** minimum hardening + restricted resources; consider a worker based on trust and complexity.
- **PDF/image/video/archives from the Internet:** generally move to dedicated workers with quotas and network/filesystem restrictions.
- **High-risk native parsers, untrusted tenants, or sensitive host secrets:** consider **microVMs/VMs** or dedicated node pools providing a stronger boundary than ordinary containers.
- **Multi-format high-reliability needs:** isolate each format or parser group independently to shrink attack surface and stop cross-format bugs.

This is an **evaluation framework**, not a rigid formula for every organization. Select controls matching your threat model, operational capacity, and real test evidence.

## 6. Comparing isolation levels: process, sandbox, container, microVM

| Level | Primary separation | Pros | Limitations |
| --- | --- | --- | --- |
| In-process | Separate functions/libraries | Simple, low overhead | Parser RCE gets service privileges; shared crashes |
| Child process (same user) | Address space / process | Crash isolation, separate lifecycle | Shares filesystem, env, privileges, and network unless restricted |
| OS process sandbox | Syscalls, UID, namespaces/ACLs, job controls | Cuts privileges and resource impact | OS-dependent configuration; shared kernel |
| Standard container | Filesystem/process/network namespaces, cgroups | Easy deployment, quotas, and policies | Shared kernel; bad mounts/sockets/capabilities break isolation |
| Sandboxed runtime/container | Additional user-space kernel, syscall mediation | Narrows attack surface vs standard containers | Overhead, compatibility, and policy still matter |
| MicroVM/VM | Separate kernel boundary | Stronger isolation against guest kernel exploits | Cost, startup, data transfer, patching complexity |
| Dedicated host | Separate hardware/OS domain | Independent blast radius | High cost; still needs identity/network controls |

**A container is not an absolute boundary against an adversary capable of kernel exploitation**, and VMs are not immune to hypervisor bugs or bad network/credential setups. Evaluate the entire stack: host, kernel, runtime class, and storage paths.

### Do not equate "Docker" with "sandbox"

A container running `privileged`, mounting `/var/run/docker.sock`, using host networking, or holding root/broad capabilities can provide **far less isolation** than assumed. Even non-root containers require checking kernel controls, seccomp, mounts, and egress.

## 7. Job-based architecture instead of parsing inside HTTP requests

Recommended flow for high-risk documents:

1. **Ingress:** authenticate and enforce rate/raw-size limits before accepting.
2. **Quarantine:** store raw input bytes as an immutable blob with server-generated name; keep untrusted metadata separate.
3. **Job registry:** create opaque ID, tenant/owner, format policy, parser version, deadline, and idempotency key.
4. **Queue:** dispatch verified *references* and attributes, never raw commands/scripts.
5. **Isolated worker:** handle one job or a small bounded set, create dedicated scratch space, fetch only scoped input.
6. **Parser:** run with dangerous features disabled and resource limits active.
7. **Result:** emit a **small typed DTO**, byte-capped, containing no raw exceptions or canary secrets.
8. **Verifier:** validate schema/result invariants, policy version, and ownership before committing.
9. **Cleanup:** wipe scratch, revoke temporary tokens, and terminate processes/jobs.
10. **Business/UI:** consume DTO only after auth, parameterized queries, and output-safe rendering.

### Why use a queue?

- Separates **latency and memory risk** from API request threads.
- Simplifies concurrency caps, quotas, retry/backoff, dead-lettering, and cancellation.
- Decouples parser images/versions for independent rollouts/rollbacks.
- Enables ephemeral jobs/pods or warm workers with per-job isolation.

### Yet queues are not security on their own

A queue message carrying an arbitrary executable, raw filesystem path, or caller-chosen URL can become a **confused-deputy command**. Workers should receive only server-verified operation types and IDs.

## 8. Job contract: small data, strict types, explicit scope

Example internal message created **after authentication and authorization**:

```json
{
  "jobId": "job_8f4ac9e2",
  "tenantId": "tenant_demo",
  "blobId": "blob_86f31c2a",
  "operation": "extract_pdf_metadata",
  "format": "pdf",
  "policyVersion": "parser-v4",
  "maxOutputBytes": 8192
}
```

IDs are synthetic data. A worker must never accept:

```json
{
  "executable": "/bin/sh",
  "arguments": ["-c", "user supplied command"],
  "inputPath": "../../private/key",
  "outputUrl": "https://somewhere-from-client.example"
}
```

### Properties to verify

- `operation` is an **enum** mapped to a server-owned parser.
- `blobId`/`jobId` are opaque IDs, not paths, URIs, or executables.
- `tenantId` comes from trusted context / job registry, never a client-asserted field.
- `policyVersion` is chosen by the registry; callers cannot request disabling security flags.
- `maxOutputBytes` and timeouts are **enforced by worker policy**; never treat numbers in messages as authoritative limits.
- Jobs are signed or authenticated via queue ACL/service identity, with replay/double-commit protections per contract.
- Workers fetch storage objects under an identity limited strictly to the assigned object—better yet, a **trusted staging service** copies input into a read-only mount/snapshot.

### Multi-tenant risks

Dedicating workers per tenant/job cuts leakage risk across process memory, caches, and temp files. If using a multi-tenant warm pool for efficiency, reset state, isolate scratch, credentials, and logs, and test **zero leakage between sequential jobs**.

## 9. Quarantine and file staging: don't "lightly parse" before the sandbox

A common architectural bug:

```text
API upload
  -> unpack archive / inspect PDF / generate thumbnail IN API
  -> only then send file to sandbox
```

That "preliminary check" may **already invoke the high-risk parser**, rendering the sandbox too late.

### Principles

1. Ingress performs **bounded byte collection** and low-complexity checks without deep parsing.
2. Store blobs under server-generated keys; never use client filenames as filesystem paths.
3. Virus scanners, file-type inspectors, and document converters must also be treated **as parsers** and may need sandboxing.
4. MIME headers/extensions are **untrusted signals**, never authority to select arbitrary binaries.
5. Create an immutable snapshot so the worker faces no TOCTOU between check and parse.
6. Pass input via read-only mounts, scoped object handles, or bounded stdin.
7. All archive extraction/decompression must happen **inside containment**, never at ingress.
8. Never place inputs inside public web roots or executable directories.

### Never handle paths via string concatenation

```python
# AVOID:
path = "/srv/uploads/" + client_filename
```

Even `os.path.join` or `path.resolve` does not establish authorization or fully defeat symlink races. Opaque identifiers, safe open APIs, filesystem isolation, and permissions are foundational.

## 10. Process isolation: baseline step, not a full sandbox

Running a parser in a separate process prevents **direct crashes and memory corruption inside the API process**. Yet an ordinary child process still inherits:

- User/group permissions.
- Environment variables holding secrets.
- Current working directory.
- Network access.
- File descriptors/handles.
- Read/write access to application directories.
- Generous CPU/memory limits.

### Designing worker processes

```text
API process (DB access, secrets)
    |
    +--> job descriptor only
              |
              v
        OS-isolated process
          - low-privilege identity
          - no secrets in env
          - fixed executable and args
          - trusted cwd
          - only one read-only input
          - private output scratch
          - resource quotas
          - no outbound network
```

**`subprocess.run(shell=False)`, Node.js `execFile`, or Java `ProcessBuilder` only address part of the command/argv boundary.** They **do not create a sandbox**. Reviews must inspect both the launcher and actual OS policies.

### OS-specific mechanisms

- **Linux:** UID/GID, user/mount/network/PID namespaces, seccomp-BPF, dropped capabilities, cgroups, LSMs (AppArmor/SELinux), read-only mounts, `no_new_privs`.
- **Windows:** restricted tokens, low integrity/AppContainer (where fitting), Job Objects, ACLs, and network/firewall controls.
- **macOS:** platform sandboxing/entitlements and profile mechanisms; do not assume API portability.

Do not invent ad-hoc shell-script isolation if the platform provides managed primitives. **Every mechanism must be tested to verify it is actually enforced.**

## 11. Container hardening: privileges, mounts, syscalls, and kernel

A baseline profile for parser containers should consider:

| Control | Goal |
| --- | --- |
| `runAsNonRoot` + explicit UID | Never run process as root |
| `allowPrivilegeEscalation: false` | Reduce privilege-escalation paths via exec |
| Drop capabilities | Grant no unnecessary Linux capabilities |
| `seccompProfile: RuntimeDefault` | Restrict syscalls via runtime profile |
| AppArmor/SELinux | Tighten filesystem/process policies if cluster supports |
| Read-only root filesystem | Prevent modifying runtime image, binaries, or configs |
| Dedicated scratch volume | Provide size-quota'd writable area only |
| Read-only input | Prevent modifying original input |
| No hostPath/hostPID/hostNetwork | Avoid unintended host exposure |
| No Docker/containerd socket | Prevent worker controlling the runtime |
| No service-account token | Block default Kubernetes API access |
| Default-deny network policy | Block arbitrary internal/Internet calls |
| CPU/memory/PID quotas | Contain DoS and fork/process storms |
| Dedicated nodes/runtime class | Strengthen boundary per threat model |
| Image digest pinning | Prevent image drift and supply-chain surprises |

**A `securityContext` field does not guarantee every control above is active.** For instance, network isolation requires NetworkPolicy and CNI support; PID limits may come from node/runtime admission rather than a universal Pod field.

### Seccomp is not "block all dangerous behavior"

`RuntimeDefault` is a helpful baseline yet permits many syscalls needed by typical apps. For particularly risky parsers, consider custom-tested profiles; never copy random profiles that break dependencies or lull teams into thinking all file reads are blocked.

## 12. Illustrative Kubernetes Job: short-lived, low-privilege worker

This example **illustrates only worker security posture**, not a complete ingestion manifest. Input must be mounted via a separate trusted staging flow; image references, registries, storage, and admission policies must match the real cluster.

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: parse-demo-job
  labels:
    app: high-risk-parser
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 30
  ttlSecondsAfterFinished: 300
  template:
    metadata:
      labels:
        app: high-risk-parser
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 3
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: parser
          image: registry.example.test/parser-worker:1.2.3
          command: ["/usr/local/bin/parser-worker"]
          args: ["--mode", "metadata", "--input", "/work/input.bin"]
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
              ephemeral-storage: "128Mi"
          volumeMounts:
            - name: scratch
              mountPath: /scratch
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: "64Mi"
```

### Correctly interpreting manifest limitations

- `/work/input.bin` **is not yet mounted** in this manifest; the example **cannot run end-to-end** without a separate trusted staging / read-only input volume. Never "fix" this by mounting the entire bucket or host filesystem.
- `activeDeadlineSeconds` sets a Job time cap, without guaranteeing complete CPU/memory or process-tree cleanup on its own.
- `readOnlyRootFilesystem` and a scratch volume reduce writable areas; OS/runtime quotas and exact mount permissions remain necessary.
- `resources.limits` constrain CPU/memory/storage per cluster behavior; they do not replace queue rate limits.
- `image:...:1.2.3` is illustrative; production should pin an **immutable image digest**, use signed/scanned images, and block tag drift by policy.
- No `hostPath`, `privileged`, host networking, or projected secrets appear here; maintain that posture in real configurations.
- No `NetworkPolicy` is included in this manifest; egress must be blocked **independently**.
- The container still shares a kernel with the node unless a stronger runtime class creates a deeper boundary.
- Specific Job/Kubernetes fields depend on version/feature support; verify admission and runtime behavior.

## 13. NetworkPolicy: default deny for parser workers

On Kubernetes with a CNI supporting `NetworkPolicy`, a policy with empty ingress/egress rules blocks traffic governed by the policy according to plugin semantics:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: parser-default-deny
spec:
  podSelector:
    matchLabels:
      app: high-risk-parser
  policyTypes:
    - Ingress
    - Egress
```

### What not to infer

1. `NetworkPolicy` is **namespaced**; create it in the exact namespace of the worker pods.
2. The CNI/plugin must actually enforce `NetworkPolicy`. A YAML file existing **does not guarantee** egress is blocked.
3. Default-deny Egress can block DNS, object storage, and queue connections; design **staging via mounts or a trusted sidecar/broker** explicitly.
4. **Never open egress everywhere to fix job errors**; instead use an approved data transfer mechanism or allowlist strictly needed endpoints/ports.
5. Never rely solely on `NetworkPolicy` to block metadata/host networks across every CNI and host layout. Test IMDS and real host routing.
6. Sidecars/init containers can share the pod network and affect the threat model.
7. If minimal ingress/egress rules are required, test each flow accurately after deployment; `NetworkPolicy` is not a complete firewall for every cluster.
8. Under strong threat models, add **node-level firewalls/egress gateways, isolated runtimes, and service identity constraints**.

### Critical network test

The worker must fail to reach a mock off-allowlist endpoint **inside an authorized isolated environment**. Tests need not call live metadata services or real internal systems.

## 14. Do not hand credentials or network access to parsers

A frequently violated rule: "the worker only has read access to object storage", yet its identity can read the **entire bucket or every tenant**.

### Proper pattern

- A trusted ingress/staging service fetches the input object per job registry and tenant authorization.
- The worker receives a read-only snapshot or job-scoped object handle.
- Never supply long-lived cloud credentials to workers.
- If a short-lived access token is unavoidable, scope it strictly to the single object/operation with a very short TTL; check whether the token can appear in argv/env/logs.
- Workers cannot query DBs, call metadata services, or call arbitrary webhooks.
- The result receiver verifies job state and policy version before committing output.
- Never let raw XML/XSLT/PDF/HTML decide URLs to fetch.
- If a use case genuinely requires external assets, a **trusted fetching proxy** enforces scheme/host/IP/redirect/content limits and supplies the bytes as new input.

### Do not confuse network deny with complete SSRF prevention

Even if the worker lacks network access, output content containing a URL can still be **fetched downstream by a trusted service**. Every URL-fetching step needs its own policy. The parser may not trigger SSRF during parsing yet still turn an unvalidating downstream service into a confused deputy.

## 15. Filesystems and archive extraction: preventing Zip Slip / TOCTOU

An archive parser may encounter entries like:

```text
report.txt
images/logo.png
../outside/fixture.txt
folder/link -> ../../../private
nested/large-archive.zip
```

These names are **illustrative fixtures**, never meant to write files outside a real sandbox. An extractor must never use entry names as unconstrained absolute/relative paths.

### Safe extraction workflow

1. Create a private destination directory inside isolated scratch with minimal permissions.
2. Cap compressed bytes, total expanded bytes, entry count, nested depth, and processing time.
3. Reject absolute paths, traversal, and drive letters/UNC prefixes per OS policy.
4. Inspect entry types: symlinks, hardlinks, device nodes, FIFOs, and unusual metadata.
5. Avoid writing through existing symlinks or symlinks created earlier by the archive.
6. Prefer APIs supporting **directory handles / `openat`-style safe extraction** where available.
7. Never rely on string-prefix containment checks like `path.startsWith(base)`.
8. Write only within scratch quotas; never mount tenant/shared directories writable.
9. Never execute extracted scripts/binaries; never traverse nested archives unboundedly.
10. To export files, promote only policy-checked artifacts rather than copying internal archive layouts straight into root storage.

### Why canonicalization alone is insufficient

Between checking a path and opening the file, a symlink can be swapped (**TOCTOU**). Safe open APIs, filesystem permissions, mount isolation, and disallowing symlink creation reduce the risk; a lone `realpath` call cannot guarantee safety against races.

**Isolation limits damage if the extractor has bugs**, yet the extractor must still use validation and safe filesystem APIs to prevent corrupting outputs or sandbox data.

## 16. XML, XSLT, PDF, and external resource loading

Network/file isolation limits impact, yet **does not replace disabling unnecessary parser features**.

### XML

- Reject `DOCTYPE` if the business does not use DTDs.
- Disable external general/parameter entities and external DTD access.
- Disable XInclude when unneeded.
- Restrict XSD `include`/`import` and XSLT `document()` / external stylesheet references.
- Verify JAXP DOM/SAX/StAX, Python `lxml`/`defusedxml`, .NET `XmlReader`, PHP/libxml, and actual wrappers/frameworks.
- Cap depth, entity expansion, node count, total bytes, CPU, and parse time.

### PDF/media

- Use maintained parsers/decoders, pin versions, and track advisories.
- Disable scripting, plugins, and document-level network fetching unless required.
- Decode/render inside workers lacking secrets and broad filesystem access.
- Never auto-open embedded URLs, macros, attachments, or secondary formats.
- Verify child tools/subprocesses spawned by decoders inherit the sandbox policy.
- Separate conversion outputs into validated artifacts before other systems consume them.

### Case: XML from an upload

```text
XML file containing an external resource reference
  -> parser hardening blocks the feature
  -> OS/network deny blocks access if the parser is misconfigured
  -> monitoring logs attempted access by reason code
  -> job fails per contract without leaking local paths/bytes
```

**Do not simply block egress and accept all XXE inputs.** An external entity can target local files, and a decoder reading bytes before network policy intervenes can taint results or logs with sensitive information.

## 17. Deserialization and template engines must stay separate from app privileges

Some "parsers" actually **instantiate runtime objects** or **compile source**. These paths typically carry far larger attack surfaces than JSON/XML data parsing.

### Unsafe deserialization

```python
# AVOID for untrusted data:
import pickle
object_from_user = pickle.loads(user_bytes)
```

Running `pickle.loads` inside a low-privilege container **does not turn it into a safe data API**. Better yet, **never deserialize untrusted bytes with code-execution-capable mechanisms**. Use typed-schema data formats, restrict constructors/classes, cap depth/size, and avoid invoking arbitrary methods/extension hooks.

### Template compilation

```python
# AVOID: turning user text into template source:
template = engine.from_string(untrusted_content)
```

If the user is only entering a message, bind it into a **trusted template**. A template compiler sandbox is only an extra layer when the product genuinely offers **untrusted templates** as a feature; it demands a strict threat model, runtime constraints, and never relying on "template sandbox mode" as sole proof of safety.

### Stored serialized data

"Loaded from the database" does not prove data is trusted. If an object was originally saved by a tenant or third party, the read → deserialize path remains **untrusted input → risky parser**.

## 18. Output contract: small, typed, authority-free data

A PDF-parsing worker can return:

```json
{
  "schemaVersion": 1,
  "jobId": "job_8f4ac9e2",
  "format": "pdf",
  "metadata": {
    "pageCount": 3,
    "title": "Test Invoice"
  }
}
```

Never let a worker return:

```json
{
  "nextCommand": "run this tool",
  "writeToPath": "../../other-tenant/report.txt",
  "fetchUrl": "http://chosen-by-input.example",
  "sqlWhere": "arbitrary query fragment"
}
```

### Rationale

Even when the parser has narrow privileges, **a trusted service becomes a confused deputy** if it reads worker output and carries out actions the worker dictates. For example: the parser extracts a URL, and the application fetches it using API credentials—**bypassing the worker's network isolation at the next hop**.

### Controls at the receiver

1. Cap **total output bytes** prior to JSON parsing.
2. Validate result schema, required fields, and allowed fields.
3. Cap string lengths, record counts, numeric ranges, and nesting.
4. Bind results to **`jobId`/tenant/version from the trusted registry**; never trust output-supplied IDs to decide permissions.
5. Map data strictly to business DTOs; never let output select executables, SQL, destination URLs/paths, or auth roles.
6. If links/images/file entries are extracted, mark them **untrusted** and enforce policy before use.
7. Never pass extracted titles/comments/text into `innerHTML` or template source.
8. Never persist raw stack traces, file paths, or environment details from workers.
9. Promote outputs only via **atomic, authorized commits**, ensuring retries neither duplicate nor cross tenants.
10. On invalid output, reject/quarantine and record reason codes rather than "parsing best-effort".

**Output schema validation is a receiver requirement, never a self-declaration by the worker.** A compromised worker must not pass a gate merely by emitting `validated:true`.

## 19. Illustrative JSON Schema for parser results

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["schemaVersion", "jobId", "format", "metadata"],
  "properties": {
    "schemaVersion": { "const": 1 },
    "jobId": {
      "type": "string",
      "minLength": 5,
      "maxLength": 80
    },
    "format": { "const": "pdf" },
    "metadata": {
      "type": "object",
      "required": ["pageCount", "title"],
      "properties": {
        "pageCount": {
          "type": "integer",
          "minimum": 1,
          "maximum": 10000
        },
        "title": {
          "type": "string",
          "maxLength": 256
        }
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
```

### Needed beyond JSON Schema

- Configure validator draft/version and `format` semantics properly.
- JSON Schema does not prevent resource/CPU exhaustion when parsing raw payloads; enforce quotas **before JSON parsing**.
- A syntactically valid `jobId` does not prove it belongs to the current tenant; reconcile against the trusted job registry.
- `title` may contain `<`, quotes, or SQL-like text and still be **valid data**. Use text nodes or context-aware encoding for HTML, and parameter binding for DB queries.
- Handle JSON number precision per runtime/driver rather than assuming integer semantics across languages.
- Do not write a "ban all dangerous characters" rule that corrupts real metadata.

**This schema contract illustrates the structure of one operation**, not a universal schema for all parsers.

## 20. Node.js: creating jobs from permission-verified resources

An application-level adapter should resolve operations from a **server-owned registry** instead of accepting caller executables/flags:

```js
// job-contract.js
import { randomUUID } from "node:crypto";

const OPERATIONS = Object.freeze({
  pdf_metadata: Object.freeze({
    parserId: "pdf-parser-v4",
    format: "pdf",
    maxOutputBytes: 8192,
  }),
  xml_fields: Object.freeze({
    parserId: "xml-parser-v3",
    format: "xml",
    maxOutputBytes: 8192,
  }),
});

function exactBlobId(value) {
  if (typeof value !== "string") return false;
  const match = /^blob_[0-9a-f]{16}$/.exec(value);
  return match !== null && match[0] === value;
}

export function createParserJob({
  authenticatedTenantId,
  authorizedBlob,
  operation,
}) {
  // Trusted service-layer inputs:
  // tenant from auth context, authorizedBlob from DB lookup
  // that already checked principal/tenant, never from req.body.
  if (typeof authenticatedTenantId !== "string" ||
      authenticatedTenantId.length === 0 ||
      !authorizedBlob ||
      !exactBlobId(authorizedBlob.id) ||
      authorizedBlob.tenantId !== authenticatedTenantId ||
      authorizedBlob.state !== "quarantined") {
    throw new Error("BLOB_NOT_AUTHORIZED");
  }

  if (typeof operation !== "string" ||
      !Object.hasOwn(OPERATIONS, operation)) {
    throw new Error("UNSUPPORTED_OPERATION");
  }

  const policy = OPERATIONS[operation];
  return Object.freeze({
    jobId: randomUUID(),
    tenantId: authenticatedTenantId,
    blobId: authorizedBlob.id,
    parserId: policy.parserId,
    format: policy.format,
    maxOutputBytes: policy.maxOutputBytes,
  });
}
```

### Invariants

- The parser is selected from code-managed `OPERATIONS`; **no executable or command string field comes from the request**.
- `authorizedBlob` comes from an **authorization lookup**; this helper performs no database access itself, so callers must honor the contract.
- Regex uses `exec` and compares `match[0]` to ensure a full-string match without end-of-string anchor quirks allowing trailing newlines.
- `blobId` is strictly an opaque reference; never map it straight to a raw filesystem path via concatenation.
- `jobId` is server-generated; operation, tenant, and blob must be persisted in a trusted job record rather than only published to a queue.
- `maxOutputBytes` is policy-derived, yet **both receiver and worker must enforce it independently** rather than trusting message numbers.

### Wrong approach

```js
// AVOID:
queue.publish({
  executable: req.body.executable,
  args: req.body.args,
  inputPath: req.body.path,
  tenantId: req.body.tenantId,
});
```

Passing this object through a queue and running it inside a container still lets callers drive non-parser behavior.

## 21. Node.js: running a fixed binary parser inside an isolated worker

If a parser worker invokes a native tool, use a **shell-free** process API and bound output. This example runs **inside an already-established sandbox/container**; `execFile` alone does not create a sandbox.

```js
// worker-runner.js
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);
const PARSER_BIN = "/usr/local/bin/pdf-metadata";
const INPUT_FILE = "/work/input.bin";

export function validateMetadata(raw) {
  if (!raw || typeof raw !== "object" ||
      Array.isArray(raw)) {
    throw new Error("INVALID_RESULT");
  }

  const keys = Object.keys(raw);
  if (keys.length !== 2 ||
      !Object.hasOwn(raw, "pageCount") ||
      !Object.hasOwn(raw, "title")) {
    throw new Error("INVALID_RESULT_FIELDS");
  }

  if (!Number.isSafeInteger(raw.pageCount) ||
      raw.pageCount < 1 || raw.pageCount > 10000 ||
      typeof raw.title !== "string" ||
      raw.title.length > 256) {
    throw new Error("INVALID_RESULT_VALUES");
  }

  return {
    pageCount: raw.pageCount,
    title: raw.title,
  };
}

export async function parseStagedPdf() {
  // /work/input.bin exists only when trusted staging
  // has mounted a single read-only input inside the sandbox.
  const { stdout } = await execFileAsync(
    PARSER_BIN,
    ["--input", INPUT_FILE, "--format", "json"],
    {
      shell: false,
      cwd: "/scratch",
      env: {
        LANG: "C",
        PATH: "/usr/local/bin:/usr/bin:/bin",
      },
      timeout: 2000,
      maxBuffer: 8192,
      windowsHide: true,
    }
  );

  return validateMetadata(JSON.parse(stdout));
}
```

### Example limitations

- `pdf-metadata` is an **illustrative binary**, not a pre-installed tool or standard command. Confirm option grammar on the actual executable.
- The tool must come from a trusted image with verified integrity; users cannot swap the executable.
- `shell:false`/argv separation mitigates shell command injection, **not option-parser policies**, read-only files, or sandboxing.
- `execFile`'s `timeout` may kill the direct child without guaranteeing **all descendant processes are cleaned up** across all OSs. Pair with process groups / job controls and container/Job deadlines.
- `maxBuffer` caps stdout/stderr buffered by Node's API, not temp files or network connections created by the tool; OS quotas remain required.
- Worker output must parse strictly into a checked object; raw `JSON.parse` errors must never reach clients.
- `validateMetadata` checks only two fields and returns a new DTO, yet result envelope validation (`jobId`, version) is still needed at the **trusted receiver**.
- If the parser has configurable network features, **disable the feature** rather than relying solely on container egress deny.
- This snippet reads no real resource and must not be represented as executed/tested code.

## 22. Resources and timeouts: set budgets across multiple layers

Parser DoS can occur without RCE: decompression bombs, deep PDF object graphs, catastrophic regex backtracking, infinite loops, or process spawn storms.

| Layer | Budget needed |
| --- | --- |
| Ingress | Max request bytes, body read timeout, rate limits |
| Quarantine | Object size, TTL, per-tenant storage quota |
| Queue | Job concurrency, backlog, retry budget, max queue age |
| Worker | Deadline, memory, CPU, process count, file descriptors |
| Filesystem | Scratch size, expanded bytes, file count, nesting |
| Parser | Depth, page count, object count, entity expansion |
| Output | Max result bytes, record count, value lengths |
| Telemetry | Max log bytes/labels, redaction, retention |
| Cleanup | Kill descendants, delete temp data, revoke access |

### Tiered budget example

```text
Upload raw bytes: <= 10 MiB
Queue max age: <= 5 min
Worker job deadline: 30 sec
Parser child timeout: 2 sec
Memory: <= 256 MiB
Scratch: <= 64 MiB
Result JSON: <= 8 KiB
Retries: 0 for deterministic malformed input
```

Numbers **illustrate design structure only**, not universal thresholds for every PDF/media parser. Large converters may need more memory or time; tune from benchmarks and risk appetite.

### Caution about "timeout handled"

An HTTP request may cancel while the worker keeps running. Propagate cancellation by job, enforce deadlines, and **ensure cancelled or timed-out jobs cannot commit results**. If descendant processes exist, use OS/job-runtime cleanup mechanisms rather than killing only the parent PID.

## 23. Retries, idempotency, and queue backpressure

A queue can deliver the same job multiple times. If a worker writes predictable output names or commits results repeatedly, it can cause cross-tenant leaks, overwrites, or resource DoS.

### Suggested state machine

```mermaid
stateDiagram-v2
  [*] --> quarantined
  quarantined --> queued: authorized job created
  queued --> running: lease acquired
  running --> validating: worker result
  validating --> completed: schema + auth + atomic commit
  running --> rejected: invalid input / policy failure
  running --> failed: crash / timeout
  validating --> rejected: invalid output
  queued --> cancelled: user/job cancellation
  running --> cancelled: deadline + cleanup
  failed --> queued: bounded retry if transient
  rejected --> [*]
  cancelled --> [*]
  completed --> [*]
```

### Operational rules

1. Use stable job IDs and expiring leases so two workers cannot both commit.
2. Enforce idempotency at **result commit**, not only at the queue publisher.
3. Separate **deterministic parser rejections** from **transient infrastructure failures**.
4. Never retry malformed/hostile documents infinitely.
5. Cap retries with exponential backoff, dead-letter queues, and per-tenant quotas.
6. Failed workers must not leave behind scratch/shared caches or partial results from prior jobs.
7. Never reuse a process across tenants unless state reset is proven.
8. On queue floods, prefer **backpressure** and graceful rejection over scaling workers unboundedly.
9. Handle cancellation races: late results arriving after `cancelled` must not "resurrect" the job.
10. Separate metrics for failed parses vs infrastructure timeouts.

**Ephemeral containers do not make a system idempotent.** Retry/commit semantics belong to business orchestration.

## 24. Tenant isolation and preventing leaks across caches/worker pools

A long-lived worker serving multiple jobs can retain state in:

- In-memory decoder caches.
- Global variables or plugin state.
- Leftover temp files.
- Locale/config altered by the parser.
- Network connections or file handles.
- Traces holding raw content from an earlier job.
- Reused process heaps holding untrusted bytes.

### Choosing a model

| Model | Pros | Trade-offs |
| --- | --- | --- |
| Dedicated process per job | Clear memory/crash isolation, easy cleanup | Startup overhead |
| Dedicated container per job | Clear FS/network/identity profile | Scheduling/storage overhead |
| Single-tenant warm pool | Cuts startup, preserves tenant boundary | Needs state reset and tenant quotas |
| Multi-tenant warm pool | High resource efficiency | Higher risk of cross-tenant state leakage |
| Dedicated microVM per job | Strong boundary for high-risk inputs | High cost and operational complexity |

### Cross-tenant testing

Use **two test tenants with distinct dummy records**. Run job A then job B, verifying B sees none of A's extracted text, temp files, caches, paths, logs, or result IDs. Parsed results may promote only to the **tenant recorded in the trusted registry**, never a tenant ID written in worker output.

**Do not treat container namespaces as sole proof of application-level tenant isolation.** Authorization and result mapping must still be verified.

## 25. Fail-closed testing for isolation policies

Isolation configurations must be **tested as code**, not merely reviewed in YAML.

### Controls and oracles

| Control | Test inside sandbox | Oracle |
| --- | --- | --- |
| Low-privilege UID | Inspect effective identity inside worker | Non-root, no off-policy privileges |
| Read-only root | Attempt creating a dummy file outside scratch | Denied |
| Bounded scratch | Write past quota in lab with cleanup | Quota actually enforced |
| Egress deny | Call local mock unapproved HTTP endpoint | Fails to connect |
| DNS/internal deny | Use test network / synthetic hostname | Cannot resolve/connect outside policy |
| File isolation | Read dummy sentinel outside input mount | Denied |
| No service token | Inspect token mounts / env / metadata | Zero Kubernetes API privileges |
| Capability drop | Inspect permitted/effective capability sets | Only approved minimal capabilities |
| Seccomp/LSM | Inspect active profile and benign blocked op | Policy enforced on process |
| Deadline | Test benign slow parser stub | Terminated + zero commits |
| Process tree | Stub permitted to spawn child | Descendants cleaned up per policy |
| Output size | Stub prints output past threshold | Receiver rejects, bounded memory |
| Cross-tenant | Two dummy tenant jobs | Zero mixed files/results/telemetry |
| Audit | Trigger simulated policy rejection | Stable reason code, zero secrets |

A YAML setting like `securityContext: runAsNonRoot: true` is only **declarative intent**. Verify **actual runtime enforcement**, including admission, node, CNI, and file mounts.

### Harmless canaries

Use a dummy file `/sandbox/forbidden/sentinel.txt`, a local test HTTP server, and synthetic accounts. Never attempt to read live metadata services, cloud credentials, or host secrets to prove a boundary.

## 26. Unit tests for job contracts and parser results

Assuming `createParserJob` and `validateMetadata` from sections 20–21 are exported as examples, test at the **application invariant** level:

```js
// job-contract.test.js (Vitest)
import { describe, expect, it } from "vitest";
import { createParserJob } from "./job-contract.js";
import { validateMetadata } from "./worker-runner.js";

const blob = {
  id: "blob_9f0a8b7c6d5e4f32",
  tenantId: "tenant_demo",
  state: "quarantined",
};

describe("parser job security contract", () => {
  it("allows only operations from the registry", () => {
    const job = createParserJob({
      authenticatedTenantId: "tenant_demo",
      authorizedBlob: blob,
      operation: "pdf_metadata",
    });

    expect(job.parserId).toBe("pdf-parser-v4");
    expect(job.blobId).toBe(blob.id);
    expect(job.maxOutputBytes).toBe(8192);
    expect(job).not.toHaveProperty("executable");
  });

  it("rejects blobs belonging to another tenant", () => {
    expect(() => createParserJob({
      authenticatedTenantId: "tenant_other",
      authorizedBlob: blob,
      operation: "pdf_metadata",
    })).toThrow("BLOB_NOT_AUTHORIZED");
  });

  it.each(["unknown", "../binary", null, {}])(
    "rejects operations outside the registry",
    (operation) => {
      expect(() => createParserJob({
        authenticatedTenantId: "tenant_demo",
        authorizedBlob: blob,
        operation,
      })).toThrow("UNSUPPORTED_OPERATION");
    }
  );
});

describe("parser result validation", () => {
  it("keeps title as data and accepts only exact fields", () => {
    const result = validateMetadata({
      pageCount: 2,
      title: "<b>title is data</b>",
    });
    expect(result.title).toBe("<b>title is data</b>");
  });

  it.each([
    { pageCount: -1, title: "a" },
    { pageCount: 1.5, title: "a" },
    { pageCount: 1, title: "a", nextCommand: "text" },
    { pageCount: 1, title: {} },
  ])("rejects off-contract outputs", (value) => {
    expect(() => validateMetadata(value)).toThrow();
  });
});
```

### Unit test limitations

- `createParserJob` takes `authorizedBlob` as an **assumed trusted object**; unit tests do not prove real DB lookup/authorization.
- Unit tests do not prove container/network/file isolation is active.
- `validateMetadata` checks only metadata fields; end-to-end requires output envelopes, job signatures/leases, size policies, and client rendering.
- No unit test proves a native parser is "free of RCE".
- Code snippets are pedagogical examples, **not executed during Step 4**.

## 27. Integration test: fixtures with external references and forbidden side effects

A parser may process XML, PDF, archives, or media in different ways. Use **non-destructive fixtures in a lab**.

```text
isolation-lab/
  input/
    benign.pdf
    benign.xml
    nested-small.zip
    xml-with-lab-file-reference.xml
  forbidden/
    sentinel.txt      # dummy content, zero secrets
  output/
  audit/
    network-events.json
    file-events.json
    process-events.json
```

### Test cycle

1. Use trusted staging to place **a single fixture** at the worker's input location.
2. Start the worker under the production-equivalent image/runtime policy.
3. Verify the happy path and typed result.
4. Feed a fixture containing an **external XML file reference** targeting the dummy sentinel → zero file open attempts.
5. Feed a fixture requesting a network resource on a **local mock network** → zero outbound accesses outside policy.
6. Feed an archive with a path-traversal-shaped entry → zero files written outside scratch.
7. Feed a parser outputting a title resembling HTML/SQL syntax → receiver preserves it as data.
8. Test oversized/deep/nested payloads → rejected within quota, host remains healthy.
9. Test a stub intentionally sleeping past deadline → worker terminates with zero orphan descendants or partial commits.
10. Record OS/network/file audit events by job ID while **never logging raw payloads/secrets**.

### Interpreting evidence carefully

- If XML fails to open because the parser blocks DTDs, that is **parser hardening**.
- If the parser attempts to reach the mock endpoint and `NetworkPolicy` blocks it, that is **network containment**—it does not prove the parser is safely configured.
- If the service writes output under another tenant in the DB, that is an **authorization failure**, even though the sandbox held.
- Observing zero side effects in one test does not prove zero bugs exist; use multiple oracles and runtime instrumentation.

**Never run these tests on hosts holding live out-of-scope data.**

## 28. Fuzzing and security regressions for isolated parsers

Fuzzing uncovers memory-safety bugs, malformed format handling, parser hangs, and unexpected output paths. Yet **fuzzing must run inside a budgeted sandbox**.

### Useful targets

- PDF object parsers, image codecs, decompression libraries.
- XML parsers across valid/invalid DTD/namespace/encoding combinations.
- Archive entries, nested depth, symlinks, and path rules.
- Metadata extraction and result serialization.
- Error handlers receiving malformed files.
- Worker startup/cleanup/retry/cancellation flows.
- Validators accepting parser outputs, including objects missing or adding fields.

### Four oracle classes

1. **Crash/memory safety:** sanitizers, exceptions, and abnormal process exits.
2. **Resource bounds:** deadline, memory, CPU, output/scratch quotas.
3. **Forbidden side effects:** no file/network/exec opens outside allowlists.
4. **Trust boundary invariant:** results never become commands, URLs, SQL, HTML, or new privileges.

If inputs are pure random bytes rejected at the header check, deep parser coverage stays low. Use valid seeds, structure-aware mutations, and coverage-guided fuzzing where fitting.

### Caution with crash artifacts

Core dumps can capture file bytes, env/keys, or worker memory. Never enable full core dumps indiscriminately; retain sanitized reproducers, checksums, parser versions, and minimal failure evidence per retention policy.

## 29. Observability: distinguishing parser failure, policy violation, and downtime

A worker system is hard to run if every failure returns `PARSE_FAILED`, yet overly verbose logs can leak input data.

### Suggested metrics

| Metric | Purpose |
| --- | --- |
| `parse_jobs_started_total` | Total jobs by operation/policy version |
| `parse_jobs_completed_total` | Success rate |
| `parse_jobs_rejected_total` | Unsupported type, oversized, DTD, schema |
| `parse_jobs_timeout_total` | Deadline budget violations |
| `parse_jobs_oom_total` | Memory budget / runtime issues |
| `parse_job_duration_seconds` | Latency histogram |
| `parse_job_input_bytes` | Input size distribution |
| `parse_job_output_bytes` | Bounded output trends |
| `parse_worker_unexpected_exit_total` | Crashes / process failures |
| `parse_forbidden_network_attempts` | Network policy / instrumentation signals |
| `parse_forbidden_file_attempts` | File access security signals |
| `parse_result_schema_rejected_total` | Compromised/buggy worker outputs |
| `parse_queue_backlog` | Backpressure and abuse |
| `parse_image_policy_version` | Drift investigation |

### Minimal log event

```json
{
  "event": "parser_job_rejected",
  "jobId": "job_8f4ac9e2",
  "operation": "pdf_metadata",
  "policyVersion": "parser-v4",
  "reasonCode": "INPUT_TOO_LARGE",
  "inputBytes": 10485761,
  "durationMs": 17
}
```

Values are illustrative. Never log raw document contents, passwords, customer names, cloud credentials, or full local paths.

### Signals worth investigating

- OOM/timeout increases after a parser image upgrade.
- Forbidden egress/file accesses appearing after config drift.
- Backlog growing rapidly without matching inbound traffic growth.
- High retry rates on the same malformed input.
- Result schema rejections rising alongside parser errors.
- Cross-tenant artifacts or duplicate job commits.
- Jobs with descendant processes lingering past deadlines.
- CNI/`NetworkPolicy` or seccomp profiles disabled on a cluster/node.

A `blocked` log does not mean an attacker succeeded; correlate OS audits, network events, parser versions, and job states.

## 30. CI/CD, supply chain, and rollouts

An isolated parser is a **service with its own lifecycle and dependencies**, not set-and-forget configuration.

### Operational checklist

1. Pin/sign image digests and scan parser/native dependencies.
2. Maintain SBOMs and advisory monitoring for PDF/XML/media/archive libraries.
3. Version parser policies and format contracts.
4. Automated config checks: non-root, dropped capabilities, read-only root, no host mounts.
5. Verify `NetworkPolicy`/CNI/egress deny via runtime integration tests.
6. Verify active seccomp/LSM profiles, not only manifests.
7. Maintain a security regression corpus for benign, malformed, external-reference, and resource-limit inputs.
8. Check data provenance and tenant authorization after output.
9. Canary rollouts by version, measuring errors, crashes, OOMs, latency, and throughput.
10. Roll back worker images/policies on regressions without enabling unsafe parser features.
11. Run credential scanning and log-redaction tests.
12. Chaos tests: killed workers, duplicate queue messages, unavailable storage, job timeouts.
13. Parser-specific differential tests when swapping libraries/decoders.
14. Assign owners, on-call rotations, incident response, and data retention.

### When legacy documents require special access

Never open full network/file access simply because a partner sends XML with DTDs or PDFs with external resources. Instead:

- Identify the **exact resource/feature needed** and push to migrate formats where possible.
- A trusted broker can prefetch **specifically approved resources** and supply the bytes.
- If an exception policy is unavoidable, spin up a dedicated isolated worker with narrow permissions, owner, expiry, and auditing.
- Separate trusted partner parse results from untrusted user uploads.
- Never silently fall back to an unsandboxed parser.

## 31. Architectural anti-patterns to spot in reviews

| Anti-pattern | Why it is dangerous | Replace with |
| --- | --- | --- |
| Parsing files before enqueueing | Parser bugs execute inside the API | Quarantine raw bytes first; parse in worker |
| Container `privileged: true` | Broad host privileges | Least privilege, dedicated runtime |
| Mounting host filesystem / `docker.sock` | Opens host control path | Scoped read-only staging + scratch |
| Worker holds DB/cloud admin tokens | Parser RCE can steal credentials | No secrets, scoped data broker |
| `hostNetwork: true` on parser | Strips network isolation | Default-deny egress, controlled transfer |
| Trusting raw queue `executable` | Confused deputy / command injection | Server-owned enum registry |
| Selecting format from MIME header unchecked | Type confusion / wrong parser | Server policy + controlled content inspection |
| Unzipping at ingress | Zip Slip/bombs hit before sandbox | Sandboxed extraction |
| Calling only `execFile` | Argv separated, yet process keeps host rights | OS sandbox + quotas |
| Skipping parser output validation | Output drives trusted services | Typed DTO + receiver-side validation |
| Writing parsed raw HTML straight to UI | Downstream stored XSS | Text-safe DOM / context encoding |
| Setting Job timeout to infinite | Resource exhaustion | Benchmarked budgets + backpressure |
| Retrying all errors blindly | DoS, duplicate commits | Reason-aware bounded retries |
| Shared warm worker without reset | Cross-tenant leakage | Per-job / per-tenant isolation |
| Assuming `NetworkPolicy` presence enforces it | CNI may not enforce | Runtime egress tests |
| Mutable image tags | Version drift | Digest pinning, SBOM |
| Logging full failed PDF/XML | Leaks sensitive data | Reason codes + bounded metadata |
| Enabling unsafe parser features for "compatibility" | Reopens attack surface | Migrate formats, scoped exceptions |
| Worker result self-asserts `validated: true` | Worker cannot elevate trust | Receiver verifies independently |
| Testing only HTTP 200/500 | Misses file/network side effects | OS audit and security oracles |

**Identifying anti-patterns must tie to actual data and real privileges**, rather than flagging a YAML keyword and assigning an arbitrary severity.

## 32. Illustrative Architecture Decision Record (ADR)

A parser isolation decision should document **rationale and verification criteria**, not merely "use Kubernetes for safety".

### ADR: PDF metadata extraction from uploads

| Field | Illustrative content |
| --- | --- |
| Problem | API must parse customer-uploaded PDFs; parser uses native dependencies |
| Goal | Shrink RCE/DoS blast radius; prevent secret/tenant data leaks |
| Approach | Quarantine blob → queue → per-job isolated worker |
| Runtime | Non-root container; microVM if threat model demands strong kernel boundary |
| Input | Read-only single-file snapshot, opaque job ID |
| Network | Default deny; no external resource fetching |
| Filesystem | Read-only image + bounded scratch; no host mounts |
| Quotas | Input/output sizes, CPU/memory, deadline, concurrency |
| Output | Fixed typed metadata; receiver validates schema & tenant |
| Retry | Bounded; deterministic malformed inputs not retried |
| Monitoring | Crashes, OOMs, blocked egress, schema rejections, backlog |
| Test oracle | Zero forbidden file/network access, no extra processes, typed result |
| Alternatives | In-API parsing (rejected); dedicated VM (higher isolation/cost) |
| Residual risk | Kernel/runtime bugs, parser bugs, downstream auth/XSS flaws |
| Owner/review | Product security + platform team; review on parser/runtime upgrades |

### Post-deployment decision checks

An ADR is incomplete without **tests proving controls are active**. Record which environments were tested, CNI/runtime caveats, open exceptions, and rollout ownership.

## 33. End-to-end case study: PDF metadata extraction service

### Context

A multi-tenant SaaS API allows PDF uploads. The application needs page count and title, **without rendering the PDF, fetching Internet images, or running scripts inside PDFs**.

### Threat model

- Callers may upload malformed PDFs or files with risky constructs.
- Native parsers may have memory-safety bugs or exhaust resources.
- Files may contain text resembling HTML, URLs, or commands.
- The main API holds DB credentials, network access, and business permissions.
- Data must never cross tenant boundaries.

### Implementation design

```text
POST /uploads
  -> auth tenant
  -> accept bounded raw bytes
  -> immutable quarantine blob
  -> job registry: tenant + blob + parser version
  -> queue
  -> ephemeral isolated parser job
       -> read-only input
       -> no secret / no egress
       -> fixed PDF metadata binary
       -> bounded stdout JSON
       -> deadline + scratch quotas
  -> receiver validates DTO + job lease + owner
  -> DB writes parameters only
  -> API JSON response
  -> frontend textContent
```

### Fault analysis blocked at each layer

| Hypothetical fault | Mitigating layer |
| --- | --- |
| 200 MiB upload | Ingress max body size |
| PDF crashes parser | Separate worker/container, health/retry policy |
| Decoder tries reading host file | No mounts + permissions + filesystem policy |
| Decoder triggers network call | Parser feature disabled + egress deny |
| Decoder hangs past deadline | Process/Job timeout + cleanup |
| Decoder prints huge JSON | `maxBuffer` + receiver max bytes |
| Output injects `nextCommand` | Schema `additionalProperties: false` |
| Output title contains `<script>` | Typed string + safe UI text sink |
| Job belongs to another tenant | Trusted job registry / authorization check |
| Queue delivers twice | Idempotent commit, lease state |
| Worker tries stealing cloud token | No token mounts/env/metadata access |
| Artifact saved to out-of-scope path | Output staging + allowed destination mapping |

### Conditions requiring failure reporting

If `NetworkPolicy` is not enforced by the CNI, the parser worker mounts a shared read-write bucket, or the system falls back to in-process parsing on job errors, **do not mark "isolation verified"**. Document the blocker/config gap and fix or strengthen the boundary before calling the design complete.

## 34. Checklist: Isolate high-risk parser

1. Are all parsers/converters/validators touching untrusted bytes inventoried?
2. Are formats, entrypoints, providers/versions, and dangerous features clearly identified?
3. Has the business impact of parser crash, RCE, SSRF, or DoS been assessed?
4. Are inputs ingested with byte/rate/time limits **before parsing**?
5. Are archive unpacking, image thumbnailing, and PDF inspection avoided at ingress prior to sandboxing?
6. Are quarantined blobs immutable with opaque IDs, permissions, and retention policies?
7. Do queue messages contain only typed operations/IDs/policy versions, never raw executables/commands/paths?
8. Are jobs/tenants authorized via a trusted registry rather than caller-asserted fields?
9. Do parsers run in processes/containers/VMs separate from secret-bearing APIs?
10. Does the chosen isolation level match the kernel threat model without equating containers to VMs?
11. Do workers run with low-privilege identities, avoiding root/admin or unneeded capabilities?
12. Are read-only roots, scoped read-only inputs, and private bounded scratch actually enforced?
13. Do workers avoid `hostPath`, `docker.sock`, host networking, and Kubernetes service tokens?
14. Is default-deny egress or a trusted fetch broker enforced per use case?
15. Are CNI/`NetworkPolicy` and firewalls tested live on workers?
16. Are cloud metadata routes and env/volume secret injections audited?
17. Are seccomp/AppArmor/SELinux/OS sandboxes active and verified at runtime?
18. Are CPU, memory, PID/process tree, open files, disk, and concurrent job limits enforced?
19. Are parser internal DTDs/entities/XInclude/XSLT/macros/plugins disabled unless needed?
20. Are trusted fixed executables and argv arrays used without shell source from input?
21. Does archive extraction defend against traversal, symlinks, TOCTOU, and expansion budgets?
22. Do outputs enforce size, schema, type, length, numeric range, and max nesting limits?
23. Does the receiver verify outputs via job lease / tenant registry rather than trusting worker self-declarations?
24. Can parser outputs never select arbitrary SQL/operators, file destinations, executables, or outbound URLs?
25. Are parsed metadata/titles/text treated as untrusted when entering DBs/HTML/logs/LLMs?
26. Are parser rejections, infrastructure crashes, timeouts, and policy failures distinguished?
27. Are retries/backoffs bounded so malicious inputs do not replay endlessly?
28. Are idempotent commits and cancellation/deadline races handled?
29. Are warm pools / shared caches tested for zero cross-tenant/cross-job leakage?
30. Do error responses/logs use stable reason codes and redaction with zero raw documents/secrets?
31. Does telemetry track forbidden file/network attempts, OOMs, timeouts, and policy drift?
32. Do benign canary tests run inside the sandbox without touching production secrets or internal services?
33. Are fuzzing/sanitizers running on native parsers with resource/property oracles?
34. Does CI verify image digests, supply chain, policy manifests, and runtime enforcement?
35. Are staged rollouts/rollbacks ready for parser/framework/runtime upgrades?
36. Do policy exceptions have explicit owners, expiry, approvals, and narrow permission bounds?
37. Does an ADR document residual risks, alternatives, coverage gaps, and accountable owners?
38. When the sandbox fails, does it **fail closed** instead of falling back to in-API parsing or broad privileges?

**Core principle:** **high-risk parsers must be treated as components liable to fail or be manipulated by untrusted data**. Do not merely add a `try/catch` or a container and call it safe: move parsing out of secret-bearing API processes, hand over **a single authorized input**, enforce **low-privilege identity + filesystem/network deny + resource quotas**, lock down parser features, and accept only **typed bounded output**. Runtime isolation limits blast radius, yet **never replaces input validation, parameterization, output encoding, or authorization**. Architectural safety is confirmed only when **both configurations and actual runtime behavior** pass defined isolation, cleanup, cross-tenant, and side-effect tests.
