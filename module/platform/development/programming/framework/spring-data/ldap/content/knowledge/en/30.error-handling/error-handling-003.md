# NameNotFoundException and Non-Existent Search Base

In **Spring Data LDAP**, being able to connect to an LDAP server and authenticate successfully does not guarantee that every query command is valid. A common error occurs when an application searches under a **search base DN** that does not exist in the directory tree. At the LDAP layer, the server may return **noSuchObject (result code 32)**; at the **JNDI** layer, this error usually manifests as **javax.naming.NameNotFoundException**; when passing through **Spring LDAP**, it is typically translated into **org.springframework.ldap.NameNotFoundException**.

This lesson belongs to the **Error Handling** chapter and explains the root causes, how to distinguish a **non-existent search base** from **no entries matching the filter**, how to verify using **ldapsearch**, JNDI, **LdapTemplate**, and **Spring Data LDAP Repository**, as well as safe error-handling strategies. This knowledge is essential when building repositories, mapping hierarchical entries to Java, querying DNs/objectClasses, checking ACLs, and deploying applications with OpenLDAP or other directories.

## 1. What Does NameNotFoundException Indicate?

A **Distinguished Name (DN)** identifies an entry in the LDAP Directory Information Tree (DIT). For example:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=linh
│   └── uid=an
└── ou=groups
    └── cn=developers
~~~

In this tree, the following DNs exist:

- **dc=example,dc=org**: root entry of the suffix.
- **ou=people,dc=example,dc=org**: branch containing users.
- **uid=linh,ou=people,dc=example,dc=org**: user entry for Linh.
- **ou=groups,dc=example,dc=org**: branch for groups.

Meanwhile, **ou=users,dc=example,dc=org** does not exist in the illustrated tree. If you send an LDAP SearchRequest with **baseObject = ou=users,dc=example,dc=org**, the server cannot start searching from that entry. A typical outcome is:

~~~text
LDAP resultCode: noSuchObject (32)
JNDI: javax.naming.NameNotFoundException
Spring LDAP: org.springframework.ldap.NameNotFoundException
~~~

The Java exception name does not mean that the **filter** itself failed to find a user; it can indicate that the **search starting point is invalid**. This error must also be distinguished from directly querying a DN with **lookup** when the target entry does not exist.

### 1.1. Distinguishing Three Easily Confused Scenarios

| Scenario | Example | Typical Outcome |
| --- | --- | --- |
| **Search base exists, no entry matches filter** | Search **(uid=khong-co)** under **ou=people** | Search succeeds, **0 entries** |
| **Search base does not exist** | Search **(uid=linh)** under **ou=users** | Server returns **noSuchObject (32)**, which can become NameNotFoundException |
| **Lookup of non-existent target DN** | Lookup **uid=khong-co,ou=people,...** | Usually also **noSuchObject (32)**, but the operation is a specific lookup |

**Principle:** **0 results** from a valid query is different from a **query starting at a non-existent DN**. A system that treats these two scenarios identically can mask a serious configuration error.

## 2. How Does LDAP SearchRequest Use base, scope, and filter?

An LDAP search is defined by multiple parameters:

| Parameter | Function | Example |
| --- | --- | --- |
| **baseObject (base DN)** | Entry where the search starts | ou=people,dc=example,dc=org |
| **scope** | Selects only the base, direct children, or the entire subtree | base / one / sub |
| **filter** | Condition to select entries | (uid=linh) |
| **attributes** | Attributes to return | uid, cn, mail |
| **sizeLimit/timeLimit** | Limit on number of entries or execution time | 100 entries, 5 seconds |
| **bind identity** | Identity whose access rights the server checks | uid=reader,ou=services,... |

LDAP distinguishes three scopes:

- **baseObject / OBJECT**: searches only the entry at the exact base DN.
- **singleLevel / ONELEVEL**: only direct child entries of the base DN.
- **wholeSubtree / SUBTREE**: the base DN and all descendant entries beneath it.

For example, if **ou=people** has two users directly underneath it: ONELEVEL and SUBTREE can both find **uid=linh**. However, if the base is **ou=users** and that entry does not exist, changing the scope from ONELEVEL to SUBTREE **does not create the missing branch**.

Changing the filter from **(uid=linh)** to **(objectClass=*)** also cannot fix a non-existent base DN error. When the base is wrong, you must fix the **starting point**, not just the filter condition.

~~~mermaid
flowchart TD
    A["LDAP Search(base, scope, filter)"] --> B{"Can the server locate the Base DN?"}
    B -->|No| C["noSuchObject (32) / NameNotFoundException"]
    B -->|Yes| D["Server applies scope + filter + ACL"]
    D --> E{"Are there entries permitted to be returned?"}
    E -->|Yes| F["Search success + entry list"]
    E -->|No| G["Search success + 0 entries"]
    D -. "May hit limit, referral, ACL errors..." .-> H["Separate result/exception"]
~~~

Depending on the LDAP server product and **ACL** policy, an entry's existence may be hidden from certain identities. Therefore, a **noSuchObject** result should be cross-checked against access permissions and the endpoint before concluding that the entry was deleted from the server.

## 3. LDIF Data to Reproduce the Error

Suppose an OpenLDAP server already has the suffix **dc=example,dc=org** and an account with permission to create entries. Test dataset:

~~~ldif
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

Save this content into **sample-directory.ldif** if initializing an empty lab directory. **The import order is parent first, child second**. If the server already created the **dc=example,dc=org** entry, remove the root block from the file to avoid an **entryAlreadyExists (68)** error; similarly, do not import duplicate existing OUs or users.

Things to observe:

1. Valid base **ou=people,dc=example,dc=org**.
2. Valid entry **uid=linh,ou=people,dc=example,dc=org**.
3. Intentionally **non-existent** base: **ou=users,dc=example,dc=org**.
4. Filter **(uid=khong-co)** matches no entries, yet the search base **ou=people** is still valid.

The **inetOrgPerson** schema normally inherits **cn** and **sn** requirements from **person**. Missing a required objectClass/attribute when importing LDIF is a schema issue, distinct from **NameNotFoundException** during search.

## 4. Verifying with ldapsearch Before Changing Java Code

Use the OpenLDAP client's **ldapsearch** tool to reproduce the query independently of Spring. Bash shell example:

~~~bash
export LDAP_URI='ldaps://ldap.example.org:636'
export BASE_DN='dc=example,dc=org'
export PEOPLE_DN='ou=people,dc=example,dc=org'
export BAD_BASE_DN='ou=users,dc=example,dc=org'
export BIND_DN='uid=reader,ou=services,dc=example,dc=org'
~~~

These values are illustrative only. The **reader** account must exist and have appropriate permissions in the lab; no account is created automatically just by declaring environment variables. On a real system, use the endpoint and bind DN provided by your administrator.

### 4.1. Verifying the LDAP Endpoint and Suffix

Query the **Root DSE**, usually with an empty base DN:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -b "" -s base "(objectClass=*)" namingContexts
~~~

If the server advertises:

~~~ldif
dn:
namingContexts: dc=example,dc=org
~~~

then you have at least one indication that the server is serving the expected naming context. However, not all servers publish the same Root DSE information or expose it to all bind identities; if **namingContexts** is missing, confirm the suffix from trusted directory configuration.

### 4.2. Checking That the Base Exists

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$BIND_DN" -W \
  -b "$PEOPLE_DN" -s base "(objectClass=*)" \
  dn ou objectClass
~~~

With appropriate read permissions, the result contains the **ou=people,dc=example,dc=org** entry. The **-s base** parameter checks the base entry itself before adding a user filter or searching multiple levels.

### 4.3. Comparing a Non-Matching Query and a Missing Base

Correct base, non-existent uid:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$BIND_DN" -W \
  -b "$PEOPLE_DN" -s sub "(uid=khong-co)" \
  dn uid
~~~

Expected result is **Search result: success (0)** with no matching entries (exact display format depends on ldapsearch flags).

Wrong base, real uid in another branch:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$BIND_DN" -W \
  -b "$BAD_BASE_DN" -s sub "(uid=linh)" \
  dn uid
~~~

Typical output:

~~~text
ldap_search_ext: No such object (32)
~~~

The tool's message string may vary across versions. **LDAP code 32** is a more reliable signal than the wording. Some servers also return a **matched DN** of the nearest identifiable ancestor entry in the LDAPResult, helping pinpoint which part of the DN is wrong; do not assume this mechanism is always available or always returned to every account.

### 4.4. Checking with the Application's Exact Identity

When **reader** receives code 32, you can test the same query using an administrative account **in the lab, when authorized**:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "cn=admin,dc=example,dc=org" -W \
  -b "$BAD_BASE_DN" -s base "(objectClass=*)" \
  dn
~~~

If **admin also receives 32**, the DN most likely does not exist or points to the wrong suffix. If **admin finds it** while **reader does not**, check **ACLs/visibility** instead of guessing at DN fixes. Do not switch the application to an admin account to hide permission errors.

**Command security:** Use **-W** to prompt interactively for the password; do not use **-w matkhau** in documentation or scripts because it risks exposure via shell history or running process lists. **ldaps://** requires server certificate verification; do not disable TLS checks to troubleshoot search errors.

## 5. JNDI: Catching NameNotFoundException at the Right Layer

JNDI is the Java API for working with directories via **DirContext**. With the LDAP provider, a search at a non-existent DN can throw **javax.naming.NameNotFoundException**. Example using **InitialDirContext**:

~~~java
import java.util.Hashtable;
import java.util.Objects;
import javax.naming.Context;
import javax.naming.NameNotFoundException;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class JndiSearchExample {
    public static void main(String[] args) throws NamingException {
        String password = Objects.requireNonNull(
            System.getenv("LDAP_BIND_PASSWORD"),
            "Missing LDAP_BIND_PASSWORD");

        Hashtable<String, Object> environment = new Hashtable<>();
        environment.put(Context.INITIAL_CONTEXT_FACTORY,
            "com.sun.jndi.ldap.LdapCtxFactory");
        environment.put(Context.PROVIDER_URL,
            "ldaps://ldap.example.org:636");
        environment.put(Context.SECURITY_AUTHENTICATION, "simple");
        environment.put(Context.SECURITY_PRINCIPAL,
            "uid=reader,ou=services,dc=example,dc=org");
        environment.put(Context.SECURITY_CREDENTIALS, password);
        environment.put("com.sun.jndi.ldap.connect.timeout", "5000");
        environment.put("com.sun.jndi.ldap.read.timeout", "5000");

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[]{"uid", "cn"});
        controls.setCountLimit(20);
        controls.setTimeLimit(5000);

        DirContext context = null;
        NamingEnumeration<SearchResult> found = null;
        try {
            context = new InitialDirContext(environment);
            found = context.search(
                "ou=users,dc=example,dc=org",
                "(uid={0})",
                new Object[]{"linh"},
                controls);

            while (found.hasMore()) {
                SearchResult item = found.next();
                System.out.println(item.getNameInNamespace());
            }
        } catch (NameNotFoundException ex) {
            System.err.println("LDAP search base is not reachable.");
            throw ex;
        } finally {
            try {
                if (found != null) {
                    found.close();
                }
            } finally {
                if (context != null) {
                    context.close();
                }
            }
        }
    }
}
~~~

In this snippet:

- **context.search(...)** sends the **full base DN** because the JNDI context is created directly without a relative Spring ContextSource base.
- Filter **(uid={0})** and **filterArgs** are safer than concatenating input strings directly into the filter.
- **SearchControls** determines the scope and limits; they cannot bring a missing base into existence.
- Catching **javax.naming.NameNotFoundException** at the JNDI layer separates it from **AuthenticationException**, **CommunicationException**, **InvalidSearchFilterException**, and other errors in the **NamingException** family.
- Exceptions can be thrown either when calling **search(...)** or while iterating **NamingEnumeration**; hence the iteration stays inside the try block.
- **NamingEnumeration** and **DirContext** are closed in finally because they may hold connection resources.

**Do not handle this by immediately returning an empty list inside the NameNotFoundException catch block** when the base is a fixed application configuration. Doing so turns a configuration failure into "no users found", making investigation difficult and potentially causing business logic to make wrong decisions.

## 6. Spring LDAP: NameNotFoundException via LdapTemplate

In a Spring application, **LdapTemplate** obtains a context from **ContextSource**, queries LDAP through JNDI, and translates many exceptions from **javax.naming** into Spring's LDAP data access exception hierarchy. When the base does not exist, the corresponding exception is typically **org.springframework.ldap.NameNotFoundException**, which is in a different package from JNDI.

Configuration example:

~~~yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "uid=reader,ou=services,dc=example,dc=org"
    password: "${LDAP_BIND_PASSWORD}"
~~~

Suppose the app uses the Spring-configured **LdapTemplate** bean. A query:

~~~java
import java.util.List;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class PeopleDirectoryService {
    private final LdapTemplate ldapTemplate;

    public PeopleDirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNames(String uid) {
        try {
            return ldapTemplate.search(
                query()
                    .base("ou=users") // Intentionally wrong: OU does not exist.
                    .where("uid").is(uid),
                (AttributesMapper<String>) attributes ->
                    attributes.get("cn").get().toString());
        } catch (NameNotFoundException ex) {
            throw new IllegalStateException(
                "Configured LDAP people search base does not exist",
                ex);
        }
    }
}
~~~

In this example, **spring.ldap.base** is already **dc=example,dc=org**. Therefore, **query().base("ou=users")** resolves to the full base DN **ou=users,dc=example,dc=org**. With the data tree from section 3, that branch does not exist. Changing it to **query().base("ou=people")** allows the query to find Linh if the filter and ACLs match.

**Be careful with error-ignoring settings:** LdapTemplate has mechanisms to configure how certain exceptions are handled, including ignoring name-not-found errors in supported execution paths. If the environment has enabled ignoring **NameNotFoundException**, some queries may end up returning an empty result set instead of throwing an error to the service. Verify the actual settings, API path, and test against the directory in use. Do not assume every version or template behaves identically.

### 6.1. Distinguishing JNDI and Spring Exceptions

| Layer | Exception Type | Where Is It Usually Caught? |
| --- | --- | --- |
| Direct JNDI | **javax.naming.NameNotFoundException** | Java code using DirContext / InitialDirContext |
| Spring LDAP | **org.springframework.ldap.NameNotFoundException** | Services using LdapTemplate / ContextSource |
| Spring Data LDAP | Data access exceptions via the Spring LDAP layer or repository query behavior | Services calling repositories; check the root cause and specific version |

Both classes share the name **NameNotFoundException** but reside in different packages. When writing code that involves both JNDI and Spring LDAP, use fully qualified names in catch blocks or import only the one matching the API being called.

Do not try to guess the exception type from the words "not found" alone. Reading the **message, cause chain, and LDAP result code** helps distinguish a missing base, a non-existent target DN, and other directory errors.

## 7. Spring Data LDAP Repository and @Entry(base) Confusion

Spring Data LDAP provides **LdapRepository** to query entries as Java objects. Example entity:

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

    // No-arg constructor and getters/setters omitted.
}
~~~

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<Person> {
    Optional<Person> findByUid(String uid);
}
~~~

With **@Entry(base = "ou=people")** and **spring.ldap.base = dc=example,dc=org**, the **Person** domain object is searched under the branch **ou=people,dc=example,dc=org**. If you change @Entry to **ou=users** without creating the corresponding OU entry, mapping-based search methods can fail with **noSuchObject**, or appear empty if the access layer is configured to ignore the error.

**@Id** in LDAP ODM represents the entry's DN; it is not an auto-increment numeric ID or the **uid** attribute. The proper import is **org.springframework.ldap.odm.annotations.Id**. The fact that Spring scans the repository as a bean and lets you invoke its methods does not mean the DN or entry exists on the LDAP server.

### 7.1. What Does Optional.empty() Mean?

~~~java
Optional<Person> result = personRepository.findByUid("khong-co");
~~~

**Optional.empty()** normally means **no matching entry was found** by a repository query that ran successfully. However, an empty result alone does not prove the entire directory lacks that user:

- The repository might be searching under the wrong **@Entry(base)** or the wrong domain/suffix.
- The filter might require an objectClass that does not match the actual entry.
- ACLs might hide the entry from the bind account.
- The access layer might be suppressing some **NameNotFoundException** errors.

**Do not automatically convert every query exception into Optional.empty().** That policy hides misconfigured environments or abnormal connectivity/ACL issues and causes the application to treat an operational error as a business outcome.

## 8. The Most Common Root Cause: Mixing Relative and Full DNs

Spring **ContextSource** usually has a preconfigured **base DN**. When you call **LdapTemplate** with a relative base, the library computes the server DN by appending it to the ContextSource base.

~~~text
LDAP server suffix:
  dc=example,dc=org

spring.ldap.base:
  dc=example,dc=org

Correct LdapTemplate query base:
  ou=people

Search base sent to server:
  ou=people,dc=example,dc=org
~~~

If you mistakenly pass a full DN to an API expecting a relative DN:

~~~java
// Risk of duplicating suffix because ContextSource already has a base:
query().base("ou=people,dc=example,dc=org")
    .where("uid").is("linh");
~~~

The effective base may get concatenated into:

~~~text
ou=people,dc=example,dc=org,dc=example,dc=org
~~~

This DN does not exist and easily leads to **noSuchObject (32)**. By contrast, **ldapsearch -b** normally takes a **full DN**, so the CLI command:

~~~bash
ldapsearch -LLL -x -H "$LDAP_URI" \
  -D "$BIND_DN" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(uid=linh)" dn uid
~~~

does not follow the same relative base rule as Spring ContextSource. Therefore, when comparing CLI calls with Java code, inspect the **final base actually sent to the server**, not just the string written in code.

### 8.1. Common DN Mistakes

| Mistake | Example | Consequence |
| --- | --- | --- |
| **Wrong OU name** | ou=users when actual is ou=people | Base does not exist |
| **Wrong suffix** | dc=example,dc=com instead of dc=example,dc=org | Queries the wrong naming context |
| **Duplicated suffix** | ou=people,dc=example,dc=org,dc=example,dc=org | noSuchObject, possibly code 32 |
| **Missing intermediate OU** | ou=people directly when data is under ou=engineering,ou=people | Inappropriate scope/base, may return empty |
| **Invalid DN syntax** | Misplaced commas/escaping | May be **invalidDNSyntax (34)**, not code 32 |
| **Alias/referral** | Base resides in a redirected branch | Behavior depends on dereferencing/referral settings and server |

For DNs built from dynamic data, use **javax.naming.ldap.LdapName** and **Rdn** instead of string concatenation. Escaping **LDAP filters** and escaping **DNs** are two different tasks. Never allow users to arbitrarily control the base DN outside permitted branches.

## 9. NameNotFoundException Can Involve ACLs and Topology

Not every **noSuchObject** is caused by a typo. When investigating in an enterprise directory, also consider these factors:

### 9.1. Read/Visibility Permissions on Entries

OpenLDAP ACLs or other directory policies can hide the existence of an entry. An unprivileged identity may receive a response that looks like **no entry exists**, while an admin sees the entry.

Therefore, when encountering the error:

1. Keep the **endpoint, base, scope, and filter** identical.
2. Run **ldapsearch using the application's bind DN**.
3. Only in an authorized environment, compare with an account that has read access to the branch.
4. If the results differ, inspect **search/read permissions on the entry and attributes** before modifying code.

Do not switch the application account to rootDN or admin to bypass the error: that escalates privileges and masks a flawed ACL design.

### 9.2. Multiple Suffixes, Referrals, or Aliases

A server can host multiple **namingContexts**, use **referrals** to another directory, or contain **aliases**. A search base outside the served suffix may result in a referral or a different response depending on the product and configuration. Inspect the Root DSE, referral handling, access permissions, and actual target DN.

Enabling automatic referral following can make the client connect to other servers and raise **credential forwarding** concerns. Enable it only when you understand the topology and authentication policy—never treat it as a default fix for code 32.

### 9.3. Replication and Wrong Endpoint

A newly created entry may exist on LDAP node A while not yet replicated to replica B. Meanwhile, the application's configured URL points to node B. The same DN can exist at a given moment on one node and not yet on another.

When multiple nodes exist, record the **actual host**, update timestamp, replication mechanism, and consistency requirements. Do not conclude an entry was deleted before verifying the application's read/write paths.

### 9.4. Entry Renamed/Moved or Deleted

In LDAP, **rename/move** changes an entry's DN; thus a client holding an old DN can encounter NameNotFoundException after an OU reorganization. An application that only stores **uid** and constructs DNs from a fixed template can fail if a user is moved to another branch.

The solution depends on the use case: store a stable directory identifier if appropriate, search for the entry by attribute under a valid base, or update paths after renames. Do not assume a DN is a permanently immutable ID.

## 10. Proper Error-Handling Policy in a Java Service

Distinguish **no business results** from **an invalid query**:

| Case | Recommended Policy | Reason |
| --- | --- | --- |
| Filter matches nothing under a valid base | Return **Optional.empty()** or an empty list | Valid search result |
| Fixed application-configured base does not exist | Report a **configuration/infrastructure error** and preserve the cause | Any result under that branch is untrustworthy |
| Base selected by user from allowed OUs was deleted | Report **resource no longer exists** or an appropriate business message | Reflects actual state; decide at the API contract level |
| Insufficient read/search permissions | Report an **authorization error** and coordinate with LDAP admins | Cannot be inferred from an empty result alone |
| Connection/TLS/authentication failure | Handle separately by error type; possibly return a temporary service error | Do not display "user not found" |
| Ignoring NameNotFoundException causes empty results | Adjust policy and tests per requirements | Avoid masking data/configuration bugs |

Example of a service that knows **the right base must be ou=people** and wants to preserve root-cause details:

~~~java
import java.util.List;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectoryQueryService {
    private final LdapTemplate ldapTemplate;

    public DirectoryQueryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findUserNames(String uid) {
        try {
            return ldapTemplate.search(
                query().base("ou=people").where("uid").is(uid),
                (AttributesMapper<String>) attrs ->
                    attrs.get("cn").get().toString()
            );
        } catch (NameNotFoundException ex) {
            // Configuration base error: requires operational alert.
            // Preserve cause for internal observability, do not expose raw LDAP details
            // in the response to end users.
            throw new DirectorySearchConfigurationException(
                "LDAP people search base is unavailable", ex);
        }
    }

    public static final class DirectorySearchConfigurationException
            extends RuntimeException {
        public DirectorySearchConfigurationException(
                String message, Throwable cause) {
            super(message, cause);
        }
    }
}
~~~

This is an example of **error classification**; projects are not required to name the exception identically. If an API-layer error needs to be mapped to an HTTP status or user-facing message, design a clear contract and avoid returning **DNs, bind identities, stack traces, or passwords** directly.

### 10.1. Should You Auto-Create the Search Base on NameNotFoundException?

Usually **no**. Search is a read operation; if the application automatically creates **ou=people** after a search fails, it can:

- Create the wrong structure in an unintended environment.
- Require excessive write privileges for a read-only account.
- Mask the fact that the directory is managed by another system.
- Cause schema or ACL conflicts by adding OUs ad hoc.

Creating directory branches belongs in **authorized provisioning/migration**, not in an exception handler of every search request.

### 10.2. Should You Retry?

If the base DN **does not exist due to misconfiguration**, retrying the same request will not solve the error. If you suspect **replication lag** or ongoing provisioning, you can design a bounded retry based on confirmed infrastructure conditions, with timeouts, backoff, and health monitoring. Do not retry indefinitely or switch to arbitrary endpoints, as that increases load and hides the root cause.

## 11. Effective Step-by-Step Diagnostic Workflow

When encountering **NameNotFoundException** or a suspicious empty list:

1. **Record the exact operation:** Search, lookup, or modify? Use the exact stack trace and LDAP result code (32 or another code).
2. **Pin down the endpoint and bind DN:** Confirm the application is reading the right directory, environment, and service account over a valid TLS connection.
3. **Verify the suffix/root:** Use Root DSE or trusted configuration to confirm the naming context.
4. **Check the specific search base:** Run **ldapsearch -s base** with the final DN sent to the server; if missing, trace parent DNs step by step.
5. **Use a minimal filter:** With a valid base, try **(objectClass=*)**, then **(uid=linh)** and the repository's objectClass conditions.
6. **Verify the scope:** Does OBJECT/ONELEVEL/SUBTREE match the actual OU layout?
7. **Cross-check Spring ContextSource:** Inspect **spring.ldap.base**, relative bases in LdapTemplate, and **@Entry(base)** to avoid suffix duplication.
8. **Cross-check ACLs:** Run the exact same query with the application's bind DN; compare with a sufficiently privileged identity in the lab.
9. **Check referrals/aliases/replicas:** In multi-branch or multi-node topologies, check the host and data update timing.
10. **Add an integration test:** Cover valid/invalid bases and matching/non-matching filters to prevent regressions.

~~~mermaid
flowchart TD
    A["Spring/JNDI reports NameNotFoundException"] --> B["Capture final base DN + LDAP code"]
    B --> C["ldapsearch -s base with same bind/endpoint"]
    C --> D{"Does base exist?"}
    D -->|No| E["Check suffix, parent OU, typos, relative DN"]
    D -->|Yes| F["Check scope, filter, objectClass"]
    F --> G{"Does search return entries?"}
    G -->|Yes| H["Compare LdapTemplate and repository mapping"]
    G -->|No| I["Inspect ACLs, referrals, replicas, data"]
    E --> J["Fix configuration/valid provisioning"]
    H --> K["Write regression test"]
    I --> K
    J --> K
~~~

## 12. Distinguishing from Other LDAP Result Codes and Exceptions

| LDAP Code | LDAP Name | Typical Meaning | Relation to NameNotFoundException |
| --- | --- | --- | --- |
| **0** | success | Search succeeded; may return 0 entries | Not an error |
| **32** | noSuchObject | Requested base/entry does not exist or is hidden by server policy | Typically becomes NameNotFoundException |
| **34** | invalidDNSyntax | Malformed DN syntax | Fix syntax/escaping; do not confuse with 32 |
| **49** | invalidCredentials | Wrong bind credentials | Authentication error, not base |
| **50** | insufficientAccessRights | Not permitted to perform operation | Check ACLs |
| **4** | sizeLimitExceeded | Search capped by entry limit | Do not conclude user does not exist |
| **3** | timeLimitExceeded | Search timed out | Investigate filter, indexes, and limits |
| **10** | referral | Request redirected to another server/naming context | Requires controlled referral handling |
| **65** | objectClassViolation | Entry CRUD violates schema | Distinct from base search errors |
| **68** | entryAlreadyExists | Adding an entry with a duplicate DN | Distinct from DN not found |

**NameNotFoundException** at the JNDI layer is usually the manifestation of **noSuchObject**, but the exception name and cause chain must be inspected rather than guessed from an abbreviated log line. Spring LDAP has exception translation; the class name in the service layer may differ from the original JNDI exception.

For example, a user lacking **mail** does not produce **NameNotFoundException** when searching by uid: the server can return the entry without mail, and the mapper must handle the missing attribute. **noSuchAttribute (16)** usually relates to an operation targeting a non-existent attribute or value, such as certain Modify requests; it does not mean **noSuchObject (32)**.

## 13. Logging and Security Practices During Troubleshooting

Logs are useful when they tell you **where the query was sent**, the **final base**, **filter**, and **returned LDAP code**. However, those values can also contain sensitive data. Log enough information for correlation:

| Log Field | Appropriate Logging Practice |
| --- | --- |
| Request/trace ID | Technical ID to trace a request across services |
| LDAP endpoint | Permitted environment/host name, without credentials |
| Search base | DN allowed by policy; mask user-identifying parts if needed |
| Scope | OBJECT / ONELEVEL / SUBTREE |
| Filter | Parameterized form or attribute + condition type; avoid logging raw personal data |
| Result | Entry count, LDAP code, exception type, execution duration |
| Cause | Keep in internal log systems with restricted access |

In development, you can raise log levels within limits:

~~~yaml
logging:
  level:
    org.springframework.ldap: DEBUG
    org.springframework.data.ldap: DEBUG
~~~

**Do not expect every Spring version to log raw filters/DNs at DEBUG**. When adding custom logs, avoid **Context.SECURITY_CREDENTIALS**, passwords in properties, bind secrets, tokens, or full entry payloads. Do not enable network dumps or JNDI traces that risk leaking data in production.

### 13.1. Security Principles to Uphold

- Use **LDAPS or StartTLS** with certificate verification before sending simple bind credentials.
- Use read accounts with **least privilege**; use admin accounts only in lab environments and when authorized for ACL diagnostics.
- Build LDAP filters using **JNDI filter arguments** or **LdapQueryBuilder** to prevent LDAP injection.
- Use **LdapName/Rdn** when constructing DNs from dynamic input; restrict which OUs users can select.
- Never return raw DNs, LDAP error details, or stack traces in public API responses.
- Never turn a configuration error into a "does not exist" outcome and proceed to delete or overwrite related data in another system.

## 14. Testing to Distinguish Missing Base from Unmatched Filter

A test suite should use deterministic data—for example, branch **ou=people** contains **uid=linh** while **ou=users** does not exist. When using Spring Boot with an embedded LDAP test server, load the corresponding LDIF and configure **ContextSource base=dc=example,dc=org**.

### 14.1. Core Test Cases

| Case | Base | Filter | Expected Outcome |
| --- | --- | --- | --- |
| Entry found | ou=people | (uid=linh) | One entry |
| Filter does not match | ou=people | (uid=khong-co) | Success, 0 entries |
| Missing base | ou=users | (uid=linh) | **noSuchObject (32)** or corresponding behavior per exception-handling config |
| Base duplicates suffix | ou=people,dc=example,dc=org passed as relative DN | (uid=linh) | Detect invalid final DN and handle as configuration error |
| Malformed DN syntax | Malformed DN value | Any | DN syntax error (possibly on client before sending) |
| ACL hides entry | ou=people under restricted reader | (uid=linh) | Do not infer data absence solely from the result |
| Branch change/rename | Old DN of entry | Search/lookup | Detect that old DN is no longer valid |
| Multi-server | Same DN across two endpoints | (uid=linh) | Verify replication and actual consistency |

### 14.2. Integration Test Example with LdapTemplate

Assumes the test initializes the **Spring context**, an **LdapTemplate** bean, the directory contains Linh's entry, and the configuration **does not ignore NameNotFoundException**:

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

class MissingSearchBaseIntegrationTest {
    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void existingBaseWithUnknownUidReturnsEmptyList() {
        List<String> results = ldapTemplate.search(
            query().base("ou=people")
                   .where("uid").is("khong-co"),
            (AttributesMapper<String>) attrs ->
                attrs.get("uid").get().toString());

        assertEquals(0, results.size());
    }

    @Test
    void missingBaseRaisesNameNotFound() {
        assertThrows(NameNotFoundException.class, () ->
            ldapTemplate.search(
                query().base("ou=users")
                       .where("uid").is("linh"),
                (AttributesMapper<String>) attrs ->
                    attrs.get("uid").get().toString()));
    }
}
~~~

This is illustrative code placed **inside an already-configured integration test environment**; in a real project you must add the Spring test extension and server configuration per your framework setup. If the template is configured to **ignore NameNotFoundException**, a test expecting the exception no longer reflects that configuration; test the actual deployed policy while keeping a test at the LDAP/JNDI level to verify the underlying result code.

**Mocking LdapRepository is not enough** to prove the server returns code 32, DN concatenation, ACLs, and exception translation behavior. At least one test must run against a real or embedded directory. If tests require OpenLDAP-specific behavior (ACLs, schema, referrals), use that server type rather than assuming an UnboundID/LDAP mock behaves identically.

## 15. Practice Exercises and Review Questions

**Exercise 1 — Fix a Wrong Search Base**

Given the Spring Boot configuration:

~~~yaml
spring:
  ldap:
    base: "dc=example,dc=org"
~~~

Query code:

~~~java
query().base("ou=users")
    .where("uid").is("linh");
~~~

Only **ou=people,dc=example,dc=org** exists in the directory. Explain why **NameNotFoundException** can occur, and then fix it to **query().base("ou=people")**.

**Exercise 2 — Distinguish Errors from Empty Results**

Run the two queries from section 4 with the same bind DN and endpoint:

- Base **ou=people**, filter **(uid=khong-co)**.
- Base **ou=users**, filter **(uid=linh)**.

Record the entry count, result code, and message. Explain why both should not be turned into **Optional.empty()**.

**Review Questions:**

1. How does LDAP **noSuchObject (32)** differ from **Search success with 0 entries**?
2. How do the packages of **NameNotFoundException** in JNDI and Spring LDAP differ?
3. Why can **spring.ldap.base** and **@Entry(base)** together contribute to building the wrong search base?
4. When should you check **ACLs** before concluding an OU or entry does not exist?
5. Why will changing only the filter or search scope fail to fix a missing base DN?
6. Should an OU be created inside the **NameNotFoundException** catch block of a read request? Why or why not?
7. Why is an empty repository result insufficient proof that a user does not exist in the directory?
8. Which tests must be run against a real or embedded LDAP server to reproduce code 32?

## 16. Key Takeaways

**NameNotFoundException** during an LDAP search typically indicates that **the DN used as the search base or target DN cannot be located by the server**, commonly associated with **noSuchObject (32)**. This differs from a non-matching filter under a valid base. When troubleshooting in a Spring Data LDAP application, verify **endpoint → bind DN → suffix → final search base DN → scope → filter → ACLs → repository mapping**, using **ldapsearch** as a baseline and preserving cause details in internal logs. Treat a **missing fixed base** as a configuration/directory issue to be fixed rather than silently returning an empty list.

## References

- [RFC 4511 — LDAPv3 Search Operation](https://www.rfc-editor.org/rfc/rfc4511.html#section-4.5): baseObject, scope, filter, and SearchResultDone.
- [RFC 4511 — LDAPResult and result codes](https://www.rfc-editor.org/rfc/rfc4511.html#section-4.1.9): LDAP result codes and matchedDN information.
- [Java JNDI — NameNotFoundException](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/NameNotFoundException.html): JNDI exception type when a name cannot be found.
- [Java JNDI — DirContext](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/DirContext.html): search, scope, and directory attributes.
- [Spring LDAP — Reference](https://docs.spring.io/spring-ldap/reference/): ContextSource, LdapTemplate, and exception translation.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): search APIs and NameNotFoundException handling.
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and LDAP object-directory mapping.
