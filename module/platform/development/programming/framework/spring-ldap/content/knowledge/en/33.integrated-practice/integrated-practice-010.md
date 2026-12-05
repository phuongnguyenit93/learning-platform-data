# Complete Profile: DIT Modeling, Queries, Security, Testing, and Operations with Spring LDAP

An application that can connect to LDAP and find one account is not yet ready for production. To build a real-world solution, we must design the **Directory Information Tree (DIT)**, choose schemas and identifiers, write safe queries, enforce access controls, protect passwords and transport connections, test failure modes, and prepare observability and recovery procedures.

This capstone integrated practice lab weaves the concepts of the **SPRING_LDAP** module into an end-to-end deployment profile. The scenario is building an **employee directory service** with Spring Boot and Spring LDAP: the backend looks up employees by `uid`, displays permitted fields, verifies logins via LDAP when required, resolves group memberships for authorization, and supports policy-governed attribute updates.

This is a **hypothetical learning environment**, not a drop-in configuration for every LDAP server. Details depending on OpenLDAP, Active Directory, ACLs, schemas, StartTLS, transactions, and connection pooling must be verified against your target product and version.

## 1. Objectives and Completion Criteria

After completing this lesson, you will be able to:

1. Propose a DIT partitioning users, groups, and technical accounts, and explain how base DNs, RDNs, and search scopes are chosen.
2. Design mappings between LDAP entries and Java domain objects without exposing sensitive attributes.
3. Use `LdapQueryBuilder`, `LdapTemplate`, and `ContextMapper` to query, read, and update entries within authorized boundaries.
4. Distinguish service bind, user bind, authentication, and authorization; enforce permissions with both LDAP ACLs and Spring Security.
5. Configure LDAPS or StartTLS with CA, certificate chain, and hostname verification; manage secrets, timeouts, and pooling.
6. Author a test plan covering unit tests, integration tests, security tests, and failure tests to verify both normal and error paths.
7. Establish a runbook for deployment, monitoring, certificate rotation, incident response, backup/restore, and rollback.

**Passing criteria:** a justified DIT/schema design; queries returning only required attributes; zero LDAP filter injection; least-privilege accounts; no plaintext password transport; tests catching duplicate identifiers and TLS/ACL failures; and an operational plan when LDAP is unavailable.

## 2. System Context and Reference Architecture

Employees sign in through an internal portal. Capabilities:

- **Lookup:** search employees by `uid` or email, viewing names and approved directory fields.
- **Authentication:** verify user passwords via LDAP user bind without fetching password hashes to the backend.
- **Authorization:** only callers with the `DIRECTORY_READ` authority may call the lookup API; updates require separate permissions and business rules.
- **Profile management:** authorized operators may update `telephoneNumber` or `description` on approved entries.
- **Operations:** when LDAP is slow, TLS fails, an account is locked, or servers fail over, the application produces logs, metrics, alerts, and safe fallback behavior.

### 2.1. Component Flow

~~~mermaid
flowchart LR
    U["User"] -->|"HTTPS"| API["Spring Security + REST API"]
    API --> SVC["Directory Service"]
    SVC --> REPO["Repository using LdapTemplate"]
    REPO -->|"LDAPS / StartTLS"| LDAP["LDAP server / cluster"]
    API --> AUTH["LDAP Authentication Provider"]
    AUTH -->|"User bind over TLS"| LDAP
    LDAP --> DIT["DIT: people / groups / system"]
    SVC --> OBS["Logs, metrics, tracing"]
    AUTH --> OBS
~~~

**Separation of responsibilities:**

| Layer | Responsibility | Must Not Do |
|---|---|---|
| Controller/API | Validate inputs, return DTOs, map HTTP statuses | Concatenate LDAP filters from requests; return raw LDAP contexts |
| Spring Security | Authenticate requests and verify authorities/resource permissions | Treat merely finding a DN as being logged in |
| Directory service | Business rules, uniqueness, visible/editable field rules | Skip permission checks just because the service account can read LDAP |
| Spring LDAP repository | Build queries, map entries, execute scoped LDAP operations | Grant HTTP permissions or manage web sessions |
| LDAP server | Store DIT/schema, execute binds, ACLs, searches, and entry modifications | Encode full application-wide business policies |
| Operations/PKI | TLS, secrets, backups, alerts, capacity, and incident response | Disable certificate validation to troubleshoot incidents |

## 3. Designing the Directory Information Tree (DIT)

A DIT is a tree of entries; each entry has a unique **Distinguished Name (DN)** within the tree. A DN consists of Relative Distinguished Name (RDN) components, such as `uid=lan`, `ou=people`, and `dc=example`.

### 3.1. Proposed DIT

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=minh
│   └── ou=contractors
│       └── uid=ngoc
├── ou=groups
│   ├── cn=directory-readers
│   └── cn=directory-editors
└── ou=system
    ├── cn=svc-directory-read
    └── cn=svc-directory-write
~~~

Example full DNs:

~~~text
uid=lan,ou=people,dc=example,dc=org
uid=ngoc,ou=contractors,ou=people,dc=example,dc=org
cn=directory-readers,ou=groups,dc=example,dc=org
cn=svc-directory-read,ou=system,dc=example,dc=org
~~~

Rationale for splitting branches:

| Branch | Purpose | Recommended Permissions |
|---|---|---|
| `ou=people` | Employee and contractor entries | Read service searches/reads only required attributes |
| `ou=groups` | Groups used for application authorization | Group lookup reads only relevant memberships |
| `ou=system` | Technical accounts, internal config | Never expose credentials or management to regular users |
| `ou=contractors,ou=people` | Partition for contractor users | Can apply separate ACLs/search scopes per policy |

**Base DN is not bind DN.** `dc=example,dc=org` is the query root; `cn=svc-directory-read,ou=system,dc=example,dc=org` is the connection identity. Changing the base DN does not switch the account or its permissions.

### 3.2. Choosing a Stable Identifier

The example uses `uid` as the RDN for learning convenience, but in production you must determine:

- Is `uid` unique across the entire people subtree, including nested OUs?
- Can usernames change when an employee changes names or merges accounts?
- If an entry moves to another OU, its DN changes; does the application rely on the DN as a long-lived data key?
- Is a directory-managed immutable ID attribute more appropriate (such as `entryUUID` in some implementations or `objectGUID` in Active Directory)?
- Across multi-domain LDAP or AD, `userPrincipalName`/`sAMAccountName` have distinct uniqueness and search rules.

**Do not assume DN is an immutable key.** A DN depends on entry placement and changes on rename/move. For business data needing stable references, pick a durable identifier provided by the target system and manage synchronization across changes.

### 3.3. Schema and Attributes

Example employee profile under the `inetOrgPerson` schema:

| Attribute | Meaning | Domain Requirement | Security Note |
|---|---|---|---|
| `uid` | Account name | Required for lookup | Use as an identifier only after checking uniqueness |
| `cn` | Display name | Required | May contain Unicode |
| `sn` | Surname | Required by inherited `person` schema | Do not equate with full name |
| `mail` | Email | Optional | May be multi-valued and non-unique |
| `telephoneNumber` | Phone number | Optional | May be personal data; evaluate read permissions |
| `description` | Business notes | Optional | Must not contain secrets/passwords |
| `userPassword` | Credential attribute in some schemas | Never pull into domain object | Do not grant read access for normal lookups |

Sample LDIF for the lab:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Tran
sn: Tran
mail: lan@example.org
description: active-directory-demo

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Minh Le
sn: Le
~~~

This LDIF is a **minimal sample dataset**. Learners must pre-create root OUs, groups, accounts, and fixtures using authorized admin tools in the test environment—never copy from production. If your directory schema or ACLs do not support an attribute, adjust the data to match server policy instead of disabling schema checking.

### 3.4. Groups and Membership

The sample group uses `groupOfNames` with `member` holding member DNs:

~~~ldif
dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: cn=directory-readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: directory-readers
member: uid=lan,ou=people,dc=example,dc=org
~~~

`groupOfNames` requires at least one `member` under the standard schema, so the example includes a concrete member. Other directories may use `groupOfUniqueNames`/`uniqueMember`, `memberOf`, or nested groups; never assume this structure fits every server.

## 4. Java Data Contracts and Mapping Rules

Define an immutable domain object covering only the data actually needed:

~~~java
// DirectoryUser.java — Java 17+
public record DirectoryUser(
        String relativeDn,
        String uid,
        String fullName,
        String email,
        String phone
) {}
~~~

`relativeDn` is the DN within the `ContextSource` context; the application should not expose it on public APIs without a business reason. This domain object serves lookups and is **not automatically a writable entity**.

DTO for HTTP APIs:

~~~java
// DirectoryUserView.java
public record DirectoryUserView(
        String uid,
        String fullName,
        String email
) {
    public static DirectoryUserView from(DirectoryUser user) {
        return new DirectoryUserView(
                user.uid(), user.fullName(), user.email());
    }
}
~~~

To prevent data leakage:

- Read only the attributes the application uses.
- Map missing `mail` or `telephoneNumber` to `null`/optional per contract; never invent placeholder values.
- For multi-valued attributes, define collection types and explicit selection rules instead of arbitrarily taking the first value.
- Exclude `userPassword`, binary attributes, or unnecessary internal metadata from DTOs.
- Validate data so an attribute that happens to look like a role name never automatically grants an authority/role.

## 5. Spring LDAP Connectivity and Transport Protection

### 5.1. Dependencies and Configuration

Maven example for a Spring Boot project:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-ldap</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Select compatible versions through Spring Boot dependency management. The snippet lists only task-specific dependencies; real REST applications also need the Web starter and appropriate security test libraries.

~~~yaml
# application.yml — runtime values loaded from environment/secret manager
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.lab.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Environment variables for the lab environment:

~~~text
LDAP_URL=ldaps://ldap.lab.example.org:636
LDAP_BIND_DN=cn=svc-directory-read,ou=system,dc=example,dc=org
LDAP_BIND_PASSWORD=(secret supplied by secret manager)
~~~

Spring Boot can create `LdapContextSource` and `LdapTemplate` from `spring.ldap` properties when dependencies and auto-configuration apply. If the application declares its own `ContextSource`, ensure it configures the same URL, base, TLS, timeouts, and intended bind identity.

### 5.2. LDAPS, StartTLS, and Truststore

Two options:

| Option | Form | Security Requirement |
|---|---|---|
| **LDAPS** | `ldaps://...:636` | TLS handshake and CA/hostname verification before binding |
| **StartTLS** | `ldap://...:389`, then StartTLS | TLS upgrade and verification **before transmitting credentials** |

For LDAPS, the JVM uses an approved truststore/JSSE configuration. Lab launch example:

~~~bash
java \
  -Djavax.net.ssl.trustStore=/secure/ldap-truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -jar directory-app.jar
~~~

The truststore must contain the CA supplied by PKI administration, and the server certificate must include a valid SAN for the hostname the app connects to. Never use an "accept-all" trust manager, never disable hostname verification, and never fall back to plaintext when TLS fails. For StartTLS, configure `ContextSource`/JNDI to require the upgrade unconditionally; simply specifying `ldap://` does not enable TLS.

**HTTPS from browser to backend does not replace TLS from backend to LDAP.** Both hops carry data that must be protected.

## 6. Spring LDAP Queries: Safe User Lookup

### 6.1. Four Decisions Before Querying

| Decision | Lab Value | Rationale |
|---|---|---|
| Search base | `ou=people` relative to `dc=example,dc=org` | Avoids scanning the entire directory |
| Scope | `SUBTREE` | Finds employees in nested OUs as well |
| Filter | `(&(objectClass=inetOrgPerson)(uid=lan))` | Matches user entries by schema and uid |
| Projection | `uid`, `cn`, `mail`, `telephoneNumber` | Avoids fetching unneeded attributes |

**Never concatenate usernames into filter strings.** Use the query builder to escape special characters under LDAP filter rules. DNs follow different escaping rules from filters; when constructing DNs from inputs, use `LdapNameBuilder` or JNDI `LdapName`/`Rdn`.

### 6.2. Lookup Repository and Mapping

~~~java
import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Repository;

@Repository
public class DirectoryUserRepository {
    private final LdapTemplate ldapTemplate;

    private static final ContextMapper<DirectoryUser> USER_MAPPER =
            context -> {
                DirContextOperations entry =
                        (DirContextOperations) context;

                String uid = entry.getStringAttribute("uid");
                String cn = entry.getStringAttribute("cn");
                if (uid == null || cn == null) {
                    throw new IllegalStateException(
                        "LDAP entry missing required uid or cn");
                }

                return new DirectoryUser(
                        entry.getDn().toString(),
                        uid,
                        cn,
                        entry.getStringAttribute("mail"),
                        entry.getStringAttribute("telephoneNumber")
                );
            };

    public DirectoryUserRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryUser> searchByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail", "telephoneNumber")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(query, USER_MAPPER);
    }
}
~~~

**Technical notes:**

1. `.where(...).is(uid)` treats `uid` as a literal equality value. Inputs containing `*` cannot turn into a wildcard presence filter `(uid=*)`.
2. `attributes(...)` trims returned data; attributes in the filter still require search/evaluation rights under LDAP ACLs.
3. `ContextMapper` uses `DirContextOperations` to read attributes and the DN. With `spring.ldap.base` set, `getDn()` is normally relative to the context base; verify when an absolute DN is needed.
4. `search(...)` returns a list. **Never assume only one entry exists** if the schema or OU layout does not enforce uniqueness.
5. Connection, TLS, permission, or schema errors must never be converted into an empty list, as doing so hides operational failures.

### 6.3. Service Enforcing Unambiguous Identity

~~~java
import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class DirectoryUserService {
    private final DirectoryUserRepository repository;

    public DirectoryUserService(DirectoryUserRepository repository) {
        this.repository = repository;
    }

    public Optional<DirectoryUser> findByUid(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 128) {
            return Optional.empty();
        }

        List<DirectoryUser> matches = repository.searchByUid(uid);
        if (matches.size() > 1) {
            throw new IllegalStateException(
                    "Ambiguous LDAP uid within search base");
        }
        return matches.stream().findFirst();
    }
}
~~~

Distinguish three postconditions: `0` results → not found; `1` result → valid mapping; `>1` results → ambiguous identity and **refuse to pick the first element**. The 128-character bound is an illustrative application policy, not a universal LDAP limit.

### 6.4. Group Lookup and Domain Authorization

With `groupOfNames`, group `cn=directory-readers` stores each user's **full DN** in `member`. A safe workflow:

1. Authenticate the user properly or obtain a principal from an already-authenticated session.
2. Resolve the entry and its corresponding DN from a trusted source.
3. Search approved groups under `ou=groups` using an equality filter on `member`.
4. Map **approved groups** to application authorities such as `DIRECTORY_READ` via a configured allowlist.
5. At each API, verify caller permissions and resource constraints.

LDAP schemas may use `memberOf`, `uniqueMember`, nested groups, or other AD mechanisms. Group lookups require matching ACLs and may return empty due to missing permissions rather than non-membership. **Never grant authorities when group lookup fails.**

## 7. Authentication, Authorization, and ACLs

### 7.1. Two Distinct Bind Identities

~~~mermaid
sequenceDiagram
    actor U as User
    participant App as Spring application
    participant L as LDAP server
    U->>App: Username and password over HTTPS
    App->>L: Service bind over TLS
    L-->>App: Service identity authenticated
    App->>L: Search user DN with safe filter
    L-->>App: User's DN
    App->>L: User bind with DN and password
    alt LDAP accepts credentials
        L-->>App: User bind succeeded
        App->>L: Look up groups under granted permissions
        L-->>App: Membership
        App->>App: Map authorities and check policy
        App-->>U: Create application session if permitted
    else LDAP rejects
        L-->>App: Authentication failure
        App-->>U: Login failed
    end
~~~

The service bind proves the backend is permitted by LDAP to perform lookups; the user bind is where the server verifies the end user's password. `LdapTemplate.authenticate(...)` supports DN-lookup-then-bind authentication, while Spring Security LDAP integrates with `AuthenticationManager`, `SecurityContext`, and authorities.

### 7.2. Sample Credential Verification Code

~~~java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryCredentialVerifier {
    private final LdapTemplate ldapTemplate;

    public DirectoryCredentialVerifier(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean verify(String uid, String password) {
        if (uid == null || uid.isBlank()
                || uid.length() > 128
                || password == null || password.isEmpty()) {
            return false;
        }
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.authenticate(query, password);
    }
}
~~~

This snippet **only demonstrates credential verification**. It does not create sessions or JWTs, map authorities, enforce full unique-identifier policies, or grant API access. For production HTTP logins, integrate Spring Security LDAP or a thoroughly tested authentication provider instead of flipping a `loggedIn=true` flag in a controller.

### 7.3. Permission Matrix

| Identity | Search User | Read mail/phone | Modify Profile | Delete User | Modify ACL/Schema |
|---|---|---|---|---|---|
| `svc-directory-read` | Allowed within granted OU | Approved attributes only | No | No | No |
| `svc-directory-write` | Limited by business scope | Limited | Approved attributes and entries only | No by default | No |
| End user | Per server policy | Per server ACL | Per ACL and backend policy | No by default | No |
| Operations admin | Per assigned duty | Per assigned duty | Per assigned duty | Per assigned duty | Authorized personnel only |

LDAP ACLs enforce operations based on the **actual connection identity**. When the backend binds with a broad-read service account, an HTTP user does not automatically gain permission to read every profile. The backend must enforce authorization before invoking the service account, especially on endpoints accepting client-chosen resource IDs.

Never use password comparisons or read `userPassword` to "bypass" user binding. Servers may store hashes and enforce lockout/expiration policies, making server-managed user bind the standard pattern for LDAP authentication.

## 8. Safe Entry Write Operations

Real applications may need to update a user's phone number. To avoid mixing write privileges into read-only services, use a **dedicated write account** and repository, or an explicitly authorized execution path per organizational design.

### 8.1. Building the DN and Updating One Attribute

The example below targets a test setup where users live directly under `ou=people` and the repository receives an `LdapTemplate` backed by a dedicated **write-specific `ContextSource`**:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class DirectoryUserWriteRepository {
    private final LdapTemplate writeLdapTemplate;

    public DirectoryUserWriteRepository(LdapTemplate writeLdapTemplate) {
        this.writeLdapTemplate = writeLdapTemplate;
    }

    public void updatePhone(String uid, String phone) {
        if (uid == null || uid.isBlank()
                || phone == null || phone.isBlank()) {
            throw new IllegalArgumentException("Invalid update input");
        }

        // Example is valid only when DNs strictly follow the uid=<uid>,ou=people pattern.
        Name relativeDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", uid)
                .build();

        ModificationItem item = new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("telephoneNumber", phone)
        );
        writeLdapTemplate.modifyAttributes(
                relativeDn, new ModificationItem[] {item});
    }
}
~~~

**Do not reuse this fixed DN pattern in systems with multiple OUs or DNs not directly derivable from `uid`.** In those cases, look up the real entry, take its verified DN from the directory, and enforce permission and concurrency checks. `LdapNameBuilder` escapes DN components, but it does not replace input validation or authorization.

The service layer must verify **whether the caller is allowed to edit this specific entry and the `telephoneNumber` attribute** before invoking the write repository. Write paths require race-condition handling, auditing, and confirmation flows; never map arbitrary client JSON straight into LDAP `ModificationItem`s for arbitrary attributes.

### 8.2. Add and Delete

`LdapTemplate.bind(dn, null, attributes)` **creates an LDAP entry**; `LdapTemplate.unbind(dn)` **deletes an entry**. The word `bind` in entry-creation APIs is completely distinct from an **LDAP Bind Request** used to authenticate a connection.

Create/delete workflows must constrain OUs, validate schemas, enforce uniqueness, check child entries, and respect ACLs. In production, deletion may require approval workflows, account locking, or soft-disable markers before permanent removal.

### 8.3. Transactions and Handling Partial Failure States

LDAP Add/Modify/Delete operations are separate requests; a sequence of multiple requests **does not roll back atomically** if a later Java call fails. Spring LDAP offers compensating transaction support in compatible setups/versions, yet compensation is not an atomic server transaction and can itself fail.

If a create-user → add-to-group → update-profile workflow fails mid-way, you need:

1. An operation ID and expected postconditions for each step.
2. A way to verify whether an entry was already created/modified after a network timeout.
3. Controlled compensating actions scoped strictly to workflow-owned data.
4. Post-failure reconciliation rather than blind retries that might overwrite or delete the wrong data.
5. Audit trails rich enough for operators to resolve half-finished states.

Never assume JDBC/JPA `@Transactional` rolls back LDAP changes.

## 9. Multi-Layered Test Design

### 9.1. Test Data and Environment

Stand up a test or staging LDAP with:

- User `uid=lan` with `cn`, `sn`, `mail`; user `uid=minh` without email.
- A user under `ou=contractors,ou=people` to test `SUBTREE`.
- Group `directory-readers` with proper DN membership.
- Read-only and write test accounts with scoped ACLs.
- LDAPS/StartTLS endpoint with a trusted test CA.
- **Dedicated** test entries and passwords; never use production user data.

### 9.2. Integration Test: End-to-End Lookup

Spring Boot/JUnit 5 example; runs only when enabled by environment variable:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("ldap-it")
@EnabledIfEnvironmentVariable(
        named = "RUN_LDAP_IT", matches = "true"
)
class DirectoryLookupIntegrationTest {
    @Autowired
    private DirectoryUserService service;

    @Test
    void mapsSingleUser() {
        DirectoryUser user = service.findByUid("lan").orElseThrow();
        assertThat(user.uid()).isEqualTo("lan");
        assertThat(user.fullName()).isEqualTo("Lan Tran");
        assertThat(user.email()).isEqualTo("lan@example.org");
        assertThat(user.relativeDn()).contains("uid=lan");
    }

    @Test
    void keepsOptionalEmailNull() {
        DirectoryUser user = service.findByUid("minh").orElseThrow();
        assertThat(user.email()).isNull();
    }

    @Test
    void doesNotExpandWildcardInput() {
        assertThat(service.findByUid("*")).isEmpty();
    }
}
~~~

The `*` test assumes the test directory has no entry with literal `uid=*`; its goal is verifying the filter does not expand into `uid=*`. On another schema/dataset, assertions should reflect valid literal matching rather than confusing it with wildcards.

### 9.3. Mandatory Test Matrix

| Category | Scenario | Expected Result |
|---|---|---|
| DIT | Search under `ou=people` | Returns only entries within configured scope |
| DIT | User in child OU | `SUBTREE` finds user; `ONELEVEL` excludes deeper levels |
| Schema | User missing `mail` | Domain object remains valid, `email=null` |
| Schema | User missing required attribute | Clear data error |
| Filter | `uid=*` or input with parentheses | Escaped as literal; filter structure unchanged |
| Filter | Non-existent user | Intentionally returns empty result |
| Uniqueness | Two entries with different DNs sharing `uid` | Reports ambiguous identity; refuses picking first element |
| Security | Service bind with wrong password | No valid connection/search |
| Security | User bind with wrong/empty password | No login session created |
| Security | Valid user bind lacking authority | Protected endpoint denies access |
| ACL | Read account attempts modify | Server rejects |
| ACL | Write account attempts editing out-of-scope attribute | Server rejects |
| TLS | Untrusted CA or mismatched SAN | Handshake fails; no credentials sent |
| Operations | LDAP timeout / unavailable | Distinct infrastructure error, never mistaken for user not found |
| Operations | Node failover / cert rotation | New connections verify TLS and search accurately |
| Writes | Modify succeeds | Readback verifies updated value |
| Writes | Modify rejected | Never reports success; readback keeps prior valid state |
| Writes | Timeout after Delete | Reconcile state instead of blind retry |

### 9.4. Three Non-Interchangeable Test Types

- **Unit tests:** mock repositories to verify input validation, uniqueness handling, mapping, and policies without an LDAP server.
- **LDAP integration tests:** use a test directory with real schemas and ACLs to test `ContextSource`, queries, entry mapping, binds, TLS, and writes.
- **HTTP authorization tests:** with Spring Security, verify 401/403 responses and resource checks. `@WithMockUser` tests authorization rules but **does not prove real LDAP binds or group lookups work**.

When testing TLS, include negative cases proving the app **rejects untrusted certificates**. A passing search test proves nothing if certificate verification was accidentally disabled.

## 10. Performance, Query Limits, and Pooling

### 10.1. Search Base, Scope, and Indexes

In a directory with millions of entries:

1. Restrict base/scope per business need; use `SUBTREE` only when child OUs are genuinely required.
2. Run equality lookups on server-indexed attributes and measure real timings; exact indexes are configured by the directory administrator.
3. Request only required attributes rather than fetching everything.
4. Apply size limits, time limits, server result limits, and paging for large lists; for single-identity lookups, ensure duplicates are still detected.
5. Measure p50/p95/p99 latency across search, bind, group lookup, and TLS handshakes; separate connection timeouts from LDAP operation timeouts.

**Never pick `countLimit(1)` for uniqueness-critical lookups**, as capped results hide duplicate entries. When using paging or query limits, explicitly handle `sizeLimitExceeded` and incomplete results.

### 10.2. Connections/Contexts and Pooling

Pooling cuts connection setup cost but complicates identity management:

- Separate service contexts from user-bound contexts; never pool connections bound under different end users together.
- Verify pooling supports your TLS mode, especially StartTLS.
- Configure timeouts and eviction of broken/stale connections after LDAP node restarts or failovers.
- During certificate or CA rotation, verify **new connections** alongside requests using existing pooled connections.
- Cap connection counts and concurrency so scaling out application replicas does not overload the LDAP server.

Never enable or tune pooling purely for throughput while ignoring security context isolation, reconnect behavior, or operational policies.

## 11. Observability, Troubleshooting, and Error Classification

### 11.1. Recommended Metrics and Logs

| Signal | Meaning | Action on Anomaly |
|---|---|---|
| `ldap_connect_duration` / handshake latency | Latency to open a secure connection | Check DNS, network, nodes, or TLS |
| `ldap_search_duration` | Query latency | Check indexes, base, scope, server load |
| `ldap_bind_failures` | Service account or user bind errors | Classify without logging credentials |
| `ldap_tls_failures` | Certificate/CA/hostname or TLS handshake issues | Check PKI/truststore and nodes |
| `ldap_access_denied` | ACL forbids operation | Review least-privilege rights and recent policy changes |
| `ldap_pool_active` / `idle` | Pool utilization | Check pool exhaustion, leaks, stale connections |
| `ldap_timeouts` | LDAP failed to respond in time | Check server/network, retry/backoff policies |
| Certificate days-to-expiry | Certificate nearing expiration | Schedule rotation before outage |

These are **suggested metric names**, not metrics automatically emitted under these exact names by Spring LDAP. Use Micrometer/Actuator or a custom instrumentation layer to record duration, outcome, and error categories without storing secrets.

Minimal technical logs should include: correlation ID, operation name (`search`/`bind`/`modify`), endpoint or cluster ID, error category, duration, and redacted DNs when needed. Never log passwords, tokens, password hashes, or full sensitive entries.

### 11.2. Decision Tree When an LDAP Request Fails

~~~mermaid
flowchart TD
    A["LDAP request failed"] --> B{"Valid TLS connection?"}
    B -->|No| C["Check DNS, route, cert, CA, SAN, TLS version"]
    B -->|Yes| D{"Valid service bind?"}
    D -->|No| E["Check service DN, secret, and account status"]
    D -->|Yes| F{"Did search return expected data?"}
    F -->|No| G["Check base, scope, filter, schema, ACLs, and indexes"]
    F -->|Yes| H{"Auth/authorization or write failure?"}
    H -->|Yes| I["Check user bind, group mapping, ACLs, modify, and business policy"]
    H -->|No| J["Check metrics, pool, timeouts, and returned status"]
~~~

| Common Error | Where to Investigate First |
|---|---|
| `PKIX path building failed` | JVM truststore and certificate chain |
| `No subject alternative DNS name matching` | SAN vs. hostname in LDAP URL |
| `invalidCredentials (49)` | Credentials of the identity attempting to bind |
| `insufficientAccessRights (50)` | Entry/attribute ACLs and bind DN |
| `noSuchObject (32)` | Base DN, entry DN, or directory branch |
| `sizeLimitExceeded` | Query scope, server/client limits, or overly broad query |
| Timeouts / dropped connections | Network, nodes, pool, server load, and retry policy |

For login errors, external responses should avoid revealing whether a username exists. Internally, logs must separate **credential errors** from **infrastructure/TLS errors**; a blanket `catch (Exception) { return false; }` hides critical incidents.

## 12. Deployment and Operations Runbook

### 12.1. Pre-Deployment

1. **Verify DIT/schema:** base DN, OUs, attributes, group types, uniqueness, test fixtures, and nested group layout if applicable.
2. **Audit ACLs:** read-only and write accounts hold strictly minimal privileges; test forbidden operations and confirm fail-closed behavior.
3. **Verify TLS:** valid CA and SAN; accurate app truststore; invalid certificates must fail.
4. **Provision secrets:** separate accounts per dev/staging/prod, with rotation and revocation procedures.
5. **Connectivity test:** on the same network and JDK/Spring Boot versions as production, test service bind, search, user bind, and group lookup.
6. **Capacity:** finalize timeout bounds, pool sizes, concurrency limits, indexes, and alert thresholds.
7. **Rollback plan:** versioned configuration, approved schema/ACL changes, data preservation, and recovery checkpoints.

### 12.2. During Deployment

- Roll out gradually (canary) while watching connect/bind/search error rates and latency.
- Run smoke tests against a test `uid`, test group, and authority-protected endpoint.
- Inspect logs across LDAP nodes when behind a load balancer or multi-A-record DNS.
- Never create/delete real entries to verify production; run write checks only in authorized OUs with proper cleanup.
- If TLS error rates rise or ACL checks fail, **halt rollout expansion** and follow incident response procedures.

### 12.3. Post-Deployment

- Monitor spikes in credential, TLS, and timeout errors against baseline alert thresholds.
- Schedule periodic reviews of service account permissions and secret/certificate rotation.
- Periodically verify directory backup/restore per vendor procedures; never assume an untested snapshot is recoverable.
- Audit DNs moved across OUs, group changes, attribute/schema drift, and duplicate identifiers.
- Ensure privilege revocation takes effect in sessions/tokens via appropriate TTLs or refresh mechanisms.

### 12.4. Incident Response Playbook

| Incident | First Step | Safe Application Behavior |
|---|---|---|
| Expired LDAP certificate | Verify CA/SAN, coordinate PKI cert replacement across all nodes | Never disable TLS or fall back to plaintext |
| Invalidated service account secret | Check secret manager, account status, rotation schedule | Pause dependent queries; never switch to an arbitrary admin DN |
| LDAP cluster unavailable | Check health, network, failover | Return infrastructure error or explicitly permitted cached data; never assume auth succeeded |
| User search returns multiple DNs | Isolate root cause of duplicate identifier | Refuse to pick a user; block login under an arbitrary entry |
| Corrupted LDAP group membership | Verify changes and authority source | Revoke/refresh authorities per policy |
| Modify timeout with unclear outcome | Re-read entry and reconcile by operation ID | Never blindly retry writes |
| Backend leaks sensitive data | Disable affected API route, revoke access if needed | Minimize returned fields, run incident/audit process |

## 13. Final Acceptance Checklist

Check off each item using **test evidence**, not subjective assumptions:

| Category | Required Evidence |
|---|---|
| DIT/schema | OU/DN diagram, mandatory/optional attributes, uniqueness rules |
| Search | Safe equality filter tests, base/scope, projection, 0/1/many entry cases |
| Mapping | Domain object tests, relative DN, missing fields, and Unicode data |
| Security | Separated service/user binds, least-privilege ACLs, API authorization |
| TLS | CA/SAN verified, negative tests rejecting invalid certificates |
| Operations | Timeouts, LDAP errors, failover, cert rotation, and pooling tested |
| Writes | Modification audit, readback verification, and permission denial tests |
| Data integrity | Multi-step handling plan, retry/idempotency, and reconciliation |
| Observability | Duration, error categories, correlation IDs, and alerts configured |
| Release | Staging sign-off, canary, runbook, backup/restore, and assigned rollback owner |

### 13.1. Self-Assessment Questions

1. Why should `ou=people`, `ou=groups`, and `ou=system` be separated rather than using a single unpartitioned directory area?
2. How do `spring.ldap.base` and `spring.ldap.username` differ?
3. Why is `LdapQueryBuilder.where("uid").is(input)` safer than filter string concatenation?
4. If a search returns two DNs with the same `uid`, why shouldn't you pick the first entry?
5. Why doesn't a successful service bind prove the end user is authenticated?
6. If an LDAP ACL allows the service account to read an entry, is an API caller automatically allowed to view that entry?
7. Is a successful search over LDAPS sufficient to prove hostname verification is enabled properly?
8. If a Modify times out after the server already processed it, why can an immediate retry be unsafe?
9. Why shouldn't you rely on JDBC `@Transactional` to roll back LDAP changes by default?
10. Which operational signals warn that certificate rotation or LDAP capacity scaling is needed soon?

**Answer hints:** (1) Separates scope and ACLs by role. (2) One is the search root, the other is the connection identity. (3) The query builder escapes literals per LDAP filter syntax. (4) Ambiguous identity; result ordering carries no business meaning. (5) It authenticates only the service account. (6) No; application-level authorization is required. (7) No; negative CA/SAN tests are required. (8) Post-state is unknown and retries risk overwriting concurrent data. (9) LDAP is a separate resource requiring proper compensation/transaction patterns. (10) Cert expiry, handshake failures, p95 latency, timeouts, pool exhaustion.

## References

- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, query builder, mapping, ODM, and entry operations.
- [Spring Security LDAP](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): user bind, searches, and loading authorities.
- [Spring Boot LDAP configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap): `spring.ldap` properties and auto-configuration.
- [RFC 4511](https://www.rfc-editor.org/rfc/rfc4511): LDAP protocol, DNs, search, add, modify, delete, and bind.
- [RFC 4515](https://www.rfc-editor.org/rfc/rfc4515): LDAP search filter representation and escaping.

## Conclusion

A complete **Spring LDAP** integration profile connects decisions across **DIT/schema → queries and mapping → access control → TLS and authentication → testing → operations**. Correct queries are not enough if the service account holds excessive privileges; a working bind is not enough if the API skips authorization; a working TLS connection is not enough if certificates go unverified; and a single successful write is not enough without reconciliation for lost responses. Use this set of criteria to turn an LDAP lab exercise into a reliable, maintainable, and auditable directory service.
