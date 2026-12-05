# Combining Conditions with AND, OR, and NOT

In an LDAP directory, an application rarely searches for entries using a single condition. For example, a directory screen may need to find **users with `objectClass=inetOrgPerson` who belong to either Engineering or Support and are not on an archived list**. To query accurately, you must combine conditions using **AND**, **OR**, and **NOT** in LDAP search filter syntax, rather than concatenating SQL-like strings or raw user input.

Within the **SPRING_DATA_LDAP** module, LDAP data is organized as a DN tree, entries adhere to schemas/`objectClass`, and Java accesses them via `LdapRepository` or `LdapTemplate`. This lesson in the **Filters** chapter dives into **condition combination logic**, nested grouping order, building filters with Spring LDAP, injection risks, and testing against a directory. A filter only determines *which entries match the query*; base DN, search scope, LDAP permissions, and result limits still must be configured separately.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Read LDAP filter operators accurately: `&` (AND), `|` (OR), and `!` (NOT).
2. Write multi-condition filters and pinpoint condition grouping using parentheses.
3. Express "A and (B or C), but not D" in a single LDAP filter.
4. Distinguish **NOT a match** from **attribute exists with a different value**.
5. Use `LdapQueryBuilder` or Spring LDAP's `AndFilter`, `OrFilter`, `NotFilter`, and `EqualsFilter` classes to avoid manual filter concatenation from untrusted input.
6. Verify results with `ldapsearch`, accounting for schema, base DN, scope, ACLs, and scenarios where filters return empty results.

## 2. LDAP Filter Syntax: Operators Precede Conditions

LDAPv3 uses the filter representation specified in RFC 4515. Basic building blocks:

~~~text
(uid=lan)             An equality match condition.
(objectClass=person)   A condition on objectClass.
(mail=*)              The mail attribute is present.
(&(A)(B))             AND: both A and B.
(|(A)(B))             OR: at least one of A or B.
(!(A))                NOT: negation of A.
~~~

`A` and `B` above are merely illustrative placeholders for **complete sub-filter expressions**, not actual LDAP attribute strings. A valid filter always wraps each sub-expression in parentheses; the logical operator sits **immediately after the opening parenthesis**.

| Operator | General Form | Meaning |
| --- | --- | --- |
| **AND** | `(&(uid=lan)(objectClass=inetOrgPerson))` | Entry must satisfy both `uid=lan` and `objectClass=inetOrgPerson`. |
| **OR** | `(\|(uid=lan)(uid=minh))` | Entry satisfies at least one of the two `uid` values. |
| **NOT** | `(!(uid=lan))` | Entry does not satisfy the `uid=lan` match under LDAP filter semantics. |

In the table, the `|` character in the OR expression may be escaped for Markdown table rendering; **the actual filter sent to LDAP does not contain the Markdown escape backslash**:

~~~ldap
(|(uid=lan)(uid=minh))
~~~

### Example Directory Tree

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan           objectClass=inetOrgPerson, ou=Engineering
│   ├── uid=minh          objectClass=inetOrgPerson, ou=Support
│   ├── uid=an            objectClass=inetOrgPerson, ou=Finance
│   └── uid=robot         objectClass=inetOrgPerson, ou=Engineering
├── ou=groups
│   └── cn=developers
└── ou=services
    └── cn=sync-reader
~~~

The diagram depicts illustrative entries only. The `ou` attribute on a user entry is **schema- and organization-dependent**, not inferred from branch names. To test the filters in this lesson, assume `uid=lan`, `uid=minh`, `uid=an`, and `uid=robot` actually possess the described attributes, are readable by the service account, and are searched under `ou=people`.

## 3. AND: Every Condition Must Hold

Requirement: find only entries with object class `inetOrgPerson` and `uid=lan`.

~~~ldap
(&(objectClass=inetOrgPerson)(uid=lan))
~~~

Reading: "select entries that are **both** `inetOrgPerson` and have `uid` matching `lan`".

An AND group can contain multiple conditions:

~~~ldap
(&(objectClass=inetOrgPerson)(ou=Engineering)(mail=*))
~~~

This filter requires:

1. The entry satisfies `objectClass=inetOrgPerson`.
2. The `ou` attribute matches `Engineering` per the server's matching rule.
3. The `mail` attribute **exists**.

If Lan belongs to Engineering but has no `mail`, Lan does not match this filter. That does not mean Lan's entry does not exist—only that the combined query criteria are not met.

To filter accurately, every condition should use an attribute defined in the schema that the server actually returns/searches under ACLs. Never assume attribute names or SQL-like string matching; some LDAP matching rules may be case-insensitive or apply specific normalization rules.

## 4. OR: At Least One Condition Holds

Requirement: find people with `uid=lan` **or** `uid=minh`.

~~~ldap
(|(uid=lan)(uid=minh))
~~~

An OR filter does not guarantee the server returns two entries in every case: it only returns entries **within the search base/scope that match the filter and are visible under ACLs**. If Minh sits outside the search base, a valid filter still will not return Minh.

An OR can combine multiple values:

~~~ldap
(|(ou=Engineering)(ou=Support)(ou=Operations))
~~~

This expresses finding entries belonging to **at least one** of those departments. If you only want user entries, combine `objectClass` using AND:

~~~ldap
(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=Support)))
~~~

Without restricting `objectClass`, other entry types might also carry an `ou` attribute and satisfy the OR, depending on schema/ACLs.

## 5. NOT: Negating **a Single Sub-Filter**

Requirement: find users who do not match `uid=robot`.

~~~ldap
(&(objectClass=inetOrgPerson)(!(uid=robot)))
~~~

`!` takes **one** sub-filter. To negate an entire group of conditions, wrap that group in AND/OR first and then negate it:

~~~ldap
(!(|(ou=Engineering)(ou=Support)))
~~~

Read as "does not satisfy **(Engineering or Support)**", rather than the ambiguous phrasing "not Engineering or Support".

### 5.1. NOT Does Not Mean "Has Attribute with a Different Value"

Consider the requirement "users who have an email, but whose email is not `lan@example.org`". State both conditions explicitly: **email exists** and **email does not match the excluded value**:

~~~ldap
(&(mail=*)(!(mail=lan@example.org)))
~~~

Do not write only:

~~~ldap
(!(mail=lan@example.org))
~~~

and assume every result has an email different from that value. LDAP filters have specific evaluation rules (including Undefined matches), and server behavior/ACLs can affect what a query observes. A negated filter **does not implicitly require attribute existence**. When business rules require "has a value different from X", add the presence filter `(mail=*)`.

Conversely, to ask for **attribute completely absent**:

~~~ldap
(!(mail=*))
~~~

This negates the presence check rather than comparing email against an empty string. Actual results still depend on schema, read/search permissions, and entry state.

### 5.2. Do Not Negate a Condition by Changing `=`

LDAP filters are not SQL: do not use `uid != robot` or `(uid!=robot)` as a "not equal" syntax. The standard representation negates an equality filter:

~~~ldap
(!(uid=robot))
~~~

If the application must perform inequality comparisons over data with missing attributes, explicitly define the policy for absent values rather than relying on intuitive operator assumptions.

## 6. Multi-Level Combinations: Using Parentheses to Build a Logic Tree

Requirement:

> Find entries of class `inetOrgPerson` in either **Engineering or Support**, but **not** having `uid=robot`.

Logical expression:

~~~text
person AND (Engineering OR Support) AND NOT robot
~~~

LDAP filter:

~~~ldap
(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=Support))(!(uid=robot)))
~~~

A tree diagram helps verify condition grouping:

~~~mermaid
flowchart TD
    A["AND (&)"] --> B["objectClass=inetOrgPerson"]
    A --> C["OR (|)"]
    A --> D["NOT (!)"]
    C --> E["ou=Engineering"]
    C --> F["ou=Support"]
    D --> G["uid=robot"]
~~~

**Entry-by-entry evaluation on the sample data:**

| Entry | `inetOrgPerson`? | Engineering/Support? | `uid != robot`? | Result |
| --- | --- | --- | --- | --- |
| Lan | Yes | Engineering | Yes | Matches. |
| Minh | Yes | Support | Yes | Matches. |
| An | Yes | Finance | Yes | Does not match. |
| Robot | Yes | Engineering | No | Does not match. |

The table illustrates logic for entries that have all attributes as in the sample data. LDAP can evaluate a match as Undefined when an attribute is missing or no matching rule applies; do not use a simple Boolean table to extrapolate every real-world edge case.

### Two Similar Filters with Different Meanings

~~~ldap
# 1. Person and (Engineering or Support)
(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=Support)))

# 2. (Person and Engineering) or Support
(|(&(objectClass=inetOrgPerson)(ou=Engineering))(ou=Support))
~~~

In filter 2, the Support branch **does not require** `objectClass=inetOrgPerson`. This is a common grouping mistake: placing OR too high in the tree can inadvertently broaden results. The `#` comments above are purely for explanation inside the code block and **are not part of LDAP filter syntax**; when sending a query, use only the parenthesized expression line.

### De Morgan's Laws When Reading Nested Filters

Under standard Boolean logic:

~~~text
NOT (A OR B)  is equivalent to (NOT A) AND (NOT B)
NOT (A AND B) is equivalent to (NOT A) OR  (NOT B)
~~~

LDAP notation:

~~~ldap
(!(|(ou=Engineering)(ou=Support)))
~~~

and the distributed form:

~~~ldap
(&(!(ou=Engineering))(!(ou=Support)))
~~~

These transformations are helpful for reading structure. However, when Undefined results, missing attributes, or specialized matching rules arise, rely on **actual LDAP semantics** and test on the target server. Do not overcomplicate filters with multiple layers of negation when a clearer business expression exists.

## 7. From Hand-Written Expressions to Spring LDAP

When attribute names and filter structure are known ahead of time, Spring LDAP provides APIs to build conditions with escaped values. Gradle Kotlin DSL example:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

Configuring an LDAP connection:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE_DN:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

`spring.ldap.base` is the root for relative DNs; the bind account needs ACLs to read the queried entries/attributes. Never commit real passwords to source code, and use LDAPS or StartTLS with proper certificate configuration and verification.

### 7.1. Simple AND with `LdapQueryBuilder`

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public LdapQuery byUid(String uid) {
    return LdapQueryBuilder.query()
            .base("ou=people")
            .attributes("uid", "cn", "mail")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);
}
~~~

With `spring.ldap.base=dc=example,dc=org`, the search base is `ou=people,dc=example,dc=org`. The builder creates an AND of the two conditions; the `uid` value is passed to `.is(uid)`, so you do not manually concatenate raw filter strings.

When complex nested structures are needed, you can use the filter classes in `org.springframework.ldap.filter` and pass them to `LdapQuery`.

### 7.2. Building AND, OR, and NOT with `Filter` Objects

~~~java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.NotFilter;
import org.springframework.ldap.filter.OrFilter;

public final class PersonFilterFactory {

    private PersonFilterFactory() {}

    public static AndFilter activeTeamsFilter() {
        OrFilter allowedTeams = new OrFilter();
        allowedTeams.or(new EqualsFilter("ou", "Engineering"));
        allowedTeams.or(new EqualsFilter("ou", "Support"));

        AndFilter all = new AndFilter();
        all.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        all.and(allowedTeams);
        all.and(new NotFilter(new EqualsFilter("uid", "robot")));
        return all;
    }
}
~~~

The filter is represented by these objects:

- `EqualsFilter(attribute, value)` creates an equality match with filter value encoding/escaping.
- `AndFilter.and(...)` adds a child condition with AND.
- `OrFilter.or(...)` adds a child condition with OR.
- `NotFilter(...)` negates **exactly one filter**; it can wrap an `OrFilter` or `AndFilter` to negate an entire group.

Corresponding expected logical output:

~~~ldap
(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=Support))(!(uid=robot)))
~~~

The ordering of child branches usually does not change AND/OR logical outcomes, but keep the structure readable for code review and testing. Never treat constructing a `Filter` object as an authorization check; filters only define query criteria.

### 7.3. Using Nested Filters with `LdapTemplate`

DTO example that avoids returning the full entry:

~~~java
public record PersonSummary(String uid, String displayName, String department) {}
~~~

Service:

~~~java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class PeopleFilterService {
    private final LdapTemplate ldapTemplate;

    public PeopleFilterService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findTeamMembers() {
        AndFilter filter = PersonFilterFactory.activeTeamsFilter();

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("uid", "cn", "ou")
                .countLimit(100)
                .timeLimit(2000)
                .filter(filter);

        return ldapTemplate.search(
                query,
                (AttributesMapper<PersonSummary>) attributes ->
                    new PersonSummary(
                        getString(attributes, "uid"),
                        getString(attributes, "cn"),
                        getString(attributes, "ou")));
    }

    private static String getString(
            Attributes attributes, String attributeName)
            throws NamingException {
        Attribute attribute = attributes.get(attributeName);
        return attribute == null ? null : (String) attribute.get();
    }
}
~~~

`.attributes("uid", "cn", "ou")` requests only the fields required by the DTO. `.countLimit(100)` and `.timeLimit(2000)` enforce query-level bounds; they do not guarantee a call always finishes within the desired time, nor do they imply the directory only has 100 entries. In production, choose thresholds based on SLAs and use appropriate paging when large lists are required.

The DTO's `department` field comes from the `ou` attribute under the **specific schema assumption of this example**. If an organization's directory uses a different attribute like `departmentNumber` or does not store departments on user entries, adjust the mapping accordingly.

## 8. Dynamic OR: Turning an Input List Safely into Filters, Not Raw Strings

A common scenario is a client selecting a set of usernames to look up. Build an `OrFilter` from each validated **value** instead of concatenating `(|(uid=...)(uid=...))`:

~~~java
import java.util.List;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.OrFilter;

public AndFilter buildUserListFilter(List<String> requestedUids) {
    if (requestedUids == null
            || requestedUids.isEmpty()
            || requestedUids.size() > 20) {
        throw new IllegalArgumentException(
                "The uid list must have 1 to 20 elements");
    }

    OrFilter usernames = new OrFilter();
    for (String uid : requestedUids) {
        if (uid == null || uid.isBlank() || uid.length() > 128) {
            throw new IllegalArgumentException("invalid uid");
        }
        usernames.or(new EqualsFilter("uid", uid));
    }

    AndFilter people = new AndFilter();
    people.and(new EqualsFilter("objectClass", "inetOrgPerson"));
    people.and(usernames);
    return people;
}
~~~

Here, **the attribute name `uid` is a server-chosen constant**. `requestedUids` is used strictly as *values* inside `EqualsFilter`, allowing the encoder to escape characters with special meaning in filter syntax. Never use user input as an attribute name or filter structure.

The 20-item and 128-character limits are purely illustrative thresholds. In production, also bound total request length, nested condition depth, API call rate, and permitted operations to avoid oversized queries or directory strain.

### What Does an Empty OR Mean?

If a caller passes an empty list, do not guess how a library encodes an empty `OrFilter`. Define the business behavior explicitly: **match nothing** (return an empty list) or **reject the request**. The example above rejects it; another API might return an empty list before touching LDAP. Never silently turn an empty OR into an unfiltered query that dumps the entire directory.

## 9. Special Characters and LDAP Filter Injection

Suppose a user enters a username containing special characters. If the application builds the filter manually:

~~~java
// Unsafe: input can alter the filter's syntax or meaning.
String filter = "(&(objectClass=inetOrgPerson)(uid=" + userInput + "))";
~~~

then a user can inject parentheses, asterisks, or logical operators to break syntax or alter conditions. **Checking that the user is authenticated does not prevent this bug**; all untrusted input must be handled context-appropriately.

RFC 4515 requires escaping special bytes in assertion values:

| Character in value | Filter escaped form |
| --- | --- |
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL byte | `\00` |

For example, when matching a *literal asterisk character* inside a value, the filter syntax is:

~~~ldap
(uid=lan\2atest)
~~~

This is an RFC syntax example, not a real directory username. It differs from `(uid=lan*)`, where the **unescaped** asterisk acts as a wildcard for a substring filter.

**In Spring LDAP, prefer filter builders**:

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("uid").is(userInput);
~~~

Or:

~~~java
EqualsFilter equalsUid = new EqualsFilter("uid", userInput);
~~~

Do not manually escape a value once and then feed it into an API that escapes automatically, as this causes **double escaping** and failed matches. Do not take a filter-escaped value and place it into a DN; build DNs with `LdapNameBuilder` when needed, since DN escaping rules under RFC 4514 are different.

### Safe Filters Alone Are Not Enough: Attribute, Base, and Scope

Even though `new EqualsFilter(userSuppliedAttribute, value)` escapes the *value*, a client-chosen attribute name can still allow the API to search disallowed fields. A search base of `dc=example,dc=org` and scope `SUBTREE` can also expand the query into `ou=services`, even if the filter is validly encoded.

Rules:

- **Attributes:** choose from a server-defined business allowlist, never accept arbitrary raw names.
- **Base DN:** use a fixed OU or a set of branches determined by the service according to caller privileges.
- **Search scope:** use the minimum needed, such as `ONELEVEL` when nested OUs are unnecessary; expand to `SUBTREE` only deliberately.
- **Operators:** only support OR, NOT, wildcards, or prefixes when business logic requires them; do not expose an arbitrary LDAP filter engine to general clients.

## 10. Impact of Base DN, Search Scope, Schema, and Permissions

Consider the filter:

~~~ldap
(|(uid=lan)(uid=minh))
~~~

These queries can yield different results:

| Base DN | Search scope | Condition | Observed outcome |
| --- | --- | --- | --- |
| `ou=people,dc=example,dc=org` | ONELEVEL | Both entries sit directly under People. | Can return Lan and Minh. |
| `ou=people,dc=example,dc=org` | OBJECT | Checks only the People OU entry itself. | Does not return child entries Lan/Minh. |
| `ou=people,dc=example,dc=org` | SUBTREE | Includes nested OUs. | Could also return duplicate uid entries in deeper branches, if any exist. |
| `ou=groups,dc=example,dc=org` | SUBTREE | Searches only under Groups. | Does not return Lan/Minh from People. |

Adding `(&(objectClass=inetOrgPerson)... )` clarifies the desired entry type, but does not replace choosing the **right base and scope**. If an LDAP ACL hides entries or attributes from the service account, results may be empty or unexpected. Similarly, the schema dictates whether attributes exist and which matching rules apply.

On large trees, combining many ORs with wildcards and NOT over a broad base easily produces expensive queries. Prefer narrow bases, selective filter conditions, small projections, size/time limits, and paging as supported by the server.

## 11. Testing Filters with `ldapsearch`

On a test directory where you have read permission, use the OpenLDAP client to verify filters:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=Support))(!(uid=robot)))" \
  dn uid cn ou
~~~

Explanation:

- `-H` specifies the LDAPS endpoint; verify certificates and truststore.
- `-D` specifies the bind account DN, and `-W` prompts interactively for the password.
- `-b` is the base DN, and `-s sub` searches the entire subtree.
- The filter expression is enclosed in double quotes so the shell does not interpret parentheses or special characters.
- The end of the command requests only `dn`, `uid`, `cn`, and `ou`.

Try testing piece by piece:

~~~bash
# 1. Find Lan's entry with a single condition.
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(uid=lan)" dn uid cn ou

# 2. Use OR to find Lan or Minh.
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(|(uid=lan)(uid=minh))" dn uid cn ou

# 3. Use AND, OR, and NOT in a single query.
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=Support))(!(uid=robot)))" \
  dn uid cn ou
~~~

These examples require appropriate permissions and test data. Never query a production directory beyond your authorized scope. A successful `ldapsearch` proves the bind account can read results under those conditions; it does not prove an HTTP caller in your application is authorized by **Spring Security** to view those entries.

### Empty Results Do Not Necessarily Mean Wrong AND/OR Logic

When a filter returns nothing, check in order:

1. Are the LDAP URL, TLS, and bind DN correct?
2. Do the base DN and scope cover the target entries?
3. Is an attribute like `ou` actually stored on the entry, or does it only appear in the DN?
4. Do the schema/`objectClass` and matching rules align with the data?
5. Do ACLs allow the service account to see the entries/attributes?
6. Are there too many AND conditions, or was OR grouped at the wrong parenthesis level?
7. Did the query hit a size/time limit or connection error instead of genuinely having zero matches?

Do not strip authorization conditions or change the search base to the directory root to "fix" an empty query before identifying the root cause.

## 12. Testing Filter Logic and Security

### 12.1. Test Data Matrix

Prepare entries in a test directory with these characteristics:

| UID | `objectClass` | `ou` | `mail` | Expected with filter from section 6 |
| --- | --- | --- | --- | --- |
| `lan` | `inetOrgPerson` | Engineering | Present | Returned. |
| `minh` | `inetOrgPerson` | Support | Present | Returned. |
| `an` | `inetOrgPerson` | Finance | Present | Not returned. |
| `robot` | `inetOrgPerson` | Engineering | Present | Not returned due to NOT. |
| `mai` | `inetOrgPerson` | Support | Missing | Returned if the filter does not require `mail=*`. |

Next, add `(mail=*)` into the AND and verify that Mai's entry is no longer returned (assuming the directory contains the entry and ACLs allow reading those fields). This verifies that **attribute presence is a separate condition** and should not be assumed implicitly in logic.

### 12.2. Unit Testing Filter Construction

For `PersonFilterFactory`, you can verify encoding in JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class PersonFilterFactoryTest {

    @Test
    void encodesAndOrNotTree() {
        assertEquals(
                "(&(objectClass=inetOrgPerson)"
                + "(|(ou=Engineering)(ou=Support))"
                + "(!(uid=robot)))",
                PersonFilterFactory.activeTeamsFilter().encode());
    }
}
~~~

If an implementation changes the encoding order of child conditions, string-comparison tests must be updated per the library contract; in integration tests, **logical results matter most**, not just the rendered string. The illustrative test requires JUnit 5 and classes in the same package or with appropriate imports.

### 12.3. Additional Cases to Test

| Data / Condition | Expectation |
| --- | --- |
| `(&(uid=lan)(objectClass=inetOrgPerson))` | Only entries satisfying both conditions. |
| `(\|(uid=lan)(uid=minh))` | Can return both Lan and Minh if both are within base/scope and permitted by ACLs. |
| `(!(uid=robot))` | Excludes entries matching `uid=robot`; needs an explicit policy when the attribute is missing. |
| `(&(mail=*)(!(mail=lan@example.org)))` | Only entries that have mail and do not match the excluded address per the matching rule. |
| `(!(|(ou=Engineering)(ou=Support)))` | Excludes entries matching at least one of the two inner conditions. |
| `uid` containing `*`, `(`, `)`, `\` | Values are escaped by the filter builder without becoming operators or altering the filter tree. |
| Empty OR list or over 20 usernames | Rejected or handled per policy, never sending an unbounded query. |
| User tries selecting attribute `userPassword` or base `ou=services` | API rejects before calling LDAP if outside the allowlist/permissions. |
| Many ORs with overly broad filters | Executed within time/count/rate limits; truncated results are not treated as complete. |

**Do not treat unit tests of filter strings as sufficient proof of safety:** run integration tests against a real server or test directory container with realistic schemas, ACLs, bases, and scopes, since results can be affected by matching rules and how the server handles absent attributes.

## 13. Common Mistakes

| Mistake | Example | Fix |
| --- | --- | --- |
| Using SQL syntax instead of LDAP. | `(uid=lan AND ou=Engineering)` | `(&(uid=lan)(ou=Engineering))`. |
| Missing parentheses around sub-filters. | `(&(uid=lan)ou=Engineering)` | `(&(uid=lan)(ou=Engineering))`. |
| Confusing AND with OR. | `(&(uid=lan)(uid=minh))` when wanting two distinct accounts. | `(\|(uid=lan)(uid=minh))`. |
| Placing OR too high, broadening results. | `(\|(&(objectClass=inetOrgPerson)(ou=Engineering))(ou=Support))` | `(&(objectClass=inetOrgPerson)(\|(ou=Engineering)(ou=Support)))`. |
| Assuming NOT means "attribute has another value" regardless of existence. | `(!(mail=lan@example.org))` | If mail is required, add `(mail=*)` inside AND. |
| Concatenating input into a raw filter. | `"(uid=" + uid + ")"` | `where("uid").is(uid)` or `new EqualsFilter("uid", uid)`. |
| Letting users choose arbitrary fields/filters. | `new EqualsFilter(request.field, value)` | Choose attributes/logic from an application allowlist. |
| Skipping base/scope limits. | Searching `SUBTREE` from directory root for a directory lookup feature. | Set a narrow base and required scope, with count/time limits. |
| Assuming finding an entry authenticates the caller. | `findByUid("lan")` returns an entry so caller is treated as Lan. | Handle authentication/authorization separately with Spring Security and LDAP ACLs. |

## 14. Scenario Exercises

An HR application has entries under `ou=employees,dc=company,dc=internal` with attributes `uid`, `ou`, `mail`, and `objectClass`. Requirements:

1. Find **all `inetOrgPerson` entries** in Engineering who have an email.
2. Find employees with `uid=mai` **or** `uid=binh`.
3. Find users in Engineering **or** Support who do **not** have `uid=service-bot`.
4. Find entries that have `mail` but are not equal to `test@company.internal`.
5. Filter **NOT (Engineering OR Support)** and explain the parenthesis grouping.
6. Build a filter for a list of at most 20 usernames using Spring LDAP `OrFilter` and `EqualsFilter`, without string concatenation.
7. Predict the flaw if `(|(&(objectClass=inetOrgPerson)(ou=Engineering))(ou=Support))` is used instead of `(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=Support)))`.
8. State why you still need to restrict base DN, search scope, returned attributes, and HTTP authorization even when filters are properly escaped.

**Suggested Answers:**

~~~ldap
# 1. Person in Engineering with email
(&(objectClass=inetOrgPerson)(ou=Engineering)(mail=*))

# 2. Two usernames
(|(uid=mai)(uid=binh))

# 3. Engineering/Support, excluding bot
(&(objectClass=inetOrgPerson)(|(ou=Engineering)(ou=Support))(!(uid=service-bot)))

# 4. Has email and differs from a value
(&(mail=*)(!(mail=test@company.internal)))

# 5. Negate the entire OR group
(!(|(ou=Engineering)(ou=Support)))
~~~

Lines starting with `#` are **documentation comments**, not part of the LDAP filter sent to the server. For question 6, iterate over each validated username to add `new EqualsFilter("uid", uid)` into an `OrFilter`, then AND it with `(objectClass=inetOrgPerson)`; reject empty or oversized lists. In question 7, the Support branch of the flawed filter does not enforce `objectClass=inetOrgPerson`. In question 8, escaping only protects **filter value** syntax: access policies, search scope, and data sensitivity must be enforced by the server and directory.

## 15. Key Takeaways

LDAP filters use **`&` for AND**, **`|` for OR**, and **`!` for NOT**, in prefix notation with parentheses wrapping sub-filters. Grouping is decisive: `(&(A)(|(B)(C))(!(D)))` expresses **A and (B or C) and not D**. For "has attribute and is not X", explicitly write the presence filter `(attr=*)` alongside NOT.

In Spring Data LDAP, use `LdapQueryBuilder` or Spring LDAP's `AndFilter`/`OrFilter`/`NotFilter`/`EqualsFilter` classes to construct conditions and escape values in the right context instead of concatenating input strings. Query results also depend on **base DN, scope, schema/`objectClass`, matching rules, ACLs, TLS, and query limits**. A syntactically valid filter does not replace authorization checks or user authentication.

### References

- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 4511 — LDAP: The Protocol, Search Filter](https://www.rfc-editor.org/rfc/rfc4511#section-4.5.1)
- [Spring LDAP Reference — Query Builder](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring LDAP Reference — Basic Usage](https://docs.spring.io/spring-ldap/reference/basic.html)
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/)
