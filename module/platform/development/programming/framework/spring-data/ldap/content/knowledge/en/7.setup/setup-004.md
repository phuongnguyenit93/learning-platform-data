# Preparing Base DN, Service Accounts, and LDIF Data for Spring Data LDAP

## 1. Purpose and Context

In **Spring Data LDAP**, a Java application accesses a directory through `LdapRepository` or Spring LDAP's `LdapTemplate`. For repositories to map entries to Java objects and for search and CRUD operations to work properly, you first need to prepare the **DN structure**, **application bind account**, and **initial data conforming to the LDAP schema**.

These three parts are related but do not replace one another:

- **Base DN** specifies a root location in the directory tree where a client queries or manages entries, such as `dc=example,dc=org`.
- **Service account** is the identity the application uses to *bind* to the directory; this identity must be authenticated by the LDAP server and granted only the necessary permissions.
- **LDIF** (*LDAP Data Interchange Format*) is the standard text format for describing entries or directory modification operations; it can be used to create sample data and validate schemas.

For example, an application looks up employees by `uid`, reads `cn`/`mail`, checks group memberships, and updates certain attributes. If the base DN is misconfigured, it searches the wrong branch. If the service account lacks permissions, results may be empty or throw errors. If the LDIF lacks required `objectClass` attributes, the server rejects entry creation.

This lesson guides you through preparing all three components in a consistent scenario, accompanied by verification commands and Java configuration examples. All domain names, DNs, and test passwords below are **illustrative data**, not production information.

## 2. Understanding Naming Layers in LDAP

### 2.1. Suffix/Naming Context, Base DN, OU, and Entry DN

Suppose a directory uses the naming context `dc=example,dc=org`:

```text
dc=example,dc=org                <-- naming context / root entry
├── ou=people                     <-- holds users
│   ├── uid=alice                 <-- a user
│   └── uid=bob
├── ou=groups                     <-- holds groups
│   └── cn=reviewers              <-- a group
└── ou=service-accounts           <-- holds application accounts
    └── uid=ldap-reader           <-- application bind account
```

| Component | Example | Meaning |
| --- | --- | --- |
| **Naming context / suffix** | `dc=example,dc=org` | Namespace served by a directory/server; administered on the server side |
| **Client Base DN** | `dc=example,dc=org` | Relative root used by Spring LDAP's `ContextSource` to resolve DNs |
| **Search base** | `ou=people` | Search branch relative to the `ContextSource` base DN |
| **RDN** | `uid=alice` | Component distinguishing Alice's entry under its parent entry |
| **Full DN** | `uid=alice,ou=people,dc=example,dc=org` | Exact location of the entry in the directory |
| **Bind DN** | `uid=ldap-reader,ou=service-accounts,dc=example,dc=org` | Identity used to authenticate the service; distinct from search base |

Components in a DN consist of an attribute type and value, such as `ou=people` or `uid=alice`. A DN is ordered from the entry up to its ancestors, separated by commas. **A DN is not a file path**, not a URL string, and must not be assembled directly from untrusted input.

**Distinguishing the two uses of the word "base":**

1. The LDAP server must be configured to serve a naming context/suffix, such as `dc=example,dc=org`.
2. Spring Boot's `spring.ldap.base` property configures the **client-side base DN**. It **does not create the suffix or OUs on the server**.

If the LDAP server does not yet have the root entry or `ou=people` branch, setting `spring.ldap.base` alone will not generate those entries. Directory admin privileges are required to provision the tree structure first.

### 2.2. Choosing the Right Base DN for the Application

Set `spring.ldap.base=dc=example,dc=org` when the application needs to access multiple branches such as `ou=people` and `ou=groups`. Then:

```text
ContextSource base: dc=example,dc=org
LdapTemplate search base: ou=people
Actual DN on server: ou=people,dc=example,dc=org
```

If the application is only allowed to read employees, you can set a deeper base, such as `ou=people,dc=example,dc=org`, and search with an empty base `""`. A narrower base reduces query scope but **does not replace** server ACLs; the bind account still needs restricted permissions.

Do not pass a full DN to an API expecting a relative DN when `ContextSource` already has a base configured, as that easily causes **suffix duplication**. Conversely, DN-typed LDAP attribute values (such as `uniqueMember`) generally require the **full DN of the referenced entry**, not a client-relative DN.

### 2.3. Checking the Naming Context Before Designing Fixtures

The Root DSE (an entry with an empty DN) often publishes server metadata such as `namingContexts`, `supportedLDAPVersion`, and supported controls. You can try:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -b "" -s base "(objectClass=*)" \
  namingContexts supportedLDAPVersion
```

Some servers restrict unauthenticated reads of the Root DSE, or use vendor-specific attributes (such as `defaultNamingContext`). If you cannot read it, verify the naming context using an admin account via documentation/server configuration instead of guessing from the hostname.

Verify the root entry after creation:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=ldap-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "dc=example,dc=org" -s base "(objectClass=*)" \
  dn dc objectClass
```

This command can only succeed after the entry, service account, TLS, and read permissions are all in place.

## 3. Preparing a Service Account to Bind

### 3.1. Separating Admin Accounts and Application Accounts

A directory usually has an **admin account** to create suffixes, configure schemas/ACLs, and import data, and a **service account** for daily application usage.

| Role | What Should It Do? | What Permissions Should It Not Have? |
| --- | --- | --- |
| Directory administrator | Provision naming contexts, OUs, service accounts, schemas, ACLs | Do not use this account as the application's default bind |
| LDAP read-only service | Bind, search/read permitted attributes; compare if required by business logic | Do not grant add/delete/modify across the entire directory |
| LDAP writer service | Modify specific assigned attributes/entries if the application performs writes | Do not grant admin rights over schemas, suffixes, or all OUs |
| LDAP test account | Test connectivity in an isolated test environment | Do not share with production |

Not every application needs LDAP write access. A directory-sync application that only searches and reads employees should start with a **read-only account**, adding narrow permissions only as required. When business logic requires writes, consider a dedicated writer identity scoped by OU/attribute if the LDAP server supports it.

The account `uid=ldap-reader,ou=service-accounts,dc=example,dc=org` is just an example of a **Bind DN**. Some systems support binding by UPN, SASL/Kerberos, or other authentication methods; account creation and naming must follow the actual directory.

### 3.2. Granting Permissions by Operation and Attribute

A least-privilege permission matrix can be summarized as follows:

| Resource | Read-only service | Writer service |
| --- | --- | --- |
| `ou=people` | Search entries, read `uid`, `cn`, `sn`, `mail` as needed | Modify only approved business attributes |
| `ou=groups` | Search/read `cn`, `uniqueMember` when checking groups | Modify only `uniqueMember` on assigned groups if required |
| `ou=service-accounts` | No need to list other accounts | No need to create/edit/delete service accounts |
| Schema/config/server internals | Do not grant | Do not grant |

**ACLs are enforced by the server.** Syntax and permission handling differ across OpenLDAP, Active Directory, and other directories. Creating an entry named `ldap-reader` **does not automatically** make that account read-only; you must configure the corresponding ACL or role on the server side.

**Search**, **read**, **compare**, **add**, **modify**, and **delete** permissions can be controlled independently. For example, an account may bind successfully yet fail to see `mail` because ACLs deny read access to that attribute.

### 3.3. Managing Credentials

When provisioning a real service account:

1. Follow the directory's official provisioning workflow to register the identity and its owner.
2. Choose a supported authentication mechanism; passwords or credentials must comply with security policy.
3. Store secrets in a secret management system or platform secret store, injecting them into the application process at startup.
4. Define a rotation schedule, revocation procedure on compromise, audit monitoring, and zero-downtime rollover process.
5. Verify binding with the account **actually used in deployment**, not solely with an admin account.

Never store production passwords in Git-tracked LDIF files, committed config files, Docker images, command history, or application logs. Use `ldapwhoami -W` and `ldapsearch -W` to enter passwords interactively during manual checks.

## 4. LDIF Data: Structure and Important Rules

**LDIF (RFC 2849)** describes entries using `dn:` and `attribute: value` lines, separated by **one blank line** between entries. There are two record types:

- **Content records:** describe an entry's state (commonly used with `ldapadd` to load initial data).
- **Change records:** describe `changetype: add`, `modify`, `delete`, or `modrdn`/`moddn` operations (commonly used with `ldapmodify`).

Example of a content record:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
```

Meaning:

- `dn` specifies the entry's location; the parent `ou=people,...` must exist before adding this entry.
- Multiple `objectClass` lines represent **multiple values** of the same attribute. The schema determines required/optional attributes and valid structural classes.
- `person` typically requires `cn` and `sn`; `inetOrgPerson` adds user attributes such as `uid` and `mail` depending on the schema.
- `mail` is typically an optional attribute; if unnecessary, do not force mock data to include an email on every entry.
- Other multi-valued attributes, such as `uniqueMember`, are likewise represented by **multiple lines with the same attribute name**.

LDIF has important encoding rules:

- Data with unsafe leading characters or non-ASCII characters, binary values, and certain other cases require **Base64** form with the syntax `attribute:: <base64>`; do not arbitrarily type UTF-8 into every LDIF and assume every parser accepts it.
- Long lines may be **folded**: the continuation line begins with a single space; that leading space is part of LDIF syntax and not part of the value.
- Empty values may be written as `attribute:`; however, check whether the schema permits empty values.
- Attribute names, OIDs, matching rules, and mandatory constraints remain validated by the directory schema.

Use LDIF as **reproducible fixtures**, applying them only to the intended test directory or approved environments.

## 5. A Sample LDIF Set for an Isolated Test Environment

Assume the test server **does not yet have** the root entry `dc=example,dc=org`. Save the illustrative content below at `src/test/resources/ldap/bootstrap.ldif` in a Java project (this is an example path, not a file created by this exercise).

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: ou=service-accounts,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: service-accounts

dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org

dn: uid=bob,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: bob
cn: Bob Tran
sn: Tran
mail: bob@example.org

dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: reviewers
uniqueMember: uid=alice,ou=people,dc=example,dc=org

dn: uid=ldap-reader,ou=service-accounts,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: ldap-reader
cn: LDAP Reader
sn: Reader
userPassword: local-test-only-password
```

**Fixture warning:** `userPassword: local-test-only-password` is a synthetic, deliberately recognizable password **for use only in an isolated test directory**. Do not copy this service account content record into production. Production directories must receive credentials through secure channels; many servers enforce custom hashing/password policies and reject plaintext imports like this.

In the example, `cn=reviewers` is a `groupOfUniqueNames` group. Schemas normally require at least one `uniqueMember`, so the fixture supplies Alice's full DN. Whether the service can read groups/employees still depends on **ACLs**, and is never guaranteed by the LDIF alone.

### 5.1. Import Order and When the Root Already Exists

LDIF content must create **parents before children**. The template places the root entry and OUs before users, groups, and service accounts. However, many OpenLDAP images, embedded LDAP servers, or managed directory services already include the naming context and `dc=example,dc=org` entry.

When the server already created the root, **remove the root record** from the bootstrap LDIF; only import the missing OUs/entries. Do not enable "ignore errors and continue" on an environment with unknown state, as that can leave a partial dataset.

`ldapadd` is not an upsert operation. Importing the same DN a second time typically produces an **entryAlreadyExists** error. For repeated test runs, provision a clean server or perform a controlled fixture reset.

### 5.2. Using Images/Containers or Test Directories with Custom Schemas

A server's configuration may auto-create `ou=people`, apply default ACLs, or require importing schemas before accepting certain objectClasses. Some directories restrict RDN naming or `userPassword` attributes. Therefore, the fixture is a **logical example** to verify against your specific schema/image; do not treat it as a universal rule across all vendors.

When the server reports an import error, inspect the **LDAP result code**, the record, and the corresponding parent entry. Do not fix an LDIF by randomly deleting required `objectClass` values or disabling schema checks just to make the command succeed.

## 6. Importing and Verifying Data Safely

### 6.1. Creating Entries with `ldapadd` Using a Privileged Account

On a machine with the OpenLDAP client and connectivity to a **TLS-verified test directory**, run:

```bash
ldapadd -x \
  -H ldaps://ldap-test.example.org:636 \
  -D "cn=Directory Manager" -W \
  -f src/test/resources/ldap/bootstrap.ldif
```

`cn=Directory Manager` **is only an illustrative admin bind DN**; OpenLDAP, Active Directory, and other directories use different admin DNs. Substitute the identity granted import permissions on your test server. `-W` prompts for the password without exposing it in command arguments.

After importing, **inspect the exit code and every LDAP error** instead of glancing only at the last console line. If the root already existed beforehand, remove the `dc=example,dc=org` record from the import file (or prepare a separate fixture) and rerun against a reset directory.

Do not run administrative import scripts on production without an approved change plan and reviewed entry list. Specifically, avoid accidentally creating/deleting `ou=people` or real user accounts with sample data.

### 6.2. Verifying the Base and Each Branch

Once the service account is created and ACLs are granted, use **the application's own Bind DN** to verify:

**Read the base entry:**

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap-test.example.org:636 \
  -D "uid=ldap-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "dc=example,dc=org" -s base \
  "(objectClass=*)" dn dc objectClass
```

**Find users under `ou=people`:**

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap-test.example.org:636 \
  -D "uid=ldap-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(objectClass=inetOrgPerson)" dn uid cn sn mail
```

**Read a group by known DN:**

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap-test.example.org:636 \
  -D "uid=ldap-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "cn=reviewers,ou=groups,dc=example,dc=org" -s base \
  "(objectClass=*)" dn cn uniqueMember
```

Expected results: the first command returns the root entry, the second returns Alice and Bob, and the third returns `cn=reviewers` with Alice's full DN. If a command returns no data, distinguish among **non-matching filter**, **wrong base DN**, **restrictive ACL**, and **connection/bind error**.

Search `-s sub` includes entries at multiple levels below the base; `-s one` retrieves only immediate children; `-s base` evaluates only the target DN itself. Do not confuse search scopes with access permissions: a broader scope never bypasses ACLs.

### 6.3. Verifying the Bind Account Separately

```bash
ldapwhoami -x \
  -H ldaps://ldap-test.example.org:636 \
  -D "uid=ldap-reader,ou=service-accounts,dc=example,dc=org" -W
```

If binding succeeds, it proves the server accepted the credentials under the mechanism used in the command; **it does not prove** the account can read/modify/delete across the entire directory.

You can test one permitted read and one write **on a dedicated test entry** if verifying writer ACLs. Never use a read-only account to "test writing" against a DN holding real data, and never treat a successful `ldapwhoami` as sufficient verification of permissions.

## 7. Configuring Spring Boot/Spring LDAP After Bootstrapping

Gradle Kotlin DSL example using Spring Data LDAP:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
```

In a Maven/Gradle project using the Spring Boot BOM, let dependency management resolve compatible versions. An appropriate `ContextSource` is auto-configured when required dependencies and auto-configuration conditions are met; if the application defines a custom `LdapContextSource` bean, ensure it does not conflict.

### 7.1. `application.yml` for the Prepared LDAP Directory

```yaml
spring:
  ldap:
    urls: "${LDAP_URL:ldaps://ldap-test.example.org:636}"
    base: "${LDAP_BASE_DN:dc=example,dc=org}"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
```

Example environment variables **for test/local use only**:

```text
LDAP_URL=ldaps://ldap-test.example.org:636
LDAP_BASE_DN=dc=example,dc=org
LDAP_BIND_DN=uid=ldap-reader,ou=service-accounts,dc=example,dc=org
LDAP_BIND_PASSWORD=<test-secret-from-your-secret-store>
```

This illustrates configuration, not a requirement to store variables in repository files. In production, supply secrets via the deployment platform's security mechanism.

`spring.ldap.urls` points to the **server/endpoint**, `spring.ldap.base` specifies the **client-side naming root**, and `spring.ldap.username` is the **bind identity**. Check all three separately. Changing `spring.ldap.base` does not alter ACLs or where entries physically reside on the server.

### 7.2. Running a Smoke Query with `LdapTemplate`

Once the server, account, and data are ready, you can verify access using the application's service account:

```java
import java.util.List;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class DirectorySmokeService {

    private final LdapTemplate ldapTemplate;

    public DirectorySmokeService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findAliceUid() {
        return ldapTemplate.search(
            "ou=people", // relative to spring.ldap.base
            "(&(objectClass=inetOrgPerson)(uid=alice))",
            attrs -> (String) attrs.get("uid").get()
        );
    }
}
```

With the fixture and allowing ACLs, `findAliceUid()` returns a list containing `"alice"`. If not found, a Search against a valid base may return an empty list; however, TLS, bind, schema, permission, or missing-base errors can throw exceptions. Do not catch all errors and return an empty list, as that hides configuration root causes.

In the example, the filter uses a fixed value. If the UID comes from user input, you must use **`LdapQueryBuilder` or `EqualsFilter`** to escape values according to LDAP filter syntax instead of concatenating `"(uid=" + input + ")"`.

### 7.3. Relative DNs and Repository IDs

An LDAP ODM entity can be declared as follows:

```java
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
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String value) { this.commonName = value; }

    public String getSurname() { return surname; }
    public void setSurname(String value) { this.surname = value; }
}
```

Repository:

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
}
```

When the client base is configured as `dc=example,dc=org`, the DN used as the ID can be expressed relatively:

```java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

Name aliceId = new LdapName("uid=alice,ou=people");
var result = personRepository.findById(aliceId);
```

Here `personRepository` represents an injected `PersonRepository` bean. Verify the mapping and DN conventions of your active configuration. To create a new entry via a repository with its DN derived from RDN attributes, additional mappings such as `@DnAttribute` are required per entity design; the example above only illustrates **reading** and mapping an existing entry.

## 8. TLS, Networking, and Truststores Must Be Ready Before Binding

Use LDAPS/StartTLS whenever sending credentials or sensitive data over a network; **never use unencrypted simple bind** in real environments.

- **LDAPS** establishes TLS immediately upon opening the connection, typically using `ldaps://hostname:636`.
- **StartTLS** opens a standard LDAP connection and upgrades to TLS before binding; it is not enabled automatically just because the URL is `ldap://hostname:389`.
- **The Java truststore** must trust the appropriate CA and verify the LDAP server certificate's hostname. A self-signed certificate retrieved directly from an endpoint without verifying its origin should not be imported merely to bypass an error.
- **Network policies/firewalls** must permit the application to reach the LDAP endpoint/port without unnecessarily opening access to the entire network.
- **Credentials** should be loaded from a secret store and follow a rotation policy.

A verification command run from the machine hosting the application:

```bash
openssl s_client \
  -connect ldap-test.example.org:636 \
  -servername ldap-test.example.org \
  -CAfile approved-ldap-ca.pem \
  -verify_hostname ldap-test.example.org \
  -verify_return_error
```

This command only demonstrates **LDAPS** and requires a CA file verified through a trusted channel. A successful TLS handshake does not prove the bind DN/password or ACLs are right; those require separate checks.

If a test server listens only on plaintext LDAP, confine it to an isolated network and **do not carry** insecure settings over to production.

## 9. End-to-End Testing: From Fixture to Query

A bootstrap and verification workflow can be organized in sequence:

```mermaid
flowchart TD
    A["Verify naming context and schema"] --> B["Create OUs: people, groups, service-accounts"]
    B --> C["Provision service account and ACLs per business needs"]
    C --> D["Load sample LDIF into test directory"]
    D --> E["Verify TLS, bind, and entry reads with ldapsearch"]
    E --> F["Configure Spring ContextSource"]
    F --> G["Verify LdapTemplate / repositories"]
    G --> H["Verify status, permissions, and error handling"]
```

### 9.1. What to Assert

| Test | Expected State / Outcome |
| --- | --- |
| Root entry exists | `base`-scoped Search at `dc=example,dc=org` returns the exact entry |
| OUs are present | `ou=people`, `ou=groups`, `ou=service-accounts` exist |
| User fixture is valid | `uid=alice`, `cn`, `sn`, `objectClass=inetOrgPerson` exist |
| Group fixture is right | `cn=reviewers` contains Alice's full DN in `uniqueMember` |
| Service account bind | `ldapwhoami` authenticates successfully using the test account |
| Read permissions | `ldapsearch` under the app bind account reads permitted attributes |
| Write permissions restricted | Read-only account cannot modify out-of-scope entries; test against a dedicated test DN |
| Spring ContextSource base | `LdapTemplate.search("ou=people", ...)` reads the right branch |
| Repository lookup | `findById(Name)` retrieves Alice's entry without needing global UIDs |
| Non-matching search | Filter for a nonexistent UID returns empty when base is valid |
| Schema rejects errors | Creating an `inetOrgPerson` missing required attributes is rejected when schema validation is enabled |
| Credential/TLS error | Application surfaces bind/handshake errors distinctly rather than pretending "user not found" |

You can use embedded LDAP or Testcontainers for integration tests, but you must verify compatible behavior with your actual LDAP server; a mocked `LdapTemplate` cannot verify schemas or ACLs. Across Active Directory, OpenLDAP, and UnboundID, certain objectClasses, attributes, and ACL mechanisms may differ.

### 9.2. Common Errors

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| `noSuchObject` during import or search | Parent entry missing, wrong suffix, or duplicated relative/absolute DN | Inspect the DN tree and parent-before-child creation order |
| `entryAlreadyExists` during import | Root/OU already exists or fixture was run twice | Split fixtures, use a clean server, or perform a controlled reset |
| `objectClassViolation` | Missing `sn` or `cn`, invalid objectClass combination, or different vendor schema | Check the schema, keep validation enabled, and fix the record |
| `invalidCredentials` / result code `49` | Wrong bind DN or password, or account locked/expired | Check identity, secret, and account status |
| `insufficientAccessRights` / result code `50` | Bind succeeded, but ACL denies the operation | Adjust least-privilege approved permissions; do not swap in an admin account |
| `PKIX path building failed` | Truststore missing CA or server sending incomplete certificate chain | Verify CA chain, hostname, and truststore file |
| Search unexpectedly returns empty | Scope/filter mismatch, ACL blocks search, or wrong OU | Test a minimal filter, compare DNs, and check actual permissions |
| Only `mail` is missing | Optional attribute is empty, not requested, or hidden by ACL | Check attribute selection and read permissions |
| Alice exists, but repository reads wrong | `@Entry.base`, `@Id Name`, `@Attribute` mapping, or base DN differs from fixture | Compare actual DN with client configuration |
| Works on laptop, fails in CI | Inconsistent port, DNS, cert, secret, or fixture | Use dynamic test environment/ports and test from the CI runtime |

Do not broaden service account permissions or disable TLS/schema validation just to get past a configuration error. Identify the exact error layer (network, TLS, bind, DN, ACL, schema, filter) to fix it properly.

## 10. Integrating Directory Setup into Deployment Workflows

In **dev/test environments**, you can initialize the directory from LDIF on each suite run: create the naming context, create OUs, seed users/groups, provision test accounts, verify, and clean up afterward.

In **staging/production**, management must be much more cautious:

1. **Design the namespace** and confirm the suffix/base DN managed by the directory operations team; avoid creating conflicting OUs or colliding with existing data.
2. **Approve schemas and ACLs** prior to deployment; permit only necessary objectClasses and attributes.
3. **Provision environment-specific service accounts** with an owner, scoped permissions, secret delivery mechanism, and rotation schedule.
4. **Manage LDIF changes under review**: know beforehand which DNs will be created/modified, with backups and a rollback plan; never run test fixtures against production.
5. **Verify network/TLS paths** from real containers/pods/VMs before routing application traffic.
6. **Smoke test with the real bind identity** using a lightweight query on a known DN.
7. **Audit and monitor** bind, timeout, TLS, search, and schema errors; never log passwords or full user attributes.
8. **Verify replication behavior**: a write to one node may not appear immediately on another replica; applications must not assume instant cluster-wide consistency.

When granting CRUD write permissions, entry creation, modification, and deletion must be constrained to approved branches and attributes. A sequence of operations modifying multiple entries **does not automatically gain ACID transactions** just because it is invoked through a Spring Data LDAP repository.

## 11. Self-Check Questions

1. How does `dc=example,dc=org` in LDAP server configuration differ from Spring Boot's `spring.ldap.base`?
2. Why can a search base of `"ou=people"` work when `spring.ldap.base="dc=example,dc=org"`? What happens if you pass a full DN to an API expecting a relative DN?
3. Is the service account's Bind DN the search base or the DN of the user being searched? Explain.
4. Why doesn't a successful `ldapwhoami` prove the account can read `mail` or update `uniqueMember`?
5. In LDIF, why must parent OUs exist before the `uid=alice` entry? When should the `dc=example,dc=org` record be omitted?
6. Why must an `inetOrgPerson` entry obey the `person` schema regarding `cn`, `sn`, and `objectClass`?
7. Distinguish between an LDIF content record and a change record; which tools are used to import initial data or apply modifications?
8. When creating a `groupOfUniqueNames` group, what data type must `uniqueMember` values normally be? Why not use `"alice"` instead of a DN?
9. If Search returns empty, how do you check base DN, scope, filter, and ACLs before concluding the data does not exist?
10. Why shouldn't a production service account have admin rights or have its password stored in committed LDIF files?
11. What conditions are required beyond `spring.ldap.urls=ldaps://...` to authenticate the server and bind securely?
12. Write an integration test verifying that Alice's entry can be read using `LdapTemplate` after importing the fixture.

## 12. Summary

To bootstrap a reliable Spring Data LDAP application, **identify the right naming context/base DN**, design OU branches for users, groups, and service accounts, **provision a bind identity with least privilege**, and prepare **schema-compliant LDIF** loaded into the appropriate directory. Then verify with `ldapsearch`/`ldapwhoami`, configure Spring Boot's `ContextSource`, and run a real query through `LdapTemplate` or a repository.

Keep the layers distinct: **configuring the client base does not create entries**, **a successful bind does not prove sufficient ACLs**, and **syntactically valid LDIF is not guaranteed to satisfy the server schema**. Once these three foundations are prepared and verified consistently, lessons on searching, safe filtering, CRUD, entry mapping, and LDAP testing will stand on solid ground.

### References

- [RFC 4511 — LDAPv3 Protocol: Bind, Search, Add, Modify, and Delete](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4512 — LDAP Directory Information Models and Naming Contexts](https://www.rfc-editor.org/rfc/rfc4512).
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513).
- [RFC 2849 — The LDAP Data Interchange Format (LDIF)](https://www.rfc-editor.org/rfc/rfc2849).
- [Spring Boot Reference — LDAP Support](https://docs.spring.io/spring-boot/reference/data/nosql.html).
- [Spring LDAP Reference — Basic Usage](https://docs.spring.io/spring-ldap/reference/basic-usage.html).
- [Spring Data LDAP Reference — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html).
