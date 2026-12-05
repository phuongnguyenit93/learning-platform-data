# Validating DNs and Attributes Before Calling the Server

When an application uses **Spring LDAP** to create, modify, search, or delete entries, input data typically passes through multiple layers: the HTTP request, business logic, `LdapTemplate`/`LdapClient`, and finally the LDAP server. If the application sends an unvalidated DN (Distinguished Name) string or attribute set directly, input errors turn into hard-to-diagnose LDAP errors; even worse, improper string concatenation can direct an operation toward an entry outside the intended scope.

This article belongs to the **Validation** topic and focuses on the question: **what should be validated on the application side before making any call to the server?** Examples use Java 17+, Spring LDAP, and a hypothetical directory tree with base DN `dc=example,dc=org`. All naming, length, or attribute rules illustrated here are **sample application policies**; in real implementations, verify them against the schema and policies of the directory in use.

## 1. Distinguishing Input Validation from LDAP Server Validation

Suppose an application exposes an API to create a user with the following payload:

```json
{
  "uid": "alice",
  "cn": "Alice Nguyen",
  "sn": "Nguyen"
}
```

The application intends to create an entry corresponding to the full DN `uid=alice,ou=people,dc=example,dc=org`, using the `inetOrgPerson` object class.

There are three groups of concerns to separate:

| Validation Layer | Question to Answer | Examples |
| --- | --- | --- |
| **Input values** | Are fields missing, exceeding limits, or containing characters disallowed by application policy? | Empty `uid`, `cn` too long, control characters in `sn` |
| **DN and operation scope** | Does the DN have valid syntax, the expected RDN, and reside within an allowed branch? | Only create users under `ou=people`, disallow choosing `ou=admins` |
| **Attributes and expected schema** | Are attribute names permitted, values of the right type/multiplicity, and required attributes present? | `inetOrgPerson` requires `cn`, `sn`; reject client-supplied `objectClass` |

The application side only **validates early** the constraints it already knows. The LDAP server remains the final authority on schema, access control (ACL), existence of the parent entry, uniqueness under concurrent requests, and directory-specific rules. Therefore, input passing local validation **does not guarantee** the LDAP operation will succeed.

## 2. Validating DNs: Structure, Escaping, and Branch Boundaries

### 2.1. A DN Is Not a Regular Path String

A DN is composed of **Relative Distinguished Names (RDNs)**, for example:

```text
uid=alice,ou=people,dc=example,dc=org
└─ user RDN ──────┘ └─ org unit ─────┘ └─ base DN ─┘
```

In this example:

- `uid=alice` is the RDN of the user entry.
- `ou=people` is the parent branch where the application is allowed to manage users.
- `dc=example,dc=org` is the directory's base DN.

Commas, plus signs, equals signs, and several other characters carry syntactic meaning in a DN. **Do not concatenate user-supplied values into a DN using string concatenation.**

```java
// Avoid: the uid value becomes part of the DN syntax.
String dn = "uid=" + uidFromRequest + ",ou=people";
```

For instance, if `uidFromRequest` is `alice,ou=admins`, string concatenation changes the number of RDNs. Do not try to solve this manually with `replace(",", "\\,")`: DN escaping rules cover many cases, including plus signs, leading/trailing spaces, and other special characters.

Use Spring LDAP's name-building API instead:

```java
import javax.naming.ldap.LdapName;
import org.springframework.ldap.support.LdapNameBuilder;

LdapName relativeDn = LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", uidFromRequest)
        .build();
```

`LdapNameBuilder` handles each RDN's value according to DN syntax; if there is a comma in the `uid` *value*, that comma is represented as data within the same RDN rather than becoming a boundary for a new RDN. **Proper escaping** is still distinct from **being allowed by business rules**: the application can still forbid commas in `uid` via its own rule.

> **Note on base DN:** If `ContextSource` is already configured with `base=dc=example,dc=org`, the DN passed to standard `LdapTemplate` operations is a DN **relative to the base**, such as `uid=alice,ou=people`. Do not append `dc=example,dc=org` again, as that can duplicate the path or target the wrong scope.

### 2.2. When Accepting a Full DN: Parse and Then Verify the Branch

Some APIs allow an administrator to provide a full DN. In this case, both syntax and scope must be checked. For example, the application only permits operations on entries with **a single `uid` RDN directly under** `ou=people,dc=example,dc=org`:

```java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;
import java.util.regex.Pattern;

public final class DnPolicy {
    private static final Pattern UID =
            Pattern.compile("[A-Za-z0-9._-]{1,64}");

    public static LdapName requirePersonDn(String rawDn)
            throws InvalidNameException {
        if (rawDn == null || rawDn.isBlank()) {
            throw new IllegalArgumentException("DN must not be empty");
        }

        LdapName dn = new LdapName(rawDn); // Validate DN syntax.
        LdapName branch =
                new LdapName("ou=people,dc=example,dc=org");

        // For LdapName, startsWith matches the RDNs from the root side of the DN.
        if (!dn.startsWith(branch) || dn.size() != branch.size() + 1) {
            throw new IllegalArgumentException(
                    "DN must be a user directly under ou=people");
        }

        Rdn leaf = dn.getRdn(dn.size() - 1);
        if (leaf.size() != 1
                || !leaf.getType().equalsIgnoreCase("uid")
                || !(leaf.getValue() instanceof String uid)
                || !UID.matcher(uid).matches()) {
            throw new IllegalArgumentException("Invalid uid RDN");
        }

        return dn;
    }
}
```

The `startsWith(branch)` check uses **parsed DN components**, not `String.startsWith`. Checking `size()` is also necessary when only direct child entries are allowed: a DN in a deeper branch still lies within the same subtree but violates this rule. `leaf.size() == 1` rejects multi-valued RDNs if the API does not support them.

For a client-supplied DN, even after successful verification, the application must still properly convert it to a DN relative to `ContextSource` before calling `LdapTemplate`; **do not mix absolute and relative DNs**. In typical user-creation APIs, a simpler and safer approach is to **not accept arbitrary DNs**, accepting only `uid` and constructing the DN from a fixed branch.

### 2.3. Do Not Confuse DN Escaping with LDAP Filter Escaping

DNs and search filters have different syntaxes:

| Context | Example | How to Handle |
| --- | --- | --- |
| DN/RDN | `uid=<value>,ou=people` | Use `LdapNameBuilder` or `Rdn` |
| Search filter | `(uid=<value>)` | Use `LdapQueryBuilder` or a filter builder that escapes values |
| Attribute/filter field name | `uid`, `mail` | Pick from an allowlist; do not accept arbitrary field names |

Example of searching with Spring LDAP:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;
import org.springframework.ldap.core.AttributesMapper;
import java.util.List;

List<String> names = ldapTemplate.search(
        query().base("ou=people").where("uid").is(uidFromRequest),
        (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get()
);
```

Here `ou=people` and `uid` are structural parts controlled by the application; `uidFromRequest` is passed as a **value** to the filter builder. Do not concatenate `"(uid=" + uidFromRequest + ")"` and send the raw string. A value requiring filter escaping **cannot** use DN escaping as a substitute.

## 3. Validating Attributes Before Writing an Entry

### 3.1. Distinguishing Server/Schema-Defined Attributes from Business Data

In LDAP, an entry carries one or more `objectClass` values; the schema associates object classes with **required** (MUST) and **allowed** (MAY) attributes. A common example with `inetOrgPerson`:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
```

With the object class chain above, `cn` and `sn` are required attributes inherited from `person`. `uid` is not a MUST attribute of `inetOrgPerson`, but **the sample application explicitly requires `uid`** to identify the entry via its RDN. Real directories may add schemas, length limits, other attributes, or custom validation rules.

Before creating an entry, you should check:

1. **Allowlist:** Only accept attributes the API is designed to modify (e.g., `cn`, `sn`, `mail`); do not directly accept a `Map<String, Object>` and turn all keys into LDAP attributes.
2. **Required attributes:** `cn` and `sn` have values; `uid` satisfies the system's naming policy.
3. **Format and length:** Reject `null`, blank strings, data exceeding defined limits, and inappropriate control characters. For `mail`, apply dedicated email validation if required by the API.
4. **Value multiplicity:** Respect single-valued vs. multi-valued attributes per the specific schema; do not arbitrarily concatenate multiple values into one string.
5. **DN–attribute relationship:** The `uid` value used to construct the RDN must match the `uid` stored in the entry.
6. **Sensitive or server-managed attributes:** Do not allow requests to directly write `objectClass`, `userPassword`, `entryUUID`, `createTimestamp`, or `memberOf` unless the API has an explicit purpose and workflow for them.

Some attribute names are case-insensitive; additionally, LDAP supports describing attributes by name or OID and may include options. Therefore, a regex checking *name syntax* is insufficient for write authorization. For client input, a **business-level allowlist** is more effective. `BasicAttributes(true)` enables case-insensitive attribute name lookup in the Java structure, but does not replace the LDAP server's schema validation.

### 3.2. Preparing the DN and Attributes Once Before the LDAP Call

The following example creates a user entry. `NewPerson` is the input data type; its fields are validated and transformed into **a prepared dataset** before executing `bind`.

```java
import java.util.regex.Pattern;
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

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record NewPerson(String uid, String cn, String sn) {}

    private record PreparedPerson(LdapName dn, Attributes attributes) {}

    public void create(NewPerson input) {
        PreparedPerson prepared = prepare(input); // No LDAP call yet.
        ldapTemplate.bind(
                prepared.dn(), null, prepared.attributes()); // Single LDAP call.
    }

    private static PreparedPerson prepare(NewPerson input) {
        if (input == null) {
            throw new IllegalArgumentException("Missing user information");
        }
        if (input.uid() == null || !UID.matcher(input.uid()).matches()) {
            throw new IllegalArgumentException(
                    "uid must be 1-64 characters and contain only A-Z, a-z, 0-9, . _ -");
        }
        requireText(input.cn(), "cn", 128);
        requireText(input.sn(), "sn", 128);

        // Fixed branch, DN relative to the ContextSource base.
        LdapName dn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", input.uid())
                .build();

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
        return new PreparedPerson(dn, attrs);
    }

    private static void requireText(String value, String name, int maxLength) {
        if (value == null || value.isBlank() || value.length() > maxLength) {
            throw new IllegalArgumentException(name + " is blank or too long");
        }
        if (value.codePoints().anyMatch(Character::isISOControl)) {
            throw new IllegalArgumentException(
                    name + " contains control characters");
        }
    }
}
```

Notable points in this design:

- `prepare` performs no I/O; if validation fails, `ldapTemplate.bind` **is not called**.
- `uid` is used only as the RDN **value**; `ou=people` is a branch defined in code. The regex check is a naming policy for the sample application, not a universal LDAP requirement.
- Attributes are built from explicitly typed fields; clients cannot inject unexpected attribute names or object classes.
- `cn` and `sn` are passed as **attribute values**. They do not need to be escaped for DN or search filter syntax, because they are not embedded in a DN/filter here.
- `objectClass` is assigned by the application according to the chosen entry type. The server schema can still reject the entry if its structure or content fails real directory requirements.

If the API uses **`LdapClient`** instead of `LdapTemplate`, the `prepare` steps remain unchanged: validation belongs at the application boundary before passing the DN and attributes into the client call. Only the adapter executing the LDAP operation needs to change.

## 4. Validation Rules by Operation

| Operation | Checks Before Sending to LDAP | Parts Still Verified by the Server |
| --- | --- | --- |
| **Create entry** | DN under allowed branch; expected RDN type; required fields populated; object classes and attributes match allowed template | Parent entry exists; name not taken; schema, ACLs, and server constraints |
| **Modify attributes** | Valid target DN; update only allowlisted attributes; valid format and value multiplicity; no out-of-band modification of special fields | Entry exists; write permission; schema and concurrency checks |
| **Rename/move DN** | New RDN built from components; validate source/target branches; check rename policy and impact on naming attribute | `modDN` permission, target parent, name collisions, and `deleteOldRdn` behavior |
| **Search** | Fixed or allowlisted search base; filter built via escaping API; query scope, size, and time limits | Read permission, query limits, actual results, and aliases/referrals |
| **Delete entry** | DN in allowed subtree and entry type; business confirmation if needed | Delete permission, entry existence, server deletion constraints |

Note: a **syntactically valid** DN does not mean a **permitted** DN. For example, `uid=bob,ou=admins,dc=example,dc=org` may be valid LDAP syntax but must be rejected if the API is only allowed to operate under `ou=people`.

## 5. Error Handling and Testing Before Connection

### 5.1. Two Error Categories to Separate Clearly

**Local validation errors** can return specific messages immediately at the API boundary:

- `uid` is empty or contains characters outside policy.
- `cn`/`sn` is missing, too long, or contains control characters.
- DN parses cleanly but lies outside the subtree the application is authorized to use.
- Request attempts to write an attribute not supported by the API.

**Errors originating from the LDAP server** can still occur after validation: entry already exists, schema violation, insufficient privileges, non-existent parent DN, connection failure, or another concurrent modification. Avoid turning every server error into an "invalid input" message. At the API layer, classify handleable business errors, log with error codes and a correlation ID, and avoid logging passwords, secrets, or full personal data.

### 5.2. Unit Tests Must Verify No Network Calls on Invalid Input

With JUnit 5 and Mockito, you can test the most important property: **validation must stop before I/O**.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;

class PersonDirectoryServiceTest {
    @Test
    void invalidUidNeverCallsLdap() {
        LdapTemplate template = mock(LdapTemplate.class);
        PersonDirectoryService service =
                new PersonDirectoryService(template);

        assertThrows(IllegalArgumentException.class, () ->
                service.create(
                    new PersonDirectoryService.NewPerson(
                        "alice,ou=admins", "Alice", "Nguyen")
                )
        );

        verifyNoInteractions(template);
    }

    @Test
    void missingRequiredAttributeNeverCallsLdap() {
        LdapTemplate template = mock(LdapTemplate.class);
        PersonDirectoryService service =
                new PersonDirectoryService(template);

        assertThrows(IllegalArgumentException.class, () ->
                service.create(
                    new PersonDirectoryService.NewPerson(
                        "alice", "Alice", "")
                )
        );

        verifyNoInteractions(template);
    }
}
```

Alongside unit tests, you should have **integration tests** against a dedicated test directory to verify that the server accepts actual object classes/attributes, rejects schema violations, and properly enforces service account permissions. Test data must be isolated from production directories.

### 5.3. Minimum Test Case Matrix

| Input / Scenario | Expected Outcome |
| --- | --- |
| `uid=alice`, `cn=Alice Nguyen`, `sn=Nguyen` | Builds expected relative DN `uid=alice,ou=people` and sends expected attributes |
| `uid` empty or contains a comma | Rejected by example `uid` policy, no LDAP call made |
| `cn` is blank or contains a newline | Rejected before constructing attributes |
| Full DN located under `ou=admins` | Fails subtree check |
| DN has extra `ou=team` level under `ou=people` | Rejected if API only allows direct child entries |
| Client requests modifying `objectClass` or `entryUUID` | Rejected by API allowlist |
| Two concurrent requests creating the same `uid` | Local validation may pass for both; server resolves conflict and application handles error |
| Attribute valid in Java but missing server-required schema | Server rejects; integration test catches it and helps refine policy |

## 6. Pre-Call Checklist for `LdapTemplate` or `LdapClient`

- [ ] Determined whether the operation accepts a **DN or only RDN values**; prefer building DNs from a fixed branch.
- [ ] DNs are built/parsed using dedicated LDAP APIs, without manual string concatenation.
- [ ] DN lies within the allowed subtree and meets business depth and RDN type rules.
- [ ] Distinguished **full DN** from **DN relative to the `ContextSource` base**.
- [ ] Validated required fields, lengths, data types, and application limits.
- [ ] Attributes are built via an allowlist; requests cannot define arbitrary field names, object classes, or server-managed attributes.
- [ ] Naming value in the DN matches the corresponding attribute.
- [ ] Search filters are constructed with a value-escaping API; field names and search base are controlled by the application.
- [ ] Validation errors are caught **before** I/O; verified with unit tests.
- [ ] Schema, ACLs, duplicate DNs, and concurrency errors are tested against a test LDAP server.

**Core principle:** The application is responsible for enforcing input contracts and operation scope; Spring LDAP helps construct syntactically valid DNs and filters; the LDAP server enforces schema, permissions, and actual directory state. Combining all three layers makes entry operations easier to control, easier to test, and less prone to targeting the wrong object.
