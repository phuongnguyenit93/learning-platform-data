# Document processing

Applications frequently receive and process documents for previewing, searching, data extraction, thumbnailing, format conversion, digital signing, or storage. A PDF, Word, Excel, PowerPoint, image, or document package can contain complex structures, embedded data, external links, macros, fonts, metadata, and compressed content. Whenever a service opens or converts a file, it processes externally generated data using highly complex libraries.

**Document processing** is the sequence of activities to receive, validate, parse, extract, convert, render, store, or publish document content. Its attack surface includes upload endpoints, format identifiers, parsers, renderers, OCR engines, converters, dependent libraries, background processes, temporary file storage, data repositories, and generated outputs.

Documents must be treated as untrusted data even when submitted by logged-in users, internal employees, or partners. Valid accounts can be compromised, and documents can be created by third-party software or carry deeply embedded malicious content. A buggy parser can lead to unauthorized file reads/writes, code execution, internal network access, data leakage, or resource exhaustion.

## 1. Why does document processing create an attack surface?

A document processing service typically interprets complex formats and interacts with many components:

- Parsers reading PDF, Office, XML, JSON, image, or specialized structures.
- Decompression libraries reading containers like ZIP, TAR, or OOXML packages.
- Renderers drawing pages, fonts, vectors, charts, and images.
- OCR engines recognizing text from pixels.
- Converters transforming documents between formats.
- Macro engines or script runtimes that may execute active content if enabled.
- Antivirus, sandboxes, or Content Disarm and Reconstruction (CDR) inspecting and creating safe copies.
- Storage, caches, databases, and search systems storing contents or extracted results.
- Workers and queues processing asynchronous tasks.

Each component expands the scope of data a process can read, write, execute, or send over the network. If all processing runs inside one broadly privileged process, a single parser flaw can impact the entire application.

### 1.1. Security objectives

When designing a document processing pipeline, protect:

- **Confidentiality:** documents, extracted content, and metadata are accessible only to authorized users.
- **Integrity:** parsers, converters, and workers cannot be abused to modify documents or out-of-scope resources.
- **Availability:** files cannot exhaust CPU, memory, disk space, workers, or queues.
- **Authenticity:** the document's source, owner, status, and processing history can be determined.
- **Isolation:** a fault while processing one document does not propagate to other documents or workloads.
- **Privacy:** metadata, embedded content, and temporary copies do not expose data beyond intended purpose.

## 2. Document processing lifecycle

A typical pipeline may include the following stages:

~~~mermaid
flowchart LR
  source["User / partner / integration"] --> receive["Receive and stage"]
  receive --> identify["Identify format and validate"]
  identify --> quarantine["Quarantine / policy checks"]
  quarantine --> parse["Isolated parser"]
  parse --> extract["Extract / OCR / convert"]
  extract --> inspect["Inspect and sanitize output"]
  inspect --> store["Store approved result"]
  store --> publish["Preview / download / search"]
  quarantine --> reject["Reject / retain evidence"]
  parse --> reject
  inspect --> reject
~~~

Each step needs a state, owner, resource limits, and error handling. Files should not pass straight from upload to public storage or preview merely because the request was authenticated.

### 2.1. Common entry points

| Entry Point | Examples | Risks to Consider |
|---|---|---|
| Web upload | Users submit PDFs or images | Spoofed formats, large payloads, parser exploits |
| API upload | Integrated clients send documents | Client authentication, quotas, retries, and replay |
| Email ingestion | Mailboxes receiving attachments | Untrusted sources, nested archives, phishing |
| Object storage events | Newly created files trigger workers | Forged events, duplicate processing, and bucket permissions |
| Shared folders | Files from users or partners | Directory permissions, symlinks, or concurrent modifications |
| Batch imports | Periodically ingested data packages | Archive bombs, file counts, and parser diversity |
| Admin console | Staff upload documents for processing | High privileges and multi-tenant data |
| Third-party APIs | Documents fetched from providers | Content and endpoints outside system control |

### 2.2. Defining document states

A document may transition through states such as:

- `Received`: data received.
- `Quarantined`: held in an isolated zone.
- `Validating`: checking format and policy.
- `Processing`: running parsing, OCR, or conversion.
- `Review required`: awaiting authorized human review.
- `Approved`: results permitted for use.
- `Rejected`: fails policy checks.
- `Failed`: technical processing failure.
- `Expired` or `deleted`: retention expired or deleted.

States must be managed server-side. Clients must never set a document to `Approved` or bypass check stages. Every sensitive state transition requires an actor, timestamp, and reason.

## 3. Receiving files and verifying formats

Client-sent filenames, extensions, and `Content-Type` headers are insufficient to determine real content. A file may carry a `.pdf` extension while containing different data, or have a hybrid structure interpreted differently by identifiers and parsers.

### 3.1. Checking multiple signals

Combine:

- Extensions permitted by business logic.
- Client-declared MIME type as a reference signal.
- Magic bytes or file signatures.
- Internal structure per format specification.
- Parsing results from an appropriate library.
- Policies on supported versions, features, and subtypes.

No single signature check proves a file is safe. Signatures can be forged, formats can hold nested structures, and parsers can still contain bugs. Reject unnecessary formats rather than trying to support every file type.

### 3.2. Format allowlist

Clearly define:

- Which formats are accepted.
- Which versions or features are supported.
- Whether macros, scripts, embedded objects, or external links are allowed.
- Maximum sizes and maximum page/object counts.
- Whether OCR, rendering, or conversion is required.
- Which formats require a separate review workflow.

For example, an invoice intake feature may only need PDFs and raster images. Do not enable macro-enabled Office documents, SVG, HTML, or generic archives unless business needs demand them.

### 3.3. Filenames and upload metadata

Submitter-provided filenames are untrusted metadata. Ensure you:

- Generate a separate internal storage key; never use the original name directly as a path.
- Limit display name length and allowed characters.
- Normalize Unicode consistently.
- Block control characters and platform-reserved names.
- Handle duplicate names and overwrite permissions.
- Store the original name separately from the storage location.
- Never pass filenames directly into shell commands or templates.

### 3.4. Size checks before and during processing

Upload size limits at the gateway are not enough. A small compressed file can unpack into huge data; an image with few bytes can declare massive pixel dimensions; a PDF can hold thousands of pages or complex vector objects.

Bound all of the following:

- Request size and actual file size.
- Decompressed size.
- Page, sheet, slide, frame, or entry count.
- Embedded object count and nesting depth.
- Total pixels, image width, and height.
- CPU time, memory, and execution duration.
- Concurrent tasks and queue depth.

## 4. Parsers and processing libraries

Parsers turn bytes into structures the application can consume. They are critical in the attack surface because they process data that may be intentionally crafted to trigger flaws.

### 4.1. Parser risks

Bug classes can include:

- Buffer overflows, use-after-free, or memory management errors.
- Integer overflows or miscalculated sizes.
- Out-of-bounds reads or mishandled nested structures.
- Infinite recursion or CPU exhaustion.
- Discrepancies in parsing between two libraries.
- Unsafe handling of metadata, fonts, or embedded objects.
- Bugs in native libraries invoked via high-level language wrappers.
- Differences between validating parsers and downstream consuming parsers.

Do not assume popular or widely used parsers are inherently safe. Track versions, advisories, CVEs, patches, and library configurations.

### 4.2. Reducing parser count

Each additional format brings new parsers, dependencies, and testing surface. Ensure you:

- Support only formats with clear business requirements.
- Use a single maintained parser per purpose where appropriate.
- Avoid silently falling back to another parser upon parse failure.
- Avoid unsupported parsers.
- Remove unused libraries or features.
- Track transitive dependencies and native components.

### 4.3. Versions and updates

The inventory must record library names, versions, handled formats, owners, package sources, and update timestamps. Maintain a workflow to evaluate security advisories, upgrade, test compatibility, and deploy patches.

When a critical parser vulnerability arises, identify affected services, workers, and document types; consider isolating the feature or pausing risky formats while upgrading.

## 5. Isolating parsers and converters

Do not process untrusted documents inside the main web process if parsers may suffer native bugs or require resource access. Offloading to dedicated workers or services limits impact.

### 5.1. Sandboxing principles

A parser sandbox should:

- Run under an unprivileged user.
- Have a minimal filesystem view, reading only input and writing output only to a per-job directory.
- Avoid mounting configuration directories, secrets, or other tenants' data.
- Restrict network egress; disallow Internet access by default.
- Limit CPU, memory, process count, file descriptors, and temporary disk space.
- Enforce hard timeouts and child process termination mechanisms.
- Run inside containers or sandboxes aligned with risk level.
- Use minimal, updated images/runtimes.
- Clean up temporary areas upon completion, even when workers fail.

Containers are not automatically secure sandboxes. Evaluate Linux capabilities, namespaces, seccomp, AppArmor/SELinux, mounts, kernel sharing, and container runtime access.

### 5.2. Separating privileges by stage

Separate roles:

- Ingestion service receives files and writes to quarantine.
- Scanners/validators read files only and produce check results.
- Parser workers read only the job's input and write dedicated output.
- Approval service decides which results are published.
- Storage service controls moving documents to the approved zone.

Document processing workers do not need full production database read rights, IAM modification privileges, cloud metadata access, or arbitrary Internet fetching.

### 5.3. Network limits and SSRF

Some formats or converters support external references, linked images, remote templates, fonts, or URLs. If a parser fetches resources automatically, a document can force the worker to access internal endpoints or cloud metadata.

Measures:

- Disable remote resource fetching if unneeded.
- Block parser worker network egress by default.
- If fetching is required, use a separate fetch service with host and scheme allowlists.
- Block loopback, link-local, private addresses, and metadata endpoints per policy.
- Verify DNS resolution and redirects at every step.
- Cap fetch size, duration, and request count.
- Deny parsers access to broadly privileged credentials or proxies.

Do not rely solely on initial URL checks because DNS rebinding, redirects, or target resolution changes can alter destinations after validation.

## 6. Office formats and macros

Modern Office formats are typically ZIP packages containing XML, media, component relationships, and metadata. Documents may carry macros, embedded objects, external links, templates, or other behavior-triggering content.

### 6.1. OOXML and package structure

Formats like DOCX, XLSX, and PPTX typically contain numerous entries. The pipeline must inspect:

- Entry listings and entry names.
- Paths inside the archive and path traversal risk.
- Decompressed sizes and compression ratios.
- Entry count and structural depth.
- Component relationships and external relationships.
- Actual content types of each part.
- Embedded data and OLE objects.

Do not extract Office packages into shared or broadly writable directories. Apply the same containment and quota controls as other archives.

### 6.2. Macros and active content

Macros can automatically execute actions in some Office applications. If business functions do not need macros, reject or strip macros in safe processed copies. If original documents must be kept, store them in quarantine with restricted access and never open them automatically in macro-enabled applications.

Do not rely on file extensions to conclude a file lacks macros. Inspect structure and content types per format specification.

### 6.3. External links and embedded objects

Documents can reference external workbooks, templates, images, or content. Automatic link updating can cause data leaks or SSRF if processed automatically.

Disable automatic external link updates, disallow loading embedded objects from external sources without policy, and handle embedded objects inside sandboxes.

## 7. PDFs and action-triggering content

PDFs can contain JavaScript, actions, launch actions, embedded files, forms, links, annotations, fonts, and complex compressed structures. Not all PDFs are simple static documents.

### 7.1. Features to evaluate

- JavaScript and automatic actions.
- Launch actions or links to external applications.
- Embedded files and portfolios.
- External references, URLs, and form submissions.
- Annotations and rich media.
- Fonts, image streams, and object streams.
- Digital signatures and certificates.
- Form fields containing sensitive data.

If only previews are needed, render safe outputs inside a sandbox and disable unnecessary interactive behaviors. Never open untrusted PDFs with staff desktop viewers as an automated check step.

### 7.2. Preserving signatures and integrity

Conversion, flattening, or CDR can invalidate digital signatures or alter content. If document authenticity matters, store an immutable original, compute hashes, record the intake source, and clearly distinguish originals from processed copies.

Never claim that an original's signature remains valid on a converted copy. Validate signatures through a dedicated workflow and clearly communicate status to users.

## 8. XML, HTML, SVG, and text-based formats

Text-based formats can still trigger complex parsers, resolvers, or renderers.

### 8.1. XML and external entities

XML parsers must be configured to disable DTDs and external entities when business needs do not require them. Otherwise, documents can cause parsers to read local files or access network resources via external entities.

Ensure:

- External general entities and parameter entities are disabled.
- External DTD loading is disabled.
- Entity expansion and nesting depth are bounded.
- Input size and parse duration are limited.
- Default resolvers with network or filesystem access are not used.

### 8.2. HTML and SVG

HTML or SVG can contain scripts, event handlers, external references, and embedded content. If previews render in a browser on the same origin as the application, content can lead to XSS or user session data access.

Measures:

- Render on a dedicated origin without application session cookies.
- Use sandboxed iframes and appropriate CSP.
- Sanitize HTML using an allowlist when displaying content.
- Disallow scripts or external resources unless necessary.
- Control MIME types and `Content-Disposition`.
- Avoid inline rendering of unsupported formats.

### 8.3. Markdown and rich text

Markdown can contain raw HTML, links, image references, and embedded syntax depending on the renderer. Use safely configured renderers, sanitize output HTML, and validate URL schemes. Never assume Markdown is plain text.

## 9. Images, video, and OCR

Images and videos are also structured documents. Decoders can suffer memory bugs or mishandle metadata, color profiles, frames, and codecs.

### 9.1. Images

Verify:

- Actual format and decoder used.
- Width, height, and total pixel count.
- Frame or layer count.
- EXIF metadata, ICC profiles, and embedded thumbnails.
- Orientation data and chunk structures.
- Decompressed size.

A small compressed image can require vast memory once decoded. Upload byte limits do not replace pixel and memory limits.

### 9.2. Video and audio

Video/audio can contain multiple streams, codecs, subtitles, chapters, metadata, and thumbnails. Converters often invoke multiple native binaries or libraries.

Limit duration, size, resolution, stream count, supported codecs, and conversion time. Disable unnecessary network protocols in media frameworks; never let converters open arbitrary URLs from metadata or requests.

### 9.3. OCR

OCR engines take images or rendered pages and produce text. OCR output remains untrusted data: it can contain command-like strings, URLs, personal information, or payloads causing downstream errors.

Never pass OCR text directly into SQL, shells, templates, or search queries without proper validation and encoding. Tag the data source as OCR so downstream consumers understand its trust level and potential inaccuracies.

## 10. Archive bombs and resource exhaustion

Documents can consume resources far beyond their upload size. Common patterns:

- **Decompression bomb:** small compressed data expanding massively.
- Files with excessive entry or object counts.
- Deep recursion or nested references.
- PDFs with many pages, fonts, or complex vectors.
- Images with extreme pixel dimensions.
- Media with abnormal durations or stream counts.
- Long-running OCR or conversion jobs.
- Concurrent requests exhausting workers and queues.

### 10.1. Resource budgets

Set per-job limits:

| Resource | Control |
|---|---|
| Input bytes | Maximum file size |
| Expanded bytes | Total decompressed data |
| Entry/object count | Maximum number of components |
| Nesting depth | Archive or object depth |
| Pages/frames/sheets | Page, frame, or sheet count |
| Pixel/dimensions | Total pixels and image dimensions |
| CPU time | CPU time limit |
| Wall-clock time | Overall job timeout |
| Memory | RAM limits and OOM handling |
| Disk | Temporary and output quotas |
| Concurrency | Worker and concurrent job counts |
| Queue age | Maximum queue wait time |

### 10.2. Handling limit breaches

When limits are exceeded, workers must stop safely, release resources, delete or quarantine temporary data, and record clear statuses. Do not automatically raise quotas or retry infinitely. Retries suit well-defined transient errors; parser errors or over-limit inputs typically warrant rejection or review.

## 11. Antivirus, sandboxes, and Content Disarm and Reconstruction

Malware inspection tools and CDR reduce risk, but do not replace parser isolation or validation.

### 11.1. Antivirus scanning

Antivirus compares content against signatures and heuristics. A `clean` result does not prove a file is harmless; new samples, unrecognized payloads, or bugs inside the scanner itself may exist.

Ensure:

- Engines and signatures are kept current.
- Scanners are verified to handle the given format and size.
- Timeouts, unavailability, and scan errors are handled per policy.
- Files are not published before passing mandatory checks.
- Engine version, signature version, and scan outcomes are recorded.

### 11.2. Sandbox detonation

Sandboxes can open documents in isolated environments to observe behavior. Limit networks, filesystems, clipboards, shared folders, and secret access. Sandbox verdicts may also miss behaviors, especially when payloads delay execution or detect virtual environments.

### 11.3. Content Disarm and Reconstruction

CDR creates a new copy by extracting permitted content and reconstructing the document, typically removing macros, scripts, embedded objects, or active elements.

Ensure:

- Stripped features are clearly identified.
- Outputs are checked by an independent parser or policy.
- Originals remain in quarantine if investigation is needed.
- Reconstructed versions are labeled and not claimed identical to originals.
- Business stakeholders accept potential loss of signatures, forms, or formatting.

## 12. Metadata and embedded data

Metadata can expose information not visible on rendered pages:

- Author names, usernames, or organizations.
- Internal directory paths.
- Machine names, software, and versions.
- Edit histories or comments.
- GPS and device data in photos.
- Template, project, or source system names.
- Hidden sheets, hidden slides, or masked content.
- Attachments and embedded objects.

If documents are shared externally, determine what metadata may be released. Metadata can be stripped in published copies, balancing legal, audit, and original-integrity requirements.

Do not silently strip metadata if it constitutes evidence needing preservation. Store originals with restricted access and create separate release copies per policy.

## 13. Storage, temporary files, and tenant separation

### 13.1. Quarantine and approved zones

Separate zones:

- `Quarantine`: newly received, unapproved files.
- `Processing`: temporary job data.
- `Approved`: documents or results permitted for use.
- `Rejected`: rejected files or files needing investigation.
- `Archive`: originals kept per retention policy.

Read/write permissions must be separated. Public downloads or previews must never read directly from quarantine.

### 13.2. Temporary files

Parsers and converters can create temporary files. Ensure:

- Each job uses a dedicated directory.
- Random names are generated and clients cannot choose paths.
- Access permissions and capacity are restricted.
- Temporary files are not placed in web roots or executable directories.
- Cleanup runs on success, failure, timeout, and worker crash.
- One job cannot read another job's temporary files.
- Orphaned files are monitored and safely cleaned up.

### 13.3. Tenant isolation

Every document must be bound to a tenant, owner, and policy. Check permissions on upload, processing, search, and result retrieval. Never rely solely on client-sent object keys or folder names.

Cache keys, temporary paths, queue messages, and search indexes must carry tenant context. Workers must verify which tenant a job belongs to and hold access only to that tenant's documents.

### 13.4. Storage and encryption

Apply appropriate encryption at rest and in transit. Scope bucket/container permissions by service role, restrict public access, enable versioning or immutability when needed, and manage keys per policy. Do not grant parser workers permission to list or download entire buckets when they need only a single job object.

## 14. Output, previews, and conversion results

Outputs from document processing must also be treated as controlled data. Extracted content can contain HTML, URLs, spreadsheet formulas, or control strings.

### 14.1. Safe previewing

- Render documents in a dedicated origin or sandboxed viewer.
- Never use high-privilege main-application cookies or sessions inside the viewer.
- Use accurate `Content-Type` and appropriate `Content-Disposition`.
- Avoid unnecessary MIME sniffing.
- Apply CSP and sandboxing for browser content.
- Disallow scripts, plugins, or external resources unless needed.
- Verify permissions before issuing time-limited download URLs.

### 14.2. HTML and XSS

If extracting text or HTML from documents for display, context-encode or allowlist-sanitize it. Never interpolate document content into admin pages or templates unescaped. A file marked `clean` by a scanner can still hold HTML dangerous to a viewer.

### 14.3. Spreadsheet formula injection

When exporting extracted data to CSV or spreadsheets, strings starting with certain characters can be interpreted as formulas by spreadsheet software. Sanitize untrusted data fields per export policy, especially when recipients open files in spreadsheet tools.

### 14.4. Outputs and provenance

Record:

- Original file ID and hash.
- Parser/converter versions.
- Processing configuration and policy version.
- Processing timestamp and worker identity.
- Output hash and format.
- Scan, CDR, or manual review steps.
- Signature or integrity status if applicable.

Provenance helps investigate and reproduce results. Never use converted outputs as replacements for originals when evidence preservation is required.

## 15. Access control and identities

Document processing typically spans multiple service identities:

- Ingestion service has write access to quarantine.
- Scanner has read access to input and write access to scan results.
- Parser worker has read access to one job and write access to its dedicated output.
- Approval service has permission to transition states.
- Download service has read access to approved objects subject to authorization.
- Admin tools have permission to view status and handle exceptions.

Each identity requires least privilege, short-lived credentials where appropriate, and a clear owner. Never use one service account with read/write access across all storage and databases for every stage.

Sensitive actions such as downloading restricted documents, downloading unprocessed originals, changing states, or deleting evidence must be audited and may require step-up authentication.

## 16. Document processing inventory

An inventory reveals which document types are accepted, which libraries process them, where data goes, and who is accountable.

### 16.1. Recommended fields

| Field | Purpose |
|---|---|
| Processing flow ID | Pipeline identifier |
| Entry point | API, email, object event, batch, or admin |
| Accepted formats | Permitted formats and features |
| File limits | Bytes, pages, pixels, entries, and duration |
| Parser/converter | Name, version, and dependencies |
| Execution identity | Service account or workload identity |
| Isolation profile | Container, sandbox, network, and filesystem policy |
| Storage zones | Quarantine, temp, approved, and rejected |
| Data classification | Content sensitivity level |
| External references | URLs, fonts, templates, or fetchable resources |
| Security checks | Signature, scan, CDR, validation, and review |
| Output handling | Preview, download, search, and export |
| Tenant controls | Separation rules and authorization |
| Logging | Events, retention, and redacted fields |
| Owner | Accountable team |
| Last review | Verification date and evidence |

### 16.2. Abbreviated inventory example

| Flow | Format | Parser/Worker | Boundary | Controls |
|---|---|---|---|---|
| Invoice upload | PDF | Sandboxed PDF parser | Quarantine to approved | Scan, page limit, network off |
| Contract preview | PDF/DOCX | Converter worker | Tenant-scoped storage | Isolated viewer, no macros |
| Image OCR | PNG/JPEG | Image decoder and OCR | Per-job temp | Pixel limit, CPU/RAM quota |
| Spreadsheet import | XLSX | OOXML parser | Import staging | Archive limits, formula neutralization |
| Email attachment | PDF/DOCX/ZIP | Ingestion worker | Mail gateway to quarantine | Source validation, archive policy |

### 16.3. Tracking dependencies

Record parser packages, binary converters, OCR models, antivirus engines, font packages, codecs, and container images. Include transitive dependencies, versions, publishing sources, and support status.

## 17. Testing document processing

Testing must verify both functionality and security boundaries. Use test documents created for testing within approved environments and scopes.

### 17.1. Test matrix

| Item | Scenario | Expected Result |
|---|---|---|
| Format validation | Extension, MIME, and magic bytes mismatch | Rejected or quarantined |
| Parser robustness | Corrupted file or invalid structure | Worker fails gracefully |
| Archive | Deeply nested entries or out-of-target paths | Rejected; nothing written outside target |
| Decompression | Expanded data exceeds quota | Job halted and resources freed |
| PDF active content | Scripts or embedded files | Not auto-executed; handled per policy |
| Office macros | Document contains macros | Rejected or stripped per policy |
| External references | Document references external URLs | Not fetched unless permitted |
| XML parser | DTD or external entities | Disabled per policy |
| Image dimensions | Image exceeds pixel limits | Rejected before or during decode |
| Resource limits | CPU, RAM, disk, or timeout exceeded | Worker throttled and halted safely |
| Isolation | Parser attempts to read secrets or other tenants' data | Blocked |
| Network | Parser attempts Internet or metadata endpoint access | Blocked per egress policy |
| Temp cleanup | Job fails or worker crashes | Temporary files cleaned per workflow |
| Tenant isolation | User downloads another tenant's output | Denied |
| Preview | HTML/SVG with active content | Does not execute in application origin |
| Output | Extracted content contains formulas or HTML | Safely handled prior to release |
| Provenance | Conversion succeeds | Records hash, version, and processing record |
| Dependencies | Parser has new patches | Evaluation and update workflow exists |

### 17.2. Sandbox testing

In test environments, verify parser workers:

- Cannot read unrelated secrets or configs.
- Cannot access other jobs' data.
- Cannot write outside assigned output directories.
- Cannot open unauthorized network connections.
- Are terminated upon exceeding CPU, memory, or timeout limits.
- Leave no temporary files behind upon completion or failure.

### 17.3. Testing parser differentials

If a file is checked by one scanner/parser and then processed by another converter, evaluate interpretation differences. Cases where one parser accepts and another interprets differently can bypass checks. Minimize parser counts, maintain consistent configurations, and test mixed-format files.

## 18. Monitoring and incident response

### 18.1. Events to log

- File ID, tenant, and actor.
- Intake source and timestamp.
- Detected format and validation outcome.
- Parser/converter version and worker identity.
- Scan, CDR, or review outcomes.
- CPU time, memory, storage size, and page/entry count.
- Job state, errors, and rejection reasons.
- Original and output hashes.
- Download, share, or deletion actions.

Do not log full document contents, tokens, or sensitive data unnecessarily. Logs require restricted access and appropriate retention.

### 18.2. Anomaly indicators

- One user submitting many unsupported formats.
- Sudden spikes in parser crashes or timeouts.
- Workers exceeding baseline CPU/RAM/disk usage.
- Parsers making outbound network connections outside design.
- A service identity accessing multiple tenants or objects outside its job.
- Rejected files appearing in the approved zone.
- Unusual increases in archive entries or embedded objects.
- An outdated parser version continuing to process documents after an advisory.
- Temporary files or outputs appearing outside job directories.

### 18.3. When parser exploitation is suspected

1. Isolate affected workers or image/parser versions.
2. Pause affected formats or features if needed.
3. Preserve logs, job metadata, hashes, and originals in a restricted zone.
4. Identify which documents passed through the parser and during what timeframe.
5. Audit worker filesystem permissions, network egress, secrets, and workload identities.
6. Search for indicators of out-of-scope file reads/writes, network connections, or data access.
7. Revoke potentially exposed credentials and isolate linked workloads.
8. Update parsers, converters, or images from verified sources.
9. Re-run security tests before resuming processing.
10. Determine whether published outputs require revocation or regeneration.
11. Update inventory, findings, and preventive controls.

Do not immediately delete originals or logs during an active investigation. Preserve evidence per internal procedure with restricted access.

## 19. Common mistakes

- **Trusting client-sent extensions or MIME:** fails to verify actual format.
- **Assuming antivirus `clean` equals safe:** scanners miss payloads and do not replace sandboxing.
- **Parsing inside the web process:** buggy parsers can compromise or crash the main app.
- **Running converters with broad privileges:** workers can read secrets, other tenants' data, or overwrite system files.
- **Granting parsers Internet access:** external references can cause SSRF or data exfiltration.
- **Leaving decompressed data unbounded:** archive bombs exhaust resources.
- **Enabling macros or scripts automatically:** documents can trigger unexpected execution.
- **Ignoring metadata and hidden content:** sensitive data still leaks on release.
- **Sharing temporary directories:** jobs can read or overwrite another job's files.
- **Publishing outputs prior to verification:** active or malformed content reaches users.
- **Omitting provenance:** cannot trace which parser and configuration created an output.
- **Failing to update parsers:** outdated libraries continue handling untrusted documents.

## 20. Design and operations checklist

Before deploying document processing to production, verify:

- [ ] Entry points, submitters, and owners for each document flow inventoried.
- [ ] Only necessary formats and features accepted.
- [ ] Extension, MIME, signature, and actual structure verified.
- [ ] Original names separated from internal storage keys.
- [ ] New files isolated before processing or publication.
- [ ] Parsers/converters run in isolated workers with no excess privileges.
- [ ] Network egress blocked or restricted by allowlist.
- [ ] Clear policies exist for macros, scripts, external links, and embedded objects.
- [ ] XML parsers do not fetch external entities unnecessarily.
- [ ] Quotas enforced on archives, pages, pixels, frames, objects, and nesting.
- [ ] CPU, RAM, disk, timeouts, concurrency, and queues bounded.
- [ ] Temporary files separated per job and cleaned up on errors.
- [ ] Tenant authorization checked at every stage.
- [ ] Previews and outputs sanitized or isolated by format.
- [ ] Metadata and hidden content handled per data policy.
- [ ] Originals, outputs, and provenance managed separately.
- [ ] Parsers, converters, and scanners have version inventories and update schedules.
- [ ] Logs avoid storing unnecessary contents or secrets.
- [ ] Tested for parsers, sandboxing, SSRF, resource exhaustion, and tenant isolation.
- [ ] Incident response procedures exist for parser or worker compromise.

## 21. Practical example: processing PDF invoices

Suppose an application lets customers upload PDF invoices so the system can extract invoice numbers, issue dates, and totals.

### 21.1. Processing flow

1. The API authenticates the user and checks permission to create invoice records.
2. The ingestion service validates request size and creates a random file ID and storage key.
3. The file is written to a tenant-isolated quarantine area.
4. A validator checks signature, PDF structure, page count, and size.
5. Antivirus scanning and policy checks run; errors or timeouts are not treated as clean.
6. The parser worker runs inside a sandbox with no network egress and read access only to the job's file.
7. The worker renders pages within pixel limits, then OCR extracts text.
8. OCR output is validated against schema and tagged as automatically extracted data.
9. Business validation checks invoice number, date, and total formats; uncertain cases route to manual review.
10. Results and the PDF are stored under tenant permissions; the original retains its hash.
11. Previews use an isolated viewer and short-lived download URLs.
12. Processing records log parser version, policy version, hash, and check outcomes.

### 21.2. Boundaries and permissions

- Ingestion service writes only to quarantine.
- Parser worker reads only the job input and writes dedicated output.
- OCR worker cannot access the production database.
- Only the approval service can transition state to `approved`.
- Download service verifies user, tenant, and invoice permissions.
- Admins can view processing status; accessing originals requires separate privileges and auditing.

### 21.3. Testing

- Spoofed or malformed PDFs must be rejected/quarantined.
- PDFs exceeding page or render-size quotas must halt safely.
- Workers cannot reach metadata endpoints or other tenants' documents.
- OCR output containing HTML or control strings must not execute when displayed.
- A Tenant A user cannot download Tenant B's invoices.
- Parser crashes must not disrupt the upload API.
- Temporary files are cleaned up after timeouts and worker restarts.
- Originals and outputs maintain distinct hashes, versions, and states.

This example shows that document processing is a pipeline spanning many trust boundaries. Protecting each step limits the impact if a file or parser is compromised.

## 22. Self-check

1. Why must documents from logged-in users still be treated as untrusted data?
2. Why are extensions and MIME types insufficient for identifying file formats?
3. What privileges and resources must a parser sandbox restrict?
4. What risks can external references in PDF, Office, or SVG introduce?
5. Why must both decompressed sizes and pixel dimensions be bounded?
6. How do antivirus, sandboxes, and CDR differ in role?
7. Why must originals, converted copies, and provenance be managed separately?
8. How do you ensure parser workers cannot access another tenant's data?

Document processing expands the attack surface across parsers, converters, OCR, archives, embedded content, and output publication steps. A secure design restricts formats, isolates newly received files, runs parsers with least privilege, blocks unnecessary network access, sets resource quotas, protects storage, and inspects outputs prior to release. Inventories, provenance, dependency updates, and monitoring sustain control as formats, libraries, and flows evolve.
