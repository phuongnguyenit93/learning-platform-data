# Testing Boundary Data and Special Characters

Applications using **Spring LDAP** routinely receive usernames, emails, display names, DNs, or attribute values from HTTP requests, queues, admin forms, and external systems. Real-world data does not always look like `uid=alice`: it can contain asterisks, parentheses, commas, Unicode characters, leading/trailing spaces, blank values, overly long strings, or missing attributes. Without testing these cases, an application can easily return wrong search results, build invalid DNs, miss entries, or open up **LDAP filter injection**.

This lesson belongs to the **Validation** chapter of the **SPRING_LDAP** module. It focuses on building boundary tests when working with LDAP through `ContextSource`, `LdapTemplate`, `LdapClient`, or ODM—ensuring correctness across DNs, schemas, filters, authentication, TLS, error handling, and resource lifecycles. It focuses on verifiable application behavior without assuming every LDAP server or matching rule behaves identically.

## 1. What Questions Must Tests Answer?

A secure LDAP system must simultaneously guarantee:

1. **Correctness:** values with special characters are treated as literal data rather than becoming filter or DN control syntax.
2. **Completeness:** the application handles valid directory values, including Unicode or names containing commas.
3. **Clear boundaries:** empty, overly long, malformed, or policy-violating values are intentionally rejected.
4. **Schema accuracy:** absent attributes, empty values, multi-valued attributes, and binary data are handled with the right types.
5. **Security:** client-supplied data cannot broaden search scope, alter filter predicates, bypass ACLs, or skip password checks.
6. **Resilience:** data-related exceptions are separated from TLS, timeout, disconnect, or LDAP server unavailability errors; after errors, contexts and `NamingEnumeration` instances are properly released.

Three layers need separate testing: **application input**, **generated LDAP syntax**, and **actual results from the LDAP server**:

```mermaid
flowchart LR
    A["Input: username / DN / attribute"] --> B["Business rules"]
    B --> C["Filter or DN builder"]
    C --> D["LdapTemplate / ContextSource"]
    D --> E["LDAP server: schema + matching rules + ACL"]
    E --> F["Map result / handle exception"]
    F --> G["Test result"]
```

**A unit test checking that a filter string is properly escaped does not replace an integration test against an LDAP server.** Conversely, an integration test trying only `alice` does not prove builders resist special characters.

## 2. Distinguishing Escaping for Filters and DNs

This is the most important principle of this lesson. LDAP **search filters** and **Distinguished Names (DNs)** have different syntaxes; therefore, valid escaping in one format must never be substituted for the other.

### 2.1. Special Characters in LDAP Filters

Per RFC 4515, when a character appears as a **literal value** inside a filter assertion value, the following characters must be escaped:

| Data Character | Potential Role in a Filter | Escaped Representation in Assertion Value |
|---|---|---|
| `*` | Wildcard in substring/presence filters | `\2a` |
| `(` | Opens a filter group | `\28` |
| `)` | Closes a filter group | `\29` |
| `\` | Escape introducer | `\5c` |
| NUL (U+0000) | Invalid raw byte in a filter string | `\00` |

For example, the value `a*b` must match the literal string `a*b`, not every `uid` starting with `a` and ending with `b`:

```text
Username value:       a*b
Safe generated filter: (uid=a\2ab)
Dangerous filter:      (uid=a*b)
```

Special characters are escaped as UTF-8 bytes when needed; hex casing may vary while carrying the same meaning. Do not prepend/append `\2a` around data manually to create wildcards when the application intends an **exact match**.

### 2.2. Special Characters in DNs

DNs per RFC 4514 follow `attribute=value` syntax with RDNs separated by commas. Inside an RDN value, characters such as commas, plus signs, backslashes, double quotes, semicolons, and leading/trailing spaces must follow DN escaping rules.

Example of a name containing a comma:

```text
CN value:        Doe, Jane
Unsafe DN:       cn=Doe, Jane,ou=people,dc=example,dc=org
Escaped DN:      cn=Doe\, Jane,ou=people,dc=example,dc=org
```

Specific DN cases warranting special attention:

| RDN Data | Why It Must Be Tested |
|---|---|
| `Doe, Jane` | Comma is easily misparsed as an RDN separator |
| `Dev+Ops` | Plus sign has syntactic meaning in multi-valued RDNs |
| `A=B` | Equals sign separates attribute type and value |
| `#sample` | Leading `#` has syntactic meaning |
| ` name` or `name ` | Leading/trailing spaces have distinct escaping rules |
| `A\B` | Backslash is the DN escape character |
| `Lê, Hà` | Combines Unicode and a comma |

Do not use `LdapEncoder.filterEncode(...)` to escape a **DN**, and do not use DN escaping to build a **filter**. For DNs, use `LdapName`/`LdapNameBuilder`; for filters, use Spring LDAP's query/filter builders.

## 3. Writing Safe Filters with Spring LDAP

Suppose an application looks up `cn` by `uid` under `ou=people`. Avoid concatenating filters directly from input:

```java
// Unsafe: username may contain *, (, ), \, or control characters.
String filter = "(uid=" + username + ")";
```

Use `LdapQueryBuilder` instead:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectoryLookupService {
    private final LdapTemplate ldapTemplate;

    public DirectoryLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be empty");
        }

        LdapQuery ldapQuery = query()
                .base("ou=people")
                .where("uid").is(uid);

        return ldapTemplate.search(
                ldapQuery,
                (AttributesMapper<String>) attrs -> {
                    if (attrs.get("cn") == null) {
                        return null; // Depending on API policy, this may throw an error instead.
                    }
                    return (String) attrs.get("cn").get();
                });
    }
}
```

In this example:

- `query().where("uid").is(uid)` creates an equality predicate with a filter-escaped value, ensuring `*` or `(` in `uid` cannot become LDAP operators.
- `base("ou=people")` scopes the search relative to the base DN configured on `LdapContextSource`, e.g., `dc=example,dc=org`. Never accept arbitrary base DNs from requests.
- `uid.isBlank()` is an **illustrative business rule**, not a rule claiming all LDAP attributes forbid whitespace. If an application schema permits whitespace-only `uid`, use a different policy.
- The mapper returns `null` when `cn` is missing to illustrate optional attribute handling; production APIs should clearly decide whether to drop missing values, return `Optional`, throw a data error, or return a partial DTO.

A properly escaped filter can still trigger heavy queries if clients can pick an overly broad `base`, unrestricted `scope`, or match millions of entries. Escaping and **query limits** are two distinct layers of defense.

### Unit Test for Filter Characters

Spring LDAP provides `EqualsFilter`, which can verify how assertion values are encoded:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.EqualsFilter;

class LdapFilterEscapingTest {
    @Test
    void starIsLiteralInEqualityFilter() {
        String encoded = new EqualsFilter("uid", "a*b").encode();
        assertEquals("(uid=a\\2ab)", encoded);
    }

    @Test
    void parenthesesAreLiteral() {
        String encoded = new EqualsFilter("uid", "a(b)").encode();
        assertEquals("(uid=a\\28b\\29)", encoded);
    }
}
```

The hex-format assertions above illustrate RFC 4515 encoding. When testing a specific library version, you can compare hex strings case-insensitively or verify **exact literal matching semantics on an LDAP server**, since hex letter case does not alter the filter. Never build a concatenated filter string from user input and test it only with ordinary inputs.

## 4. Constructing DNs Safely to Prevent Structural Corruption

For `lookup`, `bind`, or `modifyAttributes`, a DN is a **structured name**, not an arbitrary string. Use `LdapNameBuilder` so a value like `Doe, Jane+Ops` is treated as a single RDN value.

```java
import javax.naming.ldap.LdapName;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonDnFactory {
    public LdapName relativePersonDn(String uid) {
        if (uid == null || uid.isEmpty()) {
            throw new IllegalArgumentException("uid is required");
        }
        return LdapNameBuilder
                .newInstance("ou=people")
                .add("uid", uid)
                .build();
    }
}
```

Suppose `uid` is `a,b+dev`. The builder produces an `LdapName` whose RDN carries the literal value instead of turning `,` or `+` into structural delimiters. Never compare or parse DNs using string concatenation, `split(",")`, or manual `replace("\\,", ",")`: those break when DNs contain escaping or multi-valued RDNs.

**Important distinction:** searching by the `uid` attribute does not guarantee the entry's RDN is literally `uid=<value>`. The directory might use `cn` as the RDN, or the user may have been moved. If exact DN structure is unknown, look up the real DN from the directory via a verified attribute and use that returned DN for `lookup` or `bind` instead of guessing DN construction rules.

### Key DN Tests

1. Supply `uid` values containing commas, plus signs, equals signs, backslashes, and leading/trailing spaces; verify the builder preserves a **single exact RDN value**.
2. Re-parse the DN string with `LdapName` and verify the recovered RDN value matches the input data.
3. Test a valid but non-existent DN; handle `NameNotFoundException` or equivalent rather than turning it into a syntax error.
4. Pass input containing a branch-like suffix `,ou=admins`; when treated as data, it must remain inside the RDN value.
5. Verify relative DNs against the `ContextSource` base DN to avoid accidentally duplicating `dc=example,dc=org`.

## 5. Boundary Input Matrix and Expectations

Build a test matrix **per data field**, not just for a generic `username`. Characters valid in `cn` might be forbidden by application rules in `uid`; application decisions must reflect both schema and business requirements.

| Input | Example | What to Verify |
|---|---|---|
| `null` | Field omitted | Reject or represent absence per API; never call LDAP with unintended values |
| Empty | `""` | Reject in login/lookup flows requiring an identifier; never turn into a broad query |
| Whitespace-only | `"   "` | Explicit `blank` policy; never silently coerce into another string |
| Leading/trailing spaces | `" alice "` | Trimming vs. literal preservation must be defined per field and matching rule |
| Wildcards | `"a*b"` or `"*"` | Does not become a substring/presence filter when equality is intended |
| Parentheses | `"a(b)"` | Does not alter filter structure |
| Backslash | `"a\b"` | Properly escaped in both filters and DNs |
| Comma, plus, equals | `"Doe, Jane+Ops=A"` | DN builder does not create unintended RDNs |
| Leading `#` | `"#alpha"` | DN serialization obeys rules |
| Accented Unicode | `"Nguyễn Thị Hà"` | UTF-8 and matching rules behave as expected |
| Supplementary Unicode | `"a😀b"` | UTF-16 surrogate pairs are never split or corrupted |
| Combining Unicode | `"é"` vs. `"e" + combining acute accent` | Outcomes may depend on normalization and matching rules |
| NUL | Embedded U+0000 | Not truncated or turned into syntax; explicit accept/reject policy |
| Control characters | Tab, LF, CR, non-printable chars | Validation rules and safe logging without breaking log formats |
| Very long strings | 1, 128, 129, 10,000 characters | Bounded before querying; errors do not overload the server |
| Duplicate identifiers | Two entries sharing a login attribute value | Never blindly pick the first entry when a unique identity is required |
| Letter case | `"ALICE"` vs. `"alice"` | Follows LDAP matching rules; do not assume case-sensitive comparison |
| Emoji / non-BMP chars | `"𐐷"`, `"😀"` | Unicode encoding and code-point/byte length limits are handled accurately |
| Malicious structured input | `"*)(|(uid=*))"` | Does not broaden filter conditions or dump user lists |

**A value rejected by the application is not an LDAP bug.** If policy forbids `*` in usernames, test the validation exception and verify no query is sent. If the product allows `*` as part of `uid`, test *literal* matching against the server.

## 6. Unicode, Normalization, and Data Length

For Vietnamese and multilingual text, Unicode testing is essential. A visually identical character can be represented as a precomposed code point or a base letter plus a combining mark. For instance, `é` can be a single U+00E9 code point or `e` followed by U+0301.

Do not assume the LDAP server treats both representations as equal. The LDAP schema and each attribute's **matching rules** govern equivalence during comparison; different servers or backends can apply different normalization rules.

If the application normalizes inputs, define the policy per field:

```java
import java.text.Normalizer;

String normalizedDisplayName =
        Normalizer.normalize(displayName, Normalizer.Form.NFC);
```

This is an example **when business rules choose NFC** for display names. Do not arbitrarily apply similar normalization to **LDAP passwords**, tokens, DN serialization, or values where normalization could alter meaning. Never unconditionally lowercase or `trim()` every username unless the directory guarantees matching semantics.

In Java, `String.length()` measures **UTF-16 code units**, not Unicode code points or UTF-8 bytes. If a requirement allows at most 128 code points:

```java
int codePoints = input.codePointCount(0, input.length());
if (codePoints > 128) {
    throw new IllegalArgumentException("Data is too long");
}
```

Also account for **UTF-8 byte** limits or schema/server limits where applicable. Strings containing invalid surrogates should follow input encoding policies; never let truncation logic split a surrogate pair.

### Passwords and Unicode

Passwords are a special case. Authentication must verify the exact credential supplied by the user according to the LDAP server's mechanism. **Never trim, lowercase, or arbitrarily normalize passwords** before binding. Testing Unicode passwords, passwords with spaces, and passwords with special characters must run over a secure TLS connection in line with directory policies.

Empty passwords must be blocked before attempting an LDAP simple bind: depending on the server, binding with a name and a zero-length password can have unauthenticated/anonymous semantics and does not prove the user authenticated.

## 7. Schema, Missing Attributes, and Multi-Valued Data

An LDAP entry does not always carry every attribute. Some fields are optional, may hold multiple values, or have non-string types.

| Scenario | Example | Test Focus |
|---|---|---|
| Missing attribute | Entry lacks `mail` | Mapper never blindly calls `attrs.get("mail").get()` |
| Multi-valued attribute | `memberOf` or `telephoneNumber` per schema | Process every value, not only the first element when business logic needs all |
| Binary attribute | `jpegPhoto`, `objectGUID` depending on server | Never cast `byte[]` to `String` |
| Required attribute | `objectClass`, `sn` in certain object classes | Server rejects add/modify missing schema requirements |
| Duplicate value | Adding an existing value to a multi-valued attribute | Verify server error behavior and application handling |
| Disallowed attribute | Modifying an attribute outside objectClass or ACLs | Distinguish schema violations from permission errors |
| Unknown attribute name | `unknownAttribute` | Verify schema error; do not treat as broken connection |
| Too many results | Unbounded search | Enforce size limits/paging and handle partial results |

A defensive mapper for an optional attribute:

```java
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;

public final class DisplayNameMapper implements AttributesMapper<String> {
    @Override
    public String mapFromAttributes(Attributes attrs) throws NamingException {
        Attribute cn = attrs.get("cn");
        if (cn == null || cn.size() == 0) {
            return null; // Decide per the application's API contract.
        }
        Object value = cn.get();
        if (!(value instanceof String)) {
            throw new IllegalArgumentException("cn must be a string");
        }
        return (String) value;
    }
}
```

This illustrates defensive handling when a mapper encounters unexpected data. If `cn` is required by application schema, you may throw a descriptive data exception instead of returning `null`. Never blindly call `toString()` on binary attributes, as it produces meaningless strings and masks mapping errors.

## 8. Building Integration Tests Against a Test LDAP Server

**Unit tests** verify input validation and builders. However, differences in matching rules, schemas, ACLs, binary attributes, and Unicode handling must be tested against a **real LDAP server or a test server with matching behavior**. You can use OpenLDAP, 389 Directory Server, an AD lab, or embedded LDAP for testing; do not assume all of them support identical schemas.

Prepare fixtures in a dedicated branch such as `ou=people,dc=example,dc=org` with test accounts:

| Fixture | `uid` or `cn` Value | Purpose |
|---|---|---|
| Standard user | `uid=alice` | Happy path |
| Literal wildcard | `uid=a*b` if schema/server permits | Test literal filter matching |
| Parentheses | `uid=a(b)` if schema/server permits | Test filter escaping |
| Backslash | `uid=a\b` if schema/server permits | Test proper escaping |
| Unicode | `cn=Nguyễn Thị Hà` | Read/write/match accented characters |
| Comma in RDN | `cn=Doe\, Jane` | DN builder and lookup |
| Missing attribute | No `mail` | Mapper handles optional attribute |
| Multi-valued attribute | Two `telephoneNumber` values | Read all values |
| Restricted entry | Bind user lacks read access to one attribute | Distinguish ACL hiding from absent data |

If the server schema disallows storing `*` or parentheses in `uid`, do not relax production schemas for tests. Test the **encoded filter string** in unit tests, and use another valid test attribute/fixture when testing end-to-end literal matching.

### JUnit 5 Example Verifying Dangerous Input Does Not Broaden Queries

Suppose `DirectoryLookupService` above is wired to a **test LDAP server** containing `alice` and required entries, and no entry has a literal `uid` equal to the attack strings:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class DirectoryLookupIntegrationTest {
    // Initialized with an LdapTemplate pointing to the test LDAP server.
    private DirectoryLookupService directoryLookupService;

    @ParameterizedTest
    @ValueSource(strings = {
            "*",
            "a*b",
            "a(b)",
            "a\\b",
            "*)(|(uid=*))"
    })
    void specialCharactersMustNotBroadenLookup(String uid) {
        // Fixture guarantees no entry owns these exact uid values.
        List<String> names = directoryLookupService.findCommonNames(uid);
        assertTrue(names.isEmpty());
    }

    @Test
    void missingUidIsRejectedBeforeLDAP() {
        assertThrows(IllegalArgumentException.class,
                () -> directoryLookupService.findCommonNames(""));
    }
}
```

This is an **integration test skeleton**; inject the service and populate fixtures before running. Asserting `isEmpty()` is only valid when the dataset **contains no matching literal UIDs**; if one exists, assert the exact expected entry rather than expecting empty results. Using `@ParameterizedTest` expands boundary inputs without duplicating test logic. Do not check only "no exception thrown": an injected filter can run without error while returning **far too many users**.

### Round-Trip DN Testing

Instead of only comparing escaped DN strings, check the RDN value after building and re-parsing:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

class LdapDnTest {
    @Test
    void commaAndPlusRemainInsideRdnValue() throws Exception {
        String uid = "Doe, Jane+Ops";
        LdapName dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        LdapName parsed = new LdapName(dn.toString());
        assertEquals(dn, parsed);
        assertEquals(2, parsed.size());
        assertEquals(uid, parsed.getRdn(parsed.size() - 1).getValue());
        // Both structure and RDN value are preserved after round-trip.
    }
}
```

This test confirms the generated DN parses back consistently, though it does not prove the server holds the entry. For end-to-end verification, create a lab entry with a valid RDN and `lookup`/`modify` it using the builder-produced DN.

## 9. Testing Limits, Errors, and Access Safety

Boundary testing also covers performance and security. A properly escaped input can still trigger heavy queries if overly long, if the search base is too broad, or if time and result counts are unbounded.

| Test Category | Scenario | Expectation |
|---|---|---|
| Input limits | 10,000-char username, NUL strings, control chars | Explicit accept/reject policy; no uncontrolled commands |
| Query scope | Client tries passing a base DN outside allowed branch | Scope does not expand beyond policy |
| Search size | Filter matches many entries | Paginated/bounded results; never loads whole directory |
| Search timeout | Server responds slowly | Controlled deadline exception or timeout handling |
| Non-existent DN | `lookup` on valid DN with missing entry | Classified distinctly from DN syntax errors |
| Invalid filter syntax | Code builds malformed filter string | Flagged as programming bug; no infinite retry |
| Insufficient privileges | User/service account reads or modifies attribute outside ACLs | Cleanly rejected; never escalated to a stronger account |
| TLS | Bad certificate, invalid truststore | Connection fails securely; never falls back to cleartext |
| Disrupted connection | LDAP server restart, network reset | Resources closed; distinguished from data errors |
| Pooling | Stale context after idle period | Validator/exception handles cleanly; never reuses wrong identity context |
| User authentication | Empty/wrong password, Unicode, locked account | Never skips bind; matches server policy |

### Data Errors Differ from Infrastructure Errors

A non-existent DN, bad filter, or missing permission does not mean the LDAP context lost connectivity. Conversely, `CommunicationException` or TLS errors can render a session unusable. With pooling, classify errors so broken contexts are evicted per policy without needlessly recreating connections on business errors.

For write operations (`add`, `modifyAttributes`, `delete`), test with lab entries. If a client times out after sending a command, the server may have already applied the change before responding. **Never blindly retry writes**; check state from a healthy context and evaluate operation idempotency.

With raw JNDI, always close `NamingEnumeration` and `DirContext` in `finally`; with `LdapTemplate`, use lifecycle-managed APIs. A test deliberately triggering exceptions should confirm active pool context counts do not grow indefinitely.

### Testing Auth and Preventing Data Leaks

In login flows, never pool a context bound as user A and reuse it as authentication proof for user B. Test interleaved logins for two users with valid/invalid passwords, locked accounts, password changes, and LDAP server unavailability. Never publicly return overly detailed errors that allow account enumeration.

Never log passwords, sensitive full DNs, `userPassword` values, tokens, or complete directory entries. For usernames containing LF/CR, verify log escaping prevents log injection. Metrics should use bounded-cardinality labels such as operation type and error category; avoid putting raw inputs into metric labels.

## 10. Complete Test Plan and Acceptance Criteria

A repeatable test process might include:

1. **Lock down the data contract:** login attribute, schema, optional/multi-valued fields, max sizes, Unicode rules, and allowed DN scope.
2. **Add parser/builder unit tests:** filter inputs `*`, `(`, `)`, `\`, NUL; DNs with `,`, `+`, leading `#`, and leading/trailing spaces.
3. **Create integration fixtures:** ASCII entries, Vietnamese text, combining Unicode, missing/multi-valued attributes, escaped DNs, and test accounts with varied permissions.
4. **Run searches/lookups:** verify literal matches, no extra entries returned, no arbitrary selection on duplicate DNs, and no reliance on result order.
5. **Run write operations on lab data:** validate schema, DN escaping, ACL permissions, and post-error cleanup.
6. **Exercise operational limits:** long strings, large result sets, timeouts, LDAP server restarts, TLS failures, and stale pooled contexts.
7. **Verify login security:** empty/wrong passwords, interleaved users A/B, Unicode, account status; zero pooling bypasses.
8. **Record clear evidence:** masked sensitive inputs, expected vs. actual results, error types, server/version, TLS config, and fixture setup.

### Completion Criteria

| Criterion | Passing Signal |
|---|---|
| Filter escaping | Special characters match literally on equality queries; input cannot alter filter structure |
| DN escaping | Commas/plus signs and spaces do not corrupt RDN boundaries |
| Unicode | Vietnamese and Unicode data behave per defined matching rules and schema |
| Validation | Missing, empty, oversized, or out-of-policy values are handled deliberately |
| Mapping | Missing fields, multi-valued attributes, and binary data never cause unexpected cast or `NullPointerException` |
| Schema/ACL | Out-of-permission or schema-invalid operations fail with the expected error type |
| Authentication | Empty passwords are never accepted as successful user binds; user sessions never mix |
| Reliability | Timeout/TLS/LDAP failures do not leak contexts; writes are not retried blindly |
| Observability | Logs, traces, and metrics contain no secrets or sensitive data |

### Self-Check Questions

1. Why must `*` be handled differently when it is an intended wildcard versus literal `uid` data?
2. Why cannot LDAP filter `\2a` replace `\,` in a DN?
3. When two Unicode strings look identical but differ in code points, what determines search matching?
4. When an entry lacks `mail`, how should the mapper respond?
5. Why does successfully re-parsing a DN not prove the entry exists on the LDAP server?
6. Why is testing "no exception thrown" insufficient to catch LDAP injection?
7. How does `NameNotFoundException` differ from `CommunicationException` for a connection pool?
8. Why must empty passwords be checked before LDAP bind, and why should passwords not be auto-normalized?

**Conclusion:** boundary data testing in Spring LDAP must cover **filters, DNs, Unicode, schema, result mapping, authentication, and error handling**. Use `LdapQueryBuilder` for filter values, `LdapNameBuilder` for DNs, and combine unit tests with integration tests and explicit LDAP fixtures. A system is truly correct only when special data is treated as data, queries stay within intended bounds, errors are clearly classified, and connection resources are safely released.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring LDAP API — LdapQueryBuilder](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html)
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514)
- [RFC 4512 — Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4513 — LDAP Authentication and Security](https://www.rfc-editor.org/rfc/rfc4513)
