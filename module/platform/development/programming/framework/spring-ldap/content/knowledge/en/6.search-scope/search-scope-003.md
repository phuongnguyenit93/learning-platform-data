# Subtree search and the entire branch beneath in LDAP

## 1. Problem: searching for users across multiple OU levels

In an HR management system, LDAP accounts might be placed directly under `ou=people` or nested deeper inside organizational units such as `ou=engineering` and `ou=sales`. When an application looks up users by `uid`, a search that inspects only direct child entries can miss personnel located inside child OUs.

**Subtree search** solves this scenario: the query evaluates **the entry at the base DN and all descendant entries at every depth** within that branch, then returns those matching the *LDAP filter* and access permissions. In Spring LDAP, you can configure this scope via `LdapQuery` or `SearchControls` when using `LdapTemplate`.

This lesson belongs to the **Search scope** chapter and focuses on the question: *When do you need to search an entire branch beneath, what does the scope actually include, and how do you execute it safely and effectively?* The concepts of DN, base DN, schema, filter, `ContextSource`, TLS, pooling, and error handling remain foundational for querying accurately.

After this lesson, you will be able to:

- Explain the differences between **base**, **one-level**, and **subtree** scopes using a concrete LDAP tree.
- Write `ldapsearch` commands and Spring LDAP code to search across multiple OU levels.
- Distinguish **tree traversal scope** from **entry filter conditions**.
- Identify causes when results are missing, excessive, or when a subtree query is too slow.
- Set appropriate search boundaries, read permissions, TLS, limits, and tests for real-world environments.

## 2. Sample directory tree and the meaning of "whole subtree"

Suppose the directory service has the following structure:

```text
dc=example,dc=org                     (naming context root)
|
+-- ou=people                         (selected search base)
|   |
|   +-- uid=alice                     (direct-level user)
|   |
|   +-- ou=engineering                (level-1 child OU)
|   |   |
|   |   +-- uid=bob                   (level-2 user)
|   |   |
|   |   +-- ou=platform               (level-2 child OU)
|   |       |
|   |       +-- uid=carol             (level-3 user)
|   |
|   +-- ou=sales
|       |
|       +-- uid=david
|
+-- ou=groups                         (sibling branch to people)
    |
    +-- cn=developers
```

DNs of several entries in the tree above:

```text
ou=people,dc=example,dc=org
uid=alice,ou=people,dc=example,dc=org
uid=bob,ou=engineering,ou=people,dc=example,dc=org
uid=carol,ou=platform,ou=engineering,ou=people,dc=example,dc=org
uid=david,ou=sales,ou=people,dc=example,dc=org
cn=developers,ou=groups,dc=example,dc=org
```

When `ou=people,dc=example,dc=org` is chosen as the base DN, the **subtree** includes `ou=people` itself along with `alice`, `ou=engineering`, `bob`, `ou=platform`, `carol`, `ou=sales`, and `david`. It **does not include** `ou=groups` or `cn=developers`, because that is a sibling branch, not a descendant of `ou=people`.

Note: a scope including an entry does not mean that entry will appear in the result. An LDAP search returns entries that **fall within the scope, satisfy the filter, and are permitted to be visible by the server**. For instance, `(objectClass=inetOrgPerson)` typically matches users, not OUs with `objectClass=organizationalUnit`.

## 3. Comparing the three search scopes

LDAP defines three common search scopes:

| Search scope | `ldapsearch` flag | Entries evaluated with base `ou=people` | Key point |
| --- | --- | --- | --- |
| **Base / object** | `-s base` | Only the `ou=people` entry | Does not search child entries |
| **One-level** | `-s one` | `uid=alice`, `ou=engineering`, `ou=sales` | Direct children only; excludes base |
| **Subtree** | `-s sub` | `ou=people` and all child entries at every level | **Includes the base** and all descendants |

If the filter is `(objectClass=*)`, the ideal result for each scope can include all entries listed in the corresponding column, assuming the account has read permission and the server imposes no limits. If the filter changes to `(objectClass=inetOrgPerson)`:

| Scope | Accounts that can be returned in the sample tree |
| --- | --- |
| Base | None, because `ou=people` is not an `inetOrgPerson` |
| One-level | `alice` |
| Subtree | `alice`, `bob`, `carol`, `david` |

Thus, `subtree` **does not mean** "search the entire LDAP server." It only traverses the entire branch starting at the **chosen base DN**. One server may host multiple naming contexts, and a subtree query does not automatically cross into all those other naming contexts.

### 3.1. Base DN, scope, and filter are three independent components

An LDAP search request can be pictured as:

```text
search(base DN, search scope, LDAP filter, attributes, limits, ...)

base DN     = ou=people,dc=example,dc=org
scope       = subtree
filter      = (objectClass=inetOrgPerson)
attributes  = uid, cn, mail
```

Three decisions that do not substitute for one another:

1. **Base DN:** where to start in the directory tree?
2. **Scope:** evaluate only the base entry, one child level, or all child levels?
3. **Filter:** among the evaluated entries, which ones satisfy the condition?

If user `bob` is not returned, changing only the filter may not help when the scope is one-level. Conversely, changing the scope to subtree will not make `(uid=nonexistent)` find an account that does not exist.

### 3.2. Does subtree always fetch every descendant?

No. It is the **logical scope** requested by the client. Actual results can be affected by:

- **ACLs and security policies:** the client only sees entries and attributes that the bind account is permitted to read; some servers intentionally hide entry existence.
- **Size limit, time limit, paging:** the server may stop before returning all data or require the client to paginate.
- **Referrals, aliases, and naming contexts:** following referrals or aliases depends on client configuration and server capabilities; subtree does not automatically guarantee searching another server or partition.
- **Schema and filter:** entries within the branch that do not match the filter will not appear.

Therefore, avoid stating that subtree always returns "every entry present on the server." The accurate wording is *subtree requests searching the base entry and all descendants within what the server permits processing*.

## 4. Trying `ldapsearch`: clearly observing results by scope

The examples below use OpenLDAP command-line tools. All hostnames, DNs, and accounts are hypothetical data for a test LDAP server.

### 4.1. Evaluating only the base entry

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn objectClass ou
```

This command requests only the `ou=people,dc=example,dc=org` entry. None of the users beneath it are traversed, including `alice`.

### 4.2. Evaluating only direct children

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(objectClass=inetOrgPerson)" dn uid cn
```

With the tree model in section 2, this query finds `alice`, but **does not find** `bob`, `carol`, or `david` because those entries lie under child OUs. Direct-level OU entries are also filtered out because they are not `inetOrgPerson`.

### 4.3. Searching the entire subtree

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(objectClass=inetOrgPerson)" dn uid cn mail
```

This query can find `alice`, `bob`, `carol`, and `david` regardless of OU depth, as long as the entry matches the filter and is readable. Return order **is not guaranteed** by scope alone; if a UI needs deterministic sorting, the application must sort results or use an appropriate LDAP server sort capability.

In all three commands, `-D` specifies the bind identity, `-W` prompts for the password interactively, and `-H ldaps://...` requires connecting over TLS. Applications and tools must verify certificates, hostnames, and the trust chain; do not disable TLS checks for testing convenience.

### 4.4. Finding a UID across all child OUs

If you only need to locate a user with `uid=bob` without knowing which OU they reside in:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=directory-reader,ou=system,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=bob))" dn cn uid
```

LDAP does not enforce that `uid` is unique across an entire subtree. Two entries in two different OUs can share the same `uid` value, depending on server policy. If business logic requires a single unique account, you must handle multiple results or enforce an independent identity constraint.

## 5. Subtree search in Spring LDAP

Spring LDAP provides `LdapTemplate` to work with LDAP via `ContextSource`, along with `LdapQueryBuilder` to express base, scope, attributes, and filter. This section illustrates searching for users across multiple OUs without directly managing `DirContext` or `NamingEnumeration` as in raw JNDI.

### 5.1. Configuring `LdapContextSource`

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
class DirectoryConfig {
    @Bean
    LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
```

```yaml
# application.yml
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
```

In this configuration, `app.ldap.base` is the **shared root DN** used by `ContextSource`. Base DNs passed into `LdapTemplate` or `LdapQuery` are normally interpreted as **relative** to `dc=example,dc=org`. Thus, a query base of `ou=people` corresponds to `ou=people,dc=example,dc=org` on the server.

Do not pass `dc=example,dc=org` again into the relative base position if `ContextSource` already configures that suffix, as it can accidentally construct an unintended DN. Conversely, if you want to search in `ou=groups`, simply change the query base accordingly within the same naming context.

### 5.2. Writing `LdapQuery` with `SearchScope.SUBTREE`

The repository example below retrieves the display names of all entries with object class `inetOrgPerson` at any level beneath `ou=people`:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Repository;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Repository
class UserDirectoryRepository {
    private final LdapTemplate ldapTemplate;

    UserDirectoryRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<String> listDisplayNamesFromAllSubOus() {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("cn")
                .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(
                ldapQuery,
                (AttributesMapper<String>) attrs ->
                        String.valueOf(attrs.get("cn").get())
        );
    }
}
```

In the standard schema, `inetOrgPerson` inherits from `person`, which has a mandatory `cn` attribute; the example therefore reads `cn` directly. With a different schema or filter, the mapper should check whether the attribute exists or has multiple values before calling `.get()`.

Each clause in the query has an independent role:

| Statement | Meaning |
| --- | --- |
| `.base("ou=people")` | Selects the starting branch (relative to the `ContextSource` base) |
| `.searchScope(SearchScope.SUBTREE)` | Evaluates `ou=people` and all descendants at any level |
| `.attributes("cn")` | Requests only the `cn` attribute of returned entries |
| `.where("objectClass").is("inetOrgPerson")` | Selects only entries with the required object class |
| `ldapTemplate.search(...)` | Sends the query and maps the resulting entries into `List<String>` |

Even though subtree evaluates the base OU too, the query above returns only user entries matching the filter. A search with no matches usually returns an empty list, whereas **a nonexistent base, connection failure, or permission error** can throw exceptions and must be handled separately.

### 5.3. Searching for users with API input

When a user supplies `uid`, build the filter via the builder instead of concatenating raw LDAP strings:

```java
List<String> findDisplayNamesByUid(String uid) {
    if (uid == null || uid.isBlank()) {
        throw new IllegalArgumentException("uid must not be blank");
    }

    LdapQuery ldapQuery = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .where("uid").is(uid);

    return ldapTemplate.search(
            ldapQuery,
            (AttributesMapper<String>) attrs ->
                    String.valueOf(attrs.get("cn").get())
    );
}
```

This snippet is an additional method inside a repository class that already has the `ldapTemplate` field and imports from the previous example. The `uid` value is passed into the query builder so it is escaped according to **LDAP filter** syntax, preventing `*`, parentheses, or special characters in input from turning into unintended filter syntax. If you want results to always include `cn`, add an object class condition or handle missing attributes in the mapper.

### 5.4. Using `SearchControls.SUBTREE_SCOPE`

When you need to customize limits and returning attributes using the familiar JNDI API, `LdapTemplate` can accept `SearchControls`:

```java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(200L);
controls.setTimeLimit(5000); // milliseconds
controls.setReturningAttributes(new String[] {"cn", "uid"});

List<String> names = ldapTemplate.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        controls,
        (AttributesMapper<String>) attrs ->
                String.valueOf(attrs.get("cn").get())
);
```

This is an illustrative snippet inside a class that already has `ldapTemplate`. JNDI's `SearchControls.SUBTREE_SCOPE` and Spring LDAP's `SearchScope.SUBTREE` express the same **subtree scope**, merely belonging to two different API styles. Limits such as 200 entries or 5,000 milliseconds are **illustrative** numbers, not recommended defaults for every system. Server-side limits may be stricter; when exceeded, the API may throw an error instead of silently returning an incomplete list.

### 5.5. Do `LdapClient` and ODM change scope semantics?

No. `LdapClient` provides a fluent calling style in Spring LDAP versions that support it, while ODM maps entries to Java objects. They can make code more readable, but the LDAP request still must pick an appropriate base DN, scope, and filter. ODM does not make subtree automatically bypass ACLs or cross naming contexts. When using a newer API, verify method names and scope configuration against your library version.

## 6. When should you choose subtree and when not?

Subtree is suitable when **OU depth is not fixed** or entries may move according to organizational changes. For example, a login system needs to look up accounts across multiple OUs without manually listing every department branch.

However, subtree is not automatically the optimal choice for every operation:

| Scenario | Scope to consider | Reason |
| --- | --- | --- |
| Inspecting attributes of an entry with a known DN | Base or `lookup` by DN | No need to traverse descendants |
| Listing direct child OUs of an OU | One-level | Avoids mixing in grandchild OUs and deeper levels |
| Finding users scattered across multiple child OUs | Subtree | Covers different organizational tiers |
| Finding groups located only directly under `ou=groups` | One-level | Sufficiently bounded scope |
| Searching both users and groups across two sibling branches | Choose an appropriate parent base or split into separate queries | Subtree on `ou=people` alone will not reach `ou=groups` |
| Finding a specific entry with a known DN | `lookup` | Exact by identifier, no subtree filter needed |

If you only need to check whether a specific entry DN exists, `LdapTemplate.lookup(...)` or DN-based access usually expresses the goal more accurately than a broad subtree search filtering by `uid`.

### 6.1. Choosing the narrowest base that still meets the need

In the sample tree, using base `dc=example,dc=org` with subtree evaluates both `ou=people` and `ou=groups`. If the business operation only searches for users, `ou=people` is a better base because it avoids scanning unrelated branches and is easier to constrain with ACLs. However, if users are actually stored across multiple independent naming contexts, picking a single narrow base can miss data; you must design multiple queries or cross-context access matching server capabilities.

Do not infer the base DN solely from the application domain name. Verify the real LDAP structure, naming contexts, entry locations, and the bind account's granted scope.

## 7. Performance, limits, and result completeness

Subtree can span thousands or millions of entries. Being syntactically correct about scope does not guarantee response times, server resource usage, or result completeness.

### 7.1. Selective filters and indexes

Pair subtree with a sufficiently selective filter and attributes properly indexed by the server. For example, looking up a specific `uid` is typically much less resource-intensive than fetching everything with `(objectClass=*)` and filtering in Java. Whether indexes exist on `uid` or `objectClass` depends on LDAP administration; Spring LDAP does not create indexes automatically.

Prefer requesting only the attributes you need, such as `uid`, `cn`, and `mail`, rather than reading every attribute. Some attributes such as `createTimestamp` are operational attributes and may need to be requested explicitly to appear in results.

### 7.2. Result limits, paging, and timeouts

For large user lists, consider **server-side size limits**, client-side count/time limits, and LDAP paging (for example, the Simple Paged Results control if supported by the server). These mechanisms serve different purposes:

| Mechanism | Goal | What to watch out for |
| --- | --- | --- |
| Count limit | Avoid receiving too many entries in one operation | Reaching the limit is not proof all entries were scanned |
| Time limit | Prevent a query from consuming resources indefinitely | Expiring can trigger errors and leave results incomplete |
| Paging | Read large result sets page by page | Must handle cookies/session state properly and verify server support |
| Narrowing base/filter | Reduce the candidate entry set | Usually more effective than relying solely on raising limits |

**Never treat a limit-truncated result as a complete list.** If an API exports audit reports or synchronizes users, establish a strategy to detect truncation, continue paging, and verify total/completion conditions per server capabilities.

### 7.3. Pooling and TLS

`ContextSource` can be configured to reuse contexts in certain scenarios, but pooling cannot fix an overly broad filter. When using multiple bind identities or StartTLS, evaluate the corresponding connection reuse mechanism to avoid sharing contexts with the wrong identity or security state. Every query involving identity data should use TLS with verified certificates and hostnames.

## 8. Access permissions and common errors

Search scope only specifies **which entries may be evaluated by position**. The LDAP server still checks the bind account's read permissions on entries and individual attributes, along with schema rules and search policies.

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| One-level finds `alice` but not `bob` | `bob` lies under a child OU | Use subtree if searching multiple levels is required |
| Subtree still does not find `bob` | Wrong base, filter mismatch, entry hidden by ACL, or server limit | Check actual DN, permissions, filter, and `ldapsearch` output |
| Cannot find `ou=groups` | `ou=groups` is outside the `ou=people` subtree | Choose an appropriate parent base or run a separate query |
| LDAP **32 / `noSuchObject`** | Base DN does not exist or server cannot return the object | Verify the base DN and tree structure |
| LDAP **50 / `insufficientAccessRights`** | Missing permissions for the operation or resource | Review ACL policy using a test account with proper permissions |
| LDAP **4 / `sizeLimitExceeded`** | Results exceed server/client limit | Narrow the query, design paging if appropriate |
| LDAP **3 / `timeLimitExceeded`** | Query exceeded time limit | Check indexes, server load, filter, and timeout settings |
| Bind or TLS error | Invalid credentials, truststore, certificate, or network | Distinguish connection errors from "user does not exist" |

Exact error messages and codes can vary by LDAP product and information-hiding policies. Some servers omit entries the client lacks permission to read, causing the query to return an empty list rather than an ACL error. Therefore, always verify with a properly authorized test account before concluding data does not exist.

Spring LDAP translates JNDI exceptions into Spring LDAP's exception hierarchy for more consistent application handling. When catching errors, distinguish **valid empty results** from **inability to query**; do not swallow every exception and return `Collections.emptyList()`, as doing so can mask security issues or data sync failures.

## 9. Testing: proving subtree covers the right depth

Prepare a **dedicated test** LDAP directory without real accounts or production data. Create the `ou=people` branch and child OUs matching the diagram in section 2, along with at least three users at different depths. Entries must conform to schema rules (`inetOrgPerson` requires `cn`, `sn`, etc.), and the test account must have appropriate read permissions.

### 9.1. Expected result matrix

Assume the four users `alice`, `bob`, `carol`, and `david` match the diagram and the filter is `(objectClass=inetOrgPerson)`:

| Base DN | Scope | Expected result |
| --- | --- | --- |
| `ou=people,...` | Base | No accounts |
| `ou=people,...` | One-level | `alice` |
| `ou=people,...` | Subtree | `alice`, `bob`, `carol`, `david` |
| `ou=engineering,ou=people,...` | Subtree | `bob`, `carol` |
| `ou=platform,ou=engineering,ou=people,...` | Subtree | `carol` |
| `ou=groups,...` | Subtree | No accounts from the `people` branch |

When testing, compare the set of returned DNs or `uid`s **without relying on LDAP return order**. If the LDAP environment allows duplicate `uid` values across different OUs, compare actual entry DNs to avoid ambiguity.

### 9.2. Cases to verify

1. **Base is an OU entry:** use `(objectClass=*)` with subtree and confirm `ou=people` is also within scope (if ACLs permit).
2. **Filter selects only users:** switch to `(objectClass=inetOrgPerson)` and confirm the OU is excluded even though scope remains subtree.
3. **Depth:** place `carol` in a deeply nested child OU and compare one-level against subtree.
4. **Sibling branch:** confirm `cn=developers,ou=groups` does not belong to the `ou=people` subtree.
5. **Insufficient permissions:** use an account with restricted read access to verify results can differ from a fully privileged test account.
6. **Invalid DN:** use a nonexistent base to observe the error and contrast it with a non-matching filter search.
7. **Limits:** set a low count limit on a dataset with many entries and verify the application does not treat the truncated result as complete.
8. **Input with special characters:** search for a `uid` containing `*`, parentheses, or backslashes via the query builder, confirming it does not turn into a wildcard or unexpected filter expression.
9. **Connection:** run over LDAPS/StartTLS with trusted certificates, bind password from environment variables, and logs free of sensitive data.

If the test suite creates and deletes entries, use a separate test OU, generate unique DNs per case, and clean up data after tests. Testing reads with an unprivileged account should run in an environment where ACL testing is permitted, avoiding permission edits on live systems solely for tests.

## 10. Guided practice

**Context:** A Spring application needs to look up users across the entire department hierarchy, without scanning the groups branch and without missing employees placed under child OUs.

1. From the directory tree in section 2, write out the full DNs of `alice`, `bob`, `carol`, and `david`, and identify which entry is a direct child of `ou=people`.
2. With base `ou=people,dc=example,dc=org`, predict the results for `-s base`, `-s one`, and `-s sub` before running `ldapsearch`.
3. Execute all three queries against a test LDAP with filter `(objectClass=inetOrgPerson)`. Explain why only subtree finds `carol`.
4. In Spring LDAP, configure `ContextSource` with base `dc=example,dc=org` and build an `LdapQuery` with `.base("ou=people")` and `.searchScope(SearchScope.SUBTREE)`.
5. Create a method that searches by UID using `where("uid").is(uid)`; test a real UID in a deep OU, a nonexistent UID, and a string containing special characters.
6. Restrict returned attributes to `cn` and `uid`. Set time/count limits suitable for the test dataset, and verify the application distinguishes complete results from truncated results.
7. Move a test entry to another child OU under the same `people` branch using an appropriate admin tool; verify subtree still finds the entry while a one-level query's result may change.
8. Try querying under `ou=groups` and explain why a valid filter still fails to find users in `ou=people`.

**Self-check questions:**

- Which scope includes both the base entry and all descendants? Does one-level include the base entry?
- If `(objectClass=*)` returns `ou=people`, why might `(objectClass=inetOrgPerson)` not return that entry?
- When using `ContextSource` base `dc=example,dc=org`, what DN does `.base("ou=people")` actually search from?
- Why doesn't subtree automatically find data in another naming context or sibling branch?
- Apart from the filter, what reasons could cause a subtree search to return fewer results than expected?
- Why shouldn't a size-limited or time-limited response be treated as a complete search result?

## 11. Takeaways

**Subtree search** is the LDAP scope that includes **the entry at the base DN and all entries beneath it at every depth**. It differs from one-level (direct children only) and base (the root entry only), and **does not automatically expand to sibling branches or the entire server**. In Spring LDAP, you can use `LdapQueryBuilder` with `SearchScope.SUBTREE` or `SearchControls.SUBTREE_SCOPE` with `LdapTemplate`. Results also depend on filters, schema, ACLs, server limits, and connection state. Choosing an appropriate base, using the query builder to escape values, limiting returned counts/attributes, verifying TLS, and testing with entries across multiple OU levels keep subtree queries both complete as required and safe in production.
