# File parser dependency

## Learning objectives

After this lesson, you will be able to:

- Explain why file parsing libraries and their dependencies form a critical part of the attack surface.
- Inventory direct parsers, transitive parsers, and conversion tools invoked in file-processing flows.
- Recognize risks from memory corruption, parser confusion, archive traversal, decompression bombs, XXE, SSRF, and denial of service.
- Design file intake pipelines with format allowlists, content verification, sandboxing, and resource limits.
- Manage dependency versions, lockfiles, SBOMs, provenance, and advisories.
- Prioritize library updates based on exposure, exploitability, and runtime privileges.
- Test parsers using boundary inputs, corpora, fuzzing, and regression tests within safe scope.
- Monitor anomaly signals and respond when parsers or dependencies are exploited.

## 1. What is a file parser dependency?

Applications frequently need to read, inspect, extract, render, or convert files. To do so, they rely on parsers and supporting libraries: image decoders, PDF readers, archive extractors, Office document parsers, media codecs, XML/JSON/YAML parsers, font renderers, OCR engines, or format conversion tools.

**File parser dependencies** are the libraries, packages, runtime components, and external programs an application depends on to parse or process file contents. They may be invoked directly in code or pulled in through frameworks and other dependencies.

A single uploaded file can pass through multiple sequential parsers. For example, an application receives a ZIP file, extracts it with an archive library, reads a CSV with a spreadsheet parser, and converts the data to PDF with a renderer. Each step can introduce distinct vulnerabilities, configurations, permissions, and resource limits.

Parsers typically process complex structured data controlled by the sender. A bug in a parser can lead to crashes, out-of-bounds reads/writes, code execution inside the process, out-of-scope file access, or resource exhaustion. Transitive dependencies can also introduce vulnerabilities even if the application never calls that library's API directly.

### 1.1. Why are parsers an attack surface?

Parsers often have to process:

- Headers, metadata, index tables, and nested structures.
- Sizes, offsets, lengths, and pointers in binary formats.
- Compression, decompression, and archive entries.
- Fonts, embedded images, scripts, macros, or linked objects.
- XML entities, external references, and URLs.
- Containers, codecs, color profiles, and media structures.
- Legacy format versions or non-standard extensions.

Malicious files can be intentionally crafted to trigger poorly tested branches. Valid files can also cause overload if size or complexity exceeds operational limits.

### 1.2. Parser dependencies are more than manifest packages

The inventory must include:

- Libraries declared directly in manifests.
- Transitive dependencies pulled in by frameworks or other packages.
- Native libraries invoked via bindings or FFI.
- External executables such as converters, OCR, antivirus, or media tools.
- Parsers embedded inside browser engines, office suites, or runtimes.
- Container base images, OS packages, and shared libraries.
- Dynamically loaded plugins, codecs, extensions, and modules.
- External file-processing services called via APIs.

A dependency might not appear in the application manifest yet still exist inside the container or host through OS packages.

## 2. File processing flows and trust boundaries

A common flow:

~~~text
Client / Partner
      |
      v
Upload API / Gateway
      |
      v
Quarantine storage
      |
      v
File identification
      |
      v
Parser / Extractor / Converter
      |
      v
Validation + Malware scan
      |
      v
Accepted storage
      |
      v
Preview / Download / Business workflow
~~~

At each step, identify where data comes from, which parser handles it, which dependencies are used, what privileges the process runs under, and where data goes next.

### 2.1. Critical boundaries

1. From browser or partner into the upload endpoint.
2. From the request into temporary storage.
3. From file identification to a specific parser.
4. From primary parser to secondary parsers or converters.
5. From workers to filesystems, networks, databases, or object storage.
6. From quarantine to the accepted file zone.
7. From storage to previews, downloads, or other systems.

Do not treat files that passed upload authentication as trustworthy. Do not treat a `clean` scanner verdict as proof the parser has no vulnerabilities. Malware scanning and parser hardening solve different problems.

### 2.2. Actors and file sources

| Source | Examples | Risks to Consider |
|---|---|---|
| Users | Avatars, PDFs, documents | Active content, malformed structures, oversized files |
| Partners | Reports, data exchanges | Differing format versions, compromised sources |
| Staff | Internal documents, imports | Compromised accounts, accidental errors |
| Automated systems | Email attachments, import jobs | Heterogeneous sources, retries, and batch processing |
| Repositories | Backups, object storage, shared folders | Legacy files, outdated dependencies, broad write rights |
| External services | OCR, conversion APIs | Provider trust, data residency, and error handling |

### 2.3. Assets to protect

- Original data and extracted data.
- Hosts, containers, workers, and filesystems.
- Credentials, tokens, private keys, and service accounts.
- Object storage, databases, queues, and caches.
- Availability of parser services and dependent systems.
- Integrity of files, metadata, and analysis results.
- Dependency manifests, lockfiles, artifacts, and build pipelines.
- Logs, SBOMs, advisories, and investigative evidence.

## 3. Inventorying parser dependencies

You cannot manage risk without knowing which parsers actually run in production.

### 3.1. Inventory by function

List by task category:

| Function | Example Dependency | Details to Record |
|---|---|---|
| Image decoding | Image library, native codec | Supported formats, version, native dependencies |
| PDF parsing/rendering | PDF parser or renderer | JavaScript/action handling, embedded files, font parsers |
| Archive extraction | ZIP/TAR/GZIP library | Path handling, symlinks, entry count, decompressed size |
| Office documents | OOXML/ODF parser | Macros, embedded objects, external relationships |
| XML parsing | XML parser and schema engine | DTD/entities, external resources, limits |
| Media processing | FFmpeg or codecs | Codecs, demuxers, protocols, build options |
| OCR | OCR engine and language data | Image decoders, model/data version, resource usage |
| Font rendering | Font parser/rasterizer | Font formats, memory safety, sandboxing |
| Conversion | CLI converter or service | Executables, arguments, plugins, filesystem/network access |

The table is illustrative. Real inventories must record exact packages and versions, not just function names.

### 3.2. Direct and transitive dependencies

- **Direct dependency:** explicitly declared or invoked by the application.
- **Transitive dependency:** pulled in by another dependency.
- **Native/system dependency:** OS package or shared library loaded by the runtime.
- **Optional dependency:** used only when a specific feature or format is enabled.
- **Dynamic dependency:** plugins, codecs, or modules loaded at runtime.

A vulnerability in a transitive dependency can still impact the application if the code path is reachable. Conversely, a package present in the image yet never loaded or outside processing paths should be evaluated by actual reachability.

### 3.3. Minimum inventory fields

For each parser dependency, record:

- Package name and ecosystem.
- Running version.
- Direct/transitive/native/dynamic classification.
- File types and endpoints capable of triggering it.
- Services, containers, or workers using it.
- Technical owner and repository.
- Package source and artifact provenance.
- Relevant advisories/CVEs.
- Parser configuration and limits.
- Filesystem, network, and secret privileges.
- Patched version or mitigation plan.

### 3.4. Identifying reachable code paths

Do not rely solely on whether a package appears in an SBOM. Determine:

- Is the parser imported or loaded in production?
- Which endpoints invoke the parser?
- Which users can submit files to those endpoints?
- Do feature flags or tenant settings control parser selection?
- Are secondary parsers invoked during conversion?
- Can dependencies be triggered by disguised file types or nested objects?

Reachability information aids prioritization, yet should not justify ignoring a critical dependency unless non-reachability is thoroughly proven.

## 4. Common parser vulnerability classes

| Class | Cause | Potential Impact |
|---|---|---|
| Memory corruption | Incorrect length, offset, bounds, or lifetime | Crash, memory disclosure, code execution |
| Integer overflow | Sizes or offset calculations wrapping limits | Misallocation, out-of-bounds read/write |
| Use-after-free | Accessing freed objects | Crash or conditional code execution |
| Buffer overflow | Writing past buffer boundaries | Crash or code execution |
| Parser confusion | Ambiguous structures or inconsistent handling | Bypassing checks, misinterpretation |
| Path traversal | Archive entries carrying paths outside target dir | Overwriting or creating files out of scope |
| Decompression bomb | Abnormal compression ratio or entry count | CPU, memory, and disk exhaustion |
| XXE / external reference | Parser fetching external entities or resources | File read or SSRF |
| SSRF via converter | Parser/renderer fetching URLs inside documents | Internal service access |
| Logic flaw | Misinterpreted states, permissions, or metadata | Policy bypass or data exposure |
| Denial of service | Deep recursion, excessive objects, or expensive processing | Service unavailability |

Not every parser bug leads to RCE. Impact depends on bug class, process privileges, sandboxing, build flags, runtime, and exploitation path. Assess using advisories and specific deployment conditions.

## 5. Parser chains and composite formats

A single file can trigger multiple parsers. For instance, an Office file holds embedded images, fonts, XML, a ZIP container, and external relationships. A PDF can hold fonts, images, embedded files, and actions. A video holds containers, codecs, subtitles, and metadata.

### 5.1. Nested parsers

Diagram the parser chain:

~~~text
Uploaded document
       |
       v
Container / archive parser
       |
       +----> XML parser
       |
       +----> Image decoder
       |
       +----> Font parser
       |
       +----> Embedded media parser
       |
       v
Document renderer
       |
       v
PDF / preview output
~~~

Every secondary parser requires its own inventory entry, version, owner, and resource limits. Indirectly invoked dependencies still belong to the attack surface.

### 5.2. Different parsers can interpret files differently

File extensions, MIME types, and file signatures do not always agree. A file can contain multiple formats or anomalous structures interpreted differently across parsers.

- Never select a parser solely from the client-sent extension.
- Identify formats via reliable detection libraries and structural validation.
- Reject or route conflicting format signals for review.
- Prevent gateways and backends from selecting different parsers.
- Limit parser fallbacks; never iterate through numerous parsers until one accepts the input.

### 5.3. Polyglot files

Polyglot files can be interpreted as multiple formats depending on parser or context. One parser recognizing a format does not prove the file is harmless.

If business logic does not need multi-format files, reject ambiguous inputs. If needed, define the primary parser, handling of trailing/extra data, and file-serving rules.

## 6. Archive extraction and path handling

Archive parsers typically hold privileges to write multiple files to the filesystem. Flawed path handling can write files outside the target directory.

### 6.1. Path traversal in archives

Archive entries can carry absolute paths, `..` segments, cross-platform separators, or symlinks. Never concatenate entry names directly onto destination paths.

Controls:

- Extract into a dedicated temporary directory outside the web root.
- Normalize paths for the target platform.
- Verify canonical destinations remain beneath the extraction root.
- Reject absolute paths, traversal segments, and invalid paths.
- Handle symlinks/hard links per policy; normally reject if unneeded.
- Prevent overwriting system files or existing files outside policy.
- Publish results only after validation completes.

### 6.2. Archive limits

Bound:

- Total entry count.
- Per-entry size.
- Total decompressed size.
- Compression ratio.
- Nested archive depth.
- Name and path lengths.
- Symlink count and entry types.
- Extraction time and disk capacity.

Do not check only compressed size. A tiny archive can expand into vast data.

### 6.3. Handling mid-stream failures

If extraction fails, clean up the temporary directory safely and retain required logs. Never leave partial files in accepted zones or serve them as valid outputs.

## 7. XML, PDF, Office, and media parsers

### 7.1. XML parsers

If DTDs or external entities are unneeded, disable them. Restrict parser access to filesystems and networks; cap size, node count, depth, and entity expansion. Schema validation does not replace source verification and authorization.

### 7.2. PDF parsers and renderers

PDFs can carry JavaScript, actions, embedded files, links, forms, fonts, and images. Depending on functionality, decide whether to support these features.

- Enable only required features.
- Keep parsers and renderers updated.
- Render inside sandboxes with restricted filesystem and network access.
- Cap page count, object count, fonts, image dimensions, and duration.
- Never open untrusted PDFs directly on privileged analyst machines.
- Inspect links and embedded files before offering previews or downloads.

### 7.3. Office document parsers

Modern Office formats are typically ZIP containers holding XML and related resources. Control the archive parser, XML parser, and components handling embedded objects alike.

- Define policies for macros and active content.
- Restrict external relationships and remote templates.
- Inspect embedded objects as needed.
- Cap sheet, slide, object, and size limits.
- Run updated converters inside isolated environments.

### 7.4. Image and font parsers

Image decoders and font rasterizers process complex binary structures. Limit width, height, pixel count, frame count, metadata, and memory. For untrusted fonts, render inside isolated processes and avoid loading fonts directly into high-privilege processes.

### 7.5. Media parsers and codecs

Media tools may support numerous demuxers, codecs, and protocols. Enable only required formats, update builds, disable unneeded protocols, and limit duration, resolution, frame rate, stream count, and output size. Never let media metadata dictate URLs or file paths accessed by the process.

## 8. Parser isolation and runtime privileges

Treat parsers as components that may be compromised when processing untrusted data.

### 8.1. Least privilege

Parser processes should have only:

- Read access to input files in the quarantine zone.
- Write access to a dedicated temporary output directory.
- Required access to storage or queues.
- No host administrative privileges.
- No read access to unneeded secrets, credentials, or configs.
- No access to unneeded sockets or metadata endpoints.

Use dedicated service accounts for parser workers and separate permissions across upload services, scanners, converters, and publishers.

### 8.2. Sandboxes/containers

Consider dedicated processes/containers/VMs depending on risk. Configure:

- Read-only filesystems outside temporary workspaces.
- Non-privileged containers.
- Dropping unnecessary capabilities.
- Seccomp/AppArmor/SELinux or equivalents where supported.
- Network egress blocked by default.
- CPU, memory, process count, and disk quotas.
- Timeouts and worker kill mechanisms.
- No mounting of Docker sockets, host paths, or unneeded secrets.

Containers reduce blast radius but are not absolute boundaries. Kernels, runtimes, and host configs still require protection.

### 8.3. Egress restrictions

Parsers and converters rarely need Internet access. Block networking by default; if resources must be fetched, allow only specific proxies/hosts. This mitigates SSRF and prevents compromised parsers from calling out.

### 8.4. Do not execute files to analyze them

Avoid opening untrusted files with desktop apps or running macros/scripts to "inspect content." Use headless parsers, sandboxes, or approved analysis services. Analysts should inspect rendered previews inside isolated environments.

## 9. Dependency supply chain and provenance

Risk is not confined to parser code. Packages can be substituted, artifacts tampered with, or dependencies pulled from untrusted sources.

### 9.1. Package sources

- Use organization-approved registries/repositories.
- Restrict unknown package sources.
- Control namespaces and package names to mitigate dependency confusion.
- Never download arbitrary parser binaries during build or runtime.
- Verify signatures or checksums where supported by ecosystems.
- Record source, version, and retrieval timestamp of artifacts.

### 9.2. Lockfiles and version pinning

Lockfiles enable reproducible dependency trees and curb unexpected drift. Pinning does not mean keeping outdated versions indefinitely.

- Commit lockfiles per project convention.
- Review diffs whenever dependency trees change.
- Audit transitive dependencies as well.
- Use intentional version ranges.
- Maintain update and rollback workflows.
- Avoid mutable tags or unidentified artifacts in production.

### 9.3. SBOM

A Software Bill of Materials (SBOM) lists software components and dependencies inside an artifact or system. SBOMs help identify affected parsers when new advisories emerge.

Generate SBOMs for managed builds/deployments and bind them to artifact versions. Verify coverage of native libraries, OS packages, and external binaries; an incomplete SBOM cannot prove a system is unaffected.

### 9.4. Provenance and build integrity

Record which source, pipeline, and dependencies produced each artifact. Protect CI/CD systems, runners, signing keys, and artifact repositories. For parser binaries or native libraries, verify build provenance and signatures per organizational policy.

Never treat checksums downloaded from the same unverified source as independent proof of integrity.

## 10. Vulnerability management for parser dependencies

When CVEs or advisories emerge, determine affected versions, exploitation conditions, and system exposure.

### 10.1. Information sources

Monitor:

- Vendor security advisories.
- CVEs and relevant vulnerability databases.
- Package ecosystem advisories.
- OS/vendor bulletins.
- Container image scans and dependency scanners.
- End-of-life and unsupported version notices.
- Parser and converter release notes.

Do not rely solely on CVSS scores. Consider exploitability, accepted file formats, endpoint exposure, parser reachability, and runtime privileges.

### 10.2. Remediation prioritization

Assess based on:

1. Is an affected version running in production?
2. Is the parser loaded with an active call path?
3. Can external users or partners supply triggering files?
4. Is there a public exploit or evidence of active exploitation?
5. What impact can occur given the process's privileges?
6. Are sandboxing, egress restrictions, and resource limits in place?
7. Is a vendor-confirmed patch or mitigation available?

An externally exposed parser accepting files directly with an RCE flaw takes higher priority than an unloaded library in production, yet full verification remains necessary.

### 10.3. Reachability is not an automatic exemption

Dependency scanners flag vulnerabilities without knowing whether code paths are invoked. Reachability analysis helps prioritize, yet claiming "not reachable" requires proof across builds, runtimes, plugins, and enabled features. Dynamic loading or secondary parsers can render static reachability incomplete.

### 10.4. Mitigations when immediate patching is unavailable

- Disable affected formats or features.
- Reject file types capable of triggering the flaw.
- Move processing into tighter sandboxes.
- Reduce filesystem and network permissions.
- Add resource caps.
- Block risky endpoints or file sources.
- Track advisories and schedule emergency updates.

Mitigations must have an owner, expiration, and removal criteria. Never treat temporary workarounds as permanent substitutes for patches.

## 11. Patching, upgrades, and compatibility

### 11.1. Update workflow

1. Identify affected parsers, versions, and dependency trees.
2. Read advisories/release notes and fixed versions.
3. Check breaking changes, native ABIs, and runtime compatibility.
4. Update dependencies and lockfiles in a reviewed branch.
5. Run unit, integration, parser regression, and security tests.
6. Build new artifacts and generate SBOMs.
7. Deploy via controlled rollout.
8. Monitor crashes, parse failures, latency, and output correctness.
9. Verify older versions are retired from production or covered by approved exceptions.

### 11.2. Do not update only direct packages

A parser may depend on native libraries or OS packages. Upgrading a wrapper package while retaining an old binary may leave the vulnerability intact.

Inspect the full dependency tree, container image, shared libraries, system packages, and runtime-invoked executables.

### 11.3. End-of-life

Unsupported parsers no longer receive security patches. Plan replacements or isolation; record owner, end-of-support date, and mitigations. Never keep running EOL versions merely because no advisory is currently visible.

## 12. Testing parsers and dependencies

### 12.1. Unit and regression tests

Maintain test suites for:

- Valid files across every supported format.
- Files with malformed headers or structures.
- Missing, duplicate, or conflicting metadata.
- Boundary sizes and depths.
- Archives with abnormal paths.
- Parser timeout or out-of-memory handling.
- Polyglot files or format mismatches.
- Error paths and cleanup.
- New dependency versions against expected outputs.

Store regression corpora securely with clear provenance and zero unauthorized customer data.

### 12.2. Fuzz testing

Fuzzing uncovers parser flaws by mutating inputs and watching for crashes, hangs, or abnormal behavior.

- Fuzz inside isolated environments.
- Use format-appropriate seed corpora.
- Enforce CPU, memory, and time caps.
- Collect crash artifacts and stack traces in controlled environments.
- Scrub sensitive data from corpora.
- Convert reproducible crashes into regression tests.
- Never fuzz third-party services or production outside approved scope.

### 12.3. Differential testing

When multiple parsers handle the same format, compare outputs to uncover parser differentials. Differences may be spec-compliant yet create bypasses if one layer checks the file and another consumes it.

### 12.4. Dependency testing

Verify:

- Actual runtime-loaded versions.
- Linked native libraries.
- Compile/build flags.
- Enabled plugins and codecs.
- Sandbox and runtime permissions.
- Remediated advisories.
- SBOM accuracy against deployed artifacts.

## 13. Logging, monitoring, and incident response

### 13.1. Events to log

- File ID and hash/checksum.
- Detected format and selected parser.
- Parser/dependency version and worker image.
- Start/end timestamps and processing outcome.
- Size, page/entry/frame count at an appropriate level.
- Resource usage, timeouts, and parser error codes.
- Upload source, principal, tenant, and correlation ID.
- Scanner verdict and quarantine/accepted state.
- Dependency advisories, patches, and rollout status.

Never log full file contents or sensitive data. File hashes support correlation, though consider guessability for common files.

### 13.2. Alert indicators

- Sudden spikes in parser crashes or restarts.
- Unusual CPU, memory, or disk spikes when handling a format.
- Files sharing a hash submitted repeatedly with minor variations.
- High volumes of files rejected by parsers or scanners.
- Parsers attempting out-of-policy file path opens or network connections.
- Production dependency versions diverging from approved SBOMs.
- New packages or binaries appearing out of process.
- Critical advisories affecting exposed parsers.
- Sharp queue backlog or dead-letter growth tied to a file type.

### 13.3. Parser incident response

1. Identify affected parsers, versions, endpoints, formats, and workers.
2. Quarantine suspect files or jobs; preserve hashes, logs, and metadata.
3. Pause or restrict affected parsers/features if required.
4. Audit accessible processes, filesystems, networks, credentials, and secrets.
5. Identify all files processed by the vulnerable version.
6. Revoke credentials if unauthorized access is indicated.
7. Patch dependencies or deploy vendor-confirmed mitigations.
8. Rebuild images, generate fresh SBOMs, and deploy verified builds.
9. Inspect output data, written files, and potential lateral spread to other services.
10. Verify old parsers are retired and update the inventory.

If memory corruption leading to code execution is suspected, treat the worker as a potentially compromised workload rather than merely a bad file error.

## 14. Example: processing uploaded PDFs and images

A platform accepts PDFs and images from users to build previews. The pipeline uses file identification, antivirus, a PDF renderer, and an image decoder.

### 14.1. Inventory

| Component | Role | Controls |
|---|---|---|
| Upload API | Receives files | Authentication, quotas, and body limits |
| File identifier | Detects format | Ignores client extension/MIME claims |
| Antivirus | Scans content | Signature updates and distinct error states |
| PDF parser/renderer | Generates previews | Version tracking, sandbox, page/time caps |
| Image decoder | Resizes/converts images | Pixel/frame caps, memory, and timeouts |
| Object storage | Stores originals and previews | Private buckets, separated permissions |
| Preview service | Serves processed content | Authorization and safe content headers |

### 14.2. Processing flow

1. API authenticates user and checks upload permissions.
2. File is saved to quarantine under a server-generated ID.
3. File identifier determines format and rejects conflicting files.
4. Scanner runs per policy; errors/timeouts are not treated as clean.
5. PDF or image workers run in isolated containers with no egress and no secrets.
6. Workers enforce page, pixel, memory, CPU, time, and output limits.
7. Outputs are validated, linked to originals, and moved to accepted storage.
8. Preview API enforces permissions before returning content.
9. Logs record parser version, file hash, verdict, and outcome.

### 14.3. Handling a critical advisory

If the PDF renderer suffers a vulnerability affecting the running version:

- Identify affected worker images and files routed through the renderer.
- Temporarily disable PDF previews or accept only other formats if needed.
- Apply validated sandbox/egress mitigations.
- Update the renderer alongside native dependencies.
- Rebuild containers and generate fresh SBOMs.
- Run regression corpora and deploy with controlled rollouts.
- Verify legacy workers are drained from production.

### 14.4. Expected outcome

Unverified files cannot be accessed from the accepted zone. Parsers lack administrative privileges or unnecessary secrets. Dependency vulnerabilities trace directly back to endpoints, file formats, worker images, and exact running versions.

## 15. Common mistakes

- **Checking only direct dependencies:** misses native and transitive dependencies.
- **Trusting extensions or MIME types:** selects the wrong parser or ignores actual format.
- **Treating antivirus as parser hardening:** scanners do not fix memory safety or parser logic bugs.
- **Updating only wrapper packages:** vulnerable native libraries or OS packages persist.
- **Using lockfiles without updating:** reproduces an outdated dependency tree.
- **Lacking SBOMs:** slows impact analysis when advisories drop.
- **Looking only at CVSS:** misses parsers with exposed paths or active exploits.
- **Trusting internal files:** data in queues, caches, or storage may still originate from users.
- **Running parsers with high privileges:** parser bugs reach secrets and broad resources.
- **Giving parsers Internet access:** increases SSRF and data exfiltration risk.
- **Leaving decompression unbounded:** small archives exhaust disk or memory.
- **Omitting secondary parsers from inventory:** PDFs/Office/media can invoke multiple dependencies.
- **Skipping post-upgrade tests:** parser updates can alter outputs or introduce regressions.
- **Infinitely retrying failing files:** a single file causes queue backlogs and rising costs.
- **Ignoring runtime versions:** manifests may diverge from binaries actually loaded.

## 16. File parser dependency review checklist

- [ ] All parsers, converters, codecs, and native libraries inventoried.
- [ ] Direct, transitive, OS, dynamic, and optional dependencies recorded.
- [ ] Each dependency lists owner, version, source, and consuming service.
- [ ] Endpoints and file formats capable of invoking each parser identified.
- [ ] Parser chains and secondary dependencies mapped.
- [ ] File types verified by content; extensions/MIME not trusted alone.
- [ ] Unnecessary formats rejected.
- [ ] Archive paths, symlinks, entry counts, and decompressed sizes bounded.
- [ ] XML external entities and remote resources disabled or controlled.
- [ ] PDF, Office, image, font, and media features restricted to needs.
- [ ] Parsers run under dedicated identities with least privilege.
- [ ] Sandboxes/containers enforce appropriate filesystem, network, and resource caps.
- [ ] Secrets and credentials excluded from parser mounts unless required.
- [ ] Lockfiles and package sources managed; artifacts carry provenance.
- [ ] SBOMs include parsers and critical native/system dependencies.
- [ ] Advisories tracked and prioritized by exposure, reachability, and impact.
- [ ] Workflows exist for patching, upgrading, rollback, and EOL handling.
- [ ] Regression tests and fuzzing run in isolated environments.
- [ ] Logs capture parser version, file hash, verdict, and outcome without sensitive content.
- [ ] Alerts configured for crashes, resource spikes, abnormal egress, and dependency drift.
- [ ] Procedures exist to isolate files/workers and respond to parser exploitation.

## Conclusion

File parser dependencies form part of the attack surface because applications hand complex structured data to libraries and processing tools. Risks stem from direct parsers, transitive dependencies, native libraries, converters, or secondary parsers along the chain. Secure management requires runtime-accurate inventories, format and parser-chain controls, resource caps, least-privilege sandboxing, SBOM/provenance tracking, and advisory-driven patching workflows. When every parser is mapped to endpoints, file formats, owners, and running versions, organizations assess exposure accurately and limit blast radius when dependency flaws emerge.
