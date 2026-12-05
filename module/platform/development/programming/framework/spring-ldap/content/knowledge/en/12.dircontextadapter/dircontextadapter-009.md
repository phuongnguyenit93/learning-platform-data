# Inspecting Adapter State Before Committing Changes

When a Spring LDAP application updates an employee's display name or phone number, the operation typically involves: **reading the entry**, **mutating data on a Java object**, and **sending the changes to the LDAP server**. Without inspecting the intermediate step, the application might send an unnecessary modification, accidentally remove an attribute, or update fields the caller is not permitted to touch.

`DirContextAdapter` supports this scenario by tracking **attribute changes relative to the read state**. Through the `DirContextOperations` interface, you can inspect pending `ModificationItem`s, enforce policies, and only then invoke `LdapTemplate.modifyAttributes(...)`.

This lesson belongs to the **DirContextAdapter** chapter of SPRING_LDAP. Its goal is to understand the adapter's local state, distinguish original data from edited data, preview ADD/REPLACE/REMOVE commands, write unit and integration tests, control DN/schema/ACLs, and avoid misunderstandings around the word "commit." These principles are also useful when a system uses `LdapClient`, ODM, or other JNDI APIs to write directory data.

## 1. Context: Editing an Entry Is Not Like Editing a Plain Java Object

Suppose the LDAP server has the DIT:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   └── uid=binh
├── ou=groups
│   └── cn=developers
└── ou=services
    └── cn=app-editor
~~~

An's entry:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
displayName: Nguyễn Văn An
mail: an@example.org
telephoneNumber: +84 28 1111
~~~

The application wants to change `displayName` to `Nguyễn An` while keeping all other attributes intact. Three states must be distinguished:

| State | Example | Where it lives |
| --- | --- | --- |
| **Saved LDAP state** | `displayName: Nguyễn Văn An` | On the LDAP server at read time |
| **Adapter editing state** | `displayName: Nguyễn An` | In Java memory for the request/service |
| **Intended changes to send** | Replace `displayName` | `ModificationItem`s computed by the adapter |

Modifying an attribute in the adapter **does not automatically update the LDAP server**. Conversely, calling `LdapTemplate.modifyAttributes(...)` is a real write request and must be controlled.

### Example of What Not to Do Immediately

~~~java
DirContextOperations entry = ldapTemplate.lookupContext(personDn);
entry.setAttributeValue("displayName", request.displayName());

// Send immediately without any checks:
ldapTemplate.modifyAttributes(entry);
~~~

This can work for very simple features with fully controlled data. However, in systems with many fields, authorization, and auditing, you should know exactly **what the adapter intends to modify** before executing the LDAP command.

## 2. Read – Edit – Inspect – Write Flow

~~~mermaid
flowchart TD
    A["LdapTemplate.lookupContext(dn)"] --> B["DirContextOperations with initial data"]
    B --> C["setAttributeValue / setAttributeValues / add / remove"]
    C --> D["getModificationItems()"]
    D --> E{"Valid changes?"}
    E -->|No changes| F["End: do not send LDAP Modify"]
    E -->|Invalid| G["Reject and log safe audit"]
    E -->|Valid| H["LdapTemplate.modifyAttributes(entry)"]
    H --> I[("LDAP server checks schema and ACL")]
    I --> J{"Result"}
    J -->|Success| K["Re-read/verify when needed"]
    J -->|Error| L["Handle exception; do not assume rollback"]
~~~

Key points:

1. `lookupContext(dn)` fetches existing data via `ContextSource` and supplies a `DirContextOperations` with an update context.
2. Setters mutate the in-memory state of the adapter.
3. `getModificationItems()` lets you **preview the modifications** the adapter plans to send.
4. The application verifies attribute allowlists, valid values, and business permissions.
5. `modifyAttributes(entry)` is what sends the change request to the server.
6. The LDAP server decides the outcome per schema, ACLs, naming constraints, and policies.

**There is no JPA-style `commit()` method on `DirContextAdapter`.** In this lesson, "commit" is used in the business sense of **sending changes to LDAP via `LdapTemplate.modifyAttributes(...)`**, not committing an ORM transaction.

## 3. Adapter State and Pending Changes

`DirContextAdapter` implements `DirContextOperations`; when constructed from read data in update mode, it tracks changes against the initial attribute set.

Commonly used APIs:

| API | Role |
| --- | --- |
| `getStringAttribute("cn")` | Reads a single string value currently in the adapter |
| `getStringAttributes("telephoneNumber")` | Reads string values, suitable for multi-valued attributes |
| `setAttributeValue("displayName", value)` | Sets/changes an attribute's value |
| `setAttributeValues("telephoneNumber", values)` | Sets an attribute's value set |
| `addAttributeValue("telephoneNumber", value)` | Adds a value to the attribute |
| `removeAttributeValue("telephoneNumber", value)` | Removes a value from the attribute |
| **`getModificationItems()`** | Views `ModificationItem`s computed from pending changes |

Having changes on a Java object and a `ModificationItem` list **is not confirmation that the server wrote anything**. If the modify operation is not sent, the LDAP server knows nothing about those local edits.

### Note Create Mode vs. Update Mode

The following two snippets serve different purposes:

~~~java
// Purpose: creating a new entry:
DirContextAdapter fresh = new DirContextAdapter(personDn);
fresh.setAttributeValue("cn", "Nguyen Van An");
// Usually used with ldapTemplate.bind(fresh).

// Purpose: updating an existing entry:
DirContextOperations loaded = ldapTemplate.lookupContext(personDn);
loaded.setAttributeValue("displayName", "Nguyễn An");
// Inspect loaded.getModificationItems() then modifyAttributes(loaded).
~~~

For a **new** entry, the adapter builds the full attribute set for `bind(...)`. For a **read** entry, it has a baseline to compute diffs for `modifyAttributes(...)`. Do not assume an empty newly constructed adapter has the same "dirty checking" behavior as an adapter built from a known original state.

Additionally, Spring LDAP may use different context types and mapping mechanisms depending on the overload. When writing preview logic, use a read path that returns `DirContextOperations` with a proper snapshot, and test against your project's actual Spring LDAP version.

## 4. What Does `getModificationItems()` Return?

JNDI `javax.naming.directory.ModificationItem` represents a single attribute modification, consisting of:

- **Modification op code** from `getModificationOp()`.
- **`Attribute` object** from `getAttribute()`, holding the attribute name and the values relevant to the command.

Three attribute modification codes defined by `javax.naming.directory.DirContext`:

| Code | Name | LDAP Modify meaning |
| --- | --- | --- |
| `DirContext.ADD_ATTRIBUTE` | Add | Add attribute or values per server rules |
| `DirContext.REPLACE_ATTRIBUTE` | Replace | Replace with the specified value set for the attribute |
| `DirContext.REMOVE_ATTRIBUTE` | Remove | Remove attribute or specified values per command |

Example displaying info **without sensitive values**:

~~~java
import java.util.ArrayList;
import java.util.List;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.DirContextOperations;

record PendingChange(String attribute, String operation) {}

public final class ChangeInspector {
    private ChangeInspector() {}

    public static List<PendingChange> summarize(DirContextOperations entry) {
        List<PendingChange> result = new ArrayList<>();

        for (ModificationItem item : entry.getModificationItems()) {
            String operation = switch (item.getModificationOp()) {
                case DirContext.ADD_ATTRIBUTE -> "ADD";
                case DirContext.REPLACE_ATTRIBUTE -> "REPLACE";
                case DirContext.REMOVE_ATTRIBUTE -> "REMOVE";
                default -> "UNKNOWN";
            };
            result.add(new PendingChange(
                    item.getAttribute().getID(),
                    operation));
        }
        return List.copyOf(result);
    }
}
~~~

This snippet uses Java 17 for switch expressions and records. In older Java versions, rewrite using corresponding syntax.

**Never log full `ModificationItem.toString()` or `Attribute.toString()` unconditionally**: these objects can contain sensitive directory values, such as personal details or password attributes. Any public "preview" screen must also ensure callers only view fields they are authorized to see.

### Do Not Assume Exact Command Counts or Order

One setter call does not always correspond one-to-one with a single `ModificationItem`. The adapter may normalize changes, detect no-ops, or emit different commands depending on initial state, operation sequence, and attribute characteristics.

For example, changing a value and changing it back to the original value can leave the final state unchanged; still, **inspect `getModificationItems()` directly** rather than guessing from how many times setters were called. Edits on multi-valued attributes also warrant extra care because LDAP value order generally carries no meaning.

## 5. Example: Previewing Before Updating a Display Name

Suppose `ContextSource.base=dc=example,dc=org` and the service is only allowed to edit the `displayName` attribute. A service method accepts a UID and new name:

~~~java
import java.util.List;
import java.util.Objects;
import javax.naming.Name;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

record UpdateResult(boolean changed, List<PendingChange> planned) {}

public class EmployeeProfileService {
    private final LdapTemplate ldapTemplate;

    public EmployeeProfileService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public UpdateResult changeDisplayName(String uid, String requestedName) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }
        if (requestedName == null || requestedName.isBlank()
                || requestedName.length() > 200) {
            throw new IllegalArgumentException("Invalid display name");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
        DirContextOperations entry = ldapTemplate.lookupContext(dn);

        String oldName = entry.getStringAttribute("displayName");
        if (Objects.equals(oldName, requestedName)) {
            return new UpdateResult(false, List.of());
        }

        entry.setAttributeValue("displayName", requestedName);

        ModificationItem[] pending = entry.getModificationItems();
        List<PendingChange> preview = ChangeInspector.summarize(entry);

        if (pending.length == 0) {
            return new UpdateResult(false, List.of());
        }

        for (ModificationItem change : pending) {
            if (!"displayName".equalsIgnoreCase(
                    change.getAttribute().getID())) {
                throw new IllegalStateException(
                        "Unexpected LDAP attribute change");
            }
        }

        ldapTemplate.modifyAttributes(entry);
        return new UpdateResult(true, preview);
    }
}
~~~

Step-by-step meaning:

1. Build the DN from UID using `LdapNameBuilder` so RDN values are not misinterpreted as DN syntax.
2. Read the entry with `lookupContext(...)` and extract an existing `displayName` value.
3. Check the new input and skip if identical to the old value per the example's **Java policy**.
4. Call `setAttributeValue(...)` to update the adapter's copy.
5. Inspect `getModificationItems()` before writing, permitting edits only to `displayName`.
6. Call `modifyAttributes(entry)` when valid commands exist; if the LDAP command fails, the method does not return a success result.

In a real system, **do not treat `Objects.equals` as a simulation of LDAP matching rules**: the server may apply different normalization rules. The Java check here only avoids sending a command when the input is identical to the string that was read.

Because `getModificationItems()` reflects **current pending changes**, the `preview` object can be used for low-detail auditing, but is not a record of what was saved on the server. When business rules require confirming exact post-write state, re-read the entry as appropriate.

## 6. Allowlist Policy on Planned Changes

An admin screen might accept many fields from a client, yet not every field may be edited. For example, `displayName` and `telephoneNumber` are allowed, while `uid`, `objectClass`, and `userPassword` cannot be modified through the profile endpoint.

One safeguard is checking **the adapter's operation list**, not just the field list submitted in the HTTP request:

~~~java
import java.util.Locale;
import java.util.Set;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.DirContextOperations;

public final class ProfileChangePolicy {
    private static final Set<String> ALLOWED = Set.of(
            "displayname", "telephonenumber");

    private ProfileChangePolicy() {}

    public static void verify(DirContextOperations entry) {
        ModificationItem[] changes = entry.getModificationItems();

        if (changes.length > 8) {
            throw new IllegalArgumentException("Too many changes");
        }

        for (ModificationItem item : changes) {
            String attribute = item.getAttribute()
                    .getID()
                    .toLowerCase(Locale.ROOT);

            if (!ALLOWED.contains(attribute)) {
                throw new IllegalArgumentException(
                        "Changing this attribute is not allowed");
            }
        }
    }
}
~~~

After the service calls setters, run `ProfileChangePolicy.verify(entry)` **before** `ldapTemplate.modifyAttributes(entry)`.

### Checking Only Attribute Names Is Not Enough

An allowlist is one defensive layer, but business rules may also require:

- Checking **operation type**: allow replacing `displayName` while forbidding removal of required attributes.
- Checking **value length/format** per application policy and schema.
- Checking **caller identity** for authorization to edit that specific entry, not just any DN under an OU.
- Checking **multi-valued changes** to ensure values outside management scope are not lost.
- Limiting modification count and request size.
- **Auditing** operation types without logging raw secret data.

**LDAP server ACLs remain the final authorization boundary.** Java policies prevent sending unintended commands, but do not replace server-side permissions.

## 7. No Write Command When the Adapter Has No Changes

A very common use case: a user clicks "Save" without actually changing anything. Sending an LDAP Modify request anyway can add load, pollute server audits, or trigger downstream sync jobs.

You can skip the write operation:

~~~java
DirContextOperations entry = ldapTemplate.lookupContext(dn);

entry.setAttributeValue("displayName", requestedName);

ModificationItem[] changes = entry.getModificationItems();

if (changes.length == 0) {
    // Do not send ModifyRequest to LDAP server.
    return;
}

ProfileChangePolicy.verify(entry);
ldapTemplate.modifyAttributes(entry);
~~~

**Do not assume a setter always produces a change.** The outcome depends on initial data state and how the adapter computes diffs; deciding on a no-op should rely on pending state combined with validation and business policy.

### Case: Changing and Changing Back

~~~java
// Example assumes the entry read from LDAP has displayName = "Nguyễn Văn An".
entry.setAttributeValue("displayName", "Nguyễn An");
entry.setAttributeValue("displayName", "Nguyễn Văn An");

// Check here rather than counting two setter calls:
ModificationItem[] finalChanges = entry.getModificationItems();
~~~

In simple cases, the final state equals the initial state and no modification is needed. However, for other data types, multi-valued sets, or adapters not initialized along an update path, verify behavior with unit/integration tests.

## 8. Multi-Valued Attributes: Adding/Removing Values and Data Loss Risks

LDAP permits multiple values on an attribute, for example:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
telephoneNumber: +84 28 1111
telephoneNumber: +84 28 2222
~~~

There are two different intents:

- **Add one new phone number**, keeping existing numbers intact.
- **Replace the entire phone number set** with a user-submitted list.

Corresponding adapter commands you can use:

~~~java
// Entry already read via ldapTemplate.lookupContext(dn).

entry.addAttributeValue("telephoneNumber", "+84 28 3333");

// Or when you want to remove a specific value:
entry.removeAttributeValue("telephoneNumber", "+84 28 1111");

// If truly managing the entire value set:
entry.setAttributeValues("telephoneNumber", new String[] {
        "+84 28 1111", "+84 28 3333"
});

ModificationItem[] planned = entry.getModificationItems();
~~~

**Do not combine all three approaches in the same operation without defining the desired final state.** Using `setAttributeValues(...)` means the application takes full ownership of the value set, which can overwrite values another system just added.

For multi-valued attributes, **value ordering usually carries no meaning**. Do not compare two arrays like an ordered sequence or assume the first element is always the primary value. To decide whether a value set truly changed, compare as sets aligned with matching rules and business policy.

Every update must also respect the schema: not every attribute is multi-valued; the server may reject duplicate values, invalid syntax, or disallowed edits. The adapter computes commands locally, while the **LDAP server** confirms validity.
## 9. Unit Testing: Initial State and Pending Commands

Testing adapter state does not require connecting to an LDAP server. You can construct a `DirContextAdapter` from known attributes, simulate a freshly read entry in update mode, and inspect the commands generated after setters run.

### Creating an Adapter from Existing Data

Example with JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import javax.naming.ldap.LdapName;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;

class AdapterPendingChangesTest {

    private DirContextAdapter loadedEntry() throws Exception {
        BasicAttributes attributes = new BasicAttributes(true);
        attributes.put("uid", "an");
        attributes.put("cn", "Nguyen Van An");
        attributes.put("sn", "Nguyen");
        attributes.put("displayName", "Nguyễn Văn An");

        return new DirContextAdapter(
                attributes,
                new LdapName("uid=an,ou=people"));
    }

    @Test
    void loadedEntryHasNoPendingModifications() throws Exception {
        DirContextAdapter entry = loadedEntry();

        assertEquals("Nguyễn Văn An",
                entry.getStringAttribute("displayName"));
        assertEquals(0, entry.getModificationItems().length);
    }

    @Test
    void changingDisplayNameCreatesReplacement() throws Exception {
        DirContextAdapter entry = loadedEntry();

        entry.setAttributeValue("displayName", "Nguyễn An");
        ModificationItem[] pending = entry.getModificationItems();

        assertEquals(1, pending.length);
        assertEquals(DirContext.REPLACE_ATTRIBUTE,
                pending[0].getModificationOp());
        assertEquals("displayName",
                pending[0].getAttribute().getID());
        assertEquals("Nguyễn An",
                pending[0].getAttribute().get());
    }

    @Test
    void settingUnchangedValueIsNoOp() throws Exception {
        DirContextAdapter entry = loadedEntry();

        entry.setAttributeValue("displayName", "Nguyễn Văn An");

        assertEquals(0, entry.getModificationItems().length);
    }
}
~~~

The test uses the constructor taking `Attributes` and a DN to simulate an adapter with baseline data. Do not use an empty `new DirContextAdapter()` to claim every case has the same diff mechanism as a read entry.

Verify the constructor signature and adapter tracking behavior in your project's Spring LDAP version; the assertions above express expectations for **a simple string attribute**. They do not prove that every multi-valued or binary edit always produces one item in the exact same order.

**Key lesson:** unit tests must inspect not only `getStringAttribute(...)` after a setter, but also `getModificationItems()`. Seeing a new value in memory is not enough to know what command will be sent to LDAP.

## 10. Testing That No LDAP Command Is Sent When Nothing Changed

Inspecting `getModificationItems()` alone does not verify whether the service **actually skips writing** when nothing changed. You can test the coordination between service and `LdapTemplate` using Mockito.

Assuming `EmployeeProfileService` from Section 5 and `ChangeInspector` are in the project:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.*;

import javax.naming.Name;
import javax.naming.directory.BasicAttributes;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

class EmployeeProfileServiceTest {

    @Test
    void unchangedNameDoesNotWriteToLdap() throws Exception {
        LdapTemplate template = mock(LdapTemplate.class);

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "an")
                .build();

        BasicAttributes original = new BasicAttributes(true);
        original.put("displayName", "Nguyễn Văn An");
        DirContextAdapter loaded = new DirContextAdapter(original, dn);

        when(template.lookupContext(dn)).thenReturn(loaded);

        EmployeeProfileService service =
                new EmployeeProfileService(template);

        UpdateResult result =
                service.changeDisplayName("an", "Nguyễn Văn An");

        assertFalse(result.changed());
        verify(template, never())
                .modifyAttributes(any(DirContextOperations.class));
    }
}
~~~

This test verifies that **the service does not invoke LDAP Modify** when input matches existing data. It does not start an LDAP server and does not test permissions, schema, or write effects.

A second test should supply input differing from the baseline, then use `verify(template).modifyAttributes(loaded)` to confirm the write is called **only after** the policy runs. If the policy detects unauthorized edits to `uid` or `objectClass`, verify the service throws an error and **does not call** `modifyAttributes(...)`.

### Testing a Policy Rejecting Disallowed Changes

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertEquals;

import javax.naming.ldap.LdapName;
import javax.naming.directory.BasicAttributes;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.DirContextAdapter;

class ProfileChangePolicyTest {

    @Test
    void rejectsUnapprovedAttribute() throws Exception {
        BasicAttributes original = new BasicAttributes(true);
        original.put("uid", "an");
        original.put("displayName", "Nguyễn Văn An");

        DirContextAdapter entry = new DirContextAdapter(
                original, new LdapName("uid=an,ou=people"));

        entry.setAttributeValue("uid", "another-user");

        assertEquals(1, entry.getModificationItems().length);
        assertThrows(IllegalArgumentException.class,
                () -> ProfileChangePolicy.verify(entry));
    }
}
~~~

Rejection here is an **application policy check**, not a substitute for LDAP server permissions. If another service writes directly while bypassing the policy, server ACLs are the next security boundary.

## 11. "Commit" Is Not an ORM Transaction: Atomicity and Rollback

Developers accustomed to Hibernate/JPA might picture:

~~~text
load entity → mutate object → transaction.commit()
~~~

With Spring LDAP via `DirContextAdapter`, you actually have:

~~~text
lookupContext(dn)
    ↓
setAttributeValue(...)
    ↓
getModificationItems() and inspect
    ↓
ldapTemplate.modifyAttributes(entry)
    ↓
LDAP Modify operation to server
~~~

**There is no adapter `commit()` or `rollback()` mechanism** analogous to a JPA persistence context. Not having called `modifyAttributes(...)` yet means changes are still local; discarding the edited object is not an LDAP rollback because the server never wrote anything.

Once `modifyAttributes(...)` has been sent:

- The LDAP server checks permissions, schema, and constraints before accepting the request.
- A single LDAP Modify request is normally **atomic on one entry across the modifications inside that request** per protocol semantics, which does not mean a sequence of multiple requests or multiple entries forms a shared transaction.
- If LDAP returns success, the change was accepted by the server according to its mechanics.
- If the network drops between sending and receiving a response, the application cannot be sure whether the server applied it; do not blindly auto-retry.
- If recovery is needed after a saved change, you need a controlled compensating update or a genuinely supported server transaction/extension; do not assume the adapter rolls back automatically.

### Do Not Reuse a Written Adapter as a Fresh Snapshot

After calling `ldapTemplate.modifyAttributes(entry)`, do not assume `entry.getModificationItems()` has been reset to a "clean state" mirroring the server. To obtain an accurate snapshot for the next edit cycle, **look up the entry again** or use a verified library-provided state-sync mechanism.

This also avoids reusing the same `DirContextOperations` across multiple HTTP requests. The adapter holds potentially stale data and local edits; it should live only for the scope of a single business operation, never as a shared singleton across users.

## 12. Concurrent Contention: Preview Is Valid Yet Still Risks Overwriting

Suppose two administrators edit the same entry concurrently:

~~~text
10:00:00  A reads displayName = "Nguyễn Văn An"
10:00:01  B reads displayName = "Nguyễn Văn An"
10:00:02  A prepares displayName = "Nguyễn An"
10:00:03  B prepares displayName = "An Nguyễn"
10:00:04  A previews: REPLACE displayName, valid
10:00:05  B previews: REPLACE displayName, valid
10:00:06  A sends LDAP Modify and succeeds
10:00:07  B sends LDAP Modify, may overwrite A's result
~~~

**`getModificationItems()` only checks differences against the adapter's own read snapshot**; it does not check whether the LDAP server changed in the meantime. This is a *time-of-check to time-of-use* (TOCTOU) issue.

If business logic must prevent lost updates:

1. Identify which cases need conflict detection—for example, personal phone numbers are less critical than group access permissions.
2. Consider using an application version/ETag or an appropriate change attribute (e.g., server-provided metadata) to detect unexpected modifications.
3. With servers supporting LDAP Assertion Control or suitable concurrency controls, enforce a server-side precondition before writing; verify client support and integration.
4. If you only re-check with a search before writing, recognize there is still a race window unless check and write share an atomic guarantee.
5. Design clear conflict responses; never silently re-submit stale data to overwrite someone else.

Do not write custom "guaranteed no conflict" logic simply by comparing two Strings in Java and calling `modifyAttributes(...)`.

## 13. Interaction with Schema, Projections, and ACLs

The adapter's tracking mechanism reflects **only attributes present in the snapshot and setters that were called**, not the full truth on the LDAP server.

| Situation | Impact on preview/write |
| --- | --- |
| Entry genuinely lacks `mail` | Adapter may emit add or replace depending on update method |
| Query did not request `telephoneNumber` | Snapshot lacks that attribute, even though server may have it |
| Bind account cannot read an attribute | Preview may be unaware of the attribute's current value |
| `SINGLE-VALUE` attribute given multiple values | LDAP server may reject per schema |
| `inetOrgPerson` entry loses MUST `cn`, `sn` in invalid edit | Server may return object class violation |
| Endpoint allowed to edit only `displayName` | Policy must restrict attributes; server ACL must still enforce |
| Entry deleted between read and write | `modifyAttributes` may fail because DN no longer exists |

### Do Not Read Partially and Accidentally Delete

If a search requests only `uid` and `cn`, the mapper may see `telephoneNumber` as absent in returned data, even though the server holds values. Calling `setAttributeValues("telephoneNumber", new String[]{})` as though absence meant "delete" will cause data loss. When modifying an attribute, design the read path with appropriate data and permissions, or issue an intentional Modify independent of an incomplete snapshot.

**Do not use the adapter to bypass schema.** Successfully reading an attribute and computing `ModificationItem`s only proves local data is representable; the LDAP server can still return `constraintViolation (19)`, `invalidAttributeSyntax (21)`, `objectClassViolation (65)`, or `insufficientAccessRights (50)`.

## 14. Integration Testing on a Lab LDAP Server

Unit tests verify Java-side tracking and policies. They do not verify connectivity, relative DNs, ACLs, schemas, matching rules, or actual LDAP Modify results. Add integration tests against an **authorized test directory**.

Assume:

~~~text
ContextSource.base: dc=lab,dc=example,dc=org
OU:                 ou=people
Entry:              uid=an,ou=people,dc=lab,dc=example,dc=org
Bind account:       cn=editor,ou=services,dc=lab,dc=example,dc=org
TLS:                LDAPS with verified certificate
~~~

### Recommended Test Suite

| Scenario | Test step | Expected outcome |
| --- | --- | --- |
| A. No changes | Lookup, set back the exact old name | No LDAP Modify sent if service skips no-ops |
| B. Change one field | Change `displayName` and preview | Only permitted attribute appears in pending changes |
| C. Unauthorized change | Try setting `uid` through profile endpoint | Rejected by policy before sending |
| D. Multi-valued attribute | Add/remove one phone number | Re-read and confirm other numbers remain |
| E. Schema | Send malformed data in lab environment | Server rejects; service classifies error properly |
| F. ACL | Use account lacking write permission | Server rejects, even though preview was valid |
| G. Wrong DN | Query under non-existent base | Receives proper error; does not widen scope |
| H. Two concurrent tasks | Edit same attribute from stale snapshots | Observe lost-update risk; test conflict controls if any |
| I. Interrupted connection | Simulate timeout after sending request | No blind retry; safely verify state |

After a successful write, **re-lookup** the entry and compare against expectations—e.g., new `displayName` persisted while `sn` and `mail` stayed unchanged. For multi-valued attributes, compare **value sets** rather than array order if the attribute has no ordering semantics.

### Why Should You Never Test on Production?

An LDAP Modify request can impact login flows, directory sync, group permissions, or downstream systems. Even editing a seemingly harmless field in a production directory can trigger audits and data replication. Use a lab server/OU, least-privilege test accounts, and cleanup procedures for created data.

## 15. Error Handling When Calling `modifyAttributes(...)`

| Error category | Example LDAP code or symptom | Resolution |
| --- | --- | --- |
| DN or entry missing | `noSuchObject (32)` | Check ContextSource base, DN, and concurrent deletion |
| Insufficient permissions | `insufficientAccessRights (50)` | Check ACLs and bind identity |
| Schema violation | `objectClassViolation (65)`, `invalidAttributeSyntax (21)` | Inspect attribute type/MUST/MAY and sent values |
| Constraint violation | `constraintViolation (19)` | Check SINGLE-VALUE, server policies |
| Attribute or value missing for operation | `noSuchAttribute (16)` | Check REMOVE and stale snapshot |
| Duplicate value in ADD | `attributeOrValueExists (20)` | Check latest server state |
| Connection, TLS, timeout | Connection exception, handshake error | Check endpoint/certificate and indeterminate write state |
| Bind account failure | `invalidCredentials (49)` | Check secret and auth flow; do not confuse with mapping error |

Spring LDAP translates many JNDI exceptions into framework exceptions. Do not rely on a vendor-specific error message string to decide retry policies; classify errors and handle **indeterminate write outcomes** separately.

Never log full `ModificationItem`s in error logs, as they may contain employee data or secrets. Log operation type, request identifier, classified error category, and non-sensitive attribute names.

## 16. Practice Exercise: Predicting and Testing Pre-Write State

Suppose the test entry is read with these attributes:

~~~ldif
dn: uid=an,ou=people,dc=lab,dc=example,dc=org
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
displayName: Nguyễn Văn An
mail: an@example.org
telephoneNumber: +84 28 1111
telephoneNumber: +84 28 2222
~~~

### Requirements

1. Build an adapter from existing data to simulate `lookupContext(...)`. Check `getModificationItems()` before editing.
2. Change `displayName` to `Nguyễn An`. Predict the command type and verify with a unit test.
3. Reset `displayName` back to its initial value. Check whether the adapter still has pending commands.
4. Add `+84 28 3333` to `telephoneNumber` without removing the two old numbers. Explain why you shouldn't depend on returned order.
5. Attempt to edit `uid` via an endpoint allowing only `displayName` and `telephoneNumber`. Propose a test verifying no write command is sent.
6. After `modifyAttributes(...)` succeeds, how do you verify the entry actually changed?
7. If someone else changes `displayName` between service lookup and Modify, does `getModificationItems()` detect the conflict automatically?
8. If the adapter lacks `mail` due to a narrow projection, should it automatically send REMOVE for `mail`?

### Explained Answers

| Question | Answer |
| --- | --- |
| 1 | An adapter initialized from an old data snapshot in update mode normally has no modifications before editing |
| 2 | Expect `REPLACE_ATTRIBUTE` for `displayName`; assert `ModificationItem.getModificationOp()` and `getAttribute().getID()` |
| 3 | When final state matches snapshot, expect no changes; verify against the project's actual adapter version |
| 4 | Use `addAttributeValue(...)` and verify all three values; multi-valued attributes usually lack meaningful ordering |
| 5 | Assert `ProfileChangePolicy.verify(...)` throws; Mockito verifies `modifyAttributes(...)` is never called |
| 6 | Call `lookupContext(...)` again and compare saved data, schema/ACLs, and attributes not intended to change |
| 7 | No. Preview only compares against the adapter's old snapshot; concurrency controls are needed if business logic requires them |
| 8 | No. Missing data in the response does not prove the attribute is absent on the server |

### Mini Exercise: Write a Pre-Write Verification Function

Complete the logic from the skeleton below:

~~~java
DirContextOperations entry = ldapTemplate.lookupContext(dn);

// Setters are applied here, only on permitted attributes.

// TODO: inspect ModificationItem[].
// TODO: reject changes outside the allowlist.
// TODO: skip sending command if array is empty.
// TODO: only call modifyAttributes(entry) if valid.
~~~

Reference answer:

~~~java
ModificationItem[] changes = entry.getModificationItems();

if (changes.length > 0) {
    ProfileChangePolicy.verify(entry);
    ldapTemplate.modifyAttributes(entry);
}
~~~

The policy function should validate attribute names, operation codes, and values per the business contract. The snippet above shows **processing order**; it does not yet cover caller authentication, auditing, or conflict detection.

## 17. Checklist for Real Applications

- [ ] `ContextSource` uses valid URL/base, LDAPS/StartTLS verifies certificates, and the bind account has least privilege.
- [ ] Service accepts only UID/business keys, never arbitrary client-supplied DNs.
- [ ] `lookupContext(...)` returns data suitable for updating, never using a snapshot missing key attributes due to projection/ACLs.
- [ ] Setters are called only on attributes permitted by business logic.
- [ ] Check `getModificationItems()` to handle no-ops and catch unexpected changes before writing.
- [ ] Verify attribute names, operations, size limits, and schema; never log sensitive values.
- [ ] Call `LdapTemplate.modifyAttributes(...)` only after validation.
- [ ] Never treat preview as a commit/transaction/rollback, and never reuse an old adapter across requests.
- [ ] For critical data, implement conflict detection and post-write state verification.
- [ ] Unit test adapter state; integration test against a lab directory with real schema/ACLs, never writing to production.

## 18. Key Takeaways

- **`DirContextAdapter` holds editing state in Java and can compute pending changes when used in the proper update context.**
- **`getModificationItems()`** is the checkpoint for inspecting planned ADD/REPLACE/REMOVE commands; use it to skip no-ops and guard non-allowlisted attributes.
- **`LdapTemplate.modifyAttributes(entry)`** is what executes the LDAP Modify operation. There is no "auto-commit" just from calling setters.
- **Snapshots differ from the latest server state.** Previewing does not prevent concurrent updates and does not guarantee server acceptance; ACLs, schema, and testing are still required.
- **Multi-valued attributes must be handled as value sets**, avoiding overwriting the entire set when only adding/removing one element.
- **Never log sensitive change data**; protect transport security, credentials, and branch-scoped write permissions.
- **Test at two levels**: unit test tracking/policies, and integration test real write behavior; when confirmation is needed, re-read the entry after sending the operation.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Java SE 17 — JNDI ModificationItem](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/ModificationItem.html)
- [Java SE 17 — JNDI DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html)
- [RFC 4511 — LDAP protocol: Modify operation](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4512 — LDAP directory information models](https://www.rfc-editor.org/rfc/rfc4512)
