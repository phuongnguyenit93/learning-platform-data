# Evaluating the Cost of Wildcards and Whole-Tree Searches

## Lesson Objectives

In **Spring Data LDAP**, a Java application can use **LdapRepository** or **LdapTemplate** to query users, groups, and hierarchical directory entries. A query like **(uid=an)** usually targets a very narrow set, whereas **(cn=*an*)** or a **SUBTREE** search from the root of the entire directory may have to evaluate a huge number of entries. This difference affects API latency, LDAP server resources, network traffic, and the ability to serve other concurrent requests.

In the **Performance** chapter, this lesson teaches how to **evaluate the cost of wildcards and whole-tree searches** based on LDAP filter syntax, search scope, indexes, condition selectivity, and how Spring LDAP maps data. The goal is not to ban all wildcards or subtree searches: you need to know when they are necessary, why they can be expensive, and how to measure before optimizing.

After this lesson, you will be able to:

- Distinguish **equality**, **presence**, **prefix substring**, **suffix substring**, and **contains substring** in LDAP filters.
- Distinguish **SearchScope.OBJECT**, **ONELEVEL**, and **SUBTREE**; understand the role of **base DN**.
- Explain the impact of **eq**, **sub**, and **pres** indexes, selectivity, and candidate entry count on query cost.
- Use **LdapQueryBuilder** and **LdapTemplate** to restrict scope, returning attributes, time, and result count.
- Know when to use a **repository** and when to switch to LdapTemplate queries with explicit performance controls.
- Evaluate server-side paging, timeouts, LDAP server limits, and Active Directory-specific constraints.
- Build controlled benchmarks, measuring **p95 latency**, returned entry count, and server impact without turning production into a testbed for heavy queries.

## 1. Two Axes That Determine How Expensive an LDAP Query Is

A minimal LDAP search request specifies:

1. **Search base**: at which DN does the search start?
2. **Search scope**: examine only the base entry, direct children, or the entire subtree?
3. **Filter**: which entries satisfy the condition?
4. **Attributes to return**: which attributes need to be read?
5. **Limits**: maximum results, time limit, paging policy, and server quotas.

Example directory:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   ├── uid=binh
│   └── ou=contractors
│       └── uid=chi
├── ou=groups
│   └── cn=backend
└── ou=services
    └── uid=svc-app
~~~

Two queries with the same filter **(uid=an)** but different bases have different search scopes. Conversely, two queries both searching under **ou=people** using **(uid=an)** vs **(cn=*an*)** can also consume vastly different amounts of resources.

**Rule of thumb:** query cost depends simultaneously on **scope/base**, **filter**, **indexes**, **data distribution**, **required output**, and **directory configuration**. You cannot judge speed merely by spotting an asterisk or the keyword **SUBTREE**.

## 2. What Do Wildcards in an LDAP Filter Actually Mean?

Per LDAP search filter syntax (RFC 4515), an unescaped asterisk **\*** can represent attribute presence or matched segments in a **substring filter**.

| Illustrative Filter | Query Meaning | Condition Type |
| --- | --- | --- |
| **(uid=an)** | uid matches **an** per the attribute's matching rule | Equality |
| **(cn=An*)** | cn starts with **An** | Substring with fixed prefix |
| **(cn=*Tran)** | cn ends with **Tran** | Substring with fixed suffix |
| **(cn=*an*)** | cn contains **an** at any position | Contains substring |
| **(cn=A*n)** | cn starts with **A** and ends with **n**, with arbitrary middle content | Multi-segment substring |
| **(mail=*)** | The mail attribute is present | Presence, **not** matching arbitrary mail strings |
| **(&(objectClass=inetOrgPerson)(uid=an))** | Combines entry type and uid | AND of two conditions |
| **(!(uid=an))** | Entries not matching uid=an | NOT, can be very broad |

### 2.1. Equality Is Not Plain Java String Matching

LDAP **matching rules** are defined per attribute type/schema. For instance, **uid**, **cn**, and **mail** have different normalization, case sensitivity, or comparison rules depending on schema and directory. Thus **(uid=an)** is not necessarily evaluated identically to **"an".equals(value)** in Java.

The fixed portions of substring filters are also governed by matching rules and server indexing. Do not assume **(cn=An*)** is always executed simply by scanning strings from start to finish like a Java loop.

### 2.2. Two Easily Confused Roles of the Asterisk

~~~ldap
(mail=*)          # The mail attribute exists
(mail=*example*)   # mail string contains example
(mail=an*)        # mail starts with an
~~~

**(mail=*)** is a **presence filter**. In practice, if most entries in scope already have **mail**, this condition **provides little selectivity**; it can return most of the dataset.

An asterisk entered by a user meaning a **literal `*` character** must not be passed straight through as a wildcard. Under RFC 4515, a literal asterisk in a filter value must be escaped as **\\2a**. For example:

~~~ldap
(cn=\2a)           # cn equals literal * per matching rule
(cn=*\2a*)         # cn contains literal *
~~~

Similarly, **(**, **)**, backslash, and NUL have their own escaping rules. **DN escaping** and **filter escaping** follow two different syntaxes. Use the proper APIs to construct DNs and filters rather than concatenating raw input strings.

## 3. Why Can Wildcards Increase Cost?

Suppose a branch holds many **inetOrgPerson** entries. A query by specific uid should return only one or a few entries; a query **(cn=*an*)** can match thousands of profiles because **an** appears inside many names.

Cost can arise at several stages:

~~~mermaid
flowchart TD
    A["Receive search base + scope + filter"] --> B["Server determines candidate entries"]
    B --> C["Use index if available and appropriate"]
    C --> D["Evaluate conditions on candidate entries"]
    D --> E["Apply ACLs, limits, and select attributes"]
    E --> F["Encode/send results over the network"]
    F --> G["Spring LDAP decodes and maps to Java objects"]
~~~

| Cost Source | Why It Matters |
| --- | --- |
| **Many candidate entries** | Server must locate/read and evaluate more entries |
| **No suitable index** | Server may have to scan broadly or perform many checks |
| **Low-selectivity filter** | Even with an index, a huge result set still consumes resources |
| **Large subtree** | May include many OUs, groups, service accounts, and unrelated branches |
| **Many returned attributes** | Larger payloads, potentially including multi-valued or binary attributes |
| **Many returned entries** | Higher network, Java object allocation, GC, and RAM cost on the application |
| **Repeated queries** | Many expensive concurrent requests can degrade service for all LDAP clients |

**Leading wildcards are not always slower on every server**, and **indexed queries are not always fast**. Substring indexes can support initial, middle, or final segments; implementation and efficiency depend on the directory backend, matching rules, string length, and value distribution.

### 3.1. Comparing Query Patterns

| Query Pattern | Typical Optimization Potential | Risks to Check |
| --- | --- | --- |
| **(uid=an)** | Can leverage equality index; usually selective if uid is unique by policy | Does index exist? Can uid duplicate across OUs? |
| **(cn=An*)** | Can use initial substring index or server prefix optimization | Prefix too short, many people share the same prefix |
| **(cn=*Tran)** | Depends on suffix index/handling capability | Is an appropriate suffix index configured? |
| **(cn=*an*)** | May require substring-any index and produce large candidate sets | Common substring; easily returns many entries |
| **(cn=*)** | Presence filter, low selectivity if most entries have cn | Presence index rarely helps when attribute is ubiquitous |
| **(objectClass=inetOrgPerson)** | Can use objectClass equality index | Still matches nearly all user accounts |
| **(!(uid=an))** | Negation is usually poorly selective | Almost the entire tree may match |

A two-character prefix like **An** can still be very broad. Changing **(cn=An*)** to **(cn=An Tran*)** may shrink the result set; however, do not treat increasing character count as a guaranteed speedup without measuring against real data.

## 4. Search Scope: OBJECT, ONELEVEL, and SUBTREE

LDAP has three basic search scopes:

| Scope | What Is Examined | Example Base **ou=people,dc=example,dc=org** |
| --- | --- | --- |
| **OBJECT** | Only the entry at the base DN itself | Entry **ou=people** |
| **ONELEVEL** | Only **direct** child entries under the base | **uid=an**, **uid=binh**, **ou=contractors** |
| **SUBTREE** | The base and **all descendant levels** beneath it | **ou=people**, An, Binh, **ou=contractors**, Chi |

If users are all direct children of **ou=people**, ONELEVEL can fit better than SUBTREE because it avoids descending into nested OU branches. However, when user profiles are organized into department sub-OUs, ONELEVEL will miss users.

In Spring LDAP, **SearchScope.SUBTREE** is typically the default in LdapQueryBuilder/LdapTemplate when not specified otherwise. Thus an innocent-looking search method may be scanning **the entire subtree of the base DN**.

### 4.1. Base DN Matters Just as Much as Scope

Suppose ContextSource configures **base=dc=example,dc=org**:

~~~text
base=""            + SUBTREE = search from dc=example,dc=org
base="ou=people"   + SUBTREE = only the tree under ou=people
base="ou=people"   + ONELEVEL = only direct children of ou=people
base="uid=an,ou=people" + OBJECT = only An's entry
~~~

In LdapTemplate's context, these **bases** are DNs **relative to the ContextSource base**. Appending **dc=example,dc=org** twice can produce empty results or a **noSuchObject** error, not merely a slow query.

**Whole-tree search** does not necessarily mean a query with wildcards. For example:

~~~ldap
# Base: dc=example,dc=org; Scope: SUBTREE
(&(objectClass=inetOrgPerson)(uid=an))
~~~

The filter is quite selective, yet the search base is wide. Another query:

~~~ldap
# Base: ou=people,dc=example,dc=org; Scope: ONELEVEL
(cn=*)
~~~

The base/scope is narrower, yet the filter is wide. The actual cost of both queries must be measured; do not guess from a single property.

### 4.2. Choosing Scope by Purpose

- **Entry DN already known:** prefer direct lookup; when searching that single entry specifically, use **OBJECT**.
- **Users known to sit directly under one OU:** try **ONELEVEL**.
- **Nested department OUs exist:** use **SUBTREE** within the business branch, not necessarily from the whole suffix.
- **Company-wide user search:** define target branches, indexes, paging, and limits for that use case; do not assume searching the root is a good default.
- **Searching groups:** search only under the managed group branch rather than scanning every OU when schema and directory layout allow.

## 5. Indexes and Selectivity: Two Concepts That Do Not Replace Each Other

An **index** is a data structure managed by the LDAP server to accelerate lookups. **Selectivity** describes whether a filter condition retains few or many entries relative to the examined set. An indexed filter that matches very many entries can still be expensive; a very selective filter without an index may force checking many entries.

### 5.1. OpenLDAP Example

OpenLDAP supports several index types, commonly:

- **eq:** equality, e.g., **(uid=an)**.
- **sub:** substring, e.g., **(cn=An*)**, **(cn=*an*)** when matching configuration.
- **pres:** presence, e.g., **(mail=*)**.
- Additional index types/details depending on backend and matching rules.

An **illustrative configuration for reading**, not a command to apply blindly:

~~~text
# Format of olcDbIndex in OpenLDAP; config location depends on backend.
olcDbIndex: objectClass eq
olcDbIndex: uid eq
olcDbIndex: cn eq,sub
~~~

In OpenLDAP, substring indexes can be specified more granularly as **subinitial**, **subany**, and **subfinal**. This shows that merely knowing a filter starts or ends with a wildcard is not enough to predict index usage with certainty.

**Do not create indexes indiscriminately**: every index consumes storage, requires maintenance on add/modify/delete operations, and can slow down writes. For attributes present on nearly every entry, a presence index rarely helps. Choose indexes based on real queries, data statistics, and backend administration guidelines.

### 5.2. Active Directory Differs from OpenLDAP

Active Directory DS has its own specifics such as schema **searchFlags**, indexing policies, LDAP search limits, **ANR (Ambiguous Name Resolution)**, and Global Catalog/Partial Attribute Set. Do not copy OpenLDAP **olcDbIndex** settings into AD DS.

If you use the Global Catalog to query across multiple domains, whether an attribute belongs to the **Partial Attribute Set** also affects cross-domain search and read capability. Tuning an index on one DC does not turn the GC into a full replica of all attributes, and a SUBTREE scope from one domain base does not automatically span every domain tree in the forest.

**General lesson:** ask directory administrators **which filters are indexed, on which backend**, which searches are restricted, and how adding indexes affects replication/writes.

## 6. Configuring Cost-Bounded Queries with LdapTemplate

Spring LDAP supports **LdapQueryBuilder** with **base**, **searchScope**, **attributes**, **countLimit**, **timeLimit**, and filters. Combining these controls is often easier to govern than declaring a repository finder without explicit query bounds.

Suppose Spring Boot connects to LDAP over TLS:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-reader,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

**LDAPS** must verify the CA and hostname, and the bind account should hold only necessary read permissions. The directory has **inetOrgPerson** user entries under **ou=people**, some directly under the OU and some in nested OUs.

### 6.1. A Service with Three Query Tiers

~~~java
package org.example.directory;

import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

record PersonSummary(String uid, String cn, String mail) {}

@Service
public class PeopleSearchService {
    private static final String PEOPLE_BASE = "ou=people";
    private static final int MAX_RESULTS = 50;

    private static final AttributesMapper<PersonSummary> MAPPER =
        attrs -> new PersonSummary(
            stringValue(attrs, "uid"),
            stringValue(attrs, "cn"),
            stringValue(attrs, "mail"));

    private final LdapTemplate ldapTemplate;

    public PeopleSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // 1. Equality: fast and clear intent if uid has a suitable index.
    // ONELEVEL is only valid when users live directly under ou=people.
    public List<PersonSummary> findDirectUserByUid(String uid) {
        requireToken(uid, 2, 64);
        return ldapTemplate.search(
            query()
                .base(PEOPLE_BASE)
                .searchScope(SearchScope.ONELEVEL)
                .attributes("uid", "cn", "mail")
                .countLimit(10)
                .timeLimit(1500)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid),
            MAPPER);
    }

    // 2. Prefix search; SUBTREE within the people branch only.
    public List<PersonSummary> findByCnPrefix(String prefix) {
        requireToken(prefix, 3, 40);
        return ldapTemplate.search(
            query()
                .base(PEOPLE_BASE)
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .countLimit(MAX_RESULTS + 1)
                .timeLimit(1500)
                .where("objectClass").is("inetOrgPerson")
                .and("cn").like(prefix + "*"),
            MAPPER);
    }

    // 3. Contains search: only for approved business APIs.
    // Measure performance before enabling on a large directory.
    public List<PersonSummary> findByCnContainsForAdmin(String fragment) {
        requireToken(fragment, 4, 40);
        return ldapTemplate.search(
            query()
                .base(PEOPLE_BASE)
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .countLimit(MAX_RESULTS + 1)
                .timeLimit(1500)
                .where("objectClass").is("inetOrgPerson")
                .and("cn").like("*" + fragment + "*"),
            MAPPER);
    }

    private static void requireToken(String value, int min, int max) {
        if (value == null
                || value.length() < min || value.length() > max
                || !value.matches("[A-Za-z0-9 .'-]+")) {
            throw new IllegalArgumentException(
                "Invalid search criteria");
        }
    }

    private static String stringValue(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        if (attribute.size() != 1) {
            throw new IllegalArgumentException(
                "Attribute is multi-valued: " + name);
        }
        Object raw = attribute.get();
        if (!(raw instanceof String result)) {
            throw new IllegalArgumentException(
                "Attribute is not a string: " + name);
        }
        return result;
    }
}
~~~

**Important notes on the code:**

1. **findDirectUserByUid** uses **ONELEVEL**, so it **will not find** users located inside **ou=contractors** under **ou=people**. This is a semantic choice, not an unconditionally applicable "optimization".
2. **findByCnPrefix** uses **like(prefix + "*")** and **findByCnContainsForAdmin** uses **like("*" + fragment + "*")**. The asterisks are added deliberately by the **application**; the regex constrains input so users cannot supply arbitrary wildcards. If Unicode must be supported, build appropriate validation without dropping length/scope limits.
3. **LdapQueryBuilder.like(...)** constructs a substring filter; it is not equivalent to **is(...)** for equality. Never pass **like(rawUserInput)** when users could supply wildcard characters and expand the filter arbitrarily.
4. **countLimit(51)** does not replace paging and **does not guarantee receiving all 51 results**. The server may enforce tighter quotas, return a size limit error, or return partial results. Do not rely solely on receiving MAX_RESULTS + 1 to conclude whether results were truncated.
5. **timeLimit(1500)** specifies the LDAP-level search time limit (milliseconds in this API); do not treat it as an **end-to-end timeout** covering DNS, TCP, TLS, bind, pooling, and the entire HTTP request. Add connection/read timeouts and API time budgets as well.
6. **attributes("uid", "cn", "mail")** avoids returning every attribute on each entry. When entries hold binary/multi-valued fields, bandwidth and memory savings become even clearer.

**Do not expose this example as an unrestricted public search API:** result limits, timeouts, regex validation, and scope are only part of the picture. The application also needs authorization for contains searches, rate limiting, and directory resource protection.

### 6.2. When the DN Is Already Known: Avoid Unnecessary Searches

If the user model **definitely** uses uid as the RDN, you can build the DN with **LdapNameBuilder** and look it up directly:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "an")
    .build();

PersonSummary person = ldapTemplate.lookup(
    relativeDn,
    (AttributesMapper<PersonSummary>) attrs ->
        new PersonSummary(
            (String) attrs.get("uid").get(),
            (String) attrs.get("cn").get(),
            attrs.get("mail") == null
                ? null : (String) attrs.get("mail").get()));
~~~

This snippet lives inside a service that already has **ldapTemplate**. DN lookup fits querying a single entry whose name is known. However, an LDAP directory may use **cn** instead of **uid** as the RDN: in that case you must **search by the uid attribute to obtain the real DN**, rather than fabricating a fixed uid DN and falsely concluding the user does not exist.

### 6.3. With Spring Data LDAP Repositories

Sample ODM entity:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    public PersonEntry() {}
    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }
}
~~~

Repository:

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
~~~

**findByUid** keeps code concise and typically fits equality lookups. However, if you need different **scopes, time/count limits, or attribute projections** per use case, consider Spring Data LDAP's **@Query** or use **LdapTemplate** as shown above.

Example with **@Query** (annotation **org.springframework.data.ldap.repository.Query**):

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;
import org.springframework.ldap.query.SearchScope;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    @Query(
        value = "(&(objectClass=inetOrgPerson)(uid={0}))",
        searchScope = SearchScope.SUBTREE,
        countLimit = 20,
        timeLimit = 1500
    )
    List<PersonEntry> findBoundedByUid(String uid);
}
~~~

Parameter **{0}** is bound by Spring Data LDAP rather than manual string concatenation. Although **countLimit** and **timeLimit** help reduce the risk of pulling too many results, this is still a directory access call and you must check whether results were truncated/limited by the server. The **base** of **@Query** and **@Entry** must be checked against the ContextSource base so the search does not target the wrong scope.

**Do not assume JPA features apply by default to LDAP repositories.** LDAP repository pagination/sorting capabilities differ from JPA; when you need to retrieve a large result set cleanly, study LDAP server-side paging or partition queries by branch instead of assuming **Page<PersonEntry>** works automatically for LDAP.

## 7. Optimizing from Filter to Returned Data

An optimization sequence that is usually more effective than "index every attribute" proceeds in order:

### 7.1. Pick the Smallest Search Base That Meets Business Needs

For example, an API managing only full-time staff uses **ou=employees** instead of **dc=example,dc=org**, provided employee entries actually live under that branch. If the directory splits into **ou=engineering** and **ou=sales**, the application can target the relevant branches or reorganize the use case.

**Do not narrow scope at the cost of losing valid data.** If users live across nested OUs, ONELEVEL can be a functional bug. Before changing scope, verify with a checklist which entries must be returned.

### 7.2. Prefer Exact Match First, Then Widen Only as Needed

For example, in a staff search UI:

1. If the user enters a properly formatted **employee ID/uid**, use equality on the identifier attribute.
2. When searching by name, prefer a sufficiently long prefix combined with a branch or another condition.
3. Enable contains search only when genuinely required by business rules, restricted by permissions, and measured against real data.

Avoid logic like "as soon as 1 character is typed, send **(cn=*a*)** from the root of the entire directory." One request may look small, but high request volume or many concurrent clients will amplify the cost.

### 7.3. Combine Useful Conditions; Do Not Decorate with Broad Filters

Example:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=an))
(&(objectClass=inetOrgPerson)(department=Engineering)(cn=An*))
~~~

Combined conditions can shrink the candidate set when attributes are indexed and data is sufficiently selective. However, **objectClass=inetOrgPerson** usually matches most user entries and may not add much filtering power. If **department** is unindexed or unreadable, the benefit may differ from expectations.

**Do not try to force execution order by reordering operands in an AND filter**: the server may optimize and choose its evaluation strategy depending on the backend. Rely on vendor-supported logs/explain/tracing tools.

### 7.4. Return Only Required Attributes

When the client only displays uid, cn, and mail, return those three fields instead of requesting all attributes. For large entries, multi-valued attributes (such as memberships), photos, or binary data, returning everything can substantially increase bandwidth and Java mapping cost.

If an ODM repository always maps a full entity, consider a projection/DTO or LdapTemplate's **AttributesMapper** for list endpoints; avoid running an extra lookup per user if the needed attributes can be fetched directly in the search result. **N+1 lookups** also create excessive round trips.

### 7.5. Bound Result Counts and Execution Time

- **countLimit**: protects against returning an unbounded number of entries in a single search; does not guarantee the underlying dataset is small.
- **timeLimit**: caps server-side search processing per the API, but does not replace connection timeouts.
- **Server size/time limits**: may be stricter than what the client requests. The server can return errors, partial results, or reject operations per policy.
- **Rate limiting and concurrency control**: prevents many heavy requests from exhausting directory resources together.
- **UI/API contract**: distinguish "found up to N results" from "retrieved all matching results"; never falsely report no data just because the server truncated a query.

## 8. Paging Does Not Mean a Cheaper Query

**LDAP Simple Paged Results Control** (RFC 2696) lets a client retrieve results page by page if supported by the server. Spring LDAP provides template-level paging APIs/support, requiring proper control usage and cookie tracking across the paged session.

Key points to remember:

1. Paging can reduce **client memory** and the number of entries transferred per round trip while providing controlled streaming.
2. Paging **does not automatically reduce the number of entries the server must examine** to produce the full result set. Fetching all 50 pages can still represent a very heavy overall query.
3. Paging uses a server-provided **cookie/state**; do not invent SQL-style offsets and treat them as LDAP paging.
4. Result ordering is not necessarily stable without appropriate sorting and when data is mutating; do not treat page counts as proof against duplicates or omissions in every scenario.
5. The LDAP server may impose limits on page size, time, total entries, concurrent paged searches, and account privileges.
6. On Active Directory, limits like **MaxPageSize** and retrieving large multi-valued attributes via **ranged retrieval** are separate concerns; paging an entry list does not automatically fetch all values of a huge **member** attribute.

Paging should be **part of an approved strategy for large datasets**, not a license for every client to continuously scan **(objectClass=*)** across the entire directory.

## 9. Measure Performance Instead of Guessing

A trustworthy performance test holds constant the **server**, **dataset**, **cache state**, **indexes**, **queries**, **concurrency**, **base/scope**, **attributes**, and **TLS/network conditions**. Comparing two queries across two different directories without controlling these factors easily leads to wrong conclusions.

### 9.1. Metrics to Track

| Metric | Question It Helps Answer |
| --- | --- |
| **p50/p95/p99 latency** | How slow are typical requests and the slow tail? |
| **Actual entries returned** | Is the filter broader than needed? Were results truncated? |
| **Candidate/entries examined** (if exposed by server) | How many entries did the server evaluate to answer the query? |
| **Index hits / unindexed searches** (if logged by server) | Did the filter use an appropriate index? |
| **Directory server CPU/IO/RAM** | Where is infrastructure load increasing? |
| **Response size / attribute count** | What are the bandwidth and client mapping costs? |
| **Timeouts / sizeLimitExceeded / referrals** | Was the query capped or chased across other servers? |
| **Request rate and concurrent connections** | Can a query that looks fine alone withstand real load? |

**p95** is a latency percentile of measured requests, not a universal threshold for all directories. For example, a target like **p95 ≤ 200 ms** only has meaning when established by the project team alongside an SLA, data scale, and measurement window; do not use an assumed number to declare a server optimized.

### 9.2. Designing a Comparison Table

Instead of writing down imagined measurements, set up a table to fill from experiments:

| Filter | Base/scope | Verified Index | Results | p95 | Notes |
| --- | --- | --- | --- | --- | --- |
| **(uid=an)** | people/ONELEVEL | eq(uid) yes/no | Measure | Measure | Exact match reference |
| **(cn=An*)** | people/SUBTREE | sub(cn) yes/no | Measure | Measure | Prefix long enough? |
| **(cn=*an*)** | people/SUBTREE | subany yes/no | Measure | Measure | Contains can be very broad |
| **(cn=*)** | people/SUBTREE | pres(cn) yes/no | Measure | Measure | Low-selectivity presence? |
| **(uid=an)** | suffix/SUBTREE | eq(uid) yes/no | Measure | Measure | Impact of widening base |

Run each measurement group multiple times, controlling warm-up, load duration, and concurrency; do not compare an uncached first request against a cached request. Record timed-out or server-rejected queries as well, not only successful ones.

### 9.3. Verifying with `ldapsearch`

Against a test directory permitting simple bind over LDAPS:

~~~bash
# Look up a specific user ID, direct child of ou=people.
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one -z 50 -l 2 \
  "(&(objectClass=inetOrgPerson)(uid=an))" uid cn mail
~~~

~~~bash
# Prefix name search in the people subtree, still bounded by limits.
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub -z 50 -l 2 \
  "(&(objectClass=inetOrgPerson)(cn=An*))" uid cn mail
~~~

In **ldapsearch**, **-s one/sub** specifies scope, **-z 50** is the client-requested size limit, and **-l 2** is the CLI time limit in seconds; in **LdapQueryBuilder.timeLimit(1500)** the value is in **milliseconds**. Never copy time values between the two APIs without checking units.

Use a read-only test account, enter passwords via **-W**, and verify certificates. Do not print or send personal LDAP data, passwords, or filters containing sensitive data to public logs.

### 9.4. Server Logs and Administration Tools

OpenLDAP can emit logs to observe searches, candidates, and unindexed lookups, depending on backend and log level. AD DS provides its own search diagnostics/events, including expensive/inefficient LDAP search indicators depending on auditing configuration. Evaluate these signals alongside:

- Normalized/redacted search base DN, scope, and filter.
- Indexes actually present on that backend.
- Entries returned vs. candidates examined by the server.
- System latency and concurrency at measurement time.
- Result stability during paging or replication.

Enable detailed logging only under approved monitoring procedures. **Do not leave verbose directory-wide logging enabled indefinitely**, because search filters and entry DNs can contain personal data and add system load.

## 10. Common Performance Pitfalls and Anti-Patterns

| Anti-Pattern | Impact | Fix |
| --- | --- | --- |
| Searching **(cn=*a*)** after a single typed character | Huge candidate sets and nonstop requests | Debounce UI, enforce minimum prefix, restrict branch and rate |
| Searching from **dc=example,dc=org** when only the user OU is needed | Scope covers many unrelated branches | Use **ou=people** or appropriate base |
| Using default **SUBTREE** without knowing data placement | Scans across nested OUs | Confirm structure and use ONELEVEL if valid |
| Using **ONELEVEL** mechanically | Misses users in nested OUs | Check functional requirements before narrowing |
| Adding **(mail=*)** to "optimize" a search | Presence may have very low selectivity | Use more selective business conditions |
| Only raising **countLimit** to avoid paging errors | Server/client still process large data volumes | Use paging or split workloads, capping total work |
| Using **(objectClass=*)** for every list API | Scans nearly the entire tree and returns unrelated data | Restrict entry type, base, and attributes |
| Fetching all entries then filtering in Java | Wastes network, memory, and application CPU | Push valid conditions into the LDAP search filter |
| Loading full entities for short list views | Transfers unnecessary data/attributes | Return only attributes needed by the screen |
| Running N extra lookups after searching N users | Multiplies LDAP round trips | Fetch needed attributes in the search, consider suitable batching |
| Indexing every attribute | Increases storage and update overhead | Choose indexes from measured query workloads |
| Treating **0 results** from a timed-out query as "no user found" | Breaks business logic and can cause authorization bugs | Distinguish empty success from errors/limits |
| Building filters via string concatenation and raw wildcards | LDAP injection risk and unintended scope expansion | Use filter builders, allowlists, and input validation |

## 11. Testing Performance and Correctness

Use OpenLDAP or an equivalent target directory with a test dataset containing many entries, nested OUs, duplicate names, realistic prefix distributions, and documented index configurations. If the target environment is Active Directory, test against an equivalent AD DS setup, because indexes, schemas, referrals, Global Catalog, and search limits differ from OpenLDAP.

| Test Case | Action | Expectation |
| --- | --- | --- |
| Equality | Search by specific uid | Returns matching entry per scope without widening filter |
| Prefix | Search **cn=An*** with sufficient prefix length | Returns matching prefix; verify index and result count |
| Contains | Search **cn=*an*** in an authorized context | Observe actual cost; results are bounded |
| Literal wildcard | Search a string containing a literal **\*** character | Asterisk is escaped and not treated as wildcard |
| ONELEVEL | Search under **ou=people** with child OUs | Users in grandchild OUs are not returned |
| SUBTREE | Same filter using SUBTREE | Users in grandchild OUs appear if filter and ACLs match |
| Narrow base | Search only inside business OU | No entries returned outside the OU |
| Wide base | Search from suffix in controlled test | Compare latency/candidates and entry count vs narrow base |
| Result limit | Produce more matches than limit | Application handles truncation/size limit properly |
| Time limit | Send heavy test query with time limit | Does not treat timeout as a valid empty result |
| Permission | Bind account without read access to an OU | No data leaked beyond ACLs |
| Missing index | Test on managed test server with/without index | Record difference after controlling cache and load |
| Concurrent search | Increase workers per test plan | Measure p95/p99, server load, and limit errors |
| Multi-valued attr | Entries with large/many attribute values | Projection avoids pulling unneeded data |

### 11.1. Timing Java Code Without Turning Tests into Uncontrolled Benchmarks

A single measurement with **System.nanoTime** helps initial investigation:

~~~java
long started = System.nanoTime();
List<PersonSummary> result = peopleSearchService.findByCnPrefix("An");
long elapsedNanos = System.nanoTime() - started;

// Log entry count and duration, avoiding raw PII/LDAP credentials.
System.out.printf(
    "entries=%d, latencyMs=%.2f%n",
    result.size(), elapsedNanos / 1_000_000.0);
~~~

**Do not use a single run to claim p95/p99**, do not include Spring context startup time inside a query measurement, and do not count timed-out queries as successful zero-entry runs. Real applications should use **Micrometer/observability** or a proper load-testing tool to gather percentiles over many requests alongside server logs and network monitoring.

### 11.2. Bounding Test Load

- Run against authorized test datasets and test LDAP servers; do not fire high-frequency broad wildcard queries at production.
- Start at low load, ramp up with monitoring, and stop when hitting limits or impacting other clients.
- Record schema, indexes, server version, seed data, base, scope, filter, and request sizing.
- Measure cold cache and warm cache separately when needed; never mix states and draw false conclusions.
- After any index change, confirm reindexing has finished before comparing runs.

## 12. Design Checklist Before Promoting an LDAP Search to Production

1. **Goal:** Does the API need a single entry, a small list, or a large-scale export?
2. **Locating:** If DN is known, use lookup; otherwise pick base and scope matching the tree layout.
3. **Filter:** Prefer equality/high selectivity; allow wildcards only for approved requirements.
4. **Input:** Never accept raw filters/DNs from users; validate and escape for the right context.
5. **Indexes:** Ask administrators about real indexes/matching rules; never guess from attribute names.
6. **Limits:** Set count/time limits, network timeouts, paging if needed, and API rate/concurrency limits.
7. **Projection:** Fetch only needed attributes; avoid N+1 reads.
8. **Permissions & TLS:** Use LDAPS/StartTLS with valid certificates and a least-privilege bind account.
9. **Correctness:** Verify ONELEVEL/SUBTREE results, nested OUs, duplicates, referrals, pagination, and server limits.
10. **Observability:** Track p50/p95/p99, result counts, errors, and directory CPU/IO impact.

## 13. Summary and Practice Exercises

**Wildcards and whole-tree searches do not automatically mean bad queries.** They become expensive when filters have low selectivity, indexes are missing or mismatched, bases are overly broad, too many attributes are returned, or many clients issue queries concurrently. Conversely, even a good equality index will not make a query cheap if the filter matches almost the entire directory.

In **Spring Data LDAP**, **LdapRepository** keeps common queries concise, while **LdapTemplate/LdapQueryBuilder** provides direct control over search base, scope, attributes, and limits. Measure against a production-like directory before changing index configuration, verify optimizations never drop valid data, and never disable permission checks or TLS.

**Exercises:**

1. Given a tree **ou=people → ou=contractors → uid=chi**, explain why **ONELEVEL** does not find Chi whereas **SUBTREE** can.
2. Compare **(uid=an)**, **(cn=An*)**, **(cn=*an*)**, and **(cn=*)** by expected selectivity. Why must you check indexes before concluding how fast they are?
3. If a user wants to search for **An*Tran** where the asterisk is a literal character, how must the filter escape it under RFC 4515?
4. Write an LdapTemplate query searching by **cn** prefix, base **ou=employees**, scope **ONELEVEL**, returning only **uid/cn**, with finite time and count limits.
5. Design a benchmark comparing equality, prefix, and contains queries on the same dataset. Which metrics should you track and which variables must you control?
6. Why does **server-side paging** not allow skipping request limits or ignoring directory scan cost?
7. Give a scenario where switching **SUBTREE** to **ONELEVEL** produces wrong business results. What integration test would you write to catch it?
8. Distinguish an **LDAP size limit/time limit** error from a normal empty search result and describe how the API should report each.

### References

- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515) — wildcards, equality/presence/substring, and escaping.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511) — search base, scope, filter, and LDAP results/limits.
- [RFC 2696 — LDAP Control Extension for Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696) — server-side paging.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html) — query builder, searchScope, countLimit, timeLimit, and like.
- [Spring LDAP — LdapQueryBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html) — query construction methods and defaults.
- [Spring Data LDAP — Query annotation API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/Query.html) — filter binding, scope, and repository query limits.
- [OpenLDAP 2.6 Administrator's Guide — Indexing and Tuning](https://project.openldap.org/doc/admin26/guide.html) — equality/presence/substring indexes and performance trade-offs.
