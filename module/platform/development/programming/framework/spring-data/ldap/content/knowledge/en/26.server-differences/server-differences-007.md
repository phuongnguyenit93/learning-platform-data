# Result Size Limits and Reading Multi-Valued Group Attributes

When migrating a Spring Data LDAP application from a test directory to **OpenLDAP** or **Microsoft Active Directory (AD DS)**, querying group memberships can exhibit a subtle issue: the API finds **one group entry**, yet the returned `member` list contains only a **subset** of members. At the same time, a query listing many groups may be truncated at a maximum number of **entries** before reaching the end of the list.

These are **two separate limits**, requiring two separate solutions:

- **LDAP Search entry limit**: use an appropriate filter/base/scope, tune `countLimit`, and when needed use the **Simple Paged Results Control** (RFC 2696).
- **Limit on values inside a single multi-valued attribute**: especially with Active Directory, use **range retrieval** via attribute descriptions like `member;range=0-999`, reading sequentially until the server returns `*` in the final range.

Increasing `countLimit` or enabling Search paging **will not make AD return thousands of `member` values inside a single entry**. Conversely, reading one large group with `member;range` **does not paginate a search returning thousands of group entries**.

This lesson belongs to the **Server Differences** chapter of the `SPRING_DATA_LDAP` module and uses Spring LDAP `LdapTemplate`, Spring Data LDAP repositories/ODM, JNDI, DNs, `objectClass`, schemas, safe filters, and directory testing to build a correct, auditable solution.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Search result entries**, **values of an LDAP attribute**, and **network payload size**.
2. Understand `sizeLimit`/`countLimit`, `timeLimit`, and server-enforced administrative limits.
3. Explain why AD DS typically configures separate **`MaxPageSize`** and **`MaxValRange`** policies.
4. Distinguish **LDAP paging** from **AD range retrieval** and avoid misusing controls/attributes.
5. Read dynamic attribute IDs `member;range=low-high` and `member;range=low-*` accurately.
6. Write Java/JNDI code using `ContextSource` to read ranges of a large group, close contexts, and bound resources.
7. Identify differences between reading `groupOfNames.member` in OpenLDAP and `group.member` in AD.
8. Know when to **Search to verify a single member** instead of downloading the entire group list.
9. Avoid bugs when Spring Data LDAP repository/ODM maps `member` into `Set<Name>` with truncated data.
10. Test 0, few, exact-threshold, over-threshold, concurrent modification, ACL, TLS, partial-result, and failure cases.
11. Ensure authorization logic never mistakes a **truncated list** for "the user is not in the group."

## 2. Why Can Querying One Group Miss Members?

Suppose the directory contains:

~~~text
DC=example,DC=org
├── OU=People
│   ├── CN=Lan
│   ├── CN=Minh
│   └── ...
├── OU=Groups
│   ├── CN=Engineering-All       (3,200 members)
│   ├── CN=Platform-Admins       (20 members)
│   └── ... 2,000 other groups
└── OU=Service
    └── CN=svc-group-reader
~~~

An illustrative Active Directory group entry:

~~~ldif
dn: CN=Engineering-All,OU=Groups,DC=example,DC=org
objectClass: top
objectClass: group
cn: Engineering-All
member: CN=Lan,OU=People,DC=example,DC=org
member: CN=Minh,OU=People,DC=example,DC=org
~~~

In AD, `group` and `member` belong to AD's own schema. In OpenLDAP, an equivalent model typically uses `groupOfNames`:

~~~ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: uid=lan,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org
~~~

You cannot simply swap connection strings while keeping the assumption `objectClass=groupOfNames` against Active Directory: schemas, DNs, membership attributes, and result-retrieval mechanisms depend on server type.

### Two Similar-Looking Queries That Hit Different Limits

| Query | How Many Entries? | How Many Values? | Mechanism to Consider |
| --- | ---: | ---: | --- |
| Find all groups in `OU=Groups` | Possibly 2,000 entries | Each entry has its own attributes | **Paged Results Control** when exceeding entry limits. |
| Read `member` of `CN=Engineering-All` | **1 entry** | Possibly 3,200 DNs | **Range retrieval** if AD caps returned values. |
| Find which groups contain Lan | Possibly a few entries | No need to read all `member` values | Search filter `(member=DN_Lan)`. |
| Read 2,000 groups and all their members | 2,000 entries | Thousands of values per entry | May need **both paging and range retrieval**. |

**One `SearchResultEntry` is not equivalent to one group member.** `member` is a single attribute capable of holding thousands of DN values inside **one group entry**.

## 3. Three Layers of Size Limits

~~~mermaid
flowchart TB
    A["LDAP data read request"] --> B["Limit on Search returned ENTRY count"]
    A --> C["Limit on VALUE count within one ATTRIBUTE"]
    A --> D["Client and server resource / timeout limits"]
    B --> E["sizeLimit, MaxPageSize,<br/>Simple Paged Results"]
    C --> F["AD MaxValRange,<br/>member;range=low-high/*"]
    D --> G["timeLimit, read timeout,<br/>memory, connection, API deadline"]
    E --> H["Complete or incomplete result?"]
    F --> H
    G --> H
~~~

| Layer | Parameter / Server Setting | Impact When Exceeded |
| --- | --- | --- |
| **Entry count** | LDAP `SearchRequest.sizeLimit`, AD `MaxPageSize`, OpenLDAP `sizelimit` | Search may return fewer entries than matched and/or `sizeLimitExceeded (4)`. |
| **Values per attribute** | AD `MaxValRange` | The entry is still returned, but `member` contains only **one range** of values. |
| **Time / resources** | `timeLimit`, `MaxQueryDuration`, network timeouts, byte/CPU limits | Search may fail, return partial results, or violate API SLAs. |

Do not solve every issue by raising server limits. Limits exist to protect the directory and all other applications sharing it.

## 4. LDAP Search sizeLimit: Limiting Entry Count

Per RFC 4511, `SearchRequest.sizeLimit` specifies the maximum number of **entries** the client requests the directory to return.

- `sizeLimit=0`: no limit **requested by the client**.
- `sizeLimit=100`: client requests at most 100 entries.
- The server may still enforce a lower policy ceiling.
- When exceeded, the server may return some entries followed by `sizeLimitExceeded (4)`.
- `sizeLimitExceeded` differs from `adminLimitExceeded (11)`; diagnostic messages depend on the server.

In Spring LDAP:

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=groups")
        .searchScope(SearchScope.ONELEVEL)
        .countLimit(100)
        .timeLimit(2_000) // milliseconds in Spring LDAP/JNDI
        .where("objectClass").is("groupOfNames");
~~~

This snippet targets the **OpenLDAP group example**, not an AD filter. `countLimit(100)` requests at most 100 **group entries**, not at most 100 `member` values per group.

**Easily confused time units:** `LdapQueryBuilder.timeLimit(2_000)` uses **milliseconds**; the protocol-level `SearchRequest.timeLimit` field uses **seconds**. You also need separate connect/read timeouts.

### 4.1. Per-Directory Policies

- **AD DS** defines the `MaxPageSize` LDAP policy, commonly defaulting to **1,000 entries** for non-paged searches; administrators can change the actual value per DC/policy.
- **OpenLDAP** configures `sizelimit` and per-user, filter, or backend restrictions; it does not use AD's `MaxPageSize` name.
- Other directories impose their own limits and features even though they all speak LDAPv3.

Never hardcode "LDAP always returns at most 1,000 entries." That is a **common default on one server product**, not a universal protocol limit.

### 4.2. Returning Exactly N Entries Does Not Prove All Data Was Retrieved

Suppose 2,000 groups exist, and the client sets `countLimit=100`. Receiving 100 groups **does not let you infer** that exactly 1,900 remain, that these are the "first 100 groups" in a stable order, or that the result is complete.

Applications need a status model such as `complete`/`mayBeTruncated` and must implement paging whenever the use case genuinely requires all groups.

## 5. Simple Paged Results Control for Handling Many Entries

RFC 2696 defines the **Simple Paged Results** control. The client requests a `pageSize`, and the server returns **entries** plus an opaque **cookie**; the client sends the cookie back on subsequent searches until an empty cookie is returned.

~~~mermaid
sequenceDiagram
    participant C as Java/Spring LDAP
    participant D as LDAP server
    C->>D: Search + paged control(size=200, empty cookie)
    D-->>C: 200 SearchResultEntry + cookie A
    C->>D: Search + paged control(size=200, cookie A)
    D-->>C: 200 SearchResultEntry + cookie B
    C->>D: ... subsequent pages ...
    D-->>C: Last page + empty cookie
~~~

The cookie is **opaque**: never parse it or increment an integer offset like SQL. Nor does the server guarantee an immutable snapshot if entries change between pages. `pageSize` is distinct from `SearchRequest.sizeLimit` and must be tested alongside server limits.

### Paged Search in Spring LDAP

Spring LDAP provides `DirContextProcessor` implementations for paged results. Recent Spring LDAP documentation uses `PagedResultsControlExchangeDirContextProcessor`, while older branches used `PagedResultsDirContextProcessor`. Match the exact class name to the **library version you are running**, as APIs may change or be deprecated.

Example for **Spring LDAP 4.1+**, which provides `PagedResultsControlExchangeDirContextProcessor`:

~~~java
import java.util.ArrayList;
import java.util.List;

import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.SingleContextSource;
import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;

// Use page control to read group ENTRIES, not individual member values.
public List<String> allGroupNames(ContextSource source) {

    return SingleContextSource.doWithSingleContext(
        source,
        operations -> {
            List<String> all = new ArrayList<>();

            SearchControls controls = new SearchControls();
            controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
            controls.setReturningAttributes(new String[]{"cn"});

            var page = new PagedResultsControlExchangeDirContextProcessor(
                    200);

            do {
                all.addAll(operations.search(
                    "ou=groups",
                    "(objectClass=groupOfNames)",
                    controls,
                    (AttributesMapper<String>)
                            attrs -> attrs.get("cn").get().toString(),
                    page));
            } while (page.hasMore());

            return List.copyOf(all);
        },
        true,  // useReadOnly context
        false, // do not ignore PartialResultException
        false  // do not ignore NameNotFoundException
    );
}
~~~

This example uses `objectClass=groupOfNames` for directories with that schema; on **AD**, substitute the appropriate group filter and branch, such as `(objectClass=group)`. In real applications, each page needs a timeout, a total-entry cap, and an exception policy.

**Critical requirement:** paging usually requires **keeping the same LDAP connection** across cookie-carrying calls; Spring LDAP provides `SingleContextSource` specifically for this purpose.

`PagedResultsControlExchangeDirContextProcessor`/`PagedResultsDirContextProcessor` does not resolve a truncated `member` attribute inside **a single group entry**. That brings us to the next topic.

## 6. Multi-Valued Attribute Limits in Active Directory: MaxValRange

In AD DS, a multi-valued attribute like `member` can contain thousands of DNs. AD enforces the `MaxValRange` LDAP policy specifying how many **values** may be returned in a single request.

Microsoft documentation notes a common setting of **1,500 values** on modern AD versions; some older servers use **1,000**, and actual settings can differ. Therefore:

- Never assume every read always returns 1,500 values.
- Never treat `member.size()==1500` as an end-of-list indicator.
- Never set `countLimit(5000)` hoping to "fetch all 5,000 members."
- Use **range retrieval** and inspect the **exact attribute name returned by the server**.

### 6.1. What Is Range Retrieval?

AD supports an extended syntax on **requested attribute names**:

~~~text
member;range=low-high
~~~

Where:

- `low` is the **0-based** starting index.
- `high` is the **inclusive** ending index.
- You can pass `*` as `high` to request **all remaining values up to what the server allows**.
- The server may return fewer values than requested.
- The **returned** attribute name also contains `range=...` indicating the exact slice sent.
- Once the final slice of the attribute is returned, the server puts `*` in **high** to indicate **no more values follow**.

This is an **Active Directory extension**, not an attribute-paging syntax required of all directories by LDAPv3/RFC 2696.

### 6.2. Why Can JNDI `get("member")` Return No Data?

If a client requests `member` without a range specifier and the group exceeds the value limit, Microsoft documents that the server may return:

1. An attribute named `member` with **no values**.
2. Another attribute named like `member;range=0-1499` containing the first slice of values.

Some libraries or maps omit attributes that have no values. If Java simply writes:

~~~java
Attribute member = attributes.get("member");
~~~

it may get `null` or an empty set even though the group actually has thousands of members. If a Spring LDAP mapper only binds `@Attribute(name="member")`, `member;range=...` **is not necessarily folded automatically** into the `members` field.

**Key takeaway:** missing `attributes.get("member")` does not prove a group is empty. Inspect **all returned attribute IDs** and the server's range-retrieval behavior.

## 7. Walkthrough: Reading a 3,200-Member Group

Suppose AD group `CN=Engineering-All,...` holds **3,200** DNs in `member`. The client requests 1,000 values per round trip:

~~~text
REQUEST 1:
  member;range=0-999
RESPONSE 1:
  member;range=0-999        (1,000 DNs)

REQUEST 2:
  member;range=1000-1999
RESPONSE 2:
  member;range=1000-1999    (1,000 DNs)

REQUEST 3:
  member;range=2000-2999
RESPONSE 3:
  member;range=2000-2999    (1,000 DNs)

REQUEST 4:
  member;range=3000-3999
RESPONSE 4:
  member;range=3000-*       (200 DNs, end)
~~~

This illustrates the flow when the server permits a slice size of 1,000 and the group does not change. An AD DC with a lower cap may return a **shorter range than requested**—for instance, the client asks for `0-999` and the server returns `0-499`. In that case, **the next request must start at 500**, not 1,000.

~~~mermaid
sequenceDiagram
    participant App as Spring LDAP/JNDI
    participant AD as Active Directory
    App->>AD: getAttributes(group, member;range=0-999)
    AD-->>App: member;range=0-499
    Note over App: Next step = actual high + 1
    App->>AD: getAttributes(group, member;range=500-1499)
    AD-->>App: member;range=500-999
    App->>AD: getAttributes(group, member;range=1000-1999)
    AD-->>App: member;range=1000-*
    Note over App: Asterisk * indicates final range read
~~~

In the second diagram, the counts and termination point simply illustrate a group of that size.

### Rules You Must Not Skip

1. Parse the **response** attribute name; never assume it matches the **request** name.
2. The response's `high` index is **inclusive**: `nextLow = high + 1`.
3. `*` in the response is a **completion marker**, not a filter wildcard.
4. Read all ranges over the **same connection to the same DC** whenever possible.
5. Never treat value ordering as stable long-term; AD does not guarantee sorted members.
6. If the group is modified between round trips, duplicates or omissions can occur; never treat range retrieval as a transactional snapshot.
7. If the response lacks the expected range, never return the partial list labeled `complete=true`.

## 8. Why Paging and Range Retrieval Cannot Replace Each Other

| Criterion | Simple Paged Results | AD Range Retrieval |
| --- | --- | --- |
| What is chunked | **SearchResultEntries** of a Search. | **Values** inside a single attribute of one entry. |
| How it is invoked | RFC 2696 LDAP control. | Attribute description `member;range=...`. |
| Progress tracking | Opaque server cookie. | `low`/`high` in response attribute name. |
| Termination | Empty cookie. | `member;range=low-*`. |
| Support scope | Directories supporting RFC 2696. | Microsoft AD mechanism; do not assume on OpenLDAP. |
| Problem solved | Searches matching many user/group entries. | One group holding too many `member` values. |
| Risks | Skipped pages, expired cookies, mid-scan changes. | Skipped ranges, wrong offset math, mid-read group edits. |

**Example:** Search all groups returning 2,000 entries, where one group has 3,200 members. The client may need **paging** to retrieve all 2,000 group entries, and then **range retrieval** to collect all 3,200 `member` values for the large group.

If the business logic only needs to check "Is Lan in Engineering-All?", downloading all 3,200 DNs may be **unnecessary**; see section 14.

## 9. Reading All Attribute IDs from JNDI to Detect Ranges

In JNDI, an entry is represented by `javax.naming.directory.Attributes`, containing `Attribute` instances. Instead of only calling `get("member")`, iterate over the attribute IDs returned by the server.

~~~java
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;

public void inspectMemberAttributes(
        DirContext ctx, String groupRelativeDn)
        throws NamingException {

    Attributes attrs = ctx.getAttributes(
            groupRelativeDn,
            new String[]{"member"}
    );

    NamingEnumeration<? extends Attribute> all = attrs.getAll();
    try {
        while (all.hasMore()) {
            Attribute attr = all.next();
            String id = attr.getID();
            int count = attr.size();
            // In tests: id may be "member" or
            // "member;range=0-1499".
            // Never log real member DNs in production.
        }
    } finally {
        all.close();
    }
}
~~~

`Attribute.getID()` returns the actual attribute name. To read values from an `Attribute`:

~~~java
NamingEnumeration<?> values = memberAttr.getAll();
try {
    while (values.hasMore()) {
        Object value = values.next();
        // For AD/groupOfNames member, typically a DN String.
    }
} finally {
    values.close();
}
~~~

Never guess attribute IDs with `attributes.get("member;range=0-1499")` without checking what the server actually returned. The server might return `member;range=0-499` or `member;range=0-*`.

### Do Not Rely on Attribute Ordering

`Attributes` guarantees no enumeration order. When reading ranges:

- Find the ID matching `member;range=low-high` or `member;range=low-*`.
- Parse bounds using a regex **strictly scoped to the target attribute**.
- Verify `low` equals the exact start index requested by the client.
- Verify `high` is valid, non-negative, and never moves backward.
- If missing or if multiple conflicting ranged attributes appear, abort and signal an error.
- Close both the attributes `NamingEnumeration` and the values `NamingEnumeration`.

## 10. Complete Example: Reading All Members of a Large AD Group

Below is an **AD DS-specific** service using Spring LDAP `ContextSource` and JNDI. It expects a DN **relative to `ContextSource.base`**, reuses one context across ranges, never accepts credentials from HTTP clients, and **returns the list only upon receiving the terminal range**.

This is a practical Java/JNDI implementation; adjust package and bean names to fit your project.

`service/ActiveDirectoryGroupMemberReader.java`:

~~~java
package com.example.directory.service;

import java.time.Duration;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;
import org.springframework.stereotype.Service;

@Service
public final class ActiveDirectoryGroupMemberReader {

    // 1000 is a conservative compatibility size; NEVER assume
    // the server always returns exactly 1000 values per response.
    private static final int REQUEST_VALUES = 1_000;
    private static final int MAX_REQUESTS = 60;
    private static final int MAX_MEMBERS = 50_000;
    private static final long MAX_NANOS =
            Duration.ofSeconds(15).toNanos();

    private static final Pattern RANGE = Pattern.compile(
            "^member;range=(\\d+)-(\\d+|\\*)$",
            Pattern.CASE_INSENSITIVE);

    private final ContextSource source;

    public ActiveDirectoryGroupMemberReader(
            @Qualifier("directoryContextSource") ContextSource source) {
        this.source = source;
    }

    public List<String> readAll(
            String approvedRelativeGroupDn) {
        if (approvedRelativeGroupDn == null
                || approvedRelativeGroupDn.isBlank()) {
            throw new IllegalArgumentException("Group DN required");
        }

        // Internal callers must pass a DN built from an authorized,
        // validated group ID, never an arbitrary DN from an HTTP client.
        DirContext ctx = null;
        try {
            ctx = source.getReadOnlyContext();
            return readOnOneContext(ctx, approvedRelativeGroupDn);
        } catch (NamingException ex) {
            throw new IllegalStateException(
                    "LDAP group member retrieval failed", ex);
        } finally {
            LdapUtils.closeContext(ctx);
        }
    }

    private static List<String> readOnOneContext(
            DirContext ctx, String relativeDn)
            throws NamingException {

        List<String> members = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        long started = System.nanoTime();
        int next = 0;

        for (int attempt = 0; attempt < MAX_REQUESTS; attempt++) {
            if (System.nanoTime() - started > MAX_NANOS) {
                throw new IllegalStateException(
                        "Group member read deadline exceeded");
            }
            if (next >= MAX_MEMBERS) {
                throw new IllegalStateException(
                        "Group member read exceeded maximum size");
            }

            int requestedHigh = next + REQUEST_VALUES - 1;
            String requested = "member;range="
                    + next + "-" + requestedHigh;

            Attributes attrs = ctx.getAttributes(
                    relativeDn, new String[] { requested });

            Attribute ranged = null;
            Matcher matched = null;

            NamingEnumeration<? extends Attribute> all =
                    attrs.getAll();
            try {
                while (all.hasMore()) {
                    Attribute candidate = all.next();
                    Matcher m = RANGE.matcher(candidate.getID());

                    if (m.matches()) {
                        if (ranged != null) {
                            throw new IllegalStateException(
                                    "Multiple conflicting member ranges");
                        }
                        ranged = candidate;
                        matched = m;
                    }
                }
            } finally {
                all.close();
            }

            // A missing range may mean the server lacks support or ACLs
            // hide the attribute; NEVER treat it as an empty group.
            if (ranged == null || matched == null) {
                throw new IllegalStateException(
                        "Expected ranged member attribute was absent");
            }

            int low = Integer.parseInt(matched.group(1));
            if (low != next) {
                throw new IllegalStateException(
                        "Unexpected range start: " + low);
            }

            String highText = matched.group(2);
            boolean last = "*".equals(highText);

            int upper = -1;
            if (!last) {
                upper = Integer.parseInt(highText);
                if (upper < low || upper > requestedHigh) {
                    throw new IllegalStateException(
                            "Invalid or unexpected range end");
                }
            }

            int countThisRange = 0;
            NamingEnumeration<?> values = ranged.getAll();
            try {
                while (values.hasMore()) {
                    Object value = values.next();
                    if (!(value instanceof String dn)
                            || dn.isBlank()) {
                        throw new IllegalStateException(
                                "Invalid member DN value");
                    }
                    if (!seen.add(dn)) {
                        throw new IllegalStateException(
                                "Duplicate member during range retrieval");
                    }
                    members.add(dn);
                    countThisRange++;

                    if (members.size() > MAX_MEMBERS) {
                        throw new IllegalStateException(
                                "Too many group members");
                    }
                }
            } finally {
                values.close();
            }

            if (last) {
                // Only declare COMPLETE when the server returns the final slice.
                return List.copyOf(members);
            }

            if (countThisRange != upper - low + 1) {
                throw new IllegalStateException(
                        "Range metadata and values disagree");
            }

            // Advance using the server's ACTUAL HIGH, not
            // the requested size from the client.
            next = upper + 1;
        }

        throw new IllegalStateException(
                "Group member read exceeded request limit");
    }
}
~~~

### How to Read the Service Logic

1. Acquire **one `DirContext`** using the reader service account.
2. Start at `low=0`, requesting up to 1,000 values.
3. Enumerate returned attribute IDs to find `member;range=...`.
4. Parse `low`, `high`, or `*` from the **response**.
5. Verify the returned start matches the requested offset and the response is sane.
6. Read each DN from `Attribute.getAll()`, rejecting null/invalid entries.
7. If `high=*`, return an immutable copy and treat range reading as complete.
8. Otherwise, set `next = high + 1`.
9. On ACL denial, timeout, invalid range, attempt cap, or missing attribute, **throw an exception** rather than returning an incomplete list.
10. Close the context in `finally` regardless of success or failure.

### Important Limitations of This Example

- Supports **AD range retrieval** only; do not use as a generic reader across all directory products.
- `approvedRelativeGroupDn` must be constructed and authorized by the service layer; passing arbitrary HTTP input directly is dangerous.
- Reusing one connection across rounds satisfies Microsoft's guidance that value ordering stays consistent **on the same connection if the attribute is not modified**. This is **not** a snapshot guarantee under concurrent writes.
- Caps of `50,000` members, `60` requests, and `15 seconds` are **illustrative policies**; tune to actual scale. The deadline check runs before each round and cannot abort a hung JNDI call mid-round, so configure connect/read timeouts too.
- `HashSet` detects duplicate DNs by string equality. DNs can be semantically equivalent with different casing or escaping; if strict identity reconciliation is needed, normalize with an appropriate DN parser and case rules.
- When a group genuinely has zero `member` values, the code **deliberately fails** instead of assuming null means empty, because ACLs can also hide the attribute. Handling empty groups requires dedicated ACL and schema verification.
- If the server returns ranges that violate the AD contract, investigate the server/provider rather than guessing offsets from `members.size()` while ignoring attribute names.

## 11. Dedicated Spring LDAP Beans for Group Queries

In an AD environment, configure Spring Boot to use a least-privilege group-reader service account.

`application.yml`:

~~~yaml
directory:
  url: ldaps://ad.example.org:636
  base: DC=example,DC=org
  reader:
    bind-dn: CN=svc-group-reader,OU=Service,DC=example,DC=org
    password: "${LDAP_GROUP_READER_PASSWORD}"
~~~

This is a custom namespace read via `@Value` in JavaConfig.

`config/DirectoryContextConfig.java`:

~~~java
package com.example.directory.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryContextConfig {

    @Bean("directoryContextSource")
    public LdapContextSource directoryContextSource(
            @Value("${directory.url}") String url,
            @Value("${directory.base}") String base,
            @Value("${directory.reader.bind-dn}") String principal,
            @Value("${directory.reader.password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(principal);
        source.setPassword(password);
        source.setReferral("throw");
        return source;
    }

    @Bean("groupReadTemplate")
    public LdapTemplate groupReadTemplate(
            LdapContextSource directoryContextSource) {
        LdapTemplate template = new LdapTemplate(
                directoryContextSource);
        template.setIgnoreSizeLimitExceededException(false);
        template.setIgnorePartialResultException(false);
        return template;
    }
}
~~~

In this example:

- `ContextSource.base=DC=example,DC=org`.
- Full group DN is `CN=Engineering-All,OU=Groups,DC=example,DC=org`.
- **Relative** DN passed to `ctx.getAttributes(...)` is `CN=Engineering-All,OU=Groups`.
- `setReferral("throw")` prevents silently following an unapproved destination and forwarding credentials.
- `setIgnoreSizeLimitExceededException(false)` is critical for searches returning many **entries**, though it **does not fix range-limited `member` values**.
- Also configure JNDI timeouts and truststore/TLS, not just per-search time limits.

### Never Use Admin/Root to Work Around Errors

If a reader cannot see `member` due to ACLs:

- Do not switch straight to a directory administrator account.
- Verify read permissions for `member` and `cn` on the approved branch.
- Reproduce with the exact same Bind DN via `ldapsearch`.
- Evaluate privacy impact, as group membership lists can expose org structure and access privileges.
- Keep credentials in a secret manager; never print them to logs.

## 12. Reading Multi-Valued Attributes in OpenLDAP

In OpenLDAP with `groupOfNames`, group membership is normally returned directly under the `member` attribute when the account has read permission and the server imposes no custom limits.

~~~java
import java.util.ArrayList;
import java.util.List;

import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;

public List<String> readStandardMembers(
        DirContext ctx, String groupRelativeDn)
        throws NamingException {

    Attributes attrs = ctx.getAttributes(
            groupRelativeDn, new String[] { "member" });

    Attribute member = attrs.get("member");
    if (member == null) {
        // Distinguish: no members, ACL blocks read,
        // wrong projection, or directory schema mismatch.
        throw new IllegalStateException(
                "member attribute was not readable");
    }

    List<String> result = new ArrayList<>();
    NamingEnumeration<?> values = member.getAll();
    try {
        while (values.hasMore()) {
            Object value = values.next();
            if (!(value instanceof String dn)) {
                throw new IllegalStateException(
                        "Unsupported member value type");
            }
            result.add(dn);
        }
    } finally {
        values.close();
    }
    return List.copyOf(result);
}
~~~

**Do not send `member;range=...` to OpenLDAP** without evidence that the server supports that extension. If the server does not recognize the range option, an omitted attribute in the response **is not proof that the group is empty**.

### Schema and Semantic Differences

| Directory / Model | Common Object Class | Membership Attribute | Notes |
| --- | --- | --- | --- |
| OpenLDAP DN-based groups | `groupOfNames` | `member` | DN values; schema typically requires at least one member. |
| LDAP `groupOfUniqueNames` | `groupOfUniqueNames` | `uniqueMember` | Value syntax and rules can differ. |
| POSIX LDAP | `posixGroup` | `memberUid` | Usually stores UIDs, **not DNs**. |
| Active Directory | `group` | `member` | DN values; large groups may require `range`. |
| Active Directory reverse membership | `memberOf` attribute on user | `memberOf` | Does not automatically equate to all roles, nested groups, or primary group. |

**Do not replace `member` with `memberUid` in a filter and expect identical semantics.** DNs and UIDs are two distinct identifier types.

## 13. Spring Data LDAP ODM Can Silently Map Truncated Members

Example entity representing an LDAP group:

~~~java
import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = {"top", "groupOfNames"}
)
public class DirectoryGroup {

    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String name;

    @Attribute(name = "member")
    private Set<Name> members;

    // Constructors/getters/setters in a real project.
}
~~~

Repository:

~~~java
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryGroupRepository
        extends LdapRepository<DirectoryGroup> {
}
~~~

This entity fits a **standard `groupOfNames` schema**, but it does not guarantee retrieving all `member` values across all server types.

### Why Be Careful on AD?

ODM/repository flows request and map the attribute named **`member`**. AD may actually return `member;range=0-1499`. Depending on the mapper/provider version, the `members` field may end up partial, empty, or mapped unexpectedly.

Therefore:

- Never treat `repository.findById(groupDn).get().getMembers().size()` as the exact member count of a large AD group.
- Never use a partially mapped entity to overwrite the full `member` list.
- Never call `repository.save(group)` after loading a large group without verifying data completeness, as an update could drop values or cause schema/concurrency errors.
- If full enumeration is required, build a **dedicated AD range reader** or a tested compatible adapter.
- If you only need to check one user's membership, avoid downloading the full list as shown in the next section.

### DTOs Should Not Expose the Full List

A `GET /groups/{id}` admin API endpoint might return only:

~~~json
{
  "name": "Engineering-All",
  "memberCountComplete": false,
  "membersLoaded": 1000,
  "warning": "MEMBERSHIP_NOT_FULLY_LOADED"
}
~~~

This is an **example HTTP contract**, not a standard LDAP response. If the business requires an exact total, implement a complete retrieval workflow with permission checks instead of extrapolating from one range.

## 14. Checking Whether One User Belongs to a Group: Ranges Are Not Always Needed

If the goal is merely "Does Lan belong to Engineering-All?", fetching 3,200 or 30,000 DNs is expensive and risks exposing other members' data.

Instead of downloading every `member`, ask the LDAP server to **Search the group entry itself** with a filter matching `member` against **Lan's full DN**.

### Example Using LdapTemplate

~~~java
import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.ldap.support.LdapNameBuilder;

public boolean isDirectMember(
        LdapTemplate template,
        String validatedGroupName,
        String validatedUid) {

    Name groupRelativeDn = LdapNameBuilder
            .newInstance("OU=Groups")
            .add("CN", validatedGroupName)
            .build();

    Name fullUserDn = LdapNameBuilder
            .newInstance("DC=example,DC=org")
            .add("OU", "People")
            .add("CN", validatedUid)
            .build();

    LdapQuery query = LdapQueryBuilder.query()
            .base(groupRelativeDn.toString())
            .searchScope(SearchScope.OBJECT)
            .countLimit(1)
            .timeLimit(2_000)
            .attributes("cn")
            .where("objectClass").is("group")
            .and("member").is(fullUserDn.toString());

    List<String> found = template.search(
            query,
            (AttributesMapper<String>) attrs ->
                attrs.get("cn").get().toString());

    return !found.isEmpty();
}
~~~

**Important precondition:** this example targets **AD** and assumes the user's actual DN has RDN `CN=<validatedUid>` under `OU=People`. In AD, the `sAMAccountName` login name **does not necessarily match CN/RDN**. Therefore, in a real application, obtain `fullUserDn` through a **verified DN resolution step** (such as searching by `sAMAccountName`/`objectGUID` in an approved base) rather than constructing DNs by guessing from usernames.

For OpenLDAP, adjust objectClass, base, and group attributes to match your schema. LDAP filters on `member` require proper **search/compare** permissions; insufficient rights can produce results that look like non-membership.

### Advantages

- Searches only **one group entry** using `OBJECT` scope.
- Avoids transferring thousands of member DNs over the network.
- Avoids range handling whenever the server can evaluate `(member=userDN)` directly.
- Reduces exposure of large group membership lists.
- Easier to bound requests and enforce API-level ACLs.

### Limitations

- Proves only **direct membership** based on attributes/filters supported by the server.
- Does not automatically evaluate nested groups, primary groups, or AD role policies.
- An empty result can stem from wrong ACLs, filters, or bases—not only "not a member."
- For sensitive authorization decisions, rely on a trustworthy authentication/authorization service rather than trusting a boolean from a query whose completeness isn't verified.

You can use AD-specific capabilities for nested membership (such as LDAP matching rule `1.2.840.113556.1.4.1941`), but that is **not a generic LDAP feature** and must be verified against the real DC, schema, and ACLs.

## 15. An Easy Trap: `get("member")` vs. `get("member;range=0-1499")`

Suppose Java receives:

~~~text
Attributes:
  cn: Engineering-All
  member: <no values>
  member;range=0-1499: 1,500 values
~~~

Then:

~~~java
attrs.get("member");             // may be null or empty
attrs.get("member;range=0-1499"); // only matches if the ID matches the response verbatim
~~~

However, the server may return:

~~~text
member;range=0-999
member;range=1000-*
~~~

It is much safer to iterate `attrs.getAll()` and parse IDs **case-insensitively**. Do not treat `member;range` as a fixed new schema attribute mapped statically via `@Attribute(name="member;range=0-1499")`: as offsets change, the attribute name changes too.

### Why Use `next = returnedHigh + 1`?

The client requests `member;range=0-1499`, yet the server may return `member;range=0-999` due to a lower policy cap. If the client increments the offset to **1500**, values 1000–1499 are skipped. **Always read `high` from the response attribute name.**

### Why Recognize `*`?

If the response is `member;range=1500-*`, that marks the **final slice**; do not keep requesting `member;range=3000-4499` or treat `*` as a number.

### Do Not Attach Meaning to Ordering

Microsoft documents that value order in range retrieval can be arbitrary, remaining stable only on the same connection while the attribute is unmodified. Never use "the 1,200th member" as a business ID; when storing or reconciling records, use DNs or directory-specific stable object IDs.

## 16. When a Group Changes While Reading Multiple Ranges

Suppose before round 1, the group holds 3,200 DNs. Right after the client reads `0-999`, an administrator removes 10 members from the front of the list. Indices of remaining values shift; subsequent range reads may miss or duplicate members even though every individual response looks valid.

**Range retrieval is not a transactional snapshot.**

Mitigations:

1. Reuse the same connection to the same DC throughout the read.
2. Minimize elapsed time between rounds; cap total rounds and total duration.
3. For strict audit or consistency needs, capture a group change marker before/after (where supported by the server) and retry if modified.
4. If business operations allow, temporarily pause membership writes during an export/reconciliation window.
5. Add cross-checks or reconciliation rather than trusting a single read pass.
6. Never use a partially read list to make **grant-permission** decisions.
7. Mark errors or gaps as `incomplete`; never return a partial list as definitively complete.

For instance, AD provides metadata like `uSNChanged` and `whenChanged` to help detect changes, though checking them **does not create a cross-DC snapshot**. Permissions to read operational attributes also differ across directories and must be tested.

## 17. Security When Reading Large Groups

Group membership lists can be sensitive: they expose org charts, admin accounts, privileged group members, and organizational relationships.

### Minimum Safeguards

- **Separate reader and writer service accounts**; readers must not have permission to add/remove `member` or modify groups.
- **Never Bind as rootdn/Domain Admin** for ordinary reads.
- Use **LDAPS or StartTLS** with CA/hostname verification before Simple Bind.
- Never log raw `member` DNs, passwords, raw LDAP diagnostics, or full directory entries in public logs.
- Use tightly scoped DTOs; never expose full group memberships to unauthorized clients.
- Enforce limits on range count, entry count, payload size, timeouts, and HTTP endpoint authorization.
- Never let HTTP clients supply arbitrary `baseDn`/`groupDn`/`range` values; construct DNs from verified IDs and approved OUs.
- When receiving LDAP referrals, never forward credentials to unapproved servers outside an allowlist.
- If a Search returns incomplete data due to ACLs, never fall back to admin credentials.
- Log request ID, authorized group ID, range count, elapsed time, and status (`COMPLETE/INCOMPLETE/FAILED`).

Permission to read `member` in LDAP does not equal permission to view that list via an API. **HTTP authorization**, **Bind identity**, and **LDAP ACLs** must all be enforced.

## 18. Common Errors and Classification

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Found 1 group with only 1,500 members | AD `MaxValRange` | Read `member;range` across multiple rounds; do not increase `countLimit`. |
| Search returns only 1,000 group entries | AD `MaxPageSize` or Search policy | Use Paged Results Control and preserve cookie. |
| `attrs.get("member")==null` | AD returned ranged name, ACL hid attr, or attr absent | Enumerate attribute IDs; do not assume empty group. |
| Requested `0-1499` but got `0-999` | Server cap lower than request | Next request starts at **1000**, not 1500. |
| Response `member;range=1500-*` | Final slice | Stop; do not issue further requests. |
| No range response | Unsupported server/ACL/wrong entry/empty attribute | Error or verify schema/ACL; never return COMPLETE. |
| Range ID offset mismatches expectation | Server/provider anomaly or concurrent edit | Fail closed; check connection and concurrent changes. |
| Duplicate member values across ranges | Concurrent modification or unstable mapping | Do not treat as snapshot; reconcile/bounded retry. |
| LDAP resultCode `4` | Search hit `sizeLimitExceeded` | Do not treat partial results as complete. |
| LDAP resultCode `3` | Search exceeded `timeLimit` | Optimize filter/indexes, bound time, handle timeouts. |
| LDAP resultCode `11` | Administrative limit exceeded | Check server policy; do not retry unboundedly. |
| Group not found due to wrong class | AD `group` differs from `groupOfNames` | Use the server-appropriate `objectClass`. |
| `memberOf` missing/incomplete | Directory does not populate it fully or computes differently | Do not infer full membership; verify server behavior. |
| Membership query returns no group despite valid DN | ACL blocks Search on `member` | Check Bind identity/ACLs and filter; do not escalate privileges. |
| Paging repeats page 1 | Dropped cookie or switched connections | Preserve cookie on the same underlying connection. |
| TLS handshake error | Invalid CA/hostname/SAN | Never disable certificate verification to retry. |
| Directory offline | DNS/TCP/SSL/network failure | Never fabricate `LDAP 49`/`LDAP 4` when no resultCode arrived. |

### Client Exceptions Are Not Always LDAP Result Codes

JNDI may throw `javax.naming.SizeLimitExceededException`, `TimeLimitExceededException`, or `CommunicationException`. Spring LDAP typically translates them into unchecked exceptions under `org.springframework.ldap.*`.

`LdapTemplate` provides an `ignoreSizeLimitExceededException` option; per API docs, some versions default it to `true`, allowing applications to silently receive **truncated** lists without raising an error. For completeness-sensitive flows, configure strict handling and test it.

**There is no way to prove all groups were read solely from `List.size()`.** You need proof of the terminal range or terminal empty cookie, depending on the mechanism.

## 19. Practicing with LDAP CLI Tools

Test directory behavior with `ldapsearch`. Use `-W` to prompt interactively for passwords; keep secrets off the command line.

### 19.1. Active Directory: Inspecting Ranged Member Attribute Names

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ad.example.org:636 \
  -D "CN=svc-group-reader,OU=Service,DC=example,DC=org" -W \
  -b "CN=Engineering-All,OU=Groups,DC=example,DC=org" \
  -s base "(objectClass=group)" \
  "member;range=0-999"
~~~

When multiple values exist, inspect the attribute name returned by the server, e.g.:

~~~text
member;range=0-999: CN=Lan,OU=People,DC=example,DC=org
member;range=0-999: CN=Minh,OU=People,DC=example,DC=org
...
~~~

If this is the last slice, you may see `member;range=0-*`. Never assume the server always returns exactly 1,000 values.

### 19.2. Active Directory: Fetching the Next Range

If the response ends at `member;range=0-999`, run:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ad.example.org:636 \
  -D "CN=svc-group-reader,OU=Service,DC=example,DC=org" -W \
  -b "CN=Engineering-All,OU=Groups,DC=example,DC=org" \
  -s base "(objectClass=group)" \
  "member;range=1000-1999"
~~~

Note: two separate CLI invocations may open **two separate connections**; therefore, under concurrent updates, they **do not** match the same-connection behavior of a Java range loop.

### 19.3. AD: Many Entries Require Paged Results

~~~bash
ldapsearch -x \
  -H ldaps://ad.example.org:636 \
  -D "CN=svc-group-reader,OU=Service,DC=example,DC=org" -W \
  -b "OU=Groups,DC=example,DC=org" -s one \
  -E pr=200/noprompt \
  "(objectClass=group)" dn cn
~~~

`-E pr=200/noprompt` is the **OpenLDAP `ldapsearch` client** syntax for the paged-results control; the server must still support RFC 2696. It paginates **group entries**, not `member` ranges within each group.

### 19.4. OpenLDAP: Reading Standard Member Values

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "cn=engineering,ou=groups,dc=example,dc=org" \
  -s base "(objectClass=groupOfNames)" member
~~~

Do not use `(objectClass=group)` for OpenLDAP `groupOfNames` entries unless the server defines that class.

## 20. Per-Directory Testing Matrix

For meaningful tests, prepare **both test server types** (or matching fixture models) and document each server's capabilities. Do not try to force OpenLDAP to emit `member;range` just to mimic AD.

| Test Case | AD DS | OpenLDAP | What to Verify |
| --- | --- | --- | --- |
| Small group | Normal or terminal range read | Standard `member` | No missing members. |
| Exact effective-threshold group | Inspect actual response ID | Does not assume AD range | Never infer completeness from `size()`. |
| Over-threshold group | Multiple `member;range` rounds | Read/limit depends on server | Retrieves all or returns INCOMPLETE. |
| Server returns fewer than requested | Can happen | AD range N/A | Next round starts at `high+1`. |
| Server returns `member;range=low-*` | Terminal range | N/A | Stops cleanly. |
| Response lacks attribute | ACL/empty/unsupported | ACL/empty/schema | Never assumes COMPLETE. |
| Group modified between rounds | Requires reconciliation | Can also shift during read | Never promises snapshot. |
| Search exceeds entry limit | MaxPageSize/server policy | sizelimit/server policy | Paged Results when supported. |
| Empty paged search cookie | End of pages | End of pages | Stops pagination. |
| Paged search switches connections | May lose state | Depends on server | Reuses same connection. |
| Reader lacks Search on `member` | May return no matches | May return no matches | Distinguish ACL from non-membership. |
| Reader lacks Read on `member` | Values may be hidden | Values may be hidden | Never escalate privileges automatically. |
| Indirectly nested member | Separate nested group policy | Depends on schema/overlay | Never conflate direct and transitive. |
| Group in wrong naming context | Search uses wrong base | Search uses wrong base | Do not conclude entry does not exist. |
| Referral to another server | Control destination | Control destination | Never forward credentials outside policy. |
| LDAP connection/TLS timeout | May receive no LDAPResult | Same | Never fabricate sizeLimit error. |
| Empty group | May have no `member` | `groupOfNames` usually requires a member | Explicit policy for empty/hidden. |
| Concurrent member additions | Ranges may shift | Standard reads aren't snapshots either | Detect/reconcile. |

### 20.1. Unit Testing the Range Parser

Extract response-ID parsing into a pure Java helper so it can be unit-tested independently of a live AD server. Minimum cases:

~~~text
member;range=0-999      -> low=0, high=999, not last
member;range=1000-*     -> low=1000, last=true
member;range=0-499      -> nextLow=500
member;range=0-*        -> low=0, last=true
MEMBER;RANGE=0-999      -> depending on case-insensitive policy
member                  -> not a ranged attribute
member;range=abc-*      -> invalid
member;range=-1-999     -> invalid
member;range=500-100    -> invalid
~~~

Add tests for oversized integers causing `NumberFormatException`, two conflicting ranged attributes, no values, duplicate members, and hitting `MAX_REQUESTS`. **Never** let those errors produce a complete list.

### 20.2. Integration Testing with Groups Over 1,500 Members

In an AD test environment, create a group exceeding the active `MaxValRange`. Do not rely on 1,500 as an absolute constant; inspect the actual policy and size your test fixture accordingly.

Procedure:

1. Verify the Bind DN can read `member` on a small group.
2. Create or pick a large test group with a known member count.
3. Read `member` once and list returned attribute IDs.
4. Read every range on a single context until `*`.
5. Compare the full DN set against the expected fixture—not just the count.
6. Test a smaller server-imposed slice if your test environment allows configuring it.
7. Verify the reader account cannot Modify `member`.
8. Capture round-count and latency metrics without logging real DNs.
9. Clean up test data; never modify production authorization groups.

### 20.3. Testing a Complete Sync Cycle

For a permission sync job, completion holds only when:

- The entry search read **all pages**;
- For every group requiring a member list, `member` read **all ranges** where required by the server;
- No size/time/admin limit exceptions or unhandled referrals occurred;
- Concurrent group changes are reconciled;
- Application resource limits were respected.

If any condition cannot be guaranteed, record status **FAILED/INCOMPLETE**—never persist a "synced all members" checkpoint.

## 21. Limit Configuration and Operability

### Metrics to Monitor

| Metric | Why |
| --- | --- |
| `ldap.search.entry.count` | Detect queries returning large numbers of entries. |
| `ldap.search.page.count` | Track paging overhead. |
| `ldap.group.range.request.count` | Track round trips for multi-valued attributes. |
| `ldap.group.member.value.count` | Track actual group size (never use as a metric tag/label). |
| `ldap.group.read.duration` | Detect oversized groups or slow servers. |
| `ldap.group.read.incomplete` | Alert whenever member retrieval fails to finish. |
| `ldap.error.size_limit` | Distinguish server policy limits from app errors. |
| `ldap.error.tls_or_network` | Avoid confusing transport failures with missing results. |

### Layered Timeouts

- `SearchRequest.timeLimit` (protocol): **seconds**.
- `LdapQueryBuilder.timeLimit(...)`: **milliseconds** in Java/JNDI.
- JNDI connect/read timeouts: configured per provider/JDK.
- Total traversal duration across ranges and pages: must be bounded by the application.
- HTTP deadline: not automatically enforced just because a single Search sets `timeLimit`.

Reading 30 ranges at 2 seconds each can easily breach API SLAs. **Both** per-request timeouts and an overall deadline are required.

### Memory Limits

A group with 100,000 long member DNs consumes significant Java heap if loaded into a `List<String>`. For very large datasets, process in batches into a controlled sink while still tracking **incomplete status** until the terminal range arrives. Never publish a partial list to an authorization system as complete data.

## 22. Choosing the Right Strategy per Use Case

| Goal | Preferred Solution | Why |
| --- | --- | --- |
| Find 20 groups by name | Search with base/filter/`countLimit` | No complex paging needed for few entries. |
| List all groups in a large OU | Simple Paged Results | Solves the **entry** limit. |
| Display all members of a large AD group | AD range retrieval | Solves the **value** limit on one entry. |
| Check if one user belongs to a group | Filter `(member=fullUserDn)` on the group entry | Avoids fetching all members; subject to ACLs and schema. |
| Export all groups and members | Paging + range + reconciliation | Two independent limits. |
| Small OpenLDAP group | Standard `member` read | Avoids assuming AD extensions. |
| POSIX group | Read `memberUid` and map UIDs | Different schema and identifier type. |
| Sensitive API authorization | Reliable authorization flow, fail closed | Never grant access from truncated lists. |

## 23. Common Mistakes

1. **Setting `countLimit(10_000)` expecting AD to return 10,000 members**: `countLimit` counts **entries**, not attribute values.
2. **Using an LDAP paging cookie to fetch more `member` values**: cookies paginate Search **entries**, not member offsets.
3. **Hardcoding 1,500 in the application**: servers may return fewer, and `MaxValRange` is configurable.
4. **Incrementing offsets by requested count instead of response**: risks skipping DNs when the server returns a shorter slice.
5. **Not checking for `*`**: causes infinite loops or misclassifying completion.
6. **Reading only `attrs.get("member")`**: misses ranged attributes returned by AD.
7. **Assuming absent attribute = empty group**: may be caused by ACLs or schema mismatch.
8. **Using `groupOfNames` against AD without verifying schema**: `objectClass` differs between directory products.
9. **Treating `memberOf` as the complete effective group set**: misses direct/nested/primary group differences and read restrictions.
10. **Mapping partial results into `Set<Name>` and calling `save`**: risks corrupting the group or dropping members.
11. **Using raw group DNs supplied by HTTP clients**: risks out-of-scope queries and data exposure.
12. **Reading sequential ranges from random DCs**: replication/ordering differences can yield inconsistent slices.
13. **Letting users query full group memberships freely**: exposes org data and creates heavy server load.
14. **Falling back to admin when reader hits ACLs**: violates least-privilege policy.
15. **Ignoring `SizeLimitExceededException` in completeness-critical jobs**: corrupts checkpoints.
16. **Believing range retrieval is an ACID snapshot**: concurrent edits still cause omissions/duplicates.
17. **Testing only with 3-person groups**: fails to exercise `MaxValRange` behavior.
18. **Not capping total range read attempts**: risks resource exhaustion or infinite loops.

## 24. Practice Exercises

**Exercise 1 — Two independent limits.** A directory holds 2,500 group entries; one group has 3,200 members. Explain why Paged Results is needed for the group list and range retrieval is needed for the large group. Outline both flows separately.

**Exercise 2 — Parsing response ranges.** The client requests `member;range=0-1499`, and the server returns `member;range=0-999`. Show how to compute `nextLow`, construct the next request, and explain why starting at 1,500 is wrong.

**Exercise 3 — Terminal marker.** Given response `member;range=2000-*`, state its meaning and termination rule. Why is `*` here not an LDAP search filter wildcard?

**Exercise 4 — Java range reader.** Package the code from section 10 into a component accepting a **verified group ID**, building the DN with `LdapNameBuilder`, enforcing max members/ranges/duration, and returning complete status or throwing an exception. Write unit tests for the parser.

**Exercise 5 — ACL verification.** A reader service account only has read access to `cn`/`member` under `OU=Groups`. Attempt to Modify `member` and confirm LDAP rejects it. Then use that same reader account to verify a large group is not truncated due to ACLs.

**Exercise 6 — Server capabilities.** Set up a test AD instance (or authorized test directory) and compare it with OpenLDAP. Document `objectClass`, member attributes, multi-entry search behavior, and large multi-valued attribute responses. Do not force OpenLDAP to support ranges.

**Exercise 7 — Avoiding full group downloads.** Write a Search targeting the group entry itself with `(member=fullUserDn)` to check direct membership. Compare request count and bytes transferred against reading all ranges.

**Exercise 8 — Concurrent updates.** In a test directory, add/remove members between range reads. Observe duplicates/omissions, and discuss change markers and reconciliation mechanisms when results feed authorization.

**Exercise 9 — Truncated repository mapping.** Create an ODM entity with `@Attribute(name="member") Set<Name>`, read an AD group exceeding `MaxValRange`, and compare against the range reader. Perform **reads only**—do not call `repository.save` on real groups.

**Exercise 10 — Paging + range.** Diagram a two-tier pipeline: iterate through all groups using paging cookies, then read `member;range` for each group. Define when a batch may be marked COMPLETE.

## 25. Self-Assessment Questions

1. Does LDAP `sizeLimit` bound the number of entries or the number of values in `member`?
2. How do Active Directory's `MaxPageSize` and `MaxValRange` differ?
3. When a Search returns one group entry, why might members still be missing?
4. How many **indices** does `member;range=0-1499` span if fully returned?
5. If the response is `member;range=0-499`, where must the next request start?
6. What does `member;range=1500-*` indicate?
7. Why must you never hardcode 1,500 across all DCs?
8. Why can `attributes.get("member")` be null even when an AD group has thousands of members?
9. Why must you inspect `Attribute.getID()` before determining the actual returned range?
10. Can a paging cookie replace `member;range`?
11. What is the difference between `groupOfNames.member` and `posixGroup.memberUid`?
12. For Active Directory, why is `objectClass=group` more appropriate than `groupOfNames` when querying AD groups?
13. Why does range retrieval on a single connection still not guarantee a snapshot if the group is modified concurrently?
14. If the response lacks a ranged attribute, can you immediately conclude the group is empty?
15. Why can Spring Data LDAP `@Attribute(name="member")` fall short on very large AD groups?
16. Why should you never call `repository.save(group)` when the entity holds only a subset of `member` values?
17. If you only want to know whether one user belongs to a group, how can you avoid reading all members?
18. Does `memberOf` always include nested groups and primary groups across all servers?
19. Why does a successful `SearchResultDone` with 1 entry not mean all `member` values were returned?
20. What tests are required to prove a group-sync workflow read complete data?

**Takeaway:** Limiting the number of **entries** returned by an LDAP Search and limiting the number of **values** inside a single attribute are **two distinct problems**. For many entries, use the Simple Paged Results Control. For Active Directory groups with oversized `member` lists, read `member;range=low-high` iteratively, advance offsets using the **actual returned `high`**, and finish only upon receiving `member;range=low-*`. Never treat missing attributes, capped Search results, or unverified repository mappings as proof of complete group data. Security, schemas, ACLs, TLS, timeouts, and concurrent updates must all be factored into the design.

### References

- [Microsoft MS-ADTS — Range Retrieval of Attribute Values](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/e27b48db-6f82-44cd-9038-2e54f790cc1f): `range=low-high` syntax, `*` marker, response metadata, and value ordering.
- [Microsoft MS-ADTS — LDAP Policies](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/3f0137a1-63df-400c-bf97-e1040f055a99): `MaxPageSize`, `MaxValRange`, `MaxQueryDuration`, and policy configuration.
- [Microsoft — Enumerating Groups That Contain Many Members](https://learn.microsoft.com/en-us/windows/win32/ad/enumerating-groups-that-contain-many-members): why range retrieval is required on AD.
- [Microsoft — Paging Search Results](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/ldap/paging-search-results): Simple Paged Results and entry limits on AD.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): SearchRequest, SearchResultEntry, sizeLimit, timeLimit, and resultCode.
- [RFC 2696 — LDAP Control Extension for Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696): cookies and entry pagination mechanics.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entries, attributes, DNs, and schemas.
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN escaping.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter escaping when checking membership.
- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519): `groupOfNames`, `member`, and `groupOfUniqueNames`.
- [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): `DirContextProcessor`, paged results, and `SingleContextSource`.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `lookup`, `search`, count limits, and exception policies.
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/): ODM, `@Entry`, `@Attribute`, and repositories.
- [Java SE — Attributes API](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/Attributes.html): `getAll`, `get`, and attribute IDs.
- [Java SE — DirContext API](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/DirContext.html): `getAttributes` and directory operations.
