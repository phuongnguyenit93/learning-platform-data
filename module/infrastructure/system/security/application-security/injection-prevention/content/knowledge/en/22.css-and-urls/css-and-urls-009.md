# CSS Sanitizer: Controlling Untrusted Stylesheets and Styles with Parsers, Allowlists, and Policies

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **CSS sanitizers** from **CSS escaping**, **HTML sanitization**, **CSS validation**, and **Content Security Policy (CSP)**.
2. Identify the exact CSS inputs an application must support: a **typed value**, a **declaration list** inside a `style` attribute, or a full **stylesheet** with selectors and at-rules.
3. Explain why **keyword-stripping regexes, HTML escaping, or `CSS.escape()`** cannot replace a grammar-aware CSS sanitizer.
4. Build policies allowlisting **properties, value grammars, selectors, at-rules, and URLs**, rejecting constructs outside design bounds.
5. Use a **CSS parser/AST** to inspect syntactic components, then **reconstruct normalized CSS from approved values** rather than reassembling raw input.
6. Implement a tightly scoped sanitizer for **inline declaration lists** using Python `tinycss2`, understanding its limits and safe extension paths.
7. Apply safer alternatives using **theme tokens, typed data, and CSSOM** whenever users do not genuinely need to author CSS.
8. Analyze risks from **CSS URLs, `@import`, custom properties, out-of-scope selectors, UI manipulation, conditional exfiltration, PDF/email rendering, and multi-tenancy**.
9. Create checklists and test matrices covering CSS structure, HTML parsers, data permissions, resource loading, compatibility, and CPU/RAM budgets.

## 1. What Problem Does a CSS Sanitizer Solve?

A **CSS sanitizer** takes CSS from an insufficiently trusted source and produces **a subset of CSS constrained by application policy**. The goal is not merely syntactically valid CSS, but CSS **free of constructs, properties, resource sources, or effects outside permitted scope**.

For example, users may be allowed to change **text color** and **font size** inside a description block. The application has **no** reason to allow them to:

- Hide security warnings or confirmation buttons by altering layout.
- Write rules targeting `body` or UI components outside the description.
- Load arbitrary stylesheets/fonts/images from external servers.
- Adjust `position`, `z-index`, or `pointer-events` to distort interactions.
- Use selectors observing DOM state, attributes, or content outside permitted regions.
- Generate vast rule counts or animations consuming excessive resources.

If a product only needs a `#RRGGBB` color, the best path is **not accepting CSS source**, instead taking a typed `accentColor` field. Only when business requirements genuinely call for **user-authored CSS code** is a grammar-aware sanitizer/policy needed.

### A CSS Sanitizer Does Not "Make All CSS Safe"

CSS is an expressive presentation language; browsers feature parsing, error recovery, and resource fetching. A sanitizer appropriate for **text color in an email signature** does not automatically fit a **CMS stylesheet**. A stylesheet acceptable for web pages may be unsafe for a **PDF renderer** with file-read or internal network access.

Therefore, "safe" must always specify:

- **Usage context:** inline style, stylesheet, rich HTML, or CSS-in-JS.
- **Permitted policy:** properties, values, selectors, URLs, and other features.
- **Render target:** browser, email client, WebView, PDF/HTML converter.
- **Authorized actors:** who creates, edits, publishes, and views content.
- **Data provenance:** raw requests, databases, tenant configs, imports, or pre-processed content.

## 2. Distinguishing Encoding, Validation, Sanitization, and Isolation

| Mechanism | What does it handle? | Correct example | What it does not guarantee on its own |
| --- | --- | --- | --- |
| **CSS identifier escaping** | Representing a literal identifier in a selector | `CSS.escape(id)` | Does not filter stylesheets or restrict properties |
| **CSS string serialization** | Representing a literal string in CSS syntax | CSS-Syntax-compliant string serializer | Does not decide whether content is permitted |
| **Typed validation** | Checking values against allowed domains | `#RRGGBB`, size 12–20 px | Does not handle full stylesheet source |
| **CSS sanitizer** | Parsing and filtering CSS per policy, regenerating output | Allowing only `color` and `font-size` | Does not enforce authorization or protect browsers from every bug |
| **HTML sanitizer** | Filtering HTML tags, attributes, and URLs per policy | Stripping event handlers, banned tags | Does not automatically include a full CSS parser/allowlist |
| **CSP** | Restricting certain style/script/resource sources | `style-src`, `img-src`, `font-src` | Does not verify CSS fits business semantics |
| **Isolation** | Bounding impact of rendered content | Separate iframe/origin, network policy for PDF workers | Does not make out-of-policy selectors/properties valid |

**There is no universal `sanitize(input)` shared across HTML, CSS, URLs, JavaScript, SQL, and XPath.** Each language has its own grammar and sinks.

Notably, a **syntactically completely valid** CSS rule such as `display: none` can violate policy by hiding critical elements. Escaping brackets or semicolons does not resolve that **semantic** issue.

## 3. Threat Model: Which Parsers Does Input Traverse?

Suppose a platform lets tenants input styled description HTML:

```text
POST /pages { html: "<p style='color: ...'>...</p>" }
```

Data can pass through these layers:

```mermaid
flowchart TD
    A["HTTP / CMS / file import / database"] --> B["Parse + schema validation"]
    B --> C["Authentication + tenant authorization"]
    C --> D{"Type of style data?"}
    D -- "Theme token/color/size" --> E["Typed validator + fixed CSSOM/template"]
    D -- "Style attribute / CSS source" --> F["CSS parser produces AST/tokens"]
    F --> G["Policy: property, value, selector, at-rule, URL"]
    G --> H["Serialize output solely from permitted values"]
    H --> I["HTML context-safe rendering"]
    E --> I
    I --> J["Browser / WebView / email / PDF"]
    J --> K["DOM, layout, network request, output"]
```

Three **independent boundaries** are frequently conflated:

1. **Input → CSS syntax:** can a string introduce extra declarations, selectors, or at-rules?
2. **CSS → resources/behavior:** can accepted CSS alter layouts, hide elements, or load out-of-policy URLs?
3. **CSS/HTML → renderer:** can content break out of `style` attributes or `<style>` elements during HTML parsing, and what file/network access does the renderer possess?

A CSS sanitizer is meaningful only when placed **right before data becomes CSS source** and integrated with appropriate HTML/URL policies and renderer privileges.

## 4. First, Reduce API Expressiveness

Instead of an API accepting arbitrary CSS:

```json
{
  "css": ".card { color: red; position: fixed; }"
}
```

ask what business functionality requires. For "choose brand colors":

```json
{
  "theme": "ocean",
  "accentColor": "#225588",
  "fontSizePx": 16
}
```

Server/frontend selects a template and applies typed values.

| Requirement | Preferred contract | General CSS sanitizer needed? |
| --- | --- | --- |
| Switch themes | Theme ID enum → reviewed stylesheet | No |
| Pick brand color | `#RRGGBB` color or approved token | No |
| Pick font size | Bounded number → app-chosen `px`/`rem` | No |
| Basic rich text | AST editor → allowlisted HTML tags/classes | Usually no CSS source needed |
| Few inline styles | Declaration-list parser + property/value allowlist | Very narrow policy if accepting strings |
| Tenant-authored stylesheets | Stylesheet parser, AST policy, sandbox/render isolation | Yes; substantial complexity |
| Professional CSS editor | User-authored source in isolated environment | Likely needs stronger isolation beyond sanitization |

**Design rule:** the less expressive power in inputs, the easier it is to verify the absence of **CSS injection**. Do not expose a `customCss` field merely to avoid adding a few typed properties to an API.

## 5. Why Cannot Regexes Sanitize CSS?

String-based filters often try to strip:

```text
@import
url(
expression(
position:
display:
!important
```

This is unreliable for a language featuring:

- Whitespace and comments between tokens.
- Backslash escapes and escaped identifiers.
- Strings containing special characters that do not terminate declarations.
- Nested functions, parentheses, and multi-token values.
- At-rules, custom properties, CSS nesting, and extended syntax.
- Parser error recovery: browsers may discard one broken part while still applying later parts.
- Differences across browsers, older engines, and HTML/PDF/email renderers.

Example of naive splitting:

```python
# UNSAFE for raw CSS:
declarations = raw_style.split(";")
for item in declarations:
    name, value = item.split(":", 1)
```

`;` or `:` can occur inside **strings/functions/URLs**. Splitting on single characters ignores token context.

A property-name blocklist also easily misses paths via **custom properties, shorthands, nested rules, or extensions**. By contrast, a **small allowlist** explicitly specifying properties and **value grammars** is far easier to verify.

**A parser/AST is a necessary condition when handling complex raw CSS, not a sufficient one.** A parser only reveals structure; the application still must decide what is allowed.

## 6. Two Data Formats Requiring Different Policies

### 6.1. Declaration List in HTML `style` Attributes

Example:

```html
<p style="color: #334455; font-size: 16px">Content</p>
```

This context is a **declaration list**, with no selectors or at-rules needed. Policy might permit only:

```text
color: <color in allowed set>
background-color: <color in allowed set>
font-size: <integer 12..20>px
```

Other properties, `!important`, `url()`, `var()`, arbitrary CSS functions, unexpected comments, or invalid tokens can be rejected per contract.

### 6.2. Stylesheets Containing Rules, Selectors, and At-Rules

Example:

```css
.card {
  color: #334455;
}

@media (max-width: 600px) {
  .card { font-size: 14px; }
}
```

Policy now must also decide:

- Which rules may use **which selectors**?
- Can selectors match nodes outside the preview region?
- Are `@media`, `@supports`, `@container`, `@layer`, or `@import` permitted?
- How are nested rules and selector lists handled?
- Are `@font-face`, `@keyframes`, or `@property` declarations permitted?
- Can rules load URLs or override page-wide styles?
- When the serializer emits new CSS, does it preserve scoping per policy?

**Do not treat a declaration-list sanitizer as sufficient for an entire stylesheet.** The two grammars operate at different levels and capabilities.

## 7. Sanitizer Architecture Pattern Using a CSS AST

A specialized pipeline:

```text
raw CSS bytes
  -> check size, charset, and input type
  -> trusted CSS tokenizer/parser, version-pinned
  -> AST/rule/declaration tree
  -> validate against policy and permitted scope
      - selector
      - property
      - value types/functions
      - at-rule
      - URL/resource origins
      - nesting/important/custom properties
  -> construct new AST containing only approved nodes
  -> serialize canonical CSS from the new AST
  -> consume output in exact HTML/CSS context
  -> test on real browsers/renderers
```

Key principles:

1. **Never just strip forbidden substrings** and reuse the raw source.
2. **Never equate successful parsing with safety**; parsers accept a huge range of CSS features.
3. On parse errors or unsupported nodes, make the policy **fail closed**. For high-security use cases, reject the whole input instead of keeping partial remnants.
4. **Build fresh output** from approved properties/values/selectors, never re-serializing raw ASTs holding unvetted nodes, comments, or tokens.
5. If URLs are supported, parse and check **URL semantics**, not merely CSS tokens.
6. When using an HTML sanitizer for rich text, integrate CSS handling for `style` attributes and `<style>` per policy; never assume an HTML library handles full CSS grammar.
7. Test **both the serializer and browsers**: equivalent values have multiple representations; canonical output reduces discrepancies.

**Important:** "Parse → allowlist property name → reassemble raw value" remains insufficient if values can contain `url()`, `var()`, functions, or constructs outside policy.

## 8. Property Allowlist: Choose Only What Is Truly Needed

An example allowlist for rich text needing only light formatting:

| Property | Allowed value domain | Risks to consider |
| --- | --- | --- |
| `color` | Six-digit hex color or limited color names | Contrast, theme access |
| `background-color` | Finite color set | Obscuring text, contrast |
| `font-size` | Integer from 12 to 20 px | Layout, accessibility |
| `font-weight` | Enum `normal`, `bold` | Relatively low risk when tightly scoped |
| `text-align` | Enum `left`, `center`, `right` | Within permitted content region only |

Another policy might intentionally **disallow**:

- `position`, `z-index`, `inset`, `top`, `left`: creating overlays or distorting layout.
- `display`, `visibility`, `opacity`: hiding content or status.
- `pointer-events`, `cursor`: altering interaction.
- `content`: inserting presentational content or referencing data.
- `background-image`, `list-style-image`, `border-image`, and resource properties: loading URLs.
- `animation`, `transition`, `filter`, `backdrop-filter`: effects, resources, rendering cost.
- `--custom`: passing tokens into other properties via `var()`.
- Properties outside the list, including vendor-specific extensions.

This list is **not a permanent definition of "dangerous properties."** Impact depends on context. `display: none` is useful in trusted app code, yet has no reason to appear in user input for a color-picking rich-text editor.

**Use allowlists rather than blocklists**, because new properties and features continue to be added over time.

## 9. Value Grammar: Allowlisting Properties Is Insufficient

If a sanitizer only checks `property == "color"` and accepts any `value`, it can admit valid yet out-of-policy values; on other properties, values could carry URLs, functions, or variable references.

Proper checks bind to **each property**:

```text
Policy color:
  value = "#RRGGBB" or color enum
  reject: var(), currentColor unless in policy, arbitrary functions

Policy font-size:
  value = integer(px) in [12,20]
  reject: calc(), clamp(), var(), % units if unsupported

Policy text-align:
  value ∈ {left, center, right}
  reject: any other token

Policy background-image:
  not in allowlist
  => all values rejected
```

Explicitly decide how to handle:

- `!important`: strip or reject to prevent overriding safety rules.
- Shorthands: can expand into multiple longhands; reject unless policy fully understands them.
- Function calls: `calc()`, `min()`, `max()`, `var()`, `env()`, `attr()`, and extensions need explicit rules—never assume harmless.
- Escape sequences: compare values **after parser token normalization**, never raw text alone.
- Multiple values: `margin`, `box-shadow`, font families, and gradients have complex grammars; support only if strictly required.
- Case-insensitive names/keywords: normalize per CSS rules.
- Units: `px`, `em`, `rem`, `%` differ in meaning and bounds.
- CSS-wide keywords: `inherit`, `initial`, `unset`, `revert`, `revert-layer` can change styles beyond single business-allowed values.

A validator returning `CSS.supports(property, value) = true` **proves only that the browser recognizes the syntax in that runtime**, not that the value satisfies security or business policy.

## 10. Python `tinycss2`: Bounded Sanitizer for Inline Declaration Lists

This example illustrates a **small, fail-closed sanitizer** strictly for **`style` attribute values**; it does not support stylesheets with selectors or at-rules.

Suppose the app allows three properties: `color`, `background-color`, and `font-size`. Colors accept only `#RRGGBB` or a fixed set of names; font sizes are integers 12–20 px. Anything else is rejected.

```python
import math
import re
import tinycss2

COLORS = {"black", "white", "navy", "teal"}
COLOR_PROPERTIES = {"color", "background-color"}

def sanitize_inline_style(raw: str) -> str:
    if not isinstance(raw, str) or len(raw) > 512:
        raise ValueError("Inline style has wrong type or exceeds length")

    declarations = tinycss2.parse_declaration_list(
        raw,
        skip_comments=True,
        skip_whitespace=True,
    )

    result = []
    seen_properties = set()

    for decl in declarations:
        # ParseError, AtRule, QualifiedRule... are all rejected.
        if decl.type != "declaration":
            raise ValueError("Not a valid CSS declaration")

        prop = decl.lower_name
        if prop in seen_properties:
            raise ValueError("Duplicate property")
        seen_properties.add(prop)

        if decl.important:
            raise ValueError("!important is not supported")

        # Accept exactly one meaningful value token.
        tokens = [
            token for token in decl.value
            if token.type not in ("whitespace", "comment")
        ]
        if len(tokens) != 1:
            raise ValueError("Value does not match grammar")

        token = tokens[0]

        if prop in COLOR_PROPERTIES:
            if token.type == "hash" and re.fullmatch(
                r"[0-9a-fA-F]{6}", token.value
            ):
                canonical_value = "#" + token.value.lower()
            elif token.type == "ident" and token.value.lower() in COLORS:
                canonical_value = token.value.lower()
            else:
                raise ValueError("Color outside permitted domain")

        elif prop == "font-size":
            if token.type != "dimension":
                raise ValueError("font-size requires px unit")
            number = token.value
            if (
                token.unit.lower() != "px"
                or not math.isfinite(number)
                or number != int(number)
                or not (12 <= number <= 20)
            ):
                raise ValueError("font-size out of range")
            canonical_value = str(int(number)) + "px"

        else:
            raise ValueError("CSS property not permitted")

        # Do not re-serialize raw client values.
        result.append(prop + ": " + canonical_value)

    return "; ".join(result)
```

Example outcomes:

```python
assert sanitize_inline_style(
    "color: #1122AA; font-size: 16px"
) == "color: #1122aa; font-size: 16px"

# The following inputs are expected to be rejected:
# "background-image: url(https://example.test/a.png)"
# "color: #112233 !important"
# "color: var(--unknown)"
# "font-size: calc(10px + 10px)"
# "color: red; position: fixed"
```

### Defensive Properties Analysis

- `tinycss2.parse_declaration_list` separates **declarations/tokens** per CSS Syntax rather than splitting strings on `;`.
- `decl.lower_name` checks the parser-resolved property name rather than relying solely on raw spelling.
- An allowed property **does not mean an allowed value**: code inspects **token type and content**.
- Values are accepted only when matching **one exact token** of the specified type, blocking `url()`, `var()`, nested functions, and delimiter-injecting strings.
- `!important` and duplicate properties are rejected, avoiding unintended cascade alterations.
- Output is **reconstructed from scratch** using fixed property names and canonical values rather than copying raw CSS.
- If any declaration fails, the entire input is rejected (**fail closed**), fitting high-assurance use cases.

### Mandatory Limitations to Remember

1. **This is not a general-purpose CSS sanitizer.** It handles only declaration lists with three properties and a tiny grammar.
2. Code requires a vetted, versioned `tinycss2` dependency; verify its exact token API/behavior in deployment.
3. Other valid CSS values like `rgb(...)`, `rem`, or CSS variables are intentionally rejected, not because they are always dangerous.
4. The sanitizer does not verify **who is authorized to change colors**, which tenant owns the content, or whether styles yield poor contrast.
5. In HTML strings, output `"color: #...; font-size: ..."` still must be **placed into the HTML attribute by an escaping renderer**, never raw concatenation around quotes.
6. Parsers consume resources; `len(raw)` is only an illustrative character cap. Services exposed to DoS need byte limits, request limits, and resource budgets.
7. When CSS requirements evolve, never add support for new properties/functions without extending policies and tests.
8. If the product only needs schema-constrained colors/sizes, **skip CSS text parsing entirely**; accepting typed JSON is simpler.

## 11. When Using HTML `style` Attributes, Protect HTML Context Too

An HTML fragment:

```html
<span style="color: #223344">Customer Name</span>
```

passes through the **HTML attribute parser** before the `style` attribute is interpreted by the CSS parser. If the application concatenates HTML source:

```python
# UNSAFE: illustrative bad path to fix.
html = '<span style="' + untrusted_style + '">' + username + "</span>"
```

at least three issues arise:

1. `untrusted_style` can break the **HTML attribute boundary** if not handled per HTML context.
2. Even within the attribute, CSS declarations can trigger out-of-policy behavior.
3. `username` also requires HTML text encoding when inserted into HTML source.

Proper workflow for server templates:

```text
raw style input
  -> CSS parse + allowlist + canonical serializer
  -> HTML attribute encoding in template engine
  -> browser HTML parser
  -> browser CSS parser
```

With frontend DOM APIs, avoid building HTML strings entirely:

```javascript
const label = document.createElement("span");
label.textContent = username;

// Style value already parsed/validated per policy;
// never let clients pick an arbitrary set of CSS declarations.
label.style.setProperty("color", validatedColor);
container.appendChild(label);
```

Never use `setAttribute("style", rawCss)` or `element.style.cssText = rawCss` on untrusted input just to "skip HTML escaping"; those APIs still parse **CSS declaration source**.

## 12. JavaScript CSSOM: Applying Typed Styles Without a General Sanitizer

An API supporting personal styling can accept:

```json
{
  "accentColor": "#315F87",
  "fontSizePx": 16
}
```

Frontend:

```javascript
function requireHexColor(value) {
  if (typeof value !== "string"
      || !/^#[0-9a-fA-F]{6}$/.test(value)) {
    throw new TypeError("Invalid color");
  }
  return value.toLowerCase();
}

function requireFontSize(value) {
  if (!Number.isInteger(value) || value < 12 || value > 20) {
    throw new RangeError("Font size out of range");
  }
  return value;
}

function applyAppearance(element, config) {
  const color = requireHexColor(config.accentColor);
  const fontSize = requireFontSize(config.fontSizePx);

  // Property names are application constants.
  element.style.setProperty("color", color);
  element.style.setProperty("font-size", String(fontSize) + "px");
}
```

Here:

- There is no user-submitted CSS source.
- Property names are chosen by code.
- Values have explicit formats/ranges.
- CSSOM sets individual properties, reducing the chance of one string parsing into multiple declarations.
- Regex is not used to "generally sanitize CSS"; it validates a **very narrow data type** (hex color codes).
- For multiple style options, use an **allowlist mapping** from business names to specific setter functions.

**Note:** `style.setProperty(propertyName, value)` is not a sufficient security boundary if both `propertyName` and `value` come raw from requests. The CSS parser may block malformed values, yet numerous valid properties still produce unpermitted effects.

## 13. `CSS.escape()` and `CSS.supports()` Are Not Sanitizers

### `CSS.escape()`

`CSS.escape(value)` escapes a **CSS identifier**, such as building a selector to look up an element by ID:

```javascript
const node = document.querySelector("#" + CSS.escape(userId));
```

It does **not** make these safe:

- A full CSS rule or stylesheet.
- Multiple declarations separated by `;`.
- CSS string literals inside quotes.
- URLs inside `url()`.
- Arbitrary property names/values, at-rules, or full selector structures.

When looking up an ID, `document.getElementById(userId)` avoids constructing selector strings altogether.

### `CSS.supports()`

`CSS.supports("color", candidate)` reports whether the browser **parses and supports** a property/value. It does **not** tell you:

- Whether the user is authorized to change that property;
- Whether the value matches the app's allowed formats/colors/sizes;
- Whether an out-of-policy URL, layout, animation, or value poses a risk;
- Whether all browsers/renderers interpret it identically.

For instance, `display: none` is valid CSS yet normally must be forbidden if users may only pick text colors.

**Never replace a sanitizer with "if `CSS.supports` returns true, allow it."** That API checks syntax support, not security policy.

## 14. Selector Policies: Sanitizing Declarations Alone Is Not Enough

In a **full stylesheet**, an out-of-scope selector can affect unrelated elements:

```css
.invoice-preview .note {
  color: #225588;
}
```

That may be the intended preview selector. Yet if the client can write:

```css
body, .security-warning, button {
  display: none;
}
```

style changes can hit the entire page, including buttons and warnings outside customization rights.

**Selector scoping** must be part of the policy whenever accepting untrusted stylesheets:

1. Define the exact permitted **root**, such as a preview subtree.
2. Use a selector parser/AST; never merely check whether raw selector strings start with `.preview`.
3. Disallow selectors targeting outside the root, selector lists with out-of-root branches, or unsupported combinators/pseudos.
4. Decide explicitly whether `:is()`, `:where()`, `:has()`, `:not()`, `:host`, `::part`, `::slotted`, or attribute selectors are allowed.
5. If CSS nesting is supported, ensure **every nested rule** is checked against its final resolved scope.
6. Disallow selectors querying sensitive DOM state/attributes outside scope.
7. Instead of manually "prefixing every selector with a class," consider allowing only **a predefined set of selector tokens**.

Example of a very narrow registry:

```json
{
  "target": "note",
  "textColor": "#225588"
}
```

The app maps `target="note"` to the fixed selector `.invoice-preview .note`. It never takes raw selectors, avoiding the need to parse full selector grammar.

**Selector scoping is not absolute security isolation.** Cascade, CSS inheritance, pseudo-elements, custom properties, and Shadow DOM mechanisms have edge interactions that must be tested. For rich user-authored stylesheets, an isolated document/iframe on a separate origin may be more appropriate.

## 15. At-Rules: Explicitly Decide What Is Permitted

CSS includes more than selector rules. **At-rules** can carry special capabilities:

| At-rule / group | Capability | Typical policy consideration |
| --- | --- | --- |
| `@import` | Loads another stylesheet | Usually forbidden in untrusted CSS |
| `@font-face` | Defines fonts and resource URLs | Forbidden or restricted to approved font registries |
| `@keyframes` | Animations that can consume resources | Forbid if only static styles are needed |
| `@media` | Environment/viewport-conditional rules | Support only if parser/policy checks nested rules |
| `@supports` | Browser-feature-conditional rules | Does not make inner contents safe |
| `@container` | Container-conditional rules | Inner selectors/declarations still need inspection |
| `@layer` | Alters cascade priority relationships | Allow only with clear justification |
| `@property` | Registers custom property types | Disallow unless required |
| `@scope` | Defines style scope | Does not replace verifying trusted roots |
| CSS nesting and extensions | Creates deep rule structures | Cap depth and ensure accurate parser support |

An app sanitizing **inline declarations** can usually **reject all at-rules**. For standalone stylesheets, never allow `@media` just because the outer rule looks harmless: every rule **inside** still requires validation.

A safe approach for multi-theme support: **do not let tenants author at-rules**; select among developer-reviewed stylesheets instead.

## 16. URLs in CSS: Parse, Bound, and Check Resource Policy

CSS URLs can appear in many places such as `background-image`, `@import`, `@font-face`, `list-style-image`, `cursor`, or inside complex functions.

```css
.card {
  background-image: url("/assets/approved-background.png");
}
```

If an app allows dynamic URLs, a sanitizer needs far more than "stripping `javascript:`":

1. **Decide which properties may accept URLs.** For color-only rich text, **disallow URLs** in CSS altogether.
2. **Parse CSS tokens/functions** to extract URLs accurately, covering quoted/unquoted forms and escapes. Never use regexes matching only `url(`.
3. Parse URLs with a parser matching the **actual base URL** at render time; relative URLs change targets by document.
4. Permit only required schemes (e.g., HTTPS), origins/hostnames/paths, or **server-issued asset IDs**.
5. Verify redirects, CDN mappings, auth/tenant scopes, and cache policies for sensitive data.
6. Reject unneeded protocols such as `file:`, `data:`, `blob:` per requirements (never assume they are universally safe or unsafe in every context).
7. If rendering occurs **server-side** (such as PDF generation), restrict worker network/file access to prevent SSRF or local file reads.
8. Cap URL counts, resource sizes, timeouts, and total render time.
9. Verify browser CSP matches resource types (`style-src`, `img-src`, `font-src`).
10. Serialize CSS URL output strictly from approved parse/validation results—never concatenate raw URLs into `url(...)`.

**A properly CSS-escaped URL can still point to an out-of-policy origin.** Escaping preserves syntax; URL policy controls **destination and behavior**.

### Why Asset IDs Are Often Better Than URLs

Instead of:

```json
{ "backgroundUrl": "https://anywhere.example.test/image.png" }
```

accept only:

```json
{ "backgroundAssetId": "asset-123" }
```

The server checks that the asset belongs to the user/tenant and has an allowed content type, then maps it to a controlled internal/CDN URL. CSS values are built from trusted configuration without letting users supply arbitrary `url(...)` strings.

## 17. CSS Custom Properties and `var()`: Check Consumption Sites Too

Custom properties look like:

```css
.card {
  --accent: #225588;
  color: var(--accent);
}
```

It is tempting to argue "the value sits in `--accent`, so it isn't CSS source." In reality, custom properties can store arbitrary CSS token sequences consumed in **other properties**. If arbitrary input is allowed:

```javascript
card.style.setProperty("--user-value", rawCssValue);
```

you must know everywhere `--user-value` is used. If one rule uses it in `background-image`, the policy differs from using it only in `color`.

**Rules:**

- Allow only fixed, reviewed custom property names.
- Validate **values per the consuming property's type**, not merely because the name starts with `--`.
- Never treat `var()` like SQL prepared-statement binding.
- Forbid or restrict `var()`/`env()` in untrusted CSS unless the policy tracks resolved values.
- Test fallbacks and inherited ancestor values; custom properties follow the cascade.
- Never let clients control custom properties used for security warnings, visibility, or out-of-scope layout.

A clean pattern for theme colors is **typed color value → CSSOM `setProperty("--accent", validatedHexColor)`**. When only hex colors are allowed, parsing full CSS declaration lists is unnecessary.

## 18. HTML Sanitizers and CSS Sanitizers Must Coordinate

For rich HTML:

```html
<p style="color: #225588">Hello</p>
```

An **HTML sanitizer** decides whether to keep or strip the `p` tag and `style` attribute. If `style` is kept, a policy must also process **the CSS value inside**. Never assume an arbitrary HTML sanitizer fully parses, allowlists, and canonicalizes every CSS property/value.

Typical safe options:

1. Allow only necessary tags: `p`, `strong`, `em`, `ul`, `li`...
2. **Strip `style` attributes and `<style>` elements completely** if custom CSS is unneeded.
3. Replace "text color" features with schema-backed **class tokens** from the editor mapped to reviewed classes.
4. If inline styles must be retained, run a **dedicated CSS declaration-list sanitizer** on every kept `style` attribute.
5. If `<style>` is allowed, a **stylesheet sanitizer** and raw-text HTML parser policy are required; separating templates/stylesheets is usually better.
6. Validate HTML `href`, `src`, `srcset`, and URLs **separately** from CSS URLs.
7. Never write a regex to "strip `onerror` and `javascript:`" in place of an HTML sanitizer.

### Common Integration Mistake

```text
HTML sanitizer keeps style attribute
    ↓
App assumes HTML is "clean"
    ↓
Browser CSS parser receives free-form value
    ↓
Rule/value triggers out-of-policy effect
```

The fix is **inspecting sanitizer configuration and actual output**, not merely checking that a sanitizer library is installed.

Conversely, a strong CSS sanitizer **does not replace HTML sanitization**: HTML still involves event handlers, script tags, URL attributes, DOM clobbering, SVG/MathML namespaces, and other surfaces.

## 19. `<style>` Is an HTML Raw-Text Context: Never Concatenate Arbitrary Source

A stylesheet embedded in `<style>` sits inside an **HTML raw-text element**:

```html
<style>
  .card { color: #225588; }
</style>
```

If an application builds an HTML string:

```javascript
// RISKY: client-controlled CSS source embedded in HTML raw-text.
const html = "<style>" + userProvidedCss + "</style>";
```

there is a crucial boundary: **the HTML parser may encounter a closing style-element sequence inside the content before the CSS parser ever sees it**. One cannot rely solely on a CSS token escaper to claim the HTML raw-text context is safe.

Better design:

- Disallow user-submitted CSS source if only themes are needed.
- Keep server-bundled/approved stylesheets selected via authorized enum/ID.
- If user-authored CSS exists, **never concatenate raw source into HTML templates**; use coordinated HTML/CSS sanitization/serialization, or consider separate stylesheets with clear namespacing and permissions.
- For high-risk content, render inside an **isolated document** with appropriate origin/network policies.
- Test the real HTML parser and final DOM, not only the CSS AST.

**A "valid" CSS AST does not prove the text is safe to interpolate directly into every HTML context.**

## 20. CSP and Network Policies: Defense in Depth

**Content Security Policy** can curb loading styles/resources from unauthorized origins:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; object-src 'none'
```

In supporting browsers, policies can be split via `style-src-elem` and `style-src-attr` as needed. Actual policies must account for how frameworks apply inline styles, nonces/hashes, CSSOM, external stylesheets, and browser compatibility.

CSP is an additional layer, **not a CSS sanitizer**:

- If untrusted CSS source lands **inside an allowed stylesheet**, CSP cannot judge whether those rules distort layout or hide warnings.
- CSP can curtail resource requests to unknown origins, yet does not replace **URL policies, asset authorization, or server-side renderer network sandboxes**.
- Non-browser renderers such as email clients or PDF generators behave differently from standard browsers.
- Loosening `'unsafe-inline'` just to "silence errors" weakens policy; evaluate threat models, reporting, and real rendering paths first.
- CSP never decides whether user A is permitted to edit tenant B's theme.

Deploy CSP via Report-Only to observe violations before enforcing, yet remember **the absence of CSP violations does not prove CSS is safe**.

## 21. What Impact Can CSS Injection Have Without JavaScript Execution?

A common misconception is "CSS doesn't execute JavaScript in modern browsers, so no sanitizer is needed." In practice, CSS still creates significant consequences:

| Controllable capability | Impact | Control |
| --- | --- | --- |
| Layout/visibility | Hiding warnings, confirm buttons, critical notices | Property/selector allowlists |
| Overlay/UI redressing | Creating overlays or misdirecting clicks | Disallow unneeded `position`/`z-index`/`pointer-events` |
| Network resource loading | Loading external images/fonts/stylesheets | URL/resource policy, CSP/network isolation |
| State probing via selectors + URLs | In suitable DOM/browser conditions, issuing selector-matched requests | Limit selectors, URLs; avoid exposing sensitive DOM |
| Content presentation | Altering displayed text via pseudo-elements/`content` | Forbid `content` when unneeded |
| Resource exhaustion | Excessive rules, complex selectors, heavy animations/images | CSS size/AST quotas, worker budgets |
| Cross-tenant data exposure | Stylesheets/renders/caches from one tenant served to another | Object authorization and cache scoping |
| Downstream SSRF | PDF/email renderers fetching URLs or files | Server-side network/file sandbox |

**CSS injection != XSS in all cases.** XSS involves unintended script execution in the page's security context; CSS injection can cause UI manipulation, resource loading, side channels, or assist exploit chains. If CSS data breaks out of HTML `style`/`<style>` boundaries, HTML injection/XSS can still arise via a different parser.

Never evaluate risk merely by asking "does `alert()` run?". Assess **what data can leak, which UI components are affected, and which requests browsers/renderers emit**.

## 22. Isolation When Business Logic Genuinely Needs User-Authored Stylesheets

Products like website builders or report designers may require letting users write CSS. When requirements cannot be reduced to theme tokens, consider **isolating the rendering environment**.

Options depending on threat model:

- **Strict selector-scoped subtree:** works for very limited CSS, yet still requires verifying cascade, inheritance, pseudos/at-rules, and real parsers.
- **Shadow DOM:** limits scope of some stylesheets, yet is not a watertight security boundary; `:host`, `::part`, `::slotted`, and custom properties introduce interactions requiring review.
- **Sandboxed iframe:** helps separate document/DOM/interaction, yet requires governing `sandbox` flags, origins, `postMessage`, frame policies, resource loads, and parent/child access. Never enable flag combinations that defeat isolation without review.
- **Separate origin:** isolates untrusted previews from origins holding sensitive cookies/tokens or data; communicate over origin- and schema-checked channels.
- **Server-side render worker:** renders HTML/CSS/PDF inside dedicated processes/containers/VMs with deny-by-default networking, restricted filesystem mounts, timeouts, CPU/RAM/output quotas, and zero app credentials.
- **Approval/versioning:** publish only policy-reviewed CSS; store content/version/hash with revocation support.

Isolation does not repair an invalid stylesheet or make CSS "UX-safe." It **limits blast radius** if a CSS policy has a gap or an engine has a bug.

## 23. Email and PDF Renderers: Policies Must Match Target Environments

An HTML fragment rendered in a browser may also be sent to **email** or **PDF**. These environments use different parsers and possess different resource privileges:

### Email

- Email clients vary in CSS support and may drop or misinterpret properties/selectors.
- Inline styles are common for compatibility, yet that does not justify accepting arbitrary user-written CSS.
- Unintended image/font URLs create recipient tracking and privacy risks.
- For notification templates, use **reviewed templates + theme tokens**; never let senders inject full stylesheets.

### PDF/HTML-to-PDF

- Renderers often run on servers with file/network access; CSS `url()` and HTML resource URLs require **network/file policies**.
- Never let a renderer fetch internal IPs/services or arbitrary file paths merely because input passed a CSS parser.
- Cap execution time, image/font sizes, page counts, node counts, memory, and concurrent jobs.
- PDF outputs can contain links/resources/actions depending on the tool; inspect generated PDFs per requirements.
- Specific renderers and versions interpret CSS differently from browsers; test against the exact deployed engine.

A CSS sanitizer permitting only `color`/`font-size` may suit basic email. If the product must print complex charts/reports, trusted stylesheets or dedicated PDF libraries are far easier to secure than running arbitrary CSS on a privileged worker.

## 24. Authorization, Provenance, and Second-Order CSS Injection

A CSS string stored in a database does not automatically become trusted:

```text
Step 1:
  Client submits customStyle.
  Backend saves using parameterized SQL.
  => No SQL injection on write.

Step 2:
  Background renderer reads customStyle from DB.
  Embeds it into <style> or a style attribute.
  => Can cause CSS/HTML injection at render time.
```

This is **second-order injection**: a string is treated as plain data when saved, then becomes privileged syntax when rendered.

Meanwhile, keep **syntactic safety** separate from **permissions to modify/view data**:

1. Obtain the principal from a verified authentication context.
2. Check `appearance.update` or `templates.publish` permissions against the specific tenant/document.
3. Never treat client-supplied `X-Tenant-Id`, `role`, or `approved` flags as proof of authorization.
4. Check owner/tenant on image/font assets and document export paths.
5. Version themes/styles, track change provenance, and require approval where appropriate.
6. When rendering, load only the configuration belonging to the authorized tenant/object; scope cache keys by tenant + artifact version.
7. Never display tenant B's sanitized CSS/style tokens to tenant A if they contain private data or private URLs.
8. When policies/sanitizer versions change, decide explicitly whether legacy content requires **re-sanitization** before publishing/rendering.

**Sanitization is not authorization.** A properly formatted color can still be used by an unauthorized user to alter another organization's interface.

## 25. Resource Limits and Error Policies

Both sanitizers and renderers are vulnerable to resource abuse on oversized inputs:

- Extremely long CSS source, excessive comments/tokens, huge selector lists.
- Deeply nested at-rules, CSS nesting, or repetitive rules.
- Large sets of image/font URLs causing renderers to fire excessive requests.
- Valid CSS producing CPU-heavy layouts/animations.
- Single stylesheets importing massive resources.
- High concurrency of sanitize/render jobs.
- Parser errors triggering infinite retries or falling back to less-restricted code paths.

Set **feature-aligned limits**, for example:

| Resource | Control |
| --- | --- |
| Request body | Byte/character limit before the parser |
| CSS tokens/AST nodes | Caps on declarations, rules, selectors, and nesting depth |
| Property list | Maximum declaration count |
| URL resources | Permitted URL count and download quotas |
| CPU/memory | Worker/container resource budgets |
| Render wall time | Enforceable process timeouts |
| Output size | Caps on canonical CSS and HTML/PDF outputs |
| Concurrency | Per-tenant queues and quotas |
| Error policy | Reject invalid input; never retry with raw CSS |
| Logging | Never log secrets or sensitive full contents |

**Never "fail open"** by returning raw CSS when the sanitizer throws or encounters an unrecognized property. If better compatibility is desired, substitute a **reviewed default theme**, never silently passing unchecked CSS through.

In a rich-text editor, you may choose to **drop individual declarations** rather than rejecting the whole input, provided that behavior is explicitly specified, consistent, and tested. For high-security systems or CSS rendered by privileged email/PDF workers, **rejecting the entire malformed input** is usually easier to reason about.

## 26. CSS Sanitizer Test Matrix

Test in authorized environments using mock HTML/CSS fixtures; never attempt to fetch unauthorized live resources. Inspect **canonical CSS output, DOM/CSSOM, network requests, and tenant permissions**.

| Test case | Input or condition | Expectation |
| --- | --- | --- |
| Valid hex color | `color: #AABBCC` | Accepted, normalized to `#aabbcc` |
| Allowlisted color name | `color: navy` | Accepted |
| Out-of-allowlist color name | `color: red` if unsupported by policy | Rejected |
| Valid font size | `font-size: 16px` | Accepted |
| Out-of-range font size | `font-size: 99px` | Rejected |
| Unsupported unit | `font-size: 1rem` | Rejected per illustrative policy |
| Dangerous property | `position: fixed` | Rejected |
| Duplicate property | Two `color` declarations | Rejected in strict policy |
| Important flag | `color: navy !important` | Rejected |
| Complex value | `color: var(--x)` | Rejected if unsupported |
| CSS function | `font-size: calc(10px + 10px)` | Rejected |
| URL | `background-image: url(...)` | Rejected if rich text forbids URLs |
| CSS escapes | Escaped property/function names | Parser normalizes; policy enforces on tokens |
| Comments/whitespace | Comments in valid positions | Parser/serializer handles consistently |
| Parse error | Unclosed quotes/brackets | Rejected |
| CSS at-rule | `@import`, `@font-face` | Rejected in declaration-list policy |
| Arbitrary selector | `body`, `*`, `.security-warning` | Cannot alter whole page |
| Nested selector | `:is(...)`, `:has(...)` | Rejected outside supported grammar |
| Custom property | `--user-style`/`var()` | Cannot bypass value policy |
| HTML attribute quote | Value containing quotes | Does not break out of `style` attribute |
| Style element boundary | String resembling closing tag | Never puts raw source into HTML |
| HTML sanitizer | Rich text with invalid `style` | Stripped/rejected per CSS policy |
| Server-side render | CSS with out-of-policy resource | PDF worker fetches no disallowed URLs/files |
| UX-impacting CSS injection | Attempting to hide warnings/buttons | Property/selector rejected |
| DoS | Very long CSS or massive rule counts | Stopped before/at parser |
| Cross-tenant | User A edits tenant B's theme | Rejected before saving |
| Cross-tenant cache | A/B have different styles | Outputs never mix |
| Version change | Legacy CSS under updated sanitizer policy | Revalidated or blocked per rules |
| Error handling | Parser fails | Raw CSS never returned |
| Logging | Input containing mock sensitive data | Secrets not exposed in logs |

### Unit Tests for the `tinycss2` Example

```python
import pytest

def test_valid_style():
    assert sanitize_inline_style(
        "color: #AABBCC; font-size: 16px"
    ) == "color: #aabbcc; font-size: 16px"

@pytest.mark.parametrize("raw", [
    "position: fixed",
    "color: red",
    "color: #123456 !important",
    "color: var(--accent)",
    "font-size: calc(10px + 10px)",
    "background-image: url(https://example.test/a.png)",
    "color: navy; color: white",
    "@import url(https://example.test/a.css)",
])
def test_rejects_outside_policy(raw):
    with pytest.raises(ValueError):
        sanitize_inline_style(raw)
```

These tests assume `sanitize_inline_style` is imported in the test project and `pytest` is available; they illustrate **policy testing**, not proof that all CSS parsers or browsers are safe.

### Property-Based and Integration Tests

When supporting more complex CSS, add:

- Generated CSS tokens/escapes/comments/invalid syntax confirming the sanitizer does not crash.
- Assertions comparing the output AST against **policy**: no forbidden properties/at-rules/selectors/functions.
- Re-parsing **canonical output** to confirm no unexpected syntax was emitted.
- Rendering HTML in supported browsers and inspecting computed styles/DOM rather than comparing strings alone.
- Monitoring actual requests; browsers/PDF workers must never fetch out-of-allowlist URLs.
- Testing two tenants with identical template names and different styles to ensure cache isolation.
- Performance testing with large inputs, deep nesting, high rule counts, and concurrent jobs.
- Re-running tests whenever updating parsers, serializers, HTML sanitizers, or browser engines.

**A test proving only "JavaScript didn't execute" is insufficient** for evaluating a CSS sanitizer: impacts also cover layout, resources, privacy, and authorization.

## 27. Common Misconceptions

| Misconception | Reality | Proper practice |
| --- | --- | --- |
| "CSS isn't code, so it's harmless" | CSS has selectors, rules, URLs, effects, and UI impact | Threat-model by permissions and sinks |
| "HTML escaping makes CSS clean" | HTML and CSS have different grammars | Separate HTML context + CSS policy |
| "`CSS.escape()` sanitizes stylesheets" | Only serializes identifiers | Use parser + AST allowlist |
| "`CSS.supports=true` means safe" | Checks syntax/support, not policy | Typed validation and allowlists |
| "Regex stripping `@import` and `url(` suffices" | Escapes, comments, functions, parser recovery are complex | Parser/AST and URL policy |
| "Allowlisted property accepts any value" | Values can hold functions/URLs/out-of-policy tokens | Per-property value grammar |
| "Custom properties are safe data" | `var()` feeds tokens into other properties | Check consumption sites |
| "With CSP, raw CSS is safe" | CSP doesn't inspect valid rule behavior | Sanitize/allowlist and isolate |
| "Default DOMPurify is a complete CSS sanitizer" | HTML sanitization and CSS sanitization differ | Check real config/style policies |
| "Parsed into an AST means clean" | AST still contains dangerous constructs | Filter by policy and rebuild CSS |
| "Prefixing selectors with `.preview` isolates them" | CSS selectors/cascade are complex | Scoped AST policy or separate origin |
| "CSS sanitizer blocks reading other tenants' data" | Does not verify object ownership | Authorization and cache scoping |
| "PDF matches browser, so testing one suffices" | Renderers have different privileges/behaviors | Test exact engine + network/file sandbox |
| "On sanitizer error, return raw CSS" | Fail-open creates a bypass | Reject or use trusted default theme |

## 28. Code Review and Deployment Checklist

1. Does data truly need to enter CSS source, or can theme tokens/typed values replace it?
2. Is the source an HTML `style` attribute, `<style>`, stylesheet, CSSOM, CSS-in-JS, or CSS-generating template?
3. Does input come from clients, databases, webhooks, file imports, or legacy stored content?
4. Is a real CSS parser used, rather than splitting via regex or `;` and `:`?
5. Is the AST parser version-pinned/tested and configured to handle errors per policy?
6. Are **property names** and **per-property value grammars** allowlisted?
7. Are `!important`, shorthands, keywords, CSS functions, escapes, comments, and duplicate declarations handled?
8. If selectors exist, is scoping enforced on the AST rather than string prefixes?
9. Are at-rules/nested rules permitted, and is every nested construct parsed and checked?
10. Do CSS URLs, images/fonts/`@import`, or custom properties affect other resources?
11. Have URLs been parsed and checked for scheme/origin/resource owner, redirects, and base URL?
12. When outputting to HTML, are **HTML attribute/raw-text contexts** protected outside the CSS parser?
13. Does the HTML sanitizer strip `style` when unneeded, or enforce explicit CSS policies when kept?
14. Is output **reconstructed from approved ASTs/values** without falling back to raw CSS?
15. Do CSSOM/CSS-in-JS paths prevent clients from selecting arbitrary properties or full style text?
16. Have CSP, browser support, PDF/email renderers, and network sandboxes been tested in real environments?
17. Are caps set on input bytes, token/node counts, nesting, URLs, CPU/RAM/time/output?
18. Are principal, tenant, action, asset permissions, and cache scoping verified?
19. Is second-order data from DBs/templates/legacy theme versions handled?
20. If the sanitizer errors, does it fail closed with stable error codes without leaking input/secrets?
21. Do tests cover CSS parser errors, CSS escapes, URLs, selectors, DOM/UX, performance, and all render engines?
22. Does any exception allowing "free-form user CSS" have an owner, approval, sandbox, and revocation process?

## 29. Case Study: Profile Page Allowing Custom CSS

A SaaS platform lets tenants customize profile pages. The client sends:

```json
{
  "tenantId": "tenant-b",
  "customCss": ".profile { color: navy; }",
  "backgroundUrl": "https://cdn-external.example.test/asset.png"
}
```

Current backend:

```python
# UNSAFE: illustrates multiple mixed trust boundaries.
tenant_id = request_json["tenantId"]
css = request_json["customCss"]
background = request_json["backgroundUrl"]

db.save_theme(tenant_id, css, background)  # SQL uses parameters.

# Later in a render job:
html = (
    "<style>" + css + "</style>"
    + '<div style="background-image: url(' + background + ')">'
    + profile_html
    + "</div>"
)
pdf_service.render(html)
```

In this system, the web worker/PDF renderer has network access to internal services; the caller is only authorized for tenant A yet can submit any `tenantId`.

**Questions:** What independent flaws exist? If business needs only changing colors, fonts, and uploaded backgrounds, how should it be redesigned? If free-form CSS is truly required, what additional controls are needed?

### Suggested Solution: Flaw Analysis

1. **Authorization:** `tenantId` is self-asserted without checking the principal; someone in A can alter B's styling.
2. **CSS source injection:** `customCss` is saved as data then placed into `<style>` on render; parameterized SQL does not protect CSS/HTML sinks.
3. **HTML raw-text boundary:** concatenating `css` straight into `<style>` creates risk at the HTML parser, not only the CSS parser.
4. **CSS URL/resource:** client-supplied `backgroundUrl` can make the PDF worker fetch out-of-policy or internal resources, depending on engine and network.
5. **Missing selector/property/value policies:** users can write rules modifying areas outside the profile or hiding warnings.
6. **Missing resource limits:** huge CSS, image/font URLs, and rendering can exhaust CPU/RAM.
7. **Missing isolation:** the PDF renderer has broad network/file access; high impact if input steers the engine to fetch unintended sources.
8. **Profile data:** `profile_html` must also be produced by context-appropriate templates/HTML sanitizers; CSS sanitizers do not replace XSS protection.
9. **No versioning/approval:** need roles for drafting, publishing, and rolling back themes, plus per-tenant cache scoping.
10. **Second-order injection:** DB-stored input remains untrusted when consumed by background jobs.

### Design When Only Structured Themes Are Needed

The client sends only:

```json
{
  "tenantId": "tenant-a",
  "theme": "ocean",
  "accentColor": "#225588",
  "fontSizePx": 16,
  "backgroundAssetId": "asset-143"
}
```

Processing flow:

```text
HTTP request
  -> authenticate principal
  -> authorize appearance.update for requested tenant
  -> parse/validate theme enum, hex color, and font size range
  -> verify backgroundAssetId belongs to tenant, valid type and status
  -> store schema-validated config, never store CSS source
  -> render trusted HTML template + theme CSS from registry
  -> issue only approved asset URLs
  -> PDF renderer runs with network/file restrictions and resource quotas
  -> output scoped to right tenant, with audit/version/cache key
```

Example applying part of the styles on the frontend:

```javascript
function applyTheme(root, config) {
  const themes = {
    ocean: "profile-theme-ocean",
    neutral: "profile-theme-neutral",
  };
  if (!Object.hasOwn(themes, config.theme)) {
    throw new Error("Theme not permitted");
  }
  root.className = "profile " + themes[config.theme];

  if (!/^#[0-9a-fA-F]{6}$/.test(config.accentColor)) {
    throw new Error("Invalid color");
  }
  root.style.setProperty("color", config.accentColor);
}
```

This snippet does not verify tenant, asset, or provenance of `config`—those checks must be enforced on the backend before delivering config to the client. Its purpose is illustrating **typed value + fixed property**, not a general CSS sanitizer.

### When Business Logic Truly Requires Raw CSS

Add a **separate capability** featuring:

- Stylesheet parser/AST, scoped allowlists, and canonical serializer.
- Explicit selector scope, at-rule, property/value, custom property, and URL policies.
- Limits on rules/nodes/nesting/URLs and render duration.
- Previews isolated from DOM holding sensitive data/credentials.
- PDF workers stripped of app secrets and restricted in network/file access.
- Versioning, approval, revocation, tenant scoping, and auditing.
- Regression tests across the real CSS parser, browsers, and email/PDF renderers.
- Fail closed whenever the sanitizer or validator encounters unfamiliar CSS syntax.

### Minimum Test Cases

Require at least: user A cannot edit B; unknown themes rejected; invalid color formats rejected; raw stylesheets absent from new API; another tenant's background assets rejected; PDF worker fetches no out-of-policy URLs; HTML content never breaks context; outputs never mix caches; strict CSS sanitizer rejects `@import`, `url()`, `!important`, and out-of-scope selectors when disallowed.

## 30. Takeaways

**A CSS sanitizer is not merely string escaping, but a policy constraining CSS syntax and capabilities.** If you only need a color, font size, or theme, **do not accept raw CSS**: use enums, typed values, CSSOM, and app-managed stylesheets. When accepting declarations or stylesheets is unavoidable, **parse exact grammar, inspect the AST against property/value/selector/at-rule/URL allowlists, bound resources, and synthesize fresh canonical CSS**. Never treat regex blocklists, `CSS.escape()`, `CSS.supports()`, default HTML sanitizers, or CSP as complete substitutes.

Protect **HTML attribute/`<style>` contexts**, data/tenant permissions, URLs and network access, database provenance, browser/email/PDF engines, and isolation simultaneously. Accept CSS only when you know **what it is permitted to express**, **which DOM and resources it affects**, and **who is authorized to use that content**.
