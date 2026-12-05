# Extensible Matching and Checking Server Support

## 1. When Regular Equality Filters Are Not Enough

A regular LDAP filter such as:

```text
(cn=Linh Nguyen)
```

is compared using the default equality matching rule declared by the schema for the `cn` attribute. For `cn`, common schemas typically specify `caseIgnoreMatch`, so queries may be case-insensitive.

However, a business requirement may need a different comparison rule:

- Searching names **case-sensitively**.
- Comparing DNs under DN semantics rather than string comparison.
- Comparing numbers using integer syntax.
- Comparing timestamps using a Generalized Time matching rule.
- Matching against attributes embedded in an entry's DN in addition to regular entry attributes.

LDAP supports **extensible matching** through the `extensibleMatch` filter item. It allows the client to specify which matching rule to use when comparing an assertion value against attribute values.

Example:

```text
(cn:caseExactMatch:=Linh Nguyen)
```

This filter asks the server to use `caseExactMatch` for `cn`, instead of the attribute's default equality rule.

Within the **SPRING_DATA_LDAP** module, Spring Data LDAP provides repositories and ODM to map LDAP entries to Java, while Spring LDAP provides `LdapTemplate` and query builders for searching. Extensible matching operates at the LDAP Search filter layer. The application must construct valid filters, choose rules compatible with the schema, and verify whether the target server actually supports that rule/attribute combination.

### Learning Objectives

After this lesson, you will be able to:

1. Explain how matching rules and `extensibleMatch` differ from standard equality filters.
2. Read the syntax `(attribute[:dn][:matchingRule]:=assertionValue)`.
3. Choose a matching rule matching the attribute and assertion value syntax.
4. Use a rule name or OID inside a filter.
5. Distinguish `:dn` from the `distinguishedNameMatch` matching rule.
6. Discover schemas via `subschemaSubentry`, `matchingRules`, and `matchingRuleUse`.
7. Explain why Root DSE has no standard `supportedMatchingRules` attribute.
8. Use `LdapQueryBuilder.filter(format, params)` or JNDI parameterized search to send filters safely.
9. Write integration tests verifying matching rules against the target LDAP server.

## 2. What Is a Matching Rule?

LDAP stores attribute values according to a syntax, though syntax and comparison rules are two distinct concepts:

- **Syntax** defines the shape/data type of a value, such as Directory String, Integer, Distinguished Name, or Generalized Time.
- **Matching rule** defines how a stored value is compared with an assertion value during Search/Compare and certain other operations.

An attribute type can declare default matching rules:

```text
attributeType:
  EQUALITY  caseIgnoreMatch
  ORDERING  caseIgnoreOrderingMatch
  SUBSTR    caseIgnoreSubstringsMatch
```

When a filter uses equality:

```text
(cn=Linh Nguyen)
```

the server uses the equality matching rule defined for `cn`. When a filter uses extensible matching:

```text
(cn:2.5.13.5:=Linh Nguyen)
```

the client requests the matching rule with OID `2.5.13.5`, which is `caseExactMatch`, provided the server recognizes that rule and supports applying it to this attribute/syntax.

### 2.1. A Matching Rule Is Not a Schema Attribute

A matching rule is not a user attribute stored on an entry like `cn` or `mail`. It is a schema definition describing how comparisons work. An OID identifies the matching rule; the server implements the evaluation logic.

A matching rule specifies:

- A descriptive name, such as `caseExactMatch`.
- An OID, such as `2.5.13.5`.
- The assertion value syntax.
- The comparison purpose/category supported by the rule.

### 2.2. Extensible Matching Is Not `extensibleObject`

Two similar-sounding terms mean different things:

| Concept | Meaning |
| --- | --- |
| **Extensible matching / `extensibleMatch`** | A filter item type allowing clients to specify a matching rule when searching. |
| **`extensibleObject` object class** | An auxiliary object class allowing an entry to carry user attributes per its schema rules. |

Adding `extensibleObject` to an entry does not enable extensible matching on the server. Conversely, using `extensibleMatch` does not require entries to carry the `extensibleObject` object class.

## 3. `extensibleMatch` Syntax per RFC 4515

The filter has two main forms:

```text
(attribute[:dn][:matchingRule]:=assertionValue)

([:dn]matchingRule:=assertionValue)
```

Examples:

```text
(cn:caseExactMatch:=Linh Nguyen)
(cn:2.5.13.5:=Linh Nguyen)
(cn:dn:2.5.13.5:=Linh Nguyen)
(:2.5.13.2:=Linh)
```

Components:

| Component | Meaning |
| --- | --- |
| `attribute` | Attribute type to compare; may be omitted in the generic form. |
| `:dn` | Requests also inspecting AVAs inside the entry's DN. |
| `:matchingRule` | Descriptor name or OID of the matching rule. |
| `:=` | Delimiter for `extensibleMatch`. |
| `assertionValue` | Value interpreted according to the matching rule's syntax. |

Per the grammar, the order is attribute, optional `:dn`, optional `:matchingRule`, then `:=` and the assertion value. Never reorder these components arbitrarily.

### 3.1. Omitting `matchingRule` Can Still Be an `extensibleMatch`

Example:

```text
(cn:=Linh Nguyen)
```

If `matchingRule` is omitted, `type` must be present and the server performs an equality match for that attribute. Consequently, this filter **does not select a new comparison rule**; it uses `cn`'s default equality matching rule.

### 3.2. Omitting `attribute` Applies the Rule Across Compatible Attributes

Example:

```text
(:2.5.13.2:=Linh)
```

When `attribute` is omitted, the server compares the assertion value against every attribute on the entry that supports that matching rule. This can broaden matches unexpectedly and consume significant resources; use it only when business logic genuinely requires searching across multiple attributes.

### 3.3. What Does `:dn` Mean?

Example:

```text
(cn:dn:2.5.13.5:=Engineering)
```

`dnAttributes` is set to TRUE. In addition to regular entry attributes, the server applies the comparison to the AttributeValueAssertions inside the entry's DN. With the filter above, AVAs of type `cn` inside the DN are also checked.

`:dn` does **not** mean:

- Using the `distinguishedNameMatch` matching rule.
- Comparing the entry's entire DN against the assertion value.
- Automatically finding all descendant entries under a DN.

It is simply a flag requesting inspection of naming attributes embedded in the entry's distinguished name. By default, this flag is FALSE.

## 4. Common Matching Rules

Matching rules are identified by OID. Several standard rules per RFC 4517:

| Matching rule | OID | Meaning | Example Suitable Data Type |
| --- | --- | --- | --- |
| `caseIgnoreMatch` | `2.5.13.2` | Case-insensitive equality per LDAP string-prep rules. | Directory String. |
| `caseExactMatch` | `2.5.13.5` | Case-sensitive equality. | Directory String. |
| `distinguishedNameMatch` | `2.5.13.1` | Compares two DNs under DN semantics. | Distinguished Name. |
| `integerMatch` | `2.5.13.14` | Compares integer values. | Integer. |
| `generalizedTimeMatch` | `2.5.13.27` | Compares Generalized Time timestamps. | Generalized Time. |
| `caseIgnoreSubstringsMatch` | `2.5.13.4` | Case-insensitive substring string comparison. | Directory String; assertion syntax is Substring Assertion. |

These examples do not mean every rule applies to every attribute. The assertion value must obey the syntax required by the rule, and the attribute's syntax must be compatible with the rule.

### 4.1. `caseIgnoreMatch` and `caseExactMatch`

Suppose the directory has two entries:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen

dn: uid=linh-upper,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh-upper
cn: LINH NGUYEN
sn: Nguyen
```

If the schema allows applying both rules to `cn`:

```text
(cn:2.5.13.2:=Linh Nguyen)
  -> can match both entries because caseIgnoreMatch is case-insensitive.

(cn:2.5.13.5:=Linh Nguyen)
  -> matches only the entry whose cn has the exact casing "Linh Nguyen".
```

`caseExactMatch` still follows the matching rule's string-preparation rules for assertions and values. Do not equate it with Java's `String.equals` across all Unicode or whitespace edge cases.

### 4.2. `distinguishedNameMatch`

A group's `member` attribute can hold full DNs:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
```

You can write:

```text
(member:2.5.13.1:=uid=linh,ou=people,dc=example,dc=org)
```

to explicitly request `distinguishedNameMatch`. In common schemas, the default equality matching rule of DN-valued attribute `member` is already `distinguishedNameMatch`, so the explicit rule example may behave identically to regular equality. The benefit of the explicit rule is making the requested semantics clear.

If the assertion value contains characters needing escaping in filter strings, filter-encode the assertion value per RFC 4515. When using Spring query parameters or JNDI filter arguments, let the parameterized API encode the value; never pre-encode and then encode a second time.

### 4.3. `integerMatch` and `generalizedTimeMatch`

Do not use `caseExactMatch` on an attribute with Integer syntax. Likewise, assertions for `generalizedTimeMatch` must use a timestamp format accepted by that syntax.

Illustrative examples:

```text
(uidNumber:2.5.13.14:=1001)
(createTimestamp:2.5.13.27:=20261126120000Z)
```

Only use these filters if the server schema declares those attributes with compatible syntax and permits the matching rule. Example attribute names do not guarantee identical schemas across every directory.

## 5. The Matching Rule Must Fit the Syntax

A rule may be recognized by the server yet incompatible with the specified attribute. For example:

```text
(uidNumber:2.5.13.5:=1001)
```

is semantically invalid if `uidNumber` has Integer syntax while `caseExactMatch` requires Directory String.

When evaluating `extensibleMatch`, verify three things:

1. The server recognizes the matching rule ID (descriptor or OID).
2. The matching rule is compatible with the attribute type and its syntax.
3. The assertion value can be parsed under the matching rule's assertion syntax.

RFC 4511 states that a filter item can evaluate to **Undefined** if the matching rule is unrecognized, incompatible with the attribute type, or the assertion value is invalid. Search returns only entries where the filter evaluates to TRUE. Therefore, an unsupported filter can return empty results without necessarily throwing an obvious syntax error.

## 6. Inspecting Schema: `matchingRules` and `matchingRuleUse`

An LDAP schema can publish:

- `matchingRules`: matching rule definitions, including OID, name, and assertion syntax.
- `matchingRuleUse`: definitions indicating which attribute types a matching rule applies to via its `APPLIES` list.
- `attributeTypes`: syntax and default matching rules (`EQUALITY`, `ORDERING`, `SUBSTR`) of each attribute type.

These schema attributes are operational attributes, so clients must request them explicitly in Search.

### 6.1. Starting from Root DSE

Root DSE may publish `subschemaSubentry` pointing to the DN of the subschema entry governing Root DSE. Other standard Root DSE attributes include `namingContexts`, `supportedControl`, `supportedExtension`, `supportedFeatures`, `supportedLDAPVersion`, and `supportedSASLMechanisms`.

Example using the OpenLDAP command-line client to read Root DSE:

```bash
ldapsearch -LLL -x -H "ldaps://ldap-test.example.org:636" \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "" -s base "(objectClass=*)" \
  subschemaSubentry namingContexts supportedLDAPVersion \
  supportedControl supportedExtension supportedFeatures
```

This command uses an empty base and `base` scope to read Root DSE. Substitute your test endpoint and bind DN.

**There is no standard Root DSE attribute named `supportedMatchingRules`.** `extensibleMatch` is a filter item inside LDAP SearchRequest, not an LDAP control or extended operation. Therefore, you cannot conclude a server supports a matching rule by looking up OIDs in `supportedControl` or `supportedExtension`.

### 6.2. Reading the Subschema Entry

If Root DSE returns:

```text
subschemaSubentry: cn=Subschema
```

query using that exact DN:

```bash
ldapsearch -LLL -x -H "ldaps://ldap-test.example.org:636" \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "cn=Subschema" -s base "(objectClass=subschema)" \
  matchingRules matchingRuleUse attributeTypes
```

The DN in the example is illustrative. Always use the `subschemaSubentry` value returned by the server; never assume every server uses `cn=Subschema`.

### 6.3. Fetching the Subschema Governing a Specific Entry

RFC 4512 notes that subschemas can apply to a specific subtree of the directory. If you need to verify rules for an entry in a particular OU:

1. Read that entry with `base` scope and request the operational attribute `subschemaSubentry`.
2. Use the returned DN to Search with `base` scope and filter `(objectClass=subschema)`.
3. Request `matchingRules`, `matchingRuleUse`, and `attributeTypes`.

Do not assume the subschema pointed to by Root DSE always governs every naming context or entry on the server.

### 6.4. How to Read Schema Output

Example rule definition:

```text
( 2.5.13.5
  NAME 'caseExactMatch'
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.15 )
```

Example `matchingRuleUse` showing which attributes a rule applies to:

```text
( 2.5.13.5
  NAME 'caseExactMatch'
  APPLIES ( cn $ sn ) )
```

This illustrates schema syntax; the actual `APPLIES` list is published by the server. Verify whether your target attribute type appears in the appropriate list.

**Note:** `matchingRuleUse` is metadata servers may publish when supporting `extensibleMatch`; the RFC permits servers to omit it. RFC 4512 also states clients should not assume published schemas are exhaustive, that the server supports everything published, or that it rejects everything unpublished. Schema discovery is one piece of evidence, not a substitute for active testing.

## 7. Verifying Server Support

Do not infer capabilities solely from vendor name or version. Even servers in the same product family can differ due to:

- Version and schema configuration.
- Custom matching rules, plugins, or modules installed.
- ACLs of the bind identity.
- The naming context/subschema being queried.
- Attribute syntax and `matchingRuleUse`.
- The specific replica or endpoint the application connects to.

A verification procedure:

```text
1. Connect using the application's exact endpoint, TLS, and bind identity.
2. Read Root DSE and subschemaSubentry.
3. Read matchingRules, matchingRuleUse, and attributeTypes.
4. Confirm rule ID, syntax, and APPLIES for the attribute.
5. Run an active probe with a known-outcome fixture.
6. Record endpoint, server version, bind identity, and results.
7. If unsupported, choose a business-appropriate fallback.
```

### 7.1. Active Probe with Test Data

To test `caseExactMatch` on `cn`, create two fixtures differing only in letter case:

```ldif
dn: uid=probe-exact,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: probe-exact
cn: Linh Nguyen
sn: Nguyen

dn: uid=probe-upper,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: probe-upper
cn: LINH NGUYEN
sn: Nguyen
```

First verify the data exists and the bind identity can read both entries. Then run:

```text
(cn:2.5.13.2:=Linh Nguyen)
  expected: probe-exact and probe-upper

(cn:2.5.13.5:=Linh Nguyen)
  expected: probe-exact
```

If neither a normal equality filter nor `caseIgnoreMatch` finds both fixtures, the test has not yet proven support or lack thereof—the DN, base, ACL, or fixture may be wrong. If the baseline finds both yet the extensible filter returns nothing or throws an error, investigate matching rule support and applicability.

### 7.2. Probe Results Are Not Just Pass/Fail

| Outcome | Interpretation |
| --- | --- |
| Schema lists rule and `APPLIES`; probe succeeds | Strong evidence for the tested endpoint/rule/attribute/identity combination. |
| Schema lists rule, no `matchingRuleUse` | Insufficient applicability info; needs active probe and server docs. |
| Schema omits rule, yet probe succeeds | Server may support an unpublished rule; document actual behavior and vendor/version. |
| Probe returns empty, baseline also empty | Test fixture or search setup invalid; inconclusive. |
| Baseline succeeds, extensible filter empty | Rule may be unsupported, incompatible with syntax, or assertion malformed. |
| Server returns `inappropriateMatching`/`unwillingToPerform` | Check matching rule, syntax, attribute applicability, and implementation. |

A filter invalid under matching semantics may evaluate to Undefined instead of making Search return an explicit error. Therefore, active probes must include a **positive baseline** and fixtures with expected matches.

## 8. Using `extensibleMatch` with Spring LDAP

### 8.1. `LdapQueryBuilder` for Filter Formats and Parameters

Spring LDAP provides `LdapQueryBuilder.filter(String filterFormat, Object... params)`. It accepts a `MessageFormat`-style filter format and encodes parameters using `LdapEncoder.filterEncode`.

This keeps the extensible filter structure fixed while assertion values remain dynamic data:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

String searchName = request.getName();

LdapQuery exactNameQuery = query()
    .base("ou=people")
    .filter("(cn:2.5.13.5:={0})", searchName);

List<String> uids = ldapTemplate.search(
    exactNameQuery,
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("uid").get()
);
```

In this example:

- The `cn` attribute is hardcoded in source code.
- Matching rule OID `2.5.13.5` is chosen from controlled code/configuration.
- `searchName` is a dynamic assertion value encoded by Spring.
- Base `ou=people` bounds the Search scope.

### 8.2. Why Not `where().is()`?

`LdapQueryBuilder.where` supports common criteria such as equality, greater-than-or-equal, less-than-or-equal, like, presence, and not. That fluent API does not provide an arbitrary matching rule parameter for `extensibleMatch`.

When `extensibleMatch` is needed, use `filter(format, params)` with application-fixed structure. Never concatenate input into `filter(String hardcodedFilter)`, because the raw string overload does not validate or escape strings.

Derived queries in `LdapRepository` are convenient for common search conditions, but have no parameter to supply arbitrary matching rule OIDs. For `extensibleMatch`, place the query in a custom repository implementation or a service using `LdapTemplate`/`LdapClient`, keeping rules and attributes in controlled code.

### 8.3. Never Use Caller-Supplied Matching Rule IDs

Never write:

```java
String filter = "(" + request.getAttribute()
    + ":" + request.getMatchingRule()
    + ":=" + request.getValue() + ")";
```

Callers must not control:

- Attribute descriptions.
- Matching rule descriptors/OIDs.
- The `:dn` flag.
- Search base and scope.

Map business choices to an allowlisted configuration:

```java
enum NameSearchMode {
    CASE_INSENSITIVE("2.5.13.2"),
    CASE_SENSITIVE("2.5.13.5");

    private final String matchingRuleOid;

    NameSearchMode(String matchingRuleOid) {
        this.matchingRuleOid = matchingRuleOid;
    }

    String matchingRuleOid() {
        return matchingRuleOid;
    }
}
```

If multiple attributes are needed, define a separate attribute allowlist. Never let APIs accept arbitrary OIDs and run filters across the entire subtree.

## 9. Using `LdapEncoder` When Building Raw Filters

Some legacy code uses the raw filter string overload of `LdapTemplate.search`. In that case, the application must encode the assertion value exactly once:

```java
import org.springframework.ldap.support.LdapEncoder;

String searchName = request.getName();
String safeValue = LdapEncoder.filterEncode(searchName);

String filter = "(cn:2.5.13.5:=" + safeValue + ")";

List<String> uids = ldapTemplate.search(
    "ou=people",
    filter,
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("uid").get()
);
```

Only `searchName` is encoded. Attribute, OID, and filter structure are code-defined literals.

### 9.1. Do Not Encode Twice

If you write:

```java
query().filter("(cn:2.5.13.5:={0})", searchName);
```

Spring already encodes the parameter. Do not call `LdapEncoder.filterEncode` beforehand and pass the already-encoded string as the parameter. Doing so turns backslashes in escape sequences into literal backslash data and alters the assertion value.

### 9.2. JNDI Parameterized Search

JNDI provides a `DirContext.search` overload accepting a filter expression and argument array:

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn"});

NamingEnumeration<SearchResult> results = context.search(
    "ou=people",
    "(cn:2.5.13.5:={0})",
    new Object[] {searchName},
    controls
);

try {
    while (results.hasMore()) {
        SearchResult result = results.next();
        // Process results.
    }
} finally {
    results.close();
}
```

The provider substitutes the parameter with an appropriately encoded assertion value. Never substitute `{0}` manually with `String.replace` or `String.format`. Attributes and matching rules must remain fixed or come from an allowlist.

## 10. Example Using `:dn` to Match Attributes in the DN

Suppose an entry has DN:

```text
cn=Engineering,ou=groups,dc=example,dc=org
```

That entry might have a `description` attribute different from its RDN name. The filter:

```text
(cn:dn:2.5.13.5:=Engineering)
```

matches `cn` on the entry and also inspects the `cn=Engineering` AVA in the DN.

In Spring LDAP:

```java
LdapQuery queryByDnAttribute = query()
    .base("ou=groups")
    .filter("(cn:dn:2.5.13.5:={0})", "Engineering");
```

You do not need to duplicate an artificial `cn` attribute just to query a DN component; `:dn` instructs the server to check naming attributes. However, the server must support `extensibleMatch` and the specified rule.

## 11. Searching by a DN-Valued Attribute

Another case is an attribute holding a full DN, such as `member`:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
```

`member` has Distinguished Name syntax and typically uses `distinguishedNameMatch`. You can request it explicitly:

```java
Name memberDn = LdapNameBuilder
    .newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("uid", "linh")
    .build();

LdapQuery groups = query()
    .base("ou=groups")
    .filter("(member:2.5.13.1:={0})", memberDn.toString());
```

Here `memberDn` is a safely constructed DN value; `LdapQueryBuilder.filter(format, params)` filter-encodes the DN string when inserting it as the assertion value. Do not manually filter-encode it before passing it as a parameter.

## 12. Comparing `extensibleMatch` with Other Filters

| Filter | Example | Meaning |
| --- | --- | --- |
| Equality | `(cn=Linh Nguyen)` | Uses the attribute's default equality matching rule. |
| Greater-or-equal | `(uidNumber>=1000)` | Uses the attribute's ordering matching rule. |
| Approximate | `(cn~=Linh Nguyen)` | Uses an approximate algorithm per implementation; semantics may depend on server. |
| Substring | `(cn=Lin*)` | Uses the default substring matching rule. |
| Extensible | `(cn:2.5.13.5:=Linh Nguyen)` | Explicitly specifies a matching rule. |

Extensible matching does not automatically mean:

- Fuzzy search or phonetic search. Only if a corresponding matching rule exists and is supported by the server.
- Full-text search.
- Substring search. You must pick a suitable rule and assertion syntax.
- Extending the schema or inventing new matching rules.

It is simply a way to select an existing, server-implemented matching rule for a specific assertion.

## 13. Performance and Search Scope

Extensible matching can be expensive if:

- Attribute is omitted, forcing the server to inspect multiple attributes.
- Search base is overly broad.
- The matching rule lacks a corresponding index.
- The assertion rule requires complex normalization or comparison.
- Result sets can be large and the application sets no count limit.

Do the following:

1. Specify the attribute whenever business logic knows which attribute to search.
2. Constrain the base DN and search scope.
3. Set reasonable count/time limits.
4. Check indexes and query performance in vendor documentation.
5. Measure latency against realistic data volumes.
6. Avoid attributeless queries unless genuinely necessary.

Never assume having an index for default equality means the server maintains optimal indexes for every extensible matching rule.

## 14. Testing Extensible Matching with JUnit

The test below is a **contract/integration test** for an LDAP test server. The fixture must include two users:

- `uid=probe-exact`, `cn=Linh Nguyen`.
- `uid=probe-upper`, `cn=LINH NGUYEN`.

The test server schema must allow applying both `caseIgnoreMatch` and `caseExactMatch` to `cn`.

```java
package com.example.directory;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

@SpringBootTest
class ExtensibleMatchIT {

    @Autowired
    private LdapTemplate ldapTemplate;

    private List<String> searchByFilter(String filterFormat,
                                        String assertionValue) {
        LdapQuery ldapQuery = query()
            .base("ou=people")
            .filter(filterFormat, assertionValue);

        return ldapTemplate.search(
            ldapQuery,
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("uid").get()
        );
    }

    @Test
    void caseExactAndCaseIgnoreUseDifferentRules() {
        // Baseline equality filter verifies the fixture and read permissions first.
        LdapQuery baselineQuery = query()
            .base("ou=people")
            .where("cn").is("Linh Nguyen");
        List<String> baseline = ldapTemplate.search(
            baselineQuery,
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("uid").get()
        );

        assertThat(baseline)
            .containsExactlyInAnyOrder("probe-exact", "probe-upper");

        List<String> exact = searchByFilter(
            "(cn:2.5.13.5:={0})", "Linh Nguyen");

        assertThat(exact).containsExactly("probe-exact");
    }
}
```

This test verifies:

- The LDAP server locates the fixtures using `caseIgnoreMatch`.
- `caseExactMatch` distinguishes letter case differences.
- Assertion parameters are passed through the query builder.
- Results are evaluated by the directory, not Java client-side string comparison.

If the test server does not support `extensibleMatch` or forbids `caseExactMatch` on `cn`, the test will fail. That is a useful contract-test signal; verify schema, server capabilities, and fixtures before diagnosing the root cause.

### 14.1. Testing DN Attributes

To test `:dn`, create a fixture with RDN `cn=Engineering` and another entry that only has attribute `cn=Engineering` without that AVA in its DN. Then compare:

```text
(cn:2.5.13.5:=Engineering)
(cn:dn:2.5.13.5:=Engineering)
```

The second filter can additionally match the entry carrying `cn=Engineering` in its DN. Design the fixture so only attribute location differs, proving `dnAttributes` semantics cleanly.

### 14.2. Testing Unsupported Rules

Never deliberately send random OIDs to production. On an isolated test server, you can verify behavior when a matching rule is unrecognized:

- The server may evaluate the filter item to Undefined, omitting entries from results.
- Some implementations may return an LDAP error such as `inappropriateMatching` or another error.
- Record actual behavior for your server/version instead of assuming every implementation returns the same result code.

## 15. When the Server Lacks Support

If the server does not support `extensibleMatch` or the rule cannot be applied:

1. Use the default equality filter if business semantics allow it.
2. Choose another matching rule supported by the server and compatible with the syntax.
3. If custom semantics are required, design a dedicated searchable attribute with an administrator-deployed schema/matching rule.
4. For small, bounded datasets, retrieve a controlled candidate set and filter in the application; never scan the entire directory for a routine query.
5. If deploying custom matching rules, check compatibility across replicas, server versions, and failover environments.

Never silently fall back from case-sensitive to case-insensitive matching if doing so alters access control or business outcomes. Return an unsupported status or apply an explicitly defined fallback policy.

## 16. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Filter returns no results | Unrecognized/inapplicable matching rule, invalid assertion syntax, or wrong fixture. | Run baseline equality, inspect `matchingRules`/`matchingRuleUse`, and run an active probe. |
| `inappropriateMatching` | Rule incompatible with attribute/syntax or implementation rejects the filter. | Check `attributeTypes`, `matchingRuleUse`, and server docs. |
| `undefined` or zero entries | Unknown matching rule, unparseable assertion value, or rule mismatch. | Check OID, syntax, and assertion value. |
| Descriptor unrecognized | Server does not publish/accept the short name. | Use the standard numeric OID if supported by the server. |
| Right OID, unexpected results | Matching rule semantics or attribute syntax differ from assumptions. | Read schema and build a minimal fixture to verify. |
| `:dn` fails to find entry | Entry DN lacks matching AVA or flag is misplaced. | Check actual DN and grammar `attribute:dn:rule:=value`. |
| Spring query fails to parse filter | Invalid filter format/placeholder or `MessageFormat` issue. | Keep filter pattern fixed and pass assertions via params. |
| Query returns too many entries | Omitted attribute, generic matching rule, or overly broad base/scope. | Specify attribute and constrain Search. |
| Root DSE lacks `supportedMatchingRules` | Not a standard Root DSE attribute. | Read subschema and run an active probe. |
| Schema lacks `matchingRuleUse` | Server may not publish this attribute. | Do not jump to conclusions; inspect `matchingRules` and run an active probe. |

## 17. Deployment Checklist

- [ ] Confirmed a genuine need for `extensibleMatch` instead of default equality.
- [ ] Verified syntax of both attribute and assertion value.
- [ ] Matching rule is selected using a controlled descriptor/OID.
- [ ] Rule is compatible with the attribute type and syntax.
- [ ] Read the subschema governing the relevant entry/naming context.
- [ ] Checked `matchingRules` and `matchingRuleUse` if published by the server.
- [ ] Did not infer `extensibleMatch` support from `supportedControl`/`supportedExtension`.
- [ ] Ran active probes with fixtures and a baseline equality check.
- [ ] Assertion values are filter-encoded exactly once.
- [ ] Callers cannot supply arbitrary attributes, matching rule OIDs, or `:dn`.
- [ ] Search base, scope, and count/time limits are bounded.
- [ ] Verified performance/indexes on the target server.
- [ ] Added contract tests against the target vendor/version when relying on specific rules.
- [ ] Defined an explicit fallback if the server lacks support.

## 18. Practice Exercises

1. Write a filter searching `cn` with `caseExactMatch` OID `2.5.13.5` and explain how it differs from `(cn=value)`.
2. Write a filter using `caseIgnoreMatch` OID `2.5.13.2`. What results do two values differing only in case produce?
3. Explain what `(cn:=Linh)` means when no matching rule is specified.
4. Write the filter `(cn:dn:2.5.13.5:=Engineering)` and describe precisely which additional values `:dn` brings into the comparison.
5. Explain why `distinguishedNameMatch` OID `2.5.13.1` differs from the `:dn` flag.
6. Why is `integerMatch` unsuitable for an attribute with Directory String syntax?
7. State the roles of `matchingRules` and `matchingRuleUse` in subschema.
8. Why does `supportedControl` not prove a server supports `extensibleMatch`?
9. Design an active probe for `caseExactMatch` using two entries whose `cn` differs only by case.
10. Write a Spring LDAP query using `LdapQueryBuilder.filter(format, params)` so assertion values are immune to filter injection.
11. The server returns zero results for an extensible filter. What must you check before concluding the server lacks support?
12. Propose a fallback when an application needs case-sensitive name matching but the server does not support the required matching rule.

## 19. References

- [RFC 4511 — LDAP Protocol, SearchRequest.extensibleMatch](https://www.rfc-editor.org/rfc/rfc4511): `MatchingRuleAssertion` structure and evaluation of `matchingRule`, `type`, `matchValue`, and `dnAttributes`.
- [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): extensible filter grammar, descriptor/OID, `:dn`, and assertion value encoding.
- [RFC 4517 — LDAP Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517): matching rule definitions, assertion syntax, OIDs, `caseIgnoreMatch`, `caseExactMatch`, `distinguishedNameMatch`, and applicability.
- [RFC 4512 — Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): `subschemaSubentry`, `matchingRules`, `matchingRuleUse`, `attributeTypes`, and Root DSE.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `LdapQueryBuilder`, hardcoded filters, and filter parameters.
- [Spring LDAP API — LdapQueryBuilder](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html): `filter(String, Object...)` and query parameters.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): search overloads accepting `LdapQuery` or raw filters.
- [Spring LDAP API — LdapEncoder](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapEncoder.html): `filterEncode` for assertion values.
- [Oracle Java SE — DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html): JNDI search with filter expressions and filter arguments.
