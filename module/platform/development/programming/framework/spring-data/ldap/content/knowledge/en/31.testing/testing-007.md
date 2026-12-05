# Testing Filters to Prevent LDAP Injection

In the **Testing** chapter of **SPRING_DATA_LDAP**, a query to look up an employee by UID looks deceptively simple:

```java
String filter = "(uid=" + userInput + ")";
```

However, `userInput` comes from an HTTP request, login form, sync job, or another system. If the application concatenates strings directly, a user can supply special characters in the value and **alter the structure of the LDAP Search filter**. A query meant to locate one employee can turn into a broader query, bypass filtering conditions, or expose data within whatever scope the Bind account can read.

This is **LDAP injection**. The bug is not that LDAP has expressive filters or that Spring Data LDAP uses repositories; the bug is letting untrusted data become part of filter syntax.

In the **SPRING_DATA_LDAP** module, learners need to understand DNs, `objectClass`, schema, repositories/`LdapTemplate`, CRUD, safe filters, connection security, and directory testing. This lesson focuses on how to **design and test Search filters so user input is treated strictly as an assertion value** and cannot modify query structure.

**Goal:** spot dangerous filter concatenation sites; understand RFC 4515 escaping; distinguish filter escaping from DN escaping; use JNDI/Spring LDAP parameterized APIs or builders; restrict attribute names and operators via allowlists; write unit/integration tests with attack payloads; and verify permissions, base DN, scope, results, and directory errors.

## 1. Where Does LDAP Injection Occur?

LDAP Search uses filters following syntax defined in RFC 4515. Examples:

```text
(uid=lan)
(&(objectClass=inetOrgPerson)(uid=lan))
(|(uid=lan)(mail=lan@example.org))
(!(accountStatus=disabled))
```

Filters consist of syntactic components such as:

- **Attribute description:** attribute name, e.g., `uid`, `mail`, `objectClass`.
- **Assertion value:** value to match against, e.g., `lan`.
- **Operators:** equality `=`, greater-or-equal `>=`, less-or-equal `<=`, approximate `~=`.
- **Boolean filters:** AND `&`, OR `|`, NOT `!`.
- **Wildcard in substring assertions:** asterisk `*`.
- **Grouping parentheses:** `(` and `)`.

When untrusted data is concatenated directly into an assertion value position, syntactically significant characters can **break out of the data position and become filter syntax**.

### 1.1. Vulnerable Query Example

An unsafe adapter:

```java
public List<PersonEntry> findByUidUnsafe(String uid) {
    String filter = "(&(objectClass=inetOrgPerson)(uid=" + uid + "))";
    return ldapTemplate.search(
        "ou=people",
        filter,
        personAttributesMapper
    );
}
```

The application intends to match an entry with:

```text
(&(objectClass=inetOrgPerson)(uid=lan))
```

But if the caller sends:

```text
*)(|(objectClass=*))
```

the concatenated filter becomes:

```text
(&(objectClass=inetOrgPerson)(uid=*)(|(objectClass=*)))
```

Here, the payload closed the `uid` assertion, added an OR branch, and changed the condition's meaning. A directory may reject malformed filters, yet you must never rely on the parser rejecting every payload: **a modified filter that remains syntactically valid can broaden the query**.

### 1.2. Impact of LDAP Injection

| Impact | Example | Consequence |
| --- | --- | --- |
| **Over-broad reads** | Matches everyone instead of one UID | Leaks names, emails, DNs, or HR data accessible to the Bind account |
| **Bypassing app filters** | Alters account filter condition | Can authenticate or resolve the wrong identity if used in login flows |
| **Unintended group reads** | Alters OR/NOT branches in group filters | Can lead to wrong authorization decisions |
| **Resource exhaustion** | Filter expands across a large subtree | Slow searches, timeouts, elevated directory load |
| **Broken functionality** | Unbalanced parentheses or invalid escapes | Server returns filter error or app mishandles failures |
| **Internal structure disclosure** | Broad queries or differential errors | Reveals OUs, entry types, attribute names, and directory behavior |

LDAP injection does not bypass ACLs on its own. The server still enforces permissions by Bind identity, DN, attributes, and operations. Still, if a service account holds broad read rights, a broadened filter can exploit **that entire permission scope**.

## 2. Core Principle: Separate Filter Syntax from Data

An LDAP filter should be constructed in two distinct parts:

1. **Application-controlled syntax:** attribute, operator, AND/OR, base DN, scope, and entity type.
2. **Input-supplied assertion values:** UID, email, employee ID, or search text.

The application must use **parameterization or a filter builder API with RFC 4515 escaping** to pass values into filters. Never accept an entire filter from an HTTP request, never concatenate strings arbitrarily, and never let clients choose attribute names freely.

```mermaid
flowchart TD
    A["Untrusted HTTP input"] --> B["Business validation"]
    B --> C["Parameterized API / Filter builder"]
    C --> D["Fixed filter syntax\n+ escaped assertion value"]
    D --> E["LDAP Search"]
    E --> F["LDAP server: schema + ACL + base/scope"]
    F --> G["Results bounded by Bind permissions"]
    A -. "Avoid raw string concatenation" .-> X["LDAP injection"]
```

### 2.1. Escaping Does Not Replace Validation

Both steps serve distinct purposes:

| Step | Question | Example |
| --- | --- | --- |
| **Validation** | Is the value valid per business rules? | UID may only contain permitted characters and length |
| **Filter escaping** | Could data characters be misread as LDAP syntax? | `*` is encoded as `\2a` when it is literal data |

Even a UID restricted to letters, digits, dots, and underscores must still go through a builder/parameterized API. Validation rejects invalid inputs; escaping protects the filter syntax boundary. Never treat regex validation as a license to concatenate raw strings into filters.

### 2.2. Escaping Does Not Replace Authorization

A safe filter can still return entries the caller is not allowed to view if the service account has broad permissions and the application skips authorization checks. You need:

- Authorization at the API/service layer.
- Fixed base DN and search scope per use case.
- A Bind account holding only necessary ACLs.
- Minimal attribute projection.
- Verification that returned entries belong to the expected type/tenant/OU before returning results.

**Escaping protects syntax; ACLs and authorization protect access.** Never substitute one layer for another.

## 3. Special Characters in LDAP Filters per RFC 4515

When a special character appears **as literal data in an assertion value**, the filter string representation must escape it per RFC 4515:

| Data character | Escaped representation | Why is it needed? |
| --- | --- | --- |
| `*` | `\2a` | Without escaping, can become a substring wildcard |
| `(` | `\28` | Can alter filter structure |
| `)` | `\29` | Can close an assertion/group |
| `\` | `\5c` | Escape character in filter strings |
| NUL (byte 0) | `\00` | Cannot appear as a literal NUL character in filter string representations |

Example input:

```text
uid input: lan*(admin)
```

Safe assertion:

```text
(uid=lan\2a\28admin\29)
```

This filter searches for a UID containing the exact literal `*` and parentheses; it **does not** interpret the asterisk as a wildcard.

### 3.1. Escape by UTF-8 Bytes, Never Ad-Hoc Unicode Replacements

RFC 4515 defines filter string representation over UTF-8 with necessary octet escaping. For non-ASCII characters, the library must handle UTF-8 and escaping rules properly. Do not write a custom helper with a few `replace` calls for `*`, `(`, and `)` and assume it covers all Unicode/binary data.

Practical rules:

- Use battle-tested APIs from Spring LDAP/JNDI.
- Do not convert arbitrary binary bytes into UTF-8 strings to embed in filters.
- If an attribute has binary syntax, use mechanisms tailored for octet data and your LDAP library.
- Test Vietnamese diacritics, non-BMP characters, backslashes, NUL, and edge inputs per the attribute contract.
- Never double-escape: if a builder already escaped a value, replacing `\` with `\5c` afterward alters the search value.

### 3.2. Filter Escaping Differs from DN Escaping

This is a common mistake when constructing both filters and DNs:

| Context | Standard / rule | Example API |
| --- | --- | --- |
| LDAP Search filter assertion value | **RFC 4515** | `LdapQueryBuilder`, `EqualsFilter`, JNDI filter arguments |
| Distinguished Name / RDN | **RFC 4514** | `LdapNameBuilder`, `LdapName` |
| LDAP URL | URI percent-encoding and LDAP URL syntax | Dedicated URI builder |
| JSON/HTML/SQL | Context-specific rules | Never reuse as LDAP escaping |

For instance, a comma in a DN separates RDNs, while parentheses in a filter structure assertions. A filter-escaping function does not produce a valid DN; a DN-escaping function does not prevent filter injection.

## 4. Unsafe Patterns and How to Fix Them

### 4.1. Raw String Concatenation

Unsafe:

```java
String filter = "(uid=" + uid + ")";
```

Safer with Spring LDAP:

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(uid);
```

`LdapQueryBuilder` models attributes and values as separate components. The `uid` value is handled as an assertion value under Spring LDAP's filter mechanics; the app never concatenates filter strings.

### 4.2. Using `EqualsFilter`

Spring LDAP provides filter classes like `EqualsFilter` and `AndFilter` for structured filter construction:

```java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
filter.and(new EqualsFilter("uid", uid));

String encodedFilter = filter.encode();
```

`encodedFilter` is a filter string encoded by the filter classes per library rules. Check your exact Spring LDAP version, though the principle holds: **input values go through the filter API**, never raw syntax concatenation.

### 4.3. Using JNDI Parameterized Search

JNDI provides a `DirContext.search` overload taking a filter expression and an argument array:

```java
import javax.naming.NamingEnumeration;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public void findPerson(DirContext ctx, String uid)
        throws javax.naming.NamingException {
    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    controls.setCountLimit(50);
    controls.setTimeLimit(3_000);
    controls.setReturningAttributes(new String[]{"uid", "cn", "mail"});

    NamingEnumeration<SearchResult> results = ctx.search(
        "ou=people,dc=example,dc=org",
        "(&(objectClass=inetOrgPerson)(uid={0}))",
        new Object[]{uid},
        controls
    );

    try {
        while (results.hasMore()) {
            SearchResult result = results.next();
            // Map allowed returned attributes.
        }
    } finally {
        results.close();
    }
}
```

JNDI substitutes `{0}` with the argument using filter-argument escaping, treating input as data rather than caller-controlled syntax. This is solid when working directly with `DirContext`. In Spring apps, prefer `LdapTemplate`/`LdapQueryBuilder` to reuse `ContextSource` configuration, timeouts, and lifecycle.

**Never place placeholders in attribute name or operator positions.** For example, `({0}={1})` is not a safe way to let clients choose attributes; attribute names and operators must come from code/allowlists.

### 4.4. Manual Escaping Only When Strictly Required

If an API strictly requires a complete filter string, use the filter encoder provided by the LDAP library, such as `LdapEncoder.filterEncode(...)` in Spring LDAP versions providing it:

```java
import org.springframework.ldap.support.LdapEncoder;

String safeUid = LdapEncoder.filterEncode(uid);
String filter =
    "(&(objectClass=inetOrgPerson)(uid=" + safeUid + "))";
```

This manual approach is acceptable when the filter syntax is fixed by the app and **only the value** is encoded. Verify exact package/API in your dependency version. If you already use `LdapQueryBuilder`, `EqualsFilter`, or JNDI parameterized search, **do not re-encode the same value**.

## 5. Attribute Names and Operators Must Come from an Allowlist

Some endpoints allow filtering across multiple fields:

```json
{
  "field": "mail",
  "operator": "equals",
  "value": "lan@example.org"
}
```

Escaping `value` alone will not fix this if the code concatenates raw `field` and `operator`:

```java
// Unsafe: field and operator are untrusted data too.
String filter = "(" + field + operator + value + ")";
```

LDAP attribute names are not assertion values; parameterization APIs normally escape only **values**. Therefore, attributes and operators must come from an explicit allowlist:

```java
enum SearchField {
    UID("uid"),
    EMAIL("mail"),
    COMMON_NAME("cn");

    private final String ldapAttribute;

    SearchField(String ldapAttribute) {
        this.ldapAttribute = ldapAttribute;
    }

    public String ldapAttribute() {
        return ldapAttribute;
    }
}

enum SearchOperator {
    EQUALS,
    PRESENT
}
```

Once input is parsed into enums, the code selects the corresponding builder branch:

```java
public LdapQuery buildQuery(
        SearchField field, SearchOperator operator, String value) {
    var query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson");

    return switch (field) {
        case UID -> switch (operator) {
            case EQUALS -> query.and("uid").is(value);
            case PRESENT -> query.and("uid").isPresent();
        };
        case EMAIL -> switch (operator) {
            case EQUALS -> query.and("mail").is(value);
            case PRESENT -> query.and("mail").isPresent();
        };
        case COMMON_NAME -> switch (operator) {
            case EQUALS -> query.and("cn").is(value);
            case PRESENT -> query.and("cn").isPresent();
        };
    };
}
```

This illustrates a design using Spring LDAP's builder API; verify exact method signatures for your version. The mandatory rule is that **field and operator map through an allowlist**, while value goes through an escaping API. Never let callers pass arbitrary `objectClass`, base DNs, or operational attribute names.

### 5.1. Allowlists Must Reflect Business Permissions

Not every attribute in the schema should be exposed on a search endpoint:

| API-permitted field | Rationale |
| --- | --- |
| `uid` | Business lookup identifier |
| `mail` | Email lookup if caller is authorized |
| `cn` | Display name lookup within authorized scope |
| `userPassword` | Never expose in normal search APIs |
| `creatorsName`, `modifiersName` | Internal metadata, restricted to approved admin tools |
| `member`, `memberOf` | Group relationships, requires dedicated policy |

The allowlist must live in **server-side code**, never loaded from the request. Attribute names must also match real schemas and entity mappings.

## 6. Testing Substring Searches and Wildcards

The `*` character carries special meaning in filters:

| Filter | Meaning |
| --- | --- |
| `(uid=lan)` | Equality |
| `(uid=*)` | Presence |
| `(cn=Lan*)` | Substring starting with Lan |
| `(cn=*Nguyen)` | Substring ending with Nguyen |
| `(cn=*Lan*)` | Substring containing Lan |

If a use case performs prefix search, the application may intentionally append a **code-controlled wildcard**, while still encoding the user-supplied text portion. Never take raw user input, append `*`, and assume asterisks inside the input will be treated as literal data.

Example intent:

```text
Literal input:  Lan*
Prefix search:  Lan*    (trailing wildcard added by the app)
```

If a user enters `Lan*` and that asterisk is literal data, the `*` inside the input must be escaped. If business rules intentionally allow user wildcards, design an explicit search grammar, validate patterns, and permit wildcards only in approved positions.

**Tests must distinguish:**

- Searching literal `Lan*` must not automatically return `Lan Nguyen`.
- Prefix searching `Lan` with a server-added wildcard can return names starting with Lan.
- Input `*` must not turn an equality lookup into an unintended "return all" query.
- Inputs with parentheses or backslashes must not alter AND/OR structure.

## 7. Filter Injection Differs from DN Injection

A user lookup endpoint might receive a UID and construct a DN:

```java
String dn = "uid=" + uid + ",ou=people,dc=example,dc=org";
```

This is not a filter string, so `LdapEncoder.filterEncode(uid)` does not solve the right problem. DNs have their own RFC 4514 escaping rules.

With Spring LDAP:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("uid", uid)
    .add("dc", "example")
    .add("dc", "org")
    .build();
```

This illustrates constructing an `LdapName` from components; verify RDN order and builder output in tests with your actual base/context. In apps with `ContextSource.base`, normally build a **relative DN** beneath the base or use full DNs under a clear contract; never append suffixes by manual string concatenation.

| Data to protect | Appropriate API |
| --- | --- |
| UID inside filter `(uid=...)` | Filter builder / parameterized search / RFC 4515 encoder |
| UID inside RDN `uid=...` | `LdapNameBuilder`/`LdapName` per RFC 4514 |
| Search URL | URI/LDAP URL builder and percent-encoding |

An application may need **both filter escaping and DN construction** in the same use case. Never reuse one escaping function across both contexts.

## 8. Unit Testing: Verifying Encoders and Filter Structure

Unit tests are useful to confirm the adapter routes input through a filter builder, keeps app-controlled syntax intact, and never lets a payload become a new filter branch. However, testing an encoder in isolation **does not prove a real LDAP server returns the right results**; integration tests in the next section cover that.

### 8.1. Testing Special Characters

Example with Spring LDAP:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import org.springframework.ldap.filter.EqualsFilter;

class LdapFilterEncodingTest {
    @Test
    void shouldEscapeSpecialCharactersInEqualityValue() {
        assertEquals("(uid=\\2a)", new EqualsFilter("uid", "*").encode());
        assertEquals("(uid=\\28)", new EqualsFilter("uid", "(").encode());
        assertEquals("(uid=\\29)", new EqualsFilter("uid", ")").encode());
        assertEquals("(uid=\\5c)", new EqualsFilter("uid", "\\").encode());
    }

    @Test
    void shouldKeepInjectionPayloadInsideOneAssertionValue() {
        String payload = "*)(|(objectClass=*))";

        String encoded = new EqualsFilter("uid", payload).encode();

        assertEquals(
            "(uid=\\2a\\29\\28|(objectClass=\\2a\\29\\29)",
            encoded
        );
    }
}
```

Examples asserting exact encoded strings should be run against your project's **actual Spring LDAP version**; libraries may vary hex casing while keeping escaping semantics intact. When testing by contract rather than implementation detail, verify special characters never appear unescaped as syntax tokens inside the assertion value.

For NUL and Unicode strings, test the encoder at the byte/string level per supported API. Not every directory syntax accepts NUL as storable attribute data; **encoder unit tests** and **directory integration tests** serve different goals.

### 8.2. Testing That the Filter Builder Blocks Client-Controlled Attributes

An enum/allowlist test can verify:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SearchFieldTest {
    @Test
    void onlyKnownFieldsCanBeSelected() {
        assertEquals("uid", SearchField.UID.ldapAttribute());
        assertEquals("mail", SearchField.EMAIL.ldapAttribute());
        assertThrows(
            IllegalArgumentException.class,
            () -> SearchField.valueOf("USERPASSWORD")
        );
    }
}
```

At the HTTP API layer, failed enum parsing must become a validation error; **never** fall back to raw input as an attribute name when enum parsing fails.

### 8.3. Testing Domain Boundary Values

| Input | Expectation |
| --- | --- |
| `lan` | Valid, finds matching UID |
| `Lan Nguyen` | Valid on name field if business rules allow |
| `lan*` | Asterisk treated as literal data on equality endpoint |
| `*)(|(objectClass=*))` | Does not alter filter structure |
| `lan)(uid=admin` | Does not create a second assertion |
| `a\b` | Backslash does not start a filter escape sequence |
| Vietnamese string | Preserves Unicode under UTF-8 encoding |
| Empty string | Accepted or rejected per business rules; never silently becomes a presence filter |
| Oversized string | Rejected before reaching LDAP |
| NUL | Handled cleanly by encoder; verify directory syntax if ever persisted |
| Field outside allowlist | Rejected without building a filter |
| Operator outside allowlist | Rejected without concatenating strings |

## 9. Integration Testing with an LDAP Directory

An integration test must verify **result semantics on the server**, not just encoded filter strings. You can use an embedded LDAP server for fast checks or a compatible container/test directory instance. Tools like ApacheDS or UnboundID In-Memory Directory Server are useful, provided their schema and behavior are validated against your target server.

**Never replace integration tests for your production server with a different embedded server and assume identical ACLs, matching rules, operational attributes, or vendor-specific controls.** Embedded tests suit syntax and basic flows; server differences must be tested against the real product or a compatible environment.

### 9.1. Seeding Intentional Control Data

Example LDIF for a test directory:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org

dn: uid=nam,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: nam
cn: Nam Tran
sn: Tran
mail: nam@example.org

dn: uid=admin,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: admin
cn: Directory Admin Test
sn: Test
mail: admin@example.org
```

This is synthetic data. When running tests, use a valid schema for your embedded/target server and create a dedicated service Bind account with read permissions scoped to `ou=people`. Never use production credentials or real employee data in test suites.

### 9.2. Integration Test: Payload Returns No Extra Entries

Assume the adapter has a safe `findByUid(uid)` method built with `LdapQueryBuilder`:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PersonSearchIntegrationTest {
    private PersonSearchAdapter adapter;

    @Test
    void normalUidReturnsOnlyMatchingPerson() {
        List<PersonSummary> result = adapter.findByUid("lan");

        assertEquals(1, result.size());
        assertEquals("lan", result.get(0).uid());
    }

    @Test
    void ldapInjectionPayloadDoesNotBroadenSearch() {
        List<PersonSummary> result =
            adapter.findByUid("*)(|(objectClass=*))");

        assertTrue(result.isEmpty());
    }
}
```

This is a **test skeleton**: adapter, DTO, test context, and LDAP seeding must be wired/configured by your test project. Crucially, the test payload must flow through the **exact production method**, with the same base DN, scope, Bind account, and builder. Never test a standalone encoder helper and claim the endpoint is safe while the controller still hits another concatenation path.

### 9.3. Testing That Entries Outside Base Cannot Be Read

Seed an extra test entry under `ou=services` with a similar UID or matching attribute. The employee endpoint must enforce base `ou=people` and never return entries from another branch even when sent:

```text
*)(|(objectClass=*))
```

This test verifies **Search scope**, though it does not replace ACLs: the Bind account must still be restricted so that if a filter bug ever slips through, server permissions limit the blast radius.

### 9.4. Testing the Difference Between Literal Wildcards and Substrings

Seed two entries:

```text
uid=lan-star, cn="Lan*"
uid=lan-nguyen, cn="Lan Nguyen"
```

Cases:

| Use case | Input | Expected outcome |
| --- | --- | --- |
| Literal equality | `Lan*` | Only the entry with a literal asterisk |
| Prefix search with code-added wildcard | `Lan` | Entries starting with Lan per server matching rules |
| Wildcard input on equality | `*` | Does not turn into a presence/match-all query |
| Input with parentheses | `Lan)(uid=admin` | Does not create another filter branch |

If a product intentionally exposes wildcard search to users, clearly define the **public API syntax** and translate it into allowlisted filters. Never accept a raw complete LDAP filter from clients.

## 10. Testing Across Controller, Service, and Repository Adapter

LDAP injection can arise at any layer that builds filters:

```mermaid
flowchart TD
    A["HTTP Controller"] --> B["DTO validation"]
    B --> C["Application service\nauthorization + scope"]
    C --> D["LDAP adapter"]
    D --> E["Filter builder / parameterized JNDI"]
    E --> F[("LDAP directory")]
    G["Unit tests"] -.-> B
    G -.-> C
    H["Adapter tests"] -.-> D
    I["Integration tests"] -.-> F
```

### 10.1. Controller Tests

Controller tests verify:

- Overly long or malformed inputs are rejected.
- Clients cannot pass `baseDn`, `objectClass`, `attribute`, or raw filters to steer queries unless the API explicitly allows it.
- Authorization is enforced before calling the adapter.
- Injection payloads are forwarded as **data values** to the service/adapter without the controller concatenating filters.
- Responses never leak raw LDAP filters, Bind DNs, diagnostic messages, or out-of-contract attributes.

A test mocking the service confirms the controller forwards the right input string; it **does not** prove LDAP filters are encoded. Adapter tests are required as well.

### 10.2. Service Tests

Service tests verify:

- Callers can only search within their authorized tenant/OU.
- Public fields/operators map through an allowlist.
- Length limits, account status rules, and entry-type rules are enforced.
- LDAP errors are never turned into empty lists reported as "not found".
- Partial/timeout/referral results are not treated as complete lists.

### 10.3. Adapter Tests

Adapter tests verify:

- Filters are built with `LdapQueryBuilder`/`EqualsFilter`/JNDI parameterized arguments.
- No string concatenation occurs with untrusted input.
- Base DN, scope, and `objectClass` are fixed per use case.
- Attribute projections contain only needed fields.
- `SearchControls` count/time limits are configured sensibly.
- Exceptions are classified accurately rather than parsing arbitrary message strings to guess LDAP result codes.

### 10.4. Integration Tests

Integration tests verify:

- The server accepts valid filters and returns the exact expected entries.
- Attack payloads do not broaden results.
- Filters match server schema/matching rules.
- Bind ACLs constrain entries and attributes.
- TLS/hostname verification matches test configuration.
- Referrals, size/time limits, and network errors are not swallowed.

## 11. Common Testing Mistakes

| Mistake in test | Why it is insufficient | How to improve |
| --- | --- | --- |
| Asserting only that a string contains `\\2a` | Does not prove the production method uses the encoder | Call the production adapter itself with the payload |
| Testing only normal input `lan` | Never exposes altered filter syntax | Add `*)(|(objectClass=*))` and special characters |
| Mocking only `LdapTemplate` | Does not verify server parsing or results | Add LDAP integration tests |
| Binding as admin | Hides overly permissive ACLs | Test with a near-production service account |
| Testing on one server and generalizing | Schemas, matching rules, and ACLs differ | Test separately on each target server/vendor |
| Checking only HTTP 200/400 status | Does not tell whether Search leaked extra entries | Assert returned DNs/UIDs and result counts |
| Checking only that no exception was thrown | Filter could be syntactically valid yet overly broad | Seed control entries and assert they are not returned |
| Relying solely on UID regex validation | Other fields may still concatenate filters | Use builders/parameterization and allowlists |
| Escaping as DN instead of filter | Wrong encoding context | Use RFC 4515 for filters, RFC 4514 for DNs |
| Double escaping | Alters the target lookup value | Keep encoding responsibility in a single layer |
| Letting users choose raw attributes | Encoders only protect assertion values | Allowlist attributes and operators |
| Swallowing LDAP errors and returning empty list | Confuses server errors with missing entries | Classify errors and completeness explicitly |
| Logging raw filters/inputs | May leak personal data, payloads, and structure | Log operation, endpoint alias, outcome, and safe error codes |

## 12. Testing Errors and Server Limits

Even a safe filter can fail due to server state, ACLs, or data. Distinguish:

| Scenario | Signal | What the test must verify |
| --- | --- | --- |
| Invalid filter syntax | LDAP `invalidFilter (87)` | Builder generates valid filters; errors are handled properly |
| Attribute missing from schema | `undefinedAttributeType (17)` or unexpected results | Attribute is allowlisted and supported by server schema |
| Assertion syntax mismatch | `invalidAttributeSyntax (21)` | Validate/encode values per syntax |
| Lacking read rights | `insufficientAccessRights (50)` or hidden results per server | Bind ACLs and actual server response |
| Missing base DN | `noSuchObject (32)` | Base is configured accurately |
| Search timed out | `timeLimitExceeded (3)` or client timeout | Partial results are not treated as complete |
| Search exceeded size limit | `sizeLimitExceeded (4)` | Paging/limits enforced; error not ignored |
| Referral/continuation | Response contains references or partial results | Handle topology and completeness |
| TLS handshake failure | No LDAP response code returned | Do not fabricate LDAP codes; never downgrade |
| Server unavailable/busy | `52`/`51` when a response arrives | Bounded retries with backoff for safe operations |

Some servers hide entries due to ACLs or return different codes for similar conditions. **Empty results do not automatically mean a filter is safe**, and **no exception does not mean the query stayed in scope**.

## 13. Defense in Depth Around Filters

### 13.1. Restricting Base DN and Scope

Never let clients pass arbitrary values like:

```json
{
  "baseDn": "dc=example,dc=org",
  "scope": "SUBTREE",
  "filter": "(objectClass=*)"
}
```

unless it is a dedicated, specially authorized administrative tool. For employee lookup APIs, the base is fixed in adapter/configuration:

```text
base = ou=people
scope = SUBTREE
filter = (&(objectClass=inetOrgPerson)(uid={input}))
```

Filter escaping does not stop a client from supplying an overly broad base DN; scope and base must be controlled independently.

### 13.2. Minimal Attribute Projection

If a feature only needs UID and display name:

```java
LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn")
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(uid);
```

Do not return `userPassword`, `creatorsName`, `modifiersName`, or every attribute just because the filter is safe. **Data minimization** limits impact if another logic bug occurs.

### 13.3. Timeouts, Count Limits, and Mitigating Expensive Queries

An escaped input can still trigger an expensive query if the API allows wildcards or non-selective filters. Apply:

- Input length limits.
- Narrow base DNs and appropriate scopes.
- Result count limits, Search time limits, and concurrency limits.
- Paging for bulk reads when supported by the server; handle expired cookies and errors completely.
- No arbitrary caller-supplied OR/NOT trees or regex-like patterns.
- Monitoring of latency and returned entry counts.

### 13.4. Never Log Raw Payloads

Attack payloads can contain personal data, control characters, or log-forging text. Instead of logging:

```text
LDAP filter = (&(objectClass=inetOrgPerson)(uid=<raw-input>))
```

log bounded fields:

```json
{
  "operation": "search_person",
  "field": "uid",
  "filter_builder": "equality",
  "endpoint_id": "directory-primary",
  "outcome": "success",
  "result_count": 1
}
```

This is an application-defined log schema. Never use UIDs, DNs, emails, full filters, or raw payloads as high-cardinality metric labels.

## 14. Complete Example: Safe Person Search Adapter

A small adapter can keep base, entry type, and attributes fixed in code:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class SafePersonSearch {
    private final LdapTemplate ldapTemplate;

    public SafePersonSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record PersonSummary(String uid, String name) {}

    public List<PersonSummary> findByUid(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid UID");
        }

        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .countLimit(10)
            .timeLimit(2_000)
            .attributes("uid", "cn")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        return ldapTemplate.search(
            query,
            (AttributesMapper<PersonSummary>) attrs ->
                new PersonSummary(
                    first(attrs, "uid"),
                    first(attrs, "cn"))
        );
    }

    private static String first(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null || attribute.size() == 0
            ? null : String.valueOf(attribute.get());
    }
}
```

This adapter enforces several safety properties:

1. **Validation:** rejects null/blank/over-length inputs per the sample UID contract.
2. **Fixed base:** callers cannot target the entire naming context.
3. **Fixed scope:** searches only within the app-managed subtree.
4. **Fixed entry type:** matches only `inetOrgPerson`.
5. **Assertion value via builder:** `uid` is never concatenated raw into a filter.
6. **Minimal projection:** returns only `uid` and `cn`.
7. **Query bounds:** enforces count/time limits to avoid unbounded queries.
8. **Null-safe mapper:** never dereferences a missing attribute.

This is an illustrative adapter; integrate it with your real `LdapTemplate` configuration, Bind account, TLS, DTOs, and error handling. `countLimit(10)` also means callers must account for truncation/completeness if more than 10 matches exist, never assuming the returned list is exhaustive.

## 15. Recommended Test Matrix

| ID | Category | Input / condition | Expectation |
| --- | --- | --- | --- |
| F01 | Normal equality | `lan` | Returns only UID lan |
| F02 | Literal wildcard | `lan*` | Asterisk treated as literal data in equality |
| F03 | Open parenthesis | `lan(` | Does not break filter structure |
| F04 | Close parenthesis | `lan)` | Does not close assertion |
| F05 | Backslash | `lan\` | Does not start unintended escape sequence |
| F06 | Injection payload | `*)(|(objectClass=*))` | Does not broaden results |
| F07 | Nested assertion payload | `lan)(uid=admin` | Does not create a second condition |
| F08 | Unicode | `Nguyễn An` | Preserves UTF-8 data per matching rules |
| F09 | Empty input | `""` | Rejected or handled per contract; never becomes presence filter |
| F10 | Oversized input | String over max length | Rejected by validation before LDAP |
| F11 | Attribute allowlist | Valid `uid`/`mail` | Only permitted fields are queried |
| F12 | Attribute injection | `uid)(objectClass=*` | Allowlist parsing fails; never reaches filter |
| F13 | Operator allowlist | `equals` | Selects equality builder branch |
| F14 | Operator injection | String containing LDAP syntax | Rejected |
| F15 | Base isolation | Entry outside `ou=people` | Not returned by employee endpoint |
| F16 | Scope | Entry in child OU | Results match SUBTREE/ONELEVEL contract |
| F17 | ACL | Bind account denied access to another OU | No unauthorized access |
| F18 | Projection | Requesting only `uid,cn` | Returns no out-of-contract attributes |
| F19 | Invalid filter | Intentionally invalid filter in adapter test | Error classified properly; no fake empty list |
| F20 | Server limit | Search exceeds size/time limit | Partial results not treated as complete |
| F21 | Referral | Search returns continuation reference | Handled per policy, never ignored |
| F22 | TLS | Wrong certificate/hostname | Connection fails safely |
| F23 | Double encoding | Input already contains `\2a` | Not unintentionally double-encoded |
| F24 | DN construction | UID with commas/special chars used in RDN | Uses `LdapNameBuilder`; never filter encoder |
| F25 | Regression | Known payload re-submitted | Production adapter still returns only in-scope results |

## 16. Remediation Workflow When LDAP Injection Is Found

1. **Locate filter construction points:** controllers, services, custom repository methods, `LdapTemplate`, JNDI, or shared helpers.
2. **Identify untrusted components:** assertion value, attribute name, operator, base DN, scope, or raw filter.
3. **Trace callers:** inspect where input enters, whether it is encoded before/after builders, and whether double-encoding occurs.
4. **Replace string concatenation:** adopt parameterized JNDI search, `LdapQueryBuilder`, filter builders, or an RFC 4515-compliant encoder.
5. **Allowlist structure:** attributes, operators, base, and scope chosen by server-side code.
6. **Add business validation:** length, charset, UID/email format, and query bounds.
7. **Add unit tests:** special characters, injection payloads, Unicode, null/empty, and allowlist enforcement.
8. **Add integration tests:** verify outcomes against a directory with control entries and a realistic service Bind account.
9. **Review ACLs/projections:** limit data exposed if a filter bug ever recurs.
10. **Ensure safe observability:** log operation/outcome/error family, never raw credentials or filters containing personal data.
11. **Run regression checks:** re-test every person lookup, group lookup, authentication, and sync endpoint using filters.
12. **Audit dependencies/versions:** verify your encoder/builder versions behave properly and stay up to date.

## 17. Self-Check Questions

1. **When does LDAP injection occur?** When untrusted data is concatenated into filter syntax and alters the structure or meaning of the query.
2. **Which RFC defines Search filter string representation?** RFC 4515.
3. **How is a literal asterisk escaped inside an assertion value?** `\2a`.
4. **How are left/right parentheses and backslashes escaped?** `\28`, `\29`, and `\5c`.
5. **Why doesn't validation replace filter escaping?** Validation enforces business rules; escaping protects the filter syntax boundary.
6. **Why doesn't filter escaping replace authorization?** A valid filter can still fetch data a caller shouldn't see if base, ACLs, or API authorization are overly permissive.
7. **What is the advantage of `LdapQueryBuilder`?** It separates attributes from values and uses the filter API instead of raw string concatenation.
8. **Which JNDI API accepts filter arguments?** The `DirContext.search(name, filterExpr, filterArgs, controls)` overload.
9. **Can placeholders let clients supply attribute names?** No. Attributes and operators must be chosen by code via an allowlist.
10. **How do filter escaping and DN escaping differ?** Filters follow RFC 4515; DNs/RDNs follow RFC 4514.
11. **If an API needs prefix search, where should the wildcard be added?** In server-side code per contract; the literal input portion must still be encoded.
12. **Are encoder unit tests enough to prove an endpoint is safe?** No. You must test the real production adapter and run integration tests against an LDAP server.
13. **Why test with a service Bind account?** Admin accounts can mask overly broad ACLs and do not reflect real data scope.
14. **If an LDAP Search times out, may it return an empty list?** Not by default; errors/partial results must be distinguished from a successful search with zero matches.
15. **Should raw filters be logged for debugging?** Not in regular logs; they can expose personal data and internal structure.
16. **Is escaping twice safer?** No. Double encoding alters the search value and can break lookups.

**Key takeaway:** To prevent LDAP injection, keep **filter syntax under application control** and pass input data strictly as assertion values through parameterized APIs or filter builders compliant with **RFC 4515**. Never concatenate raw input, never let callers pick arbitrary attributes/operators/bases, and never confuse filter escaping with DN escaping under **RFC 4514**. With Spring Data LDAP, test both builders/adapters and real directory outcomes using special payloads, control data, restricted Bind accounts, fixed base/scope, and minimal projections; only when results stay within scope do you have strong evidence that input cannot alter your filters.
