# Testing Payloads Against Real Browsers and Parsers

An HTML sanitizer typically receives an untrusted string, parses it into a structure, removes elements or attributes outside the policy, and serializes it back to HTML. The output is only trustworthy when the structure produced after the final parsing step still satisfies the policy. A string that looks clean when checked with regex or a server-side parser can still be interpreted differently by a browser due to HTML5 rules, insertion context, namespaces, character references, or error-recovery for malformed markup.

Therefore, sanitizer testing must exercise both the parser used by the sanitizer and the HTML parser of target browsers. You must inspect the final DOM after the browser parses the sanitizer output, verify actual URLs/attributes, and re-test after any serialization, insertion, or DOM update operations the application performs. Do not merely compare output strings or search for a few forbidden tags.

This lesson guides you through building a payload corpus, testing server-side parsers and real browsers, testing fragment contexts, detecting parser differentials and mutation XSS, running cross-browser regressions, and isolating test environments so payloads neither execute nor open unintended network connections.

## 1. Testing Objectives and Model

A thorough test suite must answer the following questions:

1. Did the sanitizer parse the input according to HTML grammar and policy?
2. After the sanitizer serializes output, what DOM does the browser construct?
3. Does the final DOM contain only elements, attributes, and URLs permitted by policy?
4. Does the DOM mutate in ways that surface active content after insertion, moving, or serialize/reparse cycles?
5. Do all parsers and browser engines supported by the product produce security-equivalent structures?
6. When upgrading the sanitizer, parser, or browser, does the test suite catch regressions?

Flow to verify:

~~~text
Untrusted input
       |
       v
Server-side sanitizer parser
       |
       v
Apply allowlist and URL policy
       |
       v
Serialize sanitized HTML
       |
       v
HTML response / API / stored representation
       |
       v
Browser HTML parser in exact insertion context
       |
       v
Final DOM
       |
       v
Inspect nodes, attributes, URLs, and post-mutation behavior
~~~

Test at least two points:

- **Sanitizer output:** the direct result after the sanitizer library processes input.
- **Browser DOM:** the structure constructed by the browser from that output at the exact sink and context of the application.

If the application stores sanitized HTML and displays it in multiple places, each sink must be tested in its real context. A fragment built inside a div element can parse differently when placed inside table, select, template, or SVG contexts.

## 2. Server-Side Parsers and Browser Parsers Play Different Roles

HTML is not XML. Browsers use the HTML parsing algorithm with tokenizer states, tree construction, and recovery mechanisms for invalid markup. A sanitizer's server-side parser may be an HTML5 parser, a framework parser, or a parser with different behavior.

Differences can arise in:

- Misnested tags or missing closing tags.
- Duplicate attribute names.
- Character references missing semicolons or written in alternative forms.
- Null characters, control characters, and whitespace.
- Content inside table, select, textarea, title, or template.
- HTML, SVG, and MathML namespaces.
- Comments, doctypes, and special elements.
- URLs normalized or decoded across different layers.

Do not assume a server-side parser and a browser will produce the same DOM tree merely because they receive the same string. The sanitizer must use a proper HTML parser, and tests must observe real browser parsers.

| Component | Responsibility | What to Test |
|---|---|---|
| Sanitizer input parser | Convert input into structural tree | Handling of malformed markup, entities, namespaces, and attributes |
| Sanitizer policy | Strip or normalize nodes/attributes/URLs | Actual allowlist enforcement, not just tag lists |
| HTML serializer | Emit HTML string from filtered tree | Output can be re-parsed while preserving policy |
| Browser parser | Construct DOM from string in a specific context | Actual nodes/attributes after parsing |
| Client-side code | Insert, move, or modify DOM | Does not invalidate sanitization guarantees |
| Browser engine/version | HTML parsing and DOM implementation | Regressions across supported engines |

Server-side parsers should be tested independently with unit/integration tests. Browser tests provide an additional verification layer for the final behavior users actually receive.

## 3. Define the Policy Before Writing Payloads

You cannot evaluate a sanitizer without a clear policy. Document what is permitted:

- Permitted HTML elements, such as p, br, strong, em, ul, ol, li, and a.
- Permitted attributes per element, such as href and title on a.
- Permitted URL schemes, such as https, http, and mailto if needed by the product.
- Handling of relative URLs and base URLs.
- Whether class, id, or data-* are permitted; if so, how values are constrained.
- Whether style, SVG, MathML, iframes, or custom elements are permitted.
- Rules for comments, doctypes, templates, and nested content.
- Handling of off-policy nodes or attributes: drop, unwrap, or reject the entire content.

Illustrative policy example:

| Category | Permitted | Rejected |
|---|---|---|
| Text formatting | p, br, strong, em | script and unnecessary tags |
| Lists | ul, ol, li | off-requirement embedded elements |
| Links | a with verified href, title | disallowed URL schemes, event handlers |
| Attributes | specific per-tag attribute sets | on*, srcdoc, and unapproved attributes |
| CSS | disallowed in simple policies | style attributes, style elements |
| Namespaces | Standard HTML | SVG/MathML unless needed by product |

The policy must be specific to the product. Do not use a broad allowlist just to preserve every input format. Adding a tag or attribute requires justification, attack surface evaluation, and dedicated tests.

## 4. Designing a Layered Payload Corpus

A strong corpus goes beyond a handful of familiar XSS strings. It must cover how HTML parsers interpret structure and how the sanitizer enforces policy.

| Payload Group | Inert Test Example | Goal |
|---|---|---|
| Basic tags | <p>hello</p> | Retain valid elements |
| Disallowed tags | <section data-probe="x">text</section> | Verify unwrap or removal per policy |
| Misnested tags | <p><strong>one<p>two</strong> | Check HTML tree repair |
| Missing closing tags | <ul><li>one<li>two | Check parser auto-closing behavior |
| Duplicate attributes | <a href="/one" href="/two">link</a> | Verify duplicate attribute policy |
| Quotes and ampersands | A "quote" & B | Round-trip text and attributes |
| Literal entities | &lt;tag&gt;, &#x3C;name&#x3E; | Avoid mistakenly decoding user content |
| Off-policy attributes | <p data-probe="x">text</p> | Strip disallowed attributes |
| Event handler markers | <p onclick="probe">text</p> | Confirm event attributes are stripped |
| URL schemes | href with disallowed scheme | Check URL parser and scheme allowlist |
| URL encoding | Scheme with whitespace/control or character references | Check canonicalization and parsing |
| Comments/doctypes | Comments and doctypes inside fragments | Check unwanted nodes |
| Namespaces | Unsupported SVG/MathML nodes | Confirm off-policy namespaces are stripped |
| Fragment contexts | Rows/cells in table, options in select | Check context-specific parsing |
| Unusual characters | Null, control, whitespace, and Unicode | Check normalization and round-trips |

Payloads in the table use inert markers. For event handler tests, executable code is unnecessary; simply confirm the attribute is stripped from the DOM. For forbidden URL schemes, use non-navigating marker values and block network traffic in the browser harness. You do not need to click links or trigger events to prove policy enforcement.

Each payload should have a stable identifier, context description, expected policy, and specific assertions. Keep the corpus in project test fixtures so it can be rerun after upgrading sanitizers or parsers.

## 5. Testing Server-Side Parsers and Sanitizers

First, test the sanitizer API directly against the input corpus:

~~~javascript
const result = sanitizer.sanitize(input, policy);
~~~

For each test case, verify:

1. The function does not throw unexpected errors or hang on unusual markup.
2. The result matches the expected API type and format.
3. Off-allowlist tags are stripped or unwrapped per policy.
4. Off-allowlist attributes are stripped.
5. URLs are parsed and validated under the scheme/host policy.
6. Text is preserved per contract, including literal entities.
7. No nodes belong to off-policy namespaces.
8. Output can be serialized and re-parsed while still satisfying security invariants.

If the library exposes a DOM tree or fragment after sanitization, inspect that tree directly. If it returns only a string, parse the string with a compatible HTML parser to inspect its structure. However, a second server-side parser still does not replace browser testing.

Conceptual assertion example on a DOM-like API:

~~~javascript
for (const element of fragment.querySelectorAll("*")) {
  assert(allowedTags.has(element.localName));
  assert.equal(element.namespaceURI, HTML_NAMESPACE);

  for (const attribute of element.attributes) {
    assert(allowedAttributesFor(element.localName).has(attribute.name));
  }
}
~~~

This is pseudocode: adapt APIs to the actual parser and sanitizer. A policy may allow SVG or other namespaces, but must explicitly declare and test them separately.

### Validating URLs After Parsing

Do not validate URLs solely via prefix comparisons. URL parsers normalize schemes, hosts, percent-encoding, and whitespace. For every retained href:

- Read the actual attribute value from the DOM.
- Resolve relative URLs using a controlled base URL.
- Parse into a URL object.
- Check protocol against the allowlist.
- Check host if policy requires internal links or approved domains only.
- Confirm no control characters or ambiguous representations disallowed by policy remain.

Example:

~~~javascript
const parsedUrl = new URL(anchor.getAttribute("href"), trustedBaseUrl);

assert(allowedProtocols.has(parsedUrl.protocol));
assert(!parsedUrl.username && !parsedUrl.password);
~~~

If the product permits relative URLs, check the resolved URL and explicitly define the base URL. If only absolute URLs are allowed, reject unparseable values or missing schemes per policy.

## 6. Testing with Real Browser HTML Parsers

Browser tests must inspect the DOM after parsing sanitizer output. Do not just check whether a string contains &lt; or lacks the word script.

DOMParser can be used to parse an HTML document:

~~~javascript
const documentUnderTest = new DOMParser().parseFromString(
  sanitizedHtml,
  "text/html"
);

assert.equal(documentUnderTest.querySelector("script"), null);
assert.equal(
  documentUnderTest.querySelector("[onclick], [onerror], [onload]"),
  null
);
assertAllowedDom(documentUnderTest.body, policy);
~~~

Then traverse all nodes to verify:

- Every element's localName is in the allowlist.
- The namespace matches the policy.
- Every attribute is permitted on that exact element type.
- No event handlers or off-policy special attributes exist.
- Every retained URL satisfies the URL policy after parsing.
- No embedded elements or active nodes exist outside requirements.
- Text nodes preserve expected content.

DOMParser creates an isolated document useful for structural inspection. However, the application may insert HTML using innerHTML, framework directives, or fragment APIs in a different context. Therefore, also test the exact sink and context used by the product.

### Do Not Search Only for Forbidden Tags

An assertion like querySelector("script") === null is insufficient. A sanitizer might strip script while leaving event attributes, unsafe URL schemes, SVG nodes, unexpected namespaces, or markup that mutates when re-parsed by the browser.

Write assertions against a comprehensive policy:

~~~javascript
function assertAllowedDom(root, policy) {
  for (const element of root.querySelectorAll("*")) {
    assert(policy.tags.has(element.localName));
    assert(policy.namespaces.has(element.namespaceURI));

    for (const attribute of element.attributes) {
      assert(policy.attributesFor(element.localName).has(attribute.name));
      assert(!/^on/i.test(attribute.name));
    }

    if (element.hasAttribute("href")) {
      assertAllowedUrl(element.getAttribute("href"));
    }
  }
}
~~~

The pseudocode above needs extensions for namespaced attributes, URLs in other policy-permitted attributes, and special nodes. Never substitute a generic prefix check for a URL parser.

## 7. Parsing in the Exact Insertion Context

An HTML fragment can be parsed differently depending on its container element. A fragment string cannot be tested only inside a div and assumed safe everywhere.

Notable contexts:

| Insertion Context | Valid Content Examples | What to Verify |
|---|---|---|
| div/body | p, ul, a | Standard HTML structure |
| table | tr, td, tbody | Browser may auto-create or foster/move nodes like tbody |
| select | option, optgroup | Parser accepts only matching structures |
| textarea/title | Text content | Raw/RCDATA rules differ from ordinary HTML text |
| template | Fragment inside template.content | Nodes reside inside template fragment |
| SVG | Elements in SVG namespace | Namespace and attribute rules differ from HTML |
| MathML | Elements in MathML namespace | Structure and namespace switching |

Example testing a fragment inside a table:

~~~javascript
const table = document.createElement("table");
const range = document.createRange();

range.selectNodeContents(table);
const fragment = range.createContextualFragment(sanitizedTableHtml);

table.append(fragment);
assertAllowedDom(table, tablePolicy);
~~~

Fragment APIs and behavior depend on the browser. The goal is to simulate the context the application actually uses. If the application always inserts into a div, testing div is mandatory; if components insert into table or SVG, those contexts must also be tested.

Do not share the same policy across contexts if browsers parse them differently. If the product does not need to insert rich HTML into table, select, SVG, or MathML, restrict sinks to a standard HTML container.

## 8. Testing for Mutations After Browser Parsing

Some flaws appear only after a string passes through multiple parse, serialize, and DOM insertion steps. This is why testing the final structure—not just the initial sanitizer result—is necessary.

Stages that can alter the tree:

1. Server-side parser repairs invalid markup.
2. Sanitizer strips nodes and serializes.
3. Browser parses the output string.
4. Framework hydrates or updates components.
5. Client code moves nodes or appends markup.
6. Application reads innerHTML and re-parses it in another sink.

Mutation XSS (mXSS) is a class of flaws where browser parsing or mutation causes the DOM structure to diverge from the structure the sanitizer inspected. Output may appear harmless as a string yet produce an unsafe DOM after browser interpretation or re-parsing in a different context.

Tests should inspect:

- The DOM immediately after initial insertion.
- The DOM after framework hydration or re-rendering.
- The DOM after components move or clone nodes.
- Re-serialized innerHTML parsed a second time, if the application actually performs that step.
- The DOM after helpers or plugins edit rich content.
- Absence of off-policy nodes or attributes at every stage.

Do not assume every serialize/reparse cycle must produce byte-identical output. Browsers can normalize tag casing, attribute ordering, optional tags, and entities. Compare DOM security invariants instead: tags, namespaces, attributes, URLs, node types, and text content.

## 9. Isolating Browser Tests So Payloads Cannot Execute

Test payloads may contain markup or attributes designed to probe parser behavior. The browser harness must prevent them from causing side effects.

Recommended controls:

- Run in a dedicated test-only browser context/profile.
- Block all network requests or allow only local fixture endpoints.
- Do not open external URLs or activate links during sanitizer tests.
- Use inert markers instead of executable code in event handlers.
- Disable clicks, submits, or event dispatches unless a specific isolated test requires them.
- Use test pages without production credentials or sessions.
- Load no third-party scripts.
- Collect console logs, page errors, and request logs to detect unexpected side effects.
- Destroy the context after each test suite and never reuse profiles containing sensitive data.

DOMParser and certain parsing mechanisms produce inert documents, yet you should not rely on assuming no node or API in any browser can cause side effects. Blocking network access and using an isolated environment serve as extra safeguards.

If using Playwright or another browser automation tool, configure route handlers to abort requests outside the fixture allowlist. Run tests with benign test data, without production accounts, and never send payloads to external websites.

## 10. Cross-Browser Testing and Engine Differentials

If the product supports multiple browser engines, run the corpus across supported engines. For instance, Chromium, Firefox, and WebKit can run in CI. Record browser versions, operating systems, sanitizer versions, and server-side parser versions so results are reproducible.

Compare key properties:

- Node count and ordering matching expected structure.
- Element localName and namespace.
- Present attributes and post-parse values.
- Resolved URL properties.
- Text content and character references.
- Fragment structure in the real insertion context.
- Results after serialize/reparse or hydration.

Do not require byte-for-byte identical HTML source across browsers. Browsers may normalize markup differently while producing security-equivalent DOMs. Compare canonical DOM representations or defined sets of invariants.

When differences occur:

1. Save sanitized copies of input, sanitizer output, browser version, and DOM snapshot with sensitive data removed.
2. Identify whether the discrepancy occurred in the server-side parser, serializer, or browser.
3. Check whether the discrepancy violates policy or is merely valid normalization.
4. If a browser emits off-policy nodes or attributes, treat it as a bug to resolve.
5. Create a regression fixture reproducing the flaw before upgrading dependencies or altering policies.

## 11. Differential and Property-Based Testing

Beyond a fixed corpus, generate controlled input variants to uncover parser edge cases:

- Vary casing of tag and attribute names.
- Reorder attributes or insert duplicate attributes.
- Insert whitespace at syntactically permitted positions.
- Use named and numeric character references.
- Vary closing tags, nested tags, and missing tags.
- Mix HTML with supported or forbidden namespaces.
- Construct URL strings with percent-encoding and Unicode.
- Combine valid and invalid text/markup segments.

Property-based tests should assert invariants rather than expecting one exact output string. For example:

- After sanitization and browser parsing, no elements exist outside the allowlist.
- No event handler attributes exist.
- All retained URLs satisfy the scheme/host policy.
- No off-policy namespaces exist.
- Text content is preserved per contract.
- Re-running the sanitizer or parsing output does not surface forbidden nodes/attributes.
- Execution always completes within test time and memory bounds.

Fuzzing requires timeouts, size limits, and iteration caps. When a crash or hang is found, save the seed and minimal input to create a regression test. Do not run unbounded fuzz corpora on every commit pipeline if time and resources are unsuitable; separate smoke tests from nightly tests.

## 12. Example Browser Test Suite with Playwright

The pseudocode below illustrates fetching sanitizer output, parsing it in the browser, and inspecting the DOM. Allowlist helpers must be implemented per the real policy:

~~~javascript
test("sanitized fragment respects browser DOM policy", async ({ page }) => {
  await page.route("**/*", route => route.abort());

  const sanitizedHtml = sanitizeOnServer(testPayload);

  await page.setContent(
    '<main id="fixture"></main>',
    { waitUntil: "domcontentloaded" }
  );

  const result = await page.evaluate((html) => {
    const host = document.querySelector("#fixture");
    host.innerHTML = html;

    return {
      html: host.innerHTML,
      elements: Array.from(host.querySelectorAll("*")).map(element => ({
        tag: element.localName,
        namespace: element.namespaceURI,
        attributes: Array.from(element.attributes).map(attribute => ({
          name: attribute.name,
          value: attribute.value
        }))
      })),
      text: host.textContent
    };
  }, sanitizedHtml);

  assertBrowserDomPolicy(result);
});
~~~

This example is an illustrative skeleton. In environments with Trusted Types enforcement enabled, assigning innerHTML must use the application-configured policy; never disable enforcement just to make tests pass. You can also test DOMParser and fragment APIs to simulate specific contexts.

Add tests for:

- Server sanitizer output and browser DOM.
- div context and any special contexts supported by the application.
- Client hydration or component updates.
- Retained URLs and stripped URLs.
- Console errors, page errors, and network requests.
- Chromium, Firefox, and WebKit per the product's browser matrix.

## 13. Reading Results and Triaging Failures

When a test fails, triage to pinpoint which layer needs fixing:

| Result | Likely Cause | Investigation Direction |
|---|---|---|
| Sanitizer output still has off-allowlist tags | Wrong policy or sanitizer parser bug | Inspect configuration and post-sanitize tree |
| Server DOM passes but browser DOM violates | Parser divergence or different insertion context | Inspect browser engine and insertion context |
| Initial DOM passes but violates after hydration | Client code re-creates an unsafe sink | Trace components, directives, and DOM mutations |
| URL string looks valid but URL property is wrong | Unchecked URL normalization/decoding | Parse URL after browser processes attribute |
| One browser engine produces different results | Parser or version difference | Reproduce on pinned version, add regression test |
| Test fails only on source snapshot | Valid HTML normalization differs | Compare DOM invariants instead of byte strings |
| Sanitizer hangs or consumes excessive resources | Parser/fuzzer hit pathological input | Enforce size/time bounds, update library, and save seed |

Do not dismiss a failing test merely because no script executed. A DOM can violate policy without running code during the test. Treat any appearance of off-allowlist elements, attributes, namespaces, or URLs as an issue to address according to risk severity.

## 14. Regression Testing When Upgrading Sanitizers or Parsers

Whenever the sanitizer, parser, framework template, or browser engine changes version, rerun the saved corpus. An upgrade may fix an old bypass while also changing how valid markup is normalized.

Regression workflow:

1. Record library version, policy configuration, and browser engine.
2. Run sanitizer unit tests across the full corpus.
3. Run browser tests with actual sanitizer output.
4. Compare DOM invariants and URL policy.
5. Check cases involving malformed HTML, entities, namespaces, and insertion contexts.
6. Evaluate changes where valid content is unwrapped or stripped.
7. Save newly discovered bug inputs as fixtures with test IDs.
8. Update baselines only after reviewers understand the change and confirm policy compliance.

Do not blindly accept new snapshots when a batch of tests changes. Snapshots can mask a newly introduced dangerous element or attribute. Every change touching security invariants must be reviewed.

## 15. Implementation Checklist

- [ ] Policy enumerates permitted tags, attributes, namespaces, URL schemes, and CSS.
- [ ] Sanitizer uses a proper HTML parser, is actively maintained, and is explicitly configured.
- [ ] Corpus covers malformed nesting, duplicate attributes, entities, quotes, URLs, and namespaces.
- [ ] Payloads use inert markers; code execution is not needed to confirm flaws.
- [ ] Tests cover direct sanitizer output and post-parse trees on the server.
- [ ] Browser tests parse output with actual supported engines.
- [ ] Tests cover the application's real insertion contexts, not just parsing inside a div.
- [ ] DOM assertions inspect all elements, attributes, namespaces, and URLs.
- [ ] Tests inspect the DOM after hydration, mutation, and serialize/reparse if application flows perform those steps.
- [ ] Browser tests run in isolated contexts with network blocked and no production sessions.
- [ ] Cross-browser tests record engine/version and compare security invariants.
- [ ] Differential/property tests enforce time, memory, and size bounds.
- [ ] Every newly discovered flaw is saved as a regression fixture.
- [ ] Upgrading sanitizers/parsers requires rerunning the corpus and reviewing DOM changes.
- [ ] Source snapshots or absence of alerts are never used as sole proof.

Testing payloads against real browsers and parsers must confirm that the final DOM structure complies with policy after all parse and mutation steps performed by the application. Test both the server-side sanitizer and browser HTML parsers, use exact product insertion contexts, verify nodes/attributes/namespaces/URLs with assertions, and run inside isolated environments. Fixed corpora, cross-browser regressions, and property-based tests catch parser differentials and mutation flaws before they reach production.
