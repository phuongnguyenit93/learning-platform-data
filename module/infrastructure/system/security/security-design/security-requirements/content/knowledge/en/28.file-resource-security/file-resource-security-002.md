# File type validation — Security requirements specification

## 1. Security objective of file type validation

**File type validation** is the process of determining whether a file belongs to an allowed format and content profile for a business operation, based on actual data and server-controlled policy.

For example, an avatar upload feature might allow only JPEG and PNG, whereas a case-attachment feature has a different policy. A file with an image extension or an image MIME declaration is not sufficient proof of suitable content.

In security requirements specification, the objective is to turn untrusted-file risks into verifiable conditions:

> Which files are allowed, checked with what evidence, processed with what resources, handled how when inconclusive, and exactly which data version is permitted for use?

After this lesson, readers can:

- Distinguish file type identification signals and the limitations of each signal.
- Write allowlist policies by format, structure, and content features.
- Specify quarantine, inspection, conversion, and file publication.
- Bind acceptance decisions to the exact inspected content.
- Build test criteria for type spoofing, malformed files, ambiguous content, and validation-service errors.

This lesson focuses on security requirements for file types. Upload permissions, read permissions, resource limits, and logging are related requirements that must work together; they cannot be replaced by a "valid type" outcome.

## 2. Four layers of information with unequal trustworthiness

| Layer of information | Typical source | Utility | Limitations |
|---|---|---|---|
| Name and extension | Client-supplied name. | Guides UX and checks consistency with policy. | Can be renamed; does not prove data structure. |
| Declared MIME | File part metadata or client-sent field. | Hints expected type and detects conflicting declarations. | Sender can set it arbitrarily; not a server verdict. |
| Identification signatures | Characteristic bytes or initial structural markers. | Preliminary classification and selection of appropriate parser. | May match only partially; does not prove the whole file is valid. |
| Parsing outcome | Format parser executed on actual data. | Verifies structure, decodability, and features per profile. | May have bugs or interpretation differences; needs resource bounds and output controls. |

For multipart upload requests, the content type of the entire request and the content type declared for each file part are two distinct pieces of information. Do not use a valid upload request structure to conclude the type of an inner data part.

A string like `"avatar.jpg"` is just a name. Similarly, a few initial bytes matching a format do not prove the rest can be decoded, contains no forbidden structures, or stays within processing limits.

An acceptance decision must combine evidence under an explicit policy rather than treating any single signal as sufficiently trustworthy.

## 3. From threat model to validation requirements

Suppose a platform has avatars and tenant-isolated document attachments. Files may be stored, rendered in browsers, and processed by workers.

| Risk scenario | Impact to limit | Derived requirement |
|---|---|---|
| Renaming a file extension to look like an image | Inappropriate content stored or routed to wrong processor. | Cross-check server-determined type and parse against allowed profile. |
| Declaring an image MIME for different content | Metadata-only checks bypassed. | Do not use client MIME as sole basis for acceptance. |
| File with valid initial signature but broken structure | Decoder crashes, unstable behavior, or misjudgment. | Parse to the depth required by profile, reject incomplete data. |
| Valid file containing disallowed features | Active content or external references processed unexpectedly. | Inspect features by format and business need, not just format name. |
| Container accepted as a valid document | Inner data has wrong logic type or forbidden components. | Inspect internal structure and components per container profile. |
| Small file consuming excessive resources when decoded | Exhausts CPU, memory, or temporary storage. | Bound resources and post-processing dimensions. |
| File modified after inspection | Publishes content different from accepted content. | Bind verdict to server-established version or fingerprint. |
| Server and display component interpret file differently | Content interpreted as a more dangerous type than intended. | Keep output type deterministic and control delivery. |

The traceability chain should follow:

> Risk → type and feature policy → requirement → architecture checkpoint → test case → evidence.

For instance, "use a MIME detection library" is a design choice. The requirement must state what conditions prove a file is an allowed image and what outcome prevents unvalidated files from entering the serving path.

## 4. Specifying the allowed file profile

### 4.1. Business-driven allowlist policy

Each ingestion point needs its own profile or a reference to a versioned shared profile. At minimum, a profile must define:

- Allowed logical formats and supported variants.
- Accepted extensions and how MIME declarations are handled.
- Required depth of structural, decodability, and content-feature checks.
- Transfer size, decoded size, and format-specific limits.
- Components used for parsing or conversion along with configuration.
- Behavior for malformed, unsupported, ambiguous, or inconclusive files.
- Output content permitted for storage and serving.
- File usage permissions, quarantine duration, and decision evidence.

Denylists only block some known types and do not automatically cover alternative representations. Allowlists clearly bound the ingestion surface; however, content of allowed types must still be analyzed.

### 4.2. Illustrative avatar image profile

| Attribute | Example policy |
|---|---|
| Input format | JPEG or PNG within approved validator scope. |
| Extension | JPEG uses `.jpg` or `.jpeg`; PNG uses `.png`; case-insensitive comparison. |
| Client MIME | May be absent or generic binary; if a specific type is declared, it must match server findings. |
| Input size | Maximum 5 MiB, with 1 MiB equal to 1,048,576 bytes. |
| Image dimensions | Width and height at most 4,096 pixels; total at most 16,000,000 pixels. |
| Allowed content | A single decodable static image; no structures or features outside supported profile. |
| Served output | Server-re-encoded static PNG, not exceeding 10 MiB. |
| Metadata | Strip unnecessary original metadata; display normalization rules pinned in profile. |
| Inconclusive handling | Do not publish; keep quarantined or reject depending on error class. |

Dimension limits and total pixel limits are independent. An image with both dimensions within bounds can still exceed total pixels. A small input byte size also does not guarantee low memory usage after decoding.

If a feature needs animated images, vector formats, or other types, it must have a dedicated profile for frame counts, active features, and related resources. Never expand a static-image profile implicitly just because a parser recognizes a format name.

### 4.3. Filenames are metadata needing normalization

Specify how names are read from the protocol, decoded, and how the final extension is determined. Do not decode repeatedly without control or silently apply conflicting rules to ambiguous names.

In the example, names with control characters, path components, or trailing markers causing ambiguous interpretation must be rejected per contract. Multiple dots in a name do not automatically prove danger; what matters is consistent rules and actual content inspection.

The server generates a separate storage identifier. The original name is treated as display data, not used to determine permissions, build arbitrary paths, or choose content handlers.

## 5. Structural and feature checks by format

### 5.1. Identification selects the parser

Preliminary identification selects the appropriate parser. The final verdict must rely on the depth of analysis specified in the profile.

For the example image, the system must decode it into processable image data, verify dimensions, and confirm content falls within supported scope. Reading a header or generating a thumbnail does not necessarily prove the remainder satisfies the full profile.

For document formats, requirements may need to check features such as executable code, embedded content, external references, encryption, or passwords. Writing only "allow document type X" leaves those decisions unspecified.

### 5.2. Containers have both physical and logical types

Some document formats use a container holding multiple components. Recognizing the container layer does not prove the inner logical document is structurally valid.

The profile must specify:

- Mandatory components and how they link together.
- Permitted or forbidden component types.
- Entry count, nesting depth, and total expanded size.
- Handling of encrypted or uninspectable components.
- Whether extraction is permitted and write-location controls if so.
- Handling of embedded content of other types.

Validators must not declare "valid" solely by recognizing a container without verifying the logical type required by the business flow.

### 5.3. Ambiguous data and multiple interpretations

A file may contain characteristics interpreted differently by different processors. Such files are often described as polyglots if they can be parsed as multiple formats.

Do not write a simplistic requirement "detect all polyglots." Set verifiable goals: which profiles are supported, how out-of-profile structures are handled, which parser makes the verdict, and which output is served.

For trailing data, unrecognized structures, or conflicting declarations, define format-specific rules. Neither assume every byte past a marker is malicious nor assume it is always harmless.

For avatars, decoding and generating a new output under a narrow profile reduces reliance on how other components interpret the original file. It does not prove the decoder is bug-free or that every input becomes harmless.

### 5.4. Encrypted or unsupported files

If required portions cannot be read due to encryption, passwords, or unsupported features, the system lacks evidence that the profile is met. The outcome must be rejection or an uninspectable state, per policy.

Never turn "unable to inspect" into "no issue detected, therefore allowed."

## 6. Resource limits on the validator itself

Untrusted files can make analysis consume heavy resources before reaching a conclusion. File type requirements must work alongside processing limits:

| Resource | Limit to clarify |
|---|---|
| Incoming data | Input byte count and reception time. |
| Decoded data | Pixels, pages, entries, expanded size, or in-memory structures. |
| CPU and time | Processing budget, timeout, and termination behavior when exceeded. |
| Memory | Maximum per job and for the entire worker pool. |
| Temporary storage | Total capacity, lifecycle, and cleanup on error or cancellation. |
| Concurrent jobs | Running tasks, queued tasks, and max queue wait time. |
| External access | Network, filesystem, and dependent service permissions available to parsers. |

In the illustrative image setup, each validation and conversion job has a 2-second wall-clock limit and a 128 MiB memory limit. Tests must verify real resource bounding and reclamation, not merely that the caller stopped waiting.

Workers are granted least privilege. In the example profile, the parser needs no network access and must not read data from other tenants. Processing components require version management, configuration control, and vulnerability remediation processes.

The 5 MiB input limit does not replace decoding limits. If a file has a valid format but exceeds profile budgets, the outcome remains non-compliant with the ingestion policy.

## 7. Quarantine and decision lifecycle

Unaccepted files must not be served via normal download or display paths. Receiving full data only confirms an object was received, not that the object is authorized for use.

| State | Meaning | Served as accepted content? |
|---|---|---|
| RECEIVING | Receiving data within input limits. | No. |
| QUARANTINED | Fully received and stored in quarantine zone. | No. |
| VALIDATING | Classifying, parsing, and running mandatory steps. | No. |
| PENDING | Inconclusive due to infrastructure or inspection dependency error. | No. |
| ACCEPTED | Sufficient evidence for the exact output object and profile. | Only the accepted output, under read permissions. |
| REJECTED | Content fails policy. | No. |
| EXPIRED | Validation or wait deadline exceeded without acceptance. | No. |

In the example, infrastructure errors may be retried up to three times within 24 hours from complete reception. After that deadline, unaccepted objects transition to `EXPIRED` and quarantined data is cleaned up per policy.

Files with clear wrong-type or structural-error verdicts must not be retried indefinitely in hopes a later attempt succeeds. If validators are updated or policies change, re-evaluation must be a versioned job with new evidence.

If the profile mandates malware scanning or additional checks, all mandatory steps must complete before `ACCEPTED`. Inspection service timeouts must not be converted into passing outcomes.

Quarantine requires separate access controls and limits. Uploaders may query status per permissions, but must not use preview or temporary download paths to bypass release conditions.

## 8. Binding decisions to exact used content

### 8.1. Risk of inspecting one file and serving another

An erroneous scenario occurs when a system:

1. Inspects data at a storage key.
2. Marks that key as valid.
3. Allows overwriting data at the same key.
4. Serves the new data based on the old data's verdict.

Filenames or storage keys do not inherently identify immutable content. Decisions must bind to internal identifiers, storage versions, or server-established content fingerprints, along with length and validation profile details.

Client-declared fingerprints are only cross-check inputs, not a substitute for server computation or verification. Metadata flagged "validated" is also insufficient if the uploader can modify it.

### 8.2. Conversion creates a new object

For avatars, the original file is decoded and re-encoded as a static PNG per profile. The output object must have its own identifier or version and be verified against output requirements, including type, dimensions, decodability, and allowed metadata.

Links to preserve:

~~~text
original object and content version
  -> profile and validator version
  -> parsing verdict
  -> conversion job and configuration
  -> output object and content version
  -> acceptance decision
~~~

If conversion fails, never fall back to serving the original file simply because it passed preliminary identification.

Metadata-stripping rules must align with display requirements. For example, if image orientation is normalized before stripping original metadata, that behavior must be consistent and tested; do not let different viewers re-interpret orientation differently from raw data.

### 8.3. Publication and serving per server verdict

The serving path uses only the accepted output object and matching version. Response content type and display or download disposition must be determined by the server from the output profile rather than copying client MIME arbitrarily.

Avoid letting a preview path, content delivery route, or direct link access unaccepted original files. Tenant and user read permissions continue to be checked independently; valid type does not imply public access.

If content is replaced or reprocessed, a decision bound to the new version is required. Do not retain an old acceptance label for new data simply because name and extension did not change.

## 9. Sample file type validation requirements

The following requirements apply to the avatar profile in section 4. Document-ingestion features require separate profiles and test cases.

### SR-FT-001 — Server policy per ingestion point

The avatar endpoint accepts only JPEG or PNG within the defined profile. The policy has a server-managed identifier and version; clients must not select a less restrictive profile by altering parameters.

Names and extensions must satisfy normalization rules. Extensions must match the content-determined type. Specific declared MIME, if present, must also match; missing MIME or generic binary MIME does not replace content inspection.

Acceptance evidence includes matching and conflicting combinations of name, MIME, and data. Changing MIME or extensions must not turn out-of-profile data into accepted data.

### SR-FT-002 — Mandatory identification and structural parsing

Acceptance must carry evidence that actual data belongs to an allowed format and decodes per profile. Matching header signatures alone is insufficient.

Truncated content, malformed structures, unsupported features, or inconclusive interpretations must be rejected or held inconclusive per policy; never auto-mark as passing.

Evidence must include files with valid preliminary markers but invalid remainders, empty files, and valid files of disallowed formats.

### SR-FT-003 — Data and processing resource limits

Input must not exceed 5 MiB. Images may have width and height up to 4,096 pixels, with total pixels not exceeding 16,000,000.

Each inspection and conversion job is subject to a 2-second wall-clock limit and 128 MiB memory limit in the acceptance configuration. Workers have no network access and hold only required data permissions.

When a limit is hit, the job must not yield an `ACCEPTED` verdict. Running tasks, memory, and temporary data must be terminated or safely isolated by resource controls.

Evidence must measure duration, resources, and post-error state, including repeated failing jobs. A caller returning an error quickly does not prove processing resources were reclaimed.

### SR-FT-004 — Decisions bound to content version

The server must establish an identifier for fully received content and bind validation verdicts to that version. A verdict must not be reused for modified or overwritten data.

The output object has its own identifier or version. Prior to publication, the system must ensure the served output matches the accepted output.

Evidence must cover content replacement between inspection and publication, duplicate or late result events, and unauthorized metadata updates.

### SR-FT-005 — Quarantine and inspection errors never lead to publication

Any object not `ACCEPTED` must be blocked on normal serving paths, preview paths, and application-issued direct links.

In the example, infrastructure errors are retried up to three times within 24 hours of complete reception. Exceeding the deadline without a passing verdict transitions to `EXPIRED`; quarantined data is cleaned within the following hour unless covered by a separately approved retention hold.

Parser errors, timeouts, or unresponsive mandatory steps must not be treated as passes. Results arriving after rejection or expiration must not re-publish the object.

### SR-FT-006 — Normalized output and consistent serving path

Served avatars must be server-generated static PNGs, not exceeding 10 MiB, verified decodable under the output profile.

Unnecessary original metadata must be stripped; display normalization rules are configured and versioned. If re-encoding or output checks fail, do not serve the original file as fallback.

Serving content metadata is established from the output rather than relying solely on original MIME or name. Evidence must check both primary and alternative display paths within application scope.

### SR-FT-007 — Inspection evidence and data permissions

Each decision must record tenant, object identifier, server-established version or fingerprint, length, detected type, profile, processor component version, outcome, and reason.

Worker result events must have verified origin and match job, object, version, and profile. Clients must not send a "validated" flag to advance state.

Users may read status and content only as authorized. Logs must not contain tokens, secrets, or entire files; original names must be safely handled when logged and displayed.

## 10. Test matrix and sample data

Use benign test files with clear provenance and expectations. The goal is verifying policy, not needing real exploits to test ordinary classification controls.

| Sample group or scenario | Image profile expectation | Required evidence |
|---|---|---|
| Valid JPEG, `.jpg` name, consistent MIME | Accepted after all steps, produces output PNG. | Detected type, decode result, and output identifier. |
| Valid PNG, missing declared MIME | Content must still be checked; may pass if all conditions met. | Missing MIME does not skip steps. |
| Text data renamed `.jpg` | Rejected. | Not accepted on name or MIME alone. |
| JPEG named `.png` | Rejected per example consistency rule. | Reason code for conflict recorded. |
| Image preliminary marker with truncated data | Not accepted. | Parser does not pass on header alone. |
| Valid format outside allowlist | Rejected even if system identifies type name. | Identification and permission are separate decisions. |
| Image exceeding pixel limit but small byte size | Rejected by post-decode limits. | Not relying solely on transfer-size measurement. |
| Ambiguous content or out-of-profile structure | Rejected or held inconclusive per policy. | Not choosing favorable interpretation to auto-pass. |
| Conversion produces output over 10 MiB | Not published. | Output limits checked separately. |
| Parser timeout or worker disconnect | Not published, apply retry rules. | State and lingering active resources tracked. |
| File modified after inspection | Old verdict does not apply to new data. | Version or fingerprint mismatch detected. |
| Stale result arrives after expiration | Does not restore `ACCEPTED`. | Validity of state and job verified. |
| Preview path accessing quarantine | Rejected. | No bypass path before inspection. |
| Another tenant principal reading `file_id` | Rejected by permissions. | Valid type verdict does not widen access scope. |

Example key scenario:

~~~gherkin
Feature: File type decisions must apply to the exact content version

  Scenario: Do not use stale verdict for modified file
    Given an image file of tenant A was inspected at version V1
    And the validation result binds to V1 and the active image profile
    When data at the storage path is replaced with version V2
    And the system prepares publication based on V1's result
    Then V2 must not be served as accepted content
    And the original file or preview path must not be used as fallback
    And the version discrepancy is recorded for handling
~~~

Include valid-path tests to confirm policy does not accidentally block all files. Also test boundaries for dimensions, total pixels, duration, retry counts, and quarantine expiration.

When updating parsers, configurations, or conversion libraries, re-run representative sample suites and cases known to cause cross-component disagreement. Results from an old version do not prove the new version interprets identically.

## 11. Auditing and interpreting outcomes

An illustrative decision event:

~~~json
{
  "event": "file_validation_decision",
  "file_id": "example-file",
  "input_version": "V1",
  "profile": "avatar-image",
  "profile_version": 3,
  "detected_format": "png",
  "structural_validation": "passed",
  "output_id": "example-output",
  "output_version": "O1",
  "decision": "accepted",
  "correlation_id": "example-correlation"
}
~~~

This is an illustrative data structure, not a specific product interface. Production systems must add tenant and permission fields where appropriate, plus configuration and processor evidence.

Outcomes must distinguish:

- Format identified.
- Structure meets profile.
- Content features comply with policy.
- Normalized output meets profile.
- Additional steps such as malware scanning completed, if mandatory.
- Exact object accepted and permitted for serving.

"Right type" does not mean "malware-free," "free of sensitive data," or "publicly accessible." Each objective needs its own requirements and evidence.

Operational metrics should separate policy rejections, validator errors, inconclusive jobs, wait times, and serving attempts blocked for unmet preconditions. If all errors are lumped into "invalid type," validator outages become hard to spot.

## 12. Phrasings prone to misinterpretation

| Insufficient phrasing | Missing element | How to clarify |
|---|---|---|
| "Accept only `.jpg` files." | Renaming does not alter actual data. | Specify format, structure, and name-consistency rules. |
| "Allow if `Content-Type` is an image." | Declared MIME is client-controlled. | Use server findings and profile-driven parsers. |
| "Matching magic bytes means safe file." | Proves only an identification signal, not the remainder. | Verify required structure and features. |
| "If the parser accepts it, allow all variants." | May exceed support scope or include forbidden features. | Define format profile and unsupported-variant behavior. |
| "Files under 5 MiB cannot exhaust resources." | Decoded sizes or internal work can be huge. | Bound output, CPU, memory, and temporary storage. |
| "Checking once by filename is enough." | Content can change under the same name or key. | Bind verdicts to verified content versions. |
| "On timeout, let it pass so users don't wait." | No evidence of policy compliance. | Keep quarantined and apply deadlines and finite retries. |
| "If conversion fails, return the original image." | May bypass output rules and serve unaccepted data. | No fallback paths that weaken the profile. |
| "Valid type means public download is allowed." | File type does not govern read permissions. | Apply object and tenant authorization separately. |

## 13. Maintaining requirements across the development lifecycle

During business analysis, identify why each file type is needed and which features are truly necessary. Avoid expanding allowlists simply because a technical component can read additional formats.

During threat modeling, cover name/MIME spoofing, ambiguous data, decoding resources, post-inspection swaps, and quarantine-bypassing serving paths. Link each scenario to its corresponding SR-FT requirement.

During design, specify ingestion point, quarantine zone, validator, conversion worker, and serving path. At each boundary, state what information is trusted and which component has authority to accept.

During development and acceptance, test input content, output objects, and publication decisions. During operations, monitor inconclusive jobs, rejection-rate shifts, parser errors, and version-mismatch events.

Applied exercise: a recruitment portal accepts avatars and document dossiers. Write two distinct file type profiles, specifying rules for metadata, embedded content, encryption, processing limits, and served output. For each profile, list test cases for wrong MIME, truncated data, limit exceedance, validation-service errors, and post-verdict content swap.
