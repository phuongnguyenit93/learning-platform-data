# Single-Valued and Multi-Valued Attributes

In the **Attributes and Schema** chapter of **SPRING_LDAP**, an LDAP entry is described by **attributes** such as `cn`, `sn`, `employeeNumber`, `telephoneNumber`, or `member`. An attribute can hold **a single value** or **multiple values**; this capability is defined by the *attribute type* in the schema, rather than being inferred simply because the current data happens to have one value.

This is foundational knowledge when working with a directory service through **Spring LDAP**: `LdapTemplate`, `LdapClient`, and ODM must all respect the schema enforced by the server. If an application reads a multi-valued attribute as a single string, the remaining values may be missed. If an application uses a full replacement operation when it only intends to add one value, existing data may be lost. Understanding the allowed number of values also helps with writing filters, handling errors, configuring authorization, and safely testing LDAP access.

**After this lesson, you will be able to:**

1. Distinguish between *single-valued* and *multi-valued* attributes.
2. Read the `SINGLE-VALUE` definition in a schema and distinguish it from `MUST` and `MAY` on an object class.
3. Represent multi-valued attributes in LDIF, Java/JNDI, and Spring LDAP.
4. Choose the right operation to **add a value**, **replace a set of values**, or **remove a value**.
5. Identify schema errors, duplicate data errors, and the risks of losing values during updates.

## 1. What Is an Attribute?

An **entry** in LDAP is an object located at a **Distinguished Name (DN)**. An entry contains a set of attributes. Each attribute is identified by an **attribute description**, typically starting with the name of the *attribute type*, and holds one or more values stored according to schema rules.

Example representation in LDIF:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
employeeNumber: E-1042
telephoneNumber: +84 24 3555 0101
telephoneNumber: +84 28 3555 0102
mail: lan@example.org
```

In this example:

- `employeeNumber` currently has **one** value, `E-1042`.
- `telephoneNumber` has **two** values, written on two LDIF lines with the same attribute name.
- `objectClass` appears multiple times because the entry belongs to multiple object classes.
- `cn`, `sn`, and `mail` each currently have only one value in the sample entry; **that alone is not enough to conclude that the schema allows only one**.

One way to visualize it:

```text
Entry: uid=lan,ou=people,dc=example,dc=org
├── employeeNumber
│   └── "E-1042"
├── telephoneNumber
│   ├── "+84 24 3555 0101"
│   └── "+84 28 3555 0102"
└── objectClass
    ├── top
    ├── person
    ├── organizationalPerson
    └── inetOrgPerson
```

The values in a multi-valued attribute form a set in LDAP semantics; they **do not create additional child entries** and **are not new RDNs**. A DN having multiple RDNs and an attribute having multiple values are two independent concepts.

## 2. Single-Valued vs. Multi-Valued: The Rule Lives in the Schema

A **single-valued attribute** has at most one value in an entry. That attribute can be absent if the object class and related rules allow it; "single-valued" is **not synonymous** with "always required".

A **multi-valued attribute** can hold multiple values under the same attribute in an entry. A specific entry might store only one value, yet the schema still permits multiple values. If there are no values yet, the attribute is typically **absent**, rather than being represented as a stored empty list as a separate attribute.

| Characteristic | Single-Valued Attribute | Multi-Valued Attribute |
| --- | --- | --- |
| Maximum number of values per schema | 1 | Can be greater than 1; still subject to server/policy limits. |
| When one value is already present | Cannot add a second value to the same attribute. | Can add another value if valid and not considered a duplicate. |
| When no value is present | Can add one value if the attribute is allowed. | Can add one or more values if valid. |
| Common update operations | Replace the existing value or remove it if not required. | Add/remove specific values or replace the entire set of values. |
| Examples from common schemas | `employeeNumber` of `inetOrgPerson`. | `telephoneNumber`, `member` of a group, `objectClass`. |

### `SINGLE-VALUE` Is Part of the Attribute Type Definition

In an LDAP schema description, an *attribute type* can carry the `SINGLE-VALUE` flag. Here is an abbreviated excerpt to illustrate the meaning (not a complete schema declaration):

```text
attributeTypes: ( ... NAME 'employeeNumber' ... SINGLE-VALUE )
attributeTypes: ( ... NAME 'telephoneNumber' ... )
```

For an attribute type declared with `SINGLE-VALUE`, the server allows at most one value for that attribute per entry. In standard LDAP schemas, if the **`SINGLE-VALUE` flag is absent**, the attribute type by definition permits multiple values. However, additional server constraints, application logic, or organizational policies may still restrict the actual data.

Do not guess based on the attribute name. For example, a person entering only one email address does not make `mail` single-valued; in many common LDAP schemas, `mail` can accept multiple values. Always check the **actual server schema** before fixing a Java field to a single string.

### "Having One Value" in Data vs. "Allowed Only One Value" in Schema

Suppose two entries both have:

```ldif
telephoneNumber: +84 24 3555 0101
```

That only tells you **each entry currently has one phone number**. When the schema allows multiple values, the application can still add:

```ldif
telephoneNumber: +84 28 3555 0102
```

By contrast, once `employeeNumber: E-1042` already exists, a request to **add** `employeeNumber: E-1043` to the same entry violates the single-value constraint. To change the employee number, you must **replace** the existing value according to business rules.

## 3. Do Not Confuse `SINGLE-VALUE` with `MUST` and `MAY`

An LDAP schema contains several kinds of rules. Two kinds commonly seen together on the same entry are:

- **Attribute type** defines syntax, matching rules, and **whether multiple values are allowed** (for example, the `SINGLE-VALUE` flag).
- **Object class** defines which attributes an entry **must contain** (`MUST`) and which attributes it **may contain** (`MAY`).

These two groups of rules answer **two different questions**:

| Question | Corresponding Rule |
| --- | --- |
| Must an entry of this class contain `cn`? | `MUST` on the object class. |
| Can an entry of this class contain `telephoneNumber`? | `MAY` on the object class (or allowed by an inherited/auxiliary class). |
| Can an entry have two `telephoneNumber` values? | Attribute type definition, such as `SINGLE-VALUE`. |
| If an attribute is required, can all of its values be removed? | No, because that would violate the `MUST` requirement. |

For example, the `person` object class typically requires `cn` and `sn`. That requirement does not mean `cn` and `sn` must be single-valued: depending on the schema, an entry can contain multiple accepted values for these attributes.

Conversely, `employeeNumber` can be **single-valued but optional** in `inetOrgPerson`. An entry can still be valid without `employeeNumber` if no other rules require it.

**Distinguish these three states:**

1. The attribute is **not allowed** to appear in the entry according to the object class/schema.
2. The attribute is **allowed but optional**; it may have no value.
3. The attribute is **required** to exist; the maximum number of values is still governed by the attribute type.

Just because the schema allows an attribute does not mean the LDAP account has **write permission** for that attribute. Access Control Lists (ACLs), read-only attributes, and server policies can still reject updates.

## 4. Multi-Valued Does Not Mean Ordered List

For multi-valued attributes like `telephoneNumber` or `member`, LDAP fundamentally treats the values as a **set**, without guaranteeing a stable order to the application. This has three consequences:

- **Do not rely on position:** the "first phone number" read on one call is not guaranteed to be the "preferred number" on another call.
- **Duplicates are not silently accepted by default:** the server uses the attribute's matching rule to determine whether a value is duplicate/equivalent; sending a value that already exists can cause an error.
- **Do not encode priority through order:** if the application needs a primary phone number, use a dedicated business rule/attribute or a storage model that explicitly supports that meaning.

The following LDIF example does not state that the number on the first line must always be called first:

```ldif
telephoneNumber: +84 24 3555 0101
telephoneNumber: +84 28 3555 0102
```

If you want stable display ordering in a UI, the application can **sort a copy** of the values after reading them, but that sorting is an application choice, not an intrinsic order guaranteed by LDAP.

### Value Type vs. Number of Values

An attribute type also has a **syntax** (such as Directory String, Telephone Number, DN, or Octet String) and matching rules. **Syntax does not determine cardinality**.

- A multi-valued attribute can still contain string values.
- A single-valued attribute can contain binary values.
- Each value may need conversion from `byte[]` or an appropriate type; do not force every attribute into a `String`.
- When comparing data, LDAP matching rules may differ from `String.equals()` in Java, for example in case sensitivity or value normalization.

Therefore, a Spring LDAP application needs to know both the **data type** and the **cardinality** of each attribute.

## 5. Practical Example: Employee Profile and Group

An employee entry using common `inetOrgPerson` attributes:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
employeeNumber: E-1042
telephoneNumber: +84 24 3555 0101
telephoneNumber: +84 28 3555 0102
mail: lan@example.org
```

Here, `employeeNumber` illustrates data that should have only one value per entry according to its attribute type definition. `telephoneNumber` illustrates data that can have multiple values. `mail` currently holds only one value in the sample data; do not assume from this that every schema defines it as single-valued.

A `groupOfNames` group entry can store multiple member DNs in the `member` attribute:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org
```

Key points to note:

1. **One group entry** contains **one multi-valued `member` attribute**; each value is the DN of a member.
2. In the standard `groupOfNames` schema, `member` is a **required** attribute. Removing the last member value can cause the entry to violate the schema; if empty groups are needed, a design/schema that supports that case is required.
3. A group having multiple members does not mean each member is a child entry of the group. Each `member` value is a **DN reference** to another entry, which may reside under `ou=people`.

These examples only apply when the server schema supports the corresponding object classes/attributes and the account being used has sufficient permissions.

## 6. Reading Single-Valued and Multi-Valued Attributes with Spring LDAP

Assume the application's `ContextSource` configuration sets the base DN to `dc=example,dc=org`. In `LdapTemplate`, the DN passed in the examples below is **relative to the base**: `uid=lan,ou=people`.

### Concise Approach with `DirContextOperations`

`LdapTemplate.lookupContext()` lets you read an entry as a `DirContextOperations`:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonAttributeReader {

    private final LdapTemplate ldapTemplate;

    public PersonAttributeReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void printContact(String uid) {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirContextOperations entry = ldapTemplate.lookupContext(dn);

        // Single-valued according to the example schema:
        String employeeNumber = entry.getStringAttribute("employeeNumber");

        // Multi-valued: retrieve all values instead of just one.
        String[] phones = entry.getStringAttributes("telephoneNumber");

        System.out.println("employeeNumber = " + employeeNumber);
        if (phones != null) {
            for (String phone : phones) {
                System.out.println("telephoneNumber = " + phone);
            }
        }
    }
}
```

In this example:

- `getStringAttribute("employeeNumber")` is appropriate because the schema defines the attribute as single-valued.
- `getStringAttributes("telephoneNumber")` is appropriate because all phone numbers need to be processed.
- Absent attributes must be handled as missing values. Do not assume an optional attribute is always present.
- Do not call string conversion methods on attributes with binary syntax unless you know how to map them properly.

**Common mistake:** calling `getStringAttribute("telephoneNumber")` and assuming the entry has only one phone number. When an API retrieves a single value from a multi-valued attribute, the remaining values may be ignored; an application should not pick an arbitrary value when the business logic needs all of them.

### General Approach with JNDI `Attributes` and `Attribute`

`LdapTemplate.lookup()` can use `AttributesMapper` to convert LDAP data into Java objects. For multi-valued attributes, JNDI provides `Attribute.getAll()` to iterate through each value:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.Name;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

record PersonContact(String employeeNumber, List<String> phoneNumbers) {}

public class PersonContactRepository {

    private final LdapTemplate ldapTemplate;

    public PersonContactRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public PersonContact load(String uid) {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        return ldapTemplate.lookup(dn, (AttributesMapper<PersonContact>) attrs -> {
            Attribute codeAttr = attrs.get("employeeNumber");
            String employeeNumber = codeAttr == null
                    ? null : (String) codeAttr.get();

            return new PersonContact(
                    employeeNumber,
                    readAllStrings(attrs, "telephoneNumber"));
        });
    }

    private static List<String> readAllStrings(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        if (attr == null) {
            return List.of();
        }

        List<String> result = new ArrayList<>();
        NamingEnumeration<?> values = attr.getAll();
        try {
            while (values.hasMore()) {
                result.add((String) values.next());
            }
        } finally {
            values.close();
        }
        return List.copyOf(result);
    }
}
```

This code assumes `telephoneNumber` has string values, matching the example schema. If reading a binary attribute, handle the proper value type instead of casting to `(String)`. `List.copyOf(result)` only creates an immutable copy; it **does not make the LDAP read order guaranteed**.

### When Using `LdapClient` or ODM

The fluent `LdapClient` API can express read/search operations more clearly; exact method names and overloads should be checked against the Spring LDAP version in use. Regardless of which API you choose, you still must decide which attributes should be returned as **a single value**, **a set of values**, or **binary data**.

Spring LDAP ODM supports mapping entries to Java objects. A conceptual model looks like this:

```java
import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=people", objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
})
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "employeeNumber")
    private String employeeNumber;

    @Attribute(name = "telephoneNumber")
    private Set<String> phoneNumbers;

    // Default constructor and getters/setters as required by ODM.
}
```

Choosing `String` for `employeeNumber` and `Set<String>` for `telephoneNumber` expresses the storage intent of the model. Exact compatibility between collection types, converters, and save operations should be verified against your library version and active schema. When business logic needs to keep all unordered values, `Set` usually expresses intent better than a single string.

## 7. Creating an Entry with Multi-Valued Attributes

When creating a new entry, `DirContextAdapter` lets you set a single value or a set of values before calling `LdapTemplate.bind()`:

```java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonCreator {

    private final LdapTemplate ldapTemplate;

    public PersonCreator(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createLan() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "lan")
                .build();

        DirContextAdapter entry = new DirContextAdapter(dn);

        entry.setAttributeValues("objectClass", new String[] {
                "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        entry.setAttributeValue("uid", "lan");
        entry.setAttributeValue("cn", "Nguyen Thi Lan");
        entry.setAttributeValue("sn", "Nguyen");
        entry.setAttributeValue("employeeNumber", "E-1042");
        entry.setAttributeValues("telephoneNumber", new String[] {
                "+84 24 3555 0101",
                "+84 28 3555 0102"
        });

        ldapTemplate.bind(entry);
    }
}
```

**Points to remember:**

- `setAttributeValue(name, value)` sets a single value, suitable for schema-defined single-valued attributes or cases where only one value is needed.
- `setAttributeValues(name, values)` sets all values of the attribute on the object being constructed.
- `objectClass` is multi-valued and must include appropriate object classes for the entry to be accepted by the schema.
- `bind(entry)` here **adds an entry** to the directory, which differs from an **authentication bind** used to verify identity with credentials.
- Entry creation success also depends on the DN not already existing, valid object classes/attributes, ACLs, and server constraints.

Do not try to populate a multi-valued attribute with a dummy placeholder value when no phone number exists yet: if the attribute is optional and has no values, it should normally remain **absent**.

## 8. Modifying Values: How Add, Replace, and Remove Differ

The same multi-valued attribute can be updated with three completely different intentions:

| Intent | Appropriate JNDI Operation | Expected Outcome |
| --- | --- | --- |
| Add a phone number, keeping existing ones | `ADD_ATTRIBUTE` with the new value | The value set is expanded. |
| Replace the entire phone number list | `REPLACE_ATTRIBUTE` with the new set | Old values are replaced by the new set. |
| Remove one specific phone number | `REMOVE_ATTRIBUTE` with the target value | The specified value is removed; others remain. |
| Change single-valued employee number | `REPLACE_ATTRIBUTE` with a new value | The old single value is replaced. |

### Adding a Value Without Removing Existing Values

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class ContactUpdater {

    private final LdapTemplate ldapTemplate;

    public ContactUpdater(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    private Name personDn(String uid) {
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }

    public void addPhone(String uid, String phone) {
        ModificationItem addPhone = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("telephoneNumber", phone));

        ldapTemplate.modifyAttributes(
                personDn(uid), new ModificationItem[] {addPhone});
    }

    public void removePhone(String uid, String phone) {
        ModificationItem removePhone = new ModificationItem(
                DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute("telephoneNumber", phone));

        ldapTemplate.modifyAttributes(
                personDn(uid), new ModificationItem[] {removePhone});
    }

    public void replaceEmployeeNumber(String uid, String employeeNumber) {
        ModificationItem replaceCode = new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("employeeNumber", employeeNumber));

        ldapTemplate.modifyAttributes(
                personDn(uid), new ModificationItem[] {replaceCode});
    }
}
```

With `ADD_ATTRIBUTE`, the server checks whether the new value is valid, whether it is considered a duplicate of an existing value, and whether it is restricted by `SINGLE-VALUE`. With `REMOVE_ATTRIBUTE` specifying a value, only the matching value is targeted for removal. If you use an operation that removes the **entire attribute** without specifying a value, all values of that attribute can be removed; avoid that when your goal is only to remove one member or one phone number.

### Replacing the Entire Set of Values

If the profile management system is the **system of record** for the phone number list, it can intentionally replace the entire list using `REPLACE_ATTRIBUTE`:

```java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

// Inside ContactUpdater:
public void replaceAllPhones(String uid) {
    BasicAttribute phones = new BasicAttribute("telephoneNumber");
    phones.add("+84 24 3555 0199");
    phones.add("+84 28 3555 0188");

    ModificationItem replacePhones = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE, phones);

    ldapTemplate.modifyAttributes(
            personDn(uid), new ModificationItem[] {replacePhones});
}
```

**Data loss warning:** if an entry currently contains three phone numbers and the request sends only one new number, `REPLACE_ATTRIBUTE` replaces the **entire set** with just that one number. The other two numbers will not be preserved unless they are included in the replacement value set.

The same applies to `DirContextOperations.setAttributeValues()` combined with `modifyAttributes()`: this operation is meant to set a new value set for the attribute. Use it only when the application intends and is authorized to update the full set.

### Case Study: Groups with Multi-Valued `member`

For a group:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org
```

To add a person, use an operation equivalent to `ADD_ATTRIBUTE("member", "uid=an,...")` rather than replacing all of `member` with the new person. Removing all members may be rejected by the `groupOfNames` schema because `member` is a required attribute.

When values are DNs, construct member DNs using LDAP name-handling APIs instead of concatenating user input strings. DN changes caused by rename/move operations must also be handled according to reference mechanisms and server capabilities, rather than assuming all `member` values will update automatically.

## 9. Searching on Multi-Valued Attributes

An LDAP filter compares a multi-valued attribute against a given value according to matching rules. An equality condition can match when **at least one value** of the attribute satisfies the comparison.

For example, Lan's entry contains:

```ldif
telephoneNumber: +84 24 3555 0101
telephoneNumber: +84 28 3555 0102
```

If the server supports equality matching for the attribute and normalizes the value accordingly, an appropriate filter can be:

```text
(telephoneNumber=+84 28 3555 0102)
```

The entry can still match even if that number is not the first value listed in LDIF. When you need to find entries that **have at least one** phone number, use a presence filter:

```text
(telephoneNumber=*)
```

These two filters are different: an equality filter looks for a matching value; a presence filter only requires that the attribute exists.

Example building a query with Spring LDAP using user-supplied input:

```java
import java.util.List;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class PhoneSearch {
    private final LdapTemplate ldapTemplate;

    public PhoneSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNamesByPhone(String phone) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchControls.SUBTREE_SCOPE)
                .where("telephoneNumber").is(phone);

        return ldapTemplate.search(query,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get());
    }
}
```

Never concatenate user input directly into an LDAP filter string: characters such as `*`, parentheses, and backslashes have special meaning. Use a query builder or escaping/parameter binding mechanisms appropriate for your Spring LDAP version.

Also, **finding the same phone number on multiple entries** is not automatically an LDAP error: whether an attribute allows multiple values per entry is distinct from whether a value must be **unique across the entire directory**. If business rules require cross-entry uniqueness, verify server capabilities/constraints and design concurrency controls accordingly.

## 10. Error Handling and Safe Data Choices

Some common errors when manipulating attributes:

| Situation | Possible Cause | How to Handle |
| --- | --- | --- |
| Adding a second value to a single-valued attribute | Violates `SINGLE-VALUE`. | Use replace when the intent is to change the value; verify the schema. |
| Re-adding an existing value | Server detects a duplicate per matching rule. | Check current state; handle duplicate data errors according to business logic. |
| Removing the last value of a `MUST` attribute | Entry no longer satisfies the object class. | Retain a required value or change the schema/model as permitted. |
| Writing a disallowed attribute | Attribute is not in applicable `MUST`/`MAY` or has extra constraints. | Check the object class and server schema. |
| Writing a readable attribute without modify rights | ACL does not allow updates. | Use a service account with least privilege sufficient for the feature. |
| Seeing only one value even though LDAP stores multiple | Application calls a single-value getter or DTO only has `String`. | Use multi-valued getters, collections, and iterate over all values. |
| Garbled values or cast errors | Attribute has binary/special syntax. | Read using the proper type, converter, and encoding rules. |
| Losing group members after an update | Replacing all `member` values just to add one member. | Use value-specific add/remove or controlled merging. |

Relevant LDAP result codes can include `19` (*constraint violation*), `20` (*attributeOrValueExists*), `16` (*noSuchAttribute*), `17` (*undefinedAttributeType*), `50` (*insufficientAccessRights*), and `65` (*objectClassViolation*). The exact code depends on the operation type, schema, and server; Spring LDAP can map them to corresponding exceptions. Log the error type and sufficient technical context without logging secrets or sensitive data.

### Data Security and Integrity

1. **Read only the attributes you need:** search results should not automatically expose all user attributes, especially security-sensitive information, through public APIs.
2. **Use protected connections:** LDAPS or StartTLS must verify certificates properly. Avoid transmitting credentials and personal data over unprotected connections.
3. **Separate read and write privileges:** lookup-only services can use a read-only bind account. Permission to modify `member` or profiles should only be granted to features that require it.
4. **Account for concurrent updates:** two processes reading the same set of values and then each performing a replace can overwrite each other's updates. Targeted add/remove operations are usually preferable; if a replace is necessary, design conflict control based on server capabilities.
5. **Do not assume from other environments:** standard schemas, Active Directory variants, custom attributes, and deployment policies can differ. Verify the target LDAP configuration before assuming any attribute is single-valued.

Some servers publish schema information via `subschemaSubentry` or an admin interface; querying the schema may require appropriate permissions. If definitions are unavailable, ask the directory administrator or consult that specific server's configuration/schema instead of guessing cardinality.

## 11. Practice Exercises

Practice against a test LDAP server with an appropriate schema, modifiable test data, and two bind accounts: one read-only and one with update rights on the sample OU. Use a properly configured TLS connection. Do not attempt writes against a real user directory without authorization and organizational approval.

### Exercise 1 — Read and Determine Cardinality

Given the entry:

```ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Tran Van An
sn: Tran
employeeNumber: E-2020
telephoneNumber: +84 24 3000 1000
telephoneNumber: +84 28 3000 2000
mail: an@example.org
```

Answer the following:

1. Which attributes **currently have** multiple values?
2. From the data above, can you conclude that `mail` is `SINGLE-VALUE`?
3. If all `sn` values are removed, which condition might the entry violate?
4. To change `employeeNumber`, should you use add or replace?

### Exercise 2 — Add and Remove a Single Value

Use `LdapTemplate` and `ModificationItem` to:

1. Add `telephoneNumber: +84 236 3000 3000` for `uid=an`.
2. Read the entry back and verify all three phone numbers exist.
3. Remove **only** `telephoneNumber: +84 24 3000 1000`.
4. Read the entry back; verify the remaining two numbers were not lost.

Question: if you used `REPLACE_ATTRIBUTE` with **one new number** in step 1, what would happen?

### Exercise 3 — Test Schema Constraints

On allowed test data:

1. Create an entry with a valid `employeeNumber`.
2. Try adding a second `employeeNumber` value using `ADD_ATTRIBUTE`.
3. Note the actual error type and explain why the server rejected it.
4. Use `REPLACE_ATTRIBUTE` to change `employeeNumber` and verify only the new value remains.

### Exercise 4 — Group Members

Suppose `cn=developers` is a `groupOfNames` group with two `member` values. Write pseudo-code or Java to add a third member without losing the two existing members. Identify what can happen when removing the last two `member` values.

### Suggested Answers

1. **Exercise 1:** `objectClass` and `telephoneNumber` currently have multiple values. You cannot infer that `mail` is single-valued from an entry that happens to have one email. `sn` is a required attribute in standard `person`, so removing all values can violate `MUST`. Changing `employeeNumber` uses **replace**.
2. **Exercise 2:** Use `ADD_ATTRIBUTE` with the new value, then `REMOVE_ATTRIBUTE` with the exact value to remove. If you replace with only the new number, the old numbers will be overwritten.
3. **Exercise 3:** Adding a second value to a `SINGLE-VALUE` attribute violates the schema; the way to change it is replace. The exact error code can depend on the server.
4. **Exercise 4:** Use `ADD_ATTRIBUTE` for `member` with the new member's DN. Removing all values of `member` in `groupOfNames` can violate the required attribute constraint.

## 12. Takeaways and Self-Check

- **Single-valued/multi-valued is a schema attribute type constraint.** An attribute currently having one value does not prove it is declared `SINGLE-VALUE`.
- **`MUST`/`MAY` and `SINGLE-VALUE` are independent:** one governs attribute presence; the other governs the maximum number of values.
- **Multi-valued attributes have no guaranteed order.** When reading, retrieve all values and choose an appropriate Java structure.
- **Update operations must match intent:** `ADD_ATTRIBUTE` adds, `REPLACE_ATTRIBUTE` replaces the set, and `REMOVE_ATTRIBUTE` removes a value or attribute depending on usage.
- **Spring LDAP does not bypass the schema:** whether using `LdapTemplate`, `LdapClient`, or ODM, directory server validation and ACLs still apply.
- **Data safety depends on both update method and permissions:** especially for `member`, `telephoneNumber`, and attributes synchronized from multiple sources.

**End-of-lesson self-check question:** If an API receives a new phone number to append to a user, why can calling `setAttributeValues("telephoneNumber", new String[]{phone})` and saving be more dangerous than an `ADD_ATTRIBUTE` operation on that single value? Explain in terms of the impact on existing phone numbers and concurrent update requests.

**Further references:** RFC 4512 (*LDAP Directory Information Models*), RFC 4517 (*LDAP Syntaxes and Matching Rules*), RFC 4519 (*Schema for User Applications*), RFC 2798 (*inetOrgPerson*), and Spring LDAP API documentation for `LdapTemplate`, `DirContextOperations`, `AttributesMapper`, and JNDI `ModificationItem`.
