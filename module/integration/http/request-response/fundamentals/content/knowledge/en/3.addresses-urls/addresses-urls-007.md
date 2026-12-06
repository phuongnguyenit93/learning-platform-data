# Fragments and URL Parts Not Sent in Standard HTTP Requests

When reading online documentation, you may come across two links:

~~~text
https://docs.example.com/http/guide.html#request
https://docs.example.com/http/guide.html#response
~~~

The two addresses take the user to different sections of the document. However, if a browser needs to fetch the document from the server, **both URLs normally produce the exact same HTTP request target**: **/http/guide.html**. The part after **#** is called the **fragment**. It helps client-side software locate a position or sub-content inside the received resource, rather than automatically becoming a parameter sent to the HTTP server.

This lesson belongs to the **Addresses and URLs** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. We will trace fragments through URLs, HTTP request-response, browser navigation, redirects, Java, caches, and common debugging scenarios. It is important to understand both what is **not transmitted** and real-world exceptions: JavaScript can *deliberately* send fragment data in another request, but that is not the default behavior when constructing an HTTP request from a URL.

**After this lesson, you will be able to:**

- Identify a fragment and distinguish it from **path**, **query**, and the HTTP request body.
- Explain why **#intro** does not appear in an HTTP/1.1 request line or in the HTTP/2/HTTP/3 **:path** pseudo-header.
- Describe how browsers handle fragments in HTML, SPA hash routing, and other representation types.
- Distinguish fragments *inherited* in some HTTP redirects from fragments *sent to the server*.
- Understand the impact of fragments on caching, logs, referrers, and sensitive data.
- Read fragments in Java, properly encode **#** when needed as data, and solve practical exercises.

## 1. Where is the fragment in URL structure?

For HTTP(S), a common URL has the form:

~~~text
scheme://authority/path?query#fragment
~~~

Example:

~~~text
https://docs.example.com:8443/guide/http.html?lang=vi#headers

scheme    = https
host      = docs.example.com
port      = 8443
path      = /guide/http.html
query     = lang=vi
fragment  = headers
~~~

Each part plays a different role:

| Component | Position | Role in HTTP communication |
|---|---|---|
| **Scheme** | Before the first colon of the URL | Selects HTTP or HTTPS and the corresponding connection mechanism |
| **Authority** | After **//**, before path | Contains host and optional port, supporting target selection |
| **Path** | After authority, before query/fragment | Identifies the request target |
| **Query** | After **?**, before **#** | Supplements data for the request target |
| **Fragment** | After **#** | Guides client-side reference processing inside the representation |

**The # character is a delimiter**, not part of the fragment name. If the URL is **https://example.com/page#section-2**, the fragment value is **section-2**, not **#section-2**.

### Is a fragment mandatory?

No. An HTTP(S) URL may have no fragment, a non-empty fragment, or an empty fragment:

~~~text
https://example.com/page        -> no fragment
https://example.com/page#       -> has an empty fragment
https://example.com/page#intro  -> fragment is "intro"
~~~

**No fragment** and an **empty fragment** are syntactically two distinct URI structures, although applications may handle them identically. Also distinguish the **#** of a fragment from the **?** of a query:

~~~text
https://example.com/search?q=java#result-1
   path: /search
   query: q=java
   fragment: result-1

https://example.com/page#section?tab=one
   path: /page
   query: none
   fragment: section?tab=one
~~~

In the second URL, **?** appears **after the fragment has already started**, so it belongs to the fragment content and does not open a new query.

## 2. Why is the fragment not included in the HTTP request target?

In the URI model, a fragment is a component that references a **secondary resource** within the primary resource. To retrieve a representation over HTTP, the client first determines the **target URI without the fragment**. Afterward, software uses the fragment along with the received content/representation type to navigate or select the relevant sub-content.

Consider:

~~~text
URL opened by user:
https://docs.example.com/guide.html?lang=vi#security

Target URI for HTTP:
https://docs.example.com/guide.html?lang=vi
~~~

When connecting directly to an origin server over HTTP/1.1, the request might be:

~~~http
GET /guide.html?lang=vi HTTP/1.1
Host: docs.example.com
Accept: text/html
~~~

You do **not** see **#security** in the request line. The browser can use it after receiving and processing the HTML.

### What is still sent

Do not confuse the rule “fragments are not sent” with “nothing after the hostname is sent.” **Path and query remain part of the HTTP target**:

~~~text
https://api.example.com/books/42?include=author#summary

Part relevant to HTTP target:
/books/42?include=author

Part not in HTTP target:
#summary
~~~

In the URL above, **include=author** can still affect the server and response; **summary** does not become an HTTP parameter just because it appears in the URL.

### Is the fragment omitted in HTTP/2 and HTTP/3 as well?

Yes. Example logical HTTP/2 message for the same URL:

~~~http
:method: GET
:scheme: https
:authority: api.example.com
:path: /books/42?include=author
accept: application/json
~~~

The **:path** pseudo-header contains path and query, **not** the fragment. HTTP/3 applies corresponding HTTP semantics even though transported over QUIC. In HTTP/1.1 when using a forward proxy and the absolute-form request target, the absolute URL in the request line also **carries no fragment**.

> General rule: **The HTTP request target identifies the primary resource for the server to process; the fragment is a client-side reference and is not automatically placed into the request target in any standard HTTP version.**

## 3. How do fragments work in HTML documents?

A familiar use is linking to an HTML element by **id**.

Suppose a document at **https://docs.example.com/guide.html** has the content:

~~~html
<h1>HTTP Guide</h1>
<h2 id="request">HTTP Request</h2>
<p>The client sends method, target, headers, and body if present.</p>

<h2 id="response">HTTP Response</h2>
<p>The server returns status, headers, and body if present.</p>

<a href="#response">Go to response section</a>
~~~

When the user opens:

~~~text
https://docs.example.com/guide.html#response
~~~

the browser can locate and scroll to the element **id="response"** after downloading and parsing the document. The HTTP server does not need to receive the string **response** to serve the HTML page; the same representation can have many fragment targets.

### Fragment navigation within the same document

If **/guide.html** is already loaded and the user selects the link **#request** and then **#response**, the browser can normally:

1. Keep the currently displayed document.
2. Update the fragment in the address bar URL and navigation history accordingly.
3. Scroll or update the target position inside the document.
4. Avoid sending a new HTTP GET **solely because the fragment changed**.

Do not say “every fragment change produces zero network traffic.” The browser may load other resources per page behavior, and JavaScript may call APIs when the hash changes. **The solid protocol-level rule** is that the fragment is not automatically copied into the HTTP request target.

### Fragments do not have to match an existing id

If the URL is **/guide.html#missing-section** and the document lacks a matching target, the HTTP GET can still succeed with **200 OK**. The client simply cannot find a position to scroll to; the server does not automatically return **404** because an HTML element with a matching id is missing.

Other HTML mechanisms can also define navigation targets or target matching per specification, so **id is a common example**, not the mandatory interpretation for every fragment across all document types.

## 4. Fragment semantics depend on the representation

A fragment is defined in the context of the accessed resource/representation. It does **not by default** mean “scroll to an HTML element with an id.”

| Resource type | How a fragment may be interpreted |
|---|---|
| **HTML** | Position/target inside the document, typically by id |
| **SVG** | Identifier or view specification for a portion of SVG content per relevant rules |
| **PDF document** | Some PDF viewers support navigation parameters such as page, position, zoom level; behavior depends on software |
| **Media** | Some user agents/formats support Media Fragments, such as time-based positioning |
| **SPA** | A JavaScript application can interpret the fragment as navigation state on its own |

Illustrative examples:

~~~text
https://docs.example.com/guide.html#examples
https://static.example.com/manual.pdf#page=12
https://media.example.com/lesson.mp4#t=30
~~~

**#page=12** and **#t=30** only have meaning if the viewer/media type supports the corresponding interpretation. The HTTP server does not automatically receive **page=12** or **t=30** as query parameters. A media player may actively send **Range requests** to fetch needed byte ranges, but those requests are constructed separately; the fragment does not become part of the request target.

### Is content negotiation related?

Yes, in the sense that **fragment interpretation depends on the selected representation**, and representation selection can depend on **Accept**, **Accept-Language**, or application rules:

~~~http
GET /guide HTTP/1.1
Host: docs.example.com
Accept: text/html
Accept-Language: vi
~~~

The server may return Vietnamese HTML or another representation depending on its capabilities. **#overview** in the original URL is not automatically sent by HTTP to participate in content negotiation. The client interprets the fragment against the representation it actually receives.

Do not assume a fragment always has the same meaning across all media types: processing rules in an HTML document may not apply to JSON or another representation.

## 5. Fragment and query: similar appearance, different placement and path

Compare two URLs:

~~~text
A. https://example.com/search?q=http
B. https://example.com/search#q=http
~~~

They differ in HTTP meaning:

| Characteristic | A: query **?q=http** | B: fragment **#q=http** |
|---|---|---|
| Position | After **?**, before **#** if any | After **#** |
| HTTP request target | **/search?q=http** | **/search** |
| Server receives search parameter automatically? | Yes, if server supports query convention | **No** |
| Can change URL in browser? | Yes | Yes |
| Can be read by JavaScript? | Yes | Yes |
| Directly affects standard HTTP cache key? | Yes, because target URI changes | No, because fragment is not part of target URI |

### A ? after # does not create an HTTP query

~~~text
https://app.example.com/#/orders/42?tab=history
~~~

Here:

~~~text
HTTP path:   /
HTTP query:  none
Fragment:    /orders/42?tab=history
~~~

The **?tab=history** segment is part of the fragment handled by the client application. Conversely:

~~~text
https://app.example.com/?lang=vi#/orders/42
~~~

has **HTTP query lang=vi**, while **/orders/42** lies inside the fragment.

This is a common trap when reading gateway logs: you see a URL in the browser that appears to contain **/orders/42**, yet the first request on the server is still only **GET /**.

## 6. SPA hash routing: using the fragment for client-side navigation

Some single-page applications (SPAs) use the fragment to store UI routes:

~~~text
https://app.example.com/#/dashboard
https://app.example.com/#/orders/42
https://app.example.com/#/orders/42?tab=payments
~~~

When loading the app from the server, the browser may send:

~~~http
GET / HTTP/1.1
Host: app.example.com
Accept: text/html
~~~

JavaScript then reads the fragment and decides which screen to render. The application may use a separate HTTP API:

~~~http
GET /api/orders/42 HTTP/1.1
Host: app.example.com
Accept: application/json
~~~

Points to distinguish:

1. The fragment **#/orders/42** was not sent automatically in the request fetching the HTML.
2. JavaScript **read the fragment** and **explicitly made** an API request to **/api/orders/42**.
3. The second API request has its own path constructed by the application; it is not proof that the original fragment was transmitted in the first request target.

### Hash routing and history routing

| Navigation style | Example URL | Request to server on direct page load |
|---|---|---|
| **Hash routing** | **https://app.example.com/#/orders/42** | Normally target path is **/** |
| **History/path routing** | **https://app.example.com/orders/42** | Target path is **/orders/42** |

With history routing, the server or gateway usually needs configuration to return the web app for matching paths when users load pages directly. With hash routing, the route portion sits in the fragment and is not sent in the initial HTTP request. The two approaches have clear differences for logs, server configuration, and deep linking.

### The hashchange event

In browsers, fragment changes can be observed:

~~~javascript
window.addEventListener("hashchange", () => {
  console.log(window.location.hash);
});
~~~

This code runs **on the client**, not on the server. Handling **hashchange** does not automatically imply generating a new HTTP request; whether requests are triggered depends on the logic the application writes.

## 7. Fragment and HTTP redirect: an easily misunderstood exception

A server **can send a URL containing a fragment in a response**, such as in a redirect's **Location** header. That is different from a fragment being sent **from client to server** as part of the request target.

### 7.1. Location with an explicit fragment

Suppose a client visits:

~~~text
https://docs.example.com/old#intro
~~~

The server may return a response:

~~~http
HTTP/1.1 302 Found
Location: /new#overview
Content-Length: 0
~~~

A user agent following the redirect resolves Location to the corresponding URL with fragment **overview** (if the navigation mechanism supports it). The new request to the server uses target **/new**, without carrying **#overview**.

### 7.2. Location without a fragment can inherit the old fragment

In HTTP redirect semantics, if the **Location** value of a 3xx response **has no fragment component**, the user agent processes the redirect as inheriting the fragment from the original URI reference that triggered the request, if that reference had a fragment.

Example:

~~~text
Initial URL opened by user:
https://docs.example.com/old#intro

Server responds:
HTTP/1.1 308 Permanent Redirect
Location: /new

URL after redirect on user agent:
https://docs.example.com/new#intro

Next HTTP request target:
/new
~~~

**The server does not need to know the fragment intro** for this inheritance behavior to occur: it only sends **Location: /new**. The client preserves the fragment context of the navigation flow.

### 7.3. Explicit empty fragment differs from missing fragment

~~~text
Location: /new    -> no fragment; may inherit old fragment
Location: /new#   -> has empty fragment; does not inherit old fragment
Location: /new#x  -> uses fragment x
~~~

A tiny difference at the **#** character can affect navigation behavior, even though the HTTP request target to **/new** still omits the fragment.

### 7.4. Redirects can change path/query and generate a new request

Fragments do not enter the request target, but redirects can change the target HTTP resource:

~~~text
Original URL: https://example.com/old?lang=vi#intro
Location: /new?lang=en
New URL: https://example.com/new?lang=en#intro
New HTTP request target: /new?lang=en
~~~

The **lang=en** portion in Location's query is sent with the new request; **intro** remains a client-side fragment. HTTP 301/302/303/307/308 also have specific rules regarding methods and following redirects; you cannot infer the final method from the fragment alone.

## 8. How do fragments affect HTTP caching?

Under HTTP caching semantics, the primary cache key is typically based on **method** and **target URI**, optionally adding request header fields for variants per **Vary**. Because a fragment is not a component of the HTTP target URI, two URLs differing only in fragment can share a cached response for the primary resource.

~~~text
https://docs.example.com/guide.html#intro
https://docs.example.com/guide.html#examples
~~~

If they lead to the same HTTP target **/guide.html**, the cache may reuse the same representation according to current cache rules. That does not guarantee no other requests occur: JavaScript, subresources, revalidation, cache directives, or application behavior may create separate network traffic.

Conversely:

~~~text
https://docs.example.com/guide.html?lang=vi#intro
https://docs.example.com/guide.html?lang=en#intro
~~~

have **different queries**, and therefore different target URIs. The two responses may differ in content, cache key, and related headers. **Having the same intro fragment** does not merge two HTTP requests into one target.

### Fragments do not cause a server 404 when an HTML target is missing

Suppose the server returns the same HTML page with status **200 OK**. A link **#details** with no matching element does not turn the response status into 404. Finding and scrolling to the element is client-side work; if a JavaScript app wants to display a “section not found” notice, that is separate UI logic.

## 9. Do fragments appear in logs, Referer, or network tools?

Specify clearly **where the log is**:

- **HTTP server/gateway access logs:** based on standard request targets, fragments do not appear because they are not sent in the target.
- **Address bar, browser history, bookmarks, screenshots:** can contain fragments.
- **Client-side JavaScript:** can read **location.hash** or parse full URLs to which it has access.
- **Client-side analytics/telemetry:** if the application explicitly collects the full URL, the fragment may be recorded.
- **Another HTTP request explicitly made by the application:** can carry data *read from the fragment* in query, body, or headers per code logic.

### Does Referer send fragments automatically?

In the web referrer model, **fragments are not included in standard Referer values**. Browsers also apply **Referrer-Policy** to restrict which URL parts and cases send a referrer. Do not use the absence of a fragment in Referer to conclude that a fragment can never leak through any path.

For example, a JavaScript page could intentionally send hash content to an API:

~~~javascript
const fragment = window.location.hash.slice(1);

// Illustrative example: application DELIBERATELY sends data read from fragment.
fetch("/api/navigation", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ fragment })
});
~~~

Here the server can receive fragment data inside the **request body of a new request**, because the **application sent it itself**; the HTTP rule omitting fragments from the initial request target has not changed.

### Should access tokens or passwords be put in fragments?

**Do not treat fragments as a secure place to store secrets.** Even though they are not automatically sent in the HTTP request target, they can still be accessed by client code, saved in history, logged in telemetry, captured in screenshots, or forwarded by application logic.

Some historical web authentication flows placed tokens in fragments, yet that does not make fragments a trustworthy secret-storage area. For modern applications, use recommended authentication flows and protect tokens according to your specific threat model.

## 10. How to handle # when it is data

Suppose a user needs to search for the exact keyword:

~~~text
C# HTTP
~~~

If concatenated directly:

~~~text
https://example.com/search?q=C# HTTP
~~~

then **#** starts the fragment; **q=C** becomes the query while ** HTTP** after # falls inside the fragment (not to mention raw spaces are invalid in standard URI syntax). The server does not receive the intended keyword.

The appropriate way when the query value is UTF-8 encoded is:

~~~text
https://example.com/search?q=C%23%20HTTP
~~~

Similarly, if **#** is a data character inside a **path segment**:

~~~text
Intent: resource name a#b
Path may encode as: /files/a%23b
~~~

### Encoded %23 does not open a fragment

~~~text
https://example.com/search?q=a%23b
~~~

In this URL, **%23** sits **inside the query** as percent-encoded data. It is not parsed as a **#** delimiter before component boundaries are determined. When the server decodes the **q** value, it can receive **a#b** per the corresponding query convention.

Conversely:

~~~text
https://example.com/search?q=a#b
~~~

has query **q=a** and fragment **b**.

### Do not encode or decode an entire URL blindly

Percent-encoding must match the **component context** (path segment, query value, fragment value, etc.). If you encode the whole **https://...** string, you can erase scheme/path/query boundaries. If you decode reserved characters too early, data values can be reinterpreted as delimiters.

Example in form-style query:

~~~text
Value:   a#b & c
Encoded: a%23b+%26+c
~~~

The **+** in form encoding represents a space; in general URI syntax, **+** does not automatically mean a space. Java or the framework must decode according to the API's exact convention.

## 11. Reading fragments in Java without confusing them with queries

Java provides **java.net.URI** to parse URL components without creating a network connection.

### 11.1. getFragment and getRawFragment

~~~java
import java.net.URI;

public class FragmentDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://docs.example.com/guide.html?lang=vi#request"
        );

        System.out.println("Scheme: " + uri.getScheme());
        System.out.println("Host: " + uri.getHost());
        System.out.println("Path: " + uri.getRawPath());
        System.out.println("Query: " + uri.getRawQuery());
        System.out.println("Fragment: " + uri.getFragment());
        System.out.println("Raw fragment: " + uri.getRawFragment());
    }
}
~~~

Output:

~~~text
Scheme: https
Host: docs.example.com
Path: /guide.html
Query: lang=vi
Fragment: request
Raw fragment: request
~~~

**getFragment()** returns the decoded fragment content; **getRawFragment()** preserves the percent-encoded form. If the URI has no fragment, both may return **null**; if `#` is present with nothing after it, the fragment is an empty string.

### 11.2. Distinguishing # in query and fragment

~~~java
import java.net.URI;

URI a = URI.create("https://example.com/search?q=a%23b");
URI b = URI.create("https://example.com/search?q=a#b");

System.out.println(a.getRawQuery());     // q=a%23b
System.out.println(a.getRawFragment());  // null

System.out.println(b.getRawQuery());     // q=a
System.out.println(b.getRawFragment());  // b
~~~

**Note:** **getQuery()** returns the decoded query without splitting it into a parameter map. To parse key/value pairs, follow the query format's exact rules; splitting the query *after decoding* can confuse a decoded **%26** literal **&** with a real delimiter.

### 11.3. Resolving a fragment-only reference

~~~java
import java.net.URI;

URI base = URI.create(
    "https://docs.example.com/guide.html?lang=vi#intro"
);

URI next = base.resolve("#examples");
System.out.println(next);
// https://docs.example.com/guide.html?lang=vi#examples
~~~

The result keeps scheme, authority, path, and query from the base while replacing the fragment with **examples**.

### 11.4. Reading a fragment is not sending an HTTP request

The Java examples above only parse/resolve URIs; **they make no network connection**. When using **HttpClient** to call an endpoint, the HTTP target should be defined from the URL **without the fragment**, while the fragment (if the application has a UI) is handled client-side.

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

URI httpTarget = URI.create(
    "https://docs.example.com/guide.html?lang=vi"
);

HttpRequest request = HttpRequest.newBuilder(httpTarget)
    .GET()
    .build();

System.out.println(request.uri());
// https://docs.example.com/guide.html?lang=vi
~~~

This snippet only constructs an **HttpRequest**; it does not send it. HTTP method and headers are not part of the fragment, nor do they depend on which section the browser wants to scroll to.

## 12. Common mistakes when analyzing fragments

| Symptom | Common misconception | Correct check |
|---|---|---|
| Server log does not show **#intro** | “The proxy stripped the parameter” | Fragments are not included in the HTTP request target |
| URL changes from **#a** to **#b** with no GET | “Browser ignored the click” | Same-document navigation can update the fragment without a new fetch |
| Link **#section** does not scroll anywhere | “HTTP 404 because the section doesn't exist” | Check DOM, id, and browser fragment processing |
| API receives **q=C** instead of **q=C#** | “Server truncated the query” | A literal # in data must be encoded as **%23** |
| Browser shows **#/orders/42**, server only logs **GET /** | “Gateway misrouted it” | This may be client-side hash routing |
| After redirect, URL still has **#intro** | “The server knew about and returned intro” | May be due to fragment inheritance when Location has no fragment |
| Changing fragment updates UI data | “Server uses fragment as cache key” | Check whether JavaScript actively calls APIs or updates state |
| Fragment containing token leaks in client logs | “Fragments are always secret because not sent over HTTP” | Check client scripts, telemetry, and history |

### Systematic debugging workflow

1. **Parse the URL accurately:** distinguish path, query, and fragment; do not split on `#` after percent-decoding.
2. **Determine the HTTP target:** strip the fragment from the request target; keep path and query.
3. **Read the Network panel or HTTP logs:** inspect method, target URI, headers, response status, and body; do not expect the fragment in the request line.
4. **Check browser/client:** for HTML, check targets in the DOM; for SPAs, check the hash router and **hashchange** handlers.
5. **If redirects occur:** check each 3xx status, Location header, and inherited/overridden fragment.
6. **If HTTP caching is involved:** distinguish query changes (change target URI) from fragment changes (do not change HTTP target).
7. **If sensitive data is involved:** check JavaScript flows, telemetry, bookmarks, and history, not just server access logs.

## 13. Exercises with answers

### Exercise 1 — Identifying the fragment

Given the URL:

~~~text
https://example.com:9443/docs/http.html?lang=vi#status-codes
~~~

State the path, query, fragment, and port.

**Answer:** Path is **/docs/http.html**; query is **lang=vi**; fragment is **status-codes**; port is **9443**. The fragment is not part of the query or path.

### Exercise 2 — Writing the right HTTP/1.1 request

User URL:

~~~text
https://api.example.com/books/42?include=author#reviews
~~~

Write the GET request line and Host header when calling the origin server directly.

**Answer:**

~~~http
GET /books/42?include=author HTTP/1.1
Host: api.example.com
~~~

Do not send **#reviews** in the request target.

### Exercise 3 — Do two fragments create two HTTP targets?

Compare:

~~~text
https://docs.example.com/guide.html#request
https://docs.example.com/guide.html#response
~~~

**Answer:** No. Both have the same HTTP target URI **https://docs.example.com/guide.html**. The fragment difference can affect client-side navigation.

### Exercise 4 — Query or fragment?

Given:

~~~text
https://example.com/search#q=java?page=2
~~~

What is the HTTP query?

**Answer:** **There is no HTTP query.** All of **q=java?page=2** is the fragment because it appears after **#**. The HTTP request target is **/search**.

### Exercise 5 — Encoding # in a search value

To send the value **C#** in parameter **q** of **/search**, which URL is right?

~~~text
A. /search?q=C#
B. /search?q=C%23
~~~

**Answer:** **B**, because **%23** is literal # data in the query. In A, # opens a fragment.

### Exercise 6 — HTML id not found

Browser opens **https://example.com/page.html#missing**, server returns **200 OK**, yet the page has no element with id **missing**. Must the server change the status to **404**?

**Answer:** No. The server already returned the representation of **/page.html**; locating an element inside the representation is handled browser-side. The HTTP response does not change status because a fragment has no target in HTML.

### Exercise 7 — SPA hash routing

A user opens:

~~~text
https://app.example.com/#/orders/42?tab=items
~~~

If the server serves the SPA at path **/**, what path/query does the initial page-load request typically have?

**Answer:** HTTP path **/**, query **none**. The **/orders/42?tab=items** part is a fragment that the client-side router can read and use to issue separate API requests.

### Exercise 8 — Inherited fragment after redirect

A user opens **https://example.com/old#intro**. Server returns **308 Permanent Redirect**, **Location: /new**. What is the final URL in the user agent per fragment inheritance rules?

**Answer:** **https://example.com/new#intro**. The next request target to the server is **/new**, with no fragment.

### Exercise 9 — Location with an empty fragment

Keep Exercise 8's setup, but the server returns **Location: /new#**. Is fragment **intro** inherited?

**Answer:** **No.** Location has an explicit empty fragment component, which differs from omitting a fragment. The destination URL has an empty fragment; the HTTP request still transmits no fragment.

### Exercise 10 — Fragment and HTTP cache

A cache already holds a response for **GET /manual.html**. A user opens **/manual.html#chapter-1** and then **/manual.html#chapter-2**. Does differing only in fragment force two separate HTTP cache entries?

**Answer:** **No.** The target URI of the two HTTP requests is identical; the fragment does not participate in the primary target URI/cache key. Whether the browser reloads or makes other API calls also depends on cache directives and client code.

### Exercise 11 — Java can read the fragment, yet the server does not see it

Java runs:

~~~java
URI uri = URI.create("https://example.com/page#intro");
System.out.println(uri.getFragment()); // intro
~~~

Does this prove the HTTP server received **intro**?

**Answer:** **No.** **getFragment()** only parses a URI string sitting in Java memory without sending a request. The fragment does not become part of the HTTP request target.

### Exercise 12 — Is it impossible for a fragment to ever reach the server?

An SPA reads **location.hash** and then sends that value via **fetch("/api/state", { method: "POST", body: ... })**. Can the backend read the fragment value?

**Answer:** **Yes, it can**, but **only because the application deliberately placed data read from the fragment into the body of another request**. This is not default protocol behavior when a browser accesses the initial URL.

### Exercise 13 — Different query, same fragment

Compare:

~~~text
https://example.com/guide?lang=vi#intro
https://example.com/guide?lang=en#intro
~~~

Do both URLs have the same HTTP target URI?

**Answer:** **No.** Queries **lang=vi** and **lang=en** differ, so the target URIs differ; sharing the same fragment **intro** does not change this conclusion.

## 14. Summary

Read the URL from left to right:

~~~text
https://docs.example.com/guide.html?lang=vi#summary
        └── host ──┘ └── path ─┘ └query┘ └fragment┘

HTTP request target: /guide.html?lang=vi
Client-handled:      #summary
~~~

**The fragment is the component after # used to reference sub-content or client-side navigation state.** It is **not automatically sent in the HTTP request target**, even though the browser may display it in the address bar. In HTML, a fragment typically locates an element; in SPAs, JavaScript code can use it as a route; in other media, interpretation depends on representation type and viewer.

When analyzing HTTP request-response, clearly separate **path/query** (used for target URI, routing, caching, and server processing) from **fragment** (not automatically entered into the request target). However, do not treat fragments as secret storage: client code can read and explicitly transmit them. With redirects, fragments can be overridden or inherited per Location even though the server never received the fragment in the initial request.

### References

- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986), Section 3.5 on fragments and sections on URI references.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), sections on target URI and redirection/Location.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112), request target forms.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113), pseudo-headers including **:path**.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111), cache key rules.
- [HTML Living Standard](https://html.spec.whatwg.org/), fragment processing and document navigation.
- [MDN — URI fragment](https://developer.mozilla.org/en-US/docs/Web/URI/Reference/Fragment): fragments in URLs and browsers.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): **getFragment()**, **getRawFragment()**, and **resolve()** methods.
