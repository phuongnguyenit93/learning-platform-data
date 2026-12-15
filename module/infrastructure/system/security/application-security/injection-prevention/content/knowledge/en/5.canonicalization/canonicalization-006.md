# Case Normalization: Uppercase and Lowercase Normalization in Injection Prevention

## 1. What Is Case Normalization?

**Case normalization** is the process of converting uppercase, lowercase, or casing variants into a **consistent comparison convention** so the application interprets two inputs according to a field's intended policy. For example, an API may specify that `sort=NEWEST`, `sort=Newest`, and `sort=newest` carry the same meaning for selecting sort order. The server can then convert these values to the canonical key `newest` before checking against the allowed set.

However, **not every field should be compared case-insensitively**. Passwords, digital signatures, API tokens, paths on case-sensitive filesystems, XML element names, or identifiers issued by external systems may require exact character-by-character or byte-by-byte matching. Automatically lowercasing every input can alter data meaning, cause identity confusion, and create discrepancies across processing layers.

In the **Canonicalization** chapter, case normalization is a key step when establishing a **consistent representation** prior to input validation. This lesson belongs to module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, covering injection when untrusted data is interpreted as SQL/NoSQL, OS commands, LDAP, XPath, templates, HTML/JavaScript (XSS), or LLM instructions (prompt injection), alongside parameterization, output encoding, testing, and context-specific defenses.

**Core takeaway:** Case normalization ensures layers interpret values under the same policy; **it does not by itself make data safe to concatenate into commands or execution syntax**.

### Learning Objectives

After studying this lesson, readers can:

1. Distinguish lowercasing/uppercasing, Unicode case folding, Unicode normalization, and collation.
2. Choose case-sensitive or case-insensitive policies per field type.
3. Spot mismatches among validation, authorization, and the final interpreter.
4. Implement allowlist examples for query-controlling enums and Unicode comparison keys for identifiers.
5. Design tests covering non-ASCII characters, post-normalization length changes, Vietnamese diacritics, duplicate parameters, and interactions with injection sinks.

## 2. Why Is Case Normalization a Security Decision?

Consider an API receiving a `sort` field to select result ordering:

```text
GET /tickets?sort=NEWEST
```

The application has two valid policy options:

- **Case-sensitive:** only `newest` is accepted; `NEWEST` is rejected.
- **ASCII case-insensitive:** `NEWEST` is converted to `newest` and checked against an allowlist.

Both can be safe if **explicitly specified and consistently enforced**. Flaws occur when one layer checks `sort` under one policy while the execution layer uses raw input or compares under a different policy.

Example of logic prone to mismatch:

```python
# Do not do this: validating one version and using another.
if raw_sort.lower() in {"newest", "oldest"}:
    sql = "SELECT id FROM tickets ORDER BY " + raw_sort
```

This snippet has an even more severe flaw: `raw_sort` is concatenated directly into **SQL syntax**. Even when `lower()` works properly, validating one representation while passing another to the sink makes protection fragile. The right approach is mapping the verified selection key to a **server-controlled fixed SQL expression**.

### Common Causal Chain

```mermaid
flowchart TD
    A["Input from request, file, or external service"] --> B["Parsing and decoding"]
    B --> C["Per-field case normalization per policy"]
    C --> D["Validation / allowlist / authorization check"]
    D --> E["Verified internal value"]
    E --> F["SQL parameter, query builder, DOM API, or command arguments"]
    F --> G["Engine executes controlled structure"]
    B --> X["Flaw: downstream reuses raw input"]
    X --> Y["Interpretation mismatch / sink injection"]
```

This is a general flow, not a requirement that every value be lowercased. Before normalizing, know the **field type and expected policy**; after validation, pass a verified value or dedicated internal type to avoid accidentally reverting to raw input.

## 3. Distinguishing Easily Confused Concepts

| Concept | What Does It Do? | What Must Not Be Assumed |
| --- | --- | --- |
| **Lowercasing** | Converts uppercase letters to lowercase per library rules | Does not guarantee all equivalent spellings yield the same string |
| **Uppercasing** | Converts lowercase letters to uppercase | Not always reversible back to the original string |
| **Unicode case folding** | Produces a case-insensitive comparison form using default Unicode mappings | Not a complete language/locale-specific comparison rule |
| **Unicode NFC/NFD** | Handles canonically equivalent character representations | Does not convert uppercase to lowercase |
| **Unicode NFKC/NFKD** | Compatibility normalization; can collapse characters with compatible appearance/meaning | Can erase business-meaningful distinctions |
| **Collation** | Sorting/comparison rules in a DB or library | May differ from `lower()`/`casefold()` in application code |
| **Encoding/escaping** | Represents characters safely for a target grammar, e.g., HTML output encoding | Not equivalent to case normalization and does not replace binding |

For **business command codes** using ASCII only, lowercasing is usually simple and predictable. For personal names, display names, or Unicode identifiers, carefully consider Unicode normalization, case folding, locale, and how data is stored and compared.

### 3.1. How Does `lower()` Differ from `casefold()`?

Python provides both:

```python
print("ADMIN".lower())       # admin
print("ADMIN".casefold())    # admin

print("Straße".lower())      # straße
print("Straße".casefold())   # strasse

print("Σ".lower())           # σ
print("ς".casefold())        # σ
```

`str.casefold()` is designed for **case-insensitive Unicode comparison** under default mappings and can expand one character into multiple characters. For instance, German `ß` case-folds to `ss`. Therefore, checking length or byte limits **only on raw input** may no longer hold after canonicalization.

`casefold()` does not solve all language rules. Nor does it turn characters from **different scripts that look alike** into the same character.

### 3.2. Unicode Normalization Is Not Case Normalization

The same accented letter can have multiple Unicode representations. For example, `é` can be a single code point `U+00E9` or `e` + combining acute accent `U+0301`:

```python
import unicodedata

precomposed = "é"
decomposed = "e\u0301"

print(precomposed == decomposed)  # False: different code points
print(
    unicodedata.normalize("NFC", precomposed)
    == unicodedata.normalize("NFC", decomposed)
)  # True
```

**NFC** is often a sound choice when unifying canonically equivalent strings while preserving compatibility distinctions. **NFKC** transforms more aggressively; for instance, certain typographic variants or fullwidth characters map to compatible forms. Do not apply NFKC unconditionally to all identifiers or display content.

A Unicode comparison key may need to **combine normalization and case folding**. Order, policy, and Unicode version must remain consistent across key creation, lookup, storage, and uniqueness constraints.

### 3.3. Locale and Natural Languages

User casing conventions do not always match default Unicode algorithms:

```python
print("I".lower())   # i under Python's default Unicode mapping
print("İ".lower())   # i + U+0307 (combining dot above)
print("ı".upper())   # I
```

In Turkish, `I/ı` and `İ/i` form two language-specific uppercase/lowercase pairs. When **language-specific comparison** is required, use libraries supporting the appropriate locale/collation and test with real data in that language. Never assume `toLowerCase()` in every runtime matches a locale-aware text comparator.

### 3.4. Lookalike Characters Are Not Necessarily Equal

```text
admin
аdmin
```

The two strings look almost identical, yet the first letter on the second line is **Cyrillic `а`**, not Latin `a`. Lowercasing or case folding does not merge those two characters into one.

This is a **Unicode confusables/homograph** issue, separate from case normalization. For sensitive identifiers, you may need script policies, mixed-script restrictions, visual-confusion detection, and controlled registration workflows. Never silently substitute lookalike characters based on appearance and treat the result as an official identity key.

## 4. Choosing Policies per Data Type

Do not write a single `normalize_everything()` function and apply it system-wide.

| Field Type | Typically Suitable Policy | Rationale |
| --- | --- | --- |
| Technical enums such as `sort=newest`, `status=open` | Exact match or ASCII lower + allowlist | Finite set of values; no complex linguistic rules needed |
| Usernames supporting Unicode | Explicitly defined Unicode comparison key; also store display form | Prevents duplicate registrations under a case-insensitive policy |
| Display names, posts, descriptions | Preserve content for display; create a separate search key if needed | Altering case can corrupt intended spelling |
| Passwords, API keys, signatures/MACs, nonces | Compare per specification, usually exact match | Changing case alters secret or signature values |
| Email | Follow product and relevant service policy; never blindly lowercase entire address | Domain is case-insensitive; local-part rules depend on mail provider |
| DNS hostnames | Compare per DNS/IDNA rules | Domain names are generally case-insensitive; Unicode domains require IDNA |
| URL paths and query parameter names | Follow specific URI, router, and API rules | Paths/queries have no global rule allowing arbitrary case folding |
| Filenames and paths | Follow target filesystem and platform rules | Linux, Windows, and filesystem settings differ in case sensitivity |
| SQL identifiers and expressions | Rely on SQL dialect / server-generated identifiers | Engines fold or quote identifiers according to their own rules |

Distinguish **strings that compare equal** from **operations granted equal privileges**. For instance, `ALICE` and `alice` resolving to the same account is an identity-policy decision. Once the account is identified, enforce permissions on an **immutable internal ID**, never on display names or input casing.

## 5. Safe Implementation Pattern for Syntax-Controlling Enums

Common fields in injection prevention include `sort`, `direction`, `operation`, and `filterMode`. They should never carry arbitrary SQL, XPath, or command strings; instead, they should pick one of several behaviors declared by the application.

### 5.1. Python Example: Accepting Controlled ASCII Variants

```python
import re

SORT_OPTIONS = {
    "newest": "created_at DESC, id DESC",
    "oldest": "created_at ASC, id ASC",
    "title": "title ASC, id ASC",
}


def parse_sort(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("sort must be a string")
    if re.fullmatch(r"[A-Za-z]{1,12}", raw) is None:
        raise ValueError("sort has invalid characters or length")

    # Because input is restricted to ASCII, lower() behaves simply and predictably.
    sort_key = raw.lower()
    if sort_key not in SORT_OPTIONS:
        raise ValueError("Unsupported sort option")
    return sort_key


def list_tickets(conn, tenant_id: int, raw_sort: str):
    sort_key = parse_sort(raw_sort)
    order_sql = SORT_OPTIONS[sort_key]  # Strictly a server-controlled constant.
    query = (
        "SELECT id, title FROM tickets "
        f"WHERE tenant_id = ? ORDER BY {order_sql} LIMIT ?"
    )
    return conn.execute(query, (tenant_id, 50)).fetchall()
```

Processing flow:

1. Validate type and character set for the **API control key**.
2. Apply `lower()` under the defined **ASCII policy**.
3. Check the transformed key against the **allowlist**.
4. Use the validated key itself to look up a **fixed** SQL expression.
5. Pass `tenant_id` and `LIMIT` as **bound values**, never concatenating them into SQL.

If the product wants only exact lowercase `newest`, omit `lower()` and reject `NEWEST`. There is no security requirement to accept both casings; what matters is **a consistent contract**.

### 5.2. Why Not Use Normalization to “Scrub” SQL Injection?

The following code remains vulnerable:

```python
# Wrong: lower() does not separate data from SQL syntax.
email = request_email.lower()
sql = "SELECT id FROM users WHERE email = '" + email + "'"
rows = conn.execute(sql).fetchall()
```

Changing casing does not neutralize quotes, operators, comments, or target-language syntax. Even when an application restricts letters, character filtering cannot serve as the primary substitute for **parameterized queries**:

```python
rows = conn.execute(
    "SELECT id FROM users WHERE email = ?",
    (request_email,),
).fetchall()
```

If case-insensitive email lookup is desired, select **comparison rules appropriate to the data and DBMS**, such as a canonical search-key column, an appropriate collation, or a matching index. The value must still be bound.

## 6. Implementation Pattern for Unicode Identifiers

For Unicode usernames or text search keys, an organization may choose a **case-insensitive** policy. A simple example illustrating the principle:

```python
import unicodedata


def username_key(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("username must be text")
    if not (1 <= len(raw) <= 64):
        raise ValueError("username length is invalid")

    normalized = unicodedata.normalize("NFC", raw)
    folded = normalized.casefold()
    key = unicodedata.normalize("NFC", folded)

    # Case folding can increase code point or byte counts.
    if not (1 <= len(key) <= 128):
        raise ValueError("normalized username too long")
    if len(key.encode("utf-8")) > 384:
        raise ValueError("normalized username exceeds storage limit")

    return key


assert username_key("Straße") == username_key("STRASSE")
assert username_key("Élodie") == username_key("e\u0301lodie")
assert username_key("İ") != username_key("i")
```

**Limitations of this example:** this is an **illustrative application policy**, not a universal Unicode identifier standard for every product. A real registration policy must define allowed characters, whether mixed scripts are permitted, how whitespace/length/grapheme clusters are handled, how confusables are checked, and which locale rules must be preserved.

Additional notes:

- `len(str)` counts Python code points, **not user-perceived characters**; emojis or letters with combining marks can comprise multiple code points.
- NFC and case folding can alter code point or byte counts; validate both input form and storage key against appropriate limits.
- Case folding can map two originally distinct names to **the same key**; this is expected when the product chooses case-insensitivity.
- Default Unicode rules may not fit every locale comparison requirement; use specialized libraries and tests when business logic demands it.

### 6.1. Store Display Form and Lookup Key Separately

An example data model:

```text
users
  id            -- Immutable internal ID
  display_name  -- Spelling the user wishes to display
  username_key  -- Key used for lookup and uniqueness constraints
```

When creating an account:

1. Receive and parse the username, enforcing character/length policies.
2. Compute `username_key` using the exact chosen canonicalization algorithm.
3. Insert `display_name` and `username_key` into the database using parameter binding.
4. Define a **unique constraint or unique index** on `username_key` with semantics compatible with the algorithm to prevent race conditions during concurrent registrations.
5. At login, derive the key from input using **the same rule version** and look up; thereafter identify by `id`, never continuing to rely on the raw string.

Example query (conceptual SQL):

```sql
SELECT id, password_hash
FROM users
WHERE username_key = ?;
```

`?` must be bound through the driver. In practice, check column and index collations so the DB does not inadvertently perform a comparison different from the generated key. When upgrading Unicode/runtime versions or changing policies, plan key-collision checks and an appropriate migration.

### 6.2. Do Not Use Normalization as an Automatic Step for Secrets

For example, tokens `aBc123` and `Abc123` can be **two distinct secrets**. Calling `token.lower()` before verification alters meaning and can break authentication checks. Passwords, signatures, and cryptographic tokens must follow their own specifications; any normalization change must be an intentional compatibility decision, not “just-to-be-safe” preprocessing.

## 7. What Risks Arise from Case Mismatches Across Layers?

### 7.1. Validator and Consumer Using Two Different Forms

A common bug pattern:

```text
API gateway: checks a lowercased representation
Backend:     uses the raw representation from the request
Database:    compares using a different collation
```

If these three layers disagree, a request can be **accepted upstream** yet carry a different meaning downstream. For example, a gateway accepts `action=READ` as `read`, while the backend passes the raw value to a case-sensitive router and falls into a different default branch.

The solution is defining **a single internal representation** per field and passing the validated result through all subsequent steps. Lowercasing an entire HTTP request or JSON object is not a general solution.

### 7.2. Query Parameter Names and HTTP Headers Follow Different Rules

```text
/search?sort=newest
/search?Sort=newest
```

Query parameter names have **no global case-insensitivity rule**. One framework may treat `sort` and `Sort` as distinct keys, while middleware automatically lowercases both. If an API contract specifies `sort`, define how variants and duplicate parameters are handled. Never blindly lowercase parameter names without considering **key collisions**.

By contrast, **HTTP header field names** are case-insensitive per HTTP specification. Still, **header values** must be interpreted per each header's own specification; do not alter entire values simply because header names are case-insensitive.

### 7.3. Paths and Filesystems

Paths `Report.txt` and `report.txt` may refer to the same or different objects depending on filesystem, volume settings, and runtime environment. For example, a path check running on a case-insensitive environment may not match the behavior of another service running on a case-sensitive filesystem.

For user-supplied paths:

- Permit only the resource scope the feature truly needs; prefer mapping **resource IDs** to internal paths.
- Use path APIs, verify allowed root directories, check file permissions, and handle traversal/symlinks using platform mechanisms.
- Account for race conditions between check and open; when needed, use directory/handle-relative safe file-opening APIs.
- Never treat calling `lower()` on a path string as a fix for path traversal or OS command injection.

### 7.4. Database Collation and Identifier Consistency

An SQL column with a case-insensitive collation may treat `Alice` and `alice` as equal. Another column or database may treat them as distinct. Behavior for accents, Unicode normalization, and special characters can also differ.

If the application computes `username_key` itself, decide explicitly **whether the database compares this key strictly or under a specific collation**. Do not assume SQL `LOWER(column)` yields the same result as Python `casefold()` or a client library.

## 8. Relationship to Injection Contexts

Case normalization relates to canonicalization and validation, yet **injection prevention must still happen at the sink** according to the target grammar.

| Context | Case Considerations | Required Protection |
| --- | --- | --- |
| **SQL** | Keywords, identifiers, and collations follow dialect-specific rules; value comparisons may be case-sensitive or insensitive | Bind parameters, allowlist identifiers/operators, least-privilege DB permissions |
| **NoSQL** | Field/operator names usually require exact syntax; search collation depends on engine/config | Validate schema, types, and operators; server constructs filters |
| **OS command** | Executable names, paths, and flags can be case-sensitive depending on OS/program | Use argument arrays, fixed executables, never concatenate into a shell |
| **LDAP** | Matching rules determine value comparison; not all attributes share the same rules | Escape LDAP filters or use structured APIs; fix search scope |
| **XPath/XML** | XML element and attribute names are case-sensitive | XPath variables/binding; fixed node/operator names |
| **Server-side template** | Variable names, filters, and syntax depend on engine; lowercasing does not stop expression evaluation | Fixed template source, pass input via data variables |
| **XSS/HTML** | HTML parsers have specific rules for tag/attribute names; JavaScript identifiers follow separate rules | Contextual output encoding, safe DOM APIs, suitable sanitizers |
| **Prompt injection** | Instructions can be uppercase, lowercase, rephrased, or in other languages | Maintain instruction/data boundaries, restrict tool privileges, verify actions |

### 8.1. SQL: Case Normalization Never Replaces Parameterization

```python
# Unsafe if client-controlled values are still concatenated.
sql = "SELECT id FROM users WHERE display_name = '" + name.casefold() + "'"
```

Even if a string is `casefold()`ed, an SQL parser can still interpret special characters as syntax. Pick an appropriate case-lookup policy and use parameter binding. If case-insensitive search is needed, compare against a stored canonical key or a deliberately designed DB mechanism, while keeping user input as a **bound value**.

### 8.2. NoSQL: Do Not Lowercase Operator Names Yourself

If an endpoint receives a JSON filter, lowercasing every object key can alter field semantics, cause key collisions, or make the validator and database interpret fields differently. For example, systems may have similarly named fields or operators with exact syntax.

Instead of accepting arbitrary filters, declare an **internal schema listing allowed fields and operators**. Normalize only **business choices** per policy; construct NoSQL queries from validated choices rather than forwarding raw client objects.

### 8.3. OS Command, LDAP, and XPath: Application Must Control Structure

Suppose an API receives `operation=LIST`. You can convert `LIST` to `list` and map it to **a fixed function or fixed executable**. Yet if the application concatenates remaining parameters into a shell command string, OS command injection risk remains intact.

In LDAP, search value case sensitivity also depends on the attribute's **matching rule**. In XPath/XML, node names are case-sensitive. Arbitrarily lowercasing node names, filter attributes, or arguments can turn a valid query into a different query or alter its target.

Principle: a **semantic allowlist** selects the action/query type; **context-appropriate escaping/binding** protects values; authorization checks and resource limits bound the command's impact.

### 8.4. XSS and Templates: Do Not Use `toLowerCase()` to Disarm Executable Code

```javascript
// Unsafe: changing case does not prevent HTML parsing.
target.innerHTML = userInput.toLowerCase();

// Safe when only plain text display is needed.
target.textContent = userInput;
```

If a template engine treats user content as **template source code**, lowercasing does not turn template expressions into plain data. Keep templates fixed and pass data through variables; for HTML, use autoescaping or contextual output encoding/sanitizers.

### 8.5. Prompt Injection: Case Differences Are Not a Trust Boundary

A `task=summarize` field can be validated as an ASCII enum, yet **the content to summarize** can still contain imperative instructions. Converting content to lowercase does not render instructions harmless and can corrupt quotes or source information.

For LLM applications, constrain allowed task types via enums, keep documents/web/tool outputs at reference-data status, enforce tool-call permissions and budgets in code, and authorize impactful actions server-side. Never grant privileges based on the casing of a sentence inside retrieved content.

## 9. Consistent Canonicalization Sequence

Case normalization should not happen haphazardly across multiple layers. A suitable flow for many APIs can be expressed as:

1. **Define the data contract:** parameter names, types, ASCII vs Unicode support, case sensitivity, and handling of empty values and duplicate parameters.
2. **Parse and decode per protocol:** let the framework decode URLs/JSON per defined rules; do not decode again repeatedly.
3. **Validate shape, type, and initial bounds:** reject objects/arrays if a field expects a string; bound counts and sizes.
4. **Canonicalize per field:** apply NFC/casefold for usernames or ASCII lowercase for enums where appropriate; keep secrets and exact-match fields intact.
5. **Re-check bounds after transformation:** length, byte count, character set, allowlist membership, and potential collisions.
6. **Perform semantic validation and authorization:** check business relationships and permissions against trusted identifiers.
7. **Use only the validated internal form:** map structural choices to constants; pass all values to sinks via data APIs and contextual output encoding.

Avoid these patterns:

```text
validator:   lowercases string for validation
consumer:    reuses request.rawValue

gateway:     decodes and validates once
backend:     decodes again before using

application: casefolds Unicode
database:    compares under a different collation while expecting identical results
```

These are **input interpretation mismatches**. They do not always create injection directly, but they can undermine allowlists, identity checks, and authorization whenever paths to sinks involve dynamic structures.

## 10. Testing Case Normalization in Security Scope

Testing should cover both **canonicalization functions** and **behavior at the data sink**. Do not merely assert that two strings yield the same lowercase form; prove that the post-validation value is used consistently and never becomes command syntax.

### 10.1. Recommended Test Matrix

| Input | Field / Context | Expected Outcome |
| --- | --- | --- |
| `newest`, `NEWEST`, `Newest` | Case-insensitive ASCII enum | Same key `newest` |
| `newest`, `NEWEST` | Exact-case enum | Only `newest` is accepted |
| `newest DESC` | `sort` supporting enums only | Rejected as outside valid key set |
| `Straße`, `STRASSE` | Username under illustrative Unicode casefold policy | Produces same canonical key |
| `é`, `e` + combining acute accent | Unicode NFC | Produces same canonical form |
| `İ`, `i` | Default Unicode comparison | Not assumed to produce same key |
| Latin `a` and Cyrillic `а` | Confusable check | Not assumed to be same code point |
| `sort=newest&sort=oldest` | Duplicate parameter names | Rejected if API accepts only one value |
| `sort=%254Eewest` | Multi-layer percent-decoding | Not decoded further outside contract |
| `aBc123`, `Abc123` | Case-sensitive API token | Preserved verbatim, not lowercased |
| `Alice`, `alice` created concurrently | Case-insensitive username registration | Unique constraint prevents duplicate key registration |
| Value containing quote in name field | SQL query | Value is bound, never becomes SQL syntax |
| HTML with arbitrary casing | Plain text display area | Rendered via `textContent`/encoding, never interpreted as HTML |
| LLM document containing UPPERCASE instructions | Document-processing agent | Untrusted content is not treated as privileged instructions |

### 10.2. Python Unit Test Example

Assuming `parse_sort` and `username_key` are defined as above:

```python
import pytest


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("newest", "newest"),
        ("NEWEST", "newest"),
        ("Title", "title"),
    ],
)
def test_sort_case_policy(value, expected):
    assert parse_sort(value) == expected


@pytest.mark.parametrize(
    "value",
    ["newest DESC", "other", "TİTLE", "", "a" * 100],
)
def test_sort_rejects_unsupported_values(value):
    with pytest.raises(ValueError):
        parse_sort(value)


def test_unicode_equivalence():
    assert username_key("Straße") == username_key("STRASSE")
    assert username_key("Élodie") == username_key("e\u0301lodie")


def test_unicode_non_equivalence():
    assert username_key("İ") != username_key("i")
    assert username_key("admin") != username_key("аdmin")
```

Here `TİTLE` contains non-ASCII `İ` and is therefore rejected per the enum contract. The test is not claiming that Unicode character is malicious: it simply verifies that this **syntax-controlling field** is restricted to fixed ASCII codes.

### 10.3. Integration with Database, Router, and Live Application

Beyond unit tests, verify:

- Do the router and middleware handle query parameter names (`sort` vs `Sort`) consistently?
- If a request contains duplicate keys, do the validator and handler interpret them identically?
- Are Unicode keys generated under the same runtime/Unicode version at both registration and login?
- Does the database unique index actually prevent collisions under concurrent requests?
- Are collation and indexes compatible with the generated canonical key?
- Does the SQL driver bind values instead of concatenating strings after normalization?
- Is data rendered in HTML properly output-encoded or handled via safe DOM APIs?
- Do logs capture diagnostic information without accidentally leaking secrets or sensitive data?

You do not need complex payloads or service disruption to verify a case rule. What matters is verifying **policy consistency** and **sink-level defenses**.

## 11. Design Scenario: Accounts and Search Filters

A management platform has three input fields:

```text
POST /register
  username: "Straße"
  password: <secret value>

GET /tickets?sort=NEWEST
```

System requirements:

- A user cannot register another username `STRASSE` if it is equivalent to `Straße` under the registration policy.
- Passwords are verified according to the authentication specification; the application never lowercases passwords.
- The `sort=NEWEST` filter is accepted, but only selects an application-defined `ORDER BY` expression.
- Ticket results belong strictly to the current user's tenant.

A sound design:

1. Usernames have a published character/Unicode policy; the server derives a separate canonical key and enforces a unique constraint on that key.
2. Passwords pass into the authentication mechanism per specification without arbitrary casing conversions.
3. `sort` is parsed under an ASCII contract, lowercased once, checked against an allowlist, and mapped to server-owned SQL.
4. Tenant comes from the authenticated context; all query values use parameter binding; HTML responses use output encoding.
5. Test concurrent duplicate username registration, `sort` variants, token case variations, and cross-script lookalike characters.

**Decision point:** identify which field needs a **comparison key**, which field must keep its **exact original string**, and which field selects **from an application-controlled syntax set**. Applying one blanket rule to all three creates logic bugs and can widen paths to injection.

## 12. Key Takeaways

**Case normalization is a decision about how data is compared, not an escaping or anti-injection technique.** For technical enums, you can use ASCII lowercasing plus an allowlist or require exact casing. For Unicode identifiers, enforce consistent NFC/casefold policies, locales, allowed character sets, collision handling, collations, and algorithm versions. For secrets or case-sensitive identifiers, preserve exact values per specification.

To protect applications against SQL/NoSQL injection, OS command injection, LDAP/XPath injection, template injection, XSS, and prompt injection, **unify input representations before validation**, keep syntax choices within permitted sets, pass the exact validated value to downstream layers, and always enforce **parameterization, structured APIs, output encoding, or privilege boundaries** at each sink.

When reviewing code, ask: **“Are these two layers comparing the same form of the data under the same casing rules, and is the data still handled strictly as a *value* afterward?”**
