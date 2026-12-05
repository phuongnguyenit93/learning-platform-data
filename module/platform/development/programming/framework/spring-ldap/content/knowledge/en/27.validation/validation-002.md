# Validating Object Classes and Required Attributes

When writing data to LDAP with **Spring LDAP**, an entry is not merely an arbitrary set of name–value pairs. The LDAP schema defines which **object classes** an entry belongs to, which **required attributes** it must contain, and which additional attributes may be used. Without prior validation, an application might send an entry missing `sn`, choose an inappropriate object class, or update an attribute that violates the schema; the LDAP server will reject it with an error, forcing business logic to handle failures late.

This lesson belongs to the **Validation** chapter and focuses on determining **valid object classes and the required attribute set before calling `LdapTemplate`, `LdapClient`, or writing via ODM**. Examples use Java 17+, Spring LDAP, and a hypothetical directory tree with base DN `dc=example,dc=org`. They describe a **sample application contract**; different directories may have extended schemas, DIT content rules, ACL restrictions, or custom policies. **The LDAP server remains the final schema authority.**

## 1. What Role Does `objectClass` Play in an LDAP Entry?

A typical entry:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
```

`objectClass` is an attribute holding one or more values describing the entry's type. Each object class can declare:

| Schema Component | Role | Validation Meaning |
| --- | --- | --- |
| `SUP` | Parent object class | Inherits constraints from parent and ancestor classes |
| `MUST` | Required attributes | Entry must include matching attributes during schema validation |
| `MAY` | Allowed attributes | May appear, but is not required merely because the schema permits it |
| `STRUCTURAL` | Class describing the primary entry type | An entry's structural classes must follow a single valid inheritance chain |
| `AUXILIARY` | Adds capabilities/attributes to an entry | Only use when permitted by the server's schema and content rules |
| `ABSTRACT` | Base class, not directly representing a concrete entry | Often appears in the inheritance chain, e.g., `top` |

**Key point:** `objectClass` values are not a free-form list of tags. An `inetOrgPerson` entry represents a structural class inheritance branch; adding an unrelated structural class just to "gain extra attributes" usually causes a schema violation.

### 1.1. MUST/MAY Inheritance

Under standard schemas commonly used, the user class chain is:

```text
top                         [ABSTRACT]
 └── person                  [STRUCTURAL]  MUST: cn, sn
      └── organizationalPerson [STRUCTURAL]  inherits cn, sn
           └── inetOrgPerson  [STRUCTURAL]  inherits cn, sn
```

When an entry uses `inetOrgPerson`, the application must account for required attributes **inherited from `person`**. You cannot look only at the `MUST` list declared directly on `inetOrgPerson` and conclude the entry has no required fields.

Some comparison examples:

| Entry Type / Class Chain | Required Attributes per Common Schema | Notes |
| --- | --- | --- |
| `top` → `person` | `cn`, `sn` | `person` is a structural class |
| `top` → `person` → `organizationalPerson` → `inetOrgPerson` | `cn`, `sn` (inherited) | `uid` and `mail` are commonly allowed attributes, not MUST on `inetOrgPerson` |
| `top` → `organizationalUnit` | `ou` | Used for an organizational unit |
| `top` → `groupOfNames` | `cn`, `member` | `member` is a set of member DNs; this standard group requires at least one `member` value |

In account management systems, applications often **add a business constraint** making `uid` required and using it as the RDN, even though the `inetOrgPerson` schema does not mark `uid` as MUST. Therefore, distinguish clearly between:

- **Schema MUST:** required by the directory's object classes and schema.
- **Application required:** required by API design, identity conventions, security, or business workflows.
- **Schema MAY:** allowed attribute; does not imply the API lets clients freely edit it.

## 2. Selecting the Right Object Class Set for Each Entry Type

A user creation API might accept `uid`, `cn`, `sn`, `mail`, yet **never accept `objectClass` directly from the request**. The service layer picks the standard class set, for example:

```text
PERSON_CLASS_SET = [top, person, organizationalPerson, inetOrgPerson]
```

A group creation API uses a different class set, such as `top` and `groupOfNames`. Do not use the user class set to create groups, and do not mix `inetOrgPerson` and `groupOfNames` as two independent structural classes.

Process for defining the contract for an entry type:

1. **Choose the structural class** matching the entry's meaning, e.g., `inetOrgPerson`.
2. **Trace `SUP`** to identify ancestor classes and inherited constraints.
3. **Evaluate auxiliary classes** if required by business needs, while verifying that the directory allows that combination.
4. **Merge MUST/MAY** across the target class and its inherited classes; check other schema rules on the server.
5. **Layer on application policies**, such as requiring `uid`, name length limits, or forbidding clients from editing `userPassword`.
6. **Package into a dedicated profile** per entry type; derive `objectClass` and the allowed attribute list from that profile.

Example for `inetOrgPerson`:

```text
Schema MUST (inherited):         cn, sn
App additionally requires:       uid
App additionally allows:         mail
Object classes set by app:       top, person, organizationalPerson, inetOrgPerson
```

Example for `groupOfNames`:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=alice,ou=people,dc=example,dc=org
```

With `groupOfNames`, creating an entry **without `member`** is usually rejected by the server for missing a required attribute. If the product needs empty groups, choose a model/schema supported by the directory (such as an appropriate group type or a dedicated workflow) instead of sneaking in a dummy value without considering business consequences.

## 3. Validating Attributes: Go Beyond Checking Field Existence

For validation to be meaningful, the application must check presence, value multiplicity, and schema-aligned limits:

| Check | Condition to Catch | How to Handle |
| --- | --- | --- |
| Missing required attribute | `inetOrgPerson` without `sn` | Reject before write operation |
| Blank required attribute | `sn` has no value; whitespace-only string disallowed by policy | Return error at request/service layer |
| Out-of-profile attribute | Client tries to add `employeeNumber` even though API does not support it | Reject or restrict to an authorized API |
| Invalid value type/syntax | `member` is not a valid DN; `uid` violates naming policy | Validate with an attribute-specific handler |
| Wrong value multiplicity | API supports only one `cn` but receives multiple values; schema `SINGLE-VALUE` attribute receives multiple values | Validate against schema and API contract |
| RDN does not match attribute | DN is `uid=alice,...` while entry's `uid` value is `bob` | Use the same validated value to build both DN and entry |
| Inconsistent object classes | Only `inetOrgPerson` present while application expects a fixed class profile; or invalid mix of multiple structural chains | Normalize to the profile, then let the server verify the actual schema |

Several important details:

- LDAP attribute names are fundamentally **case-insensitive**. JNDI's `BasicAttributes(true)` handles case-insensitive name lookup in memory. Schemas can also identify attributes by OID or alias; general-purpose validation must normalize against the real schema, not merely lowercase strings.
- LDAP attributes can be **multi-valued**. `member` on `groupOfNames` typically holds multiple DNs; do not assume every attribute is a single string. Conversely, attributes declared `SINGLE-VALUE` must obey that constraint.
- `objectClass` itself is a required attribute of an entry, and class values are case-insensitive. One object class can pull in required attributes from its ancestors.
- `MAY` does not grant write permission. Attributes permitted by the schema can still be blocked by ACLs or application policy.
- Server-managed attributes such as `entryUUID`, `createTimestamp`, and directory state attributes should not be populated by clients.

## 4. Spring LDAP Example: Preparing a Profile-Compliant Entry Before `bind`

The example below uses a strongly typed DTO to create an `inetOrgPerson` entry. The sample application's rules are: `uid` consists of 1–64 suitable ASCII characters, `cn` and `sn` are required, `mail` is optional, and the API writes only **one value per data field**. This limit is stricter than some multi-valued capabilities of the LDAP schema; it reflects the API contract rather than a universal rule.

```java
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonDirectoryService {
    private static final Pattern UID =
            Pattern.compile("[A-Za-z0-9._-]{1,64}");

    // Standard object class chain for this entry type.
    private static final Set<String> PERSON_CLASSES = Set.of(
            "top", "person", "organizationalperson", "inetorgperson");
    private static final Set<String> ALLOWED_ATTRIBUTES = Set.of(
            "objectclass", "uid", "cn", "sn", "mail");

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record NewPerson(String uid, String cn, String sn, String mail) {}
    private record Prepared(LdapName relativeDn, Attributes attributes) {}

    public void create(NewPerson input) {
        Prepared entry = prepare(input); // Validation happens entirely on the client.
        ldapTemplate.bind(entry.relativeDn(), null, entry.attributes());
    }

    private static Prepared prepare(NewPerson input) {
        if (input == null || input.uid() == null
                || !UID.matcher(input.uid()).matches()) {
            throw new IllegalArgumentException("Invalid uid");
        }
        requireText("cn", input.cn(), 128);
        requireText("sn", input.sn(), 128);
        if (input.mail() != null) {
            requireText("mail", input.mail(), 254);
        }

        // Select classes in the service, do not accept them from the HTTP request.
        Attributes attrs = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);

        attrs.put("uid", input.uid());
        attrs.put("cn", input.cn());
        attrs.put("sn", input.sn());
        if (input.mail() != null) {
            attrs.put("mail", input.mail());
        }

        validatePersonProfile(attrs);

        // Relative DN when ContextSource already has base=dc=example,dc=org.
        LdapName dn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", input.uid())
                .build();
        return new Prepared(dn, attrs);
    }

    static void validatePersonProfile(Attributes attrs) {
        if (attrs == null) {
            throw new IllegalArgumentException("Missing attributes");
        }
        try {
            Attribute classes = attrs.get("objectClass");
            if (classes == null || classes.size() == 0) {
                throw new IllegalArgumentException("Missing objectClass");
            }
            Set<String> actualClasses = new HashSet<>();
            for (int i = 0; i < classes.size(); i++) {
                Object value = classes.get(i);
                if (!(value instanceof String className)) {
                    throw new IllegalArgumentException(
                            "Invalid objectClass value");
                }
                actualClasses.add(className.toLowerCase(Locale.ROOT));
            }
            if (!actualClasses.equals(PERSON_CLASSES)) {
                throw new IllegalArgumentException(
                        "Object classes do not match the user profile");
            }

            // cn, sn are schema MUST; uid is an additional app requirement.
            for (String required : Set.of("cn", "sn", "uid")) {
                Attribute value = attrs.get(required);
                if (value == null || value.size() != 1
                        || !(value.get() instanceof String text)
                        || text.isBlank()) {
                    throw new IllegalArgumentException(
                            "Missing or invalid required value: " + required);
                }
            }

            NamingEnumeration<? extends Attribute> all = attrs.getAll();
            try {
                while (all.hasMore()) {
                    Attribute attribute = all.next();
                    String id = attribute.getID().toLowerCase(Locale.ROOT);
                    if (!ALLOWED_ATTRIBUTES.contains(id)) {
                        throw new IllegalArgumentException(
                                "Attribute not allowed: " + id);
                    }
                    // Sample API contract: each data field has a single value.
                    if (!id.equals("objectclass")) {
                        if (attribute.size() != 1
                                || !(attribute.get() instanceof String text)
                                || text.isBlank()) {
                            throw new IllegalArgumentException(
                                    "Empty attribute or invalid multiplicity: " + id);
                        }
                    }
                }
            } finally {
                all.close();
            }
        } catch (NamingException ex) {
            throw new IllegalArgumentException(
                    "Unable to read LDAP attributes", ex);
        }
    }

    private static void requireText(String name, String value, int maxLength) {
        if (value == null || value.isBlank() || value.length() > maxLength
                || value.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException(name + " is invalid");
        }
    }
}
```

Usage in a service:

```java
service.create(new PersonDirectoryService.NewPerson(
        "alice", "Alice Nguyen", "Nguyen", "alice@example.org"));
```

Before calling `bind`, the code has:

1. Rejected inputs missing `uid`, `cn`, or `sn`, or values violating application policy.
2. Constructed a fixed `objectClass` set from the chosen entry type.
3. Verified the class set matches the **profile**, required attributes are present, no out-of-allowlist attributes exist, and value multiplicity fits the API.
4. Built the DN using `LdapNameBuilder` so `uid` values cannot alter RDN syntax.

**Scope of this validator:** it deliberately checks **an explicit `inetOrgPerson` profile**, rather than acting as a full LDAP schema parsing and validation engine. Matching the exact `objectClass` set is a sample application rule; real servers may have aliases/OIDs or valid extended classes. If additional classes need to be supported, update the profile and re-verify against the server schema. Email syntax checks, Unicode normalization, or name uniqueness constraints can still be added per product requirements.

## 5. Testing Error Detection Before Sending to LDAP

### 5.1. Unit Tests for Invalid Data

Tests should prove that **when a required attribute is missing, no LDAP call is executed**:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;

class PersonDirectoryServiceTest {
    @Test
    void missingSurnameStopsBeforeBind() {
        LdapTemplate template = mock(LdapTemplate.class);
        var service = new PersonDirectoryService(template);

        assertThrows(IllegalArgumentException.class, () ->
                service.create(new PersonDirectoryService.NewPerson(
                        "alice", "Alice Nguyen", "", null)));

        verifyNoInteractions(template);
    }
}
```

To test the profile guard directly:

```java
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;
import static org.junit.jupiter.api.Assertions.assertThrows;

// This example is in the same package as PersonDirectoryService.
Attributes attrs = new BasicAttributes(true);
attrs.put("objectClass", "extensibleObject");
attrs.put("uid", "alice");
attrs.put("cn", "Alice Nguyen");
attrs.put("sn", "Nguyen");

assertThrows(IllegalArgumentException.class,
        () -> PersonDirectoryService.validatePersonProfile(attrs));
```

A solid test suite covers:

| Case | Expected Outcome |
| --- | --- |
| Complete `top/person/organizationalPerson/inetOrgPerson`, `uid/cn/sn` | Passes local validation and can proceed to `bind` |
| Missing `cn` or `sn` | Blocked before I/O |
| Missing `objectClass` or contains out-of-profile class | Blocked before I/O |
| Client attempts to add an attribute not in allowlist | Blocked before I/O |
| `mail` omitted | Accepted, as it is optional in the profile |
| `cn` has two values | Rejected by the **sample API contract**, even if the schema permits multi-valued |
| Data passes local validation but server has extra schema rules | Server may reject; integration test catches it |
| Two requests concurrently create the same `uid` | Local validation may pass for both; server resolves existence conflict |

### 5.2. Integration Tests with a Test Directory

Unit tests catch validation errors defined by the application. To verify the **actual schema**, run integration tests against a dedicated test LDAP server:

- Create a valid `inetOrgPerson`; read back `objectClass`, `cn`, `sn`, `uid` to confirm the data.
- Attempt to send an entry missing `sn` using a direct test fixture and verify the server rejects it per the active schema.
- Try an unsupported object class and an attribute not permitted by the schema.
- Try creating `groupOfNames` without `member` if required by the server schema; verify the response.
- Verify the service account's ACLs; valid schema does not guarantee write permissions.

Do not use admin accounts or production LDAP for schema-breaking tests. When an operation fails, distinguish `objectClassViolation`, `constraintViolation`, insufficient permissions, entry already exists, and connection errors; exact details and result codes depend on the server.

## 6. When Schema Is Dynamic: Directory-Based Validation

If an application supports multiple LDAP servers, multiple entry types, or extended schemas, hard-coded profiles may not suffice. An advanced implementation approach:

1. Query the **subschema** published by the server (typically via the operational attribute `subschemaSubentry`).
2. Read `objectClasses`, `attributeTypes` definitions, and server-supported constraints.
3. Parse `SUP`, class kind, `MUST`, `MAY`, aliases/OIDs, and properties such as `SINGLE-VALUE`.
4. Build a constraint descriptor matching the schema; layer on allowlists and custom business rules.
5. Cache with controls and refresh when schema changes; handle cases where the service account lacks permission to read the schema.

Not every server exposes the exact same set of metadata or enforces identical rules. Schema discovery must therefore handle discrepancies and access errors. Even with dynamic schema checking, **do not skip server-side validation**: permissions, content rules, naming policies, write-time conflicts, and custom plugins are still evaluated at execution time.

Spring LDAP facilitates reading and manipulating entries via `ContextSource`, `LdapTemplate`, `LdapClient`, or ODM, but these APIs do not automatically infer the entire business contract from DTOs. With ODM, mapping annotations only describe Java–LDAP mapping; you still need to review object classes, required fields, and server schema responses in integration tests.

## 7. Entry Preparation Checklist

- [ ] Identified the structural object class for the entry type and its related `SUP` chain.
- [ ] Accounted for all inherited `MUST` attributes; reviewed `MAY`, auxiliary classes, and directory rules.
- [ ] Distinguished **schema MUST** from application-required attributes, such as `uid` in the example.
- [ ] Selected `objectClass` from a trusted profile; never allow requests to supply or extend classes arbitrarily.
- [ ] Verified required attributes **have usable values**, matching contract multiplicity, type, and syntax.
- [ ] Only write attributes permitted by the API; never populate server-managed attributes.
- [ ] Used RDN values consistently between the DN and the entry; built DNs with dedicated LDAP APIs.
- [ ] Ensured create/modify/rename operations do not drop required attributes after updates.
- [ ] Added unit tests verifying stoppage before I/O and integration tests confirming schema and ACLs against a test directory.
- [ ] Handled local validation errors and server schema/permission errors along two distinct paths.

**Conclusion:** Effective object class validation starts by choosing the right entry type and understanding schema inheritance chains; required attribute validation must merge schema `MUST` attributes with application-specific requirements. Preparing valid entries before Spring LDAP calls catches errors early, while the LDAP server enforces final constraints on directory data.
