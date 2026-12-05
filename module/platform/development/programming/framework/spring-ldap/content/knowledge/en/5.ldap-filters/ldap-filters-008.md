# Distinguishing LDAP Filters from Post-Read Java Conditions

## Lesson objectives

In **SPRING_LDAP**, we often need to select directory entries that satisfy a given condition. Filtering can happen in two places:

- **LDAP filter:** sent inside the search request; the **directory server** decides which entries satisfy the condition before returning data to the client.
- **Java condition:** runs inside the JVM **after** the application receives LDAP data, such as `if`, `Predicate`, or `Stream.filter(...)`.

Both approaches can produce the same displayed list on a small dataset. However, they differ in **network transfer cost**, **comparison rules**, **memory usage**, **pagination**, **access control**, **error handling**, and **server optimization potential**. Understanding this boundary helps Spring applications use `LdapTemplate`, `LdapClient`, or LDAP ODM more efficiently and safely.

After this lesson, you will be able to:

1. Accurately distinguish filters evaluated on the LDAP server from predicates evaluated in Java.
2. Choose base DN, scope, filter, and attribute list for a search request.
3. Decide which conditions belong in LDAP and which must remain in the application layer.
4. Distinguish how LDAP compares values from Java's `String.equals`, `endsWith`, numeric/string comparisons, and `null` values.
5. Recognize the impact on pagination, size limits, access permissions, filter escaping, and performance.
6. Write Spring LDAP examples and test result sets both **before** and **after** Java filtering.

## 1. Scenario: finding employees in a department with a company email

Suppose a directory server manages user entries under `ou=People,dc=example,dc=org`. Sample entries:

| Entry (RDN) | `departmentNumber` | `mail` | Matches department 42 and company email? |
| --- | --- | --- | --- |
| `uid=lan` | `42` | `lan@example.org` | Yes |
| `uid=mai` | `42` | `mai@partner.net` | No, different domain |
| `uid=nam` | `17` | `nam@example.org` | No, different department |
| `uid=huy` | `42` | Missing `mail` | No, no email yet |

The sample entries are assumed to belong to `inetOrgPerson`. This is learning data: department attributes may have different names or schemas in a real directory and must be verified before implementation.

We want a list of people in department `42` with an email ending in `@example.org`. There are two approaches.

**Approach A — The LDAP server filters both conditions**

```ldap
(&(objectClass=inetOrgPerson)(departmentNumber=42)(mail=*@example.org))
```

On the dataset above, given a matching schema and matching rule, the server selects Lan and returns only that entry to the application.

**Approach B — LDAP filters department, Java filters email**

LDAP filter:

```ldap
(&(objectClass=inetOrgPerson)(departmentNumber=42))
```

The server may return **Lan, Mai, Huy**. The application then filters:

```java
List<Person> result = peopleFromLdap.stream()
        .filter(p -> p.mail() != null
                && p.mail().endsWith("@example.org"))
        .toList();
```

The final result in this example is still Lan, yet the application **received three entries instead of one**. With hundreds of thousands of employees, the difference in transferred and decoded entries can be substantial. Still, you cannot assume both approaches always return identical results on real data: **LDAP matching rules** can differ from Java's `String.endsWith` semantics.

## 2. Where do the two filtering steps sit in the Spring LDAP flow?

```mermaid
flowchart TD
    A["Spring application"] --> B["SearchRequest: base DN, scope, LDAP filter, attributes"]
    B --> C["Directory server: evaluates filter against schema and ACLs"]
    C --> D["Returns only matching and readable entries/attributes"]
    D --> E["LdapTemplate / LdapClient / ODM mapping"]
    E --> F{"Additional rules in Java?"}
    F -->|Yes| G["Predicate or Stream.filter"]
    F -->|No| H["Return business results"]
    G --> H
```

| Criterion | LDAP filter (on server) | Java condition (post-read) |
| --- | --- | --- |
| **Execution location** | Directory server | Application JVM |
| **Dataset inspected** | Entries within base DN/scope per access permissions | Entries already returned to the client |
| **Language** | LDAP filter syntax (RFC 4515) | `if`, `Predicate`, `Stream`, Java logic |
| **Comparison rules** | Server's LDAP schema and matching rules | Java operators and data types |
| **Network traffic** | Can reduce entries transferred | Does not reduce entries already sent to the JVM |
| **Indexes** | Server can use indexes for filtered attributes | Java only processes the received result set |
| **External data** | Cannot directly access application-only data | Can combine session state, config, and business data |
| **Pagination** | Condition applied before server builds result pages | Filtering received entries can leave pages short of rows |
| **Authorization** | Server must enforce ACLs independently of filters | Does not replace ACLs and application permissions |

**Core principle:** The filter in a SearchRequest decides **which entries the LDAP server selects**; Java predicates decide **which entries to keep after the client receives data**.

### Base DN, scope, and attribute list are separate choices

Example query:

```text
Base DN: ou=People,dc=example,dc=org
Scope  : SUBTREE
Filter : (&(objectClass=inetOrgPerson)(departmentNumber=42))
Attrs  : uid, cn, mail
```

- **Base DN** is the branch where the search starts.
- **Scope** decides whether to check the base entry (`BASE`), immediate children (`ONELEVEL`), or the entire subtree (`SUBTREE`).
- **Filter** decides which entries match.
- **Attributes** decides which attributes are requested back for each matching entry.

In the example above, `departmentNumber` appears in the **filter** but not in `Attrs`, so the client must not assume it will appear in the returned entries. If Java needs to re-check the department after reading, it must explicitly request that attribute from the server. When LDAP can filter it directly, fetching extra attributes only to filter a second time is usually unnecessary.

In Spring LDAP, `ContextSource` may already configure the base `dc=example,dc=org`. Then `base("ou=People")` in a query is **relative** to that configured base; do not repeat the suffix twice.

## 3. Conditions that belong in the LDAP filter

For attributes already present in the directory with suitable matching rules, prefer placing conditions in the search request:

| Requirement | LDAP filter | Meaning |
| --- | --- | --- |
| Account ID equals lan | `(uid=lan)` | Equality |
| Has an email | `(mail=*)` | Presence |
| Department 42 and has email | `(&(departmentNumber=42)(mail=*))` | AND |
| Surname Nguyen or Tran | `(|(sn=Nguyen)(sn=Tran))` | OR |
| Does not match uid lan | `(!(uid=lan))` | NOT under LDAP semantics |
| Email has example suffix | `(mail=*@example.org)` | Substring, per matching rule |
| Name starts with Lan | `(cn=Lan*)` | Substring |
| Belongs to user object class | `(objectClass=inetOrgPerson)` | Entry classification |

LDAP supports operators such as AND (`&`), OR (`|`), NOT (`!`), equality, presence, substring, and a few other matching forms. It does **not** provide a general mechanism to run arbitrary Java expressions or call an application service inside the directory server.

For instance, `(mail=*@example.org)` is also **not strictly equivalent** to Java's `mail.endsWith("@example.org")` if the LDAP matching rule is case-insensitive while the Java expression is case-sensitive.

### Testing from the command line with `ldapsearch`

In a test environment with TLS enabled and a read-only account:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "ou=People,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(departmentNumber=42)(mail=*@example.org))" \
  uid cn mail
```

Here `uid cn mail` is the **returned attribute list**, not part of the filter. Depending on the server, permissions, and data, results may be empty or omit certain attributes. `-W` prompts for the password interactively; never put passwords in commands, source code, or logs.

## 4. Pushing conditions down to the server with Spring LDAP

Suppose a Spring Boot application already has the Spring LDAP dependency and configuration:

```properties
spring.ldap.urls=ldaps://ldap.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=cn=svc-reader,ou=Services,dc=example,dc=org
spring.ldap.password=${LDAP_BIND_PASSWORD}
```

These are illustrative values. TLS must properly verify the server certificate, secrets must be managed securely, and the service account's bind permissions must be scoped appropriately.

### 4.1. Searching in LDAP with `LdapQueryBuilder`

Java 17 example using a `record`:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

record PersonRow(String uid, String fullName, String mail) {}

class DirectoryPeopleRepository {
    private final LdapTemplate ldapTemplate;

    DirectoryPeopleRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<PersonRow> findByDepartment(String departmentNumber) {
        LdapQuery ldapQuery = query()
                .base("ou=People")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("departmentNumber").is(departmentNumber);

        return ldapTemplate.search(ldapQuery, (Attributes attrs) ->
                new PersonRow(
                        firstString(attrs, "uid"),
                        firstString(attrs, "cn"),
                        firstString(attrs, "mail")
                ));
    }

    private static String firstString(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        if (attr == null || attr.size() == 0) {
            return null;
        }
        Object value = attr.get();
        return value instanceof String ? (String) value : null;
    }
}
```

Walkthrough:

1. `base("ou=People")` and `SearchScope.SUBTREE` bound the tree scope.
2. `where(...).and(...)` creates an **LDAP filter** for the server, not a Java filter over objects.
3. `attributes("uid", "cn", "mail")` reduces the attributes requested; `departmentNumber` can still be used in the filter without being returned.
4. `ldapTemplate.search` maps server results into `PersonRow`.
5. The mapper handles `null` when an attribute is absent. For multi-valued attributes, `firstString` is only an example for single-valued fields; do not use this helper when business logic needs all values.

If you also need to filter by email suffix and the server supports it properly, add the substring condition in the **LDAP filter** using your version's filter builder API. Never construct filter strings by directly concatenating user input.

### 4.2. What is wrong with "read everything then filter in Java"?

The snippet below may run on a small dataset, but scales poorly when entry counts grow:

```java
List<PersonRow> allPeople = ldapTemplate.search(
        query().base("ou=People")
               .attributes("uid", "cn", "mail", "departmentNumber")
               .where("objectClass").is("inetOrgPerson"),
        attrs -> new PersonRow(
                firstString(attrs, "uid"),
                firstString(attrs, "cn"),
                firstString(attrs, "mail")
        )
);

List<PersonRow> companyEmail = allPeople.stream()
        .filter(p -> p.mail() != null
                && p.mail().endsWith("@example.org"))
        .toList();
```

The example does not even filter by department yet: to check department in Java as well, you would have to map `departmentNumber` into the DTO or fetch more fields. More importantly, all the discarded entries already crossed the network, got decoded, and sat temporarily in JVM memory. At larger scales, this also hits LDAP server size limits.

Server-side filtering is not guaranteed to be fast in every case: cost depends on indexes, schema, entry count, server, and network. Still, whenever an LDAP condition is supported with the right semantics, **filtering earlier on the server reduces unnecessary data sent to the client**.

## 5. When are Java conditions needed after reading data?

Some conditions **do not exist in LDAP data** or depend on application logic. For example, a directory page has a "favorites" filter marked by the current user; the `favoriteUids` set lives in the application and is not stored in LDAP.

Appropriate flow:

1. The LDAP filter selects **candidates in department 42**.
2. Java further filters candidates against the user's `favoriteUids` set.

```java
import java.util.List;
import java.util.Set;

List<PersonRow> favoritesInDepartment(
        DirectoryPeopleRepository repository,
        String departmentNumber,
        Set<String> favoriteUids) {

    List<PersonRow> candidates =
            repository.findByDepartment(departmentNumber);

    return candidates.stream()
            .filter(p -> p.uid() != null)
            .filter(p -> favoriteUids.contains(p.uid()))
            .toList();
}
```

With the dataset at the start of the lesson, LDAP filtering for department 42 returns Lan, Mai, and Huy. If `favoriteUids` is `{"lan", "nam"}`, Java keeps only **Lan**: Nam is in the favorites set, but was already excluded by the department filter on the LDAP server.

Conditions that commonly require Java or another business service:

| Condition | Why it cannot go straight into a standard LDAP filter |
| --- | --- |
| Profile is in the viewer's current favorites list | This data belongs to the application, not the LDAP entry |
| Ranking via an algorithm and non-LDAP data | LDAP filters do not execute arbitrary Java code |
| Business rule check using output from another service | The LDAP server has no context from that service |
| Display rules varying by session or UI configuration | Belongs to application state |
| Transforming data into DTOs and formatting for UI | Post-query processing, not server-side entry selection |

If there are only a few `favoriteUids` and their exact DNs are known, another design can search or `lookup` those entries directly. If counts are very large, consider dedicated indexes, caching, or an application-level store. Choose the solution based on query volume and data size rather than mechanically "filtering everything in Java" or "turning every condition into a massive LDAP filter".

### Do not equate UI filtering with authorization

The "favorites" condition above only determines what is displayed. If the application needs to control **which user is allowed to view which entry**, enforce an explicit authorization policy before returning data, and restrict the LDAP service account's permissions appropriately. Java `.filter(canView)` executed after loading data **does not replace** LDAP ACLs.

## 6. Semantic differences that easily cause bugs

Even when two filters look similar, LDAP and Java can yield different results.

### 6.1. Schema-based comparison and matching rules

LDAP stores values according to **attribute syntax** and evaluates assertions using the **matching rule** bound to the attribute type. Rules can specify case folding, whitespace normalization, and comparison behavior.

For example, if the `mail` attribute has case-insensitive substring matching:

```ldap
(mail=*@example.org)
```

can match the value `LAN@EXAMPLE.ORG`. In Java, however:

```java
"LAN@EXAMPLE.ORG".endsWith("@example.org") // false
```

does not match. Never assume `equalsIgnoreCase`, `toLowerCase`, or `String.compareTo` automatically replicates an LDAP matching rule; clarify business rules and test against the target schema and server.

### 6.2. Multi-valued attributes

A group can have multiple `member` values:

```ldif
dn: cn=Developers,ou=Groups,dc=example,dc=org
objectClass: groupOfNames
cn: Developers
member: uid=lan,ou=People,dc=example,dc=org
member: uid=mai,ou=People,dc=example,dc=org
```

The LDAP filter:

```ldap
(member=uid=mai,ou=People,dc=example,dc=org)
```

matches the group if **one** `member` value matches under the matching rule. In Java, calling only `attrs.get("member").get()` can grab an arbitrary value and miss the rest. To evaluate thoroughly in Java, iterate through every value of the attribute—or use an LDAP filter if it expresses the requirement accurately.

Group schemas differ across OpenLDAP, AD DS, and other directory servers; do not assume every server uses `member` or `memberOf` identically.

### 6.3. Missing attributes and negation logic

If an entry lacks `mail`:

- The Java mapper may return `null`. A `null` can also occur because the client **did not request** `mail` or lacked permission to read it.
- The LDAP presence filter `(mail=*)` checks attribute presence within the query scope under LDAP semantics and active permissions.
- The negated LDAP filter `(!(mail=*@example.org))` is not automatically equivalent to negating a Java expression that might throw a `NullPointerException`.

LDAP filter evaluation semantics include an **Undefined** state in certain cases (in addition to TRUE/FALSE). Applying NOT to undefined expressions cannot be reduced to two-valued Java booleans in every scenario. When you want people **who have an email, not under a specific domain**, combine presence with negation according to the schema and test against the real server, for example:

```ldap
(&(mail=*)(!(mail=*@example.org)))
```

For multi-valued attributes, a negated condition must also be read as "no value satisfies that assertion", rather than simply checking the first value in Java.

### 6.4. Data types, diacritics, and whitespace

Some LDAP attributes have syntaxes such as DN, integer, generalized time, or binary values. A Java mapper may receive types other than `String`. Coercing everything to strings before comparing easily introduces bugs and must be checked against the schema.

Test edge cases thoroughly:

- Letter casing: `LAN@example.org` and `lan@example.org`.
- Names with spaces or Unicode: `Nguyễn Văn An`.
- Entries with missing attributes or multi-valued attributes.
- Values containing special LDAP filter characters.
- Attributes whose ordering or substring matching rules differ from Java expectations.

**Two conditions are truly equivalent only when verified over the same candidate set, comparison rules, and missing/multi-valued handling.**

## 7. Filtering in Java can break pagination semantics

Suppose the LDAP server returns a page of 100 entries, and Java keeps only 12 entries after `Stream.filter`:

```text
LDAP page 1: 100 entries
Java filter: 12 matching entries
UI         : displays 12
LDAP page 2: may still contain more entries matching the Java condition
```

If the UI requires **20 profiles per page**, fetching 20 LDAP entries and filtering in Java will not guarantee 20 rows. Nor can you deduce the final total result count from the entry count of one pre-filtered page.

Choose a suitable strategy:

1. If the condition can be expressed in LDAP, **place it in the search filter before paginating**.
2. If Java filtering is unavoidable, fetch candidate pages in a bounded loop until enough matching items are collected or data runs out; manage cursors and totals against the **final filtered set**.
3. If conditions are complex and data is large, consider a dedicated index/data structure or a search API built for composite queries.

Server return limits, paged results, time limits, and attribute counts are **independent** knobs. Requesting fewer attributes does not limit the number of entries. Java `.limit(20)` only truncates the already-downloaded list; it does not alter the limit inside the executed `SearchRequest`.

### Per-layer performance considerations

| Mechanism | Primary effect |
| --- | --- |
| Base DN and scope | Bounds the directory region evaluated |
| LDAP filter and server indexes | Selects matching entries and can optimize evaluation |
| Returned attribute list | Reduces which fields per entry cross the network |
| Size/time limits and LDAP paging | Bounds result count and execution time per client/server support |
| Java post-filter | Filters received entries using external logic/data |
| Connection/context pooling | Can lower context setup cost when configured properly |
| TLS | Protects transport and credentials; requires certificate verification |

Do not enable pooling indiscriminately across contexts with different bind identities or StartTLS flows without checking interactions among pooling, TLS, and permissions; that is an operational concern separate from where filtering runs.

## 8. Security: preventing LDAP injection and separating authorization

**Never build an LDAP filter by concatenating user input**:

```java
// UNSAFE: input can distort LDAP filter syntax.
String ldapFilter = "(&(objectClass=inetOrgPerson)(uid="
        + uidFromRequest + "))";
```

LDAP filter syntax (RFC 4515) reserves special characters such as `*`, `(`, `)`, backslash, and NUL. Without context-appropriate encoding, input can turn an intended value into an operator, wildcard, or different filter.

Pass values through a **filter-building API**:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

var ldapQuery = query()
        .base("ou=People")
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(uidFromRequest);
```

`LdapQueryBuilder` separates filter structure from values that need escaping. `LdapNameBuilder` is for **DNs/RDNs**; DN escaping rules (RFC 4514) differ from filter escaping rules (RFC 4515). Never reuse one escape function for both.

### A valid Java filter can still accompany an unsafe access flow

If the LDAP service account has overly broad read permissions and the application loads all profiles before applying:

```java
people.stream()
      .filter(person -> canCurrentUserView(person))
      .toList();
```

then before filtering runs, those profiles have already crossed the network, the mapper, and JVM memory. A logging bug, debug dump, or alternate code path could expose unauthorized data. Ensure you:

- Define **ACLs on the directory server** and use a least-privilege bind identity.
- Restrict base DN, scope, filter, and attribute list to each feature's needs.
- Enforce application authorization aligned with user requirements in addition to LDAP ACLs.
- Use **LDAPS or StartTLS** with certificate/hostname verification; never disable certificate checks just to make a connection succeed.
- Never log passwords, sensitive attributes, or unnecessary diagnostic payloads.

LDAP search only retrieves data; it **does not prove the signed-in user is authenticated**. Authentication uses bind or an appropriate identity mechanism; authorization is a separate server/application decision.

## 9. Never turn LDAP errors into an empty list

Java filters should only run on **successful search results**. Avoid doing this:

```java
// SEMANTICALLY WRONG: directory error turns into an empty search result.
try {
    return repository.findByDepartment(department);
} catch (Exception e) {
    return List.of();
}
```

The directory server can return connection errors, timeouts, invalid credentials, insufficient permissions, bad filters, or size limit errors. Spring LDAP maps many access failures to its exception hierarchy; classify errors according to your API/version and return appropriate business responses.

| Situation | Outcomes that must be distinguished |
| --- | --- |
| Search succeeded, no entry matched | Legitimate empty result |
| Received 100 entries, Java filter discarded all | Empty post-processed result; LDAP entries existed initially |
| Cannot connect to LDAP | Infrastructure error, dataset unknown |
| Invalid bind credentials | Authentication error |
| Account lacks permission to search branch or attribute | Authorization error, depending on server behavior |
| Query exceeded size/time limit | Partial results or limit error; check API contract |

"No user found" because the Java filter rejected candidates is not equivalent to the entry not existing. When callers need clear business states, keep **not found in LDAP**, **failed application criteria**, and **query failed** distinct.

## 10. Measuring three strategies fairly

On the four sample entries from the start of the lesson, compare:

| Strategy | LDAP filter | Java condition | Entries returned by LDAP (sample fixture) |
| --- | --- | --- | --- |
| **A** | Dept 42 **and** mail `*@example.org` | No extra filtering needed | 1 |
| **B** | Dept 42 only | Filter email suffix | 3 |
| **C** | Only `objectClass=inetOrgPerson` | Filter department and email, if required attributes were loaded | 4 |

These are **counts derived from hypothetical data**, not production benchmarks. For C, filtering department in Java requires requesting and mapping `departmentNumber`; mapping only `PersonRow(uid, cn, mail)` as in the earlier example **would lack the information** needed to do so.

When measuring in practice:

1. Keep the **server, base DN, scope, bind account, and dataset** constant.
2. Test A, B, and C with the exact same output requirements.
3. Record **entries returned by the server**, entries kept by Java, and the requested attribute list.
4. Measure bytes transferred, network time, mapping time, filter time, and total latency with proper tooling.
5. Repeat enough iterations to smooth out caching, pooling, TLS handshakes, and server variance.
6. Verify identical displayed output per business requirements, especially for case variations and missing values.

Do not assume the strategy returning fewer entries **always** takes less time: filter evaluation cost depends on server schemas and indexes. Optimization conclusions require measurements and semantic verification.

## 11. Testing conditions on both sides

Unit tests can verify Java predicates independently of LDAP:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

class PostFilterTest {
    @Test
    void keepsFavoritesOnlyAmongLdapCandidates() {
        List<PersonRow> ldapCandidates = List.of(
                new PersonRow("lan", "Lan Nguyen", "lan@example.org"),
                new PersonRow("mai", "Mai Tran", "mai@partner.net"),
                new PersonRow("huy", "Huy Le", null)
        );

        Set<String> favorites = Set.of("lan", "nam");
        List<String> output = ldapCandidates.stream()
                .filter(p -> favorites.contains(p.uid()))
                .map(PersonRow::uid)
                .toList();

        assertEquals(List.of("lan"), output);
    }
}
```

The test above only verifies **Java-side filtering**; it does not prove the right LDAP filter was sent. Write integration tests against a test directory with controlled fixtures:

| Test case | What to verify |
| --- | --- |
| Filter department 42 | Server returns the exact candidates in department 42 |
| Filter department 42 and company email | Server result set aligns with schema/matching rules |
| Attribute in filter omitted from projection | Used for filtering without appearing automatically in response |
| Missing/`null` email | Mapper and post-filter do not throw errors |
| Uppercase email | Detect divergence between LDAP substring and Java `endsWith` |
| Multi-valued attributes | No values lost when Java needs to inspect all of them |
| Input containing `*`, `(`, `)`, or backslash | Filter builder does not turn input into syntax |
| Paging with post-filter | Does not drop valid items from subsequent pages |
| Insufficient bind permissions or lost connection | Reports failure distinctly from empty results |
| Untrusted TLS certificate | Refuses to send credentials over an insecure connection |

If using `LdapClient`'s fluent API or ODM, check the exact API for your Spring LDAP version. Filtering Java objects **after** ODM mapping is still client-side filtering; it is not automatically translated into an LDAP search filter.

## 12. Decision tree and exercise

```mermaid
flowchart TD
    A["Entry selection condition"] --> B{"Is condition data in LDAP?"}
    B -->|No| C["Use LDAP for narrow candidates, filter further in Java"]
    B -->|Yes| D{"Does LDAP matching rule fit requirement?"}
    D -->|Yes| E["Put condition in LDAP filter"]
    D -->|No| F["Coarse filter in LDAP, exact check in Java"]
    C --> G["Verify scope, projection, ACLs, paging"]
    E --> G
    F --> G
    G --> H["Test semantics, performance, and errors"]
```

**Comprehensive exercise:** Build a directory listing feature for department `42` with a "favorites only" toggle. Use `ContextSource` and `LdapTemplate` in a test environment.

1. Create a search with base `ou=People`, scope `SUBTREE`, and filter combining `objectClass=inetOrgPerson` and `departmentNumber=42`.
2. Request only `uid`, `cn`, and `mail`, map to `PersonRow`, and handle missing attributes.
3. When the favorites toggle is enabled, filter in Java using `favoriteUids.contains(person.uid())`; when disabled, keep the LDAP result set.
4. Compare with an approach that loads all of `ou=People` and filters department in Java.
5. Test before/after result sets, missing `mail`, uppercase letters, pagination, and connection failures.
6. Record measurements and explain why UI row count alone cannot prove LDAP filtered correctly.

**Acceptance criteria:** With the Lan/Mai/Nam/Huy fixture, LDAP selects Lan, Mai, and Huy for department 42; if `favorites` contains only Lan and Nam, Java ultimately keeps Lan. The application never confuses empty results with LDAP errors, never concatenates raw input into filters, and never requests unused attributes.

### Self-check

**Question 1.** Does `stream().filter(...)` reduce the number of entries transferred by the LDAP server?

**Answer:** No. It only filters elements from the already-received collection. To reduce entries sent by the server, use an appropriate base, scope, and LDAP filter.

**Question 2.** The LDAP filter uses `departmentNumber`. Can Java automatically read that attribute if the request only returns `uid cn mail`?

**Answer:** Never assume so. Attributes used in a filter are not automatically returned; if Java needs one, request it explicitly.

**Question 3.** Why is `(mail=*@example.org)` not necessarily equivalent to `mail.endsWith("@example.org")`?

**Answer:** LDAP uses the schema's matching rule; Java uses `String` rules, which can differ especially regarding case sensitivity and normalization.

**Question 4.** Why is Java filtering on the first LDAP page insufficient to conclude all matches have been found?

**Answer:** Subsequent pages may still contain entries that satisfy the Java condition; pagination must follow a strategy aligned with the final filtered set.

**Question 5.** Why should you avoid catching every LDAP exception and returning `List.of()`?

**Answer:** It disguises authentication errors, missing permissions, timeouts, or network outages as false empty results.

## Summary

**LDAP filters** are executed by the directory server before returning entries, governed by base DN, scope, schema, and matching rules. **Java conditions** run after data reaches the application; they are useful for rules relying on non-LDAP data or application logic. Both approaches may return identical results on a small dataset, yet they are not equivalent in cost, semantics, or security.

In **SPRING_LDAP**, use `LdapQueryBuilder` to express LDAP conditions and `LdapTemplate.search` (or the corresponding `LdapClient`/ODM API) to fetch a narrow candidate set. Only then apply Java filtering for conditions that truly require application logic. Also enforce **attribute projection, least-privilege permissions, TLS, timeouts, paging, pooling**, and error testing to keep directory access safe and reliable.

### References

- **RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol**: search request, filter, results, and limits.
- **RFC 4512 — LDAP: Directory Information Models**: schemas and attribute types.
- **RFC 4515 — LDAP: String Representation of Search Filters**: filter syntax and escaping.
- **RFC 4517 — LDAP: Syntaxes and Matching Rules**: value comparison semantics.
- **Spring LDAP Reference Documentation**: `LdapQueryBuilder`, `LdapTemplate`, `LdapClient`, LDAP ODM, error handling.
- **Java SE JNDI API**: `Attributes`, `Attribute`, `SearchControls`.
