# Object Classes and Required or Optional Attributes in LDAP

When creating a user in LDAP, we cannot arbitrarily attach any attribute to an entry. The server validates the entry against the **schema** to determine what object type the entry belongs to, which attributes it must have, and which additional attributes it is allowed to have. In a Spring LDAP application, understanding these rules accurately helps prevent errors when calling `LdapTemplate.bind(...)`, updating entries, and mapping data from the directory.

After this lesson, you will be able to:

- Distinguish `objectClass` from regular attributes such as `cn`, `sn`, `uid`, and `mail`.
- Explain `MUST`, `MAY`, `SUP`, and the three kinds of object classes: `ABSTRACT`, `STRUCTURAL`, and `AUXILIARY`.
- Determine the required and allowed attribute sets of an entry that has multiple object classes, including inherited classes.
- Write LDIF and create schema-compliant entries with Spring LDAP; identify common errors and how to inspect the actual schema.

## 1. What Is an Object Class?

In LDAP, an **entry** is a set of attributes identified by a **DN** (*Distinguished Name*). Each attribute has a name (attribute type) and one or more values if allowed by the schema. For example:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
givenName: An
mail: an.nguyen@example.org
```

Here:

- `dn` locates the entry in the directory tree. The `uid=an.nguyen` component is the entry's RDN (*Relative Distinguished Name*).
- `objectClass` is a **multi-valued attribute** listing the object classes applied to the entry. Each class contributes schema constraints.
- `cn`, `sn`, `uid`, `givenName`, and `mail` are data attributes. Each attribute also has its own schema definition.
- `ou=people,dc=example,dc=org` is the parent branch assumed to already exist. The `ou=people` entry has its own schema; it is not an `inetOrgPerson`.

An object class is not a Java class, nor is it a permission group. It is an **entry-type definition in the LDAP schema**, typically containing a name, OID, parent class, class kind, and lists of `MUST`/`MAY` attributes. The `objectClass` list is also very useful for filtering in searches, such as `(objectClass=inetOrgPerson)`.

## 2. Three Kinds of Object Classes

| Kind | Role | Example | How It Is Used |
| --- | --- | --- | --- |
| `ABSTRACT` | Serves as a base class for other classes to inherit from; does not directly define a concrete entry type | `top` | Typically appears in the inheritance chain |
| `STRUCTURAL` | Defines the primary nature of the entry in the directory tree | `person`, `organizationalPerson`, `inetOrgPerson`, `organizationalUnit` | A regular entry has a **chain** of structural classes, from the parent class down to the most specific child class |
| `AUXILIARY` | Adds characteristics, attributes, or rules to an entry that already has a structural class | `posixAccount` in the RFC 2307 schema | Add only if the server supports it and the schema/content rules allow it |

For example, a common inheritance chain for users is:

```text
top                         (ABSTRACT)
└── person                  (STRUCTURAL)
    └── organizationalPerson (STRUCTURAL)
        └── inetOrgPerson    (STRUCTURAL)
```

`inetOrgPerson` inherits from `organizationalPerson`, which inherits from `person`, and `person` inherits from `top`. Even though the sample LDIF lists four `objectClass` values, they all lie along **a single valid structural inheritance branch**. You cannot arbitrarily combine two unrelated structural classes—such as `inetOrgPerson` and `organizationalUnit`—to turn an entry into both a user and an organizational unit.

An auxiliary class like `posixAccount` can add POSIX account attributes to a user entry **when accepted by the server schema**. Do not add an object class merely to bypass attribute checks; every object class may introduce new requirements.

## 3. What Do `MUST`, `MAY`, and `SUP` Determine?

Consider a simplified schema definition of the `person` object class:

```text
( 2.5.6.6 NAME 'person'
  SUP top STRUCTURAL
  MUST ( sn $ cn )
  MAY ( userPassword $ telephoneNumber $ seeAlso $ description ) )
```

| Element | Meaning | Consequence When Creating/Updating an Entry |
| --- | --- | --- |
| `NAME 'person'` | Name usable when declaring `objectClass` | `objectClass: person` |
| `2.5.6.6` | OID uniquely identifying the class definition | Distinguishes schema definitions |
| `SUP top` | `person` inherits from `top` | Inherits rules from the parent class |
| `STRUCTURAL` | This is a structural class | Helps determine the entry's structural type |
| `MUST ( sn $ cn )` | Values for `sn` and `cn` are required | Missing either one may cause the operation to be rejected |
| `MAY ( ... )` | Allows the listed attributes to appear | They are not needed if the application does not use them |

In schema syntax, `$` separates attribute names; it does **not** represent an operator in Java or LDAP filters.

Key point: **`MAY` means allowed, not that every attribute outside `MUST` is allowed**. For instance, `mail` is not in `MUST` or `MAY` of `person` itself. An entry using only `person` is not automatically allowed to contain `mail`; storing `mail` typically requires a suitable object class such as `inetOrgPerson`.

### Inheritance Rules

For an entry, the server evaluates the specific object class together with its parent classes and allowed auxiliary classes:

- **Effective required attributes** are the union of `MUST` attributes declared across the applicable classes, including inherited classes.
- **Effective allowed attributes** consist of that required set plus the corresponding `MAY` attributes, potentially subject to additional DIT content rules or server-specific rules.
- Operational attributes managed by the server, such as `createTimestamp` or `structuralObjectClass`, follow separate rules; do not attempt to assign them like regular user data.

With `inetOrgPerson`, the `cn` and `sn` attributes **remain required**, even though this class does not necessarily re-list them in `MUST`: the requirement is inherited from `person`. `mail`, `givenName`, `displayName`, and `uid` are attributes commonly permitted but not inherently required for every `inetOrgPerson`.

| Object class | Typical Required Attributes | Typical Optional Attributes |
| --- | --- | --- |
| `person` | `cn`, `sn` | `telephoneNumber`, `description` |
| `organizationalPerson` | Inherited `cn`, `sn` | `title`, `ou`, and inherited attributes |
| `inetOrgPerson` | Inherited `cn`, `sn` | `uid`, `mail`, `givenName`, `displayName`, and inherited attributes |
| `organizationalUnit` | `ou` | `description`, `telephoneNumber` |
| `groupOfNames` | `cn`, `member` | `description` |

The rows in the table illustrate common classes according to standard schemas, not an exhaustive list of attributes. **The schema installed on the server is the authoritative source**: OpenLDAP, 389 Directory Server, Active Directory, and customized environments may have different classes or constraints.

### `MUST` Is Not the Only Constraint

An attribute type may also be governed by:

- **Syntax** (`SYNTAX`): valid data type/representation, such as strings, numbers, or DNs.
- **Value cardinality** (`SINGLE-VALUE`): whether the attribute may hold multiple values.
- **Matching rules** (`EQUALITY`, `SUBSTR`, `ORDERING`): how the server compares and searches attribute values.
- **Modifiability** (`NO-USER-MODIFICATION`) and access rules: whether applications are allowed to set or read the attribute.
- **Naming and DIT**: the attribute used in the RDN must be compatible with the entry; the entry's position in the tree may also be subject to server DIT constraints.

Therefore, `mail` being in `MAY` does not mean any arbitrary value of `mail` is valid, and `sn` being `MUST` does not mean every user has permission to read or modify it.

## 4. Reading a Valid LDIF and Three Common Error Cases

The following example declares a typical user. `inetOrgPerson` allows storing `uid` and `mail`; `person` in the inheritance chain requires `cn` and `sn`:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org
```

**Case 1 — Missing a `MUST` attribute:**

```ldif
dn: cn=An Nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
cn: An Nguyen
# Missing sn
```

The entry violates `person`'s `sn` requirement. Typically, the server returns **LDAP result code 65 — `objectClassViolation`** when adding or updating an entry breaks object class constraints.

**Case 2 — Attribute not permitted by the class:**

```ldif
dn: cn=An Nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org
```

If the server strictly enforces the class definitions here and has no extension rules allowing `mail`, the entry above is also invalid. A proper fix is to select the appropriate class (such as the `person` → `organizationalPerson` → `inetOrgPerson` chain) if the entry truly represents that type of object.

**Case 3 — Adding an auxiliary class while missing its attributes:**

Some schemas provide `posixAccount` to model a POSIX account, with required attributes such as `uid`, `cn`, `uidNumber`, `gidNumber`, and `homeDirectory`. Adding `objectClass: posixAccount` without supplying all of those attributes can cause the entry to be rejected, even if `cn` and `sn` are already present for `inetOrgPerson`. Using this class also depends on the loaded schema and the server's rules for applying auxiliary classes.

Note: Some servers feature automatic addition of parent object classes or default values. Do not rely on server-specific behavior when designing data that must be portable across directory servers.

## 5. Applying This with `LdapTemplate` in Spring LDAP

Spring LDAP provides `DirContextAdapter` to assemble entry attributes and `LdapTemplate` to execute LDAP operations. When creating an entry, the application must supply the right `objectClass` values as well as required attributes. The example below assumes `LdapTemplate` is configured with a `ContextSource` whose base DN is `dc=example,dc=org`, and that the `ou=people` branch already exists.

```java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonDirectoryService {
    private final LdapTemplate ldapTemplate;

    public PersonDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createPerson() {
        // Relative DN with respect to the ContextSource base DN.
        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "an.nguyen")
                .build();

        DirContextAdapter entry = new DirContextAdapter(relativeDn);
        entry.setAttributeValues("objectClass", new String[] {
                "top", "person", "organizationalPerson", "inetOrgPerson"
        });

        entry.setAttributeValue("uid", "an.nguyen");  // used in RDN
        entry.setAttributeValue("cn", "An Nguyen");   // MUST of person
        entry.setAttributeValue("sn", "Nguyen");      // MUST of person
        entry.setAttributeValue("mail", "an.nguyen@example.org"); // MAY

        ldapTemplate.bind(entry);
    }
}
```

`LdapNameBuilder` builds a DN with proper RDN value escaping, avoiding manual DN string concatenation. **Specify the base DN only once**: if `ContextSource` already has base `dc=example,dc=org`, the argument passed to `LdapTemplate` in this example must be the *relative* DN `uid=an.nguyen,ou=people`, without repeating `dc=example,dc=org`.

Checklist for application code:

1. `objectClass` matches the entry's purpose; the structural classes are linked by inheritance.
2. All `MUST` attributes of the class and its parent classes have values; all other attributes are permitted by the schema.
3. If the RDN uses `uid=an.nguyen`, the entry's `uid` attribute also has the matching value.
4. `ContextSource` points to the right server/base DN, uses an account authorized to create entries, and uses secure connections per system configuration.

To update an optional attribute, you can read the entry into `DirContextOperations`, update the value, and submit changes via `modifyAttributes`:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "an.nguyen")
        .build();

DirContextOperations entry = ldapTemplate.lookupContext(relativeDn);
entry.setAttributeValue("mail", "an.new@example.org");
ldapTemplate.modifyAttributes(entry);
```

This update snippet assumes it runs within the same service holding the `ldapTemplate` field from the previous example. If you remove the last value of `sn`, or set an attribute disallowed by the class, the update operation can also fail due to schema rules. **Java-side validation does not replace LDAP server validation**; when schemas vary by environment, server responses remain the final authority.

## 6. Inspecting the Schema on a Real Server

Do not guess `MUST`/`MAY` lists solely from class names. LDAP exposes a *subschema subentry* so clients can inspect object class and attribute type definitions. With the `ldapsearch` CLI tool, you can do this in two steps:

```bash
# 1. Find the DN containing the schema from Root DSE (if the server permits reading it).
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -b "" -s base "(objectClass=*)" subschemaSubentry

# 2. Replace cn=Subschema with the DN obtained in step 1.
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -b "cn=Subschema" -s base "(objectClass=subschema)" \
  objectClasses attributeTypes
```

In the `objectClasses` output, look up definitions such as `NAME 'inetOrgPerson'` or `NAME 'person'`, then follow `SUP` to collect all requirements. In `attributeTypes`, inspect `SYNTAX`, `SINGLE-VALUE`, and matching rules for the attributes you plan to use. The schema DN in the example may differ across servers. The server may require an authenticated bind or permission to read the schema; depending on the environment, use the provisioned authentication mechanism and validate TLS certificates properly.

To inspect a specific entry that the application already has permission to read:

```bash
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -b "uid=an.nguyen,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" objectClass cn sn uid mail
```

Not seeing an attribute in search results **is not sufficient to conclude the attribute does not exist**: ACLs may block read access, or the query may only request a subset of attributes. To diagnose write failures, cross-check the schema, the bind account's permissions, and the LDAP result code returned with the error.

## 7. Common Errors and How to Handle Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Adding `inetOrgPerson` fails with `objectClassViolation` (commonly code 65) | Missing `cn` or `sn` inherited from `person` | Collect all `MUST` attributes along the `SUP` chain; supply required values |
| Have `cn` and `sn`, yet adding `mail` still fails | Current class does not allow `mail` | Choose an object class fitting the entry's nature; inspect `MAY` on the server |
| Attaching two unrelated structural classes | Violates the entry's structural class rules | Pick one valid structural branch; add only permitted auxiliary classes |
| Adding `posixAccount` prevents entry creation | Missing `uidNumber`, `gidNumber`, `homeDirectory`, or other `MUST` attributes | Inspect the full schema of the auxiliary class and supply required values |
| Setting a schema-valid attribute is still rejected | Wrong syntax, cardinality exceeded, invalid DN, or insufficient permissions | Check `attributeTypes`, DN, access permissions, and the server error code |
| Using a valid absolute DN hits the wrong location | Base DN is already configured on `ContextSource` and appended again to the DN | Check how `LdapTemplate` resolves relative DNs against the configured base |

In Spring LDAP, LDAP/JNDI errors are translated into appropriate library exceptions. When handling errors, log safe context such as DN, operation, and LDAP result code to aid diagnosis; avoid logging passwords or sensitive attribute values.

## 8. Self-Check

**Question 1.** An `inetOrgPerson` entry has `cn` and `sn`, but no `mail`. Does it violate `MUST`?

**Answer:** Not simply because `mail` is missing. In common schemas, `mail` is a `MAY` attribute of `inetOrgPerson`; `cn` and `sn` are `MUST` attributes inherited from `person`. The entry must still satisfy other server rules, including the naming attribute in its RDN.

**Question 2.** Can an entry with only `objectClass: person` (and valid `cn`, `sn`) arbitrarily add `mail`?

**Answer:** No. An attribute absent from the class's effective `MUST` or `MAY` set will generally be rejected. You must use a schema/class that actually permits `mail`.

**Question 3.** Given a valid `inetOrgPerson` entry, if you want to add a custom attribute `employeeCode`, is calling `setAttributeValue("employeeCode", ...)` enough?

**Answer:** Not enough. The server must know the attribute type definition and have an object class or DIT content rule permitting that attribute. Java-side changes cannot automatically extend the LDAP schema.

**Question 4.** Why can adding an auxiliary class turn a previously valid entry into an invalid one?

**Answer:** An auxiliary class may introduce new `MUST` attributes or be restricted by schema rules. All requirements of the applied classes must be satisfied simultaneously.

## Takeaways

Start with the question of **what kind of object this entry truly is**, choose an appropriate structural class chain, and trace `SUP` to collect every `MUST` and `MAY` attribute. Before calling `LdapTemplate.bind(...)` or `modifyAttributes(...)`, verify that required attributes have values and other attributes are permitted by the schema. `MAY` is permission to use an attribute, not a license to bypass syntax, access permissions, or directory server rules.
