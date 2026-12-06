# Conventions for Repeated Query Parameters, Lists, and Boolean Values

## 1. Why Do Simple Query Parameters Still Cause Integration Bugs?

A sales application wants to search for products matching two statuses and fetch only items currently in stock:

~~~http
GET /v1/products?status=ACTIVE&status=BACKORDER&inStock=false HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer <access-token>
~~~

At least four misunderstandings can occur:

- A client library preserves **two values** for `status`, while the server framework reads only the **first value**.
- A gateway converts the query into a map, inadvertently keeping only the **last value**.
- The server sees the string `"false"` and treats it as **true** because the string is non-empty.
- Another service assumes `status=ACTIVE,BACKORDER` is equivalent to two repeated `status` parameters, yet the receiver does not support commas as delimiters.

The result can be dropped records, returning out-of-scope data, corrupting caches, or causing authorization discrepancies across components.

In **INTEGRATION_API_FUNDAMENTALS**, we design APIs as **communication contracts between systems**. Although the query string is a small part of a URI, it still requires agreement on **syntax, data types, default values, error handling, security, performance, and compatibility**. This lesson belongs to the chapter **“Input Handling, Validation, and Updates”**, focusing on three easily overlooked issues: **duplicate parameter names, multi-value lists, and booleans**.

After this lesson, you will be able to:

1. Distinguish URI rules from API-specific conventions when interpreting query parameters.
2. Design list transmission using **repeated keys** or **delimiters** and describe it with OpenAPI.
3. Clearly define **true/false**, **absent**, **empty**, and distinct business states.
4. Prevent inconsistencies across clients, gateways, frameworks, caches, and authorization layers.
5. Build test matrices and consistent error handling for integration APIs.

## 2. URIs Have a Query String, Yet HTTP Does Not Define All Query Parameter Conventions

URI structure per RFC 3986 permits a **query component** after `?`. Example:

~~~text
https://api.example.com/v1/products?status=ACTIVE&inStock=true
                                |                 |
                                |                 +-- query component
                                +-- path
~~~

In practice, many APIs interpret queries as **name–value** pairs, using `&` between pairs and `=` between name and value:

~~~text
?name=value&name2=value2
~~~

However, **RFC 3986 does not mandate that every application use this format**. It is a common convention heavily influenced by `application/x-www-form-urlencoded` parsing in frameworks.

Therefore, upon receiving:

~~~text
?tag=red&tag=blue
~~~

HTTP/URI **does not inherently define** whether this is an array `["red","blue"]`, whether only `red` is taken, or whether only `blue` is taken. That is an **interpretation rule belonging to the API contract**.

### 2.1. Questions the Contract Must Answer

For each query parameter, lock down:

| Question | Example |
| --- | --- |
| Are parameter names case-sensitive? | Does `inStock` differ from `instock`? |
| Is it scalar or array? | `limit=20` vs. `status=ACTIVE&status=PENDING` |
| Can the name be repeated? | `?status=A&status=B` |
| If a scalar is repeated, how is it handled? | Reject or apply an intentional rule? |
| What is the list delimiter? | Repeated keys or commas? |
| What does an empty value mean? | Is `?tag=` an empty element? |
| What happens when omitted? | No filter, default value, or error? |
| Which strings do booleans accept? | Only `true`/`false`, or also `1`/`0`? |
| Do order and duplicate values matter? | `sort=name&sort=-price` |
| What do invalid errors return? | 400, 422, and application error code |
| Are there size/count limits? | Max 20 statuses, max 100 IDs |

Writing merely “query params: `status`, `inStock`” is not enough for polyglot clients to behave consistently.

## 3. A Parameter Appearing Multiple Times: Scalars and Multivalues Must Differ

Consider three requests:

~~~http
GET /v1/products?limit=20 HTTP/1.1
GET /v1/products?limit=20&limit=50 HTTP/1.1
GET /v1/products?status=ACTIVE&status=PENDING HTTP/1.1
~~~

`limit` is typically a **scalar integer**, whereas `status` may be published as an **array of enums**.

### 3.1. Repeated Scalars: Reject Ambiguity

If the API defines `limit` as a scalar, the question is whether `limit=20&limit=50` means 20 or 50. Libraries can diverge:

- Parser A takes the **first value**.
- Parser B takes the **last value**.
- Parser C returns a **two-element array**.
- Parser D joins them into a string.
- A gateway may drop or reorder pairs.

Unless there is a special reason, the safe choice is to **detect and reject repeated scalars** with a clear contract error. Never rely on a framework's default first/last choice.

Illustrative error example:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/duplicate-query-parameter",
  "title": "Tham số query không hợp lệ",
  "status": 400,
  "code": "DUPLICATE_QUERY_PARAMETER",
  "parameter": "limit",
  "detail": "limit chỉ được xuất hiện một lần."
}
~~~

`code` and `parameter` are extension fields **defined by this API**, not mandatory fields in every Problem Details payload.

### 3.2. Repeatable Arrays: Preserve All Values

If `status` is published as an array:

~~~text
?status=ACTIVE&status=PENDING
~~~

then the server can parse it as:

~~~json
{
  "status": ["ACTIVE", "PENDING"]
}
~~~

**Condition:** the parameter name must be published as multi-valued. Do not treat every repeated parameter as an array merely because a parser returns a list.

Also specify what happens for:

~~~text
?status=ACTIVE&status=ACTIVE
~~~

Options include:

- **Keep both elements** if count and order carry meaning.
- **Deduplicate** if it is a set filter where repeated identical values add no meaning.
- **Reject duplicate values** to catch client bugs.

No single choice fits every field. For example, `status` used as a set can deduplicate, whereas `sort=priority&sort=-createdAt` must **preserve order** because sort precedence matters.

### 3.3. Repeating Keys Is Not Repeating Values Inside One String

These two requests are not automatically equivalent:

~~~text
?status=ACTIVE&status=PENDING
?status=ACTIVE,PENDING
~~~

They are only equivalent if the contract defines both serialization styles and the parser implements both. **Recommendation:** pick **one canonical representation** per parameter and avoid mixing them arbitrarily.

## 4. Lists in Queries: Repeated Keys or Delimited Characters?

Common representations:

~~~text
# Repeat the same parameter name
?ids=101&ids=102&ids=103

# Join with commas
?ids=101,102,103

# Percent-encoded spaces
?ids=101%20102%20103

# Pipe delimiter
?ids=101%7C102%7C103
~~~

These are four different **serialization** options. No HTTP rule says a server must understand all of them simultaneously.

| Option | Strengths | Risks |
| --- | --- | --- |
| **Repeated keys** | Few collisions when elements contain commas; many libraries support multimaps | Framework keeps only one value; requires duplicate rules |
| **Comma-separated** | Shorter URIs, readable for simple IDs/enums | Real values contain commas; needs consistent escaping rules |
| **Space-delimited** | Can fit a custom-defined schema | Values with spaces and percent-decoding easily cause ambiguity |
| **Pipe-delimited** | Delimiter stands out to human readers | Must percent-encode `|` in URIs; still needs value escaping |

**For filtering by IDs and enums in integration APIs**, repeated keys are usually a pragmatic default when clients and frameworks support them fully. Choosing comma-separated is also valid if published clearly, suited to the elements, and tested in the parser.

### 4.1. Values Containing the Delimiter

Suppose an API filters by label name, and a valid label is `New York, NY`. With comma-separated:

~~~text
?labels=New%20York%2C%20NY,Boston
~~~

Here the comma **inside the first value** is encoded as `%2C`, while the comma separating the two items is the delimiter. To distinguish them accurately, the parser must process syntax at the right layer rather than percent-decoding the whole string into `New York, NY,Boston` and blindly splitting on commas.

If the framework decodes upfront and loses escaping on commas, use a parser library that preserves structure or **choose repeated keys**:

~~~text
?labels=New%20York%2C%20NY&labels=Boston
~~~

Then, after splitting pairs cleanly and decoding values, the two elements are `New York, NY` and `Boston`, with less ambiguity.

### 4.2. How Are Empty Arrays Represented?

With repeated keys, **omitting the parameter** usually represents having no filter values:

~~~text
GET /v1/products
~~~

Yet “not sending the parameter” does not necessarily equal “sending an empty array”. An API may want to distinguish:

- **No `status`** → apply no status filter.
- **Empty array** → filter against an empty set, likely returning zero records.
- **`?status=`** → one parameter whose value is an empty string, usually not a valid enum.

If business logic truly needs to distinguish an empty array from an omitted filter, ordinary query representation may be insufficient. Define a published convention or consider a JSON request body on an appropriate search endpoint; **never assume `status=` means an empty array**.

### 4.3. Duplicate Values and Array Order

- For set filtering: `?category=A&category=B` may mean “A or B”, where order is irrelevant.
- For sort precedence: `?sort=priority&sort=-createdAt` has meaningful priority order; swapping positions changes results.
- For sequences of operations, multi-valued query parameters are usually unsuitable when step order and types are complex; a schema-backed body may be needed.

In the contract, separate **array serialization** from **element semantics**: ordering, max count, uniqueness, OR/AND filtering, and invalid-value handling.

## 5. How Does OpenAPI 3.1 Describe Query Arrays?

OpenAPI provides `style` and `explode` for query parameters. For `in: query`, `style: form` is a common choice.

### 5.1. form + explode: true — Repeated Keys

~~~yaml
parameters:
  - name: status
    in: query
    required: false
    style: form
    explode: true
    schema:
      type: array
      items:
        type: string
        enum: [ACTIVE, PENDING, BACKORDER]
      maxItems: 10
      uniqueItems: true
~~~

Corresponding request:

~~~text
?status=ACTIVE&status=PENDING
~~~

Here OpenAPI describes `status` as **an array** serialized as **multiple pairs with the same name**. `uniqueItems: true` states the non-duplication requirement, yet the server must still enforce validation rather than assuming declaration alone causes frameworks to enforce it.

### 5.2. form + explode: false — Commas

~~~yaml
parameters:
  - name: status
    in: query
    required: false
    style: form
    explode: false
    schema:
      type: array
      items:
        type: string
        enum: [ACTIVE, PENDING, BACKORDER]
~~~

Corresponding request:

~~~text
?status=ACTIVE,PENDING
~~~

**Changing only `explode` changes the array representation.** Clients generated from OpenAPI and the server must agree. Never flip `explode: true` to `false` as if it were merely a documentation tweak: clients will send different URLs and parsers will break.

### 5.3. Other Serialization Styles

OpenAPI also includes `spaceDelimited` and `pipeDelimited` for query arrays in suitable configurations, and `deepObject` for flat objects by property name. Example object parameter:

~~~text
?filter[status]=ACTIVE&filter[region]=SOUTH
~~~

This can be described with `style: deepObject`, `explode: true`, and an object schema. However, **behavior with deeply nested objects or nested arrays inside `deepObject` is not standardized uniformly across all parsers**. Do not assume `filter[a][b]` syntax is compatible across frameworks.

An API needing only several scalar filters can pick separate `status`, `region`, and `inStock` parameters instead of introducing an unnecessary complex query-object grammar.

### 5.4. OpenAPI Does Not Replace Business Rules

OpenAPI specifies **wire format** and **data types**, yet you must still document:

- Whether multiple `status` values combine with **OR** or **AND**.
- Whether a list containing both `ACTIVE` and `DISABLED` is valid.
- Whether omitting `status` applies a default or skips filtering.
- Whether values outside the enum are accepted.
- Whether unknown parameters are rejected or ignored.
- Total URI length and max query pair limits.
- How repeated scalar parameters are handled.
- Default pagination or result caps.

Do not treat a syntactically valid OpenAPI schema as proof that both sides agree on all filter semantics.

## 6. Boolean Query Parameters: Values Are Strings Before Parsing

Consider:

~~~text
?inStock=true
?inStock=false
~~~

At the URI layer, `true` and `false` are **character strings**. To become booleans, the server must parse them according to published rules.

**Recommended convention for new APIs:**

- Accept **`true`** → boolean true.
- Accept **`false`** → boolean false.
- Each scalar boolean parameter appears **at most once**.
- Other values such as `1`, `0`, `yes`, `no`, `on`, `off`, `TRUE` are accepted only if the contract **explicitly permits them**.
- When disallowed, return a validation error instead of guessing the caller's intent.

Illustrative table for a lowercase-only policy:

| Query | Parse result | Notes |
| --- | --- | --- |
| `?inStock=true` | `true` | Valid |
| `?inStock=false` | `false` | Valid |
| `inStock` omitted | *absent* | Apply absence policy |
| `?inStock=` | Error | Empty string, not false |
| `?inStock` | Error under this convention | Value absent after name, not true |
| `?inStock=1` | Error | Do not treat 1 as true automatically |
| `?inStock=0` | Error | Do not treat 0 as false automatically |
| `?inStock=TRUE` | Error | Uppercase unsupported unless published |
| `?inStock=yes` | Error | Aliases unsupported |
| `?inStock=false&inStock=true` | Error | Repeated boolean scalar |

Another API may accept case-insensitive `TRUE`; **what matters is one single rule published and enforced across all components**.

### 6.1. Boolean Traps in JavaScript and Other Languages

JavaScript example:

~~~javascript
Boolean("false") === true
~~~

Because `"false"` is a **non-empty string**, the expression evaluates to true. Thus the following parse logic is wrong:

~~~javascript
const inStock = Boolean(query.inStock); // Wrong: "false" becomes true
~~~

Parse explicitly per contract:

~~~javascript
function parseBooleanScalar(values) {
  if (values === undefined) return undefined; // absent
  if (!Array.isArray(values) || values.length !== 1) {
    throw new Error("BOOLEAN_MUST_APPEAR_ONCE");
  }
  if (values[0] === "true") return true;
  if (values[0] === "false") return false;
  throw new Error("INVALID_BOOLEAN");
}
~~~

This example assumes `values` is an **array of values preserved intact by the query parser**. If a framework keeps only the first or last value, fix query extraction upstream—you cannot recover lost information afterward.

### 6.2. A Boolean Is a Value, Not a “Name Means Enabled” Switch

Some interfaces use presence-flag conventions where `?debug` means enabled. That convention may suit a specific tool, yet **differs from a scalar boolean parameter with explicit values**.

If an API chooses `?includeArchived=true`, do not also treat `?includeArchived`, `?includeArchived=`, and `?includeArchived=1` as true without documenting it. Every alias adds parsing branches, tests, compatibility surfaces, and risk of gateway inconsistency.

## 7. Omitted, Empty, False, and Null Can Differ

This distinction affects business outcomes, not just technical parsing:

~~~text
GET /v1/products
GET /v1/products?inStock=false
GET /v1/products?inStock=true
GET /v1/products?inStock=
GET /v1/products?inStock
~~~

A contract might specify:

| Situation | Example semantics |
| --- | --- |
| **No `inStock`** | Do not filter by stock: may return both in-stock and out-of-stock |
| **`inStock=true`** | Return only products currently in stock |
| **`inStock=false`** | Return only products out of stock |
| **`inStock=`** | Error due to empty value |
| **`inStock` without `=`** | Error under this contract |

Another contract might specify **absent defaults to true** if the goal is to show only available goods. Both models can be valid, yet defaults must never change silently because they directly alter record counts returned to clients.

### 7.1. Null Does Not Naturally Exist as a Type in Query Strings

In JSON, `null` is a typed value:

~~~json
{
  "inStock": null
}
~~~

In a query string, `?inStock=null` is merely the **string `"null"`**; `?inStock=` is merely an empty string under typical parameter models. HTTP defines no single query form corresponding to JSON null.

If an API needs a tri-state `true`, `false`, `null`, it must **define an explicit grammar** or move filtering to a JSON request body with an appropriate schema. In many cases, it is simpler to let **absent** mean “no filter” and accept only true/false.

### 7.2. Boolean Defaults Must Appear in the Contract

For example, `includeDeleted` defaults to **false** for safety:

~~~text
GET /v1/orders                  -> includeDeleted=false by default
GET /v1/orders?includeDeleted=true  -> request including soft-deleted data
~~~

However, `includeDeleted=true` **does not grant access rights**. The server must still verify whether the caller is authorized to view soft-deleted records.

Do not conflate three concepts: **default value**, **data permissions**, and **filter syntax**. An unauthorized caller must never bypass access control merely by setting true in a query.

## 8. Percent-Encoding Syntax and Delimiters

Characters `?`, `&`, `=`, `,`, `+`, space, and Unicode characters carry different meanings depending on their position in the URI and encoding rules.

### 8.1. Values Containing Ampersands or Equals Signs

To filter by a value `R&D=A`, that value **must not be concatenated verbatim**:

~~~text
# Easily misparsed into multiple pairs
?name=R&D=A
~~~

Encode the value component properly:

~~~text
?name=R%26D%3DA
~~~

A server following `name=value` pair conventions will receive one value `R&D=A`, provided parsing splits pairs **before percent-decoding values**.

To avoid bugs, clients should use a **standard URI builder/query encoder** instead of string concatenation. Receivers must **decode exactly once** and share the same grammar as the gateway.

### 8.2. Plus Signs and Spaces

In `application/x-www-form-urlencoded`, **`+`** represents a space. Yet in general URI syntax, `+` does not automatically mean space everywhere.

For instance, when searching literally for `C++`, the value should be encoded explicitly:

~~~text
?q=C%2B%2B
~~~

If concatenated as `?q=C++`, a form-encoding parser may interpret it as `C  ` and corrupt the filter. For spaces, common conventions are `%20` or `+` in form contexts; APIs should use consistent libraries and test client–server interoperability.

### 8.3. Unicode and Normalization

For example, `Hà Nội` must be encoded into UTF-8 bytes and the necessary bytes percent-encoded in the URI. In addition, two visually identical strings can have **different Unicode normalization forms** (precomposed characters vs. base character + combining marks).

If a filter is an identifier, slug, code, or exact-match string, publish how **normalization, case, and whitespace** are handled. Never alter digitally signed strings or sensitive values before verifying signatures per contract.

### 8.4. Do Not Percent-Decode the Entire Query Before Splitting

A reliable conceptual sequence for handling `name=value` under common conventions:

~~~text
Raw query:
?name=R%26D%3DA&tag=C%2B%2B&tag=Go

1. Identify pairs at the query syntax layer:
   name=R%26D%3DA
   tag=C%2B%2B
   tag=Go

2. Split each pair into name and value.

3. Percent-decode each component per chosen convention:
   name -> "R&D=A"
   tag  -> "C++", "Go"

4. Preserve multiple values per name; validate against schema.
~~~

If `%26` is decoded to `&` before splitting, `R&D=A` may be mistaken for **two parameters**. In implementations, prefer a standards-compliant query parser and avoid repeated encode/decode passes.

## 9. Filter Combination Semantics: OR, AND, and Empty Lists

Representing arrays accurately is not enough for accurate results. Consider:

~~~http
GET /v1/products?status=ACTIVE&status=PENDING&region=NORTH&inStock=true HTTP/1.1
~~~

A contract might define:

- **Multiple values for `status`** → `status IN (ACTIVE, PENDING)`, i.e., **OR** within the same field.
- **Different fields** → combined with **AND**.
- **`inStock=true`** → return only in-stock products.
- **`region=NORTH`** → restrict to accessible region.

Equivalent logic:

~~~text
(status == ACTIVE OR status == PENDING)
AND region == NORTH
AND inStock == true
AND caller_is_authorized_for_product
~~~

**Authorization conditions** are not optional query filters that clients can omit. They are always enforced by the server based on credentials and resources.

### 9.1. Set Filtering vs. All-Elements Condition

With tags:

~~~text
?tag=sale&tag=imported
~~~

two rules can make sense:

- **ANY/OR:** the product has at least one tag in the list.
- **ALL/AND:** the product must have both tags.

You cannot reliably infer this from `&` in the URL; `&` in the query string only separates **parameter pairs**, not logical AND for business filters.

An API can add `tagMatch=ANY|ALL` with schema and validation, or publish one fixed rule.

### 9.2. Unknown Values, Duplicates, and Conflicting Filters

- `status=DELETED` when the enum only allows `ACTIVE`, `PENDING`: return a validation error; do not ignore silently if the contract is strict.
- `status=ACTIVE&status=ACTIVE`: reject or deduplicate per policy.
- `minPrice=500&maxPrice=100`: two valid scalars whose combination **violates a business constraint**.
- `status=ACTIVE&inStock=false`: can be valid and return empty results; contradicting user expectations is not always a request error.

These rules belong to **post-parse validation**, not automatic HTTP rules.

## 10. Server-Side Processing Order and Input Validation

A conceptual pipeline:

~~~text
URI + raw query
    |
    v
Check URI structure, size/pair limits
    |
    v
Parser per published grammar: split pairs, decode at right layer
    |
    v
Multimap: name -> list of strings
    |
    v
Validate parameter names and occurrence counts
    |
    v
Deserialize per OpenAPI: scalar/array/boolean/integer
    |
    v
Validate schema: enum, range, maxItems, uniqueItems...
    |
    v
Validate business relationships: min <= max, filter bounds...
    |
    v
Authenticate & authorize + apply allowed filters
    |
    v
Query data / return response and metadata
~~~

**Note:** authentication may happen early at the gateway or before several parsing steps to reduce load and limit leakage; exact order depends on architecture. Yet the system must guarantee **no data is returned solely because a query was “valid” while bypassing authorization**.

### 10.1. Strict-Policy Parsing Pseudocode

~~~text
rawPairs = parseQueryPreservingDuplicates(request.rawQuery)
          # Preserve (name, value) after convention-compliant encoding handling
          # Do not collapse early into a single-value map.

assert count(rawPairs) <= MAX_QUERY_PAIRS
assert every parameter name belongs to API schema

params = groupValuesByName(rawPairs)

# limit: scalar integer
assert count(params["limit"]) <= 1
limit = parseIntegerStrict(params["limit"][0]) if present else 20
assert 1 <= limit <= 100

# status: repeated array, form + explode=true
statuses = params["status"] if present else []
assert count(statuses) <= 10
assert each status in {"ACTIVE", "PENDING", "BACKORDER"}
assert no duplicate statuses if uniqueItems=true

# inStock: scalar boolean, explicit false differs from absent
assert count(params["inStock"]) <= 1
if absent("inStock"):
    inStockFilter = NONE
else if params["inStock"][0] == "true":
    inStockFilter = TRUE
else if params["inStock"][0] == "false":
    inStockFilter = FALSE
else:
    reject INVALID_BOOLEAN

# Only after validation apply authorization-checked query.
queryProducts(statuses, inStockFilter, limit, callerPermissions)
~~~

In production environments, the parser must be safe against percent-encoding quirks, Unicode, and resource limits. Do not implement this pseudocode as a hand-rolled URI parser when standard platform libraries exist.

### 10.2. Avoid Implicit Type Coercion

Unsafe coercion examples:

- `parseInt("20abc")` in some runtimes returns 20 even though the input is not a pure integer.
- `Boolean("false")` returns true in JavaScript.
- `Number("")` can become 0 even when empty parameters are disallowed.
- Framework accessors like `req.query.status` may return either a string or an array depending on occurrence count.

Validate that the **entire string** matches the intended syntax before converting, and use overflow-safe parsers. `limit=00020`, `limit=+20`, or `limit=20.0` need explicit policies on acceptance or rejection.

## 11. Query Validation Errors: Distinguishing Syntax, Type, and Business Logic

| Input | Detected error | Illustrative status | How to fix |
| --- | --- | --- | --- |
| `?inStock=maybe` | Invalid boolean | 400 or 422 per contract | Use `true` or `false` |
| `?limit=20&limit=50` | Repeated scalar | 400 | Send only one limit |
| `?limit=abc` | Cannot parse integer | 400 or 422 | Send an integer |
| `?limit=5000` | Exceeds limit | 422 or 400 | Lower limit |
| `?status=UNKNOWN` | Not in enum | 422 or 400 | Use a valid enum value |
| `?status=ACTIVE&status=ACTIVE` | Duplicate element when uniqueItems | 422 or 400 | Remove duplicate |
| `?minPrice=500&maxPrice=100` | Invalid business relationship | 422 | Fix range |
| `?unknown=x` | Undeclared parameter if strict API | 400 | Remove parameter |
| Query too long | Exceeds URI/server limit | **414 URI Too Long** when appropriate | Shrink list, switch strategy |
| Too many requests | Rate limit/load, not parse error | **429 Too Many Requests** | Slow down and follow `Retry-After` if present |

HTTP does not force every API to use 400 or 422 for a single validation error type. What matters is **a consistent, published, and tested rule**.

Example response using RFC 9457 Problem Details:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-query",
  "title": "Query parameter không hợp lệ",
  "status": 400,
  "code": "INVALID_QUERY_PARAMETER",
  "invalidParams": [
    {
      "name": "inStock",
      "reason": "Chỉ chấp nhận true hoặc false.",
      "value": "maybe"
    }
  ],
  "requestId": "req-71a"
}
~~~

In real systems, do not echo sensitive raw input. `invalidParams`, `code`, and `requestId` are API-defined extension fields. Clients should handle **stable error codes**, rather than branching on prose messages that may be localized.

## 12. Security: HTTP Parameter Pollution and Parser Discrepancies

**HTTP Parameter Pollution (HPP)** is a class of issues arising when multiple components interpret duplicate query parameters **differently**. Example:

~~~http
GET /v1/invoices?accountId=acct-a&accountId=acct-b HTTP/1.1
Authorization: Bearer <access-token>
~~~

An insecure setup might:

1. Have the gateway check permissions against the **first accountId** (`acct-a`).
2. Have the backend pick the **last accountId** (`acct-b`).
3. Return account B's data even though the gateway only verified A.

This is not an HTTP feature—it is a **bug caused by inconsistent parsing and authorization**.

### 12.1. Essential Defenses

- **Reject duplicates** for scalars, especially sensitive fields such as `accountId`, `tenantId`, `userId`, `limit`, `includeDeleted`.
- Use the same **parse/query schema specification** at both gateway and backend, or pass typed, validated data across the boundary.
- **Enforce per-resource authorization** where the operation executes; do not rely solely on preliminary gateway checks.
- Do not trust `tenantId` or `accountId` in the query as proof of access; derive scope from trusted credentials.
- Cap **parameter counts**, **repetition counts**, **name/value lengths**, **oversized lists**, and reject bad percent-encoding.
- Avoid **double decoding**, especially `%26` and `%3D`, so layers do not see different query structures.
- Use parameterized/bound database queries; never concatenate query strings into SQL or search expressions.
- Do not put tokens, passwords, or private data in URLs; URLs easily leak into logs, browser history, analytics, and proxies.

### 12.2. Query Filters Must Not Determine Permissions

Examples:

~~~text
?includeDeleted=true
?tenantId=tenant-b
?ownerId=user-99
~~~

These are **requests to filter or scope data** per contract, not permissions. The server must constrain results to resources the caller is authorized to view. Never treat submitted query parameters as authorization policy.

### 12.3. Special Delimiters and Parser Confusion

Differences such as `;` vs. `&`, `+` vs. `%20`, case in parameter names, double-encoded characters, `foo[]` naming, or nested query objects can cause gateway and backend disagreement. **Do not accept arbitrary variants merely because some framework happens to support them.**

## 13. Caching, Request Signatures, and URI Canonicalization

Two URIs can express the same business intent without automatically sharing a cache key:

~~~text
/v1/products?status=ACTIVE&status=PENDING
/v1/products?status=PENDING&status=ACTIVE
/v1/products?status=ACTIVE,PENDING
~~~

If `status` is treated as an unordered set, **the business result may be equivalent**, yet different URI strings create **separate cache keys** and varying CDN behavior. If the parameter is an ordered list, swapping order changes the result.

### 13.1. Canonicalization Rules Must Be Published

When an API needs canonical URIs for caching, request signing, or link generation, consider:

- Sorting **parameter names** by a fixed rule.
- For **unordered** lists, normalizing element order if the contract permits.
- For **ordered** lists, preserving order.
- Consistently encoding Unicode, spaces, and reserved characters.
- Specifying whether default parameters are **omitted** or **explicit** in canonical form.
- Defining how duplicate names, duplicate values, and empty elements are handled.

**Never apply canonicalization at one layer without the other layers knowing.** Especially with **HMAC signatures or signed URLs**, the canonical string to sign must be defined identically by signer and verifier. Wrong decode/sort/re-encode logic can break signatures or drop meaningful distinctions.

### 13.2. Caching Can Break Authorization If Context Is Missing

A response affected by credentials, tenant, permissions, language, or content-negotiation headers cannot be treated as a shared cached copy solely because the query string matches.

- Use appropriate `Cache-Control` for private data.
- Consider `Vary` when representations depend on request headers.
- Never rely on “hard-to-guess” query parameters for secrecy.
- Align cache keys with how the origin interprets repeated parameters.

If a gateway/cache interprets `?role=user&role=admin` differently from the backend, **cache poisoning** or data leaks can result. Enforce limits and consistent parsing across every tier.

## 14. Reliability and Performance When Queries Have Long Lists

The URI is part of the request target, passing through browsers, proxies, gateways, and servers, each of which may impose different length limits. A request like:

~~~text
GET /v1/products?ids=101&ids=102&ids=103&...&ids=9999
~~~

can exceed request-line/URI limits, causing 414 responses or proxy rejections before reaching the application.

### 14.1. Set Limits on Element Counts and Sizes

Define:

| Limit | Example policy |
| --- | --- |
| Number of `ids` in one request | Max 100 |
| Length of one ID | Max 64 characters |
| Total query keys | Max 50 |
| Pagination `limit` | 1 to 100 |
| Query component length | Configured cap compatible with proxies/servers |
| Scalar repetitions | Max 1 |
| Filter complexity | Bounded to avoid expensive queries |

These numbers are **design examples**, not HTTP standard limits. Determine them from actual business and infrastructure requirements.

### 14.2. When to Move to a Request Body

If ID lists span thousands of items or filters nest multiple AND/OR groups, design a search endpoint using **POST and a JSON body**:

~~~http
POST /v1/products/search HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "filters": {
    "ids": ["101", "102", "103"],
    "inStock": false
  },
  "page": {
    "limit": 50
  }
}
~~~

This is **an API design option**, not a rule forcing all GETs to change. POST has different HTTP/cache and retry semantics than GET, so the contract must clarify: this search **creates no business resource**, can be run repeatedly, and how caching/retries are supported. Do not convert every GET into POST just to avoid designing query strings.

### 14.3. Pagination and Lists Are Two Different Concepts

`?status=ACTIVE&status=PENDING` selects the **result set**, whereas `?cursor=abc&limit=20` selects **one page** within that set.

Issues to document:

- Is `cursor` an opaque token? Clients should not edit its contents.
- When filters change, does an old cursor remain valid?
- Should repeated `limit` be rejected or have a specific rule?
- Is the default sort order stable across pages?
- How do long queries affect performance and rate limits?

A cleanly parsed URL can still trigger an expensive query. The server must bound load and protect the backend.

## 15. Sample OpenAPI 3.1 Contract for Product Filtering

A concise example showing how serialization is declared:

~~~yaml
openapi: 3.1.0
info:
  title: Product Integration API
  version: 1.0.0
paths:
  /v1/products:
    get:
      summary: Filter product list
      description: >
        Repeat status to select multiple statuses. Statuses combine with OR;
        status and inStock combine with AND. Omitting inStock applies no
        stock filter. Repeated scalars are rejected.
      parameters:
        - name: status
          in: query
          required: false
          style: form
          explode: true
          schema:
            type: array
            minItems: 1
            maxItems: 10
            uniqueItems: true
            items:
              type: string
              enum: [ACTIVE, PENDING, BACKORDER]
        - name: inStock
          in: query
          required: false
          schema:
            type: boolean
          description: >
            Lowercase true or false only; absent means no filter.
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          required: false
          schema:
            type: string
      responses:
        "200":
          description: Filtered product list
        "400":
          description: Invalid query or repeated scalar
        "422":
          description: Filters violate business constraints
        "429":
          description: Query rate limit exceeded
~~~

This is an **abbreviated specification for learning**, omitting response schemas, security schemes, and full errors. In OpenAPI, `schema.type: boolean` describes the logical type; to enforce **only lowercase `true`/`false` strings on the wire** and **reject repeated scalars**, the server still needs corresponding parser/validation logic, especially when frameworks coerce more permissively.

A valid request under this convention:

~~~http
GET /v1/products?status=ACTIVE&status=BACKORDER&inStock=false&limit=20 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "p-105",
      "status": "ACTIVE",
      "inStock": false
    }
  ],
  "nextCursor": null
}
~~~

Clients should not infer that `inStock=false` means “discontinued”: stock availability and selling status are two distinct business attributes.

## 16. Integration Scenario: One URL Interpreted Differently by Two Systems

Suppose System A is a client of Catalog API B. A requests two product statuses and an “out of stock” filter:

~~~text
/v1/products?status=ACTIVE&status=BACKORDER&inStock=false
~~~

### 16.1. Possible Failures

**Failure A — lost repeated value:** a reverse proxy parses the query into a single-valued map, dropping `status=ACTIVE` and leaving only `BACKORDER`.

**Failure B — boolean coerced wrongly:** backend writes `Boolean(query.inStock)`, turning `"false"` into true. The API returns in-stock items instead of out-of-stock ones.

**Failure C — client changes serializer:** a new library version starts sending `status=ACTIVE,BACKORDER` instead of repeated keys; the backend rejects the whole string as an invalid enum.

**Failure D — default changes:** previously omitting `inStock` meant no filter; after an update, the server defaults to `true`, causing older clients to receive fewer products.

### 16.2. Contract Decisions to Fix It

1. `status` is an array with `form + explode=true`, one `status=value` pair per value.
2. `status` is an enum set; elements unique, max 10.
3. `inStock` is a scalar accepting only lowercase `true`/`false`; absent means no filter.
4. `limit` is a scalar integer, default 20, allowed 1–100, error on repetition.
5. Unknown parameters or repeated scalars return 400 with a stable error code.
6. Every tier passes value lists intact to validation/authorization.
7. Responses, caches, and authorization operate on the **validly parsed and accurately interpreted filters**, not a conflicting reading of the query.

### 16.3. Integration Test Matrix

| Request query | Expected outcome |
| --- | --- |
| No query | No status/stock filter; default limit |
| `status=ACTIVE` | One status |
| `status=ACTIVE&status=BACKORDER` | Two statuses ORed |
| `status=ACTIVE,BACKORDER` | Error because published serialization is not used |
| `status=ACTIVE&status=ACTIVE` | Duplicate error if uniqueItems is enforced |
| `inStock=true` | Boolean true |
| `inStock=false` | Boolean false, not true |
| `inStock=` | Error |
| `inStock` | Error |
| `inStock=1` or `inStock=TRUE` | Error under strict policy |
| `inStock=false&inStock=true` | Repeated scalar error |
| `limit=20&limit=50` | Repeated scalar error |
| `limit=101` | Out-of-range error |
| `status=UNKNOWN` | Enum error |
| `q=C%2B%2B` if field `q` exists | Value `C++` after decoding |
| `q=R%26D%3DA` if field `q` exists | Single value `R&D=A`, not split into pairs |
| Unusually many query keys | Blocked by limits without unbounded resource consumption |

**Note:** the two `q` rows only apply if the endpoint actually declares support for parameter `q`; they do not contradict the sample contract's policy of rejecting unknown parameters.

## 17. Misconceptions to Avoid

| Misconception | Accurate understanding |
| --- | --- |
| “`&` means two filters are business-ANDed.” | `&` separates query pairs; filter logic is defined by the API |
| “Two identical keys definitely form an array.” | HTTP/URI does not define duplicate handling; a contract is needed |
| “Taking the last value for a repeated scalar is good enough.” | Can diverge across tiers and cause HPP |
| “`status=A,B` is always the same as `status=A&status=B`.” | These are two different serializations |
| “OpenAPI `type: array` resolves every difference.” | Still need `style`, `explode`, validation, and filter semantics |
| “`false` in a URL is boolean false in every runtime.” | On the wire it is a string; must parse strictly |
| “Omitting a parameter is equivalent to `false`.” | Absent and false can carry different meanings |
| “`?flag` and `?flag=true` are identical.” | Only true if specified by the contract |
| “`?flag=null` is JSON null.” | It is the string `"null"` unless custom rules state otherwise |
| “An empty list element is always an empty array.” | `?ids=` can be a single empty-string value |
| “Percent-encoding eliminates injection risks.” | Still must validate and use parameterized queries |
| “Having `tenantId` in the URI removes the need for authz.” | Permissions rely on credentials and resources, not queries |
| “Two filter-equivalent URLs always share a cache key.” | Caches/keys may distinguish raw URIs and variants |
| “Long queries are a frontend problem; backend need not care.” | Proxies/servers have limits and processing costs |
| “GET with multiple IDs must use a body.” | Queries fit small, well-schematized lists; GET bodies lack universal semantics/interoperability |
| “Changing serializers won't break clients.” | Switching repeated keys to comma-separated can be a breaking change |

## 18. Self-Check Questions

**Question 1.** An API declares `status` as an array with `style: form`, `explode: true`. Which URL is right for two statuses?

**Answer:** `?status=ACTIVE&status=PENDING`, repeating the parameter name. `?status=ACTIVE,PENDING` belongs to `explode: false` and must not be substituted silently.

**Question 2.** The server receives `?includeArchived=false`. Can `Boolean("false")` be used to parse it?

**Answer:** No. In JavaScript, non-empty strings have truthiness true. Exact comparison against `"true"`/`"false"` per contract is required.

**Question 3.** Must omitting `inStock` and sending `inStock=false` behave identically?

**Answer:** No. An API can define absent as “no filter” and false as “out-of-stock only”; defaults must be published.

**Question 4.** A client sends `?accountId=A&accountId=B`, yet the gateway checks A while the backend reads B. What is the issue?

**Answer:** This is a discrepancy in handling repeated parameters, which can cause HTTP Parameter Pollution and authorization bypass. Reject repeated scalars and check permissions against the actual resource.

**Question 5.** Why must `?name=R%26D%3DA` be parsed component by component?

**Answer:** Because `%26` represents `&` inside the **value**. Decoding before splitting pairs can cause it to be misread as a parameter separator.

**Question 6.** A tag array has priority ordering. Can the server sort the values before processing?

**Answer:** It should not. Only normalize order if the contract defines the array as an unordered set; for priority-ordered values, preserve order.

**Question 7.** A filter with 5,000 IDs makes the query huge. Should we keep appending IDs indefinitely?

**Answer:** No. Cap item counts/sizes; consider smaller batches, a POST JSON-body search endpoint, or a contract-defined ID list upload mechanism.

**Question 8.** OpenAPI describes boolean, yet the server still accepts `yes` and `1`. Does that automatically match other clients?

**Answer:** No. Runtime parser coercion does not replace wire conventions; accepted values must be published and tested uniformly.

## 19. Checklist for Designing Safe and Compatible Query Parameters

- [ ] Every parameter has a **name, type, required/default, and absent semantics**.
- [ ] Every scalar has a rule for **repetition**, preferring rejection unless there is a reason to allow it.
- [ ] Every array has an official serialization: **repeated keys**, comma, or another style.
- [ ] For OpenAPI array queries, `style` and `explode` are explicitly declared.
- [ ] Empty values, empty arrays, duplicates, and element ordering are defined.
- [ ] Booleans have an explicit set of accepted strings; `false` is never treated as true.
- [ ] **Absent**, `?flag=`, `?flag`, `?flag=false`, and `?flag=null` are not conflated unintentionally.
- [ ] The parser preserves repeated pairs, decodes at the right layer, and does not rely on framework first/last behavior.
- [ ] `%26`, `%3D`, `%2C`, `%2B`, spaces, and Unicode are tested.
- [ ] AND/OR between filters and permission scopes are documented.
- [ ] Enums, ranges, `maxItems`, `uniqueItems`, and cross-field relationships are validated.
- [ ] 400/422/414 error responses have clear codes and remediation guidance without leaking secrets.
- [ ] Gateway, cache, backend, and client libraries **interpret the exact same query**.
- [ ] URI length, pair count, item count, and query complexity limits are enforced.
- [ ] Parameterized queries and credential/resource-based authorization are used.
- [ ] When signing requests or caching, canonicalization rules are uniformly defined.
- [ ] Changing query serialization or defaults is treated as a **contract change** and tested against old clients.
- [ ] A test matrix covers boolean false, repeated scalars, multi-value arrays, reserved characters, and empty fields.

## 20. Key Takeaways

**Query parameters on a URI are strings interpreted by convention; they do not inherently carry array or boolean types.** Repeating the same name can be a valid array **if the contract specifies it**, whereas scalars should be detected and handled explicitly to avoid disagreement across client, gateway, and server.

For lists, pick a serialization such as `status=A&status=B` or `status=A,B`, and specify **order, duplicates, empty elements, and OR/AND logic**. For booleans, distinguish **`true`**, **`false`**, **absent parameter**, and **empty string**; never rely on string truthiness to parse.

A high-quality integration contract combines **OpenAPI, consistent parsing and validation, load limits, resource-level authorization, programmatic error handling, and boundary testing**. These small details keep request–response reliable and prevent compatibility-breaking bugs as two systems evolve independently.

**Reference documents:** RFC 3986 (*Uniform Resource Identifier: Generic Syntax*); RFC 9110 (*HTTP Semantics*); OpenAPI Specification 3.1 (Parameter Object, `style`, `explode`); RFC 9457 (*Problem Details for HTTP APIs*). Endpoints, extension error codes, and policies in this lesson are learning examples and must be confirmed against actual API contracts.