# LDAP Server Attribute Indexing and Query Impact

A **Spring LDAP** query can return a single account yet still take several seconds if the directory server has to inspect hundreds of thousands of entries to find it. Conversely, a condition with an **appropriate index** helps the server quickly narrow down the candidate set to match. Because indexes are built and maintained **on the LDAP server**, performance does not depend solely on Java code or `LdapTemplate`.

This lesson belongs to the **Performance** chapter of **SPRING_LDAP**. You will learn about equality, presence, substring, and approximate indexes; how schema, matching rules, base DN, scope, filters, and indexes relate; effects on user/group lookups; how to write index-friendly queries with `LdapQueryBuilder`, `LdapTemplate`, and `LdapClient`; and how to collaborate with administrators to measure, add, or tune indexes while preserving TLS security, access permissions, and query correctness.

> **Scope:** LDAP is a protocol; how indexes are built, selected, and instrumented is an implementation detail of the directory server (OpenLDAP, Active Directory, 389 Directory Server, etc.). No attribute or index syntax guarantees identical behavior across every server.

## 1. What problem does an LDAP server index solve?

Suppose a directory stores 800,000 entries under `dc=example,dc=org` and needs to find the account with `uid=alice`:

```ldap
Base DN: ou=people,dc=example,dc=org
Scope:   SUBTREE
Filter:  (&(objectClass=inetOrgPerson)(uid=alice))
Attrs:   uid, cn, mail
```

If the server has a suitable equality index on `uid`, it can use a lookup structure based on normalized values to quickly identify candidate entries. Without an index, or when an index cannot be used due to the filter or matching rule, the server may have to examine a much larger set of entries.

```mermaid
flowchart TD
    A["Spring LDAP sends SearchRequest"] --> B["LDAP server reads base, scope, filter, ACL"]
    B --> C{"Index usable for predicate?"}
    C -->|Yes| D["Fetch candidate set via index"]
    C -->|No / unusable| E["Examine many entries in scope"]
    D --> F["Re-evaluate filter and read ACLs"]
    E --> F
    F --> G["Build SearchResultEntry with requested attributes"]
    G --> H["LdapTemplate / mapper receives results"]
```

An index works at the **candidate selection** stage, but does not eliminate all other work: the server may still need to evaluate remaining filter predicates, check ACLs, read attributes, transfer results, and record statistics. Nor can a good index rescue an API that attempts to load tens of thousands of entries with large photos.

### Three counts to distinguish

| Quantity | Meaning | Illustrative example |
| --- | --- | --- |
| **Entries in search scope** | Entries covered by base DN and search depth | 500,000 entries under `ou=people` |
| **Candidates / examined** | Entries inspected by the server while running the filter, per optimizer and indexes | Possibly only a few entries if `uid` is indexed |
| **Matched / returned entries** | Entries passing filter and ACLs that are returned, subject to limits | 1 entry (Alice) |

**One returned result does not mean one candidate examined.** An unindexed search can still return a single entry after scanning nearly the entire branch. Conversely, an index narrows candidates, yet the server may still filter further and discard some entries.

A ratio describing condition selectivity is:

```text
Match ratio = matching entries / entries in scope

Hypothetical example: 1 / 500,000 = 0.0002%
```

This is the **result ratio**, not a measurement of candidates actually examined by the server. Server statistics are required to verify whether an index was used.

## 2. Common index types

Many LDAP servers support building indexes for different matching operations. Names and support levels depend on the product and backend.

| Index type | Related filter | Role | Caution |
| --- | --- | --- | --- |
| **Equality** (`eq`) | `(uid=alice)`, `(mail=alice@example.org)` | Exact value lookup using an equality matching rule | Index must match schema and matching rule |
| **Presence** (`pres`) | `(mail=*)` | Accelerates checking whether an attribute exists | If almost every entry has `mail`, the condition remains unselective |
| **Substring** (`sub`) | `(cn=Al*)`, `(cn=*ali*)` | Supports certain substring queries | Can consume heavy disk space and may not assist all wildcard patterns evenly |
| **Approximate** (`approx`) | `(cn~=Alice)` | Fuzzy matching via server-supported rule/algorithm | Results and indexing are highly product-specific |
| **Server-specific index** | Per product control/attribute/matching rule | E.g., full-text search or schema-flagged indexed attributes | Never assume it is part of standard LDAP |

Do not call `(cn=*Alice*)` an equality lookup; it is a substring filter. Creating an equality index on `cn` does not necessarily speed up substring searches. Similarly, a presence index does not substitute for an equality index when querying `uid=alice`.

### 2.1. Equality index: typical choice for identifiers

Commonly evaluated fields include `uid`, `mail`, `employeeNumber`, `member`, or schema-specific identifier attributes. In Microsoft Active Directory, common examples are `sAMAccountName` and `userPrincipalName`, though uniqueness, partition/domain scope, and index status must be verified individually.

Examples:

```ldap
(uid=alice)
(mail=alice@example.org)
(member=uid=alice,ou=engineering,ou=people,dc=example,dc=org)
```

The `member` predicate uses a DN as an **attribute value**; DN indexing and DN matching rules must be properly supported by the server. For `groupOfNames`-style group schemas, querying groups containing a user is a scenario where an equality index on `member` is particularly worth evaluating. However, servers may organize membership or backlinks differently, so never apply an index configuration blindly.

**An equality index does not enforce uniqueness.** Two entries can share the same `uid` value unless prohibited by server schema/policy. Applications using `searchForObject` or authenticating by uid must explicitly handle 0, 1, and multiple entries.

### 2.2. Presence index: "has attribute" is not necessarily selective

The filter:

```ldap
(mail=*)
```

can be indexed for attribute presence checks. Yet if 95% of entries have `mail`, the result count remains huge. A presence index only helps identify candidates; **it does not reduce returned entry count** when business logic asks for all matches.

Instead of pulling every account with an email and filtering `uid` in Java, use a more precise filter:

```ldap
(&(mail=*)(uid=alice))
```

The `uid=alice` predicate is usually the strongly selective part when backed by an appropriate equality index. Adding `(mail=*)` also changes the business semantics: only return accounts that have an email.

### 2.3. Substring index: convenient for name searches, but costly

These filters behave differently:

```ldap
(cn=Ali*)
(cn=*lice)
(cn=*lic*)
(cn=*a*)
```

Servers can use substring indexes for initial/final/any fragments, though algorithms and effectiveness vary by implementation. A filter with a tiny fragment such as `*a*` usually matches too many entries and can remain very expensive even when indexed.

Application-side safeguards:

1. Enable substring searches only when the use case truly requires them.
2. Enforce minimum input length, debounce in the UI, and cap displayed results.
3. Prefer exact identifier lookups or prefix searches if business design permits.
4. Benchmark workloads with common names, Unicode data, long names, and collisions.
5. Confirm that substring indexing works effectively on your target server before scaling up.

**Do not switch an equality filter to a substring filter simply for user convenience while ignoring the cost.** Large-scale free-text name search is sometimes better served by a dedicated search index rather than forcing LDAP to perform full-text matching.

### 2.4. Approximate matching and differing semantics

`(cn~=Alice)` is an approximate filter in LDAP syntax, yet **there is no single standard approximate matching algorithm** across all servers. Some directories do not support approximate match or lack an index for the associated matching rule; results can diverge sharply from expectations.

Before using it, verify:

- Whether the attribute defines a corresponding approximate matching rule.
- Whether the directory server implements and indexes that rule.
- Whether results handle language, diacritics, and case folding appropriately.
- Candidate counts, latency, and error rates at scale.

Never use an approximate lookup to uniquely identify an account for login.

## 3. Schema and matching rules determine what an index means

LDAP servers do not necessarily index raw byte strings verbatim. The **schema** defines attribute types, syntaxes, and matching rules such as equality and substring. A server may normalize values (e.g., case, whitespace, or DN formatting) before building index keys and matching filters.

Hypothetical examples:

```text
uid:        case-insensitive equality per specific schema/server
member:     DN matching rule
cn:         directory string; may use a substring matching rule
objectGUID: Active Directory-specific binary/identifier data
```

Therefore:

- Never assume `uid=ALICE` and `uid=alice` are always equivalent or distinct: check the actual equality matching rule.
- Never treat Java's `String.equalsIgnoreCase` as an exact substitute for LDAP matching rules.
- Binary attributes, UUIDs, and DNs have distinct encodings and escaping rules requiring appropriate filters.
- A custom attribute lacking a matching rule or index may gain no benefit from a simple equality filter.
- Schema and ACLs also affect **result visibility**; "entry not found" is not enough to conclude the server missed it or the index is broken.

**An index must match the actual matching operation required by the filter**, not merely the attribute name. Never conclude indexing succeeded simply because a config file lists an attribute name; compare before/after query statistics.

## 4. Base DN, scope, and filter: indexes do not make them irrelevant

Even a well-indexed equality lookup benefits from a tight base DN:

| Configuration | Meaning | Trade-off |
| --- | --- | --- |
| Base `dc=example,dc=org` + `SUBTREE` | Searches the entire tree | Broad coverage; may touch extra branches/ACLs |
| Base `ou=people,dc=example,dc=org` + `SUBTREE` | Searches only people and child OUs | Fits accounts distributed across nested OUs |
| Base `ou=engineering,ou=people,dc=example,dc=org` + `ONELEVEL` | Direct child entries under engineering only | Potentially faster, but misses users in child OUs |
| Base as exact DN + `OBJECT` | Checks a single entry whose DN is known | Avoids broad searches when a trusted identifier is known |

Never pick `ONELEVEL` just to make a benchmark chart look better if business logic requires finding users in nested OUs. Nor should you widen to the root simply because one DN wasn't found; the cause could be a wrong base, wrong filter, ACLs, or a missing entry.

### Relationship diagram

```mermaid
flowchart TD
    A["Business requirement"] --> B["Select base DN and scope"]
    A --> C["Select filter and matching rule"]
    B --> D["Eligible entry scope"]
    C --> E["Index-eligible predicates"]
    D --> F["Server chooses search strategy"]
    E --> F
    F --> G["Evaluate ACLs, return needed attributes"]
    G --> H["Correct results + measurable latency"]
```

Expression order inside an `AND` filter **does not guarantee evaluation order** on the directory server. For example, these two filters:

```ldap
(&(objectClass=inetOrgPerson)(uid=alice))
(&(uid=alice)(objectClass=inetOrgPerson))
```

have identical logical meaning, aside from unusual edge cases beyond this example. The server optimizes based on indexes and statistics; reordering filter clauses is not a fix for missing indexes.

### How AND, OR, NOT affect candidate counts

- `(&(uid=alice)(objectClass=inetOrgPerson))` is the intersection of two conditions; if `uid` is highly selective and indexed, the server can start from a tiny candidate set.
- `(|(uid=alice)(mail=alice@example.org))` is the union of two branches. If one branch is unindexed or broad, OR cost can climb.
- `(!(accountStatus=inactive))` is a negation on an **illustrative, non-universal attribute**; it can match most entries and struggle to use indexes.
- `(objectClass=*)` usually matches broadly; with `SUBTREE` at the root it can generate heavy load.

Not every LDAP server plans queries the same way. When a composite filter is slow, collect real diagnostics instead of guessing from Boolean syntax.

## 5. Writing selective queries in Spring LDAP

Consider an `LdapContextSource` configured with base `dc=example,dc=org` and a service account granted only needed read permissions. We want to look up a user by uid, returning just a few attributes:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

record UserSummary(String uid, String commonName, String email) {}

class IndexedUserLookup {
    private final LdapTemplate ldapTemplate;

    IndexedUserLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<UserSummary> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn", "mail")
            .countLimit(2)
            .timeLimit(2000)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        return ldapTemplate.search(query,
            (AttributesMapper<UserSummary>) attrs -> new UserSummary(
                stringOrNull(attrs, "uid"),
                stringOrNull(attrs, "cn"),
                stringOrNull(attrs, "mail")
            )
        );
    }

    private static String stringOrNull(Attributes attrs, String id)
            throws NamingException {
        Attribute attr = attrs.get(id);
        return attr == null || attr.size() == 0
            ? null
            : String.valueOf(attr.get());
    }
}
```

Key takeaways:

1. `.where("uid").is(uid)` builds an **equality filter** per Spring LDAP semantics; the input value is escaped to prevent altering LDAP filter structure.
2. `.base("ou=people")` uses a **relative** base when `ContextSource` sets base `dc=example,dc=org`. Do not append the suffix twice.
3. `.searchScope(SearchScope.SUBTREE)` finds users inside nested child OUs as well.
4. `.attributes("uid", "cn", "mail")` trims returned payload; **it does not create or modify indexes**.
5. `.countLimit(2)` can help spot multiple matches when a unique identifier is expected; handle 0/1/multiple results and server size/time limit errors explicitly.
6. `.timeLimit(2000)` bounds query-level search time, distinct from JNDI's `com.sun.jndi.ldap.connect.timeout` and `com.sun.jndi.ldap.read.timeout`.
7. A query with a selective filter **does not prove an index exists**; inspect server configuration and statistics.

With `LdapClient`, command structure varies by API version, yet you still need equivalent base, filter, scope, attributes, and limits. ODM maps entries to objects and does not configure server indexes. When mapping entities with many attributes, fetch only required fields instead of assuming indexing eliminates transfer costs.

### Why must filters escape input values?

Suppose a user supplies `alice*)(objectClass=*)`. Concatenating directly:

```java
// Do not do this: input can alter the filter structure.
String filter = "(uid=" + uid + ")";
```

can open LDAP injection, return extra entries, or create an unintentionally broad query. Use Spring LDAP's `LdapQueryBuilder` or `EqualsFilter` to escape **values** per RFC 4515. If input constructs a DN or base DN, use a dedicated **DN** escaping mechanism such as `LdapNameBuilder`; filter escaping and DN escaping do not substitute for each other.

## 6. Finding groups by member: a distinct indexing example

An authorization service may ask "Which groups does Alice belong to?". In the `groupOfNames` schema, groups typically hold a multi-valued `member` attribute containing member DNs.

```ldap
Base:   ou=groups,dc=example,dc=org
Scope:  SUBTREE
Filter: (&(objectClass=groupOfNames)(member=uid=alice,ou=people,dc=example,dc=org))
Attrs:  cn
```

When there are many groups and each group has many `member` values, equality lookup on `member` can be efficient **when** the server maintains a suitable index. However:

- `groupOfNames` and `member` represent one model; other schemas may use `groupOfUniqueNames`/`uniqueMember`, `memberOf`, or custom structures.
- The `member` value is a DN that must go through proper filter builder/escaping rules, never raw string concatenation.
- `memberOf` may be a computed backlink or operational attribute on some servers; never assume it is always present or indexed.
- An index on `member` can grow large and add write overhead when memberships churn frequently; measure write load and actual index size.

Corresponding query code:

```java
LdapQuery query = LdapQueryBuilder.query()
    .base("ou=groups")
    .searchScope(SearchScope.SUBTREE)
    .attributes("cn")
    .countLimit(200)
    .where("objectClass").is("groupOfNames")
    .and("member").is(userDn);
```

`countLimit(200)` is purely illustrative; if a user can belong to over 200 groups, a truncated list **must not be treated as complete authorization data**. Use pagination or an explicit business limit contract; **never make authorization decisions from incomplete results**.

## 7. Indexes are administered on the server, not in client code

A common misconception is thinking that calling `LdapTemplate.search(...)` or `.where("uid").is(...)` automatically instructs the server to create an index. In reality:

- Spring LDAP **builds and sends LDAP requests**, receives results, and maps data.
- The **directory server** defines schemas, matching rules, storage backends, and indexes, and chooses query plans.
- Modifying indexes requires dedicated administrative privileges. A service account used for regular reads/authentication **does not need** and should not hold index-modification permissions.
- Adding or changing indexes may require rebuilding and generate substantial load; it must go through managed change control.

### 7.1. Conceptual configuration example for OpenLDAP

With an appropriate OpenLDAP backend (such as MDB) and an administrator-reviewed configuration, index definitions might look like this:

```ldif
# Illustrates olcDbIndex attribute syntax in cn=config.
# NOT a ready-to-apply LDIF patch.
olcDbIndex: objectClass eq
olcDbIndex: uid eq
olcDbIndex: mail eq
olcDbIndex: cn sub
olcDbIndex: member eq
```

Notes:

- `olcDbIndex` lives on the **database backend** configuration entry, not on user entries under `ou=people`.
- Exact database DN location, schemas, and supported index types depend on version, backend, and topology.
- The lines above are **not a default set to enable blindly**. Indexes like `cn sub` or `member eq` can significantly increase disk and index-maintenance cost.
- Adding an index config does not automatically mean existing entries are fully indexed; for deployments requiring rebuild/reindex, follow version/backend-safe procedures with verified backups and maintenance windows.
- When administrators edit multi-valued config attributes, avoid accidentally replacing active index entries.

**Never** run `cn=config` writes or production reindexing solely based on a tutorial. That is the responsibility of LDAP server operators with proper privileges, change procedures, and verified rollback plans.

### 7.2. Active Directory and other directories

In Active Directory, indexing capabilities may tie to schema attributes such as `searchFlags` and per-attribute properties. Certain attributes are indexed by design; some searches are influenced by domain partitions, Global Catalog, link-values, ACLs, and product-specific optimizations. Modifying schema/indexes has wide impact and can trigger replication across domain controllers.

In 389 Directory Server or other products, index administration, rebuilding, and query statistics also use product-specific syntax. **Never copy OpenLDAP `olcDbIndex` syntax into Active Directory** or treat one vendor's example as a universal LDAP standard.

### 7.3. Process for requesting an index from administrators

A well-justified change request should include:

1. **Use case:** uid lookup at login, user group lookup, name autocomplete, or periodic sync.
2. **Filter template:** e.g., `(&(objectClass=inetOrgPerson)(uid={escapedValue}))`, actual base and scope, without sensitive values.
3. **Current load:** requests/sec, concurrency, p50/p95/p99 durations, hit and miss queries.
4. **Server evidence:** candidate/examined counts, index hit/miss metrics, or product-supported diagnostics.
5. **Proposed index:** attribute, equality/presence/substring type, corresponding matching rule.
6. **Estimated cost:** index storage size, add/modify/delete/rename latency, rebuild CPU/I/O, replication impact.
7. **Safety assessment:** permission scope, any ACL/schema changes, maintenance window, and rollback plan.
8. **Acceptance criteria:** identical business results, meaningful latency reduction, and write workloads remaining within SLO.

## 8. Indexes are not free: impact on writes and operations

Whenever an entry is added, modified, or deleted, the directory server may need to update affected indexes. More indexes do not automatically make the overall system faster.

| Cost | What can happen when adding an index | How to check |
| --- | --- | --- |
| **Storage capacity** | Index data grows, potentially large for multi-value/substring | Monitor disk/index size per backend |
| **Write CPU** | Must compute/update index keys | Benchmark add/modify/delete under realistic workloads |
| **I/O and cache** | New indexes compete for cache with other data | Watch page faults, I/O wait, cache hit ratios |
| **Replication** | Schema/config/index changes and rebuilds affect topology | Check vendor docs and replica status |
| **Rebuild duration** | Reindexing existing data can consume heavy resources | Schedule and measure on production-scale staging |
| **Locks and downtime** | Some rebuild operations may require downtime or alter query serving | Follow product-specific procedures |
| **Operational complexity** | Must monitor stale/corrupt indexes and schema changes | Health checks, backups, rollbacks, alerting |

An attribute queried once a month is rarely worth an expensive substring index. Conversely, an attribute queried hundreds of times per second via equality can deliver huge value. Base decisions on **query frequency, selectivity, existing indexes, and update costs**.

Even with the right index, the server can still be slow when:

- A filter matches tens of thousands of entries that must all be read and returned.
- Returning attributes include photos, certificates, or huge multi-valued fields.
- Heavy write/replication load evicts index caches from RAM.
- The application's pool is exhausted or TLS connections continuously churn.
- Queries execute against a different replica/partition than the one inspected.
- The server must evaluate complex ACLs across large result sets.

Therefore, view performance across the entire path, from application request to LDAP response.

## 9. Measuring whether an index is used and beneficial

A timing wrapper solely around `ldapTemplate.search(...)` reports **client-side latency**, which combines connection pool waits, TCP/TLS/bind if triggered, server processing, network transfer, and mapping. To evaluate index effectiveness, observe the **server** as well.

| Signal | Measurement source | Used to answer |
| --- | --- | --- |
| Query count and throughput | App / LDAP server | Which searches run most frequently? |
| End-to-end p50/p95/p99 | App timer / tracing | How long do users actually wait? |
| Search execution time | LDAP server logs/metrics | Is the server itself slow? |
| Candidate / examined count | Server diagnostics, if available | Is the server inspecting too many entries? |
| Index utilization / notes | Server diagnostic logs, if available | Did the query use an appropriate index? |
| Returned entries and bytes | Client / server | Is the result set or attribute payload too large? |
| Bind / connection / pool wait | App, JNDI, pool | Is slowdown from network/context or indexing? |
| CPU, I/O, cache, and disk | LDAP server | Where is server/index load bottlenecked? |
| Write throughput and latency | LDAP server | Did adding an index slow add/modify/delete? |
| Errors, size/time limits | App and server | Are queries truncated or timing out? |

Not all directory products expose candidate counts or explain plans through identical APIs. Use the official diagnostics of your running server rather than guessing from filter syntax.

### Illustrative measurements (completely hypothetical)

Same base, scope, filter, dataset, and concurrent load:

| Scenario | Candidates examined by server (illustrative) | Entries returned | Client search p95 (illustrative) |
| --- | ---: | ---: | ---: |
| `(uid=alice)` without equality index | 500,000 | 1 | 420 ms |
| `(uid=alice)` with suitable equality index | 2 | 1 | 21 ms |
| `(objectClass=inetOrgPerson)` indexed | 350,000 | 350,000 | Very high |
| `(cn=*an*)` with substring index, broad match | 90,000 | 40,000 | High |

These numbers **are not Spring LDAP or OpenLDAP benchmarks**. They illustrate that an index can shrink candidates without guaranteeing fewer returned entries or lower total response cost. `objectClass` remains a useful semantic predicate despite common values; it is not always selective enough alone.

### Distinguishing cold cache from warm cache

The first query after a restart may incur heavier I/O while data and indexes are not yet cached. Measure across:

- **Cold-ish start:** first pass after the test environment initializes per a defined procedure.
- **Steady state:** repeated runs after warm-up under stable concurrency.
- **No-match:** queries finding zero entries, often exposing missing indexes more clearly than early hits.
- **High-cardinality vs. low-cardinality:** rare `uid` vs. `objectClass` or common names.
- **Write-heavy periods:** index maintenance impact while data mutates frequently.

Never lock in configuration changes just because one query dropped from 400 ms to 20 ms on a tiny test box. Collect sufficient samples and examine p95/p99, error rates, background load, disk, and replication.

### Measuring with Micrometer at the application layer

Measure total duration to correlate with server logs/metrics:

```java
import java.util.List;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

class TimedDirectorySearch {
    private final LdapTemplate ldapTemplate;
    private final Timer timer;

    TimedDirectorySearch(LdapTemplate ldapTemplate,
                         MeterRegistry registry) {
        this.ldapTemplate = ldapTemplate;
        this.timer = Timer.builder("directory.ldap.search")
            .tag("operation", "findByUid")
            .description("LDAP search duration at application")
            .register(registry);
    }

    List<String> run(LdapQuery query) {
        return timer.record(() -> ldapTemplate.search(
            query,
            (AttributesMapper<String>) attrs ->
                attrs.get("uid") == null
                    ? null : String.valueOf(attrs.get("uid").get())
        ));
    }
}
```

This timer **does not confirm index usage**; it only observes application-level outcomes. When tagging metrics, never use `uid`, full DNs, passwords, or filters with personal data as labels, as that leaks sensitive information and blows up cardinality. Use fixed labels like `operation=findByUid`, `result=success/error`, and fixed endpoint names.

## 10. Before/after benchmark workflow for index changes

Suppose an administrator proposes an equality index for `uid`. A reliable experiment should:

1. **Lock business requirements:** e.g., "find a user by uid across all child OUs under `ou=people`". Indexed results must match unindexed results, including missing and duplicate cases.
2. **Record server/schema state:** directory product, version, backend, existing indexes, `uid` matching rule, dataset, topology, and account/ACLs.
3. **Hold queries constant:** base DN, scope, filter, attributes, count/time limits, and mapper behavior must stay identical.
4. **Record background load:** app replica count, connection pools, concurrent searches, login rate, and user/group write rates.
5. **Measure before:** p50/p95/p99, server search duration, candidates/examined if available, response bytes, CPU/I/O, and write latency.
6. **Administrator deploys the index:** following backup, config update, and reindex procedures on the right backend/replicas; confirm index initialization succeeded.
7. **Measure after on identical workload:** equivalent warm-up, same sample count, comparing hit and miss queries and multi-OU data.
8. **Check side effects:** disk/index size, add/modify/delete speed, replication, CPU, and stability of other services.
9. **Decide:** retain the index only if search gains justify operational cost and correctness stays intact.

If you simultaneously switch a filter from `(cn=*alice*)` to `(uid=alice)` **and** add an index, faster timings are likely, yet you will not know how much came from the query versus the index. Change one parameter group at a time and document the delta.

### Special case: paged searches

LDAP Simple Paged Results (RFC 2696) helps read chunks of large results, yet **it does not create indexes** and does not turn an unselective filter into a cheap one. The server must still locate matching entries for the logical search; paging trims each response size and enables per-batch processing. For large sets, measure total duration across all pages rather than a single page's p95, handle cookies properly, and never treat paging as snapshot isolation.

## 11. Hands-on exercise: proposing indexes from a workload

### Scenario

An application uses Spring LDAP for:

1. **Login:** finds DN by `uid`, then uses LDAP user bind to verify password.
2. **Staff directory:** searches people by `cn` prefix.
3. **Authorization:** finds groups whose `member` attribute contains a user's DN.
4. **Synchronization:** periodically reads the user list in batches.

The sample directory holds roughly 1,000,000 entries (hypothetical) across multiple OUs; LDAPS and a read-only service account are configured. Administrators observe slow `uid` lookups and want to know which indexes should be added.

### Tasks

1. Write appropriate base, scope, filter, and returning attributes for the first three search types.
2. Classify index types to **evaluate** for `uid`, `cn`, and `member`. Explain why `uid eq` alone cannot cover every use case.
3. Describe how to prove the `uid` equality index genuinely lowers candidate counts and latency.
4. Design tests for no-match, existing uid, common names, and large groups.
5. List costs that may rise after adding `cn sub` or `member eq`.
6. Explain why a database/app cache or connection pool cannot replace a server index for candidate-heavy filters.
7. Outline a safe index-change procedure: staging, backup, maintenance/reindex, post-change measurement, and rollback.
8. Identify security mistakes to avoid during optimization: LDAP injection, overly broad filters, altered ACLs, and skipped user binds.

### Reference solution

| Use case | Illustrative filter | Index to evaluate | Prerequisites |
| --- | --- | --- | --- |
| Lookup by uid | `(&(objectClass=inetOrgPerson)(uid=alice))` | `uid` equality | Verified schema and uniqueness/ACLs |
| Prefix name search | `(&(objectClass=inetOrgPerson)(cn=Nguy*))` | `cn` substring | Server support; avoid overly broad 1-char searches |
| Find Alice's groups | `(&(objectClass=groupOfNames)(member=<user-DN>))` | `member` equality | Proper group schema and DN matching rule |
| Sync all users | `(objectClass=inetOrgPerson)` | Depends on server, workload, and sync method | Filter may return huge sets; requires paging/incremental sync |

Even with `uid eq` enabled, login must still authenticate via **user bind** per system policy. The index only speeds up locating the DN/entry; it does not verify a password. Applications must strictly handle duplicate/missing results instead of picking the first entry.

### Self-check

**Question 1.** `(uid=alice)` returns one entry after 450 ms. Can you conclude no index exists?  
**Hint:** No. It could be pool wait, TLS, server overload, or a cold index. Server/candidate metrics are needed to confirm.

**Question 2.** Why can `(cn=*an*)` stay slow even with a substring index?  
**Hint:** The fragment is too common; many candidates and results still must be evaluated and returned.

**Question 3.** Does an index on `uid` replace `.attributes("uid","cn","mail")`?  
**Hint:** No. Indexes speed up candidate selection; returning attributes reduce returned data payload.

**Question 4.** How can adding more indexes affect write throughput?  
**Hint:** It adds index update work, I/O, disk usage, and potentially higher maintenance/replication overhead.

**Question 5.** Does an equality filter on `member` work identically on every LDAP server?  
**Hint:** No. Verify that the server/schema defines `member`, DN values, and a suitable matching rule.

## 12. Implementation checklist

- [ ] Confirmed actual schema, matching rules, and directory server product.
- [ ] Tuned base DN, scope, and filter before requesting new indexes.
- [ ] Understood differences among equality, presence, substring, and approximate filters/indexes.
- [ ] Never assumed an attribute is indexed merely because it is common (e.g., `uid`, `mail`).
- [ ] Obtained server candidate/index usage statistics or appropriate diagnostics.
- [ ] Never equated "returned 1 entry" with "examined 1 entry".
- [ ] Requested only needed returning attributes; used limits or pagination for large datasets.
- [ ] Never concatenated raw input into LDAP filters/DNs; used context-appropriate builders/escaping.
- [ ] Preserved read permissions, service/user bind separation, and TLS verification during optimization.
- [ ] Captured baseline p50/p95/p99, hit/miss queries, and realistic dataset scale.
- [ ] Evaluated index impact on writes, disk, cache, and replication.
- [ ] Index changes executed by administrators on the proper backend with reindex and rollback plans.
- [ ] Verified results, permissions, and error rates stayed unchanged after optimization.
- [ ] Never treated pagination or connection pooling as fixes for unindexed filters.

## References

- [RFC 4511 – LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): search request, filter, scope, result, and result codes.
- [RFC 4512 – LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): schema, attribute types, and object classes.
- [RFC 4515 – String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): LDAP filter syntax and escaping.
- [RFC 4517 – Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517): matching rules defining equality/substring semantics.
- [OpenLDAP Administrator's Guide – Database Backends and Indexing](https://www.openldap.org/doc/admin24/tuning.html): index configuration and selection for OpenLDAP.
- [Spring LDAP – Building Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `LdapQueryBuilder`, base/scope/filter, projection, and limits.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `LdapClient`, ODM, ContextSource, and connection handling.
