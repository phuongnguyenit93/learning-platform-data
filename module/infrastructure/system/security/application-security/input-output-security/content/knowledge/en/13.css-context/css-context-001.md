# Do Not Interpolate Data Directly into CSS Source

In the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` module, untrusted data must not be concatenated directly into CSS source or a stylesheet. CSS has its own syntax consisting of selectors, properties, values, delimiters, strings, comments, functions, and at-rules. If an application concatenates input into source, data can break out of its intended position and inject additional declarations, selectors, or rules. Consequences can include altering the UI, hiding warnings, loading unintended resources, or leaking information through resource-loading behavior in certain contexts.

The design principle is to keep the CSS structure under the application's control, while dynamic data must go through a structured API and be validated according to the specific CSS value type. When you only need to change colors, dimensions, or display states, use predefined classes, design tokens, DOM attributes, or CSSOM with a property/value allowlist. If users need to be allowed to customize stylesheets, that is a separate feature requiring a CSS parser, an allowlist policy, and clear isolation; it should not be handled by string concatenation or filtering a few characters.

## 1. CSS source is a context with its own syntax

A CSS parser interprets text into rules, selectors, declarations, and values. For example:

```css
.profile-card {
  color: #243447;
  margin-top: 12px;
}
```

In this rule, `.profile-card` is the selector; `color` and `margin-top` are properties; the part after `:` is the value; `;` terminates the declaration; and `{}` encloses the block. A user-submitted value, if concatenated directly into source, can alter the boundaries between these components.

Unsafe example:

```javascript
const css = ".profile-card { color: " + userColor + "; }";
styleElement.textContent = css;
```

This code grants `userColor` the ability to participate in CSS syntax. If the data contains delimiters or CSS constructs, the parser may interpret what follows as another declaration or a new rule. Checking that a string "looks like a color" with a loose regex is not sufficient to guarantee a valid value in every CSS position.

Do not interpolate input into the following parts of CSS:

- Selectors, class names, IDs, attribute selectors, or pseudo-classes.
- Property names or declaration values.
- `@import`, `@font-face`, `@media`, `@supports`, and other at-rules.
- CSS functions such as `url()`, `var()`, `image()`, `attr()`, or calculation functions.
- Comments, string literals, custom properties, or `<style>` content.

Even when a string is placed inside CSS quotes, it must still be handled according to the grammar of a CSS string and its surrounding context. Quotes do not make arbitrary data safe.

## 2. What CSS injection can affect

CSS injection is not synonymous with JavaScript injection, and not every CSS injection executes script code. However, CSS can control how the UI is displayed and instruct the browser to load resources. The impact depends on the injection location, browser, content policy, and the data displayed by the page.

Common risks include:

- **UI modification:** hiding warnings, covering buttons, altering order, or making important content difficult to see.
- **UI redressing:** creating overlays or altering display states so users misinterpret the position and meaning of controls.
- **Unintended resource loading:** certain CSS values can reference URLs, fonts, images, or other resources; this can generate requests to unwanted hosts.
- **Conditional data leakage:** in some contexts, selectors and resource-loading behavior can disclose information about DOM state or displayed values. Feasibility depends on page structure and browser policies.
- **Impact on other users:** if customized CSS is stored and used in admin pages or shared pages, one sender can affect other viewers.
- **Breaking UI policies:** CSS can weaken accessibility, obscure warning content, or distort security indicators.

Because CSS usually does not have execution privileges equivalent to JavaScript, one should not exaggerate every CSS injection into remote code execution. Still, the ability to alter the UI, trigger requests, and exploit browser characteristics makes CSS source interpolation a risk that must be controlled.

## 3. Distinguish between CSS contexts

There is no single escape function that is safe for every CSS position. Before processing data, you need to know which component it will enter:

| Context | Example | Why interpolation is dangerous |
|---|---|---|
| Stylesheet rule/declaration | `.card { color: VALUE; }` | The value can terminate the declaration or block and add other constructs |
| Selector | `.CLASS_NAME { ... }` | Data can alter the selector, match unintended elements, or break syntax |
| Property name | `PROPERTY: value;` | Data can select a different property or create unintended declarations |
| CSS string | `content: "VALUE";` | Quotes and escapes can break out of the string context |
| URL function | `background-image: url(VALUE)` | The URL can point to disallowed schemes/hosts/resources |
| At-rule | `@import VALUE;` | Can change the stylesheet source or resource-loading behavior |
| Inline style attribute | `<div style="color: VALUE">` | Involves both HTML attribute context and CSS declaration context |
| `<style>` element | `<style>...</style>` | The HTML parser and CSS parser process two different syntax layers |
| Custom property | `--theme: VALUE` | The value can be reused via `var()` in other properties and affect multiple components |

HTML attribute encoding does not automatically protect a CSS value inside `style="..."`. Likewise, CSS escaping does not replace HTML attribute encoding when generating HTML source. A safer approach is to avoid building inline style strings from input and use DOM/CSSOM APIs with validated data.

## 4. Prefer predefined classes and design tokens

If the product only supports a few predefined themes or colors, let the user select a logical key and map it to a fixed class or token.

```javascript
const themeClasses = {
  ocean: "theme-ocean",
  forest: "theme-forest",
  graphite: "theme-graphite"
};

function applyTheme(element, requestedTheme) {
  if (!Object.hasOwn(themeClasses, requestedTheme)) {
    throw new Error("Unsupported theme");
  }

  element.classList.remove(...Object.values(themeClasses));
  element.classList.add(themeClasses[requestedTheme]);
}
```

```css
.theme-ocean { --accent-color: #176b87; }
.theme-forest { --accent-color: #28734a; }
.theme-graphite { --accent-color: #46515c; }

.profile-card {
  border-color: var(--accent-color);
}
```

In this example, the input only selects a key from an allowlist. The user cannot submit an arbitrary CSS snippet. Both classes and CSS values are controlled by the application, easy to review, and easy to test.

For sizes or spacing, you can choose one of the predefined tokens such as `compact`, `comfortable`, and `spacious`, then map it to the corresponding class. This approach is typically more stable when supporting responsive layouts, themes, or cross-platform designs.

## 5. When dynamic values are needed, use CSSOM and type-based validation

CSSOM allows modifying declarations via APIs instead of assembling a stylesheet source string. For example, `style.setProperty()` sets a property on an element:

```javascript
const allowedProperties = new Set([
  "--card-gap",
  "--accent-color"
]);

function setCardStyle(element, property, value) {
  if (!allowedProperties.has(property)) {
    throw new Error("Unsupported CSS property");
  }

  if (property === "--card-gap") {
    if (typeof value !== "number" || !Number.isFinite(value)) {
      throw new Error("Gap must be a finite number");
    }

    const bounded = Math.min(Math.max(value, 0), 48);
    element.style.setProperty(property, bounded + "px");
    return;
  }

  if (property === "--accent-color") {
    const colors = {
      ocean: "#176b87",
      forest: "#28734a",
      graphite: "#46515c"
    };

    if (!Object.hasOwn(colors, value)) {
      throw new Error("Unsupported color token");
    }

    element.style.setProperty(property, colors[value]);
  }
}
```

This API prevents input from becoming a new stylesheet fragment, but it does not mean every string passed to `setProperty()` is safe. The browser still parses the value according to the property's grammar. Therefore:

- Allowlist property names; do not let the client choose arbitrary properties.
- Validate the value according to the property's type and valid domain.
- For numbers, check finiteness, min/max bounds, and units; append the unit in code instead of accepting strings with arbitrary units.
- For colors, use tokens or a proven color parser; reject unnecessary functions/values.
- For URLs, apply a dedicated URL policy; do not accept a URL string just because it is inside a CSS value.
- Avoid custom properties that could be used to inject uncontrolled values into multiple other properties.

CSSOM reduces the risk of injection into stylesheet structure, but value validation remains mandatory.

## 6. Validate values by CSS data type

There should not be a generic validator named `isSafeCss()`. Define validators according to the business meaning of each field.

| Data type | Recommended design | Avoid |
|---|---|---|
| Color | Token allowlist; or a strict color parser accepting only required syntax | Concatenating arbitrary strings into `color`/`background` |
| Size | Finite number, min/max bounds, fixed unit like `px` or `%` per contract | Accepting raw strings like `100%; ...` |
| Rotation angle | Number within allowed range, e.g., bounded rotation degrees | Accepting CSS expressions or free-form transform strings |
| Font | Select from installed/supported font list | Inserting free-form font names into `font-family` source |
| Visibility state | Enum such as `visible`, `collapsed`, `disabled` mapped to classes | Accepting arbitrary `display` or `visibility` declarations |
| Background image | Select asset ID from internal library and map to a fixed URL | Accepting `url(...)` or external URLs from users |
| Selector | Use internal ID/key and DOM lookup where possible | Concatenating user strings into selectors or rule source |

For example, with a size value, the API should accept a number like `18`, verify it is within the business range, and then code appends the `px` unit. Do not accept a string `"18px"` and try to strip dangerous characters; a CSS string can contain far more complex syntax.

For truly custom colors, you can parse with a dedicated color library and normalize to a supported canonical form, while still restricting the color range and disallowing unnecessary syntax. Do not rely on the browser accepting a value as proof that the value complies with product policy.

## 7. URLs in CSS require a separate URL policy

Some CSS properties accept URLs or external resources, such as background images, fonts, and cursors. If user data is placed into `url()`, treat this as a URL sink. CSS escaping does not verify the URL's scheme, host, or network destination.

Prefer selecting an asset from an internal catalog by ID:

```javascript
const backgroundAssets = {
  mountain: "/assets/backgrounds/mountain.webp",
  coast: "/assets/backgrounds/coast.webp"
};

function setBackground(element, assetId) {
  if (!Object.hasOwn(backgroundAssets, assetId)) {
    throw new Error("Unsupported background asset");
  }

  element.style.backgroundImage = 'url("' + backgroundAssets[assetId] + '")';
}
```

The URLs in the map are constants managed by the application. If the business logic requires a user-supplied URL, parse it with the URL API and check scheme/host/port/destination against SSRF and resource-loading policies; validate redirects and target addresses if the server performs fetching. Then use an appropriate URL/CSS serialization mechanism. If there is no requirement for dynamic backgrounds, avoid placing free-form URLs in CSS.

For user-selected images, it is generally better to use an `<img>` element and assign `src` after checking the URL/asset against policy, rather than generating `background-image` by interpolating CSS source. Assigning `src` still requires controlling the source and content; DOM APIs do not automatically validate URL safety.

## 8. Dynamic selectors and CSS.escape

Selectors are also part of CSS grammar. Do not concatenate input directly into `querySelector()` or rule selectors:

```javascript
// Unsafe: userId participates directly in selector source.
const node = document.querySelector("#user-" + userId);
```

If the goal is to find an element by ID, prefer DOM APIs that do not require building a selector:

```javascript
const node = document.getElementById("user-" + validatedUserId);
```

If you genuinely need to build a selector from a CSS identifier, `CSS.escape()` can escape the identifier portion:

```javascript
const selector = "#" + CSS.escape(validatedElementId);
const node = document.querySelector(selector);
```

`CSS.escape()` is meant for identifiers inside selectors. It is not a sanitizer for all of CSS, and it does not validate property values, URLs, CSS strings, or at-rules. Do not use it to make an arbitrary CSS source snippet safe. It is still best to avoid accepting selectors from users and instead map business keys to server-generated IDs/classes.

## 9. Inline styles and HTML attributes are two context layers

The following example contains both an HTML attribute context and a CSS declaration context:

```html
<div style="color: USER_VALUE">...</div>
```

If the application builds HTML strings, data must be handled properly for both layers and the style structure must still remain controlled. Only HTML-attribute-encoding `USER_VALUE` does not ensure a valid CSS value; only CSS-escaping does not protect quotes or HTML attribute syntax in the outer layer.

A better design is to create the element with DOM APIs, then use `element.style` with a property/value allowlist. Do not construct `style="..."` via string concatenation. Even if a template engine supports auto-escaping, that feature does not replace CSS value validation because the engine cannot know every business policy for each property.

## 10. `<style>` elements, dynamic stylesheets, and at-rules

Do not concatenate user data into `styleElement.textContent`, `styleSheet.insertRule()`, or APIs that accept CSS source. These APIs pass strings into the CSS parser; they do not sanitize stylesheets automatically.

```javascript
// Unsafe: building CSS source from input.
styleElement.textContent = ".card { color: " + userColor + "; }";

// Also unsafe if ruleText contains untrusted data.
sheet.insertRule(ruleText);
```

If you need to create rules dynamically, choose one of these approaches:

- Use predefined classes and only swap classes on the element.
- Use `CSSStyleDeclaration.setProperty()` with a property allowlist and dedicated value validators.
- Use a static rule template controlled by the application, with fixed tokens chosen from an allowlist.
- If users are allowed to provide custom CSS, parse it with a syntax-aware CSS library, build an AST, and retain only allowed nodes/properties/values; do not merely filter source with regex.

In particular, do not let input choose `@import`, font sources, global selectors, or rules that apply outside the user's component area. If a custom CSS feature is truly necessary, isolate it in a separate origin/iframe with least privilege and appropriate resource policies.

## 11. CSS custom properties and component boundaries

CSS custom properties such as `--accent-color` are useful for passing theme tokens from application code into static stylesheets. However, a custom property can be used in multiple declarations via `var()`. If the application allows users to set an arbitrary string in a custom property, that value can affect multiple properties in components that consume the token.

Only allow clearly defined custom properties and validate values by type. Do not let clients pick arbitrary custom property names. Limit the scope of application by setting tokens on specific components rather than `:root` if users are only allowed to customize one area. Avoid letting user-controlled tokens feed properties that can load resources or alter page-wide layout.

## 12. CSP and defense-in-depth layers

Content Security Policy can restrict stylesheet sources and certain forms of inline styles according to the deployment policy. This is a defense-in-depth layer that reduces the impact of certain bugs, but CSP does not make CSS source interpolated from input safe.

- Use `style-src` with controlled sources; consider nonces/hashes according to the application architecture.
- Avoid allowing arbitrary stylesheet sources or loosening the policy with unnecessary wildcards.
- Set `img-src` and related directives to match permitted resource sources.
- Monitor CSP violation reports to detect abnormal stylesheet/resource loading behavior.
- Combine with context-appropriate output encoding, type validation, URL allowlists, and least privilege.

Do not use CSP as a justification for concatenating input into CSS source. CSP can restrict some requests or inline styles, but it does not replace keeping the CSS structure under the application's control.

## 13. End-to-end example: profile page with customizable theme

Suppose a user can choose an accent color and spacing for a profile card. A safe design can work as follows:

1. **API contract:** accept `theme` as an enum and `gap` as a finite number bounded within the product's supported range. Do not accept a CSS snippet.
2. **Domain validation:** verify that the theme exists in the supported catalog and that the gap complies with the tenant/plan policy.
3. **Persistence:** store the theme key and numeric value according to their data types; do not store user-generated CSS source.
4. **Rendering:** the server returns a validated DTO; the browser maps the theme to a fixed class and sets the CSS custom property via CSSOM.
5. **URL/resource:** background images, if any, may only be selected from internal asset IDs or URLs that passed a separate policy.
6. **CSP:** restrict stylesheets and resource sources according to application configuration.
7. **Testing:** send invalid types, out-of-range values, unsupported keys, and strings containing CSS syntax; verify the request is rejected and DOM/style only receives valid tokens.

Example:

```javascript
function renderProfileCard(card, preferences) {
  const themeClassByKey = {
    ocean: "theme-ocean",
    forest: "theme-forest"
  };

  const themeClass = themeClassByKey[preferences.theme];
  if (!themeClass) {
    throw new Error("Invalid theme");
  }

  if (
    typeof preferences.gap !== "number" ||
    !Number.isFinite(preferences.gap) ||
    preferences.gap < 0 ||
    preferences.gap > 32
  ) {
    throw new Error("Invalid gap");
  }

  card.classList.remove("theme-ocean", "theme-forest");
  card.classList.add(themeClass);
  card.style.setProperty("--card-gap", preferences.gap + "px");
}
```

Input never becomes CSS source. It is only translated into a class or a bounded numeric value; the actual CSS resides in a static stylesheet controlled by the application.

## 14. Testing and review

Testing must verify both validation and where CSS is applied:

- Test valid color values and nonexistent tokens; only defined tokens should be accepted.
- Test negative numbers, overly large numbers, `NaN`, infinity, numeric strings with trailing units/text, and object types; validators must reject invalid values.
- Test strings containing `;`, `{}`, `}`, comments, quotes, escapes, and rule syntax; they must not enter CSS source.
- Test unexpected property names, disallowed custom properties, and `url()` values; policy must reject them or route them through a separate URL allowlist.
- Test selectors containing delimiters and special characters; use DOM lookups or `CSS.escape()` scoped strictly to the identifier.
- Verify no input is concatenated into `<style>`, stylesheet `textContent`, or `insertRule()`.
- Verify CSSOM only modifies allowed properties on the intended element/component.
- Verify URL/resource requests originating from CSS go only to allowed sources.
- Verify the CSP policy and violation reports in an integrated environment.
- Verify UI content, warning states, and security controls remain properly displayed after applying the theme.

During code review, look for string concatenation into `style`, `cssText`, `<style>` `textContent`, `insertRule`, selector strings, and CSS-generating templates. Determine whether data comes from requests, databases, message queues, or admin configuration; stored data remains untrusted if users can control it.

## 15. Common mistakes

- Interpolating input into CSS source assuming the value is just a color, size, or class name.
- Using regex or character blacklists instead of a per-property parser/allowlist.
- Believing that placing input inside CSS quotes prevents breaking out of context.
- Using HTML attribute encoding to protect CSS values inside a `style` attribute.
- Using `CSS.escape()` as a sanitizer for an entire stylesheet or property value.
- Using `setProperty()` with any property and any string without validating the value.
- Allowing input to supply URLs to `url()` without checking scheme/host/destination.
- Letting users control selectors, property names, at-rules, or entire stylesheets.
- Setting global custom properties from untrusted data, affecting other components.
- Relying on CSP to compensate for unsafe CSS source generation.
- Storing partially filtered or encoded CSS and reusing it in a different context.

## 16. Design checklist

- [ ] CSS structure, selectors, property names, at-rules, and stylesheet source are controlled by the application.
- [ ] Untrusted data is never interpolated into `<style>`, `cssText`, `insertRule()`, or CSS source strings.
- [ ] Prefer classes, theme tokens, and asset IDs in an allowlist.
- [ ] When using CSSOM, allowlist properties and validate values separately by type/domain.
- [ ] Numbers have min/max bounds and units decided by code; colors/fonts/states use tokens or dedicated parsers.
- [ ] URLs in CSS are treated as a URL sink with a separate scheme/host/destination allowlist.
- [ ] Dynamic selectors use DOM APIs or `CSS.escape()` strictly for CSS identifiers.
- [ ] Inline styles are not built by string concatenation; HTML attribute context and CSS context are distinguished.
- [ ] Custom properties have controlled names, value types, and scope of application.
- [ ] Custom CSS features (if any) use a parser/AST, allowlist, and appropriate isolation.
- [ ] CSP restricts stylesheet/resource sources as a defense-in-depth layer.
- [ ] Tests verify that input cannot alter CSS structure or trigger out-of-policy requests.

Avoiding direct data interpolation into CSS source keeps stylesheet structure under the application's control and prevents input from becoming syntax. Prefer fixed classes/tokens; when dynamic values are needed, use CSSOM with a property allowlist and type-based validators. URLs, selectors, inline styles, and custom properties each have their own rules. CSP helps reduce impact, while the core control remains keeping the CSS structure trustworthy and passing only values verified for the exact context.
