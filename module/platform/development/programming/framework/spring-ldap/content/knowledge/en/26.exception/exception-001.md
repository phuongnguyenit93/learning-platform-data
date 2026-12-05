# NamingException and Common LDAP Error Groups

When a Java application accesses an LDAP directory service, errors can occur across multiple layers: TCP/TLS connection, bind (authentication), distinguished name (DN) resolution, search, schema validation, or access control. `NamingException` represents these errors in JNDI; **Spring LDAP** provides a corresponding exception hierarchy for convenient handling with `ContextSource`, `LdapTemplate`, `LdapClient`, or ODM.

This lesson belongs to the **Exception** chapter. The goal is to know **where an error originates, which exception type identifies it, what the common causes are, and when it is safe to retry**.

## 1. Distinguishing Three Layers of Error Information

An error can travel through the following chain:

```text
LDAP server / network connection
    │  LDAP resultCode, diagnosticMessage, or socket/TLS error
    ▼
JNDI (javax.naming.*)
    │  javax.naming.NamingException and subclasses (checked)
    ▼
Spring LDAP
    │  org.springframework.ldap.NamingException and subclasses (runtime)
    ▼
Service / application API
       Retry decision, business result, logging, HTTP status code
```

### 1.1. `javax.naming.NamingException` in JNDI

- This is the root **checked exception** for JNDI `Context` and `DirContext` operations; code using JNDI directly usually must `catch` it or declare `throws`.
- Subclasses indicate the problem category, such as `javax.naming.AuthenticationException`, `javax.naming.NameNotFoundException`, and `javax.naming.CommunicationException`.
- When diagnosing, you can inspect `getExplanation()`, `getResolvedName()`, `getRemainingName()`, and `getRootCause()` / `getCause()`. Not every field is populated: that depends on the JNDI provider and error scenario.

### 1.2. `org.springframework.ldap.NamingException` in Spring LDAP

Spring LDAP translates JNDI checked exceptions into **runtime exceptions** with matching semantics. For example:

| Source from JNDI | Exception caught at the Spring LDAP layer |
| --- | --- |
| `javax.naming.AuthenticationException` | `org.springframework.ldap.AuthenticationException` |
| `javax.naming.CommunicationException` | `org.springframework.ldap.CommunicationException` |
| `javax.naming.NameNotFoundException` | `org.springframework.ldap.NameNotFoundException` |
| `javax.naming.directory.SchemaViolationException` | `org.springframework.ldap.SchemaViolationException` |
| No specialized conversion type | May become `org.springframework.ldap.UncategorizedLdapException` |

The conversion mechanism is exposed via `LdapUtils.convertLdapException(javax.naming.NamingException)`. `LdapTemplate` handles opening/closing the context, iterating over results, and translating exceptions during LDAP operations. Therefore, in code using Spring LDAP, make sure to **import exceptions from `org.springframework.ldap`**; the two `NamingException` classes share the same name but belong to different packages and have different compile-time checking behavior.

> **Note:** `org.springframework.ldap.AuthenticationException` differs from Spring Security's authentication exception; do not guess the package from the class name alone. If handling at the HTTP authentication boundary, translate it into the appropriate security/application layer result.

### 1.3. LDAP Result Code Is Not Synonymous with Exception Name

An LDAP server typically sends a `resultCode` (for example `49`: invalid credentials, `32`: no such object). JNDI maps the error code to an exception; Spring LDAP in turn converts it to a runtime exception. However, socket, DNS, TLS, or filter syntax errors can occur **before the server returns a result code**. The same issue can also produce different messages across OpenLDAP, Active Directory, and various JNDI providers.

Therefore, prioritize **exception type + operation being performed + root cause**; treat the code and diagnostic message only as supporting evidence.

## 2. Common LDAP Error Groups

### 2.1. Connection, Network, and Availability

| Spring LDAP Exception | Symptoms / Common Causes | Investigation Steps |
| --- | --- | --- |
| `CommunicationException` | Unable to connect, connection dropped, socket error, TLS handshake failure; sometimes protocol error | Check DNS, host/port, firewall, certificates, truststore, timeout, and `getCause()` root cause |
| `ServiceUnavailableException` | Server busy/unavailable; often related to LDAP code `51` or `52` | Server health, connection limits, system load, failover policy |
| `TimeLimitExceededException` | Time allocated for operation/search exceeded threshold, corresponding to LDAP `3` when returned by the server | Check search base, filter, indexes, client/server time limits |
| `LimitExceededException` | Server administrative limit exceeded (`11`), or specific limits such as referral | Check per-account quotas, server-side limits, and query scope |

Not every `CommunicationException` can be resolved by retrying. For instance, an incorrect truststore will fail repeatedly; a wrong DNS entry or non-existent endpoint cannot be fixed by retrying either. During write operations, losing the connection after the server has already processed the request can leave it **unknown whether the operation succeeded**.

### 2.2. Authentication, Security, and Authorization

| Exception | Common LDAP Code | Causes to Distinguish |
| --- | --- | --- |
| `AuthenticationException` | `49` | Wrong login DN, wrong password, or account policy; AD may return specific additional details |
| `AuthenticationNotSupportedException` | `7`, `8`, `13`, `48` | Bind method not supported; server requires a stronger authentication/security mechanism or a protected channel |
| `NoPermissionException` | `50` | Bind account may authenticate successfully but lacks permission to read, create, modify, or delete entries |

**Important distinction:** successful authentication does not mean permission to read every OU or every attribute. Returning "invalid password" when the actual error is `NoPermissionException` hides an ACL configuration bug.

In user login flows, outward-facing messages should be neutral to avoid disclosing whether an account exists. Record detailed diagnostics only in controlled logs; **never log passwords, tokens, or bind secrets**.

### 2.3. DN, Entry Name, and Existence State

| Exception | Common LDAP Code | Example |
| --- | --- | --- |
| `NameNotFoundException` | `32` | `lookup("uid=lan,ou=people")` when the entry does not exist; or the search base does not actually exist |
| `NameAlreadyBoundException` | `68` | `bind` creates an entry whose DN already exists |
| `InvalidNameException` | `34`, `64` | Malformed DN syntax or naming rule violation |
| `ContextNotEmptyException` | `66` | Deleting a container/OU that still has child entries when the operation does not support recursive deletion |

**"No results found" and "search base not found" are two different situations:**

- `search` with a valid base where the filter matches no entries usually returns an **empty list** — this is a normal result.
- `lookup` on a non-existent DN typically throws `NameNotFoundException`.
- `search` with a non-existent base can throw `NameNotFoundException`. By default, `LdapTemplate` **does not ignore** this error; it provides `setIgnoreNameNotFoundException(true)`, but that should only be enabled when a missing base is intentionally accepted as a normal state. Do not enable it to hide OU/base DN configuration errors.

### 2.4. Schema, Attributes, and Filters

The LDAP schema defines `objectClass`, required attributes, value types, multi-valued attributes, and other constraints.

| Exception | Common LDAP Code | Scenario |
| --- | --- | --- |
| `SchemaViolationException` | `65`, `67`, `69` | Missing required attribute, objectClass violation; modifying an RDN attribute or invalid objectClass |
| `InvalidAttributeIdentifierException` | `17` | Using an attribute type not present in the schema |
| `InvalidAttributeValueException` | `19`, `21` | Value does not satisfy schema constraints/syntax |
| `NoSuchAttributeException` | `16` | Request to modify/delete a non-existent attribute |
| `AttributeInUseException` | `20` | Adding an already existing value to an attribute that disallows duplicates |
| `InvalidSearchFilterException` | May occur before sending the request; `18` is a related mapped case | Malformed filter syntax or invalid matching rule for the attribute |

For example: creating an entry with `objectClass=inetOrgPerson` but missing `sn` can result in `SchemaViolationException`; modifying an attribute with an improperly formatted value can produce `InvalidAttributeValueException`. Exact details depend on the schema and rules configured on the server.

When receiving a schema error, do not retry the exact same request. Check the `objectClass`, attribute definitions, data types, and permission to modify the entry. For DNs and filters built from user input, use `LdapNameBuilder` and Spring LDAP's query/filter builders to prevent escaping errors and LDAP injection risks.

### 2.5. Result Size, Referrals, and Search Limits

| Exception | Common LDAP Code | Meaning |
| --- | --- | --- |
| `SizeLimitExceededException` | `4` | Server/search mechanism limits the number of returned entries |
| `TimeLimitExceededException` | `3` | Search exceeded allowed time |
| `PartialResultException` | `9` in some contexts | Incomplete results; encountered in referral scenarios, especially with Active Directory |
| `ReferralException` / `LdapReferralException` | `10` in referral contexts | Server instructs continuing the query on another LDAP server, depending on referral handling mode |

`LdapTemplate` provides options such as `setIgnorePartialResultException(boolean)` and `setIgnoreSizeLimitExceededException(boolean)`. According to the API documentation, the default values are **`false`** and **`true`**, respectively. Ignoring exceptions allows continuing with the partial results already received, but can also mislead the application into treating **partial data** as a complete result.

For queries requiring the full dataset, review limits and **paged results** (when supported by the server), instead of simply increasing the limit or silently ignoring errors. With Active Directory, referral handling requires an explicit decision: whether querying across other domains/partitions is needed or local scope is acceptable.

## 3. Quick Reference Table of LDAP Result Codes and Handling

The following codes are commonly encountered in operations; this table describes **typical JNDI mappings** and does not guarantee every server/provider always produces the exact same exception type.

| LDAP code | Meaning | Typical JNDI Exception | Primary Handling Approach |
| --- | --- | --- | --- |
| `3` | Time limit exceeded | `TimeLimitExceededException` | Optimize filter/indexes; review time limit |
| `4` | Size limit exceeded | `SizeLimitExceededException` | Narrow scope, paginate, review completeness |
| `7` / `8` / `13` | Auth method/strength/confidentiality | `AuthenticationNotSupportedException` | Check bind mechanism, TLS/StartTLS, server policy |
| `11` | Administrative limit exceeded | `LimitExceededException` | Adjust search and quotas |
| `16` / `17` | Attribute not found/undefined | `NoSuchAttributeException` / `InvalidAttributeIdentifierException` | Cross-check against schema |
| `19` / `21` | Constraint/attribute syntax | `InvalidAttributeValueException` | Check type and value |
| `32` | No such object | `NameNotFoundException` | Check DN, base, OU |
| `34` | Invalid DN syntax | `InvalidNameException` | Build DN with proper escaping |
| `49` | Invalid credentials | `AuthenticationException` | Check bind DN, secret, account policy |
| `50` | Insufficient access rights | `NoPermissionException` | Check ACL and bind identity |
| `51` / `52` | Busy / unavailable | `ServiceUnavailableException` | Check server status; bounded retry if appropriate |
| `53` | Unwilling to perform | `OperationNotSupportedException` | Check server policy and operation type |
| `65` | Object class violation | `SchemaViolationException` | Check objectClass and MUST/MAY attributes |
| `66` | Not allowed on non-leaf | `ContextNotEmptyException` | Inspect child entries before deleting |
| `68` | Entry already exists | `NameAlreadyBoundException` | Check DN, handle duplicate |

Code `0` indicates success. LDAP `5`/`6` for compare false/true results typically do not throw an exception as an error. Some codes have multiple interpretations depending on referral context and provider. Do not write business logic based on substring matching like `"error code 49"` in exception messages.

## 4. Example: Handling Exceptions in Spring LDAP

Assume `ContextSource` is configured with base DN `dc=example,dc=org`, and the application reads user information under `ou=people`. Use `LdapNameBuilder` to construct relative DNs safely; do not concatenate strings with an unescaped `uid`.

```java
import java.util.Optional;
import javax.naming.Name;

import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.ServiceUnavailableException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class LdapPersonRepository {
    private final LdapTemplate ldapTemplate;

    public LdapPersonRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Optional<String> findCommonName(String uid) {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        try {
            String cn = ldapTemplate.lookupContext(dn)
                    .getStringAttribute("cn");
            return Optional.ofNullable(cn);
        } catch (NameNotFoundException ex) {
            // For a lookup by DN, a non-existent entry is a valid result.
            return Optional.empty();
        } catch (CommunicationException | ServiceUnavailableException ex) {
            // Do not turn a directory outage into "user not found".
            throw new IllegalStateException("LDAP is temporarily unavailable", ex);
        } catch (NoPermissionException ex) {
            // Need to fix ACL or bind account; retrying as-is will not help.
            throw new IllegalStateException("Insufficient permissions to read LDAP", ex);
        }
    }
}
```

**Explanation:** `Optional.empty()` here is strictly for `lookup` when the DN does not exist; connection failures, limits, and missing permissions must be classified separately. The example uses `IllegalStateException` as a minimal application exception; in production systems, you can define custom domain exceptions and map them at the API layer.

When switching to `search`, distinguish empty results from a non-existent base error:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

// uid provided by user; query builder handles escaping the filter value.
List<String> names = ldapTemplate.search(
        query().base("ou=people").where("uid").is(uid),
        (AttributesMapper<String>) attrs ->
                attrs.get("cn") == null ? "" : attrs.get("cn").get().toString()
);

if (names.isEmpty()) {
    // No entry matches the filter; this is not a NamingException.
}
```

The example assumes `cn` is a valid attribute in the schema. With real data, explicitly decide whether missing, multi-valued, or binary values are acceptable; do not return an empty string to mask data errors if business rules require `cn` to be present.

## 5. Exception Handling Policy by Category

Avoid catching all `NamingException` instances and returning a default value like `null` or an empty list. That makes the service hard to monitor and can lead to incorrect access control decisions.

| Error Group | Retry? | Recommended Behavior at Service/API Layer |
| --- | --- | --- |
| `NameNotFoundException` on `lookup` | No | Return not-found result if it is a valid business case |
| `NameAlreadyBoundException` | Not automatically | Distinguish duplicate requests from conflicts; can map to `409 Conflict` |
| `AuthenticationException` | Do not repeat with same credentials | Return appropriate authentication error without exposing account details |
| `NoPermissionException` | No | Report authorization/configuration error; review bind identity and ACLs |
| `InvalidNameException`, schema/filter errors | No | Fix data, schema, DN construction, or filter |
| `CommunicationException`, `ServiceUnavailableException` | Conditionally | Retry a few times with backoff and time cap, only when there is reason to believe the error is transient |
| `TimeLimitExceededException`, `SizeLimitExceededException` | Usually not with the exact same request | Narrow search, use indexes, paginate; decide whether partial data is acceptable |
| `PartialResultException`, referral | Depends on policy | Determine whether results from other domains/partitions are required; avoid silently omitting them |

For **write operations** (`bind`, `modifyAttributes`, `unbind`), retrying after a timeout/connection loss requires extreme care: the response may be lost even though the server already applied the change. Before retrying, verify the actual state or design the operation to be idempotent with duplicate checks.

For **read operations**, bounded retries can be used on transient connection errors as long as they do not overly slow down requests; use exponential backoff, jitter, an overall timeout, and a circuit breaker when the server has a widespread outage. Never perform unbounded retries per request.

## 6. Operational Diagnostic Workflow

1. **Identify the failing step:** opening the connection, TLS/StartTLS, bind, lookup, search, or updating an entry. For example, `LDAP 49` during bind is completely different from `LDAP 50` during attribute modification.
2. **Read the exception type and cause:** check `org.springframework.ldap.*` and the underlying exception in `getCause()`; when working directly with JNDI, check `javax.naming.*`. Distinguish socket/TLS errors from errors returned by the LDAP server.
3. **Inspect the query scope:** endpoint, base DN, relative/absolute DN, search scope, filter, attributes to read, objectClass state; use test environments and mock data when reproducing.
4. **Check permissions and limits:** what permissions the bind account has on that OU/attribute, whether the server enforces size/time limits, and whether referrals cause missing results.
5. **Decide on remediation:** fix configuration, fix input/schema, return a business result, or apply bounded retry if the issue is transient.
6. **Log structurally:** operation type, directory system, error group, retry outcome, duration, and correlation ID. Mask or hash identifying details when necessary; never log credentials and avoid dumping full sensitive DNs/attributes.

Operational scenario examples:

**A. Login failure**

- Observed: JNDI `AuthenticationException` or Spring LDAP `AuthenticationException`; server code is usually `49`.
- Check: bind account DN, login credentials, account policy, TLS configuration; if the server requires a stronger security channel, `AuthenticationNotSupportedException` may be received.
- Action: do not retry repeatedly with the same password; external messages must not confirm whether the user exists.

**B. Search returns no entries**

- `search` returns an empty list: the filter matched nothing under a valid base.
- `NameNotFoundException`: the `ou=people` base may not exist yet, or the lookup DN is wrong.
- Action: verify the base, DN construction, scope, and ACLs. Some servers hide entries without read permission, so an empty result does not always prove non-existence.

**C. User creation rejected**

- `NameAlreadyBoundException` (`68`): DN already exists; avoid blind repeated `bind` calls.
- `SchemaViolationException` (`65`): missing required attribute or wrong objectClass.
- `NoPermissionException` (`50`): bind account lacks permission to create under the OU.
- Action: identify each root cause and adjust the input, schema, or ACLs accordingly.

**D. Large user search results truncated**

- `SizeLimitExceededException` or paging warning: incomplete results.
- Action: use a narrower filter, fetch only needed attributes, paginate if the server supports it; explicitly define whether the API returns an exact total count or a page of results.

**E. LDAPS connection fails after certificate replacement**

- `CommunicationException` wrapping an SSL/TLS cause may appear.
- Action: check expiration/hostname, trust chain, truststore, and TLS negotiation. Increasing retry counts will not fix a misconfigured truststore.

## 7. Check Your Understanding

1. Do a `lookup` on a non-existent DN and a `search` whose filter matches no entries necessarily result in the same exception? **No**: lookup typically throws `NameNotFoundException`, while a search with a valid base typically returns an empty list.
2. Why might catching `javax.naming.AuthenticationException` around `LdapTemplate` be wrong? Because `LdapTemplate` typically converts it to `org.springframework.ldap.AuthenticationException` (runtime).
3. If `LDAP 50` appears in logs after a successful bind, what should you check? The bind identity's permissions for the operation/OU/attribute, rather than only checking the password.
4. Why shouldn't every `SizeLimitExceededException` be ignored? Because the application might return incomplete results that users assume are complete.
5. When a connection drops after writing an entry, should you immediately resend `bind`? Not by default; you need to verify whether the server already created the entry and ensure duplicate handling.

## 8. References

- [Java SE API — `javax.naming.NamingException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.naming/javax/naming/NamingException.html): checked exception and cause information.
- [Oracle JNDI — LDAP status codes and exception mapping](https://docs.oracle.com/javase/jndi/tutorial/ldap/models/exceptions.html): LDAP resultCode → JNDI exception table.
- [Spring LDAP — `org.springframework.ldap` exception catalog](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/package-summary.html): runtime exceptions by error group.
- [Spring LDAP — `LdapUtils.convertLdapException`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapUtils.html): converting JNDI checked exceptions to Spring runtime exceptions.
- [Spring LDAP — `LdapTemplate`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): exception handling in search, options to ignore partial result/size limit/missing base.
- [Spring LDAP — `LdapNameBuilder`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html): building DNs with properly escaped RDNs.

**Remember:** classify `NamingException` by operation context; only retry genuinely transient errors and control search result completeness. Errors involving DN, permissions, schema, and authentication must be addressed at their exact root cause.
