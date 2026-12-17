# Isolated Parsers, Sanitizers, and Serializers

## Purpose and Scope

Applications routinely receive user-controlled HTML, Markdown, XML, images, Office documents, archives, or JSON. To display, preview, convert, or export them, the system must parse the data, apply policy, and serialize it into an output format. Each step processes a complex language and can harbor parser bugs, logic flaws, or abnormal resource consumption. If all three steps run together inside the application process holding database credentials, file read permissions, and network connectivity, a flaw in a parser or sanitizer can escalate into full system compromise.

Isolating parsers, sanitizers, and serializers is an architecture that places untrusted content processing inside least-privilege execution boundaries communicating over typed data contracts with resource limits. The parser turns bytes into a bounded data structure; the sanitizer applies an allowlist policy onto the parsed structure; the serializer produces output for the specific format and context. Each step receives only the data it needs, without independently deciding resource access permissions or making arbitrary network calls.

This lesson belongs to the **Reference Architecture** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain guides the design of controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across contexts such as HTML, JavaScript, URLs, and JSON. Isolation architecture limits blast radius when a parser or transformer encounters malicious data; it complements validation, sanitization, contextual encoding, and authorization.

Core principles:

- Process untrusted files and markup in separate workers/processes, without sharing privileges or credentials with the web application.
- Separate parsing, policy sanitization, and serialization; each step has its own input/output schema and limits.
- Use allowlists for rich content structures; never treat successful parsing as safe content.
- Disable network egress and restrict filesystem, secrets, syscalls, and OS permissions inside workers.
- Bound bytes, CPU, memory, wall-clock time, nesting depth, node count, page/pixel count, and concurrency.
- Pass only typed data over IPC; never pass arbitrary runtime objects or arbitrary file paths.
- Fail closed when parsing, sanitization, serialization, or artifact checks fail; never fall back to raw content.
- Attach revision, policy version, and renderer version to artifacts so they can be revoked or regenerated when policies change.

## 1. Threat Model and Trust Boundaries

Parsers and renderers often process complex structured data. A file can exploit a memory safety flaw or parser bug; an archive can expand to huge sizes; a document can contain external relationships; HTML can trigger resource loads; a sanitizer can miss a construct; a serializer can encode for the wrong context.

### 1.1. Assets to Protect

- Application credentials, secrets, sessions, and tokens.
- Databases, object storage, filesystems, and other tenants' data.
- Metadata services, loopback services, internal networks, and cloud services.
- Queues, worker pools, and shared CPU/memory resources.
- Raw sources, sanitized derivatives, previews, and export artifacts.
- Integrity of published content and the audit trail.

### 1.2. Attackers and Scenarios

- A user submits malformed HTML/XML/JSON or a crafted document.
- A user uploads an archive with a massive entry count or extreme decompression ratio.
- A document contains external URLs, external entities, embedded objects, macros, or file references.
- One tenant attempts to access another tenant's artifacts, temp files, or jobs.
- A parser dependency has a vulnerability triggered by container-valid but content-malicious input.
- A worker hangs, crashes, exhausts memory, or generates oversized output.

### 1.3. Isolation Limits Blast Radius; It Does Not Prove Content Safety

Isolation does not replace content inspection. A parser inside a container can still emit a dangerous AST; a sanitizer in a separate process can still have bugs; a separate serializer can still emit context-unsafe HTML/URLs. Isolation's goal is to restrict privileges and resources so a flaw in one step does not automatically grant control over the main application.

Do not grant a worker permission to read all files, access the database, or call metadata endpoints merely because it runs in a container. Do not use a generic `trusted=true` flag after content passes through one step.

## 2. Reference Pipeline Architecture

```mermaid
flowchart TD
  A[Upload/API boundary] --> B[AuthZ + request limits]
  B --> C[Quarantine storage]
  C --> D[Job broker]
  D --> E[Parser sandbox]
  E --> F[Typed canonical document model]
  F --> G[Sanitizer sandbox]
  G --> H[Policy-bound sanitized model]
  H --> I[Serializer sandbox per target]
  I --> J[Artifact validation]
  J --> K[Private artifact storage]
  K --> L[Authorized preview or download]
```

This flow separates trust boundaries:

1. **Application boundary** authenticates users, checks permissions, limits uploads, and creates jobs.
2. **Quarantine storage** holds unprocessed files, does not serve them inline, and does not let workers pick arbitrary paths.
3. **Parser sandbox** reads bytes in an environment without credentials or network, producing a document model matching a bounded schema.
4. **Sanitizer sandbox** applies a versioned allowlist/policy to the parsed structure.
5. **Serializer sandbox** transforms the policy-approved model into a specific output target such as HTML preview, PDF, or JSON.
6. **Artifact validation** checks format, size, metadata, policy version, and job state before publishing.
7. **Delivery boundary** checks authorization again upon preview/download; an artifact ID does not replace access control.

For HTML, the parser and sanitizer may share a parser library or run in the same worker to avoid re-parsing with a different grammar. Architecturally, responsibilities and policies must still remain distinct. If deployed as separate processes, pass only a canonical typed tree with an explicit schema; never pass raw objects or HTML strings and assume they are safe.

## 3. Responsibilities of Each Component

| Component | Receives | Performs | Must not do |
| --- | --- | --- | --- |
| Intake/API | Request, metadata, file bytes | AuthZ, media type, size/quota, create job ID | Must not parse complex documents in the web process. |
| Parser | Read-only input stream or scoped object handle | Parse grammar, detect structure, emit typed model | No network fetch, no macro/script execution, no arbitrary filesystem reads. |
| Sanitizer | Typed model + policy version | Allowlist nodes/attributes/protocols, drop out-of-policy structures | Must not open URLs, files, or plugins; must not trust client flags. |
| Serializer | Sanitized typed model + target config | Serialize for exact target/context, apply encoding | Must not pull raw HTML or unverified source into templates. |
| Artifact validator | Output bytes + job metadata | Verify format, size, metadata, and provenance | Must not publish an artifact solely because process exit code is 0. |
| Broker/publisher | Job state and artifact reference | Orchestration, ownership, retries, publish/cleanup | Must not let workers pick tenant, storage path, or permissions. |

### 3.1. Parser

The parser only converts bytes into a structure according to a supported grammar. The parser does not decide whether content is permitted to be displayed. A file can parse successfully while still containing event attributes, disallowed URLs, embedded objects, or policy-violating content.

The parser must:

- Support only formats the product actually needs.
- Check file signatures/containers and parse by format; never trust client-supplied extensions or MIME types.
- Enforce byte, nesting, token, node, entry, page, image-pixel, and time limits.
- Disable DTDs/external entities in XML unless required by the feature; prevent the parser from fetching external resources.
- Never execute macros, scripts, embedded objects, or plugins.
- Produce output matching a versioned schema rather than returning arbitrary object graphs.
- Stop on malformed input or budget exhaustion; never guess and fall back to raw source.

### 3.2. Sanitizer

The sanitizer enforces product policy. For rich HTML, policy may permit a specific set of elements, attributes, CSS properties, and URL schemes. For a document model, policy may strip embedded content, external relationships, unsupported nodes, and sensitive metadata.

The sanitizer must:

- Operate on a parser-aware structure; never use regexes to strip tags or attributes.
- Rely on a feature-specific allowlist; drop unknown structures by default.
- Validate URL schemes/hosts by context and policy; never fetch URLs itself.
- Strip event handlers, scriptable/embedded content, and unsupported attributes.
- Bound node count, depth, text bytes, link count, image count, and style complexity.
- Attach policy ID/version and record allow/remove/transform decisions.
- Never allow clients to pass `isSanitized`, `trustedHtml`, or a policy version to bypass this step.

Sanitized HTML is suitable only for the HTML sink and the defined policy. It is not automatically safe when placed into JavaScript, CSS, URLs, SQL, shell, or logs. The serializer must still encode/serialize per target.

### 3.3. Serializer

The serializer produces a specific output format from the typed model. Each target has its own grammar and hazards: HTML, JSON, XML, PDF, email, or document packages. There is no single generic serializer that produces safe output for every context.

The serializer must:

- Accept only models that passed the policy gate appropriate for the target.
- Use standard serializer/template libraries; never manually concatenate strings for JSON/XML/HTML.
- Encode according to exact context and media type; HTML text, attributes, URLs, JSON, and XML each have distinct semantics.
- Never fetch external resources or access the filesystem arbitrarily.
- Enforce output byte/page/object limits and timeouts.
- Record target format, renderer version, and policy provenance in job metadata.
- Never inject scripts, event handlers, external relationships, or out-of-policy metadata.

## 4. Process- and OS-Level Isolation

A trustworthy security boundary usually requires a separate process or container with its own OS identity and privileges. Creating threads, class loaders, or modules inside the same process is insufficient to contain memory corruption bugs or native library compromise.

### 4.1. Least Privilege

Each worker should run under a dedicated identity, never sharing the web application's or database service's identity:

- Unprivileged UID/GID on Linux or AppContainer/low-privilege identity on Windows.
- Read-only root filesystem; mount only scoped temporary input/output directories for the job.
- Do not mount host root, Docker socket, Kubernetes service account tokens, or secrets directories.
- No database credentials, cloud credentials, or application sessions.
- No permission to spawn child processes unless required; if required, permit only fixed executables.
- No access to unnecessary devices, kernel interfaces, or capabilities.
- Bound file descriptors, process count, thread count, and handles.

### 4.2. Network Isolation

Parsers, sanitizers, and serializers generally do not need Internet or internal network access. By default:

- No outbound network routes, or egress is denied.
- Do not resolve/fetch URLs embedded in documents.
- Disallow loopback, private, link-local, and metadata addresses.
- No proxy credentials inside the worker.
- If a feature requires fetching external images/resources, offload to a dedicated fetch service with SSRF policy, allowlists, DNS/IP validation, redirect limits, byte/time limits, and auditing.

Do not open full egress just so a PDF renderer can load fonts or images. Self-host permitted assets or supply a pre-fetched, vetted asset bundle via the broker.

### 4.3. Filesystem Isolation

- Mount input read-only or pass it via a scoped stream/object handle.
- Write output to a job-specific directory, never using a client-supplied path.
- Keep temp directories inside the sandbox with quotas and clean them up when the job finishes.
- Deny workers access to home directories, SSH keys, application configs, or the host filesystem.
- Block path traversal and symlink escapes; resolve paths under the granted root and refuse to follow out-of-policy links.
- Bound file count, expanded bytes, and disk usage.
- Never serve files directly from quarantine or temp directories.

### 4.4. OS-Level Controls

Depending on the platform, combine:

- Linux namespaces, cgroups, seccomp, AppArmor, or SELinux.
- Non-privileged containers, read-only rootfs, and capability drops.
- Windows Job Objects, AppContainer, restricted tokens, and dedicated filesystem ACLs.
- CPU/memory/process/file limits at the orchestrator.
- Workload-level network policies/egress firewalls.

Containers are not absolute boundaries if configured as privileged, given host mounts, or sharing broad kernel permissions. Choose the isolation level based on parser complexity, data sensitivity, and threat model; workloads handling untrusted files may require microVMs or stronger sandboxes than standard containers.

## 5. Resource Limits and DoS Prevention

Parsers and serializers can be abused to exhaust CPU, memory, disk, or queues. Limits must be enforced before and during processing, not just by checking final output.

| Budget | Example limit | Rationale |
| --- | --- | --- |
| Input bytes | Maximum upload/body bytes | Block oversized payloads before parsing. |
| Expanded bytes | Maximum archive expansion | Defend against archive/decompression bombs. |
| Entry/file count | Maximum archive entries and embedded files | Block millions of tiny files. |
| Nesting depth | Maximum XML/JSON/HTML/document depth | Prevent recursion and parser stack exhaustion. |
| Node/token count | Maximum AST nodes/tokens | Bound structural complexity. |
| Image pixels/frames | Maximum dimensions, total pixels, frames | Prevent image bombs and decode memory spikes. |
| Page count | Maximum PDF/document pages | Bound rendering cost. |
| CPU/wall-clock | Per-stage deadline | Terminate hung or excessively slow parsers/renderers. |
| Memory | Per-process/container cap | Prevent workers from starving application memory. |
| Output bytes | Maximum serialized artifact size | Block output amplification. |
| Concurrency/queue | Per-tenant and global active jobs | Prevent one tenant from monopolizing the worker pool. |

Exact numbers must be derived from workload and capacity testing. Use both global caps and per-tenant quotas; bound queue wait times, retry counts, and concurrent jobs. Never block a synchronous HTTP request waiting on a long PDF render.

### 5.1. Deadlines and Killing Workers

Each stage needs its own deadline plus an overall deadline:

- Short parser deadline suited to format/input size.
- Sanitizer deadline bounded by node count and policy complexity.
- Serializer deadline scaled by target/page count.
- Overall job has a maximum wall-clock budget and retry budget.

When a deadline expires, the broker must terminate the process/container, reclaim resources, mark the job failed/timed out, and clean up temp files. Do not merely cancel a Future or stop awaiting in the parent if the child process keeps running.

### 5.2. Backpressure and Fairness

- Bound queues by job count and total input bytes.
- Bound concurrent jobs per user/tenant and per renderer type.
- Apply admission control before accepting additional heavy uploads.
- Prioritize or isolate queues for audit/security-critical jobs.
- Do not infinitely retry deterministic malformed-input failures.
- Use exponential backoff for recoverable, idempotent dependency errors.
- Emit metrics for queue wait, worker saturation, timeouts, kills, and output size.

## 6. IPC Contracts Between Stages

Process isolation only helps if inter-stage communication is also controlled. Never pass Java object serialization, pickles, arbitrary class names, or raw pointers over IPC. Use a data-only schema such as JSON/CBOR/Protocol Buffers that is defined, versioned, and bounded.

### 6.1. Job Envelope

Conceptual envelope example:

```json
{
  "schemaVersion": 1,
  "jobId": "job_01J...",
  "tenantRef": "tenant_opaque_42",
  "inputRef": "quarantine-object-opaque-id",
  "inputFormat": "html",
  "targetFormat": "sanitized-html",
  "policyId": "rich-content-v4",
  "deadlineMs": 8000
}
```

The broker generates `jobId`, `tenantRef`, `inputRef`, policy, and deadline after verifying permissions. Workers must not pick the tenant, object key, filesystem path, network URL, or policy ID. This example illustrates only the envelope; never send bearer tokens or credentials in messages.

### 6.2. Typed Output

The parser can return a document model:

```json
{
  "schemaVersion": 1,
  "documentType": "rich-document",
  "nodes": [
    { "type": "paragraph", "children": [
      { "type": "text", "value": "Example text" }
    ] }
  ],
  "parserVersion": "parser-build-id"
}
```

The schema must define node types, field types, max lengths, max depth, and unknown-field behavior. Never allow the model to carry functions, class names, executable expressions, arbitrary URI fetch instructions, or arbitrary object references.

Sanitizer output should carry explicit metadata:

```json
{
  "schemaVersion": 1,
  "policyId": "rich-content-v4",
  "policyVersion": 4,
  "sourceRevision": "rev_17",
  "nodes": [
    { "type": "paragraph", "children": [
      { "type": "text", "value": "Example text" }
    ] }
  ]
}
```

Provenance metadata helps the publisher verify the artifact was built from the right revision and policy. It is not sole proof of safety; the broker still must verify job state and output.

### 6.3. Message Authentication and Ownership

- Restrict IPC channels to the designated worker identity.
- Bind the job ID to tenant, actor, source revision, and target format on the broker side.
- Allow the worker to read only the object granted to the current job.
- Have the broker generate or namespace output references.
- Reject messages failing schema, version, tenant, job state, or size limits.
- Never let workers specify callback URLs; use preconfigured internal queues/topics.
- Prevent workers from accessing another job's artifacts by guessing IDs.

## 7. Parser Isolation by Content Type

Each format carries distinct parser risks. Enable only required parsers and disable unused extensions.

### 7.1. HTML and Markdown

- Use a standard HTML parser and parser-aware sanitizer.
- Do not fetch images, iframes, stylesheets, or scripts from URLs in the content during parsing.
- Never execute scripts or event handlers.
- Bound node count, nesting depth, attribute count, text bytes, and CSS complexity.
- Handle SVG/MathML/custom elements via a dedicated allowlist; drop by default if unneeded.
- Test the resulting DOM after browser parsing to catch parser differentials.

Markdown parsers may support raw HTML, links, images, extensions, or embedded directives. Disable unnecessary raw HTML/extensions; HTML output must still pass through a sanitizer before preview.

### 7.2. XML

- Disable DTDs and external general/parameter entities if unneeded.
- Disable external schema/stylesheet resolution and XInclude when unused.
- Prevent the parser from reading local files or fetching URLs via entities/references.
- Bound entity expansion, depth, element count, and document bytes.
- Perform schema validation using trusted, local, versioned schemas.
- Never trust `schemaLocation` or URLs supplied by the document.

### 7.3. PDF and Office Documents

- Use updated parsers/renderers; run inside sandboxes without network or broad filesystem access.
- Never execute JavaScript in PDFs, macros, or embedded objects.
- Disable external relationship/resource loading unless explicitly controlled.
- Bound page count, object count, image pixels, font complexity, and expanded archive bytes.
- Strip or control metadata, attachments, links, and embedded files per policy.
- Isolate each conversion job; delete profiles and temp files upon completion.

### 7.4. Images and Media

- Check magic bytes and actually decode; never trust client extensions/MIME types.
- Bound width, height, total pixels, frame count, duration, and decoded memory.
- Re-encode into a standard format if the product needs normalized images.
- Never serve SVG as trusted HTML without dedicated policy/sanitization.
- Never fetch external image URLs inside the parser; URL imports require a fetch service with SSRF protection.

### 7.5. Archives and Compressed Formats

- Bound entry count, expanded bytes, compression ratio, and nested archive depth.
- Reject absolute paths, `..`, drive prefixes, symlink/hardlink escapes, and dangerous duplicate paths.
- Extract into a dedicated per-job directory with quotas.
- Never follow links outside the sandbox root.
- Never perform unbounded recursive extraction.
- Verify file types after extraction; do not trust entry names.

## 8. Sanitizer Policy and Provenance

Sanitizer policies must be versioned, reviewed, and tested. Policies should explicitly specify which structures are retained, stripped, transformed, or rejected.

### 8.1. Feature-Based Allowlist

An illustrative rich-text policy might permit:

- Paragraphs, headings, emphasis, lists, blockquotes, and code blocks.
- Links with allowed schemes and minimal attributes.
- Image references verified by the broker or system-generated media derivatives.
- Tables if both editor and renderer support them safely.

Policies typically strip or reject:

- Scripts, event handlers, and `javascript:` URLs.
- `object`/`embed`/`applet` and unneeded forms.
- `iframe` unless an origin allowlist and dedicated sandbox are configured.
- Unvetted SVG/MathML or custom elements.
- CSS properties capable of triggering external resource loads or unwanted UI behavior.
- Attributes absent from the schema.

The actual allowlist depends on the product; the list above is not a universal standard for every editor.

### 8.2. Per-Target Policy

Do not use one generic `safe` flag across all outputs. Distinguish:

- `SanitizedHtml` under a specific rich-content policy version.
- `PlainText` parsed and bounded.
- `SafeLink` with validated URL scheme/origin.
- `ExportDocumentModel` stripped of embedded objects per export policy.
- `JsonDto` serialized by a JSON serializer.

Sanitized HTML is not automatically safe inside a JavaScript string or URL. A model fit for PDF may need a different policy than HTML preview. The serializer must know the exact target and corresponding policy.

### 8.3. Versioning and Stale Artifacts

Record:

- Source content ID/revision.
- Parser name/version.
- Sanitizer policy ID/version.
- Sanitizer library/build version.
- Serializer/renderer name/version and config hash.
- Target format, timestamp, and output digest.

When a parser/sanitizer has a vulnerability or a policy changes, mark old derivatives/artifacts stale, revoke them from delivery, and reprocess from retained authorized sources. Do not keep serving stale outputs merely because file generation succeeded earlier.

## 9. Serializer Isolation and Output Validation

The serializer generates the final bytes and can have its own bugs. It requires low privileges, no network, and read access only to the supplied model.

### 9.1. Serializers by Target

| Target | Appropriate serializer | Controls |
| --- | --- | --- |
| HTML preview | HTML template/DOM serializer | Contextual encoding, CSP, origin isolation, and no raw interpolation. |
| JSON API | JSON library | Typed DTO, content type, size/depth limits; clients must still use safe DOM sinks. |
| XML | XML serializer | Proper XML escaping, external entity resolution disabled, and trusted schemas. |
| URL | URL builder/component encoder | Parsing, scheme/origin allowlist, and per-component encoding. |
| PDF | Sandboxed renderer | No broad script/network/file access; page/CPU/memory/output limits. |
| Office/document | Package serializer | Relationship allowlist, archive limits, no out-of-policy macros/embedded objects. |

Do not use HTML escaping to generate JSON, URL encoding to build HTML attributes, or `JSON.stringify` to arbitrarily embed into script elements. Every target needs a serializer matching its grammar.

### 9.2. Artifact Validation

After the serializer finishes, an independent step should verify:

- Process exit status and job ID match.
- Output exists inside the job's namespace and is the expected file/stream.
- Output bytes are within limits.
- Magic bytes/media type/format signature match the target.
- No unexpected embedded objects, macros, scripts, or external relationships are present.
- Metadata contains no paths, user secrets, or unnecessary internal details.
- Digest and provenance are recorded.
- The artifact is not published before validation succeeds.

Do not trust filenames or extensions returned by the serializer. The publisher assigns object keys and metadata per server-side schema.

## 10. Job Management, State Machine, and Cleanup

Asynchronous pipelines need an explicit state machine to prevent publishing partial outputs or outputs from stale revisions.

```text
RECEIVED
   │ validate/authz
   ▼
QUARANTINED
   │ parser
   ▼
PARSED
   │ sanitizer
   ▼
SANITIZED
   │ serializer
   ▼
SERIALIZED
   │ artifact validation
   ▼
READY_TO_PUBLISH
   │ authorization + revision check
   ▼
PUBLISHED

Any stage failure -> FAILED / REJECTED / TIMED_OUT
Cleanup temp data after terminal state and retention policy.
```

Only valid transitions may execute. For instance, the serializer cannot mark a job `PUBLISHED` on its own; only the broker/publisher has that authority after artifact validation.

### 10.1. Retries and Idempotency

- Unique job ID bound to source revision/target/policy.
- Retrying parser/sanitizer/serializer must not publish duplicate artifacts.
- Do not retry deterministic errors such as malformed input or policy rejections.
- Retry transient errors with a budget and backoff.
- Isolate output temp paths by attempt; an older attempt must never overwrite a newer attempt.
- The publisher uses compare-and-swap/state checks to avoid publishing stale revisions.

### 10.2. Cleanup

- Delete temp files on success, failure, timeout, or cancellation.
- Run a sweeper to clean up orphan jobs/artifacts after crashes.
- Clear renderer profiles/browser caches.
- Apply distinct retention policies for raw quarantine, sanitized derivatives, and exports.
- Do not keep raw files longer than required for business purposes.
- Run cleanup with restricted permissions and verify paths stay under the permitted root.

## 11. Preview and Delivery Isolation

HTML preview is a special sink because the browser parses it and can execute document behavior. Even with server-side sandboxed parser/sanitizer/serializer stages, previews still require browser-side protection.

- Serve previews on a separate origin that does not share cookies/storage with the main application.
- Use sandboxed iframes with minimal capabilities if previews are embedded.
- Do not grant `allow-scripts` or `allow-same-origin` by default.
- Enforce a strict CSP on previews; block scripts, objects, and external networks per policy.
- Prevent previews from accessing parent DOM or application APIs.
- Do not arbitrarily fetch external images/fonts/iframes; use an asset proxy with SSRF policy if the feature requires it.
- Use `postMessage` with origin/source validation and explicit schemas if communication is required.
- Cache drafts per user/tenant/revision and use `private`/`no-store` appropriately.
- Check authorization at preview/download time, not just at job creation time.

Parser sandboxing does not replace browser isolation. Browser sandboxing and CSP also do not replace server-side sanitization.

## 12. Orchestration and Contract Example

Broker pseudocode example:

```ts
async function processContent(job: ContentJob) {
  assertJobSchema(job);
  assertJobAuthorized(job);
  assertWithinInputBudget(job);

  const parsed = await parserPool.run({
    inputRef: job.inputRef,
    format: job.inputFormat,
    limits: PARSER_LIMITS,
    deadlineMs: job.parserDeadlineMs
  });

  validateDocumentModel(parsed, DOCUMENT_SCHEMA);

  const sanitized = await sanitizerPool.run({
    document: parsed.document,
    policyId: job.policyId,
    policyVersion: job.policyVersion
  });

  validateSanitizedModel(sanitized, job.policyVersion);

  const artifact = await serializerPool.forTarget(job.targetFormat).run({
    document: sanitized.document,
    target: job.targetFormat,
    limits: SERIALIZER_LIMITS
  });

  validateArtifact(artifact, job);
  await publisher.publishIfCurrentRevision(job, artifact);
}
```

This is architectural pseudocode, not an API for a specific library. `run()` must execute in an isolated process/container with real timeouts/kills—not merely call a function in the same web process. The `validate...` functions verify schema, provenance, limits, and authorization at the broker; workers never self-grant publish permissions.

### 12.1. Do Not Pass Raw Paths or URLs

Instead of passing `C:\uploads\...` or `/tmp/...` from the client, the broker creates a scoped opaque object reference. The worker receives a read-only handle or file descriptor already opened within the job's namespace. The worker cannot alter the path to read another file.

Do not pass URLs for the worker to fetch on its own. If resource fetching is needed, the broker invokes a separate fetch service with SSRF policy; the parser receives only the supplied bytes.

## 13. Testing the Isolation Architecture

Tests must prove execution boundaries exist, not just that code paths return expected outputs.

### 13.1. Boundary Tests

- Parser worker cannot read application configs, environment secrets, or credential mounts.
- Worker cannot reach the database, metadata endpoints, loopback, or internal networks.
- Worker cannot write outside the job output directory.
- Worker cannot spawn processes or invoke syscalls outside an allowlist.
- Worker cannot read artifacts belonging to other jobs/tenants.
- Killing a worker frees CPU/memory/processes and moves the job to a terminal state.
- IPC rejects schema/version/size/tenant mismatches.

Network/filesystem probing tests should run in dedicated staging/sandboxes using canary files and mock endpoints. Never use production credentials or data.

### 13.2. Parser Tests

- Malformed HTML/XML/JSON/PDF/Office files.
- DTDs/external entities, external relationships, and local file references.
- Deep nesting, node explosion, huge strings, and duplicate keys.
- Archives with huge entry counts, nested archives, path traversal, or abnormal expansion ratios.
- Image dimensions/pixel counts/frame counts exceeding limits.
- Parser timeouts, crashes, memory limits, and invalid output schemas.

Assert that the worker is terminated or returns a controlled error; raw content must never be forwarded to preview.

### 13.3. Sanitizer Tests

- Allowlisted elements/attributes are preserved properly.
- Event handlers, scriptable elements, dangerous URL schemes, and embedded content are stripped per policy.
- Unknown nodes/attributes are rejected or removed per explicit rules.
- CSS and URLs are handled via appropriate parsers/policies, not generic regexes.
- Invalid or missing policy versions are rejected.
- Sanitizer failures never return raw HTML.
- Parse/serialize round-trips do not introduce non-allowlisted nodes.

### 13.4. Serializer Tests

- HTML text/attributes are encoded for the right context.
- JSON is emitted by a serializer with the exact content type.
- XML serializer emits no out-of-policy DTDs/external entities.
- URL components are encoded properly and schemes/origins are validated.
- PDF/document output contains no out-of-policy macros/scripts/relationships.
- Output byte/page/object limits are enforced.
- Artifact metadata leaks no temp paths, secrets, or host details.

### 13.5. Cross-Stage Tests

- Model flows parser → sanitizer → serializer while preserving content semantics.
- Every stage rejects unsupported schema versions.
- Artifacts carry accurate source revision, policy version, and renderer version.
- A worker stage cannot alter tenant, target, or policy on its own.
- Policy/library upgrades mark old artifacts stale.
- Mid-stage crashes never publish partial artifacts.
- Retries do not cause duplicate publishes or exceed quotas.

### 13.6. Fuzzing and Regression

Fuzz parsers/sanitizers/serializers inside isolated workers with time and memory caps. Retain sanitized, sensitivity-scrubbed corpora for regression. On a crash:

1. Capture job ID, parser/version, input digest, and stage.
2. Do not write raw files or secrets to general logs.
3. Isolate the fixture and reproduce in a networkless sandbox.
4. Update dependencies/policies and add regression tests.
5. Reprocess or revoke affected derivatives/artifacts.

## 14. Logging, Observability, and Operations

Logs must suffice to operate the worker pool without recording raw document content.

Useful fields:

- Job ID, opaque tenant reference, source revision, and target.
- Stage, worker image/build version, and policy version.
- Input/output bytes, node/page counts, duration, and resource usage.
- Outcome code: parsed, rejected, sanitized, timed out, crashed, or published.
- Retry attempt, queue wait, cleanup result, and artifact digest.

Do not log raw HTML, document bodies, tokens, cookies, full filesystem paths, or upstream responses. Bound field lengths, redact secrets, and neutralize control characters via structured logging. Metric labels must have bounded cardinality; never use filenames, URLs, or user input as labels.

Alerts should monitor:

- Rising worker crash/timeout rates.
- Queue depth or queue wait exceeding thresholds.
- Unusual parser/sanitizer rejection spikes by format.
- Egress denials or unauthorized filesystem access attempts.
- Output amplification and resource limit hits.
- Orphan temp files or cleanup failures.
- Stale artifacts still being requested.

## 15. Common Architectural Mistakes

| Mistake | Impact | Remediation |
| --- | --- | --- |
| Parse files inside the web process | Parser exploits can reach credentials and request context. | Move to separate low-privilege workers/processes. |
| Use threads or class loaders as a sandbox | Fails to create a trustworthy OS boundary. | Processes/containers/microVMs matching the threat model. |
| Privileged containers or host mounts | Compromised worker can break out of the sandbox. | Non-privileged, read-only rootfs, capability drops, minimal mounts. |
| Workers have network egress | Documents can trigger SSRF or data exfiltration. | Deny egress; fetch via a dedicated service. |
| Workers share application credentials | Parser bugs can access DB/cloud secrets. | Dedicated identities with no mounted credentials. |
| Regex-based sanitizer | Misses parser behavior and malformed markup. | Parser-aware sanitizer with allowlists. |
| Successful parse treated as safe | Content may still contain active content or dangerous URLs. | Sanitizer policy gate and output validation. |
| Single `trusted=true` for all outputs | HTML-safe content misused in JS/URL/SQL. | Per-target types/policies and dedicated serializers. |
| Arbitrary object serialization over IPC | Deserialization can trigger gadgets/code or schema confusion. | Data-only schemas, versioning, and size limits. |
| Unbounded depth/bytes/time | Parsers/renderers can cause DoS. | Per-stage budgets and real worker kills. |
| Fall back to raw on sanitizer failure | Uncontrolled content gets rendered. | Fail closed, quarantine/reject. |
| Publish immediately on serializer exit 0 | Artifacts may be malformed, stale, or carry dangerous metadata. | Artifact validation and revision/policy checks. |
| Unversioned policies/renderers | Old artifacts keep being served after policy changes. | Provenance, stale detection, and reprocessing. |

## 16. Review Checklist

- [ ] Parser, sanitizer, and serializer have separate responsibility boundaries and input/output schemas.
- [ ] Untrusted content is processed inside processes/containers with low-privilege identities.
- [ ] Workers hold no database/cloud/application credentials.
- [ ] Network egress is blocked; external fetches go through a dedicated service with SSRF policy.
- [ ] Filesystem is read-only outside job scope; temp/output directories have quotas and cleanup.
- [ ] No privileged containers, host mounts, Docker sockets, or unnecessary service account tokens.
- [ ] CPU, memory, wall-clock, processes, file descriptors, bytes, depth, node/page/pixel, and output limits are set.
- [ ] Queue/concurrency/rate limits enforce global and per-tenant fairness.
- [ ] IPC uses versioned data-only schemas with size limits and job/tenant ownership validation.
- [ ] Parsers do not execute scripts/macros, resolve external entities/resources, or infer formats from extensions.
- [ ] Sanitizers use parser-aware allowlists, policy versions, and fail-closed behavior.
- [ ] Sanitized outputs carry target semantics; no generic trusted flag.
- [ ] Serializers use target-appropriate libraries and context-appropriate encoding.
- [ ] Artifacts are verified for bytes, format, metadata, digest, revision, and policy before publishing.
- [ ] Previews have origin/browser isolation; authorization is checked at delivery time.
- [ ] Retries, state machines, stale detection, and cleanup handle crashes/timeouts.
- [ ] Logs have structured schemas, redaction, field limits, and no raw content/secrets.
- [ ] Boundary, parser, sanitizer, serializer, cross-stage, fuzz, and regression tests exist.

## Conclusion

Isolating parsers, sanitizers, and serializers limits the blast radius when processing untrusted HTML, XML, images, archives, or documents. The parser produces only a typed, bounded structure; the sanitizer applies a versioned allowlist policy; the serializer emits output for a specific target/context. Each stage needs a least-privilege process/container, no unnecessary credentials or network access, isolated filesystem/job scope, schema-bound IPC with resource budgets, and real timeouts, kills, and cleanup. Publish artifacts only after verifying format, size, provenance, revision, and policy. Isolation is defense in depth: validation, parser-accurate sanitization, output encoding, authorization, and browser preview isolation must still be enforced at their respective boundaries.
# Isolated Parsers, Sanitizers, and Serializers

Parsers, sanitizers, and serializers routinely handle data that can be controlled by users or external systems. They must interpret complex formats such as HTML, XML, JSON, images, documents, archives, or message schemas. A flaw in a parser can leak memory, exhaust CPU, write files outside allowed areas, or trigger unintended behavior. A misconfigured sanitizer can let dangerous content slip through; a serializer used in the wrong context can turn ordinary data into an injection or leak internal fields.

A secure architecture separates the responsibilities and privileges of these three components. The parser only transforms a representation into a data structure according to a grammar; the sanitizer applies policy to retain only permitted content; the serializer turns controlled data into output for a specific format and context. Components must not share broad access permissions, independently make business decisions, or assume output from the preceding component is safe for every purpose.

## 1. Why Isolate the Three Responsibilities

Parsers, sanitizers, and serializers present distinct attack surfaces:

| Component | Role | Risks when poorly designed |
|---|---|---|
| Parser | Reads bytes or strings, checks grammar, and builds a typed structure. | Parser bugs, memory exhaustion, deep recursion, entity expansion, archive bombs, or mishandled malformed files. |
| Sanitizer | Applies an allowlist onto retained structures, typically HTML/rich text or metadata. | Incomplete allowlists, structural misinterpretation, missed dangerous attributes/schemes, or unsafe re-serialization. |
| Serializer | Turns internal data into JSON, HTML, XML, CSV, messages, or storage formats. | Context-mismatch injection, internal field leakage, schema-invalid output, or inconsistent payloads. |

"Isolation" carries two complementary meanings. First is isolating responsibilities via explicit interfaces, types, and contracts so one step never usurps the job of another. Second is isolating execution and OS privileges for components handling complex or untrusted input. Not every simple serializer needs its own container; the isolation level must match complexity, exposure, and impact if compromised.

For instance, a document upload endpoint may use this architecture:

```mermaid
flowchart LR
    U[Client or partner] --> I[Ingress: auth, size limit]
    I --> S[Quarantine storage]
    S --> P[Sandboxed parser worker]
    P --> A[Intermediate data structure]
    A --> C[Policy-based sanitizer]
    C --> D[Approved DTO or model]
    D --> Z[Context-specific serializer]
    Z --> O[API, browser, or storage]
```

Ingress authenticates requests and enforces initial resource limits. The parser worker processes the file in a restricted environment. The sanitizer decides which content may be retained. The application enforces authorization and business rules before publishing data. The serializer generates output using a library tailored to the recipient.

## 2. Trust Boundaries and Contracts Between Steps

Before implementation, define what data crosses each boundary and who is responsible for validating it. A successful parse merely means the data can be interpreted under the chosen grammar; it does not prove the content is valid for business rules, safe to render, or authorized to store.

Inter-step contracts should specify:

- **Input:** supported formats, versions, encodings, byte limits, decompressed size, and accepted file types.
- **Output:** data types, schema version, node/field count limits, null semantics, and error representation.
- **Provenance:** job ID, tenant, verified sender, and reference to the source object; never rely on self-declared payload fields to grant permissions.
- **Policy:** sanitizer version, allowlist, and handling rules for URLs, tags, attributes, or metadata.
- **Permissions:** which component may read objects, write objects, make network calls, access secrets, or publish external data.
- **Lifecycle:** timeouts, retries, job cancellation, temp file deletion, retention, and handling partial failures.

Use a typed, schema-versioned intermediate representation instead of passing ambiguous strings between components. For example, an HTML parser can return a bounded node tree; the sanitizer accepts that tree and returns a `SanitizedRichText` type; the HTML serializer accepts only that approved type. Data types clarify the contract, yet runtime checks are still required because data arriving from processes or queues may be spoofed or version-mismatched.

Do not let the parser decide access permissions, tenant, or business actions. Do not let the sanitizer decide whether a user may view a resource. Do not let the serializer arbitrarily pull data from the database or add sensitive fields to responses.

## 3. Isolating Parsers When Handling Complex Input

Parsers must treat external bytes, files, and messages as untrusted. For complex formats or libraries with large attack surfaces, run parsers inside separate workers or sandboxes with strict boundaries. Separating the parser from the web process ensures a parsing library bug does not automatically gain access to sessions, database connections, application secrets, or the broader application filesystem.

### 3.1. Restricting Parser Worker Privileges

A parser worker should have the following properties, depending on the deployment platform:

- Run under a dedicated user/service identity, never as root or with host admin privileges.
- Read only the specific input object and write results only to the temporary directory or object prefix granted to that job.
- Minimal filesystem, ideally a read-only root filesystem; temporary area is quota-bounded and deleted after the job.
- No network egress by default. If remote resources must be fetched, route through a separate fetch service with allowlists and SSRF controls.
- Do not mount the Docker socket, host filesystem, secret stores, or application credentials into the worker.
- Enforce CPU, memory, process count, file descriptor, disk quota, and wall-clock timeouts.
- Apply appropriate syscall/container sandboxing such as seccomp, AppArmor, SELinux, or equivalent isolation mechanisms where supported.
- Give each job an isolated identifier and resource scope; never share writable directories across tenants.

Containers are a helpful isolation layer but do not automatically create a perfect sandbox. Keep runtimes and images updated, drop capabilities, avoid privileged mode, harden the kernel/host, and evaluate container platform vulnerabilities. For high-risk formats or strict isolation requirements, consider VMs or separate processing services.

### 3.2. Bounding Input Complexity

Request body limits at ingress are insufficient. A small file can expand into a huge structure or consume heavy CPU during parsing. Enforce per-format limits:

| Format | Limits to consider |
|---|---|
| JSON/XML | Total bytes, nesting depth, node count, attribute count, string length, and parse time. |
| HTML/rich text | Node count, DOM depth, attribute count, URL length, and sanitize time. |
| ZIP/archive | Entry count, total decompressed size, compression ratio, directory depth, entry names, and symlinks. |
| Images | Pixel dimensions, frame count, page count, metadata, decoded memory, and processing time. |
| PDF/documents | Page count, objects, embedded files, fonts, images, decoded size, and render time. |
| Messages | Byte size, field count, depth, schema version, and decompressed size. |

Check limits incrementally while reading/decompressing rather than waiting until full resources have been allocated. For archives, check not only filenames but also prevent path traversal in entries, symlink escapes, and overwriting existing files. Output files must stay within the temporary area dedicated to the job.

### 3.3. Never Automatically Fetch Resources from Input

Some parsers can load external entities, stylesheets, fonts, images, or referenced URLs inside documents. This can turn the parser into an SSRF client or leak internal network information. Disable external entities and external resource loading when unneeded. If business requirements mandate fetching remote resources, offload fetching to a separate component with host allowlists, DNS/IP validation, redirect policies, timeouts, and byte limits.

Never allow a parser to access metadata services, localhost, loopback, private networks, or administrative endpoints just because a file contains a URL. File parsing should operate solely on provided data without initiating unexpected network connections.

### 3.4. Handling Parser Results and Errors

Parser workers should return only bounded structures, stable status codes, and reference IDs. Never return stack traces, host paths, environment variables, or file contents to API clients. If a worker crashes, times out, or exceeds quota, mark the job failed, clean up resources, and record monitorable error codes.

Do not infinitely retry an input that crashes a worker. Set a retry budget, distinguish retryable errors from permanent failures, and quarantine messages that fail repeatedly. If a parser emits partial results, publish only after full validation passes; otherwise discard or hold temporary results under a controlled investigation workflow.

## 4. Isolating Sanitizers and Managing Policies

A sanitizer's job is to produce a permitted representation under a specific policy. For HTML, good sanitizers parse into a structural tree and then apply allowlists to elements, attributes, and URL schemes. Do not use regexes to strip `script` strings or simple character patterns; HTML parsers have complex nesting, entities, namespaces, and error-recovery rules.

### 4.1. Use Need-Based Allowlists

Define the minimal content set needed by the business feature. For example, a note editor might allow `p`, `br`, `strong`, `em`, `ul`, `ol`, `li`, and `a`. Disallow `script`, `style`, `iframe`, `object`, `embed`, event handlers (`on*`), arbitrary style-controlling attributes, and unneeded namespaces by default.

For links, retain only permitted schemes such as `https` and optionally `mailto` if needed. Validate URLs after parsing and canonicalization; do not rely solely on string prefix checks. Consider stripping userinfo, restricting hosts if only internal links are permitted, and setting `target`/`rel` according to product policy.

If images or media are allowed, define a dedicated policy for `src`, hosts, data URLs, dimensions, and resource loading. Allowing a tag does not make all attributes on that tag safe.

### 4.2. Sanitizers Must Operate on Parsed Structures

A rich-text processing flow should be:

1. Parse with an appropriate HTML parser configured not to load external resources.
2. Traverse the node tree and apply allowlists for tags, attributes, namespaces, and URL schemes.
3. Remove dangerous nodes or convert them to text per policy; strip disallowed attributes.
4. Check tree invariants after filtering.
5. Serialize the result with the matching HTML serializer; never concatenate strings manually.
6. Attach policy/version metadata to the output so it is traceable which sanitizer produced it.

If the parser and sanitizer share a library, they still need separate interfaces and policies. For especially high-risk input, place both parsing and sanitizing inside the worker sandbox so the application receives only bounded output. If the sanitizer runs in the same application process, pass only the data and permissions it needs; never pass database handles or secrets.

### 4.3. Sanitizer Output Is Not Safe in Every Context

Sanitized HTML may be used only in the HTML context defined by its policy. Never take that string and insert it into JavaScript, CSS, URLs, arbitrary attributes, or shell. If the output is displayed in another context, re-serialize/encode for that context or reject the conversion.

Use dedicated types such as `SanitizedHtml` instead of generic strings so rendering APIs require the proper data type. This reduces compile-time confusion but is not cryptographic proof; data read from databases, queues, or other processes still requires origin and version verification. When sanitizer policy changes, consider re-sanitizing stored content rather than assuming old outputs still satisfy the new policy.

### 4.4. Updating Sanitizers Safely

Sanitizers and parsers can incur CVEs or alter how markup is handled. Track versions, update regularly, run regression tests against representative fixtures, and re-evaluate allowlists on upgrades. Do not broaden an allowlist just to fix one missing display element; evaluate which elements/attributes are truly required and their security impact before making changes.

## 5. Isolating Serializers and Controlling Output Context

The serializer converts structured data into the representation consumed by a client or external system. It should accept DTOs with explicit schemas rather than raw request objects, ORM entities, or arbitrary objects. Serializers should not decide access permissions; the application/use-case layer must build a DTO containing only fields the actor is permitted to receive.

### 5.1. Use Standard Serializers, Never Manual String Concatenation

JSON must be produced by a JSON serializer. XML must use a properly configured XML serializer library. CSV must use a writer that understands CSV quoting rules. Message brokers must use serializers matching registered schemas or versioned contracts. Avoid constructing output by string concatenation, as quotes, delimiters, newlines, and encodings readily alter structure.

Python JSON example:

```python
import json


def serialize_public_profile(profile):
    dto = {
        "id": profile.public_id,
        "displayName": profile.display_name,
        "bio": profile.bio,
    }
    return json.dumps(dto, ensure_ascii=False)
```

The DTO is built via an explicit field allowlist. Never serialize the full `profile.__dict__` or an ORM entity, as doing so can inadvertently leak password hashes, internal flags, tokens, tenant metadata, or internal relationships into responses. A JSON serializer protects JSON syntax; if the client places values into the DOM, the client still must use safe DOM APIs and never treat a JSON string as HTML.

### 5.2. Context-Specific Encoding at the Render Layer

JSON serializers, HTML templates, and URL builders have different responsibilities. A JSON-encoded string is not safe by default when embedded into HTML. An HTML-text-encoded value must not be reused inside JavaScript or URLs. Prefer auto-escaping template engines, text-setting DOM APIs, and standard URL builders. For JSON embedded in HTML, use a serializer specifically designed for the HTML script context to handle `</script>` sequences and HTML-parser-significant characters.

Never let a generic serializer accept `raw=true` or disable escaping at a caller's whim. If a flow requires sanitized HTML output, use a dedicated type and API, restrict where it may be called, and review policy changes.

### 5.3. Controlling Data Before Serialization

Before serializing, confirm:

- The actor has permission to receive every field; tenant data has been scoped in the use case.
- Internal fields and secrets have been stripped from the DTO.
- Schema version, null semantics, numeric precision, timezone, and encoding are defined.
- Output size and element counts are bounded.
- Error content has been normalized; exceptions or runtime objects are never serialized directly.
- Logs and audits use a separate representation with redaction rather than copying full sensitive responses.

## 6. Keeping Interfaces Small and Least-Privilege

Components should communicate through small, versioned, typed interfaces. Example:

```text
ParserInput  = { jobId, objectRef, declaredFormat, limits }
ParserOutput = { schemaVersion, documentTreeRef, parseStatus, metrics }

SanitizerInput  = { documentTreeRef, policyId, policyVersion }
SanitizerOutput = { sanitizedContentRef, policyVersion, findings }

SerializerInput  = { approvedDto, outputFormat, schemaVersion }
SerializerOutput = { contentRef, contentType, byteLength }
```

This is an illustrative contract. `objectRef` and other references must be internal IDs issued after authentication, not arbitrary payload-supplied URLs. Workers must verify permissions on every reference, tenant, and job; never allow swapping `objectRef` to read another job's objects. If results travel over a queue, verify producer identity, schema version, and message integrity at the consumer.

Avoid passing absolute file paths, raw credentials, or database connections across messages. Use time-bounded, least-privilege, audited object references. Bound output sizes, finding counts, and structural depth so a faulty worker cannot force a consumer into unbounded memory allocation.

## 7. Managing Jobs, Retries, and Temporary Data

Parser and sanitizer workers typically handle asynchronous tasks. Design a clear job lifecycle:

1. Ingress authenticates the caller, checks upload permissions, and generates an unpredictable job ID.
2. The file is stored in a quarantine area under a server-generated key; non-public and non-executable.
3. The queue carries only the job ID and necessary object references, never large payloads or secrets.
4. The worker picks up the job, verifies permissions and limits, runs in the sandbox, and writes output to the job's temporary area.
5. Results are checked against schema and policy before marking completion.
6. The application publishes the result reference after authorization and business rules permit.
7. Temporary files, intermediate objects, and messages are purged per retention; failed jobs are moved to quarantine for investigation.

Retries must be bounded and idempotent. Never generate duplicate published outputs on retries if the job already completed. Canceling a job must stop the process, revoke temporary object permissions, and release resources. If a worker crashes, the supervisor must reap the process/container and ensure no orphan child processes or open file handles remain.

## 8. Logging, Monitoring, and Incident Response

Monitor each component's behavior without recording raw inputs. Useful metrics include job counts, parse/sanitize/serialize durations, error rates by code, timeouts, quota exceeded counts, input/output sizes, retry counts, and worker crashes. Never use filenames, full URLs, payloads, emails, or tokens as metric labels.

Logs should contain job ID, component, parser/sanitizer/serializer versions, policy version, error code, and outcome. Do not log file bodies, raw HTML, credentials, full stack traces, or host paths. If sample inputs are needed to reproduce failures, use synthetic fixtures or redacted copies stored in an access-controlled, retention-bounded repository.

Configure alerts when:

- Worker crash, timeout, or quota-exceeded rates spike abnormally.
- A file type or schema produces abnormally large outputs.
- Multiple jobs from the same source repeatedly fail parsing or trigger retries.
- Workers attempt to access network, filesystem, or objects beyond granted permissions.
- The sanitizer strips an unusual volume of content following an upstream change.
- Output serializers produce content types or schema versions mismatching contracts.

When an exploit or privilege escape attempt is detected, isolate the affected worker pool, revoke credentials/object references, preserve required audit trails, and identify affected jobs/objects. Update libraries, policies, or images after root-cause analysis; do not resume bulk processing until tests confirm the fix.

## 9. Testing the Isolation Architecture

Tests must prove both functional correctness and privilege boundaries—not merely that a valid file parses cleanly.

| Test layer | Scenarios to verify |
|---|---|
| Parser unit/integration | Grammar-invalid files, malformed encodings, deep nesting, entity expansion, archive traversal, decompressed size, and parser timeouts. |
| Sandbox | Workers cannot read secrets, host filesystem, or other jobs' objects; no network egress; CPU/memory/disk/time quotas take effect. |
| Sanitizer | Out-of-policy tags/attributes/schemes are stripped; valid markup keeps proper structure; policy version is attached to results. |
| Serializer | DTOs contain no internal fields; valid JSON/XML/CSV; context-accurate output encoding; data cannot break out of structure. |
| Boundary/queue | Schema-invalid messages, forged references, tenant mismatches, duplicate retries, and stale results are never published. |
| Lifecycle | Timeouts, crashes, cancellations, and validation failures all clean up temp files and revoke permissions. |
| Observability | Logs contain no payloads/secrets; metrics contain no PII labels; audit trails trace jobs adequately. |

For HTML, verify the final DOM inside a real browser for rich-text and URL edge cases. For files, use synthetic fixtures and harmless test samples; never put live malware into CI. Run sandbox stress tests in isolated environments—never test resource-exhaustion payloads in production.

## 10. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Redesign |
|---|---|---|
| Parse files in a high-privilege web process | Parser bugs can expose sessions, secrets, and the application filesystem. | Dedicated worker, least-privilege identity, sandbox, and quotas. |
| Parser auto-fetches URLs in documents | SSRF, internal network access, or unintended data retrieval. | Disable external fetches or route through a policy-enforced fetch service. |
| Sanitize HTML with regexes | Misses structures, entities, namespaces, or parser error recovery. | Parse into a tree and apply an allowlist with a proper library. |
| Trust all parser output as safe | Grammar-valid data can still violate policy or business logic. | Separate validation, authorization, and sanitization responsibilities. |
| Reuse sanitized HTML across all output contexts | Injection when moved into JavaScript, URLs, CSS, or shell. | Per-context data types and sink-level encoding. |
| Serialize entire entities or runtime objects | Leaks secrets, internal fields, and unintended relationships. | DTO allowlists, standard serializers, and schema versions. |
| Workers share filesystem or credentials | Cross-tenant access and hard-to-scope incidents. | Isolated temp/job references and dedicated service identities. |
| Infinite retries on parser crashes | Exhausts workers, CPU, queues, and storage. | Retry budgets, timeouts, dead-letter handling, and alerts. |

## 11. Implementation Checklist

- [ ] Parser, sanitizer, and serializer have separate interfaces, schemas, and responsibilities.
- [ ] Complex inputs are processed by workers with least-privilege identities and appropriate sandboxes.
- [ ] Workers hold no secrets, host filesystem access, or network egress beyond approved needs.
- [ ] CPU, memory, disk, processes, file sizes, expansion ratios, depth, and timeouts are bounded.
- [ ] Parsers disable external entity/resource loading when unneeded.
- [ ] Sanitizers use structural parsers and allowlists for tags, attributes, namespaces, and URL schemes.
- [ ] Sanitizer outputs carry policy/version metadata and are used only in defined output contexts.
- [ ] Serializers use standard libraries, DTO allowlists, and schema versions; no manual string concatenation.
- [ ] Object references, queue messages, and worker results verify permissions, tenant, and schema.
- [ ] Retries, cancellations, crashes, cleanup, retention, and deletion follow explicit procedures.
- [ ] Logs, metrics, traces, and error responses never leak payloads, secrets, or internal paths.
- [ ] Tests cover parser abuse, sandbox boundaries, sanitizer bypasses, serializer contexts, and lifecycles.

Parsers, sanitizers, and serializers are three distinct components with different duties that must be controlled according to their specific risks. Isolate parsers handling complex inputs from application privileges; isolate sanitizers via explicit policies and data types; isolate serializers via DTO allowlists and specific output contexts. When these boundaries are enforced with least privilege, resource limits, versioned contracts, and thorough tests, a flaw in one step is far less likely to escalate into unauthorized access or application-wide data leakage.
