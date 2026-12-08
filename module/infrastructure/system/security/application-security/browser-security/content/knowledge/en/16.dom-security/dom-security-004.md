# outerHTML and DOM Security Boundaries

`outerHTML` is a DOM element property used to read or replace an entire element with an HTML fragment. It is convenient when rebuilding a UI region, but it is also an entry point that feeds data into the browser's HTML parser. If the assigned string contains data controlled by a user or external system, the application can generate unintended DOM nodes and open a path for DOM-based XSS.

This lesson focuses on how `outerHTML` works, why its setter is an HTML injection sink, how to choose safer APIs, and how to combine HTML sanitizers with Trusted Types and Content Security Policy (CSP).

## Learning Objectives

After this lesson, you can:

- Distinguish between the read and write behavior of `outerHTML`.
- Explain why assigning untrusted strings to `outerHTML` can lead to DOM XSS.
- Identify data flows from untrusted sources to HTML sinks in browser code.
- Choose `textContent`, node-creating APIs, or an HTML sanitizer suited to your needs.
- Use Trusted Types to control which locations are allowed to receive HTML.
- Test and review flows that use `outerHTML` in an application.

## 1. What Does `outerHTML` Do?

`outerHTML` behaves differently depending on how it is used.

| Usage | Behavior |
|---|---|
| Reading `element.outerHTML` | Returns the serialized HTML string of the element itself, including its tag representation and child markup (if any). |
| Assigning `element.outerHTML = value` | Parses `value` as an HTML fragment in the appropriate context, then replaces the target element with the created nodes. |

Example reading HTML:

~~~js
const card = document.querySelector("#profile-card");

console.log(card.outerHTML);
// Example: <article id="profile-card"><h2>An</h2></article>
~~~

Example replacing an element:

~~~js
const card = document.querySelector("#profile-card");

card.outerHTML =
  '<article id="profile-card"><h2>New profile</h2></article>';
~~~

After the assignment, the old element is replaced by the new element. The `card` variable still references the old node that has been detached from the DOM tree. If subsequent lines continue modifying `card`, those changes may not appear on the page.

~~~js
const oldCard = document.querySelector("#profile-card");

oldCard.outerHTML =
  '<article id="profile-card"><h2>New profile</h2></article>';

// oldCard is still the old node, not the newly inserted article.
console.log(oldCard.isConnected); // false
~~~

This distinction matters when modifying the DOM in applications where multiple components depend on the same node. It can also lose event listeners attached directly to the old element, JavaScript state stored on the node, and references held by other code. Event delegation on a surviving parent element may continue working, but listeners attached to the replaced node do not automatically transfer to the new node.

The `outerHTML` setter parses HTML in the context of the parent element. Therefore, the same string can produce different node trees in contexts such as HTML tables or lists. Do not treat this operation as a pure string replacement: the browser is running its HTML parser and updating the DOM tree.

## 2. Why Is the Setter Security-Sensitive?

Applications often receive data from many sources:

- Input fields, comment contents, display names, or profile descriptions.
- URL parameters, fragments after `#`, data from `postMessage`.
- API responses, CSV imports, or content provided by third-party services.
- `localStorage`, `sessionStorage`, IndexedDB, and data stored from previous sessions.
- `data-*` attributes or content injected into the page by the server.

These sources do not automatically become trustworthy just because the data passed through a server, was stored in a database, or was read from the same origin. Data can be created by another user, modified before storage, or come from a service the application does not control.

A DOM XSS flow typically looks like:

~~~text
Untrusted data source
        |
        v
Read data in JavaScript
        |
        v
HTML string concatenation or improper handling
        |
        v
Assign to outerHTML
        |
        v
Browser parses and inserts nodes
        |
        v
Active content may execute in the application's origin
~~~

The `outerHTML` setter is an HTML injection sink because the input string is interpreted as HTML structure. When untrusted data can control the generated structure, an attacker can introduce event attributes, dangerous URLs, or HTML elements with active behavior into the page.

The following example illustrates the flaw. Never deploy this test snippet to a real page with users; run it only in a local lab page:

~~~js
const target = document.querySelector("#preview");
const untrustedMarkup =
  "<img src=x onerror=\"alert('DOM XSS')\">";

target.outerHTML = untrustedMarkup;
~~~

If the browser fails to load the image and page policy allows inline event handlers, the `onerror` handler can run in the page's context. A page with a strict CSP may block some of these execution paths, but CSP does not turn inserting untrusted HTML into a safe operation.

Key points to remember:

- `<script>` tags created through fragment HTML parsing operations such as `innerHTML` or `outerHTML` usually do not execute like scripts loaded directly from the document. This is no reason to trust the HTML string: event attributes, URLs with dangerous schemes, embedded elements, and other constructs can still create unwanted behavior.
- The severity depends on node type, attributes, browser, parsing context, and active security policies.
- Inserted content can trigger resource loads, create fake forms or links, alter the UI to deceive users, or run code when an event occurs.
- When code runs in the application's origin, it can manipulate the DOM and perform actions permitted to the current user. Cookies with the HttpOnly flag cannot be read directly via JavaScript, yet that does not eliminate the other impacts of XSS.

Therefore, evaluate the entire data flow rather than merely searching for a string that looks dangerous.

## 3. Common Vulnerability Patterns

### 3.1 Interpolating Data into HTML Strings

~~~js
function renderProfile(user) {
  const current = document.querySelector("#profile");

  current.outerHTML =
    '<section id="profile">' +
      "<h2>" + user.displayName + "</h2>" +
      "<p>" + user.biography + "</p>" +
    "</section>";
}
~~~

`displayName` and `biography` may contain characters that form HTML tags or attributes. String concatenation does not automatically encode data. If a field contains user-controlled markup, the browser parses that markup when the setter runs.

Similar flaws appear when:

- Using template literals to build an HTML snippet from API data.
- Reading query string content and concatenating it into markup.
- Trusting that data retrieved from `localStorage` is always safe.
- Filtering only a few strings like `<script>` or `javascript:`.
- HTML-encoding with an unsuitable function and then placing the result into a different HTML context.

### 3.2 Stripping Only Script Tags

Removing `<script>` strings with regular expressions is not a reliable HTML sanitization method. HTML has many ways to represent nodes and attributes; moreover, the parser normalizes markup during parsing. Constructs such as event handlers, URLs, SVG, or embedded elements are not adequately handled by deleting a single text pattern.

### 3.3 Trusting That Data Was Encoded Elsewhere

Output encoding must match the final context. A string safe to display as text may be unsafe when interpreted as HTML, an attribute, a URL, or JavaScript. If data was encoded for one context and then decoded, concatenated, or placed into another context, the protection can break down.

With `outerHTML`, the question to answer is: is the data allowed to become markup? If not, keep it as text or DOM nodes.

## 4. Reading `outerHTML` Also Requires Intention

Reading `outerHTML` does not re-parse the string and does not create XSS by itself. However, the result is an HTML string that can become a data source for another sink if stored, transmitted, or re-inserted elsewhere.

Do not treat the read result as sanitized data:

~~~js
const serialized = document.querySelector("#comment").outerHTML;

// Unsafe if serialized or part of it is re-inserted
// into an HTML sink without appropriate processing.
someOtherElement.outerHTML = serialized;
~~~

Limitations of serialization:

- The result is an HTML representation of the DOM tree at the time of reading, not a verbatim copy of the original source HTML.
- Changes to attributes or DOM structure may be reflected in the string; runtime state such as JavaScript-registered event listeners is not serialized into markup.
- Do not rely on `outerHTML` to clone the complete state of a UI component.
- If markup contains sensitive data, logging the entire string or sending it to monitoring systems can leak data.

If the goal is to get text content, use `textContent`. If you need to inspect DOM structure for debugging, limit what is logged and avoid feeding that string back into an HTML sink.

## 5. Choosing Safe APIs Based on Intent

The best approach is usually not to construct HTML from strings at all. Choose APIs that express the application's exact intent.

### 5.1 Displaying Text Only: Use `textContent`

~~~js
const heading = document.createElement("h2");
heading.textContent = user.displayName;

const description = document.createElement("p");
description.textContent = user.biography;

const profile = document.createElement("section");
profile.id = "profile";
profile.append(heading, description);

document.querySelector("#profile").replaceWith(profile);
~~~

`textContent` creates text content. Characters such as angle brackets or HTML-tag-like strings are displayed as text, not interpreted as nodes by the parser. This is the right choice for names, titles, plain-text descriptions, error messages, and user content that does not need HTML formatting.

You can use `insertAdjacentText` or `replaceChildren` with nodes and text strings depending on the structure you need to build. When passing strings to APIs that accept a `Node` or text strings such as `append` and `replaceChildren`, strings are converted to text nodes rather than HTML.

### 5.2 Needing UI Structure: Create Nodes and Set Attributes Separately

~~~js
function buildProfile(user) {
  const profile = document.createElement("section");
  profile.id = "profile";

  const heading = document.createElement("h2");
  heading.textContent = user.displayName;

  const biography = document.createElement("p");
  biography.textContent = user.biography;

  profile.append(heading, biography);
  return profile;
}

const oldProfile = document.querySelector("#profile");
oldProfile.replaceWith(buildProfile(user));
~~~

This separates structure from data. Text data is assigned via `textContent`; attributes are set through the corresponding DOM APIs. Use an allowlist of permitted attributes instead of accepting arbitrary attribute names from input data.

### 5.3 Needing Links: Validate URLs per Application Policy

Do not assign untrusted URLs to `href` or `src` without validation. Validation must inspect protocol and destination according to product needs. The following example accepts only HTTPS links to the same origin:

~~~js
function buildProfileLink(label, rawHref) {
  const link = document.createElement("a");
  link.textContent = label;

  try {
    const url = new URL(rawHref, window.location.origin);

    if (
      url.protocol === "https:" &&
      url.origin === window.location.origin
    ) {
      link.href = url.href;
    }
  } catch {
    // Invalid URL: keep content as text, do not create href.
  }

  return link;
}
~~~

If the product needs links to external domains, define an explicit hostname allowlist, accept only required protocols, and consider policies for links opening in new tabs. Do not use superficial string checks to decide whether a URL is safe.

### 5.4 Needing to Replace an Element: Use Nodes with `replaceWith`

`replaceWith` accepts nodes or text strings. When you need to replace an entire element, you can create a new node and replace the old element. This keeps untrusted data as text and avoids feeding strings into the HTML parser.

~~~js
const oldElement = document.querySelector("#status");
const message = document.createElement("p");

message.id = "status";
message.className = "status-message";
message.textContent = serverMessage;

oldElement.replaceWith(message);
~~~

## 6. When a Product Genuinely Needs User-Supplied HTML

Some features require rich formatting, such as an article editor, comments with lists, or descriptions supporting links. In that case, the application must explicitly decide which HTML is permitted to exist and use a maintained, parser-aware HTML sanitizer.

DOMPurify is a popular option for sanitizing HTML in the browser. Configuration must match the feature, and tags and attributes should be kept to a minimum.

Example of a feature allowing only paragraphs, emphasis, lists, and links:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: [
    "p", "strong", "em", "ul", "ol", "li", "a", "br"
  ],
  ALLOWED_ATTR: ["href", "title"]
});

target.outerHTML = cleanHtml;
~~~

The example above illustrates sanitizing before assignment. In an application with Trusted Types enforcement enabled, the setter requires a `TrustedHTML` value; an ordinary `cleanHtml` string will be rejected. The next section covers combining the two mechanisms.

When using an HTML sanitizer, keep these principles in mind:

1. Use a parser-based library that is regularly updated and has a vulnerability tracking process.
2. Explicitly define the allowed tags, attributes, and protocols for the feature. Do not enable all of HTML if the product only needs a small subset.
3. Sanitize at the boundary right before passing data into the HTML sink. Do not append strings or alter markup after the sanitization step in ways that could reintroduce dangerous content.
4. Do not use an HTML sanitizer to replace URL checks, permission checks, or business data validation.
5. Do not reuse sanitized output in different contexts such as JavaScript, CSS, or arbitrary HTML attributes. Each context needs appropriate handling.
6. Test the configuration with nested tags, attributes, URLs, and markup cases that the actual feature may receive.

A sanitizer should never be written by manually deleting suspicious strings with regex. HTML is a language with complex parsing rules; a sanitizer must understand the structure the browser will produce.

## 7. Using Trusted Types to Control HTML Sinks

Trusted Types is a browser mechanism that helps applications control sensitive APIs capable of accepting strings and creating DOM. When enabled via CSP, protected sinks require a trusted typed value such as `TrustedHTML`, rather than accepting ordinary strings.

Trusted Types does not sanitize data itself. The application must create responsible policies, and policies must apply an appropriate sanitizer. A policy that merely returns the input unchanged defeats the purpose of the protection.

Example combining DOMPurify with a policy:

~~~js
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      ALLOWED_TAGS: [
        "p", "strong", "em", "ul", "ol", "li", "a", "br"
      ],
      ALLOWED_ATTR: ["href", "title"],
      RETURN_TRUSTED_TYPE: false
    });
  }
});

const trustedMarkup = htmlPolicy.createHTML(untrustedHtml);
target.outerHTML = trustedMarkup;
~~~

In the `createHTML` callback, DOMPurify returns a sanitized string via `RETURN_TRUSTED_TYPE: false`. The policy itself wraps that result into `TrustedHTML`. Specific usage must match your DOMPurify version and application deployment environment.

You can instruct the browser to enforce Trusted Types via CSP:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

When this policy is supported and enforced, protected sinks reject ordinary strings. Only policies with allowed names can be created. Depending on browser and environment, support levels can vary; check the product's browser matrix and monitor enforcement errors in the console.

Principles for designing policies:

- Create policies in a controlled central location, not arbitrarily inside individual components.
- Name policies after their purpose and restrict allowed names in CSP.
- Use a proven sanitizer inside the callback.
- Do not provide pass-through policies that accept a string and return the string unchanged.
- Do not turn every string into `TrustedHTML` just to make errors disappear.
- Track remaining sinks that still accept strings and address them per data flow.

If an application needs a default policy to support a migration phase, that policy must contain real sanitization logic and be monitored. Never use a default policy as a way to ignore errors everywhere.

## 8. CSP Is a Supplementary Defense Layer

Content Security Policy restricts the sources and content types the browser is allowed to load or execute. CSP can reduce the impact of some HTML injection bugs, for instance by restricting inline scripts and script sources. Combining `require-trusted-types-for 'script'` can help block strings from entering HTML sinks protected by Trusted Types.

CSP remains a supplementary defense layer:

- CSP does not prove an input HTML string is safe.
- CSP does not replace using `textContent`, DOM APIs, or an appropriate sanitizer.
- An overly broad policy can reduce defensive effectiveness.
- Policies must be deployed, tested, and monitored in real application contexts.

Start from a policy suited to your application, use report-only mode if your deployment process requires observation first, and then enforce once legitimate violations have been resolved. Never add broad exceptions just to keep an unsafe sink working.

## 9. Frameworks and Direct DOM Code

UI frameworks usually provide automatic escaping mechanisms when rendering text. However, those mechanisms apply only within the APIs managed by the framework.

For example, React has `dangerouslySetInnerHTML`, Vue has `v-html`, and other frameworks have similar APIs to insert HTML. These APIs must be treated as HTML sinks and should only receive content processed according to application policy.

Calling `outerHTML` directly on a framework-managed node can break the framework's DOM ownership assumptions. The virtual DOM or framework update system may continue assuming the old node still exists, leading to inconsistent UI or errors on subsequent renders.

Let the framework manage the lifecycle of its nodes. If you must integrate a DOM-manipulation library, use official integration points such as refs or lifecycle hooks, and isolate the DOM region the library is permitted to manage. Regardless of the framework used, untrusted data must still be handled properly before entering an HTML sink.

## 10. Testing `outerHTML` Usage

Testing must verify both intended behavior and that data cannot turn into unintended markup.

### 10.1 Testing Text Display

Use a test string containing special characters:

~~~js
const sample = '<img src=x onerror="alert(1)">';

const output = document.createElement("p");
output.textContent = sample;

document.querySelector("#result").replaceChildren(output);
~~~

Expected result: the page displays the exact string as text; no image element is created and no new event handler exists in the DOM.

### 10.2 Testing Sanitized HTML

For rich-text features, create a test suite covering:

- Valid tags permitted by the feature.
- Tags outside the allowlist.
- Event attributes such as `onerror` and `onclick`.
- URLs with disallowed protocols.
- Nested HTML, malformed markup, and duplicate attributes.
- Cases with SVG or embedded elements if the application handles those content types.

Expected results must be defined per product configuration. Do not just check that the output string differs from the input string; inspect the final DOM tree and its behavior.

### 10.3 Testing Trusted Types

In a browser supporting enforcement, enable a test CSP and confirm:

- Assigning an ordinary string to `outerHTML` is rejected.
- Values produced by an approved policy are accepted.
- Unsanitizing policies or disallowed policy names cannot be created.
- The console and CSP reports accurately record remaining violating sinks.

In automated tests, inspect final nodes, attributes, and node connection state. Avoid relying on `alert` calls as the sole signal; that behavior depends on CSP, the test environment, and how the browser processes events.

### 10.4 Source Code Review

Locate points capable of parsing HTML, then trace back to the data source:

~~~text
outerHTML
innerHTML
insertAdjacentHTML
document.write
Range.createContextualFragment
DOMParser.parseFromString
~~~

For each location found, document:

1. Where does the data come from?
2. Who can control that data?
3. Should the data be used as text or markup?
4. Is there a sanitizer or Trusted Types policy in front of the sink?
5. Does any operation modify the string after sanitization?
6. Are created nodes inside a DOM region managed by a framework?
7. Are there regression tests for malicious data cases?

Not every use of `outerHTML` is a vulnerability. Static markup controlled by the application and free of untrusted data can be a legitimate case. Still, you must clearly understand the sink, data source, and how that code is maintained.

## 11. Practice Exercises

Perform these in a local lab page without real data or real accounts.

### Exercise 1: Observing the Getter and Setter

Create an element with id `demo` and a button. When the button is clicked, read `outerHTML` and display the result using `textContent` in a log area.

Then replace the `demo` element with a new node. Check `isConnected` on the old reference and find the new node using `document.querySelector`. Note the difference between the JavaScript reference and the rendered DOM tree.

### Exercise 2: Comparing an HTML Sink and a Text API

Take the same test string containing angle brackets and an event attribute. Insert the string into an element using `textContent`; in a separate lab area, try assigning it via `outerHTML`.

Inspect the DOM tree in DevTools. Record which string creates a text node and which is interpreted by the parser into elements or attributes. Only use harmless payloads in the lab environment.

### Exercise 3: Building a Safe Profile Component

Write a function that constructs a profile containing a title, description, and link. Use `createElement`, `textContent`, and allowlist-based URL validation. Do not concatenate user data into HTML strings.

Test with names containing angle brackets, descriptions with HTML-tag-like strings, malformed URLs, and URLs with disallowed protocols. Confirm content displays as expected and no unintended nodes are created.

### Exercise 4: Adding Rich-Text Support

If the lab requires displaying rich text, integrate DOMPurify with a small allowlist. Create test cases for disallowed tags, attributes, and URLs. Then enable Trusted Types enforcement on a supporting browser and update each sink to accept only `TrustedHTML` created by an approved policy.

Record console errors before and after fixing. Explain why Trusted Types does not replace an HTML sanitizer.

## 12. Code Review Checklist

Before approving a change that uses `outerHTML`, confirm:

- [ ] There is a clear reason to create HTML instead of DOM nodes or text.
- [ ] Every piece of data entering markup has an identified origin and trust level.
- [ ] Plain-text data goes through `textContent` or an equivalent text API.
- [ ] Rich-text HTML is sanitized using an appropriate library and explicit allowlist configuration.
- [ ] URLs and sensitive attributes are validated against dedicated policies.
- [ ] No string concatenation or risky edits occur after sanitization.
- [ ] Trusted Types is enabled where supported by the environment, with responsible policies.
- [ ] CSP is configured as a supplementary defense layer.
- [ ] Node replacement does not break listeners, references, or framework lifecycles.
- [ ] Tests verify the final DOM tree and intended behavior.

## 13. Self-Check Questions

**1. How do reading `outerHTML` and assigning `outerHTML` differ?**

Reading the property returns the serialized string of the element. Assigning the property instructs the browser to parse an HTML string and replace the target element with the created nodes.

**2. Why is the `outerHTML` setter called an HTML injection sink?**

Because the input string is interpreted as markup. If untrusted data controls that string, it can create unexpected nodes or attributes and lead to DOM XSS.

**3. Why is stripping `<script>` tags insufficient to sanitize HTML?**

HTML has many other active constructs, such as event attributes, dangerous URLs, and embedded elements. String deletion does not fully understand how the parser builds the DOM.

**4. When you only need to display a plain-text comment, which API should you use?**

Use `textContent` or a text-node creation API. There is no need to pass content through the HTML parser.

**5. What two things do DOMPurify and Trusted Types solve?**

DOMPurify sanitizes HTML structure according to a configured policy. Trusted Types controls data entering protected sinks and requires values created by trusted policies.

**6. Why is a pass-through Trusted Types policy dangerous?**

Because it marks every string as trusted without validating or sanitizing it. This removes the guardrail Trusted Types was enabled to provide.

**7. What happens to a variable referencing an element after assigning `outerHTML`?**

The variable still points to the old node that was replaced out of the DOM tree. To manipulate the new node, re-query it from the DOM or keep a reference to the created node.

**8. Does CSP replace HTML sanitization?**

No. CSP can reduce the execution capability of certain content and Trusted Types can block strings at protected sinks, yet applications must still pick appropriate APIs and sanitize HTML when features genuinely require markup.

## Key Takeaways

`outerHTML` is a useful DOM manipulation API, yet its setter feeds strings into the HTML parser. Prefer plain text and explicitly constructed DOM nodes. Accept HTML only when the product genuinely needs rich formatting, and when it does, enforce an appropriate sanitizer, responsible Trusted Types policies, and testing against the final DOM tree.
