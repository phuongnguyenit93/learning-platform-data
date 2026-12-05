# Renaming an Entry with a New RDN in Spring LDAP

In LDAP, an entry's name is defined by its **Distinguished Name (DN)**. When renaming a group from `backend-readers` to `api-readers`, an application cannot simply update a display field and assume the entry has been renamed: the naming part of the DN must change as well. With **Spring LDAP**, `LdapTemplate.rename(...)` performs the DN rename operation through the directory service.

This lesson focuses on **renaming with a new RDN while keeping the same parent branch**. From there, you will learn how to identify the RDN, construct valid DNs using `LdapNameBuilder`, invoke `LdapTemplate.rename`, verify the result, and handle common issues before exploring *move* operations across branches.

## 1. DN, RDN, and an Entry's Name

Consider the following LDAP group:

```ldif
dn: cn=backend-readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend-readers
member: uid=lan,ou=people,dc=example,dc=org
```

There are two parts of a DN to distinguish:

| Component | Value in example | Role |
| --- | --- | --- |
| **RDN (Relative Distinguished Name)** | `cn=backend-readers` | Identifies the entry within its immediate parent branch. |
| **Parent DN** | `ou=groups,dc=example,dc=org` | The container holding the entry. |
| **Full DN** | `cn=backend-readers,ou=groups,dc=example,dc=org` | The entry's address in the LDAP tree. |

When changing the RDN from `cn=backend-readers` to `cn=api-readers` while keeping `ou=groups`, the entry gets a new DN:

```text
Before: cn=backend-readers,ou=groups,dc=example,dc=org
After:  cn=api-readers,ou=groups,dc=example,dc=org
```

This is a **rename within the same parent**. The entry is not recreated in a different location and then deleted from the old one; the server processes the rename request via the LDAP **Modify DN** operation (also called *Modify RDN* in some documentation). Whether it succeeds also depends on permissions and directory server policies.

### How Does Changing an RDN Differ from Modifying Attributes?

- **Modifying attributes**: `LdapTemplate.modifyAttributes(...)` is used when you want to change an entry's data, such as `description`, while keeping the same DN.
- **Changing the RDN**: `LdapTemplate.rename(oldDn, newDn)` is used when the entry's identifier within the LDAP tree changes.
- **Moving**: also uses the Modify DN operation, but `newDn` resides under a different parent. Moving entries across branches may be separately restricted by the server, ACLs, or directory structure.

For example, changing `description` to `"API Operations Team"` does not change `cn=backend-readers` in the DN. Conversely, changing the RDN to `cn=api-readers` changes the lookup address of the entry.

## 2. How LDAP Modify DN Works

In the LDAP model, a Modify DN request specifies the **current DN** and the **new RDN**; when relocation is needed, the request can also specify a new parent. The operation also includes a `deleteOldRDN` flag that determines whether the attribute value previously used in the old RDN is deleted or retained if the schema and policy allow it.

For example:

```text
old DN : cn=backend-readers,ou=groups,dc=example,dc=org
new RDN: cn=api-readers
parent : ou=groups,dc=example,dc=org  (unchanged)
```

After renaming, **the RDN in the DN is guaranteed to be the new name if the operation succeeds**. Regarding the entry's attribute values:

- The server ensures that the value corresponding to the new RDN is handled according to Modify DN rules.
- The old RDN value may be removed or retained depending on the `deleteOldRDN` flag, API configuration, and schema rules.
- Attributes not participating in the RDN, such as `description`, do not automatically change just because the DN changed.

Therefore, when business logic requires `cn` to hold only a single value, **re-read the `cn` attribute after renaming** to confirm the actual behavior of your LDAP system. Do not assume every directory server handles retaining old values in the same way.

> **Scope:** An RDN can contain multiple components, such as `cn=Lan+uid=lan`. This lesson uses a single-valued RDN `cn=...` to illustrate the basic workflow.

## 3. Renaming with `LdapTemplate.rename`

Assume `ContextSource` is configured with the base DN `dc=example,dc=org`, an `LdapTemplate` bean is initialized, and the bind account has permission to rename group entries. The two DNs passed to `LdapTemplate` below are **DNs relative to the configured base DN**.

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class GroupRenameService {
    private final LdapTemplate ldapTemplate;

    public GroupRenameService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void renameGroup(String oldCn, String newCn) {
        if (oldCn == null || oldCn.isBlank()
                || newCn == null || newCn.isBlank()) {
            throw new IllegalArgumentException("Group name must not be blank");
        }

        Name oldDn = LdapNameBuilder.newInstance()
                .add("ou", "groups")
                .add("cn", oldCn)
                .build();

        Name newDn = LdapNameBuilder.newInstance()
                .add("ou", "groups")
                .add("cn", newCn)
                .build();

        ldapTemplate.rename(oldDn, newDn);
    }
}
```

Usage:

```java
GroupRenameService service = new GroupRenameService(ldapTemplate);
service.renameGroup("backend-readers", "api-readers");
```

If the entry exists and the server accepts the operation, the DN changes from:

```text
cn=backend-readers,ou=groups,dc=example,dc=org
```

to:

```text
cn=api-readers,ou=groups,dc=example,dc=org
```

**Notable points in the code:**

1. `LdapNameBuilder` assembles DN components with valid LDAP syntax and escapes special characters in the `cn` value (such as commas or plus signs). Avoid manually concatenating DN strings from user input.
2. Both `oldDn` and `newDn` keep `ou=groups`; therefore, this is an RDN rename, not moving the group to another organizational unit.
3. `rename` does not return the renamed entry. If the server rejects the request, Spring LDAP translates the JNDI/LDAP error into an appropriate `DataAccessException`; the application should handle it according to business requirements.
4. The example uses `String.isBlank()` from Java 11. If the project targets an older Java version, replace it with a `trim().isEmpty()` check after ruling out `null`.

Do not include `dc=example,dc=org` in `oldDn` or `newDn` again if `ContextSource` already configures that base DN. If the application does not configure a base DN, build the full DN according to your actual `ContextSource` setup.

## 4. Verifying the Entry After Changing the RDN

A successful `rename` call indicates that the server accepted the request. If the application still needs to use the entry under its new name, you should inspect the new DN and its related attributes.

You can add the following method to `GroupRenameService`:

```java
import java.util.Arrays;
import org.springframework.ldap.core.DirContextOperations;

public void printRenamedGroup(String newCn) {
    Name newDn = LdapNameBuilder.newInstance()
            .add("ou", "groups")
            .add("cn", newCn)
            .build();

    DirContextOperations entry = ldapTemplate.lookupContext(newDn);

    String[] cnValues = entry.getStringAttributes("cn");
    String[] members = entry.getStringAttributes("member");

    System.out.println("New DN: " + newDn);
    System.out.println("CN: " + Arrays.toString(cnValues));
    System.out.println("Number of returned members: "
            + (members == null ? 0 : members.length));
}
```

Compare against the initial data:

| What to verify | Expected result |
| --- | --- |
| Look up `cn=api-readers,ou=groups,...` | Entry is found under the new DN. |
| Look up `cn=backend-readers,ou=groups,...` | Typically the entry is no longer found at the old DN, unless the server uses aliases or custom mapping mechanisms. |
| `cn` attribute | Contains the value matching the new RDN; may still retain the old value depending on `deleteOldRDN` behavior and schema. |
| `member` attribute | Still contains the group members if the operation only changed the RDN and the server applies no additional rules. |

If you only want to verify existence, look up the new DN or use the corresponding existence check on `LdapTemplate`. Do not catch an exception from looking up the old DN and treat that as sole proof of success: the application could be experiencing access permission or connectivity issues.

## 5. Errors and Constraints to Plan For

| Scenario | What to check |
| --- | --- |
| **Old DN does not exist** | Base DN, parent OU, RDN string, and actual entry name; typically throws an object-not-found error. |
| **New DN already exists** | LDAP cannot have two entries with the same DN; choose another name or notify the user of a duplicate name. |
| **Insufficient permissions** | The bind account may be able to read groups but not rename them; check ACLs for Modify DN operations rather than escalating privileges. |
| **New RDN violates schema** | Check the attribute type used in the RDN, allowed values, and object class constraints. |
| **Cannot rename an entry with children** | Some servers restrict operations on subtrees; check server policies and DN relationships of child entries. |
| **Applications still use the old DN** | Update configurations, caches, mappings, or external references storing the DN; if the server supports referential integrity, confirm its update scope. |
| **Retrying requests after a timeout** | Check the state of both the old and new DNs before retrying; a network error response does not prove the server failed to execute the operation. |

Changing an RDN **does not mean** every place referencing that DN will be automatically updated. For instance, an ACL, integration configuration, or another group's `member` attribute might still store the old DN. Automatic reference updates depend on server-specific mechanisms and may need to be a separate business step.

### Error-Handling Principles in Applications

At the UI or API layer, respond according to the specific cause: group not found, new name already in use, caller lacks permission, or system error. Log enough information for diagnostics while avoiding logging bind passwords and sensitive LDAP data. Connections to the directory should be protected with LDAPS or StartTLS per deployment configuration.

If the rename workflow also updates another database or multiple LDAP entries, do not assume `ldapTemplate.rename` forms a shared transaction across those systems. Design an explicit recovery or synchronization mechanism when subsequent steps fail.

## 6. Practice Exercise

**Context:** The directory has a group `cn=backend-readers,ou=groups,dc=example,dc=org` with one member `uid=lan,ou=people,dc=example,dc=org`. The connection account has permission to rename groups.

1. Look up the group by its old DN and record the `cn` and `member` values before making changes.
2. Call `renameGroup("backend-readers", "api-readers")`.
3. Look up the new DN; inspect `cn` and compare the set of DNs in `member` with the values before renaming.
4. Try renaming to a `cn` already used by another entry; observe how the API reports the error and ensure the original group remains accessible.
5. In a suitable test environment, rename `api-readers` back to `backend-readers` to restore the initial state.

**Reflection Questions:**

- Why is calling `modifyAttributes` to change `cn` insufficient to conclude that the DN has also changed?
- With `ContextSource` configured with base `dc=example,dc=org`, which DNs must be passed to `rename`?
- Why is it necessary to check systems storing the old DN after renaming?
- If there are two `cn` values after renaming, how might the `deleteOldRDN` mechanism be involved?

## Key Takeaways

- **RDN rename** changes an entry's identifying component within the same parent branch; fundamentally, it is an LDAP Modify DN operation.
- In Spring LDAP, use **`ldapTemplate.rename(oldDn, newDn)`** with both DNs constructed and specified relative to the appropriate base DN.
- Verify the entry under the **new DN**, the RDN attribute values, and any DN references used by other systems.
- Renaming is a write operation that can be rejected by ACLs, schema rules, DN conflicts, or directory policies; handle errors and retries based on actual state.

## References

- [Spring LDAP Reference — Basic Usage of LdapTemplate](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html)
- [Spring LDAP Javadoc — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol, Modify DN Operation](https://www.rfc-editor.org/rfc/rfc4511#section-4.9)
- [Spring LDAP Reference — Dynamically Building Distinguished Names](https://docs.spring.io/spring-ldap/reference/basic-configuration.html)
