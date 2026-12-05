# Testing DNs with Special Characters and Unicode

A directory API receives employee name `Nguyễn, An`. If a developer builds the DN by concatenating `"cn=" + name + ",ou=people"`, the comma in the name can be interpreted as the separator between two DN components. With `An+Minh`, an unescaped plus sign can become a separator between attributes in a **multi-valued RDN**. With `" Trần "`, leading/trailing spaces carry syntactic meaning too. And if a name contains `Đặng Thị Mỹ` or Unicode combining characters, arbitrary string transformations can lead to missed lookups, corrupted renames, or duplicate user syncs.

In the **SPRING_DATA_LDAP** module, entries are identified by **Distinguished Name (DN)**, accessed via `ContextSource`, `LdapTemplate`, or Spring Data LDAP repositories, and mapped using `@Entry`/`@Id`/`@DnAttribute`. This lesson in the **Testing** chapter guides you through building a dedicated test suite for **DNs containing special characters and Unicode**: from JNDI `LdapName`/`Rdn` and Spring LDAP's `LdapNameBuilder`, to creating/reading/renaming entries in a test directory, safe filter checks, schema, ACLs, and Unicode normalization.

**Rule:** never concatenate an untrusted RDN value directly into a DN string. Use structured DN APIs, test round-tripping, and verify against a real LDAP server. This is **LDAP identity** testing, not SQL or URL encoding testing.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **DN strings per RFC 4514**, **LDAP search filters per RFC 4515**, and **LDIF per RFC 2849**.
2. Build a test matrix covering commas, plus signs, equals signs, backslashes, quotes, semicolons, leading `#`, leading/trailing spaces, and Unicode characters.
3. Use `LdapNameBuilder.add("cn", value)`, `LdapName`, and `Rdn` to create/read DNs instead of manual string concatenation.
4. Verify **RDN value round-tripping** and understand why display DN strings should not be compared character-by-character.
5. Distinguish Unicode NFC/NFD, directory matching rules, and application normalization policies.
6. Write JUnit 5 unit tests and `LdapTemplate` integration tests against entries in an **isolated test-environment OU**.
7. Verify lookup, search, rename, base/ACL boundaries, and error handling without causing LDAP injection or modifying real data.

## 2. Foundations: DN, RDN, and Attribute

Suppose the directory has the following tree:

~~~text
dc=example,dc=org
├── ou=people
│   └── cn=Lan Nguyen
├── ou=dn-test
│   ├── cn=Mai\, Nguyễn
│   ├── cn=An\+Minh
│   └── cn=Đặng Thị Mỹ
└── ou=services
    └── cn=lab-reader
~~~

In a DN representation:

~~~text
cn=Mai\, Nguyễn,ou=dn-test,dc=example,dc=org
└──── RDN ──────┘ └──────────── remainder ──────────┘
~~~

- **DN** is an entry's full name in the tree, composed of Relative Distinguished Names.
- **RDN** is the identifier component relative to the parent entry, e.g., `cn=Mai\, Nguyễn`.
- **Attribute name in the RDN** is `cn`; the actual **value** is `Mai, Nguyễn` (the comma is data, not a separator).
- **Context base** may be `dc=example,dc=org`; in that case Spring LDAP code usually works with relative DNs like `cn=Mai\, Nguyễn,ou=dn-test`.
- **Schema/`objectClass`** determines whether an entry may use `cn`, `sn`, and related attributes.

**Do not confuse delimiters with literal data:** `cn=An\+Minh` is a single RDN with value `An+Minh`, whereas `cn=An+uid=Minh` can be a **multi-valued RDN** holding two attribute–value pairs. These are structurally different DNs and cannot be interchanged.

### 2.1. Three Distinct Encoding Standards

| Context | Standard / appropriate API | Example / purpose |
| --- | --- | --- |
| **DN string** | RFC 4514, JNDI `LdapName`/`Rdn`, Spring LDAP `LdapNameBuilder`. | Represent DNs; escape commas, plus signs, special spaces. |
| **Search filter** | RFC 4515, `LdapQueryBuilder.where(...).is(value)`, `EqualsFilter`. | Escape `*`, `(`, `)`, `\`, and NUL bytes inside filter values. |
| **LDIF** | RFC 2849, line representation, Base64 when needed. | Export/import entries; can use `dn::` when a DN needs Base64 encoding. |
| **URL/HTTP** | URL percent encoding, framework query/path parameter binding. | Transport data over HTTP; **never replaces** DN/filter escaping. |

A value like `An, Minh` must be **DN-escaped** when becoming an RDN, and **filter-escaped** when placed into `(cn=...)`. Never RFC 4514-escape a string and pass that escaped string as a filter value; the two contexts are distinct.

## 3. Catalog of Characters to Test

RFC 4514 defines DN string syntax and required escape cases, including reserved characters. Depending on JDK/LDAP provider, `toString()` output may pick equivalent escape forms (such as hex encoding or backslash escaping). What matters most is that **DN structure and RDN values are preserved**.

| Original `cn` value | Character to watch | What to prove |
| --- | --- | --- |
| `Mai, Nguyễn` | Comma `,`. | Does not create an extra RDN. |
| `An+Minh` | Plus sign `+`. | Remains **one `cn` value**, not split into a multi-valued RDN. |
| `QA=Automation` | Equals sign `=`. | Equals sign stays in value without starting a new attribute pair. |
| `An\Bình` | Backslash `\`. | Original `\` is neither lost nor re-interpreted as a new escape. |
| `"Mai"` | Double quote `"`. | Re-parsing the DN restores the quotes. |
| `An;Minh` | Semicolon `;`. | DN is not mis-split by parsers supporting compatible syntax. |
| `#Thủy` | Leading `#`. | Not misinterpreted as a hex-encoded RDN value. |
| ` Lan` | Leading space. | Not unintentionally stripped. |
| `Lan ` | Trailing space. | Not lost during round-trip. |
| `<An>` | `<` and `>` characters. | Value is preserved when building the DN. |
| `Đặng Thị Mỹ` | Precomposed Unicode. | Diacritics are not lost across Java/JNDI. |
| `Trần Văn Ánh` | Unicode with multiple tone marks. | UTF-8 encoding and lookup work in real environments. |
| `李小龍` | Non-Latin characters. | Does not assume ASCII-only data. |
| `Nguyễn 👩‍💻` | Non-BMP Unicode and grapheme sequences. | Java preserves surrogate pairs/characters across round-trips. |

**Test scope:** JNDI unit tests can validate a wider range of values than any single LDAP server's schema allows. A given directory might reject emojis, control characters, overly long names, or schema-invalid attributes; **passing a DN syntax test does not guarantee the server will accept LDAP Add**.

### 3.1. A Valid DN String Can Have Multiple Representations

For example, certain characters can be escaped either with `\` or as RFC 4514 hex octets. When Java's `Name.toString()` reconstructs a string, do not hardcode exact backslash positions unless a specific formatting requirement demands it.

In unit tests, prefer asserting:

1. Exact number of RDNs.
2. Correct type of the leaf RDN, e.g., `cn`.
3. `Rdn.getValue()` returns the **original value**.
4. The base portion remains as declared.
5. Re-parsing `Name.toString()` yields the exact same structure.

Comparing raw DN strings with `equals(String)` can fail due to attribute-name casing, valid alternate escape encodings, or server canonicalization. If using DNs as keys in an application, establish an identity policy rather than merely storing display DN strings.

## 4. Building DNs Safely with Spring LDAP

### 4.1. Counter-Example: String Concatenation

~~~java
// UNSAFE:
String userCn = inputFromClient;
String relativeDn = "cn=" + userCn + ",ou=dn-test";
~~~

With `inputFromClient = "Mai, Nguyễn"`, the string `cn=Mai, Nguyễn,ou=dn-test` **does not represent** a `cn` value containing a comma as intended. With a plus-containing value, a client can alter the RDN structure.

### 4.2. Using `LdapNameBuilder.add(type, value)`

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DnFactory {

    private DnFactory() {}

    public static Name personDn(String commonName) {
        return LdapNameBuilder.newInstance("ou=dn-test")
                .add("cn", commonName)
                .build();
    }
}
~~~

Usage:

~~~java
Name relativeDn = DnFactory.personDn("Mai, Nguyễn");
System.out.println(relativeDn);
// An equivalent representation: cn=Mai\, Nguyễn,ou=dn-test
~~~

`add("cn", commonName)` accepts an **RDN value**, not a pre-concatenated DN string. The structured DN API performs context-appropriate escaping so commas in data never turn into delimiters.

Never pass `"cn=Mai, Nguyễn"` into the **value** argument expecting the API to split type and value; doing so turns the entire string into the **literal value** of a `cn` RDN.

### 4.3. Building DNs with Plain JNDI

Even without Spring LDAP, Java provides:

~~~java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

Rdn leaf = new Rdn("cn", "Mai, Nguyễn");
LdapName full = new LdapName(
        "ou=dn-test,dc=example,dc=org");

// Appends the leaf RDN according to JNDI's internal ordering.
full.add(leaf);

System.out.println(full);
~~~

This demonstrates the structured RDN API; `LdapName.getRdns()` stores RDNs from **least specific to most specific**, which is the reverse of reading a DN string left-to-right. Tests must index the leaf RDN accordingly.

## 5. JUnit 5 Unit Tests: Round-Tripping Special Values

Goal: build a DN from a raw value, serialize it to a string, parse it back, and verify **RDN count and exact value**. No dependency on an LDAP server, schema, or connection.

### 5.1. Dependencies

Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}

tasks.test {
    useJUnitPlatform()
}
~~~

In a Spring Boot project, the test starter typically provides JUnit Jupiter. Verify BOM-managed dependency versions in real deployments.

### 5.2. Parameterized Test

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.stream.Stream;
import javax.naming.Name;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.ldap.support.LdapNameBuilder;

class DistinguishedNameRoundTripTest {

    static Stream<String> validCnValues() {
        return Stream.of(
                "Mai, Nguyễn",       // comma
                "An+Minh",           // plus sign
                "QA=Automation",     // equals sign
                "An\\Bình",          // backslash
                "\"Mai\"",          // double quotes
                "An;Minh",           // semicolon
                "#Thủy",             // leading #
                " Lan",              // leading space
                "Lan ",              // trailing space
                "<An>",              // < and >
                "Đặng Thị Mỹ",
                "Trần Văn Ánh",
                "李小龍",
                "Nguyễn 👩‍💻"
        );
    }

    @ParameterizedTest
    @MethodSource("validCnValues")
    void safelyBuildsAndParsesRdn(String rawCn) throws Exception {
        Name built = LdapNameBuilder.newInstance(
                "ou=dn-test,dc=example,dc=org")
                .add("cn", rawCn)
                .build();

        LdapName parsed = new LdapName(built.toString());
        assertEquals(4, parsed.size());

        // Last RDN in getRdns() is the leaf 'cn' (most specific).
        Rdn leaf = parsed.getRdn(parsed.size() - 1);
        assertTrue("cn".equalsIgnoreCase(leaf.getType()));
        assertEquals(rawCn, leaf.getValue());

        // Bidirectional parsing preserves DN structure.
        assertEquals(built, parsed);
    }
}
~~~

**What to watch:** When input is `"Mai, Nguyễn"`, the test does not count commas in the display string; it asserts `parsed.size() == 4` and `leaf.getValue()`. If you used naive string concatenation, the parser would throw or add unintended RDNs. With `"An+Minh"`, the test proves it stays **one** `cn` RDN rather than a multi-valued RDN.

### 5.3. Testing Resistance to DN-Like Input Structure Manipulation

Untrusted input might resemble a DN fragment:

~~~text
cn=Admin,ou=services
~~~

If treated as a **literal `cn` value**, it must never escape out of the `ou=dn-test` branch:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

class DnStructureSafetyTest {

    @Test
    void dnLikeValueCannotChangeBaseOrRdnCount() throws Exception {
        String untrusted = "cn=Admin,ou=services";

        LdapName name = new LdapName(
                LdapNameBuilder.newInstance(
                        "ou=dn-test,dc=example,dc=org")
                        .add("cn", untrusted)
                        .build().toString());

        assertEquals(4, name.size());
        assertEquals(untrusted,
                name.getRdn(name.size() - 1).getValue());
        assertEquals("ou=dn-test",
                name.getRdn(name.size() - 2).toString());
    }
}
~~~

Here the test confirms that using `LdapNameBuilder.add(type, value)` preserves the **server-selected base**. That does not mean a caller should be allowed to choose arbitrary DNs or OUs; authorization and ACLs still must be enforced separately.

## 6. Unicode: NFC, NFD, and Subtle Differences

Two strings can **look identical to a human reader** yet contain different code points. For instance, an accented letter can be a precomposed Unicode character or a base letter followed by combining marks.

~~~text
NFC:  composed character when a precomposed form exists
NFD:  base character + decomposed combining marks

Two strings look virtually identical
yet UTF-8 bytes and String.equals() can differ.
~~~

**This is a separate concern from DN escaping.** Escaping handles characters with syntactic roles; normalization handles Unicode representation of the same text according to normalization forms.

### 6.1. Testing NFC/NFD on the JVM

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import org.junit.jupiter.api.Test;

class UnicodeNormalizationTest {

    @Test
    void nfcAndNfdMayLookSameButHaveDifferentBytes() {
        String nfc = Normalizer.normalize(
                "Nguyễn", Normalizer.Form.NFC);
        String nfd = Normalizer.normalize(
                "Nguyễn", Normalizer.Form.NFD);

        assertNotEquals(nfc, nfd);
        assertFalse(java.util.Arrays.equals(
                nfc.getBytes(StandardCharsets.UTF_8),
                nfd.getBytes(StandardCharsets.UTF_8)));

        assertEquals(nfc, Normalizer.normalize(
                nfd, Normalizer.Form.NFC));
    }
}
~~~

With Unicode normalization, **do not assume the LDAP server matches NFC and NFD identically**. Some matching rules normalize, and some directories/schemas have vendor-specific behavior. Java `LdapName`, the LDAP server, and external sync systems **do not necessarily share the same Unicode policy**.

### 6.2. Application Normalization Policy

When the application assigns names for **new entries**, you can consider normalizing to **NFC before building the DN and writing attributes**. However:

- This must be a **consistent, documented rule** at the application layer, not a silent mutation inside a mapper.
- When **reading or looking up existing entries**, do not transform names/RDNs to guess a new DN; doing so can misidentify existing objects.
- Never apply `String.toLowerCase()` or strip Vietnamese diacritics to form DNs. Those transformations alter names and risk collisions.
- When migrating servers, verify matching rules and identifier migration before adopting a new policy.

Example normalization helper **only for a new-entry creation flow with an agreed policy**:

~~~java
import java.text.Normalizer;

public final class DisplayNamePolicy {

    private DisplayNamePolicy() {}

    public static String toNfcForNewEntry(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Name must not be null");
        }
        return Normalizer.normalize(raw, Normalizer.Form.NFC);
    }
}
~~~

**Do not use** `Normalizer.normalize(...)` to "fix" DNs coming from the directory before delete/rename operations without verifying matching rules and data compatibility requirements.

## 7. Which Special Characters Should Be Kept vs. Rejected?

Syntactically valid escaping **does not replace validation**. A name with commas, plus signs, leading/trailing spaces, or Unicode may be valid data; still, the application may enforce business and schema limits.

| Scenario | Recommended behavior |
| --- | --- |
| Name contains comma, plus, equals, or backslash. | Allow if valid for the domain; build DN via structured API. |
| Name contains Vietnamese, CJK, or non-BMP characters. | Check server/schema support; do not reject Unicode by default. |
| Empty or whitespace-only name. | Typically reject in application-level validation. |
| Name contains NUL, CR, LF, or control characters. | Typically reject by policy to prevent unmanageable data/log injection. |
| Name exceeds business length limit. | Reject explicitly; never silently truncate and alter the DN. |
| Name has leading/trailing spaces. | Pick an explicit policy: **preserve and escape**, or reject. Never silently `trim` and rename. |
| Name contains unpaired Unicode surrogates. | Reject invalid strings prior to UTF-8 encoding. |

### 7.1. Illustrative Validation Function

~~~java
public final class RdnValuePolicy {

    private RdnValuePolicy() {}

    public static String requireValidCommonName(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid cn");
        }

        // Count Unicode code points rather than UTF-16 code units.
        int count = value.codePointCount(0, value.length());
        if (count > 128) {
            throw new IllegalArgumentException("cn is too long");
        }

        // Iterate code points to detect control characters and
        // lone surrogates that do not form a valid Unicode scalar.
        for (int i = 0; i < value.length();) {
            int codePoint = value.codePointAt(i);
            if (Character.isISOControl(codePoint)
                    || (codePoint >= 0xD800 && codePoint <= 0xDFFF)) {
                throw new IllegalArgumentException(
                        "cn contains control or invalid Unicode characters");
            }
            i += Character.charCount(codePoint);
        }

        return value; // Preserve data as-is; no trim/lowercase.
    }
}
~~~

The `128 code point` limit is a **business example**, not a universal LDAP DN limit. Your LDAP server/schema may enforce different attribute value, length, and character rules. Applications should test real failure cases and apply one consistent rule across all **create/rename** paths.

### 7.2. Validation Tests

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RdnValuePolicyTest {

    @Test
    void retainsSyntaxCharactersWhenBusinessRulesAllow() {
        assertEquals(" Mai, Nguyễn ",
                RdnValuePolicy.requireValidCommonName(
                        " Mai, Nguyễn "));
    }

    @Test
    void rejectsControlsAndInvalidInput() {
        assertThrows(IllegalArgumentException.class,
                () -> RdnValuePolicy.requireValidCommonName(null));
        assertThrows(IllegalArgumentException.class,
                () -> RdnValuePolicy.requireValidCommonName("  "));
        assertThrows(IllegalArgumentException.class,
                () -> RdnValuePolicy.requireValidCommonName(
                        "Mai" + (char) 0 + "Nguyen"));
        assertThrows(IllegalArgumentException.class,
                () -> RdnValuePolicy.requireValidCommonName(
                        "Mai\nNguyen"));
        assertThrows(IllegalArgumentException.class,
                () -> RdnValuePolicy.requireValidCommonName(
                        String.valueOf((char) 0xD800)));
    }
}
~~~

Remember: **a name containing DN-significant characters is not automatically malicious**. If the application must support users with commas in their names, the right solution is escaping via `LdapNameBuilder`, not stripping commas from names.

## 8. Testing DNs Differs from Testing LDAP Filters

LDAP **DNs** and LDAP **search filters** do not share the same escape rules. This is one of the most common bug sources when handling usernames and display names with parentheses, asterisks, and backslashes.

Suppose a user submits:

~~~text
Mai*(Nguyễn)
~~~

Two distinct operations:

~~~java
// Using the value as cn inside a DN:
Name dn = LdapNameBuilder.newInstance("ou=dn-test")
        .add("cn", userInput)
        .build();

// Using the value as an assertion value in a search filter:
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=dn-test")
        .where("cn").is(userInput);
~~~

For the DN case, `Rdn`/`LdapNameBuilder` encodes the value per RFC 4514. For the filter case, Spring LDAP's `.is(userInput)` escapes the value per RFC 4515 (such as `*` and parentheses), preventing input from introducing wildcards or unintended filter branches.

### 8.1. Unit Testing Filter Value Escaping

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Locale;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.EqualsFilter;

class LdapFilterEscapingTest {

    @Test
    void escapingValueDoesNotIntroduceFilterOperators() {
        String raw = "Mai*(Nguyễn)";
        String encoded = new EqualsFilter("cn", raw)
                .encode()
                .toLowerCase(Locale.ROOT);

        assertTrue(encoded.startsWith("(cn="));
        assertTrue(encoded.contains("\\2a")); // literal *
        assertTrue(encoded.contains("\\28")); // (
        assertTrue(encoded.contains("\\29")); // )
    }
}
~~~

Never take `dn.toString()` from the DN case, paste it into a filter value, and assume it is safe or semantically right. When looking up by **DN**, use the `Name`-based lookup API once you know the exact entry, or use a filter expression matching the schema and target value.

### 8.2. Distinguishing Logic Errors from Permission Errors

If a lookup for a Unicode DN returns "entry not found", causes may include:

- Actual RDN data differs from the input string (diacritics/normalization differences).
- Relative DN has the wrong base or the OU moved.
- Server ACLs or referrals make the entry inaccessible.
- Entry was renamed while the client used a stale DN.
- Attribute schema/matching rule differs from assumptions.

**Never "solve" this by removing escaping and concatenating raw DNs.**

## 9. Integration Testing: Create, Read, Search, and Clean Up Entries

Unit tests verify Java syntax. Integration tests verify **server schema, matching rules, TLS, ACLs, and real LDAP behavior**.

### 9.1. Preparing an Isolated Directory

Use only an OU in a **test environment**, for example:

~~~text
dc=example,dc=org
└── ou=dn-test
    └── (entries created and deleted during tests)
~~~

The parent entry `ou=dn-test,dc=example,dc=org` must exist beforehand. The integration test account should only have add/read/search/delete permissions on the test OU (plus rename if rename tests exist), never a production admin account.

`application-ldap-test.yml` configured **by the learner in their own project**:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_TEST_URL:ldaps://ldap-test.example.org:636}
    base: ${LDAP_TEST_BASE_DN:dc=example,dc=org}
    username: ${LDAP_TEST_BIND_DN}
    password: ${LDAP_TEST_BIND_PASSWORD}
~~~

Never hardcode passwords in Git. LDAPS/StartTLS must be configured with trusted certificates in the JVM; never disable certificate validation for tests and risk carrying that config into production.

### 9.2. Integration Testing `LdapTemplate.bind` and `lookup`

JUnit 5 + Spring Boot example, running only when the learner explicitly enables `LDAP_INTEGRATION_TEST=true` and provides a test endpoint:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("ldap-test")
@EnabledIfEnvironmentVariable(
        named = "LDAP_INTEGRATION_TEST", matches = "true")
class UnicodeDnIntegrationTest {

    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void createsAndLooksUpEntryWithCommaAndVietnamese() {
        String cn = "Nguyễn, An-" + UUID.randomUUID();

        Name dn = LdapNameBuilder.newInstance("ou=dn-test")
                .add("cn", cn)
                .build();

        Attributes attrs = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);
        attrs.put("cn", cn);
        attrs.put("sn", "Test");

        boolean created = false;
        try {
            // ADD only inside the pre-existing test OU.
            ldapTemplate.bind(dn, null, attrs);
            created = true;

            String actualCn = ldapTemplate.lookup(
                    dn,
                    (AttributesMapper<String>) result ->
                            result.get("cn").get().toString());

            assertEquals(cn, actualCn);
        } finally {
            if (created) {
                // Delete the exact DN created by this test.
                ldapTemplate.unbind(dn);
            }
        }
    }
}
~~~

**Limitations of this example:** It requires a configured Spring Boot project, Spring LDAP, connection, and test OU; it does not provision a directory itself. Verify `objectClass` and required attributes against the server schema. If `bind` succeeds on the server yet the response is lost before `created` becomes `true`, the test entry may linger on the server; in CI, maintain tagged test-data reconciliation/cleanup rather than wiping an entire OU indiscriminately.

### 9.3. Testing Filter Search and Comparing with Lookup

After creating the entry, verify both read paths:

~~~java
// LOOKUP: exact relative DN is known.
String byDn = ldapTemplate.lookup(
        dn,
        (AttributesMapper<String>) attributes ->
                attributes.get("cn").get().toString());

// SEARCH: query by cn attribute, using builder to escape the value.
LdapQuery q = LdapQueryBuilder.query()
        .base("ou=dn-test")
        .where("cn").is(cn);

List<String> matches = ldapTemplate.search(
        q,
        (AttributesMapper<String>) attributes ->
                attributes.get("cn").get().toString());
~~~

This snippet illustrates code **inside the same test or service** where `dn`, `cn`, and `ldapTemplate` are already available; include imports for `java.util.List`, `LdapQuery`, and `LdapQueryBuilder`.

These two read paths **are not semantically identical**:

- `lookup(Name)` reads the entry at a specific DN, rather than finding every entry with that `cn` value.
- `search(...)` evaluates the filter under matching rules, base/scope, and ACLs, so it may return 0, 1, or many entries.
- If the server normalizes Unicode or compares `cn` case-insensitively, a search returning an entry does not prove the raw string and DN string match byte-for-byte.

Do not pick an arbitrary entry from search results as a definitive identity when multiple matches exist; if you need a stable identifier, use provider attributes such as `entryUUID`/`objectGUID`.

### 9.4. Testing Rename / Modify DN

Changing an RDN is a **Modify DN** operation, distinct from updating the `cn` attribute:

~~~java
Name oldDn = LdapNameBuilder.newInstance("ou=dn-test")
        .add("cn", "Mai, Nguyễn").build();
Name newDn = LdapNameBuilder.newInstance("ou=dn-test")
        .add("cn", "Mai+Nguyễn").build();

// Call only when oldDn exists as a TEST entry,
// newDn does not exist yet, and ACLs permit rename.
ldapTemplate.rename(oldDn, newDn);
~~~

This code illustrates the operation in a **test directory**; do not run it verbatim without first creating the source entry. In a complete integration test, verify:

1. Before rename, `lookup(oldDn)` succeeds.
2. After rename, `lookup(newDn)` succeeds and returns the expected entry.
3. `lookup(oldDn)` no longer resolves to the same entry (subject to referral/alias policy).
4. RDN attributes and stable IDs behave properly on the server.
5. Cleanup targets the **new DN** after rename succeeds, even if test assertions fail.

Directories may disallow renames or enforce specific RDN rules. Never assume Spring LDAP automatically updates group memberships or external systems referencing the old DN.

## 10. LDAP Server and Unicode Normalization: Test Against the Authoritative Source

### 10.1. Testing on a Real Server

Given `NFC` and `NFD` forms of the same display name:

1. Inside the test OU only, create an entry with the form dictated by current policy.
2. Look up by **real DN** and read back `cn`.
3. Search with `(cn=...)` using NFC and then NFD via the query builder.
4. Record whether the server returns the same entry and whether the read-back attribute was normalized.
5. Repeat for every supported provider; never extrapolate one LDAP server's behavior to all servers.

Do not create two entries whose DNs differ solely by normalization assuming the directory must treat them as distinct. Directories may detect collisions via their own matching rules/canonicalization. Tests must observe real behavior and clean up test data.

### 10.2. DNs Are Not Stable User IDs

If `cn=Mai\, Nguyễn,ou=people` is renamed to `cn=Mai Nguyen,ou=people`, the DN changes while the entity remains the same person. Therefore:

- **Never use an escaped DN string** as an immutable foreign key between LDAP and a database if rename/move operations exist.
- For RFC 4530-compliant directories, consider `entryUUID`; for Active Directory, consider `objectGUID` while decoding its 16 binary bytes accurately.
- When using repositories/ODM, `@Id Name dn` represents the **directory DN**, not an auto-increment or stable business ID.
- When comparing data across servers, account for source namespaces and synchronization/replication rules.

## 11. Combined Testing with Spring Data LDAP ODM and Repositories

In Spring Data LDAP, entities typically carry the DN via `@Id` and may use `@DnAttribute` to map RDNs:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
        base = "ou=dn-test",
        objectClasses = {
                "top", "person", "organizationalPerson", "inetOrgPerson"
        })
public class TestPersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "cn")
    @DnAttribute(value = "cn", index = 0)
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public TestPersonEntry() {}

    // Getters, setters, and constructors per project conventions.
}
~~~

For this entity, **never assign a DN from manually concatenated strings**. When creating new entities, verify how ODM computes the DN from `@DnAttribute(index=0)`, `@Id` state, and `@Entry.base` in your Spring Data LDAP version. When reading existing entries, verify:

| Scenario | What to assert |
| --- | --- |
| `cn` contains a comma. | `commonName` returns the exact raw value; `dn` still holds a valid RDN. |
| `cn` contains a plus sign. | Mapped as a single `cn` string, not parsed as a multi-valued RDN. |
| `cn` contains Unicode. | ODM preserves diacritics and encoding per policy. |
| Entry was renamed. | DN on the re-read entity reflects the new name; stale cached DNs are not trusted as identity. |
| `@Id` set to wrong DN before `save`. | Does not create/write into another OU; repositories are not treated as authorization controls. |
| Field outside schema is not written. | Server/ACLs reject appropriately; test preserves other attributes. |

**Important:** `LdapRepository.save(entity)` should not be assumed to perform an automatic upsert based on actual server entry existence. In many implementations, a populated DN/`@Id` marks the object as existing; to test creation on new entities, configure `@DnAttribute`/newness detection properly. Special-character DN tests should cover repository create/update flows if the real app uses ODM for writes.

## 12. Testing LDIF and Command-Line Tools

### 12.1. DNs in LDIF

LDIF uses a different representation from Java `LdapName.toString()`. Specifically, DN values containing non-ASCII characters may require **Base64** encoding on a `dn::` line.

ASCII example with a comma in the **`cn` value**, escaped as a DN string:

~~~ldif
dn: cn=Mai\, Nguyen,ou=dn-test,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
cn: Mai, Nguyen
sn: Test
~~~

With accented names like `Nguyễn`, use a reliable LDIF export tool or RFC 2849-compliant Base64 encoding; **never** replace Vietnamese diacritics with question marks or strip accents to force ASCII. A `dn::` line holds the Base64 encoding of the **entire properly formatted DN string**, distinct from RDN escaping.

### 12.2. Verifying with `ldapsearch`

Against an authorized test directory:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "cn=lab-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=dn-test,dc=example,dc=org" -s one \
  "(objectClass=inetOrgPerson)" dn cn sn
~~~

Inspect the DN returned by the server and compare it with `LdapTemplate.lookup(...)` output. `-W` prompts interactively for the password; never put secrets directly on the command line. When CLI and Java results diverge, inspect base/scope, bind account, ACLs, TLS, attribute projection, and Unicode matching rules.

For exact-DN lookups, supply a properly structured/escaped DN and **quote it appropriately in the shell**. Shell quoting protects the command interpreter; it **does not replace** RFC 4514 or RFC 4515 escaping.

## 13. Acceptance Testing Matrix

| Group | Data or operation | Expectation |
| --- | --- | --- |
| Comma | `Mai, Nguyễn`. | `cn` RDN contains exact value; base unchanged. |
| Plus sign | `An+Minh`. | Single `cn` value, does not become a multi-valued RDN. |
| Equals sign | `QA=Automation`. | Does not split into a new attribute pair. |
| Backslash | `An\Bình`. | Re-parsing preserves the original backslash. |
| Quotes / semicolon | `"Mai"`, `An;Minh`. | Round-trip succeeds or server rejection reason is explicitly documented. |
| Leading `#` | `#Thủy`. | Does not turn into an unintended hex RDN. |
| Spaces | ` Lan`, `Lan `. | Preserved or rejected per policy; never silently trimmed. |
| Vietnamese Unicode | `Đặng Thị Mỹ`. | JNDI round-trip and integration read-back succeed. |
| Non-Latin Unicode | `李小龍`. | Unit parser tests do not assume ASCII. |
| Non-BMP Unicode | `Nguyễn 👩‍💻`. | No code points lost; server may enforce its own policy. |
| NFC/NFD | Same display name in two forms. | Normalization policy and server matching behavior explicitly recorded. |
| DN-like string | `cn=Admin,ou=services` as `cn` value. | Builder keeps RDN count and base intact. |
| Filter injection | `Mai*(Nguyễn)`. | Filter builder treats `*`/`(`/`)` as literals. |
| Control characters | Null, CR, LF, lone surrogate. | Rejected by validation per application policy. |
| Wrong base | Duplicated `dc=example,dc=org` in DN. | Test catches lookup error; never "fix" by removing escaping. |
| Rename DN | Rename within test OU. | New DN resolves; cleanup deletes new DN; nothing left behind. |
| Missing ACL | Account denied read/create. | Distinguishes missing permissions from missing data. |
| Invalid schema | Missing `sn` for `person`. | Server rejects; do not misreport schema failures as DN escaping bugs. |

### 13.1. Organizing Tests to Save Effort

- **Unit tests:** validate `LdapNameBuilder`, `Rdn`, escaping, and Unicode normalization fast without a server.
- **Integration tests:** validate `bind`, `lookup`, `search`, `rename`/`unbind`, schema/ACLs, TLS, and data consistency against a test directory.
- **Compatibility tests:** repeat the same sample set across every supported LDAP server; never extrapolate OpenLDAP behavior to Active Directory or vice versa.
- **Security tests:** ensure HTTP callers cannot choose base DN/attribute/scope, read-only accounts cannot write, and sensitive DNs or PII never leak in logs.

Never treat a passing `Rdn.escapeValue` unit test as sufficient proof that Java, the server, the user management system, and the database agree on the exact same identifier.

## 14. Troubleshooting Common Errors

| Symptom | Possible cause | Check / fix |
| --- | --- | --- |
| `InvalidNameException` when DN has a comma. | Raw string concatenation lacking context escaping. | Use `LdapNameBuilder.add("cn", value)`; unit test RDN count. |
| Plus-containing name splits into multi-valued RDN. | Unescaped `cn=An+Minh`. | Use `Rdn`/builder; assert `getValue()`. |
| Name loses leading/trailing spaces. | Code calls `trim`/`strip` outside policy. | Define explicit policy and test raw values. |
| Unicode looks identical yet lookup fails. | NFC/NFD, matching rules, stale DN, or differing code points. | Inspect/compare code points with PII protection in tests; check real DN. |
| Mojibake / question marks. | Wrong charset in LDIF generation or external reads. | Use UTF-8 for text and Base64 LDIF when required. |
| Filter returns unexpectedly many results. | Input concatenated into filter or misapplied wildcard. | Use `LdapQueryBuilder.where(...).is(value)`. |
| Lookup reads the wrong OU. | Relative DN and context base miscombined. | Check `spring.ldap.base` and real DN. |
| LDAP code **32** (`noSuchObject`). | Missing DN, rename, wrong base, or specific ACL. | Verify with the same account before blaming Unicode. |
| LDAP code **50** (`insufficientAccessRights`). | Account lacks search/read/write permission. | Inspect server ACLs rather than switching arbitrarily to admin. |
| LDAP code **65** (`objectClassViolation`). | Missing required field or schema mismatch. | Check `objectClass`/`cn`/`sn`. |
| Rename succeeds yet cleanup fails. | Test still references old DN. | Track target DN and clean up at the new location. |
| Duplicate records after migration. | Used DN string/username as stable ID; normalization changed. | Use provider stable IDs and reconciliation procedures. |

## 15. Practice Exercises

A test directory uses `spring.ldap.base=dc=company,dc=internal` and OU `ou=dn-test`. The application needs to create `inetOrgPerson` entries with `cn` values:

~~~text
1.  Mai, Nguyễn
2.  An+Minh
3.  QA=Automation
4.  "Thúy"
5.  #Hà
6.   Lan
7.  Lan␠                (␠ denotes a trailing space)
8.  Đặng Thị Mỹ
9.  李小龍
10. Nguyễn 👩‍💻
~~~

**Tasks:**

1. Explain why concatenating `"cn=" + value + ",ou=dn-test"` fails for several values above.
2. Write `personDn(value)` using `LdapNameBuilder.newInstance(...).add("cn", value).build()`.
3. Write a `@ParameterizedTest` asserting the total RDN count is right, `Rdn.getValue()` is unchanged, and re-parsing succeeds.
4. Contrast `cn=An\+Minh` with `cn=An+uid=Minh`.
5. Produce NFC and NFD forms of `Nguyễn` with `Normalizer` and verify their UTF-8 bytes can differ.
6. Write validation rejecting control characters without **stripping** commas, plus signs, or Vietnamese diacritics.
7. Write an `LdapTemplate.bind`/`lookup` test against the test OU ensuring cleanup runs even when assertions fail.
8. Search with `LdapQueryBuilder.where("cn").is(value)`; why aren't search results always equivalent to DN lookup?
9. Design a test renaming `cn=Mai\, Nguyễn` to `cn=Mai\+Nguyễn` without leaving an entry behind afterward.
10. Explain how to distinguish DN syntax errors, schema errors, ACL errors, and Unicode matching errors on a real directory.

**Suggested answers:**

- Unescaped `,` and `+` can alter DN structure; pass them to the builder as **RDN values**, not raw DN strings.
- Unit tests should assert `getRdn(size-1).getValue()` and component count rather than comparing `toString()` alone.
- `cn=An\+Minh` is one `cn=An+Minh` value, whereas `cn=An+uid=Minh` is a multi-valued RDN.
- NFC/NFD differ in code-point/UTF-8 representation; normalizing new names requires an explicit policy and server matching-rule tests.
- Integration tests use a dedicated OU, `bind` then `lookup`, and clean up by real DN; never run on production.
- Searching by `cn` evaluates matching rules/filters and can return multiple entries; looking up by `Name` reads one specific DN location.
- Changing an RDN is a rename/Modify DN operation; verify the new DN, permissions, schema, and references before considering the test complete.

## 16. Key Takeaways

**DNs containing special characters and Unicode must be tested at both layers: Java/JNDI and a real directory.** Use `LdapNameBuilder` or `Rdn` instead of string concatenation; test round-tripping of original values, RDN count, and base; use `LdapQueryBuilder` separately for **filter values**. Unicode NFC/NFD is a data and matching-rule policy concern, not merely an escaping issue.

In Spring Data LDAP, DNs also tie into `@Id`/`@DnAttribute`, repositories, renames, and CRUD. Build a matrix of unit + integration tests with an isolated OU, accurate schema/ACLs, TLS, controlled test cleanup, and provider-specific stable IDs when syncing. A DN string that "looks right" is not enough: verify name structure, attribute values, and server behavior.

### References

- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514)
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 2849 — LDAP Data Interchange Format (LDIF)](https://www.rfc-editor.org/rfc/rfc2849)
- [Spring LDAP — Distinguished Names](https://docs.spring.io/spring-ldap/reference/basic.html)
- [Spring LDAP — Query Builder](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [Java SE — LdapName](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapName.html)
- [Java SE — Rdn](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/Rdn.html)
- [Java SE — Normalizer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/Normalizer.html)
