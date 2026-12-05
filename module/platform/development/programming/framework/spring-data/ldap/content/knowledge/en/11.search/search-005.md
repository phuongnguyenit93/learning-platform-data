# Reading Operational Attributes and Checking Server Permissions

## 1. The Problem: Why Can I Find a User but Not See Metadata?

In **Spring Data LDAP**, an application accesses an LDAP directory service via `LdapRepository`, maps entries to Java objects with ODM, or uses `LdapTemplate` to query directly. Learners often find attributes such as `uid`, `cn`, `sn`, and `mail`, yet do not see creation time, modification time, who modified the entry, or the entry identifier.

For example, a user record has:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
```

On some directories, the server also maintains metadata such as `createTimestamp`, `modifyTimestamp`, `creatorsName`, `modifiersName`, or `entryUUID`. These fields are typically **operational attributes**, which are not returned through the same default mechanism as ordinary application attributes.

However, requesting metadata successfully **does not mean** the application account is allowed to view every attribute. The LDAP server decides actual access based on the **bind identity**, subtree, attribute, operation, and system-specific policies. This lesson focuses on two related skills:

1. **Requesting and reading operational attributes properly** via LDAP Search, `LdapTemplate`, and Java APIs.
2. **Verifying server permissions with evidence**, without confusing hidden data for nonexistent data or turning permission errors into empty results.

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish **user attributes** from **operational attributes**, along with the effect of `*`, `+`, and explicit attribute name lists.
- Read operational metadata using `ldapsearch`, `LdapTemplate`/`LdapQueryBuilder`, and JNDI `SearchControls`.
- Understand the role of Root DSE and how to check `+` support without inferring that a server has granted read permission.
- Verify the active bind account and distinguish **search**, **compare**, **read**, and **write** permissions under LDAP server policies.
- Design **allow** and **deny** tests on a test directory with safe DNs, filters, and connections.
- Diagnose empty results, omitted attributes, wrong base DNs, schema/ACL errors, or connection failures.

## 2. Regular Attributes vs. Operational Attributes

An LDAP entry consists of attribute name pairs and one or more values. Attribute classification depends on the schema definition, **not** on whether a name looks like metadata.

| Category | Examples | Purpose | Key notes |
| --- | --- | --- | --- |
| **User attributes** | `uid`, `cn`, `sn`, `mail`, `telephoneNumber` | User/application data. | Typically requested when no attribute list is specified. |
| **Operational attributes** | `createTimestamp`, `modifyTimestamp` | When the server created or modified the entry. | Usually must be requested explicitly by name or via `+`. |
| **Operational attributes** | `creatorsName`, `modifiersName` | Identity DN associated with creation/modification. | May be hidden by ACLs or absent on some implementations. |
| **Operational attributes** | `entryUUID` | Entry identifier under a server-supported LDAP mechanism. | Do not assume it is identical to Active Directory's `objectGUID`. |
| **Operational attributes** | `structuralObjectClass`, `subschemaSubentry`, `hasSubordinates` | Structural/schema metadata or tree state. | Support and read permissions depend on the server. |
| **Directory-specific attributes** | `whenCreated`, `whenChanged`, `objectGUID`, `uSNChanged` | Common information in certain directories, especially Active Directory. | Do not assume they all fall under the same `operational` category across every schema. |

`createTimestamp` and `modifyTimestamp` typically use **Generalized Time** format such as `20261126100530Z`. Do not assume they are `LocalDateTime`, and do not strip the timezone designator; your parser must follow the actual format and variants returned by the server.

### 2.1. Not all metadata can be modified

Attributes **automatically maintained** by the directory are usually restricted or cannot be written directly by clients, even when the application can read them. Do not use `LdapTemplate.modifyAttributes` to "edit" `createTimestamp` or `entryUUID`; the server returning an error is expected behavior under the data model. Having read permission does not automatically grant write permission either.

Conversely, `description`, though sometimes used for operational notes, is a user attribute in many schemas. Check the schema and server documentation instead of classifying by name.

### 2.2. Metadata is not a complete audit log

`modifiersName` and `modifyTimestamp` reflect information about **the change recorded by the server under its contract**, not a full history of who changed what, when, and with before/after values. If every request binds using a shared **service account**, `modifiersName` may reflect the service account rather than the HTTP user who requested the action.

For full auditing, you need a dedicated server/application audit mechanism with appropriate retention and data protection policies.

## 3. Selecting Returning Attributes in LDAP Search

Per LDAPv3 and RFC 3673, the `attributes` list in a SearchRequest has specific semantics:

| Request style | Meaning | What must not be assumed |
| --- | --- | --- |
| No attributes specified | Per LDAPv3, requests **all user attributes**. | Does not mean requesting all operational attributes. |
| `*` | Requests all **user attributes**. | Does not substitute for `+`. |
| `+` | Requests **operational attributes** when the server supports RFC 3673. | Does not guarantee all are returned if ACLs or other limits apply. |
| `*` and `+` | Requests both user and operational attributes. | Does not bypass access control policies. |
| `uid`, `cn`, `createTimestamp` | Requests only the listed attribute names. | The server may omit attributes that are absent or not permitted to read. |
| `1.1` used alone | Requests **no attributes** (receiving only the entry/DN and search result). | Not an attribute named `1.1`. |

A subtle detail from **RFC 3673**: a server may not support `+`, or certain expensive operational attributes may only be returned **when requested explicitly by name**, even when `+` is present. Moreover, **read permissions** still apply; not seeing metadata is not enough to conclude an attribute does not exist.

### 3.1. Comparing four queries

Suppose user `uid=linh` exists:

```bash
# Only user attributes:
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=linh,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" "*"

# Request operational attributes only:
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=linh,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" "+"

# Request both groups:
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=linh,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" "*" "+"

# Focus on specific metadata attribute names:
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=linh,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" uid cn createTimestamp modifyTimestamp entryUUID
```

In this example:

- `-x` requests simple authentication; `-D` specifies the **bind DN**; `-W` prompts for the secret interactively, avoiding placing secrets directly on the command line.
- `-b` specifies the **full DN** because `ldapsearch` queries the server directly.
- `-s base` inspects only that single entry without scanning the subtree.
- Quotes around `*`/`+` prevent the shell from expanding special characters.
- A real server may not return every attribute shown in the example, even when the query is valid.

Do not run these commands with an administrative account against a production directory just to "see all metadata." Test first with a bind account scoped to the permissions the application needs.

## 4. Distinguishing Missing Attributes from Permission Errors

When a mapper receives `Attributes attrs`, if `attrs.get("modifyTimestamp") == null`, there are **several possibilities**:

1. The queried entry does not have that attribute.
2. The client did not request that attribute, for example requesting only `*`.
3. The server does not support the attribute name or the requested `+` mechanism.
4. The attribute exists, but an ACL blocks reading and the server chooses **not to return it**.
5. The query targeted the wrong DN, OU, or server, so it is inspecting a different entry.
6. Mapping/returning-attributes filtered out the data before reaching the mapper.

`null` alone cannot distinguish among these possibilities. **Structured verification is needed**, checking the DN, bind identity, requested attributes, permissions, and comparative results under an authorized test account.

### 4.1. Being able to search an entry does not mean being able to read every field

An LDAP server can separate search permissions from read permissions. Under some ACLs, a client can:

- **Search** by `uid` to discover that an entry matches.
- Receive the entry's **DN** while being denied read access to `mail` or `creatorsName`.
- **Compare** a value under separate permission without being allowed to retrieve the full value.
- Be denied **Modify** even when able to read.

Exact behavior differs across OpenLDAP, Active Directory, and other LDAP servers. Never assume `search` implies `read`, or `read` implies `write`.

### 4.2. No data does not equal an LDAP error

| Symptom | Possible meaning | How to distinguish |
| --- | --- | --- |
| Search returns `[]` | Filter mismatch, wrong search base/scope, or insufficient search permission. | Test on a test LDAP with the same filter/base and another permitted principal. |
| Entry has DN, but lacks `modifyTimestamp` | Not requested, not returned by server, attribute absent, or hidden by ACL. | Try requesting **by exact name** and compare permissions. |
| `insufficientAccessRights` (LDAP code 50) | Operation denied by ACL. | Check permissions by DN, attribute, operation, and bind identity. |
| `noSuchObject` (code 32) | Base/entry does not exist or is hidden by server policy. | Verify real DN, traverse permissions, and OU. |
| `invalidCredentials` (code 49) | Invalid bind DN/password/auth mechanism. | Check secret and principal; do not blame search ACLs. |
| `undefinedAttributeType` (code 17) | Attribute name is unrecognized by the schema for that operation. | Verify schema and server capabilities. |
| `CommunicationException`/TLS error | Cannot connect/maintain LDAP channel. | Check URL, certificates, DNS, timeouts; this is not "missing metadata." |

A service method **should not automatically return "user does not exist" simply because an operational attribute is missing**. If metadata is mandatory for business logic, raise a structured error or mark the state as unknown rather than fabricating placeholder values.

## 5. Verifying Root DSE and Server Capabilities

The LDAP **Root DSE** is a special entry at the **empty DN** (`""`). It can expose information such as:

| Root DSE Attribute | Typical meaning |
| --- | --- |
| `namingContexts` | Naming contexts advertised by the server. |
| `supportedLDAPVersion` | LDAP protocol versions advertised. |
| `supportedControl` | List of control OIDs advertised as supported by the server. |
| `supportedExtension` | List of advertised extended operations. |
| `supportedFeatures` | List of advertised LDAP features. |
| `subschemaSubentry` | Entry DN containing schema information advertised by the server. |

RFC 3673 recommends that servers supporting `+` advertise the feature OID:

```text
1.3.6.1.4.1.4203.1.5.1
```

This is a **feature OID** in `supportedFeatures`, **not an LDAP control OID**. Do not look for this OID in `supportedControl` and conclude the server does not support `+`. And even when the feature is advertised, the server may still hide operational attributes via ACLs.

### 5.1. Checking with ldapsearch

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -b "" -s base \
  "(objectClass=*)" \
  namingContexts supportedLDAPVersion \
  supportedFeatures supportedControl supportedExtension
```

The Root DSE may allow anonymous reads or require authentication depending on policy; if anonymous lacks permission, use `-D ... -W` appropriately. Nor should you assume every server's Root DSE returns all attributes in the example.

**Note on base DN:** `spring.ldap.base=dc=example,dc=org` sets the root path for normal Spring LDAP operations. Querying the Root DSE requires **an empty DN at the server root**, not a *relative* empty DN that gets `dc=example,dc=org` appended. When reading the Root DSE, use a separate LDAP client/JNDI context **without a non-empty base DN attached**.

### 5.2. JNDI example reading the Root DSE

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.directory.Attributes;
import javax.naming.directory.InitialDirContext;

public class RootDseReader {
    public static void main(String[] args) throws Exception {
        Hashtable<String, Object> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY,
                "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL, "ldaps://ldap.example.org:636");
        env.put(Context.SECURITY_AUTHENTICATION, "simple");
        env.put(Context.SECURITY_PRINCIPAL,
                System.getenv("LDAP_BIND_DN"));
        env.put(Context.SECURITY_CREDENTIALS,
                System.getenv("LDAP_BIND_PASSWORD"));
        env.put("com.sun.jndi.ldap.connect.timeout", "3000");
        env.put("com.sun.jndi.ldap.read.timeout", "5000");

        InitialDirContext context = new InitialDirContext(env);
        try {
            Attributes root = context.getAttributes("", new String[] {
                "namingContexts",
                "supportedFeatures",
                "supportedControl"
            });
            System.out.println(
                "Root DSE features available: "
                + (root.get("supportedFeatures") != null)
            );
        } finally {
            context.close();
        }
    }
}
```

This is **sample code for an environment with a configured truststore and valid credential environment variables**. Do not print the full Root DSE or credentials into production logs; the presence or absence of `supportedFeatures` also does not prove the service account can read a user's `createTimestamp`.

## 6. Spring LDAP: Requesting Operational Attributes with LdapTemplate

With Spring Boot, `spring-boot-starter-data-ldap` provides the Spring LDAP infrastructure. Example:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

In the example, `ContextSource` defaults to base DN `dc=example,dc=org`. Thus `LdapTemplate` takes **relative DNs** such as `ou=people` or `uid=linh,ou=people`.

### 6.1. Simple approach: search with a safe filter and request explicit names

```java
package com.example.directory;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class DirectoryMetadataService {

    private final LdapTemplate ldapTemplate;

    public DirectoryMetadataService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonMetadata> findByUid(String uid) {
        return ldapTemplate.search(
            query()
                .base("ou=people")
                .attributes(
                    "uid",
                    "cn",
                    "createTimestamp",
                    "modifyTimestamp",
                    "creatorsName",
                    "modifiersName",
                    "entryUUID"
                )
                .where("uid").is(uid),
            (AttributesMapper<PersonMetadata>) attrs ->
                new PersonMetadata(
                    optional(attrs, "uid"),
                    optional(attrs, "cn"),
                    optional(attrs, "createTimestamp"),
                    optional(attrs, "modifyTimestamp"),
                    optional(attrs, "creatorsName"),
                    optional(attrs, "modifiersName"),
                    optional(attrs, "entryUUID")
                )
        );
    }

    private static String optional(Attributes attrs, String name)
            throws javax.naming.NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null
            ? null
            : (String) attribute.get();
    }

    public record PersonMetadata(
        String uid,
        String commonName,
        String createdAt,
        String modifiedAt,
        String createdByDn,
        String modifiedByDn,
        String entryUuid
    ) {}
}
```

Explanation:

- `query().base("ou=people")` limits the search area relative to the configured base DN.
- `.where("uid").is(uid)` builds a **safe LDAP filter** for the input value; do not manually concatenate `"(uid=" + uid + ")"`.
- `.attributes(...)` explicitly requests the user and operational attribute names. This is **projection**, not permission escalation.
- `AttributesMapper` receives the values the server **actually returned**; a missing field can still be `null`. Do not interpret `null` as "never modified."
- `createTimestamp` and `modifyTimestamp` are kept as `String` here to avoid assuming a server parser/format. `entryUUID` is also a string when returned as a regular attribute, unlike binary values such as `objectGUID` on some directories.

In a real application, check whether `uid` was actually returned if business logic requires it. Deciding how to handle missing or hidden entries must reflect product requirements and actual read/search permissions.

### 6.2. Requesting `*` and `+` via LdapQueryBuilder

When diagnosing metadata in a test LDAP:

```java
List<Attributes> entries = ldapTemplate.search(
    query()
        .base("ou=people")
        .attributes("*", "+")
        .where("uid").is("linh"),
    (AttributesMapper<Attributes>) attrs -> attrs
);
```

This snippet requests both user attributes and operational attributes per RFC 3673. However, **do not use `*` and `+` on every HTTP request** when only a few fields are needed: it can expose or transfer unnecessary metadata, add overhead, and complicate security policy enforcement.

Some directories omit expensive operational attributes unless requested by name; if you need a specific attribute, use `.attributes("uid", "modifyTimestamp")` or an equivalent mechanism.

### 6.3. Using SearchControls to query an exact single entry

When you already know the DN and want to read only that entry, you can use `SearchControls.OBJECT_SCOPE`:

```java
import java.util.List;
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

Name userDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "linh")
    .build();

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.OBJECT_SCOPE);
controls.setReturningAttributes(new String[] {
    "uid", "createTimestamp", "modifyTimestamp", "entryUUID"
});

List<Attributes> results = ldapTemplate.search(
    userDn,
    "(objectClass=*)",
    controls,
    (AttributesMapper<Attributes>) attrs -> attrs
);
```

Here `userDn` is a DN **relative** to `ContextSource`. `OBJECT_SCOPE` inspects only the entry at that exact DN; it differs from `SUBTREE_SCOPE` when searching across an OU with many entries. Passing `returningAttributes` does not "elevate" the bind account's permissions.

> **API note:** only use `LdapTemplate.search` overloads compatible with your Spring LDAP version. `LdapQueryBuilder.attributes(...)` and `search(..., SearchControls, AttributesMapper)` are two ways to express projection/queries; there is no need to mix both in the same call.

## 7. What Role Do Spring Data LDAP Repositories and ODM Play?

Spring Data LDAP maps an entry to a Java object:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DirectoryPerson {
    @Id private Name dn;

    @DnAttribute(value = "uid", index = 0)
    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String mail;

    public DirectoryPerson() {}
    // Add getters/setters in the practice project.
}
```

Repository:

```java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
    Optional<DirectoryPerson> findByUid(String uid);
}
```

Repositories/ODM are convenient for CRUD and user queries, but:

1. `findByUid` only expresses a query by the `uid` property and does **not** guarantee returning every operational attribute.
2. Server-managed attributes are typically **read-only**. Do not add metadata fields to an entity and assume `save()` is allowed to write them.
3. An entity's `@Entry.base` is not a security boundary. If the bind principal holds broad permissions, other code can still access areas outside the intended region.
4. When you want a read-only metadata snapshot for inspection, using `LdapTemplate` with an **explicit projection** and a dedicated DTO usually gives better control.

Do not confuse `@Id Name` in ODM with `entryUUID` provided by the LDAP server. A DN can change on rename/move, whereas server-assigned UUIDs serve a different purpose; synchronization details between them depend on the server.

## 8. Verifying the Exact Account Recognized by the LDAP Server

In many applications, HTTP users are authenticated via Spring Security, while `LdapTemplate` calls use a shared **service bind DN**. When access is denied, you must identify the **actual LDAP principal**, rather than inferring it from the user logged into the API.

### 8.1. Checking Spring configuration

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

Check environment variables, active profiles, custom `ContextSource` beans, connection pools, and whether the application configures multiple `LdapTemplate` instances with **different bind identities**.

**Never log passwords** for debugging. If you need to diagnose identity, log a safe alias such as `ldapPrincipal=people-reader` instead of printing secrets or raw config files.

### 8.2. Using ldapwhoami

If the LDAP client and server support the **Who Am I? Extended Operation**:

```bash
ldapwhoami -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W
```

An example response might be:

```text
dn:uid=svc-reader,ou=service-accounts,dc=example,dc=org
```

This verifies the **authorization identity** the server sees after bind, if the server supports the operation and the principal is allowed to invoke it. Do not assume a successfully authenticated identity has search/write permissions across every OU.

### 8.3. Search, compare, read, and write permissions

| Capability | Example check | What to understand |
| --- | --- | --- |
| Bind/authenticate | `ldapwhoami` or a valid bind operation | Successful authentication does **not** include read permission. |
| Search | `ldapsearch -b ou=people "(uid=linh)"` | Can confirm a match without being able to read every attribute. |
| Compare | `ldapcompare DN "uid:linh"` | Can verify true/false for a value; not synonymous with reading all values. |
| Read | Request `uid`, `mail`, `modifyTimestamp` | Typically restricted by DN/attribute and bind identity. |
| Modify | `ldapmodify` on a test directory | Blocked for read-only accounts, even when Search succeeds. |
| Delete/Rename | Operations changing entry/path | May require distinct permissions on entry/parent depending on the directory. |

Exact permission tiers and meanings depend on the LDAP server; OpenLDAP, Active Directory, and other directories have different ACL/ACI models. Never write application code assuming "searchable means readable."

## 9. Safe, Reproducible Server Permission Testing

### 9.1. Preparing a verification matrix

Suppose account `svc-reader` only needs to:

- Search by `uid` under `ou=people`.
- Read `uid`, `cn`, and `mail`.
- Read `modifyTimestamp` **if approved**, for change detection.
- **Not** modify email, delete users, or access `ou=service-accounts`.

Matrix:

| Test | Expectation for reader | Verification level |
| --- | --- | --- |
| Bind over TLS | Succeeds with valid secret. | Authentication and transport security. |
| Search `(uid=linh)` in `ou=people` | Returns matching entry. | Search + DN scope. |
| Read `cn`/`mail` | Returns values if allowed by ACL. | Per-attribute read. |
| Read `modifyTimestamp` | Returned or omitted per defined policy. | Operational attribute + ACL. |
| Subtree search outside scope | Blocked or returns no data. | Access partitioning. |
| Modify `mail` on test user | Denied. | Negative test for write permission. |
| Delete test user | Denied. | Negative test for delete permission. |
| Read password attribute | Does not expose value. | Sensitive attribute protection. |

Permission tests must verify **actual outcomes**, not merely that a Java method ran. When reads are blocked, servers sometimes return **missing attributes or no entries** rather than throwing an exception. When writes are blocked, LDAP result code **50 (`insufficientAccessRights`)** is common, though exception wrapping depends on the API and server.

### 9.2. Comparing with identical DN, filter, attributes, and server

When `reader` cannot see `modifyTimestamp`, operators can compare against an **authorized test account** (on a test directory):

```text
Reader:
  host: ldap-test.example.org:636
  base: uid=linh,ou=people,dc=example,dc=org
  scope: base
  attrs: uid,modifyTimestamp
  result: uid present; modifyTimestamp missing

Auditor/test identity:
  host: ldap-test.example.org:636
  base: uid=linh,ou=people,dc=example,dc=org
  scope: base
  attrs: uid,modifyTimestamp
  result: uid present; modifyTimestamp present

Reasonable hypothesis: difference in attribute read permission.
Still check ACLs and server-specific rules to confirm.
```

**Never switch the production application to an admin bind** just to make metadata appear. Instead, directory administrators should confirm approved permissions, update minimal ACLs, and re-test.

### 9.3. The ldapcompare tool

Example on a test directory:

```bash
ldapcompare -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  "uid=linh,ou=people,dc=example,dc=org" "uid:linh"
```

If the server returns compare true/false, that proves **compare** capability under those conditions, not that the service account can read `uid` in every context. A denied result may also stem from ACLs, attribute type, and server policies.

### 9.4. Never test unauthorized writes on real data

To verify that a read-only account is blocked from modifying entries, use only a **dedicated test entry** and a test directory:

```ldif
dn: uid=lab-user,ou=people,dc=example,dc=org
changetype: modify
replace: mail
mail: should-not-be-written@example.org
```

```bash
ldapmodify -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -f forbidden-modify.ldif
```

Expected: the server **denies** Modify; verify with an authorized identity that the fixture's `mail` **did not change**. If the command succeeds, `reader`'s ACLs are too broad—stop and fix the policy on the test server. Never run this test on real user entries or production.

## 10. Spring LDAP Integration Tests with Two Permission Levels

Unit tests can mock repositories and assert that the service calls the right query. However, unit tests **cannot prove** that the server enforces ACLs, returns operational attributes, or supports `+`. You need integration tests against a real LDAP server/ACL configuration with test credentials.

Suppose Spring Test has a `readerLdapTemplate` bean configured with a read-only account and fixture entry `uid=lab-reader` exists. JUnit 5 example:

```java
package com.example.directory;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.List;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.SearchControls;
import javax.naming.directory.ModificationItem;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class OperationalAttributeAccessIT {

    @Autowired
    @Qualifier("readerLdapTemplate")
    private LdapTemplate reader;

    private final Name fixtureDn =
        LdapNameBuilder.newInstance("ou=people")
            .add("uid", "lab-reader")
            .build();

    @Test
    void readerSeesApprovedAttributes() {
        List<String> names = reader.search(
            fixtureDn, "(objectClass=*)",
            SearchControls.OBJECT_SCOPE,
            new String[] {"uid", "cn", "modifyTimestamp"},
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("uid").get()
        );

        assertThat(names).containsExactly("lab-reader");
        // Whether modifyTimestamp is present depends on approved ACLs:
        // verify separately with test data and server policy.
    }

    @Test
    void readerCannotModifyMail() {
        ModificationItem item = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute(
                "mail", "forbidden-change@example.org"
            )
        );

        assertThatThrownBy(() ->
            reader.modifyAttributes(
                fixtureDn, new ModificationItem[] {item}
            )
        ).isInstanceOf(NoPermissionException.class);
    }
}
```

This test requires:

- A test directory with the OU and fixture entry; never run against production.
- The `reader` account has search/read permission for `uid`, and **no** write permission for `mail`.
- Expected outcomes reflect real ACLs rather than applying unconditionally to every LDAP server.
- Explicitly check `modifyTimestamp` when policy dictates it should be readable; an absent field is not automatically a test failure.
- After a negative modify test, verify the fixture entry's state with an authorized test account.

## 11. Understanding Server Permissions Does Not Mean Automatic "Effective Rights" Detection

There is no universal, reliable `LdapRepository.hasPermission(dn, "modify")` API across all LDAP directories. Servers may offer **effective rights controls**, ACI introspection, or vendor admin tools, but those are **product-specific features**, not part of standard CRUD repositories.

| Inspection method | Value | Limitations |
| --- | --- | --- |
| Inspect ACLs/ACIs/server policy | Explains the cause and configured permission scope. | Requires admin/policy-read access and understanding rule inheritance. |
| Attempt an **allowed** operation | Proves the path works under specific conditions. | Does not generalize to every DN/attribute. |
| Negative test on a dedicated fixture | Detects overly broad permissions. | Must never be run against production data. |
| Server-specific effective rights | May expose effective permissions advertised by a supporting server. | Depends on vendor, OID, ACLs, and version; not a universal standard. |
| Read Root DSE `supportedControl` | Shows which controls the server advertises. | Advertising a feature does **not** mean permission to use it or read data. |

An ACL may allow reading `uid` on one entry while forbidding `uid` in another branch. Succeeding on one user does not mean the reader account "can read all users."

### 11.1. Permissions are evaluated at operation time

Between two `LdapTemplate` calls, permissions can change because an administrator edits an ACL, an entry moves to another OU, tokens/security groups change, or the application switches bind identities. Therefore:

- Do not cache "authorized" results indefinitely.
- Do not replace server ACLs with a boolean flag stored in the application.
- When an operation is denied, preserve the appropriate business/backend error and never auto-escalate privileges.
- With multiple LDAP endpoints or failover, check permissions on the server actually serving the request.

## 12. Checking Operational Attributes When Using Active Directory

Do not assume every directory uses `entryUUID`, `createTimestamp`, and `modifyTimestamp`. For instance, Active Directory deployments commonly work with:

- `whenCreated`, `whenChanged`: timestamps under Active Directory's attribute model.
- `objectGUID`: object identifier typically received as **binary** data, requiring conversion per AD format.
- `uSNChanged`: change sequence number following domain controller semantics, not a timestamp and not a global version across all DCs.

These attributes **must not be assumed equivalent in schema, encoding, or permissions** to `entryUUID`/`modifyTimestamp` on OpenLDAP. Read the Root DSE, schema, and specific server documentation; request attribute names explicitly, compare results under the granted bind identity, and handle data types accurately.

If the application must support multiple vendors, build an adapter/DTO layer:

```text
LDAP server A: entryUUID, modifyTimestamp
LDAP server B: objectGUID, whenChanged
                |
                v
        DirectoryEntryMetadata
           id, modifiedAt
```

The adapter layer should transform values only once semantics and reliability are established; never substitute `0` or the current date for unreadable metadata, as that can corrupt synchronization.

## 13. Metadata Security and Search Performance

### 13.1. Why can operational attributes be sensitive?

`creatorsName` and `modifiersName` can reveal staff DNs, service accounts, internal OUs, or administrative workflows. `entryUUID` can help correlate records across systems. `subschemaSubentry` or the Root DSE can expose infrastructure metadata.

Therefore:

- Request only **necessary attributes** for the business case.
- Never return raw `Attributes` or `*`/`+` directly over REST to end users.
- Enforce ACLs by **bind identity and attribute** on the LDAP server.
- Use DTO allowlists and HTTP authorization as defense-in-depth, **never as a replacement for ACLs**.
- Avoid logging batches of full DNs, emails, metadata, or `userPassword` in diagnostic output.

### 13.2. Optimizing searches

Do not run a `subtree search` with `(objectClass=*)` and `*`/`+` across the entire directory just to see "what exists." That can return huge numbers of entries and attributes, hit server limits, or degrade service performance.

Instead:

1. Choose a **narrow base DN**, such as `ou=people`.
2. Filter by UID or appropriately indexed attributes and use `LdapQueryBuilder` to escape input.
3. Request only `uid`, `modifyTimestamp`, or the exact attributes needed.
4. Use `OBJECT_SCOPE` when the DN is known; no need to scan the whole subtree.
5. Set appropriate time/count limits; for large searches, consider LDAP paging controls and connection lifecycle rather than assuming JPA `Pageable` applies.
6. Monitor anomalies: entry counts, latency, missing fields, permission errors, timeouts.

Permissions are **not** a bandwidth-saving tool. The goal is least privilege on the server combined with tight projections/searches on the client.

## 14. Step-by-Step Diagnostic Workflow

When `LdapTemplate` fails to return `modifyTimestamp` or another operational attribute:

1. **Verify the real entry:** run `ldapsearch -b FULL_DN -s base` on the test directory with an inspection-authorized account; record the DN.
2. **Verify Spring's base DN:** `spring.ldap.base=dc=example,dc=org` means code usually passes `uid=linh,ou=people`, without repeating the full DN.
3. **Verify request projection:** defaults usually return only user attributes; add `modifyTimestamp` or `+`.
4. **Verify Root DSE/capability:** check `supportedFeatures` for the RFC 3673 OID and server docs, without inferring read access.
5. **Verify the principal:** check `LDAP_BIND_DN`/`ContextSource` and `ldapwhoami` if supported; avoid confusing the HTTP user with the bind user.
6. **Compare the same query under an authorized account:** same endpoint, DN, scope, filter, and attribute list; differing only in identity.
7. **Inspect ACLs:** search and read rules per OU/entry/attribute; some servers hide attributes rather than throwing exceptions.
8. **Check vendor/schema:** does the attribute have another name or not exist on this server? Is it binary or string?
9. **Run negative tests on the test directory:** the reader account must be blocked from Modify and sensitive subtrees.
10. **Fix the right layer:** projection, mapping, bind config, minimal ACLs, or vendor adapter; never use admin credentials to "fix" every issue.

### Quick Root-Cause Identification Table

| Symptom | Top areas to check | What not to do |
| --- | --- | --- |
| `uid` present but `modifyTimestamp` missing | Projection, ACLs, server feature. | Conclude the entry was never modified. |
| `+` returns nothing | Server unsupported, ACLs, or attribute requires explicit name. | Assume the server is severely broken. |
| User search returns empty list | Filter, scope, base DN, search ACL. | Blindly recreate the user at the same DN. |
| Bind succeeds but Modify is forbidden | Read/search granted, write not granted. | Elevate the account to admin. |
| Root DSE readable but entries invisible | Root DSE and entries have separate ACLs. | Infer read access to all data. |
| TLS error or `CommunicationException` | Transport/certificate/timeout. | Return `404 user not found`. |
| `objectGUID` fails to parse as string | Binary/vendor-specific attribute. | Cast unconditionally to `(String)`. |

## 15. Practice Exercises and Checklist

### Exercises

1. For entry `uid=linh`, write three `ldapsearch` commands requesting (a) user attributes, (b) operational attributes, and (c) only `uid` and `modifyTimestamp`. Predict the output if `reader` only has read permission on `uid`.
2. Explain why `*` and `+` are not equivalent; why might `+` omit an operational attribute even when the server supports RFC 3673?
3. Write a Spring LDAP method that finds a user by UID and returns a `{uid, createdAt, modifiedAt}` DTO; use `LdapQueryBuilder` and handle missing fields.
4. Create an `OBJECT_SCOPE` query for a specific DN using `SearchControls`; compare its scope and cost with `SUBTREE_SCOPE` on `ou=people`.
5. Use `ldapwhoami` to confirm the service account's identity; design a test proving it has search permission but no Modify permission on a fixture.
6. Compare `entryUUID` on a directory with Active Directory's `objectGUID`; explain why both should not be forced into one simple string format.
7. An application receives `modifyTimestamp=null`, yet an auditor account can read the metadata. Outline the steps to distinguish a projection bug from an ACL restriction without using an admin bind in production.
8. Explain why Root DSE `supportedControl` or `supportedFeatures` results do not prove a service account is allowed to modify entries.

### Acceptance Checklist

- [ ] Understand DN, RDN, base DN, and entry position in the LDAP tree.
- [ ] Distinguish user attributes from operational attributes.
- [ ] Know how to request `*`, `+`, and explicit attribute names.
- [ ] Do not equate `null`/missing attribute with "no permission."
- [ ] Do not equate an empty search result with "entry definitely does not exist."
- [ ] Can inspect the Root DSE and understand the scope of `supportedFeatures`.
- [ ] Use `LdapTemplate`/`LdapQueryBuilder` to read metadata safely.
- [ ] Understand the difference between an HTTP principal's permissions and the LDAP bind identity.
- [ ] Have allow and deny tests on a test directory.
- [ ] Avoid admin accounts, plaintext connections, or broad raw metadata exposure in production applications.

## 16. References

- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): SearchRequest, returning attributes, LDAP result codes, and directory operations.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): schema attribute classification, operational attributes, and Root DSE.
- [RFC 3673 — All Operational Attributes](https://www.rfc-editor.org/rfc/rfc3673): `+`, return limitations, and feature OID.
- [RFC 4530 — LDAP entryUUID Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530): the `entryUUID` attribute.
- [RFC 4532 — LDAP Who Am I? Operation](https://www.rfc-editor.org/rfc/rfc4532): determining authorization identity after bind.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): bind and transport security.
- [Spring LDAP — Advanced Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `LdapQueryBuilder`, search scope, and attribute projection.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `search`, `AttributesMapper`, and `SearchControls`.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): ODM and repositories, usage scope with LDAP.
- [OpenLDAP Administrator's Guide — Access Control](https://www.openldap.org/doc/admin24/access-control.html): search/read/write permissions, ACL rules, and effects of insufficient permissions.
