# Do Not Allow Unvalidated Content Changes After Sanitization

## Objectives

An HTML sanitizer parses untrusted content and strips or transforms components outside an allowlist. Its output can only be considered policy-compliant at the exact point the sanitizer ran, under the exact library, configuration, and HTML context selected. If the application subsequently concatenates strings, adds attributes, replaces URLs, transforms markup, or re-parses the content, those new changes can reintroduce dangerous syntax.

Therefore, sanitized output is not a "permanently safe" string. Any structural or attribute modification after sanitization must be checked against policy. The easiest approach to control is to complete all content transformations first, sanitize the final version, and insert the result into the proper HTML sink without further modification.

After this lesson, you will be able to:

- Explain why sanitization protects content only at a specific point in time and a specific context.
- Identify post-processing steps that can reintroduce XSS after sanitization.
- Design a pipeline that transforms first, sanitizes last, and renders into the right sink.
- Validate DOM changes using allowlists, validation, and typed DOM APIs.
- Understand mutation XSS, parser differentials, and the risks of serializing and re-parsing HTML.
- Write regression tests that verify the final DOM rather than only the output string.

## 1. Sanitization Results Are Bound to Specific Content and Policy

Sanitizers typically enforce a policy of permitted tags, attributes, URL schemes, and structures. For example, a rich text policy might allow `p`, `strong`, `em`, `ul`, `li`, and `a`, while removing `script`, event handlers, `style`, and unsupported URL schemes.

The sanitization result is meaningful only within those conditions:

- **Input content:** the exact string or DOM tree that was processed.
- **Library and version:** the parser, sanitizer, and dependencies in use.
- **Configuration:** tag, attribute, URL allowlists, hooks, and parser options.
- **Context:** HTML fragment, target element, namespace, and how the browser parses the result.
- **Timing:** prior to any subsequent modification to the content.

If any of these factors changes, the application must re-evaluate the result. For example, content sanitized under a policy allowing `a[href]` is not automatically safe for insertion into a JavaScript string, CSS, or another HTML attribute. Likewise, a result sanitized before a new URL is added does not protect the URL added afterward.

Do not label a data field `safeHtml` and let every component in the system use it arbitrarily. If a type representing sanitized data is needed, attach the policy/version explicitly and permit its use only at defined HTML sinks.

## 2. Post-Sanitization Changes That Can Reintroduce Risk

A pipeline often has multiple steps after the sanitizer runs: adding links, attaching attributes, highlighting code, converting Markdown, interpolating into templates, or mutating the DOM. These operations can break prior guarantees.

| Post-Sanitization Change | Risk |
| --- | --- |
| Concatenating additional HTML strings | Introduces new tags, attributes, or content never checked by the sanitizer |
| Assigning `href` or `src` from request data | Adds an out-of-policy URL scheme or destination |
| Adding `onclick`, `onerror`, or other event attributes | Re-creates a JavaScript execution point |
| Adding `style` or modifying CSS | Reintroduces CSS injection, resource loading, or UI spoofing |
| Running a linkifier or Markdown renderer after sanitization | The transformer may emit new markup or attributes outside the allowlist |
| Decoding HTML entities or unescaping | Turns a string previously represented as text into syntax interpreted by the parser |
| Replacing strings with regex | Alters structure, tag boundaries, or attribute values |
| Serializing and re-parsing in another context | The parser may restructure HTML or produce a different DOM than the checked result |
| Adding nodes from untrusted data | New content was not covered by the prior sanitization pass |

For example, a sanitizer might strip a dangerous `href`. A subsequent linkifier step then builds an anchor from the raw text URL. At that point, the newly generated URL was never checked by the initial sanitizer.

## 3. Complete Transformations Before Sanitizing

For rich text, organize the pipeline so every operation capable of generating markup occurs before the final sanitization step:

```text
Untrusted original content
          |
          v
Check size, type, and permissions
          |
          v
Required business transformations
(Markdown, linkify, highlight, template)
          |
          v
Sanitize full final HTML using allowlist
          |
          v
Pass result into designated HTML sink
          |
          v
Do not concatenate or alter markup with untrusted data
```

For example, if the product accepts Markdown, convert Markdown to HTML first and then sanitize the generated HTML. Do not sanitize the text first and then run a renderer that can emit additional tags and attributes.

```javascript
const generatedHtml = markdownRenderer.render(untrustedMarkdown);
const cleanHtml = DOMPurify.sanitize(generatedHtml, richTextPolicy);

// Dedicated HTML sink for sanitized rich text.
richTextContainer.innerHTML = cleanHtml;
```

This example assumes `richTextPolicy` is defined and tested for product needs, the library is kept updated, and the sink is used exclusively to display rich text. Do not invoke an additional linkifier, raw template, or string concatenation function on `richTextContainer.innerHTML` after this step.

If the content is only plain text, neither an HTML renderer nor a sanitizer is needed. Use `textContent` or template auto-escaping to avoid creating markup in the first place.

## 4. Bug Example: Concatenating HTML After Sanitization

The following snippet creates a flawed security boundary:

```javascript
const clean = DOMPurify.sanitize(untrustedHtml, richTextPolicy);

// Unsafe: request.nextUrl is concatenated after sanitization.
container.innerHTML = clean +
  "<a href='" + request.nextUrl + "'>Continue</a>";
```

The sanitizer only inspected `untrustedHtml`. The `request.nextUrl` value is added afterward and may contain a URL or characters that alter attribute structure. Turning `clean` into a new string does not carry over the prior sanitization guarantee.

A similar bug occurs when an application finishes sanitizing and then uses `replace()`, template interpolation, or a helper function to inject other content into the HTML string. Every newly added piece of markup must be processed under policy before reaching the sink.

## 5. Two Ways to Handle Post-Sanitization Changes

### 5.1. Preferred Approach: Build the Complete Content, Then Re-Sanitize

If a post-processing operation creates or modifies HTML, perform that operation before the final sanitization. If system ordering forces an early sanitization pass, re-sanitize the entire final result with an appropriate policy after transformation and before rendering.

```javascript
const firstPass = DOMPurify.sanitize(untrustedHtml, initialPolicy);
const transformed = trustedHtmlTransform(firstPass);

// Final sanitization checks all markup after transformation.
const finalHtml = DOMPurify.sanitize(transformed, renderPolicy);
container.innerHTML = finalHtml;
```

This example is appropriate only when `trustedHtmlTransform` is a controlled component and its output is still treated as untrusted until it passes `renderPolicy`. Do not treat the first sanitization pass as a reason to skip the final one. If there is no need to sanitize twice, simplify the pipeline to transform first and sanitize once at the end.

### 5.2. Modify the DOM with Typed APIs and Validate Each Value

Some UI updates can be performed after rendering without constructing new HTML strings. For example, adding an application-controlled constant class or appending a link via DOM APIs after parsing and allowlisting the URL:

```javascript
function validateHelpUrl(input) {
  const url = new URL(input);
  if (url.protocol !== "https:") {
    throw new Error("Only HTTPS links are allowed");
  }
  if (url.hostname !== "docs.example.com") {
    throw new Error("Host is not allowed");
  }
  return url.href;
}

const link = document.createElement("a");
link.href = validateHelpUrl(request.helpUrl);
link.textContent = "Help Documentation";
link.classList.add("rich-content__help-link");
container.append(link);
```

In this example:

- The URL is parsed and checked for scheme/host before being assigned to `href`.
- The link label uses `textContent`, so it is treated as text.
- The class is an application-controlled constant.
- No new HTML string is concatenated into `innerHTML`.

DOM APIs do not make every value automatically safe. `setAttribute("href", value)` still requires URL validation; `style.setProperty()` still requires type and value-range checks; `classList.add()` should still accept classes from an allowlist. Each property needs a policy suited to how the browser interprets it.

## 6. Do Not Decode or Unescape After Sanitization

A string may contain characters represented as HTML entities. A sanitizer may preserve those entities as text. If the application decodes entities after sanitization and passes the decoded string into an HTML parser, the newly decoded characters can become markup syntax.

Operations to audit:

- HTML entity decoding or unescaping.
- URL percent-decoding after the URL has already been validated.
- Unicode normalization or character substitutions that shift token boundaries.
- Converting quotes, slashes, or escape characters using generic helpers.
- Converting HTML to Markdown and then rendering back to HTML.

There is no rule that every normalization is dangerous. The issue is that a transformation can alter syntactic meaning after validation. If canonicalization is needed, perform it prior to validation/sanitization according to the data type, and verify the final result. Avoid repeated decoding or sharing one generic unescape function across multiple contexts.

## 7. Mutation XSS and Parser Differentials

Mutation XSS (mXSS) is a class of issues in which content processed or serialized by a parser transforms into a different DOM structure when re-parsed by the browser. A string may appear harmless in an intermediate representation yet be restructured by the HTML parser when inserted into a different context.

Risk can arise when:

- The sanitizer uses a different parser or DOM implementation than the rendering environment.
- An HTML fragment is sanitized in one context and then inserted into another, such as inside an element with special parsing rules.
- Content undergoes multiple serialize/parse round-trips.
- SVG, MathML, namespaces, or malformed markup are handled differently by different parsers.
- A framework repairs the DOM or transforms markup during hydration.

Mitigations:

- Use a maintained sanitizer paired with its officially supported parser.
- Update both the sanitizer and the server-side DOM implementation if performing server-side sanitization.
- Sanitize for the exact content type and fragment context in which it will render.
- Avoid unnecessary serialize-and-reparse cycles.
- Do not modify sanitized HTML with regex or an incompatible parser.
- Test the final DOM in all supported browsers.

Do not assume a string sanitized on the server will keep its exact structure across every framework or context. If the application uses server-side rendering, hydration, or DOM virtualization, test the actual path from server to browser.

## 8. Trusted Types and HTML Sink Boundaries

Trusted Types can help govern string insertion into dangerous DOM sinks such as `innerHTML`. The application can require that values entering sinks be constructed through a declared policy. However, Trusted Types does not sanitize content by itself.

If a Trusted Types policy returns an untrusted string without calling an appropriate sanitizer, the sink still receives dangerous content wrapped in a trusted-marked type. Therefore:

- Policies must invoke a maintained sanitizer with an explicit allowlist.
- Do not create a default policy solely to convert arbitrary strings into `TrustedHTML`.
- Do not treat `TrustedHTML` as safe for JavaScript, CSS, URLs, or arbitrary attributes.
- Restrict the number of places authorized to create trusted values.
- Use CSP `require-trusted-types-for 'script'` in supported browsers and roll out with a tested migration plan.

Trusted Types is a sink-control layer; the sanitizer defines which HTML content is allowed. The two mechanisms complement each other and do not replace data validation or authorization.

## 9. Storing Sanitized Content and Policy Changes

If the application stores sanitized content, it must know which content and which policy produced the result. A record can store metadata such as:

| Metadata | Purpose |
| --- | --- |
| Content hash/version | Identifies whether content has changed since prior processing |
| Sanitizer library/version | Identifies the parser and library that produced the result |
| Policy version | Identifies the allowlist and URL rules applied |
| Sanitized timestamp | Records when processing occurred |
| Processing state | Distinguishes `raw`, `pending`, `sanitized`, `rejected`, or needing reprocessing |

When a user edits content, the old result no longer represents the new version. Mark the state as needing re-sanitization; do not retain a `sanitized=true` flag across edits without re-verification.

When upgrading the sanitizer or changing the allowlist, evaluate stored content against the new policy. Re-sanitize from a protected original source or from existing content following a defined process. Do not automatically broaden the allowlist to preserve all legacy markup; new policies must be reviewed and tested.

If both the original and sanitized versions are stored, the original must have strict access controls and must never be sent directly to an HTML sink. The sanitized version must likewise only be used in its defined context.

## 10. Testing Content After Every Transformation

Tests should not check only the output string immediately after the sanitizer. Verify the final state after renderers, linkifiers, DOM mutations, framework hydration, and browser parsing.

| Stage | Test Case | Expected Result |
| --- | --- | --- |
| Pre-sanitization | Markdown or rich text generating HTML | Renderer may produce markup but is not yet treated as safe |
| Sanitizer | Tags, attributes, and schemes outside allowlist | Stripped or transformed per policy |
| Post-sanitization | String concatenation or template interpolation | No untrusted data is added unchecked |
| URL mutation | Changing `href`/`src` after sanitization | Scheme, host, and value checked per policy |
| Attribute mutation | Adding event handlers or new attributes | Rejected; does not appear in the final DOM |
| CSS mutation | Adding `style`, selectors, or custom properties | Only typed/allowlisted values accepted |
| Decode/unescape | Decoding entities and re-parsing HTML | Does not create out-of-allowlist nodes or attributes |
| Serialize/reparse | Passing through a different parser/framework | Final DOM still complies with policy |
| Hydration | Client framework updates server-rendered HTML | Does not reintroduce untrusted markup |
| Policy upgrade | Upgrading sanitizer or changing allowlist | Regression suite confirms new behavior |

Assertions should verify:

- No out-of-allowlist elements exist in the final DOM.
- No event attributes or disallowed attributes exist.
- All `href`, `src`, and URL-bearing attributes obey scheme/host policies.
- No `style`, `srcdoc`, `srcset`, or custom attributes exist unless permitted by policy.
- User text remains text and does not become nodes or attributes.
- No unexpected resource requests occur after browser rendering.
- Any content modification invalidates the old sanitized state until reprocessed.

## 11. Complete Rich Content Pipeline Example

Suppose an application accepts Markdown content, supports links, and renders inside an article page. The pipeline can be structured as follows:

```javascript
function prepareRichContent(untrustedMarkdown) {
  if (typeof untrustedMarkdown !== "string" ||
      untrustedMarkdown.length > MAX_CONTENT_LENGTH) {
    throw new Error("Invalid content");
  }

  // Markup generation step: output is still treated as untrusted.
  const generatedHtml = markdownRenderer.render(untrustedMarkdown);

  // Final step: validate all markup and attributes against the allowlist.
  return DOMPurify.sanitize(generatedHtml, richTextPolicy);
}

const finalHtml = prepareRichContent(request.body.content);
articleContent.innerHTML = finalHtml;
```

In a real implementation, `MAX_CONTENT_LENGTH`, `markdownRenderer`, and `richTextPolicy` must be configured per product requirements. The renderer must not be treated as a sanitizer; its output remains untrusted. After assigning `finalHtml` to the sink, do not concatenate strings or modify attributes from request data. If the UI needs extra buttons or metadata, construct separate nodes via DOM APIs and validate every value according to its corresponding type and policy.

## 12. Implementation Review Checklist

- Does any step run after the sanitizer and modify HTML, URLs, attributes, or DOM structure?
- Do Markdown renderers, linkifiers, syntax highlighters, and template transforms run before the final sanitization pass?
- If DOM mutations occur after sanitization, is every added value validated/allowlisted for its specific property?
- Are string concatenation, entity decoding, unescaping, and regex replacements avoided after sanitization?
- Is the sanitization output used exclusively at its designated HTML sink?
- Are unnecessary serialize/reparse cycles or transfers of fragments to different parser contexts avoided?
- Are the sanitizer and DOM implementation maintained, updated, and configured according to policy?
- Does the Trusted Types policy actually invoke the sanitizer rather than blindly trusting arbitrary strings?
- Do content edits invalidate prior sanitized/version states?
- Do tests inspect the final DOM after browser parsing and hydration?
- Are URLs, CSS, event handlers, and external resource loads tested after every transformation step?

Disallowing unvalidated content modifications after sanitization is essential to preserving the rich-content security boundary. Completing transformations before the final sanitization pass, individually validating any typed DOM updates, and verifying the DOM after browser parsing prevents post-processing steps from accidentally reintroducing XSS.
