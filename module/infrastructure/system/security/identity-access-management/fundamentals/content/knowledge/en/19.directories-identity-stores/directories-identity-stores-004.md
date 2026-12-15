# LDAP directory

## 1. Where does an LDAP directory fit in an IAM system?

An enterprise has multiple applications that all need to know which employees are active, what their work email is, and which groups they belong to. If each application maintains a separate list, information easily diverges: someone who has left the company still remains in a group in one place, while someone who transferred departments is still recognized with old data elsewhere.

**LDAP — Lightweight Directory Access Protocol** is a protocol for accessing directory services. When saying "LDAP directory," we generally mean a directory service that provides an LDAP interface to search, read, and manage structured entries.

Protocol must be distinguished from product: LDAP is not the name of a single database, nor does it prescribe an organization's entire IAM policy. Directory servers, schemas, authorization mechanisms, and extensions depend on the deployed system.

In IAM, a directory can hold user profiles, groups, organizational units, and certain data used for authentication. Applications or IdPs use that data according to an integration contract. A successful query does not by itself prove the user has permission for every application resource.

This lesson focuses on reading directory models, performing searches, understanding Bind and TLS, managing identifiers, protecting queries, and Java integration. All DNs, hostnames, accounts, and illustrative data are hypothetical.

## 2. Directory, identity store, and IdP have different roles

| Component | Primary role in the illustrative architecture |
| --- | --- |
| Directory | Organizes entries and attributes; provides ways to access, search, and update |
| Identity store | Place storing identities or related data; may use a directory or another model |
| Identity provider — IdP | Performs authentication flows and issues results to applications per supported protocol |
| Provisioning service | Creates, updates, suspends, or deletes accounts according to sources and policies |
| Authorization service | Evaluates which actions a principal is allowed to perform on which resources |
| Business application | Enforces permissions over its own data and actions |

An architecture may look like:

```mermaid
flowchart LR
    HR["HR Source"] --> P["Provisioning"]
    P --> D["LDAP directory"]
    D --> I["IdP"]
    I --> A["Application"]
    A --> Z["Authorization policy"]
```

The diagram illustrates separation of responsibilities, without asserting that every IdP must use LDAP or every application must query the directory directly.

LDAP is not a browser login protocol equivalent to OIDC. The fact that a directory allows checking credentials does not automatically create browser redirect flows, federation sessions, consent, or application step-up.

A directory is also not required to be the authoritative origin for every attribute. Department may come from HR, preferred name may be managed by the user, and project permissions may be approved by resource owners.

## 3. Data model: entry, attribute, and objectClass

Directory information is represented by entries. Each entry has a distinguished name and a set of attributes; schema describes data types and constraints. [RFC 4512 — Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html).

An illustrative user entry in LDIF format:

```ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Minh An
sn: Nguyen
displayName: Minh An
mail: an@example.org
```

This is illustrative data for a schema supporting the object classes above; it is not an executed command. Name values use ASCII to simplify the LDIF example, not a requirement that human names be written without diacritics.

Components to recognize:

- `dn` is the entry's Distinguished Name; in LDIF it expresses the entry's location and name.
- `objectClass` indicates which classes the entry belongs to per schema.
- `uid`, `cn`, `sn`, `displayName`, and `mail` are attributes in the illustrative schema.
- An attribute can have multiple values if the schema allows; do not treat every entry like a row with only one string per column.

For example, two email addresses may appear as two values of one attribute, depending on schema. A library returning "the first value" does not mean it is the primary email in business logic.

`objectClass` is also not an application role. An entry with class `inetOrgPerson` does not mean it is an instructor, administrator, or an account currently allowed to sign in.

## 4. DIT, DN, and RDN

### 4.1. Reading a directory tree

An illustrative Directory Information Tree — DIT:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   └── uid=binh
├── ou=groups
│   ├── cn=java-learners
│   └── cn=grade-reviewers
└── ou=services
    └── cn=learning-reader
```

Full DN of An's entry:

```text
uid=an,ou=people,dc=example,dc=org
```

The RDN of that entry, relative to parent `ou=people`, is:

```text
uid=an
```

Values like `dc=example,dc=org` are often used to build a naming context based on the organization's domain name, but a DN is not itself the network address of an LDAP server. Do not turn it into a connection URL through arbitrary string concatenation.

`ou=people` is an entry or branch by design. An OU name does not automatically create an authorization boundary. If the server lacks appropriate ACLs, splitting two tenants into two OUs does not prove their data is isolated.

### 4.2. DNs have their own syntax

A DN may contain characters requiring escaping, multi-valued RDNs, or values with commas. Do not split a DN with `split(",")` and assume its structure was parsed properly.

RFC 4514 specifies the string representation of DNs and does not define a single unique canonical string for every DN. [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html).

For example, a common name value containing a comma must be represented properly:

```text
cn=Nguyen\, An,ou=people,dc=example,dc=org
```

When building an RDN in Java, use a name-handling API instead of manual concatenation:

```java
import javax.naming.ldap.Rdn;

Rdn rdn = new Rdn("cn", "Nguyen, An");
System.out.println(rdn);
```

The API helps represent name components; it does not decide whether the caller has permission to write an entry at that location.

### 4.3. DN is not an immutable account key

Changing an RDN or moving an entry to another branch can change the DN while the principal remains the same person.

A connector should have a mapping from a stable source identifier to the internal account. If the directory supports `entryUUID` per RFC 4530, it can be used per the source contract rather than taking DN as a permanent key. [RFC 4530 — entryUUID Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530.html).

In application design:

```text
directory_source_id + stable_entry_id
    -> internal subject_id

current_dn
    -> current location used for appropriate LDAP operations
```

Do not assume every server has `entryUUID`; the actual stable attribute and behavior when deleting and recreating an entry must be determined. Email and display name are not safe fallbacks when mapping is missing.

## 5. LDAP operations to know

LDAP defines operations such as Bind, Search, Add, Modify, Delete, Modify DN, and Compare. [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html).

| Operation | General meaning |
| --- | --- |
| Bind | Establishes the connection's authentication state according to the mechanism used |
| Search | Finds entries within specified scope and conditions |
| Add | Adds an entry |
| Modify | Changes attributes of an entry |
| Delete | Deletes an entry |
| Modify DN | Renames or moves an entry per server capabilities and conditions |
| Compare | Checks an attribute value per matching rules |
| Unbind | Ends the LDAP session per protocol |

In a login flow, it may be necessary to Search to find an entry and then Bind with the user's credentials. The two operations answer two different questions: which entry was found, and whether the user proved control of the credentials.

Do not use Compare on a password attribute as a makeshift substitute for an authentication workflow. Nor should you read password hashes from the directory to the application to compare them yourself unless the architecture requires it and has appropriate mechanisms.

Permission to perform an operation is evaluated by the server according to connection state and its policies. A successful Bind does not mean permission to search every entry or modify every attribute.

## 6. Search: base DN, scope, filter, and returned attributes

A query needs to be defined by multiple components, not just a username string.

```text
Base DN:
  ou=people,dc=example,dc=org

Scope:
  subtree

Filter:
  (&(objectClass=inetOrgPerson)(uid=an))

Attributes:
  entryUUID, displayName

Limits:
  appropriate result count and time limits
```

### 6.1. Choosing the right scope

| Scope | Search coverage |
| --- | --- |
| Base object | Only the entry at the base DN itself |
| Single level | Direct child entries of the base |
| Subtree | Base and entries beneath it within query scope |

If you only need to read a known entry, searching the entire tree is unnecessary. If you need to find users under an OU with multiple sub-branches, single level may miss users in deeper branches.

Base DN, structural filter, and attribute names should come from controlled configuration. Do not let end users arbitrarily pick a base pointing to another tenant or request security attributes to be returned.

### 6.2. Understanding filter syntax

Illustrative filters:

```text
(uid=an)
(&(objectClass=inetOrgPerson)(uid=an))
(|(uid=an)(uid=binh))
(mail=*)
```

The last filter asks whether the attribute has a value present; it does not check whether the email is verified. The `*` character has special meaning in filters, not always a literal data character.

Attribute matching rules depend on schema and matching rule definitions. Do not assume all values compare identically, or automatically lowercase all data before searching.

### 6.3. Not found does not necessarily mean non-existent

Results can be affected by base, scope, ACLs, aliases/referrals, query limits, and replica state. A service account lacking read permission may not see an existing entry.

For login lookups, do not take "the first result" if multiple entries match the condition. The exact principal must be uniquely identified within the chosen scope; if data is ambiguous or the query is incomplete, stop according to the flow's policy.

Queries enumerating all users for synchronization have different requirements from single-user lookups. Pagination and server limits must be handled according to verified capabilities; an empty page or mid-stream error does not prove the entire directory is out of data.

## 7. LDAP injection: escape according to context

A common mistake is concatenating input directly into a filter:

```java
String filter = "(&(objectClass=inetOrgPerson)(uid=" + login + "))";
```

If input contains characters meaningful in the filter language, the query condition can be altered. Length validation is helpful, but does not replace context-appropriate value handling.

Three contexts must be distinguished:

| Context | Handling approach |
| --- | --- |
| Value in a search filter | Use a filter parameter API or filter encoder |
| Value in an RDN/DN | Use a name API like Rdn, LdapName, or context-appropriate encoder |
| LDAP URL component | Use an appropriate URL builder; do not substitute filter rules |

RFC 4515 describes escaping in filter representations. Filter escaping and DN escaping are not interchangeable algorithms. [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html).

With JNDI, one can keep the structural filter fixed and pass values via `filterArgs`:

```java
directory.search(
        PEOPLE_BASE,
        "(&(objectClass=inetOrgPerson)(uid={0}))",
        new Object[] { login },
        controls);
```

The `DirContext.search` API supports substituting string arguments while handling filter special characters. [Java — DirContext.search](https://docs.oracle.com/en/java/javase/25/docs/api/java.naming/javax/naming/directory/DirContext.html).

This protects the **value** placed into the template. Do not turn attribute names, operators, base DNs, or the entire filter template into arbitrary client input and assume parameterization handles all query permissions.

## 8. Bind, TLS, and the empty password trap

### 8.1. Bind describes connection state

A connection may Bind with a service account to read permitted attributes. That only authenticates the service account.

If the application subsequently finds entry `uid=an`, nothing in that sequence proves the person entering An's name knows An's credentials. Confusing a Search result with authentication is a severe modeling flaw.

Simple Bind has anonymous, unauthenticated, and name/password cases; empty passwords have semantics requiring special attention. [RFC 4513, §5.1](https://www.rfc-editor.org/rfc/rfc4513.html#section-5.1).

An application using name/password for login must reject zero-length passwords before executing Bind. Do not evaluate "Bind returned success" as login evidence if the actual request did not establish the intended identity under the desired mechanism.

### 8.2. Simple does not mean encrypted

Simple Bind does not protect passwords in transit on its own. One integration choice is using TLS from the start via LDAPS; another is upgrading the connection with StartTLS before sending credentials.

Common ports are 389 for LDAP and 636 for LDAPS, but actual ports depend on configuration. Port numbers are not proof that a connection is secure.

Deployment conditions to resolve include verifying server identity, trust anchors, hostnames, TLS policy, and establishing the channel before sending secrets. Do not disable certificate verification or fall back to an unprotected connection when TLS fails.

With StartTLS, do not send credentials first and upgrade afterward. If the upgrade fails, the flow must terminate per policy; do not proceed with Simple Bind as if TLS were active.

### 8.3. SASL and MFA must be understood by specific mechanism

LDAP may use SASL mechanisms supported by server and client. Not every mechanism provides the same protection properties or assurance level.

A Simple Bind with a password over TLS does not by itself prove MFA was performed. If the application needs step-up, phishing resistance, or an authentication context per a profile, an architecture and protocol meeting that requirement must be chosen rather than inferring it from the directory accepting Bind.

## 9. Java example: looking up a unique entry

The following example uses Java 17+ and JNDI in module `java.naming`. It performs **identity lookup using a service account**, does not yet authenticate the user's password, and does not create an application session.

Configuration assumptions:

- The server supports LDAP over TLS from the outset at the configured LDAPS endpoint.
- The runtime has appropriate trust configuration and hostname verification; no custom socket bypasses checks.
- The service account only has permission to read necessary entries and attributes.
- The source schema supports `inetOrgPerson`, `uid`, and operational attribute `entryUUID`.
- Administrative procedures ensure usernames are unique within the lookup scope; code still checks for ambiguous results it sees.

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class LdapIdentityLookup {

    private static final String DIRECTORY_SOURCE = "corp-directory-prod";
    private static final String LDAP_URL =
            "ldaps://ldap.example.org:636";
    private static final String PEOPLE_BASE =
            "ou=people,dc=example,dc=org";
    private static final String READER_DN =
            "cn=learning-reader,ou=services,dc=example,dc=org";

    public record DirectoryIdentity(
            String sourceId,
            String stableEntryId,
            String currentDn) {
    }

    public static DirectoryIdentity lookup(
            String login,
            String servicePassword) throws NamingException {

        if (login == null || login.isBlank() || login.length() > 128) {
            throw new IllegalArgumentException("Invalid login identifier");
        }

        if (servicePassword == null || servicePassword.isEmpty()) {
            throw new IllegalArgumentException("Missing service credential");
        }

        Hashtable<String, Object> environment = new Hashtable<>();
        environment.put(
                Context.INITIAL_CONTEXT_FACTORY,
                "com.sun.jndi.ldap.LdapCtxFactory");
        environment.put(Context.PROVIDER_URL, LDAP_URL);
        environment.put(Context.SECURITY_AUTHENTICATION, "simple");
        environment.put(Context.SECURITY_PRINCIPAL, READER_DN);
        environment.put(Context.SECURITY_CREDENTIALS, servicePassword);
        environment.put(Context.REFERRAL, "throw");
        environment.put("com.sun.jndi.ldap.connect.timeout", "3000");
        environment.put("com.sun.jndi.ldap.read.timeout", "4000");
        environment.put("com.sun.jndi.ldap.connect.pool", "false");

        DirContext directory = new InitialDirContext(environment);
        try {
            return findUnique(directory, login);
        } finally {
            directory.close();
        }
    }

    private static DirectoryIdentity findUnique(
            DirContext directory,
            String login) throws NamingException {

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setCountLimit(2);
        controls.setTimeLimit(2000);
        controls.setReturningObjFlag(false);
        controls.setReturningAttributes(new String[] { "entryUUID" });

        NamingEnumeration<SearchResult> results = directory.search(
                PEOPLE_BASE,
                "(&(objectClass=inetOrgPerson)(uid={0}))",
                new Object[] { login },
                controls);

        try {
            if (!results.hasMore()) {
                throw new NamingException("Identity not found in search scope");
            }

            SearchResult candidate = results.next();

            if (results.hasMore()) {
                throw new NamingException("Ambiguous identity");
            }

            String stableId = requireSingleString(
                    candidate.getAttributes(), "entryUUID");
            String dn = candidate.getNameInNamespace();

            if (dn == null || dn.isBlank()) {
                throw new NamingException("Missing entry DN");
            }

            return new DirectoryIdentity(DIRECTORY_SOURCE, stableId, dn);
        } finally {
            results.close();
        }
    }

    private static String requireSingleString(
            Attributes attributes,
            String attributeName) throws NamingException {

        Attribute attribute = attributes.get(attributeName);
        if (attribute == null || attribute.size() != 1) {
            throw new NamingException("Missing or ambiguous stable identifier");
        }

        Object value = attribute.get();
        if (!(value instanceof String text) || text.isBlank()) {
            throw new NamingException("Unsupported stable identifier value");
        }

        return text;
    }
}
```

`servicePassword` must be passed in by the deployment environment's secret-provisioning mechanism, not the password of the person entering a username. Do not hardcode or log that value. The example uses the integration API's `String` type and does not claim it can scrub all copies of the secret from memory.

A successful result has the form:

```text
sourceId      = corp-directory-prod
stableEntryId = UUID issued by directory for the entry
currentDn     = full DN returned by provider
```

There is no fixed output without a corresponding live server, schema, ACLs, and real data. The code snippet is an integration example, not proof of a successful connection to a running directory.

The properties `com.sun.jndi.ldap.connect.timeout` and `read.timeout` belong to the default LDAP provider in the JDK; do not assume another provider shares the same contract. [Java SE 17 — Module java.naming](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/module-summary.html).

Limitations of the example:

1. A count limit of 2 aims to detect ambiguous cases rather than picking one person arbitrarily. If the server returns a size-limit error or mid-stream failure, the exception must fail the lookup; do not use a partially received entry to proceed with login.
2. Connect timeout, read timeout, and search time limit do not by themselves form an overall deadline for the entire request. Real systems need time budgets and concurrency limits at the calling layer.
3. Referral mode `throw` requires explicit handling rather than automatically following sources referred by the server. It is not a mechanism for configuring the full topology of a distributed system.
4. Disabling object return for attribute queries keeps the goal focused on reading data. Do not call `getObject()` or reconstruct arbitrary objects from directory data for a function needing only identity attributes.
5. Missing `entryUUID` may be caused by schema or ACLs, not necessarily because the user does not exist. The connector must be configured properly; do not fall back to email to silently create new mappings.

## 10. From lookup to user authentication

If a system requires direct authentication via LDAP, the general flow may be:

```text
1. Receive login identifier and credential.
2. Reject missing or zero-length credentials.
3. Look up the exact entry within configured scope and schema.
4. Use a separate connection to execute the user's authentication mechanism.
5. Check the outcome and account conditions per the source's contract.
6. Map the stable entry identifier to the internal subject.
7. Evaluate tenant, permissions, and application assurance requirements.
8. Create an application session per session policy.
```

Do not trim passwords or automatically lowercase them. Altering the secret before sending can corrupt credential semantics.

The reader's connection and the user authentication connection must have clear boundaries. Bind state is tied to the connection; do not share a context that can be rebound across multiple requests and assume it always carries the same identity.

Connection pooling must be designed according to authentication mechanism and usage state. Oracle notes not to use pooling for contexts intended to change security properties or perform StartTLS because the provider does not track those changes in the required way. [Oracle — LDAP Connection Pooling](https://docs.oracle.com/javase/tutorial/jndi/ldap/pool.html).

If the application uses an IdP as the authentication hub, credential checking may reside at the IdP rather than the web application. In that case, the application handles the IdP's protocol result and does not treat an LDAP query as evidence for a browser session.

LDAP Bind also does not create an application session cookie, add roles, or refresh contexts across all devices of the same user.

## 11. Group membership and permission mapping

An illustrative group, assuming the referenced users exist:

```ldif
dn: cn=java-learners,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: java-learners
member: uid=an,ou=people,dc=example,dc=org
member: uid=binh,ou=people,dc=example,dc=org
```

`groupOfNames` and `member` are schema components described in RFC 4519. Do not assume every directory organizes groups under this schema. [RFC 4519 — Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html).

Questions the connector must answer:

- Does membership sit on the group, on the user, get dynamically derived, or get created by an extension mechanism?
- Does the server return indirect membership through nested groups?
- If group cycles exist, how does the processing layer detect them and bound depth?
- When a member's DN changes, by what mechanism are references updated?
- Do read permissions allow the connector to see all relevant groups?
- Is cached state still accurate when membership was just revoked?

Do not assume `memberOf` exists on every LDAP server or updates identically. Also do not assume placing a group inside another group's `member` attribute causes all applications to interpret indirect permissions the same way.

An application mapping might be:

```text
Directory source A
+ stable group G42
+ tenant scope T1
    -> role LEARNER in T1
```

One should not write a rule saying "a group named Admin in any directory has platform-wide administrative permissions." Group names can change, collide in other branches, or belong to a source not trusted for that type of permission.

If a group grants important permissions, whoever is allowed to modify that group's membership also holds an indirect permission-granting path. Group write permissions must be controlled accordingly.

A user may belong to a valid group while the account is suspended. The final decision still must evaluate account status, tenant, and action, not just the presence of a group string.

## 12. ACLs, service accounts, and tenant boundaries

LDAP servers have access control mechanisms, but ACL syntax and administration models depend on implementation. Do not copy an ACL configuration from one product to another and assume its meaning is preserved.

For an identity-lookup-only connector, the permission contract may be:

```text
Allowed:
  find users in the branch serving the application;
  read stable identifiers and required attributes;
  read groups allowed as mapping inputs.

Not allowed:
  read unnecessary credential data;
  modify users or groups;
  grant privileges to the service account itself;
  query tenants outside integration scope.
```

This is a permission design that must be configured and verified at the server, not an automatic effect of naming a Java variable `reader`.

If a connector performs both provisioning and authentication, which credentials and call paths have write permissions must be clearly defined. Do not give directory admin permissions to every application instance just for Search convenience.

Clients limiting returned attributes reduces transmitted data, but does not replace ACLs. An entity with overly broad server permissions can still send other queries if credentials are used outside the intended code snippet.

For multi-tenancy, both server and application must agree on sources, bases, mappings, and administrative scope. Do not take a tenant from the request body and concatenate it directly into a DN to select a branch; one must check which tenants the caller is permitted to operate on and map the corresponding configuration.

## 13. Schema and server capabilities must be verified

A schema used in an example does not become a universal schema for all products. Attributes such as username, suspension state, group membership, stable identifier, and password change method must be determined for the actual source.

A connector contract may record:

| Component | Configuration examples to specify |
| --- | --- |
| Endpoint and trust | Allowed servers, TLS, trusted certificates |
| Naming context | Base DN serving the proper scope |
| User schema | Object class and attribute for username search |
| Stable identity | Stable attribute, value type, uniqueness scope |
| Status | How the source represents active or restricted accounts |
| Group schema | Where membership is stored and how indirect groups are handled |
| Controls and extensions | Capabilities needed for paging or synchronization |
| Connector permissions | Branches and attributes permitted to read or write |
| Limits | Result count, time, rate limits, and error handling |

The server's Root DSE and schema info can help discover naming contexts, mechanisms, or supported controls, depending on permissions and implementation. Capability discovery does not replace configuration approval: applications must not arbitrarily pick every visible branch and scan everything.

Do not assume an `active` column is a standard LDAP attribute representing every suspension case. A directory may have multiple conditions: temporary lock due to bad authentication, expired credentials, business suspension, or login restrictions. Connectors must understand which conditions to check and which source is responsible.

An `undefinedAttributeType` error or object class violation typically requires fixing schema or configuration mappings. Do not work around it by ignoring critical fields, switching status attributes arbitrarily, or falling back to trusting email to continue login.

## 14. Directory updates and identity lifecycle

### 14.1. A Modify operation is not the whole update process

Updating an entry may be part of a department transfer, group change, or account suspension. After directory data changes, target systems and application sessions also need to reflect the new state.

Example of transferring a learner to another class:

```text
Authoritative source:
  confirms learner moved from class A to class B.

Provisioning:
  updates corresponding relationships or groups.

Application:
  re-evaluates permissions to read materials, submit work, and class data.

Sessions and caches:
  do not continue using old permissions beyond policy-allowed time.

Reconciliation:
  confirms actual state at related points.
```

Do not assume modifying `department` or changing OU automatically revokes every permission in every application. Only designed mappings and enforcement mechanisms take effect.

A Modify request on one entry does not automatically create an atomic transaction across multiple entries or multiple servers. If the deployment needs an extension or coordination mechanism, support and usage conditions must be verified; do not infer it from the name "directory."

### 14.2. Changing DN must preserve mapping to the right principal

When a user is renamed or moved across branches, the connector must update the current location while preserving the link to the internal subject if the stable identifier still represents the same entry.

Group references using DNs may need updating according to product mechanisms. Do not assume the server automatically fixes all references as well as application caches.

If an entry is deleted and a new entry created with the same `uid`, one must check whether this is a new principal per the source contract. Do not automatically reassign the old subject just because the username matches.

### 14.3. Separating source data from derived permissions

A group may grant baseline permissions, but not necessarily all business permissions. If permissions are granted from multiple bases, one must know which bases expire when membership changes.

Conversely, someone allowed to edit an attribute used in ABAC may control an authorization input. Do not let self-service modify fields that can self-elevate permissions simply because they are displayed in the "profile" section.

## 15. Replication, caches, and incomplete results

A directory may have replicas for availability or load distribution. Consistency levels, topology, and propagation times depend on implementation.

For example, a user was just removed from a group on the write source, yet a replica still returns the old membership. A sensitive API using stale data may allow an action that is no longer appropriate.

The design needs to define acceptable lag and how de-provisioning is handled:

- Enforcement points use current data or a revocation mechanism effective within required limits.
- Caches have appropriate TTLs, key scopes, and invalidation methods.
- Issued tokens do not automatically change their contents when the directory changes.
- Suspension in the directory does not by itself prove application sessions and refresh grants have been revoked.
- Source communication errors must be handled according to the action's policy.

There is no single choice for all applications. What must be clear is how long changes take to take effect, which system is responsible, and how to know that goal has been achieved.

For full directory synchronization, distinguish:

```text
Complete scan finding no entry
    versus
Interrupted scan, missing pages, or lacking permission to read entry.
```

Do not bulk-delete accounts or revoke all memberships simply because a Search returned incomplete data due to an error. A snapshot is only valid for reconciliation when scan completion conditions are satisfied.

Similarly, do not retain old permissions indefinitely just because the connector keeps failing. Operational state, alerts, and handling of remaining valid permissions according to risk are required.

If storing a cursor or progress marker, its scope and lifecycle must be understood. Do not assume a paging cookie is a long-term change token or that timestamps from different servers can be compared as a single global version.

## 16. Operational errors and auditing

### 16.1. Classifying errors before retrying

| Situation | Handling direction in design |
| --- | --- |
| Invalid certificate or hostname | Check trust and endpoint; do not drop TLS to continue |
| Connection or read timeout | Handle source error, time budget, and bounded retry |
| Wrong service account credential | Check rotation and configuration; do not fall back to anonymous |
| No results | Check login, scope, and visibility permissions per flow requirements |
| Multiple results | Stop identification and handle ambiguous data |
| Query limit error | Do not use partial result set as a complete scan |
| Referral | Apply allowed source policy; do not send credentials outward automatically |
| Insufficient read or write permission | Fix ACL contract; do not escalate to directory admin by default |
| Schema mismatch | Check object class, attributes, and mappings |
| Stale replica or cache | Reconcile and enforce change-effectiveness requirements |

Externally, appropriate messages may be needed to avoid disclosing accounts and internal structure. Internally, user credential errors must still be distinguished from an unavailable directory; lumping everything into "wrong password" makes operations struggle to find root causes.

Retrying an authentication request can also impact the source's anti-guessing or account lockout policies. Do not retry indefinitely assuming every Bind error is a transient network error.

For write operations, after a connection-loss error, determine whether the outcome might already have been applied. Do not automatically resend every Add or Modify command without considering idempotency and current state.

### 16.2. What should be written to audit logs?

Useful information may include:

```text
directory_source_id
operation type
subject or stable entry reference once identified
configured tenant/base scope
outcome and error category
processing duration
correlation_id
connector configuration version
```

DNs, usernames, and filter contents may contain personal data. Readers must be restricted, data masked when appropriate, and credentials kept out of error messages.

Do not log the entire JNDI environment: it may contain `SECURITY_CREDENTIALS`. Do not log user passwords, reader secrets, or all returned attributes just to record a lookup.

A "Search succeeded" log is not a "user authenticated" log. If creating an application session, that event needs authentication evidence and accurate subject info; do not rename events to mask missing steps.

## 17. Self-practice scenarios

### Scenario A: user found but credentials not checked

The service account Searches and finds An's entry. The application creates a session for An immediately after the query returns a result.

**Expected outcome:** reject that design. The reader only proves the service has permission to find the entry; a user authentication mechanism and related conditions are required before creating a session.

### Scenario B: empty password

A form submits a non-empty username and a zero-length password. A Bind reports no error under the current server configuration.

**Expected outcome:** the application must not treat this as a valid login. The name/password flow must reject empty secrets and properly control the authentication mechanism; success of an operation with different semantics does not substitute for evidence.

### Scenario C: input containing asterisks or parentheses

A user enters a string containing characters meaningful in filters.

**Expected outcome:** the filter template keeps its structure and input is treated solely as a value. Do not concatenate strings or use a DN encoder in place of a filter encoder.

### Scenario D: two entries with the same uid

Within the scope visible to the connector, two entries satisfy the `uid` condition.

**Expected outcome:** do not pick the first entry. Resolve the ambiguity at the source or configure the proper scope; do not let result ordering decide who logs in.

### Scenario E: moving OUs

An entry is moved from an old branch to a new branch, with the stable identifier unchanged.

**Expected outcome:** the connector updates the current DN and preserves the mapping to the subject if the source contract confirms it is the same entry. Recheck related group references, search bases, and ACLs.

### Scenario F: group revocation has not propagated to replica

The write source removed the permission, while a replica still returns the old membership.

**Expected outcome:** apply a mechanism ensuring effectiveness according to the action's policy. Do not conclude permissions are revoked across the entire application just because a Modify command succeeded.

### Scenario G: server returns a referral

A Search returns a reference to another server.

**Expected outcome:** handle according to the allowed source list, trust, and credential policy. Do not automatically forward reader or user secrets to an unapproved endpoint.

### Scenario H: sync scan stops midway

The connector receives several pages and then times out; many users do not appear in the received data.

**Expected outcome:** mark the scan as incomplete. Do not use absence in a failed snapshot as evidence that large numbers of users were deleted or left groups.

## 18. Applying to IAM systems

A clear LDAP integration needs to know which source serves the data, which schema is used, where the search scope is, which credentials have read or write permissions, and which attributes are truly stable for linking principals.

When using directory data for access, separate lookup, authentication, and authorization. When changing data, track impacts on groups, mappings, replicas, caches, and application sessions. When encountering errors, distinguish missing evidence from a confirmed negative result.

LDAP provides the protocol for working with a directory. The security of an IAM integration comes from how the system binds that protocol to identifiers, write permissions, authoritative sources, and actual enforcement points.
