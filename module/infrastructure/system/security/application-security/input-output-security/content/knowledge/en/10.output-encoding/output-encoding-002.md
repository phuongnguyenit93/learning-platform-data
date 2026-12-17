# HTML Text Node and Attribute Context

## Objectives

When an application inserts untrusted data into HTML, the browser parses the content according to the document structure. Depending on the insertion point, the same string can be interpreted as displayed text, an attribute value, an attribute name, a URL, JavaScript, or part of markup. Therefore, HTML output encoding must match the exact context at the point of output.

Two common fundamental contexts are **HTML text node** and **HTML attribute value**. A text node contains textual content between tags. An attribute value contains the value of an attribute within an opening tag. The escaping rules for these two locations differ. Using an encoder for the wrong context can break rendering or cause the browser to interpret data as unintended HTML structure.

This lesson explains how to display text safely, how to place data into HTML attributes, the limitations of HTML attribute encoding, and which DOM APIs to use. The material falls within the scope of protecting application input and output data to reduce the risk of XSS, injection, and data leakage through the UI.

After this lesson, learners can:

1. Distinguish an HTML text node from an HTML attribute value.
2. Choose the appropriate encoding for text content and attribute values.
3. Use template engines and safe DOM APIs.
4. Identify attributes with special semantics such as URLs, event handlers, `style`, and `srcdoc`.
5. Avoid double encoding, unnecessary decoding, and dangerous HTML insertion APIs.
6. Test every data output point in the UI and server-rendered templates.

## 1. The HTML parser interprets data by position

HTML is a structured language. The browser does not simply display every character in a response as plain text; it parses markup, recognizes tags, attributes, entities, and special content. When dynamic data is inserted into HTML, the insertion position determines how the parser interprets the characters.

Conceptual example:

    <p>Hello, [displayName]</p>
    <input value="[displayName]">

In the first example, `displayName` is inside the text node of the `p` element. In the second example, `displayName` is inside the `value` attribute value. These two positions have different character handling rules.

It is necessary to distinguish:

- **Text node:** textual content between an opening tag and a closing tag, such as the content of `p`, `span`, `label`, or a heading.
- **Attribute value:** the value of an attribute in an opening tag, such as `value`, `title`, `alt`, `aria-label`, or `data-*`.
- **Attribute name:** the name of an attribute, such as `href`, `class`, or `value`. This is part of the HTML structure and should not come directly from user data.
- **URL-valued attribute:** an attribute whose value is further interpreted as a URL, such as `href`, `src`, `action`, or `formaction`.
- **Executable or parser-specific attribute:** an attribute that can carry code or a sub-language, such as `onclick`, `onerror`, `style`, or `srcdoc`.

HTML text encoding and HTML attribute encoding only address preventing data from becoming HTML syntax in their respective contexts. They do not automatically verify whether a URL is safe, do not sanitize JavaScript, and do not replace sanitization when the product needs to allow rich HTML.

## 2. HTML text node context

### 2.1. Why do text nodes need encoding?

In a text node, characters that have structural meaning in HTML must be represented as character references so the browser displays them as data. At a minimum, an encoder for HTML text must handle:

- Ampersand (`&`), to prevent a string resembling a character reference from being interpreted as an entity by the parser.
- Less-than sign (`<`), because this character can start a tag.
- Greater-than sign (`>`), typically encoded as well to produce consistent output and avoid certain syntactic edge cases.

Single and double quotes do not act as attribute delimiters when they are inside a text node, though general-purpose HTML encoders often encode both. Using the framework's standard HTML text encoder avoids having to manage individual characters manually.

For example: if a display name is a string containing a less-than sign, an ampersand, or quotes, the application must display that name verbatim. Let a template engine with auto-escaping handle values in text nodes, or use a DOM API that creates a text node.

### 2.2. Prefer textContent and text nodes

When manipulating the DOM in the browser, use `textContent` or `createTextNode` to insert data as text:

    const label = document.createElement("span");
    label.textContent = userProvidedName;
    container.appendChild(label);

Or update the text content of an existing element:

    statusElement.textContent = statusMessage;

These APIs create or modify a text node. The browser does not parse the input string as HTML markup. Special characters are rendered as text content.

Avoid using `innerHTML` to display a string that only needs to be treated as text:

    // Safe approach for text nodes:
    messageElement.textContent = userComment;

    // Unsafe with untrusted data:
    messageElement.innerHTML = userComment;

`innerHTML` instructs the browser to parse the string as HTML. If the data contains markup or executable content, direct assignment can cause XSS. Simply checking a few dangerous characters before assignment is not a substitute for `textContent` or a dedicated sanitizer.

### 2.3. Text nodes in server-side templates

Modern template engines generally provide auto-escaping for expressions rendered into an HTML text context. However, the specific framework and syntax must be verified:

- Does regular interpolation syntax automatically escape?
- Is there raw HTML or safe-string syntax that disables escaping?
- Can a helper return HTML already marked as safe?
- Is the value placed in a text node or nested inside another context?
- Is the template reused in HTML emails, web pages, or another document type?

Conceptual example:

    <!-- Use the template engine's interpolation with auto-escaping -->
    <p>{{ userComment }}</p>

The syntax above is only safe if the framework actually applies HTML text escaping at that location. Do not infer behavior solely from bracket appearance. Read the framework documentation, check the configuration, and write tests for templates.

If the product needs to display user-generated rich formatted HTML, text encoding will render the markup as plain text. In that case, an HTML sanitizer with an allowlist of permitted tags, attributes, and URLs must be used. Only after the sanitizer has produced HTML compliant with policy should the corresponding raw HTML rendering mechanism be used. The sanitizer must be maintained and configured for the exact context; do not write one with regular expressions.

## 3. HTML attribute value context

### 3.1. Attribute values have different rules from text nodes

Inside an HTML tag, attribute values are typically enclosed in double quotes or single quotes:

    <input value="[displayName]">
    <button title="[helpText]">Info</button>

In this context, quotes serve to terminate the attribute value. An ampersand can also start a character reference, while a less-than sign and other structural characters can cause unexpected parsing behavior. An encoder for HTML attributes must escape at least the characters that can alter attribute syntax, especially ampersands, delimiter quotes, and less-than signs. In practice, use the framework's standard attribute encoder, which typically encodes both single and double quotes, greater-than signs, and other necessary characters.

Always enclose attribute values in quotes. Do not generate unquoted attributes via string concatenation. Spaces, equals signs, or control characters in an unquoted value can cause the parser to interpret the remainder as another attribute or different structure.

Conceptual example:

    <!-- Dynamic values inside quoted attribute values -->
    <input value="{{ displayName }}">
    <span title="{{ tooltipText }}">Hover to view</span>

This is a safe pattern only when the template engine supports context-aware auto-escaping for attribute values. Do not replace escaping mechanisms by manually concatenating strings into HTML.

### 3.2. Use the right quotes and encoder

If HTML must be serialized manually on the server side, the encoder must match the quoting style:

- For attributes enclosed in double quotes, double-quote characters in the data must be encoded.
- For attributes enclosed in single quotes, single-quote characters in the data must be encoded.
- Ampersands must be encoded to avoid unintended entity interpretation by the parser.
- Less-than signs should be encoded in attribute context.
- A standard encoder with a consistent policy should be used rather than picking a few ad-hoc replacements.

Do not assume a text node encoder is a drop-in replacement for an attribute encoder. A general encoder may encode more characters than the minimum, but what matters is that the library is designed and tested for the target context.

Do not encode data multiple times. If a template engine already auto-escapes values, do not call an HTML encoder again before passing data into the template. Double encoding can cause users to see entity strings instead of original characters, while making it harder for processing layers to tell what form the data is in.

### 3.3. Attribute names must be fixed structure

Do not let user data determine attribute names. For example, do not build an HTML string by concatenating arbitrary attribute names from a request:

    // Do not build attribute names from user data.
    const attributeName = requestValue;
    element.setAttribute(attributeName, value);

A dynamic attribute name can alter how the browser handles the element. If business logic requires choosing among several attributes, map the input value to an allowlist of fixed attribute names on the server or in application code. Do not accept arbitrary attribute names.

Similarly, do not allow users to supply tag names or a markup snippet and insert it directly. If a flexible UI builder is needed, use a defined data schema, permitted components, and allowlisted attributes.

## 4. Using safe DOM APIs for attributes

### 4.1. setAttribute with fixed attribute names

When assigning a regular data attribute in JavaScript, `setAttribute` can be used with a fixed attribute name:

    const link = document.createElement("a");
    link.setAttribute("title", userProvidedTitle);
    link.textContent = userProvidedLabel;

The browser receives the value as an attribute via the DOM API; the application does not need to HTML-encode the string manually before calling `setAttribute`. When serializing the DOM to HTML, the browser handles the appropriate representation.

However, `setAttribute` does not make every attribute safe. The attribute name and semantics still matter. Do not place untrusted data into event handler attributes such as `onclick` or `onerror`, or into attributes capable of executing content. Do not assign an uncontrolled string to `style` or `srcdoc`.

### 4.2. Use specialized properties when appropriate

For certain attributes, DOM properties are clearer in intent and less error-prone:

    input.value = userProvidedValue;
    image.alt = userProvidedDescription;
    element.title = helpText;

For displayed content, `textContent` remains the appropriate choice. Using specialized APIs makes it clear whether data is being used as a form value, an image description, or text content.

Untrusted data should not be assigned to `innerHTML`, `outerHTML`, `insertAdjacentHTML`, or `document.write`. If structure needs to be built, create elements using `createElement`, assign fixed attributes via appropriate properties or `setAttribute`, and add text nodes via `textContent`.

### 4.3. setAttribute does not replace semantic validation

For example, `setAttribute("href", value)` sets the value of `href`, but it does not verify whether the URL uses an allowed scheme or points to a trusted domain. If the value is a user-controlled URL, you must:

1. Parse it using a standard URL parser.
2. Check allowed schemes, typically only HTTPS or a defined set of business schemes.
3. Check the hostname or destination against policy if the link must belong to allowed domains.
4. Construct the URL using a URL builder when combining queries or paths.
5. Assign the verified value to `href`.
6. Still let the framework or DOM API handle setting the attribute value.

Do not use HTML attribute encoding as a substitute for URL validation. The two protection layers serve different goals.

## 5. Attributes that require special handling

HTML attribute context is a broad group, but not all attributes contain only plain text. Some attributes have their own parser or semantics. HTML attribute encoding is insufficient to protect these nested contexts.

| Attribute group | Examples | Required controls |
|---|---|---|
| Plain text | `title`, `alt`, `aria-label`, `value`, `data-*` | Context-appropriate attribute encoding or safe DOM properties/APIs |
| URL | `href`, `src`, `action`, `formaction` | Parse URL, allowlist scheme/host, encode individual URL components when building, then handle HTML attribute context |
| Event handler | `onclick`, `onerror`, `onload` | Do not insert untrusted data; attach events with `addEventListener` and fixed functions |
| CSS | `style` | Do not concatenate CSS from untrusted data; use specific properties and value allowlists |
| Nested HTML | `srcdoc` | Avoid accepting untrusted HTML; if rich content is needed, sanitize per policy and isolate appropriately |
| Multi-URL sources | `srcset` | Use a parser or builder following `srcset` syntax, validate each URL and each descriptor |

### 5.1. URL-valued attributes

Attributes such as `href`, `src`, `action`, and `formaction` can cause the browser to navigate or load resources. HTML attribute encoding only protects the syntax of the value inside the tag. It does not prevent a URL with a disallowed scheme.

For example, a string can be properly encoded to sit inside an `href` attribute and still be an unsafe URL. Therefore, validate the URL after parsing and apply a scheme allowlist. If only HTTPS links are accepted, reject other schemes according to policy. If only specific hosts are permitted, compare the parsed hostname rather than using substring checks.

When a URL has dynamic query parameters or path segments, encode each component using a URL builder. Then, when placing the full URL into an HTML attribute in a server-side template, the template engine must continue to apply attribute escaping. These are two distinct layers: URL component encoding preserves the URL structure; HTML attribute encoding preserves the HTML document structure.

For links opening in a new tab with `target="_blank"`, set `rel="noopener noreferrer"` according to policy to prevent the destination page from controlling the opener window context and to limit referrer leakage where appropriate.

### 5.2. Event handler attributes

Do not place user data into `onclick`, `onerror`, or other `on*` attributes. These attributes contain a JavaScript context. HTML attribute encoding does not turn a piece of JavaScript into safe data; it only handles the HTML syntax of the attribute value.

Instead, attach event listeners in application code:

    button.addEventListener("click", handleButtonClick);

The `handleButtonClick` function should be defined in trusted code. Input data can be read as data values and processed via safe APIs, never converted into executable code using `eval` or `Function`.

### 5.3. style and CSS context

Do not concatenate untrusted data into the `style` attribute or a CSS snippet. CSS has its own syntax and resource-loading capabilities. HTML attribute escaping does not replace CSS encoding or CSS value validation.

If users need to choose a color, size, or presentation option, map the selection to a supported set of values, then assign it via the appropriate DOM style property. For example, select a color from a fixed list rather than accepting an arbitrary CSS string.

### 5.4. srcdoc and nested HTML

`srcdoc` takes an HTML document to display inside an iframe. This is an HTML context nested inside an attribute context. Attribute-encoding the string alone is not sufficient to make the inner HTML content safe.

Prefer not accepting arbitrary HTML into `srcdoc`. If the product requires rich HTML content, use a strictly configured HTML sanitizer, consider iframe sandboxing with minimal privileges, and control content sources. Do not treat iframe sandboxing as a reason to skip sanitization or source validation.

## 6. Template engines, auto-escaping, and dangerous shortcuts

Auto-escaping is an important mechanism, but it is effective only when the template engine knows the target context and is not disabled. Review the following:

- Are normal expressions in text nodes and attribute values escaped automatically?
- Does the framework provide context-aware escaping or only a single generic HTML encoder?
- Is there a helper that marks content as `safe` or `raw`?
- Are there directives equivalent to raw HTML, unescaped interpolation, or `dangerouslySetInnerHTML`?
- Do templates concatenate HTML fragments built across multiple layers?
- Can a component receive already-encoded data from another component and encode it again?
- Do SSR and client-side rendering apply the same rules?

A shortcut such as marking a string as safe HTML often defeats auto-escaping protection. Only use it when the value is generated from trusted content or has passed through a dedicated sanitizer with an appropriate allowlist. You must understand the sanitizer's scope and where the output is inserted.

Do not assume a template is safe simply because the framework is modern. Some frameworks escape interpolation in text nodes but have different rules for attributes, raw HTML, or special bindings. Use official syntax and verify the framework version.

## 7. Avoiding encoding at the wrong time and double encoding

Store business data in canonical form; do not HTML-encode it upon receipt or before saving to the database. The same value may be used across multiple contexts:

- Displayed as a text node.
- Displayed in `title` or `aria-label`.
- Returned via a JSON API.
- Inserted into an HTML email.
- Written to structured logs.

Each destination requires its own handling. If stored HTML-encoded and later auto-escaped again by a template engine, users may see entities as literal text. If the application HTML-decodes data to fix display issues, it may inadvertently recreate structural characters and introduce a vulnerability at another output point.

Recommended workflow:

    Receive data
        |
        v
    Parse and validate against contract
        |
        v
    Store business domain value in canonical form
        |
        +------> HTML text node: HTML text escaping
        |
        +------> HTML attribute: attribute escaping
        |
        +------> URL: validate URL + encode components + attribute escaping if embedded in HTML
        |
        +------> JSON: JSON serializer
        |
        +------> Log: structured logging + redaction

Do not use one generic escape function for every destination. Do not decode a value solely for display. Do not pass ambiguous states like "cleaned" or "encoded" without documenting which context it was processed for.

## 8. Comprehensive example: user profile page

Suppose a profile page displays a user's name, email, avatar image, and a user-supplied website link.

### 8.1. Name and email in text nodes

Name and email are displayed as text. Use template auto-escaping or `textContent`:

    nameElement.textContent = profile.displayName;
    emailElement.textContent = profile.email;

Neither HTML decoding nor a sanitizer is needed because the requirement is plain text. If a name contains characters with meaning in HTML, it is still rendered as text.

### 8.2. Values in attributes

If the email is placed in an input's `value` attribute or the name is placed in `title`, use a template engine with attribute escaping or a DOM property:

    emailInput.value = profile.email;
    profileImage.alt = profile.displayName;

Do not concatenate strings to build HTML tags. Do not take attribute names from profile data.

### 8.3. Website link

The website is a user-supplied URL. Parse the URL, accept only permitted schemes according to policy, and validate the host if needed. After verification, assign it to the `href` attribute via a DOM API or template engine. When rendering server-side, the URL value still needs attribute escaping.

Do not treat an HTML-escaped string as a valid URL. Do not use substring matching to verify the host; parse the URL and compare the exact hostname against policy.

### 8.4. Avatar image

The image can use a URL from server-managed storage. Prefer using a file ID or a server-generated URL. If accepting external URLs, enforce a scheme/host allowlist and resource-loading policy. The `alt` value must be handled as an attribute value. Do not put data into the `onerror` attribute to handle image errors; use `addEventListener` with a trusted callback.

## 9. Testing HTML text and attribute contexts

Testing must confirm that data renders properly as text and does not alter DOM structure. Visually inspecting response strings alone is insufficient; verify the DOM after browser parsing.

### 9.1. Test dataset

| Test data | Expected text node | Expected attribute value |
|---|---|---|
| Ampersand | Displayed literally | Attribute value preserved |
| Less-than and greater-than signs | Displayed as characters | Does not create extra tags or structure |
| Double quote | Displayed literally | Does not terminate a quoted attribute |
| Single quote | Displayed literally | Does not terminate a single-quoted attribute |
| HTML-entity-like string | Displays exact original content | Not altered unexpectedly by the parser |
| Unicode and combining marks | Displayed per field rules | Value preserved per contract |
| Empty or very long string | Does not break page structure | Does not break layout or exceed limits |

Test data should include characters meaningful to the HTML parser, quotes, ampersands, Unicode, and length boundary cases. Use harmless test values; executing code in the browser is not required to prove the encoder works correctly.

### 9.2. Testing text nodes

- Confirm the content is created as a text node without generating unexpected elements.
- Check that `textContent` or `innerText` holds the expected value.
- Confirm structural characters are rendered as text.
- Check all templates, previews, HTML emails, and admin pages sharing the same data.
- Verify there are no raw HTML rendering paths outside policy.

### 9.3. Testing attribute values

- Confirm the attribute remains a single attribute and its value is preserved.
- Check that quotes do not create additional attributes or alter tag structure.
- Confirm attribute names are always fixed values or selected from an allowlist.
- For `href`, `src`, `action`, and `formaction`, validate the scheme and host using a URL parser.
- For event handlers, `style`, and `srcdoc`, confirm data is not assigned directly.
- Verify both SSR HTML and the post-hydration DOM if the application uses server-side rendering.

### 9.4. Regression testing and code review

Every discovered XSS or context-mismatch bug needs a regression test at the exact data output point. Code reviews should inspect sinks such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, raw template directives, and `setAttribute` on attributes with special semantics.

Tests must run with framework and configuration settings close to production. When upgrading a template engine, sanitizer, or UI library, recheck auto-escaping behavior and helpers that mark content as safe.

## 10. Common mistakes

- **Using a text encoder for all contexts:** text nodes and attribute values have different rules; URLs, JavaScript, and CSS have distinct semantics as well.
- **Unquoted attributes:** unquoted dynamic values can alter tag structure.
- **Letting users control attribute names:** attribute names are structural and must be fixed or allowlisted.
- **Assuming `setAttribute` is always safe:** it does not validate URL schemes and does not make event handlers, `style`, or `srcdoc` safe.
- **Using `innerHTML` to display text:** the browser parses the data as markup.
- **Using HTML attribute encoding for `href`:** encoding does not replace URL validation.
- **Putting data into `onclick`:** this is a JavaScript context; use `addEventListener` with a trusted function.
- **Concatenating data into `style`:** CSS has its own syntax; use properties and value allowlists.
- **Blindly trusting auto-escaping:** raw helpers, safe markers, or configuration may disable protection.
- **Encoding before storage:** causes double encoding and makes it hard to reuse the same data across multiple destinations.
- **Decoding entities to fix display:** can recreate structural characters and introduce bugs at later output points.
- **Inspecting only raw responses:** verify the DOM actually constructed by the browser.
- **Sanitizing with regex:** HTML has complex syntax; use a maintained parser and sanitizer.

## 11. Review checklist

Before shipping a template or UI component to production, confirm:

- [ ] Every dynamic value is classified by output position: text node, attribute value, or nested context.
- [ ] Text nodes use verified auto-escaping or `textContent`/`createTextNode`.
- [ ] Attribute values are always quoted and use attribute escaping or an appropriate DOM API.
- [ ] Attribute names and tag names are not taken arbitrarily from user data.
- [ ] `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and `document.write` are not used for untrusted data.
- [ ] Data is not placed into event handler attributes.
- [ ] CSS values are mapped through properties and allowlists, without arbitrary CSS concatenation.
- [ ] URL-valued attributes are parsed and checked for scheme/host before assignment.
- [ ] URL component encoding and HTML attribute encoding are applied in the proper order when a URL is embedded in HTML.
- [ ] `srcdoc` and rich HTML are handled under dedicated policy, with an appropriate sanitizer if needed.
- [ ] Data is stored in canonical form, not HTML-encoded prior to storage.
- [ ] No double-encoding or arbitrary HTML-decoding occurs.
- [ ] SSR and client-side rendering behave consistently.
- [ ] Tests confirm DOM structure, `textContent`, and attribute values with boundary characters.
- [ ] Raw/safe helpers and points where auto-escaping is disabled are explicitly reviewed.

HTML text nodes and attribute values are two distinct contexts, so data must be handled according to the actual position where it is placed. Use `textContent` or text nodes for text, use attribute escaping or DOM APIs with fixed attribute names for attribute values, and perform dedicated checks on attributes carrying URLs, JavaScript, CSS, or nested HTML. When an application encodes properly at the point of output and tests the actual DOM, valid data renders completely without being interpreted by the browser as unintended structure.
