# Anonymous Bind, Simple Bind, and Server Permission Conditions

## Learning Objectives

After this lesson, you can:

1. Distinguish **anonymous bind**, **simple bind with DN and password**, and the easily misunderstood **unauthenticated simple bind** (non-empty DN with empty password).
2. Explain why a **successful bind** does not automatically mean the user was authenticated as the expected identity or has read/write permissions on LDAP entries.
3. Identify conditions under which the server allows/denies each bind type based on **authentication policies, TLS, and Access Control Lists (ACLs)**.
4. Configure `ContextSource`/`LdapContextSource` in Spring LDAP, `spring.ldap` in Spring Boot, and perform user authentication appropriately with `LdapTemplate.authenticate(...)`.
5. Verify bind mechanisms and data read permissions using `ldapwhoami` and `ldapsearch`; distinguish being able to read Root DSE from user data being blocked.
6. Design tests for empty passwords, wrong passwords, connection loss, invalid TLS certificates, and service account permission limits.

This lesson belongs to the **Connections** chapter of the `SPRING_DATA_LDAP` module. The module provides repository-based access to LDAP directory services and mapping of hierarchical entries to Java objects, including DNs, `objectClass`, schema, `LdapTemplate`, CRUD, safe LDAP filters, connection security, and testing with a real directory.

## 1. What Is Bind in LDAP?

LDAP is a protocol for exchanging requests between a client and a **directory server**. Core operations include:

- **Bind**: establishes the authentication state on an LDAP connection.
- **Search**: finds LDAP entries by search base, scope, filter, and attribute list.
- **Compare**: compares an attribute value according to directory rules.
- **Add/Modify/Delete/ModifyDN**: creates, modifies, deletes, or renames an entry's DN.

In LDAPv3, bind can use **simple authentication** or **SASL**. This lesson focuses on **simple bind** and its anonymous variants.

An example user entry:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org
```

The DN of the entry above is `uid=an.nguyen,ou=people,dc=example,dc=org`. The value `uid: an.nguyen` is a **data attribute**, which is not always sufficient to use directly as a bind identity: servers typically require a DN or another identifier format they support.

### 1.1. Bind Differs from Search and Access Permissions

```mermaid
flowchart TD
    A["Client opens LDAP connection"] --> B["TLS if configured"]
    B --> C["Bind: anonymous or identity + credentials"]
    C --> D{"Server accepts bind?"}
    D -->|No| E["Authentication error / connection failed"]
    D -->|Yes| F["Authorization state on the connection"]
    F --> G["Search / Compare / Modify"]
    G --> H{"ACLs and schema allow?"}
    H -->|Yes| I["Data / operation result"]
    H -->|No| J["Empty, missing attributes, or server error"]
```

**A successful bind is only one step.** The LDAP server still applies ACLs per entry, branch, attribute, and operation type. An account may bind successfully yet be forbidden from reading `mail`, searching `ou=groups`, or modifying `uid`.

**There is no universal rule that every connection has bound with a specific identity**: LDAP starts in an anonymous state; JNDI/providers and servers can perform anonymous access without issuing an explicit `BindRequest` in every flow.

## 2. Three Simple Bind Cases to Distinguish

According to **RFC 4513**, simple bind has the following important states:

| Case | DN in BindRequest | Password | Identity / Meaning |
| --- | --- | --- | --- |
| **Anonymous simple bind** | Empty | Empty | Requests **anonymous** state |
| **Unauthenticated simple bind** | Non-empty | Empty | If allowed by the server, still **anonymous** state, not an authenticated user |
| **Name/password simple bind** | Non-empty | Non-empty | Server verifies credentials of the specified identity |
| **SASL bind** | Mechanism-dependent | Not used in this simple password form | Other mechanisms, e.g., Kerberos/GSSAPI integration |

The word **simple** describes the authentication method in an LDAP `BindRequest`; it is **not synonymous** with "having a password" in every case.

### 2.1. Anonymous Simple Bind

An anonymous simple bind request has an empty name and an empty password. If executed/accepted, the connection takes the **anonymous authorization** state.

For example, querying the Root DSE may be allowed by the server in anonymous state:

```text
Bind identity: anonymous
Search base: "" (Root DSE)
Search scope: base
Requested attribute: supportedLDAPVersion
```

However, the server may **reject** anonymous searches under `ou=people` or return only a subset of attributes. Reading the Root DSE **does not prove** permission to read user data, groups, passwords, or private schemas.

### 2.2. Unauthenticated Simple Bind: The Empty-Password Trap

This is a case prone to severe authentication bugs:

```text
DN:       uid=an.nguyen,ou=people,dc=example,dc=org
Password: ""       (zero-length string)
```

If the server allows **unauthenticated authentication**, this request can return a **successful BindResponse**, yet the authorization state remains **anonymous**. That **does not prove** An's password is correct.

RFC 4513 recommends that servers **should reject** unauthenticated bind unless explicitly configured to allow it. Actual policies vary across directories and deployments.

**Never write logic like:**

```java
// SECURITY-CRITICAL BUG:
boolean loggedIn = ldapBindReturnedSuccess(userDn, "");
```

A successful bind with an empty password may simply yield anonymous authorization, or the provider/server may have taken a different code path. **The application must reject empty passwords before sending an authentication bind request**, and also test server configuration.

### 2.3. Name/Password Simple Bind

With a non-empty DN and non-empty password:

```text
DN:       uid=an.nguyen,ou=people,dc=example,dc=org
Password: <user-supplied value>
```

The server verifies credentials according to its policy. If successful, the connection is authenticated under the accepted identity; if wrong, an authentication error result is typically returned.

However, additional conditions apply:

- The server may require **TLS or strong protection** before accepting simple bind.
- The account may be locked, have expired credentials, or have login restrictions.
- The directory may disallow binding directly by login ID; the application must look up the **actual DN** first.
- Succeeding in authentication does not grant `ROLE_ADMIN` or permission to modify LDAP entries.
- API error responses should not allow callers to infer whether a login ID exists.

## 3. What Conditions Make an LDAP Server Allow Anonymous Bind?

There is no single global switch across all LDAP servers. Policy can be governed by server configuration, ACLs, naming contexts, transport security requirements, and per-entry permissions.

### 3.1. Different Permission Levels

| Illustrative Config / Policy | Anonymous bind | Anonymous search of business data |
| --- | --- | --- |
| Server accepts anonymous state but restricts ACLs | May succeed | May be **completely forbidden** |
| Server allows reading Root DSE for discovery | Anonymous access works | Only Root DSE permitted; user OUs may be hidden |
| Public directory with data for anonymous access | Allowed | Can search **certain** branches/attributes |
| Locked-down internal directory | Anonymous protocol state may still exist | Disallows reading users/groups or returns only a subset |
| Server/policy requires authentication before any business search | Anonymous connection may exist | Search requires an appropriate bind account |

**Important:** "Anonymous bind is accepted" and "Anonymous can read the directory" are **two separate questions**. A server can return success for anonymous bind yet return no data under `ou=people`.

The reverse is also possible: a server may allow anonymous Root DSE queries while **rejecting** unauthenticated binds of the form non-empty DN + empty password. Do not equate those two request paths.

### 3.2. Root DSE Does Not Represent the Whole Directory

The Root DSE lives at the empty DN `""`. It can expose metadata such as:

- `supportedLDAPVersion`.
- `namingContexts`.
- `supportedControl` or `supportedExtension`.

Specific attributes may vary or be hidden by the server. Reading the Root DSE is a useful endpoint check, but it does not confirm:

- Whether users exist under `ou=people`.
- Whether `cn` or `mail` attributes are readable.
- Whether group `member` attributes are searchable.
- Whether the service account has create/update/delete/rename permissions.
- Whether a specific user can bind with their credentials.

To verify required read capabilities, you must execute the application's **exact search base, filter, attributes, and bind identity**.

## 4. Does Simple Bind Depend on TLS?

Simple bind transmits credentials according to LDAP mechanics and **does not protect the password itself when the transport is unencrypted**. Therefore, an appropriately protected connection is required:

| Connection | Example | Assessment When Sending Passwords |
| --- | --- | --- |
| LDAP without TLS | `ldap://ldap.example.org:389` | Unsafe over untrusted networks; server may reject simple bind |
| LDAPS | `ldaps://ldap.example.org:636` | TLS from the start; must verify server certificate |
| LDAP + StartTLS | Start with `ldap://...` then upgrade to TLS | Safe only **after StartTLS succeeds and certificate is verified** |
| SASL with suitable protection | Mechanism-dependent | Distinct from simple bind; requires configuring mechanism and protection level |

### 4.1. TLS Policy Is a Server-Side Condition

Many organizational systems configure servers to **reject simple bind when the connection lacks the required protection level**. Some LDAP directories might accept it if insecurely configured; clients **should not rely on that leniency**.

For instance, LDAP administrators may require all password-bearing simple binds to use LDAPS or StartTLS. In some Active Directory deployments, LDAP signing policies, channel security requirements, and domain controller settings can also affect whether a bind is accepted.

Do not conclude from "client can connect to port 389" that a simple bind with credentials will be accepted.

### 4.2. Configuring LDAPS Is Not Enough Without Certificate Verification

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "uid=ldap-reader,ou=service,dc=example,dc=org"
    password: "${LDAP_BIND_PASSWORD}"
```

An `ldaps://` channel requires an appropriate **truststore/CA** and hostname verification per security policy. Never fix TLS errors by disabling certificate verification or installing a trust manager that accepts all certificates.

In this example, `spring.ldap.username` is the **service account's bind principal**, not the username of a user logging into the application. The password must come from a secret manager/permissioned environment variable, never hardcoded in Git.

## 5. Anonymous Bind in JNDI and Spring LDAP

Spring LDAP uses `ContextSource` to provide `DirContext` instances. The standard implementation is `LdapContextSource`. A Java client can configure **anonymous access** in JNDI when probing capabilities that do not require credentials.

### 5.1. JNDI Example Requesting an Anonymous Context

The snippet below **needs no credentials** and only tries reading the Root DSE. It uses the JDK's JNDI provider and requires LDAPS with valid TLS:

```java
import java.util.Hashtable;

import javax.naming.Context;
import javax.naming.NamingException;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;

public final class AnonymousRootDseProbe {

    public boolean canReadRootDse() throws NamingException {
        Hashtable<String, Object> environment = new Hashtable<>();

        environment.put(
            Context.INITIAL_CONTEXT_FACTORY,
            "com.sun.jndi.ldap.LdapCtxFactory"
        );
        environment.put(
            Context.PROVIDER_URL,
            "ldaps://ldap.example.org:636"
        );
        environment.put(Context.SECURITY_AUTHENTICATION, "none");

        DirContext context = new InitialDirContext(environment);
        try {
            Attributes rootDse = context.getAttributes(
                "",
                new String[] {"supportedLDAPVersion"}
            );
            return rootDse != null;
        } finally {
            context.close();
        }
    }
}
```

**Accurate interpretation:**

1. `SECURITY_AUTHENTICATION = "none"` requests an **anonymous authentication context**. The provider may use the initial anonymous state or send a bind depending on its implementation; do not claim this code always emits a specific `BindRequest`.
2. `getAttributes("", ...)` reads the Root DSE when the provider URL has no base DN; it forces the client to perform a directory operation rather than merely constructing a Java object.
3. `rootDse != null` is a minimal illustrative check; to confirm a specific attribute, inspect `rootDse.get("supportedLDAPVersion")` and its values. Do not assume every server publishes the same metadata to anonymous callers.
4. `DirContext` must be closed to release resources.
5. Returning `true` **does not** prove user read permissions or password authentication.

**Do not use this code as the sole health check** for a system that needs to read `uid`, `cn`, or `member` in business OUs.

### 5.2. When Bind Credentials Are Omitted in Spring Boot

A configuration containing only:

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
```

provides no service-account DN/password. Depending on the active configuration and `ContextSource` implementation, read operations may run in anonymous state or be rejected for lacking a valid identity.

Therefore:

- **Do not assume** omitting `spring.ldap.username`/`password` is a safe production read configuration.
- **Do not assume** every server permits anonymous search.
- **Do not "fix" credential errors by deleting username/password**, as that can yield empty results or accidentally read only public subsets.
- For applications reading controlled data, use a **read-only bind account** and explicit ACLs.
- If a system intentionally exposes a public LDAP directory, explicitly define which data/attributes may be read anonymously and test those exact boundaries.

### 5.3. ContextSource Is Not an Authorization Engine

`getReadOnlyContext()` and `getReadWriteContext()` only express how the client layer acquires a context. The name `readOnly` **does not alter ACLs on the server**. To guarantee read-only access, use an account granted read-only permissions by the server and verify that writes are rejected.

Similarly, `ContextSource.getContext(principal, credentials)` can test binding with a user's identity, but it does not replace Spring Security's login policy, group mapping, and authorization.

## 6. Logging In with Simple Bind: Block Empty Passwords First

In Spring LDAP, `LdapTemplate.authenticate(LdapQuery, String)` can search for an entry by filter and then attempt to authenticate by binding with that entry's DN and password.

Example for logging in by `uid`:

```java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class LdapUserAuthenticator {

    private final LdapTemplate ldapTemplate;

    public LdapUserAuthenticator(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean authenticate(String loginId, String password) {
        if (loginId == null || loginId.isBlank()
                || password == null || password.isEmpty()) {
            return false;
        }

        LdapQuery userQuery = query()
            .base("ou=people")
            .where("uid").is(loginId);

        return ldapTemplate.authenticate(userQuery, password);
    }
}
```

Key points to note:

1. **Check `password.isEmpty()` before binding.** An empty password must never be treated as a valid credential in this login flow.
2. `where("uid").is(loginId)` generates an LDAP filter with escaped values; never concatenate raw login IDs into `"(uid=" + loginId + ")"`.
3. `base("ou=people")` is a search base relative to the base DN configured on `ContextSource`.
4. The flow typically consists of **searching to find the user's DN**, followed by **binding with that DN and password**. It is not a string comparison against a `userPassword` attribute.
5. Returning `false` represents authentication failure per the API contract; **connection, TLS, schema, and search/ACL errors** should be classified according to the exceptions/behavior of your Spring LDAP version rather than silently treated as "user does not exist".
6. This example is a technical authentication helper. For web applications needing sessions, authorization, MFA, or account policies, prefer integrating **Spring Security LDAP** for a complete authentication pipeline.

**Why reject only zero-length strings?** The example prevents unauthenticated bind caused by an empty password. An organization may additionally forbid whitespace-only passwords, though that rule must be explicit: arbitrarily calling `trim()` on user passwords can alter real credentials.

### 6.1. Direct Bind by DN Pattern vs. Search-Then-Bind

Two common ways to determine the DN:

| Approach | Locating the User | When Appropriate |
| --- | --- | --- |
| **DN pattern** | Construct DN from a fixed structure like `uid={0},ou=people` | Username is the exact RDN value and users live in a single fixed branch |
| **User search + bind** | Search with `(uid={0})` and take the actual DN | Users span multiple OUs, use an RDN other than `uid`, or log in by email |

Both **use bind to verify the password**. If a user has DN `cn=An Nguyen,ou=engineering,ou=people,...` with attribute `uid=an.nguyen`, concatenating `uid=an.nguyen,ou=people,...` will point to the wrong DN.

DNs must also be escaped per **RFC 4514** syntax, while filters follow **RFC 4515**. Do not use a single shared string-escaping helper for both.

## 7. Testing Anonymous and Simple Bind with ldapwhoami

When you have access to a **test** directory, `ldapwhoami` is very useful for identifying the **authorization identity** after binding.

### 7.1. Anonymous

```bash
ldapwhoami -x \
  -H "ldaps://ldap.example.org:636"
```

`-x` requests simple authentication. When no bind DN/password is supplied, the client generally attempts anonymous state per its implementation. The server may return an empty/anonymous identity or reject the request.

**Do not conclude** from a zero exit code that a user was authenticated. Inspect the returned identity and compare it against policy.

### 7.2. Simple Bind with a Service Account

```bash
ldapwhoami -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W
```

`-W` prompts interactively for the password; avoid putting passwords on the command line or in shell history.

When the server permits secure simple bind and credentials are valid, the output returns the corresponding authorization identity. How the identity is formatted also depends on the server and any control/proxy authorization settings.

### 7.3. Separately Testing Unauthenticated Bind in an Isolated Environment

A security test should check **non-empty DN + empty password** with an appropriate client against a test server:

```bash
# ONLY USE AGAINST A TEST LDAP SERVER, NOT A LOGIN FLOW.
ldapwhoami -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=an.nguyen,ou=people,dc=example,dc=org" \
  -w ""
```

`-w ""` passes a zero-length password. If the server returns success, inspect the authorization identity: under allowed unauthenticated bind semantics, the result **does not authenticate user An by password**, but grants anonymous authorization.

If the server rejects it, that likely reflects properly enforced server policy. **Do not use this test to "bypass" server policies** or probe real user accounts in bulk; always stay within authorized scope and use test accounts.

### 7.4. Reading Root DSE vs. User Data

A probe requiring no credentials:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -b "" -s base "(objectClass=*)" \
  supportedLDAPVersion namingContexts
```

And a search in a business OU (tested under an appropriate bind identity):

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=an.nguyen))" \
  dn uid cn
```

These two commands **do not measure the same capability**. Root DSE may be readable anonymously; the users OU may only be readable by an authorized account, and certain attributes may be hidden by ACLs.

If the CLI query succeeds yet the Spring application sees no data, check **URL, TLS truststore, base DN, principal, ACLs, search base/filter, and the injected `ContextSource` bean**.

## 8. Read Permissions After Bind: A Scenario Table

Suppose the directory contains:

```text
dc=example,dc=org
├── ou=people
│   └── uid=an.nguyen
├── ou=groups
│   └── cn=developers
└── ou=service
    └── uid=ldap-reader
```

A system might enforce a policy like:

| Connection Identity | Bind | Search `ou=people` | Read `cn` | Modify `uid` | Search groups |
| --- | --- | --- | --- | --- | --- |
| Anonymous | May be accepted | May be denied | Per ACL | Usually blocked | Per ACL |
| `ldap-reader` | Valid password | Granted per purpose | Allowed if needed | Not granted | May require separate permission |
| `ldap-writer` | Valid password | Per policy | Per ACL | May be allowed on designated subtree | Per ACL |
| End user | Valid password | Per user permissions | Per ACL | Cannot automatically edit others | Per ACL |

This table is an **illustrative authorization model**, not the default configuration of OpenLDAP, Active Directory, or every LDAP product. Always verify actual ACLs on the server.

### 8.1. Empty Data Does Not Necessarily Mean Permission Denied

A search returning zero entries can result from:

- Wrong base DN or scope.
- LDAP filter referencing the wrong attribute (`userName` instead of `uid`).
- The entry genuinely does not exist.
- Anonymous/reader lacks permission to see the entry.
- Query hit a size/time limit or mishandled a referral.
- The entry sits outside the user OU the application is scanning.

Therefore, **do not use "empty List" to claim the connection is healthy and the account has sufficient permissions**. For critical readiness checks, use a fixed test entry and assert all required attributes are present.

### 8.2. Simple Bind Does Not Grant Application Roles

A successful LDAP bind can authenticate an identity, yet the web application still needs:

- API and role authorization policies.
- Group mapping rules (`groupOfNames.member` or server-specific mechanisms).
- Account status checks per business policy.
- Login rate limiting, logging, and session/token protection.
- MFA where security requirements call for it.

Do not infer that a user who can bind has administrative privileges, or that a service account able to search can also modify groups.

## 9. Relation to Spring Data LDAP Repositories and LdapTemplate

Spring Data LDAP commonly works with ODM entities:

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
    private String loginId;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String familyName;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public String getLoginId() { return loginId; }
    public String getFullName() { return fullName; }
}
```

Repository:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByLoginId(String loginId);
}
```

**Repository queries and LDAP bind serve different purposes:**

- `findByLoginId(...)` runs a **search** using the configured context; results depend on read ACLs, scope, and ODM mapping.
- `LdapTemplate.authenticate(...)` looks up the DN and attempts a **bind** with the password to authenticate.
- `@Id Name dn` represents the entry's DN and **holds no authentication state**.
- `@Attribute(name = "uid")` maps Java property `loginId` to LDAP attribute `uid`.
- Retrieving a `PersonEntry` is not proof the user entered the right password.
- Binding with a user's password does not grant the service account permission to read `mail` or edit entries.

### 9.1. Why Is Anonymous Repository Access Risky?

If an application intentionally permits broad anonymous searches, outsiders can enumerate users, emails, organizational details, or groups. Risk severity depends on data sensitivity, query rate, and ACLs.

Never enable anonymous access "for convenient testing" on a directory holding internal data. Use a **read-only service account**, restrict OUs and attributes, apply rate limits, and use escaped queries. For public directory use cases, explicitly agree on which data may be published.

### 9.2. Read Access and Authentication Are Two Separate Flows

```mermaid
flowchart LR
    A["Application"] --> B["Service account: search"]
    B --> C["Find user DN"]
    C --> D["User DN + password: bind"]
    D --> E["Authentication result"]
    A --> F["Service account: query repository"]
    F --> G["Read attributes per ACL"]
```

The two flows may use two different LDAP identities. Protect credentials for both the service account and end users; never put credentials into metrics, traces, or logs. When debugging, log **operation type and error category**, never passwords.

## 10. Common Errors and Causes

| Symptom | Likely Possibility | How to Check |
| --- | --- | --- |
| Anonymous `ldapwhoami` succeeds yet repository user search returns empty | ACL hides `ou=people` or filter/base is wrong | Compare anonymous search against service account search with granted permissions |
| Non-empty DN + empty password returns bind success | Server allows unauthenticated bind | Check authorization identity; **block empty passwords in the application** |
| Password-based simple bind fails on `ldap://` | Server requires a protected connection | Use LDAPS/StartTLS and verify TLS |
| LDAPS cannot connect | CA/truststore, hostname, TLS version, or firewall | Inspect certificate, endpoint, protocol |
| Service account bind succeeds yet modifying entry fails | ACL grants no write permission or schema is invalid | Check permissions and `objectClass` |
| Search returns `uid` but `cn` is null | Attribute-level ACL, returned attributes, or wrong mapping | Check attribute read permissions and ODM configuration |
| User cannot log in even though `uid` exists | Wrong DN pattern, wrong password, locked account, or bind policy | Search actual DN and classify authentication errors |
| Login reports success with empty password | Mishandled unauthenticated bind or validation bug | Reject input and test empty password against the server |
| Root DSE readable yet group lookup fails | Root DSE and `ou=groups` have different ACLs | Test `member` filter and group search base |
| After removing bind DN, app reads less data | Unintended switch to anonymous context | Configure explicit principal/credentials and test readiness |
| Entry invisible due to read permissions | "Not visible" may differ from "does not exist" | Do not infer from empty results; inspect server ACLs |
| User authenticates properly yet has no roles | Missing group mapping or lacking permission to search groups | Inspect Spring Security LDAP authorities |

## 11. Integration Testing Against a Dedicated Directory

Unit tests can verify the application **does not call bind when the password is empty**, but mocks cannot prove whether the server allows anonymous access, rejects unauthenticated bind, or enforces ACLs.

A minimal test fixture:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen

dn: ou=service,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: service
```

The fixture does not supply valid passwords or ACLs on its own. The test server must seed service/user accounts with **fake** passwords and dedicated permission policies. Never use production accounts or real user data.

### 11.1. Test Matrix

| Case | What to Assert |
| --- | --- |
| Anonymous bind / anonymous access | Actual authorization state and scope of data permitted anonymously |
| Anonymous Root DSE | Ability to read metadata does not imply ability to read users |
| Anonymous search on `ou=people` | Matches policy, leaks no sensitive data |
| Non-empty DN + empty password | Server rejects or establishes only **anonymous** per config; app never accepts as login |
| Valid DN + valid password over TLS | User bind succeeds when account policy permits |
| Valid DN + wrong password | Authentication is rejected |
| Empty password in Java service | Fails before calling the directory |
| Non-existent DN | Never treated as successful authentication |
| Service account binds yet lacks search permission | Query fails or returns nothing per ACL; readiness must reflect this |
| Can read `uid` yet cannot read `cn` | Attribute read result is treated as unsatisfactory |
| Reader account tries to modify entry | Server denies per least privilege |
| LDAPS certificate swapped for untrusted CA | Client refuses connection without bypassing certificate verification |
| Search containing `*`, `(`, `)` | Filter builder escapes values safely |
| Bind context times out | Network/server error is classified separately from "wrong password" |

### 11.2. Unit Test: Empty Passwords Are Not Sent to LDAP

With `LdapUserAuthenticator` from section 6, JUnit 5 and Mockito can verify:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;
import org.mockito.Mockito;
import org.springframework.ldap.core.LdapTemplate;

class LdapUserAuthenticatorTest {

    @Test
    void emptyPasswordIsRejectedBeforeBind() {
        LdapTemplate template = Mockito.mock(LdapTemplate.class);
        LdapUserAuthenticator authenticator =
            new LdapUserAuthenticator(template);

        assertFalse(authenticator.authenticate("an.nguyen", ""));
        verifyNoInteractions(template);
    }
}
```

This test only proves the guard at the **application layer**. A separate integration test must verify valid/invalid binds against the LDAP server, even if the provider or server behaves unexpectedly for anonymous/unauthenticated binds.

### 11.3. Observability and Logging Rules

For troubleshooting, measure:

- Actual context acquisition duration and bind duration (not conflated with TCP handshake).
- Authentication success/failure counts by **outcome category**.
- TLS/network/ACL/search errors with low-cardinality labels.
- Rate of empty-password attempts blocked by the application, **without storing usernames/passwords in metrics**.
- Readability of required attributes via a dedicated probe when needed.

Never log passwords, credential hash values, full LDAP filters containing personal data, or sensitive DNs to unpermissioned telemetry systems.

## 12. Self-Check Exercise

Suppose an LDAP server has base `dc=example,dc=org` and user `uid=lan.tran,ou=people,dc=example,dc=org`.

**Question 1.** Anonymous bind succeeds. Can you conclude anonymous access can read Lan's `mail` attribute?

**Question 2.** A client sends DN `uid=lan.tran,...` with an empty password and the server returns bind success. According to RFC 4513, why must this not be treated as a successful login?

**Question 3.** The service account binds with a valid password, yet `findByLoginId("lan.tran")` returns an empty list. Name at least three causes unrelated to a wrong password.

**Question 4.** Why must an application using simple bind configure LDAPS or StartTLS with certificate verification?

**Question 5.** When checking whether a user has permission to update a group, why is `getReadWriteContext()` returning successfully still not sufficient proof?

**Question 6.** Anonymous `ldapwhoami` returns a zero exit code. Can you infer the application is logged in under the service account?

**Question 7.** To verify real data read permissions, should you use Root DSE or a search with the business operation's exact base/filter/attributes?

### Suggested Answers

- **1. No.** Anonymous bind success only shows anonymous state was accepted; permission to read `mail` under ACLs is a separate matter.
- **2.** A non-empty DN + empty password is an **unauthenticated simple bind**; if the server accepts it, the authorization state is **anonymous**, not password verification for the user.
- **3.** Wrong search base/scope, wrong attribute name in filter, ACL hiding the entry, user in a different OU, non-existent entry, or query/mapping error.
- **4.** Simple bind does not encrypt credentials by itself; TLS protects transport and verifies endpoint identity to prevent password exposure and man-in-the-middle attacks.
- **5.** The method name only expresses client intent; group modification permissions are determined by directory ACLs and schema.
- **6. No.** It is typically testing anonymous authorization, not the service account.
- **7. You must use the business search** with the same bind identity and read the required attributes; Root DSE only helps check basic metadata/connectivity.

## 13. Key Takeaways

- **Anonymous bind:** empty name + empty password; performs operations in **anonymous** state when permitted.
- **Unauthenticated simple bind:** **non-empty** name with **empty** password; if accepted by the server, **still anonymous**, not an authenticated user. Applications must **block empty passwords**.
- **Name/password simple bind:** non-empty DN and password; server verifies credentials, though it may require TLS and enforce account policies.
- **A successful bind does not automatically grant read/write permissions.** Every search/modify also depends on ACLs, schema, base, filter, and entries.
- With **Spring Data LDAP**, repositories/`LdapTemplate` use a context to access the directory; verifying a user's password is a separate flow, typically integrated with Spring Security LDAP.
- Conclude the system works only after **testing connectivity, bind, and data access permissions as required**, never stopping at a TCP check or Root DSE probe.

## References

1. [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html) — anonymous simple bind, unauthenticated authentication, name/password simple bind, and credential transport safety.
2. [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511.html) — `BindRequest`, `BindResponse`, and LDAP connection state.
3. [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — `ContextSource`, `LdapTemplate`, and authentication.
4. [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — `authenticate(LdapQuery, String)`.
5. [Spring Boot Reference — LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap) — `spring.ldap`.
6. [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html) — bind authentication and authorization.
7. [RFC 4514 — Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html) and [RFC 4515 — Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html).
