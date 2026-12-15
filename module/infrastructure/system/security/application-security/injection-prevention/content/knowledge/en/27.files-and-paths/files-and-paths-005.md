# Null bytes in files and paths: when the NUL character breaks string boundaries

## 1. Overview: what is a Null byte?

A **Null byte** (or **NUL**) is a byte with value `0x00`; in Unicode, the corresponding character is **U+0000**. In many C-family APIs, the NUL character marks the **end of a string** (*NUL-terminated string*). Consequently, data containing NUL can create a discrepancy between a **length-prefixed string** and the **string interpreted by a system API up to the first NUL byte**.

In the context of **Files and paths** within the *Injection Prevention* module, the characteristic risk is that an application checks a filename or path under **one interpretation**, while an underlying API sees a **shorter string** truncated at NUL. If the system fails to catch this divergence, checks on file suffixes, root directories, or resource types may no longer apply to the **actual path used**.

Conceptual example:

```text
Logical value at one layer:   "report.txt" + NUL + ".png"
Suffix validation layer:      sees ...".png" at end of string
C API taking char*:           may read only "report.txt"
```

This is a **historical risk model at API boundaries**. Many modern runtimes and file libraries **reject** paths containing NUL before calling the filesystem. Therefore, never assume a string containing `%00` automatically bypasses checks in Python, Node.js, Java, Go, or every operating system in use. To assess vulnerability, determine **which exact string reaches which API**, **how decoding occurs**, and **the actual behavior of the running version**.

### Learning objectives

After this lesson, you can:

1. Distinguish an **actual NUL byte**, `\0` character escapes in source code, literal text `\0`, and URL representation `%00`.
2. Explain why C-style APIs taking `char*` can truncate strings at NUL, whereas high-level language strings can hold NUL as a character.
3. Trace data flows from HTTP/JSON/upload/DB/queues to **path checks** and **filesystem sinks**.
4. Distinguish **null-byte injection**, **path traversal**, **extension validation bypass**, **file inclusion**, and **symlink races**.
5. Design file systems built on **file IDs**, root directories, allowlists, permission checks, and safe filesystem APIs.
6. Write negative tests for NUL and encoding variants while avoiding claims that a runtime is vulnerable without verifying behavior.

## 2. NUL byte, Unicode character, and three easily confused representations

A value containing NUL can enter a system in many forms. Separate **wire data representation** from the **value after parser decoding**.

| Representation | Meaning in proper context | Is it an actual NUL? |
| --- | --- | --- |
| Byte `0x00` | A zero-valued byte | Yes |
| Unicode `U+0000` | Null character code point; encodes to `00` in UTF-8 | Yes, when UTF-8 encoded |
| C string literal `"a\0b"` | Byte `a`, NUL, byte `b`, plus literal-added terminator | Contains embedded NUL |
| JavaScript `"a\u0000b"` | JS string containing one U+0000 character between `a` and `b` | Yes |
| Python `"a\x00b"` | Python string containing U+0000 | Yes |
| Literal text `a\\0b` | Characters `a`, `\`, `0`, `b` when escaped to represent literal text | No |
| URL-encoded `%00` | Three ASCII characters in raw URL; URL parser may decode to NUL | **Not yet**, depends on parser |
| Double-encoded `%2500` | String that may decode once into `%00` | Does not directly contain NUL; depends on decode steps |
| JSON source `"a\u0000b"` | JSON string escape read by parser as U+0000 | Yes **after JSON parse** |

An HTTP server usually parses URLs, queries, or form data before the application receives fields. For instance, a raw query containing `%00` can become a string holding U+0000 inside the request object. In another path, however, `%00` might remain **three literal characters**. Never eyeball a raw URL and guess what the data looks like when it reaches the filesystem.

### Source code and runtime differ from terminal display

```python
value = "A\x00B"
literal = r"A\x00B"

assert len(value) == 3
assert len(literal) == 6
assert value[1] == "\x00"
assert "\x00" not in literal

# repr shows a string containing NUL without printing raw control bytes.
print(repr(value))
```

A string containing NUL **does not automatically terminate** in all languages. `len(value)` in Python is still 3; JavaScript can likewise hold U+0000 as a code unit. Problems arise only when **some layer** applies NUL-termination semantics, forbids NUL, or transforms data inconsistently.

### Do not confuse NUL with `null` or empty values

`null` in JSON or `None` in Python represents **no object/no value**, not byte `0x00`. An empty string `""` has length 0. The string `"\x00"` has length 1 and contains NUL. They require **different schema validation**.

## 3. C-strings vs. explicit-length strings: origin of the problem

In C, many functions such as `strlen` and APIs accepting `const char *` find the end of text by scanning for the first NUL. Example:

```c
#include <stdio.h>
#include <string.h>

int main(void) {
    const char bytes[] = {'r','e','p','o','r','t','.','t','x','t','\0',
                          '.','p','n','g','\0'};

    /* Array size includes NUL and bytes after NUL. */
    printf("array bytes = %zu\n", sizeof(bytes));

    /* strlen counts bytes only up to the first NUL. */
    printf("C-string length = %zu\n", strlen(bytes));
    return 0;
}
```

In this example, the **memory region** contains bytes after NUL, yet `strlen(bytes)` sees only the portion before NUL. If a system validates a suffix on an explicit-length string and then passes that pointer to a NUL-terminated API, **two layers are no longer operating on the same path**.

This is a **parser/representation mismatch**, not a buffer overflow. Data after NUL can sit entirely inside valid memory and still lie outside the filename interpreted by the C API.

### Critical boundary: FFI/native libraries

An application written in Python, JavaScript, Java, or another language with non-`char*` strings sometimes invokes native libraries via **FFI, C extensions, JNI, addons, or legacy libraries**. There, data must be converted into buffers/strings per contract. Common errors:

- The high-level layer **allows** U+0000.
- The validation layer inspects the entire high-level string.
- The native layer expects a NUL-terminated string or calls `strlen`.
- Only part of the path or filename gets used after type conversion.

A sound FFI checks for **NUL before conversion**, or designs APIs taking **pointer plus explicit length** under a clear contract. For filesystem paths, it is usually best to **reject NUL outright** rather than making it part of a name.

## 4. When does null-byte injection in paths occur?

An application might perform:

1. Receive a document name string from the user.
2. Check the file extension or resource type on that string.
3. Join onto a root directory, append a code-chosen suffix, or build a URL/file path.
4. Call a library to open a file, read a template, load an image, or process an upload.

If at step 4 a component **sees a different path** due to NUL, step 2 may fail to protect the actual target object.

```mermaid
flowchart TD
    A["User / HTTP / DB / upload metadata"] --> B["Parse / decode"]
    B --> C["High-level string may contain U+0000"]
    C --> D["Validate suffix / filename"]
    D --> E{"Hand off to native/filesystem"}
    E -->|"API rejects NUL"| F["Reject: file not opened"]
    E -->|"API uses NUL-terminated string"| G["Risk of using only prefix before NUL"]
    G --> H["Wrong object / wrong extension / logic bypass"]
    C --> I["Defensive design: reject NUL + path policy"]
    I --> J["Authorize file ID before I/O"]
```

**NUL is not path separator syntax.** Unlike `/` or `\`, it does not climb directories; its typical effect is **truncating a value** at an API or confusing a parser. Null-byte injection can **combine** with path traversal in a flawed pipeline, yet each condition must be analyzed individually.

### Conditions to suspect a real vulnerability

- Does input containing actual NUL **reach** the path-handling point?
- Does validation run **before or after** URL/JSON/form decoding?
- Do the validation layer and file-opening layer operate on **the same string** and representation?
- Does the filesystem/native API **reject** NUL, or truncate at NUL?
- Before reading/writing, does the system check **authorization on the actual file**?
- Does the caller control filename/path/extension, or only send a **file ID** mapped by the server?

If the filesystem API rejects values with NUL with no side effects, there is **no evidence of path truncation bypass** on that path. Still, rejecting invalid data should produce consistent error handling.

## 5. Extension check bypass and the "appended fixed suffix" trap

Suppose a legacy system processes only images with `.png` extensions. Logic might check the end of an **explicit-length string**, while a native open API sees only the prefix up to NUL:

```text
Logical value:      "notes.txt" + NUL + ".png"
Check at layer A:   ends with ".png" → allowed
C-string at layer B: "notes.txt" → different object than expected
```

This illustrates a **representation mismatch** in a legacy code path; it does not prove modern functions like `open()` or `fs.open()` accept such values.

### Why extension checks alone are insufficient

Even **without NUL**, `file.name.endsWith(".png")` does not guarantee:

- That the file is actually a valid **image format**.
- That the file belongs to the permitted **directory and tenant**.
- That the client-supplied `Content-Type` reflects real content.
- That the filename lacks path separators, Unicode ambiguities, or filesystem-special characters.
- That the file is not a symlink or swapped between check and open.
- That the image contents do not exploit decoder or plugin vulnerabilities.

Therefore, **null-byte defense must sit inside a broader file-access design**: file IDs instead of arbitrary filenames, permission verification, format inspection, and path/filesystem APIs with explicit policies.

## 6. Distinguishing null byte, path traversal, file inclusion, and symlinks

| Issue | Mechanism | Sign to investigate | Core defense |
| --- | --- | --- | --- |
| **Null-byte injection** | NUL causes two layers to see different lengths/paths | U+0000 reaching native/legacy API or parser | Reject NUL at boundary, use APIs with clear contracts |
| **Path traversal** | `..`, separators, or canonicalization escape root | Input creates path outside allowed directory | Server-side ID, canonical path/`dirfd` policy, authorization |
| **Local File Inclusion (LFI)** | Input selects local file loaded/read as resource | Template/include/open from raw input | Resource allowlist or ID map |
| **Remote File Inclusion (RFI)** | Include/fetch mechanism reaches external source | User URL passed to interpreter or loader | Disable remote inclusion if unneeded, allowlists and network policy |
| **Symlink escape / TOCTOU** | Link or file object changes between check and use | Resolve first, reopen later via mutable path | Handle-based/`dirfd`-relative operations, least privilege |
| **Extension/type confusion** | Name/suffix does not reflect content or handler | Trusting `.jpg`/`.png`/client MIME alone | Validate content with proper parser and serving policy |
| **Command/argument injection** | Filename/path enters shell/CLI parser | Command string concatenation, leading dash, flags | Fixed executable + argv, option allowlist, delimiter if supported |

A single request can carry both `..` and NUL. Yet **NUL does not grant `..` permission to escape root**. Determine which parser evaluates `..`, which component rejects NUL, and whether an out-of-policy file is actually opened.

### NUL is also not an "ignored" empty byte

In many I/O paths, NUL causes the API to return an error. That behavior is usually **safer** than silently stripping the character and continuing. Never silently replace `NUL` with an empty string, as doing so can turn an input meant to be rejected into another meaningful filename.

## 7. URL decoding, JSON parsers, and data transformation boundaries

Input traveling over HTTP can exist in multiple forms:

```text
Raw URL:     /download?name=report%00.png
Query parse: name contains U+0000 if parser percent-decodes %00
Application: validates name as a string
Filesystem:  must reject NUL; never use an altered path
```

Never cite the literal string `"%00"` alone to conclude the filesystem sees a 0 byte. A URL parser may decode it to U+0000, leave it literal, or reject the request depending on protocol, intermediaries, and APIs.

### JavaScript example with URLSearchParams

```js
const params = new URLSearchParams("name=report%00.png");
const value = params.get("name");

console.assert(value !== null);
console.assert(value.includes("\u0000"));
console.assert(value.length === 11);
```

Here, `report` has 6 characters, NUL has 1, and `.png` has 4: 11 characters total. This demonstrates **query decoding**, not a filesystem executing a NUL-containing path.

### JSON forbids raw control characters in strings

A JSON string representing NUL must typically use the `\u0000` escape sequence:

```js
const decoded = JSON.parse('"report\\u0000.png"');
console.assert(decoded.includes("\u0000"));

// Never use this string directly as a request filename.
```

In JSON text, control characters like U+0000 must be properly escaped. Parsers can **produce a string containing NUL** when decoding escapes. Validation must run on the **parsed value** the application actually consumes, not merely raw JSON bytes or raw URL text.

### Double decoding and parser mismatches

```text
%2500  --decode once-->  %00  --decode again-->  NUL
```

If a gateway validates first, yet a worker/library decodes again under different semantics, **the value after validation may no longer match**. Never loop `decodeURIComponent` until the string "stops changing": that practice can introduce dangerous discrepancies.

**Safe workflow:** designate which layer is authorized to decode and what canonicalization is needed; validate the **final value used at the sink**; never re-decode across queues/FFI. If decoding uncovers out-of-contract control characters, **reject**.

## 8. Python: strings with NUL and filesystem APIs

Python `str` can store U+0000 as a character:

```python
name = "report\x00.png"
assert len(name) == 11
assert "\x00" in name
```

However, modern Python file-opening functions such as `open` and many `os`/`pathlib` calls reaching the filesystem **do not treat NUL as a valid filename character**. When given a path containing NUL, they typically **fail with an error** instead of silently truncating to `report`.

Because exact exception details can vary by function and version, never build defenses by catching **a specific error message string**. Validate input prior to I/O to return stable business errors.

### Example validating IDs before path construction

```python
import re
from pathlib import Path

FILE_ID = re.compile(r"[0-9a-f]{32}")

def storage_path(file_id: object, storage_root: Path) -> Path:
    if not isinstance(file_id, str):
        raise ValueError("INVALID_FILE_ID")
    if FILE_ID.fullmatch(file_id) is None:
        raise ValueError("INVALID_FILE_ID")

    # Use validated ID only; never concatenate arbitrary client filenames.
    return storage_root / (file_id + ".bin")

root = Path("/srv/app-private-files")
valid_id = "a" * 32
assert storage_path(valid_id, root).name == valid_id + ".bin"

for invalid in ("a\x00b", "../secret", "a/b", "", None):
    try:
        storage_path(invalid, root)
    except ValueError:
        pass
    else:
        raise AssertionError("INVALID_ID_WAS_ACCEPTED")
```

This illustrates **server-owned storage naming** with a narrow ID grammar. It does **not** yet implement authentication, authorization, symlink-safe file open, or quotas. `storage_root` must be trusted configuration; never accept roots from clients. In particular, ID validation does not replace caller permissions on the **underlying object/file**.

### Never use `strip("\x00")` to "fix" paths

```python
# ANTI-PATTERN: turns invalid input into another path.
def unsafe_normalize(user_path: str) -> str:
    return user_path.replace("\x00", "")
```

Deleting NUL can **alter resource identity**: a path that should be rejected becomes a different path the caller did not intend or lacks permission for. If a file API forbids NUL, **reject the input and do not open the file**, rather than "sanitizing" by stripping characters.

## 9. Node.js: JS strings allow NUL, fs paths should not

JavaScript can represent U+0000 in strings:

```js
const name = "photo\u0000.png";
console.assert(name.length === 10);
console.assert(name.includes("\0"));
```

Modern Node.js file methods like `fs.open`/`fs.readFile` inspect path arguments and **reject paths containing NUL**. However, **path manipulation** helpers like `path.join` or `path.normalize` primarily process **path strings** and must not be treated as security validators responsible for catching all invalid inputs.

### Express/Node example: accept file ID only, never raw path

```ts
import path from "node:path";
import { open } from "node:fs/promises";

const STORAGE_ROOT = "/srv/app-private-files";
const FILE_ID_PATTERN = /^[0-9a-f]{32}$/u;

function parseFileId(value: unknown): string {
  if (typeof value !== "string" ||
      value.length !== 32 ||
      !FILE_ID_PATTERN.test(value)) {
    throw new Error("INVALID_FILE_ID");
  }
  return value;
}

async function openStoredFile(rawId: unknown) {
  const id = parseFileId(rawId);
  const pathname = path.join(STORAGE_ROOT, id + ".bin");
  return open(pathname, "r");
}
```

This builds the **path from server configuration and an ID**, never reading `req.query.path` as a pathname. In production, before calling `openStoredFile`, **verify user permissions on the file ID**, and close the file handle properly afterward. If storage directories or symlinks can be altered by attackers, stronger filesystem controls (covered later) are required rather than relying on a valid filename alone.

### Check NUL before causing side effects

```js
function assertNoNul(value) {
  if (typeof value !== "string" || value.includes("\u0000")) {
    throw new Error("INVALID_PATH_VALUE");
  }
  return value;
}

console.assert(assertNoNul("report.txt") === "report.txt");
// For input with NUL, throws before creating any file.
```

This is a **minimal syntax guardrail**. If the product only needs IDs, use an ID allowlist and remove raw path acceptance altogether. **Never infer** that checking NUL alone stops `..`, absolute paths, symlink escapes, or authorization flaws.

## 10. Java: Path API, NUL, and exceptions

Java `String` can contain `\u0000`, yet `java.nio.file.Path` across common filesystem providers **forbids** NUL as a path character. Constructing a `Path` or interacting with the filesystem throws `InvalidPathException` or a related error before opening any file.

```java
public final class PathInputPolicy {
    static String requireOpaqueId(String raw) {
        if (raw == null || !raw.matches("[0-9a-f]{32}")) {
            throw new IllegalArgumentException("INVALID_FILE_ID");
        }
        return raw;
    }

    static java.nio.file.Path storedPath(
            java.nio.file.Path trustedRoot, String rawId) {
        String id = requireOpaqueId(rawId);
        return trustedRoot.resolve(id + ".bin");
    }
}
```

`String.matches` in Java matches the entire string, and `[0-9a-f]{32}` excludes NUL, path separators, and `..`. In production, if called frequently, pre-compile a `Pattern` once to reduce overhead. **The root must be application-configured**, file IDs must be authorized, and filesystems can still contain symlinks if attackers control storage.

### Do not confuse Java Strings with C strings

Java's `String.length()` does not stop at `\u0000`; however, when Java invokes JNI/native libraries, understand how the API converts strings to `char*` and handles NUL termination. **Never assume Java prevents all native-library bugs** merely because Java `String` preserves length.

## 11. Go: path strings and the operating system

Go strings can contain NUL:

```go
package main

import (
    "fmt"
    "strings"
)

func main() {
    value := "report\x00.png"
    fmt.Println(len(value))             // Counts the embedded NUL byte.
    fmt.Println(strings.ContainsRune(value, '\x00'))
}
```

However, `os.Open`/`os.OpenFile` backed by the OS filesystem **cannot open a filename containing NUL**; the call typically returns an error. Path-string helpers like `filepath.Clean` must not be treated as sanitizers for untrusted paths.

### Validate file ID before I/O

```go
package storage

import (
    "errors"
    "path/filepath"
    "regexp"
)

var fileIDPattern = regexp.MustCompile(`^[0-9a-f]{32}$`)

func StoredPath(trustedRoot, fileID string) (string, error) {
    if len(fileID) != 32 || !fileIDPattern.MatchString(fileID) {
        return "", errors.New("INVALID_FILE_ID")
    }
    return filepath.Join(trustedRoot, fileID+".bin"), nil
}
```

For a grammar of exactly 32 ASCII hex digits, `^...$` in Go's `regexp` matches the full string in this case; for general full-match policies, verify spans or use engine-supported absolute anchors. This code does **not** check permissions, root ownership, race conditions, or file types; it simply illustrates **not passing raw paths to the filesystem**.

### PHP and other frameworks

In modern runtimes, file functions in PHP and other frameworks also reject paths containing NUL. **Historical behavior of older versions must not be assumed for current systems.** When encountering docs or tests referencing "`%00` bypass," verify the exact **language, version, API, and native layers** rather than copying old conclusions onto the running system.

## 12. C/FFI: check for NUL bytes before handing off to an API

If an API receives a buffer with an **explicit length**, validation should inspect that exact byte count. C example:

```c
#include <stdbool.h>
#include <stddef.h>
#include <string.h>

/* raw points to len valid bytes; NUL terminator is not assumed. */
bool path_bytes_are_acceptable(const char *raw, size_t len) {
    if (raw == NULL || len == 0 || len > 255) {
        return false;
    }
    /* Reject NUL anywhere within the received bytes. */
    if (memchr(raw, '\0', len) != NULL) {
        return false;
    }
    return true;
}
```

`memchr(raw, '\0', len)` inspects **exactly `len` bytes** instead of stopping early like `strlen`. This detects NUL in the input before passing it to another API.

**Do not mistake this for complete path validation:** this function does not address UTF-8 encoding, path separators, directory traversal, reserved filenames, symlinks, or authorization. If the caller converts the buffer to a C string, it must also allocate a **safely NUL-terminated** buffer and never alter length during copying.

### Rules when designing FFI boundaries

- Contracts must state clearly whether inputs are **buffer + length** or **NUL-terminated strings**.
- If NUL is forbidden in filenames, reject at the boundary **before** conversion.
- Never use `strlen` to inspect a buffer not guaranteed to be NUL-terminated.
- Never discard length metadata when passing high-level strings down to native code.
- Never silently strip NUL just to "go ahead and open the file."
- Handle native errors safely; never fall back to bypassing validation.

At these boundaries, **consistency between validation and use** matters more than any specific payload list.

## 13. Preferred design: file IDs instead of user-chosen paths

The simplest way to minimize exposure to all NUL/path traversal issues is **never accepting raw filesystem paths from clients** unless business needs require them.

Instead of:

```http
GET /api/download?path=reports/2026/summary.pdf
```

design:

```http
GET /api/files/7d9e3c91d4a8417fa45c6b139bf1a027
```

The backend manages a **mapping**:

| Field | Who decides it? | Purpose |
| --- | --- | --- |
| `fileId` | Server-generated or verified UUID/opaque ID | Selects logical record, not an arbitrary pathname |
| `ownerId` / `tenantId` | Authentication and backend data model | Authorization |
| `storageKey` | Storage service-generated, never from raw filename | Actual storage location |
| `originalFilename` | Client-supplied metadata | Display/download only per policy |
| `contentType` | System-inspected via parser/magic and policy | How content is served |
| `size` / checksum | Server-computed upon receipt | Quota/integrity |
| `status` | Backend workflow | Scan, approval, quarantine, deletion |

Processing path:

```mermaid
flowchart LR
    A["Client sends fileId"] --> B["Schema / ID validation"]
    B --> C["Authenticate + authorize object & tenant"]
    C --> D["Look up server-owned metadata/storageKey"]
    D --> E["Open handle via storage policy"]
    E --> F["Check file type / content-disposition"]
    F --> G["Stream result within quota"]
    A -.-> X["Client forbidden from sending arbitrary pathname"]
```

### Why does this prevent multiple bug classes at once?

A file ID mapped from a database/storage has a **narrow character set**, excluding NUL, `..`, and path separators. More importantly, the caller **has no authority to pick pathnames** or actual extensions. The backend knows which ID belongs to which tenant, which paths are allowed, and which handler applies.

However, ID format **does not replace authorization**. A user may know someone else's file ID. Therefore, verify permissions on **principal + action + file record + tenant + state** before returning content; for delete/overwrite, re-verify at write time to prevent business-logic TOCTOU.

### Server-generated storage keys vs. original filenames

An uploaded file might carry the name `invoice.pdf`, yet the server can save it as `<random-id>.bin` or a controlled object key. The original name is kept as display metadata and never becomes a path or shell argument. When building `Content-Disposition` headers, use a standard-compliant helper encoder rather than concatenating the raw original name into a header string.

## 14. If filenames must be accepted: explicit policy instead of arbitrary blacklists

Some features allow users to pick a **filename inside a workspace** or rename a document. That requires a **concrete, testable contract**:

1. Accept only a **single filename component** (*basename*), or allow **multi-segment relative paths**?
2. Are subdirectories, dots, spaces, Vietnamese diacritics, Unicode characters, or hidden files allowed?
3. Are byte-length limits enforced on filenames, total paths, and segment counts?
4. Are `.`, `..`, empty basenames, separators, NUL, and control characters forbidden?
5. On Windows, must **reserved device names**, trailing dots/spaces, colon ADS, UNC paths, or drive syntax be considered?
6. Are Unicode/case normalization, collisions, and filesystem-specific rules handled?
7. Does the user have permission to create/delete files in the target directory?

### Never apply one global filename regex

A regex like `^[A-Za-z0-9_.-]+$` may suit **server-managed artifact IDs** yet reject valid filenames with Vietnamese diacritics or other characters. Conversely, `.*` can accept NUL/path separators unless blocked separately. Rules must derive from **the actual product and filesystem**, not a generic "attack characters" list.

### Example when only narrow structured ASCII names are permitted

```python
import re

SIMPLE_EXPORT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")

def export_basename(raw: object) -> str:
    if not isinstance(raw, str):
        raise ValueError("INVALID_EXPORT_NAME")
    if SIMPLE_EXPORT_NAME.fullmatch(raw) is None:
        raise ValueError("INVALID_EXPORT_NAME")
    return raw

assert export_basename("report_2026") == "report_2026"
for invalid in ["a\x00b", "../etc", "report.pdf", "a/b", ""]:
    try:
        export_basename(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError("EXPECTED_REJECT")
```

This fits only **a product-chosen export basename disallowing dots/Unicode**. Never copy it for multilingual document `originalFilename` values or arbitrary system filenames. If `.pdf` is needed, **append the fixed suffix server-side** after validating the basename.

### Never "rename into validity" without considering collisions

Stripping all slashes, NULs, dots, or replacing Unicode with other characters can cause **two distinct inputs to collapse into the same name**. For sensitive or multi-tenant data, avoid overwriting by transformed names. Prefer random storage keys, collision checks, and database object-update rules.

## 15. Which names do filesystems allow? POSIX and Windows differ

On common Unix/POSIX filesystems, a **single path component** cannot contain **NUL** or the `/` separator. Many other characters such as spaces, newlines, or backslashes can be valid filename characters on a given filesystem. Therefore, never assume "the filesystem rejects all control characters."

On Windows, Win32 layers and filesystems enforce more complex rules regarding slashes/backslashes, drive letters, UNC, reserved device names, special characters, alternate data streams, and trailing dots/spaces in some APIs. **NUL is likewise not a valid ordinary filename character.** A path validator written for Linux **is not automatically compatible with Windows**.

| Component | Scenarios to consider |
| --- | --- |
| POSIX `/` | Separates path components; a filename component contains no `/` |
| Windows `\` and `/` | APIs may treat both as path separators |
| `..` and `.` | Carry path navigation meaning, not "arbitrary names" everywhere |
| NUL | Invalid in ordinary filenames; critical native C-string boundary |
| Windows drive/UNC | Can target locations outside intended root if raw paths are accepted |
| Symlinks/junctions | Logical paths can resolve to real objects elsewhere |
| Case sensitivity | Varies across OS, mount, volume, and configuration |
| Unicode normalization | May vary by filesystem/application |

### Do not treat `basename()` as proof a path is safe

`basename` or `Path.getFileName` only extracts the final component according to the **library's and platform's** path model. If an input is parsed as a Linux path yet used on Windows, backslashes can take on different semantics. Another component might also decode or normalize again.

For uploaded files, use original names strictly for **display as data**. For file read/write, use IDs and trusted roots. Never rely on a single `basename` call to prove absence of directory traversal, NUL, or altered file targets.

## 16. Root containment, canonical paths, and limits of string checks

If business logic must open **relative paths** beneath a root directory, an application might attempt:

```python
# Anti-pattern: string prefix check is insufficient.
if str(candidate_path).startswith(str(storage_root)):
    open(candidate_path, "rb")
```

String prefix matching can confuse `/srv/app/files` with `/srv/app/files-other`. A path-component check such as `os.path.commonpath` or `Path.relative_to` is more suitable for evaluating path relationships; however, **even these do not solve symlinks or race conditions** if attackers can alter filesystem entries.

### Canonicalization must be consistent

A design may require:

1. Parse/normalize relative paths using the library for the exact target OS.
2. Reject NUL, out-of-contract absolute paths, `..` if unneeded, out-of-policy separators, and invalid names.
3. Resolve paths under a trusted root and verify boundaries using path components or handles.
4. **Never use a validated string to open a different path after subsequent decode/normalize steps.**
5. Restrict write access on root and parent directories so attackers cannot swap symlinks/entries during checks.

### Symlink race/TOCTOU

```text
T1: Application resolves /safe/tenant/report.pdf → inside root
T2: Actor with write access swaps path/symlink
T3: Application calls open("/safe/tenant/report.pdf") → may target different object
```

This is **time-of-check-to-time-of-use (TOCTOU)**. Calling `realpath`/`resolve` before `open` does not prevent races when attacker-modifiable entries sit beneath.

### Use directory handles when supported by the platform

In suitable Linux/POSIX environments, APIs relative to a **directory file descriptor** like `openat` (or `openat2` with resolve restrictions where applicable) reduce root/path drift. For example, Python supports `dir_fd` on compatible platforms when opening **a single filename component** derived from a file ID:

```python
import os
import re

FILE_ID = re.compile(r"[0-9a-f]{32}")

def open_one_component(root_directory: str, file_id: str) -> int:
    if not isinstance(file_id, str) or FILE_ID.fullmatch(file_id) is None:
        raise ValueError("INVALID_FILE_ID")
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise RuntimeError("PLATFORM_NEEDS_DIFFERENT_FILE_POLICY")

    directory_fd = os.open(
        root_directory,
        os.O_RDONLY | os.O_DIRECTORY,
    )
    try:
        flags = os.O_RDONLY | os.O_NOFOLLOW
        return os.open(file_id + ".bin", flags, dir_fd=directory_fd)
    finally:
        os.close(directory_fd)

# Caller must close the returned descriptor via os.close(fd).
```

**Important limitation:** This example covers **a single filename component**, avoiding slashes via the ID grammar, and `O_NOFOLLOW` controls **symlinks on the final component**; it does **not** automatically block symlinks in multi-level paths or entry mutations in unprotected writable roots. `dir_fd`/`O_NOFOLLOW` behavior depends on the OS/implementation. Production designs still need **trusted storage roots, filesystem permissions, object authorization, `fstat`/metadata checks where appropriate, quotas**, and environment-specific testing.

When safe traversal across **multiple directories** is required, Linux `openat2` offers capabilities like `RESOLVE_BENEATH`, `RESOLVE_IN_ROOT`, and `RESOLVE_NO_SYMLINKS` with dedicated policies, yet requires verifying kernel support, usage, availability, and fallbacks. Never assume a single flag works identically across every OS.

## 17. Uploads, archives, and parsers: NUL can live in metadata, not just URLs

Uploaded content can carry:

- Original filename in multipart form metadata.
- Archive entry names, e.g., a file inside ZIP/TAR.
- Path metadata from manifest, CSV, or JSON files.
- Paths inside documents exported by other tools or batch jobs.
- URLs/filenames generated by upstream services, CMSes, or AI.

### Archive entry names need separate handling

Archive formats may use **length-prefixed filename fields, NUL-terminated fields, or specialized metadata structures**. An archive extractor/parser may interpret them differently from an application reviewing metadata. Never assume TAR and ZIP behave identically, or that printed listing paths match what the extractor actually writes.

An extraction pipeline should:

1. Use a maintained archive library rather than manually parsing header bytes via string concatenation.
2. Validate each entry name **after library parsing**, matching the actual extraction API.
3. Reject NUL and out-of-contract paths/entries; block absolute paths, `..`, and symlink/hardlink escapes per policy.
4. Limit total decompressed size, entry count, depth, and compression ratio.
5. Extract into an isolated area lacking permissions to overwrite sensitive files.
6. Never automatically execute files/scripts/plugins from archives.
7. Verify created entries and job permissions before publishing.

Archive parser bugs extend beyond NUL (Zip Slip, symlink escapes, archive bombs). **A NUL check alone is insufficient** for safe extraction.

### Multipart filename and Content-Disposition

Clients can suggest a filename in a multipart `Content-Disposition` header. Web framework parsers decode this field per their standards; applications must treat **filename as untrusted metadata**. Never use it to build real storage paths; use random IDs and store the original name as text. When downloading, build response `Content-Disposition` headers with framework helpers for safe name encoding instead of concatenating raw inputs.

### Validating file type cannot rely on extensions alone

If an application accepts PNG/JPEG, enforce quotas, verify actual content type via appropriate parsers/file signatures, run image libraries inside bounded environments, and avoid serving dangerous HTML/SVG uploads on the same origin. The name `photo.png` does not prove a file is safe, nor that the owner is authorized to upload or read the resource.

## 18. Do not ban NUL in all data: binary content differs from filenames

A common implementation mistake is assuming **"every 0 byte is dangerous."** That is false.

NUL legitimately appears in:

- Binary file contents, images, PDFs, ZIPs, database BLOBs, or protobufs.
- Byte arrays or network packets handled under **buffer + length** contracts.
- Test strings or internal formats intentionally permitting U+0000.

**What must be forbidden here is NUL inside data interpreted as a *filesystem pathname* or *filename metadata* when the contract disallows it.** If an application strips every 0 byte from uploaded files, it will **corrupt binary data**.

```python
# Binary file contents naturally contain 0 bytes and are not a vulnerability by themselves.
content = bytes([0x89, 0x50, 0x4E, 0x47, 0x00, 0x01])
assert b"\x00" in content

# Yet client-supplied paths passed to the filesystem disallow NUL.
unsafe_filename = "picture\x00.png"
assert "\x00" in unsafe_filename
```

### Boundaries must match the *data type*

| Input | Can it allow NUL? | Why? |
| --- | --- | --- |
| Raw file bytes | **Yes**, if content format permits | Bytes are data, not a pathname |
| Hash/checksum bytes | Possible, per format | Size and hash semantics apply |
| ASCII opaque file ID | **No**, per defined grammar | NUL is out of contract |
| Local filesystem path | **No** in ordinary file APIs | Filenames/paths do not contain NUL |
| JSON field describing file | Per contract, usually disallows U+0000 | Descriptive display/naming string |
| Application log text field | May be accepted as data, must be encoded | Prevents breaking log framing |
| C buffer + length | Possible per contract | Must not convert to C string unchecked |

The essence of injection prevention is **preventing data from switching roles into unintended syntax or identity**. There is no universal "remove all NUL from all input" rule across every product.

## 19. Paths passed to shells, CLIs, or external tools: NUL is not the only risk

An application may open a file safely and later pass its filename into a command line:

```python
# UNSAFE: never concatenate raw filenames into shell source.
# subprocess.run("convert " + user_filename + " output.png", shell=True)
```

Even after rejecting NUL, a filename containing spaces, quotes, a leading `-`, or other metacharacters can be misinterpreted by a shell or CLI parser.

### Use argv and tool-specific policies

```python
import subprocess

def convert_image(
    trusted_input_path: str,
    trusted_output_path: str,
) -> None:
    subprocess.run(
        [
            "/usr/bin/convert",
            trusted_input_path,
            trusted_output_path,
        ],
        check=True,
        shell=False,
        timeout=15,
    )
```

This snippet focuses on avoiding shell strings. **It is not enough to consider every command invocation safe**: tools may interpret arguments starting with `-` as options, apply special filename syntax, support URIs/protocols, and affect the filesystem/network. In production, use **file IDs/server-owned paths**, fixed executables/flags, arguments restricted to allowed grammars, resource caps, and sandboxes/least privilege. If a tool supports the `--` separator, use it only after confirming the tool's parser honors it in that exact position.

### NUL can fail directly at the process API

Many process APIs use NUL-terminated strings to pass arguments/environment to the OS and **reject NUL inside an argument**. Never try "escaping NUL for the shell" as a defense; path inputs containing NUL must be rejected before reaching the tool.

**Two separate boundaries**:

- **Null byte/path boundary:** a filename must never truncate or change meaning across APIs.
- **Command/argument boundary:** even a valid filename must not become shell syntax or an unintended CLI option.

## 20. Templates, static files, and downloads: when paths select content sources

Null bytes are often cited in discussions of **file inclusion** and **extension bypass**. A server might take `view` from a query string to choose a template:

```python
# Do not compile/load arbitrary user template paths:
# template = env.get_template(request.args["view"] + ".html")
```

Even if the API rejects NUL, letting users choose a **template path** introduces traversal risks, out-of-menu reads, or internal template access. A clearer design:

```python
VIEW_TEMPLATES = {
    "home": "public/home.html",
    "help": "public/help.html",
    "faq": "public/faq.html",
}

def select_template(view_key: object) -> str:
    if not isinstance(view_key, str) or view_key not in VIEW_TEMPLATES:
        raise ValueError("UNKNOWN_VIEW")
    return VIEW_TEMPLATES[view_key]
```

Here the input selects only a **business key**, never constructing a raw template path. Template sources must be application-managed; user data is passed as **context values**, never becoming template code.

### Static serving and download helpers

Frameworks provide APIs for serving files, returning attachments, and handling paths more safely than manually calling `open` on raw paths, yet **protection depends on configuration**: root directories, symlink behavior, directory listings, static mounts, path decoding, HTTP headers, and object permissions.

Never use URLs like `/files?path=/srv/app/private/...` allowing callers to choose arbitrary disk paths. Use file IDs and permission-checking services; if folders must be supported, design a clear **virtual path namespace** and root confinement.

### File responses vs. HTML output

A display filename can contain HTML-like or header-special characters. When listing files in UIs, use text nodes/HTML autoescaping. When serving downloads, use `Content-Disposition`/filename encoding helpers. When querying metadata, use SQL parameters. **Filtering NUL does not replace these context-specific encodings.**

## 21. Error handling, logging, limits, and avoiding unsafe fallbacks

Upon receiving a filename/path containing NUL or out-of-contract characters, the server should typically **reject before I/O**, return a stable error code, and avoid triggering any read/write/delete.

| Incident | Appropriate response | Practice to avoid |
| --- | --- | --- |
| NUL in file ID | `400`/`422` per API contract | Stripping NUL and continuing with another path |
| NUL rejected by native API | Map to safe error without leaking internals | Catching and falling back to raw C/path API |
| Path traversal | Deny per policy, do not open file | String-only `startswith(root)` check |
| File ID valid grammar, wrong tenant | `403`/`404` per policy | Treating regex-matching ID as authorization |
| File not found | `404`/appropriate business error | Probing alternate locations outside root |
| Symlink or disallowed entry | Reject, do not follow link | Removing `O_NOFOLLOW` on errors |
| Invalid upload metadata | Reject or preserve text per contract | Using raw filename to build path |
| File-processing library fails | Log controlled error code | Retrying tool with higher privileges |
| Request/file too large | Reject via quota/streaming | Buffering all bytes into RAM before checking |

### Logging file paths can leak sensitive details

Never return full internal pathnames, tokens, cookies, stack traces, or document contents in public errors. Log structured events containing `correlationId`, error type, `fileId` when permitted by policy, and codes like `INVALID_FILE_ID`/`PATH_NOT_ALLOWED`. Avoid logging raw inputs containing NUL/newlines into **plain-text logs**, as they can corrupt log framing.

```json
{
  "eventType": "file.read.rejected",
  "reason": "INVALID_FILE_ID",
  "requestId": "req-7d2a",
  "resourceKind": "user-upload"
}
```

Do not casually append full paths into JSON "for easier debugging" if they expose tenant data or unnecessary infrastructure layout. **Escaping newlines in logs** and limiting sensitive details are separate concerns and do not replace path validation.

### Resource limits and system privileges

If an attacker can probe numerous paths/IDs, enforce rate limiting, avoid excessive file-existence disclosure, limit concurrent file opens, apply upload/download quotas, and set timeouts on processing tools. File-serving processes should run under **least privilege**, lacking permissions to read OS files or secrets outside business need. Thus, if a parser bug remains, the **blast radius** is contained.

## 22. Test matrix for NUL, encoding, and file access

Test suites should prove **no path truncation, no unauthorized I/O, and no parser mismatches**, rather than merely checking whether the app returns `400` for `%00`.

| Category | Test input or condition | Expected outcome |
| --- | --- | --- |
| Valid file ID | 32 ASCII hex chars | Accepted after authentication/authorization |
| Missing file ID | Missing key | Rejected by schema |
| Null or wrong type | `null`, number, object, array | Rejected before I/O |
| File ID with actual NUL | `"a\x00b"` | Rejected, filesystem not called |
| Leading NUL | `"\x00abc"` | Rejected |
| Trailing NUL | `"abc\x00"` | Rejected |
| Embedded NUL with suffix | `"report.txt\x00.png"` | Rejected, `.png` not evaluated independently |
| URL percent-encoded | `%00` in query field | Checked after URL decoding; NUL rejected if decoded |
| Double-encoded | `%2500` | Not decoded beyond contract; never turns into NUL after validation |
| JSON-escaped NUL | `\u0000` in JSON string | Parser produces U+0000; schema rejects for filename/ID |
| Literal backslash | Text `\\0` | Not confused with actual NUL byte; normal grammar applies |
| Multiple NULs | Filename with multiple U+0000 | Rejected |
| Binary bytes | File content containing `0x00` | **Do not strip NUL from file contents** |
| Raw `../` | Relative path ascending directories | Rejected or confined per policy |
| Absolute path | `/etc/...` or out-of-policy drive/UNC | Client cannot choose disk paths |
| Mixed separators | `/` and `\` in input | No bypass via differing OS/path parsers |
| Filename with spaces/diacritics | Valid display name | Rendered as text, not automatically made a storage path |
| Windows reserved syntax | Device names, drives, colons, trailing dots/spaces | Platform-specific policy applied |
| Symlink to another file | Entry in root pointing outside | Not opened outside root/policy |
| Symlink/entry race | File swapped between check and use | Handle/`dirfd` policy and storage permissions prevent escape |
| Valid ID grammar, wrong tenant | Another user's ID | Authorization denies, no bytes read |
| Extension/content mismatch | `.png` filename with disallowed bytes | Rejected by parser/type validation |
| Multipart filename with NUL | Upload metadata | Does not alter storage key or headers |
| Archive entry outside root | Traversal/symlink entry | Extraction rejects, no files written outside staging |
| Filename passed to CLI | Filename starting with `-` or shell syntax | Never becomes flag/shell command |
| Native/FFI boundary | Buffer with NUL and length beyond prefix | FFI rejects prior to C-string conversion |
| File not found | Valid ID with missing file | Stable business error; no probing other paths |
| File exceeds quota | Byte or file count over limit | Rejected by quota, bounded processing |
| Logs/raw errors | NUL/newline in rejected input | No filesystem path/stack trace/secret leaked |

### Determining *sufficient evidence* for conclusions

A `400` response or file-API exception proves **the application rejected the input on the tested path**. It does not prove every worker, archive extractor, C library, or download endpoint enforces identical controls. Conversely, a parser **able to hold U+0000 in a string** does not prove it opened a truncated filename.

Technical conclusions should trace: **source → parse/decode → validation → native/file API → filesystem object → side effect**. Confirming an actual vulnerability requires proving **the file object accessed was not permitted by policy**.

## 23. Python unit tests: rejecting NUL before any file operation

The following example uses `pytest` and the `storage_path` function defined in Section 8. Tests need not open any sensitive files:

```python
from pathlib import Path
from urllib.parse import unquote
import pytest

TEST_ROOT = Path("/test-owned-private-storage")
VALID_ID = "a" * 32

@pytest.mark.parametrize("bad_id", [
    "",
    None,
    123,
    "a\x00b",
    "\x00" + "a" * 32,
    "a" * 32 + "\x00",
    "a" * 31 + "\x00",
    "../etc",
    "a/b",
    "a\\b",
    "A" * 32,
])
def test_invalid_id_is_rejected_before_path_building(bad_id):
    with pytest.raises(ValueError):
        storage_path(bad_id, TEST_ROOT)

def test_allowed_id_creates_fixed_suffix_only():
    result = storage_path(VALID_ID, TEST_ROOT)
    assert result.name == VALID_ID + ".bin"
    assert result.parent == TEST_ROOT

def test_url_decoder_produces_a_nul_that_schema_rejects():
    decoded = unquote("a%00b")
    assert "\x00" in decoded
    with pytest.raises(ValueError):
        storage_path(decoded, TEST_ROOT)

def test_double_encoding_must_have_a_declared_decode_policy():
    once = unquote("%2500")
    assert once == "%00"
    twice = unquote(once)
    assert twice == "\x00"
    with pytest.raises(ValueError):
        storage_path(twice, TEST_ROOT)

def test_binary_content_is_not_a_path():
    data = b"\x00\x01\x02\x00"
    assert data.count(b"\x00") == 2
```

These tests verify **schema and encoding**, not an actual vulnerability inside a filesystem. They intentionally **do not open paths containing NUL**; the goal is rejecting bad input before I/O. If an application needs to verify current library behavior, do so inside an **isolated test directory**, never by poking production errors.

### Mocking I/O to verify no side effects

```python
from unittest.mock import Mock

def read_file_by_id(raw_id, repo, reader, principal):
    file_id = storage_path(raw_id, TEST_ROOT).stem
    record = repo.lookup(file_id)
    if record is None or record.owner_id != principal.id:
        raise PermissionError("FILE_NOT_ALLOWED")
    return reader(record.storage_key)

def test_bad_id_does_not_touch_repository_or_disk():
    repo = Mock()
    reader = Mock()
    principal = Mock(id="user-1")

    with pytest.raises(ValueError):
        read_file_by_id("bad\x00id", repo, reader, principal)

    repo.lookup.assert_not_called()
    reader.assert_not_called()
```

This illustrates a service test pattern: `repo.lookup` and `reader` represent real application components. **Do not** rely on `Path.stem` as an ID authorization mechanism when real file schemas differ; this test simply shows **validation occurs before** repository/file operations, while production requires proper record mapping and object authorization.

### Testing with a temporary directory

When testing file I/O, use `tempfile.TemporaryDirectory` or an equivalent test space, create dummy data, and clean up afterward. When checking for path truncation, observe only **which path is opened inside your owned fixture**; never attempt to read real secrets or system files.

## 24. Node.js unit tests: URL parsing and accepting file IDs only

This example uses `node:test`/`node:assert/strict`. `parseFileId` comes from Section 9; if packaged in its own module, import it from the source under test.

```js
import assert from "node:assert/strict";
import test from "node:test";

const id = "a".repeat(32);

test("valid file ID is accepted", () => {
  assert.equal(parseFileId(id), id);
});

test("rejects actual NUL and out-of-contract paths", () => {
  for (const value of [
    "a\u0000b",
    "\u0000" + id,
    id + "\u0000",
    "report.txt\u0000.png",
    "../outside",
    "a/b",
    "a\\b",
    "",
    null,
    { path: id },
  ]) {
    assert.throws(() => parseFileId(value), /INVALID_FILE_ID/);
  }
});

test("percent-decoding in query is checked after parsing", () => {
  const params = new URLSearchParams("fileId=a%00b");
  const decoded = params.get("fileId");
  assert.ok(decoded.includes("\u0000"));
  assert.throws(() => parseFileId(decoded));
});

test("NUL in file bytes is outside filename policy", () => {
  const fileContent = Buffer.from([0, 1, 0, 2]);
  assert.equal(fileContent[0], 0);
  assert.equal(fileContent.length, 4);
});
```

Any browser/Node test observing only `URLSearchParams` tests **parsing**, not whether `fs.open` truncates paths. Verify runtime file APIs with dedicated test fixtures if assessing a specific version's traits; never open untrusted paths after validation has rejected them.

### Using fake dependencies to verify preconditions

A route/service should follow this order:

```text
1. Parse HTTP request
2. Validate file ID
3. Authenticate principal
4. Authorize ownership/tenant/resource
5. Resolve server-owned storage key
6. Open/stream with handles and quotas
```

Test spies can assert that when step 2 fails, steps 4–6 **are not invoked**. When the ID belongs to another tenant, opening/streaming likewise never happens. If abuse prevention dictates authenticating before parsing, exact ordering can vary, yet **no side effects before sufficient permission checks** remains the key invariant.

## 25. Integration testing and verifying native/filesystem boundaries

Schema unit tests prove NUL is rejected **in one function**, not that every endpoint, worker, and native library protects consistently. For real systems, build an **isolated test harness** to observe the exact data flow from API to I/O.

### End-to-end verification flow

```mermaid
flowchart TD
    T["Test client: %00 / JSON U+0000 / filename metadata"] --> G["Gateway / HTTP parser"]
    G --> S["App schema + file ID"]
    S --> A["AuthN / AuthZ / tenant policy"]
    A --> M["Metadata repository / storage key"]
    M --> F["Filesystem API / native library"]
    F --> O["Fixture file in test directory"]
    S -.-> R["Reject invalid path before I/O"]
    R --> N["Spy: no file open / no write / no queue"]
```

Checks to establish:

1. **Request bytes and decoding:** are URL-encoded, JSON-escaped, or multipart forms actually used? What value does the parser pass to the application?
2. **Validation boundary:** is NUL rejected at the gateway, app schema, or filesystem? If rejected by the framework, does the application map it to a controlled error?
3. **Path origin:** does the user pick the path, or does the server map from a file ID?
4. **Native boundary:** are C extensions, JNI, addons, image converters, archive parsers, or legacy file libraries involved?
5. **File object:** for valid requests, does the opened file match the authorized ID, tenant, storage key, and type?
6. **Side effects:** when rejected, no files are created or deleted, no out-of-policy files are read, no jobs are published, and no costly tools are spawned.
7. **Errors/observability:** no paths, secrets, or stack traces leak; logs follow schemas and newlines cannot forge events.

### Checking runtime versions and native addons

A test showing "Node.js rejects paths with NUL" applies only to the **Node.js API, version, OS, and code path tested**. If a separate native addon processes paths with `char*`, test that exact addon with **equivalent logical values**. Dependency updates can route data through a different parser, so keep these tests as a **regression suite**.

### Distinguishing three test states

| Outcome | Reasonable interpretation |
| --- | --- |
| API/schema rejects NUL before I/O | Path-field defense meets requirements on tested path |
| Filesystem library throws invalid path error | No sign of truncation at that call; still reject early |
| A component accesses a different file than validated | **Representation mismatch** requiring investigation of cause and impact |

Never guess "RCE" from a path error alone, and never label every NUL exception a "successful exploit." Proof of null-byte path bypass must rest on **actual objects/side effects**, not merely seeing a marker in the input string.

### Scoping tests responsibly

Use only team-owned **fixture files** and directories in staging/test environments. Never attempt to open real system files or production secrets to confirm bypasses. For symlink/TOCTOU tests, use test sandboxes and proper OS permissions without spawning unbounded CPU-heavy races. Safety can be established through **design review + handle-based I/O + unit tests** rather than brute-forcing live I/O.

## 26. Self-assessment scenarios and analysis

### Scenario A — Image name containing NUL in request

Client sends `"photo\x00.png"` in a JSON field. Backend checks that the name ends with `.png` and calls a file-opening library.

**Analysis:** Determine whether the file-opening API **actually accepts NUL**, whether validation runs on the right representation, and which files the user may access. A modern library may reject the input; a legacy native C-string component may see only the prefix. The durable fix is **never using client names as paths**, enforcing ID/storage-key controls, and rejecting NUL before I/O.

### Scenario B — Backend blocks the literal string `%00`

An API checks `if ("%00" in raw_url) reject`, yet after framework query decoding, alternate encodings of NUL exist or a worker decodes again.

**Analysis:** Blacklisting raw URL text does not guarantee the final value lacks NUL. Designate a **single decoding point**, validate the **parsed field actually used**, and prevent double decoding. Do not try to enumerate infinitely many encoded strings.

### Scenario C — Python file open receives U+0000 and raises an error

Application receives `"report\x00.png"` and calls `open`; modern Python rejects it and no file is opened.

**Analysis:** This is not proof of a path truncation vulnerability. Add schema validation to return stable errors without stack traces, yet **do not report this as a successful bypass**. Audit other paths if FFI/legacy libraries are involved.

### Scenario D — Stripping NUL before saving

A developer sees an "embedded null byte" error and adds `filename.replace("\x00", "")`.

**Analysis:** Never turn an out-of-contract input into another filename. That can cause collisions, alter the selected resource, or invalidate earlier checks. **Reject NUL** rather than silently deleting it and continuing.

### Scenario E — Filename passes regex but lacks authorization

User A submits a valid 32-hex-character ID belonging to User B's file. Regex passes, server opens the file.

**Analysis:** This is **broken object-level authorization/IDOR**, not null-byte injection. Enforce authentication and authorization per principal/tenant/resource, not merely ID syntax.

### Scenario F — Checking root with string `startswith`

Application checks `candidate.startswith("/srv/app/files")` before opening the path. Another path with the same prefix or a symlink can point outside root.

**Analysis:** This is a **root confinement/path traversal/symlink** issue independent of NUL. Use canonical path components, handle-based policies as needed, and restrict storage write privileges. Rejecting NUL alone is insufficient.

### Scenario G — Original filename contains Vietnamese diacritics

A user uploads `"báo cáo quý 4.pdf"`, yet the system enforces ASCII alphanumerics on every filename.

**Analysis:** If this is the **display original filename**, an ASCII-only policy may be overly restrictive and hurt UX. Keep the name as bounded/properly encoded Unicode metadata and use a server-generated storage key. Forbidding NUL/out-of-contract control characters does not require banning Vietnamese diacritics.

### Scenario H — Archive extractor uses a different parser than metadata validation

The system lists entry names from one library, validates strings, and then extracts via another binary/tool with different name interpretation.

**Analysis:** This is a **parser mismatch** that can involve NUL, separators, encodings, or links. Validate data using the exact parser/extractor in use, restrict permissions, check every entry against policy, and avoid extracting directly into sensitive directories.

### Scenario I — Valid filename passed to a command-line tool

Filename `-help` may pass an ID regex, yet a worker passes it as a positional argument to a tool that interprets it as an option.

**Analysis:** No NUL is present, yet **argument injection** occurs. Use server-owned paths, fixed executables/argv, and tool-specific option semantics. Path validation and CLI option parsing are two distinct boundaries.

### Scenario J — NUL bytes inside binary file contents

Application uploads a PNG containing many `0x00` bytes in the body. A developer plans to strip all 0 bytes before processing.

**Analysis:** NUL inside **binary contents** is completely legitimate. Never strip NUL from file bytes; reject NUL only in **filename/path fields** where disallowed by contract. Inspect file formats and parsers separately.

### Scenario K — AI generates a file path to process

An AI agent reads an external document and proposes an internal path. The backend opens the model-generated raw path because "the AI is internal."

**Analysis:** AI output has no authority to grant filesystem access. The backend should accept only **defined file IDs, actions, and scopes**, verify principal/resource, and never let models pick arbitrary paths. Rejecting NUL is a small detail; **tool authorization and sandboxing** provide holistic protection.

### Scenario L — Symlink swapped after `realpath` check

Application checks canonical path under root, pauses briefly before opening, and another writer swaps a symlink in between.

**Analysis:** `realpath` may hold at check time yet fail at use time. This is **TOCTOU**; reduce storage write permissions and use file/directory handles with appropriate kernel/API policies. A NUL regex does not resolve this race.

## 27. Code review checklist for Null bytes in files/paths

### Identifying data and junctions

1. Are there fields for **file ID, original filename, relative path, absolute path, or binary file content**? Are their contracts separated?
2. Are HTTP query/form/JSON, upload metadata, DB, queues, archives, and AI outputs treated as **untrusted** when used as paths?
3. Is it clear **where URL/JSON decoding and Unicode normalization occur**, avoiding double-decoding after validation?
4. Are checks inspecting **actual U+0000/NUL**, not only literal `%00` or text `\\0`?
5. Is NUL in path/filename fields **rejected**, rather than silently stripped/truncated?
6. Is NUL preserved in **binary content** when permitted by the file format?
7. Do any FFI/C extensions/JNI/native addons or legacy parsers accept `char*`/NUL-terminated strings?
8. Do validation and usage layers interpret the **same object/same string** at the byte/canonical representation level?

### Filesystem and authorization management

9. Can raw filenames/paths be replaced by **server-owned file IDs and metadata mappings**?
10. Are storage roots and object keys **server-managed**, never taken from caller-modifiable requests/headers/configs?
11. Do file IDs enforce full-match/length schemas and **object-level authorization** per principal/tenant/action?
12. Are absolute paths, traversal components, separators, root-escaping paths, and OS-specific reserved names blocked?
13. Is string `startsWith(root)` avoided as containment proof?
14. Are symlinks/junctions/hardlinks and resolve/open races addressed per threat model?
15. For multi-component paths, do handle-based/confinement APIs and flags actually **work on the target OS**?
16. Are root/parent write permissions, process privileges, and file-serving permissions restricted?
17. Are filename/extension checks kept distinct from **file content types, authorization, and download headers**?

### Downstream and operations

18. Does archive extraction validate every entry, block traversal/link escapes, and enforce quotas?
19. Are filenames/paths passed to shells/CLIs routed through fixed argv to prevent command/option injection?
20. Do templates/static file serving use resource IDs/allowlists instead of raw include paths?
21. Do display filenames use HTML escaping/text nodes rather than becoming HTML source?
22. Is `Content-Disposition` encoded via a helper rather than concatenating raw original filenames into HTTP headers?
23. Do invalid paths **fail closed**, avoiding fallbacks to weaker APIs or stripping NUL?
24. Do errors/logs avoid leaking absolute paths, secrets, stack traces, and newline/control characters?
25. Are request/file size limits, rate limits, concurrency quotas, and scanner/decoder isolation applied as needed?

### Testing and evidence

26. Do unit tests cover leading/middle/trailing NUL, `%00`, `%2500`, JSON `\u0000`, type mismatches, and binary bodies?
27. Do tests verify **no filesystem/database/job side effects** occur when inputs are rejected?
28. Are valid IDs tested with **insufficient permissions** and missing files?
29. Are real **temporary directory** tests observing which exact object opens rather than just HTTP status codes?
30. If native/FFI exists, is that exact boundary tested with runtime/version/OS recorded?
31. If symlink/archive handling exists, is it tested per threat model on the deployment platform?
32. When updating frameworks, runtimes, storage SDKs, or archive parsers, are NUL/path boundary regression tests run?
33. Do security reports distinguish **input containing NUL**, **API rejecting NUL**, and **actually proven bypass**?

## 28. Conclusion

**The null byte is not a "magic character" that always bypasses file checks.** It is a byte with special meaning in many **C-string/native APIs**. Risk emerges when one layer inspects strings by **explicit length** while the consuming layer **truncates at NUL**, or when data is decoded/transformed after validation.

Sustainable defense strategy:

- **Understand representations:** distinguish actual `0x00`/U+0000 bytes, text `\\0`, URL `%00`, and JSON escapes.
- **Reject NUL in pathname/filename fields** per contract; never strip/truncate and continue.
- **Do not rely on client-supplied raw paths:** prefer server-generated file IDs, storage keys, and paths.
- **Protect end-to-end:** intentional parsing/decoding, validation on the actual value used, object authorization, filesystem confinement, and consistent FFI contracts.
- **Do not conflate NUL with other bugs:** path traversal, symlink TOCTOU, MIME confusion, argument injection, and template inclusion each have distinct mechanics.
- **Protect content and outputs:** file bytes may legitimately contain NUL; display/download filenames require context-specific encoding.
- **Test across real boundaries:** no I/O on rejection, no wrong file ID access, no cross-tenant data leaks, and no opening objects other than the authorized one.

**Takeaway:** *File/path security does not stop at blocking `%00`. The core requirement is that every layer agrees on **which resource** a value represents, and that resource is read or written only when authorized.* NUL is a classic lesson on the danger of **representation mismatch** across APIs, and why structured file-access design is always more reliable than manually "sanitizing" filenames.
