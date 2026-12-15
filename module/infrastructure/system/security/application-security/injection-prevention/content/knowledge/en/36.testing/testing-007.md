# LDAP test: testing data and syntax boundaries in directory queries

## Learning objectives

After this lesson, learners can:

1. Plan **LDAP injection tests** for user lookups, logins, group lookups, and authorization, rather than merely sending a few strings containing special characters.
2. Distinguish **LDAP search filters**, **Distinguished Names (DNs)**, **Relative Distinguished Names (RDNs)**, LDAP URLs, and protocol parameters; choose escaping/binding in the **right context**.
3. Read and verify syntax-significant characters in **LDAP filters per RFC 4515**, especially `*`, `(`, `)`, backslash, and NUL; identify bugs when data is concatenated directly into filter expressions.
4. Write unit tests for filter builders, canonicalization, wildcard policies, Unicode, null bytes, length bounds, missing fields, and type errors.
5. Set up an **isolated directory fixture**, using `ldap3` mocks or a test LDAP server to verify real queries **never broaden result sets** when inputs contain filter syntax.
6. Test Java JNDI filter-argument substitution, Python `ldap3.utils.conv.escape_filter_chars`, and equivalent APIs in ways that **avoid raw string concatenation**.
7. Verify correctness of **base DNs, search scopes, bind identities, attribute allowlists, ACLs, tenant authorization, empty/duplicate results, and resource limits**.
8. Separate **filter injection** from **username enumeration, LDAP credential handling, anonymous access, TLS/LDAPS, referrals**, and denial of service, while knowing how to test them together.
9. Design positive/negative test matrices, integration tests, fuzz/property-based tests, observability, and evidence separating **properly blocked** from **successfully exploited**.
10. Integrate LDAP tests into fail-closed CI pipelines, protecting test accounts and never fuzzing production directories.

The **LDAP test** lesson belongs to the **Testing** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module focuses on injection when untrusted data is interpreted as commands, queries, or executable syntax—including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; core defenses include parameterization, output encoding, testing, and contextual protections. This lesson focuses on **designing and practicing safe testing for LDAP boundaries**, not on attacking real directories.

## 1. What is LDAP, and why test for injection?

LDAP (*Lightweight Directory Access Protocol*) lets applications look up, authenticate, or manage entries in a directory—typically identities, accounts, groups, HR attributes, and organizational structures. An application might accept `username` over HTTP and search an entry in LDAP:

~~~text
HTTP request -> username
             -> LDAP search filter builder
             -> LDAP server parser
             -> matched entries
             -> application authorization / response
~~~

If `username` is concatenated into **filter syntax source** instead of passed as an **assertion value**, user-supplied special characters can alter search conditions or trigger parser errors. This parallels **SQL injection**, though LDAP's grammar, escaping, and binding APIs differ from SQL.

Conceptual fixed filter example:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=alice))
~~~

This searches for an entry with `objectClass=inetOrgPerson` and `uid=alice`. The structure `(&(...)(...))` is LDAP filter syntax; `alice` must act solely as **matching data**, never deciding to add `|`, `&`, or `uid=*`.

A safe search filter **is not enough for authentication or authorization**: the app must still bind the right identity, check entry counts, restrict search scope, and enforce access control.

## 2. Testing scope: filter injection is not all of LDAP security

| Issue | Context | Test evidence to collect |
|---|---|---|
| LDAP filter injection | User string enters filter grammar | Input adds no branches, alters no operators, and never broadens results |
| DN/RDN injection | Value used to build a distinguished name | DN built via DN-escaping/context API with unchanged structure |
| LDAP URL misuse | User controls URL/server/host | Destination/scheme/host policy; no SSRF/credential leakage |
| Authentication bypass | Misordered account lookup/bind or flawed result checks | Cannot log in merely via search match |
| Authorization bypass | Valid search returns out-of-scope attributes/entries | Cannot read unauthorized accounts, OUs, tenants, or groups |
| Anonymous/over-privileged bind | Service account holds excessive permissions | Anonymous access restricted; bind account holds only needed grants |
| Resource exhaustion | Overly broad search scope/filter/size/time | Bounded server/client work, timeouts, pagination policy |
| Referral abuse | Client automatically chases referrals to out-of-policy targets | Never forwards credentials or queries outside allowlist |
| Transport/security | Simple bind over unprotected connections | TLS/certificate verification per environment |
| Error/observability | LDAP exceptions reflected or raw filters logged | Neutral client errors; bounded metadata logs |

**The focus of "LDAP test" here is verifying filter/DN boundaries and security outcomes**, rather than conflating every connection error with proof of injection.

## 3. Minimal terminology before writing tests

- **Entry:** a directory record, e.g., `uid=alice,ou=people,dc=example,dc=test`.
- **Attribute:** a property, e.g., `uid`, `cn`, `mail`, `memberOf`; attribute lists and semantics depend on schema/server.
- **DN:** the name locating an entry in the directory tree, e.g., `uid=alice,ou=people,dc=example,dc=test`.
- **RDN:** the relative component of a DN—in this example, `uid=alice`.
- **Base DN:** the starting node for a search, e.g., `ou=people,dc=example,dc=test`.
- **Search scope:** `BASE`, `ONELEVEL`, or `SUBTREE`, determining which entries are evaluated.
- **Search filter:** an expression selecting entries, such as `(uid=alice)` or `(&(objectClass=person)(uid=alice))`.
- **Bind identity:** the connection identity the LDAP server uses to evaluate permissions—either a service account or a user account.
- **Referral:** a response redirecting the client to another directory/server; requires policies on following, hosts, and credentials.
- **Assertion value:** data on the right side of a filter condition, e.g., `alice`; must never introduce unintended syntax.

### Boundary diagram

~~~mermaid
flowchart LR
    A["HTTP/API input"] --> B["Type + length + domain validation"]
    B --> C["Fixed LDAP filter structure"]
    C --> D["Bind argument / context-specific escaping"]
    D --> E["LDAP server filter parser"]
    F["Server-owned base DN + search scope"] --> E
    G["Least-privilege bind identity"] --> E
    E --> H["0/1/many search results"]
    H --> I["Identity & authorization checks"]
    I --> J["Minimal API response"]
~~~

Each arrow requires dedicated tests: **filters cannot change syntax**, searches cannot exceed scope, binds cannot escalate permissions, and search matches must never grant a session on their own.

## 4. Set testing goals by behavior, not by "payload triggered an error"

A good LDAP test suite answers:

1. Does normal input return the expected entry?
2. Are inputs with filter-special characters **matched literally as data** or rejected by schema, rather than interpreted as filter structure?
3. Does a nonexistent input return **0 entries**?
4. Can an unauthorized input cause a search to return more entries than intended?
5. How are **zero entries** distinguished from **multiple entries** in login flows?
6. Are disabled, locked, wrong-group, or wrong-tenant accounts denied?
7. Can users influence base DN, scope, or attribute lists outside allowlists?
8. Are oversized/slow/referral queries bounded without leaking credentials?
9. Do LDAP errors cause the API to reflect full filters, DNs, stack traces, passwords, or internal URLs?
10. Do all access paths (login, user search, role lookup, admin export) share the same boundary policy?

Tests asserting only `HTTP 400` can miss cases where the system **already called the LDAP server with a dangerous filter before returning the error**. For each test, measure both **LDAP call arguments** and **results/side effects**.

## 5. LDAP filter grammar: why special characters matter

In LDAP search filter syntax commonly specified by RFC 4515, basic constructs include:

~~~ldap
(uid=alice)
(&(objectClass=person)(uid=alice))
(|(uid=alice)(uid=bob))
(!(accountStatus=disabled))
(cn=Ann*)
~~~

In these examples:

- `&` represents AND, `|` represents OR, and `!` represents NOT in **filter operator positions**.
- Unescaped `*` in an assertion value can carry **substring wildcard** or **presence** semantics depending on structure.
- `(` and `)` delimit expression scope.
- Backslash starts an escape sequence of **two hexadecimal digits** inside a filter string.

Key testing point: a literal `uid` of `alice*` must **match the asterisk as a data character**, not turn into a search for every username starting with `alice`, unless the product **intentionally** supports substring search and builds the filter from controlled components.

## 6. RFC 4515: characters requiring escaping in assertion values

When representing UTF-8 data inside an **LDAP filter string**, mandatory escaped characters include:

| Data character | Hex byte / filter escape | Why |
|---|---|---|
| `*` | `\2a` | Prevents becoming a wildcard/presence match |
| `(` | `\28` | Prevents opening a filter branch |
| `)` | `\29` | Prevents closing a filter branch |
| Backslash (U+005C) | `\5c` | Prevents starting client-controlled escape sequences |
| NUL / `\x00` | `\00` | Prevents truncation/invalid string anomalies |

In the table, `\2a` means **a backslash followed by two hex digits** in the filter source. Example:

~~~text
Input (actual uid value): a*b
Assertion value in filter source: a\2ab
Complete filter: (uid=a\2ab)
~~~

When parsing this, the LDAP filter parser decodes `\2a` to the **data byte `*`**, not a wildcard. Backslash (U+005C) here is not HTML entities, URL percent-encoding, or JavaScript escaping.

### Do `&`, `|`, and `!` all need escaping?

They carry meaning in **filter operator syntax positions**, though they are not in RFC 4515's five mandatory escape characters for assertion values. Parentheses and parser boundaries are what prevent users from introducing new filter branches. **Never invent a custom blacklist of "bad characters"** instead of using compliant escaping/binding APIs.

## 7. LDAP filter escaping differs from DN escaping

The two contexts have distinct rules:

~~~text
Filter assertion:
  (uid=VALUE)

Relative Distinguished Name:
  uid=VALUE,ou=people,dc=example,dc=test
~~~

In a filter, `*` must be written as `\2a` when representing literal data. In a DN/RDN, position-significant characters include **comma, plus, quote, backslash, angle brackets, semicolon, equals**, plus **leading/trailing spaces and leading `#`** per RFC 4514.

| Context | Value to protect | Mechanism |
|---|---|---|
| LDAP search filter | Assertion values like `uid`, `mail` | RFC 4515 filter-value escaping or binding API |
| RDN/DN | A component of a hierarchical name | DN/RDN builder or escaping per RFC 4514 |
| LDAP URL | Host, base DN, filter URL components | LDAP URL parser/builder and URL policy |
| HTTP URL query carrying LDAP input | Query component from browser to API | HTTP URL encoding, **does not replace LDAP filter escaping** |

**Never use `escape_filter_chars` to assemble a DN**, never use DN escaping for a filter, and never use HTML escaping for either.

## 8. Threat model for an LDAP lookup feature

Suppose an API exposes:

~~~http
GET /api/directory/users?uid=alice
~~~

The backend queries LDAP with a service account:

~~~text
base DN: ou=people,dc=example,dc=test
scope: SUBTREE
filter: (&(objectClass=inetOrgPerson)(uid=alice))
attributes: uid, cn, mail
~~~

Risks to test:

1. `uid` raw-concatenated into filter → **filter manipulation**.
2. `uid` used to alter base DN or search scope → searching outside partition.
3. User picks arbitrary attributes or sort/filter fields → leaking sensitive attributes.
4. `SUBTREE` scope used where `ONELEVEL` suffices → excessive data and cost.
5. Search returns multiple entries yet app picks the first one to log in → **identity confusion**.
6. Service account can read the entire directory, and app returns cross-tenant data → **authorization**.
7. Server returns a referral and client automatically follows it with credentials → **credential exposure/SSRF-like boundary**.
8. Exceptions include full DN/query and are returned by API → topology disclosure.
9. Requests trigger broad searches/large result sets → resource exhaustion.
10. Tests save sample credentials in logs/CI artifacts → leaking test secrets.

## 9. Layering LDAP injection tests

| Layer | Inputs and tools | What to prove |
|---|---|---|
| Unit validation | Type/length/format checks | Invalid input rejected before LDAP call |
| Unit filter builder | Representative special chars | Filter preserves grammar, values properly escaped |
| Fake/spy client | Captured base/scope/filter/attributes | No arbitrary filters/bases constructed |
| Mock directory | `ldap3` `MOCK_SYNC` or equivalent | Only expected entries returned from fixture |
| LDAP integration | Isolated directory with real ACLs/schema | Server actually evaluates filter as expected |
| Authentication E2E | Test users, login flow | No bind/MFA/account-status bypass |
| Authorization E2E | Cross-tenant/test roles | No out-of-scope data matched or viewed |
| Resource tests | Bounded corpora/filters/timeouts | Searches enforce size/time budgets |
| Security observability | Structured events/metrics | No raw credentials/filter payloads logged |
| CI regression | Deterministic tests + controlled environment | Code/library changes do not reintroduce bugs |

**Never treat a unit escaping test alone as proof that an LDAP server is safe**; at least one layer must test real query evaluation and business logic.

## 10. Preparing isolated test data, never using production directories

Create a team-controlled test directory:

~~~text
dc=example,dc=test
├── ou=people
│   ├── uid=alice
│   ├── uid=alice2
│   ├── uid=bob
│   └── uid=svc-test
├── ou=groups
│   ├── cn=readers
│   └── cn=admins
└── ou=tenants
    ├── ou=tenant-a
    └── ou=tenant-b
~~~

This is a **logical diagram of test data**, not a mandate that real DNs must share this exact layout. Each LDAP server has distinct schemas/objectClasses and ACLs.

Suggested fixtures:

| Entry | Role | Attributes | Expectation |
|---|---|---|---|
| `alice` | User A | `uid=alice`, `cn=Alice` | Exact match on `uid=alice` |
| `alice2` | Another user | `uid=alice2` | Does not match when searching `alice` |
| `bob` | User B | `uid=bob` | Not returned by Alice's search |
| `svc-test` | Service-only fixture | `uid=svc-test` | Not returned in public user searches if excluded by policy |
| Disabled user | Cannot log in | Server-specific status/attr | Login denied even if search matches |
| Tenant B user | Different scope | Tenant/OU metadata per design | Caller in tenant A cannot read |
| Group member | Holds granted group | Schema-specific member syntax | Role granted only when membership verified |
| Group nonmember | Lacks group | Missing membership | Never granted role via broadened filter |

**Test identities and passwords belong strictly in the test directory.** Make fixtures/sandboxes resettable; never use real customer accounts or production admins to test filter manipulation.

## 11. Anti-pattern: concatenating username directly into an LDAP filter

A common anti-pattern across languages:

~~~python
def unsafe_user_filter(username: str) -> str:
    # WRONG: username becomes part of the filter source.
    return f"(&(objectClass=inetOrgPerson)(uid={username}))"
~~~

Given input containing parentheses, asterisks, and filter operators, the final string **is no longer guaranteed to share the intended filter structure**. Some payloads cause parser errors; certain character combinations can alter search conditions. You do not need a working exploit against a live directory to prove a **trust boundary** defect: callers can control syntax where they should only control assertion values.

### A test that creates false assurance

~~~python
def test_unsafe_filter_with_simple_value():
    assert unsafe_user_filter("alice") == (
        "(&(objectClass=inetOrgPerson)(uid=alice))"
    )
~~~

This test proves only the **happy path**, omitting `*`, `(`, `)`, backslashes, NUL, Unicode, and actual search results. A filter that looks right for `alice` can still be injectable.

## 12. Designing a filter builder for a single assertion value

In Python with `ldap3`, `escape_filter_chars` is designed specifically for **filter assertion values**:

~~~python
from ldap3.utils.conv import escape_filter_chars

LDAP_UID_MAX = 64


def require_uid_text(raw: object) -> str:
    if not isinstance(raw, str):
        raise TypeError("uid must be a string")
    if not 1 <= len(raw) <= LDAP_UID_MAX:
        raise ValueError("uid length out of range")
    if "\x00" in raw:
        # Business rule: UID cannot contain NUL.
        raise ValueError("NUL is not allowed in uid")
    return raw


def build_exact_user_filter(raw_uid: object) -> str:
    uid = require_uid_text(raw_uid)
    escaped_uid = escape_filter_chars(uid)
    return (
        "(&(objectClass=inetOrgPerson)"
        f"(uid={escaped_uid}))"
    )
~~~

These rules are cleanly separated:

1. **Validation:** UID must be a non-empty string within length limits and free of NUL per product contract.
2. **Encoding:** filter escaping protects syntax-special characters when `uid` enters the assertion value.
3. **Filter structure:** `objectClass` and attribute name `uid` are **owned by the application**, never raw user input.

`escape_filter_chars` is an `ldap3` helper, not a built-in Python standard library API. Running this example requires installing a project-pinned version of `ldap3`. Use a vetted encoder or your LDAP library's **parameter/binding API** where available; never invent regex escaping.

### Do not use escaping to allow arbitrary values

If `uid` is restricted by business rules to alphanumeric/`._-`, apply a format allowlist before calling the filter builder. Avoid assuming every directory shares that grammar: emails/UPNs, Unicode display names, and domain naming policies vary widely.

Crucially, **format validators do not replace escaping** if a field is later relaxed; the filter builder must maintain an independent safety contract.

## 13. Python table-driven unit tests for RFC 4515 characters

For `build_exact_user_filter`:

~~~python
import unittest

from ldap3.utils.conv import escape_filter_chars


class LdapFilterEncodingTests(unittest.TestCase):
    def test_special_characters_are_escaped(self):
        # Raw strings in assertions preserve exact backslashes in the filter.
        cases = {
            "*": r"\2a",
            "(": r"\28",
            ")": r"\29",
            "\\": r"\5c",
        }

        for raw, expected in cases.items():
            with self.subTest(raw=repr(raw)):
                self.assertEqual(
                    escape_filter_chars(raw),
                    expected,
                )

    def test_exact_username_retains_fixed_filter_structure(self):
        self.assertEqual(
            build_exact_user_filter("alice"),
            "(&(objectClass=inetOrgPerson)(uid=alice))",
        )

    def test_filter_metacharacters_are_data(self):
        actual = build_exact_user_filter("a*b")
        self.assertEqual(
            actual,
            r"(&(objectClass=inetOrgPerson)(uid=a\2ab))",
        )

    def test_reject_invalid_types_and_limits(self):
        bad = [None, 7, True, "", "a" * 65, "\x00"]
        for value in bad:
            with self.subTest(value=repr(value)):
                with self.assertRaises((TypeError, ValueError)):
                    build_exact_user_filter(value)


if __name__ == "__main__":
    unittest.main()
~~~

This test shows `*` becomes a **literal assertion value** instead of a wildcard. If business rules forbid `*` in UIDs, validation may reject it early; unit tests for the encoder remain necessary to verify the defense itself.

### What these tests do not prove yet

- No real LDAP server verified which entries are returned.
- No verification of DN/base/scope/ACLs.
- No proof that login cannot bypass bind.
- No referral/TLS/timeout checks.
- No proof that every call site in the codebase uses this builder.

That is why a mock directory and integration suite are also needed.

## 14. Mock directory with `ldap3.MOCK_SYNC`

`ldap3` provides the `MOCK_SYNC` client strategy to simulate certain LDAP operations in memory, well suited to unit/component tests **without external directory connections**.

~~~python
from ldap3 import (
    Connection,
    MOCK_SYNC,
    SUBTREE,
    Server,
)

BASE_PEOPLE = "ou=people,dc=example,dc=test"
SERVICE_DN = "cn=svc-test,dc=example,dc=test"


def make_mock_directory():
    server = Server("mock.directory.test")
    conn = Connection(
        server,
        user=SERVICE_DN,
        password="fixture-only-password",
        client_strategy=MOCK_SYNC,
    )

    # Mock service identity for binding in fixture.
    conn.strategy.add_entry(
        SERVICE_DN,
        {
            "objectClass": ["top", "organizationalRole"],
            "cn": "svc-test",
            "userPassword": "fixture-only-password",
        },
    )
    conn.strategy.add_entry(
        "uid=alice," + BASE_PEOPLE,
        {
            "objectClass": ["top", "inetOrgPerson"],
            "uid": "alice",
            "cn": "Alice Test",
            "sn": "Test",
        },
    )
    conn.strategy.add_entry(
        "uid=alice2," + BASE_PEOPLE,
        {
            "objectClass": ["top", "inetOrgPerson"],
            "uid": "alice2",
            "cn": "Alice Two",
            "sn": "Two",
        },
    )
    conn.strategy.add_entry(
        "uid=bob," + BASE_PEOPLE,
        {
            "objectClass": ["top", "inetOrgPerson"],
            "uid": "bob",
            "cn": "Bob Test",
            "sn": "Test",
        },
    )
    if not conn.bind():
        raise RuntimeError("Fixture mock bind failed")
    return conn


def search_exact_uid(conn, uid):
    search_filter = build_exact_user_filter(uid)
    conn.search(
        search_base=BASE_PEOPLE,
        search_filter=search_filter,
        search_scope=SUBTREE,
        attributes=["uid", "cn"],
        size_limit=2,
        time_limit=3,
    )
    return [entry.entry_dn for entry in conn.entries]
~~~

This example targets **simple filter lookup behavior**. Mock strategies do not guarantee simulating full schema checks, ACLs, referrals, TLS, matching rules, or indexing of production LDAP servers. Across OpenLDAP/Active Directory and other providers, group, attribute, and error semantics can differ.

## 15. Testing mock search: asterisks do not expand results

~~~python
import unittest


class LdapMockSearchTests(unittest.TestCase):
    def setUp(self):
        self.conn = make_mock_directory()

    def tearDown(self):
        self.conn.unbind()

    def test_exact_match(self):
        dns = search_exact_uid(self.conn, "alice")
        self.assertEqual(
            dns,
            ["uid=alice," + BASE_PEOPLE],
        )

    def test_wildcard_looking_value_is_not_prefix_search(self):
        dns = search_exact_uid(self.conn, "alice*")
        self.assertEqual(dns, [])

    def test_filter_structure_looking_text_is_not_applied(self):
        # Fixture string, not an executed filter.
        dns = search_exact_uid(
            self.conn,
            "alice*)(uid=*)",
        )
        self.assertEqual(dns, [])

    def test_missing_user(self):
        self.assertEqual(
            search_exact_uid(self.conn, "not-found"),
            [],
        )
~~~

Here, `uid=alice*` is a literal input that **must not match `alice` and `alice2` as a wildcard**. The test deliberately uses syntax-looking strings to prove the filter builder keeps values separate from grammar, with no real accounts or production credentials needed.

### Possible differences between mock and server

A directory with case-insensitive matching rules or Unicode normalization may return different results when `uid` contains uppercase/diacritics. Do not expect identical DN string capitalization across all providers. Integration tests should assert an **expected set of identities** rather than relying on entry ordering when servers do not guarantee sorting.

## 16. Verifying the filter builder with a spy LDAP client

Using a spy lets you verify **the exact arguments passed to the API** without depending on a mock parser:

~~~python
class SpyDirectory:
    def __init__(self):
        self.calls = []
        self.entries = []

    def search(self, **kwargs):
        self.calls.append(kwargs)
        self.entries = []
        return True


def test_search_uses_fixed_scope_and_encoded_value():
    directory = SpyDirectory()
    search_exact_uid(directory, "a*b")

    assert len(directory.calls) == 1
    call = directory.calls[0]
    assert call["search_base"] == BASE_PEOPLE
    assert call["search_scope"] == SUBTREE
    assert call["attributes"] == ["uid", "cn"]
    assert call["size_limit"] == 2
    assert call["time_limit"] == 3
    assert call["search_filter"] == (
        r"(&(objectClass=inetOrgPerson)(uid=a\2ab))"
    )
~~~

Strength: proves **base, scope, attributes, and resource limits are server-owned**, and the filter is built from the escaped value. Weakness: the spy does not prove how a real LDAP server evaluates the filter or enforces ACLs.

## 17. Java JNDI: using filter arguments instead of string concatenation

JNDI offers `DirContext.search` overloads that pass the **filter expression and arguments separately**; the provider substitutes placeholders using LDAP filter parameter escaping semantics.

~~~java
import javax.naming.Context;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

final class LdapUsers {
    private static final String BASE_DN =
        "ou=people,dc=example,dc=test";

    static boolean existsByUid(
        DirContext ctx,
        String uid
    ) throws NamingException {
        if (uid == null || uid.isEmpty() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }

        String filter =
            "(&(objectClass=inetOrgPerson)(uid={0}))";

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setCountLimit(2);
        controls.setTimeLimit(3000);
        controls.setReturningAttributes(new String[]{"uid"});

        // Use JNDI filter argument substitution.
        // DO NOT pass uid via String.format or concatenation.
        NamingEnumeration<SearchResult> results =
            ctx.search(BASE_DN, filter, new Object[]{uid}, controls);
        try {
            int count = 0;
            while (results.hasMore()) {
                results.next();
                count++;
                if (count > 1) {
                    throw new IllegalStateException(
                        "Duplicate uid matches"
                    );
                }
            }
            return count == 1;
        } finally {
            results.close();
        }
    }
}
~~~

The advantage is **keeping filter syntax fixed** while passing `uid` as an assertion-value argument. **Never use `String.format("...(uid=%s)", uid)`**, because format strings do not perform LDAP escaping. `setCountLimit` and `setTimeLimit` add resource protection; provider/server behavior can vary, so test on the real target.

### Caveats for this approach

- Verify that your **JNDI provider/version** actually performs proper escaping when substituting `{0}`.
- Placeholders apply to **assertion values**, never raw attribute names or user-supplied LDAP filter sources.
- `existsByUid` checks only match counts; it **does not verify a password** and grants no authentication session.
- Where uniqueness is required, explicitly distinguish `0`, `1`, and **more than `1`**; `countLimit=2` helps detect duplicates, though other LDAP limits may affect results.
- Never treat `SearchResult.getName()` as a trusted path without understanding DN/provider semantics.

## 18. Testing Java JNDI in layers

Rather than manually verifying filter strings alone, check both the **JNDI API call** and **results against a test LDAP server**.

### Layer 1 — Unit

Write tests for null, empty, overlong `uid`, `*`, parentheses, backslashes, Unicode, and quoted values. Use a mock/spy `DirContext` to verify `search(base, filterExpression, args, controls)` receives:

~~~text
base = ou=people,dc=example,dc=test
filterExpression = (&(objectClass=inetOrgPerson)(uid={0}))
args = [rawUserUid]
controls = SUBTREE / countLimit=2 / timeLimit=3000
~~~

**Note:** seeing the raw UID in `args` **at the JNDI API boundary** is expected: the provider handles encoding when building the request. Do not pre-escape `uid` before passing it to a filter-arguments API, as that causes double escaping and wrong matches.

### Layer 2 — Integration

Run `LdapUsers.existsByUid` against a test directory containing `alice`, `alice2`, `bob`; assert:

| Input | Expected |
|---|---|
| `alice` | `true` |
| `not-found` | `false` |
| `alice*` | `false` if no such literal UID exists |
| `alice)(uid=*)` | `false` |
| Empty/null | Validation error before directory call |
| UID matching multiple real entries | Error/deny, never pick first entry |

To test **provider argument escaping**, verify against the real provider: a JUnit unit mock proves only that the app **called the right overload**, not that JNDI performs substitution accurately.

## 19. Testing LDAP across other APIs: never extrapolate from one helper

A system often has multiple paths:

~~~text
login(username)
findByEmail(email)
searchEmployees(prefix)
getGroupMembers(groupId)
lookupManager(employeeId)
resolveUserDn(uid)
adminDirectoryExport(filter)
~~~

Fixing only `findByUid` leaves other paths exposed. For each API, determine:

- Which inputs are **assertion values**?
- Does any code path let inputs determine **attribute names, operators, full filters, base DNs, or scopes**?
- Do all paths use context-appropriate filter builders/argument APIs?
- Are attribute lists and result counts bounded?
- Are principal permissions checked after search?
- Do tests traverse the **real public/API interface** and inspect side effects?

A **search endpoint legitimately needing complex queries** should accept a **typed query DSL/AST with an allowlist** and compile it into a server-owned LDAP filter; never accept raw filter strings just because users have access to search UI.

## 20. Exact-match, prefix-search, and wildcard policies must differ

Two features can have different requirements:

1. **Login:** match an exact identifier, disallowing wildcards.
2. **Directory search:** allow prefix matching on `cn`, where the `*` character is added by the app, never controlled by users.

### Testing exact match

~~~python
def exact_uid_filter(uid):
    raw = require_uid_text(uid)
    return "(uid=" + escape_filter_chars(raw) + ")"

assert exact_uid_filter("ali*") == r"(uid=ali\2a)"
~~~

### Testing intentional prefix search

~~~python
def prefix_uid_filter(prefix):
    raw = require_uid_text(prefix)
    if len(raw) < 2:
        raise ValueError("Prefix too short")
    escaped = escape_filter_chars(raw)
    # Trailing * is owned by code: this is the filter wildcard.
    return f"(uid={escaped}*)"

assert prefix_uid_filter("ali") == "(uid=ali*)"
assert prefix_uid_filter("ali*") == r"(uid=ali\2a*)"
~~~

The difference lies in **who owns the asterisk**. In `prefix_uid_filter("ali*")`, the user's asterisk is escaped to `\2a` (literal data); the trailing `*` is intentionally appended by the server per the prefix-search contract.

**Critical test:** `ali*` must never turn into `(uid=ali**)` or `(uid=*)`, broadening results. If username policy forbids asterisks, reject early; the builder should still protect filter construction independently.

## 21. Attribute names and operators must be allowlisted

An advanced search may let users filter by `uid`, `cn`, or `mail`. Concatenating raw attribute names is a mistake:

~~~python
def unsafe_filter(field, value):
    return f"({field}={value})"  # Both field and value are untrusted.
~~~

Redesigned:

~~~python
ALLOWED_ATTRIBUTES = {
    "username": "uid",
    "displayName": "cn",
    "email": "mail",
}


def exact_field_filter(field_key, raw_value):
    if field_key not in ALLOWED_ATTRIBUTES:
        raise ValueError("Unsupported search field")
    if not isinstance(raw_value, str):
        raise TypeError("Expected text")
    if len(raw_value) > 128:
        raise ValueError("Search value too long")
    attribute = ALLOWED_ATTRIBUTES[field_key]
    return f"({attribute}={escape_filter_chars(raw_value)})"
~~~

Here `field_key` maps to **server-owned attribute identifiers**, while `raw_value` is an assertion value requiring filter escaping. Never rely on LDAP filter escaping to protect attribute names: a name is **syntax**, requiring an allowlist or grammar-aware query builder.

### Additional checks

- Disallow `userPassword`, `unicodePwd`, `mailAlternateAddress`, or other sensitive attributes unless business rules explicitly permit them.
- Disallow user-selected matching-rule OIDs or extensible match syntax unless explicitly governed by policy.
- Never let clients send raw `(&(..)(..))` strings and call it safe "advanced search."
- Disallow arbitrary `NOT` or `OR` logic exceeding business rules.

## 22. DN/RDN testing per RFC 4514

LDAP DNs use different escaping from filters. If an app builds an RDN from a user-supplied name, use the library's DN/RDN builder:

~~~python
from ldap3.utils.dn import escape_rdn


def build_profile_dn(raw_uid):
    uid = require_uid_text(raw_uid)
    return (
        "uid=" + escape_rdn(uid) +
        ",ou=people,dc=example,dc=test"
    )
~~~

In `ldap3`, `escape_rdn` is for **RDN values**, not filter assertion values. DN test cases to include:

| Input RDN value | Risk if concatenated raw | Expectation |
|---|---|---|
| `Alice,Admin` | Comma treated as DN separator | Value creates no extra RDN |
| `A+B` | Plus signifies multi-valued RDN | Value adds no attribute |
| `#team` | Leading `#` has special semantics | Value does not alter structural type |
| ` Alice` | Leading space | Value represented accurately |
| `Alice ` | Trailing space | Value represented accurately |
| `A\\B` | Backslash escape | Value round-trips accurately |
| `A=B` | Equals is significant in DNs | Value adds no extra attribute |

**Never design APIs accepting raw DNs from users** when looking up a user. Prefer taking an opaque `uid` and searching within a server-configured base DN. A DN builder may still be needed when creating/updating entries; test against a real DN normalizer/parser.

### DN round-trip tests

Good tests compare **parsed DN structure** rather than blindly comparing serialized strings, because LDAP servers and libraries may canonicalize diacritics, casing, and equivalent escapes differently. If doing string round-trips, pin parser/version rules first and verify input cannot inject new RDNs.

## 23. Search base DN and scope: a safe filter can still leak data

A properly escaped filter like:

~~~ldap
(uid=alice)
~~~

can still return cross-tenant entries if the **base DN or search scope is overly broad** and the service account has read access across the whole forest.

Example logical partitioning:

~~~text
ou=tenant-a,ou=people,dc=example,dc=test
ou=tenant-b,ou=people,dc=example,dc=test
~~~

If a caller in tenant A may see only tenant A, the base DN must be derived **from the authenticated tenant and a server-side mapping**, never taking a raw `tenantDn` from the body.

~~~python
TENANT_SEARCH_BASES = {
    "tenant-a": "ou=tenant-a,ou=people,dc=example,dc=test",
    "tenant-b": "ou=tenant-b,ou=people,dc=example,dc=test",
}


def search_base_for_principal(principal):
    tenant_id = principal.tenant_id  # Authenticated context.
    try:
        return TENANT_SEARCH_BASES[tenant_id]
    except KeyError:
        raise PermissionError("Tenant not authorized for LDAP search")
~~~

### Required assertions

1. Requests containing arbitrary `tenantDn` are ignored/rejected per schema.
2. Tenant A always passes the `search_base` mapped to tenant A.
3. Tenant A never sees tenant B's entry even when `uid` matches.
4. Never fall back to `dc=example,dc=test` if tenant mapping fails.
5. The service bind account holds no privileges beyond its required scope where the directory supports matching ACLs.

**This is an authorization test**, not a pure escaping test. Still, it is essential to conclude an LDAP lookup path is safe for the product's goals.

## 24. Search scopes `BASE`, `ONELEVEL`, and `SUBTREE` must match business intent

| Scope | Search set | Test scenario |
|---|---|---|
| `BASE` | Entry at exact base | Fetch attributes of an already-verified DN |
| `ONELEVEL` | Direct child entries only | List direct users inside one OU |
| `SUBTREE` | Base and all descendants | Search when nested OUs are permitted |

Tests should prove scope **never widens silently** on error fallbacks. Helper example:

~~~python
def search_direct_children(conn, base_dn, search_filter):
    from ldap3 import LEVEL
    return conn.search(
        search_base=base_dn,
        search_filter=search_filter,
        search_scope=LEVEL,
        attributes=["uid"],
        size_limit=50,
        time_limit=3,
    )
~~~

`LEVEL` corresponds to **one-level search** in `ldap3`. Check the actual library API you use; do not assume `SUBTREE` means "one level." In the test directory, seed an entry in a child OU and assert it **does not appear when scope=ONELEVEL**.

## 25. Authentication: a search match does not prove password knowledge

A dangerous logic flaw:

~~~python
def unsafe_login(username, password, conn):
    # WRONG: treating search results alone as "logged in."
    return len(search_exact_uid(conn, username)) > 0
~~~

Even with flawless filter escaping, anyone knowing only a username could authenticate if the app fails to **verify the secret/credential via bind or an approved auth mechanism**.

### Typical login flow (conceptual)

~~~text
User supplies username + password
 -> Server checks types/lengths, rate limits
 -> Service-account lookup with protected filter
 -> Ensure 1 unique enabled user in allowed base
 -> Verify password via secure LDAP bind
 -> Check group/role/tenant/MFA per policy
 -> Issue application session/token
~~~

**Never bind with a raw concatenated DN** like `"uid=" + username + ",..."` without a DN builder; even better, bind using the DN returned from the verified directory entry lookup. Never log passwords/bind credentials or let them appear in test output.

### Cases to test

- Valid username + wrong password → reject.
- Valid username + right password but disabled/locked → reject per policy.
- Nonexistent username → reject.
- Search returns more than one user → fail closed.
- Username with LDAP-special chars → does not alter filter.
- Empty password → reject **before binding**, preventing an LDAP server/provider from treating it as an anonymous bind.
- No detailed error differences enabling username enumeration against product policy.
- On success, session carries **server-established identity**, never role/tenant from request body.

## 26. Password and bind semantics: tests must match the provider

LDAP servers can differ in:

- Anonymous/simple binds and handling of empty passwords.
- Account lockout/disabled state/password expiration.
- Distinguished Name vs. alternate UPN login.
- Referral behavior during binds or lookups.
- TLS, SASL, and authentication mechanisms.
- Response codes and diagnostic messages.

Do not write a test demanding "empty password must return LDAP code X" across all providers; verify **the application rejects at the API layer before calling LDAP** when policy disallows empty passwords.

Validation example:

~~~python
def require_password_for_login(value):
    if not isinstance(value, str):
        raise TypeError("Password must be text")
    if not value:
        raise ValueError("Password is required")
    if len(value) > 1024:
        raise ValueError("Password exceeds request limit")
    return value
~~~

**Never strip or arbitrarily normalize passwords.** Whitespace can be a valid part of a secret, and modifying it alters the credential. The length cap here is **illustrative** and should match your system's password policy.

## 27. Directory ACLs and least-privilege bind identities

A correct filter test does not replace verifying **directory server access control**. Maintain at least two accounts in the test directory:

- **Limited service account:** reads only granted attributes like `uid`, `cn` inside the allowed OU.
- **Test admin/bootstrap account:** used only to seed fixtures and manage the isolated environment, never by regular app paths.

Tests:

1. Anonymous bind cannot read non-public entries/attributes.
2. Service account cannot read `userPassword` or secret attributes (per server/schema).
3. Service account cannot modify/delete entries if the app only needs read access.
4. Service account cannot read entries outside permitted OUs/tenants.
5. If the directory returns insufficient access, the app does not retry with admin credentials.
6. Directory admin bind DN/secrets never appear in app requests or SIEM events.

With Microsoft Active Directory or complex ACL setups, exact rules differ from OpenLDAP; **test directly against the target server/provider**, never extrapolating from `ldap3.MOCK_SYNC`.

## 28. Group membership and post-LDAP-search authorization

An app might look up a user by `uid` and then query `admins`/role groups. If the group filter uses raw user input, an injection flaw in the **second step** can be worse than profile lookup.

~~~text
lookup user DN
 -> verify unique identity
 -> query group membership
 -> map approved directory groups to application roles
 -> enforce operation permission
~~~

### Key test cases

| Scenario | Expectation |
|---|---|
| User belongs to granted group | Receives exact role per mapping |
| User does not belong to group | Receives no role via lookup error |
| Client-supplied group name outside allowlist | Rejected/ignored; server-owned role mapping |
| Username/filter-special input | Does not broaden group query |
| Two entries share same display name | Never merges two identities |
| Nested group membership | Tested per server semantics and product policy |
| Group removed between two requests | Authorization re-evaluated/cached per freshness policy |
| Directory lookup fails | Never falls back to granting admin role |

`memberOf`, `member`, `uniqueMember`, and recursive group rules vary across providers; never assume universal matching rules across all directories. **Enforce role mapping at the application layer** even when LDAP returns accurate groups.

## 29. Attribute projection: fetch only fields required for the feature

LDAP `search` accepts an `attributes` list. Fetching everything and filtering in the UI increases exposure risks:

~~~python
# Avoid treating every attribute as public by default.
conn.search(
    search_base=BASE_PEOPLE,
    search_filter=build_exact_user_filter("alice"),
    attributes=["*"],
)
~~~

Instead, specify a **fixed allowlist**:

~~~python
PUBLIC_USER_FIELDS = ["uid", "cn", "mail"]

conn.search(
    search_base=BASE_PEOPLE,
    search_filter=build_exact_user_filter("alice"),
    search_scope=SUBTREE,
    attributes=PUBLIC_USER_FIELDS,
    size_limit=2,
    time_limit=3,
)
~~~

**Defense in depth:** the service account must have matching ACLs, and the API returns only the authorized subset. `attributes=["*"]` returns user attributes per server semantics (not necessarily operational attributes), yet remains far too broad for an endpoint needing only `uid`.

### Mandatory tests

1. Spy confirms the attribute list does not come from the request body.
2. Response JSON contains no attributes outside the public schema.
3. Admin endpoints enforce separate field-level authorization.
4. Adding a new sensitive attribute to the directory schema **does not auto-expose** it through the API.
5. Logs/metrics do not dump entire entry objects on errors.

## 30. Search size/time limits and LDAP query cost

Even without filter injection, a valid yet overly broad query can consume heavy CPU/indexes or return huge datasets. Test **operation cost** alongside syntax safety.

Suggestion:

~~~python
def bounded_people_search(conn, safe_filter):
    return conn.search(
        search_base=BASE_PEOPLE,
        search_filter=safe_filter,
        search_scope=SUBTREE,
        attributes=["uid", "cn"],
        size_limit=100,
        time_limit=3,
    )
~~~

Practical limits include:

- Max search results/entries on server and client.
- LDAP time limits and HTTP request deadlines.
- Server-side query/index cost and concurrency quotas.
- Principal/tenant rate limits.
- Page size and maximum allowed pages.
- Retry budgets; never retry infinitely on referral/network errors.

**Testing distinction:** a 100-entry limit does not mean the directory avoided scanning or processing thousands of candidates. Optimize base/scope/indexes/filter selectivity and monitor server CPU/query metrics. Server-side limits and provider behavior for `size_limit` and `time_limit` vary; measure on the real provider.

## 31. Referrals: testing without leaking credentials

An LDAP server can return a **referral** pointing to another LDAP URL/server. If the client follows referrals automatically, it might connect somewhere outside application control or forward credentials under unauthorized conditions.

### Verification goals

1. Application enforces an **explicit referral policy**: disable automatic following when unneeded; if required, use an allowlist and control which credentials are sent on the new hop.
2. Out-of-policy referrals result in **rejection/controlled errors**, never falling back to out-of-scope data.
3. Credentials are never transmitted to unapproved hosts.
4. Referral loops or long chains have hop/time caps.
5. Referrals cannot alter tenant/resource authorization.

### Python `ldap3` illustrative config

~~~python
from ldap3 import Connection, Server

# Server chosen from trusted config, never from request.
server = Server("ldap-test.example.test", connect_timeout=3)

connection = Connection(
    server,
    user="cn=svc-test,dc=example,dc=test",
    password="fixture-only-password",
    auto_referrals=False,
    receive_timeout=3,
)
~~~

**This snippet illustrates only `auto_referrals=False`; never use plaintext/simple binds outside mocked/isolated environments.** For integration/production, enable TLS and certificate validation as shown next. Turning off referrals alone is not sufficient protection against all server-side URL access.

### Java JNDI

~~~java
env.put(Context.REFERRAL, "throw");
~~~

`throw` lets callers decide how to handle referrals instead of following automatically. If code catches the referral exception and blindly retries the returned URL without validation, the bug persists; tests must exercise **the actual retry path**.

## 32. TLS/LDAPS, certificate validation, and bind credentials

Proper filter escaping fails overall security if usernames/passwords travel via simple bind over an unprotected network.

### Test configuration for a test LDAP server

~~~python
import ssl
from ldap3 import Connection, Server, Tls

# Host, CA, and credential must come from the test environment,
# never from user requests.
tls = Tls(
    validate=ssl.CERT_REQUIRED,
    ca_certs_file="/secure/test-ca.pem",
)
server = Server(
    "ldap-test.example.test",
    port=636,
    use_ssl=True,
    tls=tls,
    connect_timeout=3,
)
conn = Connection(
    server,
    user="cn=svc-test,dc=example,dc=test",
    password="test-secret-from-secret-manager",
    auto_referrals=False,
    receive_timeout=3,
)
~~~

`/secure/test-ca.pem` and credential strings are **documentation placeholders**, not real paths/secrets. Production code reads credentials from a secret manager and environment trust store while **checking hostnames** per configuration/provider; never disable certificate verification just to make tests pass easily.

### Required negative tests

| Case | Expectation |
|---|---|
| Certificate not signed by trusted CA | Connection/bind fails |
| Hostname mismatches certificate | Fails per TLS policy |
| Expired certificate | Fails |
| Test attempts plaintext simple bind outside permitted env | Config validation rejects |
| Wrong bind password | Login denied |
| Referral to untrusted endpoint | Credentials not sent |
| Network timeout | Fails closed and issues no session |

**Note:** `ssl.CERT_REQUIRED` and CA files are parts of TLS validation; exact hostname-checking behavior must be verified against the `ldap3`/Python/server TLS version in use rather than assuming one line covers everything.

## 33. Integration tests with an isolated directory

A true integration suite needs a team-controlled **test LDAP server**, such as a sandboxed OpenLDAP instance or a test directory matching your vendor. Never use production directories to test payloads, wildcard expansion, or load.

### Vendor-neutral setup steps

1. Provision a dedicated directory fixture with an authorized suffix/OU.
2. Create a limited service account plus users `alice`, `alice2`, `bob`, a disabled user, and a cross-tenant user.
3. Configure TLS/CA and ACLs matching the policy under test.
4. Configure search size/time limits, test indexes, and DNS/referral controls.
5. Seed reproducible data, resetting before each suite or test run.
6. Initialize clients **only from trusted test settings**; fail if the target host is outside the test allowlist.
7. Execute input cases; assert **returned DN sets**, LDAP error categories, and absence of unauthorized effects.
8. Tear down and clean up credentials/fixtures per environment policy.

### Avoid over-relying on raw DN string equality

LDAP servers may return DNs with different casing or equivalent encodings per their rules. When comparing identities, use an **appropriate DN parser/equality check** or compare test-defined identity attributes rather than making lowercase string matching your sole criterion.

## 34. Python integration test scaffold with environment guards

This test structure **runs only when the test environment is explicitly opted in**, never connecting to any LDAP server on module import:

~~~python
import os
import ssl
import unittest

from ldap3 import Connection, Server, Tls, SUBTREE


class LdapIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.getenv("LDAP_TEST_ENABLED") != "yes":
            raise unittest.SkipTest("Explicit LDAP test opt-in required")

        host = os.environ["LDAP_TEST_HOST"]
        if host not in {"ldap-test.example.test", "127.0.0.1"}:
            raise unittest.SkipTest("Host not in test allowlist")

        # Depending on test setup, 127.0.0.1 needs a certificate
        # matching hostname/IP; never disable TLS verification.
        tls = Tls(
            validate=ssl.CERT_REQUIRED,
            ca_certs_file=os.environ["LDAP_TEST_CA_FILE"],
        )
        server = Server(
            host,
            port=636,
            use_ssl=True,
            tls=tls,
            connect_timeout=3,
        )
        cls.conn = Connection(
            server,
            user=os.environ["LDAP_TEST_BIND_DN"],
            password=os.environ["LDAP_TEST_BIND_PASSWORD"],
            auto_referrals=False,
            receive_timeout=3,
        )
        if not cls.conn.bind():
            raise AssertionError("LDAP fixture bind failed")

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "conn"):
            cls.conn.unbind()

    def query_uid(self, uid):
        self.conn.search(
            search_base="ou=people,dc=example,dc=test",
            search_filter=build_exact_user_filter(uid),
            search_scope=SUBTREE,
            attributes=["uid"],
            size_limit=2,
            time_limit=3,
        )
        return {
            str(entry.uid.value)
            for entry in self.conn.entries
        }

    def test_exact_search(self):
        self.assertEqual(self.query_uid("alice"), {"alice"})

    def test_metacharacters_do_not_expand_results(self):
        self.assertEqual(self.query_uid("alice*"), set())
        self.assertEqual(
            self.query_uid("alice*)(uid=*)"),
            set(),
        )
~~~

### Assumptions and execution notes

- Directory test fixtures must have the schema, OUs, and users expected by the tests.
- The host allowlist **is illustrative** and must be configured for owned environments; **never pass `LDAP_TEST_ENABLED=yes` into production CI** without checking host/credential isolation.
- Testing against `127.0.0.1` requires a certificate with a matching IP SAN or a properly resolved test hostname; never disable certificate checks to pass.
- Sharing one connection across tests can cause state or ordering bugs; if tests mutate the directory, isolate fixtures/connections or reset explicitly.
- If `conn.search` returns an error code (`sizeLimitExceeded`, `timeLimitExceeded`, `noSuchObject`...), assert the **result code** and fail closed rather than silently returning `set()`.
- Never print `LDAP_TEST_BIND_PASSWORD` into logs, failure messages, or CI artifacts.

This is an **integration scaffold**, not a promise that all providers share identical naming/ACL/matching semantics. A production-grade setup adds connection lifecycle/isolation, cleanup, and explicit result-code classification.

## 35. LDAP result-code assertions: empty, error, and partial results differ

A lookup call:

~~~python
conn.search(
    search_base=base,
    search_filter=filter_text,
    search_scope=SUBTREE,
    attributes=["uid"],
    size_limit=2,
    time_limit=3,
)
~~~

must not read `conn.entries` alone and assume **empty entries** means **user does not exist**:

| Result | Possible meaning | Reaction |
|---|---|---|
| Search success + 0 entries | No match in scope | Not found (per policy) |
| Search success + 1 entry | One candidate found | Proceed to identity/authz checks |
| Search success + ≥2 entries | Non-unique | Deny/fail closed during login |
| `noSuchObject` | Base DN missing or scope mismatch | Check config; never broaden base automatically |
| `invalidDNSyntax` | Invalid DN | Never retry with another raw DN |
| `invalidCredentials` | Bind failed | Authn deny; leak no details |
| `insufficientAccessRights` | ACL denied | Authorization deny |
| `sizeLimitExceeded` | Search hit limit | Never treat partial results as complete |
| `timeLimitExceeded` | Query too slow | Fail closed; enforce rate/timeout policy |
| Referral | Points to another directory | Handle per referral policy |
| Network/TLS timeout | Unable to verify identity | Issue no session |

Names and codes here **describe standard LDAP result semantics**; SDKs may map them to distinct exceptions/codes. A client library may return partial entries alongside a non-success result code; **never grant privileges from partial entries** unless you confirm the search completed cleanly.

### Fail-closed tests for partial results

When a mock server/spy returns partial data with `sizeLimitExceeded`, the app must detect an **unsuccessful search** and refuse to pick the first entry for role decisions. Conversely, in an intentionally paginated list/search UI, partial results may be handled when contracts, authorization, and continuation controls are explicit—never apply that logic to authentication.

## 36. Unicode, case folding, and matching rules

LDAP is not ASCII-only. Usernames/emails/names may carry Vietnamese diacritics, combining Unicode characters, casing variations, or code points that look similar to users.

Suggested fixtures:

~~~text
alice
ALICE
Nguyễn
Nguye\u0302n
name+tag@example.test
user(test)
user\name
~~~

In `Nguye\u0302n`, the notation illustrates a combining sequence and does not imply equivalence across all name spellings. Matching rules **depend on attribute schema and LDAP server**, and may or may not be case-insensitive.

### Test properties independently

1. **Filter escaping:** parentheses, `*`, and backslashes never become syntax.
2. **Encoding:** strings convert to UTF-8 cleanly without corrupting characters.
3. **Normalization:** apply normalization only if specified by the data contract; never normalize passwords silently.
4. **Matching:** test casing/collation on the real LDAP server; do not infer from Python's `lower()`.
5. **Uniqueness:** if two distinct strings match the same LDAP entry under server rules, login must still enforce unique identity resolution.
6. **Logging:** avoid raw PII when testing Unicode; use synthetic test strings.

Do not misclassify *confusable text* as injection. Unicode spoofing is an independent identity/UX concern; filter escaping alone does not solve it.

## 37. NUL characters and text length: test at the right layer

LDAP filter strings require escaping NUL if used as assertion data, yet many business rules **forbid NUL in usernames upfront**:

~~~python
def test_uid_rejects_nul_before_ldap_search():
    directory = SpyDirectory()
    try:
        search_exact_uid(directory, "ali\x00ce")
    except ValueError:
        pass
    else:
        raise AssertionError("NUL must be rejected")

    assert directory.calls == []
~~~

This tests rejection before calling LDAP. A separate escaping-library test can verify `escape_filter_chars("\x00")` yields `\00` per RFC 4515 (pay attention to string literal escaping in the test language).

For length, check more than `len(uid)`:

- Cap HTTP body bytes, and URL length if `uid` comes from query strings.
- Cap character/UTF-8 byte counts per LDAP schema/server limits.
- Cap final filter source length to prevent input expansion from burning resources.
- Cap search counts/concurrency and timeouts at the service.

**Maintain a single source of truth for limits** matching the product contract; test min-1, min, max, max+1, and Unicode boundaries. An overlong UID may be legitimately rejected, though testing it does not prove LDAP injection.

## 38. Property-based testing: filters retain fixed structure as values vary

Instead of testing only a few hand-picked strings, use `hypothesis` in a Python test environment to assert **what must always hold** across valid UIDs.

~~~python
# pip/test dependencies: ldap3, hypothesis
from hypothesis import given, strategies as st
from ldap3.utils.conv import escape_filter_chars


@given(
    st.text(
        alphabet=st.characters(
            whitelist_categories=("L", "N", "P", "S", "Zs")
        ),
        min_size=1,
        max_size=64,
    )
)
def test_filter_property_preserves_structure(uid):
    escaped = escape_filter_chars(uid)
    filter_text = build_exact_user_filter(uid)

    assert filter_text == (
        "(&(objectClass=inetOrgPerson)(uid=" +
        escaped +
        "))"
    )

    # Filter spawns no extra syntax parentheses from value.
    assert filter_text.count("(") == 3
    assert filter_text.count(")") == 3

    # Exact-match filter contains no raw wildcard.
    assert "*" not in filter_text
~~~

**Limitations:** these assertions check **structural invariants** for a specific builder. They do not independently prove an LDAP server interprets all Unicode/matching rules properly. `Hypothesis` may generate characters outside a product's username policy; separate **escaping** tests from **business validation** tests and constrain alphabets to match the contract.

### Metamorphic tests against the server

A stronger property on a test directory:

~~~text
Given: a directory fixture with exact UID names
When: user sends value X containing filter-special chars
Then: search_exact_uid(X) returns only entries with UID
      equal to X under the server's defined matching rule
And: never returns all users merely because X contains '*'
~~~

Do not assume visually similar Unicode UIDs match in a specific way without checking server matching rules. Use a corpus with explicit expected identities.

## 39. Mutation testing: does removing escaping fail the tests?

One way to measure suite effectiveness is **mutation**:

1. Temporarily replace `escape_filter_chars(uid)` with `uid` on a test-only branch.
2. Run unit/property/integration tests against the directory fixture.
3. Verify at least one test fails because filter syntax or returned results expanded.
4. Restore safe code and verify the entire suite passes.

Never apply mutations in production or commit vulnerable code to deployable branches.

### Mutations tests should catch

| Mutation | Test that must fail |
|---|---|
| Remove asterisk escaping | Exact-match wildcard test |
| Remove parenthesis escaping | Filter-structure property or parser test |
| Remove backslash escaping | Backslash fixture/parser test |
| Let user choose raw attribute name | Attribute allowlist negative test |
| Let user send base DN | Cross-tenant/base spy test |
| Remove search count limit | Resource-boundary test |
| Remove duplicate match check | Fail-closed authentication test |
| Remove server-side role mapping | Authorization test |
| Follow referrals to arbitrary hosts | Referral policy test |
| Return full LDAP errors | API privacy/error test |

Mutation testing reveals tests that **only exercise the happy path** without truly locking down the trust boundary.

## 40. Filter composition: multiple conditions must keep fixed structure

A search endpoint may require:

~~~ldap
(&(objectClass=inetOrgPerson)(uid=alice)(accountStatus=active))
~~~

When status and tenant are server-owned, prevent users from injecting raw `(accountStatus=...)` or adding `(|...)`:

~~~python
ALLOWED_ACCOUNT_STATUS = {"active", "pending"}


def build_people_filter(raw_uid, status):
    uid = require_uid_text(raw_uid)
    if status not in ALLOWED_ACCOUNT_STATUS:
        raise ValueError("Invalid status")

    uid_value = escape_filter_chars(uid)
    status_value = escape_filter_chars(status)

    return (
        "(&(objectClass=inetOrgPerson)"
        f"(uid={uid_value})"
        f"(accountStatus={status_value}))"
    )
~~~

### Composite filter tests

~~~python
def test_composite_filter_does_not_allow_raw_or_branch():
    result = build_people_filter("alice*)(uid=*)", "active")
    assert result == (
        r"(&(objectClass=inetOrgPerson)"
        r"(uid=alice\2a\29\28uid=\2a\29)"
        r"(accountStatus=active))"
    )


def test_unknown_status_rejected():
    try:
        build_people_filter("alice", "not-a-status")
    except ValueError:
        pass
    else:
        raise AssertionError("Expected validation failure")
~~~

**Note on example:** `accountStatus` is an **illustrative test-directory attribute**, not present in all LDAP schemas. In real deployments, verify server schema, matching rules, and how application statuses map.

### Client-requested complex filters

If the UI needs `AND/OR` searches, accept a **typed request**:

~~~json
{
  "match": "all",
  "conditions": [
    {"field": "username", "op": "equals", "value": "alice"},
    {"field": "email", "op": "equals", "value": "a@example.test"}
  ]
}
~~~

The server supports only **allowlisted operators/fields**, with depth and total condition caps. A compiler builds the filter structure in code while escaping/binding every value. Never accept a raw filter string `(&(uid=...)(...))` from clients and assume it is safe.

## 41. End-to-end HTTP API: testing validation, LDAP calls, and responses

Example contract for an employee lookup endpoint:

~~~http
GET /api/directory/users?uid=alice
Authorization: Bearer TEST_TOKEN
~~~

Expected payload:

~~~json
{
  "users": [
    {"uid": "alice", "displayName": "Alice Test"}
  ]
}
~~~

### Real API tests

1. **Authenticated + authorized** user querying `uid=alice`: returns exact user with allowlisted fields.
2. `uid=not-found`: zero entries; leaks no directory schema.
3. `uid=alice*`: does not return both `alice` and `alice2` via wildcard.
4. `uid=alice)(uid=*)`: does not change filter logic; returns no extra results.
5. Wrong-type/empty/overlong `uid`: rejected **before calling the LDAP client**.
6. Unknown/extra query params rejected per endpoint schema.
7. Unauthorized tenant/user: **denied before releasing directory data**.
8. LDAP timeout/referral/access denied: API returns a neutral error without picking a first entry or falling back to admin.
9. Request IDs/traces contain no raw payloads/credentials.
10. Zero unintended process spawns, network fetches, or DB writes.

### Spy test for HTTP handler (pseudocode)

~~~text
Given: fake LDAP client records search(base, scope, filter, attrs)
When: GET /api/directory/users?uid=alice*
Then:
  HTTP response follows product contract
  LDAP search uses fixed base and scope
  filter contains uid=alice\2a as data assertion
  returned user set is NOT expanded to alice + alice2
  response contains only uid/displayName
~~~

Never assert HTTP status alone: a handler might return `400` after already executing a **broad LDAP search or logging sensitive data**. Combine spies with real integration directory results.

## 42. Error checks, username enumeration, and error handling

At a login endpoint, `uid` not found, wrong password, disabled account, and directory failure may have distinct internal error codes. Reflecting too much detail lets attackers infer valid accounts or directory topology.

### Sample API error policy

| Internal event | Suggested client response | Server telemetry |
|---|---|---|
| User not found | Generic authentication failure | Category `user_not_found` with restricted access |
| Wrong password | Generic authentication failure | Category `bind_denied` |
| Disabled user | Per security/UX policy | Category `account_disabled`, restricted access |
| Out-of-contract filter input | 400 for search API; generic for login | Category `input_validation` |
| Search time limit/LDAP down | Controlled service error | Category `directory_unavailable` |
| Tenant authorization fail | 403/404 per policy | Category `authorization_denied` |

**This does not mandate identical status codes across every API.** What matters is never leaking DNs, queries, bind names, internal hostnames, stack traces, or unintended account-existence differences. Timing/rate limiting also matters: a generic message alone may not stop enumeration via response times.

### Unit test for error mapping

~~~python
def test_ldap_exception_does_not_leak_query_or_dn():
    # Simulate internal error carrying sensitive details.
    internal = (
        "LDAP lookup failed at "
        "cn=svc-test,dc=example,dc=test"
    )
    public = map_directory_error_to_response(internal)
    # map_directory_error_to_response is a hypothetical app interface.
    assert "cn=svc-test" not in public.body
    assert "dc=example" not in public.body
~~~

This is a **pseudotest**: substitute the real error middleware in your codebase. Never put raw `error.message` into security metric labels.

## 43. Observability in LDAP tests: log evidence, never payloads

When an LDAP filter is rejected, emit structured events/metrics suitable for investigation:

~~~json
{
  "event_type": "security.ldap_filter_policy",
  "service": "identity-api",
  "route_template": "/api/directory/users",
  "operation": "user_lookup",
  "signal_type": "invalid_assertion_value",
  "outcome": "rejected",
  "rule_id": "LDAP-INPUT-003",
  "request_id": "req-test-43",
  "environment": "test"
}
~~~

Never attach `raw_username`, `password`, `bind_dn`, or `full_filter` to broadly shared events. If forensic detail is needed, gate it behind privileged access and tight retention.

### Useful metrics in integration/production

- `ldap_search_requests_total` by **operation, outcome, service**.
- `ldap_search_duration_seconds` by operation/outcome (bounded labels).
- `ldap_filter_validation_rejects_total` by reason/category.
- `ldap_bind_failures_total` with cardinality and privacy caps.
- `ldap_search_limit_exceeded_total`.
- `ldap_referral_rejected_total`.
- `ldap_tls_handshake_failures_total` by reason category.

Never use raw `uid`, full DNs, search filters, or credentials in Prometheus labels. Monitor **security and reliability** together, without treating isolated parser errors as proof of LDAP injection.

## 44. Non-destructive testing and scope boundaries

In security tests, there is no need to send millions of filters or scan every OU to prove missing resource limits. Instead:

1. Run against an **isolated LDAP test server** with dedicated accounts/permissions.
2. Seed a dataset just large enough to distinguish exact vs. wildcard matches, scopes, and ACLs.
3. Configure low time/size budgets in fixtures; verify reject/timeout behavior rather than trying to saturate the server.
4. Never fuzz production directories or public LDAP services.
5. Never run password sprays or brute-force attempts without authorization.
6. Never commit real credentials into source code, test artifacts, or CI logs.
7. Never run LDAP write/delete tests against shared directories without clear scope and cleanup.
8. Abort tests if fixtures/hosts differ from the expected test target.
9. When performance load testing is needed, run approved tests with resource quotas and monitoring.
10. When demonstrating a vulnerability, collect minimal proof without dumping directory data.

A safe test suite still **catches many injection and authorization flaws** without impacting real environments.

## 45. CI/CD: separating LDAP tests into privilege-scoped stages

Not every pull request needs to spin up a full directory. A pipeline can split stages:

~~~mermaid
flowchart TD
    A["Pull request"] --> B["Static checks + unit filter tests"]
    B --> C["ldap3 mock / spy tests"]
    C --> D["Ephemeral test LDAP + TLS/ACL"]
    D --> E["HTTP integration + cross-tenant assertions"]
    E --> F["Sanitized security report"]
    F --> G["Review / merge gate"]
    G --> H["Staging canary / controlled regression"]
~~~

### Stage 1 — Fast unit

- No network needed.
- Test validators/encoders/filter builders.
- Test that filter-syntax-looking inputs remain values.
- Verify base DN/attributes/scope via spies.
- Run on every PR with deterministic fixtures.

### Stage 2 — Mock integration

- Use `ldap3.MOCK_SYNC` or fake JNDI `DirContext`.
- Verify `0/1/many` handling, duplicate/invalid UIDs.
- Verify the service calls the client only after validation.
- Do not treat mocks as proof of ACL/TLS/referral security.

### Stage 3 — Real test LDAP

- Provision an isolated directory with fixtures.
- Connect over TLS with a test CA; least-privilege service account.
- Verify server matching, search scopes, schemas, and result codes.
- Verify cross-tenant ACLs and referral policies if applicable.
- Clean up fixtures/credentials afterward.

### Stage 4 — End-to-end

- Use test API accounts to run GET/login/group authorization flows.
- Check responses, events, and absence of unauthorized side effects.
- Enforce rate/time budgets; never point at production LDAP.

### Stage 5 — Release confidence

- Use controlled staging canaries; never fire raw injection traffic at production.
- Whenever library/provider versions change, run the compatible integration suite.
- On failure, report **the case, boundary, and expected behavior**; never log raw credentials or directory dumps.

## 46. Governance rules for test fixtures and secrets

A test that leaks real passwords or usernames is a severe flaw even if filter injection is blocked.

### Do

1. Use synthetic suffixes and users in isolated environments, e.g., `dc=example,dc=test`.
2. Grant test accounts least privilege with expiry/rotation.
3. Pull secrets from the CI secret store, never hardcoded in repos; strings like `fixture-only-password` belong only in pure in-memory mocks.
4. Log test outcomes by case ID, avoiding raw passwords or full bind DNs unless strictly needed.
5. Restrict read permissions on CI artifacts; purge reports containing sensitive data.
6. Restrict runner egress so tests cannot accidentally reach real directories.
7. Reset fixtures between suites so tests cannot interfere with each other.
8. Enforce an **explicit target allowlist** check before integration tests run.
9. Cap timeouts and concurrency so the test directory is not overloaded.
10. Document owners, scope, and environment-specific teardown.

### Do not

- Copy production LDAP data into test datasets without data governance and sanitization.
- Disable TLS certificate validation to pass builds.
- Enable anonymous/admin binds in shared environments.
- Let tests run `subtree delete` against a base DN read from an unverified environment variable.
- Use `assert False, error` when `error` may contain bind secrets/full queries.
- Run unbounded scanners against forests or real user accounts.

## 47. Context-specific LDAP injection testing matrix

**Assumptions for reading this table:** the `uid` endpoint is **exact-match**; user input is a string; test directory contains `alice`, `alice2`, `bob`; base/scope are server-owned; filters are constructed safely via escaping or binding. If business rules disallow a character, **rejecting before search** is valid. If business rules permit the character, it must be handled as **literal data**, not syntax.

| ID | Input or condition | Outcome to verify |
|---|---|---|
| LT-01 | `uid=alice` | Matches only Alice |
| LT-02 | `uid=bob` | Matches only Bob |
| LT-03 | `uid=not-found` | 0 entries, no spurious parse error |
| LT-04 | `uid=alice2` | Not confused with Alice |
| LT-05 | `uid=*` | Does not become a presence search |
| LT-06 | `uid=alice*` | Does not become a prefix search |
| LT-07 | `uid=a*b` | Literal asterisk or rejected |
| LT-08 | `uid=(` | Opens no filter branch |
| LT-09 | `uid=)` | Does not arbitrarily close filter |
| LT-10 | UID containing backslash (U+005C) | Backslash is filter-escaped |
| LT-11 | `uid=alice)(uid=*)` | Does not alter logical structure |
| LT-12 | `uid=alice*)(uid=*)` | Does not broaden results |
| LT-13 | `uid=(!(uid=alice))` | Does not become NOT filter |
| LT-14 | `uid=(&(uid=alice))` | Does not become AND filter |
| LT-15 | `uid=(|(uid=alice)(uid=bob))` | Does not become OR filter |
| LT-16 | `uid=alice\2a` literal user input | Not double-decoded/mis-escaped |
| LT-17 | `uid=` empty | Rejected per business contract |
| LT-18 | UID missing | Rejected/explicit default per schema |
| LT-19 | UID `null` | Type rejected |
| LT-20 | UID `true` | Boolean rejected |
| LT-21 | UID number | Numeric rejected |
| LT-22 | UID array | Non-scalar rejected |
| LT-23 | UID JSON object | Rejected; never acts as raw filter |
| LT-24 | UID length 64 | Accepted/rejected per exact contract |
| LT-25 | UID length 65 | Rejected before LDAP call |
| LT-26 | UID NUL | Rejected or escaped per explicit field policy |
| LT-27 | Valid Unicode UID | Round-trips/never alters filter syntax |
| LT-28 | UID combining characters | Not arbitrarily normalized; test matching rule |
| LT-29 | UID casing variant | Matches server matching rule |
| LT-30 | Username with single quote | Not confused with SQL escaping |
| LT-31 | Username with `&` | Not confused with filter operator context |
| LT-32 | HTTP percent-encoded string | Decoded properly at HTTP layer, then filter-escaped |
| LT-33 | Client sends double-encoded string | No double decoding changing semantics |
| LT-34 | Value with `,` used in DN | DN builder creates no extra RDN |
| LT-35 | DN value with `+` | Creates no unintended multi-valued RDN |
| LT-36 | DN value with leading/trailing space | Proper RFC 4514 escaping/round-trip |
| LT-37 | DN value with leading `#` | Not interpreted as hexstring |
| LT-38 | DN value with `=` | Adds no DN attribute |
| LT-39 | Client sends raw filter expression | Endpoint rejects |
| LT-40 | Raw LDAP attribute name `userPassword` | Rejected outside allowlist |
| LT-41 | Raw matching rule OID from client | Never enters filter syntax outside policy |
| LT-42 | Valid prefix search `ali` | Code appends wildcard per policy |
| LT-43 | Prefix containing literal `*` | Only code-added asterisk acts as wildcard |
| LT-44 | Out-of-enum search status | Rejected before LDAP |
| LT-45 | Client tries changing search objectClass | App maintains fixed filter structure |
| LT-46 | Client sends out-of-tenant base DN | Rejected/ignored, search never widens |
| LT-47 | Tenant A searches tenant B user | Returns no unauthorized entry |
| LT-48 | Unknown tenant mapping | Fails closed, never falls back to root |
| LT-49 | ONELEVEL scope with nested child | Nested entry not returned |
| LT-50 | SUBTREE scope for sensitive endpoint | Enforces business/resource authorization |
| LT-51 | Client asks for attributes `*` | Public endpoint never returns all |
| LT-52 | Sensitive field added to directory schema | API response does not leak new field |
| LT-53 | 0 search entries on login | Denied |
| LT-54 | 1 match with wrong password | Denied |
| LT-55 | 1 match right password + policy pass | Logs in per authn flow |
| LT-56 | Multiple matches on login | Denied, never picks first entry |
| LT-57 | Empty password bind | API rejects before binding |
| LT-58 | Disabled/locked user | Denied |
| LT-59 | User not in admin group | Receives no admin role |
| LT-60 | Group from another tenant | Cannot grant roles out of scope |
| LT-61 | Anonymous bind | Cannot read private attributes |
| LT-62 | Limited service account read | Only allowed attributes/OUs |
| LT-63 | Limited service account write | Denied |
| LT-64 | Permission denied from LDAP | Never retries as admin account |
| LT-65 | Search result `sizeLimitExceeded` | Partial entries never used for login |
| LT-66 | Search `timeLimitExceeded` | Fails closed |
| LT-67 | Network timeout | Controlled error, no session granted |
| LT-68 | Referral to unapproved host | Never follows/forwards credentials |
| LT-69 | Referral loop | Bounded hops/time |
| LT-70 | Untrusted TLS cert | Fails |
| LT-71 | TLS hostname mismatch | Fails |
| LT-72 | Plaintext simple bind prohibited | Config/test fails |
| LT-73 | Test directory shut down mid-search | Never returns partial success |
| LT-74 | Invalid DN syntax | Controlled error, no path fallback |
| LT-75 | LDAP error contains internal DN | Public API does not reflect |
| LT-76 | LDAP error contains secret | Logs/metrics contain no secrets |
| LT-77 | 1 request triggers multiple retries | Bounded budgets and backoff |
| LT-78 | N concurrent broad searches | Rate/concurrency quotas enforce |
| LT-79 | Search time rises on long input | Bounded latency/length/size |
| LT-80 | Fuzz corpus with filter-special chars | Grammar unchanged, no crashes |
| LT-81 | Mutation removes asterisk escaping | Tests fail |
| LT-82 | Mutation removes base DN mapping | Cross-tenant tests fail |
| LT-83 | Mock directory passes, real provider differs | Integration catches discrepancy |
| LT-84 | LDAP library version upgrade | Compatibility suite re-runs |
| LT-85 | Security log writes raw filter | Privacy test fails |
| LT-86 | Metrics attach UID as label | Cardinality/privacy review fails |
| LT-87 | CI integration target outside allowlist | Skips/fails before network call |
| LT-88 | Test secret accidentally printed on failure | Artifact redaction test fails |
| LT-89 | Overly detailed login response differences | Enumeration policy test catches |
| LT-90 | Filtered query safe, yet UI puts `cn` in `innerHTML` | Output encoding/DOM security test fails |

### How to use the matrix

- Every row needs a **test case ID**, owner, and explicit scope.
- For provider-dependent rows (DN matching, ACLs, referrals, groups), record **server/version/schema**.
- For escaping rows, compare **filter source and returned identities**.
- For authorization rows, verify **side effects and returned data**, not just HTTP status.
- For performance rows, use small bounded fixtures and avoid harmful load.
- For error/telemetry rows, confirm **no secrets/PII/raw filters** appear in client responses or monitoring.

## 48. Analyzing an LDAP test failure

Suppose test `LT-06` with `uid=alice*` unexpectedly returns both `alice` and `alice2`.

Do not immediately declare the directory compromised. Analyze systematically:

1. **Check the request:** did the API receive literal `alice*`, or did the client normalize/encode it?
2. **Check validation:** does the field enforce an exact-search contract, or is there a trim/normalize step?
3. **Check the filter builder:** did the spy observe `(uid=alice\2a)` or `(uid=alice*)`?
4. **Check base/scope:** is it querying the intended OU with fixed search controls?
5. **Check LDAP results:** which DNs did the server return, and was the result code success or partial?
6. **Check API mapping:** did the client pull from a cache, local search, or fallback prefix search outside LDAP?
7. **Check authz:** did the response return cross-tenant entries?
8. **Check severity:** test fixtures contain no real data; this finding is a bug/vulnerability candidate in the code path, not a production exploit.

If the spy logged `(uid=alice*)`, the root cause is likely **a filter builder forgetting to escape asterisks**; add a negative unit test, fix the builder, and run mutation and real-directory regressions. If the spy logged `(uid=alice\2a)` yet results still broadened, check **mock/parser/server semantics or cache/UI mixing** before fixing the wrong place.

## 49. Case study: multi-tenant SaaS identity system

A SaaS admin platform has three LDAP-backed features:

- **Employee login:** accepts username/password, uses service lookup to locate the DN, then verifies password and roles.
- **Directory lookup:** searches employees to show names/emails; certain users may search within their own tenant.
- **Group administration:** admins inspect memberships to grant access to documents and reports.

The directory partitions two tenants under separate OUs:

~~~text
dc=example,dc=test
└── ou=people
    ├── ou=tenant-a
    │   ├── uid=alice
    │   ├── uid=alice2
    │   └── uid=disabled-user
    └── ou=tenant-b
        ├── uid=bob
        └── uid=alice
~~~

Two entries sharing `uid=alice` across tenants **must never merge into one identity**. Role groups/ACLs are supplemental metadata evaluated strictly within tenant scope.

### Legacy design

~~~python
def unsafe_directory_search(conn, request):
    # WRONG: user controls syntax and base DN.
    filter_text = (
        "(&(objectClass=inetOrgPerson)"
        "(uid=" + request["uid"] + "))"
    )
    return conn.search(
        search_base=request["baseDn"],
        search_filter=filter_text,
        search_scope=SUBTREE,
        attributes=["*"],
    )
~~~

At least four flaws exist:

1. Raw `uid` enters filter grammar without separating assertion data.
2. Raw `baseDn` lets the caller pick the search region.
3. `attributes=["*"]` returns excessive data beyond UI needs.
4. No size/time limits or authorization checks on returned data.

If login uses the first result to grant a session, risk worsens further. Fixing only `filter_text` while leaving arbitrary `baseDn` open is **insufficient**.

### Proposed API contract

Client sends:

~~~json
{
  "uid": "alice"
}
~~~

**Never** accept `tenantId`, `baseDn`, `searchScope`, `filter`, or `attributeNames` from the client on an endpoint meant solely for exact username lookup. Derive tenant from authenticated context and check operation permissions.

### Directory lookup function with clear boundaries

~~~python
from ldap3 import LEVEL

TENANT_PEOPLE_BASES = {
    "tenant-a": "ou=tenant-a,ou=people,dc=example,dc=test",
    "tenant-b": "ou=tenant-b,ou=people,dc=example,dc=test",
}


def lookup_tenant_user(conn, principal, uid):
    if not principal.can_read_directory:
        raise PermissionError("Directory access denied")

    base = TENANT_PEOPLE_BASES.get(principal.tenant_id)
    if base is None:
        raise PermissionError("Unknown tenant directory scope")

    filter_text = build_exact_user_filter(uid)
    ok = conn.search(
        search_base=base,
        search_filter=filter_text,
        search_scope=LEVEL,
        attributes=["uid", "cn", "mail"],
        size_limit=2,
        time_limit=3,
    )

    if not ok or conn.result.get("result") != 0:
        raise RuntimeError("Directory search failed")

    if len(conn.entries) > 1:
        raise RuntimeError("Duplicate identity detected")

    if not conn.entries:
        return None

    # Return only approved fields, not raw entry.
    entry = conn.entries[0]
    return {
        "uid": str(entry.uid.value),
        "displayName": str(entry.cn.value),
        "email": str(entry.mail.value)
        if "mail" in entry.entry_attributes else None,
    }
~~~

**This is an illustrative sample** with explicit assumptions:

- `principal.can_read_directory` and `principal.tenant_id` are **backend-authenticated attributes**, never parsed from JSON bodies.
- The fixture LDAP server stores users as direct children under tenant OUs, so `LEVEL` applies. If real users live in nested OUs, adjust and re-test the scope policy.
- `conn.result["result"]` and `conn.entries` reflect `ldap3` semantics; verify result codes/exceptions for your library version, never treating partial searches as success.
- If `mail` or `cn` is optional, handle **missing attributes** per real schema rather than assuming all entries look alike.
- Output provides profile data only and **never grants login**. Login still requires password verification and account/group policy checks.

### Scenario matrix

| Caller / Input | Correct outcome |
|---|---|
| Tenant A reader searches `alice` | Only `alice` entry in tenant A |
| Tenant A reader searches `bob` | Not found; cannot read tenant B |
| Tenant B reader searches `alice` | Only `alice` entry in tenant B |
| Tenant A reader sends `baseDn=...tenant-b` | Out-of-contract field rejected/ignored; base unchanged |
| Tenant A reader sends `uid=alice*` | Does not return both `alice` and `alice2` via wildcard |
| Tenant A reader sends `uid=alice)(uid=*)` | Opens no filter branch, expands no results |
| Caller lacks directory permission | Denied before LDAP search |
| Directory returns 2 matches | Fails closed; never picks first entry |
| Directory times out | Returns no partial data; controlled error |
| Read-only service account | Cannot modify roles or read secret attributes |

### Test flow from request to LDAP server

~~~mermaid
flowchart TD
    A["HTTP test request"] --> B["Authenticate caller"]
    B --> C["Authorize directory read"]
    C --> D["Validate UID type + length"]
    D --> E["Resolve tenant base server-side"]
    E --> F["Build filter with escaped UID"]
    F --> G["LDAP search LEVEL + attrs + limits"]
    G --> H{"LDAP result code / count"}
    H -->|Success and 0| I["Not found"]
    H -->|Success and 1| J["Approved fields only"]
    H -->|Error or multiple| K["Fail closed + structured event"]
~~~

### Integration test scenarios

1. Send HTTP test request with a normal UID and record **traces** free of raw credentials.
2. Spy verifies base/scope/filter/attributes/limits.
3. Fixture LDAP returns expected entry; API serializes `uid/displayName/email` properly.
4. Send UID with filter-special chars; assert **no expanded results**.
5. Send extra fields `baseDn`, `filter`, `scope`; assert they never reach the LDAP query.
6. Query the same UID from a different tenant; assert **isolation**.
7. Call as an unauthorized principal; assert LDAP search **never runs**.
8. Mock `sizeLimitExceeded` and `timeLimitExceeded`; assert fail closed.
9. Mock referral to an out-of-allowlist host; assert bind secrets are not sent.
10. Verify response leaks no directory topology, service account DN, raw filter, or password.
11. Verify metrics/logs carry reason categories and request IDs without full user inputs.
12. Run against a real test LDAP provider after mock tests pass, as ACL/matching behavior may differ.
13. If login exists, separately test passwords, disabled users, duplicate identities, and role/group membership.
14. If admin export exists, separately test pagination/size budgets and attribute-level permissions.
15. After intentionally mutating out escaping on a test-only branch, at least one regression test must fail.

### Evaluation criteria

The exercise **meets requirements** when evidence shows user input acts solely as an **LDAP assertion value**, base DN/scope/filter attributes are backend-controlled, bind accounts hold minimal privileges, search results never broaden, identities and tenants never mix, and login/authorization never rely solely on a search match. An endpoint returning 400 for special strings after calling LDAP with a raw filter first **fails**.

## 50. Code review and test plan checklist for LDAP injection

### A. Data model and filter boundary

1. Are all endpoints performing LDAP searches/binds/group lookups inventoried?
2. Are inputs classified as **filter assertion values**, DNs/RDNs, attribute names, base DNs, or search scopes?
3. Are search filter structures **code-owned**, never accepting raw filter strings from callers?
4. Do values use a **filter argument API** or RFC 4515 escaping?
5. Is LDAP filter escaping kept distinct from RFC 4514 DN escaping?
6. Are HTML escaping, URL encoding, and SQL escaping avoided for LDAP assertion values?
7. Are `*`, `(`, `)`, backslash (U+005C), and NUL checked per field contract?
8. Can a value containing `*` unintentionally turn into a wildcard?
9. For prefix/substring searches when needed, is the **wildcard added by code** rather than user-supplied?
10. Do attribute names enforce exact allowlists rather than user control?
11. Are matching-rule OIDs, operators, and filter nesting allowlisted/bounded?
12. If clients submit advanced searches, is there a typed DSL/AST with depth/size limits?
13. Is the filter builder used across every call site, with no legacy raw-concatenation helper left?

### B. Input and normalization

14. Are type, empty/missing, length, and domain-specific username rules enforced?
15. When input arrives via HTTP URL, does percent-decoding happen exactly once at an owned boundary?
16. Are values re-validated after transformations that alter semantics?
17. Are passwords protected from out-of-policy normalization/trimming?
18. Are Unicode/UTF-8 and matching rules handled per actual provider?
19. Are there tests for canonicalization, casing variants, and combining marks per requirements?
20. Are identifiers colliding under matching rules handled fail closed?
21. Are request body/URL lengths and final filter source lengths bounded?

### C. Search base, scope, and result handling

22. Is the base DN selected from an **authenticated tenant mapping** or server-owned config?
23. Are user-supplied base DNs, scopes, or raw LDAP URLs rejected?
24. Does the search scope (`BASE/ONELEVEL/SUBTREE`) match business intent and have dedicated tests?
25. Are search size/time limits configured on both client and server?
26. Are pagination, concurrency, rates, and retries bounded?
27. Is the attribute list allowlisted per endpoint/role instead of defaulting to `*`?
28. Are LDAP result codes checked rather than only `entries` or a `search` boolean?
29. Are **0 entries, 1 entry, and >1 entries** handled distinctly?
30. Are partial results/time limits/access denied handled as errors rather than login success?
31. Is picking the first entry on multiple matches avoided?
32. Do API outputs avoid exposing directory schemas/topology/secret attributes?

### D. Authentication and authorization

33. Does login genuinely verify passwords via bind or an approved auth mechanism?
34. Are empty passwords rejected before binding?
35. Are disabled, locked, expired accounts, and MFA policies tested?
36. Is a search match prevented from being mistaken for an authenticated session?
37. Does the bind account have least privilege backed by real ACL tests?
38. Does the service account lack unnecessary write/admin rights?
39. Is directory role/group mapping enforced at the server layer?
40. Do group queries use filter-safe identities/escaped DNs in the proper context?
41. Do cross-tenant user/group/resource tests prove no scope leakage?
42. Does a directory outage fail closed rather than falling back to public/admin access?
43. Is username enumeration mitigated across error content/timing/rate limits?

### E. LDAP transport, referrals, and environment

44. Do simple binds run only over TLS verified per policy?
45. Are certificate chain/hostname/expiry negative tests executed against a test directory?
46. Is referral following disabled or restricted to trusted hosts/hops/credentials?
47. Are service credentials prevented from forwarding to unauthorized hosts via referrals?
48. Are connect/read/search timeouts bounded and fail closed?
49. Do integration tests connect only to an **explicitly allowlisted test host**?
50. Are CI runner egress, fixtures, cleanup, and secret rotation enforced?
51. Are production LDAP data and credentials absent from source and test artifacts?

### F. Quality and test operations

52. Do unit tests cover `*`, `(`, `)`, backslash, NUL, and length boundaries?
53. Do spy tests capture exact filter/base/scope/attribute/limit parameters?
54. Do mock tests verify exact vs. wildcard returned identities?
55. Does real LDAP integration test server schema/matching/ACLs/result codes?
56. Do JNDI tests verify the exact `search(base, filter, args, controls)` overload?
57. Do Python tests use `escape_filter_chars` in the right context?
58. Do DN tests use RDN builders/escaping and DN parsers?
59. Do property-based tests assert filter-structure invariants?
60. Do mutations removing escaping or base mapping cause tests to fail?
61. Does HTTP E2E confirm **zero LDAP calls when validation/authz fails**?
62. Do tests verify errors/notifications leak no raw credentials/filters/PII?
63. Do logs/metrics enforce bounded labels with no UIDs/raw paths/filters?
64. Are traffic/load budgets enforced, with zero fuzzing against production?
65. Does CI layer unit/mock/integration tests with deterministic fixtures?
66. Does the compatibility regression suite re-run when directory/library versions change?
67. Do test reports record provider/server versions, schemas, matching rules, and feature flags?
68. When tests fail, are **parser syntax, data results, authz, and UI/cache** investigated before declaring an exploit?
69. Is an owner assigned to fix root causes and add regression tests?
70. Is **LDAP security** paired with UI output encoding for LDAP data rather than assuming filter escaping protects HTML?

**Use checklists to pinpoint verification points, not for rubber-stamping.** Every "yes" should link to a code path, test ID, environment, expected result, and observed outcome.

## 51. Self-check questions

1. How does an LDAP search filter differ from a DN/RDN and an LDAP URL?
2. Why can concatenating a username into a filter string alter its grammar?
3. Which characters must be escaped in assertion values under RFC 4515?
4. What semantics can `*` carry inside a filter?
5. What does `\2a` mean inside a filter source?
6. Why should HTML escaping never be used to prevent LDAP injection?
7. When is RFC 4514 DN escaping required?
8. How can `,`, `+`, and leading `#` affect an RDN?
9. Why does filter escaping not replace a DN builder?
10. How do exact searches and prefix searches differ in wildcard policy?
11. How do you prevent user-supplied asterisks from acting as wildcards?
12. Why do attribute names require an allowlist instead of a filter-value encoder?
13. If the UI needs advanced search, should it send raw LDAP filters or a typed DSL?
14. Why is testing `uid=alice` alone insufficient to prove safety?
15. How do unit escaping tests differ from mock directory tests?
16. Which parameters does an LDAP spy client help verify?
17. What does `ldap3.MOCK_SYNC` simulate well, and what does it omit?
18. Why is JNDI `search(..., filter, args, controls)` preferred over `String.format` with input?
19. When using JNDI filter arguments, should you pre-escape `uid` a second time?
20. Why are integration tests needed against a real LDAP provider?
21. What should a test for `alice*` expect in an exact-match API?
22. What must a test with parentheses in a username assert beyond HTTP status?
23. Why is a parser error not proof of successful injection?
24. How can search base DN and scope leak data even when filters are properly escaped?
25. Where should a tenant-specific base DN be derived from?
26. How do `BASE`, `ONELEVEL`, and `SUBTREE` differ?
27. How should login handle 0, 1, and 2 returned LDAP entries?
28. Why does a search match not prove the user knows the password?
29. What risks arise from empty-password binds, and how should they be prevented?
30. Why should passwords not be trimmed or normalized arbitrarily?
31. Which ACLs should a search-only service account hold?
32. Should a disabled LDAP user be allowed to log in if the filter matched?
33. Why must role/group authorization be a separate step after user lookup?
34. How can nested group semantics differ across LDAP providers?
35. Why is `attributes=["*"]` inappropriate for every endpoint?
36. Which time and result-count limits should searches enforce?
37. Can `sizeLimitExceeded` return partial entries, and how must login handle it?
38. Why must timeouts never automatically fall back to an admin bind?
39. What host-trust and credential-exposure risks can LDAP referrals introduce?
40. Which negative TLS tests should exist?
41. Why should Unicode normalization and LDAP matching rules be tested separately?
42. How can HTTP double-decoding affect LDAP inputs?
43. Which filter builder invariants do property-based tests verify?
44. What does mutation testing prove that happy-path tests miss?
45. Is a syntax-looking payload in technical documentation automatically an attack?
46. Why should you never fuzz a production LDAP directory?
47. How should CI separate unit, mock, and integration tests?
48. Why do integration environments need a test-host allowlist before network calls?
49. Which fields must never appear in logs when LDAP binds/searches fail?
50. How can an API leak directory topology through error messages?
51. Under what circumstances can a safe LDAP query still lead to XSS in the UI?
52. Should a validly formatted UID belonging to another tenant be returned by the API?
53. Why does a correct search result not prove the caller can view sensitive attributes?
54. If mock tests pass while provider tests fail, what should you investigate?
55. What evidence separates a **filter injection vulnerability** from **confirmed exploitation**?
56. When `uid=alice*` returns two users, should you inspect the filter builder or the server first?
57. Why must server-side authorization be tested alongside client-side UI restrictions?
58. Which regression tests should accompany a fix beyond an escaping unit test?
59. If an application supports user-authored LDAP filters as a core feature, what limits are required?
60. What must a passing LDAP suite prove regarding **data, syntax, permissions, and cost**?

## Conclusion

**LDAP testing** in injection prevention goes beyond submitting a few strings with parentheses or asterisks and checking for errors. It must prove the **boundary between data and syntax**: usernames/emails are **assertion values**, filter structures and attribute names are application-owned, and each context uses **the right API**—RFC 4515 filter-value escaping or filter argument substitution, RFC 4514 DN/RDN builders when constructing names, and URL builders when constructing URLs. Verify **literal wildcard semantics, fixed base DNs, search scopes, selected attributes, and result codes**, never mistaking a search match alone for authentication or authorization.

A thorough testing strategy combines **unit tests for special characters/lengths/types, spy tests for query parameters, mock directory tests for result handling, isolated LDAP sandbox integration tests for schemas/ACLs/matching/referrals/TLS, and HTTP E2E tests for authentication/authorization**. Negative cases must cover `*`, `(`, `)`, backslashes, NUL, Unicode, DN separators, duplicate matches, timeouts, partial results, empty passwords, disabled accounts, and cross-tenant access. Property-based and mutation tests verify whether the suite genuinely catches regressions like dropped escaping or broadened bases.

Ultimately, LDAP defense also requires **least-privilege bind accounts, verified TLS, size/time/rate limits, policy-governed referral handling, neutral error messages, and logs free of credentials or raw filters**. Directory data still needs context-appropriate output encoding when rendered on the web. Only when **query structure is immune to input control, returned data stays strictly within authorized scope, no unintended login/escalation is possible, and query costs are bounded** do LDAP tests deliver reliable assurance.
