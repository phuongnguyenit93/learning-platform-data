# Never Grant Excess Privileges to Libraries

An application may rigorously follow the principle of least privilege for user accounts while granting a third-party library the ability to read all environment variables, access configuration files, make network calls to any address, or exfiltrate customer data externally. When that library contains a vulnerability, suffers a publishing takeover, or is substituted in the supply chain, those privileges can be abused without crossing any additional authentication step.

The lesson **"Never Grant Excess Privileges to Libraries"** belongs to the **Dependency trust** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. Its focus is designing trust boundaries between application code and dependent code to apply **least privilege**, **secure defaults**, **defense in depth**, **fail-secure handling**, and **attack-surface reduction** prior to deployment. The goal is not merely picking a "reputable" library, but bounding consequences if a component trusted today malfunctions or loses trustworthiness tomorrow.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why installing a dependency introduces new trust boundaries at build time, install time, and runtime.
2. Distinguish privileges of the **application**, **process**, **workload**, **library**, and **plugin**; recognize when ordinary API checks cannot isolate an in-process library.
3. Identify the assets, data, credentials, files, networks, and APIs a library truly needs to perform its task.
4. Design narrow interfaces, capability-based APIs, brokers, and appropriate isolation mechanisms instead of granting global authority.
5. Constrain privileges across CI/CD, install scripts, runtimes, browsers, and untrusted plugin executions.
6. Establish failure policies, observability, negative tests, revocation procedures, and auditable dependency update workflows.

## 2. Understanding "Library Privileges" Accurately

In many languages, imported libraries run **inside the same process** as the application. Consequently, the library can inherit whatever the process can access: environment, OS permissions, network, memory, API permissions, and object references passed in by the application. A function signature like `renderPdf(data)` does not guarantee internal code reads only the `data` argument.

Several dependency forms must be distinguished:

| Dependency Type | Execution Time | Notable Privilege Surface |
| --- | --- | --- |
| Backend in-process library | During request/job execution | Process memory, files, environment variables, network, workload credentials |
| Install package or build tool | During install, codegen, build/test | Workspace, CI tokens, environment variables, secret files, build network |
| User-added plugin or extension | On plugin load or callback | Host application data and actions; acts as privileged code unless isolated |
| Browser SDK or UI library | Within page origin | DOM, page data, origin-granted browser APIs, policy-governed network requests |
| Transitive dependency | Along call paths of other packages | Can inherit the same privileges as direct packages |
| Native/FFI library | In process space or subprocess | Memory, syscalls, and OS resources; bugs can have severe impact |
| Sandboxed/worker-isolated code | Within designed boundary | Only capabilities actually exposed by the sandbox/broker and infrastructure |

**Trust** is not a binary attribute of "safe" vs. "unsafe." A library may be trustworthy at parsing JSON while having zero reason to access payment secrets or signing keys. Trust evaluations must tie to a **specific capability** and **consequences of misuse**.

## 3. Narrow Interfaces vs. True Privilege Isolation

This is the most common design pitfall. Passing an object exposing only three methods to a library **narrows the functional contract**, yet does not create a security sandbox if the library can invoke global APIs or import OS modules inside the same process.

Illustrative Node.js function:

```ts
// A small interface reduces privileges EXPLICITLY handed over via the API.
type PdfInput = { invoiceId: string; lines: Array<{ name: string; amount: number }> };
const result = thirdPartyPdf.renderPdf(publicInvoiceProjection);
```

Assuming `thirdPartyPdf` executes as ordinary Node.js code in the same process, it can import file-reading or environment-reading APIs under the process's authority. Even though the app passed only `publicInvoiceProjection`, **this narrow interface does not prove OS-level privileges are restricted**.

Three distinct levels must be separated:

1. **Minimizing passed data:** the application supplies only required fields rather than full records; helpful for appropriately trusted libraries.
2. **Separating application authority:** offloading work to a process/workload with dedicated credentials, filesystem, network, IAM permissions, and quotas; reduces access to unrelated assets.
3. **Isolating untrusted code:** using sandboxes or capability-enforcing runtimes, brokers checking every request, and hardening matched to the threat model; boundary effectiveness must be verified.

The right tier depends on who controls the library, asset value, potential exploit vectors, and impact of losing control over the library. Within a single process, the practical rule is **limiting whole-process privileges**, because you cannot reliably enforce different OS privileges per module solely via internal APIs.

## 4. Threat Model: What Can a Library Do When Buggy or Compromised?

Before adding a dependency, tabulate **needed privileges**, **currently exposed privileges**, and **abusable privileges**. Do not ask only what the library does on the happy path; ask what happens if swapped for a malicious version.

| Asset or Boundary | Commonly Over-Granted Privilege | Potential Consequence | Restriction Principle |
| --- | --- | --- | --- |
| Env vars / secrets | Reading all tokens, DSNs, signing keys | Credential theft, lateral compromise of other services | Exclude unrelated secrets from workload; use scoped credentials |
| Filesystem / workspace | Reading/writing entire directories | Config leakage, code tampering, data overwrites | Read-only filesystem, minimal mounts, dedicated temp dir |
| Outbound Internet | Connecting to any destination | Data exfiltration, SSRF, C2 communication | Egress policies, destination-checking proxies, no network unless needed |
| Database | Using high-privilege connections | Reading or modifying out-of-scope records | Service credentials, scoped queries/APIs, data-layer policies |
| Cloud metadata / IAM | Inheriting broad workload identity | Fetching short-lived credentials, cloud actions | Dedicated roles, minimal policies, block unneeded metadata |
| Audits / logs | Deleting or altering evidence | Covering unauthorized actions | Ship audits to isolated stores; append-only per policy |
| Browser | Reading DOM or sending same-origin requests | Stealing tokens/page data, acting on user's behalf | Omit unnecessary sensitive data; isolate content/plugins |
| CI/CD | Accessing release or deploy tokens | Swapping artifacts, stealing secrets, pipeline takeover | Split build steps, short-lived tokens, approvals, provenance protection |

Consider at least four risk sources: **unintentional bugs** in the library; **malicious inputs** exploiting parsers or decoders; **backdoored updates**; and **scope creep / misuse** where library features collect or transmit more data than expected.

For example, an image-conversion library receives a user-uploaded file. If its parser is exploited, an attacker can turn input control into code execution inside the image-processing process. If that process holds JWT signing keys, DB access, and unrestricted networking, the impact far exceeds corrupting a single image.

## 5. Trust Boundaries in Architecture

A privilege-constraining architecture separates the core application, a controlling broker, and the library-executing worker:

```mermaid
flowchart LR
    U[User] --> API[Authenticated & authorized API]
    API --> P[Normalize, minimize data & validate request]
    P --> Q[Controlled queue / IPC]
    Q --> W[Least-privilege worker]
    W --> L[Document conversion library]
    W --> B[Broker for permitted operations]
    B --> O[(Scoped object storage)]
    W --> R[Size- and format-bounded output]
    R --> API
    API --> A[(Separate security audit)]
    B --> A
```

In this example, the worker **needs no** payment keys, transactional database read access, or Internet connectivity if its sole task is converting a normalized document. The broker is the trusted component validating job identity, permissions, size, path, and destination; never let the worker choose arbitrary URLs or buckets.

This diagram is a reference model, not proof of isolation by itself. Real effectiveness depends on sandboxes, OS, container runtimes, IAM, networking, socket permissions, mounts, and IPC mechanisms. A "separate worker" running as root on the same machine sharing all secrets fails the goal.

### 5.1. Mapping Data and Capability Paths

For every arrow:

- Who authenticated the sender? Can messages be forged or replayed?
- Which data actually needs to cross the boundary? Can short-lived references replace full records?
- Are arbitrary paths/URLs accepted, or only pre-identified, authorized resources?
- Which operations are permitted: read, write, delete, network, KMS, process execution?
- What are the expiration, call count, payload size, CPU/RAM quotas, and revocation mechanisms?
- What evidence proves requests fail closed by default when info is missing?

## 6. Designing Capability-Based APIs

A **capability** is a specific operational right granted to a subject, typically via a scoped reference or token. Rather than handing a library a catch-all `appContext` holding DB clients, loggers, cloud SDKs, and secrets, grant only task-required operations.

### 6.1. Over-Privileged Interface Example

```ts
// Illustrates a design prone to over-privileging.
async function generatePreview(documentId: string, appContext: AppContext) {
  return importedPreviewLibrary.render(documentId, appContext);
}

// AppContext may hold dbAdmin, paymentKeys, fileSystem, emailClient...
```

This call path couples the library to an omnibus object, making least privilege hard to prove and future revocation difficult. If `AppContext` holds real authority, a flaw inside the library can invoke methods unrelated to rendering previews.

### 6.2. Task-Scoped Interface

```ts
type PreviewRequest = {
  jobId: string;
  sourceRef: string; // Reference already authorized by backend.
  maxPages: number;
};

type PreviewResult = {
  thumbnailRefs: string[];
  pageCount: number;
};

interface PreviewBroker {
  readApprovedSource(sourceRef: string, maxBytes: number): Promise<Uint8Array>;
  saveThumbnail(jobId: string, bytes: Uint8Array): Promise<string>;
}

async function runPreview(
  request: PreviewRequest,
  broker: PreviewBroker
): Promise<PreviewResult> {
  // Library receives only task data and domain-meaningful APIs.
  // Broker checks job, tenant, size, call counts, and destination.
  return renderWithLibrary(request, broker);
}
```

This design helps because scope is auditable and testable. Still, **a TypeScript interface never stops a Node.js library from importing `fs` or opening sockets** if the process possesses those rights. For high-risk libraries or untrusted inputs, run inside an isolated process backed by matching infrastructure privilege policies. Never confuse *programming conventions* with *OS-enforced security boundaries*.

### 6.3. Brokers Must Verify Rather Than Proxy Blindly

Brokers must make independent authorization decisions rather than trusting worker claims:

1. Authenticate caller/workload and confirm the job originated from a trusted source.
2. Bind the job to tenant, initiator, purpose, resource, and expiration.
3. Allow only enumerated operations; deny everything else.
4. Enforce data bounds, sizes, call counts, storage destinations, TTLs, and logging policies.
5. Audit sensitive actions without logging secrets or full file contents.
6. Revoke or expire capabilities once jobs finish, cancel, or violate policy.

If a broker accepts arbitrary `url` values and fetches them with strong internal network privileges, it becomes a **confused deputy**: a low-privilege library tricks a high-privilege component into misbehaving. Brokers must accept only valid resource references and enforce destination bounds right at the call site.

## 7. Matching Isolation Tier to Risk

| Tier | Mechanism | When Useful | Limitations |
| --- | --- | --- | --- |
| Code structure & narrow interfaces | Dependency injection, data projection, minimal APIs | Internal/trusted libraries; reduces misuse and input exposure | Cannot enforce distinct OS privileges between same-process modules |
| Restricted subprocess | Dedicated OS user, narrow filesystem, resource caps, IPC | Parsers, converters, jobs handling arbitrary inputs | Must properly configure syscalls, network, mounts, secrets, and process rights |
| Dedicated container/workload | Dedicated service identity, network policy, read-only mounts, quotas | Workers needing no core app privileges | Containers are not complete boundaries alone; rely on runtime and config |
| Code execution sandbox | Capability runtime, WASM sandbox with narrow host APIs, policy sandbox | Plugins/external code executing under contract | Must verify host APIs, resources, sandbox escapes, and patch cadence |
| Independent service | Authenticated API, dedicated role, restricted network, validated tasks only | Strong data and operational isolation needs | Adds latency, cost, complexity, and API surface |
| Stronger infrastructure isolation | VM/microVM or dedicated environment | Low-trust inputs/code with severe blast radius | High resource/ops cost; still requires data and privilege limits |

**No default sandbox fits every case.** Markdown rendering on non-sensitive data may use a lightweight model; a parser handling confidential multi-tenant documents warrants stronger isolation. Always evaluate consequences of sandbox escape and protect assets at outer layers.

## 8. Never Grant Broad Network Access to Libraries

Networking is a major exfiltration channel. A PDF library needing to fetch fonts from one known origin **does not thereby** need egress to every IP, cloud metadata endpoints, or internal databases.

Designs should:

- Default-deny egress for workers needing no network; open only required services and protocols.
- Where content fetches are needed, place a download broker checking destination allowlists, HTTP redirects, DNS, post-resolution IPs, internal ranges, and download sizes.
- Determine exact destinations server-side; never let libraries pick URLs from untrusted inputs.
- Bound DNS, proxies, timeouts, retries, and byte volumes to mitigate abuse and DoS.
- Monitor unexpected outbound connections and network policy edits.

Network rules must be **enforced on the workload**. For example, orchestrator egress policies work only when the underlying network CNI actually enforces them and side paths (proxies, DNS, host networking) are closed. Simple domain checks fail against SSRF variants involving redirects or internal IP forms.

### Example: Thumbnail Generation Library

When inputs are uploaded images, store them into a validated staging area and hand the worker data or a scoped reference. The worker needs no authority to fetch client-supplied URLs. If the product genuinely supports URL fetching, separate fetching into a service enforcing SSRF defenses and destination policies; the thumbnailer receives only controlled fetched bytes.

## 9. Separating Secrets, Credentials, and Cloud Rights from Libraries

Many apps pack all config into environment variables: DB connection strings, payment keys, observability credentials, email tokens, and cloud credentials. Any dependency running inside that process can read secrets unrelated to its job. Passing a single `apiToken` argument does not stop co-located code from reading other env vars when runtime permissions permit.

### 9.1. Designing Around Workload Identities

Rather than giving one process blanket cloud permissions, assign each workload only its required role:

| Workload | Task | Appropriate Privileges | Privileges to Remove |
| --- | --- | --- | --- |
| Transaction API | Authenticate, route, create requests | Call approved services; create permission-checked jobs | Direct access to entire document stores |
| Conversion worker | Transform input files into outputs | Read granted source, write to narrow output path | Payment secrets, arbitrary networking |
| Notification service | Send approved notifications | Send via provider within defined scope | Admin read access to customer databases |
| Analytics service | Compute aggregated metrics | Read purpose-filtered data | Direct reads of identity stores |
| Deployment tool | Release approved artifacts | Short-lived, environment-scoped deploy rights | Standing production credentials |

Least privilege spans three dimensions: **objects** (specific resources), **actions** (read/write/delete/publish), and **time** (only when needed). Short-lived, narrow-scoped, revocable credentials reduce leakage damage yet do not prevent misuse while active.

### 9.2. "Bring Data to the Library" Pattern

If a library only needs to build a report over three orders, the application should authorize access and extract just those three records before calling it. It never needs a DB connection able to query the entire `orders` table.

```text
1. API authenticates user and checks permissions on the order set.
2. API fetches only permitted fields, capping record count and size.
3. Data passes to a narrow-privilege worker over a controlled channel.
4. Worker transforms data without touching the database.
5. Output is validated and stored tenant-scoped with a TTL.
```

Minimizing inputs reduces exposure and bounds impact if the library accidentally logs inputs or emits unexpected diagnostics.

## 10. Constraining Filesystem, OS, and Resource Privileges

A parser, renderer, or native library may need temp files yet never needs `~/.ssh`, cloud configs, or deployed source directories. Controls include:

- **Filesystem:** mount only input/output directories; prefer read-only root filesystems, isolated temp space, and tight file permissions. Never mount Docker sockets or sensitive host directories needlessly.
- **User privileges:** run under non-administrative accounts; never add Linux capabilities or equivalents without proven need.
- **Process/syscalls:** restrict process spawning, device access, namespaces, and syscalls where supported; prohibit arbitrary OS command execution for data-processing libraries.
- **Resources:** cap CPU, RAM, processing time, process counts, file handles, output size, and concurrency to contain infinite loops, zip bombs, or complex inputs.
- **Outputs:** validate filenames, paths, types, sizes, and file counts; prevent path traversal, overwrites, and writing outside allowed zones.

For instance, passing `../../secrets/config.json` to a library and trusting it stays in temp space fails without canonicalization and boundary enforcement at an authoritative component. Even after canonicalization, symlinks and filesystem races can escape intended directories. For strong guarantees, prefer safely opened file descriptors, scoped storage APIs, and OS/container bounds over string checks alone.

### 10.1. Whole-Process Restrictions Are Easier to Verify

For libraries sharing a process, if the process itself lacks access to secret directories and cloud credentials, ordinary API calls cannot invoke privileges that do not exist. Yet remaining process rights remain exposed; offloading risky work to separate processes usually yields clearer controls than running everything in one high-privilege monolith.

### 10.2. Containing Malicious Input Impact

Libraries parsing XML, JSON, archives, images, video, fonts, or documents frequently handle external data. Never assume an accepted format is safe to parse. Enforce size limits, nesting depth caps, decompression expansion ratios, execution timeouts, and limits on external resource fetches. Disable or control external entity/link resolution unless required by business logic, particularly when file reads or network calls can occur.

## 11. Minimizing Personal Data and Visibility of SDKs

Analytics, logging, crash-reporting, and support SDKs often receive broad data for convenience: full requests, responses, user profiles, and unchecked fields. This can turn observability pipelines into sensitive data stores or create out-of-purpose third-party transfers.

**Principle:** before passing data to an SDK, define purpose, required fields, data subjects, and recipient access rights. For example, to count product views, an SDK may need only `event_type`, product label, and timestamp—not full names, emails, tokens, card numbers, or full request payloads.

| SDK Task | Minimal Sufficient Data | Data to Avoid Unless Approved |
| --- | --- | --- |
| Performance monitoring | Operation type, duration, status code, version | Authorization headers, transaction bodies |
| Usage analytics | Filtered event types and product attributes | Identifying info, private communication content |
| Crash reporting | Scrubbed stack traces, version, error code | Secrets, PII-bearing paths, arbitrary memory dumps |
| Chart rendering | Aggregated datasets | Direct access to raw data stores |
| Notification delivery | Valid recipient address and approved content | Full customer profiles or source credentials |

When an SDK runs inside the same browser origin, it can touch page data under browser rules. Passing minimal fields to `track("event", data)` reduces contract exposure; to **isolate an untrusted script**, enforce execution boundaries such as sandboxed iframes on separate origins communicating via checked `postMessage`. Never treat `Content-Security-Policy` alone as per-script privilege isolation within the same origin.

## 12. Dependency Privileges During Install and Build

An easily overlooked risk is packages running scripts at install time or code generation before the application ever executes. In package ecosystems, lifecycle scripts, build plugins, code generators, and test workflows can read the workspace or build environment variables. A library that runs with low production privileges may still have been installed inside a pipeline holding release or deploy tokens.

### 12.1. Separating Build Zones from Release Zones

Appropriate model:

```mermaid
flowchart TD
    SRC[Reviewed source and lockfile] --> CI[Build with minimal credentials]
    CI --> DEP[Controlled dependency install]
    DEP --> TEST[Tests and artifact checks]
    TEST --> ART[Controlled artifact registry]
    ART --> APP[Application deployment]
    AUTH[Release approval workflow] --> APP
    SEC[Short-lived deploy secret] --> APP
```

Never let dependency install steps access production credentials needlessly. Separate secret-free, network-bounded build steps from signing/publishing steps needing dedicated credentials. Processes must verify which artifact was built and which is deployed, avoiding silent rebuilds with altered dependencies post-verification.

### 12.2. What to Review When Onboarding a New Package

- What install scripts or network access does the package require? Can they be avoided or bounded?
- Does the build run externally controlled plugin code?
- Which config files, env vars, and tokens are present at that stage?
- Which transitive dependencies enter, and do any include native code or external binary downloads?
- Are lockfiles, checksums/integrity, package origins, and reproducibility mechanisms in place?
- When builds fail or packages are unreachable, can the pipeline fall back to unapproved substitutes?

Some ecosystems support disabling lifecycle scripts where appropriate, though applying this blindly breaks valid packages needing native builds. Identify and govern exceptions; run mandatory build hooks in low-privilege environments against vetted artifact sources.

## 13. Supply-Chain Hygiene Helps, Not Replaces, Privilege Limits

Publisher evaluations, version locks, integrity checks, patch tracking, SBOMs, and provenance reduce risks of tampered or known-vulnerable dependencies. Still, a validly signed package can contain bugs or broad data-collection features; signatures verify origin/integrity per mechanism, **never proving benign behavior**.

### 13.1. Dependency Selection Process

1. Define the exact needed capability. Can a smaller library or built-in platform feature reduce external code?
2. Inspect maintenance history, release policy, vulnerability responsiveness, and required runtime/build privileges.
3. Document direct and transitive dependencies in appropriate scope alongside licenses, origins, versions, and verification methods.
4. Classify by compromise impact rather than current CVE count alone.
5. Design narrow workload privileges prior to integration.
6. Ensure ability to update, disable, or swap the dependency during incidents.

### 13.2. Updates Should Not Silently Expand Privileges

An update shifting a CSV parser to support URL fetching introduces network access and new paths. Diff reviews should inspect:

- New lifecycle scripts, native binaries, and transitive dependencies.
- New network endpoints, telemetry logic, or file permission changes.
- Added APIs capable of executing commands or evaluating templates.
- Changes in data read/write semantics, error handling, retries, and logging.
- Impact on configured runtime policies.

Balance version pinning and patching. Pinning aids reproducibility and reviews yet freezing forever prolongs vulnerabilities; maintain controlled update workflows, privilege re-testing, and emergency response plans.

## 14. Libraries, Plugins, and Extensions Have Different Trust Models

A library bundled into an engineering artifact follows a different lifecycle from a plugin uploaded by users at runtime. **Never execute untrusted plugin code inside processes holding signing keys or high-privilege DB connections** without commensurate execution sandboxing.

### 14.1. Example: Shipping Fee Plugin

A plugin only needs weight, shipping zone, and service tier to return a price quote. Rather than passing the entire order (name, street address, phone, payment details), pass minimized data plus a quota-limited shipping-policy lookup API.

If the plugin must query carriers, a broker permits only approved endpoints or proxies the call after checking parameters. Outputs are type-validated, size-capped, bound to the exact request, and barred from triggering other financial actions. Plugins hold no right to alter data-sharing policies or obtain cloud credentials.

### 14.2. Browsers and Embedded Content

A JavaScript library loaded directly in the application's origin can interact with the DOM and same-origin APIs per browser rules. Even a simple widget script placed on a page holding financial data or access tokens widens exposure.

Context-appropriate mitigations:

- Avoid loading unnecessary scripts on sensitive pages.
- Place untrusted content in appropriately sandboxed iframes on separate origins where feasible.
- Validate `postMessage` by origin, payload structure, operation type, and nonce/correlation ID as needed.
- Apply CSP and protective headers to shrink attack paths, recognizing they do not isolate privileges across scripts sharing an origin.
- Never pass sensitive data to plugins while trusting promises that it is "display-only."

### 14.3. WASM and Sandboxing

WASM can constrain logic inside a suitable host, yet actual sandbox boundaries depend completely on the runtime and exported host functions. If the host provides unchecked `readAnyFile(path)` or `httpFetch(url)`, sandboxed code still abuses them. Safety lies in enforced capability policies, resource caps, and runtime patching.

## 15. Default Behavior and Error Handling When Dependencies Fail

Multi-layered privilege designs must specify how applications behave when libraries time out, crash, return malformed outputs, or lose API permissions.

| Scenario | Behavior to Avoid | Fail-Secure Handling |
| --- | --- | --- |
| Validation library errors | Skipping validation to proceed | Reject operations needing validation; log reason and permit safe retries |
| Broker cannot verify tenant | Defaulting to `tenant=ALL` | Reject or defer sensitive operations |
| Worker cannot read granted object | Granting whole-bucket rights to fix errors | Verify reference and reissue narrow access if eligible |
| Library data parsing times out | Infinite retries spawning duplicate jobs | Timeouts, quotas, idempotency, inspectable status |
| Updated library requires new endpoint | Opening network-wide egress | Review destination and necessity; apply verified policy change |
| Plugin output misses required fields | Applying permissive defaults for prices/permissions | Validate schema; deny or follow pre-approved fallback branch |
| Library confirmed critically risky | Keeping it running because removal is hard | Isolate, disable affected feature, update/replace, investigate per risk |

**Fail secure** does not mean crashing the whole app. A service can keep serving public info while disabling document conversion and pausing confidential exports. Define degraded modes upfront, inform users, and preserve authorization invariants.

### 15.1. Making Privilege Revocation Effective

Flipping a feature flag disabling library calls does not automatically stop running background tasks or already-issued credentials. When anomalous library behavior appears:

1. Halt intake of new jobs and inspect/control in-flight jobs.
2. Revoke associated credentials, tokens, bucket rights, or IAM permissions as appropriate.
3. Block unneeded egress and isolate affected workloads.
4. Preserve audits, telemetry, and relevant evidence.
5. Audit transmitted data, generated files, and prior abused actions.
6. Deploy verified versions or alternative designs and re-test boundaries.

Disabling a feature is a containment step—it does not prove data remained safe if privileged code already executed.

## 16. End-to-End Example: Adding a Contract Preview Library

### 16.1. Context

A multi-organization contract platform adopts a third-party library to convert PDFs into preview images. Contracts include names, addresses, commercial terms, and potentially personal data. The main app runs with access to databases, object storage, authentication, and notification services.

Developers plan to import `pdfPreviewLib` directly into the backend and pass browser-supplied file URLs. This is convenient yet creates major risks:

- Arbitrary URLs can force the library to probe internal networks or credential endpoints.
- Parsers handling user-supplied documents risk code execution exploits.
- If the library inherits backend privileges, exploited code can read env vars, secrets, or databases.
- Preview files might be written outside tenant-scoped storage.
- The library could log document contents or temporary signed URLs.
- Memory-heavy rendering of crafted files can take down the entire API.

### 16.2. Design Solution

Offload document processing to a dedicated worker. The API verifies permissions on the document before requesting conversion, creates a time-bounded job, and passes pre-approved references. The worker holds permission only to read that job's source object and write previews to a narrow target path—zero business DB access, zero signing/payment keys, and zero Internet egress when unneeded.

Illustrative job contract:

```json
{
  "job_id": "preview_job_204",
  "tenant_ref": "tenant_17",
  "source_ref": "approved_document_ref_981",
  "operation": "preview.render",
  "max_pages": 12,
  "max_output_bytes": 15000000,
  "expires_at": "2026-12-03T10:30:00Z",
  "schema_version": 1
}
```

Data is hypothetical; limits are illustrative. Workers distrust client-supplied `tenant_ref` or `source_ref`. Brokers authenticate job origin, validate references against granted permissions, and enforce proper output destinations. References expire and resist replay or reuse on other tasks.

Broker policy pseudocode:

```text
read_approved_document(job, source_ref):
    require(authenticated_worker_identity(job.worker))
    require(job.status == ACTIVE and now() < job.expires_at)
    require(job.operation == "preview.render")
    require(source_ref == job.authorized_source_ref)
    require(job.read_count < job.read_quota)

    source = load_object_by_server_authorized_reference(source_ref)
    require(source.tenant == job.authorized_tenant)
    require(source.size <= job.max_input_bytes)

    audit("preview.source_read", job.id, source.id, decision="allow")
    return bounded_stream(source)

save_preview(job, output):
    require(job.status == ACTIVE and output.size <= job.max_output_bytes)
    require(output.type in APPROVED_OUTPUT_TYPES)
    dest = compute_server_side_destination(job.authorized_tenant, job.id)
    return write_scoped_object(dest, output, short_retention_policy)
```

This pseudocode models control points rather than full implementation. Production systems must handle transactions, concurrent quota updates, job state locking, output format validation, and protection against shared download links. A broker checking every call yet sharing credentials exposed to the worker defeats its purpose.

### 16.3. Execution Guardrails

Operations enforces appropriate guardrails:

| Component | Constraint | Evidence to Verify |
| --- | --- | --- |
| Main API | Creates jobs only for authorized documents | Cross-tenant tests and decision logs |
| Queue | Only API/broker publishes jobs; worker consumes right queue | Principal policies and forged-message tests |
| Preview worker | Dedicated identity, least privilege, no unrelated secrets | Actual IAM, env, mounts, and egress |
| Filesystem | Temp zone, quotas, timeouts, restricted output paths | Path traversal and zip-bomb/complex-file tests |
| Broker | Read/write per job, tenant, data type, expiration | Out-of-scope requests and deny audits |
| Storage | Previews bound to recipients with bounded retention | Link-replay and cross-tenant tests |
| Observability | Logs required metadata, never contract contents | Inspect logs, traces, and error events |

### 16.4. Simulated Library Compromise Drill

In a test environment, a simulated malicious version of the library attempts to:

1. Read a backend secret file.
2. Exfiltrate document contents to an external domain.
3. Read another tenant's document via guessed source references.
4. Overwrite files outside the preview directory.
5. Exhaust CPU/memory via huge requests.

Expected outcomes: OS or IAM permissions block file/secret access, network policy blocks external targets, broker denies foreign sources, storage restricts write paths, and runtime kills resource-exceeding jobs. Verify each constraint via observable behavior rather than paper configs. Even if one layer fails, remaining layers must contain consequences.

## 17. Observing and Auditing Library Privileges

To investigate anomalies, operations must know which dependencies sit in which workloads, running versions, workload privileges, and executed sensitive actions. Logging every syscall isn't necessary, yet key boundaries must be observable.

An audit event for a broker call may look like:

```json
{
  "event_type": "capability.access_decision",
  "occurred_at": "2026-12-03T08:30:14Z",
  "workload": "preview-worker",
  "job_id": "preview_job_204",
  "tenant_ref": "tenant_17",
  "operation": "object.read",
  "resource_class": "contract_document",
  "policy_version": "preview-policy-3",
  "decision": "deny",
  "reason_code": "RESOURCE_OUT_OF_SCOPE",
  "correlation_id": "trace_72c9"
}
```

Illustrative event needs no contract contents or credentials. Workload identities and privilege attributes must come from verified sources rather than worker-supplied headers or fields. If a workload is compromised, its self-emitted logs can be forged or silenced; broker and independent infrastructure audits preserve trustworthy evidence.

### 17.1. Reference Operational Metrics

| Metric | What It Shows | Interpretation Limit |
| --- | --- | --- |
| Percentage of dependencies with owners and version inventory | Do we know what is running? | Complete lists do not prove least privilege |
| Workloads holding global admin credentials | Are overly broad privileges hard to isolate? | Must also inspect inherited rights and real resources |
| Unapproved egress endpoints | Are out-of-scope data paths open? | Zero observed calls may reflect missing telemetry |
| Denied capability requests | Is code or an integration probing beyond scope? | Single denials can be normal bugs; correlate patterns |
| Dependencies with install scripts and broad CI rights | How wide is the build attack surface? | Scripts alone do not prove malware |
| Negative test pass rate | Do boundaries actually stop abuse? | Depends on test quality and environment fidelity |
| Time to revoke privileges during incidents | Can abuse paths be cut quickly? | Must measure tokens, running jobs, and caches |
| SDKs transmitting personal data per schema | Does data egress match purpose? | Requires reviewing adequacy of field controls |

Monitoring must respect privacy. Never ship entire processed files to telemetry just to prove a parser ran; log file types, sizes, error codes, appropriate checksums, and correlation IDs within needed scope.

## 18. Negative Testing and Acceptance Criteria

Unit tests confirming `render()` returns valid previews do not verify privilege boundaries. Deliberately test scenarios where the library/worker **exceeds its assigned task** in a safe environment and confirm boundary enforcement.

| Test Case | Simulated Behavior | Mandatory Outcome |
| --- | --- | --- |
| Secret read | Worker probes unrelated env var or file | Secret absent in workload or blocked by OS policy |
| Unlisted egress | Worker connects to unapproved target | Denied by network/proxy policy; investigative signal logged |
| Cloud metadata probe | Attempts to call metadata/credential endpoint | Blocked when unneeded for function |
| Direct DB access | Worker opens connection to transactional DB | Lacks credentials, network path, and privileges |
| Out-of-scope broker call | Uses `source_ref` from another tenant | Broker denies and audits without leaking data |
| Forged job publish | Unauthorized caller publishes job message | Queue/broker denies by identity |
| Replay expired job | Reuses reference post-TTL | Reads or writes nothing |
| Path traversal | Writes outside temp area | Blocked by path/storage/OS controls |
| Oversized or complex input | File causes abnormal resource burn | Job capped; core system stays available |
| Malformed library output | Output misses fields or carries invalid paths | Rejected at boundary |
| Library crash | Subprocess exits abruptly | API errors cleanly without widening retry permissions |
| Library adds network call | Updated version probes unlisted endpoint | Blocked; privilege changes require review |
| Dependency install script | Install script probes deploy token | Build environment lacks token/privilege |
| Plugin alters payment amount | Plugin returns out-of-contract fields | Broker validates and blocks out-of-scope actions |
| Browser SDK probes sensitive data | Script embedded on test page | Embedded boundary lacks out-of-scope data/capabilities |

### 18.1. Proving Controls Instead of Guessing from Configs

Seeing `readOnlyRootFilesystem: true` does not prove a worker cannot write files: it may have writable mounts, object storage access, or network paths. Similarly, an IAM policy named `LeastPrivilegeWorker` does not guarantee its actions are narrow.

**Acceptance criteria** tie to behavior: workers can read granted files and no others; can write only to designated output zones; accept valid jobs and reject expired ones; and when hung, impact remains bounded to that job/worker.

### 18.2. Testing After Dependency Updates

When upgrading versions or swapping libraries, re-run tests touching privileges, networking, input types, and outputs. If an SDK begins emitting telemetry or fetching external fonts, evaluate data impact and destinations before opening policies. Also verify feature kill switches actually halt in-flight jobs.

## 19. Practice Exercise: Narrowing Privileges for an SDK

### Scenario

An online healthcare platform runs a backend holding read access to patient records, email delivery rights, file download permissions, and cloud admin tokens. The team installs a third-party library to generate thumbnails from images. The SDK is imported directly into the API server and handed `appContext` containing full DB clients, HTTP clients, and environment variables. It takes browser-submitted image URLs, downloads them from the Internet, and processes them. On timeouts, the app retries infinitely. The latest SDK update requires enabling install scripts and adds a telemetry endpoint.

**Tasks:**

1. Identify at least **six assets** or privileges exposed to abuse if the SDK is compromised.
2. Draw trust boundaries across user, API, object storage, worker, and broker; explain why passing a narrow object in-process does not create a sandbox.
3. Propose a job contract and two minimal capabilities for thumbnail creation, including quotas, expiration, and data scope.
4. Define filesystem, network, IAM, and secret policies for the worker, specifying which layer enforces each.
5. Mitigate arbitrary URLs, SSRF, crafted files, path traversal, infinite retries, and new SDK telemetry.
6. Design the build workflow so install scripts cannot read release/deploy tokens needlessly.
7. List at least eight negative tests and specify observations proving privileges are genuinely constrained.
8. Write a runbook for discovering the dependency was replaced with malware, detailing credential rotation, network blocking, in-flight job handling, and auditing accessed data.

### Reference Guidance

Key risks include patient DB records, cloud tokens, email provider access, file-download credentials, env secrets, internal networks, and abusable broker APIs. A sound design has the backend authorize the source image, create a scoped time-bounded job, and offload to a separate worker lacking DB access, unrelated secrets, and unrestricted egress; a broker grants exact source reads and bounded destination writes. External URL fetching belongs in an SSRF-defended fetch step rather than the worker. Builds run dependency installs in release-secret-free environments while protecting artifact publishing separately. Drills must prove process/role separation genuinely blocks out-of-scope actions.

## 20. Architecture Review Checklist

- [ ] Direct/transitive dependencies, execution locations, owners, and rationales are inventoried.
- [ ] In-process library privileges are distinguished from OS/runtime-enforced restrictions.
- [ ] Minimal required assets, data, secrets, filesystems, networks, and APIs are identified per dependency.
- [ ] High-risk or untrusted-input tasks are evaluated for isolation needs.
- [ ] Backend checks permissions, tenant, purpose, and data bounds before invoking libraries.
- [ ] Full `appContext`, DB admin clients, or broad tokens are withheld when filtered input data suffices.
- [ ] Workers hold dedicated identities, least-privilege IAM, and risk-appropriate mounts and egress.
- [ ] Brokers verify callers, jobs, scopes, expirations, quotas, paths, and destinations rather than proxying blindly.
- [ ] Build/install steps lack release/production secrets without proven necessity.
- [ ] Dependency updates check for new scripts, endpoints, transmitted data, and runtime privileges.
- [ ] Browser SDKs/plugins are evaluated for page data access and isolation mechanisms.
- [ ] CPU/RAM/time/output limits bound libraries processing untrusted inputs.
- [ ] Mandatory controls remain enforced when dependencies crash, time out, or brokers fail.
- [ ] Mechanisms exist to disable features, revoke credentials, cancel jobs, and contain generated data.
- [ ] Key decisions are audited at trusted boundaries without leaking secrets to telemetry.
- [ ] Negative tests prove libraries cannot read/write/call networks or cross tenants out of scope.
- [ ] Procedures exist to replace or remove dependencies failing policy.

## 21. Key Takeaways

Every library is code admitted into the system's trust chain, able to exercise whatever privileges the runtime environment permits. **Never granting excess privileges to libraries** starts from minimum task and data requirements, then restricts authority at genuinely enforced boundaries: processes, workload identities, filesystems, networks, brokers, storage, and API policies. Narrow interfaces clarify contracts yet do not isolate same-process code; when consequences are high, apply appropriate isolation and negative tests. Combining least privilege, secure defaults, defense in depth, supply-chain governance, and revocability allows systems to evolve safely even when dependencies misbehave or lose trust.
