# Handling Optional Filters Without Unintentionally Broadening Search Scope

In a directory lookup screen, users typically enter only a few criteria: UID, surname, email, or status. Criteria left blank are called **optional filters**. When building dynamic LDAP filters, applications commonly omit conditions corresponding to empty values. This is convenient, but if all optional conditions are omitted and the search still executes, the query may reduce to only `objectClass` or a very broad predicate and return thousands of entries.

With **Spring Data LDAP**, you must clearly define the boundaries between **mandatory conditions**, **optional conditions**, **search base**, **search scope**, and **access permissions**. This lesson shows how to construct dynamic filters using the Spring LDAP Filter API, handle `null`/whitespace strings, combine AND/OR, constrain searchable attributes, reject underspecified queries, and write tests confirming that leaving a search box blank never unintentionally expands the data accessible to callers.

Within **SPRING_DATA_LDAP**, examples use a hierarchical directory with DNs, `objectClass`, schemas, and Java/Spring services. Filters are executed via `LdapTemplate`; repositories remain well-suited for fixed query methods, whereas dynamic queries with many condition combinations are usually easier to control when isolated into a dedicated query builder.

> **Principle:** missing an optional criterion may only omit that criterion itself. It must never alter the base DN, scope, tenant boundary, ACLs, or mandatory conditions. If a user provides insufficient criteria to perform a lookup, reject the request or route to a separate, explicitly authorized and bounded browse workflow.

## 1. Why Can Optional Filters Broaden Results?

Suppose an admin page searches employees by three fields:

- UID.
- Surname.
- Email.

A user enters UID `u1001` and leaves surname and email blank. The expected query needs only the UID condition:

```ldap
(&(objectClass=inetOrgPerson)(uid=u1001))
```

If all three fields are empty and the code still builds a filter, the result might become just:

```ldap
(objectClass=inetOrgPerson)
```

This is a syntactically valid query, yet it can return every user under the search base. When the base is a large naming context and scope is `SUBTREE`, the entry count can be huge.

Another mistake is turning empty values into wildcards:

```ldap
(&(objectClass=inetOrgPerson)(mail=*))
```

The condition `mail=*` means the `mail` attribute is present. It does not mean the user asked for all employees. Turning `null`/blank into a wildcard alters business semantics.

### Consequences

- Searches consume excessive LDAP server and connection pool resources.
- Users receive far more data than needed.
- Data in unintended directory branches may be exposed.
- APIs return oversized payloads, increasing memory usage and latency.
- Searches may hit size/time limits and create the illusion of missing data.
- A UI bug submitting an empty form can turn into a directory enumeration endpoint.

Therefore, controlling optional filters is part of correctness, authorization, and performance.

## 2. Separate Four Condition Layers

A safe query distinguishes the following layers:

| Layer | Example | Who Controls It? |
|---|---|---|
| **Search base** | `ou=people` | Application configuration or validated scope resolver |
| **Search scope** | `ONELEVEL`, `SUBTREE` | Use case / service |
| **Mandatory conditions** | `objectClass=inetOrgPerson`, tenant boundary | Schema and application policy |
| **Optional conditions** | UID, surname, email, status | Validated user input |

Example complete filter:

```ldap
(&
  (objectClass=inetOrgPerson)
  (tenantId=tenant-42)
  (uid=u1001)
  (mail=*)
)
```

In this example:

- Base DN and scope determine which directory branch is searchable.
- `objectClass` restricts entry type.
- `tenantId` is a mandatory partitioning condition if the directory schema/design uses this attribute.
- UID and mail are optional business criteria driven by the screen.

Not every directory has `tenantId`; tenant boundaries may instead be modeled using separate DNs/OUs. Choose the mechanism matching your actual schema, but never drop access boundaries merely because a request omits a tenant parameter.

## 3. Logical Rules When Omitting a Condition

Dropping a condition from an expression has different effects depending on the logical operator.

### 3.1 Condition Inside an AND Group

Given:

```ldap
(&(A)(B)(C))
```

If B is omitted, the expression becomes:

```ldap
(&(A)(C))
```

The result set is generally **larger than or equal to** the original set because entries need to satisfy fewer conditions. That is why omitting every search field can suddenly broaden a search.

### 3.2 Condition Inside an OR Group

Given:

```ldap
(|(A)(B)(C))
```

If B is omitted, the expression becomes:

```ldap
(|(A)(C))
```

The result set is generally **smaller than or equal to** the original set because one matching branch is removed. If no branches remain, never create an empty OR and never substitute a wildcard.

### 3.3 NOT Must Be Handled Separately

The filter:

```ldap
(!(mail=blocked@example.org))
```

can match entries that do not have `mail` at all. If business rules require having an email that is not blocked, write:

```ldap
(&(mail=*)(!(mail=blocked@example.org)))
```

Never automatically turn an absent condition into NOT; the two have completely different meanings.

**Logical conclusion:** omitting a condition is a structural operation. Before dropping it, know whether it sits inside AND, OR, or NOT and which direction the result set shifts.

## 4. Define an Input Contract: `null`, Blank, and Wildcards

A search API should explicitly define the meaning of every input shape:

| Input | Recommended Handling |
|---|---|
| `null` | Criterion not supplied; omit if field is optional |
| `""` | Treat as not supplied or reject per contract |
| Whitespace-only string | Treat as not supplied or reject |
| Non-empty string | Trim/normalize per business rules, then validate |
| `"*"` | Do not interpret as "match all"; reject or handle in a dedicated wildcard mode |
| Overly long string | Reject before calling LDAP |
| Arbitrary attribute name | Reject; accept only fields in an allowlist |
| Client-supplied base DN/scope | Never accept directly; derive from validated policy/configuration |

### Why Not Use Empty Strings as Wildcards?

In LDAP, empty-value equality and presence filters have distinct semantics. An empty string is not a generic token meaning "ignore condition". When an application wants to skip a criterion, **do not create a filter node**.

### Intentional Input Normalization

You can use `String.strip()` to remove leading/trailing whitespace (Java 11+). However, not all fields should be normalized identically. UIDs may require lowercasing per account rules; common names may need to preserve Unicode characters. Normalize strictly according to agreed login/schema rules without mutating data arbitrarily.

## 5. Keep Base DN and Scope Fixed

Never let omitting an optional input alter where the search executes.

For example, a service searches only within:

```text
ou=people,dc=example,dc=org
```

With `ContextSource` having base `dc=example,dc=org`, the query can use relative base `ou=people`:

```java
LdapQuery request = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .filter(filter);
```

Keep in mind:

- `base("ou=people")` is a search base relative to the configured context base.
- `SUBTREE` searches the base and its descendants; it does not search across all domains/forests.
- If a user resides in a different OU, this service must not automatically widen to the root naming context.
- Never switch to `SUBTREE` solely because `ONELEVEL` returned no results.
- Never accept a base DN from a request letting callers expand the search region.

In multi-tenant applications, the base DN must be resolved from the authenticated principal or a trusted tenant mapping. A client-supplied `tenantId` does not prove the caller is authorized to access that tenant.

## 6. Distinguish Mandatory and Optional Conditions in Design

Before writing code, build a table for the use case:

| Field | Mandatory? | Meaning When Missing | Source of Value |
|---|---|---|---|
| `objectClass` | Yes | Cannot be omitted | Configuration / schema |
| Search base | Yes | Do not run search | Configuration / scope resolver |
| Scope | Yes | Do not run search | Service policy |
| Tenant/OU boundary | Yes if app is partitioned | Cannot be omitted | Authenticated principal |
| UID | No | Omit UID condition | Request |
| Surname | No | Omit surname condition | Request |
| Email | No | Omit email condition | Request |
| Search mode | Yes if exact/prefix/browse exist | Do not guess | API contract / permissions |

An easy rule to check: **every query must include its mandatory conditions, and must include at least one business criterion if the use case is criteria-based search**.

If the product needs an "list employees" feature, build a dedicated browse use case with separate permissions, paging, and limits. Never let an empty search form accidentally become a browse endpoint.

## 7. Represent Search Criteria with a DTO

Never pass raw LDAP filters from a controller. The controller accepts a DTO with known business fields:

```java
public record PeopleSearchCriteria(
        String uid,
        String surname,
        String email
) {}
```

A clear DTO helps:

- Decouple the API contract from LDAP syntax.
- Make explicit which fields are optional.
- Validate the length and format of each field.
- Prevent clients from choosing arbitrary attributes or operators.
- Allow schema evolution without leaking directory internals in the API.

If a prefix mode is needed, represent it with a dedicated allowlisted field/mode. Never accept filter strings like `(&(uid=...)(...))` from clients.

## 8. Normalize and Validate Optional Criteria

A helper can turn `null`, empty strings, and whitespace into "no value":

```java
private static String optionalValue(String raw, int maxLength) {
    if (raw == null) {
        return null;
    }

    String value = raw.strip();
    if (value.isEmpty()) {
        return null;
    }

    if (value.length() > maxLength) {
        throw new IllegalArgumentException(
                "Search value is too long");
    }

    return value;
}
```

This helper only enforces shared rules. Individual fields still need specific validation:

- UIDs may allow only characters valid under account policies.
- Emails should undergo business-level format validation.
- Surnames/given names may contain Unicode and internal spaces.
- Prefix searches need wildcard restrictions.
- Never include sensitive values in exception messages.

Never silently convert an invalid value into `null`. For instance, an overly long email must be rejected; turning it into `null` causes the application to run a search with fewer conditions and broader results.

## 9. Reject When All Search Criteria Are Absent

This is the most critical guard:

```java
String uid = optionalValue(criteria.uid(), 64);
String surname = optionalValue(criteria.surname(), 128);
String email = optionalValue(criteria.email(), 254);

boolean hasSearchCriterion =
        uid != null || surname != null || email != null;

if (!hasSearchCriterion) {
    throw new IllegalArgumentException(
            "At least one search criterion is required");
}
```

The guard must execute **before calling LDAP**. Never wait for the query to return too many entries and then truncate the list in Java; by then, the server has already borne the cost of the broad search.

Another option is returning an API validation error, such as HTTP 400. If business logic permits browsing, require an explicit browse mode and enforce separate permissions. Never automatically treat an empty form as browse.

## 10. Build an AND Group from Present Criteria

For a screen meaning "all entered criteria must match", use AND:

```java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.Filter;
import org.springframework.ldap.filter.PresentFilter;

public final class PeopleFilterFactory {

    public Filter buildAndFilter(
            String uid,
            String surname,
            String email) {

        AndFilter root = new AndFilter();

        // Mandatory condition controlled by the application.
        root.and(new EqualsFilter(
                "objectClass", "inetOrgPerson"));

        // Optional conditions.
        if (uid != null) {
            root.and(new EqualsFilter("uid", uid));
        }

        if (surname != null) {
            root.and(new EqualsFilter("sn", surname));
        }

        if (email != null) {
            root.and(new EqualsFilter("mail", email));
        }

        return root;
    }
}
```

If only UID is provided, the filter contains `objectClass` and UID. If UID and surname are provided, both conditions are added. Each condition is built with a `Filter` class, so values are encoded for the LDAP filter context.

However, this factory method **does not replace the guard in section 9**. If all three arguments are `null`, `root` contains only `objectClass`, which can be overly broad. Verify at least one business criterion exists before calling the factory or executing the query.

## 11. Complete Service with Guards and Search Limits

The following example combines normalization, guards, fixed base/scope, mandatory filter, and result limits:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectoryPeopleSearchService {

    public record SearchCriteria(
            String uid, String surname, String email) {}

    public record PersonSummary(
            String uid, String commonName, String email) {}

    private final LdapTemplate ldapTemplate;

    public DirectoryPeopleSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> search(SearchCriteria criteria) {
        if (criteria == null) {
            throw new IllegalArgumentException(
                    "Search criteria are required");
        }

        String uid = optionalValue(criteria.uid(), 64);
        String surname = optionalValue(criteria.surname(), 128);
        String email = optionalValue(criteria.email(), 254);

        if (uid == null && surname == null && email == null) {
            throw new IllegalArgumentException(
                    "At least one search criterion is required");
        }

        AndFilter filter = new AndFilter();
        filter.and(new EqualsFilter(
                "objectClass", "inetOrgPerson"));

        if (uid != null) {
            filter.and(new EqualsFilter("uid", uid));
        }
        if (surname != null) {
            filter.and(new EqualsFilter("sn", surname));
        }
        if (email != null) {
            filter.and(new EqualsFilter("mail", email));
        }

        LdapQuery request = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .countLimit(100)
                .timeLimit(3000)
                .attributes("uid", "cn", "mail")
                .filter(filter);

        return ldapTemplate.search(request, (AttributesMapper<PersonSummary>)
                attrs -> new PersonSummary(
                        read(attrs, "uid"),
                        read(attrs, "cn"),
                        read(attrs, "mail")));
    }

    private static String optionalValue(String raw, int maxLength) {
        if (raw == null) {
            return null;
        }
        String value = raw.strip();
        if (value.isEmpty()) {
            return null;
        }
        if (value.length() > maxLength) {
            throw new IllegalArgumentException(
                    "Search value is too long");
        }
        return value;
    }

    private static String read(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null || attribute.size() == 0
                ? null
                : String.valueOf(attribute.get());
    }
}
```

This example illustrates the `inetOrgPerson` schema, base `ou=people`, and a preconfigured context base. In real applications, adjust attribute names, base, and scope to match your target directory, and add email/UID validation per your contract. Never expose `SearchCriteria` as a way to select raw attributes.

**Key point:** the guard runs before constructing the filter and before calling `ldapTemplate.search`. `countLimit(100)` and `timeLimit(3000)` are supplementary safeguards, not a fix for an overly broad query.

## 12. When to Use OR for Optional Criteria?

Another screen might mean "find by any entered identifier": UID **or** email. That requires OR:

```ldap
(&
  (objectClass=inetOrgPerson)
  (|(uid=u1001)(mail=an@example.org))
)
```

Add only the branches whose values are present:

```java
import org.springframework.ldap.filter.OrFilter;

OrFilter alternatives = new OrFilter();
int branchCount = 0;

if (uid != null) {
    alternatives.or(new EqualsFilter("uid", uid));
    branchCount++;
}
if (email != null) {
    alternatives.or(new EqualsFilter("mail", email));
    branchCount++;
}

if (branchCount == 0) {
    throw new IllegalArgumentException(
            "At least one identifier is required");
}
```

If only one branch is present, you can use that filter directly without wrapping it in a single-branch OR. If zero branches are present, reject the request rather than creating an empty OR or wildcard filter.

**AND and OR are business decisions, not technical optimizations.** Never switch from AND to OR just because a user supplied fewer criteria, as doing so changes search semantics and can broaden results.

## 13. Combining Mandatory Conditions with an Optional OR Group

Example: find employees belonging to `inetOrgPerson`, having an email, whose UID or email matches:

```java
AndFilter root = new AndFilter();

root.and(new EqualsFilter(
        "objectClass", "inetOrgPerson"));
root.and(new PresentFilter("mail"));

OrFilter identifiers = new OrFilter();
int branches = 0;

if (uid != null) {
    identifiers.or(new EqualsFilter("uid", uid));
    branches++;
}
if (email != null) {
    identifiers.or(new EqualsFilter("mail", email));
    branches++;
}

if (branches == 0) {
    throw new IllegalArgumentException(
            "At least one identifier is required");
}

root.and(identifiers);
```

Filter logic:

```ldap
(&(objectClass=inetOrgPerson)
  (mail=*)
  (|(uid=u1001)(mail=an@example.org)))
```

If the business requirement is strictly finding UID **or** email, adding `mail=*` would cause the UID branch to exclude people without an email. That is why you must verify which conditions are truly mandatory rather than copying examples and adding presence checks mechanically.

## 14. Handling Nested Optional Filters

Suppose a screen allows:

- Must be `inetOrgPerson`.
- Surname is Nguyen or given name is An.
- If the user enters status, status must be active.
- If the user enters email, email must match exactly.

You can build:

```java
AndFilter root = new AndFilter();
root.and(new EqualsFilter(
        "objectClass", "inetOrgPerson"));

OrFilter name = new OrFilter();
name.or(new EqualsFilter("sn", surname));
name.or(new EqualsFilter("givenName", givenName));
root.and(name);

if (status != null) {
    root.and(new EqualsFilter("employeeStatus", status));
}

if (email != null) {
    root.and(new EqualsFilter("mail", email));
}
```

The name condition is the mandatory OR group of this use case, so verify at least one of `surname` or `givenName` is supplied before constructing the group. If both are empty, never leave an empty OR or drop the entire group and continue querying by `objectClass` alone.

When status and email are optional, omitting them can broaden the result set. That is acceptable only when the name criterion remains sufficiently selective and access limits stay unchanged.

## 15. Attribute Names and Operators Must Be Allowlisted

Filter values can be encoded, but attribute names and operator types are not free-form data.

Never do this:

```java
// Unsafe: client controls attribute name.
Filter filter = new EqualsFilter(
        request.attributeName(),
        request.value());
```

Instead, map API fields to fixed LDAP attributes:

```java
public enum PeopleSearchField {
    UID("uid"),
    SURNAME("sn"),
    EMAIL("mail"),
    COMMON_NAME("cn");

    private final String ldapAttribute;

    PeopleSearchField(String ldapAttribute) {
        this.ldapAttribute = ldapAttribute;
    }

    public String ldapAttribute() {
        return ldapAttribute;
    }
}
```

Similarly, if an API supports exact/prefix/contains modes, use an enum or separate endpoints to pick the operator. Never accept an arbitrary operator string and turn it into filter syntax.

Allowlists ensure the application queries only schema-valid, permitted attributes. However, an allowlist does not replace directory server ACLs.

## 16. Prefix and Wildcards Are Separate Search Modes

Exact match and prefix search have different meanings:

- `EqualsFilter("uid", "u1001")` finds an exact value match.
- `LikeFilter("cn", "An*")` finds names starting with An.
- `PresentFilter("mail")` finds entries having mail.

Never turn an empty string into `LikeFilter("cn", "*")`. When supporting prefix search:

1. Require a minimum prefix length per business rules.
2. Disallow user-supplied wildcards unless needed.
3. Append wildcards only at the end under application control.
4. Restrict base/scope and result counts.
5. Check indexes and matching rules on the server.

Example:

```java
if (prefix == null || prefix.length() < 2
        || prefix.contains("*")) {
    throw new IllegalArgumentException(
            "A valid prefix is required");
}

Filter prefixFilter = new LikeFilter("cn", prefix + "*");
```

Special filter characters in the value must still be escaped per the API. Rejecting `*` in input is an additional rule so callers cannot broaden the pattern themselves.

## 17. Distinguish "No Criteria Entered" from "Want to Browse"

These two use cases should have separate contracts:

| Use Case | Behavior |
|---|---|
| Criteria-based search | Requires at least one criterion; returns a validation error if all are missing |
| List browse | Allows no criteria under separate permissions; always paged and bounded |
| Directory export | Privileged workflow with auditing, approvals, and strict limits |
| Admin lookup by DN | DN must be validated/allowlisted and read strictly within permitted scope |

If browsing is needed, create a dedicated method such as `browsePeople(PageRequest page)` with a fixed base/scope, dedicated authorization, paging, and page size limits. Never reuse `search(criteria)` and interpret all-empty fields as browse.

A simple page size bound:

```java
private static final int MAX_PAGE_SIZE = 100;

public int validatePageSize(int requested) {
    if (requested < 1 || requested > MAX_PAGE_SIZE) {
        throw new IllegalArgumentException(
                "Invalid page size");
    }
    return requested;
}
```

This validates only page size; pair it with an appropriate LDAP paged-results control. `countLimit` is not offset pagination.

## 18. Multi-Tenant: Never Let an Optional Tenant Broaden Scope

In multi-tenant applications, tenant boundaries must come from the authenticated principal/session or a trusted authorization service:

- Tenant A searches only A's base/OU.
- Tenant B searches only B's base/OU.
- Requests must never supply an arbitrary `tenantId` to choose a tenant.
- If the principal has no valid tenant scope, reject the search.
- Optional UID/email must never change the tenant base.
- Never fall back to `dc=example,dc=org` if a tenant OU yields no results.

You can use a `DirectoryScopeResolver` that accepts the authenticated principal and returns the permitted `Name`/base DN. The query builder uses that resolved base. The resolver must verify authorization rather than merely concatenating `ou=` with a request string.

**Finding zero results within the current tenant scope is never a reason to retry at the directory root.**

## 19. Search Limits and Incomplete Results

Even guarded queries still require limits:

- `countLimit` caps entry count in the search request.
- `timeLimit` caps search duration per JNDI controls.
- `attributes(...)` requests only necessary fields.
- Paged results controls handle large sets properly when needed.
- Base/scope and filters should remain selective.
- The server may enforce stricter size/time limits or return referrals/partial results.

Never treat a returned list as complete if the operation terminates with a size-limit/time-limit error or partial result. Never catch an exception and return a partial list as a complete success without flagging status. A truncated broad query is not an accurate query.

## 20. Testing to Prove No Unintended Scope Expansion

Verify **generated filters**, **whether LDAP is called at all**, **base/scope**, and **actual directory results**.

### 20.1 Unit Tests for Guards

Minimum test cases:

| UID | Surname | Email | Expected Result |
|---|---|---|---|
| `u1001` | null | null | Queries by UID |
| null | `Nguyen` | null | Queries by surname |
| null | null | `an@example.org` | Queries by email |
| `u1001` | `Nguyen` | null | AND of UID and surname |
| null | `""` | whitespace | Rejected for missing criteria |
| null | null | null | Rejected, LDAP not called |
| Overlong UID | null | null | Validation error, LDAP not called |
| UID with filter characters | null | null | Encoded as literal equality value |

When using Mockito, the all-empty input test should verify `ldapTemplate.search(...)` is **never called**. That assertion matters even more than checking the exception type alone.

### 20.2 Unit Tests for AND/OR Logic

- AND with two criteria encodes both branches.
- Omitting an optional field removes only that branch.
- Single-branch OR does not produce an empty OR wrapper.
- Zero-branch OR is rejected.
- NOT has clear semantics when attributes are absent.
- Mandatory `objectClass` is present in every filter for the use case.

### 20.3 Integration Tests with an LDAP Test Server

Prepare entries:

| DN | UID | SN | Mail | OU |
|---|---|---|---|---|
| `uid=u1001,ou=people,...` | u1001 | Nguyen | an@example.org | people |
| `uid=u1002,ou=people,...` | u1002 | Nguyen | Not present | people |
| `uid=u1003,ou=people,...` | u1003 | Tran | tran@example.org | people |
| `uid=u1004,ou=contractors,ou=people,...` | u1004 | Le | le@example.org | contractors |
| `uid=svc1,ou=service-accounts,...` | svc1 | Service | svc@example.org | service-accounts |

Verify:

1. Search by UID returns only the exact matching entry.
2. Omitting email does not alter base/scope.
3. All-empty criteria are rejected prior to search.
4. Service account entries never appear due to base/scope and `objectClass` policies.
5. `ONELEVEL`/`SUBTREE` return distinct results matching tree structure.
6. `*`, `(`, `)`, backslashes, and Unicode do not alter filter structure.
7. Tenant A cannot search tenant B.
8. Searches exceeding size/time limits are flagged incomplete.
9. Browse endpoints enforce separate permissions and page size bounds.

### 20.4 Testing on the Target Directory Server

Mocks help test service logic. However, schemas, matching rules, ACLs, referrals, paging, and limits differ across OpenLDAP, Active Directory, and commercial directories. Run integration tests against your exact deployment product and version.

## 21. Common Mistakes

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| Omitting all empty criteria and still searching | Leaves only an overly broad mandatory filter | Guard requiring at least one search criterion |
| Turning blank into `*` | Turns empty input into presence/wildcard | Omit the node for absent fields |
| Switching `AND` to `OR` to "find more" | Changes business semantics and inflates results | Lock semantics per use case |
| Dropping `objectClass` | Can return wrong entry types | Include mandatory schema filter |
| Dropping tenant filter when tenant input is empty | Can cross tenant boundaries | Resolve tenant from principal, never from request |
| Falling back to root base on empty results | Expands accessible data region | Keep base fixed |
| Switching `ONELEVEL` to `SUBTREE` automatically | Pulls in unintended child OUs | Scope is fixed by service policy |
| Letting clients pick attributes | Can query sensitive/unsupported fields | Allowlist fields |
| Using `LikeFilter` for exact search | Wildcards can match multiple entries | Use `EqualsFilter` |
| Auto-browsing on empty form | Turns search into directory enumeration | Separate browse use case and authorization |
| Truncating list after LDAP returns | Server still executes the broad scan | Bound the query at LDAP level |
| Swallowing partial-result exceptions | Returns incomplete data as complete | Classify and flag incomplete results |

## 22. Practice Exercise

An HR admin application has a search form with UID, surname, and email. Users may fill in one or more fields. Requirements:

- Search only inside `ou=people`.
- Select only `inetOrgPerson`.
- Entered fields must match with AND.
- If no criteria are provided, return a validation error.
- Return only `uid`, `cn`, and `mail`.
- Limit to 100 entries and 3 seconds.
- Never allow users to choose attributes, base DN, or scope.

Tasks:

1. Create a `PeopleSearchCriteria` DTO.
2. Write a helper handling `null`/blank values and length bounds.
3. Write a guard rejecting requests when all criteria are missing.
4. Create an `AndFilter` with mandatory `objectClass`.
5. Append `EqualsFilter` nodes for each present optional field.
6. Build `LdapQuery` with fixed base and scope.
7. Execute via `LdapTemplate.search` and map to a DTO.
8. Write unit tests verifying `search` is not called when criteria are empty.
9. Write integration tests with entries having/missing `mail` and living in child OUs.
10. Test payloads containing wildcards/parentheses and confirm filters cannot be broadened.
11. Build a separate browse endpoint if the product genuinely needs to list all users.
12. Write authorization tests proving tenant boundaries do not depend on request parameters.

**Hint:** start with mandatory conditions and guards, then append optional nodes. Do not construct queries via string concatenation and try to patch edge cases later.

## 23. Pre-Release Checklist

- [ ] Clearly separated mandatory and optional conditions.
- [ ] Defined exact behavior for `null`, empty, whitespace, and wildcards.
- [ ] Invalid values are rejected rather than silently treated as absent criteria.
- [ ] When all optional criteria are absent, the search endpoint rejects before calling LDAP.
- [ ] Mandatory `objectClass` and tenant/OU boundaries are never omitted.
- [ ] Base DN and scope are controlled by service/config/scope resolver.
- [ ] AND/OR/NOT semantics are documented and tested.
- [ ] Attribute names and operators are allowlisted.
- [ ] Filter values are encoded via `Filter` objects or parameterized APIs.
- [ ] Wildcard search is a separate, bounded mode.
- [ ] Count/time limits and paging are configured as needed.
- [ ] Mappers return only permitted attributes.
- [ ] Partial results, referrals, and server limits are never treated as complete success.
- [ ] Browse/export are separate use cases with authorization, auditing, and limits.
- [ ] Unit tests verify LDAP is not called on empty inputs.
- [ ] Integration tests verify base, scope, ACLs, and tenant boundaries on the target server.

### References

- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html).
- [Spring LDAP API — LdapQueryBuilder](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html).
- [Spring LDAP API — Filter package](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/filter/package-summary.html).
- [Spring LDAP API — AndFilter](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/filter/AndFilter.html).
- [Spring LDAP API — OrFilter](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/filter/OrFilter.html).
- [Spring LDAP API — EqualsFilter](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/filter/EqualsFilter.html).
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515).

**Conclusion:** handling optional filters safely starts by defining mandatory conditions, the input contract, and AND/OR semantics. Only omit the node for a genuinely absent field; reject searches when all criteria are empty; keep base DN, scope, and tenant boundaries fixed; encode values with the Filter API; bound results; and write tests proving LDAP is never invoked on invalid inputs. Whenever listing data is required, design a separate browse workflow with dedicated authorization and paging.
