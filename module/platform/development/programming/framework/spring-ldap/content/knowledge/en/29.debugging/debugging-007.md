# Diagnosing Syntactically Valid but Logically Wrong Filters in Spring LDAP

An LDAP filter can be **completely valid syntactically**, throw no exceptions, and yet find the wrong users: letting ineligible accounts slip through, missing target entries, or returning too many records. In Spring LDAP, this bug is hard to spot because `LdapTemplate` or `LdapClient` executes the query normally; wrong results are sometimes noticed only at the business layer.

The goal of this lesson is to read the logical condition tree, predict search results on concrete data, distinguish filter logic bugs from wrong base DN, scope, or read permissions, and then fix the query using Spring LDAP's filter-building API. Examples apply to direct searches with `LdapTemplate`, `LdapClient`, and flows mapped via `AttributesMapper`, `ContextMapper`, or ODM.

## 1. Valid Syntax Says Nothing About Business Intent

Consider the following filter:

```ldap
(|(&(objectClass=inetOrgPerson)(employeeType=staff)(ou=Engineering))(ou=Support))
```

This is a **syntactically valid LDAP** filter, yet the second group `(ou=Support)` is not constrained by `employeeType=staff`. If the business requirement states "only retrieve `staff` employees in Engineering **or** Support", the filter above will also include people working in Support who are not staff.

In LDAP, the basic logical operators take these forms:

| Operator | Filter Form | Interpretation |
|---|---|---|
| AND | `(&(A)(B))` | Entry must satisfy **both A and B**. |
| OR | `OR` group with two operands A and B | Entry satisfies **at least one** of A or B. |
| NOT | `(!(A))` | Negates the evaluation of A according to LDAP filter semantics. |
| Equality | `(uid=lan)` | Attribute `uid` matches the assertion value per the schema's matching rule. |
| Presence | `(mail=*)` | Entry has the `mail` attribute. |
| Substring | `(cn=Lan*)` | Value of `cn` matches a pattern starting with `Lan`, per the attribute's matching rule. |

Parentheses define logical structure, not decoration. `(&(A)(|(B)(C)))` means **A AND (B OR C)**; whereas `(|(&(A)(B))(C))` means **(A AND B) OR C**. These two expressions are not equivalent.

> When the debugger reports "filter sent successfully" or logs show an encoded filter, that only tells you the client built/sent a valid expression. There is no guarantee that the expression accurately expresses the business requirement.

## 2. Using a Synthetic Dataset as a "Ground Truth"

Suppose a test directory branch contains the following entries with `objectClass=inetOrgPerson`, where `employeeType` uses values chosen by this synthetic dataset (not an LDAP standard for account status):

| Entry | `employeeType` | `ou` on entry | Should match? |
|---|---|---|---|
| `uid=lan` | `staff` | `Engineering` | **Yes** |
| `uid=minh` | `staff` | `Support` | **Yes** |
| `uid=hoa` | `contractor` | `Support` | No |
| `uid=bao` | `staff` | `Sales` | No |
| `uid=an` | Attribute absent | `Support` | No |

Assume all entries sit directly under `ou=people,dc=example,dc=com`; the bind account has read and search permission on the attributes listed in the table. In an actual lab, directory/schema configuration and ACLs must support these values. The `ou` attribute in the table is an **entry attribute**, which can be independent of the RDN or the OU containing the entry in the tree.

Business requirement:

> Only find `inetOrgPerson` entries with `employeeType=staff` and `ou` equal to `Engineering` **or** `Support`.

Correct filter:

```ldap
(&(objectClass=inetOrgPerson)(employeeType=staff)(|(ou=Engineering)(ou=Support)))
```

Wrong yet still valid filter:

```ldap
(|(&(objectClass=inetOrgPerson)(employeeType=staff)(ou=Engineering))(ou=Support))
```

| Entry | **Correct** filter | **Wrong** filter | Why? |
|---|---:|---:|---|
| Lan | Yes | Yes | Staff in Engineering. |
| Minh | Yes | Yes | Staff in Support. |
| Hoa | No | **Yes** | The `(ou=Support)` branch of the wrong filter bypasses `employeeType`. |
| Bao | No | No | In Sales. |
| An | No | **Yes** | The `(ou=Support)` branch of the wrong filter does not require `employeeType` to exist. |

The difference lies in the AND/OR structure, not the parser, DN, or mapper. A search test that only checks "can it find Lan?" will **fail to catch this bug** because both filters find Lan. You must include **negative** data like Hoa and An.

## 3. Reading a Filter as a Condition Tree to Spot Bugs

Breaking the wrong filter into a tree:

```text
OR
├── AND
│   ├── objectClass = inetOrgPerson
│   ├── employeeType = staff
│   └── ou = Engineering
└── ou = Support
```

Whenever `ou=Support` is true, the entire OR expression is true **without** checking the remaining two conditions. By contrast, the correct tree is:

```text
AND
├── objectClass = inetOrgPerson
├── employeeType = staff
└── OR
    ├── ou = Engineering
    └── ou = Support
```

Process for reading a long filter:

1. Identify the **outermost operator**: AND, OR, or NOT.
2. Mark each complete sub-operand, without splitting mechanically by parenthesis positions.
3. Rewrite it in plain prose with parentheses: "A **and** (B **or** C)".
4. For each OR branch, ask: "If **only this branch** is true, will the entry slip into the results?"
5. Create at least one entry that **should be excluded** for every branch, then compare actual results against expectations.

A particularly useful sanity check: if every result must satisfy condition `P`, the expression usually needs `P` **outside** the OR group, e.g., `(&(P)(|(Q)(R)))`.

## 4. Classic Logic Mistakes Even When Filter Syntax Is Valid

### 4.1. Using AND When Business Logic Requires OR

```ldap
(&(ou=Engineering)(ou=Support))
```

This filter finds entries having both `ou` values simultaneously. It does not mean "belongs to one of the two departments". In some schemas, an attribute can be multi-valued so you cannot assert it always returns 0; however, in sample data where each entry has one `ou`, the result is 0.

If the goal is Engineering **or** Support:

```ldap
(|(ou=Engineering)(ou=Support))
```

If `employeeType=staff` is still required, the OR group must sit **inside** the AND as in the earlier example.

### 4.2. Placing NOT Too Broadly or Forgetting Presence

```ldap
(!(employeeType=contractor))
```

This expression is **not synonymous** with `(employeeType=staff)`. Besides `staff`, the directory may contain `intern`, `external`, or entries missing the attribute. LDAP filter evaluation can also yield **Undefined** when a matching rule or attribute cannot be evaluated; never assume NOT always turns every non-matching case into TRUE.

If you only want staff, write the exact condition `(employeeType=staff)`. If the requirement is "has `employeeType` and is not a contractor", express it explicitly:

```ldap
(&(employeeType=*)(!(employeeType=contractor)))
```

These two business requirements differ. Do not substitute one for the other without test data and a rule for entries missing the attribute.

### 4.3. Confusing Equality, Substring, and Presence

| Filter | Actual Meaning | Potential Business Bug |
|---|---|---|
| `(uid=lan)` | Matches value using equality matching rule | Right when looking up a specific identifier. |
| `(uid=lan*)` | Substring starting with `lan` | May also return `lan2` or `lan-admin`. |
| `(uid=*lan*)` | Substring containing `lan` anywhere | May also return `tuanlan`; broader scope. |
| `(uid=*)` | Presence; only requires `uid` to exist | No longer restricted to a specific identifier. |
| `(uid=lan\2a)` | Value `lan*` with a **literal** asterisk | Not equivalent to searching for `lan` and suffixes. |

Under RFC 4515, `*` **must not be escaped** in substring or presence wildcard positions; an asterisk that is **part of a literal value** must be escaped as `\2a`. Characters `(`, `)`, backslash, and NUL byte also require corresponding escapes. "Encoding" does not automatically know whether business logic wants equality or prefix search: the developer must pick the right filter type.

For example, if a user enters `lan*` to **search for the exact username containing an asterisk**, use an equality filter with the value `lan*` escaped; if the UI supports **prefix search**, build a substring filter with an application-controlled `*` wildcard. Avoid concatenating raw input directly into filters.

### 4.4. Picking a Broader `objectClass` Than Intended

```ldap
(objectClass=person)
```

This filter can match entries carrying `objectClass=person` because that objectClass lies in the inheritance chain of a more specific entry type. If the application is only permitted to process `inetOrgPerson`, `(objectClass=person)` may be overly broad. When checking, inspect the **actual received `objectClass`** and schema rather than assuming one class name represents only one application data type.

### 4.5. Assuming Matching Equals Java String Comparison

LDAP does not necessarily compare via `String.equals()`. Each attribute may have **equality/substrings/ordering matching rules** defining case folding, whitespace normalization, and data type semantics.

For instance, on an attribute using `caseIgnoreMatch`, `(cn=LAN NGUYEN)` may match `cn: Lan Nguyen`; on an attribute using `caseExactMatch`, the result may differ. Do not blindly `toLowerCase()` every value or treat this as a Spring LDAP bug if results differ from Java string comparison. Check the schema/matching rule on the actual LDAP server.

## 5. Distinguishing Filter Bugs from Base DN, Scope, and Access Permissions

The exact same valid filter can produce different results due to the **search region** or ACLs:

```text
dc=example,dc=com
└── ou=people
    ├── uid=lan
    └── ou=partners
        └── uid=minh
```

If `uid=minh` resides under `ou=partners`, searching from `ou=people` with `ONELEVEL` will not find Minh. Switching to `SUBTREE` or choosing the matching base provides the intended scope.

Four questions should be separated:

| Question | If wrong, inspect |
|---|---|
| Can the client bind/connect? | `ContextSource`, TLS, URL, credentials, pooling. |
| Does the effective base DN point to the right branch? | `ContextSource.base` and relative base in `LdapTemplate` or `LdapClient`. |
| Does the search scope reach the right depth? | `ONELEVEL`, `SUBTREE`, `OBJECT`; result limits and referrals. |
| Within the candidate entries, does the filter select the right ones? | AND/OR/NOT grouping, presence, wildcards, matching rules, ACLs. |

**Meaningful test:** keep server, bind identity, base, scope, and requested attributes fixed, and change only **one filter**. If you need to change scope, treat that as a separate test. Do not look at an empty list and immediately conclude "AND is wrong"; missing search permissions or entries outside scope look identical.

## 6. Verifying with `ldapsearch` on Synthetic Data

When you have a test dataset like in section 2, run both filters against the **same server, same bind DN, same base, and same scope**. In `ldapsearch`, `-b` takes the full DN:

```bash
# Correct filter: staff and one of the two departments.
ldapsearch -LLL -x \
  -H ldaps://ldap.example.com:636 \
  -D "uid=reader,ou=service,dc=example,dc=com" -W \
  -b "ou=people,dc=example,dc=com" -s one \
  '(&(objectClass=inetOrgPerson)(employeeType=staff)(|(ou=Engineering)(ou=Support)))' dn
```

```bash
# Wrong filter: Support branch bypasses employeeType.
ldapsearch -LLL -x \
  -H ldaps://ldap.example.com:636 \
  -D "uid=reader,ou=service,dc=example,dc=com" -W \
  -b "ou=people,dc=example,dc=com" -s one \
  '(|(&(objectClass=inetOrgPerson)(employeeType=staff)(ou=Engineering))(ou=Support))' dn
```

These examples use Bash-style shell syntax; quoting in PowerShell may differ. `-W` prompts for the password, avoiding recording secrets in command history; `ldaps://` requires valid CA/certificate verification. Use an appropriately privileged test identity; do not post DN results containing real identities to public logs.

With the dataset from section 2, the right filter returns Lan and Minh, while the wrong filter also returns Hoa and An. When investigating discrepancies, **count and compare** the entries found on the test directory rather than relying on the command exiting with a success code.

You can verify one condition at a time using sub-filters:

```ldap
(objectClass=inetOrgPerson)
(employeeType=staff)
(|(ou=Engineering)(ou=Support))
```

These are **three separate searches** to inspect each subset, not three filters concatenated in one request. Combine them afterward according to business requirements. If a single filter does not match as expected, check attributes and matching rules before altering AND/OR grouping.

## 7. Writing Correct Filters with Spring LDAP APIs

For dynamic data, use `LdapQueryBuilder` or filters from `org.springframework.ldap.filter` to avoid concatenating raw input strings. Simple AND-only example:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class StaffDirectory {
    private final LdapTemplate ldapTemplate;

    public StaffDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public int countStaffInDepartment(String department) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .where("objectClass").is("inetOrgPerson")
                .and("employeeType").is("staff")
                .and("ou").is(department);

        List<Boolean> entries = ldapTemplate.search(
                query,
                (AttributesMapper<Boolean>) attrs -> Boolean.TRUE);
        return entries.size();
    }
}
```

Assumes `ContextSource.base=dc=example,dc=com`. The `department` value is escaped by the builder as required for an equality filter; if input contains a literal asterisk, do not accidentally turn it into a substring wildcard. The code logs no input and the mapper only counts results, separating filter logic from business attribute mapping bugs.

For an `AND` containing an `OR` group, you can build an explicit filter tree:

```java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.OrFilter;

public final class StaffFilterProbe {
    public static int countStaffInEitherDepartment(
            LdapTemplate ldapTemplate,
            String departmentA,
            String departmentB) {
        OrFilter departments = new OrFilter();
        departments.or(new EqualsFilter("ou", departmentA));
        departments.or(new EqualsFilter("ou", departmentB));

        AndFilter allConditions = new AndFilter();
        allConditions.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        allConditions.and(new EqualsFilter("employeeType", "staff"));
        allConditions.and(departments);

        // String encode() contains real data; use only for the request, do not log.
        String filterForRequest = allConditions.encode();

        List<Boolean> matches = ldapTemplate.search(
                "ou=people",
                filterForRequest,
                SearchControls.ONELEVEL_SCOPE,
                (AttributesMapper<Boolean>) attrs -> Boolean.TRUE);
        return matches.size();
    }
}
```

In this example, `EqualsFilter` handles LDAP filter value escaping. The builder itself **cannot fix** logic if the developer places `OrFilter` in the wrong spot: only the `allConditions.and(departments)` structure guarantees that both OR branches must also satisfy the staff and objectClass conditions.

You can replace `LdapTemplate` with `LdapClient` if the application uses that API; the principle remains keeping **base**, **scope**, and **filter tree** aligned with requirements. If results are right with the simple mapper yet wrong after mapping to DTOs/entities, continue debugging `AttributesMapper`, `ContextMapper`, or ODM instead of changing the filter again.

## 8. Step-by-Step Diagnosis When Results Are Wrong

Perform these steps on a test directory or an authorized diagnostic environment:

1. **Write the business condition as a clear expression.** For example: "`objectClass=inetOrgPerson` **and** `employeeType=staff` **and** (`ou=Engineering` **or** `ou=Support`)".
2. **Draw the actual filter tree.** Inspect the structure built by the builder or encoded filter in test using synthetic input; compare each branch against the intended expression.
3. **Create a positive and negative entry set.** Include entries satisfying all conditions, entries satisfying only one OR branch, entries missing an attribute, and entries containing an asterisk. Each case must have an expected match outcome.
4. **Confirm the query region.** Record effective base DN, scope, endpoint, and bind identity; hold these constant while comparing logic.
5. **Run smaller filters first.** Test one condition at a time, then AND two conditions, and finally add OR/NOT groups to pinpoint the step that changes results unexpectedly.
6. **Use a minimal mapper to count entries.** With `LdapTemplate`, `(AttributesMapper<Boolean>) attrs -> Boolean.TRUE` lets you verify the search before touching business fields.
7. **Check mappers and result limits.** If the right entries are found yet DTOs are wrong, inspect returning attributes and the mapper. If entries disappear only in large result sets, inspect size/time limits, paging, and ACLs.
8. **Document the fix with counterexample cases.** Do not only verify Lan and Minh are returned; also prove Hoa and An are excluded.

Symptom classification table:

| Symptom | Filter Hypothesis | Counterexample Check |
|---|---|---|
| Results include a `contractor` in Support | OR escaped the mandatory AND | Place `employeeType=staff` outside the OR group; verify Hoa is excluded. |
| Returns 0 despite entries in Engineering and Support | Used AND instead of OR between the two values | Test `(|(ou=Engineering)(ou=Support))`. |
| Multiple usernames with same prefix returned | `uid=lan*` is acting as a substring | Test equality `(uid=lan)` with synthetic data `lan2`. |
| Entries lacking `employeeType` included unexpectedly | NOT/presence logic not expressed fully | Test an entry missing the field; add presence if required by business rules. |
| Filter behaves differently across two directory types | Differing matching rules or schemas | Inspect attribute type and matching rule on each server. |
| Filter works in `ldapsearch`, app returns different results | Different base/scope/bind/limits or mapper | Run the exact same filter, base, scope, and account with the minimal mapper. |
| Some entries vanish as data grows | Size/time limit, pagination, ACL, or load | Inspect controls, error codes, and page count; do not change AND/OR right away. |

## 9. Logging and Security When Debugging Filter Logic

A filter after `encode()` can still contain emails, usernames, employee IDs, or sensitive query predicates. **RFC 4515 escaping protects syntax, not confidentiality**. Therefore, never pass `filter.encode()`, `query.toString()`, full DNs, or exception messages directly into production logs.

Diagnostic logs should use fixed metadata, for example:

```text
ldap.search operationId=people.staffByDepartment
filterId=staff.inSelectedDepartments.v2
baseId=people scope=ONELEVEL
logicalShape="AND(objectClass, employeeType, OR(ou, ou))"
outcome=ok resultCount=2 elapsedMs=14
```

`logicalShape` is a fixed string designed specifically for logging, not a serialization of the real filter. With sensitive data, even `resultCount` should be evaluated against log viewing policies. If you need to test escaping character by character, use **synthetic input** in a test environment rather than logging real data.

Also ensure no `DEBUG`/`TRACE` loggers at the JNDI, Spring LDAP, or gateway layers emit real filters or entry contents unexpectedly. When authentication, TLS, or pooling errors occur, diagnose `ContextSource` independently; do not change filter logic to "fix" connection issues.

## 10. Hands-On Exercise with Answers

Assume the dataset from section 2 and that all entries are discoverable under the same base/scope. For each filter, predict the UID list before running against an LDAP test server:

Six filters to evaluate (each line is **one** independent expression):

- **F1:** `(&(employeeType=staff)(ou=Engineering))`
- **F2:** `(|(ou=Engineering)(ou=Support))`
- **F3:** `(&(employeeType=staff)(|(ou=Engineering)(ou=Support)))`
- **F4:** `(|(&(employeeType=staff)(ou=Engineering))(ou=Support))`
- **F5:** `(&(employeeType=staff)(ou=Engineering)(ou=Support))`
- **F6:** `(employeeType=*)`

| Filter | Expected UIDs | Reason |
|---|---|---|
| **F1** | `lan` | Staff in Engineering. |
| **F2** | `lan`, `minh`, `hoa`, `an` | Does not check `employeeType`. |
| **F3** | `lan`, `minh` | Satisfies staff and one of the two OUs. |
| **F4** | `lan`, `minh`, `hoa`, `an` | Support branch skips staff check. |
| **F5** | None | Sample data has one `ou` value per entry. |
| **F6** | `lan`, `minh`, `hoa`, `bao` | An lacks `employeeType`. |

**Extension exercise:** add `uid=lan2` as staff in Engineering. Compare `(uid=lan)`, `(uid=lan*)`, and `(uid=lan\2a)` when the system does or does not have a username containing a real `*`. Next, add an entry with two `ou` values and explain why `(&(ou=Engineering)(ou=Support))` can match that entry even though it returned 0 on the initial dataset.

**Self-check question:** When a filter returns 0 entries, what evidence is needed before concluding there is an AND/OR logic bug? Answer: confirm connection/bind, effective base DN, scope, search permissions, and entry existence in the test dataset; then prove **each individual condition** behaves as expected under the server's matching rules.

## 11. Checklist When Fixing Filters

- [ ] Prose expression clearly defines AND/OR groups and mandatory conditions.
- [ ] Every OR branch is tested with an entry that **should be excluded**.
- [ ] NOT accurately expresses intent regarding missing attributes or non-matching values.
- [ ] Equality, substring, and presence are chosen to match search semantics.
- [ ] Input values are escaped via builder or `Filter`; raw input is never concatenated into filters.
- [ ] Base DN, scope, ACLs, and matching rules are verified independently.
- [ ] Results are compared using a simple mapper before evaluating the business mapper.
- [ ] Logs contain query codes and redacted shapes, not real filters.
- [ ] Tests include both **valid entries that must appear** and **invalid entries that must be excluded**.

A correct LDAP filter must be **both syntactically valid and faithful to the business logic**. In Spring LDAP, builder APIs help escape values and create clear structure, but they do not replace checking truth tables, condition trees, and counterexample datasets. Debug filters by fixing base/scope/bind, testing each logic branch, and using synthetic datasets with both positive and negative cases.
