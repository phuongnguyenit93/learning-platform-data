# Reducing Unnecessary Returning Attributes in Spring LDAP

An LDAP query can have a **very selective filter** and still be slow when each result returns dozens of unused attributes, especially photos, certificates, group lists, or large multi-valued attributes. In **Spring LDAP**, specifying the exact list of *returning attributes* reduces data transferred over the network, LDAP response decoding overhead, memory allocation, and result mapping to Java.

This lesson belongs to the **Performance** chapter of **SPRING_LDAP**. It focuses on selecting needed attributes using `LdapQueryBuilder`, `LdapTemplate`, and `SearchControls`; handling missing, multi-valued, and binary data; caveats when using `LdapClient` or Object-Directory Mapping (ODM); and how to measure optimization impact while preserving semantics, access permissions, TLS, and authentication flows.

## 1. What are returning attributes?

An LDAP `SearchRequest` contains several fields: `baseObject` (base DN), `scope`, `filter`, `attributes`, and search limits. The **attributes** field tells the server which attribute types to include in each `SearchResultEntry`. For example:

```text
Search base:  ou=people,dc=example,dc=org
Scope:        SUBTREE
Filter:       (&(objectClass=inetOrgPerson)(uid=alice))
Attributes:   uid, cn, mail
```

An entry may store:

```ldif
dn: uid=alice,ou=engineering,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
givenName: Alice
mail: alice@example.org
telephoneNumber: +84-28-0000-0000
description: Engineering manager
jpegPhoto:: <illustrative-binary-data>
userCertificate;binary:: <illustrative-binary-data>
```

If a list screen only displays name and email, the client only needs `cn` and `mail` (or `uid` if used as an identifier). There is no business reason to load `jpegPhoto` or `userCertificate` for every row in the list.

**Important distinction:** the DN is the name of the entry and is used to locate it; it is not a regular attribute that must be listed in `attributes`. The `dn` value at the top of LDIF is entry identification metadata. In Java, different mapping APIs can provide the DN alongside search results via the context or result name, rather than from `attrs.get("dn")`.

### What data drives the cost?

```mermaid
flowchart LR
    A["Spring LDAP Application"] -->|"SearchRequest: base, filter, attributes"| B["LDAP server"]
    B --> C["Evaluate filter / ACL / index"]
    C --> D["Read requested attributes"]
    D --> E["Encode SearchResultEntry"]
    E -->|"Data over network/TLS"| F["JNDI decode"]
    F --> G["AttributesMapper / ODM"]
    G --> H["DTO / API response"]
```

Reducing returning attributes mainly affects **reading and assembling returned data, network transmission, decoding, and mapping**. It **does not automatically reduce the number of candidates examined to evaluate the filter**, nor does it replace choosing a good base DN, scope, filter, and indexes.

## 2. What happens when no attributes are specified?

According to LDAP's attribute selection mechanism (RFC 4511), the following expressions have distinct meanings:

| Requested list | Standard meaning | Example usage |
| --- | --- | --- |
| No list specified, or empty list at protocol level | Returns the entry's **regular user attributes** | Convenient default, but risks fetching too much |
| `*` | Requests all **user attributes** | Viewing a full entry during controlled diagnostics |
| `+` | Requests **operational attributes** per RFC 3673 if supported by server | E.g., viewing operational metadata |
| `*` together with `+` | Requests both returnable user attributes and operational attributes | Specialized investigation; avoid in normal APIs |
| `1.1` | Selects **no attributes** | Checking entry existence when attribute contents are not needed |
| `uid`, `cn`, `mail` | Requests only the named attributes | User list DTO |
| `cn`, `mail`, `modifyTimestamp` | Requests both business fields and specific metadata | Audit screen; only when permissions and server support it |

`1.1` has special meaning when requesting no attributes. If accompanied by other attribute names, the server ignores the `1.1` indicator and processes the remaining names according to LDAP rules. `+` is an extension mechanism; do not assume every server supports it or returns the same fields. Some servers expose specific operational attributes, such as `entryUUID` or `modifyTimestamp` in supporting implementations, and may apply additional ACLs.

**Not every attribute in the schema is always returned.** An attribute may be absent because the entry has no value, the user lacks read permission, the server does not support that type, the attribute is operational and was not requested, or the provider represents it differently. Selecting `*` does not guarantee receiving all operational metadata either.

### Misconceptions to avoid

- **Omitting `attributes` in the builder** usually triggers the default behavior of returning user attributes. It does not mean "return no attributes".
- **Using `(uid=alice)` in the filter** does not mean `uid` automatically appears in the results when the returning list only asks for `cn` and `mail`. Filter conditions and returning attribute lists are two independent parts.
- **Reading only two fields in a DTO** does not mean the server only sent two fields: if the search still requested all user attributes, JNDI may already have received and decoded plenty of data before the mapper discarded it.
- **Only fetch `objectClass` when needed** for mapping/schema logic; using `objectClass` in a filter does not obligate the application to retrieve its value.
- **Entry count limits** (such as `countLimit(100)`) limit the number of results, whereas returning attributes limit *the data width of each result*.

## 3. Why can one large field skew total latency?

Suppose a screen needs to display 200 people. Each person has a `jpegPhoto` averaging 200 KiB and several text fields totaling 250 bytes. These are **hypothetical** figures to illustrate relative scale.

| Data return approach | Attribute payload portion only | Potential overhead |
| --- | ---: | --- |
| 200 entries × 200 KiB photo | Roughly **39.1 MiB** of photos | Network/TLS transfer, decoding, retaining byte arrays, GC |
| 200 entries × 250 bytes text | Roughly **48.8 KiB** of text | Dramatically smaller; suitable for lists |
| 200 entries × 250 bytes text + photo when opening one person's details | Roughly 48.8 KiB + 200 KiB for the opened photo | Allocates cost to actual user actions |

These values represent only hypothetical content sizes, **not bytes on the wire**: the LDAP protocol, attribute names, BER/TLS, paging, and data representation all add overhead. Besides photos, multi-valued attributes such as `member` on large groups or schema-specific attribute histories can also consume substantial resources.

Actual cost is incurred across:

1. **Server:** fetching/preparing data for each attribute, checking read permissions, and encoding the LDAP response.
2. **Network:** transmitting more bytes, especially costly across distant regions or under high concurrent requests.
3. **JNDI client:** receiving and decoding attributes, constructing `Attributes`, `Attribute`, and data arrays.
4. **Spring application:** mapping many fields or `byte[]` into DTOs/ODM objects and holding them until GC.
5. **API layer:** if the application further serializes data to JSON, base64 can inflate payloads; worse, it may inadvertently expose unneeded sensitive attributes.

Even a single 200-user list with large photos means a few milliseconds saved on filter tuning cannot offset transferring tens of MiBs unnecessarily.

## 4. Specifying attributes with `LdapQueryBuilder`

The cleanest code requests the exact fields the screen uses:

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

record UserListItem(String uid, String displayName, String email) {}

class UserDirectory {
    private final LdapTemplate ldapTemplate;

    UserDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<UserListItem> findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn", "mail")
            .countLimit(2)
            .timeLimit(2000)
            .where("uid").is(uid);

        return ldapTemplate.search(
            query,
            (AttributesMapper<UserListItem>) attrs -> new UserListItem(
                firstString(attrs, "uid"),
                firstString(attrs, "cn"),
                firstString(attrs, "mail")
            )
        );
    }

    private static String firstString(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        return attr == null || attr.size() == 0
            ? null
            : String.valueOf(attr.get());
    }
}
```

This snippet illustrates Spring LDAP with Java 17+:

- `base("ou=people")` is a relative DN **if** `LdapContextSource` sets the shared base `dc=example,dc=org`. If the context has no shared base, pass an appropriate full base DN.
- `SUBTREE` allows finding people across nested OUs. Choosing the right scope and filter also matters, though they solve a different problem than projection.
- `attributes("uid", "cn", "mail")` asks the server to send only the three attributes needed for `UserListItem`.
- `firstString` checks for missing attributes. In LDAP, a field may not exist, may not be readable, or may not have been requested; mapping should never assume `attrs.get(...).get()` always succeeds.
- `countLimit(2)` is only illustrative for detecting multiple matches when a single uid is expected. Explicitly handle 0/1/multiple results and server limit errors, especially in authentication or authorization flows.
- `timeLimit(2000)` is the search time limit in the query API; connection setup/read timeouts are configured separately. Choose values based on real SLOs.

**Core issue:** projection happens in the **LDAP request**, before the server returns data. If you write `ldapTemplate.search(query, mapper)` while omitting `.attributes(...)` and only keeping a few fields in the mapper, wire optimization may not have occurred.

### Mapping an incomplete attribute set

In real directories, `mail` may be absent, `cn` may be multi-valued, and an attribute may be hidden by ACLs. The mapper must reflect the **data contract**:

- Required fields: if missing, return a meaningful error or reject the entry per defined business rules.
- Optional fields: allow `null`/`Optional` in the domain layer, avoiding coercing them indiscriminately to empty strings.
- Multi-valued fields: use `NamingEnumeration<?>` to collect all values rather than calling `get()` once and treating it as complete.
- Binary fields: handle `byte[]` according to actual data type; do not convert to `String.valueOf` and treat as image/certificate content.

Example reading a multi-valued attribute:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

static List<String> values(Attributes attrs, String name)
        throws NamingException {
    Attribute attribute = attrs.get(name);
    if (attribute == null) {
        return List.of();
    }

    List<String> result = new ArrayList<>();
    NamingEnumeration<?> all = attribute.getAll();
    try {
        while (all.hasMore()) {
            result.add(String.valueOf(all.next()));
        }
    } finally {
        all.close();
    }
    return result;
}
```

If a field was not requested, code should not try to access it and silently treat `null` as an actual value. That is **"not fetched"**, which is different from **"has no value"**. Recording the projection used in DTOs or organizing separate DTOs per use case prevents misinterpretation.

## 5. `SearchControls`: lower-level API, same mechanism

When a project uses the `LdapTemplate.search` overload with JNDI `SearchControls`, returning attributes can be specified directly:

```java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

class SimpleDirectoryLookup {
    private final LdapTemplate ldapTemplate;

    SimpleDirectoryLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<String> listNames() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"cn"});
        controls.setCountLimit(100);
        controls.setTimeLimit(2000);

        return ldapTemplate.search(
            "ou=people",
            "(objectClass=inetOrgPerson)",
            controls,
            (AttributesMapper<String>) attrs ->
                attrs.get("cn") == null
                    ? null
                    : String.valueOf(attrs.get("cn").get())
        );
    }
}
```

This is the exact same idea as `LdapQueryBuilder.attributes("cn")`. Pick one consistent API style matching the codebase and query requirements. **Do not expose the code above as an open endpoint** allowing anyone to load 100 arbitrary people if business logic only needs to look up one uid: filters still require selectivity, escaping, and permission checks.

With `SearchControls`, `setReturningAttributes(null)` means letting the provider fetch default user attributes, while a specific array of names specifies what to return. If the goal is purely existence checking, you can request attribute `1.1` according to the provider and API in use, instead of passing an empty array and assuming the server returns nothing.

### Checking whether an entry exists without fetching attributes

Given a known DN or a search with a selective filter, the LDAP protocol supports `1.1`:

```text
Base DN: uid=alice,ou=people,dc=example,dc=org
Scope:   OBJECT
Filter:  (objectClass=*)
Attrs:   1.1
```

The search can return the entry identified by DN without carrying attribute values. However:

- An entry may not appear due to ACL/visibility or filter, even if it physically exists.
- `1.1` does not mean "no network usage": searching and permission checks still occur.
- Do not build authorization APIs solely on whether a search can see a DN; rely on corresponding policies and permitted operations.

## 6. Designing projections per use case

An LDAP service typically serves multiple flows. Do not use the same "fetch everything" query across all flows.

| Use case | Attributes to consider | Things to omit if unused |
| --- | --- | --- |
| User autocomplete | `uid`, `cn` | Photos, certificates, long descriptions, groups |
| Directory staff list screen | `uid`, `cn`, `mail`, possibly `telephoneNumber` | Binary data, operational metadata |
| User details | Fields actually displayed; photo loaded separately on view | Unrendered internal attributes |
| Existence check by uid | Potentially no attributes (`1.1`) or just identifier per design | Entire profile |
| Finding groups by `member` | `cn`, group identifier, or needed role attribute | Full member list if only group names are needed |
| Sync change detection | Identifying attributes and supporting metadata (e.g., `modifyTimestamp` when available and readable) | Photos/large data if not yet needed for sync |

This list is only suggestive: schemas, permissions, and uniqueness differ across **OpenLDAP, Active Directory**, or custom directories. For instance, `memberOf` can be a computed backlink attribute on some servers; requesting it can carry different costs than `cn`. Do not treat `memberOf` as a universal replacement for every server's group model.

### Separating "list view" from "detail view"

```mermaid
flowchart TD
    A["User list"] --> B["Query: uid, cn, mail"]
    B --> C["UserListItem"]
    C --> D{"User opens details?"}
    D -->|Yes| E["Lookup by DN/uid, only fields to display"]
    E --> F{"Photo needed?"}
    F -->|Yes| G["Controlled fetch of jpegPhoto"]
    F -->|No| H["Do not load photo"]
    D -->|No| I["Done"]
```

**Pros:** the list flow stays lightweight and p95 remains steadier as result count grows; large payloads are transferred only when explicitly requested. **Trade-off:** opening details may trigger an extra LDAP read, so total experience must be measured. If most users always open details immediately after viewing the list, compare both designs under realistic workloads instead of splitting queries mechanically.

### An API should return an appropriate DTO

Illustrative structure at the Java layer:

```java
record UserListItem(String uid, String name, String email) {}

record UserDetail(
    String uid,
    String name,
    String email,
    String phone,
    String description
) {}

// Photos are not in ListItem/Detail if the UI loads photos separately.
record UserPhoto(String uid, byte[] imageBytes, String contentType) {}
```

Defining dedicated DTOs makes it clear to code readers which API needs which attributes. If a single DTO has 40 optional fields shared across every endpoint, the temptation to "fetch everything just in case" increases.

## 7. Binary and multi-valued attributes: where to optimize?

Attributes to evaluate based on actual schema:

| Category | Common examples | Risk |
| --- | --- | --- |
| Photos | `jpegPhoto`, `thumbnailPhoto` (server-dependent) | Large size per user; many byte arrays |
| Certificates | `userCertificate;binary` or equivalent binary attribute | Sensitive data and many bytes |
| Groups/relations | `member`, `uniqueMember`, `memberOf` (schema-dependent) | Hundreds/thousands of DN values |
| Metadata | `modifyTimestamp`, `entryUUID`, or vendor fields | May be operational attributes, requiring explicit request and ACLs |
| Description / notes | `description` or custom attribute | Long text, may contain info unsuitable for API exposure |

For photos:

1. Fetch only when the client requests to view the photo or the screen genuinely needs it.
2. Cap payload sizes at the API layer and do not automatically cache sensitive data in-process without a policy.
3. Never place photos/certificates into logs, metric labels, or error messages.
4. Check return types: in JNDI, proper binary attributes are typically `byte[]`; some custom binary attributes require configuring `java.naming.ldap.attributes.binary`. Do not assume every value is a string.
5. Use TLS with valid certificates when transporting LDAP data; payload size optimization does not replace transport security.

For `member` and `memberOf`, you do not always need to download the entire list to verify **one** membership. Depending on schema and ACLs, an equality filter like `(&(objectClass=groupOfNames)(member=<user-DN>))` under `ou=groups` can be more suitable than querying every group and reading all `member` values to filter in Java. Always escape DN values placed into filters and verify server index support.

**Note:** `member` can sometimes hold thousands of values and servers limit how very large attributes are returned; some directories have ranged retrieval or specific paging mechanisms. Never assume a single `attrs.get("member")` always contains every member if the server has enforced a limit.

## 8. Do `LdapClient` and ODM automatically trim attributes?

Spring LDAP provides `LdapTemplate`, the fluent `LdapClient` API in supported versions, and ODM using annotations to map entries into objects. **These are different invocation and mapping styles; how much data crosses the wire still depends on the query sent to the LDAP server.**

With `LdapClient`, specify projection/returning attributes in the search API of the version in use; do not assume a mapper that only reads `cn` causes the client to automatically request only `cn`.

With ODM, consider a Java class declaring only `uid`, `cn`, `mail`:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=people", objectClasses = {"inetOrgPerson"})
class DirectoryUser {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "mail")
    private String email;
}
```

Annotations describe **how to map** an entry. They are **not proof** that ODM has restricted `SearchRequest.attributes` to only those three fields. Check the query API/Spring LDAP version and trace or inspect the actual search configuration when optimizing projection; ODM operations may require additional attributes for mapping (such as `objectClass` or identifiers).

**Risk of partial entities:** if an ODM object is loaded with a restricted set of attributes and then used to update/overwrite an entry, never infer that unloaded attributes are empty and overwrite them. Separate read models (DTOs) from write-operation models, or explicitly track which attributes were loaded. LDAP updates should modify only designated attributes via appropriate update APIs, with permission checks and error handling.

## 9. Impact on server, network, and memory

Returned data volume can be approximated as:

```text
Payload ≈ Sum per entry(
    attribute names + value counts + length of each value
)

Total application latency ≈
    context/pool wait + bind if triggered + server search/ACL
  + LDAP result transfer + JNDI decode + mapping + application processing
```

This is a **qualitative model**, not an absolute performance formula; components can overlap and costs vary by provider/JVM/server.

Reducing attributes helps most when:

- Many entries are returned per search.
- At least one field is very large or multi-valued.
- The network link has constrained latency/bandwidth and high concurrency.
- The application suffers GC pressure from allocating many result arrays.
- Most screens/APIs only use a small subset of fields.

Reducing attributes may **make no noticeable difference** when:

- The search already returns a single entry with a few small attributes.
- The true bottleneck is an unindexed filter, ACL evaluation, server CPU, or pool queue.
- The application immediately fires multiple follow-up searches to fetch the omitted attributes, increasing round trips.
- The LDAP server still spends most of its time evaluating a very broad filter, even though the returned payload is small.

Therefore, measure **returned entry count, payload bytes, server-side search time, and client-side p95/p99** in parallel. Optimizing only the response cannot cure a poorly selective filter.

### Example impact projection (illustrative numbers)

| Metric | Before: all user attributes | After: only `uid,cn,mail` |
| --- | ---: | ---: |
| Entries returned | 100 | 100 |
| Attribute data (hypothetical) | 15 MiB | 25 KiB |
| Server search time (hypothetical) | 12 ms | 10 ms |
| End-to-end p95 latency (hypothetical) | 320 ms | 48 ms |
| Data needed by application | 3 fields/user | 3 fields/user |

Figures only illustrate a high-byte-return scenario; **they are not Spring LDAP benchmark results**. Server search time changing much less than payload can happen when filter and entry count stay unchanged, but must be confirmed with real metrics.

## 10. Benchmarking projection properly

### 10.1. Formulate a measurable hypothesis

For example: "For the endpoint listing 100 people, fetching only `uid, cn, mail` instead of all user attributes will lower response bytes and p95 while keeping the matched entry set and values of those three fields identical."

Define two query variants:

```text
A: base=ou=people, scope=SUBTREE, filter=<same>,
   attrs=<default all user attributes>

B: base=ou=people, scope=SUBTREE, filter=<same>,
   attrs=uid,cn,mail
```

Keep **base, scope, filter, page size, server conditions, concurrent request count, and result construction** identical. If you also change the filter between runs, you are no longer isolating the impact of projection.

### 10.2. Metrics to collect

| Metric | What it concludes | Caveats |
| --- | --- | --- |
| p50, p95, p99 client latency | Impact on users | Includes context acquisition, network, and mapper |
| Requests/s and error rate | Is system stability preserved under load? | Watch timeouts, retries, size limits |
| Bytes received from LDAP at client/network | Direct impact on payload | Measure at the actual connection/session; do not treat JSON response as LDAP bytes |
| Entry count and value count received | Ensures no missing data | Results must match across required fields |
| Heap allocation and GC | Impact of large/binary fields | Use profiler/JFR in an appropriate environment |
| Pool wait/bind/TLS | Rules out noise outside projection | Long pool waits can mask any improvement |
| Server search time and index metrics | Is search the bottleneck? | Available metrics vary by directory product |

Do not log full DNs, sensitive attributes, photos, certificates, or filters containing personal data just to measure. Use low-cardinality metric labels such as `operation=userList` and `projection=compact/full`. When measuring bytes, distinguish **bytes on the LDAP connection** from **estimated sum of attribute value lengths**.

### 10.3. Test procedure

1. Create representative test data: multiple OUs, entries with/without `mail`, entries with photos, multi-valued attributes, and production-like ACLs.
2. Warm up the JVM, TLS/pool, and directory caches; measure cold-start separately if needed.
3. Send the same query set across both A/B variants under increasing concurrency.
4. Verify both return **the same entries** and identical required fields; A carries extra fields, which must not alter business behavior.
5. Record latency percentiles, bytes, errors, allocation/GC, and server search time.
6. Test zero-result queries, single-entry queries, and hundred-entry queries.
7. Check the effect when opening detail screens (additional query); ensure list optimization does not slow down the user journey by adding excessive round trips.

**Testing note:** if `attributes` omits `uid` while the DTO and cache logic need `uid`, a result with correct name/email can still fail downstream. Validate the data contract end-to-end from LDAP to API, not just the search call duration alone.

## 11. Practice: from heavy list to lean DTO

Suppose an internal system uses Spring LDAP with `LdapContextSource.setBase("dc=example,dc=org")`. The staff list screen needs `uid`, `cn`, `mail`, displaying 100 people under `ou=people`. The initial version is written as:

```java
LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .countLimit(100)
    .where("objectClass").is("inetOrgPerson");

// Mapper only reads cn/mail, but query has not restricted returning attributes.
```

**Practice tasks:**

1. Add the exact returning list: `uid`, `cn`, `mail`.
2. Explain why changing the mapper to read fewer fields is not enough.
3. Describe how to handle a user without an email.
4. Design a detail query executed only when the user selects an entry; `jpegPhoto` is fetched on demand.
5. Design a before/after measurement: define workload, metrics, and how to verify returned content remains unchanged.
6. State when to use `1.1` and why `*` does not mean all operational attributes.
7. State the risk of loading an ODM entity with only a few fields and using it as input to overwrite the entire entry.

**One solution for task 1:**

```java
LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn", "mail")
    .countLimit(100)
    .timeLimit(2000)
    .where("objectClass").is("inetOrgPerson");
```

Task 2: the mapper only uses a few fields **after results have arrived in the application**, whereas projection specifies fields inside the search request itself. Task 3: email may be `null`/unreadable; the UI must display a valid missing-data state. Task 4: fetch individually by DN or verified identifier and retrieve only detail fields, avoiding loading photos for all 100 people upfront. Task 5: keep filter/scope/count/entries constant and measure bytes/p95/GC; the three field values must match in both versions. Task 6: `1.1` requests returning no attributes; `*` requests only user attributes. Task 7: unfetched fields are not proof that they are empty, so never overwrite or delete them due to partial mapping.

## 12. Application and operations checklist

- [ ] Each endpoint has a returning attributes list matching its DTO/use case.
- [ ] Filter, base/scope, returning attributes, and count/time limits are clearly separated.
- [ ] Empty `SearchRequest.attributes` is not assumed to mean "return no data".
- [ ] Differences among `*`, `+`, `1.1`, and explicit attribute lists are understood.
- [ ] Large/binary and multi-valued attributes are loaded on demand with size controls.
- [ ] Mappers handle absent fields, permission errors, and multi-valued attributes properly.
- [ ] Partially read ODM entities are never used to clear/overwrite unloaded fields.
- [ ] DTO mapping and projection are updated together when product requirements change.
- [ ] TLS, ACLs, and authorization are maintained; projection is not treated as a security mechanism.
- [ ] Measured p95/p99, bytes, entry count, server time, allocation, and verified before/after correctness.
- [ ] Splitting photos/details into separate queries is validated against real usage flows.
- [ ] Handling for timeouts, size limits, connection errors, permissions, and missing data is not masked by optimizations.

## References

- [RFC 4511 – Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): `attributes` field in `SearchRequest`, `*` and `1.1` options.
- [RFC 3673 – LDAPv3: All Operational Attributes](https://www.rfc-editor.org/rfc/rfc3673): `+` notation to request operational attributes.
- [RFC 4512 – Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): schema, user attributes, and operational attributes.
- [Spring LDAP – Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `LdapQueryBuilder`, `attributes`, scope, and query limits.
- [Spring LDAP – Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `LdapClient`, ODM, and connection configuration.
- [Oracle JNDI LDAP Tutorial – Search](https://docs.oracle.com/javase/jndi/tutorial/ldap/search/search.html): `SearchControls`, search scope, and returning attributes list.
