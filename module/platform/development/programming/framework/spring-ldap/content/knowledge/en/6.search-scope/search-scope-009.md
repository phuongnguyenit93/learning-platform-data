# Evaluating search scope before running on a large DIT

In LDAP, a query can be syntactically valid yet still unsuitable to run on a large directory: choosing a search base near the root, setting scope to the whole subtree, or using an overly broad filter can force the server to inspect many entries, return large payloads, and impact other applications sharing the directory. Conversely, a scope that is too narrow can miss valid entries. Therefore, before calling `LdapTemplate.search(...)`, you must evaluate the **starting position**, **search depth**, **filter condition**, **expected data volume**, and **operational limits**.

This lesson belongs to the **Search scope** chapter of Spring LDAP, focusing on the decision-making method when a **Directory Information Tree (DIT)** has multiple OU levels and a large number of entries. After this lesson, you will be able to:

- Choose the right `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, or `SUBTREE_SCOPE` for a specific business requirement.
- Distinguish the candidate entry range from filter selectivity and the returned attribute set.
- Estimate risks before running a broad query and plan verification in a test environment.
- Configure search scope, size limit, time limit, and returning attributes in Spring LDAP.
- Read bounded results properly, detect queries returning too little, and propose safe ways to narrow them.

## 1. Context: a large DIT is not a flat list

An enterprise directory can hold hundreds of OUs and hundreds of thousands of entries across multiple tiers:

```text
dc=example,dc=org
├── ou=people
│   ├── ou=employees
│   │   ├── ou=hanoi
│   │   │   ├── uid=lan
│   │   │   └── uid=minh
│   │   └── ou=hochiminh
│   │       └── uid=hoa
│   ├── ou=contractors
│   │   └── uid=an
│   └── ou=alumni
│       └── uid=old
├── ou=groups
│   ├── cn=developers
│   └── cn=operators
└── ou=services
    └── uid=application-bot
```

From the tree above, using the same filter `(objectClass=inetOrgPerson)`:

| Full search base | Scope | Range the server is asked to examine |
| --- | --- | --- |
| `dc=example,dc=org` | `SUBTREE_SCOPE` | Root and all branches: people, groups, services, and all child levels |
| `ou=people,dc=example,dc=org` | `SUBTREE_SCOPE` | People along with all OUs and entries beneath it |
| `ou=people,dc=example,dc=org` | `ONELEVEL_SCOPE` | Only the three OUs employees, contractors, alumni; does not reach user entries at deeper levels |
| `ou=hanoi,ou=employees,ou=people,dc=example,dc=org` | `ONELEVEL_SCOPE` | Only Lan and Minh as direct children |
| `uid=lan,ou=hanoi,ou=employees,ou=people,dc=example,dc=org` | `OBJECT_SCOPE` | Evaluates only the Lan entry itself |

**Scope** determines the candidate region by tree structure, whereas **filter** determines which entries match the condition. The server can use indexes to optimize how candidates are located, so the table above **does not assert** the server must scan every entry sequentially. Nevertheless, requesting a search over a broad subtree still authorizes the server to search that entire region and can incur significant cost.

Scale numbers in this lesson are illustrative scenarios, not measurements from a real LDAP server.

## 2. Three scopes: establish exact depth before measuring performance

LDAP defines three standard scopes, represented in JNDI and Spring LDAP via `SearchControls`:

| LDAP scope | Java constant | Includes base? | Includes direct children? | Includes deeper descendants? |
| --- | --- | --- | --- | --- |
| `baseObject` | `SearchControls.OBJECT_SCOPE` | Yes | No | No |
| `singleLevel` | `SearchControls.ONELEVEL_SCOPE` | No | Yes | No |
| `wholeSubtree` | `SearchControls.SUBTREE_SCOPE` | Yes | Yes | Yes |

For example, with base `ou=people,dc=example,dc=org`:

- `OBJECT_SCOPE` inspects only the `ou=people` entry.
- `ONELEVEL_SCOPE` inspects only `ou=employees`, `ou=contractors`, and `ou=alumni`, even if the filter does not match them.
- `SUBTREE_SCOPE` evaluates both `ou=people` and every entry at deeper levels, including Lan, Minh, Hoa, An, and Old.

There is no way for filter `(uid=lan)` to make one-level descend down into `ou=hanoi` on its own. If you need to find Lan from `ou=people` without knowing which child OU the user resides in, choosing subtree is appropriate for **completeness**; only then do you evaluate cost and alternatives.

**The search base must be an existing DN** that the search account can access under server policy. If the base does not exist, the server may return `noSuchObject`; if no entries match within scope, the search may return an empty list. Both situations must be diagnosed separately.

## 3. Five-question workflow before sending a query

Before deciding on `SUBTREE_SCOPE` for a large directory, answer:

| Question | What to verify | Impact on searching |
| --- | --- | --- |
| **1. What data is needed?** | One known DN, children of an OU, or everyone across multiple OUs? | Pick OBJECT, ONELEVEL, or SUBTREE |
| **2. Where does it live?** | Full DN, branch RDNs, depth, and which branches hold target data | Place the search base close to the required data |
| **3. Is the filter selective?** | Querying one specific `uid`, department group, or any `objectClass`? | Narrow the logical result set |
| **4. Scale and limits?** | Estimated entry count, indexes, time/size quotas, connection limits | Set limits, split queries, or paginate |
| **5. What if results are missing/duplicate/incomplete?** | How to verify, report errors, handle partial results, authorization | Avoid making business decisions on wrong results |

**Frame the problem from business needs first:** "Fetch accounts whose `uid` equals X" differs from "Export the whole directory," and "List OUs directly under people" differs from "List all users under people." The same search base may call for completely different scopes.

Suggested decision flow:

```text
Is the exact DN already known?
├── Yes → Consider lookup / base-object; no need to traverse subtree.
└── No
    ├── Only need direct child entries of one OU?
    │   └── Yes → ONELEVEL_SCOPE at that exact OU.
    └── Need entries across multiple levels?
        ├── Know each target OU explicitly?
        │   └── Yes → Multiple narrow-scope queries per OU.
        └── No → Consider SUBTREE_SCOPE with a selective filter,
                     query limits, and prior testing.
```

This is a method to **choose scope functionally**, not a formula guaranteeing speed. A one-level search on an OU with very many direct children can still be resource-heavy; conversely, a subtree search on a well-indexed attribute can execute efficiently.

## 4. Estimating cost from structure and data

Suppose (purely illustrative numbers) beneath `ou=people` there are:

- 4 OUs containing users directly;
- about 20,000 accounts per OU;
- roughly 80,000 accounts in total, excluding intermediate OUs.

If the requirement is simply "Find account `uid=lan` in the Hanoi branch," options vary in breadth:

| Option | Base + scope | Remarks |
| --- | --- | --- |
| A | `dc=example,dc=org` + subtree | Covers unrelated branches too |
| B | `ou=people,dc=example,dc=org` + subtree | Skips groups/services, still spans all of people |
| C | `ou=hanoi,ou=employees,ou=people,dc=example,dc=org` + one-level | Fits if accounts reside directly under the Hanoi OU |
| D | Lookup known full DN | No search needed if the exact DN is already certain |

Under identical conditions, **A usually has a broader logical range than B, and B broader than C**. However, you cannot deduce execution time or how many entries are read from branches by OU count alone; the server can use indexes, caching, and query optimization.

To estimate more accurately, you need to know:

1. **Entry distribution:** user counts per OU, typical depth, and new OUs created over time.
2. **Selectivity:** `(uid=lan)` may match very few entries; `(objectClass=person)` may match most users.
3. **Server indexes:** whether `uid`, `mail`, `member`, `objectClass`, or custom attributes are indexed for the required matching rules.
4. **Query shape:** equality usually differs from broad substrings like `(cn=*an*)`; NOT and OR across many conditions can make optimization harder.
5. **Result size:** a query returning a few dozen entries with 2 attributes differs greatly from exporting tens of thousands of entries with multi-valued attributes or binary data.

Indexes are deployment and configuration characteristics of the LDAP server. **Never assume** every server or every attribute already has suitable indexes. When you need this information, consult directory administrators or use server monitoring tools in an authorized environment.

### Few results do not always mean a cheap query

The filter `(&(objectClass=inetOrgPerson)(uid=lan))` may return only one entry, yet execution cost depends on the server. Conversely, a broad filter capped at 10 results does not prove the query only spent work processing 10 entries. **Size limit caps output**, rather than substituting for sensible base/scope/filter choices.

## 5. Choosing the search base: narrow at the DN level first

Suppose the Spring LDAP application has `ContextSource.base = "dc=example,dc=org"`. The search base passed to `LdapTemplate.search(...)` is then usually a **relative DN**:

| Target location on server | Relative search base in Spring LDAP |
| --- | --- |
| `ou=people,dc=example,dc=org` | `ou=people` |
| `ou=hanoi,ou=employees,ou=people,dc=example,dc=org` | `ou=hanoi,ou=employees,ou=people` |
| `dc=example,dc=org` | Empty DN `""` |

If you pass the full DN `ou=people,dc=example,dc=org` into `LdapTemplate` when a base is already set, the `dc=example,dc=org` suffix may be applied twice. Then the query targets the wrong location even if both scope and filter are right.

**Do not choose a base simply because it is the root already in configuration.** If the goal is reading groups in `ou=groups`, start the search base at groups; if the goal is reading Hanoi employees, start at the Hanoi OU. In multi-tenant or multi-unit systems, constraining the search base per tenant can help prevent wasteful queries, though it **does not replace LDAP server ACL authorization**.

When a base or RDN is selected from input data, build the DN with an API like `LdapName`/`LdapNameBuilder` and restrict it to valid branches. Never perform unchecked string concatenation to form a DN and use it as a search base.

## 6. Selective filters and returning attributes

After choosing base/scope, write the **minimal filter meeting requirements** and request only the attributes actually needed.

Example:

```ldap
(&(objectClass=inetOrgPerson)(uid=lan))
```

This is usually a clearer choice than `(objectClass=*)` when the goal is fetching an account by `uid`. However, an equality filter is truly effective only when the server evaluates it using appropriate schema/matching rules and indexes.

When user input is involved, **do not concatenate raw strings**:

```java
// Avoid: userUid may contain '*', '(', ')', or special characters.
String filter = "(&(objectClass=inetOrgPerson)(uid=" + userUid + "))";
```

Use a builder to escape **filter values**:

```java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
filter.and(new EqualsFilter("uid", userUid));

String encodedFilter = filter.encode();
```

For a "list directory" query, `(objectClass=inetOrgPerson)` may be the right condition, though actual data volume must be considered. If this is a large-scale data export operation, design dedicated pagination, checkpointing, and result reporting; do not run an unbounded search and hold all results in memory.

**Projection** also matters: for example, if the application only needs `uid` and `cn`, request exactly those two attributes. Avoid loading `jpegPhoto`, `userCertificate`, or large attributes not used by the current screen. This reduces transferred data, without changing the search scope itself.

## 7. Spring LDAP: configuring scope and limits for controlled queries

The example below uses Java 17+, `LdapTemplate`, and `SearchControls`. Assume `ContextSource` already configures base `dc=example,dc=org` and a secure LDAP connection.

```java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

record DirectoryPerson(String uid, String cn) {}

public final class PeopleDirectory {
    private final LdapTemplate ldapTemplate;

    public PeopleDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryPerson> findHanoiDirectUsers(String requestedUid) {
        // Search base is fixed to the OU matching the business requirement.
        String relativeBase = "ou=hanoi,ou=employees,ou=people";

        // The requestedUid value is escaped by EqualsFilter.
        AndFilter filter = new AndFilter();
        filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        filter.and(new EqualsFilter("uid", requestedUid));

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setReturningAttributes(new String[] {"uid", "cn"});
        controls.setCountLimit(50); // Client-requested entry count limit.
        controls.setTimeLimit(5_000); // Search time limit, in ms.

        return ldapTemplate.search(
            relativeBase,
            filter.encode(),
            controls,
            (AttributesMapper<DirectoryPerson>) attributes -> {
                Attribute uidAttr = attributes.get("uid");
                Attribute cnAttr = attributes.get("cn");

                String uid = uidAttr == null
                    ? null : (String) uidAttr.get();
                String cn = cnAttr == null
                    ? null : (String) cnAttr.get();

                return new DirectoryPerson(uid, cn);
            }
        );
    }
}
```

For the code above to align with real data, confirm that `inetOrgPerson` objects sit **directly** under the Hanoi OU and the account has permission to read both attributes. `AttributesMapper` handles hidden or absent fields with `null` in the example; the business layer must validate required fields before using them.

Meaning of each limit:

| Setting | Purpose | What must not be inferred |
| --- | --- | --- |
| `ONELEVEL_SCOPE` | Searches only direct children of the Hanoi OU | Does not guarantee people across multiple OUs are found |
| `setReturningAttributes({"uid","cn"})` | Requests only two attributes | Does not narrow the set of entries the filter can match |
| `setCountLimit(50)` | Sets a result entry count limit on the search request | Does not prove at most 50 entries exist in reality |
| `setTimeLimit(5_000)` | Sets a search time limit in milliseconds via JNDI | Not an absolute mechanism capping server CPU/I/O |
| `filter.encode()` | Encodes the filter built via the filter builder | Does not replace permission checks and search base constraints |

JNDI limits and LDAP server limits can interact differently depending on the implementation. When a limit triggers, the client **may receive an error** (such as size/time limit exceeded) or only partial data; the application must treat truncated results as **incomplete**. Never automatically report "no other entries" right after hitting a limit.

### When searching the whole subtree is needed

If business logic genuinely requires finding everyone across multiple child OUs under `ou=people`, make the change deliberately:

```java
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
```

and choose search base `ou=people`. Before widening this on a large DIT, confirm the filter is sufficiently selective, users need data across all tiers, check paging and server limits, and load-test in an appropriate environment. **Changing scope can change the result set**, not just runtime.

### With Spring LDAP query builder

`LdapQueryBuilder` helps build search base and filter safely. However, when explicit control over `SearchControls.ONELEVEL_SCOPE` is required, examples using `LdapTemplate.search` overloads with `SearchControls` express intent directly. Do not infer scope merely from `query().base("ou=people")`: base sets location, scope sets depth.

## 8. Step-by-step testing before running in production

On a DIT with many entries, verify both **correctness** and **operational behavior** before widening scope. A practical workflow:

1. **Obtain the DIT layout from a trusted source:** note root DNs, intermediate OUs, and sample entry locations. No need to dump the entire directory just to understand structure.
2. **Pick verification cases:** one entry directly under the base, one entry in a deeper child OU, one entry outside the branch, and one entry not matching the filter.
3. **Run in a test environment/restricted branch:** start with a narrow base, shallow scope, and selective filter. Grant least-privilege read bind rights.
4. **Cap results and duration:** apply size/time limits; request only DNs or a couple of attributes needed for checking. If blocked by a limit, mark it as an incomplete check.
5. **Verify correctness:** compare the actual DN list against expectations for the base/scope/filter, including entries that must appear and entries that must stay absent.
6. **Measure cost:** observe latency, payload size, entries actually inspected by the server (when the server exposes metrics), CPU/I/O load, and impact on other clients.
7. **Expand scope gradually if needed:** move from a small OU to larger OUs and increase query concurrency in a controlled way; base decisions on measurements and operational thresholds.

**Do not equate a single "fast" run with safety under heavy concurrency.** Many concurrent subtree queries, especially on unindexed attributes, can generate substantial load even if a single isolated query finishes quickly.

### Checking with ldapsearch

Illustrative command using the OpenLDAP command-line client, with hypothetical address and DN:

```bash
ldapsearch -x -LLL -H ldaps://ldap.example.org:636 \
  -D "cn=readonly,ou=system,dc=example,dc=org" -W \
  -b "ou=hanoi,ou=employees,ou=people,dc=example,dc=org" \
  -s one -z 20 -l 5 \
  "(&(objectClass=inetOrgPerson)(uid=lan))" dn uid cn
```

Here `-s one` sets single-level scope, `-z 20` requests the size limit, and `-l 5` requests the time limit in seconds per tool syntax. `-b` is the **full DN** on the server, unlike relative DNs passed into `LdapTemplate` when `ContextSource` already configures a base. `-W` prompts for the password at runtime, avoiding putting passwords directly in command arguments.

When testing with external tools, use an **account with equivalent permissions** to the application if the goal is comparing results. If an LDAP browser uses an admin account while the application uses a read-only account, differing results may stem from ACLs rather than search scope.

**A limited test result is not a full count.** If you request at most 20 entries and receive 20 entries, you cannot conclude only 20 entries exist in total. You must inspect query completion status and use a pagination strategy if completeness is required.

## 9. When results are large: pagination, branch splitting, and error control

If business requirements demand reading many entries, you can combine:

- **Paged results:** use extensions/controls supported by the LDAP server, with controlled page sizes. Spring LDAP supports handling paged results via corresponding search control APIs; configure, test, and track cookies/completion status for your specific server.
- **Splitting queries by OU:** if directory structure is stable and business rules permit, query known branches to reduce per-request scope and simplify recovery on errors.
- **Limiting parallelism:** too many concurrent small queries also create load; enforce concurrency caps, timeouts, and controlled retry policies.
- **Fetching only needed data:** when a screen needs only `uid` and `cn`, do not request every attribute or large binary fields.
- **Tracking progress state properly:** for long data-export jobs, support resumption without treating a truncated result as finished.

Pagination splits **how many results arrive per batch**, without automatically making filters efficient or scopes safer. It also does not inherently provide a consistent snapshot if the directory mutates between pages; never treat an export over changing data as a transactional snapshot unless the server solution provides that guarantee.

If a query hits `SizeLimitExceededException`, `TimeLimitExceededException`, a connection error, or an LDAP server administrative limit, explicitly report that the query **did not complete**. Avoid automatically removing limits or widening scope to "fix" the error. Check business constraints, filters, indexes, permissions, and operational quotas first.

## 10. Common mistakes when evaluating scope

| Symptom | Analysis | Resolution |
| --- | --- | --- |
| One-level at `ou=people` misses accounts | Users sit under `ou=employees/ou=hanoi`, multiple levels deep | Choose a deeper base or subtree if needed |
| Subtree at root returns many unrelated entries | Search base is too broad | Move base to the OU holding target data |
| Filter has `uid=lan` yet finds nothing | Wrong base/scope, schema, ACLs, or value | Check actual DN, scope, matching rule, ACLs |
| Finds a few dozen entries and stops | Client/server hit size/time limit or paging incomplete | Read completion status, design pagination |
| Query returns few results yet is still slow | May lack indexes, unselective filter, server under load | Measure on server, check indexes and filter shape |
| Everything is fast in test yet overloaded in production | Larger DIT, concurrent queries, different OU distribution | Measure under control at representative scale and concurrency |
| Gets DN properly yet misses `cn` | Projection, ACLs, or absent attribute | Check returning attributes and read permissions |
| External CLI query works yet Spring returns wrong results | `ContextSource.base` and relative search base misunderstood | Check both bases and full DNs |
| Using size limit as an assertion of "only N people exist" | Results may be truncated or server returned a limit error | Distinguish complete results from capped results |
| Treating search scope as data authorization | Scope only describes the search set | Configure ACLs on LDAP server, TLS, least-privilege bind rights |

Note the differences among causes:

- **Wrong scope:** entry exists and matches the filter, yet lies outside scope.
- **Wrong filter:** entry lies within scope, yet fails the condition.
- **Insufficient permissions:** entry or attribute is hidden by ACLs, even though DN/scope/filter may be right.
- **System limits:** incomplete results, potentially accompanied by error codes or exceptions.

An effective diagnostic technique is keeping **two factors** fixed and changing **one factor** at a time (base, scope, or filter) on a test branch. This pinpoints the root cause without loosening every parameter at once.

## 11. Design scenario: looking up a user by employee ID

An API needs to find `uid=lan` in an organization with 80,000 users distributed under location OUs. There are two business possibilities:

**Case A – The API always knows the location:** the request carries `location=hanoi` validated against an allowlist of valid locations. The application can pick `ou=hanoi,ou=employees,ou=people` with one-level and filter `(uid=lan)` if user records sit directly under location OUs. This expresses the exact target scope.

**Case B – The API does not know the location:** the same `uid` could reside in any OU under `ou=employees`. One-level at `ou=employees` would miss users in child OUs. Options include subtree with a selective filter and appropriate limits, or a pre-designed DN resolution strategy. **Do not arbitrarily pick one-level just because it looks lighter** when requirements demand searching across all locations.

Before deploying either option to production, answer:

1. Is `uid` genuinely guaranteed unique within the business data region, or can it duplicate across branches?
2. Does the directory have exception OUs, new child levels, or entries moving over time?
3. Is the `uid` attribute indexed for equality searches on the target server?
4. What is the expected concurrent query load and what size/time limits does the server enforce?
5. Must results be strictly complete, or only return the first entry whose DN is verified?

If the same `uid` can appear under multiple OUs, the API must explicitly specify handling for **0, 1, or multiple results**, rather than silently grabbing the first element and treating it as the sole person.

## 12. Self-check practice

Given the test tree:

```text
dc=example,dc=org
└── ou=people
    ├── ou=employees
    │   ├── ou=hanoi
    │   │   ├── uid=lan     (inetOrgPerson)
    │   │   └── uid=minh    (inetOrgPerson)
    │   └── ou=hochiminh
    │       └── uid=hoa     (inetOrgPerson)
    └── ou=contractors
        └── uid=an          (inetOrgPerson)
```

Assume all necessary entries exist, full read permissions are granted, every user has `uid`, and `ContextSource.base = "dc=example,dc=org"`.

**Questions:**

1. With search base `ou=people` and `ONELEVEL_SCOPE`, does filter `(objectClass=inetOrgPerson)` return Lan? Why?
2. To find only the direct children of the Hanoi OU, which relative search base and scope should be used?
3. To find all four users from `ou=people`, which scope should be used? What could the filter be?
4. If `setCountLimit(2)` returns two entries, can you conclude there are only two users?
5. If only `uid` and `cn` are needed, which attributes should be requested? Does this change the scope?
6. A subtree query returns just one entry yet is unusually slow. Can you immediately conclude that subtree is scanning every entry?
7. An API receives a `uid` value from the user: why use `EqualsFilter` instead of raw string concatenation?

**Answers:**

1. No. One-level at `ou=people` evaluates only `ou=employees` and `ou=contractors`, without reaching entries at deeper levels.
2. Base `ou=hanoi,ou=employees,ou=people`, scope `ONELEVEL_SCOPE`. From this base, Lan and Minh are direct children.
3. `SUBTREE_SCOPE` under `ou=people`; filter `(objectClass=inetOrgPerson)` can select all four users in the example.
4. No. A limit of 2 may truncate results or raise a limit error; you must confirm query completion and handle paging/limits when needed.
5. Request `uid` and `cn`. Projection changes only returned attributes, not the entry scope.
6. No. The server may be using indexes or other optimizations; inspect real metrics and server configuration instead of concluding from one outcome.
7. `EqualsFilter` properly escapes special characters in values, reducing the risk of LDAP filter injection and malformed queries.

## 13. Checklist before running on a large DIT

| Item to confirm | Sign of readiness |
| --- | --- |
| **Business purpose** | Clearly documented which entries must be found and which must be excluded |
| **DIT and search base** | Target DNs, OU tiers, and search base relative to `ContextSource` are known |
| **Search scope** | Verified OBJECT/ONELEVEL/SUBTREE matches actual depth |
| **Filter** | Required conditions present, dynamic values escaped, attribute names controlled |
| **Schema and indexes** | Matching rules understood and index characteristics confirmed as needed |
| **Projection** | Requests only attributes used by the application |
| **Limits** | Size/time limits, pagination policy, and incomplete-result detection in place |
| **Permissions and connection** | Least-privilege bind account, server ACLs, TLS, and valid certificates |
| **Testing and monitoring** | Positive/negative test cases, representative measurements, and operational thresholds |
| **Error handling** | Distinguishes not found, multiple results, missing permissions, timeout, and limit exceeded |

## 14. Summary and references

Before searching on a large DIT, understand the **exact shape of the data tree**, choose a **search base close to the needed data**, decide **scope by business depth**, then apply a **selective filter** and **minimal projection**. `OBJECT_SCOPE` evaluates only the base itself, `ONELEVEL_SCOPE` evaluates only direct children, and `SUBTREE_SCOPE` evaluates both the base and all child levels. Do not use a scope so narrow it loses data, nor default to searching from the root when a specific OU can be chosen.

In Spring LDAP, `ContextSource` provides the base context; `LdapTemplate.search` uses a relative search base, filter, and `SearchControls`. Count/time limits, pagination, ACLs, and TLS help govern execution, though **they do not replace measuring on a real directory server**. A limit-truncated query must never be treated as having retrieved complete data.

References:

- [RFC 4511 – Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): SearchRequest, scope, filter, size/time limits, and result codes.
- [RFC 4515 – LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter syntax and escaping.
- [JNDI SearchControls (Java 17)](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/SearchControls.html): scope, returning attributes, count limit, and time limit.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, filter builders, and paged results.
