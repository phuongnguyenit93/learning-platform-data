# Distinguishing Protocol Bind from Entry-Creation Bind in JNDI/Spring LDAP APIs

## 1. Why Is the Word "Bind" So Confusing?

When working with LDAP in Java, you can encounter two lines of code that both contain the word **bind** yet do two completely different things:

```java
// A. Authenticate an LDAP identity to open a context.
DirContext authenticated = contextSource.getContext(
    "uid=linh,ou=people,dc=example,dc=org",
    password
);

// B. Create a new LDAP entry.
ldapTemplate.bind(userDn, null, attributes);
```

In case A, the client performs an **LDAP Bind operation** so the server authenticates the identity and sets the authentication state on the LDAP connection. In case B, the JNDI/Spring LDAP API uses the method name `bind` following the naming model to **add a new entry** to the directory; the LDAP provider sends an **Add** operation over the protocol.

If you confuse these two meanings, an application might:

- Mistakenly use a service account to create an entry when the goal is only to verify a user's password.
- Assume `ldapTemplate.bind` is an authentication step while it is actually writing a new entry.
- Call `Context.bind` to "bind the connection" and receive an `entryAlreadyExists` error.
- Call `ContextSource.getContext` to "create a user", when in fact it only opens an authenticated context.
- Use `rebind` as a way to update attributes and inadvertently delete/recreate the entry depending on provider semantics.

In the **SPRING_DATA_LDAP** module, Spring Data LDAP repositories/ODM and Spring LDAP's `LdapTemplate` manipulate hierarchical entries by DN, `objectClass`, and schema. To use the CRUD APIs accurately, you must distinguish **protocol Bind** from **JNDI/Spring LDAP entry-creation bind**.

### Learning Objectives

After this lesson, you will be able to:

1. Describe an LDAP `BindRequest` and a connection's authentication state.
2. Distinguish the Bind operation from the Add operation at the protocol layer.
3. Explain why JNDI `DirContext.bind`/`InitialDirContext.bind` creates an entry.
4. Use `ContextSource.getContext(principal, credentials)` to acquire an authenticated context.
5. Use `LdapTemplate.bind`/`create` to add a new entry and understand schema/ACL conditions.
6. Distinguish `bind`, `rebind`, `unbind`, `modifyAttributes`, and `rename`.
7. Avoid using a service account bind in place of end-user authentication.
8. Test both flows independently against a test LDAP directory.

## 2. Two Meanings of Bind: A Comparison Table

| Criterion | LDAP Protocol Bind | JNDI/Spring LDAP Naming Bind |
| --- | --- | --- |
| Goal | Authenticate the client or establish anonymous/SASL authentication state on the connection. | Create a binding of a name to an object/attributes; with an LDAP provider, typically creates a new entry. |
| Protocol operation | **BindRequest / BindResponse**. | Typically **AddRequest / AddResponse** when creating an LDAP entry. |
| Primary inputs | Authentication mechanism, bind DN/principal, and credentials/token per mechanism. | New DN, object (usually null or a supported object), and a set of LDAP attributes. |
| Outcome | The LDAP connection holds the corresponding authentication state or is rejected. | An entry is added to the directory or the server returns an error. |
| Does it create a user entry? | **No.** Bind does not add an entry. | **Yes**, when binding at a non-existent DN with valid attributes. |
| Common Java APIs | `InitialDirContext(env)`, `ContextSource.getContext(dn,password)`. | `DirContext.bind(name,obj,attrs)`, `LdapTemplate.bind(dn,obj,attrs)`. |
| Typical errors | `invalidCredentials`, authentication mechanism unsupported, TLS/network failure. | `entryAlreadyExists`, `noSuchObject`, `objectClassViolation`, `insufficientAccessRights`. |

**Rule of thumb:**

```text
LDAP Bind operation  = "Who am I? Authenticate me on this connection."
JNDI Context.bind    = "Create an entry at this DN with these attributes."
```

A Java method name alone is not enough to infer the protocol operation. Always look at the **package, object, overload, and API purpose**.

## 3. What Does LDAP Bind Do at the Protocol Layer?

LDAP is a client-server protocol. Before performing certain operations, a client may send a **BindRequest** so the server verifies identity and sets the connection's authentication state.

### 3.1. Simple Bind Flow

```text
Java application
      |
      | TCP connect
      v
LDAP server
      |
      | TLS handshake (if LDAPS/StartTLS)
      v
LDAP BindRequest (mechanism + credentials)
      |
      v
BindResponse success / failure
      |
      v
SearchRequest / ModifyRequest
```

Steps may be executed lazily by the provider. For instance, constructing a JNDI context does not necessarily open the socket and send `BindRequest` immediately on that line; the first operation may trigger the actual connection. Do not depend on internal connection timing without an explicit contract.

### 3.2. Bind Is Not Add

The two operations have distinct meanings:

- **BindRequest:** requests authenticating the connection using the chosen mechanism.
- **AddRequest:** requests the server to add a new entry at the specified DN with its attributes and object classes.

`BindRequest` has no `objectClass`, `cn`, or `sn` list to create a user. `AddRequest` does not check a user's login password as an authentication step.

### 3.3. Common Authentication Forms

LDAP supports several authentication methods:

- **Anonymous bind:** supplies no identity/credentials; the server may or may not allow anonymous operations.
- **Simple bind:** sends a bind DN and password. Without TLS protection, the password can be exposed in transit.
- **SASL bind:** uses a SASL mechanism supported by both client and server, such as enterprise identity-integrated mechanisms.

A Bind operation can change the connection's current authentication state. Never share a context authenticated with user A's credentials across threads/requests belonging to user B. With connection pooling, understand how the pool isolates identities and never reuse a context with the wrong principal.

### 3.4. Bind Is Not an HTTP Session

LDAP authentication state is tied to the **LDAP connection**. It does not create a Spring MVC session cookie, issue a JWT, or revoke previously issued access tokens. When an application uses LDAP to authenticate users, application sessions/tokens still require their own lifecycle.

## 4. Protocol Bind with JNDI: Creating an Authenticated Context

The JNDI LDAP provider lets you configure principal and credentials via the environment:

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.directory.InitialDirContext;

Hashtable<String, Object> env = new Hashtable<>();
env.put(Context.INITIAL_CONTEXT_FACTORY,
    "com.sun.jndi.ldap.LdapCtxFactory");
env.put(Context.PROVIDER_URL,
    "ldaps://ldap.example.org:636");
env.put(Context.SECURITY_AUTHENTICATION, "simple");
env.put(Context.SECURITY_PRINCIPAL,
    "uid=svc-reader,ou=service-accounts,dc=example,dc=org");
env.put(Context.SECURITY_CREDENTIALS,
    System.getenv("LDAP_BIND_PASSWORD"));

InitialDirContext context = new InitialDirContext(env);
try {
    // Context is configured to use the service account identity.
    // The provider may connect/bind when executing the first operation.
} finally {
    context.close();
}
```

In this example:

- `Context.SECURITY_AUTHENTICATION` selects the `simple` mechanism.
- `Context.SECURITY_PRINCIPAL` is the DN used to bind.
- `Context.SECURITY_CREDENTIALS` is the secret fetched from the environment.
- `ldaps://...:636` is an illustrative endpoint; the JVM still requires a valid truststore and hostname verification.

**This is an authenticated context**, not creating the `uid=svc-reader` entry. The service account entry must be provisioned separately by directory administration processes.

### 4.1. `ContextSource` in Spring LDAP

Spring LDAP provides `ContextSource` to create contexts using configured credentials or explicitly passed credentials:

```java
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://ldap.example.org:636");
source.setBase("dc=example,dc=org");
source.setUserDn(
    "uid=svc-reader,ou=service-accounts,dc=example,dc=org");
source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));
source.afterPropertiesSet();

DirContext serviceContext = source.getReadOnlyContext();
try {
    // Read operations under the configured service account identity.
} finally {
    serviceContext.close();
}
```

In Spring Boot applications, `LdapContextSource` is normally configured via auto-configuration or as a managed bean; you do not need to instantiate a new source per request. `getReadOnlyContext()` obtains a context using the source's read-only configuration; it does not create an entry.

### 4.2. Authenticating an End User vs. a Service Account

To verify a user's password, bind using **that user's own DN** and user credentials:

```java
DirContext userContext =
    contextSource.getContext(userDn, suppliedPassword);
try {
    // Context uses userDn's identity, not the service account.
} finally {
    userContext.close();
}
```

Here `userDn` must be resolved safely. A common flow is:

1. Use a service account with minimal search permissions to look up the DN by properly escaped UID.
2. If exactly one entry is found, extract its full DN from the result.
3. Use that DN together with the user's password to create an authenticated context.
4. Handle authentication errors separately from search, network, TLS, and ACL errors.
5. Close the context; never store passwords in logs/caches or reuse contexts across users.

**Never** concatenate user input directly into an LDAP filter, such as `"(uid=" + uid + ")"`. Use `LdapQueryBuilder` or RFC 4515-compliant escaping mechanisms. Filter injection can cause the DN lookup step to pick the wrong target.

### 4.3. Successful Bind Does Not Prove Permission to Read Every Entry

A successful Bind proves the server accepted the authentication mechanism/credentials on the connection. Search, Read, Modify, and Delete permissions are still governed by **ACLs**. A user may be able to bind yet lack permission to read `ou=people` or view the `mail` attribute.

## 5. JNDI `DirContext.bind`: Creating an LDAP Entry

`javax.naming.directory.DirContext` extends the `Context` naming API and provides overloads accepting attributes. With the LDAP provider, `bind(name, object, attributes)` creates an entry at the specified DN.

### 5.1. Example Creating a User in a Test Directory

```java
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "lab-user")
    .build();

Attributes attrs = new BasicAttributes(true);
Attribute objectClasses = new BasicAttribute("objectClass");
objectClasses.add("top");
objectClasses.add("person");
objectClasses.add("organizationalPerson");
objectClasses.add("inetOrgPerson");
attrs.put(objectClasses);
attrs.put("uid", "lab-user");
attrs.put("cn", "Lab User");
attrs.put("sn", "User");
attrs.put("mail", "lab-user@example.org");

DirContext adminContext = source.getReadWriteContext();
try {
    adminContext.bind(dn, null, attrs);
} finally {
    adminContext.close();
}
```

The expected result is the entry:

```ldif
dn: uid=lab-user,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lab-user
cn: Lab User
sn: User
mail: lab-user@example.org
```

In this example, `adminContext` is an authenticated context with Add permissions under `ou=people`; the variable name is illustrative only and does not imply a domain admin account must be used. `dn` is a relative DN because the context already has base `dc=example,dc=org`.

### 5.2. What Does the Add Operation Require?

For the server to accept the new entry:

1. Parent DN `ou=people,dc=example,dc=org` must exist.
2. Target DN must not already be in use.
3. The `objectClass` values must be valid and supported by the server.
4. `MUST` attributes must be present, such as `cn` and `sn` when using `person`.
5. Attributes must not violate `SINGLE-VALUE` cardinality or syntax.
6. The bind principal must have Add permission on the parent/target per ACLs.

`DirContext.bind` does not auto-create parent OUs and does not auto-generate schemas.

### 5.3. DN and Naming Attribute Consistency

In the example, RDN `uid=lab-user` and attribute `uid: lab-user` both represent the naming attribute. Depending on the specific schema and server, ensure the naming AVA is valid and the entry includes matching attributes. Do not assume every directory accepts a DN if the entry lacks the corresponding naming attribute.

### 5.4. Why Pass `null` for the Object?

The `DirContext.bind(Name, Object, Attributes)` overload lets the client supply a set of attributes. For ordinary LDAP entries, examples typically pass `null` for the object because the entry's content is represented by `Attributes`. Passing an arbitrary Java object does not automatically serialize it into an LDAP object; the LDAP provider has its own object factory/serialization rules and should not be relied upon in basic exercises.

## 6. Spring LDAP: `LdapTemplate.bind` and `create`

Spring LDAP wraps JNDI operations via `LdapTemplate`. The name `bind` in `LdapTemplate` also belongs to **naming/entry creation**, not an authenticating LDAP `BindRequest`.

### 6.1. `bind` with `Name` and `Attributes`

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "lab-user")
    .build();

Attributes attrs = new BasicAttributes(true);
BasicAttribute classes = new BasicAttribute("objectClass");
classes.add("top");
classes.add("person");
classes.add("organizationalPerson");
classes.add("inetOrgPerson");
attrs.put(classes);
attrs.put("uid", "lab-user");
attrs.put("cn", "Lab User");
attrs.put("sn", "User");

ldapTemplate.bind(dn, null, attrs);
```

`LdapTemplate` uses the configured `ContextSource` to acquire a context and execute the corresponding naming operation. Here the `ContextSource` credentials represent **the application identity used to write the entry**, not the password of the newly created user.

### 6.2. `bind` a `DirContextOperations`

If you have already constructed a `DirContextAdapter`:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "lab-user")
    .build();

DirContextAdapter entry = new DirContextAdapter(dn);
entry.setAttributeValues("objectClass", new String[] {
    "top", "person", "organizationalPerson", "inetOrgPerson"
});
entry.setAttributeValue("uid", "lab-user");
entry.setAttributeValue("cn", "Lab User");
entry.setAttributeValue("sn", "User");

ldapTemplate.bind(entry);
```

The adapter serves as an object carrying the DN and attribute set for **creation**. This is neither an authenticated context nor proof that a user password was verified.

### 6.3. ODM `create(Object)`

With a Spring LDAP ODM entity:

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
    @Id
    private Name dn;

    @DnAttribute(value = "uid", index = 0)
    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public DirectoryPerson() {}
    // Required getters/setters.
}
```

```java
DirectoryPerson person = new DirectoryPerson();
person.setUid("lab-user");
person.setCommonName("Lab User");
person.setSurname("User");

ldapTemplate.create(person);
```

`create(Object)` is the ODM API for creating an entry from a mapped entity. It is not user authentication, and it does not automatically provision an account with a valid password if schema/credential policies require additional attributes or workflows.

## 7. Spring Boot Configuration: Service Bind and End-User Bind Are Two Distinct Identities

An application usually has at least two flows:

```text
FLOW A — application accesses directory
  Spring Boot -> ContextSource configured service DN/password
              -> LDAP Bind
              -> Search / Read / Modify / Add

FLOW B — user authentication
  username -> search DN via service context
           -> create context with user DN + user password
           -> user's LDAP Bind
           -> authentication outcome
```

Example service account configuration:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

`spring.ldap.username`/`password` are the credentials the application uses to acquire contexts via `ContextSource`. They are not the password of a newly created user and must never be returned to clients.

### 7.1. One Service Account per Role

In larger systems, you can separate:

| Identity | Purpose | Suggested Permissions |
| --- | --- | --- |
| `svc-directory-reader` | Look up DNs and read authorized data. | Search/Read within business subtrees. |
| `svc-directory-writer` | Create/modify/delete entries per use case. | Add/Modify/Delete restricted by OU/attribute. |
| End user | Authenticate with their own password. | Directory rights per user/ACL; not used for entry writes. |

Never use a service account with directory-wide administrative rights to check every user's password when a proper authentication flow is available. Never store end-user passwords in databases/logs or reuse user passwords for CRUD operations.

### 7.2. When Binding a Context Does Not Prove a Connection Is Open

The JNDI provider may defer opening the socket until the context executes an operation. Consequently:

- `new InitialDirContext(env)` may construct the context object before any real network I/O happens.
- `source.getContext(userDn, password)` creates a context with the supplied credentials, yet actual connection timing may be lazy depending on the provider.
- A subsequent LDAP operation may trigger the `BindRequest`, `SearchRequest`, or a connection error.

If a health check is needed, execute a lightweight read with a timeout; never rely solely on a constructor not throwing an exception.

## 8. Distinguishing `bind`, `rebind`, `unbind`, and `modify`

Method names look similar, yet their semantics differ:

| API | Meaning in JNDI/Spring LDAP | Typical LDAP Impact |
| --- | --- | --- |
| `getContext(principal, credentials)` | Obtain a context using the specified identity. | LDAP Bind to authenticate the connection, possibly executed lazily. |
| `DirContext.bind(name,obj,attrs)` | Create a new binding/entry at the name. | LDAP Add. |
| `LdapTemplate.bind(...)` | Create an entry from DN and attributes/ODM context. | LDAP Add. |
| `Context.rebind(...)` | Reassign the binding, replacing the old binding per naming semantics. | Provider may execute multiple operations; not a protocol `BindRequest`. |
| `Context.unbind(name)` | Remove the binding at the name. | LDAP Delete for the corresponding entry. |
| `LdapTemplate.modifyAttributes(...)` | Change attributes of an existing entry. | LDAP Modify. |
| `LdapTemplate.rename(oldDn,newDn)` | Change RDN/parent DN. | LDAP Modify DN. |

### 8.1. `rebind` Does Not Mean "Re-Bind the Connection"

`Context.rebind` belongs to the naming API. In the LDAP provider, LDAP has no protocol operation named `RebindRequest`; the provider must implement "overwrite binding" semantics using appropriate LDAP operations.

Depending on the provider and object type, this may be equivalent to deleting the old entry and adding a new one, or handled differently. **Never** assume `rebind` is an atomic LDAP `ModifyRequest` for updating a few attributes. To update attributes, use `modifyAttributes` or an ODM update API with a clear contract.

Because `rebind` can affect identity/metadata/operational attributes and leave a gap between delete and add, do not use it as an ad-hoc "upsert" for production users.

### 8.2. `unbind` Means Delete, Not Closing the Context

There are two distinct ways of closing/removing:

- `context.close()` closes the **context/connection** and releases client resources.
- `ldapTemplate.unbind(dn)` requests deleting the **entry** at DN.

Never call `unbind` to "close an LDAP session". Closing a context does not delete an entry, and unbinding an entry is not closing the socket context of another object.

## 9. CRUD in Spring Data LDAP: Creating Entries Differs from Authentication

A repository:

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
}
```

Standard CRUD methods mean:

```java
repository.save(person);       // Create/update entity per repository contract.
repository.findById(dn);       // Read entry by DN.
repository.deleteById(dn);     // Delete entry.
```

`save` is not a `BindRequest` to authenticate a user. `findById` does not verify a user's password. `deleteById` does not merely disable an account. Repositories operate on **entry data** using the configured context.

### 9.1. Password Verification Is Not Entry Creation

If the use case is "user logs in with username/password", never call:

```java
// Wrong purpose: this creates an entry, not authentication.
ldapTemplate.bind(userDn, null, userAttributes);
```

Instead, resolve the user's DN and use the user's credentials to run an application-supported authentication flow. In Spring Security, use LDAP authentication components appropriate for your version; never build your own password comparison by reading `userPassword`, as this attribute is typically protected, hashed, and governed by server policies.

### 9.2. Creating an Entry Does Not Automatically Provision a Password

An `inetOrgPerson` entry can be created with `uid`, `cn`, `sn`, and `mail` without `userPassword`, depending on schema/policy. That entry existing **does not mean** the user can bind with an expected password.

If the application needs to provision credentials, follow a directory-supported password management workflow, including:

- Password/encoding/hash policies and modification permissions.
- Password Modify Extended Operation if applicable.
- Mandatory TLS and zero credential logging.
- Testing real authentication after provisioning in a test directory.

Never write plaintext passwords directly to `userPassword` unless server policy/documentation explicitly confirms the allowed mechanism; never store passwords in logs or response DTOs.

## 10. Common Errors and How to Distinguish Them

| Exception/Result | Context | Typical Meaning |
| --- | --- | --- |
| LDAP `invalidCredentials` (49) | Protocol Bind | Rejected DN/credentials, account policy, or wrong credentials. |
| LDAP `strongerAuthRequired` (8) | Bind or op requiring stronger protection | Server requires a stronger auth/connection protection mechanism, e.g., TLS per policy. |
| LDAP `authMethodNotSupported` (7) | Protocol Bind | Server does not support the client's chosen authentication mechanism. |
| `NameAlreadyBoundException` / LDAP `entryAlreadyExists` (68) | JNDI/Spring naming bind | Target DN for creation already holds an entry. |
| LDAP `noSuchObject` (32) | Add/Modify/Search | Parent/base DN does not exist or DN is wrong. |
| LDAP `objectClassViolation` (65) | Add/Modify | Entry fails `objectClass` rules, misses `MUST`, or contains disallowed attributes. |
| LDAP `invalidAttributeSyntax` (21) | Add/Modify | Value violates schema syntax. |
| LDAP `insufficientAccessRights` (50) | Add/Modify/Delete | Bind identity lacks ACLs for the operation. |
| `CommunicationException` | Any operation | DNS, TCP, TLS, timeout, or server unavailable; not synonymous with wrong credentials. |

### 10.1. Distinguishing Wrong Credentials from Non-Existent DN

Some servers deliberately return limited authentication error details so attackers cannot tell whether an account exists. Therefore, never build security logic relying on the server's diagnostic message text. Record error details in controlled internal logs; external login responses should not reveal whether a username is valid.

### 10.2. Distinguishing Add Failure from Bind Failure

For example:

- `invalidCredentials` during Bind: check credentials, principal DN, account lock/expiry, TLS, and authentication mechanism.
- `entryAlreadyExists` during Add: check whether the new DN already exists and avoid blind duplicate-entry retries.
- `objectClassViolation` during Add: check schema, MUST/MAY, naming attribute, and attribute syntax.
- `insufficientAccessRights` during Add: check ACLs of **the writing service account**, rather than switching to the user's password.

Do not catch all errors and return "login failed" or "user already exists"; classify by the exact operation executed.

## 11. Security: Bind and Add Have Different Risks

### 11.1. Protecting Protocol Bind Passwords

Simple Bind sends credentials in recoverable form if the transport channel is unprotected. Therefore:

- Use properly configured LDAPS or StartTLS.
- Verify the certificate chain using a truststore and hostname/SAN validation.
- With StartTLS, complete the TLS handshake before sending Simple Bind.
- Never fall back to plaintext `ldap://` when TLS fails.
- Never log `Context.SECURITY_CREDENTIALS`, bind passwords, or raw environments.
- Bound connect/read timeouts and close contexts properly.

### 11.2. Protecting the Add Operation

Creating entries also requires protection:

- Grant the application's bind principal Add rights only in authorized OUs.
- Never let HTTP callers supply raw DNs or freely choose `objectClass`.
- Use `LdapNameBuilder` to construct DNs and `LdapQueryBuilder` to build filters.
- Validate attributes against schema and business rules before sending.
- Prevent duplicate DNs and handle retries after timeouts carefully.
- Audit who provisioned entries and in which branch.

### 11.3. Never Let User Contexts Leak into the Service Connection Pool

When using `ContextSource.getContext(userDn, password)` to authenticate a user:

- Close the context immediately when finished.
- Never store a user context in a singleton bean or long-lived thread-local.
- Never return a user context to the service account pool.
- Never mutate authentication state on a context currently used by another request.
- Avoid retaining user passwords after the authentication result is determined.

A context bound as identity A must never be used as identity B's context. Pooling must respect principals/credentials and validation settings.

### 11.4. Never Read `userPassword` to Compare It

The `userPassword` attribute may be ACL-protected, hashed, and governed by password policies. Applications should never read hashes and compare passwords themselves. Use Bind/authentication mechanisms so the server verifies credentials. When provisioning or changing passwords, use server-supported mechanisms over TLS.

## 12. Example Separating Provisioning and Authentication Flows

A service creating new accounts and a service authenticating users may share the same directory while having distinct responsibilities:

```text
FLOW A — provisioning
  Admin request
      |
      v
  Validate actor and attributes
      |
      v
  Build DN and objectClass
      |
      v
  Service account Bind
      |
      v
  LDAP AddRequest via LdapTemplate.bind
      |
      v
  Entry created

FLOW B — login
  Username/password
      |
      v
  Search DN via reader service context
      |
      v
  Resolve one user DN
      |
      v
  BindRequest with user's own credential
      |
      v
  Authentication result
```

Both branches may point to the same LDAP endpoint yet **do not share credentials**:

- The provisioning branch uses a service account with Add permissions.
- The login branch uses a service context to look up the DN, then authenticates with the user's credentials.
- If provisioning includes setting a password, that is a separate workflow, not synonymous with Adding the entry.

## 13. Integration Tests: Proving the Two Different Meanings

Mocked unit tests can verify method calls, yet cannot prove actual protocol operations. Write integration tests against a test LDAP directory with appropriate TLS, schema, and ACLs.

### 13.1. Testing Add via `LdapTemplate.bind`

```java
package com.example.directory;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class LdapBindSemanticsIT {

    @Autowired
    private LdapTemplate ldap;

    @Test
    void bindWithAttributesCreatesAnEntry() {
        String uid = "lab" + UUID.randomUUID()
            .toString().replace("-", "").substring(0, 12);
        Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

        Attributes attrs = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);
        attrs.put("uid", uid);
        attrs.put("cn", "Lab User " + uid);
        attrs.put("sn", "User");

        boolean created = false;
        try {
            ldap.bind(dn, null, attrs);
            created = true;

            assertThat(ldap.lookup(dn)).isNotNull();
            assertThatThrownBy(() -> ldap.bind(dn, null, attrs))
                .isInstanceOf(NameAlreadyBoundException.class);
        } finally {
            if (created) {
                ldap.unbind(dn);
            }
        }
    }
}
```

This test demonstrates **naming bind creating an entry**. It assumes the DN does not yet exist, `ou=people` exists, and the account configured in `ContextSource` has Add/Delete permissions on the test fixture. In multi-worker CI, generate random UIDs to avoid collisions and clean up fixtures in the test directory.

### 13.2. Testing Authenticated Context Does Not Create an Entry

A separate integration test uses a **pre-provisioned** user DN and test credentials:

```java
package com.example.directory;

import static org.assertj.core.api.Assertions.assertThat;

import javax.naming.directory.DirContext;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;

@SpringBootTest
class UserAuthenticationContextIT {

    @Autowired
    private BaseLdapPathContextSource contextSource;

    @Value("${directory.test-user.dn}")
    private String userDn;

    @Value("${directory.test-user.password}")
    private String password;

    @Test
    void getContextUsesTheSuppliedUserIdentity() throws Exception {
        DirContext userContext =
            contextSource.getContext(userDn, password);
        try {
            // Only verifies that the context was created with user credentials.
            // Does not create an entry or write attributes.
            assertThat(userContext).isNotNull();
        } finally {
            userContext.close();
        }
    }
}
```

Notes:

- `userDn`/`password` are dedicated fixtures in test secret configuration; never use production accounts.
- Depending on the provider, creating a context may not open the connection immediately. To prove a `BindRequest` was sent and accepted, execute an allowed operation or inspect test server logs/traces; never mistake a constructor returning an object for proof that a network handshake completed.
- Never call `ldap.bind(dn, null, attrs)` in this test: that creates an entry rather than authenticating a user.

### 13.3. Test Matrix

| Test | Action | Expected Result |
| --- | --- | --- |
| Bind with valid credentials | `ContextSource.getContext(userDn,password)` | Authenticated context can be created; verify actual Bind via op/trace if needed. |
| Bind with wrong password | `ContextSource` with wrong credentials | Authentication rejected; no new entry created. |
| Anonymous bind disallowed by policy | Anonymous context | Server rejects or restricts per configuration. |
| Add new DN | `LdapTemplate.bind(dn,null,attrs)` | Entry appears on server. |
| Add duplicate DN | Call bind a second time | `entryAlreadyExists`/`NameAlreadyBoundException`; old entry not overwritten. |
| Add `person` missing `sn` | Send attributes missing `MUST` | Rejected by schema. |
| Add under missing parent | DN with non-existent parent OU | `noSuchObject`. |
| Add with read-only bind account | Service account lacks Add rights | `insufficientAccessRights`. |
| Close authenticated context | `context.close()` | Releases client resources; entry still exists. |
| Unbind entry | `ldapTemplate.unbind(dn)` | Entry is deleted; does not close another authenticated context. |
| Rebind existing entry | `rebind` per provider | Verify exact semantics; do not assume atomic Modify. |

## 14. Diagnose by Operation, Not by Method Name

When an error occurs, first ask: **is the client authenticating a connection or adding an entry?**

```text
If the code calls:
  source.getContext(principal, credentials)
    -> inspect Bind: principal, credentials, mechanism, TLS, account state.

If the code calls:
  ldapTemplate.bind(dn, null, attributes)
    -> inspect Add: DN, parent, objectClass, MUST/MAY, syntax, ACL.
```

### 14.1. Bind Errors

| Symptom | Check |
| --- | --- |
| `invalidCredentials` | Is principal DN right? Is password/secret right? Account locked/expired? |
| `strongerAuthRequired` | Is Simple Bind running over plaintext? Does server require TLS/SASL? |
| `authMethodNotSupported` | Is the Bind mechanism supported by the server? |
| `CommunicationException` | DNS/TCP/TLS/timeout; distinguish from wrong credentials. |
| Service account Bind works, user Bind fails | Was user DN looked up accurately? User password/account policy? |

### 14.2. Add Errors

| Symptom | Check |
| --- | --- |
| `entryAlreadyExists` | Target DN already exists; handle idempotency, do not overwrite. |
| `noSuchObject` | Does parent OU/base DN exist? Relative DN vs. full DN? |
| `objectClassViolation` | Are all `MUST` attributes present? Valid/allowed `objectClass`? |
| `invalidAttributeSyntax` | Does value conform to syntax/schema? |
| `insufficientAccessRights` | Does the service account have Add permission in that OU? |
| `constraintViolation` | Cardinality, naming rules, or server policy. |

Never turn an Add error into "wrong password" and never turn a Bind error into "user already exists".

## 15. Special Notes on Pooling and Authentication State

Connection pooling can reuse LDAP connections to cut TCP/TLS/Bind overhead. However:

- A connection holds the **authentication state** of the bound principal.
- An end-user context must never be returned to the service account pool if the pool does not isolate identities properly.
- If the application changes the Bind identity on a shared connection, other requests can be affected.
- Pool validation may issue extra Search/Bind calls; measure and configure appropriately.
- When user credentials change or an account is locked, an already-open context does not automatically reflect every policy change; manage lifecycle and authorization in the application.

With a single fixed service account, pooling may fit well. With **per-user bind identities**, carefully evaluate isolation, thread safety, and credential handling; never casually share the same pool as single-service-principal setups.

## 16. Design Checklist

Before writing code containing the word `bind`, confirm:

- [ ] Is this an **LDAP protocol Bind** to authenticate, or a **naming bind** to create an entry?
- [ ] If authenticating, which principal is used: service account or end user?
- [ ] If creating an entry, was the target DN built safely with `LdapNameBuilder`?
- [ ] Does the parent DN exist and match `ContextSource.base`?
- [ ] Have `objectClass`, `MUST`/`MAY`, syntax, and `SINGLE-VALUE` been verified?
- [ ] Does the service account have the exact Add/Read/Modify ACLs needed?
- [ ] Is Simple Bind protected by LDAPS/StartTLS with hostname verification?
- [ ] Are passwords/secrets kept out of hardcoding, logs, and caches?
- [ ] Are authentication errors separated from Add/schema/ACL/network errors?
- [ ] Is `context.close()` distinguished from `unbind(entryDn)`?
- [ ] Is `rebind` avoided as an assumed safe Modify unless provider semantics are verified?
- [ ] Are there separate integration tests for Bind and Add against a test directory?

## 17. Practice Exercises

1. Explain why both `contextSource.getContext(dn,password)` and `ldapTemplate.bind(dn,null,attrs)` contain the word `bind`, yet one authenticates while the other creates an entry.
2. Draw a sequence diagram showing TCP, TLS, `BindRequest`, `AddRequest`, and `AddResponse` for creating a user with a service account.
3. A developer calls `InitialDirContext.bind` to "verify a user's password". Identify the actual protocol operation and fix the flow.
4. Design a user provisioning service using `LdapTemplate.bind`; list the required DN, `objectClass`, `MUST` attributes, and ACLs.
5. Design a login flow: look up the DN by UID with a service account, then Bind with the user's credentials. Which error types must be classified?
6. Why does a successful `ldapTemplate.bind` not guarantee the user can log in? List password policy and auth factors.
7. Compare `bind`, `rebind`, `unbind`, `modifyAttributes`, and `rename`. Which APIs correspond to Add, Delete, Modify, and Modify DN?
8. An Add operation times out. Why can you not retry indefinitely? How do you check whether the entry was created before retrying?
9. Why should you not read `userPassword` and compare it against the string submitted by the user? Propose an appropriate authentication approach.
10. Explain why a successful Bind does not automatically grant Search/Read/Add permissions.
11. Design a test proving `context.close()` does not delete the entry, whereas `unbind(dn)` deletes the entry.
12. If an application shares one context pool between a service account and end users, analyze the risks of mis-shared authentication state.

## 18. References

- [RFC 4511 — Lightweight Directory Access Protocol: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): `BindRequest`/`BindResponse`, `AddRequest`/`AddResponse`, Modify, Delete, and result codes.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): Simple Bind, SASL, TLS, and credential protection.
- [Oracle Java SE 17 — Context](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/Context.html): naming `bind`, `rebind`, `unbind`, and `close`.
- [Oracle Java SE 17 — DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html): `bind(Name,Object,Attributes)` and directory operations.
- [Oracle JNDI LDAP — Authentication](https://docs.oracle.com/javase/jndi/tutorial/ldap/security/auth.html): configuring principal, credentials, and authentication mechanisms.
- [Oracle JNDI LDAP — SSL](https://docs.oracle.com/javase/jndi/tutorial/ldap/security/ssl.html): LDAPS/JSSE and truststores.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `bind`, `rebind`, `unbind`, `create`, and LDAP operations.
- [Spring LDAP — ContextSource Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, service credentials, and context creation.
- [Spring LDAP — ODM](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@DnAttribute`, `@Attribute`, and entity creation.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): `LdapRepository` and entry CRUD.
- [Spring Security LDAP](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): LDAP authentication, Bind authentication, and security configuration.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entries, attributes, schema, `objectClass`, and naming.
- [RFC 4514 — LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514) and [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515): properly escaping DNs and filters.
