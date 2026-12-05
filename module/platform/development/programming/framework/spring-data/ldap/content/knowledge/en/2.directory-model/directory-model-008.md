# LDIF and how directory data is represented

**LDAP Data Interchange Format (LDIF)** is a text format used to represent directory entries and describe changes to send to an LDAP server. LDIF enables administrators, applications, and LDAP tools to exchange data in a human-readable structure that can be stored in files, reviewed, and fed into import/export workflows. In **Spring Data LDAP**, LDIF serves as a format at the boundary of the system: repositories and **LdapTemplate** operate on Java objects, DNs, and LDAP operations, while LDIF helps create fixtures, migrate data, perform logical backups, or reproduce directory issues.

This lesson belongs to the **Directory Model** chapter of the **SPRING_DATA_LDAP** module. You will distinguish **content records** from **change records**, understand how to represent **DNs, objectClass, single/multi-valued attributes, binary values, UTF-8, Base64, and line folding**, perform **add/delete/modify/modrdn**, verify with **ldapadd/ldapmodify/ldapsearch**, map LDIF data to Spring LDAP ODM, and build safe integration tests.

> **Core rule:** LDIF is a **data representation and interchange format**. An LDIF file does not create a file-wide transaction, does not encrypt sensitive data, and never bypasses the directory server's **schema, ACLs, TLS, or policies**.

## 1. Where does LDIF fit in the LDAP architecture?

A directory stores entries in a DN tree. LDIF represents those entries or change operations on them as text records:

~~~mermaid
flowchart TD
    A["LDIF file"] --> B{"Record type"}
    B --> C["Content record"]
    B --> D["Change record"]
    C --> E["dn + objectClass + attributes"]
    D --> F["dn + changetype + change specification"]
    E --> G["LDAP Add / import"]
    F --> H["LDAP Add/Delete/Modify/ModifyDN"]
    G --> I[("LDAP Directory")]
    H --> I
    I --> J["LdapTemplate / ContextSource"]
    J --> K["Spring Data LDAP ODM"]
    K --> L["Java entity / Repository"]
~~~

Roles:

| Component | Data / format | Role |
| --- | --- | --- |
| **LDAP entry** | DN, objectClass, attributes | Unit of data stored in the directory |
| **LDIF content record** | One entry in text form | Import or exchange entries |
| **LDIF change record** | One operation on a DN | Add, delete, modify, or modrdn |
| **ldapadd/ldapmodify** | LDIF and LDAP protocol | Sends data/changes to the server |
| **ldapsearch** | SearchRequest and LDIF output | Reads the directory and exports results |
| **Spring LDAP ODM** | Java classes and annotations | Maps entries to objects |
| **LdapRepository** | Repository methods | Queries and manipulates entries in a Java model |
| **LdapTemplate** | LDAP operation API | Searches, binds, modifies, renames, unbinds |

Spring Data LDAP does not require applications to store entities as LDIF files. **Repository.save(...)** is not an LDIF file-reading command; it works with ODM entities and sends LDAP operations through ContextSource.

## 2. Basic structure of an LDIF file

LDIF is standardized in **RFC 2849**. A file typically consists of multiple records, each made of attribute lines and separated by **a blank line**. The file may begin with a version line:

~~~ldif
version: 1

dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@lab.example

dn: uid=an,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@lab.example
~~~

Reading the file in order:

1. **version: 1**: declares the LDIF version if a version line is present.
2. **dn:**: specifies the entry's Distinguished Name.
3. **objectClass:**: defines the entry type per schema.
4. Subsequent lines are **attribute description** and **attribute value**.
5. A blank line ends the current record and separates it from the next record.

If a **version line** appears, it must be at the top of the file before any records. A file without a version line can still be valid LDIF depending on context; never insert **version: 1** between records.

### 2.1. Comments and blank lines

A line starting with **#** is a comment:

~~~ldif
# Fixture for Spring Data LDAP integration tests
version: 1

# User entry
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
~~~

Comments document data sources, intent, or fixture creation dates. Never put secrets in comments, as LDIF files are often committed, emailed, attached to tickets, or archived in build artifacts.

### 2.2. Each record is a syntactic unit

Never concatenate two entries back-to-back without a blank line:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen

dn: uid=an,ou=people,dc=lab,dc=example
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
~~~

In this abbreviated example, parent objectClasses may be added depending on the server schema; the purpose is to illustrate **record boundaries**. The blank line is part of file structure, not an attribute with an empty value.

## 3. DN: the address of an entry in the directory tree

A **Distinguished Name (DN)** identifies an entry's location in the directory tree. A DN is constructed from one or more **Relative Distinguished Names (RDNs)**, moving from the most specific entry toward the suffix/root:

~~~text
dc=lab,dc=example
└── ou=people
    └── uid=linh

Full DN:
uid=linh,ou=people,dc=lab,dc=example
~~~

An LDIF line:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
~~~

The DN is not the value of the `uid` attribute; it is the entry's **hierarchical name identifier**. An entry may carry a `uid` attribute, yet the DN also includes the OU branch and suffix.

### 3.1. RDN ordering and base DN

In a DN:

~~~text
uid=linh,ou=people,dc=lab,dc=example
  └──── entry RDN
          └──── OU RDN
                   └── suffix
~~~

With Spring LDAP **ContextSource base = dc=lab,dc=example**, many APIs accept a relative DN like **uid=linh,ou=people**. In LDIF, DNs are normally written **in full** so the entry is self-describing regarding its placement.

### 3.2. Escaping characters in DNs

RDN values may contain commas, plus signs, quotes, backslashes, leading **#**, or leading/trailing spaces. When writing a DN, special characters must be escaped according to **RFC 4514**.

~~~text
uid value:
  linh,an

DN with RDN containing a literal comma:
  uid=linh\,an,ou=people,dc=lab,dc=example

Or hex escape representation:
  uid=linh\2Can,ou=people,dc=lab,dc=example
~~~

Do not confuse:

- **DN escaping** (RFC 4514) is for representing RDNs/DNs.
- **LDAP filter escaping** (RFC 4515) is for values inside filters.
- **LDIF Base64** is for encoding the bytes of an LDIF value.

Three mechanisms serve three different contexts. Never use a filter-escaping function to construct a DN or use Base64 in place of DN escaping.

## 4. objectClass and attributes in LDIF

An entry usually has multiple **objectClass** lines and data attributes:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@lab.example
description: Backend engineer
~~~

| LDIF line | Meaning |
| --- | --- |
| **dn:** | Entry's DN |
| **objectClass:** | Object classes the entry conforms to |
| **uid:** | User identifier |
| **cn:** | Common name |
| **sn:** | Surname |
| **mail:** | Email address |
| **description:** | Free-form descriptive information per schema |

### 4.1. objectClass determines valid structure

In the example, **inetOrgPerson** inherits **organizationalPerson**, then **person**, and **top**. The schema defines:

- **MUST**: required attributes, such as **cn** and **sn** from the **person** class.
- **MAY**: allowed optional attributes, such as contact attributes like **mail**.
- **Syntax/matching rule**: value type and how the server compares values.
- **Structural/Auxiliary**: objectClass kind and inheritance hierarchy.

Syntactically valid LDIF text can still be rejected by the server if the **objectClass chain** is invalid, a MUST attribute is missing, or a disallowed attribute is included.

### 4.2. Attribute names and attribute options

An attribute description can be an attribute name or OID, sometimes with options:

~~~ldif
cn: Linh Nguyen
cn;lang-en: Linh Nguyen
cn;lang-vi: Nguyễn Văn Linh
~~~

Options such as **lang-en** and **lang-vi** are examples of **language tags** if supported by the schema/server and application. They do not automatically create two independent Java properties. Mapping and matching must consider the full **attribute description** including options.

Some attributes carry a **;binary** option in specialized LDAP contexts. Option syntax does not alter **LDIF's Base64 rule**; a double colon still denotes a Base64-encoded value in LDIF.

### 4.3. Single-valued and multi-valued attributes

An LDAP attribute can hold one or more values depending on the schema. LDIF represents multiple values by **repeating the same attribute description**, not by joining them with commas:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@lab.example
mail: linh.work@lab.example
~~~

Do not write:

~~~ldif
# Incorrect if you want to represent two independent mail values:
mail: linh@lab.example, linh.work@lab.example
~~~

The incorrect line above is **a single String value containing a comma**, not two attribute values. The server may store it as a malformed address or reject it for invalid syntax.

**Value multiplicity** also depends on the schema: a **SINGLE-VALUE** attribute permits only one value. Repeating an attribute in LDIF does not make it multi-valued if the schema forbids it.

## 5. Content records and change records

LDIF has two main record types:

| Type | Begins with | Used when |
| --- | --- | --- |
| **Content record** | **dn:** followed by attributes | Describing a complete entry |
| **Change record** | **dn:** followed by **changetype:** | Describing a modification operation on a DN |

### 5.1. Content record

~~~ldif
dn: uid=an,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@lab.example
~~~

This represents an entry. Import tools typically issue the corresponding **Add** operation; if the DN already exists, the server may return **entryAlreadyExists (68)**. A content record has no **changetype: add** line.

### 5.2. Change record

~~~ldif
dn: uid=an,ou=people,dc=lab,dc=example
changetype: modify
replace: mail
mail: an.new@lab.example
-
~~~

This is a **Modify** request on an existing entry. **changetype: modify** tells the parser how to interpret the following lines. The hyphen line terminates a change specification; do not confuse it with the blank line that terminates the record.

**A single file can contain multiple records**; some may be content records and others change records. Still, choose an import tool and mode appropriate for your data; do not expect **ldapadd** to execute every kind of change record like **ldapmodify**.

## 6. Representing UTF-8 and Base64 values

LDIFv1 uses **UTF-8**-based text representation. Values can be written directly if they follow LDIF's safe-string rules; otherwise, use **Base64**.

### 6.1. UTF-8 text values

Example:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: inetOrgPerson
uid: linh
cn: Nguyễn Văn Linh
sn: Nguyễn
~~~

The file must be saved with the right encoding (typically **UTF-8**). Never save as UTF-16 or a local code page expecting LDAP clients to guess correctly.

### 6.2. Base64 syntax

LDIF uses a double colon to indicate a Base64-encoded value:

~~~ldif
attributeName:: BASE64_DATA
~~~

Example byte value:

~~~ldif
jpegPhoto:: AAECAwQ=
~~~

The string **AAECAwQ=** illustrates bytes **00 01 02 03**; it is not a valid image. Real data might be a photo, certificate, public key, or binary attribute depending on the schema.

### 6.3. When is Base64 needed?

Use Base64 whenever a value cannot be safely represented as a safe-string, such as when it:

- Contains a **NUL**, CR, or LF byte inside the value.
- Is **binary** data rather than UTF-8 text.
- Starts with a space, colon, or less-than sign under LDIF rules.
- Is not a valid UTF-8 string.
- Has leading/trailing spaces that tool round-tripping might drop or make ambiguous.

Base64 is **not security encryption**. Anyone holding the LDIF file can decode the value. Never use Base64 to "protect" passwords, tokens, private keys, or personal data.

### 6.4. Do not confuse single colon, double colon, and URL values

| Syntax | Meaning |
| --- | --- |
| **cn: Linh Nguyen** | Direct text value |
| **jpegPhoto:: AAECAwQ=** | Base64 value |
| **photo:< file:///tmp/photo.jpg** | URL-referenced value in LDIF |

**:<** is LDIF's URL-value mechanism. Clients may dereference URLs depending on implementation and policy; not all tools support them identically. Never import untrusted LDIF containing arbitrary URLs pointing to local files or external hosts. Control allowed schemes, paths, and file read permissions if using this feature.

## 7. Line folding: wrapping lines without changing values

LDIF allows **folding** a long line across multiple physical lines. Each continuation line starts with exactly one space; when reading, the client strips the first space and joins the remainder onto the previous line.

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
description: Backend engineer working on directory integration
~~~

Illustrative folded representation:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
description: Backend engineer working on
 directory integration
~~~

When parsed, the `description` value is:

~~~text
Backend engineer working on directory integration
~~~

**The leading space on the continuation line is solely a folding marker**, not a new space character in the value. If an actual space is needed at that boundary, encode/wrap carefully according to LDIF rules.

### 7.1. Do not confuse a continuation line with a new attribute

~~~ldif
description: Backend engineer
 working on LDAP
~~~

Because the second line starts with a space, it continues `description`. If you omit the space:

~~~ldif
description: Backend engineer
working on LDAP
~~~

then **working on LDAP** is no longer a valid attribute description, and parsers will reject the file. Use a proper LDIF formatter rather than wrapping strings arbitrarily.

### 7.2. Do not split mid-UTF-8 byte sequence

When folding a line containing multi-byte Unicode characters, never split in the middle of a UTF-8 byte sequence. An LDIF writer should fold on character boundaries so other clients do not decode corrupted characters.

## 8. Change type: add

A change record with **changetype: add** creates an entry:

~~~ldif
dn: uid=binh,ou=people,dc=lab,dc=example
changetype: add
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: binh
cn: Binh Le
sn: Le
mail: binh@lab.example
~~~

An `add` record contains the entry's attributes, just like a content record, plus **changetype: add**. The parent DN must already exist unless the server creates parent entries automatically.

### 8.1. Executing add

With content LDIF:

~~~bash
ldapadd -x -H "$LDAP_URI" \
  -D "$WRITER_DN" -W \
  -f people.ldif
~~~

With **changetype: add** change records, use a tool accepting change records such as:

~~~bash
ldapmodify -x -H "$LDAP_URI" \
  -D "$WRITER_DN" -W \
  -f add-person.ldif
~~~

Filenames are illustrative; **LDAP_URI** and **WRITER_DN** must be configured for the lab, TLS must be verified, and the account must hold Add permissions on that branch.

### 8.2. Common errors during add

| LDAP result | Cause |
| ---: | --- |
| **68 entryAlreadyExists** | DN already exists |
| **32 noSuchObject** | Parent/base DN does not exist or is invisible |
| **65 objectClassViolation** | Missing MUST, invalid objectClass chain, or disallowed attribute |
| **17 undefinedAttributeType** | Attribute not defined in schema |
| **21 invalidAttributeSyntax** | Value violates syntax |
| **50 insufficientAccessRights** | Bind identity lacks Add permission |
| **64 namingViolation** | DN/RDN violates naming rules |

If `add` fails, do not immediately delete existing entries or grant admin rights. First determine the **DN, schema, bind identity, and result code**.

## 9. Change type: delete

A change record deleting an entry:

~~~ldif
dn: uid=binh,ou=people,dc=lab,dc=example
changetype: delete
~~~

Execute:

~~~bash
ldapmodify -x -H "$LDAP_URI" \
  -D "$WRITER_DN" -W \
  -f delete-person.ldif
~~~

Or use **ldapdelete** with its DN syntax. Using **changetype: delete** in an LDIF change-record file is helpful when reviewing operations in a uniform format.

### 9.1. Delete is not deleting an attribute

Distinguish:

~~~ldif
# Delete the entire entry:
dn: uid=binh,ou=people,dc=lab,dc=example
changetype: delete
~~~

~~~ldif
# Delete the mail attribute from the entry:
dn: uid=binh,ou=people,dc=lab,dc=example
changetype: modify
delete: mail
-
~~~

The second operation keeps the entry and its other attributes. If **mail** is absent, the server may return **noSuchAttribute (16)**. If the DN does not exist or is hidden, deleting the entry may return **noSuchObject (32)**.

### 9.2. Do not delete a parent entry that still has children

Many LDAP servers disallow deleting an entry that has subordinate entries. Clean up child entries in order before deleting the parent OU. An LDIF delete record does not recursively delete an entire subtree by default.

Deleting a user can also leave stale DNs in **member**, **manager**, **uniqueMember**, or other reference attributes. A server may provide a referential integrity overlay/plugin; otherwise, the application needs a reference cleanup workflow. Do not assume deleting an entry automatically removes all links in other entries.

## 10. Change type: modify

A Modify record contains change specifications. The basic types are:

| Change | Meaning |
| --- | --- |
| **add** | Adds one or more values to an attribute |
| **delete** | Removes the entire attribute or specific values |
| **replace** | Replaces the current value set with a new value set |

Each change specification ends with a hyphen line. A single ModifyRequest can contain multiple change specifications for the same DN.

### 10.1. ADD a value

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modify
add: mail
mail: linh.work@lab.example
-
~~~

If the attribute already exists with another value and the schema allows multi-valued attributes, the server adds the new value. If that value already exists, you may receive **attributeOrValueExists (20)**. If the attribute is SINGLE-VALUE, adding a second value may return **constraintViolation (19)**.

### 10.2. DELETE an entire attribute

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modify
delete: description
-
~~~

There is no **description:** value line after the change spec, because the request deletes the entire attribute. If the attribute does not exist, the server typically returns **noSuchAttribute (16)**.

### 10.3. DELETE a specific value

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modify
delete: mail
mail: linh.work@lab.example
-
~~~

Only **linh.work@lab.example** is requested for deletion; other `mail` values are preserved. If that value does not exist, the server may return code 16. For multi-valued attributes, this is safer than reading the full set and sending REPLACE from a stale snapshot.

### 10.4. REPLACE a value set

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modify
replace: mail
mail: linh.primary@lab.example
mail: linh.backup@lab.example
-
~~~

REPLACE substitutes the current value set with the two values in the change spec. If no value lines follow **replace: mail**, the semantics delete the attribute (subject to schema and MUST/MAY rules). With multi-valued data, REPLACE can easily overwrite concurrent updates from other clients if built from an old snapshot.

### 10.5. Multiple change specifications in one ModifyRequest

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modify
replace: description
description: Senior engineer
-
add: mail
mail: linh.work@lab.example
-
delete: mail
mail: linh.old@lab.example
-
~~~

One ModifyRequest acts on **one entry**. The LDAP server processes modifications within that request atomically: either all valid changes are applied or none are. That **does not turn multiple records in one LDIF file into a shared transaction**.

### 10.6. increment is an extension

Some LDAP clients/servers support **Modify-Increment** per RFC 4525, such as incrementing an integer value:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modify
increment: loginCount
loginCount: 1
-
~~~

This is an **extension**, not supported by every directory server. The attribute must have compatible syntax/matching rules and the server must advertise/support the corresponding control/operation. Never use **increment** as a universal LDIF operation without verifying server support.

## 11. Change type: modrdn / renaming a DN

Changing an entry's RDN is described with **changetype: modrdn**:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modrdn
newrdn: uid=linh.nguyen
deleteoldrdn: 1
~~~

Meaning:

- **dn** is the entry's current DN.
- **newrdn** is the new RDN, not the full DN.
- **deleteoldrdn: 1** instructs removing the old RDN value from the entry when appropriate.
- **deleteoldrdn: 0** retains the old value as an attribute value if supported by the server and allowed by the schema.

### 11.1. Moving an entry to another OU

To change the superior DN, use **newsuperior**:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modrdn
newrdn: uid=linh.nguyen
deleteoldrdn: 1
newsuperior: ou=engineering,dc=lab,dc=example
~~~

Expected new DN:

~~~text
uid=linh.nguyen,ou=engineering,dc=lab,dc=example
~~~

The new parent DN must exist, and the bind account must have rename/move permissions at both source and destination. Some servers enforce special policies on **cross-context moves**, referrals, or subordinate naming.

### 11.2. Renaming a DN does not automatically update all referencing DNs

If Linh's entry is referenced in:

~~~ldif
dn: cn=developers,ou=groups,dc=lab,dc=example
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=lab,dc=example
~~~

renaming Linh does not guarantee the **member** attribute on the group entry updates automatically to the new DN across all directory servers. Verify the server's referential integrity behavior or update references under a controlled workflow. Never cache old DNs without a refresh strategy.

## 12. URL value lines and binary data

LDIF supports syntax:

~~~ldif
photo:< file:///var/lib/ldap-import/linh.jpg
~~~

This is a **URL value**, where the import tool dereferences the file depending on its implementation. It differs from:

~~~ldif
photo:: AAECAwQ=
~~~

The first line references a URL; the second embeds raw bytes directly as Base64. When using URLs:

- Confirm the import client supports URL values.
- Restrict schemes, paths, read permissions, and file locations.
- Never allow untrusted LDIF files to dereference arbitrary **file://** or internal URLs.
- Check data size, encoding, and how the client transmits values.

For large binary payloads, consider dedicated migration tooling rather than stuffing everything into a massive text file if the workflow does not need it.

## 13. Exporting LDIF from a directory

An **ldapsearch** command can output results in LDIF:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -b "$PEOPLE_DN" -s sub \
  '(objectClass=inetOrgPerson)' \
  dn objectClass uid cn sn mail description \
  > people-export.ldif
~~~

Options:

| Option | Common meaning in OpenLDAP client |
| --- | --- |
| **-L** | Print output in LDIFv1 |
| **-LL** | Omit comments |
| **-LLL** | Omit version line and comments |
| **-b** | Search base DN |
| **-s** | Search scope: `base`, `one`, `sub` |
| **-W** | Prompt for password interactively |
| **-H** | LDAP URI |

**ldapsearch -LLL** is convenient when producing record files without comments or a version line. If you need the version line for interchange, use the client's appropriate LDIF option and inspect the exported file.

### 13.1. An export is not automatically a full backup

An `ldapsearch` query exports only entries/attributes permitted by:

- The chosen filter and base/scope.
- The bind identity's search/read permissions.
- What the client requests and the server returns.
- Server access rules for requested operational attributes.

It may omit **password hashes, operational attributes, replication metadata, ACLs, schema configuration, or data outside the suffix**. Therefore, **an LDIF export from `ldapsearch` is not equivalent to a full physical backup**. For OpenLDAP, **slapcat** is an offline/admin backend export/backup tool; for AD DS, use Microsoft's backup/restore mechanisms.

### 13.2. Do not export sensitive data carelessly

An LDIF file can contain **mail, phone, manager DN, group membership, userPassword, or binary attributes**. Before exporting:

1. Define the purpose and scope of needed data.
2. Request only necessary attributes in `ldapsearch`.
3. Store files in access-controlled directories.
4. Encrypt disks/channels and protect artifacts containing sensitive data.
5. Mask or strip secrets before committing fixtures.
6. Delete temporary export files per retention policy.

**Base64 is not encryption**; anyone receiving the file can decode it immediately.

## 14. Importing LDIF: ordering, idempotency, and errors

Example importing content LDIF:

~~~bash
ldapadd -x -H "$LDAP_URI" \
  -D "$WRITER_DN" -W \
  -f people-export.ldif
~~~

With change records:

~~~bash
ldapmodify -x -H "$LDAP_URI" \
  -D "$WRITER_DN" -W \
  -f changes.ldif
~~~

Before running against important data:

- Confirm **endpoint**, suffix, base DN, and bind account.
- Verify parent entries already exist.
- Check whether the LDIF file holds **content records** or **change records**.
- Verify the target schema includes all needed objectClasses/attributeTypes.
- Plan add/rename/delete ordering and DN dependencies.
- Test on staging/lab with sanitized data first.

### 14.1. LDIF has no file-wide transaction

Suppose a file has three records:

~~~text
Record 1: ADD uid=an     -> success
Record 2: MODIFY uid=linh -> success
Record 3: ADD uid=binh   -> failure (schema)
~~~

After record 3 fails, the first two records **may already be committed**. There is no automatic file-wide rollback. Re-running the entire file can fail record 1 with **entryAlreadyExists (68)**, re-apply record 2, and fail record 3 again.

Therefore:

- Split migrations into small batches with checkpoints.
- Log the DN and result of each record.
- Design operations to be idempotent where possible.
- Re-read directory state before retrying.
- Prepare tested rollback/compensation steps.

### 14.2. Idempotency and duplicates

| Operation | First run | Re-run |
| --- | --- | --- |
| ADD entry | May succeed | May return **68 entryAlreadyExists** |
| ADD attribute value | May succeed | May return **20 attributeOrValueExists** |
| REPLACE attribute | Sets new value set | May keep setting the same value set |
| DELETE attribute | May succeed | May return **16 noSuchAttribute** |
| DELETE entry | May succeed | May return **32 noSuchObject** |
| MODRDN | Changes DN | Old DN may no longer exist; verify state |

Never treat every duplicate error as success without verifying the final state. For example, an existing entry with that DN might be a different object created by an earlier process.

### 14.3. Entry import order

If the tree has:

~~~text
dc=lab,dc=example
└── ou=people
    └── uid=linh
~~~

create the parent suffix/OU before adding child entries. If a migration moves entries into a new OU, ensure the new OU exists before **modrdn/newsuperior**. When deleting a subtree, remove child entries in proper order before deleting the parent.

## 15. Verifying LDIF with tools and reading errors

### 15.1. Inspecting an entry after import

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -b 'uid=linh,ou=people,dc=lab,dc=example' -s base \
  '(objectClass=*)' dn objectClass uid cn sn mail
~~~

The output is an LDIF content record. Compare **DN, objectClass, and attribute values** against the expected file rather than only checking the **adding new entry** line from `ldapadd`.

### 15.2. Common errors

| Result code | Meaning | How to handle |
| ---: | --- | --- |
| **16 noSuchAttribute** | Attribute/value to delete does not exist | Re-read entry; handle race or prior change |
| **17 undefinedAttributeType** | Attribute absent from schema | Check attribute name and schema |
| **19 constraintViolation** | Constraint violated, e.g. SINGLE-VALUE | Check value count and constraints |
| **20 attributeOrValueExists** | Value already exists | Verify idempotency |
| **21 invalidAttributeSyntax** | Value violates syntax | Check encoding/type |
| **32 noSuchObject** | DN does not exist or is invisible | Check base/parent/ACLs |
| **34 invalidDNSyntax** | Malformed DN syntax | Check RDN and escaping |
| **49 invalidCredentials** | Bind failed | Check bind DN/secret |
| **50 insufficientAccessRights** | Insufficient permissions | Check ACLs for the bind identity |
| **64 namingViolation** | DN violates naming rules | Check RDN |
| **65 objectClassViolation** | Entry invalid per objectClass/schema | Check MUST/MAY/structural chain |
| **68 entryAlreadyExists** | DN already exists | Check duplicate import |
| **69 objectClassModsProhibited** | Modifying objectClass prohibited | Do not arbitrarily change structural classes |

### 15.3. Diagnostic messages are hints, not a schema contract

Servers may return diagnostic messages such as:

~~~text
additional info: object class violation
~~~

or attribute-specific details. Message wording varies by vendor and version; automation should key off **result codes**, not hardcode English text parsing for migration decisions. For deep investigation, inspect controlled server logs while retaining request IDs/operation context.

## 16. Mapping LDIF to Spring Data LDAP ODM

LDIF and a Java entity can describe the same entry in two forms:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@lab.example
mail: linh.work@lab.example
~~~

~~~java
import java.util.Set;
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

    @Attribute(name = "mail")
    private Set<String> emails;

    // No-arg constructor, getters/setters omitted.
}
~~~

| LDIF | ODM |
| --- | --- |
| **dn:** | **@Id Name dn** |
| **objectClass:** | **@Entry(objectClasses = ...)** |
| **uid:** | **@Attribute(name = "uid")** |
| **cn:** | **@Attribute(name = "cn")** |
| **sn:** | **@Attribute(name = "sn")** |
| Multiple **mail:** lines | **Set<String> emails** or suitable collection |

**@Entry(base = "ou=people")** is normally relative to ContextSource's base DN. LDIF uses full DNs; the entity's **@Id** holds the name per the ODM API. Test DN creation/reading against your actual configuration.

### 16.1. Multi-valued attributes in Java

Because LDIF has two `mail` lines, the Java field can use a matching collection:

~~~java
@Attribute(name = "mail")
private Set<String> emails;
~~~

Never map a multi-valued attribute to a **String** assuming the framework joins all values with commas. Type choices must reflect **schema, cardinality, and business semantics**.

Some attributes use DN syntax, such as **member**; you can use **Set<Name>** if the ODM converter and Spring LDAP version support that type. Always test reads/writes against the target directory.

### 16.2. LDIF is not part of @Entry

**@Entry** declares objectClasses and base DN for mapping; it does not embed an LDIF file's contents. Never write:

~~~java
// There is no default annotation like:
// @Entry(ldif = "people.ldif")
~~~

When an application needs to load LDIF, run an **import/migration workflow** using LDAP tools or a proper LDIF parser, and then use Spring LDAP to read/verify. Never turn web-application startup into a full file re-import on every deploy.

## 17. Performing equivalent CRUD with LdapTemplate

Once data is modeled as Java objects/Attributes, **LdapTemplate** provides the matching operations:

| LDIF intent | Common Spring LDAP API |
| --- | --- |
| Content record / changetype add | **bind(...)** |
| Add an already-existing entry | **Do not use `bind` to overwrite arbitrarily**; verify semantics and use the appropriate API |
| Modify add/replace/delete attribute | **modifyAttributes(...)** |
| Delete entry | **unbind(...)** |
| Modrdn / move | **rename(...)** |
| Read/export entry | **lookup(...) / search(...)** |

Example adding an entry via **LdapTemplate**:

~~~java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttributes;
import org.springframework.ldap.core.LdapTemplate;

public final class PersonProvisioner {
    private final LdapTemplate ldapTemplate;

    public PersonProvisioner(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void addPerson(Name relativeDn) {
        Attributes attrs = new BasicAttributes(true);
        attrs.put("objectClass", "top");
        attrs.get("objectClass").add("person");
        attrs.get("objectClass").add("organizationalPerson");
        attrs.get("objectClass").add("inetOrgPerson");
        attrs.put("uid", "linh");
        attrs.put("cn", "Linh Nguyen");
        attrs.put("sn", "Nguyen");
        attrs.put("mail", "linh@lab.example");

        ldapTemplate.bind(relativeDn, null, attrs);
    }
}
~~~

This example assumes **relativeDn** is **uid=linh,ou=people** relative to ContextSource base **dc=lab,dc=example**, the entry does not yet exist, and the bind identity has Add permission. **BasicAttributes(true)** treats attribute IDs case-insensitively per the chosen constructor. MUST attributes and objectClasses must satisfy the server schema.

### 17.1. Modifying an attribute

~~~java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem replaceMail = new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE,
    new BasicAttribute("mail", "linh.new@lab.example")
);
ldapTemplate.modifyAttributes(
    "uid=linh,ou=people",
    new ModificationItem[]{replaceMail}
);
~~~

This snippet sits inside a service with **ldapTemplate**; it corresponds to the **replace: mail** change record. To add a single email address, use **ADD_ATTRIBUTE** instead of replacing the whole set.

### 17.2. Deleting an entry and renaming a DN

~~~java
ldapTemplate.unbind("uid=linh,ou=people");
ldapTemplate.rename(
    "uid=linh,ou=people",
    "uid=linh.nguyen,ou=people"
);
~~~

These are two independent examples—do not call them sequentially to delete and then rename the same entry. **unbind** removes the entry; **rename** changes the DN. Both require appropriate permissions and handling of related DN references.

## 18. Testing LDIF and directory behavior with integration tests

A unit test mocking **LdapTemplate** does not validate LDIF syntax, server schemas, ACLs, or real result codes. Maintain a **directory fixture** and test import/search/modify in an isolated environment.

### 18.1. Test scenarios

| Test case | Data / operation | Expectation |
| --- | --- | --- |
| Parse content record | Entry with DN and objectClass | Creates expected entry |
| Multi-valued attribute | Two `mail` lines | Reads back two values |
| Unicode | `cn` with Vietnamese characters | Preserved across import/export |
| Base64 binary | Attribute containing bytes | Reads back exact bytes |
| Folded line | `description` with continuation | Value concatenated accurately |
| Duplicate ADD entry | Re-import same DN | `entryAlreadyExists` (68) |
| Duplicate MODIFY ADD | Re-add same value | `attributeOrValueExists` (20) |
| REMOVE missing value | Delete nonexistent value | `noSuchAttribute` (16) |
| Missing MUST | Delete last `sn` | `objectClassViolation` (65) |
| Reader attempts write | Bind as reader and Modify | `insufficientAccessRights` (50) if lab ACLs forbid it |
| Modrdn | Change RDN / move OU | New DN valid, parent exists |
| Multi-record failure | Final record violates schema | Earlier records may have committed |

### 18.2. Integration test reading an imported entry

JUnit 5 example with Spring Boot:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
class LdifDirectoryIntegrationTest {
    @Autowired
    DirectoryPersonRepository repository;

    @Test
    void readsMultiValuedMailFromImportedEntry() {
        DirectoryPerson person =
            repository.findByUid("linh").orElseThrow();

        assertEquals("Linh Nguyen", person.getCommonName());
        assertTrue(
            person.getEmails().contains("linh@lab.example")
        );
        assertTrue(
            person.getEmails().contains("linh.work@lab.example")
        );
    }
}
~~~

This is an **integration test template**. To run, it needs a repository with **findByUid**, entity getters, a lab directory preloaded with the two-email fixture entry, and properly configured LDAP beans. The test does not import the LDIF file itself; fixture preparation must happen before the test or in a controlled test lifecycle.

### 18.3. Verifying imports via CLI and Java

Practice workflow:

1. Import LDIF with **ldapadd/ldapmodify** in the lab.
2. Run **ldapsearch** for the exact DN and attributes to verify.
3. Read the entry via **LdapRepository.findByUid(...)** or **LdapTemplate.lookup(...)**.
4. Compare DN, objectClass, single/multi-valued attributes, and Unicode.
5. Attempt Modify with the writer account and attempt the same operation with the reader account.
6. Inspect result codes and re-read the entry after each operation.
7. Clean up fixtures in child-before-parent order.

### 18.4. Do not auto-import LDIF files on every application startup

If an application runs **ldapadd** or imports an entire LDIF on every startup:

- Existing entries can cause startup failures with code 68.
- One bad record can leave the file partially applied.
- Multiple pods starting simultaneously can race on Add/Modify.
- Fixture changes can accidentally overwrite user data.
- Secrets or PII in files can leak into artifacts or logs.

For production data, use a **controlled migration job with checkpoints, auditing, and proper approvals**; never turn LDIF bootstrapping into an unconditional data-sync mechanism.

## 19. Common errors and how to handle them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Parser reports error on next line | Missing blank line, bad continuation, or missing attribute separator | Check record boundaries and line folding |
| **dn:** fails to parse | Malformed DN or unescaped RDN | Use a DN parser and RFC 4514 |
| **entryAlreadyExists (68)** | Re-adding an existing DN | Read current state before retrying |
| **noSuchObject (32)** | Parent/base DN missing or invisible | Import parent first; inspect ACLs |
| **undefinedAttributeType (17)** | Attribute missing from schema | Fix name or provision valid schema |
| **objectClassViolation (65)** | Missing MUST, bad objectClass chain, or disallowed attribute | Check schema/MUST/MAY |
| **constraintViolation (19)** | SINGLE-VALUE or other constraint | Verify cardinality and rules |
| **invalidAttributeSyntax (21)** | Value violates syntax/encoding | Validate value and Base64/UTF-8 |
| **insufficientAccessRights (50)** | Bind identity lacks permission | Check ACLs for DN/attribute/operation |
| Vietnamese text corrupted | Wrong file encoding or folded mid-UTF-8 byte | Save UTF-8 and fold on character boundaries |
| Base64 fails to decode | Corrupt Base64 or missing second colon | Verify **attr:: value** syntax |
| Multi-valued attribute becomes comma string | Multiple values written on one line | Repeat attribute description per value |
| Deleting OU fails | Subordinate entries remain | Delete children first per workflow |
| Rename succeeds yet group retains old member | DN references not auto-updated | Verify referential integrity / update references |
| File import stops midway | Later record failed; file is not atomic | Read state and resume from checkpoint |
| Repository cannot read imported entry | Wrong ContextSource base, `@Entry` base, or mapping | Compare full DN and relative DN |

### 19.1. Distinguishing file errors from directory errors

| Category | Example | Inspection tool |
| --- | --- | --- |
| **LDIF syntax** | Missing blank line, invalid continuation | LDIF parser/client |
| **DN syntax** | Unescaped comma in RDN | JNDI `LdapName`, `ldapsearch` |
| **Schema** | Missing `sn`, attribute syntax mismatch | Server result code, subschema |
| **ACLs** | Reader denied Modify | Same request with lab bind identity |
| **Connectivity/TLS** | Unable to open LDAPS | Connection/read logs, truststore |
| **Spring mapping** | Wrong `@Attribute` or `@Entry` base | ODM tests, `LdapTemplate` readback |
| **Concurrency** | REPLACE from stale snapshot | Two-writer integration test |

## 20. Comprehensive practice lab and review questions

### 20.1. Practice lab

Create a lab directory with suffix **dc=lab,dc=example** and branches **ou=people** and **ou=groups**. Then:

1. Write **people.ldif** with three content records: Linh, An, and Binh, using the full `inetOrgPerson` objectClass chain.
2. Add two **mail** values for Linh and leave Binh without `mail`.
3. Add a **description** with Vietnamese text; export and verify UTF-8.
4. Create a Base64 binary attribute fixture and read back the bytes in a test.
5. Fold a long `description` line, import it, and compare the parsed value.
6. Use **ldapadd** to import content records, then verify with **ldapsearch**.
7. Write a **modify** change record to ADD an email, REPLACE `description`, and DELETE one email value; inspect each result.
8. Write a **modrdn** change record moving Linh to another OU in the lab; inspect the new DN and `member` references.
9. Create a read-only reader and a Modify-capable writer; run the same email change with both accounts.
10. Re-import a file whose DNs already exist, observe code 68, and design an idempotent handling strategy.
11. Map the entry to **DirectoryPerson** with **@Entry, @Id, @Attribute** and a collection for `mail`.
12. Write an integration test reading multi-valued `mail`, Unicode, and DN.
13. Create a record intentionally violating MUST, verify the server rejects it without applying partial ModifyRequest edits.
14. Write a migration plan covering checkpoints, retries, rollback/compensation, and securing sensitive LDIF files.

### 20.2. Review questions

1. How does LDIF differ from the LDAP protocol and Java ODM?
2. What components make up a content record? What role does the blank line play?
3. How are DNs typically written in full in LDIF compared with ContextSource's base DN?
4. How do **objectClass**, **MUST**, and **MAY** affect importing an entry?
5. Why must two `mail` values be written as two separate attribute lines?
6. When is **Base64** required? Does Base64 protect secrets?
7. How does a parser handle a continuation line starting with a space?
8. What is the difference between a content record and a change record?
9. How do **add**, **delete**, and **replace** in a modify record differ from **changetype: delete**?
10. Why is a single ModifyRequest with multiple change specifications atomic while an entire LDIF file has no shared transaction?
11. How are **newrdn**, **deleteoldrdn**, and **newsuperior** used in `modrdn`?
12. Why does renaming a DN not guarantee all `member` attributes on other entries update automatically?
13. What are **ldapsearch -LLL** and **ldapadd/ldapmodify** used for?
14. Which annotations does Spring LDAP ODM use to map `dn`/`objectClass`/attributes onto a Java entity?
15. Why should you avoid importing an entire LDIF on every Spring Boot application startup?

### 20.3. Takeaways

LDIF represents **entries or entry changes** in a structured text format. A **content record** describes a DN and attributes; a **change record** adds **changetype** to perform add, delete, modify, or modrdn. Data is written in UTF-8 when safe or Base64 when necessary; continuation lines begin with one space and are rejoined on parse. Multi-valued attributes are repeated across lines rather than joined by commas.

During import, the directory server still enforces **DN hierarchy, objectClass, schema, ACLs, and policies**. A single ModifyRequest on one entry is atomic, yet multiple records in one file do not form a file-wide transaction. Use **ldapadd/ldapmodify** to import, **ldapsearch** to verify, and **Spring Data LDAP ODM/LdapTemplate** to work with Java objects. Protect LDIF files as real data, never treat Base64 as encryption, and never re-import files automatically on every deploy.

## References

- [RFC 2849 — The LDAP Data Interchange Format (LDIF)](https://www.rfc-editor.org/rfc/rfc2849.html): LDIFv1 syntax, content/change records, Base64, URL values, and line folding.
- [RFC 4514 — LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html): DN/RDN representation and escaping.
- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): Add, Delete, Modify, ModifyDN, Search, and result codes.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): objectClass, attributeTypes, DIT, and schema.
- [RFC 4517 — LDAP Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517.html): attribute syntaxes and matching rules.
- [RFC 4525 — LDAP Modify-Increment Extension](https://www.rfc-editor.org/rfc/rfc4525.html): increment extension for LDAP Modify.
- [OpenLDAP — ldapadd manual](https://man7.org/linux/man-pages/man1/ldapadd.1.html): importing LDIF content records.
- [OpenLDAP — ldapmodify manual](https://man7.org/linux/man-pages/man1/ldapmodify.1.html): executing change records.
- [OpenLDAP — ldapsearch manual](https://man7.org/linux/man-pages/man1/ldapsearch.1.html): searching and exporting LDIF.
- [OpenLDAP Administrator's Guide](https://www.openldap.org/doc/admin25/): schema, ACLs, import/export, and directory operations.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): mapping LDAP entries to Java classes.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): bind, lookup, modify, rename, unbind, and search.
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and ODM.
