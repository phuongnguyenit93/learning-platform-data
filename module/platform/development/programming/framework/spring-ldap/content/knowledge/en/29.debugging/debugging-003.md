# Isolating Failures in ContextSource, Template, or Mapper in Spring LDAP

An `LdapTemplate.search(...)` call can fail because it cannot connect to the LDAP server, because the query targets the wrong scope, or because the code converting entries to Java objects breaks. All three situations can sometimes appear at the service layer as "user not found", yet their fixes are completely different.

In Spring LDAP, you can picture the path of a query as follows:

```mermaid
flowchart LR
    A[Service invokes search] --> B[ContextSource<br/>URL, TLS, bind, base]
    B --> C[LdapTemplate / LdapClient<br/>DN, filter, scope, controls]
    C --> D[LDAP server<br/>entries and attributes]
    D --> E[AttributesMapper / ContextMapper / ODM]
    E --> F[Returned Java objects]
```

The goal when debugging is to identify the **earliest stage that is not working properly**. Do not change connection configuration, filters, and mappers all at once: doing so makes it hard to know the true root cause of the issue.

## 1. Using Symptoms to Choose the Layer to Inspect

| Stage | Primary Responsibility | Common Failure Symptoms | What Must Be Proven |
|---|---|---|---|
| **`ContextSource`** | Provides `DirContext` with URL, authentication, base DN, and connection config | Cannot connect, TLS errors, bind failure, intermittent connections | Whether the application can create a context and perform a minimal LDAP operation under the right identity. |
| **`LdapTemplate` / `LdapClient`** | Sends LDAP operations with base, filter, scope, and search controls | Entry not found, wrong filter, wrong branch, or search limits | Whether a simple query finds the right entry before any business mapping runs. |
| **`AttributesMapper` / `ContextMapper` / ODM** | Converts LDAP attributes or context into Java DTOs/entities | `NullPointerException`, wrong types, missing fields, incorrect mapped values | Whether the same entry's actually returned attributes can be read and converted. |
| **Post-search logic** | Filtering, sorting, combining, or permission checks in the application | LDAP returns entries, but the service returns an empty list | Whether a post-mapper processing step drops the results. |

**Key distinction:** `ContextSource` working does not mean the filter is right; `LdapTemplate` returning entries does not mean the mapper is right; and a working mapper does not guarantee the service preserves the results.

The examples throughout this lesson use a hypothetical directory tree:

```text
dc=example,dc=com
├── ou=people
│   ├── uid=lan
│   └── ou=partners
│       └── uid=minh
└── ou=system
    └── uid=reader
```

Suppose `ContextSource.base = dc=example,dc=com`, the bind account is `uid=reader,ou=system,dc=example,dc=com`, and we want to find `uid=lan` under `ou=people`. The names and accounts are illustrative only; use a test server and securely provisioned credentials.

## 2. Preparing a Repeatable Check

Before making changes, record diagnostic information in a redacted form:

- `operationId`: a fixed business operation code, e.g., `directory.findPersonByUid`.
- `connectionId`: a controlled connection configuration identifier; do not log URLs containing credentials.
- `baseId` and the **effective base DN** verified from configuration; avoid putting user DNs into logs.
- `filterId`, `scope`, time limits, and result count limits.
- `resultCount` or `outcome`, execution duration, and a **normalized error code**.
- A system-generated `traceId`, used to correlate steps of a single query.

Do not print raw `uid`, filters containing real values, bind passwords, personal entry DNs, or entire `Attributes` objects to logs. When comparing two runs, hold the server, bind identity, base, scope, and test filter constant; change only **one variable**.

The initial checklist can be followed independently in order:

```mermaid
flowchart TD
    S[Query fails] --> A{Can create context and read base?}
    A -->|No| B[Check URL, TLS, bind, base, ACL]
    A -->|Yes| C{Search with minimal mapper returns entries?}
    C -->|No| D[Check relative base, filter, scope, limits, ACL]
    C -->|Yes| E{Does business mapper handle the entry?}
    E -->|No| F[Check returned attributes, types, DN mapping, and ODM]
    E -->|Yes| G[Check post-mapper processing or differing input data]
```

A "Yes" answer only proves that specific check; it does not automatically confirm all permissions, all entries, or all other queries.

## 3. Checking `ContextSource`: Connection, Bind, and Base

`ContextSource` manages how the application obtains an LDAP context. With `LdapContextSource`, the values to verify against the **running** configuration include:

| Setting | Meaning When Debugging |
|---|---|
| `url`/`urls` | Correct hostname, port, and LDAP environment; whether `ldap://`/`ldaps://` matches the server. |
| `base` | Relative root DN for operations via `LdapTemplate`; a wrong base can cause `No such object`. |
| `userDn` and bind credentials | Whether the application account authenticates successfully and has search/read permissions. |
| TLS/StartTLS and truststore | Check certificate validation, hostname, trusted CAs, and TLS policy. |
| Timeouts, referrals, pooling | Hung connections, unhandled referrals, or stale contexts can cause intermittent failures. |

Minimal verification example, using the actual `ContextSource` injected into the application:

```java
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

public final class LdapConnectionProbe {
    private final ContextSource contextSource;

    public LdapConnectionProbe(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public void verifyConfiguredBase() throws NamingException {
        DirContext context = contextSource.getReadOnlyContext();
        try {
            // Attempt an actual LDAP operation to check whether the base is readable.
            context.getAttributes("", new String[] {"objectClass"});
        } finally {
            context.close();
        }
    }
}
```

This check verifies more than Spring creating the bean successfully: it forces the context to execute an operation on the entry corresponding to the configured base. However, **do not conclude "connection broken" solely from a failed base read**. If the account is not permitted to view the base entry, the read may be denied even though networking and bind succeeded. Separate outcomes into "cannot obtain context", "obtained context but cannot read base", and "base read succeeded".

Analyzing failures by when they occur:

1. Cannot obtain context: check DNS, URL, port, firewall, TLS, and bind; compare with a standalone LDAP client.
2. Obtained context but `getAttributes` fails: check base DN, ACLs, directory/referral state, and read permissions.
3. Connection sometimes succeeds, sometimes fails: measure timeouts, which server was picked from the URLs list, network state, and pooling; avoid assuming every request uses the same server or context.

Messages such as `AuthenticationException`, `CommunicationException`, SSL handshake errors, or `NameNotFoundException` may appear as exceptions translated/wrapped by Spring LDAP. Inspect the **exception type and root cause**, but do not put messages that could contain credentials, DNs, or filters into public logs.

## 4. Checking `LdapTemplate`: Minimal Search Without Business Mapper

Once the context can execute an appropriate operation, test the **exact LDAP query** with a very simple mapper. The mapper below only returns `Boolean.TRUE` for each entry found by the server; it does not access `uid`, `cn`, or construct business objects.

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class LdapSearchProbe {
    private final LdapTemplate ldapTemplate;

    public LdapSearchProbe(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public int countMatches(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .where("uid").is(uid);

        List<Boolean> matches = ldapTemplate.search(
                query,
                (AttributesMapper<Boolean>) attributes -> Boolean.TRUE);

        return matches.size();
    }
}
```

Here `uid` is passed to `LdapQueryBuilder` via the `is` operator so it is escaped as a **filter value**. The `LdapQueryBuilder.searchScope(...)` method takes the `SearchScope` enum (e.g., `SearchScope.ONELEVEL`); a different `LdapTemplate.search(..., int searchScope, ...)` overload takes JNDI's `SearchControls.ONELEVEL_SCOPE` constant. The code does not print `uid` or the query to logs. If it returns a count greater than 0, you have evidence that **base + scope + filter + search permission** found entries under the test conditions. If it still returns 0, the business attribute-mapping code is **not yet the primary suspect**, because the minimal mapper depends on no fields.

Important questions to check in the search layer:

- **What is the effective base DN?** If `ContextSource.base` is already `dc=example,dc=com`, then `.base("ou=people")` searches under `ou=people,dc=example,dc=com`. Do not duplicate the full DN suffix in the relative parameter.
- **Does the scope reach the right depth?** `ONELEVEL_SCOPE` only considers direct child entries; `uid=minh` under `ou=partners` requires `SUBTREE_SCOPE` or changing the base to `ou=partners,ou=people`.
- **Does the filter match the data and schema?** Avoid assuming every entry has `uid`; verify `objectClass` and actual attributes on the server.
- **Are limits truncating results?** Review `SearchControls`/`LdapQuery` for size/time limits, requested attributes, and referral handling.
- **Is there a permission failure at search time?** Being able to bind does not guarantee permission to search that branch; ACLs can cause empty results or errors depending on the server.

To test outside Spring against a **test server**, use the same bind identity and full DN with `ldapsearch`:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.com:636 \
  -D "uid=reader,ou=system,dc=example,dc=com" -W \
  -b "ou=people,dc=example,dc=com" \
  -s one "(uid=lan)" dn
```

`-W` prompts for the password separately, avoiding putting secrets in the command line; TLS requires valid certificate verification. `-b` in `ldapsearch` in the example is the **full DN**, whereas `.base("ou=people")` in Spring LDAP is a path relative to `ContextSource.base`.

If `ldapsearch` finds Lan while `LdapTemplate` returns 0, compare each factor one by one: actual endpoint, bind identity, effective base, filter, scope, aliases/referrals, limits, access permissions, and TLS policy. Do not conclude the mapper is broken when the minimal query still finds no entries.

## 5. Checking `AttributesMapper`: Entry Found, Wrong DTO

When the minimal search finds entries but the application throws an error or returns wrong data, bring the **business mapper** into the check. A mapper only sees the attributes that the server allows to be returned and the client requested; `attrs.get("cn")` can be `null` even when the entry exists.

```java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

record PersonRow(String uid, String displayName) {}

public final class PersonReader {
    private final LdapTemplate ldapTemplate;

    public PersonReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonRow> findByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .attributes("uid", "cn")
                .where("uid").is(uid);

        return ldapTemplate.search(
                query,
                (AttributesMapper<PersonRow>) this::mapPerson);
    }

    private PersonRow mapPerson(Attributes attrs)
            throws javax.naming.NamingException {
        Attribute uid = attrs.get("uid");
        Attribute cn = attrs.get("cn");

        if (uid == null || cn == null) {
            throw new IllegalStateException(
                    "LDAP entry missing required attributes");
        }

        return new PersonRow(
                uid.get().toString(),
                cn.get().toString());
    }
}
```

This snippet requires a Java version supporting `record` (Java 16+). Depending on the application, you can replace `record` with a POJO. Common failure points:

| Mapping Symptom | Hypothesis to Test |
|---|---|
| `attrs.get("cn") == null` | The entry lacks `cn`, an ACL hides the attribute, or `returningAttributes` excluded `cn`. |
| `get()` returns an unexpected value | Multi-valued attribute; the order and meaning of "the first value" are not always stable. |
| `ClassCastException` | The attribute is binary/a different collection type than expected, and the mapper casts it incorrectly. |
| Java field is `null` even though LDAP has data | Attribute name in the mapper is wrong or ODM mapping does not match the schema. |
| Mapper throws an exception while minimal search finds results | Bug is in entry/attribute handling or DTO assumptions; inspect the stack trace in a test environment. |
| Search returns the right list, yet service returns empty | There may be `stream().filter(...)`, pagination, or post-mapper business conditions. |

**You must compare the exact same query.** If the version using the business mapper requests a different set of attributes than the minimal version, the difference could come from `returningAttributes` or ACLs rather than mapper code. Try requesting the exact business fields (`uid`, `cn`) with a mapper that only returns `true`; if the entry is found yet `cn` is absent, check the schema and read permissions before concluding there is a Java bug.

For `ContextMapper` or **ODM**, also separate the entry retrieval step from the entity construction step. `ContextMapper` can access the entry's context and DN; ODM also involves annotation rules (such as `@Entry`, `@Attribute`, `@Id`), constructors, and data types. When ODM fails to create an entity, inspect attribute names, matching objectClass, annotations, and DN representation. Do not change connection settings or filters if the lower-level entry search already succeeded with the same parameters.

## 6. Reading Error Codes to Narrow Hypotheses

| Error / Symptom | First Suspect Area | Priority Action |
|---|---|---|
| Cannot connect / SSL handshake / timeout | `ContextSource`, network, TLS, server | Try a minimal LDAP operation and inspect certificates, URL, and timeouts. |
| LDAP **49** — `invalidCredentials` | Authentication / bind | Verify bind DN and secret provisioning mechanism; do not log passwords. |
| LDAP **32** — `noSuchObject` | Base DN or entry does not exist / is not visible | Recompute effective base; test base-scope on the right branch with an appropriate account. |
| LDAP **87** — `filterError` | Filter syntax or query construction | Use `LdapQueryBuilder`; test constant filters on synthetic data. |
| LDAP **50** — `insufficientAccessRights` | Permissions of the bind identity | Check ACLs and read permissions; do not work around it by widening scope. |
| LDAP **3/4** — time/size limit exceeded | `LdapTemplate`, server controls, result set | Narrow scope, inspect limits, and review partial result handling. |
| `PartialResultException` | Referrals or incomplete results | Compare referral handling and server configuration between the two clients. |
| Minimal query succeeds, mapper throws `NullPointerException` | `AttributesMapper`/`ContextMapper`/ODM | Check name/type/accessibility of the attributes actually received. |
| Query succeeds, mapper is right, service returns empty | Post-mapper logic | Inspect caller post-filters and business logic. |

Spring LDAP may translate JNDI exceptions into its own runtime exceptions; in some cases they are also wrapped by the service layer. Use the **cause chain** to locate the source, rather than relying solely on message strings or assuming a single LDAP result code has only one cause.

## 7. Walkthrough of Investigating a Real Bug

**Scenario:** An API returns HTTP 404 when looking up `uid=minh`. `ContextSource.base` is `dc=example,dc=com`, search base is `ou=people`, and scope is `SearchScope.ONELEVEL`.

1. Check `getReadOnlyContext()` and read an attribute of the base: succeeds with the service account. Connection/bind failure for this check is ruled out.
2. Run the minimal search with `SearchScope.ONELEVEL`: returns `0`. The application mapper has not been invoked yet, so it is not the direct cause of this failure.
3. Keep bind/filter/base unchanged, switch to `SearchScope.SUBTREE` on a test branch: returns `1`. The `uid=minh` entry resides deeper under `ou=partners`.
4. Run the business mapper with `SearchScope.SUBTREE`: returns an object, but `displayName` is wrong. Inspect the returned `cn` values and the selection rule for multi-valued attributes.
5. Keep the scope matching business requirements and fix the mapper for `cn`. Re-test step by step to separate the two independent bugs: **scope too narrow** and **unsuitable attribute mapping**.

In another case, if step 1 immediately reports a TLS error, focus on investigating the truststore, hostname, CA, and endpoint first. There is no reason to edit a mapper before directory operations can be established.

## 8. Layer-by-Layer Testing for Reproducible Bugs

| Test Level | Data | What Must Be Proven |
|---|---|---|
| **Mapper unit test** | In-memory `BasicAttributes`/`BasicAttribute` | How the mapper handles missing fields, multi-valued fields, and unexpected data types. |
| **LDAP integration test** | Test directory containing a fixed DN tree and entries | `ContextSource` can bind; `LdapTemplate` searches the right base/filter/scope; mapper receives the expected attributes. |
| **Environment config test** | Endpoints and secrets provisioned per policy | TLS/StartTLS, referrals, timeouts, and ACLs work properly with the real service account. |
| **Service test** | Known response from the LDAP layer (or test double) | No unintended post-mapper filtering or truncation occurs. |

For example, a unit test for the missing `cn` case can be completely decoupled from an LDAP server by calling the mapping function that takes `Attributes` directly:

```java
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

Attributes attrs = new BasicAttributes(true);
attrs.put(new BasicAttribute("uid", "lan"));
// Omit cn: the test should trigger the missing-attribute branch.

// mapPerson can be extracted into a dedicated mapper class for direct unit testing.
// Avoid testing this scenario by changing credentials or calling a live server.
```

With real data, restrict logging of DNs, filters, LDAP attributes, and verbatim error messages. Recording a step code (`context-probe`, `search-probe`, `mapper`), outcome, and trace ID gives enough observability while keeping sensitive data inside authorized processing paths.

## 9. Self-Check Exercise

On a test LDAP server with the hypothetical directory tree from the beginning of the lesson, perform the following experiments:

1. **Wrong endpoint:** change the endpoint in the test configuration to a port with no LDAP server. Identify which error occurs before search/mapper is called.
2. **Wrong search scope:** search for `uid=minh` with `SearchScope.ONELEVEL` at `ou=people`, then with `SearchScope.SUBTREE`. Explain why the count changes.
3. **Missing attribute:** remove `cn` from the requested attributes list or use a test entry without the optional field. Compare the `Boolean.TRUE` mapper with the business mapper requiring `cn`.
4. **Wrong base:** with `ContextSource.base = dc=example,dc=com`, accidentally pass `ou=people,dc=example,dc=com` as the relative base. Compute the effective DN and identify which check reveals the error.
5. **Post-mapper bug:** let the mapper return a valid DTO, but have the service filter it out. Record the evidence that distinguishes the service layer from LDAP.

For each scenario, record the **lowest operation that succeeds**, the **first operation that fails**, the **differing parameter**, and the **minimal fix**. This is an effective way to isolate Spring LDAP bugs without changing multiple layers at once.

> **Takeaway:** verify `ContextSource` with a minimal directory operation; verify `LdapTemplate` with a search using an attribute-independent mapper; only then test `AttributesMapper`, `ContextMapper`, or ODM. Hold data, identity, and parameters constant across checks to conclude which layer actually caused the failure.
