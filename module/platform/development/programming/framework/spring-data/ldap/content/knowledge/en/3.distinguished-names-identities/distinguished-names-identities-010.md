# Distinguishing Mutable DNs from Stable Identifiers Like entryUUID or objectGUID

An employee has the DN `uid=lan,ou=people,dc=example,dc=org`. When the organization moves this person to OU `engineering`, the DN can change to `uid=lan,ou=engineering,dc=example,dc=org`. If an external system only stores the old DN as a reference key, the next lookup can fail. Worse, after the old entry is deleted, a new entry can be recreated at that exact same DN; the DN string stays identical, yet it represents a completely different object.

Therefore, two concepts must be separated:

- **DN (Distinguished Name)** indicates where the entry currently resides in the directory tree.
- **Stable entry identifier** identifies the same object across renames or moves, provided the directory supports and preserves that attribute.

In LDAP, a common choice is the operational attribute `entryUUID` defined in RFC 4530. In Microsoft Active Directory, the commonly used counterpart is `objectGUID`. These two attributes are not one shared standard: `entryUUID` is an RFC-defined UUID attribute; `objectGUID` is a binary GUID defined by Active Directory's schema. Both differ from a DN in purpose and retrieval method. [RFC 4530](https://www.rfc-editor.org/rfc/rfc4530) · [Microsoft: Object Names and Identities](https://learn.microsoft.com/en-us/windows/win32/ad/object-names-and-identities).

This lesson belongs to the **Distinguished Names and Identities** chapter of the `SPRING_DATA_LDAP` module. The module covers accessing an LDAP directory via Spring Data LDAP repositories and mapping hierarchical entries to Java objects, including DN, `objectClass`, schemas, repositories, `LdapTemplate`, CRUD, safe filters, connection security, and testing. This lesson focuses on choosing the right identifier, maintaining references when DNs change, and avoiding confusion between a tree address and an object's long-lived identity.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why a DN can change when an entry is renamed or moved.
- Distinguish DN, RDN, `entryUUID`, `objectGUID`, `objectSid`, and business attributes such as `uid`/email.
- Describe `entryUUID` per RFC 4530: operational attribute, server-assigned, single-valued, not client-modifiable, and immutable over the entry's lifetime.
- Understand `objectGUID` as an Active Directory-specific 16-byte binary attribute, stable across renames/moves.
- Recognize why deleting and recreating an entry at the same DN does not restore the old identity.
- Read `entryUUID` explicitly via `LdapTemplate` because operational attributes are not returned by default.
- Read `objectGUID` as a `byte[]` and convert it to a UUID with the proper byte order.
- Design a model that stores both the stable identifier and the current DN.
- Update caches, database references, and LDAP relationships when an entry moves.
- Handle differences across LDAP servers, Active Directory, replication, and migrations.
- Test rename, move, delete/recreate, and identifier retrieval failures.
- Protect stable identifiers in logs, APIs, and synchronization data.

## 2. A DN Is a Directory Tree Address, Not an Immutable Key

A DN combines the entry's RDN with its ancestors' RDNs up to the naming context. Example:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

The DN indicates that the entry has RDN `uid=lan`, resides under `ou=people`, and belongs to the naming context `dc=example,dc=org`.

When the entry is renamed or moved:

~~~text
Before:
uid=lan,ou=people,dc=example,dc=org

After:
uid=lan,ou=engineering,dc=example,dc=org
~~~

The object may still represent the same person in business terms, yet its DN has changed. The old DN is no longer the entry's current address.

RFC 4530 explicitly notes that a DN is not a stable identifier: a new object may be identified by a DN that previously belonged to another object that was renamed or deleted. This is why clients may need a directory-server-assigned UUID to distinguish objects. [RFC 4530, Background and Intended Use](https://www.rfc-editor.org/rfc/rfc4530#section-1).

### 2.1. Three Scenarios to Distinguish

| Scenario | DN | Stable Identity |
|---|---|---|
| Rename or move the same object | Changes | Typically preserved if the server supports the identity attribute and the operation keeps the same object |
| Delete entry | No current DN | That identity is no longer attached to an existing entry |
| Add a new entry reusing the old DN | May match the old DN | It is a new identity; the server assigns a new identifier |

Never assume that "same DN means same object." A DN identifies the current entry at that path in the tree; it can be reused after a prior entry is deleted.

### 2.2. Example Bug When Using DN as a Foreign Key

Suppose an application system stores:

~~~text
employee_directory_ref
----------------------
employee_id | ldap_dn
1001        | uid=lan,ou=people,dc=example,dc=org
~~~

After the directory moves the entry to OU `engineering`, the application record still holds the old DN. A sync job querying by DN fails to find the entry.

If a new entry is later created at the old DN, the sync job may mistakenly link employee 1001 to the new object. This is a more severe identity bug than a simple "not found" error.

A safer model stores the stable identifier as the reference key while updating the current DN as a locator attribute:

~~~text
employee_directory_ref
-----------------------------------------------
employee_id | directory_id | current_dn
1001        | UUID-...     | uid=lan,ou=engineering,...
~~~

`directory_id` is a durable reference key within the defined directory scope; `current_dn` is the address to use when calling LDAP.

## 3. entryUUID Under RFC 4530

RFC 4530 defines the `entryUUID` attribute to provide a directory-server-assigned UUID for an entry. Key properties:

- The server generates and assigns the UUID when the entry is added to the directory.
- The UUID is 128 bits (16 octets).
- The server must ensure the assigned UUID is unique across space and time, as required by RFC 4530.
- The value is represented in LDAP as an ASCII UUID string of the form `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`.
- The attribute is single-valued.
- The attribute has `NO-USER-MODIFICATION`.
- The attribute has `USAGE directoryOperation`, meaning it is an operational attribute.
- An entry's UUID is immutable per RFC 4530.
- Clients can use this value to distinguish objects sharing a DN over time or locate an object after a rename.

[RFC 4530, 2.4 entryUUID](https://www.rfc-editor.org/rfc/rfc4530#section-2.4).

Example:

~~~text
dn: uid=lan,ou=people,dc=example,dc=org
uid: lan
cn: Lan Nguyen
entryUUID: 597ae2f6-16a6-1027-98f4-d28b5365dc14
~~~

The value above is only a formatting example. Never generate `entryUUID` yourself or try to write it via `modifyAttributes`; the server manages operational attributes.

### 3.1. entryUUID Is Not an Ordinary User Attribute

Because `entryUUID` is an operational attribute, LDAP servers usually omit it when a client requests only user attributes or calls a lookup without explicitly specifying attributes.

The Spring LDAP FAQ explains that `DirContextAdapter` reads only visible attributes by default; operational attributes must be requested explicitly. You can use `LdapTemplate.lookup` or search overloads that accept a list of attributes to return. [Spring LDAP FAQ — Operational Attributes](https://docs.spring.io/spring-ldap/reference/faq.html).

Consequently, the following code may not see `entryUUID`:

~~~java
Attributes attributes = ldapTemplate.lookupContext(dn).getAttributes();
Attribute id = attributes.get("entryUUID"); // May be null
~~~

To read the identity, request the attribute explicitly:

~~~java
String[] requested = {"uid", "cn", "entryUUID"};
~~~

The server may still deny access or not support this attribute; handle missing results gracefully.

### 3.2. Is entryUUID Preserved on Rename/Move?

Per the RFC, the UUID is immutable during the entry's lifetime. When an entry is renamed or moved while remaining the same entry in the directory, the UUID continues to identify that object.

However, if an entry is deleted and recreated, the server must assign a new UUID to the new entry. If data is exported/imported to another directory, do not assume the target server preserves `entryUUID`; per the RFC, a server assigns UUIDs when entries are added to its own directory.

Therefore, when migrating between directory servers, you need a migration-managed mapping/correlation ID to link identities across environments.

## 4. objectGUID in Microsoft Active Directory

Active Directory provides the `objectGUID` attribute, a 128-bit GUID assigned to an object when it is created. Microsoft documents `objectGUID` as an attribute that does not change when an object is renamed or moved within the directory. This is an Active Directory-specific attribute, not an alias for RFC 4530 `entryUUID`. [Microsoft: Object Names and Identities](https://learn.microsoft.com/en-us/windows/win32/ad/object-names-and-identities).

Characteristics:

- Single-valued attribute.
- Has a 16-byte binary data type when read via LDAP/JNDI.
- Generated and managed by Active Directory; clients cannot modify it.
- Remains unchanged when the object is renamed or moved per AD semantics.
- Can be used to find the object after its DN changes.
- Must not be confused with `objectSid`, which is a security identifier with separate security semantics.

An AD entry may appear in administration tools as:

~~~text
dn: CN=Lan Nguyen,OU=People,DC=example,DC=com
objectGUID: <16 binary octets>
objectSid: <binary security identifier>
~~~

The 16 binary bytes of `objectGUID` cannot be directly displayed as plain text in an illustrative LDIF. LDAP tools may render it in hex or as a formatted GUID string.

### 4.1. How Does objectGUID Differ from entryUUID?

| Characteristic | `entryUUID` | `objectGUID` |
|---|---|---|
| Origin | RFC 4530 | Microsoft Active Directory |
| Scope | LDAP servers supporting the RFC/schema attribute | Active Directory |
| LDAP representation | ASCII UUID string per RFC | Binary 16 octets |
| Classification | Operational attribute, directoryOperation | AD-specific attribute, system-managed/read-only |
| Client-modifiable? | No | No |
| Preserved across rename/move? | Immutable for entry lifetime per RFC | Unchanged across rename/move per AD |
| Available on any LDAP server? | Only if server supports it | No |
| Usable as application reference key? | Yes, within the defined directory scope | Yes, within the AD/forest scope and application policy |

Do not write a generic adapter assuming every LDAP server has `entryUUID` or every server has `objectGUID`. Determine directory capabilities when configuring connections.

## 5. objectGUID Is Not objectSid

In Active Directory, three values are commonly confused:

- `objectGUID`: identifies the object instance in AD, preserved across renames/moves.
- `objectSid`: security identifier of a security principal, used in Windows security and group membership.
- DN: location/address of the object in the directory tree.

An object may retain its `objectGUID` while `objectSid` has different semantics during domain transfers or migrations. Do not substitute GUID for SID in access tokens, ACLs, or permission checks. Likewise, do not use a DN in place of a SID when business logic requires a Windows security identity.

Microsoft describes SIDs and GUIDs as distinct values: a GUID is assigned to every AD object, whereas a SID is associated with security principals such as users, groups, and computers. [Microsoft: Security Identifiers](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/understand-security-identifiers).

## 6. Deleting and Recreating at the Same DN Does Not Restore the Old Identity

Suppose initially:

~~~text
DN:
uid=lan,ou=people,dc=example,dc=org

entryUUID:
11111111-2222-3333-4444-555555555555
~~~

The entry is deleted. Later, a job recreates an entry with the same DN:

~~~text
DN:
uid=lan,ou=people,dc=example,dc=org

entryUUID:
aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee
~~~

The DN is identical, yet `entryUUID` differs because this is a brand-new entry. In Active Directory, the new object's `objectGUID` is also a new GUID.

This affects:

- Cache keys and cache invalidation.
- Foreign keys in application databases.
- Sync event consumers.
- Audit history.
- Authorization mappings.
- Group memberships and DN-valued references.
- Recovery jobs after incidents.

Never automatically "stitch together" the old object's history with the new object merely because the DN, UID, or email matches. If business rules want to treat the new object as the same person, run an explicit identity reconciliation process backed by an authoritative data source.

## 7. Reading entryUUID with Spring LDAP LdapTemplate

We use a DTO containing both the DN and the stable identifier:

~~~java
import javax.naming.ldap.LdapName;
import java.util.UUID;

public record DirectoryIdentity(
    LdapName dn,
    UUID entryUuid,
    String uid,
    String commonName
) {}
~~~

Because `entryUUID` is a UUID string per RFC 4530, it can be parsed with `UUID.fromString`.

~~~java
import java.util.UUID;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class DirectoryIdentityReader {

    private final LdapTemplate ldapTemplate;

    public DirectoryIdentityReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public DirectoryIdentity readByDn(LdapName dn) {
        String[] requested = {"uid", "cn", "entryUUID"};

        return ldapTemplate.lookup(
            dn,
            requested,
            (AttributesMapper<DirectoryIdentity>) attributes -> {
                String uid = required(attributes, "uid");
                String cn = required(attributes, "cn");
                String uuidText = required(attributes, "entryUUID");

                return new DirectoryIdentity(
                    dn,
                    UUID.fromString(uuidText),
                    uid,
                    cn
                );
            }
        );
    }

    private static String required(
            Attributes attributes,
            String name) throws NamingException {

        Attribute attribute = attributes.get(name);
        if (attribute == null || attribute.size() == 0) {
            throw new NamingException(
                "Required directory attribute is missing: " + name
            );
        }
        return attribute.get().toString();
    }
}
~~~

Points to note:

1. The `lookup(Name, String[], AttributesMapper)` overload explicitly requests which attributes to return.
2. `entryUUID` might not be supported by the server or readable by the bind identity.
3. `UUID.fromString` only parses format; it does not verify whether the UUID belongs to an existing entry.
4. The passed DN must follow the base DN convention of the configured `ContextSource`.
5. Never log passwords or sensitive attributes when reading identities.

`LdapTemplate` provides lookup/search overloads that accept a list of requested attributes and a mapper. [Spring LDAP LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html).

### 7.1. Finding an Entry by entryUUID After Its DN Changes

If the server supports equality matching on `entryUUID`, you can search within the naming context by UUID:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public List<DirectoryIdentity> findByEntryUuid(
        LdapTemplate ldapTemplate,
        UUID entryUuid) {

    LdapQuery ldapQuery = query()
        .base("")
        .searchScope(SearchScope.SUBTREE)
        .attributes("entryUUID", "uid", "cn")
        .where("entryUUID").is(entryUuid.toString());

    return ldapTemplate.search(
        ldapQuery,
        (AttributesMapper<DirectoryIdentity>) attrs -> {
            String uuid = attrs.get("entryUUID").get().toString();
            String uid = attrs.get("uid").get().toString();
            String cn = attrs.get("cn").get().toString();

            return new DirectoryIdentity(
                null,
                UUID.fromString(uuid),
                uid,
                cn
            );
        }
    );
}
~~~

The example assumes an empty base maps to the search root appropriate for the active `ContextSource` and the account has search permissions in that naming context. In production, prefer a narrower base when valid OUs are known; avoid directory-wide subtree searches just to locate one ID if the server can resolve it via an index or narrower base.

The result may be empty if the entry was deleted, the caller lacks permissions, or the server does not support the attribute. If more than one entry is returned, treat it as a uniqueness violation or implementation discrepancy; never pick the first element arbitrarily.

### 7.2. Operational Attributes Must Be Requested Explicitly

In the search, the projection `.attributes("entryUUID", "uid", "cn")` is essential. If only user attributes are requested, `entryUUID` may be omitted.

RFC 3673 defines `+` to request all operational attributes on servers supporting that feature, though `+` is unnecessary for this task. Naming `entryUUID` explicitly limits returned data and avoids depending on extra server features. [RFC 3673](https://www.rfc-editor.org/rfc/rfc3673).

## 8. Reading objectGUID as byte[] in Java

When reading `objectGUID` via JNDI, the value is typically a 16-byte `byte[]`. Do not use:

~~~java
UUID uuid = UUID.nameUUIDFromBytes(objectGuidBytes);
~~~

`nameUUIDFromBytes` generates a new name-based UUID; it does not decode the GUID stored in AD.

Nor should you call `new UUID(...)` directly on two longs read sequentially from the byte array without adjusting byte order.

### 8.1. Windows GUID Byte-Order Rules

A Microsoft GUID has the structure:

- `Data1`: 4 bytes, little-endian in packet representation.
- `Data2`: 2 bytes, little-endian.
- `Data3`: 2 bytes, little-endian.
- `Data4`: remaining 8 bytes in field byte order.

Because Java's `UUID` uses standard octet order to represent its two 64-bit halves, you must reverse the byte order of the first three fields before constructing `UUID`. [Microsoft GUID packet representation](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-dtyp/001eec5a-7f8b-4293-9e21-ca349392db40).

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.UUID;

public final class ActiveDirectoryGuid {

    private ActiveDirectoryGuid() {
    }

    public static UUID fromLdapBytes(byte[] value) {
        if (value == null || value.length != 16) {
            throw new IllegalArgumentException(
                "objectGUID must contain exactly 16 bytes"
            );
        }

        byte[] uuidBytes = new byte[16];

        // Data1: reverse 4 bytes.
        uuidBytes[0] = value[3];
        uuidBytes[1] = value[2];
        uuidBytes[2] = value[1];
        uuidBytes[3] = value[0];

        // Data2: reverse 2 bytes.
        uuidBytes[4] = value[5];
        uuidBytes[5] = value[4];

        // Data3: reverse 2 bytes.
        uuidBytes[6] = value[7];
        uuidBytes[7] = value[6];

        // Data4: preserve the remaining 8 bytes.
        System.arraycopy(value, 8, uuidBytes, 8, 8);

        ByteBuffer buffer = ByteBuffer
            .wrap(uuidBytes)
            .order(ByteOrder.BIG_ENDIAN);

        long mostSignificantBits = buffer.getLong();
        long leastSignificantBits = buffer.getLong();

        return new UUID(
            mostSignificantBits,
            leastSignificantBits
        );
    }
}
~~~

### 8.2. Reading objectGUID via LdapTemplate

This method belongs in a Spring service/reader bean injected with `LdapTemplate`; the logic focuses on attribute projection and binary value conversion.

~~~java
import java.util.UUID;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.core.LdapTemplate;

public UUID readObjectGuid(
        LdapTemplate ldapTemplate,
        LdapName dn) {

    return ldapTemplate.lookup(
        dn,
        new String[] {"objectGUID"},
        (Attributes attributes) -> {
            try {
                Attribute attribute = attributes.get("objectGUID");
                if (attribute == null || attribute.size() != 1) {
                    throw new NamingException(
                        "objectGUID is missing or not single-valued"
                    );
                }

                Object raw = attribute.get();
                if (!(raw instanceof byte[] bytes)) {
                    throw new NamingException(
                        "Expected objectGUID to be returned as byte[]"
                    );
                }

                return ActiveDirectoryGuid.fromLdapBytes(bytes);
            } catch (NamingException ex) {
                throw ex;
            }
        }
    );
}
~~~

This example targets Active Directory and assumes the JNDI provider returns binary attributes as `byte[]`, which is standard for `objectGUID`. Do not apply this converter to `entryUUID`, which RFC 4530 represents as an ASCII UUID string in LDAP.

### 8.3. Testing the Converter with a Known Vector

A GUID conversion should have a test with a known vector containing both the LDAP byte array and the standard GUID string. Never generate expected values using the converter under test itself.

Illustrative test example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;

class ActiveDirectoryGuidTest {

    @Test
    void convertsWindowsGuidFieldByteOrder() {
        byte[] ldapBytes = new byte[] {
            (byte) 0x40, (byte) 0xFC, (byte) 0x29, (byte) 0x6B,
            (byte) 0x47, (byte) 0xCA,
            (byte) 0x67, (byte) 0x10,
            (byte) 0xB3, (byte) 0x1D,
            (byte) 0x00, (byte) 0xDD, (byte) 0x01,
            (byte) 0x06, (byte) 0x62, (byte) 0xDA
        };

        UUID result = ActiveDirectoryGuid.fromLdapBytes(ldapBytes);

        assertThat(result.toString())
            .isEqualTo("6b29fc40-ca47-1067-b31d-00dd010662da");
    }
}
~~~

This vector illustrates the standard GUID `6B29FC40-CA47-1067-B31D-00DD010662DA`; the first three fields have a different byte order than the displayed string. In integration tests, retrieve an actual `objectGUID` from an AD test directory and cross-check it with an authoritative AD admin tool.

## 9. Application Models Should Keep Both Identity and Location

A DTO or domain model can separate the two fields:

~~~java
public record DirectoryPersonReference(
    String directoryKey,
    String stableId,
    String currentDn,
    String uid
) {}
~~~

Meaning:

- `directoryKey`: configuration identifier of the directory/forest the application connects to.
- `stableId`: `entryUUID` or `objectGUID` converted to standard representation.
- `currentDn`: current DN used for lookup/modify operations.
- `uid`: mutable business attribute, should not be assumed immutable.

Because a UUID is only unique within the scope guaranteed by its server, do not use a bare UUID as a system-wide key if the application connects to multiple independent directories. A composite key `(directoryKey, stableId)` is safer.

### 9.1. Do Not Arbitrarily Replace Spring Data LDAP's @Id with a UUID

In Spring Data LDAP ODM, `@Id` represents the entry's DN/`Name` so the repository can locate the object in the directory. Example:

~~~java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;
}
~~~

`LdapRepository.findById(...)` uses DN identity per the ODM contract. Do not change the `@Id` field to `UUID` expecting the repository to automatically look up entries by `entryUUID` or `objectGUID`.

When a stable identifier is needed:

- Keep `@Id Name dn` for the DN per the ODM contract.
- Read `entryUUID`/`objectGUID` via an explicit query or lookup.
- Store the stable ID in a domain model or application mapping table.
- If querying repositories by operational attributes, verify mapping/projection and server capabilities before relying on it.

Do not force a DN field and a stable ID into a single property solely for serialization convenience.

## 10. Maintaining the Current DN Mapping

A mapping table can be structured as follows:

~~~sql
CREATE TABLE directory_object_ref (
    directory_key VARCHAR(100) NOT NULL,
    stable_id VARCHAR(80) NOT NULL,
    current_dn VARCHAR(2048) NOT NULL,
    object_type VARCHAR(100),
    last_verified_at TIMESTAMP,
    PRIMARY KEY (directory_key, stable_id),
    UNIQUE (directory_key, current_dn)
);
~~~

This is an illustrative schema. Consider actual DN lengths, database collation, encoding, index sizes, and the fact that DN equality is not equivalent to default database string comparison.

When an entry move/rename is detected:

1. Find the entry by stable ID or receive a trusted event.
2. Read the current DN from the directory.
3. Verify the stable ID on the retrieved entry.
4. Update `current_dn` in the mapping.
5. Invalidate caches under both old and new DNs.
6. Write an audit event with a correlation ID.

Do not update the mapping based solely on an unverified rename notification or a client-supplied new DN.

### 10.1. Caches Should Be Keyed by Stable ID

Recommended cache model:

~~~text
(directoryKey, stableId) -> PersonSnapshot
(directoryKey, currentDn) -> stableId
~~~

The stable ID is the primary key for accessing the object snapshot. The DN index acts as a reverse lookup for LDAP operations.

On rename:

- Keep the `(directoryKey, stableId)` key unchanged.
- Update the DN inside the snapshot.
- Remove the old DN mapping.
- Insert the new DN mapping.
- Refresh TTL/invalidation to prevent requests from using the stale DN.

If caches are keyed solely by DN, a rename can create a new cache entry for the same object while leaving stale data under the old key.

## 11. Handling DN-Valued References Like member and manager

Many LDAP schemas store references to entries as DNs:

- `manager`
- `member`
- `uniqueMember`
- Custom attributes with DN syntax

When an entry is renamed or moved, references pointing to it may need updating. Automatic reference updates depend on the directory server, schema, linked attributes, and server implementation. Active Directory supports linked attribute semantics for certain relationships; do not assume every LDAP server automatically maintains all DN-valued attributes.

An application workflow should:

1. Identify which attributes store DN references.
2. Verify schema syntax and server behavior.
3. Test rename/move on a test directory.
4. Re-read referencing entries after the operation.
5. If the server does not auto-update them, run a controlled reference-sync workflow.
6. Never replace a DN reference with a UUID when the schema attribute requires DN syntax.

A stable ID helps locate the right object; it does not automatically update DN-valued LDAP attributes.

## 12. Distinguishing Rename, Move, Delete, and Migration

| Event | Current DN | `entryUUID` | AD `objectGUID` |
|---|---|---|---|
| Rename same entry | Changes | Preserved for entry lifetime | Preserved |
| Move within same directory/forest via server-supported operation | Changes | Preserved for entry lifetime | Preserved per AD object identity |
| Delete entry | No active entry | No longer belongs to an existing entry | Object deleted; tombstone may retain metadata per AD lifecycle |
| Add new entry reusing DN | May match old DN | New UUID | New GUID |
| Export/import to another server | May keep DN or be remapped | Not guaranteed preserved; target server assigns UUID on Add | Depends on migration/AD tooling; do not assume preserved |
| Restore from backup | Depends on server mechanism | Depends on backup/restore semantics | Depends on AD restore semantics |

This table outlines design principles and does not replace vendor documentation for backups, tombstones, recycle bins, or cross-domain migrations. In particular, never treat delete-and-restore as equivalent to a rename.

## 13. Finding Objects by objectGUID in Active Directory

In AD, you can search by `objectGUID`, but the LDAP assertion must use the exact binary form of the attribute. The displayed GUID string is not always the binary assertion value expected by the server.

Keep two points separate:

- `objectGUID` is returned as 16 binary bytes.
- Equality filters on binary attributes must encode each octet per LDAP filter syntax. With the known vector in Section 8.3, the LDAP byte array begins with `40 FC 29 6B`; the corresponding filter assertion must encode each octet rather than using the displayed GUID string:

~~~text
(objectGUID=\40\fc\29\6b\47\ca\67\10\b3\1d\00\dd\01\06\62\da)
~~~

This example only illustrates RFC 4515 syntax for the known vector's byte array; construct the assertion from the actual 16 bytes of the target object.

When using specialized LDAP/AD libraries, prefer APIs that support GUID assertions and explicit byte-order conversion. With plain Spring LDAP/JNDI, write a binary filter encoder following RFC 4515 and test against an AD test forest; do not use `UUID.toString()` as a byte representation.

Microsoft also documents that the AD LDAP provider supports binding by GUID in certain APIs (`<GUID=...>`), though that is a provider-specific binding syntax rather than a standard LDAP DN applicable across all servers. [Microsoft: Using objectGUID to Bind to an Object](https://learn.microsoft.com/en-us/windows/win32/ad/using-objectguid-to-bind-to-an-object).

## 14. Cross-Directory Migration: Need a Correlation Strategy

When migrating data from OpenLDAP to Active Directory or between two independent LDAP servers, source-side stable identifiers may not be preserved.

A migration strategy should:

1. Export source stable IDs and authorized business attributes used for matching.
2. Create entries in the target directory.
3. Read the new stable IDs assigned by the target directory.
4. Store the mapping `(sourceDirectory, sourceStableId) -> (targetDirectory, targetStableId)`.
5. Check for duplicate/ambiguous matches before switching references.
6. Cut over traffic only after full data reconciliation.
7. Keep an audit mapping for migration rollback or investigation.

Do not use DN as the sole correlation key if DNs may be normalized, moved across OUs, or given new naming conventions during migration.

If an employee ID is issued by HR or a system of record, you can use it as the business identity, provided you verify its uniqueness, lifecycle, and policies. `entryUUID`/`objectGUID` identifies the directory object; employee ID identifies the business entity. Both types of identity can coexist.

## 15. Security and Permissions for Reading Stable Identifiers

A stable identifier is not a password, token, or proof of authorization. Knowing an `entryUUID` or `objectGUID` does not grant permission to read or modify an entry.

Even though a UUID does not contain descriptive fields like name or email, RFC 4530 includes security considerations. A stable UUID can correlate records about the same object across systems, so it remains identifying data requiring access control.

Best practices:

- Use a service account with read permission limited to the necessary operational attributes.
- Do not grant admin privileges solely to read UUIDs.
- Do not expose stable IDs in public URLs unnecessarily.
- Do not use UUIDs as bearer tokens.
- Do not log raw DNs/UUIDs when an internal correlation ID suffices.
- Restrict read access to the DN ↔ stable ID mapping table.
- Encrypt backups and recovery journals if they contain sensitive identifiers.
- Never allow clients to supply `directoryKey` or stable ID to bypass authorization.
- In AD, never confuse `objectGUID` with `objectSid` in access token or ACL checks.

## 16. Handling Unreadable Stable Identifiers

There are several reasons an application might fail to retrieve a stable ID:

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `entryUUID` missing from Attributes | Operational attribute not requested | Add `entryUUID` to projection |
| `entryUUID` still null | Server does not support RFC 4530 or ACL hides it | Check schema/capabilities and bind permissions |
| `objectGUID` missing | Connected server is not AD or attribute not returned | Check directory type and projection |
| `objectGUID` is not `byte[]` | Provider/mapping returns another type | Check JNDI provider and inspect raw value safely |
| UUID parse error | String value malformed or has unexpected whitespace/representation | Validate data; avoid arbitrary string slicing |
| Search by UUID returns multiple entries | Directory scope/replication/schema differs from assumptions | Verify uniqueness, base, server, and filter |
| Lookup by old DN fails | Entry was renamed/moved or deleted | Search by stable ID if available |
| New DN points to a different object | DN was reused | Read stable ID and compare against mapping |

If a stable ID cannot be read, never generate a fallback UUID and store it in a field named `entryUUID` or `objectGUID`. You may maintain a separate application ID in your database, while clearly distinguishing its issuer and uniqueness scope.

## 17. Testing Rename/Move and Identity Lifecycle

A solid test must prove both sides: the DN changes while the stable identifier remains intact.

### 17.1. Testing Rename of the Same Entry

Integration test pseudo-code:

~~~java
@Test
void stableIdentifierSurvivesRename() {
    DirectoryPerson before = directory.readByDn(
        "uid=lan,ou=people,dc=example,dc=org"
    );

    directory.rename(
        before.dn(),
        "uid=lan,ou=engineering,dc=example,dc=org"
    );

    DirectoryPerson after = directory.readByDn(
        "uid=lan,ou=engineering,dc=example,dc=org"
    );

    assertThat(after.dn()).isNotEqualTo(before.dn());
    assertThat(after.stableId()).isEqualTo(before.stableId());
}
~~~

`DirectoryPerson` and `directory` are test abstractions. Run against a server supporting the identity attribute under test.

### 17.2. Testing Delete Followed by Re-Add at the Same DN

~~~java
@Test
void recreatedEntryHasANewStableIdentifier() {
    DirectoryPerson original = directory.readByDn(personDn);

    directory.delete(personDn);
    directory.addPerson(personDn, "lan", "Lan Nguyen");

    DirectoryPerson recreated = directory.readByDn(personDn);

    assertThat(recreated.dn()).isEqualTo(original.dn());
    assertThat(recreated.stableId()).isNotEqualTo(original.stableId());
}
~~~

This test covers the dangerous case: same DN, new object instance. In directories with tombstones or recycle bins, distinguish restoring an old object from adding a new object; fixtures must ensure a true delete followed by re-creation.

### 17.3. Testing Explicit Operational Attribute Request

Create two lookup tests:

- Lookup requesting only `uid`, `cn`; verify the code does not rely on the server returning `entryUUID` automatically.
- Lookup requesting `uid`, `cn`, `entryUUID`; verify the mapper reads it when the server supports it and ACLs allow it.

This test is important because operational attributes are not returned by default on every API path.

### 17.4. Testing objectGUID Conversion

Beyond known-vector unit tests, integration tests against an AD test forest should:

1. Read the raw `objectGUID` byte array.
2. Convert it using the converter.
3. Cross-check against the GUID shown in AD administration tools.
4. Rename/move the entry.
5. Re-read and verify the standard GUID remains unchanged.

Do not rely on a self-authored mock byte array fixture as proof of AD compatibility without an independent known vector.


## 18. Designing Sync Events When DNs Change

A rename/move event payload might look like:

~~~json
{
  "directoryKey": "corp-ad",
  "stableId": "2c7a6b20-4f42-4f93-8a23-4e5c4a8f8f4b",
  "oldDn": "CN=Lan Nguyen,OU=People,DC=example,DC=com",
  "newDn": "CN=Lan Nguyen,OU=Engineering,DC=example,DC=com",
  "eventType": "ENTRY_RENAMED"
}
~~~

This is an illustrative event contract, not a standard LDAP event emitted automatically by every server. LDAP does not natively provide a rename-sync event bus for applications. Events may originate from audit logs, directory change tracking, sync agents, or application workflows.

Consumers should:

1. Use `directoryKey + stableId` to identify the target.
2. Look up the entry by stable ID or verify the new DN.
3. Compare the current DN against `newDn`.
4. Update the mapping if it is the same object.
5. If the current DN differs from both `oldDn` and `newDn`, check for stale/out-of-order events or subsequent renames.
6. Ensure idempotency by event ID/sequence.
7. Never overwrite mappings based on unverified events.

Do not trust `oldDn`/`newDn` from external messages if the message is unauthenticated and unverified against the directory.

### 18.1. Handling Delayed or Duplicate Events

Suppose an entry is moved twice:

~~~text
People -> Engineering -> Contractors
~~~

The first event may arrive after the second event. If a consumer blindly writes `newDn` from the event without re-reading the directory, the mapping can revert to an old DN.

How to handle:

- Use event sequence/version numbers if provided by the source.
- Store processed event IDs for deduplication.
- When events arrive late or order is unclear, read the current DN by stable ID.
- Only update mappings from verified state.
- Record audit logs for skipped or reconciled events.

Without a stable ID, reconciling events solely from old DN / new DN is brittle and requires an additional business identity source.

## 19. Troubleshooting Identity Mapping

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Lookup by old DN fails | Entry was renamed/moved | Search by stable ID and read current DN |
| Old DN still resolves, but identity differs | DN was reused | Read stable ID before attaching mapping |
| Unable to read `entryUUID` | Operational attribute not requested, ACL, or unsupported by server | Explicit projection; verify schema/capabilities and permissions |
| Source UUID not found after migration | Target directory assigned a new identity | Use source-to-target mapping |
| `objectGUID` displays differently than expected | Incorrect byte-order conversion | Use converter following GUID field layout and known vector |
| UUID cache is stale | Delayed rename event or missing invalidation | Reconcile by stable ID and update reverse index |
| One stable ID finds multiple entries | Wrong directory scope, replica/topology, or mapping bug | Verify uniqueness and endpoint; do not pick arbitrarily |
| Entry has new DN, but group `member` still holds old DN | Server does not auto-update DN-valued refs or sync incomplete | Check schema/server behavior and sync relationships |
| Unable to read `objectGUID` | Not connected to AD or missing permission/projection | Check endpoint, projection, and ACLs |
| Delete/recreate mistaken for same object | Application compares only DN/uid/email | Compare stable IDs and run identity reconciliation |

### 19.1. Inspecting with ldapsearch

On servers supporting `entryUUID`, explicitly request the operational attribute:

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D 'uid=svc-reader,ou=service-accounts,dc=example,dc=org' \
  -W \
  -b 'dc=example,dc=org' \
  -s sub \
  '(uid=lan)' \
  uid cn entryUUID
~~~

With Active Directory, request `objectGUID` alongside required attributes:

~~~bash
ldapsearch -x \
  -H ldaps://dc01.example.com:636 \
  -D 'CN=svc-reader,OU=Service Accounts,DC=example,DC=com' \
  -W \
  -b 'DC=example,DC=com' \
  -s sub \
  '(sAMAccountName=lan)' \
  distinguishedName objectGUID objectSid
~~~

Tool output may display binary attributes in base64 or hex depending on version and flags. Do not compare tool text output directly against `UUID.toString()` without checking encoding and byte order.

Never place passwords directly on the command line with `-w`; use the `-W` prompt or your environment's secret mechanism. Only run queries against authorized directories and accounts.

## 20. Hands-On Exercises

### Exercise 1 — Distinguishing DN and Stable ID

An entry moves from `ou=people` to `ou=engineering`. Its DN changes. Explain why a cache key based solely on DN can produce stale entries and design a new key.

### Exercise 2 — Delete/Recreate

A DN is deleted and then reused for a new object. What happens to `entryUUID` and `objectGUID`? Why can't the old object's history be attached to the new object solely because the DN matches?

### Exercise 3 — Operational Attributes

Write an `LdapTemplate.lookup` call fetching `uid`, `cn`, and `entryUUID`. Explain why a lookup without requesting attributes explicitly might omit `entryUUID`.

### Exercise 4 — AD Binary GUID

An `objectGUID` is returned as 16 bytes. Why shouldn't you use `UUID.nameUUIDFromBytes()`? Describe the byte order of `Data1`, `Data2`, `Data3`, and `Data4`.

### Exercise 5 — Repository ID

An ODM entity has `@Id Name dn`. Why shouldn't you replace this field with a `UUID` if the repository needs to locate entries by DN? Design adding a stable ID without breaking the repository contract.

### Exercise 6 — Directory Migration

Moving entries from directory A to B. Why shouldn't you assume source `entryUUID` values will be preserved? Propose a source ID and target ID mapping.

### Exercise 7 — AD objectGUID and objectSid

A user is migrated across domains. Distinguish the purposes of `objectGUID` and `objectSid`; why must you never substitute GUID for SID in ACLs or tokens?

### Exercise 8 — DN-Valued References

An entry is renamed, while a group's `member` attribute holds the entry's DN. Which server differences must be checked? Write an integration test verifying references after a rename.

### Exercise 9 — Cache Invalidation

Design a bidirectional cache mapping `stable ID ↔ current DN`. Describe how to handle delayed or duplicate rename events.

### Exercise 10 — Identity Reconciliation

A mapping record only has an old DN and no stable ID. That DN now points to a different object. Propose a safe recovery workflow and what information from the system of record is needed to reconcile.

## 21. Production Checklist

| Question | Criterion |
|---|---|
| Is DN being used as an immutable key? | Distinguish DN location from stable identity |
| Does the directory support `entryUUID`? | Verify RFC 4530/schema and read permissions |
| Is AD being used? | Use `objectGUID` with proper byte representation |
| Are operational attributes requested? | Projection explicitly lists required attributes |
| Is the stable ID directory-scoped? | Mapping key includes directory/forest key |
| Are delete/recreate scenarios distinguished? | Identical DN does not mean identical object |
| Is there a migration mapping? | Source ID and target ID linked with audit trail |
| Does the ODM repository keep `@Id Name`? | Do not confuse repository DN ID with stable ID |
| Does caching handle renames? | Update old/new DN by stable ID |
| Are DN-valued attributes tested? | Verify whether server auto-updates or application must sync |
| Does `objectGUID` convert byte order properly? | Known-vector unit tests and AD integration tests |
| Are UUIDs used as credentials? | Never |
| Do logs/APIs expose identities? | Mask/limit per policy |
| Are ACLs for operational attributes minimal? | Service account has only required permissions |
| Are rename/move/delete/recreate tested? | Verify both DN and stable ID |
| Is reconciliation in place for failed/out-of-order events? | Idempotent consumers verifying state from directory |

## 22. Conclusion and References

A DN is an entry's address in the LDAP tree and can change on rename or move. An old DN can also be reused after an entry is deleted, so DN strings should not be used as immutable identities in databases or long-lived caches.

`entryUUID` under RFC 4530 and `objectGUID` in Active Directory provide stable object identifiers over the lifetime of their respective directories. `entryUUID` is a text-UUID operational attribute that must be requested explicitly. `objectGUID` is a 16-byte binary value requiring conversion according to Windows GUID byte order. Neither replaces the other, neither is a bearer credential, and neither solves authorization on its own.

In Spring Data LDAP applications, keep the DN for `@Id`/ODM operations and store the stable ID separately in domain mappings. On rename/move, verify the object by stable ID and update the current DN, caches, and related references. On delete/recreate or migration, perform identity reconciliation instead of guessing from DNs.

Official documentation:

- [RFC 4530 — LDAP entryUUID Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530)
- [RFC 3673 — LDAPv3: All Operational Attributes](https://www.rfc-editor.org/rfc/rfc3673)
- [Microsoft — Object Names and Identities](https://learn.microsoft.com/en-us/windows/win32/ad/object-names-and-identities)
- [Microsoft — Using objectGUID to Bind to an Object](https://learn.microsoft.com/en-us/windows/win32/ad/using-objectguid-to-bind-to-an-object)
- [Microsoft — Security Identifiers](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/understand-security-identifiers)
- [Microsoft — GUID structure](https://learn.microsoft.com/en-us/windows/win32/api/guiddef/ns-guiddef-guid)
- [Microsoft — GUID Packet Representation](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-dtyp/001eec5a-7f8b-4293-9e21-ca349392db40)
- [Spring LDAP FAQ — Operational Attributes](https://docs.spring.io/spring-ldap/reference/faq.html)
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Microsoft — MS-ADA3 objectGUID attribute](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-ada3/937eb5c6-f6b3-4652-a276-5d6bb8979658)
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/)
