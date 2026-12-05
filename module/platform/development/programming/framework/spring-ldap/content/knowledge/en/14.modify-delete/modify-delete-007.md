# Preconditions Before Updating or Deleting an Entry with Spring LDAP

In Spring LDAP, **LdapTemplate.modifyAttributes(...)** updates an entry's attributes and **LdapTemplate.unbind(...)** deletes the entry at a distinguished name (DN). These two calls look simple, but in a multi-user environment, a write is only safe when the application verifies **which entry** is being affected, **who** has permission to act, **what state** allows the change, and **whether the data still matches what the user saw when making the decision**.

For example, an administrator wants to change the display name of employee **E102** at DN **uid=an,ou=people,dc=example,dc=org**. While the request is in flight, that account might have changed departments, changed status, been deleted, or been recreated at the same DN. If the application only checks the DN string and runs update/delete immediately, it risks modifying or deleting the wrong target.

This lesson focuses on designing and checking **preconditions before updating or deleting** in the **SPRING_LDAP** module, combining DNs, schemas, ACLs, authentication, and entry operations with **LdapTemplate**. Application-side checks help catch errors and enforce business rules; when you must guarantee no change happens between checking and writing, you must use conditional mechanisms enforced by the **LDAP server within the same write operation**.

## 1. Distinguishing Precondition Categories

An update or delete request should clearly establish the following preconditions:

| Condition Group | Question to Answer | Example |
| --- | --- | --- |
| **Identity and scope** | Does the DN belong to a managed subtree? Is the entry the exact requested entity? | Act only under **ou=people**, verify **employeeNumber=E102**. |
| **Existence** | Does the entry still exist and can it be read at that DN? | Return **NOT_FOUND** if the entry no longer exists. |
| **Business state** | Does the current state allow the operation? | Delete only after access revocation and retention period. |
| **Schema and validity** | Does the change comply with objectClass, data types, single/multi-value rules, and required attributes? | Do not remove **sn** while the entry's schema requires it. |
| **Access permissions** | Is the caller authorized by the app, and does the LDAP bind identity have write permissions? | Administrators may only edit their assigned branch. |
| **Write contention** | Does the entry still match the state confirmed by the user? | Expected version matches current version before **Modify/Delete**. |
| **Related constraints** | Do child entries, groups, or external systems depend on it? | Do not delete an OU containing child entries; handle group references per policy. |
| **Operations and audit** | If a timeout or error occurs, can the final outcome be determined? | Store request ID, immutable DN/ID, actor, and reconciliation status. |

These are not all checked in the same way. **Input validation** belongs in the application; **LDAP schema and permissions** must be enforced by the LDAP server; **concurrency preconditions** requiring atomicity must be enforced when the server processes the write command.

## 2. Resolving the Right DN and Entry Identity

### Building Structured DNs and Restricting Scope

Suppose **ContextSource** has base DN **dc=example,dc=org**. When updating a user, the application can construct a relative DN as follows:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "an"; // Validated and normalized according to business rules.
Name personDn = LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", uid)
        .build();
// uid=an,ou=people (relative to ContextSource's base)
~~~

Use **LdapNameBuilder** to construct RDNs and escape values per LDAP rules; avoid concatenating DNs from raw user strings. In admin APIs, never let clients pass an arbitrary full DN to delete: map a business identifier to the configured branch. If accepting a DN is unavoidable, parse it with **LdapName** and check ancestor/descendant relationships by RDN components rather than calling **endsWith** on raw strings.

A DN identifies a **location**, not necessarily a **long-lived identity**. An entry can be renamed/moved to a different DN, deleted and recreated under the same name (the **ABA** problem), or have its **uid** reassigned. For sensitive operations, store an immutable, non-reused identifier such as a system-managed business ID or **entryUUID** if provided by the server; some directories use another attribute such as **objectGUID**. Always verify the expected identity before writing.

### Do Not Infer Write Rights from Read Visibility

Being able to read an entry does not mean the caller may modify or delete it. The application must authorize the **requesting user** per business rules; the LDAP server still checks ACLs for the **bound service account**. A privileged bind account never substitutes for authentication and authorization at the API layer.

Before executing the operation, verify clearly:

1. **Target:** DN is inside an allowed branch and matches the immutable ID.
2. **Data:** new attribute values passed length, format, allowed-value, and schema checks.
3. **State:** account status and dependencies permit modification/deletion.
4. **Expected version:** for conflict-prone operations, the request carries information to detect changes since the user read the data.

## 3. Checks Before Modify

The **modifyAttributes(...)** methods send an LDAP Modify to alter one or more attributes on an entry. The LDAP server applies schema/ACL rules and processes the modification list of **one Modify operation**; the server does not inherently understand business rules like "only active users may be edited" unless expressed server-side.

| Operation Type | Preconditions to Consider | Risk If Ignored |
| --- | --- | --- |
| **REPLACE_ATTRIBUTE** | Valid value; caller authorized; version matches. | Overwrites a change just committed in another session. |
| **ADD_ATTRIBUTE** | Does the attribute allow adding values? Does the value already exist? | **typeOrValueExists** error or corrupted value-set semantics. |
| **REMOVE_ATTRIBUTE** | Does the attribute/value exist? Is it required by schema or used elsewhere? | **noSuchAttribute**/**objectClassViolation** error; loss of critical data. |
| **Multiple changes in one Modify** | Combined changes yield a valid final state; order and expectations are clear. | No cross-entry or cross-service guarantees even when one Modify succeeds. |

Example: when updating **displayName**, the application can replace just that attribute, avoiding sending a full entry copy and accidentally overwriting unrelated attributes.

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem[] changes = {
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("displayName", "An Nguyen"))
};

ldapTemplate.modifyAttributes(personDn, changes);
~~~

**Warning:** This snippet only shows Modify syntax. By itself, it does not guarantee "right person", "right state", or "nobody modified concurrently". For write preconditions, add validation and—when atomicity is needed—the mechanism in section 5.

## 4. Checks Before Delete

Deleting an entry is riskier than modifying an attribute because all information at that DN can be lost. Before calling **ldapTemplate.unbind(dn)**, define a clear deletion policy:

- **Right target:** DN is in an allowed branch and the immutable ID still matches. Never delete based on broad search results or display names alone.
- **Authorized to delete:** caller has permission; target is not a protected object; data retention and approval rules (if any) are satisfied.
- **No overlooked dependencies:** check groups, reference attributes, linked identities in external apps, or sync pipelines. LDAP does not automatically clean up all business references.
- **Right timing:** delete only if state/version has not changed since confirmation. Deleting at a DN after the old entry was replaced could delete a brand-new entry by mistake.
- **Appropriate delete mode:** **unbind(dn)** targets a single entry. Standard LDAP Delete cannot delete an entry with children; the server reports **notAllowedOnNonLeaf**. Never enable recursive deletion without explicit requirements and strict controls.

~~~java
// Call only after verifying preconditions per design.
ldapTemplate.unbind(personDn);
~~~

**Hard delete** (removing from LDAP) and **soft delete** (marking disabled / moving to an archive subtree) are distinct business decisions. Soft delete is viable only when schema, directory policy, ACLs, and downstream systems support that state or storage location. Never add a custom **deleted** attribute to an entry if the schema forbids it.

When retrying a delete request, **NameNotFoundException** can mean either "the previous command already deleted it" or "the DN/ID was wrong from the start". Treat it as idempotent success only when the system has evidence of the target identity and policy allows repeated deletes; otherwise, reconcile.

## 5. Race Conditions: Check-Then-Write Is Not Conditional Writing

A common flow:

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant S as LDAP server
    participant B as Client B
    A->>S: Lookup uid=an, status active, version 17
    S-->>A: Read succeeds
    B->>S: Modify status disabled, version 18
    S-->>B: Write succeeds
    A->>S: Delete uid=an
    S-->>A: Delete succeeds (if no server-side precondition)
~~~

Client A checked **active** status, yet that result was only true at read time. This is **time-of-check to time-of-use (TOCTOU)**. Calling **lookup(...)** followed by **modifyAttributes(...)** or **unbind(...)** issues two independent LDAP requests; between them, another process can write.

### A Stronger Mechanism: LDAP Assertion Control

**LDAP Assertion Control** per **RFC 4528**, OID **1.3.6.1.1.12**, attaches a filter expression to a Modify or Delete request. When supported by the server and permitted for the request, the server evaluates the filter against the target entry at the moment it processes the operation, writing only if the condition matches. Otherwise, the server returns **assertionFailed (122)**. This is useful for implementing **compare-and-set (CAS)** when the application must avoid writing over stale data.

Conceptual *protocol illustration*, not directly runnable Java syntax:

~~~text
Previously read request:
  DN:         uid=an,ou=people
  entryUUID:  6d321...     (immutable ID, e.g. server-provided)
  appVersion: 17           (application-specific version attribute allowed by schema)

Single LDAP Modify:
  assertion filter: (&(entryUUID=6d321...)(appVersion=17))
  replace displayName: "An Nguyen"
  replace appVersion:  "18"

Single LDAP Delete:
  assertion filter: (&(entryUUID=6d321...)(appVersion=17))
  delete entry uid=an,ou=people
~~~

Condition evaluation and the write happen in **the same LDAP operation**. When two clients both expect version 17, the first writer advances the entry to version 18; the second client is rejected because the assertion no longer matches. If the entry is deleted and recreated at the same DN with a different **entryUUID**, the stale assertion also prevents deleting the new entry.

Several important implementation prerequisites apply:

1. **Check server support:** inspect Root DSE capabilities (**supportedControl**) or vendor documentation; never assume every LDAP server, version, or configuration supports Assertion Control.
2. **Check schema:** **appVersion** in the example is an illustrative application attribute that must be permitted by schema and modified only by controlled write flows. **entryUUID** or **objectGUID** varies by directory and may differ in retrieval or filter usage.
3. **Do not treat raw filter strings as control bytes:** the Assertion Control filter must be BER-encoded per the LDAP protocol. When integrating through Spring LDAP/JNDI, use compatible request controls and context processors for your library/provider version; never treat a UTF-8 filter string as valid ASN.1 payload.
4. **Never silently drop the precondition:** if a high-risk operation requires CAS and the server does not support or rejects the control, fail explicitly or route to an appropriate workflow. Do not silently fall back to check-then-write as if atomicity still held.
5. **Choose a reliable version marker:** **modifyTimestamp** is a helpful operational attribute for tracking, but its resolution, update behavior, and differences across directories may not meet CAS requirements; it is not always a monotonic version counter. Use an application-managed monotonic version or server-provided concurrency mechanism when strict guarantees are required.

**Pre-Read/Post-Read Controls** (RFC 4527), where supported by the server, help capture attribute snapshots before/after an operation. They **do not replace** Assertion Control preconditions. Likewise, sending **LDAP Compare** before Modify/Delete still involves two separate round trips with the same TOCTOU window.

## 6. Spring LDAP Example: Business Checks Before Operation

The code below shows a service validating **DN**, person identity, and state before modifying or deleting. It assumes the server uses base DN **dc=example,dc=org**, parent entry **ou=people** exists, **uid**/**employeeNumber** are single-valued attributes, and **accountStatus** is permitted by the environment's schema. Using **active** is merely an application policy example.

~~~java
import java.util.Objects;
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class GuardedPersonOperations {
    private final LdapTemplate ldapTemplate;

    public GuardedPersonOperations(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record ExpectedPerson(String uid, String employeeNumber) { }
    private record Snapshot(String uid, String employeeNumber, String status) { }

    public void updateDisplayName(ExpectedPerson person, String newName) {
        Name dn = personDn(person);
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid displayName");
        }
        checkPerson(dn, person);

        ModificationItem[] changes = {
            new ModificationItem(
                    DirContext.REPLACE_ATTRIBUTE,
                    new BasicAttribute("displayName", newName))
        };
        ldapTemplate.modifyAttributes(dn, changes);
    }

    public void deleteLeaf(ExpectedPerson person) {
        Name dn = personDn(person);
        checkPerson(dn, person);
        // Single LDAP Delete; server rejects if the entry has children.
        ldapTemplate.unbind(dn);
    }

    private Name personDn(ExpectedPerson person) {
        Objects.requireNonNull(person, "person");
        if (person.uid() == null
                || !person.uid().matches("[a-z0-9._-]{1,64}")
                || person.employeeNumber() == null
                || person.employeeNumber().isBlank()) {
            throw new IllegalArgumentException("Invalid identity information");
        }
        return LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", person.uid())
                .build();
    }

    private void checkPerson(Name dn, ExpectedPerson expected) {
        Snapshot actual = ldapTemplate.lookup(
                dn,
                (AttributesMapper<Snapshot>) attrs ->
                    new Snapshot(
                            stringAttr(attrs, "uid"),
                            stringAttr(attrs, "employeeNumber"),
                            stringAttr(attrs, "accountStatus"))
        );
        if (!expected.uid().equals(actual.uid())
                || !expected.employeeNumber().equals(actual.employeeNumber())) {
            throw new IllegalStateException("Entry identity does not match");
        }
        if (!"active".equalsIgnoreCase(actual.status())) {
            throw new IllegalStateException("Entry state does not permit modify/delete");
        }
    }

    private static String stringAttr(Attributes attrs, String name)
            throws NamingException {
        Attribute value = attrs.get(name);
        return (value == null || value.size() != 1)
                ? null : String.valueOf(value.get());
    }
}
~~~

This example illustrates separating input validation from current-state checks. **It is not yet safe CAS under concurrent client writes**: between **lookup** and **modifyAttributes/unbind**, a TOCTOU window still exists. When strict safety is required, attach Assertion Control with ID/version conditions to the actual write operation, or enforce ownership and serialized write queues guaranteeing the required concurrency invariants.

In real applications, deletion rules often differ from update rules: for example, only **disabled** accounts may be deleted, whereas only **active** accounts may change display names. Therefore, split checks into clearly named policies (such as **canUpdate**, **canDelete**) and test them independently. **accountStatus** is an illustrative attribute, not a universal standard attribute in every LDAP schema.

## 7. Error Handling and Indeterminate Outcomes

| Situation | Response or Handling |
| --- | --- |
| DN not found on lookup | **NOT_FOUND**; map to **HTTP 404** in APIs where appropriate. |
| Immutable ID or business state mismatch | **CONFLICT** or **PRECONDITION_FAILED**; do not write. |
| Assertion Control returns **assertionFailed (122)** | Re-read and show the latest changes, asking the user to re-confirm; APIs may return **HTTP 412** when version preconditions are used. |
| Data violates schema (**constraintViolation**, **objectClassViolation**) | Report data or configuration error; do not retry blindly. |
| LDAP returns **insufficientAccessRights** | Check bind identity permissions and application policy; never auto-retry with a higher-privileged account. |
| LDAP Delete returns **notAllowedOnNonLeaf** | Entry has children; verify tree-handling policy, never auto-enable recursive delete. |
| Timeout or connection drop during Modify/Delete | **UNKNOWN**: the server may have completed the write. Re-read, compare ID/version/state, log, and reconcile before concluding. |

Do not treat every failure as retryable. For transient faults, bounded retries with backoff may be appropriate, but design around **the idempotency characteristics of each operation**:

- **REPLACE** with the same value may yield the same final attribute state, yet still emit events, update operational attributes, or violate version expectations.
- **ADD** of an existing value may report **typeOrValueExists**; **REMOVE** of an already absent value may report **noSuchAttribute**. Never conclude success from an exception alone without reconciling.
- **Delete** hitting a timeout followed by **not found** on retry does not prove the earlier attempt succeeded, especially if DNs can be reused or read replicas lag.
- With version-asserted operations, retrying after the first request actually succeeded can fail with **assertionFailed** because the version already changed. Reconcile using request ID, immutable identity, and desired final state; do not jump to a conflict conclusion before checking whether the prior write landed.

One effective pattern at the application layer is persistently recording **request ID**, target identity, expected version, and final status. Define **CREATED/UPDATED/DELETED**, **NO_CHANGE**, **NOT_FOUND**, **CONFLICT**, and **UNKNOWN** statuses per actual API semantics. When a network operation ends ambiguously, storing **UNKNOWN** and reconciling is safer than prematurely reporting either success or failure.

## 8. Security, Auditing, and Testing

To prevent unintended modifications, the LDAP account configured in **ContextSource** should hold least-privilege permissions restricted to the managed subtree. Use **LDAPS or StartTLS** appropriate for the directory; never write passwords or tokens to logs. Audit records should capture initiator, request ID, entry identity, DN at execution time, operation, expected version, outcome, and sanitized error codes. Reading sensitive attributes for precondition checks must comply with ACLs and data governance policies.

Key integration test scenarios:

| Scenario | Expected Outcome |
| --- | --- |
| Invalid or out-of-scope DN/uid | Rejected before writing; directory unchanged. |
| Valid DN but different **employeeNumber** | Rejected due to identity mismatch; entry unchanged. |
| Entry state disallows operation | Rejected; Modify/Delete is not successfully executed. |
| Valid attribute update on matching entry | Only the specified attribute changes; schema remains valid. |
| Attempt deleting parent entry with children | Rejected by server; no recursive deletion occurs. |
| Two clients concurrently submit version 17 updates via assertion | Only the operation matching at write time succeeds; the other receives **assertionFailed**. |
| Client A reads active, Client B disables, then Client A deletes | With atomic precondition, the delete is properly rejected. |
| Entry deleted and recreated at same DN with new ID | Stale request cannot modify/delete the new entry. |
| Response lost after server committed the write | System reconciles cleanly without dangerously acting on the wrong target. |
| Server does not support Assertion Control | CAS-required path stops with a clear error; never silently downgrades protection. |

When running tests, use an LDAP server sufficiently close to the deployment environment to verify schemas, ACLs, request controls, and specific error codes. **Mocking LdapTemplate** only tests Java call logic and cannot prove concurrency behavior or LDAP server enforcement.

## Key Takeaways

Before every **Modify** or **Delete** in Spring LDAP, verify **the right DN, right identity, right permissions, right state, and valid data**. Checking with **lookup(...)** helps produce accurate errors and enforce business policies, yet cannot prevent races between reading and writing. For operations needing atomic preconditions, use server-supported mechanisms such as **LDAP Assertion Control** paired with immutable identifiers and managed versions. On timeouts or retries, record an indeterminate state and reconcile before continuing so you never update or delete the wrong entry.
