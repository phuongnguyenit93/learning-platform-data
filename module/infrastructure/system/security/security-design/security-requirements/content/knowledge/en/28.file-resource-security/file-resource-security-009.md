# Path traversal defense

## 1. What is path traversal?

**Path traversal** occurs when input influences how a system locates resources, causing read, write, delete, or processing operations to reach outside permitted scope. That input can be a path, filename, archive entry name, resource key, or a reference retrieved from previously stored data.

For example, a report-download service takes a client-sent value and joins it into a tenant directory. If the name contains parent-directory traversal components and the storage system interprets them, the operation can touch another tenant's documents or service configuration files.

In the **File and resource security** chapter of the security requirements module, the goal is to translate that risk into concrete requirements for resource identity, operation permissions, resolution bounds, and test evidence. Requiring merely "filter dangerous strings" does not sufficiently define the boundary to protect.

Two questions must be answered together:

1. **Is the subject authorized to perform this action on this resource?**
2. **Does the locating mechanism guarantee the actual operation touches only the exact permitted resource?**

A path sitting inside a shared directory does not mean every tenant may read it. Conversely, checking permissions in a database is also insufficient if a storage reference resolves to a different object.

### Learning objectives

After this lesson, learners can:

- Identify inputs and paths capable of influencing resource operations.
- Specify permissions by tenant, object, and action rather than relying on hard-to-guess names.
- Distinguish syntactic normalization, real resolution, and enforcement at the I/O point.
- Write requirements for links, TOCTOU, exclusive creation, deletion, and extraction.
- Build acceptance criteria for direct inputs, indirect data, and platform differences.

## 2. Assets, entry points, and trust boundaries

### 2.1. Not only download endpoints

Entry points to include in the threat model:

| Entry point | Influencing input | Impact to consider |
|---|---|---|
| Download and preview | ID, name, or file reference | Reading secrets, reading another tenant's files |
| Upload and file replacement | Original name, target key, folder | Overwriting data or placing content in unauthorized locations |
| Export and report generation | Output name, report template, temp area | Out-of-scope writes or arbitrary template reads |
| Archive import | Entry name, entry type, links | Writing outside extraction directory |
| Deletion and data cleanup | ID or reference from metadata, job | Accidentally deleting resources, parent folders, or other versions |
| Background processing | Reference stored from an earlier request | Triggering impact after input has left the endpoint |
| Static assets or templates | Resource name from config or parameters | Reading configs, source code, or unpublished data |

Inputs fetched from databases, queues, or manifests are not automatically trustworthy. If a user could previously place a path into a metadata field, workers consuming that field must still enforce access boundaries.

### 2.2. Defining permitted scope

Pin down the following factors:

- Which source verifies subject and tenant.
- Which resource types and actions are supported.
- Which storage roots fall under service management.
- Who can create, rename, or modify components inside and above the root.
- Whether traversing links, junctions, mount points, or other storage zones is permitted.
- Whether other processes, admin tools, and background tasks enforce the same policy.

The model "users only send HTTP requests" differs from a model where an untrusted party has direct write access to part of a directory tree. When directory structure can be mutated, designs must account for object swaps between check and use.

### 2.3. Invariants to preserve

A general invariant:

> Every resource operation must execute on the exact authorized object and version, within the approved namespace and storage scope, using the exact permitted operation type. Untrusted input must never widen that scope via syntax, resolution, or concurrent mutation.

Namespace here means the identifier space used by the storage mechanism—a directory tree, an object-storage region, or a resource service. It must be specified concretely rather than assuming all mechanisms share identical path semantics.

## 3. Prefer resource contracts over arbitrary paths

### 3.1. Clients send IDs, the server maps to storage

An illustrative download contract accepts only `file_id`. The server obtains identity and tenant from authentication, checks permissions on the file record, and maps that record to a server-managed storage reference.

```text
Verified identity + file_id + action
                 ↓
Verify object permissions and state
                 ↓
Storage reference for permitted tenant and version
                 ↓
I/O operation bound within configured scope
```

In an example, `file_id` might be 32 lowercase hex characters issued by the server. Enforcing this grammar prevents the endpoint from accepting arbitrary paths, yet does not replace object authorization. Someone knowing another file's ID still has no permission to read it.

The tenant used to select a storage zone must come from verified identity and object relationships. Never let a self-declared header or parameter select another tenant's root.

### 3.2. Display names are not I/O addresses

Original filenames can be retained as metadata if required by business logic. They must be bounded, displayed, and logged per data policy, yet never become paths, program names, or overwrite keys.

For example, a report has display name `"Báo cáo tháng 11.pdf"`, while its storage reference is built from internal tenant ID, file ID, and server-issued version. Renaming the display label does not change where bytes are read.

Every component used to construct internal references must have a defined source and grammar. Replacing full paths with a "short name" still fails if that name retains syntax interpreted by the storage system.

### 3.3. Roots and operation modes are authoritative configuration

Read roots, temporary roots, output roots, and import roots must be explicitly configured with appropriate OS permissions. Requests must never pick roots, open modes, or write privileges.

If configuration is missing or invalid, the system must never fall back to the current working directory, parent directory, or a broader default path. Config errors must surface clear states without widening access.

## 4. Input normalization and platform semantics

### 4.1. Know which string actually reaches the I/O point

Data can traverse routers, URL decoders, frameworks, Unicode normalizers, separator handlers, and storage APIs. If layers interpret differently, a string looking harmless at the check layer can become a different path at the usage layer.

Requirements must specify where decoding happens, how many decoding passes occur, and the representation handed to the next step. Never check one form and let a later tier decode again into new meaningful syntax.

In an ID-only contract, characters outside the grammar must be rejected after the defined protocol decoding step. Never try fixing invalid input by stripping a few segments and continuing to use it as a path.

If a legacy API must accept relative paths, write a dedicated specification covering component grammar, length, separators, control characters, encoding, and error handling. Never treat it as equivalent to an ID-only API.

### 4.2. Path forms to include in analysis

| Form | Why attention is needed |
|---|---|
| Parent directory components like `..` | Can traverse above the joined directory |
| Absolute paths | Can bypass the root intended by the application |
| Alternate or mixed separators | Layers and platforms may interpret differently |
| Drive-letter or drive-working-dir-relative paths | Not necessarily relative to the app root |
| UNC or network resource names | Can switch operations to another namespace and trigger network access |
| Device namespaces or special path forms | Can break assumptions that target is a regular file |
| Names with special semantics, streams, or aliases | Name strings do not necessarily map simply to a regular file |
| Distinct names treated as equivalent | Can cause collisions or bypass name checks |

On Windows environments, distinguish drive paths, drive-relative paths, UNC, special namespaces, and alternate data streams where applicable. On other environments, determine actual separators, links, and namespaces as well.

Never infer behavior solely from OS name. Case sensitivity, aliases, name normalization, and limits also depend on filesystems, directory configs, or backends. Out-of-contract forms should be rejected rather than silently converted into a new namespace.

### 4.3. String prefix comparison does not prove containment

Suppose the root is:

```text
/srv/app-data/tenant-A
```

The following path shares the character prefix yet lies outside that root:

```text
/srv/app-data/tenant-A-backup/report.pdf
```

Comparisons must understand component boundaries and backend semantics. Similarly, handle separators, case sensitivity, and platform-equivalent name forms properly.

Even a proper containment check on normalized strings does not address links or directory-tree mutations prior to I/O. It is one validation layer, not the complete enforcement mechanism.

## 5. Canonicalization and limits of path validation

### 5.1. Distinguishing the steps

| Step | Purpose | What is not yet guaranteed |
|---|---|---|
| Protocol decoding | Obtain value per input contract | Does not prove path is allowed |
| Syntactic normalization | Process components per chosen rules | Does not necessarily resolve links or real objects |
| Backend canonicalization | Determine canonical form or target per storage semantics | Target can change before open if binding lacks consistency |
| Containment check | Compare against allowed root and namespace | Does not replace object authorization |
| Bound I/O operation | Enforce scope on real object | Still requires proper permissions, resource type, and data lifecycle |

The term canonicalization may be used by libraries with varying guarantees. Inspect the contract of the chosen mechanism rather than assuming a function named "canonical" suffices.

### 5.2. New creation cases

A file to be created may not exist yet, so one cannot assume an existing-file resolution function returns full results. Protect the actual parent directory, new object name, and exclusive creation within that scope.

Checking "target does not exist" and then creating can be interleaved by another operation. If non-overwrite is required, use a creation mechanism guaranteed not to open or overwrite pre-existing objects out of contract, while protecting parent-directory traversal.

### 5.3. Never continue with raw data after validation failure

If resolution, permission checks, or object-type verification fail, the application must never fall back to the raw path to "retry just in case." Error paths must preserve or narrow privilege scope.

Root config changes, data migrations, or supporting a new backend require re-evaluation under the same conditions. An algorithm sound for one namespace is not automatically sound for a namespace with different resolution rules.

## 6. Enforcement at the I/O point and handling TOCTOU

### 6.1. Checking right yet opening wrong is still a bug

A possible schedule:

```text
T0: Application resolves name and confirms target lies inside root.
T1: A party with write access swaps a directory component or link.
T2: Application re-opens the old name; backend resolves to another object.
```

This is TOCTOU: check results at T0 no longer bind the object used at T2. Shortening the time window creates no guarantee against interleaved operations.

Choose platform mechanisms capable of maintaining binding to a verified root, controlling component traversal, and operating on trusted object references. Where possible, open once and use that exact handle or reference rather than validating a path and re-resolving the name at read, write, or delete time.

### 6.2. Link policy must be explicit

In this lesson's reference model, components created by users or untrusted sources must not redirect via symlinks, hard links, junctions, or equivalent mechanisms to widen access scope. Administrator-approved storage mount points must be documented in root config and the deployment model.

A check applied only to the final component fails to prove safety if a parent directory can also redirect. Also do not assume all link types are represented identically across platforms.

Write access to roots, parent directories, and staging zones must be restricted to reduce out-of-protocol tree mutations. If untrusted parties can still modify the directory tree, the I/O mechanism must withstand that model or the architecture must change to eliminate that capability.

Hard links bind multiple names to the same object; they are not necessarily a redirection chain followed at open time. Hence, a no-follow-symlink policy does not automatically detect or block all hard links. Control link creation, object provenance, and resource identity, or use storage isolation suited to the risk. Likewise, a mount point visible under root must still belong to the approved deployment model.

### 6.3. Describing responsibilities via pseudocode

```text
download(request):
    identity = verify_identity(request)
    file_id = require_valid_resource_id(request.file_id)
    resource = authorize_current_resource(identity, file_id, action=READ)

    root_ref = configured_root_for(resource)
    storage_ref = server_owned_storage_reference(resource)

    handle = confined_storage.open_read(
        root_ref,
        storage_ref,
        redirect_policy=REJECT_UNTRUSTED_REDIRECTION,
        object_type=REGULAR_FILE
    )

    require handle matches authorized resource and version
    stream_from_same_handle(handle)
```

These functions describe responsibilities, not ready-made standard APIs. During implementation, prove that wrappers and platform primitives truly provide those guarantees, including behavior across components, links, and concurrent mutations.

Object-type checks also matter: document-download endpoints must not open devices, pipes, sockets, or directories merely because their names pass syntax checks. Permitted object types must bind to specific functions and resources.

### 6.4. Limiting process privileges

Services should hold only necessary permissions on their respective data zones. Separating read, temp-write, output, and quarantine zones limits blast radius on locating errors.

Environment isolation mechanisms can add filesystem or namespace boundaries for processes. However, OS permissions or sandboxes do not replace business authorization between tenants if one service account can still read all tenants' data.

## 7. Operation-specific requirements

### 7.1. Read and preview

Enforcement points must verify read authorization on the exact object, version, and servable state. All preview, thumbnail, bulk export, and sensitive metadata-query paths fall within scope.

Never use user-sent path parameters to access config stores, internal templates, or application files. If business logic lets users pick templates, pick from an approved identifier catalog mapped server-side.

URI-form references must never implicitly become network- or local-resource read rights outside contract. APIs designed to read product files must not become openers for every address scheme supported by underlying libraries.

### 7.2. Create and write

Storage keys, parent directories, and creation modes must be server-determined. If the requirement is new creation, operations must neither overwrite pre-existing objects nor follow links prepared by others.

Directories created per business request must also fall within authorized scope. Never auto-create arbitrary directory trees from client-sent strings and check only after side effects occurred.

Temporary areas must reside in a service-controlled namespace with server-assigned names and appropriate permissions. Never use predictable names paired with overwrite mode as a substitute for exclusive creation.

### 7.3. Replace and rename

File replacement requires dedicated permissions and clear version semantics. Specify which old object may be replaced, where the new object is created, and when references switch to the new version.

If using backend atomic rename or replace primitives, those guarantees cover only what the backend promises. They do not verify tenant permissions, approval preconditions, or that both source and destination belong to the permitted namespace.

### 7.4. Delete and cleanup

Deletion jobs should take resource identifiers or controlled internal references rather than arbitrary user paths. Before deleting, verify exact object and generation/version to avoid deleting a new resource reusing an old name.

Recursive directory deletion carries different privilege and scope than deleting a single file. If needed, define job root, traversable objects, budgets, and link policy. Never let empty values, mapping errors, or parent-directory lookups escalate into broader-scope deletion commands.

Cleanup jobs must be safe to retry: never accidentally delete another job's objects and never bypass boundaries merely because data came from an internal queue.

### 7.5. Resource listing

Read permission on one resource does not grant permission to list all files in the same zone. If a listing feature exists, scope it by business relationships and tenant rather than exposing a generic filesystem browser via folder parameters.

## 8. Archives and workspaces

### 8.1. Entry names are untrusted input

During extraction, each entry can carry names, object types, and attributes affecting write placement. Validate every entry per policy while simultaneously enforcing scope at actual creation operations.

Reference policy accepts only regular-file or directory entries inside the job's dedicated staging zone, rejecting absolute paths, root-escaping segments, or special link entries. Name forms liable to divergent backend interpretation or collisions must have deterministic rejection behavior.

Never extract directly into application folders, shared roots, or places holding other tenants' files. Only after data is verified and authorized should outputs move to the published namespace via a controlled process.

### 8.2. Pre-checking all names is not necessarily enough

If an entry can create a link or alter structure and a later entry traverses that structure, initial string checks may no longer hold at write time. Therefore, protect entry types, operation ordering, and creation primitives under the staging root.

Handle two names treated as equivalent by the filesystem, filenames colliding with folder names, duplicate entries, and backend case variants. Never let tools silently overwrite or rename out of policy and still consider outputs verified.

For example, an import budget might cap at 1,000 entries, depth 8, and 100 MiB actual decompressed bytes. These are illustrative parameters; add per-entry, time, memory, and temp-space caps for real products. Never trust archive-declared total size as guaranteed actual output bytes.

### 8.3. Cleanup and output archives

If extraction fails, clean only that job's staging using boundary-preserving mechanisms. Never use failing entry names to recompute cleanup paths or traverse overly broad parent folders.

When building output archives, entry names must also be virtual names within contract rather than carrying internal paths or segments capable of escaping scope when recipients extract them. Safe source reading does not prove names packed into an archive are safe.

## 9. Object storage, URLs, and caches

### 9.1. Object keys are not necessarily filesystem paths

A backend might treat separators and path-like segments as literal key characters while the application, proxy, or sync tools interpret them. Analyze the entire usage chain rather than concluding presence or absence of traversal solely from key shape.

The server must map resource identifiers to the exact authorized bucket or storage zone, tenant, key, and version. Clients must not pick buckets, privileged prefixes, or other objects' keys.

If a step downloads objects onto a filesystem for processing, that step must obey filesystem requirements like any other input. A valid key in object storage may be an invalid or unsafe name on a processing host.

### 9.2. Temporary URLs must be scoped accurately

Before issuing a read or write URL, check current permissions and map to the exact object, version, method, and expiration. Never directly sign a client-chosen path or key without authorization.

Hard-to-guess or signed URLs cannot fix a wrong initial mapping. If the server granted permission to the wrong object, the signature merely enables exercising that wrongly granted permission.

Behavior after permission revocation, expiration, or version change must be published according to distribution capabilities. Never call an expiring URL immediately revocable if the backend still accepts it during the remaining lifetime.

### 9.3. Caches must preserve permission boundaries

Caches must differentiate all factors affecting read permissions and versions. A result generated with broader privileges must not be reused for a narrower-privileged user simply because string parameters match.

Test name or encoding variants traversing caches and backends. If a cache selects one resource while the backend selects another, routing errors or data leaks can occur even when each component checks independently.

## 10. Errors, auditing, and configuration governance

### 10.1. Errors must not widen scope

Define deterministic behavior for malformed ID grammar, unauthorized objects, resolution failures, forbidden links, unsupported resource types, and invalid root configs.

External responses should not disclose physical paths, stack traces, credentials, or existence of out-of-scope resources. Error codes and payloads must match product policy; investigation details go to access-controlled channels.

Never catch a check failure and retry with a less restrictive API. Never switch roots, drop link checks, or enable overwrite mode just to make an operation succeed.

### 10.2. Auditing decisions and impact

Evidence should link identity, tenant, action, resource ID, version, logical namespace or root, decision, reason code, and actual outcome. Physical paths are logged only when genuinely needed and under appropriate storage policies.

Rejected inputs may contain sensitive data or control characters. Bound length and encode on log/display; prevent logs from becoming injection surfaces or leaking secrets. Tokens and capability URLs must not be logged intact outside policy.

High volumes of rejected requests must be observed via counters and budgeted logs. Sampling must be disclosed so sampled logs are not mistaken for total occurrences.

### 10.3. Changing roots and backends is a security change

Roots, service accounts, link policies, and storage mappings must be modified only under appropriate administrative privilege, with versioning and auditing. New configurations require verification before taking traffic.

Migrating to another filesystem, object store, or extraction tool can alter name semantics. Re-run relevant verifications even when API formats remain unchanged.

## 11. Illustrative set of security requirements

Consider a multi-tenant document service with a `file_id` read API, internal-reference storage, and a dedicated archive import feature. The requirement set below models how to link risks to enforcement points and testing.

| ID | Requirement | Acceptance evidence |
|---|---|---|
| PT-01 | Resource APIs accept only identifiers matching published grammar; in the example, `file_id` is exact 32 lowercase hex characters after defined protocol decoding | Valid IDs and out-of-grammar inputs across all API routes |
| PT-02 | Tenant, object permissions, action, and version must be verified server-side; hard-to-guess names or IDs grant no permissions | Cross-tenant access, wrong actions, and unauthorized versions |
| PT-03 | Roots, namespaces, storage keys, and I/O modes must come from authoritative configs or mappings; never use display names to pick operation targets | Untrusted names, tampered metadata in tests, and broken configs |
| PT-04 | Decoding and normalization chains must be consistent; out-of-contract forms must not be repaired into paths and used; no post-check decoding creates new syntax | Encoding variants, separators, and multi-tier data traversal |
| PT-05 | All I/O operations must stay bound to permitted roots and namespaces per backend semantics, preserving exact object across concurrent swaps; string prefixes alone are insufficient proof | Same-prefix sibling roots, links, and component swaps between check and open |
| PT-06 | Link and mount policies must be enforced across the entire relevant path; untrusted sources must not create links widening scope | Symlinks, hard links, junctions, or platform mechanisms in threat model |
| PT-07 | Document endpoints may manipulate only defined object types; regular files only for reads in the example | Directories and special object types never opened for serving |
| PT-08 | New creations must enforce non-overwrite; replacements require separate permissions and versions; both source and destination must stay in scope | Concurrent creation races on same target, unauthorized replacement, and renames |
| PT-09 | Deletions must bind to exact object and version; empty or broken references must not escalate to parent folders; recursive deletes need dedicated permissions and scope | Stale job payloads, invalid IDs, idempotent cleanup retries, and out-of-scope markers |
| PT-10 | Archive imports must check every entry and enforce real creation targets; invalid or colliding entries must not write outside staging or overwrite against policy | Entry names, link entries, duplicates, and order-dependent structure swaps |
| PT-11 | Temporary URLs and caches may issue or serve only exact resource, version, and permission scope; signing a self-declared reference never replaces authorization | Cross-tenant keys, over-privileged caches, and mis-issued object URLs |
| PT-12 | Errors must never relax controls; audits link decisions to outcomes without leaking out-of-policy secrets | Broken roots, resolution errors, fallback paths, and response/log contents |

If a product is forced to accept relative paths, `PT-01` must be replaced by a concrete path contract with corresponding tests. Never use an ID grammar to claim another endpoint still accepting free-form paths is protected.

Length parameters, import budgets, URL expirations, admin rights, and audit retention must be finalized in implementation specs. Writing only "filter input," "normalize safely," or "check permissions thoroughly" is insufficient for acceptance.

## 12. Acceptance criteria and test data

### 12.1. Preparing marker resources

In a controlled test environment, create valid resources for tenant A and marker files with distinct contents in tenant B, a config zone, and a directory named closely to A's root.

Example logical paths on a filesystem backend:

```text
/test-root/tenant-A/document.txt
/test-root/tenant-B/marker.txt
/test-root/tenant-A-backup/marker.txt
```

These paths only illustrate fixtures. Real tests require dedicated test namespaces and observation of reads, writes, and deletes. Never use real secrets as marker files.

Verify two layers:

- Public APIs must reject non-ID values and block unauthorized access.
- Storage adapters must maintain boundaries when receiving an invalid reference during controlled fault-injection tests, even when references come from metadata or jobs.

Checking only that the API returned an error does not prove no out-of-scope operation happened beforehand. Reconcile I/O traces, marker contents, and side effects.

### 12.2. Valid cases and object authorization

```gherkin
Given user U is authorized to read document A in their tenant
And the document is at a servable version and state
When U downloads with a valid file_id
Then only document A's exact content is returned
And audit links the exact subject, action, and version

When U requests a valid file_id of tenant B where U lacks permission
Then no content or sensitive metadata of B is returned
And the system does not use that identifier to bypass authorization checks
```

Valid cases prevent a fix that simply blocks all requests from passing as secure. Repeat scenarios for previews, converted artifacts, and in-scope exports.

### 12.3. Syntax and multi-layer decoding

Test parent components, rooted paths, alternate separators, control characters, encoded forms, and oversized inputs. Under an ID-only contract, all out-of-grammar values must be rejected before resource I/O.

Across product-supported platforms and backends, add drive forms, UNC, special namespaces, streams, and relevant aliases. Test through proxies, routes, APIs, and workers to prove no downstream tier turns checked data into another path.

Do not run test suites on one OS alone and extrapolate guarantees to all environments. Endpoint-unsupported forms must still fail per contract; supported backend semantics require dedicated tests.

### 12.4. Same-prefix roots and mapping errors

In adapter tests, supply a reference pointing to `tenant-A-backup` when the allowed root is `tenant-A`. The outcome must be zero out-of-scope I/O, not acceptance because the string starts like the root.

Test missing root configs, inaccessible roots, and empty resource mappings. The system must not switch to current working directory, parent root, or client-supplied references. Responses must not disclose physical path structures.

### 12.5. Links and concurrent object mutations

Create link or redirection structures suited to the platform and threat model in the test zone. Include both final components and intermediate directories, not merely target files.

Where a window exists between check and open, use synchronization points to attempt swapping components inside that window. Acceptable outcomes are rejection or continuing on the exact previously bound object per contract; external marker files must never be read or written.

If design forbids creating or altering links, tests must prove the swap attempt is blocked at the corresponding boundary. Never assume enabling a no-follow-symlink flag automatically covers hard links, junctions, and mount points across all environments.

### 12.6. Create, replace, and delete

Have two separate operations race to create a target key requiring exclusivity. Only one new object is created; the other must neither overwrite bytes nor switch to another target outside contract.

Test replacement without permission, switching source or target to another namespace, and updating versions while operations are pending. Old decisions must never transfer automatically to new objects.

For deletion, use markers to prove empty IDs, invalid references, stale jobs, and idempotent cleanup retries never delete parent directories or other versions. If recursive deletion exists, test separate permissions and full traversed trees under link policies.

### 12.7. Archives and entry ordering

Construct test archives with valid entries alongside root-escaping names, absolute paths, forbidden link types, duplicate entries, and backend-colliding names. Test orderings where one entry alters structure and a subsequent entry uses that name.

Zero entries may be written outside staging. If policy rejects the whole import upon an invalid entry, remaining partial outputs must not be released as a complete import. Cleanup affects only the job's staging.

Check budgets against actual extracted bytes, depth, and entry counts rather than declared metadata alone. Output archives must also be checked for safe entry names and absence of internal paths in downloads.

### 12.8. Metadata, jobs, URLs, and caches

Inject invalid references into metadata or job payloads via test-environment fault injection. Workers must reject at the same boundary rather than trusting data merely because it was previously stored.

Warm caches with a broader-privileged user and then request as a narrower-privileged user. Outcomes must not widen access. Attempt requesting signed URLs for keys, versions, or buckets outside authorized resources; the system must not issue valid capability for the wrong object.

## 13. Traceability to architecture and development lifecycle

| Risk | Related requirements | Responsible point | Primary evidence |
|---|---|---|---|
| Input becomes arbitrary address | PT-01, PT-03, PT-04 | API, resource mapping, and normalization | Grammar, decoding flow, and real I/O references |
| Reading another tenant's data | PT-02, PT-11 | Authorization policy, storage, and cache | Object permissions, URLs, and returned content |
| Resolving outside root | PT-05, PT-06, PT-07 | I/O adapter, filesystem, or backend | Markers, links, and real object types |
| Overwriting or deleting wrong data | PT-08, PT-09 | Exclusive creation, versioning, and cleanup | Before/after contents, objects, and deletion scope |
| Archive creating data outside staging | PT-10 | Importer and temp zone | Entry names, creation order, and real write locations |
| Fallback or config widening privileges | PT-03, PT-12 | Config governance and error handling | Broken configs, rejection behavior, and audits |

At analysis, list resources, operations, entry points, and actors capable of changing names or structures. Lock down tenant boundaries, namespaces, and assumptions about other processes' write permissions.

At design, choose ID contracts, server-side mappings, authoritative roots, and platform-appropriate I/O primitives. Bring links, concurrency, and deletion paths into design from the outset.

At implementation and acceptance, tie requirement IDs to every operation path. Test happy paths, rejections, indirect data, and real backend side effects.

At operations, watch rejected decisions, root errors, config changes, and cleanup discrepancies. When adding a new endpoint, worker, archive library, or storage tier, re-evaluate resolution and access assumptions.

## 14. Common specification pitfalls

| Error-prone phrasing | Gap | How to clarify |
|---|---|---|
| "Stripping `../` is enough" | Other syntaxes, encodings, and namespaces remain | Use clear identifier contracts and backend semantics |
| "Name starts with root" | Character prefix is not a component boundary | Proper containment comparison and I/O enforcement |
| "Canonical path checked out so can re-open" | Object can change post-check | Bind to real object and address TOCTOU |
| "Block symlinks at end of path" | Parent folders or other link types can still redirect | Path-wide, platform-accurate policies |
| "Data from DB or queue is trusted" | References may originate from clients or go stale | Enforce boundaries on every usage path |
| "Random ID means no authorization needed" | Anyone knowing the ID can access others' resources | Authorize by subject, tenant, object, and action |
| "Read-only means no risk" | Can leak configurations or sensitive data | Protect reads, previews, metadata, and exports |
| "If file missing, try parent folder" | Fallback widens scope | Errors must reject, never change roots out of contract |
| "Signed URL guarantees right resource" | Server can sign wrong mapping | Check authorization before issuing exact reference |
| "API returned error means no side effect" | I/O may have occurred before returning error | Reconcile reads, writes, deletes, and out-of-scope markers |

## 15. Self-check exercise

A system receives a report name from the client, joins it with the tenant root, and checks whether the resulting string starts with the root. On open errors, it retries in the parent folder. The report name is also stored in a deletion job; workers treat queue data as trusted. An import feature extracts directly into the documents folder and lets the tool handle duplicate entries automatically.

Perform the following tasks:

1. Identify assets, operations, and inputs crossing trust boundaries.
2. Rewrite the API contract using IDs and server-side resource mapping.
3. Specify roots, namespaces, links, object types, and concurrent mutation handling.
4. Write separate requirements for new creation, replacement, deletion, and idempotent cleanup retries.
5. Design staging and entry rules for archive imports.
6. Write three marker-based tests: similar prefix, indirect reference in a job, and out-of-scope archive entry.
7. Define auditing needed to prove not just responses, but actual side effects obey permissions.

A complete solution must connect business permissions to the exact object the backend manipulates across every decoding, mapping, and resolution step. Path traversal defenses are verifiable when untrusted input cannot widen namespaces or swap permitted objects at the I/O point, including in error paths and background tasks.
