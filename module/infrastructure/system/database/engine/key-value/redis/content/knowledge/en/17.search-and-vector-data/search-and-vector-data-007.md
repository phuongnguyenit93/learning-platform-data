# Query Language, Dialects, and Escaping Special Characters

## 1. Why Does Query Syntax Matter in Redis Search?

Redis is a key-value data store, yet applications often need more than reading a known key. For example, a retail service might want products whose name contains `redis`, belong to a specific category, fall within a price range, and are ranked by relevance or vector embedding proximity. Such a search is not `GET product:42`; it requires an **index** and a **query language**.

Redis Search provides commands such as `FT.CREATE`, `FT.SEARCH`, `FT.AGGREGATE`, and `FT.EXPLAINCLI` in Search-capable environments. Syntax for **TEXT**, **TAG**, **NUMERIC**, **GEO**, and **VECTOR** uses special characters. A character can be literal user data in one context yet an operator in another:

- `|` denotes **OR** between expressions or tags.
- `-` at the start of an expression can mean **NOT**.
- `@field:` specifies a field to search.
- `[min max]` describes a numeric range.
- `{tag}` describes a TAG filter.
- `"..."` inside the *query language* denotes a phrase.
- `=>[KNN ...]` denotes a vector K-nearest-neighbors query.
- `$name` references a parameter bound via `PARAMS` where supported.

If you concatenate query strings without understanding special characters, the application can **match the wrong documents**, return overly broad results, trigger parser errors, or open **query injection** vulnerabilities. Changing `DIALECT` can also cause the exact same query string to be parsed differently.

### Lesson Objectives

Upon completion, learners will be able to:

1. Create a small index and execute `FT.SEARCH` queries using TEXT/TAG/NUMERIC.
2. Use AND, OR, NOT, grouping `(...)`, phrases `"..."`, and field-scoped filters.
3. Explain why `DIALECT 1` and `DIALECT 2` can interpret an expression differently.
4. Distinguish escaping in the **Redis query parser**, in **redis-cli/shell**, and in **Java Strings**.
5. Write TAG filters containing spaces, hyphens, parentheses, or `|` with accurate semantics.
6. Use `PARAMS` and vector KNN queries with properly formatted byte blobs.
7. Build query builders in Java using allowlists and query complexity controls.

## 2. Prerequisites: Search Is Not Equivalent to Redis Strings

`FT.SEARCH` requires a Search-capable Redis environment and an existing index. Depending on version, Search capabilities may be provided by Redis Stack, a Search module, or an integrated Redis build. A Redis instance supporting only basic String/Hash commands **does not automatically** provide `FT.SEARCH`.

Verify in a permitted lab environment:

~~~redis
PING
COMMAND INFO FT.SEARCH
COMMAND INFO FT.CREATE
~~~

If commands are unsupported, switch to an instance with Search support; never modify production server configs or load modules without authorization. In ACL-enabled environments, inability to inspect metadata/commands may also stem from missing permissions.

### RedisJSON vs. Search

RedisJSON **stores and manipulates JSON documents by path**. Redis Search **indexes and searches across many documents**. Both can be used together, yet `JSON.GET key $.field` does not search across thousands of keys sharing a field; conversely, `FT.SEARCH` searches only fields **defined in the index schema**.

This lesson uses **HASH** primarily in examples to focus on query syntax, then highlights differences when indexing JSON and VECTORs.

## 3. Practice Dataset: A Small Index with TEXT, TAG, and NUMERIC

First create an index in a lab namespace. Commands below require a Search-enabled Redis and use sample keys unowned by any other app:

~~~redis
FT.CREATE idx:lab:catalog ON HASH PREFIX 1 lab:search:product: SCHEMA title TEXT brand TAG category TAG sku TAG price NUMERIC
~~~

Add four HASH documents:

~~~redis
HSET lab:search:product:1 title "Redis Cache Handbook" brand "Acme Labs" category "data tools" sku "A-100" price 120
HSET lab:search:product:2 title "Redis Search Guide" brand "Acme Labs" category "data tools" sku "A-200" price 180
HSET lab:search:product:3 title "Java Performance Guide" brand "Book House" category "books" sku "B-300" price 220
HSET lab:search:product:4 title "Data Engineering Notes" brand "R&D|Lab" category "books" sku "C-400" price 90
~~~

Fields serve distinct roles:

| Field | Index Type | Common Operations |
|---|---|---|
| `title` | TEXT | Word, phrase, prefix matching, relevance scoring |
| `brand` | TAG | Exact brand label filtering, may contain spaces |
| `category` | TAG | Category filtering, values may contain multiple words |
| `sku` | TAG | Exact identifier matching like `A-100` |
| `price` | NUMERIC | Price range conditions, numeric comparisons |

In **HASH**, TAG fields split multiple tags on **commas** by default. Since sample data has no commas inside brand/category/sku values, each field corresponds to one tag. With **JSON**, do not assume commas split tags like HASH; tag splitting depends on schema, `SEPARATOR`, and indexed data type.

Verify:

~~~redis
FT.SEARCH idx:lab:catalog "*" NOCONTENT LIMIT 0 10 DIALECT 2
~~~

A standalone `*` query here matches all indexed documents; it does not require a tokenizer to parse a word. `NOCONTENT` returns only document IDs and total counts instead of full fields, useful for checking indexes. Full-index scans on large indexes can be resource-heavy; stick to lab prefixes and proper `LIMIT`s.

### Do Not Assume Implicit Result Order

Without `SORTBY`, result order is not HASH creation order, key order, or guaranteed stable for pagination. If reproducible pagination is required, define an explicit sorting strategy, especially under concurrent updates.

## 4. Basic FT.SEARCH Syntax

General form:

~~~text
FT.SEARCH index query [options...] [DIALECT n]
~~~

Examples:

~~~redis
FT.SEARCH idx:lab:catalog "redis" DIALECT 2

FT.SEARCH idx:lab:catalog "@title:redis" DIALECT 2

FT.SEARCH idx:lab:catalog "@price:[100 200]" DIALECT 2
~~~

- `index` is the **Search index name**, not a product key.
- `query` is a **query string argument** with its own parser grammar.
- `DIALECT 2` specifies how the parser interprets expressions for this call.
- Options following query like `RETURN`, `SORTBY`, `LIMIT`, and `PARAMS` control output shape, ordering, or parameter binding.

When typing in `redis-cli`:

~~~redis
FT.SEARCH idx:lab:catalog "@title:(redis cache)" RETURN 2 title price LIMIT 0 10 DIALECT 2
~~~

The entire `@title:(redis cache)` expression must be passed as **a single argument**. Outer double quotes belong to CLI argument quoting, while inner parentheses belong to Search syntax.

## 5. TEXT: Tokens, AND, OR, and Phrases

`TEXT` fields are typically split into words (*tokens*) during indexing. Searching:

~~~redis
FT.SEARCH idx:lab:catalog "redis" DIALECT 2
~~~

finds documents containing token `redis` in applicable indexed TEXT fields. This is **not** an arbitrary substring search across raw bytes in a HASH.

### Implicit AND Between Words

~~~redis
FT.SEARCH idx:lab:catalog "redis cache" DIALECT 2
~~~

Two space-separated tokens normally express **AND**. Documents must match both tokens within the applicable field scope. This does **not** require the two words to appear adjacent or in that exact order.

### OR with the | Symbol

~~~redis
FT.SEARCH idx:lab:catalog "redis|java" DIALECT 2
~~~

Returns documents matching token `redis` **or** `java`. When combining AND/OR operators, add parentheses to make intent unambiguous:

~~~redis
FT.SEARCH idx:lab:catalog "(redis|java) guide" DIALECT 2
~~~

### NOT with Leading -

~~~redis
FT.SEARCH idx:lab:catalog "redis -handbook" DIALECT 2
~~~

Matches `redis` while excluding documents containing token `handbook` in the corresponding scope. A leading `-` on an expression acts as a **negation** operator, and should not be assumed to represent a literal product-name hyphen by default.

### Exact Phrases

In Search syntax, double quotes **inside the query content** denote a phrase:

~~~text
@title:"Redis Cache"
~~~

When passed via CLI inside a double-quoted argument, escape the **inner** quotes:

~~~redis
FT.SEARCH idx:lab:catalog "@title:\"Redis Cache\"" DIALECT 2
~~~

This matches documents containing those tokens in consecutive phrase order. "Exact phrase" in full-text search still obeys tokenizer, stemming, stopword, and index rules; it is **not** necessarily byte-for-byte equality like TAG or Redis Strings.

## 6. @field: Scoping and DIALECT Pitfalls

`@title:redis` searches for the token only in the TEXT field aliased `title`. To require two tokens **both inside title**, write:

~~~redis
FT.SEARCH idx:lab:catalog "@title:(redis cache)" DIALECT 2
~~~

Crucial detail: under **DIALECT 2**, the expression:

~~~text
@title:redis cache
~~~

is interpreted roughly as:

~~~text
(@title:redis) cache
~~~

That is, `redis` is restricted to title, while `cache` searches across all default TEXT fields. It does **not** mean both tokens are scoped to title.

In **DIALECT 1**, field scoping before multiple words behaved differently; thus switching dialects can change results even when the query string is unchanged.

**Best practice:** whenever multiple words/conditions must belong to one field, always **group explicitly with `@field:(...)`** instead of relying on the parser to guess scoping for trailing words.

## 7. Parentheses and Operator Precedence: Never Guess

Compare these intents:

~~~text
(redis|java) guide
    => (redis OR java) AND guide

redis (cache|search)
    => redis AND (cache OR search)

-(redis|java) guide
    => NOT (redis OR java), AND requires guide
~~~

This is especially important with `-`, `~`, `|`, and phrases. Another historical dialect difference:

~~~text
-hello world
~~~

In **DIALECT 2**, `-` applies only to `hello`, ANDed with `world`. In **DIALECT 1**, negation scope differed and could negate a broader phrase. To negate both words as a group in DIALECT 2, write explicitly:

~~~text
-(hello world)
~~~

To exclude each word individually:

~~~text
-hello -world
~~~

**Never use ambiguous syntax in queries involving access permissions, tenant filters, or data policies.** Always parenthesize explicitly and inspect parse plans with `FT.EXPLAINCLI`.

## 8. TAG Filters: Label Matching, Not TEXT Tokens

`TAG` fields serve categorical conditions such as `status`, `brand`, `category`, `tenantId`, or `sku`. Syntax:

~~~text
@field:{tag}
@field:{tag1 | tag2}
~~~

Examples:

~~~redis
FT.SEARCH idx:lab:catalog "@brand:{Acme Labs}" DIALECT 2

FT.SEARCH idx:lab:catalog "@category:{books}" DIALECT 2

FT.SEARCH idx:lab:catalog "@category:{books | data tools}" DIALECT 2
~~~

Under DIALECT 2 and compatible Redis Search builds, spaces **inside multi-word TAG values** can appear without escaping every space. Older dialects or pre-support Search builds might require `\ ` (backslash-space); never reuse one escaping rule blindly across every version.

### OR Inside One TAG Clause, AND Across Repeated Clauses

~~~text
@category:{books | data tools}
    => category is books OR data tools

@tag:{java} @tag:{redis}
    => document must contain both tag java AND tag redis
~~~

To match documents having **all tags**, you need multiple separate `@tag:{...}` clauses. A single clause with `|` matches **any tag** in the list, not all of them.

### Choosing the Right Field Type

`@title:redis` is a TEXT query; `@brand:{Acme Labs}` is a TAG query. A schema field declared TAG does not automatically act as TEXT for single-token searches, and vice versa. If both full-text search and exact filtering are needed, define corresponding aliases/index fields in the schema.

## 9. NUMERIC: Closed Bounds, Open Bounds, and Infinity

`price` is indexed as `NUMERIC`. Classic syntax:

~~~text
@price:[min max]
~~~

Both bounds are **inclusive** by default:

~~~redis
FT.SEARCH idx:lab:catalog "@price:[100 200]" DIALECT 2
~~~

With the lab dataset, this includes products priced 120 and 180. To exclude 100:

~~~redis
FT.SEARCH idx:lab:catalog "@price:[(100 200]" DIALECT 2
~~~

Placing `(` **before the min value** makes the min bound **exclusive**. To exclude max:

~~~redis
FT.SEARCH idx:lab:catalog "@price:[100 (200]" DIALECT 2
~~~

Additional examples:

| Condition | Expression |
|---|---|
| `price = 120` | `@price:[120 120]` |
| `price >= 120` | `@price:[120 +inf]` |
| `price > 120` | `@price:[(120 +inf]` |
| `price < 200` | `@price:[-inf (200]` |
| `100 <= price < 200` | `@price:[100 (200]` |

### Newer Comparison Syntax in Some Search Releases

Some Redis Search versions support shorthand forms like `@price>=120`, `@price<200`, or `@price==120`. Do not assume they work across every deployment: shorthand comparisons depend on **Search version and dialect**. For portable lessons, `@price:[min max]` explicitly states range logic.

**Never apply TAG escaping rules to numbers.** The `-` in `-inf` or negative numbers inside numeric slots has a different meaning from leading negation operators in Search expressions.

## 10. GEO: Coordinates and Units Are Part of Syntax

When an index has a `GEO` field, circular radius filters typically use:

~~~text
@location:[longitude latitude radius unit]
~~~

Illustrative example (runs only if schema declares `location GEO`):

~~~redis
FT.SEARCH idx:geo:stores "@location:[106.7 10.8 5 km]" DIALECT 2
~~~

Keep track of **longitude then latitude** order, radius, and unit such as `m` or `km`. Never take a "lat,lon" URL parameter and drop it straight into a query without checking coordinate order. If coordinates/units arrive from an API, validate types and ranges before constructing the query.

Redis Search GEO queries the created index, not `GEOSEARCH` on a standalone Redis Geospatial key. Both APIs have separate data models, syntax, and limits.

## 11. Why Aren't Special Characters in Queries Treated as Literal Data?

Consider an SKU value:

~~~text
A-100
~~~

A user wants to find this exact SKU, yet `-` in Search syntax can act as an operator. Concatenating directly:

~~~text
@sku:{A-100}
~~~

may cause the TAG parser to require escaping certain punctuation. Likewise, a tag value `R&D|Lab` contains `|`, yet `|` is the OR operator inside TAG clauses.

You must distinguish three layers:

1. **Desired business value**: `A-100` or `R&D|Lab`.
2. **Query string read by the parser**: contains backslashes marking literal characters.
3. **String typed in redis-cli or Java**: may need another escaping layer just to deliver `\` intact to the parser.

Failing to separate these three layers causes most bugs where "the query runs yet returns the wrong items" or "I escaped it yet it still breaks."

## 12. Escaping in TAG: Characters Requiring Attention

Inside TAG clauses, many punctuation characters affect the parser. Per Redis Search syntax, characters commonly needing escaping when matching literally include:

| Data Character | Why It Matters | Form Delivered to Search Parser |
|---|---|---|
| `|` | OR operator between TAGs | `\|` |
| `{` and `}` | TAG clause delimiters | `\{` and `\}` |
| `\` | Escape character | `\\` |
| `$` | Parameter sigil where supported | `\$` |
| `-` | Operator/syntax character | `\-` |
| `'` | Punctuation that may need escaping in TAG | `\'` |
| `(` and `)` | Expression grouping | `\(` and `\)` |
| `[` and `]` | Used in other syntax constructs | `\[` and `\]` |

This is an **illustrative list of key characters**, not an exhaustive specification for every dialect/version. Exact rules depend on **field type, query grammar, and client**. For free-form inputs, prefer a thoroughly tested TAG escape function or restrict values to simple schema-safe character sets.

### Example: Matching an SKU with a Hyphen

String the Redis query parser **must receive**:

~~~text
@sku:{A\-100}
~~~

When typing in `redis-cli` with **double quotes wrapping the query**:

~~~redis
FT.SEARCH idx:lab:catalog "@sku:{A\\-100}" DIALECT 2
~~~

Here `\\` in the CLI input transmits **one** literal `\` character to the query parser. The parser then reads `\-` as a literal hyphen in the tag rather than syntax.

### Example: Matching a TAG Containing |

The `brand` value is `R&D|Lab`:

~~~redis
FT.SEARCH idx:lab:catalog "@brand:{R&D\\|Lab}" DIALECT 2
~~~

Omitting the escape and writing `@brand:{R&D|Lab}` causes the parser to read **two ORed TAG options**, rather than one brand name containing a pipe character.

### Example: TAG with Spaces

~~~redis
FT.SEARCH idx:lab:catalog "@brand:{Acme Labs}" DIALECT 2
~~~

Under DIALECT 2 on compatible Search builds, **escaping spaces** between `Acme` and `Labs` is not mandatory. This differs from older versions where `Acme\ Labs` appeared in historical docs.

## 13. Escaping and Tokenization Differ Between TEXT and TAG

Redis Search TEXT uses **tokenization**: many punctuation characters split words, while underscores may remain inside a token. For example:

~~~text
foo-bar.baz
~~~

in TEXT is usually split into tokens resembling:

~~~text
foo, bar, baz
~~~

Thus a query:

~~~redis
FT.SEARCH idx:lab:catalog "@title:redis" DIALECT 2
~~~

searches TEXT tokens, rather than performing a byte comparison against the entire `title` value.

### Escaping Delimiters Can Affect Tokens

If a delimiter must truly be treated as part of a search token, TEXT escaping can use `\`. However, **query-time escaping cannot retroactively alter how documents were tokenized at index time**. If the source document was indexed into separate tokens, query-time escaping cannot match a literal combined token absent from the index.

For SKUs, emails, identifiers, or brand names needing **exact match**, store an additional **TAG** field rather than trying to force TEXT to emulate whole-string matching.

### Unicode and Vietnamese

Redis Search processes UTF-8 strings, yet tokenization, stopwords, stemming, tone variations, and language rules can affect Vietnamese results. Never assume `"điện thoại"` tokenizes identically across all configurations. Recommended steps:

- Ensure both data and queries use UTF-8.
- Test accented, unaccented, mixed-case, and combining characters.
- Decide when exact tags are needed vs. full-text search.
- Consider an application-level normalizer for unaccented search without overwriting original display text.

## 14. Three Escaping Layers: Query Language, redis-cli, and Java String

Suppose the user enters:

~~~text
A-100
~~~

We want the Redis Search parser to receive:

~~~text
@sku:{A\-100}
~~~

Yet across environments:

| Layer | Example | Explanation |
|---|---|---|
| Business value | `A-100` | Value to match |
| String read by Redis query parser | `@sku:{A\-100}` | Uses backslash to keep `-` literal |
| Command typed in redis-cli with double quotes | `"@sku:{A\\-100}"` | CLI reads `\\` and passes `\` to Redis |
| Java source literal | `"@sku:{A\\-100}"` | Java compiler turns `\\` into `\` at runtime |
| Java runtime String | `@sku:{A\-100}` | Actual query bytes sent to Redis |

Note: the *Java source literal* and *CLI string* look similar here, but are processed by two distinct parser layers. Passing Java outputs through a shell script, JSON HTTP body, or an auto-escaping library can introduce **yet another escaping layer**.

### Double-Escaping Bugs

If a TAG escaper already turned `A-100` into `A\-100`, never call that escaper a second time to send `A\\-100` in the **runtime query**. That can be interpreted as a literal backslash followed by a hyphen still acting as syntax.

Keep internal APIs explicit:

~~~text
rawTagValue -> escapeTagOnce(rawTagValue) -> buildQuery -> execute
~~~

Never reuse a single `query` variable to mean both "raw user input" and "already-escaped query."

## 15. Never Confuse Shell Quoting Rules with Redis Rules

In interactive Redis CLI, quotes group **the whole query** into a single argument:

~~~redis
FT.SEARCH idx:lab:catalog "@title:(redis cache)" DIALECT 2
~~~

Inside Search syntax, `"redis cache"` **inside the query** describes a phrase:

~~~redis
FT.SEARCH idx:lab:catalog "@title:\"Redis Cache\"" DIALECT 2
~~~

These two commands have different search semantics:

- `@title:(redis cache)`: tokens `redis` and `cache` both appear in title, not necessarily adjacent.
- `@title:"Redis Cache"`: consecutive phrase per full-text rules.

When using bash, PowerShell, URLs, or HTTP JSON, writing literals to transmit the exact query also depends on the **external environment's** parser. Never copy syntax blindly from one shell to another expecting Redis to receive identical bytes.

**Reliable check:** log or inspect the runtime query (after redacting sensitive fields); verify the actual bytes sent to Redis via tests rather than eyeballing source literals.

## 16. Prefix, Wildcard, and Fuzzy Search Have Special Characters

Redis Search supports flexible TEXT constructs:

~~~redis
FT.SEARCH idx:lab:catalog "@title:redi*" DIALECT 2
~~~

A trailing `*` performs **prefix matching** per Search config/semantics. Not every wildcard behaves like SQL `LIKE '%x%'`, and wildcard queries grow costlier as the token dictionary expands.

In versions supporting wildcard patterns, syntax looks like:

~~~text
w'foo*bar?'
~~~

This pattern sits inside the query and is typically enclosed in double quotes per Search docs. Illustrative form:

~~~text
"w'foo*bar?'"
~~~

It matches **token patterns**, not arbitrary regex across raw documents.

### Fuzzy

Fuzzy matching uses `%` pairs:

~~~redis
FT.SEARCH idx:lab:catalog "%rediss%" DIALECT 2
~~~

This matches near-spelling tokens by edit distance depending on version support; it does **not** guarantee returning the exact product users intended. Prefix, wildcard, fuzzy, pure-negative, and full-index queries can consume high CPU. Bound term lengths, OR branch counts, `LIMIT`, timeouts, and access permissions.

## 17. Dialect Is Parser Semantics Version, Not Redis Server Version

`DIALECT` chooses parsing rules when executing a search command. Example:

~~~redis
FT.SEARCH idx:lab:catalog "@title:(redis cache)" DIALECT 2
~~~

Distinguish two version layers:

1. **Redis/Search version**: determines supported commands and features.
2. **Query dialect**: determines how the parser interprets a query and certain response shapes.

They are not identical. One server can support multiple dialects for backward compatibility. Omitting `DIALECT` falls back to the deployment's configured **default dialect**, so the same query across two environments can behave differently.

### Best Practices for Applications

- Select a target dialect matching your features and running server version.
- Pass `DIALECT n` **explicitly in important queries**.
- Never change a system-wide default dialect without auditing other applications.
- When upgrading Redis/Search, run query test suites covering TEXT, TAG, NUMERIC, multi-value JSON, and VECTOR cases.

## 18. DIALECT 1 vs. DIALECT 2: Three Error-Prone Differences

**DIALECT 1** is the historical dialect kept for compatibility. **DIALECT 2** clarified several grammar points and is commonly required for vector search.

| Query | Notable DIALECT 1 Behavior | DIALECT 2 Behavior |
|---|---|---|
| `@name:James Brown` | Field scoping could extend across multiple words | Only `James` binds to `name`; `Brown` searches default TEXT fields |
| `-hello world` | Negation could apply across a broader phrase group | Negates only `hello`, ANDed with `world` |
| `hello world \| "goodbye" moon` | Different OR grouping rules | Interpreted as two major branches `hello world` OR `"goodbye" moon` |

To avoid ambiguity proactively:

~~~text
@name:(James Brown)
-(hello world)
(hello world) | ("goodbye" moon)
~~~

**Do not assume every query differs between DIALECT 1 and DIALECT 2**; many simple queries behave identically. Yet queries relying on operator precedence or field scoping must be tested before switching dialects.

### DIALECT 2 and Spaces in TAGs

On compatible Redis Search versions, `DIALECT 2` permits:

~~~redis
FT.SEARCH idx:lab:catalog "@brand:{Acme Labs}" DIALECT 2
~~~

without requiring spaces to be escaped per older rules. Even so, syntax characters like `|`, `{`, `}`, and `\` still require attention when appearing literally inside tags.

## 19. DIALECT 3, DIALECT 4, and Version Compatibility

Later dialects introduced notable changes:

- **DIALECT 3**: associated with returning multi-value JSONPath attributes as a **JSON array of multiple values**, rather than a single representative scalar. This directly affects how Java maps `FT.SEARCH` responses.
- **DIALECT 4**: introduced **sorting/query** optimizations on supporting Search releases.

Recent Redis Open Source 8 documentation notes **DIALECT 1, 3, and 4 as deprecated**, though some remain for compatibility, and **DIALECT 1 may still be the default**. Do not interpret "deprecated" as "removed from every instance"; verify your deployed product/version and compatibility plan.

Never automatically "bump every query to DIALECT 4 for speed" or "use DIALECT 3 just because 3 > 2." Dialect is a **contract for parsing and certain response shapes**, not a speed slider.

### Multi-Value JSON Return Difference Example

Suppose a JSON index:

~~~redis
FT.CREATE idx:lab:json-tags ON JSON PREFIX 1 lab:search:article: SCHEMA $.authors[*] AS author TAG

JSON.SET lab:search:article:1 $ '{"authors":["An","Binh"],"title":"Redis"}'
~~~

When querying `RETURN 1 author`, the returned value format on multi-value-capable versions can differ between legacy dialects and `DIALECT 3`; in dialects returning all matches, the field may be a JSON string representing **an array of values**, not a single author String. Write response-shape tests before upgrading dialects or Java mappers.

## 20. FT.EXPLAINCLI: Inspecting How Redis Interprets a Query

When results defy expectations, stop guessing by eye. Inspect the parsed query plan:

~~~redis
FT.EXPLAINCLI idx:lab:catalog "@title:redis cache" DIALECT 2

FT.EXPLAINCLI idx:lab:catalog "@title:(redis cache)" DIALECT 2
~~~

The two outputs show **different field scopes**. You can test the same query across dialects where supported:

~~~redis
FT.EXPLAINCLI idx:lab:catalog "-redis cache" DIALECT 1
FT.EXPLAINCLI idx:lab:catalog "-redis cache" DIALECT 2
~~~

`FT.EXPLAINCLI` reveals the parser's generated expression tree, yet it **does not guarantee fast execution** and does not prove the query satisfies application security rules. Combine it with known-answer test datasets, `FT.SEARCH`, and performance measurements.

Other diagnostic tools:

~~~redis
FT.INFO idx:lab:catalog
FT.SEARCH idx:lab:catalog "@price:[100 200]" NOCONTENT LIMIT 0 10 DIALECT 2
~~~

`FT.INFO` inspects index metadata and indexing status; exact fields vary across Search versions. Never scan the whole keyspace with `KEYS *` to debug a Search index.

## 21. PARAMS: Passing Values Instead of Interpolating Into Query Strings

`FT.SEARCH` supports parameterized queries via:

~~~text
FT.SEARCH index query PARAMS nargs name value [name value ...] DIALECT 2
~~~

Where:

- The query contains references like `$min`, `$max`, or `$BLOB`.
- `nargs` is the **total number of following arguments** in PARAMS, not the pair count. One name/value pair uses `2`, two pairs use `4`.
- Parameters must appear in **syntax-supported positions**; they cannot arbitrarily replace field names like `@price`.
- `PARAMS` requires a supporting Search version/dialect, commonly `DIALECT 2` or higher.

Price range example:

~~~redis
FT.SEARCH idx:lab:catalog "@price:[$min $max]" PARAMS 4 min 100 max 200 DIALECT 2
~~~

Redis receives `min=100` and `max=200` as parameter values. When Java builds requests, prefer typed binding and validation over interpolating user text everywhere in the query.

### Is PARAMS an Unconditionally Safe "SQL Prepared Statement"?

Do not equate Search `PARAMS` with every property of SQL prepared statements. It **cannot parameterize field/index names, syntax keywords, or arbitrary conditions**, and does not enforce safety/escaping across all contexts. Query builders must still:

1. Select field names from a server-controlled **allowlist**.
2. Validate value types, numeric ranges, sizes, and units.
3. Escape characters per context when interpolating text or TAGs.
4. Cap clause counts, query lengths, returned results, and timeouts.
5. Prevent user input from injecting structural constructs like `*`, `-`, `|`, or `KNN` unless explicitly permitted by the API.

Where parameter binding is supported, use it; elsewhere build strings safely with **tested** escaping helpers.

## 22. Query Injection: One Input String Can Alter Query Logic

Suppose an API filters by category using unsafe concatenation:

~~~text
query = "@category:{" + userInput + "}"
~~~

If input is:

~~~text
books | data tools
~~~

the resulting string:

~~~text
@category:{books | data tools}
~~~

becomes an **OR between two tags**, no longer matching **one** tag containing a pipe character. That may be intended when users pick multiple categories, yet it is a bug if the API contract only allows matching one literal tag.

Worse, interpolating input into other syntactic positions lets callers alter OR/NOT boundaries or inject wildcards to **expand result sets** unexpectedly.

### Defense in Depth

- **Never** let clients choose arbitrary index or field names.
- Use a typed query builder accepting `categoryTag`, `priceMin`, `priceMax`, `pageSize`, `vectorK`.
- Escape literal tags and quote text per context rather than naive `replace("'", "...")` calls.
- Enforce server-determined **tenant and permission filters**, never trusting client-supplied tenant flags.
- Remember an index may hold multi-tenant data; one buggy query can leak unauthorized records.
- Apply Redis ACLs, scoped key/index patterns, and least privilege.
- Enforce quotas/rate limits and complexity bounds on user queries.

**Escaping is only a syntax-control layer, not authorization.** A syntactically valid Search command is not automatically permitted to return every document in the index.

## 23. Java Query Builder: Fixed Fields and Escaping TAG Once

The example below only constructs **query strings**, without a Redis client dependency. The Java class illustrates separating business inputs from Search syntax; pair with `DIALECT 2` on execution.

~~~java
import java.util.Set;

public final class SafeSearchQuery {
    private static final int MAX_TAG_CHARS = 128;
    private static final Set<Character> TAG_META = Set.of(
        '\\', '$', '{', '}', '|', '-', '\'', '"',
        '(', ')', '[', ']'
    );

    private SafeSearchQuery() {}

    // Illustrative for common punctuation in TAG literals.
    // Production needs testing with specific dialect/version, schema, and Unicode.
    public static String escapeTag(String raw) {
        if (raw == null || raw.isBlank() || raw.length() > MAX_TAG_CHARS) {
            throw new IllegalArgumentException("Invalid tag length");
        }
        StringBuilder out = new StringBuilder(raw.length() + 16);
        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            if (Character.isISOControl(c)) {
                throw new IllegalArgumentException("Control characters not allowed");
            }
            if (c == ',') {
                // Lab ON HASH TAG index splits on comma by default.
                throw new IllegalArgumentException("Comma not allowed by this schema");
            }
            if (TAG_META.contains(c)) {
                out.append('\\');
            }
            out.append(c);
        }
        return out.toString();
    }

    public static String byBrandAndPrice(
            String brand, long minPrice, long maxPrice) {
        if (minPrice < 0 || maxPrice < minPrice || maxPrice > 1_000_000) {
            throw new IllegalArgumentException("Invalid price bounds");
        }

        // Field names are server-defined, never passed by users.
        return "@brand:{" + escapeTag(brand) + "} " +
               "@price:[" + minPrice + " " + maxPrice + "]";
    }

    public static void main(String[] args) {
        System.out.println(byBrandAndPrice("Acme Labs", 100, 200));
        System.out.println(byBrandAndPrice("R&D|Lab", 50, 150));
        System.out.println(byBrandAndPrice("A-100", 0, 200));
    }
}
~~~

Strings printed at **runtime** (no Java source escaping layer remaining):

~~~text
@brand:{Acme Labs} @price:[100 200]
@brand:{R&D\|Lab} @price:[50 150]
@brand:{A\-100} @price:[0 200]
~~~

Note the last line merely demonstrates escaping `A-100` using the `brand` field; when actually querying SKUs, use the server-chosen `@sku` field. **Never take an arbitrary field name from a request** to insert into `@" + userField + ":...`.

### Do Not Confuse Java Source with CLI

In Java source, `'\\'` is a single backslash character literal. `out.append('\\')` appends **one** backslash into the runtime query. If copying this runtime query into a double-quoted `redis-cli` command, the CLI may require **two backslashes** to pass one backslash through another parsing layer.

The helper above is a **guarded technical example**, not a universal escaper covering every feature (TEXT, TAG, vectors, JSONPath, wildcards, and all versions). TEXT queries need dedicated builders/validation; vectors are **byte blobs**, never text passed through `escapeTag`.

## 24. Inputs That Must Never Become Field Names or Expressions

Compare:

~~~text
Structured data inputs:
    brand = "Acme Labs"
    minPrice = 100
    maxPrice = 200

Inputs that must never be accepted freely:
    fieldName = "@whatever"
    operator = "|"
    rawClause = "(-@tenant:{...})"
    dialect = 1 / 2 / 3 / 4
    indexName = "idx:any"
~~~

Endpoint design:

~~~text
GET /products?brand=Acme%20Labs&minPrice=100&maxPrice=200
~~~

Application safely builds the query:

~~~text
@brand:{Acme Labs} @price:[100 200]
~~~

Never build:

~~~text
FT.SEARCH idx:<request.index> "<request.rawQuery>"
~~~

unless specifically building an **authorized administrator query tool** with strict resource caps, auditing, and isolation.

### Tenant Filtering Rule

If an index is shared across tenants, a filter such as:

~~~text
@tenantId:{42}
~~~

must be injected by the server from the authenticated identity. Parenthesize conditions so every OR branch remains **tenant-scoped**. Example:

~~~text
@tenantId:{42} (@title:redis | @title:java)
~~~

Never assemble it wrongly as:

~~~text
(@tenantId:{42} @title:redis) | @title:java
~~~

because the `@title:java` branch escapes the tenant filter when evaluated as an independent branch.

## 25. Vector KNN: Syntax with Special Parser Constructs

For indexes containing a **VECTOR** field, Redis Search supports K-nearest-neighbors (KNN) queries. Typical structure:

~~~text
<filter_query>=>[KNN <k> @<vector_field> $<blob_param> AS <distance_alias>]
~~~

Illustrative example (requires vector index and actual byte blob):

~~~text
FT.SEARCH idx:lab:vectors
  "(*)=>[KNN 5 @embedding $BLOB AS vector_distance]"
  PARAMS 2 BLOB <BINARY_VECTOR_BYTES>
  SORTBY vector_distance ASC
  RETURN 2 title vector_distance
  DIALECT 2
~~~

**This is a syntax template**, not a command you can copy verbatim and run: `<BINARY_VECTOR_BYTES>` must be replaced with **raw bytes** matching the vector field via a binary-capable client. Wrapped lines aid readability; when sent to Redis, the query string is **one argument**.

Meaning:

- `(*)`: no pre-filter restricting documents.
- `=>[...]`: applies vector search after the filter expression.
- `KNN 5`: finds up to five nearest neighbors per configuration.
- `@embedding`: vector field declared in the index schema.
- `$BLOB`: parameter placeholder for vector data passed via `PARAMS`.
- `AS vector_distance`: names the distance field to return and sort by.
- `SORTBY vector_distance ASC`: nearest first by indexed **distance** metric.
- `DIALECT 2`: common minimum requirement for vector search syntax.

Do not change `ASC` to `DESC` when wanting closest vectors under distance metrics, because **smaller distance means closer** for distance-based metrics.

## 26. A VECTOR Index Requires Exact TYPE, DIM, and Metric

Example schema for a 4-dimensional FLOAT32 vector stored in HASH (create only on a server supporting Search VECTOR):

~~~redis
FT.CREATE idx:lab:vectors ON HASH PREFIX 1 lab:vector:doc: SCHEMA title TEXT category TAG embedding VECTOR FLAT 6 TYPE FLOAT32 DIM 4 DISTANCE_METRIC COSINE
~~~

`FLAT` is an exact vector index type; `HNSW` is another vector index type commonly used for approximate search with its own parameters. The `6` in `VECTOR FLAT 6` is the **count of configuration argument tokens** across the three pairs `TYPE value`, `DIM value`, `DISTANCE_METRIC value`; it is **not** vector dimensionality.

If the schema requires:

~~~text
TYPE FLOAT32
DIM 4
~~~

then a query vector requires 4 32-bit floats—i.e., **16 bytes** in proper blob format, not a text string:

~~~text
"0.1,0.2,0.3,0.4"
~~~

### Java Producing Binary FLOAT32 Vectors

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class VectorBlob {
    public static byte[] float32(float[] vector, int expectedDim) {
        if (vector == null || vector.length != expectedDim) {
            throw new IllegalArgumentException("Dimension mismatch");
        }

        ByteBuffer buffer = ByteBuffer.allocate(vector.length * Float.BYTES)
            .order(ByteOrder.LITTLE_ENDIAN);
        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("Non-finite vector value");
            }
            buffer.putFloat(value);
        }
        return buffer.array();
    }
}
~~~

The Redis client must pass `byte[]` **intact** as the `BLOB` parameter. Never convert the byte array to a UTF-8 String via `new String(bytes)` or put base64 into the query if the server expects raw vector bytes. With COSINE metric, also follow embedding/normalization rules defined by your model and application policy.

## 27. Hybrid Search: Pre-Filtering TEXT/TAG/NUMERIC Before KNN

Vector queries commonly need contextual filters:

~~~text
(@category:{books} @price:[0 250])
   =>[KNN 5 @embedding $BLOB AS vector_distance]
~~~

Sample command:

~~~text
FT.SEARCH idx:lab:vectors
  "(@category:{books})=>[KNN 5 @embedding $BLOB AS vector_distance]"
  PARAMS 2 BLOB <BINARY_VECTOR_BYTES>
  SORTBY vector_distance ASC
  DIALECT 2
~~~

Use only fields **present in that vector index**. If the index declared `category TAG`, the category filter follows TAG syntax. If tenant filtering is required, apply the tenant predicate **before** KNN and inspect the entire parenthesized expression so no arbitrary OR branch bypasses tenancy.

### Things to Control

1. `k` is a positive integer **capped** by API quota; never let callers submit `KNN 1000000` arbitrarily.
2. Blob byte length must match `DIM × byteWidth(TYPE)` with exact byte type.
3. Use the **same embedding model/space** for indexed data and queries.
4. Metric dictates distance interpretation; never compare scores across different indexes/models unconditionally.
5. With approximate algorithms, results trade off latency vs. recall per index/search settings.
6. An overly narrow pre-filter can yield fewer than `k` results even when the total index holds many vectors.

Never pass `BLOB` through `escapeTag`: it is **binary data**, not a TAG literal.

## 28. Vector PARAMS Does Not Make BLOB Text

Query clause:

~~~text
... @embedding $BLOB ...
~~~

and parameter section:

~~~text
PARAMS 2 BLOB <raw bytes>
~~~

allow Redis to receive parameter names and vector payloads. In a Java client:

~~~text
queryString = "(*)=>[KNN 5 @embedding $BLOB AS dist]"
params["BLOB"] = properly encoded vector byte[]
dialect = 2
~~~

Cannot be replaced with:

~~~text
params["BLOB"] = "[0.1, 0.2, 0.3, 0.4]"
~~~

unless the library performs a **verified serialization step** into the binary format expected by the server. This is a common error when developers see embeddings as JSON arrays in Python/Java and assume Redis vector fields accept raw JSON strings as BLOBs.

## 29. RETURN, LIMIT, SORTBY, and Dialect Shape the Response

A query includes not just search predicates, but also result shaping:

~~~redis
FT.SEARCH idx:lab:catalog "@price:[100 200]" RETURN 3 title brand price SORTBY price ASC LIMIT 0 10 DIALECT 2
~~~

- `RETURN 3 ...`: requests three fields; `3` is the **count of fields/identifiers** following.
- `SORTBY price ASC`: sorts ascending by price, normally requiring an appropriately configured field/index.
- `LIMIT 0 10`: returns at most 10 documents starting at offset 0.
- `DIALECT`: selects supported parser rules and output behaviors.

When content is unneeded:

~~~redis
FT.SEARCH idx:lab:catalog "@brand:{Acme Labs}" NOCONTENT LIMIT 0 10 DIALECT 2
~~~

When only counting matches via command interface:

~~~redis
FT.SEARCH idx:lab:catalog "@brand:{Acme Labs}" LIMIT 0 0 DIALECT 2
~~~

`LIMIT 0 0` returns no detailed documents yet still evaluates the search conditions to determine the match count; it **does not** mean the query is free.

### Pagination Over Mutating Data

When an index updates between pages, offset pagination can skip or repeat documents. If `SORTBY` does not define a unique order, results may also be unstable. Important pagination designs should consider tie-breaker fields, cursor strategies, or appropriate snapshot/consistency models; never treat independent `FT.SEARCH LIMIT` calls as a consistent full-index snapshot.

## 30. FT.AGGREGATE Queries Also Depend on Dialect

`FT.AGGREGATE` supports pipelines combining filtering, grouping, and computation:

~~~redis
FT.AGGREGATE idx:lab:catalog "@price:[0 250]" GROUPBY 1 @category REDUCE COUNT 0 AS count DIALECT 2
~~~

This example counts documents per category matching the price condition when server schemas/features support the pipeline.

Not all `FT.SEARCH` syntax maps one-to-one into every part of `FT.AGGREGATE`; each command has its own options and response types. Crucially for this lesson: **the query string uses the same query parser family**, so grouping parentheses, TAG escaping, and DIALECT still require careful control.

## 31. Common Parser and Data Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `unknown command FT.SEARCH` | Redis lacks Search or command unavailable | Check version/server, `COMMAND INFO` |
| `Unknown Index name` | Wrong index name or uncreated | Check `FT.INFO`, migration/index lifecycle |
| Query syntax error | Missing parens, `{...}`/`[...]` mix-up, wrong escape | Check runtime query, `FT.EXPLAINCLI` |
| Two-word TEXT query returns too much | Unparenthesized field after `@title:` | Use `@title:(word1 word2)` in DIALECT 2 |
| TAG with pipe returns too much | `|` parsed as OR | Escape as `\|` in query parser |
| Cannot find SKU with `-` | Missing escape or schema is TEXT | Use TAG and check escaping layers |
| TAG with spaces fails to match | Different dialect/version or schema separator | Pick dialect and verify TAG splitting |
| Numeric filter yields unexpected results | Open/closed bracket mix-up or non-NUMERIC field | Check `@price:[min max]` |
| Accented text fails to match | Inconsistent UTF-8/tokenizer/normalization | Test on actual data and version |
| `PARAMS` error | Wrong nargs, name/value, or dialect | Arg count is `2 × pair count` at supported positions |
| KNN fails to run | Low dialect, missing VECTOR index, wrong blob dim/type | `DIALECT 2`, verify `DIM`/`TYPE` |
| Vector returns unexpected order | SORTBY DESC, wrong metric, or wrong model | Check distance metric, sort, and embeddings |
| Multi-value response parse failure | Dialect alters JSON return shape | Test mapper with DIALECT 3 and target version |
| Query too slow | Broad wildcards, full negation, returning too many fields | Restrict queries, TIMEOUT/LIMIT, tune schema |
| `NOAUTH` / `NOPERM` | Unauthenticated or missing ACLs | Configure secrets/TLS/ACLs within scope |

## 32. Performance: Valid Syntax Can Still Be Very Expensive

The following expressions can be valid yet need strict limits:

~~~text
*
-@status:{blocked}
@title:*
@title:redi*
"w'*foo*'"
%verybroad%
~~~

Exact support varies by version and field type, but broadly, wide queries can scan massive posting lists or dictionaries, score many documents, load fields, and transmit huge responses.

**Metrics to monitor:**

- P50/P95/P99 latency of `FT.SEARCH` by query type.
- Index size, document count, token count, and tag distribution.
- Response payload size, `RETURN`, and actual `LIMIT`.
- Query timeout and error rates.
- CPU, memory headroom, and per-shard load in Redis Cluster.
- Vector query volume, `k`, pre-filter selectivity, and embedding encode latency.

### Application-Side Limits

1. Allow specific fields and operators instead of raw Search DSL.
2. Cap `LIMIT`, `KNN k`, OR clause count, and input length.
3. Validate numeric ranges are finite and bounded.
4. Use Search `TIMEOUT` when supported, alongside appropriate client command timeouts.
5. Disallow tenant-unfiltered queries on multi-tenant indexes.
6. Cache or precompute frequently repeated aggregate queries.

Adding `LIMIT 0 10` reduces only the **returned** documents, without guaranteeing low Search computation cost. Likewise, capping `KNN` helps yet does not eliminate index and pre-filter costs.

## 33. Redis Cluster, Indexes, and Access Control

On Redis Cluster/Redis Enterprise or distributed Search deployments, index creation and querying depend on topology and product behavior. `FT.SEARCH` commands may require cross-shard query/index coordination; do not assume `FT.SEARCH` behaves identically to core multi-key commands like `MGET` or that every distributed capability matches standalone Redis.

**Especially for multi-tenant data:**

- Index names must be chosen server-side for the authorized application/tenant.
- Tenant fields in schemas must be properly typed (typically TAG).
- Every OR branch must share the same tenant predicate in a shared index.
- ACLs, key prefixes, and application data permissions must be designed consistently.
- A Redis user having `FT.SEARCH` permission **does not allow** the application to skip HTTP/Java authorization checks.
- Audit both **result counts and returned fields**, since `RETURN` might accidentally expose unintended attributes.

Never modify `DEFAULT_DIALECT`, index schemas, or ACLs on a shared Redis instance merely to fix a lab query; global config changes can affect other services.

## 34. Lab A — Creating an Index and Distinguishing TEXT vs. TAG

Using Section 3's dataset, run:

~~~redis
FT.SEARCH idx:lab:catalog "@title:redis" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "@brand:{Acme Labs}" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "@title:(redis cache)" NOCONTENT DIALECT 2
~~~

**Questions:**

1. Why does `@title:redis` differ in meaning from `@brand:{redis}`?
2. To require both `redis` and `cache` inside title, why use parentheses?
3. Why shouldn't the result list be assumed sorted by ascending ID?

**Suggested answers:** TEXT searches tokens; TAG filters labels; parentheses define field scope in DIALECT 2; ordering has no ID guarantee without explicit sorting.

## 35. Lab B — AND, OR, NOT, and Grouping

~~~redis
FT.SEARCH idx:lab:catalog "redis|java" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "(redis|java) guide" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "redis -handbook" NOCONTENT DIALECT 2
~~~

**Expected:** the first query matches documents with token `redis` or `java`; the second also requires token `guide`; the third excludes documents containing `handbook` among `redis` matches.

**Advanced:** compare parse plans of `-redis java` and `-(redis java)` using `FT.EXPLAINCLI`; explain the difference.

## 36. Lab C — TAGs with Spaces and Punctuation

~~~redis
FT.SEARCH idx:lab:catalog "@brand:{Acme Labs}" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "@sku:{A\\-100}" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "@brand:{R&D\\|Lab}" NOCONTENT DIALECT 2
~~~

**Expected:** matches brand `Acme Labs`, SKU `A-100`, and brand `R&D|Lab` respectively. Commands use outer double quotes in redis-cli; `\\` is turned by the CLI into `\` inside the query sent to Redis.

**Self-check:** try removing one `\` in the SKU query and observe how Redis parses it differently. Run only on lab data.

## 37. Lab D — NUMERIC and Parameters

~~~redis
FT.SEARCH idx:lab:catalog "@price:[100 200]" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "@price:[(100 200]" NOCONTENT DIALECT 2
FT.SEARCH idx:lab:catalog "@price:[$min $max]" PARAMS 4 min 100 max 200 NOCONTENT DIALECT 2
~~~

**Expected:** the first two queries return identical results on the lab set since no product costs exactly 100; the third matches the same condition as the first.

**Question:** how many name/value pairs does `PARAMS 4` have? Answer: **2 pairs**.

## 38. Lab E — DIALECT 1 and 2 Can Interpret Differently

~~~redis
FT.EXPLAINCLI idx:lab:catalog "@title:redis guide" DIALECT 1
FT.EXPLAINCLI idx:lab:catalog "@title:redis guide" DIALECT 2
FT.EXPLAINCLI idx:lab:catalog "@title:(redis guide)" DIALECT 2
~~~

**Conceptual expectation:** in DIALECT 2, the second expression binds `redis` to `title` while `guide` searches default TEXT scope; the third binds **both words** to `title`. Dialect 1 has different field-extension rules.

**Lesson:** never change dialects following "higher version is always better" without parser and result tests.

## 39. Lab F — Controlling Malicious Input

An API accepts `brand` from users. Given three values:

~~~text
Acme Labs
R&D|Lab
books | data tools
~~~

Classify:

1. Searching **one exact brand** containing these characters.
2. Searching **multiple ORed categories** provided by the UI as a structured list.

**Suggested answer:** case (1) requires escaping TAG literals per special character with a fixed `brand` field. Case (2) should accept a validated `List<String> categories`, escape **each value**, and explicitly join them with `|`. Never accept a raw user string as entire OR syntax.

## 40. Lab G — Reading a Sample Vector Query

Given:

~~~text
(@category:{books})=>[KNN 5 @embedding $BLOB AS dist]
PARAMS 2 BLOB <raw-binary-vector>
SORTBY dist ASC
DIALECT 2
~~~

**Questions:**

1. How many maximum results does `KNN 5` seek?
2. What is `@category:{books}` doing?
3. Why not pass `"[0.1,0.2,0.3,0.4]"` when the index expects FLOAT32/DIM 4?
4. Why does `PARAMS 2` hold only one pair?
5. If users want nearest vectors yet use `SORTBY dist DESC`, what is wrong?

**Answers:** at most 5; category is a pre-filter; BLOB must be exact 16 bytes for FLOAT32/DIM 4; one parameter pair; higher distance means farther under typical distance metrics.

## 41. Lab H — Designing Multi-Tenant Queries

Requirement: a customer in tenant `t42` wants products with title containing `redis` or `java`, priced 100 to 200.

**Logically safe query** (when schema has `tenantId TAG`):

~~~text
@tenantId:{t42} (@title:redis | @title:java) @price:[100 200]
~~~

**Dangerous query due to wrong OR grouping:**

~~~text
(@tenantId:{t42} @title:redis) | (@title:java @price:[100 200])
~~~

The second branch bypasses tenant filtering. **Question:** why isn't good escaping enough? Because a syntactically valid query can still have broken **authorization logic**. Tenant filters must be server-controlled, and ACLs/application permissions must constrain accessible documents.

## 42. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "FT.SEARCH runs on any Redis without an index." | Requires Search capability and a matching index. |
| "Space-separated words in a query mean exact phrase." | Spaces usually mean AND; phrases require inner double quotes. |
| "@title:foo bar always requires both foo and bar in title." | DIALECT 2 scopes only the first word; use `@title:(foo bar)`. |
| "`|` is always plain literal text." | It can act as the OR operator, especially inside TAG clauses. |
| "TAG and TEXT share identical escaping/semantics." | TAG filters labels; TEXT relies on tokenization and a different query grammar. |
| "Acme Labs must escape spaces in every dialect." | DIALECT 2 on supporting versions allows literal spaces in tags. |
| "One backslash in Java source is one backslash at runtime." | Java source usually needs `\\` to produce one `\` character. |
| "One backslash typed inside redis-cli double quotes always reaches the parser." | CLI has its own parsing layer; verify `\\`. |
| "Escaping queries suffices to protect all tenant data." | Authorization, allowlists, and proper expression grouping are also required. |
| "PARAMS 4 means 4 name/value pairs." | `4` counts total arguments, i.e., **2 pairs**. |
| "PARAMS substitutes arbitrary field names and syntax." | Only binds values in parser-supported parameter slots. |
| "DIALECT is the Redis server version." | Dialect is the parser/response semantics version. |
| "DIALECT 4 is strictly better than DIALECT 2." | Dialects change compatibility/optimizations by version, not a quality ranking. |
| "DIALECT 3 does not alter responses." | Can alter multi-value JSON return shapes. |
| "KNN takes JSON/string embedding arrays." | VECTOR fields typically need **binary blobs** of exact type/dimension. |
| "SORTBY distance DESC gives nearest neighbors." | When smaller distance means closer, `ASC` is required. |
| "Prefix/wildcard/fuzzy queries are always cheap." | Broad queries can cause high CPU, memory, and response load. |
| "LIMIT 10 makes the whole query process only 10 documents." | LIMIT mainly caps output; search/ranking cost can still be high. |
| "Escaping hyphens in TAG changes TEXT tokenization." | TEXT indexes are already tokenized; query escaping does not re-index data. |

## 43. Checklist for Safe, Stable Query Design

- [ ] Does the Redis/Search server support `FT.CREATE`, `FT.SEARCH`, and features used?
- [ ] Does the index schema have accurate aliases and `TEXT`, `TAG`, `NUMERIC`, `GEO`, `VECTOR` types?
- [ ] Do queries specify `DIALECT` explicitly and pass tests against the server version?
- [ ] Are all AND/OR/NOT expressions clearly parenthesized, especially with tenant filters?
- [ ] Is `@field:(...)` used whenever multiple tokens must match one field?
- [ ] Are phrases, AND tokens, exact TAG matches, and numeric ranges properly distinguished?
- [ ] Are TAG values containing `|`, `-`, `{`, `}`, or `\` properly escaped?
- [ ] Have all three escaping layers—Redis parser, CLI/shell, Java source/runtime—been checked?
- [ ] Are double-escaping and mixing TEXT/TAG/vector escapers avoided?
- [ ] Are field names, index names, and operators controlled by server allowlists?
- [ ] Do numeric inputs, price ranges, coordinates, and parameters have validation and sane bounds?
- [ ] Does `PARAMS nargs` count exact arguments in supported positions?
- [ ] For KNN, do `DIM`/`TYPE`/byte order match and is the embedding model consistent?
- [ ] Do `SORTBY`/`LIMIT` designs account for pagination, tie-breaking, and timeouts?
- [ ] Are wildcards, fuzzy queries, pure negations, query lengths, and OR clause counts capped?
- [ ] Has `FT.EXPLAINCLI` been used on complex queries with expected-outcome tests?
- [ ] For multi-value JSON, do response mappers have tests for the target dialect/version?
- [ ] Are index size, p95/p99 latency, timeouts, hit counts, and shard load monitored?
- [ ] Do ACLs/TLS and business permissions block unauthorized access even on syntactically valid queries?

## 44. Summary

Redis Search uses a dedicated query language to combine **TEXT**, **TAG**, **NUMERIC**, **GEO**, and **VECTOR**. Symbols like `@field:`, `(...)`, `|`, `-`, `"..."`, `[...]`, and `{...}` carry structural meaning, so **you cannot arbitrarily concatenate inputs into a query expecting the parser to always read them literally**.

`DIALECT` governs how Redis Search parses queries and formats certain responses; differences between DIALECT 1 and DIALECT 2 are especially visible in **field scoping, negation, and OR precedence**. When adding Java, shells, or JSON HTTP, account for extra escaping layers so runtime strings delivered to Redis preserve backslashes accurately. For vector search, `PARAMS` usually carries **embedding byte blobs**, not JSON strings, and `DIALECT 2` is the standard baseline for KNN.

Good practice is to **pick indexes/fields carefully, group expressions explicitly, escape by context, validate inputs, bind parameters in supported slots, verify parses with FT.EXPLAINCLI, and measure real performance**. Combined with ACLs, tenant filtering, and resource limits, this is how to build Redis queries that are business-accurate, secure, and operationally sound.

## Official References

- [Redis Search — Query syntax](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/query_syntax/) — operators, expression grouping, TAG, NUMERIC, GEO, and query strings.
- [Redis Search — Query dialects](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/dialects/) — DIALECT 1/2/3/4, parser differences, and compatibility status.
- [Redis Search — Tag fields](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/tags/) — TAG vs. TEXT, spaces, and punctuation escaping.
- [Redis Search — Tokenization](https://redis.io/docs/latest/develop/ai/search-and-query/advanced-concepts/escaping/) — TEXT tokenizers, punctuation, and escaping layers.
- [Redis — FT.SEARCH](https://redis.io/docs/latest/commands/ft.search/) — RETURN, LIMIT, PARAMS, DIALECT syntax and examples.
- [Redis — Vector search](https://redis.io/docs/latest/develop/ai/search-and-query/query/vector-search/) — KNN, binary vectors, and hybrid filtering.
