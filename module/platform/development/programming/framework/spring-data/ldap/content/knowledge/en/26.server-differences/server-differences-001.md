# OpenLDAP: Schema, ACLs, and LDIF Data for a Learning Environment

**OpenLDAP** is a server implementation of the LDAP protocol commonly used for learning about directories and testing Java applications. With **Spring Data LDAP**, an application can map entries to Java objects and query them using repositories; however, actual results are still governed by the **schema**, **access control lists (ACLs)**, **Distinguished Name (DN)** structure, and the data loaded into the LDAP server.

This lesson guides you through building a small, reproducible OpenLDAP directory using **LDIF**, understanding why a schema accepts or rejects an entry, configuring restricted read ACLs for an application, and verifying behavior with command-line tools before connecting **LdapTemplate** or a **Spring Data LDAP Repository**. The examples use a fictional domain **dc=lab,dc=example** and a read-only service account; all passwords and certificates must be configured separately for your practice environment.

## 1. How Does OpenLDAP Differ from an LDAP Query API?

LDAP is the protocol for communication between a client and a directory server. **OpenLDAP slapd** is an LDAP server implementation responsible for storing entries, enforcing schemas, authenticating binds, evaluating ACLs, and processing search/modify operations.

~~~mermaid
flowchart TB
    A["Java service / Spring Data LDAP repository"] --> B["Spring LDAP: LdapTemplate, ContextSource"]
    B --> C["JNDI LDAP provider"]
    C --> D["OpenLDAP slapd"]
    D --> E["Schema: objectClass, attributeType, matching rule"]
    D --> F["ACL: who can read / write / authenticate"]
    D --> G["MDB database: entries and DNs"]
    H["LDIF: data / configuration changes"] --> D
~~~

In a learning context, it is important to distinguish:

| Component | Function | Example |
| --- | --- | --- |
| **DIT** (Directory Information Tree) | Hierarchical tree structure of entries | dc=lab,dc=example → ou=people → uid=linh |
| **Schema** | Defines object classes, attributes, and constraints | inetOrgPerson requires cn and sn via its inheritance chain |
| **ACL** (Access Control List) | Determines which identity can read/modify which content | uid=reader can search users but cannot modify mail |
| **LDIF** (LDAP Data Interchange Format) | Text format describing entries or directory change commands | Loading a user with ldapadd |
| **Backend** | Server-side data storage mechanism | MDB is the common backend in modern slapd deployments |
| **JNDI / Spring LDAP / Spring Data LDAP** | Java client API to connect, search, and modify entries | LdapTemplate.search, LdapRepository.findByUid |

**Schema answers: "Is this entry valid?" ACL answers: "Is this identity allowed to perform that operation?"** An entry can be completely schema-compliant yet still unreadable due to an ACL. Conversely, even an administrative account with full permissions cannot save data that violates the schema, except under special configurations not used in this lesson.

## 2. Designing the Directory Tree for the Practice Lab

Suppose the directory is used to experiment with looking up staff and development groups:

~~~text
dc=lab,dc=example
├── ou=people
│   ├── uid=linh
│   └── uid=an
├── ou=groups
│   └── cn=developers
└── ou=services
    └── uid=reader
~~~

Each line in the tree corresponds to an **entry** with a full DN. For example:

- **uid=linh,ou=people,dc=lab,dc=example** is the DN of user Linh.
- **uid=linh** is the RDN of that entry; the part after it is the parent entry's DN.
- **ou=people,dc=lab,dc=example** is the staff search branch.
- **uid=reader,ou=services,dc=lab,dc=example** is the service account used by Spring to bind and query.

Do not use **uid** as a globally guaranteed unique identifier across the entire directory: uniqueness of a **DN** is only guaranteed within the existing tree structure; two entries under two different OUs can have the same uid if system policy permits. If an application requires uid to be unique across multiple branches, separate validation rules or constraints must be applied.

## 3. OpenLDAP Schema: objectClass and Attributes

An LDAP schema describes **attributeTypes**, **objectClasses**, and **matching rules**. For entries, the three most commonly encountered rules are:

1. **MUST**: required attributes, including required attributes inherited from parent classes.
2. **MAY**: attributes that are allowed but not required.
3. **objectClass classification**: typically consists of one compatible **STRUCTURAL** class chain and can be combined with **AUXILIARY** classes to add capabilities; **ABSTRACT** classes such as **top** sit in the inheritance chain.

Some common built-in objectClasses in the default schema:

| objectClass | Type / Purpose | Attributes to Remember |
| --- | --- | --- |
| **top** | Abstract, root of the inheritance tree | objectClass |
| **domain** | Structural, represents a domain | dc |
| **dcObject** | Auxiliary, adds the domain component attribute | dc |
| **organization** | Structural, unit/organization | o |
| **organizationalUnit** | Structural, organizational branch | ou |
| **person** | Structural, person-type entry | cn, sn |
| **organizationalPerson** | Structural, extends person | Inherits cn, sn |
| **inetOrgPerson** | Structural, extends organizationalPerson | Commonly uses uid, mail; still requires cn, sn |
| **groupOfNames** | Structural, group containing member DNs | cn and at least one member value |

**Note on the root schema:** In the LDIF below, the root entry uses **organization + dcObject**, not the **domain** objectClass alongside **organization** as two independent structural classes. Combining incompatible structural classes will be rejected.

The schema for **inetOrgPerson** is typically provided via the core/cosine/inetorgperson schema sets, depending on the packaging and how OpenLDAP is deployed. Verify that they are loaded before creating data. With dynamic **cn=config** configuration, schemas may appear under **cn=schema,cn=config**.

### 3.1. Why Does inetOrgPerson Require cn and sn?

Consider an entry:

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
~~~

The **inetOrgPerson** class inherits **organizationalPerson → person**. Because **person** requires **cn** and **sn**, omitting **sn** typically leads to an **objectClassViolation** schema error (LDAP result code 65). Conversely, an entry using only **organizationalUnit** does not need those personnel attributes.

The schema also defines how attributes are compared (for example, matching rules for uid or cn), value types, and multi-value rules. Therefore, search behavior cannot be inferred purely from Java string comparison semantics.

### 3.2. An objectClass Is Not Equivalent to a Java Class

In Spring Data LDAP, the **@Entry** annotation declares the set of objectClasses matching an LDAP entry; **@Attribute** maps an attribute to a Java field. Even when names match, objectClass belongs to the **LDAP schema**, while a Java class belongs to the **application domain model**. Adding a new field to a DTO does not make OpenLDAP automatically add the corresponding attributeType: to store attributes outside the current schema, you must choose an already-permitted attribute or extend the schema properly.

In a learning environment, prefer standard attributes such as uid, cn, sn, and mail before defining custom schemas. When a custom schema is needed, you must assign a non-conflicting **OID**, choose the proper syntax/matching rules, and follow a dedicated schema change procedure.

## 4. Preparing OpenLDAP for Data Import

The examples assume an **OpenLDAP slapd** instance is running with the following conditions:

- **Suffix/base DN:** dc=lab,dc=example.
- **Data administration account:** cn=admin,dc=lab,dc=example (or another rootDN configured in your actual environment), with write permission to the suffix.
- **Endpoint:** ldaps://ldap.lab.example:636, with a valid certificate trusted by the client machine.
- **Schema:** **organizationalUnit**, **inetOrgPerson**, and **groupOfNames** classes are loaded.
- **Client tools:** ldapadd, ldapsearch, ldapmodify, ldapwhoami, ldappasswd, and ldapcompare from the OpenLDAP client tools suite.

All shell commands below use Bash syntax on Linux/macOS. If running on PowerShell, adjust environment variable declarations and parameter passing accordingly.

~~~bash
export LDAP_URI='ldaps://ldap.lab.example:636'
export BASE_DN='dc=lab,dc=example'
export ADMIN_DN='cn=admin,dc=lab,dc=example'
export READER_DN='uid=reader,ou=services,dc=lab,dc=example'
~~~

TLS/truststore configuration must be set up properly before binding. You can use **LDAPTLS_CACERT** to specify the trusted CA file for the OpenLDAP client:

~~~bash
export LDAPTLS_CACERT='/path/to/lab-ca.crt'
~~~

Do not use options that disable TLS certificate verification in a security-focused lab. If the lab only runs LDAP on loopback, you can start in an isolated environment and configure StartTLS/LDAPS before sending credentials over the network.

**Checking whether the LDAP server responds:** The Root DSE can usually be queried without knowing the base DN:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -s base -b "" namingContexts supportedLDAPVersion
~~~

Actual Root DSE attributes depend on the server and ACL policy. Expected output may include **namingContexts: dc=lab,dc=example**; if not shown, check connectivity, permissions, and configuration before importing data.

## 5. Creating the Sample Data LDIF

Create a file named **lab-data.ldif** with the following content. This is the LDIF format for **ldapadd** (containing new entries), not a file for modifying ACLs:

~~~ldif
dn: dc=lab,dc=example
objectClass: top
objectClass: organization
objectClass: dcObject
dc: lab
o: LDAP Training Lab

dn: ou=people,dc=lab,dc=example
objectClass: top
objectClass: organizationalUnit
ou: people
description: Training users

dn: ou=groups,dc=lab,dc=example
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: ou=services,dc=lab,dc=example
objectClass: top
objectClass: organizationalUnit
ou: services

dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@lab.example
description: Java application developer

dn: uid=an,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@lab.example
description: LDAP integration tester

dn: cn=developers,ou=groups,dc=lab,dc=example
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=lab,dc=example
member: uid=an,ou=people,dc=lab,dc=example
description: Development team

dn: uid=reader,ou=services,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: reader
cn: LDAP Reader
sn: Reader
description: Read only service identity for Spring application
~~~

Entries are ordered **parent first, child after**. If the server has already created the **dc=lab,dc=example** entry, remove that root entry block from the import file to avoid an **entryAlreadyExists** error, while keeping the base DN consistent with the server configuration. Do not re-run the entire **ldapadd** file on an already populated directory; if you want to repeat the lesson from scratch, restore a clean lab environment.

Notable characteristics of this dataset:

1. The **ou=people** branch contains two **inetOrgPerson** entries with both **cn** and **sn**.
2. The **groupOfNames** group has **member** values as **full DNs** of users, not bare uids. **groupOfNames** must have at least one **member**.
3. The **reader** service account is represented as a regular entry and does not yet have a **userPassword**. The password will be set interactively in the next step; do not place plaintext passwords in the LDIF file.
4. Sample values are ASCII-only so they can be copied directly. For Unicode values such as Vietnamese names with diacritics, standard LDIF uses base64 representation when a value cannot be represented as a SAFE-STRING per the specification; LDIF export tools may automatically format these using the **cn:: ...** syntax.

### 5.1. Importing Data

~~~bash
ldapadd -x -H "$LDAP_URI" \
  -D "$ADMIN_DN" -W \
  -f lab-data.ldif
~~~

**-x** requests simple authentication; **-D** is the bind DN; **-W** prompts for the password interactively; **-f** specifies the LDIF file. The command must be run using an account with permission to add entries under the corresponding branches.

Then verify:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$ADMIN_DN" -W \
  -b "$BASE_DN" -s sub \
  '(objectClass=inetOrgPerson)' dn uid cn sn mail
~~~

The expected results include users **linh**, **an**, and the service entry **reader**, because all three use the **inetOrgPerson** objectClass. To retrieve only users under the staff branch, change **-b** to **ou=people,dc=lab,dc=example**.

### 5.2. Setting a Bind Password Without Storing Plaintext in LDIF

~~~bash
ldappasswd -x -H "$LDAP_URI" \
  -D "$ADMIN_DN" -W -S \
  "$READER_DN"
~~~

**-S** prompts interactively for the new password; **-W** prompts for the admin password to bind. This operation uses the LDAP Password Modify Extended Operation, which must be supported and permitted by the server; in some configurations, permission for password changes also depends on server policy. If your environment does not support this operation, an administrator can generate a hash using **slappasswd** and update **userPassword** through an appropriate administrative mechanism. Do not record passwords in shell history using **-w** or **-s** in shared examples.

Verify that the bind succeeds:

~~~bash
ldapwhoami -x -H "$LDAP_URI" \
  -D "$READER_DN" -W
~~~

The output typically looks like **dn:uid=reader,ou=services,dc=lab,dc=example**. A successful bind only confirms identity; it **does not prove** the account can read staff entries. Read permissions depend on the ACLs in the next section.

## 6. OpenLDAP ACLs: Granting Permissions by DN, Attribute, and Operation

An **Access Control List (ACL)** in OpenLDAP describes **which resource** can be accessed by **which identity** with **what level of permission**. With dynamic **cn=config** configuration, ACLs are typically stored in the **olcAccess** attribute of the corresponding database entry. Traditional **slapd.conf** syntax expresses the same concept with a different declaration format.

Common access levels, from lowest to highest:

| Level | Practical Meaning |
| --- | --- |
| **none** | No access. |
| **disclose** | May reveal minimal information about existence/errors; no read permission. |
| **auth** | Sufficient permission for authentication operations; does not allow reading the password itself. |
| **compare** | Allows performing attribute comparisons. |
| **search** | Allows using attributes to select entries in searches. |
| **read** | Allows retrieving the values of granted attributes/entries. |
| **write** | Allows modifying data within the granted scope. |
| **manage** | Administrative level above regular access permissions. |

Access levels are ordered and used in ACL expressions; checks on special pseudo-attributes such as **entry** and **children** are also important for create, delete, and rename (DN change) operations.

### 6.1. Read-Only Rules for the Spring Application

Lab objectives:

- The **reader** account can read **ou=people**, **ou=groups**, and necessary metadata, but cannot see **userPassword** or modify attributes.
- Users can authenticate with their personal password and, in this example, read their own entry.
- Unauthenticated identities cannot browse the user list; they only have **auth** access to **userPassword** to perform a bind.
- The database's **rootDN** administrative account is reserved solely for lab administration and is not placed in the Java application configuration.

Before modifying ACLs, identify the exact **database config DN** using **cn=config** administrative privileges. On a system configured with local SASL EXTERNAL:

~~~bash
ldapsearch -LLL -Y EXTERNAL -H ldapi:/// \
  -b cn=config '(olcDatabase=*)' dn olcSuffix
~~~

For example, a system might return **dn: olcDatabase={1}mdb,cn=config** with **olcSuffix: dc=lab,dc=example**; the index **{1}** and backend type depend on the installation. **Do not assume this entry name is fixed.**

Create the **acl-lab.ldif** file below, replacing the DN on the first line with the actual database entry containing the lab suffix:

~~~ldif
dn: olcDatabase={1}mdb,cn=config
changetype: modify
replace: olcAccess
olcAccess: {0}to attrs=userPassword by self write by anonymous auth by * none
olcAccess: {1}to dn.subtree="ou=people,dc=lab,dc=example" by dn.exact="uid=reader,ou=services,dc=lab,dc=example" read by self read by * none
olcAccess: {2}to dn.subtree="ou=groups,dc=lab,dc=example" by dn.exact="uid=reader,ou=services,dc=lab,dc=example" read by * none
olcAccess: {3}to * by dn.exact="uid=reader,ou=services,dc=lab,dc=example" read by * none
~~~

**The order of olcAccess lines is part of the security behavior.** In each rule, OpenLDAP evaluates the **to** clause to identify the resource and the **by** clauses to identify the accessing identity. Under default ACL evaluation, the first matching rule typically determines the outcome; therefore, the rule protecting **userPassword** must appear before broad read rules. Rules granting access to **uid=reader** compare against the authenticated **bind DN**, not a **uid** value supplied in an application filter.

Specific meaning:

| Rule | Scope | Behavior |
| --- | --- | --- |
| **{0}** | userPassword on all entries | Entry owner can change their own password; anonymous only has auth access; other identities cannot read the password. |
| **{1}** | people branch | Reader can read; users can read their own entry; other subjects are denied. |
| **{2}** | groups branch | Reader can read; all other subjects are denied. |
| **{3}** | Remaining entries/attributes | Reader can read what was not blocked earlier; other subjects are denied. |

**Caution with replace:** **replace: olcAccess** replaces all existing ACLs on the selected database. Perform this only on a **dedicated lab database** after backing up the configuration; do not copy this configuration onto a production directory or a shared database. If ACLs already exist, merge the rules according to your actual policy instead of replacing everything.

Apply from the machine running slapd (or an environment with **cn=config** admin access over a local socket):

~~~bash
ldapmodify -Y EXTERNAL -H ldapi:/// \
  -f acl-lab.ldif
~~~

Some packages do not enable **ldapi:///** or do not map peer credentials to config admin privileges. In those cases, use whichever **cn=config** administrative method is valid in that environment. **cn=config** is the configuration tree; **dc=lab,dc=example** is the data tree. The **cn=admin,dc=lab,dc=example** account does not implicitly have permission to modify **cn=config**.

Review the configuration after applying:

~~~bash
ldapsearch -LLL -Y EXTERNAL -H ldapi:/// \
  -b 'olcDatabase={1}mdb,cn=config' -s base olcAccess
~~~

Replace the base DN in the command above with the database DN you found earlier. If the configuration is rejected, inspect slapd diagnostics, rule syntax, ACL ordering, and the privileges of the config admin account.

### 6.2. Why Read and Write Permissions Are Not a Repository Concern

Spring Data LDAP may expose **save(...)**, **delete(...)**, and query methods for the same entity, but execution permissions remain enforced by the server. With the **reader** bind account, calling **repository.save(...)** to modify an entry under **ou=people** will be rejected by the server if the ACL only grants **read**. The application must handle access errors and should never silently fall back to rootDN to "fix" the error.

Some operations require permissions on parent entries or on **entry/children** at the LDAP level, so expanding ACLs for writes cannot simply be done by changing **read → write** on a single attribute. Build and test a dedicated write policy if you need to practice CRUD operations.

## 7. Testing ACLs with the OpenLDAP Client

After loading data, setting the password, and applying ACLs, run checks using the exact **reader DN** that the Java application will use.

### 7.1. Querying a User Successfully

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -b "ou=people,$BASE_DN" -s sub \
  '(&(objectClass=inetOrgPerson)(uid=linh))' \
  dn uid cn sn mail
~~~

Expected result: one entry **uid=linh,ou=people,dc=lab,dc=example** with **uid**, **cn**, **sn**, and **mail**. For filters built from dynamic user input, the Java application must use JNDI parameters or the Spring LDAP query builder to prevent **LDAP filter injection**, rather than concatenating arbitrary strings inside filter parentheses.

### 7.2. Confirming Passwords Cannot Be Read

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -b "uid=linh,ou=people,$BASE_DN" -s base \
  '(objectClass=*)' userPassword
~~~

Reader must not receive the **userPassword** value because rule **{0}** restricts access to this attribute. The output may show the DN without **userPassword**, or be subject to other visibility restrictions depending on the server. Hiding **userPassword** is necessary even when the server stores passwords as hashes.

### 7.3. Confirming Unauthenticated Users Cannot Browse the Directory

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -b "ou=people,$BASE_DN" -s sub \
  '(uid=linh)' dn cn mail
~~~

Under the sample ACLs, anonymous queries cannot read user information. The LDAP server may return an empty result or an authorization error depending on how information is concealed. Do not infer that an entry does not exist solely from a query restricted by ACLs.

### 7.4. Confirming Reader Cannot Modify mail

Create a file named **change-mail.ldif**:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
changetype: modify
replace: mail
mail: changed@lab.example
~~~

Attempt the operation with the reader account:

~~~bash
ldapmodify -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -f change-mail.ldif
~~~

Expected result: **Insufficient access** (typically LDAP result code **50**). Verify with ldapsearch that **mail** remains unchanged. Only run a successful update with the admin account if you need to demonstrate an intentional write in the lab.

### 7.5. Checking Group Membership

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$READER_DN" -W \
  -b "ou=groups,$BASE_DN" \
  '(&(objectClass=groupOfNames)(cn=developers))' \
  dn cn member
~~~

The two **member** values should be the DNs of **linh** and **an**. **OpenLDAP does not automatically generate a memberOf attribute on user entries just because groupOfNames lists a member.** The **memberOf** backlink mechanism depends on configuring an overlay/extension; to inspect groups with this sample dataset, query the group entry via its **member** attribute.

## 8. Direct Connection to Spring Data LDAP

In this lesson, OpenLDAP is the **LDAP server**; Spring LDAP/Spring Data LDAP is the **client API** in the Java application. Spring can initialize **ContextSource** and repositories from a configuration like this:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.lab.example:636
    base: dc=lab,dc=example
    username: uid=reader,ou=services,dc=lab,dc=example
    password: ${LDAP_BIND_PASSWORD}
~~~

The **LDAP_BIND_PASSWORD** environment variable holds only the reader password—never use the admin password. The JVM truststore must be configured so Java can verify the TLS certificate. Running **ldapsearch** successfully on your development machine does not guarantee the JVM has the same truststore configuration.

Example entity using LDAP ODM annotations and a repository:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class Person {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String mail;

    // Constructors, getters/setters omitted.
}
~~~

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<Person> {
    Optional<Person> findByUid(String uid);
}
~~~

The **dn** field is a hierarchical LDAP identifier, not an auto-incrementing numeric ID. **@Entry(base = "ou=people")** is a relative DN from the **ContextSource** base; do not append **dc=lab,dc=example** twice. Depending on your project setup, enable repository scanning (for example **@EnableLdapRepositories**) and include the appropriate Spring LDAP/Spring Data LDAP dependencies.

For **PersonRepository.findByUid("linh")**:

1. Spring Data LDAP constructs the query from the mapping metadata and filter.
2. Spring LDAP obtains a context from **ContextSource** and communicates with OpenLDAP via JNDI.
3. OpenLDAP checks the **reader bind identity**, **ACLs**, **schema**, and data under **ou=people**.
4. The matching entry is mapped to a **Person**. Some attributes may not be returned if restricted by ACLs.

If you want more explicit control over the query, use **LdapTemplate** and the query builder:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class DirectoryLookup {
    private final LdapTemplate ldapTemplate;

    public DirectoryLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNamesByUid(String uid) {
        return ldapTemplate.search(
            query().base("ou=people").where("uid").is(uid),
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get()
        );
    }
}
~~~

**query().where("uid").is(uid)** builds the filter and escapes values properly for the context. Because the base is already configured on ContextSource, the query only needs **ou=people**. If schema or ACLs cause an entry to lack **cn** in the result, the mapper must handle the missing attribute according to business requirements.

### 8.1. Why Can CRUD Fail Even When the Entity Is Correct?

| Situation | Issue in OpenLDAP | What to Check |
| --- | --- | --- |
| **findByUid** returns empty | Wrong base DN, scope, filter, or entry hidden by ACL | Compare with ldapsearch using the same bind DN and base |
| **save** reports schema violation | Missing cn/sn, mismatched objectClass, disallowed attribute | Cross-check the LDIF entry and server schema |
| **save/delete** reports insufficient access | Reader bind only has read permission | Separate a write account with least privilege or keep the lab read-only |
| **save** creates an unexpected DN | Wrong RDN, base, or **@Id** mapping | Inspect the entry's actual DN and @Entry configuration |
| Adding a group fails | groupOfNames is missing a member attribute | Provide at least one member DN |
| Querying groups shows no memberOf | memberOf overlay is not enabled/applied | Query the member attribute of groupOfNames |

When debugging Spring LDAP, prioritize reproducing the issue with **ldapsearch/ldapmodify using the same DN and endpoint**. Testing commands with an admin account often masks ACL errors that the real application encounters.

## 9. Distinguishing OpenLDAP from Other LDAP Servers

The LDAP protocol defines common concepts, but server products can differ in **default schemas**, **ACLs**, **account DNs**, **group attributes**, **synchronization mechanisms**, and **configuration management**.

| Aspect | OpenLDAP in This Lab | What to Note on Other Servers |
| --- | --- | --- |
| Staff schema | inetOrgPerson and attributes per loaded RFC/schemas | May have custom objectClasses/attributes; some attributes may not exist or have different constraints |
| Access control | olcAccess on the database in cn=config | ACL syntax and placement can be completely different |
| Configuration management | cn=config or legacy slapd.conf | Other servers do not necessarily have an OpenLDAP-style cn=config |
| Groups | groupOfNames, member holding DNs | Group/backlink attributes may differ; memberOf is not guaranteed to be available |
| Passwords | userPassword; bind and Password Modify per server policy | Authentication methods, password changes, and password policies may differ |
| Search indexes | Configurable **olcDbIndex** for MDB | Index types and filter optimization capabilities vary |

Do not write Java code that implicitly depends on **olcAccess**, **olcDbIndex**, or **memberOf** when an application must run across multiple directory products. Keep server-specific configuration tailored to each environment and rely on attributes/filters actually supported by the target deployment.

## 10. Common Errors During Practice

| Result / Status | Typical Cause | Resolution |
| --- | --- | --- |
| **No such object** (32) | Parent DN has not been created or base DN is incorrect | Check the suffix and import parent entries first |
| **Invalid DN syntax** (34) | Malformed DN syntax, missing RDN escaping | Review the DN and use the **LdapName/Rdn** API when building DNs in Java |
| **Invalid credentials** (49) | Wrong bind DN, password, or authentication method | Check LDAP_URI, bind DN, and password; do not log passwords |
| **Insufficient access rights** (50) | ACL does not permit search/read/write | Test with the exact bind DN and inspect olcAccess |
| **Object class violation** (65) | Missing MUST attribute, invalid objectClass, or wrong inheritance chain | Check cn/sn, group members, and loaded schemas |
| **Entry already exists** (68) | The same DN was already imported earlier | Do not re-import duplicates; use ldapmodify for updates |
| **Unavailable / connect error** | LDAP service not running, wrong DNS/port, TLS failure | Check endpoint and TLS certificate trust |
| **Found with admin but not with reader** | Different ACL permissions or base for the application account | Compare the same query across both bind identities |

Some error codes are **LDAP result codes**, which may be translated into different exceptions as they pass through JNDI and Spring LDAP. An empty search result does not always mean the entry does not exist: an ACL may hide the entry, or the filter/base DN may not match.

### Integration Tests Worth Running

In a lab directory that can be reinitialized with LDIF, run at least these scenarios:

1. **Valid data:** import the full tree and verify two employees + one group via ldapsearch.
2. **Schema:** import an **inetOrgPerson** record missing **sn** in an isolated test environment and confirm the server rejects it.
3. **ACL read:** reader can read **cn/mail** but cannot read **userPassword**.
4. **ACL write:** reader fails to modify **mail**; re-reading confirms the data is unchanged.
5. **Filter:** querying **uid=linh** returns a result; input containing special characters must not alter the filter structure.
6. **Spring:** repository receives the **Person** with the expected DN, uid, cn, sn, and mail from the created dataset.
7. **TLS:** JVM trusts the valid certificate; connection is rejected when the certificate is invalid.

Automate spinning up the test server, loading the LDIF before each test suite, and tearing down the entire lab afterward. Repository mock tests only verify Java logic—they cannot prove that schema and ACLs on OpenLDAP behave correctly.

## 11. Security and Operating a Reproducible Lab

Even a lab should maintain a few core principles:

- **Use fake data only:** never copy real user information from a corporate directory.
- **Dedicated passwords:** never commit real passwords, password hashes, or TLS private keys to a shared repository.
- **Least privilege:** use **reader** for read-only applications; use the admin account only for initializing data and configuration.
- **Verified TLS:** LDAPS or StartTLS; do not send simple bind credentials over an unencrypted network.
- **Query limits:** in the application, configure a narrow base DN, size/time limits, and pagination when needed; on the server, configure indexes suited to common filters.
- **Careful ACL management:** changes should be tested on an isolated lab with rollback capability; pay special attention to **replace: olcAccess**.
- **Controlled reproducibility:** version control sample data LDIFs and lab configuration (without secrets); clearly document the suffix, required schemas, and test steps.

For OpenLDAP MDB, consider indexing frequently searched attributes such as **uid** and **objectClass**. Index configuration, query profiling, and optimization should be driven by actual needs: do not blindly index every attribute, as this increases storage and update overhead.

## 12. Review Questions and Takeaways

1. Why is **inetOrgPerson** invalid if **sn** is missing even though the class itself does not directly declare every required attribute?
2. Does **groupOfNames.member** store a uid or a DN? Why is **memberOf** not present by default on OpenLDAP users?
3. What is the difference between **rootDN**, the reader **bind DN**, and a user entry's DN?
4. If Spring Data LDAP can read uid but fails to modify mail, should you review the Java configuration or the server ACLs?
5. Why do the order of **olcAccess** rules and the distinction between **cn=config** and **dc=lab,dc=example** data matter?
6. When **repository.findByUid(...)** returns empty, how do you determine whether the cause is a DN/filter issue or missing permissions?
7. Why are Java tests using mock repositories insufficient to validate LDAP mapping and schema behavior?

**Takeaway:** **LDIF** provides reproducible data; **schema** validates entry structure; **ACLs** determine which identity can read and modify entries. Spring Data LDAP helps Java interact with a directory through repositories, yet every query and CRUD operation remains subject to OpenLDAP's rules. When designing a solid lab, align on the **suffix, DN, objectClass, sample data, bind account, TLS, and test scenarios** so learning outcomes can be observed, verified, and reproduced.
