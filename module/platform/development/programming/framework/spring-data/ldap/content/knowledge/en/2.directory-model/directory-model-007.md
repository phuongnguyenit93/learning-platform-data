# Identifying entries by DN and distinguishing them from login names

## Lesson objectives

In **SPRING_DATA_LDAP**, a Java application accesses an LDAP directory via a **Spring Data LDAP repository** or **LdapTemplate**. An entry is placed at a position in the directory tree and has a **distinguished name (DN)**, **objectClass** values, and schema attributes. Applications also typically have a string that a user types to sign in, such as **an**, **an.tran**, or **an@example.org**.

These two are easily confused: **a DN is the entry's distinguished name in the LDAP tree, whereas a login name is an identifier chosen by the system to recognize a user during authentication**. A login name may be stored in **uid**, **sAMAccountName**, **userPrincipalName**, or another attribute, depending on the LDAP server and organizational policy. They **do not have to match**.

This lesson in the **Directory Model** chapter focuses on identifying entries by DN, the difference between a DN and a login name, and the consequences when bringing both concepts into Spring Data LDAP. After this lesson, you will be able to:

- Correctly read **RDN**, **DN**, **parent DN**, **base DN**, and **naming context** in an LDAP tree.
- Explain why **uid=an** in a DN does not mean "an" is always the login account, and why a DN may start with **cn** instead of **uid**.
- Distinguish **uid**, **cn**, **mail**, **sAMAccountName**, **userPrincipalName (UPN)**, and **objectGUID/entryUUID** from a DN.
- Choose properly between **looking up by DN** and **searching by login attribute**, rather than guessing a DN from a username.
- Map **@Id Name**, **@Entry**, and **@Attribute** in Spring Data LDAP, and search entries safely using LdapTemplate.
- Design an LDAP authentication flow: **resolve the entry matching the username → verify credentials via secure bind**, instead of directly comparing password attributes.
- Understand why **renaming/moving an entry can change its DN** without necessarily changing its login name, and why a login name might not be unique across the whole directory.
- Test DN escaping, LDAP filter escaping, search scope, uniqueness, permissions, and TLS connections.

## 1. A DN identifies an entry in a tree

Example of a simple directory:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   └── uid=binh
└── ou=groups
    └── cn=backend
~~~

An's entry has the full DN:

~~~text
uid=an,ou=people,dc=example,dc=org
~~~

Read the DN from left to right, starting at the specific entry and moving up through parent levels:

| Component | Meaning in the example | Term |
| --- | --- | --- |
| **uid=an** | Name of An's entry within its parent | **Relative Distinguished Name (RDN)** |
| **ou=people** | Direct parent entry of An | An RDN of the parent |
| **dc=example,dc=org** | Naming suffix of the directory | Configured **base/naming context** |
| **uid=an,ou=people,dc=example,dc=org** | Full distinguished name of An in the naming context | **DN** |

An **RDN** typically has the form **attributeType=value**, such as **uid=an**. A **DN** joins RDNs in order from the entry up toward the tree root. The RDN **uid=an** alone is not enough to locate an entry across the tree: you must know which parent it lives under.

Two entries can share the same RDN under different parents:

~~~text
uid=an,ou=employees,dc=example,dc=org
uid=an,ou=contractors,dc=example,dc=org
~~~

These are **two distinct DNs**, so structurally in LDAP they are two distinct entries. Under the same parent, two entries cannot share the same DN; however, LDAP does not automatically enforce that the **uid** attribute is unique across all branches.

### 1.1. A DN is a structured name, not a filesystem path

An LDAP DN is not like **/home/people/an**. The components **uid**, **ou**, and **dc** are **attribute types** in the LDAP schema, not mandatory keywords in a fixed tree template.

Another directory might name users with:

~~~text
cn=An Tran,ou=employees,dc=example,dc=org
~~~

That entry can still hold the attribute **uid: an**. Likewise, no protocol rule says all users must reside in **ou=people** or all groups must reside in **ou=groups**. Those are common administrative conventions that must fit the schema, ACLs, and application.

**A DN is not a regular attribute always named `dn`.** In LDIF, the **dn:** line specifies the entry's name. Many LDAP servers expose operational or vendor-specific attributes representing the DN, yet you should not assume a filter **(dn=...)** is a portable way to find entries.

### 1.2. A DN is not a permanent key

A DN distinguishes an entry **at its current location**. When an LDAP server permits **Modify DN (rename/move)**, the DN can change:

~~~text
Before:
  uid=an,ou=people,dc=example,dc=org

After moving branches:
  uid=an,ou=alumni,dc=example,dc=org
~~~

The entry may remain the same internal directory object according to the server, yet **the DN string has changed**. Therefore, a DN is valuable for current LDAP access, but it should not be assumed to be an **immutable business ID** stored long-term across all systems.

### 1.3. DN, RDN, and base DN when using Spring LDAP

Suppose **ContextSource** has base:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-reader,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

Then:

| Concept | Illustrative value |
| --- | --- |
| **Server URL** | **ldaps://ldap.example.org:636** |
| **ContextSource base DN** | **dc=example,dc=org** |
| **Full user DN** | **uid=an,ou=people,dc=example,dc=org** |
| **DN relative to base** | **uid=an,ou=people** |
| **User RDN** | **uid=an** |
| **Application bind DN** | **uid=svc-reader,ou=service-accounts,dc=example,dc=org** |

In the LdapTemplate examples below, the **Name** passed to `lookup` is normally relative to the configured **base DN**. Do not include the suffix again and accidentally append **dc=example,dc=org** twice.

The **service bind DN** is the application account used to authenticate to the directory—it is neither the base DN nor an end-user-entered username.

## 2. What is a login name?

A **login name** is the string accepted by a system to identify a person needing authentication. It is part of the **authentication policy**, not uniquely defined by the DN structure.

For example, a user enters:

~~~text
an
~~~

Depending on the design, the system may search for the entry using:

~~~ldap
(uid=an)
~~~

Another application allows entering an email:

~~~ldap
(mail=an@example.org)
~~~

An Active Directory system may use **sAMAccountName** or **userPrincipalName**; another LDAP server might use a custom attribute. A user entering **an** does not automatically produce the DN **uid=an,ou=people,dc=example,dc=org**. An application can only deduce such a DN if **the RDN convention and entry placement are guaranteed**.

### 2.1. Table comparing identifiers

| Data | Common purpose | Is it a DN? | What must not be assumed |
| --- | --- | --- | --- |
| **DN** | Locates an entry in the LDAP tree | **Yes** | Immutable after rename/move |
| **RDN** | Names an entry within one parent | **Only part of a DN** | Sufficient to locate an entry directory-wide |
| **uid** | User ID / account identifier | **No; it is an attribute** | Always in the DN, always tree-wide unique |
| **cn** | Common name / person or group label | **No; it is an attribute** | Always a login name or unique |
| **mail** | Email address | **No; it is an attribute** | Email is always a login key or permanent |
| **sAMAccountName** | Legacy-style AD logon name | **No** | Forest-wide unique or equal to the RDN |
| **userPrincipalName** | UPN-style login name in AD | **No** | Always equal to email or the DN's DNS domain |
| **entryUUID / objectGUID** | Server-managed object identifier, product-dependent | **No** | Same format, same semantics, and immutable across all migrations |
| **Login name in UI** | String accepted by the application | **Not necessarily** | Simply concatenating strings produces a DN |

**Do not use objectGUID or entryUUID as a "DN formula."** Those identifiers can be helpful as link keys more stable than DNs within the same directory/server, yet how they behave across export/import, migration, or delete-and-recreate must be verified separately.

### 2.2. An entry has multiple identifying attributes

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
givenName: An
mail: an@example.org
~~~

This entry has:

- **DN**: uid=an,ou=people,dc=example,dc=org.
- **RDN**: uid=an.
- **uid**: an.
- **cn**: An Tran.
- **mail**: an@example.org.

If the login policy uses `uid`, the login name is **an**. If the policy uses email, the login name may be **an@example.org**. **The DN does not change simply because the application changes which field it accepts as a login name**.

Conversely, a directory can contain the entry:

~~~ldif
dn: cn=An Tran,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@example.org
~~~

Here **uid** can still serve as the login name, yet **the DN starts with cn**, so looking up **uid=an,ou=people** will not find that entry.

## 3. Schema and naming structure do not define login method

**objectClass** determines the allowed/required attributes per schema; **DN** locates the entry; **username** is determined by the authentication mechanism of the application or LDAP product.

| Object class | Typical role | Attributes to note |
| --- | --- | --- |
| **domain** | Domain component branch entry | **dc** |
| **organizationalUnit** | Organizational unit entry | **ou** |
| **person** | Person entry | **cn**, **sn** required |
| **organizationalPerson** | Extends **person** | Inherits `person` requirements |
| **inetOrgPerson** | Extended user profile | Can store **uid**, **mail**; inherits **cn**, **sn** |
| **groupOfNames** | Member group | **cn**, **member** required |

For instance, two entries can both be **inetOrgPerson**, yet one uses **uid** as its RDN while the other uses **cn**. **Having the same objectClass does not guarantee the same RDN attribute**.

Furthermore, an entry with RDN **uid=...** is not guaranteed to be an account permitted to log in: it could be a service account, a reference record, or an entry whose authentication policy is disabled.

Successful login also depends on password/credential policy, account status, ACLs, and the directory's authentication mechanism. **Never infer that a user can log in merely because `(uid=an)` matched an entry**.

## 4. The DN can change while the username stays the same

For example, user An moves from active employees to an alumni branch:

~~~text
Old DN: uid=an,ou=employees,dc=example,dc=org
New DN: uid=an,ou=alumni,dc=example,dc=org
Login attribute: uid=an
~~~

In this model:

- **The DN changed**, because the entry changed parents.
- The **uid** attribute can still be **an**.
- If the application hardcodes **ou=employees**, looking up by the old DN fails.
- If the application searches a search base covering both branches and checks identity per policy, it can still locate the entry at its new DN.

In the opposite direction, an organization can rename login name **an** to **an.tran** without changing the DN, provided **uid** is not the RDN and the schema/policy allows it. If **uid is the RDN**, changing `uid` usually requires a **Modify DN/rename** operation or an RDN-sync process matching server rules, rather than just updating one Java field.

### 4.1. DNs in group references

An LDAP **groupOfNames** group typically stores **full DNs** in its **member** attribute:

~~~ldif
dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=an,ou=people,dc=example,dc=org
~~~

**member** does not store the login name **an**; it stores a **DN-syntax value**. If the user is renamed or moved, the server may support referential integrity to update references, or the application/administrator must handle it. **Do not assume every LDAP server automatically updates all reference attributes after a rename**.

In Spring LDAP, also distinguish:

~~~text
LdapTemplate target DN (relative): cn=backend,ou=groups
member attribute value (full DN):  uid=an,ou=people,dc=example,dc=org
~~~

Stripping the suffix from **member** just because LdapTemplate has a base configured would corrupt the reference value.

## 5. A login name may not be unique within your search scope

Example:

~~~text
uid=an,ou=employees,dc=example,dc=org
uid=an,ou=contractors,dc=example,dc=org
~~~

Both entries can carry **uid: an** yet have different DNs. Querying **(uid=an)** from **dc=example,dc=org** with SUBTREE scope can return **two results**.

If the application uses `uid` as username, it must define:

1. Within **which branch** is the username considered unique?
2. Can duplicates exist across tenants, domains, or OUs?
3. How is the 0-entry case handled?
4. If more than 1 entry is found, is that a configuration/policy error? **Never arbitrarily pick the first result**.
5. What mechanism enforces uniqueness when two workers create accounts concurrently (directory policy, constraint/index, username allocation workflow)?

An **equality index** on `uid` speeds up lookups, yet it **does not automatically make `uid` unique directory-wide**. Similarly, using **findByUid** in a repository does not guarantee a single entry if the directory lacks an appropriate uniqueness constraint.

### 5.1. Active Directory: distinguishing UPN, sAMAccountName, and DN

In Active Directory Domain Services, a user may have a DN like:

~~~text
CN=An Tran,OU=Employees,DC=corp,DC=example,DC=org
~~~

and login-related attributes:

~~~text
sAMAccountName: an
userPrincipalName: an@corp.example.org
distinguishedName: CN=An Tran,OU=Employees,DC=corp,DC=example,DC=org
~~~

**sAMAccountName** is typically the legacy-compatible logon name scoped to the domain. **userPrincipalName** looks like an email address yet **does not have to equal the `mail` address** and does not have to share a suffix with the domain DN. **distinguishedName** is the object's DN, not of the same kind as the two login attributes above.

Some AD authentication APIs accept UPN or **DOMAIN\\username** syntax as the logon name under certain circumstances. **Do not treat that capability as a portable rule of LDAP simple bind**: under the LDAP protocol, a standard bind name is a DN; applications must use APIs and configurations tailored to the target directory.

**objectGUID** or `objectSID` can help when synchronizing AD identities, yet provisioning, representation, and stability across migrations must be verified individually. In OpenLDAP, **entryUUID** can serve a similar role per product behavior, without matching AD's format or lifecycle.

## 6. Two different operations: DN lookup vs. username search

When you already know a **valid DN for an entry**, look it up directly:

~~~text
lookup(uid=an,ou=people) -> An's entry (if the DN is correct and exists)
~~~

When you only have a username, know **which attribute holds it** and search:

~~~text
username "an"
  -> search subtree under the designated OU with filter (uid=an)
  -> receive the matching entry and its actual DN
  -> perform business logic or policy-compliant authentication
~~~

A filter **(uid=an)** is a condition on the **uid attribute**, not a request for DNs starting with **uid=an**. Therefore, searching by `uid` still finds an entry whose DN begins with **cn=An Tran** if the entry has **uid: an** and lies within the search scope.

| Scenario | Appropriate approach |
| --- | --- |
| Verified DN already known | **ldapTemplate.lookup(Name, mapper)** |
| Username known, DN unknown | **LdapTemplate.search** or repository finder on the right login attribute |
| UID known and RDN = `uid` guaranteed under a fixed parent | Can construct DN with **LdapNameBuilder**, provided the assumption is backed by directory contract |
| Directory changes OUs by department | Search the proper subtree or use a stable ID with DN resolution |
| Need to verify password | **LDAP authentication bind** (or Spring Security LDAP), not merely finding an entry via search |
| Need to check group membership | Read **member/uniqueMember** using DN and schema, not plain username comparison |

### 6.1. Flow from login name to DN

```mermaid
flowchart TD
    A["User enters username"] --> B["Determine allowed login attribute"]
    B --> C["Safe LDAP search: base, scope, filter"]
    C --> D{"Number of entries found"}
    D -->|0| E["Not found / generic login message"]
    D -->|1| F["Entry identified with actual DN"]
    D -->|Multiple| G["Reject ambiguity; check uniqueness/policy"]
    F --> H["Read entry or perform LDAP bind authentication"]
    H --> I{"Valid credentials and policy?"}
    I -->|Yes| J["Login / data read succeeds"]
    I -->|No| K["Secure authentication failure"]
```

In public login flows, **"account not found"** and **"wrong password"** should normally return a generic message to mitigate **account enumeration**. States like locked or ineligible accounts can be classified internally without leaking details to arbitrary clients.

## 7. Preparing Spring Boot and a sample LDAP directory

Example using Java 17+, Spring Boot 3.x, or a compatible version with the chosen Spring Data LDAP:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

For applications exposing HTTP endpoints, add the Web starter and appropriate HTTP security; they do not appear automatically just by adding Spring Data LDAP.

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-reader,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

**spring.ldap.base** specifies the base DN; **spring.ldap.username/password** are credentials of the **service account** enabling the application to search entries. End users **do not log in by supplying this base DN**.

Sample data for the main exercises:

~~~ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@example.org

dn: cn=Binh Le,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: binh
cn: Binh Le
sn: Le
mail: binh@example.org
~~~

Both user entries share the **inetOrgPerson** type, yet **An has a `uid` RDN** while **Binh has a `cn` RDN**. Software can find both via **(uid=...)** as long as the base/scope are valid. For a direct lookup, you must pass the **exact relative DN matching the real entry**.

**Do not re-import the suffix or OU if the test server already has them.** Sample data is only for a test directory with matching schema and permissions; never modify a production directory.

### 7.1. Why must LDAPS be used?

LDAP simple bind with passwords must be protected by a trusted encrypted connection (LDAPS or StartTLS with CA/hostname verification). Using **ldaps://** alone guarantees nothing if the application deliberately disables certificate checks; the JVM needs proper truststore and hostname verification. Never store real passwords in source code, shell history, or logs.

The service account should have **read access limited to the needed branches and attributes**, not full directory administrator privileges. Group creation/editing and end-user authentication permissions should be designed separately.

## 8. LdapTemplate: lookup by DN, search by username

### 8.1. Lookup when the exact DN is known

When you are certain An's entry has relative DN **uid=an,ou=people**:

~~~java
package org.example.directory;

import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryLookupService {
    private final LdapTemplate ldapTemplate;

    public DirectoryLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String getCommonNameAtKnownDn(String username) {
        validateUsername(username);

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", username)
                .build();

        return ldapTemplate.lookup(
                dn,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get());
    }

    private static void validateUsername(String username) {
        if (username == null
                || !username.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException(
                    "Invalid username");
        }
    }
}
~~~

**Warning:** this method **assumes the naming convention** described earlier: user RDN is **uid** directly under **ou=people**. For Binh's entry with DN **cn=Binh Le,ou=people**, calling lookup on **uid=binh,ou=people** fails even though **uid: binh** exists.

**LdapNameBuilder** handles DN syntax and escaping. It does not prove the constructed DN is the user's real name; verifying naming conventions is a separate concern.

### 8.2. Search by attribute, retrieve the actual DN

When you cannot guess the DN from the username, use **LdapQueryBuilder** with **LdapTemplate.search**:

~~~java
package org.example.directory;

import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

record ResolvedDirectoryUser(
        Name relativeDn,
        String uid,
        String commonName) {}

@Service
public class DirectoryIdentityResolver {
    private final LdapTemplate ldapTemplate;

    public DirectoryIdentityResolver(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public ResolvedDirectoryUser resolveByUid(String uid) {
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("Invalid uid");
        }

        List<ResolvedDirectoryUser> matches =
                ldapTemplate.search(
                    query()
                        .base("ou=people")
                        .searchScope(SearchScope.SUBTREE)
                        .attributes("uid", "cn")
                        .countLimit(10)
                        .timeLimit(2000)
                        .where("objectClass").is("inetOrgPerson")
                        .and("uid").is(uid),
                    (ContextMapper<ResolvedDirectoryUser>) raw -> {
                        DirContextOperations entry =
                                (DirContextOperations) raw;
                        return new ResolvedDirectoryUser(
                                entry.getDn(),
                                entry.getStringAttribute("uid"),
                                entry.getStringAttribute("cn"));
                    });

        if (matches.isEmpty()) {
            return null;
        }
        if (matches.size() != 1) {
            // Do not pick the first result for authentication.
            throw new IllegalStateException(
                    "Username is not unique within search scope");
        }
        return matches.get(0);
    }
}
~~~

Key points:

1. **Filter (uid=...)** matches the **uid** attribute regardless of whether the RDN is **uid** or **cn**.
2. **ContextMapper** reads **getDn()**, preserving the DN returned by LDAP instead of guessing it from the username. Under this sample setup, the adapter's DN is typically **relative to the ContextSource base**; verify this before passing the DN to another API.
3. **LdapQueryBuilder** escapes filter values for the LDAP filter context; never concatenate raw input strings.
4. **SUBTREE** covers child OUs under **ou=people**, though large directories may require controlling scope, indexes, and search limits.
5. **timeLimit/countLimit** do not guarantee the server returned a complete result set. If a size/time limit or referral error occurs, never treat it as an empty list or a unique match.
6. **Duplicate usernames must be rejected** during identity resolution or disambiguated via explicit policy (matching tenant/domain/base), rather than arbitrarily picking **matches.get(0)**.

**API note:** in production services you can return **Optional<ResolvedDirectoryUser>** instead of returning `null` when not found. The example returns `null` to keep **not found** and **non-unique** distinct in the explanation.

### 8.3. Following up with the resolved DN

Once you have **relativeDn** from the search result, there is no need to rebuild **uid=...**:

~~~java
ResolvedDirectoryUser resolved = resolver.resolveByUid("binh");
if (resolved == null) {
    throw new IllegalArgumentException("User not found");
}

String displayName = ldapTemplate.lookup(
        resolved.relativeDn(),
        (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get());
~~~

This snippet illustrates logic inside a service that already holds **resolver** and **ldapTemplate**. With the sample fixture, Binh's **resolved.relativeDn()** corresponds to **cn=Binh Le,ou=people**, not **uid=binh,ou=people**.

If the object is renamed **after the search but before the lookup**, `lookup` can throw **NameNotFoundException**. Handle that race condition rather than assuming a read DN remains valid forever.

## 9. Authentication: finding an entry does not mean login succeeded

To log a user in via LDAP, an application typically performs two steps:

1. **Resolve the account** matching the login name per policy, using the proper search base and filter.
2. **Verify credentials** via a securely configured LDAP mechanism, usually binding with the discovered entry's DN or another mechanism supported by the LDAP server.

**Do not do this:**

~~~java
// WRONG for both security and correctness:
boolean authenticated = !ldapTemplate.search(
        query().base("ou=people").where("uid").is(username),
        (AttributesMapper<String>) attrs ->
                (String) attrs.get("uid").get()).isEmpty();
~~~

That code only proves **an entry with that `uid` exists**; it does not prove the user knows the password.

Nor should you read the **userPassword** attribute and compare strings against the user-entered password yourself. The directory may use hashing, another authentication mechanism, or block reading secret attributes; authentication must be performed by the server.

### 9.1. LdapTemplate.authenticate with a query

Spring LDAP provides **authenticate(LdapQuery, String)**, which uses a query to locate the entry and then authenticates via LDAP:

~~~java
package org.example.directory;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class LdapLoginService {
    private final LdapTemplate ldapTemplate;
    private final DirectoryIdentityResolver resolver;

    public LdapLoginService(
            LdapTemplate ldapTemplate,
            DirectoryIdentityResolver resolver) {
        this.ldapTemplate = ldapTemplate;
        this.resolver = resolver;
    }

    public boolean checkCredentials(
            String username, String password) {
        if (username == null
                || !username.matches("[A-Za-z0-9._-]{1,64}")) {
            return false;
        }
        // Prevent empty password from becoming an anonymous bind
        // on LDAP servers with permissive policies.
        if (password == null || password.isEmpty()) {
            return false;
        }

        // Enforce the policy that username matches only one entry.
        // Production code may add tenant/OU conditions.
        ResolvedDirectoryUser user = resolver.resolveByUid(username);
        if (user == null) {
            return false;
        }

        return ldapTemplate.authenticate(
                query()
                    .base("ou=people")
                    .where("uid").is(username),
                password);
    }
}
~~~

**Understand the scope of this example:** this demonstrates Spring LDAP's authentication API, not a complete production login system. Checking uniqueness and then running `authenticate` with a query performs **two operations**; if the directory changes in between, a race condition still exists. In real systems, use **Spring Security LDAP** with a **user search/bind** configuration that enforces uniqueness bounds, combined with disabled/locked account policies, group mapping, session/token handling, rate limiting, and auditing.

If an LDAP server supports binding with a non-DN identifier (such as some UPN forms in AD), that is a **server-specific mechanism**, not a portable LDAP rule turning usernames into DNs. Never construct a bind DN via string concatenation like **"uid=" + username + ",..."** when the naming convention is unverified.

### 9.2. Service bind and user bind are two distinct identities

| Context | Who is being authenticated? | What is it used for? | How should credential errors be interpreted? |
| --- | --- | --- | --- |
| **Service bind** | Service account from app configuration | Searching the directory, reading attributes, writing if permitted | Bad password is an **integration/config incident**, not an HTTP 401 for the caller |
| **User bind** | End user logging in | Verifying user password/credentials against the directory | Failure may be a user authentication error; do not leak sensitive details |

**LDAP result 49 (invalidCredentials)** alone does not tell you whether a service bind or user bind failed. The application must know which operation it ran to map it to the right business/HTTP outcome.

### 9.3. Do not treat search base as access control

A base DN **ou=people** scopes where users are searched, yet **it does not replace ACLs**. If the service account can see more accounts than desired, the application must still enforce HTTP authorization and restrict permitted LDAP operations.

In login flows, avoid logging raw passwords, full DNs, filters containing personal data, or server error messages that could reveal account status. Use generic client messages and correlation IDs for operations.

## 10. Spring Data LDAP repository: @Id holds the DN, not the username

When mapping an entry to a Java object, Spring Data LDAP normally uses **@Id** of type **javax.naming.Name** for the DN and **@Attribute** for the login attribute:

~~~java
package org.example.directory.entry;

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
    private String username;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUsername() { return username; }
    public void setUsername(String username) {
        this.username = username;
    }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }
    public String getSurname() { return surname; }
    public void setSurname(String surname) {
        this.surname = surname;
    }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
~~~

Repository:

~~~java
package org.example.directory.repository;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;
import org.example.directory.entry.PersonEntry;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUsername(String username);
}
~~~

**findByUsername** is a derived query on the **Java property `username`**, mapped by **@Attribute(name="uid")** to the LDAP attribute **uid**. It **does not look up a DN by `uid`-RDN**. Hence the repository can find Binh's entry whose RDN is **cn** yet carries **uid: binh**.

**@Id Name dn** represents the LDAP identity/path used to operate on the entry; it **does not automatically equal the `username` property**. Also, do not use JPA-style generics like **LdapRepository<PersonEntry, Long>**, because Spring Data LDAP's **LdapRepository<T>** already uses LDAP's DN identification.

### 10.1. Why return List instead of Optional?

If the directory has no uniqueness constraint on `uid` within the query scope, multiple entries may share a username. The signature:

~~~java
List<PersonEntry> findByUsername(String username);
~~~

lets the application detect **0, 1, or many entries**. Returning **Optional<PersonEntry>** fits when the system **guarantees** uniqueness at the directory/policy and query-scope level; never pick `Optional` just because you want to believe a login name is always unique.

### 10.2. Limitations of using DN in CRUD

Repository **findById** looks up by **DN/Name**; the **findByUsername** finder searches by **LDAP attribute**. When changing an RDN or moving an entry:

- The DN in **@Id** may need updating via an appropriate **Modify DN/rename** operation.
- You should not call **save** on an entity whose `username` field changed and expect the server to rename the entry in every case.
- If groups reference the entry by full DN, reference updates must be managed according to server capabilities.
- When syncing with a relational database, consider using a **dedicated stable ID** (with a clear policy) instead of storing the DN as an immutable key.

**Spring Data LDAP repositories do not create or define schemas**. An `inetOrgPerson` entry still requires **cn**, **sn**, and valid objectClasses; schema errors are enforced by the LDAP server even when the Java entity has complete getters and setters.

## 11. Long-term identity: DN, username, and stable ID

In systems integrating LDAP with other applications, distinguish **the LDAP access key** from **a person's business key**.

| Need | Option to consider | Risks to manage |
| --- | --- | --- |
| Look up a freshly searched entry | **Actual DN** returned by the directory | Can change after rename/move |
| Sign-in | **uid/UPN/sAMAccountName** per policy | Can collide, be renamed, be reused, or vary by scope |
| Store a link key in a DB | Immutable app ID or verified **server-managed ID** | Migration, delete/recreate, directory switch |
| Group membership | **Full DN** in **member/uniqueMember**, per schema | Member's DN can change |
| Multi-directory sync | **Directory alias + stable identity** / governed mapping | Identical DN or username across two separate servers |

### 11.1. The same DN can exist in multiple LDAP servers

Suppose two independent LDAP servers both use suffix **dc=example,dc=org** and both contain:

~~~text
uid=an,ou=people,dc=example,dc=org
~~~

These two entries are **not implicitly the same person**, because they belong to two independent directories. A synchronization key should include the **directory identity/tenant** alongside a policy-compliant entry ID, rather than assuming the DN string alone is unique across all systems.

### 11.2. Do not treat email as an immutable key

The **mail** address can change when an employee changes names, domains, or companies. Some organizations also allow multiple addresses/aliases for one user. If an application uses email as login, it needs a uniqueness policy, ownership verification, and a safe email-change flow.

Do not assume **UPN == mail** in Active Directory. A UPN can look like an email yet serves authentication with its own suffix and policy. Nor should you assume **uid** or **sAMAccountName** is protected against reuse after an old account is deleted.

### 11.3. Rename/move affects caches and foreign keys

If you store a **DN** in a database, URL, or cache:

~~~text
app_user.ldap_dn = uid=an,ou=people,dc=example,dc=org
~~~

then after the directory moves the entry to **ou=alumni**, the stored value becomes **stale**. Remediation options:

- Store an **opaque application user ID** and map it to directory identity via a versioned sync process.
- If the directory provides a server-managed ID with suitable stability guarantees, store that ID together with a **directory alias**, and resolve the current DN when an LDAP operation is needed.
- Update or invalidate DN caches when handling rename/move events.
- Re-read state when **NameNotFoundException** occurs instead of assuming the user was deleted just because the old DN failed.
- Handle membership/DN references according to directory capabilities or synchronization logic.

No single option completely eliminates race conditions when an LDAP entry can be renamed concurrently. Design with snapshots, retries, and idempotency within business boundaries.

## 12. DN escaping differs from LDAP filter escaping

A DN is a **hierarchical name** under RFC 4514; a filter is a **search expression** under RFC 4515. They use different escaping rules.

### 12.1. Commas in RDNs

If a display name contains a comma:

~~~text
cn=Tran\, An,ou=people,dc=example,dc=org
~~~

the escaped comma belongs to the **cn value**, while remaining commas separate RDNs. Never build a DN with string concatenation:

~~~java
// Unsafe: input can break DN structure.
String unsafeDn =
        "cn=" + userInput + ",ou=people,dc=example,dc=org";
~~~

Use the API instead:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String displayName = "Tran, An";

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("cn", displayName)
        .build();
// Relative DN properly escaped according to DN syntax.
~~~

**LdapNameBuilder** only handles **how the DN is written**; it does not prove an entry with that DN exists or that the user is allowed under that parent. Never accept an arbitrary parent DN from a request to operate outside authorized subtrees.

### 12.2. Asterisks in LDAP filters

~~~ldap
(uid=an)        # uid matches an
(uid=an*)       # uid with prefix an
(uid=an\2a)     # uid ending with literal * character
~~~

An unescaped asterisk acts as a wildcard in filters. If a user submits **an*** and the application wants an exact login-name match, never use string concatenation:

~~~java
// WRONG: user-supplied characters can alter filter semantics.
String unsafeFilter = "(uid=" + userInput + ")";
~~~

Use this instead:

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

ldapTemplate.search(
        query().base("ou=people")
               .where("uid").is(userInput),
        (org.springframework.ldap.core.AttributesMapper<String>)
                attrs -> (String) attrs.get("cn").get());
~~~

**LdapQueryBuilder** escapes filter values; **attribute names**, however, must be hardcoded by the application or drawn from a trusted allowlist. Never let clients supply arbitrary attribute names, filter operators, search bases, or raw LDAP filters unchecked.

### 12.3. Normalization does not replace uniqueness checks

DNs and attributes follow matching rules governed by the LDAP schema/server, including case folding, whitespace handling, and string matching rules. **Never use Java's `String.equals` to judge whether two DNs represent the same entry**.

When manipulating DNs in Java code, use **javax.naming.ldap.LdapName**, **Rdn**, or **LdapNameBuilder** instead of splitting on commas:

~~~java
import javax.naming.ldap.LdapName;

LdapName dn = new LdapName(
        "cn=Tran\\, An,ou=people,dc=example,dc=org");

System.out.println(dn.size()); // Number of RDNs, not raw comma count.
~~~

However, **LdapName.equals** in Java does not fully replace server matching rules or internal directory identifiers either. When business logic needs to track the same object across renames or migrations, rely on appropriate IDs/server metadata.

## 13. Search scope affects username results

A directory may organize user profiles across multiple OUs:

~~~text
dc=example,dc=org
└── ou=people
    ├── uid=an
    ├── cn=Binh Le
    └── ou=contractors
        └── uid=chi
~~~

| Search base DN | Scope | User entries findable |
| --- | --- | --- |
| **ou=people** | **OBJECT** | Only the OU entry itself, not child users |
| **ou=people** | **ONELEVEL** | An and Binh; not Chi in the nested OU |
| **ou=people** | **SUBTREE** | An, Binh, and Chi if the filter matches |
| **dc=example,dc=org** | **SUBTREE** | Can include users, groups, service accounts, and other branches |

The **search base** in **LdapQueryBuilder** can be a DN relative to the ContextSource base. With **base=dc=example,dc=org** configured, **query().base("ou=people")** searches under the `people` branch of that naming context.

**Optimizing with ONELEVEL can produce wrong results** when users are organized across nested OUs. Conversely, running SUBTREE from too broad a suffix can incur high cost, return unrelated accounts, or encounter duplicate usernames. Choose base/scope according to the **identity contract** and test with multi-branch data.

Searching an AD forest or Global Catalog follows its own rules for domain naming contexts and replicated attributes. Do not assume a SUBTREE query on one domain base automatically finds every account across the forest.

## 14. Common errors and troubleshooting table

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Lookup **uid=binh,ou=people** returns **noSuchObject (32)** | Binh actually has RDN **cn=Binh Le** | Search by **(uid=binh)** to obtain the right DN |
| Search by `uid` returns **0** | Wrong search base/scope, missing attribute, ACLs, or `uid` does not exist | Check directory tree, filter, `objectClass`, account permissions |
| Search by `uid` returns **multiple** | `uid` is not unique in scope; multi-OU/multi-tenant data | Reject ambiguity or narrow scope per policy |
| **NameNotFoundException** after rename | Cache holds stale DN | Re-resolve via appropriate ID/attribute, inspect actual state |
| **InvalidNameException / invalidDNSyntax (34)** | DN concatenated with improper escaping | Use `LdapNameBuilder`/`Rdn`, never raw strings |
| Filter matches too many users | Wildcard or LDAP injection | Use query builder, allowlists, result limits |
| User found yet login still fails | Wrong credentials, account policy, invalid bind DN | Separate identity lookup from authentication |
| **invalidCredentials (49)** for service account | Wrong service bind secret or restricted account | Fix configuration/secret; do not ask HTTP caller to log in again |
| **insufficientAccessRights (50)** | Service/user bind lacks entry/attribute permission | Check read and write ACLs separately |
| **objectClassViolation (65)** when creating entry | Missing **cn/sn** or schema-invalid objectClass | Verify MUST/MAY attributes and mapping |
| Username is an email yet search checks **uid** | Application chose the wrong login attribute | Explicitly configure login field and verify uniqueness |
| Using UPN on OpenLDAP fails | Assumed AD-specific bind behavior | Use real DN and target protocol/server auth |
| Multiple LDAP servers share the same DN | Conflated two directories | Include directory alias/tenant and server-managed ID if appropriate |

### 14.1. Three questions when login fails

1. **Which attribute does the login name map to?** `uid`, `mail`, `UPN`, `sAMAccountName`, or a custom field?
2. **Which entry matched, was there exactly one, and what is its actual DN?** Check search base, scope, `objectClass`, and ACLs.
3. **Did failure occur during user lookup or credential verification?** Distinguish no match, account ambiguity, failed bind, TLS error, and LDAP unavailability.

Never randomly tweak the base DN or disable TLS validation just to make login work. Configuration changes must follow the directory tree and server authentication policy.

## 15. Practice testing with an LDAP directory

### 15.1. Observing DN and uid with ldapsearch

Against a test LDAP server supporting LDAPS, use a service account with read permission and enter the password interactively:

~~~bash
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=binh))" dn uid cn sn mail
~~~

Here:

- **-b** selects the **search base DN**, not the login name.
- **-s sub** selects subtree, including child OUs.
- **(uid=binh)** is an attribute condition; it does not require the RDN to be `uid`.
- **dn** in the output is the real name of the returned entry, which may start with **cn**.
- **-W** prompts interactively for the password; never put real passwords in shell commands or Markdown files.

With the data from section 7, the expected output includes Binh's entry with DN **cn=Binh Le,ou=people,dc=example,dc=org**.

### 15.2. Integration test with Spring Boot

Once the fixture is seeded and `ContextSource` points to the test LDAP server:

~~~java
package org.example.directory;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class DirectoryIdentityIntegrationTest {
    @Autowired DirectoryIdentityResolver resolver;

    @Test
    void uidSearchFindsEntryWhoseRdnIsCn() {
        ResolvedDirectoryUser user =
                resolver.resolveByUid("binh");

        assertNotNull(user);
        assertEquals("binh", user.uid());
        assertEquals("Binh Le", user.commonName());
        assertTrue(
                user.relativeDn().toString().toLowerCase(
                    java.util.Locale.ROOT).startsWith("cn="));
    }
}
~~~

This test verifies **searching by the `uid` attribute when the actual DN starts with `cn`**. It requires Binh's entry from the fixture, a readable account, and a suitable directory; never rely solely on mocks to claim the LDAP server enforces your schema or ACLs.

Another integration test should prepare **two entries with the same `uid`** in two OUs under **ou=people**, and verify that the resolver **does not pick the first element**. Use an isolated fixture so you do not break happy-path authentication tests.

### 15.3. Test matrix

| Case | Setup | What to prove |
| --- | --- | --- |
| **Lookup by DN** | Entry with `uid` RDN under a known OU | Retrieves the right entry when the exact DN matches |
| **Login differs from RDN** | Entry with `cn` RDN yet `uid: binh` | `uid` search finds the `cn` DN |
| **Duplicate `uid` across OUs** | Two `uid: an` entries under different parents | Resolver reports ambiguity |
| **Move OU** | Rename/move `uid=an` from `people` to `alumni` | Old DN stops resolving; login attribute may remain |
| **Change username** | Modify login attribute per naming policy | Login can change without changing DN if RDN differs |
| **DN with comma** | `cn=Tran, An` | Builder escapes properly without splitting RDNs |
| **Filter with literal asterisk** | Username containing **\*** under test policy | Builder does not turn it into a wildcard |
| **Wrong search base** | Entry sits outside base | Search finds nothing even though entry exists |
| **ONELEVEL/SUBTREE** | User in nested OU | Scope accurately controls results |
| **Wrong bind password** | Test account and wrong password | Login fails; response does not reveal account existence |
| **Wrong service bind** | Wrong technical secret | Reports dependency/config error, not caller fault |
| **Invalid TLS CA/hostname** | Invalid test certificate | Client rejects connection |
| **Account lacks permission** | Service account cannot read OU | Does not leak data outside ACLs |
| **Group membership** | Group has `member` holding full DNs | Reference DN valid before/after rename |
| **Schema missing `sn`** | Create `inetOrgPerson` without `sn` | Server rejects per schema |
| **Two directories sharing DN** | Test LDAP A/B with identical DN | Never conflate into one identity by DN string alone |

Create, move, rename, delete, and TLS/ACL fault tests must run only against an **isolated test directory**, never against production accounts and groups.

## 16. LDAP identity design checklist

1. **Tree structure:** know the suffix, naming context, base DN, and OUs that can hold accounts.
2. **Login policy:** define the exact login attribute (**uid**, **UPN**, or other) and uniqueness scope.
3. **DN policy:** define typical RDNs and rename/move handling; never treat username as DN without verifying conventions.
4. **Java mapping:** `@Id` **Name** holds the DN; `@Attribute` maps the login attribute; do not mix in JPA ID types.
5. **Search:** use filter builders, constrain base/scope, and handle 0/1/many results explicitly.
6. **Authentication:** never treat "search found" as authenticated; use LDAP bind / Spring Security LDAP with TLS and account policies.
7. **Stable identity:** for long-term external sync, evaluate server-managed/app IDs, directory aliases, and migration plans.
8. **Groups:** `member`/`uniqueMember` are reference DNs requiring care when DNs change.
9. **Security:** service bind holds minimal permissions; never log raw credentials or sensitive DNs, and prevent account enumeration.
10. **Testing:** verify multiple RDN styles, nested OUs, duplicate usernames, filter escaping, binds, ACLs, schemas, and TLS against a target-equivalent directory.

## 17. Summary and practice exercises

**A DN identifies an LDAP entry's position in the tree**. It is built from RDNs and can change when the entry is renamed or moved. **A login name is authentication data/method defined by the application and LDAP server**, stored in **uid**, **sAMAccountName**, **userPrincipalName**, **mail**, or another attribute. A login name does not have to appear in the DN and is not automatically unique directory-wide.

In **SPRING_DATA_LDAP**, when the actual DN is known, use **LdapTemplate.lookup** or repository **findById(Name)**. When only the login name is known, **search by the designated attribute** to resolve the right entry/DN, verify uniqueness, and only then perform secure LDAP authentication. **@Id** holds the DN in ODM, while **@Attribute** holds business attributes. Finding an entry never proves a user is authenticated.

**Exercises:**

1. For the DN **uid=an,ou=people,dc=example,dc=org**, identify the RDN, parent DN, full DN, ContextSource base, and relative DN when the base is **dc=example,dc=org**.
2. An entry has DN **cn=Binh Le,ou=people,dc=example,dc=org** and **uid: binh**. Why can **findByUsername("binh")** succeed while looking up **uid=binh,ou=people** fails?
3. Compare **uid**, **mail**, **sAMAccountName**, **UPN**, **DN**, and **entryUUID/objectGUID** in terms of identity role, uniqueness, and mutability over time.
4. Design a lookup policy for username **an** across two OUs, **employees** and **contractors**. When both entries match, how should the application avoid signing in the wrong person?
5. When a user moves from **ou=people** to **ou=alumni**, which data must be updated or verified in caches, databases, and **groupOfNames.member**?
6. Write an **LdapTemplate.search** example filtering by `uid` and returning the actual DN. Why should you not construct the DN from the username yourself?
7. An API treats **search returning one entry** as a successful login. Explain the security vulnerability and how to fix it using LDAP bind / Spring Security LDAP.
8. Two different directories share the exact same DN string. Why must a synchronization application not treat them as the same user?
9. Given input containing a comma and an asterisk, explain how **DN escaping** differs from **filter escaping**. Which builder API should be used for each?
10. Write an integration test matrix covering users with **cn** RDNs, users with **uid** RDNs, duplicate usernames, nested-OU search scopes, and user binds over LDAPS.

### References

- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512) — entries, DNs, RDNs, attribute types, objectClasses, and naming contexts.
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514) — DN syntax and escaping.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515) — equality, substring, and escaping in filters.
- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519) — `uid`/`cn` attributes and `person`/`inetOrgPerson` classes.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513) — LDAP authentication and connection-protection requirements.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — `LdapTemplate`, `ContextMapper`, `LdapNameBuilder`, authentication, and query builders.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — ODM, `@Entry`, `@Id Name`, and repository finders.
- [Spring Security LDAP Reference](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html) — LDAP authentication with Spring Security.
- [Microsoft Learn — Active Directory Domain Services](https://learn.microsoft.com/en-us/windows/win32/ad/active-directory-domain-services) — AD DS identity data and AD-specific login attributes.
