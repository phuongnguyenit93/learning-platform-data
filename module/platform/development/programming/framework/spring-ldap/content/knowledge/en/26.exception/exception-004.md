# NameNotFoundException and Non-Existent Entries

When a **Spring LDAP** application looks up a user, reads a group, updates attributes, or deletes an entry, "not found" can carry several distinct meanings: a specific DN does not exist, no entries match the filter, the OU used as the search base is wrong, or the current account cannot see the data due to access restrictions. If every case is handled by returning an empty list or HTTP `404`, the application can mask configuration issues and produce incorrect business results.

In the **Exception** chapter of the **SPRING_LDAP** module, this lesson explains `NameNotFoundException` in JNDI and Spring LDAP, how to recognize the LDAP error **`noSuchObject (resultCode 32)`**, and how to distinguish it from a valid search query that returns no entries. Examples use `ContextSource`, `LdapTemplate`, and DN/filter builders, while connecting to `LdapClient`, ODM, access permissions, TLS, pooling, and safe directory access testing.

## 1. Learning Objectives and Opening Scenario

After this lesson, learners should be able to:

1. Distinguish `javax.naming.NameNotFoundException` from `org.springframework.ldap.NameNotFoundException`.
2. Explain why `lookup` on a non-existent DN typically throws an exception, while `search` with a non-matching filter typically returns an empty list.
3. Correctly diagnose the **target entry**, **parent DN**, and **search base** when encountering LDAP `32`.
4. Decide when to convert to `Optional.empty()`, `404`, a configuration error, or a conflict error instead of ignoring the exception.
5. Safely construct DNs and filters, check permissions, handle consistency with synchronization/replication, and write tests distinguishing these cases.

Suppose an LDAP service has the following directory tree:

```text
dc=example,dc=org
└── ou=people
    ├── uid=an
    │   ├── cn: An Nguyen
    │   └── sn: Nguyen
    └── uid=binh
        ├── cn: Binh Tran
        └── sn: Tran
```

The technical account is permitted to read `ou=people`. When calling:

- `lookup("uid=an,ou=people")`: entry exists → returns data.
- `lookup("uid=mai,ou=people")`: DN does not exist → typically throws `NameNotFoundException`.
- `search` in `ou=people` with filter `(uid=mai)`: search base exists, no matching entry → typically returns an **empty list**.
- `search` in `ou=staff` when that OU does not exist: the server may return **noSuchObject (32)** → `NameNotFoundException`.

That is the difference between **no target object** and **no matching results within a valid search scope**.

## 2. Which Layer Does `NameNotFoundException` Belong To?

### 2.1. JNDI: `javax.naming.NameNotFoundException`

In the Java Naming and Directory Interface (JNDI), `javax.naming.NameNotFoundException` extends `javax.naming.NamingException` and is a **checked exception**. It can occur when `DirContext.lookup(...)`, `search(...)`, or name operations cannot locate the required object.

Simple example using JNDI directly:

```java
import javax.naming.NameNotFoundException;
import javax.naming.directory.DirContext;

public final class JndiLookupExample {
    public Object lookupRaw(DirContext context, String dn)
            throws javax.naming.NamingException {
        try {
            return context.lookup(dn);
        } catch (NameNotFoundException ex) {
            // Catch JNDI exception (checked) here.
            throw ex;
        }
    }
}
```

When diagnosing JNDI errors, you can inspect `getExplanation()`, `getResolvedName()`, `getRemainingName()`, and `getRootCause()` / `getCause()`. These fields are not guaranteed to be populated in every case; their contents depend on the provider and server response.

### 2.2. Spring LDAP: `org.springframework.ldap.NameNotFoundException`

When using `LdapTemplate`, JNDI errors are typically converted to **runtime exceptions** in the `org.springframework.ldap` package. Therefore, Spring LDAP uses:

```java
import org.springframework.ldap.NameNotFoundException;
```

This class belongs to the `org.springframework.ldap.NamingException` hierarchy and is distinct from `javax.naming.NameNotFoundException`. The conversion mechanism is provided by `LdapUtils.convertLdapException(javax.naming.NamingException)`.

```text
LDAP server: noSuchObject (32)
                 │
                 ▼
JNDI provider
javax.naming.NameNotFoundException          (checked)
                 │
                 ▼
Spring LDAP: LdapTemplate / ContextSource
org.springframework.ldap.NameNotFoundException (runtime)
                 │
                 ▼
Service decides: valid not-found or configuration error?
```

Another common point of confusion: `org.springframework.dao.EmptyResultDataAccessException` belongs to **Spring DAO**, not as the standard exception representing every missing DN in `LdapTemplate`. If using a repository/ODM or another adapter, check the exact exception contract of the API being called rather than inferring from the fact that both access data.

### 2.3. What Does LDAP Code `32` Tell Us?

`noSuchObject` is LDAP result code **32**, indicating that the object required to process the operation does not exist within the scope recognized by the server. It may involve:

- The DN of the entry being looked up (`lookup`) does not exist.
- The search base of the `search` query does not exist.
- The **parent DN** of an entry being created does not yet exist.
- The target DN of a `modify`, `delete`, or `rename` operation does not exist.
- The scope or directory tree state changed between operations.

Code `32` **does not prove** that the user does not exist across all servers, domains, or partitions. Nor does it automatically mean wrong password, broken TLS, or missing permissions. Some servers restrict entry visibility; permissions and topology can sometimes make observations look like "does not exist". Conversely, explicit access denial is normally code `50 (insufficientAccessRights)` and `NoPermissionException`.

## 3. Distinguishing `lookup`, `search`, and Write Operations

| Operation | Required Target | What Happens If Missing? | Interpretation |
| --- | --- | --- | --- |
| `lookup(dn)` | An entry with a specific DN | Typically `NameNotFoundException` | Target DN does not exist or is unreachable as represented by the server |
| `search(base, filter)` when base exists | Search base | Empty list if filter matches nothing | Valid result: no matching entry in that scope |
| `search(base, filter)` when base does not exist | Search base | Possibly `NameNotFoundException`, code `32` | Query scope / configuration error |
| `bind(dn, ..., attrs)` to add entry | Parent DN must exist | `NameNotFoundException` if parent is missing | Directory tree structure error, not that target entry already exists |
| `modifyAttributes(dn, ...)` | Entry to modify | `NameNotFoundException` | Entry was deleted/renamed or data is stale |
| `unbind(dn)` to delete entry | Entry to delete | `NameNotFoundException` | Entry no longer exists; decide idempotent semantics in the service |
| `rename(oldDn, newDn)` | Old entry and valid parent | Possibly `NameNotFoundException` | Check source DN and target path |

**Terminology note:** `LdapTemplate.bind(...)` creates an entry using an **LDAP Add** operation. It differs from **authentication bind**, which uses principal/password to authenticate to LDAP. When credentials are invalid, the error is usually `AuthenticationException` (code `49`), not `NameNotFoundException` merely because the account was not found.

### 3.1. Why Is a Search with No Results Not an Exception?

For LDAP Search, the server can return a success response with **0 search entries**. `LdapTemplate.search(...)` typically maps that result to an empty `List`. This state should be handled as business data, such as "no employees match the filter criteria".

By contrast, LDAP requires an actual **base object** to start a search. If the base object does not exist, the server may return `32`. Automatically converting this error into an empty list hides a misconfigured `ou` or base DN and can corrupt entire reports.

### 3.2. Why Can't You Always Infer a Missing Entry from an Empty Result?

An empty result can also occur when:

- The filter logic is wrong, an attribute lacks the expected value, or the search scope excludes the desired branch.
- The bind account lacks permission to see the entry or the filtered attribute.
- The application is searching on a different domain/partition, or data has not yet replicated to the queried LDAP replica.
- The user exists, but under a different DN because the entry was moved to another OU or its RDN was changed.

If there is a `sizeLimitExceeded`, `timeLimitExceeded`, or referral/partial result signal, do not assume the result set is complete either. **An empty list is an observation at the current scope and point in time**, not necessarily a global statement about directory data.

## 4. DNs, Base DN, and Common Root Causes

### 4.1. Relative DNs vs. `ContextSource`

Suppose `ContextSource` is configured with:

```properties
spring.ldap.base=dc=example,dc=org
spring.ldap.urls=ldaps://ldap.example.org:636
```

With an `LdapTemplate` using this base, the DN passed in is typically **relative** to `dc=example,dc=org`:

```text
Relative DN:     uid=an,ou=people
Configured base: dc=example,dc=org
Full DN:         uid=an,ou=people,dc=example,dc=org
```

If you mistakenly pass `uid=an,ou=people,dc=example,dc=org` to an API already using base `dc=example,dc=org`, the path may be concatenated incorrectly and trigger a not-found error. How DNs are interpreted depends on the API and `ContextSource`: always check the relative/full DN contract instead of applying one assumption to every class.

### 4.2. Building Valid DNs and Safe Escaping

Avoid building DNs via:

```java
String dn = "uid=" + uidFromRequest + ",ou=people"; // Unsafe
```

The `uid` value may contain commas, plus signs, equals signs, or characters requiring DN escaping. Use `LdapNameBuilder`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", uidFromRequest)
        .build();
```

**DN escaping and filter escaping are two different concerns.** When searching, use `LdapQueryBuilder` or Spring LDAP's filter builders to escape filter values; do not use `LdapNameBuilder` to directly build `(uid=...)` strings.

### 4.3. Checklist for Diagnosing a Wrong DN

When suspecting a non-existent DN, check:

1. Does `ContextSource` point to the right host/port, tenant/domain/partition, and base DN?
2. Does the OU exist on the queried LDAP server? Is there a case difference per schema matching rules, or a character/escaping mismatch?
3. Is the supplied DN **relative** or **full**, and is the base part duplicated?
4. Is the search scope `OBJECT`, `ONELEVEL`, or `SUBTREE`; does it include the intended entry?
5. Was the entry's RDN recently renamed or moved to another OU?
6. Does the bind account have permission to see the branch and the attributes used in the filter?
7. Are there referrals, replication lag, or topology changes? Is the query hitting the wrong replica/domain?

Do not dump full DNs containing sensitive identifying details into all logs. Record system code, operation, error category, and correlation ID; store DNs only in redacted form per internal policy.

## 5. `lookup` Example: Treating a Missing DN as a Business Outcome

Suppose a service takes `uid`, reads `cn`, and returns `Optional<String>`. We only convert **`NameNotFoundException`** into "entry absent"; connection, permission, and schema errors must not automatically become `Optional.empty()`.

```java
import java.util.Optional;
import javax.naming.Name;
import javax.naming.directory.Attribute;

import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryPersonLookup {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Optional<String> findCommonNameByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        try {
            String cn = ldapTemplate.lookup(
                    dn,
                    (AttributesMapper<String>) attrs -> {
                        Attribute attribute = attrs.get("cn");
                        if (attribute == null || attribute.size() == 0) {
                            throw new IllegalStateException(
                                    "Entry has a valid DN but is missing cn");
                        }
                        return attribute.get().toString();
                    }
            );
            return Optional.ofNullable(cn);
        } catch (NameNotFoundException ex) {
            // Service policy: non-existent DN => Optional.empty().
            return Optional.empty();
        }
    }
}
```

**Why catch only one exception type?** `NameNotFoundException` is translated into a specific business outcome. Other `org.springframework.ldap.NamingException` subtypes propagate intact so a dedicated error-handling layer can classify and report infrastructure/data issues.

In the example, `cn` is treated as mandatory under the data access contract. If the entry exists but lacks `cn`, that is **not** a `NameNotFoundException`. The service throws a distinct error so inconsistent data is easy to detect.

Note: `Optional.ofNullable(cn)` only handles a null return path if the underlying API or mapper can return null; avoid using `null` to mask serious exceptions. Exact behavior also depends on `LdapTemplate` configuration and the call path.

### 5.1. How to Map to HTTP `404`?

Suppose endpoint `GET /people/{uid}` promises to return a specific user or `404`:

```java
Optional<String> name = directoryPersonLookup.findCommonNameByUid(uid);

if (name.isEmpty()) {
    // The HTTP layer can return 404 per the endpoint contract.
    // Do not draw this conclusion for other LDAP errors.
}
```

For a listing endpoint `GET /people?uid=...`, having no results can be represented as `200 OK` and `[]`. Whether to return `404` or an empty list is an **API contract**, not a one-to-one mapping from an LDAP resultCode.

Additionally, for systems with anti-enumeration rules, responses may need to be uniform between non-existent accounts and accounts the caller is not allowed to view. Never expose raw LDAP diagnostic messages outside the API.

## 6. `search` Example: Empty List vs. Missing Search Base

The query below searches by attribute `uid` inside a known base:

```java
import java.util.List;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectoryPersonSearch {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> searchCommonNames(String uid) {
        return ldapTemplate.search(
                query().base("ou=people").where("uid").is(uid),
                (AttributesMapper<String>) attrs -> {
                    Attribute cn = attrs.get("cn");
                    return cn == null ? null : cn.get().toString();
                }
        );
    }
}
```

When `ou=people` **exists** but no `uid` matches, the result is normally an empty `List`. An element mapped to `null` (because `cn` is missing) is a separate data-quality issue; production code should explicitly decide whether to skip, fail, or substitute per contract.

When `ou=people` **does not exist**, the server may return `noSuchObject (32)` and Spring LDAP may throw `NameNotFoundException`. Catching that exception and returning `List.of()` hides a deleted OU or misconfigured base.

### 6.1. Should `setIgnoreNameNotFoundException(true)` Be Enabled?

`LdapTemplate` provides `setIgnoreNameNotFoundException(boolean)` to ignore `NameNotFoundException` in search contexts supported by the class. On versions and call paths supporting this behavior, enabling the flag causes certain missing-base scenarios to behave like having no results.

This must be an explicitly documented business decision, such as **an optional directory branch** that may legitimately be absent. Avoid enabling it globally just to "silence" error `32`, because it can inadvertently mask a renamed OU or misconfigured base. In particular, do not assume this flag turns **every** `lookup`, `modify`, or `unbind` into an empty result; its scope of effect must be verified against the exact version and method.

By default, let missing-search-base errors surface clearly during deployment or monitoring, and ignore them only where a **concrete business reason** exists.

### 6.2. Safe Filters, Scope, and ACLs

In `search`, `uid` is user-supplied input. `query().where("uid").is(uid)` handles proper filter escaping; do not concatenate strings:

```java
// Avoid:
String filter = "(uid=" + uid + ")";
```

Even a syntactically safe filter can still return wrong results if you pick the wrong attribute, use the wrong scope, or the bind account lacks read permissions. If business rules require a unique result, check the count and define behavior when search returns more than one entry.

## 7. Same `NameNotFoundException`, Different Handling by Write Operation

### 7.1. Creating an Entry: Missing **Parent DN**

When creating `uid=mai,ou=people,dc=example,dc=org`, it is normal that `uid=mai` **does not exist yet**: the goal of Add is to create it. However, the parent `ou=people,dc=example,dc=org` usually **must already exist**.

```text
Add uid=mai,ou=people,dc=example,dc=org
                   │
                   ▼
Parent ou=people,dc=example,dc=org
      ├── Exists          → continue checking permissions, schema, duplicate DN
      └── Does not exist  → noSuchObject (32), possibly NameNotFoundException
```

If Add fails due to a missing parent, retrying the same DN will not solve the problem. Check the OU structure, `ContextSource` base, or container provisioning policy. In a provisioning workflow allowed to create OUs, do so explicitly per permissions and business rules; do not let a user-creation action unexpectedly create directory branches on its own.

The **target entry already exists** error is typically code `68` / `NameAlreadyBoundException`, distinct from code `32`.

### 7.2. Modifying an Entry: Object Was Deleted or Renamed

`modifyAttributes(dn, mods)` requires the entry at `dn` to exist when the server applies modifications. If you read first and modify later, another process may delete or move the entry in between:

```text
T1: read uid=mai succeeds
T2: delete/rename DN of uid=mai
T1: modifyAttributes(uid=mai, ...)
      → NameNotFoundException
```

This is a **race condition**. Do not assume the DN construction code is wrong merely because a prior lookup succeeded. When designing an update API, returning `404` (object no longer exists) or `409` (state conflict) depends on the contract and concurrency control mechanism.

### 7.3. Deleting an Entry: Idempotency May Be Needed

`LdapTemplate.unbind(dn)` deletes an entry. If the DN does not exist, by default it throws `NameNotFoundException`; a delete API may choose to treat "already absent" as success for **idempotency**.

However, a delete command can also fail due to a wrong parent/base, insufficient permissions, or wrong LDAP endpoint. Only ignore `NameNotFoundException` when the target object and scope have been reliably verified; preserve all other errors.

Example of an idempotent delete policy defined at the service layer:

```java
import javax.naming.Name;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.LdapTemplate;

public final class DirectoryPersonRemoval {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonRemoval(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void removeIfPresent(Name relativeDn) {
        try {
            ldapTemplate.unbind(relativeDn);
        } catch (NameNotFoundException ex) {
            // Valid only if the API defines "already absent" as success
            // and relativeDn has been confirmed to be within the allowed scope.
        }
    }
}
```

With untrusted input, validate or constrain the DN before passing it to delete operations. Never use a "catch everything and ignore" pattern for deleting users or groups.

### 7.4. Renaming / Moving OU

`rename(oldDn, newDn)` requires the source DN to exist. For the target DN, the server must also check the parent and collisions. Thus, `NameNotFoundException` may involve **the source or the target's parent**; log both DNs with sensitive parts redacted and distinguish this from `NameAlreadyBoundException` when the destination collides.

## 8. Systematic Diagnosis of `32`

When a service reports `org.springframework.ldap.NameNotFoundException`, follow this sequence:

1. **Identify the operation:** `lookup`, `search`, Add (`bind`), `modify`, `unbind`, or `rename`. The operation determines which DN is the "object that must exist".
2. **Check the package:** JNDI checked exception or Spring LDAP runtime exception? Inspect `cause` if the error was wrapped by an API/adapter layer.
3. **Verify server/partition:** endpoint, port, base DN, tenant/domain, selected replica, connection health, and TLS. TLS errors typically manifest as `CommunicationException` instead of `32`.
4. **Reconstruct the DN safely:** check escaping, relative/full DN, OU, RDN, parent, and entry relocation. Never compare DNs via ad-hoc string manipulation.
5. **Separate search base from filter:** if the base does not exist, fix configuration; if the base exists and the filter does not match, check business logic, scope, and ACLs.
6. **Check permissions and data consistency:** does the bind account have read/search permissions; does the entry live on another server or an un-replicated replica?
7. **Decide response and observability:** is a missing DN valid per business rules, should `Optional.empty()`/`404` be returned, or should a configuration error be raised? Log correlation ID, operation type, and error category.

An LDAP response may include `matchedDN` (the closest ancestor name the server could resolve) in some `noSuchObject` cases. This is helpful evidence showing at which level the DN failed, though it can be empty/absent depending on the server and permissions. Do not rely solely on `matchedDN` or parse unstable error message strings for business decisions.

### 8.1. Quick Classification Table

| Observation | Causes to Check | Primary Action |
| --- | --- | --- |
| `lookup` DN reports `32` | Wrong RDN, entry deleted/renamed, different replica | Check DN, parent, and timing of changes |
| `search` filter matches nothing with no error | Filter/scope, entry not yet created, ACL | Return empty result if contract allows |
| `search` base reports `32` | Missing OU/base or wrong partition | Fix base/config; do not silently ignore |
| Add reports `32` | Parent DN does not exist yet | Check provisioning order and OU structure |
| Add reports `68` | Target entry already exists | Check duplicates, handle conflict |
| Update/delete reports `32` | Entry deleted/renamed or stale ID | Review update mechanism and concurrency |
| Code `50` or `NoPermissionException` | Bind identity lacks permissions | Review ACLs; do not mechanically convert to `404` |
| `CommunicationException` | DNS/TCP/TLS/server disconnected | Report infrastructure error, check network/TLS |
| Many queries suddenly "missing" after failover | Wrong server/replica, replication lag | Check routing and sync status |

## 9. Retry, Data Consistency, and Result Reliability

Typically `NameNotFoundException` is **not a transient error**: if the DN or search base is wrong, retrying with the same input will repeat the failure. There are exceptions, such as:

- A write just succeeded on replica A, but a subsequent read hits replica B before replication catches up (*replication lag*).
- Data is created asynchronously in a provisioning workflow with an explicit pending state.
- An entry is moved to a new OU by a process while the client has not yet refreshed its location.

When the system **explicitly knows** it is waiting for synchronization, a **bounded** retry with backoff and overall timeout can be used while measuring real lag. Never apply blanket retries on every `32` error. If read-after-write consistency is required, consider routing to the appropriate primary server or designing workflows that await completion states.

For write operations, losing the connection after sending the command does not prove the server did not execute it. Verify state before retrying to avoid duplicate Adds, accidental deletes, or double updates.

## 10. Testing "Entry Not Found" Scenarios

Unit tests with a mocked `LdapTemplate` can verify exception handling policy. Integration tests against an LDAP test server or isolated environment configured with realistic schemas/ACLs verify real provider and server behavior.

| Test Case | Expected Result |
| --- | --- |
| `lookup` on existing DN | Returns mapped data |
| `lookup` on non-existent DN | Service returns `Optional.empty()` if contracted like the example |
| `lookup` on existing entry missing mandatory attribute | Reports data error; does not disguise as not found |
| `search` in existing OU, non-matching filter | Empty list |
| `search` in non-existent OU | Exception surfaces unless explicitly configured to ignore |
| `search` with wrong scope or filter | Detects scope/logic bug instead of assuming missing entry |
| Add under non-existent parent DN | Reports missing parent; does not retry as-is |
| Add at existing DN | `NameAlreadyBoundException`, not confused with `NameNotFoundException` |
| Delete already non-existent entry | Follows idempotent policy or returns not found |
| `CommunicationException` / `NoPermissionException` | Not turned into `Optional.empty()` |
| Read immediately after write across replicas | Verifies consistency and bounded retry if system allows |

Never use real production LDAP data or real credentials in examples/tests. When integrating with Active Directory or directories using referrals, check query policies and partial result signals; avoid asserting "does not exist" when unqueried domains or partitions remain.

## 11. Common Design Mistakes

1. **`catch (Exception)` and returning an empty list.** It hides connection, ACL, schema, or filter bugs.
2. **Mistakenly catching `javax.naming.NameNotFoundException` around `LdapTemplate`.** Spring LDAP typically converts it to `org.springframework.ldap.NameNotFoundException`.
3. **Using `lookup` like `search`.** `lookup` accesses a specific DN, not a filter across multiple entries.
4. **Enabling `ignoreNameNotFoundException` globally** just to "stop errors", causing missing search bases to be misinterpreted as empty results.
5. **Concatenating DN or filter strings from input**, causing escaping bugs and LDAP injection risk.
6. **Guessing relative DN vs. full DN**, especially when `ContextSource` already has a base.
7. **Confusing LDAP `32` with `49` or `50`.** Non-existence, authentication failure, and missing permissions require distinct handling.
8. **Infinite retries after `32`** when the OU/config is wrong instead of fixing the root cause.
9. **Idempotent delete that swallows all exceptions.** A missing DN can only be treated as success when business rules and operation scope allow it.
10. **Treating an empty result as global proof.** Wrong scope, restricted permissions, or un-synced replicas can yield the same observation.

## 12. Self-Check

**Question 1.** Do `lookup("uid=mai,ou=people")` and `search` under `ou=people` with filter `(uid=mai)` produce the same result when `uid=mai` does not exist?

**Answer:** Not necessarily. `lookup` typically throws `NameNotFoundException`; `search` with a valid base typically returns an empty list.

**Question 2.** What might `search` in `ou=staff` reporting LDAP `32` tell you?

**Answer:** The search base `ou=staff` or a required DN component does not exist on the queried server/partition; verify the base and configuration before concluding no users exist.

**Question 3.** An Add command for a new user reports `NameNotFoundException`: is the fact that the new entry does not exist yet the error?

**Answer:** No; the absence of the new entry is normal before Add. Check the **parent DN** and the path being created.

**Question 4.** Should every `NameNotFoundException` automatically map to `404`?

**Answer:** No. Looking up a resource may suit `404`, whereas a deleted search base/OU is a configuration error, and write operations need their own semantics.

**Question 5.** When can retrying `NameNotFoundException` be reasonable?

**Answer:** When there is clear evidence of asynchronously created data or replication lag, with a bounded timeout and retry count; do not retry every code `32` by default.

**Question 6.** Why must you use `LdapNameBuilder` and query/filter builders?

**Answer:** DNs and search filters have different escaping rules; using the proper builder avoids malformed paths and reduces injection risk.

## 13. References

- [Java SE JNDI — `NameNotFoundException`](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/NameNotFoundException.html): checked exception when a name cannot be resolved.
- [Java SE JNDI — `NamingException`](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/NamingException.html): resolved/remaining name details and root cause.
- [Spring LDAP API — `NameNotFoundException`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/NameNotFoundException.html): corresponding runtime exception.
- [Spring LDAP API — `LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): lookup, search, bind, modify, unbind, and ignore name-not-found.
- [Spring LDAP API — `LdapNameBuilder`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapNameBuilder.html): DN construction and RDN value escaping.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `ContextSource` configuration, searching with query builder, ODM, and directory access.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search, Add, Modify, Delete, and `resultCode` `noSuchObject`.

**Remember:** `NameNotFoundException` indicates that a required object or name component was not found, but **its business meaning depends on the operation**. Distinguish the target DN from the search base and parent DN; convert to "not found" only when it belongs in the contract, while preserving signals for configuration, permission, and connection errors.
