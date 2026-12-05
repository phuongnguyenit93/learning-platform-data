# Operational Attributes vs. Business Attributes

An LDAP entry does not only store data that an application directly processes, such as an employee's name, email, or department. It can also carry information managed by the directory system itself, such as creation time, modification time, the account that performed an operation, or a server-assigned entry identifier. In LDAP, this second group is called **operational attributes**.

This lesson belongs to the **Attributes and Schema** chapter of the **SPRING_LDAP** module, designed for learners using LDAP through Spring LDAP: from DNs, schemas, filters, and searches to reading/writing entries with `LdapTemplate`, `LdapClient`, or ODM. Knowing how to distinguish these two attribute groups helps you read data accurately, understand why certain fields do not appear in search results, and avoid attempting to write values controlled by the server.

**After this lesson, you will be able to:**

- Distinguish **user/application attributes**, **operational attributes**, and application **business attributes**.
- Recognize the role of `USAGE`, `NO-USER-MODIFICATION`, and `SINGLE-VALUE` in an LDAP schema.
- Use `*` and `+` when requesting LDAP attributes; know when to request specific attribute names.
- Read operational attributes safely with `LdapTemplate` and handle cases where they are not returned.
- Explain the limitations of `createTimestamp`, `modifyTimestamp`, `creatorsName`, and `entryUUID` in business logic, synchronization, and testing.

## 1. Two Layers of Information in One Entry

Suppose LDAP contains a user entry:

```text
dn: uid=an,ou=People,dc=example,dc=org
```

An HR application needs to read `uid`, `cn`, `mail`, `employeeNumber`, and `departmentNumber` to display the profile. At the same time, directory administration systems may need to know when the entry was created, when it was last modified, and what internal identifier it carries.

| Question | Example Attributes | Purpose |
| --- | --- | --- |
| Who is the employee? | `uid`, `cn`, `sn` | Identification and display information |
| How to contact them? | `mail`, `telephoneNumber` | Application-serving data |
| Which department do they belong to? | `departmentNumber` | Business classification |
| When was the entry created? | `createTimestamp` | Metadata recorded by the directory |
| When was the entry modified? | `modifyTimestamp` | Tracking entry changes |
| Who performed the operation? | `creatorsName`, `modifiersName` | Metadata on the LDAP identity that performed the operation |
| What server-assigned ID does the entry have? | `entryUUID` | Supports referencing/synchronization depending on the system |

**"Business attribute" is not the name of a standard LDAP `USAGE` value.** It is a practical term for attributes an application uses to model its domain data, such as an employee ID or department. In the schema, most of these attributes belong to **user/application attributes** with `USAGE userApplications`.

Conversely, an **operational attribute** is a category identified by the `USAGE` rule in the schema. You should not classify an attribute solely by its name, by whether it is "important", or by whether an application can write to it.

## 2. How Does the LDAP Schema Classify Attributes?

An LDAP schema defines each **attribute type**: its name, OID, value syntax (`SYNTAX`), matching rules (`EQUALITY`, `ORDERING`, `SUBSTR`), single- or multi-valued nature, and how the attribute is used (`USAGE`).

According to [RFC 4512](https://www.rfc-editor.org/rfc/rfc4512.html), `USAGE` has four values:

| `USAGE` Value | Category | Meaning |
| --- | --- | --- |
| `userApplications` | User/application attribute | Data intended for applications/users; this is the **default value** if an attribute type declaration omits `USAGE` |
| `directoryOperation` | Operational attribute | Supports directory administrative/operational functions |
| `distributedOperation` | Operational attribute | Supports distributed directory operations |
| `dSAOperation` | Operational attribute | Supports Directory System Agent (DSA, i.e., the LDAP server component) operations |

This can be depicted as a diagram:

```text
Attribute type in LDAP schema
│
├── USAGE userApplications
│   ├── uid, cn, sn, mail
│   ├── employeeNumber, departmentNumber
│   └── member, userPassword (depending on schema and read permissions)
│
└── USAGE other than userApplications  →  operational
    ├── directoryOperation
    │   ├── createTimestamp, modifyTimestamp
    │   ├── creatorsName, modifiersName
    │   ├── structuralObjectClass
    │   └── entryUUID (if supported by server)
    ├── distributedOperation
    └── dSAOperation
```

In the diagram above, the examples depend on the schema and server support. Not every LDAP server provides all attribute names or identical display behavior.

### 2.1. `USAGE` and `NO-USER-MODIFICATION` Are Two Different Concepts

Consider the abbreviated schema definition for `modifyTimestamp`:

```text
( 2.5.18.2 NAME 'modifyTimestamp'
  EQUALITY generalizedTimeMatch
  ORDERING generalizedTimeOrderingMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.24
  SINGLE-VALUE
  NO-USER-MODIFICATION
  USAGE directoryOperation )
```

Meaning of the main parts:

- `USAGE directoryOperation`: belongs to the operational category.
- `NO-USER-MODIFICATION`: LDAP users cannot directly modify this attribute via normal update operations.
- `SINGLE-VALUE`: at most one value per the schema.
- `SYNTAX` and `EQUALITY`/`ORDERING`: specify the timestamp data format and matching rules.

**`USAGE` answers "what purpose does the attribute serve in the directory model?"; `NO-USER-MODIFICATION` answers "may a client modify this attribute directly?".** Many operational attributes are server-managed metadata and do not allow direct modification. Still, to determine whether a write operation is valid, always check the exact schema, permissions, and server rules rather than guessing solely from the word "operational".

Conversely, **`userPassword` is not automatically an operational attribute**. In many standard schemas, it is a user/application attribute even though it is highly sensitive, may be hidden by ACLs, and is tightly controlled by password-change workflows. *Sensitivity* is not the criterion for `USAGE` classification.

### 2.2. `objectClass` Rules Still Apply

Regardless of which category an attribute belongs to, it must still follow the schema. An entry's `objectClass` governs which business attributes may or must appear (`MAY`/`MUST`), whereas operational attributes may be created, maintained, or computed by the server according to its rules.

For example, an `inetOrgPerson` entry can have `cn`, `sn`, `uid`, `mail`, and `employeeNumber` depending on schema configuration. That does not mean you can send an add request containing an arbitrary `createTimestamp`: that attribute is typically generated by the server and declared `NO-USER-MODIFICATION`.

## 3. Commonly Encountered Operational Attributes

| Attribute | Information Represented | Notes |
| --- | --- | --- |
| `createTimestamp` | Time the server recorded the entry's creation | Represents entry creation in the directory, not necessarily the employee's hire date |
| `modifyTimestamp` | Time the server recorded the most recent modification to the entry | Does not specify exactly which attribute changed |
| `creatorsName` | LDAP identity DN recorded when creating the entry | May be a service account, not the actual human actor |
| `modifiersName` | LDAP identity DN recorded for the most recent modification | May differ from the business actor at the application layer |
| `structuralObjectClass` | Effective structural object class of the entry | Useful when diagnosing schema issues |
| `subschemaSubentry` | DN pointing to the subschema applicable to the entry | Helps locate `attributeTypes` and `objectClasses` definitions |
| `hasSubordinates` | Server indicator of whether the entry has child entries, if supported | Depends on server features and visibility permissions |
| `entryUUID` | Server-assigned entry identifier per RFC 4530 | Not available on every server; do not treat as an employee ID |
| `entryDN` | Entry DN exposed as an operational attribute per RFC 5020, if supported | Does not mean every server supports filtering or returning it identically |

Beyond standard names, each system may have **its own operational attributes**. For instance, `entryCSN` and `contextCSN` are common in OpenLDAP deployments; `memberOf` may be provided as a generated/operational attribute via certain mechanisms or overlays. **Do not assume every server provides `memberOf` or classifies it the same way.** In particular, do not confuse `member` (a group's list of member DNs, typically an application attribute) with `memberOf` (membership viewed from the entry side as provided by server capabilities).

### 3.1. Sample Data When Reading an Entry

Assume a server whose schema and policy permit reading the following attributes. This is an example of **query output**, not an `ldapadd` input: the operational attributes below are maintained by the server.

```ldif
dn: uid=an,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen
mail: an@example.org
employeeNumber: NV-1024
departmentNumber: ENG
createTimestamp: 20261121083000Z
modifyTimestamp: 20261126094510Z
creatorsName: cn=provisioning,ou=ServiceAccounts,dc=example,dc=org
modifiersName: cn=hr-sync,ou=ServiceAccounts,dc=example,dc=org
entryUUID: 550e8400-e29b-41d4-a716-446655440000
```

The `uid`, `cn`, `mail`, and `employeeNumber` lines describe a user. The `createTimestamp`, `modifiersName`, and `entryUUID` lines help observe the state of the **entry in LDAP**.

Note the sample timestamp `20261126094510Z` in Generalized Time format (by convention here: year, month, day, hour, minute, second, and `Z` for UTC). In real integrations, parse according to the Generalized Time syntax supported by your schema/server; do not assume every server outputs the exact same sample pattern with second-level precision.

## 4. Why Do Standard Searches Not Return Operational Attributes?

When a client queries LDAP without specifying attributes to return, the server typically returns readable **user/application attributes**. **Operational attributes are usually not returned by default**. That does not prove they do not exist.

This is an important distinction between "an attribute may exist on the entry" and "an attribute is present in the returned result".

LDAP uses special **attribute selections** in queries:

| Attribute Selection | Requested Return |
| --- | --- |
| No attribute list specified | Defaults to requesting user attributes |
| `*` | All **user/application attributes** permitted to be returned |
| `+` | All **operational attributes** that the server supports for this selection mechanism and permits returning |
| `*` and `+` | Requests both groups |
| `cn mail modifyTimestamp` | Only the named attributes (if present and readable) |
| `1.1` alone | Requests no attribute values; useful when only the entry DN is needed |

The `+` symbol is the operational-attribute selection extension standardized in **RFC 3673**. A server might not support it completely, might return only a subset, or might apply ACLs. Therefore, when you only need a few metadata fields for business logic, **explicitly naming the attributes** is often easier to control than always requesting all `+`.

### 4.1. Comparing with `ldapsearch`

Examples using the OpenLDAP client in a Bash-compatible terminal. The DN and host are illustrative data; replace with your actual server and account:

```bash
# 1) Only user/application attributes
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -b "uid=an,ou=People,dc=example,dc=org" \
  -s base "(objectClass=*)" "*"

# 2) Only operational attributes (RFC 3673)
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -b "uid=an,ou=People,dc=example,dc=org" \
  -s base "(objectClass=*)" "+"

# 3) Request both groups
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -b "uid=an,ou=People,dc=example,dc=org" \
  -s base "(objectClass=*)" "*" "+"

# 4) Only specific attributes
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -b "uid=an,ou=People,dc=example,dc=org" \
  -s base "(objectClass=*)" cn mail createTimestamp modifyTimestamp
```

The illustrative commands use anonymous simple authentication (without `-D`). On servers requiring a bind, add `-D "cn=reader,ou=ServiceAccounts,dc=example,dc=org" -W` to enter the password interactively. Never place passwords directly on the command line or in shared documents.

In the commands above:

- `-b` selects the **DN of the entry to read**.
- `-s base` inspects **only that exact entry**, without searching down the subtree.
- `(objectClass=*)` is a presence filter, commonly suitable for reading an entry whose DN is already known.
- `cn mail createTimestamp modifyTimestamp` is the attribute selection list, **not a filter**.

If `cn` appears while `createTimestamp` does not in the first command, that is expected behavior. If the second or fourth command also fails to show `createTimestamp`, check access permissions, server support, entry type, and schema before concluding the attribute does not exist.

> **Querying `+` does not bypass ACLs.** A bind user without permission to read metadata will not see them just by adding `+`. Similarly, certain attributes may be treated as special, unpublished by the server, or unsupported.

### 4.2. Distinguishing Attribute List from Filter

The filter and the returned attribute list are **two independent parts** of an LDAP search:

```text
Base DN:   ou=People,dc=example,dc=org
Scope:     SUBTREE
Filter:    (uid=an)
Attributes: cn, mail, createTimestamp, modifyTimestamp
```

- **Base and scope** limit where to search.
- **Filter** determines which entries match the condition.
- **Attributes** determine which fields are requested on the matching entries.

Requesting `modifyTimestamp` in the attribute list **does not automatically filter by `modifyTimestamp`**.

## 5. Reading Operational Attributes with Spring LDAP

Spring LDAP provides APIs for querying and mapping attributes into Java objects. When an application needs to display business data alongside metadata like "last updated", **explicitly request the attributes to read**.

Assume `ContextSource` is configured with:

```java
contextSource.setBase("dc=example,dc=org");
```

Therefore, the search base in the example below is `ou=People`, **relative to** `dc=example,dc=org`.

### 5.1. Explicitly Requesting User and Operational Attributes via `LdapTemplate`

Java example:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public class PersonDirectory {
    private final LdapTemplate ldapTemplate;

    public PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<Map<String, String>> findPeopleWithMetadata() {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=People")
            .searchScope(SearchScope.SUBTREE)
            .attributes(
                "uid", "cn", "mail", "employeeNumber",
                "createTimestamp", "modifyTimestamp", "modifiersName"
            )
            .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(
            query,
            (AttributesMapper<Map<String, String>>) PersonDirectory::mapEntry
        );
    }

    private static Map<String, String> mapEntry(Attributes attrs)
            throws NamingException {
        String[] names = {
            "uid", "cn", "mail", "employeeNumber",
            "createTimestamp", "modifyTimestamp", "modifiersName"
        };

        Map<String, String> values = new LinkedHashMap<>();
        for (String name : names) {
            Attribute attribute = attrs.get(name);
            if (attribute != null && attribute.size() > 0) {
                values.put(name, String.valueOf(attribute.get()));
            }
        }
        return values;
    }
}
```

In this snippet:

1. `.base("ou=People")` sets the search branch relative to the base configured in `ContextSource`.
2. `SearchScope.SUBTREE` inspects the search base entry and all descendant levels.
3. `.where("objectClass").is("inetOrgPerson")` restricts results to person objects.
4. `.attributes(...)` requests both **business attributes** and **operational attributes** by specific name.
5. `AttributesMapper` skips absent attributes instead of assuming `attrs.get("modifyTimestamp")` is always non-`null`.

The example uses `Map<String, String>` to keep attribute reading clear. In a real application, use a strongly typed DTO, parse timestamps into appropriate date/time types, and handle multi-valued fields properly. If an attribute can hold multiple values, calling `get()` for only the first value is **not enough**; iterate through `Attribute.getAll()` or map to a collection.

**Do not assume every entry returns all requested fields.** An attribute may be missing because it has no value yet, is hidden by an ACL, is not populated, or is withheld by server-specific rules.

### 5.2. What About Using `LdapClient` or ODM?

The same principles apply:

- With `LdapClient`, specify the proper base, scope, filter, and list of requested attributes.
- With ODM, a Java class maps the appropriate LDAP attributes; if operational metadata is needed for auditing or display, ensure the query and mapping actually fetch them.
- Regardless of API, **do not assume operational metadata is returned by default like profile data**.

Do not place a `modifyTimestamp` field in a DTO and write it back to LDAP when updating a profile. For server-managed attributes, update business data normally and let the server determine the new metadata.

## 6. Reading the Schema to Determine an Attribute's Category

An attribute's name is **not enough** to confirm its classification. A more reliable approach is checking the **attribute type definition in the subschema** of the server you are accessing.

Conceptual procedure:

1. Read the `subschemaSubentry` operational attribute of an entry you have permission to access.
2. Retrieve the DN from `subschemaSubentry`; for example, the server might return `cn=Subschema`.
3. Read that subschema entry to inspect `attributeTypes` and `objectClasses` (if permissions allow).
4. Find the definition for the attribute name to check; inspect `USAGE` and `NO-USER-MODIFICATION`.

Example (the schema DN in step two depends on the server; **do not hard-code it if the server publishes a different DN**):

```bash
# Query the user entry to see where the applicable schema resides.
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -b "uid=an,ou=People,dc=example,dc=org" \
  -s base "(objectClass=*)" subschemaSubentry

# If the result is "cn=Subschema", read the schema definition:
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -b "cn=Subschema" -s base "(objectClass=subschema)" \
  attributeTypes
```

The `attributeTypes` output consists of textual schema declarations and can be very long. A declaration with `USAGE directoryOperation` belongs to the operational category; a declaration omitting `USAGE` is normally interpreted as `userApplications` by default. When the server does not grant read access to subschema, consult the official schema documentation of that specific LDAP system and confirm with the administrator.

### Custom Business Attributes

An organization may add attributes such as `costCenter`, `businessUnitCode`, or `employmentStatus`. These are **illustrative names**: they are only usable when the actual schema defines the corresponding attribute types and `objectClass` permits them.

When defining custom schemas, use valid OIDs under an OID arc owned by the organization, choose appropriate `SYNTAX` and matching rules, consider `SINGLE-VALUE`, and set `MAY`/`MUST` rules on object classes. Setting `USAGE userApplications` or omitting `USAGE` makes the attribute a user/application attribute. Do not assign `USAGE directoryOperation` simply because an internal application wants to track a "status": operational has a specific meaning in the directory model.

## 7. Application Design: Using Operational Metadata Properly

### 7.1. `modifyTimestamp` Does Not Replace a Business Audit Log

A team wanting to show "updated at 09:45" can read `modifyTimestamp`. However, from that alone **you cannot infer** whether the employee changed departments, changed emails, or was promoted. The attribute only records when the server observed an entry modification under its mechanism.

If the business requirement is "who approved the salary change?" or "what was the previous email?", use an **application-layer audit log** or an appropriate server audit mechanism. `modifiersName` may only hold a sync service account DN like `cn=hr-sync,...`, not the actual human approver.

### 7.2. `createTimestamp` Is Not the Hire Date

An entry is created when an account is provisioned into LDAP. An employee may have started earlier or been migrated from a legacy system. Therefore:

- `createTimestamp`: when the entry was created in the directory according to the server.
- `hireDate` or an equivalent business attribute (if present in the schema): the employment start date from HR data.

The two timestamps can differ without indicating any system error.

### 7.3. `entryUUID` Is Entry-Identity Metadata, Not a Customer ID

When supported by the server, `entryUUID` is useful for tracking entries in certain synchronization scenarios because a DN can change during rename/move operations. However, do not treat this value as a durable business key across **every** system, every server, and every export/import cycle without verifying platform behavior. A migration may recreate entries and generate new identifiers.

### 7.4. Read Permissions and Data Protection

Configure TLS (LDAPS or StartTLS), validate certificates, and use a bind account with **least privilege** suitable for the task. Operational attributes can expose service account names, DN structures, or sensitive operational metadata; being able to read them does not mean you should expose all of them in public APIs or logs.

**A practical strategy:** request only the attributes needed for the use case. For instance, an employee profile API fetches `cn`, `mail`, and `departmentNumber`; an admin screen might additionally need `modifyTimestamp`; a sync job might need `entryUUID` if the environment guarantees support and expected stability.

## 8. Troubleshooting When Operational Attributes Do Not Appear

| Symptom | Possibility | How to Check |
| --- | --- | --- |
| `ldapsearch` returns `cn`, `mail`, but not `modifyTimestamp` | Default queries only request user attributes | Explicitly name `modifyTimestamp` or use `+` |
| Added `+` yet metadata is still missing | Server does not fully support `+`, does not provide the attribute, or ACLs hide it | Explicitly request the attribute name; check schema/permissions |
| Spring LDAP returns `null` for `creatorsName` | Attribute is missing from the result | Check `.attributes(...)`, server, and ACLs; handle null |
| Sending `modifyTimestamp` in an update throws an error | System-managed/`NO-USER-MODIFICATION` attribute | Remove that field from the update payload; let the server maintain it |
| Querying the right attribute names returns no entry | Incorrect base DN, scope, or filter | Verify each search component independently |
| `entryUUID` exists in environment A but not in B | Different server version or type/schema | Check documentation and actual server support |
| `memberOf` behaves differently across servers | Vendor-specific attribute/overlay/configuration | Do not hardcode unverified assumptions in the application |
| Application treats every value as a single `String` | Some attributes are multi-valued or have different syntaxes | Check schema and use typed mappers |

**Testing note:** embedded LDAP servers used for unit/integration tests do not necessarily replicate all production operational attributes, ACLs, replication, or metadata. Business tests can use fixtures for these fields, but verifying real behavior requires an LDAP environment whose schema and policies closely match production.

## 9. Practice

Assume LDAP contains entry `uid=an,ou=People,dc=example,dc=org` and the server supports `createTimestamp`, `modifyTimestamp`, and `creatorsName`. `ContextSource.base` in Spring LDAP is `dc=example,dc=org`.

**Exercise 1. Classification.** For `cn`, `employeeNumber`, `createTimestamp`, `modifiersName`, and `userPassword`, indicate whether each is typically user/application or operational in standard schemas. Why can sensitivity not be used as the criterion?

**Exercise 2. CLI Query.** Write an `ldapsearch` command to retrieve only `cn` and `modifyTimestamp` for the exact `uid=an` entry. Should you use `-s base` or `-s sub`?

**Exercise 3. Spring LDAP.** Given `ContextSource.base = dc=example,dc=org`, what search base should be passed to `LdapQueryBuilder.base(...)` to find all users under `ou=People`? State how to request `modifyTimestamp` in the results.

**Exercise 4. Analyzing Missing Data.** Why might an `ldapsearch` with filter `(uid=an)` and no attribute list show `cn` but not `createTimestamp`?

**Exercise 5. Business Logic.** An employee changes their email via the HR system, and the LDAP account is updated by service account `hr-sync`. Does `modifiersName` prove that the employee themselves edited the data?

### Suggested Answers

1. `cn`, `employeeNumber`, and `userPassword` are typically user/application attributes; `createTimestamp` and `modifiersName` are operational attributes. `userPassword` can be highly sensitive, yet classification is based on `USAGE`, not secrecy.
2. Example: `ldapsearch -x -H "ldaps://ldap.example.org:636" -b "uid=an,ou=People,dc=example,dc=org" -s base "(objectClass=*)" cn modifyTimestamp`. Choose `base` because only one entry with a known DN is needed.
3. Use `.base("ou=People")` and `.searchScope(SearchScope.SUBTREE)`, combined with `.attributes("cn", "modifyTimestamp")` or another attribute list suited to the use case.
4. LDAP normally returns user attributes by default; you must explicitly request `createTimestamp` or use the `+` mechanism, and you also need read permissions.
5. No. `modifiersName` typically shows the LDAP identity recorded by the server for that modification, such as `hr-sync`; identifying the business actor requires corresponding application logs/audit records.

## 10. Takeaways

**Business attributes** serve application data and workflows; in an LDAP schema they are typically **user/application attributes** (`USAGE userApplications`). **Operational attributes** are metadata or operations-supporting attributes identified by a `USAGE` other than `userApplications`. Many operational attributes are server-maintained, cannot usually be written directly, and are not returned by default queries.

When using Spring LDAP, **explicitly specify the attributes you need**, verify `ContextSource.base`, search scope, filter, and ACLs, and handle missing attributes gracefully. Do not substitute `modifyTimestamp`, `creatorsName`, or `entryUUID` for business data or audit logs without verifying they satisfy your requirements.

### References

- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): entry model, schema, attribute types, `USAGE`, and standard operational attributes.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): search operations and attribute selection.
- [RFC 3673 — LDAP: All Operational Attributes](https://www.rfc-editor.org/rfc/rfc3673.html): `+` attribute selection.
- [RFC 4530 — LDAP: entryUUID Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530.html): `entryUUID`.
- [RFC 5020 — LDAP: entryDN Operational Attribute](https://www.rfc-editor.org/rfc/rfc5020.html): `entryDN`.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, query builder, `ContextSource`, and attribute mapping.
