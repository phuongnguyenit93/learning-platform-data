# What Is Canonicalization? Normalizing Representations Before Making Security Decisions

> **Chapter:** Canonicalization  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Scope:** How to convert different representations of the same value into a consistent form, security flaws caused by inconsistent decoding/normalization across layers, and the role of canonicalization in preventing SQL/NoSQL injection, OS command injection, LDAP/XPath, template injection, XSS, and prompt injection.

## Learning Objectives

After this lesson, you can:

1. Explain what **canonicalization (converting to canonical form)** is and why a single value can have multiple representations.
2. Distinguish canonicalization from **decoding**, **normalization**, **input validation**, **sanitization**, and **output encoding**.
3. Identify risks when proxies, WAFs, frameworks, applications, and downstream services decode/normalize differently.
4. Design an intentional data interpretation pipeline: parse according to protocol, apply necessary transformations, validate on the form that will actually be used, and defend at each consuming sink.
5. Evaluate cases involving percent encoding, Unicode, file paths, URLs/hostnames, HTML entities, and multi-layer encoded strings.
6. Write test cases for data paths with multiple representations without relying on stripping a list of “dangerous” characters.

## 1. What Is Canonicalization?

**Canonicalization** is the process of converting an object or value that can be represented in multiple ways into **one consistent agreed-upon form** for processing, storage, comparison, or decision-making. Which transformation is considered correct depends on the *data domain* and *application rules*.

For example, in an application that treats usernames as case-insensitive, `Alice`, `ALICE`, and `alice` can be normalized to a single login key `alice`. However, if it is a password or a case-sensitive token, arbitrarily converting `Alice` to `alice` will **alter the value** and may break correctness or integrity.

Another example involves Unicode: the displayed character “é” can be represented by the code point `U+00E9`, or the letter `e` (`U+0065`) combined with an acute accent (`U+0301`). Under a Unicode NFC policy, both can share the same canonical form. This is useful when comparing certain types of names or labels, but not every string should automatically undergo NFC/NFKC.

### A Single Value Can Pass Through Multiple Representations

| Intended Value / Meaning | Possible Representations | Considerations |
|---|---|---|
| `/` character in a URL | `/` or `%2F` | At which layer will the URL parser or router decode it? Is a path separator allowed inside a segment? |
| Parent path | `../` or `%2e%2e%2f` | Does the filter see the post-decode data the same way as the file access layer? |
| Accented letter string | `\u00E9` or `e\u0301` | Is Unicode normalization applied for this data domain? |
| Username | `Alice` / `ALICE` / `alice` | Is there a case-insensitive policy? |
| HTML text | `<` or `&lt;` in HTML source | Is the content plain text, HTML markup, or an already-decoded value? |
| Hostname | `EXAMPLE.COM` and `example.com` | When checking the host, is a uniform parser/hostname comparison standard used? |

The strings above are not always equivalent in every context. For example, `%2F` only has special meaning when interpreted as part of a URL; in an ordinary text string, it is simply three characters: percent, digit 2, and letter F.

## 2. How Does Canonicalization Differ from Other Operations?

Several terms are easily used interchangeably, but they serve different purposes:

| Operation | Purpose | Example | Limitations |
|---|---|---|---|
| **Decoding** | Convert a format/protocol-encoded representation back into the underlying data | Percent-decode `%2F` to `/` during URL parsing; decode JSON escape `\u0061` to `a` | Decoding at the wrong layer or multiple times can produce unexpected syntax. |
| **Normalization** | Apply standard representation rules within a domain | Unicode NFC; OS-specific path separator normalization | Can lose meaningful distinctions if applied arbitrarily. |
| **Canonicalization** | Choose one consistent form for processing/comparing objects | Store username keys as lowercase ASCII per policy | Only meaningful when “the same value” is clearly defined. |
| **Validation** | Determine whether data satisfies the contract/value domain | Valid ID; quantity 1–20; path belongs to an allowed directory | Does not replace defenses at SQL, shell, HTML, or template sinks. |
| **Sanitization** | Remove/transform disallowed components in a specific format | Sanitize HTML when allowing users to author a limited set of tags | Sanitizer must match context; generic cleaning does not guarantee safety. |
| **Output encoding** | Represent data so it is not interpreted as syntax at the output destination | HTML-escape data when placing it into HTML text | Must match the **output sink**; HTML escaping does not replace SQL parameterization. |

A transformation such as `toLowerCase()` may belong to a *username* canonicalization policy, but it is inappropriate for passwords, verification codes, signatures, hashes, opaque identifiers, or user content that must be preserved verbatim. **Defining a canonical form** must be based on the field's function, not on a wish to “turn every input into a safe one.”

## 3. Why Does Canonicalization Relate to Injection?

Many applications have a processing chain consisting of a gateway/WAF, reverse proxy, framework, middleware, business logic, and drivers or downstream services. Each layer may read and transform data differently.

```mermaid
flowchart LR
    A["Original request<br/>%2e%2e%2f"] --> B["Proxy / WAF<br/>inspects data"]
    B --> C["Router / framework<br/>decodes URL"]
    C --> D["Application<br/>validates / processes"]
    D --> E["File API or<br/>downstream service"]
    E --> F["Impact on resource"]
```

If a security filter inspects the string **before decoding**, while the underlying application uses the string **after decoding**, the two layers may make different decisions on the same request. An attacker can exploit that gap to bypass checks. This is a **canonicalization mismatch** flaw (inconsistent representation across layers).

### 3.1. Checking Paths Before Percent-Decoding

Suppose a document download endpoint accepts a filename from the URL. Dangerous pseudocode:

```ts
const rawPath = req.query.file as string;

if (rawPath.includes("../")) {
  throw new Error("Forbidden");
}

// Another function decodes after the check.
const decoded = decodeURIComponent(rawPath);
return readFileFromStorage(decoded);
```

The illustrative input `%2e%2e%2f` can turn into `../` after percent-decoding. Checking the string before decoding can miss a path structure that only appears at the usage step. In real-world frameworks, query parameters may **already be percent-decoded** before reaching route code; the example above illustrates disagreement between layers, not an implication that every framework returns raw strings.

A better approach is to avoid letting users choose system paths directly: the client sends a document ID, and the server looks up the record and verifies permissions. If handling user-supplied names/paths is unavoidable, parse/decode according to **one consistent contract**, check the path form actually used by the filesystem, and confine resources within an allowed directory.

### 3.2. Double Decoding: Once or Twice?

Consider a URL string encoded in two layers:

```text
%252e%252e%252f  --decoded once-->   %2e%2e%2f
%2e%2e%2f        --decoded again-->  ../
```

If the security layer decodes once while the consuming layer decodes a second time, `../` may only appear after passing checks. The defense is **not** to recursively decode all inputs until they “stop changing”: doing so can turn valid data into a different value, cause logic bugs, and expand the attack surface.

Instead:

1. Clearly define **which layer is responsible for decoding** each data format.
2. Do not call a decode function again on a value the framework has already decoded, unless the field's protocol specifies an additional encoding layer.
3. If the contract does not allow nested encoded data, reject ambiguous input forms according to a defined policy.
4. Validate on the final value **actually used by the business logic**, not only on an intermediate string.
5. When forwarding to another service, align on the data contract so that service does not unexpectedly interpret an additional layer.

### 3.3. Unicode Normalization and Visually Similar Strings

Unicode defines forms such as **NFC, NFD, NFKC, and NFKD**:

- **NFC/NFD** apply canonical equivalence; NFC generally chooses composed code points where possible, whereas NFD decomposes components. These are representation differences, not character-safety rules.
- **NFKC/NFKD** additionally apply compatibility equivalence: some characters may be replaced with other forms to unify comparison, but the changes can affect original meaning or presentation.
- **Case folding** supports case-insensitive comparison under a specific policy; `toLowerCase()` in a programming language is not automatically equivalent to the full Unicode case folding algorithm.
- **Confusable characters** are characters that look alike but do not necessarily share the same Unicode canonical form. NFC/NFKC does not solve all impersonation (homograph) risks.

JavaScript example:

```js
const composed = "\u00E9";          // é as a single code point
const decomposed = "e\u0301";       // e combined with acute accent

console.log(composed === decomposed);                  // false
console.log(composed.normalize("NFC") ===
            decomposed.normalize("NFC"));              // true
```

If the application identifies usernames by a canonical key, apply the same policy across registration, login, search, duplicate checks, and database uniqueness constraints. Do not use Unicode normalization as an “anti-injection” filter, and do not apply NFKC to fields where exact characters must be preserved.

## 4. No Single Canonicalization Algorithm Fits Every Field

The right normalization depends on data semantics:

| Data Domain | Potentially Suitable Policy | What Not to Assume |
|---|---|---|
| Application-created username/login ID | Allow only a specific character set; intentional NFC/case policy; one unique key in DB | Do not apply username policy to transform passwords or tokens. |
| Display name / comment | Preserve necessary content; NFC if the product has comparison reasons | Do not strip quotes, brackets, or HTML characters en masse just to “prevent SQL/XSS.” |
| Email | Parse and validate per contract; product-specific policy for domain and address | Do not assume the local-part of every email is case-insensitive. |
| External URL | Use a standard URL parser; verify protocol, hostname, port, access rights/redirect | URL normalization does not by itself protect against SSRF or malicious redirects. |
| System path | Use OS path rules, handle symlinks, and check the real root directory | Do not rely on plain string `startsWith(root)`. |
| Signed data or opaque token | Preserve bytes/representation per signing protocol; canonicalize only per that specification if applicable | Do not arbitrarily trim, lowercase, Unicode-normalize, or re-serialize before verification. |
| Numeric/unit input | Parse accepted format; convert to specified numeric type and unit | Do not guess decimal separators, locales, or units. |
| HTML content | Decide between plain text or allowed HTML; sanitize/escape per output context | Decoding entities before inserting into HTML does not guarantee safety. |

Good canonicalization ensures **multiple representations are treated consistently according to the right rules**. Wrong canonicalization can break data integrity, cause authentication failures, create key collisions, or cause the system to validate one value while using another.

## 5. Designing a Safe Data-Processing Pipeline

A general pipeline for untrusted input fields:

```mermaid
flowchart TD
    S[Bytes from client / external source] --> B[Limit size, method, media type]
    B --> P[Parse per protocol at a defined layer]
    P --> C[Canonicalize field when required by contract]
    C --> V[Validate structure and semantics on value to be used]
    V --> A[Check identity and permissions on resource]
    A --> U[Business logic]
    U --> D{Where does data go?}
    D -->|SQL / NoSQL| Q[Parameterize / server-built query structure]
    D -->|HTML / template| H[Render text, escape, or sanitize per context]
    D -->|Shell / file / LDAP / XPath| O[Sink-specific API and structural controls]
    D -->|LLM / tool| M[Separate data/instructions, restrict permissions]
```

Note: this model illustrates responsibilities, not a requirement that every endpoint run middleware in the exact order shown. For instance, authentication may happen before body parsing to limit resource usage for unauthenticated clients.

Key decisions:

**One owner per interpretation step.** Before calling `decodeURIComponent`, know whether the router already percent-decoded it. Before calling `JSON.parse`, know whether the body parser already produced an object. Canonicalize a field only when the contract requires it.

**Validate on the data actually used.** If the application uses a resolved path, checks must examine the post-resolve path, not only the raw path. If usernames are stored as lowercase ASCII, uniqueness must be enforced on that key.

**Do not let downstream silently alter value semantics.** Other software, DB collations, OS path APIs, or proxies may apply their own policies. Understand which policies can affect comparisons and authorization.

**Canonicalization does not “disarm” syntax by itself.** Normalized data remains untrusted: SQL requires parameterization; HTML requires output encoding; OS commands require non-shell APIs; XSS, LDAP, XPath, templates, and prompt injection require context-appropriate defenses.

## 6. Example: Canonical Username in an API

Suppose a product specifies that **login IDs consist only of ASCII letters, digits, and underscores**, 3–30 characters long, **case-insensitive**. This is a concrete policy, so we can define a consistent canonical key.

```ts
import { z } from "zod";

const rawBodySchema = z.object({
  username: z.string(),
  displayName: z.string(),
}).strict();

const usernameKeySchema = z.string()
  .min(3)
  .max(30)
  .regex(/^[a-z0-9_]+$/);

const displayNameSchema = z.string()
  .trim()
  .min(1)
  .max(120);

function validateRegisterBody(body: unknown) {
  const raw = rawBodySchema.parse(body);

  // Application rule: usernames are distinguished by an ASCII lowercase key.
  // Do not apply this rule to passwords, tokens, or displayName.
  const usernameKey = usernameKeySchema.parse(
    raw.username.toLowerCase()
  );

  const displayName = displayNameSchema.parse(raw.displayName);

  return { usernameKey, displayName };
}
```

Expected results:

| Incoming `username` | `usernameKey` | Result |
|---|---|---|
| `Alice_01` | `alice_01` | Valid |
| `ALICE_01` | `alice_01` | Same key; does not create a second duplicate account |
| `a` | — | Invalid: shorter than 3 characters |
| `alice admin` | — | Invalid: contains whitespace |
| `a/b` | — | Invalid per allowlist |
| `éloise` | — | Invalid because policy accepts ASCII only |

This example does not require Unicode normalization because the policy **accepts ASCII only** after lowercasing. If the product supports Unicode usernames, design dedicated NFC/case-folding, confusables, and uniqueness policies before implementation. **Maintain a unique constraint on the `username_key` column in the database** to prevent two concurrent requests from creating duplicate keys, in addition to application-layer checks.

A common mistake: `displayName` may legitimately contain quotes or `<`, `>` characters under product rules. This string must be stored using parameterized queries and escaped/rendered appropriately for the display context. Do not pass `displayName` through `usernameKey`'s canonicalization rules.

## 7. Example: File Paths and Root Directory Containment

Paths are where canonicalization has direct security consequences. `a/../b`, relative paths, absolute paths, and symlinks can point to locations different from the initial string appearance.

A common mistake:

```ts
// NOT sufficiently safe: string prefix can match misleadingly.
if (candidatePath.startsWith("/srv/files")) {
  // For example, /srv/files-backup also starts with /srv/files.
}
```

For systems that allow reading **existing files** under a fixed directory, both real paths and directory relationships can be used. Node.js example on a Unix-like OS:

```ts
import path from "node:path";
import { realpath } from "node:fs/promises";

const STORAGE_ROOT = "/srv/app/attachments";

async function resolveExistingAttachment(userPath: string) {
  if (userPath.includes("\0")) {
    throw new Error("Invalid file path");
  }

  const root = await realpath(STORAGE_ROOT);
  const candidate = path.resolve(root, userPath);

  // Also resolves symbolic links of an existing target.
  const resolved = await realpath(candidate);
  const relative = path.relative(root, resolved);

  const escapesRoot =
    relative === ".." ||
    relative.startsWith(".." + path.sep) ||
    path.isAbsolute(relative);

  if (escapesRoot) {
    throw new Error("File is outside allowed storage");
  }

  return resolved;
}
```

Things to understand:

- `path.resolve` handles `.` and `..` according to OS conventions, while `realpath` resolves symlinks on existing paths.
- `path.relative` checks directory containment along segment boundaries, unlike plain string `startsWith(root)`.
- The snippet only illustrates checking **at resolution time**. If an attacker can alter symlinks or directory structure between check and open, a **TOCTOU race** (time-of-check/time-of-use) can still occur. Proper filesystem permissions, avoiding writable directories controlled by untrusted parties, or using platform-appropriate directory-handle / no-follow file-opening APIs are needed.
- The snippet does not yet authenticate the user or authorize access to the attachment. Checking “inside directory” does not mean the caller is allowed to read the file.
- Paths arriving from URLs may already have been percent-decoded by the router. Avoid decoding again. On Windows, rules for separators, drive letters, UNC paths, and device names differ from POSIX.

**Preferred application design:** the client sends a document ID; the server checks permissions on the record and maps that ID to a server-managed path. This reduces the need for user-controlled arbitrary paths.

## 8. URL Canonicalization and Resource Access Restrictions

When an application receives a URL from a client, checking hostnames via substring search is dangerous:

```ts
// UNSAFE: fake host or userinfo can make the string contain
// a trusted domain name while actually pointing elsewhere.
if (inputUrl.includes("trusted.example")) {
  // Allow fetch!
}
```

For example, `https://trusted.example@other.example/resource` has the real hostname `other.example`; the `trusted.example` portion before `@` is **userinfo**.

Use a standard parser and validate the parsed components:

```ts
function parseAllowedUrl(value: string): URL {
  const url = new URL(value);

  if (url.protocol !== "https:") {
    throw new Error("Only HTTPS is allowed");
  }

  if (url.username || url.password) {
    throw new Error("Userinfo is not allowed");
  }

  const allowedHosts = new Set(["files.trusted.example"]);
  if (!allowedHosts.has(url.hostname)) {
    throw new Error("Host is not allowed");
  }

  if (url.port && url.port !== "443") {
    throw new Error("Port is not allowed");
  }

  return url;
}
```

A URL parser provides a consistent interpretation of protocol, hostname, userinfo, port, and path. However, if the backend **actually sends an HTTP request to this URL**, SSRF prevention also requires checking destination DNS/IPs, private/internal/metadata networks, redirects, DNS rebinding, and appropriate egress policies. Those checks are independent of canonicalization. The URL parser may normalize certain components such as hostname and default port; tests should follow actual library behavior rather than hand-rolled string comparisons.

## 9. Injection Scenarios Involving Multiple Representation Layers

### 9.1. HTML Entities and XSS

Suppose user text contains `<` or HTML source contains `&lt;`. An HTML parser can decode entities according to HTML context. If an application manually decodes entities and then assigns the result to `innerHTML`, data that was originally plain text can be interpreted as markup.

```js
// Unsafe if data is untrusted.
element.innerHTML = userContent;

// Safe when only plain text display is required.
element.textContent = userContent;
```

When the product permits a subset of HTML, use a maintained HTML sanitizer tailored to **that context**, and do not add post-sanitization decode layers that change the meaning of the result. Content Security Policy can help reduce XSS impact, but does not replace safe rendering mechanisms.

### 9.2. SQL and NoSQL

Name canonicalization or filtering is **not** how SQL injection is prevented. The input `O'Neil` is a valid name despite containing a quote. SQL is safe through parameter binding:

```ts
await db.query(
  "SELECT id FROM customers WHERE display_name = $1",
  [validatedName]
);
```

For NoSQL, do not pass the raw body as a filter/update object capable of specifying operators:

```js
// Dangerous if the client supplies an object containing special operators.
await users.findOne(req.body);

// Build the query structure in code after validating exact types.
await users.findOne({ email: parsed.email });
```

Normalized data must still conform to a schema. For column names, sort directions, or SQL identifiers that cannot be bound as values in many drivers, map client choices to a **fixed allowlist**.

### 9.3. OS Command, LDAP, XPath, and Templates

After canonicalization, a string can still contain characters meaningful in shells, LDAP, XPath, or templates. If data is used directly to construct a command or expression, injection vulnerabilities remain.

- **OS command:** prefer libraries; if running an executable is necessary, avoid a shell and pass separate arguments; watch out for programs interpreting an argument as an option.
- **LDAP/XPath:** use parameterized APIs or expression-specific escaping when parameterization is unavailable; do not substitute HTML escaping.
- **Template injection:** use application-controlled templates and pass user content as data; do not compile client-supplied strings as template source.

### 9.4. Prompt Injection

An AI system may ingest data from documents, webpages, emails, or request bodies. Unicode transformations, decoding, or whitespace normalization can support **format handling** per contract, but they do not turn that text into trusted instructions. Untrusted content can still contain requests violating system policy.

Maintain data/instruction source separation, limit tool permissions, validate parameters before executing actions, and confirm sensitive actions appropriately. Canonicalizing or stripping isolated keywords is insufficient to prevent prompt injection.

## 10. Common Implementation Pitfalls

### 10.1. Canonicalizing Too Early or in the Wrong Place

Applying `trim()` to signed tokens, lowercasing passwords, or performing Unicode conversions outside the protocol can break proper verification. For signed webhooks, signatures must sometimes be verified on **raw bytes** before parsing or re-serializing; follow the provider's signature specification.

### 10.2. Comparing One Value and Using Another

A filter layer checks `rawInput`, while access logic uses `decode(rawInput)`. Or permissions are checked on document ID form A, while the resolver uses ID form B after normalization. To avoid this, make decisions on **the same interpreted object** that the final operation uses.

### 10.3. Normalization Collision

Two different inputs can resolve to the same canonical key. This may be desirable for case-insensitive usernames, but requires duplicate checks and DB unique constraints. Do not silently overwrite existing data or allow two accounts to own the same post-normalization key.

### 10.4. Reflexively Calling `decodeURIComponent` Multiple Times

If the router has already decoded query/path parameters, decoding again violates the contract. If a URL contains invalid percent sequences, some decoders throw errors; handle these as malformed input rather than letting exceptions leak stack traces.

### 10.5. Relying on a Character Filter

Banning `'`, `<`, `/`, or the keyword `SELECT` does not handle context structure, can break legitimate data, and creates a false sense of security. Define the field's purpose and apply defenses appropriate to the sink.

### 10.6. OS and Library Differences

`path` on Linux/Windows, URL parsers, proxies, and DB collations may interpret separators, casing, Unicode, and paths differently. Test on the actual deployment platform and across multi-service paths; do not assume a single `replace` in code behaves identically across all environments.

## 11. Testing Canonicalization

Testing must cover **equivalent, similar-looking, non-equivalent representations**, and syntax error cases. Observe both responses and the actual resources accessed.

| Test Case | Example | Expectation |
|---|---|---|
| Unicode canonical equivalence | `\u00E9` and `e\u0301` | Fields with an NFC policy: same canonical form; byte-preserving fields: not altered arbitrarily. |
| Username casing | `Alice` and `ALICE` | If defined as case-insensitive: same key, unique constraint prevents duplicate registration. |
| Disallowed Unicode | ASCII username receiving `é` or ASCII lookalike | Reject per policy; do not confuse with a valid username. |
| Percent-encoded separator | `%2F`, `%2e%2e%2f` | Router and business logic use a consistent decode convention; no access outside directory/permissions. |
| Double encoding | `%252e%252e%252f` | Not automatically decoded multiple times outside the contract; does not bypass validation. |
| URL userinfo | `https://trusted.example@other.example` | Host determined by URL parser; not allowed through allowlist due to substring match. |
| Prefix-similar path | `/srv/files-backup` when root is `/srv/files` | Check directory relationship, not just string prefix. |
| Symlink inside directory | Link inside root pointing outside | Resolve real path and deny out-of-scope access. |
| HTML entity | Strings containing `&lt;`, `<` | Render per text/HTML policy; no unintended script execution. |
| Quotes in valid values | `O'Neil` | Does not alter SQL due to parameter binding; data not arbitrarily truncated. |
| Sensitive token | Token with meaningful case and whitespace | Preserved and verified per specification; not arbitrarily trimmed/lowercased. |
| Malformed encoding input | Invalid percent-escape, invalid UTF-8 bytes | Return controlled error; no ambiguous processing state. |
| Gateway/app discrepancy | Same string passing through proxy, router, middleware | Layers agree on parsing; checks enforced on the final used value. |

A useful testing workflow:

1. Record the **raw form**, post-parser form, canonical form (if any), and the final value entering the operation. Use controlled test logging without exposing tokens or sensitive data.
2. Write tests at real HTTP boundaries rather than only unit-testing a normalize function; verify how the framework and proxy handle encoding.
3. For multi-service applications, test data along the actual path and try encoding variants supported by the contract.
4. Check side effects: which file is actually read, which record is modified, which resource is authorized, or how content is rendered.
5. For unique fields, test concurrent account creation/key collisions and cases where one canonical key maps from multiple inputs.

## 12. Scenario Exercise

A document storage service has an endpoint:

```http
GET /download?file=%252e%252e%252fsecrets.txt HTTP/1.1
Host: files.example
```

Hypothetical pipeline:

- The gateway percent-decodes once and checks whether the string contains `../`.
- The application takes the value forwarded by the gateway and calls `decodeURIComponent` again.
- The application concatenates the result onto the storage path without checking the real path or access permissions.

**Questions:**

1. What is the value of `file` after the first decode step? After the second?
2. Why might the gateway miss `../` while the application still uses a parent path?
3. If the gateway is changed to decode repeatedly until it stops changing, is that enough to solve the problem?
4. What design better limits errors if the client only needs to download authorized files?
5. Even after verifying a path is inside the directory, what risks remain?

**Suggested answers:** after one decode it is `%2e%2e%2fsecrets.txt`; after two decodes it is `../secrets.txt`. The mismatch across layers causes validation to run on a different representation than the one used. Switching to repeated decoding is not a general solution; the system should have a consistent decode contract, use server-mapped document IDs to resources, check permissions by ID, and use safe path APIs if paths are truly needed. After path checks, risks remain from symlinks/TOCTOU, unauthorized access, and misconfigured storage permissions.

## 13. Design and Review Checklist

- [ ] Defined **canonical form per field** and the reason canonicalization is needed.
- [ ] Distinguished raw bytes, parser-returned values, and values actually used by business logic.
- [ ] Assigned an owner for each decode/normalization layer; no repeated decoding outside the contract.
- [ ] Validation runs on the form actually used; proxy, WAF, framework, and service layers share consistent conventions.
- [ ] Do not alter passwords, tokens, signatures, or opaque IDs with arbitrary normalization.
- [ ] Clear policies exist for Unicode/case folding/uniqueness when comparing identifiers.
- [ ] Paths/URLs are parsed with standard libraries, checking the actual target resource and access permissions.
- [ ] Tested encoded, double-encoded, Unicode, symlink, URL userinfo, and malformed inputs.
- [ ] Canonicalization is not used as the sole defense against SQL/NoSQL, shell, LDAP/XPath, template, XSS, or prompt injection.
- [ ] Parameterization, output encoding, and sink-appropriate protections are applied.

## Key Takeaways

**Canonicalization solves the question: “How is the same value represented?”** It enables consistent comparison and validation when defined for the right data domain. In application security, danger arises when one layer inspects representation A while the consuming layer interprets it as B. Injection prevention requires combining **consistent interpretation → contract-based validation → authentication/authorization → context-safe APIs and encoding**. Canonicalization clarifies data; it does not by itself turn untrusted data into safe commands or queries.
