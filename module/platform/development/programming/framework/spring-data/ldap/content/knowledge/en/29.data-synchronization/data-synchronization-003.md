# Importing or Exporting LDIF Data Within an Authorized Scope

In a **Spring Data LDAP** project, identity and group data are typically queried via `LdapRepository` or `LdapTemplate`. However, when you need to initialize a test directory, migrate a set of entries, reconcile data, or hand off a copy for testing, the **LDAP Data Interchange Format (LDIF)** is often more convenient than invoking manual CRUD methods one by one.

The most critical issue is not simply whether a file can be exported or entries imported, but **affecting only the strictly authorized scope**: the right directory, the right naming context/base DN, the right OU branch, the right objects, the right attributes, and the right operation types. An LDIF file can contain personal data or instructions to delete, rename, or replace attributes; mishandling it can leak sensitive information or modify accounts en masse.

This lesson in the **Data Synchronization** chapter helps you read LDIF structure, establish an export/import contract, use appropriate LDAP tools, distinguish snapshots from change records, apply pre-write safety checks, connect these concepts with Spring Data LDAP, and verify results against a test directory.

## 1. What Is LDIF? Two File Formats to Distinguish

**LDIF** is a text format for representing LDAP data (RFC 2849). The two commonly encountered forms are:

1. **Content LDIF**: describes entries using `dn` and `attribute: value` pairs; suited for export output, seeding data, or importing **new entries**.
2. **Change LDIF**: describes modification operations with `changetype: add`, `modify`, `delete`, or `modrdn`/`moddn`; suited for controlled change-application pipelines.

Here is an illustrative **content LDIF**:

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1001
cn: An Nguyen
sn: Nguyen
givenName: An
mail: an.nguyen@example.org

dn: uid=u1002,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1002
cn: Binh Tran
sn: Tran
givenName: Binh
mail: binh.tran@example.org
```

Each record begins with **`dn:`**; a blank line separates two entries. A **multi-valued** attribute is represented by repeating lines with the same attribute name, such as multiple `objectClass:` or `member:` lines. LDIF does not use JSON/CSV syntax: hierarchical structure lives in the DN, not in line order within the file.

**Change LDIF** differs in meaning:

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
changetype: modify
replace: mail
mail: an.new@example.org
-
```

This record requests **replacing** the `mail` attribute on an existing entry. It is not a full entry snapshot. Operations from a change LDIF must only be applied with proper write permissions and after verifying the target.

| Characteristic | Content LDIF | Change LDIF |
|---|---|---|
| Primary meaning | Describes the attribute state of entries | Describes actions to execute |
| Typical fields | `dn`, `objectClass`, attributes | `dn`, `changetype`, `add`/`replace`/`delete` directives |
| Use cases | Snapshots, seeding entries, data exports | Updating attributes, deleting entries, rename/move |
| Risk when re-running | Creates duplicate entries or fails with entry-already-exists errors | Unintentionally overwrites values, deletes entries, or changes DNs |
| Guarantees automatic bidirectional sync? | No | No |

**LDIF is an interchange format**, not a conflict-resolution tool or replication mechanism. Data ownership, update ordering, and drift handling must still be defined at the business layer.

## 2. LDIF Syntax Rules to Know

Several details can make a file look valid while failing to import or corrupting data:

- **DNs must be exact:** `uid=u1001,ou=people,dc=example,dc=org` differs from `uid=u1001,ou=contractors,dc=example,dc=org`. A DN changes when the RDN changes or an entry moves between OUs.
- **Blank lines separate records:** a missing blank line can cause two entries to be parsed as a single record.
- **Multi-valued attributes:** repeat the attribute line to represent multiple values; do not concatenate them with commas.
- **Binary or unsafe-to-print values:** LDIF supports `attribute:: <base64>` syntax; standard export tools encode values when needed, such as binary data, special leading characters, or UTF-8 data requiring encoding.
- **Long lines may be folded:** a continuation line starting with a single space belongs to the preceding line under LDIF rules; do not arbitrarily unwrap or edit lines manually in a text editor.
- **UTF-8 reading/writing:** use a proper LDIF parser and serializer; never write raw LDAP values of unknown encoding directly.
- **`attribute:< <URL>` syntax:** can reference values from a URL; never automatically allow a parser to fetch content from untrusted URLs. Depending on the tool, block or strictly control this value source type.
- **Attributes and `objectClass`:** imported entries must satisfy mandatory (`MUST`) attributes, allowed (`MAY`) attributes, data types, and matching rules of the target server's schema.

Example of a base64-encoded value in LDIF:

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
cn:: QW4gTmd1eWVu
```

In this example, `cn::` indicates a base64-encoded value; using `::` **does not mean the original value is cryptographically encrypted**. Base64 is merely a data encoding—anyone who can read the file can decode it.

## 3. What Dimensions Make Up the "Authorized Scope"?

A request to "export LDAP accounts" is **not specific enough** to execute safely. Scope must be specified across multiple axes:

| Scope Axis | Example Constraint | Why It Is Needed |
|---|---|---|
| **Directory endpoint** | Test LDAP `ldap-stage.example.org` only | Avoid accidentally reading/writing production or another DC |
| **Naming context / suffix** | `dc=example,dc=org` only | Prevent accessing other partitions |
| **Base DN** | `ou=people,dc=example,dc=org` | Restrict to the approved object branch |
| **Search scope** | `base`, `one`, or `sub` | Limit search depth |
| **LDAP filter** | Only `inetOrgPerson` with approved UIDs | Avoid exporting an entire OU when only one person is needed |
| **Attributes** | `dn,objectClass,uid,cn,sn,givenName,mail` | Prevent exporting passwords, secrets, or unnecessary fields |
| **Operation type** | Read/export; or allow adding new entries only | Prevent unauthorized `modify`/`delete` |
| **Record count** | Maximum 20 approved entries | Limit blast radius if the filter is wrong |
| **Time window and actor** | Maintenance window, dedicated service account | Control lifecycle and auditability |
| **File destination** | Encrypted internal storage, explicit retention period | Protect data once it leaves LDAP |

**Base DN and filters are not the sole security layer.** The bind account must be granted **least-privilege ACLs** covering both entry scope and attributes. The application must also verify that the user requesting the operation has corresponding business authorization. Even if an LDAP account can read the entire domain, a workflow exporting a small group must still constrain its query.

A sample contract might state:

```text
Source:         ldap-stage.example.org:636 (LDAPS)
Naming context: dc=example,dc=org
Base DN:        ou=people,dc=example,dc=org
Scope:          sub
Filter:         (&(objectClass=inetOrgPerson)(uid=u1001))
Attributes:     dn, objectClass, uid, cn, sn, givenName, mail
Permissions:    read-only export; exclude passwords/secrets
Record count:   expected exactly 1; if 0 or >1, stop and investigate
Target:         test environment with compatible schema
File storage:   restricted-access location; delete upon expiration
```

Before starting, reconcile the DN list/record count against the approved request. For write operations, ensure proper snapshots/recovery capability, a rollback plan, and approval from the directory owner.

## 4. Choosing Search Base and Scope to Avoid Over-Exporting

Suppose the directory contains:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=u1001
│   └── uid=u1002
├── ou=groups
│   └── cn=developers
└── ou=service-accounts
    └── cn=svc-app
```

LDAP **scopes**:

| Scope | Effect | If Base Is `ou=people,dc=example,dc=org` |
|---|---|---|
| `base` | Only the base entry itself | Only the `people` OU entry |
| `one` | Direct child entries only | `uid=u1001`, `uid=u1002` |
| `sub` | Base and the entire subtree | The `people` OU and all entries beneath it, including nested OUs |

Even with a tight filter, choosing a broad base DN like `dc=example,dc=org` can cause the query to traverse groups or service accounts. Conversely, a base of `ou=people` does not see `ou=groups` (a sibling branch). When entries live in another naming context, separate endpoints/referrals may be needed; **do not assume a subtree search automatically crosses every partition**.

If you already know the exact DN and are authorized to read a single entry, use a **base-object search** or `LdapTemplate.lookup` rather than searching the whole tree. If you only have a UID or email without the current DN, use a safe search filter within the agreed OU/NC.

## 5. Exporting LDIF with Narrowly Scoped LDAP Tools

The `ldapsearch` commands below illustrate **OpenLDAP CLI tool syntax** in a POSIX-style shell and are not executed in this lesson. Hostnames, bind DNs, data, and filenames are examples; verify CLI support and TLS configuration on your actual host.

### 5.1. Exporting Exactly One Entry by DN

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap-stage.example.org:636 \
  -D 'cn=svc-export,ou=service-accounts,dc=example,dc=org' -W \
  -b 'uid=u1001,ou=people,dc=example,dc=org' \
  -s base '(objectClass=*)' \
  dn objectClass uid cn sn givenName mail \
  > person-u1001.ldif
```

Parameter meanings:

- `-H`: LDAP endpoint; use LDAPS and verify certificates against a trust store/CA.
- `-D`: bind identity of the account authorized to export; `-W` prompts interactively for the password instead of placing it on the command line.
- `-b`: search base DN; in this example, the DN of **a single entry**.
- `-s base`: do not search the entire OU; read only the entry at the specified DN.
- `'(objectClass=*)'`: presence filter commonly used to read an entry regardless of specific object class.
- Trailing attribute list requests only approved attributes; do not use `*` for all attributes if the contract approves only a small subset.
- `-LLL`: suppresses comments/metadata lines in `ldapsearch` LDIF output.

**Never export `userPassword`, `unicodePwd`, `objectGUID`, ACLs, tokens, or sensitive attributes by default.** Some operational/binary attributes require specific syntax and permissions; values may be unreadable even when the entry exists.

### 5.2. Exporting an Approved Set of Entries in an OU

Example where policy permits reading all `inetOrgPerson` entries in the test `people` OU, excluding groups:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap-stage.example.org:636 \
  -D 'cn=svc-export,ou=service-accounts,dc=example,dc=org' -W \
  -b 'ou=people,dc=example,dc=org' \
  -s sub '(objectClass=inetOrgPerson)' \
  dn objectClass uid cn sn givenName mail \
  > approved-people.ldif
```

This is a **broader query** than example 5.1; run it only when the entire list/type of accounts in that OU is authorized. To narrow further, add equality conditions or an approved UID list using a proper filter builder. **Never build raw LDAP filters by concatenating untrusted input.**

If data volume is large and the server supports the **Simple Paged Results Control**, some versions of `ldapsearch` support:

```bash
# Example OpenLDAP CLI syntax; verify server support for the control.
ldapsearch -LLL -x \
  -H ldaps://ldap-stage.example.org:636 \
  -D 'cn=svc-export,ou=service-accounts,dc=example,dc=org' -W \
  -E pr=200/noprompt \
  -b 'ou=people,dc=example,dc=org' -s sub \
  '(objectClass=inetOrgPerson)' \
  dn objectClass uid cn sn givenName mail \
  > approved-people-paged.ldif
```

Paging helps fetch multiple pages of results when supported by the directory, but **does not bypass ACLs**, does not make filters safer, and does not guarantee a consistent snapshot if data mutates during export. Never treat a zero exit status alone as proof that all data was exported if there were size limits, time limits, referral errors, or warnings on stderr. Inspect exit codes, logs, record counts, and server limits.

### 5.3. Exporting Groups: Controlling Multi-Valued Attributes

A group entry may look like:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=u1001,ou=people,dc=example,dc=org
member: uid=u1002,ou=people,dc=example,dc=org
```

`member` is a multi-valued attribute holding **member DNs**, not OU-independent UIDs. When migrating data to a different suffix, member DNs may need remapping; copying a group verbatim without checking referenced DNs can produce broken memberships or be rejected by the server. The `groupOfNames` schema requires certain attributes; empty groups may require a different model depending on the directory.

## 6. Inspecting the Exported File Before Handoff or Import

Never assume `ldapsearch > file.ldif` automatically means the file is safe to use. At minimum, perform these checks:

1. **Scope check:** every `dn:` lies within the approved base/NC; no `ou=service-accounts` or out-of-list entries exist.
2. **Record count and identity reconciliation:** DN count, UID set, duplicate checks, or missing mandatory attributes.
3. **Attribute audit:** only the allowlisted attributes appear; no passwords, keys, tokens, secrets, or unnecessary operational attributes.
4. **Encoding check:** no broken base64, UTF-8 characters, folded continuation lines, or multi-valued attributes.
5. **Completeness check:** inspect for LDAP errors, paging issues, referrals, size/time limits, and truncated exports.
6. **Target schema comparison:** `objectClass`, MUST/MAY attributes, attribute syntax, and constraint differences between source and target directories.
7. **File custody:** store in an encrypted or access-restricted location, limit recipients, record checksums, retention period, and disposal method after use.

A checksum (such as SHA-256) proves two copies of a file match during handoff; it **does not** certify that the data inside is authorized for export, non-sensitive, or business-accurate. Never place files containing personal data into source control or public CI artifacts.

When verifying dataset size, count entries with an LDIF parser that understands continuation lines rather than running an unverified `grep '^dn:'`: LDIF can encode DNs in base64 and has edge cases requiring proper parsing.

## 7. Importing Content LDIF: Controlled Additions

Importing a content LDIF is typically used to initialize **non-existent entries** in a test or authorized target directory. Before importing:

- **Verified target:** double-check exact hostname, certificate, suffix/NC, and target OU. Never take a production export and arbitrarily import it into another production environment.
- **Parent entries exist:** for instance, `ou=people,dc=example,dc=org` must exist before adding `uid=u1001` beneath it; parent entries usually must be loaded before child entries.
- **Compatible schema:** preserve appropriate `objectClass` values and complete MUST attributes, while stripping or converting attributes managed exclusively by the source server.
- **Non-colliding DNs:** if the target already holds an entry at the same DN, a standard add operation will fail with an entry-already-exists error.
- **Just-enough ACLs:** the import account needs add permission within the approved branch, not full directory admin rights if narrower permissions suffice.

Example **in a test LDAP environment** where `approved-new-people.ldif` contains only **new** entries:

```bash
ldapadd -x \
  -H ldaps://ldap-stage.example.org:636 \
  -D 'cn=svc-import,ou=service-accounts,dc=example,dc=org' -W \
  -f approved-new-people.ldif
```

`ldapadd` in OpenLDAP CLI syntax performs **add operations**; do not treat it as an automatic merge with existing entries. An export file often must be **filtered and transformed** to fit the target directory before adding, especially when operational attributes or schema differences exist.

**Pre-write checkpoint:** in staging, list the DNs scheduled for creation, verify record counts and permissions, and confirm no DN falls outside the authorized OU. Once complete, look up the entries using the application's read account to verify that the entries and attributes genuinely exist.

## 8. Importing Change LDIF: add, modify, delete, modrdn

When updating existing entries, **do not treat a content LDIF as an automatic update patch**. Build a change LDIF specifying the exact operation type and scope:

| `changetype` | Purpose | Risks to Manage |
|---|---|---|
| `add` | Create a new entry with initial attributes | Duplicate DN, invalid schema, or missing parent |
| `modify` | Add/replace/delete attribute values | Overwriting data owned by another system |
| `delete` | Delete an entry | Loss of data, references, and associated permissions |
| `modrdn` / `moddn` | Rename RDN or move entry depending on support | DN changes; groups/references must be checked |

### 8.1. Replacing an Attribute with `modify`

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
changetype: modify
replace: mail
mail: an.new@example.org
-
```

Only `mail` is requested to change; attributes omitted from the record are not deleted. A `modify` record can contain multiple `add`, `replace`, and `delete` sub-operations separated by `-` lines; do not confuse `delete: mail` (deleting an attribute/value) with `changetype: delete` (deleting **the entry**).

### 8.2. Creating an Entry with `changetype: add`

```ldif
dn: uid=u1003,ou=people,dc=example,dc=org
changetype: add
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1003
cn: Chi Le
sn: Le
```

For change records like the above, OpenLDAP tools commonly use `ldapmodify`:

```bash
ldapmodify -x \
  -H ldaps://ldap-stage.example.org:636 \
  -D 'cn=svc-import,ou=service-accounts,dc=example,dc=org' -W \
  -f approved-changes.ldif
```

Run this command only once **the file has been validated**. Some versions of `ldapmodify` support `-n` to preview operations **without performing writes**; this helps verify structure, but **does not guarantee** that ACLs, schema, and all server rules will accept the actual write. The best verification remains applying it to a matching test directory.

### 8.3. Deleting Entries and Renaming DNs

LDIF can represent deleting an entry:

```ldif
dn: uid=u1003,ou=people,dc=example,dc=org
changetype: delete
```

Or renaming an RDN:

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
changetype: modrdn
newrdn: uid=u1001-renamed
deleteoldrdn: 1
```

**These two examples are solely for understanding syntax, not operations to run by default.** Never generate bulk `delete` commands based solely on an export missing an entry: entries can be absent due to filters, ACLs, timeouts, paging, or the wrong base. Changing a DN alters DN-based references; how automatically groups/software update depends on the directory and application.

## 9. Migrating Data Between Two Suffixes or Two LDAP Server Types

Suppose the source uses DN `uid=u1001,ou=people,dc=old,dc=example`, while the target must use `uid=u1001,ou=people,dc=new,dc=example`. Replacing `old` with `new` across the entire file via naive string replacement **is unsafe**:

- DNs have escaping syntax; blind string replacement can corrupt non-DN text attribute values.
- Group attributes like `member` or `uniqueMember` can hold **referenced DNs** that require structured transformation.
- Entries may reference objects outside the migration scope or in unauthorized naming contexts.
- The target schema may lack `objectClass` definitions or vendor-specific attributes from the source server.
- Server-managed attributes such as `entryUUID`, `creatorsName`, `createTimestamp`, and `modifyTimestamp` usually should not or cannot be re-imported directly. AD has proprietary attributes such as `objectGUID`, `objectSid`, and specific password/account lifecycles.

A safer workflow:

1. Parse the LDIF file using a standards-compliant library, **identifying every DN and permitted attribute**.
2. Build an exact source DN → target DN mapping table and check for collisions.
3. Transform **DN-typed values** (such as members) using the mapping table if within permitted scope—never arbitrary text replacement.
4. Strip incompatible/operational attributes and supply mandatory attributes required by the target schema; never assume passwords can be copied across products.
5. Create parent entries first, then child entries, then update group references once target DNs exist.
6. Test with a target read account, verifying entry counts, objectClasses, attributes, and reference links.

If two directories use different object classes, migration may require **defining a business mapping** rather than preserving the input LDIF verbatim. An LDIF export also does not automatically carry over full ACL policies, password states, indexes, replication settings, certificates, or server configuration.

## 10. Connecting to Spring Data LDAP: Repository, LdapTemplate, and LDIF

**Spring Data LDAP** maps hierarchical entries to Java objects via ODM (`@Entry`, `@Id`, `@Attribute`) and generates query/CRUD repositories. **`LdapTemplate`** provides lower-level operations such as search, lookup, bind, modify, rename, and unbind. However, **neither a repository nor `LdapTemplate` should be treated as a complete LDIF import/export tool**: handling LDIF syntax, base64, continuation lines, change records, import ordering, and scope validation requires dedicated components or specialized CLI tooling.

Example of an entity read from LDAP:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=people", objectClasses = {"inetOrgPerson"})
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public DirectoryPerson() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) { this.commonName = commonName; }
    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }
}
```

With the base DN on `LdapContextSource` set to `dc=example,dc=org`, an application can **read input data for a controlled export** using `LdapTemplate`:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class ApprovedPersonReader {
    private final LdapTemplate ldapTemplate;

    public record PersonSummary(String uid, String cn, String sn) {}

    public ApprovedPersonReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // approvedUid has already been validated against an allowlist at the business layer.
    public List<PersonSummary> readApprovedPerson(String approvedUid) {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .attributes("uid", "cn", "sn")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(approvedUid);

        AttributesMapper<PersonSummary> mapper = attrs ->
                new PersonSummary(
                        (String) attrs.get("uid").get(),
                        (String) attrs.get("cn").get(),
                        (String) attrs.get("sn").get());

        return ldapTemplate.search(ldapQuery, mapper);
    }
}
```

This snippet **only illustrates bounded data reading**, not an LDIF export feature: `PersonSummary` does not contain the full DN, `objectClass`, or all attributes needed to create an entry. To actually export LDIF from Java, you need to:

- Obtain the exact **full DN** for each entry, reliably anchored to the context/base.
- Fetch only allowlisted attributes, preserving binary and multi-valued values accurately.
- Use a **proper LDIF writer/serializer** for encoding, line folding, and standard entry formatting instead of concatenating `"dn: ...\n"` strings manually.
- Verify the DN list, record count, and confirm the generated file stays strictly within scope.

When **importing LDIF from Java**, use a compliant parser to read records, validate DNs/attributes, and translate each record into the appropriate `LdapTemplate` operation. For instance, importing a new entry executes `bind`, changing attributes executes `modifyAttributes`, changing a DN executes `rename`, and deleting an entry executes `unbind`. **Never let file contents dictate permissions**: every operation must pass authorization policies and server ACLs; `delete`/`modrdn` operations should generally be blocked by default.

If using `LdapRepository<DirectoryPerson>`, `save` is not an LDIF loader: it operates on entities according to the repository's new/existing entry detection rules and does not understand `changetype` or replace an entire directory like a restore.

## 11. Safe Import Workflow: Validate, Reconcile, Stage, Apply, Verify

An LDIF import pipeline should operate as follows:

```text
Approved LDIF file
        │
        ▼
Parse strict syntax + block unauthorized URL values
        │
        ▼
Validate DN within base/OU + attribute allowlist + changetype
        │
        ▼
Count records, check duplicate DNs / conflicts / schema
        │
        ▼
Reconcile against target entries + generate diff plan (dry-run)
        │
        ▼
Apply to staging / test directory
        │
        ▼
Approve specific changes before writing to authorized target
        │
        ▼
Execute write with audit + post-operation verification + drift handling
```

Blocking gates should enforce clear rules:

| Check | Sample Rule |
|---|---|
| DN scope | All DNs must equal or fall beneath `ou=people,dc=example,dc=org` per DN parser |
| Change type | Default to `add` only; `modify` requires per-field approval, `delete`/`modrdn` rejected |
| Attributes | Only `objectClass,uid,cn,sn,givenName,mail`; strip server-generated attributes |
| Record count | Must not exceed approved limit; never silently skip failing records |
| Duplicate identifiers | Halt if DN or business correlation key is duplicated |
| Write execution | Halt on schema/ACL rejection; log DN and error with sensitive data redacted |
| Recoverability | Have per-change rollback/restore plan; do not assume automatic rollback |

**Do not assume LDAP supports ACID transactions spanning hundreds of entries.** A file with 100 changes may succeed for the first 60 records and fail on record 61. Therefore, track progress, verify afterward, know which operations can be safely retried, and prepare compensating actions. Re-running `add` may fail with entry-already-exists; `modify`/delete are not automatically idempotent in all cases either.

## 12. Periodic Exports and Incremental Sync: Do Not Confuse Snapshots with Deltas

A file exported via `ldapsearch` is generally a **snapshot of query results at execution time** (and may not even be fully atomic across many entries). That file **does not record the history of operations** like add/modify/delete.

When using LDIF for synchronization:

- **Full export:** captures the state of a scope for initialization or reconciliation, verifying completeness and recording process-side timestamps/checkpoints.
- **Delta export:** retrieves only changes since the previous run when the server offers a changelog/LDAP Sync control or reliable equivalent; support varies by product.
- **Change LDIF:** describes changes to apply, but cannot be fully generated automatically from an ordinary snapshot alone.
- **Deletion detection:** an entry absent from a new export may be due to filters, ACLs, OU changes, referrals, paging, or errors—**not necessarily deletion at the source**.

The `modifyTimestamp` attribute can help as a reference, but is insufficient to build a completely reliable incremental sync in every scenario: it can miss deletions, DN renames, entries sharing identical timestamps, or mutations occurring between pages. If high reliability is required, design checkpoints, replay, reconciliation, and change detection compatible with the real directory.

**LDAP replication differs from LDIF import/export:** replication maintains data across replicas at the server layer; LDIF is an application-level batch/exchange format. Never assume an import equates to restoring full replication state, ACLs, schemas, and server configurations.

## 13. Protecting LDIF Data Across Its Entire Lifecycle

**LDIF can contain personal data and sensitive security information**, even when exported from a test directory. Controls are needed from creation to disposal:

1. **Connection:** LDAPS or StartTLS with server certificate verification; never disable TLS to speed up export/import.
2. **Bind credentials:** avoid putting passwords on the command line, unprotected environment variables, or logs; use dedicated least-privilege accounts and proper secret management.
3. **Field minimization:** export only necessary attributes; scrutinize `userPassword`, sensitive AD attributes, binary data, tokens, and private info.
4. **File permissions:** enforce strict umask/permissions on the export host; encrypt at rest and in transit, never attach to public emails, and never commit to Git.
5. **Audit:** log who exported/imported, source/target, base, filter, attribute allowlist, entry count, timestamp, checksum, outcome, and business justification; avoid logging full sensitive values.
6. **Retention and disposal:** define retention periods per organizational policy, revoke sharing access, and securely delete temporary files when finished.
7. **Authorized viewers:** LDAP read access on the server does not grant permission to extract and distribute data to files; out-of-directory data usage requires explicit approval.

If using production data to seed a test environment, prefer **synthetic or anonymized data** per policy. Never copy raw passwords, privileged groups, real emails, or sensitive attributes into development environments.

## 14. Common Errors and Diagnostics

| Symptom | Possible Cause | Action |
|---|---|---|
| Export returns 0 entries | Wrong base/scope/filter, ACLs, or wrong directory | Verify RootDSE, DN, and test a base-object search with the same bind account |
| Export missing many entries | Size/time limit, paging, referrals, network timeout | Check exit code, server logs, page count, and total DN reconciliation |
| LDIF import says "already exists" | Target DN already holds an entry | Stop and compare against contract; do not delete blindly just to re-import |
| "No such object" on import | Missing parent, wrong suffix, or DN outside target | Create parent within authorized scope, fix DN mapping with verification |
| `objectClass`/schema error | Missing MUST attribute, unsupported class/attribute | Align schema mapping and fix the import record before retrying |
| "Insufficient access rights" | ACL denies add/modify | Check permissions and ownership; do not use admin to bypass controls |
| Corrupted Unicode data | Custom LDIF writer mishandling encoding/base64/folding | Use a compliant LDIF writer; inspect each attribute |
| Group imported with invalid members | Referenced DN does not exist yet or was not mapped | Create target entries first, then update references per rules |
| Import succeeds but app cannot see entry | App uses a different base, replication lag, or different `objectClass` filter | Check exact endpoint, DN, OU, search scope, ACLs, and consistency |
| Re-running file causes errors or overwrites | Missing idempotency/diff policy | Persist checkpoints, reconcile before applying, isolate retry-safe operations |

Across AD, OpenLDAP, or 389 Directory Server, LDAP error codes may look similar while account creation, groups, passwords, object classes, and operational attributes behave differently. Never mechanically re-import all AD attributes via LDIF into a different LDAP server product.

## 15. Practical Testing Within the Authorized Scope

Before deploying an export/import workflow, prepare a **test directory** with matching schema, ACLs, and DN structure, such as `dc=example,dc=org`, `ou=people`, and `ou=groups`. Minimum test cases:

| Test Case | Input Data | Expected Result |
|---|---|---|
| Export single entry | DN `uid=u1001,ou=people,...`, base scope | Exactly one DN and allowlisted attributes |
| Export entire OU | Filter only `inetOrgPerson` in `ou=people` | Contains no groups or out-of-scope service accounts |
| Wrong base/scope | Search under `ou=groups` instead of `ou=people` | Does not accidentally widen the search to find it anyway |
| Sensitive attributes | Directory contains `userPassword` or custom fields | Exported file contains no non-allowlisted fields |
| Base64/UTF-8 content | Entry with special characters or permitted binary values | Parser/serializer round-trips data accurately |
| Import new entry | Parent exists, entry absent, valid schema | Add succeeds; lookup returns expected DN and values |
| Duplicate import | Entry already exists at same DN | Halts/reports error; does not overwrite automatically |
| Modify attribute | File approves only `mail` | Only `mail` changes; other fields remain intact |
| Blocked change record | Out-of-policy `changetype: delete` | Validator blocks before sending any LDAP request |
| Out-of-branch DN | `uid=...,ou=admins,dc=example,dc=org` | Rejected even if the bind account happens to have permission |
| Multi-entry import with one failure | One record violates schema | Detects partial success, logs, and recovers per plan |
| Group references | Member DN requires remapping to new suffix | Group holds valid target DNs after import |
| LDAP unavailable | TLS failure or server down | Does not mark complete; does not downgrade security |

Tests must use an **account with ACLs matching the operational account**, not just an admin account. Verify afterward using `ldapsearch` with a narrow base/scope, comparing DN sets, `objectClass`, attributes, and references; tally succeeded, failed, and unprocessed records.

## 16. Case Study Exercise

A development team needs to initialize a test LDAP instance with exactly two accounts, `u1001` and `u1002`, in `ou=people,dc=example,dc=org`. They are authorized to read `objectClass,uid,cn,sn,mail` from the source; the target is `ldap-stage.example.org`, and only **adding new entries** is allowed. They are not allowed to export groups, passwords, or delete accounts.

Answer the following:

1. How should **endpoint, base DN, scope, filter, and attribute allowlist** be constrained so that only the two approved people are exported?
2. What is the difference between content LDIF and change LDIF in this scenario? Should `changetype: delete` be generated for an entry present in test but absent from source?
3. Before importing, what must be checked regarding parent DN, schema, add permissions, and existing DNs?
4. If `u1001` imports successfully while `u1002` fails, may the workflow automatically report "success"? What must be recorded?
5. If a person moves to a different OU at the source, why can't you simply diff snapshots by the old DN and assume that person was deleted?
6. If using Spring Data LDAP, which responsibilities belong to the repository/`LdapTemplate` versus the LDIF parser/serializer and business policy layer?

**Reference Hints:** Constrain base to `ou=people,dc=example,dc=org`, scope matching the entry layout, and filter selecting only UIDs in the approved list; specify an explicit attribute allowlist rather than exporting `*`. Content LDIF brings new entry data into the test environment; change records can trigger stronger mutations and must be blocked per policy. Never infer deletion from absence in a snapshot; on partial import failure, run post-checks and compensating actions. `LdapTemplate` executes LDAP operations, whereas LDIF parsing, scope enforcement, and auditing are separate responsibilities.

## 17. Checklist and Conclusion

Before marking an LDIF import/export run complete, confirm:

- Correct **directory endpoint**, naming context, base DN, scope, filter, and permitted attribute set.
- Correct **bind account/ACLs**, valid TLS, requester authorization, and maintenance window.
- Correct **LDIF type**: snapshot/content or change record; only approved `changetype` values permitted.
- Verified **DNs, schema, objectClass, parents, record counts, sensitive attributes, and multi-valued/binary types**.
- Tested on a test directory, handling collisions, partial success, rollback/idempotency, and group references.
- Reconciled **DN counts and post-operation contents**, saved audit/verification metrics, and secured/disposed of files per policy.

**Conclusion:** LDIF enables exchanging LDAP entries and changes, but **does not inherently restrict access, guarantee consistency, or replace a synchronization policy**. When combined with Spring Data LDAP, pair knowledge of DNs, `objectClass`, schema, repository/`LdapTemplate`, safe LDAP filters, and directory testing so you import/export only authorized data while protecting source systems and identity records.
