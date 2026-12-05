# Wildcards, Substrings, and Search Cost

## Learning objectives

After this lesson, you will be able to:

- Understand `*` in an LDAP filter: when it is a **wildcard**, when it is a **presence check** (*presence*), and when it is just an escaped **literal asterisk character**.
- Distinguish **prefix**, **suffix**, **contains**, and **multi-segment substring** searches; do not confuse them with SQL `LIKE` syntax or full-text queries.
- Explain why overly broad wildcard filters easily increase processing cost on the LDAP server, even when few results are returned.
- Choose search base, search scope, limiting conditions, returned attributes, and indexes appropriate for your data volume.
- Build safe filters in **Spring LDAP** using `LdapTemplate`, `LdapQueryBuilder`, `EqualsFilter`, or `LdapEncoder` to prevent LDAP filter injection.
- Design measurements and query tests under realistic data, schema, ACL, and server configurations.

This lesson belongs to the **LDAP Filters** chapter of the **SPRING_LDAP** module. In applications using `ContextSource`, `LdapTemplate`, `LdapClient`, or ODM, a filter may look like a short string, yet its performance and correctness depend on the schema, indexes, access permissions, entry count in the search scope, and the LDAP server's optimization capabilities.

## 1. Context: an employee name search box

Suppose the directory contains entries under a branch:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Lan
sn: Nguyen
mail: lan@example.org
~~~

A directory application wants to support three operations:

1. Look up the exact account `uid=lan` to display a profile.
2. Suggest employees whose `cn` **starts with** `Nguyen`.
3. Search for any employee name **containing** `Lan`.

The corresponding LDAP filters can be:

~~~ldap
(uid=lan)
(cn=Nguyen*)
(cn=*Lan*)
~~~

They are not equivalent. The first filter requires **equality**; the other two require **substring matching**. Their costs can vary widely depending on how the server indexes attributes and bounds searches.

## 2. `*` in an LDAP filter has three distinct roles

### 2.1. Equality: no wildcards

~~~ldap
(cn=Nguyen Lan)
~~~

This filter asks the server to compare the value against `Nguyen Lan` using the **equality matching rule** of attribute type `cn`. With `caseIgnoreMatch`, commonly used for `cn`, character casing may be ignored according to LDAP string preparation rules. Never treat this comparison as Java's `String.equals`.

### 2.2. Presence: a single standalone `*`

~~~ldap
(cn=*)
~~~

This is a **presence** filter: whether the entry has the `cn` attribute present. It does **not** ask whether the `cn` value contains an asterisk, nor is it a "match-everything" substring in the usual sense.

If the server maintains a presence index for the attribute and the search scope is bounded, a presence filter can be optimized. However, when nearly every entry has `cn`, this condition can still select a very large result set.

### 2.3. Substring: wildcards separating value fragments

~~~ldap
(cn=Nguyen*)       # Starts with Nguyen
(cn=*Lan)          # Ends with Lan
(cn=*Lan*)         # Contains Lan at some position
(cn=Nguyen*Lan)    # Starts with Nguyen, ends with Lan
(cn=N*uy*Lan)      # Segments in order: N, uy, Lan
~~~

In a substring filter, `*` is a **delimiter separating the segments to match**. The gap between two segments can consist of **zero or more characters**, according to the attribute type's substring matching rule.

For example, `(cn=Nguyen*Lan)` can match `Nguyen Lan`, `NguyenThiLan`, and `NguyenLan` under schema string matching; it does not require exactly one space between the two parts.

If you want to search for a value that **literally contains `*`**, you must escape that asterisk. Never write `(cn=**)` to mean presence; write `(cn=*)` properly. Patterns with consecutive wildcards add no useful information to the query, and optimization behavior may vary by server.

### 2.4. Quick reference table of meanings

| Filter | Type | Search condition |
| --- | --- | --- |
| `(uid=lan)` | Equality | `uid` equals `lan` per the equality rule |
| `(cn=*)` | Presence | Has the `cn` attribute |
| `(cn=Lan*)` | Substring, prefix | `cn` value starts with `Lan` |
| `(cn=*Lan)` | Substring, suffix | `cn` value ends with `Lan` |
| `(cn=*Lan*)` | Substring, contains | `cn` value contains `Lan` |
| `(cn=La*n)` | Substring, multi-segment | Starts with `La`, ends with `n` |
| `(cn=Lan\2a)` | Equality with literal asterisk | Value equals string `Lan*` per the equality rule |
| `(cn=Lan\2a*)` | Substring, prefix with literal asterisk | Starts with string `Lan*` |

**Key point:** an escaped asterisk (`\2a` or `\2A`) is **data**, whereas an unescaped `*` inside a substring expression is a **wildcard**.

## 3. RFC 4515 syntax: why escaping is mandatory

String-form LDAP filters are specified in **RFC 4515**. Inside an *assertion value*, special characters that must be escaped include:

| Data character | Escape in filter | Reason |
| --- | --- | --- |
| `*` | `\2a` | Otherwise interpreted as wildcard/presence |
| `(` | `\28` | Otherwise can break filter structure |
| `)` | `\29` | Otherwise can break filter structure |
| `\` | `\5c` | Escape marker must be represented explicitly |
| NUL byte | `\00` | NUL must not be placed directly into a filter string |

Hex digits in the table represent the corresponding character's octet; for non-ASCII Unicode, represent the UTF-8 octets when escaping according to RFC 4515.

Suppose an application receives a username that is literally `lan*`:

~~~ldap
(uid=lan*)     # Wrong if you want literal "lan*": this is a prefix search
(uid=lan\2a)   # Correct meaning: compares against a value containing *
~~~

Concatenating user input directly into a filter like this is dangerous:

~~~java
String filter = "(uid=" + userInput + ")";
~~~

If input contains `*`, `(`, `)`, or escape characters, the query's meaning can change. With structured strings like `*)(|(uid=*))`, direct concatenation can widen query conditions and cause **LDAP filter injection**.

In Spring LDAP applications, use filter-building classes that escape values automatically or encode the input before appending intentional wildcards.

### Filter escaping and DN escaping are two different things

- Filter escaping: protects the **query value**, such as `(cn=Nguyen\2a)`.
- DN escaping: encodes values inside a distinguished name, such as `cn=Nguyen\, Lan,ou=people,dc=example,dc=org`.

A comma `,` is significant in DNs, but does not play the same syntactic role in LDAP filters. Never substitute DN escaping for filter escaping or vice versa.

## 4. Matching rules determine how substrings match

Each attribute type can declare its own rules:

- `EQUALITY`: used for `(attr=value)`.
- `SUBSTR`: used for `(attr=*fragment*)` and prefix/suffix variants.
- `ORDERING`: used for `>=` and `<=` if supported.

For instance, `cn` in standard schemas typically uses `caseIgnoreMatch` for equality and `caseIgnoreSubstringsMatch` for substrings. Therefore:

~~~ldap
(cn=*LAN*)
~~~

can match an entry with `cn: Nguyen Lan`. Conversely, for an attribute type using `caseExactSubstringsMatch`, changing letter casing can produce different results.

Several key points:

1. **Attribute names** like `cn`/`CN` are case-insensitive, whereas whether **values** are case-sensitive depends on the matching rule.
2. `caseIgnoreSubstringsMatch` is not equivalent to calling `toLowerCase()` in Java: the server can normalize strings using standardized Unicode and whitespace preparation rules.
3. Having an equality rule **does not imply** an attribute type has a substring rule. Without an appropriate rule, the expression may evaluate to **Undefined**, and the entry will not be included in search results.
4. For **multi-valued** attributes, the filter matches if at least one value satisfies the condition. Never assume substring segments can match across two separate values.
5. LDAP wildcards are not **fuzzy search** or relevance-ranked search. Approximate filters `~=` and full-text search are separate mechanisms, depending on the server.

### Example with a multi-valued attribute

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Lan
cn: Lan Nguyen
sn: Nguyen
~~~

The filter `(cn=Lan*)` can match thanks to the second value. However, the server does not take the start of one value and stitch it with the end of another value to satisfy a single substring assertion.

## 5. Search cost: from filter to candidate entries evaluated

There is no universal formula like "one wildcard equals X milliseconds". Cost depends on:

- **Search scope size:** how many entries lie under the search base within `OBJECT`, `ONELEVEL`, or `SUBTREE`.
- **Selectivity:** how many entries satisfy the condition.
- **Server indexes:** whether the attribute has appropriate equality, presence, or substring indexes, and how the engine uses them.
- **Length and position of fixed segments:** `Lan*`, `*Lan`, and `*Lan*` can follow different execution paths; overly short fragments tend to have low selectivity.
- **Logical combinations:** `&`, `|`, and `!` conditions can change the candidate set and optimizer choices.
- **Resources and configuration:** CPU, RAM, cache, disk, server limits, ACLs, replication, backend engine, and active connections.
- **Returned payload:** entry count, number/size of attributes, network transfer, and Java result mapping.

A practical mental model:

~~~mermaid
flowchart TD
    Q["Filter + search base + scope"]
    Q --> P["Server parses filter and schema"]
    P --> I{"Usable index available?"}
    I -->|Yes| C["Use posting lists / candidate set from index"]
    I -->|No / not helpful| S["Scan many entries in search scope"]
    C --> M["Evaluate filter on candidates"]
    S --> M
    M --> A["Apply access permissions and limits"]
    A --> R["Return entries + attributes over network"]
    R --> J["Spring LDAP maps results"]
~~~

This is a **conceptual model**: the server may reorder evaluations, combine conditions, use caches, or choose other execution strategies. An application does not directly control the query plan solely through filter syntax.

### 5.1. Prefix, suffix, contains: relative risk levels

| Pattern | Typical selectivity | Performance note |
| --- | --- | --- |
| `(uid=lan)` | Usually high if `uid` is near-unique | Usually favorable when an equality index exists |
| `(cn=Nguyen*)` | Depends on how many share the prefix | Can use substring/prefix index depending on server |
| `(cn=*Lan)` | Depends on suffix | Can be costly if the index does not optimize suffixes well |
| `(cn=*an*)` | Usually low for very short fragments | Easily produces large candidate sets even with substring indexing |
| `(cn=*Nguyen Lan*)` | Often more selective than `*an*` | Still depends on index and scope |
| `(cn=*)` | Usually low if `cn` is common | A presence index does not make the result set smaller |
| `(objectClass=inetOrgPerson)` | Can be very broad | Helpful in combinations, not selective by itself |
| `(!(cn=Lan))` | Can match most of the directory | Broad negations tend to be expensive |

This table reflects **design tendencies**, not guaranteed performance rankings. An LDAP server with an appropriate substring index may handle mid-string wildcards efficiently; another server may scan many entries even for a prefix. **Always measure on your actual server and dataset.**

### 5.2. Prefixes are easier to optimize in many systems, though not an absolute rule

`(cn=Lan*)` provides a fixed leading fragment `Lan`, which can help the engine narrow candidates. Still, this is fast only if the server has an appropriate index and the fragment is selective enough. LDAP backends use their own substring indexing strategies, not necessarily a single RDBMS-style B-tree index.

`(cn=*Lan*)` has no leading anchor, so it may need to locate candidates containing `Lan` anywhere; however, you must not assume this query **always performs a full scan**. Many backends support substring indexes, such as n-gram or dedicated `sub` indexes, which optimize certain cases.

### 5.3. Indexes are not free

Adding indexes increases storage usage, RAM/cache requirements, and write amplification when entries change. Each server has its own index configuration syntax; for example, OpenLDAP `back-mdb` offers `eq`, `pres`, and `sub` index types, and choosing among them depends on schema and real query patterns.

A directory with millions of entries should not add substring indexes to *every* attribute just to "make searches fast". Analyze frequent filters, read/write ratios, search fragment lengths, and index maintenance plans using your specific server's documentation.

## 6. Designing filters with better selectivity

Suppose a user searches for `Lan` in the directory. A broad filter:

~~~ldap
(cn=*Lan*)
~~~

If the system manages employees within a specific OU, narrow the **search base** and include business conditions:

~~~ldap
(&(objectClass=inetOrgPerson)(cn=*Lan*))
~~~

Example combining first or last name prefixes:

~~~ldap
(&(objectClass=inetOrgPerson)(|(cn=Lan*)(sn=Lan*)))
~~~

**Note:** adding conditions does not guarantee faster queries on every server; it clarifies the intended result set and can help the engine pick better indexes or plans. If `objectClass=inetOrgPerson` covers almost the entire directory, that extra condition makes little difference.

### 6.1. Prefer an identifier key when the task needs one exact person

When an application needs to retrieve the **exact** signed-in user, query `uid`, `entryUUID`, or a schema-appropriate identifier rather than running a substring match on `cn`.

~~~ldap
(uid=lan)       # Identifier on an appropriate business attribute
(cn=*Lan*)      # Display search, may return multiple people
~~~

Never treat "found an entry with `cn=*Lan*`" as proof of authentication or authorization. Spring Security LDAP uses bind/authentication mechanisms and proper authority mapping; filters are strictly a data retrieval tool.

### 6.2. Choosing the search scope

| Scope | Meaning | Suitable scenario |
| --- | --- | --- |
| `OBJECT` | Checks only the search base entry itself | Reading a single entry whose DN is already known |
| `ONELEVEL` | Only immediate child entries of the base | A flat employee OU |
| `SUBTREE` | The base entry and all descendants | Users distributed across multiple child OUs |

If employees sit directly under `ou=people`, `ONELEVEL` avoids scanning unrelated branches. If users are organized into `ou=engineering`/`ou=hr` under `ou=people`, `ONELEVEL` at `ou=people` will **miss** them; `SUBTREE` or querying specific branches is required.

**Full DN vs. relative DN:** when `ContextSource` sets the base `dc=example,dc=org`, many Spring LDAP APIs accept a **relative** search base, such as `ou=people`. Do not append `dc=example,dc=org` a second time to a parameter expecting a relative DN.

### 6.3. Reducing returned attributes and result counts

Fetching whole entries and unneeded attributes increases network traffic, object allocation, and Java mapping overhead. Request only the attributes needed for display, such as `uid` and `cn`.

When designing autocomplete, cap the suggestion count and only send queries once the user has typed enough characters; UI-side debouncing reduces LDAP request rates. These limits are **load-management measures**, not guarantees that the server avoids reading large candidate sets before returning a few results.

## 7. Building safe filters with Spring LDAP

### 7.1. Equality matching: `EqualsFilter` escapes values automatically

When looking up an exact `uid`, use `EqualsFilter`:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.stereotype.Service;

@Service
public class EmployeeLookupService {
    private final LdapTemplate ldapTemplate;

    public EmployeeLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNamesByUid(String uid) {
        EqualsFilter filter = new EqualsFilter("uid", uid);
        return ldapTemplate.search(
            "ou=people",
            filter.encode(),
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get()
        );
    }
}
~~~

If the input `uid` is `lan*`, `EqualsFilter` encodes `*` as a literal character instead of turning it into a wildcard. The example assumes the server returns `cn` and the query account has read access; production applications should handle missing attributes, non-unique results, and network/permission errors.

### 7.2. Substring with a fixed, application-controlled pattern

`LdapQueryBuilder` supports `like` for substring searches:

~~~java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .where("cn").like("Lan*");

List<String> names = ldapTemplate.search(
    query,
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("cn").get()
);
~~~

Here the pattern `"Lan*"` is a **developer-written constant**, so `*` is intentionally a wildcard. `like(...)` follows *pattern* semantics; do not pass untrusted input straight into `like(input + "*")` when the business requirement is a **literal** prefix search. Input could contain wildcard or filter control characters; ensure escaping and pattern permissions align with the actual API you use.

### 7.3. Substring prefix from input: escape the **data portion** first, then append the wildcard

An illustrative approach separating the two parts clearly:

~~~java
import javax.naming.directory.SearchControls;
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapEncoder;

public List<String> suggestNames(
        LdapTemplate ldapTemplate,
        String literalPrefix) {

    if (literalPrefix == null
            || literalPrefix.codePointCount(0, literalPrefix.length()) < 2) {
        throw new IllegalArgumentException("At least 2 characters are required to search");
    }

    // 'cn' and objectClass are fixed attribute names defined by the application.
    String encodedPrefix = LdapEncoder.filterEncode(literalPrefix);
    String filter = "(&(objectClass=inetOrgPerson)(cn="
            + encodedPrefix + "*))";

    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
    controls.setCountLimit(50);
    controls.setTimeLimit(2000);
    controls.setReturningAttributes(new String[] {"uid", "cn"});

    return ldapTemplate.search(
        "ou=people",
        filter,
        controls,
        (AttributesMapper<String>) attrs ->
            (String) attrs.get("cn").get()
    );
}
~~~

In this example:

- `LdapEncoder.filterEncode(...)` encodes only the **literal value** from the user. The `*` appended **after encoding** is the prefix wildcard intentionally added by the application.
- If the input is `La*`, the data portion becomes `La\2a`, and the final filter means "starts with the literal string `La*`", not "starts with `La` followed by anything".
- `SearchControls.ONELEVEL_SCOPE` is valid **only when** employees sit directly beneath `ou=people`; if child OUs exist, adjust the scope accordingly.
- `setCountLimit(50)` requests a cap on entries returned by the search; `setTimeLimit(2000)` is the JNDI search time limit (in milliseconds). They do **not** guarantee the server examines at most 50 entries or automatically chooses a cheap query plan.
- `setReturningAttributes(...)` fetches only required attributes. The snippet omits handling a missing `cn` attribute or `SizeLimitExceededException`/`TimeLimitExceededException`; handle those according to your application's API contract.

**Input validation warning:** in production, also validate maximum length, allowed character patterns, search rate, and access rights. Avoid "sanitizing" filters with `trim()` or lowercasing all input without a business rule: whitespace and casing semantics belong to matching rules and schemas.

### 7.4. Never expose unbounded filter strings

In REST APIs, avoid accepting a complete LDAP filter directly from clients and passing it to `LdapTemplate.search(...)`. If you genuinely need "advanced search", accept a **structured condition object** validated against an allowlist of permitted attributes and operators, then build an escaped filter while limiting complexity, OR branch count, search scope, returned attributes, and result size.

## 8. Result limits and paging do not automatically reduce filter cost

Common advice claims "add paging and `*Lan*` will become fast". Distinguish carefully:

1. **Paging** splits how results are returned, such as LDAP Simple Paged Results per RFC 2696, when supported by server and client.
2. **Indexes and selectivity** decide which candidates the server must locate and evaluate.
3. **Size/time limits** cap work or responses via client/server mechanisms, potentially resulting in partial results or limit-exceeded errors.

Paging keeps the application from receiving thousands of entries all at once. It **does not fix** an unselective substring filter. Some backends still perform substantial search work to produce each page or maintain cursor state; measure performance on your real server.

For autocomplete, it is usually better to return **only a small number of results**, enforce minimum query length and rate limits, optimize substring indexes when needed, and never promise that a capped list represents "all results".

## 9. Operational scenario: searching names in a large directory

**Context:** an organization has 500,000 employee entries. The API `GET /employees/suggest?q=an` sends:

~~~ldap
(cn=*an*)
~~~

Suppose many names contain "an". Even though the UI only displays 20 suggestions, the filter can generate a huge candidate set depending on server indexes. If every keystroke fires a query, request volume spikes quickly; LDAP connections consumed by search traffic can put pressure on connection pools and degrade other operations.

### Ordered optimization steps

1. **Clarify requirements:** suggest by **name prefix**, `uid`, surname, or "contains anywhere"? If users accept prefix matching, switching `(cn=*an*)` to `(cn=an*)` can lower cost on many systems, though you must measure.
2. **Narrow the scope:** search only inside `ou=people` or the relevant OU, choosing `ONELEVEL` or `SUBTREE` to match the tree layout.
3. **Add meaningful conditions:** limit to active directory entries via objectClass/business status; avoid overly broad OR filters.
4. **Limit output:** return minimal attributes and 20–50 suggestions; handle truncated results explicitly.
5. **Inspect schema and indexes:** check `cn`'s `SUBSTR` rule and actual indexes; profile which queries consume CPU/I/O, and tune indexes deliberately.
6. **Reduce request frequency:** debounce input, enforce minimum character length, apply per-user/application rate limits, and use bounded caching with a refresh plan where appropriate.
7. **Monitor after changes:** track query latency, entries examined/read via server logs/metrics when available, result counts, and error/timeout rates; verify impact on entry write throughput.

### Comparison variants to benchmark

| Variant | Filter | What to measure |
| --- | --- | --- |
| A — 2-char contains | `(cn=*an*)` | May match many entries and increase server load |
| B — 2-char prefix | `(cn=an*)` | Can be more selective than A, depending on data/index |
| C — longer prefix | `(cn=angu*)` | Usually fewer candidates than B on realistic data |
| D — identifier equality | `(uid=anguyen)` | Favorable when `uid` is unique and equality-indexed |
| E — contains + branch/type filter | `(&(objectClass=inetOrgPerson)(cn=*an*))` | Better scoped to target entries; speedup depends on indexes |

**Never fabricate benchmark numbers:** latencies like 5 ms, 50 ms, or 500 ms cannot be deduced from filter syntax alone. Run repeated measurements under comparable conditions—controlling for cache state, concurrency, network, result size, and schema—and clearly state the dataset and configuration when comparing.

## 10. Common mistakes and fixes

| Mistake | Harm | Fix |
| --- | --- | --- |
| Looking up exact users with `(cn=*name*)` | Duplicate names, overly broad results, unsafe for identity checks | Use equality on an appropriate identifier attribute |
| Concatenating input directly into `(cn=...*)` | LDAP injection or unintended wildcards | Escape literal input first, then append application-controlled `*` |
| Confusing `(cn=*)` with "contains any single character" | Huge result sets and wrong semantics | Treat it as a presence filter |
| Letting an empty string generate `(cn=*)` | Empty search box queries nearly the entire directory | Reject empty/too-short prefixes and define UI behavior |
| Assuming prefix filters are always indexed and always fast | Misguided optimization, hidden bottlenecks | Check backend indexes and measure real query plans/metrics |
| Assuming filters with `*` always do a full scan | Overlooks server substring indexing capabilities | Measure and inspect index configuration |
| Using `toLowerCase()` in Java for searches | Breaks Unicode/matching rules; alters literal data | Let the server apply schema matching rules |
| Running `SUBTREE` queries from too high a base | Huge candidate sets, high latency | Narrow search base and scope to match business boundaries |
| Believing paging fixes poor filters | Still burns CPU/I/O on the server | Optimize filter, scope, and indexes; paging only manages delivery |
| Fetching all attributes of thousands of entries | Wastes bandwidth and memory allocation | Request only required attributes |
| Increasing pool size to mask slow queries | Adds concurrent load and bottlenecks the LDAP server | Profile and optimize queries; bound concurrency sensibly |
| Using unencrypted LDAP for sensitive queries | Leaks query data, directory records, and credentials | Use LDAPS or StartTLS with certificate verification and secret management |

For group management and authorization workflows, a substring query on `cn` is especially dangerous if used to "identify the exact user": names collide, change over time, and never prove identity. Rely on reliable DNs/identifiers and Spring Security LDAP's proper authentication mechanisms.

## 11. Testing correctness and performance

### 11.1. Small dataset for verifying syntax

In a test LDAP server whose schema supports `cn`, create a few sample entries:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Lan
sn: Nguyen

dn: uid=lan2,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan2
cn: Lan Anh
sn: Anh

dn: uid=star,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: star
cn: Lan*
sn: Star
~~~

Depending on schema and ACLs, additional `objectClass`, naming attributes, or required attributes may be needed. Do not assume this LDIF loads verbatim into every server.

| Filter | What to check |
| --- | --- |
| `(cn=Lan*)` | Does it match `Lan Anh` and `Lan*` per the substring rule? |
| `(cn=*Lan)` | Does it match `Nguyen Lan`? |
| `(cn=*Lan*)` | Does it match entries containing `Lan` anywhere? |
| `(cn=Lan\2a)` | Does it match the literal value `Lan*`? |
| `(cn=*)` | Selects entries having `cn`, regardless of specific value |
| `(uid=lan\2a)` | Does not turn the escaped asterisk into a wildcard |
| `(cn=*lan*)` | Do results respect the server's `caseIgnoreSubstringsMatch`? |

### 11.2. Testing connectivity and cost

Use embedded LDAP (such as UnboundID) or an isolated test environment to verify **correctness**. For meaningful performance measurements, use a representative environment matching production entry counts, indexes, data distribution, and concurrency.

Include cases for:

- Empty prefix, 1-character prefix, very long strings, multiple literal asterisks, parentheses, backslashes, Unicode, and whitespace.
- Searches at `ONELEVEL` and `SUBTREE` with nested OUs to catch missed entries or overly broad scans.
- Multi-valued `cn` attributes, types with different `SUBSTR` rules, and types without substring support.
- Bind accounts denied read access to certain entries/attributes; distinguish **no results** from ACL errors or hidden attributes.
- Size/time limits, connection timeouts, server errors, paging, TLS/StartTLS, and pooling.
- The same filter with and without appropriate indexes in a test environment where index changes are allowed; observe server logs/metrics and write throughput.

**Note:** verifying only the generated filter string in a unit test does not prove the server will return the right data or execute quickly. Performance must be validated by benchmarking against the target LDAP deployment.

## 12. Practice exercises

1. An API looks up an exact user with input `long*`. Why is `(uid=long*)` wrong? Write the filter to match literal `long*`.
2. Distinguish `(mail=*)` from `(mail=*example.org)` in terms of filter type and expected result count.
3. In a very large directory, why can `(cn=*a*)` be expensive even if the application only retrieves 10 results?
4. `(cn=*LAN*)` does not match an entry with `cn: Nguyen Lan`. Name three factors to check before concluding the data is wrong.
5. Which search scope should you pick if users live directly under `ou=people`? If child OUs exist, what must change?
6. If a `sub` index has already been added on `cn` yet queries remain slow, what non-index factors should you measure?
7. Fix the `like(userInput + "*")` idea so user input is always interpreted as a **literal prefix**.

**Answer hints:**

1. `*` acts as a wildcard; escape it as `(uid=long\2a)` or use `EqualsFilter("uid", "long*")`.
2. `(mail=*)` is presence; `(mail=*example.org)` is a suffix substring filter. Both can return many entries; measure them.
3. The segment `a` is too short and common; the server's candidate set and processing work can still be large; capping output does not bound all server work.
4. Check the `SUBSTR` matching rule, search base/scope, read permissions/ACLs, stored value formatting, and server state.
5. `ONELEVEL` if only immediate children are needed; `SUBTREE` or targeted branch queries if traversing child OUs.
6. Selectivity, search scope, cache/I/O, whether the index is actually used, returned entry count, attributes, concurrency, and network latency.
7. Encode `userInput` per RFC 4515 **before** appending the code-controlled `*` wildcard; also validate minimum/maximum length and search rate.

## 13. Key takeaways

- `*` means **presence** when the entire assertion is `*`; in substring filters, `*` is a wildcard delimiter; `\2a` is a literal asterisk.
- Equality (`(uid=lan)`), prefix (`(cn=Lan*)`), and contains (`(cn=*Lan*)`) are distinct conditions governed by different matching rules.
- Query cost is driven by **schema, indexes, selectivity, search base/scope, entry count, and returned data**. There is no universal rule that "a leading wildcard always performs a full scan".
- In Spring LDAP, use **`EqualsFilter`** or encode input with **`LdapEncoder.filterEncode`** before adding intentional wildcards. Never let user input turn into filter syntax unchecked.
- Block overly short prefixes, limit returned results and attributes, choose the right scope, and benchmark on a representative LDAP server. Paging and pooling aid operations but cannot substitute for filter optimization.

### Official references

- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 4511 — LDAP: The Protocol (search request, filter, scope, limits)](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517)
- [RFC 4518 — LDAP: Internationalized String Preparation](https://www.rfc-editor.org/rfc/rfc4518)
- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696)
- [Spring LDAP Reference — Searching / LdapTemplate](https://docs.spring.io/spring-ldap/reference/)
- [OpenLDAP Administrator's Guide — Database indexes](https://www.openldap.org/doc/admin26/tuning.html)
