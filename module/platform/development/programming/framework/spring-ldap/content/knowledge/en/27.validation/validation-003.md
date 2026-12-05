# Combining Business Data Validation with Schema Validation

When an application interacts with an LDAP directory using **Spring LDAP**, "valid" data can mean several different things. A syntactically valid email address might not belong to an allowed corporate domain; an entry satisfying account creation rules might still violate the LDAP schema; and a schema-compliant entry can still be rejected by the server due to insufficient permissions or a duplicate DN. Therefore, **business data validation** and **schema validation** must work together, and neither can replace the other.

This lesson is part of the **Validation** chapter of the **SPRING_LDAP** module. The goal is to design a validation pipeline for creating or updating entries via `LdapTemplate`, `LdapClient`, or ODM: validate API inputs, enforce business rules, verify object classes/attributes against the schema, and handle responses from the LDAP server. Examples use Java 17+, Jakarta Bean Validation, and `LdapTemplate`; assume `ContextSource` is configured with base DN `dc=example,dc=org`.

## 1. Three Validation Layers Serving Three Different Purposes

Suppose an HR system creates an `inetOrgPerson` account under `ou=people,dc=example,dc=org`. The request contains `uid`, `cn`, `sn`, `mail`, and an `emailNotificationsEnabled` flag.

| Layer | What Does It Check? | Examples | Who Decides? |
| --- | --- | --- | --- |
| **Input/Bean Validation** | Data types, `null`, blank strings, length, basic format | `uid` contains only allowed characters; `cn` is non-blank; `mail` looks like an email | The application's API contract |
| **Business Validation** | Cross-field rules, state, and domain context | If notifications are enabled, `mail` must be present; account email must belong to `example.org`; only allow creation under `ou=people` | Business domain and product policy |
| **LDAP Schema Validation** | Object class, `MUST`/`MAY`, attribute syntax, value multiplicity, schema rules | `inetOrgPerson` inherits required `cn` and `sn` from `person`; `SINGLE-VALUE` attributes reject multiple values | The LDAP directory's schema |

Beyond these three layers, **the LDAP server also enforces ACLs, directory state, and concurrent contention**. Those checks can typically only be determined accurately at execution time.

```mermaid
flowchart TD
    A["Request / sync data"] --> B["Bean Validation"]
    B --> C["Business Validation"]
    C --> D["Build DN, objectClass, and Attributes"]
    D --> E["Validate against known schema profile"]
    E --> F["LdapTemplate / LdapClient / ODM"]
    F --> G["LDAP server: schema, ACL, state"]
    G --> H["Success or error to classify"]
```

A key principle: **validate early to give fast feedback and reduce unnecessary calls, but always let the server enforce final constraints**.

### 1.1. Distinguishing "Business-Required" from "Schema-Required"

Under the standard `inetOrgPerson` schema:

- `cn` and `sn` are required attributes (`MUST`) because they are inherited from the `person` object class.
- `uid` and `mail` are typically allowed attributes (`MAY`), yet the sample application **requires `uid`** to serve as the RDN.
- `mail` is only **business-required** when `emailNotificationsEnabled=true`; if notifications are disabled, `mail` may be omitted.
- `emailNotificationsEnabled` is data driving a business rule, **not necessarily an LDAP attribute**. In the example, this flag is processed in the application and not written to the entry.

You can think of the required attribute set before creating an entry as:

```text
RequiredLDAPAttributes =
    SchemaMUST(objectClass + SUP chain)
    ∪ BusinessRequiredLDAPAttributes(context)
```

At the same time, the set of attributes the API allows writing should lie within **the intersection of schema-allowed attributes and the application's allowlist**. Still, whether writing actually succeeds depends on ACLs and server-side rules.

## 2. Why a Single Validation Layer Is Not Enough

Consider these four scenarios:

| Input or Operation | Bean Validation | Business Validation | LDAP schema/server | Conclusion |
| --- | --- | --- | --- | --- |
| `mail=alice@external.org`, notifications on | Email syntax is valid | Rejected for not matching corporate domain | Schema may permit `mail` | Business error |
| `uid=alice`, missing `sn` | Might pass if DTO lacks annotation | Might miss it | `person` requires `sn` | Schema error to catch early |
| `uid=alice`, `cn` and `sn` present, DN exists | Passes | Passes | Server reports name already exists | Concurrency/data state error |
| Writing extra `employeeNumber` from free-form request | Might have valid string | API might disallow modifying it | Schema/ACL varies by directory | Control via allowlist |

Therefore, do not treat `@Email` as a domain-policy check, and do not treat passing `@NotBlank` as proof that an entry satisfies the entire schema.

## 3. Designing the Contract for a Specific Entry Type

A profile for `inetOrgPerson` should clearly specify:

| Component | Sample Application Rule | Rule Source |
| --- | --- | --- |
| Entry DN | `uid=<uid>,ou=people` relative to `ContextSource` base | Business/directory partitioning |
| Object classes | `top`, `person`, `organizationalPerson`, `inetOrgPerson` | Schema profile |
| `cn`, `sn` | Required, non-blank, max 128 characters per API | Schema MUST + API contract |
| `uid` | Required, 1–64 characters from `[A-Za-z0-9._-]` | Business/RDN identifier |
| `mail` | Optional; if present, must be valid email under `example.org` | Business |
| Email notifications enabled | Must have valid `mail` | Cross-field rule |
| Writable attribute names | Only `objectClass`, `uid`, `cn`, `sn`, `mail` | Application allowlist |

The 64/128-character limits here are **example rules**, not default LDAP limits. Real directory schemas may contain additional constraints, including DIT content rules or extended schemas.

### 3.1. Inheritance and Object Class Kinds

In LDAP, classes can be `ABSTRACT`, `STRUCTURAL`, or `AUXILIARY`. An `inetOrgPerson` entry belongs to a structural class inheritance chain:

```text
top [ABSTRACT]
  └─ person [STRUCTURAL]               MUST: cn, sn
      └─ organizationalPerson          inherits cn, sn
          └─ inetOrgPerson             inherits cn, sn
```

To compute `MUST` accurately, consider all parent classes in `SUP`, not only declarations on the leaf class. `MAY` only indicates that an attribute can be allowed by the schema: **it does not automatically grant permission to the API or service account**.

Adding an auxiliary class arbitrarily is also not a valid way to bypass checks. You must first check whether the server schema supports that class combination and its associated constraints. Likewise, do not mix structural classes that do not belong to a single valid inheritance chain.

## 4. Implementing Bean Validation Together with Business Logic in Java

The example below validates requirements in the service **before** calling LDAP. Annotations use `jakarta.validation.*` (fitting modern Spring applications using Jakarta Validation); a Bean Validation provider such as Hibernate Validator is required for `Validator` to function.

### 4.1. DTO Expressing the Input Contract

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record NewDirectoryPerson(
        @NotBlank
        @Pattern(regexp = "[A-Za-z0-9._-]{1,64}")
        String uid,

        @NotBlank
        @Size(max = 128)
        String cn,

        @NotBlank
        @Size(max = 128)
        String sn,

        @Email
        @Size(max = 254)
        String mail,

        boolean emailNotificationsEnabled
) {}
```

Annotations handle straightforward constraints. However, `@Email` alone cannot express that the address must belong to `example.org` or is only required when notifications are enabled. That is the job of business validation.

In Spring MVC, a controller can accept `@Valid @RequestBody NewDirectoryPerson request` to fail fast on malformed HTTP requests. Even so, **the service must still protect its contract** if it can also be called from batch jobs, message consumers, or non-HTTP flows.

### 4.2. Service Preparing DN and Attributes After Validation

```java
import java.util.Locale;
import java.util.Set;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryPersonService {
    private final Validator beanValidator;
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonService(
            Validator beanValidator,
            LdapTemplate ldapTemplate) {
        this.beanValidator = beanValidator;
        this.ldapTemplate = ldapTemplate;
    }

    private record PreparedEntry(LdapName dn, Attributes attrs) {}

    public void create(NewDirectoryPerson request) {
        PreparedEntry prepared = prepare(request);
        // Only call the server after all local validations pass.
        ldapTemplate.bind(prepared.dn(), null, prepared.attrs());
    }

    private PreparedEntry prepare(NewDirectoryPerson request) {
        if (request == null) {
            throw new IllegalArgumentException("Missing account information");
        }

        Set<ConstraintViolation<NewDirectoryPerson>> violations =
                beanValidator.validate(request);
        if (!violations.isEmpty()) {
            throw new IllegalArgumentException(
                    "Data does not satisfy input contract");
        }

        // Conditional business rule between two fields.
        String mail = request.mail();
        boolean hasMail = mail != null && !mail.isBlank();
        if (request.emailNotificationsEnabled() && !hasMail) {
            throw new IllegalArgumentException(
                    "mail is required when notifications are enabled");
        }

        if (hasMail) {
            // Do not silently alter whitespace/case of local-part.
            if (!mail.equals(mail.strip())) {
                throw new IllegalArgumentException(
                        "mail contains leading or trailing whitespace");
            }
            int at = mail.lastIndexOf('@');
            if (at < 1
                    || !mail.substring(at + 1)
                            .toLowerCase(Locale.ROOT)
                            .equals("example.org")) {
                throw new IllegalArgumentException(
                        "mail must belong to the example.org domain");
            }
        }

        rejectControlChars(request.cn(), "cn");
        rejectControlChars(request.sn(), "sn");

        // App selects object classes; do not accept arbitrary classes from the request.
        Attributes attrs = new BasicAttributes(true);
        Attribute objectClasses = new BasicAttribute("objectClass");
        objectClasses.add("top");
        objectClasses.add("person");
        objectClasses.add("organizationalPerson");
        objectClasses.add("inetOrgPerson");
        attrs.put(objectClasses);
        attrs.put("uid", request.uid());
        attrs.put("cn", request.cn());
        attrs.put("sn", request.sn());
        if (hasMail) {
            attrs.put("mail", mail);
        }

        // Fixed branch, DN relative to the ContextSource base.
        LdapName relativeDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", request.uid())
                .build();

        return new PreparedEntry(relativeDn, attrs);
    }

    private static void rejectControlChars(String value, String field) {
        if (value.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException(
                    field + " contains control characters");
        }
    }
}
```

Assuming `ContextSource` is configured with `base=dc=example,dc=org`, `relativeDn` above represents `uid=alice,ou=people`, without repeating the base.

Valid call example:

```java
service.create(new NewDirectoryPerson(
        "alice",
        "Alice Nguyen",
        "Nguyen",
        "alice@example.org",
        true));
```

If you change the email to `alice@partner.org`, `@Email` might let it pass because its format is valid, but the business layer will reject it **before `ldapTemplate.bind` runs**. If `sn` is omitted, `@NotBlank` catches early the constraint also required by `person` in the schema.

> **Limitation of the example:** The service describes a fixed profile for one application. It does not dynamically query the entire LDAP schema, check DN existence before `bind`, or guarantee server write permission. Avoiding a "pre-check" for duplicate DNs prevents a false sense of security: two threads could both pass an existence check, and only the server can arbitrate the `bind` outcome.

## 5. Adding Profile-Level Local Schema Validation

For applications with only a few entry types, you can maintain a **known schema profile** in code:

| Profile | Object classes assigned by service | Schema MUST | Additional app requirements | Attributes written by API |
| --- | --- | --- | --- | --- |
| Person | `top/person/organizationalPerson/inetOrgPerson` | `cn`, `sn` | `uid` | `uid`, `cn`, `sn`, `mail` |
| Group | `top/groupOfNames` | `cn`, `member` | Department group rules | `cn`, `member` |
| Organizational unit | `top/organizationalUnit` | `ou` | Organization-valid OU code | `ou`, selected permitted attributes |

For the Person profile, the validation sequence is typically:

1. **Determine the entry type** requested by the business workflow; the service picks the `objectClass` set.
2. **Determine inherited `MUST` attributes**: `cn` and `sn`.
3. **Merge business rules**: `uid` is required; `mail` is required if notifications are enabled.
4. **Construct only permitted attributes**; never convert a request `Map<String,Object>` directly into `Attributes`.
5. **Validate multiplicity and value types** against contract and schema: some attributes are `SINGLE-VALUE`, while others support multiple values.
6. **Build the DN from validated RDN values**; never assemble DNs or search filters via string concatenation.

Note on interpreting `MUST`: an attribute can have multiple values depending on its `attributeType` definition; never assume every `MUST` attribute is single-valued. Conversely, an attribute marked `SINGLE-VALUE` must have at most one value, even if that attribute is `MAY`.

### 5.1. Difference Between Profile Validation and Full Schema Parsing

**Profile validation** is a pragmatic choice when the directory and entry types are controlled: it is easy to test and lets the application fail fast. However, profiles can drift when the server schema changes.

If multiple directories or extended schemas must be supported, the application can read the **subschema** published by the server—usually finding the schema DN via the `subschemaSubentry` operational attribute—and parse `objectClasses`, `attributeTypes` definitions, and related constraints. Doing so requires handling `SUP` chains, names/OIDs/aliases, `MUST`/`MAY`, `SINGLE-VALUE`, syntax, and server-supported rules.

However, not every server grants read access to the schema or exposes identical metadata. Schemas can also change while the application is running. Even if you cache the schema, the server remains the final authority; **never use a schema cache as a guarantee that a write will succeed**.

## 6. Validation When Modifying Entries: Checking the Post-Change State

For **create** operations, you validate the attribute set being written. For **update** operations, the problem is harder: the final result may depend on the existing entry on the server.

For example:

- Removing `sn` from an `inetOrgPerson` can leave the entry violating `MUST`.
- Changing `mail` while notifications are enabled requires re-validating both conditions together.
- Changing `objectClass` can alter the allowed `MUST`/`MAY` set; this is typically an administrative operation requiring dedicated permissions and checks.
- Editing `uid` when `uid` is the RDN is not like editing an ordinary attribute; you must consider the DN rename flow and naming attribute consistency.

Mental model for updates:

```text
Expected entry state after change
      = State read + set of modify operations

Check domain invariants on expected state
      + Check schema profile for that state
      -> Send modify / modifyDN
      -> Server evaluates actual state at write time
```

Do not validate each field in a patch in isolation while ignoring cross-field constraints. If the application must enforce consistency against the current state, design for the possibility that **data changes between read and write**. You can use conditional/coordination mechanisms suited to the directory and business domain if supported by the server, but never assume a prior read establishes a multi-request LDAP transaction.

### 6.1. Preserving the Distinction Between `null`, "Not Sent", and "Remove Value"

In `PATCH` APIs, these three meanings usually differ:

| Field State | Possible API Meaning | Action to Decide Explicitly |
| --- | --- | --- |
| Absent | No change | Do not generate a modify operation |
| Valid value present | Replace with new value | Validate format, domain, schema before sending |
| Removal requested | Delete attribute | Forbid if `MUST` or if it violates business rules |

If you use a DTO where all fields are nullable, `null` is easily confused between "no change" and "delete." Express request intent explicitly; choosing PATCH semantics is the API's responsibility, not the LDAP schema's.

## 7. Handling Server Errors After Validation

An entry passing all Java-side checks can still fail on the LDAP server. Notable LDAP result codes:

| LDAP result code | Common Meaning | How to Handle |
| --- | --- | --- |
| `objectClassViolation` (65) | Violates object class/`MUST`/`MAY` constraints | Check profile, server schema, and written data; fix contract if incomplete |
| `constraintViolation` (19) | Violates a server-enforced constraint | Identify the specific constraint; do not assume format-only issues |
| `entryAlreadyExists` (68) | Target DN already exists | Handle creation conflict; do not rely on pre-write existence checks |
| `insufficientAccessRights` (50) | LDAP account lacks required privilege | Review ACLs and service account permissions |
| `noSuchObject` (32) | Target entry or required ancestor does not exist | Check DN, parent, base, and concurrent changes |

Spring LDAP translates JNDI/LDAP errors into Spring LDAP exceptions. The service or adapter layer should **classify errors by actual category**, instead of catching every exception and labeling it "invalid request":

- **Request/business contract errors**: can be returned to the caller with the violated field and rule.
- **Conflict errors**: respond per API policy, e.g., a conflict status for an existing DN.
- **Schema errors**: if caused by a bad request, clarify the fixable constraint; if caused by profile/configuration drift, investigate at the system level.
- **Connection, TLS, bind, or access errors**: route to appropriate operational handling without exposing sensitive directory details.

Logs should include error code, operation, correlation ID, and entry type, without logging passwords, secrets, or full personal attributes. Do not expose raw LDAP server messages directly to end users if doing so could reveal directory structure.

## 8. Testing Coordinated Validation Layers

### 8.1. Unit Test: Invalid Business Data Never Calls LDAP

This test uses Jakarta Bean Validation with a provider, JUnit 5, and Mockito. When syntax is valid but the email domain is wrong, verify `LdapTemplate` is never invoked:

```java
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

class DirectoryPersonServiceTest {
    @Test
    void validEmailSyntaxButWrongDomainNeverCallsLdap() {
        try (var factory =
                     Validation.buildDefaultValidatorFactory()) {
            Validator validator = factory.getValidator();
            LdapTemplate template = mock(LdapTemplate.class);
            var service =
                    new DirectoryPersonService(validator, template);

            assertThrows(IllegalArgumentException.class, () ->
                    service.create(new NewDirectoryPerson(
                            "alice", "Alice Nguyen", "Nguyen",
                            "alice@external.org", true)));

            verifyNoInteractions(template);
        }
    }
}
```

Add test cases with `mail=null` and `emailNotificationsEnabled=true` to verify cross-field rules. For `sn=""`, verify Bean Validation catches the error. These cases must **stop before I/O**.

> The code uses `ValidatorFactory` in a try-with-resources block when the Jakarta Validation/provider version implements `AutoCloseable`; when integrated into Spring, the framework normally manages the `Validator` bean rather than creating a factory per request.

### 8.2. Recommended Test Case Matrix

| Scenario | Expected in Application | Needs Server Test? |
| --- | --- | --- |
| `uid` contains a comma, `sn` missing | Rejected by Bean Validation, no LDAP call | No |
| `mail` valid syntax but outside corporate domain | Rejected by Business Validation | No |
| Notifications enabled without email | Rejected by Business Validation | No |
| Valid `uid/cn/sn`, no `mail`, notifications off | Passes local validation | Yes, when testing entry creation |
| Entry missing `sn`, validator intentionally bypassed via LDAP fixture | Server rejects due to `person` schema | Yes |
| Attribute not in object class/profile | Locally rejected by allowlist; server may reject by schema | Yes, for real schema |
| Concurrent creation of two entries with same DN | Both may pass local validation; one hits server conflict | Yes |
| Update removes `sn` | Should be blocked before I/O; server must preserve schema invariant | Yes |
| Service account lacks write permission | Local validation is insufficient | Yes, with a test account having matching ACLs |

### 8.3. What Should Integration Tests Verify?

Use a test LDAP server with schema and ACLs matching the target environment as needed. Test the path from `ContextSource` through `LdapTemplate`/`LdapClient` to the server:

1. Create a valid entry and read back `objectClass`, `cn`, `sn`, `uid`.
2. Bypass the application validator via a test fixture to confirm the server still rejects entries missing `MUST` attributes or violating value types/multiplicity.
3. Exercise business rules at the service layer to ensure they block I/O; do not make the server responsible for email domain policies.
4. Test duplicate DN creation, missing parent, read/write permissions, and concurrent modifications.
5. For extended schemas, compare the application profile against actual directory definitions and catch drift after upgrades.

## 9. Implementation Checklist

- [ ] Classify each constraint as **input**, **business**, or **LDAP schema**; assign the responsible layer.
- [ ] Use Bean Validation for format, `null`, and length; use service/domain validation for cross-field and contextual rules.
- [ ] Define an object class profile per entry type; account for inherited `MUST` and permitted attributes.
- [ ] Never allow requests to supply arbitrary `objectClass`, attribute names, or DNs; build LDAP components using dedicated APIs.
- [ ] Run all local checks before calling `LdapTemplate`, `LdapClient`, or ODM.
- [ ] For updates, evaluate the **post-change entry state**, preserving the distinction between no-op and attribute deletion.
- [ ] Never assume pre-write existence checks or schema caches eliminate concurrent contention.
- [ ] Protect sensitive information in exceptions, responses, and logs.
- [ ] Write unit tests verifying invalid inputs never call the server.
- [ ] Write integration tests against the test LDAP schema/ACLs; handle server-side errors appropriately.

**Key takeaway:** Bean Validation answers "does the data match the input contract?", business validation answers "does this action obey system rules?", and LDAP schema validation answers "does the entry fit the directory model?". In Spring LDAP, combining all three layers before and at request dispatch lets the application fail fast while still respecting the server as the final authority.
