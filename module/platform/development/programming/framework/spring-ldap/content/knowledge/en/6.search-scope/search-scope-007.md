# Selecting attributes returned in a search

An application using **Spring LDAP** often needs only a few fields to display a user list: `uid`, `cn`, and `mail`. However, if an LDAP search requests all attributes of every entry, the response might include a `jpegPhoto` image, unused detailed fields, or large payloads. **Selecting returned attributes** (attribute selection/projection) keeps results aligned with actual needs, reduces network traffic, and clarifies the data contract between LDAP and the application.

This lesson belongs to the **Search scope** chapter of the **SPRING_LDAP** module. It places attribute selection within the full context of an LDAP search: **base DN**, **scope**, **filter**, **requested attributes**, and access permissions. You will practice with `LdapTemplate`, `LdapQueryBuilder`, and JNDI `SearchControls`, and learn how to handle attributes that are not returned.

After this lesson, you will be able to:

- Distinguish attributes **used in a filter** from attributes **requested to be returned**.
- Select an explicit list of attributes or the special selections `*`, `+`, and `1.1`.
- Understand LDAP SearchRequest defaults and key differences to watch out for when using JNDI `SearchControls`.
- Write Spring LDAP queries that fetch only the needed fields and map `Attributes` safely.
- Diagnose why an attribute does not appear in results, including missing data, access permissions, or server differences.

## 1. What does an LDAP search consist of?

Consider a hypothetical directory:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=minh
│   └── uid=ha
└── ou=groups
    └── cn=developers
```

Suppose a user has attributes such as:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
telephoneNumber: +84 123 456 789
```

A search can be described by five components:

| Component | Example | Question answered |
| --- | --- | --- |
| **Base DN** | `ou=people,dc=example,dc=org` | Which branch to start from? |
| **Scope** | Subtree | Inspect the base entry, direct children, or whole subtree? |
| **Filter** | `(objectClass=inetOrgPerson)` | Which entries satisfy the condition? |
| **Requested attributes** | `uid`, `cn`, `mail` | For each matching entry, which attributes should be sent back? |
| **Controls/limits** | Result count, time limits | How to constrain the search operation? |

**Search scope** determines *which entries may be evaluated*. **Filter** determines *which entries match*. **Requested attributes** determine *which attribute data is requested in the returned entries*. These three concepts are independent.

For example, the same `uid=lan` entry matches the filter:

```text
Filter:             (objectClass=inetOrgPerson)
Requested attrs:    uid, cn
Returned entry:     DN + { uid: lan, cn: Lan Nguyen }
```

Even though the entry also has `sn`, `mail`, and `telephoneNumber`, the application only requests `uid` and `cn`. The server can return only those attributes that are requested and permitted to be viewed.

## 2. How does the returned attributes list work?

In the LDAP protocol, SearchRequest has an `attributes` field containing a list of requested **attribute descriptions**. This list can contain explicit names or special values. According to [RFC 4511, SearchRequest](https://www.rfc-editor.org/rfc/rfc4511), there are important usages:

| Requested list (protocol-level meaning) | Requested result |
| --- | --- |
| `["uid", "cn", "mail"]` | Only the attributes `uid`, `cn`, `mail`. |
| `[]` — empty list in LDAP SearchRequest | Default: **all user attributes**. |
| `["*"]` | All **user attributes**. |
| `["1.1"]` | **Return no attributes**. |
| `["uid", "cn", "+"]` | `uid` and `cn`, plus permitted operational attributes supported by the server. |
| `["*", "+"]` | User attributes and operational attributes per server capabilities and access permissions. |

A **user attribute** here means the category of attributes classified by the protocol as regular entry attributes, such as `uid`, `cn`, and `mail`. The word "user" does not mean attributes belonging only to user accounts; groups or organizational units also have their own user attributes.

**Operational attributes** are attributes serving directory operations, such as `createTimestamp`, `modifyTimestamp`, or `creatorsName` if supported and readable by the server. They are typically **not returned by default** alongside user attributes.

### Empty list, `*`, and `1.1` are not the same

At the **LDAP SearchRequest** level, specifying no attribute names (an empty list) means **request all user attributes**. The `*` symbol is an explicit way to request the same group of user attributes. Conversely, the string `1.1` (a special OID) expresses the intent to **fetch no attributes**.

For example, when an application only wants to check whether an entry exists or collect matching entry DNs, it can request no attributes:

```text
Base:             ou=people,dc=example,dc=org
Filter:           (uid=lan)
Requested attrs:  1.1
Result:           matching entry with DN, no data attribute set
```

This rule lives at the **LDAP protocol** level. When working through Java JNDI, you also need to check the contract of `SearchControls`: an empty attribute array in JNDI is used to request no attributes, which differs from an **empty list in SearchRequest** on the wire. The JNDI section below illustrates this clearly.

## 3. Attributes used in a filter do not have to be returned

This is the most common misconception.

Suppose the filter is:

```ldap
(&(objectClass=inetOrgPerson)(mail=*))
```

and the returned attribute list is only:

```text
uid, cn
```

The server can still evaluate the `objectClass` and `mail` conditions to select entries, while the application **does not ask to receive** those two attributes back. Filters and returned attribute lists serve two independent roles.

| Attribute | Used for filtering? | Requested to be returned? |
| --- | --- | --- |
| `objectClass` | Yes | No |
| `mail` | Yes (presence) | No |
| `uid` | No | Yes |
| `cn` | No | Yes |

Another example:

```text
Filter:      (uid=lan)
Attributes:  cn, mail
```

In this case, `uid` still decides which entry is selected, yet the result may contain only `cn` and `mail`. Therefore, mapper code should not try to read `uid` if it is not included in the projection.

**Access permissions still apply.** Not requesting an attribute to be returned does not mean the application is permitted to filter on that attribute on every server. Search/filter permissions and read/visibility permissions for attributes can be governed by separate ACLs.

## 4. Choosing the exact attributes needed

When the UI only needs a list of users, request only the fields actually displayed:

```text
uid, cn, mail
```

Compared to requesting all user attributes by default, this can reduce returned payload size, especially if entries store photos, certificates, or large multi-valued attributes.

| Screen/API requirement | Attributes to request |
| --- | --- |
| User list | `uid`, `cn`, `mail` |
| Group list | `cn`, plus required attributes per group schema |
| Profile detail page | `uid`, `cn`, `mail`, `telephoneNumber` if permitted |
| Check entry existence | No data attributes needed (use `1.1` or an appropriate API mechanism) |
| Display avatar photo | `jpegPhoto` when actually needed, consider fetching separately |
| View entry change metadata | Relevant operational attributes, if supported by server and allowed by ACL |

**Do not assume every entry shares the exact same schema.** If the filter is overly broad, returned entries might lack `uid` or `cn`. In Spring LDAP, handle `Attributes.get(name) == null` instead of casting directly without checking.

### Attribute selection is not an authorization mechanism

By omitting `telephoneNumber`, an endpoint avoids accidentally putting an entry's phone number into a DTO. However, this is only **payload reduction and response contract scoping**, not an ACL replacement: another client can still request that attribute if the bind account has permission.

Sensitive attributes must be protected through LDAP permissions, application policies, TLS, and API limits. The requested attributes list **does not grant or revoke permissions** on the directory.

## 5. `*` and `+`: user attributes and operational attributes

### `*`: regular attributes

A filter can select user entries, while `*` requests every user attribute the server determines is allowed to be returned:

```text
Requested attributes: *
```

This is helpful when exploring a directory in test environments or admin tools, though **not necessarily suitable** for multi-entry list APIs because payloads can grow large and vary with schema.

### `+`: operational attributes

[**RFC 3673**](https://www.rfc-editor.org/rfc/rfc3673) defines the `+` option to request operational attributes if supported by the server. For example:

```text
Requested attributes: +
```

Attributes may include `createTimestamp` and `modifyTimestamp`, though **there is no guarantee every server supports the same set** or always returns them. ACLs can also restrict access.

They can be combined:

```text
uid, cn, +
```

Then the application requests only the two named user attributes plus available operational attributes. Meanwhile:

```text
*, +
```

requests both categories, subject to server capabilities.

### Operational attributes can be requested by name

If you only care about `modifyTimestamp`, it is usually better to request **its specific name** instead of all of `+`:

```text
uid, modifyTimestamp
```

This makes intent clearer and saves bandwidth. The server may still omit an attribute that does not exist or is not permitted to be returned.

Some systems have specific attributes like `memberOf` (depending on server/overlay or Active Directory). Do not treat names or options available on one server as universal defaults across every LDAP implementation.

## 6. `1.1`: retrieving only the DN or checking matching entries

The special OID `1.1` means **fetch no attributes** when requested on its own:

```text
Requested attributes: 1.1
```

An LDAP SearchResultEntry still includes the **object name (DN)** and can carry an empty attribute list. The DN is a structural part of an LDAP result, **not** a user attribute named `dn` that must always be requested explicitly.

Useful scenarios:

- Checking which entries match a filter without needing detailed attribute data.
- Collecting entry names for further processing.
- Reducing payload size when you only care whether matches exist.

Do not mix `1.1` with attribute names if the goal is "fetch no attributes." Per protocol rules, `1.1` does not mean filtering out other attributes within the same list; to avoid ambiguity, use `1.1` alone when you want an empty attribute list.

**Important note in Spring LDAP:** `AttributesMapper` sees only the returned attributes, so it is **not suitable for reading the DN** if you try to read it from an attribute named `dn`. To work with entry names, choose an API/mapper that exposes entry context, such as `ContextMapper` with `DirContextOperations.getDn()`, and determine which application base the returned name is relative to.

## 7. Spring LDAP: projection via `LdapQueryBuilder.attributes(...)`

Suppose `ContextSource` is securely configured with base `dc=example,dc=org` and `LdapTemplate` is available in the service. To search users under `ou=people`, requesting only `uid`, `cn`, and `mail`:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class UserDirectoryService {
    private final LdapTemplate ldapTemplate;

    public UserDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<UserSummary> listPeople() {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .attributes("uid", "cn", "mail")
            .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(
            query,
            (AttributesMapper<UserSummary>) attrs ->
                new UserSummary(
                    firstText(attrs, "uid"),
                    firstText(attrs, "cn"),
                    firstText(attrs, "mail")
                )
        );
    }

    private static String firstText(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        Object value = attribute.get();
        if (!(value instanceof String)) {
            throw new IllegalStateException(
                "Attribute " + name + " is not a String"
            );
        }
        return (String) value;
    }

    public static class UserSummary {
        public final String uid;
        public final String cn;
        public final String mail;

        public UserSummary(String uid, String cn, String mail) {
            this.uid = uid;
            this.cn = cn;
            this.mail = mail;
        }
    }
}
```

Explanation:

1. `.base("ou=people")` specifies the **relative search branch** with respect to the base configured in `ContextSource`.
2. `.where("objectClass").is("inetOrgPerson")` specifies the **filter**.
3. `.attributes("uid", "cn", "mail")` specifies the **projection**: requesting only three attributes.
4. `ldapTemplate.search(query, mapper)` returns a list of `UserSummary` DTOs; the mapper reads only the requested attributes.
5. The `firstText` helper handles missing attributes and rejects unexpected types, avoiding cryptic `NullPointerException` or `ClassCastException` errors.

**Why does the filter use `objectClass` yet the mapper does not read it?** Because the application did not ask to return `objectClass`. An attribute can still be used in a filter without appearing in the resulting `Attributes`.

Reading a single value with `Attribute.get()` only illustrates mapping a single-valued field. If an attribute is **multi-valued**, `get()` will not give you the full set of values; use `Attribute.getAll()` and define how lists are represented in the DTO.

### Difference between `LdapTemplate` and `LdapClient`

`LdapClient` offers a more convenient API for many LDAP operations in supported Spring LDAP versions, while `LdapTemplate` is the classic approach for searches using callbacks. Regardless of which API you use, the principles stay the same: **request the right attributes**, handle potentially missing values, and never use projection as a substitute for access control. Check API signatures for your project's Spring LDAP version before porting examples across clients.

## 8. Selecting attributes via JNDI `SearchControls`

Sometimes you need to control scope, result count, time limit, and attributes in one object. JNDI provides `javax.naming.directory.SearchControls`, and `LdapTemplate` has overloads that accept it.

```java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;

// In a service that already has ldapTemplate:
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(
    new String[] { "uid", "cn", "mail" }
);
controls.setCountLimit(100);
controls.setTimeLimit(3000); // Milliseconds.

List<String> displayNames = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    controls,
    (AttributesMapper<String>) attrs -> {
        if (attrs.get("cn") == null) {
            return null;
        }
        return (String) attrs.get("cn").get();
    }
);
```

Here:

- `setSearchScope(SearchControls.SUBTREE_SCOPE)` specifies subtree scope.
- `setReturningAttributes(...)` specifies the attributes to receive.
- `setCountLimit(100)` and `setTimeLimit(3000)` constrain the search at the API level; enforcement, limit errors, and server interaction depend on the provider.
- The search base `ou=people` is usually a relative name when `ContextSource` already sets base `dc=example,dc=org`.

Search limits **are not equivalent to pagination**. If the application needs to load multiple pages reliably from a large directory, use a pagination solution supported by both the LDAP server and API.

### Note: an empty array in JNDI differs from an empty list in the LDAP protocol

`SearchControls.setReturningAttributes` follows **JNDI API** semantics:

| Java JNDI | Purpose |
| --- | --- |
| `setReturningAttributes(new String[] {"uid", "cn"})` | Request `uid` and `cn`. |
| `setReturningAttributes(null)` | Request all user attributes (JNDI default). |
| `setReturningAttributes(new String[0])` | Request **no attributes**. |

Distinguish this from **LDAP SearchRequest**: an **empty attribute name list at the protocol level** means fetching all user attributes. The JNDI provider translates the API's intent into the appropriate protocol request; do not infer that `new String[0]` is sent as an empty list carrying RFC 4511's meaning.

This is why, when translating an example from the LDAP protocol to Java, you must read the **contract of the intermediate API** rather than just looking at the `[]` notation.

## 9. If an attribute does not appear in results, what does it mean?

In Java, the following may return `null`:

```java
Attribute mail = attrs.get("mail");
```

Do not immediately conclude that "the entry has no email." An attribute might be absent from results because:

1. **Not requested:** the projection fetched only `uid` and `cn`; `mail` was intentionally excluded from the response.
2. **The entry genuinely lacks the attribute:** e.g., the user has no email recorded.
3. **Access permissions:** the bind account is not permitted to read or view `mail`.
4. **Attribute name/option mismatch:** the server might not support a requested attribute description or option.
5. **Server/schema differences:** e.g., `memberOf` exists only on certain directories with specific configurations.
6. **Operational attribute behavior:** operational attributes may require explicit naming or `+` and still depend on permissions/server.

Distinguish these scenarios using **query configuration**, **schema and ACLs**, and **actual data**. If you just added an attribute to the mapper and forgot to add it to `.attributes(...)`, getting `null` is completely predictable.

### Are DN and `objectClass` automatically inside `Attributes`?

The DN is **the entry's name in the search response**, not a regular data attribute required to be named `dn`. Hence, selecting `"uid", "cn"` does not make the DN vanish from the SearchResultEntry's identity; however, `AttributesMapper` does not necessarily expose the DN via a regular attribute.

`objectClass` is an LDAP attribute. If you request only `uid` and `cn`, **do not expect** the mapper to see `objectClass` automatically, even if the filter uses it.

Depending on the server, you might encounter vendor-specific attributes like `distinguishedName` on Active Directory; do not equate this specific attribute with the LDAP protocol's DN field.

## 10. Selecting attributes when data is large or sensitive

LDAP entries can hold large or privacy-sensitive data such as `jpegPhoto`, certificates, contact details, or multi-valued attributes. An appropriate projection helps:

- Reduce traffic per entry when search results contain hundreds or thousands of entries.
- Avoid unnecessary decoding or copying of `byte[]` values.
- Keep DTOs lean and stable as the server schema gains additional attributes.
- Avoid accidentally exposing fields outside business requirements in APIs or logs.
- Simplify testing because the contract "which fields this search returns" is explicit.

For example, a list screen only needs `uid`, `cn`, and `mail`. When a user opens the profile page and actually wants to view the photo, the application can make a separate call to fetch `jpegPhoto`. This split reduces unnecessary bulk photo reads.

### Projection does not control the number of matched entries

If an `(objectClass=*)` filter across the whole tree matches 100,000 entries, requesting only `uid` can still consume substantial resources due to the number of entries evaluated. Combine it with:

- **Narrow base DN:** e.g., `ou=people` instead of the whole directory.
- **Appropriate scope:** search only direct children if business logic does not need subtree.
- **Specific filter:** equality on properly indexed attributes usually outperforms overly broad filters.
- **Result count limits, time limits, and pagination** per server capabilities.
- **Minimal projection:** fetch only attributes required for the response.

Therefore, attribute selection is **one part of effective search design** and cannot replace the other parts.

## 11. Testing projection and error handling

When integration-testing against an LDAP test server or a properly permissioned internal directory, create an entry with `uid`, `cn`, `mail`, `sn`, and an optional attribute. Then verify:

| Scenario | Request | What to confirm |
| --- | --- | --- |
| Minimal column list | `uid`, `cn` | Both attributes present, mapper does not depend on `mail`/`sn`. |
| Filter differs from projection | Filter `(mail=*)`, return only `uid` | Entry is still filtered by `mail`; mapper does not require `mail`. |
| Default user attributes | Default or `*` | Permitted user attributes appear per server. |
| Operational attributes | `modifyTimestamp` or `+` | Values are returned if supported by server/ACL. |
| Fetch no attributes | `1.1` at protocol level / appropriate API setting | Matching entry and DN still returned, no attribute data fetched. |
| Absent attribute | Request `mail` on an entry without mail | Mapper handles `null` properly. |
| Large binary data | Request only `uid` and `cn` | `jpegPhoto` image is not returned in results. |
| Many matching entries | Count/time limits | Behaves properly when server/provider applies limits. |
| Restricted permissions | Account barred from viewing an attribute | Do not infer missing data from projection alone; handle per policy. |

If the test server supports operational attributes differently from production, separate *what the protocol permits* from *what a specific LDAP product provides*. Avoid writing tests that assume every server returns `modifyTimestamp`.

### Common pitfalls

| Symptom | Typical cause | Resolution |
| --- | --- | --- |
| Mapper returns `null` for `mail` | Forgot to request `mail` in `attributes(...)`. | Add `mail` to projection if the DTO needs it. |
| Returned payload is too large | Attributes omitted or `*` used. | Request only needed fields, split photos into a separate call. |
| Expected `createTimestamp` but it is missing | It is an operational attribute. | Try requesting it explicitly or `+`; check server and ACLs. |
| Thought `1.1` was a field name | Confused the special OID with a user attribute. | Use `1.1` alone when wanting no attributes. |
| Wanted the DN yet `attrs.get("dn")` is empty | The DN lives in the search result's name component. | Use an entry-context API to obtain the DN. |
| Filter uses `mail` yet mapper lacks `mail` | Filter and projection are separate parts. | Read only attributes requested to be returned. |
| Changed `setReturningAttributes(new String[0])` and got no data | In JNDI an empty array requests no attributes. | Use an explicit name list or `null` as needed. |
| Search works on OpenLDAP yet misses fields on AD | Schema, attribute descriptions, and ACLs differ. | Check server documentation and test with a real account. |

## 12. Practice scenario

You are building the endpoint **GET /directory/people**. Each row in the UI shows only user ID, name, and email. `ContextSource` already has base `dc=example,dc=org`, and user entries live under `ou=people`.

**Question 1.** What are the appropriate relative search base, filter, and requested attributes?

**Solution:**

```text
Base:       ou=people
Filter:     (objectClass=inetOrgPerson)
Attributes: uid, cn, mail
```

With Spring LDAP:

```java
LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .attributes("uid", "cn", "mail")
    .where("objectClass").is("inetOrgPerson");
```

**Question 2.** Why is there no need to add `objectClass` to `attributes(...)` even though the filter uses it?

**Solution:** The server uses `objectClass` to evaluate the filter condition. Projection only determines what data needs to be sent back. If the UI does not display `objectClass`, there is no need to request it.

**Question 3.** When the API only needs to know which entries match, without reading attributes, what should be chosen?

**Solution:** At the protocol level, request `1.1` alone. When using a specific Java API, choose the corresponding API feature and the mapper can receive the entry name/DN if needed. With JNDI `SearchControls`, an empty array expresses the intent to fetch no attributes.

**Question 4.** Should `*` be used for a very long user list because of "simpler configuration"?

**Solution:** Use `*` only if you genuinely need all user attributes. For lists, a projection of `uid`, `cn`, `mail` is usually clearer and more economical, especially if entries contain `jpegPhoto` or large multi-valued attributes.

**Question 5.** The API requests `mail`, yet the mapper returns `null`. Can you conclude the user has no email?

**Solution:** Not yet. You must consider schema, bind account permissions, attribute name, data, and server behavior. `null` only proves the returned result contained no value for the mapper to read.

**Question 6.** To view `modifyTimestamp`, should you request `*` or `+`?

**Solution:** `modifyTimestamp` is an operational attribute on supporting servers. Request **`modifyTimestamp` directly** when you only need it, or try `+` when you need multiple operational attributes and the server supports RFC 3673. `*` primarily requests user attributes.

## 13. Key takeaways

**Selecting returned attributes** is an independent design step in an LDAP search, alongside base, scope, and filter. A filter can use an attribute without the result having to return it. At the protocol level, an **empty list** or `*` requests all user attributes; `+` requests operational attributes per server capability; `1.1` requests no attributes. When using **JNDI SearchControls**, **`null`** corresponds to requesting all regular attributes, whereas an **empty array** means fetching no attributes.

In **Spring LDAP**, use `LdapQueryBuilder.attributes(...)` or `SearchControls.setReturningAttributes(...)` to state the projection explicitly. Mappers must handle potentially absent values and not depend on attributes used solely in filters. Selecting the right fields reduces payload size, while LDAP permissions, TLS, and search limits must still be enforced independently.

References: [RFC 4511 – Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511), [RFC 4512 – LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512), [RFC 3673 – All Operational Attributes](https://www.rfc-editor.org/rfc/rfc3673), and Java JNDI API `javax.naming.directory.SearchControls`.
