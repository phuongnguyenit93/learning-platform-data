# NameAlreadyBoundException and Creation Conflicts

In **Spring LDAP**, applications commonly create users, groups, or organizational units (OUs) using `LdapTemplate.bind(...)`, `LdapClient`, or an Object-Directory Mapping (ODM) layer. When an entry already exists at the target distinguished name (**DN**), the LDAP server typically returns **`entryAlreadyExists` (resultCode `68`)**. JNDI and Spring LDAP represent this error with `NameAlreadyBoundException`. This scenario is important because it can reflect duplicate data, two concurrent creation requests, or replaying a command after losing a network response.

This lesson belongs to the **Exception** chapter of the **SPRING_LDAP** module. We will cover exception identification, DN uniqueness scope, Add operations via `LdapTemplate`, designing APIs with conflict semantics, concurrency testing, and safe retry handling. Examples assume `ContextSource` is already configured with the LDAP server connection, base DN, and an appropriately authorized account. These concepts also apply when using `LdapClient` or ODM, even though specific API signatures differ.

## 1. Expected Outcomes

After this lesson, learners will be able to:

1. Identify `javax.naming.NameAlreadyBoundException` and `org.springframework.ldap.NameAlreadyBoundException`, and understand how they differ from Spring DAO's `DuplicateKeyException`.
2. Explain why the server returns LDAP code `68` when creating an entry with an **existing DN**, and why reusing a `uid` value in a different OU does not necessarily cause `68`.
3. Use `LdapNameBuilder` to construct a DN, prepare `objectClass`/attributes, and call `LdapTemplate.bind(...)`.
4. Design `409 Conflict`, `create-if-absent`, and idempotency handling without masking authorization, schema, or connection errors.
5. Understand race conditions when checking existence before creation, as well as cases where an Add command succeeded even though the application never received the response.
6. Test error differentiation across `68`, `32`, `50`, `65`, and concurrent execution scenarios.

## 2. What Does "Already Bound" Mean in LDAP?

LDAP stores entries in a directory tree. Each entry has a **distinguished name** (DN), the address distinguishing it from all other entries within the same directory context.

Example:

```text
dc=example,dc=org
└── ou=people
    ├── uid=an
    └── uid=binh
```

If the server already holds `uid=an,ou=people,dc=example,dc=org`, a request to add another entry at the **same DN** will be rejected. For LDAP Add, the typical flow is:

```text
Application
   │
   │ LDAP AddRequest
   │ DN = uid=an,ou=people,dc=example,dc=org
   ▼
LDAP server
   ├── DN absent; parent, schema, ACL valid → success (0)
   └── DN already exists                     → entryAlreadyExists (68)
                                              │
                                              ▼
                                    JNDI NameAlreadyBoundException
                                              │
                                              ▼
                                    Spring LDAP NameAlreadyBoundException
```

### 2.1. The DN Is the Point of Conflict, Not Just the `uid` Value

The two DNs below are **different**:

```text
uid=an,ou=people,dc=example,dc=org
uid=an,ou=contractors,dc=example,dc=org
```

Therefore, both can coexist if the directory structure and schema allow it. LDAP **does not guarantee `uid` uniqueness across the entire directory tree by default**. If an application requires each `uid` to appear only once across multiple OUs, a suitable uniqueness mechanism is needed: DN naming rules, server-supported uniqueness overlays/plugins, or an identity store with reliable constraints and synchronization. A single `search` before Add is insufficient to enforce a global constraint in multi-writer environments.

Nor should DNs be compared using `String.equals(...)`: DN syntax allows escaping, equivalent representations, and schema/server-dependent matching rules. Use `javax.naming.ldap.LdapName` or `LdapNameBuilder` and let the server enforce naming rules.

### 2.2. Distinguishing LDAP Authentication Bind from `LdapTemplate.bind`

The term *bind* has two easily confused meanings:

| Operation | Purpose | Typical Error |
| --- | --- | --- |
| **LDAP BindRequest** | Authenticate an identity using principal/DN and credentials | `AuthenticationException`, typically LDAP code `49` when credentials are rejected |
| **`LdapTemplate.bind(...)`** | Create a new entry; performs an LDAP **AddRequest** under the hood | `NameAlreadyBoundException`, typically code `68` when the DN already exists |

Do not use `LdapTemplate.bind(...)` to verify passwords, and do not conclude that `NameAlreadyBoundException` is a login failure. Before executing Add, `ContextSource` may have bound to authenticate the service account. Errors during that connection/authentication step must be classified separately from entry creation errors.

## 3. Two `NameAlreadyBoundException` Classes

| Class | System Layer | Checked/Runtime | How It Appears |
| --- | --- | --- | --- |
| `javax.naming.NameAlreadyBoundException` | JNDI | **Checked**, extends `javax.naming.NamingException` | When calling `DirContext.bind` or `createSubcontext` directly |
| `org.springframework.ldap.NameAlreadyBoundException` | Spring LDAP | **Runtime**, extends `org.springframework.ldap.NamingException` | When `LdapTemplate` translates JNDI errors into the Spring LDAP hierarchy |
| `org.springframework.dao.DuplicateKeyException` | Spring DAO | **Runtime**, under `DataIntegrityViolationException` | If an adapter/framework uses a DAO contract and explicitly translates duplicate-identity errors into this class |

When using `LdapTemplate`, catch **`org.springframework.ldap.NameAlreadyBoundException`**:

```java
import org.springframework.ldap.NameAlreadyBoundException;

try {
    ldapTemplate.bind(relativeDn, null, attributes);
} catch (NameAlreadyBoundException ex) {
    // DN already exists according to the LDAP server response.
}
```

When writing direct JNDI code, catch `javax.naming.NameAlreadyBoundException`. Spring LDAP provides translation via `LdapUtils.convertLdapException(javax.naming.NamingException)`; it does not convert all LDAP errors into `org.springframework.dao.DataAccessException`.

**Do not infer from class names:** `NameAlreadyBoundException` is not synonymous with `DuplicateKeyException`. In an application with a unified DAO adapter, the team *may* intentionally map between the two types, but this must be an explicit design decision that preserves `cause`.

## 4. Creating an Entry with `LdapTemplate.bind(...)`

Assume:

- `ContextSource` uses base DN `dc=example,dc=org`.
- OU `ou=people,dc=example,dc=org` already exists.
- The application's technical account has permission to add entries in that OU.
- The server supports the `inetOrgPerson` schema (common across many LDAP servers, though Active Directory or other vendor schemas may require different objectClasses and attributes).

Example creating a user via relative DN while classifying conflicts:

```java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.SchemaViolationException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryPersonWriter {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void create(String uid, String commonName, String surname) {
        if (uid == null || uid.isBlank()
                || commonName == null || commonName.isBlank()
                || surname == null || surname.isBlank()) {
            throw new IllegalArgumentException(
                    "uid, commonName, and surname are required");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        Attribute objectClasses = new BasicAttribute("objectClass");
        objectClasses.add("top");
        objectClasses.add("person");
        objectClasses.add("organizationalPerson");
        objectClasses.add("inetOrgPerson");

        Attributes attrs = new BasicAttributes(true);
        attrs.put(objectClasses);
        attrs.put("uid", uid);
        attrs.put("cn", commonName);
        attrs.put("sn", surname);

        try {
            // Spring LDAP "bind": LDAP AddRequest to CREATE an entry.
            ldapTemplate.bind(dn, null, attrs);
        } catch (NameAlreadyBoundException ex) {
            throw new PersonAlreadyExistsException(
                    "Entry at the requested DN already exists", ex);
        } catch (SchemaViolationException ex) {
            throw new IllegalStateException(
                    "Data does not satisfy the LDAP schema", ex);
        } catch (NoPermissionException ex) {
            throw new IllegalStateException(
                    "Application account is not permitted to create entries", ex);
        }
    }

    public static final class PersonAlreadyExistsException
            extends RuntimeException {
        public PersonAlreadyExistsException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

In production applications, `PersonAlreadyExistsException` can be defined as a standalone domain-layer class rather than a nested class as in the example. The HTTP layer maps the domain exception to an appropriate response; internal code avoids direct HTTP dependencies.

### 4.1. Why Use `LdapNameBuilder`?

Concatenating a DN string from user data breaks when `uid` contains commas, plus signs, equals signs, or characters requiring escaping. `LdapNameBuilder` produces RDNs with proper escaping:

```java
// Avoid:
String dn = "uid=" + uidFromRequest + ",ou=people";

// Prefer:
Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", uidFromRequest)
        .build();
```

DNs produced by `LdapNameBuilder` must still be validated against the application's identifier rules: syntactically valid escaping **does not replace** length validation, character policies, or business uniqueness checks.

### 4.2. Relative DNs and Base DN

With `ContextSource` configured with base `dc=example,dc=org`, the DN passed to `LdapTemplate.bind(...)` is usually **`uid=an,ou=people`**, i.e., a DN relative to the base. Passing `dc=example,dc=org` manually when the API already applies the base can produce an invalid name or fail to locate the parent.

Conversely, APIs such as `ContextSource.getContext(principal, credentials)` for authentication bind typically take the **full DN of the principal** per their specific contract. Always verify the API contract and `ContextSource` base conventions rather than using one DN format for every operation.

### 4.3. Schema and Required Attributes

The example uses the objectClass chain:

```text
top → person → organizationalPerson → inetOrgPerson
```

In common schemas, `person` requires `cn` and `sn`, while `uid` can serve as the RDN with `inetOrgPerson` when supported by server configuration. When a required attribute is missing or schema rules are violated, the server may return `objectClassViolation (65)` and Spring LDAP may throw `SchemaViolationException`.

**Do not treat `SchemaViolationException` as a duplicate**. If the server lacks an objectClass or enforces different RDN constraints, adjust the entry model to match the server. For Active Directory, creating a user object follows a distinct schema/attribute process and cannot simply copy the `inetOrgPerson` example verbatim and expect it to work.

## 5. Creation Conflicts: More Than One Failure Type

When calling Add, the following errors are easily lumped together as "duplicate user":

| LDAP Result Code / Error Group | Typical Spring LDAP Exception | Practical Meaning | Handling Approach |
| --- | --- | --- | --- |
| `68` — `entryAlreadyExists` | `NameAlreadyBoundException` | Target DN is already taken | Handle conflict; review business semantics and idempotency |
| `32` — `noSuchObject` | `NameNotFoundException` | Parent DN or required tree branch does not exist | Check OU, base DN, provisioning order |
| `50` — `insufficientAccessRights` | `NoPermissionException` | Bind identity lacks Add permission | Fix ACLs or technical account |
| `65` — `objectClassViolation` | `SchemaViolationException` | Wrong `objectClass` or missing required attributes | Fix schema/payload |
| `19` / `21` — constraint/syntax | `InvalidAttributeValueException` | Attribute value violates constraints | Fix/validate value |
| `34` — invalid DN syntax | `InvalidNameException` | Malformed DN | Use DN builder and validate input |
| `49` — invalid credentials | `AuthenticationException` | Failed to bind the operational account | Check principal/credentials and account policy |
| Socket, TLS error, or server unavailable | `CommunicationException` / `ServiceUnavailableException` | Cannot reliably confirm Add outcome | Check connection and state before retrying |

A single operation can violate multiple conditions—for instance, the DN already exists and the account lacks Add permission. **The server decides the actual error code** according to its evaluation order and policies. Never assume every server prioritizes returning `68` in all situations.

### 5.1. `68` and `32` Point in Opposite Directions

```text
Add uid=an,ou=people,dc=example,dc=org
         │
         ├── ou=people does not exist yet
         │      └── noSuchObject (32), typically NameNotFoundException
         │
         └── ou=people exists
                ├── uid=an absent → can create if schema/ACL valid
                └── uid=an exists → entryAlreadyExists (68)
```

Do not automatically create the parent upon receiving `32` unless the provisioning workflow explicitly has permission and policy to create containers. Nor should you delete the existing entry to "resolve" `68`; that entry may belong to another user or workflow.

### 5.2. Conflicts When Changing a DN

Besides Add, renaming or moving an entry via `rename(oldDn, newDn)` can hit a conflict if the **target DN already exists**. The server may return code `68`. When the source DN or target parent does not exist, code `32` applies instead. Inspect both source and target DNs; do not assume every `NameAlreadyBoundException` comes from creating a new entry.

## 6. Is Checking Existence Before Creation Enough?

A common pattern is:

```text
1. lookup("uid=an,ou=people")  → absent
2. bind("uid=an,ou=people")    → create new
```

This can help surface information early, but it **does not guarantee conflict avoidance** due to a race condition (*time-of-check to time-of-use*, TOCTOU).

```text
Time           Request A                      Request B
────           ─────────                      ─────────
T1             lookup(uid=an) → absent
T2                                            lookup(uid=an) → absent
T3             LDAP Add(uid=an) → success (0)
T4                                            LDAP Add(uid=an) → 68
T5             Return created                 Return conflict
```

Both requests observe "not yet present", yet only one Add can succeed at the same DN. Therefore:

- **The final decision must rely on the LDAP Add result**, not merely on a preceding `lookup` or `search`.
- Catching `NameAlreadyBoundException` is expected behavior in systems where multiple requests or instances create data concurrently.
- Do not rely on `synchronized` within a single JVM for global protection: the application may run across multiple instances, or external writers may exist.
- If uniqueness is required **by the `uid` attribute across multiple OUs**, Add at the same DN does not enforce that requirement. Design uniqueness policies at the appropriate layer.

A precheck step can still help reduce unnecessary write attempts and provide clearer messages; however, `68` handling **at the actual creation command** is mandatory.

## 7. Designing Two Contracts: Create-Only vs. Create-If-Absent

The same `NameAlreadyBoundException` can be handled differently depending on business requirements. Clearly distinguish the following two contracts.

### 7.1. Create-Only: Existing Entry Is a Conflict

Consider a `POST /people` endpoint where the client chooses the `uid` identifier:

1. On creation success: return **`201 Created`** and a reference to the new resource.
2. When the DN already exists and it is unclear whether it came from the same creation intent: return **`409 Conflict`**.
3. Do not automatically return `201` on `68`; the current request might not have created anything.

A controller can catch `PersonAlreadyExistsException` from the service and map it to `409`. Do not expose raw LDAP messages or sensitive DNs:

```json
{
  "code": "PERSON_ALREADY_EXISTS",
  "message": "User identifier is already in use",
  "requestId": "req-7f2a"
}
```

`requestId` is an example request correlation token containing no passwords, full DNs, or unnecessary identifying details. Expose conflict specifics only when the caller is authorized to know; in public registration flows, overly specific messages can aid user enumeration.

### 7.2. Create-If-Absent: Existing Entry Can Be a Valid Outcome

A periodic sync job may require **"ensure the entry exists"** rather than "must create a brand-new entry":

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.core.LdapTemplate;

public final class DirectoryCreateIfAbsent {
    private final LdapTemplate ldapTemplate;

    public DirectoryCreateIfAbsent(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public enum Outcome { CREATED, ALREADY_PRESENT }

    public Outcome ensureCreated(Name dn, Attributes attributes) {
        try {
            ldapTemplate.bind(dn, null, attributes);
            return Outcome.CREATED;
        } catch (NameAlreadyBoundException ex) {
            // Appropriate only when the requirement is truly "ensure an entry exists at this DN".
            // Does not verify whether existing content matches requested content.
            return Outcome.ALREADY_PRESENT;
        }
    }
}
```

This code **does not verify the contents of the existing entry**. Use it only when the contract truly accepts *any valid entry at that DN* or when a separate verification/reconciliation step runs.

If business logic requires confirming the same person and matching data, re-read and **compare meaningful identifying/attribute fields**, while verifying ownership and creation source. Two entries sharing `uid` or `cn` do not necessarily represent the same request. Never overwrite existing data to make them "match" unless the caller is authorized to update it.

### 7.3. Building True Idempotency

**Idempotency** means repeating **the exact same valid request** causes no duplicate side effects beyond the first execution. That **does not mean** every `NameAlreadyBoundException` can be treated as success.

There are two situations:

- **Resending the same request:** A client times out and resends a `POST` with the same idempotency key and payload. If the system maintains a consistent request/key state store, it can return the result of the original creation.
- **Two different requests targeting the same DN:** Two actors have different payloads or ownership. This is a genuine conflict and must not be treated as success merely because the DN now exists.

A resilient design typically looks like:

```text
Client request + idempotency key
                 │
                 ▼
Check key against consistent state store
                 │
        ┌────────┴────────┐
  Already processed   Not yet processed
        │                 │
  Return recorded     Record request
  result              and perform LDAP Add
                          │
                   ┌──────┴───────┐
                 success          68
                   │               │
             Store result     Verify state /
             by key           distinguish conflict
```

Storing the key and creating the LDAP entry usually **do not share an ACID transaction**. Thus, the architecture must handle the state "LDAP entry created, request result not yet saved" through reconciliation or compensating workflows. Never promise exactly-once semantics via a simple key store alone if the two systems lack consistent coordination.

If complex replay handling is unnecessary, catching `68` and returning `409` is the cleaner option for create-only APIs.

## 8. Network Error After Add: Do Not Retry Blindly

The trickiest scenario is not when the server explicitly returns `68`, but when **the application sends Add and loses the connection before receiving the response**:

```text
Application                    LDAP server
    │                               │
    ├────── Add(uid=an) ───────────>│
    │                               ├─ Entry created successfully
    │<───── response lost ──────────X
    │
    ├─ CommunicationException
    │
    └─ If resending Add(uid=an) ────> 68 (already exists)
```

A `CommunicationException` or timeout **does not prove** the server failed to create the entry. If you retry immediately, the second attempt may receive `NameAlreadyBoundException`. Even then, you cannot automatically assume the existing entry was created by the first request: another writer could have created the same DN.

Safe handling approach:

1. Distinguish whether the operation was **sent** or failed **before sending**; the application cannot always know with certainty.
2. When the outcome is indeterminate, re-read the DN state if authorized, respecting the consistency/replication model supported by the system.
3. Cross-check identifying fields, ownership, version, or a reliable idempotency key (if supported by the data model).
4. If you confirm with certainty that the prior request created the entry, return a consistent success result per contract.
5. If the data differs or provenance cannot be proven, treat it as a conflict or pending reconciliation; avoid silent overwrites.

In particular, an **LDAP read on another replica** may temporarily not see a newly created entry due to replication lag. A `lookup` finding "not present" right after a timeout does not guarantee the previous Add failed. Retry policies must consider read-after-write guarantees, server routing, and wait deadlines.

### 8.1. When Is Retrying Reasonable?

| Scenario | Retry the Exact Add Command? | Explanation |
| --- | --- | --- |
| Server explicitly returns `68` | **No** | DN already exists; this is a conflict or already-present state |
| Server returns `32` due to missing parent DN | **No** | Must fix directory tree or provisioning workflow |
| Server returns `65` due to invalid schema | **No** | Must fix payload or schema |
| Server returns `50` due to missing permissions | **No** | Must fix ACLs/identity |
| Connection error **before sending** confirmed to have no side effects | Conditionally | Bounded retry with backoff/timeout |
| Connection lost **after sending** or uncertain whether server received it | Not automatically | Must verify state/idempotency first |
| Same request resent with an already completed key | Do not execute a new Add | Return the result recorded for that idempotency key |

Never configure unbounded retries for `NameAlreadyBoundException`. An error confirmed to be a duplicate will not be resolved by repeating the same Add.

## 9. Diagnosing Conflicts in Operations

A message like `LDAP: error code 68 - entryAlreadyExists` is only a starting point. Analyze systematically:

1. **Identify the actual operation:** Add or rename; an auth bind is not an Add.
2. **Confirm the exception type:** `javax.naming.NameAlreadyBoundException` (JNDI) or `org.springframework.ldap.NameAlreadyBoundException` (Spring LDAP).
3. **Inspect server and base DN:** host/port, OU, `ContextSource` base, relative vs. absolute DN, replication, and referrals. A misconstructed DN can fail at an unexpected location.
4. **Check business identifiers:** `uid`, internal key, source system, and DN owner. A DN collision in one OU does not prove an identifier collision across the whole system.
5. **Check concurrency:** are multiple requests, batch provisioning jobs, schedulers, or multiple instances creating entries simultaneously?
6. **Assess request replay likelihood:** client timeout, gateway retry, message broker redelivery, or workflow retry after an outage?
7. **Make the decision:** `409`, `ALREADY_PRESENT` per contract, idempotency reconciliation, or adjusting creation/routing logic.

Log structurally: `operation=ldap-add`, exception type, LDAP resultCode if available, directory system, request ID, duration, and retry/reconciliation status. **Never log passwords, tokens, bind secrets, sensitive attributes, or full DNs containing PII unnecessarily.** When DN tracing is needed, log an internal ID or redacted value per policy.

### 9.1. Conflict Caused by DN or Attribute Uniqueness?

An LDAP server may be configured with a plugin/overlay or custom constraint enforcing uniqueness on an attribute like `uid` across a scope. Violating that mechanism **may return an error code other than `68`**, depending on implementation and server rules. Never build logic assuming every `uid` collision returns `NameAlreadyBoundException`.

**Design uniqueness scope up front:** if using `uid` as the RDN under a fixed OU, a `uid` collision within that OU becomes a DN conflict. If multiple OUs exist, define another global identifier strategy or enforce constraints in the server/authoritative store.

### 9.2. Conflicts and Access Control

Never use a high-privilege account to automatically overwrite an entry created by another account just to clear error `68`. ACLs must still be enforced for updates or deletions. Furthermore, HTTP callers should not necessarily be told that a specific username or DN already exists. For public registration APIs, responses may need to stay neutral to mitigate enumeration risks, while internal layers retain accurate conflict classification.

TLS/StartTLS and pooling must still be configured securely. Certificate failures are not duplicates, and misusing pooled authenticated contexts across requests can execute Add commands under an unintended identity.

## 10. Properly Testing Conflict Behavior

Unit tests are useful to verify that a service maps exceptions accurately and does not swallow unrelated errors. Integration tests with an LDAP server or isolated test environment verify real server behavior, schemas, ACLs, DN normalization, and concurrency.

| Test Case | Expected Behavior |
| --- | --- |
| Create new DN, valid schema/ACL | Add succeeds; verify entry is present |
| Create **the same DN** again | Receive `NameAlreadyBoundException` or equivalent conflict outcome |
| Two concurrent requests creating the same DN | At most one Add succeeds on the server; the other receives conflict |
| Same `uid` in two different OUs | Not treated as DN duplicate by default; depends on server/app uniqueness policy |
| Create entry under non-existent OU | Missing parent error (typically `NameNotFoundException`), not confused with `68` |
| Create entry missing `cn` / `sn` required by schema | Schema/validation error; no blind retry |
| Create entry using under-privileged account | ACL error; do not return "user already exists" |
| Invalid technical account credentials | Auth/connection error; not confused with Add conflict |
| Create-only hits `68` | Returns appropriate domain/conflict exception; does not overwrite entry |
| Create-if-absent hits `68` | Accepts `ALREADY_PRESENT` only per contract; reconciles when needed |
| Timeout after successful Add | Reconciles state rather than unconditionally replaying write |
| Retry request with different idempotency key | Does not merge two distinct creation intents just because payloads match |

### 10.1. Unit Test Example for Create-Only Policy

Using Mockito to demonstrate that **the Spring LDAP exception is caught and translated into a domain error**, while other LDAP exceptions propagate. Setup and generic JUnit/Mockito boilerplate outside this case are omitted:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;

import javax.naming.Name;
import javax.naming.directory.Attributes;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.core.LdapTemplate;

class DirectoryPersonWriterTest {
    @Test
    void duplicateDnIsMappedToDomainConflict() {
        LdapTemplate template = mock(LdapTemplate.class);
        // LdapTemplate.bind(...) returns void in the API used in this example.
        doThrow(new NameAlreadyBoundException(
                new javax.naming.NameAlreadyBoundException("Entry already exists")))
                .when(template)
                .bind(any(Name.class), isNull(), any(Attributes.class));

        DirectoryPersonWriter writer = new DirectoryPersonWriter(template);

        assertThrows(
                DirectoryPersonWriter.PersonAlreadyExistsException.class,
                () -> writer.create("an", "An Nguyen", "Nguyen")
        );
    }
}
```

The unit test above does not verify atomicity on the LDAP server; that requires an integration test with **two concurrent Add tasks** asserting the final entry count after completion. Never create LDAP entries in a production directory just to test error `68`.

## 11. Practice Exercises

Suppose a system has `ou=people` and `ou=contractors`. Two concurrent processes receive requests to create `uid=lan`:

**Exercise 1 — Identify the conflict type.** Process A successfully Adds `uid=lan,ou=people`, and B Adds the same DN and receives `68`. Identify the corresponding JNDI and Spring LDAP exceptions.

**Suggested Answer:** `javax.naming.NameAlreadyBoundException` is converted by Spring LDAP into `org.springframework.ldap.NameAlreadyBoundException`.

**Exercise 2 — Uniqueness scope.** If B adds `uid=lan,ou=contractors`, is `68` guaranteed to happen?

**Suggested Answer:** No. The two DNs are different. If the system prohibits duplicate `uid` values across multiple OUs, a separate uniqueness mechanism for that business scope is required.

**Exercise 3 — Precheck and race.** Both A and B look up the DN and see it does not exist. Why can B still receive `68`?

**Suggested Answer:** The check result becomes stale before B executes Add; the server evaluates Add against current state.

**Exercise 4 — Distinguish `32` and `68`.** Adding `uid=lan,ou=missing` when `ou=missing` does not exist yet will produce an existing-DN conflict or a missing-parent error?

**Suggested Answer:** Typically missing parent (`noSuchObject` / `NameNotFoundException`), not `NameAlreadyBoundException`.

**Exercise 5 — Lost response after Add.** A client times out, resends the same request, and receives `68`. Can it immediately return "previously created successfully"?

**Suggested Answer:** Not automatically; state, provenance, and request idempotency must be verified to avoid claiming an entry created by another writer.

**Exercise 6 — HTTP handling.** Why might a public signup endpoint withhold the message "uid=lan already exists" even when the backend detects `68`?

**Suggested Answer:** Overly detailed responses can enable account enumeration; security policies and API contracts must be respected while the backend retains accurate diagnostics.

## 12. Common Mistakes

1. **Confusing `LdapTemplate.bind` with authentication bind.** One API is LDAP Add, while authentication bind verifies credentials.
2. **Only checking existence before creation.** Race conditions can still produce `68`.
3. **Treating every identical `uid` as the same DN.** The DN also depends on the OU and directory branch.
4. **Catching `org.springframework.dao.DuplicateKeyException` around `LdapTemplate`** and assuming `68` errors are handled. Spring LDAP normally throws `org.springframework.ldap.NameAlreadyBoundException`.
5. **Updating or deleting the existing entry upon seeing `68`.** This can overwrite or destroy another actor's data.
6. **Returning success upon seeing `68` without reconciliation.** A duplicate does not prove the earlier request succeeded.
7. **Retrying immediately after losing connection on Add.** The server may have already processed it, so state verification is required.
8. **Lumping `32`, `50`, and `65` into duplicate errors.** Those represent distinct categories for parent, ACL, and schema.
9. **Building DNs with raw input string concatenation.** Easily breaks escaping or opens injection vulnerabilities.
10. **Logging full DNs, credentials, and diagnostic messages.** Can expose user data and directory structure.

## 13. References

- [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511): Add/ModifyDN rules, resultCode `entryAlreadyExists (68)`, `noSuchObject (32)`, and other error codes.
- [Java SE API — `javax.naming.NameAlreadyBoundException`](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/NameAlreadyBoundException.html): JNDI checked exception when a name is already bound.
- [Spring LDAP API — `NameAlreadyBoundException`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/NameAlreadyBoundException.html): Spring LDAP runtime exception.
- [Spring LDAP API — `LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `bind`, `lookup`, `rename`, and exception translation.
- [Spring LDAP API — `LdapNameBuilder`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapNameBuilder.html): building DNs from escaped RDNs.
- [Spring LDAP API — `LdapUtils`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapUtils.html): translating `javax.naming.NamingException` to Spring LDAP exceptions.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `ContextSource` configuration, `LdapTemplate` operations, searching, and ODM.

**Remember:** `NameAlreadyBoundException` is the typical signal when the **target DN already exists** during an Add or rename request. The server is authoritative for deciding conflicts at write time; prechecks never replace exception handling. Converting the error to `409 Conflict`, `ALREADY_PRESENT`, or an idempotent response must be grounded in the business contract and evidence of actual state, especially after network failures or replayed requests.
