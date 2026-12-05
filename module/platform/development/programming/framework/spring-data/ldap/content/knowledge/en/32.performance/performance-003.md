# Choosing Filters That Match Server Indexes

In **Spring Data LDAP**, Java applications commonly read entries by `uid`, email, name, or group membership using `LdapRepository` and `LdapTemplate`. An LDAP query can be syntactically valid and return accurate data yet still be slow when the server has to scan a large number of entries. A common cause is that **the conditions in the search filter do not match the indexes maintained by the directory server**, or the search scope is too broad.

Filter optimization therefore depends on the **schema, matching rules, index configuration, and actual data on the LDAP server**. Spring Data LDAP helps build queries and map entries to Java objects, but it **does not automatically create directory indexes** the way some relational database ORM mechanisms might.

After this lesson, you will be able to:

- Distinguish **search base**, **search scope**, **filter**, and **server-side index**.
- Properly pair **equality**, **presence**, **substring**, ordering comparisons, and AND/OR expressions with corresponding indexing capabilities.
- Understand selectivity, the cost of wildcards, NOT, and low-selectivity conditions.
- Write safe queries using `LdapQueryBuilder`, including when accepting search values from users.
- Verify index usage and performance on a real directory before concluding a filter is "fast".

## 1. Why Can the Same LDAP Filter Be Fast on One Server and Slow on Another?

Consider a simple Directory Information Tree (**DIT**):

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=minh
│   ├── uid=mai
│   └── ... hundreds of thousands of user entries
├── ou=groups
│   ├── cn=backend
│   └── cn=qa
└── ou=services
    └── uid=inventory-app
```

Suppose the application needs to find user Lan using:

```ldap
(&(objectClass=inetOrgPerson)(uid=lan))
```

An LDAP SearchRequest also has a **base** and **scope**, for example:

```text
base   = ou=people,dc=example,dc=org
scope  = SUBTREE
filter = (&(objectClass=inetOrgPerson)(uid=lan))
```

The server can use an **equality index on `uid`** to quickly narrow the candidate entries. However, if `uid` is not indexed, the server may have to inspect many entries in the search scope. Given the same filter and data, two directory servers can choose different execution plans due to differences in **storage backends**, **configured indexes**, **query optimizers**, and **data statistics**.

| Concept | Meaning | Example |
| --- | --- | --- |
| **DN** | Name and location of an entry | `uid=lan,ou=people,dc=example,dc=org` |
| **Search base** | Root DN of the region being searched | `ou=people,dc=example,dc=org` |
| **Search scope** | Inspect the base itself, direct children, or entire subtree | `BASE`, `ONELEVEL`, `SUBTREE` |
| **Filter** | Condition entries must satisfy | `(uid=lan)` |
| **Index** | Server-maintained structure to accelerate lookups for an attribute/matching rule | Equality index on `uid` |
| **Schema/matching rule** | Defines how attribute values are compared | Comparison rules for `uid`, `cn`, numbers, timestamps |

**Key takeaway:** saying a filter "can use an index" only matters when the server **actually has the matching index and chooses to use it**. Do not infer performance merely by looking at the filter string.

## 2. LDAP Indexes Map to Attributes and Matching Types

An LDAP filter specifies not only an attribute name, but also a **matching operation**. In OpenLDAP, common index types include `eq` (equality), `pres` (presence), `sub` (substring), and `approx` (approximate). These are **OpenLDAP configuration names**; other directory servers have their own names, capabilities, and optimization mechanisms.

| Filter | Matching Type | Related Index (OpenLDAP example) | What to Know |
| --- | --- | --- | --- |
| `(uid=lan)` | Equality | `uid eq` | Fits exact ID lookups, usually high selectivity |
| `(mail=lan@example.org)` | Equality | `mail eq` | Fits frequent exact email lookups when indexed |
| `(mail=*)` | Presence | `mail pres` | Finds entries having `mail`; may match most of the directory |
| `(cn=Lan*)` | Substring, prefix | `cn sub` or `subinitial` | Effectiveness depends on substring index and prefix selectivity |
| `(cn=*Lan*)` | Substring, contains | `cn sub` or `subany` | Can produce many candidates; an index does not guarantee a cheap query |
| `(cn=*Lan)` | Substring, suffix | `cn sub` or `subfinal` | Depends on which substring index types the server supports |
| `(cn~=Lan)` | Approximate | `cn approx` if supported | Approximate algorithms are not standardized identically across servers |
| `(employeeNumber>=1000)` | Ordering | Depends on ordering rule/backend | Not automatically served by `eq` |
| `(employeeNumber<=2000)` | Ordering | Depends on ordering rule/backend | Not guaranteed numeric comparison if schema defines a string |
| `(!(mail=*))` | NOT + Presence | No universal "NOT index" | May require evaluating a large set; must measure in practice |

This is a **capability relationship**, not a rule that "having an index guarantees the query uses it". For instance, OpenLDAP might have `cn sub` configured, yet a very common contains pattern still returns many entries. Conversely, another server may optimize a matching operation through its own mechanism without `eq/pres/sub` settings like OpenLDAP.

### 2.1. Matching Rules Are the Foundation

The schema defines the **matching rules** applied to each attribute. For example, equality on `cn` may use a case-insensitive rule, whereas numeric attributes use a different rule. Indexes are built on how the server **normalizes values per the matching rule**, not necessarily on Java string comparison.

Do not assume:

- `(uid=LAN)` matches or differs from `(uid=lan)` identically to `"LAN".equals("lan")`.
- `(employeeNumber>=100)` always compares as a Java integer.
- Every attribute supporting equality also supports substring or approximate matching.
- Simply declaring `sub` on an attribute makes every text search perform like a dedicated full-text search engine.

Before choosing an index or filter, inspect the attribute's schema and matching-rule support on the target directory.

## 3. Prefer Equality for Exact Lookup Keys

### 3.1. From Business Requirement to Filter

When the business logic already has an exact `uid`, use **equality**:

```ldap
(uid=lan)
```

If you only want `inetOrgPerson` user entries, add the `objectClass` condition:

```ldap
(&(objectClass=inetOrgPerson)(uid=lan))
```

Assuming the server has equality indexes on `uid` and `objectClass`, this query can narrow candidates efficiently. Usually `uid=lan` is much more selective than `objectClass=inetOrgPerson` in a branch full of users. The optimizer may intersect multiple indexes or use one and verify the remaining conditions; **the clause order in an AND filter is not a portable directive forcing the server to evaluate indexes in that order**.

A clear pair of filters illustrating the difference:

```ldap
# Exact uid known: use equality
(uid=lan)

# Find all uids starting with lan: use substring
(uid=lan*)
```

These two filters are **not equivalent**. If the application already knows the exact `uid` but still sends `(uid=lan*)`, the result set can include `lan01`, `lan.test`, and other entries, while also missing equality-index benefits.

### 3.2. Selectivity Matters More Than Clause Count

**Selectivity** is how much a condition reduces the candidate entries. In a directory with 500,000 users, `(objectClass=inetOrgPerson)` may match almost all of them, whereas `(uid=lan)` matches only a few entries or a single entry per system policy.

**Hypothetical** illustration, not benchmark numbers:

| Condition | Matching Entries out of 500,000 | Selectivity |
| --- | ---: | --- |
| `(objectClass=inetOrgPerson)` | 485,000 | Low |
| `(mail=*)` | 470,000 | Low |
| `(ou=Engineering)` | 25,000 | Medium, if stored as an attribute on entries |
| `(uid=lan)` | 1 | Very high |

Note that `ou=Engineering` in this example is an **attribute value** on an entry; it does not mean the entry lives under the `ou=Engineering` container in the DIT. When the application wants to restrict **tree location**, choose the appropriate search base/scope.

## 4. Substring Filters: When Needed, When Too Expensive?

LDAP substring filters use `*` at specific positions:

```ldap
(cn=Nguyen*)       # cn starts with Nguyen
(cn=*Nguyen)       # cn ends with Nguyen
(cn=*Nguyen*)      # cn contains Nguyen
(cn=Ngu*Van*An)    # Multiple parts in order
```

In OpenLDAP, index options may include `subinitial`, `subany`, `subfinal`, or `sub`. On supporting servers and configurations, a prefix filter such as `(cn=Nguyen*)` can be more favorable than an arbitrary contains filter `(cn=*Nguyen*)`.

However, **you cannot claim prefix is always faster than contains across every directory**. Index presence, prefix length, substring key splitting rules, name distribution, and backend optimizations all play a role. A very short prefix like `(cn=N*)` can still match a huge set.

### 4.1. "Contains Keyword" Search Is Not Free

If a product requirement lets users type any fragment of a name, `(cn=*an*)` can match very many candidates. Consider:

- Can the requirement be refined to **prefix search** or **exact identifier lookup**?
- Can the search base be restricted to a sufficiently small OU or data branch?
- Does the server have an appropriate substring index, and do statistics prove it is being used?
- Should a minimum keyword length and result limit be enforced?
- If complex fuzzy/full-text search is required, is LDAP search still the right tool, or is a dedicated search engine needed?

Limiting the result count reduces returned payload and Java mapping overhead, but **does not automatically prevent the server from scanning many entries to find them**.

### 4.2. Presence Filters Often Have Low Selectivity

```ldap
(mail=*)
```

A presence filter only checks whether the `mail` attribute exists. In a directory where nearly every user has an email address, this condition still matches almost the entire `ou=people` branch. OpenLDAP recommends **adding a presence index only when the attribute is sufficiently rare and presence queries are actually common**, because low-selectivity indexes may not justify their storage and update costs.

Do not treat `(objectClass=*)` or `(mail=*)` as "harmless filters" across a massive subtree. They are valid data semantics, not automatic optimizations.

## 5. AND, OR, and NOT: Combining Multiple Indexed Conditions

### 5.1. AND: Rely on High-Selectivity Conditions

```ldap
(&(objectClass=inetOrgPerson)(uid=lan)(mail=*))
```

This is an AND of three conditions. If `uid=lan` is highly selective and indexed, the server can use it to narrow candidates and then check the other two conditions. Adding `mail=*` is useful for **business semantics** if having an email is required; it does not inherently make the query faster.

On a given server, the optimizer may intersect candidate sets from multiple indexes or pick the single most effective index. **Clause order in the LDAP filter string is not a portable query hint.** Measure on the real server.

### 5.2. OR: Every Branch Must Be Considered

```ldap
(|(uid=lan)(uid=mai))
```

If both branches are equality checks on an indexed `uid`, the server can combine results efficiently. However:

```ldap
(|(uid=lan)(cn=*an*))
```

The `cn=*an*` branch can return many candidates, making the overall query expensive even though `uid=lan` is very selective. An OR with one unindexed branch can force the server into a costlier plan; exact behavior depends on the backend.

When the real business rule is "look up by ID first, and only search by name if not found," **two conditional queries** are sometimes easier to control than one overly broad OR; still, evaluate product requirements, consistency, and network round trips. Do not split an OR if the application genuinely needs the union of both branches.

### 5.3. NOT and Undefined Conditions

```ldap
(!(mail=*))
```

This filter finds entries **without a `mail` attribute**. If most entries have `mail`, the result count is small, yet the server may have to evaluate a wide data range because negation is not an index-friendly selective condition on every backend.

LDAP uses three-valued filter logic: **TRUE, FALSE, Undefined**. For some matching rules or unsupported attributes, `(!(attr=value))` cannot casually be read as "every entry not equal to value." If your goal is missing attributes, write `(!(attr=*))` directly and verify server behavior.

Do not try to "optimize" by rewriting a filter in a way that changes its semantics; establish the exact required result set first.

## 6. Search Base and Scope: Narrowing the Data Region Before Filtering

Suppose the same `uid=lan` can exist under both `ou=people` and `ou=contractors`:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
└── ou=contractors
    └── uid=lan
```

Searching from `dc=example,dc=org` with `SUBTREE` may examine multiple branches and return **two entries**; searching from `ou=people` with an appropriate scope examines only internal users.

| Search scope | Region examined with base `ou=people` |
| --- | --- |
| `OBJECT`/`BASE` | Only the `ou=people` entry itself |
| `ONELEVEL` | Direct child entries, such as `uid=lan`, `uid=minh` |
| `SUBTREE` | The base and all descendants at every level beneath it |

Narrowing base/scope can reduce the entries the server must evaluate and lower the risk of fetching unintended data. However, base selection must match the **actual business location**: using `ONELEVEL` will miss users nested inside child OUs if the directory structure permits them.

**Never let users freely supply the search base.** It governs data scope and query boundaries, unlike escaping filter values. The application should determine base/scope using permitted rules.

## 7. Writing Filters with Spring LDAP While Preserving Index Usage

### 7.1. Safe Equality Filter with `LdapQueryBuilder`

A service looking up a display name by `uid`:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public class PersonDirectorySearch {
    private final LdapTemplate ldapTemplate;

    public PersonDirectorySearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNamesByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("cn")
                .countLimit(100)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(query,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get());
    }
}
```

Assuming `LdapContextSource` is configured with base `dc=example,dc=org`, `ou=people` is a **relative base**. In this example, `.is(uid)` generates an equality condition and **encodes special characters in the value**; it aligns with an equality index on `uid` if the server has one. `.attributes("cn")` requests only the needed attribute, reducing network data and mapping work. `.countLimit(100)` limits results; it **does not force the server to use an index**.

Never use string concatenation like the following with client input:

```java
// UNSAFE: user input can alter filter syntax.
String filter = "(&(objectClass=inetOrgPerson)(uid=" + userInput + "))";
```

Input containing `*` or parentheses can turn an equality lookup into a substring search or alter query logic. Using the builder with the right matching method preserves semantics and prevents **LDAP filter injection**.

### 7.2. Fixed Substring and User-Provided Prefix

When the pattern is **fixed** by the application and you intentionally want a prefix match:

```java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("cn").like("Lan*");
```

Spring LDAP provides `like(...)` for wildcard filters. **Be careful:** `like` intentionally preserves `*` as a wildcard, so **do not** pass raw user strings to it expecting exact matching.

If you want a "name starts with user-provided prefix" feature, keep the **application-controlled** wildcard outside the escaped parameter:

```java
public List<String> findNamesByPrefix(String userPrefix) {
    if (userPrefix == null || userPrefix.trim().length() < 3) {
        throw new IllegalArgumentException("Prefix must contain at least 3 characters");
    }

    LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("cn")
            .countLimit(100)
            .filter("(&(objectClass=inetOrgPerson)(cn={0}*))", userPrefix);

    return ldapTemplate.search(query,
            (AttributesMapper<String>) attrs ->
                    (String) attrs.get("cn").get());
}
```

Here, Spring LDAP's `filter(String, Object...)` **escapes the parameter**, while `*` is hardcoded in the filter template to create a **prefix** substring filter. Any `*` inside `userPrefix` is escaped as literal data rather than becoming an arbitrary wildcard. Do not let clients control **attribute names** or the entire filter string without dedicated allowlists/validation.

A real application should also enforce maximum length, input normalization, authorization, and proper error handling. A minimum length of 3 is only an illustrative choice, not an LDAP standard or universal optimization rule.

### 7.3. Spring Data LDAP Repositories

With an entity properly mapped via `@Entry`, `@Id`, and `@Attribute`, a repository can declare:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<Person> {
    List<Person> findByUid(String uid);
}
```

The `findByUid` method represents a query on the **mapped `uid` attribute**. If the generated filter is equality and the directory maintains the corresponding equality index, the repository can benefit from it. However, **Spring Data LDAP does not add `olcDbIndex` or configure server indexes**. Verify the generated filter, search base/scope, and repository behavior for your framework version.

When optimization requires precise control over the filter, search region, or returning attributes, `LdapTemplate` with `LdapQueryBuilder` generally expresses those choices more directly and verifiably.

## 8. OpenLDAP Server-Side Index Example

In OpenLDAP using `cn=config` and an indexing-capable backend, an administrator can declare database indexes such as:

```ldif
olcDbIndex: objectClass eq
olcDbIndex: uid eq
olcDbIndex: mail eq
olcDbIndex: cn sub
```

This is an **illustrative index configuration snippet**, not a complete user entry for Add. It specifies that:

- `objectClass eq` supports lookups by object class.
- `uid eq` supports equality filters on user ID.
- `mail eq` supports equality filters on email.
- `cn sub` supports substring matching on common name per backend capabilities.

OpenLDAP also has `pres`, `approx`, `subinitial`, `subany`, and `subfinal`. Do not add every index "just in case": each index consumes storage and maintenance overhead on **Add/Modify/Delete**. Indexes help when they align with frequent queries and sufficiently selective data.

**Scope of this example:** `olcDbIndex` and `eq/pres/sub` are OpenLDAP conventions; they are **not Spring Data LDAP annotations and not a universal configuration standard** for Microsoft Active Directory, 389 Directory Server, or every LDAP product. Other directories have their own administrative interfaces and indexing mechanisms. When changing indexes on a running server, follow your server version's documentation regarding reindexing procedures, system load, backups, and completion checks.

### 8.1. Choosing Indexes Based on Workload

Instead of indexing every attribute, start from the **most frequent filters executed by the application**:

| Workload | Typical Filter | OpenLDAP Index to Consider |
| --- | --- | --- |
| Login / user ID lookup via service account | `(uid=lan)` | `uid eq` |
| Exact user lookup by email | `(mail=lan@example.org)` | `mail eq` |
| Prefix name search | `(cn=Lan*)` | `cn sub` or `subinitial` |
| Filtering entries of a single object class | `(objectClass=inetOrgPerson)` | `objectClass eq`, though often low selectivity |
| Finding entries missing email | `(!(mail=*))` | Measure in practice; do not assume adding `mail pres` helps |
| Looking up users by custom `employeeId` attribute | `(employeeId=A1234)` | `employeeId eq` if schema/index supports it |

`employeeId` is merely an **example custom attribute**; not every LDAP directory defines that attribute name. Verify the schema and matching rules before using it.

## 9. A Practical Workflow for Choosing Filters

### Step 1: Clarify the Exact Data Requirement

Determine whether the application needs **one specific person by ID**, a list of people in an OU, a prefix name search, or an arbitrary substring search. If an exact `uid` is known, do not run a contains search just because the UI happens to have a single generic search box.

### Step 2: Inspect Entries and Schema

Check the actual attributes in the directory: `uid`, `cn`, `mail`, `member`, `uniqueMember`, or custom attributes. Verify:

- Is the attribute single-valued or multi-valued?
- Does it have appropriate equality/substring/ordering matching rules?
- Do target entries share one `objectClass` or span multiple classes?
- Does matching depend on case, whitespace, encoding, or DN references?

For example, `memberOf` is not automatically maintained by default on every LDAP server; do not write filters relying on `memberOf` while assuming every directory supports and indexes it.

### Step 3: Limit Search Base/Scope per Business Logic

Choose the smallest OU, naming context, and scope **that still returns complete results**. Do not search the entire `dc=example,dc=org` tree just to look up users in `ou=people` when the branch can be narrowed.

### Step 4: Choose the Appropriate Matching Operator

Prefer equality for **exact keys**, prefix substring if business logic genuinely needs prefix matching, presence for existence checks, and approximate/ordering/extensible matches only when schema and server support them. Avoid NOT or OR with broad wildcard clauses unless required by business logic.

### Step 5: Verify Indexes with Server Administrators

Identify the directory product, backend, version, existing indexes, and usage behavior. If an index is missing, weigh **adding an index** against **changing the filter or narrowing scope**, since indexes add storage and write overhead.

### Step 6: Test and Measure

Measure actual results under a representative workload. Do not treat a theoretically indexed filter as optimized without observed performance gains and server-side verification.

## 10. Performance Measurement: Do Not Confuse Client Speed with Server Indexing

A reliable measurement separates:

```text
Total latency at the application
    ≈ pool/connection wait + network/TLS
    + search time at LDAP server
    + result transfer and mapping to Java
```

If you only measure total HTTP response time, it is hard to tell whether a change came from indexes, pooling, network, returned entry count, or caching. Design an experiment as follows:

1. **Prepare a dataset:** a test directory with enough entries and attribute distribution close to production; use synthetic names/uids/emails.
2. **Run a baseline:** keep search base/scope, concurrency, connections, and run count constant. Record p50/p95/p99 and returned entry counts.
3. **Record exact filters:** e.g., `(uid=lan)` vs `(uid=lan*)`, or `(cn=Lan*)` vs `(cn=*Lan*)`. **Do not compare two filters as equivalents** if their result sets differ.
4. **Inspect server logs/counters:** check entries examined, whether an index was used, processing time, and limit errors per your directory server's capabilities. On OpenLDAP, consult backend logging/debug and the relevant administration guide.
5. **Change one variable:** e.g., adjust an index in the test directory following server procedures, then rerun the **exact same filter** and dataset for a controlled comparison.
6. **Warm up properly:** separate cold cache, warm cache, index build time, and connection pool state; avoid running a single query and drawing conclusions.
7. **Verify results:** DNs, `objectClass`, and attributes must match before and after optimization; test empty results, duplicate uids across two OUs, and permission errors.

Example **hypothetical** measurement table, solely to show how to record results:

| Scenario | Application p95 | Entries Returned | Investigation Notes |
| --- | ---: | ---: | --- |
| `(uid=lan)`, without `uid eq` | 120 ms | 1 | Server may be scanning many entries |
| `(uid=lan)`, with `uid eq` | 15 ms | 1 | Verify index was actually used |
| `(cn=*an*)`, with `cn sub` | 210 ms | 8,000 | Large match set; index alone may not suffice |
| `(mail=*)` | 170 ms | 480,000 | Presence filter has low selectivity |

**Do not interpret these hypothetical numbers as actual Spring LDAP or OpenLDAP performance.** Real data, versions, caching, and infrastructure can behave completely differently. An index helps locate candidates, but it cannot eliminate the cost of transferring and mapping thousands of entries.

### 10.1. Testing Directly with `ldapsearch`

In a test environment with a read-only account:

```bash
ldapsearch -x \
  -H "ldaps://directory.example.org:636" \
  -D "uid=reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  dn uid cn
```

This command sends a fixed filter and retrieves only `dn`, `uid`, and `cn`. `-W` prompts interactively for the password instead of putting it directly on the command line. Other environments may use SASL or another authentication mechanism; TLS connections must verify certificates. `ldapsearch` execution time still includes connection and network time and does not by itself prove an index was used.

For large result sets, consider the **LDAP paged results control** if supported by the server to retrieve entries in pages. Paging reduces per-response transfer pressure, though it **does not replace filter/index optimization**.

## 11. Common Mistakes When Optimizing Filters

| Symptom | Possible Cause | Action to Take |
| --- | --- | --- |
| `findByUid` slow despite returning 1 entry | `uid` lacks equality index, base too broad, or slow connection | Check `uid eq` index, base/scope, and server timing |
| Wildcard `cn` search very slow | Using `*term*`, missing substring index, or overly common pattern | Check `cn sub` and consider prefix/narrower branch |
| `(mail=*)` still slow despite presence index | Nearly every entry has `mail` | Re-evaluate need and selectivity; an index does not shrink a huge result set |
| Adding more AND clauses gives no speedup | Clauses have low selectivity or optimizer chooses another index | Measure each predicate and inspect server plan/logs |
| OR has one ID branch and one name-contains branch | Broad substring branch makes the overall plan expensive | Consider separating business flows and optimizing the broad branch |
| Using `>=`, `<=` while `eq` index does not help | Ordering rule/index not supported as assumed | Check schema and directory product behavior |
| Searching `memberOf` returns nothing | Server does not populate that attribute, or ACL/attribute mismatch | Check schema, group mapping, and read permissions |
| User enters `*` and filter returns too many entries | Concatenated user input or misused `like` | Use `is` for equality; properly escape values |
| Writes slow down after adding indexes | New indexes must be maintained on Add/Modify/Delete | Choose indexes by workload and measure write load too |
| `countLimit(100)` set yet server still spends heavy resources | Result limit does not select an index | Review filter/selectivity and server logs |
| Fast in one-off test, slow in production load | Differences in caches, pool, concurrency, and data skew | Run representative benchmarks and inspect p95/p99 |

## 12. Self-Check Practice Exercises

**Exercise 1.** The API already knows the exact `uid=lan`, and the server has `uid eq`. Which filter is better between `(uid=lan)` and `(uid=*lan*)`?

*Hint:* Choose **equality `(uid=lan)`** because it expresses an exact lookup and aligns with the equality index. Substring changes semantics, can return extra entries, and is costlier.

**Exercise 2.** Out of 500,000 entries, 480,000 have `mail`. If `(mail=*)` is queried frequently, will adding `mail pres` definitely make the query fast?

*Hint:* **No.** The presence filter has very low selectivity; index maintenance and transferring the large result set remain significant. Measure the workload and check server recommendations.

**Exercise 3.** The server has `uid eq` but not `cn sub`. Why can `(|(uid=lan)(cn=*an*))` still be slow?

*Hint:* The `cn=*an*` branch may lack a suitable index and match many entries. Having one indexed branch in an OR does not guarantee the whole expression is cheap.

**Exercise 4.** Given DN `uid=lan,ou=contractors,dc=example,dc=org`, why does querying from `ou=people,dc=example,dc=org` fail to return Lan even though `(uid=lan)` is exact?

*Hint:* The entry lies **outside the search base**, so it is not in the searched region. An index cannot change the semantics of base/scope.

**Exercise 5.** Why shouldn't you take user input `prefix` and write `"(cn=" + prefix + "*)"`?

*Hint:* User data can contain special filter characters; the user-supplied value portion must be escaped. Use `LdapQueryBuilder.filter("(...(cn={0}*))", prefix)` or an equivalent safe API, keeping the wildcard controlled by the application.

**Exercise 6.** You want to verify that `uid eq` is actually being used. Is observing `findByUid` return in 10 ms enough to conclude it?

*Hint:* **Not enough.** It could be due to caching, connection pooling, or a small dataset. Inspect server metrics/logs, run a representative load, and make a controlled comparison.

## 13. Key Takeaways

- LDAP filters must match **business semantics** first, then be optimized for the server's **indexes and matching rules**.
- In OpenLDAP, `eq`, `pres`, and `sub` are distinct index types; **the same attribute with a different matching operator may require a different index type**.
- **Equality** on exact keys like `uid` is usually a strong choice when indexed and highly selective. Wildcards, presence, broad ORs, and NOT require careful evaluation.
- **Base + scope + filter** jointly determine examined data; narrowing the search region to match business boundaries is often just as valuable as having an index.
- `LdapQueryBuilder` supports safe filters; use `is` for equality, `like` when **intentionally** allowing wildcards, and escaped parameters with `filter(String, Object...)` when building prefixes from input.
- **Spring Data LDAP does not configure server indexes for you.** Add or adjust indexes only based on measured workloads, account for write overhead, and verify that the server actually uses the index.

**References:**

- [OpenLDAP Administrator's Guide — Indexing](https://directory.openldap.org/doc/admin26/guide.html): `olcDbIndex`, `eq/pres/approx/sub`, and substring index types.
- [OpenLDAP Administrator's Guide — Tuning Indexes](https://www.openldap.org/doc/admin25/guide.html): choosing indexes for real filters, presence selectivity, and maintenance costs.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `is`, `like`, `isPresent`, `gte`/`lte`, and parameterized filters.
- [Spring LDAP API — LdapQueryBuilder](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html): base, search scope, attributes, count limit, and parameter encoding.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): search requests, filters, and three-valued matching logic.
- [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): LDAP filter syntax and value escaping.
