# Tag names, attribute names, and URLs are not ordinary string contexts

## Objectives

When untrusted data is inserted into HTML, not every position is an ordinary text region. The tag name determines what kind of element the browser creates; the attribute name determines the element's behavior; and a URL value can cause the browser to navigate, load resources, submit forms, or open another document. These positions carry distinct semantics and security impacts.

HTML text nodes and text-valued attributes can be protected using context-appropriate output encoding. However, encoding does not turn an arbitrary tag name into a safe tag name, does not turn a dangerous attribute name into a harmless attribute, and does not prove a URL is a trusted destination. Those values must be selected, validated, and constructed according to application policy.

This lesson focuses on three special areas:

- **Tag name:** the element name in HTML structure.
- **Attribute name:** the attribute name inside an opening tag, which can trigger behavior or route data into another parser.
- **URL-valued attributes and URL context:** values interpreted by the browser or another component as resource addresses.

After completing this lesson, learners will be able to:

1. Explain why tag names and attribute names are syntax, not text to be escaped.
2. Design allowlists for permitted element types and attributes.
3. Identify attributes with special semantics such as event handlers, style, srcdoc, and URLs.
4. Parse URLs using a standard parser and validate scheme, host, port, origin, and final destination.
5. Combine URL component encoding with HTML attribute encoding in the proper order.
6. Avoid XSS, open redirect, and routing flaws caused by uncontrolled URLs.
7. Test DOM, URLs, and actual browser behavior at every data output point.

## 1. Distinguish text data from HTML structure

The HTML parser reads documents according to syntax. Inside an opening tag, the parser must recognize the tag name, attribute names, equals signs, and attribute values. These parts shape the DOM tree and browser behavior.

Example:

    <a href="/profile" title="Profile">Open profile</a>

In this example:

- **a** is the tag name.
- **href** and **title** are attribute names.
- **/profile** and **Profile** are attribute values.
- **Open profile** is a text node.

If the application inserts data into a text node, the goal is to keep the data as text. If inserting into an ordinary attribute value, the goal is to keep the data inside that attribute value. But if data determines the tag name or attribute name, the application is letting data control document structure.

Example of an unsafe design pattern:

    <[userTag] [userAttribute]="[userValue]">Content</[userTag]>

Even if `userTag` and `userAttribute` are HTML-escaped as strings, that does not produce a valid, safe tag name or attribute name. The parser must understand them as syntax, so structure must be selected from trusted code or a defined allowlist.

Remember three separate questions:

- **Is the value valid according to business rules?** This is a question for input validation.
- **What HTML structure is permitted to be created?** This is a question for allowlists and component selection.
- **How is the data value safely represented in that position?** This is a question for context-aware output encoding.

Do not use a single encoder to answer all three questions.

## 2. Tag names are structure, not a string context

### 2.1. Why are dynamic tag names risky?

The tag name determines the type of element the browser creates. Some tags merely present content; other tags create forms, load resources, embed documents, or supply executable content. If a user can pick arbitrary tag names, they can influence DOM structure and browser capabilities.

For example, the exact same content string placed inside an ordinary text element behaves differently when placed inside an element capable of loading resources or executing content. Escaping characters in the tag name does not solve the problem because the parser requires a valid tag name to create an element.

Do not construct tags by concatenating strings with client-supplied names. Do not take tag names from query parameters, JSON bodies, databases, or configurations that users can modify without control.

### 2.2. Use fixed components or allowlists

The preferred design is for application code to decide the element type. If business logic requires several display styles, map input values to a defined set of components or tags.

Conceptual example:

    const allowedTags = {
      paragraph: "p",
      heading: "h2",
      emphasis: "strong"
    };

    const tagName = allowedTags[requestedStyle] || "p";
    const element = document.createElement(tagName);
    element.textContent = userText;
    container.appendChild(element);

Here, user data only selects a key in an allowlist. The actual tag name value comes from trusted code. The text value is assigned via `textContent`.

Allowlists should be defined by business needs, not by the list of all HTML tags the browser supports. If the UI only needs paragraphs, headings, and emphasis, permit only those types. Do not add elements capable of loading resources, creating forms, embedding documents, or altering execution contexts without a clear requirement.

If using custom elements, names must come from registered components controlled by application code. Do not allow clients to generate arbitrary custom element names to trigger unexpected components or behaviors.

### 2.3. Template engines cannot automatically rescue arbitrary tag names

Auto-escaping is generally helpful for data inserted into text nodes or attribute values. However, an expression used to generate a tag name sits in a syntax position. Not all template engines support context-aware escaping for tag names, and even if characters are escaped, the tag name can still be an undesired type.

Do not write templates like:

    <{{ requestedTag }}>{{ content }}</{{ requestedTag }}>

Use static template branches or a component registry instead:

    if style == "heading":
        render fixed heading component
    else if style == "emphasis":
        render fixed emphasis component
    else:
        render fixed paragraph component

Tag names must be structural elements decided by trusted templates or components. User-supplied content must flow through safe text rendering mechanisms.

## 3. Attribute names are structure and can trigger behavior

### 3.1. Attribute names are not text data

Attribute names define how an element behaves. Some attributes hold text or metadata; some accept URLs; some can hold JavaScript, CSS, or nested HTML. Some boolean attributes can enable an element capability simply by being present.

Therefore, letting user data dictate attribute names can produce unintended behavior even when the attribute value is properly encoded.

Example of a risky design:

    const name = request.attributeName;
    element.setAttribute(name, request.value);

An uncontrolled attribute name can select an event handler, resource-loading attribute, form attribute, or attribute with special semantics. HTML attribute encoding does not apply to attribute names in a way that renders them harmless.

### 3.2. Allowlist per element and per attribute

If the application must allow users to configure certain attributes, define allowlists per element type. Do not use a single global list for all tags, because an attribute safe on one element may carry a different meaning or be inappropriate on another.

For example, a content builder might allow:

| Element type | Attributes considered | Conditions |
|---|---|---|
| Paragraph | class, title | class maps to a fixed style list; title is plain text |
| Image | alt, width, height, src | src must pass URL policy; width and height have numeric bounds |
| Link | href, title, rel | href must pass URL policy; rel is decided by application |
| List | class | class comes from allowlist |
| Form element | value, name, required | Permitted only inside defined components with permission checks |

This is an example of categorization, not a default allowlist. Each application must determine which elements and attributes it genuinely needs.

Do not allow `on*` event handler attributes such as `onclick`, `onerror`, `onload`. Do not allow `style` attributes containing arbitrary CSS. Do not allow `srcdoc` to accept user-controlled HTML without an appropriate sandbox and sanitization design. Restrict attributes that control forms or resource loading unless business requirements demand them.

### 3.3. Handling boolean attributes and permission-related attributes

Some attributes operate purely by their presence, such as `disabled`, `autofocus`, or `formnovalidate`. Users should not be permitted to arbitrarily decide all boolean attributes. The presence of an attribute can alter user experience, form submission flows, or browser interactions.

Form-related attributes such as `formaction`, `formmethod`, `formenctype`, and `formtarget` can change where or how data is submitted. They must be decided by application code and endpoint policy, never accepting arbitrary names or values from clients.

Attributes related to permissions or embedded content also need explicit management. For example, `sandbox` on an `iframe` can reduce the privileges of an embedded document, yet misconfiguring `sandbox` can defeat isolation. Do not let input data decide the set of sandbox tokens.

### 3.4. DOM APIs do not make dynamic names safe

APIs such as `setAttribute` and `createElement` help avoid HTML string concatenation, but the names passed into them must still be controlled.

- `createElement` must receive tag names from components or allowlists.
- `setAttribute` must receive fixed attribute names or names allowlisted per element.
- Do not assign untrusted data into event handlers, `style`, `srcdoc`, or attributes with execution semantics.
- For events, use `addEventListener` with callbacks defined in trusted code.
- For text content, use `textContent`.
- For URLs, parse and validate the URL before assigning to the corresponding attribute.

DOM APIs prevent certain string-parsing bugs, but they do not replace HTML semantic controls.

## 4. URLs are a distinct context, not ordinary strings

### 4.1. URLs have structure and can control data flow

A URL can consist of scheme, authority, hostname, port, path, query, and fragment. Each part has its own meaning. The browser or server can use a URL to navigate, load images, submit forms, embed documents, or call an endpoint.

Example:

    https://docs.example.test:443/guide/view?id=42#section

Components:

- Scheme: https
- Hostname: docs.example.test
- Port: 443
- Path: /guide/view
- Query: id=42
- Fragment: section

Do not treat a URL as an arbitrary string and validate it by searching for a substring. Parse the URL into its components, apply policy per component, and use the URL only after verification.

### 4.2. URL encoding is not the same as URL verification

URL component encoding is used to insert data into a URL component without altering the URL's structure. For instance, a search value placed in a query parameter needs to be encoded according to query component rules.

That does not verify whether the URL's scheme, host, or destination is trustworthy. A URL can be properly encoded and still point to a scheme or host the application forbids.

Distinguish between:

- **URL component encoding:** protects the structure of a path or query component when building a URL.
- **URL parsing and validation:** determines which scheme, host, port, and path the URL actually points to.
- **HTML attribute encoding:** protects HTML syntax when the entire URL is placed inside `href`, `src`, or another URL attribute.
- **Redirect policy:** decides whether the application permits redirecting to that destination.
- **Network egress policy:** controls whether the server is permitted to connect to that destination when the server fetches URLs.

One layer does not replace another.

### 4.3. Parse URLs using standard libraries

When receiving a URL from a user, parse it using the platform's URL parser. Do not split URLs manually using `split`, regexes, or prefix checks.

After parsing, validate against policy:

1. Is the scheme in the allowed set?
2. Does the hostname match an allowed domain, if business logic restricts domains?
3. Is the port permitted?
4. Is there a username or password in the authority? If unnecessary, reject it.
5. Is the URL relative or absolute? Which base URL is used to resolve it?
6. Is the path within permitted endpoints or resources?
7. Are there subsequent redirects to out-of-policy destinations?
8. Does the URL contain ambiguous components that the parser or target system interprets differently?

Conceptual example:

    const parsed = new URL(userSuppliedUrl, trustedBaseUrl);

    if (parsed.protocol !== "https:") {
      rejectUrl();
    }

    if (!allowedHosts.has(parsed.hostname)) {
      rejectUrl();
    }

    if (parsed.username !== "" || parsed.password !== "") {
      rejectUrl();
    }

    useUrl(parsed);

This example is illustrative. You must define `trustedBaseUrl` and allowlists per business requirements. If only absolute URLs are accepted, reject relative URLs instead of resolving them automatically. If relative URLs are accepted, resolve against a trusted base and validate the resulting origin.

### 4.4. Do not use substring checks for hostnames

A common bug is checking whether a URL contains the desired domain name. That can accept a spoofed host containing the trusted domain inside another part of the URL.

Conceptual examples:

    https://trusted.example.attacker.invalid/path
    https://attacker.invalid/?next=trusted.example

The fact that the URL string contains `trusted.example` does not prove the hostname is `trusted.example`. Parse the URL and compare the hostname exactly or using carefully defined domain suffix rules.

If subdomains must be allowed, compare along DNS label boundaries. Simply checking whether the string ends with a domain name can mistakenly accept another domain sharing the same text suffix without a proper label separator. Account for lowercase normalization, IDNA, and trailing dots according to parser policy.

### 4.5. Schemes require explicit allowlists

For ordinary navigation links, policy typically permits only HTTPS and possibly HTTP in specific environments or use cases. Other schemes such as `javascript`, `data`, `file`, or custom schemes can lead to unintended behavior depending on context and browser.

Do not use a blocklist of a few known schemes and permit everything else. Allowlist the schemes actually needed. If the product requires `mailto` or `tel`, handle them under a dedicated policy and validate the structure of their values. Do not treat `data` URLs or `file` URLs as ordinary web URLs.

Schemes and representations must be checked after parsing, because whitespace, control characters, percent-encoding, or parser normalization can cause raw string checks not to reflect the effective scheme.

## 5. Combining URL component encoding and HTML attribute encoding

When constructing a URL with dynamic data and then placing that URL into HTML, nested context layers are involved. The order must be kept clear:

1. Construct the URL using a URL builder.
2. Encode individual path segments or query parameters using the appropriate API.
3. Parse and validate the complete URL against scheme, host, and port policies.
4. Insert the verified URL into an HTML attribute using a template engine with attribute auto-escaping or a DOM API.
5. Do not manually HTML-encode before passing into a template that already auto-escapes.

Conceptual example:

    const url = new URL("/search", trustedOrigin);
    url.searchParams.set("q", userSearchTerm);

    if (url.origin !== trustedOrigin) {
      rejectUrl();
    }

    link.href = url.href;
    link.textContent = "View results";

`URLSearchParams` handles encoding of the query parameter. Assigning `link.href` via the DOM API avoids HTML string concatenation. If rendered server-side in a template, the complete URL still needs escaping for the HTML attribute context.

Do not URL-encode an entire URL as a single string when the goal is to construct a structured URL. Doing so encodes the separators for scheme, host, path, and query, breaking the intended URL structure. Conversely, do not merely HTML-encode a URL and assume its internal components were constructed safely.

## 6. URL attributes requiring separate controls

Not all URL-accepting attributes carry the same impact. Determine what the browser or application uses the URL for.

| Attribute | Purpose | Primary controls |
|---|---|---|
| href | Navigation when user opens link | Allowlist scheme, host/origin per policy, validate redirects |
| src | Loads resources such as images or scripts | Allowlist sources, control resource types and loading origins |
| action | Target receiving form submission | Fixed endpoint or strict allowlist |
| formaction | Overrides form submission target for a button | Do not let users choose arbitrarily; check CSRF and endpoints |
| poster | Loads poster image for media | URL policy and source control |
| cite | Document or source reference | Parse URL and apply display policy |
| data | Resource source for object | Restrict or disallow if unnecessary |
| srcset | List of multiple URLs with descriptors | Parse per `srcset` syntax and validate every URL |

Attributes that load scripts, stylesheets, iframes, or objects have greater impact than ordinary text links. If the product does not need to let users choose sources, let the application construct URLs from managed resources. For external resources, use origin allowlists and an appropriate Content Security Policy.

Do not overlook URLs in CSS, SVG, HTML emails, metadata, or other templates. Protecting a single `href` attribute does not prove every URL output point in the application is safe.

## 7. Open redirects and user-supplied URLs

Open redirect occurs when an application allows a user or external actor to cause the application to redirect to an unauthorized destination. This can be used for phishing, bypassing certain authentication-flow checks, or undermining trust in the application's domain.

Do not implement redirects by accepting an arbitrary URL and returning a `Location` header. Prefer:

- Using destination identifiers or selection keys mapped to fixed URLs.
- If a URL must be accepted, parsing and allowlisting scheme, host, and port.
- If only internal redirects are allowed, verifying the resulting origin against a trusted base URL.
- Rejecting protocol-relative forms or ambiguous URLs if they are outside the contract.
- Considering downstream redirect chains if an allowed destination can itself redirect elsewhere.
- Not trusting pre-encoded URLs or client-validated URLs.

A safer pattern is for the client to send a `returnTarget` from a known list, such as `dashboard` or `profile`. The server maps that value to a fixed path. If dynamic paths must be supported, use a URL parser and verify the origin after resolution.

## 8. Server-side URLs and resource fetching risks

When a server fetches a user-supplied URL, risk extends beyond XSS or browser navigation. The server can be tricked into connecting to internal services, metadata endpoints, loopback addresses, or private networks. This class of risk is commonly known as SSRF.

A URL parser and scheme allowlist are a first step, not sufficient on their own. Network-layer controls are also required:

- Allow only necessary schemes and ports.
- Allowlist hostnames or destinations per business requirements.
- Resolve DNS and validate IP addresses against policy before connecting.
- Handle DNS rebinding and changes in resolved addresses between check and connection.
- Block loopback, link-local, private network, and special-use addresses unless required.
- Control redirects; re-validate every destination after each redirect.
- Enforce timeouts, response size limits, and maximum redirect counts.
- Do not send credentials or internal headers to untrusted hosts.
- Enforce egress policies at the network or service runtime layer.

Do not check the hostname once and then let an HTTP client follow redirects without restriction. Every actual connection destination must comply with policy. If a feature only needs to fetch images or documents from specific providers, use a specific host list and restrict permitted content types.

## 9. Rich HTML, sanitizers, and Trusted Types

Some products must allow users to author formatted HTML content. In that case, a sanitizer can permit a specific set of tags and attributes. However, the sanitizer must control tag names, attribute names, and URL values inside attributes.

A sanitizer policy must:

- Allowlist tag names based on display requirements.
- Allowlist attribute names per tag.
- Strip all event-handler attributes.
- Validate URLs in `href`, `src`, and related attributes against scheme/host policy.
- Strip or specially handle `style`, `srcdoc`, SVG, and content involving nested parsers.
- Use a standard HTML parser and a maintained library.
- Test output after browser parsing, not solely the string returned by the sanitizer.

Do not use regexes to filter tags or attributes. Malformed HTML structures, parser DOM recovery behavior, and nested syntax mean regexes cannot substitute for an HTML parser.

Trusted Types can help reduce passing arbitrary strings into dangerous DOM sinks in supporting browsers and applications. Trusted Types policies should grant `TrustedHTML` creation privileges only to a sanitizer or controlled module. Trusted Types is a defense-in-depth layer; it does not independently verify tag names, attribute names, or URL policies.

## 10. Testing and security evidence

Tests must verify both the generated HTML string and the DOM structure after browser parsing. For URLs, verify the parser yields the exact expected scheme, hostname, port, path, and origin.

### 10.1. Testing tag names and attribute names

| Test category | What to verify |
|---|---|
| Tag name from input | Only values mapped in the allowlist create elements |
| Unknown tag name | Rejected or mapped to a safe default component |
| Custom element | Only registered components are permitted to be created |
| Dynamic attribute name | Only attributes allowlisted for the element type are assigned |
| Event handler | No input creates `on*` attributes |
| Style | No arbitrary CSS is concatenated from requests |
| Boolean attributes | Only trusted code decides presence and value |
| DOM structure | No tags or attributes outside the expected schema are generated |

### 10.2. Testing URLs

- Permitted and disallowed schemes.
- Exact hosts, spoofed hosts containing a trusted domain in the string, and subdomains.
- Default ports and out-of-policy ports.
- URLs with `username`/`password` in the authority.
- Relative URLs and protocol-relative URLs.
- URLs with whitespace, control characters, or unusual percent-encoding.
- Unicode hostnames and IDNA.
- URLs that redirect to another destination.
- URLs used in `href`, `src`, `action`, `formaction`, and `srcset`.
- URLs fetched by the server, including DNS resolution results and every redirect step.

Use a standard parser in tests to verify the final value that the browser or HTTP client will use. Do not merely run a regular expression against the raw string.

### 10.3. Testing sanitizers and templates

- Confirm the sanitizer strips tags and attributes outside the allowlist.
- Confirm disallowed URLs are stripped or handled per policy.
- Audit raw HTML helpers and places where auto-escaping is disabled.
- Test data flowing through previews, emails, exports, and admin pages.
- Verify SSR and client-side rendering produce equivalent structures.
- Verify parser or sanitizer library updates do not unexpectedly alter policy.
- Test CSP and Trusted Types if used, and verify no uncontrolled sinks remain.

All test cases must use benign test data in authorized environments. The goal is to prove structure and URL destinations are controlled, without needing to execute code or access real resources.

## 11. Common pitfalls

- **HTML-escaping tag names:** encoding does not turn a user-chosen tag name into an allowed structure.
- **HTML-escaping attribute names:** attribute names are syntax; they must be fixed or allowlisted.
- **Using a single attribute allowlist for all tags:** attribute semantics depend on the element.
- **Trusting `setAttribute` to always be safe:** the API does not decide attribute names or validate URLs.
- **Allowing all schemes except a few banned ones:** allowlist only required schemes.
- **Validating URLs with `startsWith` or `includes`:** display strings do not prove hostname or origin.
- **URL-encoding an entire URL:** breaks scheme, authority, path, and query structure.
- **Only HTML-encoding URLs:** protects attribute syntax but does not verify the destination.
- **Checking only `href`:** misses `src`, `action`, `formaction`, `srcset`, `poster`, and other output points.
- **Trusting internal URLs because of a shared prefix:** must parse origin and verify destination after resolution or redirect.
- **Letting users control event handlers or style:** these are contexts with their own execution semantics.
- **Using regexes to sanitize HTML:** real HTML parsers have behavior more complex than regexes.
- **Trusting a sanitizer without checking its config:** sanitizers require explicit allowlists, updates, and testing.
- **Ignoring SSRF when the server fetches URLs:** URL validation must combine DNS, redirect, and egress controls.
- **Not inspecting the DOM after parsing:** response strings do not fully reflect final browser structure and behavior.

## 12. Review checklist

Before releasing features that generate HTML or accept URLs from users, confirm:

- [ ] Tag names come from fixed components or allowlists.
- [ ] No templates concatenate arbitrary tag names from input data.
- [ ] Attribute names are fixed or allowlisted per element type.
- [ ] User-controlled event handler attributes are disallowed.
- [ ] Arbitrary CSS is not accepted via `style` or similar contexts.
- [ ] Boolean attributes and sensitive form attributes are decided by application code.
- [ ] DOM APIs accept only controlled tags and attributes.
- [ ] URLs are parsed by a standard library, not split with regexes or substring checks.
- [ ] Scheme, hostname, port, origin, and credentials are checked against policy.
- [ ] Relative URLs are resolved against a trusted base and the resulting origin is verified.
- [ ] URL component encoding is applied when constructing individual URL parts.
- [ ] HTML attribute encoding is applied when embedding URLs into HTML.
- [ ] Redirects and server-side resource fetches enforce final-destination controls.
- [ ] Rich HTML is sanitized by a parser with tag, attribute, and URL allowlists.
- [ ] Tests cover DOM, URL parser, redirects, sanitizer, and related rendering paths.
- [ ] Logs and alerts do not unnecessarily store tokens, personal data, or sensitive payloads.

Tag names, attribute names, and URLs each carry distinct structural or behavioral semantics. Let trusted code dictate which elements and attributes are created, use specific allowlists when business logic needs dynamic selection, and parse URLs into components to validate actual destinations. Combining structural selection, semantic validation, and context-aware encoding lets applications display data flexibly while maintaining control over the DOM, navigation, and resource loading.
