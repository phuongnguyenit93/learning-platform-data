# Checking for Conflicts When the Destination DN Already Exists in Spring LDAP

In a system managing users or groups with **Spring LDAP**, renaming an entry usually means changing its **Distinguished Name (DN)**. What happens if the new DN is already used by another entry? For instance, an application wants to rename `cn=legacy-readers` to `cn=platform-readers`, yet the `platform-readers` group already exists. This is a **destination DN conflict**: LDAP must not arbitrarily overwrite the entry at the target name.

This lesson belongs to the **Rename and Move** section and focuses on detecting conflicts prior to the operation, handling real errors from `LdapTemplate.rename()`, understanding the limits of pre-checks, and designing safe responses when multiple requests run concurrently. The examples assume the application has configured `ContextSource`, appropriate LDAP permissions, and a secure connection via LDAPS or StartTLS per deployment environment.

## 1. Understanding the Destination DN and Conflict Conditions

Suppose the directory contains two entries:

```ldif
dn: cn=legacy-readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: legacy-readers
member: uid=lan,ou=people,dc=example,dc=org

dn: cn=platform-readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: platform-readers
member: uid=minh,ou=people,dc=example,dc=org
```

The application requests:

```text
Source DN     : cn=legacy-readers,ou=groups,dc=example,dc=org
Destination DN: cn=platform-readers,ou=groups,dc=example,dc=org
```

In this case, `cn=platform-readers,ou=groups,dc=example,dc=org` already identifies an existing entry. The LDAP server must reject the DN change if the result would produce two entries with the same DN.

**Conflicts are evaluated across the entire DN**, not solely by the `cn` string:

| Request | Is there a destination DN conflict? | Explanation |
| --- | --- | --- |
| Rename to `cn=platform-readers,ou=groups,...` when this DN already exists | **Yes** | Two entries would collide on the same full DN. |
| Rename to `cn=platform-readers,ou=archive,...` when that DN does not exist | **No DN collision** | Same RDN under a different parent; the move may still be blocked by ACLs, schema, or other policies. |
| Rename `legacy-readers` to `legacy-readers` itself | **Not a conflict with another entry** | Source and destination DNs are identical; treat as a no-op request. |
| Rename to a non-existent DN, without rename permission | **Not a conflict** | This is an access-rights error and must be handled separately. |

Having duplicate `cn` values across different branches does not equate to a DN conflict. Some applications enforce a **custom business rule** requiring group names to be unique across the whole directory; in that case, perform additional checks at the business layer. LDAP only enforces uniqueness of the **full DN**.

## 2. LDAP Response When the Destination DN Already Exists

`LdapTemplate.rename(oldDn, newDn)` invokes the directory's DN-change operation (LDAP **Modify DN**). Under RFC 4511, the server can return:

```text
LDAP resultCode: 68
LDAP result name: entryAlreadyExists
Meaning: an entry at the destination DN already exists
```

Along the path from the server to the Java application:

1. The LDAP server evaluates the DN-change request and returns `entryAlreadyExists (68)` if the target already holds an entry.
2. The JNDI LDAP provider typically maps code 68 to `javax.naming.NameAlreadyBoundException`.
3. Spring LDAP translates the corresponding JNDI exception into `org.springframework.ldap.NameAlreadyBoundException` (a runtime exception), allowing the application to catch conflicts specifically.

Thus, encountering code 68 **never means the source entry was renamed successfully**; you must report that the target name is already in use. Nor should you call `unbind()` or `rebind()` on the destination DN as a way to "resolve the conflict": those operations could delete or replace an entry unrelated to the rename request.

> **Distinguishing exceptions:** Java documentation and RFCs map `entryAlreadyExists (68)` to `NameAlreadyBoundException`; `LdapOperations.rename` Javadoc also mentions `ContextNotEmptyException` when the new DN is already bound. However, `ContextNotEmptyException` is also associated with *non-leaf* scenarios (e.g., when a server rejects operations on an entry with children), so **do not automatically treat every `ContextNotEmptyException` as a duplicate DN**. Inspect the actual server response or verify the destination DN before classifying the error.

The following errors must be distinguished:

| Scenario | Common LDAP result code | Handling approach |
| --- | --- | --- |
| Destination DN already exists | `entryAlreadyExists (68)` | Report conflict and ask for another DN. |
| Source DN or required parent does not exist | `noSuchObject (32)` | Check source DN, parent, and base DN. |
| Account lacks permissions | `insufficientAccessRights (50)` | Reject and inspect ACLs; do not treat as a conflict. |
| Name violates naming policy | `namingViolation (64)` | Check RDN, schema, and server policy. |
| Server does not support/forbids operation in this context | May be `unwillingToPerform (53)` or another code | Inspect server diagnostics; do not lump into duplicate-name errors. |

LDAP providers and servers may return varying messages or exceptions. When classifying errors, rely on **reliable result codes and exception types**, avoiding string checks on error messages like `contains("already exists")` because wording or language may vary.

## 3. Checking the Destination DN Before Renaming

A preflight check lets the UI warn early that the chosen name is already in use. With `LdapTemplate`, you can look up the destination DN directly:

```java
import javax.naming.Name;

import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.LdapTemplate;

public final class LdapDnChecker {
    private final LdapTemplate ldapTemplate;

    public LdapDnChecker(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean isVisibleAt(Name dn) {
        try {
            ldapTemplate.lookup(dn);
            return true;
        } catch (NameNotFoundException ex) {
            return false;
        }
    }
}
```

The method name `isVisibleAt` is intentional: a successful lookup proves the entry **is visible under the current permissions and query**. When lookup throws `NameNotFoundException`, on directories whose ACLs hide entries, that result still does not guarantee the name is truly available. Other exceptions such as connection loss, invalid credentials, or insufficient permissions must propagate for handling rather than being treated as "destination DN does not exist."

To ensure you check the right entry, build a **DN relative to the configured base DN**. For example, with `ContextSource` base `dc=example,dc=org`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name newDn = LdapNameBuilder.newInstance()
        .add("ou", "groups")
        .add("cn", "platform-readers")
        .build();

boolean visible = new LdapDnChecker(ldapTemplate).isVisibleAt(newDn);
```

The `newDn` value corresponds to the full DN `cn=platform-readers,ou=groups,dc=example,dc=org`. `LdapNameBuilder` handles syntax and escapes special characters in name values, avoiding direct string concatenation from user input.

**Important limitation:** Observing `isVisibleAt(newDn) == false` does not guarantee `rename` will succeed. Between the two calls, another request may create or rename an entry to the same destination DN.

## 4. Handling Conflicts Properly at the Rename Operation

Let us build a service that performs two layers of checks:

1. **Preflight check** to give early feedback when the destination DN is currently present.
2. **Catch `NameAlreadyBoundException` directly on rename** because only the server holds final authority at write time.

Example ready to drop into a Spring project with `LdapTemplate` configured:

```java
import javax.naming.Name;

import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class SafeGroupRenameService {
    public enum RenameResult {
        RENAMED,
        UNCHANGED,
        TARGET_EXISTS
    }

    private final LdapTemplate ldapTemplate;

    public SafeGroupRenameService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public RenameResult renameGroup(String oldCn, String newCn) {
        if (oldCn == null || oldCn.isBlank()
                || newCn == null || newCn.isBlank()) {
            throw new IllegalArgumentException("Group name must not be blank");
        }

        Name oldDn = groupDn(oldCn);
        Name newDn = groupDn(newCn);

        // Renaming to the same DN: no need to call the server.
        if (oldDn.equals(newDn)) {
            return RenameResult.UNCHANGED;
        }

        // Helps the UI detect duplicate names early.
        if (targetVisible(newDn)) {
            return RenameResult.TARGET_EXISTS;
        }

        try {
            // The final decision always belongs to the LDAP server.
            ldapTemplate.rename(oldDn, newDn);
            return RenameResult.RENAMED;
        } catch (NameAlreadyBoundException ex) {
            // Another request may have claimed the destination DN after the lookup.
            return RenameResult.TARGET_EXISTS;
        }
    }

    private boolean targetVisible(Name dn) {
        try {
            ldapTemplate.lookup(dn);
            return true;
        } catch (NameNotFoundException ex) {
            return false;
        }
    }

    private Name groupDn(String cn) {
        // These DNs are relative to base dc=example,dc=org.
        return LdapNameBuilder.newInstance()
                .add("ou", "groups")
                .add("cn", cn)
                .build();
    }
}
```

Example usage:

```java
SafeGroupRenameService service =
        new SafeGroupRenameService(ldapTemplate);

SafeGroupRenameService.RenameResult result =
        service.renameGroup("legacy-readers", "platform-readers");

switch (result) {
    case RENAMED:
        System.out.println("DN renamed successfully");
        break;
    case UNCHANGED:
        System.out.println("DN unchanged");
        break;
    case TARGET_EXISTS:
        System.out.println("Destination group name is already in use");
        break;
}
```

The code uses `String.isBlank()`, requiring Java 11+. If you only need to **execute the rename and report conflicts**, you can omit the `targetVisible(newDn)` step to save one LDAP round-trip; even then, you must still catch `NameAlreadyBoundException`:

```java
try {
    ldapTemplate.rename(oldDn, newDn);
} catch (NameAlreadyBoundException ex) {
    // Return business error "destination already exists".
}
```

This shortened snippet assumes `oldDn` and `newDn` are already validly constructed. If an error other than `NameAlreadyBoundException` occurs, let it flow into the appropriate error-handling path; **do not return `TARGET_EXISTS` for all exceptions**.

## 5. Race Conditions: Conflicts Can Still Happen After Checking

Suppose administrators A and B simultaneously want to claim the DN `cn=platform-readers,ou=groups,...`:

```text
Time       | Administrator A                  | Administrator B
-----------|----------------------------------|-------------------------------
T1         | Lookup target DN -> not found    |
T2         |                                  | Create entry at target DN -> succeeds
T3         | Call rename to target DN         |
T4         | Receives entryAlreadyExists (68) |
```

This is a **time-of-check to time-of-use (TOCTOU)** issue: state can change between reading and writing. A prior lookup cannot "reserve" a name in LDAP. An in-memory lock inside a single application instance also cannot stop other users or applications from writing directly to the directory.

Therefore:

- A preflight lookup is suitable for improving **user experience**, not as a consistency guarantee.
- The `rename` call and the server's response are the **decision point** for whether the name change succeeds.
- Upon receiving a conflict, return a clear result; never automatically delete the entry at the destination DN or silently pick a new name.
- If a naming rule stricter than DN scope must be enforced, coordinate it at the service managing business identities/names while still handling directory-level conflicts.

## 6. Handling Ambiguous Errors and Retries

In production systems, not every error during `rename` reveals the final outcome. For instance, the server may have completed the rename successfully while the connection dropped before the application received the response.

| Observation | What can be concluded? | Recommended handling |
| --- | --- | --- |
| `rename` returns normally | Command was accepted by the server; succeeded per API response. | Look up the new DN if business logic needs to verify state/attributes. |
| `NameAlreadyBoundException` | Evidence of a DN conflict at execution time. | Report conflict; keep the target entry intact. |
| `NameNotFoundException` | Not sufficient to claim destination DN collided. | Check source DN, target parent, and base DN. |
| Communication error or timeout | **Unknown** whether the server completed the operation. | Re-read state once connectivity stabilizes before retrying. |
| Lookup reports permission error | Cannot conclude whether the entry exists. | Preserve the access-rights error cause; do not infer the DN is free. |

For timeouts after a rename, you can inspect both `oldDn` and `newDn`:

- **Only old DN found:** The rename likely did not happen, though concurrent operations should still be evaluated before retrying.
- **Only new DN found:** The rename may have succeeded; verify it is indeed the source entry using a stable identifier attribute if provided by the server (such as `entryUUID` on some LDAP servers or `objectGUID` in Active Directory).
- **Both DNs found:** Another entry may already occupy the destination DN; do not assume success.
- **Neither DN found:** Check permissions, parent, replication, and connectivity; do not guess or automatically create a new entry.

**Do not rely on `cn` to confirm two entries are the same object**, since `cn` may change during a rename. Likewise, not all servers expose `entryUUID` or `objectGUID` under the same query mechanism; the application must select a stable attribute compatible with the directory in use.

## 7. Testing Workflow Against a Test Directory

Use an LDAP test environment with the minimum permissions needed to create and rename groups. Assume `ContextSource` points to base `dc=example,dc=org` and two entries `legacy-readers` and `platform-readers` already exist.

1. Look up both DNs before renaming and record `cn` and `member` of each entry.
2. Call `renameGroup("legacy-readers", "platform-readers")`. Expect `TARGET_EXISTS`; both entries remain accessible at their original DNs and no data is overwritten.
3. Call `renameGroup("legacy-readers", "new-readers")` when `new-readers` does not exist. Expect `RENAMED`; verify `new-readers` appears and the source entry is no longer at the old DN.
4. Call `renameGroup("new-readers", "new-readers")`. Expect `UNCHANGED` with no LDAP rename command issued.
5. Simulate two competing actors targeting the same destination DN: one creates/renames first successfully, the other receives a conflict. You can interleave the lookup and write steps; **never treat the pre-check as an exclusive lock**.
6. Also test insufficient permissions, non-existent source DN, and dropped connections; ensure none are misclassified as `TARGET_EXISTS`.

Example LDAP operation sequence illustrating a rename request at the protocol level (LDIF change record):

```ldif
dn: cn=legacy-readers,ou=groups,dc=example,dc=org
changetype: modrdn
newrdn: cn=platform-readers
deleteoldrdn: 1
```

If an entry already exists at the destination DN, the server typically rejects the request with `entryAlreadyExists (68)`. `deleteoldrdn: 1` specifies how to handle the old RDN value if the rename succeeds; it is **not** an option to overwrite the destination DN.

## 8. Self-Check Questions

1. Why do `cn=platform-readers,ou=groups,...` and `cn=platform-readers,ou=archive,...` not collide on DN?
2. If looking up the destination DN throws `NameNotFoundException`, why must you still catch `NameAlreadyBoundException` on `rename`?
3. What error does LDAP result code `68` represent? How does it differ from `32` and `50`?
4. Why must you not call `rebind(newDn, ...)` to resolve a conflict?
5. After a rename times out, what must be verified before retrying?

**Key takeaway:** Checking the destination DN enables early feedback, yet never replaces the LDAP server's consistency enforcement. With Spring LDAP, construct DNs accurately, handle `NameAlreadyBoundException` from `LdapTemplate.rename()`, keep duplicate-DN errors distinct from permission, missing-entry, and connection errors, and never overwrite data belonging to an entry already occupying the destination DN.

## References

- [RFC 4511 — LDAPv3: Modify DN and result codes](https://www.rfc-editor.org/rfc/rfc4511.html)
- [Spring LDAP Javadoc — LdapOperations](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring LDAP Javadoc — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP Javadoc — NameAlreadyBoundException](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/NameAlreadyBoundException.html)
- [Oracle JNDI — How LDAP Error Codes Map to JNDI Exceptions](https://docs.oracle.com/javase/tutorial/jndi/ldap/exceptions.html)
