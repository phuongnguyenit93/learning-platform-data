# Distinguishing Mapping Errors from Search Errors

## 1. The Problem: One Search Call, Multiple Failure Modes

In **Spring LDAP**, an application can use `LdapTemplate`, `LdapClient`, or ODM (Object-Directory Mapping) to access directory entries. A call to find an employee by `uid` typically passes through two distinct stages:

1. **Search:** acquire a connection through `ContextSource`, authenticate, send the base DN/scope/filter to the LDAP server, and receive entries or directory errors.
2. **Mapping:** convert the returned entry/attributes into Java types such as `Employee`, a DTO, or an ODM entity.

When the application displays only "LDAP search failed", it is very easy to confuse an **LDAP search-side error** with an **entry-to-Java conversion error**. For example, the filter is right and the server returned an entry, yet mapping code calls `attrs.get("displayName").get()` while the entry lacks `displayName`; the result is still an exception thrown directly from the `ldapTemplate.search(...)` call.

The goal of this lesson in the **Debugging** chapter is to separate those two stages with evidence, recognize typical symptoms, and design logs, code, and tests to fix the true root cause rather than guessing at filter, schema, or TLS changes.

After this lesson, you will be able to:

- Explain the execution path of a query through `LdapContextSource`, the LDAP server, and `AttributesMapper`/`ContextMapper`/ODM.
- Distinguish **search returning an empty list**, **search throwing an exception**, and **mapping throwing an exception**.
- Use a minimal diagnostic mapper to verify whether the server returns entries before processing DTOs.
- Handle missing attributes, multi-valued attributes, type mismatches, binary values, and DN errors during mapping.
- Log by stage without exposing DNs, filter values, bind passwords, or personal data.
- Build a test matrix separating connection/query errors from mapping errors.

## 2. Two Stages Inside an LdapTemplate.search Call

~~~mermaid
sequenceDiagram
    participant S as Service
    participant T as LdapTemplate
    participant C as ContextSource
    participant D as LDAP server
    participant M as AttributesMapper
    S->>T: search(base, filter, mapper)
    T->>C: Acquire LDAP context
    C->>D: Connect / TLS / bind
    T->>D: SearchRequest
    alt Search succeeds, entry found
        D-->>T: SearchResultEntry
        T->>M: mapFromAttributes(entry.attributes)
        alt Mapping valid
            M-->>T: Java object
            T-->>S: Result list
        else Mapping throws exception
            M--xT: Conversion error
            T--xS: Exception on search call
        end
    else Search finds no entry
        D-->>T: SearchResultDone (0 entries)
        T-->>S: Empty list
    else LDAP search error
        D--xT: LDAP error / NamingException
        T--xS: Translated/wrapped exception
    end
~~~

This diagram simplifies the common path; with some JNDI providers, results are iterated via a `NamingEnumeration`, so network errors, referrals, size limits, or paging issues can also occur **while iterating results**, before or between mapper invocations. Therefore, the point where an exception is thrown in a stack trace is only partial evidence: examine the **stage that actually failed** and the cause chain.

### 2.1. Distinguishing Three Important Outcomes

| Symptom | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- |
| `search(...)` returns an empty `List` | No objects were returned under the current query and mapping mechanism | Does not prove the entry does not exist; base/scope/filter may be wrong or ACLs may hide data |
| `search(...)` throws connection, filter, or LDAP result-code error | There is an issue in the connection/LDAP request or while reading results | Cannot yet conclude the mapper is wrong |
| Mapper throws `NullPointerException`, `ClassCastException`, or conversion error | There is an issue processing an entry or its corresponding Java data | Does not mean the LDAP server failed to find the entry |

A mapper is invoked only when the search stage supplies an entry to the mapper. If no entry is processed, an error like `attrs.get("cn").get()` inside the mapper will not occur on its own. Distinguish **no entry found** from **entry present yet missing an attribute the mapper expects**.

## 3. Errors Belonging to the Search Stage

A search is not just a filter string. It depends on connectivity, bind identity, base DN, scope, aliases/referrals, schema, and server ACLs.

| Error Category | Possible Symptoms | How to Check |
| --- | --- | --- |
| DNS/connectivity, server unavailable | `CommunicationException`, `ServiceUnavailableException`, timeout | Actual endpoint, network, connection timeout, server status |
| TLS or server verification | `SSLHandshakeException`, `PKIX path building failed` in cause chain | Truststore, SAN/hostname, LDAPS/StartTLS |
| LDAP bind | `AuthenticationException`, invalid credentials code | Bind DN, credentials/secrets, authentication policy |
| Base DN does not exist | `NameNotFoundException` or corresponding LDAP result code | Absolute/relative base DN and `ContextSource#setBase` |
| Invalid filter | `InvalidSearchFilterException` or LDAP filter parsing error | Filter construction, input escaping, parentheses structure |
| Insufficient read permissions | Access-control error or query fails to see entries/attributes | Bind identity ACLs, allowed attributes and branches |
| Limits, referrals, paging | `SizeLimitExceededException`, `PartialResultException`, or incomplete results | Search scope, size/time limits, referral policy, controls |

Exception names may be types from `javax.naming` or corresponding Spring LDAP exceptions because Spring LDAP usually translates JNDI errors into its own runtime exception hierarchy. When diagnosing, inspect the **cause chain**, LDAP result code, and context fields actually available; do not map every exception name to a single cause.

### 3.1. Wrong Base DN Example

Suppose `LdapContextSource` is configured as:

~~~yaml
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: cn=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

To search for employees in the `ou=people,dc=example,dc=org` branch, `LdapQueryBuilder` can use:

~~~java
query().base("ou=people").where("uid").is(uid)
~~~

The query's base value is **relative** to `dc=example,dc=org` set on the context source. If you accidentally pass the full `ou=people,dc=example,dc=org` where the API expects a relative base, the effective search path may not match your intent depending on how the API combines DNs. Log the **allowlisted expected base DN**, inspect configuration, and use an independent LDAP tool to compare.

### 3.2. Filter Not Matching Schema Example

~~~text
(uid=dev.user)
~~~

If the LDAP server uses `sAMAccountName` or another identifier attribute instead of `uid` for this entry type, the query can return empty even though the user exists. This is a **search condition/schema** issue, not a mapping bug. An empty query can also happen because the entry sits in another branch, the search scope does not match, or the bind identity is not permitted to see the entry.

Do not conclude "server returned empty so the user does not exist" without knowing **base, filter, scope, and access permissions**.

## 4. Errors Belonging to the Mapping Stage

When LDAP returns an entry, Spring LDAP can delegate to a mapper to turn directory data into Java objects. A mapper should not assume every entry always has all attributes or identical data types.

### 4.1. AttributesMapper and Missing Attributes

Fragile example:

~~~java
import org.springframework.ldap.core.AttributesMapper;

AttributesMapper<String> mapper =
    attrs -> (String) attrs.get("displayName").get();
~~~

If `displayName` is absent, `attrs.get("displayName")` can be `null`, causing `.get()` to throw `NullPointerException`. The search may have found the entry; the bug is in the **mapper assuming the attribute always exists**.

Safer reading when `displayName` is an optional field:

~~~java
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

static String optionalString(Attributes attrs, String name)
        throws NamingException {
    Attribute attribute = attrs.get(name);
    if (attribute == null || attribute.size() == 0) {
        return null;
    }
    Object raw = attribute.get();
    if (!(raw instanceof String)) {
        throw new IllegalStateException(
            "LDAP attribute has unexpected type: " + name
        );
    }
    return (String) raw;
}
~~~

Choose a default value, allow `null`, or raise a proper error according to the **DTO contract**. Do not blindly replace every missing attribute with an empty string: that can mask serious data errors. Required fields such as identity keys should be validated and fail with safe technical messages.

### 4.2. Multi-Valued Attributes

An attribute such as `memberOf` can be **multi-valued** if provided by the server. Calling `attribute.get()` retrieves only one value (per the API), not the entire set.

~~~java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

static List<String> optionalStrings(Attributes attrs, String name)
        throws NamingException {
    Attribute attribute = attrs.get(name);
    if (attribute == null) {
        return List.of();
    }
    List<String> values = new ArrayList<>();
    NamingEnumeration<?> all = attribute.getAll();
    try {
        while (all.hasMore()) {
            Object raw = all.next();
            if (!(raw instanceof String)) {
                throw new IllegalStateException(
                    "Unexpected LDAP attribute type: " + name
                );
            }
            values.add((String) raw);
        }
    } finally {
        all.close();
    }
    return values;
}
~~~

`memberOf` is not supported with identical semantics across all LDAP servers. Some systems compute group membership from `member` or another mechanism. If the attribute is not returned, inspect **the schema and requested attributes in the search** before concluding it is a mapper bug.

### 4.3. Incompatible Data Types

LDAP attributes returned via JNDI can hold `String`, `byte[]`, or other value representations depending on the attribute, schema, and provider configuration. For example:

- `cn` and `mail` are typically handled as strings.
- `jpegPhoto` may be `byte[]`; casting directly to `String` causes `ClassCastException`.
- Timestamp, DN, or numeric attributes may require careful parsing/normalization.
- Multi-valued attributes should be mapped to collections rather than arbitrarily taking the first element.

Do not cast unchecked LDAP data directly. On type mismatch, log the **attribute name and error category** per policy rather than printing raw sensitive values.

### 4.4. ContextMapper and ODM

`AttributesMapper` primarily reads an entry's `Attributes`. `ContextMapper` can access a context representing the entry, typically via `DirContextAdapter`. This mapper is useful when manipulating DNs or directory context representations, yet it must still handle optional attributes and missing data.

With **ODM**, mapping is declared via class annotations and metadata. Typical errors include:

- The LDAP attribute in the entry is incompatible with the Java field type.
- The class declares a required field, while actual data is missing or malformed.
- DN/`@Id`, objectClass, or annotation configuration does not match the data.
- Mapping expects multi-valued data while the model declares a scalar, or vice versa.

Do not treat every ODM failure as "LDAP server search failed". The search may have completed while object instantiation, attribute conversion, or DN binding onto the model failed.

## 5. Quickly Isolating Bugs with a Minimal Diagnostic Mapper

When suspecting mapping, a useful check is to **keep the base DN and filter unchanged**, while temporarily using a mapper that reads no sensitive attributes.

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

public class DirectoryDiagnostic {
    private final LdapTemplate ldapTemplate;

    public DirectoryDiagnostic(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public int countMappedEntries(String uid) {
        LdapQuery ldapQuery =
            query().base("ou=people").where("uid").is(uid);

        // Mapper does not access uid, cn, mail, or required attributes.
        List<Boolean> entries = ldapTemplate.search(
            ldapQuery,
            (AttributesMapper<Boolean>) attributes -> Boolean.TRUE
        );
        return entries.size();
    }
}
~~~

**How to interpret the result:**

- If this check still throws an exception, investigate **connection, bind, search, referrals, limits, or result reading**; it no longer depends on regular DTO mapping logic.
- If this check returns a positive count while the original DTO mapper throws an exception with the **same base/filter and access conditions**, the root cause most likely lies in **mapping or one entry's data**.
- If this check returns `0`, no entry reached this mapper; inspect search base/filter/scope/ACLs. Do not tweak the mapper by guesswork to "fabricate" data.

This is a **diagnostic tool**, not a production solution for counting large datasets. `search(...)` can materialize all matching results, hit size/time limits, and consume resources. Use it only on lab datasets or narrowly scoped queries; never list an entire directory just to count.

If you must diagnose in production, keep filters and scopes safe, and avoid escalating bind permissions or disabling TLS to run checks.

### 5.1. Keeping Context Identical for a Fair Comparison

To confirm the mapper is the culprit, an A/B comparison should keep constant:

1. The same LDAP server/logical endpoint, `ContextSource`, and bind identity.
2. The same base DN, filter, search scope, referral policy, and related controls.
3. The same list of attributes returned by the server whenever possible; if query A requests `displayName` while query B does not, the difference can mislead.
4. The same time window and a relatively stable dataset; a rapidly changing directory can produce differing results.
5. The same Spring LDAP/JDK version when comparing against a failing environment.

Change only the **mapping step** to pinpoint the cause, avoiding simultaneous edits to filters, TLS config, and models that hide which change actually resolved the bug.

## 6. Writing Mappers That Enforce Data Contracts

Instead of relying on unchecked casts and chained `.get()` calls, a mapper should explicitly express:

- Which fields are **required** (for example, `uid`).
- Which fields are **optional** (for example, `displayName` in certain entry types).
- Which fields are **multi-valued**.
- Which fields require **binary, numeric, timestamp, or DN** conversion.
- When data is invalid, fail with the **field name and mismatch type**, without logging real values.

The Java example below builds a simple DTO from common attributes:

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class EmployeeReader {
    private final LdapTemplate template;

    public EmployeeReader(LdapTemplate template) {
        this.template = template;
    }

    public List<EmployeeView> findByUid(String uid) {
        return template.search(
            query().base("ou=people").where("uid").is(uid),
            (AttributesMapper<EmployeeView>) attrs ->
                new EmployeeView(
                    requiredString(attrs, "uid"),
                    optionalString(attrs, "displayName")
                )
        );
    }

    static String requiredString(Attributes attrs, String name)
            throws NamingException {
        String result = optionalString(attrs, name);
        if (result == null || result.isBlank()) {
            // Keep attribute name for debugging, do not log personal values.
            throw new IllegalStateException(
                "Missing required LDAP attribute: " + name
            );
        }
        return result;
    }

    static String optionalString(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        Object raw = attribute.get();
        if (!(raw instanceof String)) {
            throw new IllegalStateException(
                "Unexpected LDAP attribute type: " + name
            );
        }
        return (String) raw;
    }

    // Example uses Java 17+.
    public record EmployeeView(String uid, String displayName) {}
}
~~~

The mapper here reflects a **hypothetical contract**: `uid` must be a non-blank string, while `displayName` may be absent. If a system uses a different schema, update the contract accordingly. Java `record` requires a compatible Java version; older projects can use a regular DTO class.

The mapper throwing `IllegalStateException` can indicate directory data failing the contract. Depending on Spring LDAP layers and how errors surface, exceptions may be translated or wrapped; check the cause chain when diagnosing. Do not catch all exceptions and return empty objects, as that can distort authentication or authorization decisions.

### 6.1. Watch Out for Attributes Not Requested in Search

Some searches request only a specific subset of attributes, such as `cn` and `mail`. If the mapper requires `uid` while the search operation does not request `uid`, the result can lack that field even though the entry stores `uid`. Before blaming the data, inspect **search returning attributes** and read permissions.

If an attribute is readable yet absent from the entry, handle it per contract. If the server omits it due to ACLs, distinguish lack of read permission from missing data by testing with the same bind identity/entry in an authorized environment.

## 7. Stage-Aware Debugging Instead of Catching One Generic Exception

Diagnostic design should place **search context** near query construction and **mapping context** near attribute-to-DTO conversion.

~~~mermaid
flowchart TD
    A["Error occurs in search(...)"] --> B{"Evidence of connect/bind/TLS or LDAP result code?"}
    B -- "Yes" --> S["Investigate SEARCH / NETWORK / AUTH"]
    B -- "Unclear" --> C["Run same query with minimal mapper"]
    C --> D{"Does minimal mapper also fail?"}
    D -- "Yes" --> S
    D -- "No" --> E{"Were any entries processed?"}
    E -- "No" --> F["Check base DN, filter, scope, ACL"]
    E -- "Yes" --> M["Check MAPPING: missing attribute, types, ODM"]
    S --> R["Retry per safe policy"]
    F --> R
    M --> R
~~~

### 7.1. Logging Operation, Stage, and Cause

A useful log event can carry these fields:

~~~text
event=ldap.operation.failed
operation=SEARCH
stage=MAPPING
target=primary_directory
base_dn=ou=people,dc=example,dc=org
filter_template=(uid={value})
filter_params=[REDACTED]
mapper=EmployeeViewMapper
attribute=displayName
error_type=IllegalStateException
trace_id=9b20f1d8
~~~

This log illustrates a **hypothetical example**; record `stage=MAPPING` only when you have evidence from the throw site, instrumentation, or mapper wrapper. If you only observe `ldapTemplate.search(...)` throwing an exception without clear attribution, log `stage=UNKNOWN` rather than guessing.

Keeping **base DN and filter shape** helps link errors back to the original operation; do not log raw UIDs, emails, filter values, bind passwords, full entries, or sensitive attribute values by default. If a DN's RDN contains a personal name, mask it per policy. A trace ID links incidents across web, service, and LDAP client layers without placing user info in logs.

### 7.2. Why Stack Traces and Cause Chains Still Matter

Stack traces help locate where the failure originated:

- `javax.naming...`, JNDI search, bind, TLS, or response parsing: points toward connection/search investigation.
- A line inside an `AttributesMapper` lambda, DTO converter, ODM metadata, or `DirContextAdapter`: points toward mapping investigation.
- Mixed frames: inspect the **root cause and context**; do not rely solely on the `search` method name appearing in the stack.

Spring LDAP may convert `javax.naming.NamingException` into a runtime exception in Spring LDAP's hierarchy. When a mapper throws another Java runtime exception, propagation depends on code and library behavior. Do not assume every exception escaping `search(...)` means "LDAP query invalid".

Do not print full exception messages/stack traces containing DNs or LDAP values into broadly accessible logs without assessing leakage risk. Full details can be stored in an access-controlled diagnostic channel when policy permits.

## 8. Avoiding Fixes in the Wrong Place and Inappropriate Retries

| Symptom | Common Wrong Fix | What to Do Instead |
| --- | --- | --- |
| Mapper fails due to missing `displayName` | Change LDAP URL or disable TLS | Check optional/required fields, returning attributes, and schema |
| Filter on `uid` returns `0` | Add a default value inside mapper | Check base, scope, identifier attribute, ACLs |
| `PKIX path building failed` | Modify DTO mapper | Fix truststore, server chain, or CA per standard procedure |
| `ClassCastException` on `jpegPhoto` | Retry search repeatedly | Fix mapped data type; use `byte[]` when appropriate |
| `NameNotFoundException` | Have mapper catch `NullPointerException` | Check DN and actual search path |
| Search returns entry, yet mapper requires `memberOf` | Treat missing `memberOf` as server disconnect | Check schema, ACLs, how membership is modeled, handle optional/multi-value |
| Server resets socket | Disable mapping validation | Investigate network/pooling, invalidate broken contexts, bounded read retry |

**Mapping exceptions are usually not resolved by retrying**, because the same data and code will repeat the failure. Transient connection errors on read-only operations can use bounded retries over valid TLS connections. For `ADD`, `MODIFY`, or `DELETE`, exercise caution because the server may have applied the change before the client saw an error; do not retry blindly.

Do not escalate LDAP permissions or disable certificate verification just to "see all attributes" while debugging. Investigate in an authorized environment with appropriate accounts and access.

## 9. Step-by-Step Debugging Workflow in a Real Incident

Suppose an API returns HTTP 500 when looking up an employee by `uid`. Operations sees `ldapTemplate.search(...)` in the stack trace. Investigation can proceed in order:

1. **Record trace ID, operation, target alias, and timestamp.** Do not copy credentials into tickets.
2. **Verify connection/bind/TLS:** can the application connect to the LDAP server and validate certificates? Did the error happen before search?
3. **Verify base, filter, scope, and ACLs:** use a sanitized query shape; if reproduction is needed, use synthetic data or an authorized test account.
4. **Observe how many entries reach the mapper:** use a minimal diagnostic mapper over a small scope with the same query and context.
5. **If entries arrive, inspect the mapping contract:** required/optional attributes, multi-value, binary, Java types, object classes, and ODM metadata.
6. **Compare by data:** one valid entry vs. one failing entry in a lab; do not blame the entire directory.
7. **Add regression tests:** keep separate search tests, mapper tests, and integration tests through `LdapTemplate` to prevent recurrence.
8. **Maintain security:** keep LDAPS/StartTLS enabled, do not add raw filters/PII/passwords to logs, and do not grant excessive privileges as a "quick test".

If the bug appeared only after a new deployment, compare changes to DTOs, mappers, ODM annotations, and returning attributes. If it appeared after LDAP schema/data changes, inspect backward compatibility and field-population rules.

## 10. Testing That Separates Search from Mapping

A strong testing strategy combines **mapper unit tests**, **search integration tests**, and **error/logging tests**. Each covers a different boundary:

| Scenario | Test Data / Setup | Expected Outcome |
| --- | --- | --- |
| Valid search with matching entry | Lab LDAP server has user and filter matches | Mapper receives entry, returns valid DTO |
| Search with no entries | Valid base/filter, no match | Empty list; mapper is not invoked |
| Wrong base DN | Non-existent base | Search error or confirmed server behavior; do not blame mapper |
| Invalid filter syntax | Invalid filter in lab | Search/filter error identified |
| Wrong bind password | Invalid test credentials | AUTH/BIND error before mapping |
| Wrong server certificate | LDAPS/StartTLS with invalid CA/SAN | TLS rejected, no cleartext bind |
| Missing required attribute | Test entry missing `uid` | Mapper raises specific contract error |
| Missing optional attribute | Entry missing `displayName` | DTO gets optional value per contract |
| Binary attribute | `jpegPhoto` as `byte[]` | Proper mapping or clear type error |
| Multi-valued attribute | Two group values present | Mapper preserves all values, not just first element |
| Wrong ODM metadata | Mapped class does not match test entry | Mapping/metadata error identified |
| Limited/referral results | Search with explicit limits and referral policy | Distinguish partial result/limit error from mapper |

### 10.1. Unit Testing the Mapper with Synthetic Attributes

You can test a mapper without opening an LDAP connection using JNDI's `BasicAttributes` and `BasicAttribute`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.junit.jupiter.api.Test;

class EmployeeMappingTest {
    @Test
    void missingOptionalDisplayNameIsAccepted() throws Exception {
        BasicAttributes attrs = new BasicAttributes(true);
        attrs.put(new BasicAttribute("uid", "test.user"));

        String uid = EmployeeReader.requiredString(attrs, "uid");
        String displayName =
            EmployeeReader.optionalString(attrs, "displayName");

        assertEquals("test.user", uid);
        assertEquals(null, displayName);
    }

    @Test
    void missingRequiredUidIsRejected() {
        BasicAttributes attrs = new BasicAttributes(true);
        assertThrows(
            IllegalStateException.class,
            () -> EmployeeReader.requiredString(attrs, "uid")
        );
    }
}
~~~

This example uses JUnit Jupiter and the helpers from `EmployeeReader` shown in section 6. Its purpose is to test the **conversion contract**; it does not test server search, permissions, network, or TLS. In real projects, extract the mapper into its own class and test it directly to isolate responsibility, rather than embedding logic inside a hard-to-reuse lambda.

### 10.2. Integration Testing with Lab LDAP

In an authorized test environment, prepare at least two entries:

~~~text
uid=test.valid,ou=people,dc=example,dc=org
  objectClass: inetOrgPerson
  uid: test.valid
  cn: Test Valid
  sn: Valid
  displayName: Test Valid

uid=test.no-display,ou=people,dc=example,dc=org
  objectClass: inetOrgPerson
  uid: test.no-display
  cn: Test Without Display
  sn: Display
  (no displayName)
~~~

Use query `(uid=test.valid)` to verify both search and mapper succeed. Use `(uid=test.no-display)` to test optional fields; use a mapper that intentionally requires `displayName` to simulate a mapping failure while the minimal mapper still proves the server found the entry. Testing an entry missing `uid` may require a suitable object class/schema in the lab; do not try to insert schema-violating data just to build a test, because failing to add the entry is a **schema/write** error, not a search-time mapping error.

## 11. Hands-On Exercise: Entry Exists, Yet API Still Reports "search failed"

**Context:** An HR service configures `LdapContextSource` with base `dc=example,dc=org` and an LDAPS connection. Code:

~~~java
List<String> names = ldapTemplate.search(
    query().base("ou=people").where("uid").is(userUid),
    (org.springframework.ldap.core.AttributesMapper<String>)
        attrs -> (String) attrs.get("displayName").get()
);
~~~

A user has `uid=test.no-display`, `cn=Test Without Display`, and no `displayName`. The API request hits `NullPointerException` inside the mapper lambda. Meanwhile, `ldapsearch` in the lab shows that filter `(uid=test.no-display)` returns an entry.

**Questions:**

1. Why is the `search` method name in the stack trace insufficient to say the server search failed?
2. What minimal test confirms the entry was returned by search?
3. How should the mapper be fixed if `displayName` is optional, and if it is required?
4. If after fixing the mapper the result is an empty list, what should you check?
5. What details should appear in diagnostic logs without exposing PII?

**Solution approach:**

1. `search(...)` includes the step converting entries into Java objects; `NullPointerException` occurred inside the lambda because `attrs.get("displayName")` was `null`. There is no evidence of an LDAP server error.
2. Run the same query with mapper `attrs -> Boolean.TRUE` over a small scope; a positive result shows the entry reaches the mapper. Also check entry count, returning attributes, and bind identity as needed.
3. If optional, handle `null` per contract (for example, fall back to `cn` if business rules permit). If required, report a data error naming the field clearly and fix the data/schema or appropriate validation, without hiding errors behind arbitrary empty strings.
4. Check base DN, filter, search scope, bind permissions, identifier attribute, referrals, and environment/configuration differences.
5. Log `operation=SEARCH`, `stage=MAPPING` once confirmed, `target`, allowlisted base DN, filter template, attribute name `displayName`, exception type, and trace ID; mask UID values, passwords, and entry contents.

## 12. Takeaways Checklist

- [ ] Distinguish **search returning empty**, **LDAP search throwing an exception**, and **mapper/ODM throwing an exception**.
- [ ] Keep endpoint, bind identity, base DN, filter, scope, and returning attributes constant when testing with a minimal mapper.
- [ ] Verify **required/optional** attributes, multi-valued fields, binary values, Java types, and DN/ODM mapping metadata.
- [ ] Do not infer a search failure from `search(...)` appearing in a stack trace; inspect the cause chain and throw site.
- [ ] Log by **operation, stage, and trace ID**, protecting DN/filter values, PII, and credentials.
- [ ] Do not apply wrong fixes such as disabling TLS, escalating LDAP privileges, or retrying a deterministic mapping error.
- [ ] Write mapper unit tests and LDAP integration tests on representative lab data, including entries missing attributes and searches with zero results.

**Conclusion:** In Spring LDAP, **searching for entries** and **mapping entries into Java objects** are two distinct responsibilities inside the same API flow. Separating stages, holding the verification context constant, and testing with a minimal mapper help pinpoint the true root cause, fix the right layer, and avoid risky changes to connectivity or directory data.
