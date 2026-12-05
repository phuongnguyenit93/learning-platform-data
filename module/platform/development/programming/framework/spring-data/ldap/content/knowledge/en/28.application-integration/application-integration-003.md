# Validating Input Before Building LDAP DNs or Filters

In a **Spring Data LDAP** application, data arriving from HTTP requests, import files, message queues, or external systems often becomes an **LDAP attribute value**, part of a **Distinguished Name (DN)**, or a **search filter** condition. If the application accepts raw external strings and passes them straight into LDAP calls, incorrect lookups, invalid data writes, or unintended filter structures can occur.

A reliable integration flow must **validate input before building DNs or filters**. Validation here covers checking data types, required fields, length, format, intentional normalization, allowed field/branch lists, and authorization checks. After this step, the code must still use DN/filter builder APIs **with context-appropriate escaping**. Validation and escaping solve two distinct problems.

This lesson illustrates this workflow using Spring LDAP `LdapTemplate` and explains how to apply the same principles with Spring Data LDAP repositories, ODM, schemas, and CRUD operations.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify which input fields can become an RDN, DN, attribute name, filter value, or search scope.
- Distinguish **validation**, **normalization**, **encoding/escaping**, **authorization**, and directory-side schema checks.
- Design separate input policies for `uid`, display names, and search terms; avoid forcing a single regex onto every data type.
- Build DNs using `LdapNameBuilder` and filters using `LdapQueryBuilder`/`EqualsFilter` after validating input.
- Control structural elements such as base DN, attribute names, `objectClass`, and search scope via allowlists or fixed values.
- Return clear errors without leaking sensitive details; test special characters, Unicode, invalid data, and access control.

## 2. Data Flow from Request to Directory

Suppose an API has two operations:

1. Read a user with identifier `uid=alice` under `ou=people`.
2. Search users by `uid` or `cn` under the people branch, returning identifier and name for display.

With `spring.ldap.base=dc=example,dc=com`, Alice's full DN is:

```text
uid=alice,ou=people,dc=example,dc=com
```

The request may contain a user ID, a name entered in a search box, or a search field selection. There is **no business reason** for a client to modify `ou=people`, `dc=example,dc=com`, `objectClass`, or supply a complete LDAP filter expression.

```mermaid
flowchart TD
    A["HTTP / message / import: external data"] --> B["Parse request and determine business intent"]
    B --> C["Validation: required, type, length, format"]
    C --> D["Intentional normalization"]
    D --> E["Field and branch allowlist; authorization check"]
    E --> F{"Target usage"}
    F --> G["DN: LdapNameBuilder with fixed RDN type"]
    F --> H["Filter: QueryBuilder / EqualsFilter"]
    G --> I["LdapTemplate or repository"]
    H --> I
    I --> J["Directory checks schema, ACLs, and data"]
```

| Component | Who Decides? | Example |
| --- | --- | --- |
| Search value | User input, validated by application | `alice`, `Nguyễn` |
| Searchable field type | Application defines allowlist | `uid`, `cn` |
| RDN type | Application decides per domain | `uid` |
| Base DN | Trusted configuration/business logic | `ou=people` |
| Search scope | Application decides per requirement | `ONELEVEL` or `SUBTREE` |
| `objectClass` on entry creation | Entity/schema and application decide | `inetOrgPerson` |
| Read/write permissions | Application and directory ACLs | Users can only view permitted branches |

The goal is to keep **input data** separate from **LDAP operation structure**.

## 3. Five Non-Interchangeable Control Layers

| Control Layer | Question to Answer | Example |
| --- | --- | --- |
| **Validation** | Is the value valid according to API/business rules? | `uid` is 1–64 characters long and uses allowed characters. |
| **Normalization** | Should input representation be standardized? | Normalize Unicode strings to NFC per API contract. |
| **Encoding/escaping** | Could data characters be interpreted as LDAP syntax? | Escape commas in RDNs; escape `*` in equality filters. |
| **Authorization** | Is the caller permitted to access or edit this entry? | Block regular users from editing admin branches. |
| **Server-side schema/ACL** | Does the directory allow the entry, attributes, and operation? | `inetOrgPerson` requires `cn`, `sn`; ACL allows writing to the target branch. |

For example, a regex restricting `uid` to alphanumerics can block many special characters, but **a regex does not replace `LdapNameBuilder`** when another field permits commas. Conversely, a syntactically escaped DN can still point to a DN that is **unauthorized to access**. A user allowed to read Alice is not automatically allowed to read every entry under `ou=admins`.

With Spring Data LDAP, `@Entry` and `@Attribute` describe Java ↔ LDAP mapping, but **do not replace** request validation, business permissions, or server-side schema requirements.

## 4. Setting Validation Rules by Data Type

Input values have different characteristics. Do not apply a single `String.trim()` or "alphanumeric-only" regex to every field:

| Data | Recommended Rule | Rationale |
| --- | --- | --- |
| `uid` as system-managed account ID | Required, bounded length, fixed character set; whitespace may be forbidden. | Stable identifier used as RDN and for lookup. |
| `cn` as display name | Required on entry creation; allow Unicode, spaces, and valid punctuation. | Real names may include Vietnamese diacritics, commas, apostrophes. |
| `sn` as family name | Required if entry schema mandates it; reasonable length limit. | `person`/`inetOrgPerson` typically require `cn` and `sn`. |
| Search keyword | Required or optional per API; bounded length; check control characters. | Prevent empty queries or oversized inputs. |
| Search field | Accept only published options. | Prevent clients from querying sensitive attributes. |
| DN or search base | Prefer building from trusted parts; if accepting full DN, parse/check branch. | Prevent wrong-tree access and syntax errors. |

The length numbers and character sets below are **illustrative policies**, not mandatory LDAP protocol limits. Applications should pick limits fitting their directory, schema, business rules, and real data.

### 4.1. Do Not Normalize Data Unconditionally

- `trim()`, `strip()`, or lowercasing can **change an identifier** if the system distinguishes whitespace or case.
- For ASCII `uid` values, the example below **rejects** whitespace instead of silently altering it into a different ID.
- For Unicode names, NFC normalization can unify representation, provided this choice is documented in the API contract and consistent with legacy data.
- Never strip Vietnamese diacritics to "sanitize" user names. LDAP matching also depends on each attribute's matching rule.
- Escaping **does not** modify or normalize business values. It only ensures values are represented safely inside DNs or filters.

## 5. Writing a Reusable Input Validation Class

The following Java example uses standard JDK types to keep validation decoupled from Spring LDAP:

```java
package com.example.directory;

import java.text.Normalizer;
import java.util.regex.Pattern;

public final class DirectoryInputs {
    // Illustrative rule specific to this application's account identifier.
    private static final Pattern UID_PATTERN =
            Pattern.compile("[A-Za-z0-9._-]{1,64}");

    private DirectoryInputs() {
    }

    public static String requireUid(String uid) {
        if (uid == null || !UID_PATTERN.matcher(uid).matches()) {
            throw new IllegalArgumentException(
                    "Invalid account identifier format");
        }
        return uid;
    }

    public static String requirePersonName(String rawName) {
        return requireText(rawName, 1, 120, "Name");
    }

    public static String requireSearchTerm(String rawTerm) {
        return requireText(rawTerm, 2, 80, "Keyword");
    }

    private static String requireText(
            String raw, int minCodePoints, int maxCodePoints, String label) {
        if (raw == null) {
            throw new IllegalArgumentException(label + " must not be missing");
        }

        // Intentional API normalization; do not trim whitespace automatically.
        String value = Normalizer.normalize(raw, Normalizer.Form.NFC);
        int codePoints = value.codePointCount(0, value.length());

        if (value.isBlank()
                || codePoints < minCodePoints
                || codePoints > maxCodePoints) {
            throw new IllegalArgumentException(
                    label + " does not meet length requirements");
        }

        for (int offset = 0; offset < value.length();) {
            int cp = value.codePointAt(offset);
            if (Character.isISOControl(cp)) {
                throw new IllegalArgumentException(
                        label + " contains control characters");
            }
            offset += Character.charCount(cp);
        }
        return value;
    }
}
```

**Key points to note:**

1. `UID_PATTERN` allows `uid=alice_01` while rejecting strings with commas or spaces under the **API's specific rule**. If the system supports Unicode UIDs, use a different rule.
2. `requirePersonName` and `requireSearchTerm` allow punctuation and Unicode. Characters like `*` or `,` are **not automatically malicious data**; they still must be escaped when placed into a filter or DN.
3. `codePointCount` counts Unicode code points rather than Java UTF-16 code units. If UTF-8 byte length or grapheme cluster limits are needed, add checks matching the API/directory contract.
4. Rejecting control characters is an application input policy. It does not replace encoding APIs and does not guarantee every Unicode character fits every LDAP schema.
5. In production systems, standardize error message formats so the HTTP/API layer can report invalid fields without disclosing internal directory details.

## 6. Allowlisting Attribute Names and Search Branches

Let clients pick a **business concept** and map it to an LDAP attribute defined in code. For example, users may only search by `userId` or `displayName`:

```java
package com.example.directory;

public enum SearchField {
    USER_ID("uid"),
    DISPLAY_NAME("cn");

    private final String ldapAttribute;

    SearchField(String ldapAttribute) {
        this.ldapAttribute = ldapAttribute;
    }

    public String ldapAttribute() {
        return ldapAttribute;
    }

    public static SearchField fromApiValue(String value) {
        if ("userId".equals(value)) {
            return USER_ID;
        }
        if ("displayName".equals(value)) {
            return DISPLAY_NAME;
        }
        throw new IllegalArgumentException(
                "Unsupported search field");
    }
}
```

When a client sends `field=displayName`, the application resolves `SearchField.DISPLAY_NAME` and uses the LDAP attribute `cn`. Clients **must never supply** arbitrary attribute names, filters like `(|(uid=*)(cn=*))`, or bases like `ou=admins`.

Similarly, if the application has multiple user branches such as `ou=employees` and `ou=partners`, expose an allowlist of branch codes and map them to fixed DNs after checking roles. Never take user-supplied `base`, `scope`, or `objectClass` strings assuming filter value escaping protects those components.

## 7. After Validation: Building DNs with `LdapNameBuilder`

In LDAP, a DN consists of comma-separated **Relative Distinguished Names (RDNs)**. A typical DN:

```text
uid=alice,ou=people,dc=example,dc=com
```

If `spring.ldap.base=dc=example,dc=com`, the DN argument normally passed to `LdapTemplate` is a **relative** name:

```text
uid=alice,ou=people
```

Example building a DN after validating `uid`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = DirectoryInputs.requireUid(uidFromRequest);

Name relativeDn = LdapNameBuilder.newInstance()
        .add("ou", "people")  // Trusted branch decided by the application.
        .add("uid", uid)      // Validated value.
        .build();
```

Using a builder is mandatory because **RDN values have their own escaping syntax** under RFC 4514. For instance, an actual `cn` value of `Doe, Jane` must be represented as `cn=Doe\, Jane`; concatenating `"cn=" + userInput + ",ou=people"` lets the comma be interpreted as an RDN boundary.

The `uid` validator above rejects commas per product policy. Nevertheless, still use `LdapNameBuilder` to **maintain separation between attribute types and values** rather than assuming a regex will never widen as business needs grow.

### 7.1. Do Not Append the Base Multiple Times

If `ContextSource` already uses base `dc=example,dc=com`, do not append that suffix to `relativeDn` and pass it to an `LdapTemplate` with the same base. Duplicating the base causes lookups or writes to target the wrong location.

### 7.2. When an API Must Accept a Full DN

Some administrative tools may accept a complete DN. In that case, you cannot escape the **entire DN** as if it were a single RDN value. You must **parse it structurally**, compare it against an allowed parent, and validate the leaf RDN:

```java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public static LdapName checkedFullPersonDn(String suppliedDn)
        throws InvalidNameException {
    if (suppliedDn == null) {
        throw new IllegalArgumentException("DN must not be missing");
    }

    LdapName dn = new LdapName(suppliedDn);
    LdapName allowedParent =
            new LdapName("ou=people,dc=example,dc=com");

    // LdapName starts from the rightmost RDN of the DN string.
    if (!dn.startsWith(allowedParent)
            || dn.size() != allowedParent.size() + 1) {
        throw new IllegalArgumentException(
                "DN must be a direct child entry of ou=people");
    }

    Rdn leaf = dn.getRdn(dn.size() - 1);
    if (leaf.toAttributes().size() != 1
            || !"uid".equalsIgnoreCase(leaf.getType())) {
        throw new IllegalArgumentException(
                "Entry must have a single-valued uid RDN");
    }

    DirectoryInputs.requireUid(String.valueOf(leaf.getValue()));
    return dn;
}
```

`LdapName` compares DN components, whereas `String.endsWith(...)` only compares raw characters; string comparison can mishandle escaping or equivalent valid representations. This sample code accepts only **direct child entries** of `ou=people`. This check is part of validation and **does not replace** application authorization or directory ACLs.

## 8. After Validation: Building Search Filters with Structured APIs

LDAP filters use a different syntax from DNs (RFC 4515). In filters, `*` represents wildcard/presence; `(`, `)`, and backslash also carry syntactic meaning. Therefore, never insert raw input into `"(uid=" + input + ")"`.

A clear example:

```text
Input value:           alice*
Raw concatenated:      (uid=alice*)     # prefix match
Escaped equality:      (uid=alice\2a)   # searches for literal *
```

For **exact equality** matching, use `where(...).is(...)`:

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

SearchField field = SearchField.fromApiValue(fieldFromRequest);
String term = DirectoryInputs.requireSearchTerm(textFromRequest);

LdapQuery ldapQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn")
        .where("objectClass").is("inetOrgPerson")
        .and(field.ldapAttribute()).is(term);
```

`is(...)` encodes the value according to filter syntax. `SearchField` keeps attribute names on an allowlist, while `base`/scope are fixed by the application. Never take `fieldFromRequest` directly as an LDAP attribute name. Choose search base and scope to match business semantics: use `SUBTREE` if users live in child OUs; `ONELEVEL` only when intentionally targeting direct children.

### 8.1. Search Service Returning DTOs

Example service returning two attributes, limiting queried and mapped data:

In `PersonSummary.java`:

```java
package com.example.directory;

public record PersonSummary(String uid, String commonName) {
}
```

In `PeopleSearchService.java`:

```java
package com.example.directory;

import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class PeopleSearchService {
    private final LdapTemplate ldapTemplate;

    public PeopleSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> search(
            String fieldFromRequest, String textFromRequest) {
        SearchField field = SearchField.fromApiValue(fieldFromRequest);
        String text = DirectoryInputs.requireSearchTerm(textFromRequest);

        LdapQuery criteria = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn")
                .where("objectClass").is("inetOrgPerson")
                .and(field.ldapAttribute()).is(text);

        return ldapTemplate.search(
                criteria,
                (AttributesMapper<PersonSummary>) attrs ->
                        new PersonSummary(
                                firstValue(attrs, "uid"),
                                firstValue(attrs, "cn"))
        );
    }

    private static String firstValue(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        return attr == null || attr.size() == 0
                ? null : String.valueOf(attr.get());
    }
}
```

If an attribute required by the response is missing due to data or ACLs, define a clear policy: skip the entry, return a data error, or mark the field missing; avoid silently treating `null` as a complete value.

**Keyword validation** does not guarantee that only one user matches or that the caller is authorized to see all results. The system still needs result caps, authorization checks, and handling for duplicate or missing results.

### 8.2. When Business Logic Needs Prefix/Substring Search

Do not change `is(text)` into `like(text + "*")` and assume it is safe when `text` comes from a request. `like(...)` expresses a **wildcard pattern**; if the input contains `*` and is not separately escaped, the data can act as a wildcard.

If intentional wildcards are required, **encode the literal portion per RFC 4515** (for example via `LdapEncoder.filterEncode(text)`), then place code-controlled wildcards only in the intended positions. Also enforce minimum keyword length, result count limits, and search scope bounds. If only exact matching is needed, `is(...)` is simpler and clearer.

## 9. Before Creating an Entry: Schema and RDN/Attribute Consistency

Checking DNs and filters is the first step. When creating entries with `LdapTemplate.bind(...)` or a Spring Data LDAP repository, the application must also ensure attributes satisfy the directory schema.

Example preparing values for an `inetOrgPerson` entry:

```java
String uid = DirectoryInputs.requireUid(request.uid());
String cn = DirectoryInputs.requirePersonName(request.commonName());
String sn = DirectoryInputs.requirePersonName(request.surname());

Name dn = LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("uid", uid)
        .build();

BasicAttributes attrs = new BasicAttributes(true);
BasicAttribute objectClasses = new BasicAttribute("objectClass");
objectClasses.add("top");
objectClasses.add("person");
objectClasses.add("organizationalPerson");
objectClasses.add("inetOrgPerson");
attrs.put(objectClasses);
attrs.put("uid", uid);
attrs.put("cn", cn);
attrs.put("sn", sn);

ldapTemplate.bind(dn, null, attrs);
```

Required imports for the snippet above include `javax.naming.Name`, `javax.naming.directory.BasicAttributes`, `javax.naming.directory.BasicAttribute`, and `org.springframework.ldap.support.LdapNameBuilder`. `request` is the DTO created by the controller from the HTTP body and `ldapTemplate` is an injected bean; this illustrates the logic inside a service.

**Checks to perform before binding:**

- The parent DN `ou=people,dc=example,dc=com` exists and the LDAP account has permission to create children there.
- The `uid` used in the RDN matches the `uid` attribute value stored in the entry.
- `objectClass` and mandatory attributes like `cn`/`sn` satisfy the schema enforced by the server.
- Written data contains no attributes the caller is unauthorized to set, such as administrative attributes or sensitive permission fields.
- If the DN already exists, `bind` typically fails with *entryAlreadyExists*; do not treat `bind` as an **upsert**.

The program may check existence beforehand to improve error messages, but race conditions can still occur between the check and the write. **The directory is the authority** for DN uniqueness at write time.

## 10. Integrating with REST APIs and Repositories

At the HTTP layer, request DTOs should reflect business data rather than letting clients submit full LDAP filters or DNs. For example:

```java
public record PersonLookupRequest(
        String field,
        String text
) {
}
```

The controller receives the request, calls the service to run validation and queries, and returns a result DTO. If the application uses Bean Validation with Spring Boot 3+, annotations from `jakarta.validation` such as `@NotBlank`, `@Size`, and `@Valid` can be added at the HTTP layer. On older Spring versions, validation packages may differ; match your actual framework version.

**Do not rely solely on controller annotations.** A method can be invoked by batch imports, scheduled jobs, or message consumers without going through HTTP. Rules protecting DNs/filters and LDAP branches must still be enforced at a **shared service or domain boundary**.

Even when using a Spring Data LDAP repository method such as `findByUid(String uid)`, validate `uid` against domain policy before calling it. `@Entry`, `@Id`, and `@Attribute` mappings specify which LDAP entry corresponds to a Java entity, but do not automatically enforce business length rules, permissions, or branch selection.

### 10.1. Classifying Errors for Proper Responses

| Error | Example | How the Application Handles It |
| --- | --- | --- |
| Invalid input data | `uid` fails regex, text too long, field not on allowlist. | Return validation error (typically HTTP 400) with safe field and reason. |
| Unauthorized | Caller lacks permission to view branch or edit entry. | Return 403 or resource-hiding behavior per security policy. |
| Entry not found | Valid DN, but entry does not exist. | 404 for ID lookup; list searches may return an empty list. |
| DN already exists on create | Two requests concurrently create `uid=alice`. | Handle conflict (typically HTTP 409) per product rules. |
| Schema or directory rejects operation | Missing `sn`, missing parent, server ACL denial. | Map error cleanly; log technical details on server, never return raw DNs/credentials. |
| Unable to reach LDAP | TLS, network, directory temporarily unavailable. | Distinguish infrastructure errors from input errors; return service-unavailable status. |

Never catch every exception and return "account already exists". Distinguish validation errors from schema errors, connection failures, and permission errors, and never expose sensitive information in responses or logs.

## 11. Frequently Overlooked Edge Cases

| Scenario | Risk | Mitigation |
| --- | --- | --- |
| `uid` has leading/trailing spaces | `strip()` silently changes the requested account. | Pick an explicit policy: reject or committed normalization, never silent alteration. |
| User name contains commas, apostrophes, or Vietnamese diacritics | Naive regex rejects valid names; string DN building breaks. | Use Unicode-aware validation and build RDNs with a builder. |
| Keyword contains `*` | String concatenation turns literal into wildcard. | Use `where(...).is(...)` or separately encode literals in substring queries. |
| Client sends `base=ou=admins` | Operates on a branch outside business intent. | Fix/allowlist base combined with authorization checks. |
| Client sends arbitrary attribute name | Could query unauthorized attributes. | Map API field through an enum/allowlist. |
| Data contains NUL or control characters | Input parsing, encoding, or protocol errors. | Define policy and intentionally reject/strip; still apply escaping. |
| Visually identical Unicode with different representations | Inconsistent search or client-side comparison. | Consider NFC and directory matching rules; stay consistent across writes/reads. |
| Validation lives only in controller | Batch/jobs bypass checks. | Place validation in the shared service layer. |
| Escaped query without result limits | Excessive resource usage or broad data exposure. | Limit base, scope, attributes, size/time limits, and ACLs. |
| Assuming validation proves entry existence | Valid input but DN is absent in directory. | Handle `NameNotFound`/empty results; test against real directory. |

## 12. Testing Validation and DN/Filter Safety

Tests should verify **input policy** independently of LDAP and **constructed structures** independently of mocked data. Then, integration tests prove queries or writes succeed against a real directory and schema.

### 12.1. Unit Tests for `uid` Validation

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class DirectoryInputsTest {
    @Test
    void acceptsValidUid() {
        assertEquals("alice_01", DirectoryInputs.requireUid("alice_01"));
    }

    @Test
    void rejectsMissingOrInvalidUid() {
        assertThrows(IllegalArgumentException.class,
                () -> DirectoryInputs.requireUid(null));
        assertThrows(IllegalArgumentException.class,
                () -> DirectoryInputs.requireUid(" alice"));
        assertThrows(IllegalArgumentException.class,
                () -> DirectoryInputs.requireUid("alice,ou=admins"));
    }

    @Test
    void allowsUnicodeNamesButRejectsControls() {
        assertEquals("Nguyễn, An",
                DirectoryInputs.requirePersonName("Nguyễn, An"));
        assertThrows(IllegalArgumentException.class,
                () -> DirectoryInputs.requirePersonName("An\0Test"));
    }
}
```

### 12.2. Unit Tests for DNs and Filters

```java
import static org.junit.jupiter.api.Assertions.*;

import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.support.LdapNameBuilder;

class LdapInputBoundaryTest {
    @Test
    void dnKeepsSpecialCharacterInsideRdnValue() {
        Name name = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("cn", "Doe, Jane")
                .build();

        LdapName parsed = new LdapName(name.toString());
        assertEquals(2, parsed.size());
        assertEquals("Doe, Jane",
                parsed.getRdn(parsed.size() - 1).getValue());
    }

    @Test
    void equalsFilterTreatsAsteriskAsData() {
        String filter = new EqualsFilter("uid", "alice*").encode();
        assertEquals("(uid=alice\\2a)", filter);
    }
}
```

Note: `EqualsFilter` tests escaping **in filters**, while `LdapNameBuilder` tests escaping **in DNs**; do not share a single escaping mechanism. In a Java string literal, `"\\2a"` represents a backslash followed by `2a`. Hex case may vary by encoder, while meaning remains identical.

### 12.3. Integration Tests with a Test Directory

Seed fixtures under `ou=people,dc=example,dc=com` with valid `inetOrgPerson` entries; verify:

1. Looking up `uid=alice` returns the right entry when the caller is authorized.
2. Searching for a literal containing `*` does not turn into a wildcard search.
3. DNs built by the builder land in the expected branch, even when RDN values allow commas.
4. `field` values outside the allowlist are rejected **before** sending an LDAP search.
5. Requests with control characters, excessive length, or invalid formats are rejected consistently in both REST and batch paths.
6. Access outside `ou=people` remains blocked even if the DN syntax is valid.
7. Creating an entry missing `sn` or with a non-existent parent is rejected by the server per schema/structure; the application classifies the error properly.

Never use a production directory to test write/delete scenarios. Integration tests should use a dedicated directory with schema, ACLs, and base matching the deployment environment. Tests that only mock `LdapTemplate` do not prove the server accepts the schema or enforces permissions.

## 13. Practice Exercises

**Exercise 1.** An application receives `uid=alice,ou=admins` and uses `"uid=" + uid + ",ou=people"` to build a DN. What are two problems?

**Answer:** The input violates the example's `uid` policy, and the comma can alter the DN structure. Validate `uid` first, then call `LdapNameBuilder.add("uid", uid)` with a fixed parent.

**Exercise 2.** Why is calling `String.trim()` before every LDAP query not a universal validation strategy?

**Answer:** It mutates input values and can alter identifiers or intended search strings. Define field-specific policies: reject spaces in `uid` if required, and preserve or normalize search names intentionally.

**Exercise 3.** The UI lets users select `userId` or `displayName`. A user sends `field=objectClass`; what should the API do?

**Answer:** Reject it because it is not on the allowlist. Never take LDAP field names straight from requests; map public choices via an enum/allowlist before passing them to the query builder.

**Exercise 4.** The exact-match search input is `alice*`. Is the filter `(uid=alice*)` equivalent to searching for literal `alice*`?

**Answer:** No. `(uid=alice*)` is a prefix substring filter. `EqualsFilter` or `where("uid").is("alice*")` encodes the asterisk to match literally, yielding the filter `(uid=alice\2a)`.

**Exercise 5.** An API validates and escapes DNs and filters properly, yet its service account has read permission on `ou=admins`. Is that enough to stop regular users from viewing admin data?

**Answer:** No. You must enforce caller authorization, fix/allowlist the base DN, and apply least-privilege ACLs in the directory. Validation and escaping do not govern access permissions.

## 14. Key Takeaways

- Validate input **before** calling LDAP: required fields, types, lengths, formats, intentional normalization, and permissions.
- Set **separate policies** for identifiers, display names, and keywords; do not apply one regex to all Unicode fields.
- Keep **attribute names, RDN types, base DNs, scopes, and `objectClass`** under code control; only accept dynamic data in designated slots.
- Build DNs with `LdapNameBuilder` or parse `LdapName` when structured DNs must be accepted; build filters with `LdapQueryBuilder`/`EqualsFilter` for context-appropriate escaping.
- Validation, normalization, escaping, authorization, and LDAP schema complement one another; no single step replaces the rest.
- Test special-character inputs, valid values, permissions, and results against a real directory; return clear errors without leaking sensitive LDAP details.
