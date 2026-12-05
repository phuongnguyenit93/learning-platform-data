# Anonymous Bind and Conditions for Permitted Use

## Learning Objectives

In the **SPRING_LDAP** module, a Java application accesses a directory service via `ContextSource`, `LdapTemplate`, `LdapClient`, or LDAP ODM. A critical decision right at the connection configuration step is: **should the application be allowed to query LDAP without supplying an identity and password?**

**Anonymous bind** allows a client to establish an anonymous access state with the LDAP server. It is a valid protocol mechanism, but **it does not mean free read access to the entire directory**. The server decides which entries, attributes, and operations an anonymous identity may use according to access policies. Misusing anonymous bind in authentication features, reading personal data, or updating entries can create serious flaws.

After this lesson, you will be able to:

1. Explain **anonymous bind**, **unauthenticated simple bind**, and **name/password simple bind**, along with the key differences among them.
2. Identify cases where anonymous read is allowed and the mandatory conditions regarding data, ACLs, query scope, TLS, and load limits.
3. Configure `LdapContextSource.setAnonymousReadOnly(true)` in Spring LDAP and understand how it affects read-only contexts.
4. Use `ldapwhoami`, `ldapsearch`, and `LdapTemplate` to verify the actual permissions of an anonymous connection.
5. Distinguish empty results, permission denials, bind errors, connection errors, and TLS errors; test to avoid turning errors into valid-looking results.
6. Choose a service account or another authentication mechanism when business requirements do not fit anonymous access.

## 1. What is anonymous bind?

LDAP (*Lightweight Directory Access Protocol*) defines the **Bind** operation to establish the authentication/authorization state of a connection. In simple Bind, RFC 4513 distinguishes three cases:

| Mechanism | Name (DN) sent on bind | Password sent on bind | Authentication state |
| --- | --- | --- | --- |
| **Anonymous simple bind** | Empty | Empty | Anonymous |
| **Unauthenticated simple bind** | **Non-empty** | **Empty** | Still anonymous; does not prove the DN was authenticated |
| **Name/password simple bind** | Non-empty DN | Non-empty password | May authenticate the identity if the server validates credentials successfully |

Protocol-level example:

```text
Anonymous:
Bind name = ""
Bind password = ""
=> Connection is in anonymous access state

Unauthenticated simple bind:
Bind name = "uid=lan,ou=People,dc=example,dc=org"
Bind password = ""
=> Still in anonymous state if accepted by the server

Name/password simple bind:
Bind name = "uid=lan,ou=People,dc=example,dc=org"
Bind password = "<actual password>"
=> Server checks credentials and establishes corresponding permissions
```

The easiest mistake to make: **a non-empty DN paired with an empty password is not a successful login as that DN**. With *unauthenticated simple bind*, the server may respond with success while the connection still holds only anonymous privileges. RFC 4513 recommends that servers reject this mechanism by default due to the risk of applications believing the user was authenticated.

Therefore, the login interface and authentication flow must **reject empty passwords before requesting an LDAP Bind**. Never rely solely on a success return code from a passwordless Bind to grant access.

### 1.1. Bind, search, and authorization are separate concerns

- **Bind:** establishes the authentication/authorization state of the LDAP connection.
- **Search:** queries entries matching a base DN, scope, and filter.
- **Access control (ACL):** defines which entries/attributes the current identity can view or modify.
- **Authorization in the application:** decides which application functions an end user is allowed to call.

A connection may bind anonymously without being allowed to read the `ou=People` branch. An anonymous connection might also be permitted to read a few public attributes in a dedicated branch, such as a service directory or a contact list intentionally published by its owner.

**Never infer that “bind succeeded” means “search succeeded”, or that “search returned results” means “the user is logged in”.**

## 2. When is anonymous bind actually permitted?

Some directory servers are configured to allow **limited public reads**, such as service capability metadata, test fixtures, or a portion of the directory tree intentionally designed for broad publication.

Potentially suitable scenarios:

| Scenario | Can anonymous bind be used? | Conditions |
| --- | --- | --- |
| Reading server capability info at **Root DSE** | **Possible** | Server allows it; read only needed attributes; do not assume every deployment exposes it |
| Looking up an organization's public directory | **Possible** | Explicit decision to publish the data; ACL restricts strictly to public entries/attributes |
| Reading public, rarely changing service configuration | **Possible** | Non-secret data; scope and request volume are bounded |
| Hands-on lab with a dedicated LDAP server | **Possible** | Synthetic fixtures, configured ACLs, and controlled testing |
| Authenticating users with passwords | **No** | Requires valid credential/SSO verification; never treat anonymous bind as authentication |
| Reading personal profiles, private phone numbers, sensitive groups | **Typically no** | Use an appropriately authorized identity and data protection policies |
| Creating, modifying, renaming DNs, deleting entries | **Should not** | Use a least-privilege administrative identity; server must deny anonymous writes |
| Syncing internal data with access controls | **Should not** | Use a service identity and task-scoped authorization |

In practice, choosing anonymous access is not just a client configuration setting. You must answer **all** of the following questions:

1. **Is the data authorized to be published to unauthenticated users?** Simply residing in LDAP does not make information public.
2. **Does the server enable this mechanism?** Many systems restrict or disable anonymous search.
3. **Do ACLs restrict precisely to the public branch and attributes?** Not merely hidden in the UI, but enforced on the server.
4. **Do you need to identify who is accessing?** If per-user auditing, per-user quotas, or per-user permission policies are required, anonymous is usually insufficient.
5. **Are entry counts, timeouts, rates, and query complexity bounded?** Public data can still be scraped or abused to exhaust resources.
6. **Are transport and server identity protected?** Use LDAPS or StartTLS with verified certificates when the environment requires confidentiality and integrity protection.

If any condition is not met, choosing a **restricted-read service account** or an appropriate identification mechanism is usually safer and easier to govern.

### 2.1. Root DSE is a special case

**Root DSE** (*Root Directory Specific Entry*) is the special entry at the **empty base DN** (`""`), typically exposing server capability metadata such as `namingContexts`, `supportedLDAPVersion`, or supported controls/extensions.

Some servers allow querying the Root DSE anonymously so clients can discover connection capabilities. However:

- Not every server publishes the same attributes.
- Permission to read the Root DSE may differ from permission to read user data.
- Successfully reading the Root DSE **does not prove** permission to browse the `ou=People` branch.
- For APIs with `ContextSource.base`, check how empty names/Root DSE are represented for your version and query method; operations from a context with a base already configured may require special handling.

## 3. Permission design: example of public vs. internal branches

Suppose the DIT is designed as:

```text
dc=example,dc=org
├── ou=PublicDirectory
│   ├── uid=contact01
│   └── uid=contact02
├── ou=People
│   ├── uid=lan
│   └── uid=mai
└── ou=Services
    └── cn=svc-reader
```

The organization allows publishing names and work email addresses under `ou=PublicDirectory` while keeping other attributes in the personnel branch internal.

**Desired** permission matrix:

| Action | Anonymous | Read-only service account | Write-enabled admin |
| --- | --- | --- | --- |
| Read `cn`, `mail` of `ou=PublicDirectory` | Allowed if publication policy permits | Depends on ACL | Depends on ACL |
| Read `telephoneNumber` or private data | Denied | Only when explicitly granted | Per task |
| Browse all of `ou=People` | Denied | Only required branches/attributes | Per task |
| Add, modify, delete entries | Denied | Denied | Only within granted scope |
| Bind with user identity and verify password | Must not be replaced by anonymous | May use search to help find DN | Must follow proper authentication flow |

This is a **target policy matrix**, not automatic LDAP behavior. How ACLs are written varies among OpenLDAP, Active Directory, and other products. **Setting `setAnonymousReadOnly(true)` on the client does not create or alter server ACLs.**

Data that looks public in isolation can still carry sensitive meaning when combined: group lists, internal emails, organizational positions, or profile photos can reveal staffing structure. Review the published dataset before designing anonymous access.

## 4. Configuring anonymous read-only with Spring LDAP

Spring LDAP provides **`org.springframework.ldap.core.support.LdapContextSource`**, extending `AbstractContextSource`. According to Spring LDAP documentation, by default `ContextSource` creates **authenticated** contexts for both read and write operations. When calling:

```java
source.setAnonymousReadOnly(true);
```

the **read-only context** is created using an anonymous environment. This does not make every LDAP operation anonymous, nor does it guarantee operations are actually read-only if server ACLs are misconfigured.

### 4.1. Configuring a dedicated `ContextSource` for public data

The example below uses Spring Java Configuration. Assume the test server allows anonymous search on `ou=PublicDirectory` and the JVM has a truststore trusting the LDAPS certificate:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
class PublicLdapConfiguration {

    @Bean("publicContextSource")
    LdapContextSource publicContextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setAnonymousReadOnly(true);
        // Do not configure userDn/password for an anonymous read-only context.
        return source;
    }

    @Bean("publicLdapTemplate")
    LdapTemplate publicLdapTemplate(
            @Qualifier("publicContextSource") ContextSource source) {
        return new LdapTemplate(source);
    }
}
```

**Intended usage:** the `publicLdapTemplate` bean is strictly for searching/looking up public data. Omitting `userDn` and `password` alongside `anonymousReadOnly=true` must be verified against the target server. Do not share this bean for user authentication flows or write operations.

When `LdapContextSource` is managed as a Spring bean, the framework invokes the initialization callback after setting properties. If instantiating manually outside the Spring container, call `afterPropertiesSet()` before use according to the class contract.

### 4.2. Searching only within the public branch

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

@Service
class PublicDirectoryService {
    private final LdapTemplate ldap;

    PublicDirectoryService(
            @Qualifier("publicLdapTemplate") LdapTemplate ldap) {
        this.ldap = ldap;
    }

    List<String> findPublicDisplayNames(String uid) {
        return ldap.search(
                query().base("ou=PublicDirectory")
                        .searchScope(SearchScope.SUBTREE)
                        .attributes("cn")
                        .where("objectClass").is("inetOrgPerson")
                        .and("uid").is(uid),
                (Attributes attrs) -> firstString(attrs, "cn"));
    }

    private static String firstString(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null || attribute.size() == 0) {
            return null;
        }
        Object value = attribute.get();
        return value instanceof String ? (String) value : null;
    }
}
```

In the example, `base("ou=PublicDirectory")` is a **relative DN** under `dc=example,dc=org` set on `ContextSource`. `LdapTemplate.search` uses the read-only context, so the anonymous read-only configuration applies here.

Two important points:

- **Select the right attributes:** request only `cn` to avoid fetching data not needed by the feature. If the mapper needs `uid` or `mail`, add them explicitly to `attributes(...)`.
- **Never build filters by concatenating input strings:** `LdapQueryBuilder` handles passing values into filters in the proper context. If constructing dynamic DNs, use `LdapNameBuilder` because DN escaping rules differ from filter escaping rules.

### 4.3. When reading with a service account and writing with another account

When an application has both public and internal features, draw boundaries with **clearly named configuration beans** and inject them into the appropriate services:

```text
PublicDirectoryService
   -> publicLdapTemplate
      -> publicContextSource (anonymous read)

InternalDirectoryService
   -> serviceLdapTemplate
      -> serviceContextSource (service DN + secret)

AdministrationService
   -> adminContextSource with restricted write permissions, used only in admin features
```

A single `ContextSource` can also be configured with a service account and `anonymousReadOnly=true` so read operations use an anonymous context while operations needing a read-write context use the configured identity. However, this setup is **error-prone** if developers assume every search runs with the service account's permissions. In multi-team systems, separate beans usually provide clearer control and testing.

Do not assume the method name `getReadOnlyContext()` is a server-enforced write-blocking mechanism. **Only server ACLs and application policy determine which operations are actually permitted.**

### 4.4. XML configuration and Boot properties

In Spring LDAP XML configuration, `anonymous-read-only="true"` can be used **together with service account info**: read operations use an anonymous context, while operations requiring a read-write context use the configured identity. The following example illustrates a hybrid configuration and is only appropriate when permission policies allow it:

```xml
<ldap:context-source
    id="hybridContextSource"
    url="ldaps://ldap.example.org:636"
    base="dc=example,dc=org"
    username="cn=svc-writer,ou=Services,dc=example,dc=org"
    password="${ldap.service.password}"
    anonymous-read-only="true"/>
```

In XML, `ldap.service.password` must resolve from a protected configuration/secret source; never put real passwords in source code. The project must declare the Spring LDAP namespace/schema and verify bean initialization for the version in use. Hybrid configuration is unsuitable if a developer could accidentally invoke write operations on the privileged context; in large projects, separating public and internal beans is usually easier to govern.

Do not assume that simply leaving `spring.ldap.username` and `spring.ldap.password` blank in Spring Boot automatically produces an anonymous read-only configuration. **Spring Boot properties and the `anonymousReadOnly` property are not the same setting**; check your auto-configuration version and declare an explicit bean when needed.

## 5. Verifying with `ldapwhoami` and `ldapsearch`

Sending an anonymous request from a client **does not prove** the directory server permits reading. Test each operation and observe actual permissions using the same URL, base DN, filter, and attributes the application plans to use.

The commands below assume a test server at `ldap.example.org` with LDAPS, a certificate trusted by the client, and appropriate data.

### 5.1. Checking the connection identity

```bash
ldapwhoami -x -H ldaps://ldap.example.org:636
```

`-x` specifies simple authentication. Without `-D` and `-W`, this command checks the connection in an anonymous state according to the LDAP tool's default behavior. The Who Am I result may be empty or formatted differently depending on the server; **do not interpret a zero exit code as proof that a user was authenticated**.

To compare against a service account:

```bash
ldapwhoami -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" \
  -W
```

The service account needs valid credentials. `-W` prompts for the password interactively, avoiding putting secrets directly into shell history. If the output/identity differs between the two runs, that aligns with two different permission contexts; you must still verify ACLs per branch.

### 5.2. Testing Root DSE with an empty base

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -b "" -s base "(objectClass=*)" \
  namingContexts supportedLDAPVersion
```

Requesting `-b ""` and `-s base` targets the Root DSE. The server may return some attributes, deny access, or omit specific fields. This tests **public discovery capability**, not that the entire directory can be searched.

### 5.3. Testing public and restricted branches

```bash
# Search entries in the branch designed to be public.
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -b "ou=PublicDirectory,dc=example,dc=org" \
  -s sub "(&(objectClass=inetOrgPerson)(uid=contact01))" \
  cn mail

# Verify that anonymous access does not expose internal profiles.
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -b "ou=People,dc=example,dc=org" \
  -s sub "(uid=lan)" \
  cn mail telephoneNumber
```

The goal of the second test is to **verify the defined ACL boundary**, run strictly against authorized test data, accounts, and servers. Depending on the directory server, insufficient permissions may manifest as an error, empty results, or hidden attributes. **Do not conclude that an entry does not exist simply because an anonymous search cannot see it.**

Do not scan the entire public branch on a production server with overly broad filters. Constrain base DN, scope, result count, and timeout to avoid unnecessary load.

### 5.4. Comparing results with a service account

To determine whether an issue is caused by data or ACLs, run the same filter using a service account authorized to read that branch. If the service account sees the entry while anonymous does not, that is meaningful evidence of a permission or visibility policy difference. Still check server/ACL logs for a definitive conclusion, as referrals, schemas, limits, and deployment details also play a role.

## 6. Do not confuse anonymous bind with a “forgotten password”

A common bug occurs when an application has a `userDn` configured, but the environment variable holding the password is missing or empty:

```java
String serviceDn =
        "cn=svc-reader,ou=Services,dc=example,dc=org";
String servicePassword = System.getenv("LDAP_BIND_PASSWORD");

// Dangerous if an empty credential is passed along without validation.
source.setUserDn(serviceDn);
source.setPassword(servicePassword);
```

In LDAP, a simple bind request with a **non-empty** DN and an **empty** password may be treated as an **unauthenticated simple bind**. Under RFC 4513, when a server permits this operation, a successful result can still establish an **anonymous authorization state** without verifying the DN.

Do not handle configuration errors by automatically “falling back” to anonymous:

```java
String servicePassword = System.getenv("LDAP_BIND_PASSWORD");
if (servicePassword == null || servicePassword.isBlank()) {
    throw new IllegalStateException(
            "LDAP service credential is missing");
}

source.setUserDn(
        "cn=svc-reader,ou=Services,dc=example,dc=org");
source.setPassword(servicePassword);
// Service account configuration: do not enable anonymousReadOnly.
```

**Fail-closed principle:** If a feature requires authenticating with a service account or user account, a missing credential is a configuration/authentication error; never silently fall back to an anonymous state and continue as if it succeeded.

In a login flow:

```java
if (password == null || password.isEmpty()) {
    throw new IllegalArgumentException(
            "Password must not be empty");
}
// Only after this step should you invoke the appropriate authentication mechanism.
```

Do not blindly use `isBlank()` as a substitute for the directory server's password policy: if the application forbids whitespace-only passwords, that is an **additional product rule**; checking `isEmpty()` is the core check to block simple binds with a zero-length password.

### Does anonymous bind prove the connection is secure?

No. The term “anonymous” describes **identity/authorization**, whereas TLS describes **transport security and server identity**:

| Dimension | Question | Control |
| --- | --- | --- |
| **Identity** | Who has the client proven to be? | Bind/password, SASL, SSO, or anonymous |
| **Transport** | Is the client talking to the right server over a protected channel? | TLS with verified certificate and hostname |
| **Access control** | What can the current identity read/modify? | LDAP ACLs, application policy |
| **Scope & load** | Where does the query go, how much data does it fetch? | Base DN, scope, filter, size/time limit, rate limit |

You can use anonymous bind over **LDAPS**: the user remains anonymous to the directory, while the connection to the server is encrypted and verified. Conversely, a password bind over an unprotected channel can expose credentials.

## 7. TLS and pooling for anonymous connections

**LDAPS** typically runs on port 636, establishing TLS from the start. **StartTLS** is typically used on LDAP port 389 to upgrade the connection before exchanging sensitive data/credentials.

Even for anonymous access, TLS remains valuable:

- Prevents network eavesdroppers from reading or altering lookup results if the data requires protection.
- Verifies that the client is connecting to the legitimate directory server.
- Reduces the risk of LDAP results being tampered with in transit.

TLS **does not** turn an anonymous client into an authenticated user. Whether anonymous is allowed to read an entry is still decided by the server's authorization mechanism.

### 7.1. Certificates must be verified

When configuring `ldaps://...`, ensure the JVM has an appropriate truststore and validates certificates against the hostname. Never use a trust manager that accepts all certificates or disable hostname verification just to bypass handshake errors.

With StartTLS, the connection logic must complete the TLS upgrade **before** sending a password over simple bind. Spring LDAP provides `DirContextAuthenticationStrategy` implementations for TLS in supported versions, but you must verify the exact mechanism and test against the target server.

### 7.2. Pooling does not mean “anonymous and safe”

Connection/context pooling helps reduce connection setup overhead for certain workloads. However, it requires strict controls:

1. **Context identity:** avoid mixing anonymous contexts with contexts bound using service/user credentials.
2. **TLS lifecycle:** especially with StartTLS, do not enable native JNDI pooling arbitrarily when the TLS flow does not support it.
3. **Access permissions:** a pooled context must never carry permissions different from what the caller expects.
4. **Load quotas:** a pool does not replace query limits or rate limits on the server/client.
5. **Stale connections:** idle timeouts, server restarts, and reconnection errors must be handled.

Specifically, Spring LDAP documentation advises against combining native LDAP connection pooling with Spring LDAP's TLS mechanisms without thorough verification. Pooling for anonymous reads also requires concrete measurement before enabling.

## 8. Query quotas matter even more when callers are unauthenticated

Anonymous searches can be invoked without a specific LDAP identity for per-user throttling. Thus, a directory containing public data is still exposed to repeated scraping or overload.

A safe query should include:

| Control | Purpose |
| --- | --- |
| **Base DN** restricted to the public branch | Avoid searching the entire DIT unnecessarily |
| **Scope** set to appropriate ONELEVEL/SUBTREE | Prevent unintended expansion into deeper levels |
| **LDAP filter** with specific conditions | Reduce matching entry count |
| **Attributes** limited to published fields | Avoid pulling full profiles or administrative fields |
| **Size limit** and **time limit** | Cap resource-intensive queries |
| **Connect/read timeouts** | Prevent requests from hanging indefinitely on network/server issues |
| **Rate limits/quotas at gateway and server** | Curb repeated scraping or probing |
| **Logging and monitoring** | Detect traffic spikes or unusual queries without logging sensitive data |

Example with JNDI `SearchControls`:

```java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"cn", "mail"});
controls.setCountLimit(50);
controls.setTimeLimit(3000);
```

In Spring LDAP, you can specify scope, count, time, and attributes using the query API appropriate for your version, or use an overload accepting `SearchControls`. **Selecting fewer attributes does not limit the number of entries returned**; neither do filters replace timeouts or rate limits.

At high volume, evaluate paged results, server indexes, and public query caps. Do not open an anonymous subtree search from the root just to render a directory page with a few rows.

## 9. Error handling and observing real behavior

When an anonymous query returns no data, at least four causes are possible:

1. The filter matches no entries in the specified base DN/scope.
2. The server allows anonymous bind but **denies** reading the relevant branch/attributes.
3. The base DN is wrong or the entry does not exist yet.
4. Connecting to the server failed, TLS failed, a timeout occurred, or the query hit a limit.

The application should not catch every exception and return an empty list:

```java
// Anti-pattern: hiding LDAP errors as if the search succeeded.
try {
    return ldapTemplate.search(query, mapper);
} catch (Exception e) {
    return List.of();
}
```

In Spring LDAP, many JNDI errors are translated into Spring runtime exceptions. Handling policy should separate cases:

| Situation | Possible symptom | How the application should respond |
| --- | --- | --- |
| No matching entry | Search returns an empty list | Return an appropriate not-found result if the query succeeded |
| Anonymous not allowed to search | Permission error, filtered-out results, or server-specific message | Check ACL/visibility; do not assume the entry does not exist |
| Bind failed | Server rejects anonymous bind or connection policy | Report configuration/policy error; never fall back to a high-privilege service identity |
| Wrong base DN | Name-not-found error or empty list depending on API | Check configured base and actual branch |
| Malformed filter syntax | Filter error or rejected query | Check builder and input validation |
| Invalid TLS certificate | Handshake/connection failure | Abort connection; fix truststore, CA, hostname |
| Slow server or lost connection | Timeout, communication exception | Return a controlled infrastructure error; monitor and alert |
| Search limit exceeded | Size/time limit, incomplete results | Narrow query or use paging and appropriate limits |

Some `LdapTemplate.search` overloads have configuration to treat `NameNotFoundException` as no results; therefore check your version and API contract rather than assuming every empty list is due to the filter.

**Logging:** logging operation type, public scope, duration, error category, and correlation ID is sufficient in most cases. Do not log credentials or sensitive attribute values; logging unbounded query inputs can also leak input data.

## 10. Testing anonymous bind and ACL boundaries

Testing only that “a public entry can be read” is insufficient. You must prove **restricted entries cannot be read**, **writes are impossible**, **anonymous is not used for login**, and **connection errors are not hidden**.

### 10.1. Integration test matrix

| Case ID | Setup and action | Expected outcome |
| --- | --- | --- |
| **ANON-01** | Anonymous search for public entry, requesting only `cn` | Returns `cn` if server permits and data exists |
| **ANON-02** | Anonymous search on restricted `ou=People` branch | No internal entries/attributes exposed per ACL policy |
| **ANON-03** | Anonymous requests private attribute of a public entry | No sensitive data received |
| **ANON-04** | Anonymous attempts to modify a test fixture entry | Server denies due to ACL; data remains unchanged afterward |
| **ANON-05** | Service account authorized to read restricted branch | Results follow granted permissions, differing from anonymous per ACL |
| **ANON-06** | Non-empty user DN + empty password in login flow | Application blocks before bind; no user session granted |
| **ANON-07** | Truststore does not trust server certificate | TLS connection fails; does not silently downgrade |
| **ANON-08** | Read data while server is down or timing out | Reports access/infrastructure error, not “not found” |
| **ANON-09** | `uid` input contains special filter characters | Query builder treats input as data; does not widen scope |
| **ANON-10** | Query requests too many entries or runs too long | Limits are enforced and error/state is handled cleanly |

**ANON-04 must only be executed against a test directory and fixture entries authorized for testing.** Write-denial tests verify server-side enforcement and cannot be proven merely by removing an “Edit” button from the UI.

### 10.2. Distinguishing configuration tests from outcome tests

Unit tests can verify that Java Configuration sets `anonymousReadOnly=true`, picks the right base DN, and passes the right filter. But that **cannot prove** the LDAP server is enforcing the expected ACLs.

Integration tests must connect to an LDAP server or an environment capable of reproducing ACL configuration, for example:

```text
Given:
 - Branch ou=PublicDirectory has contact01 with public cn
 - Branch ou=People has lan, not readable by anonymous
 - Server allows anonymous read-only on the public branch

When:
 - Call publicLdapTemplate.search for contact01

Then:
 - Receive permitted public info

When:
 - Anonymous search for entry lan in ou=People

Then:
 - No personal data is returned
 - Record the specific server behavior (error or hidden)

When:
 - Login flow receives an empty password

Then:
 - Application rejects before sending Bind
```

If using an embedded server or mock directory, keep in mind that schemas, ACLs, and anonymous responses vary across implementations. Passing tests against one implementation does not automatically prove equivalent configuration on a real directory server.

### 10.3. Testing that service accounts do not accidentally fall back to anonymous

A useful test is to temporarily unset `LDAP_BIND_PASSWORD` in a **test application** and start the internal service:

- The service must fail clearly with a configuration/credential error.
- It must not silently switch to anonymous and return results with anonymous permissions.
- It must not fall back to a broad-privilege admin account to “work around” a missing secret.

This test protects against unauthenticated binds triggered by an empty password still receiving a success response from the directory server.

## 11. Common mistakes

| Claim or practice | Why it is wrong | How to fix |
| --- | --- | --- |
| “Connecting without a password means authenticated” | Anonymous/unauthenticated bind can succeed without verifying a user | Distinguish bind states; reject empty passwords in login flows |
| “Anonymous bind allows reading every entry” | Server ACLs determine visibility | Publish only approved branches/attributes; test negative cases |
| “`setAnonymousReadOnly(true)` is an ACL” | It is a client-side context creation option | Configure ACLs on the directory server |
| “No data returned means the entry does not exist” | Could be ACLs, wrong base, filter, referral, or error | Compare with an authorized account, check logs/investigate |
| “Public data doesn't need TLS” | Results can be eavesdropped or altered in transit | Use TLS when protection and server verification are needed |
| “Leaving `spring.ldap.password` blank equals anonymousReadOnly” | Not guaranteed equivalent, and risks unauthenticated bind | Configure explicitly and fail on missing credentials |
| “Read-only context means writes are impossible” | Actual privileges are decided by server and operation | Block writes via ACLs; separate beans per function |
| “Enabling pooling makes slow public queries fast” | Pooling does not fix filters, indexes, or size limits | Measure performance and constrain queries |
| “Client-side filtering is enough to protect data” | Data has already been sent to the client before filtering | Server-side ACLs and attribute projection, plus app authorization |

## 12. Comprehensive exercise: restricted public directory

**Scenario:** An organization has two LDAP branches: `ou=PublicDirectory` containing data approved for publication and `ou=People` containing internal profiles. A Spring application wants to provide a feature to view public display names without requiring viewers to log in.

**Requirements:**

1. Sketch the DIT and clearly define data in the public branch and which attributes are readable.
2. Configure `publicContextSource` with `setAnonymousReadOnly(true)` and an LDAPS connection with proper certificate verification.
3. Create a `publicLdapTemplate` bean and a repository searching only within `ou=PublicDirectory`, requesting `cn` or `cn,mail` as needed.
4. Use `ldapwhoami -x` and `ldapsearch -x` to verify the actual anonymous context on a learning server.
5. Confirm ACLs deny anonymous reads on `ou=People` and deny data modifications.
6. Create another context for internal operations using a service DN, password from a secret source, and least-privilege read access.
7. Verify that a missing service password fails clearly; verify that login flows do not accept empty passwords.
8. Set query limits, timeouts, error monitoring, and reproducible test results.

**Deliverables:** expected tree/schema/ACL description, Spring Java configuration, query code, sanitized `ldapsearch` output, and the test table ANON-01 through ANON-10.

### Self-check questions

**Q1.** Does anonymous bind mean the account does not exist or that the server requires no authentication for any operation?

**Answer:** No. It is an anonymous authorization state; the server still applies policies per entry/attribute and can reject operations.

**Q2.** If binding with Lan's DN and an empty password returns success from the server, should the application log Lan in?

**Answer:** No. This may be an unauthenticated simple bind with anonymous privileges; empty passwords must be blocked before binding.

**Q3.** Does `setAnonymousReadOnly(true)` change the directory server's ACLs?

**Answer:** No. It makes read-only contexts use an anonymous environment; permissions are still decided by the server.

**Q4.** Why might reading Root DSE succeed while searching for people in `ou=People` fails?

**Answer:** Root DSE is a special entry, often with its own visibility policy; reading user data is a different scope.

**Q5.** Does an anonymous connection over LDAPS become an authenticated identity?

**Answer:** No. TLS secures the channel and verifies the server, without proving client identity unless an appropriate client authentication mechanism is used.

**Q6.** If a query returns empty, how can you tell whether it is due to missing data or ACLs?

**Answer:** Cross-check base, filter, schema, server logs, and test with an authorized account, since ACLs can hide entries.

## Summary

**Anonymous bind** is a valid LDAP mechanism for accessing with an anonymous state, but it is only appropriate for **operations and data explicitly approved for publication**. Especially distinguish it from **unauthenticated simple bind with a DN and empty password**, which can trick an improperly implemented login application.

In Spring LDAP, `LdapContextSource.setAnonymousReadOnly(true)` uses an anonymous context for read operations of `LdapTemplate` or equivalent APIs when acquiring a read-only context. This is a **client-side configuration**: actual access rights must be enforced on the LDAP server and verified through ACL testing. A complete design also requires TLS, accurate DNs/filters, query limits, abuse protection, proper error handling, and separating public flows from authentication/administrative flows.

### References

- **RFC 4513 — Lightweight Directory Access Protocol (LDAP): Authentication Methods and Security Mechanisms**: https://www.rfc-editor.org/rfc/rfc4513.html (anonymous, unauthenticated simple bind, security considerations).
- **RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol**: https://www.rfc-editor.org/rfc/rfc4511.html (Bind, Search, results and error codes).
- **RFC 4512 — LDAP: Directory Information Models**: https://www.rfc-editor.org/rfc/rfc4512.html (DIT, attributes and schema).
- **RFC 4514 — String Representation of Distinguished Names**: https://www.rfc-editor.org/rfc/rfc4514.html.
- **RFC 4515 — String Representation of Search Filters**: https://www.rfc-editor.org/rfc/rfc4515.html.
- **Spring LDAP Reference: Configuration**: https://docs.spring.io/spring-ldap/reference/configuration.html (`ContextSource`, anonymous read-only, TLS, pooling).
- **Spring LDAP Javadoc: AbstractContextSource**: https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html (`setAnonymousReadOnly`, `getReadOnlyContext`).
