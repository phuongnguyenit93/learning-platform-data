# Domain Objects Missing Required Attributes in Spring LDAP ODM

## 1. The Problem: A Syntactically Valid Java Object Rejected by LDAP on Write

In **Spring LDAP**, **Object Directory Mapping (ODM)** converts LDAP entry attributes into Java object fields and vice versa. When invoking operations such as `LdapTemplate.create(entity)` or `LdapTemplate.update(entity)`, the mapped data must comply with the **LDAP schema** on the server. A domain object can be instantiated normally in Java yet **miss a required attribute** of its object class, causing the write operation to fail.

For example, a directory management application wants to create an entry of object class `inetOrgPerson`. The Java object has user ID `uid`, common name `cn`, surname `sn`, and email `mail`. If the developer sets only `uid` and `cn`, the server may reject it due to **missing `sn`**, even though Java permits the `surname` field to be `null`.

```text
HTTP request / business command
          │
          ▼
PersonEntry in Java
  uid = "an"
  commonName = "An Nguyen"
  surname = null          ◄── missing data
          │
          ▼
Spring LDAP ODM
  @Attribute(name = "uid")
  @Attribute(name = "cn")
  @Attribute(name = "sn")
          │
          ▼
LdapTemplate.create(...)
          │
          ▼
LDAP server validates schema
          │
          └── rejects if entry lacks a MUST attribute
```

This lesson belongs to the **ODM operations** chapter of the **SPRING_LDAP** module. It focuses on how to detect, prevent, and handle domain objects missing required attributes during entry operations. Concepts such as `DN`, `RDN`, `objectClass`, `ContextSource`, LDAP filters, authentication, TLS, and error handling remain foundational to this workflow.

## 2. "Required" Has Three Different Meanings

Not every field considered required by the application is mandated by the LDAP schema; conversely, a schema-required attribute might not yet be modeled by the application.

| Constraint Type | Example | Where Enforced |
| --- | --- | --- |
| **LDAP Schema — `MUST`** | `person` requires `cn` and `sn` | Verified by the LDAP server on entry creation or modification |
| **Entry naming rules** | DN uses `uid=an` as RDN, so a matching naming value must exist on the entry | LDAP server and DN/RDN construction logic |
| **Business rules** | Application requires a contact email even though schema may allow `mail` to be absent | Application validation prior to writing |

In common LDAP schemas:

- `person` requires attributes `cn` and `sn`.
- `organizationalPerson` inherits `person`'s requirements.
- `inetOrgPerson` inherits from `organizationalPerson`; thus a standard-schema `inetOrgPerson` entry must still include `cn` and `sn`.
- `mail` is normally an **allowed** (`MAY`) attribute, not a `MUST` of `inetOrgPerson`.
- `uid` is usually not in `inetOrgPerson`'s `MUST` list, yet may be required by business rules or by choosing `uid` as the RDN.

Actual schemas may also contain custom object classes or constraints from an organization, OpenLDAP, Active Directory, or another LDAP product. **Never deduce required attributes solely from Java model names**; inspect the schema actually enforced by the server.

A conceptually valid sample entry:

```ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen
mail: an@example.org
```

Omitting `sn: Nguyen` can violate `person`'s requirements. Omitting `mail` may remain valid per schema yet violate application policy. Both cases need different error reporting and validation checks.

## 3. ODM Mapping Does Not Perform All Validation Automatically

Common Spring LDAP ODM annotations are:

- `@Entry`: designates a Java class representing an LDAP entry and declares its object classes.
- `@Id`: maps the DN identifier field, typically of type `javax.naming.Name`.
- `@Attribute(name = "...")`: specifies the LDAP attribute corresponding to a field.
- `@DnAttribute`: assists in mapping DN/RDN components when designing a suitable model.

For example, you can declare `@Attribute(name = "sn")` and still instantiate an object whose corresponding Java field is `null`. This annotation **only describes mapping**; it does not mean ODM has validated every schema `MUST` rule or business constraint.

Distinguish two stages as well:

1. **Read:** an entry returned missing some attribute may yield a `null` or unpopulated field, depending on mapping type and returned data. Reading does not imply automatic error catching for every missing case.
2. **Write:** when `create` or `update` produces a schema-violating change, the LDAP server may return an error. Business constraints like "email must be present" will not be enforced automatically by the server unless configured in schema/policy.

Therefore, an effective design combines **validation at the application boundary** with **handling errors from the LDAP server**. Pre-write validation yields clear error messages, while the LDAP server remains the final authority on schema, permissions, and data state.

## 4. ODM Model Illustrating a Missing `sn` Case

Suppose `ContextSource` is configured with base DN `dc=example,dc=org` and child container `ou=people` already exists. A simple model can be placed in `PersonEntry.java`:

```java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(objectClasses = {
        "top",
        "person",
        "organizationalPerson",
        "inetOrgPerson"
})
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {
    }

    public Name getDn() {
        return dn;
    }

    public void setDn(Name dn) {
        this.dn = dn;
    }

    public String getUid() {
        return uid;
    }

    public void setUid(String uid) {
        this.uid = uid;
    }

    public String getCommonName() {
        return commonName;
    }

    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() {
        return surname;
    }

    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

The snippet below **deliberately constructs an invalid object** to demonstrate the error:

```java
import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "an")
        .build();

PersonEntry person = new PersonEntry();
person.setDn(relativeDn);
person.setUid("an");
person.setCommonName("An Nguyen");
person.setSurname(null); // Missing "sn" attribute
person.setEmail("an@example.org");

// On a schema-enforcing server, this call may fail.
ldapTemplate.create(person);
```

`relativeDn` is a DN **relative** to `ContextSource`'s base `dc=example,dc=org`; the full DN on the server is `uid=an,ou=people,dc=example,dc=org`. Creating an `inetOrgPerson` entry without `sn` on a standard-schema server is typically rejected with an **object class violation** error (LDAP result code `65`). The exact exception seen by the application depends on the LDAP server and Spring LDAP's exception translation.

This incomplete-data example is solely to explain the cause; never perform this operation against a production directory. Integration tests should use an isolated data branch and a least-privilege account.

## 5. Prevention: Validating Domain Objects Before `create`

### 5.1. Deriving Rules from Schema and Business Logic

For the `inetOrgPerson` example, set rules:

- `dn` must be properly specified within the LDAP tree.
- `uid` must have a value because the application uses it as the RDN.
- `cn` and `sn` must have values to satisfy the `person` schema.
- `mail` may be optional per schema; if the application requires an email, add dedicated business validation.

Explicit validation ensures data is checked **before network calls** and allows returning specific messages to callers.

### 5.2. Writing a Simple, Testable Validator

Example file `PersonEntryValidator.java`:

```java
import java.util.Objects;

public final class PersonEntryValidator {

    private PersonEntryValidator() {
    }

    public static void validateForCreate(PersonEntry person) {
        Objects.requireNonNull(person, "person must not be null");
        Objects.requireNonNull(person.getDn(), "dn must not be null");

        requireText("uid", person.getUid());
        requireText("cn", person.getCommonName());
        requireText("sn", person.getSurname());

        // Add requireText("mail", ...) only when business rules require it.
    }

    private static void requireText(String attribute, String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing required value: " + attribute);
        }
    }
}
```

This is **application-layer validation**. It intentionally requires non-blank values, while the LDAP schema may enforce additional syntax, length, or policy rules. Therefore, this validation **does not replace** server-side checks.

If the project uses **Jakarta Bean Validation**, you can place `@NotBlank` on appropriate fields and invoke the validator via application mechanisms. However, keep in mind:

> `@NotBlank` or `@Valid` takes effect only when the application actually triggers the appropriate validation pipeline. Calling `LdapTemplate.create(entity)` does not imply Spring LDAP ODM runs Bean Validation automatically.

Do not rely implicitly on validation annotations. Verify the controller/service entry points and the object's actual execution path.

### 5.3. Creating Entries Through a Validating Service

Example service class in `PersonDirectory.java`:

```java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonDirectory {

    private final LdapTemplate ldapTemplate;

    public PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public PersonEntry createPerson(
            String uid,
            String commonName,
            String surname,
            String email) {

        // Validate RDN value before constructing the DN.
        requireText("uid", uid);

        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        PersonEntry person = new PersonEntry();
        person.setDn(relativeDn);
        person.setUid(uid);
        person.setCommonName(commonName);
        person.setSurname(surname);
        person.setEmail(email);

        PersonEntryValidator.validateForCreate(person);
        ldapTemplate.create(person);
        return person;
    }

    private static void requireText(String field, String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing required value: " + field);
        }
    }
}
```

Usage example:

```java
PersonEntry person = directory.createPerson(
        "an",
        "An Nguyen",
        "Nguyen",
        "an@example.org");
```

Here, `cn` and `sn` are validated before passing the object to ODM. `LdapNameBuilder` builds a syntactically valid RDN when `uid` contains special characters needing escaping. Furthermore, the LDAP account must still hold create permissions on `ou=people`, and all object classes/attributes must satisfy the active schema.

**Do not rely solely on having getters/setters or a no-arg constructor.** Those are structural requirements for model mapping; they do not guarantee the object is complete enough to persist to the directory.

## 6. During `update`: Missing Fields from Incomplete Input Data

A more frequent case in applications is **partial updates**. Suppose the frontend sends only:

```json
{
  "mail": "an.new@example.org"
}
```

If the service constructs a new `PersonEntry` with only `dn` and `mail` and calls:

```java
PersonEntry patch = new PersonEntry();
patch.setDn(existingDn);
patch.setEmail("an.new@example.org");

ldapTemplate.update(patch); // Do not assume this is safe
```

then `cn`, `sn`, and `uid` remain `null` on the Java object. Do not assume every ODM version or configuration interprets `null` as "keep existing attribute on the server". Mapping and change application must be verified against your API; if the resulting operation removes a `MUST` attribute, the server may reject it.

There are two common ways to handle this.

### 6.1. Loading the Existing Object Before Editing

```java
PersonEntry person = ldapTemplate.findByDn(
        existingDn, PersonEntry.class);

person.setEmail("an.new@example.org");
PersonEntryValidator.validateForCreate(person);
ldapTemplate.update(person);
```

This works well when using ODM across the full object lifecycle. However:

- `findByDn` must read all data needed by the update and validation.
- If ACLs or query config omit certain attributes, a `null` field may indicate **insufficient permissions/missing projection**, not necessarily an entry lacking the attribute.
- Data may change between read and write; implement concurrency policies if multiple actors update concurrently.
- Creation-time validation may be too strict for operations updating only selected fields; separate `validateForCreate` and `validateForUpdate` when business rules differ.

### 6.2. Modifying the Exact Attribute via `DirContextOperations`

When only changing email, using the entry-level API can be clearer:

```java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

public final class PersonEmailUpdater {

    private final LdapTemplate ldapTemplate;

    public PersonEmailUpdater(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void changeEmail(Name relativeDn, String newEmail) {
        if (newEmail == null || newEmail.isBlank()) {
            throw new IllegalArgumentException("Invalid email");
        }

        DirContextOperations context =
                ldapTemplate.lookupContext(relativeDn);

        context.setAttributeValue("mail", newEmail);
        ldapTemplate.modifyAttributes(context);
    }
}
```

Here the service loads the entry, updates the `mail` attribute, and sends changes via `modifyAttributes`. For finer control over modifications, use `ModificationItem`s with add/replace/remove operations. This clearly expresses **which field is being updated**. Even so, the server still checks ACLs and schema for every modification.

Never clear `sn` or `cn` just to mean "unchanged" in a patch. Specifically, when intending to **remove** an optional attribute, use an explicit removal operation; never assume empty strings or `null` act as a universal rule across all directory servers.

## 7. Not Every `null` Means the Entry Truly Lacks the Attribute

When reading or receiving data from an API, identify **the source of the missing value** before modifying anything.

| Observation | Possible Cause | How to Check |
| --- | --- | --- |
| Newly constructed domain object has `surname == null` | DTO/input lacks `sn` or code forgot to assign it | Inspect object construction flow and validator |
| LDAP entry truly lacks `sn` | Legacy non-compliant data, different schema, unchecked import, or bad entry | Inspect object class, schema, and entry on test server |
| ODM model has `sn == null` after query | Attribute omitted by projection or ACL, or mapped under wrong name | Check query, annotations, permissions, and returned attributes |
| `sn` exists but is whitespace-only | Data violates business rules or server syntax/policy | Validate `isBlank()` and verify server rules |
| Multi-valued attribute mapped to `String` | Java type cannot fully represent multi-value semantics | Use appropriate type and read all values when needed |
| Code updates an object with only a few fields | Some fields unloaded, not meant to be deleted | Use controlled read-modify-write or attribute-level update |
| Entry rejected even with `cn` and `sn` present | Missing attribute from another object class, syntax violation, ACL, DN, or constraint | Inspect diagnostics and actual schema |

An **unreturned attribute** does not necessarily mean an **absent attribute**. For instance, a query may request only `uid` and `mail`, or the connection account may lack read permission for `sn`. Running a validator on the resulting object might flag `null`, yet concluding "the server lacks `sn`" would be unfounded.

Therefore, for any write flow, the application should know explicitly whether its model is a **full object** or a **projection/patch** and apply matching validation.

## 8. Analyzing Errors from the LDAP Server

On writes, if the server rejects the request, Spring LDAP typically translates JNDI/LDAP errors into exceptions within the Spring LDAP hierarchy. Exact exception types and diagnostics depend on the server, driver, and library version. Several LDAP codes are helpful when diagnosing:

| LDAP Result Code | Common Name | Meaning in This Context |
| --- | --- | --- |
| `65` | `objectClassViolation` | Likely missing a `MUST` attribute, or invalid attribute/object class set for schema |
| `19` | `constraintViolation` | Violated a server-enforced constraint, such as a value policy |
| `21` | `invalidAttributeSyntax` | Value does not match the attribute's syntax |
| `50` | `insufficientAccessRights` | Account lacks permission for the operation |
| `68` | `entryAlreadyExists` | Target DN already exists |
| `32` | `noSuchObject` | Parent DN/branch or target entry does not exist |

Code `65` is a strong signal to re-examine object classes and required attributes; **do not conclude 100% that `sn` is missing**. It can also occur when writing a disallowed attribute, missing another required attribute, or having an invalid object class structure.

### Step-by-Step Diagnostic Sequence

1. **Check the operation:** are you calling `create`, `update`, or `modifyAttributes`? Is the target DN accurate with the right base?
2. **Check object classes:** which `@Entry(objectClasses = ...)` does the model declare, and which object classes does the server entry hold?
3. **Cross-check schema:** list `MUST`, `MAY`, and server-added rules; for standard `inetOrgPerson`, inspect `cn` and `sn` first.
4. **Inspect final attributes:** examine values mapped into the entry/modifications, distinguishing `null`, absence, and blank strings.
5. **Check permissions and connectivity:** does the bind account have write access to those attributes and branch? Are TLS/LDAPS, base DN, timeouts, and connections working?
6. **Reproduce on a test directory:** use the same schema and sample data, inspect diagnostics, and read back results after the operation.

When logging, prioritize operation type, attribute names, and error codes; avoid putting `userPassword`, tokens, sensitive data, or full user entries into logs. If logging DNs is necessary for operational support, follow data-protection policies and redact identifiers appropriately.

## 9. When Using Jakarta Bean Validation

In modern Spring applications, you can validate input DTOs before converting to ODM models:

```java
import jakarta.validation.constraints.NotBlank;

public record CreatePersonRequest(
        @NotBlank String uid,
        @NotBlank String commonName,
        @NotBlank String surname,
        String email) {
}
```

In a controller or service, when Bean Validation is **configured and actually invoked**, `uid`, `commonName`, and `surname` can report errors before building `PersonEntry`. This is better than waiting for the LDAP server to return code `65`, since users receive field-specific messages.

Still, DTO rules and server rules can diverge:

- The DTO may require `mail` for business reasons, while the LDAP schema allows `mail` to be omitted.
- The server may require attributes from extended object classes unknown to the DTO.
- `@NotBlank` does not validate DN syntax, filters, ACLs, or all LDAP constraints.

For older Spring versions using `javax.validation`, annotation namespaces differ from `jakarta.validation`. Pick the library matching your application version; never mix namespaces arbitrarily.

A practical pipeline is: **request DTO validation → map to ODM model → operation-specific domain validation → call `LdapTemplate` → handle LDAP result/errors**.

## 10. Testing Missing Required Attributes

### 10.1. Unit Testing Pre-Server Validation

Validation logic like `PersonEntryValidator` can be unit-tested without an LDAP server. JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class PersonEntryValidatorTest {

    @Test
    void rejectsMissingSurname() {
        PersonEntry person = new PersonEntry();
        person.setDn(
                org.springframework.ldap.support.LdapNameBuilder
                        .newInstance("ou=people")
                        .add("uid", "an")
                        .build());
        person.setUid("an");
        person.setCommonName("An Nguyen");
        // person.setSurname(...) intentionally omitted

        assertThrows(
                IllegalArgumentException.class,
                () -> PersonEntryValidator.validateForCreate(person));
    }
}
```

This test proves **the application detects missing data before calling LDAP**. It does not assert which server schema is active, nor verify which attributes ODM actually sends.

### 10.2. Integration Testing with a Test Directory

To verify the full ODM path, set up an LDAP test environment with `inetOrgPerson` and an `ou=people` branch, then exercise these cases:

| Test Scenario | Expected Outcome |
| --- | --- |
| Valid `cn`, `sn`, `uid`; with or without `mail` | Entry created per schema and application policy |
| `cn` or `sn` omitted when calling `create` directly | Standard-schema server rejects |
| `cn` or `sn` missing via validating service | Application rejects before calling LDAP |
| Missing email when business allows | Entry created if other constraints pass |
| Update only `mail` via `DirContextOperations` | `cn` and `sn` remain intact |
| Attempt removing `sn` from `inetOrgPerson` entry | Standard-schema server rejects |
| Read with restricted account | Application handles hidden fields and permission errors properly |
| Create with duplicate DN | Existing-entry error handled clearly |

Use dedicated test DNs and clean up data within authorized boundaries. When testing writes, **read the entry back from the LDAP server** to verify rather than trusting the in-memory Java object alone.

## 11. Common Design Mistakes

### Assuming Annotations Alone Enforce Schema

`@Attribute(name = "sn")` is merely a name mapping; it does not mean `surname` is always non-null or valid. Build business validators and continue handling server errors.

### Using the Same Model for Create, Patch, and API Response

The three operations have different data contracts. `CreatePersonRequest` may require `cn`, `sn`; `UpdateEmailRequest` only needs `mail`; `PersonEntry` models the LDAP entry; `PersonView` is the response DTO. Separating responsibilities prevents passing partial objects to `update`.

### "Fixing" Missing `sn` with a Placeholder Value

Filling in `sn = "-"` or `sn = "unknown"` might pass basic checks, yet introduces inaccurate data and causes search or synchronization issues. Request real data or follow an organization-approved missing-data policy.

### Assuming `null` Always Means Delete Attribute

During updates, `null` on a domain object could stem from an omitted form field, a narrow projection, an ACL, or an actual removal intent. Model operational intent explicitly, especially for `MUST` attributes.

### Catching a Generic Exception and Returning "Missing Field"

LDAP write errors can stem from schema, ACLs, DNs, duplicate entries, connectivity, or TLS. Error handling should inspect actual codes and context while avoiding exposing sensitive data.

## 12. Recommended Pre-Production Workflow

1. Identify object classes and `MUST`/`MAY` attributes from the real server schema.
2. Declare the ODM model with appropriate `@Entry`, `@Id`, and `@Attribute`; choose a clear DN convention relative to `ContextSource`.
3. Use separate DTOs for create and patch; validate all required fields per operation.
4. In the service layer, validate the domain object before `LdapTemplate.create` or update operations.
5. For partial updates, load complete data or modify attributes deliberately; never infer `null` semantics blindly.
6. Call LDAP with an appropriately ACL-scoped account, TLS/LDAPS, and clear exception handling.
7. Test missing `cn`, `sn`, optional fields, and ACL-hidden fields; read back from the server after writes to confirm.

## 13. Self-Check Questions

1. Why is `@Attribute(name = "sn")` insufficient to guarantee a `PersonEntry` can be persisted via `create`?
2. Under standard `inetOrgPerson`, why are `cn` and `sn` mandatory?
3. Why might `uid` be optional in schema yet required in this lesson's example?
4. When an ODM object read from LDAP has `surname == null`, what causes must you distinguish before concluding the entry lacks `sn`?
5. Why should you not construct a new `PersonEntry` with only `dn` and `mail` and call `update` without checking?
6. Does LDAP error code `65` always prove `sn` is missing? What details should you cross-check?
7. How can Bean Validation, business validation, and LDAP server schema checks work together?

## 14. Conclusion

In **Spring LDAP ODM**, domain objects missing required attributes sit at the intersection of **Java models**, **business rules**, and **LDAP schema**. Calling `create` or `update` does not turn an incomplete object into a valid entry: when a request violates schema, the server will reject it.

The sustainable solution is identifying `MUST` attributes from object classes, validating prior to writes, separating full objects from patches, controlling attribute changes, and handling LDAP errors properly. With standard `inetOrgPerson`, pay close attention to `cn` and `sn`, while remembering that `uid`, `mail`, and other constraints also depend on DN conventions and application policies.
