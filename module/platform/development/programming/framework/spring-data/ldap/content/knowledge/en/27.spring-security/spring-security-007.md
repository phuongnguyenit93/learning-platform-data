# Distinguishing Bind Authentication from Password Attribute Comparison in Spring Security LDAP

Applications using **Spring Data LDAP** typically have two distinct needs: accessing directory data via repositories/`LdapTemplate` and authenticating logging-in users. The data-access part maps entries, DNs, `objectClass`, and attributes into Java; the authentication part can be delegated to **Spring Security LDAP**. Both parts share an LDAP directory, yet **they do not share the same mechanism or access permissions**.

In Spring Security LDAP, two strategies are commonly discussed: **bind authentication** and **password comparison**. With bind authentication, the directory directly verifies the password when the client attempts to log in using the user's DN. With password comparison, a value is compared against a password attribute in the directory—either via **server-side LDAP Compare** or by **reading the attribute and comparing inside the application**, depending on configuration.

This is not just a difference in Java code. It determines who must have permission to read or compare passwords, where passwords or hashes appear, how randomly salted passwords are handled, whether account lock/expiration policies apply, and what security risks arise. In most systems that use **the directory as the source of authentication**, **bind authentication over verified TLS** is the right starting point.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain accurately how **LDAP Bind**, **LDAP Compare**, and **client-side hash comparison** differ.
- Distinguish a **service-account bind** used for `LdapTemplate`/repositories from a **user bind** used to authenticate a logging-in user.
- Use `LdapBindAuthenticationManagerFactory` and `LdapPasswordComparisonAuthenticationManagerFactory` in appropriate scenarios.
- Understand why `UserDetailsService`/`PasswordEncoder` for app-stored passwords does not reflect how LDAP bind works.
- Understand the limits of LDAP Compare when passwords are stored using algorithms with **random salts**, such as SSHA or bcrypt.
- Configure a context with **mandatory LDAPS or StartTLS**, resolve DNs by `uid` safely, and reject empty passwords.
- Evaluate the impact of ACLs, account policies, authority mapping, LDAP errors, and replication on authentication.
- Write integration tests against a test directory, distinguishing "invalid login" from "unable to reach LDAP".

## 2. Context: Authentication and Reading Entries Are Two Responsibilities

A web system typically has three flows:

```mermaid
flowchart TD
    U["User enters username/password"] --> S["Spring Security"]
    S --> A{"LDAP authentication strategy"}
    A -->|Bind| B["Directory attempts bind with user's DN"]
    A -->|Password comparison| C["LDAP Compare or read hash to compare"]
    B --> R["Authentication result"]
    C --> R
    R --> P["Map authorities / apply authorization"]
    D["Business service"] --> L["Spring Data LDAP Repository / LdapTemplate"]
    L --> E["Read / update directory using service account permissions"]
```

In the diagram:

- **Authentication:** has the caller proven the claimed identity?
- **Authorization:** once authenticated, which resources may the caller access?
- **Directory data access:** which LDAP entries may the application read or write under the active service account or context?

A service account `cn=svc-directory-reader,ou=services,dc=example,dc=org` binding successfully **does not prove** the current HTTP request comes from Alice. Conversely, authenticating Alice successfully does not mean the application is allowed to modify arbitrary entries, read `userPassword`, or grant Alice administrative roles.

### 2.1. Two Easily Confused Meanings of "Bind"

| Operation/API name | Purpose |
| --- | --- |
| **LDAP BindRequest** | Establishes the authentication state of an LDAP **connection**. |
| **Simple bind** | A form of LDAP Bind using a DN/bind name and password. Must be protected with TLS. |
| **Bind authentication** in Spring Security | Locates/resolves the user's DN and attempts a bind using the **user-entered password**. |
| **Service-account bind** | Uses the application's DN/password to search or manipulate data according to ACLs. |
| **`LdapTemplate.bind(Name, Object, Attributes)`** | Adds a **new LDAP entry** to the directory; not login authentication. |
| **`LdapTemplate.authenticate(...)`** | A Spring LDAP API that verifies credentials; does not replace the full Spring Security pipeline. |

When code says "call `ldapTemplate.bind` to create a user", that is a **CRUD operation**. When Spring Security says "bind authentication", that is **verifying a password against the server**.

## 3. Sample Data and Resolving a DN from a Username

Suppose the directory has base DN:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=alice
│   └── uid=bob
└── ou=services
    └── cn=svc-directory-reader
```

Alice's entry:

```ldif
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
```

**Never place real passwords in committed LDIF examples.** In a test directory, provision separate passwords via LDAP admin tools or a secure fixture-seeding mechanism. `userPassword` is managed by the schema/server under specific policies, may not be readable by the application, and need not be stored in plaintext.

If a user submits `username="alice"`, Spring Security must know the corresponding DN to bind:

```text
username alice
    |
    +-- DN pattern: uid={0},ou=people
    |      -> uid=alice,ou=people,dc=example,dc=org
    |
    +-- Or search under ou=people with filter (uid={0})
           -> retrieve actual DN of the matching entry
```

A DN pattern is simple when all accounts reside under one OU and follow a consistent RDN convention. **User search** is more flexible when DNs differ from login names or accounts span multiple OUs. Either way, constrain the search scope, use API-safe placeholders, verify identity uniqueness, and never concatenate raw input into an LDAP filter.

## 4. Bind Authentication: The Directory Authenticates Directly

Logical flow:

```mermaid
sequenceDiagram
    participant Browser as HTTP Client
    participant Sec as Spring Security
    participant Dir as LDAP Directory
    Browser->>Sec: username=alice, password
    Sec->>Dir: Search Alice's DN (if user search configured)
    Dir-->>Sec: uid=alice,ou=people,...
    Sec->>Dir: Secure connection + BindRequest DN/password
    Dir-->>Sec: BindResponse success / invalidCredentials
    Sec->>Sec: Load attributes/groups, map authorities
    Sec-->>Browser: Authentication succeeded / failed
```

**Key point:** Spring Security **does not have to read `userPassword`**, nor hash the client-supplied password to compare it against a stored directory hash. The **LDAP server** decides whether the password is valid according to its authentication mechanism and policies.

In most directory deployments, this lets you leverage:

- The directory's native password/hash verification without the application needing to know the storage algorithm.
- Account status, lockout/expiration policies, or authentication constraints enforced by the server **during the Bind operation**, depending on the product and configuration.
- Reduced need to grant password-hash read permissions to a service account.
- Smooth integration with schemas and credentials already managed by the directory.

However, bind authentication **does not solve everything by itself**: MFA, session management, application-level rate limiting, endpoint authorization, or full identity-platform rules must still be combined via Spring Security and dedicated policies when required.

### 4.1. Role of the Service Account in Bind Authentication

When using **user search**, the application typically needs a service account to perform the **DN/user attribute lookup** step. Once the DN is found, password verification can still be performed via **user bind**.

```text
Service DN/password: locate entries and groups per granted permissions
User DN/password:    verify that specific user's login credentials
```

Never substitute the service account's password for the user's password and conclude the user logged in. Never grant read access on `userPassword` to a service account purely to run bind authentication.

## 5. Spring Security: Configuring Bind Authentication

The Java examples below follow the **modern Spring Security LDAP** model using `LdapBindAuthenticationManagerFactory`. When applying them, match compatible Spring Boot/Spring Security versions and corresponding LDAP dependencies.

Gradle DSL example:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-data-ldap'
    implementation 'org.springframework.security:spring-security-ldap'
}
```

**Note:** Spring Data LDAP handles repositories/ODM; `spring-security-ldap` adds LDAP authentication support to Spring Security. Installing Spring Data LDAP alone does not give the application an `AuthenticationManager` for user logins.

### 5.1. Configuring an LDAP Context Using LDAPS

```java
package com.example.security;

import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.ldap.DefaultSpringSecurityContextSource;

@Configuration
public class DirectoryConnectionConfig {
    @Bean
    DefaultSpringSecurityContextSource ldapSecurityContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.reader-dn}") String readerDn,
            @Value("${app.ldap.reader-password}") String readerPassword) {

        // Using constructor (List<String> urls, String baseDn):
        // The URL must NOT include the base DN in its path.
        var source = new DefaultSpringSecurityContextSource(
                List.of(url), base);
        source.setUserDn(readerDn);
        source.setPassword(readerPassword);
        return source;
    }
}
```

Corresponding configuration example:

```yaml
app:
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    reader-dn: ${LDAP_READER_DN}
    reader-password: ${LDAP_READER_PASSWORD}
```

- `app.ldap.*` are **application-defined properties**, not automatically equivalent to `spring.ldap.*`.
- `reader-password` must come from a secret manager or securely injected environment variable—never hardcode it.
- `ldaps://` requires the JVM to verify the LDAP server's trust chain and hostname. If using StartTLS, configure the TLS upgrade strategy **before user bind**, rather than merely switching the URL to `ldap://`.
- The application may define another `ContextSource` for Spring Data LDAP. When multiple beans of the same type exist, declare `@Qualifier`/`@Primary` explicitly so authentication and repositories do not accidentally use the wrong account or branch.

### 5.2. Approach A — Building the DN from a Pattern

When all users reside under `ou=people` with RDN `uid=...`:

```java
package com.example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;

@Configuration
public class BindAuthPatternConfig {
    @Bean
    AuthenticationManager authenticationManager(
            BaseLdapPathContextSource contextSource) {
        var factory = new LdapBindAuthenticationManagerFactory(contextSource);
        factory.setUserDnPatterns("uid={0},ou=people");
        return factory.createAuthenticationManager();
    }
}
```

With `base=dc=example,dc=org`, pattern `uid={0},ou=people` is a **relative DN**: Alice's full DN is `uid=alice,ou=people,dc=example,dc=org`.

Use patterns only when the DN convention is guaranteed. If usernames and DNs do not align, or entries can move to other OUs, user search is usually preferable.

### 5.3. Approach B — Locating the User with a Filter

Replace **Approach A's single `AuthenticationManager` bean**; do not register both under the same name in the same configuration:

```java
@Bean
AuthenticationManager authenticationManager(
        BaseLdapPathContextSource contextSource) {
    var factory = new LdapBindAuthenticationManagerFactory(contextSource);
    factory.setUserSearchBase("ou=people");
    factory.setUserSearchFilter("(uid={0})");
    return factory.createAuthenticationManager();
}
```

In this example, `{0}` is a placeholder processed by Spring Security. **Never** write:

```java
// Wrong: user input can alter the LDAP filter structure.
String filter = "(uid=" + rawUsernameFromRequest + ")";
```

The application should match **exactly one entry** per username under its identity policy and handle duplicate/not-found cases. A successful search **does not** mean authentication succeeded; after resolving the DN, a **user bind with the user's password** is still required.

### 5.4. Wiring AuthenticationManager into Web Security

Spring Security example using HTTP Basic to demonstrate an endpoint restricted to authenticated users:

```java
package com.example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class WebSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            AuthenticationManager authenticationManager) throws Exception {

        http.authenticationManager(authenticationManager);
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/health").permitAll()
                .anyRequest().authenticated());
        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
```

This is an **authentication** example; it does not yet configure group-based authority mapping or business-specific authorization. HTTP Basic sends credentials on every request; **HTTPS at the HTTP layer is mandatory** to protect credentials from browser/client to the app, independently of LDAPS protecting app → directory. If using sessions, OIDC, or MFA, configure them appropriately rather than assuming Basic fits every application.

## 6. What Is Password Comparison?

The **password comparison** strategy does not attempt to log in **using the user's DN** to check the password. Instead, it checks the user-supplied password against a **password attribute** stored in the directory or via a comparison mechanism.

There are **two distinct ways** to execute this:

| Approach | Where comparison runs | Does the app read the hash/password attribute? |
| --- | --- | --- |
| **Remote LDAP Compare** | The directory executes an LDAP Compare operation on the attribute/value. | **Does not read the attribute value**; requires Compare permission and compatible syntax/matching rule. |
| **Local password-attribute comparison** | The application reads the attribute value and calls `PasswordEncoder.matches(...)`. | **Yes**; the service account must be allowed to read the attribute/hash, increasing exposure surface. |

In Spring Security documentation, `PasswordComparisonAuthenticator` supports this comparison model. Always **verify the active mode in your exact version**; the name `password comparison` **does not specify** whether data is compared on the server or on the client.

### 6.1. Remote LDAP Compare

Logical flow:

```text
Application resolves the user's DN
        |
        v
LDAP CompareRequest:
    entry = uid=alice,ou=people,...
    attribute = userPassword
    assertionValue = value prepared by client
        |
        v
Directory returns compareTrue / compareFalse / error
```

Key points to understand:

- This is an **LDAP Compare operation**, **not Alice's BindRequest**.
- The server might not grant the service account Compare permission on `userPassword`, or may not support comparison as expected.
- A `compareTrue` result on an attribute **does not automatically guarantee** enforcement of the same account, lockout, expiration, or login restriction policies as a Bind. Behavior varies by directory product and policy.
- LDAP Compare requires an assertion value that the server can match against the stored value under its matching rule/mechanism. It is **not equivalent** to calling `PasswordEncoder.matches(raw, storedHash)`.

In particular, do not assume remote LDAP Compare works with passwords stored using **randomly salted hashes**. With bcrypt/SSHA, each hash computation differs because of the salt; if the client lacks the stored salt/value and the server only performs standard comparison, it cannot produce an assertion hash matching the stored one. Spring Security documentation explicitly notes LDAP Compare's limitation with randomly salted passwords.

### 6.2. Local Password Comparison

Alternative flow:

```text
Application locates Alice's entry
        |
        v
Service account reads the readable password/hash attribute
        |
        v
PasswordEncoder.matches(rawPassword, storedHash)
        |
        v
Application decides match / mismatch
```

With salted hashes, local comparison **can** work if:

1. The password/hash attribute is legitimately readable under ACLs.
2. The stored value is in a format understood by the corresponding `PasswordEncoder`.
3. The encoder uses `matches(raw, encoded)`, rather than computing a new hash and checking string equality.
4. The application's authentication policy assumes responsibility for checking account status, resets, lockouts, rotation, and other requirements.

This option requires a **dedicated security review**: granting an application permission to read password hashes increases the impact if the application is compromised, and exposed hashes remain vulnerable to offline cracking. Never adopt it by default simply because `bind` hit an ACL or certificate error.

### 6.3. Comparison Table of the Three Approaches

| Criterion | Bind authentication | Remote LDAP Compare | Local compare |
| --- | --- | --- | --- |
| Verification request | Bind with user's DN/password. | LDAP Compare on password attribute. | Read attribute then compare in Java. |
| Read hash from LDAP | **Not needed.** | **Not needed.** | **Requires** readable hash/value. |
| Password encoder in app | Not needed to verify LDAP password. | May need to format assertion per scheme; unreliable with random salts. | Requires encoder compatible with stored format. |
| Service account permissions | May need Search; no hash read needed. | Needs user lookup and Compare on attribute. | Needs lookup and **read** on attribute/hash. |
| LDAP server login policies | Bind is typically the primary path where the server enforces login policies. | Cannot be assumed equivalent to Bind. | Does not automatically enforce Bind policies. |
| Randomly salted hashes | Server verifies using its own mechanism. | Not viable by default with standard hash compare. | Works with `matches` if hash is readable and encoder matches. |
| Recommendation when directory is auth source | **Usually preferred.** | Use only with an explicit server contract. | Use only with clear justification, ACLs, and auditing. |

## 7. Configuring Password Comparison in Spring Security

Spring Security provides `LdapPasswordComparisonAuthenticationManagerFactory` to build an `AuthenticationManager` using the comparison strategy.

### 7.1. Supported Factory API

Example **illustrating the API mechanism** in Spring Security:

```java
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.ldap.LdapPasswordComparisonAuthenticationManagerFactory;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;

AuthenticationManager createComparisonManager(
        BaseLdapPathContextSource contextSource) {

    var factory = new LdapPasswordComparisonAuthenticationManagerFactory(
            contextSource, new BCryptPasswordEncoder());
    factory.setUserDnPatterns("uid={0},ou=people");
    factory.setPasswordAttribute("appPasswordHash");
    return factory.createAuthenticationManager();
}
```

**This only illustrates the API; do not copy it as a ready-to-run bcrypt setup.** `appPasswordHash` is a **hypothetical extension attribute** requiring its own schema/objectClass/ACLs; `BCryptPasswordEncoder` is compatible only when data is stored in the exact hash format it understands. **The comparison factory may use LDAP Compare rather than reading the value to check on the client**, whereas randomly salted bcrypt hashes **do not work with standard remote Compare**. Confirm `PasswordComparisonAuthenticator`'s mode and the full design before using it.

Never use `NoOpPasswordEncoder` in production just because a minimal documentation snippet does. Never switch from bind to comparison and store plaintext passwords "to get it working quickly".

### 7.2. Enabling Local Comparison Requires Explicit Mode Configuration

When an organization maintains a dedicated **application-specific hash attribute** and allows the service account to read it, `PasswordComparisonAuthenticator` can be configured to compare the read value:

```java
package com.example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.ldap.authentication.LdapAuthenticationProvider;
import org.springframework.security.ldap.authentication.PasswordComparisonAuthenticator;

@Configuration
public class LocalPasswordComparisonConfig {
    @Bean
    AuthenticationManager authenticationManager(
            BaseLdapPathContextSource contextSource) {
        var authenticator = new PasswordComparisonAuthenticator(
                contextSource, new BCryptPasswordEncoder());
        authenticator.setUserDnPatterns(new String[]{"uid={0},ou=people"});
        authenticator.setPasswordAttributeName("appPasswordHash");
        authenticator.setUsePasswordAttrCompare(true);

        var provider = new LdapAuthenticationProvider(authenticator);
        return new ProviderManager(provider);
    }
}
```

This example uses the API for Spring Security versions providing `setUsePasswordAttrCompare(true)`. Do not deploy **`LocalPasswordComparisonConfig` alongside `BindAuthPatternConfig`** as two `AuthenticationManager` beans with the same name. This is an **alternative** used only after deliberately selecting local comparison and verifying:

- `appPasswordHash` is permitted by schema, stores valid bcrypt hashes, and has appropriate read permissions.
- The service account can read **only that attribute**, without directory-wide admin rights.
- Hashes are used solely during authentication—**never returned via REST**, logged, or mapped into client DTOs.
- Account status, password policies, and failed-login handling meet system requirements; **local compare is not equivalent to LDAP user bind**.
- The LDAP connection still uses TLS, since hashes are fetched to the client and must be protected in transit.

If only directory-managed `userPassword` exists under its own schema, **do not replace it** with an ad-hoc `appPasswordHash` attribute creating two unsynchronized password stores. That introduces a new identity design with substantial cost and risk.

### 7.3. When Should Local Comparison Not Be Used?

For example, the directory stores `userPassword` using `{SSHA}...`, blocks applications from reading hashes, and lets users bind normally. In that case, **bind authentication** is the natural choice; do not open hash-read permissions just to "use `PasswordEncoder` in Java".

If an enterprise uses Active Directory, account policies and login names may differ from traditional LDAP schemas. Spring Security offers `ActiveDirectoryLdapAuthenticationProvider` for common AD scenarios; do not assume OpenLDAP's `uid={0},ou=people` or `userPassword` works identically on AD.

## 8. Salted Passwords: Why Equality Comparison Differs from `matches`

Modern password hashing functions use a unique per-value salt and deliberate work factors, such as bcrypt.

```text
password:    "correct horse ..."          (for illustration only)
storedHash:  algorithm + cost + salt + hash

matches(rawPassword, storedHash) -> true/false
```

Never do this:

```java
// Wrong: BCrypt may pick a different salt on each call.
boolean ok = new BCryptPasswordEncoder()
        .encode(rawPassword)
        .equals(storedHash);
```

When you **genuinely have hash read permission and chose local comparison**, use:

```java
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;

boolean ok = new BCryptPasswordEncoder()
        .matches(rawPassword, storedHash);
```

The difference:

- `encode(...)` can produce a **different hash** for the same password because of the random salt.
- `matches(...)` parses the stored hash structure to reuse the exact salt and parameters.
- Standard **LDAP Compare** merely sends an assertion value for the server to match against an attribute; it is not equivalent to Java `matches(...)` understanding hash formats. Any special server-side password verification behavior via Compare **must be confirmed in server documentation**, never guessed.
- **LDAP Bind** lets the directory verify passwords using its own storage mechanism and policies without Spring Security needing to know the salt or hash.

**Avoid maintaining two synchronized copies of passwords** (`userPassword` in LDAP and a separate `appPasswordHash`) without clear ownership, workflows, and rotation. Drift between the two causes login failures and revocation gaps.

## 9. Empty Passwords, Anonymous/Unauthenticated Bind, and Invalid Usernames

LDAP supports multiple authentication modes. In some servers, a non-empty DN paired with an empty password may be treated as an **unauthenticated authentication** or rejected by the directory—it **does not prove** the user knows the right password.

Therefore:

1. **Reject empty passwords at input validation**, regardless of whether libraries or servers perform additional checks.
2. Never call `password.trim()`: leading or trailing spaces may be legitimate parts of a password.
3. Validate/normalize **usernames** per application policy, but never alter passwords.
4. Never let a request username enter a raw, unescaped DN or filter.
5. On login errors, limit distinguishing details between "username does not exist" and "wrong password" to reduce **account enumeration**.

Minimal validation layer before calling `AuthenticationManager`:

```java
package com.example.security;

import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Service;

@Service
public class DirectoryLoginService {
    private final AuthenticationManager manager;

    public DirectoryLoginService(AuthenticationManager manager) {
        this.manager = manager;
    }

    public Authentication authenticate(String username, String password) {
        if (username == null
                || !username.matches("[A-Za-z0-9._-]{1,64}")
                || password == null || password.isEmpty()) {
            throw new IllegalArgumentException("Invalid login credentials");
        }
        return manager.authenticate(
                UsernamePasswordAuthenticationToken.unauthenticated(
                        username, password));
    }
}
```

The ASCII username regex is an **example**, not a universal LDAP rule. If identities allow Unicode or another user principal format, adjust the validator to match your system. `DirectoryLoginService` only demonstrates calling `AuthenticationManager`; it does not create sessions/JWTs, determine roles, or replace formal login management.

## 10. Transport Security and Credential Management

The application has **two hops** that must be protected:

```text
Client ----HTTPS----> Spring Security ----LDAPS/StartTLS----> LDAP Server
```

For LDAP simple bind:

- Require `ldaps://` or StartTLS **before sending any password**.
- Verify **CA/trust chain, hostname, and certificate validity**; never use a `TrustManager` that accepts all certificates.
- Load service account passwords from a **secret manager or secure config**, never committed to source control.
- Never log request bodies, HTTP Authorization headers, passwords, hash attributes, or full resolved configurations.
- When the server is unavailable or TLS handshake fails, **never** fall back to plaintext LDAP.
- Never share/pool contexts bound with user credentials in a way that lets request A inherit request B's identity. Test connection pooling against Spring LDAP provider semantics.

In **password comparison**, TLS is equally mandatory: remote Compare can transmit password/assertion data, while local compare pulls hashes into the application. TLS does not replace **ACLs** or prevent logs/heap dumps from leaking sensitive data.

### 10.1. Read Permission and Compare Permission Are Different

Directories can distinguish permissions:

| Permission | Effect |
| --- | --- |
| Search/read normal entries | Locate DNs and read attributes like `uid`, `cn`, `mail` when granted. |
| Compare on password attribute | Allows LDAP Compare without granting direct read access to the hash value. |
| Read password attribute/hash | Allows the application to retrieve hashes/values, adding exposure and offline-cracking risk. |
| Write password | Privileged operation requiring password-management workflows; should not exist on reader services. |

Never grant `read userPassword` to a service account if login uses bind. If comparison is required, confirm the server/provider supports the exact permission and test that hashes never leak to clients.

## 11. Authentication Does Not Equal Group Authorization

An `AuthenticationManager` returning successfully only confirms that **authentication** met its criteria. Spring Security must still resolve **authorities**/roles for authorization.

`LdapAuthoritiesPopulator` can be configured to look up LDAP groups using the user's DN, for example via `groupOfNames.member`:

```java
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.ldap.userdetails.DefaultLdapAuthoritiesPopulator;
import org.springframework.security.ldap.userdetails.LdapAuthoritiesPopulator;

LdapAuthoritiesPopulator authorities(
        BaseLdapPathContextSource source) {
    var populator = new DefaultLdapAuthoritiesPopulator(
            source, "ou=groups");
    populator.setGroupSearchFilter("(member={0})");
    return populator;
}
```

The code above **illustrates a factory method for the populator** and is not yet wired into `AuthenticationManager`. Register it via `factory.setLdapAuthoritiesPopulator(...)` on the bind factory. Verify attribute names, OUs, read permissions, how groups map to roles, and that no unintended admin privileges are granted.

**Nested groups are not handled automatically in every LDAP directory.** A standard equality filter `(member=userDN)` finds only groups with direct membership. If business rules require indirect membership, implement and test safe traversal or a server-specific feature.

## 12. Error Outcomes: Classify Properly Before Responding

| Situation | Bind authentication | Password comparison |
| --- | --- | --- |
| Username not found | Cannot obtain DN or cannot bind. | Cannot find entry/attribute to compare. |
| Wrong password | Server returns invalid bind result, usually `invalidCredentials (49)`. | `compareFalse` or `PasswordEncoder.matches` returns false. |
| Randomly salted hash | Directory verifies according to its scheme. | Remote Compare may be unsuitable; local compare needs readable hash and matching encoder. |
| Account locked/expired | Depends on server **Bind policy**. | Not guaranteed to enforce the same policy; must be checked explicitly. |
| Insufficient read/compare rights | DN lookup may fail or be restricted. | Lacks `compare`/`read` on password attribute. |
| TLS handshake failed | Password must not be sent. | Comparison value must not be sent and hash must not be read. |
| Directory unavailable | Infrastructure error. | Infrastructure error. |

In Spring Security, authentication errors may be normalized into `AuthenticationException` (such as `BadCredentialsException`), yet **not every exception** should be treated operationally as a wrong password. Network, TLS, ACL, and schema failures must be distinguished for operations while keeping client responses free of sensitive details.

In REST handlers, return a generic message for invalid credentials without revealing whether the username exists. When the directory is unreachable, monitor **availability** and return an appropriate service error rather than retrying endlessly and locking accounts.

## 13. Integration Testing with a Directory

Unit tests mocking `AuthenticationManager` or `LdapTemplate` do not prove that a `BindRequest` was sent, that hashes match the scheme, that LDAP Compare is permitted, or that TLS checks hostnames. Use a dedicated **test directory** with its own schema, fixtures, service accounts, and certificates.

### 13.1. Test Fixtures and Permissions

Recommended setup:

- Suffix `dc=example,dc=org`, OU `ou=people` with Alice and Bob created via safe fixtures.
- Alice's test password stored in a dedicated test secret source and configured in the test directory.
- Service account allowed to search DNs and required attributes, **without read permission on `userPassword`** in **bind** tests.
- A separate **password comparison** suite with explicitly designed attribute/schema/ACLs rather than "opening permissions" in production.
- Test TLS certificate signed by a test CA; test JVM configured with the proper truststore.

### 13.2. Testing Valid and Invalid Passwords

JUnit 5 example invoking `AuthenticationManager` directly:

```java
package com.example.security;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("integration-test")
class LdapBindAuthenticationIT {
    @Autowired AuthenticationManager manager;

    @Test
    void acceptsCorrectPasswordAndRejectsWrongOne() {
        String testPassword = System.getenv("LDAP_TEST_ALICE_PASSWORD");
        if (testPassword == null || testPassword.isEmpty()) {
            throw new IllegalStateException(
                    "Missing secret dedicated for the test fixture");
        }

        Authentication success = manager.authenticate(
                UsernamePasswordAuthenticationToken.unauthenticated(
                        "alice", testPassword));
        assertTrue(success.isAuthenticated());

        assertThrows(AuthenticationException.class, () ->
                manager.authenticate(
                        UsernamePasswordAuthenticationToken.unauthenticated(
                                "alice", "definitely-incorrect-test-password")));
    }
}
```

This example assumes the `integration-test` profile points to a test directory with bind configuration and a test secret. The test **will not** pass against an unseeded directory or a server with mismatched schema/ACLs.

### 13.3. Additional Critical Tests

| Test case | What to verify |
| --- | --- |
| Bind with right password | Authentication succeeds without needing hash read permission. |
| Bind with wrong password | Rejected; password never appears in logs. |
| Empty password | Never treated as authenticated via anonymous/unauthenticated bind. |
| Bad username / filter metacharacters | No LDAP injection, no unnecessary account enumeration. |
| Service account lacks `userPassword` read | Bind still authenticates if DN/entry lookup is permitted by ACL. |
| Local comparison with bcrypt | `matches` returns true for valid salted hash, false for wrong password. |
| Remote Compare with randomly salted hash | Confirm provider limitation; never assume it works. |
| ACLs on Compare vs. Read | Distinguish compare permission from hash read permission. |
| Locked/expired account | Verify the directory's **actual** policy under both strategies. |
| Invalid TLS CA/hostname | Connection fails before sending passwords or hashes. |
| Directory timeout | Not disguised as wrong password; handled as availability failure. |
| Two different users on connection pool | No mis-reused user-bound context or cross-request privilege leak. |

### 13.4. Testing Local Bcrypt Mechanics Without a Directory

A **separate** unit test can demonstrate that `matches` handles salts:

```java
package com.example.security;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;

class BcryptPasswordEncoderTest {
    @Test
    void verifiesSaltedHashWithMatches() {
        var encoder = new BCryptPasswordEncoder();
        String storedHash = encoder.encode("test-password-only");

        assertTrue(encoder.matches("test-password-only", storedHash));
        assertFalse(encoder.matches("wrong-password", storedHash));
    }
}
```

This is **not** a test of LDAP password comparison: it only demonstrates the `PasswordEncoder` API. Separate integration tests are still needed to verify schema, hash read permissions, attribute mapping, TLS, and the Spring Security authentication provider.

## 14. Common Mistakes and How to Fix Them

| Mistake | Why it is wrong/dangerous | Proper approach |
| --- | --- | --- |
| Reading `userPassword` to verify manually even though directory supports user bind. | Increases privilege and hash-leak risk; unnecessary for bind. | Prefer `LdapBindAuthenticationManagerFactory`. |
| Confusing `LdapTemplate.bind(...)` with login checking. | That is an entry-creation operation. | Use Spring Security LDAP authenticators or the intended authenticate API. |
| Using `NoOpPasswordEncoder` from minimal examples in production. | Leads to plaintext passwords or unsafe assumptions. | Pick the right mechanism; for local compare, use a strong encoder and matching hashes. |
| Using `encode(raw).equals(storedHash)` with bcrypt. | Random salt produces a different hash from the stored one. | Use `matches(raw, storedHash)` during local compare. |
| Using remote Compare with bcrypt/SSHA without checking server support. | Cannot assume Compare verifies salted hashes. | Use user bind or a solution with an explicit server contract. |
| Treating `compareTrue` as equivalent to a successful user login. | LDAP Compare does not guarantee Bind/account-state policies. | Verify policies or use Bind authentication. |
| Sending simple bind over plaintext LDAP. | Passwords can be intercepted on the wire. | Enforce LDAPS/StartTLS with TLS verification. |
| Putting service account passwords in source code. | Leaks via Git, build artifacts, or logs. | Use a secret manager and least-privilege permissions. |
| Accepting empty passwords. | Can trigger anonymous/unauthenticated binds. | Reject before authentication. |
| Concatenating raw usernames into filters or DNs. | LDAP injection and invalid DN escaping. | Use Spring Security placeholders/query builders and username validation. |
| Assuming successful auth grants `ROLE_ADMIN`. | Authentication does not decide application roles. | Configure authorities/group mapping per policy. |
| Catching all errors as `BadCredentials`. | Hides TLS/LDAP unavailability and causes operational blind spots. | Classify errors and log safely. |

## 15. Practice Exercises

**Exercise 1.** An application authenticates Alice via `LdapBindAuthenticationManagerFactory`. Does it need a service account that can read `userPassword` to compare hashes?

**Answer:** **No.** Bind authentication delegates password verification to the LDAP server via a `BindRequest` under Alice's DN. The service account may need permission to locate DNs and read relevant attributes, but not to read hashes solely for authentication.

**Exercise 2.** Are LDAP Compare and LDAP Bind the same LDAP operation?

**Answer:** **No.** Bind sets the authentication state of a connection. Compare evaluates an attribute assertion on an entry; `compareTrue` does not automatically enforce all login policies like a user bind.

**Exercise 3.** The directory stores randomly salted bcrypt hashes. Why can't you compute `encoder.encode(rawPassword)` and compare equality with the stored hash?

**Answer:** Because `encode` generates a fresh salt, so the new hash usually differs. `PasswordEncoder.matches(raw, storedHash)` extracts the salt and parameters from the stored hash. For remote LDAP Compare, do not assume the server can do the same automatically.

**Exercise 4.** The service account may search Alice, yet is forbidden from reading `userPassword`. Which strategy should you choose if the directory lets Alice bind with her valid password?

**Answer:** **Bind authentication** is the right choice. Do not open hash read access merely to switch to local comparison.

**Exercise 5.** `spring.ldap.base=dc=example,dc=org` (or a ContextSource with that base); which DN does user DN pattern `uid={0},ou=people` produce for username `alice`?

**Answer:** `uid=alice,ou=people,dc=example,dc=org`, assuming a properly configured `BaseLdapPathContextSource` and matching DN structure.

**Exercise 6.** An application switches from bind to local password comparison. What else must it check besides the `matches` result?

**Answer:** Hash read permissions, hash format/encoder compatibility, TLS, account status/lockout/expiration handling, logging, sensitive data protection, password-change policies, and login rate limiting. Local comparison does not replicate all Bind policies automatically.

**Exercise 7.** A directory account is locked, yet local `matches` still returns `true`. Should login be allowed?

**Answer:** Never treat `matches` alone as sufficient proof. The application must enforce an explicit account-status policy; this is a major reason to prefer user bind when the directory owns authentication.

**Exercise 8.** When authenticating Alice with a wrong password, the TLS handshake also fails. Can the application conclude the password was wrong?

**Answer:** No. No secure connection was established, so the directory may never have received the authentication request. This is an infrastructure/TLS error that must be diagnosed separately without falling back to plaintext.

## 16. Pre-Production Checklist

- [ ] Decided between **Bind** and **Compare** based on directory policy, not merely API convenience.
- [ ] If using Bind, no `userPassword` read permission is requested and no hash comparison runs in the application.
- [ ] If using Compare, confirmed whether it is **remote LDAP Compare** or **local attribute comparison**.
- [ ] If using local compare, attribute/hash matches the scheme, `PasswordEncoder.matches` is compatible, and ACLs grant only strictly needed access.
- [ ] Checked login policies: locked/expired accounts, MFA/step-up if applicable, attempt limits, and revocation.
- [ ] HTTP uses HTTPS; LDAP enforces LDAPS or StartTLS with certificate/hostname verification.
- [ ] Empty passwords are rejected and passwords are never modified with `trim()`.
- [ ] Username → DN mapping uses safe patterns/query placeholders with constrained scope and guaranteed uniqueness.
- [ ] Service account and user authentication are separated; secrets never appear in repos, logs, or REST responses.
- [ ] Authorization relies on authorities/policies rather than assuming all bound users share identical rights.
- [ ] Tested valid/wrong passwords, bad CAs, missing read/compare permissions, locked accounts, directory outages, and connection pooling.

## 17. Key Takeaways

- **Bind authentication:** the directory directly verifies the username/DN and password via a `BindRequest`. The application **does not need to read passwords or hashes**.
- **Password comparison** has two variants: **server-side LDAP Compare** or **reading the attribute and calling `PasswordEncoder.matches` on the client**.
- **Remote Compare does not work by default with randomly salted hashes**; local compare can verify them if hashes are readable and the encoder matches, at the cost of broader permissions and security responsibility.
- **A successful Compare does not necessarily equal a successful Bind** with respect to account status, lockouts, expiration, or authentication policies.
- `LdapBindAuthenticationManagerFactory` and `LdapPasswordComparisonAuthenticationManagerFactory` serve two distinct strategies; check the mode and capabilities in your exact version.
- A **service-account bind** for LDAP reads/writes is not a **user bind** for login; meanwhile, `LdapTemplate.bind(...)` **adds an entry**, not authentication.
- **TLS, ACLs, safe filters, secret management, authority mapping, and integration tests** are independent requirements that reinforce one another.

## References

- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): bind authentication, password comparison, DN resolution, and authorities.
- [Spring Security API — LdapBindAuthenticationManagerFactory](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/ldap/LdapBindAuthenticationManagerFactory.html): creating an `AuthenticationManager` using user bind.
- [Spring Security API — LdapPasswordComparisonAuthenticationManagerFactory](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/ldap/LdapPasswordComparisonAuthenticationManagerFactory.html): creating an authentication manager using password comparison.
- [Spring Security API — PasswordComparisonAuthenticator](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/ldap/authentication/PasswordComparisonAuthenticator.html): LDAP Compare, `setUsePasswordAttrCompare`, and salted hash limitations.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html): Bind variants and credential protection requirements.
- [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): Bind, Compare, and LDAP operation results.
