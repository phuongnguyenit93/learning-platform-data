# Reading DN Together with Attributes During Mapping in Spring LDAP

When searching LDAP, many applications need not only `uid`, `cn`, or `mail`, but also **where that entry lives in the Directory Information Tree (DIT)**. For example, an admin UI must display an employee's name while also storing a DN for follow-up lookups, or a sync job needs to distinguish two entries sharing the same `uid` located in different organizational units (OUs).

In Spring LDAP, `AttributesMapper<T>` works well for converting attributes into DTOs. However, that callback receives `javax.naming.directory.Attributes`, **without DN information under a universal contract**. When you want to read **the DN alongside the entry's own attributes**, the common solution is to use **`ContextMapper<T>`** and the **`DirContextOperations`** object provided by `LdapTemplate` during search or lookup operations.

This lesson belongs to the **Result Mapping** chapter of the Spring LDAP module, focusing on retrieving the DN accurately, distinguishing relative and full names, mapping data safely, and integration testing. After this lesson, you will be able to:

- Understand the difference between **DN**, **RDN**, **ContextSource base**, and **search base**.
- Use `ContextMapper` to read `DirContextOperations.getDn()` and attributes in the same callback.
- Distinguish `getDn()` from `getNameInNamespace()` and pick the appropriate value for internal use or external systems.
- Combine `LdapTemplate.search(...)`, `lookup(...)`, projections, and query builders with reusable mappers.
- Handle optional/multivalued attributes, DNs needing escaping, duplicate `uid` entries, and DN changes upon rename/move.
- Test mappers with Mockito, verify real behavior on a directory server, and protect sensitive DNs/attributes.

## 1. The Problem: Attributes Alone Are Not Enough to Locate an Entry

Suppose the directory has the tree:

```text
dc=example,dc=org
└── ou=people
    ├── ou=employees
    │   ├── uid=lan
    │   └── uid=minh
    └── ou=contractors
        ├── uid=lan
        └── uid=an
```

For example, two entries share `uid=lan`, yet have different DNs:

```ldif
dn: uid=lan,ou=employees,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
mail: lan.work@example.org

dn: uid=lan,ou=contractors,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Contractor
sn: Contractor
mail: lan.contract@example.org
```

Suppose `ContextSource.base = "dc=example,dc=org"`. If you search the entire `ou=people` subtree with filter `(uid=lan)`, **both entries can match**, even though their `uid` is identical. If the DTO contains only `uid` and `cn`, the application cannot tell whether an entry belongs to the employees or contractors branch without storing name information as well.

A DTO holding both DN and data is more meaningful:

```java
import java.util.List;

public record DirectoryEntry(
    String relativeDn,
    String fullDn,
    String uid,
    List<String> commonNames,
    List<String> emails
) {}
```

**Note:** A DN is **the entry's name in the directory structure**, not automatically an ordinary LDAP attribute returned in `Attributes`. Some servers provide operational attributes like `entryDN`, but you should not assume it is present, readable with your permissions, or behaves identically across all servers. In Spring LDAP, context-based mapping is the standard path when entry names are needed.

## 2. DN, RDN, Base Context, and Search Base

A **Distinguished Name (DN)** is a sequence of **Relative Distinguished Names (RDNs)** from the entry's name up through its parent levels. Consider Lan in the employees branch:

```text
Full DN:
uid=lan,ou=employees,ou=people,dc=example,dc=org

Entry RDN:
uid=lan

ContextSource base:
dc=example,dc=org

Search base (relative to ContextSource base):
ou=people

Entry DN relative to ContextSource base:
uid=lan,ou=employees,ou=people
```

A table to avoid confusion:

| Concept | Example | Purpose |
| --- | --- | --- |
| **RDN** | `uid=lan` | Name of the entry within its immediate parent branch |
| **Full DN** | `uid=lan,ou=employees,ou=people,dc=example,dc=org` | Entry name in the LDAP server's namespace |
| **ContextSource base** | `dc=example,dc=org` | Relative root for Spring LDAP operations |
| **Search base** | `ou=people` | Branch where a search starts |
| **DN relative to ContextSource** | `uid=lan,ou=employees,ou=people` | Name typically passed to `LdapTemplate.lookup` or DN-based operations |
| **Bind DN** | `cn=readonly,ou=service,dc=example,dc=org` | Identity the client uses to authenticate with the server |

In particular, **the search base is not the reference root for `getDn()`**. When `ContextSource.base = "dc=example,dc=org"` and the search base is `ou=people`, the result from `getDn()` typically corresponds to `uid=lan,ou=employees,ou=people`, not just `uid=lan,ou=employees`.

If `ContextSource.base` changes to `ou=people,dc=example,dc=org`, the relative DN of the employees entry becomes `uid=lan,ou=employees`, while **the full DN on the server remains unchanged**.

In code that constructs DNs from data, use `LdapName`/`LdapNameBuilder` instead of joining or splitting by commas. An RDN can contain escaped commas or multiple attribute–value pairs that `split(",")` handles incorrectly.

## 3. Choosing the Right Mapper: AttributesMapper or ContextMapper?

Spring LDAP offers two common callback types:

| Criterion | `AttributesMapper<T>` | `ContextMapper<T>` |
| --- | --- | --- |
| Object received by callback | `Attributes` | `Object ctx`, typically `DirContextAdapter` |
| Reading attributes | `attrs.get("uid")` | `DirContextOperations.getStringAttribute("uid")` or `getAttributes()` |
| Reading entry DN | **No universal DN API** on `Attributes` | `getDn()` or `getNameInNamespace()` |
| Used with `LdapTemplate.search` | Yes | Yes |
| Used with `LdapTemplate.lookup` | Yes | Yes |
| Best suited for | DTOs with attributes only | DTOs needing both DN and attributes |

Conceptually, the `ContextMapper<T>` interface defines:

```java
T mapFromContext(Object ctx) throws NamingException;
```

This is an illustrative API signature, not a new interface definition. With Spring LDAP's commonly used `DefaultDirObjectFactory`, the object passed into the mapper is typically a `DirContextAdapter`, implementing `DirContextOperations`.

```mermaid
flowchart TD
    A["LdapTemplate.search / lookup"] --> B["LDAP entry returned"]
    B --> C["DirContextAdapter / DirContextOperations"]
    C --> D["getDn / getNameInNamespace"]
    C --> E["getStringAttribute(s) / getAttributes"]
    D --> F["ContextMapper<DirectoryEntry>"]
    E --> F
    F --> G["DirectoryEntry DTO: DN + data"]
```

If a project customizes `DirObjectFactory`, the callback may receive a different object type. In that case, casting `(DirContextOperations) ctx` may fail; ensure the actual configuration is compatible or design the mapper for the returned type.

## 4. Two Important APIs for Reading the DN

On `DirContextOperations`, two methods are easily confused:

| API | Return Type | Meaning in Common Configurations |
| --- | --- | --- |
| `getDn()` | `javax.naming.Name` | **DN relative to the base path** of `ContextSource` |
| `getNameInNamespace()` | `String` | Name in the **namespace**, typically the entry's full DN |

With `ContextSource.base = "dc=example,dc=org"` and Lan's entry under employees:

```java
Name relativeDn = entry.getDn();
// uid=lan,ou=employees,ou=people

String fullDn = entry.getNameInNamespace();
// uid=lan,ou=employees,ou=people,dc=example,dc=org
```

The comments above show the **expected output for the sample configuration and directory**, not hardcoded values to put into an application.

### When to Use Which Name?

- The **relative DN** from `getDn()` fits follow-up operations through **the same `ContextSource` and base context**: `lookup`, `modifyAttributes`, `rename` (with appropriate requirements and permissions).
- The **full DN** from `getNameInNamespace()` fits when an external system needs the full name, or when comparing against DNs returned by `ldapsearch`. Verify the format/provider behavior if referrals or custom `DirObjectFactory` implementations are involved.
- To **display a person's name**, use `displayName`, `cn`, or presentation rules; DNs/RDNs are directory identifiers, not user-friendly UI labels.

**Do not pass a full DN directly to `LdapTemplate.lookup(...)` if `ContextSource` already configures a base DN**: the base suffix may be appended a second time, producing an invalid name. Conversely, sending a relative DN to an API expecting a full bind DN outside Spring LDAP will also fail. Always check the target API's contract.

### Do Not Infer a DN from `uid` or `cn`

Not every user has an RDN of the form `uid=...`: some directories use `cn=...`, multivalued RDNs, or OU structures that evolve over time. Even when two entries share the same `uid`, they can reside at two different DNs. Reading `getDn()` from the result captures **the exact location of the matched entry** instead of guessing a name from assumptions.

## 5. Writing a Reusable ContextMapper to Read DN and Attributes

This Java 17+ example creates a mapper reading `uid`, all `cn`/`mail` values, plus both the relative DN and full DN. It handles missing attributes and assigns no meaning to multivalued attribute ordering.

```java
import java.util.Arrays;
import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

public final class DirectoryEntryMapper
        implements ContextMapper<DirectoryEntry> {

    @Override
    public DirectoryEntry mapFromContext(Object context) {
        if (!(context instanceof DirContextOperations entry)) {
            throw new IllegalStateException(
                "LDAP context does not implement DirContextOperations");
        }

        String uid = entry.getStringAttribute("uid");
        if (uid == null || uid.isBlank()) {
            throw new IllegalStateException(
                "Required LDAP attribute uid is missing");
        }

        return new DirectoryEntry(
            entry.getDn().toString(),
            entry.getNameInNamespace(),
            uid,
            allStrings(entry.getStringAttributes("cn")),
            allStrings(entry.getStringAttributes("mail"))
        );
    }

    private static List<String> allStrings(String[] values) {
        return values == null
            ? List.of()
            : List.copyOf(Arrays.asList(values));
    }
}
```

This code works assuming `DirContextOperations` is used by the provider and the search result returns `uid`:

1. **`entry.getDn()`** retrieves the DN relative to the base context. Storing it as a string keeps the DTO independent of stateful JNDI objects.
2. **`entry.getNameInNamespace()`** retrieves the name in the namespace. This is the entry's locating name, not the `cn` or `uid` attribute.
3. **`getStringAttribute("uid")`** reads a single string and enforces a required check per the application contract. If your schema or data permits multiple `uid` values, apply a dedicated policy.
4. **`getStringAttributes("cn")` and `getStringAttributes("mail")`** read all string values. They can return `null` when an attribute is undefined or omitted, so the helper converts `null` into an empty list.
5. **`List.copyOf(...)`** produces immutable lists. It does not sort or claim the first value is primary.

If the DN must be manipulated as a structured name rather than placed in a JSON DTO, keep `Name` or parse to `LdapName` in the integration layer. Avoid holding mutable `Name` references returned by the provider for long; clone when needed to prevent unintended mutation. Using `String` in the DTO snapshots the name at query time and simplifies serialization, though it does not make the DN a permanently immutable key.

### Attributes Not Returned

In LDAP, **an absent `mail` in the result** may mean the entry has no `mail`, the projection omitted it, or the bind account lacks permission. The mapper above yields an empty list, fitting a UI showing "visible emails". If business logic must determine whether an email is genuinely absent, distinguish those causes through query/ACL configuration.

For binary attributes like `jpegPhoto`, use the corresponding object/byte-array API instead of `getStringAttribute`. The DN and attributes can be read from the same context, while data type and schema rules still require enforcement.

## 6. Searching with LdapTemplate and Mapping Together with DN

Suppose Spring Boot is configured with `ContextSource.base = "dc=example,dc=org"`:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

The LDAP endpoint, bind DN, and credentials must come from environment configuration; in production, verify TLS certificates and manage passwords via a secret store. All `example.org` values are illustrative.

Example repository searching for people by `uid` across all child OUs under `ou=people`:

```java
import java.util.List;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PeopleDirectory {
    private final LdapTemplate ldapTemplate;
    private final DirectoryEntryMapper mapper = new DirectoryEntryMapper();

    public PeopleDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryEntry> findByUid(String requestedUid) {
        if (requestedUid == null || requestedUid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery ldapQuery = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn", "mail")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(requestedUid);

        return ldapTemplate.search(ldapQuery, mapper);
    }
}
```

Key distinctions:

- **`base("ou=people")`** sets the starting branch, and **`SearchScope.SUBTREE`** searches all levels beneath it. Use `SearchScope.ONELEVEL` only if target entries are direct children of `ou=people`.
- **`where(...).is(...)`** builds a filter that escapes `requestedUid`, reducing LDAP filter injection risk. If attribute names or bases come from input, still use allowlists and branch controls.
- **`attributes("uid","cn","mail")`** selects the attributes required by the mapper. **DN does not need to appear in the projection list**, because DN information comes from the context rather than `Attributes.get("dn")`.
- **`ldapTemplate.search(query, mapper)`** invokes the mapper for **each matching entry**. The result can be empty, one, or multiple elements.

With the sample data, `findByUid("lan")` returns two DTOs: one under employees and one under contractors, distinguished by `relativeDn`/`fullDn`. If business logic requires UID uniqueness, the adapter/service must detect multiple entries instead of picking the first element arbitrarily.

### Entry Name Is Not an Attribute in the Projection

A common mistake:

```java
// Wrong assumption: "dn" is a standard LDAP attribute that the server always returns.
String dn = (String) attrs.get("dn").get();
```

In a standard `AttributesMapper`, `attrs.get("dn")` can be `null`. Never add a fake `"dn"` name to `attributes(...)` expecting to receive the DN. Some servers support specialized operational attributes like `entryDN`, but they have specific query/permission requirements and do not replace Spring LDAP's standard context API.

## 7. Lookup by DN and Mapping DN + Attributes

When you already know an entry's relative DN, `LdapTemplate.lookup(...)` can map it with the same mapper:

```java
public DirectoryEntry readEmployeeLan() {
    return ldapTemplate.lookup(
        "uid=lan,ou=employees,ou=people",
        new DirectoryEntryMapper()
    );
}
```

This example is a method in a class holding an `ldapTemplate` field. With base context `dc=example,dc=org`, the lookup points to:

```text
uid=lan,ou=employees,ou=people,dc=example,dc=org
```

When you need to restrict returned attributes during lookup, Spring LDAP offers an overload accepting an attribute name array before the mapper:

```java
public DirectoryEntry readEmployeeLanProjected() {
    return ldapTemplate.lookup(
        "uid=lan,ou=employees,ou=people",
        new String[] {"uid", "cn", "mail"},
        new DirectoryEntryMapper()
    );
}
```

These overloads accept `ContextMapper<T>`, so you can still read both the DN and the requested attributes. Unlike search, lookup by **known DN** needs no filter and does not inspect entries in other OUs. If the entry is renamed or moved to a new DN, looking up the old DN can fail.

**Never build a DN solely from `uid`** unless the application is certain of the entry's location. A person might reside under `ou=employees`, `ou=contractors`, or another structure, or even use a non-`uid` RDN. When the DN is unknown, search by business key within the appropriate scope first; the mapper then returns the actual DN.

## 8. AbstractContextMapper: Utility for Typed Callbacks

Spring LDAP provides `AbstractContextMapper<T>` to eliminate the cast boilerplate. Instead of implementing `mapFromContext(Object)`, you override `doMapFromContext(DirContextOperations)`:

```java
import java.util.Arrays;
import java.util.List;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.support.AbstractContextMapper;

public final class SimpleEntryMapper
        extends AbstractContextMapper<DirectoryEntry> {

    @Override
    protected DirectoryEntry doMapFromContext(
            DirContextOperations entry) {

        String[] emails = entry.getStringAttributes("mail");
        String[] names = entry.getStringAttributes("cn");

        return new DirectoryEntry(
            entry.getDn().toString(),
            entry.getNameInNamespace(),
            entry.getStringAttribute("uid"),
            names == null ? List.of() : List.copyOf(Arrays.asList(names)),
            emails == null ? List.of() : List.copyOf(Arrays.asList(emails))
        );
    }
}
```

This is a simplified mapping to introduce the base class; in production, add required `uid` validation as in section 5. `AbstractContextMapper` is convenient when `DefaultDirObjectFactory` returns objects supporting `DirContextOperations`. If a custom `DirObjectFactory` returns a different type, the abstract class can still throw `ClassCastException` and does not bridge provider differences automatically.

Do not return `DirContextOperations` directly from the mapper to the business layer and keep operating on it after the template finishes. Extract **the DN and required data** into a DTO; the template is responsible for managing context lifecycles and JNDI resources.

## 9. DNs Can Change and Are Not Always Permanent Business Keys

A DN identifies an entry's location **at lookup time**, not an immutable identifier across all operations.

For example, moving Lan from employees to contractors:

```text
Before:
uid=lan,ou=employees,ou=people,dc=example,dc=org

After:
uid=lan,ou=contractors,ou=people,dc=example,dc=org
```

If an application stores the old DN long-term, subsequent lookup/modify calls using that old DN may fail to find the entry. Design options include:

1. **DN for immediate operations:** use the DN read from a search result to perform a lookup or action within the same controlled business flow; still handle race conditions if the entry moves between steps.
2. **Stable business key:** for long-term references, consider an identifying attribute guaranteed unique/immutable within the right scope by administration (or a server-specific entry identifier), rather than assuming `uid` or DN never changes.
3. **Change synchronization:** systems persisting DNs need a strategy to update stored references on rename/move and directory restructuring.

**Never treat `getNameInNamespace()` as a web URL or filesystem path.** It represents a name within the provider's naming namespace. Never prepend `ldaps://` to a DN and treat it as a network endpoint.

### DN Equality and Escaping

Two DN strings may differ in casing, escaping, or formatting while referring to the same name under the applicable rules. When comparing or constructing LDAP names, use `LdapName`/`LdapNameBuilder` and matching schema rules; avoid arbitrary string comparisons or `split(",")`.

Example of constructing a new relative DN from a user-supplied `uid`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

public static Name personDn(String uid) {
    return LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", uid)
        .build();
}
```

This applies when the application **knows with certainty** that the entry sits directly under `ou=people` with a `uid` RDN. When you need the DN of an **entry just searched**, read `entry.getDn()` rather than constructing a DN from `uid`, which may reside in a different OU.

### DNs in Group Membership

Some LDAP servers use the `member` attribute containing **member DNs**. When mapping both user and group DNs, recognize that a DN inside `member` is a **DN-typed attribute value**, distinct from the **group entry's own DN**. Never use `group.getDn()` as a `member` value. When comparing members, parse and compare according to proper matching rules rather than arbitrary string equality.

## 10. Common Mistakes When Reading DNs Together with Attributes

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `attrs.get("dn") == null` in `AttributesMapper` | DN is not a normal attribute returned via JNDI `Attributes` | Use `ContextMapper` and `DirContextOperations` |
| `getDn()` lacks `dc=example,dc=org` | It is a DN **relative to the ContextSource base** | Use `getNameInNamespace()` if the full name is needed |
| `getDn()` contains `ou=people` even though search base was `ou=people` | `getDn()` is relative to the **ContextSource base**, not search base | Do not strip `ou=people` manually |
| `lookup(fullDn, ...)` fails when `ContextSource` sets a base | Base suffix may be duplicated | Pass the appropriate relative DN |
| DTO lacks `mail` even though entry has email | Projection didn't request it, ACL hides it, or data differs | Check attributes/filter/permissions |
| `getStringAttribute("cn")` does not return all names | `cn` can be multivalued | Use `getStringAttributes` to read all values |
| `ClassCastException` in mapper | Context object factory returned a type other than `DirContextOperations` | Check `DirObjectFactory`/mapping contract |
| Two entries sharing `uid` get collapsed into one | Key inferred from non-unique attribute across OUs | Retain DN and enforce proper business identity rules |
| Moved/renamed entry cannot be looked up by old DN | Entry was moved/renamed | Refresh references and handle races |
| DN displays wrongly when values contain commas | Raw string concatenation/splitting of DNs | Use `LdapName`/`LdapNameBuilder` |
| Search mapper is never invoked | No matching entries or hidden by ACLs | Distinguish empty result, filter/scope, permissions, and system errors |
| Connection or TLS error treated as user not found | Code swallows exceptions and returns `Optional.empty()` | Distinguish infrastructure failures from not found |

If you need to find entries in nested levels, configure the appropriate search scope. `ONELEVEL` searches only direct children, whereas `SUBTREE` covers all levels under the base. A mapper cannot recover entries **not returned by the search** due to base/scope/filter/ACLs.

## 11. Testing the Mapper Without an LDAP Server

A `ContextMapper` is a Java callback and can be unit-tested with Mockito. The test below illustrates **mocking the exact interface** needed and deliberately provides distinct relative and full DNs to catch code that confuses the two values:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.List;
import org.junit.jupiter.api.Test;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.support.LdapUtils;

class DirectoryEntryMapperTest {

    @Test
    void mapsDnAndAttributesTogether() {
        DirContextOperations context = mock(DirContextOperations.class);

        when(context.getDn()).thenReturn(
            LdapUtils.newLdapName("uid=lan,ou=employees,ou=people")
        );
        when(context.getNameInNamespace()).thenReturn(
            "uid=lan,ou=employees,ou=people,dc=example,dc=org"
        );
        when(context.getStringAttribute("uid")).thenReturn("lan");
        when(context.getStringAttributes("cn")).thenReturn(
            new String[] {"Lan Nguyen", "Nguyen Lan"}
        );
        when(context.getStringAttributes("mail")).thenReturn(
            new String[] {"lan@example.org", "lan.work@example.org"}
        );

        DirectoryEntry result =
            new DirectoryEntryMapper().mapFromContext(context);

        assertEquals(
            "uid=lan,ou=employees,ou=people", result.relativeDn());
        assertEquals(
            "uid=lan,ou=employees,ou=people,dc=example,dc=org",
            result.fullDn());
        assertEquals("lan", result.uid());
        assertEquals(
            List.of("lan@example.org", "lan.work@example.org"),
            result.emails());
        assertEquals(2, result.commonNames().size());
    }

    @Test
    void missingOptionalAttributesBecomeEmptyLists() {
        DirContextOperations context = mock(DirContextOperations.class);
        when(context.getDn()).thenReturn(
            LdapUtils.newLdapName("uid=minh,ou=people")
        );
        when(context.getNameInNamespace()).thenReturn(
            "uid=minh,ou=people,dc=example,dc=org"
        );
        when(context.getStringAttribute("uid")).thenReturn("minh");

        DirectoryEntry result =
            new DirectoryEntryMapper().mapFromContext(context);

        assertEquals(List.of(), result.emails());
        assertEquals(List.of(), result.commonNames());
    }

    @Test
    void requiredUidMissingIsRejected() {
        DirContextOperations context = mock(DirContextOperations.class);
        when(context.getDn()).thenReturn(
            LdapUtils.newLdapName("cn=unknown,ou=people")
        );
        when(context.getNameInNamespace()).thenReturn(
            "cn=unknown,ou=people,dc=example,dc=org"
        );

        assertThrows(IllegalStateException.class,
            () -> new DirectoryEntryMapper().mapFromContext(context));
    }
}
```

These tests verify mapping logic and null/multivalued policies. They **do not prove** that `LdapTemplate` against a real server will return the exact DN as mocked, because creating `DirContextAdapter` also depends on `ContextSource` and `DirObjectFactory`. Integration tests are required to verify that behavior.

## 12. Integration Testing: Verifying DNs on a Test Directory

Prepare a test directory with base `dc=example,dc=org`, two child OUs, and two Lan entries sharing `uid` as in section 1. Bind with an account granted read permissions. Verify:

1. **Search:** query `uid=lan` under `ou=people` with `SUBTREE` and map via `ContextMapper`; expect **two entries** distinguished by DN.
2. **Relative DN:** when `ContextSource.base = "dc=example,dc=org"`, `getDn()` for the employees entry returns `uid=lan,ou=employees,ou=people`.
3. **Full DN:** `getNameInNamespace()` returns the full name matching the server entry, including `dc=example,dc=org`.
4. **Changing base context:** set base to `ou=people,dc=example,dc=org` and search the corresponding branch; `getDn()` takes a shorter relative form, while the entry's full name still points to the same server DN.
5. **Projection:** request only `uid`, `cn`, and `mail`; the mapper still receives DN info from the context. If `mail` is omitted from the projection, the optional result may be empty.
6. **Multi-valued:** both `mail`/`cn` values are read completely without assuming order.
7. **Error paths:** missing entry or stale DN after rename/move, missing read permission, invalid bind, and TLS errors must surface clearly.
8. **Custom object factory:** if the project replaces `DirObjectFactory`, verify the mapper still receives the expected type rather than relying solely on default behavior.

You can compare resulting DNs with a CLI command (hostname and bind DN are illustrative):

```bash
ldapsearch -x -LLL -H ldaps://ldap.example.org:636 \
  -D "cn=readonly,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(uid=lan)" dn uid cn mail
```

In `ldapsearch`, `-b` is the **full DN** of the search base. In `LdapTemplate` with `ContextSource.base` configured, `query().base("ou=people")` is a **relative** base. Use the same account/permissions when comparing results; an admin account and a read-only account may see different data due to ACLs.

## 13. Security, Performance, and API Design

DNs can expose organizational structure, usernames, departments, or internal codes. Do not emit full DNs in public APIs or logs unless the user has a legitimate need and matching permissions.

**Principles to apply:**

- Use **LDAPS or StartTLS** with server certificate verification; manage bind credentials outside source code.
- Use a bind account with **least privilege** and let directory ACLs enforce data access control.
- Allow only controlled search bases, scopes, and attribute names; construct dynamic filter values using `LdapQueryBuilder`/`EqualsFilter` for proper escaping.
- Read the fewest attributes necessary (projection), enforce count/time limits, and use paging on large DITs. Reading the DN in a mapper does not automatically make queries cheaper.
- Distinguish **no results** from **LDAP outage, bind failure, TLS handshake error, missing permissions, or size/time limit**. Never swallow exceptions and return an empty list.
- If storing DNs long-term, establish a workflow for rename/move events rather than treating DNs as immutable keys when the directory changes.
- When serializing DNs to JSON, specify `relativeDn` vs `fullDn` clearly in the contract. Never force the frontend to guess or append suffixes.

In entry update flows, guard against *time-of-check/time-of-use*: an entry may be renamed or permissions revoked between the search returning a DN and the modify operation. Validate permissions, catch appropriate errors, and design controlled synchronization/retry policies.

## 14. Self-Check Exercises

Given the tree:

```text
dc=example,dc=org
└── ou=people
    ├── ou=employees
    │   └── uid=mai
    └── ou=contractors
        └── uid=mai
```

Both entries have `uid=mai`, while one has `cn: Mai Pham` and the other has `cn: Mai Contractor`. The application sets `ContextSource.base = "dc=example,dc=org"` and search base `ou=people` with subtree scope.

**Questions:**

1. Does `AttributesMapper` receiving `Attributes` include the entry's DN by default?
2. Which mapper should be used to read both the DN and `cn` in the same callback?
3. For Mai in employees, what relative name does `getDn()` return under the sample configuration?
4. What full name does `getNameInNamespace()` typically return for that entry?
5. If the search base is already `ou=people`, should you strip `ou=people` from `getDn()`?
6. When calling `lookup` through a `ContextSource` with a configured base, should you pass a relative DN or a full DN?
7. Why is using only `uid` as a primary key for the two Mai results insufficient?
8. What can `getStringAttributes("mail")` return when the attribute is not provided?
9. Does renaming `ou=employees` to `ou=staff` change the DN of Mai under that branch?
10. Does a Mockito unit test for `getDn()` prove what actual DN the server returns?

**Answers and Explanations:**

1. No. `Attributes` holds returned attributes and has no universal contract requiring DN delivery.
2. `ContextMapper<T>` with `DirContextOperations`; read `getDn()` and `getStringAttribute("cn")` or `getStringAttributes("cn")`.
3. `uid=mai,ou=employees,ou=people`, because `dc=example,dc=org` is the base context.
4. `uid=mai,ou=employees,ou=people,dc=example,dc=org`, in typical configurations/providers.
5. No. `getDn()` is already relative to the **ContextSource base**, not the search base; stripping `ou=people` produces an invalid name.
6. A DN relative to the same base context, such as `uid=mai,ou=employees,ou=people`.
7. Two entries share the same `uid` at different DNs; the application needs clear identity rules and multi-result handling.
8. It can return `null` when the attribute is undefined/omitted; the mapper must check before creating a list.
9. Yes. A child entry's DN changes with its parent branch when moved/renamed; previously stored references become stale.
10. No. Mockito only proves mapper logic against test-stubbed data; integration tests are needed to verify provider/server behavior.

## 15. Summary and References

When you need **both the DN and attributes of an LDAP entry**, prefer `ContextMapper<T>` with `DirContextOperations` over `AttributesMapper<T>` alone. `getDn()` returns the **DN relative to the base path**; `getNameInNamespace()` returns the name in the namespace, typically the entry's **full DN**. Both can be mapped alongside `uid`, `cn`, `mail`, and required attributes into a well-defined DTO.

Remember that **search base and ContextSource base are different**, projections do not need a `"dn"` attribute, entry names can change upon rename/move, and multivalued attributes must be read completely when business rules require them. Test mappings against a representative LDAP server, protect DN/credential details, and never assume a directory name alone is a permanent business key.

References:

- [Spring LDAP Reference — Simplifying Attribute Access with DirContextAdapter](https://docs.spring.io/spring-ldap/reference/): introduces `ContextMapper`, `DirContextAdapter`, and result mapping.
- [Spring LDAP — ContextMapper API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextMapper.html): `mapFromContext(Object)`.
- [Spring LDAP — DirContextOperations API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextOperations.html): `getDn()`, `getNameInNamespace()`, and attribute access.
- [Spring LDAP — DirContextAdapter API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextAdapter.html): DN relative to base path and attribute helpers.
- [Spring LDAP — AbstractContextMapper API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextMapper.html): `doMapFromContext(DirContextOperations)` callback.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `search`/`lookup` with mappers.
- [RFC 4514 — LDAP String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN/RDN representation and escaping.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): search, DN, scope, and LDAP server responses.
