# Adding Required Attributes Before Binding

## Lesson Objectives

In **SPRING_LDAP**, creating an entry is not just picking a DN and calling `LdapTemplate.bind()`. The directory server also validates the **schema**: the entry must have the right `objectClass`, all **required** (`MUST`) attributes, permitted optional attributes (`MAY` or via auxiliary object classes), and a valid entry name within the DIT. Omitting `sn` when creating an `inetOrgPerson`, using `cn` as the RDN without providing `cn`, or creating an entry under a nonexistent OU will all cause Add to fail.

This lesson belongs to the **Binding and Creating Entries** chapter and focuses on **preparing complete data before sending the creation command**. Along the SPRING_LDAP learning path, you will combine DNs, schemas, `LdapTemplate`/`DirContextAdapter`, `ContextSource`, connection authentication, TLS, access permissions, error handling, and testing. These schema principles also apply when using `LdapClient` or LDAP ODM, even though API syntax varies by version.

After this lesson, you will be able to:

1. Distinguish **LDAP Bind for authentication** from **`bind` in the Spring LDAP API for adding an entry**.
2. Read the meaning of `objectClass`, `MUST`, `MAY`, and inherited attributes in a schema.
3. Prepare `cn`, `sn`, `uid`, and `objectClass` for an `inetOrgPerson` entry whose RDN is `uid`.
4. Build an entry using `BasicAttributes` or `DirContextAdapter` before calling `LdapTemplate.bind`.
5. Catch missing data early without confusing Java-side validation with server-side schema/ACL checks.
6. Handle common entry-addition errors: missing attributes, invalid object class, duplicate DN, missing parent entry, insufficient permissions, and insecure connections.
7. Design unit tests and integration tests to ensure the entry can be created, has accurate data, and does not affect other entries.

## 1. "Bind" in This Lesson Means Adding an Entry, Not Logging In

The word **bind** has two easily confused meanings:

| Context | Meaning | Example |
| --- | --- | --- |
| **LDAP Bind operation** of the protocol | Establishes the authentication state for an LDAP connection | Authenticating with DN and password, or SASL |
| **`LdapTemplate.bind(...)`** in Spring LDAP | Creates/binds a **new entry at a DN** with attributes | `ldapTemplate.bind(dn, null, attrs)` |

When calling `LdapTemplate.bind(dn, null, attrs)`, this is an entry-creation operation, corresponding to LDAP Add when using `LdapTemplate` against a directory. It **does not verify an end user's password**. Connection authentication is already configured on `ContextSource`, used for operations that the service account is permitted to perform.

Conversely, finding an entry via `search()` or successfully creating an entry via `bind()` does not prove that a user has logged in. If the application requires authentication, it must implement a dedicated authentication flow and never accept an empty password as a valid authentication result.

## 2. The Problem: Creating a Directory Account with a Valid DN

Suppose the test LDAP server has the following tree:

```text
dc=example,dc=org
├── ou=People
│   ├── uid=lan
│   └── uid=mai
└── ou=Groups
    └── cn=Developers
```

The application wants to add user `uid=nam` under `ou=People`. Target entry:

```ldif
dn: uid=nam,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: nam
cn: Nam Tran
sn: Tran
mail: nam@example.org
```

In this fixture, `ou=People,dc=example,dc=org` **already exists**, and the service account is allowed to add entries in that exact branch.

There are two distinct relationships between the DN and the attribute list:

1. **DN/RDN:** the DN `uid=nam,...` uses the `uid` attribute with value `nam` to identify the entry. The value used for naming must be consistent with the created entry.
2. **Schema:** choosing `inetOrgPerson` (inheriting from `organizationalPerson` and `person`) as the entry type mandates the required attributes of that class and its superclasses.

**`mail` is not a universal required attribute of `inetOrgPerson` under the standard schema**, though a business API may require `mail` at the application layer. Distinguish **schema MUST** from **business required**; they may overlap without being identical.

## 3. Reading the Schema Before Creating

An object class defines the **entry type**, required attributes, and permitted attributes. Common terms in LDAP schema definitions:

| Concept | Meaning | Consequence when creating an entry |
| --- | --- | --- |
| `objectClass` | Classes to which the entry belongs | Must declare the proper structural class and related classes |
| `MUST` | Required attribute of the object class | If missing, Add may be rejected with `objectClassViolation` |
| `MAY` | Permitted but optional attribute | Can be sent if needed by the feature and allowed by schema |
| `SUP` | Superclass of the object class | Inherited constraints remain in effect |
| `STRUCTURAL` | Primary entry type in the structural object class tree | Must choose a valid structural chain |
| `AUXILIARY` | Supplementary class adding capabilities/attributes | Only add if permitted by schema and server policy |
| Attribute type / syntax | Data type and matching rules | Not every arbitrary value is valid |

### 3.1. Inheritance of inetOrgPerson

The structural object class chain typically used to represent a person:

```mermaid
flowchart TD
    A["top (ABSTRACT)"] --> B["person (STRUCTURAL)"]
    B --> C["organizationalPerson (STRUCTURAL)"]
    C --> D["inetOrgPerson (STRUCTURAL)"]
    B --> E["MUST: cn, sn"]
    D --> F["MAY: uid, mail, ..."]
```

Under common schemas:

- `person` has required fields **`cn`** (*common name*) and **`sn`** (*surname*).
- `organizationalPerson` extends `person`, adding attributes suited for organizational profiles.
- `inetOrgPerson` extends that class further; **`uid`** and **`mail`** are common attributes permitted in corresponding schema configurations.
- `objectClass` itself is a required attribute of the LDAP model, and the inheritance class chain is typically declared explicitly for clarity/compatibility.

In this example using RDN `uid=nam`, even though the schema permits `uid` as optional, **the entry's naming design forces you to supply a `uid` value matching the RDN**. Do not equate "MAY in schema" with "omittable when used as the RDN".

**Do not assume every directory server has the same schema.** OpenLDAP, Active Directory, ApacheDS, or enterprise configurations may define different classes, extra required attributes, naming rules, and ACLs. When running against a real server, inspect the **target server's** schema.

### 3.2. Schema Attributes Are Not Form Validation

Example:

| Field | Under common `inetOrgPerson` schema | Under employee-creation API contract (example) |
| --- | --- | --- |
| `objectClass` | Required | Server and repository must set properly |
| `cn` | Required via `person` | Required |
| `sn` | Required via `person` | Required |
| `uid` | Permitted (MAY), but needed for `uid=...` RDN | Required and must be unique within business scope |
| `mail` | Typically permitted, not necessarily MUST | May be required by policy |
| `telephoneNumber` | May be permitted, usually optional | Optional |
| `userPassword` | May relate to authentication, policy-dependent | **Do not include automatically** when only creating a profile |

An application may require `mail` for sending notifications even if the LDAP schema does not. Conversely, even if a UI does not ask for `sn`, the repository must have a strategy to supply a valid value before Add; **do not fill in dummy strings** to pass the schema if that value is business-invalid.

## 4. Validating Input Before Building the Entry

For creating an `inetOrgPerson`, you can define a clear input DTO:

```java
record NewPerson(
        String uid,
        String fullName,
        String surname,
        String email
) {}
```

An application-level validation class:

```java
final class PersonInputRules {
    private PersonInputRules() {}

    static void validate(NewPerson person) {
        if (person == null) {
            throw new IllegalArgumentException("person is required");
        }
        requireText(person.uid(), "uid");
        requireText(person.fullName(), "cn");
        requireText(person.surname(), "sn");

        // Email is required per the example contract, not a MUST in
        // every inetOrgPerson schema.
        requireText(person.email(), "mail");

        if (person.uid().length() > 64
                || person.fullName().length() > 256
                || person.surname().length() > 128) {
            throw new IllegalArgumentException("field too long");
        }
    }

    private static void requireText(String input, String field) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
    }
}
```

This is **illustrative validation**, not a complete schema validator. The 64/256/128-character limits are chosen by the application, **not values mandated by RFCs**. When validating email, Unicode, names/UIDs with special characters, or byte lengths, rely on actual business rules and schemas.

Important:

- **Do not manually escape `uid` before passing it into `LdapNameBuilder`.** The builder accepts the raw value and handles DN/RDN syntax.
- **Do not derive an LDAP name automatically from the email value** if business logic chose UID as the RDN.
- **Do not treat client-side validation as sufficient.** The LDAP server enforces the schema, ACLs, and final validity.
- **Do not add a password to a profile-creation form just because the object class can support it.** Accounts and authentication mechanisms must be designed separately.

## 5. Building the DN First, Without Manual String Concatenation

In the example, `ContextSource` sets base DN `dc=example,dc=org`. When calling `LdapTemplate.bind` with a `Name`, the DN is interpreted **relative** to that base.

Using `LdapNameBuilder`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

final class PersonNames {
    private PersonNames() {}

    static Name relativePersonDn(String rawUid) {
        if (rawUid == null || rawUid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }
        return LdapNameBuilder.newInstance()
                .add("ou", "People")
                .add("uid", rawUid)
                .build();
    }
}
```

Input `nam` produces relative DN `uid=nam,ou=People`. The directory server resolves the effective DN `uid=nam,ou=People,dc=example,dc=org`.

If a user has literal UID `nam,dev`, string concatenation:

```java
// AVOID: the comma in the UID may be interpreted as an RDN separator.
String dn = "uid=" + rawUid + ",ou=People";
```

Whereas `LdapNameBuilder.add("uid", rawUid)` handles RDN encoding in a DN context. This differs from **LDAP filter escaping** (RFC 4515) used when searching; do not use `EqualsFilter` to build DNs, nor pass pre-escaped values into the DN builder.

### 5.1. Syncing the RDN with Sent Attributes

If the DN is `uid=nam,ou=People`, the attribute list must include `uid` matching `nam`. If switching the RDN to `cn=Nam Tran`, you must understand the naming rules and the entry's `cn` value.

**Do not pick an RDN arbitrarily just because a field happens to be present.** A DN is an identifier in the DIT, whereas attributes like `mail` may change over time. RDN design must account for stability, uniqueness within the branch, and the impact of renaming (`rename`) on groups or references that store DNs.

### 5.2. The Parent DN Must Exist Before Add

LDAP Add creates **one entry**; it does not auto-create an entire chain of parent OUs. If `ou=People,dc=example,dc=org` does not exist yet, creating `uid=nam,ou=People,...` may return `noSuchObject` even if all attributes are valid.

Parent entries must be prepared or provisioned via a separate administrative workflow, with appropriate permissions and the parent entry's own schema. Do not automatically create new OUs from every request without business authorization.

## 6. Approach 1: Creating an Entry with BasicAttributes and LdapTemplate.bind

This approach is explicit and closely matches the structure of an LDAP Add operation. `BasicAttributes` holds the attributes; `BasicAttribute` allows a single attribute to have multiple values such as `objectClass`.

### 6.1. Method to Build Attributes

```java
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

final class PersonEntryAttributes {
    private PersonEntryAttributes() {}

    static Attributes forCreate(NewPerson person) {
        PersonInputRules.validate(person);

        // true: case-insensitive attribute names.
        BasicAttributes attrs = new BasicAttributes(true);

        BasicAttribute objectClasses = new BasicAttribute("objectClass");
        objectClasses.add("top");
        objectClasses.add("person");
        objectClasses.add("organizationalPerson");
        objectClasses.add("inetOrgPerson");
        attrs.put(objectClasses);

        // cn and sn: MUST via the person class.
        attrs.put("cn", person.fullName());
        attrs.put("sn", person.surname());

        // uid: used as the RDN of the new entry.
        attrs.put("uid", person.uid());

        // mail: optional per common schemas, required per the example API.
        attrs.put("mail", person.email());

        return attrs;
    }
}
```

**Why use `BasicAttributes(true)`?** LDAP attribute type names are case-insensitive—for example, `cn` and `CN` refer to the same name in the schema. This option lets the Java-side container match attribute names case-insensitively. It **does not** perform schema validation on behalf of the server.

**Why is `objectClass` multi-valued?** An entry can declare multiple object classes along its inheritance chain. Because it is a multi-valued attribute, do not set it multiple times using `attrs.put("objectClass", "...")`: subsequent `put` calls will **replace** the previous object class in the `Attributes` object.

**Do not manually insert server-managed attributes** such as `createTimestamp`, `modifyTimestamp`, or `creatorsName` into an Add request. These operational attributes follow special rules and are typically generated by the directory server.

### 6.2. Sending Add with LdapTemplate

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.LdapTemplate;

final class PersonCreateRepository {
    private final LdapTemplate writerLdapTemplate;

    PersonCreateRepository(LdapTemplate writerLdapTemplate) {
        this.writerLdapTemplate = writerLdapTemplate;
    }

    Name create(NewPerson person) {
        PersonInputRules.validate(person);

        Name relativeDn = PersonNames.relativePersonDn(person.uid());
        Attributes attributes = PersonEntryAttributes.forCreate(person);

        // This is an entry Add, NOT an LDAP authentication Bind.
        writerLdapTemplate.bind(relativeDn, null, attributes);
        return relativeDn;
    }
}
```

Calling `bind(relativeDn, null, attributes)` forwards the entry creation request to the server. With `DirContext`/JNDI underneath, the operation is implemented via subcontext creation; Spring LDAP provides a consistent API and manages context lifecycle.

When the method returns normally, the Add operation received a successful response per the LDAP provider. Applications should still verify the expected state in integration tests (especially when reading from another replica with replication lag).

**Do not replace `bind` with `rebind` to handle duplicate errors.** `rebind` has replacement semantics and can cause data loss or violate the "create only if not exists" contract.

## 7. Approach 2: Creating an Entry with DirContextAdapter

`DirContextAdapter` is Spring LDAP's utility class for working with attributes. When **creating a new entry**, you can construct an adapter with a DN, set all attributes, and call `LdapTemplate.bind(ctx)`.

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

final class PersonCreateWithAdapter {
    private final LdapTemplate writerLdapTemplate;

    PersonCreateWithAdapter(LdapTemplate writerLdapTemplate) {
        this.writerLdapTemplate = writerLdapTemplate;
    }

    void create(NewPerson person) {
        PersonInputRules.validate(person);
        Name relativeDn = PersonNames.relativePersonDn(person.uid());

        DirContextOperations ctx = new DirContextAdapter(relativeDn);
        ctx.setAttributeValues("objectClass", new String[] {
                "top",
                "person",
                "organizationalPerson",
                "inetOrgPerson"
        });
        ctx.setAttributeValue("uid", person.uid());
        ctx.setAttributeValue("cn", person.fullName());
        ctx.setAttributeValue("sn", person.surname());
        ctx.setAttributeValue("mail", person.email());

        writerLdapTemplate.bind(ctx);
    }
}
```

Here, `new DirContextAdapter(relativeDn)` represents **an entry being newly constructed**; it does not need a snapshot from the server. The setters build the attribute contents; `writerLdapTemplate.bind(ctx)` is what sends the Add.

For an **existing entry** that needs updating, the path is different:

```java
// For updating, not creating:
DirContextOperations existing = writerLdapTemplate.lookupContext(relativeDn);
existing.setAttributeValue("mail", "new@example.org");
writerLdapTemplate.modifyAttributes(existing);
```

Do not call `bind(ctx)` on an adapter just retrieved via `lookupContext` when business logic only wants an update. **Create** and **update** have different contracts, especially regarding already-existing entries, schemas, and concurrency handling.

### 7.1. Choosing BasicAttributes or DirContextAdapter?

| Criterion | `BasicAttributes` | `DirContextAdapter` |
| --- | --- | --- |
| Coding style | Explicitly constructs JNDI `Attributes`/`Attribute` | Uses Spring LDAP's convenient getters/setters |
| Building multi-valued objectClass | `BasicAttribute("objectClass")` then `add(...)` | `setAttributeValues(..., String[])` |
| How entry is added | `bind(dn, null, attrs)` | `bind(ctx)` |
| Reading DN | Passed separately | Adapter holds the DN |
| Reuse in updates | Must build modifications manually | Supports dirty tracking when adapter is in update mode |
| Best suited for | Expressing an Add request explicitly | Consistent use of the `DirContextOperations` API |

**Both must supply all required attributes.** Choosing one API over the other will not generate `sn` from `cn`, nor will it fix an invalid object class. For sensitive data, convenient setters do not replace validation and ACLs.

## 8. Distinguishing objectClass, Attributes, and Processing Order

An LDAP entry has one or more `objectClass` values per the schema. To create an `inetOrgPerson`, the sample code declares the full inheritance chain:

```text
objectClass = {top, person, organizationalPerson, inetOrgPerson}
```

Then `cn`, `sn`, `uid`, and `mail` are added to **the same `Attributes` set before calling `bind`**. You do not need four separate requests to the server, nor should you create an entry missing `sn` hoping to patch it later with Modify.

```mermaid
flowchart TD
    A["Receive NewPerson"] --> B["Application validation"]
    B --> C["LdapNameBuilder: RDN / DN"]
    C --> D["Create Attributes or DirContextAdapter"]
    D --> E["Assign objectClass + inherited MUSTs"]
    E --> F["Assign RDN attribute + business fields"]
    F --> G["LdapTemplate.bind"]
    G --> H{"Does LDAP server accept Add?"}
    H -->|Yes| I["Entry created"]
    H -->|No| J["Handle error: schema / ACL / duplicate / parent"]
```

Developers can write `attrs.put(...)` calls in different orders; what matters is that the **final attribute set is valid before sending Add**. Multi-valued LDAP attributes normally have no business-meaningful order; therefore, do not depend on the ordering of `objectClass` lines in responses.

### 8.1. Why Not "Add Incomplete, Then Modify Later"?

The server evaluates the schema **immediately upon receiving Add**. If `sn` is missing, the server rejects the entry, so there is no entry left to Modify afterward. Even on servers that permit certain staged creation steps under special policies, creating profiles missing required fields makes recovery and auditing much harder.

The **proper workflow** is to prepare a complete and consistent Add request. If business data is incomplete, reject it at the application layer with a meaningful input error rather than trying to send an invalid entry.

## 9. Not Every objectClass Has the Same Required Attributes

The examples above apply specifically to `inetOrgPerson`. If you want to create an OU, a group, or another entry type, you must change **both the object class and the required attribute set**, rather than copying the code and only changing the DN.

| Entry type | Common object class | Typical required attributes | Example DN |
| --- | --- | --- | --- |
| User | `inetOrgPerson` | `cn`, `sn` (via `person`) | `uid=nam,ou=People,...` |
| Organizational unit | `organizationalUnit` | `ou` | `ou=People,dc=example,dc=org` |
| Group of names | `groupOfNames` | `cn`, **`member`** | `cn=Developers,ou=Groups,...` |
| Group of unique names | `groupOfUniqueNames` | `cn`, **`uniqueMember`** | `cn=TeamA,ou=Groups,...` |

These are common standard-schema classes; a directory server may provide additional entry types, such as groups that do not require members or product-specific classes. **Inspect the actual schema before selecting an object class.**

### 9.1. Example groupOfNames: Missing member Is Also Invalid

Suppose the application wants to create the group `cn=Developers`. To satisfy `groupOfNames`, both `cn` and **at least one `member`** are required under the standard schema:

```ldif
dn: cn=Developers,ou=Groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: Developers
member: uid=lan,ou=People,dc=example,dc=org
```

If you only send:

```ldif
dn: cn=Developers,ou=Groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: Developers
```

a server enforcing the standard `groupOfNames` schema will reject it because **`member` is missing**. Do not "work around" this by adding a fake member to create an empty group if that data is inaccurate. If the contract calls for empty groups, choose a supported and admin-approved schema/group type.

### 9.2. Creating a Group with BasicAttributes

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.springframework.ldap.support.LdapNameBuilder;

Name groupDn = LdapNameBuilder.newInstance()
        .add("ou", "Groups")
        .add("cn", "Developers")
        .build();

Name memberDn = LdapNameBuilder.newInstance(
        "dc=example,dc=org")
        .add("ou", "People")
        .add("uid", "lan")
        .build();

BasicAttributes attributes = new BasicAttributes(true);
BasicAttribute classes = new BasicAttribute("objectClass");
classes.add("top");
classes.add("groupOfNames");
attributes.put(classes);
attributes.put("cn", "Developers");

// member holds the full DN value of the member entry.
attributes.put("member", memberDn.toString());

writerLdapTemplate.bind(groupDn, null, attributes);
```

This example assumes `writerLdapTemplate` exists and both `Groups` and `People` branches already exist in the test directory. The DN used as the **group entry name** is relative to `ContextSource`'s base, whereas the `member` value is a **full** DN. Do not confuse these two DN types.

Once the group is created, **adding a member** uses `modifyAttributes`/`addAttributeValue`, not calling `bind` again with the existing group DN.

## 10. The Server Can Validate More Than Just MUST/MAY

An entry with `cn`, `sn`, and `uid` may still be rejected. Key checks include:

1. **Parent branch:** the parent DN must exist and allow adding child entries per policy.
2. **DN uniqueness:** two independent entries cannot coexist at the same DN; an LDAP Add to an existing DN must be handled as a conflict.
3. **Schema and attribute types:** attributes must exist in the schema, match syntax, and obey multiplicity limits (single-valued/multi-valued).
4. **Structural object class:** do not arbitrarily declare two incompatible structural class chains on the same entry.
5. **RDN:** the identifying attribute type and value must comply with naming rules.
6. **ACLs:** the connected identity must be permitted to add that entry type at that location.
7. **Server controls/policies:** operational rules, size limits, constraints, overlays, or plugins may enforce extra checks.

### 10.1. Valid Attribute Name but Invalid Value Syntax

A field permitted by an object class does not mean **any String value** is valid. For example, a DN-typed attribute requires a valid DN string; a numeric attribute will not accept alphabetic strings.

Because JNDI `Attributes` is a fairly generic container, Java code can construct a dataset that compiles cleanly yet is rejected by the LDAP server for schema violations. For API inputs, validate upfront for clearer feedback, **but never ignore server errors**.

### 10.2. Must You Send All Superclasses in objectClass?

Some directories can infer or accept a shortened list of object classes. However, the examples in this lesson **explicitly declare the full chain `top → person → organizationalPerson → inetOrgPerson`** to make inheritance transparent and aid clarity when testing against common servers.

Declaring the superclass chain **does not automatically supply MUST attributes** like `cn` or `sn`. Even if a server accepts `objectClass: inetOrgPerson` alone, the request must still satisfy the inherited schema.

## 11. Common Errors When Calling bind

| Situation | Common LDAP result | How to handle |
| --- | --- | --- |
| Missing `sn` or `cn` | `objectClassViolation` (65) | Supply MUST attributes before Add; do not create dummy entries |
| Sending attribute disallowed by schema | `objectClassViolation` or corresponding schema error | Check object class, auxiliary classes, and attributes |
| Invalid attribute value syntax | `invalidAttributeSyntax` (21), `constraintViolation` (19), or other error | Verify attribute type and syntax |
| DN already exists | `entryAlreadyExists` (68) | Report conflict; do not overwrite |
| Parent DN does not exist | `noSuchObject` (32) | Provision parent via separate workflow or reject |
| Insufficient Add permission | `insufficientAccessRights` (50) | Fix ACL/identity per policy; do not escalate privileges |
| Invalid RDN/naming | `namingViolation` (64) or related error | Build DN properly and verify against server rules |
| No protected transport / bad certificate | Client connection/TLS error | Fix TLS; never downgrade to an insecure connection |
| Timeout after sending Add | **Uncertain** state | Read/reconcile before retrying |

These result codes describe standard LDAP behavior; exception names in Spring LDAP or JNDI may vary by version and provider. **Do not catch all exceptions and return `false` or `List.of()`**, as doing so hides the distinction between data conflicts, schema errors, permission errors, and infrastructure outages.

### 11.1. Feedback to End Users

In an application exposing a REST API, the contract might define:

| Error category | Illustrative business response |
| --- | --- |
| Missing `sn`/`cn` due to invalid request | Validation error, naming the exact fields to fix |
| Target DN already exists | Entry creation conflict |
| Parent does not exist for allowed creation targets | Organizational config error or invalid branch |
| Not permitted to create | Authorization error |
| LDAP server unavailable | Dependency/infrastructure error; do not disguise as missing attributes |

Do not expose raw stack traces, administrative DNs, or credentials in responses. Meanwhile, internal logs should record a **safe error category**, the operation, request/correlation ID, and timestamp for investigation.

## 12. Binding Safely: ContextSource, TLS, and Least Privilege

Typically, an application needs a dedicated service account for entry-creation operations. `ContextSource` configures the URL, base DN, and authentication credentials of **the connection used to send Add**.

Illustrative Spring Boot configuration (version-dependent):

```properties
spring.ldap.urls=ldaps://ldap.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=cn=svc-entry-writer,ou=Services,dc=example,dc=org
spring.ldap.password=${LDAP_BIND_PASSWORD}
```

In production:

- `LDAP_BIND_PASSWORD` is sourced from a protected secret manager or environment variable; **never hardcode** it in Java, CI logs, or real documentation.
- Use LDAPS or StartTLS **with certificate/hostname verification** and the right truststore. Never send simple-bind credentials over an unprotected channel.
- Account `svc-entry-writer` should only be allowed to add entries in the **exact branch** and of the **exact entry types** required. Do not use a directory-wide administrator account just for creating users.
- Application-level authorization must decide which callers may create which accounts. Having LDAP Add permission **does not automatically ensure** the HTTP caller is authorized.
- Do not let users pass arbitrary base DNs, object classes, or attribute names if the API only supports creating `inetOrgPerson`. Keep them in an **allowlist/trusted configuration**.
- Set connect/read timeouts and monitor Add failure counts; with pooling, make sure contexts with different bind identities are not mistakenly reused.

### 12.1. Do Not Use Anonymous Bind to Create Entries

An anonymous LDAP Bind represents an unauthenticated access state. It is inappropriate for user-account creation workflows in normal systems. Entry-addition commands require a dedicated identity with appropriate privileges, and the LDAP server should reject anonymous client additions.

In particular, if `ContextSource` has a service DN configured with an empty password, **do not silently fall back to anonymous**. Some directories accept an *unauthenticated simple bind* with a non-empty DN and empty password, misleading the application about its authentication state. Validate credentials before initializing connections.

### 12.2. Do Not Inject Input into DNs or Filters

When creating an entry, the DN must be built context-safely with `LdapNameBuilder`. When **checking/querying an entry before or after Add**, use `LdapQueryBuilder` or a filter builder; never concatenate `uid` into an LDAP filter string.

```java
// Safe filter search example; NOT an entry creation step.
var request = org.springframework.ldap.query.LdapQueryBuilder.query()
        .base("ou=People")
        .where("uid").is(person.uid());
```

Even if a pre-check finds no entry, another client can still add the same DN immediately afterward. **Pre-existence checks only help UX**; they do not replace handling duplicate-DN errors returned by the server.

## 13. Concurrency, Retries, and Idempotency of Add

A **"create entry if not exists"** contract sounds simple, yet it can run into two distinct issues:

### 13.1. Two Concurrent Requests Creating the Same DN

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant LDAP as LDAP server
    A->>LDAP: Search uid=nam -> not found
    B->>LDAP: Search uid=nam -> not found
    A->>LDAP: Add uid=nam
    LDAP-->>A: Success
    B->>LDAP: Add uid=nam
    LDAP-->>B: entryAlreadyExists
```

No standalone `exists()` check before `bind()` can completely eliminate this race. The LDAP server enforces **DN uniqueness** at the moment of Add. The application must handle duplicates as conflicts, even if the preceding check showed no entry existed.

Important: a unique DN **does not mean `uid` values are unique across all OUs**. Two entries can hold the same `uid` in two different branches if the server and schema allow it. If organization-wide uniqueness is required, enforce an appropriate policy/index/constraint in the directory or application layer rather than relying on a single DN.

### 13.2. Timeout After Sending Add

```text
Application sends LDAP Add(uid=nam)
    |
    v
Server may have created the entry
    |
    x  Connection drops before client receives response
    |
    v
Client does not know whether Add succeeded
```

In this case, **do not blindly auto-retry** or treat every `entryAlreadyExists` error as success. An entry found on retry may have been created by the first request, or it could belong to a different request with different attributes.

A proper handling workflow could be:

1. Once connectivity recovers, read the entry at the target DN using an appropriately privileged identity.
2. Compare actual data against the **identity and content** expected by the Add request; keep in mind read replicas may lag.
3. If it differs from the contract, report a conflict or escalate to reconciliation; never overwrite an existing entry.
4. Retry only if there is a safe basis to do so, bounded by retry/time limits and error observability.

In systems with multiple writers, API **idempotency** for entry creation can be managed with a request idempotency key in a separate service layer, provided key storage/lookup and durability are carefully designed. `LdapTemplate.bind()` **does not provide** HTTP-level request idempotency automatically.

### 13.3. Do Not Assume Adding Multiple Entries Is a Transaction

For example, "create a user and add them to a group" normally involves **Adding a person entry** and **Modifying a group entry**. LDAP does not inherently guarantee both operations succeed or fail together across all servers. If the group Modify fails after the person Add succeeded, you need a strategy for handling the partial success: controlled compensation, a reconciliation queue, or an error-reporting workflow.

Do not implement rollback via unconditional `unbind()`: the newly created entry may already have been referenced or modified by another actor before rollback executes.

## 14. Unit Testing: Verifying the Attribute Set Before Binding

Unit tests do not need an LDAP server to prove the builder always prepares all expected attributes. The following example uses JUnit 5; place `NewPerson`, `PersonInputRules`, and `PersonEntryAttributes` in the same package as the test.

```java
import static org.junit.jupiter.api.Assertions.*;

import javax.naming.directory.Attributes;
import org.junit.jupiter.api.Test;

class PersonEntryAttributesTest {

    @Test
    void createContainsObjectClassAndRequiredAttributes()
            throws Exception {
        NewPerson person = new NewPerson(
                "nam", "Nam Tran", "Tran", "nam@example.org");

        Attributes attrs = PersonEntryAttributes.forCreate(person);

        assertTrue(attrs.get("objectClass").contains("top"));
        assertTrue(attrs.get("objectClass").contains("person"));
        assertTrue(attrs.get("objectClass")
                .contains("organizationalPerson"));
        assertTrue(attrs.get("objectClass")
                .contains("inetOrgPerson"));

        assertEquals("nam", attrs.get("uid").get());
        assertEquals("Nam Tran", attrs.get("cn").get());
        assertEquals("Tran", attrs.get("sn").get());
        assertEquals("nam@example.org", attrs.get("mail").get());
    }

    @Test
    void missingSurnameIsRejectedBeforeDirectoryAccess() {
        NewPerson missing = new NewPerson(
                "nam", "Nam Tran", "", "nam@example.org");

        assertThrows(IllegalArgumentException.class,
                () -> PersonEntryAttributes.forCreate(missing));
    }

    @Test
    void missingCommonNameIsRejectedBeforeDirectoryAccess() {
        NewPerson missing = new NewPerson(
                "nam", " ", "Tran", "nam@example.org");

        assertThrows(IllegalArgumentException.class,
                () -> PersonEntryAttributes.forCreate(missing));
    }
}
```

This unit test proves:

- The builder produces a multi-valued `objectClass` rather than accidentally keeping only the last value.
- `cn`, `sn`, and `uid` are present before calling Add.
- Inputs missing fields per the **example contract** are rejected early.

It **does not prove** that the target directory includes `inetOrgPerson` in its schema, that the parent DN exists, that ACLs allow Add, or that the Java code sends the command cleanly. That falls under integration testing.

### 14.1. Unit Testing DN Construction with Special Characters

```java
import static org.junit.jupiter.api.Assertions.*;
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;

class PersonNamesTest {
    @Test
    void commaIsPartOfRdnValueNotAnExtraRdn() throws Exception {
        Name built = PersonNames.relativePersonDn("nam,dev");
        LdapName parsed = new LdapName(built.toString());

        assertEquals(2, parsed.size()); // uid=..., ou=People
        assertEquals("nam,dev", parsed.getRdn(1).getValue());
    }
}
```

`javax.naming.ldap.LdapName` displays a DN left-to-right as a string, but **the RDN index in `getRdn(index)` counts from root to leaf**. For the two RDNs `uid=nam\,dev,ou=People`, `getRdn(1)` is the `uid` RDN and returns `nam,dev`.

When testing DNs containing commas, avoid comparing raw strings with hardcoded rules, because libraries may pick equivalent escape representations. Comparing parsed DN structure and RDN values is more reliable.

### 14.2. Do Not Use Unit Tests to Claim the Server Will Definitely Accept

Even if all tests above PASS, the server can still reject the Add. Especially with LDAP spanning multiple products, custom schemas, and ACLs, integration testing is mandatory.

## 15. Integration Testing: Verifying Schema Errors and Server State

Prepare a **test** directory, a read-privileged account, and an account permitted to Add only in the test branch. These examples require no changes to any production data.

### 15.1. Test Matrix

| Case ID | Scenario | Expectation |
| --- | --- | --- |
| **ADD-01** | `inetOrgPerson` with `cn`, `sn`, `uid`, `objectClass` | Add succeeds per fixture schema/ACL |
| **ADD-02** | Omit `sn` from directly sent Add request | Server rejects per schema |
| **ADD-03** | Omit `cn` from directly sent Add request | Server rejects per schema |
| **ADD-04** | Omit `objectClass` | Server rejects or returns valid schema/data error per implementation |
| **ADD-05** | Use `uid` in RDN without supplying matching value | Server rejects misnamed entry |
| **ADD-06** | Send `mail` absent from schema/disallowed for chosen classes | Server returns schema error |
| **ADD-07** | Add same DN twice | First succeeds, second conflicts |
| **ADD-08** | Add under nonexistent parent OU | Server rejects per DIT rules |
| **ADD-09** | Add with read-only account | Server rejects due to ACL |
| **ADD-10** | Add with account authorized only on another branch | Creation outside authorized branch disallowed |
| **ADD-11** | RDN containing comma in UID value | DN builder creates well-structured name; Add depends on schema/policy |
| **ADD-12** | Add `groupOfNames` group missing `member` | Server rejects per standard schema |
| **ADD-13** | Add group with `cn` and `member` | Succeeds if schema/ACL/branch are valid |
| **ADD-14** | Add user with disallowed attribute | Server rejects, does not silently add |
| **ADD-15** | Connect with untrusted TLS certificate | Does not send Add; does not downgrade connection |
| **ADD-16** | Disconnect after sending Add | No blind retry; perform state reconciliation |
| **ADD-17** | Two clients create same DN concurrently | Only one Add can create the entry at that DN |
| **ADD-18** | Read back entry after Add | Verify DN and attributes actually stored by server |

Cases that intentionally send Add requests **missing `sn`/`cn`** should run only inside an integration test using a raw request tool against a **test directory**; never remove validation from production application flows just to test schema responses.

### 15.2. Verifying with ldapsearch

After the application creates the entry successfully, use a read-privileged account to cross-check:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "uid=nam,ou=People,dc=example,dc=org" \
  -s base "(objectClass=*)" \
  objectClass uid cn sn mail
```

`-W` reads the password via prompt rather than recording it in shell history. The result should include at least `cn`, `sn`, `uid`, and the effective `objectClass` values, within the account's ACL limits.

**Do not verify simply by searching for the UID across the whole directory.** A broad search might find a different entry with the same `uid` in another OU and give the false impression that Add worked. Reading by the **exact DN** of the newly added entry provides reliable verification.

### 15.3. Verifying the Add Step Did Not Break Other Entries

A good integration test should snapshot fixture entry states before the operation, perform the Add for a new DN, and verify:

1. The new entry was created at the exact DN.
2. Required attributes and business attributes hold expected values.
3. The parent entry still exists; no unintended new OUs were created.
4. Existing entries were neither replaced nor deleted.
5. Test entries can be cleaned up through a separate controlled step after the test.

If the test needs cleanup, use an account restricted to the test branch; never issue `unbind` against a DN concatenated arbitrarily from input or matched only by display name.

## 16. Common Design Mistakes

| Practice | Why it is wrong | Right approach |
| --- | --- | --- |
| Sending only `uid` and `objectClass=inetOrgPerson` | Missing `cn`, `sn` inherited from `person` | Prepare all MUSTs before Add |
| Setting `objectClass` via multiple `attrs.put("objectClass", value)` calls | Overwrites prior values, losing the class list | Use one multi-valued `BasicAttribute` or `setAttributeValues` |
| Treating `mail` as required for every `inetOrgPerson` | Confuses form requirements with schema MUSTs | Separate business-required from schema-required |
| Thinking `uid` does not need sending because it is MAY | Forgets the RDN is built using `uid` | Send the RDN attribute consistently with the name |
| Calling Add first and Modify later to add `sn` | Add will fail immediately due to schema | Construct a complete Add request |
| Copying person-creation code to create `groupOfNames` | Groups need `member`, not `sn` | Choose the schema tailored to the entry type |
| Concatenating `"uid=" + userInput` into a DN | Values with delimiters break naming | Use `LdapNameBuilder` |
| Passing an absolute DN to an API expecting relative DNs | May duplicate the base context suffix | Standardize base/DN conventions |
| Auto-creating every missing parent OU | May build DIT structure outside authorized scope | Provision OUs via a dedicated admin workflow |
| Calling `rebind` on `entryAlreadyExists` | May overwrite someone else's data | Report conflict, do not overwrite |
| Treating a search result as authentication | Search does not prove the user knows a password | Separate authentication from entry creation/lookup |
| Testing only with an admin account | Fails to validate least-privilege permissions | Test with role-appropriate identities |
| Failing to distinguish schema errors from network errors | Hard to fix inputs and operate reliably | Map exceptions by root cause |
| Unconditionally retrying Add after a timeout | Uncertain whether server already created entry | Reconcile DN state before retrying |

## 17. Capstone Exercise: Registering a Valid Employee Entry

**Scenario:** An HR application has LDAP base `dc=example,dc=org`, branch `ou=People`, and an administrative API to create new employees. Created users use object class `inetOrgPerson`. Requirement: ensure required attributes are prepared **before calling bind**, without overwriting existing entries or granting excessive permissions.

### Tasks

1. Use `NewPerson(uid, fullName, surname, email)` as input data. Classify which fields are schema MUSTs and which are business-required.
2. Write `PersonInputRules.validate()` rejecting blank `uid`, `cn`, or `sn`, applying documented length limits.
3. Use `LdapNameBuilder` to construct relative DN `uid=...,ou=People`, without string concatenation of input.
4. Build `Attributes` containing the proper `objectClass` chain and attributes `uid`, `cn`, `sn`, `mail`.
5. Perform the Add using `LdapTemplate.bind(dn, null, attributes)` against a test directory.
6. Repeat using `DirContextAdapter` and `bind(ctx)`. Compare entry contents created by both methods using two distinct test DNs.
7. Write unit tests verifying full `objectClass`, `uid`, `cn`, `sn`, and validation errors; test a UID containing a comma.
8. Intentionally send an Add request missing `sn` **only in a test environment**, observe server rejection, and verify no incomplete entry was created.
9. Test duplicate-DN Add, Add under a nonexistent parent OU, Add with a read-only account, and Add with an untrusted TLS certificate.
10. Extend the exercise: create a `groupOfNames` group with `cn` and `member`; explain why a group without members does not satisfy standard schema.
11. Read back the entry by exact DN using `ldapsearch` or `LdapTemplate.lookup`, checking all required attributes.
12. Design handling for when Add might have succeeded yet the client received no response; never overwrite blindly on conflict.

### Acceptance Criteria

| Criterion | Evidence to submit |
| --- | --- |
| **Schema** | Proper object class chain, all inherited MUST attributes present |
| **DN** | Valid RDN, aligned with base context and consistent with `uid` |
| **Create API** | Uses `bind` to add entry, not confused with authentication/rebind |
| **Data** | Read-back entry includes `cn`, `sn`, `uid`, and business fields |
| **Error handling** | Distinguishes schema, conflict, missing parent, permission, and network errors |
| **Security** | Certificate-verified LDAPS/StartTLS, restricted writer identity, no secrets in logs |
| **Testing** | Includes pre-bind unit tests and integration tests on target server/fixture |
| **Concurrency** | Handles duplicate Add / lost responses without blind retries |

### Self-Check Questions

**Question 1.** Can you create an `inetOrgPerson` with only `uid` and `objectClass`?

**Answer:** Not under standard common schemas. `person` in the inheritance chain has MUSTs `cn` and `sn`; they must be supplied before Add.

**Question 2.** If `mail` is missing, will the directory server definitely reject an `inetOrgPerson`?

**Answer:** No. `mail` is not universally MUST for `inetOrgPerson`. However, a business contract or server policy may mandate email. Keep the two layers distinct.

**Question 3.** How many values should `BasicAttribute("objectClass")` store?

**Answer:** Per the example, the values `top`, `person`, `organizationalPerson`, and `inetOrgPerson`. This is a multi-valued attribute, so do not call `put` multiple times with single values that overwrite one another.

**Question 4.** Why is `uid` needed when the new DN is `uid=nam,ou=People` even though the schema permits `uid` as MAY?

**Answer:** Because it is the attribute used in the entry's RDN. A valid name must be consistent with the identifying value represented inside the entry.

**Question 5.** Branch `ou=People` does not exist yet. Can you immediately `bind` an entry `uid=nam,ou=People` so the server generates the OU automatically?

**Answer:** No. LDAP Add typically adds only **one entry** and requires the parent to already exist. Provision the parent via an authorized workflow.

**Question 6.** Do `LdapTemplate.bind(ctx)` and `LdapTemplate.authenticate(...)` serve the same purpose?

**Answer:** No. `bind(ctx)` in entry creation sends Add; `authenticate` belongs to the credential verification workflow.

**Question 7.** Is a `groupOfNames` with `cn=Developers` and no `member` valid?

**Answer:** Not under the standard `groupOfNames` schema, because `member` is MUST. If business rules require empty groups, pick a supported and approved type/schema.

**Question 8.** A client checks that a DN does not exist and then calls Add. Is it guaranteed not to hit a conflict?

**Answer:** No. Another writer may create the DN in between the two calls. Handle `entryAlreadyExists` from the server.

**Question 9.** After an Add timeout, can you assume the entry was not created and retry immediately?

**Answer:** No. The server may have performed the Add before the response was lost. Reconcile actual state and data ownership before deciding to retry.

**Question 10.** Does a unit test building valid `Attributes` prove the LDAP server will accept the entry?

**Answer:** No. Unit tests only verify that code constructs the request as expected; schema, parent existence, ACLs, TLS, server policies, and existing-entry state must be verified with integration tests.

## Summary

To **add required attributes before binding**, think in terms of a **complete Add entry** contract:

```text
Understand schema and entry type
        ↓
Identify MUSTs (including superclasses) + RDN attribute
        ↓
Validate request and normalize DN
        ↓
Build a complete Attributes set
        ↓
LdapTemplate.bind(DN, null, Attributes) or bind(DirContextOperations)
        ↓
LDAP server checks schema, ACL, DIT, and state
        ↓
Verify result, handle conflicts/timeouts
```

For `inetOrgPerson`, `cn` and `sn` are standard MUSTs via `person`, while `uid` is needed when used as the `uid=...` RDN. Whether using `BasicAttributes`, `DirContextAdapter`, `LdapTemplate`, `LdapClient`, or ODM, application developers must respect schemas, DNs, least privilege, TLS, concurrency, and real-world testing.

**Remember:** Calling `bind()` here means **adding an entry**, not logging in. Sending an entry missing MUST attributes intending to patch it later with Modify is not a valid approach for standard LDAP Add.

### References

- **Spring LDAP Reference Documentation** — Basic CRUD, `LdapTemplate`, `DirContextAdapter`, `ContextSource`: https://docs.spring.io/spring-ldap/reference/.
- **Spring LDAP Javadoc — LdapTemplate**: https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html.
- **Spring LDAP Javadoc — DirContextAdapter**: https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/DirContextAdapter.html.
- **Java SE JNDI** — `Attributes`, `BasicAttributes`, `BasicAttribute`, `DirContext`, `LdapName`.
- **RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol** — LDAP Add, Bind, results, and error codes: https://www.rfc-editor.org/rfc/rfc4511.
- **RFC 4512 — LDAP: Directory Information Models** — Object classes, attribute types, DIT, and schema: https://www.rfc-editor.org/rfc/rfc4512.
- **RFC 4519 — LDAP: Schema for User Applications** — Common object classes, `person`, `organizationalUnit`, `groupOfNames`: https://www.rfc-editor.org/rfc/rfc4519.
- **RFC 2798 — Definition of the inetOrgPerson LDAP Object Class**: https://www.rfc-editor.org/rfc/rfc2798.
- **RFC 4514 — String Representation of Distinguished Names**: https://www.rfc-editor.org/rfc/rfc4514.
- **RFC 4513 — LDAP: Authentication Methods and Security Mechanisms**: https://www.rfc-editor.org/rfc/rfc4513.
