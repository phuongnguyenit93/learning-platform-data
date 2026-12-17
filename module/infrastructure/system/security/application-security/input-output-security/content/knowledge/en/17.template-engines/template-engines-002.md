# Difference between rendering text and rendering trusted HTML

Template engines often provide multiple ways to insert data into an interface. Rendering text treats a value as textual content; rendering trusted HTML allows the browser to parse a string into markup and create HTML nodes. These two operations differ in purpose and risk level. If untrusted data enters a privileged HTML rendering path, the content can create elements, attributes, or behaviors unintended by the application, leading to HTML injection and cross-site scripting (XSS).

The core rule is to render text by default. Only render HTML when the product genuinely needs structured content, and when it does, there must be a clear pipeline for producing trusted HTML using application-controlled content or a dedicated HTML sanitizer with an allowlist policy. A flag such as safe, raw, or trusted usually only disables auto-escaping or marks a value as already trusted; the flag itself does not sanitize content.

This lesson explains the difference between text and trusted HTML, how template engines and the DOM handle both types of data, how to design trust boundaries, common mistakes, and how to test results after the browser parses markup.

## 1. Rendering text and rendering HTML do two different things

Suppose a user enters the following content:

~~~text
Hello <strong>everyone</strong>
~~~

If the application renders text, the browser must display the literal string, including angle brackets and tag names. No strong element is created from the data.

If the application renders HTML, the browser parses the string and creates a strong element. The text inside the element is displayed in bold. The second approach is useful for user-authored rich text, but it opens the possibility for data to create markup and attributes.

| Behavior | Rendering text | Rendering trusted HTML |
|---|---|---|
| How the browser interprets the value | Text content | HTML syntax is parsed |
| Tags inside the data | Displayed as characters | Can create elements |
| Attributes inside the data | Displayed as characters | Can create attributes |
| XSS risk | Lower when using the proper text sink | Higher; requires source control and sanitizer |
| Example DOM API | textContent | innerHTML |
| Appropriate use cases | Names, titles, plain-text comments | Controlled rich text content |

Example using DOM APIs:

~~~javascript
const message = 'Hello <strong>everyone</strong>';

document.querySelector("#plain").textContent = message;
document.querySelector("#rich").innerHTML = message;
~~~

The element with id plain displays the literal tag characters. The rich element creates a strong node. This difference does not depend on whether the user had benign or malicious intent; it stems from the sink the application chooses.

Do not use innerHTML just to preserve quotes, less-than signs, or display formatting. If line breaks, emphasis, or lists are needed, use text and application-created component/template structures. Trusted HTML is only necessary when the content itself must contain markup.

## 2. Template engine auto-escaping

Many template engines support auto-escaping so that ordinary interpolation values are encoded before being placed into HTML. When used in the right mode, a template can render untrusted data as text without allowing that data to create tags or attributes.

High-level example:

~~~html
<p class="comment">{{ comment }}</p>
~~~

If auto-escaping is enabled for the HTML template, a comment containing a less-than sign is represented as an appropriate character reference. After the browser parses it, the user sees the original content as text.

However, the following conditions must be verified:

- Is auto-escaping enabled for the specific template and file extension?
- Does the template use raw/safe/triple-brace helpers to disable escaping?
- Is the value placed in an HTML text, attribute, URL, JavaScript, or CSS context?
- Do any macros, partials, components, or wrappers change the value's type?
- Does the framework distinguish ordinary strings from SafeString/Markup types?
- Is the value concatenated with an already-trusted HTML snippet before rendering?

Auto-escaping usually relies on the HTML contexts that the template engine supports. Do not assume this mechanism understands every nested context. HTML escaping does not automatically replace JavaScript encoding, CSS encoding, URL validation, or scheme checks.

### Common syntaxes

The following examples illustrate common conventions; always verify the actual framework version and configuration:

| Technology | Normal text rendering | Ways raw HTML may be inserted |
|---|---|---|
| Jinja | Interpolation such as {{ value }} when autoescape is on | safe filter |
| Django templates | Variable output is autoescaped by default | safe filter or marking SafeString in code |
| Handlebars | {{value}} escapes HTML | Triple braces {{{value}}} do not escape |
| React JSX | {value} in text nodes is escaped | dangerouslySetInnerHTML |
| Vue | Interpolation {{ value }} renders as text | v-html |
| Angular | Interpolation is handled safely by context | Certain HTML bindings with sanitizer and SafeHtml API |

API names and behaviors may vary by version. Do not infer that a value has been checked simply because it carries a SafeString, SafeHtml, or trusted-named type. You must know who created that value, under which policy, and which sinks are allowed to consume it.

## 3. Safe, raw, and trusted do not mean sanitized

Some template engines allow marking a string as safe or disabling escaping. For example, the safe filter in Jinja, safe in Django, triple braces in Handlebars, or dangerouslySetInnerHTML in React all alter how data enters the DOM.

Those mechanisms usually mean: "the application takes responsibility that this string is already safe for an HTML sink." They do not mean: "the framework has automatically removed all dangerous content."

Example:

~~~html
<div>{{ userContent }}</div>
<div>{{ userContent | safe }}</div>
~~~

The first line normally renders text when autoescape is enabled. The second line tells the template to trust that userContent is safe HTML. If the value comes directly from a request, a legacy database, or an external service without an appropriate sanitizer, marking it safe can turn untrusted data into active markup.

Avoid these anti-patterns:

- Calling safe/raw on all content to fix entity display bugs.
- Marking a string as trusted just because it passed input validation.
- Using regex to strip a few tags and then passing the remainder to trusted HTML.
- Trusting database data just because it has been stored for a long time.
- Concatenating trusted HTML with an untrusted string while keeping the trusted label.
- Reusing sanitized HTML in another context or under another policy without rechecking.

Validation checks whether data satisfies the business contract. Sanitization processes HTML structure against an allowlist. Output encoding keeps data as text when emitting into a context. Trusted HTML is a trust decision for a specific HTML sink; it requires a clear origin and pipeline.

## 4. Designing the origin of trusted HTML

Before allowing trusted HTML to be rendered, you must determine the exact source and creation path of that content. Sources can be divided into three groups:

| Content source | Examples | Handling |
|---|---|---|
| Fixed markup written by the application | Templates, components, or static HTML snippets in source code | Review like code; do not mix untrusted data into strings |
| User-generated rich text | Articles, descriptions, formatted comments | Parse and sanitize against an allowlist before using an HTML sink |
| HTML from services or imported content | CMS, webhooks, converted files, third-party content | Treat as untrusted; verify source, sanitize, and apply the same policy |

Do not treat the database, cache, message queue, or internal APIs as trust boundaries. Data may have been created by users, imported from other systems, or written before the current security policy took effect.

A useful pattern is to store representations separately:

- **raw source:** original content for editing or auditing, with appropriate access controls and retention.
- **sanitized representation:** HTML processed by a sanitizer under a specific policy/version.
- **plain text representation:** text content for search, previews, or notifications.

Storing all three forms is not mandatory. If derived versions are stored, record the source, timestamp, and policy version so they can be regenerated when the sanitizer or allowlist changes. Never use the raw source as trusted HTML simply because it sits alongside the sanitized representation.

## 5. HTML sanitization using a parser and allowlist

When the product lets users enter rich text, use a maintained HTML sanitizer built for this purpose. The sanitizer should parse HTML into a structure, apply an allowlist of elements, attributes, and URL schemes, and then serialize it back into policy-compliant safe markup.

A policy might allow a small subset such as:

- Text elements: p, br, strong, em.
- Lists: ul, ol, li.
- Links: a with validated href.
- Selected headings or blockquote if needed by the product.

Policies typically strip:

- script, iframe, object, embed, and unnecessary elements.
- Event handler attributes such as onclick, onerror, and onload.
- Attributes or namespaces capable of creating active content outside the policy.
- Disallowed URL schemes such as javascript:.
- Arbitrary CSS or the style attribute unless a dedicated CSS policy exists.
- Malformed markup that could yield an unintended DOM.

Pseudocode example:

~~~javascript
const sanitizedHtml = sanitizer.sanitize(untrustedRichText, {
  allowedTags: ["p", "br", "strong", "em", "ul", "ol", "li", "a"],
  allowedAttributes: {
    a: ["href", "title"]
  },
  allowedSchemes: ["https", "http", "mailto"]
});
~~~

Option names are illustrative only; exact APIs depend on the library. Sanitizer configuration must be reviewed and tested against the specific library version. Never build a custom sanitizer with regex, because HTML parsers have complex nesting, entity, namespace, attribute, and markup-repair rules.

A sanitizer does more than strip script tags. XSS can arise via event handlers, URL schemes, SVG, MathML, CSS, or unusual DOM structures. Allow only the elements and attributes the product genuinely requires.

## 6. Controlling URLs inside trusted HTML

A link may contain no script tags and still point to a dangerous URL if the policy permits an inappropriate scheme. For instance, an href carrying a script-executing scheme is not safe merely because it sits inside an a tag.

When a sanitizer permits links:

- Accept only necessary schemes, typically https, http, and mailto if required by the product.
- Handle relative URLs against a controlled base URL.
- Reject URLs with disallowed schemes, protocol-relative URLs if unsupported by the policy, or ambiguous forms that parsers handle inconsistently.
- Do not rely solely on regex prefix checks; parse with a URL parser and inspect protocol/host.
- If opening links in a new tab, add appropriate rel policies such as noopener and noreferrer.
- Consider showing a warning or confirmation for external links.

Good sanitizers often include built-in URL checks, but actual configuration must be verified. After content is sanitized, do not concatenate untrusted URLs into the trusted HTML. If dynamic links are needed, create nodes via DOM APIs or use a component/template with separately validated URL bindings.

## 7. CSS, SVG, and nested contexts

HTML can contain style, SVG, MathML, iframe, or embedded content. These parts have their own grammars and attack surfaces. Allowing them significantly increases policy complexity.

If rich text does not need CSS, strip style attributes and style elements. If the product requires color formatting or alignment, permit only a defined set of CSS properties and values; use a CSS-aware sanitizer rather than ad-hoc string filtering.

Unless there is a clear product requirement, strip SVG, MathML, iframe, object, and embed from user content. These formats can introduce links, namespaces, attributes, or external content loading. If the product must support them, establish a dedicated policy, perform thorough testing, and use a sanitizer library with explicit support for them.

Do not place untrusted data into:

- Event handler attributes.
- Script or style contents.
- srcdoc.
- Template literals or JavaScript strings inside HTML.
- CSS URLs or CSS expressions.
- Unvalidated redirect URLs.

A sanitized HTML string remains trusted only for its matching HTML sink and policy. It is not safe JavaScript, CSS, URL, or SQL.

## 8. Framework examples

### Jinja

When autoescape is enabled for HTML templates, standard interpolation renders data as text:

~~~jinja
<p>{{ comment }}</p>
~~~

The safe filter bypasses HTML escaping. Use it only for application-controlled markup or sanitizer output:

~~~jinja
<div class="rich-content">{{ sanitized_html | safe }}</div>
~~~

Never pass comments or request parameters directly into the safe filter. For templates rendered under different autoescape modes, check the environment configuration and file extensions.

### Django

Django templates autoescape variables by default into an HTML-safe representation. The safe filter or mark_safe in code can mark a string to skip escaping:

~~~django
<p>{{ comment }}</p>
<div>{{ sanitized_html|safe }}</div>
~~~

mark_safe is not a sanitizer. Use it only after establishing the HTML's origin and policy. Avoid calling mark_safe on user data or strings concatenated from untrusted data.

### Handlebars

Handlebars escapes with double braces by default:

~~~handlebars
<p>{{comment}}</p>
~~~

Triple braces output raw HTML:

~~~handlebars
<div>{{{sanitizedHtml}}}</div>
~~~

Values in triple braces must be validated beforehand. Do not use triple braces to fix users seeing literal entities in text.

### React

JSX interpolation inside text nodes is escaped by React:

~~~jsx
function Comment({ comment }) {
  return <p>{comment}</p>;
}
~~~

React provides a special API for setting raw HTML:

~~~jsx
function RichContent({ sanitizedHtml }) {
  return (
    <div
      className="rich-content"
      dangerouslySetInnerHTML={{ __html: sanitizedHtml }}
    />
  );
}
~~~

The API name highlights that this is a sink requiring caution. Pass only HTML sanitized under the application's policy. Do not use dangerouslySetInnerHTML with unprocessed strings from requests or external APIs.

### Vue

Standard interpolation renders text:

~~~vue
<p>{{ comment }}</p>
~~~

v-html instructs the browser to parse the string as HTML:

~~~vue
<div class="rich-content" v-html="sanitizedHtml"></div>
~~~

Do not bind user content directly into v-html. Use a sanitizer and test the resulting DOM.

### Angular

Standard interpolation is treated by Angular as text. Bindings into HTML contexts have Angular's context-aware sanitization, and certain APIs allow marking a value as trusted for a specific context. Bypassing security trust does not sanitize data; it skips a defense layer and shifts responsibility onto the application.

Do not call bypassSecurityTrustHtml on unsanitized user data. Prefer letting Angular handle values normally; use trusted bypasses only with a specific justification, a clear policy, and a security review.

## 9. Trusted Types and DOM sink protection

In browsers supporting Trusted Types, applications can require sensitive DOM injection sinks to accept TrustedHTML values instead of plain strings. This helps detect or prevent direct string assignments to innerHTML and similar sinks.

Trusted Types is not a sanitizer. A policy can construct TrustedHTML from controlled sanitizer output. If a policy merely returns the input string verbatim, it adds no protection.

High-level pattern:

~~~javascript
const policy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return sanitizer.sanitize(input);
  }
});

target.innerHTML = policy.createHTML(untrustedHtml);
~~~

The example illustrates only the policy boundary; use the actual reviewed sanitizer API and configuration. Avoid creating a default policy that permits any string or has a callback returning input unchanged.

Trusted Types can be deployed alongside Content Security Policy to improve detection of dangerous sinks. Monitor violations in staging environments, remediate legacy code paths, and roll out according to application compatibility policies. This is defense-in-depth; you must still use text sinks for text and sanitizers for rich HTML.

## 10. Double encoding and display bugs

When an already HTML-encoded string is rendered again through an autoescaping template engine, the browser may display entities as literal characters. For example, data originally containing a less-than sign is encoded into a character reference, and then the entity's ampersand is encoded a second time. The browser decodes one layer of entities and displays the remainder as text.

Do not fix this bug by disabling autoescape site-wide or decoding all data before rendering. Instead, identify the representation being stored:

- If the field is plain text, store text and let the template engine encode at render time.
- If the field is raw rich text, treat it as untrusted and sanitize before producing trusted HTML.
- If the field is sanitized HTML, store policy/version metadata and render only through the designated HTML sink.
- If the field is a legacy HTML-encoded representation, determine its source and perform a controlled migration to the canonical form.

Avoid using a single generic string type for both plain text and trusted HTML whenever possible. Use type wrappers, DTOs, or field names that clearly reflect the representation, such as plainComment and sanitizedHtml. Naming does not protect data by itself, but it helps reviewers catch broken flows.

## 11. Managing sanitizer changes and stored data

Sanitizers and allowlists may change when bypasses are discovered, browser behaviors update, or features are added. Data sanitized under an old policy may no longer meet the new policy.

An operational process should:

1. Record the sanitizer version and policy used for the derived HTML version.
2. Retain the raw source content if permitted by product and retention policies.
3. When updating a policy, re-run the sanitizer on the raw source rather than re-sanitizing the already-sanitized version whenever possible.
4. Test a corpus of rich-text samples before rollout.
5. Compare the DOM produced before/after the change to detect lost valid content or remaining dangerous markup.
6. Have a plan for legacy records and rollback if migration corrupts content.

Repeated sanitization may not be idempotent across all configurations or versions. Do not assume running a sanitizer a second time is always safe or yields identical results. Version tracking and regression testing clarify the impact.

## 12. Testing text and trusted HTML

Tests must verify both how the template renders and the resulting DOM.

| Case | Input | Expected result |
|---|---|---|
| Basic text | <strong>Hi</strong> | Displayed verbatim; no strong element created |
| Text with quotes and ampersand | A "quote" & B | Text content preserves exact value |
| Allowed rich HTML | <p><strong>Hi</strong></p> | Only elements in the allowlist are created |
| Script element | Markup with script | Stripped or rendered as text per policy |
| Event handler | onclick/onerror attributes | Absent from the resulting DOM |
| URL scheme | href using disallowed scheme | href stripped or value stripped per policy |
| CSS | Disallowed style or style element | No out-of-policy styles remain |
| SVG/iframe | Unsupported embedded content | Stripped |
| Malformed HTML | Misnested or unclosed tags | Sanitizer/parser produces safe, stable output |
| Literal entity | Text containing literal character references | Displays exact literal string per contract |
| Double encoding | Plain text passing through templates multiple times | Not repeatedly encoded |
| Client update | DOM updated after fetch | Uses textContent or the designated sanitized HTML sink |

### Testing the text sink

~~~javascript
const input = '<strong>Hi</strong>';
target.textContent = input;

assert.equal(target.textContent, input);
assert.equal(target.querySelector("strong"), null);
~~~

The result must prove that the string displays as text and creates no strong element.

### Testing trusted HTML after sanitization

~~~javascript
const sanitized = sanitizer.sanitize(untrustedRichText);
target.innerHTML = sanitized;

assert.equal(target.querySelector("script"), null);
assert.equal(target.querySelector("[onclick]"), null);
assert.equal(target.querySelector("iframe"), null);
~~~

These assertions are minimal examples only. The test suite must check every tag, attribute, URL scheme, CSS construct, and namespace the policy might encounter. Verify the final DOM using a supported browser engine, rather than only comparing HTML strings returned by the sanitizer.

### Framework testing

For each template/component:

- Render a string containing inert markup through text interpolation.
- Verify the text node retains the exact content and creates no elements.
- Render sanitized rich HTML through the permitted sink only.
- Test the same payload through raw/safe/triple-brace/special directives and verify only the trusted HTML flow parses markup.
- Check nested components, partials, macros, and server-side rendering.
- Check hydration or client-side DOM updates if the application uses server rendering.

Do not rely solely on HTTP status codes or source snapshots as proof. XSS can arise after the browser parses markup or after the client updates the DOM. Inspect actual node structure, attributes, and URLs.

## 13. Error handling, logging, and user experience

When a sanitizer rejects or strips content, the application must decide explicitly:

- Should the remaining content after sanitization be accepted?
- Should the author be notified which formatting is unsupported?
- Should the original version be preserved for the user to edit?
- Should the reason for stripping be recorded without storing sensitive payloads?

Do not log full untrusted HTML payloads. Content may contain personal information, tokens, control characters, or large markup. Log the event code, policy type, sanitizer version, count of stripped nodes/attributes, and correlation ID where appropriate. Bound log size and escape CR/LF.

If the sanitizer errors, never fall back to rendering raw HTML. Depending on product requirements, reject the save, render plain text only, or return a controlled error. Never automatically mark errored data as trusted to avoid breaking the UI.

## 14. Implementation workflow and checklist

Recommended workflow:

1. Classify each field as plain text, rich text, or application-generated HTML.
2. Use text interpolation or textContent for ordinary textual content.
3. Identify all uses of safe/raw/triple braces/innerHTML/v-html/dangerouslySetInnerHTML or trusted bypasses.
4. For rich text, define an allowlist of elements, attributes, URL schemes, and a CSS policy.
5. Sanitize with a maintained, parser-backed HTML sanitizer library that is explicitly configured.
6. Manage the origin and version of the sanitized representation.
7. Pass trusted HTML only into designated HTML sinks; do not reuse it in JavaScript, CSS, URLs, or SQL.
8. Enable auto-escaping by default and control helpers that disable escaping.
9. Consider Trusted Types and CSP as an additional defense layer.
10. Test the post-parse DOM, URLs, event handlers, CSS, SVG, and nested content.
11. Audit legacy data when the sanitizer or policy changes; prepare migration and rollback.
12. Log minimally, avoid storing unnecessary raw payloads, and never fall back to raw HTML on sanitizer errors.

Checklist:

- [ ] Plain text is rendered using default interpolation or textContent.
- [ ] Auto-escaping is enabled for HTML templates.
- [ ] Every safe/raw/triple-brace/innerHTML/v-html/dangerouslySetInnerHTML usage has a clear rationale and owner.
- [ ] Trusted flags are never treated as sanitizers.
- [ ] Rich text is parsed and sanitized using a dedicated library.
- [ ] The allowlist contains only tags and attributes the product genuinely needs.
- [ ] URL schemes and hosts are controlled separately.
- [ ] Event handlers, scripts, arbitrary CSS, SVG, and embedded content are stripped unless backed by a reviewed requirement.
- [ ] Sanitized HTML is used only in designated HTML sinks.
- [ ] Untrusted strings are never concatenated into trusted HTML after sanitization.
- [ ] Sanitizer versioning and a legacy content handling plan are in place.
- [ ] Trusted Types/CSP are considered as defense-in-depth.
- [ ] Tests verify the actual DOM, not only response strings or status codes.
- [ ] Sanitizer errors do not fall back to rendering raw HTML.
- [ ] Logs are size-bounded, escaped, and minimize sensitive data.

Rendering text keeps data as text and should be the default choice for names, titles, comments, and ordinary content. Rendering trusted HTML allows the browser to construct structure from a string, so it is appropriate only for application-controlled markup or rich-text content sanitized under an explicit policy. Auto-escaping, sanitizers, trusted types, and DOM assertions together form the trust boundary; a single safe or trusted label cannot replace those controls.
