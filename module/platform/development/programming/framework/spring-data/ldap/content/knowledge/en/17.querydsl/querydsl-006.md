# Expression Limitations and Library Version Support Matrix

When programming with **Querydsl**, you may be used to writing Java-typed conditions like `person.surname.eq("Nguyen")`, combining them with `and`/`or`, and passing the expression to a repository. However, **Spring Data LDAP** queries an LDAP directory service, not an SQL database. The directory executes **LDAP filters** within a **base DN**, a **search scope**, and under the permissions of an **LDAP bind account**. Consequently, **a Querydsl expression that is valid in Java is not guaranteed to execute directly on Spring Data LDAP**.

Within the **Querydsl** chapter, this lesson focuses on **"Expression Limitations and Library Version Support Matrix"**. You will distinguish Querydsl Core's expressiveness from actual repository/translator support in Spring Data LDAP and LDAP server capabilities; establish a version-based verification workflow; choose fallbacks using `LdapTemplate`; and control LDAP injection, DN scope, schemas, authorization, performance, and testing.

**Principle:** never cite a `QuerydslPredicateExecutor` example from Spring Data JPA as proof that Spring Data LDAP provides equivalent support. Declare an operator supported only when **API, implementation, version, and integration tests** all confirm it.

## 1. Distinguishing Three Capability Layers

A requirement to find people with surname Nguyen **or** given name An passes through three distinct layers:

```text
Business rule: surname = Nguyen OR givenName = An
                      │
                      ▼
Querydsl Predicate / BooleanExpression
   (represents condition tree in Java)
                      │
                      ▼
Querydsl-to-LDAP integration layer (if present)
   (translates properties, operators, escaping)
                      │
                      ▼
LDAP search: base + scope + filter + attributes
                      │
                      ▼
Directory server: schema + ACL + matching rules
                      │
                      ▼
Java DTO / ODM entity
```

- **Layer 1 – Querydsl Core:** lets you construct Java-typed condition objects such as equality, conjunction, or disjunction. It does not generate LDAP requests by itself.
- **Layer 2 – Spring Data LDAP or adapter:** requires an **actual translator/executor** that accepts a predicate and produces an LDAP filter. Having `com.querydsl.core.types.Predicate` on the classpath does not prove an LDAP translator is active.
- **Layer 3 – LDAP server:** must support attribute matching rules, search scopes, result controls, and ACL permissions; not every operator shares Java/SQL semantics.

Each layer has its **own version and contract**. A predicate that compiles does not verify the other two layers.

### Directory Model Used in This Lesson

```text
dc=example,dc=org             ← naming context
├── ou=people
│   ├── uid=u1001
│   ├── uid=u1002
│   └── uid=u1003
├── ou=groups
│   └── cn=developers
└── ou=service-accounts
    └── cn=svc-reader
```

LDIF for one person:

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1001
cn: An Nguyen
sn: Nguyen
givenName: An
mail: an@example.org
```

When using Spring Data LDAP, the Java property `surname` can map to the LDAP attribute `sn` via ODM. The DN locates the entry, while `objectClass`/schema governs structure and matching rules. The Querydsl layer must be verified to read this metadata properly.

## 2. Querydsl Expressions and LDAP Filters Are Two Different Forms

The following snippet **only illustrates Querydsl AST syntax**, assuming the project has a valid Q-type configured. It is **not** proof of LDAP integration:

```java
import com.querydsl.core.types.dsl.BooleanExpression;

// QDirectoryPerson is the Q-type that must be generated or declared by the project.
QDirectoryPerson person = QDirectoryPerson.directoryPerson;

BooleanExpression desired =
        person.surname.eq("Nguyen")
              .or(person.givenName.eq("An"));
```

The corresponding meaning in LDAP syntax is:

```ldap
(|(sn=Nguyen)(givenName=An))
```

To translate this properly, the translator must ensure:

1. Java's `surname` becomes **`sn`** when querying LDAP.
2. `or` becomes the `(|(...)(...))` group, preserving nested parentheses.
3. Values are **escaped per RFC 4515** (no raw string concatenation).
4. Searches preserve the **base DN, scope**, attribute allowlist, and authorized account.
5. LDAP results map back to DTOs/entities according to object classes and schema.
6. An unsupported operator raises a clear error rather than **being silently ignored**.

The fact that Querydsl Core defines `eq` or `or` methods does not prove an LDAP repository has an execution path for them.

## 3. Common Mistakes When Inferring Capabilities

| Unverified assumption | Problem | Resolution |
|---|---|---|
| "Spring Data supports Querydsl, so LDAP must too" | Spring Data store modules have differing capabilities | Verify Spring Data LDAP specifically for your version |
| "Adding `querydsl-core` makes it work" | Core supplies expressions, not an LDAP translator | Confirm the adapter/repository executor |
| "`QuerydslPredicateExecutor` is on the classpath" | A shared interface does not guarantee the LDAP factory implements it | Check implementation and bean initialization |
| "Generating Q-types means integration is done" | Annotation processing is separate from query execution | Run integration tests with real LDAP searches |
| "Operators that work in JPA work in LDAP" | LDAP is not SQL; no general JOINs or regex | Maintain a separate capability matrix |
| "Mocks returning expected results are enough" | Mocks do not check filters, scopes, schemas, or ACLs | Test against a compatible directory |

**Specifically:** the existence of `QuerydslPredicateExecutor` in the Spring Data ecosystem does not automatically mean every `LdapRepository` implements every `Predicate` behavior. Do not add an interface to a repository merely to make code compile.

## 4. Exact Cross-Check by Library Version

Before writing a Querydsl-based filter, compile a table of **actually resolved versions**:

| Component | Required details | What to verify |
|---|---|---|
| JDK | Major version | Runtime, annotation processing, TLS |
| Spring Boot | Version + BOM | Boot-managed dependency set |
| Spring Data LDAP | Actual artifact/version | Repository APIs and predicate support |
| Spring LDAP Core | Actual artifact/version | `LdapTemplate`, `LdapQueryBuilder`, filter classes |
| Spring Data Commons | Pulled-in version | Shared repository interfaces |
| Querydsl Core | Group/artifact/version | `Predicate` and AST operators |
| Querydsl APT | Actual processor/config | Q-types generated for models |
| LDAP translator | **Specific** class/adapter and version | Does it translate predicates to LDAP? |
| LDAP server | Product, version, schema | Matching rules, indexes, ACLs |
| LDAP controls | RootDSE `supportedControl` | Paging, sorting, server-specific features |

Fill in **observed values** for each project rather than guessing from module names. Querydsl can exist under different groups/forks or variants; processor and runtime artifacts must match.

### Reference Commands for Learners

The commands below are **instructional examples**, not commands already executed to verify this project:

```bash
# Gradle
./gradlew dependencyInsight \
  --dependency spring-data-ldap \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency querydsl-core \
  --configuration compileClasspath
```

```bash
# Maven
mvn dependency:tree -Dincludes=org.springframework.data:spring-data-ldap
mvn dependency:tree -Dincludes=com.querydsl:querydsl-core
```

If your project uses a different group ID, adjust the commands to match your actual declarations. Also inspect the annotation processor path; Q-type generation alone does not prove query execution is integrated.

## 5. Workflow to Verify Querydsl Support on Spring Data LDAP

To claim "operator X works," gather evidence at **compile time, runtime, and directory level**:

1. **Consult version-matched docs:** Spring Data LDAP reference, Javadoc, Spring LDAP API, and Querydsl Core—not just Spring Data JPA.
2. **Identify the executor:** which module/adapter actually accepts a Querydsl `Predicate`? Does it have a public API and LDAP implementation?
3. **Verify the repository factory:** boot the Spring context and inspect implemented methods rather than merely compiling the interface.
4. **Run a minimal predicate:** equality on a property whose Java name differs from the LDAP attribute name.
5. **Inspect the LDAP request:** verify base, scope, filter, requested attributes, and connection identity.
6. **Test composite operators:** AND, OR, NOT, null/presence, substring, multi-valued data, and characters needing escaping.
7. **Test boundaries:** pagination, sorting, size/time limits, referrals, permission denied, unsupported operators.
8. **Record results by version matrix:** include libraries, server, schema, test date, and outcome.

Use these statuses:

| Status | Meaning |
|---|---|
| **SUPPORTED** | API/implementation exists and integration tests succeed |
| **UNSUPPORTED** | Evidence shows the module/translator does not support it |
| **UNKNOWN** | Insufficient evidence; must not be assumed usable |
| **FALLBACK** | Alternative execution path verified via `LdapTemplate` |

**Never promote UNKNOWN to SUPPORTED** just because a `BooleanExpression` constructed cleanly.

## 6. LDAP Expression Limitation Matrix to Test

This table is a **validation matrix**, not a claim that every operator is supported by Spring Data LDAP/Querydsl:

| Intent | LDAP filter or corresponding mechanism | Constraints to verify |
|---|---|---|
| Equality | `(sn=Nguyen)` | Attribute mapping, equality rule |
| AND | `(&(sn=Nguyen)(givenName=An))` | Translator preserves all branches |
| OR | `(|(sn=Nguyen)(givenName=An))` | Parentheses grouping and precedence |
| NOT | `(!(sn=Nguyen))` | Negates exactly one group |
| Attribute present | `(mail=*)` | Presence is not Java not-null |
| Value not equal | `(!(mail=blocked@example.org))` | Add presence if `mail` must exist |
| Prefix/substring | LDAP substring filter | Wildcards, escaping, matching rules/indexes |
| Greater-or-equal | `(modifyTimestamp>=...)` | ORDERING rule + attribute permissions |
| IN | OR of multiple equalities | Branch count limits, performance |
| Multi-valued member | `(member=DN)` | DN syntax/matching rule, multiple values |
| Null/absence | `(!(mail=*))` | Not identical to SQL NULL semantics |
| JOIN or subquery | No general SQL JOIN in LDAP search | Requires extra queries, bounded rights and load |
| General regex | No portable standard regex filter | Only use explicitly verified extensions |
| Sorting | Server-side sort control when supported | RootDSE control, consistency |
| Paging | Paged results control when supported | Cookie, limits, behavior under data changes |
| Aggregation | No general SQL GROUP BY | Handle in another layer with data quotas |

If a Querydsl operator translates on another database, **re-test it independently** on LDAP. For example, `containsIgnoreCase` can behave differently due to LDAP matching rules rather than Java lowercase conversion.

## 7. AND/OR/NOT and Parentheses Grouping Must Be Preserved

Suppose business logic wants **(surname is Nguyen or given name is An) and has email and email is not blocked**.

```text
A = sn equals Nguyen
B = givenName equals An
C = mail equals blocked@example.org

(A OR B) AND PRESENT(mail) AND NOT(C)
```

Correct LDAP filter:

```ldap
(&(|(sn=Nguyen)(givenName=An))(mail=*)(!(mail=blocked@example.org)))
```

Non-equivalent filter:

```ldap
(|(sn=Nguyen)(&(givenName=An)(mail=*)(!(mail=blocked@example.org))))
```

The second filter means **A OR (B AND PRESENT(mail) AND NOT C)**. It can return entries whose surname is Nguyen even when email is blocked or absent.

| UID | `sn` | `givenName` | `mail` | Matches original requirement? |
|---|---|---|---|---|
| u1001 | Nguyen | An | an@example.org | Yes |
| u1002 | Nguyen | Binh | blocked@example.org | **No** |
| u1003 | Tran | An | an.tran@example.org | Yes |
| u1004 | Nguyen | Chi | *none* | **No** |
| u1005 | Le | Binh | le@example.org | No |

A test with only `u1001` cannot tell those two filters apart. When testing a translator, **create fixtures where differing parentheses produce different results**.

## 8. Negation, NULL, and Multi-Valued Attributes

The LDAP filter `(!(mail=blocked@example.org))` is an **equality negation**, not quite the same as `mail != ...` in SQL or Java. If `mail` is absent, an entry can still match the negation under standard LDAP semantics.

If business logic requires an email to exist, use:

```ldap
(&(mail=*)(!(mail=blocked@example.org)))
```

Notes:

- `mail` may be an optional attribute in the schema; not every entry has it.
- The directory may restrict reading/searching attributes via ACLs, affecting results.
- Querydsl's `isNotNull` (if supported by the adapter) is not guaranteed to translate to `(mail=*)`: verify it.
- For multi-valued attributes like `member`, the filter `(member=DN)` asks whether **any value** matches the DN—not a relational table join.
- Negated expressions over `member` need explicit semantic testing, especially when a group has no members or the attribute is hidden.

Never translate `!=` into an arbitrary LDAP string yourself; use a filter builder and test missing-attribute cases.

## 9. Schemas and Matching Rules Constrain Expressions

The LDAP server evaluates equality, substring, and ordering according to **attribute syntax and matching rules**, not Java operators. A few cases:

| Attribute | What to check |
|---|---|
| `uid`, `sn`, `cn` | Equality rule, case sensitivity, Unicode normalization |
| `mail` | Present/missing values, matching rules, ACLs |
| `modifyTimestamp` | Operational attribute, GeneralizedTime ordering, indexing |
| `member` | DN syntax, multivalue, DN equality |
| `objectClass` | Inheritance and schema |
| `objectGUID` (AD) | Binary type, encoding; do not force arbitrarily to `String` |

For example, `(modifyTimestamp>=20261126100000Z)` is meaningful only if the server supports an appropriate **ordering matching rule** and the service account is allowed to search it. Having a greater-or-equal operator in Querydsl **does not create a missing matching rule**.

Server-specific matching rules or LDAP controls also **do not appear automatically** in a Querydsl translator. When needed, the application must use a tested adapter and document product dependencies.

## 10. Verified Fallback Using Spring LDAP Filter Builder

When Querydsl integration is not yet proven for your version, query using `LdapTemplate` and Spring LDAP's filter builder. Example building **(sn = Nguyen or givenName = An) and has mail, mail not equal to blocked value**, searching direct children of `ou=people`:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.NotFilter;
import org.springframework.ldap.filter.OrFilter;
import org.springframework.ldap.filter.PresentFilter;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PeopleSearch {
    private final LdapTemplate ldapTemplate;

    public record PersonHit(String uid, String cn, String mail) {}

    public PeopleSearch(LdapTemplate readOnlyTemplate) {
        this.ldapTemplate = readOnlyTemplate;
    }

    public List<PersonHit> search(
            String surname, String givenName, String excludedMail) {

        if (surname == null || surname.isBlank()
                || givenName == null || givenName.isBlank()
                || excludedMail == null || excludedMail.isBlank()) {
            throw new IllegalArgumentException("Required search values missing");
        }

        OrFilter names = new OrFilter();
        names.or(new EqualsFilter("sn", surname));
        names.or(new EqualsFilter("givenName", givenName));

        AndFilter all = new AndFilter();
        all.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        all.and(names);
        all.and(new PresentFilter("mail"));
        all.and(new NotFilter(
                new EqualsFilter("mail", excludedMail)));

        LdapQuery request = query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .timeLimit(2000)
                .countLimit(101)
                .attributes("uid", "cn", "mail")
                .filter(all);

        AttributesMapper<PersonHit> mapper = attrs ->
                new PersonHit(
                        text(attrs, "uid"),
                        text(attrs, "cn"),
                        text(attrs, "mail"));

        return ldapTemplate.search(request, mapper);
    }

    private static String text(Attributes attrs, String field)
            throws NamingException {
        Attribute a = attrs.get(field);
        return a == null ? null : (String) a.get();
    }
}
```

**Boundary explanation:**

1. LDAP attribute names `sn`, `givenName`, and `mail` are fixed in code.
2. Caller-supplied values go into `EqualsFilter`, never injected as raw LDAP filters.
3. `OrFilter` is nested inside `AndFilter`, making parenthesization unambiguous.
4. `PresentFilter` expresses the requirement that `mail` must exist.
5. Context base is assumed to be `dc=example,dc=org`, so search base `ou=people` is relative.
6. `ONELEVEL` searches only immediate entries under the OU (per the exercise structure).
7. Requests only three attributes and a small DTO result; **does not use an admin account**.
8. `countLimit`/`timeLimit` are limit hints sent to LDAP; **not every server returns full results and stops quietly**, so limit/truncation errors must be handled.

This example uses **Spring LDAP's filter builder**, not Querydsl integration. That is intentional: choose a proven mechanism rather than assuming an unverified translation layer is safe.

## 11. Repositories and ODM Are Independent of Querydsl Support

A Spring LDAP ODM entity might look like:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "givenName")
    private String givenName;

    public DirectoryPerson() {}
    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }
    public String getGivenName() { return givenName; }
    public void setGivenName(String givenName) {
        this.givenName = givenName;
    }
}
```

The repository can declare fixed queries:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findBySurnameAndGivenName(
            String surname, String givenName);
}
```

**Points to keep separate:**

- `@Entry`, `@Id Name`, and `@Attribute` belong to ODM.
- `LdapRepository` is Spring Data LDAP's repository abstraction.
- A query method `findBySurnameAndGivenName` **does not prove** Querydsl has a translator/executor for LDAP.
- If you want to add `QuerydslPredicateExecutor`, verify that your **installed Spring Data LDAP repository factory version** actually supports that contract.
- Operations like `save`, `delete`, and `LdapTemplate.modifyAttributes` still obey ACLs, schema, and DNs; predicate support has nothing to do with write authorization.

Do not conflate **Querydsl Q-types** with **LDAP ODM metadata**: both metadata systems may describe the same Java model, yet neither automatically substitutes for the other.

## 12. Designing a Capability Contract to Avoid Risky Fallbacks

If a product needs an advanced query DSL, rather than accepting arbitrary raw `Predicate`s, define a **SearchSpec** with approved fields and operators:

```java
import java.util.List;

public record PersonSearchSpec(
        String surname,
        List<String> employeeTypes,
        boolean requireMail,
        String excludedMail
) {}
```

Policy:

| Field | Allowed operator | LDAP attribute |
|---|---|---|
| `surname` | EQUALS | `sn` |
| `employeeTypes` | OR equality, up to a few allowlisted values | `employeeType` |
| `requireMail` | PRESENT | `mail` |
| `excludedMail` | NOT equality **with presence** | `mail` |
| Object class | Fixed, never accepted from client | `inetOrgPerson` |
| Base/scope | Fixed by configuration | Never accept raw DNs from client |

When an operator is unsupported:

- **Fail fast** with a clear error; never drop a predicate branch and still return results.
- Never silently fetch the whole directory and filter in RAM.
- Never switch `ONELEVEL` to `SUBTREE` just to "find enough results."
- Never escalate a reader account to a higher-privilege account.
- Never let raw attribute names, DNs, or LDAP filters pass through external requests.

A project can define an application adapter with a bounded contract:

```java
public interface AllowedPredicateTranslator<P> {
    // Any predicate outside the capability set must be rejected.
    org.springframework.ldap.filter.Filter translate(P predicate);
}
```

This interface is an **application-designed illustration**, **not a built-in Spring Data LDAP API**. If using Querydsl `Predicate` as `P`, the adapter must parse the AST properly and map fields/operators; never use `predicate.toString()` to build filters.

## 13. Version Compatibility: How to Decide During Upgrades

When upgrading Spring Boot, Spring Data LDAP, or Querydsl, rerun the capability suite rather than just bumping version numbers:

| Check item | Before upgrade | After upgrade |
|---|---|---|
| Resolution | Working artifact/version set | New artifact/version set |
| Q-type generation | Valid annotation processor | Are new Q-types generated properly? |
| Repository startup | Beans/repositories initialize | Any method/implementation errors? |
| Equality/AND/OR/NOT | Verified result sets | Same semantics and filters? |
| Property mapping | `surname` → `sn` | Still accurate metadata? |
| Escaping | Inputs with `*`, `(`, `)`, backslash | Still does not alter filter AST? |
| Null/multivalue | Tests for missing/multi-valued attributes | Still behaves properly? |
| Base/scope/limits | Fixed values | No scope expansion? |
| TLS and bind | Truststore, principal | No security downgrade/credential change? |
| Performance | p95/ops, server quotas | No regressions beyond thresholds? |

A Querydsl processor change can break Q-type generation; a repository factory change can leave methods unimplemented. **Compiler pass is different from integration test pass.**

### Maintain a Capability Log

For each test record: operator name, Spring Data LDAP/Spring LDAP/Querydsl versions, server product/version, DN base/scope, expected filter, status SUPPORTED/UNSUPPORTED/UNKNOWN, test evidence, and verification date.

This prevents the team from repeating the mistake of equating "possible in Querydsl Core" with "works on production LDAP."

## 14. Performance: Translatable Does Not Mean Advisable

Even when an expression translates accurately into an LDAP filter, it can still be too expensive:

| Query type | Risk | Control strategy |
|---|---|---|
| OR across hundreds of conditions | Huge filter, high CPU/network load | Limit branches/depth, controlled batching |
| NOT over an entire OU | Returns nearly every entry | Require selective positive criteria |
| Leading-wildcard substring | Hard for indexes to accelerate | Evaluate index/semantics and UX |
| Querying `member` across many groups | N+1 LDAP lookups | Measure operation counts, bound and cache appropriately |
| Missing server sort control | Unstable ordering | Check `supportedControl`/adjust requirements |
| Unverified paged results | Missing entries or inconsistent pages | Test paging cookies, limits, retries |
| Client-side filtering | Reads far more data than needed | Never do silent fallbacks |

Measure p50/p95/p99 latency, actual LDAP search counts, returned entry/attribute counts, size/time limit errors, pool waits, TLS binds, and unsupported-operator error rates. **A type-safe DSL does not imply an efficient query.**

## 15. Security and Preventing LDAP Injection

Characters with special meaning in LDAP filters include `*`, `(`, `)`, backslash, and NUL. Example input:

```text
Nguyen*)(uid=*)
```

Do not do:

```java
// Wrong: input can alter the filter syntax.
String rawFilter = "(sn=" + userInput + ")";
```

Use the builder:

```java
import org.springframework.ldap.filter.EqualsFilter;

String encoded =
        new EqualsFilter("sn", userInput).encode();
```

Example equivalent filter after escaping:

```ldap
(sn=Nguyen\2a\29\28uid=\2a\29)
```

Even when a Querydsl translator is proven to support equality, test that it **escapes values properly** with asterisks, parentheses, backslashes, Unicode, and unusual inputs.

Independent layers of defense:

1. **LDAPS/StartTLS** with server certificate verification, never falling back to cleartext SIMPLE bind.
2. **Read-only bind account** with ACLs restricted to approved entries and attributes.
3. **API authorization** before returning directory data.
4. **Fixed base/scope** tied to trusted identity/tenant, never accepting raw DNs from clients.
5. **Correct escaping type for filter vs. DN:** `EqualsFilter` for filters, `LdapNameBuilder` for RDNs.
6. **Attribute allowlist**, minimal requested attributes, and logs free of secrets and unnecessary personal data.
7. **Fail closed** on unsupported predicates; never silently drop filter criteria.

## 16. Test Matrix: Per-Operator Evidence

| Test | Setup | Expected |
|---|---|---|
| Repository startup | Declare Querydsl integration if applicable | Methods implemented; no bean errors |
| Equality | `sn=Nguyen` | Matches expected entries |
| Java property mapping | `surname` differs from LDAP `sn` | Translator uses `sn` properly |
| AND/OR | Entries matching both/one/neither | Exact UID set |
| Group parentheses | `(A OR B) AND C` vs `A OR (B AND C)` | Distinguishable |
| NOT + absent attribute | Entries missing `mail` | Proper presence and negation semantics |
| Escaping | Input `Nguyen*)(uid=*)` | Does not widen filter |
| Substring | Input with `*` and Unicode chars | Passes only if translator/server supports it |
| Ordering | `modifyTimestamp>=...` | Passes only if schema/matching rule supports it |
| Multivalue | Group with multiple `member`s | No lost or confused values |
| Scope | Entries under another OU or sub-OU | Does not escape scope |
| Unsupported predicate | Regex/join if unsupported | Throws error, does not drop branch |
| Size/time limit | More matches than limit | Truncated list is not treated as complete |
| Paging/sort | Server controls if used | Works properly, not assumed automatic |
| ACL/TLS | Unprivileged bind/bad cert | Fails closed; state/query unchanged |
| Upgrade | Before/after version sets | Equivalent results/filters/latency |

**Escaping unit test for fallback:**

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.EqualsFilter;

class EscapedLdapFilterTest {
    @Test
    void specialCharsRemainLiteralValues() {
        String encoded =
                new EqualsFilter("sn", "Nguyen*)(uid=*)").encode();

        assertTrue(encoded.contains("\\2a"));
        assertTrue(encoded.contains("\\29"));
        assertTrue(encoded.contains("\\28"));
        assertFalse(encoded.contains(")(uid=*)"));
    }
}
```

This unit test does not prove Querydsl integration, schema, or ACLs. You must have **integration tests against an LDAP test server** using the expected base/scope and bind account type. When comparing results, compare the **set of UIDs/DNs**, rather than relying on entry order when no sorting control is active.

## 17. Handling an Unsupported Operator Scenario

A developer proposes `person.commonName.containsIgnoreCase(...)`.

Evaluation sequence:

1. **Clarify requirement:** equality, prefix, or substring? Case-insensitive under what rules?
2. **Check Querydsl AST:** is the operator represented in the model/processor in use?
3. **Check LDAP translator:** does the adapter actually support that node/operator?
4. **Check server:** does the schema provide substring matching rules, indexes, and ACLs?
5. **Bound results:** base/ONELEVEL/SUBTREE, max count, timeout, paging.
6. **Test injection:** input containing `*` must remain literal data when required.
7. **Decide:** supported and tests pass → use it; unknown/unsupported → switch to `LdapTemplate` with supported logic or return a business error.

Never load all of `ou=people` into memory just to emulate regex or substring matching when unauthorized. A clear "unsupported filter" error is far safer than running a broad scan silently.

## 18. Practice Exercise and Self-Check Questions

A team has Spring Boot + Spring Data LDAP + Querydsl in their build but **has not yet verified an executor** that translates Querydsl predicates to LDAP. The directory has entries under `ou=people,dc=example,dc=org`. The API must find **(sn=Nguyen OR givenName=An) AND has mail AND NOT mail=blocked@example.org**.

Answer the questions:

1. Why does a compiling `BooleanExpression` not guarantee Spring Data LDAP supports Querydsl?
2. Write the fully parenthesized LDAP filter for the required expression.
3. Which entries would you use to test the difference between `(A OR B) AND C` and `A OR (B AND C)`?
4. Why is `(!(mail=blocked@example.org))` insufficient when email presence is mandatory?
5. Which artifacts/versions must be verified before choosing `QuerydslPredicateExecutor`?
6. Without a translator, which `LdapTemplate` approach expresses AND/OR/NOT clearly?
7. Why cannot `regex`, `JOIN`, or `containsIgnoreCase` be inferred from Querydsl Core as supported on LDAP?
8. What must the escaping test for `Nguyen*)(uid=*)` prove?
9. If the LDAP server returns a size-limit error or insufficient permissions, may the system treat that as "no data found"?
10. After a version upgrade, which results and metrics must be compared?

**Guided answer:** the correct syntax is `(&(|(sn=Nguyen)(givenName=An))(mail=*)(!(mail=blocked@example.org)))`. Confirm Querydsl support only when a real executor exists and passes tests on an LDAP server. Otherwise, use `LdapTemplate` + `AndFilter`/`OrFilter`/`NotFilter`/`PresentFilter`/`EqualsFilter`; fix base/scope and ACLs. Unsupported operators must be rejected, never silently dropped.

## 19. Checklist and Summary

Before signing off on Querydsl capabilities for a Spring Data LDAP application:

- [ ] Distinguished **Querydsl AST**, **Spring Data LDAP repository/adapter**, and **directory server**.
- [ ] Verified actual versions of Spring Boot, Spring Data LDAP, Spring LDAP Core, Commons, and Querydsl Core/APT.
- [ ] Obtained proof that the LDAP repository factory/executor supports predicates if used.
- [ ] Maintained a capability matrix per operator with SUPPORTED/UNSUPPORTED/UNKNOWN status.
- [ ] Tested property→attribute mapping, filter escaping, AND/OR/NOT, null/presence, and multi-valued attributes.
- [ ] Checked base DN, scope, objectClass/schema, matching rules, ACLs, and TLS.
- [ ] Unsupported predicates **fail fast**—never silently dropped, never full-scanned and filtered client-side.
- [ ] Provided a fallback via `LdapTemplate`/filter builders with explicit semantics.
- [ ] Tested paging/sorting/size limits and performance when applicable.
- [ ] Added integration tests on a compatible directory/test server and regression tests after upgrades.

### Technical References to Verify by Version

- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/).
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/).
- [Spring Data Commons Reference](https://docs.spring.io/spring-data/commons/reference/).
- [Querydsl](https://querydsl.com/).
- [RFC 4515 – LDAP String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515).
- [RFC 4511 – LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511).

**Conclusion:** the key limitation of Querydsl in Spring Data LDAP is **whether Java expressions accurately translate to LDAP filters under your specific library version combination**, not merely whether operators exist in Querydsl Core. Verify the translator, repository integration, schema/matching rules, and directory permission boundaries. When proof is lacking, use `LdapTemplate` and safe filter builders, keep base/scope/ACLs fixed, and test directly against the server.
