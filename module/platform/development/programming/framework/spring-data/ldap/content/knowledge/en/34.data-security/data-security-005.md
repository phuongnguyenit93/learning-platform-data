# Separating Directory Read Permissions from Account Administration Permissions

A Spring Data LDAP application often needs to **look up directory information** for many users, while only a small group is allowed to **create accounts, modify administrative attributes, reset passwords, lock accounts, or change permission groups**. If every feature uses the same LDAP account with administrative privileges, a bug in a directory-reading API can turn into a bug capable of modifying or deleting data.

The solution is **separating permissions by function and by defense layer**: the directory-reading service account can view only necessary attributes; the administrative service account is granted write permissions strictly within its business scope; HTTP callers must still pass authentication and authorization; and directory ACLs must serve as a backstop independent of Java code.

This lesson belongs to the **Data Security** chapter of the `SPRING_DATA_LDAP` module. We will design two read/write flows using `LdapTemplate` and Spring Data LDAP, analyze OpenLDAP ACLs, DNs, `objectClass`, schemas, safe filters, CRUD, and test directly against an LDAP server.

> **Guiding principle:** `@PreAuthorize` controls **who can invoke a Java method**; `ContextSource` determines **which LDAP Bind DN executes the call against the directory**; LDAP ACLs determine **what that Bind DN may do to which entries/attributes**. These three layers complement one another and never replace one another.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **directory viewing** permissions from **account lifecycle administration**, profile editing, and group management permissions.
2. Explain the difference between **HTTP identity**, **service Bind DN**, and **LDAP ACL** permissions.
3. Design a permission matrix following *least privilege* and *deny by default*.
4. Apply ACLs by **subtree**, **entry**, **children**, **attributes**, and **Bind identity** in OpenLDAP.
5. Declare two `LdapContextSource` and two `LdapTemplate` beans using **separate credentials**, avoiding admin accounts for routine searches.
6. Configure Spring Security `@EnableMethodSecurity`/`@PreAuthorize` at the service layer rather than relying solely on URLs.
7. Build separate directory-read DTOs and admin services, using `LdapNameBuilder`/`LdapQueryBuilder` instead of concatenating DNs/filters.
8. Test both **allowed** and **denied** cases, specifically rejecting Modify/Add/Delete when bound with a reader account.
9. Recognize cases where ACLs hide attributes, making Search/Lookup appear to have "no data."
10. Plan TLS, secret rotation, auditing, error handling, and permission controls in deployment environments.

## 2. Context and Threat Model

Suppose the directory has this tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=groups
│   └── cn=engineering
└── ou=service
    ├── cn=svc-directory-reader
    └── cn=svc-account-admin
~~~

Example entry `uid=lan`:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
title: Backend Developer
~~~

A lookup API needs to return `uid`, `cn`, `sn`, `mail`, and `title`. Yet LDAP accounts may also store other attributes such as:

- `userPassword` or authentication attributes.
- Employee IDs, personal data, private phone numbers, organization codes.
- Vendor-specific account status/lock data.
- Group membership references `member` in `groupOfNames` entries.
- Operational attributes (`entryUUID`, modification timestamps) and audit metadata.

Not all of those attributes are meant to be viewed via a directory API. In particular, **a schema allowing an attribute to exist does not mean everyone may read or write that attribute**.

### Scenarios to Prevent

| Scenario | With a single full-privilege Bind account | With separated permissions |
| --- | --- | --- |
| Search API has a bug and accidentally runs Modify | Can alter real entries. | Reader bind account is denied writes by ACLs. |
| Client sends `userPassword` in JSON | Overly broad entity binding may touch sensitive attributes. | DTO rejects/ignores field; reader lacks write permission; admin service enforces use case. |
| Lookup service password leaks | Attacker can administer the whole directory if using an admin account. | Damage is bounded to data the reader ACL permits reading; still an incident to handle. |
| Employee with read permission calls admin endpoint | May succeed if authorization only checks login. | Spring Security rejects at controller/service. |
| Filter bug or DN manipulation hits a sensitive branch | Full-privilege account can read/modify out of scope. | Fixed base, escaping, and LDAP ACLs contain impact. |
| A service requests extra permissions "just to make it work" | Prone to granting `rootdn`. | Scope permission requests by operation/attribute with negative tests. |

**Never use OpenLDAP `rootdn` as the application runtime account.** In OpenLDAP, the database `rootdn` is specially privileged and can bypass normal ACLs. If the application binds as `rootdn`, permission-separation tests will give misleading results compared to intended policy.

## 3. Three Identity Layers and Trust Boundaries

~~~mermaid
flowchart TD
    U["HTTP User<br/>JWT/session/API identity"] --> H["Spring Security<br/>DIRECTORY_READ / ACCOUNT_ADMIN"]
    H --> S["Application services<br/>DTO + business checks"]
    S --> R["DirectoryReaderService<br/>Read LdapTemplate"]
    S --> A["AccountAdminService<br/>Write LdapTemplate"]
    R --> RC["Bind: svc-directory-reader<br/>Read-only secret"]
    A --> AC["Bind: svc-account-admin<br/>Scoped admin secret"]
    RC --> L["LDAP Server: schema + ACL"]
    AC --> L
    L --> P["ou=people<br/>independently controlled entries/attributes"]
~~~

There are **three layers of permissions**:

| Layer | Identity | Decision |
| --- | --- | --- |
| HTTP/API | Authenticated application user | Is this person allowed to view the directory or create/edit an account? |
| LDAP client | `cn=svc-directory-reader,...` or `cn=svc-account-admin,...` | Which credential does the application use to bind to the directory? |
| LDAP server | Bind DN and ACLs | Does that credential have Search/Read/Add/Modify/Delete/Rename rights on the target entry/attribute? |

An API caller holding `ACCOUNT_ADMIN` **does not** need to know the LDAP admin password. The application keeps service credentials server-side. Conversely, a successful bind by the admin service account **does not prove the HTTP caller is authorized to administer accounts**.

### Read and Write Flows

~~~mermaid
sequenceDiagram
    autonumber
    actor Client as HTTP Caller
    participant Sec as Spring Security
    participant Read as ReaderService
    participant Admin as AccountAdminService
    participant LDAP as LDAP Server
    Client->>Sec: GET /api/v1/people/lan
    Sec->>Read: Allowed when holding DIRECTORY_READ
    Read->>LDAP: Bind/Search as svc-directory-reader
    LDAP-->>Read: uid,cn,sn,mail,title per ACL
    Read-->>Client: PersonResponse (allowlist)
    Client->>Sec: POST /api/v1/people
    alt Missing ACCOUNT_ADMIN
        Sec-->>Client: 403 Forbidden
    else Has ACCOUNT_ADMIN
        Sec->>Admin: CreatePersonRequest
        Admin->>LDAP: Bind/Add as svc-account-admin
        LDAP-->>Admin: Success or schema/ACL error
        Admin-->>Client: Filtered result
    end
~~~

For requests that can modify accounts, **verify API permissions before sending LDAP Modify/Add/Delete**. ACLs still deny the operation if Java code has a bug or a request enters through an unprotected path.

## 4. Designing a Least-Privilege Matrix

Example splitting three operational roles:

| Operation / data | Reader account | Profile editor (if any) | Account admin |
| --- | :---: | :---: | :---: |
| Bind to LDAP with own secret | Yes | Yes | Yes |
| Search `ou=people` by `uid`/`cn` | Yes | Possible | Yes |
| Read `uid,cn,sn,mail,title` | Yes | Possible | Yes |
| Read `userPassword` | **No** | **No** | **Usually unnecessary as well** |
| Edit `title`/`mail` | No | Only if granted | Per approved use case |
| Add `inetOrgPerson` entry | No | No | Yes, in permitted OU |
| Delete/rename RDN/move entry | No | No | Via dedicated privileged flow |
| Manage group `member` | No | No | Only if that role actually manages groups |
| Reset authentication credentials | No | No | Via separate controlled workflow |
| Change ACLs, schema, directory config | No | No | **No** for app account admin; reserved for directory operator |

This is a sample model; organizations may further separate **profile editor**, **provisioner**, **group manager**, and **password reset operator**. The "account admin" account in this example **should not by default hold administrative rights over the entire LDAP server**.

**Important:** permission to view the directory is not permission to view *every attribute*. Reading work `mail` may be allowed while `homePhone` or confidential attributes should not be in the same allowlist.

## 5. Understanding OpenLDAP ACLs: Beyond Just Read/Write

OpenLDAP supports controls by **entry, attribute, DN scope, and requesting identity**. Common access levels:

| ACL level | General meaning |
| --- | --- |
| `none` | No access. |
| `disclose` | Can disclose error info indicating an object exists; does not allow reading content. |
| `auth` | Sufficient to use the attribute for authentication; not permission to read the password value. |
| `compare` | Compare values per server policy. |
| `search` | Use the attribute in search filters. |
| `read` | Read permitted attribute values, including lower privileges per OpenLDAP's model. |
| `write` | Modify attributes/entries when schema and other ACL conditions also permit. |
| `manage` | Higher administrative privilege; avoid granting to applications unless needed. |

### 5.1. Search Is Not Equivalent to Read

An account may be allowed to use `uid` in a filter yet forbidden from reading another attribute. When the application sends:

~~~text
(&(objectClass=inetOrgPerson)(uid=lan))
~~~

ACLs must grant the appropriate level to **Search** on `objectClass`/`uid`, and **Read** the fields to be returned (`cn`, `sn`, `mail`, `title`).

If `mail` is absent from the response, it is not guaranteed the entry lacks `mail`: the attribute could be hidden by ACLs, omitted by request projection, or genuinely absent.

### 5.2. `entry` and `children` Are Special ACL Targets

OpenLDAP uses `entry` and `children` targets to govern object access and operations on child lists. Typically:

- Reading an entry requires appropriate access on `entry` and the attributes to be read.
- **Add/Delete** of an entry evaluates access on the entry and **`children` of the parent** per server rules.
- Rename/Move may require permissions on the source name and source/target parents.

Therefore, granting only `write` on `cn`/`mail` **is not enough to allow creating new accounts**. Create/delete and lifecycle management rights must be designed separately.

### 5.3. ACL Ordering Directly Affects Outcomes

OpenLDAP evaluates ACLs in order and usually stops at the first matching rule. Placing a broad rule like `access to * by * read` before restrictive rules can accidentally expose data meant to remain private.

A complete ACL configuration must be tested against the **specific directory version and backend**; you cannot deduce it is safe merely by glancing at a snippet.

## 6. Example Directory ACL Policy

This is a **policy illustration snippet** for a database holding `dc=example,dc=org` in OpenLDAP. It can be expressed in `slapd.conf` or translated into ordered `olcAccess` values under `cn=config`. Syntax and loading depend on how the server is deployed.

> **Do not paste this verbatim into production.** It illustrates reader/admin permissions on `ou=people` and does **not** yet include full Bind rules for service accounts under `ou=service`, other branches, user self-password-change policies, replication, or system administrative ACLs. Review all existing ACLs and test thoroughly before applying.

~~~text
# 1. Prevent reader from seeing or modifying user passwords.
#    Anonymous auth supports authentication when policy requires it.
access to dn.subtree="ou=people,dc=example,dc=org" attrs=userPassword
    by dn.exact="cn=svc-account-admin,ou=service,dc=example,dc=org" write
    by anonymous auth
    by * none

# 2. Creating/deleting direct child entries under ou=people is only for provisioner.
access to dn.base="ou=people,dc=example,dc=org" attrs=children
    by dn.exact="cn=svc-account-admin,ou=service,dc=example,dc=org" write
    by * none

# 3. Reader may only read approved directory attributes.
#    Admin may write this attribute set per admin workflow.
access to dn.subtree="ou=people,dc=example,dc=org" attrs=entry,objectClass,ou,uid,cn,sn,mail,title
    by dn.exact="cn=svc-account-admin,ou=service,dc=example,dc=org" write
    by dn.exact="cn=svc-directory-reader,ou=service,dc=example,dc=org" read
    by * none

# 4. Other attributes in ou=people are not accessible to reader.
#    Further constrain admin permissions in app/granular ACLs if needed.
access to dn.subtree="ou=people,dc=example,dc=org"
    by dn.exact="cn=svc-account-admin,ou=service,dc=example,dc=org" write
    by * none
~~~

### Analyzing the ACL Snippet

- **Reader** has read access to the allowlisted directory attributes under `ou=people`. It cannot write `title`, `mail`, or add/delete entries.
- **Account admin** has write access in the sample subtree, yet **does not have full directory admin rights**. In real deployments, narrow further by operation, attribute, and subtree; never use this role for read-only features.
- `userPassword` has its own rule placed **before** public-attribute rules. `anonymous auth` grants only what is needed for LDAP authentication per policy, **not permission to read passwords**.
- The parent `children` rule illustrates part of direct creation/deletion rights. If creating entries in sub-OUs or Moving entries, check the target parent and other `entry/children` targets.
- The `svc-directory-reader` and `svc-account-admin` entries under `ou=service` **also need their own ACLs permitting Bind under the chosen method**, if authenticating with directory-stored passwords. Do not let a rule hiding `userPassword` break service account binds themselves.
- An entry may involve multiple permission conditions; the snippet does not replace concrete verification with `ldapsearch`, `ldapadd`, `ldapmodify`, and `ldapdelete` on a test directory.

### Do Not Use `rootdn` to Test ACLs

If `cn=admin,dc=example,dc=org` is configured as the OpenLDAP database `rootdn`, LDAP commands can **bypass ACLs enforced for regular users**. Therefore, tests must bind using **the two non-rootdn accounts themselves**; a successful bind as `rootdn` does not prove reader/admin rules are correct.

### Separating Group Permissions

`groupOfNames` entries live under `ou=groups`. If the account admin app also edits groups, configure separate ACLs for `member` in the groups subtree and a `svc-group-manager` account (if applicable). Do not grant write access on `ou=groups` to readers or to every admin when account managers do not need it.

## 7. Two Independent `ContextSource` and `LdapTemplate` Beans

At the Spring layer, use two sets of credentials even when both accounts connect to the same LDAP server. Never "elevate" privileges by mutating the username/password of a singleton `ContextSource` before calling a method: concurrent requests can mix identities and cause a reader to use admin credentials.

`application.yml` (application-defined configuration namespace):

~~~yaml
directory:
  url: ldaps://ldap.example.org:636
  base: dc=example,dc=org
  reader:
    bind-dn: cn=svc-directory-reader,ou=service,dc=example,dc=org
    password: "${LDAP_READER_PASSWORD}"
  account-admin:
    bind-dn: cn=svc-account-admin,ou=service,dc=example,dc=org
    password: "${LDAP_ACCOUNT_ADMIN_PASSWORD}"
~~~

The configuration above is **not** Spring Boot's default `spring.ldap.*` properties. We will build two beans from `directory.*`. Secrets come from environment variables of the running process or a secret manager; never place real values in YAML files, Docker images, or source control.

### JavaConfig: Explicit Wiring

`config/DirectoryContextsConfig.java`:

~~~java
package com.example.directory.config;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryContextsConfig {

    @Bean("directoryReaderContextSource")
    public LdapContextSource directoryReaderContextSource(
            @Value("${directory.url}") String url,
            @Value("${directory.base}") String base,
            @Value("${directory.reader.bind-dn}") String bindDn,
            @Value("${directory.reader.password}") String secret) {
        return createSource(url, base, bindDn, secret);
    }

    @Bean("accountAdminContextSource")
    public LdapContextSource accountAdminContextSource(
            @Value("${directory.url}") String url,
            @Value("${directory.base}") String base,
            @Value("${directory.account-admin.bind-dn}") String bindDn,
            @Value("${directory.account-admin.password}") String secret) {
        return createSource(url, base, bindDn, secret);
    }

    @Bean("directoryReaderTemplate")
    public LdapTemplate directoryReaderTemplate(
            @Qualifier("directoryReaderContextSource")
            LdapContextSource source) {
        return new LdapTemplate(source);
    }

    @Bean("accountAdminTemplate")
    public LdapTemplate accountAdminTemplate(
            @Qualifier("accountAdminContextSource")
            LdapContextSource source) {
        return new LdapTemplate(source);
    }

    private static LdapContextSource createSource(
            String url, String base, String bindDn, String secret) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(secret);
        source.setReferral("throw"); // Do not automatically forward credentials to unknown targets.
        return source;
    }
}
~~~

**Explanation:**

| Bean | Bind DN | Purpose |
| --- | --- | --- |
| `directoryReaderContextSource` | `svc-directory-reader` | Connection identity for Search/Lookup operations. |
| `directoryReaderTemplate` | Reader context | Used only in `DirectoryReaderService`. |
| `accountAdminContextSource` | `svc-account-admin` | Connection identity for authorized Create/Modify/Remove. |
| `accountAdminTemplate` | Admin context | Injected only in `AccountAdminService`. |

`LdapContextSource` is a Spring-managed bean, so its lifecycle calls the proper context initialization. The example uses an LDAPS connection; production environments must also configure truststores, timeouts, search limits, and appropriate network/connection pooling policies.

**Do not mark the admin template as `@Primary`**, which could cause services to accidentally inject admin. On every constructor, specify the `@Qualifier` for the intended account. If Spring Data LDAP auto-generated repositories are present, verify which `LdapTemplate` they use; by default `@EnableLdapRepositories` may look for a bean named `ldapTemplate`.

## 8. Repositories: Avoiding Accidental Use of an Admin Template

An ODM entity can look like:

~~~java
package com.example.directory.model;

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
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    // Constructors/getters/setters in a real project.
}
~~~

If a repository should serve **only lookups**, place the interface in a dedicated reader package:

~~~java
package com.example.directory.reader.repo;

import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;
import com.example.directory.model.DirectoryPerson;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
    Optional<DirectoryPerson> findByUid(String uid);
}
~~~

Configure the repository explicitly:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(
    basePackages = "com.example.directory.reader.repo",
    ldapTemplateRef = "directoryReaderTemplate"
)
public class ReaderRepositoryConfig {
}
~~~

`ldapTemplateRef` is the `@EnableLdapRepositories` attribute used when multiple `LdapTemplate` beans exist. This binds repositories in the reader package to **use reader credentials**. However, `LdapRepository` inherently includes CRUD methods; **binding it to the reader template does not remove `save/delete` methods** from the interface. LDAP ACLs serve as the backstop; at the API layer, expose only the needed lookup services/methods and never inject the reader repository into a write workflow.

For risky administrative operations, using `accountAdminTemplate` directly inside a small, well-reviewed service is often easier to govern than giving the whole application a writable repository. If you want a separate admin repository, isolate its package, `ldapTemplateRef`, and test bean wiring.

## 9. Separating Directory-Read APIs from Admin APIs

An API should have distinct **data contracts** and **permissions** per use case.

| API | Caller authority | LDAP Bind | Purpose |
| --- | --- | --- | --- |
| `GET /api/v1/people/{uid}` | `DIRECTORY_READ` | Reader | Look up approved public information. |
| `POST /api/v1/people` | `ACCOUNT_ADMIN` | Account admin | Create an LDAP profile entry. |
| `PATCH /api/v1/people/{uid}/title` | `ACCOUNT_ADMIN` | Account admin | Update a designated business attribute. |
| Password change / account lock | Higher privilege, per policy | Dedicated workflow/credential if needed | Do not bundle into profile-editing endpoints. |
| Group management | `GROUP_ADMIN` or equivalent policy | Group manager, if separated | Edit only `member` on authorized groups. |

Never return `DirectoryPerson` directly as JSON: entities can grow to hold DNs, internal attributes, and undisclosed information.

### Separate Read and Create DTOs

`api/PersonResponse.java`:

~~~java
package com.example.directory.api;

public record PersonResponse(
        String uid,
        String fullName,
        String surname,
        String email,
        String jobTitle
) {}
~~~

`api/CreatePersonRequest.java`:

~~~java
package com.example.directory.api;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

public record CreatePersonRequest(
        @NotBlank
        @Pattern(regexp = "[a-z][a-z0-9._-]{2,31}")
        String uid,

        @NotBlank @Size(max = 120)
        String fullName,

        @NotBlank @Size(max = 80)
        String surname,

        @NotBlank @Email @Size(max = 254)
        String email
) {}
~~~

The request contains only the necessary fields. Do not accept `dn`, `objectClass`, `userPassword`, `memberOf`, `employeeNumber`, or arbitrary attributes from the client.

**A "create profile" contract does not mean "grant login access."** An `inetOrgPerson` entry can be created without `userPassword`; login accounts, passwords, MFA, and enable/disable controls must belong to a separate process conforming to directory policy.

## 10. `DirectoryReaderService` Uses Only Read Privileges

The reader service takes only the reader template, with no reference to the admin template:

`service/DirectoryReaderService.java`:

~~~java
package com.example.directory.service;

import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

import com.example.directory.api.PersonResponse;

@Service
public class DirectoryReaderService {

    private final LdapTemplate reader;

    public DirectoryReaderService(
            @Qualifier("directoryReaderTemplate") LdapTemplate reader) {
        this.reader = reader;
    }

    @PreAuthorize("hasAuthority('DIRECTORY_READ')")
    public PersonResponse findByUid(String uid) {
        validateUid(uid);
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        return reader.lookup(
                dn,
                new String[] { "uid", "cn", "sn", "mail", "title" },
                (AttributesMapper<PersonResponse>) attrs ->
                    new PersonResponse(
                        value(attrs, "uid"),
                        value(attrs, "cn"),
                        value(attrs, "sn"),
                        value(attrs, "mail"),
                        value(attrs, "title"))
        );
    }

    private static String value(Attributes attrs, String name)
            throws javax.naming.NamingException {
        Attribute attr = attrs.get(name);
        return attr == null ? null : (String) attr.get();
    }

    private static void validateUid(String uid) {
        if (uid == null
                || !uid.matches("[a-z][a-z0-9._-]{2,31}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }
}
~~~

Security highlights of this service:

1. Uses the **reader context** right in its constructor, with no access to admin credentials.
2. `@PreAuthorize` verifies the **caller** before running the method once Spring method security is enabled.
3. The client only sends `uid`; the DN is built under `ou=people` via `LdapNameBuilder`.
4. `lookup` requests only the **five approved attributes**. No raw entity or context is returned.
5. If an attribute is hidden by ACLs, the mapper sees a missing value; do not assume that means the user lacks the attribute.
6. If the entry is not found, Spring LDAP typically throws `NameNotFoundException`; the API handler maps this properly to 404 or a configuration error.

This is a DN lookup with a validated UID. When designing a multi-user **Search**, use `LdapQueryBuilder` to escape filters instead of concatenating `"(uid=" + uid + ")"`:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .countLimit(100)
        .timeLimit(1000)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(requestUid);
~~~

`countLimit` and `timeLimit` are Search limits, not substitutes for TCP/socket timeouts or ACL permissions. An empty Search result may stem from a non-matching filter or missing permissions; verify using the actual reader account.

## 11. `AccountAdminService` Uses Write Privileges for Specific Operations

The admin service uses the **admin template** yet never accepts raw LDAP modifications/attributes from HTTP clients.

`service/AccountAdminService.java`:

~~~java
package com.example.directory.service;

import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

import com.example.directory.api.CreatePersonRequest;

@Service
public class AccountAdminService {

    private final LdapTemplate admin;

    public AccountAdminService(
            @Qualifier("accountAdminTemplate") LdapTemplate admin) {
        this.admin = admin;
    }

    @PreAuthorize("hasAuthority('ACCOUNT_ADMIN')")
    public void createProfile(CreatePersonRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("Request is required");
        }

        validateUid(request.uid());

        // Bean Validation in controller + checks in service
        // because the service may also be invoked from other callers.
        String cn = required(request.fullName());
        String sn = required(request.surname());
        String mail = required(request.email());

        Name dn = personDn(request.uid());

        Attributes attrs = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");

        attrs.put(classes);
        attrs.put("uid", request.uid());
        attrs.put("cn", cn);
        attrs.put("sn", sn);
        attrs.put("mail", mail);

        // Create profile entry; DO NOT accept password, objectClass, DN,
        // or group privileges from the client payload.
        admin.bind(dn, null, attrs);
    }

    @PreAuthorize("hasAuthority('ACCOUNT_ADMIN')")
    public void changeJobTitle(String uid, String title) {
        validateUid(uid);
        String newTitle = required(title);

        ModificationItem replaceTitle = new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("title", newTitle));

        // Update only one permitted attribute.
        admin.modifyAttributes(
                personDn(uid),
                new ModificationItem[] { replaceTitle });
    }

    private static Name personDn(String uid) {
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }

    private static void validateUid(String uid) {
        if (uid == null
                || !uid.matches("[a-z][a-z0-9._-]{2,31}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }

    private static String required(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Required value is blank");
        }
        return value.strip();
    }
}
~~~

This code illustrates **scoped write privileges**, not a full-fledged account administration application:

- `admin.bind(dn, null, attrs)` in `LdapTemplate` means **Add entry**, distinct from an LDAP `BindRequest` used to authenticate a service account.
- `modifyAttributes` replaces only `title`; it does not rewrite the entire entry or change `uid`/DN.
- `@PreAuthorize` rejects callers lacking the `ACCOUNT_ADMIN` authority.
- The directory still validates schemas, ACLs, duplicate DNs, constraints, and connection state.
- Create does not set a password or enable login. Provisioning login credentials must go through another controlled flow.
- `required` only checks for blank values. Length/format rules from Bean Validation or stricter policies must also be enforced for call paths bypassing the controller.

### Why Must the Reader Service Not Fall Back to Admin "If Read Fails"?

Do not implement patterns like:

~~~java
// Anti-pattern: lacking permission, silently retry as admin!
try {
    return directoryReader.findByUid(uid);
} catch (Exception e) {
    return adminTemplate.lookup(...);
}
~~~

An `insufficientAccessRights (50)` error or a Search hiding an attribute due to ACLs can represent an **explicit access-denial policy**. Falling back to admin turns a security control into an "ignorable error."

If an administrative feature truly needs to read a privileged attribute, it must go through a **dedicated endpoint/service with authorization and auditing**, never treating a reader error as an escalation signal.

## 12. Enabling Spring Security Method Security

For `@PreAuthorize` to take effect, the application must enable method security:

~~~java
package com.example.directory.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodAuthorizationConfig {
}
~~~

Dependencies for a Spring Boot 3+ example include `spring-boot-starter-data-ldap`, `spring-boot-starter-security`, `spring-boot-starter-web`, and `spring-boot-starter-validation`.

- `hasAuthority('DIRECTORY_READ')` checks the exact authority name in the caller's `Authentication`.
- `hasAuthority('ACCOUNT_ADMIN')` grants administration strictly per active policy.
- Never automatically grant `ACCOUNT_ADMIN` just because a caller is logged in.
- Method security complements route security; never rely only on hiding an "admin" button in the frontend.
- `@PreAuthorize` operates via a **Spring-managed proxy**: if one method on a bean calls another method on the same bean, internal calls can bypass advice in default proxy mode. Design service boundaries so callers pass through the bean proxy.

Configure an HTTP authentication source (OIDC/JWT/session, depending on the system), object-level authorization, and a CSRF policy matching the client. Never disable CSRF for cookie/session applications merely because the API talks to LDAP.

### Example API

~~~java
package com.example.directory.web;

import jakarta.validation.Valid;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import com.example.directory.api.CreatePersonRequest;
import com.example.directory.api.PersonResponse;
import com.example.directory.service.DirectoryReaderService;
import com.example.directory.service.AccountAdminService;

@RestController
@RequestMapping("/api/v1/people")
public class PeopleController {

    private final DirectoryReaderService reader;
    private final AccountAdminService admin;

    public PeopleController(
            DirectoryReaderService reader,
            AccountAdminService admin) {
        this.reader = reader;
        this.admin = admin;
    }

    @GetMapping("/{uid}")
    public PersonResponse get(@PathVariable String uid) {
        return reader.findByUid(uid);
    }

    @PostMapping
    public ResponseEntity<Void> create(
            @Valid @RequestBody CreatePersonRequest request) {
        admin.createProfile(request);
        return ResponseEntity.status(201).build();
    }

    @PatchMapping("/{uid}/title")
    public ResponseEntity<Void> changeTitle(
            @PathVariable String uid,
            @RequestBody String title) {
        admin.changeJobTitle(uid, title);
        return ResponseEntity.noContent().build();
    }
}
~~~

This example only illustrates service call boundaries. In a real system, use a validated `UpdateTitleRequest`, standard JSON, and body size limits; map `NameNotFoundException` to 404 when appropriate, `NameAlreadyBoundException` to 409, and directory errors to safe responses. Also enforce authentication/authorization before the controller handles sensitive operations.

## 13. Impact of ACLs on Read Results

A sound design must avoid two misconceptions:

**(1) Not seeing an attribute ≠ the attribute does not exist.**

If a reader requests `userPassword`, the directory may simply omit that attribute rather than immediately returning error 50. On some servers, missing Search permission can even make filter results empty. Hence, authorization tests should not merely assert "the request threw no exception"; they must verify the exact **set of visible attributes**.

**(2) Not finding an entry ≠ the entry definitely does not exist.**

The directory may hide a DN's existence, or the client's Search base/scope may not match. HTTP responses should reflect the application contract and data protection rules, without drawing absolute conclusions from a single reader-account response.

### Public Attribute Output

Example user response:

~~~json
{
  "uid": "lan",
  "fullName": "Nguyen Thi Lan",
  "surname": "Nguyen",
  "email": "lan@example.org",
  "jobTitle": "Backend Developer"
}
~~~

Never return:

~~~json
{
  "dn": "uid=lan,ou=people,dc=example,dc=org",
  "userPassword": "secret-value",
  "employeeNumber": "E1042",
  "memberOf": ["cn=admins,ou=groups,dc=example,dc=org"]
}
~~~

The second block merely illustrates **fields that must never enter a public DTO**. LDAP `userPassword` may be a hash string or a format-specific value; even when it looks "not like a raw password," **it remains sensitive authentication data to protect**.

## 14. Testing with `ldapwhoami` and `ldapsearch`

In a test directory, configure two real Bind accounts (not `rootdn`), ACLs, and a fixture for user Lan. Use LDAPS with a valid certificate. The following commands run using OpenLDAP-compatible LDAP CLI tools.

### 14.1. Verifying Reader Identity

~~~bash
ldapwhoami -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-directory-reader,ou=service,dc=example,dc=org" -W
~~~

Expected output displays the authenticated identity. `-W` prompts for the password interactively, keeping secrets out of shell history/process lists.

**Do not conclude an account is read-only merely because Bind succeeds.** You must test other operations.

### 14.2. Reader Can Look Up the Directory

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-directory-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(&(objectClass=inetOrgPerson)(uid=lan))" \
  dn objectClass uid cn sn mail title
~~~

Expected output returns Lan with the permitted directory attributes. Other attributes may not appear due to ACLs or because they were not requested.

### 14.3. Reader Cannot Read Password Attributes

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-directory-reader,ou=service,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" -s base \
  "(objectClass=inetOrgPerson)" \
  dn uid userPassword
~~~

Expectation: **no `userPassword` value is returned**. Whether the directory denies the operation or hides the entry, record the actual behavior; the security goal is **non-disclosure of the value**, not requiring one specific error code.

### 14.4. Reader Must Be Blocked from Modify

Create a test file `title-change.ldif` in the test environment:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
changetype: modify
replace: title
title: Principal Engineer
-
~~~

Run with the **reader Bind DN**:

~~~bash
ldapmodify -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-directory-reader,ou=service,dc=example,dc=org" -W \
  -f title-change.ldif
~~~

Expect the operation to **fail** due to insufficient privileges, typically `Insufficient access (50)`. Then use an authorized reader test account to confirm `title` **did not change**.

**Never run write tests in production.** Blocking readers should also be tested for Add/Delete/Modify DN, not just a single Modify.

### 14.5. Admin Is Permitted Within Business Scope

Use the same `title-change.ldif` file, but bind as `cn=svc-account-admin,...`:

~~~bash
ldapmodify -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-account-admin,ou=service,dc=example,dc=org" -W \
  -f title-change.ldif
~~~

On a test directory with proper ACLs, the operation succeeds. If `Object class violation (65)` or `Insufficient access (50)` occurs, inspect the schema/ACL. **Never "fix" this by switching the app to bind as `rootdn`.**

Afterward, read back as reader and confirm only `title` changed, leaving `uid`/DN and other attributes untouched.

## 15. Permission-Separation Test Matrix

Test both **HTTP authorization** and **LDAP server-side ACLs**. A test suite that only mocks `LdapTemplate` does not prove real ACLs.

| Test case | Reader identity | Admin identity | Expected outcome |
| --- | --- | --- | --- |
| Bind with valid password | Can Bind | Can Bind | Distinct identities, no credential mix-up. |
| Search `uid=lan` | Allowed | May be allowed | Reader returns proper public DTO. |
| Read `userPassword` | **No** | Usually read access unnecessary | No value disclosed. |
| Modify `title` | **Denied** | Allowed per policy | Server checks ACLs. |
| Add `inetOrgPerson` to `ou=people` | **Denied** | May be allowed | Checks `children` and `entry` rights. |
| Delete user entry | **Denied** | Only if business grants | Never grant overly broad delete rights. |
| Rename/Move entry | **Denied** | Only in allowed OU | Checks source/target ACLs. |
| Edit `member` in `ou=groups` | **Denied** | Not by default | Reserved for group manager if any. |
| HTTP client without `DIRECTORY_READ` calls GET | – | – | HTTP 403, no LDAP call. |
| HTTP client with only `DIRECTORY_READ` calls POST | – | – | HTTP 403, admin template not called. |
| HTTP client with `ACCOUNT_ADMIN` calls POST | – | – | Calls admin template and respects schema/ACLs. |
| Client sends `userPassword` in Create DTO | – | – | Out-of-contract JSON rejected or unmapped; password not written. |
| Wrong reader password | Bind fails | Admin still works | Does not fall back to admin credentials. |
| Wrong admin password | Reader still searches | Bind fails | Does not escalate or pull secrets from another source. |
| Reader ACL exposes unexpected attribute | **Fail** | – | Flag policy error, fix ACL. |
| Expired TLS or host mismatch | Connection fails | Connection fails | Never bypass certificate checks. |

### 15.1. Testing Spring Security with MockMvc

With `spring-security-test`, you can write tests verifying **caller permissions** without touching a real LDAP server. Example:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class DirectoryHttpSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(authorities = "DIRECTORY_READ")
    void directoryReaderCannotCallAdminApi() throws Exception {
        // When security and route policy are properly applied, POST is
        // blocked before the admin service executes.
        mvc.perform(org.springframework.test.web.servlet.request
                .MockMvcRequestBuilders.post("/api/v1/people")
                .contentType("application/json")
                .content("{}"))
           .andExpect(status().isForbidden());
    }
}
~~~

**Web testing note:** depending on HTTP authentication, CSRF, and route security, tests may need `csrf()` for state-changing requests or proper tokens. A 403 caused by a **missing CSRF token** does not prove `@PreAuthorize` protected the endpoint. To test permissions accurately, satisfy all other HTTP prerequisites and **verify the admin service was never invoked** (e.g., via mock/spy). The code above is an illustrative skeleton, not a complete security configuration for every API type.

### 15.2. LDAP Integration Tests Must Use Two Real Bind DNs

Set up a test directory (dedicated container/directory), create both service accounts, load ACLs into the test environment, and verify:

1. Reader Bind succeeds.
2. Reader Search reads `uid,cn,sn,mail,title` per policy.
3. Reader cannot read `userPassword`.
4. Reader Modify `title` **fails**, data unchanged.
5. Reader Add/Delete/Rename **fail**.
6. Admin Bind succeeds and can Modify `title` and create entries in the permitted branch.
7. Admin cannot modify `cn=config` or server root privileges.
8. Admin cannot write to out-of-scope groups/branches unless policy grants it.
9. Verify newly added schema/entity attributes do not automatically become readable to readers.
10. Re-evaluate everything against the **actual running ACLs**, not only mocks or login tests.

You can use JUnit 5 and the `LdapTemplate` beans configured in the application to write integration tests. If tests create/delete entries, use unique fixtures and clean up afterward; never touch real accounts.

## 16. Common Mistakes in Permission Separation

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Using `rootdn`/admin for both Search and CRUD | Reader bugs turn destructive; ACL tests become meaningless. | Separate reader and admin service accounts, no `rootdn`. |
| Authorizing only at the HTTP Controller | Schedulers or internal services can invoke write logic outside HTTP. | Method security / service boundaries + LDAP ACLs. |
| Authorizing only in Java | Another access path can bypass app logic. | Enforce ACLs at the directory. |
| Bind succeeds = has admin rights | Confuses identity with authorization. | Enforce specific operations/attributes via ACLs. |
| Treating `@Entry(base)` as a security fence | It is only mapping metadata; doesn't block other branches. | Configure server ACLs and fix search/write bases in code. |
| Putting `@Primary` on the admin `ContextSource` | Unqualified dependencies may inject admin. | Use explicit qualifiers; never make admin the default. |
| Mutating singleton username/password per request | Thread credential mix-ups, privilege leaks. | Immutable per-role `ContextSource` beans. |
| Allowing reads of `userPassword` because "it's just a hash" | Exposes sensitive auth data. | Separate auth attributes; grant no read access. |
| Binding JSON straight to entity and calling `repository.save` | Mass assignment and writing unintended fields. | Request DTOs and allowlist mappers. |
| Falling back to admin when Search is denied by ACL | Bypasses access controls. | Fail closed, report error, or require proper permissions. |
| Using plaintext `ldap://` with Simple Bind | Leaks credentials over unencrypted transport. | LDAPS/StartTLS with certificate and hostname checks. |
| Adding deny ACL after `access to * by * read` | Broad rule wins first. | Audit rule ordering and run negative tests. |
| Granting admin account write access to `cn=config` | Expands attack surface to infrastructure config. | Separate directory operators from application operators. |

## 17. Passwords, Account Locking, and Group Management Are Separate Use Cases

To avoid confusing **directory profiles** with **authentication accounts**, isolate sensitive operations:

### 17.1. Password Reset

Changing a password is not like changing `title`. Directories may support the Password Modify Extended Operation (RFC 3062), password policies, and custom hashing/storage. Design a reset workflow with:

- Identity verification of the requester and reset authorization.
- Special controls (MFA, approvals, auditing) per policy.
- A dedicated account/Bind context privileged only to update target credentials.
- Secret transmission over TLS, with no plaintext logging/storage in the application.
- Never letting clients directly edit `userPassword` through a profile-update endpoint.

Do not assume reading `userPassword` is required for a password reset. Many directories enforce distinct permission and password-policy rules; the server can perform the change without disclosing the old value to the application.

### 17.2. Locking/Unlocking Accounts

There is no single universal "account disabled" attribute with identical semantics across all LDAP servers. OpenLDAP with the password policy overlay, Active Directory, and other directories have distinct schemas/operational attributes.

Therefore, do not take `enabled: false` from a DTO and guess a specific attribute mapping. Explicitly specify the directory type, schema, admin privileges, post-lock Bind behavior, and test against the target server.

### 17.3. Group Management

Adding/removing `groupOfNames` members updates the **`member` attribute of the group entry**. That is not something callers with directory-read rights should automatically be able to do. Use a group manager role/service account, per-group ACLs, and `ModificationItem` to selectively update a single DN value.

Modifying permission groups can affect authorization across many systems: require auditing and often higher approvals than changing an email or job title.

## 18. Error Handling and Operability

Separating reader and admin also helps classify errors accurately:

| Situation | Appropriate response |
| --- | --- |
| Caller lacks HTTP authority | HTTP 403, blocked before calling LDAP. |
| Reader Bind fails with wrong password | Integration/config error; **do not** retry as admin. |
| Reader Search finds no entry | Return 404 for lookup or `[]` for list per contract; inspect base/ACLs. |
| Reader hits LDAP 50 attempting Modify | **Expected security behavior**: must be blocked; log test/alert, never escalate. |
| Admin hits LDAP 50 on valid Modify | Inspect ACL/schema/Bind DN; never use `rootdn` as a quick fix. |
| Creating duplicate DN (LDAP 68) | HTTP 409 per use case; do not overwrite existing entry. |
| Schema violation (`objectClassViolation 65`) | Data/mapping bug; inspect `cn`/`sn`, do not retry blindly. |
| Referral outside permitted topology | Never auto-forward secrets; fail closed. |
| LDAP unreachable / TLS error | HTTP 503 or appropriate error code; never claim "user does not exist." |

### Minimal Auditing

Record: request ID, HTTP caller (permitted identifier), operation, target entry/group at a policy-appropriate level, service account/role used, and outcome. Never log passwords, `userPassword`, tokens, raw LDAP exceptions containing sensitive details, or unnecessary personal data.

Alert when **a reader attempts Modify/Add/Delete** or when **admin credentials are used outside admin endpoints**. These indicate either coding bugs or signs of compromise.

### Secret Rotation Without Breaking Permission Boundaries

Because reader and admin have separate secrets, they can rotate independently. However, changing a secret in a secret manager does not necessarily update live `LdapContextSource` instances automatically; establish a safe refresh/restart mechanism and verify binds in a test environment.

Never configure a fallback that tries admin when the reader secret fails. Configuration errors must be detected and fixed operationally.

## 19. Pre-Deployment Checklist

| Check | Acceptance criterion |
| --- | --- |
| Service accounts | At least separate reader and account admin; no `rootdn`. |
| Data ACLs | Reader can Search/Read only approved directory attributes. |
| Write ACLs | Reader is denied Modify/Add/Delete/Rename. |
| Branch ACLs | Admin writes only needed subtrees/attributes; directory config operator is a separate role. |
| Passwords | `userPassword` never appears in reader responses or logs. |
| Spring wiring | Explicit `@Qualifier`s; read repositories use reader's `ldapTemplateRef`. |
| HTTP security | `@EnableMethodSecurity` and `@PreAuthorize` enabled; role tests verify both allow and deny. |
| Validation | Request DTOs reject arbitrary DNs/`objectClass`/privilege attributes; safe DN/filter builders used. |
| TLS | LDAPS or StartTLS with verified CA and hostname. |
| Referrals | Never auto-forward credentials to hosts outside an allowlist. |
| Testing | Integration tests run with real reader/admin Bind DNs; negative tests run after every ACL change. |
| Auditing | Distinguishes HTTP actor from Bind account; no secrets logged. |
| Failure handling | Never falls back to admin or masks errors as empty Searches. |
| Review | ACL ordering, default policy, password policy, and `rootdn` reviewed. |

## 20. Practice Exercises

**Exercise 1 — Permission matrix:** Add a role `svc-profile-editor` that may only edit `title` and `mail` without creating/deleting accounts. Write the permission table for reader, editor, and admin; specify required ACLs on `entry` and each attribute.

**Exercise 2 — Negative permission test:** Using the reader account, attempt `modifyAttributes` on `title` of `uid=lan`. Verify the operation fails and `title` stays unchanged. Then repeat with the admin account on a test directory to compare.

**Exercise 3 — Blocking sensitive info:** Add a dummy internal attribute to a test entry. Verify LDAP ACLs withhold that attribute from the reader and the response DTO omits it as well.

**Exercise 4 — Repository wiring:** Create a `DirectoryPersonRepository` in a dedicated package and configure `@EnableLdapRepositories(ldapTemplateRef="directoryReaderTemplate")`. Write tests verifying reads succeed while `save` is rejected by LDAP per reader ACLs.

**Exercise 5 — HTTP authorization tests:** With Spring Security Test, verify a user with only `DIRECTORY_READ` can GET yet is denied POST/PATCH. Also assert the admin service is never invoked when permissions are missing.

**Exercise 6 — Specialized account administration:** Propose a password reset workflow using directory-specific extensions/policies without retrieving the old `userPassword` and without exposing passwords in profile-management endpoints.

**Exercise 7 — ACL ordering check:** On a test directory, try swapping the restrictive `userPassword` rule and the broad rule. Explain why order changes the outcome, then design a sensible default-deny layout.

## 21. Self-Review Questions

1. Why shouldn't the same admin-privileged Bind account be used for both Search and CRUD?
2. Does an HTTP caller with `ACCOUNT_ADMIN` authority need to know the LDAP admin password?
3. Does a successful Bind by a reader account prove it has Modify permissions?
4. Is `@Entry(base="ou=people")` an ACL restricting branch access?
5. Why is it necessary to distinguish `search` and `read` permissions in OpenLDAP?
6. How do `entry` and `children` affect Add/Delete/Rename?
7. Why is a rule for `userPassword` typically placed separately before directory-attribute rules?
8. If a Search API does not return `mail`, can you conclude with certainty that the entry has no email?
9. Does an `LdapRepository` wired to a reader template still have `save/delete` methods? Why are LDAP ACLs still required?
10. Is `@EnableMethodSecurity` enabled automatically simply by adding the Security dependency?
11. Why should you not fall back to the admin template when a reader encounters `insufficientAccessRights`?
12. When are separate service accounts needed for password resets or group membership?
13. Why should an application's admin account not be the OpenLDAP `rootdn`?
14. Why does TLS protect credentials yet **not replace** ACLs?
15. Can a test suite using only mocks prove server-side ACLs are configured properly?

**Key takeaway:** **directory reading** and **account administration** are two distinct business permissions. In Spring, use separate services, `LdapTemplate`/`ContextSource` beans, DTOs, and HTTP authorities; in LDAP, use least-privilege Bind DNs and ACLs scoped by **subtree + entry + attribute + operation**. Always test denied operations using the real reader account, never `rootdn`, to "prove" authorization.

### References

- [OpenLDAP 2.6 Administrator's Guide – Access Control](https://www.openldap.org/doc/admin26/access-control.html): ACL model, `auth/search/read/write` levels, `entry`, `children`, rule ordering, and `rootdn` behavior.
- [OpenLDAP 2.6 Administrator's Guide](https://www.openldap.org/doc/admin26/guide.html): LDAP deployment, schemas, security, and operations.
- [Spring LDAP – Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `LdapContextSource`, Bind DN, credentials, and `LdapTemplate`.
- [Spring LDAP – LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `lookup`, `search`, `bind`, and `modifyAttributes`.
- [Spring Data LDAP – Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): `@EnableLdapRepositories` and `ldapTemplateRef` when using multiple templates.
- [Spring Security – Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity` and `@PreAuthorize`.
- [RFC 4511 – LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Bind, Search, Modify, Add, Delete, and LDAP result codes.
- [RFC 4512 – LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DNs, entries, `objectClass`, and schemas.
- [RFC 4513 – LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): Bind methods and security requirements.
- [RFC 4514 – LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN syntax and escaping.
- [RFC 4515 – LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): escaping filter values.
- [RFC 3062 – LDAP Password Modify Extended Operation](https://www.rfc-editor.org/rfc/rfc3062): specialized password change option, depending on directory support.
