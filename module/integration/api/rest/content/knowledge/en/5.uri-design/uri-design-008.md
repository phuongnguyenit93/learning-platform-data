# Repeated Query Parameters, Parameter Lists, and Serialization Conventions

A URI like `/orders?status=PAID&status=SHIPPED` has two occurrences of the `status` key. That can be a valid list representation. By contrast, `/orders?page=0&page=1` carries two competing values for a pagination parameter that may accept only a single value. Seeing a repeated key alone is not enough to judge whether a request is valid or invalid: the decision must come from each parameter's contract.

In the **URI Design** chapter of the `INTEGRATION_API_REST` module, this lesson focuses on turning filtering, sorting, and pagination intents into queries that clients, Java/Spring, gateways, and OpenAPI tools interpret consistently. The goal is designing a clear, implementable, testable data contract.

After this lesson, you should be able to:

- Choose how to represent lists and distinguish them from invalid repeated scalar parameters.
- Specify semantics for ordering, duplicate items, absent parameters, and empty values.
- Declare serialization conventions accurately in OpenAPI.
- Capture all values on the server, validate against the contract, and only then translate into business filters.
- Identify how query conventions affect caching, request signing, and error handling.

## 1. Queries Do Not Automatically Carry Application Data Types

Consider the URI:

```text
/orders?status=PAID&status=SHIPPED&sort=-createdAt&sort=id&page=0
```

At the URI syntax level, the query is the part after `?`, before any fragment. Generic URI syntax does not require a query to be a map, an array, or a JSON document. Using `&` to separate pairs and `=` to separate names from values is a widespread convention among applications and web libraries.

Under that convention, think of request input as a **sequence of name–value pairs** in which the same name can appear multiple times:

```text
("status", "PAID")
("status", "SHIPPED")
("sort", "-createdAt")
("sort", "id")
("page", "0")
```

A structure like `Map<String, String>` cannot fully represent this input. If a library silently keeps only the first or last value, the server can lose information before validating the request.

A structure like `MultiValueMap<String, String>` is better suited for preserving the list of values per key. However, that does not mean the contract must allow every key to repeat. The parser must still distinguish:

| Parameter | Contract type | Valid example | When key repeats |
|---|---|---|---|
| `status` | List of statuses | `status=PAID&status=SHIPPED` | Allowed within limits |
| `sort` | Ordered list of criteria | `sort=-createdAt&sort=id` | Allowed; order preserved |
| `page` | Single integer | `page=0` | Rejected |
| `size` | Single integer | `size=20` | Rejected |

**Repeated keys**, **duplicate values**, and **element order** are three distinct issues. Make an explicit decision for each one.

## 2. Common Ways to Serialize Lists

A logical list:

```json
["PAID", "SHIPPED"]
```

can be placed in a query in several ways:

| Representation | Illustrative query | What must be clarified |
|---|---|---|
| Repeated key | `status=PAID&status=SHIPPED` | Server must read multiple values |
| Comma-delimited | `status=PAID,SHIPPED` | How commas inside an element are handled |
| Space-delimited | `status=PAID%20SHIPPED` | Whether spaces are data or delimiters |
| Pipe-delimited | `status=PAID%7CSHIPPED` | How `|` inside data is represented |
| Bracketed key | `status%5B%5D=PAID&status%5B%5D=SHIPPED` | `status[]` means an array only if the framework or contract defines it |
| Indexed key | `status%5B0%5D=PAID&status%5B1%5D=SHIPPED` | Indexing rules, gaps, and duplicate indexes |
| JSON in one value | `status=%5B%22PAID%22%2C%22SHIPPED%22%5D` | Requires explicitly documented JSON serializer and parser |

No universal HTTP rule turns all the forms above into the same array. If the backend reads key `status`, an actual key named `status[]` may be treated as a different parameter.

For simple lists, **repeating the same key is usually the easiest option to maintain**. Each value has clear boundaries, no extra inner delimiter needs to be chosen, and it can be described directly in OpenAPI.

That does not mean legacy systems using commas must change. For a closed set of values such as status codes, commas can work well if contracts and tooling support them consistently. What matters is choosing and publishing one canonical convention.

### 2.1. Do Not Mix Conventions Silently

If the contract picks repeated keys, this request has two elements:

```text
/orders?status=PAID,SHIPPED&status=CANCELLED
```

```text
["PAID,SHIPPED", "CANCELLED"]
```

It does not automatically have three elements. If `PAID,SHIPPED` is not a valid enum value, the server must return an error per the contract.

Silently accepting both repeated keys and commas causes clients to develop divergent understandings. If a compatibility migration period is required, specify format detection rules, ambiguous cases, support timeline, and test cases for each format.

### 2.2. Commas Inside Values Are a Real Problem

Suppose a tag has value `research,design`. With repeated keys, it is a single element:

```text
/articles?tag=research%2Cdesign&tag=java
```

If using comma-delimited lists, you must distinguish commas acting as delimiters from commas belonging to tag content. Percent-encoding does not solve this if a library decodes the entire value first and then splits on `,`.

A format-aware parser may need to preserve raw boundaries before decoding, or the contract must restrict allowed characters per element. When free-form strings can contain delimiters, repeated keys avoid this entire class of ambiguity.

## 3. Distinguish Absent, Empty, and Empty List

The following requests are not automatically equivalent:

```text
/orders
/orders?status=
/orders?status
/orders?status=PAID&status=
/orders?status=[]
```

A clear convention for a status filter could be:

| Input | Chosen interpretation |
|---|---|
| `status` absent | Do not apply a status filter |
| `status=PAID` | Filter by status `PAID` |
| `status=PAID&status=SHIPPED` | Match either status |
| `status=` | Error: empty element |
| `status` without `=` | Error if parser treats it as an empty value |
| `status=PAID&status=` | Fail the entire request |
| `status=[]` | Enum error; this is the literal string `[]`, not an empty array |

A bare `key` without `=` can be parsed differently across libraries. Test your deployment stack's actual behavior and state clearly that filter parameters require valid values.

For the endpoint above, an empty filter list is expressed by **omitting the key altogether**. There is no universal empty-list syntax across all query styles.

Some domains distinguish an empty list meaning "zero results" from "no filter." In that case, design an interface that expresses that distinction—such as a search structure in a request body with its own contract. Never assign special meaning to the string `[]` without documenting it to clients.

## 4. Duplicates, Ordering, and Filter Combination

### 4.1. Lists Used as Sets

For a status filter:

```text
status=PAID&status=SHIPPED
status=SHIPPED&status=PAID
status=PAID&status=PAID&status=SHIPPED
```

The contract can define all three as expressing the same business condition:

```text
order.status in {PAID, SHIPPED}
```

Here, order does not affect results, and duplicates are removed after validation. If you choose to reject duplicates instead of deduplicating, document that explicitly and reflect it in tests.

In this lesson, the `status` filter accepts duplicates and deduplicates them. Element-count limits still apply to the **input before deduplication**, so an overly long request cannot become valid merely because it collapses to one value.

### 4.2. Ordered Lists

For sorting:

```text
sort=-createdAt&sort=id
```

means sort by `createdAt` descending, then by `id` ascending when `createdAt` values tie.

Reversing the order:

```text
sort=id&sort=-createdAt
```

changes sort priority. Never reorder `sort` values just to make URLs look tidy or to normalize cache keys.

The contract must require clients, proxies, and servers to preserve the value order of this list. If infrastructure does not guarantee that, choose another ordering representation and test the full request path.

Adding a tie-breaker key like `id` makes results deterministic when other values match. This does not eliminate page drift across pages if using offset pagination while data mutates.

### 4.3. Lists Do Not Inherently Mean AND or OR

Two similar-looking URIs can have different semantics:

```text
/orders?status=PAID&status=SHIPPED
/articles?tag=java&tag=spring
```

An API can define:

- `status`: order has one of the statuses (OR within the list).
- `tag`: article must have all listed tags (AND within the list).
- Across different filter groups: combined with AND.

Serialization describes only how values are transmitted. Logical combination is a separate part of the contract. Never infer AND or OR merely from a key repeating.

## 5. Percent-Encoding and Query Parsing Order

Characters with delimiter roles must be encoded when they belong to data:

| Logical value of an element | Form in query |
|---|---|
| `C++` | `C%2B%2B` |
| `a&b` | `a%26b` |
| `x=y` | `x%3Dy` |
| `research,design` | `research%2Cdesign` |
| `hello world` | `hello%20world` |
| `50%` | `50%25` |
| `part#2` | `part%232` |

An unencoded `&` can start a new query pair. An unencoded `#` starts a fragment; fragments are not sent to the server as part of the HTTP request target.

### 5.1. Watch Out for Plus Signs

Some encoders and decoders following `application/x-www-form-urlencoded` use `+` to represent a space. In general URI syntax, `+` does not automatically mean a space.

To transmit `C++` unambiguously across stacks that commonly apply form rules, clients should emit:

```text
/articles?tag=C%2B%2B
```

If a client sends raw `tag=C++`, a form-style parser may return `C` followed by two spaces. Do not "fix" this bug by trimming on the server: the original data has already been corrupted.

### 5.2. Parse Boundaries Before Decoding Data

Under the query-pair convention used here, the conceptual pipeline is:

```text
Raw query
    -> split pairs at raw &
    -> split name and value at the first raw =
    -> decode each component per convention and UTF-8
    -> group values by key, preserving order where needed
    -> validate data types and business rules
```

Never decode the entire query first and then split at `&`, because `%26` inside data will be mistaken for a delimiter. Nor should you decode a second time on values already decoded by the framework.

For example, `%2526` decoded once becomes the string `%26`. If the application decodes it again, it becomes `&` and alters the input outside the contract.

In Java/Spring, normally rely on the framework parser and accept already-decoded data. Do not rewrite query parsing with `split("&")` or call `URLDecoder` on values obtained from `@RequestParam`.

## 6. A Concrete Contract for `GET /orders`

Running example:

```http
GET /orders?status=PAID&status=SHIPPED&sort=-createdAt&sort=id&page=0&size=20 HTTP/1.1
Host: api.example.com
Accept: application/json
```

Endpoint conventions:

| Parameter | Rule |
|---|---|
| `status` | Repeated query; max 8 input items; values in `NEW`, `PAID`, `SHIPPED`, `CANCELLED` |
| `status` semantics | OR across values; omitting key means no filter; deduplicated |
| `sort` | Repeated query; max 3 client-supplied criteria; order preserved |
| `sort` syntax | Field name for ascending, `-` prefix for descending; allows `createdAt`, `totalAmount`, `id` |
| Repeated fields in `sort` | Rejected, even if `id` and `-id` appear together |
| Default `sort` | `-createdAt`, then `id` |
| Tie-breaker key | If client sends `sort` without `id`, server appends ascending `id` |
| `page` | Single parameter; decimal integer from 0 to 1,000,000; default 0 |
| `size` | Single parameter; decimal integer from 1 to 100; default 20 |
| Undeclared keys | Return `400 Bad Request` per this endpoint's policy |
| Empty or whitespace-only values | Invalid |
| Casing and whitespace | Enum values and field names are case-sensitive; no automatic trimming |

The page limit here is an example decision, not an HTTP limit. Production systems must select limits based on domain needs and query capacity.

`page` and `size` values accept only ASCII digits. This contract rejects `+`, `-`, whitespace, or decimals. Leading zeros may be accepted and normalized to integers; if you want to forbid them, add a matching rule and test.

Examples:

```text
/orders?page=0&page=1       -> 400: page must appear at most once
/orders?page=0&page=0       -> 400: still a repeated single-value parameter
/orders?status=paid         -> 400: invalid enum
/orders?status=PAID,SHIPPED -> 400: comma-delimited format not used
/orders?sort=-createdAt     -> valid; appends ascending id
/orders?sort=id&sort=-id    -> 400: duplicate sort field
/orders?stats=PAID          -> 400: unsupported key
```

Never let a filter parameter double as an authorization mechanism. For example, accepting `tenantId` in a query does not authorize access to that tenant; the server must still authenticate and check permissions against the caller's identity.

## 7. Documenting with OpenAPI

For array query parameters in OpenAPI 3, pay attention to `style` and `explode`:

| Configuration | Typical query format |
|---|---|
| `style: form`, `explode: true` | `status=PAID&status=SHIPPED` |
| `style: form`, `explode: false` | `status=PAID,SHIPPED` |
| `style: spaceDelimited`, `explode: false` | `status=PAID%20SHIPPED` |
| `style: pipeDelimited`, `explode: false` | `status=PAID%7CSHIPPED` |

For query parameters, `form` is the default style; with `form`, `explode` defaults to `true`. Even so, stating them explicitly helps readers and SDK generators see the API's choice immediately.

`deepObject` is used when representing objects in queries under the corresponding convention. It is not a magic switch guaranteeing uniform serialization across all nested array structures.

The declaration below documents the example's parameters. It is an excerpt meant to live inside a full OpenAPI document:

```yaml
paths:
  /orders:
    get:
      summary: List orders
      parameters:
        - name: status
          in: query
          required: false
          style: form
          explode: true
          description: >-
            OR across statuses. Omitting the parameter means no filter.
            Empty items are rejected. Accepts up to 8 input values;
            duplicates are removed before querying.
          schema:
            type: array
            minItems: 1
            maxItems: 8
            items:
              type: string
              enum: [NEW, PAID, SHIPPED, CANCELLED]
          example: [PAID, SHIPPED]
        - name: sort
          in: query
          required: false
          style: form
          explode: true
          description: >-
            Preserves criterion order. A - prefix indicates descending.
            Cannot repeat the same field, even with opposite directions.
            If id is omitted, the server appends ascending id.
          schema:
            type: array
            minItems: 1
            maxItems: 3
            default: [-createdAt, id]
            items:
              type: string
              pattern: '^-?(createdAt|totalAmount|id)$'
          example: [-createdAt, id]
        - name: page
          in: query
          required: false
          description: >-
            Single value, ASCII digits only;
            repeated keys are rejected even when values match.
          schema:
            type: integer
            minimum: 0
            maximum: 1000000
            default: 0
        - name: size
          in: query
          required: false
          description: >-
            Single value, ASCII digits only;
            repeated keys are rejected even when values match.
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
      responses:
        '200':
          description: Page of results matching the filters
        '400':
          description: Query violates the contract
```

Do not declare `uniqueItems: true` on `status` if the server permits sending duplicates and deduplicates them as in the example. Conversely, if the contract rejects duplicates, that constraint helps express part of that requirement.

Schemas and descriptions do not automatically enforce all runtime behaviors. Rules such as "no repeated sort field even with opposite directions," "no repeated scalars," and unknown-key policies must still be implemented in the application or an appropriate request-validation layer. Verify actual URLs generated by SDKs, as tooling support varies across serialization styles.

## 8. Receiving and Validating in Java/Spring

### 8.1. Capture All Values Before Type Conversion

The following example uses Java 17+ and Spring's `MultiValueMap`. The parser receives strings already decoded by the framework, then enforces the contract from the previous section.

Reading `page` and `size` as lists of strings first allows detecting repeated keys. Binding directly to a single numeric type can leave multi-value handling dependent on converters and configuration; never rely on implicit behavior as your API contract.

```java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

import org.springframework.http.HttpStatus;
import org.springframework.util.MultiValueMap;
import org.springframework.web.server.ResponseStatusException;

public final class OrderQueryParser {
    private static final Set<String> KEYS =
            Set.of("status", "sort", "page", "size");
    private static final Set<String> SORT_FIELDS =
            Set.of("createdAt", "totalAmount", "id");

    public enum Status { NEW, PAID, SHIPPED, CANCELLED }

    public record SortTerm(String field, boolean descending) {}

    public record Criteria(
            List<Status> statuses,
            List<SortTerm> sort,
            int page,
            int size) {}

    public static Criteria parse(MultiValueMap<String, String> query) {
        for (String key : query.keySet()) {
            if (!KEYS.contains(key)) {
                throw bad("query", "Unsupported parameter present");
            }
        }

        List<String> rawStatuses = many(query, "status", 8);
        Set<Status> statuses = new LinkedHashSet<>();
        for (String value : rawStatuses) {
            try {
                statuses.add(Status.valueOf(value));
            } catch (IllegalArgumentException ex) {
                throw bad("status", "Invalid status");
            }
        }

        List<String> rawSort = many(query, "sort", 3);
        if (!query.containsKey("sort")) {
            rawSort = List.of("-createdAt", "id");
        }

        List<SortTerm> sort = new ArrayList<>();
        Set<String> seenFields = new LinkedHashSet<>();
        for (String value : rawSort) {
            boolean descending = value.startsWith("-");
            String field = descending ? value.substring(1) : value;
            if (!SORT_FIELDS.contains(field)) {
                throw bad("sort", "Invalid sort field");
            }
            if (!seenFields.add(field)) {
                throw bad("sort", "Sort field must not repeat");
            }
            sort.add(new SortTerm(field, descending));
        }
        if (!seenFields.contains("id")) {
            sort.add(new SortTerm("id", false));
        }

        int page = singleInt(query, "page", 0, 0, 1_000_000);
        int size = singleInt(query, "size", 20, 1, 100);
        return new Criteria(
                List.copyOf(statuses), List.copyOf(sort), page, size);
    }

    private static List<String> many(
            MultiValueMap<String, String> query, String key, int maximum) {
        if (!query.containsKey(key)) {
            return List.of();
        }
        List<String> values = query.get(key);
        if (values == null || values.isEmpty() || values.size() > maximum) {
            throw bad(key, "Invalid number of values");
        }
        for (String value : values) {
            if (value == null || value.isBlank()) {
                throw bad(key, "Empty values are not allowed");
            }
        }
        return values;
    }

    private static int singleInt(
            MultiValueMap<String, String> query,
            String key, int fallback, int minimum, int maximum) {
        if (!query.containsKey(key)) {
            return fallback;
        }
        List<String> values = many(query, key, 1);
        String raw = values.get(0);
        if (!raw.matches("[0-9]+")) {
            throw bad(key, "Must be an integer consisting only of ASCII digits");
        }
        final int value;
        try {
            value = Integer.parseInt(raw);
        } catch (NumberFormatException ex) {
            throw bad(key, "Integer exceeds representable range");
        }
        if (value < minimum || value > maximum) {
            throw bad(key, "Value outside allowed range");
        }
        return value;
    }

    private static ResponseStatusException bad(String key, String message) {
        return new ResponseStatusException(
                HttpStatus.BAD_REQUEST, key + ": " + message);
    }
}
```

The parser does not trim values. `" PAID "` is rejected during enum parsing; `" createdAt"` is rejected because it is not in the allowed field set. Neither comma-delimited lists nor `status[]` syntax are implicitly converted.

A controller can accept the query and pass validated criteria to the business layer:

```java
@GetMapping("/orders")
public OrderPage listOrders(@RequestParam MultiValueMap<String, String> query) {
    OrderQueryParser.Criteria criteria = OrderQueryParser.parse(query);
    return orderService.search(criteria);
}
```

This is an illustrative integration snippet: `OrderPage` and `orderService` are application types and services, not Spring components. Annotations must be imported from `org.springframework.web.bind.annotation`.

The query layer must map allowed fields to ORM expressions or fixed column names. Never concatenate `sort` strings from the request directly into SQL, even with query parsing in place.

### 8.2. Errors Need a Consistent Structure

`ResponseStatusException` above illustrates returning status 400. The actual response shape depends on the application's error-handling configuration. If the API publishes a specific error structure, an exception handler or equivalent mechanism must produce that exact structure.

Example Problem Details error contract for a request with two `page` values:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
```

```json
{
  "type": "about:blank",
  "title": "Bad Request",
  "status": 400,
  "detail": "Parameter page must have exactly one value.",
  "invalidParams": [
    {
      "name": "page",
      "reason": "multiple_values_not_allowed"
    }
  ]
}
```

`invalidParams` is an API-chosen extension; clients need a documented schema and stable error codes. Never assume every framework populates this field automatically.

If a query is malformed, never return `200` with an empty list to hide the error. An empty list means the request was valid and matched no data. That is a different situation from a request that cannot be understood under the contract.

## 9. Building URIs on the Client Side

Clients should build queries using a URI library instead of manual string concatenation:

```java
import java.net.URI;
import java.util.Map;
import org.springframework.web.util.UriComponentsBuilder;

URI uri = UriComponentsBuilder
        .fromUriString("https://api.example.com/articles")
        .queryParam("tag", "{first}")
        .queryParam("tag", "{second}")
        .encode()
        .buildAndExpand(Map.of("first", "C++", "second", "a&b"))
        .toUri();

// https://api.example.com/articles?tag=C%2B%2B&tag=a%26b
```

Here, using URI variables and calling `encode()` before expansion encodes reserved characters inside values. `articles` is a separate example for a free-form string tag list; it does not add `tag` to the `/orders` contract.

For a list, the client adds one query parameter per item and preserves order when the parameter is ordered. When an omitted list means "no filter," the client omits the key instead of sending `key=[]` or `key=`.

Do not pre-encode values and then feed them into a builder that also encodes. For example, passing pre-encoded `C%2B%2B` as raw data turns `%` into `%25`, producing `C%252B%252B`.

## 10. Caching and Query Canonicalization

Two URIs with identical business results do not necessarily share a cache entry:

```text
/orders?status=PAID&status=SHIPPED
/orders?status=SHIPPED&status=PAID
```

Caches may treat them as two separate keys unless an appropriate normalization rule is configured. A CDN may also be configured to include only certain parameters in the cache key; omitting a filter parameter can serve the wrong data to another request.

For this example, if normalization is desired, design a consistent policy:

1. Parse and validate the entire query first, including rejecting repeated scalars.
2. Normalize `status` according to set semantics: deduplicate and sort in a chosen order.
3. Preserve the order of `sort` criteria and apply the same tie-breaker rule.
4. Decide explicitly whether defaults collapse with omitted parameters.
5. Re-encode using one convention while preserving appropriate cache policies and authorization.

Never apply a blanket "sort all query pairs by key and value" function across all endpoints. It can alter the meaning of ordered lists like `sort`.

The `Vary` header describes a response's dependency on request headers. It does not replace configuring query parameters into the cache key. For personal or authenticated data, URI normalization also does not replace proper cache directives and access boundaries.

If the system signs requests, client and server must agree on whether signatures use the raw string or a specific canonical representation, including repeated keys, ordering, spaces, and percent-encoding. Never re-normalize after computing a signature under a different rule.

## 11. Preventing Discrepancies Between Gateway and Application

The following request can cause trouble if processing layers disagree:

```text
/orders?size=20&size=100000
```

For example, the gateway checks the first value while the application uses the last value. The gateway's limit check then fails to reflect the value actually processed. This is a form of risk caused by divergent HTTP parameter interpretation, commonly known as HTTP parameter pollution.

A sound design approach:

- Declare which keys may repeat and which are strictly single-valued.
- Ensure every layer sees all values before making decisions.
- Reject repeated scalars rather than silently picking the first or last value.
- Share one serialization convention across documentation, gateway, server, and SDKs.
- Bound the parameter count, element count, per-value length, and total request-target length.

The example parser bounds element counts and numeric values. Total request-target and string length limits still require configuration or additional checks at the HTTP server/gateway and application appropriate to the deployment.

There is no single URL length limit across all browsers, proxies, and servers. A request may be rejected before reaching the controller—for example with `414 URI Too Long`—depending on limits and the detecting layer.

If search needs involve thousands of IDs or complex nested criteria, design a search operation using a request body with its own contract and cache policy. Never assume putting a body on `GET` will be handled uniformly by all clients and intermediaries.

## 12. Contract Test Matrix

Tests should send real requests through the HTTP parser. Testing only a function that receives a pre-built `List<String>` misses decoding bugs, repeated keys, and how the framework collects parameters.

| Request or scenario | Expected per the lesson's contract |
|---|---|
| `/orders` | No status filter; default sort; page 0, size 20 |
| `status=PAID&status=SHIPPED` | Both values preserved; OR condition |
| `status=PAID&status=PAID` | One business value after deduplication |
| Nine occurrences of `status=PAID` | `400` because it exceeds limit before deduplication |
| `status=PAID,SHIPPED` | `400`, no automatic comma splitting |
| `status=` or `status` | `400` if parser maps bare key to empty value |
| `status=PAID&status=` | `400` for the whole request |
| `status=%20PAID%20` | `400`, no automatic trimming |
| `status%5B%5D=PAID` | `400` because key `status[]` is unsupported |
| `page=0&page=0` | `400` even though both values match |
| `page=0&page=1` | `400`, does not pick first or last |
| `page=abc`, `page=-1`, `size=0` | `400` |
| `page=999999999999999999999` | `400`, does not overflow into another value |
| `sort=-createdAt&sort=id` | Preserves priority: `createdAt` then `id` |
| `sort=id&sort=-createdAt` | Preserves priority: `id` then `createdAt` |
| `sort=totalAmount` | Appends ascending `id` |
| `sort=id&sort=-id` | `400` because the same field repeats |
| `sort=password` | `400` because field is not allowed |
| `stats=PAID` | `400` per unknown-key policy |

For the illustrative tag endpoint, add these cases:

| Query | Expected value after one decode |
|---|---|
| `tag=C%2B%2B` | One item `C++` |
| `tag=a%26b&tag=java` | Two items `a&b` and `java` |
| `tag=research%2Cdesign` | One item containing a comma |
| `tag=%2526` | One item `%26`; not decoded further into `&` |

If gateways, CDNs, or generated SDKs are in the path, include tests running through them. For ordered lists, verify value ordering inside the application; for caches, verify requests with different filters never accidentally share cached results.

## 13. Design Process for a New List Parameter

When adding a filter such as `category`, answer in order:

1. **What is the data type?** A single string, a set, an ordered sequence, or an object?
2. **How is it represented on the wire?** Repeated query keys, delimiter, or another format?
3. **How do absent and empty differ?** No filter, zero results, or error?
4. **Are duplicates allowed?** Deduplicate or reject; at what stage is the count limit enforced?
5. **Does order matter?** If so, every layer must preserve it.
6. **Is the list combined with AND or OR?** How do separate filter groups combine?
7. **Which server structure receives and validates it?** Can it see repeated scalars before type conversion?
8. **Do OpenAPI, SDKs, and the gateway agree?** Verify with real URLs and integration tests.

With repeated query keys, a solid contract does not stop at saying "this parameter is an array." It must document wire representation, decoding, element semantics, and invalid input handling. When these decisions appear consistently across URIs, OpenAPI, and Java/Spring code, clients can send accurate data and servers can process requests predictably.
