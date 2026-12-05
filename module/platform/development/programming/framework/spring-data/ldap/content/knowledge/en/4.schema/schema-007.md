# Distinguishing User Attributes from Operational Attributes

In the **Schema** chapter of **SPRING_DATA_LDAP**, an LDAP entry does not only contain `uid`, `cn`, `mail`, `sn`, or `objectClass` used by the application. The directory can also provide metadata such as **who created the entry**, **when it was last modified**, **the entry's stable identifier**, or **which schema governs the entry**. Those attributes generally belong to **operational attributes**, and how the server returns, allows searching on, or permits modifying them differs from user attributes.

An `ldapsearch` command may return `cn` and `mail` without showing `modifyTimestamp`, even though the timestamp attribute genuinely exists. A `findByUid("lan")` repository call may read an employee profile successfully yet still not let the application conclude who modified the profile or when. The cause is not necessarily a broken schema or missing server data: **LDAP separates attributes meant for application data from attributes serving directory operations**, and many operational attributes are not returned when only the default attribute set is requested.

This lesson explains how to identify attribute categories based on **`USAGE` in the LDAP schema**, attribute selection via `*`, `+`, or explicit names, accessing them via JNDI/`LdapTemplate`, their relationship with Spring Data LDAP `@Entry`/`@Attribute`/`LdapRepository`, CRUD limits, ACLs, and differences across directory servers.

**Goal:** read operational attributes accurately without relying on assumptions; avoid mistakenly modifying server-managed metadata; never treat timestamps or `memberOf` as authorization or complete audit proof; and test accurately against the deployed directory.

## 1. An LDAP Entry Contains Both Business Data and Operational Metadata

Consider an employee entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

These are **user attributes** in a typical LDAP schema: applications use them to search, display, synchronize, or edit profiles according to permissions. When requesting additional server-supported metadata, the result may include:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
createTimestamp: 20260112083015Z
modifyTimestamp: 20260819114530Z
creatorsName: uid=provisioner,ou=services,dc=example,dc=org
modifiersName: uid=hr-writer,ou=services,dc=example,dc=org
entryUUID: 91c1a756-3d7f-4ac2-a38a-03d6de825b35
```

The second LDIF block is **an example of a read result with explicit attribute selection**, not a change record for manually loading operational attributes. The server generates or manages these values; not every server supports `entryUUID` or exposes every field the same way.

### 1.1. Quick Comparison

| Criterion | User Attributes | Operational Attributes |
| --- | --- | --- |
| Primary purpose | Describe entry data for applications | Support directory administration, state, identifiers, schema, sync, or internal operations |
| Standard classification | `USAGE userApplications` or default | `USAGE directoryOperation`, `distributedOperation`, or `dSAOperation` |
| Common examples | `uid`, `cn`, `sn`, `mail`, `objectClass` | `createTimestamp`, `modifyTimestamp`, `creatorsName`, `modifiersName`, `entryUUID`, `subschemaSubentry` |
| Requesting `*` in Search | Normally included in the selected set | Not included in the `*` set by default |
| Requesting `+` in Search | Not the purpose of `+` | Returned when the server supports RFC 3673 and ACLs permit |
| Modification | Depends on schema/ACLs and policies | Typically server-managed; modifiability depends on type and server |
| Are they secret? | Not by default | Not by default either; **both** can be sensitive |
| Always present? | No; MAY attributes can be absent | No; depends on server, schema, state, and enabled features |

**Do not use “readable or not”, “modifiable or not”, or “name prefix” to classify an attribute.** The standard classification comes from the **attribute type definition in the schema**; permissions and server return behavior are separate concerns.

```mermaid
flowchart TD
    A["LDAP entry with DN and objectClass"] --> B["Attribute types per schema"]
    B --> C["USAGE userApplications\nuser attributes"]
    B --> D["USAGE directoryOperation\ndirectory operation"]
    B --> E["USAGE distributedOperation\ndistributed operation"]
    B --> F["USAGE dSAOperation\nDSA internal"]
    C --> G["Search selection: * or explicit names"]
    D --> H["Search selection: + or explicit names"]
    E --> H
    F --> H
    G --> I["ACL + server capabilities + mapping"]
    H --> I
```

## 2. Schema Basis: What USAGE Does an Attribute Have?

An LDAP schema (per the RFC 4512 model) defines **attribute types**, **object classes**, matching rules, and syntaxes. An attribute type can include clauses such as:

| Clause | Meaning |
| --- | --- |
| `NAME` and OID | Name and identifier of the attribute type |
| `SYNTAX` | Value type, e.g., Directory String, Generalized Time, DN, UUID per relevant definition |
| `EQUALITY` / `ORDERING` / `SUBSTR` | Equality, ordering, and substring comparison rules if declared |
| `SINGLE-VALUE` | Attribute can have at most one value |
| `NO-USER-MODIFICATION` | Clients are not permitted to modify the attribute per schema definition |
| **`USAGE`** | **Usage classification**: `userApplications` or an operational kind |
| `SUP` | Inheritance from another attribute type; inspect related info on the parent type |

**Key point:** if `USAGE` is omitted, the default value is **`userApplications`**. Therefore, an attribute populated automatically by the server is **not necessarily** classified as operational unless the schema states so; conversely, an attribute with `USAGE directoryOperation` is still operational even if its name does not look like a timestamp.

### 2.1. Four USAGE Values

| `USAGE` Value | Category | General Purpose |
| --- | --- | --- |
| `userApplications` | **User** | Data stored in the directory by applications and users |
| `directoryOperation` | **Operational** | Information used by the directory to execute/manage operations |
| `distributedOperation` | **Operational** | Information supporting distributed operations across directory components |
| `dSAOperation` | **Operational** | Operational information internal to a Directory System Agent (DSA) |

This is a **schema-level classification**, not four ACL permissions or four Java annotation types. A typical application mostly sees user attributes and some directory operational attributes; internal or distributed operational attributes may not be readable from the server.

### 2.2. Simplified Attribute Type Description Examples

```text
uid:
    SYNTAX Directory String
    EQUALITY caseIgnoreMatch
    USAGE userApplications  (default if omitted)

modifyTimestamp:
    SYNTAX Generalized Time
    EQUALITY generalizedTimeMatch
    ORDERING generalizedTimeOrderingMatch
    SINGLE-VALUE
    NO-USER-MODIFICATION
    USAGE directoryOperation
```

This is an **explanatory attribute summary**, not verbatim LDAP schema lines to load directly. To verify a real attribute, read `attributeTypes` from the directory's **subschema** and inspect the published OID/`USAGE`/matching rules.

### 2.3. USAGE Differs from NO-USER-MODIFICATION

Two concepts are frequently conflated:

- **`USAGE`** states what purpose the attribute was designed to serve.
- **`NO-USER-MODIFICATION`** states that clients are not permitted to alter the value through ordinary user operations per the schema.

Many server-generated metadata attributes are both operational and marked `NO-USER-MODIFICATION`. Still, never use a single clause to infer that **every operational attribute is unmodifiable in all situations**: some can be modified via special administrative operations or other server mechanisms. An administrative application must not try to edit an attribute merely because the Bind account has permission to read it.

## 3. Operational Attributes Worth Knowing

| Attribute Name | Typical Role | Caution |
| --- | --- | --- |
| `createTimestamp` | Timestamp when the entry was created | Not when the employee joined the company |
| `modifyTimestamp` | Timestamp when the server recorded an entry modification | Not a full history of all edits or a complete CDC cursor |
| `creatorsName` | DN of the identity recorded as creating the entry | May be a service account, not a business approver |
| `modifiersName` | DN of the identity recorded on the last modification | Can be overwritten by provisioning/sync; may be sensitive |
| `entryUUID` | UUID-style entry identifier on servers supporting the standard | Do not substitute directly for AD `objectGUID` as a string type |
| `subschemaSubentry` | DN of the subschema governing the entry | May require explicit request; not a group/user DN |
| `structuralObjectClass` | Info on the entry's structural class on supporting servers | Do not replace `objectClass` by default for classifying all entries |
| `hasSubordinates` | Indicates whether the entry has child entries, if supported | Not proof the caller is allowed to view any children |
| `entryDN` | Entry's DN exposed as an operational attribute on RFC 5020 servers | Not present on every server; DN is already in Search results |

**Do not equate operational metadata with an audit log:** `modifiersName` usually identifies the principal associated with the **last change** per server logic, without per-attribute history, before/after values, business approver, or application-tier context. Full auditing requires a dedicated, tamper-protected audit system.

### 3.1. Operational Attributes Are Not Necessarily Returned by Default

Even when an entry truly has `modifyTimestamp`, a Search requesting only `*` may omit it from the response. The application must **explicitly request** `modifyTimestamp` or **`+`** to retrieve server-permitted operational attributes.

Absence from a response can be caused by:

1. The attribute was not requested.
2. The server does not support or maintain that attribute.
3. ACLs prevent the Bind account from reading it.
4. The directory requires a specific query form or controls.
5. The entry, replica, or schema differs from what you inspected.
6. The Java mapper only projects a subset of attributes or skips missing fields.

Hence, `attrs.get("modifyTimestamp") == null` **does not prove** the entry has never been modified.

## 4. Attribute Selection in Search: *, +, Explicit Names, and 1.1

An LDAP Search includes an **attribute selection** list specifying which attributes the client wants to receive. Important selectors:

| Selector | Meaning | When to use? |
| --- | --- | --- |
| **`*`** | Requests **all permitted user attributes** | Reading ordinary entry data |
| **`+`** | Requests **all operational attributes** per RFC 3673 when supported by server | Inspecting metadata, reviewing server capabilities |
| **`uid`, `cn`, `modifyTimestamp`...** | Requests **named attributes**, regardless of user/operational group | Production applications needing explicit projections |
| **`1.1`** | Special selector requesting **no attributes** when used alone | Checking whether matching entries exist without fetching data |

When no attribute list is provided, standard behavior generally equates to requesting **the user attribute set** (`*`), not all operational metadata. Some CLI tools have differing display defaults, so specify selectors explicitly when verifying behavior.

**`+` grants no new permissions.** It only asks the server to return operational attributes that exist and are authorized for disclosure. A server may not support all `+` semantics or may restrict sensitive attributes individually.

### 4.1. ldapsearch: Comparing Three Projection Styles

Assume an LDAP server using LDAPS with valid certificates and a read-only service account:

```bash
# User attributes only
ldapsearch -LLL -x -H ldaps://directory.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" "*"
```

```bash
# Operational attributes permitted by the server only
ldapsearch -LLL -x -H ldaps://directory.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" "+"
```

```bash
# Only required fields; includes both user and operational
ldapsearch -LLL -x -H ldaps://directory.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" uid cn mail createTimestamp modifyTimestamp entryUUID
```

In `ldapsearch`, attribute selectors come **after the filter**, and `"*"` or `"+"` should be quoted so the shell does not expand special characters. Using `+` does not guarantee every server returns `entryUUID`; if the server does not support an attribute, it will simply be absent.

To retrieve both kinds, pass `"*" "+"` in the same Search:

```bash
ldapsearch -LLL -x -H ldaps://directory.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" "*" "+"
```

This is convenient for **diagnostics in test environments**. In production applications, prefer **listing explicit attribute names** to reduce payload size, mapping overhead, and risk of exposing internal metadata.

### 4.2. Filter and Attribute Projection Are Independent

Example:

```text
Base:    ou=people,dc=example,dc=org
Scope:   SUBTREE
Filter:  (&(objectClass=inetOrgPerson)(uid=lan))
Attrs:   uid,cn,mail,modifyTimestamp
```

`Filter` determines which entries match (within base/scope, schema, and ACLs). `Attrs` specifies which attributes are requested for **the matched entries**. Adding `modifyTimestamp` to the projection **does not** cause Search to filter by timestamp or search other OUs.

## 5. How to Check an Attribute Type's Classification from Subschema

When unsure how `memberOf`, `entryUUID`, or a vendor-added attribute is classified, **do not guess from its name**. Check the directory's schema.

Procedure:

1. Identify a **real entry** using the attribute you want to inspect.
2. Request the entry's `subschemaSubentry` attribute, if published by the directory.
3. Use the returned subschema DN to read `attributeTypes`.
4. Locate the attribute type definition by `NAME` or OID; inspect `USAGE`, `NO-USER-MODIFICATION`, `SYNTAX`, matching rules, and `SUP`.
5. If `USAGE` is omitted, per standard it defaults to **`userApplications`**; check vendor-specific extensions or documentation if applicable.
6. Test Search with `*`, `+`, and explicit names using the **same Bind identity** to separate schema behavior from ACLs and projection.

### 5.1. Querying an Entry's subschemaSubentry

```bash
ldapsearch -LLL -x -H ldaps://directory.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" subschemaSubentry
```

If you receive:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
subschemaSubentry: cn=subschema
```

then **for this sample directory** you use `cn=subschema` as the DN to look up the schema:

```bash
ldapsearch -LLL -x -H ldaps://directory.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "cn=subschema" -s base \
  "(objectClass=*)" attributeTypes
```

`cn=subschema` **is not the default subschema path on every LDAP server**. Subschema entry names, access levels, schema formatting, and LDAP read support vary across products. `attributeTypes` holds many definitions and can be very large; never load the entire list inside an end-user web request just to check one detail.

### 5.2. Do Not Confuse Subschema with the Root DSE

The **Root DSE** is the special entry at the empty DN `""` typically containing server metadata such as `namingContexts`, `supportedControl`, `supportedExtension`, or `subschemaSubentry` if published. The **subschema entry** is where `attributeTypes` and `objectClasses` definitions can be read.

```bash
ldapsearch -LLL -x -H ldaps://directory.example.org:636 \
  -b "" -s base "(objectClass=*)" \
  namingContexts subschemaSubentry supportedLDAPVersion
```

Depending on the server's Root DSE disclosure policy, this command may run before binding; if the environment requires authentication, use an appropriate account. Do not assume the Root DSE, subschema, and an employee entry share the **same** attributes, permissions, or projection behavior.

## 6. JNDI: Requesting Operational Attributes in SearchControls

JNDI provides `DirContext`, `SearchControls`, `Attributes`, and `NamingEnumeration` for working with LDAP. `SearchControls.setReturningAttributes(...)` lets clients list the attributes they wish to receive.

Example reading an entry by DN, explicitly requesting both user data and operational metadata:

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.NamingEnumeration;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class JndiOperationalAttributeReader {
    public void readPerson(String bindDn, String password)
            throws Exception {
        Hashtable<String, Object> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY,
            "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL,
            "ldaps://directory.example.org:636");
        env.put(Context.SECURITY_AUTHENTICATION, "simple");
        env.put(Context.SECURITY_PRINCIPAL, bindDn);
        env.put(Context.SECURITY_CREDENTIALS, password);
        env.put("com.sun.jndi.ldap.connect.timeout", "2000");
        env.put("com.sun.jndi.ldap.read.timeout", "4000");

        DirContext context = new InitialDirContext(env);
        try {
            SearchControls controls = new SearchControls();
            controls.setSearchScope(SearchControls.OBJECT_SCOPE);
            controls.setReturningAttributes(new String[]{
                "uid", "cn", "mail", "createTimestamp",
                "modifyTimestamp", "entryUUID"
            });

            NamingEnumeration<SearchResult> entries = context.search(
                "uid=lan,ou=people,dc=example,dc=org",
                "(objectClass=*)",
                controls
            );
            try {
                while (entries.hasMore()) {
                    SearchResult result = entries.next();
                    Attributes attrs = result.getAttributes();

                    Attribute uid = attrs.get("uid");
                    Attribute changed = attrs.get("modifyTimestamp");

                    String uidValue = uid == null ? null :
                        String.valueOf(uid.get());
                    String changedAt = changed == null ? null :
                        String.valueOf(changed.get());

                    // Map into appropriate DTO/business logic.
                    // A null changedAt does NOT prove the entry was never modified.
                }
            } finally {
                entries.close();
            }
        } finally {
            context.close();
        }
    }
}
```

Key notes:

- Passwords **are supplied** from a secure secret source, never hardcoded or logged.
- `SearchControls.OBJECT_SCOPE` reads only the specified entry; `(objectClass=*)` is an entry-matching filter, **not** an instruction to return all attribute kinds.
- `setReturningAttributes(...)` requests **explicit names**, independent of the default `*` set.
- `Attributes.get("modifyTimestamp")` may be `null` due to server support, ACLs, metadata, or projection—avoid throwing `NullPointerException`.
- If an attribute has multiple values, `get()` retrieves only **one**; use `getAll()` or an appropriate mapper when the schema allows multiple values.
- Close `NamingEnumeration` and `DirContext` cleanly; in typical Spring applications, prefer `LdapTemplate` for context lifecycle management.
- Attributes returned in binary form (such as AD `objectGUID`) must be handled as `byte[]`, never via `String.valueOf(byteArray)` to construct IDs.

**Do not drop down to raw JNDI solely to fetch timestamps when `LdapTemplate` can perform the corresponding Search.** The JNDI example illustrates protocol boundaries and why explicit attribute requests matter.

## 7. Spring LDAP: Using LdapTemplate Projection to Fetch Metadata

In Spring Boot, the LDAP source configuration might look like:

```yaml
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

Here `spring.ldap.urls` is the endpoint; `spring.ldap.base` defines the **base DN of `ContextSource`**; `username` is the Bind identity used for data queries. With `ContextSource.base=dc=example,dc=org`, the relative base `ou=people` resolves to `ou=people,dc=example,dc=org`. LDAPS must verify CA/hostname; never disable TLS validation to bypass metadata access errors.

### 7.1. LdapQueryBuilder with Explicit attributes(...)

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class EmployeeMetadataLookup {
    private final LdapTemplate ldapTemplate;

    public EmployeeMetadataLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record EntryMetadata(
        String uid,
        String commonName,
        String createdAtRaw,
        String modifiedAtRaw,
        String entryUuid,
        String creatorDn,
        String modifierDn
    ) {}

    public List<EntryMetadata> findByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .countLimit(10)
            .timeLimit(3_000)
            .attributes(
                "uid", "cn", "createTimestamp", "modifyTimestamp",
                "entryUUID", "creatorsName", "modifiersName")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        return ldapTemplate.search(query,
            (AttributesMapper<EntryMetadata>) attrs ->
                new EntryMetadata(
                    first(attrs, "uid"),
                    first(attrs, "cn"),
                    first(attrs, "createTimestamp"),
                    first(attrs, "modifyTimestamp"),
                    first(attrs, "entryUUID"),
                    first(attrs, "creatorsName"),
                    first(attrs, "modifiersName"))
        );
    }

    private static String first(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null || attribute.size() == 0
            ? null : String.valueOf(attribute.get());
    }
}
```

`LdapQueryBuilder` constructs the `uid` condition safely: input values are escaped per LDAP filter rules instead of concatenating `"(uid=" + uid + ")"`. Attribute names are **constants controlled by the adapter**; never let an HTTP client pass an arbitrary attribute list without an allowlist.

What this example **does not guarantee**:

- Every server has `entryUUID`, `creatorsName`, or `modifiersName`.
- Timestamp `String` values are automatically parsed into `Instant`; they are raw values requiring LDAP Generalized Time parsing.
- Search results are complete if `countLimit(10)` or `timeLimit(3000)` is hit.
- The caller is permitted to view all metadata; ACLs may hide certain fields.
- `cn` or `uid` is globally unique across the directory; multiple OUs/naming contexts can create duplicates.

For an admin screen, a **bounded projection** is far better than blindly requesting `*` and `+`: read only the metadata required by an approved feature.

### 7.2. When All Operational Attributes Are Needed for Diagnostics

A diagnostic adapter can set returning attributes to `{"*","+"}` via an API that accepts attribute selection. However, results depend on:

1. Whether the server supports `+` per RFC 3673.
2. The Bind principal's ACLs.
3. The entry type and corresponding schema.
4. Which attributes the server actually maintains.

Never turn such a diagnostic command into a “dump all user metadata” endpoint. Operational attributes can expose admin service account DNs, sync states, or sensitive organizational details.

## 8. Spring Data LDAP: What Limits Do @Entry, @Attribute, and Repositories Have?

Spring Data LDAP provides the repository model and entry-to-Java-object mapping. Example entity containing business data:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.data.ldap.repository.LdapRepository;
import java.util.List;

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

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {}
    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
    public String getEmail() { return email; }
}

interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
```

Three distinct roles:

- **`@Entry`** specifies the entity's objectClasses and base; it does not describe LDAP permissions or operational metadata.
- **`@Id Name dn`** is the **entry's DN in the mapping context**, not `entryUUID`, and does not make the DN an immutable identifier.
- **`@Attribute`** maps an attribute name to a property; it **does not alter `USAGE`, matching rules, or ACLs** of the attribute type in the schema.

`personRepository.findByUid("lan")` primarily serves employee entity lookups. Do not assume every repository implementation automatically requests all operational attributes. An attribute can only be mapped if the server actually returns it and the ODM mechanism in your library version supports mapping it appropriately.

### 8.1. Should You Add @Attribute(name="modifyTimestamp") to an Entity?

This can be useful on a **read model** if your current ODM version fetches and maps the operational attribute properly. Keep in mind:

- An entity also used with `save` may mislead developers into thinking `modifyTimestamp` is an updatable field.
- Some repository operations may retrieve attributes differently from a Search with an explicit projection.
- Operational values may be absent, client-immutable, or binary/custom-typed.
- Adding the annotation does not force the server to return an operational attribute hidden by ACLs.

**Design recommendation:** keep CRUD entities focused on user attributes with clear write permissions; create a **read-only adapter using `LdapTemplate`** to fetch audit metadata and return a separate DTO. If a project requires mapping operational fields directly, verify read/write behavior via integration tests on the exact library version.

### 8.2. Repository + Metadata Adapter in a Service

```mermaid
flowchart LR
    API["Employee API"] --> S["Application Service"]
    S --> R["PersonRepository\nuid, cn, mail"]
    S --> M["EmployeeMetadataLookup\ncreateTimestamp, entryUUID, ..."]
    R --> L[("LDAP Directory")]
    M --> L
    S --> DTO["Employee DTO + authorized metadata"]
```

When merely displaying profiles, the service can use the repository. When an auditor requests “last modified time,” the service invokes the metadata adapter under the proper Bind/ACL policies, **never returning raw LDAP attributes** directly to HTTP clients.

A business synchronization flow between two data sources should also decide which metadata is **informational only** and which is actually strong enough to serve as a checkpoint or reconciliation key.

## 9. DN, entryUUID, and objectGUID: How Do They Differ?

Another misconception is treating DNs and server-supplied identifiers as different spellings of the same ID.

| Attribute/Concept | Example | Meaning |
| --- | --- | --- |
| **DN** | `uid=lan,ou=people,dc=example,dc=org` | Entry's name/position in the DIT; **can change** after Modify DN |
| **`entryUUID`** | `91c1a756-...` | Entry identifier on servers implementing the entryUUID spec; typically stable across renames where supported |
| **AD `objectGUID`** | Binary GUID | AD-specific identifier, **not** an interchangeable string `entryUUID` |
| **`uid`** | `lan` | Login/application attribute; may collide across namespaces or change by workflow |
| **`uidNumber`** | `11001` | POSIX user ID; neither a DN nor a UUID |

On directories supporting `entryUUID` (RFC 4530), applications can use it as a more stable reference key than a DN for certain sync flows. However:

1. Verify whether the server actually provides the attribute.
2. Confirm stability across renames, moves, and replication in your topology.
3. Define behavior for **delete-and-recreate**: even if the DN or `uid` matches, it may be a different entry.
4. When targeting Active Directory, do not treat `objectGUID` as an already-formatted UUID string; LDAP clients may return `byte[]` requiring AD-specific decoding.
5. Never use UUID/GUID as proof of authorization; an identifier grants neither read nor write permissions.

**Spring Data LDAP's `@Id` is the DN**, not automatically `entryUUID`. To use an ID stable across moves, design a separate field/read model and handle mapping, missing data, and uniqueness scope.

## 10. createTimestamp and modifyTimestamp: Understanding Timestamps Correctly

Values such as:

```text
createTimestamp: 20260112083015Z
modifyTimestamp: 20260819114530Z
```

typically use **Generalized Time** per LDAP schema, with trailing `Z` denoting UTC. Some servers may include fractional seconds or offsets per supported syntax. Never treat every Generalized Time as a `long` or call `LocalDateTime.parse(...)` with an arbitrary ISO format.

### 10.1. Finding Entries Modified After a Timestamp

Example Search using an operational attribute with an appropriate matching rule:

```text
(&(objectClass=inetOrgPerson)(modifyTimestamp>=20260101000000Z))
```

With the OpenLDAP CLI:

```bash
ldapsearch -LLL -x -H ldaps://directory.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(modifyTimestamp>=20260101000000Z))" \
  dn uid modifyTimestamp
```

**Filtering on an operational attribute does not mean the server supports or efficiently indexes it.** Verify `ORDERING` in the schema such as `generalizedTimeOrderingMatch`, ACLs, base/scope, and server implementation. `modifyTimestamp` is not guaranteed to record every permission state, external metadata, or every replication event.

### 10.2. Why Is modifyTimestamp Insufficient as a CDC Mechanism?

A sync job using “last run up to timestamp T, next run query `modifyTimestamp>=T`” can miss or duplicate entries:

- Multiple entries can be modified at the **same timestamp** within the same clock resolution.
- An entry may change its DN to another OU or be **deleted**, so querying current entries by timestamp returns no tombstone.
- Data can change during paging; a stable snapshot is not guaranteed by default.
- Different replicas experience replication lag.
- The server may enforce size/time limits, return referrals, or return partial results.
- Clocks, timestamp semantics, and replacement attributes can vary by vendor.

For reliable CDC, consider directory-supported change synchronization mechanisms (e.g., LDAP Sync, AD-specific DirSync, or an appropriate change log), disciplined checkpoints, deletion detection, and reconciliation. `modifyTimestamp` can be useful for **candidate filtering**, but it does not replace a complete synchronization protocol.

### 10.3. creatorsName and modifiersName Are Not Business Identities

Suppose an HR user asks the application to update an email, and the LDAP Bind runs under `uid=hr-writer,ou=services,...`. The server may record:

```text
modifiersName: uid=hr-writer,ou=services,dc=example,dc=org
```

This value **does not prove which HR user approved** the change. Business auditing requires logs linking the authenticated HTTP caller, approved request, LDAP operation, and outcome, protected against tampering per policy.

## 11. Computed/Vendor-Specific Attributes Are Not Standard Operational Attributes by Default

LDAP servers implement varying extended, virtual, or computed attributes. Two commonly confused examples:

### 11.1. memberOf

`memberOf` may be computed or maintained from group membership (`member`) by the directory or a plugin/overlay. However:

- Not every LDAP server has `memberOf`.
- The attribute may represent **direct membership** only, without automatically expanding all nested groups.
- Some directories require an explicit request or classify it as an operational/computed attribute; other servers classify or return it differently.
- POSIX `memberUid` stores login names and primary groups via `gidNumber`, which does not always have a `memberOf` backlink.
- Even when `memberOf` is read successfully, it **is not** the entirety of application permissions.

Therefore, **do not label `memberOf` as operational on every directory** merely because it is often server-computed. Check the schema definition and actual server implementation.

### 11.2. OpenLDAP and Active Directory Fields

OpenLDAP can expose `entryUUID`, `entryCSN`, and sync-related fields depending on configuration. Active Directory can expose `objectGUID`, `whenCreated`, `whenChanged`, `uSNChanged`, and other system attributes.

**Do not infer attribute kind from its name:** `whenChanged` being updated by the server does not prove it shares the same `USAGE`, binary property, or projection semantics as `modifyTimestamp` in another schema. Never substitute `uSNChanged` for `entryCSN` in checkpoints without inspecting topology and monotonicity semantics.

| Need | Safe Approach |
| --- | --- |
| Obtain a stable entry ID | Choose `entryUUID`/`objectGUID` per actual server; decode per proper syntax |
| View last modification time | Pick the server-supported timestamp attribute; understand timezone and update rules |
| Query membership | Check `member`, `memberUid`, `memberOf`, and nested groups per schema |
| Track changes | Use a vendor-supported sync/changelog mechanism; handle deletes and replication |
| Know who acted | Combine LDAP metadata with application/server audit logs rather than relying only on `modifiersName` |

## 12. CRUD: Operational Attributes Are Usually Not Client-Writable Fields

An application wants to update an employee's email:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
changetype: modify
replace: mail
mail: lan.new@example.org
```

This is a Modify on a **user attribute** (if schema and ACLs permit). Afterward, the server **may update** `modifyTimestamp` and `modifiersName` according to its policies.

Conversely, never send:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
changetype: modify
replace: modifyTimestamp
modifyTimestamp: 20990101000000Z
```

expecting the application service to “override the last modified time.” This attribute typically carries `NO-USER-MODIFICATION` or an equivalent protection rule. The server can reject Modify even when the Bind account can read the attribute.

### 12.1. Distinguishing Schema, ACL, and Operation Errors

| Symptom | Possible Cause Group | What to Check |
| --- | --- | --- |
| Search does not return `modifyTimestamp` | Operational attr not requested, ACL, unsupported by server | Projection, `+`, explicit name, and schema |
| Modifying `modifyTimestamp` is rejected | `NO-USER-MODIFICATION`, ACL, server policy | Are you trying to write server-managed metadata? |
| LDAP code **16 `noSuchAttribute`** | Target attribute/value not present in the operation | DN, Modify/Compare operation, and current data |
| LDAP code **17 `undefinedAttributeType`** | Server does not recognize the attribute type name | Read subschema and verify version/server |
| LDAP code **21 `invalidAttributeSyntax`** | Value violates syntax | Generalized Time, binary, DN, Integer, etc. |
| LDAP code **50 `insufficientAccessRights`** | Bind account lacks permission for the operation | ACLs for the exact DN/attribute/operation |
| LDAP code **53 `unwillingToPerform`** | Server refuses due to policy or state | Server logs/audit, administrative rules, and operation type |
| LDAP code **65 `objectClassViolation`** | Entry or attribute violates schema/objectClass | MUST/MAY and structural/auxiliary kind |
| Search returns `0 success` with 0 entries | No matching entries within permitted scope | Base/scope/filter; do not blame metadata error |
| Timeout/TLS error before response | Client received no LDAP result code | Do not assign arbitrary LDAP codes to network errors |

Do not treat every operational attribute Modify error as “just grant higher ACLs.” If an attribute **is not meant for client writes**, granting global admin rights fixes the wrong problem and creates a security hole.

### 12.2. Separating Read Models and Write Models

A practical design:

```text
EmployeeWriteCommand:
    uid, mail
    -> validate + authorization
    -> LdapTemplate.modifyAttributes(mail) or appropriate repository

EmployeeMetadataRead:
    entryUUID, createTimestamp, modifyTimestamp
    -> Search with explicit projection
    -> Read-only DTO allowed to be exposed
```

Never let HTTP JSON accept arbitrary `modifyTimestamp` or `creatorsName` values and map them back into an entity `save`. If an API displays an update date to users, rename the DTO field to a clear business term like `directoryLastModifiedAt` rather than claiming it is a complete change history.

## 13. Security and Privacy When Reading Operational Attributes

An attribute being operational does not make it “safe to expose.” `creatorsName`, `modifiersName`, or other operational metadata can reveal:

- DNs of administrative service accounts, automation, or sync agents.
- Internal OU branches and organizational models.
- When an account was created, modified, or disabled per deployment patterns.
- Identifiers used to correlate users across services.
- Topology or replication details external clients have no need to know.

Principles:

1. **Mandatory TLS:** use LDAPS or StartTLS with verified CA/hostname before simple Bind; never fall back to unencrypted connections.
2. **Least privilege:** profile-reading accounts do not automatically need permission to read all operational metadata. Grant ACLs per use case.
3. **Minimal projection:** prefer explicit attribute names; never expose `*`/`+` from general-purpose endpoints.
4. **API-tier authorization:** only authorized users may view administrative metadata; LDAP ACLs and Spring Security authorization are two separate control layers.
5. **Respect data boundaries:** services may only read approved branches/OUs/tenants; never let callers supply arbitrary base DNs.
6. **Prevent filter injection:** use `LdapQueryBuilder`/filter builders; filter escaping differs from DN escaping—never concatenate raw filters.
7. **Do not log secrets or sensitive metadata:** passwords, raw DNs, full filters, and user identifiers must not be used as high-cardinality metric labels.
8. **Do not infer permissions from metadata:** `creatorsName`, `modifiersName`, and `memberOf` do not replace role/ACL checks.

### 13.1. Metadata in Logs and Metrics

An operational log entry might record:

```json
{
  "operation": "ldap_search",
  "resource_kind": "person",
  "endpoint_id": "directory-primary",
  "requested_attribute_class": "user_plus_selected_operational",
  "outcome": "success",
  "entry_count": 1,
  "duration_ms": 24
}
```

Do not put raw `entryUUID`, `uid`, `creatorsName`, or `modifyTimestamp` of individual employees into metric tags. If auditing must record entry-related identities, use a dedicated audit store with access controls, retention limits, and a clear data-processing purpose.

## 14. Common Misconceptions

### 14.1. “Not seeing modifyTimestamp in findByUid means the entry lacks it”

No. The default query/mapper may not have requested operational attributes, or ACLs/implementation may withhold it. Use a Search with explicit projection and compare against `ldapsearch ... "+"` and the schema.

### 14.2. “Using * retrieves everything”

No. `*` selects user attributes, whereas `+` is standardized to select operational attributes on supporting servers. To request both, pass `"*" "+"`; ACLs and actual attribute existence still apply.

### 14.3. “Any server-populated attribute is always operational”

Not necessarily. Classification follows `USAGE` in the schema, not merely whether the client or server populates the value. Some vendor-specific/computed attributes have different return mechanisms.

### 14.4. “Operational means anyone with read access can also update it”

No. Many attributes carry `NO-USER-MODIFICATION` or directory policy protections, and ACLs are always evaluated separately. Being able to read a timestamp does not mean you can overwrite it.

### 14.5. “memberOf is always operational and contains every nested group”

No. The classification and maintenance of `memberOf` depend on the server/plugin; values may reflect direct membership only, excluding primary POSIX groups or nested groups. Never automatically map every `memberOf` to `ROLE_ADMIN`.

### 14.6. “entryUUID always exists and is identical to objectGUID”

No. `entryUUID` per LDAP extension and AD `objectGUID` differ in encoding and availability; verify the server and decode properly.

### 14.7. “modifyTimestamp guarantees sync never misses anything”

No. It does not fully represent entry deletions, changes during paging, replication lag, or full CDC semantics. You need checkpoints, tombstones/changelogs, or a suitable sync protocol when consistency is required.

### 14.8. “Adding @Attribute to an entity makes the server return that field”

No. `@Attribute` is Java-side mapping metadata; it does not grant ACLs, alter the schema, or guarantee projection across every repository method or server feature. Test against a real LDAP server and build an explicit read adapter when needed.

## 15. Testing Against a Directory With a Real Schema

To verify the differences, prepare a test directory with:

```text
dc=example,dc=org
└── ou=people
    ├── uid=lan   (inetOrgPerson, cn, sn, mail)
    ├── uid=nam   (inetOrgPerson, cn, sn)
    └── uid=mai   (inetOrgPerson, cn, sn, mail)

Test accounts:
    directory-reader: reads user attributes
    metadata-reader:  permitted to read certain operational attrs when supported by server
    directory-writer: Modifies mail within the permitted branch
```

If the test directory only has one admin account, it will be hard to distinguish **missing projection** from **restricted ACLs**. Test using accounts resembling real deployments with separated permissions.

| Test Case | Action | Expected Verification |
| --- | --- | --- |
| Default Search | `ldapsearch` without listing attribute selection | Receives default user attributes per server; no metadata by default |
| User selector | Search `"*"` | Returns `uid`, `cn`, `mail` when present/permitted |
| Operational selector | Search `"+"` | Returns operational attrs supported by server and readable by account |
| Combined | Search `"*" "+"` | Returns both permitted sets; do not assume all vendor fields appear |
| Explicit projection | Search `uid cn modifyTimestamp` | Returns requested fields permitted by server |
| No attributes | Search `1.1` only | Matching entry is found without downloading attribute lists |
| Schema usage | Read `attributeTypes` from subschema | `USAGE` and `NO-USER-MODIFICATION` match schema |
| Restricted ACL reader | Account reading only user attrs | Do not treat hidden metadata as nonexistent entry |
| JNDI SearchControls | Request `modifyTimestamp` explicitly | Mapper handles null/valid values properly |
| LdapTemplate projection | `findByUid` with `.attributes(...)` | Returns user + metadata DTO per server capability |
| Default repository | `PersonRepository.findByUid` | Returns user data properly; do not assume full metadata |
| Modify mail | Writer updates `mail` in test OU | Succeeds if ACL/schema permits; inspect metadata afterward |
| Modify operational | Attempt changing `modifyTimestamp` **in test only** | Server rejects per schema/policy; do not bypass |
| Rename/move entry | Change DN via permitted Modify DN | DN changes; check whether server-managed ID stays stable |
| Delete/recreate same DN | Delete test entry and create a new entry at same DN | Distinguish new entry by ID when supported |
| AD binary metadata | Query `objectGUID` on test AD | Map `byte[]` and decode properly, without `String.valueOf` |
| Time filtering | Query `modifyTimestamp>=...` | Verify matching rules, UTC, ACLs, indexes, and boundary results |
| Partial Search | Trigger size/time limit/referral | Do not treat incomplete list as complete data |
| TLS error | Invalid CA/hostname | Connection rejected; no downgrade |
| Audit separation | Email edit request via API | LDAP `modifiersName` and business audit log remain distinct |

**Unit tests** can check DTO mapping, Generalized Time parsing, and behavior when metadata is absent. However, mocked repositories do not prove the server has `entryUUID`, `USAGE` classification, `+` handling, or proper ACLs. **Integration tests** must use a directory with schema and permissions matching the deployment environment and cross-check data received through JNDI/Spring LDAP.

### 15.1. A Minimal Control Test

1. Read the same entry using the reader account with Search `*` only.
2. Read the same DN again with the same account requesting `modifyTimestamp` explicitly.
3. Read again with another account having metadata permissions (if policy allows).
4. Compare values and returned attribute counts; if they differ, determine whether **projection or ACL** caused the difference.
5. Read the subschema to verify `USAGE`; never infer attribute kind from the output of a single Search.
6. Update `mail` on a **test entry** under the writer account, re-read `modifyTimestamp`/`modifiersName`, and note server semantics.

Use only test records or an authorized environment. `ldapmodify` commands and `save` APIs genuinely mutate the directory; never write to production just to prove metadata updates.

## 16. Implementation Checklist

1. **Identify attribute types** from the schema, not merely from names or Java types.
2. **Read `USAGE`:** `userApplications` is a user attribute (default); the other three values are operational.
3. **Distinguish `NO-USER-MODIFICATION` from ACLs:** readability does not imply modifiability.
4. **Use proper projections:** `*` for user attrs, `+` for operational attrs on supporting servers, explicit names for production APIs.
5. **Choose clear base/scope:** entry DN, Search scope, and Bind permissions must fit the use case.
6. **Separate CRUD entities from metadata DTOs:** repositories for business data, `LdapTemplate` for reading metadata as needed.
7. **Do not treat DN as an immutable ID:** verify `entryUUID`/`objectGUID` when tracking across moves.
8. **Do not rely on timestamps as sole CDC:** handle DN renames, deletes, replication, paging, and checkpoints.
9. **Do not infer permissions from `memberOf` or modifiersName:** application authorization and LDAP ACLs are always independent.
10. **Protect connections and secrets:** verified LDAPS/StartTLS, with credentials excluded from code and logs.
11. **Limit returned data:** never expose `*`/`+` over HTTP without a business justification.
12. **Test against a real server:** schema `USAGE`, projection, ACLs, mapping, Modify errors, and vendor differences.

## 17. Self-Check Questions

1. **How is an operational attribute identified?** By `USAGE` in the schema's attribute type definition, not merely by name or modifiability.
2. **If `USAGE` is omitted, what is the default?** `userApplications`, meaning a user attribute.
3. **What are the three operational USAGE values?** `directoryOperation`, `distributedOperation`, and `dSAOperation`.
4. **Is `NO-USER-MODIFICATION` synonymous with `USAGE directoryOperation`?** No. One restricts modification; the other classifies purpose.
5. **How do `*` and `+` differ?** `*` selects user attributes; `+` selects operational attributes when supported by the server.
6. **Can `modifyTimestamp` be requested by explicit name without `+`?** Yes, if the server permits it and the attribute exists.
7. **What is `1.1` used for?** Requesting no attributes when used alone, suitable for checking whether matching entries exist.
8. **Why might `attrs.get("modifyTimestamp")` be null?** Due to projection, ACLs, schema, server support, or missing data—not necessarily because the entry was never edited.
9. **Does `@Attribute(name="createTimestamp")` grant read/write access by itself?** No. It only describes Java-side mapping.
10. **How do DN and `entryUUID` differ?** DN is a mutable name/location; entryUUID is a server-managed identifier when supported.
11. **Can AD `objectGUID` be converted directly via `String.valueOf(byte[])`?** No. It must be decoded according to the binary GUID format.
12. **Does `modifiersName` prove which HR user clicked the edit profile button?** No. It may be the DN of the service account performing the Bind.
13. **Is `modifyTimestamp` enough to detect all entry deletions and changes for a CDC job?** No. An appropriate synchronization and reconciliation mechanism is needed.
14. **Is `memberOf` always an operational attribute?** You cannot assume so; check the schema and server/plugin.
15. **Why should you avoid modifying `modifyTimestamp`?** It is typically server-managed metadata, may carry `NO-USER-MODIFICATION`, and will be rejected by policy.
16. **What should you do to check an attribute's `USAGE`?** Read `subschemaSubentry`, look up `attributeTypes`, and inspect the definition on that specific directory.

**Takeaway:** **User** and **operational** attributes in LDAP are distinguished by **schema `USAGE`**. `userApplications` represents application data; `directoryOperation`, `distributedOperation`, and `dSAOperation` are operational categories. `*` generally selects user attributes, `+` selects operational attributes on supporting servers, and explicit names let applications fetch exactly the required metadata. With Spring Data LDAP and `LdapTemplate`, separate CRUD data from read-only metadata, never treat DNs/timestamps/backlinks as absolute audit proof or permissions, and always verify schema, ACLs, TLS, and actual server behavior before relying on operational attributes in business logic.
