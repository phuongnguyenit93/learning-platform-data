# Selecting Attributes to Read to Reduce Returned Data

## Lesson Objectives

In an LDAP directory service, each **entry** can hold many **attributes**: identifiers, display names, emails, phone numbers, group memberships, and sometimes binary data such as profile photos. When a Spring application only needs to display a list of names and emails, requesting every attribute on every entry usually creates unnecessary data overhead.

This lesson belongs to the **Attributes and Schema** chapter of the **SPRING_LDAP** module. You will learn how to explicitly select the **set of attributes to return** when searching or reading entries, and apply it in `LdapTemplate`, `LdapClient`, or LDAP ODM according to your project's library version.

After this lesson, you will be able to:

1. Distinguish **attributes used in filters** from **attributes requested to be returned**.
2. Understand the meaning of explicit attribute lists, `*`, `+`, and `1.1` in LDAP searches.
3. Reduce received data using `ldapsearch`, `LdapQueryBuilder.attributes(...)`, or `SearchControls.setReturningAttributes(...)`.
4. Map results safely when attributes are missing, unreadable, or multi-valued.
5. Combine attribute selection with base DN, scope, result limits, TLS, access control, and performance testing.

## 1. The Problem: A Directory Page Only Needs Two Fields

Suppose an internal application has an employee directory page where each row displays **full name** and **email**. The LDAP server stores an entry like this:

```ldif
dn: uid=lan,ou=People,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
givenName: Lan
mail: lan@example.org
telephoneNumber: +84 28 5555 0101
description: Engineering team
```

In a real directory, the entry might carry many more attributes such as `title`, `manager`, `memberOf` (if supported by schema/server), or `jpegPhoto`. Some attributes hold multiple values; some binary values can be dramatically larger than a name and email.

If the screen only needs `cn` and `mail`, we want **the server to return only those two attributes**:

```text
dn: uid=lan,ou=People,dc=example,dc=org
cn: Lan Nguyen
mail: lan@example.org
```

Here, `dn` is the entry's name in the LDAP result; it is **not an ordinary attribute selected via the attribute list**. The search operation still identifies the entry, while only the two attributes `cn` and `mail` are requested as returned data.

Comparison:

| Request Type | Returned Content | When Appropriate |
| --- | --- | --- |
| No attribute list specified | Typically all **user attributes** permitted by protocol default | Inspecting entry structure or intentional admin tools |
| Requesting only `cn`, `mail` | Only these two attributes, if present and readable | Employee directory listing |
| Requesting only `uid` | Only `uid`, if readable | Identifier checks or reading account IDs |
| Requesting no attributes | Only entry identification/match metadata needed | Checking which entries match without attribute data |

**Rule of thumb:** If a screen or business operation only needs a few fields, explicitly specify those fields in the search request. This is **attribute projection**: selecting only the data columns needed at the LDAP protocol level, analogous to selecting only required columns in a database query.

## 2. Distinguishing Three Parts of an LDAP Search

A query does not consist solely of a filter. It typically specifies:

1. **Base DN**: starting branch, such as `ou=People,dc=example,dc=org`.
2. **Scope and filter**: which entries to match; for example, searching all subtrees and requiring `(objectClass=inetOrgPerson)`.
3. **List of attributes to return**: which fields to fetch from each matching entry, such as `cn` and `mail`.

```mermaid
flowchart LR
    A["Base DN + scope"] --> B["Select entries in branch"]
    C["LDAP filter"] --> D["Filter matching entries"]
    B --> D
    D --> E["Project attributes: cn, mail"]
    E --> F["Leaner results to application"]
```

The following two queries can match **the same set of entries**, while differing in the amount of returned data:

```text
Base DN : ou=People,dc=example,dc=org
Scope   : SUBTREE
Filter  : (&(objectClass=inetOrgPerson)(uid=lan))
Attrs A : *                 # permitted user attributes to return
Attrs B : cn, mail          # only the two requested attributes
```

The `#` symbols in the block above are explanatory comments, not LDAP filter string syntax.

A common misconception: **attributes used in the filter do not have to appear in the returned attribute set**. For instance, filter `(uid=lan)` can match the entry while the response returns only `cn` and `mail`; `uid` does not automatically appear in the result just because it was referenced in the filter. If the application also needs `uid`, **request `uid` explicitly**.

Conversely, adding `mail` to the return list does not make the LDAP server filter by email. Filter conditions must still be declared in the filter.

## 3. Attribute Selection Syntax in LDAP

In the LDAP protocol (RFC 4511), the `attributes` component of a `SearchRequest` lets you specify which attributes to return. Several special cases exist:

| Requested List | Main Meaning |
| --- | --- |
| `cn mail` | Requests only the two attribute types `cn` and `mail` |
| `uid cn mail` | Requests three attribute types, sufficient for a directory DTO |
| `*` | Requests all **user attributes** |
| `+` | Requests all **operational attributes** when the server supports this selection |
| `* +` | Requests both user and operational attributes |
| `1.1` | Special directive: **return no attributes** when used alone |
| Empty/unspecified list at protocol level | By default, equivalent to requesting all user attributes |

**User attributes** are ordinary data attributes, such as `cn`, `sn`, `mail`, and `telephoneNumber`. **Operational attributes** support directory operations, such as creation/modification timestamps or modifier identity, depending on the schema and directory server.

Key differences to remember:

- `*` does not mean "every attribute that could possibly exist on the server"; operational attributes are normally excluded from the default set.
- `+` is the operational-attribute selection syntax described in RFC 3673; support and the returned set depend on the server and permissions.
- `1.1` must be used **alone** when your goal is requesting no attributes. Do not mix it with `cn`, `mail` and expect consistent behavior.
- The DN may still appear in entry metadata in search results even when no attributes are requested. Do not assume a universal attribute named `dn` exists as a substitute for the LDAP entry name.

### Attributes Can Be Multi-Valued

An attribute like `mail` in a given system can be declared multi-valued depending on schema; `member` on a group typically contains many DNs. When requesting an attribute name, **the server returns the readable set of values for that attribute**, not just the first value by default.

Selecting fewer attribute types reduces the **number of data fields** returned, though it does not guarantee a small response if a single type holds many values. For example, requesting only `member` on a group with thousands of members can still yield a large response. Some servers (notably Active Directory environments) use range retrieval mechanisms for multi-valued attributes; that is a product-specific behavior to investigate separately and is not synonymous with paged search results.

### Schema and Access Control Determine the Final Result Set

Requesting `cn`, `mail` is only a **request** to the server:

- If an entry has no `mail`, the result may omit `mail`.
- If the current account lacks permission to read `mail`, the server may omit it or apply a policy-based denial.
- If an attribute is disallowed by schema or unknown to the server, behavior depends on server specifications and configuration.
- Some attributes are sensitive; naming them in a request never bypasses access controls.

Applications must therefore handle **absent attributes** and never treat an omitted attribute as proof that it definitely does not exist in the directory.

## 4. Practicing with `ldapsearch`

Assume a test server has valid TLS at `ldap.example.org:636`, and the service account has lookup permissions:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" \
  -W \
  -b "ou=People,dc=example,dc=org" \
  -s sub \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  cn mail
```

In this command, the last two arguments **`cn mail`** are the requested attribute list. If the account has permission to read both values, output may resemble:

```ldif
dn: uid=lan,ou=People,dc=example,dc=org
cn: Lan Nguyen
mail: lan@example.org
```

Change the trailing list to `*` to observe user attributes; change it to `1.1` to receive only the names of matching entries. For example:

```bash
# Request only name and email
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "ou=People,dc=example,dc=org" \
  "(uid=lan)" cn mail

# Request all user attributes
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "ou=People,dc=example,dc=org" \
  "(uid=lan)" "*"

# Request no attributes, only check matching entries
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "ou=People,dc=example,dc=org" \
  "(uid=lan)" "1.1"
```

These commands are practice examples and require a matching server and certificates to run. `-W` prompts for the password interactively; avoid placing passwords directly on the command line or storing them in shell history.

**Short exercise:** Run the three different selections against the same entry and compare the attribute count, output line count, and response size. Ensure you use the **same filter, base, scope, and read permissions** for a fair comparison. The text size of `ldapsearch` output is only an approximate indicator of application payload, since LDIF formatting and encoding differ from raw LDAP wire payload size.

## 5. Selecting Attributes with Spring LDAP

In a Spring application, **`ContextSource`** provides LDAP connection contexts, while **`LdapTemplate`** executes searches/lookups and maps results. `LdapClient` provides a fluent API in supported versions; **ODM** maps entries to objects when appropriate. Regardless of API, the goal remains sending **an explicit attribute list** down to the server.

Illustrative Spring Boot configuration example:

```properties
spring.ldap.urls=ldaps://ldap.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=cn=svc-reader,ou=Services,dc=example,dc=org
spring.ldap.password=${LDAP_BIND_PASSWORD}
```

Ensure the libraries, TLS truststore, and service account permissions are properly configured in your test environment. These properties do **not automatically configure** timeouts, pooling, or certificate verification for every environment.

### 5.1. Selecting Attributes with `LdapQueryBuilder`

With Spring LDAP, `org.springframework.ldap.query.LdapQueryBuilder` constructs structured queries. The `attributes(...)` method specifies the data to return:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

record UserPreview(String uid, String displayName, String email) {}

class DirectorySearchService {
    private final LdapTemplate ldapTemplate;

    DirectorySearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<UserPreview> findUsers(String requestedUid) {
        LdapQuery q = query()
                .base("ou=People")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(requestedUid);

        return ldapTemplate.search(q, (Attributes attrs) ->
                new UserPreview(
                        firstString(attrs, "uid"),
                        firstString(attrs, "cn"),
                        firstString(attrs, "mail")
                )
        );
    }

    private static String firstString(Attributes attrs, String id)
            throws NamingException {
        Attribute attribute = attrs.get(id);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        Object value = attribute.get();
        return value instanceof String ? (String) value : null;
    }
}
```

Notable points:

- `base("ou=People")` here is **relative** to `spring.ldap.base=dc=example,dc=org`; do not repeat the base DN.
- The filter uses `objectClass` and `uid`, while the return list is `uid`, `cn`, `mail`. If the UI displays only name and email yet still needs `uid` to build profile links, requesting `uid` makes sense.
- Use the **query builder** for `requestedUid` to avoid concatenating raw user input into filter syntax.
- `firstString` returns `null` when an attribute is missing or not a string. The UI/API must define how missing fields are handled; never assume the server always returns every requested attribute.
- `firstString` retrieves only the first value. When requesting a multi-valued attribute such as `member`, process all values rather than silently discarding the rest with this helper.

This code uses Java `record` (Java 16+; Spring Boot 3 applications typically use Java 17+). Older Java projects can replace `record` with an equivalent POJO.

### 5.2. Selecting Attributes with JNDI `SearchControls`

When explicit `SearchControls`-level configuration is needed, Spring LDAP provides `LdapTemplate.search` overloads accepting this object:

```java
import javax.naming.directory.SearchControls;
import javax.naming.directory.Attributes;
import java.util.List;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn", "mail"});
controls.setCountLimit(100);
controls.setTimeLimit(3000); // milliseconds

List<String> names = ldapTemplate.search(
        "ou=People",
        "(objectClass=inetOrgPerson)",
        controls,
        (Attributes attrs) -> firstString(attrs, "cn")
);
```

This example uses a **fixed** filter to keep focus on attribute projection. For user input, use query builders or context-appropriate escaping as in Section 5.1.

In `SearchControls`:

| Setting | Meaning |
| --- | --- |
| `setReturningAttributes(new String[] {"uid", "cn", "mail"})` | Requests only the listed attributes |
| `setReturningAttributes(null)` | Per JNDI defaults, requests all user attributes |
| `setReturningAttributes(new String[0])` | Requests **no attributes** |
| `setCountLimit(100)` | Limits the number of returned entries, not byte size |
| `setTimeLimit(3000)` | Search time limit in `SearchControls` in milliseconds |

**Distinguish search limits from network timeouts:** `setTimeLimit` does not fully replace LDAP client connect/read timeout settings. If the server is unreachable or a connection hangs, the application also needs connection-level and operational timeouts.

### 5.3. Do `LdapClient` and ODM Have a Different Goal?

**No, the goal is the same.** With `LdapClient`, look up the attribute-returning option in the query API matching your Spring LDAP version. With **LDAP ODM**, inspect which queries the mapper generates and which fields it loads: a Java model with ten fields does not mean every screen needs all ten.

On a directory list page showing only a few fields, mapping directly from `Attributes` to a **lean DTO/record** often makes it easier to control the returned dataset. ODM fits cases where you manage entries as domain objects with clear schema mappings, but you should never look solely at how many fields you read after mapping to conclude the server sent less data.

**Do not confuse these two approaches:**

```text
Unoptimized transfer:
LDAP server -> receives all attributes -> Java picks only cn, mail

Optimized transfer:
LDAP server -> requests only cn, mail -> Java receives and uses cn, mail
```

Only the second approach actually asks the server to reduce attribute types in the payload. Creating a DTO after receiving the entire entry only trims data in downstream processing.

## 6. Choosing Attributes per Screen and Task

A good attribute list depends on **business needs**, not a single fixed set for every LDAP search:

| Scenario | Attributes to Consider Requesting | Avoid Requesting When Unneeded |
| --- | --- | --- |
| Summary directory | `uid`, `cn`, `mail` | `jpegPhoto`, `description`, administrative attributes |
| Profile details | `cn`, `givenName`, `sn`, `mail`, `telephoneNumber` | Fields off-screen or outside permissions |
| Checking if a username entry exists | `1.1` (match status only) or one minimal field | Full profile |
| Syncing names and emails | Stable schema-appropriate ID, `cn`, `mail` | Photos, attributes unrelated to sync |
| Listing group members | `member` or actual schema-supported group attribute | Full profile data of every member |
| Audit inspection tool | Specific readable operational attributes | All `+` if only a few attributes are needed |

Some directory servers or group models do not use `member`, `memberOf`, or identical attribute names; check the **server schema and deployment rules** before coding. Likewise, do not assume every system stores `uid` or `mail` on user entries.

### List View and Detail View Pattern

Suppose there are 500 employees:

1. The list page requests `uid`, `cn`, and `mail` for entries under `ou=People`.
2. When a user opens a specific employee profile, the application requests `telephoneNumber`, `title`, or `jpegPhoto` if readable.
3. When displaying groups, the application queries the group branch according to the system's schema.

This pattern typically reduces payload when users only browse the list, at the **trade-off of extra queries** when opening detail views. Measure actual usage rather than assuming loading fewer attributes is always an absolute win.

### Avoiding Unnecessary N+1 Queries

If a page needs `cn` and `mail` for 100 people, fetching a list of `uid`s first and then running 100 separate `lookup` calls for `mail` can cause excessive network round trips.

If the data can be returned in a single search, request `uid`, `cn`, and `mail` **directly in the list query**. Reducing payload per response does not mean every field should be fetched in a separate request.

## 7. Measuring Benefits and Optimization Limits

Appropriate attribute selection can reduce:

- **Network payload:** fewer unused attributes and values.
- **Decoding and mapping cost:** less data for the library and application to process.
- **Transient memory:** fewer attributes retained in result objects.
- **Risk of leaking extra data into logs or API layers:** unrequested data is absent from the response and cannot be exposed accidentally.

However, never promise a fixed speedup. An LDAP server may still need to read or evaluate multiple attributes to execute the **filter**, ACLs, indexes, and internal processing, even when returning only two attributes. Latency is also influenced by base/scope, matching entry count, TLS, network path, pooling, server load, and access policies.

### Before-and-After Measurement Procedure

1. Pick a representative set of entries in a test environment.
2. Hold **base DN, scope, filter, server, bind identity**, and connection conditions constant.
3. Run Variant A requesting `*`; run Variant B requesting only `uid`, `cn`, and `mail`.
4. Count entries, attributes/values received, and measure latency and bytes transferred using appropriate tools.
5. Repeat enough times to separate cache effects, connection setup overhead, and system variance.
6. Verify returned data still fulfills functional needs; claim an improvement only when overall cost and business behavior make sense.

A results table template you can use:

| Metric | Request `*` | Request `uid cn mail` |
| --- | --- | --- |
| Matching entry count | Record from experiment | Must match under identical filter and permissions |
| Attribute types received | Measure | Measure |
| Total values/bytes received by app | Measure | Measure |
| Median latency | Measure | Measure |
| Tail latency (e.g., p95) | Measure | Measure |
| Display functionality complete | Verify | Verify |

Never fabricate numbers as real measurements. With TLS, bytes on the wire include encryption and framing overhead; comparing debug text size directly to wire bytes can mislead.

### Combining with Other Measures

- **Narrow base DN and precise scope** reduce the number of entries the server scans.
- **Appropriate filters and indexes** improve search efficiency (server-dependent).
- **Count limits, time limits, and paged results** bound entry counts and duration per server/client support.
- **Attribute projection** bounds the data fields returned per entry.
- **TLS and least privilege** protect transport and sensitive data.
- **Context/connection pooling** can reduce connection setup cost if configured properly, though TLS interactions and bind identity must be verified.

These mechanisms address **different dimensions of the problem** and do not replace one another. Selecting fewer attributes does not cap entry counts; paging results does not shrink a massive multi-valued attribute; caching or pooling does not make an overly broad filter accurate.

## 8. Security Considerations When Selecting Attributes

Attribute projection also supports **data minimization**, though it is not a security boundary. If an account is unauthorized to read `userPassword` or other sensitive attributes, the **directory server's ACL policy** must enforce that restriction even if a client explicitly requests those attribute names.

Specifically:

1. Never use a full-privilege admin account for read-only directory lookups.
2. Request only attributes with a clear purpose; avoid pulling photos, personal phone numbers, or admin metadata unnecessarily.
3. Use **LDAPS or StartTLS with proper certificate verification** before transmitting credentials. Never disable server verification just to "make it work".
4. Never log entire `Attributes` objects, especially without strict control over which values may appear in responses.
5. Separate **LDAP authentication** (bind/credential verification) from **LDAP search**. Finding a `uid` does not prove a password is valid.
6. When diagnosing "missing attribute" bugs, inspect schema, ACLs, actual entry data, and the requested list; do not jump to blaming code or data.

If a screen displays `cn` and `mail`, the service should return a DTO with just that data, and the API layer should apply appropriate display/authorization rules. Filtering data on the client after transferring full profiles **does not eliminate the risk** of excess data flowing through multiple software layers.

## 9. Testing: Are You Requesting the Right Attributes?

Beyond verifying displayed values, verify **which attributes the server actually returns**. If tests only assert `UserPreview.displayName`, code could accidentally fetch the entire entry and discard extra fields afterward.

### Test Matrix

| Test Case | Expected Behavior |
| --- | --- |
| Query requests `cn`, `mail` | Returns permitted values for those two attributes; `sn`, `telephoneNumber` are absent |
| Filter uses `uid` without requesting `uid` | Entry still matches; `uid` is not automatically returned |
| Requests `uid`, `cn`, `mail` | DTO contains all needed data if entry holds values and account has permissions |
| Entry missing `mail` | Mapper handles missing/`null` safely without throwing `NullPointerException` |
| Account lacks read access to `mail` | Result or error reflects server policy; application handles safely |
| Requests `1.1` | Identifies matching entries without attribute data |
| Requests `*` and `+` | Distinguishes user vs. operational attributes per server support and ACLs |
| Multi-valued attribute `member` | Does not silently take only the first value if business logic needs all |
| Scope/base changed | Entry count varies by scope, not confused with attribute-list effects |
| Slow server, large results | Appropriate timeouts/limits and clear error handling |

### Example Testing a Mapper with Missing Fields

You can unit-test an attribute-mapping function without connecting to an LDAP server:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import javax.naming.NamingException;
import javax.naming.directory.BasicAttributes;
import org.junit.jupiter.api.Test;

class AttributeProjectionTest {
    @Test
    void acceptsAbsentMail() throws NamingException {
        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put("uid", "lan");
        attrs.put("cn", "Lan Nguyen");

        assertEquals("Lan Nguyen", firstString(attrs, "cn"));
        assertNull(firstString(attrs, "mail"));
    }

    private static String firstString(
            javax.naming.directory.Attributes attrs, String name)
            throws NamingException {
        var attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        Object value = attribute.get();
        return value instanceof String ? (String) value : null;
    }
}
```

This unit test checks mapping logic when `mail` is absent. To prove **the server returns only the requested attributes**, use an integration test or inspect requests/responses with appropriate tooling against a test directory. A mapper ignoring `telephoneNumber` does not prove `telephoneNumber` was never sent over the wire.

### Common Application Pitfalls

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Results still contain too many attributes | Returning attributes not set, or mapping pulls entire entry | Check query/projection and actual wire request |
| `attrs.get("uid")` returns `null` | Filter used `uid` but forgot to request `uid` | Add `uid` to `attributes(...)` |
| `mail` missing despite being requested | Entry lacks it, ACL denies read, or schema differs | Test with an appropriate account and check schema/ACLs |
| Lost DN reference | Requested only attributes while mapper needed the entry's DN | Use metadata/context mapper capable of reading DN |
| Group missing members | Read only first value of multi-valued attribute, or server range limit | Check all values and server range-retrieval mechanisms |
| Still slow despite few attributes | Broad filter/scope, many entries, network/server bottleneck | Measure each dimension: entry count, indexes, timeouts, payload |
| Requested `+` but no operational attributes appeared | Server unsupported or restricted permissions | Check server docs and request specific attributes |
| Used `1.1` and DTO lacks fields | Request explicitly asked for no attributes | Use `1.1` only when no fields are truly needed |

## 10. Capstone Exercise: Data-Efficient Directory API

**Context:** A Spring LDAP application uses base `dc=example,dc=org`. Users reside under `ou=People`. The directory page shows `uid`, `cn`, and `mail`. The detail page can additionally show `telephoneNumber`.

**Requirements:**

1. Build a search by `uid` using `LdapQueryBuilder`, with base `ou=People`, scope `SUBTREE`, and a filter derived from input.
2. Set the attribute list to `uid`, `cn`, `mail`; map to `UserPreview` or an equivalent DTO.
3. Add a detail-page query requesting `telephoneNumber` when needed.
4. Handle missing entries, missing `mail`, insufficient read rights, multi-valued fields, and connection errors.
5. Against a test server, compare responses when requesting `*` vs. requesting the three attributes; record entry counts and returned attribute counts.
6. Configure appropriate query limits; protect connections with TLS; avoid logging credentials or sensitive attributes.

**Completion criteria:**

- List page receives all display data without requesting photos or unused attributes.
- Search handles input safely with an appropriate search scope.
- Mapper does not fail on missing attributes; distinguishes empty results from LDAP errors.
- Test results reflect **actual requests and responses**, not just field counts on a DTO.
- Before/after measurements are recorded rather than claiming performance gains unmeasured.

### Quick Self-Check

**Question 1.** The filter `(uid=lan)` already uses `uid`. If you request only `cn mail`, must the server return `uid`?

**Answer:** No. Attributes in the filter are not automatically included in the return list.

**Question 2.** How do `*` and `+` differ?

**Answer:** `*` selects user attributes; `+` selects operational attributes when supported by the server and permitted by access controls.

**Question 3.** A search returns 5,000 entries, each with only `cn`. Can you conclude the response is always small?

**Answer:** No. The number of entries also drives total payload; you still need limits, narrow scope, and possibly paging.

**Question 4.** What is the purpose of `setReturningAttributes(new String[0])` in JNDI?

**Answer:** To request no attribute data in the results; this differs from `null`, which defaults to selecting user attributes.

**Question 5.** If an application does not display `telephoneNumber`, is removing that field from the DTO enough?

**Answer:** Not enough to reduce load on the LDAP server. You must remove `telephoneNumber` from the **requested attribute list** in `SearchRequest`.

## Summary

**Attribute selection is a query design decision, not merely a Java data-mapping choice.** When you know a UI or business workflow only needs `uid`, `cn`, and `mail`, request those exact attributes at the LDAP level.

In Spring LDAP, you can use `LdapQueryBuilder.attributes(...)` or `SearchControls.setReturningAttributes(...)` with `LdapTemplate`. With `LdapClient` and ODM, verify that your library version's API/mapping genuinely restricts which attributes the server returns.

This optimization must work alongside proper DN/base, schema, filters, scope, timeouts, result limits, least privilege, TLS, and testing. A small attribute list alone **cannot guarantee** accurate, secure, or low-latency queries if the rest is misconfigured.

### References

- **RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol**: `SearchRequest`, attribute selection, and search results.
- **RFC 4512 — LDAP: Directory Information Models**: attributes, schemas, and attribute types.
- **RFC 3673 — LDAP: All Operational Attributes**: the `+` symbol for operational attribute selection.
- **RFC 4515 — LDAP: String Representation of Search Filters**: filter syntax and escaping.
- **Spring LDAP Reference Documentation**: `LdapTemplate`, `LdapQueryBuilder`, `LdapClient`, ODM.
- **Java SE JNDI API**: `javax.naming.directory.SearchControls` and `Attributes`.
