# Stored XSS

## 1. From stored data to code executing in the browser

Stored XSS, or persistent cross-site scripting, occurs when a system stores data controlled by an untrusted party and later places that data into a browser context capable of interpreting it as executable code or active content. Data entry time and code execution time can be separated by hours, reside in two different features, and involve two different user groups.

For example, a learner posts a comment on a course. The comment is stored in the database and then appears on the lesson page, notification page, and moderation screen. If one of those screens concatenates the comment into HTML without context-appropriate handling, the learner's content can run with the page's privileges when someone else views it. Notably, the comment author does not need access to the moderation screen to affect the moderator's browser.

In security requirements design, the goal does not stop at "prevent Stored XSS." It is necessary to specify which data can be controlled, where it is stored, which display paths it traverses, and what evidence proves data remains data at each display point.

After this lesson, learners will be able to:

- Identify the path from input source through storage to browser interpretation points.
- Distinguish output encoding, input validation, HTML sanitization, and supplementary controls.
- Translate Stored XSS risks into requirements with defined scope, owners, and acceptance criteria.
- Design storage and rendering for plain text, formatted content, APIs, and admin interfaces.
- Specify test, operational, and recovery evidence when dangerous data already exists.

## 2. Mechanism and trust boundaries

### 2.1. Four components of a Stored XSS path

An attack path typically has four components:

1. **Controllable source:** comment form, display name, file import data, integrated system responses, or document metadata.
2. **Storage location:** database tables, search indexes, queues, caches, drafts, or event systems.
3. **Distribution path:** APIs, template renderers, notification services, report exporters, or synchronization jobs.
4. **Interpretation point:** server-built HTML, client-side DOM operations, URL attributes, or browser code contexts.

It is not only relational databases that create Stored XSS. Data held in a search index and rendered on a results page can create the same risk. The essential condition is that data persists and later crosses the boundary from data into executable content.

```mermaid
flowchart LR
    A[User or integrated source] --> B[Comment ingestion API]
    B --> C[(Stored data)]
    C --> D[Lesson page]
    C --> E[Moderation screen]
    C --> F[Notifications and reports]
    D --> G{Render point}
    E --> G
    F --> G
    G --> H[Text displayed safely]
    G --> I[Unintended HTML or code interpreted]
```

The diagram models data flow; it does not mean the three screens must share a single render function. Each output path must be identified and controlled individually.

### 2.2. "Stored" does not equate to "trusted"

A common design mistake is assuming data read from an internal database has already been verified safe by the system. The database proves where data was stored, not that data is suitable for HTML, JavaScript, or URL contexts.

The following properties are also insufficient to skip output handling:

- The submitter was logged in or authorized to create content.
- The record was created by an administrator or approved by a moderator.
- Data passed through an internal API or authenticated integration system.
- Content passed length checks and Unicode normalization.
- SQL statements were parameterized.

These controls solve different problems. SQL parameterization protects SQL statement boundaries; it does not protect HTML boundaries when data is read back out.

### 2.3. Stored, reflected, and DOM-based are different perspectives

| Perspective | What it describes | Example |
| --- | --- | --- |
| Stored XSS | Data persists before reaching the victim | A comment stored in the database and displayed to an instructor |
| Reflected XSS | Data from a request is echoed without persistent storage | A search parameter concatenated into the results page |
| DOM-based XSS | Client-side processing passes data into a dangerous interpretation point | Client fetches content from an API and assigns it to `innerHTML` |

A single case can be both Stored XSS and DOM-based XSS: data is stored on the server, returned via API, and then passed by the client into `innerHTML`. Do not use classification labels as an excuse to ignore the rest of the path.

## 3. Scenario in a learning platform

Suppose the platform has a lesson commenting feature. Comments are plain text, up to 2,000 characters. Learners can edit only their own comments; instructors and moderators can view all comments within their management scope.

A record may look like:

```json
{
  "id": "comment-1842",
  "lessonId": "lesson-27",
  "authorDisplayName": "Learner A",
  "body": "The example in this lesson helped me understand much better.",
  "contentType": "PLAIN_TEXT"
}
```

Both display name and comment body originate from users. They must be handled properly even when `id`, `lessonId`, and record access permissions have been accurately verified.

### 3.1. Dangerous client-side path

The snippet below illustrates rendering incompatible with the plain text requirement:

```javascript
// Bug illustration: body is interpreted as HTML.
const bodyElement = document.createElement("div");
bodyElement.innerHTML = comment.body;
document.querySelector("#comments").append(bodyElement);
```

In an isolated test environment, a non-exfiltrating marker string can be used to observe unintended interpretation:

```html
<img src="invalid-probe" onerror="window.__storedXssProbe = true">
```

If the browser turns this string into an element with an event handler and the handler is allowed to run, the marker variable changes. This is merely a test signal for one render path, not a complete verification suite for all forms of XSS. A CSP policy might block the handler while unintended HTML interpretation still exists.

### 3.2. Safe path for plain text

```javascript
const bodyElement = document.createElement("div");
bodyElement.className = "comment-body";
bodyElement.textContent = comment.body;
document.querySelector("#comments").append(bodyElement);
```

`textContent` places data into a text node. `<`, `>`, quotes, and remaining characters are displayed as text at that location rather than used to create HTML elements from comment content.

To preserve line breaks, presentation can be defined in CSS:

```css
.comment-body {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
```

There is no need to replace newlines with `<br>` strings and switch everything to `innerHTML`. Presentation decisions can be achieved while keeping data in a text node.

### 3.3. Admin screens are an independent output path

If the lesson page uses `textContent` yet the moderation screen concatenates the same field into raw HTML, the risk still exists. Admin screens typically hold higher privileges and broader data access, so consequences can be greater.

Stored XSS does not require reading cookies. Even with `HttpOnly` session cookies, code executing in the application's origin can perform actions permitted by the UI and current session, depending on architecture and related controls. Thus, "cookies cannot be read" is not a criterion proving Stored XSS has been addressed.

## 4. Translating threats into verifiable requirements

### 4.1. Requirement statements must state both conditions and outcomes

Weak requirement:

> The system must filter XSS in comments.

This fails to indicate whether comments may contain HTML, where "filtering" occurs, which screens are covered, and what constitutes passing.

Clearer requirement:

> The comment body field is defined as plain text. Every web interface displaying this field must insert data into a text node or use the template's HTML escaping mechanism in a text context. Data must never be converted into raw HTML or executable code. This rule applies to lesson pages, profile pages, moderation screens, web notifications, and HTML reports.

This requirement connects to the data model, usage inventory, and test evidence.

### 4.2. Illustrative requirement set

The codes below are examples for specifying a feature, not standard codes automatically applied to every system.

| ID | Security requirement | Expected acceptance evidence |
| --- | --- | --- |
| SXSS-01 | Every user- or integration-supplied content field must be classified as plain text, bounded allowed HTML, URL, or another defined data type | Data contract clearly stating field type and source |
| SXSS-02 | Every place displaying plain text must use text nodes or context-appropriate escaping, including admin screens | Inventory of render paths and test results per path |
| SXSS-03 | Comment data must not enter tag names, attribute names, event handlers, JavaScript code, CSS code, or executable templates | Design and usage-site review proving these positions accept no comment data |
| SXSS-04 | User-entered links are accepted only under scheme, destination, and purpose policy; when building HTML, attributes must be handled per context | Valid and invalid scheme cases tested |
| SXSS-05 | Permitted HTML content must pass through an approved allowlist sanitizer before rendering as HTML | Sanitizer policy, version configuration, and policy test cases |
| SXSS-06 | Legacy records, bulk imports, and synced data must undergo the same render policy as newly created data | Tests across these sources and corresponding consuming UIs |
| SXSS-07 | Caches and transformation outputs must not invalidate guarantees of encoding or sanitization mechanisms | Key design, policy versioning, and cache invalidation mechanisms |
| SXSS-08 | When Stored XSS content is detected, operations teams must be able to quarantine records, invalidate rendered copies, and determine exposure scope | Incident response procedure and drill on test data |

"Every display location" must be turned into a finite list with accountable owners, not left as a generic promise. When adding new screens, that inventory must be updated in the same design change.

### 4.3. Linking requirements to risks and owners

Example traceability chain:

```text
Asset: moderator's action privileges
    ↓
Threat: stored comment executes code on the moderation screen
    ↓
Requirement: SXSS-02 + SXSS-03
    ↓
Design decision: body field is PLAIN_TEXT; render via text node
    ↓
Evidence: test store → open moderation screen → observe text/DOM
    ↓
Owner: admin UI team; coordinate with API team on data contract
```

Output controls belong where the render context is known. The API team must still publish data types and maintain consistent contracts, but cannot guarantee safety for all clients merely by "escaping once" in JSON.

## 5. Storing data and handling at output

### 5.1. Store values per data model, not a single escaped copy for everywhere

For plain text, retain business values after necessary checks such as type, length, and feature character rules. Each output path applies appropriate handling at the point of use.

For example, the string `A < B & C` may need to be:

- Displayed as that exact string in a text node.
- Escaped when the server inserts it into HTML text.
- Represented by a JSON serializer in an API response.
- Handled per another format's rules when exported to a different product.

If `A &lt; B &amp; C` is pre-stored and a template continues escaping, users may see `&lt;` and `&amp;` instead of the original characters. Worse, another team might add a "decode for readability" step before calling `innerHTML`, creating a new dangerous interpretation path.

Output encoding is not a permanent decontamination step. Encoded output is meaningful only within the context the encoder was designed to serve.

### 5.2. Distinguish control types

| Control | Primary purpose | Limits regarding Stored XSS |
| --- | --- | --- |
| Input validation | Confirm data conforms to business contract | Does not replace output handling for freeform text fields |
| Output encoding | Represent data so parsers do not treat it as syntax or code in a concrete context | Must match exact context; does not turn dangerous positions into universally safe positions |
| HTML sanitization | Remove or transform out-of-policy HTML when the feature allows HTML | Needs policy, suitable library, and maintenance; output can become unsafe if improperly transformed afterward |
| Authorization | Restrict who may create, edit, read data, and perform actions | Users authorized to enter content can still submit dangerous data |
| CSP | Restrict ways the browser may load or execute content per policy | Supplementary layer; does not fix rendering bugs or replace encoding/sanitization |
| `HttpOnly` cookie | Restrict JavaScript from directly reading cookies | Does not block all actions in-page code can perform with the current session |

For certain narrowly structured fields, input allowlists can eliminate many dangerous representations. Even so, context-appropriate rendering requirements must remain to avoid relying on fragile assumptions about all current and future data sources.

## 6. Choosing controls by output context

### 6.1. No single escape function works for every position

| Usage position | Appropriate design direction | What to avoid |
| --- | --- | --- |
| Text inside HTML elements | HTML text escape on server or create text node on client | Concatenating data directly into raw HTML |
| Ordinary HTML attribute values | Fixed attribute name, enclose value in quotes, and attribute-encode when building HTML strings | Letting data control attribute names or omitting quotes |
| Link addresses | Enforce URL policy and handle attribute when building HTML | Assuming quote escaping makes every URL scheme safe |
| JavaScript content | Design so data passes via data channels and safe APIs instead of code concatenation | Putting data into event handlers, `eval`, or code strings |
| CSS content | Restrict via structured values or fixed choices | Letting freeform comment fields control CSS strings |
| Permitted formatted HTML | Allowlist sanitizer and controlled render points | Using a text encoder and decoding back to "restore HTML" |

Attributes like `onclick` contain code; they do not belong to ordinary text attributes. Likewise, values in `href` and `src` have URL semantics. Using a DOM API instead of string concatenation reduces some syntax risks but does not guarantee semantic safety for every attribute type.

### 6.2. Server-side templates

With a template engine providing default escaping in HTML text contexts, plain text comment fields should use that mode. Raw HTML output modes belong exclusively to a separate data contract with a sanitizer and controlled usage points.

The pseudocode below shows contract differences, not a specific library's API:

```text
renderText(comment.body)           // body is plain text
renderSanitizedHtml(approvedHtml)  // HTML passed through a defined policy
```

Do not design a generic helper named `renderSafe(value)` that internally guesses type by checking whether the string contains `<`. Content type must come from the functional contract, not from syntactic guesses on the current value.

When using server-side template escaping, verify the exact contexts the template protects. Capability to escape HTML text does not mean the same expression is safe inside a JavaScript block, CSS, or a URL with special meaning.

### 6.3. JSON APIs and clients

An API can return comments via JSON with an appropriate `Content-Type` using a standard serializer. This guarantees JSON structure is built properly, yet values inside JSON remain untrusted data for subsequent usage steps.

Example:

```javascript
const response = await fetch("/api/comments/comment-1842", {
  headers: { "Accept": "application/json" }
});

if (!response.ok) {
  throw new Error("Could not fetch comment");
}

const comment = await response.json();
document.querySelector("#comment-body").textContent = comment.body;
```

This snippet illustrates parsing JSON and displaying a field as text. It does not include full error handling, authentication, authorization, or UI lifecycle of a complete application.

A useful architectural requirement is: the API declares `body` as plain text; all web clients must preserve that semantics. Never call `innerHTML` merely because data "came through the backend."

### 6.4. User-supplied links

Suppose comments also include a document reference link. The link field needs its own policy, such as accepting only absolute URLs with the `https:` scheme used solely for user-initiated navigation. If the feature allows links only to specific domains, add rules checking the parsed host; do not substitute string prefix checks for URL parsing.

Client-side illustration code:

```javascript
function parseReferenceUrl(rawValue) {
  let parsed;
  try {
    parsed = new URL(rawValue);
  } catch {
    return null;
  }

  if (parsed.protocol !== "https:") {
    return null;
  }

  if (parsed.username !== "" || parsed.password !== "") {
    return null;
  }

  return parsed;
}

const parsed = parseReferenceUrl(comment.referenceUrl);

if (parsed !== null) {
  const link = document.createElement("a");
  link.href = parsed.href;
  link.textContent = "Reference document";
  document.querySelector("#reference").append(link);
}
```

The example shows only scheme and credential-in-URL policy. It does not prove the destination website is trustworthy or satisfies anti-phishing policy. The server must also enforce required data contracts; client-side checks protect only the illustrated usage path.

If constructing links via server-side HTML strings, beyond URL policy you must encode for a quoted attribute value. URL-encoding a query component also does not replace HTML attribute encoding of the full value when placed into HTML.

### 6.5. Avoid nested contexts

For instance, a template concatenates a comment into a JavaScript string, and JavaScript then concatenates that string into HTML, creating at least two parser layers. Picking a single encoder does not resolve this entire path.

A more verifiable design is:

1. Server returns data via a separate JSON API.
2. Client parses JSON using platform mechanisms.
3. Client places text fields into `textContent`.
4. All intentional HTML generation points reside in a separate render API with a defined policy.

Embedding JSON inside an HTML document element also requires attention to HTML parser boundaries; "valid JSON" does not automatically prove that embedding safe. When embedding is unnecessary, a separate JSON channel reduces requirement and testing complexity.

## 7. When a feature genuinely needs formatted content

### 7.1. Define the capability set before choosing a sanitizer

A discussion post may need bold text, lists, and links. The requirement should list those exact capabilities instead of allowing undefined "safe HTML."

Example functional policy:

- Allow paragraphs, line breaks, bold, italic, and lists.
- Allow links conforming to the system's URL policy.
- Disallow scripts, event attributes, arbitrary styles, forms, or frames.
- Disallow SVG, MathML, and other namespaces in this simple feature.
- Prevent submitters from controlling attributes affecting DOM identifiers if the feature does not need them.

This is a choice for a specific feature. A product with broader needs must evaluate and specify separately; never expand the allowlist just because an editor emits extra markup.

### 7.2. Content processing pipeline

```text
User content or imported record
    → validate contract and resource limits
    → parse input format if any
    → convert to HTML if feature uses Markdown
    → sanitizer per target HTML policy
    → store or generate policy-versioned rendered copy
    → controlled HTML render point
```

If using Markdown, decide whether inline HTML is permitted. Disabling inline HTML does not mean skipping link policies or other conversion steps. HTML output after transformations must still meet the feature's safety contract.

A dedicated sanitizer library must be used strictly per its design and chosen policy. Regexes replacing a few tags or stripping `script` strings are not reliable HTML parsing and restriction mechanisms.

### 7.3. Sanitized values are not safe everywhere

Output sanitized for use as an HTML fragment must not automatically be inserted into JavaScript, CSS, URLs, or HTML attribute values. Moving to a different context requires a different contract.

Additionally, operations after the sanitizer can break initial guarantees:

- Concatenating additional HTML from an unprocessed field.
- Running string replacements that restore stripped tags or attributes.
- Passing the fragment through a DOM-manipulation library with behavior outside the model.
- Decoding entities and re-parsing as HTML.

Requirements should specify where the sanitizer runs relative to transformations and the final render point. Do not merely check that source code "calls a sanitizer."

### 7.4. Policy versioning and legacy data

If storing sanitized HTML copies, track which policy produced each copy. When changing policies or fixing bugs in the processing mechanism, there must be a way to regenerate or invalidate old copies.

A conceptual model might include:

```text
sourceContent
sourceFormat
renderedHtml
renderPolicyVersion
renderedAt
```

This is a modeling suggestion, not a mandate to store all five fields in every application. If storing unsanitized original source to support editing or regeneration, restrict access to that source and never treat it as a fallback render path.

When the sanitizer fails, the system needs clear degraded behavior: reject the update, hide rich text, or display as plain text per product decision. Never fall back to raw HTML output to keep the feature running.

## 8. Propagation paths commonly overlooked

### 8.1. Search, previews, and excerpts

Search results often highlight keywords using markup. If the backend returns a string concatenating original content with highlight tags and the client drops it directly into HTML, the original content can traverse a dangerous path.

A more controllable design returns content alongside match positions, and the client builds text nodes and highlight elements via DOM APIs. If the search service returns HTML fragments, there must be an explicit contract on sources, allowed tags, and processing before rendering.

Similarly, tooltips, preview boxes, toasts, and notifications must not be implicitly exempted because they show few characters. Truncating strings is not an XSS control; truncation can also alter how parsers read structure when data is improperly concatenated.

### 8.2. Reports and exports

A comment may appear in an HTML report for instructors. If reports use a different template, that path must still handle plain text in the right context.

If the system uses intermediate HTML to generate another export format, evaluate the rendering engine and its resource privileges. Risks in export engines can differ from browser XSS; do not use web UI test results to conclude the entire export pipeline is safe.

### 8.3. Logs and log viewers

Logs can contain usernames, titles, or comment excerpts. Web log viewers are also consumers of that data. Escape per display context while limiting sensitive data and record sizes.

A security dashboard must not trust a string just because it was recorded by a logging service. Dangerous data can persist in logs and become Stored XSS against operations personnel.

### 8.4. Caches and historical data

Fixing a component does not necessarily remove previously generated HTML from caches, stored notifications, or report snapshots. Remediation designs must list copies that could continue distributing content.

Legacy data must also flow through the new render mechanism. Applying checks only to records created from deployment day onward can leave the same vulnerability on earlier comments.

## 9. Acceptance criteria and evidence

This section describes evidence requirements should demand across the development lifecycle. Having this list in a specification does not replace executing tests on the system.

### 9.1. Testing the entire store-then-read path

An acceptance case for plain text comments must include at least:

1. Create data using an account authorized to enter comments.
2. Confirm data passes through the feature's real storage path in a test environment.
3. Close the input context and read back via another session or an account with an appropriate viewer role.
4. Open every display location within requirement scope.
5. Confirm content stays text, spawning no elements or handlers controlled by content.
6. Test re-read paths after edits, bulk imports, or cache restores if the feature includes those paths.

Merely pasting a string into a demo page bypassing storage does not prove the feature's Stored XSS requirement is met.

### 9.2. Illustrative case matrix

| Case | Data or action | Expected outcome |
| --- | --- | --- |
| Syntax characters | Text with `<`, `>`, `&`, single and double quotes | Displays literal text in exact position |
| HTML in plain text field | String containing formatting tags | Displays characters of the string; creates no tags from field |
| Probe with handler | Marker string in isolated environment | Creates no handler from data, causes no execution marker change |
| Read under different role | Learner creates, moderator opens | Preserves same plain text contract on admin screen |
| Data via API | API returns string with HTML syntax | JSON parsed as data; client renders using appropriate mechanism |
| Legacy records | Display content created prior to change | Passes through current render policy |
| Rich text | Content with allowed tags and out-of-allowlist parts | Preserves permitted formatting, strips or rejects out-of-policy parts per spec |
| Out-of-policy URL | Disallowed scheme | Does not produce active links violating policy |
| Repeated loads | Save, read, edit, and re-read strings with HTML entities | Produces no double encoding or decode-then-execute chains |
| Sanitizer unavailable | Rich text processing failure in test environment | Executes specified degraded behavior |

For rich text, verify output structure against the allowlist, not merely that the string lost a keyword. For plain text, inspect both display and DOM to catch cases where HTML was created even if execution was temporarily blocked by another control.

### 9.3. Insufficient evidence

- A comment-save request returning a success code proves only that the save operation was processed.
- No alert dialog popping up does not prove all XSS forms are eliminated.
- CSP blocking a handler does not prove the render point used the right context.
- A unit test of an encoder does not prove every screen invokes the encoder.
- Testing with a learner account does not replace testing the administrator display path.
- An automated scan result does not replace a complete inventory of storage sources and consumers.

Acceptance results should record application version, render policy, data paths, user roles, and scope limits. That way, when adding a new consumer, teams know which evidence must be supplemented.

## 10. Design mistakes to recognize

### 10.1. Blocking only script tags

HTML has many forms of active content and special-meaning positions. Removing one tag name or keyword does not create a safe policy. For plain text, choose text render points; for HTML, use an appropriate parser and allowlist.

### 10.2. Escaping everything at the API

An API may be used by multiple clients with different contexts. Storing or returning a generic HTML-escaped copy blurs the data contract and can cause double encoding. Output handling belongs with the context-aware consumer; the API clearly declares data types and sources.

### 10.3. Using moderation permissions instead of render policy

Content moderation is a business process. Moderators can miss dangerous strings, accounts can be compromised, or data can arrive from other ingestion paths. Approval does not turn text strings into trusted code.

### 10.4. Treating the editor as a security boundary

An editor producing restricted HTML in the UI does not mean requests sent to the server share those restrictions. The server must enforce contracts and processing policies because senders can craft requests using other tools.

### 10.5. Enabling CSP and ignoring the root bug

CSP can reduce exploitability depending on policy and environment support. However, unintended HTML content can still cause other impacts, and policies can change. The root requirement remains that data must not enter interpretation points outside the defined contract.

### 10.6. Fixing the main page while leaving secondary screens broken

A field used across multiple interfaces needs a maintainable consumer inventory. Checking only the highest-traffic page often misses higher-privilege locations such as moderation, support, or operations.

## 11. Operations and recovery when dangerous data already exists

Stored XSS has the characteristic that fixing code does not necessarily remove existing data or rendered copies. Response requirements must cover both the buggy path and content copies.

A procedure may include:

1. Identify affected data fields, render paths, and application versions.
2. Quarantine records or temporarily disable the affected render feature using prepared mechanisms.
3. Fix the interpretation point and verify the data contract aligns with functional intent.
4. Invalidate caches, fragments, notifications, or exports that could still distribute dangerous content.
5. Assess the scope of viewers, potentially affected data, and suspicious actions.
6. Execute session handling, notifications, and recovery per organizational evidence and incident procedures.
7. Add missing paths to the consumer inventory and regression evidence.

Do not default to deleting all suspected content before preserving needed evidence. Copies kept for investigation must be managed as untrusted data, access-restricted, and viewed using safe mechanisms.

Useful operational metrics can include the count of inventoried render paths, paths with acceptance evidence, rendered copies still on old policies, and time to invalidate affected copies. These metrics are meaningful only when denominators and scope are clearly defined.

## 12. Short specification template for plain text comments

```text
Requirement: SEC-COMMENT-STORED-XSS

Objective:
Prevent user-controlled comment content from being interpreted as active
HTML or code in the platform's web interfaces.

Data scope:
body and authorDisplayName, including newly created data, imports, and legacy records.

Display scope:
Lesson pages, profile pages, moderation screens, web notifications,
and HTML reports using the fields above.

Contract:
These fields are plain text.
Type and length limits are enforced per business contract.
Storage does not change the trust level of content.

Required design:
Server renders using escaping appropriate for HTML text, or client places
data into a text node. Do not pass data into raw HTML, handlers, code
strings, or template structural positions.

Acceptance evidence:
Store and read back under a different role across each display path.
Inspect text and DOM with syntax characters, tag-containing strings, and test probes.
Confirm no elements or active behaviors emerge from those fields.

Failure behavior:
Never fall back to raw HTML rendering. Execute defined degraded behavior
and log operational events per data policy.

Owners:
API team owns field contracts; each UI team is responsible for its own
render points; operations team manages content quarantine capabilities.
```

This template turns an information security goal into concrete obligations for data, architecture, UI, and operations. The decisive aspect of Stored XSS is the interpretation boundary at each output path: stored data must never automatically become trusted content when someone else opens it.
