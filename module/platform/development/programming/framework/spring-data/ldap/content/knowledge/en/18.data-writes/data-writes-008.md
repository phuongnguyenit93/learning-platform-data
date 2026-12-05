# Deleting an Entry with `unbind`

In Spring Data LDAP, an entry is deleted from the directory using the **unbind** operation of `LdapTemplate` or a repository. Example:

~~~java
ldapTemplate.unbind(dn);
~~~

The method name can be misleading: `unbind(dn)` on `LdapOperations` means **delete the entry at that DN from the LDAP tree**. It is not a logout or connection-close operation. At the protocol level, LDAP also has a separate `UnbindRequest` to terminate a session; in JNDI, `Context.close()` closes a context/connection, whereas `Context.unbind(name)` removes a name/entry from the namespace.

Under RFC 4511, a standard LDAP `DeleteRequest` can only delete a **leaf entry** (an entry with no subordinate entries). Spring LDAP provides an additional overload `unbind(dn, true)` to recursively delete child entries before deleting the parent entry. That is a multi-delete sequence; it does not turn the entire tree deletion into an atomic transaction.

This lesson belongs to the **Data Writes** chapter of the `SPRING_DATA_LDAP` module. We will learn how to safely build DNs, use `LdapTemplate.unbind`, JNDI `DirContext.unbind`, and `LdapRepository.deleteById`, handle non-leaf entries, enforce deletion permissions, manage group references, and test against a real directory.

> **Key rule:** verify the exact entry and scope before deleting. Use single-leaf deletion for normal operations; only use recursive deletion when business logic explicitly confirms the entire subtree may be removed.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain that `unbind` in Spring LDAP means deleting an entry.
2. Distinguish entry deletion from the LDAP protocol `UnbindRequest` and closing a `DirContext`.
3. Understand why LDAP `DeleteRequest` applies only to leaf entries under RFC 4511.
4. Use `LdapTemplate.unbind(Name)` and `unbind(Name, boolean)` with the right semantics.
5. Build DNs with `LdapNameBuilder`, avoiding string concatenation from untrusted input.
6. Delete entries with JNDI `DirContext.unbind` and manage context lifecycles.
7. Delete by ID via `LdapRepository.deleteById(Name)` without confusing it with subtree deletion.
8. Distinguish not-found, non-leaf, insufficient-permission, and connection errors.
9. Design authorization and LDAP ACLs specifically for Delete operations.
10. Identify DN references in `groupOfNames.member` and other attributes that may remain after deletion.
11. Understand transaction limits, recursive deletion, retries, and recovery capabilities.
12. Write integration tests confirming the target entry was deleted while unrelated entries remain.

## 2. LDAP Entries and DNs Used for Deletion

LDAP stores data as entries in a Directory Information Tree (DIT). Each entry has a **Distinguished Name (DN)** unique within the directory scope.

Example:

~~~text
dc=example,dc=org
└── ou=people
    ├── uid=lan
    ├── uid=minh
    └── uid=mai
~~~

Lan's entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
~~~

In the example, the full DN is:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

If `ContextSource` is configured with `base=dc=example,dc=org`, standard Spring LDAP operations accept a DN relative to that base:

~~~text
uid=lan,ou=people
~~~

Maintain consistent DN conventions in the application:

| Component | Example | Role |
| --- | --- | --- |
| Naming context/base | `dc=example,dc=org` | Relative root configured on `ContextSource`. |
| Relative DN | `uid=lan,ou=people` | Entry name passed to `LdapTemplate` when base is configured. |
| Full DN | `uid=lan,ou=people,dc=example,dc=org` | Directory-wide entry identifier, useful for logs/audits and references. |
| RDN | `uid=lan` | Immediate naming component of the entry. |

Deleting the wrong DN can wipe out someone else's data or remove an OU containing many child entries. Therefore, APIs should accept only a business identifier such as `uid`, and the service should construct the DN within an authorized branch.

## 3. Distinguishing Three Similarly Named Operations

This is the most important distinction when learning `unbind`.

| API | Meaning | Deletes LDAP Entry? |
| --- | --- | :---: |
| `LdapTemplate.unbind(dn)` | Deletes the entry at the specified DN. | **Yes** |
| `DirContext.unbind(name)` | JNDI removes the binding/entry from the namespace. | **Yes** |
| LDAP protocol `UnbindRequest` | Terminates the current LDAP session. | **No** |
| `DirContext.close()` | Closes the context and releases resources. | **No** |
| `LdapUtils.closeContext(ctx)` | Closes the context via Spring LDAP utility. | **No** |

### 3.1. JNDI `Context.unbind(name)`

JNDI defines `Context.unbind(name)` to remove a named binding from the namespace. With the JNDI LDAP provider, this maps to the LDAP Delete operation.

~~~java
ctx.unbind("uid=lan,ou=people");
~~~

This command deletes Lan's entry if the context uses the matching naming base and the LDAP server permits the Delete.

### 3.2. LDAP protocol `UnbindRequest`

LDAPv3 defines an operation named `UnbindRequest`. Under RFC 4511, it notifies the server that the client is terminating the LDAP session. This operation has no response and does not delete any entry.

In Java, closing the context:

~~~java
ctx.close();
~~~

releases the context; with an LDAP provider, the corresponding LDAP session is closed according to provider mechanics.

### 3.3. Spring LDAP `LdapOperations.unbind`

Spring LDAP names the method after the JNDI API:

~~~java
ldapTemplate.unbind(dn);
~~~

This method invokes entry deletion and manages plumbing such as obtaining the context, translating JNDI errors to Spring LDAP exceptions, and closing the context. **Never use this method to log out**, and do not confuse it with `LdapUtils.closeContext`.

## 4. LDAP `DeleteRequest` Deletes Only Leaf Entries

RFC 4511 Section 4.8 specifies that the Delete operation can only delete a **leaf entry**, meaning an entry with no subordinate entries.

Example tree:

~~~text
ou=people,dc=example,dc=org
├── uid=lan
│   └── cn=addresses
└── uid=minh
~~~

- Deleting `uid=lan,...` with a standard `DeleteRequest` fails because Lan still has child entry `cn=addresses`.
- Deleting `cn=addresses,...` first allows Lan to become a leaf entry.
- `uid=minh,...` can be deleted directly if it has no children and ACLs permit.

When a server refuses to delete a non-leaf entry, the LDAP result code is typically `notAllowedOnNonLeaf (66)`. JNDI providers may map this to `ContextNotEmptyException`; Spring LDAP provides `org.springframework.ldap.ContextNotEmptyException`.

### Deletion order diagram

~~~mermaid
flowchart TD
    A["ou=people"] --> B["uid=lan"]
    B --> C["cn=addresses"]
    A --> D["uid=minh"]
    C --> E["Delete leaf entry first"]
    E --> F["Delete uid=lan once empty"]
    D --> G["Delete uid=minh directly if childless"]
~~~

**Never assume deleting a parent automatically deletes children** when sending a standard LDAP `DeleteRequest`.

## 5. Using `LdapTemplate.unbind` to Delete an Entry

For Spring LDAP applications, `LdapTemplate` is the clean choice for deletion.

### 5.1. Building DNs with `LdapNameBuilder`

~~~java
import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;

Name personDn = LdapNameBuilder
        .newInstance("ou=people")
        .add("uid", "lan")
        .build();
~~~

If `ContextSource.base=dc=example,dc=org`, the constructed DN is:

~~~text
uid=lan,ou=people
~~~

`LdapNameBuilder` constructs structured DNs and handles RDN value encoding. Avoid manual string concatenation:

~~~java
// Unsafe when uid comes directly from HTTP.
String dn = "uid=" + uidFromRequest + ",ou=people";
ldapTemplate.unbind(dn);
~~~

A UID containing commas, plus signs, equals signs, or special characters can alter DN parsing if unescaped. DN escaping under RFC 4514 differs from LDAP filter escaping under RFC 4515.

### 5.2. Deleting with `Name`

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonDeletionExample {

    private final LdapTemplate ldapTemplate;

    public PersonDeletionExample(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void deletePerson(String uid) {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        ldapTemplate.unbind(dn);
    }
}
~~~

`unbind(Name)` deletes **one entry**. The entry must be a leaf. If the DN does not exist, it may throw Spring LDAP `NameNotFoundException`. If the entry has children, it may throw `ContextNotEmptyException` or the provider's corresponding exception.

### 5.3. Deleting with `String`

You can pass the DN as a string:

~~~java
ldapTemplate.unbind("uid=lan,ou=people");
~~~

Using `Name` generally expresses DN structure more clearly, especially when RDNs are built from input. String DNs should only be used when already safely constructed/validated.

## 6. User Deletion Service with Validation and Authorization

In real applications, controllers should not call `ldapTemplate.unbind` directly with a client-supplied DN. Separate out a service responsible for:

- Validating the UID against identifier rules.
- Constructing the DN inside an allowed OU.
- Using a template configured with a service account that has scoped Delete permissions.
- Checking the HTTP caller's authorization.
- Translating LDAP errors to business errors.
- Recording an audit log after the directory confirms success.

### 6.1. Service

~~~java
package com.example.directory.service;

import javax.naming.Name;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.ContextNotEmptyException;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class PersonDeletionService {

    private final LdapTemplate writerTemplate;

    public PersonDeletionService(
            @Qualifier("directoryWriterTemplate")
            LdapTemplate writerTemplate) {
        this.writerTemplate = writerTemplate;
    }

    @PreAuthorize("hasAuthority('DIRECTORY_PERSON_DELETE')")
    public void deleteByUid(String uid) {
        validateUid(uid);

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        try {
            // Delete leaf entry only. Do not auto-delete subtree.
            writerTemplate.unbind(dn);
        } catch (NameNotFoundException missing) {
            throw new PersonNotFoundException(
                    "Person does not exist", missing);
        } catch (ContextNotEmptyException hasChildren) {
            throw new PersonHasChildrenException(
                    "Person entry has subordinate entries", hasChildren);
        }
    }

    private static void validateUid(String uid) {
        if (uid == null
                || !uid.matches("[a-z][a-z0-9._-]{2,31}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }
}
~~~

`PersonNotFoundException` and `PersonHasChildrenException` are application-defined domain exceptions.

### 6.2. Why not search for existence first and then delete?

A common pattern is:

~~~java
if (repository.existsById(dn)) {
    ldapTemplate.unbind(dn);
}
~~~

These are two separate requests. The entry can be deleted or altered between the check and the Delete (race condition). If you need an authoritative outcome, execute the Delete and handle the response of the Delete itself.

A pre-check is only helpful if business logic needs to display details or branch into another workflow, yet it **does not replace** server checks and does not create an atomic transaction.

### 6.3. Do not let clients pick arbitrary DNs

The API accepts `uid` and the service fixes the base `ou=people`. Never build endpoints like:

~~~text
DELETE /api/v1/ldap?dn=dc=example,dc=org
~~~

or accept `recursive=true` without a dedicated policy. Clients must never decide to delete an OU, group, service account, or root naming context.

## 7. REST API for Delete Operations

Example controller:

~~~java
package com.example.directory.web;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.example.directory.service.PersonDeletionService;

@RestController
@RequestMapping("/api/v1/people")
public class PersonDeletionController {

    private final PersonDeletionService deletionService;

    public PersonDeletionController(
            PersonDeletionService deletionService) {
        this.deletionService = deletionService;
    }

    @DeleteMapping("/{uid}")
    public ResponseEntity<Void> delete(
            @PathVariable String uid) {
        deletionService.deleteByUid(uid);
        return ResponseEntity.noContent().build();
    }
}
~~~

Request:

~~~http
DELETE /api/v1/people/lan
~~~

When deletion succeeds, the API returns `204 No Content`.

### HTTP authorization

`@PreAuthorize("hasAuthority('DIRECTORY_PERSON_DELETE')")` requires enabling `@EnableMethodSecurity`. The controller can also be secured via `SecurityFilterChain`. Never rely on the frontend hiding a Delete button.

HTTP caller permissions and LDAP service account permissions are two independent layers:

| Layer | Question |
| --- | --- |
| Spring Security | Is the user calling the API allowed to request deleting this person? |
| LDAP Bind identity | Which Bind DN is the application using to execute the Delete? |
| LDAP ACL | Does that Bind DN have permission to delete the target entry and meet server constraints? |

Even when the caller holds the authority, the LDAP server can still reject the operation if the service account lacks Delete ACLs. Conversely, the service account having Delete permission does not mean any HTTP user may call the endpoint.

## 8. Handling Delete Errors

Common errors:

| Spring LDAP Error | Meaning | Resolution |
| --- | --- | --- |
| `NameNotFoundException` | Target DN does not exist. | Return 404 or an idempotent response per API contract. |
| `ContextNotEmptyException` | Entry still has subordinate entries. | Keep entry intact; require handling children or a dedicated subtree workflow. |
| `NoPermissionException` | LDAP ACL denied. | Inspect Bind DN and ACLs; do not retry as admin. |
| `CommunicationException` | Connection/network failure. | Record unknown state; reconcile before retrying. |
| `ServiceUnavailableException` | Directory unavailable. | Return temporary service error. |
| `InvalidNameException` | Invalid DN. | Check DN construction; do not leak raw DNs. |
| `UncategorizedLdapException` | Provider could not map a specific error. | Preserve cause for internal investigation. |

### 8.1. Missing entry and DELETE idempotency

HTTP DELETE is often designed to be idempotent: calling it multiple times does not change the final state after the first call. However, LDAP Delete on an already-deleted DN can return `noSuchObject`, mapped by JNDI to `NameNotFoundException`.

The application must choose an explicit policy:

- **Strict:** first success returns 204; subsequent not-found returns 404.
- **Idempotent response:** if the target already does not exist, treat the final state as achieved and return 204.
- **Audit-oriented:** log "deleted" and "already absent" distinctly, even if both return 204.

Never catch every `NamingException` and return 204; ACL, TLS, or server-unavailable errors do not mean the entry is deleted.

### 8.2. Do not retry blindly when the connection drops after Delete

If the client sends Delete and loses the connection before receiving a response, the client does not know whether the server deleted the entry. Before retrying, reconcile state with a controlled read.

Do not treat a network error as "definitely failed" or "definitely deleted" without a confirming response.

## 9. Deleting Entries with Children: Recursive Overload

Spring LDAP provides the overload:

~~~java
ldapTemplate.unbind(dn, true);
~~~

The `LdapOperations` Javadoc describes `unbind(Name, boolean recursive)` as removing the entry and optionally all descendants. If `recursive=false` and the entry has children, the operation fails.

### 9.1. Comparing the two overloads

| Call | Meaning |
| --- | --- |
| `unbind(dn)` | Deletes a single leaf entry. |
| `unbind(dn, false)` | Deletes a single leaf entry; fails if it has children. |
| `unbind(dn, true)` | Spring LDAP deletes descendants and then deletes the root entry. |

For ordinary operations, prefer `unbind(dn)`. Use `recursive=true` only for separately authorized and confirmed use cases.

### 9.2. Recursive `unbind` is not an atomic subtree `DeleteRequest`

Standard LDAP `DeleteRequest` deletes only a leaf entry. Spring LDAP's recursive overload is a client-side utility: the framework traverses child contexts, deletes them in order, and then deletes the root entry.

Consequences:

- Multiple Delete requests may be sent to the server.
- If one child is rejected, part of the subtree may already be deleted before the error occurs.
- There is no automatic rollback for entries already deleted.
- It can fail if a child entry is added concurrently during traversal.
- Requires list/read permissions on descendants and Delete permissions on each entry.
- Referrals or server differences may prevent completion as expected.

Never expose `recursive` as an arbitrary flag in a public API. Create a dedicated business method, such as `deleteDepartmentSubtree`, restrict the DN to a specific OU, verify entry counts, and write audit logs.

### 9.3. Example of deleting a confirmed subtree

~~~java
public void deleteTestOrganizationalUnit(String validatedOuName) {
    if (validatedOuName == null
            || !validatedOuName.matches("[a-z0-9-]{2,40}")) {
        throw new IllegalArgumentException("Invalid OU name");
    }

    Name subtreeDn = LdapNameBuilder
            .newInstance("ou=departments")
            .add("ou", validatedOuName)
            .build();

    // Only invoke in a workflow where the entire subtree is confirmed.
    ldapTemplate.unbind(subtreeDn, true);
}
~~~

This illustrative code must sit behind OU admin authorization checks, scope validation, and a confirmation workflow. Never take `validatedOuName` from a raw client DN and never use a broad base like `dc=example,dc=org` as a recursive target.

## 10. Deleting via JNDI `DirContext.unbind`

When direct JNDI calls are required, obtain a context from `ContextSource` and call `DirContext.unbind`.

~~~java
package com.example.directory.adapter;

import javax.naming.NamingException;
import javax.naming.directory.DirContext;

import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

public class RawJndiDeleteAdapter {

    private final ContextSource contextSource;

    public RawJndiDeleteAdapter(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public void delete(String relativeDn) {
        DirContext ctx = null;
        try {
            ctx = contextSource.getReadWriteContext();

            // DN relative to ContextSource.base.
            ctx.unbind(relativeDn);
        } catch (NamingException ex) {
            throw LdapUtils.convertLdapException(ex);
        } finally {
            LdapUtils.closeContext(ctx);
        }
    }
}
~~~

Key points:

1. `getReadWriteContext()` obtains a context using `ContextSource`'s default credentials.
2. `ctx.unbind(relativeDn)` performs entry deletion.
3. JNDI may throw checked `javax.naming.NamingException`.
4. `LdapUtils.convertLdapException` translates JNDI errors into Spring LDAP's unchecked hierarchy.
5. `LdapUtils.closeContext(ctx)` closes the context whether the operation succeeds or fails.

If using `LdapTemplate.unbind`, you do not need to manage contexts or exception conversion manually; the template handles both.

**Never mutate `ContextSource.setUserDn`/`setPassword` on a singleton bean per request.** Use a separately configured writer service account, or a controlled identity mechanism if genuinely needed.

## 11. Deleting via Spring Data LDAP Repository

`LdapRepository` extends `ListCrudRepository`/`CrudRepository` and inherits:

- `delete(entity)`
- `deleteById(Name id)`
- `deleteAll(Iterable)`
- `deleteAllById(Iterable)`
- `deleteAll()`

Example entity:

~~~java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    // Constructors/getters/setters in a real application.
}
~~~

Repository:

~~~java
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
}
~~~

Delete by ID:

~~~java
Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", validatedUid)
        .build();

personRepository.deleteById(dn);
~~~

Delete entity:

~~~java
DirectoryPerson person = personRepository.findById(dn)
        .orElseThrow(PersonNotFoundException::new);

personRepository.delete(person);
~~~

### Does repository delete work recursively?

Do not assume CRUD repository methods automatically delete subtrees. `deleteById` deletes the entry matching the ID per repository implementation; it is not an API for deleting all descendants.

If the entry has children, the server can reject the Delete just like `LdapTemplate.unbind(dn)`. If recursive deletion is needed, use an explicitly designed and separately tested workflow.

### Be careful with `deleteAll`

`repository.deleteAll()` can delete every entity managed by the repository. Never call it from normal user endpoints or without bounding repository/base/filters. For batch deletes, use a validated, audited list of IDs and limit batch sizes to avoid heavy load and hard-to-handle partial failures.

## 12. ACLs: Deletion Permissions Live on the LDAP Server

Java authorization is necessary, yet it does not replace directory ACLs.

### 12.1. OpenLDAP: `entry` and `children`

In OpenLDAP, ACLs have two important pseudo-attributes:

- `entry`: controls permissions on the target entry itself.
- `children`: controls permissions on the set of direct child entries of an entry.

According to OpenLDAP documentation, to Delete an entry, the requester needs `write` on `entry` of the target entry **and** `write` on `children` of the parent entry.

Illustrative policy example (not a complete production configuration):

~~~text
# Allow service deleter to operate on entries in OU people.
access to dn.subtree="ou=people,dc=example,dc=org" attrs=entry
    by dn.exact="cn=svc-person-deleter,ou=service,dc=example,dc=org" write
    by * none

# Allow deleting direct child entries from parent within people scope.
access to dn.subtree="ou=people,dc=example,dc=org" attrs=children
    by dn.exact="cn=svc-person-deleter,ou=service,dc=example,dc=org" write
    by * none
~~~

This only **illustrates the two required permissions**. You must review ACL ordering, existing rules, parent entries, Search/Read permissions needed by the workflow, and policies for the specific database. Never paste these two rules into production without reviewing the full configuration.

### 12.2. Active Directory and other directories

Active Directory has its own access control entries and extended rights; do not use OpenLDAP `olcAccess` syntax for AD. Deleting may require Delete permission on the object or Delete Child permission on the parent, depending on object type and policy. Test with the exact service account and live OU.

### 12.3. Do not use `rootdn`/full admin for applications

Never use OpenLDAP `rootdn` or Domain Admin as credentials for a standard deletion endpoint. Root/admin bypasses normal ACL restrictions and prevents tests from reflecting the application's real permissions.

Create a service account scoped to Delete within the required subtree. If an application has both read-only and delete features, separate Bind DNs/credentials so a bug in a reader API cannot turn into directory-wide deletion rights.

## 13. Deleting Entries Referenced by Groups or Other Entries

A user entry can be referenced by DN across multiple attributes:

~~~ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: uid=lan,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org
~~~

If Lan is deleted, the `member` attribute on the group may still hold Lan's DN, depending on the server and configured referential integrity mechanisms.

### 13.1. LDAP has no universal cascade delete

An LDAP `DeleteRequest` deletes the target entry. The protocol defines no universal rule that DN attributes in other entries are automatically cleaned up.

Therefore, never assume deleting `uid=lan` will automatically:
- Remove Lan from all groups.
- Update every `manager`, `owner`, `seeAlso`, or custom DN-valued attribute.
- Remove relationships in other applications.
- Revoke previously issued sessions/tokens.

Some servers have dedicated features. For instance, OpenLDAP provides the `slapo-refint` overlay to maintain references across configured attributes. Linked attributes in AD also have their own semantics. Specific behavior must be verified per server, schema, and configuration; never treat it as a universal guarantee of `unbind`.

### 13.2. `groupOfNames` requires `member`

Under the LDAP user applications schema in RFC 4519, `groupOfNames` requires the `member` attribute. If a user-deletion workflow removes the user's DN from a group and that was the last member, the group may no longer satisfy the schema.

Business rules must explicitly decide:
- Delete the group if it has no remaining members and is no longer needed.
- Switch to a group model/schema that allows empty groups if policy permits.
- Replace the member with another valid entry per design.
- Keep the user in a disabled/tombstone state for a retention period instead of deleting immediately.

Never let a membership-cleanup job automatically delete the last value and assume the group entry remains valid.

### 13.3. User deletion workflow with membership management

A business workflow might consist of:

1. Verify the actor is authorized to delete the user.
2. Locate related groups/references within the permitted scope.
3. Check business constraints and retention policies.
4. Remove or update memberships in compliance with the server schema.
5. Verify groups remain valid.
6. Delete the user entry via `unbind`.
7. Write audit logs and reconcile if any step fails.

These are **multiple LDAP operations**, not a single atomic Delete. If step 5 or 6 fails after step 4 succeeds, a recovery/reconciliation workflow is needed.

## 14. Hard Delete vs. Soft Delete?

LDAP does not provide a uniform soft-delete flag across all directories. Two common strategies exist:

| Strategy | Implementation | When Appropriate |
| --- | --- | --- |
| Hard delete | Use `unbind(dn)` to physically delete the entry. | Retention policy permits physical deletion and references are handled. |
| Soft delete/tombstone | Mark status such as `accountStatus=disabled` or a defined business attribute. | Need to keep history, support recovery, or defer physical deletion. |

Attribute names and semantics depend on schema/directory. Never add `deleted=true` unless the schema permits it and all consuming applications understand that attribute.

### Soft delete example using modify

~~~java
ModificationItem disable = new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("accountStatus", "disabled"));

ldapTemplate.modifyAttributes(
        personDn,
        new ModificationItem[] { disable });
~~~

This snippet is illustrative only if the actual schema and applications define `accountStatus`. In Active Directory, disabled state is represented via AD's specific schema/attributes; never use this generic example as an AD configuration.

Soft delete must also enforce ACLs, authentication checks, and access revocation. An entry marked disabled that other applications still treat as active is an integration bug.

## 15. Transactions, Consistency, and Recoverability

A single `LdapTemplate.unbind(dn)` call for one entry is a single Delete operation. However, a multi-step workflow (removing group references, deleting a user, deleting an OU) does not automatically become an atomic transaction.

### 15.1. Do not assume `@Transactional` undoes Delete

Transaction extensions or compensating transaction mechanisms may exist depending on configuration, yet never assume a generic `@Transactional` will roll back all LDAP operations.

Once a Delete succeeds, the directory has removed the entry. If a later request fails, Spring cannot automatically restore the entry and all its attributes without snapshot/backup data and a recovery workflow.

### 15.2. Recursive delete can be partial

`unbind(dn, true)` may issue multiple list/delete calls. If one child is rejected or the server disconnects midway, some entries are deleted while others remain.

Design batch outcomes with statuses such as:
- `COMPLETED`: entire target deleted and reconciled.
- `PARTIAL`: some descendants deleted; controlled continuation/recovery required.
- `FAILED`: incomplete; determine actual state before retrying.

Never return HTTP 204 for an incomplete recursive workflow simply because some children disappeared.

### 15.3. Backup, tombstone, and audit

Before deleting high-value data, operational policies may require:
- Snapshotting/exporting the entry to be deleted with appropriate permissions.
- Recording DN, object type, actor, request ID, and timestamp.
- Not logging passwords or unnecessary personal data.
- Having backup/restore or entry recreation procedures.
- Explicitly recording actual status after network errors with unknown outcomes.

The audit record must reflect **the server confirmed deletion**, not merely that the application sent the request.

## 16. Error Classification and HTTP Mapping

Important LDAP result codes:

| LDAP Result Code | Name | Meaning |
| ---: | --- | --- |
| 0 | `success` | Delete succeeded. |
| 32 | `noSuchObject` | Target DN does not exist. |
| 34 | `invalidDNSyntax` | Invalid DN. |
| 50 | `insufficientAccessRights` | Bind DN lacks sufficient permissions. |
| 51 | `busy` | Server busy. |
| 52 | `unavailable` | Server or subsystem unavailable. |
| 53 | `unwillingToPerform` | Server refuses due to policy/conditions. |
| 66 | `notAllowedOnNonLeaf` | Entry still has subordinate entries. |

Spring LDAP typically translates JNDI exceptions into its own runtime exceptions, such as:
- `NameNotFoundException`.
- `ContextNotEmptyException`.
- `NoPermissionException`.
- `CommunicationException`.
- `ServiceUnavailableException`.
- `InvalidNameException`.

Exact mapping depends on the JNDI provider and server. Never parse `getMessage()` to guess result codes; preserve `cause` for internal diagnostics.

### Suggested HTTP status codes

| Business State | Possible HTTP Status |
| --- | ---: |
| Deletion succeeded | 204 |
| DN does not exist under strict policy | 404 |
| Entry has children, recursive delete disallowed | 409 |
| Caller lacks API permission | 403 |
| Directory service unavailable | 503 |
| Gateway timeout | 504 |
| Invalid UID/DN input | 400 |
| Misconfigured service account ACL | 500 or 503 per internal contract, without raw diagnostics |

These are application contract choices, not a mandatory LDAP-to-HTTP code mapping rule.

### Domain error handler example

~~~java
@RestControllerAdvice
public class PersonDeleteErrorHandler {

    public record ApiError(String code, String message) {}

    @ExceptionHandler(PersonNotFoundException.class)
    ResponseEntity<ApiError> notFound() {
        return ResponseEntity.status(404).body(
                new ApiError(
                        "PERSON_NOT_FOUND",
                        "The requested person does not exist"));
    }

    @ExceptionHandler(PersonHasChildrenException.class)
    ResponseEntity<ApiError> hasChildren() {
        return ResponseEntity.status(409).body(
                new ApiError(
                        "ENTRY_HAS_CHILDREN",
                        "The entry cannot be deleted while children exist"));
    }
}
~~~

Never return `exception.getMessage()` or `getExplanation()` to the client. Those strings can expose DNs, servers, ACL setups, or internal data.

## 17. Testing with JUnit and an LDAP Server

Deletion must be tested against a dedicated directory. Never run Delete tests against production LDAP or real user data.

### 17.1. LDIF Fixtures

Create a leaf user:

~~~ldif
dn: uid=delete-me,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: delete-me
cn: Delete Me
sn: Me
~~~

And a tree with a child:

~~~ldif
dn: uid=parent-test,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: parent-test
cn: Parent Test
sn: Test

dn: cn=addresses,uid=parent-test,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: addresses
~~~

The second fixture verifies that deleting an entry with a child is rejected unless the recursive overload is used. The test schema must support the corresponding `objectClass` and naming context.

### 17.2. Deleting a leaf entry

~~~java
import static org.junit.jupiter.api.Assertions.*;

import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class PersonUnbindIntegrationTest {

    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void deletesLeafEntry() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "delete-me")
                .build();

        ldapTemplate.unbind(dn);

        assertThrows(
                NameNotFoundException.class,
                () -> ldapTemplate.lookup(dn)
        );
    }
}
~~~

The test must run after fixtures are loaded. If the test runs multiple times, recreate fixtures beforehand or use uniquely named entries.

### 17.3. Entry with children must be rejected

~~~java
@Test
void refusesToDeleteNonLeafEntry() {
    Name parentDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", "parent-test")
            .build();

    assertThrows(
            org.springframework.ldap.ContextNotEmptyException.class,
            () -> ldapTemplate.unbind(parentDn)
    );

    // Parent remains because DeleteRequest does not delete non-leaf entries.
    assertDoesNotThrow(() -> ldapTemplate.lookup(parentDn));
}
~~~

If the server/provider maps the error differently, inspect the actual cause/result code and adjust the test for the supported directory. Never make a test pass by removing the assertion that the entry still exists.

### 17.4. Recursive delete in a test fixture

~~~java
@Test
void recursiveUnbindDeletesChildrenAndParent() {
    Name parentDn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", "parent-test")
            .build();

    ldapTemplate.unbind(parentDn, true);

    assertThrows(
            NameNotFoundException.class,
            () -> ldapTemplate.lookup(parentDn)
    );
}
~~~

In a real integration suite, also assert that the child DN `cn=addresses` is gone. Never use recursive delete to clean up a base OU shared across multiple tests.

### 17.5. Test matrix

| Test Case | Expected Result |
| --- | --- |
| Delete an existing leaf DN | Succeeds. |
| Re-delete an already absent DN | `NameNotFoundException` or idempotent result per service policy. |
| Delete a DN with children using default `unbind` | Rejected. |
| Recursive delete on test subtree | Deletes descendants and then root if all steps succeed. |
| Reader Bind DN attempts Delete | Rejected by LDAP per ACL. |
| Writer Bind DN deletes within granted OU | Succeeds. |
| Writer deletes entry outside granted OU | Rejected by ACL. |
| DN input with special characters | DN builder constructs exact DN without deleting wrong entry. |
| Invalid UID | Blocked by validation before LDAP. |
| Caller lacks authority | HTTP 403, LDAP is not called. |
| Entry deleted concurrently by another request | One request succeeds; the other handles not-found per policy. |
| Server disconnects after Delete sent | Reconcile state before retrying. |
| Child added to parent concurrently | Parent Delete may fail; do not report false success. |
| Group still references user DN | Reference workflow handles per policy; do not assume cascade. |
| Invalid TLS certificate | Connection fails; no plaintext fallback. |
| Recursive delete hits ACL error on one child | Record partial failure; do not claim full subtree was deleted. |

### 17.6. Testing HTTP authorization

With Spring Security Test, verify that a caller lacking authority cannot invoke the deletion service. Example:

~~~java
@Test
@WithMockUser(authorities = "DIRECTORY_READ")
void readerCannotDeletePerson() throws Exception {
    mvc.perform(delete("/api/v1/people/lan")
            .with(csrf()))
       .andExpect(status().isForbidden());
}
~~~

This example assumes the endpoint has CSRF configured properly and uses Spring Security method/request authorization. Verify that the service is not invoked when the caller lacks permission; an HTTP 403 caused by CSRF does not prove role authorization works.

## 18. Practicing with `ldapdelete`

In a test OpenLDAP environment, you can use `ldapdelete` to verify the Delete operation:

~~~bash
ldapdelete -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-person-deleter,ou=service,dc=example,dc=org" -W \
  "uid=delete-me,ou=people,dc=example,dc=org"
~~~

- `-H` selects the LDAPS endpoint.
- `-D` is the Bind DN with Delete rights in the granted scope.
- `-W` prompts for the password interactively.
- The final argument is the full DN of the entry to delete.

If the entry still has children, the command fails with `notAllowedOnNonLeaf`. Standard `ldapdelete` does not automatically delete an entire subtree.

**Never** pass passwords directly on the command line or run this command against a production DN without change approval and backups per operational policy.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `LdapTemplate.unbind` is logout | Accidentally deletes user entry. | Close contexts/sessions with the proper close API. |
| Thinking LDAP Delete cascades automatically | Parent still has children, so Delete fails. | Delete leaves first or use a controlled recursive workflow. |
| Accepting arbitrary DNs from HTTP | Can delete outside the permitted subtree. | Accept UID/business ID and build a fixed-base DN. |
| Concatenating DNs as strings | Special RDNs can parse incorrectly. | Use `LdapNameBuilder`. |
| Using `unbind(dn, true)` by default | Can wipe out an entire tree unintentionally. | Use only in dedicated, narrow-scoped workflows. |
| Thinking recursive delete is one atomic LDAP request | Can partially delete on mid-way failure. | Audit, reconcile, and recover. |
| Searching existence then deleting and trusting result | Race condition between the two requests. | Execute Delete directly and handle its response. |
| Catching all exceptions and returning 204 | Hides ACL/network errors and reports false success. | Apply idempotent policy only to `NameNotFound`. |
| Granting reader service account Delete rights | A bug in a read API can delete data. | Separate Bind DNs and ACLs by function. |
| Using `rootdn`/Domain Admin | Bypasses least-privilege boundaries. | Use service accounts scoped to OU/operation. |
| Ignoring group references | Leaves dangling DNs referencing deleted entries. | Handle referential integrity / dedicated workflows. |
| Calling `repository.deleteAll()` carelessly | Deletes unintended entries. | Use explicit IDs and bounded batches. |
| Assuming `@Transactional` restores LDAP Delete | Deleted data does not come back automatically. | Use snapshots, compensation, and reconciliation. |
| Retrying immediately on network timeout | May mask a completed Delete or trigger new errors. | Read to reconcile before retrying. |
| Not testing with real ACLs | Code passes as admin yet fails in production. | Test with the real Bind DN and server policy. |

## 20. Pre-Production Checklist for Delete

| Item | Acceptance Criterion |
| --- | --- |
| DN | Built from validated business ID with fixed base. |
| Scope | Deletion permitted only inside approved subtree. |
| Child entries | Leaf-only by default; recursive has a dedicated workflow. |
| Authorization | Caller holds appropriate Delete authority. |
| LDAP ACL | Service Bind DN has exact entry/parent children rights or equivalent server rights. |
| Credentials | Never use `rootdn`/Domain Admin for standard APIs. |
| References | Identify group memberships and DN references before deleting user. |
| Schema | Check `objectClass` constraints, e.g., `groupOfNames.member`. |
| Transactions | Do not assume multiple Deletes are atomic. |
| Recovery | Have backup/retention/tombstone or appropriate restore procedures. |
| Idempotency | Define response clearly when DN does not exist. |
| Audit | Log actor, target ID, request ID, outcome, and timestamp. |
| Security | TLS, secret manager, no logging of credentials/sensitive entries. |
| Testing | Tests cover leaf, non-leaf, recursive, ACLs, concurrency, and failures. |
| Operations | Reconcile after network errors or partial recursive deletes. |

## 21. Practice Exercises

**Exercise 1 — Deleting a leaf entry.** Create `uid=delete-me` under `ou=people`. Build the DN with `LdapNameBuilder` and delete it with `LdapTemplate.unbind(Name)`. Look it up afterward to verify the entry is gone.

**Exercise 2 — Entry with children.** Create `uid=parent-test` with child entry `cn=addresses`. Call `unbind(parentDn)` and observe the error. Explain why RFC 4511 restricts Delete to leaf entries.

**Exercise 3 — Recursive unbind.** On a dedicated fixture, call `unbind(parentDn, true)`. Verify both child and parent disappear. Describe the requests and partial failure that can occur if one child is denied by ACLs.

**Exercise 4 — Safe DN construction.** Test a UID containing a comma or plus sign in a fixture. Compare string concatenation against `LdapNameBuilder` and prove the valid DN is constructed.

**Exercise 5 — Repository delete.** Write an `LdapRepository` for `DirectoryPerson` and delete with `deleteById(Name)`. Compare with `LdapTemplate.unbind`; verify that repository delete does not automatically delete a subtree.

**Exercise 6 — ACLs.** Attempt to delete a fixture with a reader Bind DN; the server must reject it. Use a deleter account with proper permissions in the test OU to delete the same fixture.

**Exercise 7 — Group membership.** Create a `groupOfNames` group with two members. Delete one user and inspect referential integrity per server configuration. Then test a single-member group and evaluate schema rules when removing the last member.

**Exercise 8 — Idempotency.** Call DELETE twice for the same UID. Design a 204/404 contract and ensure ACL/network errors are never treated as "already deleted".

**Exercise 9 — Concurrency.** Two concurrent requests delete the same DN. Determine the second request's response and how auditing avoids recording two false success events.

**Exercise 10 — Partial subtree.** Intentionally deny one child via ACL during a recursive delete in a test directory. Verify that some entries may already be deleted and propose a reconciliation procedure.

## 22. Self-Assessment Questions

1. Does `LdapTemplate.unbind(dn)` delete an entry or close an LDAP session?
2. How does the LDAP protocol `UnbindRequest` differ from JNDI `Context.unbind(name)`?
3. Why does LDAP `DeleteRequest` delete only leaf entries?
4. What condition does `notAllowedOnNonLeaf (66)` indicate?
5. How is a relative DN used when `ContextSource` has a base?
6. Why should DNs be constructed with `LdapNameBuilder`?
7. How do `unbind(Name)` and `unbind(Name, true)` differ?
8. Why can recursive `unbind` cause partial deletes?
9. Does `LdapRepository.deleteById(Name)` automatically delete all descendants?
10. Why should you not accept arbitrary DNs from HTTP clients?
11. What permissions does OpenLDAP require on the entry and parent to Delete?
12. Why are server ACLs still required even if the service has `@PreAuthorize`?
13. Does LDAP provide cascade delete for all DN-valued references?
14. Can `groupOfNames` exist validly without any `member`?
15. Why might deleting a user require updating group memberships beforehand?
16. On a network timeout after Delete, why must you reconcile before retrying?
17. Does `@Transactional` automatically restore a deleted LDAP entry?
18. When should soft delete/tombstone be used instead of `unbind`?
19. How do you test that a service account cannot delete outside its OU?
20. In what cases should recursive delete be used instead of leaf entry deletion?

**Key takeaway:** `unbind(dn)` in Spring LDAP means **delete the entry from the directory**. Standard LDAP `DeleteRequest` deletes only leaf entries; `unbind(dn, true)` is a Spring LDAP recursive descendant-deletion utility that can leave partial results if any step fails. Build DNs safely, restrict subtrees, enforce authorization and ACLs, handle group references, maintain audits, and never treat multi-step deletions as an atomic transaction.

### References

- [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html): `unbind(Name)`, `unbind(Name, boolean)`, `delete(Object)`, and entry deletion semantics.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `unbind` implementation and recursive deletion.
- [Spring Data LDAP — LdapRepository API](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapRepository.html): repository inherited `delete`/`deleteById`.
- [Spring Data LDAP — Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html): repository configuration and ODM requirements.
- [RFC 4511 — LDAP: The Protocol, Section 4.3 and 4.8](https://www.rfc-editor.org/rfc/rfc4511): Unbind operation terminating session; Delete operation applying only to leaf entries and result codes.
- [Java SE — Context API](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/Context.html): `unbind(name)` and `close()` in JNDI.
- [Java SE — DirContext API](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/DirContext.html): directory operations and JNDI exceptions.
- [OpenLDAP 2.6 Administrator's Guide — Access Control](https://www.openldap.org/doc/admin26/access-control.html): `entry` and `children` permissions required for Add/Delete, DN-based ACLs, and rule ordering.
- [OpenLDAP — Referential Integrity Overlay (slapo-refint)](https://www.openldap.org/software/man.cgi?query=slapo-refint): mechanism for maintaining certain DN references when an entry is deleted or renamed.
- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519): `groupOfNames` schema and `member` attribute.
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN representation and escaping.
- [Spring LDAP — LdapNameBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html): structured DN construction.
