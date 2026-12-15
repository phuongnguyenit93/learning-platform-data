# User-controlled regex: controlling regular expressions supplied by users

## 1. Why is "letting users enter regex" a security decision?

A **regular expression (regex)** is a language for describing character patterns. It is useful for format validation, searching, and transforming text. However, a regex is not just a text string: when a program passes a pattern into a **regex compiler** and **matching engine**, characters such as `.`, `*`, `+`, `|`, `(`, `)`, `[`, `]`, and `\` are interpreted according to **grammar**.

When an application lets users influence a regex pattern, two very different goals must be distinguished:

1. **The user only wants to search for a literal string**, such as finding the filename `report(2026).csv`. In this case, parentheses and dots are **data**; there is no reason for the user to control regex syntax.
2. **The user is genuinely allowed to write regexes**, such as an advanced search feature for authorized staff. Here the pattern is **a small user-authored program** that must be evaluated for permissions, resources, and complexity.

An anti-pattern:

~~~python
import re

def find_records_unsafe(records, user_query):
    pattern = re.compile(user_query)  # User dictates regex syntax.
    return [item for item in records if pattern.search(item["name"])]
~~~

When the client submits `report.*`, the program no longer searches for the literal `report.*`; it searches for a string starting with `report` followed by any characters. This is **semantic injection**: the user gains the ability to change how the program interprets the search expression.

Beyond altering results, a pattern structured to trigger **catastrophic backtracking** in certain regex engines can cause heavy CPU consumption. This risk category is called **Regular Expression Denial of Service (ReDoS)**. Crucially: **ReDoS can also occur when the pattern is fixed by the developer while an attacker controls the input text**.

In **"User-controlled regex"**, part of the **"Regex and ReDoS"** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, we examine both the **data → regex source** boundary and the cost of **regex matching/compilation**. The module also covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; the overarching rule is always **never inadvertently elevate untrusted data into control syntax**.

### Learning objectives

After this lesson, you can:

1. Distinguish **regex source**, **literal user text**, **flags/options**, **matched text**, and **regex engine**.
2. Identify regex injection when external values are concatenated into a pattern or raw patterns are accepted.
3. Explain why ReDoS can arise from an **attacker-controlled pattern**, **attacker-controlled input**, or both.
4. Design APIs using `contains`, `starts_with`, `equals`, typed filters, or literal escaping instead of raw regex.
5. Understand the limits of escaping, input-length caps, regex timeouts, backtracking engines, and linear-time engines.
6. Establish **permissions for regex authoring**, tenant scope controls, resource quotas, observability, and safe tests.
7. Distinguish regex injection from other sinks such as SQL, HTML, shell, template, and CSV.

## 2. Regex is a syntactic language, not just a string

A regex pattern consists of **literal characters** and **control symbols**. Conceptual example:

~~~text
^invoice-[0-9]{4}\.pdf$
~~~

In many common regex flavors:

- `^`: anchors to start of string or start of line depending on mode.
- `invoice-`: literal characters.
- `[0-9]`: character class containing ASCII digits.
- `{4}`: repeats four times.
- `\.`: literal dot; unlike `.` which can match many characters.
- `$`: anchors to end of string or end of line depending on mode.

A `.` in user text **has no right to silently become a wildcard** when the business requirement is simply "find the exact filename".

### 2.1. Components that must be clearly separated

| Component | Example | Who should control it? |
| --- | --- | --- |
| **Regex source/pattern** | `^invoice-[0-9]{4}\.pdf$` | Developer or authorized author |
| **User literal** | `report(2026).csv` | Supplied by user, kept as data |
| **Flags** | Case-insensitive, multiline, unicode, global | API/server policy or allowlist |
| **Haystack/input text** | Log lines, email body, titles | May be untrusted; needs limits |
| **Engine** | Python `re`, Java `Pattern`, JS `RegExp`, RE2 | Chosen by deployment/code |
| **Operation** | Search, full match, replace, split, filter | Explicit contract |
| **Output/cost** | Matches, groups, duration, record count | Resource and permission limits |

**A common design flaw** is letting the client send a `query` field while the backend quietly calls `re.compile(query)`. If the UI advertises **"text search"**, the API must not silently interpret it as **"run a user-written regex program"**.

## 3. Two paths to ReDoS

### 3.1. Attacker-controlled pattern

~~~text
Request:
  {"pattern": "(a+)+$"}
Backend:
  compile(pattern)
  match over long document
~~~

The pattern `(a+)+$` is a classic example of **nested quantifiers**. With certain backtracking engines and a nearly-matching string that fails at the end, the engine may inspect a vast number of ways to partition the string into groups, sharply increasing execution time.

This example pattern is only for **illustrating structure**. There is no need to run it with an extremely long string to study the mechanism; do not stress-test against real services or data.

### 3.2. Fixed pattern with attacker-controlled text

~~~python
# Pattern is a developer literal, yet may have poor complexity.
PATTERN = r"^(a+)+$"

# text comes from an HTTP request.
# ReDoS can still happen if the regex engine backtracks
# and text triggers many failing branches.
~~~

Therefore, **simply banning user-entered regexes is not enough to prevent ReDoS**. Developers must review fixed patterns and input bounds.

### 3.3. Both pattern and text may be untrusted

A log search service might let users provide both a regex and select a very broad set of records. If the backend compiles this regex and runs it over millions of log lines, the load can become:

~~~text
Number of records × match time per record
 + pattern compilation cost
 + group/result/serialization creation cost
~~~

A short pattern length does not guarantee a short match time, and a seemingly simple pattern can be executed far too many times. **Total operation resources** are what must be controlled.

## 4. Trust boundary model

~~~mermaid
flowchart TD
    A["HTTP / DB / webhook / AI text"] --> B["Parse request and define intent"]
    B --> C{"What does the user want?"}
    C -->|Literal search| D["contains / startsWith<br/>or escape literal"]
    C -->|Condition selection| E["Enum / typed DSL / safe query builder"]
    C -->|Regex authoring| F["Permission + syntax policy<br/>engine + quotas"]
    D --> G["Authorized input scope"]
    E --> G
    F --> G
    G --> H["Bounded matching / evaluation"]
    H --> I["Limit matches, result size,<br/>time, CPU, and concurrency"]
    I --> J["Serialize output per sink"]
    K["Raw untrusted string"] -. "Do not elevate to syntax" .-> L["Unrestricted regex compiler"]
~~~

**Authorization, parsing, and performance must be controlled together:**

- **Which records** is the user permitted to query?
- **What kinds of conditions** is the user permitted to supply?
- With those conditions, **how many resources** can the engine consume?
- Are the results used downstream in SQL/HTML/CSV/script sinks?

A syntactically valid regex can still be an **unauthorized** or overly expensive request.

## 5. Regex injection vs. ReDoS

| Concept | Affected boundary | Illustrative impact |
| --- | --- | --- |
| Regex injection | Literal data treated as regex grammar | Incorrect search scope, bypassing intended conditions |
| Attacker-authored regex | Client allowed to send complete patterns | Unintended matching capabilities, computational cost |
| ReDoS | Complexity of compilation/matching | CPU saturation, timeouts, queue backlog |
| Query injection | Data turned into SQL/NoSQL/search expression | Alters query structure or data permissions |
| Regex-based filter bypass | Regex used instead of exact ID/allowlist | A value meant for exact matching becomes a broad match |
| Regex replacement injection | User alters replacement template | Incorrect replacement output due to backreference syntax |
| Regex in template/code | Regex source passed into another engine | New injection in downstream context |

**Not every user-controlled regex is a vulnerability.** A power-user tool may intentionally support regex. In that case, regex is **a product-supported language** requiring clear permissions/engine/limits/tests. A vulnerability arises when that capability **exceeds the contract or lacks security boundaries**.

## 6. Anti-pattern: concatenating user text into a regex

An example validating a file extension using a user-provided name:

~~~python
import re

def matches_filename_unsafe(filename: str, extension: str) -> bool:
    # UNSAFE when extension is arbitrary data.
    pattern = r"^report\." + extension + r"$"
    return re.fullmatch(pattern, filename) is not None
~~~

If `extension` is simply `csv`, it looks fine. But if the user can supply regex symbols, they can widen the expression's scope, alter semantics, or trigger compile errors.

### 6.1. Best approach: enum instead of regex

If the product only accepts CSV and PDF formats:

~~~python
ALLOWED_EXTENSIONS = {"csv", "pdf"}

def matches_report_filename(filename: str, ext: str) -> bool:
    if type(filename) is not str or len(filename) > 256:
        return False
    if ext not in ALLOWED_EXTENSIONS:
        return False

    return filename == "report." + ext
~~~

There is no need for regex, since this is just **literal filename comparison**. Using string equality removes the regex parser from the path altogether.

### 6.2. When regex is needed for another part of the pattern

If business logic needs to keep a developer-defined regex structure and only substitute a literal segment:

~~~python
import re

def matches_named_report(filename: str, user_label: str) -> bool:
    if type(user_label) is not str or not (1 <= len(user_label) <= 60):
        return False
    if type(filename) is not str or len(filename) > 256:
        return False

    # user_label is literal data, does not become arbitrary regex source.
    pattern = r"report-" + re.escape(user_label) + r"\.csv"
    return re.fullmatch(pattern, filename) is not None
~~~

`re.escape` converts Python regex special characters into **literal matching syntax** for the position being built. The pattern originates mainly from code, while the user segment is only allowed to match its exact original characters.

**Note:** `re.escape` is escaping **for Python regex patterns**, not for replacement strings, SQL, JavaScript regex literals, HTML, or shell. Nor does it prove the overall pattern is free of ReDoS if the surrounding fixed regex already has a dangerous structure.

## 7. Avoiding regex when contains, equals, or starts_with suffices

In standard APIs, simpler typed operations can be used:

| Business need | Solution | Is regex needed? |
| --- | --- | --- |
| Substring search | `needle in haystack` | No |
| Starts with prefix | `startswith(prefix)` | No |
| Ends with suffix | `endswith(suffix)` | No |
| Compare resource code | Exact equality | No |
| Enum check | Allowlist membership | No |
| Validate a small fixed structure | Parser/validator or reviewed fixed regex | Possibly |
| Match complex analyst-written pattern | Restricted regex feature | Possibly, with strict limits |

Python example without regex for literal search:

~~~python
def search_literal(title: str, needle: str) -> bool:
    if type(title) is not str or len(title) > 2000:
        raise ValueError("Invalid title")
    if type(needle) is not str or not (1 <= len(needle) <= 80):
        raise ValueError("Invalid search term")

    # Consider Unicode/casefold semantics per product requirements.
    return needle.casefold() in title.casefold()
~~~

`casefold()` suits certain case-insensitive Unicode comparisons, though it is not the search rule for every language. In Vietnamese search applications requiring accent stripping, tokenization, or stemming, dedicated rules must be defined. **Do not turn a literal search into a regex** solely to support case-insensitivity.

### 7.1. APIs should state intent explicitly

Avoid:

~~~json
{"query": "report.*"}
~~~

when it is unclear whether `query` means text or regex. A clearer direction:

~~~json
{"mode": "literal", "value": "report.*"}
~~~

or a DSL:

~~~json
{
  "field": "filename",
  "operator": "contains",
  "value": "report.*"
}
~~~

Then users know the dots and asterisks are searched **literally**, rather than treated as regex operators.

## 8. Python: re.escape in the right place, not indiscriminately

Python `re.escape` is appropriate when **inserting a literal string into regex pattern source**:

~~~python
import re

literal = "a+b(c).txt"
safe_pattern = re.compile(re.escape(literal))

assert safe_pattern.search("found a+b(c).txt here")
assert not safe_pattern.search("found aaabcXtxt here")
~~~

The regex created from `re.escape` is meant to match the **corresponding characters**. If only substring search is needed, `literal in text` is simpler and avoids the regex compiler.

### 8.1. Escaping must match the engine and placement

If a developer writes:

~~~python
pattern = "[" + re.escape(user_characters) + "]"
~~~

they still must understand **character-class syntax**, surrounding joining characters, and empty input handling. Escaping is a tool, not a substitute for structured regex design. If the product lets users define entire character classes or quantifiers, that is no longer **literal escaping**.

Different regex flavors have different extended syntaxes, option modes, and escapes. Do not copy `re.escape` output into SQL regex or JS `RegExp` and assume identical semantics.

### 8.2. re.escape is not for replacements

In Python:

~~~python
import re

result = re.sub(r"invoice-[0-9]+", lambda match: user_replacement, text)
~~~

The `lambda` returns a **literal** user-supplied replacement. Conversely, passing a raw replacement string can cause `re.sub` to interpret backslash sequences or group references as replacement syntax. **Pattern escaping and replacement escaping are different**.

When only replacing a literal string:

~~~python
output = text.replace(needle, replacement)
~~~

can be a far simpler design. Still bound input/output sizes and data permissions.

## 9. JavaScript: RegExp.escape and literal search

In modern JavaScript, `RegExp.escape` is designed to escape text to be used as a literal inside a regex pattern. Check deployment runtime support or use a reliable version-appropriate polyfill.

Example with API support:

~~~javascript
function exactRegexForLiteral(userValue) {
  if (typeof userValue !== "string" ||
      userValue.length < 1 ||
      userValue.length > 80) {
    throw new Error("Invalid value");
  }
  if (typeof RegExp.escape !== "function") {
    throw new Error("RegExp.escape is required in this runtime");
  }

  const pattern = "^" + RegExp.escape(userValue) + "$";
  return new RegExp(pattern, "u");
}

const regex = exactRegexForLiteral("report(2026).csv");
console.assert(regex.test("report(2026).csv"));
console.assert(!regex.test("reportA2026Bcsv"));
~~~

`RegExp.escape` handles many details of regex literal escaping, including certain edge cases at pattern concatenation boundaries. Do not assume an arbitrary short `replace` function is equivalent across all regex contexts/flags.

**If the requirement is simply exact match**, use `candidate === userValue` instead of constructing a regex.

### 9.1. Flags are part of policy

~~~javascript
// Do not let the client dictate the entire flags string unnecessarily.
new RegExp(pattern, userSuppliedFlags);
~~~

Flags can change **case matching, multiline behavior, Unicode modes, dotAll, global/sticky state**, or other runtime-dependent behaviors. Do not restrict only the pattern while allowing any flag.

For record filtering, use approved literal flags such as `"u"` or `"iu"` depending on semantics. **Do not use `g` or `y` by default** if only boolean testing is needed; they affect `lastIndex` when reusing a `RegExp` object.

### 9.2. The RegExp.test and lastIndex trap

~~~javascript
// Example where g state makes testing across multiple items error-prone.
const regex = /a/g;

console.log(regex.test("a")); // true
console.log(regex.test("a")); // may be false due to lastIndex
~~~

If the feature only checks whether each record matches, use a regex **without `g`/`y`** or manage state properly. This is a **semantic correctness** issue rather than direct ReDoS, yet it can cause incorrect filtering/audit results.

### 9.3. Do not confuse HTML escaping with regex escaping

`&lt;`, `&quot;`, and URL percent-encoding are representations for other sinks. They do not turn user text into a safe regex literal. Use the mechanism appropriate for **the regex engine processing the pattern**, or eliminate regex altogether.

## 10. Java: Pattern.quote and Matcher.quoteReplacement

In Java, `Pattern.quote(...)` turns an input into a literal segment within a regex pattern:

~~~java
import java.util.regex.Pattern;

public final class ExactNameMatch {
    public static boolean matches(String candidate, String name) {
        if (candidate == null || name == null ||
            candidate.length() > 256 || name.length() > 80) {
            return false;
        }

        Pattern pattern = Pattern.compile(
            "^" + Pattern.quote(name) + "$"
        );
        return pattern.matcher(candidate).matches();
    }
}
~~~

`Pattern.quote` is for **pattern source**; it does not determine whether the filename or object is authorized.

On the replacement side:

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

String safeReplacement = Matcher.quoteReplacement(userReplacement);
String output = Pattern.compile("item-[0-9]+")
    .matcher(input)
    .replaceAll(safeReplacement);
~~~

`Matcher.quoteReplacement` handles replacement syntax such as `$1` and backslashes. Do not use `Pattern.quote` for replacement strings; the two APIs handle **two different grammars**.

### 10.1. Java Pattern and ReDoS

Java `java.util.regex.Pattern` typically uses backtracking for many expressions. Do not assume **every Java regex runs in linear time**. Bound pattern/text lengths, review structure, control match counts, and consider another engine/architecture if letting users write patterns.

## 11. Regex engines differ in complexity and features

Not all regex engines use the same algorithm or support the same syntax.

| Engine/technology family | General characteristics | What to evaluate |
| --- | --- | --- |
| Python `re` | Backtracking on many patterns | Nested/ambiguous quantifiers, match time |
| JavaScript `RegExp` | Complexity depends on engine and pattern | Backtracking, flags, runtime behavior |
| Java `Pattern` | Backtracking for many constructs | Pattern cost, concurrency, and timeouts |
| PCRE/PCRE2 | Many powerful features, typically backtracking | Limits for match/depth/heap per engine/API |
| RE2 | Designed to avoid catastrophic backtracking with a restricted feature set | Does not support all PCRE features; needs compile/memory limits |
| Rust `regex` crate | Designed for bounded/linear-time matching for supported syntax subset | Pattern size, compile memory/time, output |
| DB/search built-in engine | Depends on DB/index/parser | Query cost, index usage, tenant scope |

This table is a guide, not a replacement for version-specific documentation. An engine with guarantees against **exponential backtracking** does not make every regex query "free": compilation, memory, pattern count, record count, capture groups, and large data still consume resources.

### 11.1. When untrusted regexes must be processed

Prefer **an engine with controlled complexity characteristics**, such as RE2 or similar engines with restricted syntax, if the required features fit. These engines may **not support backreferences/lookarounds** or certain semantics familiar to PCRE users.

Do not silently switch engines and claim patterns remain equivalent. The API contract must declare the **regex flavor** and supported features; test syntax, Unicode/case behavior, and matching semantics.

### 11.2. "Linear time" comes with conditions

Even engines that avoid exponential backtracking typically have costs dependent on **pattern size, input size, and result count**. An API accepting thousands of patterns or scanning an entire data store can still exhaust RAM/CPU. **Algorithmic guarantees must be paired with operational quotas**.

## 12. Catastrophic backtracking: why a near-match input can be very slow

Some patterns allow many ways to partition the same segment of characters:

~~~text
(a+)+$
~~~

Observe the structure:

1. `a+` matches one or more `a` characters.
2. The entire group `(a+)` is repeated one or more times by the outer `+` quantifier.
3. For a long string of `a`s, a backtracking engine can try many ways of splitting them across groups.
4. If the end of the string contains a character that causes the `$` anchor condition to fail, the engine may backtrack many times before concluding no match.

A **very short** data example for visual analysis:

~~~text
aaaa!
~~~

This is not an instruction for generating heavy load; there is no need to test thousands or millions of characters. The key takeaway is that **complexity can grow very quickly as n increases**, even when the pattern is short.

### 12.1. Common risky patterns

- Nested quantifiers such as `(x+)+`.
- Alternation with overlapping branches such as `(a|aa)+` under certain conditions.
- Quantified optional subexpressions creating multiple equivalent options.
- Multi-group patterns lacking appropriate anchors leading to repeated retries.
- Complex backreferences or lookarounds depending on engine handling.
- Repeated global matching across many positions/records increasing total cost.

**Not every pattern containing nested quantifiers necessarily causes exponential complexity on every engine.** You must evaluate the **regex engine, anchors, specific syntax, and input class**.

### 12.2. A simpler structure

If the requirement is simply "the entire string consists of one or more `a`s":

~~~text
^a+$
~~~

This simple pattern lacks the nested ambiguous repetitions shown above. In production, however, select **engine-appropriate full-match semantics**, limit input length, and review all other branches of the pattern.

### 12.3. Anchors are not a universal cure

Adding `^`/`$` can reduce match attempts at multiple positions and clarify semantics, but **does not necessarily eliminate catastrophic backtracking inside a pattern**. Anchors are a structural tool, not a replacement for complexity analysis.

## 13. Is regex authoring necessary?

Before adding a `regex` field to an API, ask:

1. Do users want **literal search** or do they genuinely need regex operators?
2. Can it be expressed with **typed predicates**: equals, contains, prefix, suffix, numeric range, enum?
3. Is full regex syntax needed, or only a small subset?
4. How many records/text bytes are scanned per request?
5. Which users are permitted to run expressions over which data?
6. Can it run on an index/search engine with bounded cost?
7. Could regex matching be used as part of an **authorization policy**?
8. Are timeouts, cancellation, auditing, and rate limits required?

If the answer is "users only filter by status, email domain, or filename", then **a powerful regex DSL is unnecessary**.

### 13.1. A safer API pattern

~~~json
{
  "filter": {
    "field": "filename",
    "operator": "contains",
    "value": "report(2026).csv"
  }
}
~~~

The server defines the field, operator, data type, and permissions. Parentheses and dots in `value` remain plain text.

### 13.2. Avoid client-written regex in authorization rules

If an API lets a user submit a regex to decide whether they can view a record, the user is being allowed to **define policy**. They can submit a very broad pattern to match every record. This is an **authorization** flaw even if the engine does not suffer from ReDoS.

Tenant/ACL policies must be enforced by the backend **before and independently** of user-selected filters.

## 14. Data-filtering DSL: bounding semantics and cost

Example of a typed filter contract:

~~~json
{
  "all": [
    {"field": "status", "op": "eq", "value": "paid"},
    {"field": "reference", "op": "starts_with", "value": "INV-"}
  ],
  "limit": 50
}
~~~

The backend must verify:

- `field` belongs to the allowlist of filterable fields and matches actor permissions.
- `op` is an allowed enum for **that field type**.
- `value` has the correct type/domain/length.
- `all`, `any`, and logical nesting are bounded in **depth and node count**.
- `limit` is a bounded number with defined pagination.
- Tenant/owner/ACL predicates are enforced by the server and cannot be OR-overwritten by the client.
- An appropriate query builder is used; do not concatenate raw fields/operators/values into SQL or regex source.

### 14.1. Python evaluator example without eval or regex

~~~python
ALLOWED_STATUSES = {"pending", "paid", "cancelled"}

def evaluate_public_filter(rule: dict, record: dict) -> bool:
    if type(rule) is not dict or set(rule) != {"field", "op", "value"}:
        raise ValueError("Invalid filter schema")

    field = rule["field"]
    op = rule["op"]
    value = rule["value"]

    if field == "status" and op == "eq":
        if type(value) is not str or value not in ALLOWED_STATUSES:
            raise ValueError("Invalid status")
        return record["status"] == value

    if field == "reference" and op == "starts_with":
        if type(value) is not str or not (1 <= len(value) <= 32):
            raise ValueError("Invalid prefix")
        return record["reference"].startswith(value)

    raise ValueError("Unsupported field/operator")
~~~

This function illustrates **a single predicate**. It accepts no regex source, builds no dynamic patterns, and does not traverse arbitrary object graphs. In production, `record` must come from an **already authorized** dataset; do not use the evaluator as a substitute for authorization.

### 14.2. Avoid filtering data in the wrong order

Do not do:

~~~text
Load all orders across the entire system
  -> apply user regex in memory
  -> take 50 results
  -> try checking tenant at the end
~~~

Better:

~~~text
Authenticate actor
  -> scope query by tenant/ACL
  -> apply typed filters and limits
  -> paginate/return authorized data
~~~

Preventing ReDoS does not fix cross-tenant data exposure.

## 15. When raw regex is genuinely required: a controlled product model

There are legitimate tools: SIEM log search, code search, data-quality rules, text analytics, or admin-managed filters. For these, regex support must be treated as **a feature with explicit permissions and a resource budget**.

### 15.1. Authorizing by operation and data scope

- **Who may author regexes?** End users, analysts, or admins?
- **Who may execute them?** Is approval required for saved regex rules?
- **What data may be scanned?** Only logs/records within the actor's tenant/role.
- **What is the regex used for?** Ordinary search differs from policy/alerting/automation.
- **Do results have side effects?** A rule might trigger jobs, notifications, or data exports.
- **Who can edit/approve scheduled rules?** Keep revisions and audit trails.

A user permitted to *view text* does not automatically have permission to *author an expensive regex running system-wide*.

### 15.2. Concrete pattern contract

For example, if there is a `regex_pattern` field, publish:

- Supported regex flavor/engine.
- Maximum pattern length (bytes/code points).
- Allowed flags.
- Unsupported constructs (when using a restricted engine).
- Max haystack bytes per item.
- Max items per query and max matches/result bytes.
- Timeout/budget and error codes returned when limits are exceeded.
- Call frequency, concurrency, and saved-rule schedule.
- Semantics for Unicode, case-insensitivity, anchors, and multiline.

**Do not try to build a generic "regex sanitizer" simply by stripping a few characters.** Regex syntax has many representations; if a subset is required, **parse/validate the AST or use an engine that natively supports only a restricted syntax set**.

## 16. Flags and modes can change both results and resources

Flags are not decorative. Depending on the engine, they can:

- Enable case-insensitive matching.
- Change `^`/`$` in multiline mode.
- Allow `.` to match newlines (dotAll/singleline).
- Change Unicode-aware matching.
- Enable verbose/comments mode.
- Enable global/sticky state in JavaScript.
- Affect how matches, groups, or input processing behave.

### 16.1. Do not accept arbitrary raw flags

~~~json
{"pattern": "some text", "flags": "anything"}
~~~

Better:

~~~json
{
  "mode": "advanced_regex",
  "pattern": "^[A-Z0-9_-]{1,20}$",
  "case_insensitive": false
}
~~~

The server maps booleans/enums to an approved set of flags. If the regex engine does not support a flag, return an explicit error rather than silently changing semantics.

### 16.2. The difference between match and search

- **Full match:** the entire string must match the pattern.
- **Search:** finds a substring at any position.
- **Prefix match:** matches from the start.
- **Global iteration:** finds multiple matches and can generate very large result sets.

A regex `[0-9]+` may be valid for "find digits in text", but invalid for verifying that **an entire ID contains only digits** if the API uses `search` instead of `fullmatch`.

**Do not use regex search as proof of full-string validation when business logic requires complete validation.**

## 17. Escaping input alone does not replace reviewing the overall pattern

A piece of text processed by `re.escape` or `RegExp.escape` may not carry regex syntax itself, yet the surrounding pattern can still be complex.

For example, a developer has a construct already prone to backtracking and concatenates an escaped literal into another branch. **Escaping only guarantees the user segment does not become meta-syntax**; it does not confer linear-time guarantees on the whole pattern.

### 17.1. Escaping is not a sanitizer for regex authoring

If the product lets users **intentionally write regexes**, escaping the entire pattern breaks the feature: symbols like `[]`, `+`, `|` will be treated as literals. Instead of "sanitizing raw patterns", enforce **permissions + restricted syntax/engine + quotas**.

### 17.2. Do not double-escape

A string with backslashes may pass through JSON decoding before reaching the regex compiler. If the application escapes on the frontend and escapes again on the backend, the actual pattern may search for literal backslashes instead of the intended character.

Define a clear **input contract**: the client sends text data; the server escapes only at the regex sink when needed. Avoid storing "pre-escaped strings for all regex engines" in the database.

## 18. Timeouts: understand the limits of each runtime

"Setting a timeout on regex" sounds simple, but not every API provides **reliable cancellation** for a match backtracking on the same thread.

### 18.1. Python re

Python's `re` does not provide a standard per-search timeout in its common API. Imposing an HTTP request time limit at an outer layer may not immediately stop a CPU-bound regex match running in that process/thread.

When untrusted patterns must be handled with a potentially backtracking engine:

- Prefer switching to an engine with suitable complexity characteristics.
- If a backtracking regex must be used, consider an **isolated worker process** with a wall-clock deadline and process kill mechanism.
- Limit CPU/memory, match count, pattern/text sizes, and concurrency.
- Avoid leaving regexes running in the main process after a request times out.

Some third-party libraries outside the stdlib have timeout APIs, though semantics and versions must be verified; **do not assume `re.search` has a timeout by default**.

### 18.2. JavaScript / Node.js

`RegExp.test` or `String.match` is usually synchronous; `Promise.race` with a timer **does not necessarily interrupt a regex evaluation occupying the event loop**.

For risky user-authored regexes, use an engine with suitable time bounds or **isolate into a Worker Thread / process** that can be terminated by a supervisor independent of the blocked thread. Depending on workload and required isolation level, **process isolation** provides clearer CPU/memory limits than a worker thread in the same process.

### 18.3. Java

Simply running `Pattern.matcher(...).matches()` inside a `Future` and calling `cancel(true)` **does not guarantee** the matcher will stop immediately if it does not observe interrupts as expected. A stuck thread can continue consuming CPU after the caller returns a timeout.

Use an appropriate engine or a **process/job boundary that can be reliably terminated**. In high-request systems, avoid spawning unbounded threads just to wrap timeouts.

### 18.4. Timeout is defense in depth

Even when a timeout genuinely stops work, many concurrent requests hitting the timeout can saturate the pool. You must enforce **rate limits, queue caps, concurrency caps, resource limits, and monitoring**.

## 19. Limit pattern, input, and output simultaneously

An effective policy requires multiple layers of limits:

| Limit | What does it protect? | Notes |
| --- | --- | --- |
| Pattern bytes | Compile/memory explosion, pattern abuse | Does not guarantee fast match time |
| Number of groups | Capture allocation/output | Depends on engine capabilities |
| Repetition/AST depth | Unwanted constructs | Requires appropriate parser/engine |
| Input/haystack bytes | Bounds each match | Insufficient if pattern is exponential |
| Records scanned | Total match calls | Apply tenant/ACL before scanning |
| Max matches | Oversized results | With global search, prevents empty-match loops |
| Output bytes | Serialization/storage/network | Truncate per contract |
| Wall-clock deadline | Stops long-running tasks | Requires real cancellation |
| CPU/memory | Protects worker nodes | Process/container quotas |
| Concurrency/rate | Blocks many simultaneous jobs | Per actor/tenant/IP as appropriate |
| Saved rules | Reduces unbounded automated runs | Review and limit schedules |

There is no universal "50 regex characters is safe" threshold for every engine. Choose limits based on functionality, real benchmarks, and resource budgets; **evaluating pattern complexity and controlling operation scope** are essential prerequisites.

### 19.1. Be careful with capture groups

If a pattern has many groups and the application returns all captures across many matches, the response can grow large even when matching is fast. Limit group count, match count, size per capture, and output size. If only a boolean filter is needed, **do not collect unnecessary captures**.

### 19.2. Empty matches and global iteration

A pattern can match the **empty string**. A hand-written loop finding multiple matches without ensuring the cursor advances can enter an infinite loop. Use maintained iteration APIs, test zero-length matches, and cap the number of results.

## 20. Regex in databases and search engines

A record-filtering API may push regex down to the database:

~~~json
{"field": "name", "regex": "^invoice.*"}
~~~

Risks can include:

- The database-side matcher has different complexity than the backend.
- The pattern allows bypassing business filter semantics.
- Indexes are unused or the query scans too many records.
- Queries from one tenant degrade performance for other tenants.
- Regex flags/options are not governed by policy.
- The database query layer has its own grammar beyond regex.

### 20.1. SQL parameters do not automatically "escape regex"

Suppose the backend passes a user pattern as a **bound SQL parameter** to a database regex operator. That can prevent **SQL injection**, yet **the regex engine still treats the parameter as regex source** because the API invokes regex semantics.

**SQL parameterization protects SQL syntax; regex pattern policy protects regex syntax and ReDoS.** They are two separate layers.

### 20.2. Do not let users swap query operators

For document databases, accepting raw filter objects can introduce NoSQL injection **beyond** regex concerns. Construct typed filters from field/operator allowlists and bind values via the corresponding API. Do not hand objects with arbitrary operators directly to the database driver.

### 20.3. Query timeout does not replace resource policy

Database statement timeouts, query budgets, and scan limits are helpful, but they do not replace **index selection, pattern complexity, tenant scope**, and concurrency controls. Evaluate the regex features supported by the database server rather than assuming parity with Python or JavaScript.

## 21. Regex in security validation and access control

Regex is sometimes used to validate emails, usernames, filenames, routes, or policies.

### 21.1. "Matches" does not mean properly validated

A pattern that only searches for a substring can accept a long input containing a valid segment in the middle. When full-string validation is required, use a **full-match API** or anchors with exact semantics.

Python:

~~~python
import re

USERNAME = re.compile(r"[A-Za-z0-9_]{3,24}")

def valid_username(value: object) -> bool:
    return (
        type(value) is str
        and USERNAME.fullmatch(value) is not None
    )
~~~

The pattern is code-controlled, and input length is bounded by the fullmatch pattern. In production, you still need consistent Unicode normalization, uniqueness, reserved names, and business authorization.

### 21.2. Do not grant clients the power to alter validation rules

If a client sends a pattern to "validate their own coupon code", they can choose a regex matching all codes. Even a linear-time regex engine does not prevent this logic flaw.

Distinguish **user-configured presentation/search filters** from **server-enforced validation/authorization policy**.

### 21.3. Regex in WAFs and routing

A pattern used in a security gateway, API routing, or firewall rule has broad impact. Only authorized admins should modify it, with review/versioning, rollback, staged rollout, and cost testing. Never let request data dictate policy source.

## 22. Unicode, normalization, and regex semantics

Regex can interact with Unicode in multiple ways:

- `\w`, `\d`, and `\s` definitions vary by regex flavor, flags, or locale.
- Case-insensitive matching is not uniform across all languages.
- A character appearing as one glyph can be composed of multiple code points.
- NFC/NFKC normalization can alter the string being matched.
- Different engines handle grapheme clusters/Unicode properties differently.
- `.`, anchors, and newline definitions change with flags and flavors.

### 22.1. Do not copy the same regex across every engine

A JavaScript regex may not share the same syntax/semantics as Python `re`, Java `Pattern`, PostgreSQL regex, or RE2. If both frontend and backend validate, **the backend must be the final authority**, using contracts and tests tailored to the actual engine.

### 22.2. Normalize before checking if business logic requires it

If the application specifies that user codes must be in NFC, normalize data **according to the published policy**, then validate/match the exact value that will be stored/used. Do not validate one representation and process a different one later.

Normalization is not a "ReDoS patch": a bad pattern can still behave badly on normalized strings.

### 22.3. Casefold and substring as an alternative to regex

When the requirement is case-insensitive literal search, `casefold` or a language-aware search index may fit. However, casefolding can change string length, so do not use offsets returned on transformed text as indices into raw text without proper mapping.

## 23. Second-order regex injection from databases or configuration

A data flow might look like:

~~~text
User creates a saved search rule
   -> API saves "pattern" using prepared SQL
   -> Background job reads DB
   -> re.compile(pattern)
   -> scans all logs on schedule
   -> alert / export
~~~

Although prepared SQL protects **the query at save time**, `pattern` remains an **untrusted regex source** in the later job. This is **second-order injection**: stored data is evaluated as syntax at a different point in time.

### 23.1. When storing user-written rules

- Include a `mode` field distinguishing literal vs. regex.
- Verify **who is authorized to create and run** the rule.
- Record version/owner/tenant; never execute another tenant's rule.
- Validate pattern length/syntax/flags per the supported engine.
- Limit scheduler frequency, data scope, and execution budget.
- Provide pause/rollback/delete controls.
- Revalidate if the engine/runtime/permissions change.
- Log audit metadata and compile errors safely without logging raw secrets.

### 23.2. AI-generated content is also untrusted input

If an LLM is asked to generate a regex to filter emails/logs, the returned pattern is **not automatically trustworthy**. Even if it appears "system-generated", it must pass through the same **restricted pattern policy, resource limits, authorization, and approval** before execution. Prompt instructions do not replace technical controls.

## 24. Safe testing: no machine-hanging payloads needed

The goal of testing is to prove proper trust boundaries and resource controls, **without running inputs that force the engine into excessive CPU consumption**.

### 24.1. Key test matrix

| Scenario | Illustrative input | Expectation |
| --- | --- | --- |
| Literal with dot | `report.csv` | Dot is not a wildcard |
| Literal with parentheses | `report(2026)` | Parentheses are not regex groups |
| Literal with asterisk | `price*` | Does not become a quantifier |
| Literal with backslash | `a\b` | Round-trips accurately per contract |
| Raw regex on literal API | `.*` | Treated as text or rejected for mode mismatch |
| Disallowed regex flag | Unapproved `g`/`y` | Rejected |
| Syntactically invalid pattern | `([` | Returns controlled error |
| Overlong pattern | Exceeds cap | Rejected before compile |
| Overlong text | Exceeds cap | Rejected/bounded scan |
| Nested quantifiers pattern | `(a+)+$` | Does not run in unrestricted backtracking path |
| Fullmatch vs. search | `abc` in `xabcx` | Whole-string validation must reject |
| Empty match | Pattern matching `""` | Iterator advances/bounded |
| Unicode | Vietnamese, emoji, combining marks | Semantics match contract |
| User-authored regex | Unauthorized actor | Rejected before compile/run |
| Tenant scope | Actor A queries tenant B data | Does not scan/return B's data |
| Database regex | User source via parameter | Must still enforce regex policy |
| Saved regex rule | DB/queue job | Revalidate permissions/budget on execution |
| Timeout | Job exceeds simulated deadline | Real cancellation/worker cleanup |
| Output limits | Many matches/captures | Bounded output |
| Observability | Rejected pattern | Logs code/metadata without log injection |
| Engine upgrade | Regex parser version changes | Regression tests/flavor contract |

### 24.2. Avoid running ReDoS benchmarks directly in shared CI

A test like "bad pattern must time out" that runs a backtracking matcher directly on large input can **hang CI**, especially if the timeout wrapper cannot kill the matcher.

Instead:

1. Test syntax/allowlists **before compilation**.
2. Test pattern size/text size quotas.
3. Test rejection of policy-forbidden constructs.
4. Test with **very short strings** to prove semantics.
5. Use a **fake worker/mock job** to test timeout/cancellation control flow.
6. If complexity benchmarking is needed, run it in an **isolated, resource-capped environment** with explicit kill mechanisms and approved test inputs.

## 25. Python unit test: literals do not become regex

Pytest example:

~~~python
import pytest
import re

def exact_literal_match(value: str, literal: str) -> bool:
    if type(value) is not str or len(value) > 256:
        raise ValueError("Invalid candidate")
    if type(literal) is not str or not (1 <= len(literal) <= 80):
        raise ValueError("Invalid literal")

    # If only equality is needed, no regex is required.
    return value == literal

def regex_literal_match(value: str, literal: str) -> bool:
    if type(value) is not str or len(value) > 256:
        raise ValueError("Invalid candidate")
    if type(literal) is not str or not (1 <= len(literal) <= 80):
        raise ValueError("Invalid literal")

    pattern = re.compile(re.escape(literal))
    return pattern.fullmatch(value) is not None

@pytest.mark.parametrize("literal", [
    "report(2026).csv",
    "price*",
    "a+b",
    "name[1]",
    "x|y",
    r"path\item",
])
def test_metacharacters_are_literal(literal):
    assert exact_literal_match(literal, literal)
    assert regex_literal_match(literal, literal)

def test_wildcard_does_not_match_other_text():
    assert not regex_literal_match("anything", ".*")

def test_candidate_must_match_fully():
    assert not regex_literal_match("prefix-abc-suffix", "abc")

def test_limits_are_enforced():
    with pytest.raises(ValueError):
        regex_literal_match("ok", "x" * 81)
    with pytest.raises(ValueError):
        regex_literal_match("x" * 257, "x")
~~~

**Purpose:** the tests verify **literal semantics** and input lengths. They do not prove another API allowing raw regex is safe; you must audit **all `re.compile`/`re.search` call sites** where source may originate from users.

### 25.1. Do not use `re.escape` to "validate" user-written regexes

If the feature requires user-authored regex, the tests above only apply to **literal mode**, not advanced regex mode. The two modes must have **separate API contracts and tests**.

## 26. JavaScript test: preserving semantics and flags

A simple test for `RegExp.escape` on a supported runtime:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

function matchesLiteral(candidate, literal) {
  if (typeof candidate !== "string" || candidate.length > 256 ||
      typeof literal !== "string" ||
      literal.length < 1 || literal.length > 80) {
    throw new Error("Invalid arguments");
  }

  // No regex needed if only checking equality.
  return candidate === literal;
}

test("regex-like input is treated as data", () => {
  assert.equal(matchesLiteral("report.*", "report.*"), true);
  assert.equal(matchesLiteral("report123", "report.*"), false);
  assert.equal(matchesLiteral("a+b", "a+b"), true);
});

test("search term bounds are enforced", () => {
  assert.throws(() => matchesLiteral("abc", "x".repeat(81)));
});

test("global flag has stateful test semantics", () => {
  const re = /a/g;
  assert.equal(re.test("a"), true);
  assert.equal(re.test("a"), false);
});
~~~

The third test reminds us that a `RegExp` with `g` can return different results across calls due to `lastIndex`. Do not reuse a global regex by default for boolean filtering across records.

### 26.1. When integration testing a search API

- Send `"report.*"` in **literal mode**; verify it does not match `report123`.
- Send invalid `mode`/`flags`; endpoint returns a controlled 4xx error.
- Send a raw regex to an endpoint supporting only literal mode; it must be treated as literal or rejected per contract, never silently evaluated as regex.
- An actor lacking regex-authoring permission cannot compile patterns.
- Cross-tenant records never appear in the matching dataset or output.
- Measure query duration, scanned count, match count, and worker cancellation in the test environment.

## 27. Case study: multi-tenant log search

A monitoring platform allows each tenant to search by `user_agent`, `message`, and `request_id`.

### 27.1. Initial design

API:

~~~json
{
  "pattern": "ERROR.*",
  "scope": "all_logs"
}
~~~

Backend:

~~~python
# ANTI-PATTERN: unbounded user pattern and overly broad scope.
pattern = re.compile(request_body["pattern"])
for event in all_system_logs:
    if pattern.search(event["message"]):
        results.append(event)
~~~

Issues:

1. Users are not separated from **regex syntax**.
2. Dangerous patterns can monopolize CPU on long log messages.
3. Scanning `all_system_logs` before checking tenant/role permissions is a critical flaw.
4. Uncapped results can exhaust RAM/response bytes.
5. A saved search job can re-run an expensive pattern repeatedly.
6. If log messages flow downstream into HTML/CSV, XSS/CSV injection risks also arise at downstream sinks.

### 27.2. Redesign: literal search as default

Client:

~~~json
{
  "mode": "literal",
  "field": "message",
  "value": "ERROR.*",
  "limit": 50
}
~~~

Backend:

1. Authenticate actor and determine tenant/roles.
2. Select log records already scoped by ACL/tenant.
3. Validate `field` against allowlist.
4. Validate `value` type/length; treat as **literal text**.
5. Use an appropriate search/index API instead of regex, with query/time/scan budgets.
6. Bound result count and paginate.
7. Log audit metadata without recording full patterns or secrets unnecessarily.
8. Return JSON output; UI renders messages via safe text binding.

### 27.3. Advanced regex for analysts

If the product still requires advanced regex:

~~~json
{
  "mode": "advanced_regex",
  "field": "message",
  "pattern": "ERROR[0-9]{2}",
  "flags": ["case_insensitive"],
  "limit": 50
}
~~~

Additional controls:

- Check the backend-managed `LOG_REGEX_SEARCH` role.
- Restrict fields and dataset scope.
- Publish the regex flavor and reject unsupported patterns.
- Use an engine that avoids exponential backtracking when appropriate.
- Bound pattern size, text size, records scanned, matches, and concurrency.
- Enforce deadlines that actually terminate the task, not merely return an HTTP timeout.
- Saved rules require owner, version, review, and scheduler quotas.
- Monitor CPU, duration, rejection reasons, and queue pressure.
- Retest after upgrading the engine, DB, or changing proxies/collectors.

### 27.4. Acceptance criteria

- Literal text containing `.` or `*` does not act as a wildcard.
- Invalid regex mode/flags are rejected.
- Users without advanced-mode permissions cannot compile raw regexes.
- Tenant A cannot scan Tenant B's data.
- Long inputs/patterns do not enter the matcher outside budget.
- Workers exceeding deadlines are genuinely terminated.
- Result count and output size are bounded.
- Raw search strings are not logged as trusted event metadata.
- HTML/CSV exports handle log data appropriately for their sinks.

## 28. Common misconceptions

**"Regex isn't a programming language, so there's no injection."** No. Regex has control syntax; when user literals become pattern source, semantics are altered.

**"Just using `re.escape` eliminates ReDoS."** No. `re.escape` keeps one segment literal, but surrounding fixed patterns, input size, and total match counts can still incur heavy costs.

**"Code-authored patterns can't have ReDoS."** False. Developer-written backtracking patterns can still be slowed down by attacker-controlled input.

**"Just block `(a+)+`."** Insufficient. Many ambiguous structures exist and depend on the engine; denylisting a few fragments offers no complexity guarantee.

**"Regexes shorter than 100 characters are safe."** Incorrect. A short pattern can still trigger exponential backtracking; a pattern size cap is only one layer.

**"With an HTTP timeout, the matcher definitely stops."** No. A timeout response does not always interrupt a synchronous regex running on CPU.

**"`Promise.race` cancels `RegExp.test`."** Not necessarily. If the regex blocks the event loop, the timer/Promise cannot interrupt the synchronous operation.

**"Java `Future.cancel(true)` always interrupts `Pattern.matcher`."** Not guaranteed. Real interrupt/cancellation behavior or a process boundary must be evaluated.

**"Using RE2 means no limits are needed."** No. RE2 curbs catastrophic backtracking for supported syntax, yet compilation/memory, data scanning, and output still carry costs.

**"SQL parameter binding makes regex queries safe."** It protects SQL grammar, not the regex engine invoked by the DB to match the parameter.

**"With anchors, every regex is linear."** No. Anchors can reduce tested positions but do not remove nested ambiguous backtracking inside.

**"Blocking raw regex in the UI is enough."** No. The API can be called directly, or saved patterns from DB/queue/AI can enter the matcher later.

**"A user permitted to read logs can run any regex across all logs."** No. Pattern authoring, scan cost, and tenant scope are separate permissions.

**"Regex escaping and replacement escaping are the same."** No. Python `re.escape`/Java `Pattern.quote` are for patterns; replacement strings have their own grammar.

**"A regex that runs fast on one small test is definitely safe."** No. Complexity can surge sharply on long or near-match inputs.

**"Frontend and backend regex engines are identical."** Not necessarily. Syntax, Unicode, flags, and matching algorithms differ across runtimes.

## 29. Code review checklist: user-controlled regex

1. Is user input **literal text** or intentionally regex authoring?
2. Does the API explicitly specify `mode` and contract, or does it invoke regex silently?
3. Does anywhere pass request/DB/webhook/AI output directly into `re.compile`, `RegExp`, `Pattern.compile`, PCRE, or a DB regex API?
4. Is user text concatenated into a pattern **without engine-appropriate escaping**?
5. Can regex be dropped in favor of exact/contains/prefix/enum/typed DSL?
6. When literal escaping is needed, are proper APIs like `re.escape`, `RegExp.escape`, `Pattern.quote` used?
7. Have fixed patterns surrounding input been reviewed for ReDoS and semantics?
8. Is pattern escaping confused with replacement escaping (`Matcher.quoteReplacement`, callable replacement)?
9. Can users control flags or match/search/global modes without an allowlist?
10. Is `fullmatch` used for whole-string validation instead of accidental search?
11. Which engine actually compiles/matches? Can RE2/linear-time engines be used if features are supported?
12. If backtracking, have nested quantifiers/overlapping alternatives/lookarounds/backrefs been evaluated?
13. Are pattern bytes, input bytes, groups, match counts, scanned records, and output bounded?
14. Do timeouts **actually stop** the matcher/job, or merely stop the request/Promise?
15. Are there isolation/process quotas/rate/concurrency controls for user-authored patterns?
16. Is tenant/ACL scope enforced **before matching**, rather than letting regex decide authorization?
17. Do saved rules from DB have owner/version/approval and runtime revalidation?
18. Do regexes in SQL/NoSQL/search engines have policies beyond parameter binding?
19. Are Unicode/case/normalization and backend/frontend flavors consistent?
20. Do tests cover invalid syntax, metacharacter literals, empty matches, flags, huge output, and cross-tenant isolation?
21. Is resource behavior tested in an isolated environment without stressing shared/production CI?
22. Do pattern error logs avoid containing secrets or creating log injection?
23. Are results sent to HTML/CSV/template/shell/AI protected at the new sink?
24. After runtime/regex library/DB upgrades, are environment-specific regression tests run?

## 30. Practice exercises

### Exercise 1 — Separating literals from regex

An endpoint receives `"report(2026).csv"` and calls `re.compile(user_query)`.

**Task:** identify the data-to-pattern boundary; fix using substring/equality or `re.escape` if regex is mandatory. Write tests with `.`, `(`, `)`, and `*`.

### Exercise 2 — ReDoS without a user pattern

A developer uses `^(a+)+$` to validate a field, while the user only sends the field value.

**Task:** explain why ReDoS still happens on a backtracking engine, analyze the nested quantifier cause, and propose a simpler pattern plus input limits. Do not run stress tests.

### Exercise 3 — Regex timeout is not work cancellation

A Node.js endpoint uses `Promise.race([doRegexSync(), timeoutPromise])` with a synchronous regex.

**Task:** explain why the event loop can remain blocked; propose an engine with suitable time bounds or a worker/process with a watchdog and resource quotas.

### Exercise 4 — Saved search rule

A user creates a regex and stores it in a DB via prepared SQL. A cron job reads the pattern to scan logs every minute.

**Task:** analyze second-order regex injection, author/run permissions, scheduler quotas, runtime revalidation, tenant scope, and cancellation.

### Exercise 5 — SQL regex operator

A SQL query has a parameter containing a user-supplied regex. SQL injection is blocked via bound parameters.

**Task:** explain why regex injection or ReDoS can still exist; propose syntax/cost policies and index/query planning controls.

### Exercise 6 — Replacement string

A text replacement feature accepts both `pattern` and `replacement`.

**Task:** distinguish regex pattern grammar from replacement template grammar. Use Java `Matcher.quoteReplacement` or Python callable replacement when `replacement` is strictly data.

### Exercise 7 — Multi-tenant API

A log-search API lets users write raw regexes and scans all logs before filtering by tenant.

**Task:** redesign the flow as authenticate → tenant/ACL scope → typed filter/regex permission → bounded match → pagination; specify tests proving out-of-scope data is never scanned.

## 31. Summary

**User-controlled regex** is a critical security boundary because a pattern is not ordinary text: it is **source code for a language** with control syntax and execution costs governed by engine and input. When a feature only requires **literal search**, prefer string operations or escape input according to **the exact regex engine and usage context**. When a product intentionally permits regex authoring, treat it as a capability requiring **permissions, declared flavor, syntax restrictions, and a resource budget**.

**ReDoS** can arise from user-entered patterns or developer-written patterns with attacker-controlled input. Defense requires combining complexity review, engines avoiding catastrophic backtracking where suitable, limits on patterns/text/output, limits on records/concurrency, deadlines **with real cancellation**, isolation, and operational monitoring. Regex escaping **does not** replace complexity review; an HTTP timeout **does not** replace process cancellation; a linear-time regex engine **does not** replace quotas and authorization.

The guiding principle throughout the injection prevention module is **separating data from syntax and enforcing permissions at every sink**. A string safely stored via SQL parameter binding is not automatically trustworthy when compiled into a regex; a safely regex-filtered search result still needs protection when flowing into HTML, CSV, logs, templates, shell, or AI systems.
