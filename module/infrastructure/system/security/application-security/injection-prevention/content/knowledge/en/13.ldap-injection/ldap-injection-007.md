# LDAP Wildcard Handling: Safely Handling `*` in LDAP Filters

## 1. Why Does Wildcard Handling in LDAP Need Special Care?

**LDAP (Lightweight Directory Access Protocol)** allows applications to search and manage directory service data such as user accounts, groups, and organizational units. Search queries typically use an **LDAP search filter**: an expression describing which entries should be returned.

The asterisk character `*` has **two very different roles** depending on how it appears in a filter:

- **Wildcard intentionally created by the application:** `(cn=An*)` can be used to find names starting with `An`.
- **Asterisk entered by the user and intended as literal text:** if a name genuinely contains `*`, it must be escaped to `\2a` inside the *filter value* so the parser does not interpret it as a wildcard.

If the backend concatenates data from an HTTP request directly into an LDAP filter, a keyword containing `*` or filter parentheses can alter the search scope. For authentication, directory management, or user lookup features, the consequences can include **broadened results, account enumeration, bypassing intended conditions, or resource-intensive queries**.

This is a specific case of **LDAP injection** in the **Injection Prevention** module: untrusted data is interpreted as query syntax rather than a value. The same separation of data and syntax applies across SQL/NoSQL, OS command, XPath, template, XSS, and prompt injection, but **LDAP filter escaping has its own rules**; never substitute HTML encoding or SQL escaping.

After completing this lesson, learners will be able to recognize wildcards in LDAP filters, escape properly per RFC 4515, distinguish LDAP filters from Distinguished Names (DNs), build safe exact/prefix search modes, and test impacts on access control and performance.

## 2. Three Easily Confused Filter Types: Equality, Presence, and Substring

LDAP search filters follow **RFC 4515** string syntax, typically enclosing conditions in parentheses. An unescaped asterisk carries special meaning in the following filter forms:

| Filter | Intended Meaning | What to Watch |
| --- | --- | --- |
| `(uid=alice)` | Finds entries where `uid` equals `alice` per the attribute's matching rule. | No wildcard. |
| `(uid=*)` | **Presence filter:** entry possesses the `uid` attribute. | Not searching for a username equal to a single `*`. |
| `(cn=An*)` | **Substring filter:** `cn` value starts with `An`. | The trailing `*` is an intentional wildcard. |
| `(cn=*son)` | **Substring filter:** `cn` value ends with `son`. | Can match many entries. |
| `(cn=*ann*)` | **Substring filter:** `cn` value contains `ann`. | A leading wildcard can cause broad/expensive searches. |
| `(cn=An*son)` | **Substring filter:** starts with `An` and ends with `son`. | `*` separates substring segments. |
| `(uid=\2a)` | Searches for the **literal value `*`** via equality matching. | `\2a` is the RFC 4515 escaped form of an asterisk. |
| `(cn=An\2ason)` | Searches for a name containing a **literal** asterisk, not using it as a wildcard. | Contains no unescaped `*`, so it is not a substring filter. |

A filter like `(cn=Jo*n)` can match many different values, whereas `(cn=Jo\2an)` represents a value with an asterisk in the middle. What "equals" means also depends on the attribute's *matching rule*: for example, matching may be case-insensitive. **Escaping wildcards does not guarantee byte-for-byte or desired case-insensitive comparisons**; that belongs to the directory service's contract/schema.

LDAP filter structure also includes logical combinators:

```text
(&(objectClass=person)(uid=alice))
(|(department=engineering)(department=support))
(!(accountStatus=disabled))
```

The symbols `&`, `|`, and `!` carry meaning in specific **syntactic positions** within a filter. If an application lets callers supply an entire filter string, they can interfere with logical structure. **Escaping values and keeping structure server-determined** is a far more important goal than merely hunting down and blocking a suspicious character.

## 3. RFC 4515: Characters That Must Be Escaped in Filter Values

In RFC 4515 LDAP filter string representation, special characters inside **assertion values** must be escaped with `\` followed by two hexadecimal digits representing the corresponding octet.

| Character in User Value | Code / Meaning | Representation in Filter String |
| --- | --- | --- |
| `*` | `0x2A`: wildcard if unescaped | `\2a` |
| `(` | `0x28`: opens a filter group | `\28` |
| `)` | `0x29`: closes a filter group | `\29` |
| `\` | `0x5C`: starts an escape sequence | `\5c` |
| NUL | `0x00`: null octet | `\00` |

Points to remember:

1. **Escape *values*, not the entire filter.** If you escape the structural parentheses of `(&(uid=...)(objectClass=...))`, the filter becomes invalid. If you fail to escape the value part, input can alter how the parser interprets the expression.
2. **`\2a` is not `%2A`.** `%2A` is URL percent-encoding; an HTTP parser can decode it back to `*` before the LDAP filter is constructed. RFC 4515 uses its own escape sequences.
3. **Do not ignore NUL.** Some runtimes/APIs reject raw NUL or handle it differently. Validate data before calling libraries, especially across multiple layers or native APIs.
4. **UTF-8 must be valid.** RFC 4515 defines filter string values around UTF-8 representation; in JavaScript, watch for UTF-16 strings with lone surrogates, and never invent Unicode octet escapes by replacing individual code units.
5. **Do not confuse escaping with business policy.** A properly escaped wildcard does not mean a user is authorized to look up any account/attribute.

For a value `A*(B)\C`, the filter-escaped value becomes:

```text
Input value:             A*(B)\C
Filter-escaped value:    A\2a\28B\29\5cC
Equality filter:         (cn=A\2a\28B\29\5cC)
```

When the LDAP server parses the filter, `\2a` corresponds to a **literal asterisk character inside the value**, not a point to expand the search.

### LDAP Filter Escaping Is Not DN Escaping

A **Distinguished Name (DN)** such as `cn=Alice,ou=People,dc=example,dc=org` is an entry identifier; DN string syntax is specified in **RFC 4514**, distinct from filter strings in RFC 4515.

For instance, a `cn` value containing a comma may need to be represented inside a DN as:

```text
DN:     cn=Alice\, Bob,ou=People,dc=example,dc=org
Filter: (cn=Alice, Bob)
```

Commas separate parts in a DN, yet are not mandatory characters to escape inside a **filter assertion value**. Conversely, asterisks must be escaped in filters when meant literally, yet are not wildcards in LDAP DN syntax. Never use `escapeFilterValue` to construct a DN, nor a DN-escaping function to protect a filter. When constructing DNs, prefer the LDAP library's DN builder/escape API or follow RFC 4514 properly.

## 4. Risks of Concatenating Raw Input into an LDAP Filter

### 4.1. Turning a Single-Value Lookup into a Presence Check

Suppose an API looks up a profile by username:

```ts
// UNSAFE: illustrates the anti-pattern.
function unsafeUserFilter(rawUsername: string): string {
  return "(&(objectClass=person)(uid=" + rawUsername + "))";
}
```

If `rawUsername` is `*`, the filter becomes `(&(objectClass=person)(uid=*))`. Instead of looking up an entry whose literal username is `*`, the `uid=*` condition checks whether the `uid` attribute **is present**. A service that fails to handle multi-entry results properly can broaden the query further than intended.

If the data also contains `(`, `)`, or `\`, raw concatenation can alter the filter's structure or validity. Blocking only asterisks does not address the rest of RFC 4515's special characters.

### 4.2. Intentionally Added Wildcards in Search Features

An *autocomplete* feature often needs prefix search: for example, names starting with `An`. This is a legitimate use of wildcards, provided the boundary is defined:

- **Unsafe:** `"(cn=" + rawPrefix + "*)"` because `rawPrefix` itself can contain wildcards or other syntactic characters.
- **Structurally safe:** `"(cn=" + escapeFilterValue(validatedPrefix) + "*)"`. Only the final `*` **added by the server** acts as a wildcard.

If the user enters `An*`, the escaped expression contains `An\2a*`: matching the literal prefix `An*`, followed by any suffix. Users cannot inject additional wildcards simply by typing `*` into the search box.

### 4.3. LDAP Injection Does Not Automatically Mean Authentication Bypass

Wildcard injection can **expand or alter the returned entry set**, yet security outcomes still depend on downstream logic. A sound authentication system must verify a **unique** identity and check passwords via proper bind/authentication policies; never treat "search returned at least one entry" as logged in.

In directories with many accounts, multiple-entry results must be handled per contract—never pick the first entry and assume it is the intended caller. Passwords must never be placed into query filters as a substitute for an authentication bind.

## 5. TypeScript Example: Escaping Filter Values per RFC 4515

If your LDAP library offers a **filter value escape API** or safe filter builder, prefer that API over re-implementing escaping. To see how the mechanism works, the example below illustrates an escape function for **valid Unicode strings**:

```ts
function escapeLdapFilterValue(input: string): string {
  return input.replace(/[\u0000()*\\]/g, (ch) => {
    switch (ch) {
      case "*": return "\\2a";
      case "(": return "\\28";
      case ")": return "\\29";
      case "\\": return "\\5c";
      default: return "\\00"; // NUL
    }
  });
}

console.log(escapeLdapFilterValue("An*"));     // An\2a
console.log(escapeLdapFilterValue("(admin)")); // \28admin\29
console.log(escapeLdapFilterValue("A\\B"));    // A\5cB

const exactValue = escapeLdapFilterValue("An*");
const exactFilter = "(cn=" + exactValue + ")";
// (cn=An\2a) : asterisk is literal data
```

This illustrates escaping special ASCII characters per RFC 4515—**it is not a complete LDAP parser library**. In production, add input bounds, valid Unicode checks, character policies, contract-aligned normalization, and compatibility testing against your actual LDAP library/directory. Do not use this function to escape DNs or binary byte values; those require dedicated APIs.

### 5.1. Build Filters from a Schema; Never Accept Raw Filters from Clients

Suppose a backend exposes an endpoint looking up users by username, accepting only ASCII usernames per contract, taking the base DN from server config, and returning only authorized public attributes:

```ts
import { z } from "zod";

const usernameSchema = z.string()
  .min(1)
  .max(64)
  .regex(/^[A-Za-z0-9._-]+$/);

const BASE_DN = "ou=people,dc=example,dc=org";

type DirectorySearch = {
  baseDN: string;
  scope: "sub";
  filter: string;
  attributes: string[];
  sizeLimit: number;
  timeLimit: number;
};

export function buildExactUserSearch(
  rawUsername: unknown,
): DirectorySearch {
  const username = usernameSchema.parse(rawUsername);

  return {
    baseDN: BASE_DN,
    scope: "sub",
    filter: "(&(objectClass=person)(uid=" +
      escapeLdapFilterValue(username) + "))",
    attributes: ["uid", "cn"],
    sizeLimit: 2,
    timeLimit: 3,
  };
}
```

This snippet produces an **illustrative query request object**, independent of any specific LDAP library name. A real application passes it into the LDAP client matching the library's types and contract.

**Defense layers in this example:**

1. `rawUsername` is `unknown`, forcing runtime validation via `z.string()` and an allowlist regex.
2. The filter has a fixed structure `(&(objectClass=person)(uid=...))`. The username value is escaped before entering the assertion.
3. The base DN is server configuration, not user-supplied. In multi-tenant setups with multiple base DNs, the tenant must be authenticated and mapped via a trusted registry.
4. The attributes list is fixed, avoiding accidental return of sensitive attributes such as credential material.
5. A small `sizeLimit` helps detect issues when logic expects a single account; when looking up a unique identity, the app must verify that **exactly one** entry exists.
6. `timeLimit` and client/server limits only assist resource control; they do not replace LDAP read permissions or rate limiting.

### 5.2. Prefix Search with a Server-Controlled Wildcard

If business logic requires name suggestions, never accept an arbitrary filter pattern string. Accept only the **prefix value**, escape the entire prefix, and then **append exactly one trailing wildcard**:

```ts
const prefixSchema = z.string()
  .trim()
  .min(2)
  .max(48)
  .refine((v) => !/[\u0000-\u001f\u007f]/u.test(v));

export function buildPrefixSearch(rawPrefix: unknown): DirectorySearch {
  const prefix = prefixSchema.parse(rawPrefix);
  const safePrefix = escapeLdapFilterValue(prefix);

  return {
    baseDN: BASE_DN,
    scope: "sub",
    filter: "(&(objectClass=person)(cn=" + safePrefix + "*))",
    attributes: ["cn", "uid"],
    sizeLimit: 30,
    timeLimit: 3,
  };
}

console.log(buildPrefixSearch("An*").filter);
// (&(objectClass=person)(cn=An\2a*))
```

In this output, `\2a` is the **user-entered literal asterisk**, while the final `*` is the wildcard **added by server code** to perform prefix matching. If the product does not need to support literal asterisks in names, the schema can reject `*` altogether; still keep value escaping for defense in depth.

**Distinguish syntactic correctness from reasonable cost:** very short prefixes, leading wildcards, or continuous filters over an overly broad base DN can impose heavy load. Enforce length and rate limits, scope, size/time limits, indexing on searched attributes (if supported by the directory), and controls on permissions/enumeration.

## 6. Python Example with an LDAP Library

In the Python ecosystem, libraries such as `ldap3` provide a helper for LDAP filter escaping, e.g., `ldap3.utils.conv.escape_filter_chars`. Verify the exact API for your library version; the key is to **escape values before inserting them into a fixed filter**.

```python
from ldap3 import SUBTREE
from ldap3.utils.conv import escape_filter_chars

BASE_DN = "ou=people,dc=example,dc=org"

def user_filter(username: str) -> str:
    if not isinstance(username, str):
        raise ValueError("Username must be a string")
    if not (1 <= len(username) <= 64):
        raise ValueError("Invalid length")

    safe_uid = escape_filter_chars(username)
    return "(&(objectClass=person)(uid=" + safe_uid + "))"

# conn is an authenticated LDAP connection with TLS and appropriate privileges.
def search_user(conn, username: str):
    conn.search(
        search_base=BASE_DN,
        search_filter=user_filter(username),
        search_scope=SUBTREE,
        attributes=["uid", "cn"],
        size_limit=2,
        time_limit=3,
    )
    # Handle 0 / 1 / multiple results per application policy.
    return conn.entries
```

This illustrative example omits connection setup, binding, referral handling, exceptions, or serializing entries to API types; those depend on your implementation. Before using results for login/authorization, verify uniqueness and the caller's actual permissions. For business usernames with strict allowlists, add matching regex/schema checks; `escape_filter_chars` handles LDAP syntax, **not** which usernames are valid or authorized for lookup.

## 7. Wildcards, Unicode, URL Decoding, and Other LDAP Contexts

### 7.1. Never Use URL Encoding or HTML Escaping Instead of LDAP Filter Escaping

If a request contains `?name=%2A`, the URL parser typically supplies the value `*`. You must then perform **LDAP filter escaping** to produce `\2a` in the assertion value. `encodeURIComponent()` and HTML entities serve other contexts, not RFC 4515 syntax.

If an application percent-decodes across multiple layers, designate one layer responsible for parsing/decoding and validate the **final value used**. Never write logic that "keeps decoding until no percent signs remain," as this can create discrepancies between validation and actual query execution.

### 7.2. Unicode Normalization Does Not Replace LDAP Escaping

Some Unicode names have multiple equivalent representations; LDAP attribute matching rules also follow their own rules. If the application chooses to normalize via NFC or change casing, the policy must match between entry creation and search.

The sensible order is typically: parse/decode per protocol → validate/normalize per field contract → **escape LDAP filter assertion value** → insert into fixed structure → send via client. Never use Unicode normalization as an anti-injection filter, and never assume visually identical strings match across all directory schemas.

### 7.3. DNs, Filters, Attribute Names, and Search Scopes Have Different Rules

- **Filter values:** escape per RFC 4515.
- **DN values:** escape per RFC 4514 using a dedicated DN builder/helper.
- **Attribute names:** not a place to "escape and allow arbitrary input." Select from an allowlist such as `uid`, `cn`, `mail`.
- **Base DN and scope:** resource/privilege choices that must come from server-controlled configuration or mappings, never raw requests.
- **Extended controls/filters:** may carry their own syntax and semantics. Expose only via dedicated APIs; never let callers input a complete filter DSL without explicit requirements and authorization.

LDAP filters can combine `&`, `|`, `!`, parentheses, and matching rules. Escaping only asterisks in values is **insufficient** to stop data from altering filters if other syntactic characters go unhandled.

## 8. Managing Account Enumeration and Query Abuse Risks

Even a safely built prefix filter can be abused to harvest account lists if an endpoint allows rapid repeated calls or exposes many attributes.

| Risk | Appropriate Control |
| --- | --- |
| Presence filter returns too many users | Never allow clients to trigger `uid=*`; use exact or bounded prefix queries. |
| Overly short prefix / overly broad search | Minimum length, result limit, time limit, indexing, throttling, and narrow scope. |
| Directory information exposure | Return only permitted fields; restrict base DN and LDAP ACLs. |
| Searching names in another tenant | Authenticate caller, map tenant to base DN/scope via server registry, verify result permissions if needed. |
| Brute-force / account enumeration | Rate limits, auditing, consistent auth responses, minimize error differences. |
| LDAP server slowdown | Timeouts, controlled paging, circuit breakers, and concurrent query limits. |
| Sensitive info leaked via logs | Never log passwords/bind secrets/raw PII; filter CR/LF/control chars in logs. |
| Query tampering or snooping in transit | Use LDAPS/StartTLS with certificate verification and secure connection/bind configs. |

**Do not turn `sizeLimit=1` into "a returned record means login succeeded."** Limits control result volume, not identity verification. If an exact query unexpectedly returns multiple entries, handle it per directory uniqueness rules rather than picking the first person.

## 9. LDAP Wildcard Handling Testing Matrix

Test in an isolated environment using a mock directory / test instance and non-sensitive data. The goal is to confirm **wildcards appear only where permitted by the application** and user data never controls filter structure.

| Test Case | Input or Mode | Expectation |
| --- | --- | --- |
| Normal exact username | `alice` | `(uid=alice)` inside server-defined structure. |
| Exact literal asterisk | `*` when field permits it | `(uid=\2a)`, never turns into `(uid=*)`. |
| Normal prefix | `An` | `(cn=An*)`, trailing wildcard added by server. |
| Prefix with asterisk in data | `An*` | `(cn=An\2a*)`, client-entered asterisk is escaped. |
| Caller-attempted presence filter | Filter-like string `(uid=*)` | Handled as an **escaped value** or rejected by schema; never replaces server-built filter. |
| Parentheses | `(admin)` | Value encoded as `\28admin\29`. |
| Backslash | `A\B` | Value encoded as `A\5cB`. |
| NUL | String containing NUL | Rejected by validator or encoded as `\00` per contract; never truncates or silently alters. |
| Pre-escaped asterisk text | Input chars `\2a` (backslash + 2 + a) | Escapes backslash to `\5c` so it is never decoded back into an active asterisk. |
| Unicode characters | Accented names, combining marks | Decoded/normalized per policy then escaped per RFC 4515 without corrupting Unicode. |
| URL-encoded asterisk | `%2A` in GET query | HTTP parses once; filter assertion carries `\2a` for literal search. |
| Oversized input | Prefix exceeding limit | Rejected before LDAP request. |
| Client-chosen filter | Request containing `filter=...` | Schema rejects disallowed fields; raw filter never reaches LDAP API. |
| Non-allowlisted attribute | `attribute=userPassword` | Disallows raw attribute choice; fetches only authorized attributes. |
| Unauthorized base DN | Client sends another unit's DN | Cannot alter base DN or bypass authorization scope. |
| Query matches multiple entries | Filter matches >1 account for exact username | Never treats the first account as a valid identity. |
| Rate/time/size limits | Repeated requests and broad wildcards | Resource limits enforce bounds and detect enumeration. |
| Password authentication | Input from login screen | Auth flow genuinely verifies bind/password rather than relying on a search match. |

### Unit Tests for Filter Strings

A simple test suite can assert the exact constructed filter string rather than running attack queries against production:

```ts
// Pseudocode/Jest-style assertions.
expect(escapeLdapFilterValue("*")).toBe("\\2a");
expect(escapeLdapFilterValue("(x)")).toBe("\\28x\\29");
expect(escapeLdapFilterValue("a\\b")).toBe("a\\5cb");

expect(buildExactUserSearch("alice").filter)
  .toBe("(&(objectClass=person)(uid=alice))");

expect(buildPrefixSearch("An*").filter)
  .toBe("(&(objectClass=person)(cn=An\\2a*))");
```

Because `buildExactUserSearch` uses an ASCII allowlist disallowing asterisks, testing literal `*` is done **directly on the escape function**; if the product requires usernames containing `*`, update the business schema contract while preserving escaping. Unit tests must be supplemented with integration tests on an LDAP server to verify matching rules, result limits, ACLs, Unicode, and real parser errors.

## 10. Common Design Mistakes

- **"LDAP wildcards are just like SQL `%`."** LDAP uses `*` under its own filter grammar; SQL `LIKE`, XPath, regex, and LDAP cannot share a single escaping function.
- **"Escaping only the asterisk is enough."** LDAP filter values must also handle `(`, `)`, `\`, and NUL per RFC 4515.
- **"`%2A` in a URL already neutralizes the wildcard."** URL parsers normally decode `%2A` to `*` before building the LDAP filter.
- **"Escape the entire filter string."** Filter structure must be built by the application; escaping applies solely to assertion values.
- **"Use DN escaping to protect filters."** RFC 4514 and RFC 4515 differ; commas, asterisks, and quoting rules are not the same.
- **"Since it's escaped, any search is allowed."** Escaping does not verify permission to view a user/OU/attribute, nor does it prevent overly broad searches.
- **"Autocomplete can accept wildcards from the caller."** Prefix search should accept only the prefix; the server appends the wildcard at the right position.
- **"Returning any single result means authentication succeeded."** LDAP search does not replace password verification and uniqueness checks.
- **"Use only a regex blacklist to block injection."** A business allowlist can make sense, yet filter escaping and LDAP permissions must still be applied at the sink.
- **"Data from the directory is safe everywhere."** LDAP results can still flow into SQL, HTML, templates, or prompts; each sink still needs its own defense.

## 11. Checklist When Reviewing an LDAP Endpoint

1. Are *exact*, *prefix*, *contains*, and *presence search* clearly distinguished in the API contract?
2. Is the client prevented from controlling the whole filter/attribute name/base DN/scope, supplying only schema-validated values?
3. Are all filter values escaped per RFC 4515 or passed through a safe filter builder?
4. When the server intentionally adds `*` for prefix search, is the wildcard appended **only after escaping the entire input**?
5. Are there tests for `*`, `(`, `)`, `\`, NUL, URL percent-encoding, and strings already containing backslashes?
6. Do DNs use RFC 4514 / DN builder APIs instead of mistakenly reusing filter escaping?
7. Are type/length/Unicode validation and consistent normalization policies enforced between search and write paths?
8. Are base DN, search scope, returned attributes, and LDAP access account privileges restricted per caller/tenant?
9. Are size/time limits, rate limits, indexing, enumeration monitoring, TLS, and PII/secret-free logging in place?
10. For authentication flows, are unique account verification and genuine password verification enforced rather than relying on "search returned a result"?

**Core principle:** in LDAP filters, **a `*` from user data must remain literal data (`\2a`), not a wildcard**. Define search modes in the API, escape values per RFC 4515, allow wildcards only when intentionally inserted by the server at valid positions, and combine validation, authorization, and query limits.
