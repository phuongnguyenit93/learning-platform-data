# Do Not Use Filters as a Substitute for Full Validation

In **Spring LDAP**, a search filter helps an application *select which entries to find* in a directory service. A properly escaped filter prevents users from altering the structure of a search expression, but it cannot answer questions such as whether `uid` follows naming policies, whether the user is authorized to query, whether an entry satisfies the schema, or whether a create operation is safe and valid under business rules.

This lesson belongs to the **Validation** chapter of the **SPRING_LDAP** module. It focuses on the limitations of LDAP filters and how to combine **input validation, business validation, schema validation, and access control** when querying or manipulating entries via `LdapTemplate`, `LdapClient`, or ODM. Examples use Java 17+ and a hypothetical LDAP directory with base DN `dc=example,dc=org`; when `ContextSource` is configured with this base, DNs such as `ou=people` are interpreted as **relative to the base**.

## 1. What Does an LDAP Filter Actually Do?

An LDAP search typically needs at least three pieces of information: **search base**, **search scope**, and **filter**. A filter is an expression evaluated by the directory to decide which entries match the search condition, for example:

```ldap
(uid=alice)
```

Or combining multiple conditions:

```ldap
(&(objectClass=inetOrgPerson)(uid=alice))
```

The `&` operator is AND; `|` is OR; `!` is NOT. The filter `(uid=*)` checks for the presence of `uid`. An unescaped `*` in an assertion value can act as a wildcard for substring matching. The server applies the attribute's schema matching rule and returns entries **matching both the query and the access rights of the active LDAP identity**.

A filter is **not** a general-purpose schema validator. A filter can select entries containing `cn`, but that result does not prove a subsequent `create` or `modify` request will be permitted.

| Component | Responsibility | What Cannot Be Inferred |
| --- | --- | --- |
| **Filter** | Select entries matching search criteria | Input obeys all business rules |
| **Search base and scope** | Bound the portion of the directory tree searched | API caller is allowed to read/modify every entry in that branch |
| **Input validation** | Enforce input value contracts | Entry exists or server will allow the operation |
| **Business validation** | Check roles, state, and cross-field rules | LDAP schema will necessarily accept the data |
| **Schema validation** | Check `objectClass`, `MUST`, `MAY`, syntax/multiplicity | Write permissions and live state at operation time |
| **ACLs and LDAP server** | Decide actual access and operation outcome | Replaces all application business policies |

A memorable phrasing: **a filter answers "which entries match?"; validation answers "are this data and operation valid?"**

## 2. Why a Filter Cannot Replace Validation

### 2.1. Proper Escaping Only Solves Filter Syntax

Suppose an API allows looking up a user by `uid`, accepting only identifiers 1–64 characters long composed of ASCII letters, digits, dots, underscores, and hyphens.

```text
uid = "alice"         → valid under sample app policy
uid = "alice*"        → invalid under that policy
uid = ""              → invalid
uid = "admin,ou=ops"  → invalid
```

If `alice*` is passed into a filter builder **properly as an equality value**, the `*` is escaped as a **literal character**, not a wildcard. This protects the query syntax. However, because application policy **forbids** `*` in `uid`, the request must still be rejected **before searching**.

Conversely, even if a filter happens to find an entry, that does not prove the original `uid` complied with the API contract.

### 2.2. Filters Only Evaluate Existing Data, Not Data About to Be Written

The filter `(&(objectClass=inetOrgPerson)(uid=alice))` only searches existing entries. It cannot verify the full contents of a new entry:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
# Missing sn: MUST constraint inherited from person
```

A filter matching `uid` or `objectClass` cannot detect that `sn` is missing from a creation payload. The server can return `objectClassViolation` on `bind`. Application validation should check `sn` early while still relying on the directory for final schema verification.

### 2.3. A Matching Search Does Not Guarantee a Valid Operation

Finding the `uid=alice` entry does not imply that:

- The HTTP API caller is authorized to view Alice's profile or change her password.
- The LDAP account used for searching also has `modify`, `delete`, or `modDN` rights.
- The target attribute is `MAY`/schema-supported and permitted by ACLs.
- The entry remains in the same state at write time; it could be modified or deleted between requests.

**Access rights must be checked at the right layer and for the specific operation.** A search filter is a query predicate, not a replacement for authorization and LDAP ACLs.

### 2.4. Finding Zero Entries Does Not Mean Invalid Input

A successful search returning an empty list may occur because the entry does not exist, the filter is too narrow, the search base/scope does not cover the entry, or the LDAP identity cannot see matching contents. Additionally, a search can fail with an explicit exception such as an invalid base, timeout, or insufficient privileges. Distinguish:

| Outcome | Possible Meaning | How the Application Handles It |
| --- | --- | --- |
| Search succeeds, 0 entries | No visible entry matches criteria | Return empty or not-found per business contract |
| Search succeeds, 1 entry | One matching entry found | Still must verify authorization, returned data, and operation context |
| Search succeeds, multiple entries | Criteria not unique within searched scope | Handle multiple results; do not blindly pick the first record when uniqueness is required |
| Search throws LDAP/connection error | Directory did not complete query as expected | Classify as directory error; do not conclude input is invalid |

## 3. Preventing LDAP Filter Injection While Still Validating Content

### 3.1. Avoid Building Filters by String Concatenation

The code below takes a user-supplied `uid` and concatenates it directly into filter syntax:

```java
// Unsafe if uid comes from a request without proper handling.
String unsafeFilter = "(uid=" + uidFromRequest + ")";
List<?> entries = ldapTemplate.search(
        "ou=people",
        unsafeFilter,
        attrs -> attrs.get("cn").get()
);
```

In LDAP filter syntax (RFC 4515), special characters in an assertion value include `*`, `(`, `)`, backslash, and NUL. Embedding input directly into a filter allows values containing syntax-control characters to break the filter structure or alter query semantics. This is **LDAP filter injection**.

Proper handling requires two **independent** steps:

1. **Validate input** against the business contract: e.g., regex/pattern bounds for `uid`, max length, allowed search fields.
2. **Use a filter-building API that escapes assertion values** so input data cannot become filter operators or structure.

Spring LDAP example:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

var ldapQuery = query()
        .base("ou=people")
        .where("uid").is(uidFromRequest);

var entries = ldapTemplate.search(
        ldapQuery,
        attrs -> attrs.get("cn").get()
);
```

`where("uid").is(value)` builds an equality condition with a **filter-escaped value**. Keep `"uid"` as an application-selected field; never let clients inject attribute names, operators, or raw filter strings. Even a properly built filter will not block values violating business rules unless the application validates them separately.

### 3.2. Distinguishing Filter Escaping, DN Escaping, and Validation

| Where Data Is Used | Right Tool | Common Mistake |
| --- | --- | --- |
| Assertion value in search filter | `LdapQueryBuilder`/`EqualsFilter` or filter escaping utility | Concatenating `"(uid=" + input + ")"` |
| RDN value in DN | `LdapNameBuilder`/`Rdn` | Using filter escaping or concatenating `"uid=" + input` |
| Attribute value during `bind`/`modify` | `Attributes`/`ModificationItem`, schema and domain validation | Escaping as a filter and storing the escaped string |
| Input business rules | Jakarta Bean Validation and service/domain validators | Assuming filter escaping makes input valid |

For example, `*` in a filter can be a wildcard in a substring assertion, whereas when meant as **literal data** it must be escaped. In a DN, the character set and escaping rules differ. Escaping does not change the policy decision on whether `uid` is allowed to contain `*`.

> **Remember:** Do not hand-roll encoders with chains of `String.replace`. Use the library's filter/DN builders, then test special characters and boundary inputs against API requirements.

### 3.3. Wildcards Are a Distinct Feature Requiring Distinct Rules

There is a clear difference between two business APIs:

- **Exact UID lookup:** disallow wildcards; use an equality condition, e.g., `where("uid").is(validUid)`.
- **Prefix name suggestions:** may let users type a prefix, but the application must restrict length, character set, scope, and result count, and control wildcard placement itself. Use a filter builder supporting substring filters that escapes literal characters.

To search for `cn` starting with `An`, the application may intend to build a substring condition like `(cn=An*)`. The `*` is **controlled by the application**, not arbitrary structure typed by the client. Never accept raw filter strings like `(|(uid=*)(mail=*))` as normal search input.

## 4. Applying Validation Before Calling `LdapTemplate`

The example below is an exact `uid` lookup endpoint requiring `uid` to follow naming policy. Beyond the filter, the service locks down search base, scope, and object class. There is no place for callers to inject arbitrary LDAP filters.

```java
import java.util.List;
import java.util.regex.Pattern;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PeopleLookupService {
    private static final Pattern UID =
            Pattern.compile("[A-Za-z0-9._-]{1,64}");
    private final LdapTemplate ldapTemplate;

    public PeopleLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record PersonLookup(String uid) {}
    public record PersonSummary(String uid, String cn) {}

    public List<PersonSummary> findByUid(PersonLookup request) {
        validate(request); // No LDAP call happens here.

        LdapQuery ldapQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(request.uid());

        return ldapTemplate.search(
                ldapQuery,
                (AttributesMapper<PersonSummary>) attrs ->
                        new PersonSummary(
                                (String) attrs.get("uid").get(),
                                (String) attrs.get("cn").get())
        );
    }

    private static void validate(PersonLookup request) {
        if (request == null || request.uid() == null
                || !UID.matcher(request.uid()).matches()) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }
}
```

Assumptions in the example: the endpoint only handles users that are **direct children** of `ou=people`, and the directory account is allowed to read `uid`/`cn`. If server ACLs hide attributes, the mapper code should check for missing attributes and handle them per the API contract instead of assuming full results. `SearchScope.ONELEVEL` is a query scope choice; **it does not replace authorization checks for the API caller**.

Execution flow:

1. Receive `PersonLookup`, validate `uid` before network I/O.
2. Build an escaped equality filter from the validated `uid`.
3. Keep base `ou=people`, scope `ONELEVEL`, and class `inetOrgPerson` fixed in code.
4. Execute search via `LdapTemplate`.
5. Interpret zero/one/many entries and server errors in the service/API; enforce authorization before returning sensitive data.

None of these steps require accepting a raw client-supplied filter.

### 4.1. When Search Field Selection Is Dynamic, Use an Allowlist

An API might let users choose between searching by `uid` **or** `mail`. Do not let the client pass an arbitrary `attributeName` straight to `where(attributeName)`:

```java
import java.util.Locale;

static String allowedAttribute(String requestedField) {
    if (requestedField == null) {
        throw new IllegalArgumentException("Missing search field");
    }
    return switch (requestedField.toLowerCase(Locale.ROOT)) {
        case "uid" -> "uid";
        case "mail" -> "mail";
        default -> throw new IllegalArgumentException(
                "Unsupported search field");
    };
}
```

Once a **service-approved** attribute name is selected, validate the value according to that field's policy: `uid` needs the identifier pattern, while `mail` needs email/length/domain checks if required by business rules. Do not apply one shared regex to every attribute, because each data type has different syntax and constraints.

## 5. Filters Do Not Replace Authorization and Business Rules

Suppose employee A finds employee B's entry using `(uid=bob)`. That only proves the directory returned a matching entry for the active LDAP identity; it **does not verify that A is allowed to view or edit B's profile**.

In architectures using a **service account** to access LDAP, the server typically sees the service identity rather than the HTTP API user directly. Consequently:

- The application must identify the **caller** and check permissions against the target resource, action, and entry organization.
- The service account needs least-privilege ACLs; search, attribute read, modify, delete, and modDN permissions can differ.
- Filters can narrow the **candidate set** by organization/status, but if query results drive security decisions, ensure criteria come from **trusted** attributes and context; never trust a caller-claimed `department` parameter as proof of access rights.
- For sensitive updates, account for state changes between search and modify; never assume a prior search locks the entry.

For an email change request: the caller must be authorized to edit that user, the new email must satisfy business policy, the `mail` attribute must be permitted by schema, and the final LDAP operation must pass ACLs. A filter `(uid=alice)` **performs none** of these checks.

### 5.1. Never Authenticate Passwords with a Search Filter

Do not write filters like:

```ldap
(&(uid=alice)(userPassword=somePassword))
```

This is not a reliable LDAP authentication mechanism: password attributes may be hidden by ACLs, stored as hashes, or handled separately by the authentication subsystem. Querying `userPassword` values also increases the risk of leaking secrets via filters or logs. For login, use a **proper LDAP authentication flow** such as binding with the user's identity over a TLS-protected connection using appropriate Spring LDAP/Spring Security configuration. Also enforce login rate limits, neutral error messages, and session policies at the application tier.

## 6. Search Filters Do Not Validate Entry Schema

The LDAP schema defines object classes, required attributes (`MUST`), allowed attributes (`MAY`), syntax, and single/multi-valued semantics. For instance, in the `top → person → organizationalPerson → inetOrgPerson` chain, `cn` and `sn` are `MUST` attributes inherited from `person`. `uid` may additionally be required by the application to form the RDN, even though it is not `MUST` on `inetOrgPerson`.

**Searching for an entry** with `(objectClass=inetOrgPerson)` does not mean:

- A `bind` request about to be sent includes `cn`/`sn`.
- A `ModificationItem` array will not remove `sn` after modification.
- Clients are permitted to write an attribute merely because it appears in `MAY`.
- A group's `member` value is a valid DN within the permitted scope.
- The directory implements the exact schema the application assumes.

Example flow for creating an entry:

```text
Input: uid, cn, sn, mail
   ↓
Validate format + business rules
   ↓
Select objectClass profile and allowed attributes
   ↓
Check MUST/values/types/multiplicity before write
   ↓
Build DN with LdapNameBuilder (do not use filter)
   ↓
LdapTemplate.bind(...) → server checks schema + ACL + state
```

No filter appears in this creation flow because **searching before binding is unnecessary**. Even if an application searches to "check existence" before creating, that result cannot prevent two parallel requests from creating the same DN: the server resolves the conflict at write time. For uniqueness of an attribute *not in the DN*, you must also inspect actual unique-constraint mechanisms on the directory; pre-searching does not enforce uniqueness.

## 7. Do Not Rely on Filters Alone to Control Query Resources

Even a properly escaped filter can trigger overly broad or expensive queries if the endpoint lacks limits. Examples: single-character prefix searches across millions of entries, full-subtree searches, or requesting excessive attributes.

Add further controls:

| Item | Practice | Why It Matters |
| --- | --- | --- |
| **Search base** | Keep fixed or pick from allowed DNs; parse DNs via LDAP API | Prevents scanning branches outside business scope |
| **Search scope** | Choose `OBJECT`, `ONELEVEL`, or `SUBTREE` per use case | Reduces scanned entries and query cost |
| **Filter fields** | Use attribute/operator allowlists | Prevents callers from dictating arbitrary search structure |
| **Value length** | Set sensible `min/max` bounds, especially for prefix/substring | Avoids overly broad queries and abnormal input |
| **Result count** | Enforce limits and use paging when needed | Controls load and response payload size |
| **Execution time** | Configure time limits/timeouts at appropriate layers | Prevents unbounded resource retention |
| **Returned attributes** | Fetch only needed attributes; authorize before returning via API | Minimizes exposure of personal data |
| **Sort, referral, alias** | Define explicit behavior if supported by server | Prevents unexpected results or scope traversal |
| **Access rights** | Enforce caller authorization and service-identity ACLs | Filters are not an authorization mechanism |

Client/service limits are valuable but do not replace **server-side limits**. Directory time/size limit policies, access controls, and slow-query monitoring remain essential. If the directory returns partial results or `sizeLimitExceeded`, the application must handle it transparently rather than silently treating a partial list as complete for critical decisions.

### 7.1. Search Results Are Data from an External Source

When the LDAP server returns `cn`, `description`, `mail`, or other attributes, the application still needs to:

- Validate data types, presence/absence of attributes, and multi-valued fields according to mapper expectations.
- Validate data before feeding it into business logic, especially if live schema differs from the profile.
- Contextually encode outputs when rendering in HTML; LDAP filter escaping **does not replace HTML escaping**.
- Avoid logging full attribute sets or exposing data beyond caller privileges.

A syntactically valid filter does not automatically make **returned attribute values** safe for every downstream use.

## 8. Distinguishing Validation Errors from Search/Directory Errors

To respond accurately, categorize errors by detection point and ownership:

| Scenario | Error Category | Response and Handling |
| --- | --- | --- |
| `uid` contains policy-forbidden characters | Input validation | Reject before search, return field error |
| User tries to pick attribute outside allowlist | Input/business validation | Reject before search |
| Caller lacks permission to view profile | Authorization | Return appropriate access error without disclosing content |
| Search succeeds with empty list | Business outcome | Return empty/not-found per API, not a syntax error |
| Cannot connect / TLS handshake fails | Directory/connectivity | Report transient dependency error, log/monitor |
| LDAP `noSuchObject` | Directory operation | Check base DN, branch, and directory state |
| LDAP `sizeLimitExceeded`/`timeLimitExceeded` | Search limit | Narrow scope, page results, tune limits, or investigate load |
| Create/modify returns `objectClassViolation` | Schema/directory | Inspect payload, schema profile, and directory |
| Create duplicates DN | Directory state/concurrency | Handle conflict; do not treat pre-search as a lock |

Never send `exception.getMessage()` directly to the client: LDAP messages may contain DNs, filters, hosts, or sensitive details. Use stable application error codes, `correlationId`, sanitized logging, and preserve internal causes for investigation.

## 9. Testing: Safe Filters and Effective Validation Are Separate Requirements

### 9.1. Unit Test: Invalid Input Must Stop Before I/O

With Mockito and JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;

class PeopleLookupServiceTest {
    @Test
    void invalidUidNeverSearchesDirectory() {
        LdapTemplate template = mock(LdapTemplate.class);
        var service = new PeopleLookupService(template);

        assertThrows(IllegalArgumentException.class, () ->
                service.findByUid(
                        new PeopleLookupService.PersonLookup("alice*")));

        verifyNoInteractions(template);
    }

    @Test
    void emptyUidNeverSearchesDirectory() {
        LdapTemplate template = mock(LdapTemplate.class);
        var service = new PeopleLookupService(template);

        assertThrows(IllegalArgumentException.class, () ->
                service.findByUid(
                        new PeopleLookupService.PersonLookup("")));

        verifyNoInteractions(template);
    }
}
```

These tests do not test filter syntax. They verify that **input policy** blocks execution before `LdapTemplate` is called.

### 9.2. Unit Test: Filter Builder Keeps Special Characters as Data

For a display-name search feature that permits parentheses and `*` as literal characters, test the escaping path **separately**. Example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.EqualsFilter;

class FilterEncodingTest {
    @Test
    void specialCharactersCannotBecomeFilterOperators() {
        EqualsFilter filter = new EqualsFilter("cn", "A*(B)");

        // Per LDAP filter syntax: '*' -> \2a, '(' -> \28, ')' -> \29.
        assertEquals("(cn=A\\2a\\28B\\29)", filter.encode());
    }
}
```

What to verify is that special characters in the **value** are represented as literal data without altering the filter expression tree. Depending on library version and encoder behavior, verify hex encoding and matching behavior in integration tests instead of re-implementing a filter encoder yourself.

### 9.3. Integration Test Scenario Matrix

| Test Case | What to Verify |
| --- | --- |
| Valid `uid=alice` lookup | Query uses expected search base/scope, searching only under `ou=people` |
| Malformed `uid` | Zero LDAP calls made |
| Display name contains `*`, `(`, `)`, backslash | Filter builder handles syntax safely; no unexpected result expansion |
| Client sends field name outside allowlist | Blocked before building query |
| Search returns 0 entries | API interprets empty result properly, not confused with directory error |
| Search returns multiple entries when uniqueness expected | Does not blindly pick first entry as single source of truth |
| LDAP service account lacks attribute read access | API does not leak data; mapper handles missing attributes |
| Query too broad / hits size limit | Handles limits, paging, and partial results appropriately |
| Create `inetOrgPerson` missing `sn` | Server rejects per schema, even if search filters were built safely |
| Two requests concurrently create same DN | Server detects conflict; pre-search does not guarantee uniqueness |
| LDAP/TLS unavailable | Classified as connectivity error; not blamed on input |

Run integration tests on a dedicated directory whose schema and ACLs match the target environment. Testing filter injection, search limits, and network errors requires dummy data, test accounts, and appropriate load observation.

## 10. Checklist to Avoid Confusing Filters with Comprehensive Validation

- [ ] Recognized that a filter's sole job is **selecting entries** matching a search.
- [ ] Validated inputs according to per-field rules, even when the filter encoder escapes values.
- [ ] Used `LdapQueryBuilder` or an appropriate filter builder; never concatenated user input into raw filters.
- [ ] Allowed selecting attributes/operators only from an allowlist; controlled wildcard placement for substring searches.
- [ ] Distinguished filter escaping, DN escaping, and attribute value validation.
- [ ] Fixed or constrained search base/scope; configured sensible result count, time limits, and paging.
- [ ] Enforced caller authorization and LDAP account ACLs per operation.
- [ ] Never used search filters to compare passwords instead of proper authentication/bind mechanisms.
- [ ] Before create/update, verified object classes, inherited `MUST` attributes, and business rules; let the server enforce final validation.
- [ ] Never treated pre-search as a guarantee of DN/attribute uniqueness under concurrency.
- [ ] Distinguished empty searches, missing permissions, base errors, schema errors, and connectivity errors.
- [ ] Independently tested **input policy**, **filter escaping**, **authorization**, **schema validation**, and error handling.

**Conclusion:** Spring LDAP provides safe search filter APIs, yet a filter only governs *entry selection criteria*. A reliable directory management system requires input validation, business validation, schema validation, DN handling, authorization, query limits, and directory error handling working together. Only when all these layers coordinate are valid data queried within proper scope and LDAP operations executed safely by the rules.
