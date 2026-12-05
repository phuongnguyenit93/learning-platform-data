# Direct Bind by DN Pattern vs. User Search Then Bind

## Learning Objectives

After this lesson, you will be able to:

1. Explain what **LDAP bind authentication** is and why Spring Security does not need to read the user's password to authenticate via bind.
2. Distinguish between the two strategies: **building the DN directly from a pattern** and **searching for an entry to get the DN and then binding**.
3. Configure `LdapBindAuthenticationManagerFactory`, `setUserDnPatterns(...)`, `setUserSearchBase(...)`, and `setUserSearchFilter(...)` with an appropriate `ContextSource`.
4. Identify the roles of **base DN**, **RDN**, `uid`, `cn`, `objectClass`, the search account, and the user account.
5. Evaluate trade-offs in latency, applicability, access permissions, duplicate data errors, and LDAP filter safety.
6. Write a test plan covering valid/invalid authentication, DN lookup, TLS, restricted accounts, and post-authentication authorization.

This lesson belongs to the **Spring Security** chapter of the `SPRING_DATA_LDAP` module. The module focuses on accessing LDAP with repositories and mapping entries to Java objects, understanding DNs, schemas, `LdapTemplate`, CRUD, safe filters, secured connections, and testing against a directory. Spring Security handles **authentication and authorization** on the application side and can share the same LDAP service as Spring Data LDAP.

## 1. Two Ways to Locate a DN, One Authentication Mechanism

A user enters the username `an.nguyen` and a password into the application. An LDAP server typically stores the account at a full DN such as:

```text
uid=an.nguyen,ou=people,dc=example,dc=org
```

To ask LDAP to verify the password via **bind**, the client needs an appropriate identity—usually the user entry's DN. However, the username entered by the user is not always a DN.

Spring Security provides two strategies for resolving the DN before binding:

- **DN pattern:** directly constructs the DN from the username and known tree structure, e.g., `uid={0},ou=people`.
- **Search then bind (user search):** searches for an entry using an LDAP filter, extracts the resulting DN, and then binds with that DN and the supplied password.

**Both use the LDAP server's bind operation to authenticate the password.** They differ in **how the DN is resolved**, not in choosing between bind and password comparison. Spring Security also has a separate password comparison strategy (`PasswordComparisonAuthenticator`), which is a different topic.

| Criterion | Bind by DN pattern | Search then bind |
| --- | --- | --- |
| How the DN is obtained | Substitutes username into configured DN pattern | LDAP search returns the entry and its DN |
| Search to locate user | Typically not needed | Yes |
| Suitable directory structure | Users placed in predictable, fixed locations | Users distributed across multiple branches, or login name is not in the RDN |
| Primary inputs | Username + password | Username + password, plus filter and search base |
| Search account dependency | Usually not required for resolving the DN | Requires search/read permission on entries, via a service account or anonymous search if allowed by the server |
| Typical cost | One fewer search round-trip | Adds a search round-trip before the bind |
| Configuration risks | Wrong pattern, wrong RDN, wrong branch | Wrong filter/base/scope, insufficient permissions, zero or multiple matching entries |
| Password verification outcome | LDAP bind with user DN | LDAP bind with the discovered DN |

### Directory Tree Example

```text
dc=example,dc=org
├── ou=people
│   ├── uid=an.nguyen
│   └── uid=lan.tran
├── ou=contractors
│   └── uid=minh.le
└── ou=service
    └── uid=ldap-reader
```

If the application only authenticates users inside `ou=people` and the RDN is always `uid`, a simple DN pattern works well. If both `ou=people` and `ou=contractors` contain users allowed to log in, a DN search within an appropriate scope is more flexible.

> **Distinction:** `uid=an.nguyen` is the **RDN**; `ou=people` is the parent branch; `dc=example,dc=org` is the **base DN** of the example; the entire string `uid=an.nguyen,ou=people,dc=example,dc=org` is the full DN. The `uid` attribute is LDAP data; the DN is the name locating the entry in the directory tree.

## 2. What Is Bind Authentication?

In a **simple bind** over a properly secured LDAP channel, the application sends the user identity and password to the directory server. The server evaluates the identity, credentials, and account policy; the result is either bind success or failure.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Spring Security
    participant D as LDAP server
    U->>A: username + password
    A->>A: Resolve DN (pattern or search)
    A->>D: Bind with user DN + password
    alt Success
        D-->>A: Bind succeeded
        A-->>U: Authenticated Authentication
    else Failure
        D-->>A: Authentication error
        A-->>U: Login rejected
    end
```

Core takeaways:

1. **The application does not need to fetch `userPassword`** from LDAP and compare it against input. The LDAP server performs authentication according to its own policies.
2. **Verified TLS** (properly configured LDAPS or StartTLS) is required to protect credentials in transit over the network.
3. A successful bind confirms the LDAP identity under the active mechanism, but **does not automatically grant access to every API**. Authorization, groups, roles, and application policies must still be enforced.
4. Not every failure is "wrong password": a bad DN, missing entry, restricted account, network issue, TLS error, or LDAP server failure can also cause login to fail.

Spring Security includes `LdapAuthenticator` and its `BindAuthenticator` implementation. The framework uses them inside an `AuthenticationProvider`/`AuthenticationManager` to integrate with Spring Security's authentication system.

## 3. Strategy A — Direct Bind by DN Pattern

Suppose all employees live under:

```text
ou=people,dc=example,dc=org
```

and each person has an RDN formatted as `uid=<loginId>`. The DN pattern relative to the base can be:

```text
uid={0},ou=people
```

`{0}` is replaced by Spring Security with the username during authentication. For `an.nguyen`, the resulting DN is:

```text
uid=an.nguyen,ou=people,dc=example,dc=org
```

**Execution flow:**

```mermaid
flowchart TD
    A["Username: an.nguyen"] --> B["Pattern: uid={0},ou=people"]
    B --> C["DN: uid=an.nguyen,ou=people,..."]
    C --> D["Bind with DN + password"]
    D --> E{"Directory accepts?"}
    E -->|Yes| F["Authentication succeeded"]
    E -->|No| G["Authentication failed"]
```

### 3.1. Spring Security Configuration Example

Assuming the application already has a `BaseLdapPathContextSource` bean pointing to `dc=example,dc=org`, you can declare an `AuthenticationManager` using a **DN pattern** as follows:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;

@Configuration
public class PatternBindSecurityConfig {

    @Bean
    AuthenticationManager ldapAuthenticationManager(
            BaseLdapPathContextSource contextSource) {

        LdapBindAuthenticationManagerFactory factory =
            new LdapBindAuthenticationManagerFactory(contextSource);

        factory.setUserDnPatterns("uid={0},ou=people");
        return factory.createAuthenticationManager();
    }
}
```

This is the `LdapBindAuthenticationManagerFactory` configuration API used in Spring Security documentation. This choice is only valid when the **DN naming rule** matches the actual directory.

In the example:

- `setUserDnPatterns(...)` accepts patterns representing **DNs relative to the context source's base**.
- `{0}` represents the username in the authentication request.
- `createAuthenticationManager()` builds the Spring Security component for authentication; how it connects to HTTP Basic, form login, or another mechanism is configured in the application's Security filter chain layer.
- Multiple DN patterns can be supplied when a directory has a few fixed locations, provided the ordering and handling policy are clear. Do not assume multiple patterns are a good fit for a directory with many shifting branches.

### 3.2. When Is a DN Pattern Suitable?

A DN pattern is suitable when:

- All users follow a stable DN convention, such as always `uid=<loginId>,ou=people`.
- There is no need to look up by email, employee ID, or an alias other than the RDN.
- Entries reside in one or a few controlled branches.
- Usernames follow a normalization policy and map consistently to the RDN.

**Example where a DN pattern is unsuitable:**

```text
cn=An Nguyen,ou=engineering,ou=people,dc=example,dc=org
cn=Lan Tran,ou=sales,ou=people,dc=example,dc=org
```

If the login names are still `an.nguyen` or `lan.tran`, their DNs cannot be derived accurately from `uid={0},ou=people`. Switching to the DN search strategy makes more sense.

### 3.3. Limitations and Risks

- **Moving entries** (into another OU) can break the old pattern.
- **RDN is not the username**: an entry's DN starts with `cn=...` even though the `uid` attribute still exists.
- **Special characters in DNs**: DNs follow RFC 4514 syntax; use the framework's DN handling and input validation—never concatenate strings like `"uid=" + username + ",ou=people"` into JNDI.
- **A valid DN is not enough:** the password must be accepted by the directory and the account must satisfy login policies.
- **Without search**, duplicate usernames across multiple branches are not detected upfront; the pattern only targets the specified location.

Computing the DN directly can save one search round-trip, though how much faster it is depends on DNS, TCP/TLS, pooling, directory load, and bind setup. Measure real latency when choosing a configuration.

## 4. Strategy B — Search for DN Then Bind

When the username is not enough to construct the DN or users reside across multiple branches, Spring Security can **search for the entry using an LDAP filter** before binding.

Example with username `an.nguyen`:

```text
Search base: ou=people
Filter:      (uid={0})
Username:    an.nguyen
```

The search combines the `ContextSource`'s base DN with `ou=people`, effectively searching under:

```text
ou=people,dc=example,dc=org
```

If an entry is found:

```ldif
dn: cn=An Nguyen,ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
```

The framework takes the **entry's actual DN** and uses that DN to attempt a bind with the user's password.

### 4.1. Search-Then-Bind Flow

```mermaid
sequenceDiagram
    participant U as User
    participant A as Spring Security
    participant D as LDAP directory
    U->>A: loginId + password
    A->>D: Bind/search context (service account if configured)
    D-->>A: Search allowed per ACL
    A->>D: Search under ou=people with (uid=loginId)
    D-->>A: Entry with actual DN
    A->>D: Bind with actual DN + user password
    D-->>A: Authentication result
    A-->>U: Allow or deny login
```

**Never confuse the two identities:**

- **Service account / manager DN** is used to search for the user, if the directory requires search permissions.
- **Discovered user DN** is used in the bind step to authenticate the logging-in user's password.

Having the service account locate an entry **does not verify the user's password**. Only binding with the user's identity and password verifies credentials in this strategy.

### 4.2. Spring Security Configuration Example

Replace the `AuthenticationManager` bean from Strategy A with a configuration that uses user search:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;

@Configuration
public class SearchBindSecurityConfig {

    @Bean
    AuthenticationManager ldapAuthenticationManager(
            BaseLdapPathContextSource contextSource) {

        LdapBindAuthenticationManagerFactory factory =
            new LdapBindAuthenticationManagerFactory(contextSource);

        factory.setUserSearchBase("ou=people");
        factory.setUserSearchFilter("(uid={0})");

        return factory.createAuthenticationManager();
    }
}
```

Here:

- `setUserSearchBase("ou=people")` narrows the user search branch. If the configured base is `dc=example,dc=org`, searching starts under `ou=people,dc=example,dc=org`.
- `setUserSearchFilter("(uid={0})")` searches by the LDAP `uid` attribute; `{0}` is the username placeholder.
- The DN from the **found entry** is used for the subsequent authentication step, so this still works when the RDN is `cn=...` or the user lives in a sub-OU.
- The filter relies on the framework's parameter/escaping handling; never concatenate the username into a raw filter string.

The two sample configuration classes above are **mutually exclusive alternatives**. Do not register both `AuthenticationManager` beans under the same name in the application; pick the strategy matching your directory and define only that bean.

### 4.3. Configuring a ContextSource for User Search

When the directory disallows anonymous user searches, the application needs a restricted read account to perform the DN lookup step. Example context source bean with separated URL/base configuration:

```java
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.ldap.DefaultSpringSecurityContextSource;

@Configuration
public class SecurityLdapContextConfig {

    @Bean
    BaseLdapPathContextSource ldapSecurityContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String baseDn,
            @Value("${app.ldap.reader-dn}") String readerDn,
            @Value("${app.ldap.reader-password}") String readerPassword) {

        DefaultSpringSecurityContextSource source =
            new DefaultSpringSecurityContextSource(
                List.of(url), baseDn
            );

        source.setUserDn(readerDn);
        source.setPassword(readerPassword);
        return source;
    }
}
```

Illustrative configuration:

```yaml
app:
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    reader-dn: uid=ldap-reader,ou=service,dc=example,dc=org
    reader-password: ${LDAP_READER_PASSWORD}
```

Notes:

1. With the `DefaultSpringSecurityContextSource(List<String>, String)` constructor, the URL portion **must not include the base DN**; `baseDn` is passed as a separate parameter. Do not append the base twice.
2. `reader-dn` is the lookup account, not the logging-in user's DN. Grant only **search** permissions and read access to the minimal required attributes.
3. `reader-password` must be managed via environment variables or a secret manager and never written to logs.
4. This bean can be shared with components using the same directory, but **Spring Data LDAP repositories and Spring Security LDAP authentication do not automatically form the same bean/contract**. Verify how each layer wires its context source.
5. When using only a DN pattern, declaring a service account for user lookup is generally unnecessary; a context source can be created without setting a reader DN/password if the server and flow allow it.

If using Spring Boot LDAP auto-configuration, check `spring.ldap.*` properties and any beans Boot already creates before defining an extra context source, to avoid multiple conflicting beans or mismatched base DNs.

## 5. When Is Search Better Than a Pattern?

### 5.1. One Account Model, Multiple DN Organizations

Consider these entries:

```text
uid=an.nguyen,ou=employees,dc=example,dc=org
cn=Lan Tran,ou=engineering,ou=people,dc=example,dc=org
cn=Minh Le,ou=contractors,dc=example,dc=org
```

If all three entries have the matching `uid` attribute, you can choose a sufficiently broad search base and the filter `(uid={0})`. However, **a broader scope increases search workload and can touch security boundaries**.

Do not arbitrarily set the search base to the root of the entire directory when only one branch should be permitted to log in. Define the **valid user scope**, indexes, and ACLs. If multiple distinct areas are needed, consider tree organization, intentional multiple authentication sources, or a unified user-lookup convention.

### 5.2. Logging In with Email or Alias

A user might have:

```ldif
dn: cn=An Nguyen,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org
```

If the application permits login by email, the DN pattern `uid={0},ou=people` cannot derive the DN from the email. Searching by `mail` can work if the server supports it:

```java
factory.setUserSearchBase("ou=people");
factory.setUserSearchFilter("(mail={0})");
```

Before using email as a login identifier, confirm **uniqueness** within the search scope. `mail` can be multi-valued or shared; never silently pick the first entry if the filter returns multiple results.

### 5.3. Performance Trade-Offs

| Factor | DN pattern | Search then bind |
| --- | --- | --- |
| LDAP operations to locate user | No separate search needed | Adds a search |
| Reliance on `uid`/`mail` indexes | Lower during the locate step | Significant when entry count is large |
| Flexibility when OUs change | Low | Higher if the search base still covers them |
| Permissions needed to locate user | No separate entry-search permission needed in simple cases | Requires search permission for reader/anonymous |
| Additional failure surface | Wrong DN/RDN pattern | Query, filter, ACL, missing entry, or duplicate entries |
| Real-world latency | Depends on connect/TLS/bind | Depends on connect/TLS/search/bind/response |

You cannot conclude "pattern is always faster" purely from operation count. Connection pooling, TLS, indexing, LDAP server locality, referrals, and search base breadth can all shift results. Measure p50/p95 latency and error rates in a production-like environment before optimizing.

## 6. Common Confusion: LDAP Bind, Spring Data LDAP, and Authorization

### 6.1. Bind Is Different from a Repository Query

Spring Data LDAP might provide:

```java
public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByLoginId(String loginId);
}
```

This is an API for **querying entries** by mapped attributes. It has no built-in functionality to verify a user's password via LDAP bind.

A risky design is reading `userPassword` through a repository and comparing it manually. With LDAP bind, passwords are typically never returned to the client; how passwords are stored and verified belongs to the directory's policy. Spring Security already provides the proper bind mechanism for this purpose.

### 6.2. Authenticated Is Different from Authorized

A successful bind confirms credentials with LDAP, but permissions for APIs such as `/admin` must be determined separately. Spring Security offers `LdapAuthoritiesPopulator` to load groups/authorities; group memberships might be stored in `groupOfNames` entries under `ou=groups` with `member` attributes holding DNs.

Example:

```ldif
dn: cn=report-readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: report-readers
member: uid=an.nguyen,ou=people,dc=example,dc=org
```

Actual group rules depend on schema, server, search base, and ACLs. Some directories provide an operational `memberOf` attribute, though you should not assume every server provides it automatically.

**Both the pattern and search strategies require independent authorization design.** A successful bind does not automatically grant `ROLE_ADMIN`.

### 6.3. Active Directory May Have Different Conventions

Some Active Directory deployments use a User Principal Name like `an.nguyen@example.org` instead of a DN in the bind request. Spring Security provides dedicated providers for certain AD integration styles, such as `ActiveDirectoryLdapAuthenticationProvider`.

Accordingly, the pattern and search examples in this lesson apply to common LDAP DN models; when integrating with Active Directory, check login names, domains, referrals, and account policies in your target environment.

## 7. Security: DNs, Filters, Credentials, and TLS

### 7.1. Using Proper Placeholders and Escaping

Two contexts must be distinguished:

| Context | Example | Risk if concatenated manually |
| --- | --- | --- |
| **DN/RDN** | `uid={0},ou=people` | DN special characters can alter the meaning of the name |
| **LDAP filter** | `(uid={0})` | Characters `*`, `(`, `)`, `\`, and null have special meaning in filters |

**DN escaping and filter escaping follow two different rulesets.** Never reuse an arbitrary escape function for both. Prefer the DN construction and parameter substitution provided by Spring Security/Spring LDAP; never build raw filters or raw DNs from untrusted input.

For client-supplied usernames, define clear length, format, and normalization policies. For instance, allow only a predefined character set for login IDs if organizational policy permits. Never turn an email into a DN directly while ignoring special characters.

### 7.2. Passwords and Secure Binds

- Send credentials only over **LDAPS** or **StartTLS** with negotiated TLS and certificate verification; never disable hostname verification.
- Never write passwords to logs, tracing spans, metrics tags, exception details, or URL query parameters.
- Reject empty passwords per application policy and test this behavior, as directories can have specific anonymous/unauthenticated bind behavior.
- Give the service account used for DN lookup least-privilege permissions and manage its password via a secret store.
- Ensure user bind contexts are properly closed/released; never accidentally share another user's authenticated context.
- On login failure, return an appropriate message such as "Invalid credentials" to limit user enumeration, while keeping internal telemetry to distinguish service errors from credential errors.

### 7.3. Directory-Enforced Account Policies

Directories may enforce account lockouts, password expiration, forced password changes, allowed login hours, or custom controls. Spring Security must properly handle signals returned by the LDAP server; **never assume a successful bind is enough** to bypass business policies such as an internally disabled account.

In applications with strict security requirements, apply login rate limiting, use MFA where appropriate, and manage sessions/tokens after authentication.

## 8. Handling User Not Found or Duplicate User Cases

### 8.1. No Entry Found

With a DN pattern, a failed bind because the assumed DN does not exist may surface alongside general authentication failure; the framework does not necessarily perform a separate search to locate the user.

With search then bind, the search step may match no entry before the password is ever tried. Public APIs should still return a generic login-failure response; internal logs record the failure category **without secret data**.

### 8.2. Multiple Entries Matching the Same Filter

A search filter `(uid={0})` can return multiple entries if the directory does not enforce uniqueness across the search scope. A secure authentication strategy must never **silently pick the first entry** and bind.

When encountering multiple entries, investigate naming conventions, search base, schema, data synchronization, and uniqueness constraints. Spring Security LDAP user search expects an unambiguous single result; test duplicate scenarios to observe the exact error/exception thrown by your version.

### 8.3. Search and Bind Use Different Identities

An LDAP service might allow a reader account to search `uid` while blocking access to sensitive attributes. Once bound as the user, the readable attribute set may also change according to that user's permissions.

Therefore, do not assume the `ContextSource` used for searching can read all attributes, or that a user bind can view all groups. When group information is needed for authorization, configure `LdapAuthoritiesPopulator` in line with actual permissions and schema.

## 9. Integration Testing with an LDAP Directory

Unit tests for controller or service logic can mock `AuthenticationManager`, but they **cannot prove** that the DN pattern, LDAP filter, TLS, bind, or server ACLs actually work. For Spring Security LDAP integration, set up a test directory with dummy data and matching schema.

### 9.1. Illustrative Fixture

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

This LDIF set only illustrates **entry structure**; it does not yet include passwords or test accounts ready for immediate login. Provide dummy passwords and configure the reader DN, groups, ACLs, and TLS according to your LDAP test server. Never copy production credentials into fixtures.

To test the advantage of searching, add an entry with `uid=lan.tran` whose DN uses `cn=Lan Tran,ou=people,...`, ensuring the entry is valid per schema and naming rules.

### 9.2. Test Matrix

| Scenario | DN pattern | Search then bind |
| --- | --- | --- |
| User directly under `ou=people`, right password | Succeeds if DN matches pattern | Succeeds if search finds right DN |
| Wrong password | Rejected | DN found, but bind fails |
| Non-existent username | Rejected | DN not found |
| User with RDN `cn=...` instead of `uid=...` | Pattern `uid={0}` typically fails | Can succeed with `uid` filter |
| User moved to another OU | Old pattern can fail | Succeeds if search base still covers it |
| Search account cannot read `uid` | Little impact on DN construction | May not find entry or be denied |
| Multiple entries with same `uid` | Pattern targets one specific path | Must handle duplicate/ambiguous identity |
| Input with special characters | Verify DN handling | Verify filter parameter/escaping |
| Untrusted TLS certificate | Connection must fail safely | Connection must fail safely |
| Empty password | Rejected | Rejected |
| LDAP unavailable | System error requiring classification | System error requiring classification |

### 9.3. Testing Authentication Independently from the Web Layer

In a test with a seeded directory and `AuthenticationManager` configured via either strategy, you can submit a token:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;

Authentication result = authenticationManager.authenticate(
    new UsernamePasswordAuthenticationToken(
        "an.nguyen",
        testPassword
    )
);

// With a valid account and password in the test directory:
boolean authenticated = result.isAuthenticated();
```

This example intentionally **omits a real password**. Tests should assert `authenticated` and check the principal name/authorities against the application contract; wrong-password tests should assert the expected authentication exception type. This is an **integration test** because it uses an LDAP server, not a unit test with a mocked `AuthenticationManager`.

Follow up by testing the HTTP path (form login, HTTP Basic, or an API using the provider) to verify the filter chain actually uses the configured `AuthenticationManager`. Having an `AuthenticationManager` bean that is not properly wired into HTTP security does not protect endpoints.

### 9.4. Metrics Worth Tracking

Observing logins does not require recording sensitive data. Useful metrics include:

- Successful/failed authentication counts grouped by **fixed result category**.
- `authentication_e2e` duration from request arrival to result.
- For the search strategy: DN lookup duration and counts of missing/duplicate entries.
- LDAP timeout/connection error rates and TLS/connection pool health.
- Failure rates after deployments or directory layout changes.

Never put `uid`, full DNs, or email addresses into metric tags: it explodes series cardinality and can leak user identities.

## 10. Common Configuration Mistakes

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| DN pattern works for some users, fails for others | Users live in other OUs or RDNs do not use `uid` | Check actual DNs and naming conventions; consider user search |
| Pattern `uid={0},ou=people` cannot find user | Context source base DN differs from expected | Compare base DN and full DN; avoid duplicating the base |
| Search returns no results | Wrong `userSearchBase`, filter, reader permissions, or attribute | Test searching in test LDAP with the reader account |
| Search returns multiple users | `uid`/`mail` not unique within scope | Narrow scope or enforce uniqueness; never pick randomly |
| Bind fails despite search finding entry | Wrong password, invalid DN, locked/restricted account, or TLS/network error | Classify bind error and check secured server logs |
| `AuthenticationManager` unused by HTTP layer | Missing filter chain wiring or multiple managers configured | Write an integration test through the endpoint |
| Bind succeeds but `ROLE_ADMIN` is missing | Group/authority mapping unconfigured or insufficient group read permissions | Check `LdapAuthoritiesPopulator`, `member`/`memberOf` schema, and ACLs |
| LDAP filter contains raw input | Manual filter string concatenation | Use framework placeholders/parameters and test special characters |
| LDAPS enabled but SSL handshake fails | Wrong CA, hostname/truststore, or TLS version | Inspect certificate configuration; never disable TLS verification |
| Mock tests pass green, real server fails | Unit tests do not exercise LDAP DN/filter/schema | Add integration tests with a real directory |
| Using `LdapRepository` to compare passwords | Confusing entry data with bind authentication | Use Spring Security's LDAP bind provider as intended |

## 11. Self-Check Exercise

Suppose a directory contains two people:

```text
dn: uid=an.nguyen,ou=people,dc=example,dc=org
uid: an.nguyen

dn: cn=Lan Tran,ou=people,dc=example,dc=org
uid: lan.tran
```

The application uses `dc=example,dc=org` as its base DN.

**Question 1.** With the pattern `uid={0},ou=people`, which user has a matching DN? Why?

**Question 2.** If using search filter `(uid={0})` under `ou=people`, why can both entries be found?

**Question 3.** Does a successful search with the reader account prove that the user's password is correct?

**Question 4.** When a user enters an incorrect password, should the application return "User exists, wrong password" to the client?

**Question 5.** A directory has 200,000 users whose login names are stored in `uid` across many OUs. What factors should be evaluated before choosing search then bind?

### Suggested Answers

1. **`an.nguyen`** has a matching DN because the entry uses the RDN `uid=an.nguyen` under `ou=people`. User `lan.tran` has the RDN `cn=Lan Tran`, so the pattern `uid=lan.tran,...` does not point to the right entry.
2. The filter queries the **`uid` attribute value** rather than requiring the DN to start with `uid=...`; if both entries are within the search scope and the reader has permission, both can be found.
3. **No.** The reader account only locates the DN; the subsequent bind using the user DN and password is what authenticates the user's credentials.
4. Usually no; return an appropriate failure message to limit account enumeration. Internal logs should record only the diagnostic error category and be protected.
5. Search base/scope, indexing on `uid`, uniqueness, service account permissions, TLS, timeouts, connection pooling, error rates, search volume, valid OUs, and p95/p99 latency.

## 12. Key Takeaways

**Bind by DN pattern** fits when the DN can be derived accurately from the username and a stable directory structure. **Search then bind** fits when the DN cannot be derived directly, users span multiple OUs, or the login name is an attribute like `uid`/`mail` that is not the RDN.

Most importantly: **the two options differ in how the DN is resolved; both use bind to authenticate the user**. In a Spring Data LDAP application, repositories/`LdapTemplate` still handle entry data access; password authentication belongs to Spring Security LDAP. Correctness also depends on schema, DNs, filters, ACLs, TLS, account status, and testing against a real directory.

## References

1. [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html) — bind authentication via DN pattern or user search, and authorization.
2. [Spring Security — AbstractLdapAuthenticationManagerFactory API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/ldap/AbstractLdapAuthenticationManagerFactory.html) — `setUserDnPatterns`, `setUserSearchFilter`, `setUserSearchBase`.
3. [Spring Security — DefaultSpringSecurityContextSource API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/ldap/DefaultSpringSecurityContextSource.html) — constructors, base DN, and connection sources.
4. [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — context sources, LDAP queries, and LDAP testing.
5. [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html).
6. [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html) and [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html).
