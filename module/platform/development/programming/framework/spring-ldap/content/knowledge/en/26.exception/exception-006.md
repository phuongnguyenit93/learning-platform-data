# AttributeInUseException and Schema Violations

When a **Spring LDAP** application adds a value to an entry's attribute, the server may reject it because **the value already exists**, the attribute does not permit a second value, or the data violates the **LDAP schema**. These scenarios look similar at the UI layer ("failed to save"), yet their root causes and remediation differ drastically. Catching the wrong exception or replacing an add-value command with a full-replace command can wipe out data currently in use by others.

This lesson belongs to the **Exception** chapter of the **SPRING_LDAP** module. The focus is on `AttributeInUseException`, LDAP code `attributeOrValueExists (20)`, related schema errors, and updating entries with `LdapTemplate.modifyAttributes`. These principles are equally essential when using `LdapClient` or Object–Directory Mapping (ODM), in the context of `ContextSource`, DNs, filters, authentication, TLS, pooling, and safe LDAP testing.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish `javax.naming.directory.AttributeInUseException` from `org.springframework.ldap.AttributeInUseException`.
2. Explain when an LDAP **Modify Add** operation receives code `20`, and how it differs from codes `19`, `21`, or `65`.
3. Choose the right operation among `DirContext.ADD_ATTRIBUTE`, `REPLACE_ATTRIBUTE`, and `REMOVE_ATTRIBUTE` when using `ModificationItem`.
4. Handle "value already exists" per business contract without masking permission, missing entry, or schema errors.
5. Avoid read–check–write race conditions and prevent data-corrupting retries after lost network responses.
6. Design test suites covering duplicate values, single-valued/multi-valued attributes, schemas, ACLs, and concurrent updates.

## 2. LDAP Entries, Attributes, and Schema

An LDAP entry has a **distinguished name (DN)** identifying its position in the directory tree and a set of attributes. Each attribute has a name/`attributeType` and one or more values, depending on the schema.

Example group entry:

```ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: uid=an,ou=people,dc=example,dc=org
member: uid=binh,ou=people,dc=example,dc=org
```

In many LDAP schemas, `groupOfNames` requires `cn` and at least one `member`. `member` is a **multi-valued** attribute holding member DNs. With a multi-valued attribute, adding **one new value** differs from **replacing the entire value set**; confusing the two operations can remove other members from the group.

Key schema rules:

| Concept | Meaning | Possible Error |
| --- | --- | --- |
| `objectClass` | Defines entry type and permitted/required attribute set | `SchemaViolationException`, typically code `65` |
| `MUST` / `MAY` | Required / allowed attributes in the objectClasses | Missing MUST or adding disallowed attribute may return `65` |
| `SINGLE-VALUE` | Attribute may hold at most one value | Adding a second value may violate constraint (`19`); exact code depends on server |
| Multi-valued attribute | Permits multiple distinct values | Adding an existing value may return `20` |
| Syntax / matching rule | Type, comparison, and value normalization rules | `21`, `19`, `20`, or related errors depending on scenario |
| ACL | Permission to read or modify entry/attribute | `NoPermissionException`, typically code `50` |

**Not every schema error is `AttributeInUseException`.** This is a very specific type, usually involving an attempt to **add an attribute or value that is already present**. Servers may also enforce custom constraints, plugins/overlays, or directory vendor rules.

## 3. What Kind of Exception Is `AttributeInUseException`?

### 3.1. Two Easily Confused Java Packages

| API | Class | Characteristics |
| --- | --- | --- |
| JNDI | `javax.naming.directory.AttributeInUseException` | **Checked exception**, extends `javax.naming.NamingException` |
| Spring LDAP | `org.springframework.ldap.AttributeInUseException` | **Runtime exception**, extends `org.springframework.ldap.NamingException` |
| Spring DAO | `org.springframework.dao.DataIntegrityViolationException` | Different DAO hierarchy; not used by default by `LdapTemplate` instead of LDAP exceptions |

When calling JNDI `DirContext.modifyAttributes` directly, errors can be checked exceptions from `javax.naming.directory`. `LdapTemplate` manages context lifecycle and translates JNDI `NamingException`s into Spring LDAP exceptions. The general mechanism is visible in `LdapUtils.convertLdapException(javax.naming.NamingException)`.

```text
LDAP server
  │ Modify/Add existing member: resultCode 20
  ▼
JNDI provider
  │ javax.naming.directory.AttributeInUseException
  ▼
Spring LDAP (LdapTemplate)
  │ org.springframework.ldap.AttributeInUseException
  ▼
Service
    ├── "Already a member": handle as business result if contract allows
    └── Abnormal context: propagate error / re-check state
```

**Verify the import** when writing `catch`:

```java
import org.springframework.ldap.AttributeInUseException;
// For code calling LdapTemplate.

// javax.naming.directory.AttributeInUseException is a different JNDI type.
```

Note that the name **attribute in use** does not mean "the attribute is currently locked by another application". LDAP `attributeOrValueExists` reports that **the value/attribute already exists** per server rules; it is not a record locking or optimistic locking mechanism.

### 3.2. LDAP resultCode `20 — attributeOrValueExists`

Per the LDAP protocol, `attributeOrValueExists (20)` typically appears when requesting to add a value for which the entry already holds an equivalent value under the attribute's **equality matching rule**.

Example group already containing:

```text
member: uid=an,ou=people,dc=example,dc=org
```

Request:

```text
Modify:
  operation: ADD
  attribute: member
  value:     uid=an,ou=people,dc=example,dc=org
```

The server may return `20` because this `member` value is already present. However, adding a **different** value to a **single-valued** attribute may cause the server to return `constraintViolation (19)` or another specialized code instead of `20`. The actual code depends on the schema, matching rules, implementation, and operation.

Crucially, **the mere presence of the attribute name is not enough to trigger an error**: on a multi-valued attribute, adding a *new* value to an existing attribute is a normal operation.

## 4. Distinguishing Schema and Attribute Error Codes

The following codes commonly appear when calling `modifyAttributes` or creating entries:

| LDAP Result Code | Standard Name | Common Spring LDAP Exception | Example and Investigation Steps |
| --- | --- | --- | --- |
| `16` | `noSuchAttribute` | `NoSuchAttributeException` | REMOVE non-existent value/attribute; inspect request and current state |
| `17` | `undefinedAttributeType` | `InvalidAttributeIdentifierException` | Attribute name is not defined in the schema |
| `18` | `inappropriateMatching` | Provider-dependent; may fall under search/filter/attribute group | Invalid matching rule for the attribute |
| `19` | `constraintViolation` | `InvalidAttributeValueException` or provider-specific type | Format/cardinality rules or other constraints |
| `20` | `attributeOrValueExists` | `AttributeInUseException` | ADD a value the server sees as already present |
| `21` | `invalidAttributeSyntax` | `InvalidAttributeValueException` | Value violates attribute syntax, e.g., malformed DN/timestamp format |
| `32` | `noSuchObject` | `NameNotFoundException` | DN of entry to modify does not exist |
| `34` | `invalidDNSyntax` | `InvalidNameException` | Target DN has invalid syntax |
| `50` | `insufficientAccessRights` | `NoPermissionException` | Bind identity lacks permission to modify |
| `65` | `objectClassViolation` | `SchemaViolationException` | Missing MUST attribute; invalid objectClass; disallowed attribute |
| `67` | `notAllowedOnRDN` | `SchemaViolationException` or related provider type | Attempted to modify/delete a value required for the RDN |
| `69` | `objectClassModsProhibited` | `SchemaViolationException` or related provider type | Server prohibits the requested objectClass modification |

This table shows **typical mappings**, not a 1–1 guarantee across every JNDI provider and LDAP server. When diagnosing, inspect **exception type + Modify operation + root cause** first; the diagnostic message is supporting evidence and should not be parsed with rigid string matching.

### 4.1. `AttributeInUseException` vs. `SchemaViolationException`

Suppose `groupOfNames` already has two `member` values. Adding an exact duplicate member DN is typically a value conflict (`20`). However, removing **all** `member` values when the objectClass still requires at least one member causes the server to return `objectClassViolation (65)`. That is a schema violation, a different root cause from "value already exists".

Similarly, when creating an `inetOrgPerson`, missing a required `cn` or `sn` can cause `SchemaViolationException`. Adding an already-present value to a multi-valued attribute on an otherwise valid entry can cause `AttributeInUseException`.

### 4.2. `AttributeInUseException` vs. `NameAlreadyBoundException`

| Scenario | Conflicting Target | Typical Exception |
| --- | --- | --- |
| LDAP Add creates an entry at an existing DN | **Entry DN** | `NameAlreadyBoundException` (LDAP `68`) |
| LDAP Modify ADD adds an existing value | **Attribute value inside an entry** | `AttributeInUseException` (LDAP `20`) |

`LdapTemplate.bind(...)` is an entry creation operation, **not** a way to add a value to an existing entry's attribute. To add a `member` value, use `modifyAttributes` with `DirContext.ADD_ATTRIBUTE`.

## 5. Choosing the Right Modify Operation

JNDI provides `ModificationItem` with three primary operation types:

| Operation | Purpose | Example | Risk If Misused |
| --- | --- | --- | --- |
| `DirContext.ADD_ATTRIBUTE` | Add values to an attribute (or create the attribute if absent and allowed by schema) | Add a member to a group | Adding duplicate value → `20`; adding second value to single-valued → constraint |
| `DirContext.REPLACE_ATTRIBUTE` | Replace existing values with the supplied values | Change `telephoneNumber` or `description` | May **overwrite all** existing values, losing concurrent updates |
| `DirContext.REMOVE_ATTRIBUTE` | Remove specified values; depending on request, may delete the whole attribute | Remove a member from a group | Removing absent value → `16`; removing MUST attribute → schema error |

Illustrative example:

```text
Before:
member = {A, B}

ADD member:C          → {A, B, C}
ADD member:B          → possibly LDAP 20 (already exists)
REPLACE member:{C}    → {C}       (A and B are removed)
REMOVE member:B       → {A}       (when previously {A, B})
```

LDAP Modify on **a single entry** processes all changes within the same request atomically per protocol rules: if any modification fails, the server must not leave partial changes from that request applied. This **does not create a shared ACID transaction** across multiple entries, multiple requests, or between LDAP and an external database.

## 6. Example: Adding a Member to a Group with `LdapTemplate`

Assumptions:

- `ContextSource` has base `dc=example,dc=org`, configured with a connection/bind account permitted to modify groups.
- `cn=engineering,ou=groups,dc=example,dc=org` already has a valid `groupOfNames` entry.
- The member to add is `uid=an,ou=people,dc=example,dc=org`.
- Business contract: **add the member if not already present; if already present, return "already a member"**.

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.AttributeInUseException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryGroupMembership {
    private final LdapTemplate ldapTemplate;

    public DirectoryGroupMembership(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public enum AddResult { ADDED, ALREADY_MEMBER }

    public AddResult addMember(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        // DN of entry to modify: relative to ContextSource base.
        Name groupDn = LdapNameBuilder.newInstance("ou=groups")
                .add("cn", "engineering")
                .build();

        // Value of 'member' attribute: full DN of the member.
        Name fullMemberDn = LdapNameBuilder
                .newInstance("dc=example,dc=org")
                .add("ou", "people")
                .add("uid", uid)
                .build();

        ModificationItem add = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", fullMemberDn.toString())
        );

        try {
            ldapTemplate.modifyAttributes(
                    groupDn, new ModificationItem[] { add });
            return AddResult.ADDED;
        } catch (AttributeInUseException ex) {
            // Method contract: add a specific member.
            // Server reports value already exists => member is already added.
            return AddResult.ALREADY_MEMBER;
        }
    }
}
```

**Why is this example safer than "lookup then replace all members"?**

1. `ADD_ATTRIBUTE` requests adding only **one value**, leaving other members untouched.
2. There is no need to fetch the member list to compare client-side first; the LDAP server checks the value at Modify time.
3. Two requests adding the same value concurrently are arbitrated by the server: one adds it, the other gets `20`.
4. Other errors such as `NameNotFoundException`, `NoPermissionException`, `SchemaViolationException`, and `CommunicationException` are **not swallowed** into `ALREADY_MEMBER`.

Note: this example is only appropriate when `AttributeInUseException` occurs in the **context of adding a single `member` value**. If an adapter bundles multiple operations into one request, do not treat every `AttributeInUseException` as "already a member" without identifying which modification failed. For permission-sensitive requests, you can re-read state with a trusted query to confirm membership, especially after a timeout or when referrals/replicas are involved.

**Do not check member existence by concatenating filters manually.** `LdapNameBuilder` escapes DNs; `LdapQueryBuilder` handles filter escaping. These are two different syntaxes.

### 6.1. What If the Member's DN Does Not Exist?

Some LDAP servers/schemas store `member` values with DN syntax **without verifying that the referenced entry actually exists**. Referential integrity behavior depends on the server and its configuration. Therefore, a successful Modify ADD **does not prove** that the account at the member DN exists or has permission to use the application.

If business logic requires the member to be a valid account, verify it via an appropriate query with the required read permissions. Remember that check-then-use still has a race condition: the entry could be deleted/renamed after checking.

### 6.2. Can `LdapClient` Be Used?

In Spring LDAP versions supporting the Fluent API, `LdapClient` also provides attribute modification operations that accept `ModificationItem`:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapClient;

public final class LdapClientMembershipWriter {
    private final LdapClient ldapClient;

    public LdapClientMembershipWriter(LdapClient ldapClient) {
        this.ldapClient = ldapClient;
    }

    public void addMember(Name relativeGroupDn, String fullMemberDn) {
        ModificationItem change = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", fullMemberDn)
        );
        ldapClient.modify()
                .name(relativeGroupDn)
                .attributes(change)
                .execute();
    }
}
```

Check the exact Spring LDAP version in use, as specific APIs and overloads may vary by version. The principles of choosing `ADD_ATTRIBUTE` and classifying `AttributeInUseException` remain unchanged. With ODM, inspect which `ModificationItem`s it generates from object changes; syncing an entire collection may replace multiple values and affect concurrent updates.

## 7. Example: Updating a Single-Valued Attribute with REPLACE

For attributes that hold a single value per business rules (such as `description`), using `REPLACE_ATTRIBUTE` to change the value is more appropriate than repeatedly calling `ADD_ATTRIBUTE`:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryPersonProfile {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonProfile(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void replaceDescription(String uid, String description) {
        if (description == null) {
            throw new IllegalArgumentException("description must not be null");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        ModificationItem change = new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("description", description)
        );
        ldapTemplate.modifyAttributes(dn, new ModificationItem[] { change });
    }
}
```

In this example, `description` is treated as holding **one value per application contract**; there is no need to claim every LDAP server schema enforces it as `SINGLE-VALUE`. `REPLACE_ATTRIBUTE` still replaces whatever values currently exist on that attribute in the entry. If the data allows multiple values and another caller is adding to it, this operation can overwrite their updates.

When using `DirContextAdapter` with `lookupContext(...)`, then `setAttributeValue(...)`/`setAttributeValues(...)` and `modifyAttributes(ctx)`, understand that the adapter may generate **REPLACE** or other `ModificationItem`s based on initial state and detected deltas. Do not assume that behaves as a safe "add one value" across all versions/data types.

### 7.1. When to Use REMOVE?

To remove **one specific member** from a group, you can use:

```java
ModificationItem remove = new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("member", fullMemberDn)
);
ldapTemplate.modifyAttributes(groupDn, new ModificationItem[] { remove });
```

If the value is absent, the server may report `noSuchAttribute (16)`. If removing it leaves `groupOfNames` **without any required `member` value**, the server may return a schema error (`65`). Therefore, removing the last member requires a dedicated policy (e.g., disallowing it, converting the group to another type if supported, or deleting the group via an authorized workflow). Never remove the entire `member` attribute just to remove a single DN.

## 8. Race Conditions, Atomicity, and Idempotency

### 8.1. Checking First Then Adding Still Has a Race

An error-prone pattern:

```text
Request A: lookup(group) → member X absent
Request B: lookup(group) → member X absent
Request A: ADD member X → success
Request B: ADD member X → attributeOrValueExists (20)
```

A prior lookup result **does not lock** the entry against other writers. Even if both observe X absent, Request B must still handle `AttributeInUseException`. If the contract is "ensure X belongs to the group", `ALREADY_MEMBER` can be a valid result; if the contract is "new addition must make a change", it can report a conflict.

Conversely, **REPLACE** based on a previously read member list easily causes *lost updates*:

```text
T1 reads: {A, B}
T2 reads: {A, B}
T1 replaces: {A, B, C}
T2 replaces: {A, B, D}
Result: {A, B, D}  → C is lost
```

For shared value sets, prefer `ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE` on individual values and let the server enforce constraints. If business logic must replace an entire collection, consider versioning/compare-and-swap or concurrency controls supported by the LDAP server; safety cannot be guaranteed by `synchronized` inside a single Java instance.

### 8.2. Network Error After Modify Does Not Prove the Request Failed

```text
Application                        LDAP server
   │                                    │
   ├──── ADD member:X ─────────────────>│
   │                                    ├─ Added X successfully
   X<──── Response lost ────────────────┤
   │
   ├─ CommunicationException
   │
   └──── Resend ADD member:X ──────────>│
                                        └─ May return 20
```

When a response is lost, the server may have already applied the modification. If a retry returns `20`, that proves the value **currently exists per the server's response**, though it does not prove the caller's first request added it (another writer might have done so first). The idempotency policy must explicitly define whether the state "X is already a member" suffices to treat the request as successful.

Bounded retries are appropriate when the failure is confirmed transient and the operation has duplicate-control semantics. Never retry blindly on `20`, `19`, `21`, `50`, or `65`; fix the root cause and data first.

### 8.3. Value Comparisons Must Respect Matching Rules

LDAP has its own comparison rules defined by attribute syntax and matching rules. For instance, DNs in a Distinguished Name-syntax attribute can have equivalent textual representations. A Java-side `String.equals` check **cannot replace** the LDAP server's evaluation.

If a precheck is needed for UI display, you can read the group and inspect `member` values, but the result is only a point-in-time observation. Final decisions during writes must rely on the LDAP server's response and concurrency policy.

## 9. Error Handling in Services/APIs

A member-addition API may return the following outcomes:

| Scenario | Business Meaning | Suggested Response |
| --- | --- | --- |
| ADD member succeeds | New change applied | `200 OK`/`204 No Content`, or `201` if API models creating a membership resource |
| ADD member returns `20` | Member already present; "ensure membership" requirement | May return `200`/`204` when idempotent contract allows |
| ADD member returns `20` | Endpoint requires new addition and rejects duplicates | May return `409 Conflict` |
| `NameNotFoundException` (`32`) | Target group does not exist | `404` if group resource is identified and caller is allowed to know |
| `NoPermissionException` (`50`) | LDAP account lacks Modify permission | Infrastructure/config error or authorization error depending on flow; do not default to `403` for HTTP caller |
| `SchemaViolationException` (`65`) | Payload/schema constraints unmet | Validation error or server error depending on who caused it |
| `CommunicationException` / `ServiceUnavailableException` | Operation outcome unknown/unexecutable | May return `503` and trigger reconciliation per API |

**Never expose raw LDAP diagnostic messages over HTTP**: they can reveal DNs, OU names, attributes, or internal policies. Return only user-appropriate messages, while structured logs store operation, error group, correlation ID, duration, and sanitized cause.

In particular, **never log credentials, passwords, access tokens, or sensitive attribute values**. Adding/removing group members can alter resource access privileges, so authenticate and **authorize the caller** at the application layer before acting; the service account's LDAP permissions do not prove the caller is authorized to change membership.

## 10. Systematic Diagnosis of Code `20` and Schema Errors

When receiving `org.springframework.ldap.AttributeInUseException`:

1. **Identify the operation**: is it `ADD_ATTRIBUTE`, on which attribute, adding which value? Does the request contain multiple `ModificationItem`s?
2. **Verify entry and DN**: right group, right relative/full DN, right LDAP endpoint and `ContextSource` base?
3. **Check schema**: is the attribute single-valued or multi-valued, permitted on that objectClass; what equality matching rule applies?
4. **Clarify the meaning of the existing value**: can it be treated as idempotent success per contract, or is it a conflict to report?
5. **Cross-check competing errors**: `19`/`21` for constraint/syntax, `65` for objectClass, `32` for non-existent DN, `50` for ACL.
6. **Check concurrency**: are multiple requests calling ADD/REMOVE concurrently, is ODM replacing the entire value set, or is a retry running after a timeout?
7. **Decide action**: respond according to contract and caller authorization; do not automatically alter schema, overwrite, or delete unrelated data.

When receiving `SchemaViolationException`, also check `objectClass`, `MUST`/`MAY` attributes, and RDN value constraints. Examples:

- Creating `inetOrgPerson` without required `sn` or `cn`.
- Removing the last `member` value from `groupOfNames`.
- Modifying `objectClass` in a way prohibited by the server.
- Attempting to delete/modify an attribute forming part of the RDN without using a proper rename operation.

In these cases, **retrying the exact same request will not fix the error**. Change the payload or data management workflow to comply with server schema and policies.

### 10.1. Separating These from TLS, Authentication, and Pooling Issues

`AttributeInUseException` occurs when the server already has enough context to evaluate the update operation. If **TLS/LDAPS connection setup** fails while opening the context, Spring LDAP typically reports `CommunicationException` potentially wrapping an SSL/TLS cause. If the service account bind fails, it is typically `AuthenticationException`. If a context is improperly reused or pooling is misconfigured, the identity and permissions of the operation may differ from expectations.

Never handle infrastructure issues by catching `AttributeInUseException` and returning "value already exists". Nor should you disable certificate verification to resolve LDAP connection errors; connections carrying credentials and directory data must remain protected.

## 11. Testing Critical Scenarios

Unit tests verify that the service classifies exceptions properly. Integration tests against an LDAP test server or isolated environment verify real schema behavior, equality matching rules, ACLs, and concurrency.

| Test Case | Expectation |
| --- | --- |
| ADD absent `member` value | Operation succeeds; member list gains exactly one DN |
| ADD the same existing `member` again | May receive `AttributeInUseException`; service returns `ALREADY_MEMBER` per contract |
| ADD another value to a multi-valued attribute | Existing values preserved and new value added |
| ADD second value to a `SINGLE-VALUE` attribute | Receives appropriate constraint/schema error; do not assume `AttributeInUseException` |
| REPLACE a single-valued attribute | New value replaces old value |
| REPLACE entire `member` list using stale data | Exposes lost-update risk and drives design fix |
| REMOVE existing `member` | Removes only the specified value |
| REMOVE absent `member` | `noSuchAttribute` error or classified server/API behavior |
| REMOVE last `member` of `groupOfNames` | Schema error when schema requires at least one value |
| Missing group DN | `NameNotFoundException`, not turned into `ALREADY_MEMBER` |
| Service account lacks Modify permission | `NoPermissionException`, not turned into duplicate-data error |
| Modify attribute missing from schema | `InvalidAttributeIdentifierException` or corresponding provider error |
| Timeout after server already executed ADD | Reconciles state before retrying to preserve idempotency |
| Two concurrent ADD requests for same member DN | Server arbitrates; no other member values are lost |

### 11.1. Unit Test Illustrating Exception Catching

Mockito example verifying that the service converts **only `AttributeInUseException`** into the "already a member" result. The Spring LDAP exception constructor wraps the JNDI cause:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;

import javax.naming.Name;
import javax.naming.directory.ModificationItem;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.AttributeInUseException;
import org.springframework.ldap.core.LdapTemplate;

class DirectoryGroupMembershipTest {
    @Test
    void duplicateMemberReturnsAlreadyMember() {
        LdapTemplate template = mock(LdapTemplate.class);
        doThrow(new AttributeInUseException(
                new javax.naming.directory.AttributeInUseException(
                        "Attribute value already exists")))
                .when(template)
                .modifyAttributes(
                        any(Name.class), any(ModificationItem[].class));

        DirectoryGroupMembership service =
                new DirectoryGroupMembership(template);

        assertEquals(
                DirectoryGroupMembership.AddResult.ALREADY_MEMBER,
                service.addMember("an")
        );
    }
}
```

This is a **logic verification example**; it does not prove the server enforces the schema as expected. A separate integration test is needed to verify LDAP result codes and actual entry state. Unit tests remain valuable because if someone switches `ADD_ATTRIBUTE` to `REPLACE_ATTRIBUTE` or catches all `NamingException`s, behavior tests will catch the unintended change.

## 12. Common Design Mistakes

1. **Confusing `AttributeInUseException` with `NameAlreadyBoundException`:** one is a duplicate attribute value, the other is a duplicate entry DN on Add.
2. **Assuming an existing attribute cannot accept new values:** multi-valued attributes permit multiple **distinct** values.
3. **Assuming every schema violation returns `20`:** many other codes exist, such as `19`, `21`, `65`, `67`, `69`.
4. **Switching `ADD_ATTRIBUTE` to `REPLACE_ATTRIBUTE` to avoid duplicate errors:** can drop other members or overwrite concurrent updates.
5. **Lookup then ADD without handling races:** another writer may add the same value between the two steps.
6. **Infinite retries after `20`:** if the value already exists, repeating the same ADD will not change the cause.
7. **Using `String.equals` instead of LDAP matching rules:** different representations can be treated as identical by the server.
8. **Swallowing all `NamingException`s and returning "already exists":** suppresses signals from ACL, schema, TLS, server unavailability, or wrong DN.
9. **Catching `javax.naming.directory.AttributeInUseException` directly around `LdapTemplate`:** Spring LDAP normally converts it to the `org.springframework.ldap` runtime exception.
10. **Logging sensitive data and DNs:** group membership information can relate to authorization; minimize data in logs.

## 13. Self-Assessment Questions

**Question 1.** A `groupOfNames` entry already has `member=X`. Calling `ADD_ATTRIBUTE` with `member=X` again typically yields which code?

**Answer:** `attributeOrValueExists (20)`, typically represented by Spring LDAP as `AttributeInUseException`.

**Question 2.** How do `ADD_ATTRIBUTE` and `REPLACE_ATTRIBUTE` differ when `member={A,B}`?

**Answer:** ADD C yields `{A,B,C}`; REPLACE C yields `{C}` and removes A/B from the group.

**Question 3.** Why can removing the last `member` of `groupOfNames` be a schema error?

**Answer:** The `groupOfNames` schema normally requires at least one `member`. Deleting it violates a MUST attribute, which differs from a duplicate-value error (`20`).

**Question 4.** Must adding a second value to a single-valued attribute always return `20`?

**Answer:** No. It may return `constraintViolation (19)` or another schema/attribute error depending on the server; check the schema and actual response.

**Question 5.** Is calling `lookup` before every `ADD_ATTRIBUTE` required to avoid duplicates?

**Answer:** Not mandatory. The server can arbitrate Add directly; a prior lookup still does not eliminate race conditions.

**Question 6.** When encountering `CommunicationException` after sending Add member, do you know the modification failed completely?

**Answer:** No. The server may have executed it and the response was lost. State verification or a controlled idempotent contract is required.

**Question 7.** Is Spring LDAP's `AttributeInUseException` a subclass of `DataIntegrityViolationException`?

**Answer:** No. Spring LDAP has its own `NamingException` hierarchy; only a dedicated adapter explicitly translates errors to the DAO hierarchy.

## 14. References

- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): resultCode `attributeOrValueExists`, `constraintViolation`, and Modify atomicity.
- [Java SE — `javax.naming.directory.AttributeInUseException`](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/AttributeInUseException.html): JNDI exception when an operation tries to add an existing attribute.
- [Spring LDAP — `org.springframework.ldap.AttributeInUseException`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/AttributeInUseException.html): corresponding runtime exception.
- [Spring LDAP — `LdapTemplate`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `modifyAttributes(Name, ModificationItem[])` and exception handling.
- [Spring LDAP — Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html): updating entries with `modifyAttributes` / `LdapClient` and differences from `rebind`.
- [Spring LDAP — FAQ](https://docs.spring.io/spring-ldap/reference/faq.html): handling operational attributes and using `ModificationItem`.
- [Spring LDAP — `LdapNameBuilder`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html): safe DN construction and RDN escaping.

**Remember:** `AttributeInUseException` usually means **the value to ADD already exists in the entry's attribute**, not "the entry already exists" or "the schema is always wrong". Use the right Modify operation, let the server arbitrate value conflicts, protect other values from being overwritten, and cleanly classify schema, ACL, DN, authentication, and connection errors before deciding to retry or return a business outcome.
