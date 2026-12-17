# Do Not Treat Validation as a Substitute for Output Encoding

Input validation and output encoding are both necessary, yet they answer two different questions. Validation determines whether data conforms to the application's contract and business rules. Output encoding ensures data is interpreted strictly as data when placed into a specific syntactic context, such as HTML content, HTML attributes, JavaScript, or URLs.

A valid value can still cause XSS or injection if the application passes it into an unsafe sink. Conversely, context-appropriate encoding does not make a business-invalid value valid. Keep both control layers independent throughout the data lifecycle.

## Learning outcomes

After this lesson, you will be able to:

- Explain why input validation does not protect every place where data is rendered or executed.
- Distinguish validation, canonicalization, sanitization, and output encoding.
- Choose the right handling when placing data into HTML text, HTML attributes, JavaScript, URLs, and JSON.
- Recognize cases where stored or validated data can still cause XSS, SQL injection, command injection, or log injection.
- Design processing flows that keep data in appropriate representations and protect every point of use.

## 1. Two different security questions

Consider an endpoint receiving a display name and a profile description.

Validation asks:

- Is the field present when required?
- Is the data type correct?
- Is the length within limits?
- Does the value belong to permitted choices?
- Are fields consistent with business rules?

Output encoding asks:

- Where will the value be placed?
- Which characters does the parser at that location interpret as syntax?
- How do we ensure user-supplied characters remain content rather than becoming tags, attributes, code, or control structures?

For example, an application may allow display names containing single quotes and ampersands to support real personal or organization names like `O'Connor & Sons`. That is valid business data, yet when rendered in HTML, those characters must still be handled per HTML rules. If an application accepts free-form text descriptions, a string containing angle brackets or quotes may also be valid as text; that does not permit the browser to interpret the string as markup or executable code.

A check that merely bounds length from 1 to 500 characters cannot dictate how a browser parses that string. A regex rejecting a few special characters also cannot protect every output sink: JavaScript, URL, JSON, SQL, and shell syntaxes all differ. Therefore, validation is not a general-purpose XSS filter.

### Role comparison

| Control | Typical point of application | Purpose | What it does not solve |
|---|---|---|---|
| Input validation | When receiving data or before business operations | Accept or reject per schema and business rules | Does not make strings safe for HTML, JavaScript, URLs, SQL, or shells |
| Canonicalization | Before comparing or checking values with multiple representations | Bring equivalent forms to a defined canonical form | Does not remove dangerous content or encode syntax |
| Sanitization | When the product needs to retain a subset of structured content | Strip disallowed structures per a format allowlist | Does not protect every downstream usage context |
| Output encoding | Right at the point of placing data into a syntactic context | Keep the value as data within that specific context | Does not verify business validity or authorization |

Treat validation as the contract gate, and output encoding as protection at the point of use. Both are necessary and neither can replace the other.

## 2. Why validated data can still be dangerous

Several reasons explain why the assumption "validated once on input means safe everywhere" fails.

### Valid data may contain syntactically meaningful characters

A comment field, display name, or description may allow many characters due to product requirements. A user entering quotes, angle brackets, ampersands, or slashes does not necessarily violate the contract. When that string is placed into HTML or JavaScript, those characters carry distinct syntactic meanings.

Validation can restrict length, data types, and business rules. It cannot replace context-appropriate encoding where the browser consumes the string.

### Data may be used in multiple contexts

A description field may be stored in a database, displayed on a profile page, inserted into an HTML email, exported to CSV, written to logs, or rendered in an admin console. Each destination has different syntactic rules.

A string encoded for HTML text is not automatically safe when placed into JavaScript, URLs, or CSV. Encoding before storage can cause the application to display garbled text or accidentally double-encode data. Store values in the application's data model, then handle each output sink appropriately.

### Data may change after initial validation

Form data may be modified by another API, imports, background jobs, partner integrations, or privileged admin accounts. A system may also read legacy data created before current validation rules existed.

Therefore, each point of use must still enforce context-specific protection. Never skip output encoding based on data origin or past validation history.

### Layers may interpret data differently

Proxies, frameworks, parsers, and applications may handle percent-encoding, Unicode, separators, or duplicate fields differently. If one layer checks one form while a downstream layer decodes or normalizes further, the actually used value can differ from the checked value.

Align parsing and canonicalization before validation, avoid repeated decoding, and still use the safe mechanism of the final consumption point.

## 3. Workflow coordinating validation and output encoding

A clear processing flow prevents confusion between input checks and output protection:

1. **Parse per published format.** Accept only media types supported by the endpoint. Use standard parsers and bound size, depth, element count, and processing time.
2. **Canonicalize if the field has a canonical representation rule.** Normalize only fields that need it, under a predefined policy. For instance, use Unicode NFC for identifiers if specified by the product.
3. **Validate per schema and business rules.** Check types, lengths, value domains, enums, required fields, and cross-field relationships. Reject data failing the contract.
4. **Store or pass data in the internal model.** Do not store an HTML-escaped copy and reuse it everywhere. Keep data in a form matching its type and business rules.
5. **Identify the sink and exact context.** Is the data entering HTML text, an HTML attribute, a URL, JavaScript, JSON, SQL, a shell, or a log?
6. **Use context-appropriate APIs or encoders.** Prefer auto-escaping templates, DOM APIs, JSON serializers, parameterized queries, and structured logging.
7. **Check permissions and sink policies.** Encoding does not replace authorization, URL scheme checks, command allowlists, or resource access controls.

Validation typically happens on receipt or prior to business operations. Output encoding should happen as close to the output point as possible, because only there does the application know the target context.

## 4. HTML text and HTML attributes

HTML has multiple sub-contexts. HTML text nodes, attribute values, URLs inside attributes, and script contents do not share the same rules. Calling one generic escape function and dropping the string anywhere is wrong.

### HTML text

When merely displaying text, use an auto-escaping template engine or a DOM API that treats the value as text. Browser-side example:

~~~javascript
nameElement.textContent = profile.displayName;
descriptionElement.textContent = profile.description;
~~~

The browser renders the characters of the value as text content. Never use `innerHTML` for untrusted strings:

~~~javascript
// Unsafe for user-controlled data
descriptionElement.innerHTML = profile.description;
~~~

`innerHTML` instructs the browser to parse the string as markup. If the data contains elements, event attributes, or malicious HTML structures, the application can create unintended DOM nodes and lead to XSS.

If a framework provides auto-escaping templates, keep that mode enabled. "Raw HTML" or "unsafe HTML" directives that disable auto-escaping must be treated as sensitive sinks and used only with properly sanitized content when the product genuinely needs user-authored HTML.

### HTML attributes

Attribute values also require encoding according to HTML attribute rules. Use auto-escaping templates and place values inside quoted attributes:

~~~html
<input type="text" value="{{ displayName }}">
~~~

This template snippet is safe only if the framework actually encodes the value for the attribute context and no raw filter disables protection. Avoid manual HTML string concatenation.

Never place untrusted data into event handler attributes such as `onclick` or `onerror`, or into attributes that can be interpreted as code. Also exercise caution with `style`, `srcdoc`, and URL attributes. HTML attribute encoding does not make a URL with a dangerous scheme valid.

### Using DOM APIs

When updating UI via JavaScript, prefer APIs that create elements and assign properties safely:

~~~javascript
const item = document.createElement("li");
item.textContent = profile.displayName;
list.appendChild(item);
~~~

This separates data from markup. When creating links, validate the URL against policy before assigning `href`; `textContent` protects only the label text and does not verify the link destination is trustworthy.

## 5. JavaScript: avoid turning data into code

A common mistake is interpolating server values into JavaScript strings inside HTML:

~~~javascript
// Unsafe: data is concatenated directly into JavaScript code
const displayName = 'SERVER_VALUE';
~~~

If the value contains quotes, newlines, or special sequences, it can break out of the string and alter executed code. Ordinary HTML escaping is also not JavaScript string encoding.

The best solution is not to generate code from data. Fetch data via a JSON API and assign it to the DOM using text APIs:

~~~javascript
const response = await fetch("/api/profile");
const profile = await response.json();

document.querySelector("#name").textContent = profile.displayName;
~~~

If the architecture requires embedding initial data in the page, use the framework's safe JSON serialization mechanism designed for embedded contexts. This must handle strings capable of closing script tags—such as sequences resembling script closing tags—as well as special Unicode characters per environment rules. Never replace a few characters with regex and treat that as a safe serializer.

Avoid `eval`, `new Function`, inline event handlers, and APIs that parse strings into executable code. If dynamic behavior is needed, use predefined application functions and pass data as arguments.

## 6. URLs: encoding does not replace destination checks

A URL has multiple components: scheme, host, port, path, query, and fragment. Percent-encoding handles how characters are represented inside URL components; it does not decide whether that URL is permitted.

For example, a URL may be syntactically valid yet use a scheme disallowed by the application. Placing a user-supplied URL into `href` or using it as a redirect target without policy checks can create script links or open redirects.

A proper workflow includes:

- Parse URLs with the platform's URL library rather than checking via string concatenation or simple regexes.
- Define endpoint policy: relative URLs only, HTTPS only, or allowlisted hosts only.
- Validate scheme, host, port, userinfo, and path as required by policy.
- When building query strings, use `URLSearchParams` or equivalent APIs to encode each parameter.
- When placing an accepted URL into an HTML `href`, still rely on template/framework HTML attribute encoding.

Example permitting only specific HTTPS hosts:

~~~javascript
const target = new URL(input.returnUrl);

if (
  target.protocol !== "https:" ||
  !allowedHosts.has(target.hostname) ||
  target.username !== "" ||
  target.password !== ""
) {
  throw new Error("Invalid redirect target");
}

link.href = target.href;
link.textContent = "Open allowed page";
~~~

This illustrates a host-allowlist policy. An application may also need to restrict port, path, or permit relative URLs. If you only need to add query parameters to a fixed URL, keep a server-defined base URL and append parameters via `URLSearchParams` instead of accepting a full URL from the client.

## 7. JSON: serialize properly, then protect where consumed

JSON serializers handle quotes, backslashes, control characters, and JSON structure. Use standard libraries rather than string concatenation:

~~~javascript
const responseBody = JSON.stringify({
  displayName: profile.displayName,
  description: profile.description
});
~~~

API responses should declare the proper `Content-Type`, typically `application/json; charset=utf-8`. Use DTOs or field allowlists to return only publicly permitted properties. Serializers protect JSON syntax; they do not decide whether the caller is authorized to view the data.

When clients receive JSON, continue handling each value according to its point of use. Assigning `displayName` to `textContent` is safe for displaying text. Assigning the same value to `innerHTML` or concatenating it into JavaScript code still introduces risk.

In particular, a properly serialized JSON string is not automatically safe when embedded directly inside an HTML document's `<script>` tag. The HTML parser processes `<script>` tag boundaries before the JavaScript parser processes the inner content. If embedding data is necessary, use a framework mechanism built specifically for safe HTML embedding; better yet, load data via a separate JSON endpoint.

JSON encoding, HTML encoding, and JavaScript encoding are distinct layers. Never treat "JSON escape" as a catch-all term for all output encoding.

## 8. SQL, shells, and logs: each sink needs its own mechanism

Not every point of use is a browser output-encoding context. SQL, shells, and logs have their own parsers and APIs. Validation still helps enforce business rules, but data must be separated from syntax at every sink.

### SQL

Validated data must still be passed via parameterized queries or prepared statements:

~~~text
db.execute(
    "SELECT * FROM profiles WHERE profile_id = ?",
    [validatedProfileId]
)
~~~

Parameters tell the database to treat the value as data rather than part of the SQL statement. Never concatenate request strings into queries. If selecting column names or sort directions, map choices against a fixed server-defined list, because identifiers typically cannot be bound as value parameters.

### Shells and external processes

Avoid invoking a shell with command strings assembled from input. If spawning an external process is truly required, pass a fixed executable and separate arguments through the platform API, disable shell invocation, enforce argument allowlists, and restrict process privileges.

~~~text
run_process(
    executable = FIXED_TOOL_PATH,
    arguments = ["--", validatedObjectKey],
    shell = false
)
~~~

Disabling the shell mitigates shell command injection, but does not automatically prevent argument injection. The target program may still interpret a string starting with a hyphen as an option. Use an option terminator only if the program supports it and validate arguments against that program's own contract.

### Logs

Request data may contain CR/LF, delimiters, or strings forging log entries. Use structured logging so values are stored as data fields rather than concatenated into free-form text lines. If user-controlled strings must appear in text logs, safely represent control characters and delimiters.

At the same time, never log passwords, tokens, cookies, authorization headers, payment data, or full request bodies without approved justification. Mask sensitive data and enforce log access controls and retention limits. Length validation does not substitute for log injection prevention or secret protection.

## 9. File data and metadata also need protection at output sinks

Filenames, file descriptions, and upload metadata are client-controlled data. Validation can restrict supported extensions, size, actual format, and resource associations. Those checks do not make filenames safe to insert into HTML, HTTP headers, or logs.

- When displaying filenames, use HTML text encoding or `textContent`.
- When constructing `Content-Disposition`, use libraries/frameworks that format headers and filenames per standards; never concatenate client names directly into headers.
- When storing, generate a server-managed storage key; never use the client filename as a filesystem path.
- When serving files, enforce authorization, set `Content-Type` based on the verified format, and configure safe download headers.
- When logging, log the storage key or necessary resource ID; avoid logging file contents or unhandled filenames unnecessarily.

A file can pass an extension check yet have malformed content; a validly formatted file can still carry active content or resource-exhausting structures. File inspection, scanning/quarantine, and sink protections are complementary controls.

## 10. Practices that create a false sense of security

| Practice | Why it is insufficient | Appropriate approach |
|---|---|---|
| Validating input solely with a regex blocking angle brackets | Fails to cover all representations, contexts, or injection types; may reject valid data | Validate per schema/business rules and encode at sinks |
| HTML-escaping before storage | Ties data to one output context and causes double-encoding or misuse elsewhere | Store values per the data model; encode on output |
| Using the same escape function for HTML, JavaScript, and URLs | Each parser has different syntactic rules | Use context-specific templates/APIs/encoders |
| Serializing JSON and concatenating into `<script>` tags | JSON syntax does not handle all HTML parser boundaries | Avoid embedding; use JSON endpoints or HTML-aware serializers |
| Trusting data from the database as safe | Data can originate from APIs, imports, legacy versions, or authorized writers | Treat stored data as untrusted at output sinks |
| Validating URLs solely by length or regex | Fails to verify scheme, host, port, or redirect policy | Parse URLs and enforce per-endpoint allowlists |
| Sanitizing all strings by stripping special characters | Corrupts legitimate data and cannot protect every sink | Sanitize rich formats only when needed; use output encoding everywhere else |

## 11. Example: reviewing a stored XSS flaw

Suppose a user submits a profile description. The endpoint checks that the description is a string under 500 characters and saves it to the database. An admin page reads the description and assigns it to `innerHTML` for display.

Validation verified the type and length limit. However, the rendering point still instructs the browser to parse the content as HTML. If the user saves a string crafted to alter the DOM or execute script, the payload can execute when an administrator opens the page. This is stored XSS: data is persisted and executes when viewed by another user.

Remediation includes:

1. Keep validation to enforce the description contract, such as a string within length bounds.
2. If the field is plain text, render it with `textContent` or an auto-escaping template.
3. If the product genuinely supports rich-text HTML, use a maintained allowlist sanitizer configured strictly for the feature, while still protecting other output contexts.
4. Add tests verifying strings containing markup characters render as text without creating unintended DOM elements.
5. Audit all other pages using the same field, including admin consoles, HTML emails, and previews.

You do not need to strip every markup-like character from a free-text field. You must ensure the UI renders them as data. If business rules allow only a restricted character set, validation still applies, but must never be viewed as a replacement for output encoding.

## 12. Design and code review checklist

When reviewing a data flow, trace the value from request to every point of use and ask:

- [ ] Does the endpoint have clear schemas, size bounds, types, lengths, value domains, and business rules?
- [ ] Are parsing and canonicalization consistent across layers, without repeated decoding or divergent interpretations?
- [ ] Is data stored in its appropriate business form rather than HTML-escaped prior to storage?
- [ ] Do all text rendering sites use auto-escaping templates or DOM APIs like `textContent`?
- [ ] Are HTML attributes encoded contextually and kept free of event handlers or code contexts?
- [ ] Are URLs parsed and checked for scheme/host/path per policy before use?
- [ ] Is JavaScript data passed as data via API/JSON rather than concatenated into code?
- [ ] Is JSON serialized with standard libraries, served with accurate `Content-Type`, and restricted to publicly allowed fields?
- [ ] Does SQL use parameterized queries; do shells use separate-argument APIs and allowlists; do logs use structured logging and mask secrets?
- [ ] Are filenames and metadata handled safely when displayed, written to headers, stored, and logged?
- [ ] Are there tests at every sink, including valid inputs containing special characters and data loaded from storage/imports?

A thorough review does not stop at "has the input been validated?" Also ask: "which parser consumes this value next, and how does the application ensure it remains strictly data?"

## Conclusion

Validation protects data contracts and business rules. Output encoding protects the boundary between data and syntax wherever values are used. Canonicalization aligns how layers interpret representations; sanitization applies only when retaining a subset of structured content. Combine these controls according to their distinct roles, use dedicated APIs at every sink, and always treat stored data as untrusted when outputting to HTML, JavaScript, URLs, JSON, SQL, shells, or logs.
