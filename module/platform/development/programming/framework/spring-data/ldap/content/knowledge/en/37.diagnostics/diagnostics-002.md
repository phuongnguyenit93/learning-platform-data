# Connection Succeeds but Search Returns No Data

In **Spring Data LDAP** applications, a confusing failure mode often occurs: the LDAP configuration reports no errors, the service account **binds successfully**, yet **LdapRepository.findBy...(...)** returns empty results or **LdapTemplate.search(...)** receives an empty list. This is a diagnostic problem at the boundary between **connectivity**, **LDAP directory structure**, **search scope**, **filters**, **read permissions**, and **entry-to-Java-object mapping**.

The goal of this lesson in the **Diagnostics** chapter is to pinpoint the exact cause rather than randomly changing passwords or dependencies. You will establish a repeatable verification chain, compare **ldapsearch** with **LdapTemplate** and **Spring Data LDAP Repository**, distinguish empty results from exceptions, and protect credentials during investigation.

## 1. What Does a Successful Bind Actually Prove?

Before hunting for the cause, separate two operations:

1. **Bind:** The LDAP server accepts the client's identity and authentication method, for example DN **uid=reader,ou=services,dc=example,dc=org** with the correct password.
2. **Search:** The LDAP server processes the request using the **base DN**, **scope**, **filter**, requested attributes, and **access control list (ACL)** of the bound identity.

An account may authenticate validly yet be restricted to searching only one branch; it may also be allowed to search **uid** but not read **mail**. Therefore:

> **A successful bind does not mean a search will find entries or read every attribute.**

At the Spring layer, having the **LdapTemplate** bean initialized or the repository injected into a service proves even less than a successful bind: it only shows that the Java components are configured. Some actual connections are only opened when the first LDAP operation begins. To confirm that bind and search work, you must execute a real request against the directory.

### Required Inputs of a Search Operation

| Component | Example | What Happens If Wrong? |
| --- | --- | --- |
| **LDAP endpoint** | ldaps://ldap.example.org:636 | May hit the wrong directory/environment |
| **Bind identity** | uid=reader,ou=services,dc=example,dc=org | The account may not see the target branch |
| **Base DN** | ou=people,dc=example,dc=org | Searches the wrong tree or reports **noSuchObject** |
| **Scope** | SUBTREE | OBJECT/ONELEVEL may miss nested entries |
| **Filter** | (uid=linh) | Wrong value/attribute/objectClass yields empty results |
| **Requested attributes** | uid,cn,mail | Entry may be found without readable attributes |
| **Schema and data** | inetOrgPerson with uid=linh | Entry may exist but not match the condition |
| **ACLs and server limits** | reader has search/read rights | Entries may be hidden or results truncated |

The **DN** (Distinguished Name) locates an entry in the tree; **objectClass** together with the schema defines allowed/required attribute groups; the **LDAP filter** decides which entries satisfy the condition. In a **Spring Data LDAP** system, those concepts still govern everything even when Java code only calls a repository method.

## 2. Distinguishing Three Observable Failure Modes

Do not lump every symptom under "not found":

| Symptom | Possible Meaning | How to Verify |
| --- | --- | --- |
| **LDAP Search returns success with 0 entries** | Filter mismatch, wrong scope/base for the data, ACL hides entries, or wrong environment | Repeat the query via ldapsearch with the same bind DN |
| **No such object (LDAP result code 32)** | Base DN or target DN does not exist from the server's view; server may hide info depending on ACL | Check parent DN/Root DSE and query with a broader base |
| **Entry appears in ldapsearch but repository returns empty/unexpected** | Different base, mapping-generated filter, objectClass, repository scan, or Java logic | Compare LdapTemplate with repository on the same ContextSource |
| **Entry returned but missing an attribute** | Attribute not requested, ACL blocks read, schema/entry lacks it, or mapping mismatch | Explicitly request the attribute in ldapsearch; inspect mapper |
| **SizeLimitExceeded/TimeLimitExceeded or referral** | Results may be incomplete due to server limits or partitioning | Read LDAP result/exception, check search controls/referrals |
| **AuthenticationException/CommunicationException** | Actual bind/connection issue, distinct from empty search results | Check password, TLS, DNS, endpoint |

In Java, APIs may throw exceptions from JNDI and Spring LDAP rather than returning an empty list. When diagnosing, always record the **underlying LDAP code, exception class, base, scope, and filter** (with sensitive data masked). Never turn every exception into **Collections.emptyList()**: doing so makes misconfigurations, network errors, and permission errors look like "user does not exist".

## 3. Building a Consistent LDAP Tree for Comparison

Suppose the application searches for user **linh** in the tree:

~~~text
dc=example,dc=org
├── ou=people
│   └── uid=linh
└── ou=services
    └── uid=reader
~~~

Target entry in LDIF format:

~~~ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
~~~

The classes **inetOrgPerson → organizationalPerson → person** must be supported by the server. **person** requires attributes **cn** and **sn**; in the sample data, **uid** is the RDN and **uid=linh** is the filter condition. In other directories, users may reside under **ou=users**, **cn=Users**, or a more complex organizational tree; there is no universal rule that accounts always live under **ou=people**.

Example Java configuration in Spring Boot:

~~~yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "uid=reader,ou=services,dc=example,dc=org"
    password: "${LDAP_BIND_PASSWORD}"
~~~

Here:

- **urls** points to the LDAP endpoint; if multiple directories or environments exist, confirm the exact host and suffix.
- **base** sets the relative root for **LdapTemplate** operations and application repository mappings.
- **username** is the **bind DN**; it does not need to match the DN of the entry being searched.
- **password** is read from an environment variable; never store plaintext passwords in source code or shell commands.

**Note:** An **ldaps://** URL requires certificate verification and a JVM truststore. If the TLS handshake fails, the client usually receives an error rather than a successful search with zero entries. Never disable TLS verification to "fix" an empty result.

## 4. Isolation Strategy: Working from the Server into Java

The cleanest diagnostic flow:

~~~mermaid
flowchart TD
    A["App binds OK but search is empty"] --> B["ldapsearch same endpoint, bind DN, base, scope, filter"]
    B --> C{"Does ldapsearch find entries?"}
    C -->|No| D["Check DN, scope, filter, ACL, data, referral/limits"]
    C -->|Yes| E["Run LdapTemplate with same base/filter"]
    E --> F{"Does LdapTemplate return results?"}
    F -->|No| G["Compare ContextSource base, URL, search scope, filter, and config"]
    F -->|Yes| H["Compare repository mapping, objectClass, @Entry, and query method"]
    H --> I["Verify with an integration test"]
    D --> I
    G --> I
~~~

One rule to keep throughout: **change only one variable at a time**. If you change the bind user, filter, base DN, and repository code all at once, it is very hard to tell which change resolved the issue.

### 4.1. Setting Up Test Variables

The commands below use Bash and OpenLDAP client utilities:

~~~bash
export LDAP_URI='ldaps://ldap.example.org:636'
export BASE_DN='dc=example,dc=org'
export PEOPLE_DN='ou=people,dc=example,dc=org'
export PERSON_DN='uid=linh,ou=people,dc=example,dc=org'
export BIND_DN='uid=reader,ou=services,dc=example,dc=org'
~~~

If the certificate is signed by an internal CA, configure the trusted CA file for the OpenLDAP client, for example:

~~~bash
export LDAPTLS_CACERT='/path/to/trusted-ca.crt'
~~~

**ldapsearch** uses the OpenLDAP client trust configuration; the Java application uses the JVM or Spring TLS configuration. A successful shell command does not prove Java has the same truststore, but it isolates data and ACL issues.

### 4.2. Checking the Directory and Base DN

Query the **Root DSE** (empty base DN) to see which naming contexts the server advertises:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -b "" -s base "(objectClass=*)" namingContexts
~~~

The server may return:

~~~ldif
dn:
namingContexts: dc=example,dc=org
~~~

Actual output depends on the server, read permissions, and Root DSE disclosure policy. If the server returns a different namingContexts value or hides this attribute, do not assume entries are missing. Confirm the suffix from the active directory configuration.

Check the entry at **ou=people**:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$BIND_DN" -W \
  -b "$PEOPLE_DN" -s base \
  "(objectClass=*)" dn ou objectClass
~~~

If this command fails with **No such object (32)**, inspect the entered base DN, parent DN, and suffix configuration. If it returns success with no entry, an ACL may be hiding it; compare using an administrative identity in a properly authorized lab environment.

### 4.3. Checking the Exact Entry Before Trying Complex Filters

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$BIND_DN" -W \
  -b "$PERSON_DN" -s base \
  "(objectClass=*)" dn uid cn sn mail objectClass
~~~

If the entry and its attributes appear, we have confirmed **DN, bind identity, data, and basic read permissions** against the exact test endpoint. If not, a filter by uid or objectClass is even less likely to succeed. In LDAP, not every attribute is returned to every identity; ACLs can separately restrict read and search rights.

### 4.4. Gradually Expanding the Search Scope

Search for an entry under the people branch, filtering initially by uid alone:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$BIND_DN" -W \
  -b "$PEOPLE_DN" -s sub \
  "(uid=linh)" dn uid cn mail objectClass
~~~

Then compare with a filter that includes objectClass:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$BIND_DN" -W \
  -b "$PEOPLE_DN" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=linh))" dn uid cn
~~~

If **(uid=linh)** returns data while the combined filter returns nothing, inspect the entry's objectClass and actual values on the server. Not all LDAP accounts use **inetOrgPerson**, especially when integrating different directory types.

## 5. Wrong Base DN and Confusing Relative DN with Full DN

**Base DN** is a very common pitfall when using Spring LDAP. Distinguish the two configuration layers:

~~~text
Server DIT:
dc=example,dc=org
└── ou=people
    └── uid=linh

spring.ldap.base = dc=example,dc=org

Relative base in LdapTemplate = ou=people
Full base on server           = ou=people,dc=example,dc=org
~~~

When **ContextSource** already configures base **dc=example,dc=org**, code should use **ou=people** as the relative search base. If code instead passes **ou=people,dc=example,dc=org** into an API expecting a relative DN, the base can get concatenated into:

~~~text
ou=people,dc=example,dc=org,dc=example,dc=org
~~~

That DN points to the wrong location. Symptoms can be **NameNotFoundException / noSuchObject**, or zero results if that path happens to exist without containing the expected data.

| Configuration Location | Example | Interpretation |
| --- | --- | --- |
| **spring.ldap.base** | dc=example,dc=org | Root of ContextSource |
| **@Entry(base = ...)** | ou=people | Relative branch for the entity |
| **query().base(...)** | ou=people | Relative branch in LdapTemplate |
| **ldapsearch -b** | ou=people,dc=example,dc=org | Full DN sent to the LDAP server |

In systems with multiple domains or OUs, do not guess the base DN from email, display name, or login format. Check the full DN of a known entry using an LDAP tool and align it with the ContextSource configuration.

### Mistakes Using Relative DN in Repositories

Example entity:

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

    // Constructors, getters, and setters omitted.
}
~~~

With **@Entry(base = "ou=people")** and base **dc=example,dc=org**, the repository searches the user subtree under **ou=people,dc=example,dc=org**. If the actual entry lives in **ou=staff**, repository methods will not find it even though the LDAP bind is valid.

For a quick check, run ldapsearch with **-b** against both the mapped DN and the known actual DN; modify **@Entry** only after confirming the directory structure.

## 6. Wrong Search Scope: OBJECT, ONELEVEL, SUBTREE

LDAP allows restricting traversal depth:

| Scope | Meaning | When base is ou=people |
| --- | --- | --- |
| **OBJECT** | Only the entry at the base DN itself | Only ou=people, does not find uid=linh beneath it |
| **ONELEVEL** | Direct child entries only, excluding base | Finds uid=linh if directly under ou=people |
| **SUBTREE** | Base and all descendant entries at all depths | Finds deeper entries as well, if ACLs permit |

Suppose the directory has:

~~~text
ou=people,dc=example,dc=org
├── uid=linh
└── ou=engineering
    └── uid=an
~~~

Starting from **ou=people**:

- **ONELEVEL** scope can see **uid=linh**, but misses **uid=an** nested under **ou=engineering**.
- **OBJECT** scope finds neither user entry.
- **SUBTREE** scope includes both if the filter and ACLs allow.

Comparison commands:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" -D "$BIND_DN" -W \
  -b "$PEOPLE_DN" -s one "(uid=an)" dn

ldapsearch -LLL -x -H "$LDAP_URI" -D "$BIND_DN" -W \
  -b "$PEOPLE_DN" -s sub "(uid=an)" dn
~~~

If the two results differ, the choice of **scope** explains the issue. In Spring LDAP code, specify the scope explicitly instead of relying on assumptions about each API's default.

## 7. Filter Mismatch: Testing from Simple to Complex

LDAP filters follow their own syntax, not SQL WHERE clauses. Examples:

~~~text
(uid=linh)
(&(objectClass=inetOrgPerson)(uid=linh))
(|(uid=linh)(uid=an))
(&(objectClass=inetOrgPerson)(mail=linh@example.org))
~~~

Common situations causing empty results:

- **Wrong attribute:** the real directory uses **sAMAccountName** or a custom login attribute, while code searches **uid**.
- **Wrong value:** the application passes email **linh@example.org** into a **uid** filter when the actual uid is just **linh**.
- **Wrong objectClass:** the filter requires **inetOrgPerson** while the entry has different objectClasses.
- **Overly strict AND condition:** a single non-matching branch causes the whole filter to match nothing.
- **Data with whitespace/special characters:** actual values differ from expectations, or manual string concatenation broke the filter.
- **Unexpected matching rules:** comparisons follow LDAP schema matching rules, which are not identical to all Java string or SQL comparisons.
- **Unsearchable attribute:** an ACL may block an attribute used in the filter without giving the client a clear "missing permission" signal.

For large directories, restrict filters to what is strictly necessary, return only needed attributes, and check server indexes when encountering slowness/timeouts. However, missing indexes usually lead to performance/limit problems rather than causing a valid search to return empty.

### 7.1. Never Concatenate User Input Directly into an LDAP Filter

Unsafe example:

~~~java
// Avoid using this: the uid value can manipulate filter syntax.
String filter = "(uid=" + userInput + ")";
~~~

With JNDI, use the parameterized overload:

~~~java
context.search(
    "ou=people,dc=example,dc=org",
    "(uid={0})",
    new Object[]{userInput},
    controls
);
~~~

**filterArgs** are escaped by the JNDI LDAP provider according to filter value escaping rules. With Spring LDAP, use **LdapQueryBuilder** to avoid building filter strings manually:

~~~java
query().base("ou=people").where("uid").is(uid)
~~~

Do not reuse **LDAP filter** escaping to handle **DNs**: DNs and filters follow different escaping rules. When building DNs from input, use **LdapName** and **Rdn** or an appropriate name builder utility.

## 8. ACLs: Permission to Bind Without Permission to Search/Read

An LDAP server can protect employee lists or sensitive attributes with an **Access Control List (ACL)**. For example, service account **reader** binds successfully but is denied searches under **ou=people**. Depending on the server and ACL setup, the client may receive:

- Search succeeds with zero matching entries.
- Search finds the entry but omits **cn**, **mail**, or other attributes.
- Access error or **noSuchObject** if the server hides branch existence.

In OpenLDAP, **search** (using an attribute in a filter), **read** (retrieving values), **compare**, **auth**, and **write** are distinct privileges. A policy allowing **auth** on **userPassword** does not imply permission to read the user directory.

### 8.1. Comparing the Same Query Under Two Identities

First use the application's exact account:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$BIND_DN" -W \
  -b "$PEOPLE_DN" -s sub "(uid=linh)" \
  dn uid cn mail
~~~

In a **properly authorized lab environment**, run the exact same command with a directory administrator account:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "cn=admin,dc=example,dc=org" -W \
  -b "$PEOPLE_DN" -s sub "(uid=linh)" \
  dn uid cn mail
~~~

If the administrator sees the entry while **reader** does not, the cause is most likely **ACLs or identity-based authorization policies**. Identify search/read permissions on the specific branch, entry, and attributes; if you cannot inspect ACLs yourself, hand the diagnostic details to the directory administrator. Do not switch the application to the admin account as a quick fix.

The queries must use the **same endpoint, base, scope, filter, and requested attributes**. Changing the endpoint or filter when switching accounts breaks the isolation of the permission factor.

### 8.2. Per-Attribute ACLs

Suppose account **reader** finds the DN but does not see **mail**. Possible causes:

1. The entry has no **mail** attribute.
2. The query did not request the **mail** attribute.
3. **read** access on **mail** is blocked.
4. The Java mapper/serialization drops or omits the value.

Do not assume **SearchResult** contains every attribute; the server returns only attributes that are requested, permitted for reading, and within server limits.

## 9. Querying with LdapTemplate Before Checking the Repository

Once ldapsearch finds the entry using the application's account, the next step is running **LdapTemplate** with a filter and base as close to the CLI command as possible.

Example:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class PersonDiagnostics {
    private final LdapTemplate ldapTemplate;

    public PersonDiagnostics(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNamesByUid(String uid) {
        return ldapTemplate.search(
            query()
                .base("ou=people")
                .where("uid").is(uid),
            (AttributesMapper<String>) attrs ->
                attrs.get("cn").get().toString()
        );
    }
}
~~~

This code assumes **ContextSource** configures base **dc=example,dc=org** and the returned entry has a readable **cn** attribute. If you suspect ACLs hide **cn**, use a more flexible mapper in the initial diagnostic step to confirm **the entry is found** before trying to extract a specific attribute value:

~~~java
import java.util.List;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class DnDiagnostics {
    private final LdapTemplate ldapTemplate;

    public DnDiagnostics(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findRelativeDns(String uid) {
        return ldapTemplate.search(
            query().base("ou=people").where("uid").is(uid),
            (ContextMapper<String>) context ->
                ((DirContextOperations) context).getDn().toString()
        );
    }
}
~~~

In the second approach, the result returns the DN as represented by the context; when ContextSource has a base, it is typically a **relative DN**, not necessarily the full DN returned by ldapsearch. This value is enough to identify the entry and verify the branch during diagnostics.

**If ldapsearch finds entries but LdapTemplate does not**, check in order: the actual Java endpoint, bind credentials, **spring.ldap.base**, relative base in the query, scope, filter, and active profile/application properties. Most discrepancies happen because **the two queries are not actually equivalent**.

### 9.1. Explicitly Comparing Scope

When scope is suspected, specify it in the query:

~~~java
import org.springframework.ldap.query.SearchScope;

ldapTemplate.search(
    query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("uid").is(uid),
    (AttributesMapper<String>) attrs ->
        attrs.get("cn").get().toString()
);
~~~

This snippet illustrates code inside a method with corresponding **uid** and **ldapTemplate** variables. Choose **SUBTREE** only when the application needs to search across multiple OU levels; for large directories, constrain base and filter conditions appropriately.

## 10. When LdapTemplate Succeeds but Repository Returns No Data

After proving **LdapTemplate.search(...)** finds the entry, inspect the **Spring Data LDAP** mapping layer:

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<Person> {
    Optional<Person> findByUid(String uid);
}
~~~

Invocation:

~~~java
Optional<Person> person = personRepository.findByUid("linh");
~~~

Common causes at this layer:

| Check Point | Example Mistake | Resolution |
| --- | --- | --- |
| **@Entry(base=...)** | Set to **ou=users** while entries live under **ou=people** | Use the base matching the actual DN |
| **@Entry(objectClasses=...)** | Requires **inetOrgPerson** when entries only have other classes | Align server objectClasses with domain mapping |
| **@Attribute(name=...)** | Java field named login while LDAP attribute is uid; annotation mismatch | Map **@Attribute(name = "uid")** properly |
| **@Id** | Uses a JPA numeric ID or wrong annotation import | Use **javax.naming.Name** and **org.springframework.ldap.odm.annotations.Id** |
| **Derived method name** | findByUsername when Java entity has no username property | Use the exact property name or declare an appropriate query |
| **Repository scan** | Interface not discovered by Spring | Place in scanned package or configure **@EnableLdapRepositories** |
| **Missing required data** | Entry lacks cn/sn or ACL hides mapped attributes | Inspect LDIF/schema, returned attributes, and mapper |

**Distinction:** an unscanned repository usually causes a **missing bean** error at startup, whereas an active repository bean whose **findByUid** returns empty usually points to search criteria or mapping.

A repository query may rely on **@Entry** and **objectClass** constraints, so it is not identical to a hand-written **(uid=linh)** filter. When comparing, inspect the actual filter generated by both APIs or simplify conditions one by one in a controlled manner.

### 10.1. Entities Do Not Move Entries Automatically

Adding **@Entry(base = "ou=people")** does not make Spring create or move all accounts under the people branch. It only declares the location/schema used for mapping. If actual LDAP data remains under another branch, searches will miss it; moving entries in a directory requires proper DN/rename operations with adequate permissions and schema compliance.

## 11. Special Cases from the LDAP Server

### 11.1. Pointing to the Wrong Environment or Naming Context

The hostname **ldap.example.org** may resolve to a different directory than the environment holding your data, or the system may have multiple suffixes. If the bind DN exists across environments, authentication still succeeds even when **ou=people** has no sample data yet.

Verify DNS, host, port, Root DSE, base DN, and a known sample entry in the **exact target environment**. Do not rely on "being able to log in" to identify an environment.

### 11.2. Referrals and Multiple Branches/Directories

Some LDAP servers partition their data tree using **referrals**. A search starting from one suffix may point to another server holding the data. Depending on JNDI/Spring LDAP configuration, referrals may throw an exception, be ignored, or be followed. Before enabling automatic referral following, understand the target endpoint and credential forwarding behavior to avoid sending credentials inappropriately.

If a user is missing under suffix A but exists under suffix B, inspect **naming contexts and cross-directory query policies** rather than assuming SUBTREE scope traverses all referrals.

### 11.3. Size Limits, Time Limits, and Paging

Searches can be constrained by result count or time limits on either the server or client side. A broad query like **(objectClass=*)** may be truncated before reaching the target entry or throw **SizeLimitExceededException**. When paging is needed, use a server-supported paging control and iterate through all pages.

To look up a single user, choose a narrow base and specific filter; do not scan the entire directory and filter a truncated list in Java. **Results from the first page do not prove an entry does not exist on later pages.**

### 11.4. Operational Attributes and Groups

Not all attributes are returned by default requests. Some are **operational attributes** and must be requested explicitly. Moreover, in OpenLDAP, **memberOf** does not automatically exist on a user simply because a **groupOfNames** entry lists their DN; it depends on overlays or how the server manages group memberships.

If a filter like **(memberOf=cn=developers,ou=groups,dc=example,dc=org)** returns empty, first check whether the server actually provides memberOf with the expected value. You can also query the group directly by **member=DN** if the schema and ACLs permit.

### 11.5. Replication and Unsynchronized Data

In multi-server LDAP topologies, newly written data may exist on node A before appearing on node B. Record the exact host each client connects to, the replication topology, and consistency expectations; do not claim the directory "has no data" when comparing two nodes before replication catches up.

## 12. Effective and Safe Logging and Observability

In development environments, you can increase log levels in a bounded way:

~~~yaml
logging:
  level:
    org.springframework.ldap: DEBUG
    org.springframework.data.ldap: DEBUG
~~~

Not every Spring version logs full LDAP filters or DNs at the same level. Use logs to trace call flows/exceptions and add application logs containing **redacted endpoint, base, scope, filter type, request ID, and execution duration**. If you must log filter values in a test environment, mask uid/email/personal data and enable it only briefly.

Specifically avoid:

- Printing **spring.ldap.password** or **Context.SECURITY_CREDENTIALS** values to logs.
- Enabling JNDI tracing or network dumps in production, which exposes usernames/attributes.
- Pasting real organizational LDIF data into shared documentation or issue trackers.
- Equating **0 results** with **user not found** when the library threw another error or an ACL is hiding entries.

A useful diagnostic report should record:

| Field | Example |
| --- | --- |
| Environment/endpoint | staging LDAP, LDAPS port 636 |
| Bind identity | Service DN with sensitive details masked |
| Base/scope | ou=people,dc=example,dc=org / SUBTREE |
| Filter | uid matching sample value, objectClass=inetOrgPerson |
| Requested attributes | uid,cn,mail |
| CLI result | success, 1 entry or 0 entries / error code |
| LdapTemplate result | entry count, exception type if any |
| Repository result | Optional present/empty, mapped class |
| ACL comparison | same query with reader and admin in lab |

When collecting details, include only what is needed for reproduction and ensure no passwords, tokens, or sensitive user data are present.

## 13. Symptom-Based Diagnostic Checklist

| Symptom | Check First | Next Step |
| --- | --- | --- |
| **Bind OK, ldapsearch 0 results** | Base DN, scope, filter, and actual DN | Check objectClass, ACL, suffix, environment |
| **ldapsearch reports noSuchObject (32)** | Does the entry at base DN exist? | Verify suffix and parent OUs |
| **Admin sees it, reader does not** | search/read ACLs for reader | Contact directory admin; do not use admin for app bind |
| **(uid=linh) works, AND filter fails** | Filter branches, objectClass | Check schema/attributes and real values |
| **ldapsearch works, LdapTemplate fails** | ContextSource base, URL, profile, bind DN, query scope | Compare actual sent filter and DN |
| **LdapTemplate works, repository empty** | @Entry, @Attribute, objectClasses, derived method | Compare mapping with LDIF data |
| **Entry exists but cn/mail missing** | Requested attrs, ACL, and entry data | Adjust mapper or permissions per policy |
| **Fails only on one LDAP node** | Replication/caching/topology | Compare endpoints and sync lag |
| **Slow/occasionally incomplete results** | Server time/size limit, paging, filter | Narrow base, optimize filter, consider paging |
| **Works in dev, fails in production** | Base, profile, suffix, schema, ACL, bind identity | Test with identical query shape without copying secrets |

### Concise Diagnostic Workflow

1. **Prove an entry exists** using its full DN and an appropriate read account on the right server.
2. **Run ldapsearch with the application's bind DN**, comparing base, scope, and filter one by one.
3. **Run LdapTemplate** with the same criteria; ensure ContextSource base is not appended twice.
4. **Run the repository** and verify **@Entry / @Attribute / objectClass / derived query**.
5. **Check ACLs, paging/referrals, and replication** if equivalent queries still yield different results.
6. **Write an integration test** with deterministic LDIF data to preserve evidence of the root cause and prevent regressions.

## 14. Practice Testing Against a Directory

A reliable test requires a real or embedded directory with a deterministic data tree. Example:

~~~ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
~~~

Import into a suitable lab directory (or configure embedded LDAP tests to load the LDIF), then verify:

1. **Positive case:** filter **(uid=linh)** under **ou=people** with SUBTREE must return one entry.
2. **Negative case:** filter **(uid=non-existent)** returns 0 entries, not a connection error.
3. **Scope case:** OBJECT at **ou=people** does not find uid=linh; ONELEVEL/SUBTREE finds it if directly under the OU.
4. **Base case:** querying **ou=groups** does not return user Linh.
5. **ACL case:** a reader lacking search permission must not see the entry even though it can bind; the lab admin account sees it.
6. **Mapping case:** **LdapTemplate** and **PersonRepository.findByUid("linh")** return consistent results on the same ContextSource.
7. **Escaping case:** uid input containing special characters is handled via query builder or filter arguments; input strings cannot alter filter structure.
8. **TLS case:** endpoint and certificate must match the JVM; passwords must never appear in test logs.

When using an embedded server other than OpenLDAP (such as UnboundID), remember that **ACLs, custom schemas, and referrals** may differ from the production server. ACL and directory compatibility tests should also run against the actual target LDAP server type.

### Analysis Exercise

Application configuration:

~~~yaml
spring:
  ldap:
    base: "dc=example,dc=org"
~~~

Code:

~~~java
query().base("ou=people,dc=example,dc=org")
    .where("uid").is("linh");
~~~

Meanwhile, the command:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$BIND_DN" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(uid=linh)" dn
~~~

returns the entry properly.

**Identify the most likely cause:** ldapsearch expects a **full DN**, whereas LdapTemplate queries expect a base **relative to ContextSource**. The Java code risks producing a DN with a duplicated suffix; change it to **query().base("ou=people")** and re-verify. Then compare ACLs/filters if results are still missing.

## 15. Review Questions and Key Takeaways

1. Why can a search still return an empty list even when bind succeeds?
2. How do you distinguish a full base DN in ldapsearch from a relative base DN in LdapTemplate?
3. When does **ONELEVEL** return fewer results than **SUBTREE**? How does **OBJECT** differ from both?
4. How do you distinguish "entry does not exist" from "ACL hides the entry" in a lab environment?
5. Why might **(&(objectClass=inetOrgPerson)(uid=linh))** return empty even when **(uid=linh)** returns a result?
6. If **ldapsearch** and **LdapTemplate** agree but the repository returns empty, which annotations and derived methods should you review?
7. Why must a uid from an HTTP request never be concatenated directly into an LDAP filter?
8. How can you structure an integration test to separate connectivity errors, search errors, and mapping errors?

**Key takeaway:** LDAP connectivity is necessary, but **does not guarantee search results**. Start with a known entry and DN, using the same endpoint and bind identity to compare **ldapsearch → LdapTemplate → Spring Data LDAP Repository**. Verify in turn **base DN, scope, filter, objectClass/schema, ACLs, requested attributes, mapping, size/time limits, and replication**. This provides an evidence-based, safe diagnostic method that translates directly into regression tests.

## Reference Documentation

- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/) — repositories and LDAP entry mapping.
- [Spring LDAP — Reference](https://docs.spring.io/spring-ldap/reference/) — LdapTemplate, LDAP queries, and ContextSource.
- [Spring LDAP — Query Builder](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html) — building filters via API instead of manual string concatenation.
- [RFC 4511 — LDAPv3](https://www.rfc-editor.org/rfc/rfc4511.html) — SearchRequest, SearchResult, scope, and LDAP result codes.
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html) — LDAP filter syntax and escaping.
- [OpenLDAP Administrator's Guide](https://www.openldap.org/doc/admin26/) — DIT, schema, ACLs, searching, and OpenLDAP diagnostics.
