# Testing Authentication, Authorization, and TLS

## 1. Three Security Questions to Test Independently

When a Spring Data LDAP application connects to a directory, a successful query does not prove the app properly protects identities and data. Three independent questions must be answered:

1. **Authentication:** Does the LDAP server verify the submitted identity and credentials accurately?
2. **Authorization:** Once authenticated, which entries and attributes is that identity permitted to search, read, compare, add, modify, or delete?
3. **Transport security:** Is the connection encrypted, does it verify the server's identity, and does it use the right certificates?

These three layers do not substitute for each other:

```text
Client
  |
  | 1. TLS handshake: verify certificate and hostname
  v
LDAP server
  |
  | 2. Bind: verify DN + credentials
  v
Authenticated identity
  |
  | 3. ACL: verify permissions on entry/attribute
  v
Search / Read / Compare / Add / Modify / Delete
```

For example, user `linh` might Bind successfully yet only be allowed to read her own profile. A service account might Bind and read `ou=people`, yet be barred from modifying `userPassword`. A TLS handshake might succeed while Bind still fails due to a wrong password.

In the **SPRING_DATA_LDAP** module, Spring Data LDAP provides repositories and entry mapping; Spring LDAP provides `ContextSource`, `LdapTemplate`, and Bind APIs; Spring Security LDAP can handle Bind authentication and load authorities from groups. This lesson focuses on testing those security boundaries with isolated LDAP fixtures and integration tests.

### Learning Objectives

After this lesson, you can:

1. Distinguish Bind testing from read/write permission testing.
2. Create fixtures containing users, groups, and per-permission service accounts.
3. Test valid credentials, invalid credentials, non-existent users, and empty passwords.
4. Test `LdapTemplate.authenticate` and Spring Security's `AuthenticationManager`.
5. Verify roles/authorities mapped from group memberships.
6. Test ACLs across multiple independent bind identities.
7. Distinguish entry-level permissions from per-attribute permissions.
8. Test LDAPS and StartTLS, trust chains, hostnames, certificate expiry, and client certificates.
9. Write tests that differentiate TLS errors, Bind errors, ACL errors, and configuration errors.
10. Pick the right LDAP server for embedded tests versus vendor-specific contract tests.

## 2. How Does Authentication Differ from Authorization?

| Concept | Question | Example | How to test |
| --- | --- | --- | --- |
| Authentication | Who are you? | DN `uid=linh,ou=people,...` with a valid password. | Bind with right/wrong credentials. |
| Authorization | What are you allowed to do? | `linh` can read her own entry but cannot edit groups. | Attempt Search/Read/Modify/Delete per identity. |
| Transport security | Is the connection secure and talking to the right server? | TLS certificate has a trusted CA and SAN matching the hostname. | Handshake succeeds/fails per truststore and hostname. |
| Application authority | Which business roles does the app assign? | LDAP group `readers` maps to `ROLE_READERS`. | Test granted authorities and HTTP/method access. |

A successful Bind does not mean the caller can read every entry. Conversely, a search returning results does not prove the app authenticated the user as intended: the directory might allow anonymous reads.

Some LDAP servers accept an unauthenticated simple Bind when the DN is non-empty yet the password is empty, transitioning the session to an anonymous authorization state. Therefore, never use an empty password to represent a valid Bind, and never treat Bind success as sufficient without confirming a non-empty password. RFC 4513 requires clients to detect this case when Bind outcomes drive authentication decisions.

## 3. Choosing the Right Test Environment

No single test LDAP server simulates every security behavior of every directory.

| Environment | Use it to test | Do not assume it proves |
| --- | --- | --- |
| Embedded UnboundID | Basic Bind, user search, group lookup, mapping, repositories, basic LDAPS with configured certs. | Complex OpenLDAP/AD ACLs, password policies, replication, Kerberos, or all vendor behaviors. |
| OpenLDAP container | Bind, `olcAccess` ACLs, entry/attribute permissions, TLS, StartTLS, specific schemas/overlays. | Active Directory-specific behavior. |
| Active Directory test domain | UPN/domain bind, group memberships, nested groups, linked attributes, channel binding, and AD policies. | OpenLDAP behavior. |
| Near-production staging LDAP | Contract tests with real schemas, ACLs, TLS, referrals, and identities. | Destructive tests or unauthorized production credentials. |

Spring Boot supports embedded UnboundID via `com.unboundid:unboundid-ldapsdk`, loading LDIFs and enabling LDAPS with SSL bundles. Spring LDAP also offers `spring-ldap-test` with embedded servers; verify compatibility with your supported server version.

**Rule:** use embedded servers for fast app-flow tests; vendor-dependent ACLs and TLS must be verified against the exact target server type, configuration, and version.

## 4. Preparing the Test Fixture

Create naming context `dc=example,dc=org` with:

- Two users: `linh` and `an`.
- Two groups: `readers` and `writers`.
- Two service accounts: `svc-reader` and `svc-writer`.

Example `src/test/resources/ldap-security.ldif`:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
userPassword: test-linh-password

dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@example.org
userPassword: test-an-password

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: cn=readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: readers
member: uid=linh,ou=people,dc=example,dc=org
member: uid=an,ou=people,dc=example,dc=org

dn: cn=writers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: writers
member: uid=an,ou=people,dc=example,dc=org

dn: ou=service,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: service

dn: cn=svc-reader,ou=service,dc=example,dc=org
objectClass: top
objectClass: organizationalRole
objectClass: simpleSecurityObject
cn: svc-reader
userPassword: test-reader-password

dn: cn=svc-writer,ou=service,dc=example,dc=org
objectClass: top
objectClass: organizationalRole
objectClass: simpleSecurityObject
cn: svc-writer
userPassword: test-writer-password
```

Passwords in LDIF are strictly test-only credentials. For servers enforcing password policies or specific hashes, provision passwords through the test server's administrative tooling instead of assuming every implementation accepts the same `userPassword` format.

### 4.1. Dependencies for Embedded LDAP

Gradle example with Spring Boot dependency management:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
    implementation("org.springframework.security:spring-security-ldap")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testRuntimeOnly("com.unboundid:unboundid-ldapsdk")
}
```

Include `spring-security-ldap` only if the application tests Spring Security LDAP. Use versions managed by the Spring Boot BOM instead of manually pinning incompatible UnboundID or Spring Security versions.

### 4.2. Test Profile Configuration

Example `src/test/resources/application-test.yml`:

```yaml
spring:
  ldap:
    base: dc=example,dc=org
    embedded:
      base-dn: dc=example,dc=org
      ldif: classpath:ldap-security.ldif
```

Spring Boot starts embedded LDAP on a random port when no fixed port is set. With the embedded server, clients obtain port, scheme, credentials, and SSL bundles from `spring.ldap.embedded.*`; production connection properties like `spring.ldap.urls` or `spring.ldap.username` may be ignored per embedded auto-configuration rules.

## 5. Testing Bind with Spring LDAP

`LdapTemplate.authenticate(LdapQuery, password)` runs a Search to locate the target entry, then Binds using that entry's DN and password. The query must match a single unique entry. Legacy overloads taking `base` and raw filters still exist; prefer `LdapQuery` for structured queries.

Example:

```java
import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

@SpringBootTest
class LdapBindAuthenticationIT {

    @Autowired
    private LdapTemplate ldapTemplate;

    private LdapQuery userQuery(String uid) {
        return query()
            .base("ou=people")
            .where("uid").is(uid);
    }

    @Test
    void acceptsCorrectPassword() {
        assertThatCode(() ->
            ldapTemplate.authenticate(
                userQuery("linh"),
                "test-linh-password"
            )
        ).doesNotThrowAnyException();
    }

    @Test
    void rejectsWrongPassword() {
        assertThatThrownBy(() ->
            ldapTemplate.authenticate(
                userQuery("linh"),
                "wrong-password"
            )
        ).isInstanceOf(org.springframework.ldap.AuthenticationException.class);
    }
}
```

Run tests against a fixture server supporting simple Bind. The query uses a base relative to the `ContextSource` base DN. The modern API returns `void`: a successful Bind completes normally; a failed Bind throws an exception.

If the service uses `LdapClient`, the equivalent fluent API is:

```java
ldapClient.authenticate()
    .query(userQuery("linh"))
    .password("test-linh-password")
    .execute();
```

Outcomes are likewise conveyed by normal completion or throwing an exception. When further operations on the authenticated context are needed, use the `execute(AuthenticatedLdapEntryContextMapper)` overload.

### 5.1. Testing Non-Existent Users and Non-Unique Filters

Add tests for:

- Non-existent UID.
- Duplicate UID within the search scope (if schema/test server permits the error fixture).
- Wrong search base or caller lacking permission to search users.

Never collapse all failures into "wrong password". Non-existent user, multi-entry filter match, and ACL-blocked Search are distinct failures. In production apps, you may intentionally return a uniform external message to prevent account enumeration, while internal tests must still distinguish the exact underlying cause.

### 5.2. Rejecting Empty Passwords

Never write a test expecting:

```java
ldapTemplate.authenticate(userQuery("linh"), "");
```

to succeed. Some LDAP servers support unauthenticated simple Bind semantics where an empty password yields an anonymous session. Tests must verify the app rejects empty credentials before sending Bind, and never use anonymous reads as proof of successful authentication.

### 5.3. Testing Operations on the Authenticated Context

Some servers or authentication mechanisms require executing a follow-up operation on the newly bound context to verify real behavior. Spring LDAP provides `authenticate(LdapQuery, password, AuthenticatedLdapEntryContextMapper<T>)` to run a mapper on the authenticated context. Use this API when the app must read entries/attributes under the user's own permissions.

Never write a custom Bind call and forget to close the context. When calling `ContextSource.getContext(userDn, password)` directly, always close the context in `finally` or try-with-resources.

## 6. Testing Spring Security LDAP

When integrating with HTTP authentication, authorities, method security, or user contexts, test `AuthenticationManager`/`LdapAuthenticationProvider` rather than testing a standalone Bind call alone.

Spring Security LDAP uses `LdapAuthenticator`; with Bind authentication, the server receives credentials and verifies the password itself. The application never needs to read `userPassword` into Java for comparison.

### 6.1. Configuring Bind Authentication

Example `AuthenticationManager` setup with a user DN pattern:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.ldap.authentication.LdapBindAuthenticationManagerFactory;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;

@Configuration
class LdapAuthenticationConfiguration {

    @Bean
    AuthenticationManager authenticationManager(
            BaseLdapPathContextSource contextSource) {

        LdapBindAuthenticationManagerFactory factory =
            new LdapBindAuthenticationManagerFactory(contextSource);

        factory.setUserDnPatterns("uid={0},ou=people");
        return factory.createAuthenticationManager();
    }
}
```

If users do not reside under a fixed DN pattern, configure `setUserSearchBase("ou=people")` and `setUserSearchFilter("(uid={0})")` to locate the DN before binding.

### 6.2. Testing Valid Password, Wrong Password, and Unknown User

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.AuthenticationException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;

@SpringBootTest
class SpringSecurityLdapAuthenticationIT {

    @Autowired
    private AuthenticationManager authenticationManager;

    @Test
    void authenticatesKnownUser() {
        var request = UsernamePasswordAuthenticationToken.unauthenticated(
            "linh",
            "test-linh-password"
        );

        var result = authenticationManager.authenticate(request);

        assertThat(result.isAuthenticated()).isTrue();
        assertThat(result.getName()).isEqualTo("linh");
    }

    @Test
    void rejectsWrongPassword() {
        var request = UsernamePasswordAuthenticationToken.unauthenticated(
            "linh",
            "wrong-password"
        );

        assertThatThrownBy(() ->
            authenticationManager.authenticate(request)
        ).isInstanceOf(AuthenticationException.class);
    }

    @Test
    void rejectsUnknownUser() {
        var request = UsernamePasswordAuthenticationToken.unauthenticated(
            "unknown-user",
            "any-password"
        );

        assertThatThrownBy(() ->
            authenticationManager.authenticate(request)
        ).isInstanceOf(AuthenticationException.class);
    }

    @Test
    void rejectsEmptyPassword() {
        var request = UsernamePasswordAuthenticationToken.unauthenticated(
            "linh",
            ""
        );

        assertThatThrownBy(() ->
            authenticationManager.authenticate(request)
        ).isInstanceOf(AuthenticationException.class);
    }
}
```

Spring Security LDAP rejects empty passwords in Bind authentication. This is an essential test to avoid confusing an unauthenticated Bind with an authenticated user.

### 6.3. Testing Group Membership and Authorities

Example `DefaultLdapAuthoritiesPopulator` searching groups where `member` equals the user's DN:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.ldap.userdetails.DefaultLdapAuthoritiesPopulator;
import org.springframework.security.ldap.userdetails.LdapAuthoritiesPopulator;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;

@Bean
LdapAuthoritiesPopulator authorities(
        BaseLdapPathContextSource contextSource) {

    DefaultLdapAuthoritiesPopulator populator =
        new DefaultLdapAuthoritiesPopulator(
            contextSource,
            "ou=groups"
        );

    populator.setGroupSearchFilter("member={0}");
    populator.setGroupRoleAttribute("cn");
    populator.setRolePrefix("ROLE_");
    return populator;
}
```

Attach the populator to the factory:

```java
@Bean
AuthenticationManager authenticationManager(
        BaseLdapPathContextSource contextSource,
        LdapAuthoritiesPopulator authorities) {

    LdapBindAuthenticationManagerFactory factory =
        new LdapBindAuthenticationManagerFactory(contextSource);

    factory.setUserDnPatterns("uid={0},ou=people");
    factory.setLdapAuthoritiesPopulator(authorities);
    return factory.createAuthenticationManager();
}
```

With the fixture above:

- `linh` is a member of `readers`.
- `an` is a member of `writers`.
- The group role attribute is `cn`.
- The role prefix is `ROLE_`.

Test:

```java
@Test
void mapsGroupMembershipToExpectedAuthority() {
    var result = authenticationManager.authenticate(
        UsernamePasswordAuthenticationToken.unauthenticated(
            "linh",
            "test-linh-password"
        )
    );

    assertThat(result.getAuthorities())
        .extracting("authority")
        .contains("ROLE_READERS")
        .doesNotContain("ROLE_WRITERS");
}
```

Also test users belonging to no groups, users belonging to multiple groups, wrong group search bases, and group attributes hidden by ACLs. Do not assert only that Bind succeeded; verify that authorities match directory memberships.

In production setups, group searches may run under the `ContextSource` manager/service identity rather than the newly bound user. That identity must hold permission to search groups and read membership attributes. If group mapping tests fail after Bind succeeds, check the group-read permissions of the `ContextSource` used by the authorities populator.

### 6.4. Testing HTTP Authorization Differs from Testing LDAP Authentication

`@WithMockUser` or the `user(...)` request post-processor construct a mock `Authentication` for Spring Security web tests. They are helpful for testing role-protected endpoints, yet **never** call LDAP or test Bind.

Split tests into two layers:

- Integration tests with a real `AuthenticationManager` to verify Bind and group mapping.
- Web/security tests to verify `ROLE_READERS` can access read endpoints while users lacking the role are denied.

To test the entire chain HTTP login → LDAP Bind → authority mapping → endpoint authorization, use `@SpringBootTest`/MockMvc with real security configuration and a real test LDAP server without mocking `Authentication`.

## 7. Testing ACLs on the LDAP Server

ACLs (Access Control Lists) are enforced by the LDAP server. Spring Data LDAP does not grant permissions just because a repository method runs. To test ACLs, configure distinct bind identities and execute real operations under each identity.

Example matrix:

| Identity | Search people | Read mail | Read userPassword | Modify people | Modify groups |
| --- | --- | --- | --- | --- | --- |
| Anonymous | No | No | No | No | No |
| `svc-reader` | Yes | Yes | No | No | No |
| `svc-writer` | Yes | Yes | No | Yes | No |
| `linh` | Per policy | Per policy | Auth/self only | Own entry only if permitted | No |
| Directory administrator | Yes | Yes | Per admin policy | Yes | Yes |

Exact permissions must reflect your system policy. This example illustrates a sample policy for clear test cases.

### 7.1. OpenLDAP ACLs Are Vendor-Specific

OpenLDAP configures ACLs in `slapd.conf` or `olcAccess` under dynamic configuration. Illustrative `slapd.conf` example:

```text
access to attrs=userPassword
    by self =xw
    by anonymous auth
    by * none

access to dn.subtree="ou=people,dc=example,dc=org"
    by self read
    by dn.exact="cn=svc-reader,ou=service,dc=example,dc=org" read
    by dn.exact="cn=svc-writer,ou=service,dc=example,dc=org" write
    by * none

access to dn.subtree="ou=groups,dc=example,dc=org"
    by dn.exact="cn=svc-reader,ou=service,dc=example,dc=org" read
    by dn.exact="cn=svc-writer,ou=service,dc=example,dc=org" read
    by * none

access to *
    by * none
```

This is OpenLDAP syntax, not a universal ACL syntax across all LDAP servers. `by self =w` grants write privilege to self on `userPassword` without granting read privilege on the password value. In this illustrative policy, reader can read people and groups; writer can modify people but only read groups. ACLs are evaluated in order; whichever rule matches an entry/attribute governs the granted access levels.

**Never use `rootdn` to test denials.** OpenLDAP's root DN always holds full privileges and bypasses ACLs; testing with root DN renders assertions like "reader cannot write" or "anonymous cannot read" meaningless.

### 7.2. Entry Permissions vs. Attribute Permissions

A search can:

- Be rejected for lacking `search` permission on the search base.
- Return the entry while omitting an attribute the caller lacks `read` permission on.
- Return `insufficientAccessRights` or another error depending on operation/server.

Therefore, tests should not check only entry counts. Assert key individual attributes:

```java
import javax.naming.directory.Attributes;

@Test
void readerCanReadMailButCannotReadPasswordAttribute() {
    Attributes attributes = readerTemplate.lookup(
        "uid=linh,ou=people",
        new String[] {"mail", "userPassword"},
        attrs -> attrs
    );

    assertThat(attributes.get("mail")).isNotNull();
    assertThat(attributes.get("userPassword")).isNull();
}
```

Exact outcomes depend on ACLs and the lookup API. If the server rejects the whole lookup instead of hiding the attribute, assert the corresponding exception. Never assume every server handles hidden attributes identically.

### 7.3. Creating a Separate `ContextSource` per Identity

Never reuse one `LdapTemplate` with administrator credentials to simulate a reader. Create a `ContextSource` with each principal's bind DN and password:

```java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

LdapTemplate templateFor(
        String ldapUrl,
        String baseDn,
        String bindDn,
        String password) throws Exception {

    LdapContextSource source = new LdapContextSource();
    source.setUrl(ldapUrl);
    source.setBase(baseDn);
    source.setUserDn(bindDn);
    source.setPassword(password);
    source.afterPropertiesSet();

    return new LdapTemplate(source);
}
```

Using the helper in tests:

```java
LdapTemplate readerTemplate = templateFor(
    ldapUrl,
    "dc=example,dc=org",
    "cn=svc-reader,ou=service,dc=example,dc=org",
    readerPassword
);

LdapTemplate writerTemplate = templateFor(
    ldapUrl,
    "dc=example,dc=org",
    "cn=svc-writer,ou=service,dc=example,dc=org",
    writerPassword
);
```

In practice, initialize one `ContextSource` per identity in the test fixture or configuration, then close/destroy it with the lifecycle. Avoid creating a new `ContextSource` for every single assertion unless needed.

### 7.4. Testing Read and Write Permissions

Example:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import javax.naming.directory.BasicAttribute;
import javax.naming.directory.ModificationItem;
import javax.naming.directory.DirContext;
import org.springframework.dao.DataAccessException;

@Test
void readerCanSearchButCannotModifyEntry() {
    assertThat(readerTemplate.search(
        "ou=people",
        "(uid=linh)",
        (org.springframework.ldap.core.AttributesMapper<String>)
            attrs -> (String) attrs.get("uid").get()
    )).containsExactly("linh");

    ModificationItem changeMail = new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", "changed@example.org")
    );

    assertThatThrownBy(() ->
        readerTemplate.modifyAttributes(
            "uid=linh,ou=people",
            new ModificationItem[] {changeMail}
        )
    ).isInstanceOf(DataAccessException.class);

    writerTemplate.modifyAttributes(
        "uid=linh,ou=people",
        new ModificationItem[] {changeMail}
    );

    assertThat(writerTemplate.lookup(
        "uid=linh,ou=people",
        new String[] {"mail"},
        attrs -> (String) attrs.get("mail").get()
    )).isEqualTo("changed@example.org");

    ModificationItem removeMember = new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute(
            "member",
            "uid=an,ou=people,dc=example,dc=org"
        )
    );

    assertThatThrownBy(() ->
        writerTemplate.modifyAttributes(
            "cn=readers,ou=groups",
            new ModificationItem[] {removeMember}
        )
    ).isInstanceOf(DataAccessException.class);
}
```

Tests for `svc-writer` must confirm the writer can modify permitted entries/attributes while being denied updates to groups or `userPassword` if policy forbids them.

### 7.5. Testing Password Permissions

A typical policy:

- Users can change their own password.
- Anonymous holds only `auth` permission on `userPassword` so the server can evaluate Bind.
- Service readers cannot read password attributes.
- Service accounts cannot modify another user's password.

Never verify passwords by reading `userPassword` values. Test through valid/invalid Bind behavior and permitted/denied password Modify operations. Passwords may be hashed, multi-valued, or managed by a password-policy overlay.

## 8. Testing LDAPS and StartTLS

LDAPS and StartTLS both use TLS, but establish TLS at different points:

| Connection mode | URL | When TLS starts |
| --- | --- | --- |
| Plaintext LDAP | `ldap://host:389` | No TLS. |
| LDAPS | `ldaps://host:636` | TLS immediately upon opening the socket. |
| StartTLS | `ldap://host:389` | Connects over LDAP first, then sends StartTLS extended operation to upgrade the connection to TLS. |

Never configure `ldaps://` and also send StartTLS over the same session. Nor does opening TCP port 389 prove TLS is enabled.

RFC 4513 recommends executing StartTLS before Bind whenever both are used, so Bind requests/responses are protected. Clients must verify server identity from the certificate; automated clients should close the connection if identity verification fails.

### 8.1. Configuring LDAPS in Spring Boot

With Spring Boot, configure an SSL bundle for the client and an `ldaps://` URL:

```yaml
spring:
  ldap:
    urls: ldaps://ldap-test.example.org:636
    base: dc=example,dc=org
    username: cn=svc-reader,ou=service,dc=example,dc=org
    password: ${LDAP_TEST_BIND_PASSWORD}
    ssl:
      bundle: ldap-client
```

The `ldap-client` bundle must hold trust material trusting the CA that issued the LDAP server's certificate. For self-signed certificates, import only the test certificate into the test profile's truststore; never disable certificate verification just to make tests pass.

If custom trust/key material is unnecessary, Spring Boot can use platform default trust material via `spring.ldap.ssl.enabled=true`. For deterministic tests, configure an explicit truststore.

### 8.2. Enabling LDAPS for Embedded UnboundID

Spring Boot embedded LDAP can enable SSL with a dedicated SSL bundle for the embedded server:

```yaml
spring:
  ldap:
    embedded:
      base-dn: dc=example,dc=org
      ldif: classpath:ldap-security.ldif
      ssl:
        bundle: ldap-test
```

The `ldap-test` bundle must contain:

- A keystore with the certificate and private key presented by the embedded LDAP server.
- A truststore so the client trusts that certificate.

The certificate must have a SAN matching the hostname the client connects to, e.g., `DNS:localhost` if tests connect to `ldaps://localhost`. Boot's embedded server can auto-configure clients with the same bundle; to test independent trust material between client and server, use separate `LdapConnectionDetails`/`ContextSource` beans or an external test LDAP server.

Example JKS/PKCS12 SSL bundle config in `application-test.yml` (paths and passwords are test values):

```yaml
spring:
  ssl:
    bundle:
      jks:
        ldap-test:
          key:
            alias: ldap-test
          keystore:
            location: classpath:ldap-test.p12
            password: ${LDAP_TEST_KEYSTORE_PASSWORD}
            type: PKCS12
          truststore:
            location: classpath:ldap-test-trust.p12
            password: ${LDAP_TEST_TRUSTSTORE_PASSWORD}
            type: PKCS12
```

If server and client use separate bundles, configure each bundle and ensure the client's truststore trusts the server's CA/certificate. Private keys belong solely in the respective server or client keystore; never share the server's private key as a substitute for trust configuration.

### 8.3. Generating a Test Certificate with SAN

Example generating a self-signed test certificate for `localhost` with `keytool`:

```bash
keytool -genkeypair \
  -alias ldap-test \
  -keyalg RSA \
  -keysize 3072 \
  -storetype PKCS12 \
  -keystore ldap-test.p12 \
  -storepass changeit \
  -dname "CN=localhost" \
  -ext "SAN=dns:localhost,ip:127.0.0.1"

keytool -exportcert \
  -rfc \
  -alias ldap-test \
  -keystore ldap-test.p12 \
  -storepass changeit \
  -file ldap-test.crt

keytool -importcert \
  -alias ldap-test-ca \
  -file ldap-test.crt \
  -storetype PKCS12 \
  -keystore ldap-test-trust.p12 \
  -storepass changeit \
  -noprompt
```

`changeit` is only a test example password. Supply passwords via environment/CI secrets and never use test certificates/private keys as production credentials.

### 8.4. Configuring StartTLS in Spring LDAP

StartTLS uses `ldap://` and upgrades to TLS via `DirContextAuthenticationStrategy`. Spring LDAP provides:

- `DefaultTlsDirContextAuthenticationStrategy`: StartTLS, followed by SIMPLE Bind with DN/password.
- `ExternalTlsDirContextAuthenticationStrategy`: StartTLS and SASL EXTERNAL, using a configured client certificate.

Example using an SSL socket factory from a Spring Boot SSL bundle:

```java
import org.springframework.boot.ssl.SslBundles;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.DefaultTlsDirContextAuthenticationStrategy;

@Configuration
class LdapStartTlsConfiguration {

    @Bean
    DefaultTlsDirContextAuthenticationStrategy startTlsStrategy(
            SslBundles sslBundles) {

        var strategy = new DefaultTlsDirContextAuthenticationStrategy();
        strategy.setSslSocketFactory(
            sslBundles.getBundle("ldap-client")
                .createSslContext()
                .getSocketFactory()
        );
        return strategy;
    }
}
```

The application's `ContextSource` must use an `ldap://...` URL and receive this `DirContextAuthenticationStrategy` bean. Example URL/Bind config:

```yaml
spring:
  ldap:
    urls: ldap://ldap-test.example.org:389
    base: dc=example,dc=org
    username: cn=svc-reader,ou=service,dc=example,dc=org
    password: ${LDAP_TEST_BIND_PASSWORD}
```

Do not attach an SSL bundle via `spring.ldap.ssl.bundle` for StartTLS: that property is for LDAPS. When defining a custom `ContextSource`, wire the strategy onto that `ContextSource`.

### 8.5. TLS Strategy and Connection Pooling

Spring LDAP supports `DefaultTlsDirContextAuthenticationStrategy` and `ExternalTlsDirContextAuthenticationStrategy`. `DefaultTls...` uses SIMPLE authentication over the TLS session; `ExternalTls...` uses SASL EXTERNAL.

With TLS strategies:

- Disable native Java LDAP pooling; Spring LDAP warns native pooling does not work properly with TLS authentication strategies.
- When pooling is needed, use Spring LDAP's `PoolingContextSource`.
- Enable graceful TLS shutdown only when the server requires it; shutdown behavior varies across implementations.
- Keep default hostname verification enabled. Only plug in a custom verifier when there is a clear technical requirement, while still verifying true server identity.

## 9. TLS Test Matrix

| Scenario | Expected outcome | Errors to distinguish |
| --- | --- | --- |
| Trusted CA certificate with matching SAN | TLS handshake succeeds | No trust/hostname errors. |
| Certificate signed by untrusted CA | Handshake fails | PKIX path/trust failure. |
| Expired certificate | Handshake fails | Certificate validity failure. |
| SAN does not match hostname | Handshake fails | Hostname verification failure. |
| Certificate lacks appropriate SAN | Handshake fails per client policy | Server identity unverified. |
| No overlapping TLS protocol/cipher | Handshake fails | Protocol/cipher negotiation failure. |
| StartTLS rejected by server | Never sends Bind credentials over plaintext | StartTLS extended operation failure. |
| Server requires client certificate, client sends none | TLS handshake fails or server rejects per policy | Client certificate failure. |
| Valid client certificate, SASL EXTERNAL configured | TLS and EXTERNAL Bind succeed | Verify certificate mapping/authorization identity. |
| Valid certificate yet wrong Bind password | TLS succeeds, Bind fails | Authentication failure, not TLS failure. |

### 9.1. Testing Trusted Certificates

With embedded LDAPS or a test server whose certificate is trusted by the truststore:

```java
@Test
void connectsOverLdapsWithTrustedCertificate() {
    assertThat(ldapTemplate.search(
        "ou=people",
        "(uid=linh)",
        (org.springframework.ldap.core.AttributesMapper<String>)
            attrs -> (String) attrs.get("uid").get()
    )).containsExactly("linh");
}
```

This test proves the client connected, completed the TLS handshake, and executed an LDAP Search. To be sure the test used LDAPS, inspect the URL/test profile config and server listener; a successful search over `ldap://` does not prove TLS.

### 9.2. Testing Untrusted Certificates

Initialize a separate `ContextSource` with a truststore lacking the test CA, then run a Search:

```java
@Test
void rejectsCertificateFromUntrustedAuthority() {
    LdapTemplate untrustedTemplate =
        ldapTemplateUsingTrustStore("empty-truststore.p12");

    assertThatThrownBy(() ->
        untrustedTemplate.search(
            "ou=people",
            "(uid=linh)",
            (org.springframework.ldap.core.AttributesMapper<String>)
                attrs -> (String) attrs.get("uid").get()
        )
    ).isInstanceOf(org.springframework.ldap.CommunicationException.class);
}
```

`ldapTemplateUsingTrustStore` is a test helper building an `LdapContextSource` with a custom SSL socket factory/truststore. Spring LDAP exceptions may wrap `SSLHandshakeException`/`CertPathValidatorException`; when diagnosing, inspect the full cause chain rather than asserting only a string message.

### 9.3. Testing Hostname Mismatch

Generate a certificate with SAN `DNS:ldap-test.internal`, then connect to hostname `localhost`. The client must reject the certificate even when the CA is trusted. If a test trusts the certificate without verifying the hostname, it has not fully verified server identity.

Never configure a `HostnameVerifier` that always returns `true`, never use a trust-all `TrustManager`, and never disable hostname verification in test profiles.

### 9.4. Testing Mandatory StartTLS

Against a test server configured to require TLS:

1. Connect to `ldap://host:389`.
2. Execute StartTLS successfully.
3. Bind with valid credentials and run a Search.
4. Try a client without StartTLS configured; the server must reject plaintext simple Bind/sensitive operations per policy.
5. Try an untrusted certificate or hostname mismatch; the handshake must fail before Bind.

If the server still permits plaintext simple Bind, the test catches that the server policy does not yet enforce TLS. Do not merely check that the app has a StartTLS bean; confirm requests actually upgrade before binding.

## 10. Testing mTLS and SASL EXTERNAL

With mutual TLS, the server requests a client certificate during the TLS handshake. Afterward, the client can use SASL EXTERNAL so the server maps the certificate to an authorization identity.

Spring LDAP provides `ExternalTlsDirContextAuthenticationStrategy`. Tests should cover at least:

- Client certificate signed by a server-trusted CA.
- Expired or untrusted client certificate.
- Client omitting a certificate when the server requires one.
- Valid certificate not permitted to map to the target identity.
- Successful SASL EXTERNAL bind yielding the expected authorization identity.

Never equate a valid client certificate with LDAP permissions. The server still enforces authorization policies on the certificate-mapped identity.

## 11. Testing Business Permissions in Spring Security

Once LDAP authorities are loaded, applications often guard endpoints or methods with roles:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.stereotype.Service;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}

@Service
class DirectoryAdminService {

    @PreAuthorize("hasRole('DIRECTORY_ADMIN')")
    public void rebuildDirectoryIndex() {
        // Administrative operation.
    }
}
```

Test two flows:

1. A user mapped from an LDAP group to `ROLE_DIRECTORY_ADMIN` calls the method successfully.
2. A user outside that group—even if LDAP authentication succeeds—is denied when calling the method.

Never assert that a user outside the group failed with "authentication failed". The user may have authenticated accurately yet lacked the required authority.

Example unit/web security test for method policy:

```java
import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class DirectoryAdminServiceSecurityTests {

    @Autowired
    private DirectoryAdminService directoryAdminService;

    @Test
    @WithMockUser(roles = "DIRECTORY_ADMIN")
    void adminCanRebuildIndex() {
        assertThatCode(directoryAdminService::rebuildDirectoryIndex)
            .doesNotThrowAnyException();
    }

    @Test
    @WithMockUser(roles = "READERS")
    void readerCannotRebuildIndex() {
        assertThatThrownBy(directoryAdminService::rebuildDirectoryIndex)
            .isInstanceOf(AccessDeniedException.class);
    }
}
```

This tests authorization at the Spring Security layer; it intentionally uses a mock `Authentication`. Keep the LDAP integration tests in Section 6 to verify real Bind and authorities.

## 12. Diagnosing Errors by Layer

| Symptom | Likely failing layer | What to inspect |
| --- | --- | --- |
| `SSLHandshakeException` | TLS trust/protocol | CA chain, expiry, SAN, hostname, protocol, and cipher. |
| `CommunicationException` before Bind | TLS/network | Host/port, certificate, listener, firewall. |
| `AuthenticationException` or `invalidCredentials` | Bind | Full DN, password, empty password, account state. |
| Bind succeeds yet Search is denied | ACL | `search` permission on base and `read` on entries/attributes. |
| Search returns entry missing an attribute | ACL/projection | Attribute read permissions and returning attributes. |
| Modify fails with `insufficientAccessRights` | ACL | Write permissions on entry/attribute and parent/children. |
| User logs in yet lacks role | Group mapping | Group base/filter, `member`/`uniqueMember` attribute, role attribute/prefix. |
| `ROLE_...` mismatches endpoint | Application authorization | Role prefix, method/HTTP policy, actual granted authorities. |
| Anonymous request can still read data | Anonymous ACL | Server default policy, anonymous read, and actual bind identity. |
| Deny tests always pass/fail unexpectedly | Test identity | Is `rootdn`/admin bind in use or is a `ContextSource` sharing credentials? |

When testing ACLs, log the normalized bind identity and attempted operation; never log passwords, `userPassword`, access tokens, or private keys. If logging LDAP result codes, never expose those sensitive details to end users.

## 13. Testing on an OpenLDAP Container

To test near-realistic ACLs and StartTLS, run an OpenLDAP container with:

- A pinned image version.
- Suffix `dc=example,dc=org`.
- LDIF fixtures.
- Dedicated test ACL config.
- A test certificate with SAN.
- A health check waiting for Bind/Search success.

Load the OpenLDAP ACL policy from Section 7.1 into the test server. Use `ldapwhoami`, `ldapsearch`, and `ldapmodify` with distinct bind DNs to verify the server before testing Spring:

```bash
# Verify reader bind and identity.
ldapwhoami -x -H "ldaps://localhost:636" \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W

# Reader can search people.
ldapsearch -LLL -x -H "ldaps://localhost:636" \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" "(uid=linh)" uid mail

# Writer cannot modify group if ACL does not grant permission.
ldapmodify -x -H "ldaps://localhost:636" \
  -D "cn=svc-writer,ou=service,dc=example,dc=org" -W <<'LDIF'
dn: cn=readers,ou=groups,dc=example,dc=org
changetype: modify
replace: description
description: forbidden change
LDIF
```

The last command must fail per policy when writer lacks group-modify rights. In automation, check exit codes and LDAP result codes rather than just grepping for the word "error".

Never use `rootdn` in deny commands. OpenLDAP's root DN always has full privileges and bypasses ACLs.

## 14. Security Test Matrix

| Category | Test case | Assertion |
| --- | --- | --- |
| Bind | Valid user/password | Authentication succeeds. |
| Bind | Wrong password | Authentication fails. |
| Bind | Non-existent user | Authentication fails; never grants anonymous session as that user. |
| Bind | Empty password | Rejected by application. |
| Bind | Non-unique search filter | Config/test detects ambiguous user lookup. |
| Group mapping | User in `readers` | Has `ROLE_READERS`. |
| Group mapping | User not in `writers` | Lacks `ROLE_WRITERS`. |
| Group mapping | User in multiple groups | Authorities reflect all memberships. |
| HTTP/method | User with matching role | Endpoint/method permitted. |
| HTTP/method | User lacking role | Denied even though Bind succeeded. |
| ACL | Anonymous search | Denied per policy. |
| ACL | Reader searches people | Succeeds. |
| ACL | Reader modifies people | Denied. |
| ACL | Reader reads `userPassword` | Not readable. |
| ACL | Writer modifies granted attribute | Succeeds. |
| ACL | Writer modifies ungranted group | Denied. |
| LDAPS | Trusted CA + matching SAN | Handshake succeeds. |
| LDAPS | Untrusted CA | Handshake fails. |
| LDAPS | Hostname mismatch | Handshake fails. |
| LDAPS | Expired certificate | Handshake fails. |
| StartTLS | StartTLS before Bind | TLS and Bind succeed. |
| StartTLS | Plaintext Bind when server requires TLS | Server rejects. |
| mTLS | Valid client certificate | TLS/mTLS and EXTERNAL succeed per policy. |
| mTLS | Missing/invalid certificate | Handshake or EXTERNAL Bind fails. |

## 15. Running Tests Safely and Reliably in CI

- Use an isolated LDAP server/container per test job.
- Pin image versions and LDIF fixtures; never rely on shared directories.
- Use dedicated test users, groups, and service accounts.
- Never use `rootdn` for denial tests.
- Use test certificates with SANs; build a dedicated test truststore.
- Pass passwords and keystore passwords through CI secrets or environment variables.
- Never commit production private keys or real credentials.
- Separate fast embedded tests from OpenLDAP/AD contract tests.
- Run ACL tests against the exact server vendor/version carrying the deployment policy.
- Ensure tests clean up contexts and containers without leaking bind sessions or connection pools.
- Never retry infinitely when TLS/Bind/ACL fail; fail fast to preserve evidence.
- Never disable hostname verification or trust validation to turn a pipeline green.

### 15.1. Negative Tests Must Be Confirmed at the Right Layer

Asserting "the request failed" is not enough. For example, an untrusted certificate must fail at the TLS handshake, not connect and fail at Bind. Likewise, a reader modifying an entry must fail at ACL enforcement, not because the reader's password was wrong.

For negative tests, verify:

1. Connected to the right host/port.
2. Correct Bind identity used.
3. The operation reached the intended layer under test.
4. Failure occurred due to the expected policy.
5. No accidental fallback to an anonymous or admin connection occurred.

## 16. Pre-Merge Checklist

- [ ] Tests distinguish authentication, authorization, and transport security.
- [ ] Fixtures include dedicated users, groups, and service identities.
- [ ] Tests cover valid credentials, wrong credentials, unknown users, and empty passwords.
- [ ] Empty passwords are never used as proof of successful Bind.
- [ ] Tests exercise a real Spring Security `AuthenticationManager`.
- [ ] Tests cover group-to-authority mapping.
- [ ] Web/method authorization tests are separated from LDAP Bind tests.
- [ ] ACL tests use distinct `ContextSource`/bind DNs.
- [ ] `rootdn`/administrator is never used in denial tests.
- [ ] Both entry permissions and attribute permissions are tested.
- [ ] Reader/writer permissions and password attributes are tested.
- [ ] LDAPS tests verify CA trust and hostname SANs.
- [ ] Untrusted/expired/mismatched certificates are tested.
- [ ] StartTLS runs before Bind and plaintext is rejected per server policy.
- [ ] mTLS/SASL EXTERNAL is tested if deployed.
- [ ] Hostname verification is never disabled and trust-all managers are never used.
- [ ] TLS strategies do not use native LDAP pooling.
- [ ] Vendor-specific ACL tests run against the matching LDAP server.
- [ ] Passwords, private keys, and cookies/credentials never appear in logs.
- [ ] Tests clean up contexts, connections, and containers.

## 17. Practice Exercises

1. Create an LDIF containing `linh`, `an`, group `readers`, group `writers`, and two service accounts.
2. Write `LdapTemplate.authenticate` tests for right/wrong passwords and unknown users.
3. Write a test proving empty passwords are rejected.
4. Configure `LdapBindAuthenticationManagerFactory` and verify `linh`'s authorities.
5. Create an endpoint requiring `ROLE_READERS`; test that `readers` users are allowed and `writers` users are denied.
6. Configure OpenLDAP ACLs so reader only reads `people`, while writer edits select attributes but cannot edit groups.
7. Use two `ContextSource` instances with separate bind DNs and test permissions.
8. Attempt to read `userPassword` as reader; verify the attribute is not exposed.
9. Create a test certificate with SAN `localhost`, enable LDAPS, and verify the handshake.
10. Swap in a truststore lacking the CA; verify the TLS error.
11. Connect with a hostname mismatching the SAN; verify the client rejects it.
12. Enable StartTLS and verify Bind occurs only after TLS negotiation.
13. If using mTLS, test client certificates and SASL EXTERNAL.
14. Reproduce one error per layer—TLS, Bind, ACL, and Spring Security authority—and classify each accurately.

## 18. References

- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): Simple Bind, unauthenticated Bind, StartTLS, server identity check, and SASL EXTERNAL.
- [Spring LDAP — Testing](https://docs.spring.io/spring-ldap/reference/testing.html): embedded LDAP servers, UnboundID, ApacheDS, and LDIF fixtures.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, authentication strategies, StartTLS, LDAPS, and pooling.
- [Spring LDAP — User Authentication](https://docs.spring.io/spring-ldap/reference/user-authentication.html): `LdapClient` authenticate, authenticated context mappers, and deprecated legacy APIs.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `authenticate` via Bind.
- [Spring LDAP API — LdapClient](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapClient.html): fluent authentication and search API.
- [Spring LDAP API — DefaultTlsDirContextAuthenticationStrategy](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/DefaultTlsDirContextAuthenticationStrategy.html): StartTLS and SIMPLE Bind.
- [Spring LDAP API — AbstractTlsDirContextAuthenticationStrategy](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractTlsDirContextAuthenticationStrategy.html): hostname verifier, SSL socket factory, shutdown, and pooling.
- [Spring Boot — Working with LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html): `spring.ldap.ssl.bundle`, embedded LDAPS, and SSL bundles.
- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/7.0/servlet/authentication/passwords/ldap.html): Bind authentication, `AuthenticationManager`, and authorities populator.
- [OpenLDAP 2.6 Administrator's Guide — Access Control](https://www.openldap.org/doc/admin26/access-control.html): ACL selectors, access levels, ordering, and `rootdn` behavior.
- [Oracle Java SE — SSL/TLS](https://docs.oracle.com/en/java/javase/17/security/java-secure-socket-extension-jsse-reference-guide.html): JSSE trust/key material and TLS.
