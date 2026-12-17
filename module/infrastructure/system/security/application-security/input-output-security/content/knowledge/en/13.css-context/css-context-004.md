# Do Not Let Input Decide CSS Syntax

CSS determines how the browser presents content: colors, dimensions, positioning, display layers, and how certain resources are loaded. When an application concatenates untrusted data into a CSS string, data can become CSS syntax and alter the declarations or rules the application intended to create. Impacts can include hiding warnings, creating fake overlays, distorting the UI, triggering unintended resource loads, or supporting a larger attack chain.

The design principle is not to let input define CSS syntax. Accept business selections with well-defined domains such as a theme, a color from a list, a font size within an allowed range, or a display state; then map them to classes, design tokens, or CSS properties controlled by the application. If supporting user-authored CSS content is genuinely necessary, it must be parsed using a dedicated CSS library and allow only a small, evaluated subset.

## Learning Outcomes

After this lesson, you will be able to:

- Explain CSS injection and distinguish CSS syntax from data placed inside an HTML attribute.
- Identify risks when concatenating input into style attributes, style tags, stylesheets, or selectors.
- Design allowlists for properties, values, units, and URLs according to product needs.
- Use classes, design tokens, and CSSOM APIs to pass data selections more safely.
- Understand the limits of HTML attribute encoding, CSS.escape, CSS.supports, and Content Security Policy.
- Test cases involving CSS escapes, comments, url(), at-rules, and inputs that break declaration boundaries.

## 1. What is CSS injection?

CSS injection occurs when data controlled by a user or external source is placed into a position that the CSS parser interprets as syntax. This commonly happens when an application:

- Concatenates input into an element's style attribute.
- Inserts input into a style element or dynamically generated stylesheet file.
- Uses input to construct selectors or property names.
- Allows clients to submit an entire CSS snippet to customize appearance.
- Places a value into CSS url() without checking the resource source.

CSS is not like JavaScript: an ordinary CSS declaration does not directly execute JavaScript code in modern browsers. However, CSS can still alter the content users see, hide components, create spoofed UI, influence user workflows, and load resources from URLs. In certain DOM structures, stylesheets can also be used to infer the presence of states or attributes via resource requests; feasibility depends on the browser, DOM, and resource-loading policy.

For example, an application wants to let users pick a text color and concatenates the value into style:

~~~javascript
element.setAttribute("style", "color: " + userColor);
~~~

If userColor is only a valid color code verified against a strict contract, the risk is lower. But if the application accepts an arbitrary string, data can terminate the color declaration and add other CSS properties. An input can alter the element's positioning, visibility, or resource loading.

### CSS syntax differs from HTML attribute syntax

A style attribute in HTML passes through at least two parsing layers:

1. The HTML parser identifies the attribute boundaries and value.
2. The CSS parser interprets the attribute content as a CSS declaration list.

HTML attribute encoding prevents data from breaking HTML syntax. It does not restrict data to a safe CSS property/value. Conversely, a CSS-valid string may still contain characters that need encoding when placed inside an HTML attribute.

Therefore, both contexts must be handled properly. It is best not to pass arbitrary CSS snippets from input; convert input into a validated business value and use an appropriate API.

## 2. Common places where input enters CSS

| Location | Example | Risk |
|---|---|---|
| style attribute | style="color: USER_VALUE" | Input can break out of the intended declaration and add declarations |
| style element | <style> .card { color: USER_VALUE } </style> | Input can alter declarations or stylesheet structure |
| Dynamic CSS file | Server generates stylesheet from profile/theme | Untrusted content can become CSS rules |
| Selector | querySelector(".item-" + USER_VALUE) | Input can alter selector grammar or match unintended elements |
| Property name | style.setProperty(USER_PROPERTY, value) | Input can select properties the application did not intend to permit |
| CSS URL | background-image: url(USER_VALUE) | Can load unintended resources or send information to unwanted hosts |

Pay particular attention to CSS features capable of affecting resources or UI:

- url() can cause the browser to request images, fonts, or other resources.
- @import can load additional stylesheets.
- @font-face can load fonts from specified sources.
- Properties such as position, inset, z-index, display, and visibility can overlay, move, or hide UI components.
- Custom properties such as --theme-value can be used indirectly via var() across multiple rules.

A CSS-controlled UI can trick users into clicking fake buttons, miss warnings, or misread status. CSS injection should not be dismissed as a purely cosmetic bug.

## 3. Do not concatenate input into CSS declarations

### Unsafe example

Suppose an endpoint allows users to enter a color and the server builds a style string:

~~~javascript
const css = "color: " + request.body.color + ";";
element.setAttribute("style", css);
~~~

If the application accepts an arbitrary string, a value can contain multiple declarations. The HTML parser may still parse the attribute cleanly, yet the CSS parser reads the subsequent content as CSS syntax.

The fix is not adding a regex that rejects a few semicolons or braces. CSS has comments, escapes, whitespace, and many token forms; a simple blacklist easily misses equivalent representations and may falsely block valid values.

### Do not accept raw CSS snippets when the product only needs a selection

If the requirement is simply choosing a text color, the API should accept a value such as primary, secondary, or warning. If the requirement is choosing a size, the API should accept a number within a specific range. There is no need to let the client send:

~~~css
color: ...;
position: ...;
background: ...;
@import ...;
~~~

A smaller API contract makes server-side validation clear and limits client control.

## 4. Prefer classes and design tokens

For common UI choices, map input values to classes or tokens defined in the application.

### Theme via allowlist

~~~javascript
const themeClasses = {
  light: "theme-light",
  dark: "theme-dark",
  highContrast: "theme-high-contrast"
};

const selectedTheme = request.body.theme;

if (!Object.hasOwn(themeClasses, selectedTheme)) {
  throw new Error("Unsupported theme");
}

element.classList.add(themeClasses[selectedTheme]);
~~~

CSS controlled by the application:

~~~css
.theme-light {
  color: #202124;
  background-color: #ffffff;
}

.theme-dark {
  color: #f1f3f4;
  background-color: #202124;
}

.theme-high-contrast {
  color: #000000;
  background-color: #ffffff;
  outline: 2px solid currentColor;
}
~~~

The client only chooses a published theme code. The application decides the actual declarations. When adding themes, developers update the stylesheet and the allowlist together.

In multi-tenant systems, theme selections can be stored per tenant or user. When rendering, the server verifies permission to modify settings and returns a validated enum. Do not allow tenants to introduce arbitrary stylesheets onto the main application origin.

### Design tokens instead of arbitrary CSS

If the product has a palette, spacing scale, or typography scale, define tokens:

~~~css
:root {
  --color-primary: #2457a7;
  --color-danger: #b42318;
  --space-small: 4px;
  --space-medium: 8px;
  --space-large: 16px;
}
~~~

The API can accept primary, danger, small, medium, or large. The server maps selections to tokens. The final CSS values remain defined by the application stylesheet.

This also keeps UI updates consistent, supports theming, and aids accessibility checks without exposing CSS grammar to clients.

## 5. If a single CSS value must be accepted

Some features genuinely require custom data, such as a user picking a brand color or font size. In that case, define a very narrow grammar for each field.

### Colors

If the product only supports six-digit hex color codes, the contract can require exact #RRGGBB form. After validation, that value can be used as a CSS value:

~~~javascript
function parseBrandColor(value) {
  if (
    typeof value !== "string" ||
    value.length !== 7 ||
    !/^#[0-9a-fA-F]{6}$/.test(value)
  ) {
    throw new Error("Invalid color");
  }

  return value.toLowerCase();
}

const color = parseBrandColor(request.body.brandColor);
element.style.setProperty("--brand-color", color);
~~~

This example allows a single exact color grammar. If the product needs alpha, RGB, or HSL, extend the schema explicitly and parse with an appropriate color library. Do not accept var(), url(), currentColor, or any CSS function simply because the browser accepts them.

CSS.supports("color", value) can check whether the browser supports that color syntax. It is not a security policy: browsers can support more values than the product intends to allow. An allowlist or parser and business bounds are still required.

### Dimensions and units

If letting users choose a font size, accept a number and bound its range, then append a fixed unit yourself:

~~~javascript
function parseFontSize(value) {
  if (
    typeof value !== "number" ||
    !Number.isInteger(value) ||
    value < 12 ||
    value > 32
  ) {
    throw new Error("Font size out of range");
  }

  return String(value) + "px";
}

element.style.setProperty("font-size", parseFontSize(request.body.fontSize));
~~~

In real implementations, parse numbers strictly per contract, avoiding strings with suffixes or ambiguous representations outside the schema. The application decides the px unit; the client must not arbitrarily send url(), calc(), var(), or units outside the design.

### Property names must be decided by the application

Do not take a property name from a request and pass it straight to setProperty:

~~~javascript
// Unsafe if both values are controlled by the client
element.style.setProperty(request.body.property, request.body.value);
~~~

If a feature needs multiple customization fields, map business fields to fixed properties:

~~~javascript
const styleBindings = {
  textColor: {
    property: "--user-text-color",
    parse: parseBrandColor
  },
  fontSize: {
    property: "font-size",
    parse: parseFontSize
  }
};

const binding = styleBindings[request.body.setting];

if (!binding) {
  throw new Error("Unsupported style setting");
}

element.style.setProperty(
  binding.property,
  binding.parse(request.body.value)
);
~~~

Here the client selects a defined setting; the property and parse function are managed by the application. Do not allow clients to decide property names or submit a declaration list.

## 6. Using CSSOM APIs properly

The CSS Object Model (CSSOM) provides APIs to manipulate styles without concatenating full stylesheet strings. For example:

~~~javascript
element.style.setProperty("color", validatedColor);
element.style.setProperty("font-size", validatedFontSize);
~~~

setProperty separates property and value into arguments, helping avoid certain declaration-concatenation bugs. However, this API still parses the CSS value. If the property or value comes from arbitrary input, CSS injection or unintended UI changes can still occur.

Guidelines:

- Property names should be constants or mapped from an allowlist.
- Values must be parsed and checked against the property's specific grammar.
- Units and CSS functions should be decided by the application.
- Do not use style.cssText to assign an arbitrary CSS snippet from the client.
- Do not use insertRule() with selectors or rules concatenated from input.
- If a dynamic selector must be created, use a validated identifier and CSS.escape in the proper position.

### CSS.escape is only for identifiers

CSS.escape() escapes a string for use in a CSS identifier position, such as an ID when constructing a selector:

~~~javascript
const selector = "#" + CSS.escape(userSuppliedElementId);
const target = document.querySelector(selector);
~~~

It is not a general CSS value encoder. Do not use CSS.escape() to sanitize colors, URLs, declarations, property values, or entire stylesheets. It only makes sense in an identifier position in CSS grammar.

Escaping an identifier only protects selector syntax. The application must still verify that the element belongs to the scope the feature is allowed to manipulate; a syntactically valid ID does not by itself prove access permission or target appropriateness.

Where possible, avoid building selectors from input by looking up elements via getElementById() or retaining known DOM references.

## 7. CSS URLs and external resources

CSS can load resources via url(), such as background images, fonts, or cursors. If the URL is decided by the user, the browser can send requests to unwanted hosts. This can disclose IP addresses, access times, referrers, or request-associated information depending on browser policy and network configuration.

Do not concatenate raw URLs into CSS:

~~~javascript
element.style.setProperty(
  "background-image",
  "url(" + request.body.imageUrl + ")"
);
~~~

A better approach is to accept a server-issued asset ID, check permissions, and map it to a resource URL controlled by the application:

~~~javascript
const asset = await loadAuthorizedAsset(request.body.assetId);

if (!asset || asset.status !== "available") {
  throw new Error("Asset is not available");
}

element.style.setProperty(
  "background-image",
  "url(" + asset.publicUrl + ")"
);
~~~

asset.publicUrl must be generated by the server from a storage key and configured origin, not taken verbatim from a client-sent URL. If the product requires external URLs, parse them with a URL parser and enforce scheme, host, port, and redirect policies. Avoid allowing schemes or protocols beyond what is needed.

CSS url() is not server-side SSRF in every scenario; requests are normally made by the user's browser. However, it can still trigger unintended requests from the user's network, leak metadata, or access internal resources visible to the browser. If the server fetches assets on behalf of the client, that is a separate flow and requires dedicated server-side SSRF controls.

## 8. CSS parsers, escapes, and regex limits

CSS has a rich grammar. Tokens can be written with mixed case, escapes, comments, and whitespace. A filter looking for url( or semicolons can miss equivalent forms that the CSS parser still understands.

For example, CSS identifiers support character escapes. A function name can be represented using escapes rather than literal letters. Comments and whitespace can also appear in valid grammar positions. Therefore, checking with a regex blacklist is not a CSS sanitizer.

If users must be allowed to enter partial CSS:

1. Use a maintained CSS parser supporting grammar compatible with target browsers.
2. Parse into a syntax tree; do not merely scan raw strings.
3. Allow only properties defined in an allowlist.
4. For each property, define the specific value type and grammar.
5. Reject at-rules such as @import, @font-face, or rules unnecessary for the feature.
6. Reject or restrict url() and any functions capable of referencing resources.
7. Strip out-of-scope selectors or pseudo-classes, especially when users do not need to control DOM selectors.
8. Re-serialize from the validated syntax tree; do not retain raw input.
9. Run browser tests and review when upgrading the parser.

CSS sanitization should be tied to a specific purpose. A configuration letting users pick colors and alignment must not inadvertently support full stylesheets, animations, selectors, or resource loading.

## 9. CSP and defense-in-depth layers

Content Security Policy has stylesheet-related directives such as style-src, style-src-elem, and style-src-attr on supporting browsers. Policies can restrict stylesheet sources or control inline style usage. This helps reduce attack surface, but does not replace CSS value validation.

Points to remember:

- style-src controls stylesheet sources and inline behavior per configured policy.
- Nonces/hashes generally apply to style/script elements where supported; do not assume a nonce makes every dynamic style attribute safe.
- style-src-attr can control style attributes separately on supporting browsers.
- CSP does not verify whether a color, background, or url() value is business-appropriate.
- CSS injection can still break UI within the scope of stylesheets permitted to load.

Combine CSP with classes/tokens, property/value allowlists, URL policies, and DOM APIs. Do not enable broad inline permissions merely to conveniently concatenate styles from user data.

## 10. Example design of a UI customization feature

Suppose users are allowed to pick a theme, accent color, and font size. The API should accept a narrow data structure:

~~~json
{
  "theme": "dark",
  "accentColor": "#2457A7",
  "fontSize": 16
}
~~~

The server checks:

- theme belongs to enum light, dark, or highContrast.
- accentColor matches the published color grammar.
- fontSize is a finite number within the allowed range.
- The actor has permission to modify the corresponding setting.

The server then stores business data and returns validated values. The client maps the theme to a fixed class, sets the color on a custom property via CSSOM, and sets font size with a unit decided by the application:

~~~javascript
const themeClass = themeClasses[settings.theme];

if (!themeClass) {
  throw new Error("Unsupported theme");
}

root.classList.remove(
  "theme-light",
  "theme-dark",
  "theme-high-contrast"
);
root.classList.add(themeClass);

root.style.setProperty(
  "--accent-color",
  parseBrandColor(settings.accentColor)
);

root.style.setProperty(
  "font-size",
  parseFontSize(settings.fontSize)
);
~~~

In real code, parseBrandColor and parseFontSize must be executed on values received from the API and share the same validation contract server-side. Do not rely on the client to protect stored data; the server must revalidate every request.

## 11. Common mistakes and fixes

| Mistake | Why it is unsafe | Remediation |
|---|---|---|
| Concatenating input into style attribute | Data can add declarations or alter CSS grammar | Use classes/tokens or validated properties/values |
| HTML-escaping and assuming CSS is safe | HTML encoding only protects the HTML layer, not CSS syntax | Validate CSS grammar separately and encode HTML in the right place |
| Using regex to block url( or ; | CSS escapes, comments, and tokenization can bypass blacklists | Use an allowlist or CSS parser |
| Letting clients send property names | Clients can control unexpected CSS capabilities | Properties defined and mapped by server |
| Letting clients send entire stylesheets | Expands control over selectors, at-rules, and resource loading | Accept a narrow-domain UI schema |
| Using CSS.escape for any CSS value | API only escapes identifiers, not URLs or declarations | Use the right API per grammar |
| Treating CSS.supports() as policy | Browsers support more syntax than the product intends to allow | Enforce allowlists and business ranges |
| Embedding arbitrary URLs in url() | Can trigger unexpected requests and leak metadata | Use asset IDs or URL allowlists |
| Using CSP instead of validation | CSP does not decide which CSS values are permitted | Combine CSP with schemas and allowlists |
| Letting input control position, z-index, display | Can hide or spoof UI components | Allow only necessary tokens/values |

## 12. Design and code review checklist

- [ ] API accepts UI selections with a narrow schema, not raw CSS if the feature does not need it.
- [ ] Themes, classes, and design tokens are mapped from application-defined enums/allowlists.
- [ ] Property names are constants or chosen from fixed mappings.
- [ ] Values are parsed against the property's specific grammar with bounded ranges/units.
- [ ] Input is never concatenated into style attributes, style elements, stylesheets, or cssText.
- [ ] CSSOM setProperty() only receives validated properties and values.
- [ ] CSS.escape() is used only for CSS identifiers; never used as a CSS value sanitizer.
- [ ] CSS.supports() is not used in place of allowlists or policies.
- [ ] URLs in CSS are built from asset IDs or checked for scheme/host/port per policy.
- [ ] A dedicated CSS parser/sanitizer is used if user-authored CSS is truly supported.
- [ ] At-rules, selectors, url(), and resource loading are restricted to feature needs.
- [ ] CSP restricts stylesheets and inline styles as a defense-in-depth layer.
- [ ] Tests cover comments, escapes, casing, whitespace, url(), at-rules, and declaration injection.
- [ ] UI tests confirm input cannot hide warnings, overlay buttons, or load unexpected resources.
- [ ] Server revalidates data, checks permission to change settings, and does not trust the client.

## Conclusion

Not letting input decide CSS syntax limits UI control and prevents data from becoming declarations, selectors, or arbitrary URLs. Prefer classes, design tokens, and enums; for custom values, parse under a narrow grammar, restrict properties/values/units, and use CSSOM APIs. If the product needs user-generated CSS, use a dedicated parser with a syntax-tree allowlist. HTML encoding, CSS.escape, CSS.supports, and CSP each have their own roles, but do not replace schema validation, authorization, and controls at the CSS sink.
