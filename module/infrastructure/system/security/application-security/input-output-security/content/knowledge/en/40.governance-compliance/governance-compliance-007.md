# Team Training on Context-Specific Defense

Preventing injection and XSS depends on where data will be interpreted. A string may be safe when rendered as plain text inside HTML yet dangerous when placed into JavaScript, URLs, SQL, a shell, or a filename. Consequently, data security training must enable teams to recognize the final parser/sink, select the right control for that context, and maintain the boundary between code and data throughout the processing pipeline.

Context-specific defense is a way of designing, reviewing, and testing according to how data is consumed. Developers must distinguish four commonly confused operations: validation checks whether data conforms to business contracts; canonicalization brings data to a canonical representation; sanitization strips or transforms disallowed structures within a specific format; output encoding represents data so the target parser treats it strictly as data. There is no single "sanitize everything" function that works everywhere.

This lesson outlines a practical training program for developers, reviewers, testers, and operators—equipping everyone to trace source-to-sink paths, adopt safe APIs, recognize common pitfalls, and prove controls via code reviews and tests.

## 1. Learning Objectives and Core Principles

After the training session, team members should be able to:

- Identify untrusted data arriving from requests, files, messages, databases, caches, or external services.
- Trace data to its final sink: HTML, JavaScript, URL, JSON, SQL, shell, logs, or filesystem.
- Distinguish validation, canonicalization, sanitization, and output encoding.
- Select APIs that keep data as data instead of concatenating strings into code.
- Recognize when a value changes context and must be re-handled at the new sink.
- Write tests for boundary values, malformed inputs, Unicode, and context confusion.
- Review changes based on data flows and test evidence.

Four principles to reinforce in every review:

1. **Know the target parser:** HTML text, HTML attributes, URLs, JavaScript, SQL, and shells have distinct grammars.
2. **Keep code separate from data:** use text APIs, parameterized queries, argument arrays, and serializers instead of string concatenation.
3. **Process in the right order:** canonicalize per contract, validate after canonicalization, sanitize only when the format demands it, and encode at the output sink.
4. **Never reuse results across mismatched contexts:** an HTML-encoded string is not automatically safe for JavaScript, URLs, SQL, or shells.

## 2. Four Concepts That Must Be Distinguished

| Control | Question | Example | Does not replace |
|---|---|---|---|
| Validation | Does the value match the type, range, and business rules? | `pageSize` is an integer within bounds; email matches contract | Encoding or authorization |
| Canonicalization | Are there multiple ways to represent the same value needing normalization? | Parse URL once; apply Unicode NFC normalization when business rules require | Validation or output encoding |
| Sanitization | Which structured format elements are permitted to remain? | Allow a subset of HTML tags/attributes via a parser-based sanitizer | Context-specific encoding everywhere |
| Output encoding | How to represent data so the target parser never treats it as syntax? | HTML text encoding or attribute encoding | Validation, SQL parameterization, or sanitization |

Validation must reflect business semantics, not merely character blocklists. A display name may legitimately contain quotes or Unicode; a URL may be syntactically valid yet point to an out-of-policy scheme or host.

Canonicalization must be explicitly specified. Parse/decode once per input format, avoid double-decoding, and validate against the exact representation the application actually uses. Do not apply lowercasing, trimming, or Unicode normalization if doing so alters business meaning.

Sanitization suits structured content that the product intends to allow partially, such as rich HTML. Use a parser and policy allowlist; regexes stripping a few strings are not reliable HTML sanitizers.

Output encoding occurs at the sink and depends on context. If the same value is emitted to HTML and CSV, each destination requires its own handling. Ideally, store raw semantic data and encode at output time.

## 3. Source-to-Sink Mapping

Before choosing controls, map the data's path:

~~~text
Request / file / message / database / partner API
                    |
                    v
       Parse + canonicalize + validate
                    |
                    v
          Business logic / storage
                    |
          +---------+---------+
          |         |         |
          v         v         v
        HTML      SQL       Shell
          |         |         |
     HTML encoder  Bind     Arg array
     or sanitizer parameters shell=false
          |         |         |
          +---------+---------+
                    |
                    v
       Log / JSON / URL / file output
       controlled per individual sink
~~~

Each source-to-sink review should answer:

- Who controls the source and where can data be modified?
- At which layers is data parsed/decoded, and how many times?
- What schemas, length limits, allowlists, or business rules apply?
- Does the value traverse storage, queues, or other services before output?
- Which parser will interpret the value at the final sink?
- Which safe APIs preserve the code/data boundary?
- Are any logs, error messages, caches, or secondary outputs overlooked?

Data inside databases or message queues can still be untrusted. It may originate from older application versions, imports, partners, low-privilege accounts, or unprotected paths. Never assume data is safe simply because it has already been stored.

## 4. Choosing Protections by Output Context

| Sink | Preferred approach | Mistake to avoid |
|---|---|---|
| HTML text | `textContent`, text nodes, or template auto-escaping | Assigning plain text into `innerHTML` |
| HTML attribute | Attribute binding/encoding, fixed attribute names, and quoted values | Concatenating raw values into markup or creating event attributes |
| URL in `href`/`src` | Parse URL, allowlist scheme/host/port, then apply attribute context encoding | URL-encoding alone without checking destination |
| JavaScript | Avoid embedding data in source; use JSON endpoints and DOM APIs | Concatenating strings into scripts or inline handlers |
| CSS | Use fixed classes/tokens; never accept arbitrary CSS | Concatenating input into selectors, properties, or stylesheets |
| JSON | Standard JSON serializer and DTO with field allowlist | Manually building JSON via string concatenation |
| SQL | Prepared statements/bound parameters; allowlisted identifiers | HTML/URL-encoding then concatenating into SQL |
| Shell/process | Fixed executable, argument array, `shell: false` | Concatenating command strings from input |
| Log | Structured logging, field validation, and redaction | Concatenating raw input into log lines |
| Filesystem | Server-generated filenames, path containment, OS permissions | Using client-supplied filenames/paths directly |

One value can reach multiple sinks. For example, an uploaded filename may appear in an HTML dashboard, logs, and a `Content-Disposition` header; each sink requires tailored handling despite having a single source.

## 5. HTML Text and HTML Attributes

For plain text, use APIs that create text nodes. The browser renders characters like `<` and `>` literally instead of parsing them as elements:

~~~js
const label = document.createElement('span');
label.textContent = untrustedDisplayName;
container.append(label);
~~~

In server-side templates, keep auto-escaping enabled and confirm the engine escapes for HTML text context. Never use `raw`, `safe`, triple braces, or `innerHTML` for plain text.

For attributes, prefer DOM properties or framework bindings. Attribute names must be fixed in code; never let input choose attribute names. Never place data into event handlers like `onclick`, `onerror`, or attributes capable of executing code.

~~~js
const image = document.createElement('img');
image.alt = untrustedAltText;
image.src = validatedImageUrl;
container.append(image);
~~~

If an attribute holds a URL, validate the URL first before assigning it. Attribute encoding protects only the HTML boundary; it does not prove the URL is safe.

## 6. URL Context: Parse and Allowlist Before Rendering

URLs consist of scheme, host, port, path, query, and fragment. Percent-encoding a string only encodes bytes/characters within one component; it does not determine whether the URL is permitted.

Recommended flow:

1. Parse the URL with a standard library using a trusted base if relative URLs are allowed.
2. Specify permitted schemes, typically only `https:` or `http:` as required.
3. If business rules require internal destinations, allowlist exact hostnames and ports.
4. Reject executable or unnecessary schemes such as `javascript:` and `data:`.
5. Assign the URL through appropriate properties/APIs; when rendering inside an HTML attribute, still apply proper attribute context handling.

~~~js
function validateExternalLink(raw) {
  const url = new URL(raw);
  const allowedHosts = new Set(['docs.example.com', 'support.example.com']);

  if (url.protocol !== 'https:' || !allowedHosts.has(url.hostname) ||
      url.port !== '') {
    throw new Error('URL destination is not allowed');
  }
  return url.href;
}
~~~

If relative URLs are allowed, parse against a fixed application origin and verify `url.origin` matches. Never derive the base URL from an untrusted `Host` header. Never validate using `startsWith('https://trusted.example')`, as lookalike hostnames can bypass it.

## 7. JavaScript Context: Avoid Dynamic Source Generation

The safest approach is keeping input out of JavaScript source altogether. Fetch data from JSON endpoints or attach it to the DOM via safe properties:

~~~js
const response = await fetch('/api/profile');
const profile = await response.json();
nameNode.textContent = profile.displayName;
~~~

Do not build scripts via template literals containing user data, do not place input inside inline event handlers, and never invoke `eval`, `Function`, or `setTimeout` with strings.

If a legacy system must serialize data inside a script element, use a serializer engineered for HTML script contexts that handles sequences able to close the `script` element and special Unicode characters per specification. Plain `JSON.stringify` is not always sufficient when JSON is embedded directly inside an HTML parser. Prefer serving JSON from a separate response.

## 8. JSON Output: Serializers and DTOs

JSON serializers ensure quotes, slashes, and control characters conform to JSON grammar. Never assemble responses manually like `'{"name":"' + value + '"}'`.

~~~js
res.json({
  id: record.id,
  displayName: record.displayName,
  status: record.publicStatus
});
~~~

Select fields via a DTO/response schema so password hashes, internal flags, access tokens, or service-internal attributes are never leaked inadvertently. Valid JSON does not mean the content is safe to embed directly inside HTML or JavaScript.

## 9. SQL Context: Bind Values, Allowlist Identifiers

SQL parameterization keeps values separate from query syntax. Encoding for HTML, URLs, or JSON does not protect SQL statements. All filter values, IDs, timestamps, strings, and numbers must be bound via driver APIs.

~~~js
const result = await pool.query(
  'SELECT id, display_name FROM users WHERE email = $1',
  [email]
);
~~~

Table names, column names, and sort directions typically cannot be bound as values. Map client choices to fixed fragments from an allowlist; never concatenate arbitrary identifiers.

## 10. Shell and Process Output

When invoking system programs, prefer fixed executables and argument arrays with shell parsing disabled. Validate options and values against the target program's contract. An argument array stops the shell from interpreting metacharacters, yet the child program still applies its own option semantics.

~~~js
spawn('/usr/local/bin/report-tool', ['--format', 'pdf', '--', inputPath], {
  shell: false,
  cwd: jobDirectory,
  env: { PATH: '/usr/bin:/bin' }
});
~~~

Never concatenate command strings from requests, accept arbitrary executable paths, or pass untrusted environments. Child process stdout/stderr is also untrusted data: cap sizes, log structurally or store as plain text, redact secrets, and encode when rendering on dashboards.

## 11. Rich HTML and Sanitization

When products allow users to author rich HTML, text encoding destroys formatting while raw HTML risks XSS. Use a parser-based sanitizer with tag, attribute, and URL scheme allowlists tailored to the feature.

Example with DOMPurify:

~~~js
const clean = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ['p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false
});
richContent.innerHTML = clean;
~~~

This is a minimal example policy; URLs in `href` must still be verified, the library kept updated, and behavior tested. Never write sanitizers using regexes. Output fits only HTML fragment sinks; never reuse it in JavaScript, CSS, SQL, or shells.

## 12. Logs, Audits, and Telemetry

Logs are an output context with their own grammar and consumers. Untrusted data can inject newlines, control characters, or sequences that mislead dashboards. Use structured logging with explicit fields, length limits, token/cookie/PII redaction, and context encoding when exporting to text/CSV/HTML.

~~~js
logger.info({
  event: 'profile.updated',
  requestId: validatedRequestId,
  outcome: 'success'
});
~~~

Never log raw request bodies or secrets simply for debugging convenience. When exporting logs to spreadsheets, guard against formula injection; when displaying logs in dashboards, render fields strictly as text.

## 13. File Uploads and Filenames

Client-supplied filenames should be retained only as display metadata after enforcing length limits and stripping control characters. Storage names must be server-generated; never use client filenames directly as paths.

Required controls:

- Cap byte sizes, file counts, and per-file sizes.
- Verify file types using actual content and appropriate parsers; never rely solely on extensions or client-sent MIME types.
- Store files in a quarantine area outside web roots.
- Defend against path traversal and platform-specific symlinks/reparse points.
- Scan/parse inside least-privileged workers with resource limits.
- When serving files, construct `Content-Disposition` using standard APIs and handle filenames per header rules.

## 14. Processing Data in the Proper Order

A general pipeline:

1. **Receive:** bound request/headers/body/files and enforce supported media types.
2. **Parse:** use standard parsers matching the exact format with no ambiguous fallbacks.
3. **Canonicalize:** decode once and normalize per business contract.
4. **Validate:** verify types, enums, lengths, ranges, formats, and authorization.
5. **Sanitize when needed:** apply only to structured formats like rich HTML or selectively allowed content.
6. **Store:** persist semantic data, avoiding pre-storing HTML-escaped strings as business data.
7. **Use:** keep data and code separate in SQL, shells, paths, and messages.
8. **Output:** encode/serialize strictly for each specific sink.
9. **Observe:** log minimal metadata with redaction and verified correlation IDs.

Not every piece of data requires all four operations. For example, an enum may need only parsing and validation; rich HTML needs a sanitizer; text rendered in HTML needs text encoding; SQL values need parameter binding.

## 15. Role-Based Training Curriculum

Effective training differentiates roles while sharing a common source-to-sink vocabulary:

| Role | Practices to master | Completion evidence |
|---|---|---|
| Developer | Select safe APIs, validate against schemas, encode/sanitize per sink | Pull requests with source-to-sink notes and tests |
| Reviewer | Identify parsers/sinks, spot string concatenation, verify context | Completed review checklist for new data flows |
| QA/security tester | Test boundary payloads, malformed inputs, and sink contexts | Regression tests and test evidence |
| Platform/SRE | Configure parser limits, CSP, logging, service identities, and alerts | Configuration reviews and telemetry |
| Product/analyst | Define allowed formats, rich content needs, and trust boundaries | Acceptance criteria including content contracts |

Every team must know when to escalate to a security champion or platform owner—for instance, when introducing raw HTML, new template engines, new upload types, shell integrations, or new parsers.

## 16. Practical Workshop Agenda

Run a 2–3 hour session supplemented by short sprint labs:

| Segment | Suggested duration | Activity |
|---|---|---|
| Kickoff | 15 minutes | Distinguish sources, transforms, and sinks using a real request |
| Concepts | 25 minutes | Validation, canonicalization, sanitization, encoding, and parameterization |
| Context lab | 40 minutes | Fix HTML, URL, JavaScript, JSON, and SQL examples |
| Downstream lab | 25 minutes | Shell, file uploads, logs, and message outputs |
| Review exercise | 25 minutes | Review a multi-sink diff and identify missing controls |
| Assessment | 15 minutes | Short quiz, explain choices, and capture improvement areas |

Use sanitized code from the actual product. Each lab needs a vulnerable version, a fixed version, and tests proving behavior. Never ask participants to test payloads against production or third-party systems.

## 17. Exercise: One String, Multiple Contexts

Given a hypothetical input:

~~~text
displayName = <b>Lan & Minh</b>
~~~

Ask learners to choose handling for each destination:

1. Profile page displaying literal text: use text nodes/`textContent`; the tag string renders literally as text.
2. Article editor allowing bold text: pass through an allowlist sanitizer; only the sanitized fragment renders as HTML.
3. User lookup query: bind value in SQL; do not HTML-encode before querying.
4. JSON API returning the name: use a serializer; never concatenate JSON manually.
5. Profile update log: structured field with length bounds and redaction; never concatenate raw input into log lines.

Evaluation question: why can't you sanitize once and reuse that output across all five destinations? Learners must explain the target parser and data/code boundary of each sink.

## 18. Source-to-Sink Review Exercise

Split into groups and distribute a diff containing these scenarios:

- A plain text field assigned to `innerHTML`.
- A URL percent-encoded without checking scheme/host.
- A sort column concatenated directly into SQL.
- A command built via a template string.
- A client-sent filename joined into a file storage path.
- A raw correlation ID written to logs.

For each scenario, the group must:

1. Label the source, transformations, and sink.
2. Identify the final parser.
3. Explain the impact if an attacker controls the input.
4. Select the context-appropriate API or control.
5. Write regression tests for valid, boundary, and malformed inputs.

Reject vague answers like "sanitize input." Reviewers must name the exact function/API, execution point, and why it fits the sink.

## 19. Code Review Checklist

- [ ] Sources of untrusted data are identified, including databases, queues, and file imports.
- [ ] Parsers and media types are selected explicitly with no ambiguous fallbacks.
- [ ] Canonicalization/decoding executes the exact intended number of times per contract.
- [ ] Validation verifies types, ranges, enums, lengths, byte limits, and cross-field rules.
- [ ] Authorization is checked independently from validation.
- [ ] Text renders via text APIs or template auto-escaping.
- [ ] Rich HTML uses parser-based sanitizers with reviewed allowlists.
- [ ] URLs are parsed and validated for scheme/host/port before placement in links.
- [ ] JavaScript is never constructed by concatenating input into source code.
- [ ] JSON uses serializers and response DTOs with field allowlists.
- [ ] SQL uses bound parameters; dynamic identifiers pass through allowlists.
- [ ] Shells use fixed executables, argument arrays, and avoid shell invocation where appropriate.
- [ ] Logs use structured fields, bounds, and redaction.
- [ ] File uploads use server-generated storage names, quarantine, and least privilege.
- [ ] Secondary outputs like errors, exports, notifications, and dashboards are reviewed.
- [ ] Tests cover context confusion, malformed inputs, and regressions.

## 20. Measuring Training Effectiveness

Do not measure success solely by attendance counts. Combine:

- **Knowledge checks:** participants accurately distinguish the four concepts and identify sinks.
- **Lab completion:** percentage of exercises with tests proving context-appropriate fixes.
- **Review quality:** PRs containing thorough source-to-sink analyses and completed checklists.
- **Defect trends:** XSS/injection/context-confusion defects caught pre-release vs. post-release.
- **Remediation time:** time from detection to fix with accompanying regression tests.
- **Coverage:** percentage of teams/services with security champions and periodic lab completion.

Use findings to guide subsequent training topics. If many participants confuse URL encoding with URL validation, expand the URL lab. If mistakes cluster around `innerHTML`, focus on templates and DOM APIs. If shell/SQL errors recur, standardize shared wrappers or libraries and update code review rules.

Avoid setting targets purely around warning counts or scan frequencies. Measure remediation quality and actual defect reduction; avoid creating incentives for teams to silence alerts or add overly broad allowlists just to hit KPIs.

## 21. Sustaining Knowledge in the Development Lifecycle

One-off training fades as codebases, frameworks, and dependencies evolve. Embed context-specific defense into daily workflows:

- Onboarding includes a source-to-sink module and short lab.
- Secure coding guidelines link directly to approved APIs of the active frameworks.
- Pull request templates prompt for sources, sinks, parsers, and tests.
- Security champions support reviews of new raw HTML, file, SQL, shell, and parser flows.
- CI runs regression tests for previously encountered vulnerabilities.
- Dependency updates verify behavioral changes in sanitizers, parsers, and template engines.
- Incident reviews feed back into labs and guidelines without exposing sensitive production data.

Shared helpers must expose context-explicit APIs, such as `renderPlainText`, `sanitizeRichHtml`, `validateRedirectUrl`, `queryWithParameters`, or `spawnTrustedTool`. Avoid generic helper names like `sanitize(value)` because callers cannot tell which context it protects.

## 22. Common Training and Implementation Pitfalls

| Pitfall | Consequence | Improvement |
|---|---|---|
| Teaching one sanitize function for all inputs | Output mismatches target parsers | Teach source-to-sink flows and contexts |
| Teaching only character blocklists | Misses encodings/grammars and breaks valid data | Schema validation, allowlists, and safe APIs |
| Encoding upon storage | Double-encoding and coupling data to one output format | Store semantic values, encode at sinks |
| Treating database data as trusted | Stored XSS or injection in jobs/reports | Preserve trust boundaries across storage and queues |
| Testing only happy paths | Misses malformed, boundary, and context-confusion bugs | Test boundaries, negative cases, and regressions |
| Reviewing only controllers | Overlooks templates, workers, exports, logs, and downstream services | Trace complete source-to-sink paths |
| Using ambiguous `sanitize` helpers | Callers apply them in wrong contexts | Name APIs explicitly by format and sink |
| Measuring success by attendance | Fails to prove code behavior improved | Measure labs, review quality, and defect trends |

## 23. Post-Training Action Plan

In the very next sprint, each team should select one real-risk data flow and complete:

1. Map the source-to-sink path from request or message to output.
2. List the final contexts and parsers.
3. Document active validation, canonicalization, sanitization, and encoding.
4. Replace string concatenation with safe APIs at relevant sinks.
5. Add regression tests for valid, boundary, and malformed inputs.
6. Add the checklist to pull requests and assign owners for related helpers/policies.

Review outcomes should retain links to code/tests and remediation owners; never copy sensitive payloads or secrets into training reports.

Context-specific defense is the discipline of recognizing how parsers interpret data and keeping data separate from code. Training must combine core concepts, per-sink labs, source-to-sink reviews, and measurable improvements in the codebase. When developers, reviewers, testers, and operators share a common vocabulary around validation, canonicalization, sanitization, and output encoding, teams catch defects early and apply the right protections across HTML, JavaScript, URLs, JSON, SQL, shells, logs, and filesystems.
