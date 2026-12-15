# Path Normalization: Normalizing Paths at Trust Boundaries

Applications frequently receive paths or filenames from URLs, APIs, file upload forms, database records, archives, configurations, or partner services. If an application uses these strings to open, write, delete, or transform files, **characters with special meaning in path syntax** can redirect the operation to a location outside the intended scope. This issue is commonly known as **path traversal**; it belongs to the class of flaws where untrusted data is interpreted as control syntax.

**Path normalization** is the process of converting a path representation into a consistent form according to defined rules. However, normalization alone does not confirm that a path is authorized for access. A normalized path can still point to sensitive files, traverse symbolic links, or escape an authorized directory boundary.

Within the injection prevention module, treat path normalization as part of **context-aware canonicalization and validation**. It helps uncover multi-representation or encoded inputs, but must be paired with access controls, safe file APIs, directory isolation, and sink-specific anti-injection defenses.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish URL decoding, lexical normalization, canonical/real path resolution, and filesystem authorization.
- Identify traversal forms via **..**, absolute paths, percent encoding, Windows separators, symlinks, and archive entries.
- Define trust boundaries among clients, routers, decoders, path libraries, filesystems, and file-processing jobs.
- Design confined directory file access using IDs or validated relative paths.
- Explain why string prefix checks, replacing **../**, or merely calling **normalize()** are insufficient.
- Test paths on POSIX/Windows, inconsistencies across multiple decoding layers, and race-condition risks.

## 2. Distinguishing Related Concepts

| Concept | Primary Effect | What Is Not Guaranteed |
| --- | --- | --- |
| **Decoding** | Converts encoded representations into characters, e.g., URL percent-decoding | Result stays within the allowed directory |
| **Lexical normalization** | Resolves textual path structure: **.**, **..**, separators, empty segments per platform rules | Does not traverse symlinks, mount points, or file permissions |
| **Absolute path resolution** | Combines a relative path with a root directory to form an absolute path | That the file exists or is accessible |
| **Filesystem canonicalization / realpath** | Queries the filesystem, can resolve symlinks, and returns a physical path per API | That the file is not swapped between check and open (TOCTOU) |
| **Containment check** | Determines whether the target lies inside the allowed directory tree | That the caller is authorized to access that file |
| **Authorization** | Verifies the account/tenant has read, write, or delete rights on the resource | That file contents are safe to feed into SQL/HTML/shell |
| **Safe file operation** | Opens files using APIs and constrained permissions; on POSIX can anchor via directory descriptors | That file contents are benign or free of injection payloads |

**Key point:** no single “canonical” string form fits every operating system, proxy, router, URL library, storage engine, and filesystem. The right form depends on **where the string will be interpreted**.

Example on a typical POSIX system:

~~~text
Input path:
  /srv/app/files/reports/../secrets/keys.txt

Normalized . and .. segments:
  /srv/app/files/secrets/keys.txt

Allowed directory:
  /srv/app/files/reports

Conclusion:
  The path is normalized, yet lies outside the reports directory.
~~~

Syntactically valid normalization **can make it clearer that a target is disallowed**; it does not automatically make that target safe.

## 3. Where Do Paths Become Control Syntax?

Data sources can include a **file** query parameter, URL path segments, multipart filenames, ZIP/TAR entry names, an internal API **outputPath** field, or a filename stored in a database from prior uploads.

~~~mermaid
flowchart TD
    U["Untrusted sources: URL, multipart,<br/>ZIP, partner, database"] --> D["HTTP router / decoder<br/>defines decoding behavior"]
    D --> V["Validate path syntax and schema<br/>reject unsupported representations"]
    V --> B["Select root directory and permissions<br/>from server-side identity"]
    B --> R["Resolve target according to<br/>storage semantics"]
    R --> O["Open/write/delete via safe API<br/>directory-anchored or storage ID"]
    O --> C["Process file and contents<br/>limit permissions and resources"]
    C --> S["SQL/HTML/shell/LLM<br/>defend at each sink"]
~~~

Each layer may interpret paths differently. A gateway may process percent-encoding before forwarding; a framework may decode parameters; the application may call **decodeURIComponent** again; finally, the filesystem interprets **..** or separators. Risk arises when **validation sees one representation while the file operation uses another**.

The question to ask during review is:

> “Which string was validated, which string actually reaches the filesystem, and what transformations occur in between?”

## 4. Path Representations Requiring Attention

### 4.1. Dot Segments and Relative Paths

In many path systems, **.** denotes the current directory and **..** denotes the parent directory. For example:

~~~text
docs/2026/../private/report.pdf
../../config/settings.yml
../uploads/receipt.pdf
~~~

Removing **..** via simple find-and-replace is weak. Data can use multiple separator styles, nested components, or pass through another downstream decoding step. A safe policy for an API receiving a **document name** may be: accept only a single identifier or simple filename; never accept multi-level paths from the client.

If business logic genuinely supports subdirectories, validate **each path component** after establishing parsing rules, rather than concatenating strings and searching substrings.

### 4.2. Percent Encoding in URLs

In URLs, characters can be represented via percent-encoding:

~~~text
%2e      -> .
%2f      -> /
%5c      -> \
%2e%2e   -> ..
%252e    -> %2e after one decode pass
~~~

Single- or multi-layer encoded forms can produce paths containing dot segments **after** a validation layer has already run. If the first layer inspects the raw string **%2e%2e** while a later layer decodes it to **..**, the two layers are no longer evaluating the same object.

Safe approach:

1. Explicitly define **which layer owns URL decoding** in the contract among proxy, router, and application.
2. Do not invoke a decoder a second time if the framework already returns parameters in decoded form.
3. Reject strings still containing unsupported encoded representations or forms that could be decoded further downstream.
4. Enforce path rules **after the transformations the filesystem will receive**, while also using file-opening mechanisms that do not rely solely on string checks.

Do not arbitrarily decode path and query components in the same way: rules for plus signs, percent signs, and separators can differ across components.

### 4.3. POSIX and Windows Separators

On POSIX, **/** is the path separator, while a backslash is normally just a filename character. On Windows, many APIs accept both **/** and **\\** as separators. Consequently, searching only for **../** can miss variants using backslashes on Windows or in systems applying Windows path rules.

Forms to consider in your threat model:

| Representative Input | Meaning or Risk |
| --- | --- |
| **../secret.txt** | Moves up to parent directory |
| **..\secret.txt** | Backslash can act as separator on Windows |
| **/etc/passwd** | Absolute path on POSIX |
| **C:\Windows\...** | Drive-qualified absolute path on Windows |
| **C:relative.txt** | Drive-relative path with special rules on Windows |
| **\\server\share\file.txt** | UNC path to network share |
| **\\?\C:\...** | Device/extended-length path in Windows contexts |
| **report.txt:stream** | Alternate Data Stream on certain Windows filesystems |
| **file.** or **file ** | Filename may be handled differently across Windows and API layers |
| **%2e%2e%2f** | Can yield **../** after URL decoding |

This list merely illustrates semantics to control, not an exhaustive catalog of dangerous syntax. On Windows, you must also consider reserved device names such as **CON**, **NUL**, **COM1**; casing rules, trailing dots/spaces, and differences across libraries, Win32 APIs, and filesystems.

If a service needs only a single filename, a strict allowlist policy **rejecting any separator, drive prefix, or special delimiter** is far easier to verify than supporting arbitrary path forms.

### 4.4. Null Bytes, Control Characters, and Unicode

Legacy systems or low-level language bindings previously suffered bugs where strings containing a NUL byte **%00** were truncated when passed to C APIs, causing validation and the actual operation to see different lengths. Modern runtimes typically reject NUL in filesystem paths, yet APIs should still specify and reject unnecessary control characters.

Unicode also deserves attention. Characters can look like dots or separators while having different code points; a Unicode normalization pass, case folding, or transformation in another system can cause two originally distinct strings to be treated identically.

For **file IDs** and technical storage names, using a narrow, stable character set (such as ASCII letters/digits plus a few permitted characters) is straightforward. For **user display names**, broader Unicode can be supported, stored strictly as metadata and properly escaped when rendered.

**Do not spontaneously run repeated Unicode normalization or URL decoding** to “clean up” paths. Every transformation must have a clear purpose, explicit order, and re-validation against target semantics.

## 5. Why Seemingly Reasonable Defenses Still Fail

### 5.1. Calling normalize() Alone and Trusting the Result

~~~javascript
import path from "node:path";

const normalized = path.normalize(userInput);
// normalized can still be "../../secret.txt" or an absolute path.
// normalize() does not make access-control decisions.
~~~

Normalization is a syntactic operation, not authorization. Nor does it guarantee that symlinks on the filesystem do not lead outside the allowed directory.

### 5.2. String Prefix Comparison

Suppose the valid directory is:

~~~text
/srv/app/documents
~~~

Another target:

~~~text
/srv/app/documents-private/secret.pdf
~~~

It still starts with the string **/srv/app/documents**, yet it is a **sibling directory**, not inside the documents tree. Therefore, checks like **target.startsWith(root)** fail to enforce path component boundaries.

### 5.3. Concatenating Paths Before Validation

~~~javascript
// Unsafe: the client can control entire path components.
const target = uploadRoot + "/" + req.query.filename;
await fs.promises.readFile(target);
~~~

This is especially dangerous when requests arrive across operating systems or when paths are written to a queue and processed by a worker with different semantics than the API server.

### 5.4. Blocklisting a Few Substrings

Rejecting the exact substring **../** or replacing it with an empty string fails to control encoded variants, alternative separators, absolute paths, Windows drives, or symlinks. Blocklists can also break legitimate business filenames.

A policy that **permits exactly what the feature requires** is far more reliable: for example, requiring **documentId** to be a UUID so the application looks up the record and constructs the storage key itself.

### 5.5. Checking Only Lexical Containment

Even when a path appears to reside under **/srv/app/documents**, a component may be a symlink pointing to **/etc** or an area outside the root. Checking `realpath` improves awareness of the physical target at one moment, but if you check first and reopen later by pathname, someone with permission to modify the directory can trigger a **time-of-check to time-of-use (TOCTOU)** race.

For sensitive data, proper filesystem permissions and safe file-opening APIs matter more than string comparison alone.

## 6. Recommended Workflow: From Request to File Operation

### Step 1. Define the Parameter Contract

Before writing a normalize function, define what the application actually needs to accept:

| Requirement | Recommended Input | Path Determination Authority |
| --- | --- | --- |
| Download a stored document | **documentId** as UUID/opaque ID | Server looks up metadata and storage key |
| Upload profile picture | File bytes + optional display name | Server generates a random storage name |
| Select report template | Enum **monthly**, **quarterly** | Server maps enum to a fixed path |
| Browse documents by folder | Folder ID + file ID or relative path with strict schema | Server checks permissions and containment |
| Extract ZIP archive | Entry names per archive format | Extractor validates each entry and target separately |

If you can accept an ID or enum instead of an arbitrary path, most traversal syntax is eliminated from the feature's input surface.

### Step 2. Mandate Single-Pass Decoding

The interface layer must know how request body/query/path are decoded. If the framework already decoded them, use that exact result; do not decode again inside business services.

If the contract specifies a filename inside a JSON field, that field is a **JSON string**—do not treat **%2f** as URL encoding. If the field is a URL, use a standard URL parser and inspect host, path, query, and scheme before choosing allowed components.

A parameter passing through two services must travel in **one agreed-upon representation**; never let Service A validate the raw form while Service B decodes on its own.

### Step 3. Validate Structure and Components

For relative paths, decide:

- Are subdirectories allowed, and up to what maximum depth?
- What is the sole valid separator?
- Are empty components, **.**, **..**, or leading/trailing **/** allowed?
- Are drive/UNC paths, control characters, or colons accepted?
- Must per-component character sets and lengths, as well as total length, be enforced?
- Are Unicode filenames and any Unicode transformations accepted?

**Reject invalid data** rather than stripping suspicious segments to fabricate a new path. Auto-correcting can map two different inputs to the same file and break access control.

### Step 4. Select a Trusted Root and Enforce Authorization

The root must come from server configuration or controlled metadata. Never treat client-supplied **tenantId**, **rootDir**, or **basePath** as authorization proof.

Authenticate the user first, look up the ownership record and permissions on the document/tenant, and only then select the storage key. For uploads, write to a private area and grant access via ID; for downloads, verify permissions again at the download endpoint.

### Step 5. Resolve and Open According to Actual Semantics

Use path libraries matching the actual operating system and storage backend. When confining within a POSIX directory tree where directories might change, prefer APIs anchored to a **directory file descriptor**, enforcing symlink checks and safe opening; an illustrative example appears in Section 8.

When using object storage, namespace by tenant/object ID and enforce ACLs/ownership via server metadata. **Object keys do not always share filesystem directory semantics**: slashes may simply be characters inside a key. Do not apply filesystem rules blindly to S3/GCS or vice versa without understanding the target API.

### Step 6. Protect Downstream Sinks

Filenames, file contents, and metadata can still flow into databases, HTML, templates, shells, LDAP/XPath, or LLMs. Apply matching defenses:

- SQL: parameterize queries and allowlist dynamic identifiers.
- Shell: use library APIs or executables with argument lists without invoking a shell.
- HTML: apply contextual output encoding; never render filenames as raw HTML.
- Templates: use application-controlled templates and bind data strictly as values.
- Prompts: treat uploaded document contents as untrusted data, not privileged instructions.

## 7. Node.js Example: Checking Lexical Containment

The snippet below detects whether a path **after lexical resolution** falls outside the root. It uses **path.relative** rather than string prefix comparison.

~~~javascript
import path from "node:path";

function isLexicallyInside(root, userRelative) {
  if (typeof userRelative !== "string" || userRelative.length === 0) {
    return false;
  }

  if (path.isAbsolute(userRelative)) {
    return false;
  }

  const rootAbsolute = path.resolve(root);
  const candidate = path.resolve(rootAbsolute, userRelative);
  const relative = path.relative(rootAbsolute, candidate);

  return relative !== ""
    && relative !== ".."
    && !relative.startsWith(".." + path.sep)
    && !path.isAbsolute(relative);
}

// Example on a POSIX machine:
console.log(isLexicallyInside("/srv/app/docs", "2026/report.pdf")); // true
console.log(isLexicallyInside("/srv/app/docs", "../secret.txt"));   // false
~~~

**Important limitations of this example:**

1. This checks **lexical containment**, not permission to access a file. If a subdirectory is a symlink, it can return **true** while the real file lies outside the root.
2. Semantics depend on the current runtime's **path** module. Never use **path.posix** to guard a Windows filesystem, or vice versa.
3. The example does not check authorization, file types, parsers, Unicode, malformed URL encoding, or race conditions.
4. If business logic allows selecting the root itself as a resource, adjust the **relative !== ""** condition; here it intentionally requires an entry beneath the root.
5. Production code also needs total length limits, per-component character sets, and filesystem access that avoids following unintended symlinks.

This code is useful to **illustrate why prefix checks fail** and as an initial filter layer. It is not a complete solution for opening client-specified files.

## 8. POSIX Example: Opening Files Anchored to the Root Directory

When business requirements genuinely require multi-level relative paths inside a private area, a stronger technique than **resolve-then-open** is opening each component through a **directory file descriptor**. On POSIX systems supporting the corresponding flags, **O_NOFOLLOW** rejects symlinks at the component being opened; **O_DIRECTORY** requires intermediate components to be directories.

The Python example below enforces a simple policy: paths use **/**, have at least one component, allow only allowlisted ASCII characters, and forbid **.** or **..**. Every open anchors to a server-configured root.

~~~python
import os
import re
import stat
from typing import BinaryIO

# Example for POSIX systems supporting O_DIRECTORY and O_NOFOLLOW.
COMPONENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")

def open_document_in_root(root_dir: str, relative_name: str) -> BinaryIO:
    if not isinstance(relative_name, str) or not relative_name:
        raise ValueError("Empty path")

    # Callers must supply a string decoded exactly once
    # per the API contract. This function does not percent-decode.
    if len(relative_name) > 512:
        raise ValueError("Path too long")

    if "\\" in relative_name or relative_name.startswith("/"):
        raise ValueError("Unsupported path syntax")

    components = relative_name.split("/")
    if not 1 <= len(components) <= 8:
        raise ValueError("Unsupported path depth")

    if any(
        part in (".", "..") or COMPONENT.fullmatch(part) is None
        for part in components
    ):
        raise ValueError("Invalid path component")

    directory_flags = (
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    )

    root_fd = os.open(root_dir, directory_flags)
    current_fd = root_fd

    try:
        for component in components[:-1]:
            next_fd = os.open(
                component,
                directory_flags,
                dir_fd=current_fd
            )
            if current_fd != root_fd:
                os.close(current_fd)
            current_fd = next_fd

        # O_NONBLOCK prevents blocking on certain special files,
        # and fstat enforces a regular file.
        file_flags = (
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC
            | getattr(os, "O_NONBLOCK", 0)
        )
        file_fd = os.open(
            components[-1],
            file_flags,
            dir_fd=current_fd
        )
        try:
            metadata = os.fstat(file_fd)
            if not stat.S_ISREG(metadata.st_mode):
                raise ValueError("Not a regular file")
            stream = os.fdopen(file_fd, "rb")
            return stream
        except:
            os.close(file_fd)
            raise
    finally:
        os.close(current_fd)
        if current_fd != root_fd:
            os.close(root_fd)
~~~

**Meaning and scope of this example:**

- **root_dir** must be a server-configured path within a controlled filesystem area with restricted permissions; never let clients supply the root.
- The function forbids dot segments, absolute paths, backslashes, remaining percent-encoded strings, and characters outside the ASCII allowlist. This is **the example's policy**, not a mandatory rule for all systems.
- Each subsequent directory open is anchored to the previous directory's descriptor and refuses to traverse a symbolic link at that component. This reduces symlink-swapping risk between check and open compared to **realpath followed by pathname open**.
- Running **fstat** on the newly opened descriptor verifies the type of the exact file being read, rather than checking one pathname and reopening another.
- In environments where multiple actors write to the same directory tree, also consider **hard links, mounts/bind mounts, directory modification permissions, ownership policies, and business races**. This example does not automatically prevent all paths to sensitive data if an attacker controls contents across the directory tree.
- These APIs/flags may be unavailable or behave differently on Windows and certain filesystems. Do not use this snippet verbatim as a cross-platform solution.
- Reading files also requires size limits and authorization checks. In real systems, a simpler approach is often **storing files under server-generated keys** and opening directly from verified metadata.

Do not simulate **O_NOFOLLOW** by calling **is_symlink()** and then opening the path in two steps: between those two steps, the filesystem can change.

## 9. Symlinks, Junctions, and Race Conditions

### 9.1. Why Canonical Paths Still Require Care

Suppose:

~~~text
Valid root:
  /srv/app/documents

One component:
  /srv/app/documents/shared -> /srv/secrets

Input:
  shared/config.txt
~~~

Textually, the input is a relative path under **documents**. Yet if **shared** is a symlink, opening the file can point to **/srv/secrets/config.txt**. **path.normalize** does not inspect symlinks and will not catch this.

A check based on **realpath** can detect the physical path at check time. However:

~~~text
T1: Check realpath of shared/config.txt => inside root
T2: Another actor swaps shared to a symlink pointing outside
T3: Application reopens shared/config.txt by pathname => points outside
~~~

This is an example of **TOCTOU**. Exploitability depends on whether an attacker can modify path components; restricting write permissions on the storage tree and avoiding reopening by pathname are critical controls.

### 9.2. Windows Junctions and Reparse Points

On Windows, **junctions, symbolic links, and reparse points** can redirect the access target. Analyzing separators alone or checking path strings once is insufficient. When supporting Windows, choose appropriate handle-opening APIs and flags, verify target/object types, and define clearly whether traversing reparse points is allowed.

Never assume a Node.js/Python path normalization function detects and resolves every link type across all environments.

### 9.3. Hard Links, Mounts, and Writable Directories

Even when symlinks are forbidden, a directory allowing an attacker to create hard links or mount operations requires separate controls. Upload/quarantine directories should be service-controlled with proper permissions and never freely modifiable by untrusted actors. Filesystem permissions along with containers/sandboxes form part of the trust boundary.

## 10. Scenarios Requiring Dedicated Policies

### 10.1. File Uploads and Original Filenames

When receiving multipart/form-data, the **filename** field in **Content-Disposition** is client-supplied. Never use it directly as a storage path.

Proper design:

1. Verify permission to upload to the target resource or tenant.
2. Enforce request limits, part counts, file sizes, and file types.
3. Generate a server-side **UUID/opaque ID** mapped to a storage key free of user-controlled path strings.
4. Store the file in a private/quarantine area; never let clients choose the destination directory.
5. Save the original filename strictly as **display metadata**, bounded in length and escaped on render.
6. Serve/download the file only after checking permissions and safe status.

Similarly, output directories for file conversion tools must be chosen by the server. When passing a filename to an external program, never concatenate it into a shell command string.

### 10.2. Archive Extraction and Zip Slip

ZIP/TAR archives store each entry's name. An entry can contain **../**, an absolute path, or a symlink. If an extractor joins the entry name onto the target directory and writes directly, archive data can control where files are written: this is the **Zip Slip / archive traversal** flaw class.

Required principles:

- Validate entry names against extractor semantics and the target platform; reject absolute paths, traversal, drive/UNC syntax, special entries, and unsupported names.
- For archives with nested paths, verify containment by path components and use safe extraction operations, accounting for symlinks/hardlinks inside the archive or already present at the destination.
- Prevent archives from overwriting application files, startup scripts, or another tenant's data.
- Cap entry counts, total uncompressed bytes, nesting depth, processing time, and compression ratio; safe paths alone do not stop a **decompression bomb**.
- Extract inside an isolated, least-privilege area before promoting validated files to active storage.

An earlier entry creating a symlink followed by a later entry writing through that symlink is also dangerous. Therefore, do not validate filenames independently and assume directory state stays static.

### 10.3. Static File Servers and Download APIs

An API like **GET /download?file=...** allowing clients to supply relative paths is error-prone. Replace it with **GET /documents/{documentId}**:

~~~text
GET /documents/df083e49-5bb6-43aa-8b8d-14e620a6c1b4
  -> authenticate caller
  -> query document metadata + owner/tenant
  -> verify permissions and status
  -> retrieve server-generated storage key
  -> return content with appropriate Content-Type/Disposition
~~~

This turns paths into an internal implementation detail. However, an ID is not an authorization mechanism: guessing an ID must still be rejected without permission.

For static servers, audit document root settings, dotfile serving rules, percent-encoding behavior, symlinks, fallback routes, and normalization differences across reverse proxies, web servers, and apps.

### 10.4. URL Paths and Reverse Proxies

URL-handling components may apply different rules to **%2F**, **%5C**, **..**, repeated slashes, or dots in URLs. A router may apply RFC 3986 dot-segment removal for URL paths, which is **not identical** to filesystem path semantics.

If a gateway allows a path that upstream normalizes into another resource, routing, caching, authorization, or out-of-scope file read bugs can occur. All layers must agree on the canonical form used for **route matching, request signing, authorization, and execution**.

For signed URLs or request signatures, follow the protocol's exact **canonical request algorithm**. Changing decode, normalize, or encode order after signing can desynchronize signature validation and route handling.

### 10.5. Paths from Databases and Queues

A path already stored in a DB is not automatically trustworthy. It may have been submitted earlier by a user, written by another job, or ingested from a partner. This creates **second-order traversal** risk: the original write was harmless, but a subsequent read opens a file using that string.

Queue consumers, cron jobs, and conversion workers must still apply the path rules of their own sink. Never assume “data already in the database” is canonicalized and authorized for every future operation.

## 11. Contextual Defenses When Paths Travel Beyond the Filesystem

| Sink | Possible Failure | Defense |
| --- | --- | --- |
| Filesystem read/write/delete | Traversal, symlinks, out-of-root overwrites | Server-generated IDs, dedicated root, component checks, safe open APIs, least privilege |
| Object storage | Application-bug prefix escape, cross-tenant access | Map keys from server metadata, ACLs, object/tenant authorization |
| OS commands | Filename concatenated into shell command, leading **-** parsed as option | Non-shell APIs, argument arrays, **--** where CLI supports it, tool/option allowlists |
| SQL/NoSQL | Path or filename concatenated into query strings/filters | Parameterized queries, strict schemas, identifier allowlists |
| HTML/templates | Filename rendered as markup or template expression | Contextual output encoding, server-controlled templates |
| Logs | Filename with control characters forges log entries | Structured logging, encode control characters, length limits |
| File parser/LLM | File contents contain malicious scripts, entities, templates, or prompts | Isolated parsers, disable unnecessary risky features, treat text as data |
| Archive extraction | Entry names contain traversal or symlinks | Secure extraction, entry/byte/depth limits, sandboxing |

**Path normalization protects one kind of interpretation: path syntax.** It does not make a filename safe when entering a shell, SQL, HTML, or a prompt. Whenever data crosses into a new context, apply defenses tailored to that context.

## 12. Testing: From Representation to Actual Operation

Test suites should be grounded in **the specific threat model and platform**, covering API parsers/routers, OS, filesystem, and downstream services. Do not inspect only the return value of a normalize helper; verify which file is actually read/written and whether boundaries can be crossed.

| Category | Input or Scenario | Expectation |
| --- | --- | --- |
| Valid name | **2026/report.pdf** if contract permits 2-level paths | Opens only files inside root with valid authorization |
| Dot segments | **../secret.txt**, **a/../../b** | Rejected or never accesses outside root |
| Absolute path | **/etc/passwd** | Rejected |
| Windows syntax | Backslash traversal, drive paths, UNC paths | Handled per platform policy; never escapes root |
| URL encoding | Encoded dot/slash/backslash and nested percent encoding | No discrepancy between validated value and used value |
| Empty components | **a//b**, leading/trailing slash, empty string | Accepted or rejected consistently per contract |
| Special names | Dot, dot-dot, colons, Windows device names, trailing dot/space | Never resolves to an object outside authorized scope |
| Unicode | Combining characters, dot lookalikes, case folding | No cross-layer normalization mismatch; explicit policy |
| Null/control chars | NUL, newline, tab | Rejected or handled strictly as data, no string truncation |
| Symlink | Subdirectory is a symlink pointing elsewhere | Does not open out-of-root files when policy forbids |
| Race condition | Path component swapped between check and open | Descriptor-anchored open/ACLs block boundary escape |
| Archive | Entry with traversal, absolute path, symlink before next file | No files written outside sandbox |
| Cross-tenant | Syntactically valid path targeting another tenant's file | Authorization denies access |
| Stored path | DB/queue holds pre-existing traversal string | Consumer does not treat stored path as access authority |
| Error handling | Non-existent file, long path, permission denied | Errors handled safely; no sensitive path disclosure |
| File contents | Valid filename with malicious contents | Defend parser/sink separately; filename checks do not replace scanning |

### End-to-End Verification Criteria

For rejected cases, verify **no unintended side effects occur**: no sensitive files read, no configs overwritten, no files created outside permitted scope, no shells invoked with untrusted strings, and no cross-tenant data leaked.

For valid cases, verify functionality still works: users download the exact files they are authorized to access, Unicode displays accurately when permitted, duplicate filenames do not overwrite each other, and special characters in display names remain safely escaped.

When multiple services or an upstream gateway exist, test the same request along a **production-equivalent path**. Unit-testing a normalize helper directly can miss gateway and router decoding steps.

## 13. Design Review Checklist

- [ ] Clearly identified whether each path is a URL path, local filesystem path, archive entry, or object storage key.
- [ ] Enumerated decode/normalize layers and ensured consistent handling before validation and access.
- [ ] Preferred server-generated opaque IDs/enums and storage keys over client-chosen filenames/paths.
- [ ] Defined rules for absolute/relative paths, separators, dot segments, depth, length, and allowed character sets.
- [ ] Accounted for POSIX/Windows semantics, drive/UNC paths, case sensitivity, reserved names, and Unicode where applicable.
- [ ] Avoided substring blocklists, string prefix comparisons, and assuming **normalize()** alone ensures security.
- [ ] Verified root, tenant, owner, and permissions against the actual target resource.
- [ ] Addressed symlinks/junctions/TOCTOU using filesystem-appropriate APIs and permissions.
- [ ] Isolated archive extraction and capped entry counts, bytes, depth, and execution time.
- [ ] Protected SQL, shell, HTML, templates, and LLMs whenever filenames or file contents reach those sinks.
- [ ] Included integration tests for multi-layer encoding, links/races, cross-tenant access, and real read/write behavior.

## 14. Self-Check Questions

**Question 1.** An endpoint receives **filename**, calls **path.normalize(filename)**, and joins it under a root directory. Does this prevent path traversal?

**Answer:** No. Normalization can still produce a path escaping the root if the input contains dot segments; it also ignores symlinks, permissions, and races. Prefer server-generated IDs; if relative paths are necessary, validate structure, enforce containment, and open with APIs enforcing target filesystem boundaries.

**Question 2.** Why is **startsWith(root)** an insufficient containment check?

**Answer:** The string **/srv/app/documents-private** starts with **/srv/app/documents** yet lies outside the documents directory. Containment must check path component boundaries and storage semantics.

**Question 3.** A reverse proxy validates URLs in **%2e%2e%2f** form, and then the backend decodes and opens a filesystem path. Where is the flaw?

**Answer:** The proxy and backend inspect and use **two different representations**. Define decoding rules explicitly, validate the form actually consumed by the filesystem, avoid arbitrary repeated decoding, and control file opens at the sink.

**Question 4.** An application calls **realpath()**, verifies the target stays within root, and then calls **open()** with the pathname. Is this guaranteed safe if an attacker has write access to a subdirectory?

**Answer:** No. A symlink or path component can be swapped between the check and the open (**TOCTOU**). Restrict write permissions on the directory tree and use appropriate descriptor/handle-anchored file-opening APIs.

**Question 5.** A ZIP file contains entries with benign-looking names; an early entry creates a symlink to an outside directory, and a subsequent entry writes under that symlink. Is validating entry names alone enough?

**Answer:** No. Alongside name validation, the extractor must restrict entry types, symlinks/hardlinks, filesystem state during extraction, and safe writes within a sandbox.

**Question 6.** An application switches its API from filename to a UUID `documentId`. Can authorization checks be omitted?

**Answer:** No. A UUID only reduces client-controlled path syntax surface; every read/write/download must still authorize access against the current user/tenant.

## Conclusion

**Path normalization clarifies how a string is interpreted as a path; it does not grant permissions or guarantee safety.** Preventing traversal and related flaws requires consistent decoding, constrained input syntax, keeping clients out of storage path selection, deriving roots from trusted configuration, enforcing authorization, and opening files with filesystem-appropriate APIs. Whenever filenames or file contents flow into SQL, shells, HTML, templates, or AI systems, continue applying context-specific defenses at each sink.
