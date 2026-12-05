# Service Account Least-Privilege Authorization

## 1. The Problem: What Can an Application Do with LDAP?

In **Spring Data LDAP**, a Java application typically connects to a directory service using a technical identity called a **service account**. Through `ContextSource`, `LdapTemplate`, or `LdapRepository`, the application can search entries, read attributes, create/update/delete users, update group memberships, and sometimes modify data used for authentication.

If an LDAP administrator account is used for every feature, a coding bug, leaked secret, or API vulnerability can escalate into permission to alter **the entire directory**. The principle of **least privilege** requires granting each account **only the exact DN scope, operation types, and attribute set it needs**, never granting extra permissions just to "avoid errors."

This lesson belongs to the **Data Security** chapter of the `SPRING_DATA_LDAP` module. Learners will connect LDAP security to DNs, `objectClass`, schemas, repositories/ODM, CRUD, safe filters, TLS connections, and testing on a real directory.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish the identities of the **HTTP user**, the **LDAP bind account**, and the **directory administrator**.
2. Design a permission matrix by **OU/subtree, LDAP operation, attribute, and target object**.
3. Separate read-only accounts from profile-editing or membership-granting accounts when business requirements call for it.
4. Explain why `ContextSource.getReadOnlyContext()`, `@Transactional`, DTO validation, and `@PreAuthorize` **do not replace ACLs on the LDAP server**.
5. Configure Spring Boot/Spring LDAP without hard-coded credentials and avoid automatically using admin binds for repositories.
6. Verify **both allowed and denied operations** using integration tests and LDAP tools.
7. Establish processes for secret rotation, access observability, and periodic review.

## 2. Example System and Data Scope

Suppose an organization has the following directory:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=linh                    (employee)
│   ├── uid=an
│   └── uid=binh
├── ou=groups
│   ├── cn=developers               (business group)
│   └── cn=admins                   (sensitive group)
└── ou=service-accounts
    ├── uid=svc-people-reader
    ├── uid=svc-profile-editor
    └── uid=svc-group-maintainer
```

User entry:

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
telephoneNumber: +84-28-5555-0101
```

Each entry is identified by its **DN**. For example, `uid=linh,ou=people,dc=example,dc=org` is distinct from `uid=linh,ou=service-accounts,dc=example,dc=org`; permissions on one subtree do not automatically propagate to another. The `objectClass` attribute and schema specify which fields are valid or required, **but the schema does not decide which account may read or write**. That is the responsibility of the LDAP server's authorization mechanism.

Suppose the application has three features:

- **Employee lookup:** search by UID and display `cn`, `sn`, `mail`; no need to read passwords or edit groups.
- **Contact info editing:** only allowed to update `mail` and `telephoneNumber` for users under `ou=people`.
- **Developers group membership management:** only add/remove `member` values on the `cn=developers` group; never modify `cn=admins`.

If a single account holds all three privileges, an exploited code path in the lookup feature could abuse group-editing rights as well. Separating service identities reduces the **blast radius** when one component is compromised.

## 3. Three Distinct Authorization Boundaries

```text
HTTP User
     |
     | (1) API authentication & authorization: Spring Security
     v
Application Service (Spring Boot)
     |
     | (2) Permitted operations in code / DTO / use case
     v
LdapRepository / LdapTemplate
     |
     | (3) LDAP bind identity + TLS
     v
Directory Server
     |
     | LDAP ACL / ACI / security descriptor
     v
Entries, attributes, DNs, and actual operation rights
```

| Layer | Question it answers | Example mechanisms |
| --- | --- | --- |
| User/API | Who is allowed to call the profile update endpoint? | Spring Security, roles/authorities, `@PreAuthorize`, token validation. |
| Application logic | Which endpoint may edit which fields, in which OU? | Fixed service methods, DTO validation, field allowlists, DN builders. |
| LDAP server | Does this bind identity **actually** have permission to read/write the entry and attribute? | OpenLDAP ACLs, ACI in other directories, object permissions in Active Directory. |
| Transport and secrets | Who could observe/spoof the connection or steal credentials? | LDAPS/StartTLS, certificate verification, secret manager, secret rotation. |

**Key point:** Spring Security can block unauthorized users, yet if the bind account has admin privileges, an exploited code path can still send dangerous LDAP commands. Conversely, least-privilege LDAP ACLs limit damage even when application-layer controls have bugs.

### 3.1. A Service Account Does Not Automatically Represent the Caller

Suppose both Lan and Minh use the same API to view profiles. If `LdapTemplate` is configured with `uid=svc-people-reader,...`, the LDAP server checks the permissions of **svc-people-reader**, without automatically knowing about the two distinct HTTP principals.

If business logic only allows each employee to read their own profile, the application must enforce that at the API layer or use a directory access model capable of propagating the end-user identity to LDAP. **Service account ACLs do not automatically enforce per-HTTP-user authorization.**

## 4. Designing a Least-Privilege Matrix

Instead of asking "can the account read/write LDAP?", break it down:

1. **Who:** Which DN or service principal performs the bind?
2. **Where:** Which OU/subtree/entry is the target?
3. **What:** Which attributes are allowed to be accessed?
4. **How:** Search, compare, read, add entry, modify attribute, rename, delete, or administer schema?
5. **When/why:** Which use case requires that privilege, who owns it, and when must it be reviewed?

### 4.1. Example Role-Based Matrix

| Account | DN region | Allowed permissions | Permissions NOT to grant |
| --- | --- | --- | --- |
| `svc-people-reader` | `ou=people,dc=example,dc=org` | Search/read `uid`, `cn`, `sn`, `mail`, and minimal entry metadata to traverse entries. | Add/Modify/Delete/Rename, reading `userPassword`, editing `objectClass`, accessing `ou=service-accounts`. |
| `svc-profile-editor` | Managed user entries in `ou=people` | Lookup sufficient to locate entry; replace `mail`, `telephoneNumber` on **existing** entries. | Renaming RDN/UID, deleting users, changing passwords, editing groups, modifying schema/ACLs. |
| `svc-group-maintainer` | Specifically `cn=developers,ou=groups,dc=example,dc=org` | Read `member` when needed; `ADD_ATTRIBUTE`/`REMOVE_ATTRIBUTE` for `member`. | Modifying `cn=admins`, creating/deleting groups, changing `objectClass`, or editing service accounts. |
| Provisioning account (if any) | Only onboarding region under `ou=people` | Create new entries conforming to schema and delete/rename per approved workflow. | Global privileges, ACL/schema modification rights, administering service accounts. |

**This matrix is an illustrative business policy, not an ACL file directly applicable to every LDAP server.** Syntax, evaluation order, privilege types, and access conditions differ across OpenLDAP, Active Directory, and other directories.

### 4.2. Read Permissions Must Be Sufficient for Search and Mapping

A repository such as:

```java
public interface DirectoryPersonRepository
        extends org.springframework.data.ldap.repository.LdapRepository<DirectoryPerson> {
    java.util.Optional<DirectoryPerson> findByUid(String uid);
}
```

may need permission to search by `uid`, see entries under `ou=people`, and read ODM-mapped attributes such as `cn`, `sn`, or `mail`. Depending on the LDAP server and configuration, **traverse/search/compare/read** permissions may be distinct.

If an account can read `mail` yet cannot use `uid` in a filter or cannot see the entry, queries may return **empty**, even when the entry exists. If an attribute lacks read permission, the server may **hide the field** instead of throwing a clear exception. Therefore, testing only that "the request returns HTTP 200" is insufficient.

In addition, on some directories, permissions on the entry, parent/children, and attributes are separated. A user-creation account may need **create-child permission on the parent OU**, not merely permission to edit `cn` on child entries; delete/rename accounts also have specific permission requirements. Always verify against the actual target server.

### 4.3. Attribute Write Permission Does Not Equal Full Entry Write Permission

The need to "change email" only requires updating `mail`. Do not grant arbitrary write access to:

- `objectClass`: can alter entry type or break schema.
- `userPassword` and authentication attributes: carry distinct security implications.
- `member` of privileged groups: can lead to privilege escalation in downstream systems.
- `uid`/DN/RDN: changing identifiers can break references and ACLs.
- Operational attributes, owner, ACL, or system metadata (directory-dependent).

Therefore, write permissions should be applied **per attribute** when supported by the directory, while the service allows only approved fields. Never grant "write access across all of `ou=people`" just to update an email address.

## 5. Enforcing Policy on the LDAP Server

Service accounts and ACLs must be **administered by staff authorized to modify the directory**, not self-granted by the application at startup. Apply changes on a test LDAP first, verify forbidden operations are denied, and deploy through change management.

### 5.1. Vendor-Neutral Policy Form

A **conceptual** policy example, not `olcAccess` or PowerShell syntax:

```text
IDENTITY  uid=svc-people-reader,ou=service-accounts,dc=example,dc=org
ALLOW     search/compare/read on ou=people
          for uid,cn,sn,mail and entry permissions needed to return results
DENY      add,modify,delete,rename; reading passwords; accessing admin areas

IDENTITY  uid=svc-profile-editor,ou=service-accounts,dc=example,dc=org
ALLOW     locate user in ou=people by uid
ALLOW     modify only mail and telephoneNumber on valid user entries
DENY      member,objectClass,userPassword,uid/RDN,delete,rename

IDENTITY  uid=svc-group-maintainer,ou=service-accounts,dc=example,dc=org
ALLOW     read and modify member on cn=developers,ou=groups
DENY      all other groups, especially cn=admins
```

Clarify what "modify" covers. In LDAP, `ADD_ATTRIBUTE`, `REPLACE_ATTRIBUTE`, and `REMOVE_ATTRIBUTE` are all Modify operations; some ACL models do **not** express these three individually, only allowing or denying attribute writes. If business logic only permits **adding one member** and strictly forbids wiping all members via REPLACE, enforce that in business logic or via server-specific policy/constraints; never assume `write member` distinguishes ADD from REPLACE.

### 5.2. OpenLDAP and Active Directory Differ

| Directory | Typical control mechanism | Notes |
| --- | --- | --- |
| OpenLDAP | `olcAccess` in database configuration (or `slapd.conf` in older setups). | Rules are ordered, with target/subject clauses and levels like `auth`, `search`, `read`, `write`. Misordering can block binds or expose data. |
| Active Directory | Access Control Entries (ACE) on security descriptors and OU/object inheritance. | Security groups, create/delete child object rights, property rights, and extended rights must be evaluated individually. |
| Other directories | ACI/ACL or proprietary policy sets. | Never copy OpenLDAP syntax directly to another directory. |

Example **decision table when configuring OpenLDAP**, not a complete production ruleset:

| Target to check | Subject | Desired permissions |
| --- | --- | --- |
| Entries and `uid`, `cn`, `sn`, `mail` attributes under `ou=people` | `svc-people-reader` | Sufficient search/read for the feature, no write. |
| `mail`/`telephoneNumber` of user entries in `ou=people` | `svc-profile-editor` | Write only those attributes; no write on other attributes. |
| `member` of **exactly** `cn=developers,ou=groups` | `svc-group-maintainer` | Permission to edit `member`; cannot edit other groups. |
| Users' `userPassword` | All three accounts above | Neither read values nor modify. |
| Service account entries, ACLs, schema | All three accounts above | No administrative access. |

With OpenLDAP, do not arbitrarily prepend a `by * none` rule at the top of the list: a broad, misordered ACL can disable the `auth` access needed to bind, or shadow specific rules below it. Every new rule must be tested alongside existing rules in a test environment.

## 6. Configuring a Read-Only Account in Spring Boot

For a read-only user lookup API, configure a dedicated reader bind account:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_READER_BIND_DN}
    password: ${LDAP_READER_PASSWORD}
```

Example values injected via environment/secret store:

```text
LDAP_READER_BIND_DN=uid=svc-people-reader,ou=service-accounts,dc=example,dc=org
LDAP_READER_PASSWORD=(system-provisioned secret; never commit to Git)
```

Spring Boot typically auto-configures `ContextSource` and `LdapTemplate` when LDAP dependencies and configuration are present. For ODM repositories, Spring Data LDAP uses the associated infrastructure to run queries under its bind account permissions.

**Do not misunderstand:** naming a bean `readOnlyLdapTemplate` or calling `ContextSource.getReadOnlyContext()` **does not strip write permissions on the server**. The "read-only" context API expresses intent at the framework/provider layer; the **bind account's ACLs** remain the real permission boundary. Always test intentionally sending a Modify command with the reader bind account and verify the LDAP server rejects it.

### 6.1. Example User Lookup Fetching Only Needed Attributes

```java
package com.example.directory;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class PeopleLookupService {
    private final LdapTemplate ldapTemplate;

    public PeopleLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findByUid(String uid) {
        return ldapTemplate.search(
            LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("uid", "cn", "mail")
                .where("uid").is(uid),
            (AttributesMapper<PersonSummary>) attrs ->
                new PersonSummary(
                    (String) attrs.get("uid").get(),
                    (String) attrs.get("cn").get(),
                    attrs.get("mail") == null
                        ? null
                        : (String) attrs.get("mail").get()
                )
        );
    }

    public record PersonSummary(
        String uid, String commonName, String email
    ) {}
}
```

This snippet searches only within `ou=people` and requests only the attributes needed for the DTO; `LdapQueryBuilder` encodes the filter value, avoiding raw concatenation like `"(uid=" + uid + ")"`. Narrowing returned attributes **reduces data transfer**, yet **is not an authorization mechanism**: if other code requests `userPassword`, the server must still block it via ACLs.

If read permission for `mail` is absent, the mapper must handle `null` values; for `uid`/`cn` fields that the application treats as required, verify their presence. Do not assume an empty list proves a user does not exist when ACLs can hide entries.

## 7. Separating Reader and Editor Accounts in Spring LDAP

When an application exposes both lookup and profile-editing APIs, you can configure **two `ContextSource` beans** with different principals and two separate `LdapTemplate` beans. The example below only illustrates the Java configuration class; both accounts must be provisioned with server ACLs **beforehand**.

```yaml
directory:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    reader-dn: ${LDAP_READER_BIND_DN}
    reader-password: ${LDAP_READER_PASSWORD}
    editor-dn: ${LDAP_EDITOR_BIND_DN}
    editor-password: ${LDAP_EDITOR_PASSWORD}
```

```java
package com.example.directory.config;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryAccessConfig {

    @Bean("readerContextSource")
    LdapContextSource readerContextSource(
            @Value("${directory.ldap.url}") String url,
            @Value("${directory.ldap.base}") String base,
            @Value("${directory.ldap.reader-dn}") String bindDn,
            @Value("${directory.ldap.reader-password}") String password) {
        return contextSource(url, base, bindDn, password);
    }

    @Bean("editorContextSource")
    LdapContextSource editorContextSource(
            @Value("${directory.ldap.url}") String url,
            @Value("${directory.ldap.base}") String base,
            @Value("${directory.ldap.editor-dn}") String bindDn,
            @Value("${directory.ldap.editor-password}") String password) {
        return contextSource(url, base, bindDn, password);
    }

    @Bean("readerLdapTemplate")
    LdapTemplate readerTemplate(
            @Qualifier("readerContextSource")
            LdapContextSource source) {
        return new LdapTemplate(source);
    }

    @Bean("editorLdapTemplate")
    LdapTemplate editorTemplate(
            @Qualifier("editorContextSource")
            LdapContextSource source) {
        return new LdapTemplate(source);
    }

    private static LdapContextSource contextSource(
            String url, String base,
            String bindDn, String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        return source; // Spring invokes the @Bean init lifecycle.
    }
}
```

Because this is a **multi-context** configuration, the application must wire repositories and templates to the **exact intended bean**; do not expect an `LdapRepository` to switch automatically from reader to editor when `save()` is called. If using `@EnableLdapRepositories` or Spring Boot auto-configuration, configure repository infrastructure explicitly and resolve bean ambiguity per your version. A safe choice is to keep repositories read-only in one module while routing all profile updates through a service using `@Qualifier("editorLdapTemplate")`.

Example separating the edit flow:

```java
package com.example.directory;

import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class ProfileMailEditor {
    private final LdapTemplate editor;

    public ProfileMailEditor(
            @Qualifier("editorLdapTemplate") LdapTemplate editor) {
        this.editor = editor;
    }

    public void changeMail(String uid, String newMail) {
        Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();
        ModificationItem replace = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", newMail)
        );
        editor.modifyAttributes(
            dn, new ModificationItem[] {replace}
        );
    }
}
```

`changeMail` must be invoked from an **authenticated and authorized** API with email validation, length limits, and checks on which DN the user is allowed to edit. Having an editor bean does not mean every caller of the Java method is allowed to alter profiles. The server must also restrict `svc-profile-editor` to writing only `mail`/`telephoneNumber` in the approved subtree.

### 7.1. Why Not Use the Same Bind Account for Everything?

A single account with rights to read/search, modify users, add group members, and delete entries creates an overly wide trust boundary. If the lookup API is exploited, an attacker can use that same bind identity to alter or delete entries. Separating:

- `readerLdapTemplate` for directory lookups;
- `editorLdapTemplate` for profile updates;
- a separate service and identity if updating `member` is genuinely needed;

reduces blast radius, simplifies auditing, and supports independent secret rotation. For infrequent tasks like onboarding, provisioning can be placed in a separate controlled process/job rather than distributing powerful write credentials to every web instance.

## 8. LDAP Repositories and ODM Do Not Replace ACLs

A Spring Data LDAP entity can represent an entry via annotations:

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
    private String email;

    public DirectoryPerson() {}
    // Add getters/setters in a real project.
}
```

And repository:

```java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
    Optional<DirectoryPerson> findByUid(String uid);
}
```

`@Entry(base="ou=people")` narrows the **default location** used for the entity; `@Attribute` selects mapped fields; `@Id` holds the DN. Yet this is **mapping configuration, not an ACL policy**. If the bind principal has directory-wide admin privileges, another code path can use `LdapTemplate` to affect areas outside the entity.

Conversely, if the directory server blocks writes, calling `repository.save(...)` with a reader principal must fail even though the Java method and entity are valid. Having only `mail` in a DTO does not stop another method from trying to edit `member`; server ACLs and per-use-case authorization are required.

### 8.1. Permissions Apply to the Actual Request Sent

A `findByUid` repository method may search by the `uid` attribute, check `objectClass`, and read entity fields. The LDAP server may deny or hide data if required read permissions are missing. Therefore, the permission list must be based on **the actual queries generated**, not merely Java method names.

When an application fails to read an entry:

1. Identify the query DN relative to `ContextSource.base`.
2. Identify the requested filter/attributes and `objectClass`.
3. Verify which bind account is actually active in the environment.
4. Reproduce on a test directory using that exact principal.
5. Add only the **specific minimal permission** once proven missing; never switch the bind to admin as a "quick fix."

## 9. Special Case: Managing Group Membership

The `member` attribute of `groupOfNames` usually stores multiple full DNs. Adding a user to a group can be implemented as:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.support.LdapNameBuilder;

Name targetGroup = LdapNameBuilder.newInstance("ou=groups")
    .add("cn", "developers")
    .build();

Name fullMember = LdapNameBuilder
    .newInstance("dc=example,dc=org")
    .add("ou", "people")
    .add("uid", "linh")
    .build();

ModificationItem change = new ModificationItem(
    DirContext.ADD_ATTRIBUTE,
    new BasicAttribute("member", fullMember.toString())
);
// Executed via the group maintenance service's dedicated LdapTemplate.
groupTemplate.modifyAttributes(
    targetGroup, new ModificationItem[] {change}
);
```

This illustrates the logic; `groupTemplate` is an `LdapTemplate` injected into the group management service, and its bind account must only have write permission on `member` for `cn=developers`. Never place user-supplied full DN strings directly into `member`; verify that the user actually exists within the managed scope, and use `LdapNameBuilder` to avoid DN injection.

Note that **`REPLACE_ATTRIBUTE(member, DN)`** can overwrite the entire membership of the group. Many LDAP ACLs only define `write` permission on the `member` attribute **without distinguishing** ADD from REPLACE. Therefore, application policy must restrict operation types, record audit logs, and check consistency. If not needed, **never grant write `member` to a user-lookup service**.

## 10. Protecting Secrets and LDAP Connections

### 10.1. Service Account Passwords

Never store secrets in source code, Git repositories, shared config files, or copy/paste examples into live environments:

```yaml
# DO NOT USE in production:
spring:
  ldap:
    username: cn=admin,dc=example,dc=org
    password: super-secret-hard-coded
```

Instead, use a secret manager, deployment-environment secret injection, or a dedicated provisioning channel:

```yaml
spring:
  ldap:
    username: ${LDAP_READER_BIND_DN}
    password: ${LDAP_READER_PASSWORD}
```

Environment variables separate secrets from source code, yet they are **not automatically the safest secret store**: process/container read permissions, orchestration configuration, crash dumps, and CI systems must still be controlled. Never print `Environment`, properties, or exceptions containing credentials to logs.

### 10.2. Using TLS Properly

- **LDAPS** uses a TLS connection from the start; **StartTLS** upgrades an LDAP connection via a separate handshake. Never use plaintext `ldap://` to send bind credentials over untrusted networks.
- **Verify certificates and hostnames**, using a managed truststore; never disable hostname verification or install a "trust-all" trust manager to bypass errors.
- Configure connection and read timeouts, monitor TLS errors, and avoid infinite retries on invalid certificates.
- If multiple `ContextSource` beans are configured, verify that **all** use secure endpoints; never accidentally leave a writer context on plaintext while the reader uses LDAPS.
- When directories have multiple endpoints/servers, verify ACL policies and synchronization across failover targets; do not assume another server shares identical permissions if configuration is inconsistent.

### 10.3. Credential Rotation

A practical workflow:

1. Inventory all applications/workers using each principal.
2. Prepare a new credential or replacement principal with the **same least-privilege permissions**.
3. Update the secret store, roll out the change in a controlled manner, and test allowed binds/reads/writes.
4. Test that **forbidden operations remain rejected** after the change.
5. Revoke the old credential, check whether connection pools/contexts still hold old sessions, and monitor errors post-rollout.

Never use source code to generate or recover admin secrets. If a service account credential leaks, beyond rotating it, review LDAP audit logs, permission scopes, and modified data.

## 11. Testing Permissions: Negative Tests Are Essential

Tests that only confirm "Linh was found" do not prove an account is read-only. You must **test that allowed operations succeed** and **forbidden operations are strictly rejected**, using the real bind identity against a test LDAP server.

### 11.1. Test Matrix per Principal

| Scenario | `svc-people-reader` | `svc-profile-editor` | `svc-group-maintainer` |
| --- | --- | --- | --- |
| Search `uid=linh` under `ou=people` | Allowed. | Allowed within needed scope. | Only if genuinely needed; otherwise deny. |
| Read Linh's `cn`/`mail` | Allowed if in approved attribute list. | Allowed to the extent needed for editing. | Not granted by default. |
| `REPLACE mail` on Linh | **Denied.** | Allowed. | **Denied.** |
| `REMOVE userPassword` or change password | **Denied.** | **Denied.** | **Denied.** |
| Create new user in `ou=people` | **Denied.** | **Denied.** | **Denied.** |
| Delete `uid=linh` | **Denied.** | **Denied.** | **Denied.** |
| `ADD member` on `developers` group | **Denied.** | **Denied.** | Allowed. |
| `ADD member` on `admins` group | **Denied.** | **Denied.** | **Denied.** |
| Modify entries under `ou=service-accounts` | **Denied.** | **Denied.** | **Denied.** |

Depending on the directory, "not readable" may manifest as **empty results or hidden attributes**, not necessarily a `NoPermissionException`. For forbidden Modify operations, however, LDAP servers typically return `insufficientAccessRights` (result code **50**). Always compare **entry state after the command** to ensure no unintended modification occurred.

### 11.2. Unit Tests and Integration Tests Differ

Unit tests with mocks:

- Verify controllers/services invoke only the template injected for the role.
- Verify validation/authorization runs before constructing a DN or modifying attributes.
- Do not prove the LDAP server enforces ACLs properly.

Integration tests against a test LDAP server:

- Bind as `svc-people-reader` itself, not admin.
- Test allowed searches, forbidden Modify, forbidden Delete, and blocked access to out-of-scope subtrees.
- Bind as `svc-profile-editor`, verify editing `mail` succeeds while editing `member`/`userPassword` fails.
- Verify ACLs still work after secret rotation and across multiple running app instances.

### 11.3. Integration Test Example: Reader Denied Write

Suppose Spring Test injects `readerLdapTemplate` and `editorLdapTemplate` as in Section 7, and the test directory contains `uid=linh`. This test reads before and after to verify the rejected operation does not alter `mail`:

```java
package com.example.directory;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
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
class DirectoryLeastPrivilegeIT {

    @Autowired
    @Qualifier("readerLdapTemplate")
    private LdapTemplate reader;

    @Autowired
    @Qualifier("editorLdapTemplate")
    private LdapTemplate editor;

    private final Name userDn =
        LdapNameBuilder.newInstance("ou=people")
            .add("uid", "linh")
            .build();

    @Test
    void readerCannotReplaceMail() {
        String before = reader.lookup(userDn,
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("mail").get()
        );

        ModificationItem change = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", "forbidden@example.org")
        );

        assertThatThrownBy(() ->
            reader.modifyAttributes(
                userDn, new ModificationItem[] {change}
            )
        ).isInstanceOf(NoPermissionException.class);

        String after = reader.lookup(userDn,
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("mail").get()
        );
        assertThat(after).isEqualTo(before);
    }
}
```

This example assumes the LDAP provider/Spring LDAP maps permission errors to `org.springframework.ldap.NoPermissionException`. Some servers may return another exception type or hide data; adjust assertions to match your actual directory's contract. Tests run against a **dedicated directory with seeded data and real ACLs**—never use production accounts to actively attempt unauthorized writes against live entries.

When a test environment shares data with concurrent updates, before/after values may change due to other actors; use dedicated fixtures or design test isolation.

### 11.4. Verifying with `ldapsearch` and `ldapmodify`

Command to read test LDAP as the reader identity, entering the password via prompt:

```bash
ldapsearch -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "uid=svc-people-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  "(uid=linh)" dn uid cn sn mail
```

For a **negative test** of write permissions, prepare an LDIF modifying only a test entry and run it with the reader account in an isolated environment:

```ldif
dn: uid=lab-user,ou=people,dc=example,dc=org
changetype: modify
replace: mail
mail: forbidden-change@example.org
```

```bash
ldapmodify -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "uid=svc-people-reader,ou=service-accounts,dc=example,dc=org" -W \
  -f forbidden-change.ldif
```

The LDAP server is expected to **reject** the operation, and a subsequent `ldapsearch` confirms `lab-user`'s `mail` remained unchanged. If the modify succeeds, that is an **ACL vulnerability** to fix on the server, not a successful test. Never run this command in production; it is an active test attempting a forbidden operation.

## 12. Distinguishing Permission Errors, Data Errors, and Service Errors

LDAP has many result codes; not every error requires granting more privileges to a service account.

| Symptom | Likely cause | Diagnostic direction |
| --- | --- | --- |
| `insufficientAccessRights` / result code 50 | ACL does not permit the target operation. | Compare against the permission matrix; add only the required privilege if business-valid. |
| `noSuchObject` / code 32 | Wrong/non-existent DN **or server hiding info**. | Check base DN, OU, entry, and ACLs using an authorized test account. |
| Search returns `[]` | No matching entry, wrong filter, **or missing search permission**. | Compare query under an appropriately privileged principal on the test directory. |
| Missing `mail` in result | Attribute has no value **or is hidden by ACL**. | Check actual attribute values and read permissions on the test server. |
| `invalidCredentials` / code 49 | Wrong bind DN/secret, locked/expired account. | Check secret lifecycle; do not confuse with write permission. |
| `objectClassViolation` / code 65 | Modified entry violates schema. | Check required attributes, `objectClass`, and syntax. |
| `attributeOrValueExists` / code 20 | Adding a value that already exists. | Make business logic idempotent; do not escalate permissions. |
| `unavailable` / code 52 or communication error | Server/network unavailable. | Check TLS, DNS, timeouts, endpoints, health. |

Spring LDAP usually wraps JNDI checked `javax.naming.NamingException`s into runtime exceptions such as `org.springframework.ldap.NoPermissionException` and `org.springframework.ldap.CommunicationException`. When building APIs, never forward raw LDAP messages or sensitive DNs directly into HTTP responses. A **service account** bind failure is a backend incident, not automatically an end-user HTTP `401`.

If a lookup endpoint returns `404` for every empty result, the application may accidentally mask ACL errors; add health checks and integration tests with the real principal to detect them.

## 13. Operations, Auditing, and Periodic Permission Review

### 13.1. Logging Audit Trails at the Right Source

The LDAP server may only see `svc-profile-editor` modifying `mail`. To know **which HTTP user** requested the edit, the application needs business-layer auditing:

```text
requestId=41ab2
actor=employee-847
operation=UPDATE_CONTACT_EMAIL
targetCategory=employee-profile
ldapPrincipal=svc-profile-editor
result=SUCCESS
```

Do not write full old/new email addresses, passwords, secrets, or DNs containing personal data into general-access logs. For forensic needs, organizations can use an access-controlled audit store with clear retention limits, correlating with directory logs via permitted fields like request ID, timestamp, and target category.

### 13.2. Detecting Overly Broad Permissions

Monitor for:

- Rejected Modify/Delete operations from accounts meant to be read-only.
- Queries against OUs an account has no business accessing.
- Sudden spikes in searched entries or requested attributes.
- Repeated bind failures, which may indicate unsynchronized rotated credentials or abnormal activity.
- Writes to `member` of sensitive groups or changes to `userPassword` from accounts without that function.
- Accounts with no remaining owner or active application that still retain permissions or valid secrets.

### 13.3. Provisioning and Revocation Lifecycle

| Stage | Action |
| --- | --- |
| Feature design | Document use case, subtree, attributes, operations, and owner. |
| Pre-deployment | Provision principal, set least-privilege ACLs, create secret securely. |
| Testing | Run allow **and** deny tests using the exact bind identity. |
| Feature changes | Review only the newly required permissions; never widen wildcards out of habit. |
| Periodic review | Reconcile granted privileges against active applications and owners. |
| Incident / secret leak | Revoke/rotate credentials, review audit trails and modified data state. |
| Service retirement | Revoke ACLs and disable/delete the account per organizational policy. |

If admin/break-glass accounts exist, manage them separately with approvals, auditing, and time bounds; never configure them as default accounts for everyday applications.

## 14. Common Mistakes

| Wrong practice | Why it is risky | Better practice |
| --- | --- | --- |
| Using `cn=admin` for every `LdapRepository`. | An application bug can impact the entire directory. | Create dedicated principals scoped by use case/OU/attribute. |
| Believing `getReadOnlyContext()` is an ACL. | Does not prove the server rejects Modify. | Verify with negative integration tests under the real principal. |
| Limiting only the DTO without limiting bind permissions. | Other code paths can read/write sensitive attributes. | Server ACLs + DTO allowlist + Spring Security. |
| Granting `write` on all of `ou=groups` just to add users to `developers`. | Could modify admin groups. | Grant only the specific group/attribute needed and constrain operations in the service. |
| Assuming an empty search means the entry does not exist. | ACLs can hide entries or fields. | Check search/compare/read ACLs and data on a test directory. |
| Upgrading an account to admin when facing permission errors. | Masks design flaws and expands attack surface. | Identify the exact search/read/write permission needed. |
| Sending bind passwords over plaintext `ldap://`. | Easily exposed in transit. | LDAPS/StartTLS and certificate validation. |
| Logging all connection properties on startup. | Can leak credentials from environment/secret stores. | Mask/redact and log only necessary metadata. |
| Using a single `LdapTemplate` bean for every task. | Hard to separate privileges and audit trails. | Separate contexts/services or processes by privilege level. |
| Testing only allowed cases. | Overly permissive ACLs can still "pass." | Add tests for forbidden operations and post-command state. |
| Annotating `@Transactional` assuming all LDAP operations roll back. | No default ACID across multiple requests or LDAP+SQL. | Design compensation or scope updates according to server capabilities. |

## 15. Practice Exercises

1. Design a permission matrix for an application that only searches users by `uid` and returns `cn`/`mail`. Explicitly state which attributes and operations must **not** be granted.
2. A service updates users' `mail` in `ou=people`. Propose the service account DN, subtree scope, minimum read permissions needed to locate entries, and exact write permissions.
3. Why is an account allowed to edit `member` of **all** groups more dangerous than one limited to `cn=developers`? Describe a privilege escalation scenario.
4. Configure `readerLdapTemplate` and `editorLdapTemplate` with two `ContextSource` beans; explain why a repository will not automatically switch principals based on method names.
5. Write an integration test using the reader account to attempt updating `mail` and verify the server rejects it. Then add negative tests for editing `userPassword` and accessing `ou=service-accounts`.
6. Searching `(uid=linh)` returns an empty list with the reader account, yet an admin test sees the entry exists. List how to inspect search base, filter, `objectClass`, and ACLs without rushing to escalate permissions.
7. A backend shares an admin principal for both lookup and group editing. Propose a step-by-step plan to separate accounts and rotate secrets without disrupting read-only APIs.
8. Explain why `@PreAuthorize` is only one defense layer and LDAP ACLs are still needed; propose how to record audit logs correlating HTTP users with service principals.

### Acceptance Checklist

- [ ] Every service account has a clear owner and use case.
- [ ] Permissions are restricted by DN/subtree, operation, and attribute.
- [ ] No admin account is used by default for normal queries.
- [ ] API user permissions and LDAP bind permissions are kept distinct.
- [ ] Connections use LDAPS/StartTLS with certificate verification.
- [ ] Secrets come from managed channels, never hard-coded or logged.
- [ ] Repositories/`LdapTemplate` use the properly privileged `ContextSource`.
- [ ] **Both allowed and denied cases** are tested against a test LDAP server.
- [ ] The system distinguishes ACL errors from DN, schema, auth, and network errors.
- [ ] Credential rotation, auditing, and permission revocation plans exist.

## 16. References

- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, configuration, and working with directories.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories, ODM, queries, and CRUD.
- [Spring Security Reference — Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html): HTTP/method-level authorization.
- [Spring Boot Reference — LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html): connection configuration and Spring LDAP auto-configuration.
- [OpenLDAP Administrator's Guide — Access Control](https://www.openldap.org/doc/admin24/access-control.html): `olcAccess` model, target/subject scopes, and access levels.
- [Microsoft Learn — Active Directory Security](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/): managing object permissions, OUs, and service identities in Active Directory.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search, Bind, Modify, result codes, and authorization errors.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DNs, entries, attributes, `objectClass`, and schemas.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): security requirements for LDAP authentication.
- [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515): safe filter construction and escaping.
