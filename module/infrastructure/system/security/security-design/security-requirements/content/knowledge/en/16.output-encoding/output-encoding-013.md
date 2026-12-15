# Encoding at the output boundary

## 1. The output boundary is where data changes how it is interpreted

Encoding at the output boundary is the principle of processing data at the point where an application places it into a concrete output context, right before a receiving component can interpret it according to that context's syntax. The goal is keeping data in the role of data rather than letting characters inside data alter structure or become unintended code.

A course name like `Java < Fundamentals & Advanced >` can travel to an HTML page, a JSON response, a web notification, and a plain-text file. The business value remains that course name, yet the valid and safe representation at each output differs. Pre-encoding into a single shared copy for everywhere loses context information and often causes display bugs or vulnerabilities.

In the security requirements module, this principle must be turned into concrete obligations: who knows the final context, which parsers data passes through, which mechanisms protect each position, and what evidence shows no output path was missed.

After this lesson, learners will be able to:

- Identify output boundaries in server-rendered apps, client apps, and multi-consumer systems.
- Distinguish business values from encoded or serialized representations.
- Select controls for HTML text, HTML attributes, URLs, and other data-processing paths.
- Recognize premature encoding, wrong-context encoding, double encoding, and post-encoding transformations.
- Write security requirements with clear acceptance criteria and accountability at every data output point.

## 2. Data, representation, and parsers

### 2.1. One value has multiple representations

Consider the business value:

```text
An & Binh <Group A>
```

If placed into HTML text, a representation can be:

```html
An &amp; Binh &lt;Group A&gt;
```

When the browser parses this representation inside the proper HTML text context, the user still sees the original name. Structural characters are represented so they do not spawn a `Group A` element from data.

If the value goes through JSON, the JSON serializer must produce a valid JSON string. That JSON string does not need to be treated as pre-encoded HTML text. When the client receives the value and places it into HTML, the client must still use a mechanism suited to the display context.

Three concepts to keep separate:

| Concept | Meaning | Example |
| --- | --- | --- |
| Business value | Content the feature intends to store or process | A user's display name |
| Transport representation | Encoded or serialized form to move values across a protocol | A string field in UTF-8 JSON |
| Output-context representation | Form preserving data at a location with a specific parser | String escaped for HTML text |

UTF-8 defines how characters are represented as bytes. HTML entity encoding defines how certain characters are represented in HTML syntax. Using UTF-8 does not replace handling characters with HTML structural meaning.

### 2.2. Ask "who will read this string as a language?"

To identify boundaries, trace the processing chain and ask:

1. Does the next component receiving data have a parser?
2. Which language or format does that parser read?
3. Into which structural position is the data placed?
4. Can data control structure, attribute names, code, or navigation destinations?
5. After this parser processes it, does another parser interpret it next?

For example, a JSON response parsed by the client and then assigned to `innerHTML` involves two distinct stages. Proper serialization protects JSON structure. It does not automatically protect the subsequent HTML parse.

### 2.3. A boundary is not necessarily a network boundary

Within a single application, boundaries may include:

- Server placing data into an HTML template before returning a response.
- Client placing fields received from an API into the DOM.
- Reporting service placing data into a separate HTML template.
- Log viewer placing a record into a web UI.
- Notification job placing a title or username into HTML content.

A DOM call happening entirely inside the browser can still be a critical output boundary. Conversely, a database write does not automatically become an HTML boundary merely because data will be displayed in the future.

## 3. Principle of placing controls where context is known

### 3.1. Encode late by context, do not delay all checks

"Encode at output" does not mean waiting until the end to validate data. Immediately upon receiving data, the system must still validate type, length, domain, and authorization per the business contract.

The difference is not forcing one output-specific representation as a shared value system-wide. A display name can be business-valid yet contain HTML-significant characters. Input validation and output encoding perform two distinct duties.

```text
Receive data
    → validate structure and business rules
    → store or process value per data model
    → identify consumer and output context
    → encode, serialize, or use appropriate safe API
    → pass into receiving component
```

### 3.2. A domain model should not carry one screen's context

Suppose a course object has a `title` field. If the business layer replaces `title` with an HTML-escaped version, every other consumer has to know that detail. JSON APIs might return `&amp;`; mobile apps might display literal HTML entities; web UIs might escape a second time.

A cleaner design keeps `title` as the course name and makes output adapters responsible for representation:

```mermaid
flowchart LR
    A[title value in business model] --> B[HTML page template]
    A --> C[JSON serializer]
    A --> D[HTML report template]
    B --> E[Escape HTML text at render position]
    C --> F[Valid JSON string]
    D --> G[Escape per report context]
    F --> H[Client uses text node when displaying]
```

The diagram illustrates responsibility assignment. It does not demand writing a separate custom encoder for every screen; screens sharing the same context should use consistent platform-standard mechanisms.

### 3.3. Centralize mechanisms, keep decisions contextual

Encoding libraries, template configurations, and usage guidelines can be managed centrally. However, choosing the context must still sit where it is known where data is being inserted.

A generic `makeSafe(value)` function cannot deduce whether the value goes into HTML text, a URL, an attribute, or JavaScript. A function name hiding context also misleads callers into thinking output works everywhere.

A clearer illustrative contract is:

```text
writeHtmlText(value)
writeQuotedHtmlAttribute(value)
writeJsonDocument(document)
buildUrlFromValidatedComponents(components)
```

These are conceptual operation names, not a specific library's API. In implementation, use standard mechanisms chosen for the platform and restrict points bypassing them.

## 4. Choosing handling by output position

### 4.1. HTML text

When data is purely text displayed inside an element, requirements must ensure data characters do not create HTML structure.

On the server, use template escaping matching the HTML text context. On the client, create text nodes or use `textContent` on ordinary text-display elements.

```javascript
const heading = document.createElement("h2");
heading.textContent = course.title;
document.querySelector("#course-header").append(heading);
```

Do not manually HTML-escape `course.title` before assigning to `textContent`. This API creates text content at that site. Passing an already-escaped string can make users see literal `&lt;` or `&amp;` characters.

Contrast with a path unsuitable for freeform text:

```javascript
// Do not use this approach when title is user-controlled text.
document.querySelector("#course-header").innerHTML =
  "<h2>" + course.title + "</h2>";
```

The hazard here is that `innerHTML` asks the browser to parse the string as HTML. Course title data is concatenated into the HTML language instead of placed into a text node.

### 4.2. HTML attribute values

When the server builds HTML via templates, text attributes need fixed names, quoted values, and attribute-context encoding. Never let data control attribute names.

On the client, DOM APIs can be used with defined ordinary attributes:

```javascript
const label = document.createElement("span");
label.textContent = course.shortTitle;
label.setAttribute("title", course.fullTitle);
```

This example uses `title`, a fixed text attribute. It does not prove `setAttribute` is safe for all attribute names. Event-handler attributes hold code; URL attributes carry dedicated semantic rules. Never pass user-chosen attribute names into a generic helper and assume all outputs are safe.

### 4.3. URLs have two separate issues: semantics and representation

For a link, answer both questions:

- Is the URL permitted under functional policy?
- How is the URL placed into HTML or the DOM?

HTML attribute encoding can keep quotes in data from breaking attribute syntax, yet it cannot turn an out-of-policy scheme into an accepted navigation target.

Conversely, percent-encoding a URL component does not replace HTML attribute encoding when the entire URL enters an HTML string.

Example building an internal link from an identifier:

```javascript
const link = document.createElement("a");
const url = new URL(
  "/courses/" + encodeURIComponent(course.id),
  window.location.origin
);

link.href = url.href;
link.textContent = course.title;
document.querySelector("#course-link").append(link);
```

This snippet illustrates two distinct positions: `course.id` serves as a path component; `course.title` enters a text node. The identifier must still meet the feature's contract. Actual path handling must also match how routers and servers decode; encoding does not replace identifier design or resource authorization.

Do not percent-encode an entire URL expecting `:`, `/`, `?`, and `&` to keep their structural roles. Use URL builders and handle each component with component-specific APIs.

### 4.4. JavaScript and CSS

Freeform data should not be concatenated directly into event handlers, code strings, function names, or CSS snippets. An HTML text encoder does not protect these positions.

Prefer passing data through a separate data channel and using APIs executing defined behavior. For instance, use a course ID in data and a fixed listener instead of building an `onclick` string with data concatenated in.

```javascript
const button = document.createElement("button");
button.type = "button";
button.textContent = "View details";
button.addEventListener("click", () => {
  openCourseDetails(course.id);
});
```

In the example, `openCourseDetails` is defined application code; it receives the ID as data. That function itself must still handle the ID properly at downstream boundaries and check access permissions on the server.

For styling choices like label color or size, map business values to a fixed set of classes. There is no need to let users enter arbitrary CSS snippets to satisfy a narrow presentation requirement.

### 4.5. JSON is not HTML

JSON serializers protect JSON structure when generating JSON documents. Once the client parses the document, individual values can still flow into another context.

```javascript
const response = await fetch("/api/courses/current", {
  headers: { "Accept": "application/json" }
});

if (!response.ok) {
  throw new Error("Could not read course data");
}

const course = await response.json();
document.querySelector("#course-title").textContent = course.title;
```

Requirements should mandate the API uses a standard serializer and responds with the right content type. Client-side requirements must further dictate how `title` is used. Never use one requirement to replace the other.

## 5. Nested contexts and parser ordering

### 5.1. An expression can traverse multiple languages

Consider a design concatenating a username into a JavaScript string inside an HTML document; JavaScript later concatenates that string into HTML. That path involves an HTML parser, JavaScript syntax, and a subsequent HTML parse.

The mistake is picking one familiar encoder and applying it once to the whole string. Valid syntax at the inner layer does not guarantee preserving the outer layer's boundary.

In particular, a valid JSON string does not prove it is safe when embedded inside the content of a `script` element in HTML. The HTML parser still decides element boundaries before inner code or data is processed in its respective language.

### 5.2. Reduce parsers instead of adding manual escapes

A more verifiable design can be:

1. Return data via a separate JSON endpoint.
2. Client uses platform JSON parsing mechanisms.
3. Text data goes into text nodes.
4. UI behavior attaches via fixed application code.

If architecture requires embedding data in HTML, use platform-supported methods matching that exact embedding and document all participating parsers. Never infer "a serializer was used" means results can be inserted anywhere.

### 5.3. Properly encoding and then transforming further can lose safety

Suppose the first layer escapes a string for HTML text. A downstream layer decodes entities wanting "nice display," then assigns to `innerHTML`. Guarantees from the initial encoding step no longer apply to the new path.

Transformations requiring inspection include:

- Decoding entities or percent-encoding.
- Concatenating unprocessed data onto an already-processed fragment.
- String replacements inserting highlight tags, icons, or links.
- Passing through Markdown, templates, or DOM transformers.
- Moving processed values into a location with a different context.

The requirement to "encode right before rendering" must accompany a requirement forbidding safety-altering transformations between encoding and interpretation. If a transformation is necessary, the output after transformation must be re-evaluated.

## 6. Intentional HTML: sanitization and separate contracts

### 6.1. When the goal is text, encode; when the goal is bounded HTML, an HTML policy is needed

If a course description is defined as plain text, displaying `<strong>` tags literally as text is the right outcome. Never disable escaping to accommodate data that happens to contain markup.

If the feature needs formatted content, a different contract is needed: which tags, attributes, and URLs are permitted; what the source format is; which sanitization mechanism guarantees output complies with policy.

HTML text encoding turns markup into text. Sanitization aims to keep a permitted subset of HTML structure while removing or transforming out-of-policy parts. These two operations cannot swap arbitrarily.

### 6.2. A "processed" value must state where it was processed for

A name like `safeDescription` is too vague if developers do not know which context the value is safe in. A better model expresses the contract clearly, for instance:

```text
descriptionText: business text
approvedDescriptionHtml: HTML fragment per course description policy
descriptionPolicyVersion: policy version that produced fragment
```

This is a conceptual example, not a mandatory proposal to store all three fields. Regardless of storage model, sanitizer output for HTML fragments must never automatically be considered suitable for JavaScript, CSS, or attribute values.

If using specialized data types to represent fragments, constructors and value-creation sites must be controlled. A wrapper named `TrustedHtml` that lets any caller wrap arbitrary strings merely relocates the bug.

### 6.3. Never fall back to raw output

When an encoder or sanitizer cannot process data per contract, the system needs explicit failure behavior. It may reject content generation, show a notice, or degrade to plain text per functional decision.

Never catch an error and emit the raw string to "keep the page working." That behavior turns processing failures into control bypasses.

## 7. Specifying security requirements by boundary

### 7.1. From generic statements to measurable obligations

Weak requirement:

> All data must be escaped.

This omits context, timing, output paths, and accountability. It may even be implemented as escaping on input for all data, breaking shared contracts.

Clearer requirement:

> The course name field is plain text. Every web interface displaying this field must use text creation or context-appropriate escaping at the render point. Business values must not be replaced by HTML-escaped copies in shared models. All HTML rendering exceptions require separate contracts and controlled creation points.

To make "every web interface" measurable, maintain a consumer inventory with scope and owners rather than a bare statement in documentation.

### 7.2. Illustrative requirement set

| ID | Requirement | Expected evidence |
| --- | --- | --- |
| OEB-01 | Every field controllable by users or integrated systems must have a data type and output-path inventory | Field contract and consumer inventory |
| OEB-02 | Every data output point must identify its parser, insertion position, and matching protection mechanism | Boundary record tied to component or template |
| OEB-03 | Shared business models must not replace original text with HTML-escaped copies just to serve one screen | Data-flow design and multi-consumer tests |
| OEB-04 | Plain text must render via text nodes or appropriate template escaping | Evidence across each in-scope display path |
| OEB-05 | Tag names, attribute names, handlers, and executable code must not be formed from freeform text fields | Inspection of usage points and render API design |
| OEB-06 | URL components must be handled structurally; URLs must satisfy semantic policy before use | URL contract tests and output insertion checks |
| OEB-07 | Never decode or transform encoding results and feed into a new parser without evaluating the new boundary | Transformation sequence diagram and matching regression tests |
| OEB-08 | Intentional HTML must have a sanitization policy and render only at designated sites | Policy, fragment creation points, and render points |
| OEB-09 | Output processing failures must not lead to emitting raw data into executable contexts | Failure behavior tests and display outcomes |
| OEB-10 | When adding consumers or changing contexts, update the boundary record and acceptance evidence | Design change accompanied by new consumer test criteria |

These IDs illustrate how to specify. Coverage depth, tooling, and approval workflows must be chosen for the concrete system.

### 7.3. Record for a single boundary

A concise record can contain:

```text
BOUNDARY: course-title-on-detail-page
SOURCE: course.title from course API
DATA CONTRACT: plain text, with business length limits
DESTINATION: h2 content on detail page
PARSER/CONTEXT: text node in DOM
CONTROL: textContent on application-created h2 element
POST-PROCESSING: do not re-parse content as HTML
OWNER: course UI team
EVIDENCE: end-to-end test from stored data to detail page
```

If the same field appears in a tooltip attribute and an HTML email, those are separate usage points needing records. Sites sharing a component can be grouped when proven to pass through the exact same mechanism and context.

## 8. Assigning responsibilities in multi-layered architectures

### 8.1. API and data-model team

This team owns defining field types, keeping contracts clear, using right serializers for response formats, and checking action authorization. An API returning `title` as plain text should not occasionally return HTML just because one consumer wants formatting.

The API team must also clarify data provenance. Data from internal databases is not inherently more trustworthy than newly received data if the original source could be user-controlled.

### 8.2. UI and template team

UI teams know the final position of values. They must select text nodes, ordinary attributes, URL APIs, or controlled HTML paths matching the actual context.

APIs bypassing default escaping must be restricted, clearly named, and justified. Never put a raw HTML output path into a general-purpose component merely expecting callers to promise data is safe.

### 8.3. Platform team

Platform teams can provide standard mechanisms, default escape configurations, and context-based usage guides. Code-analysis tools can help spot risky sites like raw HTML outputs or string concatenation into handlers.

The presence of a shared library does not prove every consumer uses it. Responsibility and evidence remain bound to each boundary in scope.

### 8.4. Reporting, notification, and operations teams

These teams own output paths often sitting outside main pages: HTML emails, log viewers, reports, previews, and admin dashboards. When consuming the same field, they must honor the same data contract while choosing mechanisms fitting their own output contexts.

A module cannot be declared safe just because the main UI team fixed the detail page. Independent consumers need independent evidence or explicitly scoped shared evidence.

## 9. Common errors from placing encoding in the wrong spot

### 9.1. Encoding on request ingestion and storing in database

This binds data to a single representation without knowing if it fits all consumers. It frequently causes double encoding, visible entities in other clients, or demands for manual decoding.

Input validation still happens upon receipt. However, never use HTML escaping as a universal storage rule for all text fields.

### 9.2. Encoding twice

The string `A & B` can become `A &amp; B`, and next time become `A &amp;amp; B` when the same representation passes through HTML escaping again.

Do not fix by decoding everything before rendering. Define contracts at each layer, keep accurate values in shared models, and remove misplaced encoding steps.

### 9.3. Proper encoding for the wrong context

HTML text encoding does not replace JavaScript string escaping. URL component encoding does not replace HTML attribute encoding. A sanitized HTML fragment is not a string permitted to embed in code.

The selection criterion is not "this function has escape in its name," but "do the next parser and insertion site match this mechanism's contract?"

### 9.4. Adding middleware that escapes entire responses

A response can contain valid HTML structure, JSON data, other resources, or multiple contexts. Middleware altering characters across an entire response usually lacks knowledge of what is data versus application structure.

Controls belong where data enters structure. Whole-response replacement cannot substitute for contextual accountability of templates and clients.

### 9.5. Handling only "external" data

User-entered data can travel through queues, caches, databases, search engines, or exports and come back. Intermediate storage does not change trust levels.

Even admin-created data needs proper output context. Permission to create data does not equate to permission to inject arbitrary code into every reader's browser.

### 9.6. Using CSP or input validation to skip boundaries

Supplementary controls can reduce exploitability or bound inputs, yet they do not replace maintaining accurate boundaries between data and structure. If a freeform text field renders as HTML, the model remains broken even if a test payload is blocked by browser policy.

## 10. Acceptance criteria and design testing

This section describes evidence needed when implementing requirements; it does not claim a system has been tested merely because these cases exist in documentation.

### 10.1. Test along real data paths

For course names, acceptance cases must run from creation or update sources, through storage and APIs, to each consumer in scope. Unit-testing an escape function alone does not prove real pages call the right function at the right spot.

A test dataset should include syntax characters, Unicode characters, quotes, entity-like strings, and markup-like strings. Never use a single `script`-tag string to represent all bugs.

### 10.2. Illustrative test matrix

| Boundary | Data or action | What to observe |
| --- | --- | --- |
| HTML text | Name with `<`, `>`, `&`, and quotes | Displays business value, creates no data-controlled structure |
| Text attribute | String with quotes and syntax characters | Attribute value preserves exact content; spawns no extra attributes |
| Internal URL | ID with characters needing contract handling | URL built properly by component and resolved to exact ID by server |
| User-supplied URL | Out-of-policy scheme or destination | Produces no active link violating policy |
| JSON to DOM | JSON with HTML-like field | JSON read as data; field rendered per text contract |
| Multiple consumers | Same name appears on web and API | No consumer receives another consumer's escaped copy as business value |
| Repeated save and read | Value containing `&amp;` as genuine user-entered content | Produces no out-of-contract encode/decode chains |
| Intentional HTML | Fragment containing permitted and prohibited structures | Output matches sanitizer policy at designated render point |
| Processing failure | Output mechanism fails in test environment | Never falls back to raw output |
| Post-encode transformation | Keyword highlighting, previewing, or format conversion | Never feeds unprotected data into a new parse |

When using DOM APIs for text, inspect displayed text and expected DOM structure. When servers generate HTML, inspect both response and post-browser-parse DOM. Looking only at response strings can miss client-side processing steps.

### 10.3. Verifying preservation of data meaning

Security requirements must also avoid corrupting valid content. If a user truly names something `A &amp; B`, that string can be valid business text and must display per contract, not automatically be treated as a decode directive.

Regression cases must confirm:

- No loss of valid characters or content changes outside functional rules.
- No entities arising from unintended repeated encoding.
- No feeding HTML-escaped data to consumers expecting original text.
- No adding decode steps to compensate for unclear data contracts.

### 10.4. Insufficient evidence

"Used an encoding library" does not prove the context fits. "No popup appeared" does not prove no unintended HTML structure exists. "API returned valid JSON" does not prove the client avoided `innerHTML`.

Good evidence connects source, consumer, context, mechanism, version, and outcome. When one link in the chain changes, developers know which tests need updating.

## 11. Managing changes and pre-encoded legacy data

### 11.1. Planned contract transitions

If legacy systems stored pre-HTML-escaped text, never apply bulk decoding merely upon seeing `&lt;`. Users might have genuinely typed that sequence; different data sources may have been processed differently.

Determine provenance, creation paths, and historical contracts before migrating. Data versioning or evidence-backed per-record-group migration may be needed. Any post-migration value must still traverse current output boundaries.

### 11.2. Caches must match the contract of cached artifacts

Caching business values and caching rendered HTML are two different artifacts. If caching HTML, keys and invalidation mechanisms must reflect factors affecting safety outcomes, such as templates or render policy versions matching the architecture.

Never take one screen's HTML fragment as shared data for a text API. When changing protection mechanisms, account for old renders still served by caches or snapshots.

### 11.3. New consumers create new obligations

Adding tooltips, dashboards, or reports is not merely a UI change. If they consume existing data in a new context, they introduce new boundaries that must be identified.

A suitable definition of done for changes can be: every new consumer has a context contract and acceptance evidence, without altering shared values solely to serve that consumer.

## 12. Complete requirement template

```text
ID: SEC-OUTPUT-BOUNDARY-COURSE-TITLE

Objective:
Course names must remain data at every output site while preserving
legitimate user content under the business contract.

Scope:
course.title on detail pages, lists, admin dashboards,
JSON APIs, and HTML reports currently in the consumer inventory.

Data contract:
title is plain text. Business and API layers do not replace this value
with a shared HTML-escaped copy.

Boundary controls:
- HTML text: use appropriate template escaping or text nodes.
- Text attributes: fixed names and attribute-context handling.
- JSON: use standard serializer for JSON documents.
- Client reading JSON: apply downstream controls at DOM insertion points.

Constraints:
Never pass title into handlers, code, attribute names, or raw HTML.
Never decode encoding output and re-parse it as HTML.
Never emit raw data when output-processing mechanisms fail.

Evidence:
Test from data creation paths to each consumer, checking both content
preservation and absence of out-of-contract structure. Record component
versions, contexts, and protection mechanisms used.

Accountability:
API team maintains data contract; each consumer team owns its own
output context; platform team provides standard mechanisms.

Change management:
New consumers or context changes must update the boundary inventory
and acceptance evidence within the same feature change.
```

The principle of encoding at the output boundary keeps security requirements anchored right where risk actually occurs: where data enters a specific language or interpreter. Designs that keep business values clear, minimize nested contexts, and assign accountability to the consumer knowing the output location are easier to implement, verify, and maintain than a blanket promise that data was "made safe" upfront.
