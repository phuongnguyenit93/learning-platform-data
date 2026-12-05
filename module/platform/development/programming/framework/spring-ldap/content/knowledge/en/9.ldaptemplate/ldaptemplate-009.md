# Callback APIs When Lower-Level Control Is Needed

**`LdapTemplate`** is the central component of **Spring LDAP** for working with an LDAP directory without repeating the boilerplate of acquiring a `DirContext`, handling JNDI exceptions, and closing resources. Common operations such as `search`, `lookup`, `bind`, `modifyAttributes`, or `unbind` already have high-level APIs. However, certain scenarios require using JNDI features directly, managing search result iteration in detail, or performing multiple steps on the **same context**. In those cases, `LdapTemplate`'s **callback APIs** let application code drop to a lower level while still leveraging the template's context management.

This lesson belongs to the **LdapTemplate** chapter in the **SPRING_LDAP** module. Learners will distinguish callbacks used for **mapping data** from callbacks used for **executing JNDI operations**, practice `executeReadOnly` and `executeReadWrite`, manage `NamingEnumeration`, understand limitations regarding transactions, access permissions, and connection lifecycles, and test on a test LDAP server. These principles also help when deciding whether to use `LdapClient` or LDAP ODM instead of writing raw JNDI calls.

> **Key idea:** Drop to low-level callback APIs only when high-level APIs do not meet your requirements. Inside a callback, application code gains more control over JNDI operations, yet assumes responsibility for data, scope, closing secondary resources, and interpreting results.

## 1. Why Does Spring LDAP Provide `LdapTemplate`?

A direct JNDI snippet usually has to perform many steps:

1. Acquire a `DirContext` or `LdapContext` with the right URL, base DN, and identity.
2. Call `search`, `lookup`, `modifyAttributes`, or another operation.
3. Read `Attributes` and convert them into business objects.
4. Handle `NamingException` from JNDI.
5. Close `NamingEnumeration` and `DirContext` to avoid connection leaks.

Repeating these steps across multiple DAO classes makes code prone to missing `finally` blocks, mixing relative/absolute DNs, inconsistent error handling, or resource leaks.

`LdapTemplate` centralizes resource management and translates JNDI errors into Spring's LDAP data access exception hierarchy. Developers focus on the operation and data to read. A typical search request can be expressed as:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class EmployeeSearch {
    private final LdapTemplate ldapTemplate;

    public EmployeeSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> searchUids(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .attributes("uid")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("uid").get());
    }
}
~~~

This example assumes `ContextSource` already sets base `dc=example,dc=org`, so `ou=people` is a **relative name**. The filter is built with the query builder to escape the `uid` value instead of concatenating user data directly into an LDAP string. In production code, validate empty inputs, missing attributes, uniqueness, read permissions, and exceptions.

In this case, manual `DirContext` handling is **unnecessary**. Dropping to a lower level only makes code longer when high-level APIs already solve the problem.

## 2. Three Levels of Working with `LdapTemplate`

From higher abstraction down to lower levels:

| Level | Typical APIs | Level of Control | Application Code Responsibility |
| --- | --- | --- | --- |
| **Built-in operations** | `lookup`, `search`, `bind`, `modifyAttributes`, `unbind` | Choose DN, filter, scope, and data | Authentication/authorization, mappers, validation |
| **Mapping / result-processing callbacks** | `AttributesMapper`, `ContextMapper`, search result handlers | Decide how to read each entry | Handling attributes, data types, missing values |
| **Context execution callbacks** | `ContextExecutor` via `executeReadOnly` / `executeReadWrite` | Direct access to `DirContext` and JNDI APIs | Managing enumerations, detailed operations, state, and errors |

**The word "callback" does not mean every callback grants full JNDI access.** An `AttributesMapper` is only invoked to turn `Attributes` into a Java result. To operate directly on `DirContext`, use the low-level context-execution group.

### 2.1. `AttributesMapper` and `ContextMapper`

Two commonly used mappers:

- **`AttributesMapper<T>`:** receives an entry's `Attributes` and returns an object of type `T`. Best when you only need to read attributes.
- **`ContextMapper<T>`:** receives the context object supplied by the mapping API (typically usable as `DirContextOperations`) and returns `T`. Best when you need name/context details beyond basic attributes.

Example of a safe mapper when the `mail` attribute is optional:

~~~java
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;

public final class EmployeeMailMapper implements AttributesMapper<String> {
    @Override
    public String mapFromAttributes(Attributes attrs)
            throws javax.naming.NamingException {
        Attribute mail = attrs.get("mail");
        if (mail == null || mail.size() == 0) {
            return null; // The service layer must define a policy for this case.
        }
        return String.valueOf(mail.get());
    }
}
~~~

A mapper should not issue additional heavy searches during each mapping invocation, as that easily creates an **N+1 LDAP queries** problem and increases latency. When a single query already returns sufficient data, map the needed attributes right away.

### 2.2. When to Use Low-Level Callbacks?

Appropriate scenarios include:

- Needing to invoke a `DirContext.search` or `DirContext.getAttributes` overload that built-in APIs cannot easily express.
- Needing fine-grained control over reading a `NamingEnumeration`, processing metadata, and ensuring the enumeration closes properly.
- Performing multiple JNDI operations **on the same context** instead of acquiring a context per call.
- Interacting with JNDI controls or LDAP provider-specific features; when using LDAP request/response controls, `LdapContext` may be required and provider support must be verified.
- Writing a local adapter for legacy APIs that already accept a `DirContext`.

Before using a low-level callback, check whether an overload on `LdapTemplate`, `LdapQueryBuilder`, `LdapClient`, or `DirContextProcessor` already solves the task more safely and concisely. **Low-level APIs are an intentional choice, not the default for every DAO.**

## 3. `ContextExecutor`: Entry Point for Low-Level Callbacks

`ContextExecutor<T>` represents work executed when `LdapTemplate` supplies a `DirContext`. Two commonly used methods are:

- **`executeReadOnly(...)`:** runs the callback with a context acquired via the read-only operation path.
- **`executeReadWrite(...)`:** runs the callback with a context acquired via the read-write operation path.

Conceptual example:

~~~java
String result = ldapTemplate.executeReadOnly(ctx -> {
    // ctx is the DirContext supplied to the callback by LdapTemplate.
    // Specific JNDI operations may throw NamingException.
    return ctx.getNameInNamespace();
});
~~~

Inside the callback, code can invoke JNDI methods and return a Java value. `LdapTemplate` handles acquiring and closing the context over the call's lifecycle, and translates many JNDI exceptions per Spring LDAP conventions.

**Do not call `ctx.close()` inside the callback** when the context is managed by `LdapTemplate`. Closing the context yourself can break subsequent steps inside the callback or interfere with how the template manages resources. However, **secondary resources** opened by the callback itself, such as `NamingEnumeration`, must still be closed by the callback.

### 3.1. Context Lifecycle

~~~mermaid
sequenceDiagram
    participant S as Service
    participant T as LdapTemplate
    participant C as DirContext
    participant L as LDAP server
    S->>T: executeReadOnly(callback)
    T->>C: Acquire context from ContextSource
    T->>S: Invoke callback with ctx
    S->>C: ctx.getAttributes(...)
    C->>L: LDAP request over appropriate connection
    L-->>C: Attributes or LDAP error
    C-->>S: JNDI result
    S-->>T: Value returned by callback
    T->>C: Release context managed by template
    T-->>S: Value or translated exception
~~~

This diagram illustrates the **conceptual synchronous execution flow**; it does not imply every provider opens a new TCP socket per callback. When pooling is enabled, a context may borrow an existing connection.

**Three limits to remember:**

1. The supplied context's lifecycle is scoped to the callback invocation. Never store it in a field, return it from the callback for later use, or pass it to another thread.
2. Sharing the same context does not mean operations inside it are **wrapped in an LDAP transaction**. Standard LDAP does not guarantee rolling back multiple operations when a later step fails.
3. Actual read/write permissions are governed by the **bind identity and server ACLs**. The name `executeReadOnly` is not a security boundary replacing ACLs.

## 4. Example Reading Attributes with `executeReadOnly`

Suppose the application has an `LdapContextSource` with base `dc=example,dc=org` and needs to read `mail` for a user with a known `uid`. We build the DN using `LdapNameBuilder` and read `Attributes` directly:

~~~java
import java.util.Optional;
import javax.naming.Name;
import javax.naming.NameNotFoundException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class EmployeeMailReader {
    private final LdapTemplate template;

    public EmployeeMailReader(LdapTemplate template) {
        this.template = template;
    }

    public Optional<String> findMail(String uid) {
        if (uid == null || !uid.matches("[a-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        return template.executeReadOnly(ctx -> {
            try {
                Attributes attrs = ctx.getAttributes(
                        dn, new String[] {"mail"});
                Attribute mail = attrs.get("mail");
                if (mail == null || mail.size() == 0) {
                    return Optional.empty();
                }
                return Optional.of(String.valueOf(mail.get()));
            } catch (NameNotFoundException notFound) {
                return Optional.empty();
            }
        });
    }
}
~~~

This code does several important things:

- **Builds the DN from components:** avoids concatenating `"uid=" + uid` into a DN prone to escaping bugs.
- **Uses a relative name:** with the current base, `uid=linh,ou=people` is the right DN, without repeating `dc=example,dc=org`.
- **Requests only `mail`:** reduces returned data and specifically avoids accidentally fetching unused attributes.
- **Distinguishes non-existence from infrastructure errors:** catches only `javax.naming.NameNotFoundException`; network, TLS, and permission errors must not become `Optional.empty()`.
- **Does not close `ctx`:** the template manages context lifecycle.

The regex in the example is an **illustrative business rule**, not an LDAP syntax limit. A directory with Unicode or different `uid` formats will require dedicated validation. If `mail` is a multivalued attribute, design a DTO and selection rule rather than blindly using only the first `mail.get()`.

### 4.1. Why Not Use Regular `ldapTemplate.lookup`?

For the simple `mail` lookup example, `ldapTemplate.lookup(dn, mapper)` or an overload allowing attribute selection is usually **more concise**. The callback snippet here serves to illustrate the mechanism; it becomes valuable when the application must use a specific JNDI overload or combine multiple operations on one context. Do not replace all mappers with `executeReadOnly` just because callbacks "look flexible".

## 5. Using `DirContext.search` When Manual Enumeration Handling Is Needed

A JNDI search typically returns **`NamingEnumeration<SearchResult>`**. A low-level callback can read each element itself, yet that brings responsibility for **closing the enumeration**, enforcing limits, and handling exceptions thrown during iteration.

Example finding up to 20 entries by exact `uid`:

~~~java
import java.util.ArrayList;
import java.util.List;

import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

public final class JndiEmployeeSearch {
    private final LdapTemplate template;

    public JndiEmployeeSearch(LdapTemplate template) {
        this.template = template;
    }

    public List<String> findUids(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }

        AndFilter filter = new AndFilter();
        filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
        filter.and(new EqualsFilter("uid", uid));

        return template.executeReadOnly(ctx -> {
            SearchControls controls = new SearchControls();
            controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
            controls.setReturningAttributes(new String[] {"uid"});
            controls.setCountLimit(20L);
            controls.setTimeLimit(2000); // JNDI: milliseconds.

            NamingEnumeration<SearchResult> results =
                    ctx.search("ou=people", filter.encode(), controls);
            try {
                List<String> values = new ArrayList<>();
                while (results.hasMore()) {
                    SearchResult entry = results.next();
                    Attributes attrs = entry.getAttributes();
                    Attribute attribute = attrs.get("uid");
                    if (attribute != null && attribute.size() > 0) {
                        values.add(String.valueOf(attribute.get()));
                    }
                }
                return values;
            } finally {
                results.close();
            }
        });
    }
}
~~~

In this code:

1. `EqualsFilter` encodes `uid` as a **literal value**, preventing input containing `*` or parentheses from altering the filter.
2. `SearchControls.ONELEVEL_SCOPE` searches only direct children of `ou=people`.
3. `setReturningAttributes` restricts requested attributes.
4. `setCountLimit(20)` asks the server to cap returned entries; it is **different** from slicing a `List` after searching.
5. `setTimeLimit(2000)` uses **milliseconds in the JNDI API**, unlike the LDAP protocol-level `timeLimit` field measured in seconds.
6. `results.close()` sits in `finally` to close the enumeration even if `hasMore` or mapping throws an error.

If `ctx.search(...)` throws an exception before returning an enumeration, the enumeration's `finally` block does not run because no enumeration was created. The context is still cleaned up by the template over the callback's lifecycle.

**Never return `NamingEnumeration` out of the callback.** Once the callback finishes, `LdapTemplate` may release the underlying context that the enumeration depends on. Iterate and map results **inside the callback**, then return DTOs or standalone Java data.

### 5.1. What the Example Does Not Guarantee

- Results truncated by server limits or timeouts may be **incomplete**, sometimes returning a few entries before throwing an exception.
- LDAP searches do not guarantee a stable result ordering by default. If the application needs sorting or paging, inspect LDAP controls and server support levels.
- The server may enforce stricter limits than `setCountLimit`; do not treat exactly 20 entries as proof of the entire dataset size.
- `SearchControls` and filters do not replace LDAP ACLs; the connection account still needs actual read permissions.
- Different LDAP products have varying alias/referral behaviors and matching rules; test against the target server you plan to deploy.

In most search scenarios, `LdapTemplate.search(query, mapper)` already supports scope, filters, and count/time limits more conveniently. Retain the direct JNDI version only when granular control is genuinely required.

## 6. `executeReadWrite` and Attribute Modification Operations

When you need to call `DirContext.modifyAttributes` directly, a callback can run via `executeReadWrite`. Example updating `telephoneNumber`:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class EmployeePhoneUpdater {
    private final LdapTemplate template;

    public EmployeePhoneUpdater(LdapTemplate template) {
        this.template = template;
    }

    public void updatePhone(String uid, String phone) {
        if (uid == null || !uid.matches("[a-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
        if (phone == null || phone.isBlank()) {
            throw new IllegalArgumentException("Invalid phone");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        // The service layer must verify caller permissions before updating.
        template.executeReadWrite(ctx -> {
            ModificationItem replace = new ModificationItem(
                    DirContext.REPLACE_ATTRIBUTE,
                    new BasicAttribute("telephoneNumber", phone));

            ctx.modifyAttributes(dn, new ModificationItem[] {replace});
            return null;
        });
    }
}
~~~

Here `executeReadWrite` makes explicit that the callback requires write-capable context access. However, that permission is not granted automatically by the method name: the **LDAP account identity and server ACLs decide** whether the operation is allowed.

**Consider using the high-level API instead:** for a simple `modifyAttributes` operation, `ldapTemplate.modifyAttributes(dn, modifications)` is usually easier to read and carries less responsibility. Direct callbacks make sense when integrating extra JNDI calls not covered by high-level overloads.

### 6.1. Multiple Operations on One Context Do Not Equal a Transaction

Consider a two-step workflow:

~~~java
template.executeReadWrite(ctx -> {
    ctx.modifyAttributes(employeeDn, firstChange);
    ctx.modifyAttributes(groupDn, secondChange);
    return null;
});
~~~

Even though they use the **same `DirContext`**, these are still **two separate LDAP requests**. If updating the employee succeeds while updating the group fails, the first operation **does not roll back automatically**. Some LDAP servers offer extensions for transactions or concurrency control at their own layer, yet that is not a default property of `LdapTemplate` callbacks and must never be assumed.

If business logic demands consistency, adopt appropriate solutions such as designs independent of multi-entry updates, explicitly managed compensating actions, single-entry operations, or server-specific extensions that are supported and tested.

### 6.2. Avoiding Dangerous Mistakes in Write Callbacks

- **Never accept arbitrary DNs from HTTP requests** and pass them into `unbind` or `modifyAttributes`. Construct DNs from business identifiers and restrict them to the intended OU.
- **Never use an overly privileged bind account** just to "make the write callback work". Enforce least privilege in server ACLs.
- **Never fall back to a non-TLS connection** when the server returns a certificate error.
- **Never treat `lookup` before `modify` as a data lock**; the entry can change between the two calls.
- **Never perform long-running non-LDAP I/O inside a callback**, as that can hold the context/connection for too long.
- **Never share a context across threads** or store it in a cache.
- **Never log credentials or full sensitive attributes** when handling exceptions.

## 7. Error Handling: JNDI and Spring LDAP

At the JNDI layer, operations typically throw `javax.naming.NamingException` or subclasses such as `NameNotFoundException`, `AuthenticationException`, `CommunicationException`, and `NoPermissionException`. When a callback runs under `LdapTemplate`, many errors are translated into Spring's LDAP data access exception hierarchy.

Guidelines:

| Situation | Appropriate Response |
| --- | --- |
| DN does not exist in an optional read | May return `Optional.empty()` if that specific error type is verified |
| Insufficient read permissions | Return permission error; never pretend "not found" in internal systems |
| Service account bind failed | Report dependency configuration/auth error; monitor |
| Connection loss or TLS failure | Classify as infrastructure error, with appropriate timeouts and retry policy |
| `sizeLimitExceeded` / `timeLimitExceeded` | Do not treat partial results as complete data |
| Unhandled alias/referral | Distinguish incomplete results from a valid empty match list |
| Schema or attribute type mismatch | Report data or schema compatibility error; never cast arbitrarily |

**Never catch every `RuntimeException` in a DAO and return `List.of()`.** Doing so prevents the application from knowing why an employee was not found: genuinely missing data, insufficient permissions, or an LDAP outage.

Inside a read callback, catch a specific JNDI exception **only when business logic has a valid handling path for it**. Let unhandled exceptions propagate for template translation, then classify them at the service/controller boundary. For audits or metrics, record only error categories and non-sensitive details, keeping passwords and personal data out of public logs.

## 8. Callbacks and LDAP Controls: How Low Should You Go?

Certain advanced LDAP features use **request/response controls**, such as paging (*Simple Paged Results Control*), server-side sorting, or LDAP vendor extensions. Implementing these at the JNDI layer may require `LdapContext` rather than plain `DirContext`, as well as managing control lifecycles and cookies across pages.

However, before writing a callback and casting the context:

- Check whether your Spring LDAP version already provides `DirContextProcessor`, paging processors, or convenience APIs.
- Verify the server supports the desired control; different LDAP servers and proxies vary.
- Account for pooling behavior, context borrowing, and page/time limits.
- When handling paging cookies, ensure each iteration supplies the right cookie and terminates cleanly; never accumulate millions of entries unboundedly.
- For referrals, never automatically forward credentials to untrusted external endpoints.

**Never cast `DirContext` to `LdapContext` just because an online snippet does**, as that can fail if the context wrapper or provider does not support the expected type. Prefer Spring LDAP APIs designed for controls; if low-level JNDI is truly necessary, run integration tests against the exact provider.

### 8.1. Choosing the API Layer with a Decision Rule

~~~mermaid
flowchart TD
    A["LDAP access requirement"] --> B{"Do high-level APIs meet the need?"}
    B -- "Yes" --> C["LdapTemplate lookup/search/modify or LdapClient"]
    B -- "No" --> D{"Only need entry mapping?"}
    D -- "Yes" --> E["AttributesMapper / ContextMapper"]
    D -- "No" --> F{"Does Spring provide a suitable overload or processor?"}
    F -- "Yes" --> G["Use specialized Spring API"]
    F -- "No" --> H["ContextExecutor + JNDI"]
    H --> I["Release enumerations, handle errors, run integration tests"]
~~~

Choose the lowest-level API **sufficient to implement the needed feature**, not the lowest-level API accessible.

## 9. Testing Callbacks and Real Connections

For callbacks, unit tests and integration tests verify different things:

- **Unit tests:** verify validation, DN/filter construction, mapper handling of missing attributes, and exception branching.
- **Integration tests:** confirm the supplied `DirContext` has the right base, the LDAP server applies expected schemas/matching rules, ACLs are enforced, TLS is verified, resources close cleanly on errors, and search limits take effect.

Example test LDAP data (assuming `dc=example,dc=org` and `ou=people` entries already exist):

~~~ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
telephoneNumber: +84123456789

dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Tran
sn: Tran
~~~

| Case | Operation / Condition | Expected |
| --- | --- | --- |
| 1 | `executeReadOnly` reads Linh's mail | Returns exact email address |
| 2 | `executeReadOnly` reads Mai's mail | Returns `Optional.empty()` per policy because attribute is absent |
| 3 | Lookup non-existent UID | Translates only not-found error into empty result |
| 4 | Account lacks OU read permission | Returns permission error, not false empty result |
| 5 | `executeReadOnly` uses `DirContext.search` | Results match filter, scope, and base |
| 6 | Enumeration fails during iteration | `finally` still closes enumeration |
| 7 | `executeReadWrite` updates phone number | Updates target entry if ACLs allow |
| 8 | `executeReadWrite` lacks write permission | Server rejects, does not mark success |
| 9 | Two sequential modify calls, second fails | Does not assume automatic rollback of first call |
| 10 | Wrong base DN or duplicated base suffix | Query fails with clear reason |
| 11 | Input contains `*`, `(`, `)` | Filter builder keeps input literal, no query expansion |
| 12 | TLS or LDAP server unreachable | Classified as network error, not "no entry" |

When unit testing callbacks, you can mock `DirContext` to verify calls to `getAttributes`, `search`, or `modifyAttributes`, along with closing `NamingEnumeration`. Yet **mocks do not prove ACLs, TLS, schemas, or JNDI provider behavior are right**; those factors must be tested against a real server or a faithfully configured integration environment.

### 9.1. Practice Exercise

**Problem:** Build a service that retrieves two details for an employee by `uid`: `mail` and `telephoneNumber`. If the entry lacks `telephoneNumber`, return a "not declared" state rather than substituting an empty string. Search only under `ou=people`, cap results at a sensible count limit, and set a timeout.

**Requirements:**

1. Write Solution A using `LdapTemplate.lookup` and a mapper.
2. Write Solution B using `executeReadOnly` and `ctx.getAttributes(dn, attributeIds)`.
3. Compare both solutions on: lines of code, context lifecycle management, exception clarity, and extensibility.
4. Build a JNDI search with `SearchControls`, close `NamingEnumeration` in `finally`, and test inputs containing special filter characters.
5. Try updating `telephoneNumber` on the test LDAP server via `executeReadWrite`, then test with an account lacking write permissions.

**Expected Conclusion:** For reading two attributes at a specific DN, standard `lookup` is usually the better choice. `executeReadOnly` is worth using only when you need direct control over JNDI operations or capabilities not covered by high-level APIs.

## 10. Mistakes to Avoid

1. **"Callbacks let you bypass ACLs."** No. The bind identity and LDAP server still enforce read/write permissions.
2. **"`executeReadOnly` always blocks every write command."** Do not treat API method names as security walls; enforce real ACLs.
3. **"Sharing one context makes all modifications transactional."** No. Standard LDAP does not automatically roll back independent operations.
4. **"No need to close `NamingEnumeration` because the template closes the context."** Wrong; callbacks should close resources they open themselves inside `finally`.
5. **"You can return `DirContext` from a callback for later use."** No. The context is managed by the template for the duration of the call.
6. **"Concatenating input into a filter before calling `ctx.search` is safe thanks to Spring."** No. When constructing raw filters yourself, use builders or proper escaping.
7. **"Receiving results before an exception means the search is complete."** No. Limits, timeouts, or referrals can yield incomplete data.
8. **"Lower-level callbacks are always better."** No. Lower levels add code and responsibility; use them only for concrete needs.

## 11. Self-Assessment Questions

**Question 1.** When you only need `cn` and `mail` from a known DN, should you use `lookup` with a mapper or `executeReadOnly`?

**Answer:** Usually prefer `lookup` with a mapper because it is concise, clear, and the template already manages the context. Low-level callbacks fit when special JNDI capabilities are required.

**Question 2.** What does `ContextExecutor` enable?

**Answer:** Executing JNDI logic using a `DirContext` supplied and managed by `LdapTemplate` through methods such as `executeReadOnly` / `executeReadWrite`.

**Question 3.** Should a callback call `ctx.close()`?

**Answer:** No, when the context is managed by `LdapTemplate`. However, the callback must close any `NamingEnumeration` it opens using `finally`.

**Question 4.** Does running two sequential `modifyAttributes` calls inside `executeReadWrite` guarantee both succeed or both roll back together?

**Answer:** No. They remain separate LDAP operations; consistency policies and error handling must be designed at the business layer.

**Question 5.** Can you use `executeReadOnly` to skip escaping filter values from HTTP requests?

**Answer:** No. JNDI still parses filter expressions according to LDAP syntax. Use `EqualsFilter`, `LdapQueryBuilder`, or safe escaping to keep inputs literal.

**Question 6.** Why shouldn't `ctx.search("ou=people", ...)` include `dc=example,dc=org` in the sample configuration?

**Answer:** Because `ContextSource` already sets base `dc=example,dc=org`; names used within the context are resolved relative to that base to avoid duplicating suffixes.

**Question 7.** Can a callback prove the application successfully authenticated a user merely by finding their entry?

**Answer:** No. Search/lookup only queries data; authentication requires bind or a dedicated IdP, followed by authorization.

**Summary:** Leverage `LdapTemplate` to manage context lifecycles, choose mappers or high-level APIs whenever possible, and reserve `ContextExecutor` for low-level JNDI requirements with clear justification. Inside callbacks, never retain contexts beyond the call, close enumerations, construct DNs/filters safely, classify errors, and always maintain TLS, ACLs, and integration tests.
