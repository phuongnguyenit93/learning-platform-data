# Repeated Parameters, Empty Parameters, and Application Interpretation Conventions

Compare four URLs:

~~~text
https://api.example.com/books
https://api.example.com/books?tag=java
https://api.example.com/books?tag=java&tag=http
https://api.example.com/books?tag=
~~~

They share the same **path** **/books**, yet their **query** parts differ. The third URL contains **the same parameter name twice**; the last has parameter **tag with an empty value**. Should the backend pick the first tag, the last tag, both, or return an error? **HTTP and URI syntax do not decide on the application's behalf**. For client and server to agree, the API must explicitly define its interpretation rules.

This lesson belongs to the **Addresses and URLs** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. We will trace queries from the URL through the HTTP request target, parser, router, business logic, and HTTP response, while also examining caches, redirects, content negotiation, validation errors, and security.

After this lesson, you will be able to:

- Distinguish **absent parameter**, **parameter without an = sign**, **parameter with an empty value**, and **parameter appearing multiple times**.
- Explain why **key=value** and **&** are common application conventions rather than mandatory parameter structures in RFC 3986.
- Understand the differences among **first value**, **last value**, **all values**, **rejecting duplicates**, comma-separated list conventions, and bracketed syntax.
- Split raw queries before decoding so data containing **&**, **=**, **+**, and Unicode stays intact.
- Use Java, Spring Web, and URLSearchParams within their exact scopes when handling queries.
- Handle inconsistencies across client, gateway, cache, and backend, especially with **HTTP Parameter Pollution (HPP)**.

## 1. Distinguishing path, query, and query parameters

An HTTP(S) URL has the basic structure:

~~~text
scheme://authority/path?query#fragment
~~~

Example:

~~~text
https://api.example.com:8443/search?q=http&tag=java&tag=network#results

scheme    = https
authority = api.example.com:8443
path      = /search
query     = q=http&tag=java&tag=network
fragment  = results
~~~

| Component | Example value | Role |
|---|---|---|
| **Path** | **/search** | Identifies the target in routing space |
| **Query** | **q=http&tag=java&tag=network** | Additional information string of the target URI |
| **Fragment** | **results** | Client-side reference, not sent in HTTP request target |

In many APIs, the query is parsed into pairs:

~~~text
q   = http
tag = java
tag = network
~~~

However, **URI syntax only defines the query component as a character string**, not a single universal parameter map for every application. An API may use a structure other than key=value; **&**, **=**, **;**, **,**, **[]**, or order sensitivity must all be defined by each system.

### Query parameters are not path variables

~~~text
GET /books/42?lang=vi&include=author HTTP/1.1
~~~

A router may extract **42** from the route template **/books/{bookId}**; that is a **path variable**. **lang=vi** and **include=author** are typically interpreted as **query parameters**.

Putting **bookId=42** into the query does not automatically substitute for **/books/42** if the server only defines a path-based route. **When reading URLs, distinguish target syntax from application-defined conventions.**

## 2. Four states: absent, no = sign, empty, and with value

This is a very frequent source of bugs in API integration.

| Raw query or URL | Form | Syntactic observation |
|---|---|---|
| **/search** | Parameter q does not appear | No query component |
| **/search?** | Query present yet empty | Has empty query; no key=value pairs |
| **/search?q** | Name q present without **=** | Flag/bare key per application convention |
| **/search?q=** | q with empty string after **=** | Key has empty value |
| **/search?q=java** | q with value | Value is java |
| **/search?q=java&q=** | q repeated and one empty value | Two occurrences of q |

**Absent** means no representation of the parameter per the active parser convention. **Empty value** is a zero-length value. **Bare key** is a raw-query structure without **=**; many form-style parsers convert both **q** and **q=** into empty values, erasing that distinction.

### 2.1. No query vs. empty query

~~~text
https://example.com/search
https://example.com/search?
~~~

Under the URI model, the two strings differ: the first has **no** query component, while the second has an **empty** query. Applications often treat them alike, yet you cannot assume so for **cache keys, request signing, URL normalization, or raw URI comparisons**.

### 2.2. Bare key vs. explicit =

~~~text
?debug
?debug=
~~~

An API might choose to:

- treat **debug** as an enabled flag, and **debug=** as an empty value;
- treat both as **debug=true**;
- treat both as an empty string;
- accept only **debug=true|false**, rejecting both forms above.

No single choice is mandated by HTTP. If an API needs to distinguish **bare** from **empty**, it must preserve raw query structure or use a parser that retains **presence/absence of =**.

### 2.3. Missing, empty, and the string "null" differ

~~~text
/search
/search?q=
/search?q=null
~~~

**q=null** contains the four characters **n**, **u**, **l**, **l** — it is not automatically Java, JSON, or database null. Depending on the API contract, the server can map these states to **null**, a default value, an empty string, or a validation error. Do not let a framework's type conversion silently decide business contracts.

### 2.4. Empty parameter names and empty segments

Strings such as:

~~~text
?=value
?a=1&&b=2
?a=1&
?&
~~~

can be valid at the URI syntax layer, yet **how empty segments are parsed depends on the application**. A parser may keep empty names, skip empty segments, or reject them. Do not assume every backend normalizes them identically.

## 3. A parameter name can appear multiple times

Example:

~~~text
/books?tag=java&tag=http&tag=network
~~~

A parser supporting multivalue parameters may return:

~~~text
tag -> ["java", "http", "network"]
~~~

Not every API makes this choice. Four common policies exist:

| Policy | Query **?tag=java&tag=http** | Use case |
|---|---|---|
| **First wins** | **tag=java** | Some parsers/handlers take only the first value |
| **Last wins** | **tag=http** | Some single-value map conversions |
| **Collect all** | **["java","http"]** | Multi-select filters |
| **Reject duplicates** | Invalid request | Parameter must appear at most once |

There is no uniform HTTP rule requiring every parser to pick **first**, **last**, or **all**. That one specific library picks the first value does not mean a gateway, another framework, or a cache does the same.

### 3.1. Does the order of repeated parameters matter?

Two queries:

~~~text
?tag=java&tag=http
?tag=http&tag=java
~~~

are two distinct query strings. For an order-independent **OR** set filter, the server may return the same result. For ordered filter application, first/last value precedence, or signature rules, they can differ.

**Do not arbitrarily sort or remove duplicate parameters** when signing requests, computing cache keys, or forwarding through proxies, unless the API contract defines that normalization as safe.

### 3.2. Should duplicate values be deduplicated?

~~~text
?tag=java&tag=java
~~~

This is two occurrences of **tag** even though the values match. The server can deduplicate inside filtering logic, retain two elements in list handling, or reject duplicate keys. **Ordering**, **duplicate keys**, and **duplicate values** should each be explicitly specified.

### 3.3. One occurrence is not like two occurrences

~~~text
?sort=price
?sort=price&sort=createdAt
~~~

An API may allow an ordered list of multiple sort keys. Then the second string means “sort by price then createdAt,” completely different from **last wins**. Both client and server designs must preserve the list faithfully.

## 4. Many ways to represent lists, with no default equivalence

A list of two tags can be represented under several conventions:

~~~text
A. ?tag=java&tag=http
B. ?tag=java,http
C. ?tag[]=java&tag[]=http
D. ?tag[0]=java&tag[1]=http
E. ?tags=%5B%22java%22%2C%22http%22%5D
~~~

| Notation | Possible convention | What must be clarified |
|---|---|---|
| **A** | Same key repeated multiple times | Keeping all values, order, duplicates |
| **B** | Comma-separated list | How literal commas inside values are escaped |
| **C** | Key name with square brackets | Whether parser/framework treats **[]** specially |
| **D** | Index inside key name | Index format, missing indices, duplicate indices |
| **E** | JSON string encoded as query value | Who parses JSON, size limit, schema |

Brackets in **tag[]** or **tag[0]** do not carry native array semantics in RFC 3986. For a parser without that convention, the key name is simply **tag[]** or **tag[0]**; brackets may be percent-encoded on the wire without changing the key name after proper decoding.

**Document one standard representation in the API contract**, rather than coding a backend to “accept every style” haphazardly. Supporting multiple formats simultaneously can create ambiguity, especially when combined with caching or request signing.

### Must every large list go in the query?

No. URLs have practical limits depending on client, server, proxy, and infrastructure, even though HTTP sets no universal URL length limit for all systems. If a filter expression is too large or complex, the API can design a request body with an appropriate method. Still, **POST with a body does not forbid a query**: a POST can still carry a query in its target URI.

## 5. Formalizing an API contract: book listing example

Suppose we design the endpoint:

~~~text
GET /v1/books
~~~

An example contract might be:

| Parameter | Occurrences | When absent | When empty | Semantics |
|---|---|---|---|---|
| **tag** | 0..n | Do not filter by tag | **400** if any tag is empty | OR across tags; deduplicate in application |
| **q** | 0..1 | Do not filter by keyword | **400** if q is empty | Search by UTF-8 keyword |
| **page** | 0..1 | Default **1** | **400** | Positive integer starting at 1 |
| **size** | 0..1 | Default **20** | **400** | Integer from 1 to 100 |
| **sort** | 0..n | Default by ID | **400** | Apply keys in order of appearance |
| **includeOutOfStock** | 0..1 | **false** | **400** | Accepts only **true** or **false** |

**This is an illustrative application contract, not a mandatory HTTP rule.** Concrete policies are chosen deliberately so neither side has to guess.

### Valid request

~~~http
GET /v1/books?tag=java&tag=http&page=2&size=10 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Under the contract above, the server filters **java OR http**, page 2 with size 10. An illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30

{"page":2,"size":10,"items":[{"id":42,"title":"HTTP"}]}
~~~

The response is illustrative only; HTTP does not mandate an **items** payload structure. The Cache-Control header is chosen per application policy; personal/access-controlled data may require different cache settings.

### Invalid request under the example contract

~~~http
GET /v1/books?page=&tag=java&tag= HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

The application can return:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"INVALID_QUERY","fields":["page","tag"]}
~~~

Code **400** is an illustrative validation choice here. Another API may use other status codes matching its contract and HTTP semantics, such as **422 Unprocessable Content** for certain content errors; there is no “empty parameter” status automatically assigned by the RFC.

### Checklist for documenting parameters

For each query parameter, specify:

1. How is the name case-sensitive?
2. Can it repeat? If repeated, keep **first**, **last**, **all**, or reject?
3. Do ordering and duplicate values carry meaning?
4. How is an absent parameter handled differently from **param=**?
5. Is **param** without **=** accepted?
6. What are the data type, length limit, value count limit, and valid values?
7. Which UTF-8, percent-encoding, and form-encoding rules apply?
8. Does the parameter affect caching, signatures, redirects, or authorization?

**The API contract document is where semantics are decided**, rather than letting a parser library decide implicitly.

## 6. Before decoding: preserve raw query and parameter boundaries

Example raw query:

~~~text
q=a%26b&tag=C%2B%2B&tag=java&empty=&debug
~~~

Under the convention where **&** separates pairs and **=** separates key/value, the desired result is:

~~~text
q     = "a&b"
tag   = "C++"
tag   = "java"
empty = ""       (has =)
debug           (no =)
~~~

### 6.1. Do not decode the entire raw query before splitting

If decoded directly:

~~~text
q=a&b&tag=C++&tag=java&empty=&debug
~~~

and then split on **&**, a parser can mistake the **&** inside q's data for the delimiter of another pair.

Appropriate sequence for an intentional form-style parser:

1. Get the **raw query** from the parsed URI.
2. Split parts on **raw &**.
3. In each part, find the **first raw =**, recording whether it is present.
4. Decode **each key and value** according to the specific convention.
5. Keep an **ordered list of pairs**, rather than collapsing into a single-value map immediately.
6. Apply dedicated policies for duplicate keys, bare keys, empty strings, Unicode, and validation.

### 6.2. The + sign in form encoding

In **application/x-www-form-urlencoded**, raw **+** normally represents a space. A literal plus sign in data requires **%2B**.

~~~text
q=C%2B%2B+and+Java  ->  "C++ and Java"
~~~

In general URI syntax, **+** does not automatically mean space. You must use a decoder matching the application contract rather than mixing form decoders and URI decoders arbitrarily.

### 6.3. = inside values

~~~text
q=a%3Db
~~~

After decoding, the value can be **a=b**. If the convention allows raw **=** inside values, a parser normally splits at the **first =**; remaining equals signs belong to the value. However, an API may choose another policy. Do not use a split that drops pair counts or slices values into unintended pieces.

### 6.4. Empty segments between & signs

~~~text
?x=1&&y=2&
~~~

A parser preserving raw structure may retain empty elements, while another parser skips them. The API contract should define whether such forms are accepted; if used in signatures or security checks, align canonicalization between gateway and backend.

## 7. Java: parse queries into a list without losing repeated parameters

**java.net.URI** distinguishes raw queries from decoded queries:

~~~java
import java.net.URI;

public class RawQueryDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://api.example.com/books?tag=java&tag=http&empty=&debug"
        );

        System.out.println(uri.getRawPath());
        // /books

        System.out.println(uri.getRawQuery());
        // tag=java&tag=http&empty=&debug

        System.out.println(uri.getQuery());
        // tag=java&tag=http&empty=&debug
    }
}
~~~

In an example with no percent escapes, raw query and decoded query look alike. Yet with **q=a%26b**, **getQuery()** may return **q=a&b**; splitting that string on **&** to build a parameter map corrupts the data. **getQuery() does not mean “already parsed into parameter pairs.”**

### 7.1. A small parser illustrating a form-style contract

The following example is written for **Java 11+**, preserving **order**, **duplicate keys**, and **presence/absence of =**. This is a simple illustrative parser for the described query convention, not a complete security library for all URIs.

~~~java
import java.net.URI;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

public class RepeatedQueryDemo {
    static final class Pair {
        final String key;
        final String value;
        final boolean hasEquals;

        Pair(String key, String value, boolean hasEquals) {
            this.key = key;
            this.value = value;
            this.hasEquals = hasEquals;
        }
    }

    static List<Pair> parseFormStyle(String rawQuery) {
        List<Pair> result = new ArrayList<>();
        if (rawQuery == null || rawQuery.isEmpty()) {
            return result;
        }

        for (String part : rawQuery.split("&", -1)) {
            int equalsAt = part.indexOf('=');
            boolean hasEquals = equalsAt >= 0;

            String rawKey = hasEquals
                ? part.substring(0, equalsAt) : part;
            String rawValue = hasEquals
                ? part.substring(equalsAt + 1) : "";

            String key = URLDecoder.decode(
                rawKey, StandardCharsets.UTF_8
            );
            String value = URLDecoder.decode(
                rawValue, StandardCharsets.UTF_8
            );
            result.add(new Pair(key, value, hasEquals));
        }

        return result;
    }

    public static void main(String[] args) {
        URI uri = URI.create(
            "https://example.com/search"
            + "?tag=java&tag=http&empty=&debug&q=a%26b"
        );

        for (Pair p : parseFormStyle(uri.getRawQuery())) {
            System.out.println(
                p.key + " = " + p.value
                + " (hasEquals=" + p.hasEquals + ")"
            );
        }
    }
}
~~~

Output:

~~~text
tag = java (hasEquals=true)
tag = http (hasEquals=true)
empty =  (hasEquals=true)
debug =  (hasEquals=false)
q = a&b (hasEquals=true)
~~~

**Key points:**

- **split("&", -1)** splits on raw ampersands, keeping empty segments if present.
- **indexOf('=')** checks for the first equals sign to distinguish **debug** from **debug=**.
- **URLDecoder** decodes each key/value per UTF-8 form encoding, without decoding the whole URI first.
- **List<Pair>** keeps both occurrences of **tag**; converting immediately to **Map<String,String>** loses at least one value.
- Missing query and empty query both produce an empty list in this parser, though **URI.getRawQuery()** lets you distinguish **null** from **""** before parsing.

In production, prefer your HTTP framework's parser with support for size limits, malformed percent-encoding/UTF-8 handling, parameter counts, and duplicate policies. For APIs requiring exact distinction between **bare** and **empty**, verify that the parser in use preserves this information.

### 7.2. Do not encode the entire URL with URLEncoder

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

public class QueryBuildDemo {
    public static void main(String[] args) {
        String tag1 = "C++";
        String tag2 = "java & http";

        String query = "tag="
            + URLEncoder.encode(tag1, StandardCharsets.UTF_8)
            + "&tag="
            + URLEncoder.encode(tag2, StandardCharsets.UTF_8);

        URI target = URI.create(
            "https://api.example.com/books?" + query
        );

        System.out.println(target.getRawQuery());
        // tag=C%2B%2B&tag=java+%26+http
    }
}
~~~

Only **values** are encoded form-style in the example. Syntax characters **?**, **&**, and **=** remain in place. If you pass an already percent-encoded query value into a URI component builder expecting to quote raw data, **%** can become **%25**, causing double-encoding.

### 7.3. getParameter and getParameterValues in Servlet

In Servlet-API-based applications, reading raw queries vs. query parameters can differ:

~~~java
import jakarta.servlet.http.HttpServletRequest;

public class ServletQueryExample {
    void inspect(HttpServletRequest request) {
        String rawQuery = request.getQueryString();
        String[] tags = request.getParameterValues("tag");
        String oneTag = request.getParameter("tag");

        // rawQuery: query data before parameter parsing
        // tags: can contain multiple values for the same key
        // oneTag: provides only a single value
    }
}
~~~

**getParameterValues("tag")** is more appropriate when the contract allows **tag** to repeat. When you need to distinguish a **bare key** from **key=** or inspect the raw query for signing, looking only at the parameter map may not suffice.

Some Servlets/frameworks may combine **query parameters** with **form parameters in the request body** in a shared parameter API depending on request type and configuration. When you need to distinguish data sources, explicitly separate **URI query** and **body** boundaries rather than relying on the `getParameter` method name.

## 8. Spring Web: receiving single values and multiple values

In Spring MVC, **@RequestParam** is typically used to bind request parameters. For a GET request, these usually come from the query string.

Example:

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class BookQueryController {
    @GetMapping("/books")
    public Map<String, Object> listBooks(
        @RequestParam(name = "tag", required = false)
        List<String> tags,
        @RequestParam(name = "page", defaultValue = "1")
        int page
    ) {
        return Map.of(
            "tags", tags == null ? List.of() : tags,
            "page", page
        );
    }
}
~~~

For the request:

~~~http
GET /books?tag=java&tag=http&page=2 HTTP/1.1
Host: localhost:8080
Accept: application/json
~~~

Spring can bind multiple **tag** values into a **List<String>** through the framework's binding mechanisms. Whether a comma-separated string is also split into a list may depend on the conversion service and version/configuration; if the contract **only accepts repeated keys**, test and constrain API behavior explicitly.

### 8.1. MultiValueMap for multi-value structures

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class BookFilterController {
    @GetMapping("/book-filters")
    public Map<String, Object> filters(
        @RequestParam MultiValueMap<String, String> parameters
    ) {
        List<String> tags = parameters.getOrDefault(
            "tag", List.of()
        );
        return Map.of(
            "tagValues", tags,
            "tagPresent", parameters.containsKey("tag")
        );
    }
}
~~~

**MultiValueMap** clearly represents that one key can map to multiple values, avoiding data loss from converting directly to **Map<String,String>**. Yet even MultiValueMap may **not preserve** the raw boundary of **?debug** vs. **?debug=**, depending on the parser.

### 8.2. Required, defaultValue, and empty strings

**@RequestParam** attributes such as **required**, **defaultValue**, and type converters can affect how the framework handles missing or empty parameters. For instance, Spring's **defaultValue** may apply when the parameter is **absent or has an empty value**, not necessarily only when absent.

If business logic needs to distinguish:

~~~text
?search       -> flag without equals sign
?search=      -> empty value with equals sign
no search     -> search not requested
~~~

standard annotation/parameter binding may be insufficient. Read the raw query or build an appropriate parser, then validate states against the contract.

**Do not use defaultValue to accidentally merge all states** if the API has committed to treating them differently.

## 9. Browser: URLSearchParams and its limitations

On the web, **URLSearchParams** supports repeated parameters:

~~~javascript
const url = new URL(
  "https://example.com/books?tag=java&tag=http&empty=&debug"
);

console.log(url.searchParams.getAll("tag"));
// ["java", "http"]

console.log(url.searchParams.get("tag"));
// "java" (first value)

console.log(url.searchParams.has("empty"));
// true

console.log(url.searchParams.get("empty"));
// ""

console.log(url.searchParams.has("missing"));
// false
~~~

### append and set are not the same

~~~javascript
const params = new URLSearchParams();

params.append("tag", "java");
params.append("tag", "http");
console.log(params.getAll("tag"));
// ["java", "http"]

params.set("tag", "network");
console.log(params.getAll("tag"));
// ["network"]
~~~

**append** adds a new occurrence; **set** sets the key's value and removes duplicate occurrences per API behavior. If a filter needs to keep all tags, calling **set** inside a loop is a common bug.

### Bare key and empty value may be merged

~~~javascript
const params = new URLSearchParams("debug&empty=&tag=java");

console.log(params.get("debug")); // ""
console.log(params.get("empty")); // ""
console.log(params.toString());
// debug=&empty=&tag=java
~~~

**URLSearchParams** parses both **debug** and **debug=** as empty values in this example, so when serialized back it writes **debug=**. If request signing or the API contract needs to preserve the exact original **=** sign, do not pass the URL through a serializer that loses that detail.

### UTF-8 and encoding

~~~javascript
const params = new URLSearchParams();
params.append("tag", "C++");
params.append("q", "cà phê");
console.log(params.toString());
// tag=C%2B%2B&q=c%C3%A0+ph%C3%AA
~~~

Spaces become **+** per URLSearchParams's form-urlencoded convention. Do not assume every API accepts **+** as equivalent to **%20**; the encoding contract may specify otherwise.

## 10. Queries in HTTP/1.1, HTTP/2, and HTTP/3

With:

~~~text
https://api.example.com:8443/books?tag=java&tag=http&debug#results
~~~

an HTTP/1.1 GET directly to the origin can be:

~~~http
GET /books?tag=java&tag=http&debug HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

In **origin-form**, the request target holds the **path and the entire query component**; fragment **#results** is not sent. The **Host** header carries the matching authority. **GET** is the method and **Accept** is a header, not query parameters.

HTTP/2 uses pseudo-headers:

~~~http
:method: GET
:scheme: https
:authority: api.example.com:8443
:path: /books?tag=java&tag=http&debug
accept: application/json
~~~

HTTP/3 uses similar pseudo-header semantics. **Changing HTTP versions does not introduce a new rule that repeated tags must pick first or last**; that decision remains with the parser/application contract.

### Queries can appear on POST or other methods

~~~http
POST /books/search?view=compact HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded

tag=java&tag=http&q=C%2B%2B
~~~

In the example, **view=compact** belongs to the **target URI**'s query, while **tag=...&q=...** appears in the form-urlencoded **request body**. A framework may provide APIs accessing parameters merged from both sources; the application must define clearly which source is authorized to supply **tag** and how to handle the same name appearing in both query and body.

**There is no rule that GET = query and POST = body.** Query and body are two independent parts of a request, and the method defines operation semantics.

## 11. Query, caching, and differences between serialization forms

HTTP caches can store or reuse responses per HTTP caching rules. The primary cache key is normally tied to **method** and **target URI**; certain request headers may participate in variant selection via **Vary**.

Two targets:

~~~text
GET /books?tag=java&tag=http
GET /books?tag=http&tag=java
~~~

have different raw queries. Even if the API filters by tag set and returns the same body, a cache **must not automatically assume the two strings are business-equivalent**. Arbitrary normalization at a CDN/gateway can corrupt cache keys or lose significant parameter ordering.

### Pairs to handle with care

| URL or query 1 | URL or query 2 | Where they can differ |
|---|---|---|
| **/books** | **/books?** | Absent query vs. empty query |
| **?debug** | **?debug=** | Bare key vs. key with empty value |
| **?tag=java** | **?tag=java&tag=java** | Number of occurrences |
| **?tag=java&tag=http** | **?tag=http&tag=java** | Order |
| **?q=C%2B%2B** | **?q=C++** | Literal plus vs. form decoding |
| **?q=a%26b** | **?q=a&b** | Literal ampersand data vs. delimiter |

**An application can intentionally normalize** these forms if it has designed matching semantics, yet it must do so consistently across client, application, cache, request signing, and proxy layers. Do not follow a rule like “only path matters for caching.”

### A query does not make a response uncacheable by default

A URL with a query can still have a cacheable response per rules and appropriate headers:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60

{"items":[]}
~~~

The example illustrates syntax only; in systems with per-user permissions, **public** may be inappropriate. Cacheability depends on method, status, cache directives, Authorization, Vary, and context. **Do not equate repeated queries with a no-cache directive**.

### Origin and CORS do not inspect the query

In the browser same-origin model, origin relies on **scheme, hostname, and effective port**. Two URLs with different queries can still share the same origin:

~~~text
https://api.example.com/books?tag=java
https://api.example.com/books?tag=http
~~~

Yet **same origin does not mean same target URI**. CORS and caching are two distinct mechanisms: one governs cross-origin access permissions, the other handles HTTP response reuse.

## 12. Redirects and query-only references

In HTTP redirects, the **Location** header can contain a relative URI reference. Suppose a client calls:

~~~text
https://api.example.com/books?tag=java&tag=http
~~~

and receives:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: ?page=2
Content-Length: 0
~~~

When resolving **?page=2** against the request URI, the target URL becomes:

~~~text
https://api.example.com/books?page=2
~~~

**The new query replaces the old query** in this resolution; there is no automatic merging of **tag=java&tag=http**. If the server wants to keep the tags, it must specify a Location expressing them, e.g.:

~~~http
Location: ?tag=java&tag=http&page=2
~~~

In this example, the repeated parameters belong to the **new URL**'s query. A client following redirects will send a subsequent HTTP request if permitted by its policy. **307/308** preserve the method during redirect; **301/302/303** have different semantics regarding method handling.

### Do not manually merge queries into Location via string concatenation

Seemingly convenient behavior like appending **"&" + oldQuery** onto Location can:

- create unwanted duplicate keys;
- accidentally retain tokens or disallowed filters;
- break **?**, **#**, or encoding;
- send old data to a different origin during cross-origin redirects;
- produce a different signature/canonical URI.

Instead, **resolve Location**, parse the resulting URL, and apply redirect policy rather than combining query strings with an out-of-contract rule.

## 13. Query and response representation selection

Queries often affect query results or data presentation, yet **do not replace HTTP headers** like **Accept**, **Accept-Language**, or **If-None-Match**.

~~~http
GET /books?tag=java&tag=http&include=author HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
~~~

In the example:

- **tag** appears twice, possibly interpreted by the API as multiple filters.
- **include=author** may control expanded payload data.
- **Accept: application/json** states preference for representation format.
- **Accept-Language: vi** suggests preferred language.

The server can consider URL, method, headers, and data state to decide status/representation. There is no rule like “repeated query → array Content-Type” or “empty query → always 404.”

### How do query values affect ETag and conditional requests?

If two queries return two different representations, validators like **ETag** must align with the corresponding resource/representation semantics. A client can send:

~~~http
GET /books?tag=java HTTP/1.1
Host: api.example.com
If-None-Match: "books-java-v3"
~~~

The server may return **304 Not Modified** if the precondition holds for the current representation. If the query changes to **tag=http**, the client should not reuse the validator or cache entry of the old query as if it were the same target URI.

## 14. Security: HTTP Parameter Pollution (HPP)

**HTTP Parameter Pollution** is the name for risks arising when a request contains duplicate or ambiguous parameters that different system components **interpret differently**.

Example:

~~~text
GET /action?mode=read&mode=write
~~~

Suppose a gateway only checks the **first** value (**mode=read**), while the backend uses the **last** value (**mode=write**). The two layers disagreed on the request's meaning. This is a design and validation flaw, not “HTTP permitting mode=write” or any standard rule.

### Inconsistencies to check for

1. **First vs. last:** one layer reads the first value, another reads the last.
2. **Single vs. multi:** gateway inspects one value, backend uses the full list.
3. **Bare vs. empty:** one layer treats **flag** as true, another treats empty value as false.
4. **Parameter name casing:** one layer compares **Role** and **role** identically, another distinguishes them.
5. **Delimiters:** one layer recognizes only **&**, another recognizes an additional separator syntax.
6. **Percent decoding:** one layer decodes **%26** before parsing, another parses before decoding.
7. **Query vs. form body:** middleware inspects the query while the framework binds a value with the same key from the form body.
8. **Proxy/cache normalization:** CDN drops or sorts duplicate keys, while the backend relies on order.

These scenarios can break validation, authorization, caching, routing, or signature verification. Do not fix them merely by “stripping duplicate keys at one layer” without verifying behavior across the entire processing chain.

### Safe policy for sensitive parameters

For **id**, **role**, **redirectUrl**, **amount**, or business-control values:

- If the API allows only one value, **reject any repetition** instead of arbitrarily taking first or last.
- Parse queries using **one explicit convention** before performing validation.
- Validate the **parsed target** at the exact point the backend will actually use it.
- Ensure gateway, application, cache, and request-signing components share the same canonicalization rules.
- Enforce limits on parameter count, repetitions per key, and total query length.
- Do not use multi-decoded data to bypass an earlier check.

If a true list is needed, **publish the allowed list format** and duplicate handling; do not turn what should be a single value into a list merely because the parser supports it.

### Empty queries can still be dangerous with unclear type conversion

~~~text
?limit=
?limit=0
?limit
~~~

These three forms are not automatically equivalent. One codebase may convert an empty string to 0; another uses a default of 100; another ignores it. For quota, authorization, or row-limit parameters, this difference can significantly impact the application.

**Validate the state before type conversion**, or use a parser whose conversion contract matches intent.

## 15. Distinguishing URL errors, HTTP errors, and application errors

If an API returns the wrong result, do not blame DNS or TLS before inspecting the request target. Distinguish:

| Symptom | Possibly related layer | What to check |
|---|---|---|
| Hostname resolution fails | DNS | Hostname, resolver, network environment |
| Connection refused/timeout | TCP/QUIC and port | Is the endpoint listening on the right port |
| TLS handshake fails | HTTPS/TLS | Certificate, scheme/port, security config |
| HTTP **404** | HTTP routing/application | Path, route, and resource logic |
| HTTP **400** | HTTP request/validation | Raw query, duplicate keys, empty values, data types |
| HTTP **422** | Application-contract validation | Parsed data that fails business rules |
| HTTP **414 URI Too Long** | Request target limits | Query too long or too much payload in URI |
| Wrong filter returned | Query parser/business logic | First/last/all, repeated parameters, and encoding |
| Redirect loses filters | URI reference resolution | Does Location query replace old query |
| Cache returns stale/wrong data | Cache canonicalization | Query order, duplicates, Vary, cache directives |

**There is no dedicated HTTP status code for “invalid repeated tag.”** The API selects a code matching semantics and contract, then provides a helpful response body for the client to fix the request.

### How to observe with curl

Illustrative commands runnable in an appropriate environment:

~~~bash
curl -v 'https://example.com/books?tag=java&tag=http'
curl -v 'https://example.com/books?tag='
curl -v 'https://example.com/books?tag'
curl -v 'https://example.com/books?q=a%26b'
~~~

Actual HTTP results depend on the server and must not be used to infer another API's rules. The **-v** flag helps inspect request/response and connection details; do not share output containing tokens, cookies, or sensitive data. On PowerShell, use **curl.exe** to avoid colliding with the shell alias.

### Consistent query debugging workflow

1. **Capture the URL actually sent**, not just the URL the code “intended” to build.
2. Parse the URI to check path, **raw query**, and fragment.
3. Record occurrences of each key, **order**, and bare/empty/missing states.
4. Compare encode/decode conventions: UTF-8, **%26**, **%3D**, **%2B**, **+**, duplicate values.
5. Check against the **API contract**: required, default, value type, multiplicity, error policy.
6. Check whether proxy/gateway and framework interpret parameters differently.
7. If an HTTP response exists, read status, headers, body, and relevant logs.
8. If redirects, caches, or signatures are involved, verify the final target URI and canonicalization.

### Protecting sensitive information

**Query parameters are not an ideal place for passwords or access tokens**; URLs can appear in access logs, browser history, monitoring, or be shared. Encoding values does not make them secret. **Paths can also be logged**, so moving secrets from query to path is not a solution. Use HTTPS together with proper authentication, headers, and logging policies.

## 16. Practice exercises with answers

### Exercise 1 — Identifying parameter states

Classify four raw URLs:

~~~text
A. /search
B. /search?q
C. /search?q=
D. /search?q=java
~~~

**Answer:** A: q absent; B: q present without **=**; C: q has explicit empty value; D: q has value **java**. Many parsers merge B and C, yet the raw strings differ.

### Exercise 2 — Query present or absent?

Are **/books** and **/books?** the exact same target URI string?

**Answer:** **No.** The first URL has no query component; the second has an empty query. Applications may handle them identically, yet raw URLs must not be assumed equivalent in every contract or signature.

### Exercise 3 — Repeated query

If a parser uses the **collect all** policy, what does **?tag=java&tag=http** produce?

**Answer:** A list **["java","http"]** for key **tag**, rather than a single string or two differently named keys.

### Exercise 4 — First wins, last wins

For **?mode=read&mode=write**, how do first-wins and last-wins differ?

**Answer:** First-wins picks **read**; last-wins picks **write**. There is no universal HTTP rule forcing either choice. Business parameters must specify clearly, ideally rejecting duplicates if only one value is permitted.

### Exercise 5 — Parameter order

Must **?sort=price&sort=date** and **?sort=date&sort=price** always be equivalent?

**Answer:** **No.** If the API applies multiple sort keys in sequence, they can differ. Do not sort queries automatically before understanding the contract.

### Exercise 6 — List representations

Can you be certain **?tag=java&tag=http** is the same as **?tag=java,http**?

**Answer:** **No.** One form uses repeated keys, the other uses a comma-containing value. The server treats them as equivalent only if the API contract defines so.

### Exercise 7 — Square brackets

Is **?tag[]=java&tag[]=http** guaranteed to be parsed as an array by every HTTP server?

**Answer:** **No.** In general URIs, brackets in a key name do not make it an array; that is a convention of certain frameworks/applications.

### Exercise 8 — Encoding the ampersand character

To give parameter **q** the value **a&b**, should the raw query be **q=a&b** or **q=a%26b** if the parser splits pairs on **&**?

**Answer:** **q=a%26b**. **%26** is an ampersand belonging to the value data. Split the raw query before decoding.

### Exercise 9 — Plus sign in forms

To pass the exact value **C++** using form encoding, use **tag=C++** or **tag=C%2B%2B**?

**Answer:** **tag=C%2B%2B** because raw **+** signs are typically interpreted by form decoders as spaces.

### Exercise 10 — Bare and empty in URLSearchParams

With **new URLSearchParams("debug&empty=")**, what are the typical values of **get("debug")** and **get("empty")**?

**Answer:** Both are typically the empty string **""**. This parser does not preserve the presence/absence of **=** in standard value-access methods.

### Exercise 11 — append vs. set

On URLSearchParams, is calling **append("tag","java")** then **append("tag","http")** the same as calling **set("tag","java")** then **set("tag","http")**?

**Answer:** **No.** `append` retains two occurrences; the second `set` replaces the key's value and removes duplicates, leaving only **http**.

### Exercise 12 — Java getRawQuery

With URI **https://example.com/search?q=a%26b**, why shouldn't you call **getQuery()** and split on **&**?

**Answer:** `getQuery` returns the decoded string **q=a&b**; that **&** was originally q's data. Split the raw query and then decode each value.

### Exercise 13 — POST and query

In request **POST /search?view=compact** with body **tag=java&tag=http**, does **view** belong to the query or the body?

**Answer:** **view=compact** belongs to the target URI query; **tag=...** in the example belongs to the form-urlencoded request body. A framework might merge them when reading parameters, yet the two data sources are distinct.

### Exercise 14 — Cache key

Should a cache merge every **/books?tag=X** into a single entry just because the path matches?

**Answer:** **No.** The target URI includes the query; data can differ by tag. Follow caching semantics and any valid canonicalization rules.

### Exercise 15 — Query-only redirect

Client calls **https://example.com/books?tag=java&tag=http**, server returns **Location: ?page=2**. What is the resolved target URL?

**Answer:** **https://example.com/books?page=2**. The new query replaces the old query without automatically retaining the two tags.

### Exercise 16 — Duplicate keys and authorization

A gateway uses the **first** value of **mode**, while the backend uses the **last** value. Why is this a risky design?

**Answer:** Two layers inspect and execute different meanings of the same request, potentially enabling validation/authorization bypasses. Align parsers or reject duplicates for keys allowing only one value.

### Exercise 17 — Missing and default

An API defines **page** defaulting to 1 when missing, but **page=** as a 400 error. Does a framework automatically applying the default to both cases satisfy the contract?

**Answer:** **No.** If the framework merges missing and empty into the same default, the application needs extra validation or raw parsing to honor the published contract.

### Exercise 18 — Case-sensitive parameter names

Is **?Tag=java&tag=http** automatically two occurrences of the same key?

**Answer:** **No.** The raw names differ. The API contract determines whether case normalization applies; gateway and backend must not use different rules.

### Exercise 19 — Empty value in a list

The illustrative contract requires every **tag** to be non-empty. Is **?tag=java&tag=** valid?

**Answer:** **No**, under the illustrative contract, because one tag item has an empty value; the server should return a validation error such as 400 rather than silently ignoring the invalid item.

### Exercise 20 — Writing the HTTP request target

URL opened by user:

~~~text
https://api.example.com:8443/books?tag=java&tag=http&empty=#intro
~~~

Write the GET request line and Host header for HTTP/1.1 when calling the origin server.

**Answer:**

~~~http
GET /books?tag=java&tag=http&empty= HTTP/1.1
Host: api.example.com:8443
~~~

Fragment **#intro** does not appear in the request target; the query contains two **tag** entries and one **empty=**.

## 17. Summary and practical rules

~~~text
Raw URL: /books?tag=java&tag=http&empty=&debug
              |        |         |       |
              +--------+         |       +-- Bare key, no = sign
                  repeated tag   +---------- Empty value, with = sign

HTTP target URI -> Raw query -> Split pairs per agreed syntax
                                    |
                                    v
                              Decode each key/value
                                    |
                                    v
                        Preserve list + order + state
                                    |
                                    v
                      Apply contract and validation
~~~

**Repeated parameters, empty parameters, and bare parameters do not have uniform semantics across all applications.** RFCs define query syntax in URIs; how to split into key/value, choose first/last/all, handle **=**, **+**, duplicate keys, and defaults depends on the API contract and relevant libraries.

Three most important practices when building HTTP clients and servers:

1. **Define an explicit contract:** multiplicity, required/optional, empty/missing, duplicate policy, ordering, validation, data types, and encoding.
2. **Preserve details before interpreting:** parse raw URI, split query per convention, decode each key/value, and only then construct business data structures.
3. **Ensure all layers agree:** client, gateway, framework, cache, redirects, and request signing must interpret the target URI identically. If a business-control parameter is allowed at most once, rejecting duplicates is usually safer and clearer than arbitrarily picking first or last.

When diagnosing HTTP errors, inspect the **raw request target** first before analyzing status, headers, body, redirects, or caches. This separates parsing and URL issues from DNS/TLS, method, or business logic errors.

### References

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): query component, percent-encoding, and the difference between URI structure and application conventions.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, method, status, redirection, and Location.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target and Host.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): **:path** pseudo-header.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): primary cache key, Vary, and cache semantics.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URLSearchParams, application/x-www-form-urlencoded, and URL serialization.
- [Java SE API — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html), [URLEncoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLEncoder.html), and [URLDecoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLDecoder.html): URI parsing and form value operations.
- [Jakarta Servlet API — HttpServletRequest](https://jakarta.ee/specifications/servlet/): raw query and getParameterValues.
- [Spring Framework — @RequestParam](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestparam.html): request parameter binding in Spring MVC.
