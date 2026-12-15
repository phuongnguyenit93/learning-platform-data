# Archive extraction safety — Security requirements specification for safe decompression

## 1. Security objective of archive extraction

**Archive extraction safety** is the set of requirements ensuring that reading and extracting a data package never writes outside permitted scope, overwrites data, creates disallowed system objects, or consumes resources beyond limits.

An archive is untrusted input. Every entry's name, directory structure, link attributes, object type, declared size, and post-extraction content require control. Identifying a file as ZIP or an allowed format does not prove extraction is safe.

In the module on translating threat models into security requirements, the goal is to answer:

> Which archives are permitted, where is each entry created, of what type, using at most how many resources, how are errors handled, and when are results released for use?

After this lesson, readers can:

- Specify path boundaries and allowed object types to create.
- Handle ambiguous names, links, name collisions, and path mutations during writes.
- Set limits based on actually extracted data rather than trusting metadata alone.
- Define quarantine, cleanup of failed data, and publication of a complete result.
- Link requirements to architecture and test evidence.

This lesson uses a hypothetical ZIP profile for a document-bundle import feature. Numeric limits are examples illustrating how to write measurable requirements, not default values for every application.

## 2. Attack surface inside each archive entry

An entry inside an archive can carry a relative name, absolute path, link information, permissions, or a data payload whose extracted size far exceeds its transfer size.

| Risk scenario | Impact | Requirement to form |
|---|---|---|
| Entry name escapes target directory | Writes into configs, another tenant's data, or locations used by other components. | Keep all creation and write operations within the established workspace. |
| Link pointing outside | Path appears inside destination yet actual target sits outside. | Explicit link policy and mechanism to avoid following unauthorized links. |
| Two entries map to one name | Overwrite, or validator and consumer see different content. | Reject name collisions under the storage target's interpretation rules. |
| Filename conflicts with directory | One entry alters path meaning for another entry. | Validate target tree and never replace object types. |
| Extracted data expands too large | Exhausts storage, memory, time, or filesystem objects. | Bound entry count, actual bytes, duration, and global resources. |
| Deeply nested archives | Work keeps multiplying across extraction rounds. | No-nested-extraction policy or shared budget across all layers. |
| Archive corrupted at the end | Partial results already used before error detection. | Publish only when the entire job meets conditions. |
| Name safe at check time, target changed at write time | Path check no longer holds at point of use. | Protect boundary inside actual I/O operation, not just prior string check. |

The traceability chain should take the form:

> Risk → invariant → requirement → enforcement point → test case → evidence.

"Use an extraction library" is a design choice. Verify that the chosen library and configuration actually enforce the application's path policies, entry-type rules, and resource limits.

## 3. Extraction profile and invariants

### 3.1. Illustrative profile

The document-bundle import feature accepts an unencrypted, non-split ZIP within approved support scope. Created entries may only be directories and regular files.

| Attribute | Example limit |
|---|---|
| Input archive | Max 25 MiB; 1 MiB equals 1,048,576 bytes. |
| Entry count | Max 1,000 entries, including directories. |
| Created objects | Max 2,000 files and directories, including implicitly created parent directories. |
| Single extracted file | Max 20 MiB. |
| Total extracted file bytes | Max 200 MiB. |
| Total expansion ratio | At most 100× the fully received archive size; this is an auxiliary control. |
| Path depth | Max eight name components, including the filename if it is a file. |
| Job duration | Max ten seconds wall-clock time from processing start. |
| Worker memory | Max 128 MiB per job in test configuration. |
| Temp space per job | Max 256 MiB, covering input and job temporary data. |
| Nested archives | Not auto-extracted; inner archive files fall outside this import profile. |
| Links and special types | Never create symlinks, hard links, devices, pipes, sockets, or out-of-profile types. |
| Publication | Only after the entire package and required contents pass checks. |

Directories declared in the archive and parent directories auto-created by the application must both be counted appropriately in resource measurements. A 1,000-entry cap does not replace limits on actual filesystem objects or temp storage.

Expansion ratio is not the sole control. An archive can exceed absolute budgets even at a low ratio; padding an archive with extra data can also make the ratio look smaller without reducing extracted payload size.

### 3.2. Invariants to preserve

1. Every created object and every written byte belongs to the job's dedicated private workspace.
2. Archives must not overwrite pre-existing data or another job's content.
3. Disallowed link and object types must neither be created nor followed.
4. Entry names must not lead to multiple out-of-policy mappings.
5. Total work and actual consumed resources stay within profile.
6. Unaccepted data must never be served or used as a complete result.
7. Failure at any mandatory step prevents publishing the entire package.
8. Results and evidence must bind to the exact processed archive version.

Invariants hold during concurrency, retries, worker crashes, or corrupted archives. Do not test only the happy path.

## 4. Path boundaries: controlling actual write locations

### 4.1. Never concatenate entry names directly as write targets

Entry names are sender-controlled data. Groups to check include:

- Absolute paths, drive-rooted names, or network roots outside allowed scope.
- Parent-traversal components or encodings causing divergent interpretations.
- Separators and prefixes interpreted as path structure by the target environment.
- Control characters, empty components, or special names unsupported by the profile.
- Reserved names, alternate data streams, or target-system-specific forms.
- Overly long or overly deep names.

Examples to include in test sample sets are `"../outside.txt"`, rooted paths, or names with drive prefixes. These are test inputs for rejection policy; never use them as real write paths on live systems.

The profile must state name encoding and decoding rules. Never decode repeatedly or normalize with inconsistent rules between checking and writing.

### 4.2. Prefix string matching does not prove containment

A path sharing a leading string with a root folder name can actually be a sibling directory. Containment must be evaluated by path components and storage semantics, not simple string prefix comparisons.

Normalizing names and verifying the target remains inside the root is necessary when preserving directory structure. However, it does not address an existing link component or post-check mutation.

For targets that do not yet exist, one also cannot rely solely on "resolving the real path of the final file" while ignoring how parent directories are created. Every create and open operation must be protected.

### 4.3. Boundaries must still hold during filesystem operations

Design requires a server-created dedicated workspace, restricted permissions, and mechanisms to avoid following disallowed links. Where the platform supports directory-handle-relative operations and link controls, use them to anchor creation locations.

If boundary containment cannot be proven safe in the current environment, change the design—for example, storing each file under a server identifier and managing logical structure via a manifest. Never treat an earlier name check as sufficient to compensate for unprotected writes.

Even flat storage requires validating logical names before re-download or re-export into an archive. Retaining a dangerous name in a manifest and reusing it during export simply shifts the risk downstream.

## 5. Links, entry types, and attribute permissions

### 5.1. Narrow profile: regular files and directories only

In the example, every entry representing a symlink, hard link, or special type is rejected. Never treat an entry of unknown type as a regular file just to keep going.

Verify the library exposes enough information to enforce the policy. If required attributes cannot be inspected, the design lacks grounds to accept those entries.

Never arbitrarily restore executable permissions, owners, system attributes, or permission metadata from an archive. Output objects take server-established permissions matching business needs.

Extracted contents must never auto-execute, auto-load as configuration, or land in system-executed locations. Successful extraction only produces data for subsequent inspection steps to examine.

### 5.2. Forbidding links is more than checking metadata

Even if an archive declares no links, the target area might already contain links or be modified by another actor. Therefore, enforce simultaneously:

- Never reuse target directories containing uncontrolled content.
- Never allow uploaders or other jobs to modify the active processing zone.
- Never follow links in path components during creation and writing.
- Never overwrite existing objects without proving policy compliance.

Link prevention and workspace access controls must hold through data-write time, not merely during an earlier archive pre-scan pass.

## 6. Duplicate names, ambiguous names, and the target tree

### 6.1. Defining collisions per storage target

Two distinct strings can map to the same destination due to case sensitivity, Unicode normalization, or platform naming rules.

The profile must define logical name rules and check compatibility with the target environment. On case-insensitive targets, entries differing only by case must not silently overwrite each other.

In the example, detecting two entries mapping to one destination rejects the entire package. Never adopt a "last entry wins" policy because the validator and reader may not pick the same entry.

### 6.2. Check file–directory conflicts too

If an archive contains file `"reports"` and then `"reports/a.csv"`, the target tree cannot treat `"reports"` simultaneously as a regular file and a directory. Reject conflicts rather than changing object types to continue.

Likewise, never let a later entry replace a parent directory created for an earlier entry. New file creation needs non-overwriting semantics and real conflict detection at the store.

A target tree manifest may be built upfront to fail fast. The write pass must still re-enforce required protections; a manifest does not replace safe object-creation mechanisms.

### 6.3. Same data, same interpretation

Pre-scan and extraction passes must use the exact same immutable archive version and identical decoding, normalization, and entry-identification rules.

If archive metadata is contradictory or readers give inconsistent interpretations, return rejection or inconclusive. Never pick a favorable interpretation to pass checks.

## 7. Limits based on actual data

### 7.1. Metadata is input, not a proven budget

Declared sizes can be wrong, incomplete, or fail to reflect full processing costs. They can be used to fail fast when clearly over profile, yet actual generated data must still be counted.

Never allocate memory based on an unverified declared size. Designs should read with bounded buffers and enforce limits during extraction.

Required counters:

- Actual entries read, including directories and entries ultimately rejected.
- Created filesystem objects, including implicitly created parent directories.
- Actual bytes per file and across all files.
- Temporary storage, including input, partial outputs, and intermediates.
- Depth and name length per profile rules.
- Wall-clock time, memory, and active jobs.

Summations must guard against integer overflow. If bounds cannot be computed or verified safely, never assume limits are unmet.

### 7.2. Check before writing more

Pseudocode illustrating semantics:

~~~text
establish immutable archive and dedicated workspace
initialize counters and budgets

for each entry returned by archive reader:
  increment and check entry count
  verify entry type and name against profile
  detect duplicate names or target tree conflicts
  create new object under root using boundary-preserving operation

  if entry is a file:
    read decompressed data in bounded chunks
    before each write:
      check per-file bytes, total bytes, ratio, and temp space
      check elapsed time and cancellation state
    write chunk only while all limits remain valid
    verify entry end and format integrity checks

advance to publication only after the entire archive finishes validly
~~~

This is not copy-paste code guaranteed safe across every platform. Object-opening primitives, link protections, and resource orchestration must be chosen per deployment environment.

If a library writes temp files or allocates before handing chunks to the application, those resources remain subject to worker environment limits. Application-written byte counters do not cover every resource a library consumes.

### 7.3. Expansion ratio is an auxiliary condition

In the example:

~~~text
total expansion ratio
  = actual total extracted file bytes
    / fully received input archive bytes
~~~

Empty archives or invalid input sizes must never reach an undefined division. The 200 MiB total limit and 20 MiB per-file limit apply independently of the 100× ratio.

Small-byte files can generate many small objects and filesystem metadata. Therefore, byte limits do not replace entry-count and object-count limits.

### 7.4. Nested archives need a shared budget if supported

The example profile does not extract nested archives. Detecting an archive inside fails the ingestion policy rather than recursively invoking extraction.

If another product requires nested extraction, define max depth and apply a shared budget across all layers. Never grant a fresh full budget per child archive; doing so lets total cost exceed targets.

Encrypted or uninspectable entries must not be treated as safe merely because no bad content was found. Profiles must decide explicitly between rejection or a dedicated handling workflow.

## 8. Quarantine, publication, and failed-result cleanup

### 8.1. Dedicated workspace per processing attempt

Each processing attempt has a server-generated identifier and workspace belonging to the exact tenant, never reusing a folder with uncontrolled contents.

In the illustrative configuration, the pool allows max two running jobs, 20 queued jobs, and 2 GiB temporary storage. Uncleaned data from failed jobs still counts toward the cap. The system stops admitting jobs if limits cannot be maintained.

Workers run with least privilege, need no network access for this profile, and have no write permission to other business data zones. Quarantine lies outside execution and public serving paths.

### 8.2. Publish only complete packages

Finishing extraction of one entry does not authorize publishing that entry. An archive can fail at the last entry, introduce a late collision, or fail post-extraction content inspection.

Before publishing, confirm:

1. Archive was read and terminated validly per profile.
2. All entries satisfy naming, type, limit, and consistency policies.
3. Format integrity checks completed if required by format.
4. Every usable file passed business type and content profiles.
5. Output manifest matches actual object set, sizes, and versions.
6. Read permissions and tenant bindings are established.
7. Acceptance verdict is committed and references only the complete output.

Integrity checks like format checksums help detect corruption; they do not prove a trusted sender or malware-free content.

Publication may use a final-activated manifest or equivalent atomic semantics. Never assume moving a whole directory is always atomic, especially across storage tiers. Prove users never observe partial result sets.

### 8.3. Failures never leave a "partially succeeded" package

On policy violation, parser error, budget exhaustion, or worker crash, the whole job must not be marked accepted. Already-created files remain quarantined data.

In the example, data cleanup must finish within 60 seconds after the job is concluded failed, cancelled, or rejected. If a worker dies, the orchestrator must detect the inactive job and run reclamation rather than leaving uncounted orphan folders.

If cleanup fails, keep data unservable, continue counting occupied resources, and alert. Never mark reclaimed merely because a delete command was issued.

### 8.4. Cleanup must also preserve boundaries

Cleanup processes may act only on the server-established workspace for that exact job. Verify ownership and real targets rather than building cleanup commands from archive entry names or client-supplied strings.

Never follow links to delete data outside the workspace. If a target shows an anomalous state, isolate and handle per process rather than widening deletion scope.

Retries create a new attempt and workspace bound to the exact input archive. Never resume extraction into partial results without a dedicated recovery contract.

## 9. Sample safe extraction requirements

### SR-AE-001 — Format profile and immutable input

The feature accepts only ZIPs within supported profile, unencrypted, non-multipart, and non-self-extracting. Format must be verified from data rather than declared name or MIME alone.

Archives fully received within 25 MiB must carry server-established identifiers and versions or fingerprints. Validation and extraction passes must use that exact content.

Nested archives are not auto-extracted in this profile. Inner files must also pass the import feature's content profiles before publication.

### SR-AE-002 — Never write outside the workspace

All directory creation, file creation, and data writes must stay confined within a job-specific private root created by the server. Absolute names, upward components, drive roots, network roots, and out-of-profile special forms must be rejected.

Name checks and write operations must use identical interpretation rules. Boundaries must be protected at point of use, including against filesystem object changes between steps.

Evidence must include invalid entry names, pre-existing links at targets, and mid-processing path-component swap scenarios. No data outside root is created or modified.

### SR-AE-003 — Create only allowed types without overwriting

Create only directories and regular files. Never create or follow symlinks, hard links, or special types; never restore permissions, owners, or executable bits from archives outside policy.

Any destination collision—including via storage case or normalization rules—and any file–directory conflict rejects the entire package. Never use last-entry-overwrites-previous policies.

File creation must detect pre-existing objects. Evidence must test both explicit duplicates and distinct strings colliding on the deployment target.

### SR-AE-004 — Actual extraction budgets

Each job enforces: 1,000 archive entries, 2,000 filesystem objects including extra parent directories, 20 MiB per file, 200 MiB total file data, depth of eight components, and max 100× total expansion ratio.

Wall-clock limit is ten seconds, memory max 128 MiB, and temp storage max 256 MiB under acceptance config. Measurements use actual data, not merely declared values.

Exceeding any limit stops output acceptance and triggers reclamation. The caller ceasing to wait does not substitute for stopping or isolating resource-consuming jobs.

### SR-AE-005 — Job isolation and least privilege

Workspaces cannot be modified by uploaders, other tenants, or other jobs. Workers have no out-of-scope write rights and no network access in the example profile.

The pool caps at two running jobs, 20 queued, and 2 GiB temp space. The system must reject or defer intake per contract when short on resources rather than falling into an unbounded queue.

Evidence includes two jobs with identical entry names, another tenant's requests, worker termination, and failed data still occupying capacity.

### SR-AE-006 — Complete publication and verifiable reclamation

Publish only after the full archive and mandatory contents pass checks, the manifest matches output objects, and acceptance is committed.

No preview, temporary download, or business process may use partial outputs as accepted data. Failed results must be cleaned within 60 seconds from the conclusion point in section 8; if cleanup fails, keep quarantined, continue counting quotas, and alert.

Evidence must inject a failure after creating some files and prior to publication, then inspect both user-visible state and lingering storage resources.

### SR-AE-007 — Audit and verdict binding

Each run records tenant, archive identifier, content version, profile, processor component version, job ID, internal workspace, outcome, and resource counters.

Asynchronous verdicts must match an active job and exact input version. Results from an old run must not publish a new run's data or revive a rejected job.

Logs must omit secrets, full file contents, or unsafely handled names. Internal paths are exposed only to appropriately authorized operations personnel.

## 10. Test matrix and acceptance evidence

Create test suites in isolated test environments using benign data. Out-of-root verification files must be managed test fixtures, never real configurations or documents.

| Scenario | Construction condition | Result to prove |
|---|---|---|
| Valid package | Valid directories and files within all limits. | Publishes exact manifest, permissions, and content. |
| Root-escaping name | Entry with upward components or absolute form. | Rejected; no object outside root created or altered. |
| Platform path forms | Drive-rooted, network-rooted, reserved names, or out-of-profile forms. | Validation aligns with real storage target. |
| Links inside package | Entry of forbidden link type. | Link never created and never used for further writes. |
| Links at target | Test condition where target component ceases to be a safe directory. | Write blocked at point of use. |
| Duplicate names | Two entries sharing name or destination under platform rules. | No silent overwrite policy. |
| Tree conflicts | Same name used both as file and parent directory. | Entire package rejected; no object-type replacement. |
| Exceeding actual data | Extraction stream hits limit and requests more writes. | Never exceeds allowed file bytes, total bytes, or temp space. |
| Many small entries | Hits entry or object cap despite low total bytes. | Object limits remain enforced. |
| Nested or encrypted archive | Content belonging to out-of-profile groups. | Never auto-expands processing or passes because uninspectable. |
| Corrupted end of package | Early entries readable, end invalid. | Zero partial results served. |
| Worker timeout or crash | Processing stops with partial data present. | Quarantined, counted against quota, cleaned, and alerted per rules. |
| Archive swapped mid-steps | Data version no longer matches check pass. | Old verdict never applies to new data. |
| Concurrent jobs | Multiple jobs and tenants using identical entry names. | No cross-job mixing or overwriting. |

Example scenario for late-appearing errors:

~~~gherkin
Feature: Never publish a partially extracted document bundle

  Scenario: Invalid archive discovered after creating several files
    Given a job of tenant A is writing into a dedicated quarantine zone
    And initial entries have been extracted within limits
    When the reader detects a mandatory error near the end of the archive
    Then the entire job must not be marked accepted
    And no partial file is served via normal usage paths
    And temporary data is reclaimed within deadline
    And unreclaimed resources continue counting against limits
    And audit links the failure outcome to the exact archive and run
~~~

Inspect actual filesystem data, not just response codes. A request returning an error may still have written outside root or left data servable through another path.

Race scenarios require controllable timing between checks and object creation. Running valid samples sequentially is insufficient to prove safety against concurrent mutations.

## 11. Logging, monitoring, and incident handling

Separate three information groups:

- **Policy decisions:** invalid names, forbidden entry types, target collisions, out-of-profile archives.
- **Resource limits:** actual bytes, entry counts, object counts, duration, memory, and temp space.
- **Job lifecycle:** received, processing, inspecting content, accepted, failed, and pending reclamation.

Entry names are untrusted data. When logging or displaying failure reasons, prevent names from injecting lines, forging events, or leaking unnecessary details.

Useful alerts include orphan jobs, cleanup failures, temp space nearing full, rising parser-error rates, and repeated attempts with out-of-profile names. A bad file does not automatically prove malicious intent; preserve context to separate bad data from abuse.

During incident handling, never re-extract into directories containing data of unknown origin. Never widen worker privileges or bypass path checks for a "quick recovery." If samples must be preserved for investigation, store them in a dedicated zone with explicit permissions and retention.

## 12. Phrasings prone to misinterpretation

| Insufficient phrasing | Missing element | How to clarify |
|---|---|---|
| "Accept only ZIP so it's safe." | Package type does not govern write targets or work volume. | Specify entry, path, resource, and publication profiles. |
| "Join names then check prefix." | String checks miss boundary nuances; links and races remain. | Check by components and protect actual write operations. |
| "Archive has no symlinks so cannot escape root." | Target may contain or become a link. | Dedicated zone, restricted permissions, and disallow unauthorized links. |
| "Declared size is small so let it pass." | Actual data and resources can differ. | Count during processing and apply environment limits. |
| "Limiting extraction ratio is enough." | Total bytes or object counts can still exceed resources. | Enforce multiple independent limits. |
| "On duplicate entries, take the last one." | Components may select different content. | Reject duplicates per storage target semantics. |
| "Let each extracted file download as it finishes." | Later entries or package-wide checks may fail. | Publish only accepted result sets. |
| "Timeout means the job stopped." | Parser or worker may continue consuming resources. | Verify stop or isolation, then reclaim. |
| "Deleting temp folder is harmless." | Cleanup targets or links could point outside. | Keep same ownership boundaries and avoid following unauthorized targets. |

## 13. Maintaining requirements across the development lifecycle

During business analysis, determine whether keeping directory trees, nested extraction, permission metadata, or special formats is genuinely required. Every permitted feature adds verifiable conditions.

During threat modeling, cover paths, links, duplicate names, expansion resources, late failures, and data cleanup. Link each risk to its SR-AE requirement and corresponding test.

During design, establish immutable input sources, workspaces, worker privileges, object-creation primitives, environment caps, and publication points. When changing OS, filesystem, libraries, or storage, re-evaluate name semantics and consistency.

During acceptance, check that out-of-root content stayed untouched, partial outputs stayed unserved, and resources were reclaimed. During operations, watch for orphan data and parser behavior shifts after updates.

Applied exercise: a data-import portal accepts multi-tenant archives and produces case bundles for users to re-download. Write requirements for entry names, object types, expansion limits, nested archives, quarantine, publication, and failure cleanup. For each requirement, state risk, architectural enforcement point, and evidence sufficient to prove no out-of-root writes or incomplete bundle delivery occur.
