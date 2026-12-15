# Reflected XSS

## 1. Objective and scope

Reflected Cross-Site Scripting, commonly called reflected XSS, occurs when data supplied by a request is returned in output that the browser interprets as executable content within the application's context. The data typically appears within the same request–response cycle rather than needing persistent storage before another user views it.

A classic example is a search page displaying the search keyword back. If the application concatenates the keyword directly into HTML, the sender can control not only displayed text but also part of the page's structure or code.

In the security requirements module, the goal does not stop at recognizing a dangerous input string. The risk must be translated into concrete requirements: which data sources can be controlled, which outputs receive the data, what the parsing context is, which component is responsible for protection, and what evidence proves the requirement is met.

After this lesson, learners will be able to:

- Describe the path of a reflected input from request to the viewer's browser.
- Distinguish reflected XSS from merely echoing data or merely creating extra markup.
- Identify commonly overlooked reflection points such as error pages and admin screens.
- Specify contextual encoding requirements, text sink selection, and HTML render path controls.
- Design acceptance criteria for both server-side rendering and client-side DOM updates.

The scope of this lesson is web applications with browser-interpreted outputs. Verification data samples in this lesson are strictly for authorized test environments; they use local markers and do not collect or exfiltrate user data.

## 2. From an ordinary feature to a security boundary

### 2.1. Search feature

Suppose a security requirements management platform has the route:

```text
GET /requirements/search?q=authorization
```

The results page displays:

```text
Search results for: authorization
```

Echoing the keyword helps users understand the results they are viewing. This is valid behavior and does not need to be removed to prevent XSS.

Risk arises if code builds the response like this:

```java
String html = "<p>Search results for: " + query + "</p>";
```

When `query` is ordinary text, the bug is hard to notice. Yet if it contains HTML structure, the browser has no information to distinguish application-authored structure from request-supplied structure.

### 2.2. Conditions forming reflected XSS

A reflected XSS flow typically has these elements:

1. A party can control data in a request that the viewer will send.
2. The application places that data into browser-interpretable output.
3. The insertion method fails to preserve the boundary between data and executable syntax.
4. The viewer opens or triggers the flow, causing the browser to process that output.

The application does not need to save the input to a database for these conditions to appear. A search page, error page, or preview screen can reflect data immediately in the response.

A URL pre-populated with input data can cause the viewer to send a request merely by opening a link. However, reflected XSS is not limited to query parameters or the GET method. Data from POST forms and other request sources must also be evaluated based on controllability and deliverability to the viewer's browser.

### 2.3. Affected assets

Code running in the application's context can affect page content and actions permitted in the user's current session. Actual scope depends on viewer privileges, browser configuration, application architecture, and other defense layers.

Do not assume impact is always reading cookies. Cookies may be configured `HttpOnly`, yet in-page code can still interact with the DOM or send same-origin requests under the user's privileges. Therefore, security requirements must protect the execution boundary rather than protecting only a single cookie attribute.

## 3. Tracing sources, transformations, and usage sites

### 3.1. Controllable data sources

Sources to consider include:

| Source | Legitimate reflection example | What to determine |
| --- | --- | --- |
| Query parameters | Search keywords, error message codes | Who can craft the value and deliver the link to viewers |
| Form fields | Re-populating input after validation failure | Does the value appear in HTML content or attributes |
| Path components | Missing resource ID on a 404 page | Is the data displayed in the error template |
| Headers or cookies | A value shown on a diagnostic page | Actual controllability and who views the response |
| Data read from URL by browser | UI echoing filters or notices | Does the value enter a text sink or an HTML sink |

Not every header can be arbitrarily set by another website in a viewer's browser. Source evaluation must rely on actual controllability; do not infer a full exploit scenario just because a value traverses the request object.

### 3.2. Data may traverse multiple transformations

A simple flow might be:

```text
Request parameter
    → decode parameter per protocol
    → business validation
    → page model
    → template or DOM update code
    → browser parses output
```

Operations such as trimming, uppercasing, length limiting, or URL decoding do not create safety guarantees for HTML. They may be needed for business logic or protocol handling, but they do not address how the string enters the output context.

For instance, a query capped at 200 characters can still alter HTML structure. Length limits reduce input surface and processing cost; they are not an HTML encoder.

### 3.3. Usage site determines protection requirements

A `query` value may appear multiple times on the same page:

```html
<p>Results for: VALUE</p>
<input name="q" value="VALUE">
<a href="/requirements/search?q=VALUE">Search again</a>
```

The three positions have different requirements. The first is HTML text. The second is a quoted text attribute. The third contains a URL parameter inside an HTML attribute.

Saying "encode query" fails to specify which positions are protected. Map each data source to every concrete usage site and mandate the mechanism matching that context.

## 4. Distinguishing easily confused phenomena

### 4.1. Data reflection is not synonymous with vulnerability

A page displaying literally:

```text
You searched for: <strong>authorization</strong>
```

while the DOM creates no `strong` element from the search value may be functioning properly. Data is reflected yet preserves its role as text.

To assess safety, inspect how the browser interprets the data, not just whether the response contains the input string again.

### 4.2. HTML injection and XSS are related but not identical

If the input `<em>test</em>` spawns an `em` element, there is evidence data became markup outside the plain text contract. This is a bug worth fixing.

However, merely adding an `em` tag does not automatically prove JavaScript code can execute. When reporting, distinguish evidence of HTML structural alteration from evidence of code execution. This distinction avoids both overstatement and missing output-contract flaws.

### 4.3. Reflected, stored, and DOM-based describe different facets

| Concept | Distinguishing point | Example |
| --- | --- | --- |
| Reflected XSS | Request data is returned in output, typically in the same cycle | Error page echoing request parameters |
| Stored XSS | Data is saved and reaches viewers through a later display flow | Stored comment rendered unsafely |
| DOM-based XSS | Bug lies in browser-side processing sending data to a dangerous interpretation point | UI code reads URL and assigns directly to `innerHTML` |

These are not mutually exclusive labels across all analyses. A flow with data reflected in a response can still become dangerous only when browser-side code inserts that value into the DOM improperly.

When a UI reads the URL itself without the server echoing the value in the response, clearly describe it as a browser-side flow. Do not force every URL-related flaw into the same server-side reflected mechanism.

## 5. Contextual defense strategies

### 5.1. For HTML text content

Data must pass through HTML text encoding or be placed into a text node via an appropriate API. For example, safe HTML source for a query containing markup can be:

```html
<p>Results for: &lt;em&gt;authorization&lt;/em&gt;</p>
```

The browser displays `<` and `>` as characters, creating no `em` element from the input.

Development teams should prefer template auto-escaping so protection applies by default, rather than relying on individuals remembering to call a function before every string concatenation.

### 5.2. For text attributes

Attribute names must be decided by the application, and values must be quoted and encoded appropriately for the attribute context.

```html
<input name="q" value="PROPERLY_REPRESENTED_VALUE">
```

Do not apply plain text attribute rules to `onclick`, `style`, `srcdoc`, or arbitrary URLs. Those attributes carry additional semantics leading to code execution, HTML parsing, or navigation.

### 5.3. For URLs

Build URL parameters using URL-specific mechanisms, check navigation destination policy when data controls URLs, and then protect the HTML position holding the URL.

URL encoding is not HTML encoding. A value URL-encoded on the wire can be decoded by the server prior to rendering; if the application concatenates the decoded result directly into HTML, output risk remains.

### 5.4. For JavaScript and CSS

Avoid placing request input directly into code strings, event attributes, or CSS. Replace with structured data passed through an appropriate channel and consumed via data APIs.

A JSON serializer producing valid JSON does not guarantee that string is safe when embedded directly anywhere inside an HTML document. If embedding data is necessary, identify all involved parsing layers simultaneously and use mechanisms supported by the framework for that exact position.

To reduce assumptions, many flows can return data via a separate JSON API and have the UI put text fields into text sinks. Regardless of approach, points placing data into HTML must remain controlled.

### 5.5. For DOM update operations

When intending only to display text, use text-accepting APIs:

```javascript
const output = document.querySelector("#query-label");
output.textContent = query;
```

Do not HTML-encode the string before assigning to `textContent`; doing so can cause users to see entities instead of original text.

Conversely, the example below asks the browser to parse the string as HTML:

```javascript
output.innerHTML = query;
```

For a plain text query label, switching to a text sink eliminates the need to build dynamic HTML there. If the product genuinely allows HTML, a separate contract with a clearly defined sanitization policy is required.

## 6. Specifying a security requirements set for reflected flows

### 6.1. Start from the threat scenario

```text
An actor can craft a request containing a chosen search value and direct
an authenticated user to the results page.

The application needs to display the search value back. That value must not
escalate the request creator's capability into deciding page markup or code
in the viewer's session.
```

This description highlights the boundary to preserve: permission to provide search data does not equate to permission to supply programs running on the results page.

### 6.2. Foundational requirement

```text
REQ-RXSS-01 — Protect reflected data at output

All request-originating data placed into HTML output must be represented
per the context of each usage site, or passed through a safe API
dedicated to that data type.

For fields specified as plain text, input must not create additional
elements, attributes, or executable code outside application-defined structure.

Scope includes success responses, validation failures, not-found responses,
and error pages under application control.
```

A statement like "filter XSS parameters at request entry" does not replace this requirement. The same value can enter multiple contexts; the request-receiving component typically does not know every downstream output position.

### 6.3. Architecturally supporting requirements

| ID | Requirement | Appropriate evidence |
| --- | --- | --- |
| REQ-RXSS-02 | HTML templates must use default escaping for dynamic data and inventory escaping bypass points | Template configuration, inventory of raw render points, and design decisions |
| REQ-RXSS-03 | Reflected text updated via JavaScript must use text sinks or equivalent framework mechanisms | DOM update sites and displayed output |
| REQ-RXSS-04 | Text attributes receiving request data must have fixed names, quoted values, and context-appropriate encoding | Templates and post-render DOM structure |
| REQ-RXSS-05 | Error flows and response-generating middleware must follow the same output contract as success flows | Representative error responses and response-generation code |
| REQ-RXSS-06 | Do not store or transmit HTML-encoded copies as if they were canonical business data shared across all outputs | Data contracts and paths to outputs |
| REQ-RXSS-07 | Every change introducing a new reflection point must identify source, context, protecting component, and acceptance criteria | Feature design or change records |

Each requirement should have an owning team and verification scope. Without identifying where enforcement happens, the requirement risks becoming an advisory note nobody fully implements.

### 6.4. Conditions that should not be merged into one metric

Do not use a single metric like "100% of inputs escaped." Not every input enters HTML, and not every HTML position uses the same encoder.

A more meaningful metric is that every reflection point inventoried within feature scope has an appropriate handling mechanism and acceptance evidence. This inventory must be updated whenever adding pages, templates, error pages, or DOM-building code.

## 7. Java example with model and template

### 7.1. Separate data from HTML generation

The example below shows a Spring MVC controller receiving `query` and placing raw data into the model. It illustrates the display flow only and omits search business logic:

```java
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@Controller
public class RequirementSearchController {

    @GetMapping("/requirements/search")
    public String search(
            @RequestParam(name = "q", defaultValue = "") String query,
            Model model) {

        model.addAttribute("query", query);
        return "requirement-search";
    }
}
```

The controller neither concatenates `query` into an HTML string nor pre-HTML-encodes it before adding to the model. Output context is resolved in the template.

With an HTML template using Thymeleaf, rendering can be:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="UTF-8">
  <title>Search security requirements</title>
</head>
<body>
  <form method="get" th:action="@{/requirements/search}">
    <label for="q">Keyword</label>
    <input id="q" name="q" type="text" th:value="${query}">
    <button type="submit">Search</button>
  </form>

  <p>Results for: <span id="query-label" th:text="${query}"></span></p>
</body>
</html>
```

`th:text` is used to display text; attribute values pass through the template's attribute-handling mechanism. The implementation team must preserve proper HTML template mode and escaping behavior of the engine in use.

Changing `th:text` to an unescaped render path alters the field's guarantees. That is not a harmless formatting tweak when data originates from requests.

### 7.2. Validation still has its own role

A search feature may limit query length, normalize whitespace, or reject formats violating business rules. These rules are needed for correctness and availability, yet they do not replace template escaping.

If validation fails and the re-entry page displays the exact rejected value, that display position must still be protected. Never treat input as safe merely because it sits on an error page.

### 7.3. Do not use a mechanism that encodes the entire response

An HTML response contains both fixed markup and dynamic data. HTML-encoding the entire response turns the application's own markup into text. Applying a generic filter to all API strings instead lacks the information to know which strings go to HTML, URLs, or JSON.

The proper design attaches protection mechanisms to render locations or output-building APIs. That way, each component is accountable for the exact context it actually knows.

## 8. Commonly overlooked reflection paths

### 8.1. Not-found pages

A 404 page may display the requested path back:

```text
Resource not found: /requirements/value-from-request
```

If middleware or the web server builds this via HTML string concatenation, the error page becomes a reflection point. Main application templates escaping properly do not protect an error page generated by a different mechanism.

### 8.2. Validation and error messages

Messages like "value X is invalid" frequently interpolate input back. An input rejected at the business layer can still pose a risk if the error message renders it as HTML.

Requirements must cover application-generated messages, messages passed across redirects, and client-side error rendering. How a message is transported does not eliminate responsibility for handling the final context.

### 8.3. Diagnostic or admin pages

That viewers are internal staff does not make request data trustworthy. These pages may display paths, headers, or parameters to aid operations; each value must still be kept as data.

A high-privilege admin screen can also magnify impact if execution boundaries break. Inventory scope must be based on where data appears, not solely on which user roles may open the page.

### 8.4. Two render paths for the same feature

Initial page load may be protected by a server template, while subsequent filtering calls an API and builds the DOM via JavaScript. Accepting only initial render can leave browser-side update paths unchecked.

Conversely, a UI using a proper text sink after API calls does not prove the initial template handled pre-embedded data properly. Both flows must be identified per actual architecture.

## 9. Designing observable verification

### 9.1. Do not merely search for strings in the response

A tool seeing a parameter reappear in a response has only detected a reflection point. You must determine whether the string sits in HTML text, an attribute, a script, JSON data, or content returned under another type.

A properly serialized JSON response delivered with the right content type does not become reflected XSS merely for containing `<`. However, if the UI extracts that field and passes it into an HTML sink, risk arises at that subsequent usage step.

Therefore, verification criteria must observe both responses and browser outcomes when functional flows include client-side processing.

### 9.2. Levels of evidence

| Observation level | What is proven | What is not automatically proven |
| --- | --- | --- |
| Response contains input | A data reflection point exists | Browser will execute code |
| Input creates extra elements or attributes | Data and structural contract is broken | All forms of code will execute in all configurations |
| Test marker is created by code in page context | Execution occurs under described test conditions | All accounts or deployment configurations share identical impact |
| Output tested accurate across listed render paths | Corresponding requirements have passing evidence | Uninventoried render paths are also safe |

This distinction keeps evidence scope accurate in reports. It also supports verifying defense without depending on a single payload.

### 9.3. Representative test data

| Data | Expectation for plain text field |
| --- | --- |
| `authorization` | Displays Vietnamese/Unicode text accurately |
| `R&D <Ops>` | Preserves character meaning; creates no elements from input |
| `"test" and 'role'` | Does not break out of quoted attribute values |
| `<em>test</em>` | Displays literally instead of creating an `em` tag |
| `&lt;em&gt;` | Preserves exact literal string entered by user; no auto-decoding into a different content contract |
| Empty string | Displays or omits label per product design |
| String at valid length limit | Not improperly truncated or corrupting output |
| `Access control 🔐` | Preserves valid Unicode per data contract |

These values test output properties and correctness. If needing to demonstrate execution capability in an isolated test environment, use a local marker instead of reading cookies or sending external requests:

```html
<script>window.__reflectedXssProbe = "rfx-01";</script>
```

This is a test value for contexts where input can reach the HTML document parser. It is not a universal payload for all contexts, and its failure to run in one flow does not prove that flow is safe.

For properly protected plain text fields, this string must stay data: creating no script element from input and setting no marker. Reset test state before each case to avoid mistaking an old marker for the current request's result.

### 9.4. Example flow-based acceptance criterion

```text
Given:
  The search page accepts q from the request.
  q is specified as plain text and displayed in the results label.

When:
  A user opens the page with q containing angle brackets, quotes, &, and sample markup.

Then:
  The label's text content matches q per the published normalization contract.
  No new elements or attributes are created by q.
  The value inside the search input remains accurate per field contract.
  No code from q executes in the page.
```

If the feature updates without reloading the page, add the same conditions for that operation. If validation fails and shows a re-entry page, that page needs its own criteria too.

Do not expect every byte sequence to remain identical across every parser. Some characters undergo normalization rules or are rejected by data contracts. Criteria should specify valid values and expected normalization outcomes rather than leaving behavior implicit.

## 10. Why familiar measures are insufficient

### 10.1. Blocking dangerous keywords

A blocklist looking for words like `script` cannot identify every structure browsers can interpret. It can also block legitimate technical document content while failing to protect attribute contexts or other positions.

When business rules require a narrow input set, allowlists can be useful validation. Yet data passing validation still must enter outputs properly.

### 10.2. Using POST instead of GET

The POST method changes how requests are constructed and shared, but does not make the HTML parser safer. If the response reflects data in the wrong context, the output bug remains.

Requirements must protect the reflection site rather than treating an HTTP method as an encoding mechanism.

### 10.3. Relying solely on HttpOnly or SameSite

`HttpOnly` restricts JavaScript from reading cookies carrying that attribute. `SameSite` governs whether browsers send cookies in cross-site scenarios. Neither determines whether a string becomes code in an HTML document.

Cookie attributes still require proper design for their own goals, yet they do not replace output XSS defenses.

### 10.4. Relying entirely on CSP or edge filters

A well-crafted Content Security Policy can restrict certain execution paths and reduce impact. Edge filters can also help detect or block certain request patterns.

These measures do not make context-mismatched HTML concatenation right. If a test sample fails to execute due to CSP, document that defense layer while still determining whether data created out-of-contract markup.

Encoding and text sink requirements must have independent evidence. Policy configurations can vary across environments or features; never rely on them as sole evidence for all reflection points.

### 10.5. Treating URL encoding in links as sufficient handling

A link may carry data in valid percent-encoding. After the framework parses parameters, the application receives the business character string. That string is what enters the template.

Encoding for URL transport and representing during rendering are two separate boundaries. Do not repeatedly decode or arbitrarily alter data to guess what the sender encoded; define the protocol contract and final usage context.

### 10.6. Evaluating via a single manual check

Failure to reproduce a case can result from wrong context, session state, browser policies, or how data entered the page. It does not prove all reflection points are protected.

Acceptance should combine flow inventory, implementation mechanism, and output observation. When a test probe fails, understand the cause rather than interpreting every negative result as safe.

## 11. Managing requirements across the development lifecycle

### 11.1. Tying requirements to assets and reflection points

A brief record for the search page may include:

```text
Asset: viewer session and UI integrity.
Data source: query parameter q.
Controllable by: anyone crafting requests or links to the search page.
Reflection points: results label and value attribute of input box.
Contexts: HTML text and quoted text attribute.
Controls: template escaping; text sink for browser-side updates.
Evidence: templates, DOM update sites, and flow-based acceptance results.
```

From here, requirements trace directly to implementing components and verification cases. Adding a "search again" link requires adding the URL-containing position and its handling mechanism to the record.

### 11.2. Identifying owners of off-main-flow responses

Error pages may be managed by platform teams, middleware, or edge services. Without clear accountability, UI teams may assume errors belong to backend, while backend assumes all HTML belongs to frontend.

Requirements should state which component generates the response and which team supplies evidence. Different layers may use different implementation mechanisms while meeting the same contract keeping data in the data position.

### 11.3. Managing intentional HTML rendering exceptions

An HTML preview feature may allow markup by design. It should not be evaluated under the same plain text contract as a search query.

Exceptions must describe content provenance, allowed HTML subset, chosen sanitization or isolation method, and privileges accessible to that content. A variable named `trustedHtml` or a comment saying "checked" does not grant raw rendering permission.

Without an approved content contract, the default choice for reflected data is rendering as text in appropriate positions.

### 11.4. Maintaining evidence during architectural changes

Changes such as switching template engines, adding live search, adopting a rich text component, or replacing error handlers can introduce new parsing locations without changing business APIs.

Consequently, the definition of done for changes must include updating the source-and-usage map. Old evidence remains valid only within the render mechanism and context it verified.

## 12. Complete specification for a sample feature

A concise specification for the security requirements search page could state:

```text
Feature:
  Users search requirements by keyword q and see the entered keyword back.

Data contract:
  q is plain text. Length and normalization rules are defined by
  business rules. Markup inside q must not be interpreted as formatting requests.

Output scope:
  - Keyword display label on the results page.
  - Input field value on results and validation-failure pages.
  - Non-reloading results update flow, if any.

Security requirements:
  - Each position uses a representation mechanism matching its context.
  - Never pass q into raw HTML render paths or executable code strings.
  - Element structure and attribute names are determined by the application.
  - Valid data must display accurately per contract, including Vietnamese text.

Acceptance:
  - HTML-significant characters and quotes do not break DOM structure.
  - No code from q executes in application context.
  - Initial render, validation failure, and UI updates all pass.
  - Evidence identifies exact template or DOM API protecting each position.
```

Reflected XSS is controlled when permission to supply request data does not become permission to supply page structure or programs to the viewer's page. A verifiable security requirement connects data source, output context, protection mechanism, and evidence across every display flow.
