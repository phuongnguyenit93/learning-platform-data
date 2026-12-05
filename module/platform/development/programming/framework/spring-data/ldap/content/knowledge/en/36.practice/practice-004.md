# Designing Dynamic Filters with Escaping and Scope Limits

In **Spring Data LDAP**, a Java application can use `LdapRepository` to query entries with fixed methods or use `LdapTemplate` when filter criteria vary per request. A user search feature typically accepts multiple optional criteria: surname, employee type, presence of an email address, or an excluded value. If LDAP filters are built by concatenating untrusted input strings, the application becomes vulnerable to **LDAP injection**, matching wrong entries, or unintentionally scanning an entire directory branch.

This **Practice** lab builds a production-style search feature: **dynamic filters with value escaping, restricted search base/scope, attribute allowlisting, and result verification**. You will combine the DN model, `objectClass`, schemas, AND/OR/NOT operators, `LdapTemplate`, bind privileges, TLS connections, and testing against an LDAP directory. This is a **read-only** query example; repository CRUD methods require separate authorization boundaries and must not be enabled merely because the interface supports search.

## 1. Objectives and Lab Requirements

Design an internal API `POST /directory/people/search` for HR. The API may only search `inetOrgPerson` entries under `ou=people,dc=example,dc=org`; it must never search inside `ou=service-accounts`, `ou=groups`, or other naming contexts.

Valid criteria:

1. **`surname`**: surname must equal the provided value, if given.
2. **`employeeTypes`**: employee type belongs to an allowed set of values; selected options are combined with **OR**.
3. **`requireMail`**: require the entry to have a `mail` attribute.
4. **`excludedMail`**: exclude entries whose email exactly equals a blocked value.

Top-level criteria are combined with **AND**. The application must also:

- Accept only pre-programmed field names and operators; never let clients submit raw LDAP filters or raw base DNs.
- Escape **values** used in equality filters according to LDAP syntax, including `*`, `(`, `)`, and `\`.
- Require at least one sufficiently narrow positive condition besides `objectClass`; disallow empty queries that return all users.
- Limit search scope, result count, execution time, and returned attributes.
- Use a read-only LDAP account over LDAPS or StartTLS with certificate verification; never log secrets or sensitive data.
- Write unit tests for filter logic and integration tests against a directory, including missing attributes and deliberate injection inputs.

**Expected outcome:** a Java class that accepts valid criteria, constructs a clearly structured filter, queries via `LdapTemplate`, and returns a compact DTO instead of full LDAP entries.

## 2. Preparing the Directory Tree and Test Data

Assume the LDAP server serves the naming context `dc=example,dc=org` with the following entries:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=u1001  → Nguyen / An   / staff      / an@example.org
│   ├── uid=u1002  → Nguyen / Binh / contractor / blocked@example.org
│   ├── uid=u1003  → Tran   / An   / staff      / an.tran@example.org
│   ├── uid=u1004  → Le     / Chi  / intern     / (no mail)
│   └── uid=u1005  → Nguyen / Dan  / staff      / (no mail)
├── ou=groups
│   └── cn=developers
└── ou=service-accounts
    └── cn=svc-reader
```

A sample entry in LDIF format:

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1001
cn: An Nguyen
sn: Nguyen
givenName: An
employeeType: staff
mail: an@example.org
```

The `inetOrgPerson` schema includes attributes such as `cn`, `sn`, `givenName`, `mail`, and `employeeType`; whether an attribute is mandatory or optional depends on the object classes and server schema. In this dataset, `sn` and `cn` are populated as required by `person`, while `mail` may be absent. `employeeType` values such as `staff`, `contractor`, and `intern` are **data conventions for this example**, not a standard enum applicable to every LDAP directory.

| UID | `sn` | `givenName` | `employeeType` | `mail` |
|---|---|---|---|---|
| `u1001` | Nguyen | An | staff | an@example.org |
| `u1002` | Nguyen | Binh | contractor | blocked@example.org |
| `u1003` | Tran | An | staff | an.tran@example.org |
| `u1004` | Le | Chi | intern | *None* |
| `u1005` | Nguyen | Dan | staff | *None* |

**Note:** this lab model assumes users sit **directly** under `ou=people`. Therefore, search scope **ONELEVEL** can be used for tighter restriction than SUBTREE. If a real directory contains nested sub-OUs, explicitly design the approved scope before changing it.

## 3. Inputs Must Be Business Structures, Not Raw Filters

A sample request:

```json
{
  "surname": "Nguyen",
  "employeeTypes": ["staff", "contractor"],
  "requireMail": true,
  "excludedMail": "blocked@example.org"
}
```

Reject a request like:

```json
{
  "baseDn": "dc=example,dc=org",
  "scope": "SUBTREE",
  "attribute": "userPassword",
  "filter": "(|(objectClass=*)(uid=*))",
  "resultLimit": 100000
}
```

The second request lets the caller control the **search subtree**, **attributes**, **filter**, and **result limit**. Even with a value-escaping API, letting the client supply a full filter destroys allowlist boundaries; escaping does not turn an arbitrary query language into a safe access policy.

In a secure design, the **server** decides:

| Component | Fixed / Controlled Value |
|---|---|
| LDAP endpoint | Approved server, connection protected by TLS |
| Context base | `dc=example,dc=org` |
| Search base | `ou=people`, relative to the context base |
| Scope | `ONELEVEL` matching the lab directory tree |
| Object class | `inetOrgPerson` |
| Filterable fields | `sn`, `employeeType`, `mail` |
| Operators | Equality, presence, AND, OR, and NOT per pre-programmed template |
| Returned attributes | `uid`, `cn`, `sn`, `mail` |
| Result count | Server-enforced limit, plus application-side check on actual returned count |

Input only provides **values** for those conditions. If the application supports multiple tenants/OUs, map the authenticated tenant to a base/endpoint via trusted configuration—never let end users supply arbitrary DNs to broaden searches.

## 4. Reviewing LDAP Filter Syntax: AND, OR, NOT, and Presence

LDAP filters follow their own syntax defined in RFC 4515:

| Meaning | Illustrative Filter |
|---|---|
| Surname is Nguyen | `(sn=Nguyen)` |
| Type is staff | `(employeeType=staff)` |
| Staff **or** contractor | `(|(employeeType=staff)(employeeType=contractor))` |
| Surname Nguyen **and** type staff | `(&(sn=Nguyen)(employeeType=staff))` |
| **Does not** have blocked email | `(!(mail=blocked@example.org))` |
| Has at least one mail value | `(mail=*)` |

For the sample request in Section 3, the logical filter is:

```ldap
(&(objectClass=inetOrgPerson)
  (sn=Nguyen)
  (|(employeeType=staff)(employeeType=contractor))
  (mail=*)
  (!(mail=blocked@example.org)))
```

On the wire, the filter must be **compact without decorative whitespace**:

```ldap
(&(objectClass=inetOrgPerson)(sn=Nguyen)(|(employeeType=staff)(employeeType=contractor))(mail=*)(!(mail=blocked@example.org)))
```

Step-by-step interpretation:

1. Entry must have `objectClass=inetOrgPerson`.
2. `sn=Nguyen`.
3. `employeeType=staff` **or** `contractor`.
4. Has `mail`.
5. `mail` must not equal `blocked@example.org`.

Given the sample data, only **`u1001`** satisfies all conditions. `u1002` is excluded by NOT email; `u1005` is excluded by mail presence; `u1003` and `u1004` do not match the surname.

**NOT is not equivalent to `!=` in SQL.** Under common LDAP evaluation semantics, an entry missing `mail` can still match the negated filter `(!(mail=blocked@example.org))`. When email presence is required, explicitly add `(mail=*)`. Test missing-attribute and ACL-hidden-attribute cases against the target directory.

## 5. Properly Escaping LDAP Filters

Structural characters inside **filter values** must be escaped according to LDAP rules instead of being concatenated directly. Common characters include:

| Character in value | RFC 4515 escaped representation |
|---|---|
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| Backslash | `\5c` |
| NUL byte | `\00` |

For example, suppose a caller submits `surname` as:

```text
Nguyen*)(uid=*)
```

**Unsafe** string concatenation:

```java
// DO NOT DO THIS: input can break the filter structure.
String filter = "(sn=" + userInput + ")";
```

The safe approach is to pass `userInput` as a **value** to a filter builder:

```java
import org.springframework.ldap.filter.EqualsFilter;

EqualsFilter safe = new EqualsFilter("sn", userInput);
String encoded = safe.encode();
```

Control characters in the value are escaped into literals; the input **cannot inject a new OR branch**. For the test value above, the condition becomes:

```ldap
(sn=Nguyen\2a\29\28uid=\2a\29)
```

In Spring LDAP, `EqualsFilter` and builder APIs such as `query().where("sn").is(userInput)` are appropriate choices for escaping **values**. Do not write a naive character-replacement helper and treat it as a complete filter parser, especially with Unicode or malformed data.

**Escaping does not replace validation:** you still need length limits, rejection of disallowed control characters, and strict field/operator allowlists. An exact-match search may accept `*` as a literal character; if you need **prefix/substring search**, design a dedicated operator with controlled wildcard placement instead of treating raw input as an LDAP pattern.

**DN escaping differs from filter escaping:** when building `uid=u1001,ou=people`, use `LdapNameBuilder` or a proper DN parser. Never accept a client-supplied string as a full DN or treat `EqualsFilter` as an RDN escaper.

## 6. Designing Search Criteria Types and Validation

Use **Java 17+** to declare immutable `record` types. The input structure contains only business criteria:

```java
import java.util.List;

public record PersonSearchCriteria(
        String surname,
        List<String> employeeTypes,
        boolean requireMail,
        String excludedMail
) {}
```

In a real application, this DTO can carry HTTP-layer validation annotations. However, **do not rely solely on validation annotations**: the service calling the directory must still validate inputs or accept only objects produced through a mandatory validator.

Recommended rules:

- `surname`: optional, max 80 characters, no control characters; `*` is accepted as literal data to verify escaping.
- `employeeTypes`: max 2 values, allowing only `staff` or `contractor` (no `intern` in this API); deduplicate entries.
- `requireMail`: boolean flag accepted by the API.
- `excludedMail`: optional, max 254 characters, no control characters. When present, also require `mail` presence to avoid returning entries without email.
- Must include **either `surname` or at least one valid `employeeTypes` entry**. A lone `requireMail=true` flag is not restrictive enough.
- Never accept arbitrary attribute names or operator types from the request. For future extensions, use enums/allowlists controlled in code.

**Why allow `*` in `surname` in this lab?** Because it provides an important test case proving escaping: `*` must be treated as literal data rather than turning an equality query into a presence or substring query.

## 7. Java Implementation: Building Dynamic Filters with `LdapTemplate`

The example below assumes an `LdapTemplate` configured with a **read-only bind account** and context base `dc=example,dc=org`. The code fixes the search base, scope, entry type, and attribute list. `EqualsFilter` handles value escaping; `AndFilter`, `OrFilter`, `NotFilter`, and `PresentFilter` express logical groupings.

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.NotFilter;
import org.springframework.ldap.filter.OrFilter;
import org.springframework.ldap.filter.PresentFilter;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class SafePersonDirectorySearch {
    private static final Set<String> ALLOWED_TYPES =
            Set.of("staff", "contractor");
    private static final int MAX_RESULTS = 50;

    private final LdapTemplate readLdapTemplate;

    public record Criteria(
            String surname,
            List<String> employeeTypes,
            boolean requireMail,
            String excludedMail
    ) {}

    public record PersonHit(
            String uid, String commonName, String surname, String mail
    ) {}

    public SafePersonDirectorySearch(LdapTemplate readLdapTemplate) {
        this.readLdapTemplate =
                Objects.requireNonNull(readLdapTemplate);
    }

    public List<PersonHit> search(Criteria criteria) {
        Objects.requireNonNull(criteria, "criteria");

        String surname = optionalText(criteria.surname(), 80);
        String excludedMail = optionalText(criteria.excludedMail(), 254);

        List<String> requestedTypes = criteria.employeeTypes() == null
                ? List.of()
                : criteria.employeeTypes();

        if (requestedTypes.size() > 2) {
            throw new IllegalArgumentException(
                    "Too many employeeTypes");
        }

        Set<String> types = new LinkedHashSet<>();
        for (String type : requestedTypes) {
            if (!ALLOWED_TYPES.contains(type)) {
                throw new IllegalArgumentException(
                        "Unsupported employeeType");
            }
            types.add(type);
        }

        // Avoid scanning the entire OU with only objectClass/presence.
        if (surname == null && types.isEmpty()) {
            throw new IllegalArgumentException(
                    "At least one positive search criterion is required");
        }

        AndFilter all = new AndFilter();
        all.and(new EqualsFilter("objectClass", "inetOrgPerson"));

        if (surname != null) {
            all.and(new EqualsFilter("sn", surname));
        }

        if (!types.isEmpty()) {
            OrFilter allowedTypes = new OrFilter();
            for (String type : types) {
                allowedTypes.or(new EqualsFilter("employeeType", type));
            }
            all.and(allowedTypes);
        }

        // Require mail to be present when negating by mail.
        if (criteria.requireMail() || excludedMail != null) {
            all.and(new PresentFilter("mail"));
        }
        if (excludedMail != null) {
            all.and(new NotFilter(
                    new EqualsFilter("mail", excludedMail)));
        }

        LdapQuery ldapQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .timeLimit(2000)
                .countLimit(MAX_RESULTS + 1)
                .attributes("uid", "cn", "sn", "mail")
                .filter(all);

        AttributesMapper<PersonHit> mapper = attrs ->
                new PersonHit(
                        text(attrs, "uid"),
                        text(attrs, "cn"),
                        text(attrs, "sn"),
                        text(attrs, "mail"));

        List<PersonHit> result =
                readLdapTemplate.search(ldapQuery, mapper);

        if (result.size() > MAX_RESULTS) {
            throw new IllegalStateException(
                    "Search exceeds the permitted result limit");
        }
        return result;
    }

    private static String optionalText(String raw, int maxLength) {
        if (raw == null || raw.isBlank()) {
            return null;
        }
        String value = raw.trim();
        if (value.length() > maxLength) {
            throw new IllegalArgumentException("Search value too long");
        }
        for (int i = 0; i < value.length(); i++) {
            if (Character.isISOControl(value.charAt(i))) {
                throw new IllegalArgumentException(
                        "Control character is not permitted");
            }
        }
        return value;
    }

    private static String text(Attributes attrs, String key)
            throws NamingException {
        Attribute value = attrs.get(key);
        return value == null ? null : (String) value.get();
    }
}
```

### Why Is This Solution Safer Than String Concatenation?

1. **No raw filters from clients**: `sn`, `employeeType`, and `mail` are fixed attribute names in code.
2. **Value-level escaping**: input is passed into `EqualsFilter` instead of being interpolated into a manually concatenated LDAP filter string.
3. **Explicit logical grouping**: the OR over `employeeType` sits inside a top-level AND; NOT negates only the `mail` equality check.
4. **No unbounded empty queries**: requires a positive criterion (`surname` or an approved employee type); `objectClass` alone is rejected.
5. **No client-controlled OU switching**: `base("ou=people")` is fixed relative to `LdapContextSource`.
6. **ONELEVEL**: searches only direct children under the OU, matching the lab data model instead of scanning the entire domain.
7. **Resource bounds**: enforces time limit, count limit, and result count validation; fetches only attributes needed for the DTO.
8. **No write methods**: the class holds only a read-only `LdapTemplate` and exposes no `bind`, `modifyAttributes`, `rename`, or `unbind` operations.

### Production Limitations Still to Address

`countLimit(MAX_RESULTS + 1)` sends a limit request to LDAP; **it does not guarantee every server will return 51 entries and stop quietly**. The directory may enforce a smaller server-side size limit or raise a size-limit exceeded error. Distinguish **complete results** from **truncated results**; never silently treat a truncated list as complete. For large datasets, implement paging via compatible LDAP controls and explicit pagination rules.

In the example code, `text(...)` assumes single-valued text attributes. Account for missing or multi-valued attributes per schema and ACLs; never assume every attribute is a single `String`. If search results inform authorization decisions, enforce consistency checks and stable identifiers rather than relying on display names.

## 8. Step-by-Step Request-to-Filter Conversion

Given the request:

```json
{
  "surname": "Nguyen",
  "employeeTypes": ["staff", "contractor"],
  "requireMail": true,
  "excludedMail": "blocked@example.org"
}
```

Filter construction steps:

| Step | Added Condition | Current Logical Group |
|---|---|---|
| 1 | `(objectClass=inetOrgPerson)` | Start AND |
| 2 | `(sn=Nguyen)` | AND entry type + surname |
| 3 | `(|(employeeType=staff)(employeeType=contractor))` | AND with **an OR group** |
| 4 | `(mail=*)` | Entries with email only |
| 5 | `(!(mail=blocked@example.org))` | Exclude blocked email |

Final filter:

```ldap
(&(objectClass=inetOrgPerson)(sn=Nguyen)(|(employeeType=staff)(employeeType=contractor))(mail=*)(!(mail=blocked@example.org)))
```

Expected result against the test dataset: only `uid=u1001,ou=people,dc=example,dc=org`.

**When `surname` is omitted:** the filter remains valid as long as `employeeTypes` is non-empty. However, omitting both `surname` and `employeeTypes` must be rejected **before sending any LDAP request**, even when `requireMail=true`.

**When `employeeTypes` has only one element:** the code still creates a single-branch OR group. Logically, a single-branch OR is equivalent to the condition itself; if you wish to simplify the representation, you can emit `EqualsFilter` directly. This does not change permissions.

## 9. Extending Dynamic Criteria Without Expanding Privileges Arbitrarily

When adding more searchable fields, never let clients pass attribute names directly:

```java
// Easy to abuse if attributeName is supplied by the client.
new EqualsFilter(attributeNameFromClient, valueFromClient);
```

Replace it with an enum and fixed mapping:

```java
enum AllowedField {
    SURNAME,
    GIVEN_NAME,
    EMPLOYEE_TYPE
}

static String ldapAttribute(AllowedField field) {
    return switch (field) {
        case SURNAME -> "sn";
        case GIVEN_NAME -> "givenName";
        case EMPLOYEE_TYPE -> "employeeType";
    };
}
```

Then validate permitted **field + operator** pairs, for example:

| Field | EQUALS | PRESENT | PREFIX | NOT |
|---|---|---|---|---|
| Surname `sn` | Yes | Not client-selectable | Policy-dependent | Policy-dependent |
| Given name `givenName` | Yes | Not client-selectable | Policy-dependent | No |
| Type `employeeType` | Allowlisted values only | No | No | No |
| Email `mail` | Approved workflows only | `requireMail` flag | No | Only paired with presence |
| `userPassword` | **No** | **No** | **No** | **No** |

If supporting prefix search, distinguish **application-appended wildcards** from `*` characters entered as literal data. Never concatenate `"(cn=" + input + "*)"`; use a filter builder API that supports wildcards safely and test with inputs containing `*`, `(`, `)`, `\`, and Unicode.

Do not invent an "arbitrary filter language" with unbounded nested parentheses. If a DSL is needed, enforce limits on **expression tree depth, OR branch count, value count, value length, and field types**, and bound query cost at input validation time.

## 10. DN, Base, Scope, and ACL: Four Distinct Boundaries

A properly escaped filter can still query too broadly if **base and scope** are left unrestricted. For example:

```text
Context base: dc=example,dc=org
Search base:  ou=people
Scope:        ONELEVEL
Actual tree:  uid=u1001,ou=people,dc=example,dc=org
```

In `LdapTemplate`, `query().base("ou=people")` specifies a base relative to the configured context base. If the context base changes to `ou=people,dc=example,dc=org`, adjust the relative search base accordingly; do not append `dc=example,dc=org` twice.

| Layer | What does it control? | If misconfigured |
|---|---|---|
| **Naming context / suffix** | Which data partition the server hosts | Searches may reach out-of-scope partitions or trigger referrals |
| **Context base** | Default root in the Spring LDAP client | Relative DNs are composed incorrectly |
| **Search base/scope** | Where search starts and how deep it descends | Returns too few or too many entries |
| **LDAP filter** | Entry/attribute conditions that must match | Broadens or filters out entries incorrectly |
| **Bind ACL** | Which entries/attributes the account may read | Even valid filters are denied or have attributes hidden |
| **Application authorization** | Which people the API caller is allowed to search | Leaks data even if the service account has read access |

Therefore, **scope restriction is more than just `base("ou=people")`**. You also need a read-only account with tight ACLs, the right endpoint, HTTPS on the API, and policies governing who the end user is permitted to look up.

If a person is moved from `ou=people` to `ou=contractors`, a ONELEVEL query on the old OU will no longer find the entry. **Do not conclude the account was deleted**, and do not broaden the search across the entire domain "just in case"; follow your authorization rules and authoritative data sources.

## 11. What Do Repository and ODM Provide?

Spring Data LDAP uses **Object–Directory Mapping** to map entries to Java objects. Sample entity:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "employeeType")
    private String employeeType;

    @Attribute(name = "mail")
    private String email;

    public DirectoryPerson() {}
    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }
    public String getEmployeeType() { return employeeType; }
    public void setEmployeeType(String employeeType) {
        this.employeeType = employeeType;
    }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

A simple repository can declare **fixed** queries:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findBySurname(String surname);

    List<DirectoryPerson> findBySurnameAndEmployeeType(
            String surname, String employeeType);
}
```

Query methods are derived from Java properties—for example, `surname` maps to LDAP attribute `sn`. However, with multiple **optional** criteria, variable-length OR groups, and NOT/presence rules, encoding every combination as a method name quickly becomes unmanageable. **`LdapTemplate` with a filter builder** is a better fit when building explicit structured condition trees with fixed bounds.

`@Entry` and `@Id` do not grant ACLs, create schemas, enforce scope for all queries, or replace input validation. Repositories also inherit CRUD methods; **never let a search REST controller invoke `save`/`delete`** from search inputs. Separate read-only contexts from read-write contexts if the application also handles provisioning.

## 12. Unit Testing Filter Trees and Validation

There are two testing levels:

1. **Unit tests for filters/validation:** verify filter construction, missing fields, length limits, special-character inputs, and AND/OR/NOT grouping without needing a directory.
2. **Integration tests:** run queries via `LdapTemplate` against an LDAP server with real schemas and ACLs to verify base, scope, results, errors, and protocol-level safety.

In unit tests, extract `Filter` creation into a helper like `buildFilter(criteria)`. Example testing equality value escaping:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.EqualsFilter;

class LdapFilterEscapingTest {
    @Test
    void escapesWildcardsAndParenthesesAsData() {
        String userInput = "Nguyen*)(uid=*)";
        String encoded = new EqualsFilter("sn", userInput).encode();

        // Escaping encodes * as hex bytes, leaving no raw wildcard.
        assertTrue(encoded.contains("\\2a"));
        assertTrue(encoded.contains("\\29"));
        assertTrue(encoded.contains("\\28"));
        assertFalse(encoded.contains(")(uid=*)"));
    }
}
```

This test **proves that the equality filter encoder escapes special characters**, but it does not prove that the server's base DN or ACLs are correct. For unit tests of `buildFilter`, assert the **group structure** produced from dynamic inputs and the cases that throw `IllegalArgumentException`.

Recommended cases to test:

| Input | Expected Outcome |
|---|---|
| `surname=Nguyen` | Contains equality condition `(sn=Nguyen)`, does not broaden OU |
| `employeeTypes=[staff,contractor]` | An OR group containing exactly two equality filters |
| `excludedMail` set | Contains both presence `(mail=*)` and NOT equality |
| `surname` containing `*` | Asterisk is escaped as literal data |
| `surname` containing `)(uid=*)` | Cannot inject new OR/presence conditions |
| `employeeTypes=[intern]` | Rejected by allowlist |
| `employeeTypes` with more than 2 values | Rejected before querying LDAP |
| Both `surname` and `employeeTypes` empty | Rejected, does not scan entire OU |
| Control character or overlong string | Rejected |
| Client sends `baseDn`/raw filter outside DTO | API layer rejects unknown fields or ignores them safely per contract |

## 13. Integration Testing Against an LDAP Directory

Mocking `LdapTemplate` is insufficient to catch wrong search scopes, LDAP permission issues, or matching-rule differences. Create a test directory containing `u1001`–`u1005` plus **entries outside the OU** to verify query boundaries.

| Scenario | Input Criteria | Expected Result |
|---|---|---|
| Full AND + OR + NOT | `Nguyen`, `staff/contractor`, `requireMail=true`, exclude blocked | Only `u1001` |
| Surname only | `surname=Nguyen`, empty types, no mail condition | `u1001`, `u1002`, `u1005` |
| Employee type only | `employeeTypes=[staff]` | `u1001`, `u1003`, `u1005` |
| Has email and excluded | `employeeTypes=[staff,contractor]`, require mail, exclude blocked | `u1001`, `u1003` |
| Missing mail | `surname=Nguyen`, `requireMail=true` | `u1001`, `u1002` |
| Injection payload | `surname=Nguyen*)(uid=*)` | Does not widen results to the whole OU |
| No positive selector | Only `requireMail=true` | Validation error, no LDAP search sent |
| Entry in child sub-OU | Entry `uid=child,ou=team,ou=people,...` | ONELEVEL does not return this entry |
| Entry outside OU | Entry under `ou=service-accounts` or `ou=groups` | Does not appear in results |
| Bind account lacks privileges | Read account blocked from certain attributes | Errors or restricted results per ACL, never self-escalates |
| TLS rejected | Invalid server certificate | Connection fails, never falls back to cleartext |
| Server size/time limit enforced | Add more entries than permitted | Never treats truncated output as a complete list |

**Important note on comparing results:** LDAP does not guarantee entry ordering unless sorting is explicitly requested. Tests should compare **sets of UIDs or DNs** rather than comparing list order.

If the test directory uses a different schema or matching rule from production, equality behavior, missing-attribute handling, and query limits may differ. In Active Directory, attributes like `sAMAccountName` and DN models like `CN=...` differ from `uid=...`; never copy mappings verbatim without checking the schema.

## 14. Performance and Operations for Dynamic Filters

Even when a filter is safe against injection, a query with too many OR branches or an overly broad base can overload the LDAP server. Things to measure:

- **Latency** (p50/p95/p99) of `LdapTemplate.search` and the overall API.
- **Actual LDAP search operations** at the server, including paged or follow-up searches if any.
- **Returned entry counts**, zero-result ratio, size/time-limit hits, and errors.
- **OR cardinality**, whether filtered attributes have suitable indexes, and payload size.
- **Connection/context counts**, pool wait times, bind/TLS handshakes, and timeouts.

For example, searching `(sn=Nguyen)` in an OU of a few thousand entries may be acceptable, yet not necessarily fast on every directory; verify actual indexes and matching rules for `sn`. If an API allows hundreds of OR branches, value escaping alone is not enough to bound query cost.

Never record `surname`, `mail`, full DNs, or raw filters in metric labels due to PII exposure and high cardinality. Log filter shapes like `surname+employeeType+excludeMail`, condition counts, durations, and error codes rather than raw values.

**Use LDAPS or StartTLS with certificate verification**; never disable TLS just for faster benchmarks. The search bind account should have minimal read ACLs on approved attributes only. When increasing pool limits or routing across multiple LDAP replicas, re-measure load and verify data boundaries.

## 15. Common Pitfalls and Fixes

| Pitfall | Consequence | Fix |
|---|---|---|
| Concatenating `"(sn=" + input + ")"` | LDAP injection or syntax errors on special characters | Use `EqualsFilter`/`LdapQueryBuilder` |
| Letting clients choose `attributeName` | Sensitive attributes can be queried | Enum/allowlist in code |
| Letting clients choose base DN | Searches outside permitted OUs/tenants | Map authenticated identity to approved base |
| Allowing `objectClass=*` as sole condition | Overly broad scans and data exposure | Require a specific positive criterion |
| Building an empty OR | Meaningless or server-invalid filter | Create OR only when elements exist |
| Joining `A OR B AND C` as strings | Wrong precedence/grouping | Use nested `AndFilter`/`OrFilter` |
| Using NOT while forgetting missing attributes | Returns entries lacking the attribute | Add `PresentFilter` when business rules require it |
| Ignoring size limits | Truncated results treated as complete | Set limits and handle completeness/paging |
| Using an admin account for searches | Exposes extra attributes/entries unnecessarily | Read-only account with least-privilege ACLs |
| Using `SUBTREE` "just to be safe" | Searches wider than the intended OU | Match scope to directory tree and business contract |
| Treating `uid` as forest-wide unique key | Confuses entries across OUs/naming contexts | Define DN/identity scope and stable linkage keys |
| Relying only on unit tests | Misses ACL, TLS, and schema bugs | Add integration tests against a directory |

## 16. Advanced Exercises for Learners

Extend the feature to support **optional `givenName`** without altering access boundaries:

1. Allow equality matching on `givenName` inside `ou=people` only; do not allow arbitrary substring matching.
2. When both `surname` and `givenName` are provided, combine them with AND; if business rules ask for "either one", build a dedicated OR group **and document the expected structure explicitly**.
3. Add a unit test with `givenName = "An)(objectClass=*)"` to verify the value is escaped and cannot inject a new condition.
4. Add an entry inside a child sub-OU to verify ONELEVEL remains unchanged during filter extensions.
5. Preserve result count/timeout limits, response attribute allowlists, read-only bind account, and ACL checks.

**Authorization scenario:** if user A may only view employees in unit A and user B in unit B, describe how to map the authenticated unit to the appropriate base DN and account/ACL. Do not solve this by letting clients send arbitrary `baseDn` or `filter` values.

**Performance scenario:** if the product team wants to support searching 500 `employeeType` values via OR, propose revised limits and search UX based on indexes, size limits, server cost, paging, and business priorities. Never treat "the values are escaped" as sufficient justification for unbounded filters.

## 17. Completion Checklist

A complete solution for this lab must satisfy:

- [ ] Clear **input contract** specifying allowed fields and operators.
- [ ] **Validation for length, counts, enum values, and minimum criteria** before calling LDAP.
- [ ] Uses **`EqualsFilter` or LDAP builders** for value escaping; never concatenates raw LDAP filters.
- [ ] Expresses **AND/OR/NOT/presence** via filter trees and tests parenthesized grouping.
- [ ] Fixed **base DN, ONELEVEL scope, objectClass, and returned attribute list**.
- [ ] Uses a **read-only bind account**, minimal ACLs, and LDAPS/StartTLS with valid certificates.
- [ ] Sets **count/time limits**, detects truncation, and never returns incomplete data as a full result set.
- [ ] Maps only to a **minimal DTO**, leaking no passwords/secrets or unapproved attributes.
- [ ] Includes **unit tests for escaping/validation** and **integration tests** for base, scope, ACLs, schema, and results.
- [ ] Includes appropriate metrics and logs for performance monitoring without placing PII in logs or labels.

**Conclusion:** secure dynamic filtering in Spring Data LDAP requires **value escaping**, **query structure allowlisting**, **directory scope limits**, and **real permission enforcement on the LDAP server** together. `LdapTemplate` with `AndFilter`, `OrFilter`, `NotFilter`, and `PresentFilter` builds structured filters; repositories and ODM map hierarchical entries to Java objects. Only by testing both filter logic and a real directory can an application offer flexible search without widening access or overloading LDAP.
