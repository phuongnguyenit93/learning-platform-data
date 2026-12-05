# Simple Bind Over a Secure Channel in Spring Data LDAP

In **Spring Data LDAP**, applications commonly use a service account to read or update entries via repositories and `LdapTemplate`. Some applications also authenticate end users against account records in the directory. With **LDAP simple bind**, the client sends an **identifying DN and password** for the directory to verify authentication. Because simple bind does not encrypt passwords on its own at the LDAP protocol layer, it **must be performed over a channel protected by TLS**, and the client must verify the server's identity.

This lesson explains the nature of simple bind, the two ways to establish a secure channel (**LDAPS** and **StartTLS**), Spring Boot/Spring LDAP configuration, the difference between service account bind and end-user authentication, as well as TLS errors and test cases needed before deployment.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **LDAP Bind for authentication** from `LdapTemplate.bind(...)` used for **creating an entry**.
- Describe how simple bind uses a DN/password and why TLS is required before sending credentials.
- Distinguish **LDAPS** (TLS from connection start) and **StartTLS** (upgrading an LDAP connection before bind).
- Configure `spring.ldap.urls`, `spring.ldap.base`, `spring.ldap.username`, and `spring.ldap.password` for a Spring Boot application.
- Understand why trust chains, hostname verification, valid certificates, and avoiding plaintext downgrades are critical conditions.
- Perform searches via a service account and demonstrate user authentication with `LdapTemplate.authenticate(...)`.
- Write integration tests and handle wrong password errors, certificate errors, network errors, and insufficient-privilege cases.

## 2. What Is LDAP Simple Bind?

LDAP provides a **Bind operation** to establish the authentication state of a connection. With **simple authentication**, the client supplies:

1. **An identifier** in the form of a DN, such as `uid=alice,ou=people,dc=example,dc=org` or a service account DN.
2. **The password** for that account.
3. The directory validates the credentials and returns a bind success or failure result.

Conceptual illustration:

```text
Client                 Directory
  | ---- BindRequest(name=DN, simple=password) ----> |
  | <--- BindResponse(success / invalidCredentials) -|
```

Data in `BindRequest` **is not automatically protected by LDAP simple bind via a challenge–response scheme**. If sent over a plaintext LDAP connection, anyone observing the wire can capture the credentials. When properly configured and verified TLS is used, LDAP payloads (including the password in `BindRequest`) travel inside the TLS-protected stream.

**TLS protects data in transit**; it does not prove that the server hashes stored passwords securely, does not replace authorization controls, and does not eliminate the need to govern logs, configuration, or credential lifecycles.

### 2.1. Do Not Confuse the Two Meanings of "Bind"

| Term | Purpose | Example |
| --- | --- | --- |
| **LDAP Bind operation** | Authenticates an identity for the LDAP connection. | Using DN `cn=svc-reader,...` and password to authenticate with the directory. |
| **Simple bind** | A form of LDAP Bind using a DN and password. | Client authenticates after TLS is ready. |
| **`LdapTemplate.bind(Name, Object, Attributes)`** | **Adds a new entry** at a DN, equivalent to an LDAP Add operation in Spring LDAP. | Creating `uid=alice,ou=people` with `objectClass` and attributes. |
| **`LdapTemplate.authenticate(...)`** | Searches/identifies the matching entry and authenticates with the supplied password per Spring LDAP flow. | Verifying Alice's login credentials. |

Saying "called `ldapTemplate.bind(...)`" in CRUD code **does not mean** "just performed LDAP simple bind authentication." These are two distinct operations with similar names.

## 3. Two Ways to Establish a Secure Channel

### 3.1. LDAPS: TLS from Connection Start

**LDAPS** uses a URL starting with `ldaps://`, typically on TCP port **636**:

```text
1. Client opens TCP connection to ldap.example.org:636
2. TLS handshake; client verifies server certificate and hostname
3. Once TLS succeeds, client sends LDAP BindRequest
4. Server returns BindResponse; client begins search/lookup/modify per ACLs
```

Example URL:

```text
ldaps://ldap.example.org:636
```

LDAPS is straightforward to configure when a Spring Boot app only needs `spring.ldap.urls` and a properly configured Java TLS truststore. Port 636 is a **common convention**, not mandatory for every deployment.

### 3.2. StartTLS: Upgrading an LDAP Connection Before Bind

**StartTLS** begins with an `ldap://` connection (typically port **389**) and uses an LDAP Extended Operation to switch to TLS:

```text
1. Connect to ldap://ldap.example.org:389, without sending any password yet
2. Send StartTLS ExtendedRequest
3. Server accepts; TLS handshake begins
4. Client verifies trust chain and server hostname
5. TLS completes -> now perform LDAP simple bind
6. Search / lookup / modify over the TLS channel
```

The crucial detail is **ordering**: never perform a simple bind carrying a password over a plaintext connection and call StartTLS afterward. If the server does not support StartTLS, the handshake fails, or certificate verification fails, the client must **abort authentication (fail closed)** rather than silently falling back to unencrypted LDAP.

You cannot enable StartTLS merely by replacing `ldaps://` with `ldap://` in configuration: a **StartTLS mechanism** must actually be executed by the LDAP library/connection context before bind. When using Spring LDAP with StartTLS, configure a TLS-capable authentication strategy matching your Spring LDAP version and understand connection/rebind/pooling lifecycles.

### 3.3. Comparing LDAPS and StartTLS

| Criterion | LDAPS | StartTLS |
| --- | --- | --- |
| Common URL | `ldaps://host:636` | `ldap://host:389` |
| When TLS starts | Immediately upon establishing the connection. | After the StartTLS Extended Operation, **before bind**. |
| Server certificate verification | Mandatory to prevent server spoofing. | Mandatory after TLS upgrade. |
| Misconfiguration risk | Wrong truststore, hostname, TLS protocol. | In addition to TLS errors, **forgetting StartTLS or plaintext fallback**. |
| Basic Spring Boot app | Usually chooses an `ldaps://` URL. | Requires configuring StartTLS support in the provider/Spring LDAP. |

Both options can protect simple bind **provided** TLS is properly verified, downgrades are forbidden, and credentials are sent only after the channel is secure. This lesson uses **LDAPS** in code samples to focus on authentication mechanics.

## 4. TLS Conditions That Must Be Met Before Sending Passwords

Connecting to port 636 or seeing an `ldaps://` URL **is not enough to conclude the configuration is secure**. The client must verify the server it intends to reach:

- **Trust chain:** the server certificate must chain up to a CA trusted by the application/JVM. Internal organizational CAs must be properly distributed and installed in the truststore.
- **Hostname verification:** the name `ldap.example.org` in the URL must match a DNS name permitted by the certificate (usually in Subject Alternative Name). Never disable name checks just to "make it run."
- **Validity period and certificate policy:** check that the certificate is currently valid, used for the intended purpose, and not rejected by the system's TLS policy.
- **TLS version/ciphers:** use TLS versions and cipher suites securely supported by the organization, typically TLS 1.2 or 1.3; avoid permitting legacy weak protocols.
- **No plaintext fallback:** TLS failures must fail the connection/authentication, never trigger a switch to un-upgraded `ldap://`.
- **No trust-all workarounds:** a `TrustManager` that "accepts all certificates", disabling hostname checking, or accepting mismatched-name certificates defeats server identity verification.

An active attacker can impersonate the LDAP server if the client skips certificate verification. In that case, the password can still be leaked to the other end of a TLS channel **whose identity was never properly verified**.

### 4.1. Truststore for an Internal CA

The JVM typically relies on a **truststore** to decide which CAs to trust. If the organization uses an internal CA, you can create a dedicated truststore for the application/tests and import the CA certificate with `keytool`:

```bash
keytool -importcert \
  -alias ldap-directory-ca \
  -file ./directory-ca.pem \
  -keystore ./directory-truststore.p12 \
  -storetype PKCS12
```

`keytool` may prompt for a password to protect the truststore. This example is for a **test machine/scope**, not an endorsement to blindly trust arbitrary certificates. Then configure the JVM running the application with the appropriate truststore, for example:

```text
-Djavax.net.ssl.trustStore=/secure/config/directory-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
```

The truststore password (when required) must be supplied via the environment's secret management mechanism; avoid committing credentials directly into repositories or public configuration files. The truststore path, CA certificates, file read permissions, and how the JVM loads configuration depend on the deployment environment.

**Distinction:** the truststore holds **certificates used to verify the server**; it is not an LDAP password. If the directory requires **mutual TLS** with a client certificate, additional key material configuration is needed, but that is a separate TLS/client-authentication mechanism and **not a default requirement of LDAP simple bind**.

## 5. Configuring Spring Boot for Simple Bind Over LDAPS

Example `application.yml`:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

Where:

| Property | Role |
| --- | --- |
| `spring.ldap.urls` | List of LDAP endpoints; use `ldaps://` to start with TLS. |
| `spring.ldap.base` | Root DN for relative LDAP operations, e.g., `dc=example,dc=org`. |
| `spring.ldap.username` | Account DN used by the context to bind, typically a **service account**. |
| `spring.ldap.password` | Service account password, retrieved from secrets/environment variables. |

An example value for `LDAP_BIND_DN` is:

```text
cn=svc-directory-reader,ou=services,dc=example,dc=org
```

The **bind account DN** is a full DN matching the directory structure, not simply `alice`. A directory may support other authentication forms, but when using simple bind in this example, supply a DN accepted by the server.

Never hardcode passwords or embed passwords in URLs. Never print the entire `Environment`, resolved configuration properties, or password-bearing beans to logs. In real deployments, use a secret manager or secure infrastructure secret injection; avoid putting weak default passwords directly in `application.yml`.

### 5.1. Spring Boot and `LdapTemplate`

With the Spring LDAP dependency and auto-configuration present, Spring Boot can create `ContextSource` and `LdapTemplate` from `spring.ldap.*`. A service uses it as follows:

```java
package com.example.directory;

import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class SecureDirectoryReader {
    private final LdapTemplate ldapTemplate;

    public SecureDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findUserIds() {
        LdapQuery people = query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .attributes("uid")
                .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(
                people,
                (AttributesMapper<String>) attrs ->
                        String.valueOf(attrs.get("uid").get())
        );
    }
}
```

In this example:

- `ContextSource` uses `LDAP_BIND_DN` and `LDAP_BIND_PASSWORD` to authenticate with the directory when obtaining connections. Spring Data LDAP repositories also rely on this underlying connection if configured with the same context.
- `LdapTemplate` does not make an `ldap://` URL encrypted on its own: **connection security comes from LDAPS/StartTLS configuration and TLS verification**.
- `base("ou=people")` is a relative DN under `spring.ldap.base=dc=example,dc=org`. Pick the right branch and scope to narrow the search range.
- The `svc-directory-reader` account only needs read permissions for permitted entries/attributes. Never use a schema admin or full directory admin account for routine lookups.

### 5.2. Manual Configuration Without Auto-Configuration

In Spring LDAP, `LdapContextSource` creates LDAP contexts. When configuring an application manually, you can declare:

```java
package com.example.directory;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfiguration {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);           // Example: ldaps://ldap.example.org:636
        source.setBase(base);         // dc=example,dc=org
        source.setUserDn(bindDn);     // Service account DN
        source.setPassword(password);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

This is an **alternative configuration** to auto-configuration; avoid accidentally creating two different `ContextSource` sets. The `@Value` annotations read from application-defined `app.ldap.*` properties; they **do not** read `spring.ldap.*` from the earlier example. Spring manages the bean lifecycle and invokes required initialization steps. TLS security still depends on the URL, truststore, JVM policy, and TLS handshake, not on the `LdapContextSource` class name.

## 6. Service Account Bind Differs from End-User Authentication

Two scenarios in LDAP applications are frequently confused:

**A. Service bind:** the application connects as `cn=svc-directory-reader,...` to search entries, read attributes, or perform CRUD operations allowed by ACLs. This authenticates **the application to the directory**; it does not automatically authenticate the end user calling a REST API.

**B. User bind:** the application verifies a specific user's password, such as Alice's, using an appropriate bind flow. You can use `LdapTemplate.authenticate(...)` to locate the matching entry and attempt authentication with the supplied password.

```mermaid
sequenceDiagram
    participant C as Login Client
    participant A as Spring App
    participant L as LDAP directory
    C->>A: uid and password
    A->>L: TLS connection, service bind to find DN
    L-->>A: Entry DN for uid
    A->>L: Simple bind with user DN over TLS
    L-->>A: Success / invalid credentials
    A-->>C: Login result per application policy
```

The sequence diagram illustrates the **logical flow**: the actual number of contexts/connections is managed by Spring LDAP. If the service account is solely for reading the directory, it should not have permission to change user passwords. If the application authorizes by groups, groups/permissions must be evaluated per business policy rather than equated with a successful bind.

### 6.1. Example Verifying a User Password via `LdapTemplate`

```java
package com.example.directory;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class DirectoryPasswordVerifier {
    private final LdapTemplate ldapTemplate;

    public DirectoryPasswordVerifier(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean verify(String uid, String password) {
        // UID policy is just an example for an ASCII-based product.
        if (uid == null || !uid.matches("[A-Za-z0-9._-]{1,64}")) {
            return false;
        }
        // Do not allow empty password to reach simple bind:
        // LDAP has distinct unauthenticated/anonymous bind semantics.
        if (password == null || password.isEmpty()) {
            return false;
        }

        LdapQuery user = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.authenticate(user, password);
    }
}
```

The `.is(uid)` predicate ensures the value is escaped according to LDAP filter syntax instead of concatenating raw input into a filter. `LdapTemplate.authenticate(...)` runs on a **ContextSource configured with TLS security**, because the bind step carrying the user's password also requires channel protection.

**Never** read `userPassword` from LDAP and compare it manually against the request password. The directory must perform authentication and enforce its policies. Strictly never log `password`, include passwords in exception messages, or cache user passwords.

For real-world login flows, integrate **Spring Security LDAP** to handle login sessions, authentication, account state, and appropriate access controls; the snippet above primarily illustrates simple bind at the LDAP layer, **not** a complete application login solution.

### 6.2. Empty Passwords Are a Special Risk

In variants of LDAP simple bind, a non-empty DN paired with an empty password can trigger **unauthenticated authentication** semantics (or be rejected by the server). It does not mean the user's password was verified. Therefore, a login API must **reject empty passwords before calling bind**, regardless of whether the directory or library enforces its own rejection policy.

Do not use `String.trim()` to "normalize" passwords. Leading or trailing spaces may be part of a valid password; altering the string before bind causes the application to authenticate a value **different** from what the user supplied. Apply only length/format policies specified by the authentication contract, without reusing validators meant for UIDs or names.

## 7. Testing TLS Connections and Simple Bind with LDAP Tools

In an isolated test environment, OpenLDAP utilities help separate **TLS** issues from **credential** issues.

### 7.1. Testing LDAPS

```bash
ldapwhoami -x \
  -H ldaps://ldap-test.example.org:636 \
  -D "cn=svc-reader,ou=services,dc=example,dc=org" \
  -W
```

`-x` selects simple authentication, `-D` specifies the DN, and `-W` prompts interactively for the password (without printing it in the command). When successful, the server typically returns the connection's identity such as `dn:...`, depending on directory support.

### 7.2. Testing StartTLS with Mandatory Upgrade

```bash
ldapwhoami -x -ZZ \
  -H ldap://ldap-test.example.org:389 \
  -D "cn=svc-reader,ou=services,dc=example,dc=org" \
  -W
```

In the OpenLDAP CLI, `-ZZ` requires StartTLS to succeed; if the upgrade fails, the command fails instead of continuing authentication in plaintext. Use `-ZZ` rather than optional TLS modes when the goal is protecting simple bind.

OpenLDAP tools have their own mechanism for trusting CAs (such as CA trust configuration in `ldap.conf` or corresponding environment variables). **The JVM truststore is not automatically the trust source for `ldapwhoami`**: a passing CLI command does not prove the Java client has TLS configured properly, and vice versa.

### 7.3. Distinguishing Test Outcomes

| Scenario | Expected Behavior |
| --- | --- |
| Valid LDAPS URL, CA/hostname, DN, and password | Simple bind succeeds; LDAP operations proceed per ACLs. |
| Valid TLS, but wrong password | Directory rejects bind (typically LDAP code `49 invalidCredentials`). |
| Untrusted certificate | TLS handshake fails **before** sending the password. |
| Certificate hostname mismatch | Client rejects server without downgrading verification. |
| Server lacks StartTLS in a mandatory flow | No password sent; error reported. |
| Bind succeeds, but reading out-of-scope branch | Search/modify restricted by ACL or returns no data. |
| Locked/expired account | May return authentication/policy error depending on directory. |

## 8. Integration Testing with Spring Data LDAP

A test that only mocks `LdapTemplate` does not prove TLS was established or that passwords were actually checked by the directory. Integration tests require a **test directory with LDAPS, valid certificates, and dedicated fixtures**, never production accounts.

Example configuration for a `test` profile:

```yaml
spring:
  ldap:
    urls: ${LDAP_TEST_URL}
    base: dc=example,dc=org
    username: ${LDAP_TEST_BIND_DN}
    password: ${LDAP_TEST_BIND_PASSWORD}
```

The test runner must supply `LDAP_TEST_URL` as `ldaps://...` along with the matching certificate truststore. Do not put default values pointing to production when environment variables are absent. Add fail-fast validation in test configuration to prevent accidental insecure URLs.

Suppose the test directory contains `uid=alice,ou=people,dc=example,dc=org` with a test password and a service account authorized to search users:

```java
package com.example.directory;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class SecureLdapAuthenticationIT {
    @Autowired DirectoryPasswordVerifier verifier;

    @Test
    void authenticatesExistingUserThroughTls() {
        String password = System.getenv("LDAP_TEST_ALICE_PASSWORD");
        if (password == null || password.isEmpty()) {
            throw new IllegalStateException("Missing test fixture credentials");
        }

        assertTrue(verifier.verify("alice", password));
        assertFalse(verifier.verify("alice", "definitely-incorrect-test-password"));
        assertFalse(verifier.verify("alice", ""));
    }
}
```

This is an **illustrative test**, runnable only when the test directory already contains the matching account/password and Spring Boot has the required dependencies/beans. When sharing a test directory, tests that mutate passwords must use isolated fixtures and deterministic cleanup.

**To truly verify TLS, add negative tests:** configure a test endpoint with an untrusted certificate or mismatched hostname and confirm the connection fails **before** simple bind succeeds. Testing valid/invalid passwords alone does not prove certificate verification is enabled. Never "fix" such tests with a `TrustManager` that skips certificate checks.

### Minimum Testing Checklist

1. LDAPS connection with a valid CA and hostname succeeds.
2. Wrong CA or hostname fails; no fallback to `ldap://`.
3. Service account bind succeeds but reads only the OUs/attributes granted by ACLs.
4. User bind with valid password succeeds; wrong password and empty password are rejected.
5. Filters locating user DNs are built safely; special input like `*` does not turn into arbitrary wildcards.
6. Passwords never appear in logs, exception responses, test reports, or committed configuration.
7. When the directory is unavailable, the app classifies it as an infrastructure failure rather than reporting "wrong password" with unintended side effects.

## 9. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check / Improve |
| --- | --- | --- |
| `PKIX path building failed` / `SSLHandshakeException` | JVM does not trust CA, missing intermediate cert, or wrong truststore. | Inspect CA chain and truststore of the exact running JVM; never use trust-all. |
| Hostname/certificate mismatch error | URL uses an IP/alias absent from certificate SAN. | Fix DNS name or issue a matching certificate; do not disable hostname verification. |
| `invalidCredentials` (LDAP 49) | Wrong DN/password, locked/expired account, or other directory policy. | Verify test account, DN, bind policy, and server state; avoid leaking details to clients. |
| `CommunicationException` / timeout | Wrong port, DNS, firewall, TLS, or server unavailable. | Check URL, reachability, timeouts, and controlled TLS logs. |
| `ldap://` URL works, but password is unprotected | StartTLS not enabled or not completed. | Use LDAPS or mandatory StartTLS **before bind**. |
| Service account bind succeeds, but search fails | ACL forbids reading base/attribute, or wrong search base. | Separate connection authentication from access permissions and relative DNs. |
| User account with empty password reports authenticated | App skipped empty-password check or triggered unauthenticated bind. | Reject empty passwords before bind; never treat unauthenticated bind as login success. |
| CLI test succeeds, but Java app fails TLS | CLI and JVM use separate CA stores/hostname settings. | Inspect each client's truststore, URL name, and TLS policy. |
| Connects, but falls back to plaintext LDAP when TLS fails | Fallback config causes a downgrade. | Fail closed; verify every fallback LDAP endpoint also has valid TLS. |
| Simple bind succeeds, yet API still needs authorization decisions | Authentication alone does not define app roles/permissions. | Map privileges through application policy, ACLs, and proper authorization checks. |

**Clearly distinguish failure categories:** a wrong password is an authentication failure; a TLS certificate error is a **server authentication/secure channel** failure; an ACL error is **insufficient authorization** after bind; a schema or data error is a directory operation error. Never catch all exceptions and return "wrong password" in logs or responses.

## 10. Security Mistakes to Avoid

**1. Sending simple bind over plaintext.** `ldap://` does not create TLS automatically. If choosing StartTLS, wait for the upgrade to succeed and verify the certificate before sending the password.

**2. Trusting every certificate to silence errors.** Skipping CA/hostname verification lets an impersonating server capture credentials, even though the connection is encrypted.

**3. Using a directory-wide admin account for all queries.** A service account should follow least privilege; directory reads and account creation/modification should use separate responsibilities and credentials where appropriate.

**4. Putting passwords in source code, URLs, or logs.** Manage passwords in a secret store and restrict access to environment variables, process/config dumps, and exception traces. Rotate credentials with tested, secure deployment procedures.

**5. Using a user's password inside a search filter.** The server must perform bind/authentication; never fetch `userPassword` and compare strings on the client.

**6. Building user DNs by concatenating raw input.** To resolve a DN from `uid`, use the query builder to locate the entry or `LdapNameBuilder` to construct a syntactically valid DN; never let user requests dictate arbitrary OUs.

**7. Forgetting login abuse protections.** Simple bind does not automatically provide rate limiting, brute-force protection, MFA, session management, or account enumeration defenses for web APIs. Handle those at the application/identity layer alongside directory policies.

**8. Confusing TLS with authorization.** TLS protects the connection; a successful simple bind proves credentials match server policy, not that the caller is allowed to edit every entry or invoke every application feature.

## 11. Practice Exercises

**Exercise 1.** An application configures `ldap://ldap.example.org:389`, sends the simple bind DN/password, and calls StartTLS afterward. Where is the bug?

**Answer:** The password is sent **before** the TLS channel is established. StartTLS and server verification must succeed before `BindRequest`, or LDAPS must be used from the start. Upgrade failures must halt authentication without falling back to plaintext.

**Exercise 2.** Why is switching the URL from `ldap://` to `ldaps://` while skipping certificate verification still risky?

**Answer:** TLS without proper server identity verification can encrypt a connection to an **impostor server**. You must verify the trust chain, hostname, validity/policy, and never use trust-all.

**Exercise 3.** `spring.ldap.base=dc=example,dc=org`, `spring.ldap.username=cn=svc-reader,ou=services,dc=example,dc=org`. Has the application authenticated the REST API caller as Alice?

**Answer:** No. That only supplies the **service account** credentials for the LDAP context. To authenticate Alice, run a separate user authentication flow such as `LdapTemplate.authenticate(...)` over TLS or integrate Spring Security LDAP.

**Exercise 4.** A user submits an empty password; why shouldn't you pass it to simple bind and let the server "decide"?

**Answer:** LDAP defines anonymous/unauthenticated bind semantics for certain empty-password DN combinations. A login application must reject empty passwords upfront so a connection state is never mistaken for user authentication.

**Exercise 5.** `ldapwhoami -x -ZZ` connects successfully, but the Java application fails with `PKIX path building failed`. Is there a contradiction?

**Answer:** No. The OpenLDAP CLI and the JVM use different CA/truststore configurations; inspect the CA and hostname in the **JVM running the application**, without disabling verification.

**Exercise 6.** Service account bind succeeds, yet `ldapTemplate.search(...)` reports insufficient rights when reading `ou=admins`. How should this be fixed?

**Answer:** First confirm whether the API actually needs that branch. Keep search bases and ACLs aligned with least privilege; if approved, grant targeted permissions via directory administration. Never promote the entire service account to superuser just to satisfy one query.

## 12. Key Takeaways

- **LDAP simple bind** uses a DN and password to authenticate; execute it only after TLS secures the channel.
- **LDAPS** creates TLS from the start; **StartTLS** upgrades an LDAP connection and must complete **before** sending passwords. Never fall back to plaintext when TLS fails.
- **Verifying certificates, hostnames, and trust chains** is mandatory to avoid leaking credentials to spoofed servers; never use trust-all.
- Configure `spring.ldap.urls` with `ldaps://`, `spring.ldap.username/password` from a secret store, and `spring.ldap.base` with the right DN. Service accounts must follow least privilege.
- **Service bind** is not **user login**. `LdapTemplate.authenticate(...)` or Spring Security LDAP requires a dedicated flow when authenticating end users.
- Do not confuse the **LDAP Bind operation** with `LdapTemplate.bind(...)` used to add entries.
- Test TLS success/failure, valid/wrong/empty passwords, ACLs, and error handling against an **isolated test directory**; never use production credentials.
