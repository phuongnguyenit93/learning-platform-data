# Impact of Referrals and Server Capabilities When Renaming/Moving in Spring LDAP

In an LDAP directory service, renaming an entry (`rename`) and moving an entry to another branch (`move`) often look simple: pass the old DN and new DN to `LdapTemplate.rename(oldDn, newDn)`. However, the operation succeeds only when **the server handling the request can perform the DN change within the scope of data it manages**. When a directory tree spans multiple naming contexts, backends, or servers, **referrals** and **server capabilities** become decisive factors.

This lesson focuses on recognizing those boundaries, configuring referral handling in Spring LDAP/JNDI, and checking server capabilities before renaming or moving entries. The goal is to build directory management features with predictable behavior, accurate error classification, and no false assumptions that LDAP supports every DN change.

## 1. Understanding the Rename/Move Operation Precisely

Under LDAPv3 (RFC 4511), renaming and moving are performed via **Modify DN**, with key fields:

| Field in ModifyDNRequest | Meaning |
| --- | --- |
| `entry` | Current DN of the entry to rename or move |
| `newrdn` | New RDN, e.g., `uid=an` or `uid=an.nguyen` |
| `deleteoldrdn` | Whether to remove attribute values belonging to the old RDN |
| `newSuperior` (optional) | DN of the new parent entry if moving to another branch |

Directory tree example:

~~~text
dc=example,dc=org
├── ou=people
│   └── uid=an
└── ou=alumni
~~~

Two requests with different meanings:

- **Rename under same parent:** `uid=an,ou=people,dc=example,dc=org` to `uid=an.nguyen,ou=people,dc=example,dc=org`. Only changes the RDN.
- **Move to a new parent:** `uid=an,ou=people,dc=example,dc=org` to `uid=an,ou=alumni,dc=example,dc=org`. The RDN remains unchanged; `newSuperior` changes.

A single operation can **both change the RDN and move the parent**. Per the protocol, the entry whose DN changes may have child entries: the request can affect **the entire subtree**, provided the server implements and permits that operation.

~~~mermaid
flowchart TD
    A["Application calls LdapTemplate.rename"] --> B["JNDI sends LDAP Modify DN"]
    B --> C{"Server manages old DN and new parent?"}
    C -->|Yes| D{"Do schema, ACLs, features, and constraints allow it?"}
    D -->|Yes| E["Change DN and return success"]
    D -->|No| F["Return appropriate LDAP error"]
    C -->|No| G["May return referral or scope/multiple DSAs error"]
    G --> H["Client must interpret topology and referral policy"]
~~~

**Fundamental limitation:** RFC 4511 explicitly states that clients must not expect to arbitrarily move entries or subtrees **between servers or between naming contexts**. A single Spring LDAP `rename` call does not automatically create a cross-server data-migration transaction.

## 2. What Is a Referral and Why Does It Affect Moves?

A **Referral** is a mechanism by which an LDAP server directs a client to another LDAP endpoint when the referenced data or branch resides elsewhere. The response can include one or more LDAP URLs, such as:

~~~text
ldap://ldap-branch.example.org/ou=people,dc=branch,dc=example,dc=org
~~~

Suppose the system has:

~~~text
Server A (dc=example,dc=org)
├── ou=people
│   └── uid=an
└── ou=external  --> referral to Server B

Server B (dc=branch,dc=example,dc=org)
└── ou=external
~~~

If a client requests moving `uid=an` from `ou=people` on Server A to a branch managed on Server B, the issue is not merely "finding where Server B is." **Whether Server A has the authority and mechanism to execute a cross-scope move** is what decides the outcome. Automatically following a referral URL does not turn the original Modify DN operation into a cross-server entry transfer.

Key distinctions:

| Concept | Nature | Impact on rename/move |
| --- | --- | --- |
| **Referral** | Pointer to another server/DN | May cause the client to connect to the referred endpoint, but does not guarantee cross-server move support |
| **Alias** | Entry pointing to another name in the directory | Modify DN **does not dereference aliases** when resolving `entry` or `newSuperior` per RFC 4511 |
| **Replication** | Multiple servers holding copies of a data scope | Replicas may serve reads without necessarily accepting writes; identify the write target |
| **Naming context / suffix** | Naming scope managed by a backend/server | Moving across this boundary may be blocked even if both DNs share a DNS domain |
| **Connection failover** | Switching endpoints when a prior endpoint is unavailable | Not equivalent to referrals and does not expand Modify DN capabilities |

For **named subordinate referrals**, RFC 3296 also specifies handling behavior: if `newSuperior` is a referral object or lies beneath a referral object, the server **should** return `affectsMultipleDSAs`. This explains why a move request can be rejected even when the client can read the destination branch's URL.

## 3. Referral Configuration in Spring LDAP and JNDI

Spring LDAP uses `ContextSource` to create JNDI connections. The `referral` configuration on `LdapContextSource` (inherited from `AbstractContextSource`) maps to the JNDI property `Context.REFERRAL` (`java.naming.referral`).

| Value | Basic JNDI behavior | When used with rename/move |
| --- | --- | --- |
| `ignore` | Does not automatically follow referrals; for LDAPv3, Java's built-in JNDI provider typically sends ManageDsaIT to treat referral entries like regular entries | Useful when administrative boundaries must remain visible; does not mean every call will succeed |
| `follow` | JNDI attempts to follow referral URLs automatically | May connect to another server and hit auth/TLS/naming-context errors; does not guarantee cross-server moves |
| `throw` | JNDI throws `ReferralException` so the caller explicitly decides how to proceed | Suitable when you need to explicitly inspect endpoints, apply policies, and reject unintended redirects |

In standard JNDI LDAP providers, the default is `ignore`. An illustrative Spring LDAP configuration:

~~~java
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource contextSource = new LdapContextSource();
contextSource.setUrl("ldaps://ldap1.example.org:636");
contextSource.setBase("dc=example,dc=org");

// Explicitly choose referral handling policy before initializing the context:
contextSource.setReferral("throw");

// In a real Spring application, supply bind DN/credentials
// from secure configuration and let Spring initialize the ContextSource bean.
~~~

If declared in Spring XML, the configuration attribute can be written as:

~~~xml
<ldap:context-source
    url="ldaps://ldap1.example.org:636"
    base="dc=example,dc=org"
    referral="throw"
    username="${directory.bind-dn}"
    password="${directory.bind-password}" />
~~~

This XML snippet assumes the application has enabled the Spring LDAP namespace and securely configured properties; `directory.bind-dn`/`directory.bind-password` are illustrative property names.

**Two important notes:**

1. `LdapTemplate` translates many JNDI exceptions into Spring LDAP's exception hierarchy. Therefore, when calling `LdapTemplate.rename(...)`, do not assume you can catch `javax.naming.ReferralException` directly as when using `DirContext` manually. If you truly need to **follow referrals manually**, design explicit referral context acquisition, re-authentication, and error handling at the appropriate JNDI layer.
2. `LdapTemplate.setIgnorePartialResultException(true)` is an option supporting certain **search scenarios** that encounter partial results/referrals, especially in some Active Directory deployments. It is **not** a switch to ignore `rename` errors or turn an unsupported move into a success.

Never enable `follow` automatically for all write requests without evaluating the referred endpoint. Verify trusted destination hosts, DNS, TLS transport, certificates, bind permissions, and policies preventing credential leakage to untrusted targets. Limit referral hop counts to avoid redirect loops.

## 4. Server Capability: What Operations Does the Server Actually Support?

LDAP defines the Modify DN **protocol**, yet each server/backend may impose different limits regarding tree structure, schema, ACLs, data partitioning, and child entry counts. Support for **same-parent rename**, **same-suffix move**, **entire-subtree move**, and **cross-naming-context move** is not necessarily uniform.

You can start inspecting from the **root DSE** (empty base DN, `base` scope). The root DSE contains operational attributes such as:

| Attribute | Information |
| --- | --- |
| `namingContexts` | Naming contexts/suffixes advertised by the server |
| `supportedLDAPVersion` | Advertised LDAP versions |
| `supportedControl` | OIDs of supported LDAP controls |
| `supportedExtension` | OIDs of supported extended operations |
| `supportedFeatures` | OIDs of advertised features |
| `supportedSASLMechanisms` | Supported SASL mechanisms, useful when evaluating authentication |

Illustrative read command (on a machine with `ldapsearch` and a test endpoint):

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap1.example.org:636 \
  -b "" -s base "(objectClass=*)" \
  namingContexts supportedLDAPVersion supportedControl \
  supportedExtension supportedFeatures
~~~

Root DSE attributes are **operational attributes** and usually must be requested **explicitly by name**. On some servers, visibility also depends on configuration or permissions. Hence, not seeing a value in the response is insufficient to prove the server lacks all related features.

In particular, **there is no universal root DSE flag meaning "can arbitrarily move across any suffix/server."** `supportedFeatures` or `supportedControl` only reflect specific OIDs. To confirm actual DN modification behavior, consult the documentation for your exact **product + version + backend**, then test valid scenarios in a staging environment.

### Active Directory Case

Active Directory supports Modify DN with its own constraints. Moving an object **between domains** differs from changing OUs **within the same domain**: per Microsoft protocol documentation, cross-domain moves require the dedicated LDAP control `LDAP_SERVER_CROSSDOM_MOVE_TARGET_OID` and specific conditions on domain controllers, roles, objects, and permissions. This **is not provided automatically** by a regular `LdapTemplate.rename(oldDn, newDn)` call; AD LDS also does not support cross-domain moves via that mechanism.

Do not apply Active Directory-specific rules as if they were universal rules for OpenLDAP, 389 Directory Server, or other LDAP servers.

## 5. Pre-Evaluation Before Renaming/Moving

Before moving an entry, perform the following checks against the server receiving the write request:

1. **DN validity and scope:** Do the old DN, new RDN, and new parent DN satisfy the schema and fall within the same scope the server is allowed to process? If `ContextSource` sets a base DN, DNs passed to `LdapTemplate` are relative to that base.
2. **Existence:** Does the source entry exist, does the destination parent entry exist, and is the destination DN free of collisions?
3. **Permissions:** Does the bind account have the necessary permissions on the old entry, old parent, new parent, and affected attributes?
4. **Schema and structural constraints:** Is the object class permitted under the new parent type, is the new RDN valid, and does the server allow subtree moves?
5. **Server boundaries:** Is the destination DN a real branch managed by the server or a referral to another DSA? Does it require server-specific controls or APIs?
6. **Reference consequences:** Do groups, ACLs, applications, or other systems store the old DN? Rewriting those references depends on product/configuration and cannot be assumed automatic.

Illustrative example of a **move within the same naming context**, where `ContextSource` has base `dc=example,dc=org` and both `ou=people` and `ou=alumni` are managed by the same server:

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryMoveService {

    private final LdapTemplate ldapTemplate;

    public DirectoryMoveService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void moveUserToAlumni(String uid) {
        String safeUid = requireUid(uid);
        Name oldDn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", safeUid)
            .build();

        Name newDn = LdapNameBuilder.newInstance()
            .add("ou", "alumni")
            .add("uid", safeUid)
            .build();

        // Send a Modify DN request; the server decides whether to permit it.
        ldapTemplate.rename(oldDn, newDn);
    }

    private static String requireUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }
        return uid;
    }
}
~~~

`LdapNameBuilder` constructs the DN component by component and handles RDN value escaping. However, **it does not ensure a UID complies with business rules or guard against authorization risks**. In a real application, validate UIDs against policy, restrict allowed destination branches, and protect the operation with authorization checks.

A single `LdapTemplate.rename` call does not guarantee that another server can automatically accept the entry. If moving from `dc=example,dc=org` to `dc=other,dc=org`, you cannot simply swap `newDn` in the example and treat it as a multi-system migration workflow.

## 6. Error Analysis: Referral or Server Capability?

The LDAP server returns a result code; Spring LDAP/JNDI may translate it into an exception. The following cases help distinguish root causes instead of blindly tweaking referral configuration:

| LDAP result | Possible cause | Verification step |
| --- | --- | --- |
| `referral` | DN or branch belongs to a referred endpoint | Inspect LDAP URL, naming contexts, `referral` policy, endpoint, and auth |
| `affectsMultipleDSAs` | Request spans multiple DSAs; target is or lies under a referral object per RFC 3296 | Verify server/naming-context boundaries; do not blindly retry on another server |
| `unwillingToPerform` | Server rejected due to policy or implementation limits | Read diagnostic message and vendor docs; check move constraints |
| `noSuchObject` | Source entry or target parent does not exist / name mismatch | Look up exact DN and inspect `matchedDN` if returned |
| `entryAlreadyExists` | New DN is already occupied | Inspect destination entry and naming rules; do not overwrite |
| `insufficientAccessRights` | Bind account lacks required permissions | Check ACLs on source, target parent, and related policies |
| `namingViolation`, `objectClassViolation` | New name or position violates schema | Check RDN, object class, `nameForms`/parent-child rules where applicable |
| `constraintViolation` or other server error | A server/backend constraint was violated, depending on case | Inspect exact result code, server message, and product documentation |

Do not conclude `referral` is the only reason a move fails: the exact same request can hit **ACLs, schema, backend limits, and policies**, even while a regular search can still read the entry.

Specifically, receiving `affectsMultipleDSAs` when trying to move an entry to another branch **does not mean** you should enable `Context.REFERRAL=follow`. The client must determine whether the transfer is supported or requires a dedicated migration workflow.

## 7. Real-World Scenarios

### 7.1. Renaming Within an OU

~~~text
uid=an,ou=people,dc=example,dc=org
    -> uid=an.nguyen,ou=people,dc=example,dc=org
~~~

Usually the simplest case if the server permits editing the RDN. Watch `deleteoldrdn`, the schema of `uid`, and applications referencing the old DN. Spring LDAP invokes `rename` via JNDI; how `deleteoldrdn` is set also depends on the JNDI provider and configuration. Do not assume every server keeps or removes the old RDN value identically.

### 7.2. Moving a User from people to alumni Within the Same Suffix

~~~text
uid=an,ou=people,dc=example,dc=org
    -> uid=an,ou=alumni,dc=example,dc=org
~~~

If both reside in the same writable backend/server and the target parent exists, Modify DN can fulfill the request. However, schema, ACLs, or vendor policies can still reject it. Re-check both the old DN and new DN, especially with replicas or concurrent updates.

### 7.3. Moving to a Branch Managed by Another Server

~~~text
uid=an,ou=people,dc=example,dc=org       (Server A)
    -> uid=an,ou=staff,dc=branch,dc=org    (Server B)
~~~

This may be a **data migration** problem rather than a standard rename. If the LDAP product has no officially supported cross-server move mechanism, the workflow may require:

1. Mapping schema, parent, mandatory attributes, and permissions on the destination server.
2. Creating the new entry on the destination server via an approved provisioning workflow; handling attributes that cannot be directly exported/imported.
3. Verifying the destination entry, identity, application state, and related groups/references.
4. Redirecting clients or updating DN references according to plan.
5. Deleting the source entry only after confirming the transition meets requirements.

The `create -> verify -> update references -> delete` steps are **not atomic** across two servers; a mid-flight failure can leave duplicate entries or stale references. Recovery mechanisms, idempotency, and progress logs are needed. Do not assume you can copy passwords, server-managed attributes, UUIDs, ACLs, or credentials intact.

## 8. Testing to Confirm Server Limits

On an LDAP test server with a representative topology, prepare sample entries and run trials:

| Test case | Condition | Observations to record |
| --- | --- | --- |
| Rename within same OU | Source entry exists, target RDN unused | Success/failure; DN after change; old RDN value |
| Move to OU in same suffix | Target parent exists in same backend | Whether `newSuperior` is supported; ACLs/schema; child entries if any |
| Move to non-existent parent | Target DN has a non-existent parent | Result code and `matchedDN` if present |
| Move to referral subtree | Parent is or lies under a referral entry | `referral` or `affectsMultipleDSAs` and JNDI behavior |
| Move to another suffix or server | Two distinct naming contexts | Whether server rejects or requires a specific API/control |
| Encountering referral under three configs | `ignore`, `throw`, `follow` in turn | Client behavior, target URL, bind permissions, actual errors |
| Reading via replica after DN change | Server uses replication | Old/new DNs may appear at different times; identify read target |

During verification, look up the old DN and new DN directly to observe state. `NameNotFoundException` from looking up the old DN is a signal that the old DN is no longer present **at that read point**, whereas connection/permission errors do not prove the entry disappeared. In distributed LDAP setups, reading immediately from a replica may still return stale data due to replication lag.

For each error, log the operation name, **result code**, diagnostic message stripped of sensitive data, target endpoint, and DN scope. Avoid logging passwords, session secrets, or full entry contents. When retrying, distinguish transient network errors from unsupported operations; repeatedly retrying `affectsMultipleDSAs` generally will not overcome a topology boundary.

## 9. Practice Exercise

A Spring LDAP system has two branches:

~~~text
Server A:
  dc=example,dc=org
  ├── ou=people
  │   └── uid=an
  └── ou=archive (referral to Server B)

Server B:
  dc=archive,dc=org
  └── ou=archive
~~~

Answer the following:

1. If calling `ldapTemplate.rename("uid=an,ou=people", "uid=an,ou=archive")` on Server A, why can you not be sure the operation will succeed just because the target OU exists as a referral?
2. If the server returns `affectsMultipleDSAs`, does switching `referral` from `ignore` to `follow` guarantee resolving the issue?
3. If the root DSE advertises `supportedLDAPVersion: 3`, can you infer that the server supports every type of move?
4. Why is `LdapTemplate.setIgnorePartialResultException(true)` not a fix for rename failures?
5. When you must create the entry on Server B and then delete the entry on Server A, what must be verified and prepared for recovery before the source deletion step?

**Hints:** (1) a referral provides another server's location, not the ability to transfer entries across boundaries; (2) no, the error reflects DSA scope; (3) no, LDAPv3 defines Modify DN syntax, yet servers may reject operations based on topology/policy; (4) that flag handles partial search results; (5) verify the destination entry, permissions, schema, attributes, and business references, while preparing to handle partially completed states.

## 10. Key Takeaways

- `LdapTemplate.rename(oldDn, newDn)` relies on **Modify DN** capabilities provided by the LDAP server/JNDI. Renaming within an OU, moving within a suffix, and moving across servers have different support conditions.
- **Referrals indicate where data resides**; they do not create an atomic cross-server entry transfer.
- `LdapContextSource.setReferral("ignore" | "follow" | "throw")` determines how JNDI reacts to referrals. Choose based on topology, security, permissions, and control over target endpoints.
- Reading the **root DSE** and server documentation provides guidance; actual move capabilities must be verified on the exact product, backend, and version. There is no universal LDAP flag confirming every move type.
- Distinguish `referral`, `affectsMultipleDSAs`, schema/ACL errors, and connection errors to decide whether to adjust configuration, change design, or execute a dedicated migration workflow.

### References

- [RFC 4511 — LDAPv3, Section 4.9 Modify DN](https://www.rfc-editor.org/rfc/rfc4511.html#section-4.9)
- [RFC 3296 — Named Subordinate References, Section 5.6.2](https://www.rfc-editor.org/rfc/rfc3296.html#section-5.6.2)
- [RFC 4512 — Root DSE and capability-advertising attributes](https://www.rfc-editor.org/rfc/rfc4512.html#section-5.1)
- [Oracle JNDI Tutorial — Referrals in the JNDI](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html)
- [Spring LDAP — AbstractContextSource.setReferral](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html)
- [Spring LDAP — LdapTemplate.rename](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html)
- [Microsoft Open Specifications — Cross Domain Move](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/69e21ea9-05ef-4fcd-88f0-03104128891b)
