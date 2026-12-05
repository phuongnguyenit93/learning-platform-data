# Choosing Selective Base DNs and Filters in Spring LDAP

An LDAP query can find the right user and still be slow, because the server must examine too many entries before returning results. Two decisions directly impact the scope of work: **where to place the base DN** and **how selective the filter is**. In Spring LDAP, these are expressed clearly in `LdapQueryBuilder`, `LdapTemplate`, and related query APIs; ODM is simply a way to receive data after searching.

This lesson belongs to the **Performance** chapter of **SPRING_LDAP**. The goal is to know how to choose the search location in the directory tree, limit traversal depth, build safe and index-friendly filters, verify them with real data, and preserve correctness and access permissions. Connection, TLS, authentication, and pooling configurations remain important to overall latency, but the focus here is **the amount of work a search forces the directory server to perform**.

## 1. Model to remember: base DN, scope, and filter

An LDAP query typically has three core parts:

- **Base DN (Distinguished Name)**: the entry serving as the root of the search area, for example `ou=people,dc=example,dc=org`.
- **Search scope**: search only the base itself (`OBJECT`), immediate children (`ONELEVEL`), or both the base and all descendant levels (`SUBTREE`).
- **Filter**: the condition an entry must satisfy, such as `(&(objectClass=inetOrgPerson)(uid=alice))`.

Beyond those three parts, **returning attributes, time limits, entry count limits, and paging** significantly affect network transfer volume and Java mapping work.

Visualize a sample directory tree:

```text
dc=example,dc=org
├── ou=people
│   ├── ou=engineering
│   │   ├── uid=alice
│   │   └── uid=bob
│   └── ou=sales
│       └── uid=carol
├── ou=groups
│   ├── cn=developers
│   └── cn=sales-team
└── ou=system
    └── cn=svc-reader
```

The labels in the diagram are abbreviated; Alice's full DN is `uid=alice,ou=engineering,ou=people,dc=example,dc=org`. If the system wants to find people in Engineering, a base of `ou=engineering,ou=people,dc=example,dc=org` makes more sense than the root `dc=example,dc=org`, provided the target users actually reside in this branch.

A query can be viewed as:

```text
Search(base DN, scope, filter, returningAttributes, limits)
           │        │       │               │           │
           └────────┴───────┴───────────────┴───────────┘
       Entry scope -> candidate count -> data -> resources
```

**Selectivity** describes how much a filter narrows down the candidate set. For example, a filter with only `(objectClass=person)` might match most accounts, whereas `(uid=alice)` might match one entry if that attribute is used as a unique identifier within the searched scope. However, **a low returned entry count does not by itself prove a query is cheap**: the server may still scan a very large number of entries to find one result.

## 2. Choose the right base DN before optimizing the filter

### 2.1. Base DN is the boundary of the search

With the example tree:

| Base DN | Scope | Entries potentially in scope |
| --- | --- | --- |
| `dc=example,dc=org` | `SUBTREE` | Entire people, groups, and system branches |
| `ou=people,dc=example,dc=org` | `SUBTREE` | People in Engineering, Sales, and other child OUs |
| `ou=engineering,ou=people,dc=example,dc=org` | `ONELEVEL` | Alice, Bob, and other direct child entries |
| `uid=alice,ou=engineering,ou=people,dc=example,dc=org` | `OBJECT` | Only Alice's entry, if it exists |
| `ou=people,dc=example,dc=org` | `ONELEVEL` | The two OUs Engineering and Sales, **excluding** Alice/Bob/Carol |

The three standard LDAP search scopes are:

| Scope | Exact meaning | Suitable scenario |
| --- | --- | --- |
| `OBJECT` (base object) | Evaluates only the entry at the base DN | The DN is already known and you need to read/select attributes of one entry |
| `ONELEVEL` | Direct child entries immediately below the base, **excluding the base** | Users are stored directly under a single OU with no child branches to traverse |
| `SUBTREE` | The base plus all entries at all descendant levels | Users reside across multiple nested OUs |

**Common functional bug:** configuring `ONELEVEL` at `ou=people` when users actually reside in `ou=engineering,ou=people`. The query can be very fast yet return empty; that speed does not prove a good optimization. Cross-check the DN structure against actual data and business requirements before narrowing the scope.

### 2.2. Both wide and narrow bases have trade-offs

A **wide base** covers data distributed across multiple OUs and simplifies logic; however, it can expand the candidate scope, require more ACL evaluations, and increase the risk of scanning a large branch when a filter is poorly selective.

A **narrow base** can shrink the search scope, clarify data boundaries, and limit the blast radius of a bad query; however, it can easily **miss** entries if the organization moves users to another OU or an object is placed across multiple branches.

Questions for choosing a base:

1. Which branch does the target data actually live in, and are there child OUs?
2. Is the query scoped to an organization, a department, a tenant, or the entire directory?
3. Must it support OU moves, multiple domains, or multiple directory servers?
4. Is not finding an entry in a narrow base valid, or do other branches need to be searched?
5. Is the base computed from user input? If so, are permissions checked and DNs properly escaped?

Do not escalate to the root `dc=example,dc=org` simply because one search under a narrow base returned empty. Distinguish between **wrong base**, **wrong filter**, **insufficient ACL**, **non-existent entry**, and **wrong schema/attribute** first.

### 2.3. Base in `LdapContextSource` vs. base per query

With Spring LDAP, it is easy to confuse the global configured base with the per-query base:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
class DirectoryConfig {
    @Bean
    LdapContextSource contextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://directory.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn("cn=svc-reader,ou=system,dc=example,dc=org");
        source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

When using a `ContextSource` whose base is `dc=example,dc=org`, Spring LDAP queries typically only need a **relative** base such as `ou=people` or `ou=engineering,ou=people`. Do not automatically append the `dc=example,dc=org` suffix a second time to the query base; if the DN is duplicated, the result will be an invalid/non-existent branch.

Note: a base DN is a location in the DIT (*Directory Information Tree*), not a filesystem path string. For RDNs containing commas, plus signs, special whitespace, or characters requiring escaping, use standard DN-handling APIs (such as `LdapName` / `LdapNameBuilder`) and avoid concatenating strings from unvalidated input.

## 3. Selective filters: right attribute, right operator, right index

LDAP filters are expressed in standard syntax (RFC 4515). Some common forms:

| Filter | Meaning | Performance notes |
| --- | --- | --- |
| `(uid=alice)` | `uid` equals `alice` | Usually efficient if `uid` has an appropriate equality index |
| `(&(objectClass=inetOrgPerson)(uid=alice))` | Specific user and right entry class | Adds semantic constraint; efficiency depends on indexes and server |
| `(mail=alice@example.org)` | Lookup by email | Good if corresponding index/uniqueness is guaranteed; email can change |
| `(cn=An*)` | Name starting with `An` | Can leverage a substring index if supported/configured on the server |
| `(cn=*an*)` | Name containing `an` | Can be broad and resource-intensive; do not assume it is indexed |
| `(objectClass=*)` | Any entry having `objectClass` | Almost non-selective in many DITs |
| `(|(uid=alice)(mail=alice@example.org))` | Matches uid **or** email | Broadens the match set; efficiency depends on each branch's index |
| `(!(accountStatus=inactive))` | Does not have inactive status | Efficiency depends on schema; negations can be hard to narrow candidates |

**Do not mistake example attributes for universal schema.** `uid` and `inetOrgPerson` are common in standard LDAP directories, but Active Directory and custom schemas may use other attributes such as `sAMAccountName` or `userPrincipalName`. `accountStatus` in the table is purely an **illustrative attribute** and does not belong to every schema. Before writing filters, confirm attributes, matching rules, uniqueness, and indexes on the target system.

### 3.1. Equality is usually a good starting point

If the business logic knows the exact identifier, use equality instead of substring search. For example, to look up a uid:

```text
Prefer:       (&(objectClass=inetOrgPerson)(uid=alice))
Avoid:        (&(objectClass=inetOrgPerson)(uid=*ali*))
Very broad:   (objectClass=inetOrgPerson)
```

Equality works well **when the attribute has a suitable search mechanism on the server**. An index can reduce candidate entries significantly, but you cannot state a fixed improvement without knowing the entry count, value distribution, and server configuration.

### 3.2. AND/OR/NOT filters and candidate selection

- `(&(uid=alice)(objectClass=inetOrgPerson))` requires **all** conditions to be true. One selective constraint can help cut down candidates if the server uses indexes effectively.
- `(|(uid=alice)(uid=bob))` requires **one of** the two conditions. In many cases, the server can take the union of indexed result sets.
- `(!(uid=alice))` is a negation. In a large branch, this condition still matches the vast majority of entries and can trigger scanning many candidates.
- Presence condition `(mail=*)` checks whether an attribute exists; useful for business logic, but usually insufficient for narrowing identity lookups.

The order of conditions in `AND` **does not guarantee** evaluation order on the server. Reordering `(&(objectClass=person)(uid=alice))` to `(&(uid=alice)(objectClass=person))` is generally not a reliable optimization. Inspect server indexes and statistics instead of relying on condition position in the string.

### 3.3. Wildcards have special meaning

In LDAP filter syntax, `*` can be a substring wildcard; `(cn=*)` also means a presence check. If a user enters an actual value containing `*`, that character must be escaped as literal data, otherwise the filter's meaning changes. Similarly, `(`, `)`, `\`, and the NUL byte need escaping in filter values.

Examples of escaping per RFC 4515:

| Data character | Escape in filter |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| Backslash `\` | `\5c` |
| NUL byte | `\00` |

Filter values must be **escaped as filter values**, while RDN/DN components must be **escaped as DNs**; the two contexts are different. Do not replace escaping with stripping special characters, as that can alter valid identifiers.

## 4. Building safe queries with Spring LDAP

An advantage of `LdapQueryBuilder` is separating base, scope, and filter; the builder encodes values for the filter instead of forcing the application to assemble parentheses manually.

Assume the tree has multiple child OUs under `ou=people` and each person has `uid`, `cn`, `mail`:

```java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

record PersonSummary(String uid, String name, String email) {}

class PersonDirectory {
    private final LdapTemplate ldapTemplate;

    PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<PersonSummary> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")                   // Relative to dc=example,dc=org
            .searchScope(SearchScope.SUBTREE)   // Multiple OUs under people
            .attributes("uid", "cn", "mail")     // Fetch only necessary data
            .countLimit(2)                      // Detect multiple matches in simple cases
            .timeLimit(2000)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);                // Value is escaped by the builder

        return ldapTemplate.search(
            query,
            (AttributesMapper<PersonSummary>) attrs -> new PersonSummary(
                text(attrs, "uid"),
                text(attrs, "cn"),
                text(attrs, "mail")
            )
        );
    }

    private static String text(javax.naming.directory.Attributes attrs,
                               String name) throws javax.naming.NamingException {
        javax.naming.directory.Attribute attribute = attrs.get(name);
        return attribute == null ? null : String.valueOf(attribute.get());
    }
}
```

**Why is this code selective?**

1. `base("ou=people")` excludes the `ou=groups` and `ou=system` areas from the search region.
2. `SUBTREE` still finds users inside nested OUs. If all users live directly under `ou=people`, you can switch to `ONELEVEL` after verifying the data.
3. The filter requires both the exact object class and specific uid, rather than fetching every entry of that class.
4. `attributes` restricts the volume of data transferred; large attributes like binary photos are not requested if unneeded.
5. `countLimit(2)` is enough for the application to spot the risk of multiple results when at most one entry is expected, **but does not replace uniqueness constraints or error/truncation checks**.
6. `timeLimit(2000)` bounds search processing time; connect/read timeouts must be configured separately at the connection/JNDI layer.

In a real application, inspect the returned list: zero entries, one entry, and multiple entries must each have explicit handling. Do not arbitrarily pick the first element for login or authorization flows. The server may enforce its own size/time limits, and a truncated query may throw an error or return incomplete results; handle exceptions/result codes according to the provider.

### 4.1. When to choose `ONELEVEL` over `SUBTREE`?

If the deployment guarantees users reside **directly** under `ou=engineering,ou=people`:

```java
LdapQuery query = LdapQueryBuilder.query()
    .base("ou=engineering,ou=people")
    .searchScope(SearchScope.ONELEVEL)
    .attributes("uid", "cn")
    .countLimit(2)
    .where("uid").is(uid);
```

This is a justified optimization because **the data scope is constrained by the DIT design**. If a user is moved into `ou=contractors,ou=engineering`, `ONELEVEL` will no longer find them. You must update the search contract or use `SUBTREE`; do not treat that as a "poor index" bug.

### 4.2. Querying group membership is a different problem

Suppose the directory uses the `groupOfNames` schema, with a multi-valued `member` attribute holding member DNs. Finding Alice's groups can use base `ou=groups` and equality on `member`:

```java
LdapQuery groups = LdapQueryBuilder.query()
    .base("ou=groups")
    .searchScope(SearchScope.SUBTREE)
    .attributes("cn")
    .countLimit(200)
    .where("objectClass").is("groupOfNames")
    .and("member").is(userDn);
```

`userDn` is the DN value to match in the `member` attribute, treated as a **filter value** and escaped by the builder in the proper context. On other systems, group schemas may use `uniqueMember`, `memberOf`, or a different model; verify the actual attribute, matching rule, and index. `countLimit(200)` is only an illustrative limit and could drop groups if a user belongs to more than 200 groups.

There is no single optimal filter for every use case: finding a person by uid, looking up an account by email, and finding groups by member represent very different data distributions.

## 5. How is selectivity measured?

To analyze a search, distinguish three numbers:

- **Number of entries within the base/scope**: the portion of the DIT eligible for the search.
- **Number of candidates the server must examine**: depends on indexes, the filter planner, matching rules, and implementation.
- **Number of entries returned**: depends on conditions, read permissions, and limits.

**Hypothetical** example (only to illustrate how to reason about it, not measurements from a specific LDAP server):

| Scenario | Entries in scope | Candidates server may examine | Results returned |
| --- | ---: | ---: | ---: |
| Root search with broad filter | 1,000,000 | Very many, depending on indexes | 100,000+ |
| Search `ou=people` with `(objectClass=inetOrgPerson)` | 700,000 | Potentially very many | Hundreds of thousands |
| Search within one OU with indexed `(uid=alice)` | 12,000 | Potentially only a few entries | 1 |
| Root search with **unindexed** `(uid=alice)` | 1,000,000 | Potentially nearly the whole search area | 1 |

The table shows that a search returning **one** entry can still be extremely expensive without an index. Conversely, a narrow base shrinks the scope even before evaluating the filter, though the actual benefit depends on the server's search strategy.

An intuitive metric to use when designing filters is:

```text
Result-based selectivity = matching entries / entries in scope

Hypothetical example: 1 / 12,000 ≈ 0.0083%
```

This is only the **result ratio**, not the number of candidates the server actually scans. To know how the server utilizes indexes, you need statistics/monitoring tools or query explain capabilities of the specific directory product.

### 5.1. Indexing is the directory server's job

Spring LDAP does not create an index on the LDAP server by calling `.where("uid").is(...)`. It sends the filter; index usage is decided by the directory server.

Depending on the product, indexes may distinguish between:

- **Equality index**: serves conditions like `(uid=alice)`.
- **Presence index**: serves `(mail=*)`.
- **Substring index**: may support certain `(cn=An*)` or `(cn=*an*)` searches.
- **Specialized matching rule**: the server may apply case-insensitive rules, DN normalization, or schema-specific indexes.

Not every server supports or configures the same index types. For instance, OpenLDAP administrators usually inspect backend index configuration, while Active Directory has its own schema/index mechanisms and monitoring tools. The application team needs to coordinate with directory administrators rather than assuming an attribute "is definitely indexed" just because it is named `uid` or `mail`.

Even with an index, an overly broad filter can still return many entries and transfer a lot of data. **Indexes optimize candidate lookup; base, filter, and attributes together determine the total amount of work.**

## 6. Filter patterns that easily cause slowdowns and how to fix them

### Case A: Typing a few characters to search for people

**Avoid running on every keystroke**:

```ldap
(&(objectClass=inetOrgPerson)(cn=*a*))
```

A very common character can match a massive number of users and consume heavy resources under rapid consecutive requests. Typical solutions include setting a **minimum input length**, UI debouncing, capping result counts, using prefix search if product requirements permit, or using a dedicated search system for autocomplete/substring features over very large directories. Confirm that the server supports substring indexes before rolling out the feature at scale.

**Depending on requirements**, you may choose:

```ldap
(&(objectClass=inetOrgPerson)(cn=Nguyen*))
```

However, a prefix search can still match many entries, and the wildcard must come from intentional application logic. Do not turn user input containing `*` into an arbitrary wildcard.

### Case B: Checking a single account with a generic filter

**Do not** load all users and filter them in Java:

```java
// Wrong approach for a large DIT: fetching many entries and filtering on the application side.
// ldapTemplate.search(..., "(objectClass=inetOrgPerson)", ...);
// users.stream().filter(u -> u.uid().equals(uid))...
```

Push the exact match condition into the LDAP filter on the server:

```ldap
(&(objectClass=inetOrgPerson)(uid=alice))
```

The dataset transferred to the application is smaller; if `uid` is indexed, the server has a much better chance of finding it fast. Matching should rely on appropriate LDAP matching rules rather than arbitrary Java string comparisons.

### Case C: Overly broad OR filter

Example:

```ldap
(|(uid=alice)(mail=alice@example.org)(cn=*alice*))
```

If the `cn=*alice*` branch is very broad or poorly indexed, the cost of the entire OR can spike even though the other two branches are selective. If the UI has separate modes for "login by uid", "find by email", and "fuzzy name search", create **separate queries** per intent instead of one combined OR for every request.

### Case D: Searching by tenant branch

The structure might look like:

```text
ou=tenants,dc=example,dc=org
├── ou=tenant-a
│   └── ou=people
└── ou=tenant-b
    └── ou=people
```

For a request from tenant A, a base of `ou=people,ou=tenant-a,ou=tenants` (relative to the context base) can be clearer than searching all of `ou=tenants` and filtering `tenantId=tenant-a`, **if the actual DIT and access controls are organized that way**. However, a user-selected base must be mapped from the authenticated tenant and checked for authorization; **narrowing the base does not replace server-side ACLs or application-side authorization checks**.

## 7. Limiting returned data to keep searches predictable

A selective filter is the first step. A request can still be slow if it fetches every attribute of each entry:

- **Returning attributes**: use `attributes("uid", "cn", "mail")` for user lists; do not fetch `jpegPhoto`, certificates, large multi-valued groups, or blobs unless needed.
- **Count limit**: bound the number of returned entries when the use case needs at most a few results; you must detect errors/truncation and avoid treating incomplete results as complete.
- **Time limit**: bound search execution time at the directory layer; coordinate with JNDI `connect.timeout`/`read.timeout` and request deadlines.
- **Pagination**: for large lists, consider LDAP Simple Paged Results (RFC 2696) if supported by the server; manage cookies across pages and handle server size limits.
- **Avoid N+1 repeated searches**: for example, finding 200 people and then searching each person's groups can generate 201 queries. Consider fetching required data in the main search or organizing bounded batches according to schema and security requirements.

For example, an admin screen showing the first page of a list: filter by a genuinely selective business attribute, limit result count, and return only a few columns. Do not use `countLimit(20)` as a "pagination" mechanism: it only truncates results and provides no next-page state.

### Notes on sorting and paging

LDAP server-side sorting and paging can help with large lists but also carry resource costs; support varies across directory products. Paging results may become inconsistent if data changes between pages, and server responses are not guaranteed to be ordered in all cases. If the application requires ordering, explicitly request/configure sorting at a layer that supports it.

## 8. Measuring the impact of base DN and filter

Optimization must be both fast and correct. A concise verification process:

1. **Fix the business requirement**: for example, "find exactly one entry by uid even if the user is in a child OU", or "find all groups for a user".
2. **Record the query configuration**: base, scope, filter template (without logging sensitive values), attribute list, size/time limits, server/version, and relevant indexes.
3. **Select a representative dataset**: existing uid, non-existent uid, duplicate occurrences, users in deep OUs, common names, and groups with many members.
4. **Warm up and then measure**: under identical workload, concurrent request count, and pool/connection state, measure p50/p95/p99, throughput, errors, result counts, and response bytes.
5. **Cross-reference server metrics**: look up candidates examined, entries returned, index hit/miss, search time, and CPU/I/O if provided by the directory product.
6. **Change one factor at a time**: first base/scope, then filter and indexes, finally attributes/limits; keep expected results identical.
7. **Run data-accuracy regression tests**: confirm the new query does not miss child OUs, does not return the wrong tenant, does not mask size-limit/time-limit errors, and does not alter permission policies.

You can build an internal comparison table like this (**hypothetical** numbers, only illustrating how to report):

| Variant | Base + scope | Filter | p95 | Functional result |
| --- | --- | --- | ---: | --- |
| A | Root + `SUBTREE` | `(cn=*an*)` | 420 ms | Too broad |
| B | `ou=people` + `SUBTREE` | `(cn=*an*)` | 260 ms | Covers all people, still broad |
| C | `ou=people` + `SUBTREE` | `(uid=alice)` | 28 ms | Matches uid lookup requirement |
| D | `ou=engineering,ou=people` + `ONELEVEL` | `(uid=alice)` | 20 ms | Correct **only** when Alice lives directly in that OU |

Do not compare C and D against A as a simple win if their business goals differ: exact match, substring, and narrow-scope queries do not return the same result set. On a real directory, a good equality index may make small base DN differences negligible; only measuring on the target system confirms this.

### Distinguishing client cost from server cost

A stopwatch wrapping `ldapTemplate.search(...)` measures pool/connection wait, network, bind if triggered, search processing, and mapping combined. To prove that base/filter is the root cause, combine client-side metrics with server-side query/index execution info. Watch for these patterns:

| Symptom | Possibility to check |
| --- | --- |
| An exact filter returns 1 entry but server search time is high | Attribute lacks an equality index, planner/matching rule issue, or large DIT |
| `SUBTREE` at root is slow, moving down to an OU is fast | Broad search scope or DIT limits/structure |
| Server responds quickly but client p95 is high | Network, pool wait, bind, TLS, or mapping |
| `ONELEVEL` is fast but misses people | Entries actually reside in child OUs |
| OR filter slows down sharply after adding `(cn=*...*)` | Substring branch is too broad or unindexed |
| All queries slow down and timeout errors increase | Server load, connection limits, or infrastructure issue |

In particular, **the zero-result path** must also be measured: not finding a uid in an unindexed attribute can be even more expensive than finding one early.

## 9. Hands-on scenario: optimizing uid lookup

A Spring LDAP service must return `uid`, `cn`, and `mail` for a user, given that:

- The directory has roughly one million entries (hypothetical), with multiple OUs under `ou=people`.
- Login receives `uid` from input, without knowing which OU the user belongs to.
- The directory server has an equality index on `uid`, while `cn` has many duplicate values.
- Results must stay accurate when a user moves from Engineering to Sales.

**Initial design**:

```text
Base:   dc=example,dc=org
Scope:  SUBTREE
Filter: (cn=*<user-input>*)
Attrs:  all
Limit:  none
```

Drawbacks: the filter does not target `uid`, performs a substring search over a wide tree, fetches unnecessary attributes, and easily matches multiple entries. Concatenating input directly into the filter string also creates an LDAP injection risk.

**Proposed design** (with `ContextSource` base set to `dc=example,dc=org`):

```text
Query base: ou=people
Scope:      SUBTREE
Filter:     (&(objectClass=inetOrgPerson)(uid=<uid-escaped>))
Attributes: uid, cn, mail
Size limit: 2 (detect duplicates; handle limit errors)
Time limit: determined by SLA/SLO and server capacity
```

Keep `SUBTREE` because users can change OUs. When the application genuinely knows the OU via a verified, trusted rule, a deeper base can be considered. Verify handling of 0/1/>1 search results, LDAP server limit behavior, access control, and account authentication. An entry-lookup filter **does not replace user bind for password verification** when the use case is login.

### Exercises for the learner

1. Using the DIT diagram at the beginning of the lesson, state which entries each scope (`OBJECT`, `ONELEVEL`, `SUBTREE`) will see when the base is `ou=people`.
2. Write an `LdapQuery` to find a user by `uid` across all OUs under `ou=people`, retrieving only `uid` and `mail`.
3. Write a filter to find groups of `groupOfNames` containing a given `member` DN; list the schema/indexes to verify.
4. Explain why `(uid=alice)` can return a single entry yet still be slow if the server lacks an index.
5. Build a before/after benchmark suite with at least two cases (existing/non-existent data), a nested OU, and a query returning multiple results.
6. Verify that the input `a*(b)\` is properly encoded through the builder; demonstrate that a user cannot alter filter structure via input values.

**Answer hints:** for question 1, `ONELEVEL` at `ou=people` sees only the Engineering and Sales OUs, while `SUBTREE` sees both OUs and child users; for question 2, use `base("ou=people")`, `SearchScope.SUBTREE`, `attributes("uid", "mail")`, and `where("uid").is(uid)`; for question 3, use equality on `member` combined with `objectClass=groupOfNames` on the groups branch. When benchmarking, always compare queries that share the same business intent and expected result set.

## 10. Implementation checklist

- [ ] Mapped the DIT accurately, distinguishing the `ContextSource` base from the relative query base.
- [ ] Selected the narrowest scope that **still returns all** valid entries across every legitimate OU.
- [ ] Used exact-match identifiers and business-meaningful attributes/schemas.
- [ ] Verified actual indexes on the directory server rather than guessing from attribute names.
- [ ] Avoided mixing broad substring clauses into exact-identifier lookups without good reason.
- [ ] Used `LdapQueryBuilder` / Spring LDAP filter classes to escape values; constructed DNs using DN escaping rules.
- [ ] Restricted returned attributes and chose count/time limits per use case; checked for truncated results.
- [ ] Did not treat base/filter as an authorization mechanism replacing ACLs and authorization checks.
- [ ] Measured both hit and miss paths, p95/p99, server time, candidate counts, and returned entry counts.
- [ ] Added correctness regression tests after changing base, scope, filter, or indexes.

## Technical references

- [RFC 4511 – Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): search request, base object, search scope, filter, and search result.
- [RFC 4515 – String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): syntax and escaping of filter values.
- [RFC 2696 – LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696): paginating search results.
- [Spring LDAP – Building Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `LdapQueryBuilder`, base/scope/attributes, and filter predicates.
- [Spring LDAP – LdapTemplate](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html): querying LDAP through Spring.
