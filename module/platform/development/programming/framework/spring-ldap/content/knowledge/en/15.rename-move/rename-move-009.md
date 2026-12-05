# Designing a Safe and Traceable Rename API

## Lesson Objectives

In **SPRING_LDAP**, renaming an entry is not merely changing the `cn` or `uid` value. If that attribute participates in the **RDN** (*Relative Distinguished Name*), the business flow may need to perform an **LDAP Modify DN**: changing the RDN, or simultaneously moving the entry to another parent branch (*move*). This impacts identity, access permissions, references storing the DN, and post-incident traceability.

This lesson belongs to the **Rename and Move** chapter and guides you through designing a **safe and traceable rename API**: from request/response contracts, DN construction, destination-branch and permission controls, and `LdapTemplate.rename()` execution, to auditing, idempotency, reconciliation on lost responses, and testing against a real LDAP server. The concepts apply across the `ContextSource`, `LdapTemplate`, `LdapClient`, or ODM ecosystem with proper TLS, pooling, and error handling.

After this lesson, you will be able to:

1. Distinguish **regular attribute updates**, **RDN renames**, **branch moves**, and **business identifier changes**.
2. Design a rename endpoint with constrained inputs, authenticated actors, pre-write preconditions, and explicit outcomes.
3. Use `LdapNameBuilder` to construct DNs without concatenating untrusted values into LDAP names.
4. Understand `LdapTemplate.rename(oldDn, newDn)` and the limitations of LDAP Modify DN, especially regarding RDN attribute changes and group references.
5. Log intent/success/failure/unknown outcomes by **request ID** without leaking sensitive data.
6. Distinguish safe retries from **blind retries after timeouts**, using reconciliation and stable identifiers.
7. Build unit and integration test suites covering rename/move, ACLs, conflicts, network failures, and auditing.

## 1. First, What Does "Rename" Mean?

Consider a sample entry in a test directory:

```ldif
dn: uid=lan,ou=People,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

The following three requests are **not equivalent**:

| Business requirement | Typically appropriate LDAP operation | Consequence |
| --- | --- | --- |
| Change display name `cn` from `Lan Nguyen` to `Lan Anh` | `modifyAttributes` if RDN does not use `cn` | DN `uid=lan,...` does not change |
| Change code in RDN from `uid=lan` to `uid=lan02` | `rename` / LDAP Modify DN | DN changes; inspect `uid` values afterward |
| Move entry from `ou=People` to `ou=Contractors` | `rename` with **new parent DN**, if server supports it | DN path and ACL scope may change |

For an entry with RDN `uid`, editing `cn` is only a **display-name update**, not a DN change. Conversely, if the entry has RDN `cn=...`, changing `cn` may require a dedicated rename strategy. Do not pick an operation simply because a UI button says "Rename."

The **DN** identifies an entry's location/name in the Directory Information Tree (DIT). The **RDN** is the entry's closest naming component, such as `uid=lan`. The **Base DN** of `ContextSource` is the configured root suffix and is normally omitted from relative DN arguments passed to `LdapTemplate`.

### 1.1. Rename Differs from Creating a New Entry

Do not delete and recreate an entry just to rename it:

- The entry may possess **operational attributes** and server-assigned stable identifiers.
- ACLs or other groups may reference the old DN.
- Delete-and-recreate involves multiple operations, risking data loss or half-finished states.
- Creating a new object does not guarantee it is **the same object** as the prior entry.

For valid renames/moves, prefer LDAP **Modify DN**. Only use a separate migration workflow if the target directory does not support the desired move, with a data reconciliation plan and business approval.

## 2. LDAP Modify DN and the Spring LDAP Call

In RFC 4511, the **Modify DN** operation carries these core fields:

| Protocol field | Meaning |
| --- | --- |
| `entry` | Current DN of the entry |
| `newrdn` | New RDN |
| `deleteoldrdn` | Whether to delete old RDN values from the entry when applying the operation |
| `newSuperior` | New parent DN, if moving the entry |

At the `LdapTemplate` layer, the standard call is:

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;

// oldDn and newDn have already been constructed, validated, and authorized.
ldapTemplate.rename(oldDn, newDn);
```

Spring LDAP coordinates context/JNDI handling to execute the rename. The `rename(oldDn, newDn)` contract must not be interpreted as independent control over **every option** of Modify DN across all LDAP servers.

**Especially important:** `deleteoldrdn` affects whether the old RDN value remains in the entry's attribute set. Some providers have specific settings for this behavior; exact outcomes must be verified against **the server and JNDI/Spring LDAP configuration in use**. If the application requires `uid` to hold only a single value matching the new RDN, **re-read the entry after renaming and inspect its attributes** rather than assuming every server behaves identically.

### 2.1. Moving Is Not an Operation Across Every Server

Moving an entry to a `newSuperior` may only be supported within the same naming context, within the same directory server, or subject to product limits. A server can reject moves across branches, overly large subtrees, different naming contexts, or insufficient ACLs.

LDAP Modify DN is **not** a general-purpose migration protocol between two independent directory servers. When moving data across two servers, build a dedicated migration/replication workflow rather than trying `rename(oldDn, newDn)` and assuming all data and references moved.

### 2.2. Changing a DN Does Not Guarantee Updating Other References

For example, a group contains:

```ldif
dn: cn=Developers,ou=Groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: Developers
member: uid=lan,ou=People,dc=example,dc=org
```

After renaming the user to `uid=lan02,ou=People,...`, the group's `member` attribute is **not guaranteed to update automatically** on every server. Some products have referential integrity mechanisms or plugins; others do not. Check server settings and test thoroughly.

The same applies to `manager`, `owner`, `uniqueMember`, ACLs, URLs, caches, or application database tables storing DNs. A successful DN change does not mean every related system has finished updating its references.

## 3. Rename API Contract: Prevent Clients from Sending Arbitrary DNs

An endpoint can be defined as follows:

```http
POST /api/directory/people/{personId}/rename
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 9f468e60-612f-4ebd-a08e-4c70d48a1ad2

{
  "newUid": "lan02",
  "reason": "Standardize employee ID"
}
```

In this sample contract:

- `personId` is a **stable application ID**; avoid using a path containing the very UID/DN being renamed as the sole identifier if the application must continue looking it up after the rename.
- `newUid` is the **new RDN value**, not a filter, LDIF snippet, or full DN.
- `reason` is the business justification for traceability; enforce length limits and exclude sensitive data.
- `Idempotency-Key` is a client-supplied request identifier stored by the service alongside a request fingerprint to prevent duplicate processing.
- The actor must come from the **authenticated security context**; never trust a self-declared `actor` field in the request body.
- **The old DN** is resolved internally after locating the entry via a stable identifier; **the new DN** is constructed server-side according to policy.

If the product does not yet maintain an immutable ID at the application layer, identify a directory-supported stable identifier attribute (such as entry UUID or object GUID depending on the server), ACLs to read it, and a strategy for using it across DN changes. Never assume an immutable attribute exists or is readable on every LDAP server.

### 3.1. Result Structure

A successful rename response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "9f468e60-612f-4ebd-a08e-4c70d48a1ad2",
  "personId": "person-742",
  "status": "APPLIED",
  "newUid": "lan02",
  "referencesStatus": "PENDING_REVIEW"
}
```

You do not necessarily expose the full DN or sensitive contents in public responses. If internal DNs must be returned to administrative tools, enforce authorization and data classification. The `referencesStatus` field is only meaningful if the system actually runs a reference-evaluation workflow; never report `UPDATED` without verifying dependent groups/systems.

### 3.2. HTTP and Business Error Contract

| Scenario | Suggested response | Notes |
| --- | --- | --- |
| Malformed input, blank/overly long UID | `400 Bad Request` | Do not send Modify DN |
| Unauthenticated | `401 Unauthorized` | Per API auth mechanism |
| Actor lacks rename/move permission | `403 Forbidden` | Do not leak internal LDAP details beyond allowed level |
| Entry not found for valid ID | `404 Not Found` | Do not conflate with directory unavailable errors |
| Target DN already belongs to another entry | `409 Conflict` | Do not overwrite existing entry |
| Version precondition failed | `412 Precondition Failed` if real conditional mechanism exists | Do not use a fake ETag as an atomic lock |
| LDAP server unreachable | `503 Service Unavailable` or equivalent dependency error | Operation may already have applied if response was lost after sending |
| Write state undetermined | Model `UNKNOWN / REQUIRES_RECONCILIATION` | Do not automatically return "guaranteed failure" |

This is a proposed **application contract**, not a default Spring LDAP HTTP mapping. If returning `202 Accepted`, the system must actually provide background processing and status lookup; never return 202 without a worker/queue to complete the work.

## 4. Constructing New DNs Safely and Restricting Allowed Branches

When `ContextSource` already configures base `dc=example,dc=org`, `LdapTemplate.rename()` normally accepts **DNs relative to that base**.

Illustrative Spring Boot configuration:

```properties
spring.ldap.urls=ldaps://ldap.example.org:636
spring.ldap.base=dc=example,dc=org
spring.ldap.username=cn=svc-rename,ou=Services,dc=example,dc=org
spring.ldap.password=${LDAP_BIND_PASSWORD}
```

These are sample values, not real credentials. Passwords must come from a secure secret store; LDAPS requires certificate/hostname verification and a trusted truststore. The service identity should only hold rename/move permissions on **permitted branches and entry types**, not directory-wide administrative privileges.

### 4.1. Using LdapNameBuilder for Raw RDNs

When UID renames are scoped strictly to `ou=People`, construct the name using the builder:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

final class PersonDnPolicy {
    private PersonDnPolicy() {}

    static Name inPeople(String rawUid) {
        if (rawUid == null || rawUid.isBlank()
                || rawUid.length() > 64) {
            throw new IllegalArgumentException("Invalid UID");
        }
        return LdapNameBuilder.newInstance()
                .add("ou", "People")
                .add("uid", rawUid)
                .build();
    }
}
```

Assuming `oldUid="lan"` and `newUid="lan02"`:

```text
ContextSource.base : dc=example,dc=org
oldDn (relative)   : uid=lan,ou=People
newDn (relative)   : uid=lan02,ou=People
oldDn (full)       : uid=lan,ou=People,dc=example,dc=org
newDn (full)       : uid=lan02,ou=People,dc=example,dc=org
```

Never take `newDn` verbatim from an HTTP request, such as `"uid=lan02,ou=Admins,dc=example,dc=org"`, and pass it straight to `rename()`. Clients could attempt to move entries into out-of-policy branches or confuse relative/absolute DN rules.

**Validation** can enforce UID length/format rules per contract, whereas the **builder** is responsible for formatting RDN values containing commas, plus signs, backslashes, etc. per RFC 4514. Never pre-escape a value before passing it to the builder; double-escaping alters the actual name.

### 4.2. Resolving the Old DN from the Real Entry Instead of Guessing

If users exist across multiple OUs, for example:

```text
uid=lan,ou=People,dc=example,dc=org
uid=lan,ou=Contractors,dc=example,dc=org
```

then a `uid` alone is **insufficient** to select the right entry. The repository should look up by **stable identifier** and return **exactly one entry** along with its real DN. With `LdapTemplate.search`, you can use `ContextMapper` to obtain `DirContextOperations.getDn()`.

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import javax.naming.Name;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

// Demo: "personId" must map to a stable identifier attribute
// verified to be supported by the specific directory server.
List<Name> candidates = ldapTemplate.search(
        query().base("ou=People")
               .where("employeeNumber").is(personId),
        (ContextMapper<Name>) raw ->
                ((DirContextOperations) raw).getDn()
);
```

This is a **query illustration**, not an assertion that `employeeNumber` is always an immutable ID or unique: an organization might update or reuse it. In production, establish an explicit contract covering immutable identifiers, uniqueness, cross-OU lookups, attribute presence, and read permissions. Results containing **0** or **more than 1** entry must be handled explicitly rather than silently picking the first element.

### 4.3. Moving OUs Requires an Explicit Target Policy

If business logic genuinely requires moving from `ou=People` to `ou=Contractors`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

// Source comes from the resolved entry, not from a client-guessed name.
Name oldDn = resolvedPerson.relativeDn();

Name targetDn = LdapNameBuilder.newInstance()
        .add("ou", "Contractors")
        .add("uid", validatedNewUid)
        .build();

// Execute only after checking actor, destination branch, and ACLs.
ldapTemplate.rename(oldDn, targetDn);
```

If `targetOu` is chosen by the client, accept only values from an **allowlist** mapped to fixed parent DNs; never use the caller's raw OU string as a path. **Move permissions** can differ from in-place rename permissions: many servers require appropriate permissions on both the source entry and the target parent branch.

### 4.4. Inspect DNs Structurally, Not via String `startsWith`

Example of an error-prone check:

```java
// Avoid: string prefix checks can confuse DNs sharing similar characters.
if (candidateDn.toString().startsWith("ou=People")) {
    // ...
}
```

DNs have escaping, RDN ordering, and specific comparison rules; parse them into `javax.naming.ldap.LdapName` and inspect RDNs/base structurally, or construct DNs from **allowlisted components**. Java-side checks still **do not replace LDAP ACLs**: the server must enforce final operation limits.

## 5. Rename Service: Check First, Send Command Exactly Once

An administrative service should separate:

- **Resolver**: locates the source entry and current DN from a stable ID.
- **Policy**: checks actor permissions, branch constraints, and rename rules.
- **Rename executor**: executes a single LDAP Modify DN over an appropriate connection.
- **Audit/operation store**: persists request ID, intent, outcome, and recovery/reconciliation data.
- **Reference reconciliation**: reviews groups, caches, and systems referencing the old DN.

Java structure example focusing on **a single rename within a fixed OU** (not the complete idempotency pipeline):

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;

record ResolvedPerson(String personId, Name relativeDn, String uid) {}

interface PersonResolver {
    ResolvedPerson byStableId(String personId);
}

interface RenameAuthorizer {
    void requireRenamePermission(
            String actorId, ResolvedPerson person, Name targetDn);
}

final class PersonRenameService {
    private final LdapTemplate ldapTemplate;
    private final PersonResolver resolver;
    private final RenameAuthorizer authorization;

    PersonRenameService(
            LdapTemplate ldapTemplate,
            PersonResolver resolver,
            RenameAuthorizer authorization) {
        this.ldapTemplate = ldapTemplate;
        this.resolver = resolver;
        this.authorization = authorization;
    }

    Name renameUid(String authenticatedActorId,
                   String personId, String newUid) {
        ResolvedPerson person = resolver.byStableId(personId);
        Name targetDn = PersonDnPolicy.inPeople(newUid);

        // Production must verify the source is in an allowed OU,
        // target differs from source, and the account has policy permission.
        authorization.requireRenamePermission(
                authenticatedActorId, person, targetDn);

        ldapTemplate.rename(person.relativeDn(), targetDn);
        return targetDn;
    }
}
```

This example **intentionally omits the audit/idempotency layer** inside the method: a durable coordinator as described in the next section must be added before treating this as a production-grade traceable API. It demonstrates **not accepting raw DNs from requests**, separating resolver/authorizer, and where the LDAP call sits. Verify `personId` is truly a stable identifier, disallow renaming entries outside the OU, and use the same base DN across related contexts.

Do not write:

```java
// Unsafe: arbitrary actor/newDn from client without policy checks.
ldapTemplate.rename(request.oldDn(), request.newDn());
```

### 5.1. What Must Be Checked Before Renaming?

| Precondition | Explanation |
| --- | --- |
| Authenticated actor | Never accept self-declared actor from JSON |
| Application authorization | Caller is permitted to rename **that specific personId**, entry type, and OU |
| Source entry | Resolves to **exactly one** entry, verified to still be the intended entry |
| Target DN | Constructed from validated RDN and allowlisted parent |
| UID contract | Enforces uniqueness rules and does not modify immutable IDs against policy |
| Target parent | Exists, allows moves, and respects DIT structure |
| Downstream impact | Identifies groups/ACLs/caches needing reconciliation after DN change |
| Audit store | Persists **durable intent** before sending the LDAP request |

Checking "target DN does not exist" via lookup improves error messaging, yet **does not eliminate race conditions**: another writer can still claim the DN between lookup and rename. The LDAP server must arbitrate final collisions, and the application must respect that outcome.

### 5.2. Difference Between Validation and Escaping

`LdapNameBuilder` protects **DN** syntax per RFC 4514; `LdapQueryBuilder` protects **filter values** per RFC 4515. If the resolver searches using a caller-supplied ID, pass the ID into `where(...).is(value)` rather than concatenating filter strings.

Escaping only ensures data is parsed syntactically as intended. It does not stop an actor from modifying unauthorized entries, replace UID length/format validation, or prevent DN collisions.

## 6. Designing Traceability: Auditing Is Part of the Contract

A single log line `"rename success"` is insufficient for investigating two concurrent requests, client timeouts, or groups still referencing the old DN. A rename API should record an **operation ID** and a durable event sequence capable of answering:

- Who requested it, via what authentication mechanism, and with what permissions?
- **Which** entry was targeted (stable ID, not just the mutable DN)?
- Which source DN and target DN scopes were involved?
- What was the business reason, and was approval required?
- Was the request sent to LDAP, what did the server return, and when?
- Has the final state been **verified**?
- Have related groups, references, or caches been reconciled or are they still pending?

### 6.1. Recording Intent Before Sending Modify DN

Example of a sanitized internal audit event:

```json
{
  "eventType": "LDAP_RENAME_INTENT_RECORDED",
  "operationId": "9f468e60-612f-4ebd-a08e-4c70d48a1ad2",
  "actorId": "admin-17",
  "personId": "person-742",
  "oldRelativeDn": "uid=lan,ou=People",
  "newRelativeDn": "uid=lan02,ou=People",
  "reasonCode": "IDENTIFIER_CORRECTION",
  "requestFingerprint": "hash-of-canonical-request",
  "state": "RECORDED"
}
```

This is only an **illustrative schema** for an audit store, not a payload to expose publicly to clients. DNs and UIDs can constitute identifying data, so enforce **audit access controls, encryption or field-level protection where appropriate, retention, and deletion policies**. Never log credentials, passwords, tokens, or full attribute dumps. `requestFingerprint` should be computed from reliable canonical data rather than an ad-hoc hash that is hard to verify.

An audit event can also capture UTC timestamp, server/tenant ID, correlation ID, operation type `MODIFY_DN`, source/target branches, policy version, and classified LDAP error code. Avoid storing full stack traces containing user data in a broadly readable audit store.

### 6.2. States of a Rename Request

A pragmatic state model:

| State | Meaning | Next action |
| --- | --- | --- |
| `RECORDED` | Intent and request ID are durably persisted; no confirmed LDAP outcome yet | Coordinate sending the request per policy |
| `APPLIED` | Client received a successful Modify DN response | Verify/reconcile per required assurance level |
| `REJECTED` | Server explicitly rejected, e.g., conflict or insufficient permissions | Return appropriate error category; do not retry like a network error |
| `UNKNOWN` | Uncertain whether the operation applied, e.g., post-send timeout | Reconcile rather than blindly resending |
| `VERIFIED` | Target entry state has been verified after the change | Proceed to check references |
| `NEEDS_REVIEW` | Conflict detected or identity/state could not be proven | Escalate to a dedicated resolution workflow |

The **references** status should be tracked independently, such as `NOT_CHECKED`, `PENDING`, `UPDATED`, `MANUAL_REVIEW`. A rename that is `APPLIED` may still have `referencesStatus=PENDING`; never mark the entire business workflow complete if the contract requires links to be updated as well.

```mermaid
flowchart TD
    A["Receive request / auth / validate"] --> B["Write RECORDED to audit store"]
    B --> C["LdapTemplate.rename(oldDn, newDn)"]
    C --> D{"Clear outcome?"}
    D -->|Success| E["APPLIED"]
    D -->|Explicit LDAP reject| F["REJECTED"]
    D -->|Timeout / lost response| G["UNKNOWN"]
    E --> H["Re-read and verify entry identity"]
    G --> H
    H --> I{"Verified?"}
    I -->|Yes| J["VERIFIED / reconcile references"]
    I -->|No| K["NEEDS_REVIEW"]
```

### 6.3. Transaction Gap Between the Audit Store and LDAP

If audits are stored in a SQL database while renames execute against LDAP, **there is no universal atomic transaction spanning both systems**. Failure points include:

1. Failed to persist intent: **do not send rename** if traceability is mandatory.
2. Intent persisted, process crashes before sending to LDAP: state must be coordinated/re-checked.
3. LDAP rename succeeds, yet writing the `APPLIED` event fails: the entry is already renamed while the audit still reads `RECORDED`.
4. LDAP finishes applying, response lost: actual state is not immediately observable.

A sound design requires **durable journal/outbox-like coordination**, pending-record detection, and a reconciliation mechanism. A SQL rollback **does not undo** an LDAP Modify DN. Never promise "exactly once" merely because a Java method is invoked once; enforce idempotency/locking and external-system verification.

### 6.4. Separating Audits from Application Logs

| Application logs/metrics | Durable audit trail |
| --- | --- |
| LDAP latency, exception types, trace IDs | Actor, operation ID, intent, outcome evidence |
| Used for operations, typically short retention | Used for compliance/governance, policy-defined retention |
| May be sampled or aggregated | Requires completeness and tamper/delete controls |
| Should avoid unnecessary DNs/PII | DNs/IDs may be stored under access control, never secrets |

If requirements demand tamper-evident history, the audit store should enforce append-only write permissions, read access controls, trusted timestamps, and modification detection per organizational policy. Merely printing audit lines to stdout does not meet that requirement.

## 7. Idempotency Key: Repeating a Request Does Not Always Mean Repeating the LDAP Rename

In HTTP APIs, clients may resend the same request after a timeout or due to proxy retries. Renaming is typically **not idempotent in terms of the server operation**:

```text
Attempt 1: uid=lan -> uid=lan02   (may succeed)
Attempt 2: uid=lan -> uid=lan02   (source may no longer exist)
```

Never treat a `noSuchObject` error on the old DN as proof that the first attempt succeeded. The entry might have been deleted, moved elsewhere, or altered by another actor.

### 7.1. Handling Idempotency-Key

A request store (backed by a unique constraint/atomic claim) should bind:

```text
(tenant, authenticated actor or chosen operation scope, idempotency key)
   -> canonical request fingerprint
   -> stable personId, oldDn/newDn, state, known outcome
```

Rules:

1. **Key absent:** atomically persist intent and claim the key before proceeding with the rename.
2. **Key present, matching fingerprint:** return the recorded state/outcome; if `UNKNOWN`, return the state indicating reconciliation is needed rather than **immediately issuing a new Modify DN**.
3. **Key present, different fingerprint:** return conflict because the client reused a key for a different request.
4. **Two concurrent HTTP requests with the same key:** only one request is allowed to own execution coordination; the other observes the same operation.
5. **Key expired:** define an appropriate retention policy; do not assume a very old request is safe to replay when names may have been reused.

An idempotency store alone cannot prove what LDAP did after a timeout. It prevents **issuing duplicate operations**; verifying actual state requires reconciliation.

### 7.2. Reconciling After an UNKNOWN State

A reliable reconciliation step combines:

- **The entry's stable ID**, not merely checking whether a DN exists.
- Looking up **both old DN and new DN** under the right context/ACL, avoiding confusion from replication lag.
- Checking the RDN attribute per server policy, e.g., `uid` after renaming.
- Checking whether another actor just moved or renamed the same entry again.
- If evidence is insufficient, returning `NEEDS_REVIEW` rather than assuming success.

| Observation | What can be concluded | Risk |
| --- | --- | --- |
| Old DN absent, new DN exists with **same stable ID** | Basis to confirm expected entry is at the new name | Still consider replicas or newer updates |
| Old DN present, new DN absent | Rename likely has not applied | Could be lag/concurrency; do not impulsively retry |
| New DN exists with a **different stable ID** | Target occupied or collided | Never mark as successful |
| Neither DN exists | Abnormal state | May have been moved/deleted further; investigate |
| Both DNs exist | Likely two distinct entries | Do not infer rename succeeded from name presence |
| Unreadable due to ACL/TLS/network | Insufficient evidence | Do not translate into not-found or success |

**Without a reliable stable ID**, checking "old DN is gone and new DN exists" **is not enough** to prove the right entry was renamed. When state cannot be reliably observed, keep an undetermined status and provide a manual review workflow.

## 8. Preconditions, Concurrency, and Controlling Lost Updates

Even when idempotency handles retries of **the same request**, two different actors can still attempt to rename the same entry concurrently:

```mermaid
sequenceDiagram
    participant A as Administrator A
    participant B as Administrator B
    participant S as LDAP Server
    A->>S: Resolve stable ID -> DN uid=lan
    B->>S: Resolve stable ID -> DN uid=lan
    A->>S: Rename uid=lan -> uid=lan02
    S-->>A: Success
    B->>S: Rename uid=lan -> uid=lan03
    S-->>B: Source DN not found / reject
    Note over A,B: Must re-resolve rather than retrying old DN
```

An API version/ETag value can express the state a caller observed, **however** checking a version in application code and calling LDAP rename in a separate step still leaves a race window. Only claim atomic concurrency control when the directory server genuinely supports a compatible **conditional operation/assertion control** on that call path and it has been tested.

When the server does not support atomic preconditions, you can:

- Serialize rename requests for the same `personId` in a reliable coordinator, recognizing its limits if external writers modify the directory outside the system.
- Re-resolve the entry before sending, validating its current DN and active policies.
- Detect conflicts and ask the user to refresh data or review the change.
- Avoid automatically reverting a just-succeeded rename if another actor may already have acted on it.

An LDAP Modify DN on **a single entry** has protocol-level semantics. Yet "rename entry + update groups + update URLs + refresh caches" comprises **separate actions outside one another**, not guaranteed by `LdapTemplate.rename()` to form a single transaction.

## 9. Impact on DN References and Related Systems

An LDAP entry may be referenced by its **mutable DN** in multiple places:

| Reference location | Example | Action on DN change |
| --- | --- | --- |
| LDAP groups | `member`, `uniqueMember` | Check whether server updates automatically or explicit edits are needed |
| Management links | `manager`, `owner` | Verify structure and update permissions |
| Applications | User/group link tables keyed by DN | Prefer stable IDs or controlled migration |
| Cache/authorization | Group, profile, session caches | Invalidate or update by ID; check TTLs |
| URLs/integrations | DN used as a key in another system | Emit events and track consumer outcomes |
| Audits | Events linked to the old DN | Link via operation ID and stable person ID |

### 9.1. Do Not Assume Automatic Referential Integrity

After `rename()`, actively verify:

1. The user resides at the new DN with **the same stable identifier**.
2. Critical groups still contain valid references.
3. ACLs on the target branch changed visibility/edit rights as expected.
4. Whether caches or external systems use DNs as keys.

If the LDAP server has a plugin tracking renames and rewriting references automatically, determine precisely **which attributes** it manages, its scope, and its consistency guarantees. Never conclude a server handles every DN-valued attribute just because a group's `member` attribute updated in one test.

### 9.2. Updating Groups Is a Separate Operation from Rename

If you must replace a `member` value in a group, you can use `DirContextOperations` with `LdapTemplate.modifyAttributes()` or `ModificationItem[]`, according to server schema and ACLs.

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

// This is a separate task from rename, run only when the referential
// integrity policy explicitly requires application-driven updates.
DirContextOperations group =
        ldapTemplate.lookupContext(knownGroupRelativeDn);

group.removeAttributeValue("member", oldMemberFullDn);
group.addAttributeValue("member", newMemberFullDn);
ldapTemplate.modifyAttributes(group);
```

The snippet assumes `oldMemberFullDn` and `newMemberFullDn` are valid DN values, typed as `Name` if supported appropriately by the schema and Spring LDAP mapping; `knownGroupRelativeDn` is the group's name **relative to the ContextSource base**. Avoid editing manually if the server already rewrites references automatically, and verify add/remove behavior against schema, matching rules, and post-update group state.

**There is no shared transaction** between `rename(user)` and `modifyAttributes(group)` by default. If updating the group fails, record `referencesStatus=NEEDS_REVIEW` or trigger a resumable reconciliation job rather than deleting or reverse-renaming the user entry by default.

### 9.3. Subtree Renames and Child Entry DNs

If the renamed entry is an **OU containing children**, child entry DNs may change along the path; actual behavior and limits depend on the directory server. Evaluate:

- Does the server support renaming/moving subtrees, or reject operations on non-leaf entries?
- Are there limits on entry counts, permissions, or naming contexts?
- Do applications storing **absolute DNs of descendants** need updates?
- Does the identity management system allow moving entire branches, and how does it affect ACLs?

This is a higher-risk change than editing a single leaf entry's RDN. An API intended solely for renaming **employees** must prevent callers from passing an OU/admin ID and accidentally renaming an entire branch.

## 10. Security for Rename APIs

### 10.1. Two Permission Boundaries

Both **caller permissions in the application** and **LDAP permissions of the service identity** must be checked:

```text
HTTP Caller
  -> AuthN: authenticate identity
  -> Application AuthZ: permitted to rename personId / move branch?
  -> Policy: validate newUid, target OU, and entry state
  -> ContextSource with scoped LDAP writer identity
  -> LDAP server ACL: enforce Modify DN
```

Someone allowed to read profiles may **not** have permission to change RDNs. Someone allowed to rename RDNs inside People may **not** have permission to move entries into a sensitive branch such as `ou=Admins`. Express both boundaries explicitly in policy.

### 10.2. Never Derive Authorization from Client-Supplied Data

Inputs that should be **determined by the server or allowlists**:

- Request actor ID, roles, and tenant.
- Source entry via stable ID; callers cannot freely pick an arbitrary DN.
- Object classes allowed for renaming, avoiding accidental targeting of groups/OUs/admins.
- Source DN scope and target parent DN allowlist.
- Operation type: `RENAME_RDN` vs. `MOVE_ENTRY`, and branch-move justification.

Restrict `uid` string length and content per contract. Even though `LdapNameBuilder` escapes commas, the application can still reject UIDs containing commas by policy. Conversely, never rely on a single regex to consider a request authorized.

### 10.3. TLS, Credentials, and Connection Pooling

- Use **LDAPS** or **StartTLS** with certificate and hostname verification. Never disable certificate verification to "fix connection errors."
- Fetch `ContextSource` credentials from a secret manager or protected configuration source; never log secrets in audits or logs.
- Scope the LDAP service identity to **only the required source and destination branches**, rather than using a directory-wide admin account just to rename a few entries.
- Configure connect/read timeouts and monitor network errors; do not confuse search time limits with connection timeouts.
- If using pooling, verify compatibility with TLS, bind identity, context lifecycle, and server behavior; never reuse one user's context for another user.
- Apply rate limiting and volume controls on rename operations, especially on admin APIs that can impact caches/authorization.

**A successful search does not prove a caller is authenticated.** User login is a separate workflow (LDAP Bind with valid credentials, SSO, or another identity provider); never accept an empty password as valid simply because a server permits unauthenticated simple bind.

### 10.4. Safe Tracing Without Leaking DNs

In operational logs, typically only the following is needed:

```json
{
  "operation": "LDAP_MODIFY_DN",
  "operationId": "9f468e60-612f-4ebd-a08e-4c70d48a1ad2",
  "state": "UNKNOWN",
  "directoryErrorClass": "TIMEOUT",
  "durationMs": 1700
}
```

Actor, reason, and old/new DNs can live in a **strictly access-controlled audit store**. Avoid placing raw DNs in every INFO log line or metric label because DNs contain personal data and have high cardinality. **Never create metric labels from UID/DN/request ID**, as doing so explodes cardinality and risks leaking identifiers.

### 10.5. Do Not Broadcast Completion Too Early

An HTTP callback may receive a successful LDAP response while caches or groups have not yet updated. Avoid emitting an event like `PERSON_RENAMED_COMPLETELY` when only knowing the rename is `APPLIED`. Emit truthful events such as `LDAP_DN_CHANGED` and a separate status/reference event after reconciliation.

For multi-system integrations emitting events via a message broker, design outbox/delivery guarantees matching real infrastructure capabilities; never assume publishing a message and writing to LDAP form an atomic transaction.

## 11. Semantic Error Handling for Renames

Rename errors can occur during resolution, authorization, connection, LDAP Modify DN, auditing, or reference reconciliation. Never catch `Exception` broadly just to return `false` or "user not found."

| Error/scenario | Possible cause | Application handling |
| --- | --- | --- |
| Source entry does not exist | Wrong old DN, entry already moved/renamed/deleted | Check stable ID; report not-found/conflict semantically |
| Target DN already exists | Another entry occupies the name | Conflict; **do not rebind/overwrite** |
| Target parent does not exist | OU not provisioned or wrong branch | Reject move; never auto-create OUs outside policy |
| Insufficient permissions | LDAP ACL or application authorization | Report forbidden/authorization error; never escalate privileges |
| Naming violation | Invalid RDN, parent, or naming rule | Inspect DN builder and server policy |
| Schema violation | Invalid structure or attributes post-rename | Check object class, RDN, and `deleteoldrdn` |
| Server does not support move | Cross naming context, subtree, or server policy | Use a dedicated migration strategy if permitted |
| Referral/alias | Directory returned a referral or unexpected name resolution | Configure explicit referral policy; never follow untrusted external servers |
| TLS or bind failure | Certificate, credential, or server error | Never fall back to plain LDAP; report dependency error |
| Timeout **before knowing response** | Server may have applied Modify DN | Mark `UNKNOWN`, reconcile before retrying |
| Audit store fails to persist outcome | LDAP may have changed while journal did not update | Detect pending records, reconcile; do not erase real results |
| Rename succeeds yet group retains old DN | No automatic referential integrity | Track references needing handling; do not report full completion |

### 11.1. Explicit LDAP Error Cases vs. UNKNOWN

When the server returns a clear LDAP response that an operation was **rejected**, you can record `REJECTED` alongside the classified error code. If **no response is received**, the application cannot conclude the operation failed. Classification must rely on **genuinely observable evidence**, not guesswork from a Java exception class name alone.

In Spring LDAP, many JNDI `NamingException` types are translated into Spring LDAP runtime exceptions. Exact class names may vary by version and provider. Classify based on LDAP results, failure stage, and observable transport state; if rejection cannot be proven, preserve the `UNKNOWN` state.

### 11.2. Never Roll Back via Unconditional Reverse Rename

A common mistake: user rename succeeds, group update fails, so code automatically calls `rename(newDn, oldDn)` to "undo." This is dangerous because:

- Another actor may already have edited the entry, group, or new name after the first rename.
- The old DN may already have been claimed by another entry.
- Other systems may already have consumed the rename event.
- The reverse rename is itself a new operation that can time out or fail.

If rollback is required, design a dedicated **compensation workflow** that checks stable identity, preconditions, references, permissions, and auditing for the reversal. In many cases, reconciling and continuing to fix references is less risky.

## 12. Unit Tests: DNs, Permissions, and Rename Orchestration

Unit tests should prove logic **before touching an LDAP network**: constructing valid DNs, blocking unauthorized actors, preventing inputs from injecting unintended RDNs, and never calling rename twice for an already-claimed operation.

### 12.1. Testing DN Structure and RDN Escaping

```java
import static org.junit.jupiter.api.Assertions.*;

import javax.naming.Name;
import javax.naming.ldap.LdapName;
import org.junit.jupiter.api.Test;

class PersonDnPolicyTest {
    @Test
    void ordinaryUidProducesTwoRelativeRdns() throws Exception {
        Name name = PersonDnPolicy.inPeople("lan02");
        LdapName parsed = new LdapName(name.toString());

        assertEquals(2, parsed.size());
        // LdapName indices run from root RDN toward leaf RDN.
        assertEquals("People", parsed.getRdn(0).getValue());
        assertEquals("lan02", parsed.getRdn(1).getValue());
    }

    @Test
    void commaInRawUidIsNotAThirdRdn() throws Exception {
        Name name = PersonDnPolicy.inPeople("lan,dev");
        LdapName parsed = new LdapName(name.toString());

        assertEquals(2, parsed.size());
        assertEquals("lan,dev", parsed.getRdn(1).getValue());
    }

    @Test
    void blankUidIsRejectedBeforeLdapCall() {
        assertThrows(IllegalArgumentException.class,
                () -> PersonDnPolicy.inPeople("   "));
    }
}
```

The tests inspect **DN structure** rather than comparing escaped strings directly: the same DN can have equivalent representations for special characters. The builder preserving structure does not automatically decide whether a UID containing a comma is valid under business rules; if policy forbids it, add validation and a rejection test.

### 12.2. Testing That the Service Does Not Send Rename When Authorization Denies

Assuming the project uses JUnit 5 and Mockito:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.core.LdapTemplate;

class PersonRenameServiceTest {
    @Test
    void doesNotRenameWhenAuthorizerRejects() {
        LdapTemplate template = mock(LdapTemplate.class);
        PersonResolver resolver = id -> new ResolvedPerson(
                id, PersonDnPolicy.inPeople("lan"), "lan");
        RenameAuthorizer denied = (actor, person, target) -> {
            throw new SecurityException("Rename not permitted");
        };

        PersonRenameService service =
                new PersonRenameService(template, resolver, denied);

        assertThrows(SecurityException.class,
                () -> service.renameUid("actor-1", "person-742", "lan02"));
        verifyNoInteractions(template);
    }

    @Test
    void sendsOneRenameForApprovedRequest() {
        LdapTemplate template = mock(LdapTemplate.class);
        PersonResolver resolver = id -> new ResolvedPerson(
                id, PersonDnPolicy.inPeople("lan"), "lan");
        RenameAuthorizer allowed = (actor, person, target) -> {};
        PersonRenameService service =
                new PersonRenameService(template, resolver, allowed);

        service.renameUid("actor-1", "person-742", "lan02");

        verify(template).rename(
                PersonDnPolicy.inPeople("lan"),
                PersonDnPolicy.inPeople("lan02"));
        verifyNoMoreInteractions(template);
    }
}
```

These two tests only verify the **simple orchestration pattern in section 5**. They do not yet test the audit store, atomic idempotency, real ACL permissions, schema, rename outcomes, or reference consistency. A production API must test the coordinator and operation-state persistence.

### 12.3. Testing Idempotency at the Orchestration Layer

Write tests with a **fake audit store** or a test database enforcing unique constraints:

| Scenario | Expected outcome |
| --- | --- |
| Two requests with same key, same fingerprint | Only **one** LDAP Modify DN dispatch |
| Same key but different newUid | Conflict; second rename is not executed |
| Repeated request after `APPLIED` | Returns stored result; does not rename again |
| Repeated request while `UNKNOWN` | Returns status and triggers reconciliation; does not retry immediately |
| Audit store fails to persist intent | Rename is not sent |
| Persisting `APPLIED` fails after LDAP success | Mechanism exists to detect pending operation and trace for reconciliation |
| Two concurrent requests claim the same key | One request owns execution rights; the other does not call LDAP |

Simply mocking a `Map<String,Record>` does not prove **atomicity of key claiming** in a multi-instance deployment. Persistence/concurrency tests matching real infrastructure are required.

## 13. Integration Tests: Verifying Real LDAP and Traceability

Unit tests cannot verify whether the LDAP server supports move/subtree renames, how `deleteoldrdn` is applied, how ACLs behave, or whether groups automatically update DNs. Therefore, test against an **isolated directory server** with dedicated OUs, accounts, and mutable test fixtures.

### 13.1. Test Fixture

Example:

```text
dc=example,dc=org
├── ou=People
│   ├── uid=lan
│   └── uid=mai
├── ou=Contractors
└── ou=Groups
    └── cn=Developers
```

The `Developers` group references `uid=lan,ou=People,...`. Account `svc-reader` has read-only permissions; `svc-rename` has appropriate rename permissions inside the test branch, but is prohibited from modifying `ou=Admins` or branches outside the fixture.

Before each test, record **source DN, stable ID (if supported), readable attribute set, and reference state**. Run destructive/rename tests only on entries owned by the test suite, with identity-verified cleanup.

### 13.2. Integration Test Matrix

| Code | Scenario | Outcome to verify |
| --- | --- | --- |
| **REN-01** | Rename `uid=lan` to `uid=lan02` in People | New DN exists; old DN is absent in synchronized state |
| **REN-02** | Read entry after rename | Entry's stable ID preserved; mandatory data intact |
| **REN-03** | Inspect `uid` and RDN values after rename | `deleteoldrdn` behavior matches policy/schema |
| **REN-04** | Change only `cn` when RDN is uid | DN unchanged; uses Modify, never sends Modify DN |
| **REN-05** | Rename to a DN occupied by another entry | Server rejects conflict; target entry not overwritten |
| **REN-06** | Rename with no actual value change | Explicit no-op or defined outcome per policy |
| **REN-07** | New UID contains literal comma | Builder preserves RDN count or validation rejects per policy |
| **REN-08** | Client attempts to pass parent outside allowlist | Request rejected before reaching LDAP |
| **REN-09** | Permitted People → Contractors move | Entry resides in new OU with expected permissions/visibility |
| **REN-10** | Move to non-existent parent OU | OU is not auto-created; explicit error returned |
| **REN-11** | Move when account lacks destination permission | LDAP ACL denies; no privilege escalation |
| **REN-12** | Rename using read-only account | Server rejects |
| **REN-13** | Rename entire subtree in test environment | Verify actual server support and limits |
| **REN-14** | Move across another naming context | Record target directory's support or error behavior |
| **REN-15** | Group containing `member=oldDN` | Verify presence/absence of automatic referential integrity |
| **REN-16** | Group/application still references old DN | Record incomplete `referencesStatus`; do not declare full sync done |
| **REN-17** | Two actors rename the same entry concurrently | Race/conflict detected; never auto-retry old name |
| **REN-18** | Two requests with same idempotency key | Only one operation dispatches Modify DN |
| **REN-19** | Same key, different payload | Conflict and no second LDAP call |
| **REN-20** | Connection dropped after sending Modify DN | `UNKNOWN` state with ID-based reconciliation step |
| **REN-21** | New DN exists with different stable ID | Never mark rename as succeeded |
| **REN-22** | Audit intent cannot be persisted | Do not issue LDAP rename when auditing is mandatory |
| **REN-23** | LDAP succeeds yet writing audit outcome fails | Pending-detection mechanism and state investigation exist |
| **REN-24** | Untrusted TLS certificate | Connection rejected; no downgrade |
| **REN-25** | LDAP server timeout or referral | Error classified; never mark success unverified |
| **REN-26** | API response for unauthorized caller | Does not leak DNs, actor/audit details, or sensitive attributes |
| **REN-27** | Rename UID while looking up via application ID | Resolver still locates the right entry after DN change |
| **REN-28** | Query audit by operation ID | Returns valid intent/outcome/reconciliation trail without secrets |

Some tests require **controlled simulation of connection or audit-store failures**; never disrupt a production server. Never assume every "timeout" means the server applied the command; tests must prove the application **preserves uncertainty** until reconciliation completes.

### 13.3. Verifying with ldapsearch Before and After Rename

Read the entry at the source DN before the operation:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "uid=lan,ou=People,dc=example,dc=org" \
  -s base "(objectClass=*)" \
  uid cn sn mail
```

After the API reports Modify DN succeeded, read by the new DN:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "uid=lan02,ou=People,dc=example,dc=org" \
  -s base "(objectClass=*)" \
  uid cn sn mail
```

`-W` prompts for the password instead of exposing secrets on the command line. The two outputs above **do not by themselves prove stable identity** without also reading a stable identifier attribute actually supported by the server and allowed by ACLs. Compare against **the same directory/replica or account for replication lag**.

Inspect the group after renaming:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "cn=Developers,ou=Groups,dc=example,dc=org" \
  -s base "(objectClass=*)" member
```

If `member` still points to the old DN, update it according to policy/server capabilities rather than assuming rename completes all references automatically. If the LDAP server updates references automatically, still verify that outcome on that specific server and do not assume identical behavior on another product.

### 13.4. What Unit Tests Cannot Assert

Mockito verifying that `rename(oldDn, newDn)` was called **does not prove**:

- The server accepted LDAP Modify DN.
- How `deleteoldrdn` affected RDN attributes.
- ACLs allowed moving from the source OU to the target OU.
- Groups, manager/owner DNs, and caches hold the new reference.
- Entry identity was preserved during the move.
- Audit and LDAP writes succeeded together under real failure conditions.

That is precisely why integration tests with isolated fixtures and a reconciliation workflow are essential.

## 14. Capstone Exercise: Rename API with an Operation Journal

**Context:** A company uses Spring LDAP for its employee directory. Accounts have UIDs, while the application relies on a stable `personId`. Employees reside in `ou=People`, some belong to `ou=Contractors`, and groups hold `member` attributes pointing by DN.

**Implementation requirements:**

1. Define `POST /api/directory/people/{personId}/rename` with `newUid`, `reason`, and `Idempotency-Key`. Derive the actor from the security context rather than trusting client declarations.
2. Separate business logic for changing display name `cn` vs. changing `uid` in the RDN. Choose `modifyAttributes` or `rename` appropriately.
3. Resolve the source via a stable identifier available on the target directory; return an error if missing or non-unique.
4. Build `newDn` with `LdapNameBuilder`, restricting OUs by policy; never accept a full DN from the request body.
5. Check rename and move permissions separately. Use an LDAP writer identity scoped strictly to the test branch and LDAPS/StartTLS with verified certificates.
6. Persist a durable `RECORDED` record containing operation ID, actor, stable person ID, before/after state, reason, and a data-protected fingerprint.
7. Implement `Idempotency-Key` claiming backed by a unique constraint; test repeated requests, mismatched payloads, and two concurrent requests.
8. Send **one** properly constructed `LdapTemplate.rename(oldDn, newDn)`; do not treat `rename()` as updating all groups as well.
9. Persist `APPLIED` or `REJECTED` on clear responses; keep `UNKNOWN` if no reliable outcome was received.
10. Write a reconciliation step re-reading source/target DNs alongside the stable ID. Never confirm success based solely on target DN existence.
11. Check group `member` references and caches; distinguish the entry-renamed status from the downstream-systems-updated status.
12. Provide an authorized admin endpoint `GET /api/directory/rename-operations/{operationId}` to inspect status and disclosable audit details.
13. Write tests for permissions, DN conflicts, invalid input, dropped connections, client retries, idempotency, audit failures, and referential integrity.
14. Run all rename tests against a test LDAP server without touching real user data.

### Acceptance Criteria

| Requirement | Evidence |
| --- | --- |
| Proper identity | Uses stable person ID instead of relying purely on mutable UID/DN |
| Safe DNs | DNs constructed via builder and OU allowlist; no arbitrary client control |
| Explicit permissions | Application AuthN/AuthZ and LDAP ACLs enforced at the right layers |
| Accurate rename | `LdapTemplate.rename` with verified source/target DNs |
| Full traceability | Intent persisted before write; outcome or UNKNOWN recorded with reconciliation history |
| Controlled retries | Same key triggers no extra Modify DN; different payload rejected |
| No overclaiming | Entry rename and group references maintain separate statuses |
| Infrastructure handling | Timeouts, ACLs, and TLS errors are not turned into "not found" |
| Testing | Rule/DTO unit tests + server/audit/permission integration tests |

## 15. Self-Check Questions

**1. A user changes `cn`, yet the DN is `uid=lan,ou=People,...`. Is calling `rename()` necessary?**

No. If `cn` is not part of the RDN, a normal display-name change is an LDAP Modify on the `cn` attribute, not Modify DN.

**2. Why should you not accept arbitrary `oldDn` and `newDn` from JSON and pass them to `LdapTemplate.rename()`?**

Because callers could target out-of-scope entries/OUs, confuse relative/absolute DNs, or inject untrusted data into the naming structure. Use a stable ID to resolve the source DN and build the target DN from policy-approved RDNs and parents.

**3. Do `LdapNameBuilder` and `LdapQueryBuilder` perform the same escaping job?**

No. `LdapNameBuilder` formats DNs/RDNs per RFC 4514; `LdapQueryBuilder` formats filters per RFC 4515. Both syntaxes have different escaping rules.

**4. What does `deleteoldrdn` in LDAP Modify DN affect?**

It determines how old RDN values in the entry's attribute set are handled when changing the RDN. Applications must verify provider/server behavior and check schema after renaming, especially when UID/RDN requires a single unique value.

**5. Does a successful rename guarantee every group's `member` attribute automatically updates to the new DN?**

No. That depends on whether the directory server has a referential integrity plugin/mechanism. Applications must inspect and reconcile references according to policy.

**6. Does losing connection after sending a rename mean the server did not execute it?**

No. The server may have applied Modify DN before the response was lost. Record `UNKNOWN` and reconcile using stable identifiers and directory evidence.

**7. Why is the existence of the destination DN insufficient to prove a previous rename succeeded?**

Because that DN might belong to another entry or have been reused. Compare the **stable entry ID** and before/after state; if evidence is insufficient, keep `NEEDS_REVIEW`.

**8. Does `Idempotency-Key` replace concurrency control between two different administrators?**

No. It identifies repeated requests using the same key; two different actors can submit two distinct operations. You also need policies, state checks, conditional mechanisms, or serialization as appropriate.

**9. What should happen if persisting the `APPLIED` audit fails after the LDAP rename succeeded?**

Do not assume a SQL rollback undid LDAP. Maintain durable audit intent, detect pending records, and reconcile to update outcome evidence afterward.

**10. Why should you not automatically roll back a rename via reverse rename if updating a group fails?**

Because the entry/group may already have been modified further, the old DN may have been claimed, and other systems may already have processed the new event. Compensation is a separate operation requiring its own permissions, preconditions, checks, and audit.

**11. Does a rename API supporting moves to another OU need to check permissions on both source and destination?**

Yes. Beyond caller permissions, the LDAP server may require ACLs on both the source entry and destination branch. Use a parent DN allowlist and do not assume in-place rename permissions suffice for branch moves.

**12. A Mockito unit test verifies `ldapTemplate.rename(oldDn, newDn)` was called. Does that prove the system is safe to deploy?**

No. That test does not prove server acceptance of Modify DN, schema/RDN validity, TLS, ACLs, auditing, idempotency, group references, or real error handling. Integration tests with a test directory and appropriate audit store are mandatory.

## Summary

To **design a safe and traceable rename API** in SPRING_LDAP, do not start from an isolated `rename()` call. Start from the contract:

```text
Authenticated actor + stable personId + allowed newUid/branch
    -> Resolve source entry and verify permissions
    -> Build target DN using LdapNameBuilder
    -> Claim idempotency key and record durable audit intent
    -> LdapTemplate.rename(oldDn, newDn)
    -> Record APPLIED / REJECTED / UNKNOWN based on evidence
    -> Re-read and verify stable ID and RDN attributes
    -> Reconcile groups, caches, ACLs, and related systems
    -> Expose accurate status to authorized callers
```

**`LdapTemplate.rename()` is the tool for executing LDAP Modify DN**, not an automatic solution for the entire identity-renaming contract. A safe API requires scoped source/target DNs, two-tier authorization, TLS, name normalization/escaping, concurrency control, and protection against blind retries. A traceable API requires operation IDs, durable auditing, an `UNKNOWN` state when outcomes are not received, and a reconciliation workflow using **stable entry identifiers**.

For moves and renames, never claim all references are updated without verification. Schema, ACLs, `deleteoldrdn` behavior, subtree renames, and referential integrity **depend on the directory server**. Verify against your real LDAP server, test against isolated fixtures, and choose continuation/recovery paths suited to your data.

### References

- **Spring LDAP Reference Documentation** — `LdapTemplate`, `ContextSource`, DNs, and CRUD operations: https://docs.spring.io/spring-ldap/reference/.
- **Spring LDAP Javadoc — LdapTemplate** — `rename`, `lookup`, `search` overloads: https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html.
- **Spring LDAP Javadoc — LdapNameBuilder**: https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapNameBuilder.html.
- **Java SE JNDI API** — `javax.naming.Name`, `javax.naming.ldap.LdapName`, `DirContext.rename`.
- **RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol**, Modify DN section: https://www.rfc-editor.org/rfc/rfc4511.
- **RFC 4512 — LDAP: Directory Information Models**, DIT, RDN, schema, and attributes: https://www.rfc-editor.org/rfc/rfc4512.
- **RFC 4513 — LDAP: Authentication Methods and Security Mechanisms**: https://www.rfc-editor.org/rfc/rfc4513.
- **RFC 4514 — LDAP: String Representation of Distinguished Names**: https://www.rfc-editor.org/rfc/rfc4514.
- **RFC 4515 — LDAP: String Representation of Search Filters**: https://www.rfc-editor.org/rfc/rfc4515.
- **RFC 4528 — Lightweight Directory Access Protocol (LDAP) Assertion Control**, if directory server and client support atomic preconditions: https://www.rfc-editor.org/rfc/rfc4528.
