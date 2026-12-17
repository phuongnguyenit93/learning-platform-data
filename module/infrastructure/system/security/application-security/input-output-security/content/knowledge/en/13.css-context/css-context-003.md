# Style Attributes and Dynamic Stylesheets

## Objectives

CSS is a language with its own syntax and capabilities. When an application places untrusted data into a style attribute, a style tag, or a dynamically generated stylesheet, the browser parses that data as CSS. Therefore, HTML-escaping a string is not enough to protect a CSS context. A string may avoid breaking HTML structure while still altering CSS declarations, selectors, or resource-loading rules.

Two common locations are:

- **Style attribute:** a list of CSS declarations attached directly to an HTML element, such as the style attribute.
- **Dynamic stylesheet:** CSS rules created or updated in a style tag, external stylesheet, CSSOM, or constructable stylesheet.

Both require controls aligned with CSS semantics. A style attribute typically contains a list of declarations; a stylesheet also contains selectors, rules, at-rules, and nested blocks. How they are constructed and controlled therefore differs.

This lesson belongs to the scope of protecting untrusted data entering and leaving the application. The content explains how to prevent CSS injection, how to use DOM/CSSOM APIs safely, how to build dynamic stylesheets from trusted templates, how to control CSS values and resource-loading URLs, as well as testing and defense-in-depth measures.

After this lesson, learners can:

1. Distinguish HTML attribute context from CSS declaration context.
2. Identify risks when user data enters a style attribute or stylesheet.
3. Use CSS properties and CSSOM APIs with controlled property names, selectors, and values.
4. Design allowlists by property and value type instead of accepting arbitrary CSS.
5. Handle URLs in CSS and prevent out-of-policy resource loading.
6. Use design tokens, fixed classes, and structured dynamic stylesheets.
7. Test CSSOM, computed styles, network requests, and related rendering paths.

## 1. CSS is a separate context

### 1.1. The browser parses CSS according to its grammar

CSS is not a plain text string. The parser recognizes selectors, property names, colons, values, semicolons, curly braces, functions, at-rules, and other constructs. These parts determine which elements are matched, which display styles are applied, and which resources may be loaded.

Example:

    <div class="profile-card" style="color: navy; margin-top: 8px">
      Profile content
    </div>

In this example:

- The HTML parser creates the div element and reads class and style as attribute names.
- The value of class is data used for selector matching.
- The value of style is passed to the CSS parser as a declaration list.
- The properties color and margin-top determine presentation.

When dynamic data is placed inside style, the application is placing data into CSS grammar. When data is placed inside a style tag or stylesheet, it can affect selectors and rule structure. Encoding for HTML attribute context only protects attribute boundaries in HTML; it does not ensure the inner CSS carries only permitted semantics.

### 1.2. Distinguishing context layers

| Location | Receiving parser or semantics | Controls to consider |
|---|---|---|
| Text node content | HTML parser in text context | HTML text encoding or textContent |
| Regular attribute value | HTML parser in attribute context | Attribute encoding or DOM property |
| Style attribute value | CSS declaration parser inside an HTML attribute | Control CSS properties and values; add HTML attribute handling when rendering HTML |
| Style tag content | HTML raw-text handling then CSS stylesheet parser | Do not interpolate untrusted CSS; create rules via CSSOM or explicit policy |
| External stylesheet | CSS parser for stylesheet resources | Control file source, content, write permissions, and cache |
| Dynamic selector | CSS selector parser | Use fixed selectors or escape exact identifier and allowlist |
| URL value in CSS | CSS parser and URL/resource loader | URL policy, source loading control, and egress |

There is no universal escape function for all these rows. You must know which parser data enters and the exact position in the grammar.

### 1.3. What can CSS injection cause?

CSS injection is not synonymous with JavaScript injection, but it can still create security and business consequences:

- Altering the UI to spoof buttons, warnings, statuses, or important content.
- Obscuring information, distorting layout order or presentation so users act mistakenly.
- Triggering requests to load images, fonts, or resources from unexpected hosts.
- Disclosing partial information through resource-loading behavior dependent on page state, if the application has suitable data and selectors.
- Causing browser resource exhaustion via large stylesheets, complex selectors, or repeated rules.
- Breaking UI for other users if CSS is stored and reused in admin pages or shared content.

The severity depends on where CSS is applied, who has permission to submit content, which pages display it, and browser resource policies. Risk should not be evaluated solely by asking whether CSS executes JavaScript.

## 2. Style attributes and CSS declaration context

### 2.1. A style attribute contains a CSS declaration list

A style attribute takes the form of a declaration list consisting of properties and values, separated by colons and semicolons. It is not an arbitrary text attribute. Its value is parsed by the browser according to CSS syntax.

Example:

    <div style="color: navy; padding: 12px">
      Information
    </div>

If an application concatenates a user-submitted string into a style attribute, data can alter declarations or create additional declarations. HTML attribute encoding can prevent quotes from terminating the attribute, but it does not prevent data from becoming an out-of-policy property or CSS function.

Do not accept an arbitrary style string from an API, form, or database and assign it to an element. Accept structured data, such as a color code, a font-size tier, or an alignment choice; then map each field to a fixed property and set of allowed values.

### 2.2. Do not use cssText for untrusted data

CSSStyleDeclaration has the cssText property representing the full declaration list. Assigning an untrusted string to cssText causes the browser to parse that string as CSS declarations.

    // Do not assign an entire user-supplied CSS string:
    element.style.cssText = userSuppliedStyle;

Similarly, avoid building a style attribute by string concatenation:

    // Do not build CSS from arbitrary concatenated strings:
    element.setAttribute("style", "color: " + userColor);

These patterns hand control over CSS grammar to input data. Even if the browser drops invalid declarations, the parser can still accept declarations that are syntactically valid yet exceed product policy.

### 2.3. Use specific properties with validated values

When dynamic styling is needed, prefer DOM style properties with fixed names:

    element.style.color = approvedColor;
    element.style.marginTop = approvedSpacing;

Or use setProperty with a fixed property name:

    element.style.setProperty("color", approvedColor);
    element.style.setProperty("--card-gap", approvedGap);

This API lets the application update only the chosen property. However, it does not replace value validation. A value valid under CSS grammar can still violate policy, for example a property capable of loading a URL or obscuring the UI.

Do not take property names directly from the client. If a user chooses an option, map the option key to a fixed property name in application code. Do not allow users to send an arbitrary object and iterate over its keys calling setProperty for every field.

### 2.4. Validate values by property type

Each property has its own grammar and valid value range. Validation should follow the data type:

| Value type | Business example | Appropriate control |
|---|---|---|
| Color | Background color, text color | Map token names or color codes via parser and allowlist |
| Size | Spacing, width | Parse finite number, min/max bounds, unit chosen by application |
| Quantity | Opacity, z-index | Parse exact numeric type, bound valid range |
| Alignment | text-align, display | Enum allowlist such as start, center, end |
| Font | font-family, font-weight | Choose from supported font families and weights |
| URL/resource | background-image, cursor | Do not accept arbitrary URLs; use managed assets or dedicated URL policy |
| Custom property | --theme-color, --card-gap | Allow only defined variable names and corresponding value types |

For numbers, reject NaN, Infinity, overly large values, out-of-policy units, and strings with unparsed trailing characters. For colors, prefer design tokens such as primary, muted, or warning and map them to fixed CSS values. For enums, use allowlists rather than blacklist string checks.

A CSS parser can confirm a value is syntactically valid, but it does not understand application business rules. Validation must decide which values are permitted for each property.

## 3. Designing UI data with design tokens and classes

### 3.1. Prefer token selection over free-form CSS

If users need to customize appearance, the API should accept structured selections:

    {
      "theme": "ocean",
      "density": "compact",
      "alignment": "center"
    }

The server validates the enums and maps them to fixed classes or tokens:

    const themes = {
      ocean: "theme-ocean",
      forest: "theme-forest",
      neutral: "theme-neutral"
    };

    const className = themes[requestedTheme] || themes.neutral;
    element.classList.add(className);

CSS is defined in a trusted stylesheet:

    .theme-ocean {
      --accent-color: #145a7a;
    }

    .theme-forest {
      --accent-color: #245c42;
    }

This approach keeps structure and properties in reviewed code. Users choose a state supported by the product rather than submitting arbitrary CSS syntax.

### 3.2. Use classList instead of concatenating class strings

When data determines presentation state, map it to a fixed class and use classList:

    element.classList.add("is-highlighted");
    element.classList.toggle("is-compact", compactMode);

Do not concatenate arbitrary data into a class string if that string is used in selectors or can affect other components. Class names are not CSS values, yet they are still part of the structure consumed by stylesheets.

If dynamic identifiers are needed, consider using internal identifiers and mapping them to registered classes. CSS.escape only escapes an identifier when building a selector; it does not verify whether that class is permitted.

### 3.3. Separate business data from CSS representation

Do not store an encoded CSS string as business data. Store domain values such as verified color codes, unitized quantities, or enum choices. When rendering, convert those values into appropriate classes or properties.

For example, store spacing as an integer in design units. The application can check the allowed range and then construct pixel or rem values according to a fixed rule. This avoids each client interpreting CSS strings independently and makes design system changes possible without modifying stored data.

## 4. Dynamic stylesheets and CSS rule context

### 4.1. Stylesheets have more structure than style attributes

A stylesheet can contain:

- Selectors determining which elements are matched.
- Rules with one or more declarations.
- At-rules such as media, supports, font-face, keyframes, or import.
- Nested selectors in modern CSS syntax.
- Functions and URLs capable of triggering resource loads.
- Custom properties and values substituted at style computation time.

Thus, a dynamic stylesheet exposes a larger grammar surface than a style attribute. If untrusted data is interpolated into an entire rule, it can affect selectors, properties, values, or rule structure.

Do not construct stylesheets by concatenating user data into a free-form CSS template. Do not let clients send raw CSS and append it directly to a style tag or shared CSS file.

### 4.2. Keep selectors and rule structures fixed

If dynamic rules must be created, selectors and rule structures should come from trusted code. Input data should only fill validated values.

A better pattern is to create a static rule via CSSOM and then set declarations via CSSStyleDeclaration:

    const sheet = document.styleSheets[0];
    const index = sheet.insertRule(".profile-theme { }", sheet.cssRules.length);
    const rule = sheet.cssRules[index];

    rule.style.setProperty("color", approvedColor);
    rule.style.setProperty("padding", approvedPadding);

The string passed to insertRule in this example is a fixed selector and empty rule defined by the application. Dynamic values are assigned via the property API after validation. Do not replace the selector or entire rule with a user-submitted string.

If using constructable stylesheets, CSSStyleSheet.replaceSync or replace, the input content is still parsed by the CSS parser as a stylesheet. Only pass content generated from trusted templates and controlled data; do not treat CSSOM APIs as sanitizers.

### 4.3. Avoid interpolating data into selectors

A selector determines which elements receive a rule. Do not allow users to supply arbitrary selectors if they do not need that capability. Broad selectors can affect the entire page, alter the UI of other components, or cause expensive style queries.

If an element needs to be selected, use an ID or class managed by the application. If an identifier must come from data, CSS.escape can help represent a valid identifier in a selector:

    const selector = "." + CSS.escape(approvedClassToken);
    const element = document.querySelector(selector);

CSS.escape only escapes a CSS identifier. It does not escape a complete selector, does not handle declaration values, does not validate URLs, and does not replace an allowlist. You must still confirm the value belongs to the set of identifiers permitted by the application.

### 4.4. Do not accept arbitrary at-rules or entire stylesheets

At-rules can change how resources, fonts, animations, media conditions, or style scopes are loaded or applied. Do not let user data create @import, @font-face, @keyframes, @namespace, or other rules unless the product has a specific design and controls for them.

If animations need configuration, provide a choice of predefined animation names and bounded parameters. If font selection is needed, use bundled fonts or fonts hosted from a trusted source. Do not let users create rules capable of loading arbitrary resources.

## 5. URLs and resource loading in CSS

### 5.1. CSS can load resources

Certain CSS values can reference external resources, such as background-image, cursor, font-face sources, and functions like url() or image-set(). When the browser applies the style, it may send a request to fetch that resource.

This introduces specific risks:

- The browser may contact out-of-policy hosts.
- Requests may disclose IP addresses, access timestamps, or viewer metadata.
- External resources may track users or change the loaded content.
- If the server processes CSS or fetches resources on behalf of the client, internal network access risks can arise.
- URLs in stylesheets can trigger additional requests even when the user does not actively click a link.

Do not accept arbitrary CSS strings containing URLs. For background images or fonts, prefer server-managed asset IDs mapped to controlled internal URLs.

### 5.2. If the business case requires URLs in CSS

If there is a genuine need to allow resource URLs, handle them as a dedicated URL field:

1. Parse the URL using a standard library.
2. Specify absolute or relative URLs per contract.
3. Allowlist permitted schemes, hostnames, ports, and origins.
4. For internal resources, map asset IDs to server-generated URLs.
5. For external resources, apply appropriate host policies and redirect controls.
6. Insert the URL into CSS via a structured builder or API; avoid string concatenation into CSS grammar.
7. Limit resource types, sizes, and fetch timeouts where the system has control.

URL validation does not replace CSS value validation. Conversely, a CSS parser accepting a url() value does not prove the fetch destination is safe.

### 5.3. Distinguish CSS URLs from URLs in HTML

A URL can appear in href, src, or CSS url(). Each position has its own parser and policy:

- In href or src, the value passes through HTML attribute context and is then interpreted as a URL.
- In CSS url(), the value passes through CSS grammar and is then handled by the resource loader.
- When a URL is built from dynamic paths or queries, each URL component must be encoded.
- When CSS is embedded in HTML, HTML boundaries of the style tag or style attribute must also be considered.

Do not use an HTML attribute encoder to encode CSS url(). Do not use CSS.escape to encode URLs. Do not use a URL component encoder to construct a complete CSS declaration.

## 6. Style attributes in HTML and style tags

### 6.1. HTML attribute encoding only protects the outer layer

When the server renders:

    <div style="color: [dynamicValue]">Content</div>

There are two layers to consider:

1. HTML attribute context: quotes or structural characters must not be allowed to terminate the attribute.
2. CSS declaration context: the color value must be a color accepted by policy.

Attribute encoding protects the outer HTML syntax but does not restrict the inner CSS semantics. If dynamicValue is an uncontrolled CSS string, the browser can still parse it as a declaration list or a value with other functions.

Do not accept raw style strings from users just because a template engine provides auto-escaping. Validate the value type, assign via DOM properties, or render a CSS value generated from structured data and an allowlist.

### 6.2. Style tag content is raw text in HTML

The content of a style tag is processed by the HTML parser under raw-text element rules before being passed to the CSS parser. Therefore, HTML-escaping content like a text node does not produce a valid and safe stylesheet. A string can affect how the HTML parser identifies the end of the style element before the CSS parser receives the remaining content.

Do not interpolate untrusted CSS directly into:

    <style>
      /* CSS controlled by the application */
    </style>

If dynamic styling is required, create rules via CSSOM with fixed selectors and validated declaration values, or serve stylesheets generated from controlled data through a separate pipeline. Do not use HTML entity encoding as a CSS sanitization measure.

### 6.3. Server-generated CSS files

Some systems generate separate stylesheets for tenants, themes, or reports. In doing so, you must:

- Generate only from a structured data schema and property allowlist.
- Not accept raw CSS from clients unless the product has a specialized CSS editor with a thoroughly evaluated sandbox and sanitizer.
- Set Content-Type to text/css and an appropriate charset.
- Prevent one tenant's content from being written into a stylesheet shared by other tenants.
- Separate read and write permissions; do not let users modify application CSS files or privileged static files.
- Key caches appropriately by tenant, theme version, and access rights.
- Limit stylesheet size, rule count, and complexity.
- Perform parser testing and change review before release when stylesheets have broad impact.

CSS files hosted on the same origin may carry different access rights and impacts compared to external resources. Classify stylesheets by source, permissions, and where they are embedded.

## 7. CSS custom properties and dynamic variables

Custom properties such as --accent-color or --panel-gap help build structured themes. However, they still hold a CSS token stream and can be used across multiple properties via var(). Custom properties should not be treated as safe plain-text fields.

Safe design:

- Define custom property names in a trusted stylesheet.
- Allow only the required set of variable names.
- Define the expected value type for each variable, such as color, number, or spacing.
- Validate the value before calling style.setProperty.
- Do not let users create arbitrary variables and reference them in sensitive properties.
- Avoid putting untrusted URLs into custom properties used inside url() or resource-loading properties.

Example:

    const themeColors = {
      ocean: "#145a7a",
      forest: "#245c42",
      neutral: "#4b5563"
    };

    const color = themeColors[requestedTheme] || themeColors.neutral;
    root.style.setProperty("--accent-color", color);

Fixed variable names and allowlisted values keep grammar and semantics within the application's control.

## 8. CSS parsers, sanitizers, and regex limits

CSS has a complex grammar with functions, escape sequences, comments, strings, nested rules, and at-rules. Hand-written regexes struggle to replicate how browsers parse CSS and easily miss equivalent representations.

If the product needs to accept user-generated CSS, a dedicated design is required:

- Use a specialized, maintained, and explicitly configured CSS parser or sanitizer.
- Parse into rule and declaration structures rather than modifying strings with regex.
- Allowlist selectors, properties, and rule types.
- Define valid value types for each property.
- Strip or control url(), @import, font sources, and resource-loading origins.
- Limit rule count, nesting depth, length, selector count, and output size.
- Disallow rules affecting UI areas outside the scope the user is permitted to customize.
- Test output using browsers or a CSS parser compatible with the deployment environment.

An HTML sanitizer does not automatically sanitize CSS. A CSS sanitizer also does not replace URL validation, authorization, or resource-origin controls. If a library permits CSS declarations, you must understand precisely how it handles style attributes, style tags, selectors, and URLs.

## 9. Content Security Policy and defense-in-depth layers

Content Security Policy (CSP) can restrict stylesheet sources and how styles are applied. Directives such as style-src, style-src-elem, and style-src-attr can be used depending on browser support and application policy.

Keep in mind:

- CSP is a defense-in-depth layer; it does not replace property allowlists and value validation.
- style-src policies can have fallback behavior across directives; verify actual configuration.
- Nonces and hashes suit controlled inline style elements; they do not make an arbitrary CSS string safe.
- Allowing inline styles can weaken policy effectiveness; open exceptions only for clear reasons.
- CSP reports help identify violations, but do not prove all CSS injections have been prevented.
- Test CSP on pages with themes, dynamic components, email previews, and admin pages.

Some applications may use iframe sandboxing or separate origins for user-customized content. This is an architectural choice requiring review of access rights, inter-frame communication, and resource origins. Sandboxing should not be used as a reason to skip CSS controls.

## 10. Access control and blast radius

Dynamic CSS is often stored per user, group, tenant, or application-wide. Storage and rendering scope determine who can be affected.

Determine:

- Who has permission to modify themes or style settings?
- Can one user modify another user's styles?
- Is CSS rendered on public pages, admin pages, or both?
- Is a stylesheet shared across multiple tenants?
- Do viewers have permission to load resources referenced by the CSS?
- Can classes or selectors be modified so CSS affects out-of-scope components?
- Are themes cached or shared via a CDN?

Enforce server-side authorization when creating, updating, or reading theme configurations. Do not rely on the UI displaying only certain choices. If CSS is shared, verify permissions on the theme object and separate namespaces by tenant or application.

A CSS flaw on an admin page can have higher impact than the same flaw on a personal profile page, because admin pages can display sensitive data or contain privileged actions. Evaluate impact based on where the stylesheet is applied and who can view it.

## 11. Testing style attributes and dynamic stylesheets

Testing must verify syntax, computed style values, and side effects such as resource loading. A string accepted by the CSS parser does not necessarily comply with application policy.

### 11.1. Testing style attributes

- Only allowlisted properties are updated.
- Property names do not come directly from requests.
- Numeric values are rejected if non-finite or out of range.
- Units are generated solely from trusted code.
- Out-of-list enum values are rejected or mapped to a safe default.
- No arbitrary CSS strings enter cssText or style attributes.
- Values containing disallowed functions or URLs are rejected.
- HTML attribute encoding and CSS value validation are tested as two separate layers.

Inspect computed styles to confirm the browser applies the intended values. Also inspect the DOM to ensure data does not add extra attributes or alter element structure.

### 11.2. Testing dynamic stylesheets

- Selectors and rule structures come from trusted templates.
- No input data is interpolated into arbitrary selectors or at-rules.
- insertRule only accepts predefined static rules.
- Declaration values are set via CSSOM after validation.
- No out-of-policy @import or resource URLs exist.
- Rule count, stylesheet length, and selector complexity remain within limits.
- CSS generated for a tenant or user does not affect other scopes.
- Caching does not serve one tenant's stylesheet to another tenant.

### 11.3. Testing network and resource loading

Use a test environment to observe network requests generated by CSS:

- Which resources are fetched when styles are applied?
- Are there requests to hosts outside the allowlist?
- Are there out-of-policy redirects or DNS resolutions?
- Are resources fetched before user interaction?
- Does caching leak or share resources across tenants?
- Does CSP record violations as expected?

There is no need to load sensitive resources or perform unauthorized access during testing. Use organization-controlled test endpoints and verify requests, headers, and logs.

### 11.4. Regression testing

Every CSS injection or out-of-policy resource-loading issue should have a regression test on the exact processing path. When upgrading browser support, CSS frameworks, sanitizers, or component libraries, recheck CSS parser behavior, CSSOM APIs, and CSP. Test server-side rendering, client-side hydration, and lazily loaded stylesheets.

## 12. Common mistakes

- **HTML-escaping and assuming CSS is safe:** HTML encoding only protects the HTML layer, not CSS grammar or property semantics.
- **Accepting raw style strings from clients:** grants untrusted data the power to create arbitrary declarations.
- **Using cssText for dynamic data:** the entire string is parsed as a CSS declaration list.
- **Concatenating strings to build CSS:** data can alter properties, values, or rule structure.
- **Allowing arbitrary property names:** properties can have unexpected semantics or resource-loading side effects.
- **Checking only whether the CSS parser accepts input:** valid syntax does not mean permitted by business rules.
- **Letting users craft arbitrary selectors:** rules can affect many elements or other UI areas.
- **Using CSS.escape as a sanitizer:** it only escapes identifiers in selectors, not CSS values or URLs.
- **Interpolating data into style tags:** can break HTML raw-text boundaries and CSS grammar.
- **Allowing url() or @import freely:** can trigger out-of-policy requests and leak metadata.
- **Using regex to clean CSS:** regex does not replace a CSS parser.
- **Allowing arbitrary custom properties:** variables can be reused in sensitive properties or URL contexts.
- **Using CSP instead of input controls:** CSP is an additional layer, not an input validation mechanism.
- **Ignoring authorization and tenant isolation:** shared stored stylesheets can impact other users or customers.
- **Not checking network requests:** CSS can load resources that inspecting computed styles alone will miss.

## 13. Review checklist

Before releasing a style attribute or dynamic stylesheet feature, confirm:

- [ ] Input data follows a structured schema, not arbitrary raw CSS.
- [ ] Property names come from trusted code or an explicit allowlist.
- [ ] Values are validated according to the property's specific type and range.
- [ ] Numbers, units, colors, enums, and fonts are bounded by the design system.
- [ ] Untrusted data is never assigned to cssText.
- [ ] User strings are never concatenated into style attributes or style tags.
- [ ] Stylesheet selectors and at-rules come from trusted templates.
- [ ] insertRule and CSSOM are used only with fixed rule structures.
- [ ] CSS.escape is used only for identifiers when needed, never treated as a sanitizer.
- [ ] URLs in CSS are parsed and checked against resource policies.
- [ ] @import, font sources, and external resources are controlled.
- [ ] Custom properties have defined names and value types.
- [ ] A dedicated CSS sanitizer is used if the product must accept user-authored CSS.
- [ ] CSP style-src, style-src-elem, and style-src-attr are reviewed per environment.
- [ ] Permissions to edit themes and stylesheet scope are checked server-side.
- [ ] Tests cover computed styles, CSSOM, DOM, network requests, and tenant isolation.
- [ ] Logs do not store CSS payloads or unnecessary sensitive data.

Both style attributes and dynamic stylesheets pass data into the CSS parser, so properties, selectors, rules, and URLs must be controlled according to their exact semantics. Prefer fixed classes and design tokens; when dynamic styling is needed, use specific properties or CSSOM with trusted rule structures and verified values. Combining resource-origin controls, edit authorization, CSP, and browser testing helps prevent CSS injection, unauthorized UI modification, and out-of-policy requests.
