# Do Not Assume JPA-Style @Version and Optimistic Locking

When building a **Spring Data LDAP** application, developers familiar with **Spring Data JPA** might assume that simply adding **@Version** to a field makes **repository.save(...)** check the version before writing. This assumption is **unsafe** for LDAP. A directory is not a relational database managed by Hibernate/JPA; **DN**, **objectClass**, **schema**, **LDAP Modify**, and **LDAP Controls** have their own semantics. A request that reads an entry, mutates a Java object, and writes it back can overwrite another request's changes, even when every LDAP command returns success.

This lesson belongs to the **Concurrency and Consistency** chapter of the **SPRING_DATA_LDAP** module. The goal is to clearly distinguish JPA optimistic locking from mechanisms that actually exist on a directory: **atomic LDAP Modify for a single entry**, **delta** updates for multi-valued attributes, **Assertion Control (RFC 4528)** for conditional updates when supported by the server, and strategies for handling **race conditions**, **replication**, **DN renames**, and **timeouts** when using **LdapRepository/LdapTemplate**.

> **Key takeaway:** There is no default guarantee that **@Version** on an LDAP entity causes a repository to attach a version condition to write commands, auto-increment the version, and throw **OptimisticLockingFailureException** like a JPA entity. To guard against concurrent overwrites, verify LDAP server capabilities and implement an appropriate write condition on **the Modify/Delete/ModifyDN operation itself**.

## 1. How Does Optimistic Locking Work in JPA?

In a JPA entity, **@Version** has semantics enforced by the JPA provider:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class JpaAccount {
    @Id
    private Long id;

    private String displayName;

    @Version
    private long version;

    // Constructors, getters, and setters omitted.
}
~~~

When two transactions both read **version = 5**, the framework can execute an update equivalent to:

~~~sql
UPDATE account
   SET display_name = ?, version = 6
 WHERE id = ? AND version = 5;
~~~

The transaction that updates successfully advances the version to **6**. The other transaction relying on version **5** cannot update the same row under the old condition; the JPA provider detects the conflict when the affected row count does not match expectations and raises an optimistic locking failure.

Here, the guarantee does not come solely from the annotation. It comes from **three cooperating elements**:

1. **Mapping** identifies the version attribute and ID.
2. **Persistence provider** generates write operations carrying a **version condition**.
3. **Database** evaluates the condition atomically together with the write operation.

Without step 2 or 3, merely having a field named **version** in Java does not protect the data.

## 2. Spring Data LDAP Does Not Provide the Same @Version Contract Automatically

Spring LDAP ODM uses annotations from the **org.springframework.ldap.odm.annotations** package. Key annotations include **@Entry**, **@Id**, **@Attribute**, **@DnAttribute**, and **@Transient**; **@Id** is reserved for the **entry's DN**, typed as **javax.naming.Name**.

Example valid LDAP entity:

~~~java
import java.util.Set;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private Set<String> emails;

    // No-arg constructor, getters/setters omitted.
}
~~~

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
    Optional<DirectoryPerson> findByUid(String uid);
}
~~~

**Do not place a @Version field on the example and assume it takes effect.** There are two annotations learners commonly encounter in the Java ecosystem:

| Annotation | Proper Context | Does It Automatically Enable Optimistic Locking for Spring LDAP ODM? |
| --- | --- | --- |
| **jakarta.persistence.Version** | JPA entities managed by a JPA provider | **No** |
| **org.springframework.data.annotation.Version** | Certain Spring Data modules with store-specific version support | **No automatic guarantee for LDAP repositories** |
| **org.springframework.ldap.odm.annotations.Id** | DN of the LDAP entry | **No**; an ID is not a version |
| **org.springframework.ldap.odm.annotations.Attribute** | Maps an LDAP attribute | **No**; data mapping does not imply concurrent-change checking |

If you add a Java field named **version** without designing the LDAP schema, remember that ODM may map fields according to its rules. An invalid field risks causing **save/update** to violate the schema or write unintended values. Use **@Transient** for non-persisted fields and introduce a business version attribute into the schema only with a concrete plan.

### 2.1. Why the `save` Method Name Easily Misleads

The repository API allows familiar syntax:

~~~java
DirectoryPerson person =
    personRepository.findByUid("linh").orElseThrow();
// Update via a valid entity setter:
person.setCommonName("Linh N.");
personRepository.save(person);
~~~

This code uses the **setCommonName(...)** setter (getters/setters must be added to the illustrative class above). The two calls **find** and **save** are two separate operations; another writer can modify the directory in between.

At the ODM layer, updating may involve re-reading the current state and computing **ModificationItem**s for changed attributes. That is **not equivalent** to a SQL statement with **WHERE version = oldVersion**. If the Java object holds stale data compared to the server, diffing and writing can still lose another client's changes. Detailed behavior depends on the method and library version; never infer safety from the name **save**.

## 3. Lost Update: Two Requests Reading the Same LDAP Entry

Suppose the initial entry is:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
description: Initial
mail: linh@lab.example
~~~

Two requests read the same state at time **T0**:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant L as LDAP server
    participant B as Request B
    A->>L: Read description=Initial
    L-->>A: Initial
    B->>L: Read description=Initial
    L-->>B: Initial
    A->>L: Modify REPLACE description=A
    L-->>A: success
    B->>L: Modify REPLACE description=B
    L-->>B: success
    Note over L: Finally description=B
    Note over A,B: A does not know value A was overwritten
~~~

| Time | Request A | Request B | LDAP server |
| --- | --- | --- | --- |
| T0 | Reads **Initial** | Reads **Initial** | Initial |
| T1 | Prepares A | Prepares B from stale snapshot | Initial |
| T2 | **REPLACE** to A, success | Has not written yet | A |
| T3 | Complete | **REPLACE** to B, success | B |

Both Modify commands can be valid and succeed. **LDAP does not know on its own that request B is relying on a snapshot from before A's change** unless request B carries a checking condition. This is a **lost update**.

### 3.1. Lost Updates Do Not Happen Only with a Single String

For an LDAP group with multi-valued **member**:

~~~text
Initial:
  member = {Linh}

Request A reads {Linh} and adds An:
  REPLACE member = {Linh, An}

Request B also reads {Linh} and adds Bình:
  REPLACE member = {Linh, Bình}

If B writes last:
  member = {Linh, Bình}  // An is lost
~~~

Changing the Java field from **List<String>** to **Set<Name>** does not solve this conflict. **Set** represents the unordered nature of the attribute, not a check-and-set write operation.

### 3.2. Duplicate DN and Re-Created Entries

A DN can change upon rename/move. If an entry is deleted and recreated with the same DN, it is not automatically the same old object. **entryUUID** in OpenLDAP or **objectGUID** in Active Directory helps identify an object over its lifetime, yet **is not a version number**: the same object can be modified many times while its UUID/GUID stays unchanged.

## 4. How Atomic Is LDAP Modify?

Under LDAPv3, **a single ModifyRequest** targeting **a single entry** can carry a list of attribute changes. The LDAP server applies modifications in the request's order and must guarantee that **either all changes in the request succeed or none are applied**. This is helpful, though it is not a transaction spanning multiple operations.

Example of a single request:

~~~text
ModifyRequest on uid=linh,ou=people,...
  1. REPLACE description = "Approved"
  2. REPLACE mail = "linh.work@lab.example"

One request -> server evaluates and executes as one atomic unit on the entry.
~~~

Conversely:

~~~text
Request 1: Read entry
Request 2: Modify description
Request 3: Modify mail
~~~

These three requests **are not wrapped into an ACID transaction** merely because they execute sequentially in the same Java method or the same **LdapTemplate.executeReadWrite(...)** callback.

| Behavior | What Guarantee Exists? |
| --- | --- |
| One ModifyRequest with multiple ModificationItems on the same entry | Server must process the modifications in the request as one atomic operation |
| Read, then Modify in two requests | **Not atomic**; another writer can intervene |
| Compare, then Modify | **Not atomic**; has a TOCTOU gap |
| Two Modifies on two different entries | No shared transaction by default |
| Repository.find then repository.save | No optimistic locking by default |
| LDAP callback sharing the same DirContext | Sharing a context does not mean the entry is locked |

**Distinguish the goals:** The **atomicity of a single ModifyRequest** is not an **isolation** guarantee for a multi-client read–compute–write sequence.

## 5. Simple Measure: Send Delta Changes, Not REPLACE Everything

When you only need to **add one member** to a group, do not read the whole set and REPLACE with an edited copy. Use LDAP **ADD_ATTRIBUTE** directly:

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

public final class GroupMembershipService {
    private final LdapTemplate ldapTemplate;

    public GroupMembershipService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void addMember(String fullMemberDn) {
        ModificationItem add = new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("member", fullMemberDn)
        );

        // ContextSource base: dc=lab,dc=example.
        ldapTemplate.modifyAttributes(
            "cn=developers,ou=groups",
            new ModificationItem[]{add}
        );
    }
}
~~~

Assume **fullMemberDn** is a valid DN built via **LdapName/Rdn** or verified from a trusted source. A real implementation must verify the caller's permissions to avoid allowing arbitrary users to be added to groups. **groupOfNames** typically requires at least one **member**.

Two requests that **ADD two different members** generally do not wipe out each other's values the way REPLACE from a stale snapshot does. The LDAP server applies each modification onto the entry's current state.

Details to handle:

- **ADD_ATTRIBUTE** with an existing value may return **attributeOrValueExists (20)**. Depending on your contract, this may indicate the operation was already performed or invalid input.
- **REMOVE_ATTRIBUTE** with a specific value may return **noSuchAttribute (16)** if the value no longer exists.
- If a group requires at least one member, removing the last member can violate the schema.
- Delta operations prevent one class of lost updates, yet **do not enforce complex business preconditions**, such as "add only if total members do not exceed 10" or "modify only if description has not changed".

### 5.1. One ModifyRequest Containing Multiple Related Changes

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem[] modifications = {
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("description", "Approved")
    ),
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", "linh.work@lab.example")
    )
};

ldapTemplate.modifyAttributes(
    "uid=linh,ou=people",
    modifications
);
~~~

This snippet lives inside a method with **ldapTemplate**; **uid=linh,ou=people** is the DN relative to the ContextSource base. Both changes belong to **one LDAP Modify**. That avoids leaving half of the ModificationItems applied if the request is rejected, yet **still does not check old values**. If two writers write different sets of values, the later request can still overwrite the earlier one.

## 6. Why "Read, Compare, Then Write" Is Not Optimistic Locking

A commonly seen pattern:

~~~java
String latest = readDescriptionFromLdap();
if (latest.equals(expectedDescription)) {
    // Assumed to be safe...
    replaceDescriptionInLdap(newDescription);
}
~~~

The two functions here are **business pseudocode**: one reads LDAP and one performs Modify. Between **reading** and **replacing**, another writer can modify the data.

~~~text
T0: A reads description = initial
T1: B reads description = initial
T2: A checks == initial -> true
T3: B checks == initial -> true
T4: A writes description = A
T5: B writes description = B

Both checks passed, yet A still suffers a lost update.
~~~

This is a **TOCTOU (time of check to time of use)** bug. Reducing the time between the two calls, locking with **synchronized** inside one instance, or re-reading multiple times **does not eliminate races** on the LDAP server. Other applications, other pods, administrators, or external LDAP tools can still modify the same entry.

### 6.1. What About Using LDAP Compare Before Modify?

An LDAP **CompareRequest** can ask the server whether an attribute currently holds a certain value. However, **Compare** and **Modify** are **two separate requests**. After Compare succeeds, another writer can still update the entry before Modify is processed.

**Conclusion:** Compare is useful for read/verification workflows, not as a substitute for a condition evaluated by the server **within the same Modify operation**.

## 7. Creating a Version Field in Java Still Does Not Solve It

Suppose a development team adds a custom LDAP attribute **appRevision** to the schema, setting:

~~~ldif
appRevision: 7
description: Initial
~~~

Two requests read revision **7** and both send:

~~~text
REPLACE description = new value
REPLACE appRevision = 8
~~~

If **neither sends a condition requiring appRevision to still be 7**, both requests can still succeed. The final revision may be **8** while one change is lost. **Client-side incrementing** cannot replace an atomic conditional write.

A usable version mechanism requires:

1. An attribute **permitted by the server schema** with clear comparison semantics.
2. Every writer in the system adhering to the version-update rules.
3. The server checking the **expected version** right inside the write operation.
4. On mismatch, the server **rejecting** instead of silently overwriting.
5. The application handling conflicts rather than treating them as success.

**appRevision is not a standard LDAP attribute guaranteed to exist.** Using it requires designing a schema/objectClass or an equivalent directory-managed mechanism. The example above illustrates the principle, not an LDIF file ready to import into every default OpenLDAP or AD setup.

## 8. LDAP Assertion Control (RFC 4528): Condition and Modify Must Share the Same Request

**RFC 4528** defines the **LDAP Assertion Control**, OID **1.3.6.1.1.12**. This control lets you attach an LDAP filter for the server to evaluate against the operation's **target entry**.

~~~mermaid
flowchart TD
    A["Client reads entry with version=v7"] --> B["Client sends ModifyRequest"]
    B --> C["Attach Assertion Control: appRevision=v7"]
    C --> D{"Server evaluates assertion on entry during Modify"}
    D -->|TRUE| E["Execute Modify + change appRevision to v8"]
    D -->|FALSE or Undefined| F["No change; LDAP assertionFailed (122)"]
    E --> G["Client receives success"]
    F --> H["Client reports conflict, re-reads state"]
~~~

The key difference is that **evaluating the assertion and applying the modification form one atomic action under the RFC**. When two writers both send **appRevision=v7** and the first changes the version to **v8**, the other fails the condition and is rejected with **assertionFailed (122)** — **if the server supports the control** and all writers use it properly.

Properties:

| Assertion Control Property | Details |
| --- | --- |
| OID | **1.3.6.1.1.12** |
| Control value | **BER-encoded filter**, not raw UTF-8 string |
| Criticality | May be TRUE/FALSE per RFC; for safety-critical writes it must be **critical** |
| Condition TRUE | Server lets the operation proceed subject to permissions/schema |
| Condition FALSE or Undefined | **assertionFailed (122)**, operation is not executed |
| Availability | Depends on LDAP server, version, and ACL policy |
| Atomicity scope | Assertion + **one** LDAP operation; does not create a multi-request transaction |

Under the RFC, Assertion Control can accompany **Modify, Add, Delete, ModifyDN**, and certain other operations. Always verify server support and exact semantics, especially around DN changes, referrals, or multiple backends.

### 8.1. Checking Server Control Advertisement

An LDAP server may advertise **supportedControl** in the **Root DSE**. Example with OpenLDAP client:

~~~bash
export LDAP_URI='ldaps://ldap.lab.example:636'
export BIND_DN='uid=reader,ou=services,dc=lab,dc=example'

ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$BIND_DN" -W \
  -b "" -s base '(objectClass=*)' supportedControl
~~~

Look for OID **1.3.6.1.1.12** in the output. Missing OID **is not enough** to conclude no client or identity can use the control, because servers may advertise controls conditionally; conversely, seeing the OID does not prove a bind identity has Modify permission on the target entry. Verify with a **controlled lab operation**.

**Never silently drop the control to "let the write proceed" when the server rejects a critical assertion.** If correctness relies on an atomic write condition, falling back to an unconditional Modify destroys the exact guarantee the application depends on.

### 8.2. Do Not Confuse an LDAP Filter String with a BER Control Value

With JNDI **LdapContext.setRequestControls(...)**, you can construct a request control using **javax.naming.ldap.BasicControl**, but **the control value of Assertion Control is a BER-encoded LDAP Filter**. Passing bytes directly from **"(appRevision=7)".getBytes(UTF_8)** into BasicControl is **invalid under RFC 4528**.

For production implementations, prefer an LDAP SDK with an **AssertionRequestControl** providing a compliant encoder, or a verified BER/filter implementation. If using JNDI and **setRequestControls** on a pooled context, carefully manage request control lifecycle and reset state so subsequent requests are unaffected.

## 9. Testing Assertion Control with ldapmodify in a Lab Environment

This example uses the **description** attribute available in most schemas so you do not have to install custom **appRevision** first to learn the mechanism. This is a **conditional check on description itself**, not a general whole-entry versioning system.

### 9.1. Preparing the Entry and Checking State

Suppose entry **uid=linh,ou=people,dc=lab,dc=example** already exists with one value:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
description: Initial
~~~

The lab LDAP server must already have the suffix and parent OU before importing, plus a **writer** account permitted to read description and Modify the entry. Verify with:

~~~bash
export LDAP_URI='ldaps://ldap.lab.example:636'
export WRITER_DN='uid=writer,ou=services,dc=lab,dc=example'
export PERSON_DN='uid=linh,ou=people,dc=lab,dc=example'

ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$WRITER_DN" -W \
  -b "$PERSON_DN" -s base '(objectClass=*)' dn description
~~~

### 9.2. Preparing an LDAP Modify

Contents of **change-description.ldif**:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modify
replace: description
description: Approved-A
~~~

Run with a **critical assertion**, allowing the update only if the entry currently has **description=Initial**:

~~~bash
ldapmodify -x -H "$LDAP_URI" \
  -D "$WRITER_DN" -W \
  -e '!assert=(description=Initial)' \
  -f change-description.ldif
~~~

In OpenLDAP command-line syntax, **-e** enables general extensions and **!** makes the assertion control **critical**. If the condition is TRUE, the Modify proceeds (subject to ACLs/schema). If the condition no longer matches, a server supporting RFC 4528 returns **assertionFailed (122)**.

Run **the same command** again after the first run changed description to **Approved-A**. On the second run, the assertion **description=Initial** no longer holds, so the write is rejected. This lets you observe server-side write conditions directly.

### 9.3. Limits of Using `description` as a Token

Under typical schemas, **description** can be **multi-valued**. The filter **(description=Initial)** only asserts that **at least one matching value exists**, not that every attribute on the entry is unchanged. If another writer edits **mail** without touching description, this assertion still evaluates to TRUE.

Therefore, to build a **version protecting multiple fields**, design a **single-valued revision attribute maintained by all writers** in your environment's schema/objectClass, and send **REPLACE for both revision and business fields in the same ModifyRequest with an assertion on the old revision**.

## 10. Java: Sending Modify with Assertion Control via an LDAP SDK

**LdapRepository.save(...)** does not automatically attach an Assertion Control for an arbitrary Java field. To perform conditional updates, implement a **dedicated writer** capable of sending request controls alongside LDAP Modify, checking server support, and handling result code **122**. In Java, this can be done at the **JNDI LdapContext** level with a compliant BER-encoded filter, or by using an LDAP SDK with a built-in encoder.

The example below uses the **UnboundID LDAP SDK** to demonstrate the concept. This is an **additional dependency, not a required default part of Spring Data LDAP**; SDK selection must align with your project's operational policies and version constraints.

~~~xml
<!-- Place in the Maven project dependencies; BOM/version managed by the project. -->
<dependency>
    <groupId>com.unboundid</groupId>
    <artifactId>unboundid-ldapsdk</artifactId>
</dependency>
~~~

This Java snippet illustrates **conditionally updating description and revision** with an **appRevision** schema already configured. Assume **connection** is already created and securely bound via LDAPS/StartTLS with required permissions; it never opens a plaintext connection:

~~~java
import com.unboundid.ldap.sdk.Filter;
import com.unboundid.ldap.sdk.LDAPConnection;
import com.unboundid.ldap.sdk.LDAPException;
import com.unboundid.ldap.sdk.Modification;
import com.unboundid.ldap.sdk.ModificationType;
import com.unboundid.ldap.sdk.ModifyRequest;
import com.unboundid.ldap.sdk.ResultCode;
import com.unboundid.ldap.sdk.controls.AssertionRequestControl;

public final class GuardedProfileWriter {

    public void updateDescription(
            LDAPConnection connection,
            String targetDn,
            long expectedRevision,
            String newDescription) throws LDAPException {

        long nextRevision = Math.addExact(expectedRevision, 1L);

        // Both changes belong to the same ModifyRequest.
        ModifyRequest request = new ModifyRequest(
            targetDn,
            new Modification(
                ModificationType.REPLACE,
                "description",
                newDescription
            ),
            new Modification(
                ModificationType.REPLACE,
                "appRevision",
                Long.toString(nextRevision)
            )
        );

        // Filter is BER-encoded by the LDAP SDK per RFC 4528.
        Filter expected = Filter.createEqualityFilter(
            "appRevision",
            Long.toString(expectedRevision)
        );
        request.addControl(new AssertionRequestControl(expected));

        try {
            connection.modify(request);
        } catch (LDAPException ex) {
            if (ResultCode.ASSERTION_FAILED.equals(ex.getResultCode())) {
                throw new DirectoryRevisionConflictException(
                    "Entry changed since it was read", ex);
            }
            throw ex;
        }
    }

    public static final class DirectoryRevisionConflictException
            extends RuntimeException {
        public DirectoryRevisionConflictException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
~~~

**Mandatory prerequisites before using this code:**

1. The server schema defines **appRevision** as single-valued with an appropriate matching rule, and the entry's objectClass allows it.
2. The entry actually has an initial revision, such as **7**, and every writer honoring this contract updates the revision properly.
3. The server **supports Assertion Control (OID 1.3.6.1.1.12)** and the bind account has permission to read/evaluate the asserted attribute as well as Modify permission.
4. The client connects over **LDAPS/StartTLS with certificate verification** and secure bind credentials.
5. Inputs **targetDn**, **newDescription**, and business authorization are validated before writing.

If two writers both call with **expectedRevision=7**, the first succeeding request advances revision to **8**. The other fails the assertion and receives **122**. If another writer ignores the revision or is allowed to edit data without changing revision, this mechanism **cannot detect** that edit. Never promise absolute consistency when external systems write to LDAP outside this contract.

### 10.1. What If You Prefer Not to Add Another LDAP SDK?

You can use JNDI **javax.naming.ldap.LdapContext** with **setRequestControls(...)** and **BasicControl**, provided you supply a valid RFC 4528 **BER-encoded LDAP Filter**. Spring LDAP offers **ContextExecutor** for low-level JNDI access, though not every context wrapper/pool exposes a raw LdapContext cleanly.

If implementing it yourself, you must **verify server/provider support, avoid reusing request controls across unrelated contexts, reset control state appropriately**, close the context, and test against the target directory. An LDAP filter string is **input to encode**, not raw control bytes to drop straight into **BasicControl**.

**Do not hand-roll BER encoding from user input** unless you thoroughly understand ASN.1/LDAP Filters and escaping. If the project forbids extra SDKs, encapsulate it in a dedicated, well-tested JNDI adapter rather than scattering control logic across services.

## 11. Designing a Spring Data LDAP Service with a Conditional Writer

Repositories are ideal for **reading, searching, ODM, and simple CRUD**; conditional writes should be exposed as an explicit service contract rather than hidden inside Java setters.

~~~mermaid
flowchart TD
    A["HTTP PUT /people/{id} + expectedRevision"] --> B["Service: authorize and validate input"]
    B --> C["LDAP reader: DN, profile, current revision"]
    C --> D["Caller builds changes from observed revision"]
    D --> E["Guarded LDAP writer"]
    E --> F["ModifyRequest + critical Assertion Control"]
    F --> G{"LDAP result"}
    G -->|success| H["Return updated profile / new revision"]
    G -->|assertionFailed 122| I["HTTP 409 Conflict or equivalent domain error"]
    G -->|Network, ACL, schema error| J["Classify and handle separately"]
~~~

Example interface expressing the contract without coupling the domain service to UnboundID or JNDI details:

~~~java
public interface ConditionalDirectoryWriter {
    void updateDescription(
        String fullDn,
        long expectedRevision,
        String newDescription
    );
}
~~~

Services call this interface to enforce a conditional code path instead of calling **repository.save(...)** arbitrarily when lost-update protection is required. The underlying adapter implements Assertion Control or an equivalent server-supported guarantee.

**Do not equate HTTP 409 with every LDAP error.** Returning conflict for **assertionFailed (122)** makes sense when a conditional request encountered a version change. Bind errors, timeouts, noSuchObject, or schema violations must be classified separately:

| LDAP Result / Scenario | Meaning | Candidate Business Response |
| --- | --- | --- |
| **0 success** | Modify accepted by server | Success |
| **122 assertionFailed** | Old condition no longer holds or evaluates undefined | State conflict, prompt reload; typically HTTP 409 |
| **12 unavailableCriticalExtension** | Server does not support the critical control | Infrastructure/configuration capability error; **never write unconditionally** |
| **16 noSuchAttribute** | Requested attribute or value does not exist | Data/logic state error |
| **20 attributeOrValueExists** | Duplicate ADD value | Duplicate/idempotency rule |
| **32 noSuchObject** | Target DN deleted/renamed or invisible | Re-lookup by stable ID; check ACLs and renames |
| **49 invalidCredentials** | Bind failed | LDAP authentication error |
| **50 insufficientAccessRights** | Insufficient permission for operation | Authorization error |
| **65 objectClassViolation** | Change violates schema | Schema/data error |
| **Timeout / connection lost** | Commit state / response uncertain | Verify state before retrying |

### 11.1. Public API Considerations

An HTTP client may send **expectedRevision** from a prior GET. This input lets the conditional writer check state, **not prove authorization to edit**. The application server must still authorize the caller per business rules, and the LDAP server must still enforce ACLs on the bind identity.

If **ETag/If-Match** is needed, base the ETag on a token with proper semantics and ensure matching culminates in a **server-side atomic write condition**. Checking **If-Match** in the controller alone and then issuing an unconditional LDAP Modify still leaves a race window.

## 12. "Version-Like" Attributes Do Not Automatically Become @Version

Directory servers maintain operational attributes useful for observing changes. However, they **do not automatically provide** optimistic locking in Spring Data LDAP:

| Attribute | Server / Context | What Is It Used For? | Why Is It Not a Default JPA @Version? |
| --- | --- | --- | --- |
| **modifyTimestamp** | Many standard-schema LDAP servers | Records when an entry changed | Resolution, assignment timing, matching capability, and replication depend on server; not guaranteed unique per change |
| **entryCSN** | OpenLDAP with appropriate sync/replication | Tracks entry change sequence | Server operational metadata; not automatically used by mappers as a Modify condition |
| **uSNChanged** | Active Directory DS | Tracks update sequence on one domain controller | **Not replicated as a shared value**; differs across DCs |
| **whenChanged** | Active Directory | Timestamp when object changed | Not a directory-wide standard CAS token |
| **entryUUID** | OpenLDAP supporting RFC 4530 | Identifies the same entry across rename/move | ID normally stays unchanged when entry attributes are edited |
| **objectGUID** | Active Directory | Identifies the same directory object | ID does not change per Modify |
| **appRevision** (custom-designed) | Application custom schema | Version token if maintained by all writers | Requires schema, update rules, and **Assertion Control in the same Modify** |

### 12.1. Why Does `modifyTimestamp` Have Limitations?

If using **modifyTimestamp** to detect changes, verify **when the server updates this field, its resolution, and its matching rule**. Two rapid consecutive updates may not produce distinct tokens in every environment. Seeing the value in SearchResult also depends on requested operational attributes and ACLs.

**Do not assume every server allows assertion filters on modifyTimestamp** or treats it as a strictly monotonic counter across all operations. If your environment supports using it as a guard, prove it with integration tests firing rapid concurrent updates against the exact directory.

### 12.2. Why Can `uSNChanged` Not Be Used Across Domain Controllers?

In **AD DS**, Microsoft documents clearly that **uSNChanged is assigned locally by each domain controller and is not replicated**. When the same object is read from two DCs, `uSNChanged` values can differ. A service load-balanced across multiple DCs cannot read a `uSNChanged` value from DC A and treat it as an equivalent version on DC B.

If your problem requires consistency across multiple DCs, design **read/write routing, replication paths, and target-server-supported guard tokens** rather than treating an arbitrary USN as a global row version.

### 12.3. Operational Attributes Can Be Missing from Results

Example check on OpenLDAP:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$BIND_DN" -W \
  -b 'uid=linh,ou=people,dc=lab,dc=example' -s base \
  '(objectClass=*)' dn entryUUID modifyTimestamp entryCSN
~~~

If **entryCSN** or another metadata field is absent, that alone does not mean the server does not track changes. The directory/backend might not support it, might require explicit operational attribute requests, or ACLs might restrict reading it. **Never invent a fresh token from missing metadata and overwrite the server.**

## 13. Rename, Delete, and Recreate: Conflicts Are Not Just Attribute Edits

An LDAP entry can change its **DN** when its RDN is renamed or it moves between OUs. When a client holds the old DN:

~~~text
T0: A reads DN uid=linh,ou=people,...
T1: Admin moves entry to uid=linh,ou=engineering,...
T2: A sends Modify to the old DN
T3: Server may return noSuchObject (32)
~~~

Storing **entryUUID/objectGUID** helps the application locate the current DN, but a stable ID alone does not prove the record remained unchanged since A read it. To protect **ModifyDN** operations, apply conditions on the corresponding operation or another server-supported update pattern.

### 13.1. Delete and Recreate Under the Same DN

If an entry is deleted and recreated with the same DN but a different UUID/GUID, it is usually **a different object**. Never automatically transfer old permissions, history, or cached versions to the new object just because DN/uid match.

For sensitive updates, you may need a condition verifying **exact object identity** together with **object revision**. Checking DN alone does not protect against **delete + recreate**.

### 13.2. Conflicts During ModifyDN

Two clients attempting to move an entry into two different OUs can render the DN used by the other client non-existent. Never blindly retry a rename on timeout or noSuchObject; first look up the entry by its stable identifier, inspect its current location, and re-verify the business request.

## 14. Replication: Reading on One Node, Writing on Another

Enterprise directories commonly run multiple LDAP replicas or domain controllers:

~~~text
T0: LDAP node A holds revision 7
T1: Writer updates node A -> revision 8
T2: Node B has not synced yet, still returns revision 7
T3: Client reads node B, thinks latest data is 7
T4: Client sends update to node A
~~~

If node A supports Assertion Control and checks **revision=7** in the same Modify, the request at T4 is rejected because node A already holds revision 8. This is much safer than client-side comparison alone.

However:

- A GET result from replica B can still be a **stale read** even though the request succeeded.
- Not every LDAP node accepts writes; topologies may include read-only replicas, writable DCs, or proxies/referrals.
- Replication has **lag**, and different servers may carry different operational metadata.
- If two writers write to **two writable replicas** before synchronization, outcomes depend on the directory's conflict resolution mechanism; **Assertion Control on one node does not create cluster-wide single-copy serializability**.
- If read-after-write is required, you may need **sticky endpoints**, waiting for replication, or server-provided consistency controls. Choose based on real requirements, not simply by raising LDAP time limits.

A design with strict conflict requirements must identify the **directory authority** for writes, object identity scope, and server-side conditions. Never assume adding more replicas gives the application distributed transactions.

## 15. Retries, Timeouts, and Conflict Handling

A read timeout occurring after sending an LDAP Modify can leave the client **uncertain** whether the server applied the change:

~~~text
Client -> server: Modify with assertion revision 7 -> 8
Server: Modify succeeds, revision is now 8
Network drops before client receives ModifyResponse
Client: read timeout
~~~

The client must not immediately retry with revision 7 and interpret **assertionFailed (122)** as "the first command definitely failed". The first command may have succeeded, and the old condition is false **precisely because of that command**.

Recommended procedure:

1. **Classify errors:** conflict 122, timeout, TLS, permissions, schema, and missing DN are separate branches.
2. **Re-read state from a reliable authority** when a write outcome is uncertain.
3. **Compare actual state with business intent:** current description/membership/revision.
4. If the state already matches the desired goal, treat the request as complete per idempotency policy.
5. If the state differs from expectations, return a conflict or ask the user to reconcile; retry only with a **safe basis**.
6. For critical operations, you can persist an **operation ID** in another consistent store to avoid duplicate application — though that introduces multi-system coordination that requires dedicated design.

| Scenario | Safe to Auto-Retry? | Notes |
| --- | --- | --- |
| Transient **Search/read** failure | Yes, bounded | Needs an overall deadline and load protection |
| **assertionFailed (122)** | **Do not retry with stale snapshot** | Re-read and resolve conflict |
| **Modify ADD one member** hits attributeOrValueExists | Handle by business intent | If already a member, can count as achieved after verification |
| **Modify REPLACE** hits read timeout | Do not retry blindly | May have succeeded and been modified again by another request |
| **Delete/rename** hits timeout | Verify object state first | DN may have changed |
| **unavailableCriticalExtension (12)** | Never downgrade to unguarded write | Escalate configuration/server capability error |
| **invalidCredentials (49)** | No | Fix authentication credentials |

### 15.1. Do Not Treat Exception Names as the Entire Contract

**Spring LDAP** translates many **javax.naming.NamingException** errors into Spring LDAP runtime exceptions. An LDAP assertion failure may surface through different exception types depending on provider/library; with UnboundID you can inspect **LDAPException.getResultCode()** directly. Never assume Spring Data LDAP automatically throws **OptimisticLockingFailureException** when the server returns 122; the adapter should map it to a dedicated domain error.

## 16. Security When Performing Conditional Updates

**Preventing lost updates** does not replace **authorization** and **LDAP security**:

- **TLS:** send simple bind credentials over **LDAPS/StartTLS** with certificate chain and hostname verification. Never disable TLS checks just to test Assertion Control.
- **ACL:** the application's bind DN must have permission to read attributes used in assertions and Modify targets per server policy. A failed filter condition can reflect restricted read visibility, not just a version change.
- **Verify caller:** `expectedRevision` from an HTTP request does not prove the sender is authorized to edit. Always enforce authorization at both the application layer and LDAP.
- **Safe DNs:** use **LdapName/Rdn** when building DNs from input; never concatenate raw strings into RDNs.
- **Safe filters:** use **LdapQueryBuilder**, **Filter.createEqualityFilter(...)**, or a compliant RFC 4515 encoder; never concatenate user input into assertion filters.
- **Critical control:** when conditional writes are required, ensure the server cannot silently ignore an unsupported control. Never fall back unsafely.
- **Logging hygiene:** never log passwords, raw environments, sensitive attribute values, or unnecessary full DNs. Log operation IDs, result codes, conflict types, and allowed directory endpoints.
- **Resource limits:** configure connect/read timeouts and search limits to prevent indefinite hangs. Remember that a timeout does not prove whether a commit happened.

### 16.1. When Custom Revisions Change Across Multiple Applications

If administrators or another application have permission to modify the directory directly **without incrementing appRevision**, revision assertions can remain TRUE even though the entry changed. Therefore:

1. Define clear **ownership** of controlled attributes.
2. Route all relevant updates through one **conditional writer** or a server-side mechanism enforcing revision updates.
3. Restrict ACLs to block out-of-band writers from editing protected attributes where practical.
4. Audit alternate write paths and test conflicts when data is changed by an independent LDAP client.

Nothing can make **@Version** a system-wide guarantee if writers bypass the update condition.

## 17. Testing Two Writers and Key Race Conditions

A unit test checking only that an entity has a **version** field or that a mock repository called **save** **does not prove** the server prevents lost updates. Test against a real LDAP server or test server supporting **Assertion Control** per RFC 4528.

### 17.1. Test Matrix

| Test Case | How to Set Up | Expected Outcome |
| --- | --- | --- |
| Normal update | Read revision 7, then Modify with assertion 7 | Success, revision becomes 8 |
| **Two writers with same revision** | A and B both observe revision 7 and send asserted Modifies | **Exactly one succeeds; one gets conflict 122**, given same authority and valid conditions |
| Unasserted update | A and B read same stale snapshot then REPLACE | Both may succeed; update is lost |
| ADD two different members | Two clients send single-value ADDs | Both members preserved if allowed by server |
| Duplicate member ADD | Two clients ADD the same DN | One succeeds; the other gets duplicate error 20 |
| Assert on unreadable attribute | Reader/writer lacks filter permission | Do not assume version mismatch; check ACLs |
| Unsupported critical control | Target server lacking assertion support | Must be rejected; no fallback write |
| Delete + recreate | Delete old object and recreate under same DN | Detect new object via differing entryUUID/objectGUID |
| Rename while client holds old DN | Move entry to another OU before Modify | Handle noSuchObject / lookup by current ID |
| Stale replica read | Read B before replication, write to A | Conditional write on A evaluates A's state |
| Timeout after commit | Proxy drops ModifyResponse after server writes | Client does not blindly retry; checks state |
| Two writable replicas | Send concurrent writes to two nodes | Evaluate the directory's real replication/conflict rules |

### 17.2. Using CountDownLatch to Reproduce Races

In integration tests, create **two separate LDAP clients/connections** to avoid sharing a single JNDI/SDK connection unsafely across threads. Use **CountDownLatch** so both writers are ready before dispatching simultaneously.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

// Pseudocode for organizing the integration test body:
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);
ExecutorService pool = Executors.newFixedThreadPool(2);

// writerA, writerB: two Callable<Result> instances using separate connections,
// sharing expectedRevision=7, but writing different newDescription values.
Future<?> first = pool.submit(() -> {
    ready.countDown();
    start.await();
    return writerA.call();
});
Future<?> second = pool.submit(() -> {
    ready.countDown();
    start.await();
    return writerB.call();
});

try {
    ready.await();
    start.countDown();
    first.get();
    second.get();
} finally {
    start.countDown(); // Avoid leaving workers blocked if the test fails early.
    pool.shutdownNow();
}
~~~

This is **pseudocode demonstrating test structure**, not standalone compilable Java because **writerA/writerB** must be implemented, manage connections, and return results/exceptions appropriately. A complete test needs schema setup, LDIF fixtures, TLS, an account permitted to Modify, and assertions on both Future outcomes.

**Verification goal:** With **one authority supporting Assertion Control** and two requests contending for the same revision, one outcome must be success and the other **assertionFailed (122)**. After re-reading the directory, the new revision must reflect **exactly one** increment, and description must match the winning writer.

### 17.3. Avoiding False-Positive Tests

- Do not just verify **two threads ran**: force both to **read the same old revision**.
- Do not use **Thread.sleep** for coordination; latches/barriers make tests far more deterministic.
- Do not share one **LDAPConnection** across two writers if the SDK/client disallows concurrent use in tests.
- If the two requests hit **two different replicas**, the test is no longer testing single-server atomicity; that is a separate replication test.
- Never intentionally trigger network/timeout failures in production.
- Mocking a repository never proves LDAP assertion control support.

## 18. Hands-On Practice and Review Questions

### 18.1. Step-by-Step Practice

1. Set up a lab directory with suffix **dc=lab,dc=example**, branch **ou=people**, and entry **uid=linh** with **description=Initial**.
2. Use **ldapsearch** to read the DN, description, and server-permitted operational attributes.
3. Write two programs that unconditionally **REPLACE description** from the same stale state. Observe how the second write masks the first.
4. Use **ldapmodify -e '!assert=(description=Initial)'** to perform one update, then try repeating it. Verify code **122** on the second attempt.
5. Check **1.3.6.1.1.12** in **Root DSE supportedControl** and verify on the lab server that the critical control is accepted.
6. If permitted by the administrator, add the **appRevision** schema/attribute, set an initial revision, and use an asserted Java writer to update both revision and description in one ModifyRequest.
7. Write a two-writer integration test using the same expected revision; verify exactly one success and one conflict.
8. Test a **groupOfNames** group with two distinct **ADD_ATTRIBUTE member** commands and compare with REPLACE from a stale snapshot.
9. Test a **DN rename** scenario and, if the lab has replicas, compare states across endpoints.
10. Draft an API policy: distinguish missing entry, timeout, ACL error, and conflict 122; never swallow all errors into an empty list.

### 18.2. Review Questions

1. Why does JPA's **@Version** have no effect merely by being added to an LDAP ODM class?
2. What does **@Id** mark in Spring LDAP ODM, and why cannot it replace a version?
3. What is the difference between an **atomic ModifyRequest** and **read–modify–write**?
4. Why does an LDAP **Compare** followed by **Modify** not prevent lost updates?
5. Why is **ADD_ATTRIBUTE member** usually safer than REPLACE of the entire member set when two requests add different people?
6. What OID does Assertion Control use, how is the filter encoded, and what result code is returned when the condition fails?
7. Why must criticality be preserved when a write condition is mandatory?
8. Is **modifyTimestamp** always a unique version token for every change?
9. Can AD's **uSNChanged** be compared directly across multiple DCs? Why or why not?
10. When a Modify command times out, can the application safely conclude the server definitely did not write?
11. If another writer bypasses the rule to increment **appRevision**, is custom optimistic locking still sufficient?
12. In an integration test, why are two separate connections and the same expected revision required?

**Remember:** Spring Data LDAP provides a repository model, yet **does not automatically turn an LDAP entry into a JPA entity with @Version**. **DN** is the entry's address; **entryUUID/objectGUID** is an identifier, not a version. **ModifyRequest** is atomic within a single entry, yet **does not automatically prevent lost updates across multiple requests**. When changing only one value in a multi-valued attribute, use an appropriate **LDAP delta**. When true conditional updates are required, use **Assertion Control (RFC 4528)** on a supporting server with a reliable guard token, updating both the token and data in **one ModifyRequest**. Always verify ACLs, TLS, replication boundaries, and timeout behavior.

## References

- [Spring LDAP — Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html): list of LDAP annotations and DN-based IDs.
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): repositories, LDAP ODM, and **javax.naming.Name** ID requirements.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): CRUD operations and updating entries via ODM.
- [Spring Data Commons — @Version API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/Version.html): meaning of the annotation in stores that support optimistic locking.
- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): ModifyRequest semantics, LDAPResult, DNs, and LDAP operations.
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528.html): OID, BER-encoded filter, criticality, atomic test-and-set, and result code 122.
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html): filter syntax and data escaping.
- [OpenLDAP — ldapmodify manual](https://man7.org/linux/man-pages/man1/ldapmodify.1.html): syntax for **-e '!assert=(...)'**.
- [UnboundID LDAP SDK — Using Standard Controls](https://docs.ldap.com/ldap-sdk/docs/getting-started/controls.html): **AssertionRequestControl** examples with **ModifyRequest** and result code handling.
- [Microsoft — Polling for Changes Using uSNChanged](https://learn.microsoft.com/en-us/windows/win32/ad/polling-for-changes-using-usnchanged): uSNChanged varies per domain controller and does not replicate.
- [Microsoft — Replication Behavior in AD DS](https://learn.microsoft.com/en-us/windows/win32/ad/replication-behavior-in-active-directory-domain-services): version skew and replication lag.
