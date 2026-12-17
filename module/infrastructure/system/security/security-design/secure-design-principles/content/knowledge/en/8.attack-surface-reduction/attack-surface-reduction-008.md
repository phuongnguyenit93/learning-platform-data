# Reducing Complex Parsers and Formats to Shrink the Attack Surface

Whenever a system ingests external data, it needs a **parser (syntax analyzer/decoder)** to turn raw bytes into usable structures. Every supported format, decoding layer, and compatibility mode creates another path processing untrusted input. A seemingly simple request—"allow uploading any document type"—can force an app to handle dozens of file formats, compression layers, metadata, embedded assets, macros, or nested containers.

In the **Attack Surface Reduction** chapter of the **Secure Design Principles** module, the design rule is: **accept only the formats truly required by business needs and minimize processing complexity at trust boundaries**. This lesson pairs attack surface thinking with secure defaults, least privilege, defense in depth, and fail-secure error handling prior to deployment.

**Learning Objectives:** Identify where parsers touch untrusted data; evaluate dropping unnecessary formats or features; cap size, depth, and decoding cost; prevent interpretation discrepancies across components; and design tests proving malformed data cannot leak info, bypass permissions, or exhaust resources uncontrollably.

## 1. How Do Parsers and Formats Affect the Attack Surface?

The **attack surface** is the set of points where untrusted actors can interact with the system and affect protected assets. For input data, that includes not only network ports or API URLs, but **every decoder and processing branch triggered as data enters**.

Consider an uploaded file's processing chain:

```mermaid
flowchart LR
    U["Untrusted sender"] --> H["HTTP / multipart parser"]
    H --> C["Decompression / file sniffing"]
    C --> F["Format-specific parser"]
    F --> M["Metadata / content processing"]
    M --> S[("Storage and application")]
```

Each link can fail: malformed structure, declared size mismatching actual size, deeply nested objects, duplicate keys, decompression bombs, or libraries interpreting data differently than earlier validation steps. If a parser is exploited, impact depends on **process privileges, isolation level, file access, and data permissions**.

### Three Factors Determining Risk

| Factor | Question to Ask | Example |
| --- | --- | --- |
| **Reachability** | Who can send data to the parser? | A public endpoint differs from config files fed solely through a controlled pipeline |
| **Complexity** | How many features, layers, variants, and extension points does the format carry? | Fixed-schema UTF-8 plain text differs from documents carrying embedded objects and scripts |
| **Privileges and Impact** | If the parser crashes or is hijacked, what can it affect? | A decoder running with read access to all documents carries different impact than a networkless worker isolated from sensitive data |

Reducing supported formats shrinks **execution paths and assumptions needing verification**, yet a "simple" parser is not automatically safe. Even a small format can be mishandled if resource caps, schemas, or authorization are skipped.

## 2. Parser Layers Commonly Overlooked

Listing `JSON.parse` or a PDF library is not enough. Parsers also live in:

- **Network edge:** HTTP requests, headers, URLs/queries, multipart forms, WebSockets, gRPC, proxies, and API gateways.
- **Encoding and packaging:** UTF-8/UTF-16, URL encoding, Base64, Gzip, ZIP, tar, and nested containers.
- **Business payloads:** JSON, XML, YAML, CSV, Excel, HTML, Markdown, PDF, images, audio/video.
- **Third-party tools:** Thumbnailers, conversion engines, malware scanners, metadata readers, search text extractors.
- **Background data paths:** Job queues, webhooks, batch imports, email attachments, re-displayed logs, backup restores.
- **Export/rendering steps:** Browsers rendering HTML/SVG, spreadsheet apps evaluating CSV, document viewers opening exports.

Inputs that look "internal" remain **untrusted** if they originated from users, partners, external systems, or persisted storage without verification at the point of use. For instance, a worker reprocessing files from storage must not assume safety merely because the file passed an earlier upload step.

### Risk Patterns by Format Category

| Format / Processing Layer | Common Complexity Points | Design Risks to Assess |
| --- | --- | --- |
| JSON | Deep nesting, huge numbers, duplicate keys, schema type mismatches | Divergent decisions between parser/validator; unauthorized field usage |
| XML | DTDs, entities, namespaces, external resource references | Unintended external resource access; CPU/memory exhaustion |
| YAML | Aliases, anchors, custom tags, type inference, object construction | Unexpected type instantiation, recursive aliases, unsafe deserialization |
| CSV | Varying quote/delimiter rules, encodings, cells evaluated by spreadsheets | Column misalignment; formulas executed when opened in spreadsheets |
| ZIP/tar | High compression ratios, nested archives, entry names, symlinks, declared sizes | Resource exhaustion; writing files outside target directory |
| PDF/office docs | Embedded objects, fonts, images, dynamic content, metadata, format versions | Extra sub-parsers, expensive conversions, buggy document engines |
| Images/video | Codecs, metadata, multi-frame, pixel dimensions | Decoder corruption, memory spikes, thumbnailer overload |
| URLs and path strings | Percent-encoding, Unicode, relative paths, normalization rules | Interpretation mismatch between gateway and backend; wrong object checked |

**Counting formats cannot replace threat modeling.** Analyze **which format crosses which trust boundary, which parser handles it, and what fails if it goes wrong**.

## 3. Start With an Inventory and Data Flow Diagram

A useful inventory table includes:

| Data Source | Supported Formats | Processing Component | Backing Assets | Needed by Business? |
| --- | --- | --- | --- | --- |
| Report config creation API | JSON, XML, YAML | Gateway and report service | Report configuration rights | JSON suffices for current clients; evaluate dropping the other two |
| Avatar upload | JPEG, PNG, SVG, GIF, HEIC | API, decoder, thumbnailer | File store and image processor | Likely only JPEG/PNG needed |
| Employee roster import | CSV, XLSX | Import worker, spreadsheet library | HR database | Must evaluate real need per format |
| Partner webhook | Signed JSON | Event intake API | Payment state | Needs format and schema versions supported by partner |
| Legacy document pipeline | ZIP holding mixed file types | Extractor and converter | Processing hosts and storage | Can retire or isolate processing in sandbox |

For each path, ask:

1. **Who controls the bytes?** Unauthenticated users, limited users, partners, or release pipelines only?
2. **How many times is it decoded/parsed?** Proxies, middleware, app libraries, and workers may re-parse the same input.
3. **Which format or features are actually used?** Do we need dynamic SVG, XML entities, YAML tags, or nested archives?
4. **Under what privileges does the processor run?** Network access, secrets, DB rights, writes outside temp directories, or privileged actions?
5. **What happens on parse errors?** Does it block before writing data and return safe errors, or fall back to a "lenient" parser?
6. **Who owns the format?** Are there versioning, schema docs, update policies, and tests?

If a format has no remaining users or clear business reason, **dropping support** usually beats piling on extra filters.

## 4. Architectural Strategies for Reducing Parsers and Formats

### 4.1. Accept as Few Formats as Possible

If an API only needs structured data, prefer **one standardized format with an explicit schema** instead of simultaneously supporting JSON, XML, YAML, and form-urlencoded. Standardizing formats lets you apply uniform validation, monitoring, and testing.

For example, `POST /reports` accepts only `application/json` and returns `415 Unsupported Media Type` for unsupported content types. Never "try parsers one by one until one understands the input."

### 4.2. Narrow Features Within the Chosen Format

Accepting `application/json` does not require accepting every valid JSON structure. If business logic needs only `name`, `startDate`, and `endDate`, specify:

- Accept **one top-level JSON object**; reject arrays or primitives.
- Allow only defined fields; specify handling for unknown fields or duplicate keys.
- Cap string lengths, element counts, numeric ranges, date formats, and cross-field rules.
- Never auto-bind parsed objects directly onto class/domain models by mass-assigning unverified properties.
- Any nested structure must carry a schema and nesting depth cap.

**For formats affecting permissions or signatures:** unify duplicate-key handling, number types, and canonicalization before signing, verifying, or authorizing.

### 4.3. Avoid Broad Compatibility Modes and Dangerous Fallbacks

Some systems try multiple encodings, auto-repair broken JSON, allow "JSON with comments," treat unparseable XML as plain text, or accept files by extension even when bytes mismatch. That gives the system multiple interpretations of the same input.

Define **one formal contract** per endpoint. If legacy versions must be supported, run a managed migration path with a sunset date and dedicated tests rather than accumulating parsers forever.

### 4.4. Normalize Into a Simple Internal Model

If multiple partner formats are mandatory, isolate conversion at an **ingestion boundary** and convert immediately into a small, schema-verified internal model. Downstream services should never have to parse raw XML/YAML/PDF or repeatedly re-parse untrusted bytes.

Normalization **does not eliminate risk** in the boundary parser. Bound and isolate the converter itself, verify output data, manage source files, and prevent original files from being accessed as executable content.

### 4.5. Strip "Hidden" Sub-Processors Too

A document library may invoke decompressors, font renderers, external converters, or fetch referenced URLs. Inspect **dependency trees and helper tools**, especially for complex file handlers. Disable unneeded features: external entities, macros/scripts, network resource loading, plugins, unused formats, or unbounded recursion.

Aim for a **small, predictable data path with clear privilege boundaries**, not just swapping parser library names.

## 5. Designing an Untrusted Data Intake Pipeline

A safe pipeline layers checks, yet **those layers must never excuse accepting unneeded formats**. Typical sequence:

```mermaid
flowchart TD
    U["Untrusted input"] --> A["Check protocol, media type,<br/>raw size, and quota"]
    A --> B["Decode with chosen parser<br/>under resource caps"]
    B --> C["Validate schema and semantics"]
    C --> D["Map to verified internal model"]
    D --> E["Authorize action/resource"]
    E --> F["Execute and store permitted data"]
    A -->|"Invalid"| X["Reject safely"]
    B -->|"Parse error / over quota"| X
    C -->|"Schema mismatch"| X
    E -->|"Unauthorized"| X
```

### 5.1. Protocol Check and Format Identification

Accept only media types declared by the endpoint; never treat client filenames or `Content-Type` headers as proof of a valid file. On upload, cross-check headers, format signatures (*magic bytes*), and **actual decoding** via the permitted parser. These checks complement each other yet do not by themselves certify safety.

Across multiple proxies or frameworks, specify consistent rules for duplicate headers, body length, content encodings, and charsets. One layer must not interpret messages differently from the next.

### 5.2. Set Caps Before and During Parsing

Do not rely solely on `Content-Length`: data can arrive via chunked/streaming transfers, and headers can be omitted or spoofed. Count **actual bytes read**, cap post-decompression size, and bound input fed to parsers.

Quotas to consider:

| Resource | Required Limit Example | Without a Limit |
| --- | --- | --- |
| Raw request size | Max bytes per endpoint | Bandwidth and memory exhaustion |
| Decompressed size | Permitted output bytes | Tiny compressed file expands hugely |
| Nesting depth & item count | Nested JSON objects/arrays, aliases, XML nodes | Stack/heap exhaustion or prolonged CPU time |
| Unit sizes | String length, field names, CSV columns, archive entries | Uncontrolled allocations |
| Processing time | Per-request/job timeout and CPU limits | Worker hangs, availability loss |
| Task resources | Memory/CPU quotas, concurrent jobs, temp disk size | Single input degrades entire cluster |
| I/O & external access | Restrict URL calls, out-of-scope file reads, disk writes | Data exposure or cross-system impact |

Exact thresholds depend on business needs and infrastructure capacity; no universal number fits all systems. **Gateway caps do not replace worker caps**, especially when message queues feed data from additional paths.

### 5.3. Separate Three Distinct Check Layers

1. **Syntax:** Can the parser decode JSON/XML/CSV per the selected format?
2. **Schema:** Do fields, types, enums, depths, sizes, and versions match the contract?
3. **Semantics and authorization:** Does data make business sense and is the caller authorized on the target resource?

For instance, `{"role":"admin"}` is completely valid syntax yet never means the caller may grant themselves a role. Similarly, a validly decoded PNG must not automatically be served directly to browsers with arbitrary headers or paths.

**Fail secure:** If parsing, schema validation, or authorization is unreliable, stop before performing sensitive actions. Never write partial data and error afterward unless business transactions and safe rollback are explicitly designed.

## 6. TypeScript Example: Endpoint Accepting Narrow JSON Only

Suppose an endpoint lets users create a report template with `name`, `startDate`, and `endDate`. The design removes XML/YAML and unneeded input types.

The pseudocode below illustrates **actual byte caps, UTF-8 charset, media type, and schema**. Real frameworks may read/decompress bodies before handlers run; in that case, place bounds at the **actual reading layer** rather than re-reading an already-consumed stream.

```ts
type ReportInput = {
  name: string;
  startDate: string;
  endDate: string;
};

const MAX_BODY_BYTES = 16 * 1024; // Illustrative threshold; tune to business needs.

async function readBounded(
  chunks: AsyncIterable<Uint8Array>,
  maxBytes: number
): Promise<Uint8Array> {
  const parts: Uint8Array[] = [];
  let total = 0;
  for await (const part of chunks) {
    total += part.byteLength;
    if (total > maxBytes) {
      throw new Error("BODY_TOO_LARGE");
    }
    parts.push(part);
  }
  const output = new Uint8Array(total);
  let offset = 0;
  for (const part of parts) {
    output.set(part, offset);
    offset += part.byteLength;
  }
  return output;
}

function validateReportInput(value: unknown): ReportInput {
  if (value === null ||
      typeof value !== "object" ||
      Array.isArray(value)) {
    throw new Error("INVALID_SCHEMA");
  }
  const data = value as Record<string, unknown>;
  const allowed = new Set(["name", "startDate", "endDate"]);
  const keys = Object.keys(data);
  if (keys.length !== 3 || keys.some((key) => !allowed.has(key))) {
    throw new Error("INVALID_SCHEMA");
  }

  if (typeof data.name !== "string" ||
      data.name.length < 1 || data.name.length > 80 ||
      typeof data.startDate !== "string" ||
      typeof data.endDate !== "string") {
    throw new Error("INVALID_SCHEMA");
  }
  const datePattern = /^\d{4}-\d{2}-\d{2}$/;
  if (!datePattern.test(data.startDate) ||
      !datePattern.test(data.endDate)) {
    throw new Error("INVALID_SCHEMA");
  }
  // Also validate calendar date existence and startDate <= endDate
  // using a trusted date library and business time policy.
  return {
    name: data.name,
    startDate: data.startDate,
    endDate: data.endDate
  };
}

async function createReport(request: RequestWithByteStream) {
  // HTTP-layer parser must enforce a consistent header contract.
  if (!isJsonUtf8ContentType(request.headers)) {
    return response(415, { code: "UNSUPPORTED_MEDIA_TYPE" });
  }
  if (!isIdentityContentEncoding(request.headers)) {
    return response(415, { code: "UNSUPPORTED_CONTENT_ENCODING" });
  }

  let input: ReportInput;
  try {
    const raw = await readBounded(request.byteStream, MAX_BODY_BYTES);
    const source = new TextDecoder("utf-8", { fatal: true }).decode(raw);
    const parsed: unknown = JSON.parse(source);
    input = validateReportInput(parsed);
  } catch {
    return response(400, { code: "INVALID_REPORT_INPUT" });
  }

  const principal = await requireVerifiedPrincipal(request);
  if (!(await mayCreateReport(principal, input))) {
    return response(403, { code: "FORBIDDEN" });
  }
  // Never pass parsed objects straight to models or take role from body.
  const report = await reportService.createForPrincipal(principal, input);
  return response(201, { id: report.id });
}
```

**Scope and limitations of the example:**

- This is illustrative code; `RequestWithByteStream`, `isJsonUtf8ContentType`, and helpers must be implemented against the actual framework. Byte-sum checks must guard against integer overflow/allocate safely; production should rely on vetted streaming/bounded buffer APIs.
- The illustrated handler **does not support compressed requests**. If an upstream proxy decompresses before the handler, enforce caps on both compressed and decompressed bytes at appropriate points.
- Standard `JSON.parse` **does not reject duplicate JSON keys**: later keys overwrite earlier ones. If the contract forbids duplicate keys (especially for security config or signed payloads), use a parser or verifier that checks duplicates **before** key collisions are lost.
- Date regex checks format only; `2026-02-31` matches the regex yet is invalid. Perform semantic date validation separately.
- Over-limit bodies may be rejected at the HTTP layer with `413 Payload Too Large`; the generic `400` in this example keeps pseudocode brief rather than prescribing a strict status code.
- Input strings still require context-appropriate handling when rendered, exported as CSV, used in paths, or passed into queries. Schema validation **does not replace output encoding or authorization**.

The primary takeaway is: **one endpoint, one supported format, strict schema, resource limits, and rejecting unknown paths**.

## 7. When Data Has Multiple Interpretations: Parser Differential

A **parser differential** occurs when two components interpret **the same raw bytes in two different ways**. This is especially dangerous when the first component checks validity or permissions while the second executes something else.

Example scenarios:

- Gateway normalizes paths one way, service normalizes another way: security checks run on route A while backend executes route B.
- Validator picks the first occurrence of a JSON key while the app parser picks the last: validation and execution see different values.
- One component trusts MIME from a header while another sniffs content and triggers an unexpected parser.
- An archive extractor resolves entry names/paths differently than the pre-extraction safety check.
- Signature verification hashes strings normalized under Rule A, while the processor uses Rule B.

### How to Reduce Interpretation Discrepancies

1. **Single input data contract:** Unify encoding, media type, schema version, duplicate-key policy, paths, and invalid-input handling.
2. **Never re-parse to make separate decisions:** Parse once at the proper trust boundary, emit a validated typed internal model, and pass that rather than raw contextless strings.
3. **Ordered canonicalization:** When normalizing paths or Unicode, define which standard runs, where, and before which check—never let multiple layers re-normalize independently.
4. **Never auto-guess formats on ambiguous input:** Require senders to declare an allowed format, then verify with the matching parser and schema; reject mismatches.
5. **Bind signatures to consumed data:** Define exact canonical bytes or models signed, ensuring processors operate on the exact verified content.
6. **Test across components:** Do not only unit-test individual parsers; test gateway → service → worker → storage end-to-end for discrepancies.

In particular, **"decode one more time just to be sure" is not a safe default**. If data is validated after one decode and decoded a second time downstream, inert characters can turn into control sequences or path traversals.

## 8. File Upload Problem: Accept Fewer Formats and Process in Isolation

Suppose an app lets users upload **avatars**. The real need is displaying a static image, yet an initial design accepts SVG, GIF, PNG, JPEG, PDF, multi-frame images, and office documents, picking a converter automatically. A simple feature ends up dragging along numerous parsers, converters, and rendering branches.

A reduction approach:

1. **Explicit contract:** Accept only PNG and JPEG for avatars; cap bytes, width/height dimensions, and total pixels; disallow dynamic SVG, documents, or archives on this endpoint.
2. **Verify actual format:** Treat file extensions and `Content-Type` as untrusted; the allowed image parser must decode successfully within quotas.
3. **Run in a low-privilege worker:** No production secret access, no writes outside working dir, restricted CPU/memory and network access; never run processors under admin accounts.
4. **Emit standardized output:** Decode and re-encode into an approved format, strip unneeded metadata, cap output size; never serve raw uploaded files directly in ways that execute active content.
5. **Controlled storage:** Place new uploads in quarantine, promoting to serving storage only after checks pass; enforce permissions by user/resource rather than client-chosen filenames.
6. **Fail securely:** Decoder crashes, timeouts, format mismatches, or scan/check errors leave files unserved; clean up/manage temp files systematically.

```mermaid
flowchart TD
    C["Client: PNG/JPEG per contract"] --> G["Upload API<br/>quota, byte limit, initial checks"]
    G --> Q["Quarantine storage<br/>never served directly"]
    Q --> W["Isolated worker<br/>bounded decode, re-encode"]
    W -->|"Valid"| S["Normalized image store<br/>narrow access rights"]
    W -->|"Error / over quota"| R["Reject, clean temp files<br/>and log event"]
    S --> A["API/CDN serves file<br/>per policy"]
```

**Defense-in-depth note:** Magic-byte checks, re-encoding, malware scanning, and worker isolation address different risks. None is infallible. A structurally valid image can still exploit decoder bugs; therefore worker privilege bounds and patching decoder libraries remain vital. Moreover, **accepting only PNG/JPEG does not guarantee safety** if decoders malfunction or quotas go unenforced.

### What If Complex Documents Are Truly Required?

For systems needing PDF or XLSX, you cannot simply "ban all complex formats." Instead:

- Isolate a **dedicated conversion service** with managed library versions, restricted filesystem, network, and resource rights.
- Disable active features, macros, external resource loading, and unnecessary plugins where supported by the platform.
- Define **a single output format** for downstream use—e.g., plain text extraction or preview images—rather than letting other services re-parse raw uploads arbitrarily.
- Enforce end-to-end bounds: source size, page count, object count, processing time, generated file count, output size, and archive depth.
- Store raw files in protected storage with lifecycle policies; never wire raw uploads into admin UI execution paths.
- Track patching, replacements, or deprecation when parser libraries become unmaintained.

**Never treat "sandbox" as a mere buzzword:** it only helps when permissions are genuinely stripped, isolation boundaries exist, resources are capped, and communication paths are tested. A container mounting sensitive host paths, admin sockets, or broad data rights will not contain parser exploitation.

## 9. Format-Specific Decisions for Common Formats

### 9.1. XML: Strip Unneeded Features

If business logic needs XML, use parsers and modes matched strictly to expected input. For untrusted XML, avoid **DTD and external entity** processing unless needed; block libraries from fetching remote resources or reading local files via XML references.

Do not assume a generic "disable XXE" flag applies identically across libraries: verify **exact parser settings, versions, and secondary parse paths**. Cap tree depth, text size, and processing time; apply schemas as needed.

### 9.2. YAML: Restrict Dynamic Types and Aliases

YAML is convenient for operator-controlled configs yet packs tags, aliases, object instantiation, and implicit type coercion. If users must submit YAML, avoid arbitrary object deserialization modes, cap aliases/depth, and validate schemas post-parse. For public APIs needing simple objects, consider **rejecting YAML altogether**.

An easy rule: **trusted release configurations** and **untrusted user inputs** should not share the same parser/privileges unnecessarily.

### 9.3. CSV: Simple Formats Still Carry Semantics in Consumer Tools

CSV is row/column delimited text, yet parsers disagree on quoting, delimiters, newlines, encodings, and ragged rows. Specify consistently: column counts, headers, cell lengths, row caps, encoding, and malformed-row handling.

When exporting user-supplied data for spreadsheets, spreadsheet tools can **interpret cells as formulas**. This is not a backend CSV reader bug, but a risk at **the export path and consuming tool**. If only plain text is needed, apply export protections suited to target spreadsheet software, test values starting with formula-triggering characters, and avoid raw CSV as a high-privilege data channel.

Do not pick an arbitrary escape prefix assuming every spreadsheet tool handles it identically. Test against supported readers and consider whether recipients might reformat or strip protective characters.

### 9.4. Archives: Cap Before Extracting and During File Writes

Supporting ZIP or tar brings design risks including expansion ratios, huge entry counts, `../` paths, absolute paths, symlinks, duplicate names, nested archives, and file permission metadata.

Ensure every entry after normalization **remains inside the allowed temp directory**, creates or follows no out-of-scope links, and overwrites no critical assets; enforce quotas on **total size, total entries, depth, and time**. Reject invalid input before irreversible side effects. If business needs do not require archives, removing archive upload support is far simpler.

### 9.5. Regex and "Homegrown Parsers"

Code using regexes to "parse" complex formats frequently misses escaping, encodings, nesting, or ordering variants. Certain regex patterns can also burn excessive CPU on crafted inputs (**Regular Expression Denial of Service — ReDoS**).

Prefer maintained parser libraries and schema validators over chaining unvetted regexes. Where regexes remain needed, cap input length, choose patterns free of dangerous backtracking or engines with predictable execution time, and test boundary inputs.

## 10. Isolating Parsers and Limiting Impact When Parsers Fail

Narrowing formats reduces exposure, yet **is insufficient if remaining parsers get exploited**. Defense in depth limits blast radius:

| Measure | Impact Reduced | Limitation to Remember |
| --- | --- | --- |
| Run parser in dedicated process/worker | Shields web server from crashes and memory bugs | Insufficient if worker shares the same data rights or resources as main service |
| Least-privilege OS identity & rights | Shrinks files, network, and APIs open to abuse | Read-all rights remain dangerous for sensitive data |
| Isolated temp workspace | Prevents overwriting critical files or hitting other tenants' data | Requires quotas and proper symlink/path handling |
| Restricted or zero network access | Blocks calling internal services and external endpoints | Side channels via queues, logs, or output may remain |
| CPU, memory, time, and process quotas | Curbs broad resource exhaustion | Thresholds must not exceed system capacity |
| Quarantine & serve only normalized outputs | Avoids serving unverified content directly | Conversion step still needs defense; outputs still need access control |
| Event logging, alerts, kill/restart | Detects and recovers from repeated decoder failures | Monitoring does not prevent an already-occurred leak |

Processing paths need **idempotency and cleanup**: a poisoned file must not cause infinite retry loops, multiply copies, or litter temp files after failure. For async jobs, retries must honor attempt limits, time bounds, and resource caps, routing permanently failed tasks to a dead-letter/failed state for investigation.

### Fail-Secure Principle at Data Output Points

If a parser cannot verify content, **never fall back to rendering it as HTML, skipping malware scans, or serving raw bytes publicly**. Keep data in `REJECTED` or `PENDING_REVIEW` per workflow; return a clear error code to users while logging sanitized technical details internally.

When a parser crashes, restarting the worker aids operations, yet must never silently mark the file successful or trigger downstream tasks built on unverified results.

## 11. Architecture Example: Simplifying an HR Import Feature

### Context

An HR admin app supports employee imports via CSV, XLSX, XML, and ZIP archives holding multiple files. Imports run under a service account able to create employees across multiple departments. When users upload a file, the API saves it and a worker sniffs the format, converts rows to employee records, and writes straight to the database.

Risks to evaluate:

- **Too many parsers:** Each format brings separate libraries and rules; ZIP and XLSX carry compressed archive layers.
- **Format sniffing:** A file named `employees.csv` can hold another format, causing the worker to pick an unintended parser.
- **No total quotas:** Decompression or deep nesting can exhaust CPU/memory.
- **Broad worker rights:** Parser or logic bugs can affect employees in unrelated departments.
- **Writing before full validation:** The first 100 rows commit before row 101 fails, leaving partial state.
- **Divergent schema handling:** CSV and XLSX parsers may coerce IDs, dates, or empty cells differently.

### Surface Reduction Plan

Here, business owners confirm **only fixed-template UTF-8 CSV imports are required**. New API:

1. Declare only `text/csv` with defined encoding, quoting, and line-ending rules; retire XML, XLSX, and ZIP after a migration schedule for legacy users.
2. Cap bytes, rows, columns, per-field lengths, and processing time. Use **one chosen, consistently configured CSV parser**—never try alternate parsers on error.
3. Require exact header schema, e.g., `employeeId,fullName,departmentCode`; validate every row for structure, allowed value sets, and business semantics. Never coerce IDs to numbers or strip leading zeros.
4. Stage data in a **staging area**, checking the full batch, duplicates, and importer permissions before committing.
5. Run the worker under a dedicated identity allowed to create employees **only within the verified organization/department scope**; never use DB superuser.
6. Return row-level rejection reports sufficient for users to fix errors, omitting stack traces or others' data. Never silently "skip bad rows" if policy demands all-or-nothing batch consistency.
7. Commit only after all required checks pass within an appropriate transaction/recovery mechanism; log actor, record count, and outcome.

```mermaid
flowchart LR
    U["Data importer"] --> A["API: UTF-8 CSV, byte cap"]
    A --> Q["Quarantine store"]
    Q --> P["Single CSV parser + schema + quota"]
    P --> V["Staging and full-batch checks"]
    V --> Z{"Authorized and valid?"}
    Z -->|"Yes"| C["Commit within tenant scope"]
    Z -->|"No"| R["Return error, write no data"]
```

### Before-and-After Decision Matrix

| Aspect | Before | After | Residual Risk |
| --- | --- | --- | --- |
| Formats | CSV, XLSX, XML, ZIP; auto-detected | UTF-8 CSV per published contract | CSV parser can still have bugs; keep updated and tested |
| Parsers | Multiple libraries and converters | Single parse path with shared schema | Edge-case CSV quoting/line endings need testing |
| Quotas | Checked only declared file size | Caps on read bytes, rows, columns, field lengths, and time | Concurrent floods still require quotas/rate limits |
| Writes | Inserted row-by-row while parsing | Controlled staging, validation, commit | Transaction/recovery failures need design |
| Worker rights | Could write org-wide | Scoped to verified tenant/department | If tenant provenance is spoofed, multiple layers fail together |
| Error handling | Tried another parser or skipped rows | Policy-based rejection with clear error feedback | Need user support for valid data formatting |

**Usability trade-off:** Dropping XLSX requires some users to export CSV first. This is a real operational cost; measure affected users, provide CSV templates, line-numbered error messages, and conversion guides. If XLSX truly remains essential, maintaining **one isolated conversion service** may be wiser than letting every backend service parse workbooks directly.

## 12. Security Requirements and Acceptance Criteria

"Reduce parsers" decisions must translate into testable conditions:

| ID | Security Requirement | Acceptance Evidence |
| --- | --- | --- |
| ASR-01 | Endpoint accepts only published media types; never falls back to alternate parsers on error | Out-of-list files/formats rejected; zero records or files published |
| ASR-02 | Every input has byte, depth, element count, and time bounds proportional to business needs | Fault tests exceeding each cap stop promptly without overloading workers |
| ASR-03 | Post-parse data passes schema and semantic checks before sensitive actions | Unknown fields, wrong types, non-existent dates, duplicates handled per contract |
| ASR-04 | Components share identical interpretation rules for inputs affecting authorization | Cross-layer tests on gateway/service/worker match on duplicate keys, encoding, and paths |
| ASR-05 | Parsers handling untrusted input run with least privilege and restricted environments | Attempts to access out-of-scope network/files/secrets are denied |
| ASR-06 | On parser/decoder failure, no files are published and no partial sensitive writes violate policy | Inspect DB, queue, storage, and job status after failures |
| ASR-07 | Uploaded files are verified against allowed formats and normalized when needed | Masqueraded or failed-decode files rejected; raw files never publicly reachable |
| ASR-08 | Adding a new format requires risk, privilege, resource, and test review | ADR, owner, parser limits, tests, and deprecation plan exist |

A clear requirement states **which inputs are in scope, what must be rejected, and what must never occur**. Writing "system must check files carefully" is insufficient to design or verify.

## 13. Test Matrix for Malformed Inputs and Failure Paths

Format testing must cover valid inputs, syntax errors, schema mismatches, resource impact, and **multi-component traversal**. Run in controlled test environments with test fixtures; never send resource-exhaustion payloads to production.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| P01 | Valid JSON matching schema and permissions | Action completes within authorized scope |
| P02 | Send XML/YAML to JSON-only endpoint | Rejected with no parser fallback |
| P03 | Truncated JSON or invalid UTF-8 | Rejected, no data written |
| P04 | JSON with extra fields, wrong types, or excessive nesting depth | Rejected by schema/quota |
| P05 | JSON with duplicate keys in security-sensitive fields | Follows unified policy, preferring **rejection** if contract forbids; no validator/backend mismatch |
| P06 | Content-Type header and file bytes mismatch | Picks no off-list parser; publishes no file |
| P07 | Request omits `Content-Length` while streaming beyond limit | Actual-bytes reader stops request |
| P08 | Compressed payload expands past quota | Decompression aborts safely; no memory/disk exhaustion |
| P09 | Archive contains absolute paths, symlinks, or parent traversal (`../`) | Writes nothing outside temp directory; overwrites nothing |
| P10 | Image declares small dimensions yet decodes past pixel cap | Worker aborts, builds no thumbnail |
| P11 | Document parser attempts outbound network resource fetch | Blocked by isolation policy; leaks no credentials |
| P12 | Decoder crash or job timeout | Publishes no content; cleans/manages temp files and logs event |
| P13 | CSV batch fails on the final row | Commits no partial batch violating contract; returns error with line number |
| P14 | Exported CSV opened in spreadsheet has formula-like cells | Export path tested with supported consumers; triggers no unintended effects |
| P15 | Gateway and app encounter ambiguous path/encoding | Both agree or reject; never authorize route A then invoke route B |
| P16 | Syntactically valid input from unauthorized user | Never executes; leaks no data or side effects |
| P17 | Single user floods concurrent parse jobs | Quotas/queue throttling protect CPU, RAM, and other services |
| P18 | Poisoned file retries repeatedly | Retry cap, backoff, and failed state prevent infinite loops |
| P19 | Upgraded parser version alters handling of legacy input | Compatibility and differential tests run pre-release |
| P20 | Parser finishes scan yet storage/authorization step fails | Publishes no file or data in unauthorized state |

### Business-Level Tests

```ts
// Pseudocode tests: illustrating behavior to prove.
test("no fallback to another parser when JSON input is invalid", async () => {
  const request = fixtures.request({
    contentType: "application/json",
    body: "<report><name>A</name></report>"
  });
  const result = await api.createReport(request);

  expect(result.status).not.toBe(201);
  expect(await reports.countNew()).toBe(0);
  expect(parsers.xml.callCount()).toBe(0);
});

test("do not publish image when decoder fails", async () => {
  imageDecoder.stubFailure("DECODE_FAILED");
  const upload = await fixtures.uploadCandidate("avatar.png");

  const result = await worker.process(upload.id);

  expect(result.kind).toBe("rejected");
  expect(await publishedImages.exists(upload.id)).toBe(false);
});

test("invalid import batch creates no partial records", async () => {
  const input = fixtures.csvWithInvalidLastRow();
  const before = await employees.countForTenant("A");

  const result = await importer.process({
    tenantId: "A",
    csv: input
  });

  expect(result.kind).toBe("validation_error");
  expect(await employees.countForTenant("A")).toBe(before);
});
```

For resource-exhaustion tests, measure **bytes read, peak memory, CPU, temp file count, elapsed time, and queued jobs**. A test returning `400` after the worker already consumed all memory does not prove resource limits work effectively.

### Fuzzing, Property-Based, and Regression Testing

**Fuzzing** feeds varied mutated inputs to parsers in controlled sandboxes to catch crashes, hangs, and interpretation mismatches. **Property-based tests** verify invariants like "no off-schema input creates a record" or "parse failures yield zero side effects." Across multi-parser boundaries, run **differential tests** comparing how gateway, validator, and service treat identical inputs, especially rejected cases.

Failures found become **regression tests** for new parser versions or configs; whenever a parser updates, rerun the test corpus and verify enforced bounds. Fuzzing never replaces dropping unneeded formats or restricting process privileges.

## 14. Managing Format and Parser Library Lifecycles

Attack surface reduction must be maintained as the system evolves:

- **Maintain an allowed-formats list:** Which endpoint accepts which format, version, who owns it, and when support ends.
- **Limit dependencies:** Prefer maintained libraries with pinned versions that do not drag in unused converters. Track direct **and transitive** parser libraries.
- **Treat format changes as security changes:** Adding YAML, SVG, ZIP, or new conversion modes can open file reads, network calls, and code execution paths; never treat it as a minor UI tweak.
- **Disable unused capabilities:** Decoders, plugins, fallback parsers, and old import APIs must actually be stripped or disabled post-sunset.
- **Assign failure-path ownership:** Know who receives alerts when parsers crash, quotas trip, output sizes spike, or quarantine files pile up.
- **Ship with verification:** Regression suites, scoped fuzzing, parser differential tests, memory/CPU caps, and job state recovery checks.

### Signals for Measuring Effectiveness

| Signal | Interpretation |
| --- | --- |
| Untrusted formats accepted per endpoint | Are parse branches growing or contracts tightening? |
| Parsers/converters on real execution paths | Were unnecessary dependencies actually stripped? |
| Request rejection rate for off-list formats | Are legacy clients or probing traffic active? |
| Peak time and memory per parse task | Do caps hold on boundary inputs? |
| Parse worker crashes/timeouts | Is a parser or input format causing recurring failures? |
| Quarantined file count and dwell time | Is the error path creating risky backlogs? |
| Retired formats and removed legacy paths | Did the attack surface actually shrink, or just hide in UI? |

**Never equate a single metric with absolute security.** Fewer libraries signal reduced complexity, yet one remaining decoder can still be exploited if privileges and resources go unconstrained.

## 15. Recording Decisions via Architecture Decision Records (ADRs)

An illustrative ADR for the avatar feature:

> **Context:** Avatar upload currently accepts JPEG, PNG, SVG, GIF, and PDF; downstream uses multiple parsers and converters while the product renders only static images.
>
> **Decision:** Accept PNG/JPEG only. API caps input size; a dedicated worker decodes within quotas and outputs a normalized image. Raw uploads are never served directly.
>
> **Security Requirements:** Reject unsupported formats, schema mismatches, or over-limit inputs; decoder failures emit no image; parser holds zero access to customer data outside the task.
>
> **Trade-offs:** Users with SVG/GIF must convert beforehand; publish guidance and a deprecation deadline for old formats.
>
> **Alternatives:** Keep all formats and layer more filters; or isolate a dedicated multi-format conversion service. The first keeps a larger attack surface; the second fits better if multi-format support is genuinely mandatory.
>
> **Verification:** Test valid formats, spoofed formats, decoder crashes, excessive pixel counts, absence of active output content, storage access paths, and retry behavior.
>
> **Residual Risk:** Bugs in PNG/JPEG decoders or image encoders can still occur; maintain library updates, worker privilege caps, and monitoring.
>
> **Revisit Trigger:** When product needs genuinely demand another format or the decoder/processing architecture changes.

An ADR records **why a format was dropped** instead of silently tweaking an extension filter in config. That prevents future teams from reopening old paths unaware of the security rationale.

## 16. Hands-On Exercise

**Context:** An admin portal lets staff import partner data. The system accepts JSON, YAML, XML, XLSX, and ZIP files containing those formats. The API sniffs format from content; if parsing fails, it tries another parser. The worker has cross-tenant read access for "fast processing"; when a file errors at row 500, the first 499 rows have already committed to the database.

**Tasks:**

1. Identify at least **four trust boundaries** and **five parser/decoder points** in the flow from client to database.
2. Select which formats truly need to stay for business needs; explain how to reduce parser count and constrain remaining features.
3. Propose appropriate **resource caps** for requests, compressed archives (if kept), record counts, nesting depth, time, and concurrent jobs.
4. Write **three testable security requirements** covering supported formats, tenant scope protection, and data state on parse failure.
5. Design the new pipeline from intake → format verification → parse → full-batch validation → authorization → commit; indicate which steps run in a low-privilege worker.
6. List at least **six test cases**, including one wrong format with matching extension, one parser differential case, one quota breach, one missing permission, and one end-of-batch error.
7. Propose how to migrate users currently sending XLSX/YAML to the new format without abruptly disrupting valid work.
8. Name one **residual risk** remaining after format reduction and defense-in-depth mitigations for it.

**Evaluation Hints:** If customers only need tabular data, standardize on UTF-8 CSV or fixed-schema JSON rather than five formats for the same three columns. Reject off-contract formats, never auto-fallback, bound actual bytes/depth/rows, validate full batches before committing, and isolate worker privileges by tenant. Where XLSX is essential, consider a dedicated conversion service instead of giving every service workbook parsers. Verify that on errors, **zero bad records commit and zero unverified files are published**.

## 17. Checklist When Reviewing Parser and Format Designs

1. **Is this format truly required?** Can it be dropped or replaced by a simpler format while meeting business needs?
2. **Who controls source data?** Is persisted input still treated as untrusted when workers re-read it?
3. **Which parsers/decoders run on real paths?** Are there transitive parsers via libraries, converters, or plugins?
4. **Are auto-detection or fallback modes enabled?** Is invalid data rejected instead of trying another format?
5. **Are contracts for encoding, charset, duplicate keys, canonicalization, and schema versions** defined and consistent across layers?
6. **Do raw and decoded quotas** cover bytes, depth, entry count, pixel count, time, memory, CPU, and concurrency?
7. **What privileges does the parser hold?** Can it read secrets, call network services, write outside temp areas, modify data, or run admin actions?
8. **Are schema and semantic checks enforced post-parse?** Could clients inject self-asserted role/tenant fields to alter authorization?
9. **What happens on parse errors or timeouts?** Are there side effects in DBs, queues, object storage, or export endpoints?
10. **How is output consumed?** Could it be reinterpreted as HTML, CSV formulas, paths, scripts, or executables?
11. **Were cross-component tests run?** Do gateway, API, worker, and export tools agree on sensitive input interpretation?
12. **How are formats maintained?** Do owners, library update policies, regression tests, sunset plans, and ADRs exist?

## Key Takeaways

**Reducing complex parsers and formats** is a direct way to **shrink the attack surface before a system enters production**. Choose **the fewest formats that satisfy business needs**, enable only needed features, enforce a unified parsing contract, bound resources before and during decoding, validate schemas and semantics, run parsers with **least privilege**, and **never proceed with sensitive actions when checks fail**. Prove via tests that when formats mismatch, parsers crash, or interpretations diverge, the system **never escalates privileges, leaks data, causes unintended side effects, or exhausts resources beyond designed limits**.
