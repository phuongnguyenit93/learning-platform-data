# Listing Child Contexts and Reading Entry Names with LdapTemplate

An LDAP directory is a tree of **entries**, each identified by a **Distinguished Name (DN)**. When you already know a branch and want to list **the entries directly beneath that branch**, Spring LDAP provides `LdapTemplate.list(...)` and `LdapTemplate.listBindings(...)`. These methods originate from JNDI's **naming context** mechanism and operate **non-recursively**.

This lesson belongs to the **LdapTemplate** chapter of the Spring LDAP module. It focuses on reading child entry names, understanding `NameClassPair`/`Binding`, and distinguishing name listing from attribute-based searches using filters. This knowledge is useful when browsing OU structures, selecting user branches, building directory admin tools, or inspecting data before operating on entries.

After this lesson, you will be able to:

- Explain what a "child context" is and what qualifies as a **direct child** in an LDAP tree.
- Use `LdapTemplate.list(String)` and the `list(Name)` overload to retrieve child entry names.
- Map `NameClassPair` using `NameClassPairMapper`, distinguishing `getName()`, `getClassName()`, and `getNameInNamespace()`.
- Distinguish `list` from `listBindings`, `lookup`, and `search` with `ONELEVEL_SCOPE`.
- Construct child DNs safely from relative names without raw string concatenation or manual DN splitting.
- Handle ACLs, base DNs, missing entries, performance, and testing with a sample LDAP tree.

## 1. What Is a Child Context in LDAP?

Suppose the directory contains the following tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=minh
│   └── ou=contractors
│       └── uid=an
└── ou=groups
    └── cn=developers
```

With the listing **base** set to `ou=people,dc=example,dc=org`:

| Entry | Full DN | Relationship to Base |
| --- | --- | --- |
| People | `ou=people,dc=example,dc=org` | The base entry itself |
| Lan | `uid=lan,ou=people,dc=example,dc=org` | Direct child |
| Minh | `uid=minh,ou=people,dc=example,dc=org` | Direct child |
| Contractors | `ou=contractors,ou=people,dc=example,dc=org` | Direct child |
| An | `uid=an,ou=contractors,ou=people,dc=example,dc=org` | Grandchild, two levels deep |
| Developers | `cn=developers,ou=groups,dc=example,dc=org` | Belongs to another branch |

The **list children** command at `ou=people` lists only Lan, Minh, and the contractors OU. It **does not** include the people entry itself, does not descend to An, and does not extend into groups.

In JNDI terminology, a *context* is a naming region holding names bound beneath it; `Context.list(...)` lists child bindings. In LDAP, entries form a DN tree. Despite the phrase "list child context", **do not assume only entries of object class `organizationalUnit` are listed**: `uid=lan` and `uid=minh` are also direct children. To retrieve only OUs, use a search with an appropriate filter.

**An RDN is not a full DN.** A child name like `uid=lan` is a **Relative Distinguished Name (RDN)** relative to the people OU. Lan's full DN includes the parent path `ou=people,dc=example,dc=org`.

## 2. `LdapTemplate.list(...)`: Listing Names Immediately Below a Base

Spring LDAP provides common overloads:

| Method | Result | When to Use |
| --- | --- | --- |
| `list(String base)` | `List<String>` of child names | When only names are needed |
| `list(Name base)` | `List<String>` of child names | When you already have a `javax.naming.Name` |
| `list(String base, NameClassPairMapper<T>)` | `List<T>` produced by mapper | When reading names along with `NameClassPair` metadata |
| `list(Name base, NameClassPairMapper<T>)` | `List<T>` produced by mapper | When you have both a `Name` base and need mapping |
| `list(String/Name, NameClassPairCallbackHandler)` | Callback per result | When processing child names in a callback instead of building a `List<T>` |

By API contract, `list` is **non-recursive**: the list contains names bound directly under the base, not every entry inside the subtree.

### Java Example: Getting a `List<String>` of Child Names

Suppose the application's `ContextSource` configures base `dc=example,dc=org`:

```java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;

public final class DirectoryChildren {
    private final LdapTemplate ldapTemplate;

    public DirectoryChildren(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> listPeopleChildren() {
        return ldapTemplate.list("ou=people");
    }
}
```

With the sample directory and an LDAP provider returning relative child names, the list contains elements such as:

```text
uid=lan
uid=minh
ou=contractors
```

This is an **illustrative result set**; do not assume the server preserves return order. The program must sort results if the UI requires a fixed order. This name list **does not automatically include** `cn`, `mail`, `displayName`, or each entry's full DN.

Avoid doing:

```java
// Semantically wrong if you expect to see every user beneath people.
List<String> everyone = ldapTemplate.list("ou=people");
```

If entry An sits deeper inside the contractors OU, An will not appear in the result above. When all descendant levels are needed, clarify the requirement and use `search` with subtree scope and an appropriate filter.

## 3. ContextSource Base Context and List Base

The LDAP server receives a DN to locate the branch. However, `LdapTemplate` operates through `ContextSource`, which usually has a **base context**:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

The `example.org` values are for example purposes only. The bind password must come from a secret store or environment variable, and the connection must verify TLS certificates properly.

With the configuration above:

```text
ContextSource base: dc=example,dc=org
list() base:        ou=people
Actual location:    ou=people,dc=example,dc=org
```

Therefore, when `ContextSource.base = "dc=example,dc=org"`, the `"ou=people"` argument to `list` is the **relative DN** of the branch to list. If you pass the full `"ou=people,dc=example,dc=org"`, you may accidentally duplicate the base suffix and point to a non-existent DN.

| ContextSource Base | Base Passed to `list` | Actual Branch Requested |
| --- | --- | --- |
| `dc=example,dc=org` | `ou=people` | `ou=people,dc=example,dc=org` |
| `ou=people,dc=example,dc=org` | `""` | The `ou=people,...` branch itself |
| Empty base | `ou=people,dc=example,dc=org` | `ou=people,dc=example,dc=org` |

Important distinctions:

- **ContextSource base**: the root relative to which the application's operations resolve.
- **List base**: the parent entry whose direct children are to be listed.
- **Entry DN**: the name identifying a specific entry, such as `uid=lan,ou=people,dc=example,dc=org`.
- **Bind DN**: the identity used to log into the LDAP server; not the query base.

Changing the base does not change the LDAP schema or entry contents on the server. The base only changes **how the client addresses** entries.

## 4. `NameClassPair`: Reading Entry Names and JNDI Object Class Names

JNDI defines `NameClassPair` for name listing results. The main members are:

| Member | Meaning |
| --- | --- |
| `getName()` | Name of the listed binding |
| `getClassName()` | Java class name of the bound object, as reported by the provider |
| `isRelative()` | Indicates whether the name in `getName()` is relative to the listed context |
| `getNameInNamespace()` | Full name in the namespace, **if supported by the provider** |

When the LDAP provider returns relative names, `getName()` is typically an RDN like `uid=lan` or `ou=contractors`. The value of `getClassName()` is a **Java/JNDI class name**, not the LDAP `objectClass` attribute and not the user's name.

### Example: Mapper Converting Each NameClassPair into a DTO

```java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.NameClassPairMapper;

record ChildBindingName(
    String childName,
    String javaClassName,
    boolean relative
) {}

public final class DirectoryNameReader {
    private final LdapTemplate ldapTemplate;

    public DirectoryNameReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<ChildBindingName> listChildrenWithMetadata() {
        return ldapTemplate.list(
            "ou=people",
            (NameClassPairMapper<ChildBindingName>) pair ->
                new ChildBindingName(
                    pair.getName(),
                    pair.getClassName(),
                    pair.isRelative()
                )
        );
    }
}
```

With the sample data, `childName` values can be `uid=lan`, `uid=minh`, and `ou=contractors`. Reading `javaClassName` is solely for inspecting JNDI metadata; **do not filter users or OUs based on this Java class name**. LDAP object classes must be read from the `objectClass` attribute via lookup or search when classifying entries.

### Be Careful When Reading the "Full Name"

In JNDI, `NameClassPair.getNameInNamespace()` can return the full name in the namespace. However, not every provider or binding type supports it; calling it can throw `UnsupportedOperationException`.

Therefore, do not write code that unconditionally demands the full DN from every `NameClassPair` without verifying provider support. If `pair.isRelative()` is `true`, you can combine the **child name** with the base DN using an appropriate DN parsing API. If `isRelative()` is `false`, per the JNDI contract, the name may be a URL and **must not be treated as a regular LDAP RDN**.

## 5. Building Child DNs Safely from List Results

In the sample tree:

```text
Child name (RDN):  uid=lan
List base:         ou=people
ContextSource:     dc=example,dc=org
Relative DN:       uid=lan,ou=people
Full DN:           uid=lan,ou=people,dc=example,dc=org
```

When you need to pass a child name to `lookup`, you need a **DN relative to the ContextSource base**, not just the child name string. Do not concatenate `child + "," + base` if `child` has an unverified format or has not been parsed; LDAP names have specific escaping rules, and RDNs can contain escaped commas or plus signs.

Example with `javax.naming.ldap.LdapName`:

```java
import java.util.List;
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.NameClassPairMapper;

public final class ChildDnReader {
    private final LdapTemplate ldapTemplate;

    public ChildDnReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<Name> directChildDns() {
        return ldapTemplate.list(
            "ou=people",
            (NameClassPairMapper<Name>) pair -> {
                if (!pair.isRelative()) {
                    throw new NamingException(
                        "Child name is not relative to the listing base");
                }

                // Each direct child name must be exactly one RDN.
                LdapName childRdn = new LdapName(pair.getName());
                if (childRdn.size() != 1) {
                    throw new NamingException(
                        "Expected a single-RDN child name");
                }

                LdapName relativeDn = new LdapName("ou=people");
                relativeDn.addAll(childRdn);
                return relativeDn;
            }
        );
    }
}
```

For child name `uid=lan`, the result is `uid=lan,ou=people`, which is a relative DN usable by `LdapTemplate.lookup` when `ContextSource.base = "dc=example,dc=org"`.

Subsequent usage example:

```java
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;

for (Name dn : directChildDns()) {
    String cn = ldapTemplate.lookup(
        dn,
        (AttributesMapper<String>) attrs ->
            attrs.get("cn") == null
                ? null
                : (String) attrs.get("cn").get()
    );
    // Handle cn per application needs; do not assume every child is a user.
}
```

This `for` loop is a condensed snippet inside a class that has an `ldapTemplate` field and a `directChildDns()` method. Note: OU `ou=contractors` may **lack a `cn` attribute**, so the example returns `null` for that entry.

### Avoiding the N+1 Lookup Trap

If listing returns 5,000 child names and you call `lookup` for **each name**, the application performs thousands of extra LDAP round trips. When you need both names **and** attributes of many entries, use a **one-level search** with an appropriate filter and projection instead of always listing and then looking up each entry individually.

When only names are needed, `list` is usually clearer and avoids fetching unnecessary attributes. Specific optimizations should be measured against a real directory server and depend on indexes, ACLs, OU size, query limits, and network latency.

## 6. How Does `listBindings(...)` Differ from `list(...)`?

In JNDI:

- `Context.list(...)` returns `NamingEnumeration<NameClassPair>`: **names and class name metadata** of bindings.
- `Context.listBindings(...)` returns `NamingEnumeration<Binding>`: binding metadata **along with the bound object**.

Spring LDAP provides `LdapTemplate.listBindings(...)` with corresponding overloads. It also **lists only direct children** of the base; it does not turn into a subtree search.

| Task | Appropriate Method | Notes |
| --- | --- | --- |
| Get child entry names | `list("ou=people")` | Most concise when only names are needed |
| Read `NameClassPair.getName()` and class info | `list(base, NameClassPairMapper)` | Does not necessarily fetch bound objects |
| Need access to `Binding`/bound object | `listBindings(base, mapper)` | Depends on JNDI provider and returned object type |
| Need `cn`, `uid`, `mail` of entries | `search` or `lookup` with mapper | Controls returned attributes |

Example reading names from `listBindings` results:

```java
import java.util.List;
import javax.naming.Binding;
import org.springframework.ldap.core.NameClassPairMapper;

List<String> childNames = ldapTemplate.listBindings(
    "ou=people",
    (NameClassPairMapper<String>) pair -> {
        Binding binding = (Binding) pair;
        return binding.getName();
    }
);
```

This code relies on `listBindings`'s contract to supply a `Binding`. If you only want names, this approach **offers no advantage** over `ldapTemplate.list("ou=people")`. Bound objects can require extra work; do not assume `Binding.getObject()` is always a `DirContextOperations` or pre-populated with every LDAP attribute you want.

Spring LDAP also provides a `listBindings(base, ContextMapper<T>)` overload in supporting versions to map the object returned inside the binding. Choose this route only if you truly need the context/object and have verified provider behavior. Never arbitrarily cast a bound object into a business DTO.

## 7. When to Use One-Level Search Instead of List?

`list` is useful for **discovering entry names** under a branch. However, it has no filter parameter to restrict results by object class, department, or any attribute.

Consider the requirement: "List **only `inetOrgPerson` accounts** that are direct children of the people OU, along with their UID and display name." If you use `list("ou=people")`, the result can include `ou=contractors`. Using `search` with `SearchControls.ONELEVEL_SCOPE` fits better:

```java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

record DirectPerson(String uid, String cn) {}

public final class DirectPeopleSearch {
    private final LdapTemplate ldapTemplate;

    public DirectPeopleSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectPerson> findDirectPeople() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setReturningAttributes(new String[] {"uid", "cn"});
        controls.setCountLimit(200);

        return ldapTemplate.search(
            "ou=people",
            "(&(objectClass=inetOrgPerson)(uid=*))",
            controls,
            (AttributesMapper<DirectPerson>) attrs -> {
                Attribute uid = attrs.get("uid");
                Attribute cn = attrs.get("cn");
                return new DirectPerson(
                    uid == null ? null : (String) uid.get(),
                    cn == null ? null : (String) cn.get()
                );
            }
        );
    }
}
```

Explanation:

1. `"ou=people"` is the search base relative to `ContextSource.base`.
2. `SearchControls.ONELEVEL_SCOPE` inspects only direct children — the same depth `list` inspects.
3. The filter `(&(objectClass=inetOrgPerson)(uid=*))` excludes entries that are not matching user accounts.
4. `setReturningAttributes(...)` requests only `uid` and `cn` instead of all attributes.
5. `setCountLimit(200)` is a result cap, **not** a pagination mechanism or a guarantee that the OU has at most 200 entries.

Key differences to remember:

| API | Has Filter? | Depth | What You Get |
| --- | --- | --- | --- |
| `list(base)` | No | One child level | Child names |
| `listBindings(base)` | No | One child level | Names/binding objects, depending on overload |
| `lookup(dn, mapper)` | No | Exactly one known DN | Data of that single entry |
| `search(base, filter, ONELEVEL_SCOPE, mapper)` | Yes | One child level | Entries matching filter and requested attributes |
| `search(base, filter, SUBTREE_SCOPE, mapper)` | Yes | All descendant levels and base | Entries matching filter across the entire subtree |

Do not swap `ONELEVEL_SCOPE` for `SUBTREE_SCOPE` just to "get everything" when business rules require only direct children; choosing a broader scope alters both the **semantics and volume** of the query.

## 8. Reading Entry Names and DNs: Common Interpretation Mistakes

### 8.1. Names in Results Are Not Always Full DNs

Suppose `list("ou=people")` returns `uid=lan`. If you immediately pass `"uid=lan"` to `lookup` when `ContextSource.base = "dc=example,dc=org"`, the client will try to read `uid=lan,dc=example,dc=org`, **not** `uid=lan,ou=people,dc=example,dc=org`. You must prepend the `ou=people` branch when constructing the relative DN.

### 8.2. Do Not Split DNs by Raw Commas

Suppose an RDN value contains a comma:

```text
cn=Nguyen\, Lan
```

That can still be **a single RDN**, because the comma is escaped. Use `LdapName`/`LdapNameBuilder` instead of `split(",")` to parse or build DNs. Multi-valued RDNs like `cn=Lan+uid=lan` must also be handled as a single RDN unit rather than using raw `+` splitting.

### 8.3. "Entry Name" Does Not Equal `cn` or `displayName`

The name returned by `list` is the **binding/RDN name**. For `uid=lan`, that is the name locating the entry inside the OU. Attributes `cn: Lan Nguyen` and `displayName: Lan N.` are **LDAP data**, which may differ completely from the RDN. If the UI needs a friendly display name, use lookup/search to retrieve those attributes instead of displaying raw `uid=lan` as a "full name".

### 8.4. Do Not Assume Order or Completeness on Every Listing

JNDI does not promise a stable order for `NamingEnumeration`; never assume "the first element" is canonical. Results may also be subject to server limits or ACLs. For large OUs, a single `list` call can be resource-intensive and rejected by server limits; the basic list API does not replace pagination or load-throttling design for large data exports.

## 9. Resource Management and Error Handling

With direct JNDI, the caller is responsible for iterating and closing `NamingEnumeration` and contexts per the API contract. When using `LdapTemplate.list(...)` overloads, Spring LDAP handles the repetitive tasks: acquiring a read context, iterating results, translating exceptions, and releasing resources. That lets the application layer focus on names/DTOs without managing `DirContext` manually on every call.

Still, callers must handle errors appropriately:

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Empty list | Base has no visible children, ACLs hide results, or a name error handled by the API | Verify base, permissions, and actual API behavior |
| Duplicated base suffix | Passed full DN while `ContextSource` already sets a base | Fix the relative DN passed to `list` |
| Sees `ou=contractors` but not `uid=an` | An is a grandchild, not a direct child | Choose base `ou=contractors,ou=people` or subtree search |
| `getClassName()` does not equal `inetOrgPerson` | It is the Java class name of the JNDI object | Query the LDAP `objectClass` attribute via search |
| Needs `mail` but `list` returns only names | The `list` API does not query attributes with filters | Use `search` or `lookup` |
| Timeout/size limit | OU has too many children, insufficient quota, provider/server limit | Narrow the base, use controlled search/paging |
| Bind/TLS/ACL error | Insufficient account connection or permissions | Check endpoint, truststore, bind, and ACLs |

**Pay special attention to non-existent name errors:** Spring LDAP API documentation notes that in certain listing overloads, `NameNotFoundException` may be interpreted as **no entries found** and return an empty list. Therefore, **an empty list is not conclusive proof that the base exists**. If business logic must know whether the base exists, perform an explicit check (such as looking up the base with appropriate permissions) and distinguish infrastructure failures from having no children.

For security, use LDAPS or StartTLS with verified server certificates; protect bind credentials with a secret store. Access rights are enforced by the LDAP server, not by whether the application calls `list` or `search`. Avoid exposing sensitive DNs or logging the entire LDAP tree on public requests.

## 10. Testing Procedure on a Sample Directory

To test listing behavior, you can use the following sample entries:

```ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Minh Tran
sn: Tran

dn: ou=contractors,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: contractors

dn: uid=an,ou=contractors,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Le
sn: Le
```

Run in sequence:

1. Configure `ContextSource.base = dc=example,dc=org` and verify bind/TLS succeeds.
2. Call `list("ou=people")`; expect child names `uid=lan`, `uid=minh`, `ou=contractors`.
3. Call `list("ou=contractors,ou=people")`; expect `uid=an`.
4. Use `NameClassPairMapper` to read names; verify `getName()` and `isRelative()` per provider.
5. Build Lan's relative DN from `uid=lan` and `ou=people`, then verify `lookup` of `cn` succeeds.
6. Run a one-level search at `ou=people` with filter `(objectClass=inetOrgPerson)`; expect only Lan and Minh.
7. Test a non-existent base and a restricted bind user to observe the difference without guessing from an empty list.

A CLI command roughly equivalent **in scope** to listing children:

```bash
ldapsearch -x -LLL -H ldaps://ldap.example.org:636 \
  -D "cn=reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(objectClass=*)" dn
```

This is a **one-level search**, not a literal JNDI `Context.list` operation; it uses a filter and returns DNs as search results. The purpose is to cross-check direct children when the filter does not exclude standard entries. To display child names like `uid=lan`, parse the DNs in the output; do not assume `dn: ...` lines match elements returned by `LdapTemplate.list(...)` verbatim.

## 11. Self-Check Exercise

Suppose the tree is:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=hoa
│   ├── ou=interns
│   │   └── uid=bao
│   └── uid=long
└── ou=groups
    └── cn=editors
```

The application configures `ContextSource.base = "dc=example,dc=org"` and has read access to all entries.

**Questions:**

1. Which child names can `ldapTemplate.list("ou=people")` return?
2. Why is `uid=bao` absent from Question 1's results?
3. To list specifically the children of `ou=interns`, what base should be passed to `list`?
4. If `getName()` returns `uid=hoa` with `isRelative() == true`, what relative DN must be passed to `lookup`?
5. When the UI needs `cn` and `mail` for direct child users, is `list` or `search` more suitable?
6. Is `NameClassPair.getClassName()` the LDAP `objectClass` attribute?
7. Why is `split(",")` unreliable for extracting RDNs from an arbitrary DN?
8. If `list("ou=unknown")` returns an empty list, can you conclude the OU definitely exists with zero children?

**Answers:**

1. The name set contains `uid=hoa`, `ou=interns`, and `uid=long`; order is not guaranteed.
2. Bao is a **grandchild** of people, located under the interns OU. `list` does not traverse recursively.
3. `ou=interns,ou=people`, relative to the `dc=example,dc=org` base context.
4. `uid=hoa,ou=people`; attach the child RDN to the proper parent branch before lookup.
5. One-level `search` with a user filter and `cn`/`mail` projection is more suitable, avoiding listing and then looking up each entry.
6. No. `getClassName()` is JNDI object type info; LDAP `objectClass` is an attribute on the entry.
7. An RDN can contain escaped commas or multiple attribute–value pairs; use `LdapName` to parse accurately.
8. No. Per the API, some `NameNotFoundException` errors during `list` may be interpreted as no results; verify the base separately if existence is required.

## 12. Summary and References

`LdapTemplate.list(base)` lists **the names of direct child entries** under a base, excluding the base itself and without descending to grandchildren. `NameClassPair` lets you read names and JNDI class metadata; `listBindings` can provide bound objects, yet **should not replace one-level search** when filtering by attributes or fetching multiple LDAP attributes.

To use child names properly, distinguish returned RDNs from relative template DNs and full server DNs; check `isRelative()`, prefer `LdapName`/`LdapNameBuilder`, and never assume every provider supports `getNameInNamespace()`. For many entries, choose an appropriate filter/scope/projection to avoid N+1 lookups, while enforcing TLS, ACLs, and operational limits.

References:

- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `list`, `listBindings`, `search` overloads, and resource handling.
- [Spring LDAP — NameClassPairMapper API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/NameClassPairMapper.html): mapping contract for `NameClassPair`.
- [JNDI — Context API (Java 17)](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/Context.html): `list` and `listBindings`.
- [JNDI — NameClassPair API (Java 17)](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/NameClassPair.html): `getName`, `isRelative`, `getNameInNamespace`.
- [RFC 4514 — LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN formatting and RDN escaping.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): entries, searches, and search scopes.
