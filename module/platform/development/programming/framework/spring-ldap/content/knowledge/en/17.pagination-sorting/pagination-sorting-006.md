# Matching Rules When Sorting Attributes

## Learning Objectives

In the **Pagination and Sorting** chapter of **Spring LDAP**, sorting a list of entries is more than asking the server to sort by an attribute. LDAP also needs to know the **comparison rule** corresponding to the attribute's data type. That rule is called a **matching rule**, specifically the `ORDERING` category.

After this lesson, you will be able to:

- Distinguish `EQUALITY`, `ORDERING`, and `SUBSTR` in an LDAP schema.
- Explain why sorting strings, integers, and timestamps requires appropriate rules, and why LDAP sorting can differ from a user's language collation order.
- Understand the `orderingRule` field in the **server-side sort control** per RFC 2891; know when to rely on the schema rule and when to specify an explicit OID.
- Use `LdapTemplate.search(...)` with `SortControlDirContextProcessor`, or JNDI `SortKey` when selecting a specific matching rule.
- Inspect the sort response from the server and handle `inappropriateMatching`, missing keys, multi-valued attributes, and equal keys.
- Combine sorting with paged results without breaking ordering across the full dataset.

The examples use **Spring LDAP** with `LdapTemplate` and `ContextSource`, though the matching principles apply equally when querying with JNDI, `LdapClient`, or ODM. The APIs merely send requests; the LDAP server and schema determine which rules are actually supported.

## 1. Why Does Sorting Need a Matching Rule?

Suppose under `ou=people,dc=example,dc=org` there are these entries:

~~~ldif
dn: uid=u01,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: u01
cn: Anh
sn: Nguyen

dn: uid=u02,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: u02
cn: anh
sn: Tran

dn: uid=u03,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: u03
cn: Bình
sn: Le
~~~

When choosing `cn` as the sort key, the server must answer: are `Anh` and `anh` equivalent? How are Vietnamese diacritics handled? If two values are equal under the rule, which entry comes first? These questions are governed by the **matching rule**, secondary keys, and server behavior, not solely by the attribute name.

For instance, `caseIgnoreOrderingMatch` compares strings after appropriate normalization and ignores case differences; `caseExactOrderingMatch` remains case-sensitive. Neither **defaults to Vietnamese locale collation**.

> **Distinction:** LDAP server-side sorting sorts results on the server before returning them. Fetching one page and calling `list.sort(...)` in Java sorts only **that page**, and does not guarantee the entire LDAP result set is sorted properly.

## 2. EQUALITY, ORDERING, and SYNTAX in the Schema

An attribute type in an LDAP schema may specify:

| Component | Role | Relevance to Sorting |
| --- | --- | --- |
| `SYNTAX` | Allowed value type: Directory String, Integer, Generalized Time, etc. | Determines which rules can apply |
| `EQUALITY` | Compares whether two values are equal | Does not define a less-than/greater-than order on its own |
| `ORDERING` | Compares the order of values | The rule used for sorting when defined and supported by the server |
| `SUBSTR` | Substring matching in filters | Does not substitute for ORDERING |
| `SUP` | Parent attribute that can supply inherited definitions | Must inspect the effective definition after inheritance |
| `SINGLE-VALUE` | Restricts the attribute to a single value | Avoids ambiguity with multi-valued attributes |

An *illustrative* definition, not a built-in standard schema:

~~~text
( 1.3.6.1.4.1.99999.1.100
  NAME 'staffPriority'
  DESC 'Priority level in testing'
  EQUALITY integerMatch
  ORDERING integerOrderingMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.27
  SINGLE-VALUE )
~~~

OID `1.3.6.1.4.1.99999.1.100` is solely for explaining structure; real deployments must use an OID registered under a valid organization namespace. In this example, `staffPriority` has Integer syntax, `EQUALITY integerMatch`, and `ORDERING integerOrderingMatch`. Thus, **if the server supports it**, values `2`, `10`, and `100` are compared numerically.

If the schema defines only:

~~~text
EQUALITY caseIgnoreMatch
SUBSTR caseIgnoreSubstringsMatch
~~~

you cannot infer that `ORDERING caseIgnoreOrderingMatch` automatically exists. Some standard attributes declare EQUALITY without **declaring a default ORDERING rule**; server-side sortability cannot be assumed just because an attribute works in an equality filter.

### When Numbers Sort Like Strings

~~~text
Data:              2   10   100
String order:      10  100  2
Integer order:     2   10   100
~~~

This example illustrates the semantic difference; **do not** force `integerOrderingMatch` onto an attribute with Directory String syntax merely because its values look like numbers. A rule incompatible with the attribute's syntax can trigger an `inappropriateMatching` error.

## 3. Common ORDERING Rules in RFC 4517

| Matching Rule Name | OID | Meaning |
| --- | --- | --- |
| `caseIgnoreOrderingMatch` | `2.5.13.3` | Ordering for compatible string syntaxes after preparation and case folding |
| `caseExactOrderingMatch` | `2.5.13.6` | Ordering for compatible string syntaxes, remaining case-sensitive |
| `integerOrderingMatch` | `2.5.13.15` | Integer ordering by mathematical value |
| `generalizedTimeOrderingMatch` | `2.5.13.28` | Chronological comparison of Generalized Time values per normalized semantics |

Both names and OIDs are meaningful in schemas. When sending a `SortKey` from JNDI, specifying an explicit OID avoids naming-alias dependencies, though you must still verify the rule is accepted by the server and **compatible with the attribute**.

### Not Equivalent to Locale Collation

`caseIgnoreOrderingMatch` does not automatically produce Vietnamese alphabetical ordering like a desktop word processor. If the UI requires `A, Ă, Â, B...` collation, check the LDAP server's collation capabilities or use a search layer with proper locale collation. Switching from `caseIgnoreOrderingMatch` to `caseExactOrderingMatch` will not solve that requirement.

## 4. RFC 2891: Controlling Sorting at the LDAP Protocol Level

The Server-Side Sorting Control has:

- **Request OID:** `1.2.840.113556.1.4.473`.
- **Response OID:** `1.2.840.113556.1.4.474`.

The request carries one or more sort keys:

~~~text
SortKeyList ::= SEQUENCE OF {
    attributeType   // Attribute to sort by
    orderingRule    // MatchingRuleId, optional
    reverseOrder    // false means ascending
}
~~~

Keys are applied in priority order, from the first key to the last.

**Core rules for `orderingRule`:**

1. **Omit `orderingRule`:** LDAP uses the `ORDERING` matching rule defined for the attribute in the schema. If none exists, the server may be unable to sort.
2. **Provide `orderingRule`:** the server validates whether the specified rule is valid for the attribute. If incompatible, the sort response typically reports `inappropriateMatching`.
3. **`reverseOrder=true`:** reverses the sort direction without changing the matching rule.
4. **Multiple keys:** when the primary key ties under the rule, the server uses the next key if supported, yielding a more deterministic order.
5. **Avoid duplicate `attributeType`:** RFC 2891 requires each attribute type to appear at most once in the sort key list; duplicates can cause the server to return an error.

Logical request example:

~~~text
Key 1:
  attributeType = cn
  orderingRule  = 2.5.13.3
  reverseOrder  = false

Key 2:
  attributeType = uid
  orderingRule  = 2.5.13.3
  reverseOrder  = false
~~~

The second entry is valid only if the server permits applying `caseIgnoreOrderingMatch` to `uid`. Keys do not all have to share the same rule; in practice, choose a rule compatible with each field's syntax.

### 4.1. Why Must You Read the Sort Response?

The response control carries a `sortResult` independent of the Search result code. When the server does not support or cannot process the sort:

- If the request control has **criticality=true**, a non-supporting server must reject the search instead of silently returning unsorted data.
- If **criticality=false**, the server may ignore the sort and return entries with no ordering guarantee.
- If the sort response has a non-zero code, the application must handle the sort failure even when the Search itself returned results.
- If **no sort response is present**, per the RFC the client should assume sorting was not performed. When a search returns zero entries or fails, the server may also omit the sort response.

Common sort response result codes:

| Code | LDAP Name | Typical Meaning |
| --- | --- | --- |
| 0 | `success` | Server confirms results were sorted |
| 16 | `noSuchAttribute` | Sort key names an unrecognized attribute type |
| 18 | `inappropriateMatching` | Rule is unrecognized or incompatible |
| 11 | `adminLimitExceeded` | Server processing limit exceeded |
| 50 | `insufficientAccessRights` | Insufficient permissions to sort |
| 53 | `unwillingToPerform` | Server declines the request |

**Only treat results as sorted when confirmed by the server.** Ignoring a matching-rule error can cause the UI to display wrong ordering, especially when combined with pagination.

## 5. Sorting with `LdapTemplate`

In Spring LDAP versions that support it, `org.springframework.ldap.control.SortControlDirContextProcessor` provides a way to request server-side sorting by a single attribute.

The example below assumes `ContextSource` has base DN `dc=example,dc=org`, `ou=people` exists, and the LDAP server supports sorting by `cn` with an appropriate rule.

~~~java
import java.util.List;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.SortControlDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonSortService {

    private final LdapTemplate ldapTemplate;

    public PersonSortService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNamesSorted() {
        SearchControls sc = new SearchControls();
        sc.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        sc.setReturningAttributes(new String[] {"cn"});

        SortControlDirContextProcessor sort =
            new SortControlDirContextProcessor("cn");

        AttributesMapper<String> mapper =
            attrs -> (String) attrs.get("cn").get();

        List<String> names = ldapTemplate.search(
            "ou=people",
            "(objectClass=inetOrgPerson)",
            sc,
            mapper,
            sort
        );

        if (!sort.isSorted()) {
            throw new IllegalStateException(
                "LDAP did not confirm sorting: " + sort.getResultCode()
            );
        }
        return names;
    }
}
~~~

**Important details:**

- `SortControlDirContextProcessor("cn")` passes the **sort key name** and does not offer a constructor to specify an explicit ORDERING rule.
- The processor is stateful; instantiate a new one per query.
- Sending LDAP controls requires a context supporting `LdapContext` (typically `LdapContextSource` in Spring LDAP), not just a `DirContext` lacking LDAPv3 control support.
- `cn` here is a practical example. **Not every schema/server defines a default ORDERING rule for `cn`.** If unsupported, inspect the attribute definition and use an API capable of specifying an explicit matching rule.
- If a valid search returns zero entries, the RFC allows the server to omit the sort response; the code above intentionally enforces **strict confirmation**, so real applications may handle empty results separately according to business rules.

In newer Spring LDAP versions, `SortControlDirContextProcessor` is marked deprecated and documentation recommends `ControlExchangeDirContextProcessor`/`SortControlExchange`. Always verify the API against your application's dependency version.

## 6. Specifying an Explicit Rule with `javax.naming.ldap.SortKey`

To specify `orderingRule` explicitly, JNDI provides:

~~~java
import javax.naming.ldap.SortKey;

SortKey byCn = new SortKey(
    "cn",
    true,       // ascending
    "2.5.13.3" // caseIgnoreOrderingMatch
);

SortKey byPriority = new SortKey(
    "staffPriority",
    true,
    "2.5.13.15" // integerOrderingMatch, if syntax matches
);
~~~

The third parameter is the **matching rule ID**; if `null`, the server uses the attribute's schema `ORDERING` rule when available.

Use `SortControl` to encode the request:

~~~java
import javax.naming.ldap.SortControl;
import javax.naming.ldap.SortKey;

SortKey[] keys = {
    new SortKey("cn", true, "2.5.13.3"),
    new SortKey("uid", true, "2.5.13.3")
};

SortControl requestControl = new SortControl(keys, true);
// Parameter true: critical request.
// Constructor may throw java.io.IOException.
~~~

### 6.1. Integrating into Spring LDAP with a Custom Processor

When an explicit rule is needed, you can implement a `DirContextProcessor`. `AbstractRequestControlDirContextProcessor` attaches your request control to `LdapContext` while preserving existing request controls.

~~~java
import java.io.IOException;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.ldap.Control;
import javax.naming.ldap.LdapContext;
import javax.naming.ldap.SortControl;
import javax.naming.ldap.SortKey;
import javax.naming.ldap.SortResponseControl;

import org.springframework.ldap.control.AbstractRequestControlDirContextProcessor;

public final class RuleSortProcessor
        extends AbstractRequestControlDirContextProcessor {

    private final SortKey[] keys;

    public RuleSortProcessor(SortKey... keys) {
        this.keys = keys.clone();
    }

    @Override
    public Control createRequestControl() {
        try {
            return new SortControl(keys, true);
        } catch (IOException ex) {
            throw new IllegalArgumentException(
                "Unable to encode sort control", ex);
        }
    }

    @Override
    public void postProcess(DirContext context) throws NamingException {
        LdapContext ldap = (LdapContext) context;
        Control[] responses = ldap.getResponseControls();

        if (responses != null) {
            for (Control c : responses) {
                if (!SortResponseControl.OID.equals(c.getID())) {
                    continue;
                }

                SortResponseControl response;
                if (c instanceof SortResponseControl) {
                    response = (SortResponseControl) c;
                } else {
                    try {
                        response = new SortResponseControl(
                            c.getID(), c.isCritical(), c.getEncodedValue()
                        );
                    } catch (IOException ex) {
                        NamingException error =
                            new NamingException("Unable to decode sort response");
                        error.initCause(ex);
                        throw error;
                    }
                }

                if (!response.isSorted()) {
                    NamingException error = response.getException();
                    if (error != null) {
                        throw error;
                    }
                    throw new NamingException(
                        "Sort failed: " + response.getResultCode()
                    );
                }
                return;
            }
        }

        throw new NamingException("Missing LDAP sort response control");
    }
}
~~~

Calling from a service (reusing `SearchControls sc` and `AttributesMapper<String> mapper` declared in the previous example):

~~~java
RuleSortProcessor sort = new RuleSortProcessor(
    new SortKey("cn", true, "2.5.13.3")
);

List<String> names = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    sc,
    mapper,
    sort
);
~~~

The class above illustrates **strict sort verification**. It throws an error when the server omits the response, even on empty queries where the RFC allows omitting the response; handle that case per your business contract if empty result sets are valid. On newer Spring LDAP versions with the control-exchange API, prefer the built-in API rather than maintaining custom code unnecessarily.

**Important:** Never send the request control and ignore `SortResponseControl`. An invalid sort key can cause sorting to fail while the search still returns data.

### 6.2. Adding a Secondary Key for Duplicate Values

~~~java
RuleSortProcessor sort = new RuleSortProcessor(
    new SortKey("sn", true, "2.5.13.3"),
    new SortKey("uid", false, "2.5.13.3")
);
~~~

If accepted by the server, results are ordered primarily by ascending `sn`; when `sn` values tie, descending `uid` breaks the tie. Each key can specify a **different rule** matching that field's syntax. To keep paged display order stable, include a sufficiently discriminating secondary key and verify the server's sorting rules.

## 7. Missing Attributes and Multi-Valued Attributes

### 7.1. Missing Sort Key

RFC 2891 treats an entry lacking the sort-key attribute as having a **NULL** value, and NULL sorts after all concrete values in an ascending single-key sort. In descending order, NULL appears first.

~~~text
ASC  : An, Binh, Cuong, [no name]
DESC : [no name], Cuong, Binh, An
~~~

This illustrates NULL placement, not a claim about specific Vietnamese collation rules. If multiple entries lack the key, their relative order remains unspecified without a secondary key.

### 7.2. Multi-Valued Attributes

Suppose an entry contains:

~~~ldif
cn: An
cn: Anh
~~~

Per RFC 2891, if no other control affects sorting, the server **SHOULD** use the lowest attribute value under the ORDERING rule to determine the position of a multi-valued entry. This is not a mandatory guarantee across all servers/implementations. When business logic needs a single unambiguous display name, a single-valued field is a better design.

### 7.3. Two Values Equal Under the Matching Rule

Under `caseIgnoreOrderingMatch`, `Anh` and `anh` may compare as equal. When sorting solely by `cn`, LDAP does not automatically invent a tie-breaker. You can specify `uid` or another stable identifier as a secondary key **if the server supports an appropriate ORDERING rule for that key**.

Order across repeated searches can still change when entries are created, modified, renamed, or moved during queries; server-side sorting does not provide transactional snapshots.

## 8. Matching Rules When Combining Sorting and Paging

The Simple Paged Results Control (RFC 2696) uses a cookie to request the next page. When combined with the RFC 2891 sort control, the server must **sort the entire logical result set before paginating**, rather than sorting each page individually.

~~~text
Server:
  search(base, filter, scope)
            |
            v
      Matching entries
            |
            v
   Sort by matching rule
            |
            v
  Page 1 → cookie → Page 2 → cookie → Last page

Wrong approach:
  fetch Page 1 → sort Page 1
  fetch Page 2 → sort Page 2
  => overall list may not be properly sorted
~~~

When reading page by page:

1. Keep the exact same **sortKeyList** (attributes, `orderingRule`, sort direction, key order) across every request in the paging sequence.
2. Keep search base, filter, and search scope unchanged; update only the cookie per server responses.
3. Inspect the sort response on every page when present; never infer from received order that the server sorted results.
4. Never treat the cookie as a page number or pass one query's cookie into a different query.
5. Accept that concurrent directory changes can still cause duplicated or skipped entries, even when sorting succeeds.

Spring LDAP can combine `DirContextProcessor` instances via `AggregateDirContextProcessor` or your version's control-exchange API. Test sorting + paged results together on a real server using the exact permissions, filters, and indexes planned for deployment.

## 9. Error Handling, Performance, and Security

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `inappropriateMatching` | Rule does not match attribute/syntax or is unsupported by server | Inspect schema and switch to a compatible rule |
| `noSuchAttribute` | Sort-key attribute name is unrecognized | Check schema definition, name, and OID |
| Missing sort response | Server ignored control or omitted response where permitted | Never claim data is sorted without confirmation |
| `unavailableCriticalExtension` | Server does not support the critical request control | Use another server/feature or change strategy |
| Slow or rejected sort | Large result set, missing index, server limits | Narrow filter/scope, tune indexes and resource limits |
| `10` appears before `2` | Sorted as strings | Review SYNTAX/ORDERING |
| Accented names sort differently from UI expectations | LDAP rule is not locale collation | Clarify language requirements and server capabilities |
| Duplicates/skips during paging | Concurrent data mutations or inconsistent controls | Design idempotent sync and reconciliation |

You can inspect `supportedControl` on the **Root DSE** to check whether the server advertises request OID `1.2.840.113556.1.4.473`. Check `subschemaSubentry`, `attributeTypes`, and `matchingRules` to inspect rules and syntaxes. Advertising the OID does not guarantee every attribute and `orderingRule` will be accepted.

In real applications, **never pass arbitrary attribute names or rule OIDs straight from HTTP requests**. Maintain an allowlist of sortable fields, map each field to its validated rule, and enforce page size/time/concurrency limits to prevent expensive queries. Use LDAPS or StartTLS with certificate verification, a least-privilege bind account, and avoid logging sensitive LDAP data.

## 10. Hands-On Practice and Testing

Use a test LDAP environment that supports RFC 2891 with an explicit schema configuration, and test these scenarios:

| Test Case | Setup | What to Verify |
| --- | --- | --- |
| Default rule | Attribute has ORDERING in schema; omit `orderingRule` | Server uses the schema-defined rule |
| Explicit rule | Specify `caseIgnoreOrderingMatch` for a compatible string | Response confirms sort if supported |
| Syntax-mismatched rule | Specify `integerOrderingMatch` for a string attribute | Appropriate sort error, typically `inappropriateMatching` |
| Ascending/descending | Flip the `ascending` flag on the same key | Order reverses properly |
| Two keys | Two entries share `sn` with different `uid` | Secondary key determines tie-break order |
| Missing attribute | An entry lacks the sort-key attribute | Verify NULL placement |
| Multi-valued attribute | An entry has multiple values for the same attribute | Observe which value the server compares |
| Control ignored | Server lacks sort support and `criticality=false` | Application does not treat results as sorted |
| Empty set | Filter matches zero entries | Handled cleanly even if server omits sort response |
| Sort + paging | 13 entries, page size 5 | Entire dataset maintains consistent order across pages |
| Mutating data | Update key value between two pages | Do not assume an immutable snapshot |

When testing, compare the **key list and actual result ordering** against the declared rule, and check the sort response code. A test that only checks whether the API returned the right number of entries is not enough to prove sorting worked.

### Self-Assessment Questions

1. Does `EQUALITY caseIgnoreMatch` automatically mean `ORDERING caseIgnoreOrderingMatch` is available?
2. If you omit `orderingRule` in `SortKey`, which rule will LDAP use?
3. Why should you not use `integerOrderingMatch` on an attribute with Directory String syntax?
4. How are two entries with equal `cn` values under the rule ordered if there is no secondary key?
5. Why is a successful Search result alone insufficient to conclude sorting succeeded?
6. Is sorting each page after receiving it equivalent to sorting the entire result set before paging?
7. If you want names sorted according to Vietnamese reading conventions, what must you verify with your LDAP server?

## 11. Key Takeaways

**The matching rule defines comparison semantics when sorting.** Distinguish `EQUALITY` from `ORDERING`, identify the attribute's syntax, and use a rule permitted by the server. In RFC 2891, omitting `orderingRule` uses the attribute's default ORDERING rule; specifying an explicit rule clarifies sort policy but cannot override schema or server limits.

In **Spring LDAP**, `SortControlDirContextProcessor` works for simple attribute-name sorting; when an explicit `orderingRule` is needed, use JNDI `SortKey`/`SortControl` with a processor suited to your library version. Always inspect the **sort response**, account for missing/multi-valued attributes, and keep sort keys identical across pages. LDAP sorting does not automatically provide locale collation, consistent snapshots, or random-access page jumping.

## References

- [RFC 2891 — LDAP Control Extension for Server Side Sorting](https://www.rfc-editor.org/rfc/rfc2891): `SortKeyList`, `orderingRule`, `sortResult`, and paged results combination.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): schema, EQUALITY, ORDERING, and SYNTAX.
- [RFC 4517 — LDAP Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517): standard matching rules and OIDs.
- [RFC 2696 — LDAP Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696): cookies and pagination.
- [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): `DirContextProcessor` mechanism and controls.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `search(...)` overloads.
- [Java — SortKey API](https://docs.oracle.com/en/java/javase/25/docs/api/java.naming/javax/naming/ldap/SortKey.html): selecting attribute, sort direction, and matching rule.
- [Java — SortResponseControl API](https://docs.oracle.com/en/java/javase/25/docs/api/java.naming/javax/naming/ldap/SortResponseControl.html): verifying sort results.
