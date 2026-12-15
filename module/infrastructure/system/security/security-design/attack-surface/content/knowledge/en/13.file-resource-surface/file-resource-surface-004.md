# Image processing

Image processing is part of the file and resource attack surface because applications frequently receive images from users, partners, or automated systems and then parse, decode, convert, generate thumbnails, extract metadata, and redistribute them. A file named `.jpg` or declaring a MIME type of `image/png` can still contain malformed data, mixed content, or structures that cause image processing libraries to consume abnormal resources or fail.

The risk does not stop at upload. Files can pass through CDNs, object storage, background processing queues, codec libraries, OCR services, thumbnail generators, moderation systems, search indexes, and browsers. Each step may parse or transform the file in its own way. An image accepted at the gateway can still crash a worker during decoding; a generated thumbnail can still leak private metadata; an SVG or polyglot file can be served in a way that causes browsers to interpret active content.

Secure design requires controlling the entire lifecycle: defining supported formats, validating actual content, bounding size and complexity, processing in isolated environments, stripping unnecessary metadata, storing and serving from the proper origin, updating libraries, and monitoring activity. This lesson guides you through inventorying image processing pipelines, analyzing trust boundaries, and building scoped tests.

## 1. Image processing in the file attack surface

An image pipeline can receive files from browsers, mobile apps, APIs, import jobs, or partner systems. Upon receipt, an application may:

- Check filename, extension, MIME type, and file signature.
- Decode pixels using codec libraries.
- Read EXIF, ICC profiles, orientation, and other metadata.
- Generate thumbnails, previews, or multiple sizes.
- Convert formats, change quality, or re-compress.
- Scan for malware or classify content.
- Run OCR, face recognition, or image analysis.
- Store the original file and derivative versions.
- Serve images via application servers, object storage, or CDNs.

Each operation can invoke complex parsers. Parsers processing untrusted files may contain memory corruption, integer overflow, out-of-bounds read/write, use-after-free, or logic bugs. Additionally, files can be crafted to consume excessive CPU, memory, or decompressed storage.

Treat original files, metadata, thumbnails, OCR results, and converted versions as untrusted data until each processing step and control is verified.

## 2. Image upload and processing diagram

A reference architecture separates file ingestion from decoding and conversion:

~~~mermaid
flowchart TD
    C[Browser or API client] --> U[Upload endpoint]
    U --> V[Size and request validation]
    V --> Q[Quarantine storage]
    Q --> J[Isolated image worker]
    J --> F[Format and decoder checks]
    F --> S[Scan and metadata policy]
    S --> T[Re-encode and derivatives]
    T --> P[Approved object storage]
    P --> D[CDN or image delivery]
    J --> L[Security and processing logs]
    V --> L
    F --> L
~~~

Architectural principles:

- Newly uploaded files enter a quarantine or staging zone.
- Upload APIs do not perform complex image decoding inside request-serving processes if worker separation is possible.
- Workers accept files only from controlled queues with resource limits.
- Only processed versions meeting policy move to the distribution zone.
- Original files are retained only when there is a clear business purpose and retention policy.
- Every derivative must link to its source file, policy, and processor version.
- Never use client-supplied filenames directly as storage paths.

## 3. Inventorying supported image formats

Define a format allowlist based on product requirements. Do not try to accept every format that codec libraries can read.

Common formats:

| Format | Characteristics | Points of Attention |
|---|---|---|
| JPEG | Raster image, lossy compression | EXIF, ICC, parser complexity |
| PNG | Raster, supports alpha and metadata | Decompressed size, ancillary chunks |
| WebP | Raster, can support animation | Codec version and frame count |
| GIF | Can contain multiple frames | Frame count, total pixels, and CPU |
| AVIF / HEIF | Modern codecs, complex structure | Decoder dependencies and resource limits |
| TIFF | Can contain multiple pages or images | Size, frame/page count, codec |
| BMP | Raster with structural variants | Header validation and dimensions |
| SVG | XML-based vector; can contain active content | Scripts, external references, XML parser |

Do not enable a format just because a library supports it. Each format must be evaluated on need, library quality, patch cadence, sandboxing capability, and metadata policy. If the product does not need SVG, TIFF, or animation, excluding them from the allowlist reduces parsers and processing branches.

Specify allowed formats per endpoint. Avatars may only need JPEG, PNG, or WebP; print services may need TIFF; document systems may need to handle images embedded in PDFs in a separate pipeline.

## 4. Do not trust extensions and Content-Type

Client-declared filenames and `Content-Type` values are hints only. Senders can rename files or send MIME headers that do not match actual content.

For instance, a file named `photo.jpg` does not prove it is a valid JPEG. A request declaring `image/png` likewise does not prove the byte stream is PNG.

Multi-layer validation:

1. Is the extension in the function's allowlist?
2. Is the MIME type in the accepted list?
3. Does the file signature or magic bytes match?
4. Can the parser fully decode it according to the expected format?
5. Are structures, frames, and metadata within limits?
6. Is the processed file regenerated in the chosen output format?

File signatures are not absolute proof either. Polyglot files can simultaneously satisfy multiple interpretations. Parsers may ignore trailing data or accept malformed structures. Therefore, use appropriate decoders, inspect results, and generally re-encode into a standard raster format.

## 5. Size and pixel dimension limits

Compressed file size does not reflect the resources needed to decode. A small compressed image can decompress into a massive pixel matrix.

Enforce separate limits on:

- Maximum upload size in bytes.
- Maximum width and height.
- Maximum total pixel count.
- Maximum number of frames or pages.
- Total pixel count across all frames.
- Supported color channels and bit depths.
- Metadata and ICC profile size.
- Memory, CPU, and decoding time.
- Concurrent images processed per worker.
- Output size and derivative count.

Do not check width and height only individually; ensure multiplication for total pixel count is safe against overflow. For animated images or multi-page TIFFs, bound total work across all frames/pages rather than just the first frame.

Limits should match the use case. Avatars usually have lower thresholds than high-resolution photo storage services. Every threshold must be tested against valid real-world data to prevent false rejections.

## 6. Decompression bombs and resource consumption

A decompression bomb is a compressed file capable of generating vastly more decompressed data than its input size. For images, a small file can declare or decode into enormous pixel dimensions, many frames, or structures causing decoders to consume heavy memory and CPU.

Impacts may include:

- Workers running out of memory and being terminated by the OS.
- Long CPU saturation, causing queue backlogs to grow.
- Queues filling up with heavy tasks.
- Rapid storage growth from large derivatives.
- Upload API or background processing availability degradation.
- One file impacting other tasks if workers share resources.

Controls:

- Check dimensions and headers before deep decoding.
- Enforce pixel limits, frame limits, and page limits.
- Apply hard timeouts and CPU/memory limits.
- Cap concurrency and queue depth.
- Abort tasks when budgets are exceeded.
- Use dedicated worker pools for heavy formats or tasks.
- Prevent one file from consuming all node resources.
- Monitor rejection rates and processing durations.

Do not rely on a single library anti-decompression-bomb flag as the sole control. Enforce limits at the application, worker runtime, and operational platform layers.

## 7. Parser and codec vulnerabilities

Image decoding libraries process complex binary structures. Parser flaws can cause crashes or, in severe cases, lead to code execution inside the worker process.

Risks can appear in:

- Container or file header parsers.
- JPEG, PNG, GIF, WebP, AVIF, or TIFF codecs.
- ICC profile decoders and color management.
- EXIF/XMP/IPTC handlers.
- XML parsers when handling SVG.
- Conversion or thumbnailing tools.
- Plugins or delegates invoked by libraries.
- Native dependencies or high-level language wrappers.

Measures:

- Use maintained libraries and supported versions.
- Track security advisories and CVEs for decoders, codecs, and native dependencies.
- Test updates and deploy patches according to risk level.
- Disable unnecessary coders, delegates, or formats.
- Use minimal builds where supported by libraries.
- Run parsers in separate processes or containers.
- Do not grant workers write access to the application or access to unnecessary secrets.
- Fuzz parsers and test crashes in isolated environments.
- Maintain an inventory of library versions and enabled formats.

Even a widely used, popular library can have vulnerabilities. Manage the actual runtime versions running in production, not just the versions declared in manifests.

## 8. Sandboxing image workers

Image workers process externally controlled files and must be treated as high-risk zones. If a decoder is exploited, the worker's privileges determine the blast radius.

A proper sandbox should:

- Run under an unprivileged user.
- Avoid mounting application or host filesystems more broadly than necessary.
- Grant read access only to the input file and write access only to a dedicated temporary output directory.
- Use an ephemeral filesystem with quotas cleaned after every job.
- Have no network egress by default.
- Block access to metadata services and unnecessary control planes.
- Limit CPU, memory, process count, file descriptors, and execution time.
- Apply syscall restrictions or container isolation per platform.
- Separate image workers from workers holding secrets or deployment privileges.
- Terminate and recreate workers upon crashes or abnormal states.

Do not grant a worker permission to read all of object storage or secret managers if it only needs one input object and one output prefix. Use short-lived credentials scoped per job or workload.

## 9. SVG and active content

SVG is an XML-based vector format, unlike pure raster images. Depending on contents and how browsers embed it, SVG can contain scripts, event handlers, external references, CSS, or interactive structures.

Risks depend on how files are served and embedded:

- Opening SVGs directly on the application origin.
- Embedding SVGs via image, object, embed, or iframe tags.
- Serving SVGs with an inappropriate MIME type.
- Allowing SVGs to reference external resources.
- Converting or sanitizing SVGs with unsafe parsers.
- Displaying untrusted SVGs in administrative interfaces.

Policy:

- If the product does not need SVG, reject the format.
- If needed, use a dedicated SVG sanitizer with a narrow allowlist.
- Strip scripts, event handlers, `foreignObject`, and unnecessary external references.
- Disallow arbitrary network resource loading during processing.
- Consider rasterizing SVGs inside a sandbox to PNG or WebP.
- Serve untrusted SVG content from an isolated origin without application cookies.
- Never assume changing `Content-Type` or the file extension turns SVG into a safe image.

SVG sanitization is a specialized task. Do not use generic HTML sanitizers or custom regexes to clean SVGs.

## 10. Polyglot files and trailing data

A polyglot file can be validly interpreted in multiple formats or contain extra data appended after the main image. Different parsers may ignore or interpret that extra data differently.

Risks:

- Image files simultaneously containing content of another format.
- Trailing data preserved when the application reads only the image portion.
- Files served inline and interpreted by browsers or plugins under a different MIME type.
- Pipeline validating with one parser while CDN or consumer uses another.
- Metadata containing unexpected payloads.

Controls:

- Decode using a parser chosen via allowlist.
- Re-encode from decoded pixels into a standard output format.
- Do not preserve raw original bytes when only processed image content is needed.
- Validate outputs using the target decoder.
- Serve with accurate `Content-Type` and `nosniff`.
- Separate original files from distributed copies.
- Do not serve original files inline without clear justification and controls.

Re-encoding can eliminate unnecessary trailing data, though it is not an absolute guarantee for every pipeline. Inspect actual outputs, metadata, and delivery mechanisms.

## 11. EXIF, GPS, and privacy metadata

Images can contain EXIF, GPS coordinates, timestamps, camera models, serial numbers, software names, authors, embedded thumbnails, and other metadata. This information can reveal the photographer's location, device, or habits.

Determine which metadata serves a business purpose. For public images, GPS and unnecessary identifying metadata should usually be stripped. If orientation or color profiles must be retained for proper display, retain only essential fields or apply pixel transforms and then strip metadata.

Metadata policy should:

- List retained and stripped tags.
- Remove GPS unless clearly needed.
- Remove serial numbers, authors, and embedded thumbnails when unneeded.
- Normalize orientation by rotating pixels and dropping the old tag.
- Control ICC profiles and bound their size.
- Avoid logging raw metadata or displaying it on admin pages.
- Check original files, thumbnails, and derivatives alike.
- Notify users when products retain sensitive metadata for stated purposes.

Do not assume thumbnails lack metadata simply because the main image was re-encoded. Every derivative must be checked against the same policy.

## 12. Image re-encoding and derivative generation

Re-encoding decodes an input image and encodes it back into a system-controlled output format. This process can standardize format, dimensions, orientation, and metadata while stripping unnecessary data.

A safe pipeline may:

1. Receive the file into quarantine.
2. Validate size and supported format.
3. Decode inside a sandbox.
4. Validate dimensions, frame count, and metadata.
5. Apply orientation and color policies.
6. Resize to product-permitted dimensions.
7. Strip unnecessary metadata.
8. Encode into the selected output format.
9. Re-open the output with a decoder to verify.
10. Write output to approved storage and update state.

Do not use client-provided output filenames. Generate random object keys or use internal IDs. Maintain links to the source ID and processing version to support traceability.

If the business must retain original files, place them in a separate zone with restricted access and do not serve them directly to browsers. Processed derivatives should be the default served for display.

## 13. Animation, multi-page, and frame processing

GIF, animated WebP, multi-page TIFF, and certain other formats can contain many frames or pages. Checking only the first frame can miss processing costs or anomalous content in subsequent frames.

Limits needed:

- Maximum frame/page count.
- Total pixels across all frames.
- Total animation duration.
- Minimum and maximum frame delay.
- Memory for frame caching.
- CPU and processing time.
- Output size after conversion.
- Rules for choosing a representative thumbnail frame.

If the product does not need animation, extract only the first frame after format verification or reject animated formats. If animation is retained, bound total work and test with anomalous frames.

## 14. Color profiles and metadata parsers

ICC profiles and metadata blocks can be large or complex. Color conversion can trigger additional code paths in image processing libraries.

Ensure:

- Profile and metadata sizes are bounded.
- Profiles are processed only when business needs require it.
- Up-to-date color management libraries are used.
- Profile errors are handled under clear policies.
- Metadata parsers do not run with broad privileges.
- Unnecessary metadata is stripped from outputs.
- Malformed, oversized, and unsupported profiles are tested.
- CPU time and memory are monitored during color processing.

If exact color fidelity is not a product requirement, normalize to a chosen profile or drop profiles in a way that avoids severely degrading the experience.

## 15. Fetching images from URLs and SSRF

Some features allow users to submit image URLs, import images from websites, generate previews, or fetch avatars from providers. When the backend fetches URLs itself, that feature adds an SSRF attack surface.

Controls:

- Allow only schemes and hostnames on an allowlist.
- Parse URLs with standard libraries.
- Verify DNS and destination IP addresses before connecting.
- Block loopback, link-local, private networks, and metadata endpoints.
- Re-verify destinations after redirects and DNS resolution.
- Limit ports, redirect counts, response sizes, and timeouts.
- Use egress proxies or network policies.
- Never forward cookies, authorization headers, or internal headers.
- Validate downloaded content through the image upload pipeline like any client-submitted file.
- Never trust `Content-Type` declared by remote servers.

Fetching images from URLs still requires quarantine, decoding, dimension limits, and re-encoding. A response with an `image/jpeg` header does not guarantee the byte stream is a safe image.

## 16. Storage, delivery, and browser isolation

How images are served impacts how browsers interpret content and the severity if a file is unsafe.

Principles:

- Use object storage or a media service separated from the application filesystem.
- Generate unguessable object keys while still enforcing authorization.
- Never use client filenames as paths.
- Separate private and public media.
- Do not serve unprocessed uploads from the application origin.
- Use a separate domain or origin for untrusted content where appropriate.
- Set accurate `Content-Type` and `X-Content-Type-Options: nosniff`.
- Use `Content-Disposition: attachment` for file types requiring download.
- Configure caching according to public/private status and access permissions.
- Validate signed URLs, expiration, and object permissions.

A separate media origin must be configured not to share application cookies. Where possible, use a distinct domain from the application domain and avoid broad CORS permissions. Public URLs do not imply non-sensitive files; verify permissions before issuing URLs.

## 17. CDNs and image transformation services

CDNs or image transformation services may automatically resize, crop, convert, optimize, and cache images. This introduces a new parser boundary, not just a static delivery layer.

Verify:

- Does the CDN parse original images or only serve derivatives?
- Who can request transform URLs and which transform parameters are supported?
- Can URLs be used to fetch arbitrary sources?
- Do transforms cap width, height, quality, and format?
- Do cache keys include all parameters affecting output?
- Can caches be bloated via infinite dimensions or formats?
- Does the CDN update codecs and parsers independently of the application?
- Could private files be publicly cached or shared cross-tenant?
- When an image is deleted, how do purging and invalidation work?

Allow only transform presets or bounded ranges. Never turn an image transformation endpoint into an arbitrary URL-fetching proxy. Manage pipeline versions and verify CDN-generated outputs.

## 18. Malware scanning and content disarm

Malware scanning can serve as an additional detection layer for file uploads, especially when systems accept multi-format files or forward images to other users. However, antivirus does not replace format validation, resource limits, and decoder sandboxing.

A workflow may include:

- Checking file signatures and format allowlists.
- Scanning for malware with updated engines.
- Decoding and re-encoding in a sandbox.
- Inspecting outputs and metadata.
- Keeping files in quarantine if scanners or workers fail.
- Transitioning files to `approved` only after all mandatory steps finish.

Content Disarm and Reconstruction (CDR) can be used in some systems to regenerate content in a controlled format. For images, raster re-encoding is often a form of content reconstruction, though results and parser limits must still be verified. Never automatically accept files when scanners time out or yield no result.

## 19. Queues, retries, and error handling

Image processing typically runs asynchronously. Queues and retries can introduce additional risks if unbounded.

Ensure:

- Queue depth and job intake rates are limited.
- Retry counts and backoff are configured.
- Repeatedly failing files move to a dead-letter queue.
- Crash-inducing files are not retried infinitely.
- Worker count and per-job memory are limited.
- Derivative creation is idempotent.
- File and processing states are verified before publishing.
- Temporary files and partial outputs are cleaned up.
- Backlogs, crashes, timeouts, and rejection rates are monitored.
- Job payloads do not carry arbitrary paths or credentials.

If a worker crashes, isolate the offending job, collect required metadata, and check decoder versions. Do not re-run the same file in an infinite loop on production workers.

## 20. Library and dependency management

Image stacks typically span multiple layers: application wrappers, image processing frameworks, codecs, color libraries, XML parsers, and native runtimes. Updating a top-level package does not necessarily update every linked codec.

Maintain:

- An inventory of packages and actual versions inside the runtime image.
- SBOMs or dependency reports for workers.
- Tracking of CVEs and security advisories.
- Emergency patching workflows for critical parser vulnerabilities.
- Reproducible builds and package source controls.
- Disabling of unnecessary formats or delegates.
- Audits of library policy configurations.
- Regression tests after codec updates.
- Tracking of crash signatures and decoding failures.
- Removal of unused dependencies.

If a library builds against system codecs, identify the binary versions inside containers or hosts. Checking only application manifests can miss native components.

## 21. Logging, auditing, and monitoring

Logs must aid investigating which file was received, which parser handled it, the outcome, and how many resources were consumed. Do not log binary file contents or sensitive metadata.

Useful log fields:

| Field | Purpose |
|---|---|
| Upload ID | File identifier in the system |
| Principal / tenant | User or workload submitting the file, per policy |
| Source endpoint | File intake point |
| Declared type | Client-declared extension and MIME |
| Detected type | Parser-determined format |
| Dimensions | Width, height, frame/page count |
| Processing version | Worker and codec versions |
| Result | `Approved`, `rejected`, `quarantined`, or `failed` |
| Resource usage | Duration, CPU, memory, and output size |
| Derivative IDs | Links to thumbnails and converted copies |
| Reason code | Rejection or error reason |
| Timestamp / request ID | Event correlation |

Alerts may include:

- Spikes in files exceeding dimension or pixel limits.
- Frequent parser crashes or timeouts.
- Abnormal queue backlog growth.
- A principal uploading many failing files.
- Workers attempting unexpected network connections.
- Files with formats outside the allowlist.
- Changes to codec configurations or image policies.
- Unusually large output-to-input ratios.
- Accessing or downloading private files outside normal behavior.

Restrict log access and retain metadata according to policy. Do not log EXIF GPS or device identifiers unless needed for investigation.

## 22. Scoped image processing testing

Testing must cover upload, parsers, workers, storage, and delivery. Use team-controlled test files and staging or sandbox environments.

### 22.1. Test matrix

| Case | Check | Expected Result |
|---|---|---|
| Valid format | Upload allowlisted format | Processed per policy |
| Spoofed MIME | Extension or MIME mismatches content | Rejected or quarantined |
| Corrupted file | Malformed header or structure | Safely rejected; workers do not cascade-crash |
| Oversized file | Byte size exceeds limit | Rejected before deep decoding |
| Oversized pixels | Dimensions or total pixels exceed limit | Rejected or stopped within budget |
| Multi-frame | Frames/pages exceed limit | Rejected or handled per policy |
| Large metadata | Abnormal EXIF/ICC | Bounded and does not hang workers |
| SVG | Scripts or external references outside allowlist | Rejected, sanitized, or rasterized per policy |
| Polyglot | Mixed-format file | Not served raw; normalized output |
| URL fetch | Host or IP outside allowlist | No connection made |
| Re-encode | Re-open derivative after encoding | Valid output; metadata follows policy |
| Isolation | Worker handles malformed file | Cannot read secrets or make unauthorized network access |
| Cache | Deleting or changing image permissions | Caches and signed URLs invalidated |
| Dependency | Codec versions in runtime | Matches inventory and patch policy |

### 22.2. Code and configuration checks

- Review format allowlists and actual parsers.
- Verify byte, pixel, frame, metadata, and timeout limits.
- Inspect sandboxing, user, filesystem, network, and secret access.
- Verify SVG policies and MIME delivery.
- Verify metadata stripping and re-encoding.
- Verify queue retries, dead-letter handling, and cleanup.
- Inspect CDN transforms and cache keys.
- Verify dependency inventory and native versions.
- Check log redaction and alerts.

### 22.3. Safety boundaries

- Never use exploit files or corpora of unknown provenance on production.
- Never attempt to crash production workers.
- Never generate files consuming excessive resources on shared environments.
- Never access metadata services or internal networks when testing URL fetches.
- Never download out-of-scope content or images.
- Use test corpora in sandboxes with CPU/memory caps and no egress.
- Stop if workers show instability or out-of-scope access is detected.
- Record approved test files, hashes, request IDs, and outcomes.

## 23. Responding to malicious image files or parser compromise

When a file causes crashes, exposes a parser vulnerability, or contains unsafe content:

1. Mark the file quarantined and prevent releasing new derivatives.
2. Identify upload ID, principal, tenant, format, and processing version.
3. Isolate affected workers or worker pools.
4. Stop automatic retries for the offending file.
5. Inspect logs, crash dumps, and worker network activity.
6. Identify derivatives, caches, replicas, and distributed copies already created.
7. Revoke or invalidate access URLs if needed.
8. Update libraries or disable problematic codecs/formats.
9. Safely reprocess files in patched workers if content must be retained.
10. Delete files and derivatives per retention policy.
11. Review secrets, filesystems, and other workloads accessible to the worker.
12. Add regression tests, update the inventory, and document the incident.

If there are signs of code execution inside a worker, treat it as a workload compromise incident: preserve appropriate evidence, revoke exposed credentials, inspect egress, and review worker privileges.

## 24. Common mistakes

**Trusting extensions or MIME types.** Clients can declare incorrect values. Check signatures, actually decode, and re-encode.

**Limiting upload size only.** Small files can decompress into huge images. Limit pixels, frames, metadata, CPU, and memory.

**Processing images in broadly privileged API processes.** Parser bugs can affect the main application. Separate workers and sandbox them.

**Enabling every format supported by the library.** Every format adds parsers and code paths. Enable only needed formats.

**Serving uncontrolled SVGs from the application origin.** SVGs can hold active content. Reject, specialize-sanitize, or rasterize; separate origins when needed.

**Keeping original bytes after header checks only.** Polyglot files or trailing data may persist. Re-encode and verify outputs.

**Forgetting EXIF and embedded thumbnails.** GPS or device details may leak. Apply metadata policies to every derivative.

**Trusting antivirus instead of sandboxing.** Scanners can miss threats and must also parse files. Use layered controls.

**Infinitely retrying crash-inducing files.** One file can repeatedly break queues and workers. Cap retries and move to dead-letter queues.

**Letting CDNs fetch arbitrary URLs.** Image transforms can become SSRF proxies. Enforce allowlists and control egress.

**Not tracking native codecs.** Application manifests may not reflect running binary versions. Maintain runtime inventories and SBOMs.

**Testing only uploads.** Flaws can appear during thumbnailing, OCR, previewing, or CDN transforms. Test the entire pipeline and every delivery point.

## 25. Image processing review checklist

- [ ] Upload sources, formats, parsers, workers, and delivery points inventoried.
- [ ] Only formats on the use-case allowlist accepted.
- [ ] Extensions, MIME, and signatures cross-checked; none treated alone as proof.
- [ ] Files decoded with supported, up-to-date libraries.
- [ ] Byte size, width, height, and total pixel limits enforced.
- [ ] Frame/page, metadata, CPU, memory, and timeout limits enforced.
- [ ] Workers run in sandboxes with least-privilege users and permissions.
- [ ] Workers lack unnecessary network egress or secret access.
- [ ] SVGs rejected or handled under dedicated policies.
- [ ] Polyglot files and trailing data not served raw.
- [ ] Images re-encoded and outputs verified.
- [ ] EXIF, GPS, ICC, and thumbnails processed per metadata policy.
- [ ] Original files isolated and not served directly without approval.
- [ ] Storage keys server-generated; private/public media separated.
- [ ] `Content-Type`, `nosniff`, `Content-Disposition`, and origins properly configured.
- [ ] URL fetching enforces allowlists, DNS/IP validation, and egress controls.
- [ ] CDN transforms enforce presets, quotas, cache keys, and invalidation.
- [ ] Queues enforce concurrency, retry, timeout, and dead-letter limits.
- [ ] Dependencies and native codecs have inventories, SBOMs, and patch processes.
- [ ] Logs include upload ID, processing version, result, and resource usage.
- [ ] Tests cover corrupted files, large dimensions, SVG, metadata, polyglots, and isolation.
- [ ] Procedures exist for quarantine, derivative revocation, and parser compromise response.

## 26. Required outputs

An image processing review should produce:

1. **Image input inventory:** endpoints, file sources, formats, owners, and use cases.
2. **Format allowlist:** permitted formats, rejected formats, and justifications.
3. **Processing data flow:** upload, quarantine, decode, scan, re-encode, storage, and delivery.
4. **Resource policy:** byte size, pixels, frames/pages, metadata, CPU, memory, timeouts, and concurrency.
5. **Sandbox design:** user, filesystem, network, secret access, and isolation boundaries.
6. **Metadata policy:** EXIF, GPS, ICC, thumbnails, and retained or stripped fields.
7. **SVG and polyglot policy:** sanitization, rasterization, origin isolation, and raw-file delivery.
8. **Dependency inventory:** image libraries, codecs, native binaries, versions, CVEs, and patch status.
9. **Storage and CDN policy:** object keys, access controls, transform presets, caching, and invalidation.
10. **Test evidence:** file corpus, hashes, test environments, resource limits, and results.
11. **Monitoring and incident plan:** parser crashes, queue backlogs, quarantine, credential exposure, and recovery.
12. **Exception register:** legacy formats, retained originals, unreplaceable parsers, and remediation deadlines.

Outputs must connect source files to parsers, workers, dependency versions, derivatives, and delivery points. When adding new formats or changing codecs, the team can evaluate impacts on resources, trust boundaries, access rights, and additional testing needed.

Image processing is an untrusted data processing chain involving multiple parsers and resource boundaries. When formats are constrained, files are decoded in sandboxes, resources have quotas, metadata is controlled, outputs are regenerated, and dependencies are kept current, organizations reduce risks of parser compromise, denial of service, private data exposure, and unsafe content delivery.
