# Risk of Lost Updates When Replacing an Entire Attribute

In a **Spring Data LDAP** application, multiple requests can read the same entry concurrently and then write changes back to the LDAP directory. If two requests rely on stale snapshots of the data and both **replace all values of an attribute**, the later request can overwrite the result of the earlier one. This phenomenon is called a **lost update**.

This topic belongs to the **Concurrency and Consistency** chapter. The lesson explains lost updates at the **LDAP attribute** level, especially for multi-valued attributes such as group **member**; compares **ADD**, **DELETE**, and **REPLACE** operations; highlights the risks of using **repository.save(...)** with stale Java objects; and guides you on choosing value-level updates, conflict control, security, and testing against a real directory.

## 1. Why Does LDAP Have a Risk of Lost Updates?

LDAP organizes data into **entries** within a directory tree. Each entry has a **DN (Distinguished Name)** identifying its location, **objectClass** values defining schema rules, and a set of **attributes**. Some attributes allow only a single value, while many others can hold multiple values.

For example, a developer group in OpenLDAP:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
~~~

Here:

- **cn=developers,ou=groups,dc=example,dc=org** is the DN of the group entry.
- **groupOfNames** is the group objectClass; the **member** attribute stores the **full DNs** of its members.
- **member** is a **multi-valued** attribute: a group can have multiple **member** lines.
- Under the standard **groupOfNames** schema, there must be **at least one member value**.

Suppose two administrators perform operations almost simultaneously: A wants to add **uid=an**, and B wants to add **uid=binh**. Both read the group when it only has one member, **uid=linh**. If each writes back the **entire member list** based on the data they just read, the result may retain only the last writer's change.

The root cause is the **read data → modify in memory → overwrite everything** pattern without checking whether the data on the server changed in the meantime.

## 2. Step-by-Step Lost Update Scenario

Suppose initially:

~~~text
LDAP member = {Linh}

Request A reads: {Linh}
Request B reads: {Linh}

A adds An to its copy:   {Linh, An}
B adds Bình to its copy: {Linh, Bình}

A REPLACE member = {Linh, An}
B REPLACE member = {Linh, Bình}

Final LDAP = {Linh, Bình}
Member An added by A is lost.
~~~

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant L as LDAP server
    participant B as Request B
    Note over L: member = {Linh}
    A->>L: Read member
    L-->>A: {Linh}
    B->>L: Read member
    L-->>B: {Linh}
    A->>L: REPLACE member = {Linh, An}
    L-->>A: Success
    Note over L: member = {Linh, An}
    B->>L: REPLACE member = {Linh, Bình}
    L-->>B: Success
    Note over L: member = {Linh, Bình}
    Note over A,B: A succeeded yet An disappeared
~~~

| Point in Time | Request A Sees | Request B Sees | Actual Data on Server |
| --- | --- | --- | --- |
| T0 | Not yet read | Not yet read | {Linh} |
| T1 | {Linh} | Not yet read | {Linh} |
| T2 | {Linh} | {Linh} | {Linh} |
| T3 | Sends {Linh, An} | Holds copy {Linh} | {Linh, An} |
| T4 | Received success | Sends {Linh, Bình} | {Linh, Bình} |

**Both write calls can return success**. The server only sees that each REPLACE request is valid under the schema and access permissions; if the client provides no version check condition, the server has no basis to know that B's list came from a stale copy. This is a business-level consistency bug even though each individual LDAP request succeeded.

If the order of the two writes is reversed, member **Bình** may be lost instead of **An**. Because it depends on timing, the bug is often difficult to reproduce on a low-traffic development machine.

## 3. Practical Meaning of ADD, DELETE, and REPLACE in LDAP Modify

Under **LDAPv3 Modify** (RFC 4511), a client can send one or more changes for **a single entry**. The three main operation types are:

| LDAP Operation | Corresponding JNDI API | Meaning When Working with member |
| --- | --- | --- |
| **add** | **DirContext.ADD_ATTRIBUTE** | Adds one or more **values** to member, keeping existing values |
| **delete** | **DirContext.REMOVE_ATTRIBUTE** | Removes the **specified values**; if no values are listed, removes the entire attribute |
| **replace** | **DirContext.REPLACE_ATTRIBUTE** | Replaces the **entire set of values** of member with the new set of values |

Examples starting with **member = {Linh, An}**:

~~~text
ADD    member: Bình        => {Linh, An, Bình}
DELETE member: An          => {Linh}
REPLACE member: {Bình}     => {Bình}
REPLACE member: {Linh}     => {Linh}
~~~

**Important note on atomicity:** According to RFC 4511, **the entire list of modifications in a single LDAP Modify request for the same entry** must be processed by the server in order as **one atomic operation**. If a request contains two modifications and one is invalid, the server must not leave a partially updated result.

However, a sequence of **Search/Lookup** followed by **Modify** consists of **two independent network operations**, which are not combined into a transaction merely because they sit in the same Java method. Between those two operations, another client can modify the entry.

Therefore:

> **An atomic Modify does not mean contention-safe read–modify–write.** The lost-update risk lies in the window between reading the copy and sending the write request.

The **REPLACE_ATTRIBUTE** operation is not always wrong. It is appropriate when the business requirement genuinely intends to replace the entire value set and uses an appropriate conflict-control policy. The problem arises when **REPLACE** is used to emulate a small delta such as "add just one member".

## 4. Reproducing the Bug with LDIF and ldapmodify

This hands-on section assumes the server has suffix **dc=example,dc=org**, branch **ou=groups**, branch **ou=people**, and three users **uid=linh**, **uid=an**, **uid=binh**. The entries must conform to the schema, and the test account must be permitted by ACLs to modify **member**.

Connect using LDAPS with verified certificates:

~~~bash
export LDAP_URI='ldaps://ldap.example.org:636'
export GROUP_DN='cn=developers,ou=groups,dc=example,dc=org'
export ADMIN_DN='cn=admin,dc=example,dc=org'
~~~

These are illustrative values. The **ADMIN_DN** account is for lab use only and must not be placed in production application configuration. The commands use **-W** to prompt for the password interactively; do not put passwords on the command line or in LDIF files.

### 4.1. Creating the Initial Group

File **group-initial.ldif**:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
~~~

If the group does not exist yet, import the file:

~~~bash
ldapadd -x -H "$LDAP_URI" -D "$ADMIN_DN" -W \
  -f group-initial.ldif
~~~

If the group already exists, use a clean lab directory or restore the appropriate member list; **ldapadd** is not a command for overwriting an existing entry. Inspect the initial data:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" -D "$ADMIN_DN" -W \
  -b "$GROUP_DN" -s base '(objectClass=*)' cn member
~~~

### 4.2. Simulating Two Stale Copies

Suppose A and B both read the same state **{Linh}**. A prepares **a-replace.ldif**:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
changetype: modify
replace: member
member: uid=linh,ou=people,dc=example,dc=org
member: uid=an,ou=people,dc=example,dc=org
~~~

B prepares **b-replace.ldif** from the same initial snapshot:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
changetype: modify
replace: member
member: uid=linh,ou=people,dc=example,dc=org
member: uid=binh,ou=people,dc=example,dc=org
~~~

Run them sequentially:

~~~bash
ldapmodify -x -H "$LDAP_URI" -D "$ADMIN_DN" -W \
  -f a-replace.ldif

ldapmodify -x -H "$LDAP_URI" -D "$ADMIN_DN" -W \
  -f b-replace.ldif
~~~

Search **member** again:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" -D "$ADMIN_DN" -W \
  -b "$GROUP_DN" -s base '(objectClass=*)' member
~~~

If both files apply successfully in that order, the final value set is **{Linh, Bình}**; **An** is gone. You do not need two truly parallel processes to demonstrate the bug: the two files represent **two copies read at the same time**, and the sequential writes merely simulate one possible completion order in practice.

### 4.3. The Correct Way to Add a Single Member

If the business operation only requires "add An", send **add: member**:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
changetype: modify
add: member
member: uid=an,ou=people,dc=example,dc=org
~~~

If another request adds Bình using a similar file, both values can be preserved even though neither client read the full list beforehand. The server applies each **add** operation onto the current member state when each Modify executes.

**Limitation:** if the same member is added twice, the second attempt may return **attributeOrValueExists (LDAP code 20)**. The client must distinguish "already exists" from connection or permission errors; if the business logic requires idempotency, inspect the state and handle the error code according to policy rather than retrying indefinitely.

### 4.4. Removing Exactly One Value Instead of the Whole Attribute

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
changetype: modify
delete: member
member: uid=an,ou=people,dc=example,dc=org
~~~

The command above only requests deleting **member=An**. By contrast, the following snippet requests deleting the **entire member attribute**:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
changetype: modify
delete: member
~~~

With the standard **groupOfNames** objectClass, removing the last member violates the constraint that **member is a required attribute** and the server rejects it, typically with **objectClassViolation (65)**. Do not rely on schema errors as a substitute for checking the business rule "the group must not be empty".

## 5. Risks When Operating via Spring Data LDAP Repository

Spring Data LDAP provides the **repository** model and maps entries to Java objects. For example:

~~~java
import java.util.Set;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=groups", objectClasses = {"top", "groupOfNames"})
public class DirectoryGroup {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "member")
    private Set<String> members;

    // Constructors, getters, and setters omitted.
}
~~~

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryGroupRepository
        extends LdapRepository<DirectoryGroup> {
    Optional<DirectoryGroup> findByCommonName(String commonName);
}
~~~

This code illustrates **@Entry**, **@Id**, and **@Attribute** used in Spring LDAP ODM mapping. When using derived queries, property names in repository methods must match the actual Java property names or mapping conventions; verify queries against your project's Spring Data LDAP version.

In a service, the following code pattern carries **risk** if group data can be updated by multiple requests:

~~~java
// Business flow illustration; error handling and getters/setters omitted.
DirectoryGroup group =
    repository.findByCommonName("developers").orElseThrow();

group.getMembers().add(
    "uid=an,ou=people,dc=example,dc=org");

repository.save(group);
~~~

If another request read the entry earlier and later saves its own **stale group object**, member values changed outside the request may be reverted to the old state. Depending on the version and implementation path, Spring LDAP ODM may read the current entry and compute which **ModificationItem**s to send, yet that **does not automatically detect conflicts against the business snapshot** that the request loaded earlier.

Do not conclude that **save(...) always emits an LDAP REPLACE for every attribute**, because how modifications are generated depends on the API, mapping, and entry state. What matters is: **a stale-loaded Java entity passed to save(...) does not inherently have optimistic locking**. To protect multi-valued attributes against concurrent additions, consider **ADD_ATTRIBUTE** or a server-side conflict-checking mechanism.

Single-valued attributes can also suffer lost updates: A and B both read **telephoneNumber=100**, A updates it to **101**, and B updates it to **102**. If B writes last, the value becomes **102** even though A received success. **ADD_ATTRIBUTE** does not resolve conflicts of the form "two writers want to set two different values for the same single-valued field".

## 6. Precise Updates Using LdapTemplate and JNDI

If the requirement is to **add exactly one member** to a group, you can call **LdapTemplate.modifyAttributes(...)** with a **ModificationItem** at the LDAP level, avoiding rebuilding the whole member set from a stale copy.

~~~java
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;
import org.springframework.ldap.core.LdapTemplate;

public class MembershipService {
    private final LdapTemplate ldapTemplate;

    public MembershipService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void addMember(String uid) throws NamingException {
        // ContextSource is already configured with base = dc=example,dc=org.
        Name groupRelativeDn =
            new LdapName("cn=developers,ou=groups");

        // Rdn escapes the uid value according to DN rules.
        LdapName memberFullDn =
            new LdapName("ou=people,dc=example,dc=org");
        memberFullDn.add(new Rdn("uid", uid));

        ModificationItem addMember = new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("member", memberFullDn.toString())
        );

        ldapTemplate.modifyAttributes(
            groupRelativeDn, new ModificationItem[]{addMember});
    }
}
~~~

**Explanation:**

1. **groupRelativeDn** is relative to **dc=example,dc=org** configured on **ContextSource**. Passing a full DN in this configuration easily causes the base DN to be appended twice.
2. **memberFullDn** must be the user's actual DN because **groupOfNames.member** stores full DNs, not just uids.
3. **Rdn("uid", uid)** escapes the RDN value; the application must still verify permission to add members and ensure uid belongs to an allowed branch.
4. **ADD_ATTRIBUTE** instructs the LDAP server directly to add just one **value** to member. Two requests adding **two different DNs** do not overwrite the entire set over one another.
5. The call can still fail due to ACLs, schema, non-existent DN, existing member, network issues, or other server policies.

To **remove a specific member**, change the operation to:

~~~java
ModificationItem removeMember = new ModificationItem(
    DirContext.REMOVE_ATTRIBUTE,
    new BasicAttribute("member", memberFullDn.toString())
);
ldapTemplate.modifyAttributes(
    groupRelativeDn, new ModificationItem[]{removeMember});
~~~

The variables above belong to the same illustrative method scope. **REMOVE_ATTRIBUTE** with a specific value avoids deleting the entire attribute. If the value no longer exists, the directory may return **noSuchAttribute (16)**; if the business logic treats "already absent" as success, handle it explicitly according to your idempotency policy.

### 6.1. Direct JNDI Can Do the Same Thing

When not using Spring LDAP, **DirContext.modifyAttributes(...)** accepts the same **ModificationItem[]** type:

~~~java
import javax.naming.NamingException;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

public final class RawLdapWriter {
    // context supplied by caller, already bound over a TLS connection.
    public static void addMember(DirContext context)
            throws NamingException {
        context.modifyAttributes(
            "cn=developers,ou=groups,dc=example,dc=org",
            new ModificationItem[]{
                new ModificationItem(
                    DirContext.ADD_ATTRIBUTE,
                    new BasicAttribute(
                        "member",
                        "uid=an,ou=people,dc=example,dc=org")
                )
            }
        );
    }
}
~~~

In a real application, the caller must initialize **DirContext** with provider/bind/TLS settings and close the context after use. Spring LDAP manages contexts and translates exceptions, while **ADD/DELETE/REPLACE semantics are governed by the LDAP protocol and server**.

### 6.2. One Modify with Multiple Changes Remains Atomic

For example, adding a member and updating a note as one logical operation on **the same entry**:

~~~java
ModificationItem[] modifications = {
    new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute(
            "member", "uid=an,ou=people,dc=example,dc=org")),
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute(
            "description", "Team members maintained by HR"))
};

ldapTemplate.modifyAttributes(
    "cn=developers,ou=groups",
    modifications
);
~~~

Under LDAPv3, this list is applied atomically to **one entry**. However, if another request concurrently modifies **description**, the REPLACE operation in this example can still overwrite that request's value. Grouping multiple changes into one Modify only guarantees atomicity **within a single request**, and does not prevent lost updates **between two requests**.

## 7. When Are ADD/DELETE Enough, and When Is Conflict Checking Needed?

An update operation should express the **smallest business intent** rather than rewriting all currently visible data:

| Requirement | Preferred Approach | Considerations |
| --- | --- | --- |
| Add a member to a group | **ADD member=DN** | May fail if the value already exists |
| Remove a member | **DELETE member=DN** | May fail if the value does not exist; check constraint against removing the last member |
| Add a backup email to a multi-valued attribute | **ADD** the exact value | Schema may limit count or value types |
| Update a single-valued phone number | **REPLACE** with conflict check if multiple writers exist | Two different values cannot be kept simultaneously in a single-valued attribute |
| Replace the **entire member list** by administrative decision | **REPLACE** with version condition / locking policy | Replacement must rely on a snapshot verified to still be current |
| Modify multiple attributes of one entry as one command | **One LDAP Modify** with multiple items | Atomic within the request, but does not protect against other requests |
| Bulk synchronization across multiple entries | Design idempotency, write partitioning, and coordination | Standard LDAP Modify is not an ACID transaction across multiple entries |

There is no single solution for all forms of contention:

- **Value-level ADD/DELETE** is especially effective when independent requests add or remove different values of a multi-valued attribute.
- **Server-side conflict checking** is required when the application replaces the entire set of values or two actors edit **the same value**.
- **Serializing** changes per DN at the application layer can help if all writers truly go through the same coordination mechanism. A lock in one JVM does not protect against other instances or external LDAP administration tools.

## 8. Optimistic Concurrency: Checking Conditions Directly on the Server

For operations that genuinely require **REPLACE of the entire attribute**, a more robust approach is a **conditional update**: "only write if the entry has not changed since I read it".

LDAP provides the **Assertion Control** described in **RFC 4528**, with OID **1.3.6.1.1.12**. When the server supports it and the client attaches the appropriate control to the Modify request, the server evaluates the condition before modifying the entry as **one atomic operation**. If the condition is false, the server returns **assertionFailed (LDAP result code 122)** instead of applying the change.

~~~mermaid
flowchart TD
    A["Read member along with version V"] --> B["Prepare new list"]
    B --> C["Send Modify + Assertion Control: is version still V?"]
    C --> D{"Condition matches on server?"}
    D -->|Yes| E["Apply REPLACE and update version atomically"]
    D -->|No| F["assertionFailed 122, no write"]
    F --> G["Re-read, merge, or let user resolve"]
~~~

### 8.1. Design-Level Example of a Versioning Mechanism

Suppose an organization defines a dedicated **appRevision** attribute in its schema, with ACLs allowing reads and restricting version writes to the managing application:

~~~text
T0: read entry with appRevision = 8
T1: another writer updates member and sets appRevision = 9
T2: our request:
      Assertion: (appRevision=8)
      Modify:
        REPLACE member = intended value set
        REPLACE appRevision = 9
T3: server sees appRevision = 9 -> rejects, makes no changes
T4: client reloads data and resolves conflict
~~~

If no other writer updated the entry between T0 and T2, the server allows the Modify and replaces both member and revision in **one atomic request**. Two writers that both read revision 8 cannot both succeed when both assert 8 and transition revision to 9 on the same server honoring the Assertion Control.

**appRevision is only an illustrative attribute name**, not a standard attribute present in every LDAP server. Implementing this in practice requires schema design, consistent version generation rules, ACLs preventing out-of-band revision edits, and testing server/client support. Never add an attribute name to an entry unless the schema permits it.

To inspect whether the server advertises the Assertion Control:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -b "" -s base '(objectClass=*)' supportedControl
~~~

Look for **1.3.6.1.1.12** in **supportedControl**. Some servers advertise controls based on client privileges or configuration; verify on the target server. When strict consistency is required, the Assertion Control's **criticality** should be set appropriately so the update does not silently execute if the server lacks support for the control.

**Do not use a separate read → ldapcompare → modify** sequence as a replacement for this mechanism: between the compare and the Modify there is still a race-condition window.

### 8.2. Should modifyTimestamp or entryUUID Be Used as a Version?

- **entryUUID** is typically used as a stable entry identifier on some servers; it is **not a change version**. It does not detect whether an entry was edited after being read.
- **modifyTimestamp** is an operational attribute reflecting the update time as maintained by the server. However, it has limitations regarding resolution, implementation behavior, read permissions, and replication; it should not be treated as a strong optimistic locking mechanism without verification.
- **@Id** in Spring Data LDAP stores the DN or entry identifier, **not a version key**. Do not assume repository **save(...)** has a **@Version** mechanism like Spring Data JPA; only rely on concurrency capabilities verified for both the library and directory.

For conflict-sensitive workloads, choose a genuinely suitable change token, enforce the check on the server side, and define clearly what happens when receiving **assertionFailed**. Never blindly retry the old REPLACE payload, because retrying simply repeats the attempt to overwrite newer data.

## 9. Practical Scenarios Deserving Special Attention

### 9.1. Admin UI with a Full-Entry Edit Form

Admin A opens the form to update an email at 09:00; Admin B updates the phone number at 09:01; A clicks Save at 09:03. If the form submits all old fields and the backend syncs the entire object back to the directory, the phone number can be reverted to the old value.

Solution: have the backend determine **which fields actually changed** and apply Modify only to those fields; if both actors edited the same field, use conflict detection or an explicit last-write-wins policy. Do not rely on comparing an old UI snapshot to guarantee safety against concurrent writes.

### 9.2. Synchronizing Group Members from Two Systems

The HR system adds members based on department, while the project system adds members based on assignments. If each system periodically performs **REPLACE on the entire member list** from its own source data, the two systems can continually erase each other's changes. Establish **data ownership** by value set or separate groups, use **ADD/DELETE** deltas where appropriate, or synchronize through a single coordinator source.

### 9.3. Multiple Application Instances

Two Spring Boot pods can read the same entry and save close together. **synchronized**, **ReentrantLock**, or an in-memory cache within one instance cannot coordinate across all instances. LDAP-server mechanisms such as value-level Modify and Assertion Control operate right where the data is updated.

### 9.4. Directories with Multiple Servers or Replication

When a client reads from replica A and writes to server B, it may encounter out-of-sync data. Replication delay, multi-master topologies, and product-specific conflict resolution policies **differ** from the single-server lost-update problem. To ensure consistency across multiple servers, verify the directory architecture's capabilities, choose appropriate read/write endpoints, and test under replication lag.

## 10. Designing Safe Update Operations

A reference workflow for a Spring Data LDAP service:

1. **Identify the entry accurately:** determine the DN, the base DN relative to **ContextSource**, and the schema's objectClasses; never construct DNs from unescaped user strings.
2. **Express the exact intent:** "add member X" is ADD, "remove member X" is DELETE, and only "reset the entire list" is REPLACE.
3. **Limit modification scope:** send only the attributes/values that need to change. For LDAP multi-valued attributes, avoid sending a stale snapshot without conflict checking.
4. **Validate business preconditions:** permission to add users, group existence, user belonging to an allowed branch, avoiding empty groups, and other business rules.
5. **Select concurrency protection:** delta operations suffice for independent value changes; full-set replacement requires server-side compare-and-modify or equivalent writer coordination.
6. **Distinguish errors:** attributeOrValueExists (20), noSuchAttribute (16), constraintViolation (19), insufficientAccessRights (50), objectClassViolation (65), assertionFailed (122), and connection errors each require different handling.
7. **Verify the outcome:** when high certainty is needed, re-read the entry from an endpoint with appropriate consistency guarantees; do not treat a "success" response from a REPLACE as proof that no other update was lost.
8. **Maintain security:** use LDAPS/StartTLS with certificate verification, a least-privilege bind DN, parameterized filters, and audit logging sufficient to trace requests without leaking passwords or sensitive data.

### 10.1. Quick Decision Table

| Question | If the answer is "yes" | Recommended Approach |
| --- | --- | --- |
| Only adding one element to a multi-valued attribute? | Yes | Direct **ADD_ATTRIBUTE** |
| Only removing one specific element? | Yes | **REMOVE_ATTRIBUTE** with the value |
| Overwriting the entire value set based on recently read data? | Yes | **REPLACE** with server-side version/condition check |
| Need to update multiple attributes of the same entry together? | Yes | Place multiple items in **one Modify request** |
| Need to update multiple entries as a transaction? | Yes | Design a separate workflow/reconciliation; do not expect one Modify to span entries |
| Multiple instances or multiple writers? | Yes | Avoid local-only locks; verify server-side coordination and replication policy |

## 11. Testing Lost Updates Against an LDAP Directory

Concurrency tests must assert the **final state on the server**, not merely assert that two Java methods did not throw an exception.

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| Two stale snapshots using REPLACE | Read the initial state once for A and B, then write two different lists in order A → B | Demonstrates lost update of A's change |
| Two ADD requests with different values | Reset group to {Linh}, have A add An and B add Bình via ADD | Both An and Bình are present |
| Duplicate ADD value | Send ADD An twice | Second attempt reports already exists or is handled idempotently per service policy |
| DELETE a single value | Group has {Linh, An, Bình}, delete An | Linh and Bình remain |
| REPLACE with assertion | Two requests both read revision 8 and send Modify asserting revision=8 | At most one succeeds; the other receives a conflict |
| Remove the last member | With groupOfNames having only one member, request deleting that value | Server rejects if the result violates schema |
| Missing write permission | Bind with a read-only account and MODIFY member | Server rejects, data unchanged |
| Replication delay | Read/write across multiple servers in a test topology | Observe real consistency behavior rather than assuming single-server behavior |

For deterministic tests, you do not need to spawn hundreds of threads or insert random **sleep** calls. You can pre-load **two identical data snapshots**, control the order of write commands, and inspect the LDAP state after each command. Then add integration tests with a **barrier** synchronizing two writers and collecting each request's outcome to verify behavior under real contention.

With Spring, tests mocking **LdapRepository** only exercise service logic and cannot prove that LDAP Modify has the right semantics or that the server supports Assertion Control. Integration tests against a **real/embedded directory** with matching schema, ACLs, and controls are necessary. If production uses OpenLDAP, include matching OpenLDAP tests because another embedded server may handle controls and permissions differently.

Example evaluation criteria for two ADD commands:

~~~text
Initial:       member = {Linh}
Execute A:     ADD member An
Execute B:     ADD member Bình
Expected:      member = {Linh, An, Bình}
Not required:  fixed listing order of member values
~~~

Most multi-valued LDAP attributes do not guarantee meaningful ordering. In tests, compare **sets of values**, not the line order of **member** entries returned by ldapsearch.

## 12. Common Pitfalls and Review Questions

**Pitfall 1 — "LDAP Modify is atomic, so lost updates definitely cannot happen."** A Modify is atomic within the entry being modified, yet two independent Modifies can still overwrite each other's results.

**Pitfall 2 — "Re-reading the entry right before REPLACE is enough."** Another writer can still write after the final read and before the Modify command. This is a **time-of-check to time-of-use** bug.

**Pitfall 3 — "Repository.save(...) always protects concurrency like an ORM with @Version."** Never assume from method names. Inspect the exact version, actual LDAP requests sent, and whether conflict detection is configured.

**Pitfall 4 — "To remove one member, use delete member without a value."** That deletes the entire attribute; to remove one value you must specify the DN to delete.

**Pitfall 5 — "Success means there is no consistency problem."** Lost updates can occur even when both requests return success and LDAP remains schema-valid.

**Self-Check Questions:**

1. Why can two users concurrently adding members via REPLACE cause a lost update?
2. What is the difference between the atomicity of **one Modify request** and a **read–modify–write** sequence?
3. When should **ADD_ATTRIBUTE**, **REMOVE_ATTRIBUTE**, and **REPLACE_ATTRIBUTE** be used?
4. If two users edit the single-valued **telephoneNumber** attribute concurrently, does ADD resolve the conflict?
5. Why do **entryUUID** and **DN** not inherently act as an entry version?
6. How does Assertion Control address the race-condition window? What should the client do upon receiving **assertionFailed 122**?
7. Why are integration tests against an LDAP server needed instead of only mocking the repository?

## 13. Summary and References

**The risk of lost updates when replacing an entire attribute** arises when multiple clients read stale snapshots and send **REPLACE** for the same LDAP attribute. For multi-valued attributes such as **groupOfNames.member**, a better approach for independent changes is usually **value-level ADD/DELETE**. When replacing the entire data set or editing the same single-valued attribute is required, conflicts must be detected **directly on the server**, such as via LDAP Assertion Control if supported by the directory. Distinguish the atomicity of an individual Modify request from the consistency of the overall business process.

References:

- [RFC 4511 — LDAPv3 Modify Operation](https://www.rfc-editor.org/rfc/rfc4511.html#section-4.6): add/delete/replace semantics and atomicity of modifications within a single request.
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528.html): conditional execution of operations, OID **1.3.6.1.1.12**, and **assertionFailed** result.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): **modifyAttributes(...)** overloads, **lookupContext(...)**, and ODM operations.
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html): attribute updates via LDAP Modify and supporting APIs.
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/): repository model and mapping objects to LDAP entries.
