# Keeping or Removing the Old RDN Value When Renaming and Moving in Spring LDAP

When renaming an LDAP entry from `uid=an,ou=people,dc=example,dc=org` to `uid=an2,ou=people,dc=example,dc=org`, an important question arises: **does the `uid: an` value remain in the entry after the rename?** The answer is tied to the **`deleteOldRDN`** flag of the LDAP **Modify DN** operation. In environments with user accounts, groups, and synchronization systems, this choice can directly affect lookups by the old UID, login identities, reference data, and naming allocation rules.

This lesson belongs to the **Rename and Move** chapter of SPRING_LDAP. We will distinguish the **old DN** from the **attribute value in the old RDN**, examine the `deleteOldRDN=true/false` flag, `LdapTemplate.rename(...)`, how to configure and verify JNDI provider behavior, schema constraints, ACLs, conflict handling, and testing on a lab LDAP server. These principles also apply when using `LdapClient`, ODM, or other LDAP APIs because the server still enforces Modify DN semantics.

## 1. DN, RDN, and Attribute Value Are Not the Same Thing

Suppose an LDAP server has the following directory tree (*DIT*):

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   └── uid=binh
├── ou=contractors
├── ou=groups
│   └── cn=developers
└── ou=services
    └── cn=app-editor
~~~

Entry for An:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
mail: an@example.org
~~~

There are three distinct concepts:

| Concept | Illustrative value | Role |
| --- | --- | --- |
| **DN** (*Distinguished Name*) | `uid=an,ou=people,dc=example,dc=org` | Full name identifying the entry's position in the tree |
| **RDN** (*Relative Distinguished Name*) | `uid=an` | Naming component distinguishing the entry from siblings under the same parent |
| **RDN attribute value** | `an` in the `uid` attribute | Attribute value corresponding to the RDN component |

After changing the RDN to `uid=an2`, the new DN is `uid=an2,ou=people,dc=example,dc=org`. For the new name to be valid, the entry must have the value `uid: an2` (the server handles adding the new RDN value if needed). However, how the old `uid: an` is handled depends on `deleteOldRDN`.

**Core rule:** under both options—keeping or removing the old RDN value—**the old DN is no longer the entry's DN after a successful rename**. Keeping `uid: an` only preserves the **attribute value**; it does not create an LDAP alias or a second entry at the old DN.

## 2. What Does LDAP Modify DN Do?

The LDAP protocol describes the entry rename/move operation using a **Modify DN request**. Its main components are:

| Component | Meaning |
| --- | --- |
| `entry` | Current DN of the entry to rename or relocate |
| `newrdn` | New RDN; for example, `uid=an2` |
| **`deleteoldrdn`** | Boolean specifying whether to remove attribute values from the old RDN |
| `newSuperior` *(optional)* | DN of the new parent when moving the entry to another branch |

Conceptual example (logical representation, not formal LDIF syntax):

~~~text
entry        = uid=an,ou=people,dc=example,dc=org
newrdn       = uid=an2
deleteoldrdn = TRUE
newSuperior  = (unchanged)
~~~

If keeping the old value:

~~~text
entry        = uid=an,ou=people,dc=example,dc=org
newrdn       = uid=an2
deleteoldrdn = FALSE
newSuperior  = (unchanged)
~~~

The Modify DN command is **not equivalent** to a regular `modifyAttributes(...)` operation, nor is it `unbind(...)` to delete an entry. It changes the **name and/or location** of the entry while processing RDN values according to the protocol flag.

### Rename Diagram

~~~mermaid
flowchart TD
    A["Current entry: uid=an,ou=people"] --> B["LDAP Modify DN: newRDN=uid=an2"]
    B --> C{"deleteOldRDN?"}
    C -->|true| D["New DN: uid=an2,ou=people\nuid: an2"]
    C -->|false| E["New DN: uid=an2,ou=people\nuid: an\nuid: an2"]
    D --> F["DN uid=an,ou=people is no longer the entry's name"]
    E --> F
~~~

The diagram illustrates the simple case where there is only one value `uid: an` before the rename. Other attributes and secondary UID values, if any, must still be evaluated against the schema and server policy.

## 3. `deleteOldRDN=true`: Removing the Old RDN Value

Suppose the initial state is:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
uid: an
cn: Nguyen Van An
sn: Nguyen
~~~

Execute:

~~~text
Modify DN:
  newRDN = uid=an2
  deleteOldRDN = TRUE
~~~

Desired state after the operation succeeds:

~~~ldif
dn: uid=an2,ou=people,dc=example,dc=org
uid: an2
cn: Nguyen Van An
sn: Nguyen
~~~

The `uid: an` value is removed because it belonged to the old RDN. The `uid: an2` value is ensured for the new RDN. If an application searches for users with the filter `(uid=an)`, this entry will typically **no longer match** unless it has another old UID value.

**When should you use this?** When changing a UID means **revoking the old identifier**, and business rules require recognizing only the new ID. This is usually suitable for systems that want to avoid multiple simultaneous usernames or discontinue an old login alias.

However, you must audit systems that depend on `uid=an`: legacy applications, sync jobs, groups, reference documents, or identity management systems. Removing the old value before those consumers switch over can break lookups.

### Note When the Attribute Already Has Multiple Values

Before rename:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
uid: an
uid: employee-104
cn: Nguyen Van An
sn: Nguyen
~~~

After changing to `uid=an2` with `deleteOldRDN=true`, the `uid: an` value belonging to the old RDN is removed; **`employee-104` does not belong to the old RDN**, so it is not targeted for removal by this flag. Expected result:

~~~ldif
dn: uid=an2,ou=people,dc=example,dc=org
uid: an2
uid: employee-104
cn: Nguyen Van An
sn: Nguyen
~~~

This flag **does not delete the entire `uid` attribute**. It only governs the values specified by the old RDN; other values are not automatically removed.

## 4. `deleteOldRDN=false`: Keeping the Old RDN Value as an Attribute Value

Starting from the same entry:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
uid: an
cn: Nguyen Van An
sn: Nguyen
~~~

Execute Modify DN with `newRDN=uid=an2`, `deleteOldRDN=false`. Desired state:

~~~ldif
dn: uid=an2,ou=people,dc=example,dc=org
uid: an
uid: an2
cn: Nguyen Van An
sn: Nguyen
~~~

Key points:

- **The current DN** is `uid=an2,ou=people,dc=example,dc=org`.
- **The old UID value** `an` remains in the `uid` attribute.
- Search filter `(uid=an)` **can still return the new entry**, if the server permits searching and the UID matching rule considers the value a match.
- **Looking up the old DN** `uid=an,ou=people,...` does not work automatically. Keeping the attribute value does not create a referral, alias entry, or old-name redirect.

**When should you use this?** When an application intentionally retains the old UID as an additional lookup value or requires a transition period during identity synchronization. However, do not use this flag simply to "be safer" without understanding the consequences: it can leave behind an identifier that was supposed to be revoked.

### Risks in Login Flows

If the authentication mechanism searches for a user's DN using the filter `(uid=<username>)` before binding with a password, keeping `uid: an` can allow the old username to still resolve to the same entry. **This does not automatically mean login will succeed**, as that still depends on authentication policies; however, it can preserve a lookup path that the business intended to retire.

If the security requirement states that "after changing a username, the old username is no longer valid," you must test the **actual login flow**, not just verify that the DN changed.

## 5. Comparison Table: Keeping vs. Removing the Old RDN Value

| Result after renaming `uid=an` to `uid=an2` | `deleteOldRDN=true` | `deleteOldRDN=false` |
| --- | --- | --- |
| Current DN | `uid=an2,ou=people,...` | `uid=an2,ou=people,...` |
| Does the old DN remain the entry's DN? | **No** | **No** |
| Value `uid: an2` | Present | Present |
| Original value `uid: an` | Removed, if not in the new RDN | Kept |
| Other UID values outside the old RDN | Not automatically removed | Not automatically removed |
| Search `(uid=an)` | Typically no longer matches after rename | Can continue to match |
| Direct lookup of the old DN | Not automatically preserved | Not automatically preserved |
| Does it replace an alias/redirect mechanism? | No | No |
| Need to consider schema and ACLs? | Yes | Yes |
| Can it affect login or synchronization? | Yes | Yes |

**Bottom line:** `deleteOldRDN` determines the **fate of the attribute value in the old RDN**, not whether to keep **the entry at the old DN**.

## 6. An RDN Can Consist of Multiple Attribute-Value Assertions (AVAs)

Many examples use a single-valued RDN like `uid=an`, but LDAP allows multi-valued RDNs, such as:

~~~text
cn=An Nguyen+uid=an,ou=people,dc=example,dc=org
~~~

In Modify DN, the server must process the set of values in the old RDN and the new RDN according to protocol semantics. If `deleteOldRDN=true`, the corresponding old values are removed **except those that also appear in the new RDN**. With `false`, the old values are retained.

Do not write custom code to split RDNs using `split("+")` or `split(",")`: plus signs and commas can appear inside **escaped values**. Use a parser/builder that understands LDAP DN syntax.

Illustrative example of RDN sets:

~~~text
Old RDN: cn=An Nguyen+uid=an
New RDN: cn=Nguyen An+uid=an2

deleteOldRDN=true:
- Old CN and UID values in the RDN are removed if they are no longer in the new RDN.
- New RDN values are added if needed.
- Attribute values not belonging to the old RDN are not targeted by this flag.
~~~

How the server executes this can be constrained by attribute syntax, matching rules, modification permissions, and object classes. In production, multi-valued RDNs should be explicitly tested because many administrative tools typically only use simple RDNs.

## 7. Schema Can Make Keeping or Removing Invalid

`deleteOldRDN=false` does not guarantee that every rename will succeed. If the attribute used in the RDN is declared **`SINGLE-VALUE`**, keeping the old value while adding a new value for the **same attribute** can violate the schema.

Hypothetical example where `employeeKey` is `SINGLE-VALUE`:

~~~text
Before: employeeKey=E104
Intended after: employeeKey=E105
deleteOldRDN=false => need to keep E104 and add E105
=> may violate SINGLE-VALUE
~~~

Conversely, `deleteOldRDN=true` also requires care. If the RDN changes **attribute type** from `cn=...` to `uid=...` and removing the `cn` value eliminates the last `cn` value, the entry may violate the MUST requirement of `person`/`inetOrgPerson`.

| Scenario | Risk |
| --- | --- |
| Keeping two values in a SINGLE-VALUE attribute | `constraintViolation (19)` or schema error |
| Removing the last `cn` value of a `person` entry | `objectClassViolation (65)` |
| New RDN uses an attribute not allowed by the object class | Schema error |
| New RDN contains a value with invalid syntax | `invalidDNSyntax (34)` or `invalidAttributeSyntax (21)` |
| Renaming to an already existing DN | `entryAlreadyExists (68)` |
| Missing rename/move/modify-name permissions | `insufficientAccessRights (50)` |

**Do not fix schema errors by silently flipping the flag.** Understand the business purpose, object class requirements, and actual data constraints. If the business requires two identifiers while the attribute is `SINGLE-VALUE`, you may need to use another alias attribute permitted by the schema instead of trying to keep both under the same attribute.

## 8. Spring LDAP: `LdapTemplate.rename(...)` and the deleteOldRDN Flag

Spring LDAP provides `LdapTemplate.rename(oldDn, newDn)` to rename or move entries under the JNDI model. Conceptually, it uses the JNDI provider's rename capability; this API **does not have a Boolean `deleteOldRDN` parameter in standard calls**.

Assuming `ContextSource.base=dc=example,dc=org`:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class DirectoryRenameService {

    private final LdapTemplate ldapTemplate;

    public DirectoryRenameService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void renameUid(String oldUid, String newUid) {
        Name oldDn = personDn(oldUid);
        Name newDn = personDn(newUid);

        ldapTemplate.rename(oldDn, newDn);
    }

    private static Name personDn(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }

        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }
}
~~~

The example uses `LdapNameBuilder` to avoid RDN escaping mistakes. Both DNs in the code are **relative to the `ContextSource` base**:

~~~text
oldDn: uid=an,ou=people
newDn: uid=an2,ou=people
ContextSource.base: dc=example,dc=org
~~~

**Question to verify before going live:** when `ldapTemplate.rename(...)` is delegated down to the JNDI provider, does the provider set `deleteOldRDN` to true or false?

Do not infer from the method name `rename` that it always keeps or always deletes the old value across every provider. This depends on the protocol message sent and the JNDI/LDAP client configuration.

### JNDI LDAP Provider Configuration

With the **standard JNDI LDAP provider on OpenJDK/Oracle JDK**, the environment property:

~~~text
java.naming.ldap.deleteRDN = true | false
~~~

is used to control the `deleteOldRDN` flag during a rename. This provider's default is typically `true`, but **do not enforce that assumption across every JNDI provider and every runtime configuration**.

When declaring an `LdapContextSource` bean manually in Spring, you can pass this property into the base environment:

~~~java
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapDirectoryConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);

        // Policy for JNDI providers supporting this property.
        // false: request keeping the old RDN attribute value after rename.
        source.setBaseEnvironmentProperties(
                Map.of("java.naming.ldap.deleteRDN", "false"));

        return source;
    }
}
~~~

Illustrative externalized configuration (never hardcode real passwords):

~~~yaml
app:
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    bind-dn: cn=app-editor,ou=services,dc=example,dc=org
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

**Important limitations of this example:**

1. The property above is a **JNDI provider mechanism**, not a standard `deleteOldRDN` parameter across all `LdapTemplate.rename(...)` overloads.
2. Setting a base environment property can affect **every rename call** using that context source, not just a single request.
3. Verify how your project's Spring LDAP/JNDI version creates contexts, preserves environment properties, and interacts with pooling.
4. Setting the property does not guarantee the server will agree to keep the old value: schema, ACLs, and server policy still apply.
5. When using Spring Boot auto-configuration, manually declaring an `LdapContextSource` can alter which beans are auto-configured. Confirm exactly which `LdapTemplate` receives this context source.
6. If one business flow requires **true** and another requires **false** per operation, do not mutate properties on a singleton bean shared across threads. Consider a separate client/connection mechanism, an LDAP API that supports setting the flag explicitly, or an isolated, controlled configuration design; test it in practice.

Therefore, treat this configuration as an **approach for a specific provider**, not final proof. The reliable way to confirm is to rename a test entry that has an old RDN value, then **look up the new entry and read all related attribute values**.

## 9. Moving to Another OU and Its Relationship to the Old RDN

When moving an entry to a new OU, the parent name changes. For example:

~~~text
Old DN: uid=an,ou=people,dc=example,dc=org
New DN: uid=an,ou=contractors,dc=example,dc=org
~~~

The RDN in both locations **is still `uid=an`**. Because the old RDN value is also present in the new RDN, the `deleteOldRDN` flag typically **does not remove `uid: an`** in a pure OU move without an RDN change.

If moving and renaming at the same time:

~~~text
Old DN: uid=an,ou=people,dc=example,dc=org
New DN: uid=an2,ou=contractors,dc=example,dc=org
~~~

you must consider both parts:

- New parent: `ou=contractors,dc=example,dc=org`.
- New RDN: `uid=an2`.
- `deleteOldRDN` flag: whether to keep `uid: an` in the entry after the move+rename.

Spring LDAP can express this intent using the same `rename(oldDn, newDn)` method:

~~~java
Name oldDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "an")
        .build();

Name newDn = LdapNameBuilder.newInstance("ou=contractors")
        .add("uid", "an2")
        .build();

ldapTemplate.rename(oldDn, newDn);
~~~

For the move to succeed, the target OU must exist; the server must support the operation within the naming context and permission policies. Some servers restrict moves across naming contexts/DSAs or administrative boundaries. Do not assume from `rename` that every LDAP server allows moving any subtree across any suffix.

### Do Not Confuse Move with Copy

A successful rename/move **does not create a copy of the entry** remaining at the old DN. If you need to keep an access path via the old name, you must separately design a redirect/alias mechanism, application-level mapping, or data migration plan according to server capabilities. Setting `deleteOldRDN=false` **does not perform a copy**.
## 10. DN References in Groups: Keeping the Old UID Is Not Enough

Many LDAP servers store group memberships using **full DNs**:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an,ou=people,dc=example,dc=org
~~~

When renaming a user to `uid=an2,ou=people,dc=example,dc=org`, the `member` value above remains the **old DN** if the server has no automatic reference-updating mechanism. Even if `deleteOldRDN=false` keeps the `uid: an` attribute, it **does not automatically replace** `member: uid=an,...` with `member: uid=an2,...`.

Depending on the directory, reference management may belong to:

- A server-configured **referential integrity** plugin/mechanism.
- A workflow updating the `member` attribute or other DN-referencing attributes.
- The organization's synchronization/group-management service.
- A policy denying or restricting DN changes in certain branches.

Do not assume `memberOf` on a user entry can be edited directly by a client: on many servers it is a derived attribute. Verify the actual schema and group mechanism.

**Important lesson:** the old RDN value and old DN references are two independent concerns. To transition without breaking group relationships, check **both old UID search filters and places storing the old DN**.

### Other Systems That May Depend on DNs

Besides LDAP groups, DNs may be stored in manager tables, permission caches, application databases, access policies, configuration files, sync queues, or third-party integrations. For large systems, using an **immutable business identifier** to link data is usually safer than treating the DN as a permanent key.

## 11. Choosing to Keep or Remove Based on Business Goals

| Requirement | Suitable option to consider | Additional checks needed |
| --- | --- | --- |
| Change username and **disallow the old username** | `deleteOldRDN=true` | Search by old UID, authentication, caches, and other aliases |
| Gradual transition, **keep old UID for lookups** | `deleteOldRDN=false`, if schema permits | Impact on login and timeline for revoking aliases |
| Continue direct lookup of the **old DN** | Neither flag satisfies this | Separate alias/redirect mechanism or migration |
| Only move OU, RDN unchanged | Flag typically does not delete the RDN value | Permissions on the new parent and DN references |
| RDN belongs to a `SINGLE-VALUE` attribute | Typically cannot keep both old and new values | Schema constraints |
| Change RDN type from `cn` to `uid` | Must preserve MUST `cn` attribute | May need to keep `cn` or choose another strategy |
| Two business flows need distinct true/false behavior | Separate clients/contexts or choose an API with explicit flag control | Avoid mutating a shared singleton configuration |

### Example of a Time-Bounded UID Transition

An organization wants to keep the old UID to support synchronization during a transition window:

1. Confirm that the server and schema allow the `uid` attribute to be multi-valued.
2. Rename the RDN using the verified mode that keeps the old RDN value.
3. Confirm that filters searching by both the old UID and the new UID resolve to the **exact same entry**.
4. Check whether the login mechanism inadvertently allows the old UID as a username; if disallowed, block it in the authentication policy.
5. Update DN references, caches, and related systems.
6. After the transition period ends, remove the old UID via `modifyAttributes(...)` **only after confirming it is no longer part of the current RDN**, and verify nothing still depends on it.

**Do not treat this as a single atomic transaction.** LDAP rename, group updates, cache synchronization, and external systems can succeed or fail at different times. Design recovery procedures and state observability accordingly.

## 12. Pre-Checks Before Sending Modify DN

A username-renaming service should perform the following checks:

| Check | Purpose |
| --- | --- |
| Old DN belongs to an allowed OU | Avoid accidentally renaming service accounts or out-of-scope users |
| New RDN is valid and has no DN collision | Reduce data errors and naming conflicts |
| New parent exists and is in the right administrative scope | Move to a valid location |
| Object class and attribute syntax are valid | Avoid breaking schema when keeping/removing values |
| `deleteOldRDN` policy is explicitly defined | Avoid accidentally keeping login aliases |
| List of systems referencing the old DN | Prevent broken links |
| Caller has business authorization | Prevent arbitrary rename requests |
| Service bind has rename/move ACLs | Server permits the operation at source/destination branches |
| Connection uses TLS and secrets are managed | Prevent exposing credentials |

Use `LdapNameBuilder` to construct DNs from input instead of string concatenation:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

public static Name personDn(String uid) {
    if (uid == null || uid.isBlank() || uid.length() > 64) {
        throw new IllegalArgumentException("Invalid uid");
    }
    return LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();
}
~~~

With `ContextSource.base=dc=example,dc=org`, the result from this method is a DN **relative to the base**. When searching for users by attribute, use `LdapQueryBuilder` and **filter** escaping rather than DN escaping.

**Pre-checks do not eliminate race conditions.** Between the time a client checks that the new DN does not exist and the time the server receives the rename, another process may claim that DN. The server can still return `entryAlreadyExists (68)`.

## 13. Typical Errors in Rename/Move

| Scenario | Common code or symptom | What to check |
| --- | --- | --- |
| Old DN or new parent does not exist | `noSuchObject (32)` | Actual base, OU, and RDN |
| New DN is already in use | `entryAlreadyExists (68)` | Naming conflicts and concurrent operations |
| Account lacks rename/move permissions | `insufficientAccessRights (50)` | ACLs at source/destination |
| Keeping old value violates `SINGLE-VALUE` | `constraintViolation (19)` | Naming attribute schema |
| Removing old value drops a MUST attribute | `objectClassViolation (65)` | Object class and RDN attributes |
| New RDN has invalid syntax | `invalidDNSyntax (34)` | DN builder and input data |
| Server restricts the operation | `unwillingToPerform (53)` | Server policies/capabilities |
| Move crosses unsupported boundary | `affectsMultipleDSAs (71)` | Naming contexts, DSAs |
| Subtree rename is restricted | Non-leaf error or custom policy | Child entries, server capabilities |
| Old username is still searchable | Old `uid` kept or another alias exists | Read all UIDs and test filters |
| Group still has old DN | No automatic referential integrity | Inspect `member` attribute |
| LDAP/TLS timeout | Uncertain whether rename succeeded | Check old/new DNs and entry ID before retrying |

An LDAP server may return a different code when multiple constraints are violated simultaneously. Spring LDAP translates many JNDI exceptions into framework exceptions. Do not expose raw server error messages with full internal details in public responses.

### Timeout After Rename: Outcome May Be Uncertain

If the server already performed the rename but the response was lost, calling rename again with the **old DN** may report not found. That alone **is not enough** to prove the previous request succeeded: the entry could have been renamed or deleted by another actor.

Handling procedure:

1. Look up the **old DN** and **new DN** if permitted.
2. Use an immutable identifier to verify that the entry at the new DN is the expected subject.
3. Inspect the set of RDN attributes after rename against policy.
4. Check group references and synchronized applications.
5. Only retry or reconcile after determining the actual state; avoid overwriting or accidentally renaming a different entry.

## 14. Unit Test: Verifying the DN and Invoked API

A unit test can verify that the service uses the correct relative DNs, though it cannot verify the JNDI provider's `deleteOldRDN` flag.

JUnit 5/Mockito example for `DirectoryRenameService` from section 8:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;

import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ldap.core.LdapTemplate;

class DirectoryRenameServiceTest {

    @Test
    void renameUsesRelativeNames() {
        LdapTemplate template = mock(LdapTemplate.class);
        DirectoryRenameService service = new DirectoryRenameService(template);

        service.renameUid("an", "an2");

        ArgumentCaptor<Name> oldDn = ArgumentCaptor.forClass(Name.class);
        ArgumentCaptor<Name> newDn = ArgumentCaptor.forClass(Name.class);

        verify(template).rename(oldDn.capture(), newDn.capture());

        assertEquals("uid=an,ou=people", oldDn.getValue().toString());
        assertEquals("uid=an2,ou=people", newDn.getValue().toString());
        verifyNoMoreInteractions(template);
    }
}
~~~

You should also test blank UIDs, overly long UIDs, and UIDs containing special DN characters. This test verifies that the service prepares the names correctly; it does not prove that the LDAP server grants rename permission, satisfies schema rules, or keeps/removes the RDN value in a certain way.

## 15. Integration Test: Verifying True and False

This test layer is **mandatory** if keeping the old UID matters for security or synchronization. Set up a lab LDAP server with the `inetOrgPerson` schema, `ou=people`, an account permitted to create/rename/read/delete in the test OU, and verified LDAPS/StartTLS certificates.

Initial entry:

~~~ldif
dn: uid=lab-old,ou=people,dc=lab,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lab-old
cn: Lab Person
sn: Person
mail: lab@example.org
~~~

Set up two separate runs or two test context sources:

- **Run A:** configure the provider to send `deleteOldRDN=true`.
- **Run B:** configure the provider to send `deleteOldRDN=false`.

After each run renames to `uid=lab-new,ou=people,...`:

1. Look up the new DN and read all `uid` values via `getStringAttributes("uid")`.
2. Confirm `uid: lab-new` is present.
3. For **true**, confirm `lab-old` is gone (assuming the input had only one old UID).
4. For **false**, confirm both `lab-old` and `lab-new` are present if the schema allows.
5. Look up the old DN: it should not automatically resolve to the new entry, regardless of whether the old UID remains.
6. Verify `cn`, `sn`, and `mail` were not unintentionally altered.
7. Search with filter `(uid=lab-old)` and compare the result against policy.
8. Clean up test data at the **current DN** and only delete entries created by the test.

### Post-Rename Verification Code Skeleton

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Arrays;
import java.util.List;
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class RenameStateVerifier {

    private final LdapTemplate ldapTemplate;

    public RenameStateVerifier(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void verifyUidValues(boolean keepOld) {
        Name newDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "lab-new")
                .build();

        DirContextOperations entry = ldapTemplate.lookupContext(newDn);
        String[] raw = entry.getStringAttributes("uid");
        List<String> values = raw == null ? List.of() : Arrays.asList(raw);

        assertTrue(values.contains("lab-new"));
        if (keepOld) {
            assertTrue(values.contains("lab-old"));
        } else {
            assertFalse(values.contains("lab-old"));
        }
    }
}
~~~

This is only a **helper for integration tests**; it does not configure the server, execute the rename, or perform cleanup. It must be run alongside setup/teardown and matched against the exact context source in use. Do not run both true/false runs on the same already-modified entry without reinitializing the original state.

### Testing the Move-Only Case

Move `uid=an,ou=people` to `uid=an,ou=contractors` without changing the RDN. Then verify that the DN moved, `uid: an` is still present, permissions on the destination OU are appropriate, and DN references are handled. Do not treat an OU move as a command to delete the old UID.

## 16. Practice Exercise: Predicting Outcomes

Suppose the initial entry is:

~~~text
DN:  uid=an,ou=people,dc=example,dc=org
uid: an
cn:  Nguyen Van An
sn:  Nguyen
~~~

The request is to rename it to `uid=an2,ou=people,dc=example,dc=org`.

**Questions**

1. After `deleteOldRDN=true`, what are the expected new DN and UID values?
2. After `deleteOldRDN=false`, what are the expected new DN and UID values?
3. Does keeping `uid: an` make looking up the old DN work again?
4. Why can `(uid=an)` still match after `false` even though the old DN no longer exists?
5. If the naming attribute is `SINGLE-VALUE`, what might `false` violate?
6. If moving OUs while keeping the RDN `uid=an`, should `uid: an` be deleted?
7. Does keeping the old UID automatically update member DNs in `groupOfNames.member`?
8. If the old username must stop working, what needs to be tested besides looking up the new DN?
9. In Spring LDAP, is there a direct Boolean parameter in the `rename(oldDn,newDn)` call?
10. After a timeout, what should you rely on to decide whether to retry?

**Answers**

| Question | Explanation |
| --- | --- |
| 1 | The new DN is `uid=an2,ou=people,...`; the old UID `an` is removed if there was only one initial value |
| 2 | New DN as above; `uid` may contain both `an` and `an2` when allowed by the schema |
| 3 | No. The old RDN value is not the old DN or an alias |
| 4 | Search filters attributes, whereas lookup accesses the current DN name |
| 5 | May cause a constraint violation by holding two values simultaneously |
| 6 | No. The new RDN value is still `uid: an` itself |
| 7 | Not guaranteed. The server needs referential integrity or the application must update references |
| 8 | Test user search filters, auth/bind, groups, caches, and login rules |
| 9 | In the standard `LdapTemplate.rename(...)` API there is no such parameter; control via provider/LDAP client |
| 10 | Read old/new DNs, compare against an immutable identifier, check UID state and references before deciding |

### Choosing a Policy for Three Products

**A.** After changing a UID, the old login username must become invalid. → Consider `true` **and** test the entire login flow.

**B.** Keep searchability by old UID temporarily for integrated systems. → Consider `false` when schema permits, have a plan to revoke the alias, and avoid accidentally keeping old login access.

**C.** Only move OUs without changing the UID. → Focus on DN/ACLs/references rather than removing the unchanged RDN value.

## 17. Pre-Production Checklist

- [ ] Document the old DN/RDN, new DN/RDN, and new parent when moving.
- [ ] Define the policy for keeping/removing the **old RDN attribute value** and its impact on search/login.
- [ ] Do not confuse keeping the old UID with keeping the **old DN** or creating an LDAP alias.
- [ ] Check schema: SINGLE-VALUE, MUST/MAY, syntax, and matching rules.
- [ ] Build DNs with `LdapNameBuilder`; do not accept arbitrary raw DNs through APIs.
- [ ] Verify `ContextSource.base`, URL, bind identity, TLS, and appropriate ACLs.
- [ ] Identify the JNDI provider and how to set `java.naming.ldap.deleteRDN` when needed.
- [ ] Do not mutate runtime properties of a shared singleton to alter behavior between requests.
- [ ] Verify target OU, naming context, and subtree move capabilities.
- [ ] Plan updates for group references, caches, and external systems.
- [ ] Test DN collisions, schema/ACL errors, and uncertain-outcome timeout scenarios.
- [ ] Unit test DN construction; integration test true/false on a lab server and re-read all RDN values.
- [ ] Have a business rollback or state recovery plan when downstream synchronization fails.

## 18. Key Takeaways

- **`deleteOldRDN=true`** requests removing values belonging to the **old RDN** that are no longer in the new RDN; **`false`** retains them if valid under schema and server policy.
- **Both options change the DN.** Keeping `uid: an` does not retain `uid=an,ou=people,...` as the entry's name.
- **`LdapTemplate.rename(...)`** represents rename/move; verify how the JNDI provider passes the `deleteOldRDN` flag and test against a real server.
- **Schema and ACLs** determine whether a rename is accepted. Keeping the old UID can affect searches and login; moving OUs can affect permissions and groups.
- **DN references are not guaranteed to update automatically** just by keeping the RDN value. A referential integrity mechanism or controlled migration workflow is required.
- **Test on an LDAP lab** by looking up the new DN, searching old/new UIDs, checking all RDN attribute values, and verifying dependent systems before deploying to production.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [RFC 4511 — LDAP Modify DN Operation](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514)
- [Java SE 17 — JNDI Context.rename](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/Context.html)
