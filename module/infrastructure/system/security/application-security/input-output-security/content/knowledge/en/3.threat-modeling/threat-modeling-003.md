# Input Escapes Context and Becomes Code

An injection vulnerability occurs when data that an application intends to handle as a value is instead interpreted by a parser as part of control syntax. At that point, the input has escaped its intended data slot and can alter the structure or behavior of a query, web page, template, URL, or operating system process.

In application security design, it is necessary to trace the full journey of untrusted data: ingestion source, decoding and transformation steps, trust boundaries, and the final point of use. A value validated at entry can still become code at a downstream sink if it is concatenated into the wrong context, decoded again, or passed through a different parser.

This lesson falls within designing controls for untrusted data entering and leaving an application. The focus is on identifying when input leaves a data context to become executable syntax, thereby modeling attack paths and placing defenses at the right boundaries.

## 1. What Is Context?

Context is the syntactic position and state currently being processed by a parser. The same character sequence can be plain text in one position yet carry special meaning in another. For example, a quote can terminate an HTML attribute value, a single quote can terminate a SQL string, and a semicolon or pipe can carry control meaning in a shell.

Common contexts include:

| Context | Interpreting parser | Boundary easily crossed |
|---|---|---|
| HTML text | Visible content between elements | Tag-opening characters like `<` initiate markup |
| HTML attribute | Value of an attribute inside a tag | Quotes terminate the value; event attributes can run code |
| JavaScript | Expressions, strings, literals, or code inside scripts | Quotes, brackets, or delimiters alter expression structure |
| URL | Scheme, hostname, path, query, and fragment | Schemes or URL components carry navigation or execution semantics |
| SQL | Keywords, identifiers, operators, and literals | Quotes, comments, or operators alter query structure |
| Shell and CLI | Program name, arguments, operators, and options | Shell metacharacters or arguments interpreted as program options |
| Template | Template engine variables, expressions, and directives | Expression delimiters cause data to be evaluated as template code |
| HTTP header and log | Header fields or log records | CR/LF and control characters create new fields or lines |

Contexts can be nested. A value inside an `href` attribute sits inside an HTML attribute context while also containing a URL. A JSON string embedded inside a `script` tag is subject to both JSON rules and HTML parsing rules. When a value passes through multiple layers, each layer must be protected in order and according to the actual parser used.

Distinguish two categories of issues:

- **Syntax injection:** data contains characters that alter the structure of the target language, such as closing a SQL string and appending a condition, or ending an HTML attribute to create new markup.
- **Triggering dangerous semantics:** a string can still be syntactically valid yet carry active meaning, such as a URL using the `javascript:` scheme or a CLI argument interpreted as a dangerous flag.

Not every incident requires an escape character. What matters is determining how the next parser or component will interpret that value.

## 2. The Path from Input to Code

Model a data flow along the following chain:

~~~text
Untrusted source
      |
      v
Parse / decode / normalize
      |
      v
Validation and authorization checks
      |
      v
Transform / store / pass across services
      |
      v
Final sink and context
      |
      v
Does the parser interpret data or syntax?
~~~

Sources can be HTTP requests, forms, query parameters, headers, cookies, webhooks, message queues, uploaded files, partner-imported data, or legacy database records. Stored data can still be untrusted: it may have been created by a previous application version, another user, or an import process.

A sink is where data is used with specific semantics. Examples include `innerHTML`, SQL queries, process execution functions, template engines, `href` attributes, HTTP headers, log formatters, archive extractors, or file viewers. Finding sinks is often more useful than inspecting request fields alone because a single field can travel to many different sinks.

An attack path typically forms when one or more conditions hold:

1. The application concatenates input into a syntax string instead of passing it as a separate value.
2. Data is encoded for context A but later used in context B.
3. A decoding or normalization layer differs from the layer that performed validation, so checks no longer apply to the actual value.
4. Data is stored and later displayed or executed without re-controlling the sink.
5. Parsers, frameworks, proxies, or target components interpret the same string under different rules.
6. A syntactically valid value carries active semantics, such as a URL scheme, program option, or template expression.

## 3. Threat Modeling Context Transitions

Threat modeling starts with data flows and the assets to protect. For each flow, identify who can control the source, which components they influence, how the application transforms the data, and which component interprets the result.

### Identifying Sources, Transforms, and Sinks

| Component to document | Review question | Example |
|---|---|---|
| Source | Who can supply or modify the data? | Unauthenticated user, another tenant, partner webhook |
| Transform | Where is data parsed, decoded, concatenated, serialized, or templated? | URL-decoded at proxy then decoded again in the app |
| Trust boundary | Which privilege or system boundaries does data cross? | Browser to server, API gateway to service, worker to shell |
| Sink | Which parser or component consumes the data? | HTML renderer, database driver, shell, log collector |
| Asset | What can be impacted? | User sessions, tenant data, servers, secrets, log integrity |
| Control | Which control keeps data in a data role? | Safe DOM APIs, prepared statements, argument arrays, allowlists |

### Writing Threat Scenarios

A scenario should describe conditions and consequences rather than merely naming a vulnerability. A useful template:

> If [actor] controls [data source], they can send [value or structure] through [transformation steps] to [sink]. Because the sink interprets the value in [context], the data can become [unintended behavior], leading to [impact on asset].

Example: if a user can edit a display name stored in the database, they can include markup characters in their profile. When the admin page renders the profile using `innerHTML`, the browser interprets the stored content as HTML. This can result in stored XSS inside an administrator's session.

### Assessing Risk

Evaluate at least four factors: degree of control over the source, reachability of the sink, privileges of the executing component, and scope of impact. The same HTML rendering bug can carry different severity on a public page versus an admin portal; the same shell flaw is more dangerous if the process runs with system write access or secret-reading permissions.

Also consider indirect exploitation. An attacker may not invoke a sink directly, instead storing data for an employee, background job, or another user to trigger later. Do not overlook asynchronous flows, cached data, exported reports, and internal tools.

## 4. Common Context Transition Patterns

### 4.1. HTML and DOM: Data Becomes Markup or Script

XSS occurs when untrusted data is interpreted by the browser as active content. Three common flows exist:

- **Reflected XSS:** request data is echoed immediately in the response, such as an error page or search results page.
- **Stored XSS:** data is persisted and later displayed to other users, such as comments, profile names, or ticket contents.
- **DOM-based XSS:** client-side code reads data from a URL, fragment, storage, or message and passes it into an unsafe DOM sink.

Unsafe HTML construction example:

~~~js
const card = '<p>' + displayName + '</p>';
container.innerHTML = card;
~~~

If `displayName` contains HTML syntax, the browser will parse it as markup. A safer approach is creating an element and placing the data into a text node:

~~~js
const paragraph = document.createElement('p');
paragraph.textContent = displayName;
container.replaceChildren(paragraph);
~~~

Sinks to audit include `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, event attributes, certain URL APIs, and DOM libraries manipulating HTML. Prefer text-setting APIs or template engines with auto-escaping. If the product needs to permit rich HTML, use an allowlist-based HTML sanitizer and insert the output only into the designated HTML fragment position.

CSP (Content Security Policy), Trusted Types, and sandboxing can reduce the impact of some DOM XSS flaws. These are defense-in-depth layers; they do not replace controlling sinks and data.

### 4.2. Template Injection: Data Becomes Template Source

Template engines normally distinguish application-controlled templates from data passed into the template. If an application concatenates input into template source and asks the engine to compile or evaluate it, input can become a template expression.

Risky design example in pseudocode:

~~~text
templateSource = 'Hello ' + userInput
render(compile(templateSource))
~~~

A safe design uses a fixed, application-managed template and passes input as a data variable:

~~~text
render('profile-template', { displayName: userInput })
~~~

A template engine's auto-escaping typically protects HTML output in supported slots, but it does not protect cases where the user controls the template source, expression, helper, or template name itself. Restrict template selection, never compile arbitrary user-supplied templates, and never expose helpers capable of reading files, making network calls, or executing commands to untrusted templates.

### 4.3. SQL: Data Alters Query Structure

SQL injection occurs when input is concatenated into a SQL statement and the database parser interprets part of the input as keywords, operators, or expressions. Risky example:

~~~js
const sql = "SELECT id FROM users WHERE email = '" + email + "'";
const rows = await db.query(sql);
~~~

Use prepared statements or parameterized queries so the database receives the query and values over separate channels:

~~~js
const rows = await db.query(
  'SELECT id FROM users WHERE email = ?',
  [email]
);
~~~

The exact placeholder syntax depends on the driver. Parameterization protects data values, though it generally cannot be applied directly to table names, column names, or sort keywords. For dynamic syntax parts, map user selections through a fixed identifier allowlist. Never concatenate strings freely simply because input passed validation or HTML encoding.

### 4.4. Shell and CLI: Data Becomes Operators or Options

If an application builds shell commands via string concatenation, shell control characters can alter the command chain. Avoid invoking a shell with command lines built from untrusted data.

In Node.js, you can invoke a fixed executable and pass arguments separately:

~~~js
import { spawn } from 'node:child_process';

const child = spawn('report-tool', ['--format', 'csv', validatedReportId], {
  shell: false
});
~~~

This prevents the shell from parsing metacharacters inside arguments. However, `report-tool` itself still parses its arguments. A value can be interpreted as an option if it appears in an option-accepting position. Therefore, validate arguments against the program's contract, pin the executable and path, restrict the process environment/privileges, and use an end-of-options delimiter like `--` when the program supports it and argument position permits.

Do not treat `shell: false` as complete protection. It prevents one layer of shell interpretation; it does not prevent the child program from exhibiting dangerous behavior, accessing out-of-scope files, or interpreting arguments unexpectedly.

### 4.5. URLs and Navigation Attributes: Valid Values with Active Semantics

A URL can be syntactically valid yet unsafe for a feature. If an application accepts a destination URL from a user and assigns it directly to `href`, `src`, or a redirect, validate the scheme and destination against policy. HTML attribute encoding only protects the attribute syntax boundary; it does not turn a dangerous scheme into a safe one.

Example URL check allowing only HTTPS to approved hosts:

~~~js
const allowedHosts = new Set(['docs.example.com', 'support.example.com']);
const destination = new URL(userSuppliedUrl, window.location.origin);

if (destination.protocol !== 'https:' || !allowedHosts.has(destination.hostname)) {
  throw new Error('Destination is not allowed');
}

link.href = destination.href;
~~~

The host list in the example is a fixed application-controlled configuration. In production systems, consider ports, subdomains, IDNs, redirect chains, and relative URL policies. Do not use substring checks like `hostname.includes('example.com')`, which can match spoofed hosts.

For query parameters or path segments, use URL APIs to encode each component individually. Do not encode an entire URL as one string and do not confuse encoding with destination validation.

### 4.6. HTTP Headers and Logs: Data Creates Extra Fields or Records

If input contains CR/LF and is concatenated into headers or plain-text logs, it can create new lines or fields, forge observed events, or alter responses. Use framework header APIs, reject control characters per contract, and never concatenate raw input into header strings.

For logs, prefer structured logging: pass data as distinct fields so the library serializes them instead of concatenating strings manually. Mask tokens, cookies, passwords, keys, and personal data before writing. Logs require restricted read access, retention limits, and export controls; even properly encoded logs can cause leaks if they contain secrets.

### 4.7. JSON and Objects: Data Passed to Another Interpreter

JSON parsed with `JSON.parse` is structured data, not automatically executed JavaScript. Risk arises when an application uses `eval` or code-execution mechanisms to parse JSON, or embeds a JSON string inside another HTML/JavaScript context without protecting that context.

Use standard JSON serializers for responses and standard JSON parsers for reading. After parsing, still validate schema, size, types, allowed fields, and access permissions. Avoid deep-merging untrusted objects into configurations or sensitive objects if the library can process special keys like `__proto__`, `constructor`, or `prototype`. Prefer explicit schemas, controlled object structures, and safe merge utilities.

### 4.8. Files and Extractors: Content Becomes Instructions for a Processor

Uploaded files are not merely storage blobs. When opened by a browser, document viewer, image decoder, XML parser, or archive extractor, their contents are interpreted according to specific format rules. Client-sent file names, extensions, and MIME types can all be spoofed.

Context transitions to model include:

- HTML or SVG files served from the application's origin may be interpreted by the browser as active content.
- Compressed archives may contain paths escaping the target directory during extraction if the app simply joins entry names onto the destination path.
- Polyglot files or malformed structures may cause parsers to behave differently than the application expects.
- Oversized, deeply nested, or high-expansion-ratio files can exhaust resources.

Accept only required file types; check signatures and parse with appropriate libraries; enforce limits on size, count, duration, and extraction resources. Store files under server-generated names outside the web root or in an isolated area. When serving potentially active content, use a separate origin or download as an attachment with `Content-Disposition` and `X-Content-Type-Options: nosniff` per policy. When extracting archives, canonicalize entry paths and verify the target path remains inside the allowed root directory.

## 5. Nested Contexts: Why One Round of Encoding May Not Be Enough

A value can pass through multiple parsers sequentially. Identify the outermost context first, followed by nested inner contexts. Examples:

| Usage location | Outer context | Inner context | Required controls |
|---|---|---|---|
| `href` in HTML | HTML attribute | URL | Attribute-encode when building HTML; parse and allowlist URL scheme/host; encode query/path components |
| Data in an HTML script | HTML document | JavaScript or JSON | Avoid dynamic inline scripts; use JSON endpoints or safe framework embedding helpers |
| User-authored HTML content | HTML fragment | URLs in `href`, attributes, markup | Allowlist-based HTML sanitizer, URL checks, and use only in permitted HTML fragment sinks |
| Value in a template-built query | Template source | SQL | Fixed templates; SQL parameterization; never let input control templates or query syntax |
| User info passed to a command | API/worker | CLI argument | Fixed executable, argument array, shell disabled, CLI validation, and least privilege |

Do not apply encoding in an arbitrary order. For example, HTML-encoding first and then placing the string into SQL does not protect SQL. Encoding a URL parameter and then concatenating it into JavaScript does not protect JavaScript. Keep data in value form as long as possible, use structural APIs to cross contexts, and encode only at the sink requiring a text representation.

Double encoding is also problematic: if already-encoded data is encoded again, users may see malformed escape characters. Conversely, if a downstream layer decodes again after validation, masked characters can turn back into syntax. Standardize where parsing/decoding happens and avoid repeated decoding.

## 6. Defenses in Order of Priority

### Eliminate Manual Syntax Construction via Strings

Prefer APIs that keep data separate from syntax:

- DOM text-setting APIs instead of `innerHTML` when only text is needed.
- Prepared statements instead of concatenating values into SQL.
- Process-creation APIs taking an executable and separate argument list instead of a command string.
- Fixed templates receiving data objects instead of compiling user-controlled templates.
- URL APIs accepting separate query parameters and path segments instead of string concatenation.
- Structured logging and header APIs instead of building text lines manually.

This is a strong defense layer because the parser receives structure and values over separate channels. When a framework lacks a suitable structural API, use a dedicated encoder for the exact context and test against the actual parser.

### Validate and Normalize by Semantics

Validation confirms that data conforms to the field contract: type, structure, bounds, allowlist, and business rules. Canonicalization unifies representations before checking or using them, such as URLs, Unicode, or paths. Neither step protects every sink on its own, but they reduce ambiguous inputs and ensure all layers evaluate the same value.

Check authorization independently of format. A valid UUID can still point to another tenant's resource. A syntactically valid URL can still lead to a disallowed host. A file with valid magic bytes can still contain business-prohibited content.

### Encode or Sanitize for the Final Context

If data must be placed into the text of a language, use an encoder tailored to that exact slot. HTML text, HTML attributes, JavaScript, CSS, URL components, and JSON each have distinct rules. Sanitization applies when the product needs to allow a subset of active content, such as rich HTML; use parser-based libraries and allowlists.

Do not encode data once on ingestion and store the escaped result for every purpose. Store values according to business semantics and apply encoding at the point of output, since the same value may flow into multiple contexts.

### Reduce Impact if a Sink Is Still Exploited

Run services and child processes with least privilege; isolate origins for user content; restrict read/write permissions; control network egress; enforce timeouts and resource limits; protect secrets; use CSP and Trusted Types where appropriate; and monitor logs without recording secrets. These layers reduce blast radius but do not substitute for fixing context transitions.

## 7. Testing to Detect Context Escapes

Testing should follow each source-to-sink path identified in the threat model. For each path, confirm that input stays data and does not alter the structure of the target context.

Useful test categories include:

- **Delimiters:** single/double quotes, angle brackets, square brackets, slashes, semicolons, and control characters.
- **Encoding variants:** percent-encoding, HTML entities, combining Unicode, lookalike characters, and multi-decode cases.
- **Nested boundaries:** URLs inside HTML attributes, JSON inside HTML documents, data in templates, data traversing proxies to services.
- **Stored data:** create data in one session and inspect all screens, emails, reports, and admin pages that re-render it.
- **CLI and files:** arguments starting with dashes, relative paths, symbolic links, archive entries with anomalous paths, and files mismatching metadata.
- **Authorization and tenants:** valid IDs belonging to other resources, valid URLs pointing outside host allowlists, and logs or responses exposing sensitive fields.

Do not just check whether the response contains the input string. Inspect parser behavior: did the DOM create unexpected elements, did the query alter structure, did the child program receive exact arguments, did the redirect stay on an allowed host, did headers spawn new lines, and did files escape the storage boundary?

Maintain regression tests for discovered dangerous paths. Whenever upgrading frameworks, template engines, parsers, proxies, or serialization libraries, re-verify because parsing changes can shift context boundaries.

## 8. End-to-End Flow Review Example

Suppose a system receives `displayName` via an API, saves it to the database, and later uses it on an admin page and in a report generation command.

This flow's threat model has two independent sinks:

1. Admin page: database data enters the DOM. If rendered via `innerHTML`, stored input can become HTML or script when staff open the page.
2. Report task: data enters a command line. If the worker concatenates the command string, input can alter shell syntax or be parsed by the child program as an option.

Corresponding controls:

- At the API: validate type and constrain the name per business rules; verify write permissions on the profile.
- At the database: use parameterization to store the value.
- At the UI: display via `textContent` or template auto-escaping; never use stored data as HTML source.
- At the worker: fixed executable, separated arguments, shell disabled, CLI format validation, and least privilege execution.
- In logs: record task ID and status with sensitive data redacted; never log full commands containing secrets.

The key takeaway is that a single validation step at the API cannot guarantee safety for both sinks. Each point of use has its own context and parser, requiring controls at every context transition.

## 9. Threat Modeling and Review Checklist

- [ ] Inventoried data sources controllable by users, tenants, partners, or external systems.
- [ ] Identified all sinks and APIs that can interpret data as HTML, JavaScript, SQL, shell, template, URL, header, log, or file formats.
- [ ] Mapped paths across parsing, decoding, normalizing, validating, storing, serializing, and cross-service transfers.
- [ ] Documented the outer context and all nested contexts at each sink.
- [ ] Identified where data may be decoded or re-interpreted after validation.
- [ ] Audited string concatenation into syntax; replaced with structural APIs or parameterization.
- [ ] Enforced allowlists for dynamic identifiers, URL schemes/hosts, file types, templates, and CLI options.
- [ ] Placed output encoding or sanitization matching the final context directly at each sink.
- [ ] Verified authorization and resource limits independently of syntax validation.
- [ ] Reviewed stored data, background jobs, admin pages, reports, and indirect flows.
- [ ] Tested delimiters, nested encodings, double-decoding, parser differentials, and replayed data.
- [ ] Reduced impact using least privilege, isolated origins, CSP/Trusted Types, resource limits, and redacted logs.

A secure data flow preserves the boundary between value and syntax from ingestion to consumption. During reviews, ask: who controls the data, which parsers does it cross, where does the context change, and what directives could the final sink interpret the input as? Answering these questions clearly for every source-to-sink path enables the team to pinpoint where input escapes context and prevent it from becoming unintended code.
