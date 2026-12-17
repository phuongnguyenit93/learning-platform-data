# Do Not Modify Content After Sanitization in Ways That Compromise Safety

## Objectives

An HTML sanitizer parses untrusted markup and removes or normalizes anything outside the permitted policy. Its output can only be trusted within the bounds of the defined policy, sanitizer version, and usage context. If the application continues modifying the string afterward, operations such as concatenating markup, regex replacement, entity decoding, rewriting URLs, or re-serializing through another parser can introduce new structures that the sanitizer never checked.

A common mistake is sanitizing input content, then adding attributes, assembling templates, transforming HTML, or running plugins to "polish" the UI before rendering it directly. The final transformation step can reintroduce event handlers, disallowed URLs, dangerous tags, or syntax outside the allowlist. Therefore, processing order and trust boundaries must be explicitly designed.

The core principle is to perform business transformations first, sanitize last according to the destination's policy, and then pass the result to the appropriate HTML fragment sink. If content must be modified after sanitization, use structured operations, re-evaluate invariants, and re-sanitize the final result before rendering.

After this lesson, learners will be able to:

1. Explain why sanitizer output is only safe within a defined policy and context.
2. Identify transformations that can invalidate guarantees after sanitization.
3. Order parse, transform, sanitize, serialize, and render steps properly in a pipeline.
4. Modify content through a DOM or rich-text model instead of arbitrary HTML string manipulation.
5. Handle URLs, attributes, classes, styles, and content added after sanitization under separate policies.
6. Manage originals, sanitized versions, policy versions, and caches.
7. Test the entire transformation chain using real parsers and browsers.

## 1. What Does a Sanitizer Guarantee and Not Guarantee?

### 1.1. Output Is Controlled Only Under a Specific Policy

An HTML sanitizer typically parses markup, applies an allowlist or equivalent policy, strips or repairs disallowed nodes and attributes, and returns an HTML fragment. The policy may specify:

- Which tags are kept.
- Which attributes are allowed per tag.
- Which URL schemes and formats are accepted.
- How class, id, style, and data attributes are handled.
- Whether SVG, MathML, custom elements, or namespaces are allowed.
- How comments, templates, nested content, and malformed markup are handled.

The output is controlled under that policy. If a policy allows paragraphs, lists, and HTTPS links, the output cannot automatically be assumed safe when placed into a page with different requirements, or when moved into CSS, JavaScript, URLs, XML, or shell commands.

### 1.2. Sanitization Is Not a Permanent Trust State

Sanitization is a step in a pipeline. It does not attach a permanent stamp of approval to an HTML string allowing any downstream component to alter it freely.

For example, sanitized output may qualify as an HTML fragment under policy A. If another module appends an attribute, inserts a new node, or changes a URL, the new content is not guaranteed to comply with policy A. Similarly, if the HTML passes through another parser, serializer, template engine, or library, its representation and DOM tree can change.

Therefore, treat sanitizer output as a scoped artifact:

- Which sanitizer and configuration produced it?
- Under which policy version?
- For which content type?
- In which sink is it rendered?
- Which steps occurred after sanitization?

If you cannot answer those questions, the string should not enter a raw HTML sink.

### 1.3. Distinguish the Four Controls

| Control | Role | Example |
|---|---|---|
| Validation | Confirm data satisfies schema and business rules | Check length, status, ownership |
| Canonicalization | Bring values to canonical form per data type rules | Parse URL, normalize identifier per contract |
| Sanitization | Restrict allowed markup within an HTML policy | Strip tags, attributes, or URLs outside allowlist |
| Output encoding | Keep data as data in the target context | HTML text encoding, attribute encoding, JSON serialization |

Do not use output encoding to replace a sanitizer when the product needs rich HTML. Do not use a sanitizer to replace validation or authorization. Do not use a single sanitized result across every context.

## 2. Why Can Post-Sanitization Modifications Break Safety?

### 2.1. Adding Markup via String Concatenation

Suppose an application sanitizes user content and wraps it in a template using string concatenation. If the template or appended value is uncontrolled, the final result may contain structures the sanitizer never saw.

Risky pattern:

~~~javascript
const cleaned = sanitize(userHtml, policy);
const finalHtml = "<section>" + cleaned + userSuppliedSuffix + "</section>";
renderRawHtml(finalHtml);
~~~

The sanitizer only inspected userHtml. It did not inspect userSuppliedSuffix or the assembled document. Even when additions come from application code, concatenation bugs or configuration data can alter the structure.

If a fixed wrapper is needed, construct it using a trusted template or DOM APIs. If the wrapper contains dynamic data, place the data into text nodes or appropriate attributes. If the final operation constructs a new HTML fragment, inspect and sanitize the final fragment per policy before rendering.

### 2.2. String Replacement via Regex or Replace

A replacement operation can introduce structural characters, new attributes, or different URLs. For example, a module might replace placeholders, rewrite domains, add classes, or convert tags after the sanitizer runs.

Risky pattern:

~~~javascript
const cleaned = sanitize(userHtml, policy);
const finalHtml = cleaned.replaceAll("OLD_HOST", configuredHost);
renderRawHtml(finalHtml);
~~~

String replacement does not understand HTML structure. It can inadvertently alter text, attributes, URLs, or syntax fragments. The output may no longer satisfy the original allowlist.

Do not patch markup with regex to "fix" sanitizer output. If a URL or class needs replacement, parse into a structured representation, select the exact node and attribute, validate the new value, and apply the final policy.

### 2.3. Decoding Entities or URLs After Sanitization

Decoding HTML entities after sanitization can turn a data representation back into characters with syntactic significance. URL decoding can also reveal schemes, delimiters, or path components that the policy had not evaluated in decoded form.

Do not invoke an HTML entity decoder or URL decoder on an entire sanitized HTML fragment to fix display issues. If a field requires decoding per contract, parse and process that field before sanitization, or re-parse the structure, validate the decoded value, and sanitize the final output.

### 2.4. Adding Attributes or Changing Tags After Sanitization

A UI decoration step might add class, target, rel, style, or other attributes. Some attributes carry special semantics, such as event handlers, URLs, form behaviors, styles, or nested HTML content.

Do not let plugins or components freely add attributes to sanitized HTML without an allowlist. If rel needs to be added to links opening in a new tab, apply it only to identified link nodes, use a fixed application-chosen value, and re-verify the output. Do not copy attributes from an untrusted source onto sanitized nodes.

### 2.5. Parsing, Serializing, or Converting Through Another Parser

HTML parsers can recover malformed markup and produce a DOM different from how an earlier processor interpreted the string. Passing HTML through a DOM, XML parser, Markdown renderer, email renderer, or formatting library can change the node tree and representation.

Parser discrepancies can create mutation XSS (mXSS): content that appears clean at one step becomes a different structure after another parser processes or re-serializes it.

Do not assume a round-trip through a parser/serializer is neutral. If content passes through a new parser or renderer, inspect the final DOM tree and apply the appropriate sanitizer after the transformation step.

## 3. Operations to Watch Out for After Sanitization

| Operation | Why It Is Risky | Handling |
|---|---|---|
| Appending HTML or wrappers | Can introduce unchecked tags/attributes | Use fixed templates or DOM APIs; sanitize final fragment if creating markup |
| Regex/replace on HTML | Unaware of structure and can corrupt syntax | Parse DOM and manipulate specific nodes/attributes |
| HTML entity decoding | Can reconstruct markup characters | Decode specific data fields before sanitizer per contract; never decode entire fragment |
| URL decoding or rewriting | Can alter scheme, host, path, or delimiters | Parse URL, validate after transformation, and re-sanitize |
| Adding classes or attributes | Can introduce off-policy selectors or behaviors | Allowlist per tag and use fixed values |
| Inserting styles or CSS | CSS has its own parser and resource-loading capability | Use design tokens or a separate CSS policy |
| Inserting scripts/event handlers | Turns data into executable code | Disallow; use trusted application callbacks |
| Markdown rendering after sanitize | Renderer may emit additional HTML | Render Markdown first, sanitize HTML last |
| Minifying/formatting HTML | Can change tokens or parser recovery behavior | Use compatible tools, test, and sanitize/validate output |
| Template or email conversion | Target context and parser differ | Build dedicated representation and apply per-sink policy |
| Client-side hydration or plugins | Can mutate DOM after server step | Control modules and test final DOM |
| Truncating or slicing strings | Can cut mid-tag, mid-entity, or mid-attribute | Bound before parsing; truncate text nodes by length then serialize |
| Re-serializing DOM | Can alter representation and expose parser differences | Test round-trips; sanitize after conversion if untrusted HTML remains |

Not every operation is always dangerous. For example, adding a text node via textContent does not turn a string into markup. However, operations, APIs, and contexts must be accurately classified. Never use a vague claim like "just adding a tiny bit of HTML" to bypass verification.

## 4. Designing the Pipeline So Sanitization Is the Final Markup Step

### 4.1. Recommended Order

An easily controlled pipeline:

    Receive untrusted data
              |
              v
    Verify permissions and content type
              |
              v
    Parse according to source format
              |
              v
    Validate schema and limits
              |
              v
    Normalize/business transformations
              |
              v
    Generate markup from model or trusted template
              |
              v
    Sanitize entire final HTML per sink policy
              |
              v
    Pass into allowed HTML fragment sink
              |
              v
    Do not modify HTML string arbitrarily afterward

Steps before the sanitizer can alter content because the sanitizer will inspect the final result. Steps after the sanitizer should be restricted to handing off to the appropriate sink and controlled structural operations.

### 4.2. Perform All Business Transformations First

For example, if old URLs need to be replaced with new URLs, perform the change on structured data before rendering HTML:

1. Parse content into a rich-text model or structured DOM.
2. Identify the exact link node by ID or node type.
3. Parse the new URL and verify scheme/host against policy.
4. Assign the verified URL to the corresponding field.
5. Render the model to HTML.
6. Sanitize the final HTML per page policy.
7. Render the output without further concatenation or decoding.

This ensures the sanitizer inspects all final markup and values.

### 4.3. If Post-Sanitization Modification Is Unavoidable

Sometimes an application must modify the DOM after sanitization, such as attaching a fixed label or adding system-generated content. In that case:

- Use only structured DOM APIs.
- Use textContent for text content.
- Use fixed properties or attributes and allowlists for data.
- Never use innerHTML, outerHTML, insertAdjacentHTML, or document.write with untrusted data.
- Never add event handlers, styles, unverified URLs, or raw fragments.
- Serialize the result if it needs to be stored or forwarded.
- Re-sanitize the final fragment per policy before using it as HTML.

A safe DOM operation at one point does not prove the entire tree remains safe. In particular, if the DOM is serialized and re-parsed, test the target parser and re-sanitize the final result.

## 5. Handling Data Added After Sanitization

### 5.1. New Text

If a notification, label, or username must be added to a sanitized fragment, create a text node:

~~~javascript
const label = document.createElement("span");
label.textContent = userLabel;
container.appendChild(label);
~~~

textContent keeps data as text. Do not build an HTML string by concatenating the label onto the fragment.

If the result is serialized into a string and stored, re-check the entire fragment against the policy before rendering it the next time.

### 5.2. New or Updated URLs

URLs must be handled separately. A URL inside sanitized content might be altered by another module, a redirect service, or a link shortener.

Workflow:

1. Parse the URL using a standard library.
2. Determine relative vs. absolute URL per contract.
3. Allowlist schemes.
4. Validate hostname, port, or origin if the feature restricts destinations.
5. Validate redirects or resolved URLs if the system performs redirection.
6. Assign via DOM property or structured API.
7. Re-sanitize the final HTML if the result is serialized back into markup.

Do not merely HTML-escape URLs. Encoding protects HTML syntax; it does not validate navigation destinations.

### 5.3. Classes, IDs, and Data Attributes

Classes and IDs can affect CSS selectors, page scripts, or component logic. If the application adds classes after sanitization, use a fixed per-feature class list. Do not let user data set arbitrary classes that can affect elements outside the content region.

Data attributes can be read by application JavaScript and used as commands or configuration. Do not let users add arbitrary data attributes if client code automatically interprets them as behaviors. Add only defined names and values.

### 5.4. Styles and CSS

Do not add style attributes or style tags after sanitization unless there is an independent CSS policy. CSS can alter the UI, hide content, or load resources. If emphasis or layout is needed, use application-managed classes/design tokens. If a feature truly needs user-controlled CSS, parse and sanitize CSS separately, restrict properties/values, and test resource loading.

## 6. Do Not Confuse Sanitized HTML with Universally Trusted HTML

### 6.1. Context Scope

Sanitizer output is produced for use as an HTML fragment under a specific policy. Do not pass it into:

- JavaScript strings or inline scripts.
- CSS declarations or stylesheets.
- URLs or URL attributes.
- XML documents.
- Shell commands or queries.
- Unstructured logs.
- HTML attribute values.

If a consumer only needs text, extract text and display it using textContent or appropriate output encoding. If a consumer needs JSON, serialize the data object with a JSON serializer. If HTML email is needed, apply a dedicated policy and test for email clients.

### 6.2. Trusted Types and Internal Data Types

Some applications use Trusted Types to restrict arbitrary strings from entering dangerous DOM sinks. This is a useful defense layer when supported by the browser and framework.

Good design can use wrappers or internal types to distinguish:

- RawHtml: untrusted source data.
- SanitizedHtml: sanitizer output under a specific policy version.
- PlainText: parsed text, not markup.
- UrlValue: URL parsed and verified per policy.

Only the sanitizer module should be allowed to construct SanitizedHtml values. Do not expose a generic function allowing any component to cast a string to trusted. When content or policy changes, generate a new artifact instead of preserving an old trust label.

Trusted Types does not sanitize content itself. It only helps control who can produce values permitted into protected sinks.

## 7. Storing Original and Sanitized Versions

### 7.1. Maintain Explicit State

A rich-content system may need to keep the source so users can edit it again. If original source HTML is retained, it must be treated as untrusted data and never rendered directly.

They can be managed separately:

| Data | Purpose | Rules |
|---|---|---|
| Source content | Enable editing, auditing, or reprocessing | Restricted access; never render raw |
| Sanitized artifact | Used for display per applied policy | Attach policy ID/version and sink profile |
| Plain-text extraction | Search, previews, or notifications | Encode per context when displaying |
| Metadata | Owner, tenant, status, timestamps | Validate and authorize as business data |

Do not overwrite the source with the sanitized artifact if the product needs full editing capability, unless that is an intentional data decision. Conversely, never fall back to rendering the source if the sanitized artifact is missing or corrupted.

### 7.2. Attach Policy Versioning

A sanitized artifact should be linked to:

- Policy ID.
- Sanitizer version.
- Relevant parser or environment version if needed.
- Processing timestamp.
- Content type and sink profile.
- Source version or hash to verify whether the artifact still corresponds to the source.

If the policy changes, the artifact may need to be regenerated. Do not assume an old sanitized version automatically satisfies a new policy or new browser.

### 7.3. Caching and Invalidation

Cache keys must account for content, policy version, sink type, and options affecting output. If caching only by content ID, an artifact produced under a broader policy could be served where a narrower policy is required.

When source or policy changes:

1. Invalidate old artifacts.
2. Generate a new artifact from verified source or model.
3. Sanitize under the current policy.
4. Verify the result and update the cache atomically.
5. Never serve an old artifact if policy compliance cannot be verified.

Do not let a CDN or cache share HTML across tenants or audiences with different access permissions.

## 8. Parser Differences, Mutation XSS, and Round-Trips

### 8.1. The Same String Can Yield Different DOMs

HTML parsers have error recovery mechanisms for malformed markup. Browsers, DOM implementations, server-side parsers, and sanitizer libraries can differ in how they handle certain constructs. If an application sanitizes with parser A but renders with parser B, compatibility must be tested.

Mutation XSS can occur when content changes structure after parsing or re-serializing and creates a new interpretation. Therefore, never inspect sanitizer string output merely using regex or keyword searches.

### 8.2. Verify Against the Target Parser

For critical content:

1. Sanitize per policy.
2. Pass the result through a parser or environment equivalent to the actual sink.
3. Inspect the parsed DOM tree.
4. Re-serialize if the application performs that step.
5. Re-parse and verify invariants again.
6. Confirm no tags, attributes, URLs, or namespaces outside the allowlist appear.
7. Run tests on supported browsers and webviews.

Byte-for-byte checks are unnecessary when the goal is DOM structure; serialization can alter whitespace or attribute ordering. Verify semantics and invariants of the node tree.

### 8.3. Sanitizers Are Not Necessarily Idempotent

Do not assume calling a sanitizer twice always yields the same output or is always safer. Different configurations, parsers, and versions can produce different outputs. Repeated sanitization is not a substitute for proper pipeline design.

Designate a single sanitizer step with an owner, policy, and version. When subsequent transformations occur, create a new artifact and run the final policy. Use regression tests to catch behavior changes when upgrading libraries.

## 9. Example: Updating Links After Content Has Been Sanitized

Suppose an article contains multiple links. The application wants to add a rel attribute to links opening in a new tab and change one link's URL based on a new configuration.

### 9.1. Error-Prone Approach

~~~javascript
const cleaned = sanitize(userHtml, articlePolicy);
const updated = cleaned
  .replaceAll('target="_blank"', 'target="_blank" rel="noopener noreferrer"')
  .replaceAll("old.example", configuredHost);

renderRawHtml(updated);
~~~

This mutates strings without understanding structure. It can unintentionally alter text content, attributes, or URL segments. The new value is not validated against the URL policy and the output does not pass through the sanitizer after transformation.

### 9.2. Structured Workflow

Better design:

1. Parse content into a rich-text model or DOM using the chosen parser.
2. Identify link nodes structurally.
3. Parse the new URL and verify scheme, host, and destination against policy.
4. Set only needed attributes via structured APIs; the rel value is an application-chosen constant.
5. Render the model or serialize the DOM.
6. Sanitize the entire final HTML using articlePolicy.
7. Pass the final artifact into the proper HTML fragment sink.
8. Do not concatenate or decode HTML afterward.

If the application does not need to persist the modified HTML, it can keep edits in the model and generate the sanitized artifact at render time. If persistence is needed, store source/model and versioned artifacts separately.

## 10. Example: Adding a System Badge to Content

A page displays a user-submitted article and wants to add a "Verified" badge beside the title.

There is no need to modify the sanitized HTML string. Build a separate UI element:

~~~javascript
const badge = document.createElement("span");
badge.className = "verified-label";
badge.textContent = "Verified";

header.appendChild(badge);
~~~

The badge is application-controlled content added via DOM APIs. If the badge includes dynamic data like a reviewer's name, assign it via textContent. Never use innerHTML to insert the badge.

If the entire UI is later serialized into an HTML fragment to be stored or sent to another consumer, evaluate the policy of the final representation and re-sanitize if it still contains untrusted HTML.

## 11. Handling Conversions to Other Formats

### 11.1. HTML Email

Email clients have their own parsers, CSS support, and resource policies. Do not pass web-sanitized artifacts verbatim to email and assume suitability. Generate the email representation from the rich-text model or verified source, apply a narrower email policy, strip unsupported elements, and test on supported clients.

### 11.2. Markdown and Plain Text

If converting HTML to Markdown or plain text, use a structure-aware parser/converter instead of regex. When Markdown is rendered back into HTML, sanitize the final HTML because renderers may emit custom markup and extensions.

Plain-text extraction should produce plain text data, then encode for the display context. Do not run HTML decoding across the whole string to try to extract text.

### 11.3. PDF, Exports, and Reports

PDF renderers may use HTML/CSS or a dedicated engine. Content sanitized for browsers is not automatically safe in that engine. Restrict resource loading, URLs, fonts, and referenced files; apply dedicated templates and access controls; test output in an isolated environment.

### 11.4. APIs Returning HTML Fragments

If an API returns HTML fragments, declare the appropriate media type per contract and specify the policy/sink profile. Clients should not receive a fragment and then concatenate strings or attach event handlers. If the client needs changes, use components or data models rather than arbitrarily editing markup.

## 12. Testing and Acceptance Criteria

Tests must cover input content, transformation steps, the final artifact, and the actual sink.

### 12.1. Testing Each Pipeline Stage

| Stage | What to Verify |
|---|---|
| Source | Origin, size, schema, and permissions |
| Parse/model | Structural tree stays within limits; parser is explicitly configured |
| Transform | Changes affect only expected nodes/fields |
| Sanitization | Tags, attributes, URLs, and namespaces comply with policy |
| Post-process | No uncontrolled string concatenation, decoding, or raw insertion |
| Serialize | Output generated using appropriate serializer/parser |
| Sink | Correct context; no HTML fragments inside JS, CSS, URLs, or attributes |
| Browser | Final DOM and network requests satisfy invariants |
| Cache | Artifact matches policy version and audience |

### 12.2. Invariants to Verify

Post-sanitization invariants can be defined:

- Only tags in the allowlist exist.
- Only attributes permitted per tag exist.
- No event handler attributes exist.
- URLs use permitted schemes and destinations.
- No off-policy style, srcdoc, namespace, or custom elements exist.
- No nodes or attributes outside the schema were added by post-processing.
- Text content is preserved accurately without unintended double-encoding or decoding.
- Artifacts are rendered in the right sink and for the right audience.

Check invariants on the DOM after the target parser, not just on the raw string.

### 12.3. Regression Test Suite

Create tests for:

- Content with markup valid under the policy.
- Content with forbidden tags and attributes.
- URLs added or changed after sanitization.
- Entity decoding and percent decoding in contracted fields.
- Concatenating wrappers, adding classes, and adding labels.
- Conversions for Markdown, email, PDF, and exports.
- Multiple parse/serialize passes across different parsers.
- Content cached by policy version.
- Content across different tenants and access permissions.
- Upgrades to sanitizers, parsers, frameworks, or browser support.

Every discovered flaw must have a regression test in the real pipeline, not just a unit test on the sanitizer function.

### 12.4. Acceptance Criteria

A pipeline can be considered well-controlled when:

- All business transformations are identified and completed before the final sanitizer step.
- Any post-sanitizer operations have a clear contract and do not emit uncontrolled markup.
- If changes affect structure or sensitive values, the final artifact is re-sanitized.
- No raw HTML path bypasses the sanitizer.
- Artifacts carry a policy version and sink profile.
- All render and conversion points are inventoried.
- The final DOM complies with tag, attribute, and URL allowlists.
- Cache does not serve artifacts under the wrong policy or wrong tenant.
- Regression tests cover parsers, browsers, and conversion pipelines.

## 13. Common Pitfalls

- **Sanitizing then appending HTML:** the newly added portion has not been checked against the policy.
- **Using replace or regex on markup:** can alter structure and values unexpectedly.
- **Decoding entities after sanitizing:** can reconstruct structural characters.
- **Rewriting URLs via string manipulation:** fails to verify scheme, host, or final destination.
- **Adding arbitrary attributes:** can introduce event handlers, URLs, or off-allowlist behavior.
- **Adding styles after sanitizing:** CSS has its own parser and policy.
- **Rendering sanitized HTML in every context:** safety applies only to a specific HTML fragment policy.
- **Assuming DOM APIs alone suffice:** structured APIs still require controlled node names, attributes, and values.
- **Serializing through another parser without testing:** can introduce parser differentials or mXSS.
- **Assuming sanitizers are idempotent:** output can vary by config, parser, and version.
- **Serving old artifacts after policy changes:** caches may retain markup that is no longer compliant.
- **Trusting the database as a safe source:** stored data may still require re-sanitization.
- **Testing only the sanitizer's returned string:** does not prove the final DOM is safe.
- **Overlooking email, PDF, preview, and admin views:** each consumer has a different parser and sink.
- **Letting plugins mutate the DOM freely:** plugins can inject nodes or attributes after controls.
- **Having no policy owner:** nobody is accountable when allowlists or libraries change.

## 14. Review Checklist

Before rendering or distributing sanitized HTML content, confirm:

- [ ] Source, content type, audience, and target sink are identified.
- [ ] Validation, authorization, and business transformations are completed before the final sanitizer step.
- [ ] The sanitizer is configured with a specific policy and the version is recorded.
- [ ] No string concatenation or regex is used to modify HTML after sanitization.
- [ ] The entire fragment is not HTML-decoded or URL-decoded after sanitization.
- [ ] URLs are parsed and verified after every rewrite operation.
- [ ] Tags, attributes, classes, IDs, styles, and namespaces are controlled per policy.
- [ ] Supplemental content uses textContent or structured DOM APIs.
- [ ] If DOM or markup changes after sanitization, the final result is evaluated and re-sanitized.
- [ ] HTML fragments are not used as JavaScript, CSS, URL, XML, or shell input.
- [ ] Templates, Markdown renderers, email converters, and PDF engines have separate pipelines.
- [ ] Raw source is never rendered directly.
- [ ] Stored artifacts record policy ID/version, sink profile, and valid status.
- [ ] Cache keys and invalidation account for content version, policy version, and audience.
- [ ] The final DOM is verified using a compatible parser/browser.
- [ ] Regression tests cover mutation, decoding, rewriting, parser round-trips, and post-processing.
- [ ] Plugins and client-side hydration cannot inject uncontrolled markup.
- [ ] Logs record only necessary metadata, without unnecessarily logging sensitive payloads.

Sanitizer output retains its security meaning only when the content is not transformed outside the verified policy. Perform parsing, validation, and all business transformations first; sanitize all final markup under the sink's policy; and render through the proper HTML fragment sink without arbitrary concatenation, decoding, or string manipulation. When changes after sanitization are unavoidable, use structured APIs, re-verify invariants, and re-sanitize the final artifact before distribution.
