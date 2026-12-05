# Generated Attributes and Server-Side Defaults

## Learning Objectives

When creating an LDAP entry with **Spring LDAP**, the application typically provides a DN, object classes (`objectClass`), and attributes required by the schema. However, after creation succeeds, the entry may contain extra attributes that the client **did not send in the bind request**: creation timestamp, creator identity, a server-assigned identifier, or values automatically added by directory policies.

This lesson belongs to the **Binding and Creating Entries** chapter, helping you:

1. Distinguish **generated attributes**, **operational attributes**, and **server-side defaults**.
2. Understand the roles of the **schema**, `objectClass`, access permissions (ACLs), and LDAP server configuration in generated values.
3. Create an entry with `LdapTemplate.bind(...)`, then **read it back from the server** to inspect actual attributes.
4. Know how to request operational attributes that may be omitted from default lookup results.
5. Design business logic that does not blindly depend on defaults, never overwrites server-managed attributes, and tests differences across LDAP servers.

These principles remain useful whether the application uses `LdapClient`, JNDI, or Spring LDAP ODM: which attributes are auto-generated and when they appear are primarily determined by the **directory service**, not by the Java API.

## 1. Two Groups of Data When Creating an LDAP Entry

Suppose the application wants to create employee Lan under the `ou=people` branch:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Tran
sn: Tran
mail: lan@example.org
~~~

In the entry-creation request, the application explicitly specifies the values above. Yet when reading it back from an OpenLDAP server supporting the corresponding attributes, you **may** see:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Tran
sn: Tran
mail: lan@example.org
entryUUID: 779d229c-6d12-103f-914f-a2b3c4d5e6f7
createTimestamp: 20261127032000Z
creatorsName: cn=directory-writer,dc=example,dc=org
~~~

The last three lines are **illustrative only**; the exact values, which attributes actually appear, and permission to read them depend on the server. For instance, Active Directory uses `objectGUID` as an object's identifier; you cannot assume every LDAP system provides `entryUUID` in the same way.

How to visualize the entry-creation flow:

~~~mermaid
flowchart TD
    A["Spring LDAP application"] --> B["Build DN and Attributes"]
    B --> C["LdapTemplate.bind(...)"]
    C --> D["LDAP server checks parent, ACL, and schema"]
    D --> E{"Valid request?"}
    E -->|No| F["Return error: permission, schema, duplicate name..."]
    E -->|Yes| G["Server stores entry"]
    G --> H["Server computes/generates attributes per implementation and config"]
    H --> I["Client performs lookup/search again, requesting needed attributes"]
~~~

Key point: **`bind(...)` is not a mechanism to ask Spring LDAP to generate `entryUUID` or `createTimestamp`.** Those values are managed server-side when the corresponding capability exists.

## 2. Distinguishing the Three Concepts

These terms are related, yet not synonymous.

| Concept | Nature | Example | Who decides the value? |
| --- | --- | --- | --- |
| **Generated attribute** | A value assigned or computed automatically during entry creation/update | `entryUUID` on supporting servers; `objectGUID` in AD | LDAP server or extension module |
| **Operational attribute** | Attributes used to manage the directory, defined in schema with appropriate `USAGE`; typically omitted when only user attributes are requested | `createTimestamp`, `creatorsName`, `modifyTimestamp`, `subschemaSubentry` | Managed or supplied by LDAP server |
| **Server-side default** | A value/policy applied automatically by the server or a plugin when omitted by the client | Values assigned by overlays/plugins, custom account-provisioning rules | Server configuration and capabilities |

An attribute can be both **operational** and **generated**. Conversely, a server-side default can be written to a **regular application attribute**, depending on plugins or enterprise policy.

**LDAP has no universal rule equivalent to SQL's column `DEFAULT` for every attribute.** LDAP schemas primarily describe attribute types, objectClass relationships, syntax, matching rules, and required/permitted attributes. Whether a value is populated automatically on entry creation is **behavior that must be verified on the target server**.

### 2.1. Common Server-Managed Attributes

| Attribute | Meaning | Things to note |
| --- | --- | --- |
| `createTimestamp` | Entry creation time recorded by the server | Operational; may not be returned unless explicitly requested |
| `creatorsName` | DN of the identity recorded by the server as the creator | Operational; visibility depends on ACLs and server |
| `modifyTimestamp` | Modification time recorded by the server | May update after every change; do not use as an identifier |
| `modifiersName` | Identity recorded by the server as having modified the entry | Does not necessarily match the application's end user DN |
| `entryUUID` | Entry identifier on directories supporting the corresponding mechanism | Not universal across all LDAP servers; do not configure manually |
| `structuralObjectClass` | Structural class determined by the server from `objectClass` | Operational/derived attribute reflecting how the server represents schema |
| `objectGUID` | Binary object identifier in Active Directory | Retrieval and data type differ from `entryUUID`; do not cast naively to a plain string |
| `whenCreated` | Creation timestamp in Active Directory | AD-specific attribute; not present by default in OpenLDAP |

Some attributes exist only in, or take different forms across, specific implementations. For example, `entryUUID` belongs to the mechanism described in RFC 4530, whereas `objectGUID` is specific to Active Directory. Never write logic directly referencing `entryUUID` across all directories without capability detection.

### 2.2. Are All Operational Attributes Immutable?

No. `createTimestamp` records creation time and normally stays fixed; `modifyTimestamp` is maintained to reflect modifications per server policy; `modifiersName` can change after updates. Being operational does not automatically mean **permanently read-only**, though many carry the `NO-USER-MODIFICATION` flag or are server-protected. Clients should not write to them directly unless a provider-permitted mechanism exists.

## 3. What Does the Schema Determine During Bind?

To understand defaults, distinguish **schema-required attributes** from **server-generated attributes**.

With `inetOrgPerson`, parent classes such as `person` typically require `cn` and `sn`. In the illustrative example, the application supplies:

~~~ldif
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
cn: Lan Tran
sn: Tran
uid: lan
~~~

The server validates whether the attributes, objectClass, and DN structure are valid. If `sn` is required and the client omits it, the outcome is normally a **schema error**; never expect the server to invent an employee's surname automatically.

The differences:

- **`MUST`:** an attribute that entries of the related objectClass must possess. It does not mean the server generates a default for that attribute.
- **`MAY`:** an attribute that is permitted but not required. It does not mean the server creates it.
- **`NO-USER-MODIFICATION`:** a schema constraint indicating normal users/clients may not modify that attribute directly.
- **`USAGE directoryOperation`** or equivalent operational usage: serves directory administration; retrieval rules may differ from user attributes.

Some entries must contain the attribute used in their RDN per server naming rules. For example, `uid=lan,...` typically requires `uid: lan` in the entry's data. In entry-creation code, **explicitly provide** required values and application-managed identifiers.

### Values You Should Not Expect the Server to Auto-Create

| Field | Auto-generated under general LDAP defaults? | How to handle |
| --- | --- | --- |
| `uid` | No | Application/identity provisioning assigns an appropriate value |
| `cn`, `sn` | No | Provide per schema and business requirements |
| `mail` | No | Provide when required by business rules; validate syntax and permissions |
| `userPassword` | No general LDAP default | Create/update via approved auth workflows; never assume a password is auto-generated |
| `uidNumber`, `gidNumber` for POSIX accounts | No standard auto-allocator across all servers | Use specific numbering policies/extensions; prevent collisions |
| `memberOf` | No universal default value | Depends on server/plugin group-membership maintenance |
| `createTimestamp` | Usually managed by supporting servers | Do not write manually; read back via operational attributes mechanism |

Some servers may run plugins that allocate numbers, auto-populate attributes, activate accounts, or generate random passwords; those are **product configurations**, not default behaviors of Spring LDAP.

## 4. Example: Creating an Entry with `LdapTemplate.bind(...)`

Suppose the Spring application has configured an `LdapTemplate` bean with a `ContextSource` whose base DN is `dc=example,dc=org`. The `ou=people` branch already exists and the bind account has permission to add children there.

Java example:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonCreationService {

    private final LdapTemplate ldapTemplate;

    public PersonCreationService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Name createLan() {
        // DN relative to base dc=example,dc=org.
        Name dn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", "lan")
            .build();

        // true: case-insensitive attribute name lookup.
        Attributes attrs = new BasicAttributes(true);

        Attribute objectClass = new BasicAttribute("objectClass");
        objectClass.add("top");
        objectClass.add("person");
        objectClass.add("organizationalPerson");
        objectClass.add("inetOrgPerson");
        attrs.put(objectClass);

        attrs.put("uid", "lan");
        attrs.put("cn", "Lan Tran");
        attrs.put("sn", "Tran");
        attrs.put("mail", "lan@example.org");

        // Do not manually put("entryUUID", ...), put("createTimestamp", ...).
        ldapTemplate.bind(dn, null, attrs);

        return dn;
    }
}
~~~

**Analysis:**

1. `LdapNameBuilder` constructs a well-formed DN and escapes RDN values; never concatenate raw user input into a DN.
2. `Attributes` holds the data the client wants to store and fields required by the schema.
3. `ldapTemplate.bind(dn, null, attrs)` sends the entry-creation request to the LDAP server; `null` as the object argument follows the standard convention when binding via JNDI attributes.
4. The LDAP server validates parent existence, duplicate DN, objectClass, syntax, ACLs, and extra rules.
5. If the operation succeeds, the server may auto-generate or record the corresponding operational attributes; `bind` does not return an object containing all server-generated values.

> **Caution:** The data in this example is suitable only for a test directory whose schema supports `inetOrgPerson`. It **does not** enable a login account, create a password, or necessarily satisfy every HR policy or Active Directory configuration.

### Why Not Send Generated Values Directly from the Client?

A common mistake:

~~~java
// Do not do this for server-managed attributes:
attrs.put("entryUUID", "my-own-id");
attrs.put("createTimestamp", "20261127000000Z");
ldapTemplate.bind(dn, null, attrs);
~~~

The LDAP server may reject this with a **constraint violation**, **schema violation**, **insufficient access**, or another specific error because those attributes are server-managed and cannot be arbitrarily set by users. Even when a server supports special administrative import mechanisms, application logic must follow vendor contracts and data-import workflows rather than treating it as a normal bind.

## 5. Reading Back Generated Attributes After Creation

A common misconception is assuming `attrs` in the example above automatically gets populated with `entryUUID` or `createTimestamp` as soon as `bind` returns. In reality, `attrs` is the **client-prepared** object. To obtain what the server actually stored, you must **look up or search** the entry again.

### 5.1. Why Might a Default Lookup Not Show Them?

LDAP distinguishes **user attributes** from **operational attributes**. Under standard LDAP Search behavior, when the client does not explicitly specify which attributes to retrieve, the server returns readable user attributes, while many operational attributes **do not appear by default**.

Consequently, code like:

~~~java
// May not show createTimestamp, even if the server manages it.
var context = ldapTemplate.lookupContext(dn);
String createdAt = context.getStringAttribute("createTimestamp");
~~~

may return `null`. Receiving `null` **is not enough to prove** the server did not record the attribute; you must request the exact attribute list and check ACLs and server capabilities.

### 5.2. Requesting Specific Operational Attribute Names

`LdapTemplate` provides `lookup` overloads that let you specify which attribute names to return:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

// dn is the Name created in the example above.
String[] requested = {
    "entryUUID",
    "createTimestamp",
    "creatorsName"
};

AttributesMapper<Map<String, String>> mapper = attrs -> {
    Map<String, String> values = new LinkedHashMap<>();

    for (String attrId : requested) {
        Attribute attr = attrs.get(attrId);
        if (attr != null && attr.size() > 0) {
            // Applies only to string attributes in this example.
            values.put(attrId, String.valueOf(attr.get()));
        }
    }

    return values;
};

Map<String, String> generated = ldapTemplate.lookup(
    dn,
    requested,
    mapper
);

// Values may be absent depending on server/ACL:
// generated.get("entryUUID")
// generated.get("createTimestamp")
// generated.get("creatorsName")
~~~

The snippet illustrates how to **request and read**, not a guarantee that every server returns all three attributes. In Active Directory, `objectGUID` is binary data and must be requested and decoded as binary rather than using `String.valueOf(attr.get())` to build a GUID.

**Proper workflow:** create entry successfully → look up required attribute names → inspect returned attributes → store or use server-generated values. If a value is missing, first check server support, ACLs, and attribute-return policies; never invent a "substitute" `entryUUID` and pretend it came from the directory.

### 5.3. Selecting Operational Attributes with `+`

Per RFC 3673, LDAP defines the attribute selector `+` to request **all operational attributes** the server permits returning. Meanwhile, `*` selects **user attributes**.

Example verification command with `ldapsearch` on a supporting server:

~~~bash
ldapsearch -H ldaps://ldap.example.org \
  -D "cn=directory-reader,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" "*" "+"
~~~

This command requests both user attributes and operational attributes readable by the account. Not every directory or client supports the `+` selector identically; in production applications, **explicitly requesting only the needed attributes** is usually preferable to reduce payload size and avoid exposing unnecessary data.

Here `+` and `*` are **LDAP Search selectors**, not attribute names writable via `bind`.

## 6. How Do Server-Side Defaults Work?

Beyond directory-managed attributes, some LDAP servers allow configuring **server-side default values** using plugins, overlays, rules, or custom modules.

Suppose a directory configured a user-onboarding plugin with the business rule:

~~~text
When binding an inetOrgPerson entry under ou=people:
  if the employeeType attribute is not provided
    → automatically set employeeType = "internal"
~~~

If the server and schema permit this configuration, after creating the entry and looking it up again you may see:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
employeeType: internal
~~~

**This is a hypothetical scenario for illustration**, not a built-in standard default of OpenLDAP, Active Directory, or Spring LDAP. On another server, `employeeType` might **not exist** at all or a plugin might assign a different value.

### Distinguishing Three Sources of Values

~~~mermaid
flowchart LR
    A["Entry creation request"] --> B{"Who determines the value?"}
    B -->|"Client"| C["Sent in Attributes of bind"]
    B -->|"Required by schema"| D["Client provides or server must have valid mechanism"]
    B -->|"Server policy / plugin"| E["Server may populate during creation processing"]
    C --> F["Stored entry"]
    D --> F
    E --> F
    F --> G["Look up again to verify"]
~~~

Example for the `employeeType` field:

| Approach | Result | Operational consequence |
| --- | --- | --- |
| Application sends `employeeType=internal` | Value originates from client | Immediately testable in the app layer, but requires consistency across clients |
| Server auto-assigns `employeeType=internal` | Value set by policy/plugin during creation | Shared policy across clients, but coupled to server config and version |
| Schema permits `employeeType` without policy | No value if omitted by client | No default generated merely because an attribute is `MAY` |
| Server marks attribute required without auto-assigning | Bind missing data will fail | Client must supply value or have a valid generation rule |

**No defaults are guaranteed simply by calling `LdapTemplate.bind(...)`.** Server-side defaults must be documented in configuration specs and verified by testing against the exact target LDAP server.

### 6.1. Evaluation Order and Additional Policies

Depending on implementation, an LDAP server may validate schema, invoke plugins, assign values, and enforce policies at different stages. Never write application logic around unannounced assumptions about internal server ordering.

Some systems only apply defaults when a field is absent, some overwrite client values, and some reject requests violating policy. When consistency matters, clearly define:

- When the client **omits** the attribute, what does the server do?
- When the client sends a value **other than the default**, does the server allow, replace, or reject it?
- When a user edits the attribute after creation, is the default re-applied?
- When moving an entry to another OU, does the policy depend on the parent DN and alter data automatically?
- How are read/write permissions enforced on defaulted attributes?

Test both **bind** and **modifyAttributes**, as not every plugin behaves the same across both operations.

## 7. Using Generated Values in Business Logic

### 7.1. DNs and Server-Issued Identifiers

A DN can change when an entry is **renamed** or **moved**:

~~~text
uid=lan,ou=people,dc=example,dc=org
          ↓ move
uid=lan,ou=alumni,dc=example,dc=org
~~~

If the directory provides an entry identifier that stays stable across DN changes, the application can use it for reconciliation. For example:

- On OpenLDAP / RFC 4530-compliant systems, use `entryUUID` if genuinely supported and readable per ACLs.
- On Active Directory, consider `objectGUID` with proper binary handling.
- If the system provides no equivalent identifier, define a dedicated identification strategy at the application and business layers.

**Do not equate** `uid`, DN, and `entryUUID`: `uid` is a policy-assigned attribute, DN is a mutable path name, and `entryUUID` (on supporting systems) is a server-managed identifier.

### 7.2. Creation and Modification Timestamps

`createTimestamp` and `modifyTimestamp` are usually formatted in **LDAP Generalized Time**, such as:

~~~text
20261127032000Z
~~~

The trailing `Z` indicates UTC in this example. Parse the exact format and variants used by your LDAP server (which may include fractional seconds or offsets per syntax) before converting to an `Instant` or display time zone.

Never read and then overwrite `createTimestamp` with the application server's clock. Application clocks, directory clocks, replication, and read delays can differ. For business logic needing an application-level "transaction timestamp", store a separate timestamp by design rather than rewriting server-managed attributes.

### 7.3. Who Is the "Creator" of the Entry?

`creatorsName` typically records **the LDAP identity the server saw during the creation operation**, such as the bound service account's DN. If a web app shares one service account across all requests, `creatorsName` will not identify which end employee clicked the "Create" button.

Therefore:

- Do not rely on `creatorsName` as sole proof of the **end user** who requested the creation.
- If business logic requires real-user auditing, record it in a controlled audit system combining session and action metadata.
- Avoid unnecessarily exposing service-account DNs in APIs or logs.

## 8. Common Errors and Fixes

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| `createTimestamp` absent after bind | Lookup omitted operational attributes, server unsupported, or ACL hides attribute | Lookup with explicit attrIds list; check server/schema/ACL |
| Bind fails when sending `entryUUID` | Server manages attribute and disallows client assignment | Omit attribute from request; read back after creation |
| Bind missing `sn` rejected | `person` requires `sn` per schema | Provide required value; do not expect server default |
| Expected `employeeType` not auto-filled | Server lacks the expected rule/plugin config | Check policy on exact target environment and test post-create lookup |
| Code works on OpenLDAP but fails on AD | Operational attribute names/types and schemas differ | Design provider-specific adapters; do not assume equivalence |
| `creatorsName` differs from UI creator | Server records the bound service account | Use business audit logs for end-user identity |
| Creating same DN twice | DN already in use, not a default/generation issue | Handle `NameAlreadyBoundException` and identifier rules |
| Cannot view attributes after creation | ACL denies read or replication has not synced | Check read permissions and which server is queried |
| Self-check then bind still hits duplicate DN | Another client created entry between the two calls | Catch duplicate error right on `bind`; never trust pre-check alone |
| Sensitive data exposed in logs | Logging all attributes or raw LDAP responses | Log only necessary metadata; protect TLS and access |

### Catching the Right Errors When Creating Entries

A provisioning program should distinguish **DN already exists**, **invalid schema**, and **insufficient permissions**. Example:

~~~java
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.SchemaViolationException;

try {
    ldapTemplate.bind(dn, null, attrs);
} catch (NameAlreadyBoundException ex) {
    // Entry already exists at this DN; report conflict instead of overwriting.
} catch (SchemaViolationException ex) {
    // Missing objectClass/attribute, or schema violation.
} catch (NoPermissionException ex) {
    // Bind account lacks permission to create children under parent.
}
~~~

This snippet illustrates error classification; never swallow exceptions and report success. In real implementations, translate them into domain or operational errors with appropriate messages.

## 9. Testing Generated Attributes and Server Defaults

Use a test LDAP server whose schema and policies match the target environment. You can run a dedicated server or an appropriate test container; the goal is to **observe real server behavior**. Mocking `LdapTemplate` only tests that the application calls the API and does not prove values are generated.

| Test case | Setup | Expectation |
| --- | --- | --- |
| Create minimal valid entry | Provide DN, objectClass, and MUST fields | Bind succeeds; entry can be looked up |
| Read operational attribute | Server supports `createTimestamp` and grants read | Requesting explicit attribute name returns matching value |
| Default lookup omits attribute | Call lookup without selecting operational attributes | Do not conclude server lacks the attribute |
| Server-issued identifier | Server supports `entryUUID` or equivalent | Value is generated and read per provider rules |
| Block client writing operational attribute | Attempt sending `createTimestamp` during bind | Server rejects per schema/policy; no fake value stored |
| Missing required field | Omit `sn` of `person` | Bind fails if server enforces schema |
| Server-side default rule active | Omit `employeeType` on configured test server | Post-create lookup returns expected policy value |
| No default rule | Omit `employeeType` on unconfigured server | Value does not appear automatically |
| Client sends non-default value | Create with `employeeType=external` | Behavior matches defined server policy |
| Post-create update | Modify `mail` or `description` | Verify `modifyTimestamp` and update policy if supported |
| DN change | Move/rename created entry | Verify server's stable identifier, if supported |
| Lacks read permission on operational attribute | Bind as account allowed to create but restricted on read | Distinguish ACL hiding from ungenerated value |
| Duplicate DN creation | Call bind again with same DN | Receives duplicate-name error and preserves original entry |

### Practical Scenario

An HR service wants to create a new account and save the directory-issued identifier into an internal database. Design the workflow:

1. Validate the application-supplied `uid` and prepare all schema-required attributes.
2. Construct the DN with `LdapNameBuilder`, sending `LdapTemplate.bind(...)` over an LDAPS/StartTLS-protected connection.
3. Upon successful bind, call lookup requesting the **exact identifier attribute supported by the server** (`entryUUID` or equivalent).
4. If no ID is returned, classify the cause: unsupported by server, ACL denies read, data not yet ready, or misconfiguration.
5. Persist the mapping between the internal ID and LDAP ID; define retry/reconciliation rules if bind succeeded yet saving to the database failed.
6. Retest the workflow using a least-privilege account and ensure no sensitive values are logged.

> Note on consistency: LDAP bind and standard database insert/update statements belong to **two separate transactional systems**. Never assume both automatically roll back together. Put reconciliation or compensating workflows in place.

## 10. Self-Check Questions

1. `objectClass` permits the `mail` attribute (`MAY`). Does that mean the server will auto-populate `mail` when omitted by the client?
2. Why is a default lookup failing to return `createTimestamp` insufficient to conclude the attribute was not generated?
3. Do `entryUUID` and `objectGUID` share the same name and data type across all LDAP servers?
4. Why shouldn't you write `createTimestamp` into `BasicAttributes` before calling `bind`?
5. Does `creatorsName` always identify the end employee who clicked the button in a web UI?
6. One server automatically sets `employeeType=internal` via a plugin. If migrating to another server without that plugin, what must the application do?
7. After creating an entry successfully, looking up the ID fails due to missing permissions. How should you handle this without accidentally creating a duplicate entry?
8. When syncing data across multiple systems, why is reconciliation needed after saving an LDAP server-issued ID?

## 11. Key Takeaways

In **Spring LDAP**, `LdapTemplate.bind(...)` sends entry-creation data to the LDAP server; attributes **generated or managed by the server** must be verified by reading the entry back. Operational attributes such as `createTimestamp`, `creatorsName`, and `modifyTimestamp` typically do not appear in default lookup results unless explicitly requested. Identifier attributes like `entryUUID` or `objectGUID` are directory-specific, differing in name and representation.

**Schemas do not automatically generate defaults for every attribute.** The application must supply required data, while server-side defaults depend on specific plugins, policies, and implementations. A solid design distinguishes client-sent values, server-assigned values, and operational attributes—handling bind errors, ACLs, vendor differences, and cross-system consistency failures properly.

## References

- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): objectClass, schema, operational attributes, and standard operational fields.
- [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP Add, Search, and selecting returned attributes.
- [RFC 3673 — LDAP All Operational Attributes](https://www.rfc-editor.org/rfc/rfc3673): `+` selector in LDAP Search.
- [RFC 4530 — Lightweight Directory Access Protocol (LDAP) entryUUID Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530): `entryUUID` attribute on supporting systems.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `bind(...)`, `lookup(...)`, and `AttributesMapper`.
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html): building DNs with `LdapNameBuilder`, working with `ContextSource`.
