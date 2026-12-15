# Templates from filenames: controlling template selection, path traversal, and template injection

> **Chapter:** Files and paths  
> **Lesson:** Templates from filenames  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — exploring injection vulnerabilities when untrusted data is interpreted as commands, queries, or execution syntax. Topics span SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defense.

## Learning objectives

After this lesson, learners can:

1. Distinguish **filename**, **on-disk path**, **template identifier**, **template source**, and **data passed into a template**.
2. Explain two bug classes arising when filenames touch templating: **selecting the wrong template/file** via traversal or loader setup, and **server-side template injection (SSTI)** when filenames are interpreted as template syntax.
3. Recognize untrusted filename sources: upload `originalname`, multipart headers, URL/path/query, DB records, import manifests, webhooks, queues, and AI tools.
4. Design **server-owned template registries** using enums/template IDs, fixed loader roots, and constrained variants like locale/theme.
5. Inspect key filename issues: `../`, `..\`, absolute paths, alternate separators, URL decoding, Unicode, symlinks, TOCTOU, case sensitivity, and path normalization.
6. Apply secure examples in Python/Jinja2/Flask, Django, Node.js/Nunjucks/EJS, and Java/Spring/Thymeleaf.
7. Ensure **context-aware output encoding** when displaying filenames in HTML/emails without ever compiling that text as template source.
8. Write unit, integration, property-based, and boundary tests in isolated/mocked environments, verifying the **actual template selected** rather than HTTP status alone.
9. Configure file permissions, template caches, isolation, and review workflows to limit blast radius if one defense layer fails.

## 1. What does "template from filename" mean?

In applications, a document/image/file typically carries a name supplied by a user or external system. That name can influence a template along two very different paths.

**Case A — filename selects a template:**

```text
HTTP upload: originalFilename = "invoice.pdf"
                  |
                  v
          select matching template
                  |
                  v
       templates/invoice.html
                  |
                  v
             Render HTML
```

**Case B — filename is data inside a template:**

```text
HTTP upload: originalFilename = "invoice.pdf"
                  |
                  v
        render fixed template:
          "File received: {{ filename }}"
                  |
                  v
         HTML displays filename
```

Case A is **template selection**. Case B is **data binding**; this is usually the right design when the feature only needs to **display a filename**.

Severe risk arises if the program treats the filename **both as a path choosing templates and as template source or syntax evaluated by the template engine**. The proper defense depends on the exact boundary.

**Key takeaway:** external filenames must remain **data**, unless the app intentionally lets them pick an **ID from a server-owned set of templates**.

## 2. Objects requiring distinct naming

| Concept | Example | Trust level / control technique |
|---|---|---|
| Original filename | `Báo cáo cuối năm.pdf` | User metadata; constrained, never trusted as path |
| Storage filename | `7f9d...-doc.bin` | Server-generated ID/path |
| Relative path | `reports/summary.html` | Path syntax; never accept raw if unneeded |
| Template ID | `invoice_summary` | Enum/registry, server decides mapping |
| Template file | `templates/invoice_summary.html` | Reviewed code/template content |
| Template source | `<h1>{{ title }}</h1>` | Interpreter syntax; must come from trusted source |
| Context value | `filename: "Báo cáo.pdf"` | Data; encode per output context |
| Rendered output | HTML, email, PDF/text | Check XSS, content type, permissions |

A filename is not just an arbitrary string: when placed into a path join, template name, extension selector, or template compiler, it can become a **control element**.

Conversely, template source is a small program in the engine's language: it can contain expressions, includes, filters, macros, and sometimes access objects/resources. Never turn a user-supplied filename into template source merely because it "looks like text."

## 3. Threat model: source → resolver → engine

```text
Untrusted filename / template candidate
  HTTP form, upload, JSON, DB, queue, webhook
                       |
                       v
             Application selection logic
                  /           \
                 /             \
                v               v
        ID/registry lookup   Raw path/string join
                |               |
                v               v
          Fixed template      File system / loader
                |               |
                |          Path traversal,
                |          wrong template,
                |          unexpected include
                |               |
                +-------+-------+
                        |
                        v
                  Template engine
                        |
            +-----------+-----------+
            |                       |
            v                       v
      Trusted template        Untrusted content
      + context data          compiled as template
            |                       |
            v                       v
      Expected render         SSTI / side effects
            |
            v
      Response / email / export
```

There are at least three **trust boundaries**:

1. **Resource naming:** which input is permitted to decide templates/paths?
2. **Syntax interpretation:** who is allowed to define expressions/includes in template source?
3. **Output rendering:** which context must filenames be encoded for in HTML/JS/CSS/URL/email?

A traversal check does not automatically stop SSTI, and HTML escaping does not prevent out-of-directory file paths from being chosen. Defend **every sink**.

## 4. Which filename sources are untrusted?

Filename fields can arrive from:

- Multipart file upload `Content-Disposition`, such as `filename`.
- `req.file.originalname` or equivalent APIs.
- JSON APIs with `filename`, `name`, `template`, `documentType`.
- Queries like `?file=...` or URL path segments.
- Partner-imported CSV/XML manifests.
- Databases storing user-entered metadata.
- Queue/job payloads from earlier workflows.
- File watchers, object storage keys, or webhook events.
- Images/documents returned by AI/LLM tools with suggested names.
- Filenames inside ZIP/TAR archive entries.

**Never assume filenames coming from a DB or object storage are trusted.** Storing metadata with prepared statements protects only the SQL sink; that value can still affect a loader or template compiler later.

A user might submit a filename today, and days later a scheduled report/email job uses it to pick a template. This is **second-order template/path injection**.

## 5. Template selection is not identical to SSTI

**Template selection injection/path traversal** occurs when input influences **which template is loaded**. For example, the app should use only `invoice.html` yet accepts raw `templateName` from the request.

**SSTI** occurs when external data is placed into **template source** and evaluated by the engine as expressions/logic rather than context variables.

| Behavior | Potential vulnerability | Cause |
|---|---|---|
| `render_template(userName)` | Template selection / file probing | Caller picks template name |
| `render_template_string(userText)` | SSTI if `userText` controls source | Data becomes template grammar |
| `render_template("fixed.html", filename=userName)` | Usually proper boundary | Filename stays a context value |
| `loader.get_template(userPath)` | Template lookup/path policy risk | Caller chooses path/resolver target |
| `Template(f"<p>{userName}</p>")` | SSTI if value enters source | String interpolation before compile |
| `render("fixed", {filename: input})` | Data binding; still needs output encoding | Server chooses template source |

**Not every template engine allows command execution or file reads.** Impact depends on the engine, exposed objects/contexts, sandboxes, filesystem permissions, and configuration. Regardless of engine, **untrusted source** can alter output content/structure unexpectedly.

## 6. Anti-pattern 1: selecting templates via raw filename

Python/Flask example needing review:

```python
from flask import request, render_template

@app.get("/preview")
def preview():
    filename = request.args["filename"]
    return render_template(filename)
```

Issues:

- User chooses the **template identifier** directly.
- Template loaders may accept paths/namespaces inside search paths; inspect the real resolver.
- Callers might pick a valid template that is **unauthorized** (e.g., an admin/export page) even when traversal is blocked.
- Filenames may be normalized differently across web requests, frameworks, loaders, and OS.
- Some loaders block `..` or absolute paths; that shrinks surface **yet does not make raw `templateName` authorized**.

Never automatically conclude every `../...` escapes Jinja2 `FileSystemLoader`. Loaders have their own restrictions. The **design flaw** remains allowing callers to pick templates without an application policy.

## 7. Anti-pattern 2: compiling filenames into template source

Unsafe example at the **source/data boundary**:

```python
from jinja2 import Template

def build_notice_unsafe(original_filename):
    template_source = (
        "<p>Received: " + original_filename + "</p>"
    )
    return Template(template_source).render()
```

Here `original_filename` is concatenated into **source** before calling the template compiler. If the filename contains text matching template engine syntax, the engine can **evaluate it as an expression** instead of treating it as display text.

Safe pattern:

```python
from jinja2 import Environment, select_autoescape

env = Environment(autoescape=select_autoescape(["html", "xml"]))
notice = env.from_string("<p>Received: {{ filename }}</p>")

def build_notice_safe(original_filename):
    return notice.render(filename=original_filename)
```

Points to distinguish:

- `env.from_string` is not inherently dangerous when the **template source string is fixed** and developer-authored.
- Passing `original_filename` via `render(filename=...)` maintains data/source separation.
- Configuring autoescape protects the **HTML output context**; it does not mean the filename is a valid path.
- If output is not HTML, apply encoding appropriate for that output format.
- To display a filename, **there is no need** and **no reason** to compile the filename as a template.

## 8. Root cause: a "name" gets elevated into privilege

In an application, `report.pdf` is harmless when shown in a table. Yet when used as:

```text
templates/<filename>.html
```

it is no longer just a label. It decides **which resource name is loaded**.

Similarly, when writing:

```text
templateSource = templatePrefix + filename + templateSuffix
```

the filename becomes part of the **program source** parsed by the template engine.

Both are **control-privilege** failures:

- **File loader:** who is allowed to choose files?
- **Template engine:** who is allowed to define syntax?

Input validation works only when aligned with the contract. For example, **blocking slashes** helps constrain filenames yet cannot stop a filename containing template delimiters from being compiled as source. Conversely, HTML escaping does not replace verifying template paths.

## 9. Default design: server-owned template registry

The simplest and most robust design is **never accepting filenames/paths as template names**.

Instead, clients send a **template ID**:

```json
{
  "format": "invoice_summary",
  "fileId": "doc_42"
}
```

The application maps internally:

```text
invoice_summary  -> invoices/summary.html
receipt          -> invoices/receipt.html
preview          -> files/preview.html
```

Protective properties:

1. `format` is strictly a business enum.
2. Template paths come from a **reviewed constant map**.
3. `fileId` looks up metadata/resources after **authorization**.
4. `original_filename` enters context as text, never participating in path selection.
5. The loader points only to deployment-owned, read-only template directories.
6. Template `include`/`extends` also reference only developer-controlled sources.
7. Output uses encoding matching the HTML/email/PDF/text sink.

A registry is a **policy**, not merely a renaming table. Adding a new template requires code review and test updates, rather than loosening a regex to accept arbitrary filenames.

## 10. Python: typed registry instead of raw template names

Example:

```python
from enum import Enum
from flask import abort, render_template, request

class ViewType(str, Enum):
    INVOICE = "invoice"
    RECEIPT = "receipt"
    FILE_PREVIEW = "file_preview"

TEMPLATE_REGISTRY = {
    ViewType.INVOICE: "invoices/summary.html",
    ViewType.RECEIPT: "invoices/receipt.html",
    ViewType.FILE_PREVIEW: "files/preview.html",
}

@app.get("/files/<file_id>/preview")
def preview_file(file_id):
    # Illustrative: this function must check principal/tenant.
    document = load_authorized_document(file_id)

    raw_view = request.args.get("view", "file_preview")
    try:
        view = ViewType(raw_view)
    except ValueError:
        abort(400)

    template_name = TEMPLATE_REGISTRY[view]

    return render_template(
        template_name,
        filename=document.original_filename,
        size=document.size,
    )
```

In this example:

- `load_authorized_document` is an assumed business helper that **must actually verify permissions**; this snippet does not represent full file-access security.
- The template name is a **server constant**, never constructed from `filename` or `file_id`.
- `original_filename` is purely a context value.
- When rendering HTML, configure/verify the template engine's autoescaping.
- If `view` is invalid, the endpoint rejects rather than probing files by raw string.
- Even a template in the registry requires **authorization** when displaying privileged data.

Using an enum makes code review clear: "which **item** may the user choose" instead of "which **path** did the user supply."

## 11. Registry and authorization are two separate layers

Suppose a registry contains:

```text
invoice_preview -> files/preview.html
admin_export    -> admin/export.html
```

If an ordinary user can select `admin_export` via a valid enum, the system can still suffer an **authorization breach** even with zero path traversal.

Thus, policy must enforce:

```text
User request (template ID)
            |
            v
Schema/enum validation
            |
            v
Action-level authorization
            |
            v
Resource-level authorization
            |
            v
Template registry lookup
            |
            v
Render trusted template with data
```

Ideally expose only template IDs the user is entitled to select and verify permissions server-side on every request. **A valid template name is not a capability token** granting access to data.

Also ensure views cannot arbitrarily read files or call privileged services merely because values enter context.

## 12. When templates depend on file type

There is a legitimate use case: picking a preview template based on file type. Still, never use raw extensions as paths:

```text
original_filename = "invoice.pdf"
template = "previews/" + extension + ".html"
```

Issues go beyond traversal:

- Extensions can be spoofed.
- Filenames may lack extensions, have multiple dots, or use lookalike Unicode.
- `.svg`/`.html` carry distinct risks when rendered.
- File types without handlers can map to the wrong template.
- Actual file types can differ from user-supplied metadata.
- The chosen template might be a low-privilege page fed sensitive data.

Good design:

1. Determine **resource type** using server-controlled metadata and proper file inspection.
2. Map to a **file category enum** such as `IMAGE`, `PDF`, `TEXT`, `UNSUPPORTED`.
3. Map categories to constant template paths.
4. Never let extensions dictate upload/render permissions.
5. Render previews via a safe file-handling service for supported types.
6. Bound sizes, sandbox parsers, and guard against active content (HTML/SVG) separately.

**Filenames can be a secondary hint for classification, never the sole authority.**

## 13. Python: choosing templates by category, not filename

Short example:

```python
from enum import Enum

class FileCategory(str, Enum):
    IMAGE = "image"
    PDF = "pdf"
    TEXT = "text"
    OTHER = "other"

PREVIEW_TEMPLATES = {
    FileCategory.IMAGE: "preview/image.html",
    FileCategory.PDF: "preview/pdf.html",
    FileCategory.TEXT: "preview/text.html",
    FileCategory.OTHER: "preview/unsupported.html",
}

def choose_preview_template(category: FileCategory) -> str:
    if category not in PREVIEW_TEMPLATES:
        raise ValueError("Unsupported file category")
    return PREVIEW_TEMPLATES[category]
```

Key points:

- `category` must result from **controlled classification** by the service, never accepted raw from clients as authority.
- Never build `"preview/" + userExtension + ".html"`.
- Include a constant fallback for unsupported types.
- Never try reading/parsing unsupported files just because a template can render.
- Thoroughly test mappings and permissions.

This example covers **template selection**; checking magic bytes, parsing files, scanning for malware, and verifying read permissions must be designed separately.

## 14. Path traversal: a different bug from SSTI

**Path traversal** occurs when a user-controlled path component causes path resolution to leave the intended directory or hit the wrong resource.

Code needing review:

```python
from pathlib import Path

TEMPLATES = Path("/srv/app/templates")

def locate_template_unsafe(user_filename: str) -> Path:
    return TEMPLATES / (user_filename + ".html")
```

If inputs contain path segments such as `..`, backslashes in matching environments, absolute paths, or normalization variants, the resolved target can leave the intended template resource set.

**Do not infer from this snippet that every loader successfully opens paths outside root.** Template engines, OSes, and loader implementations behave differently. The security flaw is **letting raw input determine paths**.

To eliminate this risk class in template selection, **constant registry paths** remain best. Relying solely on `path.resolve()`/`realpath()` to "fix every filename" can still violate policy if callers remain free to select any template inside root.

## 15. File inclusion: which template gets loaded is a privilege decision

Depending on the template loader, a template can:

- `include` another partial/template.
- `extends` a base template.
- Import macros/functions.
- Load assets/translations.
- Access context objects or helpers.
- Read configs/paths via custom filters/plugins.
- Influence caches and rendered output.

Therefore **template files** should be treated as **reviewed application code**, or at least components more privileged than ordinary data.

A user-supplied filename used inside `include` can be dangerous even when the main page has a constant name.

Jinja2 example needing review:

```jinja2
{# Do not accept arbitrary includeName from requests. #}
{% include includeName %}
```

Better:

```jinja2
{% include "partials/file_meta.html" %}
```

Or have the server choose a **partial ID from a verified registry**, rather than letting users choose include paths directly.

## 16. Data layer inside templates: filenames must render as text

A fixed HTML template:

```jinja2
<h1>File Details</h1>
<p>Filename: {{ filename }}</p>
```

When the engine enables proper HTML autoescaping, significant characters like `<` and `&` in filenames are handled in the **HTML text context** rather than becoming markup.

However, if a template places the filename into:

- An HTML attribute (especially URL-bearing attributes).
- Inline JavaScript.
- CSS `url()`.
- HTTP `Content-Disposition`.
- A shell command.
- An SQL query.
- A template include path.

then **HTML text escaping does not defend those sinks**.

**Never apply `|safe` or MarkupSafe wrappers to user-supplied filenames** without dedicated sanitization/controls per context, as doing so bypasses HTML escaping.

## 17. Difference between loader lookup and compiling template strings

APIs generally fall into two shapes:

| Task | Example | Risk if user-controlled |
|---|---|---|
| Load template by name | `get_template(name)` | Untrusted template selection |
| Compile from string | `from_string(source)` | SSTI if source is user-controlled |
| Render fixed template | `get_template("fixed.html").render(context)` | Proper boundary if context is safe |
| Select partial | `include dynamicName` | Data-driven include selection |
| Render filename string as source | `Template(filename).render()` | Filename becomes template code |
| Write output file | `open(outputFilename)` | Separate file path/overwrite risks |

The fix for `get_template(userName)` is a template ID registry; the fix for `from_string(userText)` is **never compiling `userText`**, binding it as a context value instead.

**Never equate "sanitized filename" with "safe to compile filename as template source."** Users should never receive authority to define template source when the feature merely displays text.

## 18. Canonicalization: multiple representations of the same path

A path can change across multiple steps:

```text
HTTP encoded input
      |
      v
URL decode
      |
      v
Unicode normalization (if any)
      |
      v
Split path segments / join
      |
      v
Filesystem resolve
      |
      v
Symlink resolution / open
```

Cases to consider per platform/loader:

- `../` and `..\`.
- Mixed slashes/backslashes.
- Absolute paths, drive letters, or UNC paths on Windows.
- Trailing dots/spaces in certain Windows APIs.
- Percent-encoded separators (when HTTP/router layers decode).
- Unicode lookalike characters and normalization forms.
- Case-sensitive vs. case-insensitive filesystems.
- Symbolic links or mount points.
- Filesystem races between check and open.

**Never apply identical assumptions across every OS.** Backslashes are not path separators on ordinary POSIX, yet can act as separators on Windows and receive special handling in some loaders/frameworks.

In particular, never validate the **raw encoded string** and then open a different **decoded string**; that checks one value while using another.

## 19. Why "blocking `../`" is insufficient

Some code attempts to "block traversal" via substring checks:

```javascript
if (filename.includes("../")) {
  throw new Error("Not allowed");
}
```

Problems:

1. Fails to account for Windows path semantics.
2. Ignores absolute/drive/UNC paths.
3. Misses strings decoded later.
4. Ignores symbolic links.
5. Can break under multiple normalize/join steps.
6. Fails to separate **filename metadata** from **template names**.
7. Does not stop callers from choosing another **valid template inside root** outside permissions.
8. Does not prevent `Template(filename)`/SSTI if the filename is compiled.

**Registry IDs** remove the need to analyze traversal encodings when picking template paths. Path validation remains necessary for true file-management features, yet template names must not become an arbitrary file-path API.

## 20. Base directory containment: when is it still needed?

In real file-access features, an application must occasionally resolve a **relative path** from the user under an approved root. Containment can then be verified after resolution:

```python
from pathlib import Path

ROOT = Path("/srv/app/allowed").resolve(strict=True)

def resolve_user_relative_path(relative: str) -> Path:
    if not isinstance(relative, str) or not relative:
        raise ValueError("Invalid path")

    candidate = Path(relative)
    if candidate.is_absolute():
        raise ValueError("Absolute path not allowed")

    resolved = (ROOT / candidate).resolve(strict=True)

    if not resolved.is_relative_to(ROOT):
        raise ValueError("Path outside allowed root")

    return resolved
```

**Important limitations:**

- `Path.is_relative_to` requires a supporting Python version; it checks **path components**, not raw string prefixes.
- `resolve(strict=True)` requires the path to exist; non-existent files need another strategy.
- `Path.resolve` follows symlinks at check time.
- **TOCTOU race:** between check and open, symlinks/paths can change if attackers have filesystem write access.
- A file **inside ROOT** is still not necessarily authorized for that user.
- If the task only selects templates, **do not let users supply relative paths**; use a template registry.

Thus, this illustrates containment for file APIs, **not a reason to keep using raw filenames to select templates**.

## 21. Symlinks and TOCTOU: a path valid at check time can change

Conceptual scenario:

```text
App checks:
 /srv/app/allowed/public/report.html
              |
              v
 Concludes file is inside root
              |
              v
 Attacker with write access alters symlink/path
              |
              v
 App opens path after directory changed
              |
              v
 Actual opened file may differ from checked target
```

**TOCTOU** (time-of-check to time-of-use) is the flaw where **a checked condition no longer holds when the resource is used**.

Environment-appropriate defenses:

- Templates should live on a **read-only deployment filesystem**, never inside a user-writable upload tree.
- The app loads templates solely from a **registry** and fixed loader configuration.
- Disallow users from writing/planting symlinks inside template directories.
- For high-adversary file operations, use **directory file descriptors/handle-relative open** APIs that block symlink following or resolve beneath root where supported.
- Check permissions on the opened file, not merely a pre-open path string.
- For atomic publishing, use temp files/renames with restricted directory permissions.
- Test races in a sandbox, never claiming `resolve()` alone prevents TOCTOU.

A loader on a read-only filesystem drastically cuts **user-modified symlink** exposure, yet authorization is still required so sensitive templates/partials are not exposed.

## 22. Windows, POSIX, and path separators

Example user filenames:

```text
report.html
folder/report.html
folder\report.html
C:\folder\report.html
\\server\share\report.html
../report.html
```

Not every string means the same thing on every OS:

- On POSIX, `/` is the primary separator; backslashes are normally ordinary filename characters.
- On Windows, `\` and `/` can both act as separators in many APIs; drive-qualified and UNC paths carry special meaning.
- Some Windows filesystems/APIs handle trailing dots/spaces or reserved device names differently from POSIX.
- Linux containers and Windows hosts may translate paths across framework/build tools.
- Template loaders may intentionally use `/` as an **OS-independent template name separator**, differing from `path.join`.

Therefore, if a product requires **simple filename metadata**, the contract should reject both `/` and `\`, control characters, and OS-specific special names.

When requiring a template ID, it is simpler still: allow only enum values like `invoice`, `preview`, `receipt`—with no separators permitted at all.

## 23. Unicode filenames: useful for display, never for permissions

Vietnamese filenames can contain:

```text
Báo cáo năm 2026.pdf
Hóa đơn số 001.pdf
Tài liệu hợp đồng.txt
```

Unicode is a valid feature, yet security-wise:

- Visually identical names can have multiple normalization forms.
- Certain characters resemble slashes, dots, or Latin letters.
- Case folding can depend on filesystem and locale.
- Control/directional characters can mislead UIs or logs.
- Lengths differ across **bytes, code points, and grapheme clusters**.
- Archive extraction or exported filenames carry OS-specific constraints.

Separation of responsibilities:

1. **Presentation filename:** store and display original names after validation per Unicode policy.
2. **Storage filename/key:** server creates safe IDs independent of original names.
3. **Template selection:** server selects from registry, never string-manipulating Unicode filenames.
4. **Download header:** use standard-compliant `Content-Disposition` serializers for Unicode names.
5. **Logs:** escape control characters and bound lengths.

Never try converting a Unicode display name into a template name by "stripping accents into a slug" and assuming it is collision-free and authorized.

## 24. Uploaded filenames are not trusted storage paths

Node/Express example with upload middleware:

```javascript
// req.file.originalname is client-supplied metadata.
const nameFromClient = req.file.originalname;
```

**Do not do**:

```javascript
const template = "templates/" + nameFromClient + ".ejs";
res.render(template, data);
```

or:

```javascript
const output = path.join(uploadDir, nameFromClient);
fs.writeFileSync(output, fileBytes);
```

without safe path policies for file writes. Two distinct sinks:

- `res.render`: users can influence template selection.
- `fs.writeFileSync`: users can influence file write destinations.

Good design:

- Generate `storageId` on the server.
- Store bytes under a server-chosen key/path.
- Store the original name as metadata.
- Store `documentType`/`category` under its own schema.
- Use a category/template registry to render previews.
- Enforce upload limits, read/write permissions, scan/parsing policies, and authorization.

**Never use the original filename as a template identifier or storage path simply because upload middleware supplies it.**

## 25. Node.js: template registry for Express + EJS

Assuming Express with deployment-installed EJS templates:

```javascript
const TEMPLATE_VIEWS = new Map([
  ["preview", "files/preview"],
  ["receipt", "files/receipt"],
  ["summary", "files/summary"]
]);

app.get("/documents/:documentId/view", async (req, res) => {
  const document = await loadAuthorizedDocument(
    req.user,
    req.params.documentId
  );

  const viewId = req.query.view ?? "preview";

  if (typeof viewId !== "string") {
    return res.sendStatus(400);
  }

  const view = TEMPLATE_VIEWS.get(viewId);
  if (!view) {
    return res.sendStatus(400);
  }

  return res.render(view, {
    originalFilename: document.originalFilename,
    size: document.size
  });
});
```

Components needed in a real project:

- `loadAuthorizedDocument` returns data after checking **actor/tenant/resource permissions**.
- `req.user` comes from authentication middleware; this snippet does not implement sessions.
- `res.render(view, locals)` loads a **constant** template name from the registry.
- `originalFilename` is data, never `view`.
- EJS escaping uses the output tag suited for **HTML context**; never use unescaped output tags for filenames.
- If locals could include objects with special keys or untrusted structures, build **explicit object literals matching a schema** rather than spreading the request and accidentally overriding render options.

**Never write `res.render(req.query.view, req.query)`**: it hands both the template selector and render locals/options to external data.

## 26. EJS: data output vs. template source

With a **developer-approved** EJS template:

```ejs
<h1>File Information</h1>
<p>Name: <%= originalFilename %></p>
```

`<%= ... %>` applies EJS escaping for basic HTML output. Exercise extreme caution with unescaped output tags like `<%- ... %>` if the data is a user-supplied filename.

An anti-pattern:

```javascript
const ejs = require("ejs");

function previewUnsafe(originalFilename) {
  const source = "<p>Name: " + originalFilename + "</p>";
  return ejs.render(source, {});
}
```

This violates **source/data separation**: the filename becomes part of the template source. Even if `../` is blocked, the source can still carry template syntax.

Proper pattern: use a trusted EJS file and pass `originalFilename` as a local. If rendering from a string is necessary, the source must be a constant while the filename resides in the data object.

## 27. Node.js/Nunjucks: selecting templates by approved key

Nunjucks supports loading templates, rendering files, and rendering strings. Keep those three separate:

```javascript
const nunjucks = require("nunjucks");

const env = nunjucks.configure("/srv/app/templates", {
  autoescape: true,
  noCache: false
});

const VIEWS = Object.freeze({
  preview: "files/preview.njk",
  summary: "files/summary.njk"
});

function renderDocument(viewId, filename) {
  if (typeof viewId !== "string" ||
      !Object.prototype.hasOwnProperty.call(VIEWS, viewId)) {
    throw new Error("Invalid template ID");
  }

  return env.render(VIEWS[viewId], {
    filename
  });
}
```

Safeguards:

- `VIEWS` is server-owned; `hasOwnProperty` prevents prototype-chain lookups.
- `env.render` accepts only template names from the registry.
- `filename` is data, not template source.
- `autoescape: true` fits HTML output; it does not replace URI/CSS/JavaScript context policies.
- `nunjucks.configure`/loader roots must be deployed on **read-only** paths appropriate to the environment.

Avoid `env.render(req.query.template, req.query)` or `env.renderString(req.query.filename, ...)` unless the product is genuinely a **sandboxed template editor with dedicated authorization**.

## 28. Template file extensions are not security detectors

Template files can have suffixes such as:

```text
.html
.jinja2
.j2
.ejs
.njk
.mustache
.hbs
.thymeleaf
```

Do not merely check:

```javascript
if (userTemplateName.endsWith(".html")) {
  // Allow loading.
}
```

Why?

- Extensions do not establish ownership/trust.
- A path `secret.html` can still live inside the template search root yet remain unauthorized for the user.
- Symlinks or loader aliases can point to another template.
- Compiling source of an `.html` file can still evaluate expressions depending on the engine.
- Template engine modes and autoescaping do not depend solely on a user-supplied extension.
- Template contents do not become safe merely because the suffix is valid.

**Server registries + filesystem ownership + output context** matter far more than checking suffixes.

## 29. Jinja2 FileSystemLoader: fixed root and namespace management

Jinja2 can load templates via `FileSystemLoader`. Example:

```python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("/srv/app/templates"),
    autoescape=select_autoescape(["html", "xml"]),
    enable_async=False
)

APP_TEMPLATES = {
    "preview": "files/preview.html",
    "summary": "files/summary.html",
}

def render_view(view_id, context):
    try:
        template_name = APP_TEMPLATES[view_id]
    except KeyError:
        raise ValueError("Unsupported view ID") from None

    return env.get_template(template_name).render(**context)
```

Jinja2 loaders apply their own checks to path components; do not describe them as a naive `open(ROOT / rawName)`.

However, **never rely on the loader to enforce authorization**:

- It does not know which document types a user may view.
- Internal templates may coexist inside the same search root.
- Custom loaders can have different semantics.
- `include`/`extends`/`import` can reach other templates within the loader-permitted namespace.
- Search roots can change across deployments; review and test them.
- If templates include user-writable sources, a separate trust model and sandbox are required.

For ordinary features, template sources must belong to the **application under version control**, not upload metadata.

## 30. Python/Jinja2: never trust custom loaders or dynamic includes

Some systems use multiple loaders:

- `FileSystemLoader` for on-disk templates.
- `PackageLoader` for package-bundled templates.
- `ChoiceLoader`/`PrefixLoader` for multiple namespaces.
- Custom loaders reading from databases, object storage, or external services.

When filenames or `templateName` are user-controlled, the loader becomes a **capability boundary**:

```text
User-controlled templateName
              |
              v
        ChoiceLoader
        /          \
       v            v
   App files     DB/user templates
       |            |
       +------v-----+
              |
              v
         Jinja2 engine
```

Controls:

1. A registry determines **which template source** each feature uses.
2. Custom loaders must never fall back to user-writable locations when primary lookup fails.
3. Isolate environments/loaders for **trusted templates** from **user-authored templates**.
4. Dynamic `include`/`extends` must pass through approved template names.
5. Never expose privileged objects/contexts to user-authored templates.
6. Bound render size/time/loops if template editing is an intended feature.
7. Test resolver behavior when template IDs are missing, cross-namespace, or colliding.

**A template loader is a privileged subsystem**, not a harmless path-join helper.

## 31. Django: template names must be policy-selected

Django provides `render(request, template_name, context)`, where `template_name` chooses the template to use. Never pass raw file metadata into this parameter.

Example:

```python
from django.http import HttpResponseBadRequest
from django.shortcuts import render

VIEWS = {
    "preview": "files/preview.html",
    "summary": "files/summary.html",
}

def document_view(request, document_id):
    # Must verify user/tenant/document permissions.
    document = get_authorized_document(
        request.user, document_id
    )

    view_id = request.GET.get("view", "preview")
    template_name = VIEWS.get(view_id)

    if template_name is None:
        return HttpResponseBadRequest("Invalid view")

    return render(request, template_name, {
        "filename": document.original_filename,
        "size": document.size,
    })
```

Benefits:

- `template_name` comes strictly from a server-side registry.
- `filename` is display context data, not template source.
- Standard Django templates autoescape HTML renders; never apply `safe` filters to arbitrary filenames.
- `get_authorized_document` must enforce authorization, not merely check existence.
- Never pass `request.GET.get("template")` straight to `render`.
- Never let users select arbitrary template backends/loaders via filenames.

If multi-tenant apps or site themes exist, each tenant must stay confined to its **entitled set of approved templates**, never supplying arbitrary path strings.

## 32. Django: dynamic includes, filters, and autoescaping

In Django templates, a variable can choose a partial:

```django
{% include include_name %}
```

This requires review if `include_name` comes from request/file metadata. Even a path-valid partial might expose unauthorized content or invoke unintended helpers.

Alternative design:

```django
{% include "partials/document_metadata.html" %}
```

If partials must vary by document type, the controller derives `include_name` from a verified constant registry, **never from raw original filenames**.

For output:

```django
<p>Filename: {{ filename }}</p>
```

Django autoescaping in basic HTML contexts prevents markup in filenames from being parsed as HTML. Still:

- Misusing `safe` bypasses escaping.
- Outputs in `href` still require URL scheme/origin policies.
- Inline JS/CSS have distinct parsers; HTML escaping does not cover every context.
- User-editable templates require their own **trust model**, never assuming "safe because it's Django."

## 33. Java/Spring MVC + Thymeleaf: view names are a server decision

In Spring MVC, controllers return a **view name** resolved by the configured `ViewResolver`.

Anti-pattern example:

```java
@GetMapping("/document/preview")
public String preview(
        @RequestParam String filename,
        Model model) {

    model.addAttribute("filename", filename);

    // Do not use request filename to choose the view.
    return "documents/" + filename;
}
```

Issues:

- `filename` influences view/template selection.
- ViewResolver prefix/suffix configuration can map view names to unintended paths or wrong views.
- Depending on engine/version, view names carry special syntax; risks go beyond pure path traversal.
- Even a valid sensitive view is not automatically authorized.

Prefer returning a fixed view name from the controller:

```java
@GetMapping("/documents/{id}/preview")
public String previewDocument(
        @PathVariable String id,
        Principal principal,
        Model model) {

    Document document = documents.loadAuthorized(
        principal, id
    );

    model.addAttribute(
        "filename", document.getOriginalFilename()
    );
    model.addAttribute("size", document.getSize());

    return "documents/preview";
}
```

This snippet assumes defined `Document`, `documents` service, and active security middleware.

In the Thymeleaf template:

```html
<p th:text="${filename}">Filename</p>
```

`th:text` emits text escaped by the engine; never turn raw filenames into template expressions or dynamic template names.

**Avoid concatenating input into view/template expressions.** Expression preprocessing, dynamic fragments, and SpEL/OGNL have engine/version-specific rules; audit carefully wherever user-controlled data could enter **expression source**.

## 34. Java/Thymeleaf: text data vs. expression source

A trusted template can use:

```html
<p th:text="${filename}">Name</p>
```

Here `filename` is a **model attribute**.

An application-layer anti-pattern is building template markup dynamically:

```java
// Needs review: user input becomes markup/expression source.
String templateSource =
    "<p th:text=\"...\">" + originalFilename + "</p>";
```

If that dynamic source is fed into the template engine and carries special syntax, the data/source boundary breaks. Do not claim string concatenation alone executes code; an actual **compile/render step as template source** must occur.

Defenses:

- Server decides view names.
- Model attributes hold data.
- Never let callers pick raw template expressions, names, or includes.
- Minimize helpers/beans/capabilities exposed to the template engine.
- Use `th:text` for text; avoid `th:utext` for user data unless an explicit HTML sanitization policy exists.
- Test both controller view selection and rendered HTML output.

## 35. Handlebars/Mustache: template source must be trusted code

Even logic-light engines like Handlebars/Mustache distinguish:

- **Compile source:** parsing template syntax.
- **Render context:** substituting placeholders with data.

Handlebars example:

```javascript
const Handlebars = require("handlebars");

const safeTemplate = Handlebars.compile(
  "<p>Filename: {{filename}}</p>"
);

function renderFilename(name) {
  return safeTemplate({ filename: name });
}
```

With standard Handlebars escaping, `{{filename}}` renders as HTML-escaped text.

Pitfalls to avoid:

- Never compile `name` as template source.
- Never build template source by concatenating untrusted text.
- Be cautious with unescaped output like **triple braces**, `SafeString`, or helpers returning raw markup.
- Developer-authored helpers/partials can access resources or cause side effects; scope their capabilities appropriately.
- Filenames inside URLs/JS/CSS need context-specific policies, not just default HTML escaping.

A less expressive template engine reduces blast radius, yet never replaces security review of **template lookup, output rendering, and business authorization**.

## 36. Locale and theme: choose variants by enum instead of arbitrary path joins

An application may have two dimensions:

```text
locale: vi | en
theme: light | dark
```

Do not build:

```text
templates/<raw-locale>/<raw-theme>/<filename>.html
```

Design a registry of permitted combinations:

```python
VIEWS = {
    ("vi", "light"): "pages/vi_light.html",
    ("vi", "dark"):  "pages/vi_dark.html",
    ("en", "light"): "pages/en_light.html",
    ("en", "dark"):  "pages/en_dark.html",
}

def select_page(locale, theme):
    try:
        return VIEWS[(locale, theme)]
    except (KeyError, TypeError):
        raise ValueError("Unsupported page variant") from None
```

When selecting across **multiple dimensions** such as tenant, documentType, channel, and version:

1. Validate each dimension against a schema.
2. Verify tenant permissions/entitlements.
3. Resolve the tuple to a **versioned constant configuration**.
4. Never fall back to probing template paths when a tuple is missing.
5. Fall back only to a **server-selected** default template, never a raw string.
6. Test all permitted and forbidden combinations.

**Multiple options do not force the system to accept arbitrary file paths.**

## 37. Template names are neither URLs nor storage object keys

The following strings look similar yet are processed by different resolvers:

```text
Template name:  files/preview.html
URL path:       /files/42/preview
Storage key:    tenant_5/docs/42
Filesystem:     /srv/app/templates/files/preview.html
```

Never treat one validator checking "looks like a valid path" as sufficient across every sink.

- URL paths need routing, path-segment encoding, and authorization.
- Storage keys need object namespaces and bucket authorization.
- Filesystem paths need confinement/symlink/TOCTOU policies.
- Template names need **template registries, loader policies, and render permissions**.
- Download filenames need MIME/HTTP `Content-Disposition` encoding, not template paths.

Using **distinct types** in the codebase (e.g., `TemplateId`, `DocumentId`, `StorageKey`, `DisplayFilename`) reduces the chance of accidentally passing a raw string into the wrong sink.

## 38. Distinguish output filenames from input template selection

A report export workflow may:

1. Pick template `invoice.html`.
2. Render the report to PDF.
3. Name the downloaded file `Hoa_don_42.pdf`.

**Input template** and **output filename** are two separate decisions.

Good pattern:

```text
Authorized document type
        |
        v
Fixed template registry
        |
        v
PDF renderer
        |
        v
Server-assigned output filename
        |
        v
Content-Disposition filename*
```

Never let a user-supplied output name cause the renderer to **choose templates** or **write files** to arbitrary paths.

Even when users can name an exported file, the server must still:

- Prevent overwriting arbitrary paths.
- Enforce an output filename policy.
- Use server-chosen storage keys.
- Use a serializer for HTTP download headers.
- Verify permissions on exported contents.
- Bound PDF rendering resources.

## 39. Managing original filenames during download

Uploaded filenames can hold Unicode and spaces. When sending files to browsers, never concatenate directly:

```text
Content-Disposition: attachment; filename="<raw filename>"
```

using manual HTTP header strings.

Instead:

- Retrieve a display name that passed **metadata validation**.
- When needed, have the server pick the extension from actual content type.
- Use a dedicated header serializer/framework API; for Unicode, `filename*` has its own syntax.
- Reject control characters/abnormal lengths and path separators when treated as a simple filename.
- Never use the filename to select the file to download; use an **authorized document ID**.
- Never treat HTTP header escaping as sufficient for HTML/template source contexts.

**Templates from filenames** frequently accompany download/preview features. Defend **both the rendering path and the file-serving path**.

## 40. Filenames in HTML attributes or URLs

An HTML template might place a filename or link inside an attribute:

```html
<a href="/downloads/42">Download document</a>
```

This is better than concatenating raw filenames into URLs:

```text
href = "/downloads/" + originalFilename
```

When a value must enter a URL:

1. Prefer a server-issued **resource ID**.
2. If a filename must appear as a path segment, encode the **URL path component** properly; never let it alter routes/hosts.
3. Enforce permissions on the download endpoint.
4. For external URLs, enforce scheme/origin/path/redirect policies.
5. Apply proper HTML attribute escaping when rendering.
6. Never trust extensions for MIME/active-content policies.

**HTML escaping does not control URL schemes**; likewise, URL encoding does not prevent template source injection if a filename is compiled as template code.

## 41. Filenames in JavaScript/CSS: chained parsers

A filename can be rendered into inline JavaScript:

```html
<script>
  // Wrong direction if raw filename is concatenated straight into JS source.
</script>
```

or enter CSS `url()`. These sinks use parsers distinct from the HTML text context.

Defenses:

- Avoid generating inline scripts from filenames; serialize JSON into a safely embedded data element, or use `data-*`/DOM APIs and read as text.
- In JavaScript, use framework binding and safe DOM sinks like `textContent`.
- In CSS, never concatenate filenames into raw CSS source; use asset IDs/allowlists or typed style properties with resource URL policies.
- For `<img src>`, URLs need approved origins; uploaded files must not automatically become arbitrary resource URLs.
- When data crosses **multiple parsers** (template → HTML → JS), preserve proper encoding/serialization at **every boundary**.

**Never apply one `escapeFilename` function across HTML, JavaScript, CSS, URL, SQL, and shell.**

## 42. Template sandboxes do not replace keeping source trusted

Some template engines offer sandbox modes, restricted environments, or expression limits. These can curb access to objects/methods/resources.

However:

- Attacker-controlled template source can still corrupt output, exhaust CPU/memory, or read data exposed in context.
- Sandboxes have scope limits and change history across versions/libraries.
- Custom helpers/extensions can open capabilities beyond sandbox expectations.
- Selecting the wrong template can still disclose sensitive data even without code execution.
- No sandbox replaces document/tenant authorization.
- Even minimal template engines can allow loops/partials causing unbounded resource usage.

If a product genuinely provides a **user template editor**, design it as a **restricted code-execution feature**: separate permission model, sandbox, worker isolation, quotas, template review/versioning, and tests.

If a product merely wants to **display a filename**, **never compiling user content as templates** is vastly simpler and more secure.

## 43. Templates in databases or object storage

Some apps store template source in a database:

```text
tenant_template_id -> template source
```

Never equate storing source in a DB with **trusted source**. Write permission on that record can equal permission to alter rendering logic.

Distinguish:

- **System templates:** reviewed and deployed from repository/packages.
- **Partner/tenant templates:** content managed by external organizations with restricted permissions.
- **User-authored templates:** require sandboxing and safe execution environments if compilation is allowed.
- **Uploaded filenames:** metadata only, lacking authority to define template code.

Design:

1. Track template ID/version/source owner.
2. Enforce edit/publish/use permissions separately.
3. Sign or verify integrity per workflow if needed.
4. Never fall back from a system template to a user-writable template on name collision.
5. Enforce limits, cache isolation, and change auditing.
6. Disallow templates from importing/including arbitrary files/URLs.
7. Expose only necessary data/context.

A parameterized SQL query loading a template **does not prove the template source is safe when compiled by the engine**.

## 44. Template caches and multi-tenant isolation

Many template engines cache compiled templates by **template name** or loader key.

If an app lets users control raw names or builds template source from filenames, issues arise:

- Excessive cache entries exhausting memory.
- Cache key collisions across tenants.
- Rendering another tenant's source if keys lack tenant scoping.
- On-disk templates updated while caches remain stale.
- User-writable templates shadowing system templates.
- Non-standard keys polluting logs/metrics.
- Difficulty auditing which template actually ran.

Defenses:

- Fixed registry template names for system templates.
- For tenant templates, keys must include **tenant identity + template version** per architecture.
- Never use raw original filenames as global cache keys.
- Enforce cache bounds/eviction tuned to workloads.
- Never reuse contexts/compiled templates across permission scopes.
- Add negative tests for two tenants sharing identical display names.

**Proper caching does not replace renderer authorization.** It merely maintains consistency between the exact template source, version, and context.

## 45. Remote loaders and SSRF

A custom template loader may fetch templates from URLs or object storage. If callers influence URLs/paths, risks extend beyond traversal to:

- Out-of-policy network access.
- Fetching externally controlled template content.
- SSRF if the server connects to user-chosen network addresses.
- Redirect chains bypassing first-hop allowlists.
- Large or slow responses stalling the renderer.
- Information leakage if requests attach credentials/headers.

Safer flow:

```text
Template ID from API
       |
       v
Server-owned registry
       |
       v
Trusted template package / pinned object version
       |
       v
No arbitrary URL resolution
       |
       v
Template engine
```

If remote templates are unavoidable:

1. Resolve from authorized IDs, never arbitrary URLs.
2. Restrict scheme/origin/IP/redirect targets per SSRF policy.
3. Verify integrity/version and ownership.
4. Bound bytes/time/retries.
5. Isolate the source's sandbox/capabilities.
6. Never grant overly broad credentials to the loader.
7. Test network behavior in an isolated harness.

**Never declare a remote loader safe merely because it uses HTTPS**: HTTPS authenticates the transport origin, not whether the template source complies with policy.

## 46. Template rendering and unbounded resources

Even when the right template path is chosen, the output pipeline can exhaust resources:

- Template loops over overly long lists.
- Deeply nested includes/extends.
- PDF/HTML rendering with complex media/assets.
- Populating context from an unbounded file.
- Floods of preview requests.
- Template logic triggering N+1 DB/service calls per item.
- Regex/formatting over huge filenames or metadata.
- Image/XML/SVG parsers invoked during preview.

Defenses:

- Bound input filename/metadata lengths and file bytes.
- Cap row/item counts in context.
- Enforce render timeouts/worker quotas for adversarial workloads.
- Minimize template helpers performing I/O.
- Bound caches and apply request rate limits.
- Isolate preview workers from the main API if needed.
- Disable external resource fetching in PDF renderers unless needed, or enforce strict allowlists.
- Disallow users from modifying system templates/partials.

**Choosing the right template is necessary, yet insufficient to prove the entire render pipeline stays within cost and permission budgets.**

## 47. Error handling: never print raw paths or template sources

A loader can raise errors:

```text
TemplateNotFound: ...
Permission denied: ...
SyntaxError in template ...
```

Public responses must not contain:

- Absolute server filesystem paths.
- Full template search roots.
- Template sources containing sensitive details.
- Object storage credentials/token-bearing URLs.
- Unescaped raw filenames inside HTML error pages.
- Unnecessary stack traces and version strings.

Example response:

```json
{
  "error": {
    "code": "INVALID_TEMPLATE_SELECTION",
    "message": "Unable to render document for this selection.",
    "requestId": "opaque-request-id"
  }
}
```

Internal logs can record **request ID, template registry ID, loader ID, resource ID, error class, elapsed time**, and sizes; raw paths or file contents are unnecessary.

**Error pages are also template/render sinks.** Do not fix traversal only to introduce reflected XSS by concatenating filenames into error HTML.

## 48. Logging, metrics, and security investigation

A well-instrumented system tracks:

- Count of rejected template IDs.
- Template IDs/versions used (without logging source/contents).
- Missing-template counts per deployment.
- Access-denied/tenant-mismatch failures.
- Render duration/timeouts per template category.
- Blocked path-like inputs (as aggregated metrics).
- Cache hits/misses and memory consumption.
- Unicode/filename serialization failures.
- Post-deploy preview/download error rates.

Avoid:

- Writing raw filenames containing control characters into plain-text log lines.
- Logging intact tokens or signed URLs.
- Forwarding raw filenames into search systems without query binding.
- Rendering log dashboards with raw HTML.
- Using raw filenames as unbounded-cardinality metric labels.

**Template selection errors can indicate misconfiguration or adversarial probing**; metrics should distinguish them without leaking personal data.

## 49. Trust-boundary test matrix

| Test case | Control point | Expectation |
|---|---|---|
| `view=preview` | Template registry | Selects only the preview template |
| `view=summary` | Template registry | Selects only the permitted summary |
| `view=missing` | Registry | Reject/constant fallback per contract |
| `view=../internal` | Registry | Reject; never calls loader with raw string |
| `view=../../...` | Registry | Reject |
| `view=/absolute/path` | Registry | Reject |
| `view` containing `\` | Registry | Reject |
| `view` as array/object | Schema | Reject |
| Filename `report.pdf` | Context data | Displayed accurately |
| Filename containing `<tag>` | HTML output | Rendered as text, not an element |
| Filename containing `{{7*7}}` | Template source boundary | Displayed literally, not evaluated |
| Filename containing `../report.pdf` | File metadata | Does not influence template selection |
| Unicode filename | Output encoding | Displayed cleanly or rejected per policy |
| Another tenant's file ID | Authorization | Rejected before rendering data |
| Upload name matches system template | Loader isolation | Does not shadow system template |
| Symlink in upload directory | Filesystem boundary | Loader cannot read out-of-policy files |
| Multiple loader roots | Loader config | Only intended namespace is resolved |
| Remote template URL in input | SSRF/policy | Not fetched |
| Context with HTML markup | Autoescape | Text escaped for exact context |
| Export filename with CRLF | Header serializer | Rejected/escaped via field-specific API |
| Oversized render output | Resource budget | Bounded cleanly |
| Missing template | Error handling | No server paths/sources leaked |

**HTTP 200 is an insufficient oracle.** Verify the **actual template used, actual resource read, bound context, and safe output**.

## 50. Python pytest: verifying registry never reads raw view names

Assuming `choose_preview_template` and `PREVIEW_TEMPLATES` from Section 13:

```python
import pytest

@pytest.mark.parametrize("category,expected", [
    (FileCategory.IMAGE, "preview/image.html"),
    (FileCategory.PDF, "preview/pdf.html"),
    (FileCategory.TEXT, "preview/text.html"),
    (FileCategory.OTHER, "preview/unsupported.html"),
])
def test_category_to_template(category, expected):
    assert choose_preview_template(category) == expected

@pytest.mark.parametrize("candidate", [
    "../admin",
    "../../private/secret",
    "/etc/passwd",
    r"..\admin",
    "arbitrary.html",
    "",
    None,
])
def test_raw_template_names_not_valid_categories(candidate):
    with pytest.raises(ValueError):
        choose_preview_template(candidate)
```

**Important subtlety:** `FileCategory` subclasses `str`, so dictionary lookups with enum keys match string values too. In the current function, a raw string equal to an enum value would be accepted! Therefore tests should verify the contract **accepts only true enum instances**, rather than assuming type annotations enforce runtime types.

A stricter version of the policy:

```python
def choose_preview_template(category: FileCategory) -> str:
    if not isinstance(category, FileCategory):
        raise ValueError("Expected FileCategory")

    return PREVIEW_TEMPLATES[category]
```

This is a valuable lesson: **type hints do not enforce runtime types** in Python, and `(str, Enum)` inherits string equality/hashing. When business logic requires a trusted enum only, check/convert explicitly at the boundary.

## 51. JavaScript unit tests: template IDs cannot select paths

Assuming `VIEWS` and `selectTemplate` are exported:

```javascript
const VIEWS = Object.freeze({
  preview: "files/preview.njk",
  summary: "files/summary.njk"
});

function selectTemplate(candidate) {
  if (typeof candidate !== "string" ||
      !Object.prototype.hasOwnProperty.call(VIEWS, candidate)) {
    throw new Error("Invalid template ID");
  }
  return VIEWS[candidate];
}
```

Using the Node test runner:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

test("approved template IDs map to exact names", () => {
  assert.equal(selectTemplate("preview"), "files/preview.njk");
  assert.equal(selectTemplate("summary"), "files/summary.njk");
});

test("raw filenames/paths cannot become template names", () => {
  const bad = [
    "../admin", "../../secret", "/absolute",
    "\\\\server\\share", "C:\\private\\file",
    "preview.njk", "prototype", "constructor",
    "__proto__", "", null, [], {}
  ];

  for (const value of bad) {
    assert.throws(() => selectTemplate(value));
  }
});
```

This verifies the source-to-registry boundary. Integration tests are still needed to prove the controller **actually invokes `selectTemplate`**, with no leftover `res.render(req.query.template)` branch.

## 52. Testing source/data separation: filenames are never compiled

An illustrative Jinja2 test case running in an offline test environment:

```python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(["html", "xml"])
)

template = env.from_string(
    "<p>Filename: {{ filename }}</p>"
)

def test_filename_stays_data():
    unusual_filename = "{{7*7}}.txt"
    output = template.render(filename=unusual_filename)

    assert "{{7*7}}.txt" in output
    assert "49.txt" not in output

def test_html_metacharacters_are_escaped():
    output = template.render(
        filename="<b>report</b>.txt"
    )

    assert "&lt;b&gt;report&lt;/b&gt;.txt" in output
    assert "<b>report</b>.txt" not in output
```

Why is this test valuable?

- `{{7*7}}` is a **harmless illustrative text string**, accessing no files, commands, or real resources.
- When the selected template is a fixed source, `{{...}}` inside a **context value** is never parsed a second time as a template expression.
- HTML escaping ensures the filename never turns into element markup in HTML text output.
- The two assertions test **two distinct boundaries**: the template interpreter and the HTML parser.

You do not need dangerous expressions or real system access to prove **data is not compiled**.

## 53. Integration test: verifying what the loader actually selected

An integration test in Flask/Django/Express can **instrument template lookup** or use dummy templates with distinct ID markers:

```text
Preview template output:  data-view-id="preview"
Summary template output:  data-view-id="summary"
```

With request:

```text
GET /documents/doc_42/view?view=preview
```

Verify:

1. Middleware authenticates the test account.
2. Resource ID `doc_42` belongs to the rightful tenant.
3. Registry selects the `files/preview` constant.
4. Loader never receives raw filename/`view` as a path.
5. Output contains the marker of the **exact expected template**.
6. Filename appears as text with context-appropriate encoding.
7. No out-of-policy filesystem access occurs.
8. No second render/compile of the filename string occurs.
9. Missing/invalid view errors leak no stack traces.
10. Other users cannot view the same resource without permission.

In tests, a fake loader/spy can record the **requested template name**. That is clearer than merely asserting status 200 or searching for text shared across multiple templates.

## 54. Bounded property-based and fuzz tests

Input cases worth feeding into a generator:

- Leading/middle/trailing slashes and backslashes.
- `.`, `..`, repeated dot segments.
- Absolute paths, drive letters, and UNC.
- Unicode NFC/NFD, combining marks.
- Case variants and trailing dots/spaces.
- Harmless text template delimiters such as `{{...}}`, `{% ... %}`.
- HTML metacharacters `<`, `>`, `&`, quotes.
- Percent-encoded delimiters before/after URL decoding.
- Null bytes/CR/LF/control chars.
- Very long strings, empty values, numbers/objects/arrays.
- Names matching internal partials or template IDs.

Properties:

```text
For every accepted request:
  actual template name belongs to server registry
  original filename never appears as template source
  document access is authorized
  output filename is data, correctly encoded
  no unexpected filesystem/network resource is loaded

For every rejected request:
  no renderer reaches a raw template path
  no partial output or file write occurs
  error response is safe
```

Fuzz **pure selection functions** first; integration fuzzing should run against local staging fixtures with resource limits, never production or real files/URLs.

## 55. Testing symlink/path boundaries in a sandbox

If an application must call filesystem path APIs, containment tests should cover:

- Normal paths inside root.
- Paths pointing outside via dot segments.
- Absolute paths.
- Symlinks inside root pointing outside.
- Symlink chains or paths swapped between check and open.
- Windows filenames when deployed on Windows.
- Path encoding/Unicode/case behavior.
- Permission denied and missing files.

**Never test by accessing real sensitive files.** Create a **temporary root** and **dummy files with harmless markers** in a test sandbox; assert only that the API never opens the dummy file outside policy.

Race/TOCTOU conditions are hard to catch in a single unit test. Prefer designs with **no user-writable symlinks in the template root**, use handle-relative open APIs when real race resistance is needed, and test with an authorized harness.

**The template registry remains the primary barrier**; symlink tests are an added layer for true file APIs.

## 56. Case study: multi-tenant upload preview

### Context

A SaaS platform lets users upload and preview documents.

Initial flow:

```text
User uploads "invoice.pdf"
         |
         v
App saves original_filename
         |
         v
Preview API selects:
  "templates/" + original_filename + ".html"
         |
         v
Template engine renders
         |
         v
HTML preview
```

The app occasionally returned missing-template errors and sometimes picked the wrong template when a filename matched an internal view name. Meanwhile, a background worker concatenated the filename into notification email source.

### Root causes

1. Using **metadata** as a template name.
2. No functional registry.
3. Mixing preview selection with file extension/MIME classification.
4. Loader root held many internal/partial templates.
5. DB-stored filenames were treated as trusted in workers.
6. Email template source was built by string concatenation.
7. No tests separating path selection from SSTI.
8. Inconsistent authorization across tenants and preview routes.

### Redesigned flow

```text
Upload
  |
  v
Generate storage ID, save file bytes
  |
  v
Store original filename as metadata
  |
  v
Validate file type/category under server policy
  |
  v
Preview request by document ID + view enum
  |
  v
Authenticate user & authorize document/tenant
  |
  v
Select server-owned template registry entry
  |
  v
Render trusted template with:
  filename = user metadata (DATA)
  file category and safe preview URL = server data
  |
  v
HTML output with context-aware encoding
```

Notification workers use a **fixed** email template:

```text
"File {filename} has been uploaded"
```

where `{filename}` is strictly a data placeholder rendered/escaped per context by the framework; raw filenames are never compiled as template code.

### Regression tests

| Case | Expected outcome |
|---|---|
| Upload `invoice.pdf` | Saved under storage ID; displays original name |
| Upload `../internal.html` | Cannot alter template name or storage path |
| Upload name matching a partial | Cannot shadow system template |
| Filename with `{{7*7}}` | Displayed literally; not evaluated |
| Filename with `<b>` | Escaped in HTML preview |
| View ID outside registry | Rejected 400 or policy fallback |
| File ID from another tenant | Rejected 403/404 per authorization |
| Spoofed extension/MIME | Classified and handled per server policy |
| Unicode filename | Displayed accurately, never becomes path |
| Template file removed in staging | Controlled error, no raw fallback |
| Preview/email workers | Same data/source separation |
| Symlink in upload dir | Loader cannot select it as a template |
| Oversized file | Quota/file-parser policy triggers |
| Render under bounded load | Remains within resource budgets |

### Conclusion

**Do not patch by adding more character-banning regexes on filenames while still using them as template paths.** Change the architecture: **filenames are metadata only**, documents are selected by **authorized resource IDs**, and templates are selected via a **server-side registry ID**.

## 57. Common misconceptions

### "Just strip `../` to eliminate path traversal"

No. Other platform separators, absolute paths, normalization, symlinks, loader behaviors, and authorization all exist. More importantly, filenames should never act as arbitrary template paths in the first place.

### "If the template loader blocks traversal, anyone can choose any template"

No. Users could still select a **valid template inside root** outside their feature scope or permissions.

### "A template with a `.html` extension is definitely safe"

No. `.html` proves neither trusted source nor render permission; engines can still evaluate expressions inside it.

### "HTML escaping stops SSTI"

No. SSTI occurs when data enters **template source prior to compilation**. HTML escaping handles the browser output context, not source/data separation.

### "Just use a sandboxed template engine"

No. Sandboxes have limits and depend on exposed helpers/permissions; when merely displaying a filename, never compile it as a template.

### "A filename stored in the database is already trusted"

No. Data from DB/queues can still originate from earlier user input and enter a new sink.

### "Using `path.join` automatically blocks traversal"

No. Join constructs path syntax; it is not a containment or permission check. Namespace/authorization and symlink/race controls are required, and template selection should use a registry.

### "Original filename has no slashes so it's safe as a template name"

Insufficient. Dynamic template selection can still let users pick internal templates, and compiling text into template source is a separate risk.

### "If the template renders, the uploaded file is safe too"

No. File contents may require malware scanning, parser hardening, content-type policies, and dedicated sandboxing.

### "All template frameworks share identical escaping behavior"

No. Contexts, autoescape modes, raw output helpers, and engine-specific syntax differ. Test on the actual runtime.

### "Just checking `fileId` exists is enough"

No. Existence does not mean the user is authorized to view or export that document.

### "A quick benchmark proves template source cannot cause resource abuse"

No. Caches, includes, loops, PDF renderers, and external resources can create separate exhaustion paths; budgets and tests are required.

## 58. Codebase review workflow

When auditing a file preview/report/email feature:

1. **Locate sources:** `filename`, `originalname`, `name`, `fileId`, `templateName`, `view`, `layout`, `theme`, manifest keys, DB/queues.
2. **Locate template sinks:** `render_template`, `render`, `get_template`, `from_string`, `Template(...)`, `renderString`, `compile`, dynamic `include`/`extends`.
3. **Locate filesystem sinks:** `open`, `readFile`, `writeFile`, archive extraction, storage SDKs, and custom loaders.
4. **Verify source/data boundary:** is any raw filename concatenated into template source before compiling?
5. **Verify selection authority:** does the template name come from a server registry or raw request/metadata?
6. **Verify namespaces:** are template roots read-only, free of user-uploaded files, or using multiple loaders?
7. **Check path canonicalization:** separators, absolutes, Unicode, symlinks, TOCTOU, and decode layers.
8. **Check resource authorization:** actor, tenant, document ID, template entitlement.
9. **Check content classification:** who decides file category/MIME/extension?
10. **Check output sinks:** HTML, URL, JS, CSS, email, PDF, `Content-Disposition`, logs.
11. **Check template helpers:** do any perform I/O, network, DB, filesystem, subprocess, or expose privileged objects?
12. **Check includes/partials:** can dynamic names reach internal/system templates?
13. **Check template caches:** keys, scope, tenant isolation, invalidation, and DoS.
14. **Check background jobs:** is DB/queue file metadata revalidated at render time?
15. **Add regression tests:** accepted IDs, rejected paths, syntax-looking filenames, Unicode, tenant isolation.
16. **Add observability:** template selection errors, performance, caches, permissions.
17. **Review loader/version/deployment changes:** default escaping, search paths, and symlink behavior can change.

**Never look only for `../` regexes.** Trace from input through **resolver, compiler, output formatter, and authorization**.

## 59. Implementation checklist: Templates from filenames

- [ ] Distinguished **original filename** from template ID, storage ID, and filesystem path.
- [ ] Never using raw original filename as template name or template source.
- [ ] Template IDs constrained by server-managed enums/registries.
- [ ] Template paths kept in trusted, reviewed code/configuration.
- [ ] Disallowed users from selecting internal/admin/partial templates outside entitlement.
- [ ] Checked authentication and resource-level authorization prior to rendering.
- [ ] Filenames passed strictly as context variables.
- [ ] Never concatenating filenames into `from_string`/`Template(...)`/`renderString` source.
- [ ] Template source deployment is read-only; upload dir separated from template root.
- [ ] Custom/multiple loaders never fall back to user-writable namespaces out of policy.
- [ ] Dynamic `include`/`extends`/`import` controlled via registry.
- [ ] File categories determined by server-controlled classifiers, never extensions alone.
- [ ] Input type/length/Unicode/control-character validation enforced on display filenames.
- [ ] Path separators, absolute paths, Windows/UNC, and encoded variants handled per platform.
- [ ] Never relying on string prefixes/`path.join` alone to conclude containment.
- [ ] Where paths must be opened, symlinks and TOCTOU addressed via proper filesystem design.
- [ ] Storage filenames/keys server-generated, never raw `originalname`.
- [ ] HTML filename output escaped for exact context; no raw/unescaped tags.
- [ ] Filenames in URL/JS/CSS/email/headers use dedicated policies, never reusing HTML escaping.
- [ ] Download `Content-Disposition` uses a dedicated serializer for Unicode filenames.
- [ ] User-authored templates enforce sandboxing, capability limits, quotas, and separate permissions.
- [ ] System template sources cannot be shadowed by user-editable templates.
- [ ] Template caches bounded and scoped by tenant/version.
- [ ] Remote template loaders never fetch arbitrary user URLs; SSRF controls applied if used.
- [ ] Rendering/file conversion enforces body/CPU/memory/time/concurrency limits.
- [ ] Template errors leak no root paths, secrets, source, or raw user metadata.
- [ ] Logs and metrics never use raw filenames as unbounded-cardinality field labels.
- [ ] Unit tests check exact registry mapping and rejected paths.
- [ ] Tests prove filenames containing `{{7*7}}` remain plain text.
- [ ] Tests prove HTML markup in filenames is encoded in HTML text context.
- [ ] Integration tests verify the exact template requested by the loader and the exact file opened.
- [ ] Other tenants cannot pick out-of-scope templates or documents.
- [ ] Second-order import/queue/email workflows uphold the same source/data separation.
- [ ] Regression tests re-run after upgrading Jinja2/Django/Nunjucks/EJS/Thymeleaf or changing loader config.

## 60. Relation to other injection classes

**Templates from filenames** intersects multiple interpreter layers, so every sink requires its own defense:

| Class | Data boundary | Primary defense |
|---|---|---|
| **Template selection/path traversal** | Filename → template loader/path | Server-owned ID/registry, loader root, authorization |
| **Server-side template injection (SSTI)** | Filename/text → template source | Never compile data, bind context, restrict helpers |
| **File inclusion/LFI** | Untrusted path → file/template lookup | Fixed namespace, file-access policy, no arbitrary paths |
| **Path traversal/TOCTOU** | Path string → filesystem object | Containment/handle APIs, symlink controls, permissions |
| **XSS/HTML injection** | Filename → browser HTML | Context-aware output encoding, safe DOM APIs |
| **CSS/URL injection** | Filename → CSS `url()`/`href` | Asset/route IDs, URL policy, CSS grammar |
| **HTTP header/CRLF injection** | Filename → `Content-Disposition` | Field-specific serializer, control/length validation |
| **SQL/NoSQL injection** | Metadata → query | Parameterized SQL/schema/DSL allowlist |
| **OS command/argument injection** | Filename → shell/CLI | No raw shell; fixed executable/argv/operand policy |
| **XML/XXE** | Uploaded XML/SVG → XML parser | Disable DTD/external resolution, resource limits |
| **Regex/ReDoS** | Filename → regex matching | Simple patterns, length limits, bounded algorithms |
| **Prompt injection** | Filename/metadata → AI/tool prompt | Data/instruction separation, tool authorization |

A filename can flow through **upload parser → DB → template loader → HTML renderer → download header → log viewer**. Safety at an earlier stage grants no privilege at the next.

## 61. Summary

**Templates from filenames** teaches us **never to grant control over template loaders or template compilers to untrusted metadata**. Clearly distinguish:

- **Filename:** document metadata, typically supplied by users or partners.
- **Template ID:** controlled business selection mapped to constant template paths.
- **Template source:** system code/logic, never a text string for inserting filenames prior to compilation.
- **Render context:** where filenames are passed for display as data with proper output encoding.

Preferred strategy: **document ID + authorization → server-side file category/enum → trusted template registry → render filename as context data → encode per output sink**. When real file paths must be handled, apply dedicated containment/symlink/TOCTOU policies; if users are allowed to author templates, enforce dedicated sandboxes and permission models rather than sharing the system template pipeline.

Testing must prove **the right template is selected, the actual file accessed is authorized, template syntax in filenames is never executed, HTML output is safe, and no out-of-contract side effects occur**. This is context-aware injection prevention: **data stays data, while template sources and authorized paths remain under the application's control**.
