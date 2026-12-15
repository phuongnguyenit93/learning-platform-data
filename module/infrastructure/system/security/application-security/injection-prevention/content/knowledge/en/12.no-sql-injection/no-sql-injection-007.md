# NoSQL Regex Injection: When Regular Expressions Become Query Syntax

A search feature typically accepts a string from the user: customer name, product title, document code, or keyword. In a NoSQL database such as MongoDB, developers may use the **$regex** operator to find matching records. If the user's string is treated as a **regular expression** instead of **literal text to search for**, special characters can alter the entire query semantics.

**NoSQL regex injection** occurs when untrusted data is placed into a **regex syntax** position or a **regex query structure** without proper controls. Consequences can include matching far more records than intended, bypassing search constraints, probing information, triggering heavy queries, or constructing expressions with excessive evaluation time (**Regular Expression Denial of Service – ReDoS**).

This lesson belongs to the **NoSQL injection** chapter of the injection-prevention module. The focus is distinguishing regex-pattern injection from NoSQL operator injection, modeling data sources and sinks, using the MongoDB driver safely, bounding complexity, protecting tenant isolation, and context-aware testing. The overarching principle remains **keeping untrusted data in the role of data**, never granting control over query or execution syntax unless the feature requires it.

## 1. Learning Objectives

After completing this lesson, you will be able to:

- Explain **$regex** in MongoDB and the difference between searching for a **literal string** and evaluating a **regex pattern**.
- Distinguish **regex-pattern injection**, **NoSQL operator injection**, and **ReDoS**, even when all originate from JSON requests.
- Design APIs accepting only scalar strings, validating length, characters/encoding, tenant permissions, and result quotas.
- Escape regex characters when the business requirement is literal string search, or use **exact match**, **prefix indexes**, or dedicated search systems instead of arbitrary regexes.
- Recognize risks when passing dynamic patterns/flags to **$regex**, **$regexMatch**, or the application's **RegExp** library.
- Test inputs containing dots, asterisks, anchors, groups, alternations, escape sequences, operator objects, long strings, and cross-tenant data.
- Combine query defenses with validation, authorization, timeouts, least-privilege database accounts, and load controls.

## 2. Regex Is a Language, Not Plain Text

Regex has its own grammar. Characters such as **.**, **\***, **+**, **?**, **^**, **$**, parentheses, and **|** carry syntactic meaning. In a name search feature, a user may simply want to look up those literal characters.

Examples:

| User Input | If Interpreted as Literal Text | If Used Directly as a Regex Pattern |
| --- | --- | --- |
| **a.b** | Matches a dot between `a` and `b` | **.** can match any character |
| **a*** | Matches literal `a` followed by asterisk | **\*** can repeat the preceding token |
| **^admin** | Matches text starting with caret | **^** can act as a start-of-string anchor |
| **a|b** | Matches text containing a pipe character | **|** can create two alternation branches |
| **(test)** | Matches including parentheses | Parentheses can form an expression group |
| **.*** | Matches literal dot and asterisk | Pattern can match almost any value |

**Root failure mode:** the UI says "Find names containing the text you typed," yet the backend passes that raw text as a regex. The user has been granted control over a **query language** outside the contract.

Distinguish clearly:

- **Literal search:** the user enters text; every character has ordinary literal meaning.
- **Regex search:** the user intentionally writes an expression with grammar; the product must design dedicated features, policies, limits, and permissions for that input type.
- **Database filter object:** the user sends an object that may contain special operators; this is a broader level of **NoSQL query-structure** control than a regex pattern.

These three input modes should never share one ambiguous API field.

## 3. `$regex` in MongoDB and Two Commonly Confused Injections

MongoDB has the **$regex** query operator. A server-defined filter might look like:

~~~javascript
const filter = {
  displayName: {
    $regex: "^An"
  }
};
~~~

The pattern **^An** finds strings starting with **An** under regex semantics. If the pattern is built by the application from server-controlled choices and properly handled text, this can be a legitimate feature.

### 3.1. Regex-Pattern Injection: The User Controls the Pattern

~~~javascript
// UNSAFE if the requirement is only literal text search.
const filter = {
  displayName: { $regex: req.body.query }
};
~~~

If the user enters **.***, the database can execute a vastly broader query than searching for the two literal characters **.***. If they enter alternations, repeated groups, or anchors, both results and execution cost can shift.

**Point of failure:** the application passes text data into a **regex parser** without clearly defining the permitted language.

### 3.2. NoSQL Operator Injection: The User Controls the Filter Object

~~~javascript
// UNSAFE: accepts an entire filter object from the HTTP request.
const filter = req.body.filter;
const rows = await collection.find(filter).toArray();
~~~

If clients can send **$regex**, **$ne**, **$or**, or other operators themselves, they control not just one pattern but the **condition tree**. That is NoSQL operator injection or query-structure injection.

Example of an object that must be rejected when the API specifies **email is a string**:

~~~json
{
  "email": {
    "$regex": ".*"
  }
}
~~~

The defense is a **schema requiring `email` to be a string**, followed by **server-built filters**. Never pass the whole request body into **find()**, **update()**, or an aggregation pipeline.

### 3.3. ReDoS: Resource-Exhausting Regex Evaluation

Certain regex patterns with nested repetition can force a regex engine to spend huge numbers of steps on non-matching strings. Illustrative example:

~~~text
Pattern:
  ^(a+)+$

Input tested:
  a string of many 'a' characters ending with 'b'
~~~

With a backtracking regex engine, trying many ways to partition the repeated groups can cause abnormal processing spikes. Severity depends on engine, pattern, input, and resource limits.

**Regex injection and ReDoS are related but not identical:**

- Regex-pattern injection can cause wrong query semantics even when the pattern runs quickly.
- ReDoS can happen when an application uses a fixed, poorly designed pattern on user-controlled input.
- A user-controlled pattern can cause both.
- A regex query unable to use an index can be very expensive even without catastrophic backtracking.

Identify **which engine executes the regex**: JavaScript in the application, MongoDB on the database side, or another search library. Limits on one component do not automatically protect the other.

## 4. Data Flow and Trust Boundaries

~~~mermaid
flowchart TD
    A["HTTP JSON, form, webhook,<br/>saved search, or message queue"] --> B["Size limits and parsing"]
    B --> C["Schema: string only,<br/>enum, length, and format"]
    C --> D["Verify identity, tenant,<br/>and data access permissions"]
    D --> E{"What search mode does business logic need?"}
    E --> F["Exact match: literal value"]
    E --> G["Prefix / contains: build pattern<br/>from escaped text"]
    E --> H["Advanced regex: dedicated grammar<br/>and resource budget"]
    F --> I["Server-built filter<br/>rejects arbitrary operators"]
    G --> I
    H --> I
    I --> J["MongoDB/search engine<br/>index, result limit, timeout"]
    J --> K["Scope-restricted results<br/>encoded properly on display"]
~~~

For any search request, answer:

1. Is the input **literal text** or a **query language** with published syntax?
2. Does any layer decode, normalize, or concatenate input into a regex pattern after validation?
3. Can the client choose **field names**, **operators**, **flags**, **pipelines**, or **aggregation expressions**?
4. Are **tenant/owner** predicates derived from a trusted identity or self-declared client data?
5. Does the regex run in the **database** or inside the application process, and are execution costs bounded?

Vulnerabilities occur when two layers interpret data under conflicting contracts: the API accepts text, yet the query builder treats that text as regex grammar; the schema accepts an object, yet the driver treats it as a MongoDB query operator.

## 5. Priority Defense: If You Don't Need Regex, Don't Use Regex

The best fix is not necessarily an escape function; first examine what business logic genuinely requires.

| Business Need | Preferred Design | Why |
| --- | --- | --- |
| Exact lookup of email/ID | Equality on an indexed field | No regex grammar needed |
| Exact lookup of product code | Equality on a controlled normalized key | Easy to validate types and permissions |
| Names starting with prefix | Prefix search with index or suitable search tool | Narrow semantics, optimizable |
| Keyword search in long text | Full-text/search index built for search | Avoids building regexes scanning all data |
| Fuzzy/typo-tolerant search | Search service with relevance/fuzzy queries and quotas | Regex is not a general search engine |
| Admin advanced regex | Bounded DSL/grammar, dedicated role, resource budget | Clear permissions and cost, not open by default |

Exact email lookup example:

~~~javascript
const input = emailSchema.parse(req.body);

// email is a string, not a filter object.
const account = await accounts.findOne({
  tenantId: authenticatedTenantId,
  email: input.email
});
~~~

In this query, **email** is strictly a comparison value; no regex parser receives the input. Still, verify the caller has tenant permissions and the feature does not leak out-of-scope account details.

### Case-Insensitive Search Scenarios

Prefer defining a **consistent normalization policy** for stored and queried values, or an appropriate collation/search index. Do not arbitrarily alter letter casing for case-sensitive identifiers.

For Unicode display names, normalization, accent folding, and case folding can be subtle; use the exact same algorithm, locale, and policy when creating search keys and processing queries, and test on real data.

## 6. Escaping Regex Literals When `$regex` Must Be Used

If the feature truly is **text search**, yet the backend uses regex for prefix or contains matching, every special regex character in the input must be treated as **literal text**.

Concept:

~~~text
Input:
  a.b

Intended query:
  match the exact three characters a, dot, b

Prefix search regex:
  ^a\.b

Not:
  ^a.b
~~~

Illustrative JavaScript implementation:

~~~javascript
// List of metacharacters that commonly carry meaning in regex.
const REGEX_META = new Set([
  "\\", "^", "$", ".", "|", "?", "*", "+",
  "(", ")", "[", "]", "{", "}"
]);

function escapeRegexLiteral(value) {
  let output = "";
  for (const character of value) {
    output += REGEX_META.has(character)
      ? "\\" + character
      : character;
  }
  return output;
}

console.log(escapeRegexLiteral("a.b")); // a\.b
console.log(escapeRegexLiteral(".*"));  // \.\*
~~~

This illustrative function handles common regex metacharacters when inserting **literal text** into an ordinary pattern. For special dialects or flags of a regex engine, use a trusted literal-escaping mechanism for the **actual execution context** or avoid free-form expressions.

**Do not confuse escaping types:**

- JSON escaping helps JSON parsers read strings accurately.
- HTML encoding keeps content safe when rendered in an HTML context.
- Regex literal escaping prevents data characters from becoming regex operators.
- SQL parameter binding separates values from SQL text; it does not replace regex escaping.
- URI encoding is for URLs; it is not regex escaping.

A string already processed by `JSON.parse` or bound via the MongoDB driver can still be interpreted by MongoDB's regex engine as a pattern if placed inside **$regex**.

### 6.1. Prefix Anchors Should Be Server-Decided

If business logic is **find names starting with keyword**, the application can build:

~~~javascript
const escaped = escapeRegexLiteral(validatedQuery);
const pattern = "^" + escaped;

// Prefix-anchored pattern owned by the server.
// validatedQuery is treated strictly as literal text.
const filter = {
  tenantId: authenticatedTenantId,
  displayName: { $regex: pattern }
};
~~~

The user cannot replace **^** with another construct; every character in the user's input has been escaped. The **tenantId** predicate must come from an authorization-checked context.

**Do not assume `^` guarantees performance:** MongoDB may utilize indexes better with certain simple prefix patterns, especially case-sensitive ones, yet results depend on index type, collation, pattern, cardinality, and query plan. Inspect with **explain**, measure real latency, and set timeouts/quotas.

### 6.2. When Business Logic Is Contains Search

An **escaped literal** pattern without a prefix anchor can force the database to examine far more values, especially on large datasets. If you need substring search over millions of records, consider suitable search/n-gram/full-text indexes.

**A semantically safe query can still be resource-heavy.** Regex escaping stops users from controlling pattern syntax; it does not guarantee cheap queries or index usage.

## 7. TypeScript/Node.js Example with MongoDB Driver and Zod

Suppose an API searches customers by **display name prefix**. For simplicity, this example supports only **case-sensitive literal prefix search**; real systems may use a normalized search-key field and index per policy.

Request:

~~~json
{
  "query": "An."
}
~~~

Semantics: find customers whose **displayName starts with the three literal characters `An.`**; the dot has no wildcard meaning.

~~~typescript
import express from "express";
import { MongoClient } from "mongodb";
import { z } from "zod";

const app = express();
const client = new MongoClient(process.env.MONGODB_URI!);
const customers = client.db("app").collection("customers");

const searchSchema = z.object({
  query: z.string()
    .trim()
    .min(1)
    .max(60)
    .refine(
      (value) => Buffer.byteLength(value, "utf8") <= 180,
      { message: "query exceeds byte limit" }
    )
}).strict();

const REGEX_META = new Set([
  "\\", "^", "$", ".", "|", "?", "*", "+",
  "(", ")", "[", "]", "{", "}"
]);

function escapeRegexLiteral(value: string): string {
  let output = "";
  for (const character of value) {
    output += REGEX_META.has(character)
      ? "\\" + character
      : character;
  }
  return output;
}

// Illustrative: authn/authz middleware must run before this route.
app.post(
  "/api/customers/prefix-search",
  express.json({ limit: "8kb", strict: true }),
  async (req, res, next) => {
    const parsed = searchSchema.safeParse(req.body);
    if (!parsed.success) {
      return res.status(422).json({ error: "invalid_search_input" });
    }

    const tenantId = res.locals.tenantId as string | undefined;
    if (!tenantId) return res.sendStatus(401);

    const pattern = "^" + escapeRegexLiteral(parsed.data.query);

    try {
      const rows = await customers.find(
        {
          tenantId,
          displayName: { $regex: pattern }
        },
        {
          projection: { _id: 1, displayName: 1 },
          limit: 20,
          maxTimeMS: 500
        }
      ).toArray();

      return res.json({ items: rows });
    } catch (error) {
      return next(error);
    }
  }
);
~~~

### 7.1. Boundaries Protected in the Example

**Schema:** Accepts only a string **query** field, rejecting operator objects. **.strict()** rejects extra fields. **.trim()** is a business choice of this endpoint; if leading/trailing spaces matter for search, adjust the contract.

**Length:** **max(60)** in JavaScript/Zod measures UTF-16 code units, whereas **Buffer.byteLength** measures UTF-8 bytes; these are two distinct metrics. These limits cap input size rather than replacing query-cost controls.

**Pattern:** Server prepends **^**; metacharacters in user input are escaped. **query=".*"** searches for names starting with the two literal characters **.***. rather than expanding into a pattern matching every name.

**Filter:** Keys **tenantId**, **displayName**, and operator **$regex** are hardcoded by the server. Requests cannot supply raw filter objects.

**Authorization:** **tenantId** is assumed to come from middleware that verified identity and permissions. If a user can view multiple tenants, the backend must verify the target tenant before using it, never trusting a client-declared `tenantId`.

**Resources:** **limit** caps returned results and **maxTimeMS** sets an operation time budget per the driver API; it is not a guarantee that every case aborts at the exact millisecond, nor does it replace indexes, rate limits, or concurrency controls.

**MongoDB privileges:** DB accounts should hold least privilege, and queries should project only required fields. If the system has multiple access paths, every path must preserve tenant/owner predicates.

### 7.2. Scope and What Is Not Implemented

This example illustrates architecture, not a complete production service. It omits connection/pooling lifecycle, authentication middleware, error handlers, indexes, monitoring, and pagination for large datasets.

**Case-sensitive prefix** is an explicit decision, not a default fit for all natural-language search needs. Large systems may need normalized search keys, collations, or dedicated search services; choose based on real semantics and indexability.

**Special note:** If the API evolves to accept user-authored advanced regexes, do not retain the assumption that **escapeRegexLiteral** above is the sole control. Contracts, grammar, execution bounds, and permissions must be redesigned.

## 8. Regex Flags and Differences Across Engines

Regexes support options affecting how strings match. In MongoDB, **$options** can control behaviors such as case sensitivity, multiline handling, or whether dots match newlines. Never pass raw **options** or flags from the client if business logic does not require them.

What not to do:

~~~javascript
// Client decides both pattern and flags.
const filter = {
  displayName: {
    $regex: req.body.pattern,
    $options: req.body.flags
  }
};
~~~

If the API supports only case-sensitive prefix search, keep structure and flags fixed. If users may pick a search mode, map an enum such as **caseSensitive | caseInsensitive** to controlled handling while evaluating indexability.

### 8.1. JavaScript `RegExp` and MongoDB Regex Are Not Identical

MongoDB can use a regex dialect and engine different from JavaScript **RegExp**. Specifically, supported syntax, options, and performance behavior can differ between database-side **PCRE2** and the JS regex engine in Node.js.

Do not:

1. Use JS **RegExp** to verify that a pattern "looks valid."
2. Send that raw pattern to MongoDB.
3. Assume both engines interpret it identically or have equivalent complexity.

If you accept only literal text, **escape to construct a pattern for the actual dialect used** or use equality/search APIs that avoid regex. If advanced regex must be supported, design the grammar and test directly on the executing engine.

### 8.2. Case-Insensitive Regex and Indexes

A case-sensitive prefix query can have a better chance of using an index than an unanchored pattern. Conversely, **$regex** queries with the **i** option do not automatically leverage every case-insensitive index/collation the way equality queries do; efficiency depends on index design and engine.

Do not blindly add **i** to every pattern assuming lookups will stay fast. Benchmark on realistic data, inspect **explain**, and consider a **searchKey** field normalized under a uniform rule when case-insensitive lookup is required.

### 8.3. Unicode, Combining Marks, and Normalization

Two visually identical strings can have different Unicode representations. A literal prefix regex may fail to match if stored values and queries are normalized inconsistently.

When building search keys, explicitly specify:

- Whether Unicode normalization such as NFC is applied.
- Whether letter case and Vietnamese diacritics are significant.
- Whether whitespace is trimmed or collapsed.
- Which locale/collation is used.
- Whether policy is consistent between write time and query time.

Never treat Unicode normalization, URL decoding, or lowercasing as an "injection sanitizer." Those are **data-semantics** decisions, whereas regex escaping and query permissions are separate layers.

## 9. Regex in Aggregation Pipelines: `$regexMatch`

MongoDB also supports **$regexMatch** inside aggregation expressions. For example, a match stage might contain a regex expression:

~~~javascript
const pipeline = [
  { $match: { tenantId: authenticatedTenantId } },
  {
    $match: {
      $expr: {
        $regexMatch: {
          input: "$displayName",
          regex: "^" + escapeRegexLiteral(validatedQuery)
        }
      }
    }
  },
  { $project: { _id: 1, displayName: 1 } },
  { $limit: 20 }
];
~~~

In this example, **field names** and the **$match**, **$expr**, **$regexMatch**, **$project**, and **$limit** stages are owned by code. The client supplies only text after validation and escaping.

However, pipelines like this can be expensive and may not utilize indexes the way a normal prefix filter does. Verify execution plans, filter ordering, quotas, and permissions.

**Never accept a raw aggregation pipeline from a request** to execute directly when an endpoint serves only a specific search feature. An arbitrary pipeline can alter query structure, data joins, output, and side effects depending on database-permitted operators.

### 9.1. Expressions Stored in the Database

A dashboard might save a **savedSearch** with pattern/flags or aggregation stages. If created by a user, that record remains untrusted data. A worker later reading the record to build a pipeline must revalidate schema, permissions, grammar, and resource limits.

This is a **second-order injection** variant: data stored safely earlier introduces risk later when interpreted as regex or query structure.

## 10. Regex Injection and Resource-Abuse Risks

### 10.1. Three Distinct Cost Types

| Cost Type | Typical Cause | Mitigation |
| --- | --- | --- |
| Pattern compilation | Complex or overly long pattern | Reject free-form patterns; limit length/grammar |
| Pattern matching | Backtracking, nested quantifiers, long input | Literal search, suitable engine, size and time limits |
| Database scan | Regex cannot use index or matches very broadly | Suitable indexes/search, tenant restriction, limits, timeouts |

A query matching every record can expose record counts or create heavy load even when the pattern has no dangerous backtracking. Conversely, a pathological expression can peg regex CPU even when few results match.

### 10.2. `maxTimeMS` Does Not Substitute for Pattern Safety

In MongoDB, **maxTimeMS** sets an operation time budget via the server's mechanism. However:

- Time limits do not replace controlling regex grammar and indexes.
- Time spent in Node.js **before calling the database** is not governed by MongoDB `maxTimeMS`.
- Many concurrent requests can overload the system before individual requests hit the threshold.
- Timeouts do not immediately reclaim all consumed resources; concurrency limits, connection pools, rate limits, and monitoring are needed.

If an application runs **new RegExp(userPattern).test(veryLongText)** inside its own event loop, a complex backtracking regex can block the event loop. Avoid arbitrary user patterns or choose an architecture/engine suited for dedicated regex products rather than relying solely on database timeouts.

### 10.3. When User-Written Regex Must Truly Be Supported

For specialized power-user features, design regex as a **controlled language**, rather than merely renaming a **query** field to **regex**:

1. Define who has permission to use regex and on which data fields.
2. Specify the supported dialect/grammar, allowed flags, and Unicode behavior.
3. Cap pattern length, group count, operators, nested quantifiers, depth, and unpredictable constructs.
4. Validate using a parser matching the target engine; never assume another engine behaves identically.
5. Consider linear-time engines like RE2 when appropriate; note such engines may omit parts of PCRE syntax.
6. Enforce caps on scanned data, record count, time, concurrency, and quotas.
7. Separate data read rights, enforce tenant/owner scope, and log safely.
8. Test on realistic data and anomalous inputs, measuring resources rather than checking syntax alone.

**Note:** Using a safer engine during validation does not automatically switch MongoDB to that engine. If MongoDB evaluates the pattern, structure and cost must be safe for the actual MongoDB execution environment.

## 11. Operator Injection Is Not Solved by Regex Escaping Alone

Consider this endpoint:

~~~javascript
// UNSAFE: client dictates the entire filter tree.
const result = await customers.find(req.body.filter).toArray();
~~~

Even if some helper escapes regex strings, clients can still send objects with **$or**, **$ne**, **$exists**, or other operators. The problem is letting clients choose **filter keys and structure**, not just pattern content.

Appropriate design:

~~~javascript
const input = searchSchema.parse(req.body);
const filter = {
  tenantId: authenticatedTenantId,
  displayName: {
    $regex: "^" + escapeRegexLiteral(input.query)
  }
};

const results = await customers
  .find(filter, { limit: 20 })
  .toArray();
~~~

Here:

- Input is forced to be a string by the schema.
- Clients cannot insert NoSQL operators.
- Filter keys are constants defined by the developer.
- Tenant comes from the server context.
- The pattern is built for a literal prefix search contract.

**Never rely solely on a filter that strips keys starting with `$` and lets everything else pass.** Structures can nest, operators vary, and evaluation paths differ; construct a fresh object from **approved fields** instead.

### 11.1. Similar Mistakes in Updates and Aggregations

If the backend passes raw requests into **updateOne()**, **findOneAndUpdate()**, or an aggregation pipeline, clients can control update operators, projections, or stages beyond business intent. That is a NoSQL structural flaw, not merely regex injection.

Construct update documents and pipelines from validated fields, and enforce operation- and record-level permissions.

## 12. Authorization: A Safe Regex Can Still Query the Wrong Data

A properly escaped query missing tenant restrictions can still read unauthorized data:

~~~javascript
// No regex injection, yet missing tenant constraint.
await customers.find({
  displayName: { $regex: "^" + escapedQuery }
}).toArray();
~~~

Right direction:

~~~javascript
await customers.find({
  tenantId: authenticatedTenantId,
  displayName: { $regex: "^" + escapedQuery }
}).toArray();
~~~

Depending on business rules, `tenantId` alone may not suffice; roles, owners, record status, field visibility, and purpose may also require checks.

A notable anti-pattern is constructing filters like:

~~~javascript
const filter = {
  tenantId: authenticatedTenantId,
  ...req.body.filter
};
~~~

If the request includes a duplicate **tenantId** key, object spreading can **overwrite the tenant predicate**. That is an authorization/structural injection bug. Never spread untrusted filters after setting critical restrictions.

### Using OR with Proper Semantics

Searching across two fields might build:

~~~javascript
const filter = {
  tenantId: authenticatedTenantId,
  $or: [
    { displayName: { $regex: pattern } },
    { alias: { $regex: pattern } }
  ]
};
~~~

This structure forces the tenant constraint onto both OR branches in the same filter. If a branch is added improperly or the client controls the entire **$or**, verify no branch bypasses permission scope.

## 13. Defense in Depth When Designing Search APIs

| Layer | Responsibility | Examples |
| --- | --- | --- |
| Ingress | Block oversized/slow requests | JSON body limit, timeout, rate limit |
| Parser/schema | Confirm data matches contract | String, trim policy, length, enum, strict object |
| Query policy | Pick exact search mode | Exact, literal prefix, search index, advanced regex |
| Regex literal layer | Keep text from becoming regex syntax | Escape metacharacters per engine/context |
| NoSQL structure | Deny arbitrary client operators/stages | Server-built filter objects |
| Authorization | Read only permitted datasets | Tenant/owner/role from identity |
| Database/search engine | Bound work performed | Indexes, limit, maxTimeMS, quotas, connection pools |
| Logging/monitoring | Detect load and errors | Duration, timeout rate, request ID, no secret logging |
| Downstream | Prevent second-order and other injections | Revalidate saved searches, encode HTML on render |

No single control replaces the others. **Regex escaping** protects literal text semantics; **schemas** keep operator objects out; **authorization** defines data scope; **resource limits** reduce DoS risk.

## 14. Common Mistakes

### 14.1. "Client-sent regex is already a string, so it's safe"

A string can still be an expression language. If the backend puts a string into **$regex**, the database interprets it as a pattern, not necessarily as literal text.

### 14.2. "We parsed JSON, so NoSQL injection is impossible"

JSON parsers validate JSON syntax. They do not forbid objects containing **$regex**, **$ne**, or **$or**, nor do they indicate whether a string is a literal or a regex.

### 14.3. "Just cap pattern length"

A short pattern can still contain nested repetition or alter search semantics. Length caps help, yet must be paired with grammar/escaping, query plans, and timeouts.

### 14.4. "Blocking asterisks and dots is enough"

Regex has many other metacharacters and syntactic constructs. Blacklisting a few characters easily misses cases and breaks valid text. For literal search, escape properly for the context or avoid regex.

### 14.5. "Adding `^` always makes queries fast"

Not always. Prefix anchors can help some optimizations, yet indexes, collations, patterns, flags, and filter predicates all matter. Measure query plans and real load.

### 14.6. "We only need `maxTimeMS`, not schemas"

Timeouts do not fix overly broad regex matching, do not cap pre-database resources, and do not replace tenant restrictions. Schemas, permissions, resource controls, and monitoring are all necessary.

### 14.7. "Checking patterns with JS `RegExp` then running in MongoDB behaves the same"

You cannot assume two regex engines/dialects share syntax, Unicode semantics, and complexity behavior. Validate and test on the executing engine or use search APIs that do not accept arbitrary regexes.

### 14.8. "Patterns already stored in the database are trustworthy"

A saved search may contain a user-created pattern/flags from earlier. When a scheduled job reuses it, revalidate schema, permissions, complexity, and search mode. This is a second-order risk.

### 14.9. "Escaping regex also stops `$or` or `$ne`"

No. Regex escaping handles **pattern characters**. NoSQL operator injection controls the **query tree**; construct filters from allowlisted, properly typed structures.

## 15. Testing NoSQL Regex Injection

Tests must check both **result semantics** and **resource consumption**. Blocking one abnormal input does not prove other inputs cannot distort results or bypass permissions.

### 15.1. Input Test Matrix

| Case | Input | Expected Behavior If API Is Literal Prefix |
| --- | --- | --- |
| Normal string | **An** | Matches only names starting with `An` |
| Dot | **a.b** | Dot is treated literally |
| Asterisk | **a*** | Asterisk is treated literally |
| Broad match pattern | **.*** | Does not become a regex matching all names |
| Start/end anchors | **^admin**, **end$** | `^` and `$` remain literal data |
| Groups/alternation | **(test)**, **a|b** | Parentheses/pipes are literal |
| Escapes/backslashes | String with **\\** | Preserved literally; creates no unintended regex syntax |
| Object instead of string | **{"$regex":".*"}** | Rejected by schema |
| Unexpected operator | **{"$ne":null}** | Never enters filter |
| Arbitrary flags | **"i"**, **"m"** in undeclared field | Rejected by schema; server picks mode |
| Empty string | **""** or whitespace-only | Rejected per contract |
| Long string | Exceeds byte/UTF-16 limit | Rejected early |
| Unicode | Vietnamese, emoji, combining marks | Matches per published Unicode/collation policy |
| Burst requests | Many heavy searches concurrently | Rate limits, quotas, timeouts engage |
| Cross-tenant | Identical names in tenants A and B | Returns only authorized tenant's records |
| Saved pattern | Stored search with legacy syntax | Revalidated; not blindly executed as advanced regex |
| Arbitrary aggregation | Request sends pipeline/stages | Rejected outside explicit use case |

### 15.2. Testing the Regex Escape Helper

Illustrative JavaScript tests:

~~~javascript
import assert from "node:assert/strict";

assert.equal(escapeRegexLiteral("a.b"), "a\\.b");
assert.equal(escapeRegexLiteral(".*"), "\\.\\*");
assert.equal(escapeRegexLiteral("(x)|y"), "\\(x\\)\\|y");

// Regex characters are matched as literal text.
const literalPrefix = new RegExp("^" + escapeRegexLiteral("a.b"));

assert.equal(literalPrefix.test("a.b demo"), true);
assert.equal(literalPrefix.test("axb demo"), false);
~~~

These verify **literal prefix** intent with JavaScript `RegExp`. When queries run in MongoDB, **MongoDB integration tests** are still necessary to verify parser behavior, flags, indexes, and real results under the server's dialect.

### 15.3. Cross-Tenant and OR Logic Tests

Prepare test fixtures:

- Tenant A has customer **An. Store**.
- Tenant B has customer **An. Private**.
- Additional records with similar names that do not start with the exact literal prefix.

Call the endpoint as tenant A with **query = "An."**. Verify only A's record returns and the dot does not match an arbitrary character. Repeat with a two-field OR search configuration and confirm neither branch omits the tenant check.

### 15.4. Performance and ReDoS Testing

For features accepting advanced regex, test in an isolated environment with patterns designed to expose backtracking or wide scans, **never running heavy experiments against production**.

Measure:

- Pattern parse/compile time.
- Query CPU and execution latency.
- Documents examined vs. documents returned.
- Timeout rate, connection wait times, and queue depth.
- Behavior under concurrent requests.
- Log/response bloat from broad queries.

Test thresholds must reflect real datasets and infrastructure. Never declare a pattern "safe" simply because it runs quickly on a tiny sample dataset.

## 16. Pull Request Review Checklist

- [ ] API specifies clearly whether mode is **exact**, **literal prefix**, **contains**, or **advanced regex**.
- [ ] Input is parsed with a strict schema; search fields must be strings when the contract expects strings.
- [ ] Raw untrusted requests, filters, or aggregation pipelines are never passed straight to the MongoDB driver.
- [ ] All operators, fields, stages, and search modes are server-built or selected via allowlists.
- [ ] Literal text is escaped properly for the regex context, or equality/search APIs are used without regex.
- [ ] Regex flags/options are never freely chosen by the client.
- [ ] Appropriate byte limits, lengths, condition counts, and structural limits are enforced.
- [ ] Tenant/owner/role is derived from a trusted identity and enforced across every branch.
- [ ] Queries have proper indexes/plans; row limits, timeouts, rate limits, and concurrency controls exist.
- [ ] Differences between JavaScript `RegExp` and MongoDB's regex engine have been considered.
- [ ] If advanced regex is supported, grammar/resource budgets and target-engine tests are in place.
- [ ] Saved searches and queue messages are revalidated upon reuse.
- [ ] Tests cover dots, asterisks, anchors, backslashes, operator objects, Unicode, cross-tenant isolation, and timeouts.
- [ ] Sensitive data is not logged verbatim and internal database errors are not exposed to clients.

## 17. Self-Assessment Questions

**Question 1.** An API takes **query = "a.b"** and passes it directly into **$regex**. Why may that violate "find exact text `a.b`"?

**Answer:** A dot in regex typically matches any character. If the API is literal search, regex metacharacters must be escaped or a non-regex search approach must be used.

**Question 2.** Payload **{"email":{"$regex":".*"}}** hits an endpoint expecting an email string. Is this solely a regex-escaping issue?

**Answer:** No. The object containing **$regex** controls the NoSQL filter structure. A schema must reject the object, and the server builds the query. Regex escaping only addresses literal pattern text if regex is used.

**Question 3.** Why is **maxTimeMS** insufficient to solve ReDoS?

**Answer:** `maxTimeMS` is a database-side operation limit per MongoDB's capabilities; it does not fix bad patterns, does not govern regexes running in application code, does not replace indexes/rate limits, and does not prevent all forms of concurrent overload.

**Question 4.** A pattern is properly escaped, yet the query lacks a tenant condition. Is it safe?

**Answer:** No. It may be safe from regex grammar issues while still exposing unauthorized data. Enforce authorization and add tenant/owner restrictions.

**Question 5.** Why is **/^prefix/** often easier to optimize than an arbitrary substring regex, yet never guaranteed fast?

**Answer:** Some start-anchored prefixes can use indexes, yet effectiveness depends on index type, collation, flags, selectivity, and execution plan. Measure using `explain` on realistic datasets.

**Question 6.** Why is validating a pattern with JavaScript `RegExp` before running it in MongoDB still risky?

**Answer:** The two engines/dialects may support different grammars and performance characteristics. Validate and test on the executing engine or avoid letting inputs control regex grammar.

**Question 7.** A system lets users save an advanced regex today and runs a job tomorrow without rechecking it. What goes wrong?

**Answer:** Stored patterns remain untrusted data and can be abused when replayed. This is a second-order injection and DoS risk; consumers must revalidate schema, permissions, grammar, and quotas.

**Question 8.** When an application needs exact lookup of a customer code, why is indexed equality generally better than converting the code into a regex?

**Answer:** Equality matches exact semantics, avoids exposing regex grammar, optimizes cleanly, and eliminates unnecessary pattern validation. Code format and record-level permissions must still be checked.

## Conclusion

**NoSQL regex injection occurs when untrusted text is granted authority to control regex patterns or NoSQL query structure.** Sound defense starts with picking the minimal search capability: equality or a dedicated search API if regex is unnecessary; when using regex for literal matching, escape metacharacters and keep flags, operators, and fields server-controlled. At the same time, enforce schemas, authorization, resource limits, proper indexes, and testing on the actual engine. Regex escaping secures one syntactic boundary—it never replaces NoSQL structural allowlists or data access permissions.
